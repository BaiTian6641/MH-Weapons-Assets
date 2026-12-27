#!/usr/bin/env python3
"""Headsman's Hamus • W1. Run with /usr/bin/python3 on the art workstation.

The only texture is a shared six-swatch clay atlas. The two holds are pose
selectors. The plate is rendered from the saved BB5 file, including its UVs,
bone hierarchy, selected hold and embedded PNG. Requires Pillow and NumPy.
"""
import base64
import io
import json
import math
from pathlib import Path
import sys
import uuid

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HOME = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(HOME / '_inputs'))
from preview_bbmodel_fast import BBScene, matrix_zyx, build_camera_basis

MODEL = HOME / 'Model/Gogmazios_LS_W1.bbmodel'
PLATE = HOME / 'Preview/w1_silhouette_sheet.png'
COLORS = dict(oiled_iron='#25282f', abyss_indigo='#1f2b44',
              cold_dark_steel='#4b535e', tarnished_gold='#8b7040',
              charred_leather='#2c2522', furnace_ember='#b8421b')
FE, INK, EDGE, AU, HIDE, FIRE = COLORS
xyz = lambda *v: np.array(v, float)
length = np.linalg.norm
deg = math.degrees
rad = math.radians


def unit(a):
    return xyz(math.cos(rad(a)), math.sin(rad(a)))


def normal(v):
    return xyz(-v[1], v[0])


def floats(x):
    return np.round(x, 6).tolist()


def uid(name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'Tass/Hamus/W1/' + name))


def texture():
    a = Image.new('RGB', (48, 32))
    for i, color in enumerate(COLORS.values()):
        x, y = 16 * (i % 3), 16 * (i // 3)
        a.paste(color, (x, y, x+16, y+16))
    b = io.BytesIO()
    a.save(b, format='PNG')
    return dict(name='Hamus_clay.png', id='0', uuid=uid('clay'), internal=True,
                width=48, height=32, uv_width=48, uv_height=32, path='',
                visible=True, render_mode='default', file_format='png',
                source='data:image/png;base64,' + base64.b64encode(b.getvalue()).decode())


class Forge:
    def __init__(self):
        self.nodes = {}
        self.groups = []
        self.outliner = []
        self.elements = []

    def group(self, name, pivot, parent='haft'):
        p = list(pivot)
        self.groups.append(dict(name=name, uuid=uid(name), origin=floats(p + [0]*(3-len(p))),
                                rotation=[0, 0, 0], export=True, visibility=True, isOpen=False))
        node = self.nodes[name] = dict(uuid=uid(name), children=[], isOpen=False)
        (self.outliner if not parent else self.nodes[parent]['children']).append(node)
        self.current = name

    def block(self, label, xy, w, h, depth, material, angle=0, z=0, roll=0, yaw=0):
        p = xyz(*xy, z)
        half = xyz(w, h, depth) / 2
        number = len(self.nodes[self.current]['children']) + 1
        name = f'{self.current}_{number:02}_{label}'
        i = list(COLORS).index(material)
        u, v = i % 3 * 16, i // 3 * 16
        faces = {s: dict(uv=[u+2, v+2, u+14, v+14], texture=0)
                 for s in ('east','west','up','down','north','south')}
        self.elements.append(dict(name=name, uuid=uid(name), type='cube', box_uv=False,
                                  autouv=0, color=i, origin=floats(p),
                                  rotation=floats([roll, yaw, angle]),
                                  faces=faces, visibility=True, export=True,
                                  **{'from': floats(p-half), 'to': floats(p+half)}))
        self.nodes[self.current]['children'].append(uid(name))

    def bar(self, label, a, b, width, depth, mat, z=0, off=0, lap=0, roll=0):
        """A solid running along a chord. off is signed to its left."""
        v = np.subtract(b, a)
        d = length(v)
        m = np.add(a, b)*.5 + normal(v)*(off/d)
        self.block(label, m, d+lap, width, depth, mat,
                   deg(math.atan2(v[1], v[0])), z, roll)

    def pose(self, name, rotation, cover):
        bones = {}
        # The carrier's pivot is at the break between the neck and long grip.
        placement = {'rotation': rotation}
        if cover:
            # Whole-prop attachment, analogous to an item display transform.
            # The bearer stands at the origin facing -Z. Keep the case locked
            # to the crescent. No blade, grip or shell is shortened separately.
            placement.update(position=floats(MOUNT-xyz(*KNUCKLE,0)),
                             scale=[CARRY]*3)
        for bone, channels in [('haft', placement),
                               ('scabbard', {'scale': [cover]*3})]:
            keys = []
            for ch, values in channels.items():
                data = {axis: str(val) for axis, val in zip('xyz', values)}
                keys.append(dict(channel=ch, data_points=[data], time=0,
                                 interpolation='linear', uuid=uid(name+bone+ch)))
            bones[uid(bone)] = dict(name=bone, type='bone', keyframes=keys)
        return dict(name=name, uuid=uid(name), loop='hold', override=True,
                    length=1, snapping=1, animators=bones)

    def output(self):
        data = dict(meta=dict(format_version='5.0', model_format='free', box_uv=False),
                    name="Headsman's Hamus | W1", model_identifier='gogmazios_ls_w1',
                    resolution=dict(width=48, height=32), elements=self.elements,
                    groups=self.groups, outliner=self.outliner, textures=[texture()],
                    animations=[self.pose('drawn_scythe', [0, 0, 0], 0),
                                self.pose('sheathed_back', [0, 180, 87], 1)])
        MODEL.parent.mkdir(parents=True, exist_ok=True)
        MODEL.write_text(json.dumps(data, separators=(',', ':'))+'\n', encoding='utf-8')


# The long axis of the head defines +Y. The grip rakes away from the bite.
KNUCKLE = xyz(-1.6, -24)
MOUNT = xyz(-.8,22.8,5.35)
CARRY = .45
RAKE = -32
ACROSS = unit(RAKE)
DOWN = -normal(ACROSS)
BUTT_LENGTH = 8.6
HANDLE = 45
BUTT = KNUCKLE + DOWN*HANDLE
SHAFT = length(BUTT)
ARC = 70
CHORD = .782*SHAFT
R = CHORD/(2 * math.sin(rad(ARC/2)))
TANGENT = 6
CENTER = -normal(unit(TANGENT))*R
STATIONS = [0, .115, .228, .34, .45, .56, .66, .752, .836, .908, .963, 1]
WIDTHS = [8.6, 8.9, 8.55, 7.95, 7.35, 6.87, 6.02, 4.92, 3.69, 2.43, 1.12, .32]
GAUGES = [3.52, 3.35, 3.04, 2.8, 2.57, 2.32, 2.02, 1.72, 1.38, 1.04, .62, .34]


def blade(t, v=0, offset=0):
    """v=-.5 is the cutting line, +.5 the back. Both use the same stations."""
    w = np.interp(t, STATIONS, WIDTHS)
    return CENTER + (R + w*v+offset)*normal(unit(TANGENT-ARC*t))


def gauge(t):
    return np.interp(t, STATIONS, GAUGES)


def sickle(f):
    f.group('crescent', (0, 0))
    bar = f.bar
    for i, (lo, hi) in enumerate(zip(STATIONS, STATIONS[1:])):
        w, w1 = WIDTHS[i:i+2]
        d = gauge((lo+hi)/2)
        # Each exposed margin joins its own rail. All width changes happen
        # inside the overlap between the recessed edge and the back.
        if i < 10:
            bevel = max(.54, .186*w)
            bar('black_spine', blade(lo, .5), blade(hi, .5), bevel, d*1.14,
                FE, off=-bevel/2, lap=.22)
            bite = max(.45, w*.33)
            bar('hollow_grind', blade(lo, -.5), blade(hi, -.5), bite, d*.61,
                EDGE, off=bite/2, lap=.21)
            web = .65*(w+w1)/2
            if i == 9:
                web = 1.11
            bar('indigo_web', blade(lo, .064), blade(hi, .064), web, d,
                INK, lap=.35 if i < 8 else .22)
            if i < 8:
                # Chamfer at the blade's shoulder. Broad planes, no painted highlights.
                for face in (-1, 1):
                    bar('back_facet', blade(lo, .335), blade(hi, .335),
                        .72 if i < 6 else .53, .38, FE, z=face*(d*.495),
                        roll=face*22, lap=.26)
        else:
            bar('beak_back', blade(lo, .5), blade(hi, .5), .36, .49,
                FE, off=-.18, lap=.08)
            bar('beak_edge', blade(lo, -.5), blade(hi, -.5), .38, .34,
                EDGE, off=.19, lap=.08)
            bar('beak_ridge', blade(lo-.013), blade(.992), .54, .48, INK)

    f.group('cinder_relief', blade(.49), 'crescent')
    # The hammered metal rises from the grind in a broken, windblown crest.
    # Each tuple is a hand-placed root / elbow / lick, in blade coordinates.
    tongues = [
        ((.239,-.30),(.218,-.193),(.211,-.072), .73),
        ((.337,-.32),(.328,-.123),(.307, .019), .85),
        ((.416,-.31),(.384,-.091),(.378,.139), 1.01),
        ((.508,-.31),(.467,.004),(.464,.196), 1.52),
        ((.522,-.17),(.505,.135),(.480,.306), 1.43),
        ((.565,-.23),(.552,-.006),(.529,.097), .76),
        ((.638,-.33),(.615,-.178),(.592,.164), .95),
        ((.709,-.30),(.682,-.061),(.685,.072), .70),
        ((.802,-.30),(.772,-.185),(.761,.037), .51)]
    for bottom, bend, end, wide in tongues:
        a, m, endpt = blade(*bottom), blade(*bend), blade(*end)
        bar('forged_lick', a, m, wide, gauge(bend[0])+.205, EDGE, lap=.21)
        bar('curled_tip', m, endpt, max(.31,wide*.49), gauge(end[0])+.14, EDGE, lap=.31)
    for t0, t1, w, h in [(.219,.294,.53,-.29),(.298,.385,.71,-.244),
                         (.367,.441,.84,-.26),(.431,.508,1.42,-.158),
                         (.491,.566,1.61,-.135),(.549,.632,.91,-.21),
                         (.647,.705,.61,-.273),(.698,.77,.47,-.273)]:
        bar('coal_bank', blade(t0,h), blade(t1,-.26), w, gauge(t0)+.105, EDGE, lap=.26)
    bar('split_flame',blade(.496,-.003),blade(.448,.204),.69,gauge(.448)+.23,EDGE)
    bar('scallop',blade(.591,-.26),blade(.559,-.035),.67,gauge(.559)+.18,EDGE)


def shroud(f):
    f.group('scabbard', (0, 0))
    bar, b = f.bar, f.block
    # Lapped side covers enter the two iron channels on the edges of the case.
    # Both outer margins extend past the blade. A closed shoe locks over the beak.
    for i, (lo, hi) in enumerate(zip(STATIONS, STATIONS[1:])):
        if i == 0:
            lo = .048
        t = (lo+hi)/2
        sw = np.interp(t, STATIONS, WIDTHS)
        pad = .76 if i < 8 else .63
        flare = .15 if i in (1, 5, 8) else 0
        z = gauge(lo)*.575 + .29 + flare
        for sign in (-1, 1):
            bar('lapped_shell', blade(lo), blade(hi), sw+.23, .78,
                INK if i not in (0,9,10) else FE, z=z*sign, lap=.48)
            lip = min(1.62, 1.12+sw*.06)
            bar('rolled_welt', blade(lo, .5*sign, pad*sign),
                blade(hi, .5*sign, pad*sign), lip, z*2+.97,
                FE, off=-sign*lip/2, lap=.37)
        if i in (0, 3, 7, 9):
            v = unit(TANGENT-ARC*lo)
            m = blade(lo)
            b('iron_frog', m, 1.1 if i != 0 else 1.64, WIDTHS[i]+1.86,
              z*2+1.38, FE, TANGENT-ARC*lo)
            b('clasp', m, 1.6, 1.6, z*2+1.7, AU, TANGENT-ARC*lo+45)
            b('rivet', m, .85, .85, z*2+1.93, FE, TANGENT-ARC*lo+45)
            if i in (0, 3):
                b('binding', m+v*.88, .36, WIDTHS[i]+1.65, z*2+1.16, AU, TANGENT-ARC*lo)
                for sign in (-1,1):
                    bar('lancet', blade(lo+.026,sign*.45), blade(lo+.094,0),
                        .67, z*2+1.01, FE, lap=.37)
    v = unit(TANGENT-ARC)
    bar('shoe', blade(1)-v*.94, blade(1)+v*.93, 1.73, 2.48, FE)
    bar('chape', blade(1)+v*.74, blade(1)+v*1.7, 1.04, 1.71, FE)
    bar('terminal', blade(1)+v*1.53, blade(1)+v*2.42, .54, .86, AU)


def guard(f, upper):
    """Open wheels in the blade plane. The bearing receives the spoke roots."""
    if upper:
        hub, radius, start, stop, steps = xyz(0, -1.32), 10.32, 95, 222, 8
        tilt, wall, dep = 0, 1.46, 2.13
        pins, seat = [108, 140, 172, 205], 3.18
        f.group('execution_wheel', hub)
    else:
        hub, radius, start, stop, steps = KNUCKLE+DOWN*7.4, 5.82, -64, 64, 6
        tilt, wall, dep = RAKE, .97, 1.53
        pins, seat = [-43,0,43], 1.39
        f.group('hand_wheel', hub)

    b, bar = f.block, f.bar
    angles = np.linspace(start+tilt, stop+tilt, steps+1)
    m = radius*math.cos(rad((stop-start)/(2*steps)))
    for i, (a1, a2) in enumerate(zip(angles, angles[1:])):
        p, q = hub+unit(a1)*radius, hub+unit(a2)*radius
        bar('felloe', p, q, wall, dep+.025*i, FE, lap=.29)
        if upper:
            bar('inner_lip', p, q, .45, dep+.29+.015*i, FE, off=.42, lap=.22)
    if upper:
        # The return follows the cheek, never crossing it.
        foot = hub + unit(stop)*radius
        bar('return', foot+[.1,.26], (-6.42,-13.1), 1.53, 2.22, FE)
        bar('return_cap', (-6.58,-12.32),(-6.14,-13.78), 1.16, 1.8, FE)
        bar('spur', (-6.32,-13.5),(-5.88,-14.65), .68, 1.24, FE)
        p = hub+unit(start)*radius
        bar('brow', p+[-.39,-.025], p+[.51,-.01], 1.25, 1.95, FE)
    else:
        a = hub + unit(tilt+start)*radius
        bar('quillon', a-DOWN*.32, a+DOWN*3.72, .96, 1.48, FE)
        bar('hook', a+DOWN*3.53, a+DOWN*4.63-ACROSS*.24, .61, 1.07, FE)
        b('bearing', hub, 3.14, 1.86, 2.72, FE, tilt)
        b('bearing_lock', hub, 3.24, .41, 2.81, AU, tilt)

    for j, a in enumerate(pins):
        a += tilt
        u = unit(a)
        def at(r):
            return hub+u*r
        scale = 1 if upper else .73
        bar('spoke', at(seat), at(radius+.14), .76*scale, 1.16*scale, FE)
        # Each nail flares over its shoulder and comes to a short chisel point.
        bar('nail', at(radius+.27*scale), at(radius+2.69*scale),
            .83*scale, 1.25*scale, FE)
        b('boss', at(radius+.08), 1.66*scale, 1.39*scale, dep+.58, FE, a)
        b('square_pin', at(radius+.08), .72*scale, .72*scale,
          dep+.84, AU if upper and j in (0, 2) else EDGE, a+45)
        b('spike_head', at(radius+2.55*scale), .87*scale,
          1.82*scale, 1.91*scale, FE, a)
        b('spike_edge', at(radius+3.04*scale), .48*scale,
          2.13*scale, 2.15*scale, FE, a)
        b('spike_tip', at(radius+3.42*scale), .72*scale, .72*scale,
          1.51*scale, FE, a+45)


def pole(f):
    f.group('leather_haft', KNUCKLE)
    b, bar = f.block, f.bar
    def at(s, x=0):
        return KNUCKLE+DOWN*s+ACROSS*x

    def band(s, h, w, mat, angle=0, roll=0, name='ferrule'):
        b(name, at(s), w, h, w, mat, RAKE+angle, roll=roll)

    bar('tang', at(-.86), at(37.3), 1.88, 1.88, HIDE)
    bar('socket', at(-.56), at(6.38), 2.68, 2.65, FE)
    bar('cuff', at(1.9), at(5.9), 2.32, 2.9, INK)
    for s, h, w, mat in [(0,1.54,3.75,FE),(1.09,.48,3.51,FE),(1.6,.31,3.13,AU),
                         (5.93,.76,3.16,FE),(8.52,.5,2.78,FE),(9.03,.43,2.45,FE)]:
        band(s,h,w,mat)
    # Keep the wheel's first spoke on the mounting sleeve. The full grip is
    # continuous inside raised turns with breaks at the two hand positions.
    for s in np.linspace(9.88,35.08,19):
        band(s, .99, 2.055, HIDE, -16, 5, 'leather_turn')
    for s,h,w,mat in [(22.42,.73,2.27,FE),(23.08,.36,2.16,FE),
                      (35.73,.76,2.37,FE),(36.18,.35,2.29,AU)]:
        band(s,h,w,mat)

    f.group('spear_butt', at(HANDLE-BUTT_LENGTH))
    start = HANDLE-BUTT_LENGTH
    def foot(s, x=0):
        return at(start+s,x)
    # Two meeting facets give each side of the long, narrow diamond a true
    # sloping edge. No sleeve extends down the point.
    bar('tenon',foot(-.2),foot(2.05),1.61,1.66,FE)
    for side in (-1,1):
        bar('shoulder',foot(.05,.56*side),foot(1.42,1.09*side),.56,1.58,FE,lap=.15)
        bar('lance',foot(1.34,1.11*side), foot(8.54,.009*side),.365,.36,FE,lap=.11)
        bar('diamond',foot(1.26,.68*side),foot(6.48,.105*side),.69,.61,FE)
        bar('fuller',foot(1.25,.46*side),foot(4.27,.11*side),.56,1.31,INK)
        # Slope both faces into the same terminal as the left/right cutting rails.
        b('arris',foot(4.95),math.hypot(7.28,.77),.36,.32,FE,RAKE-90,
          .385*side,yaw=side*deg(math.atan2(.77,7.28)))
    bar('heel',foot(.55),foot(3.34),.56,1.59,FE)
    bar('point',foot(3.19),foot(6.94),.42,.58,FE)


def crown(f):
    f.group('gorget', (0,-2))
    b, bar = f.block, f.bar
    # A flared socket, two chamfered indigo pauldrons and a long clean field.
    bar('neck', (0,.51),(-.3,-13.3), 5.18, 3.48, FE)
    bar('upper_plate', (-.05,-1.58),(-.18,-10.45), 7.04, 4.24, INK)
    bar('cant', (-.12,-9.96),KNUCKLE, 3.61, 2.97, FE)
    bar('long_cheek',(-.06,-9.44),(-1.49,-21.92), 3.91, 3.45, INK)
    for k in [-1,1]:
        bar('upper_flare',(k*3.66,-1.18),(k*3.09,-9.98),1.47,3.92,INK,lap=.45)
        bar('outer_rail',(k*4.21,-.41),(k*3.74,-7.12),.72,3.51,FE)
        bar('lower_flare',(k*3.42-.15,-9.3),(k*1.68-1.02,-15.18),1.36,3.41,INK)
        bar('bevel',(k*3.71-.17,-9.34),(k*2.23-1.05,-15.13),.52,2.94,FE)
        bar('skirt',(-1.06+k*1.93,-14.28),(-1.54+k*1.16,-22.13),.93,3.22,INK)
    bar('keel', (-.22,-9.87), (-1.66,-22.66), .79, 3.72, FE)
    bar('inlay',(-.53,-12.71),(-1.1,-18.18),.33,3.86,AU)
    bar('cutoff',(-1.11,-18.07),(-1.75,-19.18),.31,3.82,AU)
    b('cincture',(-1.48,-22.15),4.32,1.05,3.87,FE,-7)
    b('cincture_lip',(-1.4,-21.38),4.14,.42,3.72,FE,-7)
    b('socket_pin',KNUCKLE,2.27,2.27,4.08,FE,32)
    b('pin_face',KNUCKLE,1.23,1.23,4.31,AU,32)
    b('pin_core',KNUCKLE,.67,.67,4.52,FE,32)

    f.group('axle', (0,-1.32))
    hub = xyz(0,-1.32)
    for i, a in enumerate([0,45]):
        b('octagon',hub,6.87,6.87,4.52+.05*i,FE,a)
        b('seat',hub,5.42,5.42,4.83+.05*i,FE,a)
    # Worn iron surrounds the small recessed furnace and the gold fork below.
    b('escutcheon',hub,3.66,3.66,5.14,INK,45)
    b('bezel',hub,1.89,1.89,5.31,AU,45)
    b('recess',hub,1.49,1.49,5.48,FE,45)
    b('coal',hub,.63,1.36,5.56,FIRE,-16)
    for s in (-1,1):
        bar('claw',(s*.87,-2.73),(s*2.42,-5.54),.67,4.94,FE)
        bar('fork',(s*.18,-3.61),(s*1.89,-5.86),.35,4.81,AU)
        bar('prong',(s*1.89,-5.68),(s*2.22,-7.09),.32,4.56,AU)
    bar('tear',(0,-4.25),(-.02,-7.44),.43,4.63,AU)

    f.group('central_horn', (0,2.71))
    # One median crest. Its solid steps all straddle Z=0.
    b('horn_socket',(-.06,2.66),5.66,2.78,4.37,FE,-11)
    b('collar',(.19,3.81),5.26,.68,4.56,FE,-11)
    b('filet',(.28,4.14),4.78,.37,4.18,AU,-11)
    spine = [(.25,3.48),(1.04,6.36),(2.54,8.83),(3.36,10.94),
             (3.66,12.68),(3.54,14.15),(3.21,15.16)]
    sizes = [4.25,3.33,2.36,1.56,.89,.37]
    for i,(p,q) in enumerate(zip(spine,spine[1:])):
        w = sizes[i]
        bar('sweep',p,q,w,w*.85+.2,INK,lap=.4 if i<4 else .11)
        if i<4:
            bar('flute',p,q,w*.46,w*.93+.23,INK,off=-w*.13,lap=.39)
    bar('ridge',(-1.76,3.76),(-1.02,6.32),.67,2.74,FE)
    bar('root',(-1.11,5.97),(.47,8.21),.59,1.96,FE)


def chains(f):
    # A heavy chain changes direction at the shoulder and again at the hip
    # of the plate. The open links bed partway into both faces of the armor.
    bar, b = f.bar, f.block
    route = [(2.85,-2.13,2.42),(3.78,-7.17,2.015),
             (-2.99,-12.69,1.78),(.82,-16.62,1.695)]
    for face in (1,-1):
        f.group('chains_obverse' if face==1 else 'chains_reverse', (2.85,-2.13,0))
        for (x,y,z),(x2,y2,z2),count in zip(route,route[1:],(2,3,2)):
            v = xyz(x2-x,y2-y)
            a = xyz(x,y)
            u = v/length(v)
            n = normal(u)
            pitch = length(v)/count
            turn = deg(math.atan2(v[1],v[0]))
            yaw = -face*deg(math.atan2(z2-z, length(v)))
            for j in range(count):
                mid = a+u*pitch*(j+.5)
                base = z+(z2-z)*(j+.5)/count
                for s in (-1,1):
                    b('link_rail',mid+n*s*.59,pitch-.78,.44,.62,FE,turn,
                      face*(base+.145),yaw=yaw)
                    b('link_bow',mid+u*s*(pitch*.5-.44),.43,1.39,.64,
                      FE,turn,face*(base+.18+(z2-z)*s*(pitch*.5-.44)/length(v)))
                if j:
                    b('cross_link', mid-u*pitch*.5,1.49,.52,.84,EDGE,
                      turn,face*(base+.32-(z2-z)*.5/count),yaw=yaw)
        for i,(x,y,z) in enumerate(route):
            b('staple',(x,y),1.45,1.34,1.01,FE,45,face*(z+.19))
            b('staple_key',(x,y),.73,.68,.53,EDGE,45,face*(z+.61))


def forge():
    f = Forge()
    f.group('haft', KNUCKLE, None)
    sickle(f)
    crown(f)
    guard(f,True)
    guard(f,False)
    chains(f)
    pole(f)
    shroud(f)
    f.output()
    return f


# ---- Plate. Flat swatch illumination, with contact shade from geometric depth. ----

class PlateCamera:
    def __init__(self, scene, pose='drawn_scythe', eye=(0,0,1), roll=0):
        self.basis = matrix_zyx(0,0,roll) @ np.array(build_camera_basis(xyz(*eye)))
        quads, points = scene.collect_quads(pose, 0)
        self.bounds = points @ self.basis.T
        self.faces = []
        for corners, uv, tex in quads:
            p = corners @ self.basis.T
            a, b = p[1]-p[0], p[3]-p[0]
            n = np.cross(a,b)
            if n[2] < 1e-7:
                continue
            n /= length(n)
            u, v = np.mean(uv,axis=0).astype(int)
            rgb = scene.textures[tex]['arr'][v,u,:3].astype(float)
            # Soft key from high left, low fill and a narrow right rim.
            key = max(0, n @ xyz(-.58,.72,.38))
            sky = max(0, n[1])
            rim = max(0, n @ xyz(.87,.46,-.19))
            diffuse = .49 + .49*n[2] + .68*key + .39*sky + .48*rim
            self.faces.append((p, rgb*diffuse, n))

    def point(self, xy):
        return (self.basis @ xyz(*xy,0))[:2]

    def render(self, size, center=None, ppb=None, aa=2):
        W, H = size
        if center is None:
            hi = self.bounds[:,:2].max(0)
            lo = self.bounds[:,:2].min(0)
            center = (hi+lo)/2
            if ppb is None:
                ppb = min(xyz(W-2,H-2)/(hi-lo))
        depth_scale = ppb*aa
        w,h = W*aa,H*aa
        depth = np.full((h,w), -1e4, np.float32)
        buf = np.zeros((h,w,4), np.uint8)
        for quad,rgb,n in self.faces:
            p = quad*depth_scale
            p[:,0] += w*.5-center[0]*depth_scale
            p[:,1] = (h*.5+center[1]*depth_scale)-p[:,1]
            x0,y0 = np.maximum(0, np.floor(p[:,:2].min(0))).astype(int)
            x1,y1 = np.minimum((w,h), np.ceil(p[:,:2].max(0))).astype(int)
            if x1<=x0 or y1<=y0:
                continue
            a, b = p[1]-p[0], p[3]-p[0]
            det = a[0]*b[1] - a[1]*b[0]
            x = (np.arange(x0,x1,dtype=np.float32) + .5-p[0,0]).astype(np.float32)
            y = (np.arange(y0,y1,dtype=np.float32)[:,None]+.5-p[0,1]).astype(np.float32)
            u = (b[1]*x-b[0]*y)/det
            v = (a[0]*y-a[1]*x)/det
            z = p[0,2]+a[2]*u+b[2]*v
            zz = depth[y0:y1,x0:x1]
            mask = (u>=-1e-6)&(u<=1.000001)&(v>=-1e-6)&(v<=1.000001)&(z>zz)
            zz[mask] = z[mask]
            buf[y0:y1,x0:x1][mask] = (*np.minimum(255,rgb),255)

        # Read small contact shadows and the light along exposed arrises
        # from nearby surfaces. Restrict work to visible fragments.
        ys,xs = np.nonzero(buf[:,:,3])
        for start in range(0,len(xs),200000):
            y,x = ys[start:start+200000],xs[start:start+200000]
            z = depth[y,x]
            ao = np.zeros_like(z)
            light = np.zeros_like(z)
            for r, weight in ((.095,.30),(.32,.23),(.97,.18)):
                step = max(2,round(r*depth_scale))
                for dx, dy in ((0,1),(0,-1),(-1,0),(1,0),(.707,.707),(-.707,.707),
                               (.707,-.707),(-.707,-.707)):
                    other = depth[(y+round(dy*step))%h,(x+round(dx*step))%w]
                    dz = (other-z)/step
                    ao += (weight*.125)*np.clip((dz-.16)*1.7,0,1)*np.clip(1.2-dz*step/(depth_scale*4),0,1)
                    if r<.1:
                        light += max(0,-dy-.62*dx)*np.clip(-dz-.24,0,1)*.33
            color = buf[y,x,:3].astype(np.float32)
            color *= (1-ao)[:,None]
            color += (light[:,None]*xyz(12,13,15))
            buf[y,x,:3] = np.clip(color,0,255)
        im = Image.fromarray(buf)
        return im.resize(size,Image.Resampling.LANCZOS) if aa>1 else im


def typeface(style, px):
    choice = {
        'roman': ('Supplemental/Baskerville.ttc',0,'DejaVuSerif.ttf'),
        'bold': ('Avenir Next.ttc',2,'DejaVuSans-Bold.ttf'),
        'sans': ('Avenir Next.ttc',5,'DejaVuSans.ttf'),
        'mono': ('Menlo.ttc',0,'DejaVuSansMono.ttf'),
        'cn': ('Hiragino Sans GB.ttc',0,'DejaVuSans.ttf')
    }
    path, index, fallback = choice[style]
    try:
        return ImageFont.truetype('/System/Library/Fonts/'+path,px,index=index)
    except OSError:
        try:
            return ImageFont.truetype(fallback,px)
        except OSError:
            return ImageFont.load_default(size=px)


def plate(scene):
    W,H = 4680,3310
    paper, dark, muted = '#e6e5df', '#18212b', '#49545c'
    brass, line = '#946738','#b2b5b1'
    sheet = Image.new('RGB',(W,H),paper)
    draw = ImageDraw.Draw(sheet)
    def line_at(x,y,x2,y2,c=line,wt=2):
        draw.line((x,y,x2,y2),fill=c,width=wt)
    def text(x,y,s,style='sans',size=32,color=dark,anchor='ls'):
        draw.text((x,y),s,font=typeface(style,size),fill=color,anchor=anchor)
    def title(x,y,n,label,info=''):
        text(x,y,n,'mono',39,brass)
        line_at(x+76,y-34,x+76,y+3,brass,3)
        text(x+104,y,label,'bold',43)
        if info:
            text(x+104,y+46,info,'sans',30,muted)
    def view(cam, rect, center=None, span=None, scale=None):
        x,y,w,h = rect
        ppb = (w/span if span else scale)
        im = cam.render((w,h),center,ppb)
        sheet.paste(im,(x,y),im)

    draw.rectangle((0,0,W,244),fill=dark)
    text(75,96,'G O G M A Z I O S     /     L O N G   S W O R D     ·     1 4','bold',29,'#c5aa7b')
    text(70,204,'Headsman’s Hamus','roman',118,'#f5f2e8')
    if Path('/System/Library/Fonts/Hiragino Sans GB.ttc').exists():
        text(1106,198,'巨戟龙太刀','cn',53,'#acb2bb')
    text(1800,103,'W1    /    SILHOUETTE','bold',45,'#e6e5df')
    text(1800,170,'Flat clay     ·     Two static poses','sans',36,'#afb8bd')
    for i, (color, label) in enumerate(zip(COLORS.values(),(
            'Oiled iron','Abyss indigo','Cold dark steel','Tarnished gold','Charred leather','Furnace ember'))):
        x = 2715+320*i
        draw.rectangle((x,69,x+277,131),fill=color,outline='#626871',width=2)
        text(x,181,label,'sans',30,'#dde0df')
    # The two orthos have identical scale and vertical registration.
    for x in (1300,2600,4300):
        line_at(x,295,x,1719)
    line_at(60,1766,W-60,1766,muted,3)
    title(66,350,'01','Drawn scythe','Front   +Z')
    title(1360,350,'02','Drawn scythe','Rear   −Z')
    title(2660,350,'03','Three-quarter hero')
    title(4350,350,'04','Edge','+X')
    view(PlateCamera(scene), (54,446,1192,1247))
    view(PlateCamera(scene,eye=(0,0,-1)), (1354,446,1192,1247))
    view(PlateCamera(scene,eye=(.55,.41,1),roll=-22), (2640,412,1620,1296))
    view(PlateCamera(scene,eye=(1,0,0)),(4372,446,232,1247))
    line_at(1576,1810,1576,3253)
    line_at(3490,1810,3490,3253)
    title(66,1860,'05','Sheathed back carry','Curved scabbard   /   Rear view')
    title(1636,1860,'06','Crown and handguard',
          'Central dragon horn, spoked wheels, neck chains and flared cheek')
    title(3550,1860,'07','Points','Curved cutting edge')
    # An untextured 32 BB scale figure belongs solely to this plate.
    carry = PlateCamera(scene,'sheathed_back')
    x,y,w,h = 67,1953,1438,1296
    lo,hi = carry.bounds[:,:2].min(0),carry.bounds[:,:2].max(0)
    ppb = min(xyz(w-2,h-2)/(hi-lo))
    cx,cy = (hi+lo)*.5
    def dummy(l,t,r,b,col):
        def loc(px,py):
            return (round(x+w*.5+(px-cx)*ppb),round(y+h*.5-(py-cy)*ppb))
        draw.rectangle((loc(l,t),loc(r,b)), fill=col)
    dummy(-4,32,4,24,'#c6c8c7')
    dummy(-4,24,4,12,'#bfc2c1')
    dummy(-8.12,24,-4.12,12,'#cbcdc9')
    dummy(4.12,24,8.12,12,'#cbcdc9')
    dummy(-4,11.88,-.06,0,'#c4c7c5')
    dummy(.06,11.88,4,0,'#c4c7c5')
    view(carry,(x,y,w,h))
    text(1472,3148,'32 BB figure','mono',26,muted,'rs')
    text(1472,3199,'45% carry scale','mono',26,muted,'rs')
    hero = PlateCamera(scene,eye=(.47,.45,1),roll=-55)
    view(hero,(1618,1951,1828,1299),(-10,-4.3),52.6)
    tip = PlateCamera(scene,eye=(.27,.29,1),roll=25)
    view(tip,(3534,1943,1094,591),tip.point(blade(1))+[-9,5.0],25.5)
    line_at(3550,2564,4621,2564)
    text(3654,2640,'Diamond spear-butt   /   8.6 BB','sans',30,muted)
    heel = PlateCamera(scene,eye=(-.43,.35,1),roll=-34)
    view(heel,(3534,2680,1094,572),heel.point(BUTT)+[5.48,2.09],14.6)
    PLATE.parent.mkdir(parents=True,exist_ok=True)
    sheet.save(PLATE)


def main():
    forge()
    scene = BBScene(MODEL)
    parts = list(scene.elements.values())
    small = min(min(np.subtract(c['to'],c['from'])) for c in parts)
    print(f"{len(parts)} cubes, {len(scene.bb['elements'])-len(parts)} other elements, min {small:.3f} BB")
    hub = np.array(scene.groups[uid('axle')]['origin'][:2])
    bite, reach = length(blade(1)-hub), length(BUTT-hub)
    print(f'From axle: blade {bite:.3f} BB / shaft {reach:.3f} BB = {bite/reach:.2%}')
    print(f'From arc origin: blade {length(blade(1)):.3f} BB / shaft {SHAFT:.3f} BB = {length(blade(1))/SHAFT:.2%}, turn {ARC}°')
    print('Poses:', ', '.join(scene.clips), flush=True)
    plate(scene)
    print(PLATE)


if __name__ == '__main__':
    main()
