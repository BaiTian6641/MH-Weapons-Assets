#!/usr/bin/env python3
"""Aether Pike | W1 silhouette study. Requires NumPy and Pillow.

Run from any directory. Geometry is authored in BB units with the pike along
+Y, the shield facing +Z, and both grip pivots on their respective hand axes.
The two pose clips are static bookmarks. The separate stroke clip isolates
the sleeve travel for inspection.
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
MODEL = ROOT / 'Model/Gogmazios_Lance_W1.bbmodel'
SHEET = ROOT / 'Preview/w1_silhouette_sheet.png'
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / '_inputs'))
from preview_bbmodel_fast import BBScene, FACES, matrix_zyx, rasterize_scene

PALETTE = {
    'oiled_iron': '#272633',
    'abyss_indigo': '#33447b',
    'iron_edge': '#62687b',
    'tarnished_gold': '#997349',
    'charred_leather': '#503c3c',
    'fire_blast': '#fa6516',
}
IRON, BLUE, EDGE, GOLD, HIDE, FIRE = range(6)
ZERO = (0, 0, 0)
I = np.eye(3)
SHIELD = np.array([-7.5, 16., 0.])
LANCE = np.array([9., 0., 0.])
GRIP = (0, 4.3, -4.42)
HAND = (0, 12.15, 0)
STROKE = 12.


def uid(path):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'armory/22/aether-pike/w1/' + path))


def vec(a):
    return np.round(a, 6).tolist()


def rx(a):
    return matrix_zyx(a, 0, 0)


def ry(a):
    return matrix_zyx(0, a, 0)


def rz(a):
    return matrix_zyx(0, 0, a)


def angles(r):
    """Resolve the composed local frame to the editor's ZYX Euler order."""
    y = math.asin(np.clip(-r[2, 0], -1., 1.))
    if abs(math.cos(y)) < 1e-7:
        x, z = math.atan2(-r[1, 2], r[1, 1]), 0.
    else:
        x = math.atan2(r[2, 1], r[2, 2])
        z = math.atan2(r[1, 0], r[0, 0])
    return vec(np.degrees([x, y, z]))


def swatches():
    result = []
    for n, (label, rgb) in enumerate(PALETTE.items()):
        buf = io.BytesIO()
        Image.new('RGB', (16, 16), rgb).save(buf, 'PNG')
        result.append(dict(name=label + '.png', uuid=uid(label), id=str(n),
                           uv_width=16, uv_height=16, width=16, height=16,
                           internal=True, path='', visible=True, file_format='png',
                           render_mode='emissive' if n == FIRE else 'default',
                           source='data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode()))
    return result


class Rig:
    def __init__(self):
        self.roots, self.elements, self.clips = [], [], []
        self.bones, self.children = {}, {}

    def bone(self, name, base, pivot=ZERO, parent=None):
        items = self.roots if parent is None else self.children[parent]
        self.children[name] = []
        items.append(dict(uuid=uid(name), isOpen=False, children=self.children[name]))
        self.bones[name] = dict(name=name, uuid=uid(name), origin=vec(base + pivot),
                                rotation=ZERO, autouv=0, export=True, locked=False,
                                isOpen=False, visibility=True)
        return Frame(self, name, base)

    def clip(self, name, channels):
        tracks = {}
        for bone, channel, values in channels:
            track = tracks.setdefault(uid(bone), dict(type='bone', name=bone, keyframes=[]))
            for time, value in enumerate(values):
                track['keyframes'].append(dict(
                    uuid=uid(f'{name}/{bone}/{channel}/{time}'), time=time, channel=channel,
                    data_points=[dict(zip('xyz', map(str, vec(value))))], interpolation='linear'))
        self.clips.append(dict(name=name, uuid=uid(name), loop='hold', length=1,
                               snapping=1, override=True, animators=tracks))

    def save(self):
        bb = dict(meta=dict(format_version='5.0', model_format='free', box_uv=False),
                  name=MODEL.stem, model_identifier='gogmazios_lance_w1',
                  resolution=dict(width=16, height=16), textures=swatches(),
                  elements=self.elements, groups=list(self.bones.values()),
                  outliner=self.roots, animations=self.clips)
        MODEL.parent.mkdir(exist_ok=True)
        MODEL.write_text(json.dumps(bb, indent=2), encoding='utf-8')


class Frame:
    """Construction frame. Subframes bake into cube transforms, never extra bones."""
    def __init__(self, rig, bone, point, basis=I):
        self.rig, self.bone, self.point, self.basis = rig, bone, point, basis

    def at(self, offset=ZERO, turn=I):
        return Frame(self.rig, self.bone, self.point + self.basis @ offset, self.basis @ turn)

    def box(self, name, xyz, size, material, turn=I, **paint):
        centre = self.point + self.basis @ xyz
        half = np.array(size) * .5
        key = uid(self.bone + '/' + name)
        faces = {side: dict(uv=[1, 1, 15, 15], texture=paint.get(side, material)) for side in FACES}
        self.rig.elements.append({
            'name': name, 'type': 'cube', 'uuid': key, 'box_uv': False, 'autouv': 0,
            'origin': vec(centre), 'from': vec(centre - half), 'to': vec(centre + half),
            'rotation': angles(self.basis @ turn), 'color': material,
            'export': True, 'visibility': True, 'faces': faces})
        self.rig.children[self.bone].append(key)

    def bar(self, name, a, b, width, depth, material, lap=.12, roll=0, **paint):
        """Set local Y on the line between two attachment points."""
        d = np.subtract(b, a)
        length = np.linalg.norm(d)
        bearing = math.degrees(math.atan2(-d[0], d[1]))
        slope = math.degrees(math.asin(d[2] / length))
        self.box(name, np.add(a, b) * .5, (width, length + lap, depth), material,
                 rz(bearing) @ rx(slope) @ ry(roll), **paint)


def seal(f, name, radius):
    # Four crossed flats fill an octagon. Rims are the exposed end facets.
    for i in range(4):
        f.box(f'{name}_die_{i}', (0, 0, .12), (2*radius, .83*radius, .52 + .006*i),
              IRON, rz(45*i), east=GOLD, west=GOLD)
    # A broken lozenge stands in for the recessed hot stamp at W1.
    f.box(name+'_brand', (-.18*radius, .06, .276), (.36, .85*radius, .31), FIRE, rz(-30))
    f.box(name+'_spark', (.22*radius, -.08, .274), (.31, .46*radius, .31), FIRE, rz(-30))


def shell(rig):
    rig.bone('shield_root', SHIELD, GRIP)
    def part(name, pivot=ZERO):
        return rig.bone(name, SHIELD, pivot, 'shield_root')

    back = part('tower_frame')
    back.box('keel', (0, .35, .08), (3.75, 20.5, 2.08), IRON)
    back.box('backbone', (0, .2, -.96), (1.75, 19.7, .63), BLUE)
    for s, side in [(-1, 'port'), (1, 'starboard')]:
        back.box(side+'_liner', (s*3.1, -.25, -.33), (5.32, 18.5, 1.36), IRON, ry(8*s))
        back.bar(side+'_rail', (s*3.05, -9.6, -1.14), (s*3.3, 8.96, -1.14),
                 .96, .69, EDGE, roll=s*10)
        for i, (y, x, dy) in enumerate([(7.56, 5.2, -1.85), (-8.74, 4.9, 1.72)]):
            back.bar(f'{side}_brace_{i}', (.17*s, y, -1.06), (x*s, y+dy, -1.24), .92, .64, BLUE)
    ridge = part('carapace_spine')
    ridge.box('rib_core', (0, .4, 1.89), (2.28, 20.3, 2.15), IRON)
    ridge.box('crown_socket', (0, 9.64, 1.3), (3.05, 4.4, 2.72), IRON, rx(-9))
    for s in [-1, 1]:
        ridge.bar(f'crown_bevel_{s}', (1.38*s, 8.45, 2.67), (.28*s, 13.01, 2.13),
                  .78, 1.46, EDGE, roll=24*s)
        ridge.bar(f'crown_fin_{s}', (1.15*s, 10.1, 2.37), (.14*s, 14.62, 1.7),
                  .48, 1.05, IRON, roll=27*s)
        ridge.bar(f'heel_{s}', (s*3.28, -9.1, -.85), (s*3.56, -12.24, -.72),
                  2.81, 1.76, IRON, roll=-18*s)
        ridge.bar(f'heel_facet_{s}', (s*2.16, -10.6, .65), (s*3.31, -13.8, -.57),
                  1.03, 1.72, BLUE, roll=24*s)
        ridge.bar(f'heel_hook_{s}', (s*5.04, -10.82, -1.34), (s*3.48, -13.88, -.51),
                  1.06, 1.37, IRON, roll=21*s)
    ridge.box('crest_blade', (0, 11.19, 2.53), (1.16, 5.17, 1.29), BLUE, rx(-16) @ ry(45))
    ridge.box('crown_point', (0, 13.58, 1.94), (.4, 3.35, .56), EDGE, rx(-17) @ ry(45))
    ridge.box('lower_keel', (0, -9.37, 1.17), (2.24, 5.24, 1.92), IRON, rx(18) @ ry(45))

    plates = part('overlapping_scutes')
    runes = part('flank_medallions')
    spurs = part('flank_spikes')
    # width, elevation at the keel, lateral rake, sweep around the arm
    courses = [(6.43, 8.25, 16, 24), (7.68, 4.68, 17, 23), (8.22, .78, 15, 22),
               (7.52, -3.28, 12, 23), (6.17, -7.22, 15, 26)]
    for i, (w, y, dip, sweep) in enumerate(courses):
        for s in [-1, 1]:
            key = f'row_{i+1}_{"L" if s < 0 else "R"}'
            p = (0, y, 1.52)
            turn = ry(s*sweep) @ rz(-s*dip) @ rx(-13)
            f = plates.at(p, turn)
            # Crown of each scute tucks beneath the flared lip of the one above.
            f.box(key+'_shell', (s*(w*.5-.12), 0, 0), (w+.24, 5.42, 1.51), IRON)
            f.box(key+'_enamel', (s*(w*.5-.12), .14, .76), (w-.61, 4.44, .78), BLUE,
                  south=BLUE, down=IRON)
            f.box(key+'_lip', (s*(w*.5-.19), -2.29, .59), (w-.12, .72, .96), EDGE, rx(19))
            f.box(key+'_fold', (s*2.39, -.29, 1.19), (.91, 4.56, .86),
                  IRON, rz(s*28) @ ry(36*s), east=EDGE if s > 0 else IRON,
                  west=EDGE if s < 0 else IRON)
            f.box(key+'_gusset', (s*2.03, -1.01, 1.24), (1.13, 1.8, .66),
                  IRON, rz(-s*32) @ ry(s*40), up=GOLD)
            f.box(key+'_rim', (s*(w-.14), -.04, .02), (1.01, 4.72, 1.87), IRON,
                  rz(-s*10) @ ry(s*19), east=EDGE if s>0 else IRON)
            if s > 0:
                seat = runes.at(p, turn).at((w-1.04, -.8, 1.12))
                seal(seat, key, 1.02 if i in (0, 4) else 1.13)
            else:
                # Hooked roots grow out of the outside rim, tips sweep forward.
                tooth = spurs.at(p, turn).at((-w+.35, -.64, .83), ry(25) @ rz(57+i*8))
                reach = [2.28, 2.72, 3.04, 2.74, 2.17][i]
                tooth.box(key+'_socket', (0, .31, .04), (1.38, 1.68, 1.26), IRON, ry(40), east=EDGE)
                tooth.box(key+'_fang', (0, reach*.43, .04), (.55, reach*.73, .59), FIRE, ry(45))
                tooth.box(key+'_tip', (.14, reach*.86, .07), (.31, reach*.57, .32), FIRE,
                          rx(4) @ ry(45) @ rz(-7))

        # Separately pitched dorsal shields make the ridge stand proud of both wings.
        arm = ridge.at((0, y+.44, 2.78), rx(-15))
        arm.box(f'vertebra_{i}', (0, 0, 0), (1.66, 4.36, 1.66), BLUE, ry(45), east=EDGE)
        arm.box(f'gorget_{i}', (0, -1.54, .15), (1.88, .75, 1.88), IRON, ry(45), down=EDGE)
        arm.bar(f'thorn_{i}', (0, -.16, .73), (-.78, .11, 1.94), .63, .65, IRON, roll=45)
        arm.bar(f'spur_{i}', (-.46, .03, 1.55), (-1.38, .29, 2.96), .37, .38, FIRE, roll=45)
    # Open saddle on the high right shoulder, with a raised stop at the far end.
    rest = part('lance_rest', (4.2, 9.7, 0))
    rest.bar('saddle', (1.52, 10.65, .29), (6.18, 9.21, -1.32), .78, 1.78, HIDE)
    rest.bar('stop', (5.61, 8.01, -1.05), (6.61, 12.19, -1.44), 1.22, 1.98, IRON, roll=25)
    rest.box('stop_cap', (6.55, 11.96, -1.48), (1.32, .55, 2.06), GOLD, rz(-14) @ ry(25))
    rest.bar('left_pauldron', (-1.14, 10.64, .78), (-5.47, 8.46, -1.12), 1.73, 1.81, BLUE, roll=-22)
    rest.bar('left_horn', (-4.68, 8.7, -.96), (-5.98, 10.64, -1.68), .86, 1.23, IRON, roll=-28)
    rest.bar('horn_tip', (-5.72, 10.07, -1.56), (-6.33, 11.96, -1.79), .48, .71, EDGE, roll=-29)


def harness(rig):
    grip = rig.bone('transverse_grip', SHIELD, GRIP, 'shield_root')
    grip.box('grip_core', GRIP, (6.88, 1.14, 1.13), HIDE, rx(28))
    grip.box('grip_flat', GRIP, (6.69, 1.15, 1.12), HIDE, rx(-17))
    for s in [-1, 1]:
        grip.box(f'hand_mount_{s}', (3.14*s, 4.3, -1.54), (1.95, 2.41, .81), EDGE, rz(9*s))
        grip.box(f'hand_standoff_{s}', (3.14*s, 4.3, -3.24), (1.12, 1.48, 3.4), IRON, rx(7))
        grip.box(f'ferrule_{s}', (s*2.55, 4.3, -4.42), (.43, 1.38, 1.36), GOLD, rx(28))
        grip.box(f'knuckle_pin_{s}', (3.14*s, 4.35, -4.98), (.84, .84, .49), EDGE, rz(45))
    for i, (y, width) in enumerate([(-1.63, 2.53), (-5.94, 2.85)]):
        cuff = rig.bone(f'forearm_cuff_{i+1}', SHIELD, (0, y, -1.5), 'shield_root')
        cuff.box('arm_pad', (0, y, -1.45), (width*2, 2.06, .64), HIDE)
        for s in [-1, 1]:
            cuff.box(f'anchor_{s}', (s*width, y, -1.55), (1.55, 1.96, .89), EDGE)
            cuff.box(f'webbing_{s}', (s*width, y, -3.44), (.64, 1.47, 3.99), HIDE)
            cuff.box(f'bend_{s}', (s*(width-.49), y, -5.74), (.65, 1.47, 1.9), HIDE, ry(s*43))
        cuff.box('arch', (0, y, -6.26), (width*2-1.48, 1.47, .64), HIDE)
        cuff.box('buckle', (-.49, y, -6.36), (1.76, 1.84, .64), GOLD)
        cuff.box('tongue', (-.39, y, -6.6), (.94, 1.08, .43), IRON)
        cuff.box('catch', (-.18, y, -6.78), (.84, .38, .34), GOLD)


def link(f, key, pitch, breadth, wire):
    """Open forged link. Local Y follows the pull, local Z faces out of the loop."""
    x = (breadth-wire)*.5
    y = (pitch+wire*.78)*.5
    for s in [-1, 1]:
        f.box(f'{key}_cheek_{s}', (s*x, 0, 0), (wire, y*2, wire), EDGE,
              east=IRON if s<0 else EDGE, west=IRON if s>0 else EDGE)
        f.box(f'{key}_bow_{s}', (0, s*y, 0), (breadth, wire, wire+.03), EDGE,
              up=IRON if s<0 else EDGE, down=IRON if s>0 else EDGE)


def handle(rig):
    rig.bone('lance_root', LANCE, HAND)
    hilt = rig.bone('grip_receiver', LANCE, HAND, 'lance_root')
    # Fixed bore from 7.8 to 21.25. The tenon starts at 20 and bottoms out at 8.
    hilt.box('receiver', (0, 14.525, 0), (1.48, 13.45, 1.48), IRON)
    hilt.box('haft', HAND, (1.44, 6.67, 1.44), HIDE, ry(45))
    for i, y in enumerate([8.78, 9.32, 14.96, 15.51]):
        hilt.box(f'grip_band_{i}', (0, y, 0), (1.78, .38, 1.78),
                 GOLD if i in (0, 3) else EDGE, ry(12))
    hilt.box('receiver_mouth', (0, 20.98, 0), (2.27, .67, 2.27), EDGE, ry(22.5))
    hilt.box('mouth_ring', (0, 21.29, 0), (1.94, .42, 1.94), GOLD, ry(45))

    tail = rig.bone('pointed_butt', LANCE, (0, 8.66, 0), 'lance_root')
    tail.box('ballast', (0, 5.21, 0), (1.45, 6.54, 1.45), BLUE, ry(45))
    tail.box('counterweight', (0, 7.96, 0), (2.33, 1.38, 2.33), IRON, ry(23))
    tail.box('shoulder', (0, 7.64, 0), (2.32, .64, 2.32), EDGE, ry(45))
    for s in [-1, 1]:
        tail.bar(f'flute_{s}', (s*1.08, 7.82, 0), (s*.54, 2.25, 0), .65, 1.13, IRON, roll=s*32)
    tail.box('heel_lock', (0, 2.45, 0), (1.84, .86, 1.84), EDGE, ry(20))
    tail.box('heel_band', (0, 2.16, 0), (1.69, .45, 1.69), GOLD, ry(45))
    tail.box('chisel', (0, 1.67, 0), (1.16, 1.18, 1.16), IRON, ry(45))
    tail.box('shoe', (0, .77, 0), (.42, 1.54, .42), EDGE, ry(45))
    for s in [-1, 1]:
        tail.bar(f'heel_bevel_{s}', (s*.71, 1.97, 0), (s*.11, .29, 0), .38, .56, IRON, roll=27*s)

    cage = rig.bone('iron_cage', LANCE, (0, 18.13, 0), 'lance_root')
    orb = cage.at((0, 18.13, 0))
    for s in [-1, 1]:
        orb.box(f'pole_{s}', (0, s*2.21, 0), (2.5, .69, 2.5), IRON, ry(22.5))
        orb.box(f'cap_{s}', (0, s*2.29, 0), (2.29, .65, 2.29), EDGE, ry(67.5))
    for i in range(8):
        rib = orb.at(turn=ry(45*i))
        rib.box(f'meridian_{i}', (0, 0, 2.), (.86, 1.56, .58), IRON, west=EDGE, east=EDGE)
        for s in [-1, 1]:
            rib.bar(f'arc_{i}_{s}', (0, .64*s, 2.), (0, 2.21*s, 1.08),
                    .73, .58, IRON, lap=.24, east=EDGE)
    # Two opposed cants let the strands cross over the meridians.
    wrap = rig.bone('cage_chains', LANCE, (0, 18.13, 0), 'lance_root')
    for k in [-1, 1]:
        belt = wrap.at((0, 18.13 + k*.78, 0), rz(k*15) @ rx(-3))
        for i in range(8):
            mount = belt.at(turn=ry(45*i + k*14)).at((0, 0, 2.245), rz(-90))
            link(mount.at(turn=ry(-8 if i%2==0 else 69)), f'wrap_{k}_{i}', 1.76, 1.25, .36)

    chain = rig.bone('shaft_chain', LANCE, (2.6, 16.23, 0), 'lance_root')
    a, b = np.array([1.52, 2.66, 0]), np.array([2.81, 16.28, 0])
    chain.bar('tail_eye', (.56, 2.32, 0), a, .63, .62, IRON, .39)
    chain.bar('upper_eye', (1.17, 16.57, 0), b, .72, .76, IRON, .36)
    pitch = np.linalg.norm(b-a)/9
    for i in range(9):
        mount = chain.at(a + (b-a)*((i+.5)/9), rz(-math.degrees(math.atan2(*(b-a)[:2]))))
        link(mount.at(turn=ry(8 if i%2==0 else 81)), f'pull_{i}', pitch, 1.13, .32)


def fork(rig):
    slide = rig.bone('telescoping_shaft', LANCE, (0, 20, 0), 'lance_root')
    slide.box('inner_tube', (0, 28.52, 0), (1.14, 17.04, 1.14), BLUE, east=IRON, west=IRON)
    slide.box('inner_spline', (0, 28.52, 0), (.95, 17.04, .95), IRON, ry(45))
    slide.box('neck', (0, 35.71, 0), (1.81, 4.19, 1.81), IRON, ry(45))
    slide.box('tenon_stop', (0, 34.02, 0), (1.72, .46, 1.72), GOLD, ry(21))
    for s in [-1, 1]:
        slide.bar(f'brace_{s}', (s*.52, 33.94, 0), (s*1.56, 37.43, 0),
                  1.02, 1.79, BLUE, roll=22*s)

    ring = rig.bone('split_ring_guard', LANCE, (0, 42.1, 0), 'telescoping_shaft')
    blades = rig.bone('twin_blades', LANCE, (0, 46.45, 0), 'telescoping_shaft')
    stamps = rig.bone('ring_tip_seals', LANCE, (0, 42.1, 0), 'telescoping_shaft')
    ring.box('boss', (0, 37.52, 0), (2.76, 2.29, 2.76), IRON, ry(45))
    ring.box('socket', (0, 37.5, 0), (2.79, 1.04, 2.79), EDGE, ry(45))
    ring.box('lock', (0, 37.48, 1.93), (1.04, 1.04, .49), GOLD, rz(45))
    ring.box('keystone', (0, 38.72, 0), (1.08, 1.84, 1.08), IRON, ry(45))
    ring.box('pilot', (0, 39.82, 0), (.4, 1.86, .4), FIRE, ry(45))

    for s, side in [(-1, 'left'), (1, 'right')]:
        hub = ring.at((0, 42.1, 0))
        # A swept open arc with separate inner iron and outer indigo faces.
        for i in range(8):
            arc = hub.at(turn=rz(s*(i+.5)*19.25))
            arc.box(f'{side}_arc_{i}', (0, -5, 0), (1.96, 1.37, 1.86), IRON,
                    north=BLUE, south=BLUE)
            arc.box(f'{side}_tyre_{i}', (0, -5.51, 0), (2.01, .52, 2.09), BLUE,
                    south=EDGE, north=EDGE, down=IRON)
        for i, deg in enumerate([57, 105, 137]):
            fang = hub.at(turn=rz(s*deg)).at((0, -4.58, 0))
            d = [2.18, 2.41, 1.96][i]
            fang.box(f'{side}_tooth_{i}', (0, .51, 0), (.67, 1.32, .7), IRON,
                     rz(-11*s) @ ry(45), east=EDGE)
            fang.box(f'{side}_barb_{i}', (.13*s, d-.78, 0), (.33, 1.56, .37),
                     FIRE if i==0 else EDGE, rz(9*s) @ ry(45))
        for i, deg in enumerate([47, 92]):
            bolt = hub.at(turn=rz(s*deg))
            bolt.box(f'{side}_lug_{i}', (0, -5.92, 0), (.94, 1.08, 1.0), IRON, ry(45))
            bolt.box(f'{side}_rivet_{i}', (0, -6.32, 0), (1.29, .48, 1.36), EDGE, ry(23))
        die = stamps.at((s*3.53, 45.59, 0), ry(21*s))
        die.box(side+'_pauldron', (0, 0, .04), (2.17, 2.13, 2.09), IRON, rz(32*s))
        seal(die.at((0, 0, 1.04)), side, 1.25)

        # Dog-leg at the tang, parallel cutting lengths and a long asymmetric point.
        blades.bar(side+'_tang', (s*3.45, 45.63, 0), (s*2.18, 47.53, 0),
                   1.63, 1.77, IRON, .63, roll=s*17)
        blades.box(side+'_flat', (s*2.21, 51.94, 0), (1.37, 10.92, 1.04), IRON, ry(12*s))
        blades.box(side+'_hollow', (s*2.12, 51.72, 0), (.75, 10.66, 1.22), BLUE, ry(23*s))
        blades.bar(side+'_cut', (s*3.08, 46.95, 0), (s*2.91, 56.88, 0),
                   .54, .67, EDGE, .22, roll=45*s)
        blades.bar(side+'_point', (s*2.98, 56.59, 0), (s*1.72, 59.89, 0),
                   .38, .42, EDGE, 0, roll=19*s)
        blades.bar(side+'_swedge', (s*2.31, 56.73, 0), (s*1.95, 59.19, 0),
                   .55, .71, IRON, .1, roll=9*s)
        blades.box(side+'_needle', (s*1.71, 58.43, 0), (.33, 3.14, .39), IRON, ry(16*s))
        blades.box(side+'_shoulder', (s*2.53, 47.06, 0), (1.71, 1.17, 1.58), IRON, rz(19*s))


def poses(rig):
    def pose(name, shield_hand, shield_turn, lance_hand, lance_turn, travel):
        rig.clip(name, [
            ('shield_root', 'position', [shield_hand-SHIELD-GRIP]),
            ('shield_root', 'rotation', [angles(shield_turn)]),
            ('lance_root', 'position', [lance_hand-LANCE-HAND]),
            ('lance_root', 'rotation', [angles(lance_turn)]),
            ('telescoping_shaft', 'position', [(0, -travel, 0)])])

    pose('drawn_combat', (-4.7, 19.85, 6.4), ry(-30) @ rz(-20) @ rx(-9),
         (2.2, 12.15, -5), rz(-54) @ rx(51) @ ry(-6), 0)
    pose('sheathed_back', (-4.4, 21.8, -4.4), ry(-35) @ rz(1),
         (-3.15, 9.25, 7.72), rz(-23) @ ry(-25), STROKE)
    rig.clip('shaft_stroke', [('telescoping_shaft', 'position', [ZERO, (0, -STROKE, 0)])])


def build():
    rig = Rig()
    shell(rig)
    harness(rig)
    handle(rig)
    fork(rig)
    poses(rig)
    rig.save()


def geometry(scene, root=None, clip=None, time=0., turn=None):
    """Select a whole outliner branch, keeping the saved pose hierarchy intact."""
    roots = scene.bb['outliner']
    if root:
        scene.bb['outliner'] = [node for node in roots if node['uuid'] == uid(root)]
    quads, pts = scene.collect_quads(clip, time)
    scene.bb['outliner'] = roots
    if turn is not None:
        quads = [(p @ turn.T, uv, tex) for p, uv, tex in quads]
        pts = pts @ turn.T
    return quads, pts


def measurements(scene):
    print(f"{len(scene.elements)} cubes / {len(scene.groups)} bones")
    print('Minimum cube edge:', round(min(min(np.subtract(e['to'], e['from']))
                                          for e in scene.elements.values()), 6))
    for name, root, clip, t in [
        ('Tower', 'shield_root', None, 0), ('Pike', 'lance_root', None, 0),
        ('Stowed pike', 'lance_root', 'shaft_stroke', 1),
        ('Edit', None, None, 0), ('Combat', None, 'drawn_combat', 0),
        ('Carry', None, 'sheathed_back', 0)
    ]:
        _, corners = geometry(scene, root, clip, t)
        print(name, len(corners)//8, 'cubes, XYZ bounds in BB:', vec(np.ptp(corners, axis=0)))


def font(kind, size):
    mac = Path('/System/Library/Fonts')
    paths = {
        'title': (mac / 'Supplemental/Georgia.ttf', 'DejaVuSerif.ttf'),
        'head': (mac / 'Supplemental/DIN Alternate Bold.ttf', 'DejaVuSans-Bold.ttf'),
        'mono': (mac / 'Menlo.ttc', 'DejaVuSansMono.ttf')
    }
    for path in paths[kind]:
        try:
            return ImageFont.truetype(str(path), size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def sheet(scene):
    # The saved .bbmodel is the only geometry input to these shots.
    paper, ink = (232, 232, 228), '#202430'
    muted, accent = '#4b5666', '#b0451b'
    field = (215, 219, 222)
    page = Image.new('RGB', (3840, 2640), paper)
    pen = ImageDraw.Draw(page)
    header, small, number = font('head', 37), font('mono', 24), font('mono', 28)

    def label(x, y, value, face=small, fill=ink, anchor='lm'):
        pen.text((x, y), value, font=face, fill=fill, anchor=anchor)

    pen.rectangle((0, 0, 3840, 184), fill=ink)
    pen.rectangle((72, 43, 80, 143), fill=PALETTE['fire_blast'])
    label(110, 87, 'Aether Pike', font('title', 104), '#f5f0e8')
    label(820, 67, 'GOGMA ARTIAN  /  LANCE + TOWER SHIELD', header, '#f5f0e8')
    label(820, 122, '22     GOGMAZIOS     /     MONSTER HUNTER WILDS     TU4', small, '#bbc3d0')
    label(3768, 66, 'W1    /    SCULPTED SILHOUETTE', header, '#f5f0e8', 'rm')
    label(3768, 122, 'FLAT PALETTE     /     FIRE BLAST', small, '#bbc3d0', 'rm')
    for i, colour in enumerate(PALETTE.values()):
        x = 2316 + i*84
        pen.rectangle((x, 58, x+74, 128), fill=colour, outline='#83858a', width=2)

    def panel(x, y, w, h, n, title, note):
        pen.line((x, y, x+w-1, y), ink, 3)
        label(x+1, y+39, '%02d'%n, number, accent)
        label(x+67, y+38, title, header)
        label(x+w-3, y+39, note, small, muted, 'rm')
        return x, y+76, w, h-76

    def shoot(rect, data, view='south', margin=1.07, crop=None, perspective=False,
              bg=paper, fixed=None, ss=2):
        x, y, w, h = rect
        q, pts = data
        window = crop(pts) if crop else pts
        spec = dict(view=view, margin=margin, res=(w*ss, h*ss), ortho=not perspective, fov=28)
        im = rasterize_scene(scene, q, window, spec, bg_rgb=bg, fixed_pts=fixed)
        if perspective:
            # Centre the perspective projection on its visible bounds.
            bounds = np.any(np.array(im) != bg, axis=-1)
            iy, ix = np.nonzero(bounds)
            im = im.crop((ix.min(), iy.min(), ix.max()+1, iy.max()+1))
            scale = min(w/im.width, h/im.height)*.936
            w1, h1 = int(im.width*scale), int(im.height*scale)
            page.paste(Image.new('RGB', (w, h), bg), (x, y))
            x, y, w, h = x+(w-w1)//2, y+(h-h1)//2, w1, h1
        page.paste(im.resize((w, h), Image.Resampling.LANCZOS), (x, y))

    shield = geometry(scene, 'shield_root')
    lance = geometry(scene, 'lance_root')
    horizontal = geometry(scene, 'lance_root', turn=rz(-90))
    compact = geometry(scene, 'lance_root', 'shaft_stroke', 1, rz(-90))
    start = 226
    shoot(panel(72, start, 1660, 1104, 1, 'Drawn combat', '3/4'),
          geometry(scene, clip='drawn_combat'), [0, .1, 1], 1.09, perspective=True, bg=field)
    shoot(panel(1762, start, 730, 1104, 2, 'Shield front', '+Z'), shield)
    shoot(panel(2522, start, 730, 1104, 3, 'Grip + double cuffs', '-Z'), shield, 'north')
    shoot(panel(3282, start, 486, 1104, 4, 'Edge', '-X'), shield, 'west')

    lower = 1370
    shoot(panel(72, lower, 770, 1168, 5, 'Sheathed on back', '48 BB'),
          geometry(scene, clip='sheathed_back'), [.14, .05, 1], bg=field)
    shoot(panel(872, lower, 1340, 720, 6, 'Twin blades + split ring', 'DETAIL'),
          horizontal, [.12, .16, 1], 1.065, crop=lambda p: p[p[:, 0] > 32.7])
    shoot(panel(2242, lower, 748, 720, 7, 'Chain cage', 'DETAIL'),
          lance, [.62, .33, 1], 1.08, crop=lambda p: p[(p[:, 1] > 14.42) & (p[:, 1] < 21.9)], bg=field)
    shoot(panel(3020, lower, 748, 720, 8, 'Arm channel', 'REAR 3/4'),
          shield, [-.76, .85, -1], 1.14,
          crop=lambda p: p[(abs(p[:, 0]-SHIELD[0]) < 4.1) &
                           (abs(p[:, 1]-SHIELD[1]) < 7.84) & (p[:, 2] < -.5)], bg=field)
    x, y, w, h = panel(872, 2132, 2896, 406, 9, 'Concentric shaft', '12 BB TRAVEL    /    MATCHED SCALE')
    shoot((x, y, w//2, h), horizontal, margin=1.12)
    shoot((x+w//2, y, w//2, h), compact, margin=1.12, fixed=horizontal[1])
    # Mark the missing length against the same butt datum.
    start_tip = x + w*.75 + w*.25/1.12
    short_tip = start_tip - w*.1/1.12
    mid = y+h//2
    pen.line((short_tip, mid, start_tip, mid), accent, 3)
    for tick in (short_tip, start_tip):
        pen.line((tick, mid-13, tick, mid+13), accent, 3)
    label((start_tip+short_tip)/2, mid-40, '12 BB', small, accent, 'mm')
    label(x+80, y+28, 'DRAWN    60 BB', small, muted)
    label(x+w//2+80, y+28, 'STOWED    48 BB', small, muted)
    pen.line((72, 2570, 3768, 2570), muted, 2)
    label(72, 2605, 'MH  /  MC     ARMORY                                       22     /     AETHER PIKE', small, muted)
    label(3768, 2605, f'{len(scene.elements)} CUBES     /     0 MESHES     /     {len(scene.groups)} BONES', small, ink, 'rm')
    SHEET.parent.mkdir(exist_ok=True)
    page.save(SHEET)


if __name__ == '__main__':
    build()
    exported = BBScene(MODEL)
    measurements(exported)
    sheet(exported)
