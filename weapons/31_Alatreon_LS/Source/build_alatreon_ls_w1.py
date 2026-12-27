#!/usr/bin/env python3
"""Dark Claw "Demise" | W1 cube sculpt and review plate. Requires NumPy + Pillow."""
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
MODEL = ROOT / 'Model/Alatreon_LS_W1.bbmodel'
SHEET = ROOT / 'Preview/w1_silhouette_sheet.png'
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / '_inputs'))
import preview_bbmodel_fast as preview

# Draft in the official render's picture plane. +Y runs down the shaft towards
# the crown, +Z points through the convex spine, and +X faces the viewer.
UNIT = .109
GRIP = (382, 323)
INK, SCALE, LILAC, STEEL, FLAX, SPIRIT = range(6)
PALETTE = [('volcanic_obsidian', '#211f32'), ('alatreon_violet_scale', '#514276'),
           ('alatreon_abyss_glow', '#9074bc'), ('silver_violet', '#bcbad9'),
           ('weathered_linen', '#dfcbae'), ('spirit_gauge', '#b53483')]
DRAWN, CHARGED, CARRY = 'W1_Drawn', 'W1_Spirit_Charged', 'W1_Sheathed'


def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, '31_Alatreon_LS/W1/' + key))


def vec(v):
    return [round(float(i), 6) for i in v]


def world(p, depth=0):
    return np.array([depth, p[0] - GRIP[0], GRIP[1] - p[1]]) * UNIT


def swatch(i):
    name, rgb = PALETTE[i]
    data = io.BytesIO()
    Image.new('RGB', (16, 16), rgb).save(data, 'PNG')
    return dict(name=name+'.png', id=str(i), uuid=uid(name), path='', internal=True,
                width=16, height=16, uv_width=16, uv_height=16, visible=True,
                render_mode='default', file_format='png',
                source='data:image/png;base64,' + base64.b64encode(data.getvalue()).decode())


def angles(r):
    return vec(np.degrees([math.atan2(r[2, 1], r[2, 2]),
                           math.asin(-np.clip(r[2, 0], -1, 1)),
                           math.atan2(r[1, 0], r[0, 0])]))


class Sculpt:
    def __init__(self):
        self.bb = dict(meta=dict(format_version='5.0', model_format='free', box_uv=False),
                       name='Dark Claw "Demise" | Alatreon LS W1', model_identifier='alatreon_ls_w1',
                       resolution=dict(width=16, height=16), textures=[swatch(i) for i in range(6)],
                       groups=[], elements=[], outliner=[], animations=[])
        self.nodes = {}

    def bone(self, name, pivot, parent=None):
        key = uid(name)
        self.bb['groups'].append(dict(uuid=key, name=name, origin=vec(world(pivot)),
                                      rotation=[0, 0, 0], visibility=True, export=True,
                                      isOpen=parent is None, locked=False, autouv=0))
        branch = self.bb['outliner'] if parent is None else self.nodes[parent]['children']
        self.nodes[name] = dict(uuid=key, children=[])
        branch.append(self.nodes[name])
        return name

    def bar(self, bone, name, a, b, width, depth, color, x=0, end_x=None, roll=0, lap=0, **tints):
        """Cut one cuboid along a chord. Tilt the cross section around the chord."""
        p = world(a, x)
        q = world(b, x if end_x is None else end_x)
        length = np.linalg.norm(q - p)
        axis = (q - p) / length
        normal = np.array([0., -axis[2], axis[1]])
        normal /= np.linalg.norm(normal)
        frame = np.column_stack([np.cross(axis, normal), axis, normal])
        r = frame @ preview.matrix_zyx(0, roll, 0)
        c = (p + q) / 2
        half = np.array([depth * UNIT, length + lap * UNIT, width * UNIT]) / 2
        faces = {f: dict(uv=[0, 0, 16, 16], texture=tints.get(f, color)) for f in preview.FACES}
        key = uid(bone + '/' + name)
        block = dict(type='cube', uuid=key, name=name, origin=vec(c), to=vec(c + half),
                     rotation=angles(r), box_uv=False, autouv=0, color=color,
                     visibility=True, export=True, faces=faces)
        block['from'] = vec(c - half)
        self.bb['elements'].append(block)
        self.nodes[bone]['children'].append(key)

    def pair(self, bone, name, a, b, width, depth, color, x, end_x, roll, **tints):
        for s, suffix in ((1, '_R'), (-1, '_L')):
            self.bar(bone, name+suffix, a, b, width, depth, color,
                     s*x, s*end_x, s*roll, **tints)

    def pose(self, name, case, gauge):
        """One held key per state switch. The rest pose wears the cover."""
        tracks = {}
        for bone, size in [('saya', case), ('spirit_core', gauge)]:
            key = dict(channel='scale', time=0, interpolation='step',
                       data_points=[dict.fromkeys('xyz', str(size))], uuid=uid(name+'/'+bone))
            tracks[self.nodes[bone]['uuid']] = dict(name=bone, type='bone', keyframes=[key])
        self.bb['animations'].append(dict(name=name, uuid=uid(name), loop='hold', length=1.,
                                          snapping=1, override=True, animators=tracks))


def handle(m, weapon):
    h = m.bone('double_bar', GRIP, weapon)
    pom = m.bone('pommel_claw', (220, 304), h)
    m.bar(pom, 'heel', (190, 297), (222, 303), 20, 21, INK, roll=23, south=SCALE)
    m.bar(pom, 'barb', (202, 305), (174, 299), 13, 14, SCALE, roll=-19, south=INK)
    m.bar(pom, 'spur', (173, 298), (154, 292), 3.8, 5, INK, roll=24, north=LILAC)
    m.bar(pom, 'nail', (188, 303), (164, 296), 7, 9, INK, roll=17, south=SCALE)
    m.pair(pom, 'crown', (183, 299), (212, 291), 9, 7, SCALE, 4, 10, 24, south=LILAC)
    m.pair(pom, 'spur_bevel', (166,296), (198,302), 5, 5, SCALE, 3, 8, -24, north=INK)
    m.pair(pom, 'fang', (192, 295), (219, 309), 9, 7, INK, 10, 11, 30, south=SCALE)

    # Two linen hand seats flank a slimmer, exposed length of dark haft.
    m.bar(h, 'rear_seat', (211, 300), (274, 312), 15, 14, INK, roll=10)
    m.bar(h, 'haft', (264, 311), (359, 323), 13, 13, INK, roll=18, south=SCALE)
    m.pair(h, 'shaft_ridge', (267, 310), (351, 320), 5, 5, SCALE, 6, 6, -30, north=INK)
    m.bar(h, 'forward_seat', (348, 322), (430, 326), 16, 15, INK, roll=8)
    m.bar(h, 'socket', (417, 327), (461, 319), 19, 19, INK, roll=18, south=SCALE)
    m.pair(h, 'socket_brow', (423, 323), (464, 309), 8, 6, SCALE, 9, 11, 22, south=LILAC)
    wraps = m.bone('linen_bindings', GRIP, h)
    for label, start, end, n, radius, handed in [
        ('heel', (212,300), (237,305), 3, 25, -1),
        ('rear', (234,305), (271,312), 5, 18, 1),
        ('fore', (353,322), (422,326), 9, 19, -1)
    ]:
        a, b = np.array(start), np.array(end)
        d = (b-a) / np.linalg.norm(b-a)
        across = np.array([-d[1], d[0]])
        step = (b-a) / n
        m.bar(wraps, label+'_underfold', a, b, radius-.4, radius-2, FLAX)
        for i in range(n):
            c = a + (i + .5)*step
            skew = handed * (3.3 if i != n-1 else 2.1)
            # Bias the diagonal seam on the two opposite sides of the wrap.
            for s in (1, -1):
                v = across * (.45*radius) + s*d*skew
                m.bar(wraps, f'{label}_turn_{i}_{s}', c-v, c+v, np.linalg.norm(step)*.82,
                      3.6, FLAX, s*(radius/2-1), roll=handed*10, north=INK, south=SCALE)
                cap = c + s * across * (radius/2-1)
                m.bar(wraps, f'{label}_fold_{i}_{s}', cap-s*d*skew, cap+s*d*skew,
                      3.5, np.linalg.norm(step)*.80, FLAX, -radius*.49, radius*.49,
                      roll=-s*handed*8, east=INK, west=SCALE)
        m.bar(wraps, label+'_lock', b-2*d, b+2*d, radius+.5, radius+.5, INK, roll=8, up=SCALE)

    bow = m.bone('lower_bow', (218, 311), h)
    path = [(213,310), (246,329), (294,348), (344,358), (382,356), (423,347), (460,332)]
    for i, (a, b) in enumerate(zip(path, path[1:])):
        m.bar(bow, f'bow_{i}', a, b, [13,13,15,17,19,22][i], 14+i, INK, lap=6, roll=12, north=SCALE)
    for i, (a, b, w) in enumerate([
            ((222,315),(259,335),7), ((249,329),(300,350),7), ((291,344),(333,354),9),
            ((327,352),(369,360),11), ((364,354),(408,351),12), ((400,348),(448,332),13)]):
        m.pair(bow, f'lamina_{i}', a, b, w, 6, SCALE, 6, 9, -27, south=INK)
    for i, (a,b,w) in enumerate([((299,353),(334,366),6), ((334,361),(378,365),8),
                                  ((373,362),(414,355),7), ((387,349),(427,337),7)]):
        m.bar(bow, f'keel_{i}', a, b, w, 12, SCALE, roll=17, north=INK)
    m.pair(bow, 'heel_join', (215,309), (237,323), 13, 7, INK, 9, 8, -25, south=SCALE)


# Stations along the cutting edge, from the root of the wing to the return.
# Both the bevel and the slip-on edge cover use the same mitered normals.
EDGE = np.array([(453,351), (481,343), (512,326), (545,313), (573,308),
                 (592,311), (611,306), (628,307), (643,314), (655,328),
                 (663,347), (666,368), (664,390), (658,412), (651,430), (642,446)], float)
RIB = [35, 39, 41, 47, 54, 58, 59, 54, 51, 48, 44, 39, 32, 23, 13, 3]


def section_normals():
    t = np.diff(EDGE, axis=0)
    n = np.column_stack([t[:,1], -t[:,0]]) / np.linalg.norm(t, axis=1)[:,None]
    joint = n[:-1] + n[1:]
    joint /= np.sum(joint*n[:-1], axis=1)[:,None]
    return np.vstack([n[0], joint, n[-1]])


NORMAL = section_normals()


def contour(i, distance):
    return EDGE[i] + NORMAL[i]*distance


def sickle(m, weapon):
    blade = m.bone('sickle', (444,329), weapon)
    web = m.bone('obsidian_web', (451,330), blade)
    grind = m.bone('inner_bevel', (476,341), blade)
    glow = m.bone('spirit_core', (603,300), blade)
    for i in range(len(EDGE)-2):
        w = (RIB[i]+RIB[i+1])/2
        back = min(23, .53*w)
        if i < 13:
            m.bar(web, f'web_{i}', contour(i, .60*RIB[i]), contour(i+1, .60*RIB[i+1]),
                  w*(.55 if i >= 9 else .68), back, INK, roll=4, lap=6, north=SCALE)
        if i < 2:
            m.bar(web, f'root_{i}', contour(i, 8), contour(i+1, 8), 15, 15, INK, lap=5)
            continue
        # A sharp lower lip, a recessed violet line and a heavier shoulder.
        m.bar(grind, f'hone_{i}', contour(i, 3), contour(i+1, 3),
              7.6, 5.5, STEEL, lap=3, roll=14)
        m.bar(grind, f'fuller_{i}', contour(i, 8), contour(i+1, 8 if i<13 else 6),
              7.5, 9, LILAC, lap=3, south=SCALE)
        m.bar(glow, f'ember_{i}', contour(i, 7.6), contour(i+1, 7.6 if i<13 else 5),
              5.6, 13.4, SPIRIT, lap=3)
        if i < 13:
            m.pair(grind, f'grind_{i}', contour(i, 17), contour(i+1, 17 if i<12 else 16),
                   11, 7, INK, min(8,back*.39), min(8,back*.39), 28, north=SCALE)
    m.bar(web, 'terminal', (662,424), (647,441), 6, 7, SCALE, roll=18, north=INK)
    m.bar(web, 'hook_back', (655,435), (642,446), 4.8, 5, INK, roll=26, south=SCALE)
    m.bar(web, 'return', (676,406), (666,425), 8, 12, INK, roll=12, south=SCALE)
    m.bar(web, 'bridge', (681,383), (683,349), 10, 16, INK, roll=6)
    m.bar(web, 'tooth', (587,294), (597,295), 12, 13, INK)
    m.bar(grind, 'swept_edge', (655,429), (646,442), 6, 5, STEEL, lap=3, roll=14)
    m.bar(grind, 'end_cut', (649,439), (636,447), 3.3, 3.8, STEEL, roll=22, south=LILAC)
    m.bar(web, 'terminal_back', (678,404), (658,433), 8, 10, INK, roll=-26, south=SCALE)
    return blade


def wing(m, blade):
    # Each primary grows out of the web, flares, then turns through a narrow
    # elbow. Vary the spacing and reach to keep open sky between the primaries.
    quills = m.bone('wing_primaries', (557,278), blade)
    primaries = [
        (19, [(430,334), (459,319), (474,307), (486,297), (498,284)]),
        (24, [(486,325), (505,299), (516,278), (526,258), (541,241)]),
        (25, [(519,303), (536,281), (546,258), (559,240), (577,227)]),
        (27, [(536,289), (568,260), (581,238), (599,222), (622,209)]),
        (31, [(563,276), (605,249), (626,232), (650,218), (680,207)]),
        (29, [(597,269), (634,257), (664,250), (693,249), (725,255)]),
        (28, [(634,265), (668,281), (698,287), (723,297), (747,312)]),
        (30, [(658,289), (689,315), (715,333), (735,354), (750,379)]),
        (25, [(679,319), (699,352), (714,372), (722,394), (724,415)]),
        (20, [(680,351), (690,376), (694,395), (691,410), (684,426)])]
    for i, (root, points) in enumerate(primaries):
        a,b,c,d,e = map(np.array, points)
        thick = root * .79
        tag = f'primary_{i}_'
        # Leave one long, unbroken arris all the way from knuckle to nail.
        m.bar(quills, tag+'root', a, b, root, thick, INK, roll=16, lap=9, south=SCALE)
        m.bar(quills, tag+'shaft', b, c, root*.71, thick*.77, INK, roll=21,
              lap=8, south=SCALE)
        m.bar(quills, tag+'elbow', c, d, root*.46, thick*.52, INK, roll=24,
              lap=7, south=SCALE)
        m.bar(quills, tag+'nail', .27*c+.73*d, .26*d+.74*e, root*.237, thick*.35,
              INK, roll=20, lap=3, south=LILAC)
        direction = e-d
        drift = np.array([direction[1], -direction[0]]) / np.linalg.norm(direction)
        m.bar(quills, tag+'point', .53*d+.47*e+drift*.8, e-drift*1.2, 3.3, 3.8,
              INK, roll=23, south=LILAC)
        m.pair(quills, tag+'vane', a, b, root*.68, 8, SCALE, thick*.48, thick*.47,
               -29, lap=6, north=INK)
        m.pair(quills, tag+'flute', .28*a+.72*b, c, root*.43, 6, SCALE, thick*.54,
               thick*.37, 20, lap=5, south=LILAC)
        m.pair(quills, tag+'sickle', c, .7*d+.3*e, root*.235, 4.6, SCALE,
               thick*.36, thick*.16, 27, lap=4, south=LILAC)

    # A raised, interleaved second row follows the arc. It ties the splayed
    # talons into one crown and turns into a single claw above the return.
    mantle = m.bone('overlapping_scales', (466,326), blade)
    tiles = [
        ((354,359), (388,355), (406,350), 10, 10),
        ((388,354), (424,344), (445,334), 12, 11),
        ((423,344), (455,331), (476,318), 15, 13),
        ((453,337), (487,322), (507,307), 17, 14),
        ((480,327), (512,305), (534,293), 16, 16),
        ((508,309), (539,289), (564,279), 17, 17),
        ((535,293), (566,275), (595,267), 20, 19),
        ((562,280), (597,265), (622,263), 20, 20),
        ((594,269), (626,265), (653,274), 20, 20),
        ((627,269), (652,278), (672,296), 18, 19),
        ((652,283), (672,300), (686,326), 17, 18),
        ((672,306), (685,331), (690,358), 16, 16),
        ((686,338), (690,365), (685,391), 14, 14),
        ((688,369), (682,395), (671,418), 12, 12),
        ((680,396), (670,418), (655,435), 8, 8)]
    for i,(a,b,c,w,x) in enumerate(tiles):
        x = x * .84
        tag = f'scute_{i}_'
        m.pair(mantle, tag+'heel', a, b, w, 8, INK, x-2, x, -31,
               lap=4, south=SCALE)
        m.pair(mantle, tag+'claw', .25*np.array(a)+.75*np.array(b), c, w*.54, 5,
               SCALE, x+3, x+1, 27, north=INK, south=LILAC if i in (1,2,3,6,7,8,9,11,12) else SCALE)


def saya(m, root):
    sheath = m.bone('saya', (505,323), root)
    cover = m.bone('edge_cover', (507,324), sheath)
    for i in range(2,15):
        # Open along the dorsal side, closed over the cutting edge.
        width = 19 if i < 13 else 16
        m.bar(cover, f'welt_{i}', contour(i, 0), contour(i+1, 0), 10, width, INK, lap=5)
        m.pair(cover, f'case_{i}', contour(i, 8), contour(i+1, 8),
               22 if i<13 else 19, 7, SCALE, width*.58, width*.58, 14, lap=5, south=INK)
    m.bar(sheath, 'koiguchi', (498,324), (517,315), 28, 33, INK, roll=6, down=LILAC)
    m.bar(sheath, 'koiguchi_lip', (501,322), (507,319), 30, 34, SCALE, roll=6, down=LILAC)
    m.bar(sheath, 'kojiri', (661,429), (643,451), 16, 23, INK, roll=12, north=SCALE)
    m.bar(sheath, 'kojiri_tip', (649,443), (634,455), 12, 15, SCALE, roll=18, south=LILAC)
    m.bar(sheath, 'chape_band', (667,416), (663,424), 23, 30, INK, roll=9, down=LILAC)
    m.pair(sheath, 'chape_plate', (668,415), (653,438), 13, 6, SCALE, 14, 13, -24, north=INK)
    m.pair(sheath, 'throat_plate', (505,321), (538,303), 15, 6, INK, 17, 15, 22, south=SCALE)
    m.pair(sheath, 'throat_ridge', (530,310), (554,300), 6, 5, SCALE, 17, 15, 28, south=LILAC)


def build():
    m = Sculpt()
    root = m.bone('dark_claw', GRIP)
    draw = m.bone('draw_arc_pivot', (605,368), root)
    handle(m, draw)
    blade = sickle(m, draw)
    wing(m, blade)
    saya(m, root)
    m.pose(DRAWN, 0, 0)
    m.pose(CHARGED, 0, 1)
    m.pose(CARRY, 1, 0)
    MODEL.parent.mkdir(exist_ok=True)
    MODEL.write_text(json.dumps(m.bb, separators=(',', ':')), encoding='utf-8')
    scene = preview.BBScene(MODEL)
    sizes = [np.subtract(el['to'], el['from']) for el in m.bb['elements']]
    print(len(sizes), 'cubes,', len(scene.groups), 'bones, min', round(np.min(sizes), 6))
    for pose in scene.clips:
        _, pts = scene.collect_quads(pose)
        print(pose, len(pts)//8, 'visible, XYZ', vec(np.ptp(pts, axis=0)))
    return scene


def shot(scene, pose, size, view, bg, up=(0,0,1), bank=0, focus=None, margin=1.05,
         samples=2):
    """Reorient the model and its camera together under the previewer's key light."""
    qs, points = scene.collect_quads(pose)
    source = np.array(preview.build_camera_basis(np.array(view, float), up))
    light_view = np.array([.82,.56,1.])
    studio = np.array(preview.build_camera_basis(light_view))
    rotation = studio.T @ preview.matrix_zyx(0,0,bank) @ source
    quads = [(p @ rotation.T, uv, tex) for p,uv,tex in qs]
    bounds = None
    if focus:
        center, span = focus
        c = world(center) @ rotation.T
        offset = .5 * span * UNIT * studio[0]
        bounds = np.array([c - offset, c + offset])
    spec = dict(view=light_view, res=[n*samples for n in size], margin=margin)
    im = preview.rasterize_scene(scene, quads, points @ rotation.T, spec,
                                 bg_rgb=bg, fixed_pts=bounds)
    return im.resize(size, Image.Resampling.LANCZOS) if samples > 1 else im

def typeface(kind, size):
    fonts = {'title': ('Supplemental/Baskerville.ttc', 4, 'DejaVuSerif-Bold.ttf'),
             'label': ('Avenir Next.ttc', 2, 'DejaVuSans-Bold.ttf'),
             'mono': ('Menlo.ttc', 0, 'DejaVuSansMono.ttf')}
    name, index, fallback = fonts[kind]
    file = Path('/System/Library/Fonts') / name
    if file.is_file():
        return ImageFont.truetype(str(file), size, index=index)
    try:
        return ImageFont.truetype(fallback, size)
    except OSError:
        return ImageFont.load_default(size=size)


def plate(scene):
    """Compose a review sheet from the serialized BBScene, including its pose tracks."""
    paper = (232, 233, 238)
    cool = (204, 209, 223)
    fog = (219, 221, 231)
    graphite, accent = '#211f32', '#62488a'
    image = Image.new('RGB', (3600, 3320), paper)
    pen = ImageDraw.Draw(image)

    def text(x, y, value, kind='label', size=34, color=graphite, align='lm'):
        pen.text((x, y), value, font=typeface(kind,size), fill=color, anchor=align)

    def label(x, y, number, title, right=False):
        a = 'rm' if right else 'lm'
        step = -1 if right else 1
        text(x,y,number,'mono',29,accent,a)
        pen.line((x+step*61,y-15,x+step*61,y+15),fill=accent,width=3)
        text(x+step*88,y,title,'label',33,graphite,a)

    def panel(rect, eye, pose=DRAWN, bg=paper, **kwargs):
        x, y, w, h = rect
        image.paste(shot(scene, pose, (w,h), eye, bg, **kwargs), (x,y))

    # The title and palette occupy the open area above the two-handed grip.
    panel((0,0,2270,1180), (1,-.56,.54), bg=cool, bank=5, margin=1.082)
    text(81,84,'31    /    ALATREON     •     LONG SWORD', 'mono',32,accent)
    text(75,194,'Dark Claw “Demise”', 'title',115)
    label(83,305,'01','HERO   /   THREE-QUARTER')
    for i, (_,rgb) in enumerate(PALETTE):
        x = 85 + 119*i
        pen.rectangle((x,383,x+112,414), fill=rgb, outline='#a4a4b4', width=1)

    panel((2270,0,1330,1180), (1,.17,-.21), bg=fog, focus=((613,326),308), margin=1)
    label(2334,1088,'02','HOOK   /   OVERLAPPING TALONS')
    panel((0,1180,1800,780), (1,0,0), margin=1.09)
    panel((1800,1180,1800,780), (-1,0,0), margin=1.09)
    label(83,1270,'03','BROADSIDE   /   +X')
    label(3517,1270,'04','BROADSIDE   /   −X',True)
    pen.line((1800,1232,1800,1908), fill='#c4c4d0',width=2)

    panel((0,1960,1800,500), (1,-.23,.29), bg=fog, focus=((321,327),371), margin=1, bank=-2)
    label(83,2388,'05','DOUBLE-BAR HILT   /   LINEN')
    panel((1800,1960,1800,250), (0,0,-1), bg=cool, up=(1,0,0), margin=1.09)
    panel((1800,2210,1800,250), (0,0,1), bg=cool, up=(-1,0,0), margin=1.09)
    label(1883,2010,'06','EDGE   /   −Z')
    label(1883,2260,'07','SPINE   /   +Z')

    panel((0,2460,1800,780), (1,.26,-.25), CHARGED, bank=-3, margin=1.09)
    panel((1800,2460,1800,780), (-1,.34,-.38), CARRY, bank=6, margin=1.09)
    label(83,2550,'08','SPIRIT CHARGED')
    label(3517,2550,'09','SHEATHED   /   CARRY',True)
    pen.line((1800,2512,1800,3188), fill='#c4c4d0',width=2)

    pen.rectangle((0,3240,3600,3320),fill=graphite)
    text(82,3281,'W1    /    SCULPTED SILHOUETTE     +     FLAT PALETTE','mono',27,paper)
    _, pts = scene.collect_quads(DRAWN)
    stats = (f'{np.ptp(pts[:,1]):.2f} BB LONG     /     {len(scene.elements)} CUBES     /     '
             f'{len(scene.groups)} BONES     /     {len(scene.textures)} COLORS')
    text(3518,3281,stats,'mono',27,paper,'rm')
    SHEET.parent.mkdir(exist_ok=True)
    image.save(SHEET)
    print('Saved', MODEL, 'and', SHEET)


if __name__ == '__main__':
    plate(build())

