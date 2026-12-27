#!/usr/bin/python3
"""Black Fatalis Blade W1. Run /usr/bin/python3 Source/build_fatalis_gs_w1.py
with Pillow and NumPy to rebuild the Blockbench model and audit sheet.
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
sys.path.insert(0, str(ROOT / "_inputs"))
sys.dont_write_bytecode = True
import preview_bbmodel_fast as preview

MODEL = ROOT / "Model" / "Fatalis_GS_W1.bbmodel"
SHEET = ROOT / "Preview" / "w1_silhouette_sheet.png"
HORN, COAL, SLATE, STEEL, WRAP, EMBER = range(6)
COLORS = ("#262532", "#41414E", "#5A5B6C", "#9DAAB6", "#901C34", "#FF8439")
GRIP = 8.3
CLIP = "fatalis_eye_ember"
PEAK = 0.5


def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "armory/30_fatalis/w1/" + key))


def vec(v):
    return [round(float(x), 6) for x in v]


def point(u, h, x=0):
    # Work in the official render's silhouette plane, measured from the butt.
    # In Blockbench +Y goes to the blade tip, -Z to the dorsal crest.
    return np.array([x, u - GRIP, -h])


def angles(r):
    return vec(np.degrees([math.atan2(r[2, 1], r[2, 2]),
                           math.asin(-r[2, 0]), math.atan2(r[1, 0], r[0, 0])]))


class Sword:
    def __init__(self):
        self.groups = []
        self.nodes = {}
        self.elements = []
        self.outliner = []
        self.animators = {}
        self.bone("fatalis_gs", None, GRIP, 0)

    def bone(self, name, parent="fatalis_gs", u=14, h=0, x=0):
        group = dict(name=name, uuid=uid(name), origin=vec(point(u, h, x)),
                     rotation=[0, 0, 0], isOpen=False, visibility=True, export=True)
        self.groups.append(group)
        node = dict(uuid=uid(name), children=[], isOpen=False)
        self.nodes[name] = node
        branch = self.nodes[parent]["children"] if parent else self.outliner
        branch.append(node)
        return name

    def block(self, bone, name, color, u, h, length, width, depth, angle=0,
              x=0, cant=0, lift=0):
        """A cuboid in the blade plane. Cant across its width, lift along its run."""
        pos = point(u, h, x)
        size = np.array([depth, length, width])
        rot = preview.matrix_zyx(-angle, 0, 0) @ preview.matrix_zyx(0, cant, 0) @ preview.matrix_zyx(0, 0, -lift)
        key = f"{bone}_{name}"
        element = {"type": "cube", "name": key, "uuid": uid(key), "origin": vec(pos),
                   "from": vec(pos - size / 2), "to": vec(pos + size / 2),
                   "rotation": angles(rot), "box_uv": False, "autouv": 0,
                   "shade": True, "faces": {}, "color": color}
        self.nodes[bone]["children"].append(element["uuid"])
        self.elements.append(element)

    def stroke(self, bone, name, color, a, b, width, depth, x=0, cant=0, lift=0):
        u, h = (np.array(a) + b) / 2
        du, dh = np.subtract(b, a)
        self.block(bone, name, color, u, h, math.hypot(du, dh), width, depth,
                   math.degrees(math.atan2(dh, du)), x, cant, lift)

    def band(self, bone, name, color, contour, inset, width, depth):
        """Lay stepped edge courses on the inside (left) of an ordered outline."""
        p = np.array(contour, dtype=float)
        delta = np.diff(p, axis=0)
        along = delta / np.linalg.norm(delta, axis=1)[:, None]
        inward = np.column_stack((-along[:, 1], along[:, 0]))
        # Recessed courses follow the angle bisectors at the joins.
        bis = inward[:-1] + inward[1:]
        miters = np.vstack((inward[0], 2 * bis / (bis * bis).sum(axis=1)[:, None], inward[-1]))
        for i, (t, n) in enumerate(zip(along, inward)):
            a, b = p[i:i+2] + n * (inset + width / 2)
            start, end = np.dot(miters[i], t), np.dot(miters[i+1], t)
            a += t * (start * inset + min(0, start) * width - .035)
            b += t * (end * inset + max(0, end) * width + .035)
            self.stroke(bone, f"{name}_{i:02}", color, a, b, width, depth + .008 * (i % 2))

    def translate(self, bone, samples):
        keys = []
        for time, displacement in samples:
            data = dict(zip("xyz", map(str, vec(displacement))))
            keys.append(dict(channel="position", time=time, interpolation="linear",
                             uuid=uid(f"{bone}/{time}"), data_points=[data]))
        self.animators[uid(bone)] = dict(name=bone, type="bone", keyframes=keys)

    def save(self):
        # Each face has its own positive UV rectangle on a six-swatch flat atlas.
        swatch = 64
        atlas = Image.new("RGB", (swatch * 3, swatch * 2))
        for i, rgb in enumerate(COLORS):
            u, v = (i % 3) * swatch, (i // 3) * swatch
            atlas.paste(rgb, (u, v, u + swatch, v + swatch))
        index = [0] * len(COLORS)
        for e in self.elements:
            i = e["color"]
            for side in preview.FACES:
                row, col = divmod(index[i], swatch)
                u, v = (i % 3) * swatch + col, (i // 3) * swatch + row
                e["faces"][side] = dict(texture=0, uv=[u, v, u+1, v+1], rotation=0)
                index[i] += 1
        buf = io.BytesIO()
        atlas.save(buf, format="PNG")
        tex = dict(name="W1_flat_palette.png", uuid=uid("palette"), id="0", internal=True,
                   width=atlas.width, height=atlas.height, uv_width=atlas.width,
                   uv_height=atlas.height, path="", visible=True, render_mode="default",
                   file_format="png", source="data:image/png;base64," + base64.b64encode(buf.getvalue()).decode())
        animation = dict(name=CLIP, uuid=uid(CLIP), loop="hold", snapping=8, length=1.25,
                         animators=self.animators)
        model = dict(meta=dict(format_version="5.0", model_format="free", box_uv=False),
                     name="Black Fatalis Blade | W1", resolution=dict(width=atlas.width, height=atlas.height),
                     elements=self.elements, groups=self.groups, outliner=self.outliner,
                     textures=[tex], animations=[animation])
        MODEL.parent.mkdir(exist_ok=True)
        MODEL.write_text(json.dumps(model, indent=2), encoding="utf-8")


def forge(s):
    core = s.bone("cleaver_core", u=15)
    # Large interlocked billets leave both the crescent and the socket open.
    for i, (u, h, length, w, d, a) in enumerate([
        (18.70, .82, 7.25, 2.67, 2.74, -8),
        (22.66, 1.36, 6.87, 3.42, 2.83, -10),
        (25.55, .12, 4.15, 5.46, 2.63, -13),
        (26.16, -2.55, 2.09, 2.05, 2.42, 18),
        (30.14, .35, 9.24, 5.30, 2.66, -3),
        (36.91, .20, 7.72, 6.02, 2.62, -1),
        (40.43, .38, 7.71, 6.25, 2.56, 5),
        (44.58, .00, 6.40, 7.78, 2.53, 4),
        (45.02, -3.65, 6.35, 3.29, 2.14, 10),
        (43.12, -5.24, 3.29, 1.78, 1.74, 14),
        (48.47, -.00, 6.77, 8.26, 2.34, 10),
        (49.62, -2.71, 5.84, 2.66, 1.95, 25),
        (50.66, 4.28, 3.63, 3.95, 2.01, -8),
        (52.41, 2.43, 4.22, 5.23, 2.09, 17),
        (52.07, -.48, 3.63, 2.56, 1.85, 38),
        (53.92, 4.41, 2.74, 2.24, 1.82, -38),
    ]):
        s.block(core, f"heart_{i:02}", COAL, u, h, length, w, d, a)

    edge = s.bone("swept_edge", core, 41, -4)
    belly = [(39.82,-7.2), (42.36,-7.15), (45.55,-6.59), (48.85,-5.64),
             (51.42,-4.54), (53.51,-3.11), (55.4,-1.02), (56.43,1.27),
             (56.8,3.27), (56.54,4.84), (55.43,6.48), (53.85,7.54),
             (52.18,8.0), (50.34,7.98), (48.55,7.64)]
    s.band(edge, "cold_lip", STEEL, [(41.27,-7.19)] + belly[1:-1] + [(48.94,7.72)], 0, 1.28, .78)
    s.band(edge, "ground_flat", SLATE, [(41.36,-7.18)] + belly[1:-1] + [(49.39,7.8)], .69, 1.96, 1.61)
    s.band(edge, "cheek", COAL, belly[2:-2], 1.64, 1.75, 2.02)
    s.stroke(edge, "barb", SLATE, (49.34,7.28), (49.86,5.93), .79, 1.35)
    s.stroke(edge, "barb_point", STEEL, (50.12,7.65), (48.55,7.49), .42, .81)
    s.stroke(edge, "recurve", COAL, (49.66,6.30), (48.38,4.36), 1.18, 1.76)
    s.stroke(edge, "recurve_bed", COAL, (48.77,4.27), (46.64,3.29), 1.77, 1.91)

    bite = s.bone("inner_crescent", core, 33, -2.5)
    hollow = [(27.16,-4.00), (27.93,-3.00), (29.57,-2.74), (32.71,-3.17),
              (33.97,-3.61), (39.23,-3.62), (40.53,-3.97), (41.20,-4.79),
              (41.22,-5.77), (40.74,-6.60), (39.86,-7.15)]
    s.band(bite, "sickle", STEEL, hollow[:-1], 0, .87, .71)
    s.stroke(bite, "sickle_point", STEEL, (41.64,-6.95), (39.88,-7.02), .36, .69)
    s.stroke(bite, "sickle_heel", SLATE, (42.25,-6.12), (40.57,-6.84), .48, 1.15)
    s.stroke(bite, "sickle_return", STEEL, (41.13,-6.42), (40.11,-7.01), .36, .72)
    s.band(bite, "sickle_back", SLATE, hollow[:-2], .36, 1.06, 1.67)
    s.stroke(bite, "fang_root", COAL, (25.56,-3.19), (26.45,-4.48), 1.70, 2.09)
    s.stroke(bite, "fang_neck", SLATE, (26.02,-4.27), (26.85,-5.71), 1.46, 1.58)
    s.stroke(bite, "fang_crook", SLATE, (26.47,-5.21), (28.21,-5.97), .82, 1.21)
    chin = [(15.90,-1.49), (17.85,-3.03), (20.55,-4.75), (23.37,-5.85),
            (25.68,-6.46), (27.53,-6.55), (29.17,-6.13)]
    s.band(bite, "jaw_lip", STEEL, chin[:-1], 0, .91, .77)
    s.stroke(bite, "jaw_point", STEEL, (27.15,-6.38), (29.14,-6.07), .36, .74)
    s.band(bite, "jaw_bevel", SLATE, chin[:-1], .38, 1.02, 1.69)
    s.stroke(bite, "jaw_hook", STEEL, (27.2,-5.67), (28.77,-5.95), .36, .72)
    s.stroke(bite, "jaw_bed", COAL, (22.58,-4.53), (26.09,-5.07), 1.68, 2.33)


def dorsal(s):
    crest = s.bone("dorsal_spines", "cleaver_core", 20, 2.2)
    # The taller hooked shoulder gives way to a dipping row of swept scutes.
    for i, (a, b, w, d, c) in enumerate([
        ((19.85,1.83), (22.64,3.11), 2.70, 3.37, HORN),
        ((21.67,2.72), (19.94,4.63), 2.28, 2.79, COAL),
        ((21.58,3.74), (19.02,5.04), 1.39, 1.87, SLATE),
        ((20.31,5.05), (18.46,5.50), .57, 1.12, SLATE),
        ((20.41,3.54), (18.69,5.24), .75, 1.37, COAL),
        ((18.70,1.17), (20.56,2.97), 2.20, 3.54, COAL),
    ]):
        s.stroke(crest, f"crown_{i}", c, a, b, w, d)
    # Heel, peak and valley of each tooth in silhouette.
    for i, (u, h, tip, high, run, fall) in enumerate([
        (22.12,3.21, 22.7,4.86, 25.85,3.80),
        (25.06,3.24, 25.5,4.39, 28.55,3.39),
        (27.91,3.02, 28.0,4.04, 31.13,3.15),
        (30.75,2.94, 31.1,3.79, 34.08,2.97),
        (33.58,2.80, 34.0,3.62, 36.89,3.06),
        (36.24,2.89, 36.6,3.71, 39.78,3.34),
        (39.05,3.12, 39.5,4.19, 42.28,3.81),
        (41.81,3.43, 41.8,4.88, 45.16,4.21),
        (44.52,3.64, 45.1,4.77, 48.06,4.56),
    ]):
        s.stroke(crest, f"haunch_{i}", COAL, (u-.64,h-1.07), (run+.30,fall-.96), 2.01, 3.18-.05*i)
        s.stroke(crest, f"hook_{i}", HORN, (tip+.28,high-.93), (run+.04,fall-.74), 1.75, 2.67-.042*i)
        s.stroke(crest, f"peak_{i}", HORN, (tip+.14,high-.39), (run-.22,fall-.43), 1.07, 1.87-.03*i)
        height = [.39,.25,.41,.15,.36,.21,.44,.40,.24][i]
        s.stroke(crest, f"tooth_{i}", COAL, (tip-.12,high+height-.15), (tip+1.33,high-.56), .68, 1.12)


def collar(s):
    base = s.bone("bone_collar", u=14.22)
    for i, (u, h, length, w, d, a, c) in enumerate([
        (14.27, .0, .78, 2.22, 2.19, 0, SLATE),
        (15.42, .0, 1.91, 2.84, 2.77, 0, HORN),
        (16.23, .21, 2.40, 3.14, 3.30, 8, COAL),
        (16.99, -.86, 2.69, 1.75, 3.06, -25, HORN),
        (15.13, .97, 1.72, 1.17, 2.03, 10, SLATE),
        (17.64, 1.07, 1.83, 1.99, 2.81, 22, HORN),
        (17.63, 1.95, 1.46, .91, 2.13, 31, SLATE),
        (18.67, 1.09, 2.40, 1.85, 3.29, 14, COAL),
        (24.28,-2.13, 2.90, 2.66, 2.87, 23, COAL),
        (24.53,-3.77, 2.40, 1.63, 2.54, -17, HORN),
    ]):
        s.block(base, f"bolster_{i}", c, u, h, length, w, d, a)

    # An actual through-opening. The orbital frame sits on a -23 degree rake.
    socket = s.bone("guard_hollow", base, 21.23, -2.51)
    e = math.radians(-23)
    axis = np.array([math.cos(e), math.sin(e)])
    up = np.array([-math.sin(e), math.cos(e)])

    def orbit(a, b):
        return np.array([21.23, -2.51]) + a * axis + b * up

    ring = [(-2.84,0), (-2.54,.66), (-1.48,1.18), (0,1.37), (1.57,1.13),
            (2.50,.63), (2.87,0), (2.52,-.66), (1.44,-1.13), (-.06,-1.31),
            (-1.62,-1.02), (-2.51,-.58), (-2.84,0)]
    rim = [orbit(*p) for p in ring]
    s.band(socket, "brow", HORN, rim[:7], 0, 1.49, 4.14)
    s.band(socket, "sill", HORN, rim[6:], 0, .80, 3.09)
    for sign, side in [(1, "a"), (-1, "b")]:
        for i, (a, b, w, d, x, c, tilt) in enumerate([
            ((14.43,.59), (15.90,-.46), 1.44, .91, 1.21, COAL, 17),
            ((15.88,1.29), (17.50,-.53), 1.36, .97, 1.51, SLATE, -12),
            ((16.49,-.20), (18.28,-1.87), 1.45, 1.10, 1.43, COAL, -13),
            ((17.51,1.97), (19.42,-.24), 1.51, 1.21, 1.60, COAL, 12),
            ((17.98,1.55), (19.74,1.11), 1.07, .92, 1.84, HORN, 23),
            ((18.84,1.70), (21.61,.69), 1.92, 1.12, 1.73, COAL, 14),
            ((19.73,2.67), (21.54,3.87), 1.20, .82, 1.49, SLATE, 24),
            ((21.56,1.28), (23.55,-.62), 1.56, 1.30, 1.67, COAL, 9),
            ((23.87,-.94), (25.31,-3.41), 1.60, 1.25, 1.71, COAL, -14),
            ((24.13,-3.73), (25.58,-4.84), 1.29, .98, 1.38, SLATE, 8),
            ((22.81,-4.32), (24.59,-5.25), 1.18, .84, 1.40, COAL, -18),
            ((18.09,-2.17), (19.81,-3.56), .76, .93, 1.39, COAL, -21),
        ]):
            s.stroke(base, f"{side}_shield_{i}", c, a, b, w, d, sign*x, sign*tilt, sign*6)
        for i, (a, b, w, color) in enumerate([
            ((-2.94,.47), (-1.49,1.78), .83, SLATE),
            ((-1.80,1.65), (.55,1.92), .88, COAL),
            ((.26,1.99), (2.17,1.45), .87, SLATE),
            ((1.91,1.58), (3.28,.24), 1.06, COAL),
        ]):
            s.stroke(socket, f"{side}_arch_{i}", color, orbit(*a), orbit(*b),
                     w, .77, sign*2.07, sign*17, sign*4)

    # The iris hangs from the roof of the aperture. Two lid leaves follow it
    # part way, then separate, keeping the lower window clear at peak charge.
    eye = s.bone("eye_cradle", socket, *orbit(0, 1.72))
    upper = s.bone("upper_lid", eye, *orbit(0, 2.10))
    lower = s.bone("lower_lid", eye, *orbit(0, 1.01))

    def eye_box(bone, name, c, a, b, length, w, d, angle=0, x=0):
        retract = 0 if bone == lower else .36
        s.block(bone, name, c, *orbit(a, b+retract), length, w, d, -23+angle, x)

    eye_box(eye, "suspension", HORN, 0, 2.23, 2.50, 1.65, 1.11)
    eye_box(eye, "blood", WRAP, 0, 1.36, 1.97, 1.21, 1.54)
    eye_box(eye, "iris", EMBER, 0, 1.36, 1.12, 1.12, 1.73, 45)
    eye_box(eye, "pupil", HORN, 0, 1.36, .34, 1.31, 1.84, 13)
    for sign, side in [(-1,"heel"), (1,"point")]:
        eye_box(eye, side+"_canthus", WRAP, sign*1.05, 1.47, 1.68, .85, 1.46, sign*13)
        eye_box(eye, side+"_vein", WRAP, sign*1.88, 1.84, 1.03, .36, 1.32, sign*30)
    for sign, side in [(1, "a"), (-1, "b")]:
        eye_box(upper, side+"_hood", HORN, 0, 1.84, 3.77, 1.01, .57, -4, sign*1.12)
        eye_box(lower, side+"_lid", HORN, 0, 1.23, 1.78, .70, .61, 0, sign*1.09)
        for end, corner in [(-1, "left"), (1, "right")]:
            eye_box(lower, side+"_"+corner, HORN, end*1.29, 1.60, 1.65, .50,
                    .56, end*28, sign*1.05)
    for part, offsets in [
        (eye,   [0, -.60, -1.20, -1.10, -1.19, -1.14]),
        (upper, [0,  .09,  .51,  .36,  .47,  .41]),
        (lower, [0, -.02, -.35, -.21, -.33, -.27]),
    ]:
        s.translate(part, [(i/4, point(GRIP + up[0]*k, up[1]*k)) for i, k in enumerate(offsets)])


def hilt(s):
    grip = s.bone("two_hand_grip", u=GRIP)
    s.block(grip, "tang", HORN, 8.28, 0, 12.13, 1.13, 1.13)
    s.block(grip, "binding", WRAP, 8.28, 0, 11.84, 1.07, 1.07, cant=45)
    s.block(grip, "underwrap", HORN, 8.28, 0, 11.72, 1.17, 1.17)
    for i in range(10):
        u = 3.24 + i * 1.115
        for sign, side in [(1, "a"), (-1, "b")]:
            s.block(grip, f"{side}_fold_{i}", WRAP, u, 0, .94, 1.25, .45,
                    sign*15, sign*.494, sign*3, sign*5)
    for j, u in enumerate((2.71, 13.82)):
        s.block(grip, f"ferrule_{j}", HORN, u, 0, .39, 1.55, 1.55)
        s.block(grip, f"rim_{j}", SLATE, u, 0, .41, 1.42, 1.42, cant=45)
    pommel = s.bone("flanged_pommel", grip, 2.61)
    s.block(pommel, "cap", SLATE, .3, 0, .60, 1.18, 1.18)
    s.block(pommel, "weight", HORN, 1.29, 0, 1.93, 1.88, 1.88, cant=45)
    s.block(pommel, "neck", COAL, 1.98, 0, 1.04, 1.75, 1.75)
    s.block(pommel, "stop", SLATE, 2.47, 0, .48, 2.04, 2.04)
    for k, sign in enumerate((-1, 1)):
        s.stroke(pommel, f"flange_{k}", COAL, (.27, sign*.41), (1.06, sign*1.61), .63, 1.34)
        s.stroke(pommel, f"talon_{k}", SLATE, (.93, sign*1.16), (1.35, sign*1.83), .41, .78)
        s.block(pommel, f"stud_{k}", SLATE, 1.09, 0, 1.13, 1.13, .52, 45, sign*1.06)
        s.block(pommel, f"chape_{k}", HORN, 1.14, 0, .68, .68, .57, 45, sign*1.17)


def scales(s):
    # Paired flanks: a descending run of broad shields, smaller return scales
    # along the belly, then a splayed fan following the curve of the axe head.
    for sign, side in [(1, "a"), (-1, "b")]:
        mantle = s.bone("mantle_" + side, "cleaver_core", 22, 2, sign*1.4)
        fan = s.bone("head_scales_" + side, "cleaver_core", 41, 0, sign*1.2)

        def plate(parent, name, c, a, b, w, d, x, cant, lift):
            s.stroke(parent, name, c, a, b, w, d, sign*x, sign*cant, sign*lift)

        for i, (u, h, run, fall, w) in enumerate([
            (21.69,3.40, 24.48,.48, 2.20), (24.25,3.24, 26.59,.20, 2.43),
            (26.95,3.13, 29.09,.07, 2.44), (29.73,2.90, 31.49,-.03, 2.49),
            (32.64,2.79, 34.26,.08, 2.68), (35.30,2.71, 37.07,.15, 2.48),
            (38.01,2.91, 40.09,.54, 2.55), (40.85,3.33, 43.88,1.38, 2.31),
        ]):
            # The turn at the ridge is shared by the crown and its hanging tip.
            tilt = (11, 18, 16, 14, 20, 17, 16, 13)[i]
            plate(mantle, f"scute_{i}", COAL, (u,h-.43), (run,fall), w*1.10, 1.22, 1.52, tilt, 4)
            crest = SLATE if i in (1,3,4,6) else COAL
            plate(mantle, f"ridge_{i}", crest, (u+.41,h+.18), (run-.65,fall+.49),
                  w*.78, .81, 1.69, tilt+10, 7)
            plate(mantle, f"spur_{i}", COAL, (run-1.16,fall+1.34), (run+.55,fall-.45),
                  w*.65, .94, 1.82, 23, 5)
        for i, (u, h, run, fall, w) in enumerate([
            (24.33,-.50, 26.12,-2.62, 1.76), (26.52,-.42, 28.60,-1.93, 1.72),
            (28.85,-.41, 31.64,-1.77, 1.84), (31.33,-.39, 34.53,-2.22, 1.92),
            (34.07,-.33, 37.06,-2.31, 1.98), (36.87,-.15, 40.31,-2.13, 2.06),
            (39.46,.04, 42.71,-1.92, 2.13),
        ]):
            plate(mantle, f"belly_{i}", COAL, (u,h), (run,fall), w, 1.00, 1.53, -16, -4)
            plate(mantle, f"keel_{i}", HORN, (u-.34,h+.35), (run-.06,fall+.46),
                  1.49, .87, 1.77, -24, -7)

        # Hand-placed taper and different departure angles break the regular
        # rhythm of the neck. Roots overlap, tips sink towards the bevel.
        rows = [
            (41.8,2.85, 45.90,3.34, 1.94, 1.61, 18),
            (45.0,3.25, 48.11,4.04, 1.82, 1.38, 16),
            (47.6,3.56, 50.45,5.43, 1.70, 1.19, 17),
            (49.7,3.36, 52.80,5.71, 1.56, 1.06, 19),
            (50.2,2.33, 53.94,3.87, 1.84, 1.12, 13),
            (50.5,1.14, 54.19,1.77, 1.56, 1.08, 12),
            (49.6,.12, 53.30,-.26, 1.61, 1.10, -9),
            (47.5,-1.17, 51.45,-2.16, 1.81, 1.16, -19),
            (45.6,-2.04, 48.50,-3.86, 1.41, 1.15, -17),
            (43.6,-2.32, 45.76,-4.71, 1.88, 1.16, -22),
            (41.1,-1.34, 42.97,-5.03, 1.68, 1.18, -18),
            (41.9,-.12, 45.16,-2.70, 2.08, 1.54, -13),
            (44.8,-.19, 48.22,-1.84, 1.77, 1.53, -15),
            (46.0,1.63, 50.53,2.79, 1.98, 1.45, 19),
            (47.2,.84, 51.26,.73, 1.67, 1.52, 15),
            (42.5,1.33, 46.97,2.26, 1.89, 1.61, 14),
            (41.1,.48, 44.66,-.40, 1.61, 1.77, -19),
            (44.3,.64, 48.92,.56, 1.71, 1.69, 16),
        ]
        for i, (u, h, run, fall, w, x, roll) in enumerate(rows):
            a, b = np.array([u,h]), np.array([run,fall])
            v = b - a
            n = np.array([-v[1],v[0]]) / np.linalg.norm(v)
            if sign < 0:
                b += n * (.19 if roll < 0 else -.24)
            plate(fan, f"shield_{i}", COAL, a, b-.20*v, w*1.05, 1.04, x, roll, -6)
            crest = SLATE if i in (2,4,9,13,15) else HORN if i in (6,8,11,16) else COAL
            # Point the leading corner of each scale into the sweep.
            lean = .40*w if roll > 0 else -.40*w
            centre = a+.64*v
            plate(fan, f"point_{i}", crest, centre-.21*v-lean*n, centre+.21*v+lean*n,
                  w*1.04, .80, x+.10, roll+lean*6, -10)
            if i in (0,1,3,5,7,9,11,12,14,16,17):
                plate(fan, f"carina_{i}", COAL, a-.05*v-.42*n, a+.76*v+.05*n,
                      w*.58, .72, x+.34, roll, -6)


def camera_frame(direction, roll):
    up = (1, 0, 0) if not direction[0] else (0, 0, -1)
    right, top, view = preview.build_camera_basis(np.array(direction, dtype=float), up)
    return preview.matrix_zyx(0, 0, -roll) @ np.array([right, top, view])


def render(scene, pose, size, direction, roll=0, detail=None, bg=(222,222,220), aa=2):
    """Rotate the entire scene into the previewer's studio. Keep paired crops locked."""
    basis = camera_frame(direction, roll)
    faces, vertices = pose
    quads = [(corners @ basis.T, uv, tex) for corners, uv, tex in faces]
    pts = vertices @ basis.T
    crop = None
    if detail:
        u, h, span = detail
        centre = basis @ point(u, h)
        crop = np.array([centre + [-span/2, 0, 0], centre + [span/2, 0, 0]])
    shot = dict(res=[aa*n for n in size], margin=1 if detail else 1.075, view="south")
    im = preview.rasterize_scene(scene, quads, pts, shot, bg_rgb=bg, fixed_pts=crop)
    return im.resize(size, Image.Resampling.LANCZOS)


def lettering(size, style="normal"):
    mac = Path("/System/Library/Fonts/Supplemental")
    faces = {"normal": (mac / "Arial.ttf", "DejaVuSans.ttf"),
             "bold": (mac / "Arial Bold.ttf", "DejaVuSans-Bold.ttf"),
             "title": (mac / "Baskerville.ttc", "DejaVuSerif.ttf"),
             "mono": (mac.parent / "Menlo.ttc", "DejaVuSansMono.ttf")}
    for face in faces[style]:
        try:
            return ImageFont.truetype(str(face), size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def sheet(scene, aa=2):
    rest = scene.collect_quads()
    awake = scene.collect_quads(CLIP, PEAK)
    dx, dy, dz = np.ptp(rest[1], axis=0)
    ink, dusk, red = "#24242E", "#62636C", "#942337"
    paper, light, steel = (227,226,222), (236,235,231), (214,217,219)
    out = Image.new("RGB", (3600, 2950), ink)
    pen = ImageDraw.Draw(out)

    def text(x, y, label, size, color=ink, style="normal", anchor="lm"):
        pen.text((x,y), label, fill=color, font=lettering(size,style), anchor=anchor)

    text(65, 53, "MONSTER HUNTER WORLD    /    ICEBORNE                                     GREAT SWORD      30", 26, "#BFC0CD", "mono")
    text(60, 136, "Black Fatalis Blade", 92, "#F5F3EB", "title")
    text(2622, 86, "W1    /    SCULPTED SILHOUETTE", 37, "#F5F3EB", "bold", "rm")
    text(2622, 141, "FLAT PALETTE     +     CHARGE STUDY", 26, "#BFC0CD", "mono", "rm")
    for i, color in enumerate(COLORS):
        x = 2754 + i*132
        pen.rectangle((x,63,x+115,149), fill=color, outline="#787985", width=2)

    def panel(rect, number, title, note, view, roll=0, crop=None, pose=rest, bg=paper):
        left, top, right, bottom = rect
        w, h = right-left, bottom-top
        gap = 90
        pen.rectangle((left,top,right-1,bottom-1), fill=bg)
        frame = render(scene, pose, (w,h-gap), view, roll, crop, bg, aa)
        out.paste(frame, (left,top+gap))
        text(left+52, top+49, number, 27, red, "mono")
        text(left+124, top+48, title, 32, ink, "bold")
        text(right-50, top+48, note, 25, dusk, "mono", "rm")

    panel((0,210,2180,1270), "01", "Hero  /  three-quarter", "DORMANT", (1,-.56,-.46), 6, bg=steel)
    lock = (21.4,-2.40,19.50)
    panel((2184,210,3600,738), "02", "Guard hollow", "AT REST", (1,0,0), crop=lock, bg=light)
    panel((2184,742,3600,1270), "03", "Eye awakened", "CHARGE  /  0.50 s", (1,0,0), crop=lock, pose=awake, bg=light)
    panel((0,1274,1798,1880), "04", "Side A", "+X   /   BROADSIDE", (1,0,0))
    panel((1802,1274,3600,1880), "05", "Side B", "-X   /   BROADSIDE", (-1,0,0))
    panel((0,1884,1798,2180), "06", "Spine profile", "-Z   /   REAR", (0,0,-1), bg=light)
    panel((1802,1884,3600,2180), "07", "Edge profile", "+Z   /   FRONT", (0,0,1), bg=light)
    panel((0,2184,1798,2850), "08", "Dorsal spines", "SHOULDER TO CREST", (1,-.28,-.46), 0, (31.1,3.16,28.4), bg=steel)
    panel((1802,2184,3600,2850), "09", "Charged pose", "REVERSE   /   0.50 s", (-1,.43,.42), -9, pose=awake)
    text(57, 2901, f"{len(scene.elements)} CUBES     /     0 MESHES     /     {len(scene.groups)} BONES", 26, "#D6D6DC","mono")
    text(3543, 2901, f"{dy:.2f} BB   LENGTH        {dz:.2f} BB   BREADTH        {dx:.2f} BB   THICKNESS", 26, "#D6D6DC","mono","rm")
    SHEET.parent.mkdir(exist_ok=True)
    out.save(SHEET)


def main():
    blade = Sword()
    forge(blade)
    dorsal(blade)
    collar(blade)
    hilt(blade)
    scales(blade)
    blade.save()
    scene = preview.BBScene(MODEL)
    _, verts = scene.collect_quads()
    sides = np.array([e["to"] for e in blade.elements]) - [e["from"] for e in blade.elements]
    print(f"{len(scene.elements)} cubes, {len(scene.groups)} bones. Minimum dimension {sides.min():.3f} BB")
    print("XYZ bounds in BB", vec(verts.min(axis=0)), vec(verts.max(axis=0)))
    print("XYZ extent in BB", vec(np.ptp(verts, axis=0)), flush=True)
    sheet(scene)
    print(MODEL, SHEET, sep="\n")


if __name__ == "__main__":
    main()
