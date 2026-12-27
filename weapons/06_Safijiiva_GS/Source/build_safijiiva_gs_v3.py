#!/usr/bin/env python3
"""Safi's Shatterblade | Run python3 Source/build_safijiiva_gs_v3.py --stage w1 or --stage w2

Author in the reference broadside (+X towards the hook, +Y dorsal, +Z near).
The BB origin is the centre of the two-handed grip. Edit mode is open.
The single W1 pose track measures the slide from closed to open in one second.
"""
import argparse
import base64
import io
import json
import math
import os
from pathlib import Path
import sys
import uuid

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "_inputs"))
try:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
except ModuleNotFoundError:
    python = Path.home() / ".cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3"
    if __name__ == "__main__" and python.exists() and not python.samefile(sys.executable):
        os.execv(str(python), [str(python), "-B", *sys.argv])
    raise

import preview_bbmodel_fast as fast

MODEL = ROOT / "Model/Safijiiva_GS_W1.bbmodel"
SHEET = ROOT / "Preview/w1_clay_sheet.png"
POSE = "w1_dormant_to_awakened"
GRIP = np.array([9.025, 0, 0])
RED, BLACK, BONE, GOLD, VEIN, HIDE = range(6)
CLAY = [
    ("blood_crimson", "#6e181d"), ("obsidian", "#1b1920"),
    ("bronze_chitin", "#5a2a24"), ("iris", "#e5b334"),
    ("marrow", "#8a2868"), ("charred_leather", "#261c1d"),
]


def uid(s):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "safi/shatterblade/v3/" + s))


def vec(p):
    return np.round(p, 6).tolist()


def swatch(i, name, color):
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), color).save(buf, "PNG")
    return dict(name=name + ".png", uuid=uid(name), id=str(i), mode="bitmap",
                path="", internal=True, width=8, height=8, uv_width=8, uv_height=8,
                render_mode="default", visible=True, file_format="png",
                source="data:image/png;base64," + base64.b64encode(buf.getvalue()).decode())


class Sculpt:
    def __init__(self):
        self.nodes = {}
        self.groups = []
        self.parts = []
        self.slides = {}
        self.root = self.group("shatterblade", -GRIP, None)

    def group(self, name, pivot, parent, stroke=None):
        delta = np.array(stroke) if stroke is not None else 0
        self.groups.append(dict(name=name, uuid=uid(name), origin=vec(GRIP + pivot + delta),
                                rotation=[0, 0, 0], isOpen=False, visibility=True, export=True))
        node = dict(uuid=uid(name), children=[], isOpen=False)
        self.nodes[name] = node
        if parent:
            self.nodes[parent]["children"].append(node)
        if stroke is not None:
            self.slides[name] = delta
        return name

    def box(self, g, label, mat, p, size, turn=0, roll=0, bank=0):
        """Bank and roll are local relief angles before the broadside turn."""
        c = GRIP + p + self.slides.get(g, 0)
        h = np.asarray(size) / 2
        children = self.nodes[g]["children"]
        name = f"{g}_{label}_{len(children):02d}"
        k = uid(name)
        children.append(k)
        self.parts.append({"name": name, "uuid": k, "type": "cube",
                           "from": vec(c - h), "to": vec(c + h), "origin": vec(c),
                           "rotation": vec([roll, bank, turn]), "autouv": 0, "box_uv": False,
                           "shade": True, "faces": {f: dict(uv=[1, 1, 7, 7], texture=mat)
                                                     for f in fast.FACES}})

    def span(self, g, label, mat, a, b, width, depth, z=0, lap=.66, roll=0, bank=0):
        """Extend half the joint allowance past each end of the axis."""
        d = np.subtract(b, a)
        xy = np.add(a, b) * .5
        self.box(g, label, mat, (*xy, z), (np.linalg.norm(d) + lap, width, depth),
                 math.degrees(math.atan2(d[1], d[0])), roll, bank)

    def arc(self, g, label, mat, path, widths, depths, z=0, lap=.68):
        for a, b, w, d in zip(path, path[1:], widths, depths):
            self.span(g, label, mat, a, b, w, d, z, lap)

    def export(self):
        # Same blocks and pivots in both poses. Only the two banks and lids translate.
        tracks = {}
        for g, shift in self.slides.items():
            keys = []
            for t in (0, .25, .5, .75, 1):
                pos = vec(shift * (t*t*(3 - 2*t) - 1))
                keys.append(dict(channel="position", uuid=uid(f"{g}/{t}"), time=t,
                                 interpolation="linear",
                                 data_points=[dict(zip("xyz", map(str, pos)))]))
            tracks[uid(g)] = dict(name=g, type="bone", keyframes=keys)
        pose = dict(name=POSE, uuid=uid(POSE), loop="hold", length=1, snapping=4, animators=tracks)
        bb = dict(meta=dict(format_version="5.0", model_format="free", box_uv=False),
                  name=MODEL.stem, model_identifier="safijiiva_gs_w1", resolution=dict(width=8, height=8),
                  elements=self.parts, groups=self.groups, outliner=[self.nodes[self.root]],
                  textures=[swatch(i, *pair) for i, pair in enumerate(CLAY)], animations=[pose])
        MODEL.parent.mkdir(exist_ok=True)
        MODEL.write_text(json.dumps(bb, indent=1) + "\n", encoding="utf-8")


def blade(m):
    g = m.group("bone_keel", (0, 0, 0), m.root)
    # Trace the deepening belly separately from the flatter dorsal line.
    # Two nested shoulders leave a progressively thinner bronze cutting lip.
    edge = [(4.3, -2.85), (7.8, -4.38), (11, -4.92), (17.5, -7.05),
            (22.5, -8.49), (26, -8.86), (28.7, -8.58), (31, -7.76),
            (33.16, -6.28), (35.28, -3.91), (37.25, -.45), (39.5, 4.83), (41.94, 9.54)]
    m.arc(g, "cut", BONE, edge, [1.32, 1.5, 1.62, 1.68, 1.78, 1.72, 1.62, 1.5, 1.42, 1.33, 1.05, .72],
          [1, .91, .85, .8, .78, .76, .74, .72, .7, .68, .6, .52])
    m.arc(g, "bevel", BONE, [(4, -2), (10, -3.46), (17, -5.66), (22.3, -7.1), (26.6, -7.56),
          (29.86, -6.97), (32.4, -5.36), (34.45, -3), (36.2, .13), (38.7, 5.29), (41.42, 9.25)],
          [2.3, 3.3, 3.55, 3.66, 3.47, 3.49, 3.03, 2.62, 2.08, 1.06],
          [1.68, 1.59, 1.53, 1.47, 1.4, 1.36, 1.25, 1.12, .95, .78])
    # Solid backbone under both faces. The tip turns more tightly than the heel.
    for a, b, w, d in [
        ((0, 0), (7.45, -.3), 5.3, 3.22), ((5.6, -.4), (12.5, -1.13), 5.98, 2.41),
        ((10, -1.05), (18.9, -2.2), 6.64, 2.25), ((16.7, -2.06), (24.6, -2.65), 7.84, 2.14),
        ((22.8, -2.52), (29.1, -2.14), 8.65, 2.04), ((27.1, -2.48), (32.6, -.64), 7.71, 1.94),
        ((30.9, -1.58), (35.4, 2.58), 5.77, 1.84), ((34, 1.59), (38.62, 6.25), 3.57, 1.53),
        ((37.4, 5.3), (40.84, 8.57), 1.94, 1.24), ((39.9, 7.7), (42.06, 9.87), 1.04, .93),
        ((40.75, 8.89), (42.52, 10.19), .76, .69), ((41.56, 9.62), (43.03, 10.49), .4, .48)]:
        m.span(g, "backbone", RED, a, b, w, d)
    m.span(g, "talon", BONE, (40.46, 6.68), (42.72, 10.18), .52, .49)
    m.span(g, "return", BONE, (36.92, -.95), (39.25, 2.91), 1.04, .95)
    m.span(g, "spur", BONE, (38.21, 1.46), (39.95, 3.82), .49, .53)
    # Single downward fang above the short horn.
    m.span(g, "heel", BONE, (6.39, -2.8), (7.32, -4.71), 1.52, 1.47)
    m.span(g, "heel_tip", BONE, (7.25, -4.09), (6.85, -5.57), .63, .87)
    m.arc(g, "crown", RED, [(2, 1.55), (9, 1.43), (20.5, 1.17), (26, 1.37), (30, 1.97),
          (34.02, 3.52), (38.15, 6.49), (41.25, 9.06)],
          [1.95, 1.75, 1.66, 1.51, 1.5, 1.37, .91], [3.4, 3.05, 2.85, 2.66, 2.26, 1.81, 1.22])


# Stations through the soft tissue of the flank. The last two lie up the claw.
SEAM = [(4.6, -.07), (8, -.64), (11.6, -1.33), (15.2, -1.96), (19, -2.47),
        (22.8, -2.89), (26.4, -2.95), (29.9, -2.13), (32.92, -.18), (35.46, 2.53), (37.66, 5.38)]


# One row per seam segment, heel to tip. Distances in BB, last column in degrees.
#     height   relief   travel   interlock   covert offset   rake
SCUTES = [
    (2.70, 1.96, .61,    0,     0,  0),
    (3.00, 1.84, .86,  .21,  -.55, 21),
    (3.25, 1.79, .82, -.21,  -.73, 16),
    (3.60, 1.76, 1.0,  .24,  -.52, 25),
    (4.02, 1.78, .89, -.22,  -.37, 22),
    (4.30, 1.81, .96,  .19,  -.53, 16),
    (4.12, 1.75, .90, -.18,  -.48, 11),
    (3.72, 1.66, .95,  .22,  -.37, 21),
    (2.84, 1.47, .91, -.02,  -.35, 24),
    (1.86, 1.24, .59,    0,     0,  0),
]


def carapace(m):
    g = m.group("living_core", (4.6, 0, 0), m.root)
    m.arc(g, "vein", VEIN, SEAM, [1.76, 2.15, 2.33, 2.45, 2.63, 2.71, 2.59, 2.32, 1.94, 1.4],
          [3.49, 3.16, 3.08, 3.05, 3.02, 2.97, 2.9, 2.82, 2.51, 2.12])
    for s, face in [(1, "near"), (-1, "far")]:
        parent = m.group("mantle_" + face, (4, 0, s), m.root)
        for i, (a, b) in enumerate(zip(SEAM, SEAM[1:])):
            u = np.subtract(b, a)
            length = np.linalg.norm(u)
            u = u / length
            n = np.array([-u[1], u[0]])
            r = math.degrees(math.atan2(u[1], u[0]))
            mid = np.add(a, b) / 2
            # The upper and lower scutes key into one another along a broken seam.
            height, relief, travel, bite, offset, rake = SCUTES[i]

            for j, row in [(1, "dorsal"), (-1, "ventral")]:
                stroke = (0, j*travel, s*.13)
                group = m.group(f"{row}_{face}_{i+1:02d}", (*mid, s*relief), parent, stroke)

                def scale(label, x, y, z, length_bb, w, d, angle, roll, bank):
                    p = mid + u*x + n*y
                    m.box(group, label, RED, (*p, s*z), (length_bb, w, d), r+angle, s*roll, s*bank)

                h = height * (1 if j == 1 else .84)
                z = relief + (.09 if j == 1 else -.03)
                scale("root", 0, j*(h*.42-.12)+bite, z-.37, length+.92, h*.8+.13, 1.46,
                      -j*4, -j*9, -6)
                scale("shield", -.15*j, j*h*.43+bite, z, length+.04, h*.69, 1.33,
                      -j*(28 if i < 6 else 24), -j*20, -16)
                scale("barb", length*(.25 if j > 0 else .43), j*(h*.136-.03)+bite,
                      z+.24, length*(.88 if j > 0 else .83), h*.36, 1.13,
                      -j*(36 if j > 0 else 32), j*22, -16)
                if j == 1 and i in (1, 3, 5, 7):
                    scale("fang", length*.35, -.15+bite, z+.145, 1.67, .73, 1.03, -51, 16, -12)
                if rake:
                    scale("covert", offset, j*h*.67, z+.08, length*.95, h*.49, 1.28,
                          -j*rake, -j*31, -12)
        for a, b, w, d, z in [
            ((33.3, 1.54), (36.9, 4.23), 1.9, 1.02, 1.05),
            ((35.3, 2.46), (38.52, 5.67), 1.86, .98, .87),
            ((37.35, 5.08), (40.41, 7.9), 1.26, .76, .71),
            ((39.63, 7.46), (41.59, 9.23), .8, .68, .46)]:
            m.span(parent, "hook_scale", RED, a, b, w, d, s*z, roll=-s*11, bank=s*7)


def dorsal(m):
    g = m.group("sawback", (4, 1.7, 0), m.root)
    # Taller root teeth give way to short raked ones climbing the hook.
    for i, (x, y, h, sweep, w) in enumerate([
        (4.24, 2.4, 2.9, 2.54, 1.86), (6.62, 2.3, 1.4, 1.39, 1.1),
        (8.23, 2.19, 2.33, 1.11, 1.36), (10.65, 2.13, 4.28, 3.26, 1.96),
        (13.53, 2.05, 2.55, 2.12, 1.57), (15.82, 1.98, 2.08, 1.89, 1.28),
        (17.83, 1.95, 1.45, 1.2, 1.19), (20.05, 1.93, 2.22, 2.08, 1.45),
        (22.22, 2.02, 1.46, 1.29, 1.16), (24.59, 2.07, 1.84, 1.44, 1.29),
        (26.48, 2.25, 1.59, 1.18, 1.08), (28.45, 2.55, 1.76, 1.36, 1.14),
        (30.14, 2.94, 1.49, 1.02, .99), (31.94, 3.64, 1.06, 1, .85),
        (33.59, 4.36, .96, 1, .79)]):
        # A continuous sloping back and a stepped, scooped leading edge.
        # Offset each smaller cutting facet toward one side of the root.
        heel = np.array([x-w*.62, y-.83])
        tip = np.array([x+sweep*.89, y+h])
        axis = tip-heel
        normal = np.array([axis[1], -axis[0]])/np.linalg.norm(axis)

        def facet(label, start, end, width, thickness, bias):
            a = heel + axis*start + normal*(width*.48+bias)
            b = heel + axis*end + normal*width*.48
            m.span(g, label, BLACK, a, b, width, thickness, lap=.59)

        facet("root", -.04, .51, w*1.07, w*1.25, .11)
        if h > 1.9:
            facet("knuckle", .12, .69, w*.8, w*.88, .06)
        facet("tooth", .27, .83, max(.56, w*.55), w*.68, -.06)
        facet("point", .44, .98, max(.39, w*.26), max(.42, w*.32), -.04)
        if i < 6:
            m.box(g, "socket", RED, (x+.04, y-.68, 0), (w*1.34, 1.38, 2.85-i*.04), 21)
    for x, y, rake in [(14.81, 2.05, 1.14), (23.21, 2.03, 1.13)]:
        m.span(g, "milk_tooth", BLACK, (x-.57, y-.72), (x+rake*.49, y+.59), .78, 1.24)
        m.span(g, "apex", BLACK, (x-.38, y-.16), (x+rake, y+1.16), .42, .54)


def guard(m):
    g = m.group("crossguard", (0, 0, 0), m.root)
    m.box(g, "heart", BONE, (-.22, 0, 0), (4.28, 6.7, 4.75))
    m.box(g, "mantle", RED, (1.13, 0, 0), (4.7, 6.15, 5.25), -14)
    m.box(g, "throat", BLACK, (-1.95, 0, 0), (1.84, 3.83, 3.68))
    # Two tapering horn axes. The lower horn curls in sooner under the ricasso.
    for j, name, path in [
        (1, "sunward", [(-.54, 1.57), (-2.05, 3.61), (-2.48, 5.55), (-1.67, 7.24),
                        (.15, 8.47), (2.38, 9.32), (4.86, 9.55), (7.18, 9.14), (9.14, 8.42)]),
        (-1, "earthward", [(-.8, -1.65), (-2.21, -3.55), (-2.44, -5.33), (-1.71, -6.91),
                          (-.33, -8.13), (1.52, -8.6), (3.17, -8.49), (4.93, -8.09), (6.69, -7.64)])]:
        horn = m.group(name + "_horn", (*path[0], 0), g)
        m.arc(horn, "tusk", BLACK, path, [3.36, 3.21, 3, 2.74, 2.35, 1.9, 1.41, .89],
              [4.33, 3.97, 3.65, 3.16, 2.53, 2.11, 1.55, 1.03], lap=.73)
        m.span(horn, "spur", BLACK, (-2, 4.26*j), (-4.17, 5.51*j), 1.36, 2.13)
        m.span(horn, "spur_tip", BLACK, (-3.83, 5.1*j), (-4.86, 6.9*j), .67, 1.02)
        m.span(horn, "blade", BLACK, path[4], path[6], 1.43, 2.11)
        m.span(horn, "hook", BLACK, path[8], (10.56, 7.5) if j > 0 else (8.02, -6.96), .46, .58)
        for s in [-1, 1]:
            m.span(horn, "cuff", RED, (.13, 1.63*j), (-1.68, 4.94*j), 2.15, 1.62, 2*s,
                   roll=j*s*14, bank=s*9)
            m.span(horn, "socket", BONE, (-1.61, 3.55*j), (-1.93, 5.84*j), 1.57, 1.58, 1.97*s,
                   roll=-s*j*13, bank=s*11)
            m.span(horn, "flute", BLACK, (-1.91, 5.72*j), (-.3, 7.65*j), 1.48, 1.14, 1.6*s,
                   roll=s*j*13, bank=s*9)
            m.span(horn, "ridge", BLACK, (-.49, 7.79*j), (2.47, 9.02 if j > 0 else -8.28), 1.34, 1.08, 1.24*s,
                   roll=-s*j*17, bank=s*8)


def orbit(m):
    g = m.group("orbit", (2.15, 0, 0), m.root)
    m.box(g, "bowl", BLACK, (2.21, 0, 0), (7.05, 4.79, 5.29), -8)
    m.box(g, "bridge", RED, (2.71, 0, 0), (5.28, 6.26, 4.48), 14)
    for s, face in [(1, "near"), (-1, "far")]:
        socket = m.group("eye_" + face, (2.26, 0, 2.57*s), g)

        def lidpiece(group, label, mat, x, y, z, length_bb, w, d, angle=0, roll=0, bank=0):
            m.box(group, label, mat, (x, y, s*z), (length_bb, w, d), angle, s*roll, s*bank)

        # Tilted iris with a vertical slit pupil set behind the corner plates.
        lidpiece(socket, "iris", GOLD, 2.26, 0, 2.59, 5.04, 2.38, .76, -9)
        lidpiece(socket, "iris_crown", GOLD, 2.26, 0, 2.62, 3.67, 3.29, .78, -9)
        lidpiece(socket, "iris_rim", GOLD, 2.26, 0, 2.62, 1.86, 3.96, .86, -9)
        lidpiece(socket, "slit", BLACK, 2.34, 0, 2.92, .4, 3.98, .66, 7)
        lidpiece(socket, "pupil", BLACK, 2.34, 0, 2.94, .78, 2.37, .68, 7)
        lidpiece(socket, "pupil_mid", BLACK, 2.34, 0, 2.96, 1.12, 1.37, .69, 7)
        # Paired shutter plates meet below the hood when shut.
        for j, rim in [(1, "upper"), (-1, "lower")]:
            lid = m.group(f"{rim}_lid_{face}", (2.25, 2.8*j, 3.3*s), socket,
                          (0, j*1.96, s*.06))
            lidpiece(lid, "shutter", RED, 2.25+.155*j, 1.03*j, 3.07+.1*j, 5.83, 2.44, .94, -9, -6*j)
            lidpiece(lid, "lash", BLACK, 2.27, .095*j, 3.56+.05*j, 4.97, .51, .62, -9)
            lidpiece(lid, "rim", BONE, 2.25, .56*j, 3.56, 4.61, .69, .77, -9, -15*j)
            lidpiece(lid, "hood", RED, 1.9, 1.24*j, 3.21, 3.87, 1.67, 1.15, -9-j*10, -19*j, -10)
            lidpiece(socket, "tear", BLACK, .32+.16*j, 1.42*j+.31, 3.08, 3.76, 1.13, 1.33, -9+j*41, -j*12, -11)
            lidpiece(socket, "corner", BLACK, 4.24+.2*j, 1.31*j-.32, 3.06, 3.41, 1.15, 1.28, -9-j*35, -j*14, 9)
            lidpiece(socket, "brow", RED, -.44, 2.5*j, 3.27, 3.78, 1.75, 1.56, j*49, -j*13, -11)
            if j > 0:
                lidpiece(socket, "crest", RED, 1.21, 3.49, 3.38, 3.48, 1.17, 1.2, 4, -26, 11)
            lidpiece(socket, "canthus", RED, -.63, 1.41*j+.32, 3.52, 2.83, 1.04, 1.39, j*61-9, -j*19, -14)
            lidpiece(socket, "brow_tip", RED, 1.44, 3.89*j, 2.82, 3.37, 1.42, 1.45, j*14, -j*21, 13)
            lidpiece(socket, "cheek", RED, 4.96, 2.64*j-.35, 2.96, 4.06, 1.96, 1.57, -j*28, -j*16, 16)
            lidpiece(socket, "cheek_tip", RED, 5.56, 1.94*j-.38, 2.86, 3.48, 1.35, 1.38, -j*22, -j*23, 13)


def hilt(m):
    g = m.group("grip", (-9.025, 0, 0), m.root)
    m.box(g, "tang", BONE, (-8.91, 0, 0), (13.58, 1.77, 1.79))
    for i, x in enumerate([-14.04, -12.9, -11.75, -10.61, -9.47, -8.33, -7.2, -6.07, -4.94, -3.81]):
        w = 1.9 + (i-3)**2*.013
        m.box(g, "binding", HIDE, (x, 0, 0), (.97, w, w+.05), -14, 0, 5)
    for x, r in [(-14.86, 2.32), (-3.19, 2.48)]:
        m.box(g, "ferrule", BONE, (x, 0, 0), (.89, r, r+.04))
        m.box(g, "lip", RED, (x+(.48 if x < -8 else -.48), 0, 0), (.45, r-.29, r-.23))
    p = m.group("pommel", (-15.13, 0, 0), g)
    m.box(p, "weight", RED, (-16.23, 0, 0), (2.65, 3.19, 3.04))
    m.box(p, "heel", BONE, (-17.28, 0, 0), (2.09, 2.46, 2.86), -13)
    for j in [-1, 1]:
        m.arc(p, "claw", BLACK, [(-15.74, .81*j), (-16.67, 2.02*j), (-18.02, 2.7*j),
                              (-19.35, 2.54*j), (-20.46, 1.17*j)],
              [1.74, 1.44, 1.11, .56], [2.51, 1.76, 1.09, .62])
        for s in [-1, 1]:
            m.span(p, "scale", RED, (-15.36, .36*j), (-17.19, 1.67*j), 1.23, 1.16, s*1.25,
                   roll=j*s*13, bank=s*6)
    m.span(p, "fang", BONE, (-16.51, 0), (-18.15, 0), 1.47, 1.9)
    m.span(p, "point", BLACK, (-17.99, 0), (-19.42, 0), .72, 1.04)


def sculpt():
    m = Sculpt()
    blade(m)
    carapace(m)
    dorsal(m)
    guard(m)
    orbit(m)
    hilt(m)
    return m


def orient(yaw=0, elevation=0, roll=0):
    return fast.matrix_zyx(elevation, 0, roll) @ fast.matrix_zyx(0, -yaw, 0)


def face_pass(quads, points, shot, frame):
    """Use the same fast rasterizer for a visible-face index pass (preview only)."""
    from types import SimpleNamespace
    # A pixel per face. Encode two base-64 digits with enough headroom for
    # fast.rasterize_scene's 1.12 unlit multiplier on this temporary ID pass.
    ids = np.arange(4096)
    lookup = np.zeros((64, 64, 4), np.uint8)
    lookup.reshape(-1, 4)[:] = np.column_stack((ids%64*3, ids//64*3, ids*0, ids*0+255))
    index_scene = SimpleNamespace(textures=[dict(arr=lookup, w=64, h=64, uv_w=64, uv_h=64,
                                                frames=1, fps=0, emissive=True)])
    encoded = []
    for k, (v, _, _) in enumerate(quads, 1):
        u, vv = k%64, k//64
        encoded.append((v, [(u, vv), (u, vv+1), (u+1, vv+1), (u+1, vv)], 0))
    im = fast.rasterize_scene(index_scene, encoded, points, shot, (0, 0, 0), frame)
    rg = np.rint(np.asarray(im)[:, :, :2] / (1.12*3)).astype(np.int32)
    return rg[:, :, 0] + 64*rg[:, :, 1]


def contacts(im, indices, quads, center, scale):
    """Matte studio exposure and short-range contact shadows. No model texture changes."""
    faces = np.array([q[0] for q in quads], dtype=np.float32) - center
    n = np.cross(faces[:, 1]-faces[:, 0], faces[:, 2]-faces[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    h, w = indices.shape
    y, x = np.nonzero(indices)
    ids = indices[y, x]-1
    nx, ny, nz = n[ids].T
    z = np.sum(n*faces[:, 0], axis=1)[ids]
    z -= (nx*(x+.5-w/2) + ny*(h/2-y-.5)) / scale
    z /= np.maximum(nz, .000001)
    depth = np.full((h, w), -1000, np.float32)
    depth[y, x] = z
    occlusion = np.zeros_like(z)
    # Neighbouring pixels above the local face plane screen part of the skylight.
    for angle in np.arange(12) * math.pi/6:
        horizon = np.zeros_like(z)
        for radius in (.075, .18, .38, .76):
            r = max(1.45, radius*scale)
            dx, dy = round(r*math.cos(angle)), round(r*math.sin(angle))
            dz = depth[(y+dy).clip(0, h-1), (x+dx).clip(0, w-1)]-z
            d2 = dz*dz+(dx*dx+dy*dy)/scale**2
            cosine = ((nx*dx-ny*dy)/scale + nz*dz)/np.sqrt(d2)
            horizon = np.maximum(horizon, (cosine-.045)/(1+.3*d2))
        occlusion += horizon
    rgb = np.asarray(im)[y, x].astype(np.float32)
    # Open fill for charcoal and a grazing light that separates the raised flanks.
    fill = 4.5 + 21*np.maximum(0, -.62*nx + .75*ny + .21*nz)**3
    fill += 9*np.maximum(0, .72*nx - .55*ny + .27*nz)**3
    rgb = (1.36*rgb + fill[:, None]) * np.maximum(.45, 1-.071*occlusion[:, None])
    out = np.zeros((h, w, 4), np.uint8)
    out[y, x, :3] = np.clip(rgb, 0, 255)
    out[y, x, 3] = 255
    return Image.fromarray(out)


def panel(scene, size, view, t=1, target=None, span=None, margin=1.075):
    """Rotate the whole weapon in a fixed light rig. The two broadsides share framing."""
    quads, points = scene.collect_quads(POSE, t)
    points = points @ view.T
    rotated = [(v @ view.T, uv, k) for v, uv, k in quads]
    w, h = size
    center = (points.min(0)+points.max(0))/2 if target is None else view @ (GRIP+target)
    scale = w/span if span else min(w/np.ptp(points[:, 0]), h/np.ptp(points[:, 1]))/margin
    frame = center + np.array([[-w, -h, 0], [w, h, 0]])/(2*scale)
    shot = dict(view="south", res=size, margin=1, ortho=True)
    im = fast.rasterize_scene(scene, rotated, points, shot, (0, 0, 0), frame)
    ids = face_pass(rotated, points, shot, frame)
    return contacts(im, ids, rotated, center, scale)


def font(name, size):
    for family in ("/System/Library/Fonts/Supplemental/"+name,
                   "DejaVuSerif.ttf" if "Georgia" in name else "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(family, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def sheet(scene):
    width = 1560
    heights = [728, 572, 1040]
    gutter, cap, header = 8, 62, 144
    total = 2*width+3*gutter
    ink = "#211e25"
    board = Image.new("RGB", (total, header+sum(heights)+3*(cap+gutter)), ink)
    draw = ImageDraw.Draw(board)
    title = font("Georgia.ttf", 72)
    label = font("DIN Alternate Bold.ttf", 34)
    sub = font("DIN Alternate Bold.ttf", 29)
    draw.text((50, 69), "Safi’s Shatterblade", font=title, fill="#f6f0e4", anchor="lm")
    draw.text((total-535, 71), "06    /    GREAT SWORD        •        W1    CLAY STUDY", font=label,
              fill="#e5cead", anchor="rm")
    for i, (_, color) in enumerate(CLAY):
        x = total-475+i*72
        draw.rectangle((x, 40, x+59, 100), fill=color, outline="#817974", width=2)

    frames = [
        ("HERO", "AWAKENED", dict(view=orient(35, -15, -11))),
        ("REAR THREE-QUARTER", "DORSAL PROFILE", dict(view=orient(-151, 51, 12))),
        ("DORMANT", "BROADSIDE", dict(view=orient(), t=0, span=68.4, target=(11.1, .52, 0))),
        ("AWAKENED", "BROADSIDE", dict(view=orient(), span=68.4, target=(11.1, .52, 0))),
        ("OBSIDIAN HORNS", "ORBIT AND SHUTTERS",
         dict(view=orient(-11, 12, -12), target=(2.35, .42, 0), span=33.45)),
        ("DORSAL SPINES", "OPEN CARAPACE",
         dict(view=orient(10, 13, 6), target=(21.5, .03, 0), span=21.5)),
    ]
    top = header
    for i, (left, right, opts) in enumerate(frames):
        row, col = divmod(i, 2)
        x, h = gutter+col*(width+gutter), heights[row]
        draw.rectangle((x, top, x+width-1, top+cap-1), fill="#39343b")
        draw.rectangle((x, top+16, x+6, top+cap-16), fill="#d3a361")
        draw.text((x+31, top+cap//2-1), left, font=label, fill="#faf5ed", anchor="lm")
        draw.text((x+width-29, top+cap//2), right, font=sub, fill="#d8cebf", anchor="rm")

        # The silhouette comes entirely from the file. Supersample hard edges.
        clay = panel(scene, (round(width*1.25), round(h*1.25)), **opts)
        clay = clay.resize((width, h), Image.Resampling.LANCZOS)
        t = np.linspace(0, 1, h)[:, None, None]
        sky = ((1-t)*[229, 226, 219] + t*[186, 188, 192]).astype(np.uint8)
        card = Image.fromarray(sky).resize((width, h))
        shadow = clay.getchannel("A").filter(ImageFilter.GaussianBlur(21)).point(lambda a:a*.17)
        card.paste((38, 31, 38), (7, 16, width+7, h+16), shadow)
        card.paste(clay, mask=clay.getchannel("A"))
        board.paste(card, (x, top+cap))
        if col:
            top += h+cap+gutter
        print("Rendered", left, flush=True)
    SHEET.parent.mkdir(exist_ok=True)
    board.save(SHEET)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=["w1", "w2"], default="w1")
    args = parser.parse_args()
    if args.stage == "w1":
        sculpt().export()
        scene = fast.BBScene(MODEL)
        smallest = min(min(np.subtract(c["to"], c["from"])) for c in scene.elements.values())
        print(f"{MODEL.name} | {len(scene.elements)} cubes | min {smallest:.3f} BB | "
              f"{len(scene.clips[POSE])} sliding groups", flush=True)
        sheet(scene)
        print(SHEET)
    else:
        from safi_w2 import finish
        finish(MODEL, GRIP, uid, orient, font)


if __name__ == "__main__":
    main()
