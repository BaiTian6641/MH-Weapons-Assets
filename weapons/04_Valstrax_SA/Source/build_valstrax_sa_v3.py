#!/usr/bin/env python3
"""Crimson Blade | Run python3 Source/build_valstrax_sa_v3.py --stage w1 or --stage w2.

The profile drawing is in (Y, Z), in Blockbench units from the grip socket.
X is thickness. Each assembly is drafted in axe mode except for the sword,
which is drawn at full extension and folded back onto its carriage at export.
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import math
import os
import sys
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "Model/Valstrax_SA_W1.bbmodel"
SHEET = ROOT / "Preview/w1_clay_sheet.png"
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "_inputs"))

# Same local Pillow / NumPy installation as the V2 builder on the studio Mac.
if __name__ == "__main__" and sys.executable.startswith("/opt/homebrew/") and sys.platform == "darwin":
    from importlib.util import find_spec
    if not (find_spec("numpy") and find_spec("PIL")):
        os.execv("/usr/bin/python3", ["/usr/bin/python3", "-B", *sys.argv])

import numpy as np
from PIL import Image, ImageDraw, ImageFont
import preview_bbmodel_fast as fast

SILVER, STEEL, BLACK, RED, HOT, WRAP = range(6)
CLAY = ("#c4cbd4", "#2a2f3a", "#171920", "#9b1926", "#d4243c", "#252126")
SWEEP, RETURN = "morph_to_sword", "morph_to_axe"


def uid(key):
    return str(uuid5(NAMESPACE_URL, "Tass/04_Valstrax_SA/V3/" + key))


def rotate(p, angle):
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    y, z = p
    return y*c - z*s, y*s + z*c


def offset(p, v):
    return p[0]+v[0], p[1]+v[1]


def surface_angles(rake, bank):
    """Rotate the broad face about its own long axis, then sweep in profile."""
    if not bank:
        return [rake, 0, 0]
    m = fast.matrix_zyx(rake, 0, 0) @ fast.matrix_zyx(0, bank, 0)
    return [math.degrees(a) for a in (math.atan2(m[2, 1], m[2, 2]),
                                      math.asin(-m[2, 0]), math.atan2(m[1, 0], m[0, 0]))]


class Sculpture:
    def __init__(self):
        self.elements = []
        self.groups = []
        self.tree = {None: []}
        self.materials = {}

    def bone(self, name, parent=None, pivot=(0, 0)):
        self.groups.append(dict(name=name, uuid=uid(name), origin=[0, *pivot],
                                rotation=[0, 0, 0], isOpen=False))
        self.tree[name] = []
        self.tree[parent].append(dict(uuid=uid(name), children=self.tree[name]))
        return name

    def solid(self, group, label, clay, a, b, depth, width, x=0, bank=0):
        """One spar, from centre of butt to centre of end cap."""
        name = group + "_" + label
        dy, dz = b[0]-a[0], b[1]-a[1]
        rake = math.degrees(math.atan2(dz, dy))
        centre = np.array([x, (a[0]+b[0])/2, (a[1]+b[1])/2])
        half = np.array([width, math.hypot(dy, dz), depth])/2
        angles = surface_angles(rake, bank)
        cube = dict(name=name, uuid=uid(name), type="cube", box_uv=False, autouv=0,
                    origin=centre.round(6).tolist(), rotation=np.round(angles, 6).tolist(),
                    to=(centre+half).round(6).tolist(), faces={})
        cube["from"] = (centre-half).round(6).tolist()
        self.elements.append(cube)
        self.materials[name] = clay
        self.tree[group].append(cube["uuid"])

    def pair(self, group, label, clay, a, b, depth, inner, outer, bank=0):
        for sign, side in [(-1, "_port"), (1, "_starboard")]:
            self.solid(group, label+side, clay, a, b, depth, outer-inner,
                       sign*(inner+outer)/2, sign*bank)


def furniture(m, root):
    grip = m.bone("grip_sleeve", root)
    pole = m.bone("telescoping_pole", grip, (-9.4, 0))
    guard = m.bone("silver_chevron", root)
    core = m.bone("dragon_phial", guard, (3.15, 0))
    gate = m.bone("phial_shutters", guard, (3.15, 0))

    def collar(group, name, clay, a, b, size):
        m.solid(group, name, clay, (a, 0), (b, 0), size, size)

    # A square drawbar bears on the two inner flats of the handle.
    # End collars and the hide wrap follow the same sliding fit.
    for label, clay, a, b, radius in (("hide", WRAP, -10.63, .16, .878),
                                       ("ferrule", SILVER, -10.91, -10.22, 1.039),
                                       ("binding", RED, -10.36, -9.68, .952)):
        m.pair(grip, label, clay, (a, 0), (b, 0), 2*radius, .565, radius)
        for side in (-1, 1):
            z = side*(radius+.574)/2
            m.solid(grip, label+str(side), clay, (a, z), (b, z), radius-.574, 1.13)

    collar(grip, "gorge", STEEL, -1.55, -.36, 1.92)
    collar(grip, "cord", RED, -1.95, -1.38, 1.823)
    for i, u in enumerate([-9.09, -7.21, -5.33, -3.45]):
        m.pair(grip, f"wrap_{i}", BLACK, (u, -.82), (u+.73, .82), .76, .595, .942)
    collar(pole, "drawbar", STEEL, -16, -8.9, 1.13)
    collar(pole, "butt", BLACK, -16.18, -15.31, 1.54)
    collar(pole, "band", RED, -15.77, -15.29, 1.63)
    collar(pole, "socket", SILVER, -16.77, -15.96, 1.71)
    collar(pole, "spear", STEEL, -18.35, -16.35, 1.1)
    for s in (-1, 1):
        m.solid(pole, "tang"+str(s), SILVER, (-16.42, .68*s), (-18.56, .11*s), .56, .92+s*.02)
    collar(pole, "point", SILVER, -19.31, -17.93, .54)

    collar(guard, "socket", STEEL, -.88, 2.7, 2.16)
    collar(guard, "seat", SILVER, -.97, -.32, 2.33)
    m.solid(guard, "keystone", BLACK, (1, 0), (4.87, 0), 3.26, 2.92)
    for s in (-1, 1):
        label = "quillon" if s == 1 else "spur"
        m.solid(guard, label, SILVER, (-.46, .71*s), (2.95, 2.58*s), .92, 2.86)
        m.solid(guard, label+"_heel", STEEL, (.82, .94*s), (3.76, 2.15*s), 1.11, 2.94)
        m.solid(guard, label+"_blade", SILVER, (2.14, 2.25*s), (4.32, 3.31*s), .84, 2.19)
        m.solid(guard, label+"_tip", SILVER, (3.67, 2.97*s), (5.14, 3.63*s), .52, 1.45)
    for label, c, size, width, angle in [
        ("cage", STEEL, 3.44, 3.46, 45), ("flange", SILVER, 3.29, 3.62, 45),
        ("gasket", BLACK, 2.76, 3.75, 45), ("enamel", RED, 2.29, 3.83, 45),
        ("glass", HOT, 1.64, 3.95, 45), ("facet", RED, .86, 3.994, 0)
    ]:
        r = rotate((size/2, 0), angle)
        m.solid(core, label, c, (3.15-r[0], -r[1]), (3.15+r[0], r[1]), size, width)
    m.pair(gate, "visor", STEEL, (3.21, 0), (5.17, 0), 2.34, 2.01, 2.52)
    for s in (-1, 1):
        m.pair(gate, "shoe"+str(s), SILVER, (3.06, s*1.06), (5.16, s*1.06), .45, 2.15, 2.63)


HEEL = (7.28, .35)
LOCK = (15.6, -.46)
CANT = 8.5


def sword(m, root):
    blade = m.bone("sword_blade_carriage", root, HEEL)
    teeth = m.bone("hooked_fangs", blade)
    crown = m.bone("dorsal_flets", blade)
    groove = m.bone("dragon_fuller", blade)

    def stow(p):
        return offset(HEEL, rotate((p[0]-LOCK[0], p[1]-LOCK[1]), CANT))

    def part(label, clay, a, b, depth, width, group=blade):
        m.solid(group, label, clay, stow(a), stow(b), depth, width)

    def cheeks(label, clay, a, b, depth, inner, outer, bank=0, group=groove):
        m.pair(group, label, clay, stow(a), stow(b), depth, inner, outer, bank)

    # Deep tang, swept belly, raised back. Each grind loses thickness towards
    # the cutting edge. The last three short cuts share one acute point.
    part("shoe", STEEL, (14.36, -.37), (20.9, -.45), 2.03, 2.29)
    part("tang", BLACK, (16.2, -.74), (24.3, -1.12), 3.29, 2.02)
    part("heel", RED, (18.7, -1.56), (23.65, -3.73), 2.75, 1.6)
    part("shoulder", BLACK, (17.9, .34), (28.54, .82), 1.86, 2.12)
    part("channel", BLACK, (21, -.61), (34.06, .49), 2.43, 1.55)
    part("spine", BLACK, (24.9, 1.4), (34.95, 1.85), 1.7, 1.8)
    part("web", RED, (21.92, -3.34), (32.7, -1.01), 3.32, 1.49)
    part("breast", RED, (23.2, -3.88), (34.76, -.6), 2.84, 1.4)
    part("sabre", RED, (30.66, -.88), (37.72, .92), 2.39, 1.28)
    part("draw", RED, (33.74, .84), (40.21, 1.99), 1.97, 1.17)
    part("curl", BLACK, (32.53, 1.91), (40.44, 2.12), 1.04, 1.09)
    part("reverse", BLACK, (37.7, 2.11), (43.41, 3.17), .76, .86)
    part("spear", RED, (36.24, .33), (42.82, 2.61), 1.25, .94)
    part("lancet", RED, (39.65, 1.91), (44.95, 3.58), .81, .74)
    part("honed_point", SILVER, (42.55, 2.04), (46.61, 4.46), .36, .52)
    part("hook", BLACK, (20.1, -2.1), (22.5, -5.44), 1.18, 1.27)
    part("edge", BLACK, (22.07, -5.51), (35.48, -1.61), .99, 1.22)
    part("edge_return", BLACK, (34.31, -1.97), (39.17, .47), .84, .93)
    part("edge_curve", BLACK, (37.77, -.13), (44.22, 3.11), .82, .68)
    part("edge_glint", SILVER, (34.74, -2.14), (39.12, .11), .44, .64)

    part("trailing_lip", BLACK, (39.75, 2.11), (44.15, 3.53), .78, .57)
    part("point_grind", SILVER, (38.3, -.49), (44.43, 3.12), .461, .683)
    part("point_return", RED, (41.05, 2.05), (46.21, 4.272), .615, .699)
    # The red bed lies below both banks. Open black shoulders on both sides
    # keep it readable even without the later emissive material.
    cheeks("bed", HOT, (20.66, -.55), (33.36, .54), .48, .39, .82)
    cheeks("bed_shade", BLACK, (26.64, -.96), (35.11, -.12), .43, .44, .879)
    cheeks("sill", RED, (20.61, -1.47), (32.91, -.43), .76, .49, .985, -12)
    cheeks("upper_bank", STEEL, (22.84, .59), (34.56, 1.58), .71, .55, 1.014, 14)
    cheeks("lower_bank", RED, (22.23, -3.88), (34.87, -.72), 1.44, .44, .944, 9)
    cheeks("jet", HOT, (31.47, .43), (38.65, 1.69), .67, .37, .841)
    cheeks("nock", BLACK, (33.92, .28), (39.16, 1.47), .47, .29, .868)
    cheeks("trail", RED, (38.34, 1.47), (43.92, 3.29), 1.01, .234, .635, -13)
    cheeks("back_cut", BLACK, (33.15, 1.32), (39.36, 2.37), .65, .43, .846, 9)
    cheeks("tip_cut", RED, (34.54, -.42), (39.72, 1.13), 1.56, .34, .798, -9)
    cheeks("barb", RED, (38.3, .44), (42.1, 2.33), 1.18, .24, .695, -8)

    for i, (u, v, scale) in enumerate([(22.6, -5.35, 1.15), (25.95, -4.36, 1.05),
                                       (29.07, -3.45, .93), (31.91, -2.62, .82),
                                       (34.19, -1.9, .67)]):
        def at(x, y):
            return u+x*scale, v+y*scale
        part(f"fang_{i}", BLACK, at(-.23, .7), at(1.7, -.7), 1.05*scale, 1.34*scale, teeth)
        part(f"talon_{i}", RED, at(.41, .33), at(2.54, -.68), .86*scale, 1.61*scale, teeth)
        part(f"grind_{i}", BLACK, at(1.01, -.87), at(3.14, -.57), .55*scale, 1.19*scale, teeth)
        cheeks(f"facet_{i}", RED, at(-.43, 2.39), at(1.54, -.42),
               1.26*scale, .32, .94-i*.029, 14, teeth)
        cheeks(f"incision_{i}", HOT, at(.76, 2.12), at(2.02, .54),
               .64*scale, .402, .998-i*.031, -11, teeth)

        cheeks(f"silver_{i}", SILVER, at(-.14, 3.11-.36*i), at(1.52, 2.52-.36*i),
               .74*scale, .48, 1.036-i*.007, 13, teeth)
    # Three unequal backswept vanes, visible above the back in 09.
    for i, (u, v, run, lift) in enumerate([(21.3, 1.03, 5.03, 3.18),
                                            (24.28, 1.57, 5.7, 3.09),
                                            (27.31, 1.84, 7.4, 3.36)]):
        tip = u+run, v+lift
        if i != 1:
            part(f"socket_{i}", STEEL, (u, v), (tip[0]-1.48, tip[1]-1.52),
                 2.11, 1.72-i*.08, crown)
        part(f"fluke_{i}", SILVER, (u+.47, v+.29), (tip[0]-.61, tip[1]-.64),
             1.86, 1.87-i*.08, crown)
        part(f"end_{i}", SILVER, (tip[0]-2.85, tip[1]-1.53), tip, .56, 1.34-i*.13, crown)
        cheeks(f"rib_{i}", SILVER, (u+.19, v+.02), (tip[0]-1.5, tip[1]-1.09),
               1.13, .6, 1.077, -11, crown)
    part("outer_return", STEEL, (29.51, 1.37), (33.42, 4), 1.49, 1.24, crown)


def scales(m, bone, run, bank=0, inner=1.88):
    """Shingled chevrons. The two facets have opposite dihedral and
    unequal lengths. Their crests meet along the sweep of the wing."""
    for i, (u, v, length, spread, thick, x) in enumerate(run):
        def p(a, b):
            return offset((u, v), rotate((a, b), bank))
        # A dark return below each lip casts a narrow break between plates.
        m.pair(bone, f"socket_{i}", STEEL, p(-length, .16), p(.31, .08),
               thick*1.43, inner, x-.207, -7)
        m.pair(bone, f"crown_{i}", SILVER, p(-length, spread), p(0, .12),
               thick*1.19, inner+.16, x, 17)
        m.pair(bone, f"keel_{i}", SILVER, p(-length*.78, -spread*.86), p(.04, -.08),
               thick*1.1, inner+.16, x+.046, -18)


def lower_wing(m, root):
    arm = m.bone("axe_wing_shroud", root, (14.2, -5.2))
    edge = m.bone("delta_spar", arm, (21.4, -7.7))
    hook = m.bone("folding_cutting_edge", edge, (37, -10))
    fan = m.bone("notched_prow", arm)
    shell = m.bone("lower_coverts", arm)

    def spine(name, clay, a, b, depth, width):
        m.solid(edge, name, clay, a, b, depth, width)

    # Guide pads bear on the backs of the port and starboard trusses.
    m.pair(arm, "pivot_shoe", STEEL, (16.63, -3.68), (18.74, -3.94), 2.64, 1.93, 3.56)
    # The lower sickle has a full thickness carbon spar. Its tip sweeps
    # back up from the widest part of the wing. Silver breaks into black.
    spine("axle", STEEL, (16.28, -6.29), (22.73, -7.83), 2.25, 3.73)
    spine("beam", BLACK, (17.51, -6.6), (29.65, -9.21), 2.65, 3.29)
    spine("crucible", RED, (21.4, -7.54), (30.89, -9.13), 2.08, 3.49)
    m.pair(edge, "hook_guide", BLACK, (28.56, -9.36), (36.48, -10.01), 2.23, .814, 1.481)
    # A short rack in the sickle lets the long black wingtip draw in and
    # turn up as the sword moves out, keeping the two points unequal.
    m.solid(hook, "tongue", BLACK, (35.72, -9.94), (40.85, -10.17), 2.16, 1.628)
    m.solid(hook, "claw", BLACK, (38.98, -10.27), (44.09, -10.59), 1.33, 1.35)
    m.solid(hook, "grind", STEEL, (36.41, -10.76), (42.14, -11.07), .69, 1.478)
    m.solid(hook, "needle", BLACK, (41.48, -10.42), (46.02, -10.44), .51, .944)
    spine("root_grind", STEEL, (16.23, -7.03), (23.53, -9.77), 1, 2.41)
    spine("grind", STEEL, (22.07, -9.41), (31.06, -10.64), 1.05, 2.04)
    spine("bevel", SILVER, (16.24, -7.41), (23.42, -10.04), .62, 1.59)
    spine("honed", SILVER, (22.52, -9.85), (30.89, -10.96), .49, 1.22)
    spine("web", BLACK, (25.65, -9.16), (30.88, -9.51), 2.47, 2.69)
    m.pair(edge, "ember", HOT, (23.29, -8.36), (33.49, -9.39), .95, 1.022, 1.796, -11)
    for i, (u, v, length) in enumerate([(17, -7.65, 4.84), (21.11, -9.04, 5.52),
                                        (25.61, -9.87, 5.38), (29.86, -10.22, 4.55)]):
        m.pair(edge, f"scute_{i}", BLACK, (u, v), (u+length, v+1.65),
               1.59, 1.14, 2.02-i*.06, 13)
        m.pair(edge, f"flare_{i}", RED, (u-.08, v+.36), (u+length-.86, v+2.39),
               1.46, 1.104, 2.37-i*.059, -16)

    # The paired wing cheeks grasp the spar, then break into three
    # separate lengths at the notch, as in the smithy and axe views.
    for index, (name, color, a, b, h, outer) in enumerate([
        ("trunnion", STEEL, (16.21, -3.47), (21.6, -4.72), 3.34, 2.51),
        ("rib", BLACK, (16.21, -4.89), (27.35, -6.23), 3.72, 2.34),
        ("breast", RED, (20.16, -5.41), (31.81, -6.16), 3.38, 2.28),
        ("throat", BLACK, (25.41, -7.24), (35.81, -7.94), 2.71, 2.04),
        ("outer_spar", STEEL, (24.52, -6.41), (34.08, -7.86), 1.11, 2.27),
        ("outer_tip", BLACK, (30.84, -6.79), (37.48, -9.45), 1.01, 1.993),
        ("sideslip", SILVER, (16.47, -5.17), (22.51, -7.29), 1.73, 2.53),
        ("pen", STEEL, (16.43, -2.23), (24.43, -2.21), 1.26, 2.31),
        ("crest", SILVER, (18.41, -2.03), (27.03, -2.94), 1.55, 2.42),
        ("notch", BLACK, (23.37, -3.66), (30.63, -3.27), 1.91, 2.36),
        ("long_quill", SILVER, (25.91, -3.79), (32.87, -2.28), 1.86, 2.33),
        ("quill_tip", SILVER, (30.07, -2.98), (36.52, -1.94), .78, 1.99),
        ("quill_hook", SILVER, (28.84, -4.61), (35.76, -2.14), .92, 2.09),
        ("upper_glint", SILVER, (23.51, -2.25), (30.65, -1.63), .72, 2.17),
        ("claw", STEEL, (28.62, -6.08), (35.72, -4.49), 1.75, 2.01),
        ("nib", SILVER, (31.36, -5.36), (36.8, -3.91), .82, 1.995),
    ]):
        inner = {"crest": 1.642, "upper_glint": 1.716}.get(name, 1.37+.013*index)
        m.pair(fan, name, color, a, b, h, inner, outer)

    scales(m, shell, [
        (33.36, -2.48, 4.94, 1.23, 1.23, 2.63),
        (29.89, -3.08, 5.66, 1.37, 1.63, 2.79),
        (25.64, -3.47, 5.73, 1.14, 1.69, 2.94),
        (21.67, -3.21, 4.68, 1.06, 1.44, 3.08),
        (19.09, -3.65, 2.86, .81, 1.48, 3.19),
    ], 7)
    for i, (u, v, reach, rise) in enumerate([(16.74, -6.32, 4.65, 1.73), (19.63, -7.33, 5.74, 2.78),
                                              (24.1, -7.81, 5.06, 2.69), (28.06, -7.88, 4.34, 2.9)]):
        m.pair(shell, f"lancet_{i}", RED, (u, v), (u+reach, v+rise),
               1.83-i*.11, 1.59, 2.61-i*.07, 12)
        m.pair(shell, f"barb_{i}", SILVER, (u+.36, v+.65), (u+reach-.49, v+rise+.93),
               1.61-i*.153, 1.71, 3.06-i*.077, -20)


def exhaust(m, parent, sign):
    """A skew-cut split collar around a deep, baffled rocket bell."""
    name = "thruster_port" if sign < 0 else "thruster_starboard"
    origin = (23, 3.94)
    jet = m.bone(name, parent, origin)

    def place(p):
        return offset(origin, rotate(p, 10))

    def wall(label, clay, a, b, h, x0, x1):
        m.solid(jet, label, clay, place(a), place(b), h, x1-x0, sign*(x0+x1)/2)

    wall("turbine", STEEL, (-2.24, 0), (3.53, 0), 3.1, 1.68, 3.86)
    wall("insulator", BLACK, (1.16, 0), (4.52, 0), 3.37, 1.31, 3.97)
    wall("recess", RED, (4.1, 0), (4.76, 0), 2.59, 1.45, 3.9)
    wall("plenum", HOT, (4.31, 0), (4.87, 0), 2.17, 1.61, 3.71)
    iris = m.bone("louvers_"+name, jet, place((5, 0)))
    for i, v in enumerate([-.74, -.06, .6]):
        m.solid(iris, f"baffle_{i}", BLACK, place((5.044, v+.03)), place((5.67, v-.05)),
                .31, 1.78, sign*2.68)
    wall("inner", BLACK, (2.81, 0), (6.72, 0), 2.82, 1.381, 1.79)
    wall("outer", BLACK, (2.61, 0), (6.23, 0), 2.91, 3.57, 4.07)
    wall("bezel", STEEL, (3.56, -.15), (6.33, -.15), 2.12, 3.73, 4.26)
    wall("slot", RED, (2.22, .02), (5.86, -.34), 1.28, 3.82, 4.33)
    wall("lip", BLACK, (5.57, -.15), (6.61, -.15), 2.16, 3.59, 4.37)
    for suffix, s in [("top", 1), ("base", -1)]:
        delta = .72 if s > 0 else 0
        wall(suffix+"_burner", STEEL, (1.82, 1.32*s), (6.9+delta, 1.58*s), .72, 1.66, 4.12)
        wall(suffix+"_beak", BLACK, (5.48, 1.48*s), (7.39+delta, 1.68*s), .48, 1.4, 3.87)
        wall(suffix+"_petal", SILVER, (.26, 1.59*s), (6.82+delta, 1.99*s), .57, 1.64, 3.84)
    wall("vane", SILVER, (-2.96, .14), (3.6, 1.7), 1.01, 2.59, 4.22)
    wall("spur", STEEL, (-2.33, -.74), (4.59, -1.58), .94, 2.42, 4.16)


def upper_wing(m, root):
    wing = m.bone("spine_slide", root, (11, 2.35))
    scaleset = m.bone("dorsal_coverts", wing)
    for index, (name, color, a, b, h, outer) in enumerate([
        ("socket", STEEL, (11.56, 2.28), (15.3, 2.54), 2.41, 2.52),
        ("pitch_link", BLACK, (11.74, 2.61), (22.52, 4.27), 3.31, 2.27),
        ("chine", STEEL, (11.65, 3.86), (21.41, 6.06), 1.41, 2.31),
        ("blade", SILVER, (11.52, 4.23), (19.95, 6.51), 1.21, 2.47),
        ("leading", SILVER, (18.28, 6.11), (27.44, 8.04), 1.23, 2.34),
        ("chord", BLACK, (16.96, 4.57), (25.59, 6.47), 2.07, 2.43),
        ("flare", RED, (17.81, 4.94), (25.86, 6.45), 1.55, 2.89),
        ("ventral", BLACK, (13, 1.88), (25.71, 2.31), 1.62, 2.55),
        ("tine", SILVER, (18.65, 1.73), (27.83, 2.36), .82, 2.48),
        ("splitter", RED, (23.56, 2.18), (29.13, 2.31), .61, 2.39),
    ]):
        m.pair(wing, name, color, a, b, h, 1.66+.009*index, outer)
    m.pair(wing, "cowl_crest", STEEL, (24.61, 7.07), (29.7, 7.57), 1.72, 1.92, 2.58)
    m.pair(wing, "tip", SILVER, (23.78, 7.72), (30.43, 8.62), .89, 1.72, 2.68)
    scales(m, scaleset, [
        (24.46, 4.52, 5.1, 1.48, 1.68, 4.33),
        (20.75, 3.85, 5.12, 1.33, 1.68, 3.17),
        (17.23, 3.16, 4.96, 1.28, 1.63, 3.07),
        (14.45, 2.92, 2.76, .77, 1.22, 3.24),
    ], 11)
    m.pair(wing, "pivot_shoe", STEEL, (11.88, 2.14), (13.26, 2.31), 2.43, 1.91, 3.56)
    for sign in (-1, 1):
        exhaust(m, wing, sign)


def chassis(m, root):
    rail = m.bone("obsidian_chassis", root)
    cheek = m.bone("cheek_wings", root, (5.1, -1.2))
    for name, clay, a, b, h, inner, outer in [
        ("block", STEEL, (3.64, 0), (5.55, 0), 3.36, 1.17, 1.97),
        ("shutter_bed", BLACK, (4.01, 0), (7.01, 0), 1.63, 1.48, 2.01),
        ("runner", BLACK, (4.69, 0), (18.62, 0), 2.46, 1.145, 1.59),
        ("shoulder", STEEL, (3.74, 1.82), (5.51, 1.82), .94, 1.18, 3.959),
        ("heel", STEEL, (3.74, -1.82), (5.51, -1.82), .94, 1.18, 3.959),
        ("blade", SILVER, (3.89, -1.73), (10.81, -5.87), 1.33, 3.599, 4.06),
        ("cutback", SILVER, (9.09, -4.96), (18.29, -8.14), .88, 3.61, 3.94),
        ("receiver", STEEL, (4.01, -1.09), (12.92, -3.91), 2.28, 3.59, 3.98),
        ("chine", BLACK, (9.66,-4.56), (17.54,-6.54), 2.23, 3.603, 3.96),
        ("shoe", STEEL, (10.56, -4.8), (16.66, -6.32), 1.53, 3.58, 4.04),
        ("truss", BLACK, (5.16, -1.07), (17.78, -3.91), 3.41, 3.56, 4.018),
        ("brace", SILVER, (9.25, -4.19), (18.1, -5.06), 1.64, 3.587, 4.13),
        ("cam", BLACK, (6.01, -1.11), (16.27, -3.47), 1.53, 3.58, 4.03),
        ("race", RED, (6.48, -1.17), (16.56, -3.64), .59, 3.76, 4.11),
        ("back", STEEL, (5.18, 1.61), (13.31, 1.79), 2.63, 3.56, 3.98),
        ("dart", SILVER, (4.07, 1.89), (10.65, 3.89), 1.14, 3.603, 4.046),
        ("rake", SILVER, (8.48, 3.26), (13.28, 4.32), .94, 3.582, 4.007),
        ("centre", BLACK, (4.62, .05), (16.42, -.35), 2.72, 3.574, 4.07),
    ]:
        m.pair(rail, name, clay, a, b, h, inner, outer)
    scales(m, cheek, [
        (17.38, -.61, 5.17, 1.18, 1.32, 4.35),
        (14.25, -.39, 4.74, 1.44, 1.76, 4.49),
        (10.43, -.05, 3.93, 1.12, 1.46, 4.58),
        (7.49, 0, 2.94, .79, 1.11, 4.64),
    ], -2, 3.78)
    for suffix, clay, r, x in (("collar", STEEL, 1.39, 4.29), ("washer", SILVER, 1.17, 4.43),
                               ("bearing", BLACK, .85, 4.56), ("pin", RED, .54, 4.64)):
        m.pair(rail, suffix, clay, (14.68-r*.72, -3.32-r*.72), (14.68+r*.72, -3.32+r*.72),
               2*r, 3.74-.051*r, x)
    m.pair(rail, "fillet", SILVER, (6.1, -2.21), (11.12, -3.61), .78, 3.65, 4.21, -14)


def mechanism():
    """Pose study only. The wing opens on its cam before the blade runs out.
    The return follows exactly the same route, including the phial release.
    Each tuple is (time, axial motion, transverse motion, hinge angle)."""
    travel = {
        "telescoping_pole": [(0, 0, 0, 0), (.15, 0, 0, 0), (.85, 4.02, 0, 0)],
        "phial_shutters": [(0, 0, 0, 0), (.33, 1.76, 0, 0)],
        "sword_blade_carriage": [(0, 0, 0, 0), (.2, 0, 0, 0), (.52, 4, .33, -2.3),
                                 (1, LOCK[0]-HEEL[0], LOCK[1]-HEEL[1], -CANT)],
        "axe_wing_shroud": [(0, 0, 0, 0), (.25, -1.6, -.6, -8.5),
                            (.56, -5.5, -.8, -10.5), (1, -10.2, .04, 1.65)],
        "folding_cutting_edge": [(0, 0, 0, 0), (.27, -.74, 0, 1.8),
                                 (.65, -3.28, .04, 4.5), (1, -3.97, -.09, 14.2)],
        "spine_slide": [(0, 0, 0, 0), (.29, -.86, 1.1, 5.5),
                        (.68, -4.3, 1.07, -3), (1, -4.06, .49, -9.7)],
    }
    for side in ("port", "starboard"):
        travel["louvers_thruster_"+side] = [(0, 0, 0, 0), (.26, 0, 0, 0), (.81, 0, .167, 0)]
    for keys in travel.values():
        if keys[-1][0] < 1:
            keys.append((1, *keys[-1][1:]))
    clips = []
    for name, reverse in [(SWEEP, False), (RETURN, True)]:
        tracks = {}
        for bone, motion in travel.items():
            keys = []
            for channel, idx in [("position", 1), ("rotation", 3)]:
                if not any(p[idx] or (idx == 1 and p[2]) for p in motion):
                    continue
                for t, du, dv, angle in (reversed(motion) if reverse else motion):
                    time = round(1-t if reverse else t, 5)
                    xyz = (0, du, dv) if channel == "position" else (angle, 0, 0)
                    data = {a: str(round(b, 6)) for a, b in zip("xyz", xyz)}
                    keys.append(dict(uuid=uid(f"{name}/{bone}/{channel}/{time}"), channel=channel,
                                     time=time, interpolation="linear", data_points=[data]))
            tracks[uid(bone)] = dict(name=bone, type="bone", quaternion_interpolation=False, keyframes=keys)
        clips.append(dict(name=name, uuid=uid(name), loop="hold", snapping=100,
                          length=1, animators=tracks))
    return clips


def clay_project(m):
    # One embedded flat swatch per material. Each face lies inside its swatch.
    im = Image.new("RGB", (48, 8))
    for i, color in enumerate(CLAY):
        im.paste(color, (8*i, 0, 8*i+8, 8))
    data = io.BytesIO()
    im.save(data, "PNG")
    tex = dict(name="W1_matte.png", id="0", uuid=uid("clay"), internal=True, path="",
               width=48, height=8, uv_width=48, uv_height=8, visible=True, render_mode="default",
               file_format="png", source="data:image/png;base64,"+base64.b64encode(data.getvalue()).decode())
    for e in m.elements:
        u = 8*m.materials[e["name"]]
        e["faces"] = {side: dict(texture=0, uv=[u+1, 1, u+7, 7]) for side in fast.FACES}
    return dict(meta=dict(format_version="5.0", model_format="free", box_uv=False),
                name="04   /   Valstrax  ·  Crimson Blade  /  W1", model_identifier="valstrax_sa_w1",
                resolution=dict(width=48, height=8), groups=m.groups, outliner=m.tree[None],
                elements=m.elements, textures=[tex], animations=mechanism())


def build():
    m = Sculpture()
    root = m.bone("reddnaught_dunat")
    for assembly in (furniture, chassis, lower_wing, upper_wing, sword):
        assembly(m, root)
    return clay_project(m)


BG = (70, 80, 97)


def studio_shade(quads, pts, spec, image):
    """Contact shading from actual visible facet depth. A second fast pass
    uses numeric face IDs so the exported swatches stay entirely flat."""
    from types import SimpleNamespace

    w, h = image.size
    right, up, eye = fast.build_camera_basis(spec["view"])
    basis = np.array([right, up, eye])
    bounds = pts @ basis.T
    center = (bounds.min(0)+bounds.max(0))*.5
    step = max(np.ptp(bounds[:, 0])/w, np.ptp(bounds[:, 1])/h)*spec["margin"]
    verts = np.array([v for v, uv, material in quads]) @ basis.T - center
    n = np.cross(verts[:, 1]-verts[:, 0], verts[:, 2]-verts[:, 0])
    n /= np.linalg.norm(n, axis=1)[:, None]

    # Store a face index in two base-64 digits. Account for the previewer's
    # 1.12 unlit multiplier when decoding this temporary visibility pass.
    ids = np.arange(len(quads))
    colors = np.stack([3*(ids%64), 3*(ids//64), 90+ids*0, 255+ids*0], 1)
    atlas = dict(arr=colors.astype("uint8")[None], w=len(ids), h=1, uv_w=len(ids),
                 uv_h=1, emissive=True, frames=1)
    tags = [(v, [(i+.5, .5)]*4, 0) for i, (v, uv, tex) in enumerate(quads) if n[i, 2]>0]
    tags = np.asarray(fast.rasterize_scene(SimpleNamespace(textures=[atlas]),
                                          tags, pts, spec, bg_rgb=(0, 0, 0)))
    row, col = np.nonzero(tags[:, :, 2])
    face = np.rint(tags[row, col, :2]/3.36).astype(np.int32) @ [1, 64]
    nx, ny, nz = n[face].astype(np.float32).T
    x = (col.astype(np.float32)+.5-w*.5)*step
    y = (h*.5-row.astype(np.float32)-.5)*step
    plane = (n*verts[:, 0]).sum(axis=1).astype(np.float32)
    z = (plane[face]-nx*x-ny*y)/nz
    depth = np.full((h, w), -1000, dtype=np.float32)
    depth[row, col] = z
    shade = np.zeros_like(z)
    for j in range(24):
        angle = math.tau*(j*.381966)
        r = (.115, .34, .85, 1.69)[j%4]/step
        dx, dy = round(math.cos(angle)*r), round(math.sin(angle)*r)
        dz = depth[np.clip(row-dy, 0, h-1), np.clip(col+dx, 0, w-1)]-z
        dist = np.sqrt(dz*dz+(dx*dx+dy*dy)*step*step)
        above = (nx*dx+ny*dy)*step+nz*dz
        shade += np.clip((above-.008)/(dist+.01), 0, 1)*np.clip(1-dist/5, 0, 1)

    # Broad studio fill, with a restrained contact shadow in the lap joints.
    canvas = np.empty((h, w, 3), np.uint8)
    light = np.linspace(1., 0., h, dtype=np.float32)
    canvas[:] = (np.array([55, 67, 84])+light[:, None, None]*[31, 31, 31])
    value = (1.035 - np.minimum(.35, shade*.053))[:, None]
    canvas[row, col] = np.clip(np.asarray(image)[row, col]*value, 0, 255).astype(np.uint8)
    return Image.fromarray(canvas)


def shot(scene, t, wh, angles=(0, 0, 0), margin=1.09, window=None, bg=BG, ss=1):
    """Orient the whole pose in the previewer's light rig. No local edits.
    angles = elevation, yaw, roll. window = focus point and vertical span."""
    quads, pts = scene.collect_quads(SWEEP, t)
    eye = np.array([.38, .56, 1.])
    studio = np.array(fast.build_camera_basis(eye))
    profile = np.array([[0., -1, 0], [0, 0, 1], [-1, 0, 0]])
    matrix = studio.T @ fast.matrix_zyx(*angles) @ profile
    quads = [(v@matrix.T, uv, i) for v, uv, i in quads]
    pts = pts@matrix.T
    if window is not None:
        target, span = window
        pts = np.array(target)@matrix.T + np.outer([-.5, .5], studio[1]*span)
        margin = 1
    spec = dict(view=eye, res=[v*ss for v in wh], margin=margin, ortho=True)
    panel = fast.rasterize_scene(scene, quads, pts, spec, bg)
    panel = studio_shade(quads, pts, spec, panel)
    return panel.resize(wh, Image.Resampling.LANCZOS) if ss > 1 else panel


def sheet(scene, ss=2):
    width, height = 1584, 748
    gap, bar, outer, title = 12, 80, 36, 164
    ink, white, dim = "#141c29", "#edf2fa", "#adbecf"
    full = 2*width+gap+outer*2
    canvas = Image.new("RGB", (full, title+3*(height+bar)+2*gap+outer), ink)
    draw = ImageDraw.Draw(canvas)

    def font(name, size, index=0):
        mac = Path("/System/Library/Fonts") / (name+".ttc")
        if mac.exists():
            return ImageFont.truetype(str(mac), size, index=index)
        return ImageFont.load_default(size=size)

    display = font("Avenir Next Condensed", 88, 9)
    sub = font("Avenir Next", 38, 2)
    tag = font("Menlo", 27)
    heading = font("Avenir Next", 39, 0)
    number = font("Avenir Next Condensed", 40, 9)
    # Paired chevrons along the spine of the title mark.
    for sign in (-1, 1):
        for j in range(2):
            points = [(14, -8), (67, -40), (47, -9), (11, 9)]
            draw.polygon([(105+sign*(x-11*j), 89+y+22*j) for x, y in points],
                         fill=white if not j else dim)
    draw.polygon([(105, 45), (116, 78), (105, 119), (94, 78)], fill=CLAY[4])
    draw.text((205, 86), "CRIMSON BLADE", font=display, fill=white, anchor="lm")
    draw.text((902, 91), "VALSTRAX   /   SWITCH AXE", font=sub, fill=dim, anchor="lm")
    draw.text((full-outer-950, 90), "04    /    W1   CLAY", font=tag, fill=white, anchor="rm")
    if Path("/System/Library/Fonts/Hiragino Sans GB.ttc").exists():
        draw.text((full-outer-488, 88), "天彗龙斩斧", font=font("Hiragino Sans GB", 48, 2),
                  fill=white, anchor="rm")
    for j, c in enumerate(CLAY):
        x = full-outer-6*67+67*j
        draw.polygon([(x+13, 64), (x+67, 64), (x+54, 117), (x, 117)], c)

    def panel(i, label, caption):
        y = title+(i//2)*(height+bar+gap)
        x = outer + (i%2)*(width+gap)
        draw.rectangle((x, y, x+width-1, y+bar-1), fill="#202b3c")
        draw.rectangle((x, y, x+83, y+bar-1), fill=CLAY[3])
        draw.text((x+42, y+bar//2), f"{i+1:02d}", font=number, fill=white, anchor="mm")
        draw.text((x+114, y+bar//2), label, font=heading, fill=white, anchor="lm")
        draw.text((x+width-34, y+bar//2), caption, font=tag, fill=dim, anchor="rm")
        return x, y+bar

    # The two orthos share a scale and a common socket datum.
    profiles = [scene.collect_quads(SWEEP, t)[1] for t in (0., 1.)]
    left = max(p[:, 1].max() for p in profiles)
    right = min(p[:, 1].min() for p in profiles)
    span = (left-right)*1.065*height/width
    broad = ((0., (left+right)*.5, -.82), span)
    for i, (label, caption, t, angles, margin, crop) in enumerate([
        ("AXE MODE", "THREE-QUARTER", 0, (12, 25, 17), 1.085, None),
        ("AXE MODE", "BROADSIDE", 0, (0, 0, 0), 1, broad),
        ("SWORD MODE", "THREE-QUARTER", 1, (-10, 26, -21), 1.084, None),
        ("SWORD MODE", "BROADSIDE", 1, (0, 0, 0), 1, broad),
        ("MID-MORPH", "AXE   /   50%   /   SWORD", .5, (9, -22, 11), 1.087, None),
    ]):
        origin = panel(i, label, caption)
        canvas.paste(shot(scene, t, (width, height), angles, margin, crop, ss=ss), origin)
    x, y = panel(5, "DETAILS", "SCALES   /   EXHAUSTS   /   SERRATIONS")
    w = 742
    h = (height-gap)//2
    for dx, dy, size, t, a, center, span in [
        (0, 0, (w, h), 0, (14, 12, -17), (-2.7, 23.5, -4.28), 10.45),
        (0, h+gap, (w, h), 0, (4, 72, 10), (0, 28.4, 5.6), 9.95),
        (w+gap, 0, (width-w-gap, height), 1, (-20, 27, -31), (-1, 35.8, -.06), 21.8),
    ]:
        canvas.paste(shot(scene, t, size, a, window=(center, span), ss=ss), (x+dx, y+dy))
    return canvas


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--stage", choices=["w1","w2"], default="w1")
    args.add_argument("--pass", dest="part", choices=["model","studio","all"], default="all")
    args.add_argument("--clearance", action="store_true", help="W2 dense solid checks with manifold3d")
    options = args.parse_args()
    if options.stage == "w2":
        import valstrax_finish
        valstrax_finish.release(options.part, options.clearance)
        return
    MODEL.parent.mkdir(exist_ok=True)
    SHEET.parent.mkdir(exist_ok=True)
    MODEL.write_text(json.dumps(build(), ensure_ascii=False, separators=(",", ":"))+"\n",
                     encoding="utf-8")
    scene = fast.BBScene(MODEL)
    shortest = min(min(np.subtract(e["to"], e["from"])) for e in scene.elements.values())
    print(f"{MODEL.name}   {len(scene.elements)} cubes   {len(scene.groups)} groups   "
          f"min {shortest:.3f} BB", flush=True)
    sheet(scene).save(SHEET)
    print(SHEET)


if __name__ == "__main__":
    main()
