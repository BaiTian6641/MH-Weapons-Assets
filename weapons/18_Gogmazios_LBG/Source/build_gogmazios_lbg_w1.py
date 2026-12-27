#!/usr/bin/python3
"""Bethorned Agony • W1. Run with Python 3, NumPy and Pillow.

+Z is the muzzle. Units are Blockbench units. Each of the two hold clips
describes a single static pose. The plate uses the saved model and the
project's Blockbench 5 reader, including its bone hierarchy and face UVs.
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

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / '_inputs'))
from preview_bbmodel_fast import BBScene, matrix_zyx as rot, build_camera_basis

MODEL = ROOT / 'Model/Gogmazios_LBG_W1.bbmodel'
PLATE = ROOT / 'Preview/w1_silhouette_sheet.png'
OPEN, CARRY = 'deployed_aiming', 'sheathed_folded'
PALETTE = dict(oiled_iron='#24272e', abyss_indigo='#1e2a42', cold_dark_steel='#4b535e',
               tarnished_gold='#866c3e', charred_leather='#2a2320', furnace_ember='#b8421b')
IRON, BLUE, STEEL, GOLD, HIDE, COAL = PALETTE
X, Y, Z = np.eye(3)
V = lambda p: np.asarray(p, dtype=float)
unit = lambda v: V(v) / np.linalg.norm(v)
vec = lambda p: V(p).round(6).tolist()
uid = lambda key: str(uuid.uuid5(uuid.NAMESPACE_URL, 'tass/bethorned/w1/' + key))
HUB = V((0, 0, 10))
ZERO = (0, 0, 0)


def angles(m):
    """Decompose a cube frame in Blockbench's ZYX order, including poles."""
    h = math.hypot(m[0, 0], m[1, 0])
    a = math.atan2(m[2, 1], m[2, 2]) if h > 1e-8 else math.atan2(-m[1, 2], m[1, 1])
    b = math.atan2(-m[2, 0], h)
    c = math.atan2(m[1, 0], m[0, 0]) if h > 1e-8 else 0
    return vec(np.degrees([a, b, c]))


def frame(d, up=Y):
    """Return an orthonormal frame along d, with its second axis near up."""
    w = unit(d)
    u = unit(np.cross(up if abs(w @ up) < .999 else X, w))
    return np.column_stack((u, np.cross(w, u), w))


def atlas():
    im = Image.new('RGB', (48, 32))
    for i, color in enumerate(PALETTE.values()):
        x, y = i % 3 * 16, i // 3 * 16
        im.paste(color, (x, y, x+16, y+16))
    raw = io.BytesIO()
    im.save(raw, 'PNG')
    return dict(name='Bethorned_W1_clay.png', uuid=uid('clay'), id='0', saved=False,
                width=48, height=32, uv_width=48, uv_height=32, mode='bitmap',
                render_mode='default', visible=True,
                source='data:image/png;base64,'+base64.b64encode(raw.getvalue()).decode())


class Sculpt:
    def __init__(self):
        self.groups, self.nodes, self.elements = {}, {}, []
        self.tree = []
        self.poses = {OPEN: {}, CARRY: {}}
        self.group('bethorned_agony', (0, -2, -12), None)

    def group(self, key, at=ZERO, parent='bethorned_agony'):
        self.groups[key] = dict(name=key, uuid=uid(key), origin=vec(at), rotation=[0]*3,
                                isOpen=parent is None)
        node = dict(uuid=uid(key), children=[])
        (self.tree if parent is None else self.nodes[parent]).append(node)
        self.nodes[key] = node['children']
        return key

    def track(self, group, channel, rest, folded):
        for label, data in zip((OPEN, CARRY), (rest, folded)):
            tr = self.poses[label].setdefault(uid(group), dict(name=group, type='bone', keyframes=[]))
            tr['keyframes'].append(dict(channel=channel, time=0, uuid=uid(label+group+channel),
                                        interpolation='step', data_points=[dict(zip('xyz', map(str, vec(data))))]))

    def cube(self, g, name, mat, p, size, r=ZERO):
        slot = list(PALETTE).index(mat)
        u, v = slot % 3 * 16, slot // 3 * 16
        faces = {k: dict(uv=[u+3, v+3, u+13, v+13], texture=0)
                 for k in ('east', 'west', 'up', 'down', 'south', 'north')}
        key = g + '/' + str(len(self.nodes[g])) + '/' + name
        h = V(size)*.5
        self.elements.append({'type': 'cube', 'name': name, 'uuid': uid(key), 'origin': vec(p),
                              'from': vec(V(p)-h), 'to': vec(V(p)+h), 'rotation': vec(r),
                              'box_uv': False, 'autouv': 0, 'color': slot, 'faces': faces})
        self.nodes[g].append(uid(key))

    def span(self, g, name, mat, a, b, width, height, up=Y, lap=.12, twist=0):
        d = V(b)-V(a)
        m = frame(d, up) @ rot(0, 0, twist)
        self.cube(g, name, mat, (V(a)+b)*.5, (width, height, np.linalg.norm(d)+2*lap), angles(m))

    def write(self):
        clips = [dict(name=k, uuid=uid(k), length=1, snapping=1, loop='hold', animators=a)
                 for k, a in self.poses.items()]
        doc = dict(meta=dict(format_version='5.0', model_format='free', box_uv=False),
                   name='Gogmazios_LBG_W1', model_identifier='gogmazios_lbg_w1',
                   resolution=dict(width=48, height=32), elements=self.elements,
                   groups=list(self.groups.values()), outliner=self.tree, animations=clips,
                   textures=[atlas()])
        MODEL.parent.mkdir(exist_ok=True)
        MODEL.write_text(json.dumps(doc, separators=(',', ':')), encoding='utf8')


def thorn(b, g, p, direction, reach, foot, across, bend, name):
    """A flared socket and four successively finer cuts, swept off axis."""
    d = unit(direction)
    bend = V(bend)
    def point(t):
        return p + d*reach*t + bend*(t*t)
    steps = [(.035, .25, 1.10, IRON), (.16, .45, .91, BLUE),
             (.39, .66, .64, IRON), (.59, .82, .39, IRON), (.78, 1, .18, STEEL)]
    for j, (a, c, k, color) in enumerate(steps):
        w = max(.30, foot*k)
        b.span(g, name+'_'+str(j+1), color, point(a), point(c), w, max(.30, w*.94),
               across, .04, 45 if j == 0 else 13)


def wing(b, vertical, side):
    # Horizontal limbs bow forwards, sink, then turn around toward the breech.
    # The vertical pair have a shorter, steeper S and a smaller terminal curl.
    name = (('crown', 'keel') if vertical else ('starboard', 'port'))[int(side < 0)]
    radial = side*(Y if vertical else X)
    cross = X if vertical else Y
    def pt(r, h, z):
        return HUB + radial*r + cross*h + Z*z
    if vertical:
        path = [(2.94,0,0), (4.84,.12,1.48), (7.18,.79,2.18), (9.58,.74,1.58),
                (11.56,.05,-.42), (12.98,-1.15,-3.06), (14.04,-1.99,-5.34), (15.96,-2.16,-6.31),
                (17.67,-1.7,-6.06), (18.56,-.52,-4.88), (18.02,.65,-3.53), (16.81,.87,-3.52),
                (16.13,.31,-4.35)]
        widths = [2.65,2.86,3,2.82,2.6,2.26,1.99,1.68,1.39,1.17,.9,.59]
        depths = [1.72,1.87,1.95,1.8,1.63,1.52,1.38,1.18,1,.81,.65,.42]
        fold, mid, tip = (81, 48, 14) if side == 1 else (82, 18, 29)
    else:
        path = [(3,0,0), (6.35,-1.27,1.28), (10.7,-2.07,1.8), (15.05,-2.08,1.12),
                (18.6,-1.04,-.8), (20.47,.79,-3.65), (21.2,3.18,-6.64), (20.15,5.29,-8.83),
                (17.89,6.38,-9.87), (15.42,5.76,-9.36), (14.57,3.54,-7.91),
                (15.63,2.42,-6.88), (17.07,2.68,-6.91), (17.42,3.56,-7.5)]
        widths = [2.86,3.17,3.44,3.53,3.35,2.99,2.47,2.02,1.68,1.4,1.07,.77,.49]
        depths = [1.9,2,2.14,2.15,2.04,1.84,1.65,1.39,1.17,.99,.76,.54,.36]
        fold, mid, tip = (81, 34, -15) if side == 1 else (85, 45, -24)
    pts = [pt(*p) for p in path]
    base, elbow = pts[0], pts[5]
    axis = (-X if vertical else Y)*side
    arm = b.group(name+'_hinge', base, 'bow_collar')
    break_pt = pts[3]
    spar = b.group(name+'_spar', break_pt, arm)
    curl = b.group(name+'_return', elbow, spar)
    b.track(arm, 'rotation', ZERO, axis*fold)
    b.track(spar, 'rotation', ZERO, axis*(mid-fold))
    b.track(curl, 'rotation', ZERO, axis*(tip-mid))

    # Fork and transverse axle. A real pierced window for the sight in the crown.
    for sign in [-1, 1]:
        position = base+cross*sign*1.51-radial*.43
        b.span('bow_collar', name+'_clevis', IRON, position-.93*Z, position+.91*Z,
               2.08, .62, cross, .13)
        b.span('bow_collar', name+'_axle', STEEL, base+cross*sign*1.38, base+cross*sign*1.99,
               1.23, 1.23, Z, .02, 45)
        b.span('bow_collar', name+'_key', IRON, base+cross*sign*1.87, base+cross*sign*2.19,
               .74, .74, Z, .02)
    if name != 'crown':
        b.span(arm, 'pivot_barrel', IRON, base-cross*1.29, base+cross*1.29, 2.38, 2.38, Z, .02, 17)
    for i, (p, q, w, thick) in enumerate(zip(pts, pts[1:], widths, depths)):
        g = arm if i < 3 else spar if i < 5 else curl
        if name == 'crown' and i == 0:
            for s in [-1, 1]:
                off = s*.97*X
                b.span(g, 'sight_arch', BLUE, p+off-.35*Y, q+off, 1.88, .86, cross, .21)
            continue
        # A broad indigo web between two narrower return lips, then an open hook.
        mat = BLUE if i < 8 else [IRON, BLUE, BLUE, STEEL, IRON][i-8]
        b.span(g, ('arc_' if i < 7 else 'volute_')+str(i+1), mat, p, q, thick, w,
               cross, min(.38, thick*.245))
        if i < 7:
            n = frame(q-p, cross)[:,1]
            for s in ([1] if vertical else [-1,1]):
                off = n*s*(w*.5-.045)
                lip = STEEL if (s > 0 and not vertical) or (vertical and s*side > 0) else IRON
                b.span(g, 'rolled_arris', lip, p+off, q+off, thick*.82, .36, cross, .23)
    b.span(arm, 'middle_pivot', IRON, break_pt-cross*(widths[3]*.5+.04),
           break_pt+cross*(widths[3]*.5+.04), 1.62, 1.62, Z, .08, 29)
    b.span(spar, 'knuckle', IRON, elbow-cross*(widths[4]*.5+.04),
           elbow+cross*(widths[4]*.5+.04), 1.89, 1.89, Z, .09, 32)
    for s in [-1, 1]:
        e = elbow + s*cross*(widths[4]/2+.04)
        head = .29 if vertical else .52
        b.span(curl, 'rosette', GOLD, e-.09*s*cross, e+head*s*cross, .92, .92, Z, 0, 45)

    if vertical:
        thorns = [(arm,1,.86,(.04,.19,1),6.44,1.64,.56),
                  (spar,3,.38,(.43,.91,.69),4.62,1.34,.45),
                  (spar,4,.62,(.85,.39,.70),8.71,1.68,.49)]
        nock = pts[6]
        track = pt(1.57, -1.53, -11.03) if side>0 else pt(2.73,0,-9.12)
    else:
        thorns = [(arm,0,.76,(.22,-.19,1),5.35,1.47,.56),
                  (arm,2,.48,(.12,-.89,1),6.17,1.73,.6),
                  (spar,3,.79,(.71,-.31,.82),6.58,1.81,.54),
                  (curl,5,.27,(1,.14,.02),7.56,1.9,-.32),
                  (curl,6,.72,(1,.62,-.5),5.24,1.4,-.39)]
        nock = pts[9]*.39 + pts[10]*.61
        track = pt(2.07, .27, -19.7)
    for k, (g,i,t,d,length,w,kink) in enumerate(thorns):
        loc = pts[i]*(1-t) + pts[i+1]*t
        direction = d[0]*radial + d[1]*cross + d[2]*Z
        curve = (d[2]*radial - d[0]*Z)*kink
        # The lancets lie back in their sockets for transport. Swivel about a
        # buried point in each foot, keeping the stepped blade rigid.
        sweep = ([67, 71, (52 if side>0 else 92)] if vertical else [63, 64, 71, -55, -63])[k]
        barb = b.group(name+'_thorn_'+str(k+1),loc+.73*unit(direction),g)
        turn = axis*sweep
        if vertical and k == 2:
            turn = angles(rot(*(axis*sweep)) @ rot(0,0,-side*14))
        b.track(barb,'rotation',ZERO,turn)
        thorn(b, barb, loc, direction, length, w, cross, curve, 'lancet_'+str(k+1))

    if not vertical:
        # Raised asymmetrical tracery dividing the broad face of the bow.
        inlay = [(6.16,-2.18,2.13),(8.24,-2.32,2.61),(9.76,-1.48,2.77),
                 (10.9,-1.82,2.86),(11.02,-2.64,2.8),(10.36,-2.91,2.76)]
        for j,(a,c) in enumerate(zip(inlay,inlay[1:])):
            b.span(arm,'chased_hook',STEEL if j in (1,2) else IRON,pt(*a),pt(*c), .46,.39,Z,.12)
        b.span(arm,'outer_scallop',IRON,pt(13.32,-1.13,2.43),pt(15.27,-1.48,2.17),.48,.46,Z,.15)
        b.span(spar,'outer_cusp',STEEL,pt(15.25,-1.48,2.17),pt(17.89,-.95,.74),.38,.38,Z,.16)
    # Endpoint on the cam after the two rigid joints move. The cable pays
    # into the catch. Only its longitudinal dimension changes between poses.
    if vertical:
        b.span(curl, 'string_shoe', IRON, nock-.72*cross, nock+.72*cross, 1.84, 1.75, Z, .08, 35)
    else:
        # Follow the return curve so the shoe preserves the scroll opening.
        tangent = unit(pts[10]-pts[9])
        b.span(curl, 'string_shoe', IRON, nock-.46*tangent,nock+.46*tangent,1.38,1.68,cross,.05)
        b.span(curl, 'nock_pin', GOLD,nock-.15*Z,nock-.93*Z,.58,.58,Y,.02,45)
    closed = (base + rot(*(axis*fold)) @ (break_pt-base) +
              rot(*(axis*mid)) @ (elbow-break_pt) + rot(*(axis*tip)) @ (nock-elbow))
    cable = b.group(name+'_bowstring', track, 'string_track')
    span = np.linalg.norm(nock-track)
    b.cube(cable, 'drawn_steel', IRON, track+Z*span*.5, (.30,.30,span+.18))
    # With the stock to starboard, the right cable rides up the shoulder
    # of the breech to clear the comb.
    shift = V((-.43,1.34,0)) if name == 'starboard' else V(ZERO)
    if np.any(shift):
        b.track(cable, 'position', ZERO, shift)
    drawn_in = closed-track-shift
    b.track(cable, 'rotation', angles(frame(nock-track)), angles(frame(drawn_in)))
    b.track(cable, 'scale', (1,1,1), (1,1,np.linalg.norm(drawn_in)/span))


def bowhead(b):
    g = b.group('bow_collar', HUB)
    b.cube(g, 'forged_collar', IRON, HUB, (5.15,4.96,4.02))
    b.cube(g, 'socket', BLUE, HUB-1.4*Z, (4.68,4.68,2.45), (0,0,45))
    b.cube(g, 'boss', IRON, HUB+1.84*Z, (4.13,4.13,.84), (0,0,45))
    b.group('string_track', (0,0,-9.7))
    for vertical in (False, True):
        for side in [-1,1]:
            wing(b, vertical, side)
    # Deep octagonal hollow between the four long raised flutes. The single
    # ember is recessed behind the crown. No transparent pixels or light maps.
    g = b.group('barrel_recoil', HUB)
    b.cube(g, 'bore_floor', IRON, (0,0,12.24), (2.95,2.95,.47))
    b.cube(g, 'touch_hole', COAL, (0,0,12.37), (.61,.61,.34), (0,0,45))
    for i in range(8):
        m = rot(0,0,i*45)
        n = m @ Y
        b.cube(g, 'breech_band', GOLD if i%2 else STEEL,
               HUB+2.54*Z+1.93*n, (1.69,.53,.67), (0,0,i*45))
        b.cube(g, 'fluted_bell', IRON if i%2 else BLUE, HUB+4.02*Z+1.43*n,
               (1.54,.74,3.91), angles(m@rot(10,0,0)))
        if i%2 == 0:
            b.cube(g, 'muzzle_spur', STEEL, HUB+4.45*Z+1.77*n, (.78,.51,4.36),
                   angles(m@rot(12,0,0)))
            b.cube(g, 'beak', IRON, HUB+6.82*Z+1.33*n, (.53,.4,2.23),
                   angles(m@rot(16,0,0)))
            b.cube(g, 'fang', STEEL, HUB+8.24*Z+.94*n, (.3,.30,1.31),
                   angles(m@rot(18,0,0)))


def body(b):
    g = b.group('receiver')
    b.cube(g, 'breech', IRON, (0,0,-5.63), (3.56,3.29,18.9))
    b.cube(g, 'slide', IRON, (0,.21,4.52), (3.12,2.91,9.72))
    b.cube(g, 'feed_block', IRON, (0,-1.69,-3.44), (3.86,1.37,6.22))
    b.cube(g, 'comb', BLUE, (0,1.41,-5.4), (2.72,1.04,16.5))
    b.cube(g, 'throat', BLUE, (0,1.14,4.77), (2.29,.94,7.58), (4,0,0))
    for s in [-1,1]:
        def plate(name, mat, x, y, z, w, h, length, angle=0, bank=0):
            b.cube(g, name, mat, (s*x,y,z),(w,h,length),(angle,0,s*bank))
        plate('upper_bevel', STEEL, 1.39,1.35,-6.23,.81,.59,15.31,0,40)
        plate('mortise', IRON,1.8,-.13,-10.16,.71,2.35,7.52,-4)
        plate('rear_fall', BLUE,2.04,.45,-10.29,.53,1.28,6.62,-6)
        plate('tail_fillet', STEEL,2.12,-.78,-12.17,.42,.32,3.53,-12)
        plate('lock_plate', BLUE,1.91,.39,-3.26,.72,1.59,9.36,4)
        plate('rake', IRON,2.06,-.16,-6.93,.66,1.74,3.17,-26)
        plate('spring', STEEL,2.32,.23,-6.62,.35,.36,3.32,-26)
        plate('forward_cheek', BLUE,1.56,.08,4.45,.81,1.84,7.83,2)
        plate('fore_bevel', STEEL,1.41,1.09,4.47,.61,.51,7.51,2,33)
        plate('shroud', IRON,1.7,-.28,6.46,.87,2.37,2.82,12)
        plate('cheek_tip', BLUE,1.93,-.36,5.39,.48,.85,3.42,14)
        plate('gullet', IRON,1.93,-1.17,-1.87,.52,1.62,5.5,3)
        # Narrow glimpses of the furnace between inclined cast teeth.
        plate('hot_chamber', COAL,2.15,-1.23,-1.68,.32,.81,3.13)
        for j in range(4):
            plate('shutter', IRON,2.24,-1.22,-3.14+j*.99,.45,1.65,.67,-31)
        plate('string_catch', STEEL,2.23,.24,-9.69,.58,.91,1.85,0)
        plate('track_key', GOLD,2.47,.24,-10.09,.35,.72,.72,45)
        plate('breech_lancet', IRON,2.24,.56,-2.52,.36,.48,5.48,5)
        plate('barrel_tie', GOLD,1.84,.15,6.84,.54,2.16,.38,12)
    sight = b.group('axial_iron_sights', (0,2.13,-9))
    b.cube(sight,'shoe',IRON,(0,1.93,-3.49),(1.67,.64,18.75))
    b.cube(sight,'channel',IRON,(0,2.28,-3.43),(.64,.33,17.66))
    b.cube(sight,'backsight',BLUE,(0,2.45,-11.32),(2.11,.73,2.92))
    b.cube(sight,'foresight',IRON,(0,2.44,6.04),(1.44,.93,1.62))
    b.cube(sight,'blade',STEEL,(0,3,6.16),(.34,.66,.62))
    for s in [-1,1]:
        b.cube(sight,'recess_lip',STEEL,(s*.52,2.39,-3.41),(.46,.47,16.96))
        b.cube(sight,'sight_ear',IRON,(s*.66,2.99,-11.61),(.74,1.51,1.58),(-16,0,s*9))
        b.cube(sight,'hood',STEEL,(s*.88,3.29,-11.78),(.39,1.39,.77),(-24,0,s*13))
    b.cube(g,'crown_string_stop',IRON,(-1.59,1.74,-.98),(.91,.85,1.42),(18,0,-12))
    hand = b.group('support_handguard', (0,-2,3.79))
    b.cube(hand,'palm_shelf',IRON,(0,-1.51,3.83),(3.33,1.47,7.18))
    b.cube(hand,'leather_bed',HIDE,(0,-2.3,3.72),(2.86,1.43,6.26),(3,0,0))
    b.cube(hand,'hand_stop',BLUE,(0,-2.51,6.61),(3.32,2.36,1.14),(18,0,0))
    b.cube(hand,'lower_lip',IRON,(0,-2.94,3.97),(2.46,.46,5.57),(3,0,0))
    for s in [-1,1]:
        b.cube(hand,'swept_guard',BLUE,(1.46*s,-1.93,3.88),(.61,.94,6.12),(6,0,0))
        b.cube(hand,'spur',STEEL,(1.66*s,-2.41,5.45),(.41,.35,2.56),(21,0,0))


def drum(b):
    g = b.group('drop_magazine', (0,-1.96,-3.59))
    p = V((0,-3.86,-3.59))
    def disc(name, mat, x, length, diameter, angle=0):
        b.cube(g, name, mat, p+x*X, (length,diameter,diameter), (angle,0,0))
    def octagon(name, mat, x, length, radius):
        for i in [0,45]:
            b.cube(g,name,mat,p+x*X,(length+.018*(i//45),radius*2,radius*.84),(i,0,0))
            b.cube(g,name,mat,p+x*X,(length+.009+.018*(i//45),radius*.84,radius*2),(i,0,0))
    # Bevel cut, transverse drum with dark caps sunk into each steel return.
    octagon('cylinder', IRON, 0, 4.9, 2.69)
    for s in [-1,1]:
        octagon('rim', STEEL, s*2.31, .66, 2.82)
        octagon('cover', BLUE, s*2.61, .41, 2.34)
        disc('axle_seat', IRON, s*2.84, .47, 2.15,45)
        disc('bushing', GOLD, s*3.02, .34, 1.24,45)
        disc('winding_square', IRON, s*3.18, .36, .74,0)
        b.cube(g,'feed_latch',IRON,p+s*2.53*X+1.86*Y,(.94,1.53,1.26))


def grip(b):
    g = b.group('pistol_grip', (0,-1.63,-11.94))
    p = V((0,-1.41,-11.95))
    slope = rot(19,0,0)
    def h(name, mat, x, dist, z, dims, offset=0):
        b.cube(g,name,mat,p+slope@V((x,-dist,z)),dims,(19+offset,0,0))
    h('tang',IRON,0,.66,0,(2.42,2.05,3.01))
    h('palm',HIDE,0,4.06,0,(2.15,6.45,2.52))
    h('heel_swell',HIDE,0,5.88,-.24,(2.29,2.88,2.73),-7)
    h('backstrap',IRON,0,3.59,-1.22,(1.81,5.92,.54),2)
    h('palm_cap',HIDE,0,2.46,-.52,(1.69,2.29,1.85),-16)
    for j in range(2):
        h('finger_rest',HIDE,0,4.3+j*1.25,1.22,(1.92,.48,.55),-10)
    h('ferrule',IRON,0,7.11,-.06,(2.65,1.12,3.38),-9)
    h('heel_plate',STEEL,0,7.55,-.16,(2.28,.45,2.99),-9)
    for s in (-1,1):
        h('scale',HIDE,1.02*s,4.53,0,(.43,4.78,1.99),-2)
        h('leather_binding',HIDE,1.18*s,3.01,0,(.39,.91,2.44),12)
        h('cap_inlay',BLUE,1.14*s,6.61,-.25,(.41,.94,2.87),-12)
        h('pin',GOLD,1.21*s,6.56,-.87,(.34,.51,.51),26)
    g = b.group('trigger_guard', (0,-1.7,-9.3))
    path = [(-11.68,-4.29),(-9.49,-4.49),(-8.04,-4.14),(-7.47,-3.33),(-7.53,-1.5)]
    for i, ((z,y),(zz,yy)) in enumerate(zip(path,path[1:])):
        b.span(g,'guard',IRON,(0,y,z),(0,yy,zz),.48,1.06,X,.16)
    b.cube(g,'sear_housing',IRON,(0,-1.69,-9.32),(2.23,.77,4.67))
    g = b.group('trigger', (0,-1.82,-9.68))
    b.span(g,'hook',STEEL,(0,-1.74,-9.62),(0,-2.91,-10.11),.48,.7,X)
    b.span(g,'shoe',STEEL,(0,-2.84,-10.08),(0,-3.44,-9.69),.39,.74,X)


def stock(b):
    pivot = V((2.3,0,-15.12))
    g = b.group('butt_hinge', pivot)
    b.cube(g,'tang',IRON,(0,-.14,-14.59),(3.69,3.28,2.45))
    b.cube(g,'knuckle',BLUE,(1.33,-.06,-15.11),(2.48,3.18,1.55))
    b.cube(g,'axle',STEEL,pivot,(1.18,3.67,1.18),(0,45,0))
    g = b.group('folding_stock', pivot, g)
    b.track(g,'rotation',ZERO,(0,-179,0))
    def slab(name, mat, y, z, w, h, length, pitch, x=0):
        b.cube(g,name,mat,(x,y,z),(w,h,length),(pitch,0,0))
    slab('pivot_leaf',IRON,0,-15.71,3.87,2.11,1.79,0,.81)
    slab('wrist',IRON,-.39,-17.78,2.72,2.18,5.14,-11)
    slab('spine',IRON,-.84,-21.58,2.91,2.6,8.63,-6)
    slab('cheek',BLUE,.45,-22.38,3.17,1.08,7.33,-3)
    slab('comb',HIDE,.94,-22.43,2.61,.6,6.23,-3)
    slab('toe',IRON,-2.1,-23.41,2.82,2.68,4.92,-22)
    slab('heel',IRON,-1.79,-25.62,3.46,5.78,1.63,-7)
    slab('buttpad',HIDE,-1.84,-26.47,3.21,5.37,.77,-7)
    slab('talon',STEEL,-4.16,-24.86,2.96,.63,2.2,-25)
    for s in [-1,1]:
        slab('lancet',BLUE,-.84,-21.63,.57,1.49,7.61,-9,s*1.37)
        slab('swan_neck',IRON,-1.26,-19.39,.51,.78,4.98,-17,s*1.45)
        slab('comb_edge',STEEL,.1,-22.49,.43,.35,5.91,-3,s*1.52)
        slab('return',BLUE,-2.19,-24.39,.55,2.04,2.34,-24,s*1.37)
        slab('heel_strap',IRON,-1.9,-25.21,.56,4.89,1.12,-7,s*1.58)
        slab('escutcheon',GOLD,-1.45,-24.82,.38,.79,.79,38,s*1.78)


def build():
    b = Sculpt()
    bowhead(b)
    body(b)
    grip(b)
    drum(b)
    stock(b)
    b.write()
    print(len(b.elements), 'cubes in',len(b.groups),'groups')
    return BBScene(MODEL)


# ---- Flat clay orthographs and perspective studies from the exported file ----

def relief(image, depth, normal, scale):
    """Short contact shadows and a restrained edge light for the clay plates."""
    m = depth > -500
    yy, xx = np.nonzero(m)
    n = normal[m]
    z = depth[m]
    h, w = depth.shape
    occlusion = np.zeros_like(z)
    edge = np.zeros_like(z)
    for step in (max(1, round(scale*.038)), max(2, round(scale*.17)), max(3, round(scale*.48))):
        for dx, dy in [(0,1),(1,0),(-1,0),(0,-1),(1,1),(-1,1),(1,-1),(-1,-1)]:
            u, v = dx*step, dy*step
            other = depth[(yy+v).clip(0,h-1),(xx+u).clip(0,w-1)]
            dz = (other-z)*scale
            proj = u*n[:,0]-v*n[:,1]+dz*n[:,2]
            dot = proj / np.sqrt(u*u+v*v+dz*dz)
            occlusion += np.maximum(0, dot-.045) / (1+(dz/(scale*1.66))**2)
            if step <= max(1, round(scale*.04)):
                edge += np.clip((-dz-step*1.65)/(step*3),0,1)
    rgb = image[m]
    rgb *= (1-np.minimum(.52,occlusion*.072))[:,None]
    rgb += (edge*3.8)[:,None]
    image[m] = rgb


def study(scene, view, size, pose=OPEN, *, distance=None, center=None, span=None,
          up=None, roll=0, quality=True, bg=(218,218,214)):
    quads, pts = scene.collect_quads(pose)
    w,h = size
    basis = np.stack(build_camera_basis(V(view),up))
    basis = rot(0,0,roll) @ basis
    mid = V(center) if center is not None else (pts.min(0)+pts.max(0))/2
    def project(verts):
        xyz = (verts-mid) @ basis.T
        if distance:
            f = distance / (distance-xyz[...,2])
            xyz[...,:2] *= f[...,None]
            xyz[...,2] *= f
        return xyz
    loc = project(pts)
    if center is None:
        translation = (loc.min(0)+loc.max(0))[:2]*.5
    else:
        translation = np.zeros(2)
    scale = w/span if span else .923*min(w/np.ptp(loc[:,0]),h/np.ptp(loc[:,1]))
    rgb = np.zeros((h,w,3),np.float32)
    rgb[:] = bg
    depth = np.full((h,w),-1000,dtype=np.float32)
    norm = np.zeros((h,w,3),np.float32)
    key, fill, rim = unit((-.51,.76,.46)),unit((.83,.28,.45)),unit((.22,.87,-.44))
    for corners, tex, idx in quads:
        if distance and np.any((corners-mid) @ basis[2] >= distance-.05):
            continue
        v = project(corners)
        axis = unit(np.cross(corners[1]-corners[0],corners[2]-corners[0]))
        normal = basis @ axis
        dot = normal[2] if not distance else normal[2]-(corners.mean(0)-mid)@axis/distance
        if dot <= 1e-6:
            continue
        v[:,:2] = (v[:,:2]-translation)*[scale,-scale]+[w/2-.5,h/2-.5]
        x0,y0 = np.maximum(0,np.ceil(v[:,:2].min(0)).astype(int))
        x1,y1 = np.minimum([w,h],np.floor(v[:,:2].max(0)).astype(int)+1)
        if x1<=x0 or y1<=y0:
            continue
        # Both projected depth (z/w) and the four clipping planes are affine.
        a,c,d = np.cross(v[1]-v[0],v[2]-v[0])
        if abs(d)<1.e-8:
            continue
        ys,xs = np.ogrid[y0:y1,x0:x1]
        z = v[0,2] - ((xs-v[0,0])*a+(ys-v[0,1])*c)/d
        box = np.s_[y0:y1,x0:x1]
        ok = z>depth[box]
        for start,end in zip(v, np.roll(v,-1,axis=0)):
            dx,dy = (end-start)[:2]
            ok &= (xs-start[0])*dy-(ys-start[1])*dx>=-1.e-6
        if not ok.any():
            continue
        u,t = np.mean(tex,axis=0).astype(int)
        clay = scene.textures[idx]['arr'][t,u,:3]
        val = (.58 + .67*max(0,normal@key) + .29*max(0,normal@fill)
               + .19*max(0,normal@rim) + .095*normal[1])
        sky = .65*normal[1] + .35
        sheen = max(0,normal@unit((-.46,.85,.32)))**12*9
        color = clay*val + np.array([6.,8.,11.])*sky + sheen
        depth[box][ok] = z[ok]
        norm[box][ok] = normal
        rgb[box][ok] = color
    if quality:
        # Keep the working set small at plate resolution.
        pad = int(scale*.52)+3
        for j in range(0,h,380):
            a, c = max(0,j-pad), min(h,j+380+pad)
            shade = rgb[a:c].copy()
            relief(shade,depth[a:c],norm[a:c],scale)
            rgb[j:j+380] = shade[j-a:min(j+380,h)-a]
    return Image.fromarray(np.clip(rgb+.5,0,255).astype('uint8'))


def measure(scene):
    # Receiver is the outer extent of the fixed chassis, from the back of the
    # breech to the nose of the slide. Stock, collar and muzzle are separate.
    chassis = next(node for node in scene.bb['outliner'][0]['children']
                   if node['uuid'] == uid('receiver'))
    pts = np.vstack([scene.cube_data[c][0] for c in chassis['children'] if isinstance(c,str)])
    length = float(np.ptp(pts[:,2]))
    shapes = {k: np.ptp(scene.collect_quads(k)[1],axis=0) for k in (OPEN,CARRY)}
    minimum = min(float(np.min(V(e['to'])-e['from'])) for e in scene.elements.values())
    count = len(scene.elements)
    print('BB dimensions X Y Z', {k: v.round(3).tolist() for k,v in shapes.items()})
    print(f'Receiver {length:.2f} BB, span / chassis {shapes[OPEN][0]/length:.3f}, minimum {minimum:.3f} BB')
    return count, minimum, length, shapes


def typeface(style, size):
    candidates = {
        'book': ('Baskerville.ttc','Georgia.ttf','DejaVuSerif.ttf'),
        'label': ('DIN Alternate Bold.ttf','Arial Bold.ttf','DejaVuSans-Bold.ttf'),
        'text': ('GillSans.ttc','Arial.ttf','DejaVuSans.ttf')
    }
    for f in candidates[style]:
        for base in ('/System/Library/Fonts/Supplemental', '/usr/share/fonts/truetype/dejavu', ''):
            try:
                return ImageFont.truetype(str(Path(base)/f),size)
            except OSError:
                pass
    return ImageFont.load_default()


def sheet(scene):
    count, minimum, length, sizes = measure(scene)
    W,H = 4608,5032
    black = '#1b2028'
    ink, darkgold, ash = '#24272e','#80643b','#535a61'
    bone, brass = '#f4efe3','#c2a373'
    paper = (236,234,228)
    ground = (225,225,221)
    sub = (232,231,225)
    line = '#a4a297'
    image = Image.new('RGB',(W,H),paper)
    draw = ImageDraw.Draw(image)

    def text(x,y,s,style='label',size=35,color=ink,anchor='lm',spacing=0):
        font = typeface(style,size)
        if spacing:
            for ch in s:
                draw.text((x,y),ch,font=font,fill=color,anchor=anchor)
                x += font.getlength(ch)+spacing
        else:
            draw.text((x,y),s,font=font,fill=color,anchor=anchor)

    def render(bounds, view, bg, pose=OPEN, aa=1.36, **kwargs):
        x,y,r,t = bounds
        w,h = r-x,t-y
        pic = study(scene,view,(round(w*aa),round(h*aa)),pose,bg=bg,**kwargs)
        image.paste(pic.resize((w,h),Image.Resampling.LANCZOS),(x,y))

    def title(x,y,index,caption):
        text(x+54,y+70,'%02d'%index,'book',66,darkgold)
        draw.line((x+150,y+48,x+150,y+91),fill=line,width=3)
        text(x+187,y+71,caption,'label',43,ink,spacing=1.2)

    # Frontispiece. The little four-point mark is repeated on the plate rules.
    draw.rectangle((0,0,W,264),fill=black)
    def diamond(x,y,r,color):
        draw.polygon([(x,y-r),(x+r,y),(x,y+r),(x-r,y)],fill=color)
    diamond(150,132,83,brass)
    diamond(150,132,79,black)
    for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
        draw.polygon([(150+dx*r-dy*l,132+dy*r+dx*l)
                      for r,l in ((23,0),(39,11),(103,0),(39,-11))],fill=brass)
    diamond(150,132,15,bone)
    text(303,68,'GOGMAZIOS   /   LIGHT BOWGUN','label',36,brass,spacing=6)
    text(294,166,'Bethorned Agony','book',128,bone)
    draw.line((1363,54,1363,210),fill='#54575a',width=2)
    text(1438,99,'W1   /   SILHOUETTE','label',46,bone,spacing=2)
    text(1438,169,'Flat clay study','text',44,brass)
    for i,(material,color) in enumerate(PALETTE.items()):
        x = 2120+406*i
        draw.rectangle((x,66,x+374,145),fill=color,outline='#65656a',width=2)
        text(x+188,188,material.replace('_',' ').upper(),'label',30,bone,'mm')
    draw.rectangle((0,260,W,266),fill=brass)

    # Large three-quarter, true side, then both straight axial elevations.
    xcut = 2684
    draw.rectangle((0,267,xcut,2545),fill=paper)
    draw.rectangle((xcut,267,W,2545),fill=sub)
    render((6,352,xcut-4,2476),(-.56,.493,1),paper,distance=109,roll=7.5,aa=1.27)
    title(0,267,1,'DEPLOYED    /    FRONT THREE-QUARTER')
    text(62,2454,'THORN SPAN','label',32,ash,spacing=3)
    text(62,2501,f'{sizes[OPEN][0]:.2f} BB','book',48)
    render((xcut+12,350,W-12,1860),(-1,0,0),sub)
    title(xcut,267,2,'DEPLOYED    /    SIDE PROFILE')
    text(W-55,335,'−X','label',34,ash,'rm')
    draw.line((xcut+48,1868,W-48,1868),fill=line,width=2)
    for i,(sign,caption) in enumerate(((1,'FRONT    +Z'),(-1,'REAR    −Z'))):
        x=xcut+962*i
        render((x+10,1883,x+952,2478),(0,0,sign),sub,aa=1.8)
        text(x+481,2494,caption,'label',32,ash,'mm')
    draw.line((xcut,267,xcut,2546),fill=line,width=2)

    # Scope framing keeps the rear notch, front blade and pierced arch on axis.
    y0,y1 = 2546,3826
    draw.rectangle((0,y0,W,y1),fill=ground)
    render((0,y0+116,1562,y1),(0,.09,-1),ground,
           center=(0,.93,10),distance=33.6,span=75.8)
    title(0,y0,3,'AIMING    /    DOWN THE SIGHTS')
    render((1566,y0+110,3015,y1-22),(0,1,0),ground)
    title(1564,y0,4,'DEPLOYED    /    TOP PLAN')
    text(2960,y0+68,'+Y','label',34,ash,'rm')
    render((3020,y0+106,W,y1-10),(.99,1.02,-.78),ground,CARRY,roll=-5)
    title(3017,y0,5,'SHEATHED    /    FOLDED CARRY')
    for x in (1564,3017):
        draw.line((x,y0,x,y1),fill=line,width=2)

    # Details keep the whole gun in the scene, with no cutaway or hidden rig.
    y2 = H-116
    draw.rectangle((0,y1,W,y2),fill=paper)
    title(0,y1,6,'HINGES, FLUTED MUZZLE & THORNED SCROLL')
    title(W//2,y1,7,'LEATHER GRIP, TRIGGER GUARD, DRUM & FOLDING STOCK')
    render((0,y1+127,W//2,y2),(-.195,.203,1),paper,center=(-10.72,.17,10.5),
           distance=96,span=41.9,roll=1)
    render((W//2,y1+127,W,y2),(-.97,-.16,-.226),paper,
           center=(0,-2.53,-12.21),span=33.7,distance=67)
    draw.line((W//2,y1,W//2,y2),fill=line,width=2)
    for y in [y0,y1]:
        draw.line((0,y,W,y),fill=line,width=3)
        for x in ([xcut,1564,3017] if y==y0 else [1564,W//2,3017]):
            diamond(x,y,10,darkgold)
    draw.rectangle((0,y2,W,H),fill=black)
    text(60,y2+60,f'{count} CUBES    /    0 MESHES    /    {minimum:.2f} BB MINIMUM','label',35,bone,spacing=1)
    text(W//2,y2+60,f'RECEIVER   {length:.2f} BB      /      OVERALL   {sizes[OPEN][2]:.2f} BB',
         'label',35,brass,'mm')
    text(W-60,y2+60,'FOLDED   '+ ' × '.join(f'{d:.2f}' for d in sizes[CARRY])+' BB    /    X Y Z',
         'label',35,bone,'rm')
    PLATE.parent.mkdir(exist_ok=True)
    image.save(PLATE,compress_level=5)


if __name__ == '__main__':
    sheet(build())
