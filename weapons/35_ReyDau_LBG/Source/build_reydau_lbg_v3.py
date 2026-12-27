#!/usr/bin/python3
"""Szelatya Clairgun • W2. Refinish the approved W1 Free project, then render its saved rig."""
import base64
import json
import math
import sys
import uuid
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
TEX, OUT = ROOT/'Textures', ROOT/'Preview'
W1 = ROOT/'Model/ReyDau_LBG_W1.bbmodel'
MODEL = ROOT/'Model/ReyDau_LBG.bbmodel'
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT/'_inputs'))
import deai_mc_tex as art
import preview_pbr as studio
from preview_bbmodel_fast import BBScene, FACES, matrix_zyx, build_camera_basis

FPS, PPU, PAD = 24, 4, 2
SIZE, STRIP = 896, (256, 64)
ZERO = (0, 0, 0)
GOLD, RUST, IRON, BRASS, GLASS, ARC = ('reydau_sand_gold', 'burnt_copper', 'oiled_iron',
                                    'tarnished_gold', 'fulgurite_glass', 'reydau_rail_arc')
art.RECIPES[RUST] = art.Recipe('342321 553025 703a26 91492a af6231 cb8446 dca961',
                               (130,180), (80,148), 56)
art.RECIPES[GLASS] = art.Recipe('211f25 383235 514439 977043 bf9048 d8ad61 f0d490',
                                (91,127), (8,32), 75)
MAG = np.array([0, -5.05, -.48])
SLOPE = matrix_zyx(45, 0, 0)
AXIS = SLOPE[:, 2]


def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'szelatya/final/'+key))


def vec(v):
    return [round(float(x), 7) for x in v]


def angles(m):
    return vec(np.degrees([math.atan2(m[2,1], m[2,2]), math.asin(-m[2,0]),
                           math.atan2(m[1,0], m[0,0])]))


def rig():
    bb = json.loads(W1.read_text())
    bb.update(name='ReyDau_LBG', resolution=dict(width=SIZE, height=SIZE), animations=[])
    parents = {}
    def walk(tree):
        for child in tree:
            if isinstance(child, str):
                parents[child] = tree
            else:
                walk(child['children'])
    walk(bb['outliner'])
    def mount(e, name):
        tree = parents[e['uuid']]
        tree[tree.index(e['uuid'])] = dict(uuid=uid(name), children=[e['uuid']], isOpen=False)
        bb['groups'].append(dict(name=name, uuid=uid(name), origin=e['origin'],
                                 rotation=ZERO, visibility=True, export=True, isOpen=False))

    # Only one face on each insert can carry power. In Edit and at rest each of
    # these faces is behind a larger, opaque grounded surface of the same parent.
    gates = {}
    for e in bb['elements']:
        x,y,z = e['origin']
        s,side = (1,'R') if x>0 else (-1,'L')
        name = e['name']
        if name=='horn shaft':
            # Taper the overlapping inboard flats as they approach the muzzle.
            for k in ('from','to','origin'):
                e[k][0] = round(e[k][0]+s*(z-17)*.0025,6)
        if name=='keel' and y<0:
            for k in ('from','to','origin'):
                e[k][1] = round(e[k][1]-.095,6)
        if name == 'locking jaw':
            mount(e, 'mag_catch_'+side)
        # Stagger the coplanar ends of the octagonal slabs by a fraction of a texel.
        if name in ('forearm pivot','forearm pivot rim','socket','magazine lip','feed stem',
                    'breech band','fulgurite','neck','foot band','cap','cap plug'):
            i = 0 if name.startswith('forearm') else 2
            if i==0:
                step = e['rotation'][0]/45
            else:
                tangent = SLOPE.T @ matrix_zyx(*e['rotation'])[:,0]
                step = math.degrees(math.atan2(tangent[1],tangent[0]))/45
            e['from'][i] = round(e['from'][i]-.006*round(step),5)
            e['to'][i] = round(e['to'][i]+.006*round(step),5)
        if name in ('channel bed', 'induction slot'):
            radius = .49 if name=='channel bed' else .35
            e['from'][1], e['to'][1] = round(y-radius,6), round(y+radius,6)
        if name=='induction slot':
            stage = 1 + sum(z>cut for cut in (13,22,30.5))
            g = ('horn' if y>0 else 'wing') + f'_arc_{side}_{stage}'
            face, travel = ('west' if s>0 else 'east'), (-s*.18,0,0)
        elif name=='coil core':
            g, stage = 'chamber_'+side, 0
            face, travel = ('east' if s>0 else 'west'), (s*.31,0,0)
        elif name=='coil throat':
            g, stage, face, travel = 'bore_arc',0,'south',(0,0,.42)
        else:
            continue
        for k in ('from','to','origin'):
            e[k] = vec(np.subtract(e[k], travel))
        mount(e,g)
        gates[e['uuid'],face] = (g,stage,np.array(travel))

    bones = {g['name']:g['uuid'] for g in bb['groups']}
    def clip(name, end, tracks, loop='hold'):
        animators = {}
        for group, channel, frames in tracks:
            tr = animators.setdefault(bones[group],dict(name=group,type='bone',keyframes=[]))
            for f, v in frames:
                tr['keyframes'].append(dict(uuid=uid(f'{name}/{group}/{channel}/{f}'),
                    channel=channel, time=f/FPS, interpolation='linear',
                    data_points=[dict(zip('xyz', map(str,vec(v))))]))
        bb['animations'].append(dict(name=name,uuid=uid(name),loop=loop,length=end/FPS,
                                     snapping=FPS,override=False,animators=animators))
    pos,rot = 'position','rotation'
    clip('idle_drawn',48,[
        ('clairgun',pos,[(0,ZERO),(9,(0,.058,0)),(18,(0,.085,.025)),(30,(0,.022,0)),
                         (39,(0,-.022,-.02)),(48,ZERO)]),
        ('clairgun',rot,[(0,ZERO),(13,(-.13,0,0)),(24,(-.07,.06,0)),(37,(.05,0,0)),(48,ZERO)])], 'loop')
    charge = [('barrel_slide',pos,[(0,ZERO),(4,(0,0,-.38)),(10,(0,0,.15)),(13,ZERO),(24,ZERO)])]
    fire = [
        ('barrel_slide',pos,[(0,ZERO),(1,(0,0,-2.14)),(2,(0,0,-1.33)),(4,(0,0,.14)),
                             (5,ZERO),(6,(0,0,-1.89)),(7,(0,0,-1.42)),(10,(0,0,.12)),(12,ZERO),(18,ZERO)]),
        ('clairgun',rot,[(0,ZERO),(1,(-2.85,.16,-.6)),(2,(-3.24,-.14,.48)),(4,(-.38,.09,0)),
                         (5,(-.24,0,0)),(6,(-3.25,-.2,.7)),(7,(-3.65,.16,-.37)),(9,(-1.22,0,.2)),
                         (12,(.28,0,0)),(15,(-.05,0,0)),(18,ZERO)]),
        ('clairgun',pos,[(0,ZERO),(1,(0,.28,-1.13)),(2,(0,.34,-.78)),(5,ZERO),
                         (6,(0,.31,-1.2)),(8,(0,.23,-.54)),(12,ZERO),(18,ZERO)]),
        ('trigger',rot,[(0,ZERO),(1,(17,0,0)),(6,(15,0,0)),(9,ZERO),(18,ZERO)])]
    reload = [('canister_45',pos,[(f, AXIS*d) for f,d in
              [(0,0),(3,0),(4,.48),(6,3.15),(9,7.03),(11,7.82),(12,7.9),(17,7.9),
               (19,7.46),(22,3.84),(24,.52),(25,-.09),(26,.08),(28,0),(32,0)]])]
    carry = [('clairgun',rot,(-32,0,0)),('horn_stock',rot,(5,0,0)),
             ('horn_stock',pos,(0,0,1.38)),('barrel_slide',pos,(0,0,-2.3))]
    for s, side in ((-1,'L'),(1,'R')):
        wing,vent = 'rail_wing_'+side,'coil_vent_'+side
        carry.append((wing,pos,(-s*.17,.31,0)))
        def spread(yaw, bank, lift):
            return angles(matrix_zyx(-lift,s*yaw,0) @ matrix_zyx(0,0,s*bank))
        lock = spread(17,-74,3)
        charge += [(wing,rot,[(0,ZERO),(3,ZERO),(5,spread(4,-12,1)),(9,spread(15,-63,2.6)),
                              (11,spread(17.65,-76,3.12)),(13,lock),(24,lock)]),
                   (vent,rot,[(0,ZERO),(2,(0,0,9*s)),(6,(0,0,80*s)),(8,(0,0,77*s)),(24,(0,0,77*s))])]
        fire += [(wing,rot,[(0,lock),(1,spread(17.4,-75,3.2)),(3,lock),(6,spread(17.5,-76,3.25)),
                            (8,lock),(11,spread(15,-66,2.6)),(15,spread(1,-1,.2)),(17,ZERO),(18,ZERO)]),
                 (vent,rot,[(0,(0,0,77*s)),(11,(0,0,77*s)),(15,(0,0,15*s)),(17,ZERO),(18,ZERO)])]
        reload.append(('mag_catch_'+side,pos,[(f,(s*d,0,0)) for f,d in
                       [(0,0),(2,.12),(3,.62),(24,.62),(26,0),(27,.04),(28,0),(32,0)]]))
    for g, stage, v in gates.values():
        start = (5,8,11,14,17)[stage]
        charge.append((g,pos,[(0,ZERO),(start,ZERO),(start+2,v),(24,v)]))
        stop = 12-stage
        fire.append((g,pos,[(0,v),(stop,v),(stop+2,ZERO),(18,ZERO)]))
    clip('rail_charge_expanded',24,charge)
    clip('recoil_fire',18,fire)
    clip('reload_canister',32,reload)
    clip('stow',16,[(g,c,[(f,np.array(v)*k) for f,k in [(0,0),(4,.12),(12,.93),(16,1)]])
                    for g,c,v in carry])
    clip('stowed_compact',24,[(g,c,[(0,v),(24,v)]) for g,c,v in carry],'loop')
    clip('draw',16,[(g,c,[(f,np.array(v)*k) for f,k in [(0,1),(4,.89),(12,.08),(16,0)]])
                    for g,c,v in carry])
    return bb,gates


# A 40-texel circumference. The folds cross the unwrap seam and the raised flutes.
def glass_wrap():
    im = Image.new('L',(40,31),3)
    pen = ImageDraw.Draw(im)
    def vein(p, *layers):
        for tone,width in layers:
            for off in (-40,0,40):
                pen.line([(x+off,y) for x,y in p], fill=tone, width=width, joint='curve')
    # Laminae curl around two dark inclusions at different axial stations.
    vein([(-5,1),(0,6),(2,9),(1,12),(-3,13),(-5,17),(-3,21),(3,23),(9,28)],
         (4,10),(2,7),(1,4))
    vein([(-6,2),(-2,7),(-2,10),(-6,13),(-8,17),(-6,22),(-1,26)],(5,2))
    vein([(4,0),(7,6),(12,10),(13,13),(10,17),(6,18),(4,17),(4,15),(7,12),(7,9)],
         (4,7),(3,5),(5,2))
    vein([(1,-2),(4,5),(9,10),(9,13),(7,14)],(2,3),(1,2))
    vein([(-1,10),(-3,11),(-5,14),(-6,18),(-4,21),(1,23),(7,27)],(4,2))
    vein([(2,13),(0,15),(0,19),(5,21),(9,21),(13,24),(14,30)],(2,4),(1,2))
    vein([(6,17),(8,17),(11,15)],(6,1))
    vein([(11,0),(13,5),(18,8),(22,9),(24,12),(24,15),(22,17),(20,17)],
         (4,7),(2,5),(1,3))
    vein([(14,0),(17,4),(22,7),(25,7),(28,10),(28,16),(25,20),(20,22),(17,25),(17,30)],
         (5,3),(4,2))
    vein([(21,-1),(25,3),(30,5),(33,9),(32,14),(29,18),(29,22),(33,27)],
         (2,6),(1,4),(3,2))
    vein([(14,8),(19,11),(20,13),(17,16),(14,19),(15,23),(18,24),(23,23),(27,26),(29,30)],
         (4,6),(3,4),(5,2))
    vein([(15,11),(17,12),(16,14),(12,18),(12,21)],(1,2))
    vein([(20,18),(23,18),(26,15),(26,12)],(5,2))
    vein([(21,19),(24,18),(25,17)],(6,1))
    vein([(20,21),(23,21),(27,18)],(2,2))
    vein([(18,27),(21,25),(24,26),(26,30)],(1,3))
    vein([(29,12),(30,9),(28,6),(25,5)],(5,2))
    # Carry the veins around the two flutes and back into the same wrap.
    offsets = np.interp(np.arange(31),[0,4,8,12,17,22,26,30],[1,3,4,0,-4,-3,3,5])
    return np.vstack([np.roll(row,round(offset)) for row,offset in zip(np.asarray(im),offsets)])


MARBLE = glass_wrap()
SCOURS = [('...++++','+++....'),('....++','..++++','++....'),('..---','---..'),
          ('---...','..---.'),('...+++','++....','....--'),('.....++','..++++.','+++....')]
HORNS = {'dorsal scute','horn heart','overlapping cheek','diamond bevel','forward tine',
         'horn shaft','keel','swept scale','rail shoulder','wing root','cheek rest','lance tip','tip facet'}
DARK = {'coil recess','channel bed','plenum','coil yoke','barrel root','coil throat bevel','bolt'}


def plane(e, side):
    # Reconstruct Blockbench face orientation for continuous model-space brushwork.
    lo,hi = np.array(e['from']),np.array(e['to'])
    corners = np.where(np.array(FACES[side])[:,None] & [1,2,4],hi,lo)
    origin = np.array(e['origin'])
    a,b,c,_ = (corners-origin) @ matrix_zyx(*e['rotation']).T + origin
    u,v = b-a,c-a
    w,h = [max(1,math.floor(PPU*np.linalg.norm(t)+.5)) for t in (u,v)]
    n = studio.unit(np.cross(v,u))
    return a,u,v,n,w,h


def finish(material, pigment, height):
    # Join clipped ends before evaluating the dominant value on a narrow facet.
    codes = pigment.astype(np.uint8)
    relief = np.clip(height,122,134).astype(np.uint8)
    art.cluster(codes,relief)
    steps = art.RECIPES[material].steps
    for _ in range(4):
        values = steps[codes]
        main = np.bincount(values.ravel()).argmax()
        outside = abs(values-main)>1
        if outside.mean() <= .44:
            break
        # Keep the strongest cuts, compress the wider secondary band.
        edge = np.bincount(codes[outside]).argmax()
        codes[codes==edge] = main + np.sign(steps[edge]-main)
        art.cluster(codes,relief)
    tile = art.channels(material,codes,relief)
    if material==GOLD:
        # Sandblasted keratin sits at the matte end of this recipe.
        tile.maps['roughness'] = np.maximum(tile.maps['roughness'],143)
    return tile


def surface(e, side, seed):
    a,u,v,n,w,h = plane(e,side)
    b = art.Brush(w,h,side,seed)
    p = a + b.u[...,None]*u + b.v[...,None]*v
    x,y,z = np.moveaxis(p,2,0)
    name = e['name']
    mat = (GOLD,RUST,IRON,BRASS,GLASS,IRON)[e['color']]
    if name in ('fulgurite','mineral flute'):
        i,j,d = np.moveaxis((p-MAG) @ SLOPE,2,0)
        turn = np.floor(np.arctan2(j,i)*40/(2*math.pi)+4).astype(int)%40
        band = np.clip(np.floor((d-2.64)*4).astype(int),0,30)
        code = MARBLE[band,turn]
        return finish(GLASS,code,125+code)
    if name in ('lance tip','tip facet') or (name=='swept scale' and e['origin'][1]<0 and n[1]<-.35):
        mat = RUST
    # Work along the axis of the facet, including top faces and reverse UVs.
    along = b.u if w>=h else b.v
    across = b.v if w>=h else b.u
    if (u if w>=h else v)[2]<0:
        along = 1-along
    width,height = max(w,h),min(w,h)
    light = n[1]*.64 + n[2]*.17
    tilt = b.rng.uniform(-.23,.23)
    bend = .89-4.3*(across-.36)**2 - .36*along + tilt
    if mat==GOLD:
        horn = name in HORNS
        base = (3.94 if horn else 3.75)+light*.8
        field = base + .83*bend
        if horn:
            # Growth front sweeps across each overlapping segment. Stock grows aft.
            t = 1-along if e['origin'][2]<-20 else along
            root = t*width - (.6+min(height*.56,4)*(1-across)**2)
            field += .35*t
            field -= np.where(root<.68,1.7,np.where(root<1.68,.84,0))
            field += np.where((root>1.68)&(root<2.76),.74,0)
        b.tone[:] = np.rint(field).clip(2,6)
        b.height[:] = np.rint(128+2.6*bend)
        if horn and width>=6:
            b.dab(root<.3, 2, 124)
            b.dab((root<-.38)&(across>.26),7,122)
            b.dab((root>1.55)&(root<2.95),5 if n[1]<.45 else 6,132)
        elif width>11:
            cut = across+.58*(1-along)**2
            b.dab(cut>1.13,2,124)
            b.dab((cut>.98)&(cut<1.06),4,131)
    elif mat==RUST:
        # Hot faces darken from honey and red copper into quenched tips.
        tip = np.clip((z-36)*.75-.95,-.82,2.6)
        b.tone[:] = np.rint(3.74+light+bend+.86*across-tip).clip(1,6)
        b.height[:] = np.rint(127+2.1*bend)
        if name in ('keel','tip facet','lance tip'):
            char = (along+.33*across)
            b.dab((char>.94)&(across>.67),2,124)
    else:
        brass = mat==BRASS
        dark = name in DARK or e['color']==5
        base = 3.96 if brass else (1.53 if dark else 2.63)
        rake = along+.22*across
        b.tone[:] = np.rint(base+light+.58*bend+.32*(rake>.74)).clip(1,5)
        b.height[:] = np.rint(128+1.5*bend)
        if height>=3:
            b.dab((across*height<1)&(rake<.68),5 if brass else (2 if dark else 4),131)
            b.dab((across>.76)&(rake>.83),2 if brass else 1,125)
        if width>=8 and not dark:
            b.dab((across*height<1.2)&(rake>.24)&(rake<.49),6 if brass else 5,133)
        if brass and width>=5:
            b.dab((rake<.29)&(across>.43),7,124)
    # Small groups of wind rake, scuffs and shallow chips, never per-pixel noise.
    for _ in range((w*h+34)//65 if max(w,h)>5 else 0):
        stroke = b.rng.choice(SCOURS)
        if h>w:
            stroke = [''.join(row) for row in zip(*stroke)]
        b.stamp(b.rng.randint(-1,max(0,w-len(stroke[0]))),b.rng.randint(-1,max(0,h-len(stroke))),
                stroke,art.SOFT)
    if mat==GOLD:
        b.tone[b.tone==1] = 2
    if mat==IRON and name in DARK:
        b.tone[:] = b.tone.clip(1,3)
    return finish(mat,b.tone,b.height)


# The thin moving arc has a return stroke and a fork, not a rectangular light bar.
BOLTS = (
    (1,1,2,1,1,0,1,2,2,1,1), (1,2,2,1,0,1,1,2,1,0,1),
    (1,1,0,1,2,2,1,0,0,1,1), (1,0,1,2,1,1,0,0,1,2,1),
    (1,2,1,0,0,1,2,1,1,2,1), (1,2,2,1,0,0,1,1,2,1,1),
    (1,1,2,2,1,0,1,1,0,0,1), (1,0,0,1,2,1,1,0,1,2,1))
ARC_INK = np.array([[0,0,0],[0,0,0],[0,0,0],[15,92,123],[37,172,212],
                    [128,230,249],[228,253,255]],np.uint8)


def arc_face(cold, phase, key, gate):
    name,stage,_ = gate
    w,h = cold.size
    paint = Image.new('L',(w,h),0)
    line = ImageDraw.Draw(paint)
    crest = BOLTS[(phase+stage)%8]
    path = [(round(i*(w-1)/10),round(p*(h-1)/2)) for i,p in enumerate(crest)]
    peak = (6,5,6,4,6,5,4,5)[phase]

    if w>10:
        line.line([path[2],(int(w*.33),h//2),(int(w*.55),h-1),path[7]],fill=4,width=1)
    for i in range(10):
        left,top = path[i]
        right,base = path[i+1]
        step = (left+right)//2
        line.line([(left,top),(step,top),(step,base),(right,base)],
                  fill=peak if i in (1,2,5,6,7) else 4,width=1)

    if 'chamber' in name:
        line.line([(0,2),(6,2),(10,3),(14,3),(18,1),(22,1),(24,2)],fill=5,width=1)
    code = np.asarray(paint).copy()
    if key[1]=='east':
        code = code[:,::-1].copy()
    tile = art.channels(ARC,code,cold.maps['height'].copy())
    tile.maps['emissive'] = ARC_INK[code]
    return tile


def pack(tiles, gates):
    uv = {}
    # The first rows are shared by the animated material's smaller UV canvas.
    for hot, width, start, end in [(True,STRIP[0],0,STRIP[1]),(False,SIZE,STRIP[1],SIZE)]:
        x,y,row = PAD,start+PAD,0
        section = [k for k in tiles if (k in gates)==hot]
        for k in sorted(section,key=lambda k:tiles[k].size[::-1],reverse=True):
            w,h = tiles[k].size
            if x+w+PAD>width:
                x,y,row = PAD,y+row+2*PAD+2,0
            uv[k] = [x,y,x+w,y+h]
            x += w+2*PAD+2
            row = max(row,h)
        assert y+row+PAD<=end, (width,y+row+PAD)
    return uv


def canvas(shape):
    w,h = shape
    return {k:np.full((h,w)+np.shape(val),val,np.uint8) for k,val in
            zip(art.CHANNELS, [(24,26,31,255),(128,128,255),180,0,128,(0,0,0)])}


def blit(dst, tiles, uv):
    for key,tile in tiles.items():
        x,y,u,v = uv[key]
        for k,img in tile.maps.items():
            if k=='emissive':   # Black guard band around every active island.
                dst[k][y:v,x:u] = img
            else:
                pad = [(PAD,PAD)]*2 + [(0,0)]*(img.ndim-2)
                dst[k][y-PAD:v+PAD,x-PAD:u+PAD] = np.pad(img,pad,mode='edge')


def mer(a):
    return np.dstack((a['metallic'],a['emissive'].max(axis=2),a['roughness']))


def save_maps(maps,prefix=''):
    for k,data in dict(maps,mer=mer(maps)).items():
        art.save_channel(TEX/(prefix+k+'.png'),k,data)


def reload_maps(prefix=''):
    return {k:np.array(Image.open(TEX/(prefix+k+'.png'))) for k in art.CHANNELS}


def material(bb, name, files, size, animated=False):
    group = uid(name)
    bb['texture_groups'].append(dict(uuid=group,name=name,is_material=True,material_config={}))
    for channel,file in zip(('color','normal','height','mer'),files):
        path = TEX/file
        src = base64.b64encode(path.read_bytes()).decode()
        arc = animated and channel=='color'
        bb['textures'].append(dict(uuid=uid(file),name=file,id=str(len(bb['textures'])),
            group=group,pbr_channel=channel,path='',internal=True,visible=True,
            width=size[0],height=size[1]*(8 if animated else 1),uv_width=size[0],uv_height=size[1],
            render_mode='emissive' if arc else 'default',fps=10,frame_time=2,
            frame_order_type='loop',frame_interpolate=False,file_format='png',
            source='data:image/png;base64,'+src))


def paint(bb,gates):
    tiles = {(e['uuid'],face):surface(e,face,6*i+j) for i,e in enumerate(bb['elements'])
             for j,face in enumerate(e['faces'])}
    uv = pack(tiles,gates)
    body = canvas((SIZE,SIZE))
    blit(body,tiles,uv)
    save_maps(body,'cold_')
    cold = art.audit_deai_textures(tiles,uvs=uv,atlas=reload_maps('cold_'))
    cold['emissive_pixels'] = int(np.count_nonzero(body['emissive'].any(axis=2)))
    frames,counts = [],[]
    for phase in range(8):
        energized = {key:arc_face(tiles[key],phase,key,gates[key]) for key in gates}
        a = canvas(STRIP)
        blit(a,energized,uv)
        art.audit_deai_textures(energized,uvs={k:uv[k] for k in gates},atlas=a)
        if phase==0:
            peak_tiles = energized
        frames.append(a)
        counts.append(int(a['emissive'].any(axis=2).sum()))
    strip = {k:np.vstack([a[k] for a in frames]) for k in art.CHANNELS}
    save_maps(strip,'rail_arc_')
    tiles.update(peak_tiles)
    blit(body,peak_tiles,uv)
    save_maps(body)
    metrics = art.audit_deai_textures(tiles,uvs=uv,atlas=reload_maps())
    metrics.update(pixel_density=PPU,padding_px=PAD,cold=cold,arc_frame_pixels=counts)
    for e in bb['elements']:
        for face,data in e['faces'].items():
            key = e['uuid'],face
            data.update(uv=uv[key], texture=4 if key in gates else 0)
    bb.update(texture_groups=[],textures=[])
    material(bb,'Rey Dau • Cold', ['cold_'+k+'.png' for k in ('albedo','normal','height','mer')],
             (SIZE,SIZE))
    material(bb,'Fulgurite • 10 fps', ['rail_arc_'+k+'.png' for k in ('albedo','normal','height','mer')],
             STRIP,True)
    MODEL.write_text(json.dumps(bb,separators=(',',':')))
    return metrics


def camera(points, direction, size, roll, margin):
    right, up, gaze = build_camera_basis(np.array(direction,float))
    basis = np.stack((right,-up,gaze),axis=1) @ matrix_zyx(0,0,roll)
    p = points @ basis
    scale = min(size/np.ptp(p[:,:2],axis=0))/margin
    center = (p.min(axis=0)+p.max(axis=0))*.5
    return basis*[scale,scale,1], [size[0]/2,size[1]/2,0]-center*[scale,scale,1]


def backdrop(size):
    w,h = size
    y,x = np.ogrid[:h,:w]
    u,v = x.astype('f')/w,y.astype('f')/h
    pool = np.exp(-4.8*((u-.54)**2+(v-.43)**2))
    sweep = np.exp(-((v+.72*u-.74)/.33)**2)
    return np.uint8([21,26,34]+pool[...,None]*np.float32([51,59,65])
                    +sweep[...,None]*np.float32([16,17,15]))


class Studio:
    def __init__(self):
        self.scene = BBScene(MODEL)
        self.cold = reload_maps('cold_')
        self.strip = reload_maps('rail_arc_')

    def render(self, size, eye, clip='idle_drawn', frame=0, roll=0, margin=1.08,
               bg=None, fixed=None, proof=None):
        t = frame/FPS
        q,p = self.scene.collect_quads(clip,t)
        view = camera(p if fixed is None else fixed,eye,size,roll,margin)
        visible = q
        if fixed is not None:
            # Omit off-screen polygons in the detail cameras, retain their shadows.
            proj = np.array([face[0] for face in q]) @ view[0] + view[1]
            inside = ((proj[:,:,:2].max(axis=1)>0)&(proj[:,:,:2].min(axis=1)<size)).all(axis=1)
            visible = [face for face,draw in zip(q,inside) if draw]
        mask,hits = studio.raster(visible,view,*size)
        phase = int((t+(1 if clip=='recoil_fire' else 0))*10)%8
        a,b = phase*STRIP[1],(phase+1)*STRIP[1]
        maps = {k:v.copy() for k,v in self.cold.items()}
        for k,img in maps.items():
            img[:STRIP[1],:STRIP[0]] = self.strip[k][a:b]
        x,y = hits[:,3:5].astype(int).T
        glow = maps['emissive'][y,x].any(axis=1)
        if clip not in ('rail_charge_expanded','recoil_fire'):
            assert not glow.any(), (clip,frame,int(glow.sum()))
        if bg is None:
            rgb = backdrop(size)
        else:
            rgb = np.full((size[1],size[0],3),bg,np.uint8)
        if proof:
            values = maps[proof][y,x]
            if proof=='height':
                values = (128+(values.astype(int)-128)*13).clip(0,255)
            rgb[mask] = values[:,:3] if values.ndim==2 else values[:,None]
        else:
            rows,cols = np.nonzero(mask)
            for part in np.array_split(np.arange(len(hits)),1+len(hits)//320000):
                rgb[rows[part],cols[part]] = self.light(q,hits[part],view,maps,bg)
        return Image.fromarray(rgb)

    @staticmethod
    def light(q,hits,view,maps,bg):
        x,y = hits[:,3:5].astype(int).T
        c,em = studio.shade(q,hits,view[0][:,2],maps,np.array([0,0,1e6]))
        # A broad softbox keeps grazing microfacet highlights in the local
        # pigment range. Only the electrical discharge can reach white.
        base = (maps['albedo'][y,x,:3]/255.)**2.2
        knee = base*np.array([1.06,.98,.82])+.014
        high = np.maximum(c-1.55*em-knee,0)
        c = (np.minimum(c-1.55*em,knee)+.46*knee*high/(high+.46*knee))*[1.04,.94,.81]
        if bg is None:
            # Two opposing grazing flags and a soft overhead fill. No bloom.
            pos,geo = hits[:,:3],hits[:,11:14]
            sky = studio.visibility(q,pos,geo,studio.unit(np.array([-.18,1,-.25])))
            side = studio.visibility(q,pos,geo,studio.unit(np.array([-.8,.28,-.72])))
            c *= .61+.25*sky+.19*side
            c += side*base**.68*(1-np.abs(geo@view[0][:,2:3]).clip(0,1))**3*[.26,.33,.45]
        c += em*1.45
        upper = np.maximum(c-.69,0)
        c = np.minimum(c,.69)+.31*upper/(upper+.31)
        return np.uint8(np.rint(255*np.where(c<=.0031308,12.92*c,1.055*c**(1/2.4)-.055)))


def hero(s):
    photo = s.render((4320,2430),[-1,.73,.17],'rail_charge_expanded',20,28.8,1.074)
    photo.resize((3200,1800),Image.Resampling.LANCZOS).save(OUT/'pbr_hero.png')


PAPER = (239,240,235)
INK = (24,32,43)
GILT = (232,186,111)
RULE = (171,179,183)


def font(size, index=2):
    path = Path('/System/Library/Fonts/Avenir Next.ttc')
    if path.exists():
        return ImageFont.truetype(str(path),size,index=index)
    return ImageFont.truetype('DejaVuSans-Bold.ttf',size)


def title(width,height,caption,sub):
    sheet = Image.new('RGB',(width,height),PAPER)
    pen = ImageDraw.Draw(sheet)
    pen.rectangle((0,0,width,163),fill=INK)
    pen.text((50,79),'35',fill=GILT,font=font(79,0),anchor='lm')
    pen.text((180,79),'Szelatya Clairgun',fill=PAPER,font=font(75),anchor='lm')
    pen.text((width-55,56),caption,fill=GILT,font=font(39,0),anchor='rm')
    pen.text((width-55,113),sub,fill=PAPER,font=font(32,5),anchor='rm')
    return sheet,pen


def showcase(s):
    info = f'W2     •     {len(s.scene.elements)} cubes     /     {len(s.scene.groups)} bones'
    sheet,pen = title(4320,3504,'REY DAU    /    LIGHT BOWGUN',info)
    def panel(x,y,w,h,tag,caption,eye,clip='idle_drawn',frame=0,roll=0,dark=False,fixed=None):
        photo = s.render((w,h if dark else h-79),eye,clip,frame,roll,1.078,
                         None if dark else PAPER,fixed)
        sheet.paste(photo,(x,y if dark else y+79))
        pen.text((x+42,y+52),tag,fill=GILT if dark else '#975722',font=font(34,0),anchor='lm')
        pen.text((x+132,y+52),caption,fill=PAPER if dark else INK,font=font(38),anchor='lm')

    panel(0,164,2160,1160,'01','Drawn    /    Cold',[-1,.17,.34],roll=26,dark=True)
    panel(2160,164,2160,1160,'02','Charge    /    Rail wings open',[1,.9,.7],
          'rail_charge_expanded',20,-3,True)
    panel(0,1324,2160,805,'−X','Broadside',[-1,0,0])
    panel(2160,1324,2160,805,'+X','Broadside',[1,0,0])
    panel(0,2129,2160,379,'+Y','Top plan',[0,1,0],roll=90)
    panel(0,2508,2160,996,'03','Reload    /    45° ejection',[-1,.1,.18],'reload_canister',14)
    panel(2160,2129,540,1375,'+Z','Muzzle',[0,0,1])
    panel(2700,2129,540,1375,'−Z','Stock',[0,0,-1])
    panel(3240,2129,1080,685,'04','Recoil    /    Second shot',[-1,.33,-.55],'recoil_fire',6)
    panel(3240,2814,1080,690,'05','Stowed    /    Rear ¾',[1,.14,-.58],'stowed_compact',0)
    for line in [(2160,164,2160,3504),(0,1324,4320,1324),(0,2129,4320,2129),
                 (0,2508,2160,2508),(2700,2129,2700,3504),(3240,2129,3240,3504),
                 (3240,2814,4320,2814)]:
        pen.line(line,fill=RULE,width=2)
    sheet.save(OUT/'showcase_sheet.png')


def channels_sheet(s):
    sheet,pen = title(3600,2484,'PBR    /    SIX CHANNELS','4 px per BB     •     OpenGL normals     •     2 px padding')
    labels = ['Albedo','Normal   /   +Y','Roughness','Metallic','Height   /   13× contrast','Emission   /   Peak']
    for i,(label,k) in enumerate(zip(labels,art.CHANNELS)):
        x,y = i%2*1800,164+i//2*698
        bg = (32,43,54) if i!=5 else (10,16,23)
        im = s.render((1800,698),[-1,.84,.16],'rail_charge_expanded',20,6,1.064,bg,proof=k)
        sheet.paste(im,(x,y))
        pen.text((x+42,y+44),f'0{i+1}',fill=GILT,font=font(32,0),anchor='lm')
        pen.text((x+120,y+44),label,fill=PAPER,font=font(36),anchor='lm')
        pen.line((x,y,x+1800,y),fill='#536372',width=2)
    pen.line((1800,164,1800,2258),fill='#536372',width=2)
    pen.rectangle((0,2258,3600,2484),fill=INK)
    pen.text((45,2310),'Inner wing discharge    /    8 frames at 10 fps',font=font(35),fill=GILT,anchor='lm')
    key = next(e for e in s.scene.elements.values() if e['name']=='induction slot'
               and e['origin'][0]<0 and e['origin'][1]<0)
    x,y,u,v = key['faces']['east']['uv']
    for f in range(8):
        sample = s.strip['emissive'][y+64*f:v+64*f,x:u][:,::-1]
        detail = Image.fromarray(sample).resize(((u-x)*11,(v-y)*11),Image.Resampling.NEAREST)
        sheet.paste(detail,(43+f*442,2360))
        pen.text((43+f*442,2437),f'{f/10:.1f} s',font=font(27,5),fill=PAPER,anchor='lm')
    sheet.save(OUT/'pbr_channels_sheet.png')


def motion(s):
    sheet,pen = title(3840,2364,'MECHANISM    /    24 FPS','Frame numbers restart for each clip')
    rows = [
        ('rail_charge_expanded',[-1,1.16,.23],[(0,'Cold'),(8,'Vents open'),(13,'Wings lock'),(20,'Peak charge')]),
        ('recoil_fire',[-1,.4,-.3],[(1,'First kick'),(4,'Return'),(6,'Second kick'),(14,'Quench')]),
        ('reload_canister',[-1,.04,.08],[(3,'Release'),(7,'Extract'),(15,'Swap'),(26,'Latch')]),
        ('stow',[1,.15,-.5],[(0,'Ready'),(6,'Stock retracts'),(10,'Back carry'),(16,'Stowed')])]
    for row,(clip,eye,shots) in enumerate(rows):
        fixed = np.vstack([s.scene.collect_quads(clip,f/FPS)[1] for f,_ in shots])
        if clip=='reload_canister':
            fixed = np.array([[0,-20,-15],[0,-.32,25]])
        for col,(frame,caption) in enumerate(shots):
            x,y = 960*col,164+550*row
            bg = (221,228,227) if row%2==0 else PAPER
            im = s.render((960,474),eye,clip,frame,margin=1.085,bg=bg,fixed=fixed)
            pen.rectangle((x,y,x+959,y+76),fill=bg)
            sheet.paste(im,(x,y+76))
            pen.text((x+36,y+48),f'F{frame:02}',font=font(30,0),fill='#95561C',anchor='lm')
            pen.text((x+136,y+48),caption,font=font(36),fill=INK,anchor='lm')
            if col:
                pen.line((x,y,x,y+550),fill=RULE,width=2)
    sheet.save(OUT/'morph_strip.png')


def measure(s, metrics, gates):
    scene = s.scene
    elements = scene.elements
    dims = np.array([np.subtract(e['to'],e['from']) for e in elements.values()])
    stats = [v for v in metrics['materials'].values() if 'quiet_pct' in v]
    metrics.update(cubes=len(elements),meshes=sum(e['type']=='mesh' for e in scene.bb['elements']),
                   bones=len(scene.groups),min_cube_edge_bb=round(float(dims.min()),5),
                   weighted_quiet_pct=round(sum(v['quiet_pct']*v['texels'] for v in stats)/
                                            sum(v['texels'] for v in stats),3),
                   min_face_quiet_pct=min(v['min_face_quiet_pct'] for v in stats))
    assert metrics['min_face_quiet_pct']>=55
    # Compare the stored UV bounds to the emission planes, including every unused gutter.
    allowed = np.zeros((SIZE,SIZE), bool)
    for key,face in gates:
        data = elements[key]['faces'][face]
        assert data['texture']==4
        x,y,u,v = data['uv']
        allowed[y:v,x:u] = True
    leaks = {}
    for prefix in ('cold_','','rail_arc_'):
        a = reload_maps(prefix)
        mask = allowed if prefix!='rail_arc_' else np.tile(allowed[:STRIP[1],:STRIP[0]],(8,1))
        if prefix=='cold_':
            mask = np.zeros_like(allowed)
        leaks[prefix or 'peak'] = int(a['emissive'][~mask].any(axis=1).sum())
        packed = np.asarray(Image.open(TEX/(prefix+'mer.png')))
        assert np.array_equal(mer(a),packed)
        for k,img in dict(a,mer=packed).items():
            assert art.pixel_defects(img,k)==(0,0), (prefix,k)
    assert sum(leaks.values())==0

    # Check the four luminous corners in the local space of their opaque seats.
    # At rest the seat and insert inherit exactly the same parent transform.
    inset = []
    for key,face in gates:
        e = elements[key]
        a,u,v,*_ = plane(e,face)
        host = {'induction slot':'channel bed','coil core':'coil recess','coil throat':'bolt'}[e['name']]
        bed = min((c for c in elements.values() if c['name']==host),
                  key=lambda c:np.linalg.norm(np.subtract(c['origin'],e['origin'])))
        corners = np.array([a,a+u,a+v,a+u+v])
        local = (corners-bed['origin']) @ matrix_zyx(*bed['rotation'])
        inset.append(float((np.subtract(bed['to'],bed['from'])/2-abs(local)).min()))
    assert min(inset)>0
    gate_names = {g for g,_,_ in gates.values()}
    active = [n for n,tracks in scene.clips.items() if gate_names.intersection(tracks)]
    assert active==['rail_charge_expanded','recoil_fire']
    metrics['power'] = dict(energized_faces=len(gates),frames=8,fps=10,
        active_clips=active,peak_atlas_frame=0,min_cold_face_inset_bb=round(min(inset),6),
        cold_visible_emissive_pixels={n:0 for n in scene.clips if n not in active},
        non_coil_emissive_pixels=sum(leaks.values()),emission_checks=leaks,
        all_frames_and_mer_checked=True)

    lengths = {c['name']:c['length'] for c in scene.bb['animations']}
    sequence = list(lengths)
    endpoints = {n:(scene.collect_quads(n,0)[1],scene.collect_quads(n,t)[1]) for n,t in lengths.items()}
    def difference(a,b):
        return float(np.max(np.abs(endpoints[a][1]-endpoints[b][0])))
    joins = {f'{a} -> {b}':difference(a,b) for a,b in zip(sequence,sequence[1:]+sequence[:1])}
    loops = {n:difference(n,n) for n in ('idle_drawn','stowed_compact','reload_canister')}
    tracks = [ch for anim in scene.clips.values() for tr in anim.values() for ch in tr]
    assert not tracks.count('scale') and max([*joins.values(),*loops.values()])<=1e-6
    offsets = scene.collect_quads('reload_canister',14/FPS)[1]-endpoints['reload_canister'][0]
    travel = offsets[np.argmax(np.linalg.norm(offsets,axis=1))]
    assert np.allclose(travel,AXIS*7.9)
    metrics['animation'] = dict(fps=FPS,scale_tracks=tracks.count('scale'),
        duration_frames={k:round(t*FPS) for k,t in lengths.items()},
        joins_bb=joins,loops_bb=loops,max_join_bb=max(joins.values()),max_loop_bb=max(loops.values()),
        canister_delta_bb=vec(travel),canister_angle_deg=45,shots=[1,6])
    (OUT/'deai_metrics.json').write_text(json.dumps(metrics,indent=2)+'\n')
    return metrics


def manifest(bb,metrics):
    import hashlib
    data = dict(id='35',folder=ROOT.name,name_en='Szelatya Clairgun (Rey Dau Railgun LBG)',
        name_zh='煌雷龙电磁轨道轻弩',monster='Rey Dau',weapon_class='Light Bowgun',family='Wave_C_Wilds',
        version='v3',status='completed',stage='W2',w1_blind_audit_score=9.7,blind_audit_score=None,
        cubes=metrics['cubes'],meshes=metrics['meshes'],bones=metrics['bones'],
        bbmodel=str(MODEL.relative_to(ROOT)),bbmodel_sha256=hashlib.sha256(MODEL.read_bytes()).hexdigest(),
        variant_elements=[],variant_bbmodels=[],animations=[a['name'] for a in bb['animations']],
        fps=FPS,resolution=bb['resolution'],pixel_density=PPU,texture_channels=art.CHANNELS,
        textures={'cold':'Textures/cold_{channel}.png','peak':'Textures/{channel}.png',
                  'flipbook':'Textures/rail_arc_{channel}.png','frame_size':STRIP,'frames':8,'fps':10},
        previews=['Preview/'+k+'.png' for k in ('pbr_hero','showcase_sheet','morph_strip','pbr_channels_sheet')],
        metrics='Preview/deai_metrics.json',source='Source/build_reydau_lbg_v3.py',
        live_blockbench_validated=False)
    (ROOT/'weapon.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')


if __name__=='__main__':
    TEX.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    project, emitters = rig()
    audit = paint(project,emitters)
    stage = Studio()
    measure(stage,audit,emitters)
    print('Audited',audit['faces'],'faces, minimum quiet area',audit['min_face_quiet_pct'],'%',flush=True)
    for render in (hero,showcase,motion,channels_sheet):
        render(stage)
        print('Rendered',render.__name__,flush=True)
    manifest(project,audit)
