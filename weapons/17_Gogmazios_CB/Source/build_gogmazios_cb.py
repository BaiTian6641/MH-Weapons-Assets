"""Promised Abyss • Free 5.0 • run from any directory with NumPy and Pillow."""
import base64, io, json, math, sys, uuid
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '_inputs'))
import deai_mc_tex as tex
import preview_bbmodel_fast as bb
import preview_pbr as pbr

OUT, TEX = ROOT/'Preview', ROOT/'Textures'
FILE = ROOT/'Model/Gogmazios_CB_V2.bbmodel'
for folder in (OUT, TEX, FILE.parent):
    folder.mkdir(exist_ok=True)
ZERO = (0, 0, 0)
N, F = 640, 224
model = dict(meta=dict(format_version='5.0', model_format='free', box_uv=False),
             name='17 · Promised Abyss / 巨戟龙盾斧', model_identifier='gogmazios_cb_v2',
             resolution=dict(width=N, height=N), groups=[], elements=[], outliner=[],
             textures=[], texture_groups=[], animations=[])
tree, stock = {None:model['outliner']}, {}

def uid(label):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'promised-abyss/'+label))

def bone(name, parent=None, pivot=ZERO):
    tree[name] = []
    tree[parent].append(dict(uuid=uid(name), children=tree[name], isOpen=False))
    model['groups'].append(dict(name=name, uuid=uid(name), origin=pivot, rotation=ZERO, isOpen=False))
    return name

def block(group, name, mat, x, y, z, w, h, d, angle=0):
    tag = f'{name}_{len(model["elements"]):03}'
    mid = np.round([x,y,z], 6)
    half = np.array([w,h,d])/2
    part = dict(type='cube', name=tag, uuid=uid(tag), origin=mid.tolist(), rotation=[0,0,angle],
                to=(mid+half).tolist(), autouv=0, box_uv=False, faces={}, color=4)
    part['from'] = (mid-half).tolist()
    model['elements'].append(part)
    tree[group].append(part['uuid'])
    stock[tag] = (mat, int(w*4), int(h*4), int(d*4))

root = bone('promised_abyss')
case = bone('coffin_turn', root)
# Two cheeks and two guide rails. The sword passes through the empty rectangle.
for s in (-1,1):
    block(case,'bore_wall','iron',s*2.875,1.75,0,.5,13,1.75)
    block(case,'bore_lip','brass',s*2.875,7.75,0,.5,.75,1.75)
block(case,'forearm_bed','bed',0,1.75,-1.125,6.25,13,.5)
block(case,'flame_tablet','flame',0,1.75,1.125,5.25,12,.5)
for s in (-1,1):
    block(case,'tablet_jamb','brass',s*2.875,1.75,1.125,.5,13,.5)
    block(case,'tablet_end','iron',0,1.75+s*6.25,1.125,5.25,.5,.5)
    for y in (.375,6.125):
        block(case,'wing_slide','iron',s*3.8125,y,1.125,1.5,1,.5)

# Separate X pins. Positive X rotation lays both arches towards the head.
grip = bone('transverse_grip',case,(0,3,-2.25))
cuff = bone('open_cuff',case,(0,-3,-2.25))
for g,y in ((grip,3),(cuff,-3)):
    for s in (-1,1):
        block(case,'clevis','iron',s*2.5,y,-1.5,1.25,1.5,.25)
        block(g,'pivot','brass',s*2.5,y,-2.25,1,.75,.75)
        block(g,'arm','iron' if g==grip else 'leather',s*2.5,y,-3.5,.75,1,2.5)
        block(g,'heel','brass',s*2.5,y,-4.625,1,1,.75)
block(grip,'knuckle_bar','leather',0,3,-4.875,4.5,1,1)
for s in (-1,1):
    block(grip,'grip_stop','iron',s*2,3,-4.875,.5,1.25,1.25)
    block(cuff,'haunch','leather',s*2.125,-3,-5.125,1,1.25,1)
    block(cuff,'arch','leather',s*1.625,-3,-5.625,1.25,1.25,.75)
block(cuff,'bridle','leather',0,-3,-5.875,2.75,1.25,.75)
block(cuff,'buckle','brass',.375,-3,-6.25,1.75,1.5,.5)
block(cuff,'tongue','leather',.375,-3,-6.5,1.25,.75,.25)
block(cuff,'prong','brass',.75,-3,-6.625,1,.25,.25)

wings, cutters, blinds = [], [], []
for s,side in ((-1,'west'),(1,'east')):
    wing = bone('coffin_'+side,case,(0,6,0))
    wings.append((wing,s))
    def lid(name,m,x,y,z,w,h,d,a=0):
        block(wing,name,m,s*x,y,z,w,h,d,s*a)
    lid('lid','scriptL' if s<0 else 'scriptR',1.8125,0,1.875,3.5,24,.75)
    lid('mantle','blue',4.375,4,1.8,2.75,10.5,.5)
    lid('taper','blue',3.875,-4,1.75,1.5,7.5,.5)
    lid('shoulder','blue',4.5,8.625,1.85,2,6.25,.5,30)
    lid('lancet','blue',4.25,-2.5,1.9,2,17,.5,-12)
    lid('underside','blue',4.125,2.5,-1.875,1.75,13,.75)
    lid('rear_slope','blue',4.5,-2.5,-1.75,1.75,15,.5,-12)
    lid('rear_crown','blue',4.5,8.625,-1.75,1.75,6,.5,30)
    lid('rear_tail','blue',1.8125,-8.5,-1.875,3.5,7,.75)
    lid('rear_cap','blue',1.8125,10.25,-1.875,3.5,3.5,.75)
    lid('runner','iron',3.625,2,0,.75,11,1.5)
    for y in (-12,12):
        for z in (-1.625,1.625):
            lid('mouth','iron',1.9375,y,1.12*z,3.75,1.25,2)
            lid('mouth_bead','steel',2,y+math.copysign(.5,y),z,3.75,.5,1.5)
        lid('jaw','iron',3.125,y,0,1.25,1.25,1.5)
    # The live edge travels radially between the two cheeks of each rim.
    for label,x,y,a,length in (('brow',5.4375,9.125,30,7.5),('sickle',5.3125,-3,-12,18.75)):
        c,t = math.cos(math.radians(a)),math.sin(math.radians(a))
        hot = bone(label+'_'+side,wing,(s*x,y,0))
        cutters.append((hot,s*c,t))
        for z in (-1.625,1.625):
            lid('forge','iron',x,y,z,1.75,length,1.5 if a>0 else 1.75,a)
            lid('polish','steel',x+.625*c,y+.625*t,1.14*z if a>0 else 1.05*z,.5,length,2,a)
        lid('web','iron',x-1.125*c,y-1.125*t,0,.5,length-5,1.5,a)
        block(hot,'molten_bevel','bevel',s*x,y,0,1.5,length-2.5,1,a*s)
    # Four corner reliquaries and the two halves of the seal over the parting line.
    for x,y in ((4.375,5.625),(3,-2.5)):
        dx,dy = x-.375,y-1
        a = -math.degrees(math.atan2(dx,dy))
        length = 9 if y>0 else 7.75
        reach = length/(2*math.hypot(dx,dy))
        lid('chain','chain',.5+reach*dx,1+reach*dy,2.675,.75,length,.75,a)
        lid('clasp','iron',.5+1.84*reach*dx,1+1.84*reach*dy,2.7,1.25,.5,1,a)
        lid('boss','iron',x,y,2.75,2.5,2.5,1.25,45)
        lid('coin','brass',x,y,3.2,1.5,3.5,.75)
        lid('coin','brass',x,y,3.25,3.5,1.5,.75)
        lid('rim','brass',x,y,3.225,1.5,3.5,.75,45)
        lid('rim','brass',x,y,3.175,3.5,1.5,.75,45)
        lid('die','iron',x,y,3.55,2.75,1.75,.5)
        lid('die','iron',x,y,3.575,1.75,2.75,.5)
        lid('intaglio','seal'+str(2*(s>0)+(y>0)),x,y,3.675,2.25,2.25,.5)
    lid('keystone','iron',.5625,1,2.75,1,1.5,1)
    lid('knot','brass',.3125,1,3.25,.5,.75,.25)
    for k,(w,h,z,d,m) in enumerate(((2,2.5,2.75,1,'iron'),(1,4,2.75,1,'iron'),(1.75,3,3.25,.75,'brass'),
                       (1,4,3.25,.75,'brass'),(2,2,3.25,.75,'brass'),(1.5,3,3.625,.5,'sunL' if s<0 else 'sunR'))):
        lid('great_seal',m,.0625+w/2,8.625,z+k*.025,w,h,d)
    for sign in (-1,1):
        lid('sun_ray','brass',1.25,8.625+1.25*sign,3.3,1.5,.5,.75,-sign*45)
    lid('votive','edictL' if s<0 else 'edictR',.8125,4.25,2.375,1.5,4.5,.25)
    lid('epitaph','edictL' if s<0 else 'edictR',.8125,-5.75,2.375,1.5,8,.25)
    # Deep vial windows, with a single sliding damper bank per leaf.
    blind = bone('phial_shutters_'+side,wing)
    blinds.append(blind)
    for y in ((-2.25,2,6.25) if s<0 else (0,4.5)):
        x = 4.375
        lid('socket','iron',x,y,-2.375,2.25,3.75,.5)
        lid('phial','vial',x,y+.375,-2.75,1.25,2.25,.5)
        for sign in (-1,1):
            lid('bezel','iron',x+sign*.875,y,-2.94,.5,3.75,1.25)
            lid('cap','brass',x,y+sign*1.625,-3.75,2.25,.5,.5)
        block(blind,'damper','shutter',s*x,y-.25,-3.25,1,2,.25)

# A stepped double fuller. North and south have separate, upright inscriptions.
X,Y = 15,-6
sword = bone('sword',root,(X,Y,0))
tube = bone('extension_sleeve',sword,(X,Y-13,0))
staff = bone('extension_lance',tube,(X,Y-14,0))
def blade(label,m,x,y,z,w,h,d,a=0,g=sword):
    block(g,label,m,X+x,Y+y,z,w,h,d,a)

blade('fuller','chevron',0,10.5,0,3,21,1.25)
blade('spear','point',0,23,0,2,5,1)
blade('spire','blue',0,26.25,0,1,2.5,.75)
blade('tip','steel',0,27.5,0,.5,1,.5)
for s in (-1,1):
    blade('honed','steel',1.75*s,8.75,0,1,17.5,.75)
    blade('slant','steel',1.5*s,19.375,0,.75,5.75,.75,10*s)
    blade('point_edge','steel',.875*s,24.25,0,.75,6,.5,12*s)
    blade('heel','iron',1.75*s,2,0,1,4.25,1)
    blade('barb','brass',1.5*s,3,0,.5,3,1.5,-15*s)
    blade('shoulder','iron',1.375*s,-.875,0,1.25,2.25,1.75,22.5*s)
    blade('quillon','steel',2*s,-1.375,0,.75,2,1.25,30*s)
blade('bolster','iron',0,-.5,0,3.5,1.25,2.5)
blade('collar','brass',0,-1.125,0,2.75,.75,2.75)
for s in (-1,1):
    blade('ferrule','brass',0,-.25,s*1.25,1.75,1.75,.5,45)
    blade('brand','seal',0,-.25,s*1.625,1.25,1.25,.25)

# Two nested hollow grips surround a solid square lance. Only the lance carries the pommel.
def sleeve(g,y,h,size,m,name):
    r = (size-.25)/2
    for s in (-1,1):
        blade(name,m,0,y,s*r,size,h,.25,g=g)
        blade(name,m,s*r,y,0,.25,h,size-.5,g=g)

sleeve(sword,-7.375,11.75,2.25,'leather','gauntlet')
sleeve(tube,-7.75,12,1.5,'steel','piston')
sleeve(tube,-14,.75,2,'brass','piston_stop')
blade('rod','iron',0,-8.5,0,.75,12.5,.75,g=staff)
for y,h,w,m in ((-14.875,.75,1.5,'iron'),(-15.375,.5,2.25,'brass'),(-16,.75,1.5,'iron'),
                (-16.875,1.25,1,'steel'),(-17.625,.75,.5,'iron')):
    blade('pommel',m,0,y,0,w,h,w,g=staff)
for s in (-1,1):
    blade('pommel_fin','iron',s*1,-15.5,0,.75,1.5,.75,-s*35,staff)
for y in (-2,-12.625):
    sleeve(sword,y,1,2.75,'iron','socket')

# A half wheel with five hammer heads. The tread is tangent to the five spokes.
for a in (-72,-36,0,36,72):
    c,t = math.cos(math.radians(a)),math.sin(math.radians(a))
    def radial(label,m,r,w,h,d):
        blade(label,m,1.375+r*c,-8.375+r*t,0,w,h,d,a)
    radial('spoke','iron',2,4.5,.5,.75)
    radial('tyre','iron',4.25,1,3.25,1.25)
    radial('neck','steel',5,.75,.5,.75)
    radial('anvil','iron',5.625,.75,1.5,1.5)
    radial('stud','brass',6,.5,1,1)
blade('axle','iron',1.875,-8.375,0,1.25,1.25,2,45)
for s in (-1,1):
    blade('axle_cap','brass',1.875,-8.375,s*1,1,1,.5)

# Each spark has its own berth around the origin in the empty Edit-pose bore.
sparks = []
for i in range(10):
    x,y = i%5-2, (i//5-.5)*1.75
    g = bone('cinder_%02d'%i,root,(x,y,0))
    block(g,'coal','fire',x,y,0,.5,.75,.5,15*(-1)**i)
    block(g,'lick','fire',x+.0625,y+.5,0,.25,.5,.25,15*(-1)**i)
    sparks.append((g,x,y))

# Authored in frames. The return clip reads the same mechanism backwards.
idle, lock, burst, back = 'sns_idle','morph_to_axe','axe_saed_loop','morph_to_sns'
def timeline(clip,frames):
    tracks = {}
    model['animations'].append(dict(name=clip, uuid=uid(clip), length=frames/24, snapping=24,
        loop='loop' if clip in (idle,burst) else 'once', animators=tracks))
    def key(g,kind,keys):
        track = tracks.setdefault(uid(g),dict(type='bone',name=g,keyframes=[]))
        for f,v in keys:
            track['keyframes'].append(dict(channel=kind,time=f/24,interpolation='linear',
                uuid=uid(f'{clip}/{g}/{kind}/{f}'),data_points=[dict(zip('xyz',map(str,v)))]))
    def drive(g,kind,keys):
        if clip==back:
            keys = [(frames-f,v) for f,v in reversed(keys)]
        if clip in (idle,burst):
            v = keys[-1 if clip==burst else 0][1]
            keys = [(0,v),(frames,v)]
        key(g,kind,keys)
    P,R = 'position','rotation'
    if clip==idle:
        key(case,P,[(0,ZERO),(24,(0,.5,0)),(48,ZERO)])
        key(sword,P,[(0,ZERO),(24,(0,-.375,0)),(48,ZERO)])
    else:
        drive(case,R,[(0,ZERO),(10,ZERO),(17,(0,0,-35)),(28,(0,0,-160)),(34,(0,0,-180)),(72,(0,0,-180))])
        drive(sword,P,[(0,ZERO),(10,(3,-4,0)),(23,(3,-34,0)),(28,(2,-36,0)),
                       (36,(-15,-36,0)),(39,(-15,-35,0)),(49,(-15,-12,0)),
                       (52,(-15,-8.5,0)),(60,(-15,-8.5,0)),(68,(-15,-5.5,0)),(72,(-15,-5.5,0))])
    for i,g in enumerate((grip,cuff)):
        drive(g,R,[(0,ZERO),(2+3*i,ZERO),(12+3*i,(90,0,0)),(72,(90,0,0))])
    for i,g in enumerate((tube,staff)):
        drive(g,P,[(0,ZERO),(37+i*6,ZERO),(50+i*6,(0,-5.75,0)),(72,(0,-5.75,0))])
    for g,s in wings:
        drive(g,P,[(0,ZERO),(52,ZERO),(60,(3.5*s,0,0)),(72,(3.5*s,0,0))])
        drive(g,R,[(0,ZERO),(60,ZERO),(68,(0,0,9*s)),(72,(0,0,9*s))])
    for g in blinds:
        drive(g,P,[(0,ZERO),(56,ZERO),(66,(0,-1.625,0)),(72,(0,-1.625,0))])
    for g,c,t in cutters:
        drive(g,P,[(0,ZERO),(63,ZERO),(71,(1.375*c,1.375*t,0)),(72,(1.375*c,1.375*t,0))])
    if clip==burst:
        key(root,R,[(0,ZERO),(17,(0,0,-8)),(28,(0,0,-13)),(36,(0,0,7)),(44,(0,0,2)),(65,ZERO),(96,ZERO)])
        key(root,P,[(0,ZERO),(28,(0,1,0)),(36,(0,-1,0)),(44,ZERO),(96,ZERO)])
    for i,(g,x,y) in enumerate(sparks):
        if clip!=burst:
            key(g,'scale',[(0,ZERO),(frames,ZERO)])
            continue
        start = 6+i*3
        side = (-1)**i
        # Successive pairs start farther out so a new spark never catches its predecessor.
        if i<6:
            sx,sy = (10+1.75*(i//2))*side,(-8,-6,-7,0,1,-3)[i]
        else:
            sx,sy = side*(i-6),-4+i%3
        pos = (sx-x,sy-y,5)
        key(g,'position',[(0,ZERO),(start-1,pos),(start+16,(pos[0]+side*1.5,pos[1]+6,5.5)),
                          (start+38,(pos[0]+side*3,pos[1]+12,6)),(96,ZERO)])
        key(g,'scale',[(0,ZERO),(start,ZERO),(start+9,(1,1,1)),(start+23,(.75,1.5,.75)),
                       (start+36,ZERO),(96,ZERO)])

for clip,frames in ((idle,48),(lock,72),(burst,96),(back,72)):
    timeline(clip,frames)

# Pixel pigments. The last five hot chips are sulphur green and orange outer flame.
tex.RECIPES['cobalt'] = tex.Recipe('091027 0e1b3b 122951 173d77 1b519b 2766af 4180bb',(90,142),(110,151),46)
tex.RECIPES['forged_metal'] = tex.Recipe('100f1d 191827 242338 302f46 494862 70718a b0b5c4 67424b',*tex.STEEL,45,(3,))
tex.RECIPES['honed_blade'] = tex.Recipe('171625 22243b 333753 444f70 627394 869bb1 c3d3db 705260',*tex.STEEL,45,(2,))
tex.RECIPES['brass'] = tex.Recipe('402030 703533 9d512e c77b38 eaa648 f8ce79 ffeab3 b65e39',*tex.STEEL,45,(2,))
tex.RECIPES['ember'] = tex.Recipe('000000 421922 a8491e e68a34 ffcb58 fff19e fffff1 4b9957 a3f465 eaffbc ff6227 ff9b35',
                                  (84,112),(0,0),100,(2,4,5,3,4))
gilt = {'o':(132,130),'#':(133,131),'*':(134,132)}
wax = {'o':(2,127),'#':(3,130),'*':(4,132)}
runes = [('##.#.','.#.##','.###.','.#.#.','##.#.'),('..##.','###..','..###','..#..','.##..'),
         ('##.##','.###.','..#..','.###.','.#.#.'),('..#..','.###.','##.##','.#.#.','...##')]
def pigment(m,w,h,face,seed):
    b = tex.Brush(w,h,face,seed)
    x,y,u,v = b.x,b.y,b.u,b.v
    front = face=='south'
    if m=='bevel' and face not in ('north','south'):
        return tex.forged_metal(w,h,seed,face,'blade',glint=False)
    if m in ('fire','vial','bevel'):
        r = abs(u-.5) if h>=w else abs(v-.5)
        flow = np.sin(.42*y+seed)+.45*np.sin(.9*y+x*.25)
        b.dab(r<1,10,126)
        b.dab(r<.37+.075*flow,11,129)
        b.dab(r<.28+.09*flow,4,130)
        b.dab(r<.17+.09*flow,5,132)
        b.dab(r<.13+.05*flow,6,133)
        if m=='fire' and face in ('east','west'):
            b.dab(r<.34,5,130)
        return b.finish('ember')
    if front and m=='flame':
        # The tablet turns upside down as the lid opens. Draw from its spear end.
        a,j = x-w//2,h-1-y
        b.dab(abs(a)>=w//2-1,2,129)
        b.dab(abs(a)==w//2,3,130)
        arc = abs(a+np.rint(1.6*np.sin(j*.34))) + abs(j-26)*.36
        b.dab(arc<8.8,7,125)
        b.dab(arc<7,8,128)
        b.dab(arc<5.5,9,131)
        b.dab(arc<4,0,126)
        for sign in (-1,1):
            fork = a*sign
            b.dab((j<24)&(j>3)&(abs(fork-(24-j)*.35)<1.25),4,132)
            b.dab((j>29)&(j<43)&(abs(fork-(j-30)*.43)<1.3),3,129)
        b.dab((abs(a)<1.5)&(j>16)&(j<31),5,132)
        b.dab((abs(a)+abs(j-24)*.7)<3.25,4,131)
        b.dab((abs(a)+abs(j-24)*.75)<1.8,6,133)
        b.dab((a==0)&(j>5)&(j<46),0,125)
        return b.finish('ember')
    if front and m.startswith(('seal','sun','edict')):
        b.dab(x>=0,0,125)
        if m.startswith('seal'):
            b.stamp((w-5)//2,(h-5)//2,runes[int(m[4:] or 0)],wax)
            b.dab((abs(x-w//2)+abs(y-h//2)>=7),2,129)
        else:
            q = x if m.endswith('R') else w-1-x
            if m.startswith('sun'):
                b.dab((q+abs(y-5)<6)&(q+abs(y-5)>3),2,128)
                b.stamp(0,3,runes[1 if m.endswith('L') else 0],wax)
            else:
                b.dab((q==0)&(y>1)&(y<h-2),1,128)
                for j in range(2,h-4,7):
                    b.stamp(0,j,runes[(j//7+2*m.endswith('L'))%4],wax)
                if h>24:
                    b.dab(y>16,0,125)
                    b.dab((y>16)&(abs(2*q+y-26)<=1),3,130)
                    b.dab((q==0)&(y>17)&(y<h-2),4,131)
        return b.finish('ember')
    if m=='leather' and h>30 and w>4:
        wrap = (y+x//2)%9
        b.volume(2.45+1.35*np.sin(u*3.2),2*np.sin(u*3.2))
        b.dab(wrap<2,1,124)
        b.dab((wrap==2)&(x>2),4,131)
        return b.finish('tanned_leather')
    if m=='leather':
        return tex.tanned_leather(w,h,seed,face,'waxed')
    if m=='shutter' and face=='north':
        b.volume(2.4+.9*u,1-v)
        b.dab((x==1)|(x==2),3,130)
        b.dab((y==2)|(y==3),132,132)
        return b.finish('forged_metal')
    if m=='chain' and front:
        b.dab(x>=0,1,126)
        b.dab((y%6<4)&(x==0),4,131)
        b.dab((y%6>=4),3,130)
        b.dab((y%6<4)&(x==1),0,124)
        return b.finish('forged_metal')
    if m in ('blue','bed','chevron','point','scriptL','scriptR'):
        # Banded mineral folds. Each pair of sword faces reads from its own top left.
        q = w-1-x if m=='scriptL' else x
        phase = q+.28*y+2.7*np.sin(y*.135+q*.09)+.8*np.sin(y*.33)
        vein = np.sin(phase*.76)+.5*np.sin(.28*phase)
        shade = 3.2-v+(.3 if front else 0)
        b.volume(shade+.7*vein,2*vein)
        b.dab(vein< -1.27,1,125)
        b.dab((vein>1.25)&(v<.65),5,131)
        if m=='bed' and face=='north':
            r = abs(x-w//2)
            b.dab((r>=9)|(y<2)|(y>h-3),1,125)
            b.dab((r==10)&(y>2)&(y<h-3),4,131)
            b.dab((abs(r+abs(y-13)-6)<1)&(r>0),131,130)
            b.stamp(w//2-2,11,runes[1],gilt)
        if front and m.startswith('script'):
            b.dab((abs(q-(abs(y-13)+1)*1.35)<1)&(q>6)&(y<24),132,131)
            b.dab((abs(q*2-(y-49))<=1)&(q>7)&(y>60),1,125)
            for j in (30,38,46):
                b.stamp(7,j,runes[(j//4+int(m.endswith('L')))%4],gilt)
        if m in ('chevron','point') and face in ('south','north'):
            q = abs(2*x+1-w)//2
            for j in ([3,11] if m=='point' else [3,9,21,34,40,55,70]):
                b.dab((y-j-q>=0)&(y-j-q<2)&(q<w//2-1),133,131)
            if m=='chevron':
                for k,j in enumerate((15,28,48,62,77)):
                    b.stamp(3,j,runes[k%4],gilt)
        return b.finish('cobalt')
    return tex.forged_metal(w,h,seed,face,{'brass':'brass','steel':'blade'}.get(m,'iron'),
                            glint=(m=='brass' or (m=='iron' and seed%7==0) or (m=='steel' and seed%3!=0)))

# Each face gets a fresh island. The animated material occupies the atlas's top left.
tiles,uvs = {},{}
for i,part in enumerate(model['elements']):
    m,w,h,d = stock[part['name']]
    for j,f in enumerate(bb.FACES):
        a,b = [(d,h),(w,d),(w,h)][j//2]
        tiles[part['name'],f] = pigment(m,a,b,f,i*11+j)

maps = {k:np.tile(np.uint8(v),(N,N,1)) if isinstance(v,list) else np.full((N,N),v,np.uint8)
        for k,v in dict(albedo=[16,15,29,255],normal=[128,128,255],height=128,metallic=0,
                        roughness=172,emissive=[0,0,0]).items()}
for lit,size in ((True,F),(False,N)):
    skyline = np.zeros(size,int)
    if not lit:
        skyline[:F] = F
    batch = [k for k,tile in tiles.items() if (tile.material=='ember')==lit]
    for k in sorted(batch,key=lambda k:tiles[k].size[::-1],reverse=True):
        w,h = tiles[k].size
        levels = np.lib.stride_tricks.sliding_window_view(skyline,w+5).max(axis=1)
        x = int(levels.argmin())
        y = int(levels[x])
        skyline[x:x+w+5] = y+h+5
        uvs[k] = [x+2,y+2,x+w+2,y+h+2]
        for name,src in tiles[k].maps.items():
            maps[name][y:y+h+4,x:x+w+4] = np.pad(src,[(2,2),(2,2)]+[(0,0)]*(src.ndim-2),'edge')
    print('Atlas',size,'used height',skyline.max())
for part in model['elements']:
    for f in bb.FACES:
        k = (part['name'],f)
        part['faces'][f] = dict(uv=uvs[k],texture=int(tiles[k].material=='ember'))
for k,v in maps.items():
    tex.save_channel(TEX/(k+'.png'),k,v)
audit = tex.audit_deai_textures(tiles,uvs=uvs,atlas={k:np.asarray(Image.open(TEX/(k+'.png'))) for k in maps})
(OUT/'deai_metrics.json').write_text(json.dumps(audit,indent=2)+'\n')
print(len(stock),'cubes',audit['faces'],'UV faces')

# Native PBR sets. Pulse each pigment as a whole, keeping its pixel clusters intact.
maps['mer'] = np.dstack([maps['metallic'],maps['emissive'].max(2),maps['roughness']])
tex.save_channel(TEX/'mer.png','mer',maps['mer'])
light = maps['emissive'][:F,:F]
strip = np.vstack([np.rint(light*gain).astype('uint8') for gain in (1,.96,.88,.8,.76,.82,.91,.97)])
strip = np.dstack([strip,np.where(strip.any(2),32,255).astype('uint8')])
tex.save_channel(TEX/'emissive_anim.png','emissive',strip)
for title in ('Obsidian iron & gold','Sulphur fire · 10 fps'):
    model['texture_groups'].append(dict(name=title,uuid=uid(title),is_material=True,material_config={}))
for name,channel in (('albedo','color'),('normal','normal'),('height','height'),('mer','mer')):
    for lit,size in enumerate((N,F)):
        pixels = maps[name]
        label = name+'.png'
        if lit:
            pixels = np.concatenate([pixels[:F,:F]]*8)
            label = 'sulphur_'+label
            if channel=='color':
                label,pixels = 'emissive_anim.png',strip
            if channel=='mer':
                pixels[:,:,1] = strip[:,:,:3].max(2)
        stream = io.BytesIO()
        Image.fromarray(pixels).save(stream,format='PNG')
        t = dict(name=label,uuid=uid(label),id=str(len(model['textures'])),internal=True,path='',
                 group=model['texture_groups'][lit]['uuid'],visible=True,file_format='png',pbr_channel=channel,
                 width=size,height=len(pixels),uv_width=size,uv_height=size,
                 render_mode='emissive' if lit and channel=='color' else 'default',
                 source='data:image/png;base64,'+base64.b64encode(stream.getvalue()).decode())
        if lit:
            t.update(fps=10,frame_time=2,frame_order_type='loop')
        model['textures'].append(t)
FILE.write_text(json.dumps(model,ensure_ascii=False,separators=(',',':'))+'\n')

# Gallery photographed from the saved timeline, with the supplied GGX studio.
scene = bb.BBScene(FILE)
arms = scene.bb['outliner'][0]
parts = arms['children']
def pose(clip,f,detail='all',roll=0):
    arms['children'] = {'shield':parts[:1],'sword':parts[1:2]}.get(detail,parts)
    qs,_ = scene.collect_quads(clip,f/24)
    if detail=='head':
        qs = [q for j in range(0,len(qs),6) if qs[j][0][:,1].mean()>-13.4 for q in qs[j:j+6]]
    turn = bb.matrix_zyx(0,0,roll).T
    return [(p@turn,u,t) for p,u,t in qs]

def photograph(qs,w,h,direction):
    view = pbr.camera(direction,qs,w,h,1.075)
    mask,hits = pbr.raster(qs,view,w,h)
    rgb,glow = pbr.shade(qs,hits,view[0][:,2],maps,np.array([-7,10,16]))
    rgb = rgb*1.16
    rgb = np.minimum(.7,rgb)+.30*np.maximum(rgb-.7,0)/(.3+np.maximum(rgb-.7,0))
    out = np.zeros((h,w,4),np.uint8)
    out[mask,:3] = np.rint(255*rgb**(1/2.2)).astype('uint8')
    out[mask,3] = 255
    bloom = np.zeros((h,w,3),np.uint8)
    bloom[mask] = (255*glow**.65).astype('uint8')
    return Image.fromarray(out),Image.fromarray(bloom)

# Layout and lettering
GOLD, PAPER, MIST = '#ecb467','#fff0cf','#b0c4d9'
fonts = Path('/System/Library/Fonts/Supplemental')
def type_on(im,x,y,line,pt=27,color=MIST,style=0,anchor='lm'):
    font = ImageFont.truetype(str(fonts/('DIN Alternate Bold.ttf','Baskerville.ttc','Songti.ttc')[style]),pt)
    ImageDraw.Draw(im).text((x,y),line,fill=color,font=font,anchor=anchor)

def paper(w,h):
    y,x = np.ogrid[:h,:w]
    a = np.exp(-3*((y/h-.43)**2+1.3*(x/w-.43)**2)).astype('float32')
    return Image.fromarray((np.array([10,13,25])+a[...,None]*[24,34,46]).astype('uint8'))

def mount(im,box,qs,v):
    x,y,w,h = box
    fig,heat = photograph(qs,w,h,v)
    field = im.crop((x,y,x+w,y+h))
    field.paste((3,6,15),(0,0,w,h),fig.getchannel('A').filter(ImageFilter.GaussianBlur(21)).point(lambda n:n*.6))
    field.paste(fig,mask=fig.getchannel('A'))
    rgb = np.asarray(field).astype('float32')
    for radius,strength in ((.008,.23),(.029,.19)):
        rgb += np.asarray(heat.filter(ImageFilter.GaussianBlur(h*radius)))*strength
    im.paste(Image.fromarray(rgb.clip(0,255).astype('uint8')),(x,y))

def plate(cols,rows,w,h,title,legend):
    width = w*cols+96
    im = Image.new('RGB',(width,h*rows+208),'#0d1220')
    type_on(im,55,55,'17    /    GOGMAZIOS     +     CHARGE BLADE',24,GOLD)
    type_on(im,52,116,title,60,PAPER,1)
    type_on(im,width-54,117,legend,26,MIST,0,'rm')
    return im

def card(i,cols,w,h,label,note):
    panel = paper(w-12,h-12)
    type_on(panel,26,40,f'{i+1:02}',24,GOLD)
    type_on(panel,77,40,label,30,PAPER)
    type_on(panel,26,h-52,note,23)
    return panel,(54+i%cols*w,168+i//cols*h)

hero = paper(2000,1440)
draw = ImageDraw.Draw(hero)
for r in (497,510):
    draw.ellipse((1410-r,664-r,1410+r,664+r),outline='#525059',width=2)
draw.line((80,98,860,98),fill='#8d765d',width=2)
type_on(hero,82,65,'17     /     G O G M A Z I O S       •       CHARGE BLADE',28,GOLD)
type_on(hero,77,179,'Promised Abyss',100,PAPER,1)
type_on(hero,85,266,'巨 戟 龙 盾 斧',36,GOLD,2)
mount(hero,(30,335,600,946),pose(idle,0,'shield',9),(-.27,.13,1))
mount(hero,(496,233,460,1075),pose(idle,0,'sword',-8),(.21,.09,1))
mount(hero,(870,25,1110,1365),pose(burst,38,roll=-34),(.32,.19,1))
type_on(hero,85,1360,'I      SWORD  &  SHIELD',25,GOLD)
type_on(hero,1915,1360,'II      SUPER AMPED ELEMENT DISCHARGE',25,GOLD,0,'rm')
hero.save(OUT/'pbr_hero.png')

sheet = plate(3,2,790,975,'Coffin lid & folding harness','PROMISED ABYSS     /     MECHANISM STUDIES')
studies = [
    (idle,0,'shield',(0,0,1),'Coffin lid   /   +Z','Five rune seals on crossed iron chains'),
    (idle,0,'shield',(0,0,-1),'SnS   /   −Z rear','Transverse grip   /   open cuff   /   five shuttered phials'),
    (idle,0,'shield',(.99,.48,-.64),'Deployed   /   rear quarter','Knuckle space 3 BB   /   cuff center clearance 4.125 BB'),
    (burst,43,'head',(.19,.1,1),'SAED   /   split wings','Piercing tip   /   sulphur tablet   /   molten cutters'),
    (burst,0,'head',(0,0,-1),'Axe   /   −Z rear','Grip and cuff folded 90°   /   five charged phials'),
    (burst,0,'head',(.99,.48,-.64),'Folded   /   rear quarter','Recessed grip and bridle clear of the blade channel')]
for i,(c,f,detail,v,label,note) in enumerate(studies):
    panel,xy = card(i,3,790,975,label,note)
    mount(panel,(10,75,758,800),pose(c,f,detail),v)
    sheet.paste(panel,xy)
sheet.save(OUT/'showcase_sheet.png')

strip_im = plate(6,1,466,950,'From seal to discharge','24 FPS     /     KEYED POSES     /     FIT TO PANEL')
steps = [(idle,0,'Sword & shield'),(lock,36,'Tip aligned'),(lock,48,'Dock & extend'),
         (lock,63,'Wings open'),(burst,38,'Molten SAED'),(back,72,'Return to SnS')]
for i,(c,f,label) in enumerate(steps):
    panel,xy = card(i,6,466,950,label,f'{c}     /     F{f:02}')
    mount(panel,(5,88,444,767),pose(c,f),(.14,.09,1))
    strip_im.paste(panel,xy)
strip_im.save(OUT/'morph_strip.png')

channels = plate(4,2,680,784,'Surface archive','640 × 640     /     4 PX PER BB     /     2 PX BLEED')
for i,(m,note) in enumerate([('albedo','sRGB   /   opaque'),('normal','Tangent space   /   +Y'),
    ('height','Relief'),('mer','R metal   /   G emission   /   B roughness'),('roughness','Linear'),
    ('metallic','Linear'),('emissive','RGB   /   peak'),('emissive_anim','8 frames   /   10 fps   /   224 × 224 each')]):
    panel,xy = card(i,4,680,784,m+'.png',note)
    if i==7:
        for j in range(8):
            frame = Image.fromarray(strip[j*F:(j+1)*F,:F,:3])
            panel.paste(frame.crop((0,0,F,104)).resize((310,144),Image.Resampling.NEAREST),
                        (18+j%2*324,86+j//2*156))
    else:
        panel.paste(Image.fromarray(maps[m]),(14,70))
    channels.paste(panel,xy)
channels.save(OUT/'pbr_channels_sheet.png')
