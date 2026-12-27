#!/usr/bin/env python3
"""Safi's Shattercrusher • offline pixel repaint, animation proof and GGX plates.
Run from any directory. The supplied V1 file is the authority for every vertex,
bone, key, face assignment and normalized texture coordinate.
"""
import ast
import base64
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import uuid

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
INPUT, TX, PRE = (ROOT / s for s in ('_inputs','Textures','Preview'))
SRC = INPUT/'v1_Safijiiva_Hammer.bbmodel'
OUT = ROOT/'Model/Safijiiva_Hammer_V2.bbmodel'
try:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
except ModuleNotFoundError:
    for other in ('BlockBench-Skill/_venv/bin/python3',
                  '.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3'):
        py = Path.home()/other
        if __name__ == '__main__' and py.is_file() and not py.samefile(sys.executable):
            os.execv(str(py), [str(py), '-B', *sys.argv])
    raise

sys.path.insert(0,str(INPUT))
import deai_mc_tex as craft
import preview_pbr as ggx
from preview_bbmodel_fast import BBScene, matrix_zyx, FACES, QUAD_ORDER

SIZES = (512,64,128)
STRIPS = ('hammer_eye_strip','hammer_veins_strip')
NAMES = ('albedo', *STRIPS, 'normal','height','mer','roughness','metallic','emissive')
BIND = {'albedo':'color','normal':'normal','height':'height','mer':'mer'}
GROUP = str(uuid.uuid5(uuid.NAMESPACE_URL,'Tass/06B/Shattercrusher/V2'))
PAD = 2
SIDE = ('east','west')
END = ('up','down')
def palette(s):
    return np.array([list(bytes.fromhex(c)) for c in s.split()],np.uint8)

# Steps follow the paint, with an independent height and surface recipe below.
COLORS = {
    'carapace':'481933 641d3c 85213f ab293e c83b40 e25648 fa845a',
    'eyelid':'481933 641d3c 85213f ab293e c83b40 e25648 fa845a',
    'obsidian':'19152a 25213a 322e4b 42405e 555274 706389 866c91',
    'bronze':'461e2b 72332a a4502d c67a36 eca84d ffd67d fff4c9',
    'leather':'47202a 5a2731 713032 853f35 9c523a a96042 b4744c',
    'pupil':'0e0919 140f22 1a1329 211932 2d2037 322941 39364e',
    'iris':'1f1429 441530 752037 b72b1e e3520b ff7308 ffa20e ffc42d ffe162 fff4a0 ffffe1',
    'crown':'37172c 551933 762035 9b2833 c53621 f35416 ff8922 ffb937 ffe077 fff6bd ffffe6',
    'violet':'472076 6020ae 782acc 8f36f5 a958ff c281ff e5acff fce0ff',
    'gold':'ed6221 ff9323 ffc034 ffdd56 fffc9a fff6cb'
}
PAL = {k:palette(s) for k,s in COLORS.items()}
BASE = {
    'leather':{'sinew'}, 'pupil':{'slit'}, 'eyelid':{'lid','lip_scale'},
    'obsidian':set('spur fang hook scute socket basalt tooth thorn sabre barb orbit hinge_bed boss scythe talon hook_tip'.split()),
}
def role(i,e,j):
    tag=e['name'][4:]
    if j:
        return {'orbit':'iris','gold':'gold','tongue':'violet','wisp':'violet'}.get(tag,'crown')
    if i in (2,3,4,5,7,9,18): return 'bronze'
    if tag in ('binding','keel'): return 'obsidian'
    return next((k for k,v in BASE.items() if tag in v),'carapace')

def faces(bb):
    for i,e in enumerate(bb['elements']):
        for side,f in e['faces'].items():
            j=f['texture']
            yield i,e,side,j,role(i,e,j),tuple(f['uv'])

def legacy(scene):
    """Recover missing V1 scalar PNGs using only the original pure paint functions.
    The old builder has top-level disk writes. Never import or run that script.
    Check its reconstructed RGB bytes against the embedded PNG before comparing.
    """
    source = (INPUT/'v1_build_safijiiva_hammer.py').read_text()
    recipe = ast.parse(source[source.index('ramps='):source.index('def materials():')])
    parts, layout = [], []
    for i,e in enumerate(scene.bb['elements']):
        parts.append((e,))
        for f,m in e['faces'].items():
            if m['texture']: continue
            x,y,r,b=m['uv']
            tag=e['name'][4:]
            style='red'
            if tag in ('sinew','slit','fissure'): style={'sinew':'wrap','slit':'pupil','fissure':'vein'}[tag]
            if tag in ('elbow','throat','marrow','ridge','chin','anvil','flank','occiput','canthus','knuckle','shutter'):
                style='wine'
            if tag in BASE['obsidian'] or tag in ('binding','keel'): style='coal'
            if tag in ('spur','hook','thorn','sabre','barb','talon','hook_tip') or i==9: style='horn'
            if i in (2,5,18): style='brass'
            if tag=='lid': style='upper' if e['origin'][1]>23 else 'lower'
            layout.append((i,f,x,y,r-x,b-y,style))
    env=dict(np=np,parts=parts,Z=-.5,Y=23,layouts=[layout])
    exec(compile(recipe,'<V1 paint>','exec'),env)
    a=env['atlas'](0,256)
    ref=scene.textures[0]['arr'][:,:,:3]
    assert np.array_equal(a[:,:,:3],ref), np.argwhere(np.any(a[:,:,:3]!=ref,2))[:8]
    return dict(albedo=ref,metallic=a[:,:,3],roughness=a[:,:,4],height=a[:,:,5],
                mer=np.stack([a[:,:,3],np.zeros_like(a[:,:,3]),a[:,:,4]],2),
                **{k:scene.textures[j]['arr'] for j,k in enumerate(STRIPS,1)})

def literal(s):
    return np.array([[int(c,16) for c in row] for row in s.split()],np.int16)

def join(a):
    """Retouch isolated tips before padding. Work on whole vectors for normals."""
    def index():
        return a if a.ndim==2 else craft._rgb_key(a)
    h,w=a.shape[:2]
    for _ in range(30):
        keys=index()
        solo=craft.singles(keys)
        checks=craft.checker(keys)
        if not (solo.any() or checks.any()): return a
        for y,x in zip(*np.nonzero(checks)):
            a[y,x]=a[y,x+1]
        for y,x in zip(*np.nonzero(solo)):
            opts=craft.neighbors(y,x,h,w)
            v=a[y,x].astype(int)
            a[y,x]=a[min(opts,key=lambda p: np.max(abs(a[p]-v)))]
    raise ValueError(('cluster',a))

def calm(a,minimum):
    # Compress rare extremes towards the local hue at clipped edges.
    for _ in range(8):
        join(a)
        main=np.bincount(a.ravel()).argmax()
        distance=abs(a-main)
        if (distance<=1).mean()>=minimum: return a
        outer=distance==distance.max()
        a[outer]+=np.sign(main-a[outer])
    raise ValueError('quiet band')

def brush(a,x,y,shape):
    for dy,row in enumerate(shape.split()):
        for dx,c in enumerate(row):
            if c!='.' and 0<=x+dx<a.shape[1] and 0<=y+dy<a.shape[0]:
                a[y+dy,x+dx]+=1 if c=='+' else -1

# Curved, open-ended sweeps. No closed outline or repeating fish-scale fill.
FEATHERS = (
    '....++++ ..++++.. ++...... .......- .....---',
    '.....++.. ...++++.. .++.....- ......--- ....---..',
    '...++++.. .+++..... .......-- ....----.',
    '...++.. .+++... ......- .....-- ...---.',
    '....+++++ ..+++.... ......--. ....---..',
)
def shell(i,e,f,w,h):
    tag=e['name'][4:]
    cx,cy,cz=e['origin']
    y,x=np.indices((h,w))
    u,v=(x+.5)/w,(y+.5)/h
    # Sample one object-space wash across the stepped cheek, poll and chin.
    corners=np.array([[e['to' if k&(1<<d) else 'from'][d] for d in range(3)]
                      for k in [FACES[f][q] for q in QUAD_ORDER]])
    p=(corners-e['origin'])@matrix_zyx(*e['rotation']).T+e['origin']
    X,Y,Z=(p[0]+u[...,None]*(p[3]-p[0])+v[...,None]*(p[1]-p[0])).transpose(2,0,1)
    normal=ggx.unit(np.cross(p[1]-p[0],p[3]-p[0]))
    light=normal@[.16,.79,-.34]
    bias={'anvil':-.7,'fissure':-1.3,'chin':-.4,'marrow':-.65,'throat':-.5,
          'canthus':-.42,'shutter':-.22,'knuckle':.13,'ram':.12,'tail':.32}.get(tag,0)
    base=2.76+light+bias+.135*(Y-23).clip(-7,7)-.062*Z+.30*np.cos(.72*Z+.53*Y-.46*abs(X))
    if cy<15:
        base=2.72+light+.12*(Y-cy)-.19*(Z-cz)+.35*np.cos(2.5*X+.65*Y)
    a=np.rint(base+.37-.61*v+.31*np.cos(4*u+3*v)).astype(np.int16)
    if f in SIDE and tag=='lid':
        # Raised swallowtail brow over an inset lip. The lower half recedes.
        a=literal("""
          22223333333333333333333333332222
          22333333334444444444433333333322
          33333344444445555555444444333333
          33344445555555544444455554443333
          34445555444444444444444455554433
          44555444444444433334444444455544
          44444444443333333333334444444444
          44444333333334444443333333344444
          44333333344444444444444333333344
          33333334444433333333344444333333
          33333444433333222223333344443333
          33334433333222222222223333444333
          33333333222222211222222233333333
          33222222222111111111112222222233
          22222211111111111111111111222222
          22111111111111100111111111111122""")
        if cy<23:
            a=np.maximum(0,a[::-1].copy()-1)
            brush(a,6,9,FEATHERS[1])
        else:
            a[2,13:17]=6
            a[3,9:13]=6
            brush(a,19,4,'...++ .+++... .....--')
    elif f in SIDE and tag=='lip_scale':
        a=literal('223334444444433322 333444455554444333 444443333333344444 322222111111222223')
        if cy<23: a=np.maximum(0,a[::-1].copy()-1)
    elif f in SIDE and tag=='knuckle':
        a=literal('22233333 23344443 33445544 34444334 34433333 23333222 22332211 11222111')
        if cy<23: a=np.maximum(0,a[::-1].copy()-1)
        if (cz>-.5)==(f=='east'): a=a[:,::-1].copy()
    elif tag=='ridge' and f=='up':
        a=literal("""
          3333444444443333 3344455555544433 3445555555555443
          4455544444455544 4554444334444554 4444433333344444
          4443333443333344 4433344444433334 3333444554443333
          3344455555544433 3445555445555443 4455444444445544
          4444444334444444 4444433333344444 4433333443333344
          4333344444433334 3334444444444333 3333333333333333""")
        a[2,5:9]=6
        a[3,3:6]=6
        a[9,7:10]=6
    else:
        if min(w,h)>=9:
            for k,(xx,yy) in enumerate(((.08,.09),(.54,.28),(.26,.64),(.71,.75),(.0,.42),(.36,.03))):
                if k>=max(1,min(6,w*h//104)): break
                brush(a,int(xx*w),int(yy*h),FEATHERS[(i+2*k+int(f=='north'))%5])
        elif h>=12 and w<=8:
            for k in (h//6, h*3//5):
                brush(a,0,k,'...++ .+++ ..-- --..')
        elif w>=9 and h>=4:
            brush(a,w//3-2,0,'..++++ +++... .....-- ...---')
        a=np.clip(a,0,5)
        if tag in ('poll','haunch','brow_cap','lip') and cy>23 and (normal[1]>.62 or (tag=='brow_cap' and f in SIDE)):
            a[1:2,w//4:w//4+max(2,w//6)]=6
            if h>=10: a[2,w//4-2:w//4+1]=6
    if tag in ('fork','elbow','flexor') and f not in END:
        brush(a,0,2,'....++++ ...++++. .+++.... ......-- ....---. ..---...')
        if h>12: brush(a,2,h-7,FEATHERS[2])
        a=np.clip(a,0,5)
    if f=='west' and tag in ('lid','lip_scale'): a=a[:,::-1].copy()
    return calm(np.clip(a,0,6),.68)

def stone(e,f,w,h):
    tag=e['name'][4:]
    cx,cy,cz=e['origin']
    y,x=np.indices((h,w))
    u,v=(x+.5)/w,(y+.5)/h
    t,d=(u,v) if h>=w else (v,u)
    sweep=t+.23*d+.07*np.cos(6*d)-.4
    shine=np.maximum(0,1-abs(sweep)*5)
    a=np.rint(2.32-t*.96-.75*d+1.73*shine+{'up':.82,'down':-.86,'south':-.38}.get(f,0)).astype(np.int16)
    if tag in ('orbit','boss','hinge_bed','basalt'): a-=1
    if tag in ('scythe','talon','hook_tip') and f in SIDE:
        a=literal({'scythe':'''
          222233334444 333344444433 344445533333
          333333322222 222222222111 111111110011''',
          'talon':'3344444433 4444555533 3333322222 2222111111',
          'hook_tip':'44 33 22 22'}[tag])
        if (cz>-.5)!=(f=='east'): a=a[:,::-1].copy()
        if cy<23: a=a[::-1].copy()
    elif tag in ('tooth','thorn','sabre','barb','spur','hook') and h>=8:
        if f in ('south','north') and (cx>0)==(f=='north'): a=a[:,::-1].copy()
        if cy<23: a=a[::-1].copy()
        if w>=6: brush(a,1,h//2,'...++ .+++.. ....--')
    elif tag=='hinge_bed' and f in SIDE:
        curve=abs(u-.5)**2*10
        a=np.rint(2.5-abs(y-3-curve)*.6-.6*v).astype(np.int16)
        if cy<23: a=a[::-1].copy()
    elif tag=='socket' and f not in END:
        a=literal('22223333333333332222 22333444433333333322 33333332222222333333 33222222211112222233 22211111100001111222 11112222222222221111')
    return calm(np.clip(a,0,5),.6)

def gild(i,f,w,h):
    y,x=np.indices((h,w))
    u,v=(x+.5)/w,(y+.5)/h
    if h==2:
        a=literal('34566322 35663211' if f in ('north','east') else '23455432 23443112')
    elif i==18 and f not in END:
        a=literal('344455566655544433 334456665443333322 223555433322111100 224433222334433322')
    else:
        # Broad hot brass reflection, slanted pale strike, then oxide and bounce.
        axis=x+.78*y-.6*w-.20*h
        a=np.full((h,w),3,np.int16)
        a[u+.58*v>1.02]=2
        a[u+.68*v>1.24]=1
        a[u+.76*v>1.38]=0
        a[abs(axis)<1.95]=4
        a[abs(axis)<1.28]=5
        a[(abs(axis)<.84)&(v<.8)]=6
        a[-1,w//2:]=3
        a[0,:max(2,w//3)]=5
    if f in ('west','south'): a=a[:,::-1].copy()
    if f=='down': a=np.maximum(0,a-2)
    return calm(a,.5)

def hide(f,w,h):
    if f in END: return np.full((h,w),2,np.int16)
    # A long folded hide winds continuously over the four panels. Linen pairs
    # follow the lap seam, with shorter crossing folds between the metal cuffs.
    y,x=np.indices((h,w))
    p=x+w*('south','east','north','west').index(f)
    line=y+p//2
    a=np.full((h,w),3,np.int16)
    a[(x>=6)|(x==0)]=2
    for k,cut in enumerate((0,10,21,31,43,54,65,75,85)):
        bend=line-cut
        a[(bend==0)|(bend==-1)]=1
        a[(bend==1)|(bend==2)]=4
        a[(bend==3)&(x<5)]=4
        a[(bend==4)&(x<3)]=3
        if k in (1,3,5,6):
            a[(bend==6)&(x>=4)]=2
    for t in (9,31,54):
        brush(a,0,t,'--..... ..--... ..++--. ....+++')
    for t in (6,21,44,59):
        brush(a,3,t,'..+++ ++... ..--.')
    a=np.clip(a,1,4)
    if f in ('east','west','north'):
        col=1 if f=='north' else 5
        for y0 in (10,15,19,27,32,37,42,50,55,59):
            a[y0:y0+2,col]=6
            a[y0+1:y0+3,col+1]=2
    for t in (3,6,22,45,61,65): a[t:t+2,:]=np.maximum(0,a[t:t+2,:]-1)
    return calm(a,.62)


def iris(f,frame):
    y,x=np.indices((32,32))
    u,v=x-15.5,y-15.5
    r=np.hypot(u,1.022*v)
    phase=math.tau*frame/8
    theta=np.arctan2(v,u)
    # The angular lengths of the radial fibres vary around the iris.
    stops=[0,1,2,0,-1,1,0,0,2,-1,0,1,1,-1,1,0,2,0,-1,1,0,0,1,-1,
           1,2,0,-1,1,-1,0,1,0,2,1,0,1,-1,1,0,1,1,-1,2,0,-1,0,0]
    sector=np.floor((theta/math.tau+.5)*48).astype(int)%48
    fibre=np.take(stops,sector)
    beat=np.cos(phase-.45*r+.32*np.sin(3*theta))
    ring=r+.32*np.sin(theta*6)+.19*np.cos(theta*9)
    a=np.rint(9.56-.462*ring+.66*beat+fibre*.72+.59*v/12).astype(np.int16).clip(3,9)
    a[ring>12.9]=3
    a[ring>13.8]=2
    a[ring>14.45]=1
    a[ring>15.6]=0
    a[(r<10.5)&(abs(u)<2.3)]=9
    a[(r<7)&(abs(u)<1.55)]=10
    # Stepped corneal reflection. The actual pupil is three articulated cubes.
    a[6:8,9:13]=10
    a[7:10,8:11]=10
    a[9:11,11:13]=9
    a[21,22:25]=9
    a[22,21:23]=8
    if f=='west': a=a[:,::-1].copy()
    return join(a)

# Each path is a stroke with a hand-set radius. The hot centre twists left,
# leaving two long angular cells and a branching fan above and below.
TREE = [
    (1.55,[(11,26),(12,22),(16,18),(14,14),(16,10),(14,7),(15,3)]),
    (1.23,[(11,26),(15,28),(15,31),(12,35)]),
    (1.06,[(14,28),(20,24),(20,21),(16,18),(18,15),(21,13),(22,9),(26,6)]),
    (.96,[(14,15),(10,13),(9,9),(5,6),(3,1)]),
    (.82,[(10,13),(6,15),(6,18),(2,21),(0,20)]),
    (.93,[(11,24),(7,23),(5,20),(2,18)]),
    (.72,[(20,22),(25,20),(27,16),(29,15)]),
    (.7,[(18,26),(23,28),(25,32),(29,34)]),
    (.82,[(21,13),(24,14),(28,10),(29,7)]),
    (.72,[(9,10),(14,8),(11,4),(8,4),(7,0)]),
    (.73,[(15,6),(19,4),(20,1)]),
    (.72,[(9,10),(5,11),(0,7)]),
    (.63,[(21,10),(19,6),(20,4),(24,2)]),
    (.64,[(7,23),(6,27),(1,31)]),
    (.74,[(13,30),(9,30),(7,34)]),
    (.61,[(21,27),(19,31),(21,35)]),
    (.6,[(26,18),(29,22)]),
    (.58,[(5,15),(2,14),(0,12)]),
    (.65,[(11,25),(9,27),(7,27)])
]
STREAM=[
    (1.12,[(4,0),(5,4),(2,7),(3,10),(6,13),(5,16),(2,18),(3,21)]),
    (.67,[(2,7),(0,4)]),(.66,[(4,11),(7,8)]),(.67,[(4,16),(0,13)]),
    (.62,[(2,18),(0,21)])]
def path_field(x,y,paths):
    edge=np.full(x.shape,-100.)
    for radius,line in paths:
        for (x0,y0),(x1,y1) in zip(line,line[1:]):
            dx,dy=x1-x0,y1-y0
            fraction=((x-x0)*dx+(y-y0)*dy)/(dx*dx+dy*dy)
            s=fraction.clip(0,1)
            edge=np.maximum(edge,radius*.89-np.hypot(x-x0-s*dx,y-y0-s*dy))
    return edge

def lattice(f,w,h,frame):
    y,x=np.indices((h,w))
    shape=path_field(x,y,TREE if f=='north' else STREAM)
    radius=np.hypot(.84*(x-w/2),y-h/2)
    pulse=np.cos(math.tau*frame/8-.44*radius+.125*x)
    heat=1.12*pulse+np.maximum(0,2.2-.22*radius)
    a=np.rint(1.06+.55*np.cos(.36*x+.24*y)+.5*np.cos(.5*y-.24*x)).astype(np.int16)
    a[shape>-.97]=2
    a[shape>-.58]=3
    live=shape>-.04
    a[live]=np.rint(4.27+2.35*shape[live]+heat[live]).clip(4,10)
    a[(radius<2.3)&(shape>.26)]=10
    if f=='west': a=a[:,::-1].copy()
    return join(a)

def animate(i,e,f,w,h,m,k):
    if m=='iris': a=iris(f,k)
    elif m=='crown': a=lattice(f,w,h,k)
    elif m=='gold':
        a=np.full((h,w),(2,3,4,5,4,3,1,0)[(k+i)%8],np.int16)
    else:
        levels=np.linspace(1 if e['name'].endswith('tongue') else 2,6,h)
        if f=='up':levels[:]=1
        if f=='down':levels[:]=6
        flash=(0,1,1,2,1,0,-1,-1)[(k+i//2)%8]
        a=np.repeat(np.rint(levels[:,None]+flash),w,1).clip(0,7).astype(np.int16)
    return PAL[m][a]

def tangent(z):
    # Positive texture Y is up. Quantize the Sobel response in four-code steps
    # then retouch entire vectors, preserving unit length and tangent handedness.
    g=craft.normals(z)[:,:,:2].astype(float)-127.5
    g=np.rint(g/4)*4/127.5
    n=np.dstack([g,np.sqrt(1-(g*g).sum(2))])
    return join(np.rint(127.5*(n+1)).astype(np.uint8))

def paint(i,e,f,w,h,m):
    glow=np.zeros((h,w),np.uint8)
    if m in ('carapace','eyelid'):
        a=shell(i,e,f,w,h)
        # Keep the static spark in the roots of the retracting strike plate.
        if e['name'][4:] in ('ram','shutter') and f=='north':
            right=e['origin'][0]>0
            for yy,xx in [(8,0),(9,1),(10,2),(21,1),(22,0)]:
                col=xx if right else w-2-xx
                glow[yy,col:col+2]=146
                a[yy,col:col+2]=5
            a=calm(a,.65)
        z=np.take([123,125,127,128,130,132,134],a)
        if glow.any():
            # Retouch the seam as a single (relief, emission) tuple so packing
            # cannot separate one pixel from an otherwise identical pair.
            z[glow>0]=124
            z[glow==0]=np.maximum(125,z[glow==0])
            join(z)
            glow[z!=124]=0
            glow[z==124]=146
        rough,metal=152-3*(z-126),31+2*(z-126)
    elif m=='obsidian':
        a=stone(e,f,w,h)
        z=np.take([124,126,128,130,131,133],a)
        rough,metal=167-3*(z-126),0*a
    elif m=='bronze':
        a=gild(i,f,w,h)
        # The slash is reflected light. Only the bevel changes the relief.
        z=np.full_like(a,128)
        if h>=4:
            z[0,:]=131
            z[-1,:]=125
            if w>=8: z[1,:w//2]=130
        else: z[0,:],z[1,:]=130,127
        rough,metal=76-3*(z-128),224+(z-128)
    elif m=='leather':
        a=hide(f,w,h)
        z=np.take([122,124,126,128,130,131,132],a)
        rough,metal=217-2*(z-128),0*a
    else:
        a=np.zeros((h,w),np.int16)
        if f in END: a[:]=2
        z=np.full_like(a,128)
        rough,metal=a*0+116,a*0
    albedo=PAL[m][a]
    z=z.astype(np.uint8)
    rough=rough.astype(np.uint8)
    metal=metal.astype(np.uint8)
    emission=np.rint(albedo* (glow[:,:,None]/255)).astype(np.uint8)
    return dict(albedo=albedo,height=z,normal=tangent(z),roughness=rough,metallic=metal,
                emissive=emission,mer=np.dstack([metal,glow,rough]))

def blank(shape,value):
    a=np.asarray(value,np.uint8)
    return np.broadcast_to(a,(*shape,*a.shape)).copy()
def insert(arr,rect,tile):
    x,y,r,b=rect
    pads=[(PAD,PAD)]*2+[(0,0)]*(tile.ndim-2)
    arr[y-PAD:b+PAD,x-PAD:r+PAD]=np.pad(tile,pads,mode='edge')

def build(before):
    bb=copy.deepcopy(before.bb)
    bb['name']="Safi's Shattercrusher | Awakened Hammer • V2"
    bb['texture_groups']=[dict(uuid=GROUP,name='Safi • Crimson carapace',is_material=True)]
    bb['resolution']=dict(width=SIZES[0],height=SIZES[0])
    fields=dict(albedo=[41,22,42],normal=[128,128,255],height=128,roughness=160,
                metallic=0,emissive=[0,0,0],mer=[0,0,160])
    maps={k:blank((SIZES[0],)*2,v) for k,v in fields.items()}
    for j,name in enumerate(STRIPS,1):
        maps[name]=blank((8,SIZES[j],SIZES[j]),[25,14,33])
    for i,e,f,j,m,uv in faces(bb):
        region=e['faces'][f]['uv']=[2*n for n in uv]
        x,y,r,b=region
        if j==0:
            for k,a in paint(i,e,f,r-x,b-y,m).items():
                insert(maps[k],region,a)
        else:
            for k,arr in enumerate(maps[STRIPS[j-1]]):
                insert(arr,region,animate(i,e,f,r-x,b-y,m,k))
    bb['textures']=[]
    for idx,k in enumerate(NAMES):
        a=maps[k]
        if k in STRIPS:
            a=a.reshape(-1,a.shape[2],3)
            a=np.dstack([a,np.full(a.shape[:2],32,np.uint8)])
        elif k=='albedo': a=np.dstack([a,np.full(a.shape[:2],255,np.uint8)])
        path=TX/(k+'.png')
        craft.save_channel(path,'emissive' if k in STRIPS else k,a)
        h,w=a.shape[:2]
        uid=before.bb['textures'][idx]['uuid'] if idx<3 else str(uuid.uuid5(uuid.UUID(GROUP),k))
        tex=dict(id=str(idx),uuid=uid,name=path.name,internal=True,path='',file_format='png',
                 source='data:image/png;base64,'+base64.b64encode(path.read_bytes()).decode(),
                 uv_width=w,uv_height=w,width=w,height=h,visible=idx<3,render_mode='default')
        if k in BIND: tex.update(group=GROUP,pbr_channel=BIND[k])
        if k in STRIPS:
            tex.update(render_mode='emissive',fps=10,frame_time=2,frame_order_type='loop',frame_interpolate=False)
        bb['textures'].append(tex)
    OUT.write_text(json.dumps(bb,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n')
    return BBScene(OUT)


def defects(a):
    key=craft._rgb_key(a[:,:,:3]) if a.ndim==3 else a
    return int(craft.checker(key).sum()),int(craft.singles(key).sum())

def load_maps(v2):
    assert len(v2.bb['textures'])==len(NAMES)
    assert v2.bb['texture_groups'][0]['is_material'] is True
    data={}
    for idx,(tex,k) in enumerate(zip(v2.bb['textures'],NAMES)):
        assert tex['name']==k+'.png'
        path=TX/tex['name']
        assert base64.b64decode(tex['source'].split(',')[1])==path.read_bytes()
        assert tex['internal'] and tex['path']==''
        if k in BIND: assert tex['group']==GROUP and tex['pbr_channel']==BIND[k]
        n=SIZES[idx] if idx<=2 else SIZES[0]
        assert tex['uv_width']==tex['uv_height']==n
        a=np.asarray(Image.open(path))
        assert a.shape[:2]==(tex['height'],tex['width'])==(n*(8 if k in STRIPS else 1),n)
        if k in STRIPS:
            assert tex['render_mode']=='emissive' and tex['fps']==10 and tex['frame_time']==2
            assert tex['frame_order_type']=='loop' and not tex['frame_interpolate']
            assert np.all(a[:,:,3]==32)
        if k=='albedo':
            assert np.all(a[:,:,3]==255)
            a=a[:,:,:3]
        data[k]=a
    mer=data['mer']
    assert np.array_equal(mer[:,:,0],data['metallic']) and np.array_equal(mer[:,:,2],data['roughness'])
    assert np.array_equal(np.rint(data['albedo']*(mer[:,:,1:2]/255)).astype(np.uint8),data['emissive'])
    assert np.count_nonzero(mer[:,:,1])>0
    return data

def summarize(records):
    rgb=np.vstack([a for a,q,r,m in records])
    luma=rgb@[.2126,.7152,.0722]
    info=dict(faces=len(records),texels=len(rgb),delta_L_pct=round(float(np.ptp(luma))/2.55,4))
    if records[0][1] is not None:
        ratios=[q for a,q,r,m in records]
        info.update(quiet_pct=round(100*sum(q*len(a) for a,q,r,m in records)/len(rgb),4),
                    min_face_quiet_pct=round(min(ratios)*100,4))
    for index,k in [(2,'roughness'),(3,'metallic')]:
        if records[0][index] is not None:
            f=np.concatenate([item[index] for item in records])
            info[k]=dict(mean=round(float(f.mean()/255),6),u8=[int(f.min()),int(f.max())])
    return info

def audit(scene,images,new):
    report={}
    for k,a in images.items():
        check,solo=defects(a)
        report[k]=dict(atlas_checkers=check,atlas_orphans=solo,face_checkers=0,face_orphans=0,
                       inspected_texels=0,inspected_faces=0)
        if k in STRIPS:
            stack=np.split(a,8)
            report[k]['unique_frames']=len({f.tobytes() for f in stack})
            report[k]['per_frame_orphans']=[0]*8
            assert report[k]['unique_frames']==8
    n=[t['uv_width'] for t in scene.bb['textures'][:3]]
    masks=[np.zeros((d,d),np.int16) for d in n]
    defects_seen,totals,dets=[],{},[]
    dark=rims=0
    static=[k for k in images if k not in STRIPS]
    for i,e,f,j,m,rect in faces(scene.bb):
        x,y,r,b=rect
        assert PAD<=x<r<=n[j]-PAD and PAD<=y<b<=n[j]-PAD
        assert not e['faces'][f].get('rotation',0)
        dets.append((r-x)*(b-y))
        masks[j][y-PAD:b+PAD,x-PAD:r+PAD]+=1
        for k in ([STRIPS[j-1]] if j else static):
            stats=report[k]
            for frame,atlas in enumerate(np.split(images[k],8 if j else 1)):
                a=atlas[y:b,x:r]
                check,solo=defects(a)
                if check or solo: defects_seen.append((i,f,k,frame,check,solo))
                stats['face_checkers']+=check
                stats['face_orphans']+=solo
                stats['inspected_texels']+=a.shape[0]*a.shape[1]
                stats['inspected_faces']+=1
                if j: stats['per_frame_orphans'][frame]+=solo
                pad=[(PAD,PAD)]*2+[(0,0)]*(a.ndim-2)
                assert np.array_equal(atlas[y-PAD:b+PAD,x-PAD:r+PAD],np.pad(a,pad,mode='edge'))
                if new and k=='normal':
                    assert np.array_equal(a,tangent(images['height'][y:b,x:r]))
        if j:
            rgb=images[STRIPS[j-1]][y:b,x:r,:3].reshape(-1,3)
            rec=(rgb,None,None,None)
        else:
            rgb=images['albedo'][y:b,x:r,:3]
            if m in ('carapace','eyelid','leather','obsidian'):
                d,l=craft._edge_test(rgb)
                dark+=d
                rims+=l
            pixels=rgb.reshape(-1,3)
            # The old recipe has separate red and wine ramps, one per face.
            # Resolve each face against its own ramp before measuring quiet area.
            quiet=None
            if new:
                match=(pixels[:,None,:]==PAL[m]).all(2)
                assert match.any(1).all()
                steps=match.argmax(1)
            elif m in ('carapace','eyelid'):
                ramps=['2B0910 5E141D 962328 C84038 E36B52','210D18 461021 772029 AA3835 D45842',
                       '281122 480F18 852333 B54038 E26B48',
                       '21131D 391422 682631 943D38 BC6148','0E0B17 191623 292736 433A50 776283',
                       '111218 232531 3D4152 5A4A78 A598BA','361623 693128 A95434 E19656 FFCE83',
                       '090612']
                lut={tuple(c):idx for ramp in ramps for idx,c in enumerate(palette(ramp))}
                steps=np.array([lut[tuple(c)] for c in pixels])
            if new or m in ('carapace','eyelid'):
                quiet=float((abs(steps-np.bincount(steps).argmax())<=1).mean())
            rec=(pixels,quiet,images['roughness'][y:b,x:r].ravel(),images['metallic'][y:b,x:r].ravel())
            if i in (2,5,18): totals.setdefault('original_brass',[]).append(rec)
            if m in ('carapace','eyelid'): totals.setdefault('shell_combined',[]).append(rec)
        totals.setdefault(m,[]).append(rec)
    overlaps=sum(int((mask>1).sum()) for mask in masks)
    assert not overlaps and min(dets)>0
    geom=dict(faces=len(dets),det_positive=sum(d>0 for d in dets),min_det=min(dets),pad_px=PAD,
              uv_overlaps=overlaps,frame_sizes=n,nominal_px_per_bb=4 if new else 2)
    stats=dict(uv=geom,channels=report,materials={m:summarize(v) for m,v in totals.items()},
               height_range=[int(images['height'].min()),int(images['height'].max())],
               dark_frames=dark,matte_white_rims=rims,normal_min_blue=None)
    for key in ('atlas_checkers','atlas_orphans','face_checkers','face_orphans'):
        stats[key]=sum(a[key] for a in report.values())
    if new:
        z=images['normal']
        stats['normal_min_blue']=int(z[:,:,2].min())
        stats['normal_max_length_error']=round(float(abs(np.linalg.norm(z/127.5-1,axis=2)-1).max()),7)
        assert stats['normal_min_blue']>=248 and stats['normal_max_length_error']<.007
        assert stats['height_range'][0]>=120 and stats['height_range'][1]<=136
        assert not (dark or rims or defects_seen),(dark,rims,defects_seen[:12])
        assert not (stats['atlas_checkers'] or stats['atlas_orphans']),report
        mat=stats['materials']
        assert mat['shell_combined']['min_face_quiet_pct']>=65
        assert mat['bronze']['delta_L_pct']>=68
        assert .85<=mat['bronze']['metallic']['mean']<=.91
        assert 64<=mat['bronze']['roughness']['u8'][0]<=mat['bronze']['roughness']['u8'][1]<=87
        assert mat['leather']['metallic']['u8']==[0,0] and .82<=mat['leather']['roughness']['mean']<=.88
    return stats


def sat(centers,edges,i,j):
    """15 separating axes in the root's moving frame, including edge crosses."""
    a,b=edges[i],edges[j]
    axes=np.concatenate((a,b,np.cross(a[:,:,None,:],b[:,None,:,:]).reshape(-1,9,3)),1)
    lengths=np.linalg.norm(axes,axis=2)
    axes/=np.maximum(lengths[:,:,None],1.e-13)
    d=np.abs(np.einsum('ijk,ik->ij',axes,centers[i]-centers[j]))
    r=np.abs(axes@a.transpose(0,2,1)).sum(2)+np.abs(axes@b.transpose(0,2,1)).sum(2)
    return np.where(lengths>1.e-12,d-r,-np.inf).max(axis=1)

def motion(v1,v2):
    old,bb=v1.bb,v2.bb
    for k in ('groups','outliner','animations','meta','model_identifier'):
        assert old[k]==bb[k],k
    original=copy.deepcopy(bb['elements'])
    for e in original:
        for f in e['faces'].values():
            f['uv']=[u/2 for u in f['uv']]
    assert original==old['elements']
    cubes=bb['elements']
    assert len(cubes)==len(v2.elements)==143 and all(c['type']=='cube' for c in cubes)
    root=bb['outliner'][0]
    assert len(bb['outliner'])==1 and v2.groups[root['uuid']]['name']=='grip'
    assert all(g['rotation']==[0,0,0] for g in bb['groups'])
    where={}
    for node in root['children']:
        for key in node['children']:
            assert isinstance(key,str) and key not in where
            where[key]=v2.groups[node['uuid']]['name']
    assert set(where)==set(v2.elements)
    pivots={g['name']:np.array(g['origin']) for g in bb['groups']}
    active=set(v2.clips['dormant_idle'])-{'grip'}
    body=np.array([where[c['uuid']] if where[c['uuid']] in active else 'grip' for c in cubes])
    fx=np.char.startswith(body,'dragonfire_')|np.char.startswith(body,'ember_')
    assert fx.sum()==18 and fx[125:].all()
    orth=np.count_nonzero([c['rotation'] for c in cubes],axis=1)
    assert (orth[~fx]==0).sum()==79 and orth.max()==1
    eye=[np.subtract(c['to'],c['from'])[1:] for c in cubes if c['name'].endswith('_orbit')]
    claws=[sum(s.startswith('eye_claw_') and s.endswith('_'+side) for s in active) for side in 'LR']
    assert np.array_equal(eye,[[8,8],[8,8]]) and claws==[4,4]
    centers=np.array([e['origin'] for e in cubes],float)
    half=np.array([np.subtract(e['to'],e['from'])*.5 for e in cubes])
    assert np.allclose(centers,[(np.array(e['to'])+e['from'])/2 for e in cubes])
    edges=np.array([matrix_zyx(*e['rotation']).T for e in cubes])*half[:,:,None]
    ids={b:np.flatnonzero(body==b) for b in sorted(set(body))}
    lo,hi=centers-abs(edges).sum(1),centers+abs(edges).sum(1)
    inset=float(min((lo[fx]-lo[20]).min(),(hi[20]-hi[fx]).min()))
    assert inset>=.4
    # Inside a single bone the welds are intentional. Require a connected
    # graph of positive-depth contacts and measure every articulated barb.
    joined={('tooth','thorn'),('tail','barb'),('knuckle','scythe'),('scythe','talon'),
            ('talon','hook_tip'),('wisp','tongue')}
    ii,jj=np.triu_indices(len(body),1)
    same=body[ii]==body[jj]
    i,j=ii[same],jj[same]
    gap=sat(centers,edges,i,j)
    links=[set() for _ in cubes]
    joints=[]
    for x,y,d in zip(i,j,gap):
        if d>=-1.e-5:continue
        links[x].add(y)
        links[y].add(x)
        if (cubes[x]['name'][4:],cubes[y]['name'][4:]) in joined: joints.append(-d)
    for members in ids.values():
        reached=set()
        todo=[members[0]]
        while todo:
            p=todo.pop()
            reached.add(p)
            todo.extend(links[p]-reached)
        assert reached==set(members)
    assert len(joints)==35 and min(joints)>=.35
    i,j=ii[~same],jj[~same]
    required=set(body[~fx])-{'grip'}
    tests=poses=0
    depth=0.
    boundaries,tracks,clips={},{},{}
    for clip in bb['animations']:
        name=clip['name']
        n=round(clip['length']*24)
        assert clip['snapping']==24 and set(v2.clips[name])==active|{'grip'}
        channels={}
        count=0
        times=np.arange(n*16+1)/384
        for bone,chan in v2.clips[name].items():
            channels[bone]={}
            for kind,keys in chan.items():
                count+=len(keys)
                assert all(k['interpolation']=='linear' for k in keys)
                t=[k['time'] for k in keys]
                data=[[float(k['data_points'][0][d]) for d in 'xyz'] for k in keys]
                assert np.array_equal(t,np.arange(n+1)/24)
                channels[bone][kind]=np.stack([np.interp(times,t,col) for col in np.array(data).T],1)
        tracks[name]=channels
        clips[name]=dict(fps=24,frames=n,mode=clip['loop'],keys=count,poses=len(times))
        for sample in range(len(times)):
            c,h=centers.copy(),edges.copy()
            for bone in sorted(active):
                ch=channels[bone]
                pivot=pivots[bone]
                index=ids[bone]
                scale=ch['scale'][sample] if 'scale' in ch else 1.
                rot=ch['rotation'][sample] if 'rotation' in ch else [0.]*3
                pos=ch['position'][sample] if 'position' in ch else 0.
                mat=matrix_zyx(*rot)*scale
                c[index]=(centers[index]-pivot)@mat.T+pivot+pos
                h[index]=edges[index]@mat.T
            radius=abs(h).sum(1)
            live=radius.sum(1)>1.e-9
            if name=='dormant_idle': assert not live[fx].any()
            near=live[i]&live[j]&np.all(abs(c[i]-c[j])<=radius[i]+radius[j]+1.e-7,axis=1)
            a,b=i[near],j[near]
            d=sat(c,h,a,b)
            assert np.all(d>=-1.e-6),(name,sample,d.min())
            touch=abs(d)<1.e-7
            attached=set(body[a[touch&(body[b]=='grip')]])|set(body[b[touch&(body[a]=='grip')]])
            assert required<=attached,(name,sample,required-attached)
            tests+=len(a)
            poses+=1
            depth=max(depth,float(-d.min()))
    for x,y in [(0,0),(0,1),(1,2),(2,2),(2,3),(3,0)]:
        first,last=list(clips)[x],list(clips)[y]
        err=max(float(abs(arr[-1]-tracks[last][bone][channel][0]).max())
                for bone,ch in tracks[first].items() for channel,arr in ch.items())
        tail=v2.collect_quads(first,clips[first]['frames']/24)[1]
        head=v2.collect_quads(last,0)[1]
        boundaries[first+' -> '+last]=max(err,float(abs(tail-head).max()))
    assert len(clips)==4 and poses==2500 and max(boundaries.values())==0
    return dict(cubes=len(body),structural=125,vfx=18,orthogonal_structural=79,orthogonal_pct=63.2,
                multi_axis=0,groups=len(v2.groups),eye_sizes_bb=np.asarray(eye).tolist(),claws_per_side=claws,
                edit_fx_inset_bb=inset,bounds_bb=[lo[~fx].min(0).tolist(),hi[~fx].max(0).tolist()],
                normalized_uv_and_geometry_match=True,hierarchy_match=True,animations_match=True,clips=clips,
                total_keys=sum(v['keys'] for v in clips.values()),boundary_max_abs=boundaries,
                collision=dict(poses=poses,hz=384,axes=15,interbody_pairs=len(i),sat_tests=tests,
                penetrations=0,detached=0,welds_measured=len(joints),minimum_weld_bb=float(min(joints)),
                roundoff_bb=depth,tolerance_bb=1.e-6,
                scope='Distinct moving bodies including visible VFX. Rigid welds use graph connectivity. '
                      'All movable structural bones must contact the chassis. Particles can fly free.'))


# Offline plates. Use the actual animated quads and atlas texels. Offsetting U
# puts each material on a separate virtual page without disturbing tangents.
def sample_view(scene,clip,frame,direction,size,anchor,scale,roll=0,origin=None,parts='all'):
    q,_=scene.collect_quads(clip,frame/24)
    if parts=='head': q=q[18*6:125*6]
    elif parts=='body': q=q[:125*6]
    elif parts=='haft': q=q[:20*6]
    quads=[(v,np.array(uv)+[j*1024,0],j) for v,uv,j in q]
    w,h=size
    view=ggx.unit(np.array(direction,float))
    right=ggx.unit(np.cross([0,1,0],view))
    up=np.cross(view,right)
    c,s=math.cos(math.radians(roll)),math.sin(math.radians(roll))
    matrix=np.stack([(c*right+s*up)*scale,(s*right-c*up)*scale,view],axis=1)
    offset=np.array([*(origin or (w/2,h/2)),0])-anchor@matrix
    # The supplied rasterizer expects quads to touch the viewport. Cull whole
    # offscreen quads before it slices its depth buffer (including detail crops).
    visible=[]
    for quad in quads:
        xy=(quad[0]@matrix+offset)[:,:2]
        if (xy.max(0)>0).all() and (xy.min(0)<[w,h]).all(): visible.append(quad)
    mask,hits=ggx.raster(visible,(matrix,offset),w,h)
    return quads,view,mask,hits

def surfaces(hits,images,frame):
    x,y=hits[:,3:5].astype(int).T
    j,x=np.divmod(x,1024)
    dynamic=j>0
    base=np.zeros((len(x),3),np.float32)
    response=dict(albedo=base,emissive=base.copy(),normal=blank((len(x),),[128,128,255]),
                  height=blank((len(x),),128),roughness=blank((len(x),),148),metallic=blank((len(x),),0))
    for k,a in response.items():
        if k in images:a[~dynamic]=images[k][y[~dynamic],x[~dynamic]]
    for idx,k in enumerate(STRIPS,1):
        pick=j==idx
        a=images[k]
        t=math.floor(frame*10/24)%8
        rgb=a[y[pick]+t*a.shape[1],x[pick],:3]
        base[pick]=rgb
        response['emissive'][pick]=rgb
    return response,dynamic

def linear(rgb):
    return np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)
def encode(lit):
    c=np.maximum(0,lit)
    upper=np.maximum(c-.67,0)
    c=np.minimum(.67,c)+.33*upper/(.33+upper)
    return np.rint(255*np.where(c<=.0031308,12.92*c,1.055*c**(1/2.4)-.055)).clip(0,255).astype(np.uint8)

def studio(quads,view,hits,maps,dynamic):
    p=hits[:,:3]
    frame=hits[:,5:].reshape(-1,3,3)
    geo=frame[:,2,:]
    n=ggx.unit(np.einsum('ni,nij->nj',maps['normal']/127.5-1,frame))
    color=linear(maps['albedo']/255.)
    em=linear(maps['emissive']/255.)
    metal=maps['metallic'][:,None]/255.
    rough=maps['roughness'][:,None]/255.
    nv=ggx.dot(n,view).clip(.03)
    f0=.04*(1-metal)+color*metal
    diffuse=color*(1-metal)
    k=(rough+1)**2/8
    alpha2=rough**4
    def direct(direction):
        half=ggx.unit(direction+view)
        nl=ggx.dot(n,direction)
        fresnel=f0+(1-f0)*(1-ggx.dot(half,view))**5
        D=alpha2/(ggx.dot(n,half)**2*(alpha2-1)+1)**2
        G=1/(4*(nv*(1-k)+k)*(nl*(1-k)+k))
        return nl*(diffuse*(1-fresnel)+fresnel*D*G)
    # Shadow-mapped softbox, violet kicker, and dim amber reflection card.
    sky=.5+.5*n[:,1:2]
    light=diffuse*(.24+.22*sky)*[.91,.85,1.28]
    light+=metal*color*(.72+.57*sky)*[1.16,1.02,.96]
    for vector,hue in [([.52,.98,-.79],[1.32,1.09,.92]),
                       ([-.45,.64,.78],[.80,.79,1.64]),
                       ([.60,-.32,.76],[.31,.18,.36])]:
        direction=ggx.unit(np.array(vector))
        sun=ggx.visibility(quads,p,geo,direction)
        light+=direct(direction)*sun*hue
    # Short-distance coloured spill at the eye, the split and the near runoff.
    for source,energy,tint in [([5.5,23.4,-.5],10,[1,.36,.048]),
                               ([0,23.4,-9.3],11,[1,.26,.04]),
                               ([5.5,23.3,-7],3.4,[1,.19,.025])]:
        d=source-p
        fall=energy/(np.sum(d*d,1,keepdims=True)+4)
        light+=np.minimum(.4,direct(ggx.unit(d))+.075*color)*tint*fall
    light+=em*1.45
    # The lacquered slit has an almost black body. Limit the reflection of the
    # iris softbox in this recess so its silhouette survives the local bloom.
    slit=(maps['albedo'].max(1)<=41)&(maps['roughness']==116)
    light[slit]=color[slit]*.86+.045*light[slit]
    light[dynamic]=em[dynamic]*1.16
    return light,em

FONTDIR=Path('/System/Library/Fonts')
def font(sz,style='sans'):
    name,idx={'sans':('Avenir Next',5),'bold':('Avenir Next',2),'title':('Supplemental/Baskerville',0),
              'cn':('Hiragino Sans GB',0),'mono':('Menlo',0)}[style]
    try:return ImageFont.truetype(str(FONTDIR/(name+'.ttc')),sz,index=idx)
    except OSError:
        try:return ImageFont.truetype('DejaVuSerif.ttf' if style=='title' else 'DejaVuSans.ttf',sz)
        except OSError:return ImageFont.load_default(size=sz)

def label(draw,xy,words,sz,style='sans',fill='#efdfcf',anchor='la'):
    draw.text(xy,words,font=font(sz,style),fill=fill,anchor=anchor)
def diamond(draw,x,y,r,fill):
    draw.polygon([(x,y-r),(x+r,y),(x,y+r),(x-r,y)],fill=fill)

def hero(scene,images):
    w,h=1440,1800
    anchor=(802,506)
    frame=8
    quads,view,mask,hits=sample_view(scene,'awakened_eye_loop',frame,[1,.40,-.75],(w,h),
                                     [0,23,-.5],41,28,anchor)
    assert not (mask[:12].any() or mask[-12:].any() or mask[:,:12].any() or mask[:,-12:].any())
    maps,dynamic=surfaces(hits,images,frame)
    light,emission=studio(quads,view,hits,maps,dynamic)
    y,x=np.ogrid[:h,:w]
    u,v=(x-anchor[0])/w,(y-anchor[1])/w
    field=np.exp(-6*(u*u+v*v))
    amber=np.exp(-17*((u-.23)**2+(v-.06)**2))
    violet=np.exp(-16*((u+.33)**2+(v+.03)**2))
    mist=np.exp(-((u+.79*v)/.21)**2-1.4*v*v)
    paper=np.array([14,13,24])+field[...,None]*[31,27,43]+amber[...,None]*[47,15,5]
    paper+=violet[...,None]*[17,18,41]+mist[...,None]*[16,12,16]
    bg=Image.fromarray(np.rint(paper).astype(np.uint8))
    pen=ImageDraw.Draw(bg)
    ox,oy=anchor
    for r,tint,arcs in [(476,'#644653',[(15,157),(179,345)]),(487,'#443043',[(42,123),(186,245)])]:
        for a,b in arcs:pen.arc((ox-r,oy-r,ox+r,oy+r),a,b,fill=tint,width=2)
    for angle in (16,157,179,345):
        theta=math.radians(angle)
        diamond(pen,ox+476*math.cos(theta),oy+476*math.sin(theta),5,'#ae7661')
    plate=linear(np.array(bg,np.float32)/255)
    plate[mask]=light
    g=np.zeros((h,w,3),np.uint8)
    g[mask]=np.rint(emission*255).astype(np.uint8)
    glow=Image.fromarray(g)
    for r,gain in [(9,.125),(36,.092),(94,.060)]:
        blurred=np.array(glow.filter(ImageFilter.GaussianBlur(r)),np.float32)/255
        plate+=gain*blurred*[1,.82,1]
    slit=(maps['albedo'].max(1)<=41)&(maps['roughness']==116)
    slitmask=np.zeros_like(mask)
    slitmask[mask]=slit
    plate[slitmask]=light[slit]+.028*(plate[slitmask]-light[slit])
    image=Image.fromarray(encode(plate))
    pen=ImageDraw.Draw(image)
    label(pen,(1326,1432),'06B    /    SAFI’JIIVA',24,'mono','#e9ac70','ra')
    label(pen,(1334,1486),'Shattercrusher',86,'title','#ffedce','ra')
    pen.line((856,1610,1318,1610),fill='#906349',width=2)
    diamond(pen,1324,1610,6,'#f5c181')
    label(pen,(1326,1641),'赤  龙  觉  醒  大  锤',30,'cn','#c49678','ra')
    image.save(PRE/'pbr_hero.png')



INK='#141321'
GOLD='#efb672'
LIGHT='#faebd9'
MUTED='#b9b3c1'
PANEL=(42,41,56)

def header(w,h,title,subtitle):
    image=Image.new('RGB',(w,h),INK)
    d=ImageDraw.Draw(image)
    diamond(d,63,47,8,GOLD)
    label(d,(87,33),'06B     /     SAFI’JIIVA                         '+subtitle,21,'mono',GOLD)
    label(d,(52,74),title,64,'title',LIGHT)
    label(d,(w-55,94),'赤  龙  觉  醒  大  锤',30,'cn','#ddb798','ra')
    d.line((55,166,w-55,166),fill='#60454a',width=2)
    return image,d

def flat_view(scene,maps,frame,direction,size,center,zoom,parts):
    clip='dormant_idle' if frame==0 else 'awakened_eye_loop'
    quads,view,mask,hits=sample_view(scene,clip,frame,direction,size,center,zoom,parts=parts)
    values,fx=surfaces(hits,maps,frame)
    geo=hits[:,-3:]
    # The two editions share this neutral diffuse pass with unlit strip RGB.
    lambert=.66+.35*ggx.dot(geo,ggx.unit(np.array([.63,1,-.53])))+.10*geo[:,1:2]
    lambert+=.14*ggx.dot(geo,ggx.unit(np.array([-1,.2,.1])))
    lambert[fx]=1
    out=blank((size[1],size[0]),PANEL)
    out[mask]=np.rint(values['albedo']*lambert).clip(0,255).astype(np.uint8)
    return Image.fromarray(out)

def compare(v1,v2,old,new):
    design=[
        (350,'Dormant',0,[1,.72,-1],[0,10.55,-.5],12.3,'body'),
        (470,'Closed lids',0,[1,.13,-.16],[0,23,-.5],22.8,'head'),
        (478,'Right eye',8,[1,.15,-.36],[0,23.1,-.5],23.1,'head'),
        (436,'Left eye',8,[-1,-.08,.19],[0,23.1,-.5],21.7,'head'),
        (396,'Crown lattice',8,[0,.06,-1],[0,23.1,-.5],26,'head'),
        (240,'Haft & cap',0,[1,.10,-.56],[0,.25,.15],20.7,'haft')]
    w=sum(spec[0] for spec in design)+110+(len(design)-1)*12
    image,d=header(w,1590,'Safi’s Shattercrusher','MATERIAL STUDY')
    for row,(scene,maps,badge,caption) in enumerate([(v1,old,'V1    BEFORE','2 px / BB'),(v2,new,'V2    AFTER','4 px / BB')]):
        top=245+row*646
        label(d,(56,top-58),badge,28,'bold',GOLD if row else MUTED)
        label(d,(w-56,top-51),caption,21,'mono',MUTED,'ra')
        x=55
        for width,title,frame,direction,center,scale,parts in design:
            shot=flat_view(scene,maps,frame,direction,(width,562),center,scale,parts)
            image.paste(shot,(x,top))
            if row:label(d,(x+width//2,top+579),title,24,'bold',LIGHT,'ma')
            x+=width+12
    d.line((55,1524,w-55,1524),fill='#60454a',width=2)
    label(d,(55,1541),'Matched orthographic views   /   Same lighting and poses   /   Particle layer hidden for detail',22,'sans',MUTED)
    label(d,(w-55,1544),'00   +   08 F     /     24 FPS',18,'mono',GOLD,'ra')
    image.save(PRE/'before_vs_after.png')

def channel_sheet(scene,maps):
    image,d=header(1800,2100,'Material channels','SURFACE & EMISSION')
    # One orthographic sample for all six passes. All three visible UV pages
    # participate. Animated faces carry no surface data, so use neutral values.
    frame=8
    size=(550,455)
    _,_,mask,hits=sample_view(scene,'awakened_eye_loop',frame,[1,.32,-.79],size,[0,23,-.5],21.7,parts='head')
    values,dynamic=surfaces(hits,maps,frame)
    _,_,grip_mask,grip_hits=sample_view(scene,'dormant_idle',0,[1,.05,-.50],(550,104),
                                        [0,-.6,0],22.3,90,parts='haft')
    grip,_=surfaces(grip_hits,maps,0)
    names=[('albedo','Albedo','sRGB'),('normal','Normal','TANGENT  +Y'),
           ('height','Height','12×  /  128'),('metallic','Metallic','LINEAR'),
           ('roughness','Roughness','LINEAR'),('emissive','Emission','RGB   /   03')]
    for idx,(k,title,detail) in enumerate(names):
        x,y=55+570*(idx%3),202+658*(idx//3)
        label(d,(x,y),title,28,'bold',LIGHT)
        label(d,(x+550,y+8),detail,18,'mono',GOLD,'ra')
        for data,coverage,top in [(values[k],mask,y+53),(grip[k],grip_mask,y+512)]:
            out=blank(coverage.shape,PANEL)
            if k=='height':data=np.clip(128+12*(data.astype(int)-128),0,255)
            if data.ndim==1: data=np.repeat(data[:,None],3,1)
            out[coverage]=data
            image.paste(Image.fromarray(out),(x,top))
    d.line((55,1515,1745,1515),fill='#60454a',width=2)
    label(d,(55,1540),'Iris & crown',33,'bold',LIGHT)
    label(d,(1745,1549),'08 FRAMES     /     10 FPS     /     0.80 S',20,'mono',GOLD,'ra')
    targets={}
    for i,e,f,j,m,uv in faces(scene.bb):
        if (m=='iris' and f=='west') or (m=='crown' and f=='north'):targets[m]=(j,uv)
    for k in range(8):
        xx=55+k*214
        d.rectangle((xx,1605,xx+191,2002),fill=PANEL)
        for m,yy in [('iris',1615),('crown',1786)]:
            j,(x,y,r,b)=targets[m]
            atlas=maps[STRIPS[j-1]]
            offset=k*atlas.shape[1]
            crop=Image.fromarray(atlas[y+offset:b+offset,x:r,:3])
            image.paste(crop.resize((crop.width*5,crop.height*5),Image.Resampling.NEAREST),(xx+96-crop.width*5//2,yy))
        label(d,(xx+96,1971),f'{k*100:03d} ms',17,'mono',MUTED,'ma')
    label(d,(55,2030),'Left iris shown without its moving pupil.  MER packs metallic, emission mask and roughness in R, G and B.',22,'sans',MUTED)
    image.save(PRE/'pbr_channels_sheet.png')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    if not __debug__:
        raise RuntimeError('Run without -O so that the audit assertions execute.')
    for p in [PRE,TX,OUT.parent]: p.mkdir(exist_ok=True)
    v1=BBScene(SRC)
    old=legacy(v1)
    baseline=audit(v1,old,False)
    assets=[OUT]+[TX/(name+'.png') for name in NAMES]
    build(v1)
    first=[digest(path) for path in assets]
    v2=build(v1)
    assert first==[digest(path) for path in assets], 'Non-deterministic model or texture'
    new=load_maps(v2)
    measured=audit(v2,new,True)
    proof=motion(v1,v2)
    compare(v1,v2,old,new)
    hero(v2,new)
    channel_sheet(v2,new)
    previews=[PRE/(name+'.png') for name in ('before_vs_after','pbr_hero','pbr_channels_sheet')]
    for p in previews:
        with Image.open(p) as im: im.verify()
    stats=dict(asset="06B • Safi's Shattercrusher",v1=baseline,v2=measured,geometry=proof,
        methods=dict(orphan='No identical 4-neighbor on the unpadded face. An entire 1x1 face is exempt. '
                            'Count all static files including MER, and both strips at all eight frames.',
                     checker='2x2 AB/BA with distinct A and B. Check entire PNGs as well as individual faces.',
                     quiet='Fraction within one hue-ramp step of the mode per face. Material mean weighted by texel area.',
                     delta_L='Peak-to-peak encoded Rec.709 luma divided by 2.55, in percent.',
                     dark_frames='Max RGB <= 36 on every perimeter pixel of a non-metal shell, lid, claw or leather face.',
                     matte_white_rims='Min RGB >= 220 anywhere on a matte or satin edge.',
                     baseline='V1 static scalar channels reconstructed from its supplied brush code. RGB match verified. '
                              'Roles shared across editions. original_brass isolates the two original rings and yoke.',
                     animated='Material statistics use frame 0. All frames included for defects and extrusion.',
                     preview='Offline nearest sampling. GGX portrait includes VFX. Comparison omits particles. '
                             'Sheet uses neutral data values on emissive-only faces and 12x height contrast.'),
        pbr=dict(native_group=GROUP,bindings=BIND,normal='+Y tangent',mer=['metallic','emission mask','roughness'],
                 standalone=['roughness','metallic','emissive'],embedded_png_count=len(NAMES),
                 strips={k:dict(frame_size=SIZES[j],frames=8,fps=10,interpolation=False,alpha=32)
                         for j,k in enumerate(STRIPS,1)}),
        deterministic_model_and_textures=True,
        sha256={str(path.relative_to(ROOT)):digest(path) for path in [SRC,Path(__file__).resolve(),*assets,*previews]})
    report=PRE/'deai_metrics.json'
    report.write_text(json.dumps(stats,ensure_ascii=False,indent=2,sort_keys=True,allow_nan=False)+'\n')
    print('PASS • V1 geometry, hierarchy and animations match •',proof['total_keys'],'keys')
    print('PASS •',proof['collision']['poses'],'poses •',proof['collision']['sat_tests'],'SAT tests • 6 exact joins')
    print('PASS • unpadded orphans',baseline['face_orphans'],'->',measured['face_orphans'],
          '• checkers',measured['face_checkers'],'• minimum normal B',measured['normal_min_blue'])
    print('PASS • deterministic model and nine embedded textures •',digest(OUT))

if __name__=='__main__':
    main()

