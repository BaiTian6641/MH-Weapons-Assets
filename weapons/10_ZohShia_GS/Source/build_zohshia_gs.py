#!/usr/bin/env python3
"""Blazing Veiah • Free 5.0. Local +Y runs from guard to point, -X is the spine."""
import base64
import json
import math
import sys
import uuid
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / '_inputs'))
import deai_mc_tex as ink
import preview_bbmodel_fast as fast
import preview_pbr as ggx

MODEL = ROOT / 'Model/ZohShia_GS_V2.bbmodel'
TEX, ART = ROOT / 'Textures', ROOT / 'Preview'
BODY = 'Veiah'
bones, children, cubes, materials = {}, {}, [], []
slides, sparks = {}, {}
zero = [0, 0, 0]


def uid(name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'Tass/Veiah/10/' + name))


def bone(name, x, y, z):
    bones[name] = dict(name=name, uuid=uid(name), origin=[x, y, z], rotation=zero,
                       export=True, visibility=True, isOpen=False, color=len(bones) % 8)
    children[name] = []
    return name


def box(label, mat, x, y, z, w, h, d, angle=0, owner=BODY):
    assert min(w, h, d) >= .15 and owner in bones
    p, r = np.array([x, y, z]), np.array([w, h, d]) / 2
    name = f'{label}_{len(cubes):03d}'
    part = dict(name=name, type='cube', uuid=uid(name), box_uv=False, autouv=0,
                origin=p.tolist(), rotation=[0, 0, angle], faces={}, shade=True, color=0)
    part['from'], part['to'] = (p-r).round(6).tolist(), (p+r).round(6).tolist()
    children[owner].append(part['uuid'])
    materials.append(mat)
    cubes.append(part)


bone(BODY, 0, -6, 0)
# Hollow reliquary. The two side stiles carry the entire tang across the ember vault.
box('Throat', 'char', 0, 5.125, 0, 5.5, 11.25, 1.8)
box('Heel', 'char', -.25, 3.75, 0, 8, 6, 1.96)
box('Web', 'char', 0, 22.5, 0, 5.5, 12, 1.8)
box('Wishbone', 'char', -.25, 30.25, 0, 7, 10.5, 1.76)
box('Pitch', 'char', -1.9, 36.5, 0, 5, 7, 1.62)
box('Kite', 'char', -4.2, 39.45, 0, 2.62, 6.5, 1.32, 0)
box('Runner', 'char', -3.65, 37.75, 0, 3.5, 4.75, 1.86)
for s in (1, -1):
    box('Stile', 'char', 1.74*s, 13.75, 0, 2.12, 6.6, 1.78)
    box('Vault', 'char', 0, 13.75, .76*s, 2, 6.45, .38)
    box('Smoke', 'carbon', -2.65, 22.5, s*.65, 1, 10, .57)
    box('Strake', 'carbon', -3.25, 30.5, s*.6, 1.5, 8.5, .66)
    box('Tongue', 'char', -1.5, 18.5, .78*s, 2.25, 6, .42)
for x,y,w,h,d,a in [(-3.42,8,1.58,7,1.38,15), (-3,13.75,1,8.5,1.48,0),
                    (-3.32,24,1.48,6,1.35,0), (-4,30,1.66,7,1.48,0),
                    (-4.64,35,1.42,7,1.32,0)]:
    box('Cinder', 'char', x, y, 0, w, h, d, a)

# White edge follows one continuous outside contour, from the heel to the hawk point.
# Place each cube inside its chord so the outer corners coincide exactly.
def bevel(start, end, width, depth, material, label, inset=0):
    x,y = start
    dx,dy = end[0]-x,end[1]-y
    length = math.hypot(dx,dy)
    r = (inset+width/2)/length
    box(label,material,x+dx/2-r*dy,y+dy/2+r*dx,0,
        width,length,depth,math.degrees(math.atan2(-dx,dy)))


for x,y,w,h,d in [(3.1,8,2.65,5.75,.89),(3,14.25,2.1,9.5,.83),
                  (2.75,13.5,1.7,10,1.38),(3.3,20,1.65,4.25,1.42)]:
    box('Heel_bevel','bone',x,y,0,w,h,d)
rim = [(4.05,18.75),(6.65,24),(6.65,31.75),(4.40,38.4),(.70,43.55),
       (-3.65,47.22),(-7.6,49.27),(-9.95,50.02),(-11.6,50.28)]
for a,b,w,d in zip(rim,rim[1:],(3.6,4.2,5.25,5,4.4,3.1,1.35,.46),
                    (.96,.99,.94,.90,.84,.78,.69,.61)):
    bevel(a,b,w,d,'edge','Edge')
for a,b,w,d in zip(rim[1:],rim[2:],(3.25,4.2,4,3.25,1.97,.81),
                    (1.65,1.71,1.58,1.44,1.19,.88)):
    bevel(a,b,w,d,'bone','Bevel',.42)
box('Recurve','edge',5.25,21,0,1.05,4.25,.76,26)
box('Upper_sail','bone',2.7,30.85,0,3.75,11.25,1.79)
box('Shoulder','frost',.6,36.8,0,3.8,7.75,1.77)
box('Wing_root','char',-2.2,37.7,0,4.65,8.5,1.64)
box('Wing_slit','char',-4.4,41.1,0,3,5.75,1.4)
box('Outer_sail','bone',-2.85,43.1,0,3.6,8.9,1.53,44)
box('Pinion','edge',-6.4,46.84,0,2.15,6.25,1.26,56)

# Opposed open ivory wraps over the existing dark tang.
box('Tang', 'hide', 0, -6.25, 0, 1.5, 13, 1.5)
for s in (1,-1):
    box('Reed','char',s*.8,-6.25,0,.5,12,1.25)
    for j in range(4):
        for q in (1,-1):
            box('Braid','bone',0,-2-3*j,s*(.86+.055*q),.46,3.75,.43,30*q)
    for y in (-.65,-12):
        box('Spur','carbon',s*1.05,y,0,.75,1.25,1.75)
    box('Barb','frost',1.04*s,-13.04,0,.59,2.85,1.30,-30*s)
    box('Pommel_inlay','lilac',0,-13.78,s*.89,.61,2.5,.33)
    box('Pommel_facet','smoke',.39*s,-14.36,0,.47,2.35,1.5)
for y,w,h,d,m in [(-.5,2.75,1,2.25,'carbon'),(-11.9,2.5,.5,2,'smoke'),
                   (-12.75,2.6,1,2.05,'char'),(-13.7,1.8,1.75,1.8,'carbon'),
                   (-15.3,1,2.75,1.36,'char'),(-16.75,.57,2.35,.83,'carbon'),
                   (-17.8,.26,1.5,.45,'char')]:
    box('Ferrule',m,0,y,0,w,h,d)

# The white hook and the black inner filament share the same root at the ricasso.
box('Yoke','char',-.25,2.55,0,7.75,2.75,2.15)
fang = [(3.7,6.45),(6.0,3.15),(6.9,-.5),(6.52,-4.25),(5.35,-6.65),(4.46,-7.72)]
for a,b,w,d in zip(fang,fang[1:],(1.86,1.78,1.26,.8,.35),(1.9,1.68,1.33,.92,.65)):
    bevel(b,a,w,d,'edge','Fang')
for x,y,w,h,d,a in [(3.55,.67,.74,4,1.03,23),(4.27,-2.16,.48,2.65,.78,0),
                    (3.9,-4.05,.32,1.85,.55,-24)]:
    box('Tendril','char',x,y,0,w,h,d,a)
# Fanned black pinions have successively finer shafts and points.
for j,(x,y,angle,length) in enumerate([(-2.85,4.1,24,5.9),(-3.2,3.8,51,6.6),
                                      (-3,3.1,78,6.85),(-2.9,2.4,112,6.4)]):
    dx,dy = -math.sin(math.radians(angle)),math.cos(math.radians(angle))
    for t,w,h,d,m in [(.33,1.28,.75,1.77,'carbon'),(.78,.56,.47,1.25,'char')]:
        box('Quillon',m,x+t*length*dx,y+t*length*dy,0,w,h*length,d-.044*j,angle)
    box('Ivory_root','bone',x+dx,y+dy,0,1.2,1.6,2.25+.04*j)

box('Onyx_heart','char',0,2.45,0,4.35,4.35,2.57,45)
for s in (1,-1):
    side = 'Sun' if s==1 else 'Moon'
    # Short closed lozenges and nested chevrons keep the heart flush to the weave.
    for q in (1,-1):
        box('Fan','frost',q*2.13,3.15,s*(1.21+.015*q),1.75,4.93,.49,-45*q)
        box('Petal','bone',q*1.46,3.17,s*(1.42+.016*q),1.25,4.39,.42,-42*q)
        box('Bud','lilac',q*2.08,3.66,s*1.48,1.23,1.72,.29)
        box('Clasp','bone',q*.93,2.73,s*1.56,.97,1.63,.28)
    box('Lily','edge',0,3.38,s*1.5,2.68,2.68,.47,45)
    box('Iris','lilac',0,3.38,s*1.68,1.26,1.93,.29)
    box('Bead','ice',0,3.4,s*1.78,.58,1.18,.18)

    # A charcoal shutter rides above the real animated inlay, below both feather lanes.
    for j,(x,y,w,h) in enumerate([(0,8.5,1.25,5.2),(.18,13.75,1.25,6.15),(.05,19.5,1,5.75),
                                  (-.16,24,1.25,4),(-.32,28.75,1,5.5),(-.6,33,1,3)]):
        box('Socket','carbon',x,y,s*(.754+.01*(j%2)),w+1,h+.32,.375)
        box('Vein','ember',x,y,s*(.856+.008*(j%2)),w,h,.25)
    for x,y,h in [(-1.42,10.5,8),(1.42,10.25,8.5),(-1.52,20.5,11),
                  (1.36,20.41,11.75),(-1.71,29.5,7.5),(1.2,29.81,7.5)]:
        box('Shale','char',x,y,s*(.761+.0006*y),.74,h,.38)
    for x,y,w,h in [(-.9,9.85,.5,2),(.83,18,.5,2.75),
                    (-.98,22,.5,3),(-1.05,31,.5,1.75)]:
        box('Fault','ember',x,y,s*.834,w,h,.30)
    vent = bone('Mantle_'+side,0,20,s*1.13)
    slides[vent] = (2.36,0,0)
    for j,(x,y,w,h) in enumerate([(0,10.6,2.62,9.8),(-.07,20.65,2.77,10.7),
                                  (-.28,28.76,2.42,6.49),(-.55,33.2,1.64,3.17)]):
        box('Shutter','char',x,y,s*(1.132+.009*(j%2)),w,h,.15,0,vent)
    for x,y,w,h in [(-.47,9,.61,5.6),(.56,15,.46,6.65),(-.61,21,.51,8),
                    (-.86,30,.43,4.3)]:
        box('Shutter_flute','carbon',x,y,s*1.145,w,h,.15,0,vent)

    # Each plume bends once at the shoulder and ends in a narrow split barb.
    # Lower coverts cross the weft. The upper primaries run in long parallel arcs.
    rows = [
        ('Covert',0,10,-2.55,7.5,15,[
            (1.67,7.05,-2.96,12.26,-4.03,14.51,1.04),
            (1.70,10.1,-3.12,15.58,-4.21,17.74,1.10),
            (1.72,13.2,-3.18,18.65,-4.41,20.96,1.18)]),
        ('Alula',-.15,19,-2.67,5.55,14,[
            (1.82,16.23,-3.38,22.26,-4.76,24.47,1.32),
            (1.86,19.45,-3.68,25.84,-5.18,28.04,1.48)]),
        ('Primary',-.55,27,-1.55,3.85,13,[
            (1.55,23.5,-3.98,30.1,-5.87,32.72,2.03),
            (1.75,27.4,-4.30,34.05,-6.38,37.07,2.34)]),
        ('Crown',-2.55,36,-.38,1.10,15,[
            (1.04,31.85,-4.45,38.60,-6.85,41.54,2.43),
            (.25,36.0,-5.15,42.22,-7.44,45.09,2.16)])]
    for j,(label,x,y,dx,dy,turn,plumes) in enumerate(rows):
        rank = bone(label+'_'+side,x,y,s*1.36)
        slides[rank] = (dx,dy,turn)
        z = 1.365 if j%2==0 else 1.609
        for k,(rx,ry,bx,by,tx,ty,width) in enumerate(plumes):
            # Short ends on the cutting side. The broad face overlaps the slim distal shaft.
            for stem,x0,y0,x1,y1,w,lip in [
                    ('Quill',rx,ry,bx,by,width,.0),
                    ('Flight',bx,by,tx,ty,width*.49,.012)]:
                angle = math.degrees(math.atan2(x0-x1,y1-y0))
                span = math.hypot(x1-x0,y1-y0)
                box(stem,'bone' if stem=='Quill' else 'edge',(x0+x1)/2,(y0+y1)/2,
                    s*(z+lip+.004*k),w,span+.58,.15,angle,rank)
            box('Barbule','edge',tx-.03,ty+.15,s*(z+.005),.45+.03*j,1.24,.15,0,rank)
            if j<2:
                box('Warp','frost',-.28,ry+2.88,s*(z-.006),.92+.09*j,7.26,.15,-39,rank)
            else:
                box('Vane','frost',bx+.41,by-.12,s*(z-.006),width*.72,2.35,.15,0,rank)
        if j>=2:
            box('Keel','frost',x,y+.79,s*(z-.005),1.3,4.45,.15,0,rank)

# Six sealed sparks with alternating trajectories on each face.
for k in range(6):
    s = 1 if k%2 else -1
    y = 11.875 + .75*k
    name = bone('Spark_'+str(k+1), 0,y,0)
    sparks[name] = (s, k, y)
    box('Spark', 'ember', 0,y,0,.5,.5,.5,0,name)

# Painted ramps. Reverse faces have their own strokes and a slightly cooler key.
ink.RECIPES.update({
    'bone': ink.Recipe('555477 777b9a 9b9fb9 bcc0cf d9d9df ece9e4 fff5df', (190,230),(0,0),66),
    'edge': ink.Recipe('716d94 8988ae b0b2c9 cfd3df e8e7e5 f6f0e6 fff9ec', (188,217),(0,0),58),
    'frost': ink.Recipe('474464 68688a 878caa acb5cc cdd3e2 e5e5ed faf4ec', (193,231),(0,0),71),
    'lilac': ink.Recipe('493863 6b588f 8679ab a899c4 c7bce2 dedbf4 f1edf9', (189,222),(0,0),75),
    'char': ink.Recipe('0d0c1b 161428 212034 302e43 43415a 565773 797891', (173,223),(0,0),45),
    'carbon': ink.Recipe('141126 211d33 302843 403b56 555573 706e8c 9292ac', (168,202),(0,0),54),
    'smoke': ink.Recipe('251f3c 38324e 4a465f 69627e 88849c aca9bc d4cfdb', (88,141),(95,176),72),
    'hide': ink.Recipe('100d1d 1d1828 292137 382c44 564257 715665 927077', (207,239),(0,0),45),
    'ice': ink.Recipe('16132f 322663 4939a9 5c68d4 73a6f5 93e0ff d5fcff', (64,106),(0,0),91),
    'ember': ink.Recipe('100d2b 261554 4234ae 4c56ef 387eff 47c8ff bbfcff', (68,105),(0,0),100)
})
# Broad vanes with a hooked split in the rachis, flaked graphite and a folded wrap.
split = ('....++','...+++','..++..','..+..-','.++..-','.++.-.','.+.--.','...-..','..--..')
fork = ('....--','...---','...-..','..--..','..-.++','.--.++','---...','-.....')
flake = ('..+++..','.++++..','++..--.','....---','......-')
chip = ('..--.', '---..', '...++')
soft = {'+': (1,1), '-': (-1,-2)}
faces = ('south','north','east','west','up','down')


def paint(i, side, w, h):
    mat, label = materials[i], cubes[i]['name'].split('_')[0]
    seed = i*13 + faces.index(side)*7
    b = ink.Brush(w,h,side,seed)
    if side=='north':
        b.light = -.12
    u, v = b.u, b.v
    if mat == 'ember':
        line = abs(u-.46-.14*np.sin(7*v+seed))
        b.volume(4.6-5*line-.65*v, 4-8*line)
        b.dab((line<.17)&(v<.44), 5, 132)
        if label=='Spark':
            b.dab(u>0, 6 if i%3 else 5, 131)
        if label=='Fault':
            b.dab(v>.65, 2, 126)
        b.height[:] = 125 + b.tone
    elif mat in ('bone','edge','lilac','frost'):
        # Silver-white tips shade into lilac at the feather roots. Scutes sit over the weft.
        base = 4.7 if mat=='edge' else 4.62
        keel = .35+.12*np.sin(4*v+seed)
        b.volume(base+.56*(1-2*v)-1.65*abs(u-keel), 2-4*abs(u-keel)-2*v)
        if h>=6 and label in ('Quill','Warp','Plume','Fan','Flight','Petal','Sepal','Bevel'):
            b.dab((abs(u-keel)<.13)&(v<.73), 5, 133)
            b.dab((u>.7)&(v>.66+.16*u), 2, 125)
        if h>=10 and label=='Warp':
            for y in range(3+seed%5, h-3, 13 if w<6 else 17):
                b.stamp(0,y,('---.....','------..','...-----','......--'),soft)
        if min(w,h)>=3:
            stroke = (split, fork, flake)[seed%3]
            b.stamp(w//3-1, h//4+seed%4, stroke, soft)
            if h>=21:
                b.stamp(w//2-2, 3*h//4, chip, soft)
        if label=='Edge' and side in faces[:2]:
            b.dab((u>.79 if side=='south' else u<.21)&(v<.8), 6, 130)
    elif mat in ('ice','smoke'):
        b.volume(3.8-2.2*abs(u-.3)-.6*v, 1-3*abs(u-.4))
        slash = v+.38*u
        b.dab((slash>.32)&(slash<.47), 4 if w<4 else 5, 132)
        b.dab((slash>.95)&(u>.5), 2, 124)
        if mat=='ice':
            b.dab((u<.6)&(v<.4), 5, 134)
    else:
        fold = .45+.15*np.sin(4*v+seed)
        b.volume(2.85-abs(u-fold)*1.9+.55*(.5-v), 1-4*abs(u-fold)-2*v)
        if min(w,h)>=3:
            b.stamp(seed%max(1,w-4)-1,h//6,(fork,flake,chip)[seed%3],soft)
        if h>=12:
            b.stamp(w//2-2, h*2//3, split if mat=='hide' else flake, soft)
        if h>=6 and label in ('Shale','Flint','Strake','Quillon','Cinder','Reed'):
            b.dab((u<.4)&(v<.52+.12*u), 4, 131)
        if label=='Socket':
            b.dab((u>.15)&(u<.85),1,122)
    return b.finish(mat)


# One global UV space. Its upper left square is also the address space of the flipbook.
N, F = 704, 160
tiles, uvs, rectangles = {}, {}, []
for i, part in enumerate(cubes):
    x,y,z = map(int,np.floor(4*np.subtract(part['to'],part['from'])+.50000001))
    for side,w,h in zip(faces,(x,x,z,z,x,x),(y,y,y,y,z,z)):
        assert min(w,h)>0
        rectangles.append((i,side,w,h))
atlas = {k:np.full((N,N)+np.shape(v), v, np.uint8) for k,v in
         dict(albedo=[17,16,33,255],normal=[128,128,255],height=128,roughness=220,
              metallic=0,emissive=[0,0,0]).items()}
used = np.zeros((N,N), bool)
for dynamic, width in [(True,F),(False,N)]:
    x,y,row = 0 if dynamic else F,0,0
    for i,side,w,h in sorted(rectangles, key=lambda a: -a[3]):
        if (materials[i]=='ember') != dynamic:
            continue
        if x+w+6>width:
            y += row
            x,row = (F if not dynamic and y<F else 0),0
        assert y+h+6<=width
        rect = np.s_[y:y+h+4,x:x+w+4]
        assert not used[rect].any()
        used[rect] = True
        uv = [x+2,y+2,x+w+2,y+h+2]
        key = (i,side)
        tile = paint(i,side,w,h)
        tiles[key], uvs[key] = tile,uv
        cubes[i]['faces'][side] = dict(uv=uv, texture=4 if dynamic else 0, rotation=0)
        for channel,pixels in tile.maps.items():
            atlas[channel][rect] = np.pad(pixels,[(2,2),(2,2)]+[(0,0)]*(pixels.ndim-2),'edge')
        x += w+6
        row = max(row,h+6)

# A travelling white-blue front follows the rising channel. Rock never emits.
atlas['mer'] = np.dstack((atlas['metallic'],atlas['emissive'].max(2),atlas['roughness']))
strip = np.tile(atlas['emissive'][:F,:F],(8,1,1))
for (i,side),(x,y,x1,y1) in uvs.items():
    if materials[i] != 'ember':
        continue
    pigment = atlas['emissive'][y-2:y1+2,x-2:x1+2].astype(float)
    for f in range(8):
        phase = math.tau*(f/8-cubes[i]['origin'][1]/23)
        gain = .78+.22*math.cos(phase)
        a = strip[f*F+y-2:f*F+y1+2,x-2:x1+2]
        a[:] = np.rint(pigment*[gain,gain,.84+.16*math.cos(phase)])
        assert ink.pixel_defects(a[2:-2,2:-2],'emissive') == (0,0)
assert ink.pixel_defects(strip,'emissive') == (0,0)
assert len(set(frame.tobytes() for frame in np.split(strip,8)))==8
for ch,arr in atlas.items():
    ink.save_channel(TEX/(ch+'.png'),ch,arr)
ink.save_channel(TEX/'emissive_anim.png','emissive',strip)
for ch in ('normal','height','mer'):
    frames = np.concatenate([atlas[ch][:F,:F]]*8)
    if ch=='mer':
        frames[:,:,1] = strip.max(2)
    assert ink.pixel_defects(frames,ch)==(0,0)
    ink.save_channel(TEX/(ch+'_anim.png'),ch,frames)
maps = {k:np.asarray(Image.open(TEX/(k+'.png'))) for k in atlas}
metrics = ink.audit_deai_textures(tiles,uvs=uvs,atlas=maps)
for (i,side),(x,y,x1,y1) in uvs.items():
    assert ink.pixel_defects(maps['mer'][y:y1,x:x1],'mer')==(0,0)
    if materials[i]=='ember':
        for frame in np.split(frames,8):
            assert ink.pixel_defects(frame[y:y1,x:x1],'mer')==(0,0)
print('Atlas', metrics['faces'], 'faces,', metrics['texels'], 'texels')

# Clip times in integer 24ths. A small recoil before each level separates the three locks.
IDLE, DRAW, HOLD, DROP = ('dormant_idle','charge_gather_bristle','true_charge_loop','charge_release_settle')
timing = {IDLE: [(0,0),(48,0)],
          DRAW: [(0,0),(6,.035),(18,.34),(22,.31),(28,.36),(41,.70),(46,.66),
                 (51,.69),(62,1.035),(67,.99),(72,1)],
          HOLD: [(0,1),(6,1.018),(12,1),(18,.98),(24,1),(30,1.018),(36,1),(42,.98),(48,1)],
          DROP: [(0,1),(3,1.06),(6,1),(10,.82),(14,7/15),(17,.29),(25,.055),(29,0),(32,.018),(36,0)]}
motion = {IDLE: [(0,0,0),(6,.07,.13),(12,.15,.21),(18,.19,.13),(24,.15,0),
                 (30,.07,-.13),(36,0,-.21),(42,-.025,-.13),(48,0,0)],
          DRAW: [(0,0,0),(18,-.12,-.5),(41,-.21,-.85),(62,-.32,-1.35),(72,0,0)],
          HOLD: [(0,0,0),(12,.08,.19),(24,0,0),(36,-.08,-.19),(48,0,0)],
          DROP: [(0,0,0),(3,.4,2.5),(7,-.12,-2.1),(12,0,-.55),(22,.08,.25),(36,0,0)]}


def key(channel, frame, vector, interp='linear'):
    xyz = dict(zip('xyz',[str(round(t,6)) for t in vector]))
    return dict(channel=channel, time=frame/24, data_points=[xyz], color=-1,
                interpolation=interp, uuid=uid(f'{clip}/{name}/{channel}/{frame}'))


def spark_pose(clip, f, s, k, y):
    # A cut at zero size takes the spark from the sealed chamber to the outlet.
    # Re-seed only while dark. All visible movement is away from the core.
    if clip==IDLE or (clip==DRAW and f<17) or (clip==DROP and f>=16):
        return zero, 0, 'step'
    phase = [2,14,6,18,10,22][k]
    age = phase if clip==DROP else (f+phase)%24
    u = age/23
    size = min(1,age/4,(23-age)/6)
    x = [-1.5,-1,1.35,1,-2.1,-2.5][k]
    travel = u*(6.75+1.25*(k%3))
    if clip==DRAW:
        size *= min(1,(f-17)/18)
    if clip==DROP:
        travel += f*.66
        size = (size+min(f*.22,1-size))*min(1,(15-f)/9)
    pos = [x+math.copysign(travel,x), 8+4*k-y+travel*.85, s*(3.35+travel*.38)]
    return pos, size, 'step' if age==23 or (clip==DROP and f==15) else 'linear'


animations = []
for clip, levels in timing.items():
    last = levels[-1][0]
    tracks = {}
    for name in bones:
        keys = []
        if name==BODY:
            for f,up,tilt in motion[clip]:
                keys.extend([key('position',f,[0,up,0]),key('rotation',f,[0,0,tilt])])
        elif name in slides:
            dx,dy,turn = slides[name]
            for f,a in levels:
                keys.extend([key('position',f,[dx*a,dy*a,0]),key('rotation',f,[0,0,turn*a])])
        else:
            for f in ([0,last] if clip==IDLE else range(last+1)):
                pos,size,interp = spark_pose(clip,f,*sparks[name])
                keys.extend([key('position',f,pos,interp),key('scale',f,[size]*3)])
        tracks[uid(name)] = dict(name=name, type='bone', rotation_global=False, keyframes=keys)
    animations.append(dict(name=clip,uuid=uid(clip),length=last/24,snapping=24,
                           loop='loop' if clip in (IDLE,HOLD) else 'once',animators=tracks))

textures, groups = [], []
for group, size, count in [('Ivory',N,1),('Abyss',F,8)]:
    groups.append(dict(name=group, uuid=uid(group),is_material=True))
    for channel in ('color','normal','height','mer'):
        if count==8:
            file = ('emissive' if channel=='color' else channel)+'_anim.png'
        else:
            file = ('albedo' if channel=='color' else channel)+'.png'
        src = base64.b64encode((TEX/file).read_bytes()).decode()
        textures.append(dict(name=file,uuid=uid(file),id=str(len(textures)),group=uid(group),
                             internal=True, mode='bitmap', path='', visible=True, pbr_channel=channel,
                             width=size,height=size*count,uv_width=size,uv_height=size,
                             render_mode='emissive' if file=='emissive_anim.png' else 'default',
                             fps=10,frame_time=2,frame_order_type='loop',file_format='png',
                             source='data:image/png;base64,'+src))
parts = [dict(uuid=uid(n), children=children[n],isOpen=False) for n in bones if n!=BODY]
project = dict(meta=dict(format_version='5.0',model_format='free',box_uv=False),
               name='Blazing Veiah · 炽光剑维亚',model_identifier='zohshia_gs_v2',
               resolution=dict(width=N,height=N),elements=cubes,groups=list(bones.values()),
               outliner=[dict(uuid=uid(BODY),children=children[BODY]+parts,isOpen=False)],
               textures=textures, texture_groups=groups, animations=animations)
MODEL.write_text(json.dumps(project,ensure_ascii=False,separators=(',',':')),encoding='utf8')
scene = fast.BBScene(MODEL)


# Small file-level checks only. Cross-bone clearance is reviewed in Blockbench.
parts = scene.bb['elements']
orthogonal = sum(p['rotation']==zero for p in parts)
assert all(p['type']=='cube' and np.count_nonzero(p['rotation'])<=1 for p in parts)
_,pts = scene.collect_quads()
extent = np.ptp(pts,axis=0)
ends = {a['name']:round(a['length']*24) for a in animations}
for first,last in [(IDLE,IDLE),(IDLE,DRAW),(DRAW,HOLD),(HOLD,HOLD),(HOLD,DROP),(DROP,IDLE)]:
    assert np.array_equal(scene.collect_quads(first,ends[first]/24)[1],scene.collect_quads(last,0)[1])
metrics.update(revision='2.1',cubes=len(parts),meshes=0,orthogonal=orthogonal,
               orthogonal_pct=round(100*orthogonal/len(parts),3),multi_axis=0,
               edit_extent_BB=extent.round(4).tolist(),aspect=round(extent[1]/extent[0],3),
               bones=len(bones),clips_24fps=ends,join_max_BB=0,pad_px=2,px_per_BB=4,
               flipbook=dict(frames=8,fps=10,frame_size=F,orphan_pixels=0,checkers=0),
               mer_checkers=0,mer_orphans=0,clearance_target_BB=.06,
               collision_review='Reserved for live Blockbench 5.2.4 review. No offline SAT run.')
(ART/'deai_metrics.json').write_text(json.dumps(metrics,indent=2,ensure_ascii=False)+'\n')
print('V2.1',len(parts),'cubes',orthogonal,'orthogonal',extent,flush=True)

# Nearest texels, GGX and shadow maps. All plates and sparks come from the saved skeleton.
def render(w,h,clip=None,f=0,roll=0,yaw=0,pitch=0,center=None,zoom=None,channels=False):
    quads,_ = scene.collect_quads(clip,f/24)
    turn = fast.matrix_zyx(0,0,roll) @ fast.matrix_zyx(pitch,yaw,0)
    transformed = [(verts @ turn.T,uv,tex) for verts,uv,tex in quads]
    if center is None:
        camera = ggx.camera([0,0,1],transformed,w,h,1.115)
    else:
        matrix = np.diag([zoom,-zoom,1.])
        camera = (matrix, np.array([w/2,h/2,0])-np.array(center) @ turn.T @ matrix)
    # Crop at the window, retaining off-camera shadow casters for the lighting passes.
    projected = np.array([q[0] for q in transformed]) @ camera[0] + camera[1]
    keep = ((projected[:,:,:2].max(1)>0)&(projected[:,:,:2].min(1)<[w,h])).all(1)
    mask,hit = ggx.raster([q for q,k in zip(transformed,keep) if k],camera,w,h)
    u,v = hit[:,3:5].astype(int).T
    frame = int(f*10/24)%8
    diffuse, lights = maps['albedo'].copy(),maps['emissive'].copy()
    lights[:F,:F] = strip[frame*F:(frame+1)*F]
    diffuse[:F,:F,:3] = lights[:F,:F]
    shaded = dict(maps,albedo=diffuse,emissive=lights)
    if channels:
        images = {}
        for channel,arr in shaded.items():
            im = np.full((h,w,3),[28,32,49],np.uint8)
            im[mask] = arr[v,u,:3] if arr.ndim==3 else arr[v,u,None]
            images[channel] = Image.fromarray(im)
        return images
    color, emission = ggx.shade(transformed,hit,np.array([0,0,1]),shaded,np.array([0,0,5000]))
    color = color*[.77,.805,.88]+.25*emission
    shoulder = np.maximum(color-.57,0)
    color = np.minimum(.57,color)+.43*shoulder/(shoulder+.43)
    y,x = np.ogrid[:h,:w]
    field = np.exp(-2.6*((x/w-.46)**2+(y/h-.39)**2)).astype(np.float32)
    canvas = np.array([13,16,31],np.float32)+field[:,:,None]*np.array([51,60,73],np.float32)
    canvas[mask] = 255*np.where(color<.0031308,12.92*color,1.055*color**(1/2.4)-.055)
    blue = np.zeros((h,w),np.uint8)
    blue[mask] = np.rint(255*emission[:,2]).astype(np.uint8)
    for radius,gain in [(1.7,.38),(5,.25)]:
        aura = Image.fromarray(blue).filter(ImageFilter.GaussianBlur(radius*camera[0][0,0]/4))
        canvas += np.asarray(aura)[:,:,None]*np.array([.29,.47,1])*gain
    return Image.fromarray(np.rint(canvas.clip(0,255)).astype(np.uint8))


# Page design uses the same cool paper and warm silver type across all three plates.
paper, pearl, silver, blue = '#101421','#f1eee9','#bfc9de','#85d7ff'
fonts = Path('/System/Library/Fonts')


def caption(page,x,y,line,size,fill=pearl,face='Avenir Next.ttc',index=2,anchor='la'):
    font = ImageFont.truetype(str(fonts/face),size,index=index)
    ImageDraw.Draw(page).text((x,y),line,font=font,fill=fill,anchor=anchor)


def sheet(height,title,subtitle):
    page = Image.new('RGB',(3840,height),paper)
    caption(page,64,36,'10     /     Z O H   S H I A                                    G R E A T   S W O R D',29,blue)
    caption(page,60,78,'Blazing Veiah',94,pearl,'Supplemental/Baskerville.ttc',0)
    caption(page,680,112,'炽光剑维亚',48,silver,'Hiragino Sans GB.ttc',0)
    caption(page,3776,52,title,51,pearl,anchor='ra')
    caption(page,3776,128,subtitle,33,silver,index=5,anchor='ra')
    ImageDraw.Draw(page).line((64,213,3776,213),fill='#465571',width=2)
    return page


render(3840,2160,HOLD,4,-73,-12,6).save(ART/'pbr_hero.png')
print('Hero complete')
page = sheet(2390,'Wing and carapace','Folded profile   /   Reverse profile   /   Construction details')
for x,angle,title in [(64,0,'01     Front     +Z'),(860,180,'02     Rear     −Z')]:
    page.paste(render(776,2020,yaw=angle), (x,246))
    caption(page,x,2280,title,39)
details = [('03     Woven shell',None,0,24,-24,3,(.1,21,0),64),
           ('04     Raised flight feathers',HOLD,4,-48,17,-6,(-2.8,34.5,0),36),
           ('05     Two-handed grip',None,0,-56,-16,4,(0,-9.1,0),47),
           ('06     Crest and guard    /    Rear',None,0,9,148,-12,(-1,1.3,0),50)]
for j,(text,clip,f,roll,yaw,pitch,center,zoom) in enumerate(details):
    x,y = 1656+1070*(j%2),246+1064*(j//2)
    page.paste(render(1050,956,clip,f,roll,yaw,pitch,center,zoom),(x,y))
    caption(page,x,y+970,text,39)
page.save(ART/'showcase_sheet.png')
print('Showcase complete')

page = sheet(2070,'Living shell   /   24 fps','The lower ribs travel 7.50 BB toward the tip at full charge.')
sequence = [('Dormant',IDLE,0),('Level 1',DRAW,18),('Level 2',DRAW,41),
            ('Level 3',HOLD,0),('Release',DROP,14),('Settled',DROP,36)]
for j,(text,clip,f) in enumerate(sequence):
    x = 64+j*622
    page.paste(render(602,1596,clip,f,center=(-2,15.8,0),zoom=21.05),(x,246))
    caption(page,x,1872,text,48,blue if j==3 else pearl)
    a = fast.eval_channel(scene.clips[clip]['Covert_Sun']['position'],f/24,zero)[1]
    caption(page,x,1950,f'Frame {f:02}     /     +{a:.2f} BB',30,silver,index=5)
    ruler = ImageDraw.Draw(page)
    ruler.rectangle((x,2015,x+600,2019),fill='#364565')
    ruler.rectangle((x,2015,x+int(80*a),2019),fill=blue)
page.save(ART/'morph_strip.png')
print('Charge sequence complete')

page = sheet(2250,'Surface study   /   4 px per BB','Six maps and packed MER   /   The same charged pose under each pass')
channel_args = (1216,504,HOLD,0,-90,-7,0,(-2,15.85,0),16.25)
passes = render(*channel_args,channels=True)
passes['lit'] = render(*channel_args)
for j,(ch,title) in enumerate([('albedo','Albedo'),('normal','Tangent normal    +Y'),
                             ('height','Height'),('roughness','Roughness'),('metallic','Metallic'),
                             ('emissive','Emission'),('mer','MER    /    Metal, emission, roughness'),
                             ('lit','GGX lighting')]):
    x,y = 64+1248*(j%3),248+632*(j//3)
    page.paste(passes[ch],(x,y))
    caption(page,x,y+516,title,36)
caption(page,2560,1518,'Crystal pulse',41)
caption(page,2560,1586,'Eight frames at 10 fps',33,silver,index=5)
# Unfiltered pixels from the broadest luminous inlay.
key_id = next(i for i,p in enumerate(parts) if p['name'].startswith('Vein_'))
x,y,x1,y1 = uvs[key_id,'south']
for j,frame in enumerate(np.split(strip,8)):
    chip = Image.fromarray(frame[y:y1,x:x1]).resize((95,399),Image.Resampling.NEAREST)
    page.paste(chip,(2560+j*154,1680))
    caption(page,2560+j*154,2094,f'0{j+1}',30,blue)
page.save(ART/'pbr_channels_sheet.png')
print('Channels complete')
