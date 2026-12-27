#!/usr/bin/env python3
"""Dark Claw "Demise" • W2. Paint and animate the approved W1 project in place in memory."""
import argparse
import base64
from io import BytesIO
import json
import math
from pathlib import Path
import sys
import uuid

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '_inputs'))
sys.dont_write_bytecode = True
import deai_mc_tex as ink
import preview_bbmodel_fast as fast
import preview_pbr as pbr

W1 = ROOT / 'Model/Alatreon_LS_W1.bbmodel'
MODEL = ROOT / 'Model/Alatreon_LS.bbmodel'
TEX, PREVIEW = ROOT / 'Textures', ROOT / 'Preview'
SIZE, PAD, PPU = 704, 2, 4
FPS, HZ = 24, 10
SIDE = ('east', 'west')
CAP = ('up', 'down')
AXES = {'east': (2,1), 'west': (2,1), 'south': (0,1),
        'north': (0,1), 'up': (0,2), 'down': (0,2)}
SCALE, GLASS = 'alatreon_violet_scale', 'volcanic_obsidian'
STEEL, LINEN = 'smoked_damascus', 'ash_linen'


def uid(name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, '31_Alatreon_LS/W2/' + name))


def recipes():
    # Recut the two scale ramps around the dark end of the supplied palettes.
    # The last two chips are cool steel and aubergine bounce on a turned lip.
    response = ((87,122), (39,81))
    ink.RECIPES.update({
        GLASS: ink.Recipe('0a0b12 10111a 161823 1b1e2d 232838 2a3143 30394b 33283d 282032',
                          *response, 22, (4,3)),
        SCALE: ink.Recipe('0d0c16 13131f 191a29 202132 272a3c 2d3347 30374a 392d46 2c2337',
                          *response, 22, (4,3)),
        STEEL: ink.Recipe('232331 363546 49495f 626378 7f829a a7abc3 e3e4f3 675b78 9294aa',
                          (57,81), (220,239), 50, (3,4)),
        LINEN: ink.Recipe('272223 373332 4d4947 66605a 79746c 908b82 a7a199 565357',
                          (217,234), (0,0), 54, (2,))
    })
    ink.METALS.add(STEEL)
    ink.MATTE_FACES.add(LINEN)


def finish(b, mat):
    """Keep a contiguous midtone on narrow faces. Preserve the relief of softened strokes."""
    levels = ink.RECIPES[mat].steps
    for _ in range(5):
        tile = b.finish(mat)
        values = levels[b.tone]
        main = np.bincount(values.ravel()).argmax()
        if np.mean(abs(values-main) <= 1) >= .55:
            return tile
        # Bring the smallest outlying stroke one shade nearer the local plane.
        far = b.tone[abs(values-main) > 1]
        tones, counts = np.unique(far, return_counts=True)
        cut = tones[counts.argmin()]
        b.tone[b.tone == cut] = main + np.sign(levels[cut]-main)
    raise ValueError('No quiet plane on ' + mat)


# Each scale is open at the shoulder. The broken, bright lip points back
# toward the grip. Stagger the courses across wide webbing and the case.
SCUTES = [
    ('..ss....', '...sss..', '.....ss.', 'r.....d.', 'rr...dd.', '.rr.dd..', '..ddd...'),
    ('....ss.', '.....ss', '.p....d', '.pp..dd', '..ppdd.', '...dd..'),
    ('ss......', '.sss....', '...ss..d', '......dd', 'rr...dd.', '.rrddd..'),
    ('...ss..', '....ssd', 'r....dd', 'rr..dd.', '.rrdd..'),
]
LIPS = {'s': (2,125), 'd': (1,120), 'r': (5,134), 'p': (7,133)}
# Broad pigment gestures along the long talons. The tiny nails get only
# the last break of the highlight, so the valleys stay legible at a distance.
FURROWS = [
    ('..rr', '..rr', '.rr.', '.r..', '.r..', 's...', 's...'),
    ('...p', '..pp', '..p.', '..p.', '.ss.', '.s..'),
    ('..s.', '..s.', '.ss.', 'rs..', 'r...', 'r...'),
]


def obsidian(b, name, side, clay):
    primary = name.startswith('primary_')
    mantle = name.startswith('scute_')
    sheath = name.startswith(('case_', 'welt_', 'throat_', 'chape_', 'ko'))
    shell = primary or mantle or sheath or clay in (1,2)
    mat = SCALE if shell else GLASS
    w,h,x,y,r = b.w,b.h,b.x,b.y,b.rng
    if side in CAP:
        base = 3 if side == 'up' else 1
        b.dab(x >= 0, base, 127)
        b.dab((y == 0) & (x < .72*w), base+1, 131)
        if side == 'up' and shell and w >= 3:
            b.dab((x+y < w*.68), 7 if clay == 2 else 4, 132)
    else:
        # Shadow toward the trailing edge and where each overlapping plate seats.
        dark = side == 'north' or name.startswith(('welt_', 'root_', 'grind_'))
        base = 2 if dark else 3 if shell or side == 'south' else 2
        sweep = b.u + .33*b.v + r.uniform(-.14,.08)
        b.dab(x >= 0, base, 128)
        b.dab(sweep > .92, base-1, 125)
        b.dab((sweep > 1.14) | ((b.v > .86) & (b.u > .37)), max(base-2,0), 122)
        b.dab((sweep < .42) & (b.v < .72), base+1, 131)
        if name.startswith(('web_', 'case_', 'bow_', 'lamina_', 'socket', 'root_')) or mantle:
            if w >= 5:
                start = r.randrange(-4,0)
                for j, row in enumerate(range(start,h,6)):
                    col = (-4 if j%2 else -1) + r.randrange(-1,2)
                    while col < w:
                        b.stamp(col, row, r.choice(SCUTES), LIPS)
                        col += r.choice((7,8,9))
        elif w >= 4 and h >= 6 and not name.startswith(('haft', 'shaft_ridge')):
            for row in range(r.randrange(-2,3), h-3, 9):
                b.stamp(r.randint(-1,w-3), row, r.choice(FURROWS), LIPS)
        if primary or mantle or name.startswith(('shaft_ridge', 'throat_', 'keel_', 'fang')):
            # One interrupted arris. Reserve the brightest blue for the outer hooks.
            peak = primary and int(name.split('_')[1]) in (3,4,5,6,7,8)
            tip = name.endswith(('nail','point')) or '_sickle_' in name
            start = r.randrange(max(1,h//3))
            run = min(h, start + max(2,round(h*r.uniform(.26,.64))))
            if not dark:
                b.dab((x == 0) & (y >= start) & (y < run), 6 if peak else 5, 135)
                if w >= 3:
                    b.dab((x == 1) & (y >= run-1) & (y < run+3), 7 if not peak else 5, 133)
            if tip and side == 'south':
                b.dab((x == 0) & (b.v < .53), 6, 134)
        elif name.startswith(('haft','socket','bow_', 'grind_', 'case_')):
            b.dab((x == 0) & (b.v < .74), 4 if dark else 7, 132)
            if w >= 4:
                b.dab((x == w-1) & (b.v > .19), 1, 122)
    if side in ('west','north'):
        b.tone, b.height = b.tone[:,::-1].copy(), b.height[:,::-1].copy()
    return finish(b, mat)


# Alternating weft across a 3 px turn. The side under the following wrap
# picks up soot. Separate the top folds and the cloth visible in the gaps.
WEFT = [
    ('233','342','442','352','342','432','331','221'),
    ('321','432','342','352','442','332','231','231'),
    ('231','342','352','442','432','341','331','221'),
    ('331','232','342','442','352','342','221','211'),
    ('321','332','442','552','342','231','331','221'),
]
FIBRE = {str(i):(i,z) for i,z in enumerate([119,121,125,129,132,134,135])}


def linen(b, name, side):
    b.dab(b.x >= 0, 1, 121)
    if 'underfold' in name:
        b.dab((b.v < .32) & (b.u > .15), 2, 124)
        b.dab((b.v > .77) | (b.u < .16), 0, 119)
        b.dab((b.v < .22) & (b.u > .46), 7, 126)
    elif side in CAP:
        b.dab(b.u > .32, 2, 124)
    elif ('turn' in name and side in SIDE) or ('fold' in name and side not in SIDE):
        turn = int(name.split('_')[2])
        pattern = WEFT[(turn + (2 if name.startswith('fore') else 0)) % len(WEFT)]
        if name.endswith('_-1'):
            pattern = tuple(line[::-1] for line in pattern)
        b.stamp(0, (b.h-8)//2, pattern, FIBRE)
        if b.h > 9:
            b.dab(b.y == b.h-1, 0,119)
    else:
        b.dab(b.u > .48, 0, 119)
        b.dab((b.u < .48) & (b.v < .52), 2,124)
    return finish(b, LINEN)


# Distance along each W1 edge station in texels. The oblique reflections
# cross joints. The folded layers and the bright cuts have separate heights.
STATIONS = [0,15,27,35,43,50,57,65,74,83,92,102,111,118]
REFLECTIONS = [(6,2), (17,1), (31,3), (45,1), (55,2), (76,3), (87,1), (104,2), (116,2)]
FOLDS = [(0,0),(8,1),(13,0),(18,0),(24,2),(32,1),(39,0),(42,1),(49,1),
         (57,0),(67,2),(72,1),(83,0),(87,1),(96,1),(101,2),(107,0),(117,1)]

# Two strands cut into the first seven sections of the sickle. 1 and 2
# are opposite banks, 3 is a stepped crossing or a fork, 0 an intact bridge.
VEINS = {
    2:'01111322222223111',
    3:'111311111111322',
    4:'2222222222',
    5:'2231111111',
    6:'1111113222',
    7:'2222222222',
    8:'22231111100',
}


def steel(b, name, side):
    vein = name.startswith('ember_')
    lip = name.startswith(('hone_', 'swept_', 'end_'))
    station = 14 if name == 'swept_edge' else 15 if name == 'end_cut' else int(name.split('_')[1])
    s = STATIONS[station-2] + (b.h-1-b.y)
    if side in CAP:
        b.dab(b.x >= 0, 3 if lip else 1,126)
    elif vein:
        b.dab(b.x >= 0, 1, 126)
        b.dab((b.x == b.w-1) & (s < 80), 2, 129)
        if side in SIDE and station in VEINS:
            stroke = np.array([int(c) for c in VEINS[station][::-1]])[:,None]
            b.dab(stroke & (1 << b.x) > 0, 0, 119)
    else:
        b.dab(b.x >= 0, 2 if lip else 1, 127)
        wave = np.rint(np.interp(s, *zip(*FOLDS)))
        b.dab(b.x == wave, 3 if lip else 2, 129)
        b.dab((b.x < wave) & (b.v < .58), 7 if lip else 1, 126)
        edge = (b.x == b.w-1) if side in SIDE else (b.x == 0)
        if lip and side != 'south':
            b.dab(edge, 4, 132)
            b.dab(edge & ((s < 19) | ((s > 28) & (s < 39)) | (s > 88)), 5, 134)
            for pos, span in REFLECTIONS:
                d = s - pos + (b.w-1-b.x)
                b.tone[abs(d) <= span+1] = 8
                b.tone[abs(d) <= span-1] = 5
                b.tone[edge & (abs(d) <= span)] = 6
                if pos in (6,31,55,76,104):
                    b.tone[(d >= -1) & (d <= 0)] = 6
        if not lip:
            b.dab(edge & (b.v < .68), 3, 130)
    if side == 'west':
        b.tone, b.height = b.tone[:,::-1].copy(), b.height[:,::-1].copy()
    return finish(b, STEEL)


def paint(bb):
    tiles = {}
    for i,e in enumerate(bb['elements']):
        dims = np.maximum(1, np.floor(np.subtract(e['to'], e['from'])*PPU+.5).astype(int))
        name = e['name']
        for j,(side,face) in enumerate(e['faces'].items()):
            w,h = map(int,dims[list(AXES[side])])
            b = ink.Brush(w,h,side,31000+6*i+j)
            if name.startswith(('hone_', 'fuller_', 'ember_', 'swept_edge', 'end_cut')):
                tile = steel(b,name,side)
            elif e['color'] == 4:
                tile = linen(b,name,side)
            else:
                tile = obsidian(b,name,side,face['texture'])
            tiles[name,side] = tile
    return tiles


def place(dst, uv, pixels):
    x,y,r,b = uv
    pads = [(PAD,PAD)]*2 + [(0,0)]*(pixels.ndim-2)
    dst[y-PAD:b+PAD, x-PAD:r+PAD] = np.pad(pixels,pads,mode='edge')


def pack(bb, tiles):
    """Height-sorted shelves with two dilated pixels and a two-pixel break."""
    uvs = {}
    x = y = row = 0
    maps = {k:np.zeros((SIZE,SIZE)+a.shape[2:],np.uint8)
            for k,a in next(iter(tiles.values())).maps.items()}
    maps['normal'][:] = (128,128,255)
    maps['height'][:] = 128
    maps['roughness'][:] = 255
    for key, tile in sorted(tiles.items(), key=lambda it:-it[1].size[1]):
        w,h = tile.size
        border = 2*PAD+2
        if x+w+border > SIZE:
            x,y,row = 0,y+row,0
        left,top = x+PAD+1, y+PAD+1
        uv = uvs[key] = [left,top,left+w,top+h]
        for k,a in tile.maps.items():
            place(maps[k],uv,a)
        x += w+border
        row = max(row, h+border)
    for e in bb['elements']:
        for side, face in e['faces'].items():
            face.update(texture=0,uv=uvs[e['name'],side],rotation=0)
    maps['mer'] = np.dstack((maps['metallic'],maps['emissive'].max(2),maps['roughness']))
    for k, a in maps.items():
        ink.save_channel(TEX/(k+'.png'), k, a)
    return uvs, maps


# The cold key is also the first page of the eight-frame strip. Surge and
# helmbreaker share the same recess. The crest runs outwards, then doubles back.
CARRY, DRAW, IDLE, SLASH, RETURN = ('sheathed_carry', 'iaijutsu_draw', 'combat_idle',
                                    'spirit_reaper_slash', 'sheathe_return')
END = {CARRY:64, DRAW:36, IDLE:56, SLASH:48, RETURN:44}
ORDER = [0,0,0,1,2,3,4,5,6,7,6,7,5,4,2,1,0]
PHASES = {'spirit_crimson_surge':[.3,.9], 'spirit_helmbreaker':[.9,1.6]}
HEAT = np.array([tuple(bytes.fromhex(c)) for c in
                 '000000 60082c 8e0b3f bd0d51 d50e76 9f0ba3 7e24e8 c32cfd ff86ff'.split()],np.uint8)
# Columns are the seven stations, from the throat to the inside of the crown.
CURRENT = [
    [0,0,0,0,0,0,0],
    [2,1,0,0,0,0,0],
    [3,2,2,1,0,0,0],
    [2,3,4,2,1,0,0],
    [3,4,3,5,3,2,0],
    [4,3,5,6,5,3,2],
    [3,5,6,5,6,7,4],
    [3,6,7,4,7,6,3],
]


def page(clip, f):
    tick = math.floor(f*HZ/FPS)
    return ORDER[tick] if clip == SLASH and tick < len(ORDER) else 0


def driver(clip):
    expr = '0'
    if clip == SLASH:
        for tick in reversed(range(len(ORDER)-1)):
            expr = f'(query.life_time * {HZ} < {tick+1} ? {ORDER[tick]} : {expr})'
    return f'variable.hamon = {expr}; return 1.0;'


def flipbook(bb, tiles, uvs):
    strip = np.zeros((8,SIZE,SIZE,3),np.uint8)
    allowed = np.zeros((SIZE,SIZE),bool)
    moving = {}
    for el in bb['elements']:
        name = el['name']
        if not name.startswith('ember_') or int(name[6:]) not in VEINS:
            continue
        i = int(name[6:])
        for side in SIDE:
            key = (name,side)
            tile = tiles[key]
            el['faces'][side]['texture'] = 4
            uv = moving[key] = uvs[key]
            scored = tile.maps['height'] == 119
            place(allowed, uv, scored)
            for j, powers in enumerate(CURRENT):
                power = powers[i-2]
                marks = np.full(scored.shape,power,np.uint8)
                if power:
                    # A narrow flash climbs each bank. Its fork cools behind it.
                    marks[scored.all(1)] = max(1,power-1)
                    if i in (2,4,6) and j >= 3:
                        marks[:3] = min(8,power+1)
                marks[~scored] = 0
                patch = HEAT[marks]
                place(strip[j],uv,patch)
    ink.save_channel(TEX/'emissive_anim.png','emissive',strip.reshape(-1,SIZE,3))
    return strip, moving, allowed


def embed(bb, maps, strip, moving):
    bb.update(name='Dark Claw "Demise"', model_identifier='alatreon_ls',
              resolution=dict(width=SIZE,height=SIZE), textures=[], texture_groups=[],
              variable_placeholders='preview.texture_frame = variable.hamon')
    emit = strip.reshape(-1,SIZE,3)
    hot = emit.any(2)
    for live, name in [(False,'Obsidian • Damascus • Ash'),(True,'Dragon vein • Hamon')]:
        group = uid(name)
        bb['texture_groups'].append(dict(uuid=group,name=name,is_material=True,material_config={}))
        for k in ('albedo','normal','height','mer'):
            if live:
                base = np.zeros_like(maps[k])
                for x,y,r,b in moving.values():
                    sl = np.s_[y-PAD:b+PAD,x-PAD:r+PAD]
                    base[sl] = maps[k][sl]
                pixels = np.concatenate([base]*8)
                if k == 'albedo':
                    pixels[hot,:3] = emit[hot]
                    pixels[hot,3] = 32
                elif k == 'mer':
                    pixels[:,:,1] = emit.max(2)
                data = BytesIO()
                Image.fromarray(pixels).save(data,format='PNG')
                raw = data.getvalue()
            else:
                raw = (TEX/(k+'.png')).read_bytes()
            dynamic_color = live and k == 'albedo'
            stem = ('emissive_anim' if dynamic_color else 'hamon_'+k) if live else k
            tex = dict(name=stem+'.png', id=str(len(bb['textures'])), group=group, uuid=uid(stem),
                       pbr_channel='color' if k=='albedo' else k, width=SIZE,
                       height=SIZE*(8 if live else 1), uv_width=SIZE, uv_height=SIZE,
                       visible=True, internal=True, path='', file_format='png',
                       render_mode='emissive' if dynamic_color else 'default',
                       source='data:image/png;base64,'+base64.b64encode(raw).decode())
            if live:
                # Standalone texture playback has no clip context. Keep it cold.
                tex.update(fps=HZ,frame_time=2,frame_order_type='custom',frame_order='0',
                           frame_interpolate=False)
            bb['textures'].append(tex)


# Grip and case paths. Each station is frame, followed by X/Y/Z of the
# rotation in degrees and XYZ travel in BB. The first release stays in the
# plane of the open back of the saya until the hooked point clears the chape.
ZERO = (0,0,0,0,0,0)
CLOSED = (-19,0,0,0,0,0)
READY = (5,-4,0, 2,0,2)
HIP = (26,5,4, -12,-24,-12)
LIFT = (0,0,0, 0,4.8,4.6)
DROP = (0,0,0, 0,-5,-4.8)
STILL = [(0,*ZERO)]
CURVES = {
    CARRY: ([(0,*CLOSED),(16,-18.3,.6,-.35,.05,0,.18),(32,-19,0,0,0,0,0),
             (48,-19.7,-.6,.35,-.05,0,-.18),(64,*CLOSED)], STILL, STILL),
    DRAW: (
        [(0,*CLOSED),(5,-22,1,0,-.22,-1,-.5),(15,0,0,0,0,0,0)],
        [(0,*ZERO),(5,*ZERO),(15,*LIFT),(18,3,-2,0, 1.6,6,6.3),
         (23,22,-7,-8, 4.4,5,7),(29,3,-6,1, 2.5,.55,1.7),(36,*READY)],
        [(0,*ZERO),(5,*ZERO),(15,*DROP),(18,0,0,0, -4,-7.5,-7.8),
         (23,14,1,3, -10,-17,-11.8),(30,28,6,5, -12.6,-24.5,-12.5),(36,*HIP)]),
    IDLE: (STILL,
        [(0,*READY),(14,6.4,-3.4,-.45,2.16,.12,2.24),(28,*READY),
         (42,3.6,-4.6,.45,1.84,-.12,1.76),(56,*READY)],
        [(0,*HIP),(14,25.6,4.8,4.2,-12,-24.1,-11.9),(28,*HIP),
         (42,26.4,5.2,3.8,-12,-23.9,-12.1),(56,*HIP)]),
    SLASH: (STILL,
        [(0,*READY),(6,-8,3,2, 2.4,-2,1.2),(12,39,9,-4, 3.5,-4.3,5.1),
         (18,103,14,-6, 4.8,-4.8,9.5),(20,109,11,-5, 5.2,-4,9.8),
         (22,85,3,-7, 6,-.6,9.3),(24,24,-5,-10, 6.6,4.5,5.5),
         (26,-33,-11,-6, 6.1,6,-.6),(29,-52,-13,-1, 4.6,4,-2.5),
         (34,-45,-6,1, 3.5,2,-1.4),(42,8,-2,0, 2.5,-.2,2.4),(48,*READY)],
        [(0,*HIP),(10,23,6,4,-12.6,-25,-12.7),(20,20,7,6,-13,-26,-13),
         (29,30,4,2,-12,-23.6,-12.1),(36,27,5,4,-12,-23.8,-12.3),(48,*HIP)]),
    RETURN: (
        [(0,*ZERO),(28,*ZERO),(39,-20.5,0,0,0,-.32,-.2),(44,*CLOSED)],
        [(0,*READY),(7,15,4,-3, 2.5,-.7,4),(15,23,6,-5, 4.3,1,6.5),
         (23,5,1,0, 2.5,5.3,6.5),(28,*LIFT),(30,*LIFT),(39,*ZERO),(44,*ZERO)],
        [(0,*HIP),(9,30,4,3,-12,-21,-11.8),(18,13,2,1,-10.6,-14,-10),
         (24,0,0,0,-4.2,-8,-8.5),(28,*DROP),(30,*DROP),(39,*ZERO),(44,*ZERO)])
}
BONES = ('dark_claw','draw_arc_pivot','saya')


def curve(stops, f, loop):
    """Shape-preserving cubic segments. Match velocity across the breathing loops."""
    times = np.array([p[0] for p in stops])
    values = np.array([p[1:] for p in stops],float)
    if len(times) == 1:
        return values[0]
    slopes = np.diff(values,axis=0)/np.diff(times)[:,None]
    def tangent(k):
        if not loop and k in (0,len(stops)-1):
            return 0
        a,b = slopes[k-1],slopes[k%len(slopes)]
        return np.divide(2*a*b,a+b,where=a*b>0,out=np.zeros_like(a))
    i = min(np.searchsorted(times,f,side='right')-1,len(times)-2)
    step = times[i+1]-times[i]
    t = min(1., (f-times[i])/step)
    u = 1-t
    return (u*u*(1+2*t)*values[i] + t*t*(1+2*u)*values[i+1] +
            step*t*u*(u*tangent(i)-t*tangent(i+1)))


def animate(bb):
    groups = {g['name']:g for g in bb['groups']}
    bb['animations'] = []
    for clip, end in END.items():
        loop = clip in (CARRY,IDLE)
        tracks = {}
        for bone,stops in zip(BONES,CURVES[clip]):
            pivot = np.array(groups[bone]['origin'])
            kfs = []
            for f in range(end+1 if len(stops)>1 else 1):
                station = curve(stops,f,loop)
                rot,pos = station[:3],station[3:]
                if bone == 'draw_arc_pivot':
                    # Keep the virtual hand at the designed grip through the cut.
                    pos = pos + fast.matrix_zyx(*rot)@pivot - pivot
                for ch,values in [('position',pos),('rotation',rot)]:
                    dp = {ax:str(round(float(n),8)+0.) for ax,n in zip('xyz',values)}
                    kfs.append(dict(channel=ch, time=f/FPS, interpolation='linear',
                                    uuid=uid(f'{clip}/{bone}/{ch}/{f}'),data_points=[dp]))
            tracks[groups[bone]['uuid']] = dict(name=bone,type='bone',keyframes=kfs)
        marks = [dict(name=name,time=span[0],color=color)
                 for color,(name,span) in zip((1,6),PHASES.items())] if clip==SLASH else []
        bb['animations'].append(dict(name=clip,uuid=uid(clip),loop='loop' if loop else 'hold',
                                     length=end/FPS, snapping=FPS, override=True,animators=tracks,
                                     markers=marks,blend_weight=driver(clip)))


def read_maps():
    maps = {k:np.asarray(Image.open(TEX/(k+'.png'))) for k in (*ink.CHANNELS,'mer')}
    strip = np.asarray(Image.open(TEX/'emissive_anim.png')).reshape(8,SIZE,SIZE,3)
    return maps, strip


def basis(eye=(1,0,0), roll=0, up=(0,0,1)):
    return fast.matrix_zyx(0,0,roll) @ np.array(fast.build_camera_basis(np.array(eye,float),up))


def transform(scene, clip, frame, bone):
    """Read transforms back from disk, including Blockbench's rest pivot."""
    track = scene.clips[clip][bone]
    pivot = next(np.array(g['origin']) for g in scene.groups.values() if g['name']==bone)
    rotation = fast.matrix_zyx(*fast.eval_channel(track['rotation'],frame/FPS,None))
    offset = fast.eval_channel(track['position'],frame/FPS,None) + pivot - rotation@pivot
    return rotation, offset


def posed(scene, clip, frame, view, part=None):
    """A detail camera can follow either rigid assembly. Motion plates keep both."""
    quads,_ = scene.collect_quads(clip,frame/FPS)
    if part:
        root, base = transform(scene,clip,frame,'dark_claw')
        rotation, origin = transform(scene,clip,frame,part)
        view = view @ rotation.T @ root.T
        offset = view @ (root@origin + base)
        node = scene.bb['outliner'][0]['children'][int(part=='saya')]
        def count(branch):
            return sum(count(c) if isinstance(c,dict) else 6 for c in branch['children'])
        quads = quads[-count(node):] if part=='saya' else quads[:count(node)]
    else:
        offset = np.zeros(3)
    verts = np.array([p for p,_,_ in quads]) @ view.T - offset
    return [(p,uv,tex) for p,(_,uv,tex) in zip(verts,quads)]


def flat(scene,clip,frame,size,view,bg,part=None,margin=1.078,bounds=None,aa=1.35):
    light = np.array([.82,.56,1.])
    studio = np.array(fast.build_camera_basis(light))
    quads = posed(scene,clip,frame,studio.T@view,part)
    verts = np.array([p for p,_,_ in quads])
    # Cull before the triangle pass. The supplied rasterizer otherwise
    # scans every alpha value of the atlas for every back-facing quad.
    front = np.cross(verts[:,1]-verts[:,0],verts[:,3]-verts[:,0]) @ light > 1e-7
    idx = page(clip,frame)
    quads = [(p,uv,tex if idx else 0) for (p,uv,tex),keep in zip(quads,front) if keep]
    spec = dict(res=[round(n*aa) for n in size],margin=margin,view=light,t=(idx+.01)/HZ)
    fixed = None if bounds is None else bounds@studio
    out = fast.rasterize_scene(scene,quads,verts.reshape(-1,3),spec,bg_rgb=bg,fixed_pts=fixed)
    return out.resize(size,Image.Resampling.LANCZOS)


def gbuffer(quads,w,h,margin=1.08,crop=None):
    camera = pbr.camera([0,0,1],quads,w,h,margin)
    if crop:
        # Detail centre in film coordinates, with a horizontal span in BB.
        x,y,span = crop
        camera = np.diag([w/span,-w/span,1]), np.array([w/2-x*w/span,h/2+y*w/span,0])
        matrix,offset = camera
        v = np.array([q[0] for q in quads])@matrix + offset
        inside = ((v[:,:,0].max(1)>0) & (v[:,:,0].min(1)<w) &
                  (v[:,:,1].max(1)>0) & (v[:,:,1].min(1)<h))
        quads = [q for q,keep in zip(quads,inside) if keep]
    return pbr.raster(quads,camera,w,h)


def backdrop(w,h):
    y,x = np.ogrid[:h,:w]
    u,v = x.astype(np.float32)/w, y.astype(np.float32)/h
    sky = np.exp(-((u-.69)/.48)**2-((v-.37)/.64)**2)
    ground = np.exp(-((u-.16)/.48)**2-((v-.63)/.42)**2)
    sweep = np.exp(-((v+.32*u-.80)/.36)**2)
    bg = np.full((h,w,3), [10,12,17], np.float32)
    bg += sky[...,None]*np.array([39,60,67],np.float32)
    bg += ground[...,None]*np.array([50,45,41],np.float32)
    bg += sweep[...,None]*np.array([20,19,22],np.float32)
    return bg


def studio(scene,maps,strip,size,view,frame=0,crop=None,aa=1.25):
    """GGX and two shadow maps from preview_pbr, with a cool strip softbox."""
    w,h = (round(v*aa) for v in size)
    clip = SLASH if frame else IDLE
    quads = posed(scene,clip,frame,view,'draw_arc_pivot')
    mask,hits = gbuffer(quads,w,h,1.085,crop)
    surfaces = dict(maps,emissive=strip[page(clip,frame)])
    color,emission = pbr.shade(quads,hits,np.array([0,0,1.]),surfaces,np.array([-78,68,72]))
    x,y = hits[:,3:5].astype(int).T
    local = maps['normal'][y,x].astype(np.float32)/127.5-1
    n = pbr.unit(np.einsum('ij,ijk->ik',local,hits[:,5:].reshape(-1,3,3)))
    m = maps['metallic'][y,x,None]/255
    rough = maps['roughness'][y,x,None]/255
    ref = n*(2*n[:,2:3])-[0,0,1.]
    line = pbr.dot(ref,pbr.unit(np.array([.46,.81,.38])))**10
    side = pbr.dot(ref,pbr.unit(np.array([-.24,-.68,.73])))**14
    light = line*[.40,.70,1.] + side*[.72,.63,.87]
    color = (color-emission*1.55)*[.75,.92,1.12] + emission*1.25
    color += light * (.14+.38*m)*(1-rough)**2
    color += (1-n[:,2:3].clip(0,1))**4 * (.065+.08*m)*[.48,.64,.97]
    upper = np.maximum(color-.58,0)
    film = np.minimum(.58,color)+.42*upper/(upper+.42)
    subject = np.where(film<=.0031308,film*12.92,1.055*film**(1/2.4)-.055)
    rgb = backdrop(w,h)
    rgb[mask] = 255*subject
    if emission.any():
        glow = np.zeros_like(rgb,dtype=np.uint8)
        glow[mask] = np.rint(255*emission)
        for r,amount in [(w*.004,.26),(w*.015,.21)]:
            halo = Image.fromarray(glow).filter(ImageFilter.GaussianBlur(r))
            rgb += amount*np.asarray(halo)
    image = Image.fromarray(np.rint(rgb).clip(0,255).astype(np.uint8))
    return image.resize(size,Image.Resampling.LANCZOS)


PAPER = (230,231,234)
FOG = (206,211,220)
ASH = (219,222,228)
NIGHT = (22,23,34)
TYPE = (30,30,46)
ACCENT = (104,75,119)
PEARL = (243,242,240)
LILAC = (190,175,206)
WEAPON = 'draw_arc_pivot'


def font(style, size):
    file,idx,fallback = {
        'title': ('Supplemental/Baskerville.ttc',4,'DejaVuSerif-Bold.ttf'),
        'sans': ('Avenir Next.ttc',2,'DejaVuSans-Bold.ttf'),
        'mono': ('Menlo.ttc',0,'DejaVuSansMono.ttf')
    }[style]
    path = Path('/System/Library/Fonts')/file
    if path.exists():
        return ImageFont.truetype(str(path),size,index=idx)
    try:
        return ImageFont.truetype(fallback,size)
    except OSError:
        return ImageFont.load_default(size=size)


def lettering(sheet,x,y,text,size=32,style='mono',color=TYPE,anchor='lm'):
    ImageDraw.Draw(sheet).text((x,y),text,font=font(style,size),fill=color,anchor=anchor)


def heading(sheet,title,note):
    lettering(sheet,64,73,title,71,'title',PEARL)
    lettering(sheet,sheet.width-64,74,note,28,'mono',LILAC,'rm')


def tag(sheet,x,y,num,title,light=False):
    lettering(sheet,x,y,num,26,'mono',LILAC if light else ACCENT)
    lettering(sheet,x+68,y,title,29,'sans',PEARL if light else TYPE)


def showcase(scene,maps,strip):
    sheet = Image.new('RGB',(3200,3330),NIGHT)
    sheet.paste(studio(scene,maps,strip,(3200,1390),basis((1,-.21,-.13),9),24,aa=1.15))
    lettering(sheet,80,94,'31   /   ALATREON     •     LONG SWORD',31,'mono',LILAC)
    lettering(sheet,74,208,'Dark Claw “Demise”',116,'title',PEARL)
    lettering(sheet,82,317,'DRAGON SPIRIT     /     HELMBREAKER',28,'mono',PEARL)

    # Broadside approval cameras, front and reverse, plus the seated profile.
    for i, (view,title) in enumerate([(basis(),'DRAWN    /    +X'),(basis((-1,0,0)),'DRAWN    /    −X')]):
        x = i*1600
        shot = flat(scene,IDLE,0,(1600,722),view,PAPER,WEAPON,margin=1.105)
        sheet.paste(shot,(x,1390))
        tag(sheet,x+60 if i==0 else x+1180,1466,f'0{i+1}',title)
    ImageDraw.Draw(sheet).line((1600,1440,1600,2062),fill=FOG,width=2)
    sheet.paste(flat(scene,CARRY,0,(1600,724),basis((-1,.31,-.22),-18),FOG),(0,2112))
    tag(sheet,930,2183,'03','SHEATHED    /    REVERSE')
    hilt = studio(scene,maps,strip,(1600,724),basis((1,-.35,.3),-2),crop=(-7.5,-.4,37.5))
    sheet.paste(hilt,(1600,2112))
    tag(sheet,1666,2183,'04','ASH LINEN    /    DOUBLE BAR',True)
    for i,sgn in enumerate((-1,1)):
        view = basis((0,0,sgn),up=(-sgn,0,0))
        top = 2836+i*247
        sheet.paste(flat(scene,IDLE,0,(2000,247),view,ASH,WEAPON,margin=1.11),(0,top))
        tag(sheet,60,top+42,f'0{5+i}',('EDGE    /    −Z','SPINE    /    +Z')[i])
    for i,sgn in enumerate((1,-1)):
        left = 2000+600*i
        view = basis((0,sgn,0))
        sheet.paste(flat(scene,IDLE,0,(600,494),view,PAPER,WEAPON,1.12),(left,2836))
        tag(sheet,left+44,2891,f'0{i+7}',('+Y','−Y')[i])
    sheet.save(PREVIEW/'showcase_sheet.png')


def motion(scene):
    sheet = Image.new('RGB',(3840,2676),NIGHT)
    heading(sheet,'Dark Claw   /   Movement','ALATREON     •     24 FPS     /     FIXED CAMERA PER ROW')
    rows = [
        ('01    SHEATHED CARRY    /    IAIJUTSU DRAW',
         [(CARRY,16),(DRAW,8),(DRAW,11),(DRAW,15),(DRAW,23),(DRAW,36)],
         'The point clears before the cover turns.',basis((1,.05,-.12))),
        ('02    SPIRIT REAPER SLASH',
         [(SLASH,i) for i in (6,13,20,23,25,29)],
         'Crimson surge    /    Helmbreaker    /    Follow-through',basis((1,-.66,-.81))),
        ('03    COMBAT IDLE    /    SHEATHE RETURN',
         [(IDLE,14),(RETURN,15),(RETURN,24),(RETURN,30),(RETURN,35),(RETURN,44)],
         'The edge seats before the carry settles.',basis((1,.05,-.12)))
    ]
    for i,(title,steps,caption,view) in enumerate(rows):
        y = 148+i*682
        lettering(sheet,64,y+42,title,32,'sans',PEARL)
        lettering(sheet,3776,y+42,caption,27,'mono',LILAC,'rm')
        cloud = np.vstack([scene.collect_quads(c,f/FPS)[1] for c,f in steps]) @ view.T
        bounds = np.array([cloud.min(0),cloud.max(0)])
        for col,(clip,f) in enumerate(steps):
            x = col*640
            bg = PAPER if col%2==0 else ASH
            shot = flat(scene,clip,f,(640,531),view,bg,bounds=bounds,margin=1.055,aa=1.6)
            sheet.paste(shot,(x,y+84))
            ImageDraw.Draw(sheet).rectangle((x,y+615,x+639,y+673),fill=bg)
            lettering(sheet,x+30,y+637,f'{clip}   /   F{f:02}',23,'mono',ACCENT)
    y = 2194
    lettering(sheet,64,y+42,'04    HAMON    /    8 FRAMES AT 10 FPS',32,'sans',PEARL)
    lettering(sheet,3776,y+42,'Recessed groove    /    Both faces of the inner root',27,'mono',LILAC,'rm')
    bounds = np.array([[12,-2,0],[34,6,0]])
    for i,f in enumerate((0,8,10,13,15,17,20,22)):
        x = i*480
        bg = (67,71,85) if i%2 else (60,64,78)
        img = flat(scene,SLASH,f,(480,304),basis(),bg,WEAPON,margin=1,bounds=bounds)
        sheet.paste(img,(x,y+86))
        lettering(sheet,x+32,y+433,f'{i:02}    /    F{f:02}',26,'mono',PEARL)
    sheet.save(PREVIEW/'morph_strip.png')


def channels_sheet(scene,maps,strip):
    sheet = Image.new('RGB',(3200,3120),NIGHT)
    heading(sheet,'Dark Claw   /   Surfaces','4 PX PER BB    /    704 × 704    /    2 PX PADDING')
    w,h = 1600,690
    q = posed(scene,IDLE,0,basis(),WEAPON)
    mask,hits = gbuffer(q,2*w,2*h)
    u,v = hits[:,3:5].astype(int).T
    panels = [('ALBEDO','sRGB',maps['albedo']),('NORMAL','OpenGL  +Y',maps['normal']),
              ('METALLIC','0 – 255',maps['metallic']),('ROUGHNESS','0 – 255',maps['roughness']),
              ('HEIGHT','118 – 136   /   expanded',np.clip((maps['height']*1.-118)*255/18,0,255)),
              ('MER','Metal  •  Cold emission  •  Roughness',maps['mer']),
              ('EMISSIVE','Cold   /   Page 0',maps['emissive']),
              ('EMISSIVE','Dragon spirit   /   Page 7',strip[7])]
    for i,(name,caption,pixels) in enumerate(panels):
        x,y = (i%2)*w, 144+(i//2)*744
        bg = (59,63,76) if i in (1,3,6,7) else FOG
        rgb = np.full((h*2,w*2,3),bg,np.uint8)
        rgb[mask] = pixels[v,u,:3] if pixels.ndim==3 else pixels[v,u,None]
        sheet.paste(Image.fromarray(rgb).resize((w,h),Image.Resampling.LANCZOS),(x,y+54))
        lettering(sheet,x+48,y+22,f'{i+1:02}   /   {name}',26,'mono',PEARL)
        lettering(sheet,x+w-48,y+22,caption,25,'mono',LILAC,'rm')
    sheet.save(PREVIEW/'pbr_channels_sheet.png')


def previews(scene):
    maps,strip = read_maps()
    studio(scene,maps,strip,(2880,1360),basis((1,-.36,.25),9),aa=1.4).save(PREVIEW/'pbr_hero.png')
    print('Studio hero ready',flush=True)
    showcase(scene,maps,strip)
    print('Showcase ready',flush=True)
    channels_sheet(scene,maps,strip)
    motion(scene)
    print('Channel and motion proofs ready',flush=True)


def audit_motion(scene):
    joins = [(CARRY,DRAW),(DRAW,IDLE),(DRAW,SLASH),(DRAW,RETURN),(IDLE,SLASH),
             (SLASH,IDLE),(IDLE,RETURN),(SLASH,RETURN),(RETURN,CARRY)]
    loops = [(CARRY,CARRY),(IDLE,IDLE)]
    endpoints = {}
    scale_keys = 0
    for a in scene.bb['animations']:
        name = a['name']
        assert a['snapping']==FPS and a['length']==END[name]/FPS
        assert a['blend_weight']==driver(name)
        for tr in a['animators'].values():
            for k in tr['keyframes']:
                scale_keys += k['channel']=='scale'
                assert abs(k['time']*FPS-round(k['time']*FPS))<1e-6
        endpoints[name] = [scene.collect_quads(name,t)[1] for t in (0,a['length'])]
    def check(pairs):
        result = {}
        for first,second in pairs:
            delta = endpoints[first][1] - endpoints[second][0]
            result[first+' -> '+second] = float(np.linalg.norm(delta,axis=1).max())
        return result
    seams,cycles = check(joins),check(loops)
    assert scale_keys==0 and max(seams.values())==0 and max(cycles.values())<=1e-6
    return dict(fps=FPS, end_frames=END, scale_keys=scale_keys,
                joins_bb=seams,loop_errors_bb=cycles,max_join_error_bb=max(seams.values()),
                max_loop_error_bb=max(cycles.values()),phases_seconds=PHASES)


def audit(bbscene, tiles, moving, allowed):
    """Use the supplied face audit on reopened images and the serialized UVs."""
    bb = bbscene.bb
    original = json.loads(W1.read_text())
    assert bb['outliner']==original['outliner'] and bb['groups']==original['groups']
    assert len(bb['elements'])==len(original['elements'])==417 and len(bb['groups'])==14
    uvs = {}
    for e,ref in zip(bb['elements'],original['elements']):
        assert e['type']=='cube' and dict(e,faces=ref['faces'])==ref
        for side,face in e['faces'].items():
            key = e['name'],side
            assert face['texture']==(4 if key in moving else 0)
            uvs[key] = face['uv']
    maps,strip = read_maps()
    stats = ink.audit_deai_textures(tiles,uvs=uvs,atlas=maps)
    assert np.array_equal(maps['mer'],np.dstack([maps['metallic'],maps['emissive'].max(2),maps['roughness']]))
    mats = stats['materials'].values()
    quiet = 100*sum(v['texels']*v['quiet_pct']/100 for v in mats)/stats['texels']
    minimum = min(v['min_face_quiet_pct'] for v in mats)
    assert minimum>=55
    stats.update(cubes=len(bb['elements']),bones=len(bb['groups']),meshes=0,primaries=10,
                 dimensions_bb=np.ptp(bbscene.collect_quads()[1],axis=0).round(6).tolist(),
                 w1_geometry_unchanged=True, pixels_per_bb=PPU, padding_px=PAD,
                 quiet_pct=round(quiet,3),min_face_quiet_pct=minimum,animation=audit_motion(bbscene))
    counts = strip.any(3)
    leakage = int(counts[:,~allowed].sum())
    cold = int(np.count_nonzero(maps['emissive'].any(2)))
    checkers,orphans = ink.pixel_defects(strip.reshape(-1,SIZE,3),'emissive')
    lit = np.zeros(8,int)
    for t in bb['textures']:
        data = np.asarray(Image.open(BytesIO(base64.b64decode(t['source'].split(',')[1]))))
        channel = t['pbr_channel']
        name = 'albedo' if channel=='color' else channel
        if t['height']==SIZE:
            assert np.array_equal(data,maps[name])
            continue
        pages = data.reshape((8,SIZE,SIZE)+data.shape[2:])
        if name == 'mer':
            assert np.array_equal(pages[:,:,:,1],strip.max(3))
        if name == 'albedo':
            assert np.array_equal(pages[:,:,:,3]==32,counts)
            assert np.array_equal(pages[counts,:3],strip[counts])
        for x,y,r,b in moving.values():
            for j,a in enumerate(pages):
                sub = a[y:b,x:r]
                pigment = strip[j,y:b,x:r]
                hot = pigment.any(2)
                if name == 'albedo':
                    lit[j] += hot.sum()
                    c,o = ink.pixel_defects(pigment,'emissive')
                    checkers += c
                    orphans += o
                assert np.array_equal(sub[~hot],maps[name][y:b,x:r][~hot])
                c,o = ink.pixel_defects(sub,name)
                checkers += c
                orphans += o
    assert not (cold or leakage or lit[0] or checkers or orphans) and lit[1:].all()
    stats.update(cold_emission_pixels=cold,emission_leaks=leakage,flipbook_frames=8,
                 flipbook_fps=HZ,flipbook_checkers=checkers,flipbook_orphans=orphans,
                 glowing_faces=len(moving),emissive_texels_by_page=lit.tolist(),
                 peak_emissive_texels_by_clip={c:max(int(lit[page(c,f)]) for f in range(n+1))
                                               for c,n in END.items()})
    return stats


def write_json(path, data):
    path.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')


def export():
    recipes()
    bb = json.loads(W1.read_text())
    tiles = paint(bb)
    uvs,maps = pack(bb,tiles)
    strip,moving,allowed = flipbook(bb,tiles,uvs)
    embed(bb,maps,strip,moving)
    animate(bb)
    MODEL.write_text(json.dumps(bb,separators=(',',':'),ensure_ascii=False),encoding='utf-8')
    scene = fast.BBScene(MODEL)
    report = audit(scene,tiles,moving,allowed)
    write_json(PREVIEW/'deai_metrics.json',report)
    return report


def document(stats):
    frame_order = {c:[page(c,t*FPS/HZ) for t in range(n*HZ//FPS+1)] for c,n in END.items()}
    metadata = dict(
        id='31', folder='31_Alatreon_LS', name_en='Dark Claw "Demise"', name_zh='煌黑龙太刀',
        monster='Alatreon', game='Monster Hunter World: Iceborne', weapon_class='Long Sword',
        family='Wave_B_Legends',version='v3',status='w2_ready_for_review',w1_blind_audit_score=9.8,
        cubes=stats['cubes'],bones=stats['bones'],meshes=stats['meshes'],talons=stats['primaries'],
        dimensions_bb=stats['dimensions_bb'],source='Source/build_alatreon_ls_v3.py',
        bbmodel='Model/Alatreon_LS.bbmodel',w1_bbmodel='Model/Alatreon_LS_W1.bbmodel',
        fps=FPS,animations=list(END),animation_end_frames=END,loops=[CARRY,IDLE],
        animation_phases={SLASH:PHASES},phase_unit='seconds',
        resolution=dict(width=SIZE,height=SIZE),pixels_per_bb=PPU,padding_px=PAD,
        texture_channels=list(ink.CHANNELS),texture_paths={k:f'Textures/{k}.png' for k in ink.CHANNELS},
        packed_texture='Textures/mer.png',normal_convention='OpenGL +Y',
        flipbook=dict(path='Textures/emissive_anim.png',frames=8,fps=HZ,orientation='vertical',
                      cold_index=0,peak_index=7,group='spirit_core',faces=list(SIDE),
                      cubes=[f'ember_{i}' for i in VEINS],
                      blockbench=dict(driver='preview.texture_frame',flipbook_textures_in_animation=False),
                      tick_rule='floor(clip seconds * 10), hold last index',frame_order=frame_order),
        audit='Preview/deai_metrics.json', live_blockbench_validated=False,
        previews=[f'Preview/{k}.png' for k in ('pbr_hero','showcase_sheet','morph_strip','pbr_channels_sheet')])
    write_json(ROOT/'weapon.json',metadata)

    notes = f"""# 31 · Dark Claw “Demise”

Alatreon · Long Sword · Monster Hunter World: Iceborne

[Blockbench project](Model/Alatreon_LS.bbmodel) · [Showcase](Preview/showcase_sheet.png) · [Motion](Preview/morph_strip.png) · [Channels](Preview/pbr_channels_sheet.png) · [Audit](Preview/deai_metrics.json)

![Drawn scythe in cold studio light](Preview/pbr_hero.png)

## Playback

In Blockbench, **turn off Play Flipbook Textures in Animation** in Preview settings and stop independent texture playback. Play one clip at a time in Animate. The global texture clock overrides clip-specific cues, so the standalone texture order holds page zero.

| Clip | Frames at 24 fps | Action |
|---|---|---|
| `sheathed_carry` | 0–64 | Loop with the crescent seated over the edge. |
| `iaijutsu_draw` | 0–36 | Brace, lift the hook through the open back and move the cover to the off hand. |
| `combat_idle` | 0–56 | Loop at the ready with the cover held away from the blade. |
| `spirit_reaper_slash` | 0–48 | Load, raise the scythe overhead, sweep through F24 and recover to ready. |
| `sheathe_return` | 0–44 | Align the point and throat at F28, seat the edge and settle into carry. |

The grip is at the origin. Look from +X toward the model with +Z up for the broadside. The [approved W1 project](Model/Alatreon_LS_W1.bbmodel) and [9.8/10 silhouette sheet](Preview/w1_silhouette_sheet.png) remain separate. The 417 cubes, ten primary talons, 14 bones, pivots and parent links match W1. The hero isolates the drawn weapon. The motion sheet shows both rigid assemblies.

## Dragon spirit

Two timeline markers divide the slash. `spirit_crimson_surge` starts at 0.3 s and `spirit_helmbreaker` at 0.9 s. At 1.6 s the channel goes dark. Only the east and west recesses on `ember_2` through `ember_8` receive light. The tip, scale ridges, grip and scabbard stay cold. The project contains no particles.

The [eight-page RGB strip](Textures/emissive_anim.png) runs at 10 fps with a cold first page. Each clip sets `variable.hamon` in its unit-weight MoLang expression. The project reads it through `preview.texture_frame`. The moving material carries synchronized colour, normal, height and MER pages. Fullbright alpha 32 applies only to lit pixels.

For external playback, read the clip's `flipbook.frame_order` in [weapon.json](weapon.json) at `floor(clip_seconds * 10)`, clamping to the final entry. Use the same UVs and add the selected page index times {SIZE} to the pixel row.

## Materials

The [official render](_inputs/refs/01_official_render.png) guided the charcoal-indigo scales, cool bevels and ash-taupe wrap. The [in-game view](_inputs/refs/02_ingame_war_scythe.png) guided the short oblique glints across the smoked steel. The limited ramps use the supplied De-AI brushes, with separate relief strokes for the overlapping scales, cloth creases and recessed hamon.

| Surface | Roughness | Metallic |
|---|---|---|
"""
    for label,material in [('Volcanic obsidian',GLASS),('Reverse scales',SCALE),
                           ('Smoked Damascus',STEEL),('Ash linen',LINEN)]:
        row = stats['materials'][material]
        values = ['–'.join(f'{v/255:.3f}' for v in row[k]) if any(row[k]) else '0'
                  for k in ('roughness','metallic')]
        notes += f'| {label} | {values[0]} | {values[1]} |\n'
    notes += f"""
[Albedo](Textures/albedo.png) and [emission](Textures/emissive.png) are sRGB. [Height](Textures/height.png) drives the [OpenGL +Y normals](Textures/normal.png). [MER](Textures/mer.png) packs [metallic](Textures/metallic.png), maximum cold emission and [roughness](Textures/roughness.png) in RGB order.

## Rebuild and checks

Run `/usr/bin/python3 Source/build_alatreon_ls_v3.py` with NumPy and Pillow. Use `--export` for the project, textures, audit and documentation, or `--preview` for the four preview PNGs. The [builder](Source/build_alatreon_ls_v3.py) reads the approved model directly. Both preview renderers are the supplied Python tools. No Blender rendering is involved.

The {SIZE} × {SIZE} atlas uses {PPU} px/BB rounded to whole texels and {PAD} px replicated padding per face. The audit covers {stats['faces']:,} faces and {stats['texels']:,} unpadded texels. Quiet coverage is {stats['quiet_pct']}% overall with a {stats['min_face_quiet_pct']}% minimum per face. The minimum UV determinant is {stats['min_uv_det']} px². UV overlaps, checkerboards, orphans, cold emission pixels and emission leaks all measure zero.

Reloaded vertices agree exactly at nine clip joins and both loop seams. There are no scale tracks. Scabbard clearance was reviewed visually with the fitted W1 overlap intact. Live Blockbench playback and the W2 art review remain unverified.
"""
    (ROOT/'README.md').write_text(notes,encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--export',action='store_true',help='Build the project and audit without rendering')
    mode.add_argument('--preview',action='store_true',help='Render from the existing project and maps')
    args = parser.parse_args()
    for d in (MODEL.parent,TEX,PREVIEW):
        d.mkdir(exist_ok=True)
    if not args.preview:
        stats = export()
        document(stats)
        print(f"{stats['cubes']} cubes, {stats['bones']} bones, {stats['faces']} faces, "
              f"{stats['quiet_pct']}% quiet. See Preview/deai_metrics.json",flush=True)
    if not args.export:
        previews(fast.BBScene(MODEL))


if __name__ == '__main__':
    main()
