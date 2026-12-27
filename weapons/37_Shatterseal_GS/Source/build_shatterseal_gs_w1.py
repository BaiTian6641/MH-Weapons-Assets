#!/usr/bin/python3
"""Shatterseal • Nolan Lu's Great Sword • W1 flat-colour sculpt.
Run with Python 3, Pillow and NumPy. All dimensions are in Blockbench units.
"""
import base64
import io
import json
import math
import sys
import uuid
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "Model/Shatterseal_GS_W1.bbmodel"
SHEET = ROOT / "Preview/w1_silhouette_sheet.png"
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "_inputs"))
import preview_bbmodel_fast as preview

# Work in the coordinates of the concept sheet. Station s runs down from
# the guard. The broad polished faces look out along +Z and -Z.
SILVER, SLATE, GOLD, LIGHT, IVORY, ICE = range(6)
SWATCHES = ["#edf6ff", "#607e9d", "#c08746", "#ffda7e", "#fff5dc", "#89f3ff"]
ZERO = (0, 0, 0)
elements, groups, outliner, animations = [], [], [], []
bones = {}


def uid(tag):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "shatterseal/w1/" + tag))


def vec(values):
    return [round(float(v), 7) for v in values]


def bone(name, x, s, parent=None, z=0):
    key = uid(name)
    group = dict(name=name, uuid=key, origin=[x, -s, z], rotation=ZERO,
                 export=True, visibility=True, isOpen=False, color=0)
    groups.append(group)
    node = dict(uuid=key, children=[])
    (outliner if parent is None else bones[parent]).append(node)
    bones[name] = node["children"]
    return name


def box(b, label, x, s, z, w, h, d, color, rot=ZERO, accents=None):
    c = np.array([x, -s, z])
    r = np.array([w, h, d]) / 2
    name = f"{label}_{len(elements)+1:03d}"
    faces = {}
    for side in preview.FACES:
        m = (accents or {}).get(side, color)
        u, v = m % 3 * 8, m // 3 * 8
        faces[side] = dict(uv=[u+1, v+1, u+7, v+7], texture=0)
    cube = dict(name=name, uuid=uid(name), type="cube", box_uv=False, autouv=0,
                origin=vec(c), rotation=vec(rot), color=color, faces=faces,
                visibility=True, export=True, shade=True)
    cube.update({"from": vec(c-r), "to": vec(c+r)})
    elements.append(cube)
    bones[b].append(cube["uuid"])


def line(b, label, p, q, z, width, depth, color, extra=0, roll=0, pitch=0, accents=None):
    # Local Y points back along the chord. Local X is its right normal.
    x, s = p
    dx, ds = q[0]-x, q[1]-s
    turn = math.degrees(math.atan2(dx, ds))
    box(b, label, x+dx/2, s+ds/2, z, width, math.hypot(dx, ds)+extra,
        depth, color, (pitch, roll, turn), accents)


def inset(b, name, p, q, width, depth, z, color, extra=.12, roll=0, pitch=0):
    for side in (1, -1):
        line(b, name, p, q, side*z, width, depth, color, extra, side*roll, side*pitch)


root = bone("shatterseal", 0, -8.5)
A = bone("cluster_1_core_anchor", 0, -1, root)
B = bone("cluster_2_upper_right_corner", 3.65, 3.8, root)
C = bone("cluster_3_mid_lower_splinters", .45, 23, root)
D = bone("cluster_4_lower_right_shards", 3.2, 35, root)
grip = bone("ivory_hilt", 0, -3, A)
guard = bone("scroll_guard", 0, -.6, A)
spine = bone("acanthus_spine", -5.5, 1, A)
heel = bone("spine_break", -4.6, 28.5, A)
ray = bone("crown_lancet", 1.75, 6, B)
fan = bone("radial_fan", 3.3, 9.8, B)
wing = bone("outer_prism", 4.6, 12.5, B)
reed = bone("inner_lancet", .8, 16, C)
leaf = bone("long_medial_shard", -.75, 27, C)
toe = bone("left_tip", -4, 38.3, C)
thorn = bone("left_sliver", -3, 29, C)
dart = bone("edge_sliver", 4.7, 22, C)
spear = bone("needle_tip", .5, 38, D)
chip = bone("corner_chip", 3.8, 28, D)

# The two mercury faces are at z = +/-1 for *every* principal shard.
# Hidden laps and chisel facets live inside the two planes. At rest these
# solids fill one another's notches, with no face swaps or scale tracks.
GLASS = dict(south=SILVER, north=SILVER)
L, R, END = -5.44, 4.94, 45.44


def pane(b, x0, s0, x1, s1):
    box(b, "mirror", (x0+x1)/2, (s0+s1)/2, 0, x1-x0, s1-s0, 2, SLATE, accents=GLASS)


def shard(b, p, q, width):
    line(b, "cleave", p, q, 0, width, 2, SLATE, accents=GLASS)


def rim(b, s0, s1, side=1):
    # Plane-grind right down to the cutting land. The spine is steeper.
    base, reach, thick = (R, 1.06, .56) if side == 1 else (L, .56, 1.2)
    x, s = base + side*reach/2, (s0+s1)/2
    box(b, "land", x, s, 0, reach, s1-s0, thick, SLATE,
        accents={"east" if side==1 else "west": SILVER})
    slope = math.atan2(1-thick/2, reach)
    core = max(.32, reach/2)
    box(b, "heart", base+side*(reach-core)/2, s, 0, core, s1-s0, 1+thick/2, SLATE)
    for face in (-1, 1):
        box(b, "honed_edge", x-side*.18*math.sin(slope), s,
            face*((1+thick/2)/2-.18*math.cos(slope)), math.hypot(reach, 1-thick/2),
            s1-s0, .36, SILVER, (0, face*side*math.degrees(slope), 0),
            {"up": SLATE, "down": SLATE})


def tip(b, x0, x1):
    mid = (x0+x1)/2
    box(b, "tip_land", mid, 45.82, 0, x1-x0, .76, .56, SLATE)
    x0, x1 = max(x0, L), min(x1, R)
    mid = (x0+x1)/2
    box(b, "tip_heart", mid, 45.63, 0, x1-x0, .38, 1.28, SLATE)
    a = math.atan2(.72, .76)
    for f in (-1, 1):
        box(b, "square_grind", mid, 45.82-.18*math.sin(a), f*(.64-.18*math.cos(a)),
            x1-x0, math.hypot(.72, .76), .36, SILVER, (f*math.degrees(a), 0, 0),
            {"east": SLATE, "west": SLATE})


def glass():
    # Left foundation, broken beneath the last scroll.
    pane(A, L, 0, 1.64, 6.95)
    pane(A, L, 6.9, .44, 10.15)
    pane(A, L, 10, -1.32, 19.68)
    pane(A, L, 18.8, -2.84, 22.45)
    pane(A, L, 22.4, -4.16, 24.65)
    shard(A, (.99, 4.35), (.35, 9.66), 1.47)
    shard(A, (-.18, 9.65), (-1.98, 19.94), 1.81)
    shard(A, (-.71, 17.02), (-4.44, 24.46), 1.68)
    shard(A, (-.27, 9.35), (-2.96, 14.9), 1.84)
    rim(A, 0, 24.65, -1)
    pane(heel, L, 24.65, -3.22, 30.25)
    pane(heel, L, 30.2, -4.69, 33.24)
    shard(heel, (-3.82, 26.84), (-2.77, 21.38), 1.95)
    shard(heel, (-3.32, 26.31), (-4.59, 33.56), 1.6)
    rim(heel, 24.65, 33.24, -1)

    # Upper corner, a detached lancet and the prismatic fan.
    pane(B, 1.64, 0, R, 5.75)
    pane(B, 2.36, 5.7, 4.23, 7)
    shard(B, (4.36, 4.88), (2.2, 8.16), 1.35)
    rim(B, 0, 5.75)
    shard(ray, (1.86, 4.35), (1.27, 9.82), 1.10)
    shard(B, (2.4, 5.3), (1.84, 7.15), .88)
    pane(fan, 3.82, 5.75, R, 9.76)
    shard(fan, (4.41, 6.66), (1.13, 9.66), 1.3)
    shard(fan, (4.71, 8.25), (1.28, 9.7), 1.17)
    shard(fan, (4.79, 9.82), (1.32, 9.57), 1.02)
    rim(fan, 5.75, 9.76)
    pane(wing, 2.76, 9.76, R, 13.47)
    shard(wing, (4.01, 13.38), (1.31, 9.38), 1.67)
    shard(wing, (2.7, 13.28), (1.16, 9.86), 1.18)
    rim(wing, 9.76, 13.47)

    # Radial cuts run into long axial splinters below the impact.
    shard(reed, (1, 9.05), (.04, 17.33), 1.29)
    shard(reed, (1.27, 9.34), (1.34, 16.56), 1.43)
    shard(reed, (1.16, 9.39), (2.55, 14.63), 1.19)
    pane(C, 1.04, 13.47, 3.82, 22.57)
    shard(C, (.94, 16.26), (3.03, 25.2), 2.14)
    pane(dart, 3.75, 13.47, R, 24.12)
    shard(C, (3.53, 21.94), (3.53, 23.77), .54)
    rim(dart, 13.47, 24.12)
    shard(leaf, (-.16, 17.14), (-1.91, 26.44), 1.51)
    shard(leaf, (.75, 18.27), (-.96, 32.48), 1.93)
    shard(leaf, (-.31, 24.04), (-2.24, 35.87), 1.9)
    shard(leaf, (-1.41, 25.48), (-2.91, 32.76), 1.4)
    shard(A, (-1.15, 18.07), (-3.06, 25.22), 1.12)
    shard(thorn, (-1.94, 24.44), (-3.86, 32.89), 1.31)
    shard(toe, (-2.8, 31.75), (-4.36, 37.32), 1.77)
    shard(leaf, (-1.7, 31.77), (-1.77, 37.14), 2.07)
    pane(toe, L, 33.24, -2.63, END)
    pane(toe, -2.77, 36.69, -2.13, END)
    pane(leaf, -2.13, 36.69, -1.14, END)
    rim(toe, 33.24, END, -1)
    tip(toe, -6, -2.13)
    tip(leaf, -2.13, -1.14)

    # Right corner and needle. The tip grinds share exact section planes.
    pane(chip, 3.11, 24.12, R, 29.92)
    shard(chip, (2.94, 24.06), (3.27, 29.98), 1.64)
    shard(C, (1.31, 22.52), (2.14, 28.94), 1.85)
    rim(chip, 24.12, 29.92)
    shard(spear, (.96, 25.48), (.75, 31.12), 1.05)
    shard(spear, (.56, 27.33), (-.41, 35.52), 1.57)
    pane(spear, -1.14, 32.9, .48, END)
    tip(spear, -1.14, .48)
    shard(D, (1.54, 28.94), (1.83, 36.46), 2.13)
    pane(D, 1.41, 29.92, R, END)
    pane(D, .48, 33.26, 1.55, END)
    rim(D, 29.92, END)
    tip(D, .48, 6)


# Translations here are in XYZ, with positive Y up. Each branch has its
# own phase. Children move relative to the large fractured plates.
FLOAT = {
    B:     ((2.19, 1.19, .23), (3, -7, -7)),
    ray:   ((-1.09, -.11, .35), (-7, 3, 8)),
    fan:   ((1.32, -.98, -.53), (2, 11, -6)),
    wing:  ((3.46, -1.77, .36), (-4, -9, 26)),
    heel:  ((-2.01, -.73, -.5), (-2, 8, 3)),
    C:     ((2.28, -.9, -.41), (1.7, 4, .5)),
    dart:  ((1.44, -1.44, .36), (2, -6, -4)),
    reed:  ((-1.53, -.93, .36), (-5, 3, -5)),
    leaf:  ((-1.97, -.82, .63), (-2.4, -3, -2.9)),
    thorn: ((-3.23, -1.46, -.09), (3, 4, -1.5)),
    toe:   ((-4.08, -.34, .65), (0, -3, -4.1)),
    D:     ((1.86, -1.63, .26), (-1.9, -3, 2.7)),
    spear: ((-.79, .47, -.55), (3, 5, -.3)),
    chip:  ((2.29, .52, -.32), (3, -7, -13)),
}


def clip(name, length, mode, poses):
    animators = {}
    for b, keys in poses.items():
        frames = []
        for time, pos, rot in keys:
            for ch, value in (("position", pos), ("rotation", rot)):
                data = {k: str(v) for k, v in zip("xyz", vec(value))}
                frames.append(dict(channel=ch, data_points=[data], time=time, color=-1,
                                   interpolation="linear", uuid=uid(f"{name}/{b}/{ch}/{time}")))
        animators[uid(b)] = dict(name=b, type="bone", keyframes=frames)
    animations.append(dict(uuid=uid(name), name=name, loop=mode, override=True,
                           length=length, snapping=24, animators=animators))


def rig():
    rest = {b: [(0, ZERO, ZERO)] for b in (A, *FLOAT)}
    clip("tcs_sealed_monolith", 1, "loop", rest)
    hover, pull = {}, {}
    for i, (b, (position, angles)) in enumerate(FLOAT.items()):
        p, r = np.array(position), np.array(angles)
        if b.endswith(("_obverse", "_reverse")):
            hover[b] = [(0, p, r)]
            pull[b] = [(t, p*math.sqrt(a), r) for t, a in
                       [(0, 1), (.5, .8), (1, .5), (1.375, .32), (1.5, 0), (1.75, 0)]]
            continue
        phase = i * 2.4
        hover[b] = []
        for k in range(9):
            t = k/8
            wave = math.sin(phase + math.tau*t) - math.sin(phase)
            drift = math.cos(phase + math.tau*t) - math.cos(phase)
            dp = np.array([.028*drift, .061*wave, .048*drift])
            dr = np.array([.65*wave, .98*drift, .57*wave])
            hover[b].append((t*3, p+dp, r+dr))
        # Lv1 tension, Lv2 catch, then the last short, simultaneous snap.
        pull[b] = [(t, p*a, r*(a**1.4)) for t, a in (
            (0, 1), (.25, .97), (.5, .79), (.75, .70), (1, .48),
            (1.25, .36), (1.375, .31), (1.5, 0), (1.75, 0))]
    clip("idle_shattered", 3, "loop", hover)
    clip("drawn_float", 3, "loop", hover)
    clip("charge_lv1_to_lv3", 1.75, "hold", pull)
    # Impact block pose from the rig notes, returning to the float loop.
    release = {b: [(0, ZERO, ZERO), (.125, np.array(p)*.81, np.array(r)*.68), (.5, p, r)]
               for b, (p, r) in FLOAT.items()}
    clip("shattering_reflection_burst", .5, "hold", release)
    clip("sheathed_back", 1, "loop", {**rest, root: [(0, (0, 0, -2.6), (0, 0, -27))]})


def export():
    atlas = Image.new("RGB", (24, 16))
    for i, c in enumerate(SWATCHES):
        x, y = (i % 3)*8, (i // 3)*8
        atlas.paste(c, (x, y, x+8, y+8))
    png = io.BytesIO()
    atlas.save(png, "PNG")
    texture = dict(name="Shatterseal_W1.png", id="0", uuid=uid("palette"), path="",
                   width=24, height=16, uv_width=24, uv_height=16, internal=True,
                   visible=True, render_mode="default", file_format="png",
                   source="data:image/png;base64,"+base64.b64encode(png.getvalue()).decode())
    project = dict(meta=dict(format_version="5.0", model_format="free", box_uv=False),
                   name="Shatterseal_GS_W1", model_identifier="shatterseal_gs",
                   resolution=dict(width=24, height=16), elements=elements, groups=groups,
                   outliner=outliner, textures=[texture], animations=animations)
    MODEL.parent.mkdir(exist_ok=True)
    MODEL.write_text(json.dumps(project, separators=(",", ":")), encoding="utf-8")
    print(MODEL, len(elements), "cubes")


def turned(label, s, diameter, height, mat):
    # Four crossed flats give a true octagonal section.
    for yaw in (0, 45, 90, 135):
        box(grip, label, 0, s, 0, diameter, height, diameter*math.tan(math.pi/8),
            mat, (0, yaw, 0), {"up": LIGHT if mat == GOLD else mat})


def hilt():
    # Continuous tang, two waisted ivory sleeves and a short centre bead.
    box(grip, "tang", 0, -9.62, 0, .77, 14.1, .77, GOLD)
    for s, height, diameter in [(-14.36, 3.32, 1.0), (-9.01, 2.21, 1.09), (-5.52, 2.94, 1.08)]:
        turned("porcelain", s, diameter, height, IVORY)
    for s, size, height in [(-16.12, 1.25, .46), (-12.53, 1.34, .5),
                            (-10.13, 1.23, .48), (-7.04, 1.32, .53), (-3.86, 1.32, .46)]:
        turned("collar", s, size, height, GOLD)
        box(grip, "collar_ridge", 0, s, 0, size+.09, .32, size+.09, LIGHT, (0, 12, 0))
    for s in (-11.82, -7.62, -3.36):
        box(grip, "spool", 0, s, 0, 1.02, .63, 1.02, GOLD, (0, 45, 0))
    turned("grip_stop", -11.48, 1.49, .33, LIGHT)
    turned("ferrule", -2.68, 1.63, .87, GOLD)
    for s in (-14.32, -5.48):
        inset(grip, "gilt_twist", (-.37, s-1.4), (.29, s+1.4), .32, .32, .45, GOLD)
    # Lantern finial with four fluted petals, a crown and a small terminal.
    turned("pommel_bowl", -18.22, 1.71, .86, GOLD)
    for sign in (-1, 1):
        box(grip, "petal", sign*.6, -17.29, 0, .61, 2.06, 1.03, GOLD, (0, 0, -sign*19))
        box(grip, "petal", 0, -17.29, sign*.58, 1.03, 2.06, .61, LIGHT, (sign*17, 0, 0))
        inset(grip, "petal_rib", (sign*.76, -18.25), (sign*.32, -16.43),
              .34, .41, .59, GOLD, .12, sign*29)
    turned("crown", -18.87, 1.21, .46, LIGHT)
    box(grip, "terminal", 0, -19.28, 0, .7354, .7354, .7354, GOLD, (0, 0, 45),
        {"up": LIGHT, "east": LIGHT})


def crossguard():
    # The right-hand quillon breaks on the very same plane as the glass.
    for b, left, right in ((guard, -6.12, 1.64), (B, 1.64, 6.24)):
        ledge0, ledge1 = max(left, -3.27), min(right, 3.27)
        for name, x0, x1, s, h, d, m in [
            ("lintel", left, right, -.58, 1.06, 2.78, GOLD),
            ("ogee", left, right, -.99, .34, 3.16, LIGHT),
            ("bead", left, right, -.065, .36, 3.04, LIGHT),
            ("step", ledge0, ledge1, -1.64, 1.0, 2.43, GOLD),
            ("cornice", ledge0, ledge1, -2.16, .36, 2.73, LIGHT),
        ]:
            box(b, name, (x0+x1)/2, s, 0, x1-x0, h, d, m)
    line(B, "quillon", (5.72, -.53), (6.94, -1.04), 0, .57, 2.79, GOLD, .1)
    line(B, "lip", (5.9, -1.02), (7.11, -1.25), 0, .34, 2.97, LIGHT)
    for x in (-3.77, -.07, 3.63):
        b = B if x > 2 else guard
        for k in (-1, 1):
            inset(b, "lambrequin", (x+k*1.48, -.01), (x+k*.51, .37),
                  .37, .44, 1.18, GOLD, .16)
        for f in (-1, 1):
            box(b, "drop", x, .39, f*1.22, .74, .74, .48, LIGHT, (0, 0, 45))
    for x in (-2.36, -1.18, 0, 1.18, 2.36):
        for f in (-1, 1):
            box(B if x>2 else guard, "stud", x, -1.6, f*1.23, .41, .41, .34,
                LIGHT, (0, 0, 45))


def scrolls():
    # Follow the rising C at the shoulder, the reverse curl below it and
    # the long S of the leaf. Far-side relief is carved separately in depth.
    def ribbon(name, path, widths, depth, mat=GOLD, z=0, roll=0):
        for i, (p, q) in enumerate(zip(path, path[1:])):
            w = widths[i] if isinstance(widths, list) else widths
            lengthen = min(w*.48, .35)
            if z:
                inset(spine, name, p, q, w, depth, z, mat, lengthen, roll)
            else:
                line(spine, name, p, q, 0, w, depth, mat, lengthen,
                     accents={"up": LIGHT, "west": LIGHT} if mat == GOLD else {})

    # Rounded heel of the frame and pierced double volute.
    ribbon("socket", [(-5.54, -.69), (-6.48, .56), (-6.67, 2.21), (-6.23, 3.85),
                      (-6.19, 5.9)], [1.66, 1.49, 1.25, .86], 2.68)
    ribbon("outer_curl", [(-6.34, 1.27), (-7.73, 1.15), (-8.68, .36), (-8.96, -.69),
                          (-8.45, -1.53), (-7.35, -2.09), (-7.32, -2.77)],
           [1.05, .81, .65, .53, .42, .32], 1.64)
    ribbon("hook", [(-8.12, .89), (-9.12, .56), (-9.49, -.17)], [.51, .34], 1.32, LIGHT)
    ribbon("inner_curl", [(-6.04, 1.73), (-6.65, .26), (-7.3, .06), (-7.47, -.48),
                          (-7.04, -.99), (-6.3, -1.05), (-5.49, -.51)],
           [.92, .7, .53, .56, .69, .84], 2.09)
    ribbon("crest", [(-3.69, -.85), (-5.21, -1.1), (-6.02, -1.86), (-6.06, -2.6),
                     (-5.63, -3.05), (-5.04, -2.99)], [.84, .78, .63, .47, .32], 2.04)
    ribbon("spur", [(-6.89, .84), (-7.34, 2.04), (-7.94, 2.34), (-7.85, 1.93)],
           [.69, .53, .32], 1.77)
    ribbon("crown_ridge", [(-4.65, -1.04), (-5.94, -.14), (-6.53, 1.19),
                           (-6.61, 2.57), (-6.25, 3.25), (-5.92, 2.56)],
           [.49, .58, .53, .41, .35], .61, LIGHT, 1.4, 13)
    ribbon("brow", [(-7.88, 1.05), (-8.63, .46)], .36, .41, LIGHT, .85, 23)
    ribbon("heart", [(-6.09, 1.04), (-5.67, 1.65), (-5.9, 2.29)],
           [.5, .33], .46, GOLD, 1.36)
    ribbon("furl", [(-5.99, -.33), (-6.89, -.77), (-7.32, -.5), (-7.21, -.03)],
           [.53, .43, .35], .51, LIGHT, 1.14)
    for f in (-1, 1):
        box(spine, "boss", -6.27, .55, f*1.68, .81, .81, .54, GOLD, (0, 0, 38))
        box(spine, "boss_glint", -6.29, .51, f*1.93, .47, .47, .32, LIGHT, (0, 0, 38))

    # Back rail and the openwork leaf. The lower tendril turns round the
    # back of the mirror and stops a little past halfway down its length.
    ribbon("rail", [(-5.92, 2.37), (-5.94, 8.37), (-5.88, 14.49), (-5.9, 18.56)],
           [.78, .65, .56], 2.31)
    ribbon("lobe", [(-6.05, 7.56), (-7.68, 6.32), (-8.03, 5.56), (-7.48, 4.75),
                    (-7.6, 4.11), (-8.08, 3.89), (-8.4, 4.26)],
           [.73, .7, .56, .46, .41, .32], 1.89)
    ribbon("bud", [(-6.11, 6.09), (-6.89, 5.78), (-6.97, 5.12), (-6.53, 4.59)],
           [.84, .64, .43], 2.4)
    ribbon("sweep", [(-7.81, 5.79), (-7.19, 7.32), (-6.78, 9.91), (-6.88, 11.92),
                     (-7.16, 13.79), (-7.11, 14.87), (-6.65, 15.44), (-6.18, 14.99)],
           [.74, .67, .59, .73, .81, .63, .44], 1.82)
    ribbon("vein", [(-6.48, 5.07), (-6.39, 6.15), (-5.86, 7.21), (-5.71, 9.83),
                    (-5.96, 11.71), (-6.65, 13.72), (-6.6, 14.54)],
           [.35, .46, .42, .36, .47, .37], .56, LIGHT, 1.15, -16)
    ribbon("flute", [(-7.86, 5.69), (-7.44, 6.68), (-6.76, 7.63), (-6.52, 9.53)],
           [.37, .49, .36, .32], .52, LIGHT, .95)
    ribbon("tail", [(-6.8, 14.45), (-6.43, 13.62), (-5.98, 14.18), (-5.8, 15.41),
                    (-6.54, 17.65), (-6.12, 19.7), (-5.78, 21.07), (-6.13, 23.13),
                    (-5.92, 25.78)], [.46, .62, .53, .49, .46, .4, .37, .32], 1.73)
    ribbon("twist", [(-6.49, 16.82), (-6.07, 18.87), (-5.7, 20.49), (-5.98, 22.06),
                     (-5.92, 25.41)], [.42, .37, .34, .32], .47, LIGHT, .95, 15)


def fracture():
    # Split bevels lift just enough to uncover the wedge cut by an inclined
    # cube and the face of its parent plate. Each travels as a solid, and
    # seats back below the polished surface at Lv3.
    def cut(parent, p, q, w, mat=SLATE, hand=1):
        run = math.dist(p, q)
        bevel = math.asin(.22 / w)
        rake = math.asin(.22 / (run*math.cos(bevel)))
        z = 1 - .24 - .18*math.cos(rake)*math.cos(bevel)
        for f, suffix in [(1, "_obverse"), (-1, "_reverse")]:
            name = parent + suffix
            if name not in bones:
                bone(name, p[0], p[1], parent, f*z)
                FLOAT[name] = ((0, 0, f*.24), ZERO)
            line(name, "fault", p, q, f*z, w, .36, mat, 0,
                 f*hand*math.degrees(bevel), f*math.degrees(rake),
                 {"east": SILVER, "west": SILVER, "up": SLATE, "down": SLATE})

    # Concave impact rim and stress rays, in the order they turn around
    # the hole. Alternate the handedness of the chips along the shear.
    cut(A, (.91, 9.18), (-.56, 8.58), 1.09)
    cut(A, (.88, 8.85), (.28, 6.99), .55, ICE, -1)
    cut(A, (.47, 8.78), (-1.91, 5.98), .65, SLATE, -1)
    cut(A, (-1.73, 6.22), (-3.44, 5.04), .38)
    cut(A, (-3.31, 5.23), (-4.82, 2.07), .33)
    cut(A, (.32, 8.98), (-3.78, 8.16), .47)
    cut(A, (-3.51, 8.22), (-5.24, 6.94), .33, SLATE, -1)
    cut(A, (.41, 9.67), (-.84, 9.98), .86, ICE)
    cut(A, (.38, 10.01), (-2.37, 10.32), .59, SLATE, -1)
    cut(A, (-2.23, 10.23), (-5.25, 12.36), .44)
    cut(A, (.22, 10.24), (-2.31, 14.08), .84)
    cut(A, (-2.16, 13.69), (-2.47, 15.67), .42, SLATE, -1)
    cut(A, (-2.38, 15.41), (-5.1, 19.92), .34)
    cut(A, (.87, 8.5), (-.4, 2.06), .44, SLATE, -1)
    cut(ray, (1.34, 9.47), (2.11, 5.23), .56, SLATE, -1)
    cut(B, (2.52, 7.44), (4.45, 2.06), .82)
    cut(B, (2.96, 5.86), (4.78, 4.81), .36, SLATE, -1)
    cut(fan, (1.85, 9.37), (4.63, 7.41), .67, ICE, -1)
    cut(fan, (4.18, 9.71), (2.11, 9.45), .77)
    cut(wing, (2.52, 11.11), (4.57, 13.6), .65)
    cut(reed, (1.17, 9.94), (.05, 14.98), .73, ICE)
    cut(reed, (1.52, 10.77), (2.04, 15.84), .44, SLATE, -1)

    # A quieter rhythm of longer secondary breaks towards the foot.
    cut(A, (-1.51, 18.73), (-3.94, 20.28), .77)
    cut(A, (-3.83, 20.05), (-5.15, 23.73), .34, SLATE, -1)
    cut(heel, (-3.29, 24.28), (-5.02, 29.26), .68)
    cut(C, (3.64, 14.98), (1.68, 20.22), .53)
    cut(C, (1.6, 19.94), (2.56, 23.12), .38)
    cut(leaf, (.11, 19.84), (-2.32, 27.51), .78, SLATE, -1)
    cut(leaf, (-1.71, 30.41), (-.17, 25.68), .52)
    cut(chip, (4.41, 29.64), (3.02, 25.23), .93)
    cut(toe, (-3.34, 34.02), (-5.05, 37.91), .61)
    cut(toe, (-2.86, 38.03), (-2.46, 44.85), .49, SLATE, -1)
    cut(spear, (-.72, 41.47), (.19, 34.37), .53)
    cut(D, (1.69, 30.11), (3.98, 36.77), .85)
    cut(D, (3.68, 36.37), (3.21, 39.91), .34, SLATE, -1)
    cut(D, (4.64, 30.15), (3.2, 32.28), .53, SLATE, -1)

    # Ground, irregular teeth around the aperture. The very outside of the
    # circular break is missing in places, like the spoke ends on the sheet.
    def splint(b, p, q, w, roll, color=SILVER, depth=.55):
        line(b, "quicksilver", p, q, 0, w, depth, SLATE, roll=roll,
             accents={"south":color, "north":color, "up":SILVER})

    splint(A, (-.24, 8.89), (1.27, 9.28), .58, 26)
    splint(A, (-.02, 11.91), (1.29, 10.33), .63, -24, ICE)
    splint(A, (.18, 12.24), (1.01, 11.07), .36, 28)
    splint(ray, (1.71, 8.08), (1.09, 10.17), .42, -25, ICE)
    splint(ray, (2.63, 7.11), (2.32, 9.24), .4, 41)
    splint(fan, (2.22, 8.56), (.47, 9.71), .55, 27)
    splint(fan, (.54, 10.16), (1.3, 10.36), .42, -14, ICE)
    splint(fan, (2.14, 10.42), (3.56, 11.12), .34, 32)
    splint(wing, (-.45, 9.32), (.72, 10.49), .61, -31)
    splint(reed, (1.91, 8.58), (2.32, 9.74), .39, 38)
    splint(reed, (.48, 9.01), (-.57, 11.64), .49, 28)
    splint(wing, (3.95, 8.38), (4.54, 7.35), .44, -22)
    splint(B, (4.1, 6.06), (3.29, 7.23), .41, -27)
    splint(B, (2.9, 6.36), (1.86, 8.87), .49, -23)
    splint(ray, (1.36, 5.42), (1.89, 3.08), .49, 32)
    # Narrow vanes riding the slip planes of the big plates.
    splint(reed, (-.18, 14.07), (-1.23, 17.83), .51, 25)
    splint(A, (-3.12, 20.8), (-4.72, 25.97), .67, -29)
    splint(heel, (-4.61, 28.32), (-5.02, 22.88), .53, 33)
    splint(heel, (-3.91, 29.54), (-4.77, 34.67), .51, 26)
    splint(thorn, (-1.02, 22.24), (-2.32, 27.2), .44, 32)
    splint(C, (3.89, 15.83), (4.24, 20.74), .47, 28)
    splint(C, (1.67, 26.48), (2.52, 29.25), .56, 23)
    splint(chip, (4.28, 27.04), (4.46, 23.02), .51, -32)
    splint(chip, (3.03, 28.95), (3.84, 30.61), .48, 27)
    splint(spear, (1.06, 25.08), (1.45, 29.86), .58, -24)
    splint(D, (1.17, 29.39), (2.88, 31.87), .47, -18)
    splint(D, (4.06, 28.58), (4.52, 30.78), .43, -28)
    splint(leaf, (-1.21, 34.24), (-1.83, 40.53), .58, 35)
    splint(toe, (-1.69, 35.84), (-2.62, 40.37), .56, 34)
    splint(spear, (.03, 41.4), (.63, 37.65), .43, 21)
    cut(dart, (4.29, 14.22), (4.21, 21.62), .61)
    cut(chip, (3.81, 24.45), (2.94, 28.6), .48, SLATE, -1)
    cut(wing, (3.56, 13.08), (2.51, 11.72), .47, SLATE, -1)
    cut(leaf, (-2.38, 34.87), (-1.73, 39.1), .48)


def silhouette_sheet():
    scene = preview.BBScene(MODEL)
    sealed, floating = "tcs_sealed_monolith", "idle_shattered"
    paper, gold, white, muted, rule = (28, 36, 49), "#edc889", "#edf4fa", "#a8b9cd", "#47515e"
    sheet = Image.new("RGB", (5100, 2760), paper)
    draw = ImageDraw.Draw(sheet)

    def lettering(x, y, words, size, color, style="sans", anchor="lm"):
        family, idx = {"roman": ("Baskerville.ttc", 0), "sans": ("Avenir Next.ttc", 2),
                       "small": ("Menlo.ttc", 0)}[style]
        try:
            font = ImageFont.truetype(family, size, index=idx)
        except OSError:
            font = ImageFont.truetype("DejaVuSans.ttf", size)
        draw.text((x, y), words, font=font, fill=color, anchor=anchor)

    def render(center, size, clip_name, view="south", t=0, angles=None):
        quads, points = scene.collect_quads(clip_name, t)
        if angles:
            # Roll the posed geometry in 3D for the oblique studio views.
            rotation = preview.matrix_zyx(*angles)
            quads = [(verts @ rotation.T, uv, tex) for verts, uv, tex in quads]
            points = points @ rotation.T
        w, h = size
        spec = dict(view=view, res=(w*2, h*2), ortho=True, margin=1.035, t=t)
        still = preview.rasterize_scene(scene, quads, points, spec, paper)
        still = still.resize((w, h), Image.Resampling.LANCZOS)
        sheet.paste(still, (center[0]-w//2, center[1]-h//2))

    # The orthographic studies fit a common height. Include both the spine
    # and the cutting edge, as one hides the depth of the other.
    render((380, 1376), (600, 2220), sealed)
    render((1038, 1376), (716, 2220), floating)
    render((1726, 1376), (660, 2220), "charge_lv1_to_lv3", t=.875)
    render((2416, 1376), (720, 2220), floating, "north")
    render((2870, 1376), (188, 2220), sealed, "west")
    render((3058, 1376), (188, 2220), sealed, "east")
    render((4130, 858), (1780, 1060), sealed, angles=(24, 33, 79))
    render((4130, 2082), (1780, 1080), floating, t=.75, angles=(24, 33, 79))

    lettering(88, 135, "SHATTERSEAL", 120, white, "roman")
    draw.line((1008, 78, 1008, 187), rule, 3)
    lettering(1064, 101, "G R E A T   S W O R D", 36, gold)
    lettering(1064, 162, "Original concept by Nolan Lu", 38, muted, "roman")
    lettering(5020, 110, "37   /   W1     SILHOUETTE STUDY", 43, white, "sans", "rm")
    for i, swatch in enumerate(SWATCHES):
        x = 4620 + i*72
        draw.polygon([(x, 162), (x+19, 181), (x, 200), (x-19, 181)], swatch)
    draw.line((84, 237, 5016, 237), rule, 3)
    draw.line((3190, 293, 3190, 2665), rule, 2)
    draw.line((3260, 1450, 5016, 1450), rule, 2)
    for x, label, detail in [
        (380, "Sealed", "FRONT  +Z   /   TCS"),
        (1038, "Shattered", "FRONT  +Z   /   IDLE"),
        (1726, "Charge", "FRONT  +Z   /   LV 2"),
        (2416, "Shattered", "REAR  -Z   /   IDLE"),
        (2964, "Profiles", "SPINE  /  EDGE"),
    ]:
        lettering(x, 2560, label, 62, white, "roman", "mm")
        lettering(x, 2642, detail, 30, gold, "small", "mm")
    for y, label, detail in [(370, "Sealed", "THREE-QUARTER   /   TCS"),
                             (1582, "Shattered", "THREE-QUARTER   /   IDLE")]:
        lettering(5016, y, label, 68, white, "roman", "rm")
        lettering(5016, y+79, detail, 30, gold, "small", "rm")
    SHEET.parent.mkdir(exist_ok=True)
    sheet.save(SHEET)
    print(SHEET, sheet.size)


if __name__ == "__main__":
    glass()
    hilt()
    crossguard()
    scrolls()
    fracture()
    rig()
    export()
    silhouette_sheet()
