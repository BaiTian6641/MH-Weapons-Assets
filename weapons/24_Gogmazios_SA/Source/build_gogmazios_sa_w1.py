#!/usr/bin/python3
"""Wicked Regnum • W1   |   Run with /usr/bin/python3 (NumPy and Pillow).

Design coordinates use the folding pin at the heel as zero. The blade outlines
are drawn extended, then seated in the axe with rigid transforms. Animation
keys act on these same parts. All distances are Blockbench units.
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
MODEL = ROOT / 'Model/Gogmazios_SA_W1.bbmodel'
SHEET = ROOT / 'Preview/w1_silhouette_sheet.png'
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / '_inputs'))
from preview_bbmodel_fast import BBScene, FACES, matrix_zyx, rasterize_scene

IRON, BLUE, EDGE, GOLD, HIDE, FIRE = range(6)
PALETTE = {
    'oiled_iron': '#242633', 'abyss_indigo': '#334781',
    'iron_bevel': '#778199', 'tarnished_gold': '#9C7646',
    'charred_leather': '#535364', 'fire_blast': '#F45613'
}
ZERO = (0, 0, 0)
OFFSET = np.array((0, 20, 0))
HEEL = (0, 0, 0)
JAW = (0, 2, 0)
TIP_OPEN = np.array((-1., 21., 0))
TIP_SEAT = np.array((-2.48, 6.6, 0))
CAGE = np.array((-3., 21.7, 0))
GUARD = np.array((1.54, 13.55, 0))
TRAVEL = 11.5
FINGERS = ('wrist_hinge', 'knuckle_hinge', 'talon_hinge')
BENDS = (-12, -9, -6)


def uid(label):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'mh24/wicked_regnum/w1/' + label))


def xyz(v):
    return np.round(v, 6).tolist()


def rz(deg):
    return matrix_zyx(0, 0, deg)


def swatches():
    textures = []
    for i, (name, color) in enumerate(PALETTE.items()):
        buf = io.BytesIO()
        Image.new('RGBA', (16, 16), color).save(buf, 'PNG')
        textures.append(dict(
            name=name + '.png', uuid=uid(name), id=str(i), internal=True,
            path='', width=16, height=16, uv_width=16, uv_height=16,
            visible=True, file_format='png', render_mode='emissive' if i == FIRE else 'default',
            source='data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode()))
    return textures


class Model:
    def __init__(self):
        self.outliner, self.groups, self.elements = [], [], []
        self.root = self.bone('wicked_regnum', None, (0, -20, 0))

    def bone(self, name, parent, pin, angle=0, design_pin=None):
        node = dict(uuid=uid(name), children=[], isOpen=False)
        (self.outliner if parent is None else parent.children).append(node)
        self.groups.append(dict(uuid=node['uuid'], name=name, origin=xyz(OFFSET + pin),
                                rotation=ZERO, visibility=True, export=True, isOpen=False))
        return Part(self, name, node['children'], angle, pin, design_pin)

    def save(self):
        project = dict(meta=dict(format_version='5.0', model_format='free', box_uv=False),
                       name='Wicked Regnum • W1', model_identifier='gogmazios_sa_w1',
                       resolution=dict(width=16, height=16), visible_box=[4, 5, 1],
                       elements=self.elements, groups=self.groups, outliner=self.outliner,
                       textures=swatches(), animations=motions())
        MODEL.parent.mkdir(exist_ok=True)
        MODEL.write_text(json.dumps(project, ensure_ascii=False, indent=2), encoding='utf-8')


class Part:
    """One bone with its geometry authored in a convenient drawing frame."""
    def __init__(self, model, name, children, angle, pin, design_pin):
        self.model, self.name, self.children = model, name, children
        self.angle, self.rot = angle, rz(angle)
        self.shift = np.array(pin) - self.rot @ (pin if design_pin is None else design_pin)

    def point(self, p):
        return self.rot @ p + self.shift

    def box(self, label, p, size, tone, angle=0, tilt=0, roll=0):
        name = f'{self.name}_{label}'
        c = OFFSET + self.point(p)
        h = np.asarray(size) * .5
        faces = {side: dict(uv=[1, 1, 15, 15], texture=tone) for side in FACES}
        cube = dict(type='cube', uuid=uid(name), name=name, origin=xyz(c),
                    rotation=xyz([tilt, roll, angle + self.angle]),
                    box_uv=False, autouv=0, faces=faces, visibility=True, export=True,
                    color=tone, **{'from': xyz(c - h), 'to': xyz(c + h)})
        self.children.append(cube['uuid'])
        self.model.elements.append(cube)

    def beam(self, label, a, b, width, depth, tone, z=0, lap=.16, inset=0, roll=0):
        """Fit the long axis between two points. Positive inset is to the right."""
        dx, dy = b[0]-a[0], b[1]-a[1]
        length = math.hypot(dx, dy)
        angle = math.degrees(math.atan2(-dx, dy))
        p = ((a[0]+b[0])*.5 + inset*dy/length, (a[1]+b[1])*.5 - inset*dx/length, z)
        self.box(label, p, (width, length + lap, depth), tone, angle, roll=roll)

    def path(self, label, points, *args, **kwargs):
        for i, (a, b) in enumerate(zip(points, points[1:])):
            self.beam(f'{label}_{i+1}', a, b, *args, **kwargs)

    def pin(self, label, x, y, diameter, span, cap=GOLD, z=0, angle=0):
        # Crossed flats give an octagonal bearing with a square-ended through pin.
        for i in (0, 1):
            self.box(f'{label}_race{i}', (x, y, z),
                     (diameter, diameter, span - i*.05), IRON, angle + 45*i)
        self.box(label+'_key', (x, y, z), (.64*diameter, .64*diameter, span+.26), cap, angle+45)
        self.box(label+'_axle', (x, y, z), (.34*diameter, .34*diameter, span+.43), HIDE, angle)


def haft(m):
    # Three concentric stages. At full draw they overlap by 1.2 and 1.6 BB.
    hub = m.bone('heel_block', m.root, HEEL)
    hub.box('breech', (0, 3.65, 0), (3.9, 4.8, 3.95), IRON, -6)
    hub.box('saddle', (0, .08, 0), (4.6, 2.65, 4.3), HIDE, 4)
    hub.box('fold_axle', HEEL, (1.65, 1.65, 6.9), IRON, 45)
    hub.box('fold_bolt', HEEL, (1.05, 1.05, 7.2), GOLD, 26)
    hub.box('socket', (0, 3.35, 0), (4.45, 2.1, 4.5), IRON, 9)
    hub.box('seat', (0, 3.9, 0), (4.65, .51, 4.68), GOLD, 9)

    post = m.bone('haft_fold', hub, HEEL)
    post.box('tenon', (0, -3.65, 0), (1.19, 8.3, 1.19), HIDE)
    post.box('fork', (0, -.22, 0), (2.24, 2.55, 2.45), IRON)
    post.box('throat', (0, -1.58, 0), (1.95, .66, 2.0), GOLD)
    post.box('throat_lip', (0, -2.12, 0), (1.64, .46, 1.76), IRON)
    post.box('rear_lug', (0, 0, -1.8), (2.2, 2.25, 1.6), HIDE, 45)
    stage = m.bone('middle_sleeve', post, (0, -6.6, 0))
    stage.box('ram', (0, -10.35, 0), (1.42, 7.5, 1.42), BLUE)
    stage.box('ferrule', (0, -6.94, 0), (1.88, .9, 1.88), IRON)
    stage.box('lip', (0, -7.38, 0), (1.94, .33, 1.94), GOLD)
    hand = m.bone('two_hand_grip', stage, (0, -12.5, 0))
    hand.box('leather', (0, -18.75, 0), (1.64, 12.5, 1.64), HIDE)
    hand.box('tang', (0, -18.7, 0), (1.32, 12.7, 1.32), IRON, roll=45)
    for i, y in enumerate((-12.6, -24.85)):
        hand.box(f'cuff{i}', (0, y, 0), (2.15, .86, 2.15), IRON)
        hand.box(f'welt{i}', (0, y+(-.48 if i==0 else .48), 0), (1.98, .35, 1.98), GOLD)
    for i, y in enumerate((-14.4, -18.68, -23.0)):
        hand.box(f'binding{i}', (0, y, 0), (1.78, .49, 1.78), IRON, (-1)**i*12)
    hand.box('counterweight', (0, -25.9, 0), (2.74, 1.93, 2.7), BLUE, 4)
    hand.box('seal', (0, -26.93, 0), (2.41, .53, 2.4), GOLD)
    hand.box('spike', (0, -28.02, 0), (1.68, 2.31, 1.72), IRON, roll=25)
    hand.box('point', (0, -29.98, 0), (.93, 2.57, 1.0), BLUE, roll=27)
    hand.box('chisel', (0, -31.58, 0), (.42, 1.38, .52), EDGE, roll=32)
    hand.beam('spur', (.64, -26.24), (3.18, -24.11), 1.08, 1.54, IRON)
    hand.beam('spur_edge', (1.16, -26.18), (3.38, -24.24), .58, 1.08, EDGE)
    hand.beam('return', (3.06, -24.21), (4.04, -21.33), .96, 1.44, BLUE)
    hand.beam('bow', (4.02, -21.53), (4.21, -15.74), .86, 1.21, IRON)
    hand.beam('taper', (4.2, -15.85), (3.32, -13.81), .69, 1.18, BLUE)
    hand.beam('catch', (3.44, -13.96), (.65, -12.68), .82, 1.45, IRON)
    hand.beam('spur_tip', (4.06, -16.41), (5.11, -14.69), .54, .74, HIDE)
    hand.box('bow_key', (3.95, -21.53, 0), (.82, .82, 1.67), GOLD, 30)


def lower_blade(m):
    # The scalloped cutting cheek and the back jaw swing on a common trunnion.
    cheek = m.bone('scythe_swing', m.root, JAW, 9)
    cheek.beam('heel', (-1.85, .28), (-3.18, 5.9), 3.65, 3.7, IRON)
    cheek.beam('beak', (-7.35, -3.05), (-2.1, 1.5), 2.35, 2.1, BLUE)
    cheek.beam('hook', (-8.9, -4.92), (-5.74, -1.4), 1.12, 1.1, EDGE)
    cheek.beam('barb', (-9.44, -6.08), (-8.13, -3.48), .56, .7, EDGE)
    cheek.beam('quillon', (-7.59,-3.08), (-3.6,.33), .76, 2.48, IRON)
    cheek.beam('ferrule', (-6.35,-2.8), (-4.89,-1.59), 1.9, 2.56, IRON)
    cheek.beam('beard', (-5.8, -1.5), (-2.6, -.67), 1.46, 1.77, IRON)
    cheek.beam('cheek', (-3.12, 2.63), (-3.26, 10.6), 3.23, 3.15, BLUE)
    cheek.beam('web', (-3.25, 7.25), (-3.64, 22.64), 3.52, 3.06, BLUE)
    cheek.beam('shoulder', (-3.8, 18.25), (-3.24, 24.75), 3.97, 3.14, BLUE)
    cheek.beam('claw', (-4.74, 21.3), (-2.12, 26.76), 2.37, 2.67, IRON)
    cheek.beam('crown', (-4.19, 23.82), (-1.4, 27.9), 1.08, 1.26, BLUE)
    edge = [(-7.35, -2.6), (-5.37, .94), (-5.12, 4.4), (-6.04, 9.95),
            (-7.35, 17.5), (-7.34, 22.8), (-6.12, 26.35), (-3.56, 28.49)]
    cheek.path('honed_edge', edge, 1.07, .66, EDGE, inset=.46, lap=.22)
    cheek.path('grind', edge[:-1], 1.72, 1.48, EDGE, inset=1.26, lap=.39)
    cheek.path('blue_laminate', edge[1:-1], 1.78, 2.38, EDGE, inset=1.91, lap=.6)
    cheek.path('blood_groove', edge[2:-1], 1.56, 2.82, BLUE, inset=2.81, lap=.68)
    cheek.beam('saber_tip', (-4.84, 26.39), (-3.01, 28.63), 1.32, 1.73, EDGE)
    cheek.beam('saber_bed', (-4.73, 24.86), (-1.85, 29.65), 1.74, 1.09, EDGE)
    cheek.beam('saber_root', (-4.8, 21.61), (-4.11, 26.9), 2.23, 2.61, BLUE)
    cheek.beam('rib', (-3.34, 4.4), (-3.12, 15.9), .66, 3.29, IRON)
    cheek.beam('ridge', (-3.12, 15.75), (-3.99, 21.15), .84, 3.36, IRON)
    cheek.beam('throat', (-5.6, -1.88), (-1.69, 2.34), 1.47, 3.78, HIDE)
    cheek.beam('beading', (-5.52, -2.05), (-2.96, .72), .49, 3.91, GOLD)
    cheek.box('collar', (-3., 2.68, 0), (3.26, 1.53, 3.97), IRON, -18)
    cheek.pin('clutch', -3.25, 2.69, 1.24, 4.03)

    spine = m.bone('back_jaw', m.root, JAW, 13)
    spine.beam('keel', (.12, 1.2), (1.45, 9.1), 3.67, 3.3, IRON)
    spine.beam('back', (1.4, 7.24), (1.33, 22.12), 4.85, 3.45, IRON)
    spine.beam('shoulder', (1.13, 18.58), (.55, 25.55), 4.43, 3.27, IRON)
    spine.beam('scute', (1.82, 3.4), (3.62, 12.09), 1.95, 3.6, HIDE)
    spine.beam('rail', (2.96, 10.7), (3.85, 20.18), 1.42, 3.53, BLUE)
    spine.beam('rail_end', (3.86, 19.8), (2.35, 24.68), 1.21, 3.35, BLUE)
    spine.beam('runner', (.08, 3.77), (.08, 22.35), 1.43, 3.65, HIDE)
    spine.beam('slot', (.09, 4.52), (.09, 22.14), .64, 3.75, IRON)
    spine.box('drive', (0, 2, 0), (2.55, 3.17, 4.45), BLUE, -10)
    # The incandescent bed lies below the two moving lips.
    bed = m.bone('phial_feed', m.root, JAW, 9)
    bed.beam('well', (-.97, 2.6), (-1.37, 22.1), 2.74, 2.42, IRON)
    bed.path('flow', [(-.62, 4.18), (-1.85, 9.6), (-1.08, 12.6), (-1.96, 16.4),
                     (-1.53, 20.16), (-2.07, 22.43)], 1.52, 2.92, FIRE, lap=.42)
    bed.beam('fissure', (-1.41, 9.47), (-3.12, 12.7), .55, 3.41, FIRE)
    bed.path('split', [(-1.57, 7.47), (-.63, 9.28), (-.98, 11.2), (.54, 13.25)],
             .43, 3.82, FIRE)
    bed.beam('fissure_top', (-1.9, 16.5), (-3.02, 18.8), .5, 3.48, FIRE)
    # The nested tip moves along the central runner under a pair of flanking rails.
    bed.beam('lift_track', (-1.02, 5.6), (-1.02, 21.53), 1.61, 2.31, HIDE)
    shoe = m.bone('feed_shutter', bed, bed.point((-1.57, 9.1, 0)), 9, (-1.57, 9.1, 0))
    for side in (-1, 1):
        shoe.beam(f'shield{side}', (-1.64, 4.56), (-1.33, 14.74),
                  2.62, .66, BLUE, side*1.95)
        shoe.beam(f'lip{side}', (-.62, 4.68), (-.35, 14.82),
                  .72, .59, IRON, side*2.03)
        shoe.beam(f'clasp{side}', (-2.76, 7.32), (-.19, 8.01),
                  .78, .61, IRON, side*2.12)
    knuckles(m, cheek)
    dorsal_scutes(spine, cheek)


def knuckles(m, cheek):
    """Paired gauntlets with three shared through-pins on the cutting cheek."""
    pivots = [(-3.53, 24.09, 0), (-3.44, 21.1, 0), (-2.16, 18.55, 0)]
    ends = [pivots[1], pivots[2], (.94, 16.63, 0)]
    link = cheek
    for i, name in enumerate(FINGERS):
        pin, end = pivots[i], ends[i]
        link = m.bone(name, link, link.point(pin), link.angle+BENDS[i], pin)
        link.box('spindle', pin, (1.26, 1.26, 6.38), IRON, 45)
        link.box('boss', pin, (.74, .74, 6.68), HIDE, 22)
        link.box('stud', pin, (.44, .44, 6.87), GOLD, 45)
        w = (3.44, 3.57, 3.2)[i]
        for side in (-1, 1):
            z = side*(2.18+i*.04)
            link.beam(f'fold{side}', pin, end, w+.33, 1.56, IRON, z, lap=1.04)
            link.beam(f'plate{side}', pin, end, w, 1.31, BLUE, z+.27*side,
                      lap=.63, inset=.04, roll=-6*side)
            link.beam(f'return{side}', pin, end, .57, 1.15, HIDE, z+.11*side,
                      lap=.54, inset=1.64, roll=23*side)
            # Vents split across the hinge line.
            if i == 1:
                link.path(f'heat{side}', [(-2.21,21.63),(-2.73,20.44),(-1.75,19.87),
                           (-1.88,18.94)], .46, .43, FIRE, z+.9*side)
            if i == 2:
                link.beam(f'heat{side}', (-1.83,19.49), (-.77,17.42), .39, .45,
                          FIRE, z+.89*side)
                link.beam(f'talon{side}', (.03,17.04), (2.4,15.68), 1.81, 1.31,
                          IRON, z)
                link.beam(f'nail{side}', (1.26,16.34), (2.78,16.09), .83, 1.17,
                          HIDE, z+.21*side)
            if i == 0:
                link.beam(f'shoulder{side}', (-5.4,24.45), (-2.13,25.19),
                          1.18, 1.63, IRON, z)
                link.beam(f'lip{side}', (-5.5,24.86), (-2.02,25.56),
                          .46, 1.47, HIDE, z+.13*side)


def dorsal_scutes(spine, cheek):
    # Lapped scale plates and a splayed crown along the dorsal edge.
    for i, (x, y, a) in enumerate(((2.04, 6.2, 14), (2.91, 10.36, 8),
                                   (3.09, 14.7, -2), (3.17, 19.25, -6),
                                   (2.46, 23.31, -17))):
        for side in (1, -1):
            spine.box(f'back_scale{i}_{side}', (x, y, side*1.84),
                      (3.02, 4.42, .94), IRON, a-16, roll=side*15)
            spine.box(f'flank{i}_{side}', (x+.9, y+.31, side*1.65),
                      (1.33, 4.36, 1.22), BLUE, a-16, roll=side*23)
        spine.box(f'key{i}', (x-.63, y-.77, 0), (.74, .74, 5.18), HIDE, a+17)
        if i > 1:
            length = (0, 0, 2.77, 4.58, 5.32)[i]
            axis = rz(-64+i*5) @ [0, 1, 0]
            base = np.array((x+.47, y+.47, 0))
            spine.box(f'tine_root{i}', base + .29*length*axis, (1.15, length*.76, 1.63),
                      IRON, -64+i*5, roll=34)
            spine.box(f'tine{i}', base + .81*length*axis, (.54, length*.54, .77),
                      HIDE, -64+i*5, roll=31)
    # Hornlets rise from the bevel, splayed toward the two broad faces.
    for i, (x, y, length) in enumerate(((-3.68,6.62,1.62), (-4.22,9.61,2.44),
                                        (-4.38,12.52,3.26), (-4.55,15.64,3.91),
                                        (-4.62,18.79,5.13), (-4.37,22.96,5.82))):
        for side in (1, -1):
            a, tilt = 24 + 2*i, side*29
            v = matrix_zyx(tilt, 0, a)[:,1]
            seat = np.array((x, y, side*1.29))
            cheek.box(f'spine{i}_{side}', seat+v*length*.28, (1.04, length*.78, 1.14),
                      IRON, a, tilt=tilt, roll=0)
            cheek.box(f'horn{i}_{side}', seat+v*length*.81, (.48, length*.54, .57),
                      HIDE, a, tilt=tilt)


def sliding_tip(m):
    slide = m.bone('tip_slide', m.root, TIP_SEAT)
    slide.box('guide', TIP_SEAT, (3.3, 2.45, 2.67), IRON)
    cut = m.bone('distal_edge', slide, TIP_SEAT, -14, TIP_OPEN)
    back = m.bone('distal_spine', slide, TIP_SEAT, 9, TIP_OPEN)
    # Compound flare ends in a long oblique shearing edge.
    lip = [(-6.94, 23.86), (-6.97, 30.04), (-7.95, 35.33), (-9.92, 40.10),
           (-12.35, 44.06)]
    cut.path('apex', lip, 1.14, .58, EDGE, inset=.53, lap=.22)
    cut.path('bevel', lip[:-1], 1.66, 1.12, EDGE, inset=1.52, lap=.46)
    cut.path('boundary', lip[:-1], 1.37, 1.42, EDGE, inset=2.29, lap=.42)
    cut.beam('belly', (-3.24, 21.36), (-3.65, 36.25), 3.24, 1.86, BLUE)
    cut.beam('heel', (-4.15, 22.17), (-4.39, 30.7), 2.3, 1.79, BLUE)
    cut.beam('fan', (-3.57, 31.32), (-5.76, 41.92), 3.61, 1.78, BLUE)
    cut.beam('swell', (-3.26, 36.18), (-3.72, 42.06), 4.45, 1.83, BLUE)
    cut.beam('heel_web', (-9.36, 41.64), (-4.43, 39.19), 1.17, 1.36, EDGE)
    cut.beam('chisel', (-12.98, 44.67), (-1.77, 42.03), .63, .76, EDGE)
    cut.beam('flare', (-11.48, 43.53), (-3.32, 41.61), 1.26, 1.27, EDGE)
    cut.beam('return', (-10.41, 42.67), (-6.08, 38.95), 1.71, 1.34, EDGE)
    cut.beam('tooth', (-9.44, 41.97), (-5.86, 41.19), 1.55, 1.61, BLUE)
    cut.beam('lamina', (-4.39, 24.2), (-4.58, 32.56), .48, 1.97, IRON)
    cut.beam('swoop', (-4.58, 32.52), (-7.04, 39.95), .48, 1.96, IRON)
    cut.beam('sunder', (-7.04, 39.95), (-9.43, 42.15), .4, 1.81, IRON)
    cut.beam('fuller', (-1.71, 20.22), (-2.57, 36.69), 3.1, 1.99, IRON)
    cut.beam('fork', (-2.48, 34.24), (-3.2, 42.11), 2.34, 1.94, IRON)
    cut.path('magma', [(-1.69, 20.22), (-2.42, 26.42), (-1.51, 29.54),
                       (-2.27, 31.64), (-2.15, 32.91), (-2.85, 34.1), (-2.38, 36.76)], 1.21, 2.11, FIRE, lap=.45)
    cut.path('vein', [(-2.48, 35.86), (-3.99, 39.32), (-4.52, 42.53)],
             .65, 2.09, FIRE, lap=.21)
    cut.path('split', [(-2.55, 33.46), (-4.01, 34.65), (-4.02, 36.26), (-5.21, 39.55)],
             .42, 2.05, FIRE)
    cut.beam('shard', (-1.65, 29.85), (-3.81, 32.01), .48, 2.08, FIRE)
    cut.beam('cinder', (-2.18, 28.09), (-2.99, 33.31), .62, 2.12, FIRE)
    cut.beam('fissure', (-2.37, 30.14), (-3.26, 31.97), .55, 2.16, FIRE)
    cut.beam('thorn', (-2.05, 25.81), (-3.3, 27.89), .42, 2.07, FIRE)
    cut.beam('crack', (-3.41, 38.07), (-2.76, 41.51), .38, 2.13, FIRE)

    back.beam('tang', (1.13, 20.1), (1.39, 34.71), 4.83, 2.33, IRON)
    back.beam('chamfer', (2.72, 29.1), (3.36, 37.45), 1.15, 2.36, IRON)
    back.beam('pole', (1.49, 31.52), (1.86, 40.45), 5.35, 2.26, IRON)
    back.beam('lug', (3.55, 23.18), (3.01, 33.2), 1.56, 2.58, BLUE)
    back.beam('swept_back', (3.04, 33.03), (4.37, 40.22), 1.54, 2.47, BLUE)
    back.beam('poll', (-2.34, 41.64), (4.78, 39.96), 1.08, 2.19, BLUE)
    back.beam('cap', (-1.81, 40.61), (3.52, 39.51), 1.83, 2.24, IRON)
    back.beam('web', (-1.22, 28.91), (-1.42, 41.34), 1.6, 1.96, IRON)
    back.beam('flute', (.66, 22.81), (.31, 37.83), 1.64, 2.53, BLUE)
    back.beam('flute_tip', (.31, 37.71), (-1.6, 41.44), 1.13, 2.4, BLUE)
    back.beam('lip', (-.86, 24.07), (-.43, 29.82), .88, 2.46, BLUE)
    back.beam('lip_upper', (-.43, 29.75), (-1.51, 35.81), .91, 2.39, BLUE)
    back.beam('end_lip', (-1.45, 35.73), (-1.54, 40.68), 1.08, 2.3, IRON)
    back.beam('spur', (-2.21, 26.24), (.31, 29.25), .44, 2.66, FIRE)
    back.path('fracture', [(-2.23, 34.6), (.65, 36.34), (1.38, 38.93)],
              .4, 2.71, FIRE)


def cage_and_core(m):
    # All cage points are measured from its moving pivot. The open rings are
    # eccentric to the pivot so the gas chamber sits out in the window.
    mount = m.bone('cage_carriage', m.root, CAGE, design_pin=ZERO)
    mount.box('slide', ZERO, (4.61, 4.94, 4.86), HIDE, -12)
    mount.box('base', ZERO, (3.65, 5.15, 5.12), IRON, -12)
    bow = m.bone('guard_hinge', mount, CAGE, design_pin=ZERO)
    bow.beam('bracket', (-.3, 0), (5.24, .15), 3.95, 4.22, IRON)
    bow.beam('throat', (1.2, .3), (3.63, .26), 4.13, 4.61, HIDE)
    bow.box('casement', (0, 0, 0), (3.73, 4.25, 5.78), HIDE, 4)
    bow.box('case_lip', (0, 0, 0), (3.41, 3.96, 5.94), IRON, 4)
    for i, (x, y) in enumerate(((-1.36, 1.6), (1.32, -1.64), (-1.45, -1.51), (1.29, 1.66))):
        bow.box(f'screw{i}', (x, y, 0), (.44, .44, 6.14), GOLD, 4)
    bow.pin('bearing', 0, 0, 2.65, 6.88)
    bow.box('collar', (2.54, .12, 0), (.63, 4.4, 4.95), GOLD, 3)
    bow.box('flange', (3.12, .14, 0), (.72, 5.36, 5.15), IRON, 3)

    def polar(r, a):
        return (.6 + r*math.cos(math.radians(a)), r*math.sin(math.radians(a)))

    def arc(name, r, angles, width, depth, tone, z):
        bow.path(name, [polar(r, a) for a in angles], width, depth, tone, z, lap=.32)

    arc('arch', 12.5, range(-60, 61, 15), 1.36, 3.71, IRON, 0)
    axis = (*polar(12.5, -60), 0)
    stay = m.bone('return_link', bow, CAGE + axis, design_pin=axis)
    stay.box('socket', axis, (1.53, 1.53, 5.54), HIDE, 30)
    stay.box('cross_pin', axis, (.74, .74, 5.84), GOLD, 30)
    for side in (1, -1):
        arc(f'rim{side}', 12.25, range(-60, 61, 15), .83, .84, HIDE, side*2.07)
        arc(f'rib{side}', 9.7, range(-54, 55, 18), .71, .9, IRON, side*2.69)
        arc(f'iris{side}', 7.39, range(-42, 43, 21), .63, .84, HIDE, side*2.87)
        stay.beam(f'heel_stay{side}', polar(12.5, -60), (1.27, -10.02),
                  1.13, 1.23, IRON, side*1.95)
        stay.beam(f'clavicle{side}', (1.32, -10), (-2.14, -7.21),
                  .97, 1.11, HIDE, side*1.76)
        bow.beam(f'bridge{side}', (3.13, side*1.98), polar(7.52, side*28),
                 .92, 4.53, IRON)
        bow.beam(f'tie{side}', polar(7.36, side*28), polar(10.01, side*27),
                 1.13, 4.75, HIDE)
        bow.beam(f'hook{side}', polar(12.5, 59), (6.45, 12.26), .99, 1.03, IRON, side*1.85)
        bow.beam(f'crook{side}', (6.49, 12.11), (7.43, 13.52), .78, .89, HIDE, side*1.85)
    for i, a in enumerate((-50, -27, 0, 27, 50)):
        inner = (8.97, 7.12, 8.65, 7.12, 8.97)[i]
        bow.beam(f'crossbar{i}', polar(inner, a), polar(12.57, a), .86, 4.79, IRON)
        bow.beam(f'lock{i}', polar(11.58, a), polar(12.92, a), 1.41, 5.43, HIDE)
        for side in (1, -1):
            bow.beam(f'band{i}_{side}', polar(inner, a), polar(12.25, a),
                     .52, .72, IRON, side*2.91)
        bow.box(f'rivet{i}', (*polar(12.17, a), 0), (.56, .56, 6.78), GOLD, a+45)
    # Forged spines. The wider roots penetrate both outer rails.
    for i, (a, reach) in enumerate([(-59, 5.6), (-42, 7.5), (-6, 7.9),
                                    (12, 8.9), (34, 7.25), (55, 6.8)]):
        skew = (-.42 if a<0 else .42)
        p0, p1, p2, p3 = (polar(12.16, a), polar(14.43, a+skew),
                          polar(12.7 + reach*.64, a+skew*2), polar(12.7 + reach, a+skew*3))
        bow.beam(f'fang{i}_socket', p0, p1, 1.49, 2.09, HIDE, roll=16)
        bow.beam(f'fang{i}_iron', polar(13.77, a), p2, .91, 1.31, IRON, roll=21)
        bow.beam(f'fang{i}_point', p2, p3, .45, .56, IRON, lap=.41, roll=25)
        bow.beam(f'fang{i}_facet', polar(13.18, a), p2, .37, 1.35, BLUE, inset=.22)
        bow.beam(f'fang{i}_spur', polar(12.7 + reach*.91, a + skew*2.7),
                 polar(13.6 + reach, a + skew*3.35), .31, .36, IRON, roll=28)
    for i, a in enumerate((-50, 3, 25, 47)):
        bow.beam(f'thorn{i}', polar(12.66, a), polar(15.32, a), .85, 1.27, IRON, roll=33)
        bow.beam(f'thorn{i}_tip', polar(15, a), polar(16.3, a), .41, .61, HIDE)
    chamber = m.bone('fire_blast_phial', bow, CAGE+(6.48, 0, 0), design_pin=(6.48, 0, 0))
    chamber.box('crucible', (6.62, 0, 0), (4.35, 4.62, 3.47), IRON, 45)
    chamber.box('fire', (6.63, 0, 0), (3.99, 3.99, 4.91), FIRE, 45)
    chamber.box('lens', (6.63, 0, 0), (2.94, 4.37, 4.97), FIRE, 9)
    chamber.box('heart', (6.63, 0, 0), (1.78, 1.78, 5.22), IRON, 45)
    chamber.box('igniter', (6.63, 0, 0), (1.06, 1.06, 5.34), FIRE, 45)
    for i, sign in enumerate((-1, 1)):
        shutter = m.bone(f'phial_gate_{i}', bow, CAGE+(6.65, sign*1.84, 0),
                         design_pin=(6.65, sign*1.84, 0))
        shutter.box('cover', (6.62, sign*2.01, 0), (3.32, 1.14, 5.06), IRON, sign*9)
        shutter.box('lip', (6.16, sign*1.62, 0), (2.1, .41, 5.19), GOLD, sign*9)


def motions():
    # Sparse channel keys for posing. Each column is an absolute bone offset.
    keys = {
        ('middle_sleeve','position'): (0, TRAVEL/2, 0),
        ('two_hand_grip','position'): (0, TRAVEL/2, 0),
        ('scythe_swing','rotation'): (0, 0, -9),
        ('back_jaw','rotation'): (0, 0, -13),
        ('phial_feed','rotation'): (0, 0, -9),
        ('feed_shutter','position'): (3.53, .76, 0),
        ('tip_slide','position'): TIP_OPEN - TIP_SEAT,
        ('distal_edge','rotation'): (0, 0, 14),
        ('distal_spine','rotation'): (0, 0, -9),
        ('cage_carriage','position'): GUARD-CAGE,
        ('guard_hinge','rotation'): (0, 0, -67),
        ('return_link','rotation'): (0, 0, -35),
        ('phial_gate_0','position'): (0, -.77, 0),
        ('phial_gate_1','position'): (0, .77, 0)
    }
    folded = {k:v for k,v in keys.items() if k[0] in ('middle_sleeve','two_hand_grip')}
    for joint, bend in zip(FINGERS, BENDS):
        keys[(joint, 'rotation')] = (0, 0, -bend)
    folded.update({('haft_fold','position'): (0, 0, -3.46),
                   ('haft_fold','rotation'): (0, 0, -173),
                   ('tip_slide','position'): (-.42, 3.65, 0),
                   ('distal_edge','rotation'): (0, 0, 7),
                   ('distal_spine','rotation'): (0, 0, -11),
                   ('guard_hinge','rotation'): (0, 0, 4)})
    def clip(name, tracks, transition=False):
        animators = {}
        for (bone, channel), value in tracks.items():
            tr = animators.setdefault(uid(bone), dict(name=bone, type='bone', keyframes=[]))
            poses = [(0., value)]
            if transition:
                start, end = {
                    'tip_slide': (.125, 1.), 'cage_carriage': (.375, 1.),
                    'guard_hinge': (0., .75), 'middle_sleeve': (0., .625),
                    'two_hand_grip': (.125, .75)
                }.get(bone, (.25, .875))
                poses = [(start, ZERO), (end, value)]
            for t, v in poses:
                tr['keyframes'].append(dict(uuid=uid(f'{name}/{bone}/{channel}/{t}'),
                    channel=channel, time=t, interpolation='linear',
                    data_points=[dict(zip('xyz', xyz(v)))]))
        return dict(name=name, uuid=uid(name), loop='hold', length=1., snapping=8, animators=animators)
    return [clip('axe_mode', {k: ZERO for k in keys}), clip('axe_to_sword', keys, True),
            clip('sword_mode', keys), clip('sheathed_folded', folded)]


def build():
    m = Model()
    haft(m)
    lower_blade(m)
    sliding_tip(m)
    cage_and_core(m)
    m.save()
    print(len(m.elements), 'cubes,', len(m.groups), 'bones')
    return BBScene(MODEL)


# Plate layout uses camera roll for the two broadside studies. Every panel
# is lit and rasterized from the saved project by preview_bbmodel_fast.py.
PAPER = (234, 233, 228)
INK, RUST, MUTED, RULE = '#1F2431', '#AF421C', '#525869', '#B8B9B8'


def typeface(style, size):
    fonts = {
        'title': ['Baskerville.ttc', 'Georgia.ttf', 'DejaVuSerif.ttf'],
        'label': ['DIN Alternate Bold.ttf', 'Arial Bold.ttf', 'DejaVuSans-Bold.ttf'],
        'note': ['Menlo.ttc', 'Courier New.ttf', 'DejaVuSansMono.ttf']
    }
    for filename in fonts[style]:
        try:
            return ImageFont.truetype(filename, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def panel(scene, clip, view, roll, width, height, time=0, sample=1.5):
    quads, pts = scene.collect_quads(clip, time)
    if roll:
        rotation = rz(roll).T
        quads = [(p @ rotation, uv, texture) for p, uv, texture in quads]
        pts = pts @ rotation
    shot = dict(view=view, res=[round(width*sample), round(height*sample)],
                ortho=True, margin=1.055, t=time)
    rendered = rasterize_scene(scene, quads, pts, shot, PAPER)
    return rendered.resize((width, height), Image.Resampling.LANCZOS)


def sheet(scene):
    page = Image.new('RGB', (3760, 2660), PAPER)
    d = ImageDraw.Draw(page)
    title, label, note = typeface('title', 115), typeface('label', 44), typeface('note', 27)

    def text(x, y, string, face=note, color=INK, anchor='lm'):
        d.text((x, y), string, font=face, fill=color, anchor=anchor)

    def rule(x1, y1, x2, y2, color=RULE, weight=2):
        d.line((x1, y1, x2, y2), fill=color, width=weight)

    rule(78, 69, 78, 170, RUST, 12)
    text(117, 111, 'Wicked Regnum', title)
    text(1050, 91, 'GOGMAZIOS   /   SWITCH AXE', label)
    text(1051, 150, 'GOGMA ARTIAN     +     FIRE BLAST', color=MUTED)
    for i, color in enumerate(PALETTE.values()):
        x = 2656 + i*65
        d.rectangle((x, 97, x+56, 153), fill=color)
    text(3685, 91, 'W1    /    SILHOUETTE', label, anchor='rm')
    text(3684, 150, f'No. 24    {len(scene.elements)} CUBES    {len(scene.groups)} BONES',
         color=MUTED, anchor='rm')
    rule(74, 215, 3686, 215, INK, 4)

    def study(index, heading, box, clip, view, roll=0, time=0, caption=None):
        x0, y0, x1, y1 = box
        text(x0+16, y0+53, f'{index:02}', color=RUST)
        text(x0+82, y0+51, heading, label)
        if caption:
            text(x1-15, y0+53, caption, color=MUTED, anchor='rm')
        page.paste(panel(scene, clip, view, roll, x1-x0-16, y1-y0-92, time),
                   (x0+8, y0+82))

    axe, sword = 'axe_mode', 'sword_mode'
    study(1, 'Axe mode', (72, 228, 1850, 1306), axe, 'south', -64,
          caption='BROADSIDE   /   +Z')
    study(2, 'Sword mode', (1910, 228, 3688, 1306), sword, 'south', 64,
          caption='BROADSIDE   /   +Z')
    rule(1880, 253, 1880, 1273)
    rule(74, 1321, 3686, 1321, INK, 3)
    columns = (72, 714, 1410, 2072, 2655, 2928, 3688)
    studies = [
        ('Axe   3/4', axe, [-.82, .31, 1], 0, 0),
        ('Sword   3/4', sword, [.83, .34, 1], 0, 0),
        ('Mid-morph', 'axe_to_sword', 'south', 0, .5),
        ('Rear   −Z', axe, 'north', 0, 0),
        ('Spine', axe, 'east', 0, 0),
        ('Sheathed   /   Rear 3/4', 'sheathed_folded', [.56, .28, -1], 47, 0)
    ]
    for i, (heading, clip, view, roll, t) in enumerate(studies):
        if i:
            rule(columns[i], 1354, columns[i], 2558)
        study(3+i, heading, (columns[i], 1336, columns[i+1], 2574), clip, view, roll, t)
    rule(74, 2598, 3686, 2598, INK, 3)
    SHEET.parent.mkdir(exist_ok=True)
    page.save(SHEET)


if __name__ == '__main__':
    scene = build()
    for mode, t in [('axe_mode', 0), ('sword_mode', 0), ('axe_to_sword', .5),
                    ('sheathed_folded', 0)]:
        _, points = scene.collect_quads(mode, t)
        print(mode, '×'.join(f'{d:.3f}' for d in np.ptp(points, axis=0)), 'BB')
    sheet(scene)
