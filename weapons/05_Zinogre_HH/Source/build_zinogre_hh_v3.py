#!/usr/bin/env python3
"""Usurper's Growl | Blockbench Free, Y along strings, +Z toward player camera.

    python3 Source/build_zinogre_hh_v3.py --stage w2
    python3 Source/build_zinogre_hh_v3.py --stage w1

Requires Pillow and NumPy. W1 writes the clay files only.
W2 runs the material, motion, studio and verification passes.
"""
import argparse
import base64
import io
import json
import math
import os
from pathlib import Path
from types import SimpleNamespace
import sys
import uuid

try:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    if sys.platform == 'darwin' and sys.executable != '/usr/bin/python3':
        os.execv('/usr/bin/python3', ['/usr/bin/python3', *sys.argv])
    raise

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / '_inputs'))
import preview_bbmodel_fast as preview

MODEL = ROOT / 'Model/Zinogre_HH_W1.bbmodel'
SHEET = ROOT / 'Preview/w1_clay_sheet.png'
PIVOT = (0, 0, -1.8)
NECK = 'neck_fold_x'
JADE, HORN, MANE, IRON, CORE, WRAP = range(6)
PALETTE = ('#238f8d', '#b8762c', '#fff7e3', '#343946', '#a5eedf', '#493e6a')
ZERO = (0, 0, 0)
STRINGS = (-1.02, -.34, .34, 1.02)


def uid(path):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'tass/zinogre_hh/v3/' + path))


class Sculpture:
    def __init__(self):
        self.parts = []
        self.groups = []
        self.tree = {None: []}

    def bone(self, name, parent=None, origin=ZERO):
        self.groups.append(dict(name=name, uuid=uid(name), origin=origin,
                                rotation=ZERO, isOpen=parent is None))
        self.tree[name] = []
        self.tree[parent].append(dict(uuid=uid(name), children=self.tree[name]))
        return name

    def box(self, group, name, clay, center, size, rotation=ZERO):
        key = uid(group + '/' + name)
        self.parts.append((key, name, clay, np.array(center), np.array(size), rotation))
        self.tree[group].append(key)

    def beam(self, group, name, clay, start, end, width, depth, lap=.0):
        """A local Y spar along two 3D points, with optional extra length at each end."""
        a, b = np.array(start), np.array(end)
        x, y, z = b - a
        pitch = math.degrees(math.atan2(z, math.hypot(x, y)))
        turn = math.degrees(math.atan2(-x, y))
        self.box(group, name, clay, (a+b)/2, (width, np.linalg.norm(b-a)+2*lap, depth),
                 (pitch, 0, turn))

    def clay_project(self):
        atlas = Image.new('RGB', (48, 8))
        for i, color in enumerate(PALETTE):
            atlas.paste(color, (i*8, 0, i*8+8, 8))
        stream = io.BytesIO()
        atlas.save(stream, 'PNG')
        source = 'data:image/png;base64,' + base64.b64encode(stream.getvalue()).decode()
        tex = dict(uuid=uid('clay'), id='0', name='W1_clay.png', internal=True, path='',
                   width=48, height=8, uv_width=48, uv_height=8, visible=True,
                   file_format='png', render_mode='default', source=source)

        def vec(a):
            return np.round(np.asarray(a, dtype=float), 12).tolist()

        elements = []
        for key, name, clay, center, size, rotation in self.parts:
            u = clay * 8
            faces = {side: dict(uv=[u+1, 1, u+7, 7], texture=0) for side in preview.FACES}
            element = dict(uuid=key, name=name, type='cube', box_uv=False, autouv=0,
                           faces=faces, origin=vec(center), rotation=vec(rotation))
            element['from'] = vec(center - size/2)
            element['to'] = vec(center + size/2)
            # Give the overlapping end grain at the heel the same iron finish.
            if not any(rotation):
                for key_y, face in (('from','down'),('to','up')):
                    if element[key_y][1] == 0:
                        u = IRON * 8
                        faces[face]['uv'] = [u+1, 1, u+7, 7]
            elements.append(element)
        return dict(meta=dict(format_version='5.0', model_format='free', box_uv=False),
                    name="Usurper's Growl | W1", model_identifier='zinogre_hh_w1',
                    resolution=dict(width=48, height=8), elements=elements, groups=self.groups,
                    outliner=self.tree[None], textures=[tex], animations=[])


def bearing(s, body, neck):
    # The ends of the live octagonal barrel ride flat against the two fixed cheeks.
    g = s.bone('heel_yoke', body, PIVOT)
    h = s.bone('trunnion', neck, PIVOT)
    for angle in (0, 45):
        s.box(h, 'drum_%d' % angle, IRON, PIVOT, (2.44, 1.78, 1.78), (angle, 0, 0))
    s.box(h, 'hinge_leaf', IRON, (0, .92, -1.01), (2.44, 1.84, 1.94))
    s.box(h, 'neck_tenon', JADE, (0, 1.7, -.49), (2.28, 1.42, 1.12), (-26, 0, 0))
    for sign, side in [(-1, 'bass'), (1, 'treble')]:
        for a in (0, 45):
            s.box(g, f'{side}_ear_{a}', IRON, (1.75*sign, 0, -1.8), (1.06, 1.83, 1.83), (a, 0, 0))
        s.box(g, side+'_lug', JADE, (sign*1.91, -1.32, -1.16), (1.28, 2.56, 2.04))
        s.box(g, side+'_boss', HORN, (sign*2.36, 0, -1.8), (.64, 1.53, 1.53), (45, 0, 0))
        s.box(g, side+'_pin', IRON, (sign*2.61, 0, -1.8), (.64, .91, .91))
        s.box(g, side+'_key', HORN, (sign*2.83, 0, -1.8), (.55, .43, .43), (45, 0, 0))
    s.box(g, 'heel_socket', IRON, (0, -3.15, .96), (3.84, 6.3, 2.78))
    s.box(g, 'heel_spine', JADE, (0, -4.63, -1.16), (4.6, 5.11, 2.1))
    s.box(g, 'heel_collar', HORN, (0, -.59, 1.05), (4.17, 1.18, 2.74))
    s.box(h, 'neck_stock', WRAP, (0, 8.46, .94), (3.08, 16.92, 2.64))
    s.box(h, 'locked_collar', HORN, (0, .51, 1.05), (4.17, 1.02, 2.74))
    s.box(h, 'bolster', JADE, (0, 1.51, 1.065), (3.69, 1.47, 2.82))


def chamber(s, body):
    g = s.bone('acoustic_body', body)
    # The short bass bout grows up the fingerboard. The long treble bout
    # runs past the saddle, leaving the fork below the tailpiece open.
    for name, x, y, w, l, d, turn in [
        ('soundbox', -.25,-11.85, 6.72, 10.9,4.45, 0),
        ('haunch',-4.24,-12.6, 6.1,13.25,4.83, 9),
        ('shoulder',-4.05,-7.1, 4.5,11.1,4.36,-26),
        ('slope',-3.58,-5.41, 3.28,7.82,3.88,-16),
        ('bass_rim',-7.45,-13.7,3.4,10.1,3.56, 1),
        ('bass_hook',-5.93,-18.47,3.73,6.55,3.85,-39),
        ('bass_claw',-3.8,-19.9,2.42,3.72,3.26,-13),
        ('treble_bout',4.13,-15.42,4.77,11.83,4.67, -2),
        ('waist', 3.76,-10.55,3.44,4.91,4.1,-31),
        ('shoulder_spur',5.04,-9.02,2.81,4.49,3.71,-12),
        ('treble_rim',6.07,-16.42,2.7,12.46,3.9, 4),
        ('cutaway',4.22,-21.45,4.42,7.83,3.87,-11),
        ('sweep',4.2,-24.04,3.33,5.45,3.08,-9),
    ]:
        s.box(g, name, JADE, (x,y,0), (w,l,d), (0,0,turn))
    s.box(g, 'tail_block', IRON, (0,-15.06,.21), (4.8,5.32,4.55))
    s.box(g, 'neck_bed', JADE, (-.48,-6.18,.13), (4.49,7.13,4.47), (0,0,-8))
    s.box(g, 'spur_root', JADE, (2.75,-10.67,.14), (2.79,4.92,3.78), (0,0,-37))
    s.box(g, 'low_shoulder', JADE, (-3.57,-.93,.39), (1.93,5.74,2.61), (0,0,-7))


def blade(s, body):
    g = s.bone('amber_scythe', body)
    # Running centreline, then width and ridge thickness for each horn plate.
    rail = [(4.95,-.77), (5.83,-4.23), (6.99,-8.14), (8.36,-12.28),
            (8.78,-16.97), (8.39,-21.37), (7.31,-25.29), (5.51,-28.93),
            (3.42,-31.68), (2.05,-33.62)]
    profiles = [(.66,.94), (1.35,1.74), (2.19,2.55), (3.04,3.1), (3.45,3.41),
                (3.53,3.23), (3.02,2.73), (1.93,1.96), (.89,1.06)]
    for i, ((x,y),(u,v),(w,d)) in enumerate(zip(rail,rail[1:],profiles)):
        length = math.hypot(u-x,v-y)
        tx, ty = (u-x)/length, (v-y)/length
        angle = math.degrees(math.atan2(tx,-ty))

        def cut(label, offset, reach, z, width, run, depth, bank=0, twist=0):
            s.box(g, f'edge_{i+1}_{label}', HORN,
                  ((x+u)/2-ty*offset+tx*reach, (y+v)/2+tx*offset+ty*reach, z),
                  (width,run,depth), (0,bank,angle+twist))
        if i in (0,8):
            # Stagger the two bevels so the tip leaves the last plate as a wedge.
            sign = -1 if i==0 else 1
            cut('heart',-.06, -sign*.13*length, 0, 1.04, length+.43, 1.19)
            cut('point',-.15, sign*.285*length, 0, .49, length*.65+.84, .67, twist=sign*4)
            cut('heel',.29,-sign*.18*length,0,.84,length*.93+.93,1.41,twist=-sign*14)
            cut('lip',-.47,-sign*.13*length,0,.64,length*.95+.79,.98,twist=sign*12)
            cut('edge',.26,sign*.08*length,0,.59,length*.93+.72,.81,twist=-sign*10)
            continue
        cut('heart',-.075*w, 0, 0, w*.87, length+.94, d*.84)
        cut('honed',w*.35, .16, 0, w*.54, length+1.03, d*.38, twist=-4)
        if i == 7:
            cut('delta',-.83,.41,0,1.08,4.1,1.58,twist=15)
        if i == 1:
            cut('delta',-.73,.39,0,.96,4.39,1.44,twist=-11)
        for side, tag in [(1,'face'),(-1,'back')]:
            cut(tag+'_facet', w*.215, .02, side*d*.255, w*.72, length+.67,
                d*.42, side*24, -3)
            cut(tag+'_ridge',-w*.263, -.13, side*d*.37, w*.39, length+.62,
                d*.4, -side*14, 3)
        if 2 <= i <= 6:
            cut('barb',w*.364,length*.38,0,w*.427,2.79,d*.58,twist=15)
    # Second edge under the mane frames the mouth, stopping short of the bridge.
    g = s.bone('bass_talon', body)
    for i,(a,b,w,d) in enumerate([
        ((-9.12,-14.8),(-8.63,-18.45),1.56,2.59),
        ((-8.63,-18.45),(-6.64,-21.0),1.7,2.28),
        ((-6.64,-21.0),(-4.28,-22.27),1.39,1.85),
        ((-4.28,-22.27),(-2.32,-22.71),.68,1.08),
    ]):
        s.beam(g, f'talon_{i}', HORN, (*a,0), (*b,0), w,d, lap=.51)
        s.beam(g, f'lip_{i}', HORN, (*a,.03), (*b,.03), w*1.49,d*.51, lap=.41)


def instrument(s, body, neck):
    g = s.bone('bridge_and_pickups', body)
    h = s.bone('fretted_neck', neck)
    for root, end, label in [(g, -15.91, 'heel'), (h, 16.89, 'neck')]:
        s.box(root,label+'_binding', IRON, (0,end/2,2.37),(3.51,abs(end),.77))
        s.box(root,label+'_fingerboard', JADE, (0,end/2,2.646),(3.12,abs(end),.681))
        s.box(root,label+'_lock', HORN, (0, math.copysign(.26,end),2.96),(3.64,.52,.94))
        for n,x in enumerate(STRINGS):
            s.box(root,f'{label}_string_{n+1}',IRON,(x,end/2,3.52),(.306,abs(end),.352))
    for n,y in enumerate([-6.21,-5.33,-4.39,-3.38,-2.31,-1.19,1.35,2.64,
                          4.02,5.5,7.09,8.82,10.66,12.63,14.73,16.44]):
        s.box(g if y<0 else h, f'fret_{n+1:02}', HORN,
              (0,y,2.925),(3.49,.37 if n<12 else .43,.704))
    for i,y in enumerate([-8.14,-11.87]):
        s.box(g,f'pickup_{i}', IRON, (0,y,2.9), (4.46,1.84,.81))
        s.box(g,f'rail_{i}', CORE, (0,y,3.072), (3.34,.71,.516))
        for x in [-1.89,1.89]:
            s.box(g, f'pickup_{i}_end_{x}', HORN,(x,y,3.22),(.52,1.5,.56))
    s.box(g,'bridge_well', IRON, (0,-15.32,2.47), (5.13,4.03,1.1))
    s.box(g,'saddle', HORN, (0,-15.52,3.065), (4.12,1.34,.97))
    s.box(g,'tailpiece', IRON, (0,-16.63,3.01), (4.02,1.17,1.09))
    for n,x in enumerate(STRINGS):
        s.box(g,f'saddle_{n}', IRON, (x,-15.82,3.5), (.49,1.58,.66))
        s.box(g,f'pin_{n}', HORN, (x,-16.48,3.62), (.39,.52,.52))
    for side in (-1,1):
        x = side*2.46
        s.box(g,f'bridge_post_{side}',HORN,(x,-15.56,2.89),
              (1.14,4.3,1.36), (9,side*12,-side*9))
        s.box(g,f'bridge_tip_{side}',HORN,(x+side*.37,-14.08,3.5),
              (.82,2.88,.95), (21,side*16,-side*15))
        s.box(g,f'bridge_bolt_{side}',IRON,(x,-16.08,3.56), (.66,.66,.83),(0,0,45))


def carapace(s, body):
    g = s.bone('bass_scutes', body)
    # Leading edge, outer row and mantle. The raised inner corners break
    # the long sweep into broad tilted planes above the iron soundbox.
    for i, (x,y,z,w,l,d,rx,ry,rz) in enumerate([
        (-3.68,-.86,1.82,1.52,5.26,1.69, 7,-17,-11),
        (-3.72,-3.99,2.21,2.58,5.48,1.64, -8,-14,-27),
        (-5.35,-6.71,2.19,3.08,4.71,1.84,-12,-25,-33),
        (-6.65,-9.42,2.08,3.8,4.57,1.85,-17,-22,-29),
        (-7.12,-12.73,2.08,3.58,4.83,1.95,-18,-31,-15),
        (-7.03,-15.99,2.03,3.51,4.21,1.78,-19,-33,  6),
        (-5.59,-18.84,1.81,3.13,4.32,1.68,-16,-24, 32),
        (-3.75,-20.33,1.29,2.04,3.62,1.68,-19,-20, 14),
        (-2.81,-4.93,2.39,2.1,4.24,1.37, 16, 13,-15),
        (-3.44,-7.64,2.59,2.47,3.54,1.65, 17, 10,-23),
        (-4.16,-10.74,2.59,2.89,3.33,1.91, 12, 21,-28),
        (-4.72,-14.15,2.6,3.28,3.88,1.83, 13, 16,-14),
        (-4.56,-17.03,2.34,2.78,3.78,1.88, 18, 15, 14),
        (-3.56,-18.7,1.94,2.44,2.28,1.49, 25,12, 22),
    ]):
        s.box(g,f'mantle_{i:02}',JADE,(x,y,z),(w,l,d),(rx,ry,rz))
    g = s.bone('treble_scutes', body)
    for i, (x,y,z,w,l,d,rx,ry,rz) in enumerate([
        (5.73,-7.82,1.05,1.53,4.41,1.94, -20,17,16),
        (5.06,-9.92,1.82,2.7,4.26,1.93, -17,19,14),
        (4.66,-12.75,2.23,3.26,4.35,1.83,-20,19, 6),
        (4.89,-15.73,2.31,3.42,4.23,1.99,-18,15,-12),
        (4.26,-18.87,2.23,3.75,4.63,1.98,-14,17,-19),
        (3.71,-21.73,1.96,3.18,4.14,1.89,-19,23,-28),
        (3.49,-24.27,1.58,2.36,4.22,1.68,-20,29,-26),
        (3.65,-26.64,.67,1.51,3.69,1.48,-18,22,-7),
        (2.89,-11.09,2.23,1.87,3.36,1.38,13,-19,-15),
        (2.72,-18.51,2.05,1.7,3.86,1.74,13,-22,-7),
        (2.39,-21.19,1.6,1.48,3.22,1.48,21,-20,6),
    ]):
        s.box(g,f'cuirass_{i:02}',JADE,(x,y,z),(w,l,d),(rx,ry,rz))
    # Keratin flanges ride over the teal bed on both faces.
    g = s.bone('blade_roots', body)
    for i, (x,y,z,w,l,rz) in enumerate([
        (6.03,-6.64,1.16,1.29,4.04,18), (6.62,-10.16,1.81,1.64,4.92,9),
        (7.16,-14.25,2.03,1.75,5.1,0), (7.21,-18.66,2.07,2.12,5.16,-8),
        (6.68,-22.19,1.91,2.08,5.12,-16), (5.46,-25.85,1.48,1.97,4.99,-22),
        (3.95,-28.99,1.03,1.41,4.13,-14)
    ]):
        for side in (-1,1):
            s.box(g,f'flange_{i}_{side}', HORN, (x,y,side*z), (w,l,1.49),
                  (side*16,side*29,rz))
    g = s.bone('resonance_slots',body)
    for i, (x,y,z,rz) in enumerate([
        (-5.71,-9.53,3.43, 51),(-6.23,-11.85,3.81, 56),(-6.52,-14.08,3.81, 62),
        (4.68,-15.16,3.43,-54),(4.42,-17.67,3.61,-57),(3.87,-20.09,3.27,-60)
    ]):
        # Each pale reed lies below two iron lips. Offsets follow the tilted seat.
        length = (3.04,2.64,2.21)[i%3]
        rot = ((-10,-4,-4,-7,-7,-13)[i], -4 if i<3 else 5,rz)
        R = preview.matrix_zyx(*rot)
        seat = np.array([x,y,z])
        s.box(g,f'mortise_{i}', IRON,seat-R[:,2]*.27,(1.13,length,1.49),rot)
        s.box(g,f'reed_{i}', CORE, seat+R[:,2]*.27,(.57,length-.62,.59),rot)
        for side in (-1,1):
            s.box(g,f'lip_{i}_{side}',IRON,seat+R@np.array([side*.467,0,.31]),
                  (.37,length-.14,.78),rot)


def spine(s, body):
    g = s.bone('dorsal_shell', body)
    for i, (x,y,z,w,l,rz) in enumerate([
        (-3.98,-4.92,-1.82,3.19,6.83,-26),
        (-5.97,-8.56,-2.18,4.62,6.31,-36),
        (-6.92,-12.45,-2.28,4.69,6.33,-20),
        (-6.58,-16.41,-2.13,4.46,6.67,9),
        (-4.27,-18.55,-1.92,3.3,5.28,24),
        (4.2,-10.29,-1.74,3.69,5.19,15),
        (4.56,-13.47,-2.38,4.03,5.67,4),
        (4.15,-17.01,-1.96,3.79,5.29,-9),
        (4.04,-20.52,-1.89,3.47,5.31,-17),
        (3.84,-23.54,-1.58,3.06,4.78,-22),
        (3.71,-26.24,-.89,1.75,3.75,-12)
    ]):
        s.box(g, f'dorsal_scale_{i}',JADE,(x,y,z),(w,l,1.85),
              (17,24 if x<0 else -24,rz))
    # The sloped spine supports the two rear pads.
    g = s.bone('back_rest',body)
    s.box(g,'resonator',IRON,(0,-9.98,-2.37),(4.72,14.39,1.65),(5,0,0))
    s.box(g,'keel',JADE,(0,-10.08,-2.88),(3.79,14.21,1.46),(5,0,0))
    for side in (-1,1):
        x = 2.52*side
        # Draw the treble pipe down to stay inside the high cutaway.
        trim = 2.12 if side>0 else 0
        s.box(g,f'pipe_{side}',IRON,(x,-10.19-trim,-2.91-trim*.0875),
              (1.22,12.81-2*trim,1.34),(5,0,0))
        s.box(g,f'vent_{side}',CORE,(x,-10.19-trim,-3.46-trim*.0875),
              (.58,10.55-2*trim,.53),(5,0,0))
        for n,y in enumerate([-5.37,-9.54,-13.7] if side<0 else [-10,-14.17]):
            s.box(g,f'rib_{side}_{n}', HORN, (x,y,-3.21+(y+10)*.0875),
                  (1.81,1.13,1.57),(5,0,side*19))
    rake = 5  # Fixed pad rake in the approved sculpture.
    a = math.radians(rake)
    for n,y in enumerate([-5.45,-13.18]):
        pad_z = PIVOT[2] + math.tan(a)*y - (-.46-PIVOT[2]-.715)/math.cos(a)
        s.box(g, f'pad_{n}', WRAP, (0,y,pad_z),(3.63,2.64,1.43),(rake,0,0))
    for n in range(3):
        s.box(g,f'grille_{n}',IRON,(0,-8.09-1.52*n,-3.31-.132*n),
              (2.96,.82,.51),(5,0,0))


def lock(s, group, name, root, knee, tip, width, tuft_depth):
    """Three overlapping cuts. Keep a wide base and let only the end fray."""
    a,b,c = map(np.array,(root,knee,tip))
    s.beam(group,name+'_root',MANE,a,b,width,tuft_depth,lap=.44)
    s.beam(group,name+'_sweep',MANE,b,c*.642+b*.358,width*.66,tuft_depth*.68,lap=.46)
    # Carry one edge of the lock into an off-centre point.
    dx,dy,_ = c-b
    slip = np.array([dy,-dx,0]) * (.135*width / math.hypot(dx,dy))
    s.beam(group,name+'_wisp',MANE,c*.38+b*.62-slip,c-slip,width*.303,tuft_depth*.37,lap=.24)


def mane(s, body):
    g = s.bone('thunder_mane', body)
    # The crest fans out around the bout, then hooks back under the horn.
    crest = s.bone('crest',g)
    for i, (a,b,c,w,d) in enumerate([
        ((-4.54,-4.1,.08),(-4.24,-.22,.36),(-2.56,3.15,.19),1.85,2.39),
        ((-5.37,-5.45,.39),(-6.24,-2.46,.44),(-4.02,1.66,-.42),2.24,2.78),
        ((-6.88,-7.76,.26),(-8.26,-4.77,.82),(-6.72,-.02,-.74),2.81,3.17),
        ((-7.71,-9.58,.14),(-9.72,-6.74,.62),(-8.79,-2.01,-.92),2.86,3.53),
        ((-8.16,-11.38,.47),(-10.61,-9.27,.52),(-10.84,-4.64,-.97),2.99,3.65),
        ((-8.37,-12.91,.35),(-11.09,-11.69,.88),(-12.36,-7.57,-1.19),3.2,3.87),
        ((-8.22,-14.57,.39),(-11.03,-14.01,.91),(-13.09,-10.58,-.91),3.1,3.5),
        ((-8.07,-16.24,.34),(-11.12,-16.75,.76),(-13.11,-14.08,-1.42),2.76,3.48),
        ((-7.78,-17.79,.26),(-10.13,-18.66,.31),(-12.92,-17.52,-1.22),2.93,3.38),
        ((-6.78,-19.59,.37),(-8.92,-20.59,.39),(-11.76,-20.3,-1.31),2.36,2.97),
        ((-5.51,-20.19,.21),(-6.9,-21.81,.33),(-9.33,-23.11,-.74),2.12,2.59),
    ]):
        lock(s,crest,f'crest_{i:02}',a,b,c,w,d)
    # Smaller locks flow across the roots of the larger fans on the soundboard side.
    for i,(a,b,c) in enumerate([
        ((-6.45,-7.49,1.12),(-6.78,-4.87,1.94),(-5.77,-1.57,1.21)),
        ((-7.64,-10.03,1.19),(-8.87,-7.14,2.16),(-8.78,-3.96,1.02)),
        ((-8.34,-13.46,1.27),(-10.09,-10.87,2.39),(-10.51,-7.06,1.18)),
        ((-8.61,-16.95,1.23),(-10.38,-14.85,2.08),(-11.88,-11.53,1.08)),
        ((-7.04,-19.41,1.06),(-9.32,-18.47,1.88),(-11.64,-16.11,1.25)),
    ]):
        lock(s,crest,f'fringe_{i}',a,b,c,1.79,1.78)
    train = s.bone('swept_undercoat',g)
    for i,(a,b,c,w,d) in enumerate([
        ((-4.5,-6.7,-1.33),(-5.57,-3.9,-2.99),(-4.09,.96,-3.82),2.42,2.58),
        ((-5.36,-9.84,-2.26),(-7.09,-6.81,-3.72),(-6.12,-.88,-4.61),3.26,2.76),
        ((-6.58,-11.19,-2.19),(-8.97,-8.96,-3.98),(-8.43,-3.95,-5.46),3.51,2.78),
        ((-7.07,-13.12,-1.79),(-10.27,-11.59,-3.27),(-11.21,-6.98,-4.99),3.77,3.08),
        ((-6.63,-15.47,-2.03),(-9.73,-14.82,-3.76),(-12.64,-10.36,-4.99),3.94,3.2),
        ((-6.51,-17.39,-1.87),(-9.49,-17.54,-3.37),(-12.25,-14.25,-5.32),3.5,2.98),
        ((-5.62,-19.04,-1.72),(-7.87,-20.15,-3.05),(-11.18,-19.28,-4.33),3.05,2.72),
        ((-4.38,-19.32,-1.3),(-5.18,-21.59,-2.75),(-7.79,-23.1,-4.22),2.47,2.38),
    ]):
        lock(s,train,f'train_{i:02}',a,b,c,w,d)
    ridge = s.bone('spinal_ruff',g)
    for i,(a,b,c,w,d) in enumerate([
        ((-3.51,-9.74,-2.23),(-4.49,-7.8,-4.17),(-3.47,-3.91,-5.76),2.52,2.52),
        ((-3.98,-12.5,-2.41),(-5.67,-10.56,-4.88),(-5.23,-5.38,-6.34),2.91,2.76),
        ((-4.12,-14.5,-2.48),(-6.68,-13.41,-4.83),(-7.55,-8.08,-6.63),3.13,2.59),
        ((-4.0,-16.67,-2.39),(-6.1,-16.17,-4.78),(-9.53,-12.18,-6.11),2.86,2.67),
        ((-3.58,-18.81,-1.69),(-4.83,-18.68,-4.44),(-8.01,-16.32,-6.08),2.41,2.73),
    ]):
        lock(s,ridge,f'ruff_{i}',a,b,c,w,d)


def grip(s, neck):
    g = s.bone('bound_handholds',neck)
    # Two unobstructed stretches of leather, with the bindings on the back.
    for i,y in enumerate([2.78,4.17,5.56,6.95,8.34,9.73,11.12,12.51,13.9,15.29]):
        s.box(g,f'wrap_{i:02}', WRAP, (0,y,.78),(3.27,1.15,2.48), (0,0,-13))
    for i,y in enumerate([2.22,15.79]):
        s.box(g,f'ferrule_{i}',IRON,(0,y,1.02),(3.58,.78,3.03))
        s.box(g,f'fillet_{i}',HORN,(0,y,1.06),(3.68,.4,3.2))
    for i,y in enumerate([4.78,7.94,11.66,13.65]):
        s.box(g,f'octave_{i}',CORE,(0,y,2.84),(.64,.64,.68),(0,0,45))


def headstock(s, neck):
    g = s.bone('wolf_crown', neck,(0,16.46,1))
    s.box(g,'nut',HORN,(0,16.82,3.18),(3.84,.91,1.05))
    s.box(g,'cap',IRON,(0,17.24,1.1),(3.88,2.09,3.11))
    s.box(g,'head',JADE,(-.11,20.28,.94),(4.22,6.77,3.46),(0,0,9))
    s.box(g,'scroll',WRAP,(-.65,21.09,2.39),(2.86,6.6,1.58),(0,0,11))
    s.box(g,'binding',WRAP,(-1.11,23.33,.87),(3.47,2.38,3.39),(0,0,12))
    s.box(g,'horn_cap',HORN,(-1.02,24.15,.96),(3.11,1.28,3.64),(0,0,7))
    s.box(g,'face_plate',JADE,(-1.18,23.12,2.58),(2.32,2.75,1.49),(-8,18,-28))
    s.box(g,'crest_gem',CORE,(-1.06,23.14,3.17),(1.05,1.05,.71),(0,0,45))
    s.box(g,'poll',IRON,(-1.04,21.33,-.75),(2.22,3.12,1.15),(-11,0,12))
    s.box(g,'crest_plate',HORN,(-1.11,21.83,-1.19),(1.24,1.28,.83),(-11,0,45))
    # Opposed hooks and one long, chisel-ended crown spike.
    for i,(a,b,w,d) in enumerate([
        ((-1.32,23.78,.98),(-1.01,25.8,1.1),2.17,2.48),
        ((-1.01,25.8,1.1),(-.35,27.47,1.42),1.43,1.87),
        ((-.35,27.47,1.42),(.29,28.87,1.62),.62,.91),
        ((-1.64,19.68,.67),(-2.96,21.63,.67),1.51,2.53),
        ((-2.96,21.63,.67),(-3.23,23.69,.84),1.06,1.73),
        ((-3.23,23.69,.84),(-3.12,25.11,1.16),.64,1.01),
        ((1.01,20.47,1.64),(1.72,22.38,1.67),1.42,1.57),
        ((1.72,22.38,1.67),(2.73,23.63,1.97),.75,1.1)
    ]):
        s.beam(g,f'pommel_spike_{i}',HORN,a,b,w,d,lap=.48)
    s.beam(g,'beak',HORN,(-.25,24.25,1.2),(.21,27.59,1.38),.78,1.41,lap=.45)
    s.beam(g,'beak_edge',HORN,(-1.9,24.21,1.12),(-.39,27.72,1.47),.87,1.49,lap=.46)
    s.beam(g,'tip_facet',HORN,(-1.14,25.66,1.91),(.07,28.24,1.69),.65,.81,lap=.36)
    for side in (-1,1):
        s.box(g,f'jaw_{side}',JADE,(side*1.53,18.29,1.52),(1.47,3.49,2.68),
              (-18,side*24,side*22))
    h = s.bone('machine_heads',neck,(0,16.46,1))
    for n,(x,y) in enumerate([(-1.68,20.62),(-.65,18.44),(.62,18.13),(1.59,20.09)]):
        side = (-1 if x<0 else 1)
        s.box(h,f'shaft_{n}',IRON,(side*2.22,y,1.4),(2.56,.66,.83))
        s.box(h,f'tuner_{n}',HORN,(side*3.37,y,1.4),(.87,1.37,1.39),(0,0,-9*side))
        s.box(h,f'button_{n}',IRON,(side*3.42,y,1.97),(.54,.67,.65),(0,0,-9*side))
        s.box(h,f'spool_{n}',HORN,(x,y,2.75),(.94,.94,1.71),(0,0,45))
        s.box(h,f'screw_{n}',IRON,(x,y,3.49),(.54,.54,.73))
        s.beam(h,f'leader_{n}',IRON,(STRINGS[n],16.79,3.52),(x,y,3.52),.35,.36,lap=.38)
    h = s.bone('crown_plume',neck)
    for i,(a,b,c,w,d) in enumerate([
        ((.9,17.44,.42),(2.45,19.78,-.15),(4.17,21.44,-.28),1.93,1.48),
        ((1.31,19.01,.16),(3.44,21.04,.14),(5.01,24.91,-.47),2.2,1.65),
        ((.92,20.58,.11),(2.84,22.91,.21),(3.83,26.91,-.46),2.47,1.72),
        ((-.02,21.35,.32),(1.59,23.58,-.03),(2.55,26.11,.04),2.02,1.87),
        ((.12,19.75,.05),(1.74,21.74,-.58),(3.43,24.91,-.93),1.95,1.49),
    ]):
        lock(s,h,f'plume_{i}',a,b,c,w,d)


def sculpt():
    s = Sculpture()
    root = s.bone('usurpers_growl')
    body = s.bone('axe_guitar_body',root)
    neck = s.bone(NECK,root,PIVOT)
    bearing(s,body,neck)
    chamber(s,body)
    blade(s,body)
    carapace(s,body)
    spine(s,body)
    mane(s,body)
    instrument(s,body,neck)
    grip(s,neck)
    headstock(s,neck)
    return s


def depth_pass(quads, frame, spec):
    """Orthographic depth via a second preview pass, only for contact shading.

    Encode Z as a UV into a two-byte ramp. Use the previewer's unlit path
    for this measurement so that surface orientation cannot bias distances.
    This buffer never enters the project or its six-color palette.
    """
    n = 16384
    digits = np.arange(n)
    lut = np.stack([digits // 128, digits % 128, np.full(n,100), np.full(n,255)],axis=1)
    ramp = dict(arr=lut[None].astype('uint8'), w=n, h=1, uv_w=n, uv_h=1,
                frames=1, emissive=True, fps=0)
    uv = [(v, np.column_stack((n/2+v[:,2]*128, np.zeros(4))), 0)
          for v,_,_ in quads]
    encoded = preview.rasterize_scene(SimpleNamespace(textures=[ramp]),uv,frame,spec,(0,0,0))
    r,g,mask = np.asarray(encoded, dtype=np.float32).transpose(2,0,1)
    depth = np.rint(r/1.12)+np.rint(g/1.12)/128-64
    return depth, mask>0


def render(scene, angles, size, bg, crop=None, margin=1.07):
    """Roll a rigid instrument under the previewer's fixed three lights."""
    quads, pts = scene.collect_quads()
    rotation = preview.matrix_zyx(*angles).T
    quads = [(v@rotation,uv,mat) for v,uv,mat in quads]
    frame = pts@rotation
    if crop:
        center, width = crop
        h = width*size[1]/size[0]
        frame = np.array(center)@rotation + np.array([[-width,-h,-80],[width,h,80]])/2
        margin = 1.
    spec = dict(view='south',res=size,ortho=True,margin=margin)
    lit = preview.rasterize_scene(scene,quads,frame,spec,bg)
    z,mask = depth_pass(quads,frame,spec)
    px = min(np.array(size)/np.ptp(frame[:,:2],axis=0))/margin
    # A small contact shadow between overlapping plates. Opposed samples
    # cancel the gradient on each flat face, including steeply raked frets.
    occ = np.zeros_like(z)
    for radius,weight in ((.17,.19),(.51,.16),(1.12,.12)):
        r = max(1,round(px*radius))
        for dx,dy in ((r,0),(0,r),(.71*r,.71*r),(-.71*r,.71*r)):
            offset = (round(dy),round(dx))
            far = np.roll(z,offset,axis=(0,1))-z
            near = np.roll(z,(-offset[0],-offset[1]),axis=(0,1))-z
            scale = 1.18*radius
            horizon = np.clip(far/scale,-1,1)+np.clip(near/scale,-1,1)
            occ += weight*.25*np.maximum(horizon,0)
    rgb = np.asarray(lit,dtype=np.float32)
    exposure = 1.19 - .15*np.clip((rgb[mask].max(1)-155)/75,0,1)
    rgb[mask] *= (exposure*(1-occ[mask]))[:,None]
    return Image.fromarray(np.clip(rgb,0,255).astype('uint8'))


def typeface(size, bold=False):
    family = 'Arial Bold.ttf' if bold else 'Arial.ttf'
    for path in (Path('/System/Library/Fonts/Supplemental')/family,
                 'DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf'):
        try:
            return ImageFont.truetype(str(path),size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def clay_sheet(scene, scale=1):
    def dim(v):
        return int(round(v*scale))

    def pair(a,b):
        return dim(a),dim(b)

    ink = '#f4efe2'
    mist = '#a6b8be'
    copper = '#efb069'
    bg = (46,59,72)
    paper = Image.new('RGB',pair(3624,2500),(18,26,36))
    pen = ImageDraw.Draw(paper)

    def text(x,y,caption,size,color=ink,bold=True,anchor='lm'):
        pen.text(pair(x,y),caption,fill=color,font=typeface(dim(size),bold),anchor=anchor)

    def panel(x,y,w,h,num,label,sub,fill=bg):
        pen.rectangle([pair(x,y),pair(x+w-1,y+h-1)], fill=fill)
        text(x+35,y+48,num,31,copper)
        text(x+100,y+48,label,31)
        text(x+w-34,y+48,sub,23,'#c0d0d4',False,'rm')

    def shot(x,y,w,h,angles,fill=bg,**kwargs):
        im = render(scene,angles,pair(w,h),fill,**kwargs)
        paper.paste(im,pair(x,y))

    text(45,69,"USURPER’S GROWL",62)
    text(747,74,'ZINOGRE   /   HUNTING HORN',31,mist)
    text(3574,72,'05     /     W1     +     CLAY STUDY',30,copper,True,'rm')
    # Upper register, same projection as the isolated guitar at centre.
    front = (64,79,89)
    panel(18,142,1190,1150,'01','Battle axe','Three-quarter front')
    shot(18,230,1190,1055,(-30,-20,-38))
    panel(1217,142,1190,1150,'02','Face','Orthographic   /   +Z',front)
    shot(1217,230,1190,1055,(0,0,-46),front)
    panel(2416,142,1190,1150,'03','Thunder mane','Three-quarter rear')
    shot(2416,230,1190,1055,(21,-141,38))

    panel(18,1301,606,1133,'04','Profile','+X    /    −X')
    shot(34,1387,284,1021,(0,-90,0))
    shot(322,1387,286,1021,(0,90,0))
    panel(633,1301,1241,1133,'05','Rigid back carry','Full length')
    shot(637,1387,1234,1012,(0,180,139))
    panel(1883,1301,1723,1133,'06','Hardware','Bridge and pickups   /   Headstock')
    shot(1883,1387,1075,1018,(9,-15,-60),crop=((.3,-14.9,1.6),32.9))
    shot(2964,1387,642,1018,(7,-13,-16),crop=((.2,21.89,1),12.55))
    text(38,2466,'WAVE  03     /     CLASSIC SERIES',22,mist)
    text(3580,2466,f'{len(scene.elements)}  CUBES      /      6  MATTE COLORS      /      BLOCKBENCH FREE',22,mist,True,'rm')
    return paper


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage',choices=['w1','w2'],default='w2')
    parser.add_argument('--pass', dest='task', choices=['all','model','studio','motion'], default='all')
    args = parser.parse_args()
    if args.stage == 'w2':
        from zinogre_finish import release
        release(sculpt(), args.task)
        return
    if args.stage == 'w1':
        project = sculpt().clay_project()
        MODEL.parent.mkdir(exist_ok=True)
        SHEET.parent.mkdir(exist_ok=True)
        MODEL.write_text(json.dumps(project,ensure_ascii=False,separators=(',',':')),encoding='utf8')
        scene = preview.BBScene(MODEL)
        print(MODEL, len(scene.elements),'cubes')
        sizes = np.array([np.subtract(e['to'],e['from']) for e in scene.elements.values()])
        print('Minimum dimension %.4f BB' % sizes.min())
        _,corners = scene.collect_quads()
        print('Extents',np.ptp(corners,axis=0).round(6))
        clay_sheet(scene).save(SHEET)
        print(SHEET)


if __name__ == '__main__':
    main()
