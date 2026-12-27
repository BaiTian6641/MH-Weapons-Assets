"""Blockbench animation readback and orthographic GGX studio for Usurper's Growl."""
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

import preview_bbmodel_fast as bb
import preview_pbr as pbr
from zinogre_finish import PRE, TEX, IDLE, PLAY, CARRY, DRAW, STOW, ROOT, F


def backdrop(w,h):
    y,x = np.ogrid[0:1:380j,0:1:320j]
    mist = np.exp(-2.9*((x-.46)**2*1.69+(y-.48)**2*1.34))
    sky = np.exp(-5.7*((x-.68)**2+.94*(y-.17)**2))
    floor = np.exp(-7.9*((x-.28)**2+(y-.89)**2))
    rgb = [6,10,17]+mist[...,None]*[35,49,61]+sky[...,None]*[8,17,21]+floor[...,None]*[14,8,6]
    return Image.fromarray(rgb.astype('uint8')).resize((w,h),Image.Resampling.BICUBIC)


def occlusion(mask,hit,scale):
    # Sample above the local tangent plane. Truncate the range before the
    # opposite edge of the guitar can cast a false contact shadow.
    iy,ix = np.nonzero(mask)
    depth = np.full(mask.shape,-1000.,dtype='f')
    depth[mask] = hit[:,2]
    shade = np.zeros(len(hit),dtype='f')
    for j in range(18):
        r = (.15,.47,1.34)[j%3]
        dx,dy = round(scale*r*math.cos(j*2.4)),round(scale*r*math.sin(j*2.4))
        dz = depth[np.clip(iy+dy,0,len(depth)-1),np.clip(ix+dx,0,depth.shape[1]-1)]-hit[:,2]
        angle = (dx*hit[:,11]-dy*hit[:,12])/scale+dz*hit[:,13]
        shade += (angle/np.hypot(r,dz)-.061).clip(0,1)*(1-abs(dz)/5.5).clip(0,1)
    field = np.zeros(mask.shape,'uint8')
    field[mask] = np.minimum(194,shade*18)
    return np.asarray(Image.fromarray(field).filter(ImageFilter.GaussianBlur(max(.7,.034*scale))))[mask,None]/255


class Studio:
    def __init__(self,scene):
        self.scene = scene
        self.film = scene.textures[1]['arr'].reshape(8,F,F,4)
        self.maps = {k:np.asarray(Image.open(TEX/(k+'.png'))) for k in
                     ('albedo','normal','roughness','metallic','height','emissive')}

    def view(self,w,h,angles,clip,frame,margin=1.09,crop=None,follow=True):
        qs,_ = self.scene.collect_quads(clip,frame/24)
        R = bb.matrix_zyx(*angles).T
        if follow:
            # For close-ups track the soundbox, retaining the moving internal parts.
            data = self.scene.clips[clip][ROOT]
            R = bb.matrix_zyx(*bb.eval_channel(data['rotation'],frame/24,[0]*3))@R
        quads = [(p@R,uv,slot) for p,uv,slot in qs]
        view = pbr.camera([0,0,1],quads,w,h,margin)
        if crop:
            anchor,span = crop
            # Crop an already posed image using a point on the soundboard.
            data = self.scene.clips[clip][ROOT]
            pose = bb.matrix_zyx(*bb.eval_channel(data['rotation'],frame/24,[0]*3))
            pos = bb.eval_channel(data['position'],frame/24,[0]*3)
            pivot = np.array([0,6.9,1])
            center = ((np.asarray(anchor)-pivot)@pose.T + pivot + pos)@R
            scale = w/span
            view = np.diag([scale,-scale,1]),np.array([w/2-center[0]*scale,h/2+center[1]*scale,0])
            # Offscreen quads must not enter the local raster bounds.
            quads = [q for q in quads if (abs(q[0][:,:2].mean(0)-center[:2]) <=
                     np.array([w,h])/(2*scale)+np.ptp(q[0][:,:2],axis=0)/2).all()]
        mask,hits = pbr.raster(quads,view,w,h)
        maps = self.maps.copy()
        maps['emissive'] = np.zeros_like(self.maps['emissive'])
        maps['emissive'][:F,:F] = self.film[int(frame*10/24)%8,:,:,:3]
        return quads,view,mask,hits,maps

    def shot(self,w,h,angles,clip=IDLE,frame=0,**options):
        qs,cam,mask,hits,maps = self.view(w,h,angles,clip,frame,**options)
        x,y = hits[:,3:5].astype(int).T
        # The three-light rig already contains the GGX key, cool rim, fill and shadows.
        color,light = np.empty((2,len(hits),3),'f')
        for start in range(0,len(hits),540000):
            piece = slice(start,start+540000)
            color[piece],light[piece] = pbr.shade(qs,hits[piece],cam[0][:,2],maps,np.array([0.,0.,-1e6]))
        base = (maps['albedo'][y,x,:3].astype('f')/255)**2.2
        rough = maps['roughness'][y,x,None].astype('f')/255
        n = hits[:,11:]
        strip = (n@[.89,.38,-.21]).clip(0,1)[:,None]
        bounce = (n@[.45,-.71,.5]).clip(0,1)[:,None]
        fill = (n@[.02,.37,.92]).clip(0,1)[:,None]
        color += (base**.7)*(.21*fill*[.82,.97,1.12]+.21*bounce*[1,.71,.49])
        color += (base**.48)*strip**2*(1.02-rough*.55)*[.17,.35,.54]
        # Narrow blue-white kicker grazes the forward edge of the blade.
        skim = (n@[.975,-.14,-.12]).clip(0,1)[:,None]
        color += (.035+.14*(1-rough))*skim**3*[.48,.81,1.12]
        color *= (.965-occlusion(mask,hits,cam[0][0,0]))*[1.03,1.015,.995]
        live = light.any(1)
        color[live] = light[live]*1.74
        white = .63
        high = (color-white).clip(0)
        mapped = np.minimum(white,color)+(1-white)*high/(high+1-white)
        encoded = np.where(mapped<.00313,mapped*12.92,1.055*mapped**(1/2.4)-.055)
        rgb = np.array(backdrop(w,h))
        rgb[mask] = np.round(np.clip(255*encoded,0,255)).astype('uint8')
        im = Image.fromarray(rgb)
        if live.any():
            halo = np.zeros_like(rgb)
            halo[mask] = (light*210).astype('uint8')
            for r,gain in ((.32,.54),(.87,.35)):
                bloom = Image.fromarray(halo).filter(ImageFilter.GaussianBlur(cam[0][0,0]*r))
                im = ImageChops.add(im,bloom.point(lambda x:x*gain))
        return im


PAPER = '#0d151f'
WHITE = '#f4f2e9'
MUTED = '#aebdcb'
ACCENT = '#e4ad6b'
CYAN = '#81d9dc'


def text(canvas,xy,content,size,ink=WHITE,font='regular',anchor='lm'):
    names = {'title':'Baskerville.ttc','label':'DIN Alternate Bold.ttf',
             'regular':'Arial.ttf','mono':'Menlo.ttc'}
    for folder in ('/System/Library/Fonts/Supplemental','/System/Library/Fonts'):
        file = Path(folder)/names[font]
        if file.exists():
            face = ImageFont.truetype(str(file),size)
            break
    else:
        face = ImageFont.truetype('DejaVuSans.ttf',size)
    ImageDraw.Draw(canvas).text(xy,content,font=face,anchor=anchor,fill=ink)


def sheet(w,h,section,legend):
    page = Image.new('RGB',(w,h),PAPER)
    text(page,(49,80),"Usurper’s Growl",79,font='title')
    text(page,(644,85),'05    /    ZINOGRE   HUNTING   HORN',29,ACCENT,'label')
    text(page,(w-48,66),section,36,WHITE,'label','rm')
    text(page,(w-48,112),legend,22,MUTED,'mono','rm')
    return page


def panel(page,image,x,y,title,tag):
    page.paste(image,(x,y))
    text(page,(x+3,y+image.height+42),title,34,WHITE,'label')
    text(page,(x+image.width-4,y+image.height+42),tag,21,CYAN,'mono','rm')


def hero(s):
    # No type or layout overlays. One optical downsample to keep thin strings clean.
    im = s.shot(3000,4000,(12,-27,-39),PLAY,48,margin=1.078)
    im.resize((2592,3456),Image.Resampling.LANCZOS).save(PRE/'pbr_hero.png')


def showcase(s):
    page = sheet(3264,2542,'FORM AND DETAIL','4 px / BB     ·     426 cubes')
    for i,(title,tag,angles,clip,frame,crop) in enumerate([
        ('Soundboard','01   /   REST   +Z',(0,0,-46),IDLE,0,None),
        ('Mane and spine','02   /   REAR',(-14,-153,56),IDLE,0,None),
        ('Rigid back carry','03   /   FULL LENGTH',(0,-171,0),CARRY,0,None),
        ('Throat and bridge','04   /   RECITAL',(3,-17,-63),PLAY,48,((-.3,-14.9,1.4),24.7)),
        ('Horn and scale','05   /   TREBLE EDGE',(-15,-25,-52),IDLE,0,((5.8,-20.46,1.),20.4)),
        ('Machine heads','06   /   CROWN',(8,-17,-19),IDLE,0,((.22,21.92,.02),16.4))
    ]):
        w,h=1040,1070
        im = s.shot(w,h,angles,clip,frame,crop=crop,margin=1.083,follow=clip!=CARRY)
        panel(page,im,48+i%3*1064,166+i//3*1172,title,tag)
    page.save(PRE/'showcase_sheet.png')


def motion_sheet(s):
    page = sheet(3600,1620,'CARRY TO RECITAL','24 fps     ·     5 clips')
    poses = [
        ('Rigid Back Carry',CARRY,0,(3,-151,8),(5,156,105),(0,1,0),19.2,'BOUND GRIP'),
        ('Unsheathe Swing',DRAW,26,(2,1,18),(10,-22,-78),(0,.4,2.6),17.8,'NECK AND HEEL'),
        ('Combat Poise',IDLE,24,(-5,-12,-14),(0,0,-50),(-6.06,-11.89,3.46),13.2,'REEDS  /  DORMANT'),
        ('Recital Peak',PLAY,48,(3,-22,17),(0,0,-50),(-6.06,-11.89,3.46),13.2,'REEDS  /  PEAK'),
        ('Rigid Sheathe Return',STOW,48,(0,16,-11),(9,-18,-76),(0,6,2),19.2,'STRAIGHT FRETBOARD')
    ]
    for i,(label,clip,f,angle,close,focus,span,note) in enumerate(poses):
        x = 46+i*706
        im = s.shot(684,960,angle,clip,f,margin=1.1,follow=False)
        panel(page,im,x,165,'0'+str(i+1)+'   '+label,'F'+str(f).zfill(2))
        detail = s.shot(684,340,close,clip,f,crop=(focus,span))
        page.paste(detail,(x,1212))
        text(page,(x,1583),note,21,MUTED,'mono')
    page.save(PRE/'morph_strip.png')


def channels(s):
    page = sheet(3200,2300,'SURFACE ATLAS','1024 × 1024     ·     OpenGL +Y')
    w,h = 758,746
    angles = (5,-11,-53)
    crop = ((.15,-14.35,1.),33.8)
    _,_,mask,hits,maps = s.view(w,h,angles,PLAY,48,crop=crop)
    x,y = hits[:,3:5].astype(int).T
    mer = np.asarray(Image.open(TEX/'mer.png'))
    plates = [
        ('Albedo','sRGB',maps['albedo'][y,x,:3]),
        ('Normal','+Y',maps['normal'][y,x]),
        ('Height','×12  /  midpoint 128',((maps['height'][y,x].astype(int)-128)*12+128).clip(0,255)),
        ('Roughness','linear',maps['roughness'][y,x]),
        ('Metallic','linear',maps['metallic'][y,x]),
        ('Emission','RGB  /  peak',maps['emissive'][y,x]),
        ('Packed MER','M  ·  E  ·  R',mer[y,x]),
        ('Studio','GGX',None)]
    for i,(title,tag,values) in enumerate(plates):
        if values is None:
            im = s.shot(w,h,angles,PLAY,48,crop=crop)
        else:
            pixels = np.broadcast_to(np.array([38,51,64],'B'),(h,w,3)).copy()
            pixels[mask] = values if values.ndim==2 else values[:,None]
            im = Image.fromarray(pixels)
        panel(page,im,48+i%4*782,165+i//4*842,title,tag)
    text(page,(48,1888),'Reed pulse',39,WHITE,'label')
    text(page,(3152,1888),'128 × 1024      /      8 FRAMES AT 10 FPS',24,ACCENT,'mono','rm')
    _,_,m,details,local = s.view(374,280,(-6,-14,-57),PLAY,48,crop=((-6.04,-11.92,3.65),8.15))
    x,y = details[:,3:5].astype(int).T
    for i,film in enumerate(s.film):
        image = np.full((280,374,3),[20,32,43],'B')
        lit = (x<F)&(y<F)
        base = local['albedo'][y,x,:3]*.26
        base[lit] = np.where(film[y[lit],x[lit],3,None]>0,film[y[lit],x[lit],:3],base[lit])
        image[m] = base
        page.paste(Image.fromarray(image),(48+i*390,1934))
        text(page,(48+i*390,2250),f'{i*100} ms',23,MUTED,'mono')
    page.save(PRE/'pbr_channels_sheet.png')


def publish(scene,motion_only=False):
    proof = Studio(scene)
    steps = (showcase,motion_sheet) if motion_only else (hero,showcase,motion_sheet,channels)
    for step in steps:
        print('Rendering',step.__name__,flush=True)
        step(proof)
