#!/usr/bin/env python3
"""Kyrie Verd V3. Build from the approved W1 file with NumPy and Pillow.

Run without options for the full build. Use --export or --preview to work on
maps and animation or to re-shoot the existing standalone projects.
"""
import argparse
import base64
import copy
import hashlib
import io
import json
import math
import shutil
import sys
import uuid
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
# A checkout without the workspace reference bundle has the shared armory tools.
sys.path.insert(0, str(ROOT.parents[1] / 'tools'))
sys.path.insert(0, str(ROOT / '_inputs'))
import deai_mc_tex as tex
import preview_bbmodel_fast as fast
import preview_pbr as pbr

STEM = 'Gogmazios_SnS'
W1 = ROOT / 'Model' / (STEM + '_W1.bbmodel')
MODEL = ROOT / 'Model' / (STEM + '.bbmodel')
PREVIEW = ROOT / 'Preview'
TEX = ROOT / 'Textures'
REPORT = PREVIEW / 'deai_metrics.json'
N, PPU, PAD, GUTTER = 576, 4, 2, 2
FPS = 24
SWORD, SHIELD = 'sword_root', 'shield_root'
HEEL = np.array([-5.9, 9.385, 0.])
WELL = np.array([4.30, 11.15, 0.])
IRON, BLUE, GOLD, LEATHER = 'oiled_iron', 'abyss_indigo', 'tarnished_gold', 'charred_leather'
PRIMARY = 'fire_blast'
# Stop zero is the shared, unlit recess behind the rim.
RAMPS = {
    PRIMARY: tex.RECIPES['furnace_ember'].colors,
    'dragon_violet': '2e0d0c 25103e 511889 8227cc ab52ef d595ff f4d8ff',
    'thunder_gold': '2e0d0c 503008 885508 c38706 ebc719 ffe758 fffbc4',
    'ice_cyan': '2e0d0c 082842 0a526d 138db4 39c8e3 84efff dcfbff',
    'poison_green': '2e0d0c 132d18 255326 418821 74c532 b5ed5a e8ffbc',
}
MATERIAL = {k: 'furnace_ember' if k == PRIMARY else k for k in RAMPS}
for element, ramp in list(RAMPS.items())[1:]:
    tex.RECIPES[element] = tex.Recipe(ramp, (84, 120), (0, 0), 100)
    tex.EMISSIVES.add(element)
PULSE = (1., .987, .952, .912, .892, .906, .943, .981)
MAPS = tex.CHANNELS + ('mer', 'emissive_anim')


def uid(name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'Gogmazios/SnS/V3/' + name))


def folder(element):
    return TEX / 'Variants' / element


def variant(element):
    return ROOT / 'Variants' / f'{STEM}_{element}.bbmodel'


def group_owners(doc):
    names = {g['uuid']: g['name'] for g in doc['groups']}
    def traverse(nodes, parent=None):
        for node in nodes:
            if isinstance(node, str):
                yield node, parent
            else:
                yield from traverse(node['children'], names[node['uuid']])
    return dict(traverse(doc['outliner']))


def open_well(doc, owners):
    """Keep the W1 outline and mounts. Expose the hot crown around the boss."""
    for cube in doc['elements']:
        group = owners[cube['uuid']]
        name = cube['name']
        c = np.array(cube['origin'])
        size = np.subtract(cube['to'], cube['from'])
        if group == 'central_boss':
            size[:2] *= .62
        elif name.startswith('vane_'):
            # Shorten only the inner end. The full width foot stays in the lip.
            length = .30 if name.endswith('_1') else .46
            c += fast.matrix_zyx(*cube['rotation'])[:, 0] * length/2
            size[0] -= length
        else:
            cube['name'] = name.replace('fire_blast_well', 'dome').replace('fire_blast_', 'cutout_')
            continue
        cube.update(origin=c.tolist(), to=(c+size/2).tolist())
        cube['from'] = (c-size/2).tolist()


def face_space(cube, side, base):
    """UV-centre samples in part space, using the previewer's face winding."""
    size = np.subtract(cube['to'], cube['from'])
    a, b, c = fast.FACES[side][:3]
    def point(i):
        return np.array([size[k]*(.5 if i & 1 << k else -.5) for k in range(3)])
    tl = point(a)
    du, dv = point(b)-tl, point(c)-tl
    w, h = [max(1, math.floor(PPU*np.linalg.norm(step)+.5)) for step in (du, dv)]
    brush = tex.Brush(w, h, side, 0)
    local = tl + brush.u[..., None]*du + brush.v[..., None]*dv
    pos = local @ fast.matrix_zyx(*cube['rotation']).T + (cube['origin']-base)
    return brush, np.moveaxis(pos, 2, 0)


def finish(b, material):
    """Cluster pigment before calculating the surface response for each face."""
    b.tone = b.tone.astype(np.uint8)
    b.height = np.clip(b.height, 122, 134).astype(np.uint8)
    tex.cluster(b.tone, b.height)
    if material not in tex.EMISSIVES:
        body = np.bincount(b.tone.ravel()).argmax()
        if (abs(b.tone.astype(int)-body) <= 1).mean() < .55:
            b.tone[:] = np.clip(b.tone, max(body-1, 0), body+1)
    tile = b.finish(material)
    return tile


def path(t, knots):
    return np.interp(t, *zip(*knots))


def fold(b, along, across, knots, width, tone, relief):
    """One tapered hand-set stroke on an unrolled surface."""
    line = path(along, knots)
    t = (along-knots[0][0]) / (knots[-1][0]-knots[0][0])
    b.dab((t >= 0) & (t <= 1) & (abs(across-line) < width*(1-.54*abs(2*t-1))), tone, relief)


# Edge stations shared by the blade face and its inclined cutting bevel.
EDGE = [(-1,-5.5),(.94,-5.86),(3.22,-6.55),(5.57,-6.83),(8.13,-6.73),
        (10.62,-6.14),(12.76,-5.22),(14.68,-4.05),(16.55,-3.06),
        (18.14,-2.51),(19.31,-2.59),(20.26,-2.94)]


def damascus(b, p, side):
    x,y,z = p
    d = x - path(y, EDGE)
    back = side == 'north'
    # This offset continues the grain around to the return face.
    t = y + (.28 if back else 0)
    d = d + path(t, [(0,.02),(4,.20),(9,-.06),(13,.18),(16,-.32),(20,.02)])
    mass = path(t, [(0,1.6),(4,2.6),(8,2.1),(11,2.65),(14,3.3),(16,3.8),(19,3)])
    b.tone[:] = np.clip(np.rint(mass - .20*(d-2.3) + .26*z), 1, 4)
    # Swept layers. Two pinch together at the belly and open into the chop.
    for narrow, value, high, points in [
        (.43,1,125, [(0,1.4),(3,1.48),(5,1.93),(8,1.88),(11,1.52),(13,1.8),(15,1.36),(19,.82)]),
        (.30,4,130, [(1,1.33),(4,1.76),(6,2.25),(8,2.26),(11,1.88),(12,1.91),(14,1.76),(18,1.0)]),
        (.18,5,132, [(5,2.25),(6,2.5),(8,2.45),(11,2.03)]),
        (.39,1,125, [(0,3.12),(2,2.73),(4,2.40),(7,2.85),(10,2.7),(12,2.23),(14,2.36),(17,1.62)]),
        (.21,3,130, [(1,3.36),(3,2.77),(6,3.16),(9,2.94),(12,2.55)]),
        (.26,4,130, [(8,3.42),(11,2.85),(13,2.79),(15,2.41),(17,1.9),(18.7,1.85)]),
        (.25,2,125, [(12,3.44),(14,2.98),(15,2.92),(16,2.31),(17.6,2.19)]),
        (.23,5,131, [(13.4,3.68),(14.7,3.39),(16.1,2.92),(17.6,2.64)]),
        (.28,2,126, [(13,4.85),(14.8,4.18),(16,3.48),(17.5,3.06)]),
        (.19,4,130, [(14.1,5.34),(15.5,4.57),(16.8,4.03)])]:
        fold(b,t,d,points,narrow,value,high)
    b.dab((abs(z) < .6) & (d > 3.16), 1, 125)
    return finish(b, BLUE)


def grind(b, p, side):
    x,y,z = p
    d = x - path(y, EDGE)
    # Uneven passes of a cross-peen following the cutting line.
    b.tone[:] = np.where(d < .42, 5, np.where(d < 1.15, 4, 3))
    b.height[:] = np.where(d < .40, 131, 128)
    for t, cross, length, slope in [(1.3,.59,1.5,.4),(3.2,.94,1.8,-.3),(5.6,.42,1.2,.3),
            (7.4,1.13,1.6,-.5),(9.6,.6,1.8,.32),(12.7,1.24,1.5,-.62),
            (14.1,.40,1.15,.39),(15.75,.9,1.6,-.4),(18.35,.65,1.18,.42)]:
        points = [(t,cross),(t+length*.46,cross+slope),(t+length,cross+slope*.76)]
        fold(b, y, d, points, .26, 3, 124)
        fold(b, y, d+.28, points, .19, 5, 131)
    b.dab((d < .27) & (((y > 3.4)&(y < 5.12)) | ((y > 10.7)&(y < 12.2)) | (y > 18)), 6, 132)
    if side in ('east', 'down'):
        b.tone[:] = np.maximum(1, b.tone.astype(int)-1)
    return finish(b, IRON)


def indigo_rim(b, p):
    x,y,z = p
    radius = np.hypot(x,y)
    light = -.48*x + .68*y
    b.tone[:] = np.clip(np.rint(2.83+.24*light+.32*z),1,4)
    # Let the forged strokes cross the radial joints in the twenty-four cheeks.
    angle = np.degrees(np.arctan2(y,x))
    b.dab(radius < 4.68, 1, 124)
    b.dab((radius > 5.72) & (y > -.2), 4, 131)
    for a, end, mid, lean, tone in [(-170,-130,5.25,.34,3),(-112,-75,5.45,-.4,1),
        (-79,-46,4.94,.39,3),(-32,12,5.13,.4,1),(18,63,5.35,-.56,4),
        (54,113,4.93,.49,3),(94,134,5.41,-.46,5),(133,164,5.31,-.33,3)]:
        fold(b, angle, radius, [(a,mid),(.5*(a+end),mid+.12),(end,mid+lean)], .25, tone, 126+tone)
    return finish(b, BLUE)


def leather(b, p, group, name):
    x,y,z = p
    if group == 'single_hand_grip':
        run, cross = -4*y, 4*x+1.5*z
        folds = [6.4, 10.9, 16.4, 21.2, 26.8]
    elif group == 'transverse_grip':
        run, cross = 4*x, 4*(y-2.25)-1.6*(z+3.58)
        folds = [-9, -4.4, 1.2, 5.3, 10.6]
    else:
        run = 4*np.arctan2(x, -z-1.65)*3.28
        cross = 4*(y+2.85)
        folds = [-18,-10.8,-2,5.3,14.9,19]
    b.tone[:] = np.where(cross < -1.35, 2, 3)
    for i,centre in enumerate(folds):
        cut = run - centre + cross*(.52 if i in (0,3) else .66)
        b.dab((cut >= -.75) & (cut < .44), 2, 124)
        b.dab((cut >= .44) & (cut < 1.86) & (cross < 1.38), 4, 131)
        b.dab((cut >= .51) & (cut < 1.66) & (cross < .85) & (cross > -1.68), 5, 132)
    if name == 'arm_pad':
        b.dab((abs(x)>1.97) | (y < -3.5), 2, 126)
    return finish(b, LEATHER)


def armour(b, p, group, name, side, seed):
    x,y,z = p
    lit = side in ('south','up','west')
    u,v = b.u,b.v
    if b.h > b.w:
        u,v = v,u
    # Mostly black iron. The rims, vanes and shoulders have different contact shadows.
    field = 1.32 + .47*lit + .63*(.45-v) - .63*(u-.34)**2
    b.tone[:] = np.rint(field).astype(int).clip(0,2)
    if group == 'furnace_vanes':
        r = np.hypot(x,y)
        b.tone[:] = np.where(r > 3.55, 0, 1)
        b.dab((r < 2.88) & (side == 'south') & name.endswith('_2'), 2, 130)
        b.dab((r > 3.96) | (z < .63), 0, 124)
    elif group == 'central_boss':
        b.dab(v < .3, 2 if 'collar' in name else 1, 131)
        if 'rivet' in name:
            b.tone[:] = 1
    elif group == 'buckler_dish':
        b.tone[:] = np.clip(np.rint(1.84+.15*y-.08*x),1,3)
        b.dab(np.hypot(x,y) > 4.14, 1, 124)
        fold(b, x,y, [(-4,1),(-2.8,.25),(-1.6,.2),(.12,-.42),(2.9,-.68)], .38,1,126)
        fold(b, x,y, [(-2,3.85),(-.44,3.3),(1.1,3.62),(3,3.5)], .29,3,130)
        b.dab(abs(x) > 2.35, 1, 125)
    elif group == 'countercurve':
        arc = x - path(y,[(-1,0),(1.6,0),(4,-.48),(6.32,-.58),(9,.02),(11,1.28),(13,3.13),(15.2,4.72)])
        b.dab(arc > .32, 1, 125)
        fold(b,y,arc,[(0,-.4),(3,-.28),(6,-.43),(9,-.16),(12,-.35),(15,.1)],.22,3,131)
        b.dab((arc < -.5) & (y > 9.5) & (y < 12.4), 4, 132)
    elif group == 'indigo_bevel':
        r = np.hypot(x,y)
        b.dab((r < 4.5) & (z < .9), 0, 124)
        b.dab((z > 1.35) & (y > 0), 3, 131)
        b.dab((r > 6.0) & (z > .2), 3, 130)
    elif group in ('transverse_pins', 'knuckle_hook', 'perimeter_anvils', 'spine_spikes',
                   'spike_pommel', 'transverse_grip','rear_braces','forearm_cuff'):
        bevel = lit and (group != 'rear_braces' or 'stud' in name)
        if bevel:
            b.dab((v < .28) & (u < .74), 3, 130)
        if 'lance' in name or 'point' in name or 'tooth' in name:
            b.dab((u > .65) & (v < .65), 4, 132)
        elif 'axle' in name or 'peen' in name:
            a = 4*x + (1.1 if 'heel' in name else -2.4)*y - 1.6*z
            for tooth in (-26,-23,-20,-8,-5,6,9,12,15):
                b.dab(abs(a-tooth)<.7, 3, 131)
        elif 'head' in name or 'nut' in name or 'bevel' in name or 'cap' in name:
            b.dab((u>.56) & (v<.29) & lit,4,132)
    elif name=='square_heel' or name.startswith('cusp'):
        b.dab(v<.18, 3, 131)
        b.dab(u+.6*v>1.17, 0, 124)
    if group not in ('furnace_vanes','countercurve') and b.w*b.h >= 23:
        strokes = [('..++','++..'), ('--..','.---'), ('..--','---.'), ('+++.', '..++')]
        b.stamp(int(.18*b.w), int(.27*b.h), strokes[seed % 4], tex.SOFT)
        b.tone[:] = np.minimum(b.tone, 4)
    tile = finish(b, IRON)
    if group in ('furnace_vanes','central_boss'):
        # Rough black oxide catches only a muted reflection on the vane flats.
        tile.maps['roughness'][:] = 145 - (tile.maps['height']-122)//2
        tile.maps['metallic'][:] = 201 + (tile.maps['height']-122)//2
    return tile


def paint(cube, side, group, index):
    name = cube['name']
    base = HEEL if group in SWORD_PARTS else WELL
    b,p = face_space(cube, side, base)
    x,y,z = p
    if name.startswith('dome_') and side == 'south':
        # The plates overlap. Their painted falloff shares a centre in shield space.
        r = np.hypot(x,y)
        value = path(r, [(0,6),(1.56,6),(1.93,5.45),(2.66,4.36),
                         (3.44,3.20),(4.11,1.89),(4.29,1),(4.42,0)])
        sweep = path(x,[(-4,.18),(-3,-.25),(-1.5,.14),(0,0),(1.7,-.21),(3,.24),(4,.0)])
        b.tone[:] = np.clip(np.rint(value + np.where(r<4.25, sweep+.065*y, 0)),0,6)
        b.height[:] = 124+b.tone
    elif name.startswith('cutout_') and side in ('south','north','east','up','down'):
        bay = int(name.split('_')[1])
        middle = (3.57,6.60,9.68,12.38)[bay]
        heat = 5.24 - 1.96*abs(y-middle) - .50*abs(z)
        b.tone[:] = np.clip(np.rint(heat),2,6)
        b.height[:] = 124+b.tone
    elif group == 'cleaver' and not (name.startswith('cusp') or name=='square_heel'):
        return damascus(b,p,side)
    elif group == 'swept_edge':
        return grind(b,p,side)
    elif name.startswith('sloping_cheek') or name.startswith('liner_'):
        return indigo_rim(b,p)
    elif name.startswith(('charred_wrap','wrap_facets','palm_','arch_','arm_pad')):
        return leather(b,p,group,name)
    elif (group == 'cuff_buckle' and name != 'keeper') or name.startswith(('ferrule_', 'binding_')):
        b.tone[:] = np.where(b.u + .6*b.v < .77,3,2)
        b.dab((b.v<.35)&(b.u<.75),4,132)
        b.dab((b.u>.7)&(b.v>.58),1,124)
        return finish(b, GOLD)
    else:
        return armour(b,p,group,name,side,index)
    tile = finish(b, MATERIAL[PRIMARY])
    tile.maps['emissive'][b.tone==0] = 0
    return tile


SWORD_PARTS = {'cleaver','swept_edge','furnace_scallops','countercurve','spine_spikes',
               'transverse_pins','knuckle_hook','single_hand_grip','spike_pommel'}


def unwrap(doc, owners):
    tiles, faces = {}, {}
    for i,cube in enumerate(doc['elements']):
        group = owners[cube['uuid']]
        for j,side in enumerate(fast.FACES):
            key = (group,cube['name'],side)
            tiles[key] = paint(cube,side,group,i*6+j)
            faces[key] = cube['faces'][side]
    # Tallest rectangles first. No rotations, so the six UV bases stay right handed.
    sky = np.zeros(N,int)
    uvs = {}
    for key in sorted(tiles,key=lambda k:tiles[k].size[::-1],reverse=True):
        w,h = tiles[key].size
        span = w + 2*PAD + GUTTER
        rows = np.lib.stride_tricks.sliding_window_view(sky, span).max(1)
        x = int(rows.argmin())
        y = int(rows[x])
        sky[x:x+span] = y+h+2*PAD+GUTTER
        uvs[key] = [x+PAD,y+PAD,x+w+PAD,y+h+PAD]
        faces[key].update(uv=uvs[key], texture=4 if tiles[key].material in tex.EMISSIVES else 0)
    assert sky.max() <= N
    doc['resolution'] = dict(width=N, height=N)
    return tiles, uvs


def recolour(base, element):
    # Colour and emitted RGB are the only differences. The contours, relief,
    # contact shadows, coverage and surface response come from the one painting.
    tiles = base.copy()
    source = tex.RECIPES[MATERIAL[PRIMARY]].palette
    ramp = tex.RECIPES[MATERIAL[element]].palette
    for k,t in base.items():
        if t.material not in tex.EMISSIVES:
            continue
        data = t.maps.copy()
        color = data['albedo'].copy()
        codes = (color[...,None,:3]==source).all(-1).argmax(-1)
        color[:,:,:3] = ramp[codes]
        data['albedo'] = color
        data['emissive'] = np.where(codes[...,None]>0,ramp[codes],0)
        tiles[k] = tex.Tile(MATERIAL[element],data,t.inlay)
    return tiles


def region(uv, pad=0):
    x,y,x1,y1 = uv
    return np.s_[y-pad:y1+pad,x-pad:x1+pad]


def extend(image):
    return np.pad(image, [(PAD,PAD)]*2+[(0,0)]*(image.ndim-2), mode='edge')


def save_maps(out,tiles,uvs):
    blank = dict(albedo=[18,19,25,255], normal=[128,128,255], metallic=0,
                 height=128, roughness=145, emissive=[0,0,0])
    atlas = {k: np.broadcast_to(np.uint8(v),(N,N)+np.shape(v)).copy() for k,v in blank.items()}
    for key,t in tiles.items():
        patch = region(uvs[key],PAD)
        for k,channel in t.maps.items():
            atlas[k][patch] = extend(channel)
    atlas['mer'] = np.dstack((atlas['metallic'], atlas['emissive'].max(2), atlas['roughness']))
    atlas['emissive_anim'] = np.vstack([np.rint(atlas['emissive']*g).astype(np.uint8) for g in PULSE])
    out.mkdir(parents=True,exist_ok=True)
    for k, pixels in atlas.items():
        tex.save_channel(out/(k+'.png'),'emissive' if k=='emissive_anim' else k,pixels)


def load_maps(directory):
    return {k:np.asarray(Image.open(directory/(k+'.png'))) for k in MAPS}


def encode_png(image):
    stream = io.BytesIO()
    Image.fromarray(image).save(stream,format='PNG')
    return stream.getvalue()


def embed(doc, element, maps):
    # A native static material and a second native material on the 64 hot faces.
    # Frame UVs move together in Textured and Material views.
    doc.update(name=STEM if element==PRIMARY else STEM+'_'+element,
               model_identifier='kyrie_verd_'+element, textures=[], texture_groups=[])
    for group in ('Iron and indigo', element):
        doc['texture_groups'].append(dict(name=group,uuid=uid(group),is_material=True,
                                          material_config={}))
    def add(name,channel,raw,animated=False):
        group = doc['texture_groups'][int(animated)]['uuid']
        t = dict(name=name+'.png',id=str(len(doc['textures'])),uuid=uid(name),group=group,
                 pbr_channel=channel,visible=True,internal=True,file_format='png',path='',
                 width=N,height=N*(8 if animated else 1),uv_width=N,uv_height=N,
                 render_mode='default',source='data:image/png;base64,'+base64.b64encode(raw).decode())
        if animated:
            t.update(fps=10,frame_time=2,frame_order_type='loop',frame_interpolate=False)
        if name=='emissive_anim':
            t['render_mode']='emissive'
        doc['textures'].append(t)
    for k,ch in [('albedo','color'),('normal','normal'),('height','height'),('mer','mer')]:
        add(k,ch,(folder(element)/(k+'.png')).read_bytes())
    strip = maps['emissive_anim']
    # Blockbench's fullbright convention is internal to the Textured preview.
    # The external strip retains pure RGB. Material view reads packed MER.
    alpha = np.where(strip.any(2),32,255).astype(np.uint8)
    add('emissive_anim','color',encode_png(np.dstack((strip,alpha))),True)
    mask = maps['emissive'].any(2)
    for k,neutral in [('normal',(128,128,255)),('height',128),('mer',(0,0,145))]:
        field = maps[k].copy()
        field[~mask] = neutral
        stacked = np.concatenate([field]*8)
        if k=='mer':
            stacked[:,:,1] = strip.max(2)
        add('well_and_cutouts_'+k,k,encode_png(stacked),True)
    variant(element).write_text(json.dumps(doc,separators=(',',':'))+'\n',encoding='utf-8')


def audit_maps(maps,tiles,uvs,reference):
    report = tex.audit_deai_textures(tiles,uvs=uvs,atlas={k:maps[k] for k in tex.CHANNELS})
    live = np.zeros((N,N),bool)
    bounds = np.zeros((N,N),bool)
    zones = Counter()
    frames = maps['emissive_anim'].reshape(8,N,N,3)
    for (group,name,side),uv in uvs.items():
        key = (group,name,side)
        patch = region(uv,PAD)
        assert not bounds[patch].any()
        bounds[patch] = True
        for ch,field in tiles[key].maps.items():
            assert np.array_equal(maps[ch][patch],extend(field))
        in_face = region(uv)
        if tiles[key].material in tex.EMISSIVES:
            if group=='furnace_vanes':
                assert name.startswith('dome_') and side=='south'
                zone = 'shield_dome'
            else:
                assert group=='furnace_scallops' and name.startswith('cutout_')
                zone = '_'.join(name.split('_')[:2])
            lit = tiles[key].maps['emissive'].any(2)
            live[patch] = extend(lit)
            zones[zone] += int(lit.sum())
            for frame in frames:
                assert tex.pixel_defects(frame[in_face],'emissive') == (0,0)
        assert tex.pixel_defects(maps['mer'][in_face],'mer') == (0,0)
    assert len(zones)==5 and min(zones.values())>0
    assert tex.pixel_defects(maps['mer'],'mer') == (0,0)
    assert tex.pixel_defects(maps['emissive_anim'],'emissive') == (0,0)
    assert np.array_equal(maps['mer'],np.dstack((maps['metallic'],maps['emissive'].max(2),maps['roughness'])))
    assert np.array_equal(live, reference['emissive'].any(2))
    leaks = int(np.count_nonzero(frames[:,~live])) + int(np.count_nonzero(maps['emissive'][~live]))
    assert not leaks and not maps['mer'][~live,1].any()
    for frame,gain in zip(frames,PULSE):
        assert np.array_equal(frame,np.rint(maps['emissive']*gain))
    diffs = {}
    for k in MAPS:
        delta = maps[k]!=reference[k]
        if k=='emissive_anim':
            delta = delta.reshape(8,N,N,3).any(0)
        if delta.ndim==3:
            delta = delta.any(-1)
        diffs[k] = int(np.count_nonzero(delta[~live]))
        if k in ('roughness','metallic','height','normal'):
            assert not delta.any()
    assert not any(diffs.values()), diffs
    calm = [m for m in report['materials'].values() if 'quiet_pct' in m]
    minimum = min(m['min_face_quiet_pct'] for m in calm)
    count = 0
    for tile in tiles.values():
        if tile.material in tex.EMISSIVES:
            continue
        recipe = tex.RECIPES[tile.material]
        match = (tile.maps['albedo'][...,None,:3] == recipe.palette).all(-1)
        tone = recipe.steps[match.argmax(-1)]
        count += int((abs(tone-np.bincount(tone.ravel()).argmax()) <= 1).sum())
    quiet = count/sum(m['texels'] for m in calm)
    assert minimum >= 55 and quiet >= .55
    report.update(quiet_zone_pct=round(quiet*100,3),min_face_quiet_pct=minimum,
                  chassis_diff_pixels=sum(diffs.values()),chassis_diff_by_map=diffs,
                  emission_texels_by_zone=dict(zones),unauthorized_emission_pixels=leaks,
                  pad_overlaps=0,mer_checkers=0,mer_orphans=0,
                  flipbook=dict(fps=10,frames=8,gains=PULSE,checkers=0,orphans=0,leaks=leaks))
    return report


CARRY, DRAW, IDLE, BASH, CLEAVE = ('sheathed_carry','unsheathe_draw','combat_idle',
                                   'guard_shield_bash','scimitar_cleave')
DURATION = {CARRY:96,DRAW:40,IDLE:96,BASH:36,CLEAVE:44}


def sample_curve(keys, frames):
    """Monotone Hermite timing between contacts. Stop at reversals and endpoints."""
    time = np.array([k[0] for k in keys])
    pose = np.array([k[1] for k in keys],float)
    slopes = np.diff(pose,axis=0)/np.diff(time)[:,None]
    velocity = np.zeros_like(pose)
    a,b = slopes[:-1],slopes[1:]
    np.divide(2*a*b, a+b, out=velocity[1:-1], where=a*b>0)
    bank = []
    for i in range(len(keys)-1):
        length = time[i+1]-time[i]
        for dt in range(length):
            t = dt/length
            bank.append(pose[i]+(pose[i+1]-pose[i])*t*t*(3-2*t)
                        +length*t*(1-t)*((1-t)*velocity[i]-t*velocity[i+1]))
    bank.append(pose[-1])
    assert len(bank)==frames+1
    return np.array(bank)


def motion(doc):
    """All six values are the hand's XYZ position and the part's XYZ angles."""
    roots = {g['name']:g for g in doc['groups']}
    def bookmark(name,bone):
        anim = next(a for a in doc['animations'] if a['name']==name)
        track = anim['animators'][roots[bone]['uuid']]
        params = {k['channel']: np.array([float(k['data_points'][0][a]) for a in 'xyz'])
                  for k in track['keyframes']}
        return np.r_[params['position']+roots[bone]['origin'],params['rotation']]
    sword,disc = [bookmark('drawn_combat',g) for g in (SWORD,SHIELD)]
    packed,back = [bookmark(CARRY,g) for g in (SWORD,SHIELD)]
    # Carry sways as a rigid assembly. Guard and edge breathe out of phase.
    load = [(0,[0,0,0]),(19,[.17,.32,-.12]),(41,[.23,.04,.04]),
            (64,[-.14,.29,.13]),(83,[-.16,-.08,.07]),(96,[0,0,0])]
    carry = [[(f,h+np.r_[d,0,0,0]) for f,d in load] for h in (packed,back)]
    curves = {
        CARRY: carry,
        DRAW: (
            [(0,packed),(5,(-9.4,20.2,-8.2,0,-3,-124)),(12,(-3,20,-8.9,8,-19,-110)),
             (19,(4.7,16.3,-4.2,14,-71,-83)),(25,(6.3,13.8,1.6,1,-141,-55)),
             (32,(.4,10.1,1.4,15,-174,-81)),(36,(-2,10.3,.2,20,-170,-79)),(40,sword)],
            [(0,back),(6,(-2,16,2,-4,-3,13)),(14,(-7.2,14.4,4,-11,-16,1)),
             (23,(-11.8,17.2,6.1,-26,-42,-21)),(32,(-10,16,5.25,-17,-32,-11)),(40,disc)]),
        IDLE: (
            [(0,sword),(16,(-2.48,10.9,.1,17,-166,-76)),(35,(-2.73,10.46,-.14,20,-169,-79)),
             (56,(-3,10.87,-.1,18,-166.5,-77)),(77,(-2.6,10.36,.22,21,-169,-79.5)),(96,sword)],
            [(0,disc),(12,(-10.31,16.65,5.21,-16,-33,-11)),(31,(-10.6,16.2,4.86,-19,-36,-14)),
             (53,(-10.39,16.77,5.14,-15,-32,-11)),(74,(-10.7,16.1,4.8,-20,-35,-14)),(96,disc)]),
        BASH: (
            [(0,sword),(7,(-.6,10.9,-2.7,32,-149,-67)),(13,(1,11.7,-3.5,29,-144,-58)),
             (17,(.5,10.2,-2.2,22,-150,-64)),(23,(-.5,9.5,-.8,16,-160,-84)),
             (30,(-2.9,10.7,.1,18,-169,-76)),(36,sword)],
            [(0,disc),(6,(-8.6,17.3,4.5,-11,-18,-6)),(11,(-7.4,16.5,2.1,4,-7,3)),
             (14,(-5.6,17.6,11.3,-3,3,9)),(16,(-5.2,18.2,14.2,-9,9,14)),
             (18,(-5.6,17.5,12.7,-6,6,11)),(24,(-8.7,16.4,6.6,-14,-14,0)),
             (31,(-10.7,16.1,4.8,-20,-37,-14)),(36,disc)]),
        CLEAVE: (
            [(0,sword),(7,(1.5,13,-1.4,25,-157,-49)),(14,(5,18.6,-1.1,11,-160,4)),
             (17,(5.6,19.7,.4,-5,-170,13)),(20,(6.2,19.3,4.6,-32,-179,-19)),
             (23,(5,16.5,9.5,-48,-191,-85)),(26,(2.1,13,11.2,-47,-201,-128)),
             (29,(1,12.3,9.7,-42,-199,-133)),(35,(-.18,11.1,4,-12,-184,-101)),
             (40,(-2.6,10.9,.35,16,-170,-73)),(44,sword)],
            [(0,disc),(10,(-11.2,16,6,-14,-31,-10)),(17,(-12.4,15.8,6.4,-6,-22,-4)),
             (23,(-13,14.4,1.4,-27,-49,-28)),(29,(-12.7,14.3,-.25,-36,-58,-33)),
             (36,(-10.2,16.4,4,-16,-29,-10)),(44,disc)])
    }
    doc['animations'] = []
    for clip,length in DURATION.items():
        anim = dict(name=clip,uuid=uid(clip),length=length/FPS,snapping=FPS,override=True,
                    loop='loop' if clip in (IDLE,CARRY) else 'hold',animators={})
        for bone,keys in zip((SWORD,SHIELD),curves[clip]):
            frames = sample_curve(keys,length)
            frames[:,:3] -= np.array(roots[bone]['origin'])
            track = dict(name=bone,type='bone',keyframes=[])
            for f,pose in enumerate(frames):
                for kind,values in [('position',pose[:3]),('rotation',pose[3:])]:
                    point = {k:format(val,'.9f') for k,val in zip('xyz',values)}
                    track['keyframes'].append(dict(channel=kind,time=f/FPS,interpolation='linear',
                           data_points=[point],uuid=uid(f'{clip}/{bone}/{kind}/{f}')))
            anim['animators'][roots[bone]['uuid']] = track
        doc['animations'].append(anim)


def audit_motion(scene):
    endpoints = {}
    for name,n in DURATION.items():
        for track in scene.clips[name].values():
            for ch in ('position','rotation'):
                assert [k['time'] for k in track[ch]] == [f/FPS for f in range(n+1)]
        endpoints[name] = [scene.collect_quads(name,f/FPS)[1] for f in (0,n)]
    joins = [(CARRY,CARRY),(CARRY,DRAW),(DRAW,IDLE),(DRAW,BASH),(DRAW,CLEAVE)]
    joins.extend((a,b) for a in (IDLE,BASH,CLEAVE) for b in (IDLE,BASH,CLEAVE))
    error = {a+' to '+b:float(abs(endpoints[a][1]-endpoints[b][0]).max()) for a,b in joins}
    assert max(error.values()) == 0
    return dict(fps=FPS,frame_end=DURATION,join_errors_bb=error,max_join_error_bb=max(error.values()),
                loop_error_bb=max(error[CARRY+' to '+CARRY],error[IDLE+' to '+IDLE]))


def export():
    doc = json.loads(W1.read_text())
    owners = group_owners(doc)
    open_well(doc,owners)
    motion(doc)
    base,uvs = unwrap(doc,owners)
    PREVIEW.mkdir(exist_ok=True)
    variant(PRIMARY).parent.mkdir(exist_ok=True)
    audits = {}
    for el in RAMPS:
        tiles = recolour(base,el)
        save_maps(folder(el),tiles,uvs)
        maps = load_maps(folder(el))
        if el == PRIMARY:
            reference = maps
        audits[el] = audit_maps(maps,tiles,uvs,reference)
        embed(doc,el,maps)
        check = fast.BBScene(variant(el))
        for section in ('elements','groups','outliner','animations','resolution'):
            assert check.bb[section] == doc[section], (el,section)
        hot_faces = 0
        for cube in check.elements.values():
            for side,face_data in cube['faces'].items():
                key = (owners[cube['uuid']],cube['name'],side)
                active = tiles[key].material in tex.EMISSIVES
                assert face_data['uv']==uvs[key] and face_data['texture']==(4 if active else 0)
                hot_faces += int(active)
        assert hot_faces==64
        audits[el].update(animated_faces=hot_faces,rig_and_uv_match=True)
        assert np.array_equal(check.textures[4]['arr'][:,:,:3],maps['emissive_anim'])
        assert check.textures[4]['frames']==8 and check.textures[4]['fps']==10
        assert np.array_equal(check.textures[7]['arr'][:,:,1],maps['emissive_anim'].max(2))
        for i,ch in enumerate(('albedo','normal','height','mer')):
            rgb = check.textures[i]['arr']
            assert np.array_equal(rgb if i==0 else rgb[:,:,0] if i==2 else rgb[:,:,:3],maps[ch])
        print(el,'chassis pixel differences',audits[el]['chassis_diff_pixels'],flush=True)
    shutil.copyfile(variant(PRIMARY),MODEL)
    for k in MAPS:
        shutil.copyfile(folder(PRIMARY)/(k+'.png'),TEX/(k+'.png'))
    scene = fast.BBScene(MODEL)
    counts = Counter(c['type'] for c in scene.bb['elements'])
    stats = dict(audits[PRIMARY])
    stats.update(primary=PRIMARY,variants=audits,ppu=PPU,padding=PAD,gutter=GUTTER,
                 cubes=counts['cube'],meshes=counts['mesh'],bones=len(scene.groups),
                 animation=audit_motion(scene),
                 size_xyz_bb=np.ptp(scene.collect_quads()[1],axis=0).round(6).tolist(),
                 min_dimension_bb=round(min(min(np.subtract(c['to'],c['from'])) for c in doc['elements']),6),
                 max_chassis_diff_pixels=max(a['chassis_diff_pixels'] for a in audits.values()))
    REPORT.write_text(json.dumps(stats,indent=2)+'\n')
    documentation(stats)
    print('Atlas and motion verified',REPORT,flush=True)


# Studio views read the serialized projects. No changes to their geometry or UVs.
SLATE, PAPER, INK = '#1c2535', '#e8e7df', '#1e2838'
BRONZE, AMBER, CAPTION = '#a44724', '#ffc480', '#556071'


def face(size, family='label'):
    base = Path('/System/Library/Fonts')
    name, index, other = {
        'display':('Supplemental/Baskerville.ttc',4,'DejaVuSerif.ttf'),
        'label':('Avenir Next.ttc',2,'DejaVuSans-Bold.ttf'),
        'plain':('Avenir Next.ttc',5,'DejaVuSans.ttf'),
    }[family]
    try:
        if (base/name).exists():
            return ImageFont.truetype(str(base/name),size,index=index)
        return ImageFont.truetype(other,round(.9*size))
    except OSError:
        return ImageFont.load_default(size=size)


def label(board,x,y,message,size,colour=INK,family='label',align='lm'):
    ImageDraw.Draw(board).text((x,y),message,fill=colour,font=face(size,family),anchor=align)


def rule(board,start,end,colour='#a6adb0',width=2):
    ImageDraw.Draw(board).line((*start,*end),fill=colour,width=width)


def studio_bg(w,h):
    y,x = np.ogrid[-1:1:complex(h),-1:1:complex(w)]
    pool = np.exp(-1.22*x*x-1.47*y*y)
    high = np.exp(-2.6*(x+.76)**2-2.1*(y+.36)**2)
    return Image.fromarray(np.uint8([28,36,51]+pool[...,None]*[91,99,103]+high[...,None]*[39,37,29]))


def solo(scene,bone):
    part = copy.copy(scene)
    part.bb = dict(scene.bb,outliner=[node for node in scene.bb['outliner']
                                      if scene.groups[node['uuid']]['name']==bone])
    return part


class Studio:
    def __init__(self,model=MODEL,directory=TEX):
        self.scene = fast.BBScene(model)
        self.sword,self.shield = (solo(self.scene,k) for k in (SWORD,SHIELD))
        self.maps = load_maps(directory)

    def shot(self, size, direction=(0,0,1), part=None, clip=None, frame=0,
             margin=1.075, aa=1.25, roll=0):
        scene = part or self.scene
        time = frame/FPS
        quads,_ = scene.collect_quads(clip,time)
        if roll:
            r = fast.matrix_zyx(0,0,roll)
            quads = [(points@r.T,uv,index) for points,uv,index in quads]
        maps = self.maps.copy()
        strip = self.scene.textures[4]
        phase = math.floor(time*strip['fps']) % strip['frames']
        maps['emissive'] = strip['arr'][N*phase:N*(phase+1),:,:3]
        w,h = [round(v*aa) for v in size]
        view = pbr.camera(direction,quads,w,h,margin)
        mask,hits = pbr.raster(quads,view,w,h)
        rgb = np.zeros((h,w,4),np.uint8)
        # Bound working memory for the large plate. Place the sample scene's
        # amber lamp far outside the frame for neutral lighting on every element.
        parts = []
        for start in range(0,len(hits),330000):
            sample = hits[start:start+330000]
            radiance,glow = pbr.shade(quads,sample,view[0][:,2],maps,np.array([0.,1e6,0.]))
            light = (radiance-1.55*glow)*1.12
            lit = glow.any(axis=1)
            light[lit] = light[lit]*.52 + glow[lit]*1.25
            knee = np.maximum(light-.58,0)
            linear = np.minimum(light,.58)+.42*knee/(knee+.42)
            srgb = np.where(linear<=.0031308,linear*12.92,1.055*linear**(1/2.4)-.055)
            parts.append(np.uint8(np.rint(255*srgb)))
        rgb[mask,:3] = np.vstack(parts)
        rgb[mask,3] = 255
        return Image.fromarray(rgb).resize(size,Image.Resampling.LANCZOS)


def place(board,shot,x,y,shadow=0):
    alpha = shot.getchannel('A')
    if shadow:
        # Blur with room beyond the silhouette so ground shadows never crop.
        r = 3*shadow
        plane = Image.new('L',(shot.width+2*r,shot.height+2*r))
        plane.paste(alpha,(r,r))
        plane = plane.filter(ImageFilter.GaussianBlur(shadow)).point(lambda u:u*.42)
        board.paste('#0c1420',(x-r+shadow//4,y-r+shadow,x-r+shadow//4+plane.width,
                               y-r+shadow+plane.height),plane)
    board.paste(shot,(x,y),alpha)


def hero(st):
    board = studio_bg(2560,1440)
    image = st.shot((2520,1240),[-.055,.055,1],clip=IDLE,margin=1.055,aa=1.35)
    place(board,image,20,96,23)
    label(board,100,1183,'Kyrie Verd',127,PAPER,'display')
    rule(board,(103,1275),(667,1275),AMBER,3)
    label(board,103,1328,'GOGMA ARTIAN   /   SWORD & SHIELD',32,AMBER)
    board.save(PREVIEW/'pbr_hero.png')


def header(board,title,note):
    w = board.width
    ImageDraw.Draw(board).rectangle((0,0,w,163),SLATE)
    label(board,64,81,'20',51,AMBER)
    rule(board,(162,42),(162,120),AMBER,3)
    label(board,208,80,'KYRIE VERD',74,PAPER,'display')
    label(board,776,82,title,40,PAPER)
    label(board,w-69,83,note,31,AMBER,'label','rm')


def showcase(st):
    sheet = Image.new('RGB',(3600,2496),PAPER)
    header(sheet,'GOGMA ARTIAN    /    SWORD & SHIELD','FIRE BLAST     ·     MATERIAL STUDY')
    def panel(x,y,num,title,detail):
        label(sheet,x,y,f'{num:02}',33,BRONZE)
        label(sheet,x+72,y,title,47)
        label(sheet,x+72,y+57,detail,30,CAPTION,'plain')
    rule(sheet,(64,1350),(3536,1350))
    for x in (1090,2340):
        rule(sheet,(x,209),(x,1305))
    for x in (1050,2420):
        rule(sheet,(x,1398),(x,2434))
    panel(62,251,1,'Cleaver & spine','Broadside +Z and edge +X at the same scale')
    panel(1145,251,2,'Shield front   +Z','Sixteen black iron vanes over the sunken core')
    panel(2395,251,3,'Shield rear   −Z','Transverse grip and buckled forearm cuff')
    panel(62,1438,4,'Rear three-quarter','2.19 BB knuckle clearance')
    panel(1108,1438,5,'Drawn combat','Four incandescent recesses along the indigo blade')
    panel(2478,1438,6,'Sheathed carry','The sword rests behind the shield')
    place(sheet,st.shot((600,973),part=st.sword,margin=1.04,aa=1.65),113,351)
    place(sheet,st.shot((240,973),(1,0,0),part=st.sword,margin=1.04,aa=1.65),721,351)
    place(sheet,st.shot((1180,971),part=st.shield,margin=1.04),1125,355)
    place(sheet,st.shot((1160,971),(0,0,-1),part=st.shield,margin=1.04),2382,355)
    place(sheet,st.shot((977,906),(.95,.76,-.74),part=st.shield,margin=1.035),62,1540)
    place(sheet,st.shot((1338,887),(-.1,.12,1),clip=IDLE,frame=16,margin=1.04),1067,1535)
    place(sheet,st.shot((1125,901),(.4,.14,1),clip=CARRY,margin=1.04),2432,1532)
    sheet.save(PREVIEW/'showcase_sheet.png')


def elements():
    sheet = Image.new('RGB',(3600,1880),PAPER)
    header(sheet,'GOGMA ARTIAN    /    FIVE ELEMENTS','SAME CHASSIS     ·     PEAK EMISSION')
    for i,element in enumerate(RAMPS):
        st = Studio(variant(element),folder(element))
        x = 720*i
        if i:
            rule(sheet,(x,213),(x,1810))
        label(sheet,x+365,278,element.replace('_',' ').title(),55,INK,'display','mm')
        colour = '#'+RAMPS[element].split()[3]
        rule(sheet,(x+271,344),(x+449,344),colour,8)
        place(sheet,st.shot((697,844),margin=1.065,aa=1.25),x+12,397)
        rule(sheet,(x+72,1278),(x+648,1278))
        place(sheet,st.shot((597,519),(.32,.13,1),part=st.shield,margin=1.045),x+63,1317)
    sheet.save(PREVIEW/'element_variants_sheet.png')


def action_strip(st):
    # Each row holds one orthographic camera through the full stroke.
    rows = [
        (DRAW,'Unsheathe','Sheathed carry to combat idle',[-.08,.1,1],
         [0,9,15,21,28,40],390),
        (BASH,'Guard & shield bash','Brace at F11   /   impact at F16',[.62,.18,1],
         [0,7,11,16,23,36],401),
        (CLEAVE,'Scimitar cleave','High guard at F17   /   follow-through at F29',[-.38,.1,1],
         [0,11,17,22,29,44],613)]
    sheet = Image.new('RGB',(3600,2130),PAPER)
    header(sheet,'COMBAT SEQUENCE','24 FPS     ·     FIXED CAMERA PER ROW')
    y = 184
    for num,(clip,title,detail,direction,frames,h) in enumerate(rows,1):
        label(sheet,65,y+54,'%02d' % num,33,BRONZE)
        label(sheet,135,y+54,title,46)
        label(sheet,3534,y+54,detail,32,CAPTION,'plain','rm')
        bounds = np.vstack([st.scene.collect_quads(clip,i/FPS)[1] for i in range(DURATION[clip]+1)])
        y += 108
        for i,f in enumerate(frames):
            x = 60+i*580
            if i:
                rule(sheet,(x,y),(x,y+h+23))
            # The two shared endpoints show the actual loop keys.
            name,t = clip,f
            if clip==DRAW and f in (0,40):
                name,t = (CARRY,0) if f==0 else (IDLE,0)
            q,p = st.scene.collect_quads(name,t/FPS)
            spec = dict(view=direction,t=t/FPS,res=(1088,2*h),margin=1.045)
            im = fast.rasterize_scene(st.scene,q,p,spec,bg_rgb=(232,231,223),fixed_pts=bounds)
            sheet.paste(im.resize((544,h),Image.Resampling.LANCZOS),(x+18,y))
            text = f'F{f:02}' + ('    /    CARRY' if name==CARRY else '    /    IDLE' if name==IDLE else '')
            label(sheet,x+290,y+h+22,text,28,BRONZE if f in (16,22) else CAPTION,'label','mm')
        y += h+67
        if num<3:
            rule(sheet,(64,y),(3536,y))
    sheet.save(PREVIEW/'morph_strip.png')


def channels_sheet(st):
    sheet = Image.new('RGB',(3360,2114),PAPER)
    header(sheet,'SURFACE CHANNELS','576 × 576     ·     4 PX / BB     ·     2 PX PADDING')
    def project(quads,w,h):
        view = pbr.camera((0,0,1),quads,w,h,1.05)
        mask,hits = pbr.raster(quads,view,w,h)
        return mask,hits[:,3:5].astype(int).T
    def layer(pixels,mask,uv,bg):
        image = np.full((*mask.shape,3),bg,np.uint8)
        u,v = uv
        image[mask] = pixels[v,u,:3] if pixels.ndim==3 else pixels[v,u,None]
        return Image.fromarray(image)
    mask,uv = project(st.scene.collect_quads()[0],580,675)
    items = [('albedo','Albedo','sRGB'),('normal','Normal','OpenGL  +Y'),
             ('height','Height','Relief ×10 around 128'),('metallic','Metallic','MER  /  Red'),
             ('roughness','Roughness','MER  /  Blue'),('emissive','Emission','sRGB   /   Fire Blast')]
    for i,(key,title,caption) in enumerate(items):
        x,y = 50+1110*(i%3),211+752*(i//3)
        bg = [53,61,75] if i==5 else [205,208,204]
        if i%3:
            rule(sheet,(x-25,y),(x-25,y+680))
        raw = st.maps[key]
        data = raw if key!='height' else np.clip(128+10*(raw.astype(int)-128),0,255).astype(np.uint8)
        sheet.paste(layer(data,mask,uv,bg),(x,y))
        label(sheet,x+636,y+94,title,51)
        label(sheet,x+636,y+154,caption,31,CAPTION,'plain')
        label(sheet,x+636,y+284,'RAW ATLAS',26,BRONZE)
        atlas = Image.fromarray(raw).convert('RGB')
        sheet.paste(atlas.resize((350,350),Image.Resampling.NEAREST),(x+636,y+317))
    rule(sheet,(58,929),(3302,929))
    ImageDraw.Draw(sheet).rectangle((0,1690,3360,2114),SLATE)
    label(sheet,81,1815,'Furnace cycle',60,PAPER,'display')
    label(sheet,83,1908,'8 FRAMES    /    10 FPS',34,AMBER)
    label(sheet,83,1972,'One cycle every 0.8 seconds',31,PAPER,'plain')
    mask,uv = project(st.shield.collect_quads()[0],298,298)
    for k,frame in enumerate(st.maps['emissive_anim'].reshape(8,N,N,3)):
        x=663+332*k
        sheet.paste(layer(frame,mask,uv,[28,37,53]),(x,1715))
        label(sheet,x+149,2052,f'{k*100} ms',30,PAPER,'plain','mm')
    sheet.save(PREVIEW/'pbr_channels_sheet.png')


def documentation(stats):
    meta = dict(id="20", folder="20_Gogmazios_SnS", name_en="Kyrie Verd", name_zh="巨戟龙片手剑",
                monster="Gogmazios", weapon_class="Sword & Shield", family="Wave_A_Gogmazios",
                version="v3", status="completed", blind_audit_score=None, w1_blind_audit_score=9.6,
                cubes=stats['cubes'], bones=stats['bones'], meshes=stats['meshes'],
                bbmodel=str(MODEL.relative_to(ROOT)), bbmodel_sha256=hashlib.sha256(MODEL.read_bytes()).hexdigest(),
                primary_element=PRIMARY, variant_elements=list(RAMPS),
                variant_bbmodels=[str(variant(e).relative_to(ROOT)) for e in RAMPS],
                animations=list(DURATION), fps=FPS, resolution=dict(width=N,height=N),
                texture_channels=list(tex.CHANNELS), packed_texture='Textures/mer.png',
                flipbook=dict(path='Textures/emissive_anim.png',frames=8,fps=10),
                audit=str(REPORT.relative_to(ROOT)))
    (ROOT/'weapon.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    entries = '\n'.join(
        f"| {el.replace('_',' ').title()} | [Blockbench project]({variant(el).relative_to(ROOT)}) "
        f"| [PNG set]({folder(el).relative_to(ROOT)}/) | {a['chassis_diff_pixels']} |"
        for el,a in stats['variants'].items())
    readme = f"""# 20 · Kyrie Verd / 巨戟龙片手剑

Gogma Artian Sword & Shield · Monster Hunter Wilds TU4 · V3

[Open Fire Blast](Model/Gogmazios_SnS.bbmodel) · [Showcase and rear grip](Preview/showcase_sheet.png) · [Combat sequence](Preview/morph_strip.png) · [Six channels](Preview/pbr_channels_sheet.png) · [Five elements](Preview/element_variants_sheet.png) · [Audit](Preview/deai_metrics.json)

![Kyrie Verd in combat stance](Preview/pbr_hero.png)

## Blockbench playback

Open any standalone project in Blockbench Free. Choose **Animate** for the five hand-pivoted clips. Enable animated textures to cycle the shield and blade together. The eight frames run at 10 fps on a shared 0.8-second cycle, independently of the 24 fps motion. The material channels and the texture strip are embedded.

| Clip | Frame range | Motion |
|---|---|---|
| `sheathed_carry` | 0–96 | The sword and buckler move together in a four-second loop. |
| `unsheathe_draw` | 0–40 | The sword clears the cuff, turns edge-on and settles into guard. |
| `combat_idle` | 0–96 | The two hands rise and fall slightly out of phase. |
| `guard_shield_bash` | 0–36 | Brace at F11, strike at F16 and recover. |
| `scimitar_cleave` | 0–44 | Raise the hooked blade at F17, follow through to F29 and recover. |

Start with carry and draw. Draw finishes at the shared combat pose. The idle loop and both strikes start and finish there. The saved tracks have {stats['animation']['max_join_error_bb']:.1f} BB maximum corner displacement across {len(stats['animation']['join_errors_bb'])} tested transitions and loops.

## Element finishes

All five versions use identical geometry, UVs, motion, normals, height, roughness and metal response. Only the recessed dome and the four scalloped blade openings change colour. The last column counts changed pixels outside the lit mask across all maps, including the eight frames. The main project and root [textures](Textures/) match Fire Blast.

| Element | Standalone file | Maps | Changed chassis pixels |
|---|---|---|---:|
{entries}

The [W1 silhouette](Preview/w1_silhouette_sheet.png) received a 9.6/10 pass. V3 keeps the outer profile and the rear fittings. A smaller dark boss and shorter inner vane tips reveal the hottest part of the shield. The transverse grip leaves 2.19 BB of knuckle clearance. The buckled cuff has 3.77 BB of open depth at its centre. The carry position and rear hardware interpret details hidden in the supplied views.

## Textures and verification

The {N} × {N} atlas has {stats['faces']:,} separate faces at 4 px/BB with 2 px of edge extension and a further 2 px between padded islands. Curved strokes follow the blade in model space. A dark ground bevel, oiled iron, indigo, matte charred leather and oxidized gold form the shared surface.

- [Albedo](Textures/albedo.png) and [emission](Textures/emissive.png) use sRGB. The [normal](Textures/normal.png) uses OpenGL +Y and derives from the [height](Textures/height.png) within each face.
- [Packed MER](Textures/mer.png) stores [metallic](Textures/metallic.png), maximum emission intensity and [roughness](Textures/roughness.png) in RGB order.
- The [emission strip](Textures/emissive_anim.png) contains eight full RGB frames stacked vertically. Sample the same UV rectangle in each frame. In the project, only {stats['animated_faces']} faces use the animated material. Its colour strip carries the Blockbench fullbright alpha convention and its MER strip follows the same clock.

The offline audit found {stats['uv_overlaps']} UV overlaps, {stats['checkers']} checkerboards, {stats['orphans']} orphan pixels and {stats['unauthorized_emission_pixels']} emission leaks. The non-emissive quiet area is {stats['quiet_zone_pct']:.3f}% overall and at least {stats['min_face_quiet_pct']:.3f}% per face. Geometry totals are {stats['cubes']} cubes, {stats['bones']} bones and {stats['meshes']} meshes. Playback checks use the supplied Python previewer. Live editor playback and W2 art review remain unverified.

## Rebuild

Run `/usr/bin/python3 -B Source/build_gogmazios_sns_v3.py` in the weapon folder with NumPy and Pillow. The [builder](Source/build_gogmazios_sns_v3.py) reads the [approved W1 project](Model/Gogmazios_SnS_W1.bbmodel) and uses the supplied painters and both Python preview tools in `_inputs`. A repository checkout can use the shared `tools` directory. Use `--export` for projects, PNG maps, metrics and documentation, or `--preview` to render the five plates from an existing export.
"""
    (ROOT/'README.md').write_text(readme,encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    stages = parser.add_mutually_exclusive_group()
    stages.add_argument('--export',action='store_true',help='Build and audit without rendering')
    stages.add_argument('--preview',action='store_true',help='Render the saved models and maps')
    options = parser.parse_args()
    if not options.preview:
        export()
    if not options.export:
        studio = Studio()
        hero(studio)
        showcase(studio)
        action_strip(studio)
        channels_sheet(studio)
        elements()
        print('Five plates saved in',PREVIEW)


if __name__ == '__main__':
    main()
