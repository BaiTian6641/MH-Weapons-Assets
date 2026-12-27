#!/usr/bin/python3
"""Lightbreak Gunlance • W1. Run with Python 3, NumPy and Pillow.

One BB unit system throughout. The stock starts at x=0, the bore points
along +X, and the shield's exterior faces +Z. All pose clips are simple
travel tests. The sheet is rendered from the saved Blockbench project.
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
MODEL = ROOT / 'Model' / 'RagingBrachydios_GL_W1.bbmodel'
SHEET = ROOT / 'Preview' / 'w1_silhouette_sheet.png'
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / '_inputs'))
from preview_bbmodel_fast import BBScene, FACES, matrix_zyx, rasterize_scene

HORN, SHELL, RIDGE, IRON, HIDE, SLIME = range(6)
PALETTE = [
    ('horn', '#1c1d2c'), ('obsidian_indigo', '#353e64'),
    ('carapace_edge', '#45647a'), ('tarnished_iron', '#959194'),
    ('charred_leather', '#794e3c'), ('brachy_slime_blast', '#ef7716'),
]
ZERO = (0, 0, 0)
PIN = (37.5, -3.45, 0)
BREAK, INDEX, STROKE = 42, 60, 6.5


def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'lightbreak/w1/' + key))


def xyz(values):
    return [round(float(x), 5) for x in values]


def angles(m):
    # Decompose Rz Ry Rx after mirroring or canting a plate around the bore.
    return xyz(np.degrees([math.atan2(m[2, 1], m[2, 2]),
                           math.asin(np.clip(-m[2, 0], -1, 1)),
                           math.atan2(m[1, 0], m[0, 0])]))


def swatches():
    result = []
    for i, (name, color) in enumerate(PALETTE):
        png = io.BytesIO()
        Image.new('RGB', (16, 16), color).save(png, 'PNG')
        result.append(dict(name=name + '.png', id=str(i), uuid=uid(name),
                           width=16, height=16, uv_width=16, uv_height=16,
                           internal=True, path='', visible=True,
                           render_mode='emissive' if i == SLIME else 'default',
                           source='data:image/png;base64,' + base64.b64encode(png.getvalue()).decode()))
    return result


class Project:
    def __init__(self):
        self.cubes, self.groups, self.tree, self.poses = [], [], [], []

    def pose(self, name, tracks):
        animators = {}
        for bone, channel, target in tracks:
            track = animators.setdefault(uid(bone), dict(name=bone, type='bone', keyframes=[]))
            for t, value in enumerate([ZERO, target]):
                track['keyframes'].append(dict(
                    uuid=uid(f'{name}/{bone}/{channel}/{t}'), time=t, channel=channel,
                    interpolation='linear', data_points=[dict(zip('xyz', map(str, xyz(value))))]))
        self.poses.append(dict(name=name, uuid=uid(name), length=1, loop='hold',
                               override=True, snapping=1, animators=animators))

    def save(self):
        bb = dict(meta=dict(format_version='5.0', model_format='free', box_uv=False),
                  name=MODEL.stem, model_identifier='raging_brachydios_gl_w1',
                  resolution=dict(width=16, height=16), textures=swatches(),
                  elements=self.cubes, groups=self.groups, outliner=self.tree,
                  animations=self.poses)
        MODEL.parent.mkdir(exist_ok=True)
        MODEL.write_text(json.dumps(bb, indent=2), encoding='utf-8')


class Part:
    """Draw relative to a component. Sub-bones inherit its design coordinates."""
    def __init__(self, project, offset, children=None, axes=np.eye(3)):
        self.project, self.offset, self.axes = project, np.array(offset), axes
        self.children = project.tree if children is None else children

    def bone(self, name, pivot=ZERO):
        self.project.groups.append(dict(name=name, uuid=uid(name), rotation=ZERO,
                                        origin=xyz(self.offset + self.axes @ pivot),
                                        visibility=True, export=True, autouv=0))
        children = []
        self.children.append(dict(uuid=uid(name), isOpen=False, children=children))
        return Part(self.project, self.offset, children, self.axes)

    def frame(self, center=ZERO, turn=ZERO, mirror=(1, 1, 1)):
        return Part(self.project, self.offset + self.axes @ center, self.children,
                    self.axes @ matrix_zyx(*turn) @ np.diag(mirror))

    def box(self, label, center, size, mat, turn=ZERO, **tints):
        c = self.offset + self.axes @ center
        h = np.array(size) * .5
        m = self.axes @ matrix_zyx(*turn)
        faces = {f: dict(texture=tints.get(f, mat), uv=[2, 2, 14, 14]) for f in FACES}
        if np.linalg.det(m) < 0:
            m[:, 2] *= -1
            faces['north'], faces['south'] = faces['south'], faces['north']
        name = f'{label}_{len(self.project.cubes) + 1:03d}'
        cube = dict(type='cube', name=name, uuid=uid(name), origin=xyz(c),
                    rotation=angles(m), faces=faces, box_uv=False, autouv=0,
                    color=mat, export=True, visibility=True)
        cube['from'], cube['to'] = xyz(c - h), xyz(c + h)
        self.project.cubes.append(cube)
        self.children.append(cube['uuid'])

    def cut(self, label, a, b, width, depth, mat, roll=0, **tints):
        """A solid cut along a chord, with width in the drawing plane."""
        x, y, z = np.subtract(b, a)
        yaw = -math.degrees(math.atan2(z, math.hypot(x, y)))
        slope = math.degrees(math.atan2(y, x))
        self.box(label, np.add(a, b) / 2, (math.dist(a, b), width, depth),
                 mat, (roll, yaw, slope), **tints)

    def drum(self, name, x0, x1, radius, mat, **tints):
        # Each slab spans one pair of opposite flats on the octagon.
        for angle in range(0, 180, 45):
            self.box(name, ((x0+x1)/2, 0, 0),
                     (x1-x0, 2*radius, .83*radius), mat, (angle, 0, 0), **tints)


def shield(project):
    shield = Part(project, (-9, 13, 10)).bone('shield_root', (0, 3.7, -3.9))
    s = shield.bone('diamond_carapace')
    # Backing tapers both ways. The upper hooks leave a pair of open rests.
    s.box('bridge', (0, .15, 0), (8.2, 9.4, 1.65), SHELL)
    s.box('upper_palm', (0, 5.45, .08), (5.5, 5.6, 1.52), SHELL)
    s.box('lower_palm', (0, -5.65, .07), (5.7, 5.1, 1.5), SHELL)
    s.box('spine', (0, 0, .24), (2.45, 20.2, 1.7), HORN)
    s.box('slime_well', (0, -.7, 1.12), (5.65, 6.45, 1.03), SLIME, (0, 0, 45))
    for sign in (-1, 1):
        p = s.frame(mirror=(sign, 1, 1))
        p.cut('upper_hull', (.44, 10.65, .05), (4.1, 2.7, .08), 2.13, 1.65, SHELL)
        p.cut('lower_hull', (.35, -10.58, .08), (4.35, -1.75, .15), 2.08, 1.72, SHELL)
        p.cut('belt', (4.34, 2.28, .1), (4.7, -2.35, .2), 1.75, 1.62, HORN)
        p.cut('temple', (1.05, 9.2, 1), (3.2, 2.48, 1.42), 2.34, 1.09, SLIME)
        p.cut('cheek', (2.93, 2.84, 1), (4.3, -.65, 1.22), 1.32, 1.12, SLIME)
        p.cut('jaw', (4.2, -1.2, 1.27), (2.3, -6.65, 1.14), 2.32, 1.04, SLIME)
        p.cut('root', (2.55, -5.2, 1.16), (1.18, -8.79, 1.06), 1.46, .94, SLIME)
        p.cut('rim', (.36, 11.2, 1.07), (3.72, 5.31, 1.17), .78, 1.3, HORN)
        p.cut('spur_base', (2.74, 5.63, 1.16), (4.69, 4.33, 1.43), 1.9, 2.18, HORN, 18)
        p.cut('spur', (4.05, 4.11, 1.49), (5.28, 5.48, 1.64), 1.29, 1.65, SHELL, 28, up=RIDGE)
        p.cut('spur_tip', (5.14, 5.05, 1.58), (5.33, 6.91, 1.9), .59, 1.05, HORN, 22, south=RIDGE)
        # Two descending rows of overlapping horn scales, each with a curled inner hook.
        p.cut('brow_base', (2.17, 3.71, 1.75), (5.31, .96, 1.77), 1.94, 1.96, HORN, -18)
        p.cut('brow_cap', (2.55, 3.63, 2.31), (5.69, 1.18, 2.25), 1.06, 1.61, SHELL, -29, up=RIDGE)
        p.cut('pauldron', (5.4, 1.99, 1.09), (5.33, -.74, 1.41), 1.69, 2.14, SHELL, -26, down=HORN)
        p.cut('pauldron_tip', (5.64, .26, 1.47), (5.35, -1.49, 1.85), .94, 1.26, HORN, -24)
        p.cut('brow_hook', (2.93, 2.99, 2.29), (1.85, 1.06, 2.92), 1.19, 1.44, HORN, 17, down=SHELL)
        p.cut('brow_fang', (1.95, 1.48, 2.96), (1.56, -.35, 3.13), .56, .89, HORN, 28)
        p.cut('chevron', (2.73, -.34, 2.01), (4.68, -3.15, 2.16), 1.28, 1.47, HORN, -27, up=RIDGE)
        p.cut('mandible', (4.63, -2.79, 1.64), (4.02, -5.49, 2.09), 1.87, 2.07, SHELL, -28, up=HORN)
        p.cut('mandible_edge', (3.8, -2.05, 2.42), (3.93, -5.58, 2.66), .83, 1.15, HORN, 34)
        p.cut('mandible_tip', (4.31, -4.8, 2.1), (4.02, -7.25, 2.41), .76, 1.28, HORN, -25, down=SHELL)
        p.cut('jaw_hook', (3.96, -5.79, 2.19), (2.74, -4.24, 2.44), .72, 1.3, HORN, -20, up=RIDGE)
        p.cut('barb', (2.03, -6.6, .99), (2.43, -9.1, 1.6), .91, 1.41, SHELL, -24)
        p.cut('keel_bevel', (1.1, -2.2, 2.49), (1.58, -5.8, 2.8), 1.15, 1.62, SHELL, 26, up=RIDGE)
        p.cut('keel_return', (1.63, -5.12, 2.58), (.57, -10.97, 1.95), .86, 1.31, SHELL, 22)
        p.cut('ridge_bevel', (1.04, 4.1, 3.18), (.24, 10.71, 2.74), .76, 1.03, SHELL, -31, down=RIDGE)
        p.cut('spire', (.82, 9.81, 1.92), (.12, 12.72, 1.57), .48, 1.02, HORN, -17)
        p.cut('fin_bevel', (1.12, -8.41, 2.44), (.15, -12.66, 1.69), .7, 1.21, SHELL, 16, up=HORN)
        p.cut('chin_facet', (1.31, -3.16, 3.69), (.53, -8.91, 3.39), .62, .97, SHELL, 35, up=RIDGE)
    # Forehead and chin form two separate blades, parted across the hot waist.
    for name, center, size, mat, pitch in [
        ('crest_socket', (0, 3.4, 2.22), (2.74, 4.74, 2.36), SHELL, 8),
        ('crest', (0, 6.46, 2.39), (2.17, 6.35, 2.53), HORN, -8),
        ('crest_facet', (0, 6.8, 3.19), (1.55, 6.18, 1.51), SHELL, -10),
        ('crest_ridge', (0, 5.51, 3.94), (.76, 5.14, 1.05), HORN, -7),
        ('crown', (0, 9.38, 1.96), (1.47, 4.21, 1.96), SHELL, -15),
        ('crown_edge', (0, 10.4, 2.48), (.83, 3.86, 1.07), HORN, -16),
        ('crown_tip', (0, 12.18, 1.66), (.47, 1.88, .89), RIDGE, -14),
        ('chin', (0, -5.7, 2.09), (3.09, 6.29, 2.8), HORN, 9),
        ('chin_cap', (0, -3.21, 3), (2.62, 2.48, 2.36), SHELL, 29),
        ('chin_ridge', (0, -5.75, 3.71), (1.94, 5.68, 1.52), HORN, 10),
        ('chin_edge', (0, -6.6, 4.18), (.78, 5, .85), SHELL, 12),
        ('fin', (0, -9.1, 2.05), (2.02, 4.58, 2.24), HORN, 15),
        ('fin_edge', (0, -9.86, 2.97), (1.21, 3.96, 1.19), SHELL, 21),
        ('fin_tip', (0, -11.86, 1.84), (.66, 2.46, 1.21), HORN, 21),
    ]:
        s.box(name, center, size, mat, (pitch, 0, 0))
    harness(shield)


def harness(shield):
    back = shield.bone('rear_liner')
    back.box('arm_pad', (0, .08, -.91), (4.2, 13.86, .65), HORN)
    back.box('pad_inlay', (0, -.29, -1.13), (3.36, 12.64, .36), SHELL)
    grip = shield.bone('transverse_grip', (0, 3.7, -3.9))
    grip.box('crossbar', (0, 3.7, -3.9), (5.56, .98, 1.04), HIDE, (14, 0, 0))
    for side in (-1, 1):
        p = back.frame(mirror=(side, 1, 1))
        p.cut('pad_border', (2.16, 5.88, -.86), (2.16, -6.2, -.89), .53, .69, SHELL, 22, up=RIDGE)
        p.cut('top_brace', (.46, 9.6, -.14), (3.58, 3.11, -.79), .97, .81, HORN, 24)
        p.cut('heel_brace', (.68, -9.53, -.09), (3.28, -4.07, -.82), 1.09, .75, HORN, -23)
        p.cut('rim_brace', (3.02, 2.8, -.96), (5.08, .84, -.78), 1.06, .86, RIDGE, 15)
        p.cut('rim_brace', (5.07, 1.21, -.78), (3.35, -3.63, -.91), 1.13, .88, SHELL, 24)
        g = grip.frame(mirror=(side, 1, 1))
        g.box('grip_foot', (2.87, 3.7, -1.05), (1.46, 2.35, 1.16), HORN, (0, 0, -11))
        g.box('stanchion', (2.91, 3.7, -2.66), (.92, 1.39, 3.35), IRON, (0, 5, 0))
        g.box('socket', (2.82, 3.7, -3.91), (1.12, 1.39, 1.47), HORN, (11, 0, 0))
        g.box('grip_ferrule', (2.13, 3.7, -3.9), (.4, 1.2, 1.28), IRON, (14, 0, 0))
        g.box('grip_bolt', (2.89, 3.73, -4.64), (.66, .66, .39), IRON, (0, 0, 45))
    for which, y in [('wrist', -1.56), ('forearm', -5.12)]:
        cuff = shield.bone(which + '_cuff', (0, y, -1)).frame((0, y, 0))
        for side in (-1, 1):
            p = cuff.frame(mirror=(side, 1, 1))
            p.box('strap_anchor', (2.67, 0, -1.16), (1.31, 1.78, 1.28), IRON)
            p.box('strap_side', (2.65, 0, -2.67), (.67, 1.31, 3.09), HIDE, (0, 4, 0))
            p.box('strap_bend', (2.05, 0, -4.55), (.68, 1.31, 2.01), HIDE, (0, 45, 0))
        cuff.box('strap_bridge', (0, 0, -5.16), (3.22, 1.31, .64), HIDE)
        cuff.box('strap_tail', (-.68, 0, -5.52), (1.44, 1.03, .35), HIDE)
        for sign in (-1, 1):
            cuff.box('buckle', (.34, sign*.77, -5.49), (1.91, .33, .49), IRON)
            cuff.box('buckle', (.34 + sign*.8, 0, -5.49), (.32, 1.57, .48), IRON)
        cuff.box('tongue', (.72, 0, -5.61), (1.18, .31, .36), IRON)


def stock(root):
    # Short shouldered butt, stepped scutes and a separate raked firing grip.
    p = root.bone('carapace_stock', (14, 0, 0))
    p.drum('butt', .34, 1.96, 1.31, HORN, west=SLIME)
    p.box('heel', (.28, 0, 0), (.56, 1.51, 1.51), SLIME, (45, 0, 0))
    p.box('tang', (2.43, 0, 0), (2.44, 1.55, 1.56), SHELL, (45, 0, 0))
    p.box('butt_band', (3.05, 0, 0), (.67, 1.83, 1.83), IRON, (45, 0, 0))
    p.box('stock', (8.98, 0, 0), (11.6, 1.61, 1.61), HORN, (45, 0, 0))
    for angle in (0, 90, 180, 270):
        q = p.frame(turn=(angle, 0, 0))
        q.cut('heel_scute', (.38, 1.3, 0), (2.34, .76, 0), .64, 1.26, SHELL, 14)
        q.cut('stock_root', (3.48, .72, 0), (8.42, 1.04, 0), .79, 1.11, SHELL, 22)
        q.cut('stock_scale', (6.75, .63, 0), (10.12, 1.38, 0), .81, 1.18, SHELL, 25, up=RIDGE)
        q.cut('stock_spine', (9.15, .74, 0), (12.47, 1.57, 0), .91, 1.32, HORN, 30, south=RIDGE)
        q.cut('stock_throat', (11.04, .64, 0), (13.83, 1.29, 0), .89, 1.48, SHELL, 22)
    p.box('neck', (13.78, 0, 0), (1.42, 2.16, 2.16), SHELL, (45, 0, 0))
    p.drum('stock_collar', 13.82, 14.59, 1.67, IRON)
    p.box('wrist', (16.24, 0, 0), (3.98, 1.71, 1.72), HIDE, (14, 0, 0))
    g = root.bone('pistol_grip', (14.77, -2.65, 0)).frame((-1.43, 0, 0))
    g.cut('grip', (16.98, -.14, 0), (15.26, -5.11, 0), 1.61, 1.71, HIDE, 9)
    g.cut('backstrap', (16.21, -.47, 0), (14.72, -4.96, 0), .47, 1.73, HORN)
    g.box('palm_stop', (15.21, -5, 0), (2.36, .85, 2.16), SHELL, (0, 0, -18), down=HORN)
    g.box('heel_cap', (15.12, -5.38, 0), (1.88, .45, 1.76), IRON, (0, 0, -18))
    g.cut('guard_bow', (20.55, -2.64, 0), (19.25, -3.89, 0), .58, 1.01, SHELL)
    g.cut('knuckle_guard', (19.41, -3.82, 0), (16.19, -3.51, 0), .46, .89, IRON)
    g.cut('trigger', (18.84, -.67, 0), (18.27, -2.17, 0), .42, .65, IRON)
    g.cut('trigger_shoe', (18.33, -1.98, 0), (18.58, -2.53, 0), .41, .65, IRON)


def breech(root):
    p = root.bone('breech', (19, 0, 0))
    p.drum('guard', 18.02, 19.44, 3.53, SHELL, west=HORN)
    p.drum('collar', 19.26, 20.23, 3.19, HORN)
    p.box('receiver', (27.3, 0, 0), (14.5, 3.89, 4.49), HORN)
    p.drum('lock', 33.94, 37.35, 2.94, SHELL, east=IRON)
    p.drum('recoil_plate', 36.98, 37.96, 2.79, HORN, east=IRON)
    # Upper and lower prongs split away from a pinched waist. Leave daylight
    # between the fork and receiver all the way to the locking collar.
    for sign, label in [(1, 'dorsal'), (-1, 'ventral')]:
        q = p.bone(label + '_horn_guard', (21.7, sign*2.37, 0)).frame(mirror=(1, sign, 1))
        q.cut('shoulder', (18.71, 2.36, 0), (23.35, 2.56, 0), 1.94, 3.78, SHELL, 13)
        q.cut('thorn', (20.28, 2.46, 0), (22.63, 4.17, 0), 1.48, 2.24, HORN, 23, up=RIDGE)
        q.cut('thorn_tip', (22.11, 3.98, 0), (24.25, 4.77, 0), .7, 1.37, SHELL, 26, up=RIDGE)
        q.cut('elbow', (22.35, 2.3, 0), (26.8, 3.23, 0), 2.01, 3.33, HORN, 9)
        q.cut('sweep', (25.24, 2.93, 0), (29.13, 4.73, 0), 2.26, 2.81, SHELL, 16, down=HORN)
        q.cut('guard_hook', (28.17, 4.58, 0), (31.84, 5.36, 0), 1.67, 2.29, HORN, 19)
        q.cut('guard_blade', (30.89, 5.23, 0), (34.02, 5.48, 0), 1.05, 1.63, SHELL, 20)
        q.cut('guard_tip', (33.04, 5.56, 0), (35.54, 5.27, 0), .47, .88, SLIME, 20)
        q.cut('guard_hook_tip', (33.1, 4.98, 0), (35.62, 5.27, 0), .38, .68, HORN, 18)
        q.cut('slime_crown', (26.04, 4.23, 0), (29.72, 5.61, 0), 1.02, 2.11, SLIME, 10)
        q.cut('slime_lip', (29.12, 5.51, 0), (32.16, 5.92, 0), .84, 1.94, SLIME, 14)
        q.cut('slime_fang', (31.6, 5.94, 0), (34.17, 5.63, 0), .58, 1.15, SLIME, 16)
        q.cut('breech_ridge', (25.16, 1.82, 0), (33.96, 2.41, 0), .88, 2.61, SHELL, 11)
        q.cut('locking_claw', (31.17, 2.14, 0), (36.42, 3.12, 0), 1.09, 2.74, SHELL, 17, up=RIDGE)
        for side in (-1, 1):
            r = q.frame(mirror=(1, 1, side))
            r.cut('guard_bevel', (21.34, 1.94, 1.96), (27.46, 3.27, 1.44), 1.12, 1.22, SHELL, -29, up=RIDGE)
            r.cut('horn_lamina', (26.1, 3.48, 1.36), (30.92, 4.92, 1.18), .79, .89, HORN, -20, up=RIDGE)
            r.cut('horn_pocket', (27.04, 4.34, 1.42), (30.49, 5.42, 1.08), .78, .65, SLIME, -24)
            r.cut('collar_facet', (18.78, 2.42, 1.66), (22.58, .95, 2.7), 1.08, 1.61, HORN, 24)
            r.cut('visor', (21.74, 1.48, 2.13), (28.39, 1.08, 2.25), 1.15, 1.61, SHELL, 25, up=RIDGE)
            r.cut('slide', (26.84, .99, 2.12), (34.19, 1.67, 2.25), 1.42, 1.41, SHELL, 21)
            r.cut('ridge', (30.75, 1.64, 2.55), (36.81, 2.21, 2.13), .93, 1.13, HORN, 31, up=RIDGE)
            r.cut('sight', (34.06, 1.21, 2.47), (36.91, 1.67, 2.29), 1.18, 1.33, SHELL, -26)
    for side in (-1, 1):
        q = p.frame(mirror=(1, 1, side))
        q.cut('blast_gland', (19.35, -.32, 3.06), (24.07, .19, 2.45), 1.66, .83, SLIME, 5)
        q.cut('gland_tail', (23.64, .14, 2.61), (27.52, .04, 2.4), .75, .56, SLIME)
        q.cut('breech_fin', (18.88, -1.21, 2.88), (23.27, -.63, 3.05), .89, 1.02, HORN, -30, down=RIDGE)
        q.cut('breech_fin', (18.71, .46, 3.31), (22.31, 1.18, 2.84), .69, 1.11, SHELL, 26)
        q.cut('runner', (26.36, 0, 2.18), (36.86, .08, 2.9), .81, .88, HORN, 21, up=RIDGE)
        q.cut('hinge_cheek', (34.1, -1.57, 2.14), (37.42, -3.52, 2.42), 1.58, 1.15, HORN, 18)
    p.box('hinge_block', (36.41, -2.84, 0), (2.21, 1.73, 4.8), SHELL)
    p.box('hinge_axle', PIN, (1.58, 1.58, 6.16), IRON, (0, 0, 45))
    for side in (-1, 1):
        p.box('hinge_cap', (37.5, -3.45, 3.08*side), (1.63, 1.63, .48), SHELL, (0, 0, 23))
        p.box('hinge_bolt', (37.5, -3.45, 3.38*side), (.94, .94, .37), IRON, (0, 0, 45))


def cylinder(barrel):
    p = barrel.bone('rotary_shell_cylinder', (39, 0, 0))
    p.drum('drum', 37.94, 40.57, 2.73, IRON, west=HORN)
    p.drum('ratchet', 39.88, 40.43, 2.86, HORN)
    p.box('ejector', (37.89, 0, 0), (.54, 1.06, 1.06), IRON, (45, 0, 0))
    for angle in range(0, 360, 60):
        q = p.frame(turn=(angle, 0, 0))
        q.box('shell', (38.08, 1.76, 0), (.62, 1.14, 1.14), IRON, (45, 0, 0))
        q.box('primer', (37.74, 1.76, 0), (.31, .64, .64), SLIME, (45, 0, 0))
        q.box('flute', (38.92, 2.62, 0), (1.81, .45, .96), SHELL)
    barrel.box('hinge_lug', (38.99, -2.99, 0), (3.56, 1.55, 3.72), HORN, (0, 0, 13))
    barrel.box('trunnion', (40.66, -2.12, 0), (1.85, 2.58, 4.18), SHELL, (0, 0, 9))


def heat_core(barrel):
    p = barrel.bone('barrel_core', (40.5, 0, 0))
    p.drum('throat', 40.42, 41.35, 2.72, HORN)
    p.drum('blast_reservoir', 41.07, 48.05, 2.13, SLIME)
    p.drum('clamp', 47.71, 49.24, 2.28, HORN)
    p.box('inner_barrel', (55.63, 0, 0), (13.02, 1.93, 1.93), IRON, (45, 0, 0))
    for angle in range(0, 360, 90):
        q = p.frame(turn=(angle, 0, 0))
        q.cut('vein', (40.86, 2.15, 0), (45.85, 1.93, 0), .86, 2.29, SLIME)
        q.cut('hot_bore', (48.97, 1.18, 0), (61.93, .94, 0), .49, 1.53, SLIME)
        q.cut('fissure', (49.06, 1.34, 0), (53.01, 1.04, 0), .78, 1.98, SLIME)
    for side in (-1, 1):
        q = p.frame(mirror=(1, 1, side))
        q.cut('tendon', (43.65, .01, 2.17), (48.76, .55, 2.28), .74, .64, HORN, -15)
        q.cut('muzzle_rib', (49.21, .26, 2.12), (56.19, -.08, 1.17), .81, .69, HORN, 22, up=RIDGE)
        q.cut('muzzle_rib', (55.85, -.06, 1.17), (62.41, .26, 1.39), .64, .59, HORN, 18)
        q.cut('gill_spur', (39.96, -2.69, 1.35), (42.66, -3.48, 1.2), .78, 1.24, HORN, -17, up=RIDGE)
    p.cut('dorsal_knot', (46.96, 2.23, 0), (49.09, 2.89, 0), 1.24, 2.26, SHELL, 13)
    p.cut('dorsal_facet', (48.38, 2.8, 0), (53.77, 1.23, 0), .83, 1.49, HORN, 23, up=RIDGE)
    p.cut('top_edge', (52.72, 1.31, 0), (62.52, 1.51, 0), .65, 1.33, SHELL, 15)
    # Swept, underslung bayonet dies into the step just behind the crown.
    blade = barrel.bone('underslung_bayonet', (48.67, -2.08, 0))
    blade.cut('heel', (46.61, -2.02, 0), (48.91, -3.14, 0), 1.53, 2.72, HORN, 12)
    blade.cut('blade_root', (48.1, -2.9, 0), (53.64, -1.59, 0), 1.55, 2.63, SHELL, 14)
    blade.cut('blade', (51.27, -2.09, 0), (58.06, -1.19, 0), 1.14, 1.76, HORN, 17)
    blade.cut('spine', (55.22, -1.26, 0), (62.1, -1.41, 0), .83, 1.53, SHELL, -14)
    blade.cut('cutting_edge', (48.04, -3.71, 0), (53.14, -2.58, 0), .72, 1.44, RIDGE, 23)
    blade.cut('cutting_edge', (52.67, -2.71, 0), (58.68, -1.48, 0), .58, 1.02, RIDGE, 24)
    for side in (-1, 1):
        q = blade.frame(mirror=(1, 1, side))
        q.cut('flank', (47.94, -2.71, 1.42), (52.66, -2.22, 1.16), .84, .79, HORN, -33, up=RIDGE)


def radiators(barrel):
    # Each lamella hinges at its muzzle end, around its own tangential axis.
    # Its motion is baked into one ZYX endpoint in the break-action frame.
    tracks = []
    for angle, side in [(45, 'upper_near'), (135, 'lower_near'),
                        (225, 'lower_far'), (315, 'upper_far')]:
        radial = barrel.frame(turn=(angle, 0, 0))
        for bank, pivot, flare in [('aft', (48.12, 2.37, 0), 34),
                                   ('fore', (61.88, 1.48, 0), 21)]:
            name = 'radiator_' + bank + '_' + side
            p = radial.bone(name, pivot)
            swing = radial.axes @ matrix_zyx(0, 0, -flare) @ radial.axes.T
            tracks.append((name, 'rotation', angles(swing)))
            if bank == 'aft':
                p.cut('haunch', (37.86, 3.03, 0), (41.46, 2.69, 0), 1.16, 3.92, SHELL)
                p.cut('vent_plate', (40.03, 2.74, 0), (48.42, 2.27, 0), .91, 2.61, HORN)
                p.cut('horn_ridge', (38.1, 3.69, 0), (43.47, 2.79, 0), .86, 2.41, SHELL, 11, up=RIDGE)
                p.cut('vent_barb', (38.06, 3.88, 0), (40.27, 3.53, 0), .73, 1.46, HORN, 23)
                p.cut('vent_bevel', (43.01, 2.77, 0), (47.96, 2.81, 0), .77, 2.66, SHELL, 8)
                p.cut('ridge_tip', (45.89, 2.76, 0), (48.71, 3.17, 0), .69, 1.48, RIDGE, 17)
                p.box('pivot', pivot, (1.27, 1.09, 3.22), HORN, (0, 0, 22))
            else:
                p.cut('shutter', (49.04, 2.43, 0), (54.73, 1.38, 0), .94, 2.34, HORN, 6)
                p.cut('shutter_tip', (49.12, 3.04, 0), (52.86, 1.87, 0), .93, 1.94, SHELL, 12, up=RIDGE)
                p.cut('lance_plate', (52.77, 1.58, 0), (61.98, 1.43, 0), .77, 1.63, SHELL, 7)
                p.cut('fluting', (51.52, 2.28, 0), (56.58, 1.53, 0), .62, 1.46, HORN, 14)
                p.cut('crown_bevel', (57.21, 1.46, 0), (62.11, 1.93, 0), .58, 1.3, HORN, 9, up=RIDGE)
                p.box('muzzle_pin', pivot, (1.12, 1.07, 2.14), HORN, (0, 0, 19))
    barrel.project.pose('wyverns_fire', tracks)


def muzzle(barrel):
    c = barrel.bone('muzzle_crown', (62.22, 0, 0))
    # Eight jaws encircle an open bore. The piston retracts through the collar.
    for angle in range(0, 360, 45):
        q = c.frame(turn=(angle, 0, 0))
        q.box('crown', (62.73, 1.48, 0), (1.68, 1.16, 1.72), SHELL, east=HORN)
        q.box('liner', (63.64, 1.24, 0), (.93, .67, 1.31), IRON, east=HORN)
        if angle % 90 == 0:
            q.cut('muzzle_tooth', (61.41, 1.99, 0), (63.41, 2.32, 0), .63, 1.42, HORN, 14, up=RIDGE)
            q.cut('muzzle_tooth', (63.09, 2.26, 0), (64.46, 1.51, 0), .68, 1.14, SLIME, 17)
    w = barrel.bone('wyrmstake_spike', (63.5, 0, 0))
    w.drum('piston', 54.71, 64.31, .74, HORN)
    w.box('stake_neck', (64.41, 0, 0), (1.53, 1.49, 1.49), SLIME, (45, 0, 0))
    w.box('stake_point', (65.82, 0, 0), (2.28, 1.23, 1.23), SLIME, (45, 0, 0))
    w.box('stake_tip', (67.21, 0, 0), (1.58, .63, .63), SLIME, (45, 0, 0))
    for angle in (0, 90, 180, 270):
        q = w.frame(turn=(angle, 0, 0))
        q.cut('barb', (64.48, 1.04, 0), (66.71, .55, 0), .48, .88, SLIME, 16, down=HORN, south=SHELL)
        q.cut('rib', (59.12, .71, 0), (64.31, .71, 0), .32, .58, IRON)
    barrel.project.pose('wyrmstake_thrust', [('wyrmstake_spike', 'position', (STROKE, 0, 0))])


def gunlance(project):
    root = Part(project, (-15, 0, 0)).bone('gunlance_root', (14.77, -2.65, 0))
    stock(root)
    breech(root)
    barrel = root.bone('break_action', PIN)
    cylinder(barrel)
    heat_core(barrel)
    radiators(barrel)
    muzzle(barrel)
    project.pose('break_action_reload', [
        ('break_action', 'rotation', (0, 0, -BREAK)),
        ('rotary_shell_cylinder', 'rotation', (INDEX, 0, 0)),
    ])
    project.pose('drawn_combat', [
        ('gunlance_root', 'rotation', (9, -10, 26)),
        ('shield_root', 'rotation', (-6, 43, -6)),
        ('shield_root', 'position', (4, 6.7, 0)),
    ])


def font(size, face='DIN Alternate Bold'):
    for path in (Path('/System/Library/Fonts/Supplemental') / (face+'.ttf'),
                 Path('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'),
                 Path('C:/Windows/Fonts/arialbd.ttf')):
        if path.is_file():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default(size=size)


def contact_sheet():
    scene = BBScene(MODEL)
    roots = scene.bb['outliner']
    by_name = {scene.groups[n['uuid']]['name']: n for n in roots}
    gun = [by_name['gunlance_root']]
    shield_only = [by_name['shield_root']]

    def pose(nodes, clip=None):
        scene.bb['outliner'] = nodes
        return scene.collect_quads(clip, 1)

    rest = pose(roots)
    pair = pose(roots, 'drawn_combat')
    shield_view = pose(shield_only)
    profile = pose(gun)
    opened = pose(gun, 'break_action_reload')
    hot = pose(gun, 'wyverns_fire')
    stake = pose(gun, 'wyrmstake_thrust')
    scene.bb['outliner'] = roots
    for name, (_, pts) in [('Edit', rest), ('Gunlance', profile), ('Shield', shield_view),
                           ('Drawn', pair), ('Reload', opened), ('Vents', hot), ('Thrust', stake)]:
        print(f'{name:10} {len(pts)//8:3} cubes   XYZ in BB {xyz(np.ptp(pts, axis=0))}')

    ink = (20, 28, 42)
    paper = (205, 216, 222)
    slate = (181, 198, 208)
    quiet = (67, 87, 105)
    amber = (255, 143, 42)
    sheet = Image.new('RGB', (3000, 2180), ink)
    draw = ImageDraw.Draw(sheet)

    def text(x, y, copy, size, color, align='lm', face='DIN Alternate Bold'):
        draw.text((x, y), copy, font=font(size, face), anchor=align, fill=color)

    def shot(data, rect, view, bg=paper, margin=1.08, crop=None):
        x, y, w, h = rect
        spec = dict(view=view, res=[w*2, h*2], margin=margin)
        im = rasterize_scene(scene, *data, spec, bg_rgb=bg, fixed_pts=crop)
        sheet.paste(im.resize((w, h), Image.Resampling.LANCZOS), (x, y))

    def panel(rect, number, name, detail, bg=paper):
        x, y, w, h = rect
        draw.rectangle((x, y, x+w-1, y+h-1), fill=bg)
        draw.rectangle((x+24, y+20, x+72, y+58), fill=ink)
        text(x+48, y+39, number, 24, amber, 'mm')
        text(x+90, y+39, name, 34, ink)
        text(x+w-25, y+40, detail, 24, quiet, 'rm')
        return x+10, y+71, w-20, h-83

    draw.rectangle((36, 30, 47, 113), fill=amber)
    text(74, 74, 'LIGHTBREAK GUNLANCE', 74, '#f2f5f6', face='DIN Condensed Bold')
    text(844, 56, 'RAGING BRACHYDIOS', 31, amber)
    text(844, 96, 'MONSTER HUNTER WORLD  /  ICEBORNE', 24, '#b6c7d3')
    for i, (_, swatch) in enumerate(PALETTE):
        x = 1816 + i*72
        draw.rectangle((x, 49, x+64, 95), fill=swatch, outline='#647085', width=2)
    text(2289, 54, '29   /   W1    SILHOUETTE', 35, '#f2f5f6')
    text(2289, 96, f'{len(scene.elements)} CUBES     {len(scene.groups)} BONES     6 FLAT COLORS', 24, '#b6c7d3')

    hero = panel((36, 144, 1400, 944), '01', 'Drawn combat', 'THREE-QUARTER', slate)
    shot(pair, hero, (.27, .16, 1), slate, 1.055)
    front = panel((1448, 144, 512, 944), '02', 'Shield front', '+Z')
    shot(shield_view, front, 'south', margin=1.045)
    panel((1972, 144, 992, 944), '03', 'Shield rear', '−Z    /    GRIP AND CUFFS')
    shot(shield_view, (1982, 215, 482, 861), 'north', margin=1.045)
    shot(shield_view, (2470, 215, 484, 861), (.96, -.56, -.78), margin=1.045)

    side = panel((36, 1100, 1650, 435), '04', 'Gunlance', 'SIDE PROFILE')
    shot(profile, side, 'south', margin=1.055)
    load = panel((1698, 1100, 1266, 635), '05', 'Break-action reload', f'{BREAK}°   /   OPEN')
    shot(opened, load, (-.12, .43, 1), margin=1.055)
    fire = panel((36, 1547, 1650, 597), '06', "Wyvern’s Fire", 'RADIATORS OPEN', slate)
    shot(hot, fire, (.045, .42, 1), slate, 1.055)

    # Tight orthographic crops use the same transformed quads as the full poses.
    for x, w, label in [(1698, 506, 'Cylinder'), (2216, 748, 'Wyrmstake')]:
        draw.rectangle((x, 1747, x+w-1, 2143), fill=slate)
        text(x+24, 1784, label, 31, ink)
    text(2182, 1784, f'{INDEX}°   /   INDEX', 23, quiet, 'rm')
    text(2940, 1784, f'+{STROKE} BB   /   EXTENDED', 23, quiet, 'rm')
    drum_center = np.array([24.7, -.75, 0])
    shot(opened, (1698, 1820, 506, 324), (-.14, 1, .72), slate, 1,
         drum_center + np.array([[-6, -3, -3], [6, 3, 3], [-6, 3, -3], [6, -3, 3]]))
    shot(stake, (2216, 1820, 748, 324), (.42, .2, 1), slate, 1.05,
         np.array([[43, -3, -3], [61, 3, 3], [43, 3, 3], [61, -3, -3]]))
    SHEET.parent.mkdir(exist_ok=True)
    sheet.save(SHEET)


def main():
    model = Project()
    shield(model)
    gunlance(model)
    minimum = min(min(np.subtract(c['to'], c['from'])) for c in model.cubes)
    print(f'{len(model.cubes)} cubes, {len(model.groups)} bones, minimum edge {minimum:.3f} BB')
    model.save()
    contact_sheet()


if __name__ == '__main__':
    main()
