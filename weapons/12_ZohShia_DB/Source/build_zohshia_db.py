#!/usr/bin/env python3
"""Blazing Liel • Y runs from pommel to point. The braid winds around the Y axis."""
import base64, io, json, math, sys, uuid
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '_inputs'))
import deai_mc_tex as ink
import preview_bbmodel_fast as fast
import preview_pbr as pbr

MODEL = ROOT / 'Model/ZohShia_DB_V2.bbmodel'
ART, TEX = ROOT/'Preview', ROOT/'Textures'
R, L, O = 'blade_right_root', 'blade_left_root', (0,0,0)
offset = {R:np.array([5.,0.,0.]), L:np.array([-5.75,6.5,0.])}
cubes, bones, tree, faces, effects = [], [], {}, {}, {}


def uid(name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'Tass/Liel/'+name))


def bone(name, pivot, owner):
    bones.append(dict(name=name, uuid=uid(name), rotation=O, origin=(offset[owner]+pivot).tolist(),
                      visibility=True, export=True, isOpen=False, color=3 if owner==R else 5))
    tree[name] = dict(uuid=uid(name), children=[], isOpen=False)
    if name != owner:
        tree[owner]['children'].append(tree[name])


def box(label, mat, center, size, angle=0, parent=None):
    i = len(cubes)
    name = f'{label} {i+1:03}'
    c, half = offset[hand]+center, np.array(size)/2
    part = dict(name=name, uuid=uid(name), type='cube', rotation=[0,0,round(angle,5)],
                origin=c.round(6).tolist(), faces={}, autouv=0, box_uv=False, shade=True,
                visibility=True, export=True, color=3 if hand==R else 5)
    part['from'], part['to'] = (c-half).round(6).tolist(), (c+half).round(6).tolist()
    cubes.append(part)
    tree[parent or hand]['children'].append(part['uuid'])
    x,y,z = (max(1,int(t*4+.5)) for t in size)
    for side, wh in zip(fast.FACES, [(z,y),(z,y),(x,z),(x,z),(x,y),(x,y)]):
        faces[i,side] = mat, *wh


# The grip slides into the feathered back while the other sword passes through.
H = 'right_grip_slide'
offset[H] = offset[R]
bone(R,(0,4.75,0),R)
bone(H,(0,4.75,0),R)
bone(L,(0,4.35,0),L)
for hand,y,h,wrap in [(H,4.75,7,'indigo'),(L,4.35,6.5,'mist')]:
    for s in (-1,1):
        box('Grip cheek',wrap,(s*.555,y,0),(.17,h,.98))
        box('Bound silk',wrap,(0,y,s*.435),(1.2,h,.17))
    for j in range(6):
        mat = 'chalk' if hand==L else ('mist' if j in (0,5) else 'indigo')
        for f in (-1,1):
            box('Bone wrap',mat,(0,y+(j-2.5)*1.02,.528*f),(1.35,.62,.096),15)
    for s in (-1,1):
        box('Cord knot','indigo',(0,y+s*(h/2-.31),0),(1.4,.25,1.13))

hand = H
for y,w,h,d,m in [(.25,.4,.50,.43,'ice'),(.65,.84,.53,.75,'chalk'),(1.12,1.38,.53,1.06,'silver'),
                  (8.32,1.42,.44,1.08,'silver'),(8.62,1.54,.32,1.12,'mist')]:
    box('Grip ferrule',m,(0,y,0),(w,h,d))
box('Sliding tenon','indigo',(0,8.84,-.28),(1.44,.32,1.42))

# A short bearing behind the aperture supports the tenon at both ends of its stroke.
hand = R
box('Palm saddle','mist',(0,9.35,-1.57),(1.86,.7,1.44))
box('Aft keel','chalk',(0,9.83,-1.79),(1.23,1.42,1.02))
box('Keel inlay','ice',(0,9.87,-2.36),(.42,.87,.21))
for s in (-1,1):
    box('Palm fork','chalk',(1.21*s,10.31,-1.83),(.65,2.77,.98),-45*s)
    box('Wing hinge','mist',(s*3.1,6.96,-.2),(.65,1.44,3.2))
    box('Fold of wing','chalk',(s*3.28,7.25,0),(.45,1.37,2.53))

# Long flight feathers on the outside, shorter overlapping pinions inside.
for f in (-1,1):
    z = 1.23 if f==1 else -1.66
    for s in (-1,1):
        box('Wing bow','chalk',(s*2.56,9.45,z),(.74,6.97,.76),s*15)
        box('Pinion','mist',(s*2.15,8.65,z+.32*f),(.5,4.81,.46),s*30)
        box('Leading feather','chalk',(s*2.71,4.84+.49*s,z),(.69,5.57-.87*s,.68),-s*15)
        box('Trailing feather','chalk',(s*3.2,5.24+.48*s,z+.39*f),(.49,4.16,.51),s*15)
        box('Inner feather','mist',(s*2.29,5.79+.43*s,z+.27*f),(.49,4.36,.45),-s*30)
        box('Wing root','chalk',(s*3.07,7.16,z+.29*f),(.82,1.28,.61))
        box('Moonstone','ice',(s*3.1,7.27,z+.62*f),(.4,.73,.21))
        box('Folded barb','chalk',(s*1.81,10.9,z+.04*f),(.66,4.68,.63),s*45)
    box('Flight vane','chalk',(-.63*f,10.78,z+.31*f),(.72,6.15,.53),-45*f)
    box('Crossing vane','mist',(.82*f,10.64,z),(.54,5.41,.61),45*f)
    box('Pearl shield','chalk',(0,11.86,1.62*f),(1.57,1.57,.57),45)
    box('Eye socket','indigo',(0,11.86,1.98*f),(1.06,1.06,.26),45)
    box('Glacial eye R','ice',(0,11.86,2.16*f),(.73,1.17,.27))
    for s in (-1,1):
        box('Lash','mist',(.66*s,11.86,1.88*f),(.24,.98,.36))

# Two alternating ribbons enclose the blade. Each luminous inlay sits between raised lips.
stations = [(1.94,12.38),(1.61,15.93),(1.375,21.10),(1.11,25.40),(.74,29.87)]
for j,(x,y) in enumerate(stations):
    w = [.73,.55,.48,.45,.36][j]
    for s in (-1,1):
        box('Return','mist',(s*x,y,0),(w,1.04,1.93))
        for f in (-1,1):
            box('Turned lip','chalk',(s*x,y+.11*s*f,.98*f),(w+.12,1.05,.51))
veins = []
for f in (-1,1):
    for j,(angle,width) in enumerate([(45,1.02),(30,.92),(30,.81),(22.5,.69)]):
        a,low = stations[j]
        b,h = stations[j+1]
        sign = f*(-1)**j
        x,y,angle = sign*(b-a)/2,(low+h)/2,-angle*sign
        length = math.hypot(a+b,h-low)
        box('Ribbon bed','ice',(x,y,.94*f),(width,length+.31,.32),angle)
        for s in (-1,1):
            dx,dy,_ = fast.matrix_zyx(0,0,angle) @ [s*(width+.28)/4,0,0]
            box('Ivory ribbon','chalk',(x+dx,y+dy,1.16*f),((width-.28)/2,length+.24,.36),angle)
        veins.append(((x,y,1.17*f),angle,2.83 if j==0 else length-1.62))

# Beyond the stop the two strips roll through each other, then travel together to a fine point.
box('Socket end','ice',(0,31.33,0),(1.36,.53,1.65))
for f in (-1,1):
    box('Silk of flame','chalk',(-f*.34,31.45,f*.92),(.57,3.91,.55),-15*f)
    box('Helix fold','mist',(f*.13,33.24,f*.47),(.58,1.19,1.19))
    box('Windward curl','chalk',(f*.5,34.59,f*.29),(.51,2.69,.65),-15*f)
    box('Whip joint','ice',(f*.78,35.68,f*.29),(.46,.82,.72))
    box('Returning curl','chalk',(f*.4,36.9,f*.29),(.43,2.87,.55),22.5*f)
box('Last crossing','mist',(-.07,38.1,0),(.54,.76,.94))
box('Short tongue','chalk',(-.54,38.7,-.24),(.32,1.8,.4),30)
box('Pearl point','chalk',(-.99,39.43,-.24),(.2,.48,.28))
box('Tall tongue','chalk',(-.35,39.25,.19),(.45,2.77,.52),15)
box('Flame bend','mist',(-.56,40.43,.19),(.41,.64,.49))
box('Needle','chalk',(-.12,41.61,.19),(.31,2.76,.38),-22.5)
box('Needle point','chalk',(.42,43.05,.19),(.18,.9,.22))

# Pale left hilt and pierced crossguard. The blue crystal is set between crossing quills.
hand = L
for y,w,h,d,m in [(.31,.29,.62,.36,'edge'),(.76,.74,.63,.72,'glass'),(1.12,1.42,.45,1.16,'chalk'),
                  (7.52,1.47,.43,1.1,'chalk'),(7.9,1.68,.51,1.13,'indigo')]:
    box('Hilt finial',m,(0,y,0),(w,h,d))
for s in (-1,1):
    box('Quillon root','mist',(s*1.24,8.91,0),(.54,2.7,.89),-45*s)
    box('Open hook','chalk',(s*2.04,9.94,0),(.4,1.14,.69),s*15)
    box('Feather point','mist',(s*1.83,10.75,0),(.25,.97,.43),s*15)
    box('Hilt thorn','chalk',(s*1.42,8.37,0),(.39,1.83,.75),s*45)
for f in (-1,1):
    for s in (-1,1):
        box('Iris','chalk',(s*.97,9.38,f*.54),(.4,3.23,.29),-s*45)
        box('Woven talon','mist',(s*.88,9.08,f*.51),(.32,2.62,.32),s*45)
        box('Frost thorn','chalk',(s*1.32,10.45,f*.48),(.31,2.02,.29),s*22.5)
    box('Eye seat','indigo',(0,8.97,f*.576),(1.03,1.03,.23),45)
    box('Glacial eye L','ice',(0,8.97,f*.68),(.73,1.14,.12))

# Straight stiletto. The two raised obsidian banks leave a deep, broken central cut.
for low,high,width,depth in [(7.75,13,2.4,.48),(13,17.75,2.24,.46),(17.75,20.28,2.02,.42),
                             (20.28,23.8,1.82,.39),(23.8,26.5,1.42,.36),(26.5,28.35,1.14,.32),
                             (28.35,29.43,.82,.28),(29.43,30.18,.51,.24),(30.18,30.75,.22,.2)]:
    box('Knife edge','edge',(0,(low+high)/2,0),(width,high-low,depth))
    box('Obsidian plane','glass',(0,(low+high)/2,0),(width*.84,high-low,depth*1.32))
box('Fuller bed','night',(0,17.37,0),(.91,18.92,.72))
box('Terminal facet','glass',(0,27.33,0),(.53,2.89,.57))
for s in (-1,1):
    box('Obsidian point','edge',(s*.29,29.41,0),(.17,2.16,.26),15*s)
for f in (-1,1):
    for s in (-1,1):
        for y,h,x,w,d in [(15.25,11.1,.704,.56,.23),(22.13,3.63,.6,.45,.18),(25.07,2.8,.48,.31,.15)]:
            box('Obsidian facet','glass',(s*x,y,f*.319),(w,h,d))
        box('Fissure bank','night',(s*.32,17.85,f*.47),(.29,15.56,.36))
        box('Flute','glass',(s*.52,17.75,f*.441),(.18,14.15,.23))
        box('Shoulder cut','edge',(s*.78,12.37,f*.449),(.15,3.85,.14))
        box('Fading ridge','night',(s*.238,26.27,f*.363),(.18,1.84,.22))
    box('Tip glint','night',(0,28.23,f*.247),(.24,1.91,.22))
    box('Flint tooth','glass',(.18,13.93,f*.51),(.2,.83,.34))
    box('Flint tooth','glass',(-.18,22.78,f*.51),(.2,.94,.34))

# Shallow inlays and stepped two-cube wisps park in the closed cores of the two grips.
def light(name, kind, home, size, target, angle=0, drift=None):
    bone(name,home,hand)
    box(name,kind,home,size,parent=name)
    effects[name] = (np.subtract(target,home),angle,drift)


for hand,label,grip,eye,depth in [(H,'R',4.75,11.86,2.295),(L,'L',4.35,8.97,.74)]:
    for j,f in enumerate((-1,1)):
        light('Glacial_eye_'+label+str(j),'frost',(0,grip-2.34,f*.235),(.43,.81,.14),(0,eye,f*(depth+.07)))
        for k in range(4):
            home = ((k-1.5)*.225,grip+.19,f*.235)
            if hand==H:
                p,angle,length = veins[4*j+k]
                light(f'Frost_{j}_{k}','frost',home,(.19,min(length,3.91),.14),p,angle)
            else:
                y,length = [(12.69,3.19),(16.22,3.43),(20.16,3.86),(24,3.09)][k]
                light(f'Fissure_{j}_{k}',('violet','flare','flare','violet')[k],home,
                      (.18,length,.14),((-.051,.047,-.041,.034)[k],y,f*.43))
    for j,s in enumerate((-1,1,-1,1)):
        x,y = ([(3.11,13.58),(2.45,17.85),(2.24,22.1),(1.84,28.2)] if hand==H else
               [(1.98,12.52),(1.92,16.81),(1.79,20.56),(1.44,25.51)])[j]
        name = f'Wisp_{label}_{j}'
        home = (0,grip-2.15+j*1.4,0)
        color = ('frost','violet','frost','frost')[j] if hand==H else ('flare','violet','flare','violet')[j]
        light(name,color,home,(.34,.81,.25),(s*x,y,1.16 if hand==H else .62),s*22.5,(s*.84,1.67,.28))
        box('Wisp crest',color,(s*.19,home[1]+.43,0),(.23,.54,.18),parent=name)

# Seven-chip ramps. A long directional cut is shared by relief, pigment and roughness.
ramps = {
    'chalk':'8599b3 a1b6c9 c0d0dc dce6e7 ecf1ec f9f6ec fffceb',
    'mist':'5c7495 7a94ae 99afc4 b4cad8 ccdde3 e1ebeb f6f4ed',
    'ice':'194061 245e83 3884a1 5aaec4 7dd5dd a2ebe9 d8fff5',
    'indigo':'111629 17263c 253551 364968 506580 72889a 94abb6',
    'glass':'0c0b16 13121f 201d2c 2c2634 413449 58495c 706076',
    'edge':'1b1526 292134 372e42 4b4052 63586c 80778d b09c9c',
    'night':'100e22 19112a 27173c 392451 52346b 68478d 9774b0',
    'silver':'141c30 23314b 344761 70879c acc7cf d1f2f1 f7ffff'}
ink.METALS.add('silver')
for name,colors in ramps.items():
    rough = (203,234) if name in ('chalk','mist','ice') else (175,215)
    metal = name=='silver'
    ink.RECIPES[name] = ink.Recipe(colors,(80,126) if metal else rough,(188,225) if metal else (0,0),45 if metal else 65)
lights = ['frost','flare','violet']
ink.RECIPES['ember'] = ink.Recipe('183d79 165aa1 0675ba 068cca 13a9df 35cbf1 68e5fa '
    '48002f 6a0533 850832 a0073a c40c3e e91640 ff3749 '
    '260958 390c71 501095 6714af 8415cb a423e4 ca43f3',(98,136),(0,0),100,tuple(range(7))*2)


def paint(i,side,mat,w,h):
    b = ink.Brush(w,h,side,i)
    u,v = (b.y,b.x) if h>=w else (b.x,b.y)
    l,d = max(w,h),min(w,h)
    if mat in lights:
        phase = abs(v-(d-1)*.5)/d + abs(u/l-.46)*.79
        b.tone[:] = 7*lights.index(mat)+np.clip(6-np.floor(phase*7),1,6)
        return ink.channels('ember',b.tone,127+b.tone%7),b.tone
    # Cool shadow planes, bone grain, tapering channels and a broken ridge highlight.
    base = dict(up=4,south=3,north=3,east=2,west=3,down=2)[side]
    if mat in ('glass','night'):
        base -= 1
    if mat=='chalk' and side=='south':
        base += 1
    if side=='north':
        v = d-1-v
    b.tone.fill(base)
    cut = u + .56*v - l*(.2+.07*(i%6))
    b.tone[(v>.69*d) | (u-.8*v<.07*l)] = base-1
    b.tone[(cut>0)&(cut<.21*l)&(v<.7*d)] = base+1
    if l>=7:
        b.tone[(v==0)&(u>.25*l)&(u<.88*l)] = base+1
        b.tone[(v==d-1)&(u>.42*l)] = base-1
    if d>=4 and l>=12:
        nick = u - abs(v-.45*d)*1.6 - l*(.53 if i%2 else .24)
        b.tone[(nick>=0)&(nick<2)&(v<.75*d)] = base-1
        b.tone[(nick>=2)&(nick<4)&(v<.6*d)] = base+1
    if mat=='indigo' and l>=18:
        cord = (u+np.minimum(v,d-1-v))%8
        b.tone[:] = np.choose(cord,[1,1,2,2,3,3,2,2])
    if mat in ('glass','night','edge') and l>16:
        flute = u + 3*abs(v-.5*(d-1))
        b.tone[(flute<.32*l)&(v<.5*d)] = base+1
        b.tone[(flute>.78*l)&(flute<.85*l)] = base-1
    if mat=='silver':
        b.tone[:] = 2 if side=='down' else 4 if side=='up' else 3
        b.tone[cut<0] = 2
        b.tone[(cut>=0)&(cut<.43*l)] = 4
    return ink.channels(mat,b.tone,122+2*b.tone),None


# Shelves share coordinates across the two materials. Each face has its own 2 px extrusion.
N, F = 768, 192
atlas = {k:np.full((N,N)+np.shape(v),v,np.uint8) for k,v in
         dict(albedo=[19,17,33,255],normal=[128,128,255],height=128,metallic=0,
              roughness=228,emissive=[0,0,0]).items()}
frames = np.zeros((8,F,F,3),np.uint8)
tones = ink.RECIPES['ember'].palette
beat = np.arange(8)[:,None]*math.tau/8 - (np.arange(21)[None,:]%7-3)*.64
pulse = np.rint(tones[None,:,:]*(.78+.22*np.cos(beat))[:,:,None]).astype(np.uint8)
tiles, uvs = {}, {}
for live,limit in [(True,F),(False,N)]:
    x,y,row = (0 if live else F),0,0
    for (i,side),(mat,w,h) in sorted(faces.items(),key=lambda pair:-pair[1][2]):
        if (mat in lights)!=live:
            continue
        if x+w+6>limit:
            y += row
            x,row = (F if not live and y<F else 0),0
        tile,codes = paint(i,side,mat,w,h)
        tiles[i,side] = tile
        uv = uvs[i,side] = [x+2,y+2,x+w+2,y+h+2]
        cubes[i]['faces'][side] = dict(uv=uv,texture=4 if live else 0)
        for ch,pixels in tile.maps.items():
            atlas[ch][y:y+h+4,x:x+w+4] = np.pad(pixels,[(2,2)]*2+[(0,0)]*(pixels.ndim-2),'edge')
        if live:
            frames[:,y:y+h+4,x:x+w+4] = pulse[:,np.pad(codes,2,'edge')]
        x += w+6
        row = max(row,h+6)
atlas['mer'] = np.dstack((atlas['metallic'],atlas['emissive'].max(2),atlas['roughness']))
strip = frames.reshape(8*F,F,3)
for ch,pixels in atlas.items():
    ink.save_channel(TEX/(ch+'.png'),ch,pixels)
ink.save_channel(TEX/'emissive_anim.png','emissive',strip)
metrics = ink.audit_deai_textures(tiles,uvs=uvs,atlas=dict(atlas,emissive_anim=strip))
metrics.update(cubes=len(cubes),orthogonal=sum(not any(c['rotation']) for c in cubes),
               bones=len(bones),px_per_BB=4,padding_px=2,flipbook=dict(size=F,frames=8,fps=10))
(ART/'deai_metrics.json').write_text(json.dumps(metrics,indent=2)+'\n')

# Pose tuples give the two pommel positions and Z rotations. Only turn after full withdrawal.
IDLE, DRAW, DEMON, HOME = 'idle_sheathed_combined','draw_split_demon','demon_mode_loop','sheathe_recombine'
lock = (0,0,0, 0,0,0)
stance = (5,0,-12, -5.75,6.5,17)
draw = [(0,lock),(4,(0,.2,0, 0,-.6,0)),(8,(0,2,0, 0,-4.75,0)),
        (15,(0,8,0, 0,-17.5,0)),(19,(0,9.8,0, 0,-21.7,0)),(22,(0,10,0, 0,-22.25,0)),
        (25,(1,10,0, -2,-22.25,0)),(30,(4,10,0, -9,-22.25,0)),
        (36,(6,6,-9, -12,-9,32)),(42,(6.5,1,-16, -8,4,26)),(48,stance),(60,stance)]
score = {IDLE:[(0,lock),(12,(0,.16,0, 0,.16,0)),(24,lock),(36,(0,-.16,0, 0,-.16,0)),(48,lock)],
         DRAW:draw, DEMON:[(0,stance),(12,(5.7,.6,-15, -6.5,5.9,22)),(24,stance),
                           (36,(4.7,-.4,-10, -5.6,7.23,14)),(48,stance)],
         HOME:[(60-f,v) for f,v in reversed(draw)]}
slide = [(0,-1.43),(22,-1.43),(25,-1.17),(29,-.19),(32,0),(60,0)]
grip_keys = {IDLE:[(0,-1.43),(48,-1.43)],DRAW:slide,DEMON:[(0,0),(48,0)],
             HOME:[(60-f,z) for f,z in reversed(slide)]}


def key(channel,f,values,mode='linear'):
    return dict(channel=channel,time=f/24,interpolation=mode,uuid=uid(f'{clip}/{name}/{f}/{channel}'),
                data_points=[dict(zip('xyz',[str(round(float(v),6)) for v in values]))])


def ignite(clip,j,target,angle,drift):
    # Keep the back face seated as each inlay pulses. Wisps reset at zero scale.
    if drift is None:
        loop = [(f,0,k) for f,k in [(0,1),(6,.84),(12,.94),(18,.77),(24,1),
                                     (30,.84),(36,.94),(42,.77),(48,1)]]
    else:
        life = [(0,0,0),(5,.27,1),(12,.72,.68),(18,1,0),(21,0,0)]
        loop = [(f+t,u,k) for t in (-5+j%2*9,19+j%2*9,43+j%2*9)
                for f,u,k in life if 0<=f+t<=48]
        if j%2:
            loop = [(0,0,0)]+loop+[(48,0,0)]
    _,a,k = loop[0]
    flight = {IDLE:[(0,0,0),(48,0,0)], DEMON:loop,
              DRAW:[(0,0,0),(48,0,0),(49,0,0),(52+j%3,0,0),(60,a,k)],
              HOME:[(0,a,k),(7,a+.41,0),(8,0,0),(60,0,0)]}
    keys = []
    for f,u,size in flight[clip]:
        parked = clip==IDLE or clip==DRAW and f<=48 or clip==HOME and f>=8
        pos = target.copy()
        if drift is None:
            pos[2] -= np.sign(target[2])*.07*(1-size)
        else:
            pos += u*np.array(drift)
        mode = 'step' if (clip,f) in [(DRAW,48),(HOME,7)] else 'linear'
        keys += [key('position',f,O if parked else pos,mode),key('scale',f,[size]*3),
                 key('rotation',f,(0,0,0 if parked else angle),mode)]
    return keys


clips = []
for clip,poses in score.items():
    animators = {}
    for j,name in enumerate(tree):
        if name in effects:
            keys = ignite(clip,j,*effects[name])
        elif name==H:
            keys = [key('position',f,(0,0,z)) for f,z in grip_keys[clip]]
        else:
            keys = []
            for f,pose in poses:
                x,y,angle = pose[:3] if name==R else pose[3:]
                keys += [key('position',f,np.array([x,y,0])-offset[name]),key('rotation',f,(0,0,angle))]
        animators[uid(name)] = dict(name=name,type='bone',rotation_global=False,keyframes=keys)
    clips.append(dict(name=clip,uuid=uid(clip),snapping=24,length=poses[-1][0]/24,
                      loop='loop' if clip in (IDLE,DEMON) else 'once',animators=animators))

materials,textures = [],[]
for group,size,count in [('Ivory and obsidian',N,1),('Dragon fire',F,8)]:
    materials.append(dict(name=group,uuid=uid(group),is_material=True))
    for ch in ('albedo','normal','height','mer'):
        pixels = atlas[ch]
        glow = count==8 and ch=='albedo'
        if count==8:
            pixels = strip if glow else np.tile(pixels[:F,:F],(8,1)+(1,)*(pixels.ndim-2))
            if ch=='mer':
                pixels[:,:,1] = strip.max(2)
        buf = io.BytesIO()
        Image.fromarray(pixels).save(buf,format='PNG')
        label = 'emissive_anim' if glow else ch+('_anim' if count==8 else '')
        textures.append(dict(name=label+'.png',uuid=uid(label),id=str(len(textures)),group=uid(group),
            internal=True,path='',mode='bitmap',visible=True,pbr_channel='color' if ch=='albedo' else ch,
            width=size,height=size*count,uv_width=size,uv_height=size,file_format='png',
            render_mode='emissive' if glow else 'default',fps=10,frame_time=2,frame_order_type='loop',
            source='data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode()))
model = dict(meta=dict(format_version='5.0',model_format='free',box_uv=False),name='Blazing Liel · 炽光双剑耶利亚',
             model_identifier='zohshia_db_v2',resolution=dict(width=N,height=N),elements=cubes,groups=bones,
             outliner=[tree[R],tree[L]],textures=textures,texture_groups=materials,animations=clips)
MODEL.write_text(json.dumps(model,ensure_ascii=False,separators=(',',':')),encoding='utf-8')

# Studio plates use the same quads as the project, including the back of every crossing.
scene = fast.BBScene(MODEL)


def shot(w,h,clip=None,f=0,angles=O,only=None,focus=None,zoom=None,passes=False,margin=1.1):
    scene.bb['outliner'] = [tree[only]] if only else model['outliner']
    raw,_ = scene.collect_quads(clip,f/24)
    turn = fast.matrix_zyx(*angles)
    quads = [(p@turn.T,uv,n) for p,uv,n in raw]
    if focus is None:
        cam = pbr.camera([0,0,1],quads,w,h,margin)
    else:
        axis = np.diag([zoom,-zoom,1.])
        cam = axis, np.array([w/2,h/2,0])-((offset[only]+focus)@turn.T)@axis
    projected = np.array([q[0] for q in quads])@cam[0]+cam[1]
    keep = ((projected[:,:,:2].max(1)>0)&(projected[:,:,:2].min(1)<[w,h])).all(1)
    mask,hits = pbr.raster([q for q,k in zip(quads,keep) if k],cam,w,h)
    maps = dict(atlas,albedo=atlas['albedo'].copy(),emissive=atlas['emissive'].copy(),mer=atlas['mer'].copy())
    frame = frames[int(f*10/24)%8]
    maps['albedo'][:F,:F,:3] = maps['emissive'][:F,:F] = frame
    maps['mer'][:F,:F,1] = frame.max(2)
    layers = {}
    if passes:
        u,v = hits[:,3:5].astype(int).T
        for channel,data in maps.items():
            pixels = np.full((h,w,3),[29,35,48],np.uint8)
            pixels[mask] = data[v,u,:3] if data.ndim==3 else data[v,u,None]
            layers[channel] = Image.fromarray(pixels)
    rgb,emission = pbr.shade(quads,hits,np.array([0,0,1]),maps,np.array([0,0,5000]))
    rgb = rgb*[.81,.85,.91]-.36*emission
    highlights = np.maximum(0,rgb-.55)
    rgb = np.minimum(.55,rgb)+.45*highlights/(highlights+.45)
    y,x = np.ogrid[:h,:w]
    u,v = x.astype('f')/w,y.astype('f')/h
    ice = np.exp(-4.9*((u-.56)**2+(v-.38)**2))
    ash = np.exp(-8*((u-.18)**2+(v-.48)**2))
    canvas = np.array([10,14,26],'f')+ice[...,None]*np.array([48,69,80],'f')
    canvas += ash[...,None]*np.array([60,44,53],'f')
    canvas[mask] = 255*np.where(rgb<=.0031308,12.92*rgb,1.055*rgb**(1/2.4)-.055)
    light = np.zeros((h,w,3),np.uint8)
    light[mask] = np.rint(emission*255).astype(np.uint8)
    for radius,gain in [(.37,.29),(.97,.31),(1.85,.18)]:
        glow = Image.fromarray(light).filter(ImageFilter.GaussianBlur(radius*cam[0][0,0]))
        canvas += gain*np.asarray(glow,dtype='f')
    layers['lit'] = Image.fromarray(np.rint(canvas.clip(0,255)).astype(np.uint8))
    return layers if passes else layers['lit']


pearl, sea, gold, silver = '#f6f3eb','#97e2e6','#e6bb8b','#b8c7d3'
fonts = ['Avenir Next','Supplemental/Baskerville','Hiragino Sans GB','Menlo']


def text(page,x,y,string,size,color=pearl,face=0,anchor='lm'):
    font = ImageFont.truetype('/System/Library/Fonts/'+fonts[face]+'.ttc',size,[2,0,0,0][face])
    ImageDraw.Draw(page).text((x,y),string,font=font,fill=color,anchor=anchor)


def page_for(w,h,title,section):
    page = Image.new('RGB',(w,h),'#10151f')
    text(page,60,54,'12     /     Z O H   S H I A       •       D U A L   B L A D E S',22,sea)
    text(page,57,117,title,68,pearl,1)
    text(page,w-60,56,'炽光双剑耶利亚',34,pearl,2,'rm')
    text(page,w-60,120,section,26,silver,0,'rm')
    ImageDraw.Draw(page).line((60,170,w-60,170),fill='#465662',width=2)
    return page


def panel(page,im,x,y,number,title):
    page.paste(im,(x,y))
    text(page,x,y+im.height+36,number,24,gold,3)
    text(page,x+62,y+im.height+36,title,29)


hero = shot(2440,2300,DEMON,7,(-8,13,-28),margin=1.11)
hero.save(ART/'pbr_hero.png')
page = page_for(2840,2090,'Blazing Liel','Edit pose    /    Ivory shell and black glass')
panel(page,shot(720,1788),60,200,'01','Front     +Z')
panel(page,shot(720,1788,angles=(0,180,0)),804,200,'02','Rear     −Z')
panel(page,shot(1232,540,angles=(-8,20,-86),only=R,focus=(0,10.4,0),zoom=52),
      1548,200,'03','Swept basket and centered grip')
panel(page,shot(604,540,angles=(-86,0,0),only=R,focus=(0,12,-.25),zoom=66),
      1548,824,'04','Open mouth and sliding grip')
panel(page,shot(604,540,angles=(4,151,-32),only=R,focus=(0,19,0),zoom=54),
      2176,824,'05','Rear weave')
panel(page,shot(1232,540,angles=(9,-16,-77),only=L),1548,1448,'06','Obsidian stiletto and woven bone guard')
page.save(ART/'showcase_sheet.png')

page = page_for(3240,1580,'Living shell','Blazing Liel    /    24 fps')
for j,(clip,f,title,note,roll) in enumerate([
        (IDLE,0,'Combined','Obsidian inside the shell',-11),
        (DRAW,12,'Mid-draw','Straight withdrawal',-8),
        (DRAW,48,'Dual wield','Separate grips',4),
        (DEMON,7,'Demon Mode','Both cores ignited',5),
        (HOME,50,'Recombining','Return along the channel',9)]):
    x = 60+628*j
    im = shot(608,1210,clip,f,(-5,10,roll),margin=1.06)
    panel(page,im,x,200,'0'+str(j+1),title)
    text(page,x+60,1504,note,25,silver)
    text(page,x+600,1504,f'F{f:02}',23,sea,3,'rm')
page.save(ART/'morph_strip.png')

# Two close-ups per map. Undo the stance roll for the horizontal material strips.
page = page_for(2800,2130,'Surface and light','4 px / BB    •    OpenGL +Y    •    8 frames at 10 fps')
shell_center = [0,4.75,0]+fast.matrix_zyx(0,0,-12)@[0,11.25,0]
leaf_center = [0,4.35,0]+fast.matrix_zyx(0,0,17)@[0,12.15,0]
shell = shot(876,269,DEMON,0,(0,0,-78),R,shell_center,28,True)
leaf = shot(876,210,DEMON,0,(0,0,-107),L,leaf_center,28,True)
for j,(channel,label) in enumerate([('albedo','Albedo'),('normal','Normal'),('height','Height'),
        ('roughness','Roughness'),('metallic','Metallic'),('emissive','Emission'),
        ('mer','MER     /     Metal, emission, roughness'),('lit','Studio light')]):
    pair = Image.new('RGB',(876,484),'#10151f')
    pair.paste(shell[channel])
    pair.paste(leaf[channel],(0,274))
    panel(page,pair,60+902*(j%3),200+631*(j//3),'0'+str(j+1),label)
for j,frame in enumerate(frames):
    x,y = 1864+j%4*221,1462+j//4*244
    for k,kind in enumerate(lights):
        u,v,r,b = max((uv for key,uv in uvs.items() if faces[key][0]==kind and key[1]=='south'),
                      key=lambda uv:uv[3]-uv[1])
        swatch = Image.fromarray(frame[v:b,u:r]).resize((61,163),Image.Resampling.NEAREST)
        page.paste(swatch,(x+k*68,y))
    text(page,x+100,y+197,f'{100*j:03} ms',21,silver,3,'mm')
text(page,1864,1982,'09',24,gold,3)
text(page,1926,1982,'Pulse    /    Ice, crimson and violet',29)
text(page,60,2060,'BLAZING LIEL      /      Lattice above, stiletto below',23,sea)
page.save(ART/'pbr_channels_sheet.png')
