#!/usr/bin/env python3
"""Obliteration's Footfall • W2. Keep W1 as the authoritative sculpture.

Generate face paintings, Blockbench material, motion and CPU studio plates.
Requires Python 3.9+, Pillow, NumPy and a C++17 compiler for the studio.
"""
import argparse
import base64
import ctypes
import json
import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from uuid import uuid5, NAMESPACE_URL

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / '_inputs'))
import deai_mc_tex as ink
import preview_bbmodel_fast as fast

W1 = ROOT / 'Model/Nergigante_Hammer_W1.bbmodel'
MODEL = ROOT / 'Model/Nergigante_Hammer.bbmodel'
TEX, OUT = ROOT/'Textures', ROOT/'Preview'
FPS, PPU, PAD, SIZE = 24, 4, 2, 768
AXES = dict(east=(2,1), west=(2,1), north=(0,1), south=(0,1), up=(0,2), down=(0,2))
CAP = ('up','down')
HORN, HIDE = 'nergigante_black_keratin', 'dried_crimson_hide'
IRON, LEATHER = 'oiled_iron', 'charred_leather'
ROOTS, BONE = 'nergigante_spike_root', 'nergigante_spike_ivory'
MATERIALS = (HORN,HIDE,IRON,LEATHER,ROOTS,BONE)
IDLE, CHARGE, SLAM, BACK = 'idle_drawn','power_charge_eruption','big_bang_slam','sheathed_back'
END = {IDLE:72, CHARGE:48, SLAM:64, BACK:48}
ZERO = np.zeros(3)


def uid(s):
    return str(uuid5(NAMESPACE_URL, 'mh/32/footfall/w2/'+s))


def write_json(path,obj):
    path.write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')


def recipes():
    # Local pigments. Keep the stock iron and bone ramps and the helper's audit.
    ink.RECIPES[HORN] = ink.Recipe(
        '0e0c12 17141b 211e26 2d2a32 3c3940 514d51 686263 39282a 514039',
        (175,218),(0,0),40,(3,4))
    ink.RECIPES[HIDE] = ink.Recipe(
        '240f19 36131c 4a1923 61202a 782e33 8e4140 a35b4d 482129',
        (192,232),(0,0),40,(2,))
    ink.RECIPES[ROOTS] = ink.Recipe(
        '231e21 34292a 49393a 5f4a43 79604d 94785e a99072',
        (189,227),(0,0),54)
    # Scuffed brown showing through a charred leather surface.
    ink.RECIPES[LEATHER] = ink.Recipe(
        '191519 251c1c 322522 44312a 594238 705446 806459',
        *ink.MATTE,32)
    ink.MATTE_FACES.add(HIDE)


def finish(b,mat):
    # Join stair tips before choosing the dominant colour. Narrow facets can
    # clip a large brush stroke. Bring its outermost value toward the body.
    levels = ink.RECIPES[mat].steps
    # The tool saturates wear below 121. Quantize before merging relief clusters.
    np.maximum(b.height,121,out=b.height)
    for _ in range(8):
        tile = b.finish(mat)
        v = levels[b.tone]
        mode = int(np.bincount(v.ravel()).argmax())
        if np.mean(abs(v-mode)<=1) >= .55:
            return tile
        far = abs(v-mode) == abs(v-mode).max()
        b.tone[far] = mode + np.sign(v[far]-mode)
    raise ValueError(mat)


def incise(b,mask,delta,relief,lo=0,hi=6):
    b.tone[mask] = np.clip(b.tone[mask].astype(int)+delta,lo,hi)
    b.height[mask] = np.clip(b.height[mask].astype(int)+relief,119,135)


def ivory(b,part,side,spine):
    """One root-to-tip station along the longitudinal Y of all four W1 blocks.
    A fluted dark shoulder turns to ochre on its exposed half. The outer
    stages continue toward a worn cream chalk point. Keep the cut ends radial.
    """
    r = b.rng
    root = part == 'root'
    mat = ROOTS if root else BONE
    low,high = dict(root=(-.17,.34),lance=(.31,.64),spur=(.60,.84),tip=(.81,1.))[part]
    end = side in CAP
    t = (np.full_like(b.v, high if side=='up' else low) if end
         else high+(low-high)*b.v)
    phase = .77*spine+('south','east','north','west','up','down').index(side)*1.57
    # The same two veins follow each step, curving slightly toward the axis.
    rib = b.u + .11*np.sin(4.1*t+phase) + .04*np.sin(8.3*t+phase*3)
    if end:
        rib = .3 + .86*np.hypot(b.u-.5,b.v-.5)
    cut = (abs(rib-.26)<.099) | (abs(rib-.77)<.067)
    lip = (rib>.37) & (rib<.56)
    sweep = np.interp(t, [-.17,.02,.14,.24,.34], [1,1.45,2.25,3.55,5.65]) if root else \
            np.interp(t, [.31,.43,.57,.68,.81,1.], [.9,2.3,3.38,3.84,4.26,5.08])
    tone = sweep + r.uniform(-.24,.23) + .17*b.light + .32*np.sin(phase+5*b.u)
    tone += (.62*lip-.91*cut) * (1 if not end else .74)
    b.tone[:] = np.clip(np.rint(tone),0,6 if root else 5)
    b.height[:] = np.rint(128+3*lip-5*cut+1.65*np.cos(10*rib+1.6))
    if not end and b.w>=3 and b.h>=5:
        x = r.randrange(b.w)
        bottom = r.randint(b.h//2,b.h)
        flute = (b.x==x) & (b.y>=bottom//3) & (b.y<bottom)
        incise(b,flute,-1,-3,0,6 if root else 5)
    return finish(b,mat)


def keratin(b,part,side):
    # Crest points follow local Y, not the bounding box of the whole hammer.
    # Two broken highlights and a black basal hook follow the growth ridge.
    r = b.rng
    end = side in CAP
    phase = r.uniform(-1,1)
    ridge = b.u+.24*(b.v-.5) + .092*np.cos(4*b.v+phase)
    comb = np.exp(-((ridge-.35)/.22)**2)
    roll = .85*comb-.9*b.v-.51*ridge+.15*b.light
    if end:
        roll = .62 - .96*b.u-.51*b.v + .34*b.light
    socket = part in ('black_quill','follicle')
    b.tone[:] = np.clip(np.rint(2.7+1.38*roll+r.uniform(-.32,.29)-.31*socket),0,5)
    b.height[:] = np.rint(127+3.6*roll)
    if not end:
        incise(b,(ridge>.53)&(ridge<.69)&(b.v>.25),-1,-5)
        incise(b,(ridge>.23)&(ridge<.41)&(b.v<r.uniform(.25,.7)),1,3)
    if min(b.w,b.h)>=4:
        for _ in range(1+b.w*b.h//55):
            x,y = r.randrange(-1,b.w-2),r.randrange(-1,b.h-1)
            pattern = r.choice([('...++','..++.', '---..'), ('++...','.+++.', '...--'),
                                ('--...','.---.', '...++'), ('..---','---..','++...')])
            b.stamp(x,y,pattern,ink.SOFT)
        if part in ('beard','swept_horn','central_horn','counterpoint','knuckle_bow','scale_tooth'):
            b.dab((ridge<.22)&(b.v<.39),8,130)
        elif socket:
            b.dab((ridge>.58)&(b.v>.51),7,124)
    np.clip(b.height,119,135,out=b.height)
    return finish(b,HORN)


def hide(b,part):
    r = b.rng
    # Paired folds leave a broad low-chroma field between the scutes.
    plane = .66*np.cos(3.7*b.u-1.8*b.v+.4) - .65*b.v
    plane += .29*np.sin(4.9*b.v+1.7*b.u)+r.uniform(-.23,.23)
    b.tone[:] = np.clip(np.rint(3.12 + plane + .23*b.light),1,4)
    b.height[:] = np.rint(125+2.8*plane)
    if min(b.w,b.h)>2:
        # Open crescent creases with a raised lip and forked lower ends.
        folds = [('..xxx...','.xx..oo.', '...oo...', '...ww...'),
                 ('....xx..','..xxx...', '.oo...ww','oo..www.'),
                 ('.oo.....','..ooo...', '....ww..','.....ww.'),
                 ('..xxx..','.....xx', '..ww..o','....woo'),
                 ('...xx.', '.xxx..', 'oo....','...ww.')]
        y = r.randrange(-2,1)
        while y < b.h:
            x = r.randrange(-3,1)
            while x < b.w:
                stamp = r.choice(folds)
                if r.random()<.43:
                    stamp = tuple(s[::-1] for s in stamp)
                b.stamp(x,y+r.randrange(2),stamp,
                        {'x':(r.choice((4,4,5)),132),'w':(r.choice((1,2,2)),121),'o':(3,128)})
                x += r.randint(6,10)
            y += r.randint(4,6)
        if part in ('shingle','overlap','neck_plate','scute','red_seam','sternum'):
            fold = b.v+.33*b.u
            incise(b,fold>1.01,-1,-4,1)
            incise(b,(fold<.42)&(b.u>.2),1,2)
    return finish(b,HIDE)


def iron(b,part,side):
    r = b.rng
    edge = part in ('binding_edge','crossing_edge','ring','stud','rivet','blade_spine','jaw_edge')
    tooth = part in ('fang','bevel','axe_lobe','fluted_iron')
    # Forging follows the long dimension, with a rolled chamfer on one side.
    u,v = (b.u,b.v) if b.h>=b.w else (b.v,b.u)
    shoulder = .35+.14*np.sin(v*4.7+r.uniform(-1.8,1.8))
    roll = .78*np.exp(-((u-shoulder)/.20)**2)-.65*u-.54*v
    bias = 4.65 if edge else 4.05 if part=='fang' else 3.32 if tooth else 2.95
    b.tone[:] = np.clip(np.rint(bias+roll+.31*b.light+r.uniform(-.32,.26)),1,5)
    b.height[:] = np.rint(127+roll*2)
    if min(b.w,b.h)>=3:
        # Small paired pits and a lip of displaced metal, never lone dots.
        marks = [('..pp','pp..'),('ppp.', '.opp'),('..pp','.pp.', 'hh..'),
                 ('pp..','ppp.','..hh'),('.ppp','pp..'),('..hh','hhh.')]
        for _ in range(1+b.h*b.w//42):
            x,y = r.randrange(-1,b.w-1), r.randrange(-1,b.h-1)
            b.stamp(x,y,r.choice(marks),{'p':(r.choice((1,2,2)),121),'o':(7,123),'h':(4,129)})
        # Short hammer scratches catch secondary light on the web.
        if b.w*b.h>110 and b.w>=5:
            for _ in range(1+b.w*b.h//150):
                b.stamp(r.randrange(-1,b.w-4),r.randrange(b.h-1),
                        r.choice([('...+++','+++...'),('----..', '...---'),('..+++.', '++....')]), ink.SOFT)
    if part=='fang':
        # Square turned through 45 degrees in W1. Its two leading edges
        # meet at the exposed point. Mirror the outside corner on -Z.
        p = 1-b.u if side=='south' else b.u
        if side in ('north','south'):
            b.dab((p+b.v<.98)&(np.minimum(p,b.v)<.20),5,129)
            b.dab((p+b.v<.66)&(np.minimum(p,b.v)<.105),6,131)
        elif side in ('east','up'):
            b.dab(u<.51,5,130)
    elif edge or tooth or part in ('blade_ridge','ferrule','crossing','binding'):
        b.dab((u < 1.05/min(b.h,b.w)) & (v<r.uniform(.37,.84)),5,130)
        if edge or part=='bevel':
            b.dab((u<.6/min(b.h,b.w)) & (v>.21) & (v<.38),6,131)
    np.clip(b.height,119,131,out=b.height)
    return finish(b,IRON)


def leather(b,side,turn):
    # Each of the eight turned wraps carries its own over-under skive.
    # The broad strip in the middle is the surface rubbed by the thumb.
    r = b.rng
    b.volume(2.82+.6*np.cos(b.u*3.8)-.4*b.v,1-4*b.v)
    if side not in CAP:
        cuts = [('2223444','1134455','2443322','3322112'),
                ('1134332','2345533','4453321','3322111'),
                ('3443322','2345433','1123444','2211223'),
                ('2333443','3455322','4332212','2212332')]
        rows = r.choice(cuts)
        if turn in (1,2,4,7):
            rows = [s[::-1] for s in rows]
        b.stamp(0,0,rows,{str(i):(i,118+i*3) for i in range(1,6)})
    return finish(b,LEATHER)


def face_size(e,side):
    dims = np.subtract(e['to'],e['from'])
    return tuple(max(1,math.floor(dims[axis]*PPU+.5)) for axis in AXES[side])


def paint(bb):
    tiles = {}
    turn,spine = 0,0
    for i,e in enumerate(bb['elements']):
        part = e['name'].split('_',1)[1]
        turn += part=='wound_leather'
        spine += part=='root'
        for j,side in enumerate(e['faces']):
            b = ink.Brush(*face_size(e,side),side,320000+i*6+j)
            if e['color']==3:
                tile = ivory(b,part,side,spine)
            elif e['color']==4 or part=='tang':
                tile = leather(b,side,turn)
            elif e['color']==1:
                tile = hide(b,part)
            elif (e['color'] in (2,5) or part in ('fan','web','tenon','blade_ridge')) and part not in (
                    'inner_horn','barb','pommel_fang','counterpoint'):
                tile = iron(b,part,side)
            else:
                tile = keratin(b,part,side)
            tiles[e['name'],side] = tile
    return tiles


def padded(pixels):
    return np.pad(pixels,[(PAD,PAD)]*2+[(0,0)]*(pixels.ndim-2),mode='edge')


def atlas(bb,tiles):
    # A neutral two-texel alley separates neighbouring dilations.
    maps = {k:np.zeros((SIZE,SIZE)+a.shape[2:],np.uint8)
            for k,a in next(iter(tiles.values())).maps.items()}
    maps['normal'][:] = (128,128,255)
    maps['height'][:] = 128
    maps['roughness'][:] = 255
    lookup = {}
    x = y = row = 0
    gutter = 2*PAD+2
    for key,tile in sorted(tiles.items(),key=lambda item:(-item[1].size[1],item[1].material)):
        w,h = tile.size
        if x+w+gutter>SIZE:
            x,y,row = 0,y+row,0
        left,top = x+PAD+1,y+PAD+1
        assert top+h+PAD<=SIZE
        lookup[key] = [left,top,left+w,top+h]
        for k,pixels in tile.maps.items():
            maps[k][top-PAD:top+h+PAD,left-PAD:left+w+PAD] = padded(pixels)
        row = max(row,h+gutter)
        x += w+gutter
    for e in bb['elements']:
        for side,f in e['faces'].items():
            f.update(uv=lookup[e['name'],side],texture=0,rotation=0)
    maps['mer'] = np.dstack((maps['metallic'],maps['emissive'].max(2),maps['roughness']))
    for k,v in maps.items():
        ink.save_channel(TEX/(k+'.png'),k,v)
    group = uid('material')
    bb.update(name="Obliteration's Footfall",model_identifier='nergigante_hammer',
              resolution=dict(width=SIZE,height=SIZE),textures=[],
              texture_groups=[dict(uuid=group,name='Obliteration • Nergigante',
                                   is_material=True,material_config={})])
    for i,k in enumerate(('albedo','normal','height','mer')):
        name = k+'.png'
        data = base64.b64encode((TEX/name).read_bytes()).decode()
        bb['textures'].append(dict(name=name,id=str(i),uuid=uid(name),group=group,
            width=SIZE,height=SIZE,uv_width=SIZE,uv_height=SIZE,internal=True,
            pbr_channel='color' if i==0 else k,render_mode='default',visible=True,
            path='',file_format='png',source='data:image/png;base64,'+data))


def travel_from_w1(source):
    full = next(a for a in source['animations'] if a['name']=='power_charge_lv3')
    return {tr['name']:np.array(fast.eval_channel(tr['keyframes'],0,None))
            for tr in full['animators'].values()}


def parking(bb,reach):
    # The front follicles cover 0.78 BB beyond their pivot. Leave 0.20 BB
    # to the cap. Flank sockets already cover their W1 stubs at bind.
    group = {g['uuid']:g for g in bb['groups']}
    cubes = {e['uuid']:e for e in bb['elements']}
    park = {}
    def visit(item):
        stem = group[item['uuid']]
        name = stem['name']
        if name in reach:
            spike = [cubes[k] for k in item['children']]
            assert [e['name'].split('_',1)[1] for e in spike]==['root','lance','spur','tip']
            tip = spike[-1]
            axis = reach[name]/np.linalg.norm(reach[name])
            stub = np.dot(axis,np.subtract(tip['origin'],stem['origin']))+(tip['to'][1]-tip['from'][1])/2
            park[name] = (0.58-stub)*axis if name.startswith('impact_') else ZERO.copy()
        else:
            for child in item['children']:
                if isinstance(child,dict):
                    visit(child)
    visit(bb['outliner'][0])
    assert set(park)==set(reach)
    return park


def timings(bb,reach):
    # Travel follows W1 vectors, not a uniform displacement. Sort by actual
    # distance from the poll centre, then wrap the wave around each cheek.
    pivot = {g['name']:np.array(g['origin']) for g in bb['groups']}
    centre = pivot['impact_quills']
    radii = {}
    for name in reach:
        x,y,z = pivot[name]-centre
        radial = math.hypot(y,z)
        radii[name] = radial if name.startswith('impact') else radial+.46*abs(x)
    edge = [r for name,r in radii.items() if name.startswith('crown')]
    return {name:(4+round(2.05*r) if name.startswith('impact') else
                  20+round(6*(r-min(edge))/(max(edge)-min(edge)))+int('north' in name))
            for name,r in radii.items()}


def motion_curve(points,frame):
    # Shape-preserving cubic between grip poses, then bake on the 24 Hz grid.
    a = np.array(points,float)
    t,p = a[:,0],a[:,1:]
    if frame>=t[-1]:
        return p[-1]
    i = np.searchsorted(t,frame,side='right')-1
    span = np.diff(t)
    v = np.diff(p,axis=0)/span[:,None]
    def tangent(j):
        if j==0 or j==len(p)-1:
            return 0
        l,r = v[j-1],v[j]
        return np.divide(2*l*r,l+r,where=l*r>0,out=np.zeros_like(l))
    s = (frame-t[i])/span[i]
    return (p[i]+(p[i+1]-p[i])*s*s*(3-2*s)
            +span[i]*s*(1-s)*((1-s)*tangent(i)-s*tangent(i+1)))


# Frame, XYZ rotation in degrees, XYZ displacement in BB. Grip is the sole
# moving parent. The face turns down through the last seven frames of the arc.
ORIGIN = (0,0,0,0,0,0,0)
LOAD = [ORIGIN,(4,1.3,-1.5,-3, .2,-.72,-.1),(7,0,0,0,0,0,0),(14,-1,2,4.4,-.23,.62,.08),
        (23,-2,2.8,6.2,-.52,1.15,.16),(29,.7,-.5,-1.1,.06,-.25,0),
        (32,-.35,.23,.55,-.04,.09,0),(34,.16,-.11,-.23,.02,-.04,0),
        (36,0,0,0,0,0,0)]
STRIKE = [ORIGIN,
          (4,1,-1,-4,.5,-.74,0),(11,-9,4,46,-1.9,2.4,.75),
          (14,-12,7,57,-2.7,3.2,1.1),(16,-10,6,47,-2.14,3.38,.9),
          (18,-7,4,12,-.1,2.55,.49),(19,-4,2,-16,1.5,1.17,.22),
          (20,-2,.8,-51,3.55,-1.08,.09),
          (21,0,0,-90,4.95,-4.8,0),(23,0,0,-90,4.95,-4.8,0),
          (25,1.5,-.9,-82,4.2,-3.68,-.26),(28,-.48,.4,-88.2,4.46,-4.39,.08),
          (31,.15,-.14,-86.6,4.22,-4.21,-.01),(36,0,0,-85,3.85,-4.13,0),
          (41,-3,-2,-77,2.1,-3.6,.8),(49,-5,-3,-36,-.4,-.9,.2),
          (56,.7,.5,3.3,-.26,.56,-.17),(61,-.14,-.1,-.6,.05,-.07,.01),
          (64,0,0,0,0,0,0)]
CUES = {CHARGE:[(7,'Core'),(15,'Outer rows'),(20,'Crown'),(36,'Power Charge Lv3')],
        SLAM:[(14,'Apex'),(21,'Impact'),(25,'Recoil'),(36,'Release'),(56,'Catch')]}


def grip_pose(clip,f):
    if clip==IDLE:
        a = math.tau*f/END[clip]
        w = .5-.5*math.cos(a)
        return np.array([.56*w, .48*math.sin(a)*w, -1.38*w,
                         .115*w,.38*w,-.08*math.sin(a)*w])
    if clip==BACK:
        return np.zeros(6)
    return motion_curve(LOAD if clip==CHARGE else STRIKE,f)


def quill_curve(clip,delay):
    last = END[clip]
    if clip==CHARGE:
        # Snap to the W1 stop, seat twice against it, hold at full extension.
        return [(0,0),(delay,0),(delay+1,.08),(delay+2,.34),(delay+3,.73),
                (delay+4,.938),(delay+5,1),(delay+6,.969),(delay+7,.997),
                (delay+8,.991),(delay+9,1),(last,1)]
    if clip==SLAM:
        # Tips yield axially on recoil. Outer quills slide home first.
        start = 35+(27-delay)//2
        return [(0,1),(23,1),(25,.952),(27,.986),(30,1),(start,1),
                (start+2,.92),(start+5,.53),(start+8,.09),(start+10,0),(last,0)]
    raise ValueError(clip)


def travel_keys(clip,delay,vec,park):
    # Charge and release pass through the approved short-quill position.
    # Bone translation stays on the same axis even below the W1 travel stop.
    if clip in (IDLE,BACK):
        return [(0,park),(END[clip],park)]
    keys = [(f,vec*w) for f,w in quill_curve(clip,delay)]
    if np.any(park):
        if clip==CHARGE:
            lead = min(4,(delay-7)//2)
            preload = [(0,park)]
            if lead:
                preload.append((lead,park))
            preload.append((lead+1,park*.89))
            preload.append((6,park*.14))
            if delay>7:
                preload.append((7,ZERO))
            keys = preload+keys[1:]
        else:
            keys = keys[:-1]+[(56,ZERO),(59,park*.28),(62,park*.9),(64,park)]
    return keys


def animate(bb,reach,onset,park):
    ids = {g['name']:g['uuid'] for g in bb['groups']}
    bb['animations'] = []
    for clip,end in END.items():
        tracks = {}
        def key(bone,f,channel,vec):
            track = tracks.setdefault(ids[bone],dict(name=bone,type='bone',keyframes=[]))
            # Keep even very small idle offsets as plain decimal expressions.
            xyz = {k:f'{round(float(v),10)+0.:.10f}'.rstrip('0').rstrip('.')
                   for k,v in zip('xyz',vec)}
            track['keyframes'].append(dict(channel=channel,time=f/FPS,data_points=[xyz],
                interpolation='linear',uuid=uid(f'{clip}/{bone}/{channel}/{f}')))
        for frame in ([0,end] if clip==BACK else range(end+1)):
            pose = grip_pose(clip,frame)
            key('grip',frame,'rotation',pose[:3])
            key('grip',frame,'position',pose[3:])
        for name,vec in reach.items():
            for f,pos in travel_keys(clip,onset[name],vec,park[name]):
                key(name,f,'position',pos)
        marks = [dict(name=s,time=f/FPS,color=i+1)
                 for i,(f,s) in enumerate(CUES.get(clip,[]))]
        bb['animations'].append(dict(name=clip,uuid=uid(clip),length=end/FPS,snapping=FPS,
            animators=tracks,markers=marks,override=True,loop='loop' if clip in (BACK,IDLE) else 'hold'))


def maps_from_disk():
    return {k:np.asarray(Image.open(TEX/(k+'.png'))) for k in ink.CHANNELS}


def verify_motion(scene,w1,reach,onset,park):
    tracks = scene.clips
    assert list(tracks)==list(END)
    start,endpoints = {},{}
    for anim in scene.bb['animations']:
        clip = anim['name']
        assert anim['snapping']==FPS and anim['length']==END[clip]/FPS
        assert set(tracks[clip])==set(reach)|{'grip'}
        for gid,track in anim['animators'].items():
            assert scene.groups[gid]['name']==track['name']
        for bone,channels in tracks[clip].items():
            assert set(channels)==({'position','rotation'} if bone=='grip' else {'position'})
            for keyframes in channels.values():
                times = np.array([k['time']*FPS for k in keyframes])
                assert times[0]==0 and times[-1]==END[clip] and np.all(np.diff(times)>0)
                assert np.max(abs(times-times.round()))<1e-10
                assert all(k['interpolation']=='linear' for k in keyframes)
        start[clip] = scene.collect_quads(clip,0)[1]
        endpoints[clip] = scene.collect_quads(clip,anim['length'])[1]
    errors = {}
    for a,b in [(IDLE,IDLE),(BACK,BACK),(BACK,IDLE),(IDLE,CHARGE),(CHARGE,SLAM),
                (SLAM,IDLE),(SLAM,BACK),(IDLE,BACK),(BACK,CHARGE),(SLAM,CHARGE)]:
        errors[a+' -> '+b] = float(np.max(abs(endpoints[a]-start[b])))
    assert max(errors.values())<=1e-6
    rest = w1.collect_quads('idle_uncharged')[1]
    full = w1.collect_quads('power_charge_lv3')[1]
    assert np.array_equal(full,endpoints[CHARGE])
    assert np.array_equal(rest,scene.collect_quads(CHARGE,7/FPS)[1])
    assert np.array_equal(start[IDLE],start[BACK])
    # Validate all 36 displacement paths on the saved data at half-frame spacing.
    # All other parts inherit a single rigid transform with unit scale.
    dist,stroke,inset = {},{},{}
    max_perp = 0.
    for clip,last in END.items():
        for bone,stop in reach.items():
            keys = tracks[clip][bone]['position']
            vecs = np.array([fast.eval_channel(keys,i/(2*FPS),ZERO) for i in range(2*last+1)])
            fraction = vecs@stop/(stop@stop)
            assert fraction.min()>=park[bone]@stop/(stop@stop)-1e-9 and fraction.max()<=1+1e-9
            max_perp = max(max_perp,float(np.max(np.linalg.norm(vecs-fraction[:,None]*stop,axis=1))))
            if clip in (IDLE,BACK):
                assert np.max(abs(vecs-park[bone]))<1e-9
            if clip==CHARGE:
                assert np.array_equal(vecs[-1],stop)
                assert np.flatnonzero(fraction>1e-5)[0]==2*onset[bone]+1
                dist[bone] = round(float(np.linalg.norm(stop)),9)
                inset[bone] = round(float(np.linalg.norm(vecs[0])),9)
                stroke[bone] = round(float(np.linalg.norm(vecs[-1]-vecs[0])),9)
        if clip==BACK:
            for keys in tracks[clip]['grip'].values():
                assert not any(any(fast.eval_channel(keys,f/FPS,ZERO)) for f in range(last+1))
    assert max_perp<1e-6
    assert np.array_equal(scene.collect_quads(SLAM,21/FPS)[1],scene.collect_quads(SLAM,23/FPS)[1])
    return dict(fps=FPS,end_frames=END,loops=[IDLE,BACK],joins_max_abs_bb=errors,
                max_boundary_error_bb=max(errors.values()),shaft_bend_deg=0.,scale_tracks=0,
                max_spike_off_axis_bb=max_perp,position_only_spike_clusters=len(reach),
                sheathed_travel_bb=0.,sheathed_rotation_deg=0.,w1_poses_exact=True,
                w1_rest_frame=7,extra_tuck_bb=inset,parked_to_lv3_bb=stroke,
                parked_to_lv3_range_bb=[min(stroke.values()),max(stroke.values())],
                travel_range_bb=[min(dist.values()),max(dist.values())],travel_bb=dist,
                onset_frames=onset,full_lock_frame=max(onset.values())+9,impact_hold_frames=[21,23],
                dimensions_bb={name:np.ptp(v,axis=0).round(6).tolist()
                               for name,v in [('bind',rest),('parked',start[BACK]),('lv3',full)]})


def spike_audit(scene,tiles):
    import preview_pbr as pbr
    # Trace the visible texels back to the unpadded UVs of the moving parts.
    moving = np.zeros((SIZE,SIZE),bool)
    luma = {k:[] for k in ('root','lance','spur','tip')}
    for e in scene.bb['elements']:
        if e['color']!=3:
            continue
        parts = []
        for side,face in e['faces'].items():
            x,y,r,b = face['uv']
            moving[y:b,x:r] = True
            rgb = tiles[e['name'],side].maps['albedo'][:,:,:3]
            parts.append(rgb.reshape(-1,3)@[.2126,.7152,.0722])
        luma[e['name'].split('_',1)[1]].append(np.concatenate(parts).mean())
    stations = np.array(list(luma.values()))
    assert stations.shape==(4,36) and (np.diff(stations,axis=0)>0).all()
    views = {'impact':(1,0,0),'axe':(-1,0,0),'front':(0,0,1),'reverse':(0,0,-1),
             'top':(0,1,.0001),'bottom':(0,-1,.0001),'three_quarter':(.83,.34,1),
             'rear_three_quarter':(-1.25,.41,-.84)}
    q,_ = scene.collect_quads(BACK,0)
    pixels = {}
    for label,d in views.items():
        view = pbr.camera(d,q,640,640,1.06)
        mask,hits = pbr.raster(q,view,640,640)
        assert mask.any()
        u,v = hits[:,3:5].astype(int).T
        pixels[label] = int(moving[v,u].sum())
    assert not any(pixels.values())
    return dict(sheathed_visible_spike_pixels_640px=pixels,ascending_gradients=stations.shape[1],
                mean_luma_by_stage={k:round(float(np.mean(v)),4) for k,v in luma.items()})


def verify(scene,w1,tiles,reach,onset,park):
    bb = scene.bb
    assert bb['groups']==w1.bb['groups'] and bb['outliner']==w1.bb['outliner']
    assert len(scene.groups)==49 and len(scene.elements)==len(bb['elements'])==430 and len(reach)==36
    def shape(e):
        return {k:v for k,v in e.items() if k!='faces'}
    maps = maps_from_disk()
    uvs = {}
    owners = np.zeros((SIZE,SIZE),np.uint8)
    for e,ref in zip(bb['elements'],w1.bb['elements']):
        assert e['type']=='cube' and shape(e)==shape(ref) and e['faces'].keys()==ref['faces'].keys()
        for side,face in e['faces'].items():
            key = e['name'],side
            x,y,r,b = uvs[key] = face['uv']
            assert (r-x,b-y)==face_size(e,side) and face['texture']==face['rotation']==0
            area = np.s_[y-PAD:b+PAD,x-PAD:r+PAD]
            owners[area] += 1
            for k,a in maps.items():
                assert np.array_equal(a[area],padded(tiles[key].maps[k]))
    assert owners.max()==1 and not maps['emissive'].any()
    for t in bb['textures']:
        assert t['render_mode']=='default'
        assert base64.b64decode(t['source'].split(',')[1])==(TEX/t['name']).read_bytes()
    mer = np.asarray(Image.open(TEX/'mer.png'))
    assert np.array_equal(mer,np.dstack([maps['metallic'],maps['emissive'].max(2),maps['roughness']]))
    assert not mer[:,:,1].any()
    stats = ink.audit_deai_textures(tiles,uvs=uvs,atlas=maps)
    count = 0
    for t in tiles.values():
        rgb = ink._rgb_key(t.maps['albedo'])
        ramp = ink.RECIPES[t.material]
        v = ramp.steps[(rgb[:,:,None]==ink._rgb_key(ramp.palette)).argmax(2)]
        count += int((abs(v-np.bincount(v.ravel()).argmax())<=1).sum())
    smallest = min(m['min_face_quiet_pct'] for m in stats['materials'].values())
    assert smallest>=55
    stats.update(cubes=len(scene.elements),bones=len(scene.groups),meshes=0,w1_geometry_identical=True,
                 pixels_per_bb=PPU,padding_px=PAD,padded_overlaps=int((owners>1).sum()),
                 positive_uv_faces=len(uvs),emissive_max=int(maps['emissive'].max()),
                 emissive_pixels=int(np.count_nonzero(maps['emissive'].any(axis=2))),
                 mer_emission_max=int(mer[:,:,1].max()),quiet_texels=count,
                 quiet_pct=round(100*count/stats['texels'],6),min_face_quiet_pct=smallest,
                 spikes=spike_audit(scene,tiles),animation=verify_motion(scene,w1,reach,onset,park))
    write_json(OUT/'deai_metrics.json',stats)
    return stats


def export():
    recipes()
    w1 = fast.BBScene(W1)
    bb = json.loads(W1.read_text())
    reach = travel_from_w1(bb)
    onset = timings(bb,reach)
    tiles = paint(bb)
    atlas(bb,tiles)
    park = parking(bb,reach)
    animate(bb,reach,onset,park)
    MODEL.write_text(json.dumps(bb,separators=(',',':'),ensure_ascii=False)+'\n')
    stats = verify(fast.BBScene(MODEL),w1,tiles,reach,onset,park)
    print(MODEL.name,stats['faces'],'faces,',stats['quiet_pct'],'% quiet',flush=True)
    return stats


def basis(view,roll):
    # Rotate the camera, leaving the posed geometry untouched.
    right,up,forward = fast.build_camera_basis(np.array(view,float))
    a = math.radians(roll)
    return np.stack([right*math.cos(a)+up*math.sin(a),
                    -right*math.sin(a)+up*math.cos(a),forward],axis=1)


def bounds(points,view,roll,size,margin):
    mat = basis(view,roll)
    p = points@mat
    mid = .5*(p.min(axis=0)+p.max(axis=0))
    return mat,mid,float(min(np.array(size)/np.ptp(p[:,:2],axis=0))/margin)


def studio_backdrop(size,hero=False,foot=None):
    w,h = size
    y,x = np.ogrid[:h,:w]
    u,v = x.astype('f')/w,y.astype('f')/h
    def pool(x,y,a,b):
        return np.exp(-((u-x)/a)**2-((v-y)/b)**2)
    if hero:
        # Wide overlapping softboxes on a curved sweep with the floor
        # just under the lowest point of the pommel. No painted rim or halo.
        bg = np.zeros((h,w,3),'f')+[5,6,9]
        bg += pool(.21,.31,.37,.42)[:,:,None]*[89,73,59]
        bg += pool(.72,.24,.46,.56)[:,:,None]*[21,36,50]
        bg += pool(.15,.88,.52,.27)[:,:,None]*[31,38,46]
        if foot is not None:
            fx,fy = foot
            bg += pool(fx+.12,fy,.58,.047)[:,:,None]*[20,18,16]
            bg *= (1-.36*pool(fx+.015,fy,.18,.011)-.37*pool(fx,fy,.049,.0045))[:,:,None]
        bg += np.random.default_rng(320).normal(0,.66,(h,w,1))
    else:
        bg = np.array([35,37,43])+pool(.45,.4,.6,.72)[:,:,None]*[47,46,43]
    return Image.fromarray(np.clip(np.rint(bg),0,255).astype(np.uint8))


class Studio:
    def __init__(self):
        self.scene = fast.BBScene(MODEL)
        self.maps = maps_from_disk()
        a = self.maps
        srgb = a['albedo'][:,:,:3].astype('f')/255
        base = np.where(srgb<.04045,srgb/12.92,((srgb+.055)/1.055)**2.4)
        self.tex = np.ascontiguousarray(np.dstack([base,a['normal']/127.5-1,
                                      a['roughness']/255,a['metallic']/255]),'f')
        with tempfile.TemporaryDirectory() as tmp:
            lib = str(Path(tmp)/'footfall.so')
            subprocess.run([os.getenv('CXX','c++'),'-std=c++17','-O3','-fPIC','-pthread',
                            '-shared',str(Path(__file__).with_name('footfall_studio.cpp')),
                            '-o',lib],check=True)
            self.native = ctypes.CDLL(lib)
        self.expose = self.native.expose
        ptr,integer = ctypes.c_void_p,ctypes.c_int
        self.expose.restype = None
        self.expose.argtypes = [ptr,integer,ptr,integer,integer,integer,ctypes.c_float,integer,ptr]

    def pose(self,clip=CHARGE,frame=48,section='all'):
        from copy import copy
        scene = copy(self.scene)
        if section!='all':
            keep = {'head':{'maul'},'handle':{'leather_grip','carapace_shaft'},
                    'grip':{'leather_grip'}}[section]
            root = scene.bb['outliner'][0]
            children = [c for c in root['children'] if scene.groups[c['uuid']]['name'] in keep]
            scene.bb = dict(scene.bb,outliner=[dict(root,children=children)])
        return scene.collect_quads(clip,frame/FPS)

    def draw(self,shot,size,view=(.53,.22,1),roll=0,margin=1.11,ss=2,taps=5,
             fixed=None,hero=False,cutout=False):
        q,points = shot
        mat,mid,scale = bounds(points if fixed is None else fixed,view,roll,size,margin)
        verts = np.array([p for p,uv,i in q])@mat-mid
        rect = np.array([uv for p,uv,i in q])
        data = np.ascontiguousarray(np.column_stack([verts[:,0],verts[:,3]-verts[:,0],
                 verts[:,1]-verts[:,0],rect[:,0],rect[:,2]-rect[:,0]]),'f')
        w,h = size
        rgba = np.zeros((h*ss,w*ss,4),np.uint8)
        self.expose(data.ctypes.data,len(q)//6,self.tex.ctypes.data,SIZE,
                    w*ss,h*ss,scale*ss,taps,rgba.ctypes.data)
        pic = Image.fromarray(rgba)
        if ss>1:
            pic = pic.resize(size,Image.Resampling.LANCZOS)
        if cutout:
            return pic
        pos = points@mat-mid
        bottom = pos[np.argmin(pos[:,1])]
        floor = (.5+scale*bottom[0]/w,.5-scale*bottom[1]/h+.006)
        bg = studio_backdrop(size,hero,floor)
        bg.paste(pic,mask=pic.getchannel('A'))
        return bg


def hero(s):
    pic = s.draw(s.pose(CHARGE,48),(1920,2440),view=(.58,.295,1),roll=22,margin=1.14,
                 ss=2,taps=17,hero=True)
    pic.save(OUT/'pbr_hero.png')
    print('pbr_hero.png',flush=True)


PAPER,TYPE,MUTED,ACCENT,RULE = '#13151b','#f1e8d6','#b2b2b8','#d1a57b','#454247'
PADPAGE = 56
HEAD = 204
GAP = 16
BAR = 80


def font(size,style):
    files = {'title':('Supplemental/Georgia.ttf','DejaVuSerif.ttf'),
             'sans':('Avenir Next.ttc','DejaVuSans-Bold.ttf'),
             'mono':('Menlo.ttc','DejaVuSansMono.ttf')}
    native,fallback = files[style]
    for path in (Path('/System/Library/Fonts')/native,fallback):
        try:
            return ImageFont.truetype(str(path),size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def label(im,x,y,msg,size=27,style='mono',fill=TYPE,anchor='lm'):
    ImageDraw.Draw(im).text((x,y),msg,font=font(size,style),fill=fill,anchor=anchor)


def sheet(width,height,section,info):
    page = Image.new('RGB',(width+2*PADPAGE,height+HEAD+PADPAGE),PAPER)
    right = PADPAGE+width
    label(page,PADPAGE,52,'32   /   NERGIGANTE     +     HAMMER',28,fill=ACCENT)
    label(page,PADPAGE-3,124,'Obliteration’s Footfall',80,'title')
    label(page,right,64,section,35,'sans',TYPE,'rm')
    label(page,right,132,info,26,'mono',MUTED,'rm')
    ImageDraw.Draw(page).line((PADPAGE,HEAD-13,right,HEAD-13),RULE,2)
    return page


def caption(page,x,y,w,index,main,aside=''):
    label(page,x+3,y+BAR//2,index,26,fill=ACCENT)
    label(page,x+72,y+BAR//2,main,31,'sans')
    if aside:
        label(page,x+w-6,y+BAR//2,aside,24,'mono',MUTED,'rm')


def showcase(s):
    col = 874
    total = col*3+GAP*2
    h1,h2,h3 = 1420,825,446
    page = sheet(total,h1+h2+h3+3*BAR+2*GAP,'FORM   /   MATERIALS',
                 '430 CUBES     49 BONES     36 SPIKES')
    def panel(colnum,y,height,n,main,aside,shot,view,span=1,roll=0,fixed=None):
        x = PADPAGE+colnum*(col+GAP)
        w = int(span*(col+GAP)-GAP)
        caption(page,x,y,w,f'{n:02}',main,aside)
        page.paste(s.draw(shot,(w,height),view,roll=roll,margin=1.085,
                          ss=2,taps=7,fixed=fixed),(x,y+BAR))
    tucked = s.pose(IDLE,0)
    full = s.pose()
    extents = np.vstack([tucked[1],full[1]])
    panel(0,HEAD,h1,1,'Drawn','FRONT  +Z',tucked,(0,0,1))
    panel(1,HEAD,h1,2,'Power Charge Lv3','FRONT  +Z',full,(0,0,1),fixed=extents)
    panel(2,HEAD,h1,3,'Sheathed','REAR  −Z',s.pose(BACK,0),(0,0,-1))
    y = HEAD+h1+BAR+GAP
    head0,head1 = s.pose(BACK,0,'head'),s.pose(CHARGE,48,'head')
    panel(0,y,h2,4,'Serrated axe','OILED IRON',head0,(-.54,.18,-1))
    panel(1,y,h2,5,'Striking face','AT REST',head0,(1,0,.015))
    panel(2,y,h2,6,'Striking face','LV3',head1,(1,.13,.31))
    y += BAR+h2+GAP
    panel(0,y,h3,7,'Carapace and grip','STRAIGHT SHAFT',s.pose(IDLE,0,'handle'),
          (.24,.09,1),span=2,roll=90)
    panel(2,y,h3,8,'Pommel guard','BRAIDED LEATHER',s.pose(IDLE,0,'grip'),
          (-.31,-.18,-1),roll=-90)
    page.save(OUT/'showcase_sheet.png')
    print('showcase_sheet.png',flush=True)


def motion_sheet(s):
    w,h = 502,504
    page = sheet(w*6+5*GAP,2*(h+BAR+88)+GAP,'MOTION   /   24 FPS',
                 'FIXED CAMERA WITHIN EACH ROW')
    rows = [
        ('Power Charge','INNER ROWS TO CROWN    /    LV3 AT F36',
         CHARGE,'head',(.75,.26,1),[(0,'Rest'),(11,'Core'),(16,'Spread'),(21,'Outer rows'),
                                   (26,'Crown'),(36,'Lv3 lock')]),
        ('Big Bang Slam','IMPACT HOLD    /    F21–23',
         SLAM,'all',(.12,.03,1),[(14,'Apex'),(19,'Drive'),(21,'Impact'),(25,'Recoil'),
                                  (49,'Lift'),(64,'Ready')])]
    for row,(title,note,clip,part,view,poses) in enumerate(rows):
        y = HEAD+row*(h+BAR+88+GAP)
        label(page,PADPAGE,y+44,title,44,'title')
        label(page,page.width-PADPAGE,y+44,note,25,'mono',MUTED,'rm')
        shots = [s.pose(clip,f,part) for f,_ in poses]
        fixed = np.vstack([p for q,p in shots])
        for col,((frame,tag),shot) in enumerate(zip(poses,shots)):
            x = PADPAGE+col*(w+GAP)
            pic = s.draw(shot,(w,h),view,ss=2,taps=5,margin=1.1,fixed=fixed)
            page.paste(pic,(x,y+88))
            label(page,x+6,y+88+h+BAR//2,f'F{frame:02}',27,fill=ACCENT)
            label(page,x+w-6,y+88+h+BAR//2,tag,30,'sans',TYPE,'rm')
    page.save(OUT/'morph_strip.png')
    print('morph_strip.png',flush=True)


def channel_sheet(s):
    import preview_pbr as pbr
    w,h,shaft = 812,664,193
    cell = BAR+h+shaft
    page = sheet(3*w+GAP*2,2*cell+GAP,'SURFACE   /   SIX CHANNELS',
                 f'{SIZE} × {SIZE} PX     4 PX/BB     {PAD} PX EDGE PADDING')
    def samples(shot,size,view,roll):
        q,points = shot
        m,c,r = bounds(points,view,roll,size,1.08)
        k = [r,-r,1]
        mask,hits = pbr.raster(q,(m*k,[size[0]/2,size[1]/2,0]-c*k),*size)
        u,v = hits[:,3:5].astype(int).T
        return mask,v,u
    pieces = [samples(s.pose(CHARGE,48,'head'),(w,h),(.62,.18,1),-6),
              samples(s.pose(IDLE,0,'handle'),(w,shaft),(.19,.12,1),90)]
    notes = ['sRGB','OPENGL  +Y','LINEAR','LINEAR','LINEAR','ZERO']
    for i,k in enumerate(ink.CHANNELS):
        x,y = PADPAGE+i%3*(w+GAP),HEAD+i//3*(cell+GAP)
        caption(page,x,y,w,f'{i+1:02}',k.capitalize(),notes[i])
        pos = y+BAR
        for mask,v,u in pieces:
            image = np.full(mask.shape+(3,),(79,80,85),np.uint8)
            colors = s.maps[k][v,u]
            image[mask] = colors[:,None] if colors.ndim==1 else colors[:,:3]
            page.paste(Image.fromarray(image),(x,pos))
            pos += mask.shape[0]
    page.save(OUT/'pbr_channels_sheet.png')
    print('pbr_channels_sheet.png',flush=True)


def playback(s):
    """Short silent action reel. Cut from a study of the head to the full
    swing at the shared Lv3 stop. Repeated poses keep their frame duration.
    """
    size = 800,736
    frames,ms = [],[]
    tick = 0
    for clip,part,view in [(CHARGE,'head',(.74,.24,1)),(SLAM,'all',(.23,.06,1))]:
        last = END[clip]
        pts = np.vstack([s.pose(clip,f,part)[1] for f in range(last+1)])
        mat,center,r = bounds(pts,view,0,size,1.105)
        bg = studio_backdrop(size)
        y,x = np.ogrid[:size[1],:size[0]]
        floor = size[1]*.5 - (pts@mat-center)[:,1].min()*r + 3
        for f in range(last+1):
            copies = 1
            if clip==CHARGE:
                if f==0:
                    copies=9
                if f>36:
                    continue
                if f==36:
                    copies=12
            if clip==SLAM:
                if f in (22,23):
                    continue
                if f==21:
                    copies=3
                if f==last:
                    copies=12
            shot = s.pose(clip,f,part)
            obj = s.draw(shot,size,view,margin=1.105,ss=2,taps=3,fixed=pts,cutout=True)
            image = bg.copy()
            if clip==SLAM:
                p = shot[1]@mat-center
                bottom = p[p[:,1]<=p[:,1].min()+2]
                px = size[0]*.5+bottom[:,0].mean()*r
                gap = max(0,floor-3-(size[1]*.5-bottom[:,1].min()*r))
                shade = np.exp(-((x-px)/(125+gap*.5))**2-((y-floor)/(7+gap*.18))**2)
                dark = 1-.63*shade*np.exp(-gap*.022)
                image = Image.fromarray(np.rint(np.asarray(bg)*dark[:,:,None]).astype(np.uint8))
            image.paste(obj,mask=obj.getchannel('A'))
            frames.append(image)
            ms.append(round((tick+copies)*1000/FPS)-round(tick*1000/FPS))
            tick += copies
    path = OUT/'charge_slam.webp'
    frames[0].save(path,save_all=True,append_images=frames[1:],duration=ms,
                   loop=0,quality=93,method=4,minimize_size=False)
    with Image.open(path) as saved:
        total = 0
        for i in range(saved.n_frames):
            saved.seek(i)
            saved.load()
            total += saved.info['duration']
        assert total==round(1000*tick/FPS)
    print(path.name,tick,'ticks,',total,'ms',flush=True)


def documentation(stats):
    m = stats['animation']
    preview_names = ['pbr_hero.png','showcase_sheet.png','morph_strip.png','pbr_channels_sheet.png']
    manifest = dict(id='32',folder='32_Nergigante_Hammer',name_en="Obliteration's Footfall",
        name_zh='灭尽龙大锤',monster='Nergigante',game='Monster Hunter World: Iceborne',
        weapon_class='Hammer',family='Wave_B_Legends',version='v3',status='w2_ready_for_review',
        w1_blind_audit_score=9.8,cubes=stats['cubes'],bones=stats['bones'],meshes=0,
        source='Source/'+Path(__file__).name,studio_source='Source/footfall_studio.cpp',
        bbmodel='Model/'+MODEL.name,w1_bbmodel='Model/'+W1.name,dimensions_bb=m['dimensions_bb']['bind'],
        posed_dimensions_bb=m['dimensions_bb'],primary_element='physical',
        spike_clusters=m['position_only_spike_clusters'],impact_clusters=24,crown_clusters=12,
        spike_travel_bb=m['travel_range_bb'],parked_to_lv3_bb=m['parked_to_lv3_range_bb'],
        spike_motion='translation',shaft_bend_deg=0,emissive=0,fps=FPS,
        animations=list(END),animation_end_frames=END,loops=m['loops'],
        animation_markers={clip:{name:f for f,name in poses} for clip,poses in CUES.items()},
        marker_unit='frames',max_boundary_error_bb=m['max_boundary_error_bb'],
        resolution=dict(width=SIZE,height=SIZE),pixels_per_bb=PPU,padding_px=PAD,
        materials=list(MATERIALS),texture_channels=list(ink.CHANNELS),
        texture_paths={k:'Textures/'+k+'.png' for k in ink.CHANNELS},
        normal_convention='OpenGL +Y',packed_texture='Textures/mer.png',
        packed_channels=['metallic','emissive','roughness'],audit='Preview/deai_metrics.json',
        previews=['Preview/'+p for p in preview_names],action_preview='Preview/charge_slam.webp',
        live_blockbench_validated=False)
    write_json(ROOT/'weapon.json',manifest)
    start,end = m['travel_range_bb']
    low,high = m['parked_to_lv3_range_bb']
    text = f"""# Obliteration’s Footfall

32 · Nergigante Hammer · 灭尽龙大锤

[Open the Blockbench project](Model/Nergigante_Hammer.bbmodel) · [Watch the charge and slam](Preview/charge_slam.webp) · [Studio hero](Preview/pbr_hero.png) · [Showcase](Preview/showcase_sheet.png) · [Motion strip](Preview/morph_strip.png) · [PBR channels](Preview/pbr_channels_sheet.png)

The [approved W1 sculpture](Model/Nergigante_Hammer_W1.bbmodel) supplies all 430 cubes, 49 bones, pivots, rotations, UUIDs and parent relationships. Its 9.8/10 review applies to the [W1 silhouette](Preview/w1_silhouette_sheet.png). W2 is ready for art review.

## Playback

In Blockbench Animate, play one clip at a time. All four use 24 fps. The grip is at the origin. +Y runs up the haft, +Z shows the broadside, and +X faces the impact teeth. Scrub **power_charge_eruption** to frame 36 for the studio pose.

| Clip | Frames | Mode | Motion |
| --- | --- | --- | --- |
| `idle_drawn` | 0–72 | Loop | Slow lift and settle about the lower hand |
| `power_charge_eruption` | 0–48 | Hold | Short quills at 7, outer rows at 15, crown from 20, final lock at 36 |
| `big_bang_slam` | 0–64 | Hold | Charged windup to 14, impact at 21–23, recoil at 25, then release and recovery |
| `sheathed_back` | 0–48 | Loop | Parked inside the sockets, with the entire shaft at 0.0° |

The charge ends at the first pose of the slam. The slam returns to drawn idle or back carry. Both loops share a parked boundary. The silent WebP cuts from a close view of the charge to a fixed view of the swing and adds brief holds for viewing.

### Spike travel

Each of the 24 face and 12 crown bones translates an intact four-cube spike. The grip alone rotates the weapon. There are no scale keys, particles or moving shaft joints.

- **{start:.2f}–{end:.2f} BB** from W1 short quills to Lv3. The original uncharged and charged poses match the saved model at charge frames 7 and 48.
- **{low:.2f}–{high:.2f} BB** from fully parked to Lv3. The 24 front tips withdraw an extra 0.80–2.01 BB along their own axes in idle and back carry. The flank sockets already cover their tips. Edit mode retains the W1 short quills.
- The [audit](Preview/deai_metrics.json) lists every travel distance, extra inset and wave onset. The onset frame is the final key at the short-quill stop before the outward stroke.

## Surface

The [official reference](_inputs/refs/01_official_render.png) guided the dried crimson folds beneath charcoal keratin. The blade carries paired pits with cool, short honed edges. Crossed iron bands sit above the hide and the grip shows brown wear across the dark braid. The [charge reference](_inputs/refs/04_power_charge_spikes.png) guided the silhouette. Fluted brown roots transition to worn cream tips. The spikes reflect the studio lighting with zero emission.

| File | Interpretation |
| --- | --- |
| [Albedo](Textures/albedo.png) | sRGB with opaque faces |
| [Normal](Textures/normal.png) | Tangent space, OpenGL +Y, derived within each island |
| [Height](Textures/height.png) | Linear 8-bit relief, centered on 128 |
| [Metallic](Textures/metallic.png) | Linear, confined to iron |
| [Roughness](Textures/roughness.png) | Linear, higher across hide, leather and bone |
| [Emissive](Textures/emissive.png) | Black everywhere, including all padding and unused space |

Use Material view for the PBR finish. The project embeds albedo, normal, height and [MER](Textures/mer.png) in one material group. MER stores metalness in red, zero emission in green and roughness in blue.

## Verification and rebuild

[Face audit](Preview/deai_metrics.json) · [Manifest](weapon.json) · [Python builder](Source/build_nergigante_hammer_v3.py) · [CPU renderer](Source/footfall_studio.cpp)

The {SIZE} × {SIZE} atlas has {stats['faces']:,} unique faces and {stats['texels']:,} interior texels. UVs use 4 px/BB rounded to the nearest whole texel with {PAD} px of replicated padding per side. The smallest determinant is {stats['min_uv_det']} px². All six saved PNGs pass the supplied De-AI checks with zero overlap, checkerboards, orphan texels, dark frames and white rims. Quiet coverage is {stats['quiet_pct']}% overall and at least {stats['min_face_quiet_pct']}% on every face.

The saved project was reloaded through the supplied Python scene reader. All ten tested loop and clip joins agree exactly at every cube corner. Half-frame samples confirm axial motion. Eight views of back carry show zero exposed spike texels at 640 × 640. The studio uses CPU ray tracing and the supplied Python rasterizer. No Blender rendering or live Blockbench playback was used.

Run from this folder with Python 3.9+, NumPy and Pillow. The preview step needs a C++17 compiler and animated WebP support. On this Mac the working interpreter is `/usr/bin/python3`.

```sh
/usr/bin/python3 Source/build_nergigante_hammer_v3.py
```

Use `--export` for the model, maps, audit and documentation alone. Use `--preview` to rebuild the plates and WebP from the saved files. Keep the W1 model and the supplied files in `_inputs/` in place.
"""
    (ROOT/'README.md').write_text(text,encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    task = parser.add_mutually_exclusive_group()
    task.add_argument('--export',action='store_true',help='Model, materials, verification and documentation')
    task.add_argument('--preview',action='store_true',help='Studio and playback from the saved project')
    args = parser.parse_args()
    for path in (MODEL.parent,TEX,OUT):
        path.mkdir(parents=True,exist_ok=True)
    if not args.preview:
        documentation(export())
    if not args.export:
        studio = Studio()
        hero(studio)
        showcase(studio)
        motion_sheet(studio)
        channel_sheet(studio)
        playback(studio)


if __name__=='__main__':
    main()

