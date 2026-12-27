#!/usr/bin/env python3
"""Obliteration's Footfall | W1. Run with Python 3, NumPy and Pillow.

The drawing plane is +Z. Heights in the sculpt are measured from the pommel
point, then rebased on the lower hand for the editable Blockbench project.
"""
import base64
import io
import json
import math
from pathlib import Path
import sys
from uuid import NAMESPACE_URL, uuid5

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "_inputs"))
import preview_bbmodel_fast as preview

MODEL = ROOT / "Model/Nergigante_Hammer_W1.bbmodel"
SHEET = ROOT / "Preview/w1_silhouette_sheet.png"
GRIP = np.array([0., 13.7, 0.])
HORN, HIDE, IRON, IVORY, WRAP, EDGE = range(6)
PALETTE = ("#282533", "#a3233c", "#53515d", "#fff1ce", "#71493c", "#908b7e")
IDLE, FULL = "idle_uncharged", "power_charge_lv3"


def uid(key):
    return str(uuid5(NAMESPACE_URL, "mh/32/footfall/w1/" + key))


def vector(x):
    return np.round(x, 6).tolist()


def along(v, roll=0):
    """Aim a cuboid's long Y axis down v. Roll its facets about that axis."""
    x, y, z = v
    pitch = math.atan2(z, math.hypot(x, y))
    az = math.atan2(-x, y)
    if not roll:
        return np.degrees((pitch, 0, az))
    r = (preview.matrix_zyx(*np.degrees((pitch, 0, az)))
         @ preview.matrix_zyx(0, roll, 0))
    return np.degrees((math.atan2(r[2, 1], r[2, 2]),
                       math.asin(np.clip(-r[2, 0], -1, 1)),
                       math.atan2(r[1, 0], r[0, 0])))


class Sculpt:
    def __init__(self):
        self.groups, self.cubes, self.tree = [], [], []
        self.children, self.travel = {}, {}
        self.bone("grip", None, GRIP)

    def bone(self, name, parent, pivot):
        children = []
        self.children[name] = children
        branch = self.tree if parent is None else self.children[parent]
        branch.append(dict(uuid=uid(name), children=children))
        self.groups.append(dict(name=name, uuid=uid(name), origin=vector(pivot - GRIP),
                                rotation=[0, 0, 0], export=True, visibility=True,
                                isOpen=parent is None))
        return name

    def block(self, bone, part, mat, center, size, angles=(0, 0, 0)):
        p = np.asarray(center) - GRIP
        half = np.asarray(size) / 2
        name = f"{len(self.cubes)+1:03d}_{part}"
        u = mat % 3 * 16 + 2
        v = mat // 3 * 16 + 2
        faces = {side: dict(texture=0, uv=[u, v, u + 12, v + 12])
                 for side in preview.FACES}
        self.children[bone].append(uid(name))
        self.cubes.append({
            "name": name, "uuid": uid(name), "type": "cube", "origin": vector(p),
            "from": vector(p - half), "to": vector(p + half), "rotation": vector(angles),
            "faces": faces, "box_uv": False, "autouv": 0, "color": mat,
            "visibility": True, "export": True
        })

    def span(self, bone, part, mat, start, end, width, depth, roll=0, lap=0):
        a, b = np.asarray(start), np.asarray(end)
        delta = b - a
        self.block(bone, part, mat, (a + b) / 2,
                   (width, np.linalg.norm(delta) + lap, depth), along(delta, roll))

    def talon(self, bone, part, points, sections, roll=0, lap=.35):
        for start, end, (mat, width, depth) in zip(points[:-1], points[1:], sections, strict=True):
            self.span(bone, part, mat, start, end, width, depth, roll, lap)


def palette():
    # Shared, padded solid swatches are intentional for this silhouette pass.
    atlas = Image.new("RGB", (48, 32))
    for i, color in enumerate(PALETTE):
        x, y = i % 3 * 16, i // 3 * 16
        atlas.paste(color, (x, y, x+16, y+16))
    raw = io.BytesIO()
    atlas.save(raw, "PNG")
    return dict(name="footfall_w1.png", uuid=uid("palette"), id="0", internal=True,
                width=48, height=32, uv_width=48, uv_height=32, path="", visible=True,
                render_mode="default", file_format="png",
                source="data:image/png;base64," + base64.b64encode(raw.getvalue()).decode())


def rear_axe(s):
    """Concave neck, dark web, flared fan and a much thinner broken cutting edge."""
    b = s.bone("rear_axe", "maul", (-1, 39.5, 0))
    s.block(b, "tenon", HORN, (-3.34, 39.48, 0), (6.65, 7.04, 3.9))
    s.block(b, "web", IRON, (-4.8, 39.39, 0), (4.57, 7.07, 3.54))
    s.block(b, "fan", HORN, (-6.35, 39.28, 0), (4.26, 9.25, 2.96), (0, 0, 7))
    s.span(b, "upper_return", IRON, (-4.05, 41.85, 0), (-6.43, 45, 0), 2.13, 2.82)
    s.span(b, "lower_return", IRON, (-4.15, 36.9, 0), (-5.66, 32.55, 0), 2.26, 2.83)
    # Vary the rake along the arc. Each tooth shares a shoulder with the next.
    teeth = [
        ((-6.0, 43.42), (-7.45, 45.87), (-8.94, 46.43), 2.55),
        ((-6.9, 42.35), (-9.02, 44.13), (-9.76, 44.10), 2.45),
        ((-7.4, 41.37), (-9.85, 42.04), (-11.22, 42.58), 2.64),
        ((-7.47, 40.0), (-9.95, 40.22), (-10.38, 40.10), 2.54),
        ((-7.36, 38.44), (-9.84, 38.27), (-11.15, 38.51), 2.36),
        ((-7.04, 37.05), (-9.19, 36.32), (-9.81, 35.49), 2.42),
        ((-6.51, 35.58), (-8.51, 34.23), (-9.46, 33.41), 2.48),
        ((-5.87, 34.24), (-7.48, 32.34), (-8.37, 31.55), 2.62),
        ((-5.38, 33.09), (-6.09, 30.71), (-5.61, 29.37), 2.03),
    ]
    for i, (heel, cheek, tip, w) in enumerate(teeth):
        a, mid, end = (np.array([*p, 0.]) for p in (heel, cheek, tip))
        s.span(b, "axe_lobe", IRON, a, mid, w*.98, 2.42, 18*(-1)**i, .55)
        s.span(b, "bevel", IRON, .52*a + .48*mid, .68*mid + .32*end, w*.79, 1.45, 25, .2)
        if i in (0, 2, 4, 6, 7, 8):
            # Set a square on its corner so that the exposed half forms a
            # triangular saw tooth, with a solid shoulder buried in the bevel.
            angle = {0: 141, 2: 163, 4: 174, 6: 204, 7: 215, 8: 239}[i]
            normal = preview.matrix_zyx(0, 0, angle)[:, 0]
            center = end + .23*(end-mid) - 1.64*normal
            s.block(b, "fang", EDGE, center, (2.32, 2.32, .78), (0, 0, angle-45))
    for k in (-1, 1):
        s.talon(b, "blade_ridge",
                [(-5.66, 44.95, 1.06*k), (-7.15, 42.31, 1.56*k),
                 (-7.38, 39.64, 1.63*k), (-6.85, 36.46, 1.59*k),
                 (-5.95, 34.26, 1.48*k), (-4.98, 32.01, k)],
                [(HORN, 1.05, .73), (HORN, 1.47, .71), (HORN, 1.68, .8),
                 (HORN, 1.4, .71), (HORN, .9, .58)])
        s.span(b, "axe_root", IRON, (-2.07, 43.6, 1.9*k),
               (-2.65, 35.53, 1.88*k), 1.28, .87, 0, .32)
        for a, tip, w in [
            ((-5.76, 43.21), (-8.47, 45.43), .73),
            ((-6.06, 41.25), (-10.26, 42.21), .99),
            ((-6.23, 38.66), (-9.93, 38.13), .89),
            ((-6.02, 36.2), (-8.81, 33.98), .92),
            ((-5.02, 34.88), (-6.45, 31.15), .63),
        ]:
            s.span(b, "fluted_iron", IRON, (*a, 1.91*k), (*tip, .91*k), w, .65, k*23)
        s.span(b, "blade_spine", IRON, (-5.99, 44.43, 1.25*k),
               (-6.99, 41.55, 1.87*k), .45, .57)
        s.span(b, "blade_spine", IRON, (-6.96, 41.67, 1.87*k),
               (-6.94, 38.88, 1.89*k), .44, .57)
        s.span(b, "blade_spine", IRON, (-6.96, 39.01, 1.89*k),
               (-5.75, 34.1, 1.69*k), .47, .57)
        s.span(b, "shoulder", HORN, (-2.09, 42.94, 1.72*k), (-4.89, 41.61, 1.76*k),
               1.6, .76, k*18)
        s.span(b, "haunch", HORN, (-2.4, 36.1, 1.72*k), (-5.36, 37.04, 1.74*k),
               1.32, .91, -k*21)


def body(s):
    b = s.bone("maul", "grip", (0, 34.1, 0))
    s.block(b, "haft_eye", HORN, (0, 39.49, 0), (4.02, 10.35, 6.35))
    s.block(b, "yoke", IRON, (0, 39.5, 0), (3.39, 9.37, 7.08))
    s.block(b, "anvil", HORN, (4.22, 39.57, 0), (8, 10.46, 8.65))
    s.block(b, "impact_mass", HIDE, (7.88, 39.68, 0), (6.36, 12.49, 9.81))
    s.block(b, "upper_lip", HORN, (7.51, 45.27, 0), (6.55, 2.06, 9.07), (0, 0, 9))
    s.block(b, "lower_lip", HORN, (7.46, 34.24, 0), (6.25, 2.42, 8.86), (0, 0, -10))
    for k in (-1, 1):
        s.block(b, "cheek", HORN, (7.19, 39.7, k*4.72), (6.64, 10.24, 1.35), (0, -k*6, 0))
        s.block(b, "hide", HIDE, (8.69, 40.31, k*5.34), (4.13, 9.85, .96), (0, -k*4, 0))
        s.span(b, "bridge", IRON, (1.63, 39.59, k*3.82), (5.6, 39.6, k*4.75), 8.65, 1.05)
    f = s.bone("striking_face", b, (10.55, 39.7, 0))
    s.block(f, "red_table", HIDE, (10.55, 39.65, 0), (1.55, 13.73, 9.06))
    s.block(f, "hammer_poll", HORN, (11.1, 39.66, 0), (.76, 12.83, 9.84))
    for i in range(6):
        s.block(f, "scute", HIDE, (11.32, 34.16+i*2.20, 0),
                (.62, 1.97, [7.91, 8.86, 9.73, 9.76, 9.64, 8.63][i]), (0, 0, (-1)**i*4))
    for k in (-1, 1):
        s.block(f, "cheek_guard", HORN, (10.84, 39.73, 5.03*k), (1.24, 12.29, 1.55), (0, k*29, 0))
        for y, angle in [(33.52, -14), (45.84, 14)]:
            s.block(f, "lip", IRON, (10.03, y, k*4.73), (2.7, 2.2, 2.12), (0, 0, angle))
            s.block(f, "rivet", EDGE, (10.45, y, k*5.63), (1.27, 1.3, .9), (0, 0, 45))
        s.block(f, "brow", HORN, (10.29, 39.73 + 6.94*k, 0),
                (2.2, 1.14, 8.97), (0, 0, 8*k))


def armour(s):
    """Tension bands follow the slope of the yoke out to the four corner bosses."""
    b = s.bone("yoke_lashing", "maul", (0, 39.5, 0))
    for k in (-1, 1):
        # The broad saddle and its narrower crossover have different pitches.
        for bottom, top in [(-1.27, 1.24), (1.24, -1.27)]:
            s.span(b, "binding", IRON, (bottom, 34.75, k*3.61),
                   (top, 44.33, k*3.61), .83, .66, 21*k)
            s.span(b, "binding_edge", EDGE, (bottom, 34.82, k*3.95),
                   (top, 44.17, k*3.95), .35, .34)
        s.block(b, "lock", HORN, (0, 39.55, 4.15*k), (1.08, 1.08, .53), (0, 0, 45))
        s.block(b, "stud", EDGE, (0, 39.55, 4.42*k), (.56, .56, .35), (0, 0, 45))
        for sign in (-1, 1):
            start = (-1.86, 39.58+sign*4.56, k*3.47)
            end = (10.13, 39.68+sign*6.26, k*5.17)
            s.span(b, "jaw", HORN, start, end, 1.16, 1.19, sign*k*13)
            s.span(b, "jaw_edge", IRON, (-1.65, start[1], k*3.91),
                   (9.85, end[1], k*5.77), .55, .56, sign*k*22)
            s.span(b, "crossing", IRON, (-1.22, 39.58+sign*4.51, k*3.8),
                   (8.91, 39.68-sign*5.39, k*5.79), .57, .61, k*15)
            s.span(b, "crossing_edge", EDGE, (.36, 39.58+sign*3.01, k*4.43),
                   (6.62, 39.68-sign*3.12, k*5.68), .33, .39, k*21)
        # Overlapping scales angle toward the rear, like the crest above them.
        for x, y, dx, dy, w in [
            (9.4, 45.31, -5.48, 1.12, 1.76), (10.36, 42.64, -4.46, 1.25, 1.61),
            (10.49, 40.35, -4.79, .46, 1.52), (10.25, 37.62, -4.51, -.96, 1.78),
            (9.49, 34.69, -4.46, -1.9, 1.68)
        ]:
            s.span(b, "shingle", HIDE, (x, y, k*5.57), (x+dx, y+dy, k*4.36), w, 1.35, k*27)
            s.span(b, "scale_tooth", HORN, (x-.79, y+.24*dy, k*6.04),
                   (x+dx*.95, y+dy, k*5.06), w*.58, 1.05, k*20)
        for y, dy in [(43.7, 1.68), (40.77, .52), (36.95, -1.33)]:
            s.span(b, "secondary_quill", HORN, (9.57, y, k*5.47),
                   (6.91, y+dy, k*6.55), .92, .92, k*34)


def crown(s):
    b = s.bone("horn_crown", "maul", (0, 44.1, 0))
    s.block(b, "crown_socket", IRON, (0, 44.94, 0), (2.93, 1.31, 3.11), (0, 45, 0))
    s.talon(b, "central_horn",
            [(0, 44.92, 0), (.04, 46.73, 0), (.01, 48.57, 0),
             (-.27, 49.92, 0), (-.82, 51.09, 0)],
            [(HORN, 2.26, 2.17), (HORN, 1.63, 1.59), (HORN, 1.07, .98),
             (HORN, .51, .49)], 26)
    # The long crest rakes back over a second, shorter tine. Keep the cleft open.
    s.talon(b, "swept_horn",
            [(9.74, 45.01, 0), (7.67, 47.66, 0), (5.36, 49.62, 0),
             (3.41, 51.02, 0), (2.11, 51.75, 0), (1.07, 52.11, 0)],
            [(HORN, 3.33, 3.83), (HORN, 2.51, 2.7), (HORN, 1.4, 1.59),
             (HORN, .92, .95), (HORN, .43, .54)], 11, .4)
    for k in (-1, 1):
        s.span(b, "red_seam", HIDE, (9.37, 45.95, 1.85*k),
               (5.35, 49.63, 1.18*k), 1.14, .65, 0, .4)
        s.span(b, "crest_fluke", HORN, (k*.9, 44.97, 0), (k*1.98, 46.37, 0), .66, 1.06, 10)
    s.talon(b, "inner_horn", [(6.87, 45.49, 0), (5.18, 47.73, 0),
                               (3.15, 49.21, 0), (1.45, 49.96, 0)],
            [(HORN, 2.5, 2.66), (IRON, 1.16, 1.42), (HORN, .54, .68)], 8)
    s.talon(b, "beard", [(9.87, 33.52, 0), (7.68, 32.54, 0), (5.65, 31.01, 0),
                         (4.54, 29.6, 0), (3.79, 28.34, 0), (3.16, 27.63, 0)],
            [(HORN, 3.66, 4.69), (HIDE, 2.58, 3.42), (HORN, 1.53, 2.29),
             (HORN, .89, 1.11), (HORN, .47, .61)], -13, .38)


def handle(s):
    b = s.bone("carapace_shaft", "grip", (0, 18.2, 0))
    s.block(b, "shaft", HORN, (0, 26.41, 0), (1.57, 17.85, 1.59), (0, 27, 0))
    s.block(b, "scale_bed", HIDE, (0, 27.86, 0), (1.48, 12.54, 1.5))
    s.block(b, "throat", IRON, (0, 34.13, 0), (2.52, 1.23, 2.74), (0, 24, 0))
    # Leave the lower section smooth for the upper hand. The barbs grow
    # wider as they approach the socket between the axe and the horn.
    for i in range(6):
        y = 19.9 + i*1.69
        w = 1.67 + .054*i
        s.block(b, "overlap", HIDE, (0, y, 0), (w, 1.53, w), (-5, 16, 12))
        s.block(b, "dark_rim", HORN, (0, y+.71, 0), (w+.075, .38, w+.075), (-5, 16, 12))
    for j, (y, w) in enumerate([(29.38, 2.12), (30.84, 2.56), (32.37, 2.97)]):
        s.block(b, "neck_plate", HIDE, (0, y, 0), (w, 1.89, w*.95), (0, 22, 0))
        for k in (-1, 1):
            s.talon(b, "barb", [(k*.72, y-.46, 0), (k*(1.57+j*.24), y+.65, 0),
                                (k*(1.97+j*.28), y+1.56+.09*j, 0)],
                    [(HORN, 1.04, 1.18), (IRON, .52, .62)], k*26, .28)
            s.span(b, "prickle", HORN, (.1, y-.56, .68*k),
                   (-.12, y+1.22, k*(2.06+.29*j)), .88, .86, 23)
    for k in (-1, 1):
        s.span(b, "sternum", HIDE, (-.36, 27.63, k*.92), (-.62, 33.41, k*1.62),
               .99, .8, 41)
    h = s.bone("leather_grip", "grip", GRIP)
    s.block(h, "tang", HORN, (0, 13.7, 0), (1.33, 9.08, 1.33))
    for i in range(8):
        size = 1.43 + .055*abs(i-3.5)
        s.block(h, "wound_leather", WRAP, (0, 10.21+i, 0),
                (size, .88, size), (4, 7, -14))
    for y in [9.27, 18.07]:
        s.block(h, "ferrule", IRON, (0, y, 0), (3.25, 1.14, 2.8), (0, 18, 0))
        s.block(h, "boss", HORN, (0, y+.55, 0), (2.62, .68, 2.45), (0, 16, 0))
        s.block(h, "ring", EDGE, (0, y-.25, 0), (3.32, .32, 2.94), (0, 18, 0))
    g = s.bone("hook_guard", h, (0, 9.27, 0))
    s.talon(g, "knuckle_bow", [(1.12, 18.18, 0), (2.76, 16.41, 0),
                                (3.56, 14.18, 0), (3.36, 12.05, 0),
                                (2.12, 10.01, 0), (1.14, 9.13, 0)],
            [(HORN, 1.28, 1.73), (HORN, 1.33, 1.65), (HORN, 1.48, 1.66),
             (HORN, 1.46, 1.73), (HORN, 1.47, 1.78)], 10)
    s.talon(g, "hook", [(2.77, 11.02, 0), (1.95, 8.42, 0), (2.34, 6.53, 0)],
            [(HORN, 1.21, 1.23), (HORN, .63, .76)])
    s.talon(g, "catch", [(2.41, 16.95, 0), (1.82, 18.92, 0), (2.15, 20.71, 0)],
            [(HORN, 1.05, 1.21), (HORN, .45, .63)], -16, .23)
    for k in (-1, 1):
        s.talon(g, "guard_ridge", [(1.91, 17.66, k*.72), (3.47, 14.52, k*.83),
                                   (3.44, 12.39, k*.84), (2.07, 9.93, k*.77)],
                [(IRON, .46, .46), (IRON, .61, .55), (IRON, .38, .45)], k*21, .19)
    p = s.bone("pommel", h, (0, 9.29, 0))
    s.talon(p, "counterpoint", [(0, 9.33, 0), (0, 7.06, 0), (0, 5.22, 0),
                                 (0, 3.32, 0), (0, 1.41, 0), (0, .18, 0)],
            [(HORN, 2.39, 2.01), (IRON, 1.52, 1.48), (HORN, 1.18, 1.19),
             (HORN, .81, .78), (HORN, .41, .48)], 24)
    for dx, dz in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
        s.talon(p, "pommel_fang", [(.73*dx, 8.37, .73*dz), (1.25*dx, 6.95, 1.25*dz),
                                   (1.68*dx, 5.61, 1.68*dz)],
                [(HORN, 1.07, 1.02), (IRON, .58, .55)], 28, .25)



def quill(s, parent, name, foot, ray, reach, stub, girth, roll, side=False):
    """One dark socket and a rigid, stepped ivory spike sunk behind it.

    'foot' lies on the shell. At full reach the wide end is still seated
    one unit below it. The bind pose stores the entire translation inside.
    """
    d = np.array(ray) / np.linalg.norm(ray)
    p = np.array(foot)
    stem = s.bone(name, parent, p)
    s.travel[stem] = reach * d
    depth = stub + reach
    if side:
        s.span(parent, "black_quill", HORN, p - 1.28*d, p + 1.17*d,
               girth*1.2, girth*1.12, roll+10)
    else:
        s.span(parent, "follicle", HORN, p - .77*d, p + .78*d,
               girth*1.14, girth*1.09, roll+10)
    # A long shoulder and successively shorter facets give square tapered ends.
    for label, lo, hi, factor in [
        ("root", -1.18, .34*depth, 1.), ("lance", .31*depth, .64*depth, .76),
        ("spur", .60*depth, .84*depth, .49), ("tip", .81*depth, depth, .241)
    ]:
        s.span(stem, label, IVORY, p + d*(lo-reach), p + d*(hi-reach),
               factor*girth, factor*girth*.94, roll)


def eruption(s):
    f = s.bone("impact_quills", "maul", (11.4, 39.7, 0))
    # Heights descend from the brow. Offsets follow the flared corners of
    # the face. Unequal lengths break up the edge even in strict broadside.
    rows = [
        (45.15, [-3.38, -1.12, 1.13, 3.35], [5.3, 4.2, 6.38, 4.92]),
        (42.98, [-4.27, -2.13, 0, 2.13, 4.27], [4.26, 5.77, 4.91, 6.01, 4.77]),
        (40.76, [-3.43, -1.14, 1.14, 3.43], [6.15, 4.48, 5.28, 3.91]),
        (38.54, [-4.26, -2.15, 0, 2.15, 4.26], [4.6, 5.5, 6.46, 4.33, 5.95]),
        (36.32, [-3.06, 0, 3.06], [5.85, 4.19, 5.49]),
        (34.15, [-2.64, 0, 2.64], [4.35, 6.04, 5.1]),
    ]
    tilt = [.13, -.14, .04, -.095, .01, -.056, .09]
    reveal = [1.72, 2.54, 1.39, 2.03, 2.31, 1.86, 2.59, 1.38, 1.81]
    rolls = [-29, 14, 38, -8, 27, -17, 41]
    i = 0
    for row, (y, zs, lengths) in enumerate(rows):
        for j, (z, length) in enumerate(zip(zs, lengths)):
            dy = (y-39.7)*.1 + tilt[i % 7]
            dz = z*.12 + .75*tilt[(i+2) % 7]
            width = 1.68 + tilt[(i+4) % 7] + (.18 if row >= 4 else 0)
            quill(s, f, f"impact_{row+1}_{j+1}", (11.48, y + tilt[i % 7]*2.4, z), (1, dy, dz),
                  length, reveal[i % 9], width, rolls[i % 7])
            i += 1
    # Crown spines rake toward the shaft. The lower pair fan under the chin.
    flanks = [
        ((5.08, 44.69, 4.53), (-.79, .97, .67), 5.96, .72, 1.91, 16),
        ((7.49, 45.65, 4.47), (-.46, 1, .72), 6.38, .47, 2.03, -21),
        ((9.29, 43.89, 5.37), (.22, .83, 1), 4.54, .69, 1.83, 32),
        ((6.88, 41.45, 5.39), (-.66, .36, 1), 5.13, .68, 2.05, -14),
        ((7.64, 38.12, 5.58), (-.56, -.48, 1), 4.75, .73, 1.99, 23),
        ((7.7, 35.09, 4.69), (-.57, -1.2, .77), 6.18, .54, 2.02, -34),
    ]
    for k, side in [(-1, "north"), (1, "south")]:
        b = s.bone("flank_" + side, "maul", (7, 40, 5*k))
        for n, ((x, y, z), (dx, dy, dz), length, stub, w, roll) in enumerate(flanks):
            quill(s, b, f"crown_{side}_{n+1}", (x, y, z*k), (dx, dy, dz*k),
                  length - (.29 if k < 0 else 0), stub, w, k*roll, side=True)


def poses(s):
    """Both poses are selectable at t=0. The third clip is a two-key scrub."""
    result = []
    for name, start, end, duration in [(IDLE, 0, 0, 1.), (FULL, 1, 1, 1.),
                                       ("spike_eruption", 0, 1, .2)]:
        tracks = {}
        for bone, displacement in s.travel.items():
            keys = []
            for t, weight in [(0., start), (duration, end)]:
                xyz = dict(zip("xyz", map(str, vector(displacement * weight))))
                keys.append(dict(channel="position", data_points=[xyz], time=t,
                                 uuid=uid(f"{name}_{bone}_{t}"), interpolation="linear"))
            tracks[uid(bone)] = dict(name=bone, type="bone", keyframes=keys)
        result.append(dict(name=name, uuid=uid(name), loop="loop" if start == end else "hold",
                           snapping=10, length=duration, override=False, animators=tracks))
    return result


def save(s, animations):
    bb = dict(meta=dict(format_version="5.0", model_format="free", box_uv=False),
              name="Obliteration's Footfall | W1", model_identifier="nergigante_hammer_w1",
              resolution=dict(width=48, height=32), groups=s.groups, elements=s.cubes,
              outliner=s.tree, animations=animations, textures=[palette()])
    MODEL.parent.mkdir(exist_ok=True)
    MODEL.write_text(json.dumps(bb, separators=(",", ":")) + "\n", encoding="utf-8")
    return preview.BBScene(MODEL)


def build():
    s = Sculpt()
    body(s)
    rear_axe(s)
    armour(s)
    crown(s)
    handle(s)
    eruption(s)
    return save(s, poses(s))


def lettering(size, face="bold"):
    fonts = Path("/System/Library/Fonts")
    title = face == "title"
    candidates = [
        (fonts / "Supplemental/Georgia.ttf", 0) if title else
        (fonts / "Avenir Next.ttc", 2 if face == "medium" else 0),
        ("DejaVuSerif.ttf" if title else "DejaVuSans-Bold.ttf", 0)
    ]
    for path, index in candidates:
        try:
            return ImageFont.truetype(str(path), size, index=index)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def make_sheet(scene):
    """Render the saved geometry, with one orthographic frame per pose pair."""
    from copy import copy

    def portion(keep):
        # Restrict inspection renders to existing subtrees. No posed geometry is rebuilt.
        part = copy(scene)
        root = scene.bb["outliner"][0]
        nodes = [n for n in root["children"] if scene.groups[n["uuid"]]["name"] in keep]
        part.bb = dict(scene.bb, outliner=[dict(root, children=nodes)])
        return part

    poses = [scene.collect_quads(name) for name in (IDLE, FULL)]
    head = portion({"maul"})
    heads = [head.collect_quads(name) for name in (IDLE, FULL)]
    shaft = portion({"carapace_shaft", "leather_grip"}).collect_quads()
    guard = portion({"leather_grip"}).collect_quads()

    ink, text, muted = "#1c202b", "#fff2d9", "#bfc6ce"
    slate = (134, 146, 159)
    w, gap, pad = 784, 8, 40
    wide = w*4 + 3*gap
    header, label = 194, 76
    tall, detail, strip = 1230, 796, 466
    second = header + label + tall + gap
    third = second + label + detail + gap
    page = Image.new("RGB", (wide+2*pad, third+label+strip+pad), ink)
    pen = ImageDraw.Draw(page)
    pen.text((pad, 31), "32    /    NERGIGANTE     •     HAMMER", font=lettering(29), fill=muted, anchor="lt")
    pen.text((pad-3, 84), "Obliteration’s Footfall", font=lettering(85, "title"), fill=text, anchor="lt")
    right = pad + wide
    pen.text((right, 42), "W1    /    SCULPTED SILHOUETTE", font=lettering(38), fill=text, anchor="rt")
    for i, swatch in enumerate(PALETTE):
        x = right - 6*91 + i*91
        pen.rectangle((x, 115, x+82, 149), swatch, outline=muted, width=1)
    pen.line((pad, header-2, right, header-2), fill="#464c59", width=2)

    def panel(index, col, top, title, sub, view, shot, frame, height,
              margin=1.07, width=w, turn=False):
        left = int(pad + col*(w+gap))
        width = int(width)
        pen.text((left+12, top+label//2), f"{index:02}", font=lettering(27), fill="#d29180", anchor="lm")
        pen.text((left+66, top+label//2), title, font=lettering(29), fill=text, anchor="lm")
        pen.text((left+width-29, top+label//2), sub, font=lettering(25, "medium"), fill=muted, anchor="rm")
        # Twice the output resolution keeps angled cube edges clean in the PNG.
        size = (height, width) if turn else (width, height)
        spec = dict(view=view, res=[2*n for n in size], ortho=True, margin=margin)
        picture = preview.rasterize_scene(scene, *shot, spec, bg_rgb=slate, fixed_pts=frame)
        picture = picture.resize(size, Image.Resampling.LANCZOS)
        if turn:
            picture = picture.transpose(Image.Transpose.ROTATE_90)
        page.paste(picture, (left, top+label))

    full_frame = np.vstack([points for _, points in poses])
    head_frame = np.vstack([points for _, points in heads])
    for i, state in enumerate(["UNCHARGED", "POWER CHARGE LV3"]):
        panel(1+i, i, header, "BROADSIDE   +Z", state, "south", poses[i], full_frame, tall, 1.085)
        panel(3+i, 2+i, header, "THREE-QUARTER", state, [.83, .34, 1], poses[i], full_frame, tall, 1.085)
        panel(5+i, i, second, "STRIKING FACE   +X", state, "east", heads[i], head_frame, detail)
    panel(7, 2, second, "REVERSE   −Z", "AXE PROFILE", "north", heads[0], heads[0][1], detail)
    panel(8, 3, second, "REAR THREE-QUARTER", "BLADE EDGE", [-1.25, .41, -.84],
          heads[0], heads[0][1], detail)
    panel(9, 0, third, "CARAPACE SHAFT", "TWO-HAND GRIP", "south", shaft, shaft[1],
          strip, 1.06, 2.5*(w+gap)-gap, True)
    panel(10, 2.5, third, "HOOKED GUARD", "POMMEL", [.39, -.27, 1], guard, guard[1],
          strip, 1.07, 1.5*(w+gap)-gap, True)
    SHEET.parent.mkdir(exist_ok=True)
    page.save(SHEET)
    print(f"{SHEET.name}  {page.width} x {page.height}")


if __name__ == "__main__":
    scene = build()
    print(f"{MODEL.name}  {len(scene.elements)} cubes, {len(scene.groups)} bones")
    for clip in (IDLE, FULL):
        _, points = scene.collect_quads(clip)
        print(clip, "XYZ (BB)", vector(np.ptp(points, axis=0)))
    make_sheet(scene)
