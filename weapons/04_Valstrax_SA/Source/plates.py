"""Offline plates. Uses the supplied Free pose evaluator and GGX conventions."""
from functools import lru_cache
from pathlib import Path
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import preview_bbmodel_fast as fast
from preview_pbr import unit, dot

STRIDE = 1024
WHITE = '#ecf5ff'
MUTED = '#99afc6'
RED = '#ff5949'
RULE = '#37465e'
INK = '#101725'
GOLD = '#ffd8a2'
COLD = '#aeddf5'


def camera(quads,wh,direction,roll=0,margin=1.07):
    view = unit(np.array(direction,float))
    right = unit(np.cross([0,1,0],view))
    down = np.cross(right,view)
    s,c = np.sin(np.radians(roll)),np.cos(np.radians(roll))
    axes = np.array([right*c-down*s,down*c+right*s,view]).T
    pts = np.vstack([q[0] for q in quads])@axes
    scale = np.min(np.array(wh)/np.ptp(pts[:,:2],axis=0))/margin
    mid = (pts[:,:2].min(0)+pts[:,:2].max(0))*.5
    return axes*[scale,scale,1],np.r_[np.array(wh)*.5-mid*scale,0.]


def raster(quads,wh,cam,shadow=False):
    """Analytic orthographic quad solve. Retain the first face at sub-nm ties."""
    width,height = wh
    matrix,offset = cam
    depth = np.full((height,width),-np.inf)
    if not shadow:
        hit = np.zeros((height,width,3),np.float32)
        axes = np.zeros((len(quads),3,3),np.float32)
    for i,(verts,uv,tex) in enumerate(quads):
        p = verts@matrix+offset
        du,dv = p[3]-p[0],p[1]-p[0]
        det = du[0]*dv[1]-du[1]*dv[0]
        if det<=1.e-8:
            continue
        x0,y0 = np.maximum(0,np.floor(p[:,:2].min(0)).astype(int))
        x1,y1 = np.minimum(wh,np.ceil(p[:,:2].max(0)).astype(int))
        if x1<=x0 or y1<=y0:
            continue
        y,x = np.ogrid[y0:y1,x0:x1]
        x,y = x+.5-p[0,0],y+.5-p[0,1]
        u,v = (dv[1]*x-dv[0]*y)/det,(du[0]*y-du[1]*x)/det
        z = p[0,2]+u*du[2]+v*dv[2]
        window = depth[y0:y1,x0:x1]
        take = (u>=0)&(u<=1)&(v>=0)&(v<=1)&(z>window+1e-7)
        window[take]=z[take]
        if shadow or not take.any():
            continue
        a,b = verts[3]-verts[0],verts[1]-verts[0]
        axes[i] = unit(a),-unit(b),unit(np.cross(b,a))
        (l,t),(r,b) = uv[0],uv[2]
        px = (l+(r-l)*u[take]).astype(int).clip(l,r-1)
        py = (t+(b-t)*v[take]).astype(int).clip(t,b-1)
        hit[y0:y1,x0:x1][take] = np.column_stack([px+STRIDE*tex,py,np.full(len(px),i)])
    if shadow:
        return depth
    mask = np.isfinite(depth)
    y,x = np.nonzero(mask)
    p = (np.column_stack([x+.5,y+.5,depth[mask]])-offset)@np.linalg.inv(matrix)
    u,v,ids = hit[mask].astype(int).T
    return mask,p.astype(np.float32),axes[ids],u%STRIDE,v,u//STRIDE


def visibility(quads,p,geo,direction):
    wh = (1536,1536)
    cam = camera(quads,wh,direction,0,1.06)
    depths = raster(quads,wh,cam,True)
    q = (p+.042*geo)@cam[0]+cam[1]
    x,y = (q[:,:2]-.5).astype(int).T
    u,v = (q[:,:2]-.5).T-[x,y]
    vis = np.zeros(len(p),np.float32)
    for i,wx in enumerate((1-u,u)):
        for j,wy in enumerate((1-v,v)):
            vis += wx*wy*(q[:,2]>=depths[y+j,x+i]-.018)
    return vis[:,None]


def gather(layers,hits,time):
    mask,p,basis,x,y,idx = hits
    pixels = {}
    for k in ('albedo','roughness','metallic','normal','emissive','height','mer'):
        value = (128,128,255) if k=='normal' else 128 if k in ('height','roughness') else 0
        shape = (len(x),3) if k in ('albedo','normal','emissive','mer') else (len(x),1)
        buf = np.full(shape,value,np.uint8)
        for layer,atlas in enumerate(layers):
            use = idx==layer
            if k not in atlas:
                if layer and k=='albedo':
                    a = atlas['emissive']
                else:
                    continue
            else:
                a = atlas[k]
            offset = (math.floor(time*10)%8)*a.shape[1] if layer else 0
            values = a[y[use]+offset,x[use]]
            buf[use] = values[:,None] if a.ndim==2 else values[:,:3]
        pixels[k] = buf
    return pixels


def linear(c):
    return np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)


def encode(c):
    knee = .72
    hi = np.maximum(0,c-knee)
    c = np.minimum(knee,c)+(1-knee)*hi/(hi+1-knee)
    return np.rint(255*np.where(c<=.0031308,12.92*c,1.055*c**(1/2.4)-.055)).clip(0,255).astype(np.uint8)


def shade(quads,p,basis,view,maps,idx):
    # Cook-Torrance in linear light. Area highlights come from a sky card
    # and two finite-width studio strips in the reflection hemisphere.
    def sample(k):
        return maps[k].astype(np.float32)/255
    geo = basis[:,2]
    n = unit(np.einsum('ni,nij->nj',2*sample('normal')-1,basis))
    base = linear(sample('albedo'))
    m,r = sample('metallic'),sample('roughness')
    emissive = linear(sample('emissive'))
    diff = base*(1-m)
    f0 = .021*(1-m)+base*m
    nv = dot(n,view).clip(.025)
    k,alpha2 = (r+1)**2/8,r**4
    def direct(light):
        half = unit(light+view)
        nl = dot(n,light)
        fresnel = f0+(1-f0)*(1-dot(half,view))**5
        distr = alpha2 / (dot(n,half)**2*(alpha2-1)+1)**2
        g = 1/(4*(nv*(1-k)+k)*(nl*(1-k)+k))
        return nl*(diff*(1-fresnel)+fresnel*distr*g)
    def lamp(vec):
        d = unit(np.array(vec,np.float32))
        return d,visibility(quads,p,geo,d)
    key,sun = lamp([.76,.97,.43])
    edge,rim = lamp([.17,.83,-.88])
    fill,under = lamp([.6,-.49,-.64])
    sky = .5+.5*n[:,1:2]
    ao = .50+.27*sun+.12*rim+.11*under
    out = direct(key)*sun*[.94,.93,1.00]+direct(edge)*rim*[.76,.94,1.33]
    out += direct(fill)*under*[.44,.33,.53]
    out += diff*ao*(.20+.16*sky)*[.78,.93,1.21]
    reflection = 2*nv*n-view
    rx,ry,rz = np.split(reflection,3,axis=1)
    strip = np.exp(-((ry+.21+.19*rz)/(.035+.31*r))**2)
    horizon = np.exp(-((rz+.54)/(.025+.51*r))**2)
    env = (.26+.25*sky+.32*strip+.29*horizon)*ao
    out += env*(m*base+.0018*(1-m))*[.89,1.06,1.12]
    out += ao*(1-nv)**4*(1-r)*[.15,.24,.38]
    # Warm local light at the actual nozzle and phial locations.
    for loc,power in [((1.85,2.28,0),3.4),((1.55,15.2,4.1),6.2),((1.55,20.3,4.4),6.8),
                      ((1.55,25.3,4.6),7.5),((1.24,25,-6.6),3.2),((1.2,16,-4.7),1.9)]:
        delta = np.array(loc,np.float32)-p
        d2 = np.einsum('ij,ij->i',delta,delta)[:,None]
        spill = np.minimum(.45,direct(unit(delta)))+.11*base+.001
        out += spill*(power/(d2+1.6))*[1.,.048,.023]
    # Full-bright strips use RGB. Static recessed filaments use the MER mask.
    live = (idx>0)[:,None]
    out = np.where(live,.7*base+1.38*emissive,out*(.56+.44*m)+emissive*1.25)
    return encode(out),emissive


def backdrop(wh,hero=False):
    w,h = wh
    y,x = np.ogrid[:h,:w]
    u,v = (x/w).astype(np.float32),(y/h).astype(np.float32)
    if hero:
        halo = np.exp(-((u-.53)/.49)**2-((v-.50)/.45)**2)
        field = [8,13,26]+halo[...,None]*np.array([45,61,80],np.float32)
        field += np.exp(-((u-.37)/.29)**2-((v-.35)/.21)**2)[...,None]*[29,-4,-1]
        field += np.exp(-((u-.31)/.16)**2-((v-.79)/.14)**2)[...,None]*[11,14,21]
        # Fine stationary paper grain in the print background only.
        field += np.random.default_rng(407).normal(0,1.24,(h,w,1)).astype(np.float32)
    else:
        field = [35,45,63]+np.exp(-((u-.5)/.55)**2-((v-.43)/.51)**2)[...,None]*[27,30,36]
    im = Image.fromarray(np.uint8(field))
    if hero:
        d = ImageDraw.Draw(im,'RGBA')
        cx,cy = int(w*.53),int(h*.51)
        radius = int(w*.446)
        for factor,arcs in [(1,[(0,227),(257,360)]),(.967,[(18,42),(89,162),(249,324)])]:
            r = radius*factor
            for a,b in arcs:
                d.arc((cx-r,cy-r,cx+r,cy+r),a,b,(179,211,242,55),2)
        def radial(deg,r):
            t = math.radians(deg)
            return cx+r*math.cos(t),cy+r*math.sin(t)
        for t in range(360):
            if not (7<t<65 or 110<t<187 or 271<t<324):
                continue
            length = 22 if t%10==0 else 11 if t%5==0 else 5
            d.line([radial(t,radius+6),radial(t,radius+6+length)],(184,214,233,90),2)
        for t in [0,45,90,135,180,270,315]:
            x,y = radial(t,radius)
            d.polygon([(x,y-6),(x+6,y),(x,y+6),(x-6,y)],(215,238,253,136))
        for i in range(3):
            a = int(w*.13)+i*15
            d.line([(a-310,h),(a+w,-50)],(152,182,213,28),2)
    return im


def render(scene,layers,clip,t,wh,angle,roll=0,margin=1.075,hero=False,channels=False):
    quads,_ = scene.collect_quads(clip,t)
    cam = camera(quads,wh,angle,roll,margin)
    hits = raster(quads,wh,cam)
    mask,p,axes,x,y,idx = hits
    maps = gather(layers,hits,t)
    if channels:
        return mask,maps
    view = cam[0][:,2].astype(np.float32)
    im = backdrop(wh,hero)
    if hero:
        pixels,emit = shade(quads,p,axes,view,maps,idx)
    else:
        # Identical diffuse booth lighting for V1 and V2, no bloom or PBR.
        n = axes[:,2]
        strength = .47+.38*dot(n,unit(np.array([.93,.68,.63])))+.18*dot(n,unit(np.array([.25,.83,-.92])))
        strength += .09*dot(n,unit(np.array([-.3,.2,.9])))
        strength = np.where((idx>0)[:,None],1.,strength)
        pixels = np.rint(maps['albedo']*strength).clip(0,255).astype(np.uint8)
    a = np.array(im)
    a[mask] = pixels
    if hero:
        glow = np.zeros_like(a)
        glow[mask] = np.rint(emit*255).astype(np.uint8)
        # Narrow hot bloom, broad red scatter. Keep hard texels at the core.
        im = Image.fromarray(glow)
        a = a.astype(np.float32)
        for scale,gain in [(.006,(.50,.20,.11)),(.024,(.85,.13,.10)),(.071,(1.1,.075,.1))]:
            blur = np.asarray(im.filter(ImageFilter.GaussianBlur(wh[0]*scale)))
            fog = blur[:,:,:1]*np.array(gain,np.float32)
            a += (1-a/255)*fog
        a = np.uint8(a.clip(0,255))
    return Image.fromarray(a)


@lru_cache(None)
def font(which,size):
    # Fonts are read only. Match the same weight on non-macOS workstations.
    name,index = {'display':('Avenir Next Condensed',9),'cond':('Avenir Next Condensed',0),
                  'bold':('Avenir Next',0),'book':('Avenir Next',5),'cn':('Hiragino Sans GB',2),
                  'mono':('Menlo',0)}[which]
    file = Path('/System/Library/Fonts')/(name+'.ttc')
    if file.exists():
        return ImageFont.truetype(str(file),size,index=index)
    try:
        return ImageFont.truetype('DejaVuSans-Bold.ttf' if which in ('display','bold','cond')
                                  else 'DejaVuSans.ttf',size)
    except OSError:
        return ImageFont.load_default()


def label(d,pos,words,size,color=WHITE,style='bold',space=0,right=False):
    f = font(style,size)
    if style=='cn' and not Path('/System/Library/Fonts/Hiragino Sans GB.ttc').exists():
        words = 'VALSTRAX'
    if not space:
        d.text(pos,words,font=f,fill=color,anchor='rs' if right else 'ls')
        return
    x,y = pos
    if right:
        x -= sum(d.textlength(c,font=f)+space for c in words)-space
    for char in words:
        d.text((x,y),char,fill=color,font=f,anchor='ls')
        x += d.textlength(char,font=f)+space


def crest(d,cx,cy,r):
    """Paired swept quills enclosing the phial aperture."""
    for sign in (1,-1):
        def poly(points,fill):
            d.polygon([(round(cx+sign*r*x),round(cy+r*y)) for x,y in points],fill)
        poly([(0,-.88),(.095,-.27),(0,-.12)],WHITE)
        poly([(.13,-.16),(.24,-.39),(1,-.8),(.66,-.37),(.32,-.26),(.20,.05)],WHITE)
        poly([(.26,.12),(.36,-.17),(.77,-.32),(.52,-.02)],COLD)
        poly([(.06,.37),(.32,.17),(.52,.085),(.10,.64),(0,.99),(0,.50)],WHITE)
        poly([(0,-.035),(.14,.16),(0,.37)],RED)


def hero(scene,maps):
    # Supersample once, raster glyphs at the same resolution for print.
    im = render(scene,maps,'amped_sword_loop',32/24,(2400,3000),[1,.31,.32],40,1.15,True)
    d = ImageDraw.Draw(im)
    label(d,(131,167),'04',56,RED,'display')
    d.line((223,131,223,169),RULE,4)
    label(d,(261,164),'VALSTRAX',32,COLD,'bold',12)
    label(d,(119,354),'REDDNAUGHT',166,WHITE,'display')
    label(d,(119,499),'AXE',166,WHITE,'display')
    d.line((430,457,725,457),RED,5)
    label(d,(437,506),'SWITCH AXE',29,MUTED,'bold',9)
    crest(d,2136,2548,138)
    label(d,(2266,2784),'天彗龙  ·  龙星斩斧',52,WHITE,'cn',7,True)
    label(d,(2266,2856),'AMPED SWORD',30,RED,'bold',10,True)
    return im.resize((1920,2400),Image.Resampling.LANCZOS)


def header(d,w,title,slug):
    crest(d,106,98,65)
    label(d,(205,72),'04    /    VALSTRAX',22,RED,'bold',4)
    label(d,(199,146),title,74,WHITE,'display')
    label(d,(w-61,100),'天彗龙  ·  龙星斩斧',30,WHITE,'cn',3,True)
    label(d,(w-60,144),slug,19,MUTED,'mono',2,True)
    d.line((54,186,w-54,186),RULE,2)


def comparison(scenes,maps):
    # Both columns of each pair use the same clip, camera, exposure and time.
    w,h = 2448,1512
    im = Image.new('RGB',(w,h),INK)
    d = ImageDraw.Draw(im)
    header(d,w,'REDDNAUGHT AXE','V1   /   V2     +     TEXTURED')
    for i,(title,clip,frame,angle) in enumerate([
        ('AXE MODE','axe_idle',0,[1,.31,.56]),
        ('SWORD MODE','morph_to_sword',30,[1,.18,-.33]),
        ('TRIPLE-JET IGNITED','amped_sword_loop',32,[1,.28,.4])]):
        left = 54+i*790
        label(d,(left,254),'0'+str(i+1),34,RED,'display')
        label(d,(left+64,253),title,32,WHITE,'bold',2)
        label(d,(left+758,253),('IDLE','MORPH','LOOP')[i]+f'  {frame:02d}',21,MUTED,'mono',2,True)
        for rev in (0,1):
            x = left+rev*382
            y = 281
            tile = render(scenes[rev],maps[rev],clip,frame/24,(752,2056),angle,0,1.09)
            im.paste(tile.resize((376,1028),Image.Resampling.LANCZOS),(x,y))
            d.rectangle((x,1310,x+375,1371),fill='#1d283b')
            label(d,(x+24,1350),'V2    AFTER' if rev else 'V1    BEFORE',21,
                  WHITE if rev else MUTED,'bold',3)
            if rev:
                d.rectangle((x,1310,x+6,1371),fill=RED)
        if i<2:
            d.line((left+773,217,left+773,1371),RULE,2)
    label(d,(54,1452),'MATCHED SOFTWARE VIEWS    /    DIFFUSE LIGHT    /    NO BLOOM',21,MUTED,'mono',1)
    label(d,(w-58,1452),'24 FPS MOTION     +     10 FPS EMISSION',21,COLD,'mono',1,True)
    return im


def channel_sheet(scene,maps):
    w,h = 2208,1664
    im = Image.new('RGB',(w,h),INK)
    d = ImageDraw.Draw(im)
    header(d,w,'MATERIAL STUDY','REDDNAUGHT AXE    /    V2')
    sw,sh = 1034,342
    hit,values = render(scene,maps,'amped_sword_loop',32/24,(sw*2,sh*2),[1,.25,.35],78,1.06,channels=True)
    for i,(key,title,note) in enumerate([('albedo','ALBEDO','sRGB'),('normal','NORMAL','TANGENT  +Y'),
                                          ('height','HEIGHT','RELIEF  × 12'),('roughness','ROUGHNESS','LINEAR'),
                                          ('metallic','METALLIC','LINEAR'),('emissive','EMISSIVE','sRGB  /  FRAME 06')]):
        x,y = 54+(i%2)*1066,210+(i//2)*424
        label(d,(x,y+40),f'{i+1:02d}',33,RED,'display')
        label(d,(x+58,y+40),title,29,WHITE,'bold',3)
        label(d,(x+sw,y+39),note,21,MUTED,'mono',2,True)
        tile = Image.new('RGB',(sw*2,sh*2),'#202c41')
        a = np.asarray(tile).copy()
        pixels = values[key]
        if key=='height':
            pixels = ((pixels.astype(int)-128)*12+128).clip(0,255)
        a[hit]=pixels
        im.paste(Image.fromarray(a).resize((sw,sh),Image.Resampling.LANCZOS),(x,y+59))
    d.line((54,1497,w-54,1497),RULE,2)
    label(d,(54,1555),'PACKED MER',23,WHITE,'bold',3)
    for i,(channel,n,c) in enumerate([('R','Metallic','#ff6554'),('G','Emission','#7cd3bd'),('B','Roughness','#93bffe')]):
        x = 54+i*244
        label(d,(x,1609),channel,25,c,'bold')
        label(d,(x+38,1609),n,23,MUTED,'book')
    label(d,(936,1555),'PHIAL PULSE',23,WHITE,'bold',3)
    label(d,(936,1609),'8 FRAMES  /  10 FPS',21,MUTED,'mono',1)
    plasma = next(e for e in scene.elements.values() if e['name']=='dragon_phial_plasma')
    u,v,r,b = plasma['faces']['east']['uv']
    fx = maps[1]['emissive']
    for f in range(8):
        shift = f*fx.shape[1]
        stamp = Image.fromarray(fx[v+shift:b+shift,u:r])
        im.paste(stamp.resize((84,84),Image.Resampling.NEAREST),(1302+f*109,1533))
    return im


def publish(before,after,maps,out):
    old,new = fast.BBScene(before),fast.BBScene(after)
    for name,image in [('pbr_hero',hero(new,maps[1])),
                       ('before_vs_after',comparison((old,new),maps)),
                       ('pbr_channels_sheet',channel_sheet(new,maps[1]))]:
        image.save(out/(name+'.png'))
