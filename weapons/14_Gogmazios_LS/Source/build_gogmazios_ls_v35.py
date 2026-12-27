#!/usr/bin/env python3
"""Headsman's Hamus • V3.5 • run with /usr/bin/python3 -B on the project Mac.

The archived V3 is the geometry and keyframe source. This builder imports the
original modelling helpers, metal brushes and GGX studio from the same folder.
"""
import base64
from collections import Counter
from copy import deepcopy
import io
import json
import math
from pathlib import Path
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_gogmazios_ls_w1 as clay
import build_gogmazios_ls_v3 as v3
from build_gogmazios_ls_w1 import FE, INK as BLUE, AU, EDGE, FIRE, xyz, unit, normal, length
from build_gogmazios_ls_v3 import (tex, fast, pbr, vec, rot, parse, uid, save, store,
    pad, line, label, head, caption, IRON, INK, STEEL, HIDE, GOLD, COAL, BACK, DRAW, IDLE,
    CUT, RED, CLIPS, FPS, ROOT, OUT, T, P, BLACK, TEXT, CLOUD, GILT)

ARCHIVE=ROOT/'Model/Gogmazios_LS_V3.bbmodel'
PRIMARY='fire_blast'
RAMPS={
    'fire_blast':'8c180f d94f1c f2a33a fff1c8',
    'dragon_violet':'4c1248 a81e4a c44dff f0c4ff',
    'thunder_gold':'7a4c10 dca026 ffe15a fff9d6',
    'ice_cyan':'14486b 2ca9d4 8ee8ff e8fbff',
    'poison_green':'1b4d2e 45a86b 95e8b2 dcffea'}
N,F=1024,384
RINGS=(108,140,172,205)
VM=OUT.parent/'Variants'
VT=T/'Variants'
FACE=('south','north')

def forge_bells(f):
    f.group('bell_anvils',(0,-1.32))
    for angle in RINGS:
        axis=unit(angle)
        def point(radial,lateral=0):
            return xyz(0,-1.32)+axis*(10.32+radial)+normal(axis)*lateral
        f.block('throat',point(2.12),.52,1.38,1.50,FE,angle)
        f.block('waist',point(2.82),1.36,1.21,1.57,FE,angle)
        for side in (-1,1):
            f.bar('bell_flare',point(2.44,.42*side),point(4.03,1.11*side),
                  .55,1.81,FE,lap=.16)
        f.block('bowl',point(3.65),.94,1.92,2.11,FE,angle)
        f.block('bell_lip',point(4.20),.46,2.92,2.59,FE,angle)

def bend(y):
    # Position and tangent meet the unchanged grip axis at the guard.
    t=(y-9.44)/19.31
    return xyz(-.06-.77*t-3.74*t**3,-y)

def bridge(f):
    f.group('swept_neck',bend(20))
    yy=[9.44,15.35,18.66,21.56,24.24,26.34,29.15]
    width=[4.57,4.23,3.91,3.65,3.35,3.00]
    depth=[3.61,3.57,3.47,3.31,3.12,2.93]
    for i,(start,end) in enumerate(zip(yy,yy[1:])):
        a,c=bend(start),bend(end)
        w,d=width[i],depth[i]
        f.bar('forged_beam',a,c,w,d,BLUE,lap=.46)
        # Tapered black arrises keep the oblique outside edge continuous.
        for side in (-1,1):
            n=normal(c-a)/length(c-a)
            w2=width[min(i+1,5)]
            f.bar('edge_rail',a+n*side*(w*.5-.05),c+n*side*(w2*.5-.11),
                  .54,d-.22,FE,lap=.39)
    for y,w,d,ang in [(20.32,4.65,3.94,-13),(25.98,4.04,3.64,-25)]:
        f.block('hoop',bend(y),w,.68,d,FE,ang)
        f.block('rolled_lip',bend(y+.44),w+.14,.35,d+.14,FE,ang)
    f.group('incised_cheeks',bend(16))
    # Both inscription beds are keyed into the same armor, clearing the
    # surface by 0.012 BB. They recess under it while the weapon is carried.
    f.bar('seal_bed',(-.067,-3.72),(-.18,-10.28),6.79,4.264,BLUE)
    f.bar('vow_bed',bend(14.25),bend(20.10),3.62,3.635,BLUE)

def bind(f):
    # The lower lashing sweeps over the bend instead of a pivot or a pin.
    for side,name in ((1,'front'),(-1,'rear')):
        f.group('chains_'+name,(0,-9))
        route=[(2.82,-2.1,2.4),(3.58,-7.05,2.02),(-3.11,-12.61,1.84),
               (1.03,-16.50,1.76)]
        for points,counts in [(route,[2,3,2]),([(-3.54,-21.39,1.82),
                 (-.96,-25.04,1.63)],[2])]:
            for (x,y,z),(x2,y2,z2),count in zip(points,points[1:],counts):
                a=xyz(x,y)
                v=xyz(x2-x,y2-y)
                u=v/length(v)
                n=normal(u)
                pitch=length(v)/count
                turn=math.degrees(math.atan2(v[1],v[0]))
                yaw=-side*math.degrees(math.atan2(z2-z,length(v)))
                for j in range(count):
                    m=a+u*pitch*(j+.5)
                    h=z+(z2-z)*(j+.5)/count
                    for sign in (-1,1):
                        f.block('link_rail',m+n*sign*.643,pitch-.74,.57,.83,
                                FE,turn,side*(h+.16),yaw=yaw)
                        shift=sign*(pitch*.5-.455)
                        f.block('link_bow',m+u*shift,.54,1.58,.82,
                                FE,turn,side*(h+.19+shift*(z2-z)/length(v)))
                    if j:
                        f.block('cross_link',m-u*pitch*.5,1.57,.66,1.02,FE,
                                turn,side*(h+.34-(z2-z)*.5/count),yaw=yaw)
            for j,(x,y,z) in enumerate(points):
                f.block('staple',(x,y),1.49,1.43,1.14,FE,39,side*(z+.18))
                if len(points)==4 or j==1:
                    f.block('staple_key',(x,y),.78,.72,.62,FE,39,side*(z+.65))

def sculpt():
    m=json.loads(ARCHIVE.read_text())
    groups={g['name']:g['uuid'] for g in m['groups']}
    nodes={}
    def visit(item):
        if isinstance(item,dict):
            nodes[item['uuid']]=item
            for c in item['children']:visit(c)
    for item in m['outliner']:visit(item)
    # All former relief solids are discarded. Every face of the two
    # adjoining blade rails is sampled from one engraved field below.
    def remove(e):
        group,i,part=parse(e)
        return (group=='cinder_relief' or group.startswith('chains_') or
            (group=='execution_wheel' and part in ('spike_head','spike_edge','spike_tip')) or
            (group=='gorget' and (i in (3,4,9) or i>=14)) or
            (group=='axle' and part in ('fork','tear','prong')) or
            (group=='leather_haft' and 2<=i<=6))
    elements=[e for e in m['elements'] if not remove(e)]
    close={'chains_obverse','chains_reverse','cinder_relief'}
    # Keep the actual animation track. Its new inserts are fully inside
    # the grind in repose. At peak they reach the skin, not the dorsal bevel.
    sub=nodes[groups['fire_channels']]
    nodes[groups['crescent']]['children'].append(sub)
    m['groups']=[g for g in m['groups'] if g['name'] not in close]
    available={e['uuid'] for e in elements}
    for node in nodes.values():
        node['children']=[c for c in node['children'] if
              (c in available if isinstance(c,str) else c['uuid'] not in {groups[k] for k in close})]
    fresh=clay.Forge()
    fresh.group('haft',clay.KNUCKLE,None)
    forge_bells(fresh)
    bridge(fresh)
    bind(fresh)
    fresh.group('seam',(0,0))
    for e in elements:
        g,i,p=parse(e)
        if g=='crescent' and p=='hollow_grind':
            d=e['to'][2]*.865/.61
            e['from'][2]=-round(d,6)
            e['to'][2]=round(d,6)
            if i in (17,22,27,32):
                # Sink short, irregular slots into four actual bevel planes.
                angle=e['rotation'][2]
                dx,dy,width,slant={17:(1.19,-.39,1.94,7),22:(.28,-.49,3.06,-4),
                    27:(-.69,-.38,2.43,4),32:(-.73,-.34,1.82,-6)}[i]
                mid=e['origin'][:2]+unit(angle)*dx+normal(unit(angle))*dy
                fresh.block('root_vent',mid,width,.304,(2*d+.008)/1.089,
                            FIRE,angle+slant)
    for group,node in zip(fresh.groups[1:],fresh.outliner[0]['children']):
        if group['name']=='seam':
            sub['children']=node['children']
            continue
        nodes[groups['haft']]['children'].append(node)
        groups[group['name']]=group['uuid']
        m['groups'].append(group)
    m['elements']=elements+fresh.elements
    for clip in m['animations']:
        keys=[]
        for at,val in ([(0,.88)] if clip['name']==BACK else
                       [(0,.88),(20,.88),(24,1.)] if clip['name']==DRAW else [(0,1.)]):
            keys.append(dict(time=at/FPS,channel='scale',interpolation='linear',
                uuid=uid(clip['name']+str(at)+'/etch'),data_points=[dict(x='1',y='1',z=str(val))]))
        clip['animators'][groups['incised_cheeks']]=dict(name='incised_cheeks',type='bone',keyframes=keys)
    print('Sculpt',len(m['elements']),Counter(parse(e)[0] for e in m['elements']),flush=True)
    return m


# One 448 x 64 drawing, swept through the 70-degree arc. Coordinates measure
# angular travel and height up from the cutting line. The back reads from
# exactly the same steel, including the hairpin turns of the folded layers.
DYES=14
COLD=('0b1020 10192c 182344 20305a 2b3f73 344c78 425a80 '
      '151c28 232f3d 303f50 435164 56677b 73869a 9eaeb9')
COLDS=np.array([list(bytes.fromhex(k)) for k in COLD.split()],'B')
INK_H=np.array([122,125,127,128,129,130,131,122,125,126,128,130,131,133,123,127,131,133],'B')
ROUGH=np.array([172,166,157,151,148,142,136,138,130,123,116,108,100,94,126,113,104,97],'B')
METAL=np.array([27,32,37,43,51,56,61,171,181,190,200,208,215,222,186,197,209,219],'B')

def curl(anchors):
    # Interpolate the smith's control points. Tip pairs can meet at a cusp.
    p=np.array([anchors[0],*anchors,anchors[-1]],float)
    out=[]
    for i in range(1,len(p)-2):
        a,b,c,d=p[i-1:i+3]
        out.extend([.5*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t*t+
                  (-a+3*b-3*c+d)*t**3) for t in np.linspace(0,1,12,endpoint=False)])
    return np.array([*out,anchors[-1]])

def engrave():
    # Extra drawing resolution is reduced by the 8 px/BB blade UVs.
    k=3
    y,x=np.indices((70*k,452*k),dtype='f')/k
    y-=3
    x-=2
    a=np.full(x.shape,2,'B')
    fold=np.array([(0,27),(27,27),(48,24),(73,22),(88,25),(108,24),
                   (120,20),(149,22),(162,18),(193,17),(235,24),
                   (285,21),(320,14),(361,17),(386,18),(404,20),(425,25),(448,31)])
    line_y=np.interp(x,fold[:,0],fold[:,1])
    # Longer midnight arcs on the back, and shallow pools cut by the grind.
    warp=y+1.7*np.sin(x*.071+.14*y)+1.3*np.sin(.201*x-.08*y)
    for xx,yy,rx,ry in [(51,32,14,9),(128,38,21,14),(203,47,26,15),
                        (302,40,24,13),(384,33,19,12)]:
        warp+=6.4*np.exp(-((x-xx-.46*(y-yy))/rx)**2-((y-yy)/ry)**2)
    w=warp+.083*x+2*np.cos(.044*x)
    a[np.sin(w*.38)>.32]=3
    a[np.sin(w*.48)<-.48]=1
    a[(np.cos(w*.51)>.78)&(y<43)]=2
    a[y>47]=1
    dam=y+1.5*np.sin(.099*x+.27*y)+.8*np.sin(.3*x-.33*y)+.32*np.sin(.48*x+.11*y)
    for x0,y0,rx,ry in [(49,12,11,4),(80,10,17,6),(115,19,14,6),
                        (348,12,19,9),(399,10,11,6),(417,21,14,8)]:
        dam+=4.4*np.exp(-((x-x0+.66*(y-y0))/rx)**2-((y-y0)/ry)**2)
    steel=warp<line_y+1.4
    a[steel]=10
    a[steel&(np.sin(dam*1.59)>.04)]=11
    a[steel&(np.sin(dam*1.59)<-.68)]=9
    a[steel&(y>line_y-4)]=9
    a[abs(warp-line_y-1.2)<1.12]=7
    a[(y<3.3)&(y>=0)]=12
    a[(y<1.4)&(y>=0)]=13
    a[(y<0)]=10
    im=Image.fromarray(a)
    d=ImageDraw.Draw(im)
    def pts(path):
        return [tuple(q) for q in np.rint((curl(path)+[2,3])*k).astype(int)]
    def stroke(path,tone,thick):
        d.line(pts(path),fill=tone,width=max(1,round(k*thick)),joint='curve')
    def leaf(path,tone):
        d.polygon(pts(path),fill=tone)
    # Interrupted pale veins leave quiet spaces for the shoulder engraving.
    for path in [
        [(29,15),(39,16),(47,14),(64,14),(71,12)],
        [(45,9),(55,8),(63,9),(74,6),(81,7),(88,10),(97,10)],
        [(76,17),(83,15),(93,17),(106,16),(115,14)],
        [(92,21),(105,20),(115,16),(122,17),(127,16)],
        [(360,6),(371,8),(382,6),(392,7)],
        [(387,12),(396,15),(403,12),(414,12),(424,17)],
        [(402,6),(411,5),(419,10),(430,12)]]:
        stroke(path,12,1.65)
    # Broken chevrons cut into the blue-black shoulder. No border around
    # individual cubes and no repeating motif at the UV joins.
    for path in [
        [(24,36),(38,31),(57,32),(75,39),(85,39)],
        [(69,45),(77,43),(89,36),(96,29),(115,27)],
        [(96,45),(101,36),(118,33),(133,38),(141,45)],
        [(129,29),(144,31),(150,39),(160,42),(171,40)],
        [(163,29),(172,34),(185,35),(194,42)],
        [(259,46),(268,40),(275,29),(288,25)],
        [(303,45),(311,31),(324,26),(336,27)],
        [(344,40),(354,41),(366,31),(374,22)],
        [(375,43),(383,36),(397,29),(412,30),(423,36)]]:
        stroke(path,1,3.2)
        stroke(v3.shift(path,0,-1.8),3,1.6)
    # Flame silhouette. Each curl is profiled all the way to its root.
    wave=[(95,-2),(105,2),(118,3),(126,7),(129,15),(128,21),(133,16),
        (134,9),(140,6),(146,7),(151,13),(151,24),(155,19),(157,11),
        (166,7),(170,12),(168,23),(171,32),(174,35),(173,27),(179,19),
        (181,9),(187,7),(190,14),(190,21),(194,17),(197,12),(201,14),
        (205,26),(204,36),(200,41),(204,50),(208,43),(215,39),(216,26),
        (221,23),(225,35),(224,42),(230,51),(231,57),(236,51),(239,42),
        (239,34),(245,32),(249,40),(247,46),(253,41),(257,27),(261,23),
        (264,32),(271,38),(269,26),(275,17),(280,19),(284,28),(286,18),
        (282,8),(293,10),(300,20),(297,29),(301,36),(306,31),(305,24),
        (312,16),(314,8),(319,7),(324,12),(325,21),(332,26),(332,16),
        (329,11),(333,6),(341,7),(348,17),(353,20),(350,8),(355,5),
        (362,11),(365,16),(367,9),(366,4),(380,-2)]
    leaf(wave+[(383,-5),(95,-5)],15)
    stroke(wave,7,3.45)
    stroke(v3.shift(wave,0,-1.3),14,2.25)
    # Nested tongues, cut against the advancing curve. The lightest chip
    # only breaks through on a few corners of the lower lip.
    for path in [
       [(122,0),(129,9),(133,6),(140,4),(151,7),(163,3),(176,5),(174,15),
        (177,12),(179,5),(195,3),(211,10),(226,8),(250,14),(264,7),
        (295,4),(301,14),(307,10),(313,4),(328,4),(337,2),(351,3),(368,0),(168,-2)],
       [(191,6),(199,9),(208,22),(208,35),(213,30),(214,16),(207,10),(209,6)],
       [(217,7),(221,15),(228,26),(228,39),(232,46),(235,37),(233,28),
        (228,21),(232,13),(245,8),(237,6)],
       [(241,15),(248,27),(250,34),(253,26),(250,19),(259,12),(255,9)],
       [(263,9),(268,16),(267,24),(272,18),(275,10),(270,6)]]:
        leaf(path,16)
    stroke([(146,1),(172,2),(189,1.5),(209,3),(220,8),(220,18)],17,1.65)
    stroke([(229,3),(250,5),(262,4),(274,2),(301,2)],17,1.7)
    stroke([(218,34),(215,40),(208,43),(204,50),(207,56)],14,2.0)
    for path in [[(158,4),(167,5),(174,9),(172,18)],
                 [(225,8),(233,13),(232,20),(240,27)],
                 [(277,9),(271,12),(270,17)],[(295,5),(304,9),(302,16)],
                 [(315,5),(327,7),(326,14)]]:
        stroke(path,14,1.6)
    # A fissure inset into the heel, below the heavy ground spine.
    for path in [[(34,36),(42,37),(48,35),(53,38),(56,44),(61,45)],
                 [(48,35),(50,31),(56,30),(63,32),(68,30)],
                 [(56,40),(65,42),(70,40),(74,35),(81,34)]]:
        stroke(path,0,4.0)
        stroke(path,14,2.1)
        stroke(path[:3],15,1.7)
    return np.asarray(im)

def sample_blade(e,side,w,h,chart):
    # Convert the exact face basis to (s,r), including ±Z, the recessed
    # grinder's walls, and the 0.21–0.35 BB overlaps at the segment ends.
    lo,hi=np.array(e['from']),np.array(e['to'])
    corners=np.array([[hi[j] if k&(1<<j) else lo[j] for j in range(3)] for k in fast.FACES[side]])
    y,x=np.indices((h,w))
    local=(corners[0]-e['origin']+(x[:,:,None]+.5)/w*(corners[1]-corners[0])
           +(y[:,:,None]+.5)/h*(corners[2]-corners[0]))
    pos=local@rot(e['rotation']).T+e['origin']
    d=pos[:,:,:2]-clay.CENTER
    s=(np.degrees(np.arctan2(d[:,:,0],d[:,:,1]))+clay.TANGENT)/clay.ARC
    # Exact radial intersection of a ray with each polygonal cutting rail.
    sel=np.clip(np.searchsorted(clay.STATIONS,s,side='right')-1,0,len(clay.STATIONS)-2)
    r=length(d,axis=2)
    def cross(a,b):return a[:,:,0]*b[:,:,1]-a[:,:,1]*b[:,:,0]
    def rail(v):
        nodes=np.array([clay.blade(t,v)-clay.CENTER for t in clay.STATIONS])
        a,b=nodes[sel],nodes[sel+1]
        return r*cross(a,b)/cross(d,b-a)
    low=rail(-.5)
    high=rail(.5)
    t=(r-low)/(high-low)
    ix=np.clip(np.rint((448*s+2)*3).astype(int),0,chart.shape[1]-1)
    iy=np.clip(np.rint((64*t+3)*3).astype(int),0,chart.shape[0]-1)
    pigment=chart[iy,ix].copy()
    if side not in FACE:
        pigment[(pigment==13)]=11
    return pigment

def engraving(part,w,h,side):
    # Text faces are laid out in local +X down the stock, +Y to the right.
    # The chained throat and the thinner beam have different stroke orders.
    b=tex.Brush(w,h,side,411)
    b.tone[:]=2
    b.dab((b.u+.62*b.v>.95)&(b.v>.4),1,125)
    b.dab((b.v<.29)&(b.u>.23),3,129)
    if part=='seal_bed':
        paths=[
          [(8,52),(11,48),(15,48),(20,43),(19,39),(17,37)],
          [(11,42),(14,39),(14,33),(20,28),(27,29),(32,24),(35,24)],
          [(19,52),(24,48),(30,47),(33,43),(37,43)],
          [(26,43),(26,38),(31,34),(35,34),(39,37),(42,35)],
          [(6,19),(10,17),(13,13),(18,13),(23,8),(28,8)],
          [(15,15),(19,19),(24,19),(28,15),(32,15)],
          [(10,26),(19,26),(26,22),(30,22)]]
    else:
        paths=[
          [(3,22),(10,22),(14,19),(19,19),(23,15),(30,15),(35,9),(41,10)],
          [(18,24),(24,20),(30,20),(32,23),(35,23),(38,20)],
          [(16,9),(21,5),(26,6),(26,10),(22,11)],
          [(32,18),(38,15),(42,16)]]
    for j,path in enumerate(paths):
        line(b,path,0,122,4)
        line(b,path,14,125,2)
        line(b,path[1:4],15,126,2)
        if j in (1,3,4):line(b,path[1:3],16,129,1)
    return b.tone[:,::-1].copy() if side=='north' else b.tone


def sockets(part,num,side,w,h):
    # Cut in pairs of texels, keeping the reflection on the long side of
    # each slot. Every phase consists exclusively of the four supplied stops.
    seq=[]
    for f in range(8):
        a=np.zeros((h,w),'B')
        if part=='coal':
            # The narrow pupil is hottest slightly below the centre.
            x0,x1=w//2-1,w//2+1
            rise=[0,1,3,5,7,6,4,2][f]
            m=h//2
            a[max(0,m-1-rise//2):min(h,m+2+rise//2)]=1
            a[m-1:m+2,1:w-1]=2
            if rise>1:a[m-1:m+rise//2,x0:x1]=2
            if rise>3:a[m:m+2,x0:x1]=3
            if rise>5:a[m-2:m,x0:x1]=3
        else:
            p=(f+num-2)%8
            size=[2,4,6,8,10,9,6,3][p]
            x=int(round((w-size)*(.4+.12*math.sin(.78*p))))
            x=max(0,x)
            a[:,x:x+size]=1
            if size>=6:a[0:1,x+1:x+size-2]=2
            if size>=9:a[-1:,x+4:x+6]=2
        if side=='north':a=a[:,::-1].copy()
        tex.cluster(a,a)
        seq.append(a+DYES)
    return np.array(seq)

def connect(a):
    # Resolve both pigment and silhouette contacts. In particular the two
    # sides of a scored groove should never meet in a checkerboard corner.
    s=np.zeros_like(a)
    for _ in range(10):
        tex.cluster(a,s)
        mask=(a>=DYES).astype('B')
        if not tex.checker(mask).any():break
        for y,x in zip(*np.nonzero(tex.checker(mask))):
            if mask[y,x]: a[y,x]=a[y,x+1]
            else:a[y,x+1]=a[y,x]
    assert not tex.checker(a>=DYES).any() and not tex.singles(a).any()

def register():
    # Extend the material catalogue with the two alloys present on the
    # carved face. The supplied audit and pre-existing recipes are unmodified.
    # Cold fields must be non-emitting. The mixed tiles are checked again
    # below, texel by texel, against the independent contour mask.
    tex.RECIPES['hamus_folded']=tex.Recipe(COLD,(94,178),(20,225),65,(1,1,2,2,3,3,4))
    for element,ramp in RAMPS.items():
        m='artian_'+element
        tex.RECIPES[m]=tex.Recipe(COLD+' '+ramp,(84,178),(0,229),
            tex.RECIPES[COAL].limit,(1,1,2,2,3,3,4,1,2,3,4))
        tex.EMISSIVES.add(m)

def field(pigments,active):
    connect(pigments)
    dark=pigments<DYES
    if dark.all():
        # The narrow cold edge is a tighter, five-value steel ramp.
        # Associate it with its closest recipe when no flame is present.
        if pigments.min()>=7:
            a=pigments-7
            mode=np.bincount(a.ravel()).argmax()
            if (abs(a.astype(int)-mode)<=1).mean()<.5:
                a=np.clip(a,max(0,mode-1),min(6,mode+1))
            return tex.channels(STEEL,a,INK_H[a+7]),None
        if pigments.max()<7:
            mode=np.bincount(pigments.ravel()).argmax()
            if (abs(pigments.astype(int)-mode)<=1).mean()<.5:
                pigments=np.clip(pigments,max(0,mode-1),min(6,mode+1))
            return tex.channels(INK,pigments,INK_H[pigments]),None
    h=INK_H[pigments]
    tex.cluster(h,h)
    # Surface response is tied to the cut and polish, never the RGB of an
    # element. The same arrays are shared by every independently audited set.
    mat='hamus_folded' if dark.all() else 'artian_'+PRIMARY
    tile=tex.channels(mat,pigments,h)
    tile.maps['roughness']=ROUGH[pigments]
    tile.maps['metallic']=METAL[pigments]
    if active is not None:
        tile.maps['metallic'][:]=0
        tile.maps['roughness'][:]=112
    if dark.all():return tile,None
    # Map the passive portions of the inlay at the first ramp stop. Only
    # the recessed seam and eye receive the 10 Hz pulse.
    if active is None:
        active=np.broadcast_to(np.where(dark,0,1).astype('B'),(8,*dark.shape))
    else:
        active=active-DYES+1
    return tile,(pigments,active)

def layout(model):
    register()
    chart=engrave()
    entries=[]
    cold={}
    active={}
    # Retain the original brush seeds on surfaces inherited from V3.
    old=json.loads(ARCHIVE.read_text())
    def faces(m,original=False):
        for i,e in enumerate(m['elements']):
            g,n,part=parse(e)
            size=np.subtract(e['to'],e['from'])
            for side,axes in zip(fast.FACES,[(2,1),(2,1),(0,2),(0,2),(0,1),(0,1)]):
                fine=(g=='crescent' and part in ('indigo_web','hollow_grind','beak_edge')
                      or g=='incised_cheeks' or g=='seam' or part=='coal')
                density=8 if fine and not original else 4
                w,h=[max(1,int(size[k]*density+.5)) for k in axes]
                yield not v3.live(g,n,side),-h,-w,i,side
    seeds={(old['elements'][j]['uuid'],side):ix for ix,(_,h,w,j,side) in enumerate(sorted(faces(old,True)))}
    for _,nh,nw,j,side in faces(model):
        e=model['elements'][j]
        g,n,part=parse(e)
        w,h=-nw,-nh
        key=(e['name'],side)
        seq=None
        animated=side in FACE and (part=='coal' or g=='seam')
        if animated:
            timeline=sockets(part,n,side,w,h)
            tile,seq=field(timeline[4].copy(),timeline)
        elif g=='crescent' and part in ('indigo_web','hollow_grind','beak_edge'):
            tile,seq=field(sample_blade(e,side,w,h,chart),None)
        elif g=='incised_cheeks' and side in FACE:
            tile,seq=field(engraving(part,w,h,side),None)
        else:
            item=e.copy()
            if part=='upper_plate':item['name']='gorget_02_backing'
            if part in ('bezel','filet') or g=='seam':
                item['color']=0
            if part in ('bell_lip','bell_flare','throat'):
                item['name']='bell_anvils_01_spike_edge'
            if part=='bell_lip' and side=='east':
                b=tex.Brush(w,h,side,11)
                b.tone[:]=3
                b.dab((abs(b.u-.5)<.35)&(abs(b.v-.5)<.33),1,124)
                b.dab((abs(b.u-.5)<.23)&(abs(b.v-.5)<.21),0,121)
                b.dab((b.y==0)&(b.u<.62),4,132)
                tile=tex.channels(IRON,b.tone,b.height)
            else:
                tile,_=v3.pigment(item,side,w,h,seeds.get((e['uuid'],side),281+j))
        if seq is None:cold[key]=tile
        else:active[key]=(tile,*seq)
        entries.append((seq is None,-h,-w,j,side,animated))
    x=y=3
    line_h=0
    rects={}
    domain=np.zeros((N,N),bool)
    for still,nh,nw,j,side,animated in sorted(entries):
        w,h,e=-nw,-nh,model['elements'][j]
        key=e['name'],side
        if x+w+3>(N if still else F):
            x=3
            y+=line_h+6
            line_h=0
        assert y+h+3<=(N if still else F),(x,y,w,h,key)
        rect=rects[key]=[x,y,x+w,y+h]
        e['faces'][side]=dict(uv=rect,texture=int(animated))
        if key in active:
            domain[y-2:y+h+2,x-2:x+w+2]=pad(active[key][1]>=DYES)
        line_h=max(h,line_h)
        x+=w+6
    print('UV rows',y+line_h+2,'elemental faces',len(active),'animated',sum(a[-1] for a in entries),flush=True)
    return cold,active,rects,domain

def variant(element,plan):
    cold,active,rects,domain=plan
    mat='artian_'+element
    colors=tex.RECIPES[mat].palette
    ramp=np.vstack([np.zeros((1,3),dtype='B'),colors[DYES:]])
    maps={ch:np.zeros((N,N)+{'albedo':(4,),'emissive':(3,),'normal':(3,)}.get(ch,()),'B')
          for ch in tex.CHANNELS}
    maps['normal'][:]=[128,128,255]
    maps['height'][:]=128
    maps['albedo'][:]=[12,13,18,255]
    strip=np.zeros((8,F,F,4),'B')
    tiles=cold.copy()
    for key,rect in rects.items():
        x,y,r,b=rect
        area=np.s_[y-2:b+2,x-2:r+2]
        if key in active:
            blank,pigments,timeline=active[key]
            data=blank.maps.copy()
            data['albedo']=blank.maps['albedo'].copy()
            data['albedo'][:,:,:3]=colors[pigments]
            data['emissive']=ramp[timeline[4]]
            tiles[key]=tex.Tile(mat,data,blank.inlay)
            for phase,indices in enumerate(timeline):
                patch=ramp[indices]
                assert tex.pixel_defects(patch,'emissive')==(0,0),(key,phase)
                strip[phase][area][:,:,:3]=pad(patch)
                strip[phase][area][:,:,3]=pad((indices>0).astype('B')*32)
        for ch,a in tiles[key].maps.items():
            maps[ch][area]=pad(a)
    maps['mer']=np.dstack([maps['metallic'],maps['emissive'].max(2),maps['roughness']])
    folder=VT/element
    folder.mkdir(exist_ok=True,parents=True)
    for name,v in maps.items():save(folder/(name+'.png'),v,name)
    save(folder/'emissive_anim.png',strip.reshape(F*8,F,4),'emissive')
    maps={name:np.array(Image.open(folder/(name+'.png'))) for name in maps}
    strip=np.array(Image.open(folder/'emissive_anim.png')).reshape(8,F,F,4)
    stats=tex.audit_deai_textures(tiles,uvs=rects,atlas=maps)
    assert np.array_equal(maps['mer'],np.dstack([maps['metallic'],maps['emissive'].max(2),maps['roughness']]))
    assert np.array_equal(strip[4,:,:,:3],maps['emissive'][:F,:F])
    assert np.array_equal(maps['emissive'].any(-1),domain)
    assert np.array_equal(strip[:,:,:,:3].any(-1),np.broadcast_to(domain[:F,:F],(8,F,F)))
    assert np.array_equal(strip[:,:,:,3]>0,strip[:,:,:,:3].any(-1))
    assert not maps['mer'][:,:,1][~domain].any()
    assert all(tex.pixel_defects(a[:,:,:3],'emissive')==(0,0) for a in strip)
    unique=len({im.tobytes() for im in strip})
    assert unique==8
    rgb=set(map(tuple,ramp[1:]))
    assert set(map(tuple,np.unique(strip[:,:,:,:3][:,domain[:F,:F]],axis=0).reshape(-1,3)))==rgb
    assert set(map(tuple,np.unique(maps['albedo'][domain,:3],axis=0)))==rgb
    stats.update(ramp=['#'+s for s in RAMPS[element].split()],emission_leaks=0,off_palette_emission=0,
                 unique_frames=unique,elemental_faces=len(active),unlit_chassis_pixel_diffs=0)
    print(element,'audited',stats['faces'],flush=True)
    return maps,stats


def project_path(element):
    return VM/('Gogmazios_LS_'+element+'.bbmodel')

def export(model,element):
    folder=VT/element
    model['name']="Headsman's Hamus • "+element
    model['model_identifier']='gogmazios_ls_'+element
    model['texture_groups'][0]['name']='Gogma Artian • '+element
    for t in model['textures']:
        size=F if t.get('render_mode')=='emissive' else N
        t.update(width=size,height=size*(8 if size==F else 1),uv_width=size,uv_height=size,
            source='data:image/png;base64,'+base64.b64encode((folder/t['name']).read_bytes()).decode())
    data=(json.dumps(model,separators=(',',':'),ensure_ascii=False)+'\n').encode()
    VM.mkdir(exist_ok=True,parents=True)
    store(project_path(element),data)

def joins(scene):
    assert {c['name']:round(c['length']*FPS) for c in scene.bb['animations']}==CLIPS
    assert all(c['snapping']==FPS for c in scene.bb['animations'])
    pairs=[(clip,0,clip,96) for clip in (BACK,IDLE,RED)]
    pairs.extend([(BACK,96,DRAW,0),(DRAW,58,IDLE,0),(IDLE,96,CUT,0),
                  (CUT,96,IDLE,0),(CUT,58,RED,0),(RED,96,CUT,77)])
    result={}
    for a,i,b,j in pairs:
        one=scene.collect_quads(a,i/FPS)[1]
        two=scene.collect_quads(b,j/FPS)[1]
        error=float(np.max(np.linalg.norm(one-two,axis=1)))
        assert error==0 and int(i*10/FPS)%8==int(j*10/FPS)%8
        result[f'{a} {i} to {b} {j}']=error
    return result

def exposed(scene):
    # The base inlay is elemental across all sets. Only the four individual
    # recessed vents and the eye are assigned to the animated texture.
    mask=np.zeros((N,N),'B')
    for e in scene.elements.values():
        g,n,p=parse(e)
        for face in e['faces'].values():
            x,y,r,b=face['uv']
            mask[y:b,x:r]=dict(axle=1,seam=2,crescent=3,incised_cheeks=4).get(g,0)
    em=scene.textures[7]['arr'][:,:,:3].any(-1)
    data={}
    for clip,f in [(BACK,0),(IDLE,0),(CUT,24),(CUT,33),(RED,10)]:
        q,_=scene.collect_quads(clip,f/FPS)
        values={}
        for a,eye in [('front',[0,0,1]),('rear',[0,0,-1]),('hero',[.48,.32,1])]:
            seen,hit=pbr.raster(q,pbr.camera(eye,q,1200,1200,1.03),1200,1200)
            u,v=hit[:,3:5].astype(int).T
            ids=mask[v,u][em[v,u]]
            counts=dict(zip(('eye','seam','blade','script'),np.bincount(ids,minlength=5)[1:].tolist()))
            assert not np.any(ids==0)
            if clip==BACK:assert not len(ids),(a,counts)
            if clip==IDLE or (clip==CUT and f==24):assert counts['seam']==0,counts
            if clip==RED:assert all(counts.values()),counts
            values[a]=counts
        data[f'{clip} {f}']=values
    return data

def verify(s,name,base):
    bb=s.bb
    assert len(s.elements)==len(bb['elements'])
    def leaves(nodes):
        for n in nodes:
            if isinstance(n,str):yield n
            else:yield from leaves(n['children'])
    assert Counter(leaves(bb['outliner']))==Counter(s.elements.keys())
    small=min(min(np.subtract(e['to'],e['from'])) for e in s.elements.values())
    assert small>=.28 and 370<=len(s.elements)<=415
    for t in bb['textures']:
        assert base64.b64decode(t['source'].split(',')[1])==(VT/name/t['name']).read_bytes()
    if base:
        for field_name in ['groups','outliner','elements','animations']:
            assert base.bb[field_name]==bb[field_name],(name,field_name)
    return float(small),joins(s)

def build():
    m=sculpt()
    plan=layout(m)
    domain=plan[3]
    info={}
    base=None
    for elem in RAMPS:
        maps,stats=variant(elem,plan)
        export(m,elem)
        scene=fast.BBScene(project_path(elem))
        small,boundaries=verify(scene,elem,base)
        if elem==PRIMARY:
            base=scene
            first=maps
            report=deepcopy(stats)
        else:
            for ch in ['metallic','roughness','height','normal']:
                assert np.array_equal(maps[ch],first[ch])
            for ch in ['albedo','emissive','mer']:
                diff=int(np.count_nonzero(np.any(maps[ch]!=first[ch],axis=-1)&~domain))
                assert diff==0,(elem,ch,diff)
            assert np.array_equal(scene.textures[1]['arr'][:,:,3],base.textures[1]['arr'][:,:,3])
        info[elem]={k:stats[k] for k in ('faces','min_uv_det','uv_overlaps','atlas_checkers',
            'atlas_orphans','checkers','orphans','white_rims','dark_frames','emission_leaks',
            'off_palette_emission','ramp','unique_frames','unlit_chassis_pixel_diffs')}
        info[elem].update(max_join_BB=max(boundaries.values()),embedded_pngs_verified=len(scene.textures))
        if elem==PRIMARY:
            visibility=exposed(scene)
    for t in base.bb['textures']:
        store(T/t['name'],(VT/PRIMARY/t['name']).read_bytes())
    store(OUT,project_path(PRIMARY).read_bytes())
    report.update(version='3.5',primary=PRIMARY,cubes=len(base.elements),meshes=0,
        groups=len(base.groups),min_dimension_BB=round(small,6),fps=FPS,end_frames=CLIPS,
        joins_BB=boundaries,max_join_BB=max(boundaries.values()),variants=info,
        visible_emissive_pixels_1200=visibility,uv_padding=2,px_per_BB=4,engraving_px_per_BB=8,
        elemental_pixels_with_padding=int(domain.sum()),animated_faces=sum(
          f['texture']==1 for e in base.elements.values() for f in e['faces'].values()),
        flipbook=dict(size=[F,F],fps=10,frames=8),chassis_maps_identical=True,
        blade_arc_degrees=70,raised_flame_cubes=0,upper_bell_mouths=4,
        blade_to_shaft_chord_ratio=round(float(length(clay.blade(1)-xyz(0,-1.32))/
                                              length(clay.BUTT-xyz(0,-1.32))),6))
    store(P/'deai_metrics.json',(json.dumps(report,indent=2)+'\n').encode())
    return fast.BBScene(OUT)


beat, K, Z, ONE, backdrop = v3.beat,v3.K,v3.Z,v3.ONE,v3.backdrop

class Studio:
    """Same lights, poses and camera for each alloy, using embedded maps."""
    def __init__(self,scene):
        self.scene=scene
        self.maps={}
        for t in scene.bb['textures']:
            ch=Path(t['name']).stem
            a=np.array(Image.open(io.BytesIO(base64.b64decode(t['source'].split(',')[1]))))
            if ch=='emissive_anim':
                self.strip=a.reshape(8,F,F,4)[:,:,:,:3]
            else:
                self.maps[ch]=a
        self.count={}
        self.sockets=np.zeros((N,N),bool)
        for e in scene.elements.values():
            for f in e['faces'].values():
                if f['texture']==1:
                    x,y,r,b=f['uv']
                    self.sockets[y:b,x:r]=True

    def view(self,clip,f,w,h,eye=(0,0,1),roll=0,focus=None,span=None,
             margin=1.06,drama=False,aa=1,local=False,manikin=False):
        # Local views cancel only the hand pose. The animated sockets and
        # scabbard remain exactly as sampled in the native model.
        q,pts=self.scene.collect_quads(clip,f/FPS)
        basis=rot([0,0,roll])@np.array(fast.build_camera_basis(vec(*eye)))
        camera_basis=basis.copy()
        offset=Z
        if local:
            state=beat(clip,f)['haft']
            offset=K+state['position']-rot(state['rotation'])@K
            basis=basis@rot(state['rotation']).T
        posed=(pts-offset)@basis.T
        mid=(posed.max(0)+posed.min(0))/2
        if focus is not None:
            mid[:2]=(camera_basis@vec(*focus))[:2] if len(focus)==3 else focus
        if span:
            scale=w/span
        else:
            scale=min(vec(w,h)/np.ptp(posed[:,:2],axis=0))/margin
        quads=[((v-offset)@basis.T-mid,uv,i) for v,uv,i in q]
        W,Hh=w*aa,h*aa
        # BB's V points down on the north and south faces. Flip screen Y
        # here instead of reversing the tangents used by the normal map.
        view=(np.diag([scale*aa,-scale*aa,1]),vec(W/2,Hh/2,0))
        qs=quads
        if focus is not None:
            half=vec(w,h)/(scale*2)
            qs=[a for a in quads if (a[0].min(0)[:2]<half).all() and (a[0].max(0)[:2]>-half).all()]
        mask,hits=pbr.raster(qs,view,W,Hh)
        emission=np.zeros_like(self.maps['emissive'])
        emission[:F,:F]=self.strip[int(f*10/FPS)%8]
        maps=dict(self.maps,emissive=emission)
        ix,iy=hits[:,3:5].astype(int).T
        inside=emission[iy,ix].any(-1)
        self.count[(clip,f)]=int(inside.sum())
        if clip==BACK: assert not inside.any(), 'visible carry emission'
        eye_local=rot(beat(clip,f)['haft']['rotation'])@(vec(0,-1.32,0)-K)+K+beat(clip,f)['haft']['position']
        lamp=basis@(eye_local-offset)-mid+vec(-20,18,86)
        if clip in (DRAW,BACK):
            lamp=vec(-50,30,70)
        rgb=np.empty((len(hits),3),'f')
        heat=np.empty_like(rgb)
        for a in range(0,len(hits),280000):
            run=slice(a,a+280000)
            rgb[run],heat[run]=pbr.shade(quads,hits[run],vec(0,0,1),maps,lamp)
        # Broad studio card and a grazing reflection off upper facets.
        u,v=hits[:,3:5].astype(int).T
        tangent=hits[:,5:].reshape(-1,3,3)
        n=pbr.unit(np.einsum('ni,nij->nj',maps['normal'][v,u].astype('f')/127.5-1,tangent))
        base=(maps['albedo'][v,u,:3].astype('f')/255.)**2.2
        metal=maps['metallic'][v,u,None]/255.
        rough=maps['roughness'][v,u,None]/255.
        reflected=2*n*n[:,2:3]-vec(0,0,1)
        glint=np.maximum(0,reflected@pbr.unit(vec(-.53,.73,.47)))[:,None]**(8+13*(1-rough))
        rgb+=glint*(.14*metal+base*2.4)*[.79,.88,1.03]
        rgb+=np.maximum(0,n@pbr.unit(vec(-.52,.65,-.32)))[:,None]**3*(.11*metal+base)*[.65,.78,1.]
        rgb+=base*.18
        # Avoid the warm card in the old studio. Thin scored lines get
        # the same neutral softbox on every alloy. Emission energy is lower
        # on the reflective base than in the little open channels.
        bright=self.sockets[iy,ix]
        rgb-=heat*1.55
        heat*=np.where(bright,.77,.085)[:,None]
        rgb+=heat
        rgb+=base*(inside&~bright)[:,None]*.24
        gain=1.08 if drama else 1.03
        rgb=rgb*gain
        upper=np.maximum(rgb-.52,0)
        rgb=np.minimum(.52,rgb)+.48*upper/(upper+.48)
        encoded=np.where(rgb<=.0031308,rgb*12.92,1.055*rgb**(1/2.4)-.055)
        del n,tangent,base,metal,rough,reflected,glint,upper,rgb
        # A few tenths of a BB of occlusion at contacts. Avoid outlining
        # the color blocks themselves.
        ys,xs=np.nonzero(mask)
        depth=np.full(mask.shape,-1e6,'f')
        depth[mask]=hits[:,2]
        shade=np.zeros(len(xs),'f')
        gleam=np.zeros_like(shade)
        for r,g in [(.09,.24),(.36,.18),(.89,.13)]:
            z=max(1,int(r*scale*aa*(.45 if clip==BACK else 1)))
            for i,j in ((1,0),(-1,0),(0,1),(0,-1),(.71,.71),(.71,-.71),(-.71,.71),(-.71,-.71)):
                dz=depth[(ys+round(j*z))%Hh,(xs+round(i*z))%W]-hits[:,2]
                shade+=g/8*np.clip(dz*2/r-.42,0,1)*np.clip(1.3-dz*.2,0,1)
                if r<.1:
                    gleam+=max(0,-j-.54*i)*.36*np.clip(-dz/r-.25,0,1)
        encoded=encoded*(1-shade[:,None])+gleam[:,None]*vec(.054,.064,.076)
        bg=backdrop(W,Hh,drama)
        if manikin:
            pencil=ImageDraw.Draw(bg)
            def rect(l,t,r,b,lit):
                a=(vec(l,t)-mid[:2])*vec(scale*aa,-scale*aa)+vec(W/2,Hh/2)
                c=(vec(r,b)-mid[:2])*vec(scale*aa,-scale*aa)+vec(W/2,Hh/2)
                pencil.rectangle([tuple(a),tuple(c)],fill=lit)
            rect(-4,32,4,24,'#afb3b5')
            rect(-4,24,4,12,'#a5aaae')
            rect(-8.1,24,-4.1,12,'#b2b5b7')
            rect(4.1,24,8.1,12,'#b2b5b7')
            rect(-4,11.9,-.06,0,'#aaaeb1')
            rect(.06,11.9,4,0,'#aaaeb1')
        dst=np.array(bg)
        dst[mask]=np.clip(encoded*255+.5,0,255).astype('B')
        if inside.any():
            glow=np.zeros((*mask.shape,3),'B')
            glow[mask]=np.clip(heat*255,0,255).astype('B')
            for blur,amount in ((.18,.32),(.61,.16)):
                spill=np.asarray(Image.fromarray(glow).filter(ImageFilter.GaussianBlur(
                    max(.75,scale*aa*blur))))
                for ch in range(3):
                    a=dst[:,:,ch]
                    a[:]=np.minimum(255,a+spill[:,:,ch].astype('f')*amount)
        im=Image.fromarray(dst)
        return im.resize((w,h),Image.Resampling.LANCZOS) if aa>1 else im


def hero(studio):
    im=studio.view(RED,10,3000,2250,eye=(.48,.29,1),roll=-26,drama=True,
                   margin=1.10,local=True,aa=2)
    save(P/'pbr_hero.png',im)
    print('Hero',im.size,flush=True)
    
def show(studio):
    w,h,g=1400,1300,24
    im=Image.new('RGB',(4300,3064),BLACK)
    head(im,'Executioner war-scythe','FIRE BLAST    /    412 CUBES    /    V3.5')
    for i,(name,note) in enumerate([('Drawn scythe','FRONT   +Z'),('Drawn scythe','REAR   −Z'),
            ('Three-quarter hero','SPIRIT RED'),('Back carry','CURVED SCABBARD'),
            ('Horn, anvils and chains','BOUND NECK'),
            ('Blade and spear-butt','DAMASCUS   /   8.6 BB')]):
        x,y=26+(i%3)*(w+g),300+(i//3)*(h+104)
        caption(im,x,y-31,w,'0'+str(i+1),name,note)
        if i in (0,1):
            view=studio.view(IDLE,0,w,h,eye=(0,0,1-i*2),local=True,margin=1.08,aa=2)
        if i==2:
            view=studio.view(RED,10,w,h,eye=(.63,.36,1),roll=-16,drama=True,
                             local=True,margin=1.09,aa=2)
        if i==3:
            view=studio.view(BACK,0,w,h,manikin=True,margin=1.08,aa=2)
        if i==4:
            view=studio.view(RED,10,w,h,eye=(.38,.38,1),roll=-55,
                             local=True,focus=(-10.3,-4.8),span=55.4,aa=2)
        if i==5:
            view=Image.new('RGB',(w,h),BLACK)
            tip=studio.view(RED,10,w,723,eye=(.18,.26,1),roll=31,focus=(32.28,6.11),
                            span=44.2,local=True,aa=2)
            heel=studio.view(IDLE,0,w,555,eye=(-.47,.28,1),roll=-39,focus=(-22.15,-57.1,0),
                             span=16.2,local=True,aa=2)
            view.paste(tip,(0,0))
            view.paste(heel,(0,h-555))
        im.paste(view,(x,y))
    save(P/'showcase_sheet.png',im)
    print('Studio',im.size,flush=True)



def channels(studio):
    sheet=Image.new('RGB',(3184,3380),BLACK)
    head(sheet,'Material channels','FIRE BLAST   /   1024 × 1024   /   1:1')
    q,_=studio.scene.collect_quads(RED,10/FPS)
    state=beat(RED,10)['haft']
    offset=K+state['position']-rot(state['rotation'])@K
    basis=rot([0,0,28])@rot(state['rotation']).T
    mid=rot([0,0,28])@vec(26,-6,0)
    quads=[((v-offset)@basis.T-mid,uv,i) for v,uv,i in q]
    view=(np.diag([24,-24,1]),vec(512,153,0))
    qs=[a for a in quads if (a[0].min(0)[:2]<[512/24,153/24]).all() and (a[0].max(0)[:2]>[-512/24,-177/24]).all()]
    mask,hits=pbr.raster(qs,view,1024,330)
    u,v=hits[:,3:5].astype(int).T
    for i,(name,note) in enumerate([('albedo','sRGB'),('normal','TANGENT  +Y'),('height','LINEAR'),
                                 ('roughness','LINEAR'),('metallic','LINEAR'),('emissive','PEAK  /  sRGB')]):
        x,y=32+(i%3)*1048,290+(i//3)*1460
        caption(sheet,x,y-27,1024,'0'+str(i+1),name.capitalize(),note)
        raw=Image.fromarray(studio.maps[name]).convert('RGB')
        sheet.paste(raw,(x,y))
        detail=np.full((330,1024,3),[25,36,50],np.uint8)
        detail[mask]=np.asarray(raw)[v,u]
        sheet.paste(Image.fromarray(detail),(x,y+1036))
    label(sheet,(35,3181),'Diamond eye and four recessed channels',36,'bold')
    label(sheet,(3150,3181),'8 FRAMES   /   10 FPS   /   RGB EMISSION',27,'mono',CLOUD,'rs')
    regions=sorted((e['name'],e['faces']['south']['uv']) for e in studio.scene.elements.values()
                   if e['faces']['south']['texture']==1)
    for f,pixels in enumerate(studio.strip):
        tile=Image.new('RGB',(370,130),'#080b11')
        for j,(_,rect) in enumerate(regions):
            sample=Image.fromarray(pixels).crop(rect)
            mul=10 if j==0 else 6
            sample=sample.resize((sample.width*mul,sample.height*mul),Image.Resampling.NEAREST)
            tile.paste(sample,[(18,10),(96,38),(198,38),(96,77),(230,77)][j])
        sheet.paste(tile,(34+390*f,3209))
    save(P/'pbr_channels_sheet.png',sheet)
    print('Channels',sheet.size,flush=True)


def artian():
    # Each column is rendered from the corresponding ready-to-open project,
    # including the chosen flipbook frame and the exact same camera and lights.
    w=1000
    sheet=Image.new('RGB',(5156,1862),BLACK)
    head(sheet,'Gogma Artian','V3.5    /    FIVE ELEMENTS    /    SPIRIT RED    F 010')
    canvas=ImageDraw.Draw(sheet)
    titles=['Fire Blast','Dragon Violet','Thunder Gold','Ice Cyan','Poison Green']
    for i,(key,name) in enumerate(zip(RAMPS,titles)):
        studio=Studio(fast.BBScene(project_path(key)))
        x=30+(w+24)*i
        colors=['#'+s for s in RAMPS[key].split()]
        label(sheet,(x,292),str(i+1).zfill(2),36,'mono',colors[2])
        label(sheet,(x+75,292),name,51,'bold')
        for j,color in enumerate(colors):
            canvas.rectangle((x+723+j*71,258,x+786+j*71,290),fill=color)
        main=studio.view(RED,10,w,1062,eye=(.34,.21,1),roll=-8,margin=1.106,
                         local=True,aa=2,drama=True)
        inset=studio.view(RED,10,w,413,eye=(.14,.23,1),roll=30,
                          focus=(26,-6.75,0),span=34,local=True,aa=2)
        sheet.paste(main,(x,321))
        sheet.paste(inset,(x,1400))
    save(P/'element_variants_sheet.png',sheet)
    print('Artian',sheet.size,flush=True)


def publish(scene):
    studio=Studio(scene)
    channels(studio)
    artian()
    v3.motion(studio)
    hero(studio)
    show(studio)

if __name__=='__main__':
    publish(build())
