#!/usr/bin/env python3
"""Zinogre CB V2.1 · folding rear harness, native materials, tests and proofs.

Run from the weapon folder with Python, NumPy and Pillow. The staged reference
code provides the original rig, separation tests, pixel tests and rasterizer.
"""
import base64
from collections import Counter, defaultdict
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import sys
from uuid import uuid5, NAMESPACE_URL

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
IN = ROOT / '_inputs'
MODEL = ROOT / 'Model/Zinogre_CB_V2.bbmodel'
BEFORE = IN / 'v1_Zinogre_CB.bbmodel'
TEX, PRE = ROOT / 'Textures', ROOT / 'Preview'
if not __debug__:
    raise RuntimeError('Run without -O so that all checks are active')
try:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
except ImportError:
    runtime = Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3'
    if runtime.is_file() and not runtime.samefile(sys.executable):
        os.execv(str(runtime), [str(runtime), '-B', *sys.argv])
    raise

sys.path.insert(0, str(IN))
import deai_mc_tex as art
import preview_bbmodel_fast as bb
import preview_pbr as studio
import v1_build_zinogre_cb as rig

BODY, SPARK, PAD = 512, 192, 2
MAPS = (*art.CHANNELS, 'mer')
BOUND = ('albedo', 'normal', 'height', 'mer')
ORIGINAL = json.loads(BEFORE.read_text())
LUMA = np.array([.2126, .7152, .0722])
# The primary ramps are in value order. The last gold swatch is reflected
# skylight at the inside of the bevel, between the two middle gold values.
PIGMENTS = {
    'teal':    '172D58 193F69 195977 187384 218D92 3BA198 6AB8A1',
    'gold':    '512938 804029 B36028 D98A2C F2B540 FFDA70 FFF1AD 71ABAD',
    'fur':     '747FA4 8C9BB8 A6B8CD C1D1DB DADFDB E9E6D7 F9F1D9',
    'leather': '371D28 4A2630 623032 774033 895037 9F6444 B17B52',
    'burgundy':'301528 49192C 672035 872C40 A03A48 BE5653 D17B60',
    'steel':   '171F39 202F4A 314966 486586 7397AB A2BACC C5DFE2',
    'well':    '101932 162443 203759 255071 336988 4D8497 6BA7AD',
    'thunder': '102545 095698 058BCE 06CAE8 50F4FD A4FDFF EFFFFF'
}
# Each tuple gives the physical response at the foot and crown of the relief.
FINISH = {
    'teal':    ((157,127), (24,48)),
    'gold':    ((94,65), (213,238)),
    'fur':     ((227,212), (0,0)),
    'leather': ((226,209), (0,0)),
    'burgundy':((226,209), (0,0)),
    'steel':   ((96,68), (210,233)),
    'well':    ((169,132), (54,89)),
    'thunder': ((108,69), (0,0))
}
PAL = {k: np.array([tuple(bytes.fromhex(c)) for c in row.split()],np.uint8)
       for k,row in PIGMENTS.items()}
# These are relief values, not luma. In particular, the reflected slash
# and the cyan bounce do not cut bright lines into the gold.
DEPTH = dict(teal=[124,125,127,128,129,131,132],
             gold=[123,125,127,128,129,129,129,127],
             fur=[126,127,127,128,129,129,130],
             leather=[122,124,126,128,130,131,131],
             burgundy=[122,124,126,128,130,131,131],
             steel=[123,125,127,128,130,130,130],
             well=[121,123,125,127,128,128,129],
             thunder=[124,127,130,130,130,130,130])
MATTE = ('teal','fur','leather','burgundy','well')
FLAT = ('south','north')

REPLACED = {'rear_channel_'+n for n in ('saddle0','saddle1','grip','wrist_cuff',
                                        'cuff_inner','cuff_outer','buckle')}
HAND_X = -4.40
# Pin Y, pin Z, deployed X angle, close interval, return interval (24 fps).
HINGES = {'grip': (13.25, -.48, -90, (1,10), (21,28)),
          'cuff': (19.59, -.69,  90, (3,12), (19,26))}


def family(name):
    if name.startswith('harness_'):
        if name.endswith(('_wrap','_strap','_arch','_turn')):
            return 'burgundy'
        if name.endswith(('_buckle','_stud','_rivet','_keeper')):
            return 'gold'
        return 'steel'
    if name == 'lower_grip_ring':
        return 'steel'
    if name == 'lower_grip_leather':
        return 'leather'
    if ('_seam' in name or name.endswith(('_bed','_rack','_lip','_floor','_backbone',
                                          '_heel1','_toe1','_heel3','_toe3'))):
        return 'well'
    if name.startswith(('rear_channel_rib','rear_channel_rim','rear_channel_bracer')):
        return 'steel'
    return ['gold','teal','steel','fur','leather','thunder'][rig.swatches[name]]


def faces(model):
    for e in model['elements']:
        for side,f in e['faces'].items():
            yield e['name'], side, f


def layout(model):
    """Retain the six face bases. Reserve an exclusive corner for the flipbook.
    A whole material can also be sampled with one set of raw pixel coordinates.
    """
    for animated, size in enumerate((BODY, SPARK)):
        queue = []
        for name, side, face in faces(model):
            if bool(face['texture']) != animated:
                continue
            x,y,X,Y = face['uv']
            minimum = 4 if animated else 2
            queue.append((max(minimum, 2*(X-x)), max(minimum, 2*(Y-y)), face))
        shelves, bottom = [], 2
        for w,h,face in sorted(queue, key=lambda entry: (-entry[1],-entry[0])):
            for shelf in shelves:
                if shelf[0]+w+2*PAD <= size-2:
                    break
            else:
                shelf = [SPARK+2 if not animated and bottom < SPARK else 2, bottom]
                shelves.append(shelf)
                bottom += h+2*PAD+2
            x,y = shelf[0]+PAD,shelf[1]+PAD
            assert y+h+PAD <= size-2
            face.update(texture=animated, uv=[x,y,x+w,y+h])
            shelf[0] += w+2*PAD+2
    model['resolution'] = dict(width=BODY, height=BODY)


def node_for(nodes, group_id):
    for node in nodes:
        if isinstance(node,dict):
            if node['uuid']==group_id:
                return node
            found = node_for(node['children'],group_id)
            if found:
                return found


def split_fin_axes(model):
    """Factor the three inherited Rz(10) Rx(-24) fins at their own pivots."""
    core = node_for(model['outliner'],rig.uid('shield_core'))['children']
    for e in model['elements']:
        if e['name'].startswith('shield_core_fin'):
            assert e['rotation']==[-24,0,10]
            name = e['name']+'_seat'
            model['groups'].append(dict(name=name,uuid=uid(name),origin=e['origin'],
                                        rotation=[0,0,10],isOpen=False))
            core[core.index(e['uuid'])] = dict(uuid=uid(name),children=[e['uuid']])
            e['rotation'][2] = 0


def fit_harness(model):
    """Modify a laid-out V2 copy. Leave the original UV islands in place."""
    channel = node_for(model['outliner'],rig.uid('rear_channel'))['children']
    for name in sorted(REPLACED):
        channel.remove(rig.uid(name))
    kept = [e for e in model['elements'] if e['name'] not in REPLACED]
    new, islands = [], []

    def block(parent, label, x,y,z, w,h,d, diamond=False):
        center = np.round([HAND_X+x,y,z],7)
        half = np.array([w,h,d])/2
        name = 'harness_'+label
        cube = dict(type='cube',name=name,uuid=uid(name),origin=center.tolist(),
                    rotation=[0,45 if diamond else 0,0],faces={},autouv=0,box_uv=False)
        cube['from'],cube['to'] = [(center+s*half).round(7).tolist() for s in (-1,1)]
        new.append(cube)
        parent.append(cube['uuid'])
        for side in bb.FACES:
            u,v = (w,h) if side in FLAT else (d,h) if side in ('east','west') else (w,d)
            face = cube['faces'][side] = dict(texture=0)
            islands.append((max(2,round(4*u)),max(2,round(4*v)),face))

    # The backing seats on the original bracer and cuff mount, level with
    # the existing gold latch. Each rotating arm bears on a stationary X face.
    block(channel,'backplate',.005,16.72,.49, 2.85,8.28,1.04)
    for kind,(y,z,angle,close,reopen) in HINGES.items():
        group = 'shield_'+kind+'_hinge'
        model['groups'].append(dict(name=group,uuid=uid(group),origin=[HAND_X,y,z],
                                    rotation=[0,0,0],isOpen=False))
        moving = []
        channel.append(dict(uuid=uid(group),children=moving))
        for s,side in rig.sides:
            part = kind+'_'+side
            block(channel,part+'_lug',s*1.44,y,-.51, .24,1.04,.96)
            block(channel,part+'_rivet',s*1.44,y,-1.05, .24,.44,.12)
            if kind=='grip':
                block(moving,part+'_stanchion',s*1.69,y+.625,z, .26,1.85,.66)
                block(moving,part+'_ferrule',s*1.62,y+2,z, .40,.90,.90)
                block(moving,part+'_stud',s*1.62,y+2.51,z, .32,.12,.46)
            else:
                block(moving,part+'_stanchion',s*1.69,y-.47,z, .26,1.56,.94)
                block(moving,part+'_keeper',s*1.60,y-1.38,z, .44,.26,1.16)
                block(moving,part+'_strap',s*1.62,y-2.02,z, .40,1.02,1.14)
                block(moving,part+'_turn',s*1.58,y-2.715,z, .48,.37,1.28)
        if kind=='grip':
            block(moving,'grip_wrap',0,y+2,z, 2.84,.90,.90)
        else:
            block(moving,'cuff_arch',0,y-3.12,z, 3.12,.44,1.32)
            # The diamond lies in XZ at rest and faces the viewer in XY at full lift.
            block(moving,'cuff_buckle',0,y-3.43,z, .92,.18,.92,True)
            block(moving,'cuff_inset',0,y-3.58,z, .60,.12,.60,True)
            block(moving,'cuff_stud',0,y-3.70,z, .31,.12,.31,True)
        for clip in model['animations']:
            name = clip['name']
            end = round(clip['length']*24)
            interval = {rig.DRAW:close,rig.RETURN:reopen}.get(name)
            frames = {0,end}
            if interval:
                frames.update(range(interval[0],interval[1]+1))
            keys = []
            for f in sorted(frames):
                lift = rig.ease(f,*interval) if interval else 0
                if name in (rig.SNS,rig.DRAW):
                    lift = 1-lift
                point = dict(x=str(round(angle*lift,7) or 0),y='0',z='0')
                keys.append(dict(uuid=uid(f'{name}/{group}/{f}'),time=f/24,channel='rotation',
                                 interpolation='linear',data_points=[point]))
            clip['animators'][uid(group)] = dict(name=group,type='bone',keyframes=keys)

    # Pack the new material below V2's last row. Two texels of edge bleed
    # plus a neutral gutter keep adjacent islands independent.
    bottom = max(face['uv'][3] for _,_,face in faces(model))+2*PAD+2
    skyline = np.full(BODY-4,bottom)
    for w,h,face in sorted(islands,key=lambda a:(-a[1],-a[0])):
        span = w+2*PAD+1
        levels = np.lib.stride_tricks.sliding_window_view(skyline,span).max(1)
        i = int(levels.argmin())
        x,y = i+2+PAD,int(levels[i])
        assert y+h+PAD<=BODY-2,(x,y,w,h)
        face['uv'] = [x,y,x+w,y+h]
        skyline[i:i+span] = y+h+2*PAD+1
    split = rig.N_STRUCTURE-len(REPLACED)
    model['elements'] = kept[:split]+new+kept[split:]


def stamp(rows, w, h):
    """Sample a hand-drawn local brush in the actual island's aspect ratio."""
    lines = rows.split()
    assert len(set(map(len, lines))) == 1, lines
    return rig.motif(lines, w, h).astype(int)


def sweep(name, side, w, h):
    """The long plates feed into the three 45° diamonds along the shield spine."""
    y,x = np.indices((h,w))
    u,v = (x+.5)/w,(y+.5)/h
    lit = side == 'south'
    if side in FLAT and 'chevron' in name:
        # Left and lower edges of the local square meet at the tip when docked.
        # Reserve a dusky break directly beneath each quill.
        a = stamp((
            '4333332211 4433332221 4443333222 3443223322 3342211332 '
            '3333211233 4433322233 5443333344 5544433444 6554433344',
            '4433332221 4433332222 4333333322 3333222333 4332212333 '
            '4433212333 4443323333 4544333444 5554434444 6654444444',
            '43333322 44333222 44333332 33322333 33212343 43323444 54434444 55444433'
        )[int(name[-1])],w,h)
    elif side in FLAT and name.startswith('shield_core_'):
        if '_scale' in name or '_fang' in name or '_ear' in name:
            a = stamp((
                '111222 112222 122233 222333 223333 233334 333344 333444 '
                '334443 344333 333332 233322 233333 333344 334444 444455 444555 344444 233344 222333',
                '122233 222333 233333 333344 333444 334444 344433 344332 '
                '333322 233323 233333 333344 334444 334455 344455 344554 444444 344433 333332 233322',
                '1122 1223 2233 2334 3334 3344 3343 3433 3322 3222 2233 2334 3344 3345 3445 3444 2333'
            )[int(name[-1]) if name[-1].isdigit() else 1],w,h)
        elif name.endswith(('snout','prow')):
            a = stamp('22223344 22233344 22333444 23334445 33344455 34444444 34443333 44333333',w,h)
        else:
            a = stamp('12223332 22223332 22333322 23333222 23332222 23333322 33333322 33332222',w,h)
    elif side in FLAT and name.startswith('crossguard'):
        a = stamp('3344455666 3334444555 2233334444 1222223333 1122222233',w,h)
        if not name.endswith(('_horn','gorget')):
            a = np.minimum(a,4)
    else:
        # A subdued shoulder of light on the back with a pair of open, swept lips.
        band = (.6-.74*u-.48*v+.23*np.sin(7*v+2*u))
        a = np.rint((2.7 if side in ('south','up','west') else 2.12)+1.45*band)
        if min(w,h) >= 5 and h>w:
            for ox,oy in [(w//5,h//5), (w//2,3*h//5)]:
                for j,row in enumerate(('...++','..+++','++...','....-','..---')):
                    for i,mark in enumerate(row):
                        if mark != '.' and ox+i<w and oy+j<h:
                            a[oy+j,ox+i] += 1 if mark=='+' else -1
        return np.clip(a,0,4).astype(int)
    return a if lit else np.maximum(a-1,0)


# First the grouped blue shadow at the roots, then long ivory shapes. Each lock
# ends at a different height. The broad forelock hides part of the undercoat.
MANE = {
    'forelock': '01111111 01111112 11112222 11122222 11222223 12223333 12233333 22333334 '
                '22334444 23334443 23344433 33444434 33454544 34454554 34455554 34555545 44555445 45554455',
    'lock': '011111 011122 111222 122222 122333 223333 223334 233344 233444 334443 334443 344454 344554 345554 445545 455445',
    'taper': '1222 1223 2233 2334 2344 3344 3445 3455 4455 4556',
    'tuft': '3344 3444 3445 4455 4556 5566',
    'ruff': '0112 1122 1223 2233 2334 2344 3344 3445 3445 4455',
    'crown': '223332 233332 233343 233443 234443 344544 344544 345545 345455 455456 455566 555466',
    'peak': '3444 4455 4556 5566',
    'chin': '111122 112222 122333 223333 233434 334444',
    'undercoat': '0000111111 0111111111 1111111222 1111222222 1122222223 1222233233 2222333333 2223333334 2333433344'
}


def locks(name, side, w, h):
    part = name.split('_')[-1]
    if side in FLAT:
        a = stamp(MANE[part],w,h)
        if side == 'north':
            a = np.maximum(a-1,0)
    elif side in ('up','down'):
        a = stamp('1112 1122' if side=='up' else '3444 4455',w,h)
    else:
        a = stamp('011 111 112 122 223 233 233 334 344 344 345',w,h)
        if side=='east':
            a = a[:,::-1].copy()
    return a


def hide(name, side, w, h):
    if name=='harness_grip_wrap':
        return stamp('223344223343 233442233442 344223344223 332233322233',w,h)
    if name=='harness_cuff_arch':
        return stamp('223333333344 333444443344 443333333333 333333333222 222233332222',w,h)
    if name.startswith('harness_cuff'):
        return stamp('2233 3334 3344 3333 2233',w,h)
    if side in ('up','down') or h<5:
        return stamp('222333 233333 233332 222222',w,h)
    if 'cuff' in name:
        return stamp('23333344 33333444 43333333 43333222 22221111 11112222',w,h)
    # Off-center folds. At the joint the dark line dives under the next wrap.
    a = stamp('122222 222233 333344 334442 334211 322133 211334 133344 '
              '333443 344422 342211 221133 113334 333344 333333 222333',w,h)
    if 'lower_grip' in name:
        a = stamp('122223 222333 233443 334443 344332 332211 211133 133334 '
                  '333444 334443 344332 332211 211133 233334 333333 222233',w,h)
    if side in ('west','east'):
        a = a[:,::-1].copy()
    return (a + (side=='west') - (side in ('north','east'))).clip(0,5)


# Right wing in local space, inner heel on the left. The wide reflection
# changes direction and breaks between plates. Only 1 and 3 catch a full flash.
WINGS = (
    '001122233334 011122233334 011222333444 112223334444 112233344445 122333444455 '
    '122334444555 122334445554 123344455444 223344554444 233344444555 333444445566',
    '001112222333333344 011122223333333344 011222233333333444 112222333333334444 '
    '112223333333344445 122233333333444455 122233333344444555 122233333444455665 '
    '122333334445566654 122333344556665544 223333445666554444 223334556655444444 '
    '233445565544443344 233445554433333445 233444433333334455 334443333334444455',
    '000112222333333444 011122233333334444 011222333333344444 112222333334444445 '
    '112223333344444455 122233334444445555 122333344444455554 223333444445555444 '
    '223334444455544433 233334444544443333 233344444444333344 233344444433334444 '
    '333444444333344445 334444433334444455 334444333334444555 334443333344445566',
    '001112222233333344 011122222333333444 011122233333334445 011222333333344455 '
    '112223333333445555 112233333334455564 122233333344556644 122233334445665444 '
    '122333344556654444 123333445565544334 223334455544433334 233344554443333445 '
    '233444444333344455 334444443333344455 334444333334444556',
    '001122233344 011222333344 112223333444 122233344445 122333444455 223334444555 '
    '223344445554 233444455544 334444555444 334445554433 344455444334 344444433344',
    '00122334 01123334 11223344 12233445 12234445 12334455 22344555 23345564 33445664 34456655'
)


def gild(name, side, w, h):
    """Return pigment indices, with 16..22 reserved for blue scale inlay."""
    if name.startswith('harness_'):
        return stamp('334455 344455 344444 223344' if side!='down' else
                     '445566 444555 333444 223344',w,h)
    y,x = np.indices((h,w))
    u,v = (x+.5)/w,(y+.5)/h
    wing = name.startswith('wing_')
    if side in ('up','down'):
        if (side=='down') == wing:
            return stamp('333444444555 344445555555 444555555666',w,h)
        return stamp('111222222333 112222233333 222233333444',w,h)
    if side not in FLAT:
        outside = ('_left' in name) == (side=='west')
        if outside:
            a = stamp('3444 3444 3445 3445 4455 4455 4556 4556 4455 3444 3344 3345',w,h)
        else:
            a = stamp('0011 1111 1122 1122 1222 1223 2223 2233 2233 2333',w,h)
        a = a if wing else a[::-1]
        return a[:,::-1] if side=='east' else a
    if wing and '_blade' in name:
        i = int(name[-1])
        a = stamp(WINGS[i], w,h)
        # Off-center light: the upper left and lower right catch different
        # facets. Leave the plate between the two flashes mostly unbroken.
        left = '_left' in name
        if (left and i==1) or (not left and i==3):
            a[a==6] = 5
            a[(a==5)&(u<.73)] = 4
            a[(x==w-1)&(v>.14)&(v<.48)] = 6
        elif i in (1,3):
            # Keep the flash above the projecting tooth at the outer heel.
            # It tapers as it crosses the amber plane toward the inside.
            a[(a>=5)&(v>.45)] = 4
            band = u+1.18*v
            a[(band>.77)&(band<1.18)&(u>.30)] = 4
            a[(band>.87)&(band<1.13)&(u>.35)] = 5
            a[(band>.93)&(band<1.05)&(u>.44)] = 6
            a[(band>1.14)&(band<1.26)&(u>.53)] = 3
            a[(x==w-1)&(v>.49)&(v<.78)] = 5
        elif i==2:
            a[(a>=5)&(u<.84)] = 4
            a[(x==w-1)&(v>.35)&(v<.67)] = 5
        elif i==4 and left:
            a[a==5] = 4
        # A shadowed gilded step separates the scale field from the cutting face.
        if i in (1,2,3,4) and side=='south':
            cut = np.array((
                (6,6,5,5,4,4,3,3,3,4,4,3,3,2,2,2),
                (5,5,5,4,4,3,3,2,2,4,4,4,3,3,2,2),
                (7,7,6,5,5,4,4,3,3,5,5,4,4,3,3,2),
                (3,3,3,2,2,2,1,1,1,1,2,2,2,1,1,1)
            )[i-1])[(v*16).astype(int)]
            inside = x < cut
            a[x==cut] = 1
            a[(x==cut+1)&(v<.46)] = 2
            shell = stamp('112233 112333 122334 223344 233433 233332 223322 122333 '
                          '123334 233344 234444 233333 223333 123333 122233 122233',6,h)
            a[inside] = 16+shell[y[inside],np.minimum(5,x[inside])]
            if i in (1,3):
                a[(x==cut+1)&(v>.32)&(v<.55)] = 7
        if side=='north' and i in (1,3):
            a[(u<.18)&(v>.27)&(v<.58)] = 7
    elif name.endswith('_thorn'):
        a = stamp('3445 3445',w,h)
    elif name.startswith('leaf_blade') and '_scale' in name:
        i = int(name[-1])
        a = stamp(('233455 234455 234456 234566 234565 234554 233544 223444 123444 123344 122334 122334',
                   '234455 234455 234444 233445 233455 234556 234566 235654 235544 234444 123344 122334',
                   '234555 234565 234565 234554 234444 233444 233345 233345 223344 123444 123344 122333'
                   )[i%3],w,h)
        if i<=3 and side=='south':
            a[(x==0)&(v>.26)&(v<.67)] = 7
            a[(x==0)&(v>.69)] = 1
        if i>=5:
            a = np.maximum(a, np.where(v<.48,5,3))
    elif name.startswith('shield_core_'):
        a = stamp('4556 4556 3455 3444 2344 2334 1233 1223 1122',w,h)
        if 'quill' in name:
            a = stamp('2344 2344 1233 1222',w,h)
    elif 'sweep' in name or 'barb' in name or 'serration' in name or 'crown' in name:
        a = stamp('112234 122334 123344 223445 233455 234455 234556 245566 245554 344444 344455 445556',w,h)
        if not wing:
            a = a[::-1].copy()
    elif 'latch' in name:
        a = stamp('23 23 34 35 35 24 23 23 24 34 35 45 34 23 23',w,h)
    else:
        a = stamp('233445 234455 234556 234565 235544 123444 122334 112334',w,h)
    if side=='north':
        a[(a==4)&(v>.72)&(u<.74)] = 3
    return a


def metalwork(name, side, w, h, mat):
    if name=='harness_backplate' and side in FLAT:
        return stamp('22333444332 23322233332 33221112233 32211111223 22111111122 '
                     '22211221122 22222222222 32222222233 33222222333 33322223334 '
                     '23333233344 22333333443 22233334432 12223333221 12222222221 '
                     '11222222211 11221112211 12211111221 22211111222 23322222233 '
                     '23333333334 22333444333',w,h)
    if mat=='well':
        if 'backbone' in name or name.endswith('_bed') and w>5:
            a = stamp('233322 233321 122221 112211 011110 011110 011110 011110 112211 112221 122222 233322',w,h)
        elif 'seam' in name:
            a = stamp('1122 1112 1111 0011',w,h)
        elif 'lip' in name or 'phial_bed' in name:
            a = stamp('1122 1122 1123 1233 1233 1123 1122 1122 1122',w,h)
        else:
            a = stamp('1222 1122 1111 0111 0111 1122 1222',w,h)
        return a
    if name.startswith(('rear_channel_rib','rear_channel_saddle')) and h<=2:
        return stamp('2334 2334',w,h)
    if name == 'lower_grip_ring':
        return stamp('334455 344556',w,h)
    if side in ('up','down'):
        return stamp('334444 333444' if side=='up' else '122223 112222',w,h)
    a = stamp('123334 123344 123445 124554 135543 134433 133332 123332 122332 122233 '
              '122233 122334 123344 123343 122333 112233',w,h)
    if 'tube' in name:
        a = stamp('112334 122334 123344 123444 124454 134554 135543 134433 123333 123334 '
                  '123344 123344 123334 122334 122233 112233',w,h)
    if side in ('east','north'):
        a = np.maximum(0,a-1)
    return a


def lightning(name, side, w, h, frame):
    """A single packet climbing the fuller. Small components share its clock."""
    y,x = np.indices((h,w))
    if name.endswith(('_groove','_phial')) and h>6:
        # Contour is stationary. An eight-tick packet advances by 1/8 period.
        period = 40 if 'groove' in name else 32
        tick = frame*period//8
        offset = 6 if 'phial' in name else 0
        phase = np.abs(((y+tick+offset+period//2)%period)-period//2)
        level = np.select([phase<period*.10,phase<period*.18,phase<period*.27,
                           phase<period*.38],[6,5,4,3],2)
        core = (x>0)&(x<w-1)
        a = np.where(core,level,0)
        if side not in FLAT:
            a = np.where(core,np.maximum(1,level-1),0)
    else:
        if 'socket' in name:
            i = int(name[-1])-1
            level = (6,5,4,3,2,3,4,5)[(frame-i)%8]
        elif 'bolt' in name:
            i = int(name[-1])
            level = (6,6,5,4,3,4,4,5)[(frame-i)%8]
        elif name.startswith('fulgurbug'):
            i = int(name.split('_')[1])
            level = (6,6,5,5,4,4,4,5)[(frame+2*i)%8]
            if 'heart' not in name:
                level -= 1
        else:
            level = (6,5,4,3,2,3,4,5)[frame]
        border = 0 if 'socket' in name else max(1,level-3)
        a = np.where((x==0)|(x==w-1),border,level)
        if side in ('up','down'):
            a = a.T.copy() if h==w else np.where((y==0)|(y==h-1),border,level)
    return a


def connected_normals(z):
    """OpenGL Sobel normals. Snap isolated quantized vectors to their nearest
    4-neighbor as a complete vector, even for a one-byte difference."""
    n = art.normals(z)
    for _ in range(32):
        packed = art._rgb_key(n)
        single = art.singles(packed)
        # A saddle can alternate in one component even if the RGB triples
        # differ. Check the channels separately before accepting the normal.
        check = np.logical_or.reduce([art.checker(n[:,:,j]) for j in range(3)])
        if not single.any() and not check.any():
            return n
        for j,i in zip(*np.nonzero(single)):
            choices = art.neighbors(j,i,*z.shape)
            ref = n[j,i].astype(int)
            q = min(choices,key=lambda k:int(((ref-n[k])**2).sum()))
            n[j,i] = n[q]
        for j,i in zip(*np.nonzero(check)):
            patch = n[j:j+2,i:i+2]
            # Keep both sides of a continuous two-pixel stroke.
            dx,dy = [abs(patch[0,0].astype(int)-p).max() for p in [patch[0,1],patch[1,0]]]
            if dx<=dy:
                patch[0,0] = patch[0,1]
            else:
                patch[0,0] = patch[1,0]
    raise ValueError('Disconnected normal')


def paint(name, side, w, h, frame=0):
    mat = family(name)
    if mat == 'thunder':
        a = lightning(name,side,w,h,frame)
    elif mat == 'teal':
        a = sweep(name,side,w,h)
    elif mat == 'gold':
        a = gild(name,side,w,h)
    elif mat == 'fur':
        a = locks(name,side,w,h)
    elif mat in ('leather','burgundy'):
        a = hide(name,side,w,h)
    else:
        a = metalwork(name,side,w,h,mat)
    if side in FLAT and (('_left' in name) != (side=='north')):
        a = a[:,::-1]
    a = a.astype(np.uint8,copy=True)
    art.cluster(a,a)
    z = np.array(DEPTH[mat],np.uint8)[a%16]
    if mat=='gold' and side in FLAT and w>=4 and h>=6:
        # Only the physical outer grind rises. Do not emboss painted light.
        i = 0 if ('_left' in name) != (side=='north') else -1
        z[:,i] = 134
        if name.startswith('wing_') and '_blade' in name:
            z[a==1] = 120
    if mat=='steel' and w>=4 and h>=8:
        z[:,0] = 132
    inlay = a>=16
    z[inlay] = np.array(DEPTH['teal'],np.uint8)[a[inlay]-16]
    if mat=='thunder':
        z[a>0] = 130
    art.cluster(z,z)
    rgb = PAL[mat][a%16]
    rough, metal = np.zeros_like(z),np.zeros_like(z)
    for material, mask in [(mat,~inlay),('teal',inlay)]:
        if not mask.any():
            continue
        rgb[mask] = PAL[material][a[mask]%16]
        relief = np.clip((z[mask].astype(float)-121)/14,0,1)
        for dest,(lo,hi) in zip((rough,metal),FINISH[material]):
            dest[mask] = np.rint(lo+(hi-lo)*relief)
    # Preserve the material cut where relief and pigment terminate differently.
    for scalar in (metal,rough):
        art.cluster(scalar,scalar)
    emission = np.zeros_like(rgb)
    if mat=='thunder':
        emission[a!=0] = rgb[a!=0]
    mer = np.stack((metal,emission.max(2),rough),2)
    return dict(albedo=rgb, normal=connected_normals(z), height=z, mer=mer,
                roughness=rough, metallic=metal, emissive=emission)


def surface(size):
    base = dict(albedo=[19,27,43], normal=[128,128,255], roughness=222,
                metallic=0, height=128, mer=[0,0,222], emissive=[0,0,0])
    return {k:np.tile(np.array(v,np.uint8),(size,size,1) if isinstance(v,list)
                      else (size,size)) for k,v in base.items()}


def generate(model):
    main = surface(BODY)
    frames = [surface(SPARK) for _ in range(8)]
    for name,side,f in faces(model):
        x,y,X,Y = f['uv']
        for i,atlas in enumerate(frames if f['texture'] else [main]):
            maps = paint(name,side,X-x,Y-y,i)
            for k,p in maps.items():
                pad = [(PAD,PAD)]*2+[(0,0)]*(p.ndim-2)
                atlas[k][y-PAD:Y+PAD,x-PAD:X+PAD] = np.pad(p,pad,mode='edge')
    # Preserve V1's useful single-sheet fallback. The upper left contains all
    # energized islands at tick zero, reserved even for one-material consumers.
    for k in MAPS:
        main[k][:SPARK,:SPARK] = frames[0][k]
    strip = {k:np.concatenate([t[k] for t in frames]) for k in MAPS}
    strip['anim'] = np.dstack((strip['albedo'],np.full(strip['height'].shape,32,np.uint8)))
    return main,strip


def texture_path(index,key):
    return TEX/('emissive_anim.png' if key=='anim' else
                ('thunder_' if index else '')+key+'.png')


def uid(name):
    return str(uuid5(NAMESPACE_URL,'tass/zinogre/deai/thundergale/'+name))


def write_files(model, atlases):
    for i,atlas in enumerate(atlases):
        for k,pixels in atlas.items():
            art.save_channel(texture_path(i,k),'albedo' if k=='anim' else k,pixels)
    model['name'] = "02 · Despot's Thundergale | Zinogre CB V2.1"
    model['model_identifier'] = 'zinogre_cb_v2'
    model['texture_groups'] = [dict(name=name,uuid=uid(name),is_material=True,material_config={})
                               for name in ('Thunder wolf / Armour','Thunderbugs & phials / 10 fps')]
    textures = []
    for k in BOUND:
        for i,size in enumerate((BODY,SPARK)):
            path = texture_path(i,'anim' if i and k=='albedo' else k)
            tex = dict(name=path.name, id=str(len(textures)), uuid=uid(path.name),
                       group=model['texture_groups'][i]['uuid'],
                       pbr_channel='color' if k=='albedo' else k,
                       internal=True,path='',file_format='png',visible=True,
                       width=size,height=size*(8 if i else 1),uv_width=size,uv_height=size,
                       render_mode='emissive' if i and k=='albedo' else 'default',
                       source='data:image/png;base64,'+base64.b64encode(path.read_bytes()).decode())
            if i:
                tex.update(fps=10,frame_time=2,frame_order_type='loop')
            textures.append(tex)
    model['textures'] = textures
    MODEL.write_text(json.dumps(model,separators=(',',':'),ensure_ascii=False)+'\n')


def read_atlases(model, generated):
    """Read both representations back. Test the actual texture sources."""
    atlases = []
    for i,atlas in enumerate(generated):
        loaded = {}
        for k,pixels in atlas.items():
            with Image.open(texture_path(i,k)) as image:
                loaded[k] = np.array(image)
            assert np.array_equal(loaded[k],pixels)
        atlases.append(loaded)
    assert len(model['textures']) == 8 and len(model['texture_groups'])==2
    for i,size in enumerate([BODY,SPARK]):
        group = model['texture_groups'][i]
        assert group['is_material']
        for t,k in zip(model['textures'][i::2],BOUND):
            path = texture_path(i,'anim' if i and k=='albedo' else k)
            assert t['name']==path.name and t['group']==group['uuid']
            assert t['pbr_channel']==('color' if k=='albedo' else k)
            assert base64.b64decode(t['source'].split(',')[1]) == path.read_bytes()
            assert t['width']==t['uv_width']==t['uv_height']==size
            assert t['height']==size*(8 if i else 1)
            if i:
                assert t['fps']==10 and t['frame_time']==2 and t['frame_order_type']=='loop'
    assert model['textures'][1]['render_mode']=='emissive'
    for k in MAPS:
        assert np.array_equal(atlases[0][k][:SPARK,:SPARK],atlases[1][k][:SPARK])
    s = atlases[1]
    assert np.all(s['anim'][:,:,3]==32) and np.array_equal(s['albedo'],s['anim'][:,:,:3])
    assert len(set(a.tobytes() for a in np.split(s['emissive'],8)))==8
    return atlases


def uv_check(model, upgraded):
    width = model['resolution']['width']
    pad = PAD if upgraded else 1
    owners = np.zeros((width,width),np.uint16)
    padded = owners.copy()
    det, counts = [],Counter()
    for name,side,f in faces(model):
        x,y,X,Y = f['uv']
        t = model['textures'][f['texture']]
        assert t.get('pbr_channel')=='color' or t['render_mode']=='emissive'
        assert pad<=x<X<=t['uv_width']-pad and pad<=y<Y<=t['uv_height']-pad
        assert not f.get('rotation')
        det.append((X-x)*(Y-y))
        counts['animated' if f['texture'] else 'static'] += 1
        owners[y:Y,x:X]+=1
        padded[y-pad:Y+pad,x-pad:X+pad]+=1
        if upgraded:
            assert f['texture']==int(family(name)=='thunder')
            if not f['texture']:
                assert x>=SPARK+pad or y>=SPARK+pad
    assert max(padded.flat)==1 and min(det)>0 and len(det)==6*len(model['elements'])
    return dict(**counts,faces=len(det),texels=int(owners.sum()),min_det=min(det),
                positive=sum(d>0 for d in det),positive_pct=100*sum(d>0 for d in det)/len(det),
                one_texel_faces=det.count(1),
                overlaps=int((owners>1).sum()),padded_overlaps=int((padded>1).sum()),
                padding_px=pad,bounds_errors=0)


def defect(p):
    # Same treatment of single-texel V1 faces as the supplied audit. Require
    # exact 4-connectivity for every map, even normals and scalar maps.
    key = art._rgb_key(p) if p.ndim==3 else p
    return int(art.checker(key).sum()),int(art.singles(key).sum())


def count(proof, channel, p):
    checks,lone = defect(p)
    row = proof.setdefault(channel,dict(checkerboards=0,orphans=0,samples=0,texels=0))
    row['checkerboards'] += checks
    row['orphans'] += lone
    row['samples'] += 1
    row['texels'] += p.shape[0]*p.shape[1]
    return checks,lone


def verify_components(counts,k,pixels):
    if pixels.ndim==3:
        for i,channel in enumerate('RGBA'[:pixels.shape[2]]):
            key = k+'.'+channel
            assert count(counts,key,pixels[:,:,i])==(0,0),key


def materials_init():
    return defaultdict(lambda:dict(faces=0,texels=0,quiet=0,min_quiet=1.,luma=[255.,0.],
                                   metallic=[255,0],roughness=[255,0],height=[255,0],
                                   sum_rough=0,sum_metal=0))


def measure(results,mat,maps,mask,steps=None):
    if not mask.any():
        return
    row = results[mat]
    row['faces'] += 1
    row['texels'] += int(mask.sum())
    values = {k:maps[k][mask] for k in ('metallic','roughness','height')}
    values['luma'] = maps['albedo'][mask]@LUMA
    for k,z in values.items():
        row[k] = [min(row[k][0],z.min().item()),max(row[k][1],z.max().item())]
    row['sum_rough'] += int(values['roughness'].sum())
    row['sum_metal'] += int(values['metallic'].sum())
    if steps is not None:
        mode = np.bincount(steps).argmax()
        quiet = int((abs(steps.astype(int)-mode)<=1).sum())
        row['quiet'] += quiet
        row['min_quiet'] = min(row['min_quiet'],quiet/len(steps))


def summary(results):
    for mat,row in results.items():
        row['delta_L_pct'] = round((row['luma'][1]-row['luma'][0])/2.55,3)
        row['luma'] = [round(x,3) for x in row['luma']]
        row['roughness_mean'] = round(row.pop('sum_rough')/row['texels']/255,5)
        row['metallic_mean'] = round(row.pop('sum_metal')/row['texels']/255,5)
        quiet,low = row.pop('quiet'),row.pop('min_quiet')
        if quiet:
            row['quiet_pct'] = round(100*quiet/row['texels'],3)
            row['min_face_quiet_pct'] = round(100*low,3)
    return dict(results)


def old_maps():
    textures = []
    for tex in ORIGINAL['textures']:
        with Image.open(BytesIO(base64.b64decode(tex['source'].split(',')[1]))) as im:
            a = np.array(im)
        assert np.array_equal(a,rig.images[tex['name'][4:-4]])
        textures.append(a)
    a,short,long,mer,z = textures
    return dict(albedo=a, metallic=mer[:,:,0], roughness=mer[:,:,2],
                height=z,mer=mer),[None,short[:,:,:3],long[:,:,:3]]


def before_audit():
    base,seq = old_maps()
    fixed,moving,materials = {},{},materials_init()
    frames = rims = 0
    for name,side,f in faces(ORIGINAL):
        x,y,X,Y = f['uv']
        if f['texture']:
            strip = seq[f['texture']]
            for a in np.split(strip,8):
                count(moving,'emissive_rgb',a[y:Y,x:X])
        else:
            m = {k:a[y:Y,x:X] for k,a in base.items()}
            for k,p in m.items():
                count(fixed,k,p)
            mat = family(name)
            if mat in MATTE:
                fr,ri = art._edge_test(m['albedo'])
                frames += fr
                rims += ri
            mask = np.ones((Y-y,X-x),bool)
            material, _ = rig.paint(name,side,X-x,Y-y)
            match = (m['albedo'][mask,None,:]==rig.ramps[material]).all(-1)
            assert match.any(1).all()
            measure(materials,mat,m,mask,match.argmax(1))
    return dict(uv=uv_check(ORIGINAL,False),static=fixed,animated=moving,
                matte_black_frames=frames,matte_white_rims=rims,materials=summary(materials),
                height=[int(base['height'].min()),int(base['height'].max())],
                native_groups=1,normal_min_blue=None)


def after_audit(model,atlases):
    audit = dict(uv=uv_check(model,True),native_groups=2,static={},animated={},
                 whole_png={},individual_components=dict(static={},animated={},whole_png={}),
                 matte_black_frames=0,matte_white_rims=0,
                 normal_min_blue=255,normal_max_length_error=0.,height=[255,0])
    materials = materials_init()
    for i,atlas in enumerate(atlases):
        for k,p in atlas.items():
            checks,lone = count(audit['whole_png'],texture_path(i,k).name,p)
            assert not (checks or lone), (i,k,checks,lone)
            verify_components(audit['individual_components']['whole_png'],texture_path(i,k).name,p)
        mer = atlas['mer']
        assert np.array_equal(mer[:,:,0],atlas['metallic'])
        assert np.array_equal(mer[:,:,1],atlas['emissive'].max(2))
        assert np.array_equal(mer[:,:,2],atlas['roughness'])
        z = atlas['height']
        audit['height'] = [min(audit['height'][0],int(z.min())),max(audit['height'][1],int(z.max()))]
        normal = atlas['normal']
        error = abs(np.linalg.norm(normal/127.5-1,axis=2)-1)
        audit['normal_max_length_error'] = max(audit['normal_max_length_error'],round(float(error.max()),7))
        audit['normal_min_blue'] = min(audit['normal_min_blue'],int(normal[:,:,2].min()))
    assert audit['normal_min_blue']>=248 and audit['normal_max_length_error']<=.007
    assert audit['height'][0]>=120 and audit['height'][1]<=136
    for name,side,face in faces(model):
        index = face['texture']
        mat = family(name)
        x,y,X,Y = face['uv']
        bucket = audit['animated' if index else 'static']
        for j in range(8 if index else 1):
            t,b = y+j*SPARK,Y+j*SPARK
            m = {}
            for k,a in atlases[index].items():
                p = m[k] = a[t:b,x:X]
                checks,lone = count(bucket,k,p)
                assert checks==lone==0,(name,side,j,k,checks,lone)
                verify_components(audit['individual_components']['animated' if index else 'static'],k,p)
                pad = [(PAD,PAD)]*2+[(0,0)]*(p.ndim-2)
                assert np.array_equal(np.pad(p,pad,mode='edge'),a[t-PAD:b+PAD,x-PAD:X+PAD])
            assert np.array_equal(m['normal'],connected_normals(m['height']))
            rgb = m['albedo']
            if mat in MATTE:
                frames,rims = art._edge_test(rgb)
                audit['matte_black_frames'] += frames
                audit['matte_white_rims'] += rims
                assert not (frames or rims),(name,side,frames,rims)
            if index:
                assert np.array_equal(np.where((rgb==PAL[mat][0]).all(2)[:,:,None],0,rgb),m['emissive'])
            else:
                assert not m['emissive'].any()
            # The small teal fields on gilt blades have their own physical finish.
            covered = np.zeros(rgb.shape[:2],bool)
            for pigment in ([mat,'teal'] if mat=='gold' else [mat]):
                match = (rgb[:,:,None,:]==PAL[pigment]).all(3)
                mask = match.any(2)
                assert not (covered&mask).any()
                covered |= mask
                if not mask.any():
                    continue
                steps = match[mask].argmax(1)
                if pigment=='gold':
                    steps[steps==7] = 3
                if pigment=='teal' and 6 in steps:
                    assert side=='south' and ('chevron' in name or name.startswith('crossguard_'))
                for k,lim in zip(['roughness','metallic'],FINISH[pigment]):
                    a = m[k][mask]
                    assert min(lim)<=a.min()<=a.max()<=max(lim),(name,side,k,a)
                measure(materials,pigment,m,mask,steps if not index else None)
            assert covered.all()
    audit['materials'] = summary(materials)
    for mat,data in audit['materials'].items():
        if mat!='thunder':
            assert data['min_face_quiet_pct']>=50,mat
    assert 58<=audit['materials']['gold']['delta_L_pct']<=75
    assert audit['materials']['teal']['delta_L_pct']<=48
    assert audit['materials']['teal']['min_face_quiet_pct']>=60
    for mat,target in [('leather',.85),('burgundy',.85),('fur',.86)]:
        data = audit['materials'][mat]
        assert data['metallic']==[0,0] and abs(data['roughness_mean']-target)<.03
    rows = [*audit['static'].values(),*audit['animated'].values()]
    audit.update(checkerboards=sum(r['checkerboards'] for r in rows),
                 unpadded_face_interior_orphans=sum(r['orphans'] for r in rows))
    return audit


def verify_preservation(model,atlases):
    """Compare old blocks, parents and keys. The face digest was taken from
    the pre-upgrade V2 export, including UVs and every tick of every map."""
    reference = deepcopy(ORIGINAL)
    layout(reference)
    channel = node_for(reference['outliner'],rig.uid('rear_channel'))['children']
    for name in sorted(REPLACED):
        channel.remove(rig.uid(name))
    expected = [e for e in reference['elements'] if e['name'] not in REPLACED]
    retained = deepcopy([e for e in model['elements'] if not e['name'].startswith('harness_')])
    tree = deepcopy(model['outliner'])
    core = node_for(tree,rig.uid('shield_core'))['children']
    seats = {g['uuid']:g for g in model['groups'] if g['name'].endswith('_seat')}
    assert len(seats)==3
    signs = np.array([[1 if k&(1<<j) else -1 for j in range(3)] for k in range(8)])
    worst = 0.
    for old,e in zip(expected,retained):
        if not old['name'].startswith('shield_core_fin'):
            continue
        seat = seats[uid(e['name']+'_seat')]
        assert seat['origin']==old['origin']
        node = node_for(core,seat['uuid'])
        assert node['children']==[e['uuid']]
        core[core.index(node)] = e['uuid']
        offsets = signs*(np.subtract(e['to'],e['from'])/2)
        before = bb.matrix_zyx(*old['rotation'])
        after = bb.matrix_zyx(*seat['rotation'])@bb.matrix_zyx(*e['rotation'])
        worst = max(worst,float(abs(offsets@before.T-offsets@after.T).max()))
        e['rotation'] = old['rotation']
    assert worst<1e-12 and retained==expected and model['meta']==reference['meta']
    handles = {uid('shield_'+kind+'_hinge') for kind in HINGES}
    assert [g for g in model['groups'] if g['uuid'] not in handles|seats.keys()]==reference['groups']
    children = node_for(tree,rig.uid('rear_channel'))['children']
    fixed = {e['uuid'] for e in retained}
    assert {n['uuid'] for n in children if isinstance(n,dict)}==handles
    children[:] = [n for n in children if isinstance(n,str) and n in fixed]
    assert tree==reference['outliner']
    original_clips = deepcopy(model['animations'])
    for clip in original_clips:
        for gid in handles:
            track = clip['animators'].pop(gid)
            assert all(k['channel']=='rotation' and
                       all(float(k['data_points'][0][a])==0 for a in 'yz')
                       for k in track['keyframes'])
    assert original_clips==reference['animations']
    digest = sha256()
    for name,side,f in faces(dict(elements=retained)):
        x,y,X,Y = f['uv']
        i = f['texture']
        digest.update(json.dumps([name,side,f],sort_keys=True).encode())
        for tick in range(8 if i else 1):
            for k in MAPS:
                digest.update(atlases[i][k][y+tick*SPARK:Y+tick*SPARK,x:X].tobytes())
    assert digest.hexdigest()=='d947b83cc8b87b2c6bc426cc663700037a6afab7383dbe28f5a604f29877ca46'
    return dict(geometry_preserved_cubes=len(retained),unchanged_faces=6*len(retained),
                unchanged_groups=len(reference['groups']),unchanged_keys=sum(
                    len(track['keyframes']) for clip in original_clips for track in clip['animators'].values()),
                original_tracks_equal=True,original_tree_equal_after_collapsing_seats=True,
                static_fin_seats=len(seats),fin_corner_max_error_bb=worst,retained_uv_and_pixels_equal=True,
                retained_faces_sha256=digest.hexdigest(),removed=sorted(REPLACED))


class Pose:
    """Read group ownership from the saved outliner. Evaluate the local
    X pins under the rotating Z hub, including the original uniform FX scales."""
    def __init__(self,scene):
        self.scene = scene
        self.bones = []
        owners = {}
        def walk(nodes,parent):
            for node in nodes:
                if isinstance(node,str):
                    assert node not in owners
                    owners[node] = parent
                else:
                    g = scene.groups[node['uuid']]
                    assert np.count_nonzero(g['rotation'])<=1
                    index = len(self.bones)
                    self.bones.append((parent,g['name'],np.array(g['origin']),bb.matrix_zyx(*g['rotation'])))
                    walk(node['children'],index)
        walk(scene.bb['outliner'],-1)
        assert set(owners)==set(scene.elements)
        assert len(set(b[1] for b in self.bones))==len(self.bones)==len(scene.groups)
        items = scene.bb['elements']
        self.owner = np.array([owners[e['uuid']] for e in items])
        self.axes = np.array([bb.matrix_zyx(*e['rotation']).T for e in items])
        self.half = np.array([(np.array(e['to'])-e['from'])/2 for e in items])
        self.center = np.array([e['origin'] for e in items])
        assert np.allclose(self.center,[e['from'] for e in items]+self.half,atol=1e-8,rtol=0)
        assert self.half.min()>0
        self.names = [e['name'] for e in items]

    def world(self,clip=None,t=0):
        tracks = self.scene.clips.get(clip,{})
        n = len(self.bones)
        R = np.empty((n+1,3,3))
        T = np.zeros((n+1,3))
        S = np.ones(n+1)
        R[-1] = np.eye(3)
        for i,(parent,name,pivot,rest) in enumerate(self.bones):
            track = tracks.get(name,{})
            move = bb.eval_channel(track.get('position'),t,rig.ZERO)
            rot = bb.eval_channel(track.get('rotation'),t,rig.ZERO)
            scale = bb.eval_channel(track.get('scale'),t,(1,1,1))
            assert scale[0]==scale[1]==scale[2]>=0 and rot[1]==0
            local = rest@rig.rot(rot[2],rot[0])
            R[i] = R[parent]@local
            S[i] = S[parent]*scale[0]
            T[i] = T[parent]+S[parent]*(R[parent]@(pivot+move-scale[0]*(local@pivot)))
        axes = R[self.owner]
        size = S[self.owner,None]
        return (T[self.owner]+size*np.einsum('nij,nj->ni',axes,self.center),
                self.axes@axes.transpose(0,2,1),size*self.half)


class HarnessCheck:
    def __init__(self,pose):
        self.index = pose.names.index
        self.plate = self.index('harness_backplate')
        self.grip = self.index('harness_grip_wrap')
        self.cuff = self.index('harness_cuff_arch')
        self.parts = [i for i,n in enumerate(pose.names) if n.startswith('harness_')]
        self.hardware = [i for i in self.parts if i!=self.plate]
        self.pins = []
        for kind,(y,z,*_) in HINGES.items():
            for sign,side in rig.sides:
                name = 'harness_'+kind+'_'+side
                lug,arm = self.index(name+'_lug'),self.index(name+'_stanchion')
                pin = np.array([HAND_X+sign*1.56,y,z])
                self.pins.append((lug,arm,sign,pin))
        self.base = pose.center[self.plate]
        self.min_radius = self.min_slot = np.inf
        self.max_gap = 0.
        self.fits = self.tests = 0
        self.result = {}

    def check(self,boxes,name,f):
        c,a,h = boxes
        frame = a[self.plate]
        local = self.base+(c-c[self.plate])@frame.T
        axes = a@frame.T
        lo,hi = rig.bounds((local,axes,h))
        slot = -2.55-hi[self.parts,0].max()
        assert slot>0
        self.min_slot = min(slot,self.min_slot)
        plate_z = lo[self.plate,2]
        # Each bearing must share an X plane and contain a disk about its
        # actual pin in BOTH face rectangles, even between authored keys.
        for lug,arm,sign,pin in self.pins:
            for j,s in ((lug,sign),(arm,-sign)):
                xyz = axes[j]@(pin-local[j])
                gap = abs(xyz[0]-s*h[j,0])
                radius = min(h[j,1:]-abs(xyz[1:]))
                assert gap<1e-7 and radius>.29,(name,f,j,gap,radius)
                self.max_gap = max(gap,self.max_gap)
                self.min_radius = min(radius,self.min_radius)
            self.tests += 1
        grip,cuff = self.grip,self.cuff
        angles = [np.degrees(np.arctan2(axes[i,1,2],axes[i,1,1])) for i in (grip,cuff)]
        if name is None or name==rig.AXE:
            assert max(map(abs,angles))<1e-7
            assert max(hi[self.hardware,2])<=plate_z+1e-7
            contact = max(abs(hi[grip,2]-plate_z),abs(hi[cuff,2]-plate_z))
            assert contact<1e-7
            self.result['folded_seating_error_bb'] = round(float(contact),9)
            self.result['folded_depth_bb'] = round(float(plate_z-lo[self.parts,2].min()),6)
        if name!=rig.SNS:
            return
        assert np.allclose(angles,[-90,90])
        gap = plate_z-hi[grip,2]
        clearance = plate_z-hi[cuff,2]
        distance = local[cuff,1]-local[grip,1]
        assert gap>=1.99 and clearance>=3.2 and 5<=distance<=7
        assert c[grip,1]>c[cuff,1] and abs(np.dot(a[grip,0],c[cuff]-c[grip]))<1e-7
        assert 2.8<=2*h[grip,0]<=3.4 and np.allclose(h[grip,1:],.45)
        # Test real volumes down the open Y passage in the moving shield frame.
        # The proximal block extends beyond the cuff towards the elbow.
        gauge = np.array([[HAND_X,local[grip,1],(plate_z+hi[grip,2])/2],
                          [HAND_X,local[cuff,1]-.6,(plate_z+hi[cuff,2])/2]])
        sizes = np.array([[2.60,2.40,1.96],[2.60,8.80,3.50]])
        center = c[self.plate]+(gauge-self.base)@frame
        active = h[:,0]>0
        augmented = (np.vstack([c[active],center]),np.concatenate([a[active],[frame,frame]]),
                     np.vstack([h[active],sizes/2]))
        collisions,parts = rig.contacts(augmented)
        assert not len(collisions) and all({j} in parts for j in range(len(augmented[0])-2,len(augmented[0])))
        self.fits += 1
        self.result.update(grip_knuckle_gap_bb=round(float(gap),6),
                           cuff_forearm_gap_bb=round(float(clearance),6),
                           grip_fold_deg=round(abs(float(angles[0])),6),
                           cuff_fold_deg=round(abs(float(angles[1])),6),
                           grip_size_bb=(2*h[grip]).round(6).tolist(),
                           grip_to_cuff_bb=round(float(distance),6),
                           grip_axis='X',forearm_axis='Y',knuckle_gauge_bb=sizes[0].tolist(),
                           forearm_gauge_bb=sizes[1].tolist(),fist_above_cuff=True)

    def summary(self):
        return dict(**self.result,idle_gauge_samples=self.fits,bearing_tests=self.tests,
                    bearing_gap_max_bb=round(float(self.max_gap),9),
                    bearing_inscribed_radius_min_bb=round(float(self.min_radius),6),
                    channel_edge_clearance_min_bb=round(float(self.min_slot),6))


def verify_motion(scene):
    model = scene.bb
    items = model['elements']
    assert all(e['type']=='cube' and set(e['faces'])==set(bb.FACES) for e in items)
    assert all(np.count_nonzero(e['rotation'])<=1 for e in items)
    assert all(a['snapping']==24 for a in model['animations'])
    pose = Pose(scene)
    harness = HarnessCheck(pose)
    ids = [e['uuid'] for e in items+model['groups']]
    assert len(set(ids))==len(ids)
    animations = model['animations']
    endpoints, stats = {},{}
    structure = len(items)-(len(ORIGINAL['elements'])-rig.N_STRUCTURE)
    head = {i for i,e in enumerate(items[:structure]) if e['name'].startswith(
            ('shield_core_','wing_','wolf_mane_','rear_channel_','harness_'))}
    hand = set(range(structure))-head
    lip,bed = map(pose.names.index,('leaf_blade_left_lip','rear_channel_bed'))
    def check(boxes,seated,name=None,f=0):
        active = boxes[2][:,0]>0
        assert active[:structure].all()
        clashes,parts = rig.contacts(tuple(a[active] for a in boxes))
        assert not len(clashes),(name,f,[[pose.names[k] for k in pair] for pair in clashes[:6]])
        structural_parts = [p & (hand|head) for p in parts if p & (hand|head)]
        assert len(structural_parts)==(1 if seated else 2),(name,f,[len(s) for s in structural_parts])
        if not seated:
            assert head in structural_parts and hand in structural_parts
        if active[structure:].any():
            assert sorted(map(len,parts)) in ([len(items)],[3,3,3,3,len(items)-12])
            # A separate structure-only test rules out VFX bridging loose parts.
            collisions, links = rig.contacts(tuple(a[:structure] for a in boxes))
            assert not len(collisions) and len(links)==1
        harness.check(boxes,name,f)
    check(pose.world(),True)
    steps = 16
    key_total = 0
    for clip in animations:
        name=clip['name']
        frames = round(clip['length']*24)
        endpoint = [{},{}]
        keys = 0
        for gid,track in clip['animators'].items():
            assert gid in ids
            for k in track['keyframes']:
                keys+=1
                t = k['time']
                assert 0<=t<=clip['length'] and abs(t*24-round(t*24))<1e-6
                assert k['interpolation']=='linear'
                if t==0 or t==clip['length']:
                    endpoint[int(t>0)][gid,k['channel']] = k['data_points'][0]
        key_total+=keys
        docked=[]
        for step in range(frames*steps+1):
            f = step/steps
            boxes = pose.world(name, f/24)
            if step in (0,frames*steps):
                endpoints[name,int(step>0)] = endpoint[int(step>0)],boxes
            lo,hi = rig.bounds(boxes)
            aligned = (name==rig.AXE or (name==rig.DRAW and f>=15) or (name==rig.RETURN and f<=17))
            seated = aligned and hi[lip,1]>=lo[bed,1]-1e-6
            if seated:
                docked.append(f)
            check(boxes,seated,name,f)
            if name==rig.SNS:
                assert not boxes[2][structure:].any()
            if name==rig.AXE:
                assert abs(hi[:structure,1].max()-lo[:structure,1].min()-48)<1e-6
        stats[name]=dict(frames=frames,samples=frames*steps+1,keys=keys,penetrations=0,detachments=0,
                         docked=[docked[0],docked[-1]] if docked else [])
    joins=[]
    for a,b in [(rig.SNS,rig.SNS),(rig.SNS,rig.DRAW),(rig.DRAW,rig.AXE),
                (rig.AXE,rig.AXE),(rig.AXE,rig.RETURN),(rig.RETURN,rig.SNS)]:
        ca,xa=endpoints[a,1]
        cb,xb=endpoints[b,0]
        assert ca==cb
        error = max(float(np.abs(p-q).max()) for p,q in zip(xa,xb))
        assert error==0
        joins.append(dict(end=a,start=b,max_error=error))
    raw = {k:model[k] for k in ('elements','groups','outliner','animations')}
    payload = json.dumps(raw,separators=(',',':'),sort_keys=True).encode()
    return dict(cubes=len(items),structural=structure,vfx=len(items)-structure,
                meshes=0,multi_axis_rotations=0,rear_harness=harness.summary(),
                groups=len(model['groups']),keys=key_total,fps=24,clips=stats,joins=joins,
                geometry_hierarchy_animation_sha256=sha256(payload).hexdigest(),
                boundary_errors=0,max_join_error_bb=max(j['max_error'] for j in joins),
                sat_axes=15,penetrations=0,detachments=0,detached_structural_parts=0,
                tolerance_bb=1e-6,rest_checked=True,substeps=steps,
                animated_samples=sum(s['samples'] for s in stats.values()))


# ---- Offline proofs. All geometry and UVs come back out of the two projects. ----

def camera_quads(scene,clip,t,roll=0):
    q,_ = scene.collect_quads(clip,t)
    rotation = rig.rot(-roll).T
    return [(p@rotation,uv,tex) for p,uv,tex in q]


def sample_view(q,eye,w,h,margin=1.09):
    view = studio.camera(eye,q,w,h,margin)
    mask,hit = studio.raster(q,view,w,h)
    assert not any(a.any() for a in (mask[0],mask[-1],mask[:,0],mask[:,-1]))
    return mask,hit,view


def material_frame(atlases,frame):
    # Animation coordinates are unique across BOTH material groups.
    frame %= 8
    out = {}
    for k in MAPS:
        out[k] = atlases[0][k].copy()
        out[k][:SPARK,:SPARK] = atlases[1][k][frame*SPARK:(frame+1)*SPARK]
    return out


def albedo_at(scene,frame):
    # Also handles the reference model's two companion strips.
    a=scene.textures[0]['arr'][:,:,:3].copy()
    for _,_,f in faces(scene.bb):
        if f['texture']:
            x,y,X,Y=f['uv']
            t=scene.textures[f['texture']]
            j=int(t['uv_h'])*frame
            a[y:Y,x:X]=t['arr'][y+j:Y+j,x:X,:3]
    return a


def encoded(c):
    return np.where(c<=.0031308,12.92*c,1.055*np.maximum(c,0)**(1/2.4)-.055)


def linear(c):
    return np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)


def picture(rgb):
    return Image.fromarray(np.rint(np.clip(rgb,0,255)).astype(np.uint8))


def shade_ggx(quads,hits,eye,maps):
    """Linear Cook-Torrance GGX. Directional shadow maps plus two broad
    studio reflections and a diffuse cyan spill from the live rails."""
    unit,dot=studio.unit,studio.dot
    p = hits[:,:3]
    x,y = hits[:,3:5].astype(int).T
    basis = hits[:,5:].reshape(-1,3,3)
    geo = basis[:,2]
    def read(k):
        return maps[k][y,x].astype(np.float32)/255
    n=unit(np.einsum('ni,nij->nj',read('normal')*2-1,basis))
    base = linear(read('albedo'))
    mer = read('mer')
    m,r = mer[:,0:1],mer[:,2:3]
    emission = linear(read('emissive'))
    reflectance = .04*(1-m)+m*base
    diffuse = (1-m)*base
    nv=dot(n,eye).clip(.025)
    k=(r+1)**2/8
    a2=r**4

    def direct(l):
        h = unit(l+eye)
        nl=dot(n,l)
        f=reflectance+(1-reflectance)*(1-dot(h,eye))**5
        d=a2/(dot(n,h)**2*(a2-1)+1)**2
        g=.25/((nv*(1-k)+k)*(nl*(1-k)+k))
        return nl*((1-f)*diffuse+f*d*g)

    key=unit(np.array([-.59,.94,.83]))
    rim=unit(np.array([.74,.42,-.59]))
    cool=unit(np.array([.89,-.14,.35]))
    sun=studio.visibility(quads,p,geo,key)
    edge=studio.visibility(quads,p,geo,rim)
    side=studio.visibility(quads,p,geo,cool)
    color=direct(key)*sun*[1.23,1.10,.89]
    color+=direct(rim)*edge*[.56,1.03,1.48]
    color+=direct(cool)*side*[.28,.45,.60]
    sky=.5+.5*n[:,1:2]
    reflected=2*nv*n-eye
    softbox=dot(reflected,unit(np.array([-.45,.42,.86])))**9
    bank=dot(reflected,unit(np.array([.68,-.56,.48])))**8
    fill=(.21+.28*sky+.10*sun)*[.74,.93,1.28]
    color+=diffuse*fill
    env=(.27+.35*sky+.23*sun+.09*edge)*[1.03,1.,1.06]
    env+=softbox*(.34+.65*sun)*[1.12,1.04,.93]+bank*[.48,.67,.92]
    color+=reflectance*env
    color+=(1-nv)**4*(.2+.75*edge)*[.13,.28,.39]*(.38+base)
    # Find the live line sources in posed world space. Each glowing cube
    # contributes once, distributed along the long axis of its front face.
    for verts,uv,tex in quads:
        if tex!=1:
            continue
        u,v=verts[3]-verts[0],verts[1]-verts[0]
        if np.cross(v,u)[2]<=0:
            continue
        center=verts.mean(0)
        axis=studio.unit(v)
        extent=np.linalg.norm(v)/2
        delta=center-p
        seg=delta@axis
        dist2=np.square(delta-axis*seg.clip(-extent,extent)[:,None]).sum(1,keepdims=True)
        weight=.16 if extent>.9 else (.045 if extent>.24 else .018)
        color+=(weight/(.24+dist2))*[.025,.63,1.]*(base+.09)
    return color+emission*2.05,emission


def hero(scene,atlases):
    w,h = 1440,1920
    clip,t = rig.AXE, 28/24
    q = camera_quads(scene,clip,t,30)
    mask,hit,view = sample_view(q,[.31,.22,1],w,h,1.105)
    maps=material_frame(atlases,int(t*10))
    color,e=shade_ggx(q,hit,view[0][:,2],maps)
    y,x=np.ogrid[:h,:w]
    u,v=x/w,y/h
    halo=np.exp(-((u-.58)/.58)**2-((v-.35)/.44)**2)
    sky=np.exp(-((u+.06)/.81)**2-((v-.06)/.60)**2)
    stage=np.exp(-((u-.5)/.76)**2-((v-.98)/.21)**2)
    ground=np.exp(-((u-.29)/.20)**2-((v-.954)/.022)**2)
    backdrop=[10,14,26]+halo[...,None]*[26,51,67]+sky[...,None]*[11,17,22]+stage[...,None]*[15,17,22]
    rgb=linear((backdrop*(1-.6*ground[...,None]))/255)
    rgb[mask]=color
    glow=np.zeros((h,w),np.uint8)
    glow[mask]=np.rint(e[:,1]*255).astype(np.uint8)
    for radius,weight in [(5,.55),(19,.34),(59,.22)]:
        aura=Image.fromarray(glow).filter(ImageFilter.GaussianBlur(radius))
        rgb+=(np.asarray(aura)/255*weight)[...,None]*[.012,.69,1.]
    high=np.maximum(0,rgb-.6)
    mapped=np.minimum(rgb,.6)+.4*high/(high+.4)
    picture(255*encoded(mapped)).save(PRE/'pbr_hero.png')


BG = (14,21,33)
PANEL = (26,37,53)
LINES = (52,73,91)
TYPE = (231,237,236)
SUB = (154,177,190)
AQUA = (98,222,211)
GILT = (248,192,100)


def label(im,xy,s,size,color=TYPE,weight=2,anchor='la'):
    path=Path('/System/Library/Fonts/Avenir Next.ttc')
    if path.exists():
        font=ImageFont.truetype(str(path),size,index=weight)
    else:
        font=ImageFont.load_default(size=size)
    ImageDraw.Draw(im).text(xy,s,font=font,fill=color,anchor=anchor)


def line(im,x,y,X,Y):
    ImageDraw.Draw(im).line((x,y,X,Y),fill=LINES,width=1)


def flat(scene,q,t,eye,w,h,view):
    mask,hit=studio.raster(q,view,2*w,2*h)
    assert not any(a.any() for a in (mask[0],mask[-1],mask[:,0],mask[:,-1]))
    x,y=hit[:,3:5].astype(int).T
    tex=albedo_at(scene,int(t*10)%8)
    normals=hit[:,-3:]
    light=studio.unit(np.array([-.46,.78,.91*np.sign(eye[2])]))
    level=.66+.42*studio.dot(normals,light)+.08*normals[:,1:2]
    lit=(x<(SPARK if scene.bb_path==MODEL else 64))&(y<(SPARK if scene.bb_path==MODEL else 64))
    level[lit]=1
    data=np.full((2*h,2*w,3),PANEL,np.uint8)
    data[mask]=np.minimum(tex[y,x]*level,255)
    return Image.fromarray(data).resize((w,h),Image.Resampling.BOX)


def comparison(first,last):
    # Keep the same projection, lighting, background and phase in each pair.
    canvas=Image.new('RGB',(2112,1650),BG)
    label(canvas,(52,31),"DESPOT’S THUNDERGALE",46,TYPE,0)
    label(canvas,(2060,46),"02    /    ZINOGRE    +    CHARGE BLADE",23,GILT,2,'ra')
    line(canvas,52,112,2060,112)
    shots=[(rig.SNS,0.,0,[-.19,.115,1],685,688,0,0),
           (None,0.,0,[.62,.32,-1],322,688,685,0),
           (rig.AXE,8/24,60,[.31,.18,1],1007,619,0,748)]
    pairs=[]
    for clip,t,roll,eye,w,h,x,y in shots:
        a,b=[camera_quads(scene,clip,t,roll) for scene in (first,last)]
        pairs.append((a,b,studio.camera(eye,a+b,2*w,2*h,1.075)))
    for i,scene in enumerate((first,last)):
        left = 42+i*1021
        label(canvas,(left+8,135),('V1     /     ORIGINAL','V2.1     /     FOLDING HARNESS   +   PBR')[i],28,(SUB,AQUA)[i],0)
        for j,(clip,t,roll,eye,w,h,x,y) in enumerate(shots):
            shot=flat(scene,pairs[j][i],t,eye,w,h,pairs[j][2])
            canvas.paste(shot,(left+x,195+y))
        line(canvas,left+685,220,left+685,857)
        label(canvas,(left+7,895),'01    SWORD + SHIELD',20,SUB)
        label(canvas,(left+694,895),'02    REAR DOCK',20,SUB)
        label(canvas,(left+7,1577),'03    CHARGED AXE     /     SAED',20,SUB)
        label(canvas,(left+996,1577),'F 08     ·     24 FPS',20,SUB,5,'ra')
    canvas.save(PRE/'before_vs_after.png')



def detail(scene,atlases,clip,side,name,eye,t,width,height,extent):
    """Freeze one posed mechanism and show only the texture clock advancing."""
    q = camera_quads(scene,clip,t)
    w,h=width*2,height*2
    # Use the actual target face centre, even for a deeply recessed lamp.
    uv=next(f['uv'] for n,s,f in faces(scene.bb) if n==name and s==side)
    target=next(p.mean(0) for p,coord,tex in q if list(coord[0])==uv[:2] and tex==1)
    right,up,d=bb.build_camera_basis(np.array(eye))
    mat=np.column_stack((right,-up,d))*[h/extent,h/extent,1]
    off=np.array([w/2,h/2,0])-target@mat
    # The software rasterizer assumes visible bounding boxes. Only pass
    # quads that intersect this tight subview.
    def visible(p):
        xy=(p@mat+off)[:,:2]
        return (xy.max(0)>0).all() and (xy.min(0)<[w,h]).all()
    mask,hit=studio.raster([face for face in q if visible(face[0])],(mat,off),w,h)
    x,y=hit[:,3:5].astype(int).T
    scale=.57+.39*studio.dot(hit[:,-3:],d)
    for k in range(8):
        maps=material_frame(atlases,k)
        rgb=np.full((h,w,3),PANEL,np.uint8)
        glow=maps['emissive'][y,x].max(1,keepdims=True)>0
        rgb[mask]=maps['albedo'][y,x]*np.where(glow,1.,scale)
        yield Image.fromarray(rgb).resize((width,height),Image.Resampling.BOX)


def channels_sheet(scene,atlases):
    im=Image.new('RGB',(1864,1750),BG)
    label(im,(40,22),'THUNDERGALE   /   MATERIALS',40,TYPE,0)
    label(im,(1824,34),'02     +     ZINOGRE CB     /     V2.1',22,GILT,2,'ra')
    line(im,40,90,1824,90)
    q=camera_quads(scene,rig.SNS,0)
    w,h=584,494
    mask,hit,_=sample_view(q,[-.17,.1,1],2*w,2*h,1.065)
    x,y=hit[:,3:5].astype(int).T
    entries=[('albedo','sRGB'),('normal','TANGENT   +Y'),('height','120 – 136   /   EXPANDED'),
             ('roughness','MER   ·   B'),('metallic','MER   ·   R'),('emissive','sRGB   /   PEAK IN MER   ·   G')]
    for j,(k,note) in enumerate(entries):
        u,v=40+j%3*600,112+j//3*564
        label(im,(u+2,v),k.upper(),23,AQUA,0)
        label(im,(u+w-2,v+4),note,16,SUB,2,'ra')
        p = atlases[0][k][y,x].astype(float)
        if k=='height':
            p=(p-120)*255/16
        data=np.full((2*h,2*w,3),PANEL,np.uint8)
        data[mask]=p if p.ndim==2 else p[:,None]
        im.paste(Image.fromarray(data).resize((w,h),Image.Resampling.BOX),(u,v+40))
    line(im,40,1242,1824,1242)
    label(im,(40,1263),'THUNDER ARC  +  REAR PHIALS',24,TYPE,0)
    label(im,(1824,1266),'8 FRAMES     /     10 FPS     /     0.8 S LOOP',19,GILT,2,'ra')
    arc=detail(scene,atlases,rig.AXE,'south','wing_right_phial',[.22,.08,1],8/24,136,336,9.05)
    rack=detail(scene,atlases,None,'north','rear_channel_socket3',[.04,.04,-1],0,76,336,9.05)
    for i,(a,b) in enumerate(zip(arc,rack)):
        u=40+224*i
        im.paste(a,(u,1320))
        im.paste(b,(u+138,1320))
        label(im,(u+108,1675),f'{i*100:03d} ms',19,SUB,2,'ma')
    im.save(PRE/'pbr_channels_sheet.png')



def crop_view(q,eye,w,h,center,scale):
    """Orthographic crop. Retain the entire weapon in the shadow pass."""
    right,up,gaze = bb.build_camera_basis(np.array(eye))
    matrix = np.column_stack((right,-up,gaze))*[scale,scale,1]
    offset = [w/2,h/2,0]-center@matrix
    xy = (np.array([p for p,_,_ in q])@matrix+offset)[:,:,:2]
    keep = (xy.max(1)>0).all(1)&(xy.min(1)<[w,h]).all(1)
    mask,hits = studio.raster([q[i] for i in np.flatnonzero(keep)],(matrix,offset),w,h)
    return mask,hits,gaze


def rear_panel(scene,atlases,w,h,clip,eye,target=None,span=None,roll=0):
    q = camera_quads(scene,clip,0,roll)
    if target is None:
        mask,hits,view = sample_view(q,eye,w,h,1.08)
        gaze = view[0][:,2]
    else:
        pose = Pose(scene)
        c,a,_ = pose.world(clip)
        j = pose.names.index('harness_backplate')
        aim = c[j]+(target-pose.center[j])@a[j]
        mask,hits,gaze = crop_view(q,eye,w,h,aim,w/span)
    maps = material_frame(atlases,0)
    # Require an actual luminous surface from every well on both rear elevations.
    if eye==[0,0,-1]:
        u,v = hits[:,3:5].astype(int).T
        for name,side,f in faces(scene.bb):
            if name.startswith('rear_channel_socket') and side=='north':
                x,y,X,Y = f['uv']
                ix = (x<=u)&(u<X)&(y<=v)&(v<Y)
                assert np.count_nonzero(maps['emissive'][v[ix],u[ix],1])>30,name
    # Turn the lights with the camera using a proper half-turn about Y.
    half = np.array([-1.,1.,-1.])
    q = [(p*half,uv,tex) for p,uv,tex in q]
    hits[:,:3] *= half
    hits[:,5:] *= np.tile(half,3)
    color,emit = shade_ggx(q,hits,gaze*half,maps)
    y,x = np.ogrid[:h,:w]
    halo = np.exp(-((x/w-.54)/.51)**2-((y/h-.44)/.57)**2)
    rgb = linear(([18,28,44]+halo[...,None]*[45,63,73])/255)
    rgb[mask] = color*1.16
    glow = np.zeros((h,w),np.uint8)
    glow[mask] = (emit[:,1]*255).round().astype(np.uint8)
    for r,gain in ((4,.38),(17,.25),(42,.15)):
        aura = Image.fromarray(glow).filter(ImageFilter.GaussianBlur(r))
        rgb += (np.asarray(aura)/255*gain)[...,None]*[.025,.74,1.]
    high = (rgb-.65).clip(0)
    return picture(255*encoded(np.minimum(rgb,.65)+.35*high/(high+.35)))


def rear_study(scene,atlases,fit):
    im = Image.new('RGB',(2480,2150),BG)
    label(im,(56,35),"DESPOT’S THUNDERGALE",50,TYPE,0)
    label(im,(2424,37),"02    /    ZINOGRE   +   CHARGE BLADE     ·     V2.1",24,GILT,0,'ra')
    label(im,(2424,78),"REAR FITTINGS     /     X-AXIS GRIP     +     Y-AXIS FOREARM",20,SUB,2,'ra')
    line(im,56,126,2424,126)

    def panel(x,y,w,h,n,title,tag,note,*args):
        im.paste(rear_panel(scene,atlases,w,h,*args),(x,y))
        label(im,(x,y+h+19),n,25,GILT,0)
        label(im,(x+61,y+h+15),title,30,TYPE,0)
        label(im,(x+w,y+h+21),tag,21,AQUA,2,'ra')
        label(im,(x,y+h+61),note,23,SUB,2)

    panel(56,154,1170,920,'01','Transverse grip and forearm cuff','SnS    /    REAR  −Z',
          f"Five cyan phials     ·     {fit['grip_to_cuff_bb']:.2f} BB from fist to cuff",
          rig.SNS,[0,0,-1],[-.80,16.57,0],13.65)
    panel(1254,154,1170,920,'02','Deployed harness','SnS    /    REAR  ¾',
          f"Knuckle gap   {fit['grip_knuckle_gap_bb']:.2f} BB     ·     Forearm gap   {fit['cuff_forearm_gap_bb']:.2f} BB",
          rig.SNS,[1.05,1.72,-1],[-4.35,16.90,-1.70],13.6)
    line(im,56,1188,2424,1188)
    panel(56,1216,1440,808,'03','Docked sword and extended shaft','AXE    /    REAR  −Z',
          'Both hinges folded 90°     ·     7.65 BB shaft extension     ·     Five lit phials',
          rig.AXE,[0,0,-1],None,None,-90)
    panel(1524,1216,900,808,'04','Folded profile','AXE    /    REAR  ¾',
          f"{fit['folded_depth_bb']:.2f} BB above the bracer     ·     Clear docking channel",
          rig.AXE,[-1.55,.86,-1],[-3.62,16.64,-.38],12.60)
    im.save(PRE/'rear_grip_study.png')


def motion_view(q,eye,w,h,center,scale,maps,whole=False):
    mask,hits,gaze = crop_view(q,eye,w,h,np.array(center),scale)
    if whole:
        assert not any(edge.any() for edge in (mask[0],mask[-1],mask[:,0],mask[:,-1]))
    x,y = hits[:,3:5].astype(int).T
    albedo = maps['albedo'][y,x]
    glow = maps['emissive'][y,x]
    key = studio.unit(np.array([.46,.82,-1]))
    rim = studio.unit(np.array([-.82,.37,-.25]))
    n = hits[:,-3:]
    level = .54+.42*studio.dot(n,key)+.19*studio.dot(n,gaze)+.20*studio.dot(n,rim)
    stage = np.full((h,w,3),PANEL,np.uint8)
    stage[mask] = (albedo*level+glow*.39).clip(0,255)
    light = np.zeros((h,w),np.uint8)
    light[mask] = glow.max(1)
    blur = np.asarray(Image.fromarray(light).filter(ImageFilter.GaussianBlur(7)))
    return picture(stage+blur[:,:,None]*np.array([.03,.32,.43],np.float32))


def movie_frame(scene,pose,maps,clip,f):
    q,_ = scene.collect_quads(clip,f/24)
    c,a,h = pose.world(clip,f/24)
    # The left camera stays in world space. The other rides the bracer,
    # retaining SnS orientation throughout the half turn. The sword is live
    # in both views and never masked out for the close-up.
    out = Image.new('RGB',(1200,740),BG)
    overview = motion_view(q,[0,0,-1],440,610,[2.7,9.9,0],10,maps,True)
    out.paste(overview,(16,66))
    j = pose.names.index('harness_backplate')
    frame = a[j].T@rig.rot(180).T
    follow = [((v-c[j])@frame,uv,k) for v,uv,k in q]
    closeup = motion_view(follow,[.88,.97,-1],712,610,[-1.73,0,-1.52],49,maps)
    out.paste(closeup,(472,66))
    label(out,(20,14),"DESPOT’S THUNDERGALE",27,TYPE,0)
    label(out,(1180,20),f"{clip.upper()}     /     F {f:04.1f}",19,GILT,2,'ra')
    label(out,(20,691),"REAR    /    −Z",18,AQUA,0)
    label(out,(476,691),"SHIELD DETAIL",18,AQUA,0)
    angles = []
    for part in ('grip_wrap','cuff_arch'):
        axis = a[pose.names.index('harness_'+part),1]@a[j].T
        angles.append(round(abs(np.degrees(np.arctan2(axis[2],axis[1])))))
    label(out,(1180,691),f"Grip   {angles[0]}°       /       Cuff   {angles[1]}°",19,TYPE,2,'ra')
    if clip in (rig.DRAW,rig.RETURN):
        label(out,(448,691),"½ SPEED",18,SUB,2,'ra')
    return out


def rear_motion(scene,atlases):
    pose = Pose(scene)
    maps = [material_frame(atlases,j) for j in range(8)]
    timeline = []
    for clip in scene.bb['animations']:
        name = clip['name']
        speed = 2 if name in (rig.DRAW,rig.RETURN) else 1
        timeline.extend((name,i/speed) for i in range(round(clip['length']*24*speed)))
    def render(i):
        name,f = timeline[i]
        return movie_frame(scene,pose,maps[int(i*10/24)%8],name,f)
    n = len(timeline)
    duration = np.diff([round(1000*i/24) for i in range(n+1)]).tolist()
    dest = PRE/'rear_motion.webp'
    render(0).save(dest,save_all=True,append_images=[render(i) for i in range(1,n)],
                   duration=duration,quality=92,method=3,loop=0)
    with Image.open(dest) as video:
        assert video.n_frames==n and video.info['loop']==0
        for i in range(n):
            video.seek(i)
            video.load()
            assert video.info['duration']==duration[i]
    return dict(frames=n,ms=sum(duration),fps=24,morph_speed=.5,loop_speed=1)


def hashes(paths):
    return {str(p.relative_to(ROOT)):sha256(p.read_bytes()).hexdigest() for p in paths}


def build():
    for directory in (MODEL.parent,TEX,PRE):
        directory.mkdir(exist_ok=True)
    model = deepcopy(ORIGINAL)
    layout(model)
    split_fin_axes(model)
    fit_harness(model)
    generated = generate(model)
    write_files(model,generated)
    saved=json.loads(MODEL.read_text())
    loaded=read_atlases(saved,generated)
    before=before_audit()
    after=after_audit(saved,loaded)
    print('PNG and native source read-back passed. Sampling the four clips at 384 Hz.',flush=True)
    preservation=verify_preservation(saved,loaded)
    first,last=bb.BBScene(BEFORE),bb.BBScene(MODEL)
    motion=verify_motion(last)
    print('SAT and animation joins passed. Rendering matched views and material proofs.',flush=True)
    comparison(first,last)
    hero(last,loaded)
    channels_sheet(last,loaded)
    rear_study(last,loaded,motion['rear_harness'])
    print('Rendering rear playback with half-frame sampling during both morphs.',flush=True)
    playback=rear_motion(last,loaded)
    products=[MODEL]+[texture_path(i,k) for i,a in enumerate(loaded) for k in a]
    products += [PRE/n for n in ('before_vs_after.png','pbr_hero.png','pbr_channels_sheet.png',
                                'rear_grip_study.png','rear_motion.webp')]
    audit=dict(
        version='2.1',rear_motion=playback,
        reference=hashes([BEFORE,IN/'v1_build_zinogre_cb.py',IN/'before_v1_bb.png']),
        methods=dict(
            orphans='No identical orthogonal neighbor on the unpadded rectangle, edges included. V1 1x1 faces exempt. Each animated face counted at all eight ticks.',
            checkerboards='Exact AB/BA. V2 also tests each scalar component, alpha included.',
            matte_edges='Teal, fur, leather, burgundy and recesses. Count edge sides with any min(RGB) >= 220 and faces with all sides max(RGB) <= 36.',
            materials='Group V1 by the corresponding V2 parts. Count V2 teal insets separately. Classify V1 glow by its visible RGB only.',
            quiet='Fraction within one step of the modal ramp index per face and material. Cyan reflection on gold uses step 3.',
            contrast='100 * (max - min) / 255 of encoded Rec.709 luma over assigned texels.',
            normal='OpenGL +Y, island-local Sobel height slope, connected nearest quantized vectors.',
            sat='15 axes including same-bone pairs. Test all active boxes and structural connectivity. Permit free flight of four three-cube fulgurbugs.',
            harness='Shield-local openings from the backplate to the nearest leather face. SnS gauges in world space. Check both X pin side faces plus the common inscribed bearing radius.',
            rear_study='GGX views from negative Z. SnS frame 0 and Axe frame 0. Panel 03 is rolled 90 degrees. Require visible emission from all five phials on both elevations.',
            comparison='Shared orthographic camera per pair, nearest texel sampling. SnS f0, rest rear and SAED f8.',
            hero='Software GGX, SAED f28, texture frame 3, directional shadow maps, approximate studio reflections, local glow and bloom.'),
        packing=dict(main_px=[BODY,BODY],thunder_px=[SPARK,SPARK*8],frame_px=SPARK,
                     frames=8,fps=10,frame_time=2,loop=True,emissive_alpha=32,
                     channels=['albedo','normal','height','roughness','metallic','emissive'],
                     native=['color','normal','height','mer'],mer=['metallic','max(emissive RGB)','roughness'],
                     fallback='Top left of the main maps contains thunder tick 0.'),
        motion=motion,preservation=preservation,v1=before,v2=after,sha256=hashes(products))
    path=PRE/'deai_metrics.json'
    path.write_text(json.dumps(audit,indent=2,ensure_ascii=False)+'\n')
    print(f"{len(products)+1} outputs. {motion['animated_samples']} samples, "
          f"{motion['penetrations']} penetrations, {motion['boundary_errors']} boundary errors.")
    print(f"{after['uv']['positive']} positive UVs, {after['uv']['overlaps']} overlaps, "
          f"{after['checkerboards']} checkerboards, {after['unpadded_face_interior_orphans']} orphans. "
          f"Minimum normal B {after['normal_min_blue']}, height {after['height']}.")


if __name__=='__main__':
    build()
