"""Blazing Rafel • W1.1. Run with Python 3, NumPy and Pillow. Uses the local BB reader."""
import base64, io, json, sys, uuid
from math import atan2, degrees, sin, cos, pi
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '_inputs'))
from preview_bbmodel_fast import BBScene, FACES, matrix_zyx, build_camera_basis, rasterize_scene

MODEL = ROOT / 'Model/ZohShia_LS_W1.bbmodel'
SHEET = ROOT / 'Preview/w1_silhouette_sheet.png'
WHITE, BONE, BLACK, VIOLET, ICE, ROSE = range(6)
colors = '#EBECE8 #A4A8BE #141622 #3A3466 #8A9AE8 #C93852'.split()
poses = ['drawn', 'sheathed_cocoon', 'iai_special']
parts, groups, nodes, scales = [], [], {}, {}
U = 1.22
def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'rafel/w1/' + key))

def point(p):
    return np.array(p)*U + [0,8,0]

def vec(x):
    return np.round(x, 6).tolist()

def bone(name, pivot, parent='blade', deploy=None):
    groups.append(dict(name=name, uuid=uid(name), origin=vec(point(pivot)), rotation=[0]*3, isOpen=False))
    nodes[name] = dict(uuid=uid(name), children=[])
    if parent:
        nodes[parent]['children'].append(nodes[name])
    if deploy:
        scales[name] = (point(pivot), deploy)
    return name

def cube(g, label, p, size, color, rot=(0,0,0)):
    center, half = point(p), np.array(size)*U/2
    if g in scales:   # uniform rest contraction around a point on the curved blade
        pivot, factors = scales[g]
        center, half = pivot+(center-pivot)/max(factors), half/max(factors)
    key = uid(f'{g}/{len(parts)}')
    x = color*4
    faces = {f:dict(texture=0, uv=[x+1,1,x+3,3]) for f in FACES}
    parts.append(dict(type='cube', name=label, uuid=key, origin=vec(center), rotation=vec(rot),
                      box_uv=False, autouv=0, faces=faces, to=vec(center+half), **{'from':vec(center-half)}))
    nodes[g]['children'].append(key)

def bar(g, name, a, b, w, d, c=WHITE, z=0, lap=.08, roll=0):
    x,y = np.subtract(b,a)
    cube(g,name, [*(np.add(a,b)/2),z], [np.hypot(x,y)+lap,w,d],c,[roll,0,degrees(atan2(y,x))])

def sweep(g, name, pts, widths, depths, c=WHITE, z=0):
    for a,b,w,d in zip(pts,pts[1:],widths,depths):
        bar(g,name,a,b,w,d,c,z, min(.22,w*.28))

def axis(x):
    return .0042*x*(x-33.8) if x > 0 else -.045*x

bone('blade', (-6,axis(-6),0), None)
g = bone('tsuka',(-6,axis(-6),0))
for i,(a,b,h) in enumerate([(-14,-10,.88),(-10,-5,1),(-5,.8,1.1)]):
    bar(g,'Obsidian haft',(a,axis(a)),(b,axis(b)),h,h*.88,BLACK,lap=.32,roll=16)
for i,x in enumerate([-13.1,-12.25,-11.36,-10.45,-9.45,-6,-4.92,-3.87,-2.82,-1.7]):
    h = 1.04+i*.026
    cube(g,'Folded binding',(x,axis(x),0),(.58 if i<4 else .35,h,h*.82),
         BONE if i in (1,4,5,8) else WHITE,(13,0,24 if i<5 else -27))
for s in (-1,1):
    bar(g,'Exposed vein',(-9.64,.3),(-6.05,.42),.14,.19,ICE,s*.43)
    cube(g,'Grip facet',(-7.86,.36,s*.45),(.59,.59,.25),VIOLET,(0,0,40))
    cube(g,'Grip glint',(-7.86,.36,s*.5),(.31,.31,.19),ICE,(0,0,40))
g = bone('spire',(-13,.6,0))
sweep(g,'Wylk thorn',[(-13,.58),(-15,.69),(-16.64,.77),(-18.3,.86),(-19.53,.94),(-20.85,1.01)],
      [1.09,.79,.51,.32,.22],[1.01,.74,.49,.31,.22],ICE)
for s in (-1,1):
    bar(g,'Spire flank',(-13.45,.53),(-17.68,.86),.33,.32,VIOLET,.26*s)
    sweep(g,'Twisted ferrule',[(-12.5,.57-.31*s),(-14.06,.65+.45*s),(-15.22,.7+.38*s),(-17.36,.8+.18*s)],
          [.66,.44,.22],[.64,.52,.33],WHITE if s==1 else BONE,.29*s)

# The white edge and the narrower, deeper ridge trace the same bow.
g = bone('sori',(0,0,0))
xs = [0,5,10,16,23,30,35,39]
heights = [2.28,2.05,1.85,1.63,1.46,1.32,1.23,1.4]
for i,(x,t) in enumerate(zip(xs,xs[1:])):
    h = (heights[i]+heights[i+1])/2
    d = 1.03-i*.09
    bar(g,'Solid heart',(x,axis(x)),(t,axis(t)),h*.83,d,WHITE,lap=.17)
    for f,w,depth,name in [(-.31,.47,.54,'Honed edge'),(.39,.28,.79,'Mune')]:
        a,b = [(k,axis(k)+f*heights[j]) for j,k in [(i,x),(i+1,t)]]
        bar(g,name,a,b,h*w,d*depth,WHITE,lap=.13)
    # Expose the dark central facet as the ivory mantle unfurls.
    mid = (t+x)/2
    spine_pivot = (mid,axis(mid),0)
    core = bone(f'core_{i}',spine_pivot,deploy=[1,20,20])
    if i>=3:
        cool = bone(f'wylk_{i}',spine_pivot,deploy=[1,20,1])
        warm = bone(f'iai_core_{i}',spine_pivot,deploy=[1,1,20])
    for s in (-1,1):
        if i>=2:
            bar(core,'Obsidian spine',(x,axis(x)),(t,axis(t)),.79*h,.22,BLACK,s*(d*.46+.12),lap=.13)
        else:
            bar(core,'Dark ground',(x,axis(x)),(t,axis(t)),h*.72,.19,BLACK,s*.48)
        if i>=3:
            for channel,tint in [(cool,ICE),(warm,ROSE)]:
                bar(channel,'Inner Wylk',(x,axis(x)+.09*h),(t,axis(t)+.09*h),.25*h,.21,tint,s*(d*.46+.16))
        bar(g,'Ground facet',(x,axis(x)+h*.13),(t,axis(t)+h*.13),h*.32,.14,BONE,s*d*.468,roll=s*9)

g = bone('habaki',(0,0,0))
for s in (-1,1):
    sweep(g,'Quillon',[(-1.32,.4*s),(.29,1.51*s),(2.1,1.23*s-.16),(4.4,1.18*s-.48),(7.88,.88*s-.84)],
          [.51,.62,.45,.31],[1.08,1.12,1.05,.98])
    sweep(g,'Calyx',[(-.14,.34*s),(.39,1.36*s),(1.2,1.78*s),(1.97,1.97*s)],
          [.79,.46,.19],[1.14,.76,.48])
    bar(g,'Throat',(-1.29,.12),(.66,.35*s),.81,.39,VIOLET,s*.42)
# One through-set crystal per eye. A single four-sided rim serves both faces.
for x,r in [(1.14,.94),(4.72,1.17),(8.12,.82),(10.79,.58),(12.83,.44),(14.37,.34)]:
    y = axis(x)
    depth = 1.02+.31*r
    bar(g,'Crystal bed',(x-r,y+.09*r),(x+r,y-.09*r),1.32*r,depth,VIOLET)
    for k in (-1,1):
        sweep(g,'Carved bezel',[(x-1.59*r,y+.15*r),(x+.09*k*r,y+.95*k*r),(x+1.60*r,y-.15*r)],
              [max(.19,.54*r)]*2,[depth+.22,depth+.20])

# Continuous belly below the short pierced dorsal crown.
g = bone('kissaki',(37,1,0))
belly = [(35,-.43),(37.55,-.16),(39.6,-.57),(41.8,-.48),(43.9,.03),(45.45,1.03),
         (46.58,2.34),(47.22,3.86),(47.49,5.47),(47.46,6.25)]
sweep(g,'Crescent lip',belly,[.43,.54,.51,.47,.42,.38,.35,.3,.22],[.29,.3,.32,.31,.29,.27,.25,.23,.21])
sweep(g,'Moon blade',[(35.8,.39),(38.2,.63),(40.4,.59),(42.44,.72),(44.3,1.28),
                       (45.75,2.14),(46.64,3.23),(47.15,4.74),(47.46,5.95)],
      [1.49,1.81,2.08,1.95,1.56,1.03,.56,.25],[.54,.57,.6,.55,.47,.36,.29,.22])
sweep(g,'Heel hook',[(39.48,.47),(38.38,-.47),(37.53,-1.08),(37.06,-1.58)],
      [.91,.59,.22],[.47,.34,.21])
sweep(g,'Pierced crest',[(34.86,.65),(38,1.69),(40.72,2.31),(43.27,2.55),(45.67,2.68),(46.62,3.46)],
      [.56,.48,.42,.38,.31],[.51,.49,.43,.38,.3])
for x,y,rise in [(38.76,1.73,1.06),(40.86,2.17,1.31),(43.16,2.35,2.02)]:
    sweep(g,'Dorsal barb',[(x-1.65,y-1.08),(x,y),(x+.86,y+rise*.49),(x+1.21,y+rise*.83),(x+1.36,y+rise*1.08)],
          [.67,.54,.34,.22],[.53,.45,.30,.21])
bar(g,'Vent return',(43.78,1.53),(45.56,2.66),.45,.42)
for s in (-1,1):
    sweep(g,'Fluted cheek',[(35.8,.43),(39.73,.35),(42.56,.73),(44.73,1.58),(46.25,2.83)],
          [.21,.52,.42,.18],[.16,.15,.13,.11],BONE,s*.25)
    for x,y in [(38.83,.43),(40.82,.52),(42.89,.81)]:
        bar(g,'Ivory flute',(x-1,y+.92),(x+.84,y-.47),.31,.16,WHITE,s*.296)

# Six long coils. The two strands travel in pairs and part at the shoulders.
stations = [-12.3,-10.45,-7.5,-3.7,2.4,10.7,17.7,22.95,27.05,31.1,35.17,41.04,46.18]
def spine(x):
    y = axis(x) if x<36 else np.interp(x,[36,39,42,44,46.32],[axis(36),.7,.85,1.27,2.98])
    return np.array([x,y,0])

def skin(x,strand):
    radius = np.interp(x,[-12.8,-7,-2,4,9,15,22,27,33,39,42,44,46.18],
                        [.33,1.10,1.74,2.57,2.86,2.44,1.47,1.32,1.45,2.09,2.09,1.77,.45])
    phase = pi*np.interp(x,stations,range(len(stations)))
    angle = phase - 1.55 + strand*(1.64+.085*cos(phase+1.8))
    n = np.array([0,cos(angle),sin(angle)])
    return spine(x)+radius*n,n,radius

def unit(v):
    return v/np.linalg.norm(v)

for strand in range(2):
    for half,(lo,hi) in enumerate(zip(stations,stations[1:])):
        steps = np.linspace(lo,hi,6)
        pivot = spine((lo+hi)/2)
        shell = bone(f'silk_{strand+1}_{half+1:02}',pivot,deploy=[1,24,24])
        for x,t in zip(steps,steps[1:]):
            a,b = skin(x,strand)[0],skin(t,strand)[0]
            _,n,r = skin((x+t)/2,strand)
            u = unit(b-a)
            v = unit(np.cross(n,u))
            normal = np.cross(u,v)
            rot = np.degrees([atan2(v[2],normal[2]),-np.arcsin(u[2]),atan2(u[1],u[0])])
            w = (.51+.57*r)*(1-.35*strand)*(1+.17*sin(x*.67+2*strand))
            depth = .28+.087*r
            length = np.linalg.norm(b-a)+depth*.39
            cube(shell,'Porcelain silk',(a+b)/2,[length,w,depth],WHITE,rot)


def clip(index,name):
    tracks = {}
    for g,(_,factors) in scales.items():
        pt = dict.fromkeys('xyz',str(factors[index]))
        key = dict(channel='scale',time=0,interpolation='step',uuid=uid(name+g),data_points=[pt])
        tracks[uid(g)] = dict(type='bone',name=g,keyframes=[key])
    return dict(uuid=uid(name),name=name,loop='hold',length=1,animators=tracks)

atlas = Image.new('RGB',(24,4))
for i,color in enumerate(colors):
    atlas.paste(color,(4*i,0,4*i+4,4))
buf = io.BytesIO()
atlas.save(buf,'PNG')
tex = dict(name='Rafel_W1.png',id='0',uuid=uid('palette'),width=24,height=4,uv_width=24,uv_height=4,
           source='data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode(),internal=True)
bb = dict(meta=dict(format_version='5.0',model_format='free',box_uv=False),name=MODEL.stem,
          resolution=dict(width=24,height=4),textures=[tex],elements=parts,groups=groups,
          outliner=[nodes['blade']],animations=[clip(i,p) for i,p in enumerate(poses)])
MODEL.write_text(json.dumps(bb,separators=(',',':')),encoding='utf8')
print(MODEL,len(parts),'cubes',flush=True)

# Orthographic views from the saved file. Rotate the studio with the camera.
scene = BBScene(MODEL)
data = [scene.collect_quads(p) for p in poses]
fonts = Path('/System/Library/Fonts/Supplemental')
sheet = Image.new('RGB',(2560,2810),'#202634')
draw = ImageDraw.Draw(sheet)
def text(x,y,label,size,face='Arial Bold',ink='#C6CFE8'):
    try:
        font = ImageFont.truetype(str(fonts/(face+'.ttf')),size)
    except OSError:
        font = ImageFont.load_default(size=size)
    draw.text((x,y),label,font=font,fill=ink,anchor='lm')

def shot(rect,caption,pose=0,view=(0,0,1),tilt=0,crop=None,hero=False):
    x,y,w,h = rect
    bg = (58,67,85) if hero else (50,59,77)
    quads,pts = data[pose]
    rot = matrix_zyx(0,0,tilt) @ np.array(build_camera_basis(np.array(view,dtype=float)))
    if crop:
        lo,hi = np.array(crop)*U
        pts = pts[(pts[:,0]>=lo)&(pts[:,0]<=hi)]
    q = [(p@rot.T,uv,t) for p,uv,t in quads if not crop or p[:,0].max()>lo-16 and p[:,0].min()<hi+16]
    spec = dict(res=[w*2,h*2],view=[0,0,1],margin=1.065 if not crop else 1.18)
    im = rasterize_scene(scene,q,pts@rot.T,spec,bg_rgb=bg)
    im = im.point(lambda a: min(a*1.21,202+(a-167)*.64)).resize((w,h),Image.Resampling.LANCZOS)
    sheet.paste(im,(x,y))
    text(x+26 if not caption.startswith("03") else x+w-232,y+28,caption,21)
    print(caption,flush=True)

text(50,68,'Blazing Rafel',74,'Georgia','#EBECE8')
text(555,76,'09    /    ZOH SHIA     +     LONG SWORD',24)
text(2090,76,'W1.1     /     SILHOUETTES',24)
for i,c in enumerate(colors[:5]):
    draw.rectangle((1620+65*i,53,1677+65*i,90),fill=c)
shot((40,134,2480,619),'01    /    DRAWN      3/4',view=(.58,-.32,1),tilt=-1,hero=True)
shot((40,767,2480,302),'02    /    FRONT     +Z')
shot((40,1083,2480,302),'03    /    REAR     −Z',view=(0,0,-1))
shot((40,1399,2480,151),'04    /    EDGE     +Y',view=(0,1,0))
shot((40,1564,1030,489),'05    /    KISSAKI',view=(-.12,.245,1),crop=(33,48))
shot((1084,1564,1436,489),'06    /    COLLAR',view=(-.34,.21,1),tilt=7,crop=(-4,15))
shot((40,2067,2480,356),'07    /    SHEATHED COCOON',1,view=(-.06,.26,1))
shot((40,2437,2480,334),'08    /    IAI SPECIAL',2,view=(-.2,-.34,1))
sheet.save(SHEET)
