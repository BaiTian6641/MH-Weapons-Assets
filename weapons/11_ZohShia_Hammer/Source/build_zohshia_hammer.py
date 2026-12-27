#!/usr/bin/env python3
"""Blazing Mikal • V3.5 sculpture, PBR atlas, animation and studio proofs."""
import base64, io, json, math, sys, uuid
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '_inputs'))
import deai_mc_tex as ink
import preview_bbmodel_fast as bb
import preview_pbr as pbr

W1 = ROOT / 'Model/ZohShia_Hammer_W1.bbmodel'
MODEL = ROOT / 'Model/ZohShia_Hammer.bbmodel'
ALIAS = MODEL.with_name('ZohShia_Hammer_V2.bbmodel')
TEX, ART = ROOT / 'Textures', ROOT / 'Preview'
IDLE, PULL, HOLD, SLAM = 'dormant_idle','charge_retract_shell','charged_core_loop','charge_slam_settle'
N,F,PAD = 1024,512,2
ZERO = (0,0,0)
H = 41
source = bb.BBScene(W1)
model = json.loads(W1.read_text())
cubes = model['elements']
groups = {g['name']:g for g in model['groups']}
names = {g['uuid']:g['name'] for g in groups.values()}
branches, owners = {}, {}
def index(nodes):
    for node in nodes:
        name = names[node['uuid']]
        branches[name] = node['children']
        for child in node['children']:
            if isinstance(child,str):
                owners[child] = name
            else:
                index([child])
index(model['outliner'])

def uid(tag):
    # Keep the original animation and texture identities across upgrades.
    return str(uuid.uuid5(uuid.NAMESPACE_URL,'Tass/Uria/V2/'+tag))

def shape(c,center,size,angles):
    center = np.array(center)
    half = np.array(size)/2
    c.update(origin=center.round(6).tolist(),rotation=angles)
    c['from'],c['to'] = (center-half).round(6).tolist(),(center+half).round(6).tolist()

def sculpt():
    # The inner basket seats inside the travelling one. A small change of
    # width at each return gives the two sidewalls separate planes.
    for c in cubes:
        part = c['name'].rsplit('_',1)[0]
        size = np.subtract(c['to'],c['from'])
        x,y,z = c['origin']
        if part in ('Warp','Weft'):
            if owners[c['uuid']]=='Poll':
                size[1] -= .14
                if part=='Warp':
                    size[0] -= .11
            if part=='Weft':
                axis = 0 if x==12.7 else (1 if y in (50,50.32) else 2)
                direction = bb.matrix_zyx(*c['rotation'])[axis,0]
                size[1] += math.copysign(.041,direction)
        elif part=='Brow' and z>0:
            size[1] += .064
        elif part=='Rake' and z>0:
            size[0] -= .09
        elif part=='Anvil':
            size[1] -= .086
        else:
            continue
        shape(c,c['origin'],size,c['rotation'])

    # Four porcelain flights per flank. Each follows a slightly different
    # falling arc. The lower bank narrows into an offset cutting edge.
    paths = [(-5.15,-7.6,5.1,-18.8,3.15),(-1.8,-6.8,11.62,-21.65,4.16),
             (2.3,-5.9,13.32,-16.82,3.78),(6.08,-4.8,13.23,-12.9,2.58)]
    for s,name in [(-1,'Pinions_L'),(1,'Pinions_R')]:
        rows = [c for c in cubes if owners[c['uuid']]==name]
        for j,(x,y,tx,ty,bend) in enumerate(paths):
            def rail(f,bank=0,depth=0):
                return np.array([x+(tx-x)*f+bank,H+y+(ty-y)*f-bend*f*(1-f)+bank,
                                 s*(8.65-.08*j-.63*f*f+depth)])
            def cut(c,a,b,w,d,twist):
                dx,dy,dz = b-a
                rot = (s*twist, math.degrees(math.atan2(-dz,math.hypot(dx,dy))),
                       math.degrees(math.atan2(dy,dx)))
                shape(c,(a+b)/2,(math.dist(a,b)+.26,w,d),rot)
            root,mid,barb,blade,spine,lip = rows[6*j:6*j+6]
            tip = dict(type='cube',name=f'Nib_{len(cubes):03}',uuid=uid(f'{name}/nib/{j}'),
                       box_uv=False,autouv=0,visibility=True,shade=True,export=True,faces={})
            cubes.append(tip)
            branches[name].append(tip['uuid'])
            owners[tip['uuid']] = name
            cut(root,rail(0),rail(.36),3.44,1.29,10)
            cut(mid,rail(.27,-.14),rail(.585,-.21),2.47,1.06,14)
            cut(barb,rail(.52,-.31),rail(.778,-.4),1.48,.79,16)
            cut(blade,rail(.706,-.5),rail(.932,-.56),.72,.49,17)
            cut(tip,rail(.874,-.6),rail(1.017,-.69),.30,.28,14)
            cut(spine,rail(.018,-.40,.75),rail(.473,-.36,.75),1.09,.47,16)
            cut(lip,rail(.409,-.42,.70),rail(.731,-.50,.50),.59,.37,17)

sculpt()
parts = [c['name'].rsplit('_',1)[0] for c in cubes]
owner = [owners[c['uuid']] for c in cubes]
centers = np.array([c['origin'] for c in cubes])
radii = np.array([np.subtract(c['to'],c['from'])/2 for c in cubes])
axes = np.array([bb.matrix_zyx(*c['rotation']) for c in cubes])
# These short weft runs are covered by the solid crown in both W1 poses.
MOTES = (334,335,340,341)
CORE = {'Heart','Mantle','Wylk_bed','Rake','Cheek','Fault','Wylk','Shear','Slate','Vein','Arris','Bevel'}
BONE, ROCK, FLOW = 'alabaster_bone','volcanic_obsidian','wylk_radiance'
stone = ink.RECIPES[ROCK]
ivory = ink.RECIPES[BONE]
# Keep warm, high values on the carved faces. A cooler shoulder turns into the return.
ink.RECIPES[BONE] = ink.Recipe('70738f 9294ae b5b6cb d1d1da e5e2d9 f1ede3 fbf5e7 9997b1',
                                 ivory.roughness,ivory.metallic,ivory.limit,(2,))
ink.RECIPES[ROCK] = ink.Recipe('14151c 181a23 1c1e29 212430 333b50 424f65 59657b 312749',
                                 (172,218),stone.metallic,stone.limit,(3,))
# Four unlit charcoal values, seven cold currents, two vein inks and ice.
ink.RECIPES[FLOW] = ink.Recipe('14151c 181a23 1c1e29 212430 344b66 466583 5d7d9e '
                              '81a3c2 9bbbd4 b7cde0 e2effa 7c46c9 b77bff c4e4fa',
                              (158,219),(0,0),100,(3,4,4,5,5,6,6))
swatches = ink.RECIPES[FLOW].palette

# Face samples must follow the new cutting edges as well as the parent facets.
signs = np.array([[1 if n&(1<<k) else -1 for k in range(3)] for n in range(8)])
corners = centers[:,None,:]+(radii[:,None,:]*signs)@axes.transpose(0,2,1)

def points(i,side,b):
    a,r,d,_ = corners[i,list(bb.FACES[side])]
    return a + b.u[...,None]*(r-a) + b.v[...,None]*(d-a)

# Unfold around X, starting on the +Y/+Z arris and travelling down the south face.
# Identical positions on different slabs sample the same drawing.
def wrap(p):
    x,y,z = np.moveaxis(p,-1,0)
    y = y-H
    radius = np.maximum(np.maximum(abs(y),abs(z)),.001)
    # Cut across the end grain at the poll instead of converging on the axis.
    if radius.min()<4:
        return (20-z)*4,(9-y)*4
    v = np.where(abs(z)>=abs(y),np.where(z>=0,9-9*y/radius,45+9*y/radius),
                 np.where(y<0,27-9*z/radius,63+9*z/radius))
    return (x+14)*4,v*4

def spline(t,spacing,values):
    # Interpolating a hand-drawn profile keeps the bends flat at a shoulder
    # without quantizing the positions of neighbouring strands.
    f = t/spacing
    i = np.floor(f).astype(int)
    f -= i
    a,b,c,d = [np.take(values,i+k,mode='wrap') for k in (-1,0,1,2)]
    return b+.5*f*(c-a+f*(2*a-5*b+4*c-d+f*(3*(b-c)+d-a)))

def currents(p,part):
    x,t = wrap(p)
    # One open ribbon drawing wraps across the arris. The long banks leave
    # room for charcoal, with a narrow companion line on selected bends.
    v = t + spline(x,14,[0,-7,2,8,5,-3,-8,-4,2,6,3,-1])
    sweep = x + spline(v,16,[0,-6,-3,7,10,-2,-6,6,9,-5,-7,5,10,-1,-7,-2,8,5])
    bank = v + spline(sweep,13,[-1,4,11,-4,-8,-2,5,6,-5,-7,2,7])
    grain = sweep + spline(bank,12,[0,2,-1,-4,-2,1,4,2,-1,1,3,1,
                                    -4,-2,0,3,1,-2,-4,-1,1,4,2,-1])
    paths = np.array([-25,-15,-8,-2,3.9,9.5,20.8,26.3,34.9,42.3,50.5,59,66.1,
                      72.3,82,88.2,96,105,112,121,129,138,148])
    widths = [3.2,3.6,2.3,3.6,1.91,3.65,4.15,1.63,3.9,2.13,4.45,2.7,3.43,
              1.83,3.9,2.7,3.5,3.3,2.2,4.45,2.6,3.7,3.4]
    k = np.searchsorted((paths[1:]+paths[:-1])/2,grain)
    delta = grain-paths[k]
    pressure = spline(bank-2.1*k,18,[.98,1.15,.84,1.10,.94,.81,1.18,1.08,.9,.82,1,1.14,.95,.87,1.1,.96])
    distance = abs(delta)/(.5*np.take(widths,k)*pressure)
    mineral = np.select([delta<-2.35,delta>2.85,delta<0],[0,3,1],default=2)
    # Silver rides the convex bank. The smoky side fades into a blue-grey lip.
    light = spline(bank-.5*sweep,18,[1.8,3.6,4.1,2.6,4.35,1.7,1.2,3.6,
                                     4.9,3.2,2.3,4.8,4.3,2.6,5.3,3.7])
    light += np.interp(x,[-4,6,18,36,46,69,106],[-.7,.9,.7,.36,-.95,-1.55,-1.9])
    light -= 2.95*distance**1.5 + .63*(delta<0)
    light += np.take([0,0,0,0,-1.4,.75,.25,-1.5,.5,-.75,.3,-1,.4,-1,0,.5,-1,0,0,0,0,0,0],k)
    code = np.take([4,5,6,7,8,9,10],np.rint(light).clip(0,6).astype(int))
    # Only the sunken veins and the inside of the cage get dragon violet.
    if part in ('Vein','Wylk_bed'):
        vein = (delta<0)&(x>37)&np.isin(k,[9,12,15,18])
        code = np.where(vein,np.where(distance<.26,12,11),code)
    phase = (bank-.19*grain)/48 + .08*k
    return np.where(distance<1,code,mineral).astype(np.uint8),phase

def cohere(codes):
    # Finish the binary inlay before grading it. A diagonal stroke needs a
    # connected elbow in both the stone and its independently stored light map.
    live = (codes>=4).astype(np.uint8)
    ink.cluster(live,live)
    codes[(live==0)&(codes>=4)] = 1
    codes[(live==1)&(codes<4)] = 4
    # Preserve the shape of the inlay even when a pigment changes at a bend.
    for _ in range(6):
        for y,x in zip(*np.nonzero(ink.checker(codes))):
            codes[y,x] = codes[y,x+1]
        single = ink.singles(codes)
        if not single.any():
            break
        for y,x in zip(*np.nonzero(single)):
            adjacent = [q for q in ink.neighbors(y,x,*live.shape) if live[q]==live[y,x]]
            if adjacent:
                codes[y,x] = codes[min(adjacent,key=lambda q:abs(int(codes[q])-int(codes[y,x])))]
    return codes

def light_clusters(rgb,codes):
    # Local phase ties let light travel in connected pixel clusters.
    for _ in range(8):
        keys = ink._rgb_key(rgb)
        check = ink.checker(keys) | ink.checker(rgb.max(2))
        alone = ink.isolated(rgb)
        if not (check.any() or alone.any()):
            break
        for y,x in zip(*np.nonzero(check)):
            rgb[y,x] = rgb[y,x+1]
        for y,x in zip(*np.nonzero(alone)):
            near = [q for q in ink.neighbors(y,x,*codes.shape) if codes[q]==codes[y,x]]
            if near:
                rgb[y,x] = rgb[min(near,key=lambda q:abs(rgb[q].astype(int)-rgb[y,x]).max())]
    return rgb

def stream(i,side,b):
    codes,phase = currents(points(i,side,b),parts[i])
    if i in MOTES:
        codes.fill(13)
        phase.fill(0)
    cohere(codes)
    if not (codes>=4).any():
        quiet(codes,ROCK)
        return ink.channels(ROCK,codes,124+codes),None
    tile = ink.channels(FLOW,codes, np.take(np.array([123,124,124,125,124,125,126,127,128,129,130,122,123,131],np.uint8),codes))
    # Pigment stays on its carved line. A moving ridge of light runs along it.
    base = swatches[codes].copy()
    base[codes<4] = 0
    emission = []
    for f in range(8):
        pulse = .5+.5*np.cos(math.tau*(phase-f/8))
        gain = (.68+.32*pulse)*(.94+.06*math.cos(math.tau*f/8))
        gain[codes==11] *= .58
        gain[codes==12] *= .63
        if i in MOTES:
            gain.fill(1)
        rgb = np.rint(base*gain[...,None]).astype(np.uint8)
        emission.append(light_clusters(rgb,codes))
    tile.maps['emissive'] = emission[0]
    return tile,np.array(emission)

# Contact shading is baked in the local frame shared by the interwoven ribs.
# A translated shell keeps its own shadows when the other panels slide away.
def contacts(i,p,normal):
    dist = np.full(p.shape[:2],3.)
    for j in neighbors[i]:
        # Project each face sample into the grain of the crossing strap.
        # Looking slightly out of the surface separates the overpass from its bed.
        projected = ((p-centers[j])+.24*normal) @ axes[j]
        d = np.maximum(abs(projected)-radii[j],0.)
        dist = np.minimum(dist,np.sqrt((d*d).sum(2)))
    return dist

neighbors = {}
for i,label in enumerate(parts):
    if owner[i] in ('Impact','Haft') or i in MOTES:
        continue
    reach = np.linalg.norm(radii,axis=1)
    near = np.flatnonzero(np.linalg.norm(centers-centers[i],axis=1)<reach+reach[i]+1.4)
    if label in ('Pinion','Quill','Edge','Nib'):
        # Carve a continuous flute across the stepped planes. The internal
        # joins of a single feather shouldn't read as bands across its shaft.
        near = [j for j in near if parts[j] in ('Quill','Edge') and label=='Pinion']
    neighbors[i] = [j for j in near if j!=i and j not in MOTES and owner[j]==owner[i]
                    and (parts[j]!=label or label not in ('Warp','Weft'))]

def chisel(b,part,seed):
    # Pigment follows the long axis. Interrupted strokes cut across the edge
    # of the bevel and leave an unpainted shoulder beside the incision.
    t = b.tone if b.w>=b.h else b.tone.T
    d,l = t.shape
    y,x = np.indices(t.shape)
    if part in ('Quill','Pinion','Edge','Nib'):
        # An uninterrupted recessed channel between the raised shaft and barb.
        t.fill(4)
        if d>=3:
            t[-1] = 3
        if d>=5:
            t[1,1:-1] = 5
            t[d-2] = 2
        if d>=8:
            cut = abs(y-.38*d-.08*(x-.48*l))
            t[cut<.97] = 2
            t[(cut>=.97)&(cut<2.12)] = 5
            t[(cut<.7)&(x>.24*l)&(x<.82*l)] = 1
        return
    if part in ('Relief','Brow','Arch','Chevron','Votive','Crown_fold','Fold','Return_fold','Flute'):
        # Paired cuts follow the underlying plate. Leave the high central seal clean.
        t.fill(4)
        if d>=3:
            t[-1] = 3
        if d>=5:
            t[1,1:-1] = 5
        if d>=8:
            inset = np.minimum.reduce([x,l-1-x,y,d-1-y])
            t[inset==1] = 3
            t[inset==2] = 5
            if d>=12:
                t[inset==2] = 2
                t[inset==3] = 5
                t[(inset==4)&(x+y<.39*(l+d))] = 6
        return
    field = 3 if part in ('Flute','Keel','Hock','Return') else 4
    t.fill(field)
    if d>=3:
        t[y==d-1] = 2
        t[(y==0)&(x<.73*l)] = 4
    if d>=5:
        shoulder = 1+int(d>10)
        t[(y==shoulder)&(x>=1)&(x<l-1)] = 5
        t[(y==d-2)&(x>.22*l)&(x<.89*l)] = field-1
        if l>=9:
            start = int((.14,.48,.32,.58,.23)[seed%5]*l)
            t[1:2,start:min(l-1,start+max(2,l//5))] = 6
            t[-2:,start-1:start+1] = 2
    if d>=7 and l>=11:
        # A long gouge, a hooked chip and a pair of small planes.
        x0 = max(2,int((.14,.28,.48,.36)[seed%4]*l))
        t[2,x0:x0+4] = 3
        t[3,x0+3:x0+6] = 2
        t[4,x0+2:x0+5] = 5
        if l>=18:
            t[d-3, l-8:l-5] = 2
            t[d-4, l-6:l-3] = 4

def quiet(codes,material):
    # Let small planes read in two or three dominant values. Keep a few
    # extreme chips on the lit shoulder instead of increasing overall contrast.
    steps = ink.RECIPES[material].steps
    ink.cluster(codes,codes)
    for attempt in range(3):
        value = steps[codes]
        dominant = np.bincount(value.ravel()).argmax()
        if (abs(value-dominant)<=1).mean()>=.5:
            break
        if material==BONE:
            # Compress obscured values first. Retain a warm lip on the clear side.
            codes[:] = np.take([1,1,2,3,4,4,5,2],codes) if attempt==0 else np.take([1,2,3,3,4,4,5,2],codes)
        else:
            codes[:] = np.clip(codes,max(0,dominant-1),min(6,dominant+1))
        ink.cluster(codes,codes)

def carved(i,side,b):
    name = parts[i]
    chisel(b,name,i+list(bb.FACES).index(side))
    t = b.tone
    a,r,d,_ = corners[i,list(bb.FACES[side])]
    normal = pbr.unit(np.cross(d-a,r-a))
    if name in ('Warp','Weft','Fold','Return_fold','Flute','Pinion','Edge','Quill','Keel','Relief',
                'Chevron','Votive','Crown_fold','Brow','Hock','Selvage','Return','Arch'):
        dist = contacts(i,points(i,side,b),normal)
        t[dist<.71] = np.minimum(t[dist<.71],3)
        t[dist<.51] = np.minimum(t[dist<.51],2)
        t[dist<.315] = 1
        t[dist<.17] = 0
    # The brightest cut is always inside the face. Edge pixels turn cool.
    border = (b.x==0)|(b.y==0)|(b.x==b.w-1)|(b.y==b.h-1)
    t[border] = np.minimum(t[border],4)
    quiet(t,BONE)
    t[border] = np.minimum(t[border],4)
    if min(b.h,b.w)>2:
        bright = np.argwhere((t>=5)&~border)
        # Keep highlight pairs off the exposed outer ring during clustering.
        for y,x in bright[ink.singles(t)[tuple(bright.T)]]:
            t[y,x] = 4
    ink.cluster(t,t)
    return ink.channels(BONE,t,np.take(np.array([125,126,127,128,129,131,133,126],np.uint8),t))

# Each striking slab has its own fracture along a load-bearing edge. Coordinates
# are scaled from the six small drawings, ordered from crown to lower heel.
BREAKS = [
    [(0,12),(13,20),(31,20),(41,36),(40,51),(53,59),(77,93)],
    [(7,100),(27,79),(40,79),(58,52),(73,49),(86,28),(100,26)],
    [(0,61),(23,53),(30,38),(53,36),(63,15),(80,11),(88,0)],
    [(28,0),(36,28),(56,40),(44,64),(69,80),(78,100)],
    [(4,4),(11,30),(35,47),(66,42),(75,58),(99,63)],
    [(0,78),(25,70),(35,61),(56,62),(69,32),(85,30),(100,10)]]

def dark(i,side,b):
    part = parts[i]
    t,x,y = b.tone,b.x,b.y
    t.fill(2)
    t[b.u+.39*b.v<.32] = 3
    t[b.u+.56*b.v>1.13] = 1
    if part in ('Slab','Anvil','Bevel','Arris'):
        if part=='Slab' and side=='west':
            pts = [(round((b.w-1)*a/100),round((b.h-1)*v/100)) for a,v in BREAKS[i-34]]
            tile = Image.new('L',(b.w,b.h),2)
            pen = ImageDraw.Draw(tile)
            pen.polygon(pts+[(b.w,b.h),(0,b.h)],1 if i in (35,36,38) else 3)
            pen.line([(a,v-1) for a,v in pts[1:5]],3,2)
            pen.line(pts,0,1)
            pen.line([(a,v-2) for a,v in pts[2:4]],4,1)
            t[:] = np.asarray(tile)
            t[(y==0)&(x<.71*b.w)] = 4
            t[(x==0)&(y<.53*b.h)] = 3
            t[(y>=b.h-2)&(x>.64*b.w)] = 1
        elif side!='up':
            t[:] = np.maximum(t,1)-1
    elif part=='Seam':
        t[:] = 7
        t[b.u+.6*b.v<.35] = 3
    elif part in ('Cinch','Haft','Bolster','Socket','Claw','Pommel','Inlay','Talon','Spur','Throat','Barb'):
        # Cut glass instead of metal or leather, with rubbed grip flats.
        if b.h>=b.w and b.w>3:
            t[x==0] = 3
            t[(x==1)&(b.v<.62)] = 4
            t[(x>=b.w-2)&(b.v>.33)] = 1
        if part=='Haft' and b.h>24 and b.w>=8:
            for a,v,length in [(2,5,6),(4,13,8),(2,b.h-14,5)]:
                t[v:v+length,a:a+2] = 3
                t[v+length-2:v+length+1,a+2:a+4] = 1
        if part in ('Cinch','Throat','Pommel','Talon','Spur','Barb'):
            t[(y==0)&(b.u<.64)] = 4
            t[(y==b.h-1)&(b.u>.32)] = 1
        if part=='Inlay':
            t[:] = 7
            t[y==0] = 4
    quiet(t,ROCK)
    return ink.channels(ROCK,t,np.take(np.array([122,125,127,129,131,132,133,126],np.uint8),t))

def gutter(pixels):
    return np.pad(pixels,[(PAD,PAD)]*2+[(0,0)]*(pixels.ndim-2),mode='edge')

def paint():
    sizes = {}
    for i,half in enumerate(radii):
        x,y,z = np.maximum(1,(half*8+.5).astype(int))
        for side,sz in zip(bb.FACES,[(z,y),(z,y),(x,z),(x,z),(x,y),(x,y)]):
            sizes[i,side] = sz
    tiles,uvs = {},{}
    atlas = {k:np.full((N,N)+np.shape(v),v,np.uint8) for k,v in
             dict(albedo=[10,11,21,255],normal=[128,128,255],height=128,metallic=0,
                  roughness=220,emissive=[0,0,0]).items()}
    frames = np.zeros((8,F,F,3),np.uint8)
    for animated,limit in [(True,F),(False,N)]:
        x,y,row = (0 if animated else F),0,0
        for (i,side),(w,h) in sorted(sizes.items(),key=lambda it:-it[1][1]):
            if (parts[i] in CORE or i in MOTES)!=animated:
                continue
            if x+w+5>limit:
                y += row
                x,row = (F if not animated and y<F else 0),0
            b = ink.Brush(w,h,side,i)
            if animated:
                tile,strip = stream(i,side,b)
                if strip is not None:
                    for f,frame in enumerate(strip):
                        frames[f,y:y+h+4,x:x+w+4] = gutter(frame)
            elif owner[i] in ('Haft','Impact'):
                tile = dark(i,side,b)
            else:
                tile = carved(i,side,b)
            tiles[i,side] = tile
            uv = uvs[i,side] = [int(x+2),int(y+2),int(x+w+2),int(y+h+2)]
            cubes[i]['faces'][side] = dict(uv=uv,texture=4 if animated else 0,rotation=0)
            for ch,pixels in tile.maps.items():
                atlas[ch][y:y+h+4,x:x+w+4] = gutter(pixels)
            x += w+5
            row = max(row,h+5)
    atlas['mer'] = np.dstack((atlas['metallic'],atlas['emissive'].max(2),atlas['roughness']))
    return tiles,uvs,atlas,frames

# Animation. The grip carries the whole weapon. All existing local transforms
# are preserved, including the 8 degree rake and the W1 stroke vectors.
GRIP = np.array([0,14,0])
PIVOT = np.array([0,H,0])
stroke = {part:np.array(bb.eval_channel(tr['position'],0,ZERO))
          for part,tr in source.clips['charged_retracted'].items()}
TIMES = {IDLE:96,PULL:58,HOLD:96,SLAM:39}
# Frame, hand lift, rotation about Z. The small impulses follow the three catches.
arc = {
    IDLE:[(0,0,0),(12,.16,-.32),(24,.24,-.55),(36,.15,-.33),(48,0,0),
          (60,-.13,.25),(72,-.18,.39),(84,-.11,.25),(96,0,0)],
    PULL:[(0,0,0),(5,-.18,1.05),(11,.14,-1.3),(14,.39,-2.25),(16,.27,-1.8),
          (20,.3,-1.9),(27,.61,-3.9),(29,.44,-3.2),(32,.49,-3.45),(37,.62,-4.5),
          (42,.96,-6.8),(44,.68,-5.15),(46,.93,-6.15),(48,.73,-5.38),
          (50,.88,-5.83),(52,.76,-5.47),(55,.82,-5.63),(58,.8,-5.6)],
    HOLD:[(0,.8,-5.6),(8,.89,-5.82),(17,.97,-6.04),(24,.9,-5.85),(35,.69,-5.38),
          (41,.63,-5.25),(48,.8,-5.6),(57,.96,-5.93),(65,1.01,-6.1),(72,.9,-5.86),
          (82,.69,-5.34),(88,.65,-5.26),(96,.8,-5.6)],
    SLAM:[(0,.8,-5.6),(3,1.68,-13),(6,2.73,-22),(7,2.87,-21),(8,2.65,-13),
          (9,2.23,1),(10,1.64,21),(11,.71,48),(12,-1.1270897,82),(13,-1.1270897,82),
          (14,-.58,79.4),(16,-.89,81.2),(18,-.31,78.3),(21,.88,64),
          (25,1.25,35),(29,.7,11),(33,.22,1.1),(35,.07,-.9),(37,.02,-.34),(39,0,0)]}
# First catch, second catch, third catch, return delay. The shutters nest first.
lags = {'Mantle_L':(0,0,0,4),'Mantle_R':(0,0,0,4),'Sun':(2,1,2,2),'Moon':(3,2,3,2),
        'Crown':(5,4,5,0),'Pinions_L':(7,6,7,1),'Pinions_R':(8,7,8,1)}

def motion(clip,part):
    a,b,c,r = lags[part]
    if clip in (IDLE,HOLD):
        v = int(clip==HOLD)
        return [(0,v),(TIMES[clip],v)]
    if clip==PULL:
        return [(0,0),(4+a,0),(6+a,.05),(10+a,.25),(12+a,.29),(14+a,.27),
                (20+b,.27),(22+b,.31),(26+b,.61),(28+b,.65),(30+b,.63),
                (35+c,.63),(37+c,.69),(41+c,.965),(43+c,1),(45+c,.986),
                (47+c,1),(58,1)]
    return [(0,1),(12,1),(14,.98),(16,1),(19+r,1),(21+r,.95),(25+r,.53),
            (29+r,.09),(31+r,0),(33+r,.012),(35+r,0)] + ([(39,0)] if r<4 else [])

def sample(schedule,f):
    data = np.array(schedule)
    return np.array([np.interp(f,data[:,0],col) for col in data.T[1:]])

def group(name,origin,children):
    groups[name] = dict(name=name,origin=origin,uuid=uid(name),rotation=ZERO,visibility=True,export=True)
    return dict(uuid=uid(name),children=children,isOpen=False)

def meteor(j,f):
    # A glancing chip leaves each corner. Solve in world space so the rebound
    # can't drag the four glints back into the hammer or below the impact plane.
    lag = (0,1,0,2)[j]
    t = f-12-lag
    if t<0 or t>=8:
        return ZERO,ZERO
    up,z = sample(arc[SLAM],f)
    R = bb.matrix_zyx(0,0,z)
    center = GRIP+[0,up,0]+R@(PIVOT-GRIP)
    home = centers[MOTES[j]]-PIVOT + stroke['Crown']*sample(motion(SLAM,'Crown'),f)[0]
    side,near = (-1,1,-1,1)[j],(1,1,-1,-1)[j]
    world = np.array([-26.74+side*(8.26+1.34*t),.86+(1.94-.12*j)*t-.16*t*t,near*(9.12+.53*t)])
    local = bb.matrix_zyx(0,0,-z-8)@(world-center)-home
    size = [0,.27,.34,.31,.235,.175,.105,0][t]
    return local,(size,size*.74,size*.85)

def animate():
    model['outliner'] = [group('Grip_arc',GRIP.tolist(),model['outliner'])]
    for j,i in enumerate(MOTES):
        ident = cubes[i]['uuid']
        crown = branches['Crown']
        crown[crown.index(ident)] = group('Shimmer_'+str(j+1),centers[i].tolist(),[ident])
    model['groups'] = list(groups.values())
    clips = []
    for clip,length in TIMES.items():
        tracks = {}
        def track(name,ch,pairs):
            tr = tracks.setdefault(groups[name]['uuid'],dict(name=name,type='bone',rotation_global=False,keyframes=[]))
            for f,vec in pairs:
                point = dict(zip('xyz',[str(round(float(v),7)) for v in vec]))
                tr['keyframes'].append(dict(uuid=uid(f'{clip}/{name}/{ch}/{f}'),channel=ch,time=f/24,
                                            data_points=[point],interpolation='linear',color=-1))
        track('Grip_arc','position',[(f,(0,y,0)) for f,y,z in arc[clip]])
        track('Grip_arc','rotation',[(f,(0,0,z)) for f,y,z in arc[clip]])
        for name,delta in stroke.items():
            track(name,'position',[(f,delta*v) for f,v in motion(clip,name)])
        for j,i in enumerate(MOTES):
            times = [0,*range(11,23),length] if clip==SLAM else [0,length]
            pairs = [(f,meteor(j,f) if clip==SLAM else (ZERO,ZERO)) for f in times]
            for k,ch in enumerate(('position','scale')):
                track('Shimmer_'+str(j+1),ch,[(f,v[k]) for f,v in pairs])
        clips.append(dict(name=clip,uuid=uid(clip),snapping=24,length=length/24,
                          loop='loop' if clip in (IDLE,HOLD) else 'once',animators=tracks))
    model['animations'] = clips

def package(atlas,frames):
    # Blockbench uses the alpha of an emissive colour texture for inverse
    # light gain. The external RGB emission strip has no albedo mixed into it.
    textures, materials = [],[]
    for label,size,count in [('Carved alabaster and basalt',N,1),('Wylk current',F,8)]:
        materials.append(dict(name=label,uuid=uid(label),is_material=True))
        for channel in ('albedo','normal','height','mer'):
            pixels = atlas[channel]
            if count>1:
                stack = np.repeat(pixels[None,:F,:F],8,axis=0)
                amplitude = frames.max(3)
                lit = amplitude>0
                if channel=='albedo':
                    stack[lit,:3] = frames[lit]
                    stack[lit,3] = 32
                if channel=='mer':
                    stack[:,:,:,1] = amplitude
                pixels = stack.reshape((8*F,F)+stack.shape[3:])
            glow = count==8 and channel=='albedo'
            texname = channel+('_anim' if count>1 else '')
            data = io.BytesIO()
            Image.fromarray(pixels).save(data,format='PNG')
            textures.append(dict(name=texname+'.png',uuid=uid(texname),group=uid(label),id=str(len(textures)),
                mode='bitmap',internal=True,path='',visible=True,file_format='png',
                pbr_channel='color' if channel=='albedo' else channel,
                width=size,height=count*size,uv_width=size,uv_height=size,
                render_mode='emissive' if glow else 'default',fps=10,frame_time=2,frame_order_type='loop',
                source='data:image/png;base64,'+base64.b64encode(data.getvalue()).decode()))
    model.update(name='Blazing Mikal · 白炽龙大锤',model_identifier='zohshia_hammer_v2',
                 resolution=dict(width=N,height=N),textures=textures,texture_groups=materials)
    payload = json.dumps(model,ensure_ascii=False,separators=(',',':')).encode('utf-8')
    for path in (MODEL,ALIAS):
        path.write_bytes(payload)
    return bb.BBScene(MODEL)

# Studio proofs. Render the saved outliner, UVs and animation tracks. Only
# the camera and lights live outside the asset.
def head_center(clip,f):
    heave,tilt = sample(arc[clip],f)
    return GRIP + [0,heave,0] + bb.matrix_zyx(0,0,tilt)@(PIVOT-GRIP)

def porcelain_shadow(mask,hits,scale):
    # Short-range occlusion between strands, sampled in the camera's plane.
    y,x = np.nonzero(mask)
    z = np.full(mask.shape,-100.,np.float32)
    z[mask] = hits[:,2]
    total = np.zeros(len(x),np.float32)
    for angle in range(0,360,30):
        r = (.21,.46,.81)[angle//30%3]
        a = math.radians(angle+17)
        dx,dy = round(scale*r*math.cos(a)),round(scale*r*math.sin(a))
        dz = z[(y+dy).clip(0,len(z)-1),(x+dx).clip(0,z.shape[1]-1)]-hits[:,2]
        dot = hits[:,11]*(dx/scale)-hits[:,12]*(dy/scale)+hits[:,13]*dz
        total += (dot/np.sqrt(r*r+dz*dz)-.08).clip(0,1)*(1-abs(dz)*.22).clip(0,1)
    z.fill(0)
    z[mask] = total*18
    shadow = Image.fromarray(z.clip(0,255).astype('uint8')).filter(ImageFilter.GaussianBlur(max(.8,.045*scale)))
    return np.asarray(shadow)[mask,None]/255

def studio_light(quads,hits,maps):
    rgb,light = pbr.shade(quads,hits,np.array([0,0,1]),maps,np.array([0,0,9000]))
    ix,iy = hits[:,3:5].astype(int).T
    base = maps['albedo'][iy,ix,:3].astype(np.float32)/255
    n = hits[:,11:]
    front = pbr.dot(n,pbr.unit(np.array([.52,.24,.9])))
    rim = pbr.dot(n,pbr.unit(np.array([.94,.29,-.22])))
    left = pbr.dot(n,pbr.unit(np.array([-.85,.45,-.21])))
    fill = front*(base**2.2)*[.53,.45,.35]
    sheen = (1-maps['roughness'][iy,ix,None].astype(np.float32)/255)**2
    edge = (.27+1.8*sheen)*((rim**4)*[.13,.21,.33]+(left**5)*[.14,.18,.28])
    rgb = rgb*[.79,.805,.82] + fill + edge - .35*light
    # Narrow strip light grazing the grip and the cut planes at the striking end.
    edge_view = np.maximum(0,1-n[:,2:])**2
    rgb += edge_view*(.18+rim+left)*(1-base)**3*[.045,.063,.092]
    return rgb,light

def illuminated(quads,hits,mask,maps,scale):
    rgb,light = studio_light(quads,hits,maps)
    rgb *= (1.035-1.36*porcelain_shadow(mask,hits,scale)).clip(.48,1.035)
    shoulder = (rgb-.64).clip(0)
    rgb = np.minimum(rgb,.64)+.36*shoulder/(shoulder+.36)
    color = 255*np.where(rgb<=.0031308,12.92*rgb,1.055*rgb**(1/2.4)-.055)
    return np.rint(color.clip(0,255)).astype('uint8'),np.rint(light[:,2]*255).astype('uint8')

class Studio:
    def __init__(self,scene,atlas,frames):
        self.scene,self.atlas,self.frames = scene,atlas,frames

    def portrait(self):
        # Sample subpixel facets above delivery resolution. Limit isolated
        # grazing highlights before resolving the pixel-art edges.
        sample = self.shot(4752,5760,HOLD,0,23,20,-25)
        rgb = np.array(sample)
        median = np.asarray(sample.filter(ImageFilter.MedianFilter(3)))
        for start in range(0,sample.height,384):
            band = rgb[start:start+384]
            mid = median[start:start+384]
            isolated = ink.isolated(band,threshold=18)
            band[isolated] = mid[isolated]
        return Image.fromarray(rgb).resize((3168,3840),Image.Resampling.LANCZOS)

    def shot(self,w,h,clip=IDLE,f=0,yaw=0,pitch=0,roll=0,focus=None,zoom=0,passes=False):
        raw,_ = self.scene.collect_quads(clip,f/24)
        turn = bb.matrix_zyx(pitch,0,roll) @ bb.matrix_zyx(0,yaw,0)
        quads = [(p@turn.T,uv,n) for p,uv,n in raw]
        if focus is None:
            cam = pbr.camera([0,0,1],quads,w,h,1.085)
        else:
            matrix = np.diag([zoom,-zoom,1.])
            aim = np.array(focus) @ turn.T
            cam = matrix, np.array([w/2,h/2,0])-aim@matrix
        matrix,offset = cam
        proj = np.array([q[0] for q in quads]) @ matrix + offset
        frame = self.frames[(f*10//24)%8]
        maps = dict(self.atlas,emissive=self.atlas['emissive'].copy(),albedo=self.atlas['albedo'].copy())
        maps['emissive'][:F,:F] = frame
        active = frame.any(2)
        maps['albedo'][:F,:F,:3][active] = frame[active]
        scale = matrix[0,0]
        # A slate pool behind the upper mass and a second, lower reflection
        # behind the pommel keep both dark ends legible in the vignette.
        v,u = np.mgrid[0:1:400j,0:1:360j]
        pool = np.exp(-5.1*((u-.49)**2+(v-.465)**2))
        bounce = np.exp(-13*((u-.19)**2+(v-.81)**2))
        paper = [7,10,22]+pool[...,None]*[62,73,98]+bounce[...,None]*[26,30,40]
        result = np.array(Image.fromarray(paper.astype('uint8')).resize((w,h),Image.Resampling.BICUBIC))
        glow = np.zeros((h,w),np.uint8)
        # Render the large portrait in overlapping bands. All shadow maps use
        # the full weapon, and the margin includes the contact shadow kernel.
        margin = int(1.2*scale)+6
        stride = 384 if w>2000 else h
        for start in range(0,h,stride):
            end = min(h,start+stride)
            a,b = max(0,start-margin),min(h,end+margin)
            keep = ((proj[:,:,:2].max(1)>[0,a])&(proj[:,:,:2].min(1)<[w,b])).all(1)
            local = [q for q,k in zip(quads,keep) if k]
            mask,hits = pbr.raster(local,(matrix,offset-[0,a,0]),w,b-a)
            if passes:
                maps['albedo'] = self.atlas['albedo']
                maps['mer'] = np.dstack([maps['metallic'],maps['emissive'].max(2),maps['roughness']])
                u,v = hits[:,3:5].astype(int).T
                layers = {}
                for channel,data in maps.items():
                    pixels = np.full((h,w,3),[26,33,49],np.uint8)
                    pixels[mask] = data[v,u,:3] if data.ndim==3 else data[v,u,None]
                    layers[channel] = Image.fromarray(pixels)
                return layers
            colors,lights = illuminated(quads,hits,mask,maps,scale)
            y,x = np.nonzero(mask)
            sel = (y+a>=start)&(y+a<end)
            result[y[sel]+a,x[sel]] = colors[sel]
            glow[y[sel]+a,x[sel]] = lights[sel]
        for radius,strength in [(.26,.11),(1.02,.065)]:
            blur = Image.fromarray(glow).filter(ImageFilter.GaussianBlur(radius*scale))
            for k,hue in enumerate((.54,.76,1)):
                plane = result[...,k]
                plane[:] = (plane+np.asarray(blur)*np.float32(strength*hue)).clip(0,255)
        return Image.fromarray(result)

# Exhibition plates
pearl, silver, azure = '#f0efe8','#b7c6de','#a8befe'
fonts = Path('/System/Library/Fonts')


def text(page,x,y,string,size,ink=pearl,font='Avenir Next',index=2,anchor='lm'):
    face = ImageFont.truetype(str(fonts/(font+'.ttc')),size,index)
    ImageDraw.Draw(page).text((x,y),string,font=face,fill=ink,anchor=anchor)


def plate(w,h,title,note):
    page = Image.new('RGB',(w,h),'#101420')
    text(page,64,50,'11    /    Z O H   S H I A      +      H A M M E R',23,azure)
    text(page,61,111,title,68,pearl,'Supplemental/Baskerville',0)
    text(page,w-64,55,'白炽龙大锤',32,pearl,'Hiragino Sans GB',0,'rm')
    text(page,w-64,117,note,26,silver,'Avenir Next',5,'rm')
    ImageDraw.Draw(page).line((64,161,w-64,161),fill='#46546e',width=2)
    return page


def mount(page,im,x,y,number,title):
    page.paste(im,(x,y))
    text(page,x,y+im.height+34,number,25,azure,'Menlo',0)
    text(page,x+64,y+im.height+34,title,30)


def gallery(studio,uvs):
    shot = studio.shot
    page = plate(2480,1984,'Blazing Mikal','V3.5    /    Carved alabaster and volcanic glass')
    for x,yaw,n,title in [(64,0,'01','Dormant    /    +Z'),(856,180,'02','Dormant    /    −Z')]:
        mount(page,shot(768,976,yaw=yaw),x,190,n,title)
    mount(page,shot(768,446,HOLD,0,90,0,0,head_center(HOLD,0),16),
          1648,190,'03','Striking face    /    −X')
    mount(page,shot(768,446,IDLE,0,0,90,0,(-1,H,0),19.6),
          1648,720,'04','Crown    /    +Y')
    mount(page,shot(1164,584,yaw=27,roll=-90,focus=(0,13.1,0),zoom=39),
          64,1260,'05','Obsidian grip and pommel')
    mount(page,shot(1164,584,HOLD,3,12,6,-5,(-2.4,42,0),32),
          1252,1260,'06','Level III    /    Wylk currents')
    page.save(ART/'showcase_sheet.png')

    sequence(studio)
    channels(studio,uvs)
    studio.portrait().save(ART/'pbr_hero.png')

def sequence(studio):
    shot = studio.shot
    page = plate(3752,950,'Charge and release','24 fps    /    From the closed shell to the rebound')
    shots = [(IDLE,0,'Dormant','Closed shell'),(PULL,19,'Level I','First catch'),
             (PULL,34,'Level II','Crown slides back'),(HOLD,0,'Level III','Exposed core'),
             (SLAM,15,'Impact','First rebound'),(SLAM,39,'Recovery','Shell seated')]
    for j,(clip,f,title,note) in enumerate(shots):
        x = 64+608*j
        offset = [4.3,0,0] if j==4 else [0,-3.8,0]
        im = shot(584,592,clip,f,15,13,0,head_center(clip,f)+offset,12.75)
        mount(page,im,x,193,f'{j+1:02}',title)
        text(page,x+64,867,note,25,silver,index=5)
        text(page,x+578,867,f'F{f:02}',23,azure,'Menlo',0,'rm')
    page.save(ART/'morph_strip.png')

def channels(studio,uvs):
    shot = studio.shot
    page = plate(2480,2310,'Material study','4 px / BB     ·     Tangent space +Y     ·     8 frames at 10 fps')
    args = (768,596,HOLD,0,20,16,-4,head_center(HOLD,0)+[0,-4,0],13.5)
    layers = shot(*args,passes=True)
    layers['lit'] = shot(*args)
    for j,(channel,caption) in enumerate([('albedo','Albedo'),('normal','Normal'),('height','Height'),
                                         ('roughness','Roughness'),('metallic','Metallic'),('emissive','Emission'),
                                         ('mer','MER    /    Metal, emission, roughness'),('lit','Lit surface')]):
        mount(page,layers[channel],64+792*(j%3),190+690*(j//3),f'{j+1:02}',caption)
    x,y,_,_ = uvs[18,'south']
    for j,frame in enumerate(studio.frames):
        chip = Image.fromarray(frame[y+4:y+57,x+1:x+45]).resize((176,212),Image.Resampling.NEAREST)
        left,top = 1648+197*(j%4),1580+291*(j//4)
        page.paste(chip,(left,top))
        text(page,left,top+249,f'{j*100:03} ms',23,azure,'Menlo',0)
    text(page,1648,2200,'Animated emission    /    +Z detail',30)
    page.save(ART/'pbr_channels_sheet.png')

def measures(scene,tiles,uvs,atlas,frames):
    # One face-aware audit, using the actual exported pixels.
    report = ink.audit_deai_textures(tiles,uvs=uvs,atlas=atlas)
    pairs = [(IDLE,IDLE),(IDLE,PULL),(PULL,HOLD),(HOLD,HOLD),(HOLD,SLAM),(SLAM,IDLE)]
    joins = {}
    for a,b in pairs:
        end = scene.collect_quads(a,TIMES[a]/24)[1]
        start = scene.collect_quads(b,0)[1]
        joins[a+' -> '+b] = float(np.linalg.norm(start-end,axis=1).max())
    stone = sum((np.prod(t.size) for (i,_),t in tiles.items() if parts[i] in CORE),0)
    lit = sum(np.count_nonzero(t.maps['emissive'].any(2)) for (i,_),t in tiles.items() if parts[i] in CORE)
    # Permission to glow comes from the inlay pigments, not a brightness cutoff.
    allowed = np.zeros((N,N),bool)
    violet = checks = singles = 0
    for (i,side),(x,y,a,b) in uvs.items():
        if parts[i] not in CORE and i not in MOTES:
            continue
        pigments = atlas['albedo'][y:b,x:a,:3]
        allowed[y-PAD:b+PAD,x-PAD:a+PAD] = gutter(np.isin(ink._rgb_key(pigments),ink._rgb_key(swatches[4:])))
        violet += int(np.isin(ink._rgb_key(pigments),ink._rgb_key(swatches[11:13])).sum())
        for frame in frames:
            c,s = ink.pixel_defects(frame[y:b,x:a],'emissive')
            checks += c
            singles += s
    leaks = [int(frame[~allowed[:F,:F]].any(1).sum()) for frame in frames]
    geometry = ('uuid','from','to','origin','rotation','type')
    unchanged = sum(all(c[k]==source.elements[u][k] for k in geometry) for u,c in scene.elements.items() if u in source.elements)
    mesh_count = sum(c['type']=='mesh' for c in scene.bb['elements'])
    minimum = min(np.subtract(c['to'],c['from']).min() for c in scene.elements.values())
    report.update(version='3.5',cubes=len(scene.elements),meshes=mesh_count,min_dimension_BB=round(float(minimum),6),
                  byte_identical=MODEL.read_bytes()==ALIAS.read_bytes(),unchanged_W1_cubes=unchanged,bones=len(scene.groups),
                  px_per_BB=4,padding_px=PAD,core_texels=int(stone),core_dark_percent=round(100*(1-lit/stone),3),
                  core_violet_percent=round(100*violet/stone,3),
                  emission_leaks=int(atlas['emissive'][~allowed].any(1).sum()),
                  flipbook=dict(size=F,frames=8,fps=10,emission_leaks=leaks,
                                checkers=checks,orphans=singles),
                  fps=24,end_frames=TIMES,join_error_BB=joins,max_join_error_BB=max(joins.values()))
    (ART/'deai_metrics.json').write_text(json.dumps(report,indent=2)+'\n')
    return report

def main():
    tiles,uvs,atlas,frames = paint()
    animate()
    scene = package(atlas,frames)
    for ch,pixels in atlas.items():
        ink.save_channel(TEX/(ch+'.png'),ch,pixels)
    ink.save_channel(TEX/'emissive_anim.png','emissive',frames.reshape(8*F,F,3))
    saved = {ch:np.asarray(Image.open(TEX/(ch+'.png'))) for ch in atlas}
    saved_frames = np.asarray(Image.open(TEX/'emissive_anim.png')).reshape(8,F,F,3)
    result = measures(scene,tiles,uvs,saved,saved_frames)
    print(json.dumps(result,indent=2),flush=True)
    gallery(Studio(scene,saved,saved_frames),uvs)

if __name__=='__main__':
    main()
