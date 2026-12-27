#!/usr/bin/env python3
"""Kyrie Verd | W1. Run with Python 3, NumPy and Pillow from any directory.

Both pieces are drawn in the XY plane, front towards +Z. The sword's local
zero is the heel pin, the shield's is the centre of the well. Their top-level
bones pivot at the grips. Pose bookmarks only move those two bones.
"""
import base64
import copy
import io
import json
import math
import sys
import uuid
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / 'Model/Gogmazios_SnS_W1.bbmodel'
SHEET = ROOT / 'Preview/w1_silhouette_sheet.png'
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / '_inputs'))
from preview_bbmodel_fast import BBScene, FACES, matrix_zyx, rasterize_scene

SWATCHES = {
    'oiled_iron': '#2d2e3a',
    'abyss_indigo': '#2d3d71',
    'iron_bevel': '#586075',
    'tarnished_gold': '#a27b4c',
    'charred_leather': '#513a34',
    'fire_blast': '#ee6417',
}
IRON, BLUE, STEEL, GOLD, HIDE, FIRE = range(6)
HEEL = np.array([-5.9, 9.385, 0.])
WELL = np.array([4.30, 11.15, 0.])
HAND = np.array([0., -4.12, 0.])
GRIP = np.array([0., 2.25, -3.58])
CUFF_Y = -2.85
ZERO = (0, 0, 0)


def uid(label):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'Tass/Gogmazios/SnS/W1/' + label))


def vec(values):
    return np.round(np.asarray(values, dtype=float), 7).tolist()


def rotz(a):
    return matrix_zyx(0, 0, a)


def euler(r):
    return np.degrees([math.atan2(r[2, 1], r[2, 2]),
                       math.asin(np.clip(-r[2, 0], -1, 1)),
                       math.atan2(r[1, 0], r[0, 0])])


def swatches():
    # Six opaque chips. Only the orange chip uses flat unlit shading.
    textures = []
    for i, (name, colour) in enumerate(SWATCHES.items()):
        buf = io.BytesIO()
        Image.new('RGB', (16, 16), colour).save(buf, 'PNG')
        textures.append(dict(
            name=name + '.png', id=str(i), uuid=uid(name), width=16, height=16,
            uv_width=16, uv_height=16, file_format='png', internal=True, path='',
            visible=True, render_mode='emissive' if i == FIRE else 'default',
            source='data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode()))
    return textures


class Model:
    def __init__(self):
        self.groups, self.children = {}, {}
        self.roots, self.cubes, self.poses = [], [], []

    def bone(self, name, origin, parent=None):
        items = self.roots if parent is None else self.children[parent]
        self.children[name] = []
        items.append(dict(uuid=uid(name), isOpen=False, children=self.children[name]))
        self.groups[name] = dict(name=name, uuid=uid(name), origin=vec(origin),
                                 rotation=ZERO, autouv=0, export=True,
                                 isOpen=False, visibility=True, locked=False)
        return name

    def box(self, bone, label, centre, size, mat, degrees):
        half = .5 * np.array(size)
        cube_id = uid(bone + '/' + label)
        faces = {side: dict(uv=[1, 1, 15, 15], texture=mat) for side in FACES}
        self.cubes.append({'type': 'cube', 'name': label, 'uuid': cube_id,
                           'from': vec(centre - half), 'to': vec(centre + half),
                           'origin': vec(centre), 'rotation': vec(degrees),
                           'autouv': 0, 'box_uv': False, 'color': mat,
                           'export': True, 'visibility': True, 'faces': faces})
        self.children[bone].append(cube_id)

    def pose(self, name, sword, shield):
        tracks = {}
        for bone, (position, angles) in [('sword_root', sword), ('shield_root', shield)]:
            offset = np.subtract(position, self.groups[bone]['origin'])
            keys = [dict(uuid=uid('/'.join((name, bone, channel))), time=0,
                         channel=channel, interpolation='linear',
                         data_points=[dict(zip('xyz', map(str, vec(values))))])
                    for channel, values in [('position', offset), ('rotation', angles)]]
            tracks[uid(bone)] = dict(type='bone', name=bone, keyframes=keys)
        self.poses.append(dict(uuid=uid(name), name=name, loop='hold', length=1,
                               snapping=1, override=True, animators=tracks))

    def save(self):
        bb = dict(meta=dict(format_version='5.0', model_format='free', box_uv=False),
                  name=MODEL.stem, model_identifier='gogmazios_sns_w1',
                  resolution=dict(width=16, height=16), textures=swatches(),
                  groups=list(self.groups.values()), outliner=self.roots,
                  elements=self.cubes, animations=self.poses)
        MODEL.parent.mkdir(exist_ok=True)
        MODEL.write_text(json.dumps(bb, indent=2), encoding='utf-8')


class Part:
    """A named set of blocks in the part's own construction coordinates."""
    def __init__(self, model, name, parent, base, pivot=ZERO):
        self.model, self.base = model, base
        self.name = model.bone(name, base + pivot, parent)

    def box(self, name, centre, size, mat, rot=ZERO):
        if np.isscalar(rot):
            rot = (0, 0, rot)
        elif np.shape(rot) == (3, 3):
            rot = euler(rot)
        self.model.box(self.name, name, self.base + centre, size, mat, rot)

    def chord(self, name, a, b, width, depth, mat, lap=.14, inset=0, z=0, bank=0):
        """Local Y follows the chord. Positive inset goes to the right of it."""
        dx, dy = np.subtract(b, a)
        length = math.hypot(dx, dy)
        x, y = .5 * np.add(a, b) + inset * np.array([dy, -dx]) / length
        angle = math.degrees(math.atan2(-dx, dy))
        self.box(name, (x, y, z), (width, length + lap, depth), mat, (0, bank, angle))


def shield(model):
    root = model.bone('shield_root', WELL + GRIP)
    shell = Part(model, 'buckler_dish', root, WELL)
    rim = Part(model, 'indigo_bevel', root, WELL)
    anvils = Part(model, 'perimeter_anvils', root, WELL)
    wheel = Part(model, 'furnace_vanes', root, WELL)
    hub = Part(model, 'central_boss', root, WELL, (0, 0, .8))

    # Overlapping chords make a solid backplate and a recessed fire bed.
    # Their ends are buried under the cast hoop.
    for i in range(4):
        shell.box(f'plate_{i}', (0, 0, -.34), (9.56, 4.2, .94 + .012*i), IRON, i*45)
        wheel.box(f'fire_blast_well_{i}', (0, 0, .12), (9.25, 4.03, .42 + .012*i), FIRE, i*45)
    for i in range(24):
        a = i * 15
        def ring(name, r, z, size, mat, pitch=0):
            rim.box(f'{name}_{i:02}', rotz(a) @ (r, 0, z), size, mat, (0, pitch, a))
        ring('iron_rim', 5.25, -.18, (1.77, 1.62, 1.56), IRON)
        ring('sloping_cheek', 5.12, .78, (1.54, 1.58, .60), BLUE, 26)
        ring('well_lip', 4.40, .91, (.34, 1.22, 1.18), IRON)

    # Twelve squat mushroom-headed hammer studs set into the outer wall.
    for i in range(12):
        a = i * 30
        for label, r, size, mat, roll in [
                ('shoe', 5.95, (.61, 1.13, 1.12), IRON, 0),
                ('waist', 6.37, (.78, .76, .74), GOLD, 0),
                ('head', 6.83, (.50, 1.34, 1.28), IRON, 0),
                ('arrises', 6.81, (.49, 1.14, 1.14), STEEL, 45)]:
            anvils.box(f'anvil_{i:02}_{label}', rotz(a) @ (r, 0, -.32),
                       size, mat, (roll, 0, a))

    # Three converging facets give each spoke a broad root and a narrow nose.
    # The spine rises towards the middle and disappears into the boss.
    for i in range(16):
        radial = rotz(i * 22.5 + 11.25)
        for j in (-1, 0, 1):
            point = (2.80 if j else 2.74, j*.108, .728 if j else .847)
            orient = radial @ matrix_zyx(-j*21, 6, j*4.15)
            wheel.box(f'vane_{i:02}_{j+1}', radial @ point,
                      (3.49 if j else 3.59, .318, .415), IRON if j <= 0 else STEEL, orient)

    for name, r, z, depth, mat in [
            ('socket', 1.17, .72, .97, IRON), ('collar', .965, 1.24, .48, STEEL),
            ('boss', .80, 1.56, .56, IRON), ('rivet', .44, 1.89, .33, GOLD)]:
        for j in (0, 1):
            hub.box(f'{name}_{j}', (0, 0, z), (1.81*r, 1.81*r, depth+.012*j), mat, j*45)
    shield_back(model, root)


def shield_back(model, root):
    mount = Part(model, 'rear_braces', root, WELL)
    handle = Part(model, 'transverse_grip', root, WELL, GRIP)
    band = Part(model, 'forearm_cuff', root, WELL, (0, CUFF_Y, -1))
    buckle = Part(model, 'cuff_buckle', root, WELL, (0, CUFF_Y, -5.5))
    for k in range(12):
        mount.box(f'liner_{k:02}', rotz(k*30) @ (4.69, 0, -.958),
                  (.65, 2.67, .36), BLUE, (0, -12, k*30))
    # The arm enters from -Y. Keep the palm clear of the two longitudinal ribs.
    for side, s in [('L', -1), ('R', 1)]:
        mount.box('bed_'+side, (s*3.14, -.22, -.946), (1.21, 7.35, .44), BLUE)
        for y, end in [(3.32, 'top'), (-3.72, 'base')]:
            mount.box(end+'_stud_'+side, (s*3.14, y, -1.22), (.55, .55, .33), GOLD, 45)
        handle.box('foot_'+side, (s*3.14, GRIP[1], -1.30), (1.26, 1.55, .64), STEEL)
        handle.box('post_'+side, (s*3.14, GRIP[1], -2.59), (.90, 1.10, 2.90), IRON)
        handle.box('knuckle_'+side, (s*3.14, GRIP[1], -3.60), (1.03, 1.36, 1.21), STEEL)
        handle.box('cap_'+side, (s*3.14, GRIP[1], -4.27), (.64, .64, .35), GOLD, 45)
        handle.box('binding_'+side, GRIP + (s*2.48, 0, 0), (.38, 1.17, 1.17), GOLD)
        band.box('strap_clamp_'+side, (s*3.12, CUFF_Y, -1.35), (1.29, 1.71, .72), STEEL)
        band.box('strap_heel_'+side, (s*3.60, CUFF_Y, -1.72), (.44, 1.42, .40), GOLD)

    handle.box('palm_bar', GRIP, (6.44, .91, .91), HIDE)
    handle.box('palm_chamfers', GRIP, (5.08, .80, .80), HIDE, (45, 0, 0))
    # Soft saddle and a continuous arched leather band, open along the Y axis.
    mount.box('arm_pad', (0, CUFF_Y, -1.02), (4.88, 2.25, .57), HIDE)
    profile = [(-2.99, -1.42), (-2.94, -3.42), (-2.43, -4.59),
               (-1.35, -5.34), (1.35, -5.34), (2.43, -4.59),
               (2.94, -3.42), (2.99, -1.42)]
    for k, (a, b) in enumerate(zip(profile, profile[1:])):
        dx, dz = np.subtract(b, a)
        x, z = .5 * np.add(a, b)
        width = 1.46 if k != 3 else 1.19
        band.box('arch_'+str(k), (x, CUFF_Y, z), (math.hypot(dx, dz)+.24, width, .53),
                 HIDE, (0, -math.degrees(math.atan2(dz, dx)), 0))

    for sign in [-1, 1]:
        buckle.box(f'cheek_{sign}', (sign*.93, CUFF_Y, -5.63), (.32, 1.90, .37), GOLD)
        buckle.box(f'rail_{sign}', (0, CUFF_Y+sign*.80, -5.63), (1.74, .32, .37), GOLD)
    buckle.box('tongue', (-.26, CUFF_Y, -5.79), (1.51, .34, .32), GOLD, (0, -6, 0))
    buckle.box('keeper', (1.65, CUFF_Y, -5.36), (.39, 1.64, .56), IRON, (0, -34.8, 0))


def sword(model):
    root = model.bone('sword_root', HEEL + HAND)
    blade = Part(model, 'cleaver', root, HEEL)
    grind = Part(model, 'swept_edge', root, HEEL)
    vents = Part(model, 'furnace_scallops', root, HEEL)
    blade.box('square_heel', (-3.39, .53, 0), (2.66, 3.55, 1.96), IRON, -2)
    blade.box('heel_lap', (-4.15, 1.86, 0), (1.75, 2.04, 1.86), BLUE, 14)
    # The cutting edge bellies out, reverses its curvature near the point,
    # then comes to an oblique chop. Both faces have their own sloping grind.
    edge = [(-5.86, .94), (-6.55, 3.22), (-6.83, 5.57), (-6.73, 8.13),
            (-6.14, 10.62), (-5.22, 12.76), (-4.05, 14.68), (-3.02, 16.55),
            (-2.65, 18.14), (-2.72, 19.07)]
    for i, (a, b) in enumerate(zip(edge, edge[1:])):
        span = [1.42, 1.52, 1.55, 1.55, 1.52, 1.50, 1.42, 1.22, .99][i]
        grind.chord(f'edge_{i}', a, b, span, .48, STEEL, .15, span/2)
        for s in [-1, 1]:
            grind.chord(f'grind_{i}_{s}', a, b, span, .44, STEEL, .16,
                        span*.55, s*.317, -s*16)
        if i < 8:
            w = [1.41, 1.74, 1.80, 1.82, 1.58, 1.42, 1.53, 1.51][i]
            blade.chord(f'belly_{i}', a, b, w, 1.82 - .035*i, BLUE,
                        .55, span*.895 + w/2)
    # Chisel point and the broad, angled shoulder at the upper tie pin.
    blade.chord('beak', (-1.35, 19.16), (3.06, 16.05), 1.18, 1.39, BLUE, .13, .58)
    blade.chord('haunch', (-1.14, 18.17), (2.04, 15.92), 2.21, 1.61, BLUE, .41, .94)
    blade.chord('throat', (-1.25, 14.88), (1.36, 14.40), 2.15, 1.69, BLUE, .25)
    blade.chord('beak_land', (-1.54, 16.40), (-1.21, 18.32), .91, 1.58, BLUE, .10, .384)
    grind.chord('grind_turn', (-2.61, 15.76), (-1.61, 17.85), 1.09, .91, STEEL)
    grind.chord('shoulder_bed', (-2.11, 15.54), (-1.33, 17.60), 1.39, 1.32, STEEL)
    grind.chord('tip_bed', (-1.93, 17.45), (-1.99, 18.99), 1.10, .80, STEEL)
    grind.chord('tip_core', (-2.49, 18.92), (-2.84, 19.71), .49, .64, STEEL, .06, .24)
    grind.chord('tip_recurve', (-2.56, 19.04), (-2.88, 19.76), .355, .56, STEEL, .26, .151)
    grind.chord('tip_facet', (-2.36, 19.81), (-1.02, 18.88), .64, .94, STEEL, .06, .34)
    grind.chord('tip', (-2.82, 20.17), (-1.06, 18.95), .316, .55, STEEL, .06, .15)

    # Each bay has a thin hot floor between the thick blade cheeks. Pairs of
    # swept teeth shape the mouth and leave a real opening to the spine bar.
    bays = [((-2.32, 2.05), (-3.21, 3.57), (-2.51, 5.12)),
            ((-2.51, 5.12), (-3.16, 6.60), (-2.08, 8.11)),
            ((-2.08, 8.11), (-2.52, 9.68), (-.99, 10.91)),
            ((-.99, 10.91), (-.98, 12.38), (1.06, 13.51))]
    for i, (lower, belly, upper) in enumerate(bays):
        arc = [lower, .78*np.array(belly) + .22*np.array(lower) - (.12, 0),
               .78*np.array(belly) + .22*np.array(upper) - (.12, 0), upper]
        for j, (a, b) in enumerate(zip(arc, arc[1:])):
            if j == 0:
                a = np.array(a)*.81 + .19*b
            if j == 2:
                b = np.array(b)*.74 + .26*a
            vents.chord(f'fire_blast_{i}_{j}', a, b, .92, .72+.02*j, FIRE, .54, -.50)
            blade.chord(f'cheek_{i}_{j}', a, b, 1.18, 1.83-i*.041+j*.012, BLUE, 1.03, -1.036)
    for k, (a, b) in enumerate([((-3.64, 5.15), (-2.38, 5.13)),
                                ((-3.39, 8.24), (-1.98, 8.11)),
                                ((-2.24, 11.40), (-.88, 10.91))]):
        blade.chord(f'cusp_{k}', a, b, .74, 1.90-k*.043, IRON, .11)
    sword_bar(model, root)
    sword_hilt(model, root)


def sword_bar(model, root):
    rail = Part(model, 'countercurve', root, HEEL)
    barbs = Part(model, 'spine_spikes', root, HEEL)
    path = [(0, -1.02), (.03, 1.57), (-.48, 3.83), (-.58, 6.32),
            (.02, 8.99), (1.28, 11.14), (3.13, 12.98), (4.72, 15.18)]
    for k, (a, b) in enumerate(zip(path, path[1:])):
        width = [1.67, 1.54, 1.43, 1.45, 1.48, 1.50, 1.54][k]
        rail.chord(f'bar_{k}', a, b, width, 1.64-.045*k, IRON, .32)
        rail.chord(f'bar_facet_{k}', a, b, width*.69, 1.72-.046*k,
                   BLUE if k > 2 else IRON, .29, -.10)
    # Each double-ended lance passes through the rail. Four short inward
    # teeth answer the four longer spikes on the convex side.
    for k, (x, y, angle, length) in enumerate([
            (-.43, 3.54, 7, 2.99), (-.56, 6.29, -6, 2.95),
            (-.04, 8.82, -20, 2.92), (1.23, 11.13, -37, 3.07)]):
        centre, r = np.array((x, y, 0)), rotz(angle)
        for label, lo, hi, w, mat in [('root', -.97, 1.34, .88, IRON),
                                     ('blade', 1.06, length-.83, .46, STEEL),
                                     ('spur', -1.22, -.68, .66, IRON),
                                     ('tooth', -1.78, -1.08, .35, STEEL)]:
            barbs.box(f'spike_{k}_{label}', centre + r @ ((lo+hi)/2, 0, 0),
                      (hi-lo, w, w), mat, (35, 0, angle))
        for side in (-1, 1):
            flank = r @ rotz(-side*9)
            mid = centre + r @ ((length+.74)*.5, side*.166, 0)
            barbs.box(f'lance_{k}_{side}', mid, (length-.70, .32, .41), STEEL, flank)


def sword_hilt(model, root):
    cross = Part(model, 'transverse_pins', root, HEEL)
    # Both tie bolts run through the broad blade and the second bar, including
    # the short exposed section of shaft across the open top of the slot.
    def bolt(prefix, start, angle, fittings):
        for name, u, length, width, depth, roll, mat in fittings:
            cross.box(prefix+'_'+name, start + rotz(angle) @ (u, 0, 0),
                      (length, width, depth), mat, (roll, 0, angle))

    bolt('heel', np.zeros(3), 0, [
        ('axle', -2.24, 9.58, .63, .63, 30, GOLD),
        ('socket', -5.05, 1.04, 1.24, 1.33, 18, GOLD),
        ('quillon', -5.98, 1.11, .83, .88, 28, IRON),
        ('nose', -6.85, .92, .46, .51, 20, STEEL),
        ('nut', 1.16, .91, 1.46, 1.55, 25, GOLD),
        ('washer', 1.69, .37, 1.11, 1.09, 12, IRON),
        ('peen', 2.11, .63, .78, .78, 36, GOLD)])
    bolt('tip', np.array([4.13, 14.40, 0]), -34, [
        ('axle', -.51, 5.48, .56, .56, 34, GOLD),
        ('nut', 1.21, .89, 1.22, 1.28, 20, GOLD),
        ('washer', 1.66, .35, .87, .88, 38, IRON),
        ('peen', 2.02, .58, .64, .66, 15, GOLD)])

    guard = Part(model, 'knuckle_hook', root, HEEL, (-5.10, 0, 0))
    crook = [(-5.12, -.12), (-5.03, -1.40), (-4.36, -2.39), (-3.30, -3.18),
             (-2.95, -4.45), (-2.93, -5.72), (-3.46, -6.83)]
    for i, (a, b) in enumerate(zip(crook, crook[1:])):
        w = [.78, .74, .82, 1.07, 1.26, .75][i]
        guard.chord(f'bow_{i}', a, b, w, 1.18+.04*i, IRON, .28)
        guard.chord(f'bevel_{i}', a, b, .42, 1.26+.04*i, GOLD, .20, -w*.24)
    handle = Part(model, 'single_hand_grip', root, HEEL, HAND)
    handle.box('tang', (0, -4.07, 0), (.79, 6.80, .81), IRON)
    handle.box('charred_wrap', HAND, (1.06, 5.80, 1.00), HIDE)
    handle.box('wrap_facets', HAND, (.96, 5.77, .96), HIDE, (0, 45, 0))
    for i, y in enumerate([-1.31, -7.19]):
        handle.box(f'ferrule_{i}', (0, y, 0), (1.35, .34, 1.32), GOLD, (0, 21, 0))
    pommel = Part(model, 'spike_pommel', root, HEEL, (0, -7.2, 0))
    for i, (y, height, w, mat) in enumerate([
            (-7.48, .47, 1.01, IRON), (-7.98, .75, .65, IRON),
            (-8.49, .76, .49, IRON), (-9.04, .69, .31, STEEL)]):
        pommel.box(f'taper_{i}', (0, y, 0), (w, height, w), mat, (0, 31, 0))
    for s in (-1, 1):
        pommel.box(f'point_{s}', (s*.18, -8.39, 0), (.34, 1.90, .38), STEEL, -s*10.8)


def poses(model):
    # Position is the world-space hand centre. Rotation is relative to the
    # isolated reference arrangement used in Edit mode.
    model.pose('drawn_combat',
               ((-2.8, 10.5, 0), (19, -168, -78)),
               ((-10.4, 16.3, 5), (-18, -34, -13)))
    model.pose('mounted_raised',
               ((3, 19, 0), (-9, -170, 24)),
               ((-3, 7, 2), (-64, 22, -30)))
    # Carry study. Nest the bar against the back of the cuff.
    centre = np.array([0, 15, 0])
    model.pose('sheathed_carry',
               (centre + rotz(19) @ (-6.91, 7, -6.75), (0, 0, -125)),
               (centre + rotz(19) @ GRIP, (0, 0, 19)))


def part_scene(scene, root):
    """Isolate one outliner branch without changing its transforms."""
    solo = copy.copy(scene)
    solo.bb = dict(scene.bb, outliner=[node for node in scene.bb['outliner']
                                       if scene.groups[node['uuid']]['name'] == root])
    return solo.collect_quads()


PAPER = (234, 234, 229)
INK = '#192235'
NOTES = '#4d5864'
RULE = '#b0b5b6'
RUST = '#af471f'


def font(size, style='bold'):
    system = Path('/System/Library/Fonts')
    path, index, fallback = {
        'title': (system / 'Supplemental/Baskerville.ttc', 4, 'DejaVuSerif.ttf'),
        'bold': (system / 'Avenir Next.ttc', 2, 'DejaVuSans-Bold.ttf'),
        'small': (system / 'Avenir Next.ttc', 5, 'DejaVuSans.ttf'),
    }[style]
    try:
        if path.exists():
            return ImageFont.truetype(str(path), size, index=index)
        return ImageFont.truetype(fallback, round(size*.9))
    except OSError:
        return ImageFont.load_default(size=size)


def silhouette_sheet(scene, blade, disc):
    """Studio plate. All views come from the exported cubes and saved poses."""
    sheet = Image.new('RGB', (4320, 2780), PAPER)
    pen = ImageDraw.Draw(sheet)

    def label(x, y, text, size, colour=INK, style='bold', anchor='lm'):
        pen.text((x, y), text, fill=colour, font=font(size, style), anchor=anchor)

    def rule(x1, y1, x2, y2, width=2, colour=RULE):
        pen.line((x1, y1, x2, y2), fill=colour, width=width)

    def shot(data, box, view='south', margin=1.04, reverse=False):
        # Turn rear views into the same key light used on the front.
        quads, pts = data
        if reverse:
            turn = matrix_zyx(0, 180, 0)
            quads = [(p @ turn.T, uv, tex) for p, uv, tex in quads]
            pts = pts @ turn.T
        x, y, width, height = box
        spec = dict(view=view, res=(width*2, height*2), margin=margin)
        image = rasterize_scene(scene, quads, pts, spec, bg_rgb=PAPER)
        sheet.paste(image.resize((width, height), Image.Resampling.LANCZOS), (x, y))

    def heading(number, x, y, title, end, detail=''):
        label(x, y, '%02d' % number, 35, RUST)
        label(x+75, y, title, 48)
        if detail:
            label(end, y+3, detail, 30, NOTES, 'small', 'rm')

    label(80, 113, '20', 72, RUST)
    rule(213, 50, 213, 172, 3, RUST)
    label(265, 107, 'KYRIE VERD', 121, INK, 'title')
    label(1134, 84, 'GOGMA ARTIAN    /    SWORD & SHIELD', 39)
    label(1134, 146, 'W1     SILHOUETTE & FLAT PALETTE', 32, NOTES, 'small')
    for k, (name, colour) in enumerate(SWATCHES.items()):
        x = 2350 + 317*k
        pen.rectangle((x, 65, x+300, 116), fill=colour)
        label(x+150, 154, name.replace('_', ' ').upper(), 27, NOTES, 'bold', 'mm')
    rule(80, 225, 4240, 225, 5, INK)

    for x in (2100, 3170):
        rule(x, 259, x, 1333)
    heading(1, 80, 310, 'Drawn combat', 2050, 'THREE-QUARTER')
    heading(2, 2150, 310, 'Shield front', 3120, '+Z')
    heading(3, 3220, 310, 'Shield rear', 4240, '−Z')
    shot(scene.collect_quads('drawn_combat'), (77, 375, 1988, 928))
    shot(disc, (2150, 368, 970, 964))
    shot(disc, (3220, 368, 1020, 964), reverse=True)

    rule(80, 1370, 4240, 1370, 3)
    for x in (1010, 1710, 2990):
        rule(x, 1404, x, 2626)
    heading(4, 80, 1461, 'Sword profiles', 967, '+Z    /    +X')
    heading(5, 1058, 1461, 'Mounted', 1667, 'RAISED')
    heading(6, 1756, 1461, 'Sheathed carry', 2940, 'STUDY')
    heading(7, 3038, 1461, 'Grip & forearm cuff', 4240, 'REAR THREE-QUARTER')
    shot(blade, (103, 1522, 570, 1104))
    shot(blade, (710, 1522, 209, 1104), 'east')
    shot(scene.collect_quads('mounted_raised'), (1040, 1522, 640, 1104), [.12, .19, 1])
    shot(scene.collect_quads('sheathed_carry'), (1740, 1522, 1220, 1104), [.34, .16, 1])
    shot(disc, (3024, 1522, 1216, 1104), [-1.04, .68, .66], reverse=True)

    rule(80, 2660, 4240, 2660, 4, INK)
    size_sword = np.ptp(blade[1], axis=0)
    size_shield = np.ptp(disc[1], axis=0)
    label(80, 2717, f'SWORD    {size_sword[1]:.2f} BB LONG      /      '
          f'SHIELD    {size_shield[0]:.2f} BB ACROSS STUDS', 33, NOTES)
    label(4240, 2717, f'{len(scene.elements)} CUBES      /      {len(scene.groups)} BONES'
          '      /      0 MESHES', 33, NOTES, anchor='rm')
    SHEET.parent.mkdir(exist_ok=True)
    sheet.save(SHEET)


def main():
    model = Model()
    sword(model)
    shield(model)
    poses(model)
    model.save()
    scene = BBScene(MODEL)
    blade = part_scene(scene, 'sword_root')
    disc = part_scene(scene, 'shield_root')
    for name, (_, pts) in [('Sword', blade), ('Shield', disc), ('Edit', scene.collect_quads())]:
        print(name, 'XYZ (BB)', vec(np.ptp(pts, axis=0)))
    shortest = min(min(np.subtract(c['to'], c['from'])) for c in scene.elements.values())
    print(f'{len(scene.elements)} cubes, {len(scene.groups)} bones, shortest side {shortest:.3f} BB')
    silhouette_sheet(scene, blade, disc)
    print(MODEL, SHEET, sep='\n')


if __name__ == '__main__':
    main()
