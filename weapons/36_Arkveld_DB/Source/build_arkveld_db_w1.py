#!/usr/bin/python3
"""Inspired Ywain | W1. Run with /usr/bin/python3 (Pillow + NumPy)."""
import base64
from io import BytesIO
import json
from math import atan2, degrees, hypot
from pathlib import Path
import sys
import uuid

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / '_inputs'))
from preview_bbmodel_fast import BBScene, matrix_zyx, rasterize_scene

MODEL = ROOT / 'Model/Arkveld_DB_W1.bbmodel'
SHEET = ROOT / 'Preview/w1_silhouette_sheet.png'
BONE, FROST, HORN, IRON, LINK, VEIN = range(6)
PALETTE = [
    ('glacial_bone', '#f7f9ff'), ('frost_plate', '#9db3c8'),
    ('obsidian_horn', '#463e5d'), ('forged_iron', '#292a37'),
    ('chain_steel', '#55576c'), ('dragon_violet', '#9862f5')
]
ZERO = (0, 0, 0)


def uid(label):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'arkveld/db/w1/' + label))


def vec(v):
    return [round(float(a), 5) for a in v]


def swatch(i, name, color):
    buf = BytesIO()
    Image.new('RGB', (16, 16), color).save(buf, 'PNG')
    return dict(name=name + '.png', uuid=uid(name), id=str(i), internal=True,
                width=16, height=16, uv_width=16, uv_height=16, visible=True,
                source='data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode())


def clip(name, length, loop):
    return dict(name=name, uuid=uid(name), length=length, loop=loop,
                snapping=24, override=False, animators={})


def keys(clip, bone, channel, frames):
    track = clip['animators'].setdefault(bone['uuid'], dict(
        type='bone', name=bone['name'], keyframes=[]))
    for frame, value in frames:
        track['keyframes'].append(dict(
            uuid=uid(f"{clip['name']}/{bone['name']}/{channel}/{frame}"),
            channel=channel, time=frame / 24, interpolation='linear',
            data_points=[dict(zip('xyz', vec(value)))]))


def deploy(bone, channel, value, start, stop):
    keys(transform, bone, channel, [(0, ZERO), (start, ZERO), (stop, value), (24, value)])
    keys(opened, bone, channel, [(0, value), (24, value)])


class Blade:
    """Draw in the blade's cutting plane. +X runs from the keel to the fist."""
    def __init__(self, hand, mirror):
        self.hand, self.s = hand, mirror
        self.v = 1
        self.base = np.array([-14.95 * mirror, 22, 0])
        self.root = self.group(None, '', 7.46, 0, fan=16 * mirror)
        for action in (idle, transform, opened):
            keys(action, self.root, 'rotation', [(0, ZERO), (24, ZERO)])
        for frame in (0, 24):
            keys(rest, self.root, 'rotation', [(frame, (0, 0, -18.5 * mirror))])
            keys(rest, self.root, 'position', [(frame, (2.04 * mirror, 0, 0))])

    def point(self, x, y, z=0):
        return self.base + (self.s * x, self.v * y, z)

    def group(self, parent, label, x, y, fan=0):
        name = 'blade_' + self.hand if not label else self.hand + '_' + label
        node = dict(uuid=uid(name), name=name, children=[], isOpen=False)
        (parent['children'] if parent else model['outliner']).append(node)
        model['groups'].append(dict(name=name, uuid=node['uuid'], export=True,
            origin=vec(self.point(x, y)), rotation=[0, 0, fan], visibility=True))
        return node

    def beam(self, bone, name, mat, a, b, width, thick, z=0, roll=0, rise=0):
        """A solid cut from a to b, rolled about its own long axis for the bevel."""
        p = self.point(*a, z - rise / 2)
        q = self.point(*b, z + rise / 2)
        x, y, h = q - p
        center = (p + q) / 2
        radius = np.array([hypot(x, y, h), width, thick]) / 2
        rotation = (self.s * self.v * roll, -degrees(atan2(h, hypot(x, y))),
                    degrees(atan2(y, x)))
        label = f"{bone['name']}_{name}_{len(bone['children']):02}"
        model['elements'].append({
            'type': 'cube', 'name': label, 'uuid': uid(label), 'box_uv': False, 'autouv': 0,
            'from': vec(center - radius), 'to': vec(center + radius), 'origin': vec(center),
            'rotation': vec(rotation), 'color': mat,
            'faces': {d: dict(uv=[0, 0, 16, 16], texture=mat)
                      for d in ('north', 'south', 'east', 'west', 'up', 'down')}})
        bone['children'].append(uid(label))

    def pair(self, bone, name, mat, a, b, width, thick, z, roll=0, rise=0):
        for face in (-1, 1):
            self.beam(bone, name, mat, a, b, width, thick,
                      face * z, face * roll, face * rise)

    def guard(self):
        g = self.group(self.root, 'knuckle_guard', 2.9, 0)
        bar = self.group(g, 'grip', 7.46, 0)
        for roll in (0, 60, 120):
            self.beam(bar, 'shaft', IRON, (7.46,-4.22), (7.46,4.22), .84,.49,0,roll)
        for self.v in (1,-1):
            self.beam(g, 'bow', IRON, (2.85,-.16), (4.84,2.67), 1.35,2.38)
            self.beam(g, 'rail', IRON, (4.23,2.12), (7.82,4.32), 1.22,2.25)
            self.beam(g, 'quillon', IRON, (7.18,3.94), (9.67,6.66), 1.1,2.03)
            self.beam(g, 'finial', LINK, (9.05,6.18), (10.7,7.21), .74,1.56)
            self.beam(g, 'thorn', IRON, (9.62,6.64), (11.64,7.51), .37,.83)
            self.pair(g, 'ogee', LINK, (3.22,.18), (4.94,2.5), .63,.54,1.24, -21)
            self.pair(g, 'rib', LINK, (4.68,2.35), (7.57,4.13), .57,.52,1.27, -18)
            self.pair(g, 'lancet', LINK, (7.17,3.84), (9.76,6.69), .53,.49,1.12,-22,-.29)
            self.beam(bar, 'socket', LINK, (7.46,3.18), (7.46,4.26), 1.21,1.19,0,45)
            self.beam(bar, 'ring', IRON, (7.46,3.2), (7.46,3.6), 1.41,1.38)
            self.beam(bar, 'cuff', LINK, (7.46,2.83), (7.46,3.16), 1.01,.97,0,24)
        self.v = 1
        self.beam(g, 'collar', IRON, (1.83,0), (4.08,0), 2.29,2.98)
        self.beam(g, 'shield', LINK, (2.13,-.66), (3.77,.66), 2.07,3.14)
        self.beam(g, 'boss', IRON, (2.22,0), (3.82,0), 1.68,3.38)
        self.beam(g, 'pin', FROST, (2.61,-.38), (3.39,.38), 1.06,3.63)
        self.beam(g, 'lock', LINK, (2.72,0), (3.28,0), .56,3.84)
        for y in (-1.42, 1.42):
            self.beam(g, 'stud', FROST, (3.82,y), (4.27,y), .46,3.36)

    def wing(self, kind):
        arm = self.group(self.root, kind, 2.95, 0)
        self.k = 1.14 if self.v == 1 else .875
        self.end = 7.5 + 8.25 * self.k
        self.armor(arm, kind)
        last = self.chain(arm, kind)
        self.tip(last, kind)

    def armor(self, arm, kind):
        def p(x,y):
            return x, y if y < 7.5 else 7.5 + (y - 7.5) * self.k
        # A shallow V at the knuckles leads into a long recurved leading edge.
        for a,b,w,d in [
            ((1.53,-.24), (4.85,4.83), 2.6,1.75),
            ((4.28,3.74), (6.65,8.42), 3.68,1.99),
            ((6.21,6.9), (7.18,11.6), 3.83,1.83),
            ((7.1,10.6), (6.95,15.92), 2.89,1.56)]:
            self.beam(arm,'marrow',FROST,p(*a),p(*b),w,d)
        for a,b,w,d in [
            ((.52,-.06), (3.87,6.49), .85,.53),
            ((3.51,5.78), (5.24,10.91), .95,.51),
            ((5.05,10.37), (5.98,14.44), 1.19,.48),
            ((5.92,13.7), (6.0,16.71), .91,.46)]:
            self.beam(arm,'knife',BONE,p(*a),p(*b),w,d)
        for a,b,w,d in [
            ((3.9,2.6), (8.45,6.58), 1.59,2.05),
            ((8.91,6.21), (8.15,9.31), 1.67,1.72),
            ((8.32,8.08), (8.16,13.39), 1.3,1.46),
            ((8.23,12.6), (7.77,16.65), .99,1.26)]:
            self.beam(arm,'spine',BONE,p(*a),p(*b),w,d)

        # Each pair of overlapping coverts straddles the inset fracture.
        for a, b, w, d in [
            ((3.36,2.65), (5.41,5.78), .52,2.23),
            ((5.29,5.56), (6.09,8.71), .58,2.28),
            ((5.95,8.47), (7.02,10.41), .49,2.18),
            ((6.92,10.22), (6.75,13.1), .53,2.08),
            ((6.72,12.92), (7.16,15.39), .43,1.9)]:
            self.beam(arm,'rift',VEIN,p(*a),p(*b),w,d)
        # Root, shoulder, flight feathers and the two lips of the chain mouth.
        plates = [
            ((2.45,1.57), [
                (BONE,(1.12,.17),(4.42,6.13),1.64,.67,.66,-34,.16),
                (BONE,(1.99,.61),(5.04,5.66),1.81,.7,1.14,-13,.35)], [
                (FROST,(3.36,2.53),(7.34,5.94),1.51,.66,1.15,19,.18),
                (BONE,(4.29,3.33),(8.22,7.58),1.03,.62,1.33,27,-.31)]),
            ((5.36,5.35), [
                (BONE,(4.06,5.66),(5.95,11.15),1.57,.79,.68,-29,-.16),
                (BONE,(4.87,4.73),(6.46,10.52),1.85,.77,1.21,-12,-.26)], [
                (BONE,(5.91,4.87),(7.58,10.21),1.54,.65,1.31,13,-.22),
                (BONE,(8.77,6.68),(7.84,11.77),1.64,.65,1.06,26,-.38)]),
            ((6.54,9.43), [
                (FROST,(5.49,9.82),(6.39,14.56),1.53,.69,.67,-33,-.16),
                (BONE,(5.8,8.81),(6.75,13.86),1.68,.68,1.2,-17,-.33)], [
                (BONE,(7.33,9.04),(7.62,14.52),1.51,.63,1.18,11,-.24),
                (FROST,(8.58,8.62),(8.06,13.79),1.13,.67,.9,29,-.22)]),
            ((6.83,12.71), [
                (BONE,(5.89,12.98),(6.15,16.14),1.19,.59,.62,-30,-.13),
                (BONE,(6.28,12.34),(6.69,16.9),1.41,.58,1.03,-13,-.35)], [
                (BONE,(7.77,12.1),(7.48,15.95),1.51,.64,.96,19,-.37)])]
        for i,(pivot, leading, trailing) in enumerate(plates):
            for side,which,rows in [(-1,'edge',leading),(1,'back',trailing)]:
                bone = self.group(arm, f'{kind}_{which}_{i+1}', *p(*pivot))
                for mat,a,b,w,d,z,roll,rise in rows:
                    self.pair(bone,'plume',mat,p(*a),p(*b),w,d,z,roll,rise)
                shift = (.14,.39,.47,.52)[i]
                deploy(bone,'position',(self.s*side*shift,self.v*(.32,.32,.38,.57)[i],0),2+i,10+i)
                turn = -self.s*self.v*side*(2,5,6,8)[i]
                deploy(bone,'rotation',(0,0,turn),2+i,10+i)

    def chain(self, arm, kind):
        # The whole train rides on one shuttle. Each successive pivot sits on
        # the previous tongue, so it stays pinned as it clears the throat.
        pitch = 2.18
        start = self.end - 4 * pitch
        parent = self.group(arm, kind+'_shuttle', 6.95, start)
        deploy(parent, 'position', (0, self.v * (4*pitch - .33), 0), 6, 19)
        for i, turn in enumerate((6, 9, 10, 9)):
            y = start + i * pitch
            link = self.group(parent, f'{kind}_link_{i+1}', 6.95, y)
            self.beam(link,'tongue',IRON, (6.95,y-.32),(6.95,y+pitch+.32), .92,.85)
            self.pair(link,'cheek',LINK, (7.11,y-.08),(6.79,y+1.56),
                      1.28,.4,.46,-9,-.07)
            self.beam(link,'pivot',IRON, (6.64,y-.31),(7.26,y+.31), .88,1.49)
            self.beam(link,'pin',FROST, (6.72,y),(7.18,y), .46,1.62)
            self.beam(link,'tooth',HORN, (6.61,y+.03),(5.67,y+1.77), .76,.73)
            deploy(link, 'rotation', (0,0,self.s*self.v*turn), 16-2*i, 22-2*i)
            parent = link
        return parent

    def tip(self, parent, kind):
        t = self.group(parent, kind+'_sickle', 6.95, self.end)
        def p(x,y):
            return x, self.end + y * self.k
        for a,b,w,d in [
            ((6.94,-.38),(6.72,2.03),2.81,1.43),
            ((6.66,1.46),(6.29,4.01),2.07,1.17),
            ((6.21,3.32),(5.52,5.36),1.35,.95),
            ((5.71,4.96),(4.6,6.71),.8,.66),
            ((5.34,5.74),(3.57,7.87),.33,.34),
            ((8.09,-.03),(7.21,3.49),.61,.73),
            ((7.22,3.15),(5.91,5.42),.56,.6),
            ((6.16,5.04),(3.98,7.55),.39,.38),
            ((5.73,-.1),(5.39,4.25),.55,.47),
            ((5.45,3.84),(4.63,6.26),.47,.41),
            ((4.85,5.88),(3.59,7.86),.34,.33)]:
            self.beam(t,'talon',HORN,p(*a),p(*b),w,d)
        self.pair(t,'facet',HORN,p(6.7,.09),p(5.91,4.8),1.32,.43,.59,-17,-.34)
        self.pair(t,'crown',FROST,p(7.37,-.8),p(6.57,2.43),1.33,.52,.8,18,-.49)
        self.pair(t,'flint',HORN,p(7.62,.59),p(6.04,4.39),.77,.52,.73,25,-.4)


def build():
    global model, idle, opened, transform, rest
    idle = clip('idle_normal', 1, 'loop')
    transform = clip('demon_mode_transform', 1, 'hold')
    opened = clip('demon_mode_open', 1, 'loop')
    rest = clip('dual_sheathed', 1, 'loop')
    model = dict(meta=dict(format_version='5.0', model_format='free', box_uv=False),
        name='Arkveld DB | Inspired Ywain W1', model_identifier='arkveld_db_w1',
        resolution=dict(width=16, height=16), groups=[], outliner=[], elements=[],
        textures=[swatch(i, *item) for i,item in enumerate(PALETTE)],
        animations=[idle,transform,opened,rest])
    for hand, sign in [('left',1), ('right',-1)]:
        blade = Blade(hand, sign)
        blade.guard()
        for blade.v, label in ((1,'primary'),(-1,'reverse')):
            blade.wing(label)
    MODEL.write_text(json.dumps(model, separators=(',', ':'))+'\n')
    print(MODEL, len(model['elements']), 'cubes')


def render_sheet():
    """Frame the saved model and its actual animation tracks in the supplied previewer."""
    duo = BBScene(MODEL)
    single = BBScene(MODEL)
    single.bb['outliner'] = single.bb['outliner'][:1]

    def order(nodes):
        for item in nodes:
            if isinstance(item, str):
                yield single.elements[item]['name']
            else:
                yield from order(item['children'])

    labels = list(order(single.bb['outliner']))
    paper = Image.new('RGB', (4200, 3276), '#111d2b')
    draw = ImageDraw.Draw(paper)
    font = Path('/System/Library/Fonts/Avenir Next.ttc')

    def write(x, y, text, size, color='#eff5fc', weight=2, anchor='lm'):
        face = (ImageFont.truetype(str(font), size, index=weight) if font.exists()
                else ImageFont.truetype('DejaVuSans.ttf', size))
        draw.text((x, y), text, font=face, fill=color, anchor=anchor)

    def shot(size, view, clip='idle_normal', solo=False, roll=0, detail='',
             margin=1.065, bg=(86,107,127)):
        scene = single if solo else duo
        quads, pts = scene.collect_quads(clip, 1)
        if roll:
            rotation = matrix_zyx(0,0,roll).T
            quads = [(v @ rotation, uv, mat) for v,uv,mat in quads]
            pts = pts @ rotation
        frame = pts
        if detail:
            # A tighter camera window still renders all the surrounding geometry.
            focus = [detail in name for name in labels]
            frame = pts.reshape(-1,8,3)[focus].reshape(-1,3)
        return rasterize_scene(scene, quads, pts, dict(res=size, view=view, margin=margin),
                               bg_rgb=bg, fixed_pts=frame)

    def panel(x, y, w, h, title, note, view, **options):
        draw.rectangle((x, y, x+w-1, y+73), '#203246')
        write(x+24, y+37, title, 37)
        write(x+w-24, y+38, note, 28, '#c0d3e7', 5, 'rm')
        paper.paste(shot((w,h-74),view,**options), (x,y+74))

    write(40, 84, 'Inspired Ywain', 82, weight=0)
    write(724, 91, '36    /    ARKVELD    /    DUAL BLADES', 36, '#adc7e1')
    write(3586, 87, 'W1     /     SILHOUETTE STUDY', 38, anchor='rm')
    for i,(_, color) in enumerate(PALETTE):
        x = 3650 + i*86
        draw.rectangle((x, 60, x+81, 115), color)

    hero = [.61,.32,1]
    panel(36,176,1360,1712,'Normal mode','3/4',hero)
    panel(1416,176,1518,1712,'Demon mode','3/4',hero,clip='demon_mode_open')
    panel(2954,176,1210,846,'Knuckle guard','DIAGONAL GRIP',[.25,.19,1],
          solo=True,roll=25,detail='knuckle_guard',margin=1.17,bg=(107,128,148))
    panel(2954,1042,1210,846,'Chain edge','OPEN',[.25,.22,1],
          clip='demon_mode_open',solo=True,roll=28,detail='primary_link',
          margin=2.04,bg=(107,128,148))

    y = 1908
    panel(36,y,1010,1332,'Front','+Z','south')
    panel(1066,y,1010,1332,'Rear','−Z','north',bg=(67,86,106))
    panel(2096,y,282,1332,'Edge','+X','east',solo=True)
    panel(2398,y,684,1332,'Sheathed','PAIR','south',clip='dual_sheathed')
    panel(3102,y,1062,1332,'Left blade','REFERENCE ANGLE','south',solo=True,roll=24)
    paper.save(SHEET)
    print(SHEET, paper.size)


if __name__ == '__main__':
    build()
    render_sheet()
