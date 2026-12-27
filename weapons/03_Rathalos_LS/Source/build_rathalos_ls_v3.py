#!/usr/bin/env python3
"""Wyvern Blade "Fall" • W1 clay and W2 animated PBR build.

    /usr/bin/python3 Source/build_rathalos_ls_v3.py --stage w1
    /usr/bin/python3 Source/build_rathalos_ls_v3.py --stage w2

Requires Pillow, NumPy and the project's _inputs/preview_bbmodel_fast.py.
The editable pose separates the saya vertically. To seat it, move saya_root
up by DISPLAY_GAP. The sword draws clockwise about draw_arc_pivot (Z axis).
"""
import argparse
import base64
import io
import json
import os
import sys
import uuid
from math import atan2, cos, degrees, hypot, radians, sin
from pathlib import Path

try:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
except ModuleNotFoundError:
    # The art workstation's Homebrew Python lacks the system Python packages.
    if sys.platform == "darwin" and sys.executable != "/usr/bin/python3":
        os.execv("/usr/bin/python3", ["/usr/bin/python3", *sys.argv])
    raise

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "_inputs"))
import preview_bbmodel_fast as fast

MODEL = ROOT / "Model/Rathalos_LS_W1.bbmodel"
SHEET = ROOT / "Preview/w1_clay_sheet.png"
CLAYS = ("#9da4ad", "#7c1a1c", "#1b1b21", "#9e2a25", "#1d2d4e", "#ded6c3")
STEEL, SHELL, HORN, WEB, NAVY, IVORY = range(6)
SIDES = (-1, 1)
R = 116.0
LOW = 14.616
CENTER = np.array([R*sin(LOW/R), R-.405])
DISPLAY_GAP = 11.8
ORIGIN = np.array([-14., 15., 0.])
MOUTH = 9.60
STATIONS = (8.4, 11.8, 15., 18.3, 21.5, 24.8, 28.1, 31.3,
            34.5, 37.65, 40.2, 42.7, 44.65, 46., 47.15)


def tangent(s):
    return (s-LOW)/R


def arc(s, h=0):
    """Station measured along the shared circle. h is positive toward the spine."""
    a = tangent(s)
    return CENTER + (R-h)*np.array([sin(a), -cos(a)])


def uid(name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "Tass/Rathalos/Fall/" + name))


def coords(v):
    return np.round(v, 6).tolist()


def atlas():
    image = Image.new("RGB", (48, 32))
    for i, color in enumerate(CLAYS):
        x, y = 16*(i % 3), 16*(i//3)
        image.paste(color, (x, y, x+16, y+16))
    buf = io.BytesIO()
    image.save(buf, "PNG")
    return dict(name="Fall_clay.png", id="0", uuid=uid("clay"), path="",
                internal=True, visible=True, render_mode="default", file_format="png",
                width=48, height=32, uv_width=48, uv_height=32,
                source="data:image/png;base64," + base64.b64encode(buf.getvalue()).decode())


class Sculpt:
    """Build the two assemblies in seated coordinates. Offset only for display."""

    def __init__(self):
        self.elements = []
        self.groups = []
        self.nodes = {None: []}
        self.offset = ORIGIN

    def group(self, name, parent, pivot):
        self.current = name
        self.groups.append(dict(name=name, uuid=uid(name), rotation=[0, 0, 0],
                                origin=coords(self.offset + [*pivot, 0]),
                                visibility=True, export=True, isOpen=False))
        self.nodes[name] = []
        self.nodes[parent].append(dict(uuid=uid(name), children=self.nodes[name], isOpen=False))

    def box(self, name, xy, length, height, depth, clay, angle=0., z=0., roll=0., yaw=0.):
        children = self.nodes[self.current]
        label = f"{self.current}_{len(children)+1:02}_{name}"
        c = self.offset + [*xy, z]
        half = np.array([length, height, depth])/2
        u, v = 16*(clay % 3), 16*(clay//3)
        faces = {f: dict(texture=0, uv=[u+1, v+1, u+15, v+15]) for f in fast.FACES}
        self.elements.append(dict(type="cube", name=label, uuid=uid(label), color=clay,
                                  origin=coords(c), rotation=coords([roll, yaw, angle]),
                                  box_uv=False, autouv=0, faces=faces, visibility=True,
                                  export=True, to=coords(c+half), **{"from": coords(c-half)}))
        children.append(uid(label))

    def facing(self, face, clay):
        """A different clay on the exposed cut face of the last piece."""
        u, v = 16*(clay % 3), 16*(clay//3)
        self.elements[-1]["faces"][face]["uv"] = [u+1, v+1, u+15, v+15]

    def beam(self, name, p, q, width, depth, clay, z=0., roll=0., lap=0., yaw=0.):
        x, y = np.subtract(q, p)
        self.box(name, np.add(p, q)/2, hypot(x, y)+lap, width, depth, clay,
                 degrees(atan2(y, x)), z, roll, yaw)

    def strake(self, name, a, b, lo, hi, depth, clay, z=0., roll=0., lap=.60):
        h = (lo+hi)/2
        self.beam(name, arc(a, h), arc(b, h), hi-lo, depth, clay, z, roll, lap)

    def horn(self, name, path, sizes, clay=HORN, z=0., lap=.60):
        """Extend the stock into each bend, leaving the terminal cut sharp."""
        for i, (p, q, (w, d)) in enumerate(zip(path, path[1:], sizes)):
            delta = np.subtract(q, p)
            extra = delta * (.5*lap / np.linalg.norm(delta))
            end = q if i == len(sizes)-1 else q+extra
            self.beam(name, p-extra, end, w, d, clay, z)

    def export(self):
        data = dict(meta=dict(format_version="5.0", model_format="free", box_uv=False),
                    name='Wyvern Blade "Fall" - Rathalos LS W1', model_identifier="rathalos_ls_w1",
                    resolution=dict(width=48, height=32), elements=self.elements,
                    groups=self.groups, outliner=self.nodes[None], textures=[atlas()], animations=[])
        MODEL.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")


def forge_blade(m):
    m.group("draw_arc_pivot", None, CENTER)
    m.group("katana", "draw_arc_pivot", (-3.7, -.78))
    m.group("shinogi", "katana", arc(STATIONS[0]))
    # The pitched cheeks meet above a thinner edge. Their opposing face normals
    # keep the ridge visible even with one steel swatch and no painted line.
    for i, (a, b) in enumerate(zip(STATIONS[:-3], STATIONS[1:-2])):
        if i == 10:
            m.group("kissaki", "katana", arc(a))
        f = i/11
        edge = -1.035 + .19*f + (.035 if i == 11 else 0)
        width = 1.06 - .31*f
        ridge = -.02 + .105*f
        top = .33 if i < 10 else .615
        end = b-.275 if i == 11 else b
        m.strake("ha", a, end, edge, ridge+.15, .39-.065*f, STEEL)
        m.strake("ji", a, end, edge+.26, top, width*.677, STEEL)
        for side in SIDES:
            m.strake("grind", a, end, edge+.091, ridge+.04, .302, STEEL,
                     side*(width*.345-.091), -side*16)
        if i < 10:
            m.strake("mune", a, b, ridge+.005, 1.09-.22*f, width, SHELL)
        else:
            m.strake("back", a, b, ridge, top+.05, width, STEEL)

    m.beam("mantle_cut", arc(39.26, .535), arc(40.85, .437), .576, .798, SHELL)
    for side in SIDES:
        m.beam("mantle_lip", arc(38.903, .489), arc(40.446, .385), .597, .304,
               SHELL, side*.271, -side*9)
    # Final two stations turn the cutting line up into the back of the point.
    a, b, c = STATIONS[-3:]
    m.beam("boshi", arc(a-.48, .221), arc(b+.31, .272), .79, .527, STEEL)
    m.beam("yokote", arc(a-.32, -.287), arc(b+.182, .052), .584, .413, STEEL)
    m.beam("return", arc(a-.452, -.599), arc(b+.277, -.113), .332, .321, STEEL)
    m.beam("point", arc(b-.542, .324), arc(c-.086, .506), .315, .365, STEEL)
    m.beam("back_cut", arc(a-.46, .47), arc(c-.419, .484), .368, .399, STEEL)
    m.beam("cutting_point", arc(b-.31, -.275), arc(c+.016, .503), .306, .306, STEEL)
    for side in SIDES:
        m.beam("tip_grind", arc(a-.426, -.317), arc(b+.276, .073), .59, .303, STEEL,
               side*.155, -side*16)
        m.beam("point_grind", arc(b-.342, -.064), arc(c-.326, .348), .358, .307,
               STEEL, side*.094, -side*15)
    m.group("dorsal_barb", "katana", arc(22.4, .8))
    m.beam("heel", arc(21.67, .834), arc(23.84, 1.198), .742, .87, SHELL)
    m.horn("barb", [arc(22.27, .866), arc(23.32, 1.565), arc(24.42, 1.926)],
           [(.79, .78), (.445, .486)], WEB)
    m.beam("nail", arc(23.59, 1.731), arc(25.20, 2.047), .305, .334, HORN)
    for side in SIDES:
        m.beam("lappet", arc(21.76, .39), arc(23.32, 1.059), .501, .32, WEB,
               z=.361*side, roll=-side*9)


def wrap_grip(m):
    y = -.77
    m.group("tsuka", "katana", (-8.7, y))
    m.box("tang", (-8.9, y), 16.45, .94, .91, HORN)
    for name, left, right in (("left_hand", -16.46, -11.18), ("right_hand", -6.30, -1.44)):
        m.group(name, "tsuka", ((left+right)/2, y))
        mid, span = (left+right)/2, right-left
        m.box("samegawa", (mid, y), span+.19, 1.14, 1.04, IVORY)
        for side in SIDES:
            m.box("fold", (mid, y+side*.486), span+.21, .414, 1.284, NAVY)
            # Crossovers leave true lozenge windows down to the ivory core.
            for j in range(6):
                x = left+span*j/5
                for slope in SIDES:
                    over = slope*(-1 if j % 2 else 1)
                    m.box("ito", (x, y), 1.335, .319, .306, NAVY,
                          slope*45, side*(.536+over*.031), side*slope*(18 if 0 < j < 5 else 6))

    m.group("nakago_fittings", "tsuka", (-8.7, y))
    m.box("waist", (-8.75, y), 3.77, 1.24, 1.17, HORN)
    for x, sign in [(-10.89, -1), (-6.63, 1)]:
        m.box("fuchi", (x, y), .99, 1.67, 1.523, SHELL)
        m.box("lip", (x-sign*.375, y), .32, 1.81, 1.52, HORN)
        for side in SIDES:
            m.box("lozenge", (x, y), .72, .72, .33, WEB, 45, side*.644)
            m.horn("quillon", [(x, y+side*.56), (x+sign*.15, y+side*1.04),
                               (x+sign*.56, y+side*1.54)], [(.644, 1.08), (.35, .63)])
    m.group("kashira", "tsuka", (-16.6, y))
    m.box("cap", (-16.78, y), .91, 1.59, 1.451, SHELL)
    m.box("band", (-16.38, y), .317, 1.615, 1.49, HORN)
    m.box("heart", (-17.16, y), .865, 1.15, 1.485, WEB, 45)
    for side in SIDES:
        m.horn("ear", [(-16.98, y+side*.48), (-17.76, y+side*1.01),
                       (-18.66, y+side*1.52)], [(.672, 1.1), (.345, .61)])
    m.horn("fang", [(-17.17, y), (-18.11, y), (-19.09, y+.04)],
           [(.706, .988), (.32, .59)])


def sculpt_guard(m):
    m.group("tsuba", "katana", (0, -.5))
    m.box("fuchi", (-1.16, -.74), .805, 1.79, 1.72, HORN)
    m.box("seppa", (-.91, -.55), .404, 2.18, 1.91, STEEL, -5)
    m.box("mantle", (-.46, -.354), .689, 3.94, 2.12, HORN, -7)
    m.box("rim", (-.08, -.145), .415, 4.06, 2.37, STEEL, -7)
    m.horn("thumb", [(.73, .65), (.19, 1.94), (-.26, 2.65), (-1.13, 3.39)],
           [(1.35, 1.86), (.806, 1.34), (.365, .71)], SHELL)
    m.beam("thumb_edge", (-.48, 2.89), (-1.26, 3.457), .308, .49, HORN)
    m.group("wing_mantle", "tsuba", (.3, .3))
    m.beam("humerus", (.18, -.33), (4.9, -.41), 3.12, 2.25, SHELL, lap=.59)
    m.beam("radius", (3.98, -.37), (8.92, -.35), 2.59, 1.94, SHELL, lap=.64)
    m.strake("habaki", 8.43, 11.925, -1.06, 1.181, 1.224, SHELL)
    m.beam("scarf", arc(11.13, -.49), arc(13.61, -.08), .815, 1.147, SHELL)
    m.beam("web", (.33, -1.95), (3.52, -2.51), 1.76, 1.69, WEB)
    m.beam("sail", (2.39, -1.62), (5.84, -1.95), 1.74, 1.58, WEB)
    m.beam("outer_sail", (4.68, -1.01), (7.87, -1.66), 1.29, 1.48, WEB)
    m.beam("leading_edge", (-.06, 1.36), (6.52, .81), .783, 1.78, WEB)
    m.beam("cuff", (5.5, .95), (9.06, .61), .68, 1.81, SHELL)
    for side in SIDES:
        # Wide shingled red vanes above the fan, with the folds running
        # diagonally back from the hard leading edge on both faces.
        for p, q, w, z, clay in [
            ((.37, 1.14), (2.63, .45), .84, 1.02, SHELL),
            ((1.01, .37), (4.8, -.72), .79, 1.14, WEB),
            ((2.53, 1.13), (5.88, .49), .83, 1.00, SHELL),
            ((4.72, .47), (7.56, -.16), .84, 1.00, WEB),
            ((6.35, .79), (8.94, .281), .714, .89, SHELL),
            ((6.24, -.37), (9.08, -.975), .75, .94, SHELL),
        ]:
            m.beam("covert", p, q, w, .436, clay, side*z, -side*15)
        m.box("pin", (.48, -.04), 1.01, 1.01, .58, HORN, 45, side*1.07)
        m.box("stud", (.48, -.04), .532, .532, .334, WEB, 45, side*1.323)

    fingers = [
        ([(.41, -2.04), (.04, -3.44), (-.146, -4.65), (-.105, -5.98), (.276, -7.18)],
         [(1.21, 1.40), (.94, 1.13), (.61, .83), (.315, .45)]),
        ([(2.52, -1.87), (3.37, -3.46), (4.57, -4.85), (5.87, -5.92),
          (6.95, -6.61), (7.95, -7.02)],
         [(1.49, 1.57), (1.27, 1.28), (.94, 1.03), (.62, .72), (.312, .42)]),
        ([(4.47, -1.36), (5.81, -2.83), (7.27, -3.87), (8.58, -4.53), (10.13, -5.06)],
         [(1.31, 1.47), (1.06, 1.19), (.699, .84), (.311, .49)]),
        ([(6.31, -1.03), (7.65, -2.23), (9.14, -3.064), (10.75, -3.52), (12.33, -3.81)],
         [(1.13, 1.29), (.94, 1.02), (.61, .72), (.307, .44)]),
    ]
    for i, (path, sizes) in enumerate(fingers):
        m.group(f"wing_finger_{i+1}", "tsuba", path[0])
        m.horn("talon", path, sizes, lap=.62)
        width, depth = sizes[0]
        a = np.array(path[0])
        b = a + (.74 if i else 1.08)*(np.array(path[1])-a)
        root = a + [(-.04, -.84, -1.31, -1.72)[i], (1.65, 1.68, 1.48, 1.12)[i]]
        m.beam("socket", a, b, width+.27, depth+.285, SHELL, lap=.32)
        for side in SIDES:
            m.beam("fold", root, b, width*.787, .62, WEB, side*(depth*.5+.168),
                   -18*side, lap=.31)
            m.beam("spar", root+[.08, -.08], b*.78+a*.22, width*.39, .48,
                   SHELL, side*(depth*.5+.416), -side*23, lap=.205)
            m.beam("knuckle", b*.51+a*.49, b+(.375 if i else .45)*(np.array(path[1])-a),
                   width*.6, .462, SHELL, side*(depth*.5-.076), -side*28)
        # A single bevel gives each talon a changing section at the root.
        p = np.array(path[1])
        q = np.array(path[2])
        for side in SIDES:
            m.beam("flute", p*.86+a*.14, .83*q+.17*p, sizes[1][0]*.68, .335, HORN,
                   side*(sizes[1][1]*.49), -side*31, lap=.36)


# Each row specifies the end station and three internal faces of the channel.
# There is extra room above the mune up to the last station reached by the barb.
# The bottom, top and both cheeks are separate solids, including at the mouth.
BORE = (
    (12.95, -1.32, 2.46, .842), (16.15, -1.32, 2.46, .84),
    (19.45, -1.27, 2.46, .795), (22.74, -1.26, 2.46, .785),
    (25.92, -1.245, 2.46, .78), (28.05, -1.235, 1.79, .755),
    (31.23, -1.226, 1.32, .74), (34.52, -1.21, 1.28, .729),
    (37.85, -1.195, 1.26, .71), (41.12, -1.18, 1.234, .694),
    (44.52, -1.16, 1.113, .676), (47.78, -1.14, 1.06, .663),
)


def hollow_saya(m):
    m.offset = ORIGIN - [0, DISPLAY_GAP, 0]
    m.group("saya_root", None, arc(MOUTH))
    m.group("hollow_liner", "saya_root", arc(MOUTH))
    a = MOUTH
    for i, (b, floor, roof, side_z) in enumerate(BORE):
        # Start each wall under its part of the raked collar. The two side
        # returns bridge the triangular spaces behind the mouth.
        wall = (.36 if i < 6 else .32) + .002*i
        for side in SIDES:
            m.strake("cheek", a if i else 12.25, b, floor-.18, roof+.184, wall, HORN,
                     side*(side_z+wall/2))
            if i == 0:
                m.facing("north" if side > 0 else "south", SHELL)
        m.strake("keel", a if i else 12.08, b, floor-wall, floor, 2*(side_z+.235), SHELL)
        m.strake("ridge", a if i else 10.33, b, roof, roof+wall, 2*(side_z+.245), SHELL)
        a = b

    m.group("koiguchi", "saya_root", arc(MOUTH))
    angle = tangent(10.74)+radians(23)
    axis = np.array([cos(angle), sin(angle)])
    across = np.array([-axis[1], axis[0]])

    def rim(name, u, v, w, d, z=0):
        xy = arc(10.74, .525)+u*axis+v*across
        m.box(name, xy, .74, w, d, HORN, degrees(angle), z)
        m.facing("west", STEEL)

    for side in SIDES:
        rim("jamb", .297, -.065, 5.056, .641, side*1.174)
        m.box("return", arc(10.74, .525)+1.147*axis-.216*across,
              1.478, 4.104, .566, SHELL, degrees(angle), side*1.146)
        m.beam("flange", arc(10.425, 2.68), arc(13.52, 1.825), .802, .531,
               WEB, side*1.302, -side*16)
        m.beam("jaw", arc(12.211, -1.31), arc(14.74, -.57), .657, .503,
               SHELL, side*1.277, side*18)
        m.beam("lip_sweep", arc(10.318, 2.335), arc(11.581, -.393), .469, .476,
               HORN, side*1.34, -side*18)
        m.beam("rake", arc(11.48, .834), arc(13.948, -.043), .694, .46,
               SHELL, side*1.376, side*25)
    rim("edge_lip", .277, -2.54, .432, 2.947)
    rim("spine_lip", .277, 2.398, .46, 2.966)
    m.strake("crown", 10.18, 12.46, 2.537, 2.967, 2.50, SHELL, lap=.14)


def carapace(m):
    # The faults fork between two courses instead of repeating a transverse
    # hoop around the sheath. Stations are laid out in the curved local frame.
    m.group("carapace", "saya_root", arc(11))
    # start, end, low and high corners in section, rake, cheek depth
    uppers = [
        (11.09, 14.61, .392, 2.73, -9, 1.238),
        (14.32, 17.38, .42, 2.624, -13, 1.265),
        (17.47, 21.93, .23, 2.62, -6, 1.214),
        (21.81, 24.68, .51, 2.57, -15, 1.178),
        (24.87, 26.69, .37, 2.24, -10, 1.154),
        (26.57, 30.29, .09, 1.745, -10, 1.129),
        (30.05, 33.81, -.28, 1.385, -16, 1.101),
        (34.03, 38.39, -.05, 1.41, -5, 1.074),
        (38.21, 41.35, -.26, 1.292, -12, 1.052),
        (41.57, 45.57, -.19, 1.28, -7, 1.006),
        (45.34, 47.77, -.23, 1.14, -11, .998),
    ]
    lowers = [
        (11.928, 13.21, -1.46, .37, 18, 1.21),
        (13.22, 16.92, -1.605, .40, 8, 1.273),
        (16.71, 19.33, -1.54, .27, 12, 1.257),
        (19.47, 23.45, -1.47, .32, 9, 1.182),
        (23.21, 26.98, -1.441, .51, 8, 1.153),
        (27.06, 29.75, -1.432, .13, 7, 1.125),
        (29.57, 32.46, -1.398, -.043, 11, 1.098),
        (32.68, 37.21, -1.38, -.083, 6, 1.08),
        (36.95, 39.74, -1.31, -.18, 9, 1.057),
        (39.87, 43.83, -1.32, -.118, 8, 1.021),
        (43.57, 47.08, -1.27, -.08, 7, .988),
    ]
    for side in SIDES:
        for row, bank in ((uppers, -1), (lowers, 1)):
            for j, (a, b, low, high, rake, z) in enumerate(row):
                s = (a+b)/2
                m.box("scute", arc(s, (low+high)/2), b-a, high-low, .404,
                      SHELL, degrees(tangent(s))+rake, side*(z+.025*(j%2)+.020),
                      side*bank*(6+2*(j % 3)))
        # Large interlocked shoulder plates and smaller trailing red scales.
        for a, ha, b, hb, height, z, pitch in (
            (11.12, 1.68, 14.10, .58, .77, 1.427, -19),
            (13.48, -.89, 16.31, .44, .86, 1.394, 19),
            (14.88, 2.31, 18.68, 1.47, .86, 1.392, -23),
            (17.06, 1.51, 19.72, .37, .742, 1.361, -20),
            (17.95, -1.02, 21.56, -.22, .717, 1.343, 22),
            (21.38, 2.08, 24.73, 1.05, .66, 1.298, -18),
            (23.19, .08, 25.36, .95, .57, 1.298, 17),
            (24.05, -1.21, 28.01, -.77, .65, 1.25, 22),
            (27.32, 1.59, 31.35, .67, .72, 1.241, -18),
            (31.08, -.89, 34.14, .10, .581, 1.223, 18),
            (32.77, 1.31, 35.78, .53, .533, 1.192, -19),
            (36.14, -.94, 39.53, -.24, .693, 1.171, 21),
            (38.52, 1.04, 42.25, .40, .61, 1.142, -18),
            (41.25, -1.08, 45.52, -.60, .538, 1.111, 24),
        ):
            m.beam("imbrication", arc(a, ha), arc(b, hb), height, .376,
                   WEB if a in (14.88, 21.38, 32.77, 38.52) else SHELL,
                   side*(z+.045), side*pitch*1.275)

    m.group("saya_crest", "saya_root", arc(13, 2.65))
    for s, h, length, rise, rake in (
        (12.11, 2.975, 3.25, 1.08, -.09), (16.08, 2.937, 2.31, .685, .108),
        (22.66, 2.924, 1.95, .561, .019), (29.73, 1.827, 2.83, .841, -.06),
        (33.32, 1.771, 1.86, .513, .066),
    ):
        m.horn("spine", [arc(s, h), arc(s+length*.36, h+rise*.633),
                         arc(s+length*.688, h+rise*.889), arc(s+length, h+rise+rake)],
               [(.677, 1.143), (.47, .799), (.301, .439)], lap=.491)
        m.beam("root", arc(s-.97, h-.094), arc(s+.678, h+.227), .624, 1.613, SHELL)
    m.beam("saddle", arc(25.77, 2.626), arc(27.96, 1.817), .658, 2.16, SHELL)
    m.beam("step", arc(27.48, 1.884), arc(29.84, 1.52), .555, 2.04, SHELL)


def chape(m):
    m.group("kojiri", "saya_root", arc(47.9))
    m.strake("stop", 47.92, 49.01, -1.08, 1.22, 1.91, HORN, lap=.238)
    m.horn("prow", [arc(48.38, -.39), arc(49.63, .44), arc(50.38, 1.32)],
           [(1.39, 1.595), (.726, 1.09)])
    m.horn("hook", [arc(48.42, .87), arc(49.91, 1.39), arc(50.71, 2.04)],
           [(.783, 1.486), (.341, .824)])
    m.beam("heel", arc(46.23, -1.415), arc(48.44, -1.361), .46, 1.927, HORN)
    m.beam("sole", arc(48.15, -1.31), arc(49.69, -.065), .56, 1.69, HORN)
    for side in SIDES:
        m.beam("counter", arc(45.97, -.78), arc(48.71, .51), 1.275, .502,
               HORN, side*1.021, side*7)
        m.beam("chevron", arc(44.32, -.96), arc(47.12, -.68), .548, .488,
               HORN, side*1.013, side*17)
        m.beam("inlay", arc(45.51, 1.08), arc(48.53, .68), .727, .394,
               SHELL, side*1.135, -side*19)
        m.horn("claw", [arc(45.38, 1.185), arc(47.56, 1.319), arc(49.61, 1.823)],
               [(.65, .61), (.316, .47)], HORN, side*.939)


def model():
    m = Sculpt()
    forge_blade(m)
    wrap_grip(m)
    sculpt_guard(m)
    hollow_saya(m)
    carapace(m)
    chape(m)
    return m


def assemblies(scene):
    """Return the exact saved corners and the renderer's UV quads in seat space."""
    result = []
    for root, offset in zip(scene.bb["outliner"], (ORIGIN, ORIGIN-[0, DISPLAY_GAP, 0])):
        parts = {}

        def read(nodes):
            for node in nodes:
                if isinstance(node, dict):
                    read(node["children"])
                else:
                    p, faces = scene.cube_data[node]
                    parts[scene.elements[node]["name"]] = (p-offset, faces)

        read(root["children"])
        result.append(parts)
    return result


def envelope(p):
    """Conservative angular, radial and transverse limits of a convex solid."""
    v = p[:, :2]-CENTER
    angles = np.arctan2(v[:, 0], -v[:, 1])
    axis = v.mean(0)
    # Support plane on the inward side, farthest corner on the outward side.
    inner = (v @ (axis/np.linalg.norm(axis))).min()
    outer = np.linalg.norm(v, axis=1).max()
    return angles.min(), angles.max(), inner, outer, min(p[:, 2]), max(p[:, 2])


def clearance(sword, saya):
    """Drawing decreases every polar angle while preserving radius and Z.

    Bound the swept volume once in that frame. Subdivide the fourth talon's
    length to follow its underside past the *outside* corner of the throat.
    """
    walls = np.array([envelope(p) for p, _ in saya.values()]).T
    start, _, inside, outside, left, right = walls
    gaps = {}
    for name, (p, _) in sword.items():
        segments = [p]
        if name.startswith("wing_finger_4"):
            cuts = np.linspace(p[::2], p[1::2], 11)
            segments = [np.vstack((a, b)) for a, b in zip(cuts, cuts[1:])]
        for part in segments:
            _, end, r0, r1, z0, z1 = envelope(part)
            across = np.maximum(left-z1, z0-right)
            radial = np.maximum(inside-r1, r0-outside)
            along = 2*np.minimum(inside, r0)*np.sin(np.maximum(0, start-end)/2)
            gap = np.maximum.reduce([across, radial, along]).min()
            gaps[name] = min(gaps.get(name, np.inf), gap)
    return gaps


def surfaces(parts, shift=(0, 0, 0), travel=0):
    """One rigid pose for a W1 still. No pose data is written to the model."""
    quads = []
    turn = fast.matrix_zyx(0, 0, -degrees(travel/R))
    pivot = np.array([*CENTER, 0])
    for points, faces in parts.values():
        p = (points-pivot) @ turn.T + pivot + shift
        quads.extend((p[ind], uv, t) for ind, uv, t in faces)
    return quads


def view_basis(view):
    return np.stack(fast.build_camera_basis(np.array(view, dtype=float)))


def render(scene, quads, size, view=(0, 0, 1), tilt=0, frame=None,
           bg=(232, 231, 226), margin=1.055, light_view=(.14, .52, 1.)):
    """Turn the whole set under the fixed lights, preserving camera framing."""
    w, h = size
    cam = view_basis(light_view)
    rot = cam.T @ fast.matrix_zyx(0, 0, tilt) @ view_basis(view)
    placed = [(p@rot.T, uv, t) for p, uv, t in quads]
    pts = np.vstack([p for p, _, _ in placed])
    fixed = None
    if frame is not None:
        aim, width = frame
        span = (cam[0]+cam[1]*(h/w))*width/2
        fixed = np.array(aim)@rot.T + np.array([span, -span])
        margin = 1
    spec = dict(view=list(light_view), res=size, ortho=True, margin=margin)
    return fast.rasterize_scene(scene, placed, pts, spec, bg, fixed_pts=fixed)


def cross_section(parts, station, travel=0):
    """Intersect saved solids with one transverse plane for the throat inset.

    Moving the cut along the sword is equivalent to rotating that sword back
    through the same arc. Only the preview uses these polygons.
    """
    s = station + travel
    origin = np.array([*arc(s), 0])
    local = fast.matrix_zyx(0, 0, -degrees(tangent(s)))
    result = []
    for layer, (p, faces) in enumerate(parts.values()):
        xyz = (p-origin)@local.T
        if xyz[:, 0].min() >= 0 or xyz[:, 0].max() <= 0:
            continue
        hits = []
        for i in range(8):
            for bit in (1, 2, 4):
                if i & bit:
                    continue
                a, b = xyz[i], xyz[i+bit]
                if (a[0] < 0) != (b[0] < 0):
                    point = a+(b-a)*a[0]/(a[0]-b[0])
                    # Give overlapping cuts a stable paint order along the view axis.
                    hits.append([point[2], point[1], .001*layer])
        xy = np.array(hits)
        delta = xy-xy.mean(axis=0)
        ring = xy[np.argsort(np.arctan2(delta[:, 1], delta[:, 0]))]
        _, uv, tex = faces[0]
        for i in range(1, len(ring)-1):
            result.append((ring[[0, i, i+1, 0]], uv, tex))
    return result


PAPER = (235, 234, 230)
SLATE = (218, 222, 223)
INK = "#24262e"
RED = "#912623"
MUTED = "#515962"


def font(face, size):
    apple = Path("/System/Library/Fonts")
    file, index, alternate = {
        "title": ("Supplemental/Georgia.ttf", 0, "DejaVuSerif.ttf"),
        "head": ("Avenir Next.ttc", 2, "DejaVuSans-Bold.ttf"),
        "mono": ("Menlo.ttc", 0, "DejaVuSansMono.ttf"),
    }[face]
    if (apple/file).exists():
        return ImageFont.truetype(str(apple/file), size, index=index)
    return ImageFont.truetype(alternate, size)


def clay_sheet(scene, sword, saya, gap):
    """Six panels, using one scale and the same hilt registration for 02 and 03."""
    blade, case = surfaces(sword), surfaces(saya)
    border, gutter = 32, 14
    full, left = 2816, 1752
    right = full-left-gutter
    h1, h2, h3, h4, h5 = 1040, 602, 650, 728, 488
    y1 = border
    y2, y3 = y1+h1+gutter, y1+h1+h2+2*gutter
    y4 = y3+h3+gutter
    y5 = y4+h4+gutter
    x6 = border+left+gutter
    sheet = Image.new("RGB", (full+2*border, y5+h5+border), "#fcfbf7")
    draw = ImageDraw.Draw(sheet)

    def label(x, y, string, style="head", size=33, color=INK, anchor="lm"):
        draw.text((x, y), string, font=font(style, size), fill=color, anchor=anchor)

    def caption(x, y, n, title):
        label(x+39, y+47, f"{n:02d}", "mono", 31, RED)
        draw.line((x+103, y+31, x+103, y+62), fill="#a6a4a1", width=2)
        label(x+132, y+46, title)

    def picture(x, y, width, height, quads, **opts):
        tile = render(scene, quads, (width, height), **opts)
        sheet.paste(tile, (x, y))

    # Move the floating saya left for the display alone, keeping its orientation.
    pair = blade+surfaces(saya, (-7.45, -12.77, 0))
    picture(border, y1, full, h1, pair, view=(-.54, .54, 1), tilt=-5.55,
            bg=SLATE, light_view=(-.19, .555, 1), margin=1.087)
    caption(border, y1+10, 1, "Rathalos     /     Long Sword")
    label(border+34, y1+149, 'Wyvern Blade “Fall”', "title", 90)
    label(border+42, y1+241, "WAVE 03     /     W1 CLAY STUDY", "mono", 26, RED)
    for j, clay in enumerate(CLAYS):
        x, y = border+full-475+71*j, y1+h1-96
        draw.rectangle((x, y, x+59, y+46), fill=clay)
    label(border+full-58, y1+h1-138, f"{len(scene.elements)} CUBES   /   6 CLAYS", "mono",
          26, MUTED, "rm")

    # Keep the broadside silhouettes co-registered without rotating either object.
    for y, h, n, title, quads, height in [
        (y2, h2, 2, "Drawn     /     Blade profile", blade, -.96),
        (y3, h3, 3, "Sheathed     /     Carapace profile", blade+case, .314),
    ]:
        picture(border, y, full, h, quads, frame=((15.23, height, 0), 74.2), bg=PAPER)
        caption(border, y, n, title)

    picture(border, y4, left, h4, blade, view=(-.28, .40, 1), tilt=-3.5,
            frame=((-3.79, -1.51, 0), 32.79), bg=SLATE, light_view=(-.28, .65, 1))
    caption(border, y4, 4, "Wing guard     /     Diamond wrap")

    picture(border, y5, left, h5, blade, view=(.21, -.295, 1), tilt=-5.1,
            frame=((*arc(34.6, 1.14), 0), 27.25), bg=PAPER, light_view=(.01, .33, 1))
    caption(border, y5, 5, "Dorsal barb     /     Kissaki")

    h6 = h4+h5+gutter
    sheet.paste(PAPER, (x6, y4, x6+right, y4+h6))
    picture(x6, y4, right, 705, case, view=(-1, .238, .425), tilt=-12,
            frame=((*arc(15.26, .587), 0), 12.05), bg=PAPER, light_view=(-.135, .38, 1))
    caption(x6, y4, 6, "Open throat")
    # Same cut and magnification in both poses. Paper visible at the lip is air.
    for i, (travel, title) in enumerate([(0., "Seated"), (10.78, "Barb passing")]):
        section = cross_section(saya, 12.51) + cross_section(sword, 12.51, travel)
        x = x6+right*(1+2*i)//4
        picture(x-184, y4+741, 368, 328, section, frame=((0, .65, 0), 5.99), bg=PAPER)
        label(x, y4+1105, title, "head", 29, INK, "mm")
    label(x6+right//2, y4+h6-56, f"R {R:.0f} BB    /    DRAW CLEARANCE  ≥ {int(gap*100)/100:.2f} BB",
          "mono", 26, RED, "mm")
    sheet.save(SHEET)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("w1", "w2"), default="w2")
    if parser.parse_args().stage == "w2":
        from rathalos_finish import build
        return build()
    MODEL.parent.mkdir(exist_ok=True)
    SHEET.parent.mkdir(exist_ok=True)
    model().export()
    scene = fast.BBScene(MODEL)
    sword, saya = assemblies(scene)
    gap = clearance(sword, saya)
    closest = min(gap, key=gap.get)
    smallest = min(min(np.subtract(e["to"], e["from"])) for e in scene.elements.values())
    tip = max(envelope(p)[1]*R+LOW for p, _ in sword.values())
    print(f"{MODEL.name}   {len(sword)} sword + {len(saya)} saya = {len(scene.elements)} cubes")
    print(f"Smallest edge {smallest:.3f} BB   |   {len(STATIONS)-1} blade segments   |   R {R:g} BB")
    print(f"Draw clearance >= {int(gap[closest]*10000)/10000:.4f} BB at {closest}")
    print(f"Move saya_root +{DISPLAY_GAP:g} Y to seat. Draw -{degrees((tip-MOUTH+.5)/R):.3f}° about Z.")
    clay_sheet(scene, sword, saya, gap[closest])
    print(SHEET.relative_to(ROOT))


if __name__ == "__main__":
    main()
