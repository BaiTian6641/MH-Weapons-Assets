#!/usr/bin/env python3
"""Duke's Impaler / Mastlayer | W1. Run with Python 3, NumPy and Pillow."""
import base64
from copy import copy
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
sys.path.insert(0, str(ROOT / "_inputs"))
import preview_bbmodel_fast as preview

MODEL = ROOT / "Model/Malzeno_Lance_W1.bbmodel"
SHEET = ROOT / "Preview/w1_silhouette_sheet.png"
PLATE, BONE, GOLD, STEEL, WINE, RUBY = range(6)
SWATCHES = [
    ("malzeno_silver", "#b4bcd2"), ("alabaster_bone", "#fff1d2"),
    ("antique_gold", "#daa252"), ("gunmetal", "#353348"),
    ("malzeno_velvet", "#8b203c"), ("malzeno_blood_gem", "#d6102b")
]
ZERO = (0, 0, 0)
SHIELD = np.array([-7.5, 0., 0.])
LANCE = np.array([6.0, 0., 0.])
SLIDE = 12
rot = preview.matrix_zyx


def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "armory/28/mastlayer/w1/" + key))


def vec(xyz):
    return [round(float(x), 6) for x in xyz]


def angles(m):
    return vec(np.degrees([math.atan2(m[2, 1], m[2, 2]),
                           math.asin(np.clip(-m[2, 0], -1, 1)),
                           math.atan2(m[1, 0], m[0, 0])]))


def enamel(i, name, tint):
    data = io.BytesIO()
    # One flat, static fullbright swatch for the heart of the blood stone.
    Image.new("RGBA", (16, 16), tint + ("20" if i == RUBY else "ff")).save(data, "PNG")
    return dict(name=name + ".png", uuid=uid(name), id=str(i), path="", internal=True,
                visible=True, width=16, height=16, uv_width=16, uv_height=16,
                render_mode="emissive" if i == RUBY else "default", file_format="png",
                source="data:image/png;base64," + base64.b64encode(data.getvalue()).decode())


class Model:
    def __init__(self):
        self.parts, self.bones, self.tree = [], [], []
        self.branches = {}

    def bone(self, name, pivot, parent=None):
        self.bones.append(dict(name=name, uuid=uid(name), origin=vec(pivot), rotation=ZERO,
                               export=True, visibility=True, isOpen=False, locked=False, autouv=0))
        siblings = self.branches[parent] if parent else self.tree
        self.branches[name] = []
        siblings.append(dict(uuid=uid(name), isOpen=False, children=self.branches[name]))
        return name

    def cube(self, group, name, center, size, color, rotation=ZERO):
        c, r = np.array(center), np.array(size) / 2
        index = len(self.branches[group])
        key = uid(f"{group}/{index}/{name}")
        self.parts.append({"type": "cube", "name": name, "uuid": key,
                           "from": vec(c - r), "to": vec(c + r), "origin": vec(c),
                           "rotation": vec(rotation), "box_uv": False, "autouv": 0,
                           "export": True, "visibility": True, "color": color,
                           "faces": {s: dict(uv=[1, 1, 15, 15], texture=color) for s in preview.FACES}})
        self.branches[group].append(key)

    def export(self, clips):
        bb = dict(meta=dict(format_version="5.0", model_format="free", box_uv=False),
                  name=MODEL.stem, model_identifier=MODEL.stem.lower(),
                  resolution=dict(width=16, height=16), groups=self.bones, outliner=self.tree,
                  elements=self.parts, textures=[enamel(i, *t) for i, t in enumerate(SWATCHES)],
                  animations=clips)
        MODEL.parent.mkdir(exist_ok=True)
        MODEL.write_text(json.dumps(bb, separators=(",", ":")) + "\n", encoding="utf-8")


class Part:
    """Construction frame for a rigid part. All dimensions are full sizes in BB."""
    def __init__(self, model, name, base, pivot, parent=None):
        self.model, self.base = model, base
        self.name = model.bone(name, base + pivot, parent.name if parent else None)

    def child(self, name, pivot):
        return Part(self.model, name, self.base, pivot, self)

    def box(self, name, p, size, mat, r=ZERO):
        self.model.cube(self.name, name, self.base + p, size, mat, r)

    def bar(self, name, start, end, width, depth, mat, roll=0, lap=0.08):
        a, b = np.array(start), np.array(end)
        x, y, z = b - a
        rx = math.degrees(math.atan2(z, math.hypot(x, y)))
        rz = math.degrees(math.atan2(-x, y))
        frame = rot(rx, 0, rz) @ rot(0, roll, 0)
        self.box(name, (a+b)/2, (width, np.linalg.norm(b-a)+lap, depth), mat, angles(frame))

    def octagon(self, name, y, h, diameter, mat):
        for yaw in (0, 45, 90, 135):
            self.box(name, (0, y, 0), (diameter, h, diameter * .415), mat, (0, yaw, 0))

    def flute(self, name, yaw, foot, crown, width, thickness, mat):
        """Run a conical facet along a meridian between two (radius, height) pairs."""
        r, y = foot
        dr, dy = np.subtract(crown, foot)
        frame = rot(0, yaw, 0)
        pos = frame @ [0, y + dy/2, r + dr/2]
        tangent = frame @ rot(math.degrees(math.atan2(dr, dy)), 0, 0)
        self.box(name, pos, (width, math.hypot(dr, dy), thickness), mat, angles(tangent))


def shield(model):
    root = Part(model, "shield_root", SHIELD, (0, 18, -3.85))
    pan = root.child("folded_cuirass", (0, 16, .5))
    pinions = root.child("gilded_pinions", (0, 20, .45))
    heart = root.child("crimson_escutcheon", (0, 20.5, 2))
    keel = root.child("kite_keel", (0, 12, 1))
    # A book fold gives the tower its arched cross section. Each cheek carries
    # its own overlapping flight of lames, following the crown down to the toe.
    fold = 17
    cos = math.cos(math.radians(fold))
    slope = math.tan(math.radians(fold))
    for s in (-1, 1):
        def plate(part, name, a, b, w, d, mat, lift=0, twist=0, lap=.10):
            x, y = (a[0]+b[0])/2, (a[1]+b[1])/2
            dx, dy = (b[0]-a[0])/cos, b[1]-a[1]
            direction = math.degrees(math.atan2(-s*dx, dy))
            m = rot(0, s*fold, 0) @ rot(0, 0, direction) @ rot(0, s*twist, 0)
            part.box(name, (s*x, y, 1.09-x*slope+lift),
                     (w, math.hypot(dx, dy)+lap, d), mat, angles(m))

        def skin(name, a, b, w, d, mat, lift=0, twist=0):
            plate(pan, name, a, b, w, d, mat, lift, twist)

        def edge(name, a, b, w, d, mat, lift=0, twist=0):
            plate(pinions, name, a, b, w, d, mat, lift, twist)

        # Forged shell and tapering, dark inner wing. The lower outer quill
        # breaks away from the skirt, leaving a long triangular cut-through.
        skin("Backplate", (1.28, 9.46), (1.42, 22.1), 3.12, 1.38, STEEL)
        skin("Elbow plate", (1.6, 11.0), (5.1, 21.5), 3.35, 1.28, STEEL, -.01)
        skin("Pauldron", (3.8, 16.3), (6.4, 22.9), 2.4, 1.33, STEEL)
        skin("Heel", (.31, 4.89), (1.22, 12.4), 1.79, 1.24, STEEL, -.03)
        skin("Heel bevel", (.38, 3.39), (3.25, 13.8), .8, 1.16, PLATE, .05, 14)
        skin("Inner flight", (.55, 5.4), (3.42, 14.7), 1.3, .74, PLATE, .54, -13)
        skin("Skirt", (1.27, 9.6), (4.82, 17.4), 2.28, .86, PLATE, .57, 8)
        skin("Lower vane", (1.08, 11.7), (5.7, 18.2), 2.46, .91, BONE, .74, -9)
        skin("Pale shoulder", (1.09, 14.0), (6.35, 20.75), 3.02, 1.1, PLATE, .78, 8)
        skin("Shoulder fan", (1.42, 16.1), (6.37, 21.5), 2.84, 1.02, BONE, .95, -9)
        skin("Breast", (1.12, 16.6), (2.85, 21.7), 3.3, 1.0, BONE, .87)
        skin("Breast rim", (.84, 16.75), (2.45, 22.45), 2.07, .85, PLATE, 1.08, 11)
        # Two open saddles flank the lancet at the top.
        for a, b, w, h in [((.24, 26.8), (2.6, 23.0), 1.59, 1.45),
                            ((2.38, 23.18), (3.92, 22.36), 1.68, 1.6),
                            ((3.76, 22.36), (5.2, 22.44), 1.48, 1.68),
                            ((5.05, 22.42), (6.86, 23.77), 1.45, 1.6)]:
            skin("Rest lining", a, b, w, h, PLATE, .28)
            skin("Rest lip", a, b, .54, .75, BONE, 1.11)
            skin("Gilt rest", a, b, .33, .47, GOLD, 1.33)
        skin("Mantle", (3.86, 20.16), (4.33, 22.34), 3.28, 1.6, BONE, .46)
        skin("Rear collar", (1.17, 20.86), (.93, 23.83), 1.98, 1.13, STEEL, -.15)
        # Gold spear-shaped side shells and their recurved tips.
        edge("Shoulder socket", (5.62, 17.9), (6.74, 23.14), 2.17, 1.94, GOLD, .22, -7)
        edge("Outer blade", (5.03, 13.0), (6.7, 21.44), 1.65, 1.58, GOLD, .15, 9)
        edge("Long quill", (3.28, 6.97), (5.64, 15.95), 1.19, 1.3, GOLD, .17, 5)
        edge("Quill point", (2.29, 3.81), (3.88, 9.31), .73, .88, GOLD, .22)
        edge("Quill needle", (1.8, 2.4), (2.87, 5.81), .35, .54, GOLD, .26)
        edge("Dark return", (2.9, 5.98), (4.78, 13.4), .49, .76, STEEL, -.24)
        edge("Gilded return", (3.78, 9.46), (5.68, 17.65), .62, .69, GOLD, .73, -24)
        edge("Feather arris", (5.18, 15.2), (7.18, 22.76), .72, .74, GOLD, 1.02, -29)
        edge("Outer edge", (4.98, 11.93), (7.29, 21.34), .64, 1.02, GOLD, .34, 8)
        edge("Gorget", (5.69, 20.2), (6.85, 22.91), .9, 1.55, GOLD, .84, -9)
        edge("Upper pennon", (6.32, 21.16), (7.38, 24.62), 1.48, 1.52, GOLD, .32, -4)
        edge("Wing pinnacle", (7.13, 23.63), (7.98, 26.24), .93, 1.05, GOLD, .35)
        edge("Wing thorn", (7.82, 25.51), (8.37, 27.45), .36, .59, GOLD, .37)
        edge("Inner spur", (5.94, 22.29), (7.96, 26.79), .52, .74, GOLD, .79, -12)
        edge("Cresting edge", (7.1, 21.77), (8.22, 26.86), .39, .59, GOLD, .52, 8)
        edge("Inlaid brow", (5.22, 20.0), (7.43, 24.12), .54, .51, BONE, 1.17, 11)
        edge("Lappet", (4.15, 19.13), (6.66, 21.5), .75, .75, GOLD, 1.37, 21)
        edge("Lappet point", (3.14, 18.0), (4.85, 19.93), .4, .46, GOLD, 1.51)
        edge("Lower barb", (3.48, 14.87), (5.7, 18.3), .7, .8, GOLD, 1.14, 22)
        edge("Barb point", (2.65, 13.38), (4.14, 15.87), .36, .41, GOLD, 1.26)
        edge("Pinion joint", (4.86, 15.17), (6.04, 19.92), .46, .64, WINE, .93, -9)
        # Recessed red field in a tall Gothic frame with a faceted ridge.
        for a, b, w, th, mat, lift, twist in [
            ((.05, 14.8), (1.03, 20.52), 1.07, .84, WINE, 1.46, -9),
            ((1., 20.2), (.26, 24.53), 1.33, 1.07, WINE, 1.36, 7),
            ((.64, 9.6), (1.74, 20.56), .72, .83, GOLD, 1.53, 7),
            ((1.73, 20.34), (1.45, 23.4), .62, .85, GOLD, 1.55, 8),
            ((1.5, 23.25), (.25, 26.71), .65, .95, GOLD, 1.39, 10),
            ((1.74, 22.95), (3.04, 21.47), .46, .54, GOLD, 1.41, 12),
            ((1.35, 19.14), (3.07, 21.52), .36, .54, GOLD, 1.55, -6),
            ((.2, 17.65), (1.37, 20.67), .44, .67, GOLD, 2.05, 10),
            ((1.37, 20.63), (.14, 23.59), .45, .67, GOLD, 2.04, 10),
            ((.13, 22.94), (.97, 20.64), .68, .81, WINE, 2.13, 12),
            ((.97, 20.63), (.15, 18.29), .68, .81, WINE, 2.12, -7),
        ]:
            plate(heart, "Reliquary", a, b, w, th, mat, lift, twist)
        # Spines on the reverse follow the fold all the way to the hand mounts.
        plate(pan, "Mount", (4.98, 14.31), (6.48, 21.86), .66, .81, GOLD, -.61, 13)
        plate(pan, "Flute", (5.38, 17.01), (6.9, 23.01), .42, .65, PLATE, -.63, 14)
        plate(pan, "Rear rib", (1.08, 6.26), (3.0, 14.6), .47, .5, PLATE, -.63)
        plate(pan, "Rear arc", (2.89, 14.3), (6.42, 21.76), .54, .51, GOLD, -.64)
        plate(pan, "Rear arch", (.18, 25.84), (3.28, 20.08), .53, .58, GOLD, -.55)
        plate(pan, "Velvet lining", (1.2, 12.45), (3.82, 20.68), 2.13, .63, WINE, -.58, -5)
        plate(pan, "Inner lining", (.67, 9.1), (1.12, 21.98), 1.96, .69, WINE, -.53, 3)

    keel.box("Spinal beam", (0, 15.22, 1.05), (1.9, 19.62, 2.04), STEEL)
    keel.box("Piercing heel", (0, 4.85, 1.08), (1.15, 5.95, 1.15), PLATE, (0, 45, 0))
    keel.box("Toe", (0, 1.59, 1.1), (.32, 3.18, .4), STEEL, (0, 45, 0))
    keel.box("Ridge", (0, 12.41, 2.04), (1.23, 12.52, 1.23), BONE, (0, 45, 0))
    for s in (-1, 1):
        keel.bar("Stiletto", (.04*s, .49, 1.15), (.56*s, 3.78, 1.27), .42, .79, STEEL, s*8)
        keel.bar("Shoe", (.14*s, 1.5, 1.31), (.91*s, 5.67, 1.46), .52, .8, PLATE, s*16)
        keel.bar("Keel flute", (.07*s, 2.32, 1.51), (1.15*s, 13.55, 2.01), .68, .81, PLATE, s*28)
        keel.bar("Orphrey", (.02*s, 2.88, 1.88), (1.5*s, 17.95, 2.63), .45, .68, GOLD, s*20)
        keel.bar("Ridge bevel", (.04*s, 4.21, 2.06), (.59*s, 10.45, 2.46), .47, .58, BONE, s*27)
        keel.bar("Chevron", (.1*s, 13.45, 2.86), (1.15*s, 16.92, 2.98), .52, .58, GOLD, s*17)
        heart.bar("Crown bevel", (.12*s, 27.87, 1.48), (1.36*s, 24.24, 1.75), .48, 1.15, GOLD, s*16)
        heart.bar("Roof", (.28*s, 26.73, 1.43), (1.12*s, 22.78, 1.71), 1.06, 1.99, GOLD, s*10)
        heart.bar("Rose cut", (s*.05, 18.46, 3.41), (s*.79, 20.67, 3.69), .46, .63, WINE, s*26)
        heart.bar("Table", (s*.79, 20.62, 3.69), (s*.05, 22.87, 3.41), .46, .62, WINE, s*26)
    heart.box("Crown block", (0, 25.25, 1.16), (1.46, 3.23, 1.47), GOLD, (0, 45, 0))
    heart.box("Finial", (0, 26.66, 1.4), (.83, 1.85, .86), GOLD, (0, 45, 0))
    heart.box("Pinnacle", (0, 27.54, 1.55), (.33, 1.25, .43), GOLD, (0, 45, 0))
    heart.box("Garnet well", (0, 20.36, 2.47), (1.43, 7.75, 1.01), WINE)
    heart.box("Ruby", (0, 20.63, 3.11), (1.23, 3.34, 1.2), RUBY, (0, 45, 0))
    for s in (-1, 1):
        heart.bar("Brilliant", (.02*s, 18.77, 3.74), (.55*s, 20.63, 3.94), .56, .6, RUBY, s*15)
        heart.bar("Brilliant", (.55*s, 20.63, 3.94), (.02*s, 22.48, 3.74), .56, .6, RUBY, s*15)
        heart.bar("Gold sprig", (.1*s, 24.26, 2.92), (.58*s, 22.9, 2.92), .36, .83, GOLD, s*8)
        pan.bar("Rear brace", (.14*s, 20.3, -.45), (2.95*s, 18.42, -.91), .56, .61, GOLD)
    heart.box("Table highlight", (-.35, 21.28, 4.09), (.32, .66, .32), BONE, (5, -8, -24))
    heart.box("Brooch tip", (0, 16.62, 2.91), (.77, 2.96, .84), GOLD, (0, 45, 0))
    rear_harness(root)
    return root


def rear_harness(root):
    frame = root.child("rear_harness", (0, 15, -.8))
    grip = frame.child("transverse_grip", (0, 18, -3.85))
    frame.box("Forearm bed", (0, 13.32, -.31), (3.6, 11.45, 1.02), STEEL)
    frame.box("Padded lining", (0, 12.35, -.89), (3.42, 9.43, .54), WINE)
    for s in (-1, 1):
        frame.bar("Stay", (1.26*s, 7.98, -.62), (2.94*s, 18.22, -.96), .63, .65, STEEL)
        grip.box("Socket", (3.04*s, 18, -.98), (1.52, 2.23, .86), GOLD, (0, 0, 18*s))
        grip.bar("Standoff", (3.04*s, 18, -1.2), (3.04*s, 18, -3.88), 1.18, 1.21, STEEL)
        grip.box("Ferrule", (2.79*s, 18, -3.85), (.66, 1.51, 1.56), GOLD, (45, 0, 0))
        grip.box("Bolt", (3.03*s, 18, -4.73), (.64, .64, .68), PLATE, (0, 0, 45))
    grip.box("Transverse grip", (0, 18, -3.85), (6.38, 1.16, 1.16), STEEL, (15, 0, 0))
    grip.box("Wrapped leather", (0, 18, -3.85), (4.56, 1.23, 1.25), WINE, (36, 0, 0))

    for number, y, r in [(1, 13.35, 2.51), (2, 9.15, 2.29)]:
        cuff = frame.child("forearm_cuff_" + str(number), (0, y, -1.03))
        h = 1.5
        # Elbows are bent around the Y axis. The middle is completely clear.
        for s in (-1, 1):
            cuff.box("Rivet plate", ((r-.31)*s, y, -.89), (.94, 1.97, .84), GOLD)
            cuff.box("Anchor", (r*s, y, -1.47), (.87, 1.69, 1.04), STEEL)
            cuff.box("Leather loop", (r*s, y, -2.99), (.63, h, 2.87), WINE)
            cuff.box("Leather bend", ((r-.48)*s, y, -4.73), (.63, h, 1.58), WINE, (0, 44*s, 0))
            cuff.box("Clasp cheek", ((-.56+s*.84), y, -5.77), (.36, 1.94, .42), GOLD)
            cuff.box("Clasp rim", (-.56, y+.87*s, -5.77), (1.93, .35, .42), GOLD)
        cuff.box("Bridge", (0, y, -5.27), (2*r-1.62, h, .63), WINE)
        cuff.box("Tail", (.57, y, -5.57), (2.45, 1.18, .39), STEEL)
        cuff.box("Tongue", (-1.10, y, -5.95), (.8, .34, .37), GOLD)
        cuff.box("Keeper", (1.27, y, -5.59), (.4, 1.69, .68), GOLD)


def lance(model):
    root = Part(model, "lance_root", LANCE, (0, 5.91, 0))
    grip = root.child("grip_and_sleeve", (0, 5.91, 0))
    guard = root.child("gothic_handguard", (0, 9.35, 0))
    slide = root.child("telescoping_shaft", (0, 14.25, 0))
    socket = slide.child("chalice_socket", (0, 27, 0))
    # Fixed tube 1.1..14.25. The 1.20 inner rod remains engaged for 1 BB
    # when drawn. At full travel its lower end sits at 1.25 inside the grip.
    grip.octagon("Sleeve", 7.675, 13.15, 1.54, STEEL)
    grip.box("Pommel", (0, 1.21, 0), (1.73, 1.36, 1.73), GOLD, (0, 45, 0))
    grip.box("Button", (0, .47, 0), (1.18, .94, 1.18), STEEL, (0, 45, 0))
    grip.octagon("Lower collar", 2.3, .65, 1.94, GOLD)
    grip.octagon("Velvet grip", 5.86, 6.54, 1.67, WINE)
    for y in [2.79, 8.87]:
        grip.box("Grip ring", (0, y, 0), (1.67, .33, 1.67), STEEL, (0, 45, 0))
    for s in (-1, 1):
        grip.box("Pommel lozenge", (0, 1.21, s*1.11), (.52, .63, .41), WINE, (0, 0, 45))

    # Downturned fluted bell over the knuckles, with four pointed cusps.
    guard.octagon("Skirt", 9.63, .58, 4.58, GOLD)
    guard.octagon("Bushing", 13.94, .62, 2.02, GOLD)
    for a in range(0, 360, 45):
        guard.flute("Guard bell", a, (1.94, 9.71), (.69, 13.85), 1.58, .59, PLATE if a%90 else BONE)
        if a%90 == 0:
            guard.flute("Fin", a, (2.42, 8.68), (.93, 13.28), .53, .52, GOLD)
            guard.flute("Guard jewel", a, (2.16, 9.95), (1.62, 11.58), .78, .42, WINE)
    slide.octagon("Inner pole", 20.475, 14.45, 1.20, STEEL)
    socket.octagon("Lock", 26.91, .65, 1.77, GOLD)
    socket.octagon("Neck", 30.73, 3.32, 1.69, STEEL)
    socket.octagon("Stone seat", 32.13, .49, 2.39, GOLD)
    for a in range(0, 360, 45):
        socket.flute("Calyx", a, (.65, 27.13), (1.38, 30.05), 1.12, .51, PLATE)
        if a%90 == 0:
            socket.flute("Sepal", a, (.83, 27.06), (1.82, 30.64), .58, .54, GOLD)
    socket.octagon("Velvet collet", 30.11, .36, 2.56, WINE)
    spearhead(slide)
    return root


def spearhead(slide):
    bridge = slide.child("throat_ring", (0, 32.4, 0))
    stone = slide.child("blood_gem", (0, 33.15, 0))
    blade = slide.child("silver_needle", (0, 43.5, 0))
    # Pierced throat. Arched crosspieces on both faces leave daylight
    # between the jewel, the wings and the long silver upper blade.
    for s in (-1, 1):
        wing = slide.child("halberd_" + ("left" if s < 0 else "right"), (3*s, 32.9, 0))
        def sweep(name, a, b, width, depth, mat, z=0, bank=0):
            wing.bar(name, (s*a[0], a[1], z), (s*b[0], b[1], z), width, depth, mat, s*bank)

        sweep("Heel", (3.31, 31.69), (3.13, 33.72), 1.63, 1.91, GOLD)
        sweep("Heel bevel", (3.49, 30.91), (3.75, 33.21), .91, 1.43, GOLD)
        sweep("Lower barb", (3.29, 30.35), (3.44, 32.36), .67, 1.15, GOLD)
        sweep("Fang", (3.04, 29.45), (3.31, 31.66), .35, .72, GOLD)
        sweep("Backswept edge", (3.16, 30.68), (4.39, 33.45), .63, 1.24, GOLD)
        sweep("Crescent", (3.44, 32.32), (4.73, 33.24), .95, 1.39, GOLD)
        sweep("Hook", (4.42, 32.77), (5.24, 34.37), .61, .93, GOLD)
        sweep("Hook return", (4.04, 32.73), (4.91, 33.7), .66, 1.02, GOLD)
        sweep("Sickle edge", (3.57, 30.48), (5.19, 34.0), .4, .79, GOLD)
        sweep("Horn tip", (5.04, 33.76), (5.48, 35.38), .33, .56, GOLD)
        sweep("Wing root", (3.32, 32.8), (2.75, 35.29), 1.49, 1.69, GOLD)
        sweep("Wing blade", (2.87, 34.65), (2.14, 40.08), 1.18, 1.42, GOLD)
        sweep("Elbow", (2.22, 39.46), (1.28, 42.95), 1.42, 1.32, GOLD)
        sweep("Gable", (1.61, 41.77), (.54, 45.11), 1.18, 1.08, GOLD)
        sweep("Velvet edge", (2.37, 33.19), (1.67, 39.53), .62, 1.26, WINE)
        sweep("Velvet arch", (1.77, 39.15), (.34, 42.9), .94, 1.41, WINE)
        for t in (-1, 1):
            sweep("Chased hook", (3.05, 31.16), (4.6, 33.37), .51, .52, GOLD, .69*t, 27*t)
            sweep("Recess", (3.16, 31.62), (3.84, 32.96), .36, .41, WINE, .86*t, 15*t)
            sweep("Vane", (3.07, 32.28), (2.63, 36.18), .78, .54, GOLD, .86*t, 18*t)
            sweep("Long bevel", (2.76, 35.49), (2.09, 40.24), .62, .56, BONE, .66*t, 24*t)
            sweep("Ferric edge", (2.31, 35.8), (1.83, 39.69), .55, .47, PLATE, .63*t, 14*t)
            sweep("Recurve", (2.02, 39.53), (.46, 44.06), .78, .61, PLATE, .71*t, 22*t)
            sweep("Spur", (2.53, 39.04), (1.11, 44.92), .6, .58, GOLD, .61*t, 26*t)
            sweep("Blade stop", (2.58, 39.89), (1.78, 41.27), .52, .51, GOLD, .75*t)
            bridge.bar("Ring wing", (3.14*s, 32.79, 0), (2.12*s, 32.73, 1.49*t), .6, .61, GOLD)
            bridge.bar("Ring bow", (2.18*s, 32.73, 1.45*t), (.94*s, 32.72, 1.86*t), .57, .61, GOLD)
        bridge.bar("Stone mount", (.62*s, 32.19, 0), (2.99*s, 32.68, 0), .79, .94, STEEL)
        bridge.box("Bow", (0, 32.72, s*1.84), (2.17, .64, .56), GOLD)
        bridge.box("Keystone", (0, 32.8, s*1.89), (.92, .94, .58), GOLD, (0, 0, 45))
        bridge.bar("Claw", (0, 32.88, 1.87*s), (0, 34.17, .89*s), .41, .54, GOLD)

    # Elongated, two-ended garnet with a dark crown over a bright lower core.
    stone.box("Garnet", (0, 35.32, 0), (1.19, 4.56, 1.19), WINE, (0, 45, 0))
    stone.box("Heart", (0, 34.26, 0), (1.36, 2.97, 1.36), RUBY, (0, 45, 0))
    for a in range(0, 360, 90):
        stone.flute("Lower facet", a, (.47, 32.8), (.87, 35.36), .98, .49, RUBY)
        stone.flute("Upper facet", a, (.85, 35.15), (.02, 40.17), .46, .48, WINE)
        stone.flute("Flame", a, (.94, 35.0), (.58, 37.51), .51, .39, RUBY)
        stone.flute("Crown bevel", a+45, (.79, 35.5), (.17, 39.52), .43, .43, WINE)
    stone.box("Crown point", (0, 39.66, 0), (.35, 1.83, .35), WINE, (0, 45, 0))
    for t in (-1, 1):
        stone.bar("Catchlight", (-.43*t, 34.89, .96*t), (-.31*t, 35.69, 1.02*t), .31, .34, BONE)
        for s in (-1, 1):
            stone.bar("Pavilion", (s*.7, 35.22, .51*t), (s*.11, 38.23, .46*t), .43, .59, WINE, s*t*26)
            bridge.bar("Prong", (s*.79, 32.88, t*1.78), (s*.89, 33.71, t*.46), .31, .44, GOLD)

    # Paired tapers keep a long unbroken cutting line in elevation. A second
    # taper in depth gives the blade a diamond ridge in the edge view.
    blade.box("Blade root", (0, 44.75, 0), (2.32, 4.29, 1.62), PLATE)
    blade.box("Core", (0, 49.04, 0), (1.1, 9.92, 1.02), PLATE)
    blade.box("Needle", (0, 56.12, 0), (.34, 7.76, .34), BONE, (0, 45, 0))
    for s in (-1, 1):
        blade.bar("Shoulder", (1.56*s, 41.3, 0), (.79*s, 47.42, 0), 1.39, 1.46, GOLD)
        blade.bar("Gilt cutting edge", (1.2*s, 44.91, 0), (.48*s, 52.67, 0), .68, 1.04, GOLD)
        blade.bar("Foible", (.71*s, 50.97, 0), (.14*s, 57.75, 0), .4, .62, BONE)
        blade.bar("Median ridge", (0, 42.45, 1.03*s), (0, 51.48, .67*s), .55, .56, BONE, 45*s)
        blade.bar("Head ridge", (0, 50.48, .68*s), (0, 58.73, .08*s), .38, .33, BONE, 45*s)
        for t in (-1, 1):
            blade.bar("Gold seam", (s*1.61, 41.08, t*.76), (s*.89, 48.45, t*.51), .49, .56, GOLD, s*t*21)
            blade.bar("Inlay", (s*1.08, 46.01, t*.71), (s*.62, 53.62, t*.41), .34, .46, GOLD, s*t*18)
            blade.bar("Bevel", (s*.68, 43.23, t*.76), (s*.37, 52.11, t*.53), .95, .48, PLATE, s*t*23)
            blade.bar("Honed edge", (s*.59, 50.34, t*.48), (s*.12, 56.4, t*.14), .41, .39, PLATE, s*t*24)


def pose(name, tracks):
    """Only two inspection poses. The resting editor layout is fully extended."""
    animators = {}
    for bone, channels in tracks.items():
        frames = []
        for channel, xyz in channels.items():
            frames.append(dict(uuid=uid(f"{name}/{bone}/{channel}"), time=0, channel=channel,
                               data_points=[dict(zip("xyz", map(str, vec(xyz))))], interpolation="linear"))
        animators[uid(bone)] = dict(name=bone, type="bone", keyframes=frames)
    return dict(name=name, uuid=uid(name), loop="hold", length=1, snapping=1,
                override=True, animators=animators)


def poses():
    return [
        pose("drawn_combat", {
            "shield_root": dict(position=(1, 0, 4), rotation=(-6, -18, -5)),
            "lance_root": dict(position=(-6.1, 6, -4), rotation=(16, -5, -34)),
            "telescoping_shaft": dict(position=ZERO)}),
        pose("sheathed_telescoped", {
            "shield_root": dict(position=(7.5, 2.4, 0)),
            "lance_root": dict(position=(-15.8, .5, -8.1), rotation=(0, 0, -31)),
            "telescoping_shaft": dict(position=(0, -SLIDE, 0))})
    ]


def build():
    model = Model()
    shield(model)
    lance(model)
    model.export(poses())
    return preview.BBScene(MODEL)


def geometry(scene, group=None, clip=None, local=False):
    """Read a branch in world space, or keep its root upright for measurement."""
    view = copy(scene)
    if group:
        roots = [node for node in scene.bb["outliner"] if node["uuid"] == uid(group)]
        view.bb = dict(scene.bb, outliner=roots)
    if local and clip:
        view.clips = {clip: {k: v for k, v in scene.clips[clip].items() if k != group}}
    return view.collect_quads(clip)


def font(size, serif=False, bold=False):
    folder = Path("/System/Library/Fonts")
    face = "Supplemental/Baskerville.ttc" if serif else "Avenir Next.ttc"
    if (folder / face).exists():
        return ImageFont.truetype(str(folder / face), size, index=0 if serif else (2 if bold else 5))
    fallback = "DejaVuSerif" if serif else "DejaVuSans"
    try:
        return ImageFont.truetype(fallback + ("-Bold" if bold else "") + ".ttf", size)
    except OSError:
        return ImageFont.load_default(size=size)


def make_sheet(scene):
    ink, paper, gold, mist = "#19202e", "#fff5de", "#f4cf92", "#d1dae9"
    bg = (59, 71, 91)
    hero = (65, 78, 99)
    inset = (53, 64, 83)
    sheet = Image.new("RGB", (3600, 2360), ink)
    draw = ImageDraw.Draw(sheet)

    def label(x, y, string, size=30, color=paper, serif=False, bold=False, anchor="lm"):
        draw.text((x, y), string, color, font=font(size, serif, bold), anchor=anchor)

    def panel(rect, color):
        x, y, w, h = rect
        draw.rectangle((x, y, x+w-1, y+h-1), fill=color)

    def caption(x, y, n, title):
        label(x, y, f"{n:02}", 26, gold, bold=True)
        draw.line((x+53, y-14, x+53, y+14), fill=gold, width=2)
        label(x+76, y, title, 32, paper, bold=True)

    def render(geo, rect, color, view=(0, 0, 1), turn=None, margin=1.055, frame=None):
        # Rotate the entire assembly and camera together for a consistent key
        # light on both the inside and outside of the shield.
        quads, pts = geo
        x, y, w, h = rect
        mount = np.eye(3) if turn is None else turn
        light = rot(-12, 16, 0)
        matrix = light @ mount
        faces = [(v @ matrix.T, uv, i) for v, uv, i in quads]
        if frame is not None:
            pts = frame
        shot = dict(res=(2*w, 2*h), view=light @ view, ortho=True, margin=margin)
        im = preview.rasterize_scene(scene, faces, pts @ matrix.T, shot, bg_rgb=color)
        sheet.paste(im.resize((w, h), Image.Resampling.LANCZOS), (x, y))

    shield_geo = geometry(scene, "shield_root")
    pole_geo = geometry(scene, "lance_root")
    # Title and embedded material key.
    label(52, 47, "28    /    MALZENO    •    LANCE", 26, gold, bold=True)
    label(49, 111, "Duke’s Impaler   /   Mastlayer", 71, paper, serif=True)
    label(2808, 68, "W1     /     SCULPTED SILHOUETTE", 32, paper, bold=True, anchor="rm")
    label(2808, 115, "MONSTER HUNTER RISE   ·   SUNBREAK", 24, mist, anchor="rm")
    for i, (_, swatch) in enumerate(SWATCHES):
        panel((2890+i*111, 54, 100, 70), swatch)

    # The combat pair and a separate true edge view.
    panel((24, 180, 1442, 1632), hero)
    combat = geometry(scene, clip="drawn_combat")
    render(combat, (37, 199, 1416, 1589), hero, (.15, .05, 1), margin=1.049)
    caption(68, 239, 1, "Drawn combat   /   ¾")
    label(68, 292, "60 BB   •   FULL EXTENSION", 24, mist, bold=True)
    render(shield_geo, (1060, 994, 358, 715), hero, turn=rot(0, -90, 0), margin=1.03)
    label(1239, 1744, "SHIELD   /   +X", 25, mist, bold=True, anchor="mm")

    # Shield elevations and the reverse three-quarter ergonomics check.
    for i, (title, direction, turn) in enumerate([
        ("Shield front   /   +Z", (0, 0, 1), 0),
        ("Shield rear   /   −Z", (0, 0, 1), 180),
        ("Grip & double cuffs", (.96, .61, 1), 180)]):
        x = 1478 + 703*i
        panel((x, 180, 691, 1065), bg)
        render(shield_geo, (x+12, 278, 667, 937), bg, direction, rot(0, turn, 0))
        caption(x+35, 239, i+2, title)

    # Deliberate macro crop. The uncropped point is visible in the combat and
    # side elevations. Crop in model space so the metal reaches the panel edge.
    panel((1478, 1257, 1247, 1079), inset)
    window = np.array([LANCE + (x, y, 0) for x in (-5.5, 5.5) for y in (28.7, 43.8)])
    render(pole_geo, (1478, 1257, 1247, 1079), inset, (.21, .24, 1),
           rot(0, 0, -39), margin=1.005, frame=window)
    caption(1515, 1314, 5, "Twin wings & blood gem")

    panel((2737, 1257, 840, 1079), bg)
    render(geometry(scene, clip="sheathed_telescoped"), (2754, 1350, 806, 958),
           bg, (.13, .14, 1), margin=1.05)
    caption(2772, 1314, 6, "Sheathed   /   48 BB")

    # Exact side elevations. Neutralize the carry angle on the root only. The
    # inner tube and every descendant still use the exported sheathed key.
    panel((24, 1824, 1442, 512), inset)
    caption(68, 1884, 7, "Lance profile   /   +X")
    label(1416, 1884, "12 BB   •   AXIAL TRAVEL", 24, mist, bold=True, anchor="rm")
    view = rot(0, 0, -90) @ rot(0, -90, 0)
    for i, clip in enumerate(("drawn_combat", "sheathed_telescoped")):
        profile = geometry(scene, "lance_root", clip, local=True)
        length = np.ptp(profile[1][:, 1])
        y = 1946 + 180*i
        frame = np.array([LANCE + (0, 0, 0), LANCE + (0, 60, 0)])
        render(profile, (201, y, 1200, 164), inset, turn=view, margin=1, frame=frame)
        label(68, y+82, f"{length:g} BB", 26, mist, bold=True)
    draw.line((1163, 2208, 1399, 2208), fill=gold, width=2)
    for x in (1163, 1399):
        draw.line((x, 2197, x, 2219), fill=gold, width=3)
    label(1281, 2171, "−12 BB", 24, gold, bold=True, anchor="mm")
    SHEET.parent.mkdir(exist_ok=True)
    sheet.save(SHEET)


if __name__ == "__main__":
    asset = build()
    print(f"{MODEL.name}  |  {len(asset.elements)} cubes  |  {len(asset.groups)} bones")
    print("Smallest local dimension: %.4f BB" % min(
        min(np.subtract(e["to"], e["from"])) for e in asset.elements.values()))
    for branch in ("shield_root", "lance_root"):
        quads, points = geometry(asset, branch)
        print(branch, len(quads)//6, "cubes   XYZ (BB)", vec(np.ptp(points, axis=0)))
    _, compact = geometry(asset, "lance_root", "sheathed_telescoped", local=True)
    print("Retracted lance   XYZ (BB)", vec(np.ptp(compact, axis=0)))
    make_sheet(asset)
    print(SHEET)
