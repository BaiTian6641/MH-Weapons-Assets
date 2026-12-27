#!/usr/bin/python3
"""Trembling Hels • W1. Run with Python 3, Pillow and NumPy.

+Z points down the bore. The edit pose is fully shouldered. Swatches are
embedded, and the plate is rendered from the saved Blockbench 5 file.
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
MODEL = ROOT / "Model/Gogmazios_HBG_W1.bbmodel"
SHEET = ROOT / "Preview/w1_silhouette_sheet.png"
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "_inputs"))
import preview_bbmodel_fast as preview

PALETTE = {
    "oiled_iron": "#292D3C",
    "abyss_indigo": "#334479",
    "gunmetal_edge": "#566077",
    "tarnished_gold": "#AA814D",
    "charred_leather": "#382E32",
    "fire_blast": "#F86B18",
}
IRON, INDIGO, EDGE, GOLD, HIDE, FIRE = range(6)
ZERO = (0, 0, 0)
X, Y, Z = np.eye(3)
rot = preview.matrix_zyx
v = np.asarray
AIM, CARRY = "drawn_aiming", "sheathed_folded"
RELOAD, FIRE_TEST = "reload_drum", "fire_recoil"


def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "trembling-hels/w1/" + key))


def xyz(a):
    return np.round(a, 6).tolist()


def norm(a):
    return a / np.linalg.norm(a)


def euler(frame):
    """Return Blockbench ZYX angles for an orthonormal cube frame."""
    c = math.hypot(frame[0, 0], frame[1, 0])
    if c < 1.e-8:
        x, z = math.atan2(-frame[1, 2], frame[1, 1]), 0.
    else:
        x = math.atan2(frame[2, 1], frame[2, 2])
        z = math.atan2(frame[1, 0], frame[0, 0])
    return np.degrees([x, math.atan2(-frame[2, 0], c), z])


def swatch(i, name):
    chip = Image.new("RGBA", (16, 16), PALETTE[name])
    if i == FIRE:
        chip.putalpha(32)  # Blockbench emissive material, fullbright single frame
    png = io.BytesIO()
    chip.save(png, "PNG")
    return dict(name=name + ".png", uuid=uid("color/" + name), id=str(i),
                path="", internal=True, visible=True, file_format="png",
                width=16, height=16, uv_width=16, uv_height=16,
                render_mode="emissive" if i == FIRE else "default",
                source="data:image/png;base64," + base64.b64encode(png.getvalue()).decode())


class Armature:
    def __init__(self):
        self.file = dict(meta=dict(format_version="5.0", model_format="free", box_uv=False),
                         name="Trembling Hels | Gogmazios HBG W1", model_identifier="gogmazios_hbg_w1",
                         resolution=dict(width=16, height=16), groups=[], outliner=[], elements=[],
                         textures=[swatch(i, name) for i, name in enumerate(PALETTE)], animations=[])
        self.tree = {}

    def bone(self, name, pivot=ZERO, parent=None):
        key = uid("joint/" + name)
        self.file["groups"].append(dict(name=name, uuid=key, origin=xyz(pivot), rotation=ZERO,
                                        isOpen=False, export=True, visibility=True, autouv=0))
        node = dict(uuid=key, children=[])
        children = self.file["outliner"] if parent is None else self.tree[parent]["children"]
        children.append(node)
        self.tree[name] = node
        return name

    def cube(self, bone, name, center, size, material, angles=ZERO, **sides):
        half = v(size) / 2
        key = uid(bone + "/" + name)
        faces = {s: dict(uv=[0, 0, 16, 16], texture=sides.get(s, material)) for s in preview.FACES}
        cube = dict(type="cube", uuid=key, name=name, box_uv=False, autouv=0, export=True,
                    color=material, visibility=True, origin=xyz(center), rotation=xyz(angles),
                    faces=faces, to=xyz(center + half))
        cube["from"] = xyz(center - half)
        self.file["elements"].append(cube)
        self.tree[bone]["children"].append(key)

    def span(self, bone, name, p, q, width, height, material, normal=Y, lap=.18, **sides):
        """Join two stations along local Z, preserving the selected face normal."""
        axis = norm(v(q) - p)
        right = norm(np.cross(normal, axis))
        frame = np.column_stack((right, np.cross(axis, right), axis))
        self.cube(bone, name, (v(p) + q) / 2, (width, height, np.linalg.norm(v(q) - p) + lap),
                  material, euler(frame), **sides)

    def clip(self, name, length, tracks):
        animators = {}
        for (bone, channel), points in tracks.items():
            animator = animators.setdefault(self.tree[bone]["uuid"], dict(name=bone, type="bone", keyframes=[]))
            for time, vector in points:
                animator["keyframes"].append(dict(channel=channel, time=time, interpolation="linear",
                    uuid=uid(f"{name}/{bone}/{channel}/{time}"), data_points=[dict(zip("xyz", map(str, xyz(vector))))]))
        self.file["animations"].append(dict(name=name, uuid=uid("clip/" + name), length=length,
                                            loop="hold", snapping=8, override=True, animators=animators))


def radial(angle):
    """Clockwise from the top of the ring as seen from the muzzle."""
    a = math.radians(angle)
    return X * math.sin(a) + Y * math.cos(a)


def rim(m, bone, name, z, radius, thickness, depth, count, skip=(), front=EDGE):
    # Segments meet at the outer polygon. The inner corners bed into each other.
    chord = 2 * (radius + thickness / 2) * math.tan(math.pi / count)
    for i in range(count):
        if i in skip:
            continue
        a = 360 * i / count
        m.cube(bone, f"{name}_{i:02}", radius * radial(a) + Z*z, (chord, thickness, depth),
               IRON, (0, 0, -a), south=front, north=EDGE)


def octagon(m, bone, name, z0, z1, r, mat, front=None):
    # Four intersecting rectangular prisms give a solid eight-flat shaft.
    for i in range(4):
        m.cube(bone, f"{name}_{i}", Z * ((z0+z1)/2), (r*.828427, 2*r, z1-z0),
               mat, (0, 0, 45*i), south=mat if front is None else front)


def thorn(m, bone, name, angle, r, z, rake, length, width, mat):
    """A stepped, raked spike. The last two cuts narrow to a blunt pixel point."""
    axis = radial(angle) * math.cos(math.radians(rake)) + Z * math.sin(math.radians(rake))
    start = Z*z + radial(angle)*r
    sections = [(0, .42, 1.), (.36, .73, .67), (.68, 1, .32)]
    if length > 6:
        sections = [(0, .32, 1.), (.27, .59, .72), (.54, .82, .46), (.77, 1, .235)]
    for i, (a, b, w) in enumerate(sections):
        d = width*w
        m.cube(bone, f"{name}_{i}", start + axis * (length*(a+b)/2),
               (d, length*(b-a), d), mat, (rake, 0, -angle), down=IRON, up=EDGE)


def hammer(m, bone, name, angle, r, z, size=1):
    # Inset neck, oversailing rectangular poll and a dark gold striking face.
    for part, offset, dims, mat, top in (
            ("tenon", .61, (1.14, 1.74, 1.25), IRON, IRON),
            ("poll", 1.61, (2.15, .73, 2.06), EDGE, GOLD)):
        m.cube(bone, f"{name}_{part}", radial(angle)*(r+offset*size) + Z*z,
               v(dims)*size, mat, (0, 0, -angle), up=top, down=IRON, north=IRON)


# Ring centres, apothems, radial thickness, axial depth and number of flats.
HOOPS = [
    ("stock_yoke",    -17.6, 4.38, .84, 1.55, 12),
    ("breech_band",    -5.1, 4.96, .98, 2.32, 12),
    ("guide_hoop",      7.2, 5.64, .88, 1.53, 12),
    ("anvil_wheel",    20.4, 6.82, 1.08, 2.06, 16),
    ("muzzle_crown",   29.0, 7.62, .89, 1.42, 16),
]


def cage(m):
    for i, (bone, z, r, thick, depth, count) in enumerate(HOOPS):
        m.bone(bone, Z*z, "trunnion_slide" if i > 2 else "frame")
        rim(m, bone, "forged_arc", z, r, thick, depth, count, (0, 8) if i == 4 else ())
        if i == 4:
            # Split the two crescents at the poles, like the open jaw in ref 03.
            for a in (22.5, 157.5, 202.5, 337.5):
                hammer(m, bone, f"horn_socket_{a}", a, r, z, .78)
            for a, rake, length, width in [(22.5, 22, 4.45, 1.05), (56, 46, 7.1, 1.24),
                                           (90, 74, 11.25, 1.56), (124, 46, 7.1, 1.24),
                                           (157.5, 22, 4.45, 1.05)]:
                for s in [-1, 1]:
                    thorn(m, bone, f"lance_{s*a}", s*a, r+.12, z, rake, length, width*1.14, INDIGO)
            continue
        lugs = [(60, 300), (30, 330), (90, 270), (0, 45, 135, 180, 225, 315)][i]
        for a in lugs:
            hammer(m, bone, f"anvil_{a}", a, r, z, [.86, .93, .89, 1.12][i])
        angles = [(0, 162), (62, 298), (0, 180), (67.5, 112.5, 247.5, 292.5)][i]
        for a in angles:
            thorn(m, bone, f"barb_{a}", a, r+.08, z, [-38 if a == 162 else -7, -24, -10, 24][i],
                  [4.72, 3.2, 4.23, 3.55][i], 1.37, IRON if i < 3 else INDIGO)
        for a in [(90, 270), (45, 135, 225, 315), (0, 180), (0, 45, 135, 180, 225, 315)][i]:
            inside = [2.28, 2.52, 1.85, 2.15][i]
            m.cube(bone, f"spoke_{a}", radial(a)*((r+inside)/2)+Z*z,
                   (.86, r-inside+.42, 1.08), IRON, (0, 0, -a), south=EDGE)

    # Leave a clear broadside window. The two forward rails telescope with the cage.
    for i in range(4):
        _, z, r, *_ = HOOPS[i]
        _, end, radius, *_ = HOOPS[i+1]
        bone = "fixed_stays" if i < 2 else "sliding_stays"
        for a in ((32, 108, 252, 328) if i == 0 else (38, 142, 218, 322)):
            n = radial(a)
            start = z-1.35 if i == 2 else z
            p, q = n*(r-.22) + Z*start, n*(radius-.22) + Z*end
            m.span(bone, f"tie_{i}_{a}", p, q, .60, .68, IRON, normal=n, up=EDGE)
            if i in (1, 2):
                m.span(bone, f"swage_{i}_{a}", q-(q-p)*.17, q, 1.02, 1.02,
                       EDGE, normal=n, south=GOLD, north=GOLD)
    # The forward sockets attach to the static outer bearing, clear of the slide.
    for a in (22.5, 90, 157.5, 202.5, 270, 337.5):
        n = radial(a)
        m.span("muzzle_crown", f"crown_spoke_{a}", n*3.35+Z*27.45, n*7.67+Z*29,
               1.04, .93, INDIGO, normal=Z, north=IRON)
    rim(m, "muzzle_crown", "bushing", 27.61, 3.71, .72, 1.16, 8, front=IRON)


def cannon(m):
    chamber = m.bone("fire_blast_chamber", Z*(-3.8), "frame")
    octagon(m, chamber, "molten_glass", -4.9, 3.15, 2.5, FIRE)
    octagon(m, chamber, "locking_band", -4.44, -3.48, 2.98, IRON, GOLD)
    octagon(m, chamber, "seal", 2.12, 3.22, 2.83, GOLD, IRON)
    for a in range(0, 360, 60):
        n = radial(a)
        m.span(chamber, f"flute_{a}", n*2.59-Z*3.65, n*2.4+Z*2.68, 1.24, .64,
               INDIGO, normal=n, south=IRON)
    octagon(m, chamber, "slide_socket", 3.0, 8.55, 2.22, IRON, EDGE)
    octagon(m, chamber, "muzzle_guide", 7.68, 8.93, 2.49, INDIGO, GOLD)

    bore = m.bone("barrel_recoil", Z*8, "trunnion_slide")
    octagon(m, bore, "piston", 6.12, 21.11, 1.31, IRON)
    for a in range(0, 360, 45):
        n = radial(a)
        m.span(bore, f"taper_{a}", n*1.57+Z*7.7, n*1.14+Z*21, 1.35, .69,
               INDIGO, normal=n, south=GOLD)
    octagon(m, bore, "fore_seat", 19.52, 22.3, 2.24, IRON, GOLD)
    octagon(m, bore, "throat", 21.76, 27.85, 1.86, INDIGO, IRON)
    for a in range(0, 360, 45):
        n = radial(a)
        m.span(bore, f"flare_{a}", n*1.44+Z*21.94, n*2.37+Z*27.46, 2.00, 1.34,
               INDIGO, normal=n)
        m.span(bore, f"ogive_{a}", n*2.44+Z*26.84, n*1.75+Z*32.46, 2.15, 1.16,
               INDIGO, normal=n, south=EDGE, down=IRON)
        if a % 90 == 0:
            for s in [-1, 1]:
                start = n*2.88 + Z*28.45 + s*.95*radial(a+90)
                m.span(bore, f"chevron_{a}_{s}", start, n*2.56+Z*31.45, .34, .34, GOLD, normal=n)
            m.cube(bore, f"boss_{a}", n*2.78 + Z*29.66, (.87, .46, .87),
                   GOLD, (0, 45, -a), up=FIRE if a in (90, 270) else GOLD)
    rim(m, bore, "bore_lip", 32.38, 1.99, .82, 1.21, 8)
    rim(m, bore, "bore_inset", 32.44, 1.56, .36, .78, 8, front=GOLD)
    octagon(m, bore, "recess", 27.55, 31.04, 1.77, IRON, FIRE)


HINGE = v([4.55, -.56, -20.30])
HUB = v([-4.36, -5.37, -5.18])


def stock(m):
    # Curve of the horn in the shoulder view, with a solid comb and a splayed heel.
    b = m.bone("folding_stock", HINGE, "frame")
    m.cube("stock_yoke", "knuckle", (1.54, -.56, -19.08), (5.45, 2.74, 2.42), IRON)
    m.cube("stock_yoke", "hinge_pin", HINGE, (1.46, 4.24, 1.44), EDGE, up=GOLD, down=GOLD)
    m.cube(b, "pivot_saddle", (2.22, -.56, -20.71), (5.18, 2.75, 1.54), IRON, east=GOLD)
    stations = [(-19.96, -.58), (-23.7, -1.34), (-26.84, -.69), (-29.21, .50), (-32.22, -.89)]
    for i, ((z0, y0), (z1, y1)) in enumerate(zip(stations, stations[1:])):
        for j, (w, h, mat) in enumerate([(3.46, 4.46, INDIGO), (4.55, 2.76, IRON)]):
            m.span(b, f"haunch_{i}_{j}", (0, y0, z0), (0, y1, z1), w, h, mat,
                   lap=.66 + .15*j, down=IRON, up=HIDE if i in (1, 2) and not j else INDIGO)
    m.cube(b, "comb_ridge", (0, 1.63, -29.13), (3.48, 1.52, 2.85), INDIGO, (5, 0, 0))
    m.cube(b, "throat_ridge", (0, -2.54, -23.71), (3.42, 1.71, 2.42), IRON)
    m.cube(b, "heel_plate", (0, -1.25, -32.04), (4.65, 5.46, 1.60), IRON, (10, 0, 0), up=EDGE)
    m.cube(b, "shoulder_pad", (0, -1.30, -32.82), (4.12, 4.86, .86), HIDE, (10, 0, 0))
    for s in [-1, 1]:
        m.cube(b, f"pad_welt_{s}", (s*1.83, -1.35, -33.14), (.49, 4.49, .44),
               IRON, (10, 0, 0), north=EDGE)
    m.cube(b, "heel_cuff", (0, -1.95, -29.46), (5.05, 2.18, 1.77), EDGE, (-14, 0, 0), down=GOLD)
    for s in [-1, 1]:
        m.span(b, f"cheek_{s}", (s*2.12, -1.77, -23.9), (s*2.12, .47, -29.96),
               .60, 1.94, INDIGO, lap=.5, down=EDGE)
        m.cube(b, f"clasp_{s}", (s*2.29, -.34, -28.86), (.84, 4.06, 1.48),
               IRON, (-14, 0, 0), up=GOLD)
        m.cube(b, f"key_{s}", (s*2.67, .23, -29.03), (.4, 1.13, 1.13), GOLD, (45, 0, 0))
    thorn(m, b, "heel_fang", 180, 2.82, -29.16, -14, 3.58, 1.51, IRON)


def receiver(m):
    b = m.bone("receiver", -11*Z, "frame")
    m.cube(b, "bridge", (0, -.48, -12.27), (4.5, 3.91, 15.88), IRON, down=EDGE)
    m.span(b, "arched_comb", (0, .42, -19.87), (0, 2.35, -6.25), 3.38, 2.35, INDIGO, lap=.68)
    m.cube(b, "loading_block", (0, -.79, -6.89), (5.28, 4.46, 3.75), IRON, (-9, 0, 0))
    for s in [-1, 1]:
        m.span(b, f"flank_{s}", (2.04*s, -.78, -18.55), (2.53*s, 1.41, -6.3),
               .95, 2.54, INDIGO, down=IRON)
        m.span(b, f"cheek_inlay_{s}", (2.45*s, -.86, -16.64), (2.97*s, 1.51, -6.15),
               .36, .39, GOLD)
        m.span(b, f"brow_{s}", (1.82*s, 1.33, -12.6), (1.82*s, 2.67, -6.45),
               .97, 1.45, IRON, up=EDGE)
    m.cube(b, "sight_bed", (0, 3.1, -9.18), (2.24, 1.23, 5.86), IRON)
    m.cube(b, "rear_notch", (0, 3.98, -10.18), (2.04, 1.22, 2.78), EDGE, north=IRON)
    for s in [-1, 1]:
        m.cube(b, f"sight_ear_{s}", (.83*s, 4.71, -10.32), (.55, .97, 2.5), IRON, north=GOLD)

    grip = m.bone("pistol_grip", (0, -2.2, -13.65), b)
    m.cube(grip, "tang", (0, -2.26, -13.69), (3.17, 1.63, 5.2), IRON, (8, 0, 0))
    m.cube(grip, "palm_swell", (0, -5.75, -14.9), (2.28, 6.88, 2.53), HIDE, (19, 0, 0))
    m.cube(grip, "ferrule", (0, -3.39, -14.15), (2.72, .78, 3.04), INDIGO, (19, 0, 0), down=GOLD)
    m.cube(grip, "backstrap", (0, -5.76, -16.08), (2.06, 6.53, .6), IRON, (19, 0, 0))
    m.cube(grip, "grip_cap", (0, -8.95, -16.02), (2.76, 1.13, 3.36), IRON, (13, 0, 0), up=GOLD)
    m.cube(grip, "pommel", (0, -9.42, -16.10), (2.02, .68, 2.26), EDGE, (13, 0, 0))
    m.span(grip, "guard_floor", (0, -5.65, -13.75), (0, -5.49, -10.47), 1.03, .57, EDGE)
    m.span(grip, "guard_bow", (0, -5.53, -10.48), (0, -4.32, -9.41), 1.03, .60, IRON)
    m.span(grip, "guard_return", (0, -4.38, -9.41), (0, -2.31, -9.13), 1.03, .65, IRON)
    trigger = m.bone("trigger", (0, -2.31, -11.32), grip)
    m.cube(trigger, "sear", (0, -3.27, -11.79), (.68, 2.24, .59), GOLD, (23, 0, 0))
    m.cube(trigger, "hook", (0, -4.30, -11.96), (.71, .54, 1.03), GOLD, (-24, 0, 0))

    fore = m.bone("fore_handguard", (0, -5.56, 1.12), "frame")
    m.span(fore, "rear_bail", (0, -4.31, -5.1), (0, -6.35, -2.78), 2.28, 1.72, IRON)
    m.span(fore, "nose_bail", (0, -6.06, 5.25), (0, -4.71, 7.44), 2.47, 1.81, IRON)
    m.cube(fore, "support_grip", (0, -6.03, 1.12), (2.94, 2.13, 8.3), HIDE, (-2, 0, 0))
    m.cube(fore, "keel", (0, -6.94, 1.12), (2.45, .68, 8.2), INDIGO, (-2, 0, 0))
    for z in [-2.49, 4.97]:
        m.cube(fore, f"stop_{z}", (0, -5.98, z), (3.48, 2.8, 1.18), IRON,
               (-7, 0, 0), up=EDGE, north=GOLD)


def magazine(m):
    m.cube("receiver", "feed_chute", (-2.32, -3.48, -5.18), (3.04, 3.38, 3.47),
           IRON, (0, 0, -26), south=EDGE)
    m.cube("receiver", "drum_lock", (-3.89, -2.62, -5.18), (2.58, 1.53, 3.24), EDGE)
    case = m.bone("detachable_drum", HUB, "frame")
    drum = m.bone("ammo_index", HUB, case)
    for i in range(4):
        m.cube(case, f"shell_{i}", HUB, (3.81, 6.26, 2.593), IRON, (i*45, 0, 0))
        m.cube(drum, f"cap_{i}", HUB-2.03*X, (.62, 5.37, 2.224), INDIGO, (i*45, 0, 0))
    for i in range(8):
        a = 45*i
        n = rot(a, 0, 0) @ Y
        m.cube(case, f"rim_{i}", HUB+3.01*n-1.84*X, (1.02, .68, 2.77),
               EDGE, (a, 0, 0), up=IRON)
        m.cube(drum, f"pawl_{i}", HUB+1.94*n-2.41*X, (.41, .98, .58),
               GOLD if i%2 == 0 else IRON, (a, 0, 0))
    m.cube(drum, "ratchet", HUB-2.33*X, (1.08, 2.24, 2.24), IRON, (45, 0, 0))
    m.cube(drum, "hex_lock", HUB-2.88*X, (.44, 1.13, 1.13), GOLD, (45, 0, 0))
    m.cube(case, "feed_pin", HUB+2.01*X, (1.07, 2.8, 2.8), EDGE, (45, 0, 0))


# The bow tips meet the guide eyes in X when folded. The surplus draw cord
# feeds back through the eye along the frame, without lengthening the cubes.
PIVOT = v([7.52, 0., 20.35])
NOCK = v([13.92, 0., 17.47])
TRAVEL = 5.18
FOLD = 68.
STOWED = PIVOT + rot(0, FOLD, 0) @ (NOCK-PIVOT) - TRAVEL*Z
EYE = v([STOWED[0], 0., 7.2])


def shields(m, folded):
    for side, s in [("left", -1), ("right", 1)]:
        reflect = v([s, 1., 1.])
        pivot, nock, eye = [p*reflect for p in (PIVOT, NOCK, EYE)]
        arm = m.bone("bow_shield_" + side, pivot, "trunnion_slide")
        m.cube("anvil_wheel", "clevis_" + side, pivot-.35*s*X, (2.32, 3.27, 2.56), IRON)
        m.cube("anvil_wheel", "pin_" + side, pivot, (1.17, 4.29, 1.27), EDGE, up=GOLD, down=GOLD)
        elbow = v([11.54*s, 0., 19.93])
        m.span(arm, "spar", pivot, elbow, 1.92, 2.54, IRON, lap=.58)
        m.span(arm, "beak", elbow, nock, 1.46, 1.64, INDIGO, lap=.73)
        for j in (-1, 1):
            m.span(arm, f"scute_{j}", pivot+Y*j*1.43+.68*s*X, elbow+Y*j*1.08,
                   1.11, 1.67, INDIGO, lap=.27, up=EDGE if j==1 else IRON)
            m.span(arm, f"lip_{j}", elbow+Y*j*1.06, nock+Y*j*.55,
                   1.19, .83, IRON, lap=.4, up=EDGE if j==1 else IRON)
        m.span(arm, "ridge", pivot+Z*.94, elbow+Z*.98, .6, .8, GOLD, lap=.29)
        m.cube(arm, "nock", nock, (1.25, 2.27, 1.4), IRON, (0, s*38, 0), up=GOLD, down=GOLD)
        m.span(arm, "spur", nock, nock+.57*s*X-1.99*Z, .81, 1.05, INDIGO, lap=.45)
        line = m.bone("draw_cord_" + side, eye, "frame")
        m.cube("breech_band", "takeup_" + side, (6*s, 0, -4.84), (2.79, 1.07, 1.26), IRON)
        m.cube("breech_band", "catch_" + side, (eye[0], 0, -4.58), (1.09, 1.74, 1.71),
               EDGE, south=GOLD)
        m.span(line, "cord", eye, nock, .39, .39, IRON, lap=.37, up=EDGE)
        folded[arm, "rotation"] = [(0, (0, s*FOLD, 0))]
        yaw = math.degrees(math.atan2(*(nock-eye)[[0, 2]]))
        pull = STOWED[2] - EYE[2] - np.linalg.norm(nock-eye)
        folded[line, "rotation"] = [(0, (0, -yaw, 0))]
        folded[line, "position"] = [(0, pull*Z)]


def build():
    m = Armature()
    m.bone("frame")
    m.bone("fixed_stays", ZERO, "frame")
    m.bone("trunnion_slide", Z*7.2, "frame")
    m.bone("sliding_stays", Z*7.2, "trunnion_slide")
    cage(m)
    cannon(m)
    stock(m)
    receiver(m)
    magazine(m)
    folded = {
        ("folding_stock", "rotation"): [(0, (0, -180, 0))],
        ("trunnion_slide", "position"): [(0, -TRAVEL*Z)],
    }
    shields(m, folded)

    # Blocking poses and short travel tests only. Rest is the drawn silhouette.
    m.clip(AIM, 1, {("frame", "rotation"): [(0, ZERO)]})
    m.clip(CARRY, 1, folded)
    m.clip(RELOAD, 1, {
        ("detachable_drum", "position"): [(0, ZERO), (.125, -2.52*X), (.375, (-3.34, -5.42, 0)),
                                         (.625, (-3.34, -5.42, 0)), (.875, -2.52*X), (1, ZERO)],
    })
    m.clip(FIRE_TEST, .5, {
        ("barrel_recoil", "position"): [(0, ZERO), (.125, -2.24*Z), (.375, ZERO)],
        ("trigger", "rotation"): [(0, ZERO), (.125, 14*X), (.375, ZERO)],
        ("ammo_index", "rotation"): [(0, ZERO), (.125, 12*X), (.375, 45*X)],
    })
    return m.file


def perspective(pts, view, distance, aspect, margin):
    """Fit the actual projected vertices with the lens square to the chosen view."""
    right, up, d = preview.build_camera_basis(v(view, float))
    target = (pts.min(axis=0) + pts.max(axis=0)) / 2
    # Centre between the nearest perspective extrema, not the world-space ends.
    for _ in range(5):
        rel = pts - target
        depth = distance - rel @ d
        projection = (rel @ np.stack((right, up)).T) / depth[:, None]
        low = projection.min(axis=0)
        high = projection.max(axis=0)
        target += distance * .42 * ((low+high)[0]*right + (low+high)[1]*up)
    w, h = np.max(np.abs(projection), axis=0)
    fov = math.degrees(2 * math.atan(margin * max(h, w/aspect)))
    return dict(eye=target+distance*d, target=target, ortho=False, fov=fov)


def shot(scene, res, view, clip=AIM, t=0, distance=None, detail=None, margin=1.08, bg=(202, 205, 209), aa=1):
    quads, pts = scene.collect_quads(clip, t)
    spec = dict(view=view, t=t, margin=margin, res=[round(n*aa) for n in res])
    if distance:
        spec.update(perspective(pts, view, distance, res[0]/res[1], margin))
    if detail:
        # Fixed field for the breech close-up, preserving the full drum travel.
        target, height = detail
        spec.update(eye=v(target)+norm(v(view))*90, target=target, ortho=False,
                    fov=math.degrees(2*math.atan(height/180)))
    frame = preview.rasterize_scene(scene, quads, pts, spec, bg_rgb=bg)
    return frame if aa == 1 else frame.resize(res, Image.Resampling.LANCZOS)


def font(size, style="bold"):
    family, index, fallback = {
        "bold": ("Avenir Next Condensed.ttc", 0, "DejaVuSans-Bold.ttf"),
        "mono": ("Menlo.ttc", 0, "DejaVuSansMono.ttf"),
        "medium": ("Avenir Next.ttc", 2, "DejaVuSans.ttf"),
    }[style]
    try:
        return ImageFont.truetype("/System/Library/Fonts/" + family, size, index=index)
    except OSError:
        return ImageFont.truetype(fallback, size)


def plate(scene):
    # Separate flat fields keep even the blackest iron legible at contact-sheet size.
    ink, secondary, copper = "#1B2230", "#485466", "#9F421D"
    fog, pale, steel = (224, 226, 226), (233, 233, 230), (200, 207, 214)
    sheet = Image.new("RGB", (3800, 3000), "#9EA5AB")
    draw = ImageDraw.Draw(sheet)
    draw.rectangle((0, 0, 3800, 168), fill=ink)
    draw.rectangle((0, 0, 17, 168), fill=PALETTE["fire_blast"])

    def label(x, y, text, size, fill, style="bold", anchor="lm"):
        draw.text((x, y), text, font=font(size, style), fill=fill, anchor=anchor)

    label(58, 83, "TREMBLING HELS", 86, "#F6F4ED")
    label(1010, 62, "GOGMA ARTIAN    /    HEAVY BOWGUN", 35, "#E5E6EA", "medium")
    label(1010, 114, "26    GOGMAZIOS     +     FIRE BLAST", 27, "#ACB7C8", "mono")
    label(2580, 84, "W1    /    SILHOUETTE", 42, "#F6F4ED", "medium")
    for i, color in enumerate(PALETTE.values()):
        x = 3230 + 86*i
        draw.rectangle((x, 54, x+76, 115), fill=color, outline="#626B79", width=2)

    def panel(rect, idx, title, note, view, bg, clip=AIM, t=0, **kwargs):
        x0, y0, x1, y1 = rect
        w, h = x1-x0-2, y1-y0-2
        draw.rectangle((x0, y0, x0+w-1, y0+h-1), fill=bg)
        label(x0+37, y0+47, idx, 29, copper, "mono")
        label(x0+107, y0+46, title, 37, ink)
        label(x0+w-36, y0+47, note, 25, secondary, "mono", "rm")
        frame = shot(scene, (w, h-84), view, clip, t, bg=bg, aa=2, **kwargs)
        sheet.paste(frame, (x0, y0+84))

    panel((0, 169, 2110, 1360), "01", "AIMING   /   FRONT THREE-QUARTER", "SPIKED CROWN",
          (-.95, -.36, 1.04), steel, distance=99, margin=1.085)
    panel((2110, 169, 3802, 764), "02", "LEFT PROFILE", "-X", "west", pale, margin=1.095)
    panel((2110, 764, 3802, 1360), "03", "RIGHT PROFILE", "+X", "east", pale, margin=1.095)
    panel((0, 1360, 940, 2120), "04", "MUZZLE", "+Z", "south", fog, margin=1.105)
    panel((940, 1360, 1880, 2120), "05", "SHOULDER STOCK", "-Z", "north", fog, margin=1.105)
    panel((1880, 1360, 3802, 2120), "06", "REAR THREE-QUARTER", "STOCK EXTENDED",
          (1, .305, -.66), pale, margin=1.1)
    panel((0, 2120, 1810, 3002), "07", "CHAMBER   /   RELOAD", "DRUM REMOVED",
          (-1, -.035, .235), pale, RELOAD, .5, detail=((-2, -5.1, -3.8), 21.5))
    panel((1810, 2120, 3802, 3002), "08", "SHEATHED", "STOCK AND WINGS FOLDED",
          (.68, 1.74, .13), steel, CARRY, margin=1.1)
    sheet.save(SHEET)


def main():
    model = build()
    MODEL.parent.mkdir(exist_ok=True)
    SHEET.parent.mkdir(exist_ok=True)
    MODEL.write_text(json.dumps(model, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    scene = preview.BBScene(MODEL)
    print(MODEL.name, len(scene.elements), "cubes,", len(scene.groups), "bones")
    print("Smallest cube edge (BB)", min(min(v(e["to"])-e["from"]) for e in scene.elements.values()))
    for pose in (AIM, CARRY):
        _, pts = scene.collect_quads(pose)
        print(pose, "X Y Z (BB)", xyz(np.ptp(pts, axis=0)))
    plate(scene)
    print(SHEET.name)


if __name__ == "__main__":
    main()
