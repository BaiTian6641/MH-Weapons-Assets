"""13 · Onyx Choros / 巨戟龙狩猎笛 — Blockbench Free, 4 texels per unit."""
import base64
import json
import sys
import uuid
from math import cos, sin, radians, tau
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / '_inputs'))
import deai_mc_tex as tex
import preview_pbr as pbr
import preview_bbmodel_fast as fast

model = root / 'Model/Gogmazios_HH_V2.bbmodel'
preview, textures = root / 'Preview', root / 'Textures'
for folder in (model.parent, preview, textures):
    folder.mkdir(exist_ok=True)
zero = [0, 0, 0]
axis = [0, 0, -4.125]
tree, groups, nodes, cubes, pigments = [], [], {}, [], []
blue, iron, black, brass, fire = 'tar_indigo', 'forged_metal', 'black_horn', 'brass', 'ember'


def uid(name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'tass/onyx-choros/' + name))


def bone(name, point, parent=None, rotation=zero, fx=False):
    group = dict(name=name, uuid=uid(name), origin=point, rotation=rotation, export=True,
                 visibility=True, isOpen=False, autouv=0)
    if fx:
        group['scale'] = zero  # Rest intent. In Edit, the actual solids fit inside the furnace.
    groups.append(group)
    nodes[name] = []
    (tree if parent is None else nodes[parent]).append(dict(uuid=uid(name), children=nodes[name]))
    return name


body = bone('Choros', [0, 6, 0])
doors = {s: bone('Valve_' + tag, [s*6.75, 21, 2.25], body) for s, tag in [(-1,'L'), (1,'R')]}
# Reverse the bearing axis. The two half-turns cancel at rest and leave +Z facing the player.
carrier = bone('Bearing', axis, body, [0,0,180])
hinge = bone('Rear_fold', axis, carrier)
grip = bone('Talon', axis, hinge, [0,0,-180])


def box(name, mat, x, y, z, w, h, d, rz=0, rx=0, ry=0, on=body):
    p, r = np.array([x,y,z]), np.array([w,h,d])/2
    key = uid(f'{name}/{len(cubes)}')
    nodes[on].append(key)
    cubes.append(dict(name=name, type='cube', uuid=key, origin=p.round(5).tolist(),
                      to=(p+r).round(5).tolist(), rotation=[rx,ry,rz], faces={}, box_uv=False,
                      autouv=0, **{'from':(p-r).round(5).tolist()}))
    pigments.append(mat)


# Drum staves. Keep cardinal facets on the grid, including their local nail faces.
def stave(a, name, mat, radius, y, w, h, d, shift=0, on=body):
    t = radians(a)
    x,z = sin(t)*radius+cos(t)*shift, cos(t)*radius-sin(t)*shift
    if a % 180 == 90:
        w,d = d,w
    box(name, mat, x,y,z, w,h,d, ry=0 if a%90==0 else (a+90)%180-90, on=on)


box('Firebox', fire, 0,21.27,0, 7,21.68,7)
box('Front flue', fire, 0,21.25,0, 4.7,21.82,9.65)
box('Cross flue', fire, 0,21.25,0, 9.65,21.74,4.7)
for y in (12.3,18.4,24.5,30.6):
    box('Fire grate',black,0,y,4.92, 4.32,.64,.44)
box('Soundboard', black, 0,9.99,0, 8.7,1.1,8.7)
box('Skirt', blue, 0,9.38,0, 7.75,.87,7.75)
for x in (-2.25,0,2.25):
    box('Crown grille', iron, x,32.34,0, 1.22,.65,9.65)
for a in range(-135, 181, 45):
    side = 1 if a>0 else -1
    panel = doors[side] if abs(a)==45 else body
    stave(a,'Bell lip',blue,5.17,32.54,5.36,.94 if a%90 else 1,2.36)
    stave(a,'Throat rim',iron,5.1,10.13,5.28,.98 if a%90 else 1.04,2.25)
    if a%90:
        lo,hi = (10.84,31.86) if panel!=body else (10.4,32.25)
        for s in (-1,1):
            stave(a,'Vent jamb',blue,5.82,(lo+hi)/2,1.5,hi-lo,1,s*1.37,panel)
        for b,t in [(lo,14.65),(16.05,20.75),(22.15,26.85),(28.25,hi)]:
            stave(a,'Vent lintel',blue,5.75,(b+t)/2,1.48,t-b,.92,0,panel)
    else:
        for s in (-1,1):
            front = a==0
            stave(a,'Reed',blue,5.8,21.35,1.87,21.02 if front else 21.93,1.08,
                  s*1.195,doors[s] if front else body)
    for j,y in enumerate((12.3,18.4,24.5,30.6)):
        r = 6.17 + j*.045
        for s in ([-1,1] if a==0 else [0]):
            span = 2.63 if s else 4.85 if a%90 else 5.54 if a==180 else 4.32
            stave(a,'Hoop %d'%(j+1),iron,r,y,span,1.84 if a%90 else 1.92,
                  .94,s*1.45,doors[s] if s else panel)
        for s in ([0] if a%90 else [-1,1]):
            stave(a,'Boss',brass,r+.69,y,1.9,1.9,.64,s*1.16,doors[s] if a==0 else panel)

# Black crown, upturned jaws and a seal with a recessed harpoon rune.
box('Nape',blue,0,6.25,0, 5.95,6.62,5.6)
box('Occiput',black,0,6.53,-2.87, 4.85,5.25,1.44)
box('Keel',blue,0,6.55,-3.65, 2.75,4,.84)
box('Gullet',black,0,6.66,3.33, 4.95,4.9,2.45)
box('Upper jaw',blue,0,8.87,3.52, 3.42,1.46,3.46)
box('Underbite',blue,0,4.59,3.84, 3.35,1.32,3.24)
box('Wax bed',black,0,6.68,4.76, 3.4,3.4,1.06,45)
box('Signet',brass,0,6.68,5.26, 4,4,.79)
for s in (-1,1):
    box('Temple',blue,2.51*s,6.94,3.24, 1.46,4.23,2.64,-s*13)
    box('Crown horn',black,2.78*s,8.5,3.23, 1,2.82,1.42,-s*26)
    box('Kiln eye',fire,1.89*s,8.58,4.81, 1.54,.42,.7,s*25)
    box('Brow',blue,1.94*s,9.02,4.55, 2.23,.66,1.43,s*25)
    box('Fang',iron,1.84*s,7.98,5.34, .53,1.43,.77,-s*16)
    box('Mandible',blue,1.88*s,5.03,4.53, 1.87,1.12,1.68,s*36)
    # Two open, face-on links joined by one edge-on link.
    box('Shackle',iron,s*3.48,5.94,4.12, 1.61,.85,1.22)
    box('Staple',iron,s*4.32,10.04,3.99, 1.2,.91,1.52)
    for x,y in [(3.84*s,6.94),(4.32*s,9.03)]:
        for k in (-1,1):
            box('Chain rail',iron,x+.62*k,y,4.55, .47,1.8,.56)
            box('Chain bow',iron,x,y+.81*k,4.55, 1.48,.44,.62)
    for k in (-1,1):
        box('Return rail',iron,s*4.08,7.99,4.55+k*.59, .45,1.59,.42)
        box('Return bow',iron,s*4.08,7.99+k*.76,4.55, .48,.42,1.36)

# Two concentric open rims. Radial distances run from the throat to the anvil faces.
def wheel(a, name, mat, r, w, h, depth, z=2.72, bevel=0):
    t = radians(a)
    x,y = sin(t)*r, 7.25-cos(t)*r
    if name=='Felloe' and abs(a)==90:
        y,w = y-.75,w-1.5
    if name in ('Felloe','Inner rim') and a%90:
        z += .09
    roll = (a+bevel+90)%180-90
    if roll==-90:
        w,h,roll = h,w,0
    box(name,mat,x,y,z,w,h,depth,roll)


for a in (-90,-45,0,45,90):
    wheel(a,'Felloe','patina',6.42,5.64,1,1.52)
    wheel(a,'Inner rim',black,4.05,3.68,.92,1.91)
    wheel(a,'Barb',iron,4.2,1.53,1.53,1.24,3.64,45)
    wheel(a,'Bell root',black,7.41,1.1,1.61,1.15)
    wheel(a,'Bell flare',iron,8.21,1.64,.72,1.68)
    wheel(a,'Anvil','patina',8.76,2.42,.59,2.12)
for i in range(-4,5):
    wheel(i*22.5,'Spoke',iron,5.18,.68,2.42,1.04)

# The 2.90-wide journal runs in a 3.25-wide fork. Its spine is 4.125 behind the staff.
box('Neck',black,0,3.16,0, 4.33,2.92,4.04)
box('Bridge',iron,0,2.24,-.97, 5.72,1.51,4.58)
for s in (-1,1):
    box('Cheek',iron,s*2.25,.63,-3.25, 1.25,3.19,3.88)
    box('Boss',brass,s*2.98,0,-4.125, .57,2,2)
box('Journal',black,*axis, 2.9,1.95,1.95,on=grip)
box('Bent tang',iron,0,-1.56,-2.07, 2.58,5.79,1.86,rx=-53,on=grip)
box('Shoulder',blue,0,-3.88,0, 2.88,3.05,2.8,on=grip)
box('Shaft',black,0,-12.03,0, 1.86,16.81,1.93,on=grip)
for y in (-8.12,-16.33):
    box('Wrapped grip',blue,0,y,0, 2.21,6.85,2.26,on=grip)
for y in (-4.81,-12.24,-19.67):
    box('Ferrule',iron,0,y,0, 2.95,1.24,2.92,on=grip)
    box('Fillet',brass,0,y-.43,0, 3.03,.29,3.02,on=grip)
    box('Stud',brass,0,y+.12,1.55, .79,.79,.38,on=grip)
box('Spur',blue,0,-21.25,0, 2.79,2.96,2.73,on=grip)
for x,y,w,h,d,angle in [(-.42,-23.25,2.24,3.49,2.42,-18),(-1.77,-25.35,1.64,3.09,1.87,-49),
                          (-3.63,-26.18,1.07,2.54,1.29,-82),(-5.19,-25.81,.61,1.81,.85,-120)]:
    box('Hook',black,x,y,0,w,h,d,angle,on=grip)

# All effect geometry is miniature in Edit. Only the recital lifts it out of the firebox.
waves, notes, sparks = [], [], []
for i in range(2):
    z = -2.4+i*.64
    g = bone('Echo_%d'%i,[0,21,z],body,fx=True)
    waves.append(g)
    for a in range(-180,180,45):
        t = radians(a)
        w,h = (.095,1.91) if a%180==90 else (1.91,.095)
        box('Wave',fire,2.25*sin(t),21-2.25*cos(t),z,w,h,.32 if a%90 else .28,a if a%90 else 0,on=g)
    z = i*1.5
    g = bone(['Quaver','Duet'][i],[0,21,z],body,fx=True)
    notes.append(g)
    for x in ([-.6,.87] if i else [.13]):
        box('Note head',fire,x-.32,19.95,z,1.02,.74,.58,on=g)
        box('Stem',fire,x,21,z,.34,2.49,.45,on=g)
    if i:
        box('Beam',fire,.13,22.15,z,1.8,.51,.52,on=g)
    else:
        box('Flag',fire,.58,22.01,z,1.17,.46,.52,-26,on=g)
        box('Flag end',fire,1,21.56,z,.35,.72,.45,on=g)
for i in range(7):
    y = 17+i*1.24
    g = bone('Cinder_%02d'%i,[0,y,2.65],body,fx=True)
    sparks.append(g)
    box('Spark',fire,0,y,2.65,.47,.5+i%3*.2,.44,on=g)

idle, tune, song, stow = 'idle_folded','unfold_and_tune','recital_echo_loop','fold_and_stow'
clips = []


def keys(group, channel, pairs, cuts=()):
    track = tracks.setdefault(uid(group),dict(name=group,type='bone',keyframes=[]))
    for f,value in pairs:
        data = dict(zip('xyz', (str(round(v,6)) for v in value)))
        track['keyframes'].append(dict(uuid=uid(f'{clip}/{group}/{channel}/{f}'),channel=channel,
            time=f/24,interpolation='step' if f in cuts else 'linear',uniform=False,data_points=[data]))


def bloom(g, start, end, start_pos, end_pos, size):
    # Travel while invisible. Return through the core only after the note has died away.
    keys(g,'position',[(0,zero),(start,start_pos),(end,end_pos),(96,zero)])
    keys(g,'scale',[(0,zero),(start,zero),(start+5,[size]*3),(end-6,[size]*3),(end,zero),(96,zero)])


for clip,last in [(idle,48),(tune,48),(song,96),(stow,48)]:
    tracks = {}
    clips.append(dict(name=clip,uuid=uid(clip),length=last/24,snapping=24,
                      loop='loop' if clip in (idle,song) else 'once',animators=tracks))
    lift = {idle:.18,tune:-.36,song:.31,stow:.28}[clip]
    keys(body,'position',[(f,[0,lift*sin(tau*f/48),0]) for f in range(0,last+1,4)])
    release = [(0,-175),(4,-175),(7,-171),(12,-150),(17,-110),(22,-64),(27,-24),
               (31,-6),(34,-1),(37,0),(48,0)]
    fold = {idle:[(0,-175),(48,-175)],tune:release,song:[(0,0),(96,0)],
            stow:[(48-f,v) for f,v in reversed(release)]}[clip]
    keys(hinge,'rotation',[(f,[v,0,0]) for f,v in fold])
    for s,g in doors.items():
        sweep = {tune:[(0,0),(34,0),(38,5),(40,6),(44,1),(48,0)],
                 song:[(0,0),(6,1),(14,16),(20,25),(28,22),(34,24),(42,34),(48,33),
                       (57,23),(64,27),(70,24),(82,7),(90,1),(96,0)]}.get(clip,[(0,0),(last,0)])
        keys(g,'rotation',[(f,[0,s*v,0]) for f,v in sweep])
    if clip!=song:
        for g in waves+notes+sparks:
            for channel in ('scale','position'):
                keys(g,channel,[(0,zero),(last,zero)])
        continue
    for i,g in enumerate(waves):
        f = 7+25*i
        p = [0,5,-6.1-i*1.85]
        keys(g,'position',[(0,zero),(f,p),(f+53,p),(96,zero)])
        keys(g,'scale',[(0,zero),(f,zero),(f+1,[2,2,1]),(f+52,[8.65,8.65,1.8]),
                        (f+53,zero),(96,zero)],cuts=(f+52,))
    bloom(notes[0],13,67,[-10.5,-5,5],[-13,9,6],1.89)
    bloom(notes[1],28,83,[11,2,4],[14.2,15,5],1.73)
    for i,g in enumerate(sparks):
        s = (-1)**i
        f = 6+i*5
        bloom(g,f,f+41,[s*(8+i%3),-10,1],[s*(14+i%4),6+i%3,2],1+.18*(i%4))

# Cool shadows, indigo ridges and rust caught in the turn of the iron.
tex.RECIPES.update({
    blue: tex.Recipe('101931 1a2444 222f55 2b3c6b 354b80 466298 6280ad',(148,198),(42,83),44),
    black: tex.Recipe('0d0e1b 151628 1c1f33 262a40 313852 464e69 626989',(144,198),(23,58),43),
    iron: tex.Recipe('181828 232535 2e333e 444a58 505866 79838d acb4bb 825a42',
                     (91,145),(167,222),45,(3,)),
    'patina': tex.Recipe('151728 24232c 40363a 5e4b43 826145 ad8152 d0a672',(113,169),(153,212),65),
    brass: tex.Recipe('1c1d27 432f26 66442f 966838 b88749 d2a661 e6c082',(140,189),(151,197),45),
    'seal': tex.Recipe('201923 503121 926132 ce964d e7b95f ffd98e fff4bb',(106,159),(175,218),80),
    fire: tex.Recipe('501e24 8c301c c75418 eb711b ff9b26 ffb945 ffe082',(95,125),(0,0),100)
})
boss = ('00355500','03554430','35333332','54322332','43322332','33333332','04333320','00222200')
rune = ('....XX....','...XXXX...','..XX..XX..','.XX.XX.XX.','....XX....',
        'XX..XX..XX','XX..XX..XX','.XXXXXXXX.','....XX....','....XX....')
relief = np.array([124,125,126,128,129,131,132,127],np.uint8)


def paint(name,mat,side,w,h,i):
    b = tex.Brush(w,h,side,i)
    u,v,x,y = b.u,b.v,b.x,b.y
    lit = side in ('south','west','up')
    t = b.tone
    if mat==fire:
        # Stacked tongues of sulfur flare up between the dark baffles.
        if name in ('Firebox','Front flue','Cross flue'):
            distance = np.minimum.reduce([x,y,w-x-1,h-y-1])
            phase = (y+3*np.cos(x*.33))*.26
            flow = np.cos(x*.83+1.6*np.sin(phase*.64))+.57*np.cos(x*.46+phase)
            t[:] = np.clip(np.rint(3.68+1.44*flow-.8*np.sin(phase)),1,6)
            t[distance<2] = 1
            t[distance==0] = 0
        elif name=='Wave':
            t[:] = 5 if lit else 3
        else:
            t[:] = 6 if lit else 4
            t[u+v>1.23] = 5 if lit else 3
    elif name=='Signet' and side=='south':
        mat = 'seal'
        rr = (x-7.5)**2+(y-7.5)**2
        t[:] = np.where(rr<64,3,0)
        t[(rr<62)&(x+y<10)] = 5
        t[(rr<46)&(rr>32)] = 2
        t[rr<=32] = 3
        t[(rr<=32)&(x+y<14)] = 4
        b.stamp(3,3,rune,{'X':(1,124)})
    elif name=='Boss' and w==h==8:
        t[:] = np.array([list(row) for row in boss],np.uint8)
        if i%3==1:
            t[3:5,3:5] = 3
    elif name=='Boss':
        t[:] = 2
        t[v>.68] = 1
        t[(v<.33)&(u<.7)] = 3
    elif mat=='patina':
        along,across = (u,v) if w>h else (v,u)
        t[:] = 3
        t[across>.7] = 2
        t[(across<.28)&(along<.72)] = 5
        t[(across<.5)&(along>.72)] = 4
    elif name.startswith(('Chain','Return')):
        t[:] = 3
        t[(u+v)>.95] = 2
        t[(v<.28) | ((u<.32)&(v<.64))] = 5
    elif name=='Barb':
        t[:] = 3
        t[u+v>1] = 2
        t[(u<v)&(v<.7)] = 5
    elif mat in (blue,black):
        # Long paired growth bands bend round each plate. Scales catch only a few tips.
        a,c = (u,v) if h>=w else (v,u)
        grain = a+.103*np.cos(7*c+i)+.044*np.sin(16*c+.36*i)
        middle = 3 if lit or h>=12 else 2
        t[:] = middle
        t[(grain>.62)|(grain<.12)] = middle-1
        t[(grain>.2)&(grain<.47)] = middle+1
        if min(w,h)>=5 and h>=12:
            t[(grain>.28)&(grain<.42)&(c<.64)] = 5 if lit else 4
            t[(grain>.86)&(c>.31)] = 1
            for j in range(2,h-3,11):
                b.stamp(b.rng.randrange(w-3),j,('..++','.++.', '....','--..','.---'),tex.SOFT)
        if name=='Wrapped grip' and h>w:
            wrap = (y+x//2)%7
            t[wrap==0] = 1
            t[(wrap==1)&(u<.66)] = 4
        if name in ('Reed','Vent jamb') and h>w:
            t[((y+3)%24<3)&(u>.36)] = 2
            t[(x==1)&(np.sin(.26*y+i)>.58)] = 5
    else:
        # Broken bevels and short hammer strokes. Deliberately leave the broad planes quiet.
        t[:] = 3
        t[(v+.12*np.sin(5*u+i)>.68)|(u>.9)] = 2
        t[(u+.5*v<.55)&(v<.49)] = 4
        if min(w,h)>=5:
            t[(v>.74)&(u>.72)] = 1
            t[(y==0)&(u<.6)] = 5 if lit else 4
            if mat==iron:
                t[(y==h-1)&(u>.24)&(u<.65)] = 7
                if lit and w>=7:
                    t[(x+.8*y<.44*w)&(x+.8*y>.44*w-1.6)&(v<.6)] = 5
                    t[(y==0)&(u<.31)] = 6
            if min(w,h)>=8:
                b.stamp(w//2,h//2,('..--','.---','++..'),tex.SOFT)
    b.height[:] = relief[t]
    return b.finish(mat)


# Pack unmirrored faces onto the same coordinates in every map and in the flipbook.
N,F = 1024,384
maps = {k:np.zeros((N,N)+{'albedo':(4,),'normal':(3,),'emissive':(3,)}.get(k,()),np.uint8)
        for k in tex.CHANNELS}
maps['albedo'][:] = [19,21,33,255]
maps['roughness'][:] = 210
maps['normal'][:] = [128,128,255]
maps['height'][:] = 128
strip = np.zeros((8,F,F,4),np.uint8)
strip[...,3] = 32
islands, tiles, uvs = [], {}, {}
for i,(e,mat) in enumerate(zip(cubes,pigments)):
    dx,dy,dz = np.maximum(1,np.floor(4*np.subtract(e['to'],e['from'])+.5)).astype(int).tolist()
    for face,(w,h) in zip(fast.FACES,[(dz,dy),(dz,dy),(dx,dz),(dx,dz),(dx,dy),(dx,dy)]):
        islands.append((mat!=fire,-h,-w,i,face))
x = y = 3
row = 0
for opaque,nh,nw,i,face in sorted(islands):
    w,h,e = -nw,-nh,cubes[i]
    if x+w+3>(N if opaque else F):
        x,y,row = 3,y+row+6,0
    tile = tiles[i,face] = paint(e['name'],pigments[i],face,w,h,i)
    rect = uvs[i,face] = [x,y,x+w,y+h]
    e['faces'][face] = dict(uv=rect,texture=int(not opaque))
    region = np.s_[y-2:y+h+2,x-2:x+w+2]
    for k,pixels in tile.maps.items():
        maps[k][region] = np.pad(pixels,[(2,2),(2,2)]+[(0,0)]*(pixels.ndim-2),'edge')
    if not opaque:
        heat = tile.maps['emissive'].astype(float)
        phase = np.arange(h)[:,None]*.24+i*.83
        for f in range(8):
            pulse = np.sin(phase+tau*f/8)-np.sin(phase)
            glow = np.clip(heat+pulse[...,None]*[7,24,16],0,255)
            strip[f][region][:,:,:3] = np.pad(glow,((2,2),(2,2),(0,0)),'edge')
    row,x = max(row,h),x+w+6

metrics = tex.audit_deai_textures(tiles,uvs=uvs,atlas=maps)
orthogonal = sum(e['rotation']==zero for e in cubes)
metrics.update(cubes=len(cubes),orthogonal=orthogonal,orthogonal_pct=round(100*orthogonal/len(cubes),2),
               groups=len(groups),pixels_per_BB=4,padding_px=2,animated_frames=8,texture_fps=10)
(preview/'deai_metrics.json').write_text(json.dumps(metrics,indent=2))
maps['mer'] = np.dstack([maps['metallic'],maps['emissive'].max(2),maps['roughness']])
for k,pixels in maps.items():
    tex.save_channel(textures/(k+'.png'),k,pixels)
tex.save_channel(textures/'emissive_anim.png','emissive',strip.reshape(F*8,F,4))

native = []
for i,name in enumerate(('albedo','emissive_anim','normal','height','mer')):
    width = F if i==1 else N
    data = base64.b64encode((textures/(name+'.png')).read_bytes()).decode()
    t = dict(name=name+'.png',id=str(i),uuid=uid(name),width=width,height=8*F if i==1 else N,
             uv_width=width,uv_height=width,visible=True,internal=True,path='',file_format='png',
             render_mode='default',source='data:image/png;base64,'+data)
    if i==1:
        t.update(render_mode='emissive',fps=10,frame_time=2,frame_order_type='loop')
    else:
        t.update(group=uid('forge'),pbr_channel=name if i else 'color')
    native.append(t)
project = dict(meta=dict(format_version='5.0',model_format='free',box_uv=False),
    name='13 · Onyx Choros / 巨戟龙狩猎笛',model_identifier='gogmazios_hh_v2',
    resolution=dict(width=N,height=N),elements=cubes,groups=groups,outliner=tree,
    animations=clips,textures=native,texture_groups=[dict(uuid=uid('forge'),name='Onyx',is_material=True)])
model.write_text(json.dumps(project,ensure_ascii=False,separators=(',',':')))
print('Onyx Choros',len(cubes),'cubes,',metrics['orthogonal_pct'],'% orthogonal')

# Gallery lighting. The orthographic cameras below all see the saved model.
scene = fast.BBScene(model)
ink,ivory,gold,mist = '#0d1220','#f7edda','#edb46e','#a3b4c9'
fonts = ['DIN Alternate Bold.ttf','Baskerville.ttc','Songti.ttc']


def label(im,x,y,text,size,color=ivory,font=0,anchor='lt'):
    face = ImageFont.truetype('/System/Library/Fonts/Supplemental/'+fonts[font],size)
    ImageDraw.Draw(im).text((x,y),text,fill=color,font=face,anchor=anchor)


def plate(w,h,title,legend):
    sheet = Image.new('RGB',(w,h),ink)
    label(sheet,42,40,'13',50,gold)
    label(sheet,118,37,'ONYX CHOROS',53,ivory,1)
    label(sheet,567,46,'巨戟龙狩猎笛',31,gold,2)
    label(sheet,w-42,42,title,35,ivory,0,'rt')
    d = ImageDraw.Draw(sheet)
    d.line((42,107,w-42,107),'#67503e',2)
    d.line((42,107,99,107),gold,3)
    label(sheet,42,h-43,legend,23,mist)
    label(sheet,w-42,h-43,'GOGMAZIOS   /   HUNTING HORN',23,gold,0,'rt')
    return sheet


def photo(w,h,angles,clip=tune,f=48,crop=None,channels=False):
    quads,_ = scene.collect_quads(clip,f/24)
    turn = fast.matrix_zyx(*angles)
    qs = [(verts@turn.T,uv,k) for verts,uv,k in quads]
    camera = pbr.camera([0,0,1],qs,w,h,1.10)
    visible = qs
    if crop:
        center,span = crop
        m = np.diag([w/span,-w/span,1])
        offset = np.array([w/2,h/2,0])-m@turn@center
        camera = (m,offset)
        visible = [q for q in qs if ((q[0]@m+offset)[:,:2].max(0)>0).all()
                   and ((q[0]@m+offset)[:,:2].min(0)<[w,h]).all()]
    mask,hits = pbr.raster(visible,camera,w,h)
    if channels:
        x,y = hits[:,3:5].astype(int).T
        return mask,y,x
    current = dict(maps)
    flame = strip[int(f*10/24)%8,:,:,:3]
    for name in ('albedo','emissive'):
        current[name] = maps[name].copy()
        current[name][:F,:F,:3][flame.any(2)] = flame[flame.any(2)]
    rgb,em = pbr.shade(qs,hits,camera[0][:,2],current,turn@[0,20,1])
    rgb *= [1.04,1.09,1.18]
    rgb[em.any(1)] = em[em.any(1)]*1.13
    excess = (rgb-.68).clip(0)
    rgb = np.minimum(rgb,.68)+.32*excess/(excess+.32)
    v,u = np.mgrid[0:1:240j,0:1:360j]
    haze = np.exp(-3.7*((u-.45)**2+(v-.48)**2))
    smoke = np.exp(-10*((u-.13)**2+(v-.14)**2))
    field = [16,21,35]+haze[...,None]*[66,78,92]+smoke[...,None]*[29,16,6]
    back = np.array(Image.fromarray(field.astype('B')).resize((w,h)))
    back[mask] = (255*np.where(rgb<.00313,12.92*rgb,1.055*rgb**(1/2.4)-.055)).clip(0,255)
    glow = np.zeros_like(back)
    glow[mask] = (em*[92,71,38]).astype('B')
    result = Image.fromarray(back)
    for radius in (.005,.022):
        blur = Image.fromarray(glow).filter(ImageFilter.GaussianBlur(h*radius))
        result = ImageChops.add(result,blur)
    return result


hero = photo(1800,1400,(13,-24,49))
label(hero,1720,83,'13     /     G O G M A Z I O S',28,gold,0,'rt')
label(hero,1720,152,'Onyx Choros',108,ivory,1,'rt')
label(hero,1720,282,'巨戟龙狩猎笛',40,ivory,2,'rt')
ImageDraw.Draw(hero).line((1460,351,1720,351),gold,2)
label(hero,78,1299,'H U N T I N G     H O R N',25,gold)
hero.save(preview/'pbr_hero.png')

sheet = plate(2520,1810,'FORM   /   CONSTRUCTION','01 — 03     Orthographic views at the same scale')
x = 42
for w,name,a,clip,f in [(350,'01    FRONT    +Z',(0,0,0),tune,48),(350,'02    REAR    −Z',(0,180,0),tune,48),
                         (350,'03    EDGE    +X',(0,-90,0),tune,48),(553,'04    BACK    −175°',(7,-133,0),idle,0),
                         (785,'05    RECITAL    /    OPEN VALVES',(2,0,0),song,46)]:
    sheet.paste(photo(w,895,a,clip,f),(x,130))
    label(sheet,x,1044,name,27,gold)
    x += w+12
for i,(name,angle,center,span) in enumerate([
        ('06    SLATS   /   HAMMERED BRASS',(9,-26,0),[0,21,0],16.4),
        ('07    CHAIN   /   RUNE SEAL',(5,-9,0),[0,6.95,4],12.1),
        ('08    FIVE BELLS   /   SPOKED GUARD',(1,12,0),[0,4,2.6],20.3)]):
    x = 42+i*816
    sheet.paste(photo(804,586,angle,crop=(center,span)),(x,1101))
    label(sheet,x,1705,name,26,gold)
sheet.save(preview/'showcase_sheet.png')

strip_sheet = plate(2944,1156,'MOTION   /   24 FPS','Frame numbers are local to each clip. The unfolded pose is the end of the draw.')
for i,(name,clip,f,a) in enumerate([
        ('FOLDED',idle,0,(8,-126,0)),('UNFOLDING',tune,24,(5,-38,0)),
        ('UNFOLDED IDLE',tune,48,(6,-19,0)),('MOLTEN ECHO',song,46,(2,0,0)),
        ('REFOLDING',stow,31,(5,58,0))]):
    x = 42+574*i
    strip_sheet.paste(photo(564,873,a,clip,f),(x,130))
    label(strip_sheet,x,1021,'0%d    %s'%(i+1,name),33,gold)
    label(strip_sheet,x,1065,f'{clip}      /      F{f:02}',24,mist)
strip_sheet.save(preview/'morph_strip.png')

proof = plate(2160,1390,'SURFACE   /   PBR','4 px per BB    /    +Y normals    /    MER packs metalness, emission and roughness in RGB.')
mask,y,x = photo(510,542,(6,-20,0),song,42,([0,12,2],18.4),True)
for i,k in enumerate(('albedo','normal','height','mer','roughness','metallic','emissive')):
    swatch = np.full((542,510,3),[33,39,52],np.uint8)
    pixels = maps[k][y,x]
    swatch[mask] = pixels[:,None] if pixels.ndim==1 else pixels[:,:3]
    left,top = 42+i%4*522,130+i//4*608
    proof.paste(Image.fromarray(swatch),(left,top))
    label(proof,left,top+556,k.upper(),27,gold)
u,v,_,_ = uvs[1,'south']
for f in range(8):
    patch = Image.fromarray(strip[f,v+23:v+60,u:u+19,:3]).resize((120,248),Image.Resampling.NEAREST)
    proof.paste(patch,(1610+f%4*129,748+f//4*268))
label(proof,1608,1294,'FIREBOX    /    8 FRAMES    /    10 FPS',27,gold)
proof.save(preview/'pbr_channels_sheet.png')
