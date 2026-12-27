#!/usr/bin/env python3
"""Safi's Shatterblade. Offline repaint, motion/texture proofs and software studio."""
import base64
import copy
import hashlib
import io
import json
import math
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
IN, TX, PRE = (ROOT / k for k in ('_inputs', 'Textures', 'Preview'))
V1 = IN / 'v1_Safijiiva_GS.bbmodel'
OUT = ROOT / 'Model/Safijiiva_GS_V2.bbmodel'
sys.path.insert(0, str(IN))
try:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont, ImageFilter, PngImagePlugin
except ModuleNotFoundError:
    # The project machine has a bare system Python and this provisioned runtime.
    py = Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3'
    if __name__ == '__main__' and py.is_file() and not py.samefile(sys.executable):
        os.execv(str(py), [str(py), '-B', *sys.argv])
    raise

import v1_build_safijiiva_gs as v1
import deai_mc_tex as craft
import preview_pbr as ggx
import preview_bbmodel_fast as fast

SIZE, DENSITY, PAD = 512, 4, 2
STRIPS = (v1.MASTER, v1.VEINS)
SIZES = (SIZE, 128, 256)
CHANNELS = (*craft.CHANNELS, 'mer')
BINDINGS = dict(albedo='color', normal='normal', height='height', mer='mer')
WIDE = ('west', 'east')
CUT = ('heel_edge', 'long_edge', 'edge_bend', 'chop', 'sickle', 'claw_edge', 'claw_point')
HARDWARE = ('grip_band_0','grip_band_3','grip_band_8','ferrule','pommel_heel','throat')
# Each column is a painted pigment, relief in BB's neutral-128 scale, perceptual
# roughness and metalness. Reflection values on a plane do not emboss the slash.
INK = {
    'carapace': ('52203c 702044 942544 b83143 d64842 ec614a ff805b',
                 [124,125,127,129,130,132,134], [163,159,153,148,142,134,127], [22,26,30,36,41,46,50]),
    'obsidian': ('130f25 201932 2b2744 383757 484969 606082 727497 55375e',
                 [124,125,127,129,130,131,133,128], [177,173,169,162,158,152,143,165], [0]*8),
    'leather': ('50242b 602932 733236 874039 9a4e3c ab6046 bf7d57',
                [121,124,126,129,131,132,134], [232,227,222,217,213,210,206], [0]*7),
    'bronze': ('492035 743538 a85133 c47437 e3a452 f7d280 fff0b6',
               [123,125,127,129,130,132,133], [96,93,88,85,81,74,69], [210,214,218,221,225,230,234]),
    'steel': ('33142f 631d37 952a3e cb494a e88772 ffc6a2 9baad0 c6e6f6 f3fcff',
              [121,124,126,129,130,132,130,132,134], [94,90,85,78,73,69,73,69,62],
              [211,215,218,224,231,234,231,234,239]),
    'amber': ('381127 70152b a6281e d94812 f9780e ffad15 ffda41 fff489 ffffe0',
              [125,126,127,128,129,130,131,132,133], [105,100,97,94,92,90,87,85,83], [0]*9),
    'violet': ('180f2b 301346 50196f 75219c 9930c9 b745f4 da78ff eeb5ff ffeaff',
               [125,126,127,128,129,130,131,132,133], [111,107,104,100,98,91,89,86,84], [0]*9)
}
P = {k: v1.colors(v[0]) for k,v in INK.items()}
BEAT = np.array([1., .89, .57, .26, 0., .15, .48, .826])
LUMA = np.array([.2126,.7152,.0722])


def material(n, t):
    if t:
        return ('amber','violet')[t-1]
    if n in CUT:
        return 'steel'
    if n in HARDWARE:
        return 'bronze'
    if n.startswith(('grip_band','lower_grip')) or n == 'grip':
        return 'leather'
    if n.startswith('eye_lid'):
        return 'carapace' if n.endswith('_ridge') else 'obsidian'
    if n.startswith(('limbus','iris','pupil')):
        return 'obsidian'
    if v1.paint[n] == v1.SCALE or n.endswith('_lip'):
        return 'carapace'
    return 'obsidian'


def stamp(rows, w, h):
    return v1.stamp(rows.split(), w, h)


# Masks read from edge to spine on the west cheek. The shadow of each scute
# tapers away before meeting the next crest. The three paintings are distinct.
SCUTES = [
    """4444444333333 4555544433333 5544444433222 4444443332222
       4444333322233 4433333223333 3333333333333 3333333344433
       3333344444332 3334444333222 3344433332222 3333333222222 3333222222211 3322222221111""",
    """555444433333322 554444333344432 444433334444332 444333344433332
       443333333332222 433344333322222 333443333222233 334433322223333
       333333222333333 333332233333443 333333333344433 233333334443332
       223333333333222 222333333322222 222222222222211 222222211111111""",
    """55554444443333333 56655444443333333 55444443333334443 44444333333444433
       44433333334443333 44333333333333332 43333344443333222 33334444433332222
       33444433333222233 34433333322223333 33333332222333333 33333222333333443
       33333333333444433 23333333334433322 22233333333332222 22222222222221111 22222221111111111"""
]
# Closed lids bow around the eye. One red crest sits outside the blue-black seal.
LID = """333444445555555544444333 334444443333333344444433
         344433332222222233334443 444332222111111222233444
         443322211111111112223344 332221111000000111122233
         332111100000000001111233 221100000000000000001122"""
RIDGE = """3344455555555443333 3444444444444444332 4443333333333344433 3332222222222223333 2222111111111112222"""
BROW = """22333444444444444333322 33444433333333333444433 44433333222222233333444
          43333222221112222233334 33322221111111112222333 22221111111111111112222
          22111111000000011111122 11110000000000000001111"""
# A feature line travels up the bank and across the hooked crown. Coordinates
# are model Y,Z, shared by all seven overlapping spars before UV mirroring.
def shell(n, side, u, v, e):
    h,w = u.shape
    if side in WIDE:
        if n.endswith('_scute'):
            return stamp(SCUTES[int(n.split('_')[2])-1],w,h)
        if n.endswith('_lip'):
            a = stamp('554 554 544 443 443 433 333 332 322 222',w,h)
            if '_3_' in n or '_1_' in n:
                a[:max(2,h//7),0] = 6
            return a
        if n.endswith('_scale'):
            return stamp('333333222 433332222 333322222 332222221 222222211 222211111 221111100',w,h)
        if n.endswith('_sill'):
            return stamp('433 433 333 332 332 222 222 221',w,h)
        if n.startswith('eye_lid'):
            a = stamp(RIDGE,w,h)
            return a[::-1] - 1 if 'lower' in n else a
        if n.endswith('_canthus'):
            return stamp('344 444 443 333 332 222 222 221',w,h)
        if n == 'guard_bridge':
            return stamp('4444333333334444 4333332222333334 3332222112222333 3222211111122223 2221111111111222',w,h)
        dy,dz = np.subtract(e['to'],e['from'])[1:]
        a = math.radians(e['rotation'][0])
        y = e['origin'][1] + dy*(.5-v)*math.cos(a) - dz*(u-.5)*math.sin(a)
        z = e['origin'][2] + dy*(.5-v)*math.sin(a) + dz*(u-.5)*math.cos(a)
        # Signed depth from the upper-left silhouette. Blunt facets pick up
        # warmer reflected red next to the hone and cool plum near the spine.
        bank = z + np.interp(y,[12,18,27,29,32,36],[2.25,4.75,7.05,7.25,5.1,0])
        hook = np.interp(z,[-8,-6,-2,2,6,9],[29,31,33.7,35,36.35,37])-y
        depth = np.minimum(bank,hook)
        light = 4.15 - .48*depth + .27*np.cos(.81*y+.39*z)
        # Swept, open chevrons are placed individually in the common field.
        for Y,Z,span,rise in [(14,-2.7,2.7,2.3),(17.5,-4,2.8,2.65),(21.8,-5,2.7,2.0),
                              (24,-6,3.2,3.3),(26.6,-6.4,3.2,2.55),(28.8,-6,3.4,2.25),
                              (30.3,-3.9,3.8,1.65),(31.75,-1.4,3.8,1.6),(33.2,1.6,3.4,.9),(34.25,2.75,2.3,1.15),(34.7,4.45,2.6,1.46)]:
            t = (z-Z)/span
            d = y-Y-rise*(1-(1-t)**2)
            inside = (t>0)&(t<1)
            light += np.where(inside & (d>-.48) & (d<.13) & (t<.84), .84, 0.)
            light -= np.where(inside & (d<-.65) & (d>-1.26) & (t>.29), .78, 0.)
        if n in ('claw_crest','claw_keel'):
            light -= .78+.39*u
        ink = np.rint(light).clip(1,5).astype(int)
        ink[(depth<.76)&(depth>-.1)&(((y>26.8)&(y<28.1))|((z>-2.9)&(z<-.9)&(y>32)))] = 6
        return ink
    # Cross sections share a single diffuse light direction.
    return body(u, v, side, 3.12-(.45 if n.endswith('_scale') else 0))


def body(u,v,side,mid):
    bias = dict(up=.92,down=-1.23,south=-.58,north=.27,east=.0,west=.0)[side]
    f = .53-.88*v-.39*u+.28*np.cos(5*u+3*v)
    return np.rint(mid+bias+f).clip(1,5).astype(int)


def glass(n,side,u,v):
    h,w = u.shape
    if n.startswith('pupil'):
        a = np.zeros_like(u,int)
        if 'core' in n and side in WIDE:
            a[(u<.42)&(v<.32)] = 4
        return a
    if n.endswith('_seal'):
        return stamp('33221100000000112233',w,h)
    if n.endswith(('_rim','_bed')) or n in ('load_spine','rib_land') or n.startswith(('limbus','iris')):
        return body(u,v,side,1.38)-1
    if side in WIDE and n.startswith('eye_lid'):
        a = stamp(LID,w,h)
        return a if 'upper' in n else a[::-1]
    if n in ('brow','cheek') and side in WIDE:
        a = stamp(BROW,w,h)
        return a if n == 'brow' else a[::-1]
    if side in ('up','down'):
        return body(u,v,side,2.65)
    if n.startswith(('fang','talon_edge','talon_hook_edge')):
        u = 1-u
    if n.startswith('spine_') and 'rail' not in n:
        # A single fold runs across the tooth. The small tips quietly taper.
        a = body(u,v,side,2.52)
        if side in WIDE:
            a = stamp('5544332 4443322 4333322 3333221 3322211 2222111 2211111',w,h)
            if n.endswith('_barb'):
                a = stamp('44 43 33 32 22 21',w,h)
            if n.endswith('_blade'):
                a = stamp('55443 54433 44332 43322 33222 33211',w,h)
        return a
    if n == 'pommel' and side in WIDE:
        return stamp('3444443333333344 3343332222223344 3322222111122233 2222111111111222 2111111000011112',w,h)
    if 'rail' in n:
        return stamp('233321 223321 222221 122221 112221 112211',w,h)
    p = u + .26*v - .08*np.sin(4.15*v)
    tone = body(u,v,side,2.35)
    if side in WIDE or n.startswith(('fang','crown','talon')):
        tone = np.rint(3.52 - 1.67*p - .68*v + 1.91*np.exp(-((p-.35)/.152)**2)).clip(1,5).astype(int)
        tone[(p>.29)&(p<.43)&(v<.3)] = 5
        if n.endswith(('_bow','_point')) and side in WIDE:
            tone[(p>.29)&(p<.4)&(v<.26)] = 6
        if min(w,h)>=6:
            tone[(p>.57)&(p<.75)&(v>.48)&(v<.81)] = 7
            tone[(v>.81-.21*u)&(v<.9-.2*u)&(u<.46)] -= 1
    return tone


def binding(n,side,u,v):
    h,w = u.shape
    if side in ('up','down'):
        return body(u,v,side,2.5)
    if n.startswith('grip_band'):
        i = int(n.split('_')[-1])
        if i in (1,4,9):
            return stamp('33444322 22333311 11122211' if i!=4 else '33444322 23336611 11222211',w,h)
        # Two short paired stitches and an underfold on alternating wraps.
        rows = {2:'34432211 11226622', 5:'34443322 22666222', 6:'33444322 12266611', 7:'34433322 22666222'}
        return stamp(rows[i],w,h)
    a = body(u,v,side,3.4)
    for j,y in enumerate([.75,5.9,10.4,15.3,20.5,25.,30.] if n=='grip' else [1.1,6.9,12.75,17.6]):
        d = v*h-y-(u if j%2 else 1-u)*3.85
        a[(d>-.42)&(d<=.7)] = 2
        a[(d>.7)&(d<=1.45)] = 3
        a[(d>1.45)&(d<2.95)&(u<.68)] = 4
        a[(d>2.95)&(d<3.95)&(u>.72)] = 1
    return a


def bronze(n,side,u,v):
    if side in ('up','down'):
        return body(u,v,side,2.65)
    h,w = u.shape
    a = stamp('3455554433223344 3456654322112344 2345543221111233 1234432111001122 1123321100112222',w,h)
    if n == 'ferrule':
        a = stamp('344555443333444422211233 345665433222333321111223 234555322111223321111123 123443211000112211000112 223333222111222222111122 123444433222334444222233 112333222211222333211122',w,h)
    if n.startswith('grip_band'):
        a = stamp('355544334 456633234 234321112',w,h)
    return a


def hone(n,side,u,v):
    # Local u=0 follows the negative-Z razor. Blend the signed longitudinal
    # coordinate at the joints so the reflections cross the old cube breaks.
    offsets = [0,5.65,14.5,16.1,19.45,25.0,30.45]
    lengths = [6.35,10.32,2.64,4.04,6.62,7.15,4.86]
    j = CUT.index(n)
    h,w = u.shape
    if side in ('north','south'):
        if side == 'south':
            return body(u,v,side,2.05)
        s = offsets[j]+(1-v)*lengths[j]
        a = np.where((s<4.5)|((s>13)&(s<21))|(s>29),7,5)
        a[(s>20)&(s<23.4)] = 8
        a[(s>8.2)&(s<8.88)] = 3
        return a
    if side in ('up','down'):
        return stamp('7777 4444 3333 3333 2222',w,h) if side=='up' else stamp('1111 2222 2222 4444',w,h)
    s = offsets[j]+(1-v)*lengths[j]
    if n == 'edge_bend':
        s += u*1.33
    a = np.select([u<.15,u<.32,u<.52,u<.70,u<.84],[7,4,2,1,0],1).astype(int)
    # Reflected sky, a warm secondary strip, then a deep garnet fuller.
    a[(u<.16)&(((s>5)&(s<12.5))|((s>19.4)&(s<24))|(s>32))] = 8
    a[(u<.16)&((s<3.7)|((s>15)&(s<18)))] = 5
    a[(u>=.16)&(u<.35)&((s>12)&(s<17))] = 5
    for center,width in [(6.45,1.0),(19.93,1.42),(29.6,1.02)]:
        d = s-center-u*2.5
        a[(abs(d)<width+.57)&(u<.48)] = 6
        a[(abs(d)<width)&(u<.45)] = 7
        a[(abs(d)<width*.49)&(u<.43)] = 8
    for at in (8.39,22.65,31.76):
        d = s-at-.9*u
        a[(abs(d)<.39)&(u<.32)] = 1
        a[(d>.38)&(d<.93)&(u<.32)] = 5
    return a


# Aim the amber rays inward at the existing 3-D obsidian pupil. The asymmetric
# window reflection at ten o'clock is a separate cluster from the hot inner ring.
IRIS = """
0011223221100
0112334332210
1123455554321
1235566665432
2348857776432
3458867776543
3456667774453
4555777776654
3356677776554
4556777776543
3455777776654
3445677776554
2345667765543
2346556655432
1234455554321
0112334332210
0011223221100"""
FLARE = """000112233332211000 001222344443222100 012333455554333210
            122344566665443221 123444566665444321 123444566665444321
            123344566665443321 012333455554333210 001222344443222100 000112233332211000"""
WELL = """000000000000 000001100000 000011110000 001122221100 001223322110
          001233332211 011233332211 011233333211 112233333211 011233332210
          011233332110 001223322110 001122221100 000112211000 000011110000 000000000000"""
VEIN = ('12663 13552 14662 35771 46771 46641 77531 67321 55211 66211 33111 22111',
        '11442 12552 13662 13663 13577 12577 22663 35772 46771 47641 77311 66311 35211 35211',
        '13221 15321 16521 16521 26621 47621 47731 33771 13772 12577 12577 13662 14662 35741 35641 23311')


def light(n,side,u,v):
    h,w = u.shape
    if n.startswith('iris'):
        rows = FLARE if 'flare' in n else IRIS
    elif n.startswith('limbus'):
        rows = '0000111111110000 0011112222111100 0112233333322110 1223333333333221 1223333333333221 0112233333322110 0011112222111100 0000111111110000'
    elif n == 'grip_guard':
        rows = '000000011333311000000 000000113555311000000'
    elif n == 'throat':
        rows = '111222333222111 112233444332211 122334666433221 123346666643321 122334666433221 112233444332211 111222333222111'
    elif n.startswith('fire_spark'):
        rows = '66 77 55'
    elif n.startswith('violet'):
        rows = '66 77 55 44' if n.endswith('_shard') else '44 33'
    elif n.endswith('_bed'):
        rows = WELL
    elif side in WIDE and n.endswith('_vein'):
        rows = VEIN[int(n.split('_')[2])-1]
    elif n.endswith('_fork'):
        rows = '233 244 455 556 566 677'
    elif n.endswith('_branch'):
        rows = '5566 4566 4455 3344 2233'
    else:
        rows = '333 444 555 555 444 333'
    return stamp(rows,w,h)


def codes(e,side,t,w,h):
    n = e['name']
    mat = material(n,t)
    y,x = np.indices((h,w))
    u,v = (x+.5)/w,(y+.5)/h
    if t:
        a = light(n,side,u,v)
    elif mat == 'carapace':
        a = shell(n,side,u,v,e)
    elif mat == 'steel':
        a = hone(n,side,u,v)
    elif mat == 'obsidian':
        a = glass(n,side,u,v)
    elif mat == 'bronze':
        a = bronze(n,side,u,v)
    else:
        a = binding(n,side,u,v)
    if side == 'east':
        a = a[:,::-1]
    return mat, a.copy()


def keys(a):
    return craft._rgb_key(a) if a.ndim == 3 else a


def check_mask(a):
    # Also check each component separately. This catches ties in MER and
    # normal quantization even where the complete RGB triplets differ.
    c = craft.checker(a)
    return c.any(-1) if c.ndim == 3 else c


def clean(index, tables=()):
    """Connect clipped brush tips and resolve alternating diagonal pairs.
    A normal is moved as one vector, never three independently edited bytes.
    """
    a = index.copy()
    for turn in range(30):
        alone = craft.singles(keys(a))
        bad = check_mask(a)
        for t in tables:
            bad |= check_mask(t[a])
        if not (alone.any() or bad.any()):
            return a
        if turn == 16:
            # Very short faces can have two competing quantization ties.
            # Collapse only the affected 2x2 corner into one brush stroke.
            for y,x in zip(*np.nonzero(bad)):
                a[y:y+2,x:x+2] = a[y,x]
        else:
            a[:-1,:-1][bad] = a[:-1,1:][bad]
        for y,x in zip(*np.nonzero(alone)):
            p = a[y,x].astype(int)
            q = min(craft.neighbors(y,x,*alone.shape),key=lambda ij: np.abs(a[ij]-p).max())
            a[y,x] = a[q]
    raise ValueError(('Quantization did not converge',a))


def normal(height):
    # Sobel on THIS face only. Join single quantized corner normals to the
    # nearest four-connected direction for the stronger, exact RGB audit.
    return clean(craft.normals(height))


def paint(e,side,t,w,h):
    mat, a = codes(e,side,t,w,h)
    rgb = P[mat]
    surf = np.array(INK[mat][1:],np.uint8).T
    tables = [rgb,surf]
    if t:
        # Keep a distinct, ordered RGB ladder at every instant. Phase changes
        # travel from the heel through the third rib without temporal dithering.
        n = e['name']
        lag = .8+.22*int(n.split('_')[2]) if n.startswith('armor_rib_') else 1.
        gain = np.array([.84,.55,.34]) if t == 1 else np.array([.53,.34,.81])
        ramp = np.rint(rgb[None]*(gain+(1-gain)*BEAT[:,None,None]**lag)).astype(np.uint8)
        tables.extend(ramp)
    a = clean(a,tables)
    pigment = rgb[a]
    ht,rough,metal = surf[a].transpose(2,0,1).copy()
    if mat == 'steel':
        # Reflection moves independently of the ground bevel.
        x = np.arange(w)[None,:]
        edge = x if side == 'west' else w-x-1
        if side in WIDE:
            ht[:] = np.interp((edge+.5)/w,[0,.24,.58,.8,1],[135,131,128,122,127]).round()
            ht = clean(ht)
    emission = pigment.copy() if t else np.zeros_like(pigment)
    mask = np.full_like(ht,255 if t else 0)
    maps = dict(albedo=np.dstack((pigment,np.full_like(ht,255))), normal=normal(ht), height=ht,
                roughness=rough,metallic=metal,emissive=emission,mer=np.dstack((metal,mask,rough)))
    return maps,ramp[:,a] if t else None


def layout(model):
    # Reserve the top-left patch for both strips. A two-pixel gap OUTSIDE
    # the edge extrusions prevents singleton background pixels and seam checks.
    tasks = []
    for i,e in enumerate(model['elements']):
        dims = np.maximum(2,np.floor(DENSITY*np.subtract(e['to'],e['from'])+.50000001)).astype(int)
        for side, f in e['faces'].items():
            w,h = map(int,dims[list(v1.FACE_AXES[side])])
            tasks.append((f['texture'] or 3,-h,-w,i,side))
    sky = np.full(SIZE,2)
    for page,nh,nw,i,side in sorted(tasks):
        t,w,h = page%3,-nw,-nh
        available = SIZES[t]
        tw, th = w+2*PAD+2,h+2*PAD+2
        spans = np.lib.stride_tricks.sliding_window_view(sky[2:available],tw).max(axis=1)
        x = int(spans.argmin())+2
        y = int(spans.min())
        assert y+th <= available,(page,i,side,y+th)
        sky[x:x+tw] = y+th
        e = model['elements'][i]
        rect = [x+PAD,y+PAD,x+PAD+w,y+PAD+h]
        e['faces'][side] = dict(uv=rect,texture=t)
        yield e,side,t,x,y,w,h


def png(k,values):
    stream = io.BytesIO()
    info = PngImagePlugin.PngInfo()
    if k in ('albedo','emissive',*STRIPS):
        info.add(b'sRGB',b'\x00')
    Image.fromarray(values).save(stream,format='PNG',pnginfo=info,compress_level=9)
    return stream.getvalue()


def build(old):
    m = copy.deepcopy(old)
    m.update(name="06 | Safi's Shatterblade · 赤龙觉醒大剑 V2",resolution=dict(width=SIZE,height=SIZE))
    group = m['texture_groups'][0]
    group['name'] = "Shatterblade • Dragon carapace"
    maps = {}
    base = dict(albedo=[27,18,38,255],height=128,normal=[128,128,255],metallic=0,
                roughness=220,emissive=[0]*3,mer=[0,0,220])
    for k,v in base.items():
        maps[k] = np.broadcast_to(np.array(v,np.uint8),(SIZE,SIZE)+np.shape(v)).copy()
    strips = {t:np.zeros((8,SIZES[t],SIZES[t],4),np.uint8) for t in (1,2)}
    for strip in strips.values():
        strip[:,:,:,3] = 32
    for e,s,t,x,y,w,h in layout(m):
        try:
            channels, lit = paint(e,s,t,w,h)
        except Exception:
            print('Failed at',e['name'],s)
            raise
        area = np.s_[y:y+h+2*PAD,x:x+w+2*PAD]
        for k,a in channels.items():
            maps[k][area] = np.pad(a,[(PAD,PAD)]*2+[(0,0)]*(a.ndim-2),mode='edge')
        if t:
            strips[t][(slice(None),*area,slice(3))] = np.pad(lit,((0,0),(PAD,PAD),(PAD,PAD),(0,0)),mode='edge')
    for t,k in enumerate(STRIPS,1):
        maps[k] = strips[t].reshape(-1,SIZES[t],4)
    textures,files = [],{}
    for i,k in enumerate(('albedo',*STRIPS,'normal','height','mer','roughness','metallic','emissive')):
        data = files[k] = png(k,maps[k])
        h,w = maps[k].shape[:2]
        tex = dict(name=k+'.png',id=str(i),uuid=v1.uid('texture/'+k),internal=True,path='',
                   width=w,height=h,uv_width=w,uv_height=w,visible=i<3,file_format='png',
                   render_mode='default',source='data:image/png;base64,'+base64.b64encode(data).decode())
        if k in BINDINGS:
            tex.update(group=group['uuid'],pbr_channel=BINDINGS[k])
        elif k in STRIPS:
            tex.update(render_mode='emissive',fps=10,frame_time=2,frame_order_type='loop',frame_interpolate=False)
        textures.append(tex)
    m['textures'] = textures
    return (json.dumps(m,ensure_ascii=False,separators=(',',':'))+'\n').encode(),files


def digest(a):
    return hashlib.sha256(a).hexdigest()


def motion_proof(old,m):
    # Check every non-paint field, including the parked FX, pivots and UUIDs.
    def unpaint(items):
        return [{k:v for k,v in e.items() if k!='faces'} for e in items]
    assert unpaint(old['elements']) == unpaint(m['elements'])
    assert len(m['animations'])==4
    assert all(old[k]==m[k] for k in ('meta','model_identifier','outliner','groups','animations'))
    assert all(set(a['faces'])==set(b['faces'])==set(v1.FACE_AXES) and
               all(a['faces'][s]['texture']==b['faces'][s]['texture'] for s in v1.FACE_AXES)
               for a,b in zip(old['elements'],m['elements']))
    assert len(m['elements'])==164 and all(e['type']=='cube' for e in m['elements'])
    assert len(m['groups'])==32
    rotations = np.array([e['rotation'] for e in m['elements']])
    assert (np.count_nonzero(rotations%90,axis=1)<=1).all()
    root = m['outliner'][0]
    lock = dict(m,elements=m['elements'][:v1.N],groups=m['groups'][:v1.BONES],
                outliner=[dict(root,children=root['children'][:-1])])
    r = v1.verify_structure(lock)
    joins,fx = v1.inspect_motion(m)
    assert max(joins.values())==0.
    val = r['validation']
    samples = sum(r['samples'].values())
    val.update(samples=samples,pair_samples=samples*val['cross_component_pairs'])
    val.update(extra_fx_sat=fx_sat(m))
    return dict(cubes=164,structural_cubes=v1.N,vfx_cubes=13,groups=len(m['groups']),meshes=0,
                geometry_equal=True,hierarchy_equal=True,face_assignments_equal=True,animations_equal=True,
                geometry_sha256=v1.geometry_digest(m),structural_sha256=r['w2_geometry_sha256'],
                structural_ortho_pct=round(100*r['orthogonal_cubes']/v1.N,4),
                ortho_cubes=r['orthogonal_cubes'],ortho_all_pct=round(100*r['orthogonal_cubes']/164,4),
                multi_axis_cubes=0,structural_bounds_bb=r['bounds_bb'],validation=val,vfx=fx,joins=joins,
                max_boundary_error=max(joins.values()),fps=v1.FPS,samples_per_frame=4,
                animations={a['name']:dict(samples=r['samples'][a['name']],frames=round(24*a['length']),
                    keyframes=sum(len(t['keyframes']) for t in a['animators'].values())) for a in m['animations']})


def fx_sat(m):
    """Complement V1's continuous conservative FX proof with actual visible OBBs."""
    rest = v1.geometry(dict(m,elements=m['elements'][:v1.N],
                       outliner=[dict(m['outliner'][0],children=m['outliner'][0]['children'][:-1])]))
    elems = m['elements']
    fx = elems[v1.N:]
    parent = {e:g['uuid'] for g in m['outliner'][0]['children'][-1]['children'] for e in g['children']}
    bones = {g['uuid']:g for g in m['groups']}
    owners = [parent[e['uuid']] for e in fx]
    piv = np.array([bones[k]['origin'] for k in owners])
    center = np.array([e['origin'] for e in fx])
    half = np.array([v1.rotation(*e['rotation']).T * (np.subtract(e['to'],e['from'])/2)[:,None] for e in fx])
    i,j = np.triu_indices(len(elems),1)
    labels = np.array(['structure']*v1.N+owners)
    keep = labels[i]!=labels[j]
    i,j = i[keep],j[keep]
    checks = 0
    for clip in m['animations']:
        tracks = v1.decode(clip)
        def read(ch):
            return np.stack([tracks[bones[k]['name'],ch] for k in owners],1)
        pos,angles,scales = map(read,('position','rotation','scale'))
        for n in range(round(96*clip['length'])+1):
            a,b = n//4,min(n//4+1,len(pos)-1)
            d = n%4/4
            delta,ang,scale = [q[a]*(1-d)+q[b]*d for q in (pos,angles,scales)]
            visible = np.r_[np.ones(v1.N,bool),scale[:,0]>0]
            active = visible[i]&visible[j]
            if not active.any():
                continue
            c,e = v1.pose(rest,clip,n/96)
            R = np.array([v1.rotation(*r).T for r in ang])
            c = np.vstack((c,piv+delta+np.einsum('ni,nij->nj',(center-piv)*scale,R)))
            e = np.vstack((e,(half*scale[:,None,:])@R))
            gaps = v1.sat(c,e,i[active],j[active])
            assert gaps.min()>=-1.e-6
            checks += len(gaps)
    return dict(cross_component_pairs=len(i),visible_pair_samples=checks,penetrations=0,
                scope='FX vs structure and other visible FX groups. Excludes same-crystal welds and zero scale.')


def decode_maps(m,files=None):
    maps = {}
    for i,t in enumerate(m['textures']):
        k = Path(t['name']).stem
        data = base64.b64decode(t['source'].split(',')[1],validate=True)
        if files is not None:
            assert data == files[k] == (TX/t['name']).read_bytes()
            assert t['uuid']==v1.uid('texture/'+k) and t['id']==str(i) and t['internal']
        a = np.asarray(Image.open(io.BytesIO(data)))
        assert a.dtype==np.uint8 and a.shape[:2]==(t['height'],t['width'])
        maps[k] = a
    return maps


def score(p):
    # The first two criteria are stronger than the helper's threshold test.
    return [int(check_mask(p).sum()),int(craft.singles(keys(p)).sum()),int(craft.isolated(p).sum())]


def defects(m,maps):
    # Count the used regions once per static map, plus only the actual
    # animated faces on their own strip, for each of eight source frames.
    sums = {k:np.zeros(3,np.int64) for k in maps if k in (*CHANNELS,*STRIPS)}
    frames = {k:np.zeros((8,3),np.int64) for k in STRIPS}
    for obj in m['elements']:
        for face in obj['faces'].values():
            x,y,r,b = face['uv']
            for k in CHANNELS:
                if k in maps:
                    sums[k] += score(maps[k][y:b,x:r])
            if face['texture']:
                k = STRIPS[face['texture']-1]
                strip = maps[k]
                for j,a in enumerate(strip.reshape(8,-1,strip.shape[1],4)):
                    frames[k][j] += score(a[y:b,x:r])
    for k in STRIPS:
        sums[k] = frames[k].sum(0)
    def describe(seq):
        return dict(zip(('component_checkers','exact_orphans','orphans_over_12'),map(int,seq)))
    return dict(face_totals=describe(sum(sums.values())),by_channel={k:describe(s) for k,s in sums.items()},
                strip_frames={k:[describe(s) for s in fr] for k,fr in frames.items()},
                atlas={k:describe(score(maps[k])) for k in sums})


def range_of(a):
    return [int(a.min()),int(a.max())]


def material_stats(m,maps,strict):
    groups = {}
    quiet = {}
    borders = white = 0
    for e in m['elements']:
        for s,f in e['faces'].items():
            x,y,r,b = f['uv']
            k = material(e['name'],f['texture'])
            crop = np.s_[y:b,x:r]
            rgb = maps['albedo'][crop][:,:,:3]
            groups.setdefault(k,[]).append(np.column_stack([rgb.reshape(-1,3)]+[
                maps[a][crop].ravel() for a in ('roughness','metallic','height')]))
            if k in ('carapace','leather','obsidian'):
                frame,rims = craft._edge_test(rgb)
                white += rims
                borders += frame
            if strict or k=='carapace':
                pal = P[k] if strict else np.vstack((v1.RED,v1.BLADE))
                match = (rgb[:,:,None,:]==pal).all(-1)
                assert match.any(-1).all(), (e['name'],s,k)
                idx = match.argmax(-1).ravel()
                if not strict:
                    idx %= 8
                if k=='obsidian':
                    idx[idx==7]=3
                if k=='steel':
                    idx = np.array([0,1,2,3,4,5,4,5,6])[idx]
                modal = np.bincount(idx).argmax()
                quiet.setdefault(k,[]).append((int((abs(idx-modal)<=1).sum()),len(idx)))
    result = {}
    for k,rows in groups.items():
        a = np.concatenate(rows)
        delta = np.ptp(a[:,:3]@LUMA)/2.55
        info = dict(faces=len(rows),texels=len(a),delta_L_pct=round(float(delta),4),
                    roughness=range_of(a[:,3]),roughness_mean=round(float(a[:,3].mean()/255),5),
                    metallic=range_of(a[:,4]),metallic_mean=round(float(a[:,4].mean()/255),5),
                    height=range_of(a[:,5]))
        if k in quiet:
            count,total = np.sum(quiet[k],0)
            info.update(quiet_pct=round(float(100*count/total),4),
                        min_face_quiet_pct=round(min(100*q/n for q,n in quiet[k]),4))
        result[k] = info
    if strict:
        assert not (borders or white)
        assert result['carapace']['min_face_quiet_pct']>=65
        for name,limit in (('carapace',48),('obsidian',40),('leather',38)):
            assert result[name]['delta_L_pct']<=limit
        for name,(rough,metal) in {'leather':craft.MATTE,'carapace':craft.SATIN,
                                   'steel':craft.STEEL,'bronze':craft.STEEL}.items():
            for label,limits in [('roughness',rough),('metallic',metal)]:
                low,high = result[name][label]
                assert limits[0]<=low<=high<=limits[1]
        assert result['steel']['delta_L_pct']>=70
        assert all(result[k]['min_face_quiet_pct']>=50 for k in ('steel','leather','obsidian','bronze'))
        assert result['leather']['metallic']==[0,0] and abs(result['leather']['roughness_mean']-.85)<.035
    return dict(materials=result,black_four_sided_borders=borders,matte_white_rims=white,
                height_range=range_of(maps['height']))


def atlas_proof(m,maps):
    group, = m['texture_groups']
    assert group['is_material']
    assert {Path(t['name']).stem:t['pbr_channel'] for t in m['textures']
            if t.get('group')==group['uuid']}==BINDINGS
    assert m['resolution']==dict(width=SIZE,height=SIZE)
    assert len(m['textures'])==len(set(t['uuid'] for t in m['textures']))==len(maps)
    assert tuple(Path(t['name']).stem for t in m['textures'][:3])==('albedo',*STRIPS)
    assert set(maps)==set((*CHANNELS,*STRIPS))
    assert (maps['albedo'][:,:,3]==255).all()
    for k in CHANNELS:
        assert maps[k].shape[:2]==(SIZE,SIZE)
    mer = maps['mer']
    assert np.array_equal(mer[:,:,0],maps['metallic']) and np.array_equal(mer[:,:,2],maps['roughness'])
    assert np.array_equal(np.where(mer[:,:,1:2]>0,maps['albedo'][:,:,:3],0),maps['emissive'])
    strips,meta = {},{}
    for t,k in enumerate(STRIPS,1):
        desc = m['textures'][t]
        size = SIZES[t]
        assert desc['render_mode']=='emissive' and desc['uv_width']==desc['uv_height']==size
        assert desc['fps']==10 and desc['frame_time']==2 and desc['frame_order_type']=='loop'
        assert not desc['frame_interpolate']
        a = maps[k].reshape(8,size,size,4)
        assert (a[:,:,:,3]==32).all() and len({b.tobytes() for b in a})==8
        diff = np.diff(a.astype(int),axis=0)
        assert diff[:4].max()<=0 and diff[4:].min()>=0
        strips[t] = a
        meta[k] = dict(frame_size=size,frames=8,unique_frames=8,fps=10,alpha=32,monotone_rgb=True)
    occupied = np.zeros((SIZE,SIZE),bool)
    det,counts = [],[0,0,0]
    for e in m['elements']:
        for s,f in e['faces'].items():
            t = f['texture']
            counts[t] += 1
            x,y,r,b = f['uv']
            assert PAD<=x<r<=SIZES[t]-PAD and PAD<=y<b<=SIZES[t]-PAD and not f.get('rotation')
            det.append((r-x)*(b-y))
            box = np.s_[y-PAD:b+PAD,x-PAD:r+PAD]
            crop = np.s_[y:b,x:r]
            assert not occupied[box].any()
            occupied[box] = True
            for k in CHANNELS:
                a = maps[k]
                assert np.array_equal(a[box],np.pad(a[crop],((PAD,PAD),)*2+((0,0),)*(a.ndim-2),'edge'))
            assert np.array_equal(maps['normal'][crop],normal(maps['height'][crop]))
            assert (mer[crop][:,:,1]==(255 if t else 0)).all()
            if t:
                a = strips[t]
                assert np.array_equal(a[0,y:b,x:r,:3],maps['emissive'][crop])
                assert np.array_equal(a[:,y-PAD:b+PAD,x-PAD:r+PAD],
                        np.pad(a[:,y:b,x:r],((0,0),(PAD,PAD),(PAD,PAD),(0,0)),'edge'))
                assert all(np.any(frame) for frame in a[:,y:b,x:r,:3])
    min_z = int(maps['normal'][:,:,2].min())
    max_err = np.max(abs(np.linalg.norm(maps['normal']/127.5-1,axis=2)-1))
    assert len(det)==984 and min(det)>0 and min_z>=248 and max_err<=.007
    assert maps['height'].min()>=120 and maps['height'].max()<=136
    return dict(uv=dict(positive_determinants=len(det),min_det=min(det),overlaps=0,padded_overlaps=0,
                        texels=sum(det),faces_by_texture=counts,pad=PAD,atlas=SIZE,pixels_per_bb=DENSITY),
                normal_min_blue=min_z,normal_max_length_error=round(float(max_err),7),
                pbr_channels=BINDINGS,mer='R metallic, G emission mask, B roughness',strips=meta)


def audit(old,m,files):
    before = decode_maps(old)
    after = decode_maps(m,files)
    # Replay V1's own UV and flipbook tests on its original embedded bytes.
    v1_uv = v1.inspect_maps(old,{Path(t['name']).stem:base64.b64decode(t['source'].split(',')[1])
                               for t in old['textures']})
    orig = dict(**material_stats(old,before,False),defects=defects(old,before),normal_min_blue=None,
                uv=v1_uv,pbr_channels={Path(t['name']).stem:t['pbr_channel'] for t in old['textures']
                                      if 'pbr_channel' in t})
    result = dict(**atlas_proof(m,after),**material_stats(m,after,True),defects=defects(m,after))
    bad = result['defects']['face_totals']
    assert not any(bad.values()) and all(not any(d.values()) for d in result['defects']['atlas'].values())
    return dict(checkerboards=bad['component_checkers'],unpadded_face_interior_orphans=bad['exact_orphans'],
                normal_min_blue=result['normal_min_blue'],height_range=result['height_range'],
                matte_white_rims=result['matte_white_rims'],black_four_sided_borders=result['black_four_sided_borders'],
                method=dict(orphans='Exact four-neighbor match in the unextruded rectangle including its edges. Also counted at >12 per component. A 1x1 V1 island has no neighbors.',
                    channels='All static atlas faces including strip proxies, plus the bound faces in all eight frames per strip. Whole PNG checks are separate.',
                    checkers='Any component with AB/BA at any contrast in a 2x2 square.',
                    quiet='Per-face modal pigment step +/-1. Area weighted. Violet bounce and reflected sky use equivalent value steps. V1 uses original ramp indices.',
                    lightness='Range of sRGB Rec.709 luma / 2.55. V1 and V2 grouped by V2 face role.',
                    matte='Carapace, leather, obsidian. Dark max RGB <=36 on all four edges, rim min RGB >=220 on any edge.'),
                v1=orig,v2=result,parity=motion_proof(old,m))


# ---- Orthographic studio. All views are reconstructed from saved BB geometry. ----
PAPER = (17,17,27)
CREAM = (246,230,203)
BRASS = (237,168,99)
DUST = (174,169,188)


def label(im,xy,txt,size,color=CREAM,font='label',anchor='la',spacing=0):
    fonts = {'label':'Supplemental/DIN Alternate Bold.ttf','roman':'Supplemental/Georgia.ttf',
             'bold':'Supplemental/Georgia Bold.ttf','cn':'Hiragino Sans GB.ttc',
             'mono':'Supplemental/Andale Mono.ttf'}
    path = Path('/System/Library/Fonts')/fonts[font]
    typeface = ImageFont.truetype(str(path),size) if path.is_file() else ImageFont.load_default(size)
    draw = ImageDraw.Draw(im)
    if not spacing:
        draw.text(xy,txt,fill=color,anchor=anchor,font=typeface)
        return
    x,y = xy
    for ch in txt:
        draw.text((round(x),y),ch,fill=color,anchor=anchor,font=typeface)
        x += typeface.getlength(ch)+spacing


def project(scene,clip,direction,W,H,roll=0,margin=1.1,crop=None):
    quads,pts = scene.collect_quads(clip,0.)
    r,up,z = fast.build_camera_basis(np.array(direction,float))
    a = math.radians(roll)
    right = math.cos(a)*r+math.sin(a)*up
    basis = np.column_stack((right,np.cross(right,z),z))
    if crop:
        target,span = crop
        mid = np.array(target)@basis
        scale = H/span
    else:
        p = pts@basis
        mid = .5*(p.max(0)+p.min(0))
        scale = min(np.array([W,H])/np.ptp(p[:,:2],axis=0))/margin
    mat = basis*[scale,scale,1]
    off = [W/2,H/2,0]-mid*[scale,scale,1]
    def visible(q):
        p = (q[0]@mat+off)[:,:2]
        return (p.max(0)>0).all() and (p.min(0)<[W,H]).all()
    region = [q for q in quads if visible(q)] if crop else quads
    mask,hits = ggx.raster(region,(mat,off),W,H)
    return quads,mask,hits,z,scale


def flat(scene,clip,direction,w,h,crop=None):
    # V1 and V2 share global non-overlapping UV coordinates and carry a
    # frame-zero RGB proxy in albedo. This path never adds specular or bloom.
    _,mask,hits,view,_ = project(scene,clip,direction,w,h,margin=1.091,crop=crop)
    x,y = hits[:,3:5].astype(int).T
    geo = hits[:,-3:]
    col = scene.textures[0]['arr'][y,x,:3]
    emit = scene.textures[next(i for i,t in enumerate(scene.bb['textures']) if t['name']=='mer.png')]['arr'][y,x,1]
    shade = (.66+.23*ggx.dot(geo,ggx.unit(np.array([-.95,1.,-.36])))+
             .13*ggx.dot(geo,view)+.12*geo[:,1:2])
    values = np.where(emit[:,None]>0,col,col*shade)
    image = np.full((h,w,3),(35,38,51),np.uint8)
    image[mask] = values.clip(0,255).round().astype(np.uint8)
    return Image.fromarray(image)


def comparison():
    scenes = [fast.BBScene(p) for p in (V1,OUT)]
    im = Image.new('RGB',(1880,1700),PAPER)
    draw = ImageDraw.Draw(im)
    label(im,(46,31),"Safi’s Shatterblade",53,font='roman')
    label(im,(1834,62),"06    /    TEXTURE STUDY                                     MATCHED LIGHT    /    FRAME 00",22,DUST,'label','rm')
    draw.line((46,115,1834,115),fill=(85,69,76),width=2)
    def heading(x,y,width,txt):
        label(im,(x+width//2,y),txt,24,CREAM,'label','mm')
        label(im,(x,y),'V1   BEFORE',19,DUST,'label','lm',1)
        label(im,(x+width,y),'V2   AFTER',19,BRASS,'label','rm')
    for i,(title,clip,direction) in enumerate([('DORMANT',v1.IDLE,[-1,.29,-.56]),
                                             ('AWAKENED',v1.PULSE,[-1,0,0])]):
        x = 46+910*i
        heading(x,157,878,title)
        for j,scene in enumerate(scenes):
            left = x+j*442
            im.paste(flat(scene,clip,direction,436,964),(left,196))

    for i,(title,center,span,direction) in enumerate([
            ('IRIS',[-1.6,9,0],9.,[-1,.03,-.06]),('SCUTES',[-1.6,23.3,-.84],11.4,[-1,.17,-.2]),
            ('GRIP',[0,-2.86,0],14.45,[-1,.14,-.44])]):
        x = 46+606*i
        heading(x,1218,576,title)
        for j,scene in enumerate(scenes):
            im.paste(flat(scene,v1.PULSE,direction,285,360,(center,span)),(x+291*j,1256))
    label(im,(46,1657),"SOFTWARE VIEW     /     ALBEDO + EMISSIVE STRIPS     /     NO BLOOM",18,DUST,'label','lm',2)
    label(im,(1834,1657),"164 CUBES    /    32 GROUPS    /    24 FPS",18,BRASS,'label','rm')
    return im


def illuminate(quads,hits,view,maps):
    # Linear-light GGX / Schlick / Smith with two shadow maps and local spill.
    unit,dot = ggx.unit,ggx.dot
    p = hits[:,:3]
    x,y = hits[:,3:5].astype(int).T
    frame = hits[:,5:].reshape(-1,3,3)
    face = frame[:,2]
    def sample(k):
        return maps[k][y,x].astype(np.float32)/255
    def linear(a):
        return np.where(a<=.04045,a/12.92,((a+.055)/1.055)**2.4)
    base = linear(sample('albedo')[:,:3])
    mer = sample('mer')
    emission = linear(sample('emissive'))*mer[:,1:2]
    rough,metal = mer[:,2:],mer[:,:1]
    n = unit(np.einsum('ni,nij->nj',sample('normal')*2-1,frame))
    nv = dot(n,view).clip(.025)
    f0 = .04*(1-metal)+base*metal
    diffuse = base*(1-metal)
    k = (1+rough)**2/8
    alpha2 = rough**4

    def direct(l):
        half = unit(l+view)
        nl = dot(n,l)
        fresnel = f0+(1-f0)*(1-dot(half,view))**5
        dist = alpha2/(dot(n,half)**2*(alpha2-1)+1)**2
        visibility = 1/(4*(nv*(1-k)+k)*(nl*(1-k)+k))
        return nl*((1-fresnel)*diffuse+dist*visibility*fresnel)

    key = unit(np.array([-.80,1.,-.66]))
    rim = unit(np.array([.44,.61,.86]))
    lit = ggx.visibility(quads,p,face,key)
    edge = ggx.visibility(quads,p,face,rim)
    sky = .5+.5*n[:,1:2]
    light = direct(key)*lit*[1.31,1.06,.88]+direct(rim)*edge*[.89,1.02,1.62]
    light += diffuse*(.26+.26*sky)*[.89,.87,1.24]
    light += metal*base*(.51+.61*sky+.27*lit+.11*edge)*[1.05,.99,1.03]
    # Visibility of a diffuse dome, sampled from six azimuths at each
    # elevation. The edge of the guard casts a soft contact shadow on the wrap.
    occlusion = np.zeros((len(p),1))
    weight = np.zeros_like(occlusion)
    for elev in (-.48,.47):
        for j in range(6):
            angle = (j+.19+elev*.46)*math.pi/3
            l = unit(np.array([math.sin(angle),elev,math.cos(angle)]))
            projected = dot(face,l)
            occlusion += projected*ggx.visibility(quads,p,face,l)
            weight += projected
    light *= .56+.44*occlusion/weight.clip(.01)
    # Broad softbox visible on the ground metal and velvet glancing angles.
    light += (.0025+.051*(1-nv)**3)*(.15+.85*edge)*[.62,.67,1.32]
    for center,color,power in [([-2.1,9,0],[1.,.25,.035],6.1),
                               ([-1.76,16.2,-2.37],[.55,.055,1.0],2.9),
                               ([-1.76,21.1,-2.85],[.55,.055,1.0],3.1),
                               ([-1.76,26.2,-3.7],[.55,.055,1.0],3.5)]:
        v = center-p
        light += np.array(color)*power*(.11*base+np.minimum(.48,direct(unit(v))))/((v*v).sum(1,keepdims=True)+1.4)
    return light*(1-.66*mer[:,1:2])+emission*1.46,emission


def hero(maps,w=1440,h=1920):
    scene = fast.BBScene(OUT)
    quads,mask,hits,z,scale = project(scene,v1.PULSE,[-1,.27,-.46],w,h,roll=24,margin=1.142)
    color,emission = illuminate(quads,hits,z,maps)
    yy,xx = np.ogrid[:h,:w]
    u,v = xx.astype('f')/w,yy.astype('f')/h
    # Elliptical pools of reflected plum and blue light behind the silhouette.
    def haze(cx,cy,rx,ry):
        return np.exp(-((u-cx)/rx)**2-((v-cy)/ry)**2)[...,None]
    backing = np.full((h,w,3),[12,10,20],np.float32)
    backing += haze(.39,.36,.42,.41)*[57,20,32]
    backing += haze(.62,.53,.33,.42)*[25,29,49]
    backing += haze(.18,.72,.25,.22)*[18,13,20]
    rgb = (backing/255)**2.2
    rgb[mask] = color
    glow = np.zeros_like(backing,dtype=np.uint8)
    glow[mask] = np.rint(emission*255).astype(np.uint8)
    src = Image.fromarray(glow)
    for bb,gain in ((.19,.14),(.61,.19),(2.1,.275)):
        blur = np.asarray(src.filter(ImageFilter.GaussianBlur(float(bb*scale))))
        rgb += blur*(gain/255)
    over = np.maximum(rgb-.64,0)
    mapped = np.minimum(rgb,.64)+.36*over/(over+.36)
    encoded = np.where(mapped<=.0031308,12.92*mapped,1.055*mapped**(1/2.4)-.055)
    im = Image.fromarray(np.rint(encoded*255).astype(np.uint8))
    if w==1440:
        label(im,(79,88),"06     /     AWAKENED GREAT SWORD",23,BRASS,'label','la',3)
        label(im,(74,139),"Safi’s",71,font='roman')
        label(im,(74,218),"Shatterblade",71,font='roman')
        label(im,(79,329),"赤龙觉醒大剑",26,DUST,'cn','la',9)
        draw = ImageDraw.Draw(im)
        draw.line((1148,h-136,1355,h-136),fill=(152,97,78),width=2)
        label(im,(1356,h-89),"ASTRA    /    V2",23,BRASS,'mono','rm')
    return im


def sheet(maps):
    scene = fast.BBScene(OUT)
    w,h = 302,793
    _,mask,hits,_,_ = project(scene,v1.PULSE,[-1,.145,-.29],w,h,margin=1.095)
    x,y = hits[:,3:5].astype(int).T
    im = Image.new('RGB',(1960,1500),PAPER)
    rule = ImageDraw.Draw(im)
    label(im,(44,28),"Shatterblade   /   Material channels",49,font='roman')
    label(im,(1915,62),"06     /     FREE MODEL     /     512 PX ATLAS",21,BRASS,'label','rm')
    rule.line((44,109,1916,109),fill=(85,69,76),width=2)
    legends = [
        ('albedo','Albedo','sRGB    /    FRAME 00'),
        ('normal','Normal','TANGENT   +Y    /    RGB'),
        ('height','Height','CONTRAST   x12    /    MID 128'),
        ('roughness','Roughness','MER   B    /    LINEAR'),
        ('metallic','Metallic','MER   R    /    LINEAR'),
        ('emissive','Emissive','sRGB    /    MER   G   MASK')]
    for j,(name,title,subtitle) in enumerate(legends):
        data = maps[name][y,x]
        if name=='height':
            data = 128+12*(data.astype(int)-128)
        display = np.full((h,w,3),(36,38,51),np.uint8)
        display[mask] = data[:,None] if data.ndim==1 else data[:,:3]
        left = 44+314*j
        label(im,(left+1,153),title,30,CREAM,'roman','lm')
        label(im,(left+1,193),subtitle,17,DUST,'label','lm',1)
        im.paste(Image.fromarray(display),(left,222))
    label(im,(44,1075),"Emission cycle",34,CREAM,'roman','lm')
    label(im,(1915,1075),"AMBER IRIS    /    VIOLET VEIN                                  8 FRAMES    /    10 FPS",21,BRASS,'label','rm')
    # Sample the real flipbooks, with visibility and occlusion from the model.
    for row,(center,span) in enumerate([([-1.5,9,0],4.80),([-1.4,21.15,-2.84],5.15)]):
        _,selected,p,_,_ = project(scene,v1.PULSE,[-1,0,0],226,144,crop=(center,span))
        xx,yy = p[:,3:5].astype(int).T
        # The two animated pages share the global UV plane with the static
        # albedo. Restrict reads to the bound faces even if another page fits.
        ids = np.zeros((SIZE,SIZE),np.uint8)
        for e in scene.bb['elements']:
            for f in e['faces'].values():
                a,b,c,d = f['uv']
                ids[b:d,a:c] = f['texture']
        for j in range(8):
            arr = np.zeros((144,226,3),np.uint8)
            colors = maps['albedo'][yy,xx,:3].copy()
            for tid,key in enumerate(STRIPS,1):
                use = ids[yy,xx]==tid
                n = SIZES[tid]
                colors[use] = maps[key][n*j+yy[use],xx[use],:3]
            arr[selected] = colors
            left = 44+j*235
            im.paste(Image.fromarray(arr),(left,1123+row*152))
            if row==0:
                label(im,(left+113,1453),f'{j*100:03d} ms',18,DUST,'mono','mm')
    return im


def main():
    if not __debug__:
        raise RuntimeError('Assertions are required. Run without -O.')
    for d in (TX,PRE,OUT.parent):
        d.mkdir(exist_ok=True)
    old = json.loads(V1.read_bytes())
    v1.sculpture()  # Populate the original reference material and joint tables.
    raw,files = build(old)
    assert (raw,files)==build(json.loads(V1.read_bytes())), 'Non-deterministic paint or packing'
    OUT.write_bytes(raw)
    for k,data in files.items():
        (TX/(k+'.png')).write_bytes(data)
    assert OUT.read_bytes()==raw
    model = json.loads(OUT.read_bytes())
    report = audit(old,model,files)
    maps = decode_maps(model,files)
    print('Checked 984 UV islands, 628 poses and 16 strip frames. Rendering...',flush=True)
    for path,render in [('before_vs_after.png',comparison),('pbr_hero.png',lambda:hero(maps)),
                        ('pbr_channels_sheet.png',lambda:sheet(maps))]:
        pic = render()
        pic.save(PRE/path)
        with Image.open(PRE/path) as reloaded:
            assert reloaded.mode=='RGB' and np.array_equal(np.array(pic),np.array(reloaded))
    report.update(rebuild=dict(model_and_textures_byte_identical=True,source_v1_sha256=digest(V1.read_bytes()),
                  sha256={str(p.relative_to(ROOT)):digest(p.read_bytes()) for p in
                          [OUT,*[TX/(k+'.png') for k in files],PRE/'before_vs_after.png',PRE/'pbr_hero.png',
                           PRE/'pbr_channels_sheet.png']}))
    (PRE/'deai_metrics.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print('OK',OUT.name,digest(raw))
    print('Minimum blue',report['normal_min_blue'],'height',report['height_range'],
          'checkerboards',report['checkerboards'],'exact orphans',report['unpadded_face_interior_orphans'])
    for k in ('v1','v2'):
        print(k,report[k]['defects']['face_totals'],report[k]['materials']['carapace'],
              report[k]['materials']['steel'])


if __name__ == '__main__':
    main()
