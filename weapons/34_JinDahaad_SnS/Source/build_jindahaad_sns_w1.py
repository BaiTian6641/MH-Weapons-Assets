#!/usr/bin/python3
"""Precipice Mateptro • W1. Build the Blockbench project and render its pose sheet."""
import base64
import copy
import io
import json
import math
import sys
import uuid
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "_inputs"))
from preview_bbmodel_fast import BBScene, FACES, build_camera_basis, matrix_zyx, rasterize_scene

MODEL = ROOT / "Model/JinDahaad_SnS_W1.bbmodel"
SHEET = ROOT / "Preview/w1_silhouette_sheet.png"
BRONZE, EDGE, OXIDE, IRON, HIDE, CORE = range(6)
COLORS = ("#bb7848", "#f4c584", "#76ab96", "#403136", "#915239", "#ffe2af")
ZERO = (0, 0, 0)
groups, elements, roots, ids = [], [], [], {}


def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "jin_dahaad/34/w1/" + key))


def vec(v):
    return [round(float(x), 6) for x in v]


def euler(m):
    # Resolve the ZYX singularity by putting any remaining roll on X.
    y = math.asin(np.clip(-m[2, 0], -1, 1))
    if abs(math.cos(y)) < 1e-7:
        x, z = math.atan2(-m[1, 2], m[1, 1]), 0
    else:
        x = math.atan2(m[2, 1], m[2, 2])
        z = math.atan2(m[1, 0], m[0, 0])
    return vec(np.degrees([x, y, z]))


def bone(name, pivot, parent=None):
    key = ids[name] = uid(name)
    groups.append(dict(name=name, uuid=key, origin=vec(pivot), rotation=ZERO,
                       color=len(groups) % 8, export=True, visibility=True))
    children = []
    (roots if parent is None else parent).append(dict(uuid=key, children=children, isOpen=False))
    return children


class Frame:
    """Local construction axes. Bake every cut into a cube, leaving bone angles free."""
    def __init__(self, children, anchor, axes=np.eye(3)):
        self.children, self.anchor, self.axes = children, np.array(anchor), axes

    def point(self, xyz):
        return self.anchor + self.axes @ xyz

    def radial(self, angle):
        return Frame(self.children, self.anchor, self.axes @ matrix_zyx(0, angle, 0))

    def box(self, label, center, size, color, rot=ZERO):
        p = self.point(center)
        h = np.array(size) / 2
        key = uid(f"{len(elements)}/{label}")
        u = 8 * color
        faces = {f: dict(uv=[u+1, 1, u+7, 7], texture=0) for f in FACES}
        angles = self.axes @ (rot if isinstance(rot, np.ndarray) else matrix_zyx(*rot))
        elements.append({"name": label, "uuid": key, "type": "cube", "box_uv": False,
                         "origin": vec(p), "from": vec(p-h), "to": vec(p+h),
                         "rotation": euler(angles), "autouv": 0, "color": color, "faces": faces})
        self.children.append(key)

    def rib(self, name, start, end, width, depth, color, lap=0.14, bank=0):
        a, b = np.array(start), np.array(end)
        dx, dy, dz = b - a
        tilt = math.degrees(math.atan2(dz, math.hypot(dx, dy)))
        turn = math.degrees(math.atan2(-dx, dy))
        axes = matrix_zyx(tilt, 0, turn) @ matrix_zyx(0, bank, 0)
        self.box(name, (a+b)/2, (width, np.linalg.norm(b-a)+lap, depth), color, axes)


GRIP = (-3.6, 21.6, 0)
SHAFT = matrix_zyx(0, 0, 28)
CROOK_PIN = (-2.79, 14.16, 0)
EYE = GRIP + SHAFT @ CROOK_PIN
PITCH = 3.26
SOCKET = EYE - np.array([0, 3*PITCH, 0])
SHIELD = 9.85


def haft(parent):
    f = Frame(bone("fluted_haft", GRIP, parent), GRIP, SHAFT)
    f.box("grip core", ZERO, (1.35, 6.8, 1.35), IRON)
    for yaw in range(0, 360, 90):
        face = f.radial(yaw)
        for i in range(4):
            y = i * 1.62 - 2.43
            face.rib("cross wrap", (-0.69, y-0.82, 0.64), (0.69, y+0.82, 0.64), 0.36, 0.36, HIDE, 0)
            if yaw in (90, 270):
                continue
            face.rib("return wrap", (0.69, y-0.82, 0.65), (-0.69, y+0.82, 0.65), 0.36, 0.35, HIDE, 0)
    for s in (-1, 1):
        f.box("ferrule", (0, 3.36*s, 0), (1.9, 0.5, 1.9), EDGE)
        f.box("ferrule seat", (0, 3.82*s, 0), (1.65, 0.47, 1.65), BRONZE, (0, 45, 0))

    f.box("full tang", (0, 9.14, 0), (1.63, 10.65, 1.63), BRONZE, (0, 45, 0))
    for yaw in range(0, 360, 90):
        a = f.radial(yaw)
        a.box("sunken flute", (0, 8.57, 0.86), (0.8, 8.68, 0.4), IRON)
        a.box("filet", (0, 8.57, 1.04), (0.36, 7.7, 0.35), EDGE)
        a.rib("guard flare", (0, 3.65, 1.35), (0, 5.25, 0.84), 0.88, 0.53, EDGE)
        a.rib("crown flare", (0, 11.84, 0.88), (0, 14.21, 1.49), 0.91, 0.55, EDGE)
        a.rib("pommel quillon", (0, -5.25, 0.68), (0, -3.82, 1.09), 0.76, 0.49, EDGE)
        a.rib("spear bevel", (0, -9.38, 0.08), (0, -6.32, 0.93), 0.45, 0.41, EDGE)
    f.box("knob", (0, 12.62, 0), (2.25, 0.55, 2.25), BRONZE, (0, 45, 0))
    f.box("crown", (0, 13.82, 0), (2.53, 1.45, 2.53), OXIDE)
    f.box("capital", (0, 14.66, 0), (2.9, 0.53, 2.9), BRONZE)
    f.box("cap stone", (0, 15, 0), (1.69, 0.4, 1.69), EDGE, (0, 45, 0))
    f.box("butt", (0, -5.04, 0), (1.19, 2.52, 1.19), BRONZE)
    f.box("spear heart", (0, -6.61, 0), (1.41, 1.41, 1.41), OXIDE, (0, 0, 45))
    f.box("tang tip", (0, -8.09, 0), (0.39, 3.02, 0.39), BRONZE, (0, 45, 0))
    f.rib("crook", (-2.8, 14.26, 0), (-1, 14.72, 0), 0.77, 1.08, BRONZE)
    f.box("swivel", CROOK_PIN, (1.08, 1.06, 1.42), EDGE, (0, 0, 35))


def suspension(parent):
    # Each pitch runs from pin to pin. Adjacent transverse crowns pass through
    # the other eye and share the pin centre, even at full rotation.
    for i, yaw in enumerate((23, 113, 23)):
        pin = EYE - (0, PITCH*i, 0)
        parent = bone(f"chain_link_{i+1}", pin, parent)
        link = Frame(parent, pin - (0, PITCH/2, 0)).radial(yaw)
        for s in (-1, 1):
            link.box("bow", (0.793*s, 0, 0), (0.48, 2.81, 0.59), BRONZE)
            link.box("square stud", (0.96*s, 0, 0), (0.63, 0.63, 0.78), EDGE, (0, 0, 45))
            link.box("cross pin", (0, s*(PITCH/2+0.215), 0), (1.16, 0.56, 0.58), EDGE)
            for side in (-1, 1):
                link.rib("forged shoulder", (0.43*side, 1.82*s, 0), (0.79*side, 1.27*s, 0),
                         0.47, 0.55, BRONZE)
    return parent


def radiator(parent):
    head = bone("radiator_mace", SOCKET, parent)
    f = Frame(head, SOCKET - (0, 7.94, 0))
    f.box("swivel shank", (0, 7.21, 0), (1.07, 1.85, 1.07), BRONZE, (0, 45, 0))
    f.box("socket", (0, 7.86, 0), (0.96, 0.91, 1.68), EDGE, (0, 0, 45))
    for yaw in (0, 45):
        f.radial(yaw).box("octagon", ZERO, (4.04, 10.86, 4.04), IRON)
    f.box("radiator core", ZERO, (2.45, 12.47, 2.45), CORE, (0, 45, 0))
    for s in (-1, 1):
        f.box("hub", (0, 6.33*s, 0), (2.7, 0.63, 2.7), BRONZE, (0, 45, 0))
        f.box("hub step", (0, 6.76*s, 0), (1.72, 0.51, 1.72), EDGE)
        for yaw in range(0, 360, 45):
            hoop = f.radial(yaw)
            hoop.box("rolled hoop", (0, s*2.42, 3.58), (3.42, 1.04, 0.79), BRONZE)
    # Four pairs of cutting fins. The twin rims of each pair make a cross
    # in axial view, with a deep radiator channel facing each cardinal.
    for yaw in range(0, 360, 90):
        root = f.radial(yaw)
        root.box("core vent", (0, 0, 2.85), (0.49, 8.7, 0.51), CORE)
        for side in (-1, 1):
            a = root.radial(side*17)
            a.box("radial web", (0, 0, 2.91), (0.99, 9.14, 2.26), OXIDE)
            a.box("keel", (0, 0, 4.03), (0.88, 7.63, 0.82), BRONZE)
            a.box("equator", (0, 0, 3.89), (1.17, 1.39, 2.26), BRONZE)
            a.box("lance point", (0, 0, 5.47), (0.85, 0.55, 1.86), EDGE)
            for s in (-1, 1):
                a.rib("sail", (0, s*4.09, 2.32), (0, s*6.39, 4.07), 0.83, 1.72, OXIDE)
                a.rib("frost fin", (0, s*5.31, 3.39), (0, s*7.55, 4.71), 0.69, 0.98, OXIDE)
                a.rib("scallop", (0, s*0.85, 4.41), (0, s*4.21, 4.49), 0.98, 0.76, EDGE)
                a.rib("rake", (0, s*4.06, 4.39), (0, s*7.84, 5.02), 0.86, 0.83, EDGE)
                a.rib("talon", (0, s*6.51, 4.85), (0, s*8.88, 5.79), 0.49, 0.46, EDGE)
                a.rib("waist barb", (0, s*1.39, 4.26), (0, s*0.1, 6.05), 1.06, 0.75, EDGE)


def buckler(parent):
    body = Frame(bone("vault", (SHIELD, 15, 0), parent), (SHIELD, 0, 0))
    body.box("cuirass", (0, 12.18, 0), (5.85, 13.71, 2.01), IRON)
    body.box("throat", (0, 18.56, 0.15), (3.54, 3.54, 1.88), IRON, (0, 0, 45))
    body.box("keystone", (0, 17.92, 1.08), (3.4, 3.4, 0.73), IRON, (0, 0, 45))
    body.box("spine", (0, 10.08, 1.57), (0.82, 11.52, 1.82), BRONZE, (0, 45, 0))

    for s, side in ((-1, "left"), (1, "right")):
        def plate(label, p, q, width, depth, color, bank=0):
            x, y, z = p
            u, v, w = q
            frame.rib(label, (s*x, y, z), (s*u, v, w), width, depth, color, bank=s*bank)

        frame = body
        plate("back plate", (2.02, 6.36, -0.07), (3.98, 18.16, -0.07), 2.96, 1.69, OXIDE, 6)
        plate("dark undercut", (2.6, 6.07, 0.44), (4.36, 17.59, 0.44), 2.37, 1.58, IRON, 10)
        plate("shield cheek", (1.54, 4.47, 0.89), (2.38, 17.98, 1.27), 2.8, 1.37, OXIDE, 13)
        plate("groove", (1.72, 3.33, 1.25), (2.14, 15.57, 1.91), 1.4, 0.72, IRON, 16)
        plate("fork", (1.28, 1.8, 1.27), (1.37, 6.5, 1.48), 1.31, 1.15, OXIDE, 12)
        plate("fang root", (1.16, 0.62, 1.52), (2.18, 4.29, 1.16), 0.65, 1.32, BRONZE)
        plate("split fang", (0.94, 0.13, 1.65), (1.08, 4.63, 2.08), 0.42, 0.74, EDGE)
        plate("tip inlay", (0.79, 2.16, 1.69), (0.88, 7.53, 2.13), 0.6, 0.68, BRONZE)
        plate("lateral spur", (3.38, 4.13, 0.29), (2.9, 7.61, 0.86), 0.48, 1.13, BRONZE)
        plate("patina", (2.85, 5.58, 0.32), (3.46, 10.56, 0.65), 1.15, 1.14, OXIDE)

        frame = Frame(bone(side+"_chevrons", (SHIELD, 15, 0), parent), (SHIELD, 0, 0))
        # Swept ribs fork off the keel at three different heights.
        for i in range(3):
            x = 0.68+i*1.02
            y = 4.24+i*0.81
            z = 2.52-i*0.63
            high = (19.26, 17.49, 14.8)[i]
            reach = (3.51, 5.46, 5.65)[i]
            a = (x+0.09, y, z-0.44)
            b = (x+0.28, high-6.74, z+0.03)
            c = (x+1.1, high-3.03, z+0.14)
            d = (reach, high, z+0.35)
            plate("buttress", a, b, 0.83, 1.09, OXIDE, 12)
            plate("haunch", b, c, 0.9, 1.15, OXIDE, 15)
            plate("arch", c, d, 1.23, 1.37, BRONZE, 19)
            plate("rib fillet", (a[0]-0.14, a[1], a[2]+0.45),
                  (b[0]-0.14, b[1], b[2]+0.45), 0.35, 0.46, BRONZE, 14)
            plate("arch bevel", (b[0]-0.14, b[1], b[2]+0.45),
                  (c[0]-0.12, c[1], c[2]+0.53), 0.35, 0.44, EDGE, 20)
            plate("soffit", (c[0]-0.12, c[1], c[2]+0.53),
                  (d[0], d[1], d[2]+0.67), 0.42, 0.49, EDGE, 19)
            plate("vent", (c[0]+0.35, c[1]-0.76, c[2]-0.2),
                  (d[0]+0.18, d[1]-1.18, d[2]+0.25), 0.93, 0.89, OXIDE, 17)
        plate("inner line", (0.53, 4.62, 2.36), (0.74, 12.61, 3.05), 0.34, 0.42, EDGE)
        plate("slit rim", (0.06, 15.4, 2.45), (2.4, 19.71, 2.1), 0.43, 0.63, EDGE)
        plate("gullet", (0.28, 16.11, 1.75), (1.47, 19.74, 1.51), 1.02, 0.89, IRON)
        plate("gothic arch", (0.02, 20.82, 1.22), (1.58, 19.67, 1.17), 0.43, 0.52, BRONZE)
        for x, y, z, span in ((3.28, 19.28, 2.92, 2.27), (5.24, 17.39, 1.76, 2.59), (5.23, 14.66, 1.07, 1.88)):
            plate("spur bevel", (x-0.16, y-1.22, z+0.23), (x+span-0.61, y-0.91, z+0.28), 0.5, 1.22, BRONZE)
            plate("corbel", (x-0.28, y-1.89, z-0.49), (x+span-1.21, y-0.98, z-0.04), 1.17, 1.43, BRONZE, 15)
            plate("gargoyle", (x-0.4, y+0.35, z+0.48), (x+span-0.74, y-0.94, z+0.26), 0.76, 1.29, EDGE, 8)
            plate("hook", (x+0.12, y-0.45, z+0.37), (x+span, y-1, z+0.43), 0.39, 0.89, EDGE, 5)

        frame = Frame(bone(side+"_horns", (SHIELD+s*3, 18, 0), parent), (SHIELD, 0, 0))
        # Long inward bows break outward into the swept points of the crown.
        for i in (0, 1):
            x, y, z = (2.51, 28.77, 0.73) if not i else (4.75, 24.8, -0.23)
            base = (3.37, 18.78, 2) if not i else (5.36, 16.94, 0.08)
            bend = (x-0.22, y-4.58, z+0.35)
            crook = (x+0.17, y, z)
            tip = (x+(2.33 if not i else 1.5), y+3.09, z-0.62)
            plate("horn foot", base, bend, 1.88, 1.99, BRONZE, 12)
            plate("horn", bend, crook, 1.79, 1.68, OXIDE, 9)
            plate("patina facet", (base[0], base[1]+0.25, base[2]+0.88),
                  (x-0.12, y-2.34, z+0.85), 1.17, 0.58, OXIDE, 12)
            plate("inner arris", (base[0]-0.73, base[1], base[2]+0.67),
                  (x-0.93, y-4.6, z+1.07), 0.51, 0.73, EDGE, 13)
            plate("inner lip", (x-0.93, y-4.74, z+1.07), (x-0.52, y+0.7, z+0.61), 0.41, 0.65, EDGE, 9)
            plate("hook root", (x+0.07, y-0.66, z), (x+0.48, y+1.29, z-0.18), 1.47, 1.61, OXIDE)
            plate("point", (x+0.1, y+0.47, z), (tip[0]-0.66, tip[1]-0.55, z-0.31), 1.05, 1.24, OXIDE)
            plate("tip", (x+0.28, y+1.17, z-0.06), tip, 0.48, 0.72, OXIDE)
            plate("swept edge", (x-0.54, y+0.53, z+0.76), (tip[0]-0.14, tip[1]-0.07, z-0.1), 0.41, 0.54, EDGE)
            plate("outer rake", (base[0]+0.89, base[1]-0.27, base[2]+0.19),
                  (x+0.67, y-4.13, z+0.69), 0.42, 0.94, BRONZE, 11)
        plate("brow", (1.85, 18.86, 2.27), (1.13, 21.81, 2.21), 1.19, 1.49, BRONZE)
        plate("brow tip", (1.48, 21.12, 2.21), (0.79, 24.23, 2.19), 0.51, 0.8, EDGE)
        plate("brow flare", (1.84, 20.07, 2.66), (0.78, 23.58, 2.43), 0.72, 0.75, EDGE)


def harness(parent):
    f = Frame(bone("transverse_grip", (SHIELD, 15, -3.83), parent), (SHIELD, 0, 0))
    # The hand closes along X, with the forearm running down the back along Y.
    for s in (-1, 1):
        f.rib("palm rest", (0.69*s, 6.82, -1.03), (1.31*s, 17.66, -1.03), 1.71, 0.4, OXIDE)
        f.box("grip binding", (1.64*s, 15, -3.83), (0.35, 1.17, 1.18), BRONZE)
        f.rib("rear brace", (1.99*s, 5.92, -1.06), (2.86*s, 17.64, -1.09), 0.69, 0.53, BRONZE)
        f.rib("brace crown", (2.85*s, 17.14, -1.08), (4.89*s, 18.8, -0.87), 0.71, 0.61, BRONZE)
        f.rib("end plate", (0.05, 18.88, -1.12), (2.86*s, 16.54, -1.12), 0.62, 0.49, OXIDE)
        f.box("mount", (2.85*s, 15, -1.42), (1.44, 2.09, 0.85), BRONZE)
        f.box("stand off", (2.85*s, 15, -2.81), (0.88, 1.27, 2.8), OXIDE)
        f.box("cross bolt", (2.85*s, 15, -4.18), (0.94, 0.94, 0.48), EDGE, (0, 0, 45))
        f.box("hilt band", (2.24*s, 15, -3.83), (0.47, 1.34, 1.33), EDGE)
        f.box("cuff anchor", (2.44*s, 9, -1.61), (1.39, 2.68, 1.51), BRONZE)
        f.box("hinge pin", (2.44*s, 9, -2.28), (1.91, 1.1, 1.13), EDGE, (45, 0, 0))
    f.box("cross grip", (0, 15, -3.83), (5.61, 1.15, 1.21), HIDE)
    f.box("grip ridge", (0, 15.35, -3.51), (4.4, 0.46, 0.61), IRON, (45, 0, 0))

    cuff = Frame(bone("forearm_cuff", (SHIELD, 9, -2.28), parent), (SHIELD, 0, 0))
    for s in (-1, 1):
        cuff.box("leather riser", (s*2.58, 9, -3.31), (0.67, 1.94, 2.41), HIDE, (0, 5*s, 0))
        cuff.box("strap chamfer", (s*2.11, 9, -4.84), (0.68, 1.95, 1.78), HIDE, (0, 43*s, 0))
    cuff.box("arch", (0, 9, -5.39), (3.48, 1.96, 0.66), HIDE)
    cuff.box("buckle tongue", (1.09, 9, -5.71), (2.04, 1.51, 0.39), IRON)
    for s in (-1, 1):
        cuff.box("buckle rail", (0.84, 9+s*0.95, -5.91), (2.43, 0.37, 0.42), EDGE)
        cuff.box("buckle post", (0.84+s*1.03, 9, -5.9), (0.38, 1.96, 0.47), BRONZE)
    cuff.box("prong", (0.47, 9, -6.08), (1.52, 0.36, 0.42), EDGE)


def clips():
    def action(name, length, tracks):
        animators = {}
        for part, channel, keys in tracks:
            animator = animators.setdefault(ids[part], dict(name=part, type="bone", keyframes=[]))
            for t, xyz in keys:
                animator["keyframes"].append(dict(channel=channel, time=t, interpolation="linear",
                    uuid=uid(f"{name}/{part}/{channel}/{t}"), data_points=[dict(zip("xyz", map(str, xyz)))]))
        return dict(uuid=uid(name), name=name, loop="hold" if name == "flail_whip_swing" else "loop",
                    length=length, snapping=20, animators=animators)

    def pose(name, parts):
        return action(name, 1, [(part, ch, [(0, xyz), (1, xyz)]) for part, ch, xyz in parts])

    flail, guard = "main_flail", "offhand_shield"
    l1, l2, l3 = ("chain_link_1", "chain_link_2", "chain_link_3")
    head = "radiator_mace"
    idle = pose("idle_drawn", [(p, "rotation", ZERO) for p in (flail, l1, l2, l3, head, guard)])
    # The handle leads. The last eye and radiator catch up at extension.
    times = (0, 0.15, 0.3, 0.45, 0.55, 0.7, 0.85, 1.05, 1.25)

    def arc(part, values):
        return part, "rotation", list(zip(times, [(0, 0, v) for v in values]))

    whip = action("flail_whip_swing", 1.25, [
        (flail, "rotation", list(zip(times, [ZERO, (0, -7, -6), (0, 9, 17), (0, 22, 41), (0, 26, 38),
                                            (0, 23, 46), (0, 12, 34), (0, 4, 11), ZERO]))),
        (flail, "position", list(zip(times, [ZERO, (-0.74, 1, 0), (-4.12, -1, 1), (-7.46, -4, 2), (-7.93, -5, 2),
                                            (-7.85, -5.8, 2), (-5.96, -3, 1), (-2.62, -1, 0), ZERO]))),
        arc(l1, [0, 2, -37, -117, -146, -139, -75, -10, 0]),
        arc(l2, [0, 1, -9, -22, -4, -5, -16, -14, 0]),
        arc(l3, [0, 0, -5, -9, -2, -5, -12, -9, 0]),
        arc(head, [0, 0, -2, 5, 1, -2, -6, -3, 0]),
        (guard, "rotation", [(0, ZERO), (0.3, (8, -10, -4)), (0.55, (12, -13, -10)), (0.85, (7, -9, -5)), (1.25, ZERO)])])
    back = pose("sheathed_back", [
        (flail, "position", (6.65, 0.69, -3.25)), (flail, "rotation", (0, 0, 12)),
        (l1, "rotation", (0, 0, -15)), (l2, "rotation", (0, 0, 2)), (l3, "rotation", (0, 0, 1)),
        (head, "rotation", (0, 11, 0)), (guard, "position", (-5.35, 0, 2)),
        (guard, "rotation", (0, 0, -8)), ("forearm_cuff", "rotation", (-22, 0, 0))])
    return [idle, whip, back]


def build():
    groups.clear()
    elements.clear()
    roots.clear()
    ids.clear()
    flail = bone("main_flail", GRIP)
    haft(flail)
    radiator(suspension(flail))
    shield = bone("offhand_shield", (SHIELD, 15, -3.83))
    buckler(shield)
    harness(shield)
    # In W1 all faces of each material sample a single embedded swatch.
    swatches = Image.new("RGB", (48, 8))
    for i, color in enumerate(COLORS):
        swatches.paste(color, (i*8, 0, i*8+8, 8))
    buf = io.BytesIO()
    swatches.save(buf, "PNG")
    palette = dict(name="W1_flat.png", id="0", uuid=uid("palette"), path="", internal=True,
                   width=48, height=8, uv_width=48, uv_height=8, visible=True, render_mode="default",
                   source="data:image/png;base64,"+base64.b64encode(buf.getvalue()).decode())
    model = dict(meta=dict(format_version="5.0", model_format="free", box_uv=False),
                 name="JinDahaad_SnS_W1", resolution=dict(width=48, height=8),
                 elements=elements, groups=groups, outliner=roots, textures=[palette], animations=clips())
    MODEL.parent.mkdir(exist_ok=True)
    MODEL.write_text(json.dumps(model, separators=(",", ":")))
    print(MODEL.name, len(elements), "cubes")


def sheet():
    # All views come from the saved file. Only the profile separates the two
    # weapons along the image plane, preserving a common scale and elevation.
    scene = BBScene(MODEL)
    idle = scene.collect_quads("idle_drawn")
    swing = scene.collect_quads("flail_whip_swing", 0.55)
    stowed = scene.collect_quads("sheathed_back")

    def isolate(name):
        def branch(nodes):
            for node in nodes:
                if isinstance(node, dict):
                    if scene.groups[node["uuid"]]["name"] == name:
                        return node
                    found = branch(node["children"])
                    if found:
                        return found
        detail = copy.copy(scene)
        detail.bb = dict(scene.bb, outliner=[branch(scene.bb["outliner"])])
        return detail.collect_quads("idle_drawn")

    flail, shield = isolate("main_flail"), isolate("offhand_shield")
    offset = np.array([0, 0, 6.73])
    profile = ([(v+offset, uv, k) for v, uv, k in flail[0]] +
               [(v-offset, uv, k) for v, uv, k in shield[0]],
               np.vstack([flail[1]+offset, shield[1]-offset]))

    bg = (37, 44, 52)
    paper, gold, teal, rule = "#f2ebdb", "#e4b27d", "#91c4b6", "#535d65"
    board = Image.new("RGB", (4480, 3080), bg)
    draw = ImageDraw.Draw(board)
    fontdir = Path("/System/Library/Fonts")

    def label(x, y, words, size, color, style=2, anchor="lm"):
        face = "Supplemental/Georgia.ttf" if style == -1 else "Avenir Next.ttc"
        try:
            font = ImageFont.truetype(str(fontdir / face), size, index=max(0, style))
        except OSError:
            font = ImageFont.load_default(size=size)
        draw.text((x, y), words, font=font, fill=color, anchor=anchor)

    def view(pose, box, direction, margin=1.065, bounds=None):
        x, y, w, h = box
        shot = dict(view=direction, res=(w, h), ortho=True, margin=margin)
        im = rasterize_scene(scene, *pose, shot, bg_rgb=bg, fixed_pts=bounds)
        board.paste(im, (x, y))

    def heading(n, title, x, y):
        label(x, y, n, 34, gold, 0)
        label(x+85, y, title, 35, paper, 2)

    label(75, 106, "34", 80, gold, -1)
    draw.line((216, 61, 216, 158), rule, 3)
    label(272, 103, "Precipice Mateptro", 92, paper, -1)
    label(1225, 121, "JIN DAHAAD     /     FLAIL & SHIELD", 39, teal, 2)
    label(4400, 78, "W1    /    PURE SCULPT", 48, paper, 2, "rm")
    label(4400, 143, f"{len(scene.elements)} CUBES     ·     0 MESHES     ·     6 FLAT COLORS", 31, gold, 5, "rm")

    heading("01", "FRONT   +Z", 95, 283)
    heading("02", "REAR   −Z", 1455, 283)
    heading("03", "SIDE PROFILE   +X", 2815, 283)
    view(idle, (85, 334, 1330, 1254), "south")
    view(idle, (1445, 334, 1330, 1254), "north")
    view(profile, (2805, 334, 930, 1254), "east")
    label(3790, 283, "GRIP & CUFF    /    REAR ¾", 32, teal)
    angle = [0.91, 0.5, -1]
    right, up, _ = build_camera_basis(np.array(angle))
    aim = np.array((SHIELD, 12, -3.46))
    window = np.array([aim-6.65*right-6.25*up, aim+6.65*right+6.25*up])
    view(shield, (3790, 354, 590, 553), angle, 1, window)
    label(3790, 987, "MACE    /    END VIEW", 32, teal)
    view(isolate("radiator_mace"), (3790, 1036, 590, 540), [-0.125, 1, 0.1], 1.075)

    heading("04", "HERO   ¾", 95, 1687)
    heading("05", "FLAIL WHIP SWING", 1395, 1687)
    heading("06", "SHEATHED BACK", 3405, 1687)
    view(idle, (85, 1752, 1270, 1242), [-0.63, 0.34, 1])
    view(swing, (1385, 1752, 1980, 1242), [0.065, 0.13, 1], 1.055)
    view(stowed, (3395, 1752, 1000, 1242), [0.26, 0.16, 1])

    for y in [211, 1612, 3028]:
        draw.line((70, y, 4410, y), rule, 3)
    for x in [1430, 2790, 3750]:
        draw.line((x, 254, x, 1572), rule, 2)
    for x in [1370, 3380]:
        draw.line((x, 1654, x, 2986), rule, 2)
    draw.rectangle((3790, 354, 4380, 907), outline=rule, width=2)
    draw.line((3790, 941, 4380, 941), rule, 2)
    for i, caption in enumerate(("Bronze", "Edge", "Verdigris", "Iron", "Leather", "Core")):
        x = 1440 + i*182
        draw.rectangle((x, 2812, x+156, 2866), fill=COLORS[i])
        label(x, 2909, caption, 30, paper, 5)
    SHEET.parent.mkdir(exist_ok=True)
    board.save(SHEET)
    print(SHEET.name, board.size)


if __name__ == "__main__":
    build()
    sheet()
