#!/usr/bin/python3
"""Eternal Cusp / W1. Run with /usr/bin/python3 Source/build_gogmazios_db_w1.py
Requires NumPy, Pillow and the supplied _inputs/preview_bbmodel_fast.py.
Two static Blockbench poses. For the orthographic studies both grips are upright.
"""
import base64
import io
import json
import math
import sys
import uuid
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / 'Model/Gogmazios_DB_W1.bbmodel'
SHEET = ROOT / 'Preview/w1_silhouette_sheet.png'
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / '_inputs'))
from preview_bbmodel_fast import BBScene, matrix_zyx as rotate, build_camera_basis

PALETTE = dict(oiled_iron='#25282f', abyss_indigo='#1f2b44',
               cold_dark_steel='#4b535e', tarnished_gold='#8b7040',
               charred_leather='#2c2522', furnace_ember='#c8421b')
IRON, BLUE, STEEL, GOLD, HIDE, COAL = PALETTE
SIDES = ['north', 'south', 'east', 'west', 'up', 'down']
V = np.asarray
ZERO = (0, 0, 0)
COMBAT, CARRY = 'dual_wield_combat', 'sheathed_back'


def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'eternal_cusp/w1/' + key))


def floats(p):
    return V(p, dtype=float).round(6).tolist()


def clay():
    # Six solid 16-pixel swatches. Inset UVs keep the seams away from filtering.
    im = Image.new('RGB', (48, 32))
    for i, color in enumerate(PALETTE.values()):
        x, y = (i % 3) * 16, (i // 3) * 16
        im.paste(color, (x, y, x + 16, y + 16))
    data = io.BytesIO()
    im.save(data, format='PNG')
    return dict(uuid=uid('clay'), id='0', name='Gogmazios_W1_clay.png',
                internal=True, mode='bitmap', render_mode='default',
                uv_width=48, uv_height=32, width=48, height=32,
                source='data:image/png;base64,' + base64.b64encode(data.getvalue()).decode())


def face(color):
    i = list(PALETTE).index(color)
    x, y = i % 3 * 16, i // 3 * 16
    return dict(uv=[x + 3, y + 3, x + 13, y + 13], texture=0)


def group(model, name, origin):
    model['groups'].append(dict(uuid=uid(name), name=name, origin=floats(origin),
                                rotation=list(ZERO), export=True, visibility=True,
                                isOpen=False, color=0))
    return dict(uuid=uid(name), children=[])


class Blade:
    def __init__(self, model, label, hand, grip):
        self.model = model
        self.label = label
        self.name = 'blade_' + hand + '_root'
        self.grip = V(grip)
        self.node = group(model, self.name, self.grip)
        model['outliner'].append(self.node)
        self.hangers = []
        self.count = 0

    def part(self, name, pivot=ZERO):
        self.part_name = self.label + '_' + name
        self.branch = group(self.model, self.part_name, self.grip + pivot)
        self.node['children'].append(self.branch)

    def box(self, name, p, size, color, r=ZERO, facets=None):
        c, h = self.grip + p, V(size) / 2.
        self.count += 1
        key = self.part_name + '_' + name + '_%03d' % self.count
        faces = {s: face((facets or {}).get(s, color)) for s in SIDES}
        cube = {'uuid': uid(key), 'type': 'cube', 'name': key, 'box_uv': False,
                'autouv': 0, 'color': list(PALETTE).index(color), 'origin': floats(c),
                'from': floats(c - h), 'to': floats(c + h), 'rotation': floats(r),
                'faces': faces, 'visibility': True, 'export': True, 'inflate': 0}
        self.model['elements'].append(cube)
        self.branch['children'].append(cube['uuid'])

    def bar(self, name, a, b, w, depth, color, lap=.16, facets=None):
        # Orient local Y along an arbitrary 3D chord. Lap both ends into the seats.
        a, b = V(a), V(b)
        x, y, z = b - a
        length = np.linalg.norm(b - a)
        rot = (math.degrees(math.asin(z / length)), 0, math.degrees(math.atan2(-x, y)))
        self.box(name, (a + b) / 2, (w, length + 2 * lap, depth), color, rot, facets)

    def path(self, name, nodes, widths, depths, color, lap=.19, **kw):
        for a, b, w, d in zip(nodes, nodes[1:], widths, depths):
            self.bar(name, a, b, w, d, color, lap, **kw)

    def fang(self, name, a, b, thick, depth=None, long=False, coat=IRON):
        # Swaged shoulders overlap the shaft, which narrows to a square cutting point.
        a, b = V(a), V(b)
        depth = depth or thick
        stages = [(0, .32, 1), (.25, .59, .73), (.51, .81, .44), (.74, 1, .19)]
        if not long:
            stages = [(0, .43, 1), (.34, .75, .66), (.64, 1, .31)]
        for start, end, k in stages:
            self.bar(name, a + (b - a)*start, a + (b - a)*end, max(.31, thick*k),
                     max(.31, depth*k), coat, .055, {'west': STEEL, 'up': STEEL})

    def chain(self, name, p, links, lean):
        # Hollow, interlocked square eyes. Turn the next eye through the first.
        self.part(name, p)
        self.hangers.append((self.part_name, lean))
        for i in range(links):
            rot = (0, (17 if i % 2 == 0 else -64) + (i % 3) * 5, 0)
            centre = V(p) + [0, -.89 - i * 1.36, 0]
            for side in (-1, 1):
                def local(x, y):
                    return centre + rotate(*rot) @ [x, y, 0]
                self.box('eye_%d_rail' % (i+1), local(side*.47, 0),
                         (.335, 1.55, .36), IRON, rot, {'west': STEEL})
                self.box('eye_%d_bow' % (i+1), local(0, side*.705),
                         (1.17, .36, .39), STEEL if i == 0 else IRON, rot, {'up': STEEL})


def hilt(b):
    b.part('charred_wrap')
    b.box('tang', (0, -.08, 0), (1.14, 7.9, 1.16), IRON)
    b.box('rawhide', (0, 0, 0), (1.29, 6, 1.31), HIDE)
    for i, slope in enumerate((10, 10, 10, 10, -11, -11, -11, -11)):
        b.box('binding', (0, (i-3.5)*.687, 0), (1.47, .59, 1.48), HIDE, (0, 0, slope),
              {'down': IRON})
    for s in (-1, 1):
        b.box('ferrule', (0, s*2.93, 0), (1.79, .68, 1.7), IRON)
        b.box('lip', (0, s*2.71, 0), (1.87, .31, 1.77), GOLD)
        b.box('cuff', (0, s*3.25, 0), (2.03, .41, 1.94), STEEL)
    b.part('talon_pommel', (0, -3.5, 0))
    b.box('poll', (0, -3.85, 0), (2.26, 1.14, 2.21), IRON, (0, 0, -8))
    b.box('rivet', (0, -3.9, 0), (.77, .77, 2.52), GOLD, (0, 0, 45))
    d = 1 if b.label == 'A' else -1
    b.fang('goad', (-.18*d, -4.05, 0), (-.87*d, -6.62, 0), 1.52, 1.64)
    b.fang('claw', (.61*d, -3.98, 0), (1.5*d, -5.61, 0), .93, 1.22)
    b.part('crossguard', (0, 3.6, 0))
    b.box('quillon', (0, 3.85, 0), (6.58, 1.17, 2.39), IRON, (0, 0, 4*d))
    b.box('socket', (0, 4.32, 0), (3.56, 1.52, 2.77), BLUE)
    b.box('pin', (0, 4.3, 0), (1.34, 1.34, 3.17), IRON, (0, 0, 45))
    b.box('head', (0, 4.3, 0), (.83, .83, 3.51), GOLD, (0, 0, 45))
    b.box('shackle', (-3.42*d, 3.39, 0), (1.52, 1.42, 1.71), IRON, (0, 0, 17*d))
    b.box('hinge', (-3.65*d, 3.27, 0), (.87, .87, 2.67), STEEL, (0, 0, 45))
    b.fang('quillon_thorn', (-2.84*d, 3.94, 0), (-4.68*d, 5.92, -.42), 1.14, 1.54)
    b.chain('shackle_chain', (-3.7*d, 3.16, 1.17), 6 if d == 1 else 4, -5*d)


def cleaver(b):
    hilt(b)
    box, bar = b.box, b.bar
    b.part('flared_billet')
    # The top planes run downhill from the high heel to the blue cutting edge.
    box('web', (0, 13.7, 0), (4.55, 18.7, 1.96), IRON)
    bar('heel', (-1.24, 5.19, 0), (-2.48, 21.85, 0), 1.81, 2.05, STEEL)
    bar('back', (-1.92, 6.15, 0), (-3.17, 21.34, 0), .81, 1.27, IRON)
    bar('belly', (1.06, 5.12, 0), (3.72, 22.32, 0), 2.68, 1.83, BLUE)
    box('broad', (.27, 19.88, 0), (6.65, 6.88, 2.07), IRON, (0, 0, -6))
    box('crown', (.02, 22.97, 0), (9.92, 3.87, 2.04), IRON, (0, 0, -14))
    box('clip', (-.07, 24.75, 0), (11.66, 1.61, 1.54), STEEL, (0, 0, -14))
    box('chisel', (-.23, 25.55, 0), (12.13, .65, .75), STEEL, (0, 0, -14))
    bar('spur', (-2.09, 17.19, 0), (-5.09, 25.6, 0), 2.27, 1.8, IRON)
    bar('rake', (-3.07, 18.61, 0), (-5.94, 26.76, 0), .74, 1.01, STEEL)
    bar('shoulder', (-1.91, 16.01, 0), (-3.28, 22.99, 0), 1.94, 2.17, STEEL)
    bar('neck', (-1.21, 4.23, 0), (-2.65, 7.27, 0), .86, 1.76, IRON)
    # Swept edge and basket share the same load-bearing blue ridge.
    b.part('abyss_fin')
    edge = [(4.87, 23.74, 0), (3.95, 21.15, 0), (3.11, 15.74, 0),
            (2.81, 9.14, 0), (3.78, 4.2, 0), (4.92, .65, 0),
            (4.98, -2.83, 0), (4.13, -5.25, 0), (3.39, -6.77, 0)]
    b.path('continuous_fin', edge, [2.44, 2.83, 2.81, 2.62, 2.18, 1.79, 1.18, .57],
           [1.82, 2.06, 2.21, 2.25, 2.02, 1.76, 1.16, .63], BLUE, .21)
    margin = [(6.04, 24.19, 0), (5.25, 21.35, 0), (4.49, 15.69, 0), (4.18, 9.17, 0),
              (5.04, 4.44, 0), (5.96, .47, 0), (5.77, -2.94, 0),
              (4.46, -5.74, 0), (3.41, -7.07, 0)]
    b.path('honed_lip', margin, [.77,.76,.68,.71,.63,.55,.48,.31],
           [.7,.83,.88,.85,.79,.69,.57,.35], BLUE, .13, facets={'east': STEEL})
    bar('crest', (4.09,21.34,0), (5.43,23.96,0), 1.12,1.42,BLUE,.11)
    b.part('knuckle_bow')
    b.path('basket', [(.74,-3.7,0), (2.77,-3.2,0), (4.33,-1.82,0), (4.26,1.34,0), (3.06,3.87,0)],
           [1.06, 1.26, 1.17, 1.54], [1.82, 1.83, 1.93, 2.19], IRON)
    box('bridge', (2.95, 4.38, 0), (2.24, 1.46, 2.47), BLUE, (0, 0, 24))
    box('talon_bolt', (3.92, -2.07, 0), (.76, .76, 2.18), STEEL, (0, 0, 45))
    # A blank sunken plaque with two mitred ends. The frame stands proud of its bed.
    for s, side in ((1,'obverse'), (-1,'reverse')):
        b.part('chape_' + side)
        def ribbon(name, a, z, width, thick, mat, end, lap=.1):
            bar(name, (*a, s*z), (*end, s*z), width, thick, mat, lap)
        box('cheek', (-.19, 14.18, s*1.01), (4.59, 16.51, .47), STEEL, (0,0,3))
        box('temple', (-.64, 21.66, s*1.08), (7.21, 4.8, .52), IRON, (0, 0, -14))
        box('tablet_bed', (-.38, 14.13, s*1.23), (3.43, 14.34, .33), IRON, (0,0,3))
        box('lancet', (-.68, 21.06, s*1.23), (2.57, 2.57, .34), IRON, (0,0,45))
        box('foot', (-.03, 7.22, s*1.23), (2.41, 2.41, .34), IRON, (0,0,45))
        frame = [(-.03, 5.39), (-1.44, 7.25), (-2.74, 20.54), (-.95, 22.79),
                 (1.28, 20.71), (1.37, 7.25), (-.03, 5.39)]
        for i, (a, c) in enumerate(zip(frame, frame[1:])):
            ribbon('bezel', a, 1.42 + i*.012, [.45,.54,.51,.51,.45,.43][i],
                   .47, STEEL, c)
        # The broad crosspiece sits down in the armour. Leave the tablet unlettered.
        ribbon('crown_band', (-4.69, 24.81), 1.28, 1.42, .63, IRON, (4.11, 22.65))
        ribbon('fillet', (-4.69, 24.7), 1.54, .42, .42, GOLD, (3.74, 22.62))
        box('lozenge', (-1.76, 23.96, s*1.7), (1.65, 1.65, .63), GOLD, (0,0,31))
        box('nail', (-1.76, 23.96, s*2.04), (.84, .84, .35), IRON, (0,0,31))
        ribbon('spur', (-1.89, 24.55), 1.63, .83, .49, GOLD, (-2.27, 25.62))
        ribbon('spur', (-1.29, 23.4), 1.64, .71, .47, GOLD, (-.85, 21.88))
        ribbon('spur_point', (-1.04, 22.37), 1.62, .37, .41, GOLD, (-.47, 20.91))
        ribbon('throat', (-1.61, 6.12), 1.23, .86, .67, IRON, (-2.93, 10.15))
        ribbon('latch', (-2.84, 18.32), 1.31, 1.41, .76, IRON, (-4.62, 24.25))
        ribbon('tine', (-4.39,24.33), 1.63, .61, .44, GOLD, (-3.98,22.43))
        ribbon('tine', (-4.08,22.78), 1.62, .31, .4, GOLD, (-3.77,21.43))
        # Bevel the raised back toward the recess, catching light on both cheeks.
        box('cant', (-2.51, 13.71, 1.27*s), (.76, 13.86, .58), IRON, (0, -31*s, 5.5))
        ribbon('lock', (-2.58,17.88), 1.69, .42, .44, GOLD, (-2.71,19.94))
        box('lock_bar', (-2.65, 18.9, 1.81*s), (.89, .89, .44), GOLD, (0,0,34))
        # A broad indigo armour sweep cuts across the cheek and turns into the bow.
        ridge = [(4.27,23.41), (2.42,19.5), (1.94,14.07), (1.72,9.55),
                 (2.75,5.52), (4.02,2.89), (5.09,-.66), (4.82,-3.34)]
        for i, (a, c) in enumerate(zip(ridge,ridge[1:])):
            ribbon('raised_fin', a, [1,1.13,1.16,1.22,1.22,1.01,.81][i],
                   [1.54,1.59,1.52,1.72,1.46,1.19,.78][i], [.82,.96,1.01,1.08,1,.86,.72][i],
                   BLUE, c,.16)
        ribbon('fin_keel', (3.26, 18.72), 1.36, .82, .81, BLUE, (4.78, 22.41))
        ribbon('fin_keel', (2.97, 4.8), 1.37, .78, .8, BLUE, (3.91, 2.13))
        ribbon('guard_bevel', (1.03, 5.26), 1.41, 1.09, .79, BLUE, (2.05, 8.95))
        ribbon('guard_bevel', (1.79, 7.73), 1.55, .67, .69, BLUE, (1.95, 11.19))
        box('guard_stud', (3.24, 4.34, s*1.74), (.66, .66, .36), GOLD, (0,0,45))


def falchion(b):
    hilt(b)
    box, bar, fang = b.box, b.bar, b.fang
    b.part('gauntlet')
    b.path('hand_bow', [(-1,-3.76,0), (-3.06,-3.16,0), (-4.04,-1.53,0),
                        (-3.94,1.86,0), (-2.69,4.15,0)],
           [1.17,1.09,1.13,1.48], [1.8,1.86,1.98,2.1], IRON)
    box('guard_plate', (-4, .35, 0), (1.36, 2.49, 2.26), BLUE, (0,0,-6))
    box('guard_pin', (-4,.35,0), (.8,.8,2.65), STEEL, (0,0,39))
    fang('spur', (-4.16,1.41,0), (-5.69,2.75,0), .84, 1.31)
    b.part('crooked_keel')
    spine = [(-.84,4.46,0), (-3.1,6.36,0), (-4.78,10.18,0), (-5.57,14.37,0),
             (-5.25,18.35,0), (-4.19,21.39,0), (-1.79,23.49,0),
             (1.64,24.92,0), (4.98,24.11,0), (7.12,21.79,0),
             (7.53,19.04,0), (6.82,16.76,0)]
    b.path('outer_crook', spine, [2.64,2.14,2,2.14,2.68,3.02,3.16,3.13,2.61,1.87,.97],
           [3.17,3.3,3.58,3.91,4.16,3.86,3.74,3.56,2.74,1.86,.91], IRON,.32)
    b.part('falchion_hook')
    b.path('inner_cusp', [(-4.29,18.56,0),(-2.42,21.75,0),(-.63,22.55,0),
                          (1.64,23.48,0),(4.34,22.96,0),(6.21,21.44,0),(6.82,18.83,0),
                          (6.42,16.87,0),(5.35,15.34,0)],
           [1.63,1.56,1.51,1.43,1.37,1.05,.74,.37], [2.8,2.53,2.21,1.84,1.49,1.15,.82,.49], STEEL,.18)
    b.path('bit', [(-2.35,24.74,0), (1.64,26.48,0), (5.74,25.39,0),
                   (8.32,22.31,0), (8.52,18.87,0), (7.19,16.35,0), (5.36,15.24,0)],
           [.86,.94,.85,.61,.54,.31], [1.62,1.43,1.15,.85,.68,.4], STEEL,.22)
    bar('hook_stock', (7.72,19.86,0), (7.03,16.65,0), 1.32, 1.12, IRON,.14)
    bar('hook_point', (7.09,16.87,0), (5.62,15.47,0), .65, .62, IRON,.21)
    fang('barb', (5.07,23.1,0), (4.08,20.83,0), 1.29, 1.54)
    for s in (1,-1):
        b.path('hood', [(-4.78,19.69,s*1.86), (-3.13,22.61,s*1.67),
                        (1.52,24.92,s*1.69), (4.94,24.05,s*1.61), (7.08,21.91,s*1.26),
                        (7.62,19.3,s*.87)],
               [1.56,1.63,1.66,1.31,.81], [.91,.91,.92,.75,.69], BLUE)
        bar('clamp', (-3.4,21.67,s*2.09), (-4.81,22.72,s*2.09), .93,.79,IRON)
        box('peg', (-3.85,22.04,s*2.54), (.63,.63,.36), GOLD, (0,0,34))
    # The core sits behind the straps. Overlapping stone facets mask the red beds
    # except where their sheared edges split apart.
    b.part('tar_stone')
    box('heart', (-1.21,12.35,0), (3.68,10.62,2.95), IRON, (0,0,9))
    box('heel', (-.81,7.38,0), (3.38,4.22,2.46), IRON, (0,0,-18))
    box('cinder', (-2.23,16.77,0), (3.1,4.45,2.69), IRON, (0,0,-16))
    box('fault', (-2.38, 14.76, 0), (3.71,6.63,3.45), COAL, (0,0,11))
    box('fault', (-1.01, 10.07, 0), (3.99,6.7,3.33), COAL, (0,0,17))
    box('fault', (-.36, 7.14, 0), (2.26,3.21,2.64), COAL, (0,0,27))
    box('shard', (-4.08,15.76,0), (.88,4.2,3.02), IRON, (0,0,9))
    box('shard', (-3.45,12.28,0), (.87,4.81,3.06), IRON, (0,0,12))
    box('shard', (1.31,8.12,0), (.85,3.49,3.14), IRON, (0,0,23))
    box('scarp', (-3.45,14.37,0), (1.08,6.31,3.63), IRON, (0,0,7))
    box('scarp', (-2.58,9.95,0), (1.17,5.6,3.51), IRON, (0,0,19))
    box('scarp', (-.08,14.26,0), (1.17,5.57,3.62), IRON, (0,0,19))
    box('scarp', (.86,9.27,0), (.95,5.66,3.46), IRON, (0,0,7))
    box('base', (-.18,6.33,0), (3.39,2.52,3.2), IRON, (0,0,24))
    for s in (1,-1):
        for i, (x,y,w,h,z,t,r) in enumerate([
            (-1.91,17.76,2.94,2.06,1.78,.91,-21),(-3.14,15.53,1.31,3.22,1.96,.79,-14),
            (-.98,15.35,.99,1.77,1.92,.82,29),(-2.61,13.28,1.23,.98,1.93,.86,-24),
            (-.34,12.57,1.32,2.43,1.91,.96,29),(-2.55,11.24,1.28,2.77,1.89,.91,18),
            (-.62,9.81,.95,1.29,1.91,.83,-17),(.49,8.49,1.09,2.28,1.69,.84,10),
            (-1.65,8.07,1.17,1.21,1.81,.71,-23),(-.51,6.56,1.94,1.31,1.69,.69,33)]):
            box('pitch', (x,y,z*s), (w,h,t), IRON, ((i%3-1)*s*10,s*12,r if s>0 else r+9))
    # Concave right jaw, split away from the bill. Each rib turns in depth
    # before running down diagonally to the other jaw, as in the pair closeup.
    b.part('inner_jaw')
    b.path('mandible', [(.91,4.52,0), (2.26,6.23,0), (2.98,9.08,0),
                        (2.48,12.61,0), (.89,15.43,0), (.21,18.09,0)],
           [1.36,1.32,1.21,1.11,1.02], [2.73,2.82,3.16,2.84,2.56], IRON)
    fang('return_tooth', (2.43,12.38,0), (5.76,13.53,0), 1.19,1.56)
    fang('catch', (2.97,9.18,0), (5.89,10.91,0), 1.09,1.26)
    fang('catch', (2.24,6.35,0), (4.39,7.32,0), .93,1.09)
    rib_stations = [((-3.96,8.24), (-2.74,8.35), (1.14,5.89), (2.21,6.18), 2.45,.89),
                    ((-5.21,12.64), (-3.68,12.58), (1.9,8.92), (2.93,9.16), 2.88,1.04),
                    ((-5.56,16.75), (-3.69,16.1), (1.48,12.31), (2.46,12.55), 3.08,1.13)]
    for i, (a,c,d,e,z,w) in enumerate(rib_stations):
        b.part('rib_%02d'%(i+1), (*a,0))
        for s in (1,-1):
            b.path('hoop', [(*a,s*1.24), (*c,s*z), (*d,s*(z-.19)), (*e,s*1.19)],
                   [w*1.31,w,w*1.2], [1.09,.83,1.05], IRON,.24,facets={'east': STEEL})
            box('stud', (*c,s*(z+.4)), (.61,.61,.53), STEEL, (0,0,15-i*8))
            box('stud', (*d,s*(z+.21)), (.58,.58,.48), STEEL, (0,0,36))
        box('knuckle', (*a,0), (1.77,1.83,4.32+i*.29), IRON, (0,0,24-i*12))
        box('knuckle', (*e,0), (1.28,1.39,3.45), STEEL, (0,0,19))
    b.part('transverse_axe', (-4.8,18.91,0))
    # Heavy transverse yoke, with a short flaring axe on the open side.
    box('haft', (-2.78,18.58,0), (9.28,1.74,3.77), IRON, (0,0,-7))
    box('socket', (-5.23,18.97,0), (2.72,2.75,5.29), IRON, (0,0,-7))
    box('axe_neck', (1.67,17.87,0), (1.91,2.04,2.96), IRON, (0,0,-7))
    box('axe_flare', (2.57,17.89,0), (1.39,3.22,2.44), IRON, (0,0,4))
    box('axe_edge', (3.26,17.91,0), (.85,4.18,1.04), STEEL, (0,0,7))
    for s in (-1,1):
        bar('brace', (-5.32,19.26,s*2.53), (1.44,18.42,s*2.14), 1.52,.93,IRON)
        bar('binding', (-.47,17.17,s*2.27), (-.16,19.77,s*2.31), .99,.87, STEEL)
        box('lock', (-.24,18.31,2.81*s), (.65,.65,.39), GOLD, (0,0,38))
        box('boss', (-5.29,19.16,2.87*s), (1.94,1.94,.88), STEEL, (0,0,38))
        fang('axle', (-5.33,19.16,2.91*s), (-6.83,21.41,6.41*s), 1.47,1.44)
        fang('side_tine', (-5.41,12.7,1.94*s), (-7.34,13.02,4.97*s), 1.12,1.16)
    b.part('impalers')
    for a, c, w, d in [
        ((-6.6,19.07,0), (-13.63,19.95,0), 2.04,2.2),
        ((-4.29,21.91,0), (-10.78,28.12,.45), 2.03,2.41),
        ((-1.96,23.62,0), (-2.55,30.31,.32), 1.61,1.83),
        ((-5.66,16.63,0), (-11.79,15.71,-.39), 1.62,1.96),
        ((-5.34,12.36,0), (-12.13,8.87,.84), 1.51,1.82),
        ((-3.96,8.19,0), (-8.23,5.06,-.71), 1.34,1.63)]:
        fang('pike', a,c,w,d,True)
    for s in (-1,1):
        bar('axe_buttress', (1.34,18.67,1.7*s), (2.88,19.11,1.21*s), .87,.74,IRON)
        bar('axe_buttress', (1.35,17.61,1.68*s), (2.98,16.71,1.18*s), .86,.71,IRON)
    box('heel_band', (-6.94,19.29,0), (.77,2.62,3.11), STEEL, (0,0,-7))


def make_pose(blades, name, offsets):
    anim = dict(uuid=uid(name), name=name, loop='hold', override=True, length=0.0,
                snapping=1, selected=False, animators={})

    def track(bone, **values):
        keys = [dict(uuid=uid(name+'/'+bone+'/'+k), channel=k, time=0, interpolation='linear',
                     data_points=[dict(zip('xyz', map(str, floats(v))))]) for k,v in values.items()]
        anim['animators'][uid(bone)] = dict(type='bone', name=bone, keyframes=keys)

    for blade, (p,angle) in zip(blades,offsets):
        track(blade.name, position=V(p) - blade.grip, rotation=(0,0,angle))
        for bone, lean in blade.hangers:
            track(bone, rotation=(0,0,(lean if name == COMBAT else -1.33*lean)-angle))
    return anim


def build():
    model = dict(meta=dict(format_version='5.0', model_format='free', box_uv=False),
                 name='Gogmazios_DB_W1', model_identifier='gogmazios_db_w1',
                 resolution=dict(width=48, height=32), elements=[], groups=[], outliner=[],
                 textures=[clay()], animations=[])
    left = Blade(model,'B','left',(-9, 0, 0))
    right = Blade(model,'A','right',(8, 0, 0))
    falchion(left)
    cleaver(right)
    pair = (left,right)
    model['animations'] = [
        make_pose(pair,COMBAT,[((-6.8, .3, 1.2), 12), ((6.8, -.3, -1.2), -14)]),
        make_pose(pair,CARRY,[((-7.12, 14.4, 3.5), -135), ((7.35, 18.4, -3.5), 135)])]
    MODEL.parent.mkdir(exist_ok=True)
    MODEL.write_text(json.dumps(model,separators=(',',':')),encoding='utf-8')
    scene = BBScene(MODEL)
    size = min(min(V(c['to']) - c['from']) for c in scene.elements.values())
    print(f'A {right.count} / B {left.count} / {len(scene.elements)} cubes / '
          f'{len(scene.bb["elements"])-len(scene.elements)} meshes / min {size:.4f} BB')
    return scene

# Orthographic clay proof from the saved file. No material maps, geometry
# overlays or screen-space glow. Cavity shade is confined to the presentation.
def read_blade(scene, arm, pose):
    tree = scene.bb['outliner']
    scene.bb['outliner'] = [n for n in tree if scene.groups[n['uuid']]['name'] == 'blade_'+arm+'_root']
    quads, points = scene.collect_quads(pose)
    scene.bb['outliner'] = tree
    return quads, points


def clay_view(scene, size, arms=('left','right'), pose=None, eye=(0,0,1), roll=0,
              gap=1.4, bg=(215,214,209), zoom=.95, aa=1):
    w,h = [round(n*aa) for n in size]
    basis = rotate(0,0,roll) @ V(build_camera_basis(V(eye, float)))
    basis[1] *= -1
    projected = []
    for arm in arms:
        qs, pts = read_blade(scene,arm,pose)
        p = V([q[0] for q in qs]) @ basis.T
        projected.append([p,qs])
    if not pose and len(arms)==2:
        # Separate the two X silhouettes in screen space, keep identical scale.
        projected.sort(key=lambda q:q[0][...,0].mean())
        for i,(p,_) in enumerate(projected):
            p[:,:,0] += (gap/2 - p[:,:,0].min()) if i else (-gap/2 - p[:,:,0].max())
    points = np.vstack([v.reshape(-1,3) for v,_ in projected])
    cent = (points.max(0) + points.min(0)) / 2
    scale = zoom * min(w/np.ptp(points[:,0]), h/np.ptp(points[:,1]))
    atlas = scene.textures[0]['arr']
    positions, finishes, normals = [], [], []
    for p,qs in projected:
        normals0 = np.cross(p[:,3]-p[:,0], p[:,1]-p[:,0])
        normals0 /= np.linalg.norm(normals0,axis=1)[:,None]
        for i in np.nonzero(normals0[:,2] > 1.e-6)[0]:
            u,v = qs[i][1][0]
            finishes.append(atlas[int(v),int(u),:3])
            positions.append((p[i]-cent)*scale + [w/2,h/2,0])
            normals.append(normals0[i])
    normals = V(normals, np.float32)
    finishes = V(finishes, np.float32)
    # Broad, cool sky and a warm high key make recesses legible in dark clay.
    def light(direction):
        return np.maximum(0,normals @ (V(direction)/np.linalg.norm(direction)))[:,None]
    key = light((-.62,-.87,.48))
    rim = light((.85,-.51,-.42))
    up = light((0,-1,.17))
    front = light((.29,.04,1))
    gain = .49 + .72*key + .49*rim + .38*front + .16*up
    lit = finishes*gain + (key**3)*[24,23,20] + (rim**2)*[39,43,53] + up**2*[9,10,12]
    depth = np.full((h,w), -1e6, np.float32)
    ids = np.full((h,w), -1, np.int32)
    for k,q in enumerate(positions):
        a, b = np.maximum(np.floor(q.min(0)[:2]).astype(int), 0)
        c, d = np.minimum(np.ceil(q.max(0)[:2]).astype(int), [w,h])
        if c<=a or d<=b:
            continue
        ux,uy,uz = q[1]-q[0]
        vx,vy,vz = q[3]-q[0]
        x = np.arange(a,c,dtype=np.float32)+.5-q[0,0]
        y = np.arange(b,d,dtype=np.float32)[:,None]+.5-q[0,1]
        det = ux*vy - uy*vx
        t = (x*vy - y*vx)/det
        r = (y*ux - x*uy)/det
        z = q[0,2] + t*uz + r*vz
        local = depth[b:d,a:c]
        visible = (t>=0)&(t<=1)&(r>=0)&(r<=1)&(z>local)
        local[visible] = z[visible]
        ids[b:d,a:c][visible] = k
    ys,xs = np.where(ids>=0)
    indices = ids[ys,xs]
    # Screen-space ambient occlusion using the actual face normals and depths.
    rr = max(1,round(1.18*scale))
    pad = np.pad(depth,rr,constant_values=-1.e6)
    z0 = depth[ys,xs]
    nx,ny,nz = normals[indices].T
    shadow = np.zeros_like(z0)
    for i in range(36):
        angle = i * 2.399963
        rad = 1+(rr-1)*((i+.5)/36)**1.68
        dx,dy = round(rad*math.cos(angle)),round(rad*math.sin(angle))
        dz = pad[ys+(rr+dy),xs+(rr+dx)] - z0
        dist = np.sqrt(dx*dx+dy*dy+dz*dz)
        dot = (nx*dx+ny*dy+nz*dz)/dist
        shadow += np.maximum(dot-.06,0)/(1+(dist/(scale*1.74))**2)
    tint = np.maximum(.43, 1.-shadow*(1.94/36))
    rgb = np.empty((h,w,3),np.uint8)
    rgb[:] = bg
    rgb[ys,xs] = np.clip(lit[indices]*tint[:,None]+.5,0,255).astype(np.uint8)
    result = Image.fromarray(rgb)
    if aa!=1:
        result = result.resize(size,Image.Resampling.LANCZOS)
    return result


def typeface(role, size):
    family = {'display': ['Baskerville.ttc','Georgia.ttf','DejaVuSerif.ttf'],
              'bold': ['DIN Alternate Bold.ttf','Arial Bold.ttf','DejaVuSans-Bold.ttf'],
              'label': ['Arial.ttf', 'DejaVuSans.ttf'],
              'code': ['Andale Mono.ttf','DejaVuSansMono.ttf']}[role]
    for family_name in family:
        try:
            return ImageFont.truetype(family_name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def proof(scene, path=SHEET, scale=1.):
    # Full silhouettes up top, crossed pair and two large detail plates below.
    def px(n):
        return round(n*scale)
    def rect(x,y,w,h):
        return (px(x),px(y),px(x+w),px(y+h))
    def line(x,y,x2,y2,col,weight=2):
        draw.line((px(x),px(y),px(x2),px(y2)), fill=col, width=max(1,px(weight)))
    def label(x,y,txt,f,pt,col,anchor='lm'):
        draw.text((px(x),px(y)),txt,font=typeface(f,px(pt)),fill=col,anchor=anchor)
    ink, bronze = '#1b212b','#895f30'
    paper=(227,225,217)
    page=Image.new('RGB',(px(5200),px(3576)), ink)
    draw=ImageDraw.Draw(page)
    label(64,123,'ETERNAL CUSP','display',135,'#f3efe4')
    line(1178,54,1178,181,'#987949',4)
    label(1234,89,'GOGMAZIOS   /   DUAL BLADES','bold',56,'#f3efe4')
    label(1234,159,'15     W1    /    SILHOUETTE STUDY','code',36,'#d3b17c')
    for i,(mat,col) in enumerate(PALETTE.items()):
        x = 2566+431*i
        draw.rectangle(rect(x,67,391,55),fill=col,outline='#68686a',width=max(1,px(2)))
        label(x,163,mat.replace('_',' ').upper(),'code',30,'#dfdcd4')
    def shot(x,y,w,h,n,caption,bg=paper,**params):
        pad = 20
        ww,hh=px(w-pad*2),px(h-135)
        page.paste(bg,rect(x,y,w,h))
        plate=clay_view(scene,(ww,hh),bg=bg,aa=1.4 if scale==1 else 1,**params)
        page.paste(plate,(px(x+pad),px(y+114)))
        label(x+45,y+62,'%02d'%n,'code',46,bronze)
        line(x+140,y+38,x+140,y+86,bronze,3)
        label(x+182,y+62,caption,'bold',47,ink)
        line(x+43,y+111,x+w-43,y+111,tuple(round(v*.76) for v in bg))
    shot(20,237,1836,1595,1,'DUAL WIELD    /    3/4 HERO',bg=(174,186,196),
         pose=COMBAT,eye=(.44,.25,1),roll=2,zoom=.96)
    shot(1865,237,1260,1595,2,'FRONT    /    +Z',eye=(0,0,1),gap=1.96)
    shot(3134,237,1260,1595,3,'REAR    /    -Z',eye=(0,0,-1),gap=1.96)
    shot(4403,237,777,1595,4,'EDGE PROFILE    /    +X',eye=(1,0,0),gap=2.35)
    shot(20,1841,1589,1715,5,'SHEATHED    /    CROSSED BACK',pose=CARRY,eye=(.04,.02,1),
         bg=(197,201,201),zoom=.955)
    shot(1618,1841,1809,1715,6,'B    /    HOOKED CAGE    /    RADIAL SPIKES & EMBER FISSURES',
         arms=('left',),eye=(.36,-.12,1),roll=39,zoom=.97)
    shot(3436,1841,1744,1715,7,'A    /    CHISEL CLEAVER    /    INDIGO FIN & FORGED CHAIN',
         arms=('right',),eye=(-.28,.24,1),roll=42,zoom=.96)
    path.parent.mkdir(exist_ok=True)
    page.save(path)
    print(path, page.size)


if __name__ == '__main__':
    proof(build())
