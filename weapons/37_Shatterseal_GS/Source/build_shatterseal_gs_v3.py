#!/usr/bin/python3
"""Shatterseal • W2 v3.1. Build from the approved W1 project with NumPy and Pillow."""
import base64
import io
import json
import math
import sys
import uuid
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = ROOT.parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(REPO_ROOT / 'tools'))
import deai_mc_tex as art
import preview_bbmodel_fast as bb
import preview_pbr as studio

SRC = ROOT/'Model/Shatterseal_GS_W1.bbmodel'
MODEL = ROOT/'Model/Shatterseal_GS.bbmodel'
TEX, OUT = ROOT/'Textures', ROOT/'Preview'
SIZE, CELL, PAD, PPU, FPS = 768, 64, 2, 4, 24
MIRROR, RIFT = 'shatterseal_mirror_prism', 'shatterseal_rift_glow'
GOLD, TRIM, IVORY = 'tarnished_gold', 'brass', 'alabaster_bone'
IDLE, CHARGE, TCS, BACK, LOOP = ('idle_shattered', 'charge_lv1_to_lv3',
    'tcs_sealed_monolith', 'sheathed_back', 'shattering_reflection_loop')
ZERO = np.zeros(3)
ATLAS_CHANNELS = (*art.CHANNELS, 'transmission')
# Each row maps the seven painted values from shade to light. The optical
# class follows the original brush stroke, even where two strokes share RGB.
CLEAR, SLASH, ETCH = range(3)
GLASS = ('clear', 'reflection', 'frost')
ALPHA = np.array([[145,131,117,105,95,99,109],
                  [175,175,184,191,199,207,215],
                  [205,210,217,224,231,238,245]], np.uint8)
TRANSMISSION = np.array([[215,221,227,234,242,239,231],
                         [208,203,197,190,182,175,166],
                         [155,146,137,129,121,113,105]], np.uint8)
ROUGHNESS = np.array([[40,36,32,28,24,20,16],
                      [38,34,30,26,22,18,17],
                      [72,79,87,95,103,111,118]], np.uint8)
# Specific material finishes for this weapon. The quiet test works on
# seven value steps. Prism accents share the step of their silver backing.
art.RECIPES[MIRROR] = art.Recipe(
    '354359 4e5860 697d92 899fb3 abc0d2 d0e1ed f7fdff '
    '566678 78889e 95abc2 bfcfdf e2eef5 b7e2ea c9c4e7 ead3d8 '
    'efe7ce 8187a5 93becd 54697c 48546b b1c8e0',
    (16,118), (0,26), 78, (1,2,3,4,5,5,4,5,5,3,4,1,1,4))
art.RECIPES[GOLD] = art.Recipe('4a2918 604026 815829 a57334 bf9046 d5a359 dcb471 64422a',
                                 (65,86), (220,239), 55, (1,))
art.RECIPES[TRIM] = art.Recipe('512c1e 714223 95612e b1823f d5a752 edc872 fff0b5 f4d991',
                                 (62,84), (222,239), 45, (5,))
art.RECIPES[IVORY] = art.Recipe('797991 9797a8 b8b9c3 d2d1cf e6e2d5 f4ebd9 fff9ed',
                                 (128,158), (0,0), 58)
art.RECIPES[RIFT] = art.Recipe('474d89 6665b1 a794ea 67b8ea 69dcff a7f6ff eceaff',
                                (36,60), (218,238), 100)


def uid(s):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'shatterseal/v3/'+s))


def vector(a):
    return np.round(a, 7).tolist()


def save_json(path, value, indent=2):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=indent)+'\n', encoding='utf8')


def kind(e):
    return e['name'].rsplit('_', 1)[0]


def outliner(nodes):
    for n in nodes:
        if isinstance(n, dict):
            yield n
            yield from outliner(n['children'])


def inlay(project):
    # Replace buried edge fillers by deepening each paired bevel inward.
    # Neither the two polished planes nor the cutting lands move.
    elements = project['elements']
    discard = set()
    # Butt the square glazing margins where W1 had same-colour laps.
    starts = {2:6.95, 3:10.15, 4:19.68, 5:22.45, 15:30.25, 23:5.75}
    turns = {'collar','porcelain','grip_stop','ferrule','pommel_bowl','crown'}
    for e in elements:
        k = kind(e)
        i = int(e['name'].rsplit('_',1)[1])
        if k=='mirror':
            if i in starts:
                e['to'][1] = -starts[i]
            if i==49:
                e['to'][0]=3.75
            if i==68:
                e['from'][0]=-2.63
            if i==98:
                e['to'][0]=1.41
            e['origin']=vector(np.add(e['from'],e['to'])/2)
        # Slightly crown overlapping returns of the carving. Adjacent
        # facets catch light at different depths without coplanar shimmer.
        if e['color'] in (2,3) and abs(e['rotation'][2])>0:
            lift=.004*(i%9)
            e['from'][2]-=lift
            e['to'][2]+=lift
        if k in turns:
            lift=.003*(i%4)
            e['from'][1]-=lift
            e['to'][1]+=lift
        if k == 'tip_heart' or (k == 'heart' and e['color'] == 1):
            discard.add(e['uuid'])
        # Carve the hidden fracture lips a few thousandths below the flats.
        # The principal lands meet at precisely z = ±1. This gives the painted
        # facets a fixed depth order where their chisel cuts run under a pane.
        if k=='cleave':
            relief=.001+.00017*i
            e['from'][2]+=relief
            e['to'][2]-=relief
        if k=='quillon':
            e['from'][2],e['to'][2]=-1.37,1.37
        if k in ('square_grind','honed_edge'):
            d = .54 if k == 'square_grind' else (.60 if e['origin'][0] > 0 else .36)
            shift = math.copysign((d-.36)/2, e['origin'][2])
            c = np.array(e['origin']) - shift*bb.matrix_zyx(*e['rotation'])[:,2]
            r = np.subtract(e['to'],e['from'])/2
            r[2] = d/2
            e.update({'origin':vector(c),'from':vector(c-r),'to':vector(c+r)})
    elements[:] = [e for e in elements if e['uuid'] not in discard]
    nodes = {n['uuid']:n for n in outliner(project['outliner'])}
    for node in nodes.values():
        node['children'][:] = [p for p in node['children'] if isinstance(p,dict) or p not in discard]
    keys = {g['name']:g['uuid'] for g in project['groups']}
    A = 'cluster_1_core_anchor'
    # Each pin stays entirely inside its host pane until the catch. Its only
    # luminous face follows a specific stroke in the impact painting below.
    seats = [
        (A, 'left', [((-.14, 8.94), (.55, 9.29), .42),
                     ((-.56, 8.24), (-2.31, 6.35), .32),
                     ((-.46, 9.80), (-2.57, 10.12), .32),
                     ((-.23, 10.54), (-1.53, 12.67), .32)]),
        ('crown_lancet', 'crown', [((1.38, 8.40), (1.65, 6.83), .32)]),
        ('radial_fan', 'right', [((1.92, 9.28), (3.83, 8.38), .32)]),
        ('inner_lancet','lower', [((1.17, 10.43), (1.53, 12.67), .32)])]
    lit = {}
    for host, name, spans in seats:
        for side, sign in [('south',1),('north',-1)]:
            label = 'rift_'+name+'_'+side
            x,y = spans[0][0]
            branch = dict(name=label,uuid=uid(label),origin=[x,-y,sign*.52],
                          rotation=[0,0,0],visibility=True,export=True,color=5)
            project['groups'].append(branch)
            children = []
            nodes[keys[host]]['children'].append(dict(uuid=uid(label),children=children))
            lit[label] = sign
            for (x,y),(u,v),w in spans:
                center = np.array([(x+u)/2,-(y+v)/2,sign*.52])
                half = np.array([w, math.hypot(u-x,v-y), .32])/2
                tag = f'inner_rift_{len(elements)+1:03}'
                pitch=math.degrees(math.atan2(.022,math.hypot(u-x,v-y)))
                angles = [sign*pitch,sign*(4 if w<.4 else -3.6),math.degrees(math.atan2(u-x,v-y))]
                e = dict(type='cube',name=tag,uuid=uid(tag),origin=vector(center),
                         rotation=vector(angles),faces={f:{} for f in bb.FACES},color=5,
                         shade=True,visibility=True,export=True,box_uv=False,autouv=0,
                         # Draw last against the glass depth buffer. Buried
                         # luminous faces must fail the depth test even at idle.
                         render_order='in_front')
                e.update({'from':vector(center-half),'to':vector(center+half)})
                elements.append(e)
                children.append(e['uuid'])
    return lit


def paint_mirror(back=False):
    """World-space pixel card, 48 by 182. Coordinates run from guard to tip."""
    card = Image.new('L',(48,182),3)
    relief = Image.new('L',card.size,129)
    optical = Image.new('L',card.size,CLEAR)
    coat = ImageDraw.Draw(optical)
    ink, carve = ImageDraw.Draw(card), ImageDraw.Draw(relief)
    def facet(pigment, points, layer=CLEAR):
        ink.polygon(points,fill=pigment)
        coat.polygon(points,fill=layer)
    # Large reflection planes. Hard stroke boundaries and gaps carry the
    # motion of the reflected silver, while the physical glass stays flat.
    facet(7,[(0,0),(48,0),(48,30),(27,46),(0,57)])
    facet(19,[(0,0),(47,0),(20,19),(0,24)])
    facet(0,[(0,0),(48,0),(48,5),(26,3),(20,6),(0,11)])
    facet(2,[(0,43),(30,28),(48,17),(48,25),(12,47),(0,51)])
    facet(8,[(0,58),(32,43),(48,29),(48,38),(14,65),(0,70)])
    facet(9,[(0,84),(48,52),(48,82),(0,118)])
    facet(4,[(0,105),(48,69),(48,154),(0,164)])
    facet(10,[(0,137),(48,99),(48,181),(0,181)])
    facet(5,[(0,166),(48,132),(48,181),(0,181)])
    # Each face has a separate horizon. Both share the same physical scar.
    delta = -9 if back else 0
    def glass(c, *pts):
        # The broad pale fields below the horizon are clear panes too.
        slash = c in (6,12,13,14,15,17,20) or (c in (4,5,10,11) and pts[0][1]<100)
        facet(c, [(x,y+delta) for x,y in pts], SLASH if slash else CLEAR)
    glass(2,(2,31),(2,23),(29,9),(42,5),(20,17))
    glass(3,(12,25),(25,17),(47,6),(48,9),(24,20))
    glass(10,(35,14),(48,5),(48,8))
    glass(4,(1,29),(1,25),(17,17))
    glass(17,(2,59),(22,49),(4,61))
    glass(4,(0,70),(20,57),(48,42),(48,49),(24,62),(0,77))
    glass(11,(0,76),(0,73),(21,62),(16,66))
    glass(20,(0,96),(48,62),(48,67),(32,78),(14,87))
    glass(5,(7,91),(25,76),(48,59),(48,64),(32,75))
    glass(2,(2,98),(23,84),(29,83),(48,71),(48,79),(12,103),(0,109))
    glass(8,(1,111),(48,79),(48,84),(15,105))
    glass(5,(1,124),(17,110),(47,89),(48,117),(24,133),(0,154))
    glass(11,(0,130),(48,94),(48,110),(22,130),(14,135),(0,146))
    glass(6,(0,137),(0,132),(17,118),(48,96),(48,106),(25,122),(22,122))
    glass(6,(1,145),(15,132),(40,114),(27,126),(16,133))
    glass(9,(0,154),(13,143),(45,121),(48,127),(28,139),(6,156))
    glass(11,(4,171),(27,153),(47,141),(48,164),(1,181))
    glass(6,(10,177),(38,155),(48,151),(48,160),(34,166))
    glass(6,(0,173),(3,168),(16,161),(41,141),(33,150))
    glass(4,(17,181),(34,172),(48,160),(48,169),(33,177))
    # Short dispersed colors at a few turned edges of the reflection.
    for x,y,dx,dy in [(2,124,15,-12),(29,82,14,-10),(25,159,18,-13),(5,67,9,-6)]:
        for j,c in enumerate((13,12,14,15)):
            start = j*2
            glass(c,(x+start,y+j-start*.75),(x+dx,y+dy+j),(x+dx-4,y+dy+j+4),
                  (x+start,y+j+1-start*.75))
    # A stepped one-pixel hairline must stay four-connected. Set the
    # cut and its bright reflected lip independently.
    def stroke(points, code, depth, offset=(0,0)):
        pts = [(x+offset[0],y+offset[1]) for x,y in points]
        for (x,y),(u,v) in zip(pts,pts[1:]):
            n = max(abs(u-x),abs(v-y))
            last = (x,y)
            for i in range(1,n+1):
                pt = (round(x+(u-x)*i/n),round(y+(v-y)*i/n))
                path = [last,(pt[0],last[1]),pt]
                ink.line(path,fill=code)
                carve.line(path,fill=depth)
                coat.line(path,fill=ETCH)
                last = pt
    rays = [
        [(25,34),(21,30),(14,24),(11,19),(3,11)],
        [(26,34),(25,27),(23,22),(24,15),(21,10),(20,3)],
        [(29,34),(30,26),(29,20),(33,13),(33,4)],
        [(31,34),(36,29),(39,29),(46,21)],
        [(31,37),(39,33),(43,33),(47,30)],
        [(31,40),(34,43),(39,48),(42,55),(47,59)],
        [(29,42),(30,50),(34,58),(33,68),(37,74),(39,89)],
        [(26,43),(22,50),(18,58),(16,67),(14,69),(11,81)],
        [(22,39),(14,40),(7,45),(1,48)],
        [(22,36),(13,34),(6,30),(0,29)]]
    for i,p in enumerate(rays):
        stroke(p,6 if i in (1,2,5,7,8) else 10,124)
        stroke(p[:3],0,119,(-1,0) if i in (1,2,6,7) else (0,1))
    for p in [[(7,45),(6,51),(2,57)],[(22,50),(26,54),(26,61)],
              [(39,48),(43,49),(47,46)],[(25,27),(20,28),(17,26)],
              [(30,26),(34,29),(36,29)],[(22,50),(15,50),(12,47)],
              [(34,58),(40,61),(46,68)],[(11,81),(12,85),(8,92),(5,105)],
              [(37,74),(33,78),(30,85)]]:
        stroke(p,4,126)
    for p in [[(17,58),(15,65),(10,70)],[(35,66),(43,81),(47,93)],
              [(39,89),(37,98),(39,104),(39,114)],[(12,85),(18,97),(17,106)],
              [(5,105),(8,116),(5,124)],[(32,153),(29,163),(30,170),(25,181)],
              [(43,129),(41,138),(42,143)],[(4,150),(6,156),(4,165)]]:
        stroke(p,10 if p[0][1]>120 else 8,126)
    # Fractured bowl, lifted rim and missing silver at the centre.
    for c,z,p in [
        (0,120,[(20,36),(23,32),(27,33),(30,31),(34,36),(33,41),(29,45),(23,44),(20,41)]),
        (5,134,[(20,37),(23,32),(27,33),(25,35),(23,35),(22,40),(21,42)]),
        (6,135,[(28,34),(30,32),(34,36),(32,36)]),
        (17,123,[(22,37),(26,34),(30,35),(32,40),(27,44),(23,41)]),
        (0,118,[(23,37),(25,35),(29,35),(32,38),(30,42),(26,43),(23,40)]),
        (1,119,[(25,36),(30,37),(28,39),(25,40)]),
        (12,132,[(28,43),(33,39),(32,42),(30,44)]),
        (6,136,[(22,40),(26,43),(26,44),(23,43)]),
        (5,129,[(24,36),(25,35),(27,35),(25,37)])]:
        facet(c,p,ETCH)
        carve.polygon(p,fill=z)
    return np.asarray(card), np.asarray(relief), np.asarray(optical)


CARDS = [paint_mirror(), paint_mirror(True)]


def face_paint(e, side, w, h):
    k, tone = kind(e), e['color']
    b = art.Brush(w,h,side,0)
    u,v = b.u,b.v
    front = side in ('south','north')
    if k == 'inner_rift' and side == ('south' if e['origin'][2]>0 else 'north'):
        return RIFT,b
    if k in ('mirror','cleave') and front:
        # Sample using the physical centres and the actual Blockbench winding.
        i = bb.FACES[side]
        corners = np.array([[e['to' if n & (1<<j) else 'from'][j] for j in range(3)] for n in i])
        c = np.array(e['origin'])
        p = c + (corners-c)@bb.matrix_zyx(*e['rotation']).T
        point = p[0]+u[...,None]*(p[1]-p[0])+v[...,None]*(p[2]-p[0])
        x = np.floor((point[...,0]+6)*4).astype(int).clip(0,47)
        y = np.floor(-point[...,1]*4).astype(int).clip(0,181)
        index, depth, layer = CARDS[side=='north']
        b.tone[:],b.height[:] = index[y,x],depth[y,x]
        b.optics = layer[y,x]
        return MIRROR,b
    if k == 'porcelain':
        b.volume(4.3-2.3*(u-.43)**2,1.5-6*(u-.5)**2)
        if h>5:
            b.dab((b.y==0)|(b.y==h-1),2,124)
            b.dab((b.y==1)|(b.y==h-2),3,127)
            b.dab((u<.48)&(v>.23)&(v<.7),5,131)
        b.tone[b.tone>5] = 5
        return IVORY,b
    # Work along the long axis of each chased return. This also treats the
    # narrow scroll segments with only two or three pixels across the ridge.
    along,cross = (u,v) if w>=h else (v,u)
    length, gauge = max(w,h), min(w,h)
    if tone in (2,3):
        accent = k in ('crown','boss_glint','drop','stud','petal','crown_ridge','flute',
                       'vein','twist','furl','ogee','cornice','collar_ridge','lip','terminal')
        mat = TRIM if accent or tone==3 else GOLD
        b.volume(3.25 + .68*(along<.53) - .54*along, 2-5*(cross-.38)**2)
        if gauge>=2:
            b.dab(cross<.99/gauge, 5 if mat==GOLD else 6,133)
            if gauge>=3:
                b.dab(cross>1-1/gauge,1 if mat==GOLD else 2,124)
            if length>=6:
                b.dab((along>.70)&(cross<1/gauge),4,131)
        if gauge>=4 and length>=6:
            b.dab((cross>.35)&(cross<.69)&(along>.57),2,125)
            b.dab((cross>.5)&(along<.19),1,122)
        if k in ('lintel','step','socket','sweep','outer_curl','crest','bud','rail','tail','lobe'):
            # Burnished C-scrolls with a dark return and a short light lip.
            if gauge>=4 and length>=7:
                long = b.x if w>=h else b.y
                lane = b.y if w>=h else b.x
                def cut(a,c,count,shade,z):
                    b.dab((long>=a)&(long<a+count)&(lane==c),shade,z)
                a = 0
                while a<length-3:
                    cut(a,2,2,1,121)
                    cut(a+1,1,3,0,119)
                    cut(a+2,0,3,6,135)
                    cut(a+3,2,2,2,124)
                    cut(a+5,2,2,5,133)
                    cut(a+6,1,2,1,122)
                    a+=9
            elif length>=5:
                b.dab((along<.32)&(cross>.53),1,121)
        return mat,b
    # Frosted edge lands, fractured undersides and split wedge facets.
    b.optics = np.full_like(b.tone, ETCH)
    beveled = k in ('honed_edge','square_grind','land','tip_land') and (
        front or (k=='land' and side in ('west','east')) or side=='down')
    if beveled:
        b.dab(u>=0,5,131)
        b.dab((cross<.31),6,134)
        b.dab(cross>.73,2,125)
        b.dab((cross>.38)&(cross<.74),4,129)
        if length>=9:
            b.dab((along+cross*.29<.42)&(cross>.36),7,126)
            b.dab((along+cross*.29<.28)&(cross>.36),1,124)
            b.dab((along+cross*.22>.63)&(along+cross*.22<.81)&(cross>.32),12,131)
    elif k in ('fault','quicksilver') and front:
        frosted = k=='quicksilver' or e['faces'][side]['uv'][0]==17
        b.dab(u>=0,17 if frosted else 1,122)
        b.dab(along<.31,12 if frosted else 7,126)
        b.dab((cross<.30)&(along<.68),6 if frosted else 9,132)
        b.dab(along>.78,4 if frosted else 2,128)
    else:
        b.dab(u>=0,1,125)
        b.dab((cross<.39)&(along>.31),7,127)
        if gauge>=3:
            b.dab(cross>.78,0,122)
            b.dab(cross<.18,3,132)
        if length>=8:
            b.dab((cross<.21)&(along<.47),17,132)
            b.dab((cross<.23)&(along>.72),16,130)
            b.dab((cross<.16)&(along>.78),13,131)
    return MIRROR,b


def finish(name,b):
    codes, height = b.tone,b.height
    recipe = art.RECIPES[name]
    # On a small return, shorten the least extensive strokes first to give
    # the dominant value its quiet area. Keep the carved relief underneath.
    art.cluster(codes,height)
    for step in range(7):
        values = recipe.steps[codes]
        anchor = np.bincount(values.ravel()).argmax()
        if (abs(values-anchor)<=1).mean()>=.55:
            break
        remote = codes[abs(values-anchor)>1]
        count = np.bincount(remote)
        weak = np.where(count>0,count,codes.size+1).argmin()
        codes[codes==weak] = anchor+int(np.sign(recipe.steps[weak]-anchor))
        art.cluster(codes,height)
    tile = b.finish(name)
    if name == MIRROR:
        # Match clipped tips to a four-connected pixel of the same pigment.
        # This keeps the approved RGB and relief completely independent of
        # the new glass treatment, including the little white crater lip.
        levels = b.optics*7+recipe.steps[codes]
        for turn in range(8):
            # Two pigments can quantize to the same optical step.
            # Approach diagonal ties from successive corners if a repair
            # would split a two-pixel streak in the combined RGBA painting.
            rotated = np.rot90(levels,turn)
            art.cluster(rotated,rotated)
            isolated = art.singles(codes.astype(int)*32+levels)
            if not isolated.any():
                break
            for y,x in zip(*np.nonzero(isolated)):
                levels[y,x] = next(levels[j,i] for j,i in art.neighbors(y,x,*codes.shape)
                                   if codes[j,i]==codes[y,x])
        else:
            raise ValueError('Unresolved glass tip')
        layer,step = divmod(levels,7)
        tile.maps['roughness'] = ROUGHNESS[layer,step]
        tile.maps['transmission'] = TRANSMISSION[layer,step]
    return tile


def glint(w,h,frame,index):
    # An eight-beat cool-white highlight travels through a violet-silver bed.
    wave = [2,3,5,6,5,4,3,2]
    ramp = np.full((h,w),wave[(frame+index)%8],np.uint8)
    if h>=5:
        ramp[:h//2] = wave[(frame+index+1)%8]
        ramp[-2:] = 1 if frame in (2,3,4) else 0
    z = np.full((h,w),131,np.uint8)
    return art.channels(RIFT,ramp,z)


def islands(project):
    faces,lit = {},[]
    for e in project['elements']:
        dx,dy,dz = np.maximum(1,np.floor(np.subtract(e['to'],e['from'])*PPU+.5)).astype(int)
        for side,f in e['faces'].items():
            w,h = ((dz,dy) if side in ('east','west') else
                   (dx,dz) if side in ('up','down') else (dx,dy))
            mat,b = face_paint(e,side,w,h)
            key = e['name']+'/'+side
            if mat==RIFT:
                faces[key] = glint(w,h,0,len(lit)//2)
                lit.append(key)
            else:
                faces[key] = finish(mat,b)
    rects = {}
    def pack(keys,limit,start):
        x,y,row = 0,start,0
        for name in sorted(keys,key=lambda k:faces[k].size[::-1],reverse=True):
            w,h = faces[name].size
            if x+w+6>limit:
                x,y,row = 0,y+row,0
            rects[name] = tuple(map(int,(x+3,y+3,x+3+w,y+3+h)))
            x += w+6
            row = max(row,h+6)
        return y+row
    lh = pack(lit,CELL,0)
    ah = pack((k for k in faces if k not in lit),SIZE,CELL)
    print('Packed heights',ah,lh,flush=True)
    assert lh<=CELL and ah<=SIZE
    for e in project['elements']:
        for side,f in e['faces'].items():
            k = e['name']+'/'+side
            f.update(uv=rects[k],texture=4 if k in lit else 0,rotation=0)
    return faces,rects,lit


def canvas(size):
    blank = dict(albedo=(42,48,64,255),normal=(128,128,255),roughness=122,
                 metallic=0,height=128,emissive=(0,0,0),transmission=0)
    return {k:np.full((size,size)+np.shape(c),c,np.uint8) for k,c in blank.items()}


def stamp(target,tile,rect):
    a,b,c,d = rect
    for key,src in tile.maps.items():
        levels = [(PAD,PAD),(PAD,PAD)]+([(0,0)] if src.ndim==3 else [])
        target[key][b-PAD:d+PAD,a-PAD:c+PAD] = np.pad(src,levels,mode='edge')


def pack_mer(m):
    return np.dstack([m['metallic'],m['emissive'].max(2),m['roughness']])


def write_maps(prefix,maps):
    for k,v in dict(maps,mer=pack_mer(maps)).items():
        art.save_channel(TEX/(prefix+k+'.png'),k,v)


def audit_glass(stats,faces,rects,atlas):
    """Check the saved alpha and transmission separately, including padding."""
    def limits(values):
        return [int(values.min()),int(values.max())]
    # The shared RGB audit ignores pixel alpha. Treat the complete RGBA
    # tuple as a single identity and require exact four-neighbour matches.
    channels={'rgba':atlas['albedo'].view(np.uint32)[...,0],
              'alpha':atlas['albedo'][...,3],'transmission':atlas['transmission']}
    for channel,pixels in channels.items():
        checks,orphans=int(art.checker(pixels).sum()),int(art.singles(pixels).sum())
        assert (checks,orphans)==(0,0), (channel,checks,orphans)
        stats['channel_checkers'][channel]=checks
        stats['channel_orphans'][channel]=orphans
    samples={name:[] for name in stats['materials']}
    for key,tile in faces.items():
        x,y,u,v=rects[key]
        alpha=atlas['albedo'][y:v,x:u,3]
        trans=atlas['transmission'][y:v,x:u]
        for channel,image in channels.items():
            pixels=image[y:v,x:u]
            checks,orphans=int(art.checker(pixels).sum()),int(art.singles(pixels).sum())
            stats['channel_checkers'][channel]+=checks
            stats['channel_orphans'][channel]+=orphans
            assert (checks,orphans)==(0,0), (key,channel,checks,orphans)
        if tile.material!=MIRROR:
            assert np.all(alpha==255) and not trans.any(), key
        samples[tile.material].append(np.stack([alpha,trans,tile.maps['roughness'],
                                               tile.maps['metallic']],axis=-1).reshape(-1,4))
    for name,rows in samples.items():
        values=np.concatenate(rows)
        stats['materials'][name].update(alpha=limits(values[:,0]),transmission=limits(values[:,1]))
    glass=np.concatenate(samples[MIRROR])
    stats['glass']={}
    for i,kind_name in enumerate(GLASS):
        pixels=glass[np.isin(glass[:,1],TRANSMISSION[i])]
        data=dict(texels=len(pixels))
        for col,channel in enumerate(('alpha','transmission','roughness','metallic')):
            data[channel]=limits(pixels[:,col])
        assert all(a<=b<=c<=d for (b,c),(a,d) in [
            (data['alpha'],[(95,145),(175,215),(205,245)][i]),
            (data['transmission'],[(215,242),(156,214),(105,155)][i]),
            (data['roughness'],(72,118) if i==ETCH else (16,40)),
            (data['metallic'],(0,26))]), data
        stats['glass'][kind_name]=data
    assert sum(v['texels'] for v in stats['glass'].values())==len(glass)


def texture_maps(project):
    faces,rects,lit = islands(project)
    atlas = canvas(SIZE)
    for key,tile in faces.items():
        tile.maps.setdefault('transmission',np.zeros_like(tile.maps['height']))
        stamp(atlas,tile,rects[key])
    # The shared De-AI painter audits opaque paint. Run it on the finished
    # pigments and PBR maps before adding coverage, then validate the RGBA
    # export and each optical channel independently after PNG round-trip.
    stats = art.audit_deai_textures(faces,uvs=rects,atlas=atlas)
    coverage=np.full(256,255,np.uint8)
    coverage[TRANSMISSION]=ALPHA
    atlas['albedo'][...,3]=coverage[atlas['transmission']]
    for tile in faces.values():
        tile.maps['albedo'][...,3]=coverage[tile.maps['transmission']]
    write_maps('',atlas)
    seq = []
    for frame in range(8):
        cell = canvas(CELL)
        for j,k in enumerate(lit):
            tile = glint(*faces[k].size,frame,j//2)
            stamp(cell,tile,rects[k])
        seq.append(cell)
    strip = {k:np.vstack([cell[k] for cell in seq]) for k in art.CHANNELS}
    write_maps(RIFT+'_',strip)
    actual = {k:np.asarray(Image.open(TEX/(k+'.png'))) for k in ATLAS_CHANNELS}
    for k,v in actual.items():
        assert np.array_equal(v,atlas[k]), k
    audit_glass(stats,faces,rects,actual)
    checks = [art.pixel_defects(strip[k],k) for k in art.CHANNELS]
    stats.update(flipbook_checkers=sum(t[0] for t in checks),flipbook_orphans=sum(t[1] for t in checks))
    return actual, strip, stats, faces, rects, lit


def materials(project,atlas,strip):
    textures,groups = [],[]
    for name, prefix, maps, size in [('Crystal glass & ormolu','',atlas,SIZE),
                                    ('Shatterseal • rift',RIFT+'_',strip,CELL)]:
        group = uid(name if prefix else 'Mercury & ormolu')  # Preserve the material ID.
        groups.append(dict(name=name,uuid=group,is_material=True,material_config={
            'color_value':[255,255,255,255],'mer_value':[0,0,0],'subsurface_value':0}))
        for k,role in [('albedo','color'),('normal','normal'),('height','height'),('mer','mer')]:
            im = pack_mer(maps) if k=='mer' else maps[k]
            if not prefix and k!='albedo':
                # Keep the reserved strip footprint black in the static MER.
                im=im.copy()
                im[:CELL,:CELL]=pack_mer(canvas(CELL)) if k=='mer' else canvas(CELL)[k]
            buf=io.BytesIO()
            Image.fromarray(im).save(buf,format='PNG')
            f = prefix+k+'.png'
            tex = dict(uuid=uid(f),id=str(len(textures)),name=f,group=group,
                       pbr_channel=role,internal=True,visible=True,path='',file_format='png',
                       width=size,height=im.shape[0],uv_width=size,uv_height=size,
                       source='data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode(),
                       render_mode='emissive' if prefix and k=='albedo' else 'default')
            if k=='albedo':
                tex.update(render_sides='front')
            if prefix:
                tex.update(fps=10,frame_time=2,frame_order_type='loop',frame_interpolate=False)
            textures.append(tex)
    project.update(textures=textures,texture_groups=groups,resolution=dict(width=SIZE,height=SIZE))


def pose_curves(project,pins):
    """Sample in frames. The first and last samples are the actual join poses."""
    groups = {g['name']:g['uuid'] for g in project['groups']}
    root = 'shatterseal'
    tracks = next(a['animators'] for a in project['animations'] if a['name']==IDLE)
    base = {tr['name']:np.array([[float(key['data_points'][0][k]) for k in 'xyz']
                                 for key in tr['keyframes'][:2]]) for tr in tracks.values()}
    phases = {name:2.4*i for i,name in enumerate(base)}
    def ease(t):
        t = min(1,max(0,t))
        return t*t*(3-2*t)
    def curve(f, keys):
        for (x,a),(y,b) in zip(keys,keys[1:]):
            if f<=y:
                return np.array(a)+(np.array(b)-a)*ease((f-x)/(y-x))
        return np.array(keys[-1][1])
    def hover(name,f):
        if name.endswith(('_obverse','_reverse')):
            return base[name]
        phi = phases[name]
        t = 2*math.pi*f/72
        a = math.sin(t+phi)-math.sin(phi)
        b = math.cos(t+phi)-math.cos(phi)
        c = math.sin(2*t+phi)-math.sin(phi)
        return base[name]+[[.029*b,.061*a+.016*c,.053*b],[.65*a,.98*b,.54*a+.13*c]]
    def pull(name,f):
        phase = math.cos(phases[name])
        fade = curve(f,[(0,1.),(6,.935),(11,.91),(18,.69),(23,.63),
                        (29,.325),(31,.34),(34,0.)])
        if name.endswith(('_obverse','_reverse')):
            return base[name]*math.sqrt(max(0,float(fade)))
        spring = math.sin(math.pi*f/34)**2 if f<34 else 0
        p,r = base[name]
        # A faint helical approach tightens to a common straight seat.
        return [p*fade+np.array([.14*phase,.09*phase,.16*math.sin(phases[name])])*spring,
                r*fade**1.35+np.array([1.2*phase,1.7*phase,-1.15*phase])*spring]
    def breakaway(name,f):
        if f<=14:
            return base[name]*0
        if f>=48:
            return base[name]
        a = math.cos(phases[name])
        t = curve(f,[(14,0.),(20,1.36+.055*a),(27,.89),(34,1.057),(40,.984),(48,1.)])
        if name.endswith(('_obverse','_reverse')):
            return base[name]*min(1,t)
        kick = curve(f,[(14,0.),(19,1.),(26,-.28),(33,.12),(48,0.)])
        p,r = base[name]
        return [p*t+np.array([.23*a,-.26,.75*a])*kick,
                r*t+np.array([4*a,3*math.sin(phases[name]),-4.5*a])*kick]
    def handle(clip,f):
        if clip==BACK:
            return [(0,0,-2.6),(0,0,-27)]
        if clip==CHARGE:
            return [curve(f,[(0,ZERO),(17,(-.14,.35,.22)),(30,(0,.74,0)),(32,(0,-.2,0)),(34,ZERO)]),
                    curve(f,[(0,ZERO),(11,(-1,2,-3)),(26,(2,-3,5)),(32,(0,0,-1)),(34,ZERO)])]
        if clip==TCS:
            shift = curve(f,[(0,ZERO),(8,(-2.1,3.2,-1.8)),(11,(-.8,2,.3)),
                             (14,(2.1,-3.3,2.6)),(16,(3,-3.55,2)),(21,(1,-.4,.4)),(48,ZERO)])
            rot = curve(f,[(0,ZERO),(8,(-14,12,76)),(10,(-9,8,72)),(12,(2,0,40)),
                           (14,(10,-6,-5)),(16,(12,-11,-26)),(21,(-3,5,10)),
                           (29,(2,-2,-4)),(37,(-1,.6,1.3)),(48,ZERO)])
            return [shift,rot]
        return [ZERO,ZERO]
    def sample(name,clip,f):
        if clip==LOOP:
            clip,f = ((IDLE,f) if f<72 else (CHARGE,f-72) if f<112 else (TCS,f-112))
        if name==root:
            return handle(clip,f)
        if name in pins:
            # Only the inclined highlight crosses the polished plane. The
            # four shard groups are already at their target transforms.
            travel = (curve(f,[(0,0.),(30,0.),(33,.265),(34,.318)]) if clip==CHARGE else
                      curve(f,[(0,.318),(14,.318),(15,.26),(17,0.)]) if clip==TCS else 0.)
            return [(0,0,pins[name]*float(travel)),ZERO]
        if clip==IDLE:
            return hover(name,f)
        if clip==CHARGE:
            return pull(name,f)
        if clip==TCS:
            return breakaway(name,f)
        return [ZERO,ZERO]
    animations=[]
    for clip,n,loop in [(IDLE,72,'loop'),(CHARGE,40,'hold'),(TCS,48,'hold'),
                        (BACK,48,'loop'),(LOOP,160,'loop')]:
        animators = {}
        for name in [root,*base,*pins]:
            values=np.round(np.array([sample(name,clip,f) for f in range(n+1)]),7)
            frames=[]
            for j,ch in enumerate(['position','rotation']):
                if name in pins and j==1:
                    continue
                vs=values[:,j,:]
                for f,value in enumerate(vs):
                    if 0<f<n and np.array_equal(vs[f-1],value) and np.array_equal(vs[f+1],value):
                        continue
                    data={k:str(float(v) if v else 0) for k,v in zip('xyz',value)}
                    frames.append(dict(channel=ch,data_points=[data],time=f/FPS,interpolation='linear',
                                       uuid=uid(f'{clip}/{name}/{ch}/{f}'),color=-1))
            animators[groups[name]]=dict(name=name,type='bone',keyframes=frames)
        animations.append(dict(name=clip,uuid=uid(clip),length=n/FPS,snapping=FPS,
                               override=True,loop=loop,animators=animators))
    project.update(name='Shatterseal_GS',animations=animations)


def build():
    TEX.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    project = json.loads(SRC.read_text())
    pins = inlay(project)
    atlas,strip,stats,faces,rects,lit = texture_maps(project)
    materials(project,atlas,strip)
    pose_curves(project,pins)
    save_json(MODEL,project,None)
    return bb.BBScene(MODEL),atlas,strip,stats,faces,rects,lit


# Studio lighting. Build the tangent frame and shadow maps directly from
# the saved project's posed quads. Use nearest sampling at every scale.
def shade_surface(data, maps, sun, rim):
    x,y = data[:,3:5].astype(int).T
    tbn=data[:,5:].reshape(-1,3,3)
    n=studio.unit(np.einsum('ni,nij->nj',maps['normal'][y,x]/127.5-1,tbn))
    p=data[:,:3]
    base=(maps['albedo'][y,x,:3]/255.)**2.2
    r=maps['roughness'][y,x,None]/255.
    m=maps['metallic'][y,x,None]/255.
    emission=(maps['emissive'][y,x]/255.)**2.2
    v=np.array([0.,0.,1.])
    nv=n[:,2:3].clip(.025,1)
    f0=.04*(1-m)+base*m
    fresnel=f0+(1-f0)*(1-nv)**5
    # Reflected studio softboxes at a finite distance. The glass reads a
    # different strip of the same continuous light on each tilted shard.
    refl=2*nv*n-v
    a,b,c = (refl+p*.014).T
    def panel(d,size):
        return np.exp(-np.square(d[:,None]/(size+r*.14)))
    env=(.38+.36*(.5+.5*n[:,1:2])+.29*sun+.10*rim)*np.array([.96,1.01,1.1])
    env+=panel(b+.38*a-.95,.075)*[1.25,1.38,1.53]
    env+=panel(a-.55*b+.25,.11)*[.47,.55,.60]
    env+=panel(a+.7*b-.95,.06)*[1.2,.96,.66]
    env+=panel(a+b*.19+.93,.09)*[1.25,1.43,1.73]
    env+=panel(b-.36*a+.81,.08)*[.55,.62,.81]
    transmission=maps['transmission'][y,x,None]/255.
    glass=transmission>0
    # The painted reflections are a second, narrow softbox. The fractured
    # lips scatter more incident light than the polished glass between them.
    slash=glass & (transmission<.84) & (r<.16)
    diffuse=base*(1-m)*(1-transmission)
    illumination=fresnel*env*(1-.35*r)+diffuse*(.42+.15*n[:,1:2])
    # Preserve the dispersion strokes under bright lighting.
    illumination+=slash*base**2*[.37,.49,.58]
    illumination+=glass*((1-nv)**2*[.19,.55,.75]+[.0,.012,.029])
    illumination+=glass*panel(b+.36*a+.15,.043)*[.042,.089,.13]
    # Cook-Torrance specular, GGX distribution and Schlick-Smith masking.
    alpha2=r**4
    k=(1+r)**2/8
    for direction,color,shadow in [(KEY,[1.24,1.16,.98],sun),
                                   (EDGE,[.69,.91,1.32],rim),
                                   (FILL,[.34,.49,.68],.8)]:
        half=studio.unit(direction+v)
        nl=studio.dot(n,direction)
        nh=studio.dot(n,half)
        f=f0+(1-f0)*(1-np.dot(half,v))**5
        distribution=alpha2/(math.pi*(nh**2*(alpha2-1)+1)**2)
        visibility=1/(4*(nv*(1-k)+k)*(nl*(1-k)+k))
        spec=f*distribution*visibility
        illumination+=nl*shadow*color*(diffuse*(1-f)+spec)
    return illumination+emission*1.28,emission,n


KEY=studio.unit(np.array([-.64,.89,.83]))
EDGE=studio.unit(np.array([.89,.54,-.59]))
FILL=studio.unit(np.array([.77,-.57,.46]))
PAPER=(23,30,42)
HERO=(19,26,69)


def light_maps(maps,strip,frame):
    phase = int(math.floor(frame*10/FPS+1e-7))%8
    m={k:a.copy() for k,a in maps.items()}
    for k,v in strip.items():
        m[k][:CELL,:CELL] = v[phase*CELL:(phase+1)*CELL]
    return m


def fragments(quads,view,w,h,maps):
    """Sparse per-pixel fragment lists, sorted by camera depth, far to near.

    Use the outward-facing entry surface once per solid, as in the front-sided
    texture. A global sort of cube centres would fail at intersecting slivers.
    """
    matrix,offset=view
    pixels,depth,coords,ids,frames=[],[],[],[],[]
    luminous=[]
    for verts,uv,texture in quads:
        p=verts@matrix+offset
        du,dv=p[3]-p[0],p[1]-p[0]
        det=du[0]*dv[1]-du[1]*dv[0]
        if det<=1e-7:
            continue
        x0,y0=np.maximum(0,np.floor(p[:,:2].min(0)).astype(int))
        x1,y1=np.minimum([w,h],np.ceil(p[:,:2].max(0)).astype(int))
        if x1<=x0 or y1<=y0:
            continue
        y,x=np.ogrid[y0:y1,x0:x1]
        x,y=x+.5-p[0,0],y+.5-p[0,1]
        a,b=(dv[1]*x-dv[0]*y)/det,(du[0]*y-du[1]*x)/det
        iy,ix=np.nonzero((a>=0)&(b>=0)&(a<1)&(b<1))
        if not len(ix):
            continue
        a,b=a[iy,ix],b[iy,ix]
        pixels.append(((iy+y0)*w+ix+x0).astype(np.int32))
        depth.append(p[0,2]+a*du[2]+b*dv[2])
        coords.append((uv[0]+np.column_stack((a,b))*np.subtract(uv[2],uv[0])).astype(np.int16))
        ids.append(np.full(len(ix),len(frames),np.int16))
        luminous.append(texture==4)
        u,v=verts[3]-verts[0],verts[1]-verts[0]
        frames.append(np.r_[studio.unit(u),-studio.unit(v),studio.unit(np.cross(v,u))])
    if not pixels:
        return np.empty(0,np.int32),np.empty((0,14),np.float32)
    px,z=np.concatenate(pixels),np.concatenate(depth)
    order=np.lexsort((z,px))
    px=px[order]
    uv=np.concatenate(coords)[order]
    face_id=np.concatenate(ids)[order]
    del pixels,depth,coords,ids
    # The inlay material is drawn after glass depth has been written. Only
    # exposed parts of its sloping face pass. Keep genuinely overlapping
    # glass all the way down to the last solid object or the studio backdrop.
    x,y=uv.T
    inlay=np.asarray(luminous)[face_id]
    exposed=np.r_[px[1:]!=px[:-1],True]
    solid=(maps['albedo'][y,x,3]==255)&~inlay
    index=np.arange(len(px),dtype=np.int32)
    ends=np.flatnonzero(exposed)+1
    front=np.maximum.reduceat(np.where(solid|(inlay&exposed),index,-1),np.r_[0,ends[:-1]])
    keep=(~inlay|exposed)&(index>=np.repeat(front,np.diff(np.r_[0,ends])))
    px,order,uv=px[keep],order[keep],uv[keep]
    hits=np.empty((len(px),14),np.float32)
    hits[:,0]=(px%w+.5-offset[0])/matrix[0,0]
    hits[:,1]=(px//w+.5-offset[1])/matrix[1,1]
    hits[:,2]=z[order]-offset[2]
    hits[:,3:5]=uv
    hits[:,5:]=np.asarray(frames,np.float32)[face_id[keep]]
    return px,hits


def composite(img,px,hits,maps,quads,scale,albedo_only=False):
    """Composite straight alpha in linear light. Each pass reads the
    accumulated colour from the deeper fragments at the same screen pixel.
    """
    if not len(px):
        return
    h,w=img.shape[:2]
    x,y=hits[:,3:5].astype(int).T
    rgba=maps['albedo'][y,x].astype(np.float32)/255
    alpha=rgba[:,3:]
    light=np.empty((len(hits),3),np.float32)
    normals=np.empty_like(light)
    energy=np.zeros(len(hits),np.uint8)
    if albedo_only:
        light[:]=rgba[:,:3]**2.2
    else:
        p,geo=hits[:,:3],hits[:,11:14]
        sun=studio.visibility(quads,p,geo,KEY)
        edge=studio.visibility(quads,p,geo,EDGE)
        for i in range(0,len(hits),100000):
            t=slice(i,i+100000)
            color,emit,n=shade_surface(hits[t],maps,sun[t],edge[t])
            light[t],normals[t]=color,n
            energy[t]=np.rint(emit.max(1)*255)
        del sun,edge
    starts=np.r_[0,np.flatnonzero(px[1:]!=px[:-1])+1]
    screen=px[starts]
    bg=img.reshape(-1,3)
    sample=screen
    if not albedo_only:
        # Refract the backdrop through the rearmost interface. Project a
        # short path inside glass (IOR 1.52) from Snell's law. The slight
        # cyan absorption grows with grazing angle on every subsequent lip.
        n=normals[starts]
        cosine=n[:,2:3].clip(0,1)
        bend=1-cosine/np.sqrt(1.52**2-1+cosine**2)
        dx,dy=np.rint(n[:,:2]*(scale*.82*bend)).astype(int).T
        sample=(screen//w+dy).clip(0,h-1)*w+(screen%w-dx).clip(0,w-1)
    result=(bg[sample].astype(np.float32)/255)**2.2
    counts=np.diff(np.r_[starts,len(px)])
    active=np.arange(len(starts))
    for layer in range(counts.max()):
        j=starts[active]+layer
        behind=result[active]
        if not albedo_only:
            rim=1-normals[j,2:3].clip(0,1)
            behind*=1-(.12+.72*rim)*np.array([.48,.12,.015],np.float32)
        result[active]=alpha[j]*light[j]+(1-alpha[j])*behind
        active=active[counts[active]>layer+1]
    if not albedo_only:
        shoulder=np.maximum(result-.63,0)
        result=result.clip(0,.63)+.37*shoulder/(.37+shoulder)
    bg[screen]=np.rint(result**(1/2.2)*255).astype(np.uint8)
    if energy.any():
        loud=np.zeros(h*w,np.uint8)
        loud[screen]=energy[starts+counts-1]
        halo=Image.fromarray(loud.reshape(h,w))
        for rad,gain in [(h*.003,.24),(h*.009,.13)]:
            blur=np.asarray(halo.filter(ImageFilter.GaussianBlur(rad)),np.float32)
            for j,c in enumerate((.42,.73,1.)):
                img[:,:,j]=np.minimum(255,img[:,:,j]+gain*c*blur)


def plate(scene,maps,strip,clip,frame,size,angles=(0,0,0),margin=1.05,
          hero=False, focus=None, channel=None, ss=1, phase=None):
    w,h = size[0]*ss,size[1]*ss
    rot=bb.matrix_zyx(*angles)
    quads,_=scene.collect_quads(clip,frame/FPS)
    quads=[(verts@rot.T,uv,index) for verts,uv,index in quads]
    view=studio.camera([0,0,1],quads,w,h,margin)
    if focus:
        cx,cy,span=focus
        scale=h/span
        view=np.diag([scale,-scale,1.]),np.array([w/2-cx*scale,h/2+cy*scale,0])
        # Trim offscreen quads before the close-up raster pass.
        visible=[q for q in quads if np.all(q[0][:,:2].max(0)>[cx-w/scale/2,cy-span/2])
                 and np.all(q[0][:,:2].min(0)<[cx+w/scale/2,cy+span/2])]
    else:
        visible=quads
    maps=light_maps(maps,strip,frame if phase is None else phase*FPS/10)
    yy,xx=np.ogrid[:h,:w]
    u=xx.astype(np.float32)/w
    v=yy.astype(np.float32)/h
    if hero:
        mist=np.exp(-((u-.53)/.52)**2-((v-.52)/.55)**2)
        glow=np.exp(-((u-.285)/.23)**2-((v-.29)/.33)**2)
        pool=np.exp(-((u-.74)/.38)**2-((v-.83)/.32)**2)
        # A softbox casts a diagonal strip across the cyclorama. Its edges
        # remain visible through the glass as the fragments move across it.
        d=u+.41*v
        wash=mist*(.5+.5*np.tanh((d-.452)/.005))*np.exp(-((d-.475)/.084)**2)
        wash+=mist*.42*np.exp(-((d-.429)/.008)**2)
        wash+=mist*.82*(.5+.5*np.tanh((d-.827)/.008))*np.exp(-((d-.845)/.113)**2)
        img=np.empty((h,w,3),np.uint8)
        for i,(lo,mid,hot,cool) in enumerate(zip((7,10,18),(27,40,57),(18,13,8),(4,8,15))):
            img[...,i]=np.rint(lo+mist*mid+glow*hot+pool*cool+wash*[76,101,122][i])
    else:
        img=np.full((h,w,3),PAPER,np.uint8)
        if channel in (None,'albedo'):
            d=v+.12*(u-.5)
            wash=np.sin(np.pi*u)**2*np.sin(np.pi*v)**2
            wash*=(np.exp(-((d-.64)/.09)**2)*(.5+.5*np.tanh((d-.59)/.006))+
                   np.exp(-((d-.39)/.057)**2)*(.5+.5*np.tanh((d-.365)/.004)))
            for i,c in enumerate((74,98,113)):
                img[...,i]+=np.rint(wash*c).astype(np.uint8)
    if channel and channel!='albedo':
        mask,hits=studio.raster(visible,view,w,h)
        x,y=hits[:,3:5].astype(int).T
        v=maps['albedo'][y,x,3] if channel=='alpha' else maps[channel][y,x]
        img[mask]=v[:,:3] if v.ndim>1 else v[:,None]
    else:
        px,hits=fragments(visible,view,w,h,maps)
        composite(img,px,hits,maps,quads,view[0][0,0],channel=='albedo')
    image=Image.fromarray(img)
    return image.resize(size,Image.Resampling.LANCZOS) if ss>1 else image


WHITE, MUTED, GILT, LINE = '#edf5ff','#b1c2d8','#edc588','#495365'


def label(image,x,y,s,size,clr=WHITE,style='sans',anchor='lm'):
    filename,idx={'roman':('Baskerville.ttc',0),'sans':('Avenir Next.ttc',2),
                  'mono':('Menlo.ttc',0)}[style]
    try:
        font=ImageFont.truetype(filename,size,index=idx)
    except OSError:
        font=ImageFont.truetype('DejaVuSans.ttf',size)
    ImageDraw.Draw(image).text((x,y),s,font=font,fill=clr,anchor=anchor)


def page(width,height,heading,tag):
    im=Image.new('RGB',(width,height),PAPER)
    label(im,68,105,'SHATTERSEAL',98,WHITE,'roman')
    label(im,904,106,heading,39,GILT)
    label(im,width-68,106,tag,32,MUTED,'mono','rm')
    ImageDraw.Draw(im).line((68,192,width-68,192),LINE,3)
    return im


def showcase(draw):
    im=page(4660,2650,'GREAT SWORD    /    NOLAN LU','37    /    W2     •     FOUR CLUSTERS')
    for x,w,clip,angle,title,detail in [
        (388,630,TCS,0,'Sealed','+Z   /   TRUE CHARGED SLASH'),
        (1060,714,IDLE,0,'Shattered','+Z   /   DRAWN'),
        (1774,714,IDLE,180,'Reverse','−Z   /   DRAWN')]:
        im.paste(draw(clip,0,(w,2180),(0,angle,0),1.045,ss=2),(x-w//2,231))
        label(im,x,2471,title,65,WHITE,'roman','mm')
        label(im,x,2551,detail,29,GILT,'mono','mm')
    for x,a in [(2236,90),(2436,-90)]:
        im.paste(draw(TCS,0,(192,2180),(0,a,0),1.045,ss=2),(x-96,231))
    label(im,2336,2471,'Profiles',63,WHITE,'roman','mm')
    label(im,2336,2551,'SPINE   /   EDGE',29,GILT,'mono','mm')
    d=ImageDraw.Draw(im)
    d.line((2580,248,2580,2560),LINE,2)
    im.paste(draw(IDLE,1,(1980,1320),HERO,1.06),(2610,242))
    d.line((2650,1598,4590,1598),LINE,2)
    for x,clip,angles,origin,span,text in [
        (2640,None,(0,0,0),(.1,-9.5,0),11.8,'Sealed impact scar'),
        (3650,TCS,(12,22,-14),(-5.15,-1.5,0),11.6,'Chased gold')]:
        a,b,_=bb.matrix_zyx(*angles)@origin
        im.paste(draw(clip,0,(930,810),angles,focus=(a,b,span)),(x,1665))
        label(im,x+465,2540,text,48,GILT,'roman','mm')
    im.save(OUT/'showcase_sheet.png')


def motion_strip(draw,impact_center):
    im=page(4340,2610,'MAGNETIC SEAL','24 FPS    /    CHARGE  →  CLEAVE  →  REBOUND')
    shots=[(0,'Drawn'),(9,'Lv 1'),(17,'Pull'),(23,'Lv 2'),
           (28,'Gather'),(31,'Tension'),(34,'Lv 3'),(40,'Sealed')]
    for i,(frame,title) in enumerate(shots):
        x=350+520*i
        im.paste(draw(CHARGE,frame,(510,1460),focus=(0,-13.4,73.4)),(x-255,218))
        label(im,x,1735,title,51,WHITE,'roman','mm')
        label(im,x,1802,f'F{frame:02d}    {frame/24:.2f} s',27,GILT,'mono','mm')
    d=ImageDraw.Draw(im)
    d.line((68,1875,4272,1875),LINE,2)
    # These are independent camera fits. The top sequence is locked.
    for j,(frame,title) in enumerate([(8,'Wind-up'),(12,'Cleave'),(14,'Impact'),(20,'Rebound'),(48,'Float')]):
        x=500+j*835
        # A detail view of the physical break during impact and rebound.
        if j in (2,3,4):
            tr=draw(TCS,frame,(780,484),focus=impact_center(frame))
        else:
            tr=draw(TCS,frame,(780,484),margin=1.06)
        im.paste(tr,(x-390,1930))
        label(im,x,2501,f'TCS   /   F{frame:02d}    {title}',32,GILT,'mono','mm')
    im.save(OUT/'morph_strip.png')


def channels_sheet(draw):
    im=page(3740,2670,'SIX MATERIAL CHANNELS','4 PX / BB    •    OPENGL  +Y')
    for i,(channel,title,subtitle) in enumerate([
        ('albedo','Albedo + Alpha','sRGB   /   ALPHA DETAIL'),
        ('transmission','Transmission','GLASS   /   LINEAR'),
        ('roughness','Roughness','LINEAR'),('metallic','Metallic','LINEAR'),
        ('normal','Normal','TANGENT  +Y'),('emissive','Peak Rift Emission','PEAK ONLY')]):
        x=370+i*600
        im.paste(draw(TCS,0,(560,1440),channel=channel),(x-280,220))
        label(im,x,1700,title,52,WHITE,'roman','mm')
        label(im,x,1765,subtitle,26,GILT,'mono','mm')
        # Same camera for every inset. Keep all values unscaled.
        inset=draw(TCS,0,(544,438),focus=(.55,-9.55,8.8),
                   channel='alpha' if channel=='albedo' else channel)
        im.paste(inset,(x-272,1835))
        ImageDraw.Draw(im).rectangle((x-272,1835,x+272,2273),outline=LINE,width=2)
    label(im,94,2425,'Rift shimmer',53,WHITE,'roman')
    label(im,94,2500,'8 FRAMES   /   10 FPS',28,GILT,'mono')
    for i in range(8):
        # The TCS handle starts moving immediately. Hold the geometry at
        # the seal while examining only the texture clock.
        im.paste(draw(TCS,0,(351,255),channel='emissive',focus=(.55,-9.55,8.3),
                      phase=i),(625+378*i,2340))
    im.save(OUT/'pbr_channels_sheet.png')


def previews(scene,atlas,strip):
    def draw(*args,**kwargs):
        return plate(scene,atlas,strip,*args,**kwargs)
    def center(f):
        track=scene.clips[TCS]['shatterseal']
        r=bb.matrix_zyx(*bb.eval_channel(track['rotation'],f/24,ZERO))
        pos=bb.eval_channel(track['position'],f/24,ZERO)
        x,y,_=r@[.7,-18,0]+np.array([0,8.5,0])+pos
        return (x,y,12.8)
    draw(IDLE,1,(3240,2180),HERO,1.085,hero=True).save(OUT/'pbr_hero.png')
    print('Hero rendered',flush=True)
    showcase(draw)
    print('Showcase rendered',flush=True)
    motion_strip(draw,center)
    print('Charge strip rendered',flush=True)
    channels_sheet(draw)
    print('Channel studies rendered',flush=True)


def motion_proof(scene,atlas,strip):
    """Silent 24 fps review of the complete loop, tracking the swing in Y."""
    frames=[]
    for f in range(160):
        def ramp(start,stop):
            t=np.clip((f-start)/(stop-start),0.,1.)
            return t*t*(3-2*t)
        span=47.5+21*(ramp(102,119)-ramp(130,148))
        y=-9.55+28*(ramp(112,119)-ramp(121,127))-2*(ramp(125,128)-ramp(129,134))
        image=plate(scene,atlas,strip,LOOP,f,(1280,900),HERO,hero=True,focus=(12.45,y,span))
        frames.append(image)
    ticks=[round(i*1000/FPS) for i in range(161)]
    frames[0].save(OUT/'shattering_reflection_loop.webp', save_all=True,
                   append_images=frames[1:],duration=np.diff(ticks).tolist(),loop=0,
                   quality=94,method=3)


def report(scene,atlas,strip,stats,faces,rects,lit):
    p=scene.bb
    nocount=lambda a:int(np.count_nonzero(a))
    assert p['textures'][0]['render_mode']=='default'
    assert [t['pbr_channel'] for t in p['textures']]==['color','normal','height','mer']*2
    assert np.array_equal(scene.textures[0]['arr'],atlas['albedo'])
    assert np.array_equal(scene.textures[4]['arr'],strip['albedo'])
    assert not scene.textures[3]['arr'][...,1].any()
    assert np.array_equal(scene.textures[7]['arr'][...,:3],pack_mer(strip))
    # Check the actual padded UV rectangles, including the reserved area
    # shared by the texture-set snapshot and the flipbook's first frame.
    occupied=np.zeros((SIZE,SIZE),np.uint16)
    allow=np.zeros((SIZE,SIZE),bool)
    pad_errors=0
    for k,(x,y,x1,y1) in rects.items():
        bounds=np.s_[y-PAD:y1+PAD,x-PAD:x1+PAD]
        occupied[bounds]+=1
        if k in lit:
            allow[bounds]=True
        for channel,src in faces[k].maps.items():
            shape=[(PAD,PAD),(PAD,PAD)]+([(0,0)] if src.ndim==3 else [])
            pad_errors+=int(not np.array_equal(np.pad(src,shape,mode='edge'),atlas[channel][bounds]))
    used=sum(s['texels'] for name,s in stats['materials'].items() if name!=RIFT)
    quiet=0
    # Re-count the source texels, since audit_deai_textures returns rounded
    # material percentages and omits the raw counts.
    for face in faces.values():
        if face.material==RIFT:
            continue
        recipe=art.RECIPES[face.material]
        rgb=face.maps['albedo'][...,:3].reshape(-1,3)
        indices=(rgb[:,None,:]==recipe.palette[None,:,:]).all(2).argmax(1)
        steps=recipe.steps[indices]
        quiet+=nocount(abs(steps-np.bincount(steps).argmax())<=1)
    stats.update(pixel_density=PPU,padding_px=PAD,padded_overlaps=nocount(occupied>1),
                 padding_mismatches=pad_errors,quiet_pixels=quiet,non_emissive_texels=used,
                 quiet_pct=round(100*quiet/used,3),
                 min_face_quiet_pct=min(s['min_face_quiet_pct'] for s in stats['materials'].values()
                                        if 'min_face_quiet_pct' in s),
                 cubes=len(scene.elements),meshes=len(p['elements'])-len(scene.elements),
                 bones=len(scene.groups),material_groups=len(p['texture_groups']),
                 min_cube_dimension_bb=round(min(float(min(np.subtract(e['to'],e['from'])))
                                                  for e in p['elements']),6))
    # Measure all cube corners from the exported tracks including the grip
    # and pulse seats. A loop's inclusive last key is its next first frame.
    def points(name,frame):
        return scene.collect_quads(name,frame/FPS)[1]
    def diff(a,b):
        return float(np.max(abs(a-b)))
    joins = {a+' -> '+b: diff(points(a,f),points(b,0))
             for a,f,b in [(IDLE,72,CHARGE),(CHARGE,40,TCS),(TCS,48,IDLE)]}
    loops = {n:diff(points(n,f),points(n,0)) for n,f in [(IDLE,72),(BACK,48),(LOOP,160)]}
    sealed=points(TCS,0)
    seal=max(diff(points(CHARGE,f),sealed) for f in range(34,41))
    # Inspect the glass only, with no gold or rift pins obscuring a seam.
    glass=[]
    for key,(xyz,face_info) in scene.cube_data.items():
        if kind(scene.elements[key]) in ('mirror','cleave','land','tip_land','square_grind','honed_edge'):
            glass.extend((xyz[indices],uv,tex) for indices,uv,tex in face_info)
    gaps={}
    for sign,label_name in [(1,'front'),(-1,'rear')]:
        view=(np.diag([100*sign,-100,sign]),np.array([600,0,0]))
        depth=studio.raster(glass,view,1200,4620,depth_only=True)
        gaps[label_name]=nocount(~np.isfinite(depth))
    exposure={}
    max_layers=0
    stacked_pixels=0
    for name,f in [(IDLE,0),(IDLE,18),(IDLE,36),(IDLE,54),(BACK,0),
                   (CHARGE,33),(TCS,15),(TCS,20),(TCS,48),(TCS,0)]:
        q,_=scene.collect_quads(name,f/FPS)
        visible=0
        for view in [(0,0,1),(0,0,-1),(.67,.31,.86),(-.61,.2,-.9)]:
            cam=studio.camera(view,q,380,1050,1.04)
            # Audit every contributing layer of the studio composite, even
            # texels obscured by other glass. Rotate into camera space first.
            scale=np.linalg.norm(cam[0][:,0])
            basis=cam[0]/[scale,-scale,1]
            rotated=[(verts@basis,uv,tex) for verts,uv,tex in q]
            px,hit=fragments(rotated,(np.diag([scale,-scale,1]),cam[1]),380,1050,atlas)
            counts=np.bincount(px)
            max_layers=max(max_layers,int(counts.max()))
            stacked_pixels+=nocount(counts>1)
            x,y=hit[:,3:5].astype(int).T
            visible+=nocount(np.any(atlas['emissive'][y,x],axis=1))
        exposure[f'{name}@{f}']=visible
    cold=exposure[IDLE+'@0']+exposure[IDLE+'@18']+exposure[IDLE+'@36']+exposure[IDLE+'@54']+exposure[BACK+'@0']
    leaks=nocount(np.any(atlas['emissive'],axis=2)&~allow)
    strip_leaks=nocount(np.any(strip['emissive'],axis=2)&~np.tile(allow[:CELL,:CELL],(8,1)))
    assert (stats['cubes'],stats['bones'],stats['meshes'])==(430,55,0)
    assert len(scene.clips)==5 and all(a['snapping']==FPS for a in p['animations'])
    assert seal==max(joins.values())==max(loops.values())==max(gaps.values())==0
    assert not (leaks or strip_leaks or cold or pad_errors or stats['padded_overlaps']
                or stats['flipbook_checkers'] or stats['flipbook_orphans'])
    assert exposure[TCS+'@0']>0 and sum(exposure.values())==exposure[TCS+'@0']
    stats['layer_audit']=dict(views=len(exposure)*4,max_layers=max_layers,
                              multi_layer_pixels=stacked_pixels)
    stats.update(emission_leaks=leaks+strip_leaks,emissive_faces=len(lit),
                 emission=dict(fps=10,frames=8,frame_px=[CELL,CELL],
                               peak_used_texels=stats['materials'][RIFT]['texels'],
                               texture_leaks=leaks,flipbook_leaks=strip_leaks,
                               idle_and_carry_visible_emission_pixels=cold,
                               visible_pixels_across_four_views=exposure),
                 animations=dict(fps=FPS,scale_tracks=sum('scale' in t for clip in scene.clips.values()
                                                       for t in clip.values()),
                                 loop_error_bb=loops,max_loop_error_bb=max(loops.values()),
                                 clip_joins_bb=joins,seal_frame=34,seal_hold_end=40,
                                 corners_compared=len(sealed),seal_max_error_bb=seal,
                                 gaps_per_side_100_samples_per_bb=gaps))
    save_json(OUT/'deai_metrics.json',stats)
    manifest=dict(id='37',folder=ROOT.name,name_en='Shatterseal',name_zh='破碎封镜之剑',
                  alias_zh='玻璃大剑',concept_artist='Nolan Lu',monster=None,
                  weapon_class='Great Sword',family='Wave_C_Wilds',version='v3.1',stage='W2',
                  status='completed',w1_blind_audit_score=9.9,cubes=stats['cubes'],meshes=stats['meshes'],
                  bones=stats['bones'],bbmodel='Model/'+MODEL.name,animations=list(scene.clips),fps=FPS,
                  clusters=[g['name'] for g in p['groups'] if g['name'].startswith('cluster_')
                            and not g['name'].endswith(('_reverse','_obverse'))],
                  lv3_seal_frame=34,lv3_seal_error_bb=seal,resolution=p['resolution'],pixel_density=PPU,
                  material_groups=2,texture_channels=ATLAS_CHANNELS,
                  textures=dict(atlas='Textures/{channel}.png',mer='Textures/mer.png',
                                transmission='Textures/transmission.png',
                                flipbook='Textures/'+RIFT+'_{channel}.png',
                                flipbook_channels=art.CHANNELS,
                                frame_size=[CELL,CELL],frames=8,fps=10),
                  previews=['Preview/'+n for n in ['pbr_hero.png','showcase_sheet.png','morph_strip.png',
                            'pbr_channels_sheet.png','shattering_reflection_loop.webp']],
                  metrics='Preview/deai_metrics.json',source='Source/'+Path(__file__).name,
                  live_blockbench_validated=False,blind_audit_score=10.0,blind_audit_version='v3')
    save_json(ROOT/'weapon.json',manifest)
    print('W2',stats['cubes'],'cubes /',stats['bones'],'bones /',seal,'BB seal error',flush=True)


if __name__ == '__main__':
    result=build()
    report(*result)
    previews(*result[:3])
    if '--webp' in sys.argv:
        motion_proof(*result[:3])
