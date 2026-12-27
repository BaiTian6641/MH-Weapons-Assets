#!/usr/bin/python3
"""Wicked Regnum • W2. Build from the approved W1 Free project with NumPy and Pillow."""
import argparse
import base64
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
sys.path.insert(0, str(ROOT / '_inputs'))
import deai_mc_tex as ink
import preview_bbmodel_fast as fast
import preview_pbr as pbr

STEM = 'Gogmazios_SA'
W1 = ROOT/'Model'/f'{STEM}_W1.bbmodel'
MODEL = ROOT/'Model'/f'{STEM}.bbmodel'
TEX, PRE = ROOT/'Textures', ROOT/'Preview'
N, PAD, PPU = 896, 2, 4
FPS, RATE, FRAMES = 24, 10, 8
FOLD, DRAW, OPEN, SURGE, CLOSE = ('sheathed_folded', 'unsheathe_axe', 'morph_axe_to_sword',
                                  'sword_amped_surge', 'morph_sword_to_axe')
ENDS = {FOLD:96, DRAW:48, OPEN:48, SURGE:96, CLOSE:48}
ZERO = np.zeros(3)
PRIMARY = 'fire_blast'
GLOW = {
    PRIMARY:         '8d2112 c43510 f95712 ff8225 ffb546 ffe59a',
    'dragon_violet': '711050 a81477 e32ba8 fb54cc ff90e0 ffd3f1',
    'thunder_gold':  '945008 c57808 eaa910 f8d026 ffea69 fffac1',
    'ice_cyan':      '126490 168cc0 27bde5 56e5ff 95f6ff daffff',
    'poison_green':  '285220 427f23 6cb82c 99e041 c9f76d efffb1',
}
# Each row follows one physical region over the eight 100 ms exposures.
# Frame zero is also the static material. Neither a hue swap nor a mask swap
# occurs during the wave. The high point travels from the cage to the bit.
PULSE = np.array([
    [1, 1.26, 1.08, .78, .56, .57, .66, .82],
    [1, 1.10, 1.29, .98, .71, .62, .67, .80],
    [1,  .87, 1.07, 1.31, 1.11, .74, .65, .78],
    [1,  .84, .71, .91, 1.25, 1.14, .92, .86],
    [1,  .86, .66, .60, .78, 1.10, 1.32, 1.16],
])
MAPS = ink.CHANNELS + ('mer', 'emissive_anim')
GROUND = dict(albedo=[18,19,25,255], normal=[128,128,255], metallic=0, roughness=145,
              height=128, emissive=[0,0,0], mer=[0,0,145])
IRON, BLUE, EDGE, GOLD, HIDE = ('oiled_iron', 'abyss_indigo', 'cold_dark_steel',
                                'tarnished_gold', 'charred_leather')


def uid(label):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'mh24/wicked-regnum/v3/'+label))


def variant(elem):
    return ROOT/'Variants'/f'{STEM}_{elem}.bbmodel'


def directory(elem):
    return TEX/'Variants'/elem


def save_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n')


def xyz(v):
    return np.round(v, 7).tolist()


def rz(angle):
    return fast.matrix_zyx(0, 0, angle)


# Motion ---------------------------------------------------------------------
def spline(f, keys):
    """Hermite through the hand-timed stops, with monotone slopes between stops."""
    if f <= keys[0][0]:
        return keys[0][1]
    if f >= keys[-1][0]:
        return keys[-1][1]

    def slope(i):
        if i <= 0 or i >= len(keys)-1:
            return 0.
        (t0,v0),(t1,v1),(t2,v2) = keys[i-1:i+2]
        a,b = (v1-v0)/(t1-t0), (v2-v1)/(t2-t1)
        return 2*a*b/(a+b) if a*b>0 else 0.

    for i, ((a,x),(b,y)) in enumerate(zip(keys, keys[1:])):
        if a <= f <= b:
            if f == b:
                return y
            u = (f-a)/(b-a)
            return (x+(y-x)*u*u*(3-2*u)
                    +(b-a)*u*(1-u)*((1-u)*slope(i)-u*slope(i+1)))


def rig(doc):
    # Use the exact W1 endpoints, including both rotation and position of the folding joint.
    def pose(name):
        a = next(a for a in doc['animations'] if a['name']==name)
        return {(tr['name'], k['channel']): np.array([float(k['data_points'][0][a]) for a in 'xyz'])
                for tr in a['animators'].values() for k in tr['keyframes']}
    carry, sword = pose('sheathed_folded'), pose('sword_mode')
    ids = {g['name']:g['uuid'] for g in doc['groups']}
    root = 'wicked_regnum'
    tracks = sorted(set(carry) | set(sword) | {(root,'position'),(root,'rotation'),
                                               ('fire_blast_phial','rotation')})
    # Return uses a separate cam schedule. The teeth pass the grip while the
    # carriage is still high. The two nested tubes never move off the Y axis.
    schedules = {
        'middle_sleeve': (5,19,25,40), 'two_hand_grip': (9,23,20,35),
        'guard_hinge': (3,31,15,43), 'cage_carriage': (18,40,4,26),
        'return_link': (10,32,12,37), 'tip_slide': (12,36,5,31),
        'scythe_swing': (11,37,8,33), 'back_jaw': (13,38,6,32),
        'distal_edge': (9,35,9,32), 'distal_spine': (12,36,6,29),
        'phial_feed': (11,37,8,33), 'feed_shutter': (17,39,3,24),
        'wrist_hinge': (18,34,9,25), 'knuckle_hinge': (21,37,6,24),
        'talon_hinge': (25,41,4,20)
    }
    def sample(clip, f, name, channel):
        key = name, channel
        c, s = carry.get(key,ZERO), sword.get(key,ZERO)
        def at(*stops):
            return spline(f,stops)
        if name == root:
            if clip == FOLD:
                breath = .5-.5*math.cos(f*math.pi/48)
                rot = [.6*breath,-.36*breath,.48*breath]
                pos = [0,.22*breath,0]
            elif clip == DRAW:
                lift = at((0,0),(9,-.9),(21,2.65),(35,1.28),(41,-.48),(48,0))
                rot = [lift*2, -lift*3, at((0,0),(7,6),(22,-26),(35,-9),(41,3),(48,0))]
                pos = [.48*lift,lift,0]
            elif clip in (OPEN,CLOSE):
                turn = at((0,0),(7,-5),(18,6),(30,14),(39,-3.1),(43,1.15),(48,0))
                if clip==CLOSE:
                    turn = at((0,0),(5,3),(16,-12),(28,-8),(39,3.4),(44,-.72),(48,0))
                rot = [.31*turn,-.62*turn,turn]
                pos = [-turn*.054,-turn*.09,0]
            else:
                kick = at((0,0),(15,.25),(24,-.45),(38,.72),(45,-1.0),(49,.36),
                          (57,0),(72,.4),(81,-.43),(88,.18),(96,0))
                rot = [-2*kick,3.6*kick,4.1*kick]
                pos = [.42*kick,1.34*kick,0]
            return np.array(rot if channel=='rotation' else pos)
        if clip==FOLD:
            return c
        if clip==DRAW:
            if name=='haft_fold' and channel=='rotation':
                return c*at((0,1),(5,1),(13,.83),(24,.22),(30,0),(33,-.009),(37,0))
            if name=='haft_fold':
                return c*at((0,1),(25,1),(32,0))
            if name in ('middle_sleeve','two_hand_grip'):
                start = 29 if name=='middle_sleeve' else 33
                return c*at((start,1),(start+10,0))
            return c*at((6,1),(24,0),(29,-.08),(35,0))
        if clip in (OPEN,CLOSE):
            a,b,d,e = schedules.get(name,(18,35,7,25))
            firm = name in ('middle_sleeve','two_hand_grip','phial_gate_0','phial_gate_1')
            over = 0 if firm else (.052 if channel=='rotation' else .013)
            if clip==OPEN:
                q = at((a,0),(b,1+over),(b+3,1-over*.32),(b+6,1))
                if name=='distal_edge':
                    q = at((5,0),(11,-.40),(22,.15),(35,1.11),(39,.96),(44,1))
            else:
                q = at((d,1),(e,-over),(e+3,.22*over),(e+5,0))
            return s*q
        # An amped discharge seats the blade against the stop. The phial opens
        # ahead of the pressure wave and the knuckles lift in sequence.
        if name=='fire_blast_phial':
            return np.array([0,0,at((0,0),(18,9),(36,-12),(46,19),(62,0),(78,-7),(96,0))])
        if name.startswith('phial_gate_'):
            return s*at((0,1),(9,.27),(20,1.21),(31,.55),(39,1.33),(56,.81),(76,1.17),(96,1))
        if name=='feed_shutter':
            return s*at((0,1),(14,.42),(24,1.1),(36,.34),(45,1.12),(61,.85),(79,1.04),(96,1))
        if name in ('wrist_hinge','knuckle_hinge','talon_hinge'):
            dt = {'wrist_hinge':4, 'knuckle_hinge':2, 'talon_hinge':0}[name]
            return s*spline(f-dt, [(0,1),(15,.78),(24,1.16),(36,.56),(44,1.45),(51,.92),
                                   (58,1),(76,1.13),(90,1)])
        if name=='tip_slide':
            return s+np.array([0,at((0,0),(36,-.46),(45,.64),(49,-.22),(57,0),(96,0)),0])
        return s

    clips = []
    for clip, end in ENDS.items():
        animators = {}
        for name, channel in tracks:
            samples = [xyz(sample(clip,f,name,channel)) for f in range(end+1)]
            if not np.any(samples):
                continue
            tr = animators.setdefault(ids[name],dict(name=name,type='bone',keyframes=[]))
            for f, v in enumerate(samples):
                if 0<f<end and samples[f-1]==v==samples[f+1]:
                    continue
                tr['keyframes'].append(dict(uuid=uid(f'{clip}/{name}/{channel}/{f}'),
                    channel=channel,time=f/FPS,interpolation='linear',data_points=[dict(zip('xyz',v))]))
        clips.append(dict(name=clip,uuid=uid(clip),length=end/FPS,snapping=FPS,
                          loop='loop' if clip in (FOLD,SURGE) else 'hold',animators=animators))
    doc['animations'] = clips


# Painting -------------------------------------------------------------------
def pigments():
    # Dedicated blue-grey steel with a plum-black scale edge and a cold cutting lip.
    ink.RECIPES[EDGE] = ink.Recipe('242339 343750 465371 617694 8399b1 a5b6c9 c1d2df',
                                   (67,112),(174,225),68)
    for base in (IRON,BLUE):
        r = ink.RECIPES[base]
        for element, colors in GLOW.items():
            k = base+'_'+element
            ink.RECIPES[k] = ink.Recipe(r.colors+' '+colors, r.roughness, r.metallic, 100,
                                       r.extra_steps+(0,1,2,3,4,5))
            ink.EMISSIVES.add(k)


def tree(nodes):
    for node in nodes:
        if isinstance(node,str):
            yield node
        else:
            yield from tree(node['children'])


def drawing():
    # A drawing in the extended blade's XY plane. Artwork crosses the UV seams
    # of the moving jaws. Each facet samples the drawing in its own coordinates.
    size, unit = (640,880),16
    paint = Image.new('L',size)
    d = ImageDraw.Draw(paint)

    def mark(tone, points, width=0):
        p = [(round((x+17)*unit),round((46-y)*unit)) for x,y in points]
        if width:
            d.line(p,tone,width=round(width*unit),joint='curve')
        else:
            d.polygon(p,tone)

    # Upper rupture. Offset lips fold back into the throat in irregular ribbons.
    mark(2,[(-2.27,22.5),(-1.55,25.6),(-2.81,27.3),(-2.96,29.6),(-3.77,32.4),
            (-2.96,32.05),(-3.1,34.8),(-2.52,34.25),(-3.76,38.9),(-2.14,36.3),
            (-1.36,35.06),(-1.45,33.2),(-.23,34.12),(-.71,31.32),(-.46,30.6),
            (-1.23,28.5),(-1.12,27.01),(-.54,27.33),(-1.52,24.01)])
    mark(3,[(-1.38,24.1),(-2.4,28.14),(-2.3,29.62),(-3.09,32.0),(-2.2,31.4),
            (-2.42,34.64),(-3.29,37.19),(-1.67,34.82),(-1.01,31.13),(-1.59,31.5),
            (-1.31,29.55),(-.93,28.69),(-1.76,28.0)])
    mark(5,[(-1.59,25.37),(-2.15,28.49),(-1.81,28.26),(-2.76,31.6),(-1.98,30.75),
            (-2.48,34.3),(-1.54,32.6),(-1.77,32.46),(-1.13,30.4),(-1.57,29.56)])
    mark(6,[(-2.22,30.54),(-1.9,30.3),(-1.88,29.26),(-1.54,30.0),(-1.98,31.65)])
    # Broken side branches splay into the tip and turn back along the grain.
    for t,w,path in [
        (3,.47,[(-2.38,34.18),(-3.1,36.07),(-3.0,36.89),(-4.41,39.14),(-4.19,40.5),(-5.11,42.89)]),
        (4,.34,[(-3.06,32.29),(-3.36,33.91),(-4.32,34.6),(-4.1,36.1),(-5.14,38.21),(-5.1,39.27)]),
        (2,.29,[(-3.21,31.28),(-4.1,32.53),(-4.3,33.68),(-5.43,34.65)]),
        (4,.43,[(-1.7,33.05),(-.67,34.4),(-.47,35.4),(.76,36.07),(.54,37.42),(1.65,39.27)]),
        (3,.27,[(.7,36.03),(1.52,36.32),(2.15,37.31)]),
        (3,.30,[(-1.9,35.3),(-2.73,38.01),(-2.3,38.99),(-2.82,40.5),(-2.48,42.42)]),
        (4,.27,[(-3.6,37.82),(-5.09,39.97),(-6.21,40.57),(-7.35,42.78)]),
        (3,.36,[(-1.67,26.13),(-.31,27.68),(.10,29.31),(1.79,30.41),(1.81,31.57)]),
        (4,.28,[(-1.48,28.82),(-.17,30.6),(-.51,31.62),(.92,33.08)]),
        (4,.52,[(-1.81,21.7),(-2.69,23.59),(-2.16,24.77),(-2.62,26.21),(-2.21,27.42)]),
        (3,.3,[(-2.5,25.0),(-3.62,25.5),(-3.71,27.52),(-4.58,28.54)]),
        # Knuckle split runs across the three lapped plates.
        (4,.56,[(.3,15.3),(-1.53,17.66),(-1.1,18.54),(-2.55,19.75),(-2.16,20.32),
                (-3.02,21.59),(-2.58,22.79),(-1.52,23.23),(-1.82,25.5)]),
        (3,.32,[(-2.27,19.36),(-3.85,19.49),(-4.22,18.96),(-5.47,19.43)]),
        (3,.38,[(-2.64,21.54),(-4.1,22.04),(-4.4,23.25),(-5.26,23.55)]),
        (5,.35,[(-1.6,18.04),(-.2,18.29),(.65,19.7),(1.16,19.68)]),
        (3,.29,[(-1.56,23.56),(-.45,23.38),(.41,24.47),(1.63,25.03)]),
        # Root and cheek vents below the hinge.
        (3,.67,[(-.86,4.4),(-1.41,7.23),(-1.04,8.17),(-2.29,10.18),(-1.49,11.6),
                (-1.85,13.61),(-1.21,14.46),(-1.93,16.78),(-1.1,17.98)]),
        (4,.34,[(-1.57,7.72),(-.56,9.72),(-.83,10.92),(.62,13.23)]),
        (4,.36,[(-1.85,9.71),(-3.39,11.44),(-3.26,12.07),(-4.12,13.73)]),
        (2,.29,[(-1.57,13.06),(-2.42,13.42),(-2.8,14.57),(-4.17,15.21)]),
        (4,.38,[(-1.33,15.89),(-2.28,16.46),(-3.14,17.96),(-3.91,17.9)])]:
        mark(t,path,w)
    mark(4,[(-1.53,7.7),(-2.57,10.7),(-1.67,10.21),(-1.91,12.46),
            (-.91,14.16),(-1.33,11.9),(-.88,10.55),(-1.59,10.16)])
    mark(5,[(-2.81,20.03),(-2.26,21.65),(-1.83,22.25),(-1.33,20.54),(-1.52,19.78)])
    return np.array(paint)


def face_grid(verts,w,h):
    v,u = np.mgrid[:h,:w]
    pts = verts[0]+(u[...,None]+.5)/w*(verts[3]-verts[0])+(v[...,None]+.5)/h*(verts[1]-verts[0])
    return pts[...,0], pts[...,1]-20


def material(n, swatch):
    if n.startswith('two_hand_grip_') and any(k in n for k in ('leather','tang','binding')):
        return HIDE
    if swatch==3:
        return GOLD
    if n.startswith(('guard_hinge','haft_fold','middle_sleeve','return_link',
                     'scythe_swing_hook','scythe_swing_barb')):
        return IRON
    if swatch==2 and not n.startswith('two_hand'):
        return EDGE
    if swatch==1 or ('_hinge_' in n and ('return' in n or 'plate' in n)):
        return BLUE
    return IRON


def steel(b,x,y):
    # Measure into the folded billet from the scalloped cutting edge. Each
    # contour has its own drawn control points, thickness and delamination.
    level = [-5,-2.6,.94,4.4,9.95,17.5,22.8,26.35,30,35.33,40.1,44.7]
    lip = [-8.9,-7.35,-5.37,-5.12,-6.04,-7.35,-7.34,-6.97,-6.97,-7.95,-9.92,-13]
    a = x-np.interp(y,level,lip)
    b.dab(a<.41,5,134)
    b.dab((a>=.41)&(a<1.31),4,131)
    b.dab((a>=1.31)&(a<2.42),3,129)
    b.dab(a>=2.42,2,126)
    ys = [-5,0,4,8,10,12,15,17,20,22,25,28,30,32,34,37,40,42,46]
    folds = [
        (2,.17,[.68,.39,.72,.61,.29,.51,.56,.70,.79,.53,.38,.58,.74,.35,.56,.48,.87,.54,.41]),
        (5,.21,[1.4,1.15,1.31,1.57,.93,.76,.81,1.2,1.16,1.34,1.31,.95,.86,.92,1.27,1.44,1.02,1.23,1.5]),
        (2,.25,[1.8,1.57,1.86,1.77,1.6,1.12,1.18,1.5,1.43,1.71,1.66,1.31,1.43,1.18,1.62,1.84,1.74,1.55,1.39]),
        (4,.29,[2.44,2.03,2.16,2.42,2.5,1.67,1.61,2.08,2.1,2.44,2.13,1.93,1.82,1.64,2.35,2.29,2.03,2.21,2.66]),
        (1,.24,[2.87,2.51,2.88,2.74,2.73,2.38,2.09,2.53,2.66,2.61,2.87,2.39,2.1,2.44,2.88,2.74,2.5,2.96,3.11])]
    for tone,width,offsets in folds:
        b.dab(abs(a-np.interp(y,ys,offsets))<width/2,tone,124+tone*2)
    b.dab((a<.23)&(((y>14)&(y<21))|((y>32)&(y<38))|(y<2)),6,135)
    b.dab(y>41.72-.233*x,5,133)
    # Small eyes in the two long folds at the heel and the flare.
    for Y,depths,band in [([12,13.6,14.1,15.6,17.3,18.8],[1.03,1.36,1.52,1.89,1.66,1.12],2),
                          ([30,32.6,33.4,34,36.7,38.8],[1.11,.97,.86,1.38,1.69,1.18],3)]:
        b.dab((y>Y[0])&(y<Y[-1])&(abs(a-np.interp(y,Y,depths))<.14),band,126)


def leather(b,side,name):
    # Each diagonal comes around the square tang and meets the next face.
    b.dab(b.x>=0,3,126)
    if side in ('up','down') or 'binding' in name:
        b.dab(b.y<b.h*.55,4,131)
        b.dab(b.x==0,2,123)
        return
    u = b.u + ('south','east','north','west').index(side)
    course = b.y - 2.18*u
    for start in (-10,-1,7.6,16.5,25,34,42.7,51.6):
        d = course-start
        b.dab((d>=0)&(d<1.55),1,120)
        b.dab((d>=1.55)&(d<3.3),4,132)
        b.dab((d>=6.84)&(d<8.5),2,124)
    b.stamp(1, b.h//3, ['..++','++..'],ink.SOFT)
    b.stamp(2, b.h*3//4, ['++','..-','..-'],ink.SOFT)


def armor(b,mat,n,side):
    # Longitudinal facets with discrete broken light and contact strokes.
    long_x = b.w>b.h
    u,v = (b.v,b.u) if long_x else (b.u,b.v)
    a,t = (b.y,b.x) if long_x else (b.x,b.y)
    width,length = (b.h,b.w) if long_x else (b.w,b.h)
    face = side in ('south','north')
    if mat==GOLD:
        b.volume(3.2+.7*(1-u-v),2.3*(1-u-v))
        b.dab((u+v<.59)&(u>.11),5,133)
        b.dab((v>.69)&(u>.22),2,124)
        b.dab((v<.22)&(u>.56),4,131)
        if min(b.w,b.h)>4:
            b.stamp(1,1,['qq.', '.qq'],{'q':(6,134)})
        return
    plate = mat==BLUE
    crest = any(s in n for s in ('_rim','_rib','_iris','_lip','_tine','_key','_axle',
                                  '_bearing','_clutch','_runner','_horn','_lock','_casement','_hook','_barb'))
    spike = '_fang' in n or '_thorn' in n
    level = (3.37 if face else 2.69) if plate else (2.6 if crest else 1.96)
    if spike:
        level = 2.5 if n.endswith(('point','spur','tip')) else 1.91
    skew = b.rng.choice([-.33,.21,.39])
    b.volume(level+.67*(.46-u)+.36*(.56-v), 3.8*(.43-u)+1.8*(.53-v))
    if width>=3 and length>=4:
        under = (u+skew*(v-.4)>.8)&(v>.17)
        b.dab(under,2 if plate else 1,124)
        if plate:
            b.dab((u+.46*v<.58)&(v<.75),4,131)
            b.dab((u-.65*v<.11)&(u-.65*v>-.11)&(v<.7),3,128)
        elif crest or face:
            b.dab((u<.29)&(v<.76),3,131)
        if length>=6:
            cut = b.rng.uniform(.13,.42)
            b.dab((a==0)&(v>cut)&(v<cut+.42),5 if plate or crest else 3,133)
            b.dab((a==width-1)&(v>.72),1,123)
    if spike and length>=3:
        b.dab((a==0)&(v<.55),4 if n.endswith(('point','spur','tip')) else 3,132)
    if length>=11 and width>=4:
        # Staggered gouges and overlapping oil stains. Keep the ribs quieter
        # than the knuckles even where their projected face areas are equal.
        chips = [['...++','..++.', '++...'],['++..','+++.','..++'],
                 ['..--','----','--..'], ['++..','.+++','...+','...+']]
        for i in range(1+int(length>=25)+int(width>10)):
            x = b.rng.randrange(0,max(1,b.w-3))
            y = b.rng.randrange(0,max(1,b.h-3))
            b.stamp(x,y,b.rng.choice(chips),ink.SOFT)
    if plate and min(b.w,b.h)>7 and face:
        b.stamp(b.w//3,1,['....aa','..aaa.','aaa...','bb....','b.....','b.....'],
                {'a':(5,132),'b':(4,130)})
        if '_plate' in n:
            b.stamp(0,b.h-6,['...cc','..cc.','.cc..','cc...','bb...'],
                    {'b':(3,128),'c':(1,122)})


def charge(name,sel,x,y,b,picture,side):
    # Only the furnace, vents and the blade's exposed broad facets conduct.
    zone = 0
    if name.startswith('fire_blast_phial_') and sel==5:
        r = np.maximum(abs(b.u-.5),abs(b.v-.5))
        if name.endswith('igniter'):
            return np.where(r<.34,6,4), zone
        heat = np.select([r<.22, r<.32, r<.397, r<.454], [5,4,3,2], default=0)
        heat[(b.u+.58*b.v<.62)&(heat>0)] += 1
        heat[(b.u-.54*b.v>.32)&(heat>1)] -= 1
        return heat, zone
    if side not in ('south','north') or not name.startswith(
        ('distal_', 'phial_feed_', 'feed_shutter_', 'scythe_swing_', 'back_jaw_',
         'knuckle_hinge_', 'talon_hinge_', 'wrist_hinge_', 'tip_slide')):
        return None,zone
    if sel in (2,3) or any(k in name for k in ('spine0','_spine1','_spine2','_spine3',
            '_spine4','_spine5','_horn','_tine','_boss','_spindle','_key','_clasp','_nail')):
        return None,zone
    zone = 1 if y.mean()<16 else 2 if y.mean()<25 else 3 if y.mean()<34.5 else 4
    ix = np.clip(((x+17)*16).astype(int),0,picture.shape[1]-1)
    iy = np.clip(((46-y)*16).astype(int),0,picture.shape[0]-1)
    heat = picture[iy,ix].copy()
    if '_hinge_' in name:
        heat = np.where(heat>3,heat-1,heat)
    if name.startswith('feed_shutter_shield'):
        # Narrow cuts on the movable cheek reveal furnace light even in axe mode.
        t = b.u if side=='south' else 1-b.u
        heat[:] = 0
        for start, stop, direction in [(.14,.34,.44),(.40,.58,.53),(.66,.82,.5)]:
            inside = (b.v>start)&(b.v<stop)
            slit = t-direction+(b.v-start)*1.34
            heat[inside&(abs(slit)<.095)] = 3
            heat[inside&(abs(slit)<.048)&(b.v<stop-.06)] = 5
    if sel==5 and not heat.any() and min(b.w,b.h)>1:
        # Small disconnected fault ends have cold, blackened rims.
        heat[(b.u>.22)&(b.u<.75)&(b.v>.08)&(b.v<.83)] = 2
    return heat,zone


def stamp_heat(b,heat):
    # Join clipped stroke tips before cutting the char into the base. The
    # temperature index, colour and displacement all follow the same cut.
    heat = heat.astype(np.int16)
    ink.cluster(heat,heat)
    if not heat.any():
        return
    active = heat>0
    def spread(mask):
        a = np.pad(mask,1)
        return (mask|a[1:-1,2:]|a[1:-1,:-2]|a[:-2,1:-1]|a[2:,1:-1])
    lip = spread(active)
    b.dab(spread(lip)&~lip,1,124)
    b.dab(lip&~active,0,120)
    b.tone[active] = heat[active]+7
    b.height[active] = 118+heat[active]


def calm(code):
    # Compress only minority pigments on small truncated facets.
    for _ in range(5):
        ink.cluster(code,code)
        mask = code<8
        if not mask.any():
            return
        main = int(np.bincount(code[mask]).argmax())
        if (abs(code[mask].astype(int)-main)<=1).mean() >= .555:
            return
        code[mask] = np.clip(code[mask],max(0,main-1),min(6,main+1))


def paint(e,side,verts,w,h,seed,art):
    n, sel = e['name'], e['color']
    mat = material(n,sel)
    b = ink.Brush(w,h,side,seed)
    x,y = face_grid(verts,w,h)
    if mat==EDGE:
        steel(b,x,y)
    elif mat==HIDE:
        leather(b,side,n)
    else:
        armor(b,mat,n,side)
    heat, zone = charge(n,sel,x,y,b,art,side)
    if heat is not None and heat.any():
        stamp_heat(b,heat)
    calm(b.tone)
    if mat==HIDE and not (b.tone>=2).any():
        b.tone[:]=2
    b.height[:] = np.clip(b.height,121,135)
    live = b.tone>=8
    if live.any():
        # The packed MER chip must be a connected cluster too. Give each
        # rupture pigment one consistent depth on either side of the break.
        b.height[:] = np.where(live,113+b.tone,127+b.tone)
    name = mat+'_'+PRIMARY if live.any() else mat
    tile = b.finish(name)
    tile.maps['emissive'][~live] = 0
    return tile,zone


def assemble(source):
    doc = source.bb
    posed = source.collect_quads('sword_mode',0)[0]
    art = drawing()
    tiles,faces,phases = {},{},{}
    # QUAD_ORDER is TL, BL, BR, TR on every face. Keep the full local basis
    # even on the rear, so cracks and folds have independent rear UVs.
    for i,node in enumerate(tree(doc['outliner'])):
        cube = source.elements[node]
        for j,side in enumerate(fast.FACES):
            corners = posed[i*6+j][0]
            h,w = [max(1,math.floor(PPU*np.linalg.norm(corners[k]-corners[0])+.5)) for k in (1,3)]
            key = cube['name'],side
            faces[key] = cube['faces'][side]
            tiles[key],phases[key] = paint(cube,side,corners,w,h,6*i+j,art)
    uvs = {}
    sky = np.zeros(N,int)
    for key in sorted(tiles,key=lambda k:tiles[k].size[::-1],reverse=True):
        w,h = tiles[key].size
        span = w+2*PAD+2
        row = np.lib.stride_tricks.sliding_window_view(sky,span).max(1)
        x = int(row.argmin())
        y = int(row[x])
        sky[x:x+span] = y+h+2*PAD+2
        uvs[key] = [x+PAD,y+PAD,x+PAD+w,y+PAD+h]
        faces[key].update(texture=4 if tiles[key].maps['emissive'].any() else 0,uv=uvs[key])
    assert sky.max()<=N and len(tiles)==len(doc['elements'])*6
    doc['resolution'] = dict(width=N,height=N)
    return tiles,uvs,phases


# Material transport and independent PNG checks --------------------------------
def region(rect,pad=0):
    x,y,r,b = rect
    return np.s_[y-pad:b+pad,x-pad:r+pad]


def swatches(elem):
    return np.array([list(bytes.fromhex(k)) for k in GLOW[elem].split()],np.uint8)


def tint(tiles,elem):
    result = tiles.copy()
    for key,t in tiles.items():
        active = t.maps['emissive'].any(-1)
        if not active.any():
            continue
        maps = t.maps.copy()
        emission = maps['emissive'].copy()
        shade = (emission[active,None,:]==swatches(PRIMARY)).all(2)
        assert shade.any(1).all()
        emission[active] = swatches(elem)[shade.argmax(1)]
        maps['emissive'] = emission
        maps['albedo'] = maps['albedo'].copy()
        maps['albedo'][active,:3] = emission[active]
        result[key] = ink.Tile(t.material.replace(PRIMARY,elem),maps,t.inlay)
    return result


def save_atlas(tiles,uvs,phases,elem):
    maps = {k:np.broadcast_to(np.uint8(GROUND[k]),(N,N)+np.shape(GROUND[k])).copy()
            for k in ink.CHANNELS}
    stages = np.full((N,N),-1,np.int8)
    occupied = np.zeros((N,N),bool)
    for key,tile in tiles.items():
        loc = region(uvs[key],PAD)
        assert not occupied[loc].any()
        occupied[loc] = True
        if tile.maps['emissive'].any():
            stages[loc] = phases[key]
        for k,v in tile.maps.items():
            maps[k][loc] = np.pad(v,[(PAD,PAD),(PAD,PAD)]+[(0,0)]*(v.ndim-2),mode='edge')
    light = maps['emissive']
    maps['mer'] = np.dstack((maps['metallic'],light.max(2),maps['roughness']))
    frames = np.zeros((FRAMES,N,N,3),np.uint8)
    on = light.any(2)
    for i in range(FRAMES):
        frames[i,on] = np.rint(light[on]*PULSE[stages[on],i,None]).clip(0,255).astype(np.uint8)
    maps['emissive_anim'] = frames.reshape(FRAMES*N,N,3)
    folder = directory(elem)
    folder.mkdir(parents=True, exist_ok=True)
    for k,v in maps.items():
        ink.save_channel(folder/(k+'.png'),'emissive' if k=='emissive_anim' else k,v)
    return stages


def read_maps(folder):
    return {name:np.array(Image.open(folder/(name+'.png'))) for name in MAPS}


def embed(doc,elem,maps,stages):
    doc.update(name='Wicked Regnum • '+elem,model_identifier='gogmazios_sa_'+elem,
               textures=[],texture_groups=[])
    frames = maps['emissive_anim'].reshape(FRAMES,N,N,3)
    on = maps['emissive'].any(-1)
    moving = stages>=0
    for animated,title in enumerate(('Oiled iron & folded steel',elem)):
        group = uid('material/'+title)
        doc['texture_groups'].append(dict(name=title,uuid=group,is_material=True,material_config={}))
        for k,channel in [('albedo','color'),('normal','normal'),('height','height'),('mer','mer')]:
            name = k
            data = maps[k]
            if animated:
                # Keep the black substrate opaque. Only the actual reservoir and
                # splits use Blockbench's fullbright alpha convention.
                name = 'emissive_anim' if k=='albedo' else 'rupture_'+k
                strip = np.broadcast_to(np.uint8(GROUND[k]),(FRAMES,)+data.shape).copy()
                strip[:,moving] = data[moving]
                if k=='albedo':
                    strip[:,on,:3] = frames[:,on]
                    strip[:,on,3] = 32
                if k=='mer':
                    strip[:,on,1] = frames[:,on].max(-1)
                data = strip.reshape((-1,)+data.shape[1:])
            png = io.BytesIO()
            Image.fromarray(data).save(png,'PNG',compress_level=4)
            texture = dict(name=name+'.png',uuid=uid('texture/'+name),id=str(len(doc['textures'])),
                group=group,pbr_channel=channel,width=N,height=len(data),uv_width=N,uv_height=N,
                path='',internal=True,visible=True,file_format='png',
                render_mode='emissive' if animated and channel=='color' else 'default',
                source='data:image/png;base64,'+base64.b64encode(png.getvalue()).decode())
            if animated:
                texture.update(frame_time=2,frame_order_type='loop',frame_interpolate=False,fps=RATE)
            doc['textures'].append(texture)
    variant(elem).write_text(json.dumps(doc,ensure_ascii=False,separators=(',',':'))+'\n')


def audit(tiles,uvs,elem,maps,reference,stages):
    report = ink.audit_deai_textures(tiles,uvs=uvs,atlas={k:maps[k] for k in ink.CHANNELS})
    emission = maps['emissive']
    lit = emission.any(2)
    # Determine the permitted pixels from the element pigment independently.
    allowed = np.zeros((N,N),bool)
    for tone in swatches(elem):
        allowed |= (maps['albedo'][:,:,:3]==tone).all(2)
    assert np.array_equal(lit,allowed) and np.array_equal(lit,reference['emissive'].any(-1))
    assert np.array_equal(maps['albedo'][lit,:3],emission[lit])
    assert np.array_equal(maps['mer'],np.dstack((maps['metallic'],emission.max(2),maps['roughness'])))
    assert ink.pixel_defects(maps['mer'],'mer')==(0,0)
    frames = maps['emissive_anim'].reshape(FRAMES,N,N,3)
    assert np.array_equal(frames[0],emission)
    for f in frames:
        assert np.array_equal(f.any(-1),allowed)
        assert ink.pixel_defects(f,'emissive')==(0,0)
    diff = {}
    for k,pixels in maps.items():
        delta = pixels!=reference[k]
        changed = delta.any(2) if delta.ndim==3 else delta
        if k=='emissive_anim':
            changed = changed.reshape(FRAMES,N,N)
        diff[k] = int((changed&~allowed).sum())
        if k in ('metallic','roughness','height','normal'):
            assert not changed.any()
    assert not any(diff.values()),diff
    minimum,quiet,dark = 1.,0,0
    totals,regions = Counter(),Counter()
    for key,uv in uvs.items():
        area = region(uv)
        mask = allowed[area]
        if mask.any():
            zone = stages[area][0,0]
            regions[['cage','cheeks','knuckles','blade','tip'][zone]] += int(mask.sum())
            for frame in frames:
                assert ink.pixel_defects(frame[area],'emissive')==(0,0)
        assert ink.pixel_defects(maps['mer'][area],'mer')==(0,0)
        if mask.all():
            continue
        name = tiles[key].material.removesuffix('_'+elem)
        recipe = ink.RECIPES[name]
        rgb = maps['albedo'][area][~mask,:3]
        match = (rgb[:,None,:]==recipe.palette).all(2)
        assert match.any(1).all()
        tones = recipe.steps[match.argmax(1)]
        count = int((abs(tones-np.bincount(tones).argmax())<=1).sum())
        minimum = min(minimum,count/len(tones))
        quiet += count
        dark += len(tones)
        totals[name] += len(tones)
    assert minimum>=.55 and len(regions)==5
    leaks = int(np.count_nonzero(frames[:,~allowed]))
    assert leaks==0
    report.update(non_emissive_diff=diff,quiet_pct=round(100*quiet/dark,4),
                  min_face_quiet_pct=round(100*minimum,4),non_emissive_texels=dark,
                  quiet_texels=quiet,substrate=totals,emissive_texels=sum(regions.values()),
                  emission_by_region=regions,emission_leaks=leaks,animated_faces=sum(
                      bool(t.maps['emissive'].any()) for t in tiles.values()),
                  flipbook_checkers=0,flipbook_orphans=0,mer_checkers=0,mer_orphans=0)
    return report


def verify_embedded(path,doc,maps,stages):
    sc = fast.BBScene(path)
    for k in ('elements','groups','outliner','animations'):
        assert sc.bb[k]==doc[k],k
    for i,k in enumerate(('albedo','normal','height','mer')):
        data = sc.textures[i]['arr']
        assert np.array_equal(data[:,:,0] if k=='height' else data[:,:,:maps[k].shape[2]],maps[k])
    live = sc.textures[4]['arr'].reshape(FRAMES,N,N,4)
    mask = maps['emissive'].any(2)
    black = (stages>=0)&~mask
    assert (live[:,~mask,3]==255).all() and (live[:,mask,3]==32).all()
    assert (live[:,black,:3]==maps['albedo'][black,:3]).all()
    assert np.array_equal(live[:,mask,:3],maps['emissive_anim'].reshape(FRAMES,N,N,3)[:,mask])
    assert np.array_equal(sc.textures[7]['arr'][:,:,1],maps['emissive_anim'].max(2))


def motion_audit():
    source,scene = fast.BBScene(W1),fast.BBScene(MODEL)
    boundaries = {}
    for clip in scene.bb['animations']:
        name = clip['name']
        assert clip['snapping']==FPS and clip['length']==ENDS[name]/FPS
        for tr in clip['animators'].values():
            for k in tr['keyframes']:
                assert k['channel'] in ('position','rotation')
                assert abs(k['time']*FPS-round(k['time']*FPS))<1e-6
        boundaries[name] = [scene.collect_quads(name,t)[1] for t in (0,clip['length'])]
    def error(p,q):
        return float(np.linalg.norm(p-q,axis=1).max())
    joins = {f'{a} → {b}':error(boundaries[a][1],boundaries[b][0])
             for a,b in [(FOLD,FOLD),(FOLD,DRAW),(DRAW,OPEN),(OPEN,SURGE),
                         (SURGE,SURGE),(SURGE,CLOSE),(CLOSE,OPEN)]}
    drift = {label:error(boundaries[k][0],source.collect_quads(label,0)[1]) for
             k,label in [(FOLD,FOLD),(OPEN,'axe_mode'),(SURGE,'sword_mode')]}
    assert max(joins.values())==max(drift.values())==0
    for name in (OPEN,CLOSE,DRAW):
        for bone in ('middle_sleeve','two_hand_grip'):
            tracks = scene.clips[name][bone]
            assert set(tracks)=={'position'}
            v = np.array([fast.eval_channel(tracks['position'],f/FPS,ZERO) for f in range(ENDS[name]+1)])
            assert not v[:,[0,2]].any() and v[:,1].min()==0 and v[:,1].max()==5.75
    return dict(fps=FPS,frames=ENDS,joins_bb=joins,endpoint_drift_from_w1_bb=drift,
                max_join_bb=max(joins.values()),loop_error_bb=max(joins[FOLD+' → '+FOLD],
                joins[SURGE+' → '+SURGE]),shaft_travel_bb=11.5,fold_degrees=173,scale_channels=0)


def export():
    pigments()
    source = fast.BBScene(W1)
    doc = source.bb
    tiles,uvs,phases = assemble(source)
    rig(doc)
    reports = {}
    (ROOT/'Variants').mkdir(exist_ok=True)
    PRE.mkdir(exist_ok=True)
    for elem in GLOW:
        print('Painting',elem,flush=True)
        current = tint(tiles,elem)
        stages = save_atlas(current,uvs,phases,elem)
        maps = read_maps(directory(elem))
        if elem==PRIMARY:
            master = maps
        reports[elem] = audit(current,uvs,elem,maps,master,stages)
        embed(doc,elem,maps,stages)
        verify_embedded(variant(elem),doc,maps,stages)
        if elem==PRIMARY:
            shutil.copyfile(variant(elem),MODEL)
            for k in MAPS:
                shutil.copyfile(directory(elem)/(k+'.png'),TEX/(k+'.png'))
        print(elem, reports[elem]['quiet_pct'], reports[elem]['emission_by_region'],flush=True)
    assert all(e['type']=='cube' for e in doc['elements'])
    stats = dict(cubes=len(doc['elements']),bones=len(doc['groups']),meshes=0,
                 min_dimension_bb=round(min(b-a for e in doc['elements'] for a,b in zip(e['from'],e['to'])),6),
                 primary_element=PRIMARY,px_per_bb=PPU,pad_px=PAD,
                 emissive_animation=dict(fps=RATE,frames=FRAMES,zone_gains=PULSE.tolist()),
                 animation=motion_audit(),variants=reports,
                 max_non_emissive_pixel_diff=max(max(r['non_emissive_diff'].values()) for r in reports.values()))
    stats.update({k:v for k,v in reports[PRIMARY].items() if k!='materials'})
    save_json(PRE/'deai_metrics.json',stats)
    return stats


# Proofs --------------------------------------------------------------------
PAPER, INK, ACCENT = (233,232,226), '#1C2331', '#A13F23'
LIGHT, NOTE = '#F3EDE0', '#566173'


def font(size,kind='label'):
    primary,fallback = {'title':('Baskerville.ttc','DejaVuSerif.ttf'),
                        'label':('DIN Alternate Bold.ttf','DejaVuSans-Bold.ttf'),
                        'mono':('Menlo.ttc','DejaVuSansMono.ttf')}[kind]
    for face in (primary,fallback):
        try:
            return ImageFont.truetype(face,size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def caption(page,xy,value,size=34,kind='label',color=INK,anchor='lm'):
    ImageDraw.Draw(page).text(xy,value,fill=color,font=font(size,kind),anchor=anchor)


def board(size,title,right):
    w,h = size
    page = Image.new('RGB',size,PAPER)
    d = ImageDraw.Draw(page)
    d.rectangle((56,48,66,134),fill=ACCENT)
    caption(page,(97,85),'Wicked Regnum',88,'title')
    caption(page,(810,83),title,43)
    caption(page,(w-62,91),right,23,'mono',NOTE,'rm')
    d.line((56,177,w-56,177),fill=INK,width=3)
    return page


def field(size):
    w,h = size
    y,x = np.mgrid[0:h:4,0:w:4]
    u,v = x/w,y/h
    key = np.exp(-2.8*((u-.45)**2+(v-.36)**2))
    edge = np.exp(-5.8*((u-.87)**2+(v-.63)**2))
    value = [14,17,25]+key[...,None]*[96,108,124]+edge[...,None]*[27,18,11]
    value += np.exp(-9*((u-.76)**2+(v-.19)**2))[...,None]*[29,33,41]
    return Image.fromarray(value.astype(np.uint8)).resize(size,Image.Resampling.BICUBIC)


class Studio:
    def __init__(self,elem=PRIMARY):
        self.elem = elem
        self.scene = fast.BBScene(MODEL if elem==PRIMARY else variant(elem))
        self.maps = read_maps(directory(elem))
        self.parts = [self.scene.elements[k]['name'] for k in tree(self.scene.bb['outliner'])]
        self.core = self.parts.index('fire_blast_phial_igniter')

    def pose(self,clip,f,roll):
        qa,points = self.scene.collect_quads(clip,f/FPS)
        turn = rz(roll).T
        return [(q@turn,uv,t) for q,uv,t in qa],points@turn

    def proof(self,size,clip=OPEN,f=0,roll=0,eye=(0,0,1),margin=1.065,exposure=0,
              bloom=.25,channel=None):
        w,h = size
        quads,pts = self.pose(clip,f,roll)
        camera = pbr.camera(eye,quads,w,h,margin)
        mask,hits = pbr.raster(quads,camera,w,h)
        maps = self.maps.copy()
        if exposure is not None:
            maps['emissive'] = maps['emissive_anim'].reshape(FRAMES,N,N,3)[exposure%FRAMES]
        rgba = np.zeros((h,w,4),np.uint8)
        rgba[mask,3] = 255
        if channel:
            x,y = hits[:,3:5].astype(int).T
            raw = maps[channel][y,x]
            rgba[mask,:3] = raw[:,None] if raw.ndim==1 else raw[:,:3]
            return Image.fromarray(rgba),None
        lamp = pts.reshape(-1,8,3)[self.core].mean(0)+[0,.5,3.25]
        if self.elem!=PRIMARY:
            lamp = np.full(3,1.e5)  # The stock preview lamp is orange.
        view = camera[0][:,2]
        light,emission = pbr.shade(quads,hits,view,maps,lamp)
        # Expose the metal to a broad cool strip light at grazing incidence.
        x,y = hits[:,3:5].astype(int).T
        basis = hits[:,5:].reshape(-1,3,3)
        normal = pbr.unit(np.einsum('ni,nij->nj',maps['normal'][y,x]/127.5-1,basis))
        facing = pbr.dot(normal,view)
        metal = maps['metallic'][y,x,None]/255
        light += (.012+.13*metal)*(1-facing)**3 * [ .53,.72,1. ]
        light = light*1.18+.002
        upper = np.maximum(light-.66,0)
        linear = np.minimum(.66,light)+.34*upper/(.34+upper)
        rgba[mask,:3] = np.rint((1.055*linear**(1/2.4)-.055)*255).clip(0,255).astype(np.uint8)
        halo = None
        if bloom:
            glow = np.zeros((h,w,3),np.uint8)
            glow[mask] = np.uint8(255*emission)
            lightmap = Image.fromarray(glow)
            radius = max(2,max(size)/140)
            near = np.asarray(lightmap.filter(ImageFilter.GaussianBlur(radius*.48)))
            far = np.asarray(lightmap.filter(ImageFilter.GaussianBlur(radius*1.75)))
            halo = np.clip(bloom*(near.astype(float)+far*1.45),0,255).astype(np.uint8)
        return Image.fromarray(rgba),halo


def mount(page,xy,render,shadow=0):
    img,halo = render
    x,y = xy
    w,h = img.size
    if shadow:
        alpha = img.getchannel('A').filter(ImageFilter.GaussianBlur(shadow))
        page.paste((6,9,17),(x+shadow//2,y+shadow,x+w+shadow//2,y+h+shadow),
                   alpha.point(lambda a:int(.42*a)))
    page.paste(img,xy,img.getchannel('A'))
    if halo is not None:
        crop = np.asarray(page.crop((x,y,x+w,y+h))).astype(np.int16)
        page.paste(Image.fromarray(np.minimum(crop+halo,255).astype(np.uint8)),xy)


def hero(studio):
    page = field((2880,1800))
    render = studio.proof((2780,1670),SURGE,0,59,(-.27,.27,1),1.038,5,.47)
    mount(page,(50,60),render,29)
    caption(page,(122,1472),'24    /    GOGMA ARTIAN',31,'mono','#FDB77A')
    caption(page,(115,1574),'Wicked Regnum',119,'title',LIGHT)
    caption(page,(123,1680),'SWITCH AXE     /     FIRE BLAST',37,'label','#C9CFD6')
    page.save(PRE/'pbr_hero.png')


def showcase(s):
    page = board((3540,2510),'FORM STUDIES','24    /    SWITCH AXE     +     FIRE BLAST')
    d = ImageDraw.Draw(page)
    def panel(index,box,title,pose,f=0,angle=0,eye=(0,0,1),tick=0):
        x,y,w,h = box
        caption(page,(x+16,y+45),f'{index:02}',24,'mono',ACCENT)
        caption(page,(x+76,y+43),title,39)
        mount(page,(x,y+86),s.proof((w,h-90),pose,f,angle,eye,exposure=tick,bloom=.18))
    panel(1,(56,186,1682,972),'Axe    /    Broadside +Z',OPEN,angle=-64,tick=1)
    panel(2,(1802,186,1682,972),'Sword    /    Broadside +Z',SURGE,angle=64,tick=4)
    d.line((1770,210,1770,1140),fill='#ACACAC',width=2)
    d.line((56,1180,3484,1180),fill=INK,width=2)
    cuts = [56,678,1322,1940,2510,2770,3484]
    shots = [('Axe   3/4',OPEN,0,0,(-.79,.29,1),1),
             ('Sword   3/4',SURGE,0,0,(.76,.34,1),5),
             ('Mid-morph',OPEN,24,0,(0,0,1),2),
             ('Rear   −Z',OPEN,0,0,(0,0,-1),0),
             ('Spine',OPEN,0,0,(1,0,0),0),
             ('Sheathed   /   173°',FOLD,0,47,(.54,.25,-1),0)]
    for i,shot in enumerate(shots):
        if i:
            d.line((cuts[i],1210,cuts[i],2424),fill='#B5B5B5',width=2)
        panel(i+3,(cuts[i],1190,cuts[i+1]-cuts[i],1258),*shot)
    d.line((56,2456,3484,2456),fill=INK,width=2)
    page.save(PRE/'showcase_sheet.png')


def motion_strip(studio):
    page = board((3220,3490),'KINEMATICS','24 FPS    /    11.5 BB TRAVEL    /    173° FOLD')
    draw = ImageDraw.Draw(page)
    rows = [
        ('Draw',DRAW,[0,10,17,23,34,48],'Folded hold to extended axe'),
        ('Axe to sword',OPEN,[0,12,22,30,38,48],'Cage rotation, shaft retraction and blade lock'),
        ('Amped discharge',SURGE,[0,16,36,45,50,68],'Shutter opening, knuckle lift and recoil'),
        ('Sword to axe',CLOSE,[0,10,19,27,37,48],'Blade return and concentric extension')
    ]
    for r,(title,clip,times,legend) in enumerate(rows):
        y = 188+r*817
        caption(page,(65,y+44),title,39)
        caption(page,(3154,y+44),legend,24,'mono',NOTE,'rm')
        poses = [studio.pose(clip,f,0) for f in times]
        fixed = np.vstack([pts for _,pts in poses])
        for j,((quads,points),f) in enumerate(zip(poses,times)):
            spec = dict(res=[510,652],margin=1.052,view='south',ortho=True,t=f/FPS)
            # Cull away-facing quads before the fast previewer's opaque alpha scan.
            front = [q for q in quads if np.cross(q[0][1]-q[0][0],q[0][2]-q[0][0])[2]>1.e-8]
            panel = fast.rasterize_scene(studio.scene,front,points,spec,PAPER,fixed_pts=fixed)
            page.paste(panel,(65+j*515,y+88))
            caption(page,(320+j*515,y+774),f'F{f:02}    {f/FPS:.2f} s',23,'mono',ACCENT,'mm')
        draw.line((56,y+811,3164,y+811),fill='#A9A9AA',width=2)
    page.save(PRE/'morph_strip.png')


def variants_sheet():
    page = board((3020,3460),'ELEMENT STUDIES','FIVE FINISHES     /     ONE CHASSIS')
    d = ImageDraw.Draw(page)
    caption(page,(1020,228),'AXE   /   CAGE',30,'label',NOTE,'mm')
    caption(page,(2378,228),'SWORD   /   AMPED',30,'label',NOTE,'mm')
    for i,elem in enumerate(GLOW):
        y = 258+i*630
        s = Studio(elem)
        d.line((56,y,2964,y),fill='#ABADAC',width=2)
        for j,value in enumerate(swatches(elem)):
            a = 65+j*45
            d.rectangle((a,y+229,a+44,y+262),fill=tuple(value))
        caption(page,(65,y+306),elem.replace('_',' ').title(),40)
        caption(page,(66,y+356),f'{i+1:02}    /    '+('PRIMARY' if not i else 'VARIANT'),21,'mono',NOTE)
        for k,(pose,roll,phase) in enumerate([(OPEN,-70,1),(SURGE,70,4)]):
            mount(page,(386+1290*k,y+7),s.proof((1285,613),pose,0,roll,
                  margin=1.065,exposure=phase,bloom=.19))
        del s
    d.line((56,3408,2964,3408),fill=INK,width=2)
    page.save(PRE/'element_variants_sheet.png')


def channel_sheet(s):
    page = board((3060,2440),'MATERIAL STUDIES','4 PX / BB     +     2 PX GUTTERS')
    d = ImageDraw.Draw(page)
    # Sample raw maps at the visible texels of the same orthographic projection.
    quads,_ = s.pose(SURGE,0,68)
    size = (964,562)
    mask,hits = pbr.raster(quads,pbr.camera((0,0,1),quads,*size,1.074),*size)
    x,y = hits[:,3:5].astype(int).T
    for i,(k,title) in enumerate([('albedo','Albedo'),('normal','Normal   /   +Y'),
            ('height','Height'),('metallic','Metallic'),('roughness','Roughness'),
            ('emissive','Emission   /   RGB'),('mer','MER   /   Packed')]):
        row,col = divmod(i,3)
        left,top = 56+994*col, 200+row*709
        caption(page,(left,top+40),f'{i+1:02}',24,'mono',ACCENT)
        caption(page,(left+60,top+38),title,36)
        buf = np.full((size[1],size[0],3),[54,61,76],np.uint8)
        values = s.maps[k][y,x]
        buf[mask] = values[:,None] if values.ndim==1 else values[:,:3]
        page.paste(Image.fromarray(buf),(left,top+92))
    caption(page,(1052,1658),'08',24,'mono',ACCENT)
    caption(page,(1112,1656),'Phial to blade   /   8 exposures at 10 fps',36)
    frames = s.maps['emissive_anim'].reshape(FRAMES,N,N,3)
    for i,frame in enumerate(frames):
        col,row = i%4,i//4
        left,top = 1052+492*col,1710+row*284
        buf = np.full((size[1],size[0],3),[34,39,54],np.uint8)
        buf[mask] = frame[y,x]
        page.paste(Image.fromarray(buf).resize((480,278),Image.Resampling.LANCZOS),(left,top))
    d.line((56,2327,3004,2327),fill=INK,width=2)
    caption(page,(57,2381),f'{N} × {N}     /     {len(s.scene.elements)*6:,} INDIVIDUAL UV ISLANDS',
            26,'mono',NOTE)
    caption(page,(3003,2381),'MER     /     R  METALLIC      G  EMISSION      B  ROUGHNESS',
            26,'mono',NOTE,'rm')
    page.save(PRE/'pbr_channels_sheet.png')


def document(stats):
    def rel(path):
        return str(path.relative_to(ROOT))
    previews = ['pbr_hero','showcase_sheet','morph_strip','pbr_channels_sheet','element_variants_sheet']
    meta = dict(id='24',folder=ROOT.name,name_en='Wicked Regnum',name_zh='巨戟龙斩斧',
                monster='Gogmazios',weapon_class='Switch Axe',family='Wave_A_Gogmazios',
                version='v3',status='completed',stage='W2',w1_blind_audit_score=9.7,
                blind_audit_score=None,cubes=stats['cubes'],bones=stats['bones'],meshes=stats['meshes'],
                bbmodel=rel(MODEL),primary_element=PRIMARY,variant_elements=list(GLOW),
                variant_bbmodels=[rel(variant(e)) for e in GLOW],
                variant_texture_dirs=[rel(directory(e)) for e in GLOW],
                animations=list(ENDS),fps=FPS,animation_end_frames=ENDS,
                resolution=dict(width=N,height=N),px_per_bb=PPU,pad_px=PAD,
                texture_channels=list(ink.CHANNELS),packed_texture='Textures/mer.png',
                flipbook=dict(path='Textures/emissive_anim.png',frames=FRAMES,fps=RATE),
                audit='Preview/deai_metrics.json',previews=['Preview/'+n+'.png' for n in previews],
                source='Source/build_gogmazios_sa_v3.py',
                max_non_emissive_pixel_diff=stats['max_non_emissive_pixel_diff'])
    save_json(ROOT/'weapon.json',meta)
    links = []
    for elem,report in stats['variants'].items():
        diff = max(report['non_emissive_diff'].values())
        links.append(f'| [{elem}]({rel(variant(elem))}) | [Maps]({rel(directory(elem))}/) | {diff} |')
    finishes = '\n'.join(links)
    readme = f"""# 24 · Wicked Regnum / 巨戟龙斩斧

Monster Hunter Wilds TU4 · Gogma Artian Switch Axe · W2

[Open Fire Blast](Model/Gogmazios_SA.bbmodel) · [Forms](Preview/showcase_sheet.png) · [Motion](Preview/morph_strip.png) · [Materials](Preview/pbr_channels_sheet.png) · [Elements](Preview/element_variants_sheet.png) · [Measured results](Preview/deai_metrics.json)

![Wicked Regnum in sword mode](Preview/pbr_hero.png)

## Playback

Open the standalone Free project in Blockbench. Edit mode shows the axe. Select one clip at a time in Animate and enable animated textures for the phial pulse. The mechanical tracks run at 24 fps. The texture strip runs independently at 10 fps, so scrubbing a bone track alone does not select the texture exposure.

| Clip | Frames | Action |
|---|---:|---|
| `sheathed_folded` | 0–96 | The grip rests behind the blade at 173° throughout the breathing loop. |
| `unsheathe_axe` | 0–48 | The heel swings clear, the pin seats and the two sleeves extend in sequence. |
| `morph_axe_to_sword` | 0–48 | The rib cage turns through 67° and descends to the guard. Two 5.75 BB strokes retract the shaft. The bit passes its stop at F35 and settles by F44. |
| `sword_amped_surge` | 0–96 | The shutters draw back. The talon, knuckle and wrist lift in order around the F45 discharge. The blade recoils and returns to the sword lock. |
| `morph_sword_to_axe` | 0–48 | The carriage lifts first, the cleaver nests and the grip extends back to the axe pose. |

The first and fourth clips loop. The last clip ends in the extended axe pose and joins the forward morph. The draw starts folded. The shaft travels 11.5 BB by translation alone. No track uses scale or detached particles.

## Surface

The [accepted W1 silhouette](Preview/w1_silhouette_sheet.png) scored 9.7/10. The build retains all {stats['cubes']} cubes and {stats['bones']} bones. The long cold-steel folds follow the blade edge, with polished ridges against indigo plates, black oil-iron ribs, worn gold fasteners and diagonal leather wraps. The fracture drawing crosses the extended blade and knuckle joints. Each section carries its own pixels through the fold.

The {N} × {N} atlas has {stats['faces']:,} separate face rectangles at {PPU} px/BB rounded to whole pixels, with {PAD} px of edge extension on each side. Albedo and emission use sRGB. The other maps contain +Y tangent normals, height, roughness and metallic data. MER stores metallic in red, emission strength in green and roughness in blue. Both material groups are embedded.

The external emission strip stacks eight RGB frames vertically. The animated Blockbench material keeps its unlit substrate opaque and uses fullbright alpha 32 only on the glowing cuts. Light peaks first at the diamond core and then at the cheeks, knuckles, blade and tip. Five pulse cycles fit one four-second surge loop.

## Gogma Artian elements

The primary file and root texture folder use Fire Blast. Dragon Violet follows the violet and pink energy in the supplied gameplay views. Every element uses the same physical maps, hierarchy, keyframes and UV layout.

| Standalone project | Textures | Changed non-emissive pixels |
|---|---|---:|
{finishes}

## Verification

The exported maps measure {stats['quiet_pct']:.4f}% quiet coverage over non-emissive face pixels and {stats['min_face_quiet_pct']:.4f}% on the least quiet face. The audit found zero checkerboards, orphan pixels, overlaps or emission leaks. All UV determinants are positive. The variant comparison includes padding and all eight exposures. Replaying the saved files through the supplied Python tools measured 0.0 BB endpoint drift from the approved poses and 0.0 BB join and loop error.

Run `/usr/bin/python3 Source/build_gogmazios_sa_v3.py` from this folder with NumPy and Pillow. The builder reads the W1 model and the supplied modules in `_inputs/`. Use `--export` for models, maps, metrics and documentation or `--preview` to rerender the five sheets from existing exports. All proofs use the supplied Python renderers. Native Blockbench playback and a W2 blind review have not been verified.
"""
    (ROOT/'README.md').write_text(readme,encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--export',action='store_true',help='Build and check the asset pack only')
    group.add_argument('--preview',action='store_true',help='Render the existing asset pack only')
    args = parser.parse_args()
    if not args.preview:
        document(export())
    if not args.export:
        studio = Studio()
        for job in (hero,showcase,channel_sheet,motion_strip):
            print('Rendering',job.__name__,flush=True)
            job(studio)
        variants_sheet()


if __name__=='__main__':
    main()
