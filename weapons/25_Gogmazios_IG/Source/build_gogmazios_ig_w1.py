#!/usr/bin/env python3
"""Limbo Llor | W1. Run with Python 3, Pillow and NumPy from any directory."""
import base64
from copy import copy
import io
import json
import math
import sys
import uuid
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "Model/Gogmazios_IG_W1.bbmodel"
SHEET = ROOT / "Preview/w1_silhouette_sheet.png"
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "_inputs"))
import preview_bbmodel_fast as preview

# The six swatches are solid throughout. Only fire_blast uses fullbright.
IRON, BLUE, EDGE, HIDE, GOLD, FIRE = range(6)
PALETTE = ("#242B3A", "#3C507D", "#718CAC", "#3B3340", "#A17D50", "#F2601B")
ZERO = (0, 0, 0)
V = np.array
rot = preview.matrix_zyx
BEETLE = V([-9.4, -5.35, 1.45])
PIN = (-1.25, 0, 1.85)


def uid(name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "limbo-llor/w1/" + name))


def xyz(point):
    return np.round(point, 6).tolist()


def euler(frame):
    x, y, z = frame.T
    return np.rad2deg([math.atan2(y[2], z[2]), math.asin(np.clip(-x[2], -1, 1)),
                       math.atan2(x[1], x[0])])


def unit(v):
    return v / np.linalg.norm(v)


def swatch(i):
    buf = io.BytesIO()
    chip = Image.new("RGBA", (16, 16), PALETTE[i])
    if i == FIRE:
        # Blockbench's emissive shader reads low alpha as high light, then outputs opacity 1.
        chip.putalpha(32)
    chip.save(buf, "PNG")
    name = ("oiled_iron", "abyss_indigo", "slate_edge", "charred_leather",
            "tarnished_gold", "fire_blast")[i]
    return dict(name=name + ".png", uuid=uid("tex/" + name), id=str(i), path="",
                width=16, height=16, uv_width=16, uv_height=16, visible=True,
                internal=True, file_format="png", render_mode="emissive" if i == FIRE else "default",
                source="data:image/png;base64," + base64.b64encode(buf.getvalue()).decode())


class Model:
    def __init__(self):
        self.bb = dict(meta=dict(format_version="5.0", model_format="free", box_uv=False),
                       name="Limbo Llor | Gogmazios IG W1", model_identifier="gogmazios_ig_w1",
                       resolution=dict(width=16, height=16), textures=list(map(swatch, range(6))),
                       groups=[], outliner=[], elements=[], animations=[])
        self.nodes = {}
        self.offset = V(ZERO)

    def bone(self, name, origin=ZERO, parent=None):
        key = uid("bone/" + name)
        self.bb["groups"].append(dict(name=name, uuid=key, origin=xyz(self.offset + origin),
                                      rotation=ZERO, export=True, visibility=True, autouv=0,
                                      isOpen=False, locked=False))
        tree = self.bb["outliner"] if parent is None else self.nodes[parent]["children"]
        self.nodes[name] = dict(uuid=key, children=[])
        tree.append(self.nodes[name])
        return name

    def box(self, bone, name, center, size, color, angles=ZERO, **facets):
        c, half = self.offset + center, V(size) / 2
        key = uid(bone + "/" + name)
        faces = {face: dict(texture=facets.get(face, color), uv=[0, 0, 16, 16])
                 for face in preview.FACES}
        cube = dict(name=name, type="cube", uuid=key, box_uv=False, autouv=0,
                    origin=xyz(c), rotation=xyz(angles), faces=faces, color=color,
                    visibility=True, export=True, to=xyz(c + half))
        cube["from"] = xyz(c - half)
        self.bb["elements"].append(cube)
        self.nodes[bone]["children"].append(key)

    def bar(self, bone, name, a, b, width, depth, color, *, roll=0, normal=(0, 0, 1),
            lap=.12, **facets):
        """Lay a solid between stations. Local Z follows the face or radial normal."""
        p, q = V(a), V(b)
        x = unit(q - p)
        y = unit(np.cross(normal, x))
        frame = np.column_stack((x, y, np.cross(x, y))) @ rot(roll, 0, 0)
        self.box(bone, name, (p + q) / 2, (np.linalg.norm(q - p) + lap, width, depth),
                 color, euler(frame), **facets)

    def clip(self, name, length, tracks, loop="hold"):
        animators = {}
        for bone, channels in tracks.items():
            keys = []
            for channel, samples in channels.items():
                for time, point in samples:
                    data = dict(zip("xyz", map(str, point)))
                    keys.append(dict(channel=channel, time=time, data_points=[data],
                                     interpolation="linear", uuid=uid(f"{name}/{bone}/{channel}/{time}")))
            animators[self.nodes[bone]["uuid"]] = dict(name=bone, type="bone", keyframes=keys)
        self.bb["animations"].append(dict(name=name, uuid=uid("pose/" + name), length=length,
                                          snapping=12, override=True, loop=loop, animators=animators))


def coil(m, bone, stations, phase, divisions, squash):
    """Stations specify X, radius, ribbon width and thickness at each full turn."""
    n = (len(stations) - 1) * divisions

    def point(t):
        i = min(len(stations) - 2, int(t))
        x, r, w, h = V(stations[i]) + (t - i) * (V(stations[i + 1]) - stations[i])
        angle = math.radians(phase + 360 * t)
        radial = V((0, math.cos(angle), math.sin(angle)))
        return V((x, 0, 0)) + radial * (r, r, r * squash), radial, w, h

    for i in range(n):
        p = point(i / divisions)[0]
        q = point((i + 1) / divisions)[0]
        _, normal, width, depth = point((i + .5) / divisions)
        m.bar(bone, f"ribbon_{i+1:02}", p, q, width, depth, BLUE, normal=normal,
              lap=depth * .54, down=IRON, up=EDGE, north=IRON)


def haft(m):
    root = m.bone("glaive_root")
    front = m.bone("forward_grip", (1.6, 0, 0), root)
    rear = m.bone("fold_joint", PIN, root)
    handle = m.bone("aft_grip", (-9, 0, 0), rear)
    # Each half encloses a core. The two end faces meet on the split plane.
    for bone, lo, hi, sign in ((front, PIN[0], 5.46, 1), (handle, -16.6, PIN[0], -1)):
        x = (lo + hi) / 2
        m.box(bone, "covered_core", (x, 0, 0), (hi - lo, .61, .61), FIRE)
        m.box(bone, "shaft", (x, 0, 0), (hi - lo, 1.16, 1.16), HIDE, up=IRON, down=IRON)
        m.box(bone, "grip_chamfer", (x, 0, 0), (hi - lo - .06, 1.14, 1.14), IRON, (45, 0, 0))
        end = hi if sign == 1 else lo
        for i, (d, length, h, mat) in enumerate([
                (.15, .48, 1.51, BLUE), (.53, .35, 1.46, GOLD), (.96, .55, 1.54, IRON),
                (1.48, .32, 1.33, BLUE)]):
            m.box(bone, f"ferrule_{i}", (end - sign*d, 0, 0), (length, h, h), mat,
                  (22.5 if i == 2 else 0, 0, 0))
        for i, d in enumerate((.43, 1.02, 1.46)):
            h = (1.64, 1.57, 1.36)[i]
            m.box(bone, f"lock_{i}", (PIN[0] + sign*d, 0, 0),
                  ((.86, .34, .4)[i], h, h), (IRON, GOLD, BLUE)[i])
        for side in (-1, 1):
            m.bar(bone, f"knuckle_{side}", (PIN[0] + sign*.65, .46*side, .48),
                  (PIN[0] + sign*.18, .46*side, PIN[2]), .72, .45, BLUE,
                  normal=(0, 1, 0), up=IRON)
    for grip, count, start, twist in [(handle, 14, -13.88, -11), (front, 4, .94, 11)]:
        for i in range(count):
            m.box(grip, f"bound_hide_{i}", (start+i*.78, 0, 0), (.54, 1.23, 1.30),
                  HIDE, (0, 0, twist), south=IRON, north=IRON)
    hub = m.bone("hinge_pin", PIN, root)
    for side in (-1, 1):
        m.box(hub, f"catch_{side}", (PIN[0], 0, side*.82), (1.48, 1.03, .33), BLUE)
        m.box(hub, f"latch_{side}", (PIN[0], 0, side*.96), (.56, .56, .31), GOLD, (0, 0, 45))
    m.box(hub, "axle", PIN, (.83, 1.69, .83), IRON, (0, 45, 0))
    for s in (-1, 1):
        m.box(hub, f"pin_cap_{s}", (PIN[0], .79*s, PIN[2]), (.75, .32, .75), GOLD, (0, 45, 0))
    return root, rear


def head(m, root):
    neck = m.bone("head_spiral", (5, 0, 0), root)
    m.box(neck, "fire_blast_rod", (9.06, 0, 0), (7.85, .91, .91), FIRE)
    m.box(neck, "hot_lance", (12.40, 0, 0), (3.38, 1.04, 1.04), FIRE, (22.5, 0, 0))
    for s in (-1, 1):
        m.bar(neck, f"hot_flank_{s}", (13.75, .27*s, 0), (16.35, .05*s, 0), .54, .70, FIRE)
    m.box(neck, "hot_tip", (16.56, 0, 0), (1.26, .36, .43), FIRE)
    coil(m, neck, [(4.95, .71, .77, .36), (6.21, .81, .70, .36), (7.59, .96, .74, .36),
                   (9.18, 1.36, .84, .39), (11.16, 1.91, 1.01, .45), (13.76, 2.55, 1.33, .56)], 0, 10, .88)

    for s, side in ((1, "upper"), (-1, "lower")):
        blade = m.bone("blade_" + side, (13.1, s*2.47, 0), neck)
        barb = m.bone("crescent_" + side, (12.8, s*2.88, 0), blade)

        def cut(part, name, p, q, w, thick, color, cant=0, z=0, **kwargs):
            m.bar(part, name, (p[0], p[1]*s, z), (q[0], q[1]*s, z), w, thick, color,
                  roll=cant*s, **kwargs)

        # Long parallel cutting lines, with the bevels meeting at fine punched tips.
        cut(blade, "heel", (11.97, 2.58), (14.81, 2.44), 1.71, 1.46, IRON, 10)
        cut(blade, "blade_web", (14.01, 2.46), (20.73, 2.25), 1.26, 1.05, BLUE, 9)
        cut(blade, "blade_middle", (20.36, 2.25), (26.4, 2.05), .91, .82, BLUE, 9)
        cut(blade, "blade_point", (26.1, 2.07), (28.84, 1.97), .62, .61, BLUE, 9)
        cut(blade, "tip", (28.47, 1.96), (29.98743, 1.86), .33, .36, EDGE, 9, lap=0)
        cut(blade, "cutting_plane", (14.25, 3.00), (21.18, 2.56), .65, 1.04, EDGE)
        cut(blade, "cutting_flat", (20.81, 2.56), (26.25, 2.24), .52, .81, EDGE)
        cut(blade, "cutting_point", (25.82, 2.33), (29.46, 1.98), .35, .54, EDGE)
        cut(blade, "inside_facet", (14.61, 1.82), (24.2, 1.77), .42, .68, IRON, -12)
        cut(blade, "inside_point", (24.06, 1.76), (29.24, 1.81), .31, .42, IRON, -12)
        for face in (-1, 1):
            cut(blade, f"ridge_{face}", (14.11, 2.34), (21.36, 2.17), .65, .34, BLUE,
                -face*17, face*.49)
            cut(blade, f"ridge_tip_{face}", (21.08, 2.13), (27.3, 1.96), .39, .32, BLUE,
                -face*17, face*.33)
        # Outer convex scimitar and a concave bite with a second, short return tooth.
        cut(barb, "root", (10.72, 3.72), (14.25, 2.64), 1.97, 1.59, BLUE, -8)
        cut(barb, "swell", (9.34, 5.16), (12.53, 3.75), 1.68, 1.24, BLUE, -9)
        cut(barb, "shoulder", (7.83, 6.02), (10.40, 5.27), 1.19, 1.01, BLUE, -5)
        cut(barb, "sweep", (5.06, 6.84), (8.53, 6.02), .77, .74, BLUE)
        cut(barb, "hook", (3.03, 7.11), (5.66, 6.77), .48, .52, IRON)
        cut(barb, "horn_tip", (2.03, 6.94), (3.79, 7.13), .31, .34, IRON)
        cut(barb, "rim_heel", (10.68, 5.18), (14.98, 3.08), .55, 1.28, EDGE)
        cut(barb, "rim_belly", (7.29, 6.59), (11.02, 5.14), .48, 1.04, EDGE)
        cut(barb, "rim_hook", (4.49, 7.10), (7.59, 6.54), .34, .59, BLUE)
        cut(barb, "concave_bevel", (6.81, 6.15), (9.44, 5.35), .43, .79, IRON, -17)
        cut(barb, "armpit", (9.13, 5.55), (9.85, 4.30), .51, .91, IRON, -12)
        cut(barb, "inner_return", (9.09, 5.41), (10.13, 4.30), .83, 1.08, BLUE)
        cut(barb, "under_claw", (9.40, 3.84), (12.13, 3.26), 1.13, 1.23, IRON)
        cut(barb, "tooth", (7.99, 3.84), (9.80, 3.92), .59, .73, IRON, -13)
        cut(barb, "fang", (6.72, 3.60), (8.28, 3.89), .35, .47, BLUE)
        for face in (-1, 1):
            cut(barb, f"cheek_{face}", (9.89, 4.17), (13.58, 2.55), .94, .52,
                BLUE, face*17, face*.64)
            cut(barb, f"brow_{face}", (12.32, 3.34), (15.78, 2.22), .51, .39,
                IRON, face*21, face*.67)
            cut(barb, f"brow_point_{face}", (11.5, 3.94), (13.04, 3.07), .38, .39,
                IRON, face*12, face*.71)


def nozzle(m, rear):
    tail = m.bone("tail_spiral", (-16.35, 0, 0), rear)
    m.box(tail, "fire_blast_rod", (-21.21, 0, 0), (9.89, .73, .73), FIRE, (15, 0, 0))
    coil(m, tail, [(-16.35, .76, .93, .38), (-18.39, 1.10, 1.16, .43),
                   (-20.6, 1.01, 1.07, .43), (-22.59, .85, .94, .39),
                   (-24.3, .71, .82, .36), (-25.94, .60, .75, .33)], 180, 8, 1.0)
    tip = m.bone("pheromone_mark_nozzle", (-25.92, 0, 0), tail)
    m.box(tip, "socket", (-25.97, 0, 0), (.74, 1.35, 1.35), IRON, (45, 0, 0))
    m.box(tip, "seal", (-26.31, 0, 0), (.31, 1.17, 1.17), GOLD)
    m.box(tip, "injector", (-27.11, 0, 0), (1.83, .83, .83), FIRE)
    m.box(tip, "mark_point", (-29.48, 0, 0), (1.04, .32, .34), FIRE)
    for s in (-1, 1):
        m.bar(tip, f"mark_spike_{s}", (-27.73, .18*s, 0), (-29.38, .03*s, 0), .39, .56, FIRE)
        m.bar(tip, f"jaw_{s}", (-25.74, s*.66, 0), (-27.42, s*.52, 0),
              .38, .91, BLUE, up=EDGE if s == -1 else IRON)
        m.bar(tip, f"cheek_{s}", (-25.85, 0, s*.61), (-26.93, 0, s*.48),
              .76, .35, IRON)
    for s in (-1, 1):
        m.bar(tail, f"spur_{s}", (-16.22, .46*s, 0), (-18.17, 1.03*s, 0),
              .59, .87, BLUE, roll=13*s)
        m.bar(tail, f"talon_{s}", (-17.83, .94*s, 0), (-19.45, 1.28*s, 0),
              .32, .51, IRON)


def cuff(m):
    m.offset = BEETLE
    cuff = m.bone("wrist_cuff", (0, -4.74, 0))
    # Hollow bracer around the X axis. Claws settle on the two sloping shoulders.
    for i in range(8):
        a = math.radians(45*i)
        m.box(cuff, f"lining_{i}", (0, -4.74+2.03*math.cos(a), 2.03*math.sin(a)),
              (3.68, .46, 1.83), HIDE, (45*i, 0, 0))
    saddle = m.bone("perch_anchor", (0, -2.26, 0), cuff)
    m.box(saddle, "bridge", (0, -2.53, 0), (5.06, .54, 2.38), IRON)
    for s in (-1, 1):
        m.box(saddle, f"seat_{s}", (0, -2.72, 1.48*s), (4.84, .57, 1.41),
              BLUE, (32*s, 0, 0), up=IRON)
        m.box(saddle, f"rail_{s}", (0, -2.43, s*1.52), (4.68, .32, .49), GOLD)
        m.box(cuff, f"clasp_{s}", (.09, -4.57, 2.29*s), (1.86, 1.09, .36), GOLD)
        m.box(cuff, f"keeper_{s}", (.09, -4.57, 2.41*s), (1.23, .57, .32), IRON)
        m.box(cuff, f"strap_{s}", (0, -3.28, 1.57*s), (3.95, .59, 1.91), IRON, (45*s, 0, 0))
    m.offset = V(ZERO)


def scarab(m):
    m.offset = BEETLE
    root = m.bone("kinsect_root")
    body = m.bone("thorax", (.78, 0, 0), root)
    gut = m.bone("abdomen", (.37, 0, 0), body)
    skull = m.bone("head", (1.65, .12, 0), body)
    m.box(body, "breast", (1, -.17, 0), (2.26, 2.37, 3.87), IRON)
    m.box(body, "gorget", (1.41, .93, 0), (1.49, 1.03, 3.53), BLUE, (0, 0, -13))
    m.box(body, "scutum", (1.53, 1.43, 0), (1.72, .51, 1.25), IRON, (0, 0, -17))
    m.box(gut, "dorsum", (-1.53, -.28, 0), (4.31, 1.72, 3.94), IRON)
    m.box(gut, "rump", (-3.76, -.24, 0), (1.64, 1.32, 2.84), IRON, (0, 0, -8))
    m.box(gut, "tail_cap", (-4.53, .04, 0), (1.13, 1.01, 1.68), BLUE, (0, 0, -13))
    m.box(gut, "dorsal_keel", (-1.79, .59, 0), (4.57, .64, 1.17), BLUE)
    for i in range(4):
        for s in (-1, 1):
            m.box(gut, f"tergite_{i}_{s}", (-.39-i*1.03, .53-.046*i, .92*s),
                  (.79, .48, 1.56-.092*i), BLUE, (s*11, s*10, 0))
    m.box(skull, "cranium", (2.71, .02, 0), (1.88, 1.92, 3.13), IRON, (0, 0, -7))
    m.box(skull, "clypeus", (3.39, .51, 0), (1.32, 1.09, 1.56), BLUE, (0, 0, -27))
    m.box(skull, "nose", (3.82, -.12, 0), (.75, .72, 1.32), IRON, (0, 0, -16))
    # Paired amber slits recessed between the sloping abdominal plates.
    for i, (x, y, w) in enumerate([(-3.92, -.79, 1.39), (-2.91, -1.14, 1.82),
                                    (-1.83, -1.32, 2.00), (-.68, -1.29, 2.01), (.35, -1.2, 1.86)]):
        m.box(gut, f"ventral_plate_{i}", (x, y, 0), (.74, .55, w*1.67), IRON, (0, 0, -3))
        if i:
            m.box(gut, f"vent_{i}", (x-.53, y+.065, 0), (.43, .50, 1.50*w), FIRE)
        for s in (-1, 1):
            m.box(gut, f"rib_{s}_{i}", (x, y+.35, s*.88*w), (.74, 1.06, .60),
                  BLUE, (s*32, 0, -6))
            if i:
                m.box(gut, f"spiracle_{s}_{i}", (x-.53, y+.36, s*(.88*w-.09)), (.44, .91, .48),
                      FIRE, (s*32, 0, -6))

    for s, side in ((-1, "l"), (1, "r")):
        # The head shield flares to a point behind the eyes. Jaws hook up and in.
        jaw = m.bone("mandible_" + side, (3.29, -.16, s*1.14), skull)
        feeler = m.bone("antenna_" + side, (2.82, .73, s*1.34), skull)

        def segment(bone, name, p, q, w, d, color, **kwargs):
            m.bar(bone, name, V(p)*(1, 1, s), V(q)*(1, 1, s), w, d, color, **kwargs)

        for i, (z, y, r) in enumerate([(.51, 1.41, 14), (1.04, 1.24, 27), (1.51, 1.00, 43)]):
            m.box(body, f"collar_vent_{side}_{i}", (2.03, y, z*s), (.39, .32, .39),
                  FIRE, (s*r, 0, -20))
        segment(skull, "frons_" + side, (2.35, 1.05, .73), (3.78, .64, .18), .50, .54,
                BLUE, roll=12*s, up=EDGE)
        segment(body, "mantle_" + side, (1.91, .46, 1.49), (.90, .83, 2.61), 1.39, 1.08,
                BLUE, roll=s*23, up=EDGE)
        segment(body, "shoulder_" + side, (1.17, .58, 2.28), (.45, .68, 3.17), .79, .77, IRON)
        segment(body, "thorn_" + side, (.73, .62, 2.86), (-.13, .75, 3.72), .38, .46, BLUE)
        m.box(body, "collar_" + side, (1.99, .13, 1.97*s), (.38, 1.09, .48), GOLD, (s*21, 0, 16))
        m.box(skull, "eye_" + side, (3.05, .24, 1.59*s), (.91, .49, .48), FIRE,
              (s*12, s*21, -15))
        segment(skull, "brow_" + side, (2.14, 1.07, 1.11), (3.66, .54, 1.48),
                .52, .75, BLUE, roll=18*s, up=EDGE)
        segment(skull, "cheek_" + side, (2.13, -.33, 1.67), (3.64, -.18, 1.38), .62, .62, IRON)
        segment(jaw, "hinge", (3.31, -.26, 1.16), (4.42, -.13, 1.91), .97, .97, BLUE)
        segment(jaw, "sickle", (4.20, -.16, 1.82), (5.72, .03, 2.19), .78, .86, IRON, up=BLUE)
        segment(jaw, "elbow", (5.46, -.03, 2.19), (6.62, .45, 2.04), .69, .69, BLUE)
        segment(jaw, "hook", (6.37, .37, 2.04), (7.23, 1.00, 1.47), .51, .58, IRON, up=BLUE)
        segment(jaw, "point", (7.10, .90, 1.57), (7.56, 1.37, .93), .32, .37, IRON)
        segment(jaw, "molar", (4.18, -.03, 1.72), (4.83, .16, 1.12), .47, .52, IRON)
        segment(jaw, "inner_tooth", (5.82, .18, 2.02), (6.17, .41, 1.36), .36, .40, BLUE)
        segment(feeler, "scape", (2.72, .69, 1.25), (3.13, 1.51, 2.24), .38, .38, IRON)
        segment(feeler, "flagellum", (3.09, 1.46, 2.18), (4.06, 1.90, 3.18), .30, .32, BLUE)
        segment(feeler, "club", (3.94, 1.85, 3.07), (4.63, 2.05, 3.45), .43, .43, IRON, up=GOLD)

        for label, x, knee, ankle, foot in [
                ("fore", 1.74, (2.83, -.60, 2.25), (2.50, -1.92, 2.13), (2.03, -2.39, 1.56)),
                ("mid", .02, (.34, -.89, 2.92), (.12, -2.13, 2.24), (-.20, -2.44, 1.52)),
                ("hind", -1.60, (-3.12, -.91, 2.72), (-2.65, -2.06, 2.02), (-2.03, -2.40, 1.53))]:
            leg = m.bone(f"{label}_leg_{side}", (x, -.78, 1.64*s), body)
            segment(leg, "femur", (x, -.78, 1.64), knee, .58, .54, BLUE, up=IRON)
            m.box(leg, "knee", V(knee)*(1, 1, s), (.64, .61, .63), IRON, (s*20, 0, -29))
            segment(leg, "tibia", knee, ankle, .43, .43, IRON)
            segment(leg, "tarsus", ankle, foot, .35, .39, BLUE)
            segment(leg, "claw", foot, (foot[0]-.21, -2.66, 1.31), .31, .32, IRON)

        wings(m, body, side, s)
    m.offset = V(ZERO)


def wings(m, body, side, s):
    case = m.bone("elytron_" + side, (.78, 1.11, s*1.19), body)
    # Convex paired shells with a dark median suture and an oblique outer keel.
    def plate(name, xyz, size, color, angles, **facets):
        m.box(case, name, V(xyz)*(1, 1, s), size, color, V(angles)*(s, s, 1), **facets)

    plate("vault", (-1.60, 1.26, 1.08), (4.27, 1.14, 1.99), BLUE, (14, 0, 1))
    plate("outer_wall", (-1.55, .79, 2.08), (4.22, 1.01, 1.22), BLUE, (33, 0, 1))
    plate("outer_lip", (-1.55, .18, 2.44), (4.16, .67, .65), IRON, (11, 0, 1))
    plate("end_lobe", (-3.91, .86, .93), (1.97, 1.11, 1.58), BLUE, (16, -13, 20))
    plate("tapered_side", (-3.99, .53, 1.71), (1.90, .98, 1.01), BLUE, (28, -28, 16))
    plate("tail_lip", (-4.01, .12, 1.93), (2.01, .61, .61), IRON, (13, -34, 4))
    plate("tip", (-4.94, .47, .59), (1.06, .81, .93), IRON, (8, -28, 23))
    plate("scapula", (.30, 1.23, 1.25), (1.39, 1.15, 1.73), BLUE, (20, 9, -18))
    plate("suture", (-1.56, 1.85, .21), (4.49, .40, .33), IRON, (9, 0, 1))
    plate("suture_end", (-4.17, 1.42, .25), (1.95, .43, .34), IRON, (8, -2, 29))
    plate("crest", (-1.73, 1.76, 1.16), (3.64, .38, .64), EDGE, (18, 5, 1))
    plate("crest_tip", (-3.92, 1.45, .89), (1.72, .34, .39), EDGE, (14, -14, 25))
    plate("haunch", (-.98, 1.05, 2.35), (2.91, .39, .59), EDGE, (34, 2, 5))
    plate("haunch_tip", (-3.13, 1.03, 2.25), (1.59, .35, .45), EDGE, (31, -19, 7))
    plate("border", (-1.25, .59, 2.62), (3.69, .36, .32), BLUE, (18, 0, 2))
    plate("temple", (.60, 1.11, 2.06), (.46, .74, .53), GOLD, (21, 11, -28))

    # The membranous hindwing folds back on itself beneath the elytron at rest.
    pivot = (.54, .43, s*1.74)
    flap = m.bone("wing_" + side, pivot, body)
    arm = m.bone("sweep_" + side, pivot, flap)
    fan = m.bone("fan_" + side, (-3.38, .45, s*1.65), arm)
    m.box(arm, "remigium", (-1.36, .36, s*1.59), (4.18, .37, 1.42), BLUE)
    m.box(arm, "costa", (-1.36, .43, s*2.27), (4.28, .42, .39), IRON)
    m.box(arm, "radius", (-1.33, .43, s*1.48), (4.24, .32, .33), EDGE, (0, 8*s, 0))
    m.box(arm, "trailing_lobe", (-2.28, .34, s*.80), (2.39, .32, .85), BLUE, (0, -8*s, 0))
    m.box(arm, "humeral_plate", (-.38, .48, s*1.57), (1.93, .38, .75), IRON, (0, -13*s, 0))
    m.box(fan, "fan_plane", (-1.97, .66, s*1.63), (2.99, .34, 1.58), EDGE)
    m.box(fan, "outer_margin", (-1.85, .72, s*.85), (3.22, .39, .39), IRON, (0, -5*s, 0))
    m.box(fan, "apex", (-.26, .67, s*1.43), (1.25, .33, 1.04), EDGE, (0, 14*s, 0))
    m.box(fan, "radial_fold", (-1.91, .74, s*1.69), (3.22, .31, .31), BLUE, (0, 14*s, 0))
    m.box(fan, "scallop", (-.94, .68, s*2.02), (1.43, .34, .47), EDGE, (0, 22*s, 0))
    m.box(fan, "trailing_edge", (-2.29, .65, s*2.40), (2.24, .33, .74), BLUE, (0, 15*s, 0))


def poses(m):
    m.clip("drawn_perched", 1, {"glaive_root": {"rotation": [(0, ZERO)]},
                               "kinsect_root": {"position": [(0, ZERO)]}})
    m.clip("sheathed_folded", 1, {"fold_joint": {"rotation": [(0, (0, 180, 0))]}})
    flight = {"kinsect_root": {"position": [(0, (3, 11, 3)), (.25, (3, 11.35, 3)), (.5, (3, 11, 3))]}}
    for s, side in ((-1, "l"), (1, "r")):
        flight["elytron_" + side] = {"rotation": [(0, (0, s*29, -37))]}
        flight["wing_" + side] = {"rotation": [(0, (-s*21, 0, 0)), (.25, (s*24, 0, 0)),
                                                (.5, (-s*21, 0, 0))]}
        flight["sweep_" + side] = {"rotation": [(0, (0, 90*s, 0))]}
        flight["fan_" + side] = {"rotation": [(0, (0, 172*s, 0))]}
        flight["mandible_" + side] = {"rotation": [(0, (0, -s*5, 0))]}
        for label, angle in (("fore", -18), ("mid", -32), ("hind", -34)):
            flight[f"{label}_leg_{side}"] = {"rotation": [(0, (s*13, 0, angle))]}
    m.clip("kinsect_flight", .5, flight, "loop")


def write_model():
    m = Model()
    root, rear = haft(m)
    head(m, root)
    nozzle(m, rear)
    cuff(m)
    scarab(m)
    poses(m)
    MODEL.parent.mkdir(exist_ok=True)
    MODEL.write_text(json.dumps(m.bb, indent=2) + "\n", encoding="utf-8")


def select(scene, *names):
    """Isolate outliner branches while keeping the ancestor transforms."""
    def branches(items):
        for node in items:
            if isinstance(node, dict):
                if scene.groups[node["uuid"]]["name"] in names:
                    yield node
                else:
                    children = list(branches(node["children"]))
                    if children:
                        yield dict(node, children=children)

    part = copy(scene)
    part.bb = dict(scene.bb, outliner=list(branches(scene.bb["outliner"])))
    return part


def measurements(scene):
    sizes = [V(e["to"]) - e["from"] for e in scene.elements.values()]
    print(f"{len(sizes)} cubes, {len(scene.groups)} bones, minimum {np.min(sizes):.4f} BB")
    dimensions = {}
    for title, roots, clip in [
            ("Glaive", ["glaive_root"], None), ("Folded", ["glaive_root"], "sheathed_folded"),
            ("Perched beetle", ["kinsect_root"], None),
            ("Wrist cuff", ["wrist_cuff"], None),
            ("Flight (top panel)", ["kinsect_root"], "kinsect_flight"),
            ("Complete drawn assembly", ["glaive_root", "wrist_cuff", "kinsect_root"], None)]:
        part = select(scene, *roots)
        _, pts = part.collect_quads(clip, 1/12)
        dimensions[title] = np.ptp(pts, axis=0)
        print(title, len(pts)//8, "cubes | XYZ", " x ".join(f"{v:.4f}" for v in dimensions[title]), "BB")
    return dimensions


def font(size, style="bold"):
    family, index = {"bold": ("Avenir Next.ttc", 0), "cond": ("Avenir Next Condensed.ttc", 8),
                     "mono": ("Menlo.ttc", 0)}[style]
    try:
        return ImageFont.truetype("/System/Library/Fonts/" + family, size, index=index)
    except OSError:
        try:
            return ImageFont.truetype("DejaVuSansMono.ttf" if style == "mono" else "DejaVuSans-Bold.ttf", size)
        except OSError:
            return ImageFont.load_default(size=size)


def sheet(scene, dimensions):
    # Orthographic audit views plus a perspective view of the full drawn weapon.
    bg = (221, 226, 228)
    ink, subtle, accent = "#192739", "#445469", "#B44A1D"
    page = Image.new("RGB", (3840, 4500), "#F7F6F2")
    d = ImageDraw.Draw(page)
    d.rectangle((0, 0, 3839, 177), fill=ink)
    d.rectangle((0, 0, 21, 177), fill=PALETTE[FIRE])
    d.text((61, 90), "LIMBO LLOR", font=font(99, "cond"), fill="#FFFFFF", anchor="lm")
    d.text((722, 92), "GOGMA ARTIAN    /    INSECT GLAIVE + KINSECT", font=font(43), fill="#E0E6EE", anchor="lm")
    d.text((2870, 91), "25    /    W1   SILHOUETTE", font=font(35, "mono"), fill="white", anchor="rm")
    for i, col in enumerate(PALETTE):
        x = 3010 + i*130
        d.rectangle((x, 57, x+114, 121), fill=col, outline="#8591A0", width=2)

    def panel(rect, number, label, caption, subject, view, clip=None, time=0, turn=0, focus=None):
        x, y, w, h = rect
        d.rectangle((x, y, x+w-1, y+h-1), fill=bg)
        d.text((x+35, y+47), number, font=font(32, "mono"), fill=accent, anchor="lm")
        d.text((x+104, y+46), label, font=font(36), fill=ink, anchor="lm")
        d.text((x+w-34, y+47), caption, font=font(28, "mono"), fill=subtle, anchor="rm")
        d.line((x+34, y+86, x+w-34, y+86), fill="#B1BEC5", width=2)
        q, pts = subject.collect_quads(clip, time)
        if turn:
            # Roll the dorsal / ventral views so the mandibles face up the page.
            r = rot(0, turn, 0)
            q = [(v @ r.T, uv, tex) for v, uv, tex in q]
            pts = pts @ r.T
        width, height = w-68, h-134
        camera = view if isinstance(view, dict) else dict(view=view, ortho=True)
        spec = dict(camera, margin=1.022, res=(2*width, 2*height), t=time)
        frame = select(subject, focus).collect_quads(clip, time)[1] if focus else None
        image = preview.rasterize_scene(subject, q, pts, spec, bg_rgb=bg, fixed_pts=frame)
        page.paste(image.resize((width, height), Image.Resampling.LANCZOS), (x+34, y+109))

    glaive = select(scene, "glaive_root")
    beetle = select(scene, "kinsect_root")
    flight = "kinsect_flight"
    panel((42, 212, 2590, 978), "01", "DRAWN  /  PERCHED", f"FRONT  +Z     {dimensions['Glaive'][0]:.2f} BB",
          scene, "south", "drawn_perched")
    panel((2656, 212, 1142, 978), "02", "WRIST CUFF", "CLOSED CASES",
          select(scene, "wrist_cuff", "kinsect_root"), (.79, .64, 1))
    panel((42, 1214, 1866, 1084), "03", "TWIN BLADES", "HEAD SPIRAL",
          select(scene, "head_spiral"), (.49, .39, 1))
    panel((1932, 1214, 1866, 453), "04", "MARK NOZZLE", "TAIL SPIRAL",
          select(scene, "tail_spiral"), (-.27, .29, 1))
    panel((1932, 1691, 1866, 607), "05", "DRAWN", "REAR  -Z", glaive, "north")
    panel((42, 2322, 2080, 739), "06", "DRAWN", "THREE-QUARTER",
          glaive, dict(eye=(52, 28, 65), target=(5.5, -.33, 0), fov=11.1))
    panel((42, 3085, 2080, 303), "07", "EDGE", "TOP  +Y", glaive, (0, 1, 0))
    panel((2146, 2322, 1652, 1066), "08", "SHEATHED", f"180° FOLD     {dimensions['Folded'][0]:.2f} BB",
          glaive, (.23, 1.0, .32), "sheathed_folded")
    panel((42, 3412, 1110, 1046), "09", "KINSECT FLIGHT", "TOP",
          beetle, (0, 1, 0), flight, 1/12, 90)
    panel((1176, 3412, 1530, 1046), "10", "KINSECT FLIGHT", "THREE-QUARTER",
          beetle, (.95, .85, 1), flight, .25)
    panel((2730, 3412, 1068, 511), "11", "FLIGHT", "SIDE",
          beetle, "south", flight, 0)
    panel((2730, 3947, 1068, 511), "12", "VENT DETAIL", "UNDERSIDE",
          beetle, (0, -1, .28), flight, 1/12, focus="abdomen")
    SHEET.parent.mkdir(exist_ok=True)
    page.save(SHEET)


if __name__ == "__main__":
    write_model()
    scene = preview.BBScene(MODEL)
    dimensions = measurements(scene)
    sheet(scene, dimensions)
    print(MODEL, SHEET, sep="\n")
