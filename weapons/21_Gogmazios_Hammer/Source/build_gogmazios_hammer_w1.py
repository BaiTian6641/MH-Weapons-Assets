#!/usr/bin/env python3
"""Bound Admonition | Blockbench 5 Free | W1 geometry and pose sheet.

Run from any directory with Python 3, NumPy and Pillow. The embedded swatches
are shared by design. Edit mode is drawn, the held charge_lvl3 endpoint is open.
"""
import base64
import io
import json
import math
import sys
import uuid
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "_inputs"))
import preview_bbmodel_fast as preview

MODEL = ROOT / "Model/Gogmazios_Hammer_W1.bbmodel"
SHEET = ROOT / "Preview/w1_silhouette_sheet.png"
PALETTE = {
    "oiled_iron":      "#444855",
    "abyss_indigo":    "#304375",
    "tarnished_gold":  "#a57c48",
    "charred_leather": "#30282b",
    "fire_blast":      "#fd681e",
    "fire_blast_core": "#ff9e38",
}
IRON, BLUE, BRASS, HIDE, EMBER, HOT = range(6)
V = np.asarray
rotation = preview.matrix_zyx
ZERO = (0, 0, 0)


def uid(name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "armory/21/W1/" + name))


def vec(values):
    return [round(float(x), 5) for x in values]


def palette_tile(name, color, index):
    data = io.BytesIO()
    Image.new("RGB", (16, 16), color).save(data, "PNG")
    return dict(name=name + ".png", uuid=uid(name), id=str(index), path="",
                internal=True, visible=True, width=16, height=16, uv_width=16,
                uv_height=16, file_format="png", render_mode="default",
                source="data:image/png;base64," + base64.b64encode(data.getvalue()).decode())


class Hammer:
    def __init__(self):
        self.bones = {}
        self.groups = []
        self.outliner = []
        self.cubes = []
        self.tracks = {}

    def bone(self, name, at, parent=None, travel=None):
        key = uid(name)
        self.groups.append(dict(name=name, uuid=key, origin=vec(at), rotation=ZERO,
                                autouv=0, isOpen=False, export=True, visibility=True))
        siblings = self.bones[parent] if parent else self.outliner
        self.bones[name] = []
        siblings.append(dict(uuid=key, isOpen=not parent, children=self.bones[name]))
        if travel:
            frames = []
            for time, distance in [(0, ZERO), (1, travel)]:
                xyz = dict(zip("xyz", map(str, distance)))
                frames.append(dict(uuid=uid(name + str(time)), time=time, channel="position",
                                   interpolation="linear", data_points=[xyz]))
            self.tracks[key] = dict(type="bone", name=name, keyframes=frames)
        return name

    def box(self, bone, name, center, size, mat, angles=ZERO):
        p, r = V(center), V(size) / 2
        key = uid(f"{bone}/{name}/{len(self.cubes)}")
        faces = {face: dict(uv=[1, 1, 15, 15], texture=mat) for face in preview.FACES}
        self.cubes.append({"type": "cube", "name": name, "uuid": key,
                           "from": vec(p-r), "to": vec(p+r), "origin": vec(p),
                           "rotation": vec(angles), "box_uv": False, "autouv": 0,
                           "export": True, "visibility": True, "color": mat, "faces": faces})
        self.bones[bone].append(key)

    def beam(self, bone, name, a, b, width, depth, mat, lap=0.08):
        """Run the long local Y edge between two seats. Keep Z across the broadside."""
        a, b = V(a), V(b)
        x, y, z = b - a
        length = np.linalg.norm(b-a)
        tilt = math.degrees(math.asin(z / length))
        roll = math.degrees(math.atan2(-x, y))
        self.box(bone, name, (a+b)/2, (width, length+2*lap, depth), mat, (tilt, 0, roll))

    def spike(self, bone, name, base, bend, tip, gauge, mat):
        """Broad socket, bent tooth and narrow, overlapping chisel point."""
        base, bend, tip = map(V, (base, bend, tip))
        joint = bend + 0.54 * (tip - bend)
        self.beam(bone, name+"_root", base, bend, gauge, gauge*1.08, mat, 0.19)
        self.beam(bone, name+"_taper", bend, joint, gauge*0.62, gauge*0.64, mat, 0.16)
        self.beam(bone, name+"_point", joint, tip, max(0.34, gauge*0.215),
                  max(0.34, gauge*0.24), mat)

    def barrel(self, bone, name, at, diameter, length, mat, rake=0):
        """Four overlapping solids form an octagonal section with a filled center."""
        for az in (0, 45, 90, 135):
            self.box(bone, name, at, (diameter, length, diameter*(math.sqrt(2)-1)),
                     mat, (0, az, rake))

    def save(self):
        charge = dict(name="charge_lvl3", uuid=uid("charge_lvl3"), loop="hold", length=1,
                      snapping=1, override=True, animators=self.tracks)
        data = dict(meta=dict(format_version="5.0", model_format="free", box_uv=False),
                    name="Bound Admonition", model_identifier="gogmazios_hammer_w1",
                    resolution=dict(width=16, height=16), elements=self.cubes, groups=self.groups,
                    outliner=self.outliner, animations=[charge],
                    textures=[palette_tile(k, v, i) for i, (k, v) in enumerate(PALETTE.items())])
        MODEL.parent.mkdir(exist_ok=True)
        MODEL.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")


def haft(h, root):
    shaft = h.bone("two_hand_haft", (0, 14, 0), root)
    h.barrel(shaft, "tang", (0, 13.3, 0), 1.12, 22.5, IRON)
    for y, length, name in [(5.39, 5.98, "lower"), (18.75, 6.8, "upper")]:
        h.barrel(shaft, name+"_grip", (0, y, 0), 1.48, length, HIDE)
    for y, d, length, mat in [(2.05, 2.12, 0.79, IRON), (2.5, 1.77, 0.34, BRASS),
                              (8.2, 1.72, 0.46, IRON), (15.46, 1.88, 0.58, IRON),
                              (21.72, 1.88, 0.66, IRON)]:
        h.barrel(shaft, "ferrule", (0, y, 0), d, length, mat)

    guard = h.bone("pommel_crook", (0, 9.4, 0), shaft)
    for s in (-1, 1):
        h.box(guard, "socket_lip", (0, 9.62+s*1.73, 0), (1.89,.38,1.94), IRON)
    h.box(guard, "pin_block", (0, 9.62, 0), (1.64, 3.62, 1.64), IRON)
    # In the horizontal drawn view the piston caps stand upright above the haft.
    for i, y in enumerate((8.4, 9.64, 10.88)):
        stem = 2.47 if i == 1 else 2.2
        h.box(guard, "piston_%d" % (i+1), ((stem+.4)/2, y, 0), (stem-.4, .55, .61), BRASS)
        h.box(guard, "piston_head", (stem, y, 0), (.65, .86, .86), IRON, (45, 0, 0))
        h.box(guard, "pin_boss", (stem+.33, y, 0), (.32, .5, .5), BRASS, (45, 0, 0))
        for s in (-1, 1):
            h.box(guard, "lock_pin", (0, y, s*.81), (.56, .56, .34), BRASS, (0, 0, 45))
    for y in (8.45, 10.83):
        h.box(guard, "guard_socket", (-3.36,y,0), (1.12,.96,1.77), IRON)
        h.beam(guard, "guard_strut", (-.54, y, 0), (-3.52, y, 0), .61, .83, IRON)
        h.spike(guard, "guard_thorn", (-3.08,y,0), (-4.31,y-.05,0), (-6.74,y-.39,0), .78, IRON)
    rail = [(-3.27, 11.93, 0), (-3.42, 5.15, 0), (-3.79, 3.12, 0),
            (-4.39, 1.64, 0), (-5.23, .86, 0)]
    for a, b in zip(rail, rail[1:]):
        h.beam(guard, "bowed_knuckle_guard", a, b, .84, 1.51, IRON, .13)
    h.beam(guard, "heel_rivet", (-4.05, 2.52, -.99), (-4.05, 2.52, .99), .79, .79, BRASS)
    h.spike(guard, "return_spur", (-3.86,2.54,0), (-2.69,1.81,0), (.24,.19,0), .9, IRON)


def throat(h, root):
    neck = h.bone("ribbed_neck", (0, 21.7, 0), root)
    h.beam(neck, "sinew", (0,21.6,0), (-1.46,25.73,0), 2.27, 2.26, BLUE)
    h.beam(neck, "tenon", (-1.52,25,0), (.19,33.94,0), 4.12, 3.99, BLUE)
    h.beam(neck, "nape", (.54,23.46,0), (1.22,32.35,0), 1.4, 2.52, IRON)
    for i, (x, y, w, d, slope) in enumerate([
            (-.38,22.59,2.39,2.57,14), (-.78,23.49,3.14,3.14,17),
            (-1.25,24.42,3.89,3.73,18), (-1.42,25.48,4.53,4.24,8),
            (-1.18,26.53,4.62,4.39,-10), (-.68,28.7,4.85,4.94,-13),
            (-.42,29.75,5.03,5.35,-14), (-.34,30.8,5.3,5.69,-17),
            (-.23,31.97,5.73,6.08,-18)]):
        h.box(neck, "gular_scale", (x,y,0), (w,1.23,d*.71), BLUE, (0,0,slope))
        for s in (-1,1):
            h.box(neck, "rib", (x+.19,y+.12,s*d*.359), (w*.73,1.15,d*.28),
                  BLUE, (s*(14 if i%2 else 21),s*6,slope-6))
    cuff = h.bone("collar_band", (-.89,27.42,0), neck)
    h.barrel(cuff, "canted_collar", (-.89,27.42,0), 6.47, 2.19, IRON, -12)
    for s in (-1,1):
        h.box(cuff, "collar_lug", (-.49,27.37,s*3.21), (1.97,1.13,.52), IRON, (0,0,-12))
        h.box(cuff, "collar_key", (-.51,27.37,s*3.48), (.79,.79,.36), BRASS, (0,0,33))
    h.spike(cuff, "band_spur", (-3.31,27.91,0), (-4.59,28.33,0), (-6.56,28.62,0), .86, IRON)


def back_iron(h, root):
    arc = h.bone("spiked_arc_brace", (2.3,26.73,0), root)
    path = [(2.89,21.47,0), (2.72,24.09,0), (3.45,27.28,0), (4.98,30,0),
            (7.63,33.17,0), (9.05,35.58,0), (10.04,38.49,0), (9.97,41.32,0),
            (9.36,42.94,0), (8.03,44.14,0), (6.39,44.61,0), (4.49,44.5,0)]
    for a,b in zip(path, path[1:]):
        h.beam(arc, "bow", a, b, 1.27, 2.46, IRON, .16)
    for i,(x, y, x0, y0, xt, yt) in enumerate([
            (2.75,23.39,.5,23.25,6.36,23.99), (4.75,29.65,1.58,30.96,8.05,27.17),
            (8.87,35.4,5.66,36.3,13.65,34.12), (9.88,41.51,6.49,40.57,13.67,42.98)]):
        h.beam(arc, "stay", (x0,y0,0), (x,y,0), .94, 1.0, IRON)
        h.beam(arc, "compression_nut", (x0+.19,y0,0), (x0+1.05,y0+(y-y0)*.26,0),
               1.46, 1.47, BRASS, .04)
        h.box(arc, "axle", (x,y,0), (1.65,1.65,2.81), IRON, (0,0,22+i*12))
        for s in (-1,1):
            h.box(arc, "axle_head", (x,y,s*1.52), (.86,.86,.44), BRASS, (0,0,45))
        h.spike(arc, "iron_prickle", (x,y,0), (x+.29*(xt-x),y+.29*(yt-y),0),
                (xt,yt,0), .91, IRON)
    h.beam(arc, "collar_bridge", (1.67,26.94,0), (3.48,26.65,0), 1.56, 1.77, IRON)
    h.beam(arc, "crown_clasp", (6.42,44.4,0), (5.91,42.41,0), 1.38, 1.83, IRON)


def anvil(h, root):
    head = h.bone("anvil", (0,32,0), root)
    # The central load path remains continuous from the neck out to the impact edge.
    for x,y,w,l,d,a,mat in [
            (.04,35.96,9.23,8.9,7.64,-15,IRON),
            (3.64,37.71,6.64,7.63,7.75,-21,IRON),
            (3.2,40.25,7.39,5.7,7.38,14,BLUE),
            (-1.67,38.5,9.72,8.02,8.45,16,IRON),
            (-5.14,36.67,7.56,7.48,8.5,24,BLUE),
            (-8.41,35.99,5.6,5.04,8.2,24,BLUE),
            (-8.59,35.07,5.42,4.55,8.74,-28,BLUE),
            (-10.94,35.53,4.66,2.73,9.27,0,IRON),
            (-11.75,35.57,3.48,1.88,9.66,0,BLUE)]:
        h.box(head, "striking_mass", (x,y,0), (w,l,d), mat, (0,0,a))
    # Dense transverse striking face with kicked-out ends.
    h.box(head, "anvil_edge", (-13.31,35.57,0), (1.26,1.32,9.96), IRON)
    for s in (-1,1):
        h.box(head, "flared_corner", (-12.78,35.57,s*4.67), (2.56,1.69,2.6),
              BLUE, (0,s*16,0))
        h.box(head, "end_tooth", (-13.56,35.56,s*5.62), (1.65,1.04,1.6),
              BLUE, (0,s*24,0))
        h.box(head, "strike_face", (-13.9,35.56,s*2.28), (.63,1.57,3.99), IRON, (0,-s*4,0))
        for dy in (-1,1):
            h.box(head, "impact_shoulder", (-11.96,35.56+dy*1.42,s*2.97),
                  (3.42,1.24,3.67), BLUE, (-dy*s*10,s*7,dy*29))
        h.box(head, "facet", (-10.32,38.28,s*2.9), (3.01,1.38,3.97), BLUE,
              (-s*16,s*8,32))
        h.beam(head, "impact_rib", (-12.83,36.71,s*1.25), (-10.21,38.32,s*1.01),
               1.25,1.22,IRON)
    for dy in (-1,1):
        h.box(head, "beaten_bevel", (-11.63,35.55+dy*1.06,0), (4.1,1.31,9.72),
              BLUE, (0,0,dy*23))
    return head


def crest(h, head):
    ridge = h.bone("dorsal_crown", (3,39,0), head, (0,.62,0))
    for x,y,w,l,d,a in [(5.05,41.42,5.46,3.56,6.61,-22),
                        (1.06,42.09,5.71,4.39,7.02,5),
                        (-3.34,41.21,5.47,3.82,7.71,20),
                        (-6.69,39.62,4.63,3.01,7.91,31),
                        (-9.49,37.87,4.11,2.27,8.46,33)]:
        h.box(ridge, "dorsal_scute", (x,y,0), (w,l,d), BLUE, (0,0,a))
    # The high tine leans back over the next three, each taking a shallower rake.
    for i,(x,y,x1,y1,x2,y2,r) in enumerate([
            (3.32,42.87,2.69,45.92,1.36,50.95,2.26),
            (-.54,42.05,-1.86,44.65,-4.13,48.15,1.88),
            (-4.31,40.89,-5.69,42.96,-8.61,45.48,1.59),
            (-7.45,39.42,-8.99,40.82,-11.52,42.14,1.15)]):
        h.box(ridge, "crown_socket", (x,y+.26,0), (r*1.5,2.06,r*2.2), IRON, (0,0,17+i*9))
        h.box(ridge, "spine_knuckle", (x,y+.91,0), (r*1.57,1.32,r*1.81), IRON, (0,0,31+i*6))
        h.spike(ridge, "crown_horn", (x,y,0), (x1,y1,0), (x2,y2,0), r, BLUE)
        for s in (-1,1):
            h.beam(ridge, "horn_flank", (x+.68,y-.55,s*2.19),
                   (x1+.28,y1-.21,s*1.13), r*.79, r*.9, BLUE)
            start = (x-.54,y-.69,s*2.96)
            end = (x1-.41, y1-.47,s*4.35)
            h.beam(ridge, "rack", start, end, r*.72, 1.28, BLUE)
            reach = (2.46, 1.69, 1.79, 1.17)[i]
            tip = (x1-reach+.31, y1+.77*reach, s*(4.8+reach))
            joint = V(end)*.49 + V(tip)*.51
            h.beam(ridge, "rack_slope", end, joint, .86-i*.09, .82-i*.09, BLUE, .16)
            h.beam(ridge, "rack_tip", joint, tip, .42, .44, IRON, .12)
    h.spike(ridge, "barb", (3.55,43.34,0), (4.34,44.43,0), (5.46,46.35,0), .97, BLUE)


def jaw(h, head):
    jaw = h.bone("lower_jaw", (-2.25,33,0), head, (0,-.56,0))
    h.box(jaw, "jaw_body", (-5.09,32.48,0), (6.53,2.44,7.86), IRON, (0,0,9))
    h.box(jaw, "mandible", (-6.02,31.32,0), (4.48,2.14,6.82), BLUE, (0,0,-8))
    for s in (-1,1):
        h.beam(jaw, "jaw_ridge", (-2.37,32.51,s*3.46), (-7.8,31.51,s*4.36), 2.22, 1.69, BLUE)
        h.beam(jaw, "jaw_lip", (-3.85,32.56,s*4.21), (-7.99,32.29,s*4.97), .81, 1.14, IRON)
        h.spike(jaw, "hooked_talon", (-6.86,31.91,s*3.74), (-6.14,29.54,s*4.0),
                (-6.76,26.89,s*4.55), 1.97, BLUE)
        h.beam(jaw, "talon_flange", (-7.38,31.48,s*4.49), (-6.07,30.6,s*4.92),
               1.78, 1.11, BLUE)
        h.beam(jaw, "hook_edge", (-7.82,31.9,s*4.39), (-6.99,29.14,s*4.64),
               1.16, 1.08, BLUE)


def cheeks(h, head, s):
    side = "front" if s > 0 else "rear"
    shell = h.bone(side+"_scales", (1,34,s*3.55), head, (0,0,s*.23))
    upper = h.bone(side+"_upper_plates", (4,37,s*4.21), shell, (0,.53,s*.12))
    lower = h.bone(side+"_lower_plates", (-3,34,s*4.02), shell, (0,-.39,s*.11))
    fire = h.bone(side+"_fire_blast", (0,36,s*4.21), head, (0,0,s*.4))
    hot = h.bone(side+"_hot_core", (0,36,s*4.21), fire, (0,0,s*.486))

    cap = h.bone(side+"_crown_ember", (1,40,s*5.21), hot, (0,.34,s*.11))

    def plate(bone, name, x,y,z,w,l,d,angle, pitch=0, yaw=0, mat=BLUE):
        h.box(bone, name, (x,y,s*z), (w,l,d), mat, (s*pitch,s*yaw,angle))

    def seam(points, width, crown=False):
        # The hot end of a dorsal vein follows the rising cap under its lip.
        tip = cap if crown else hot
        for a, b in zip(points, points[1:]):
            x,y,z = a
            u,v,t = b
            h.beam(fire, "fire_blast", (x,y,s*z), (u,v,s*t), width, 1.26, EMBER, .055)
            h.beam(tip, "hot_core", (x,y,s*(z-.16)), (u,v,s*(t-.16)), width*.94, 1.01, HOT, .035)

    # Two chevrons wrap the hammer face. Inset coals sit under their raised lips.
    for dy, arm in [(1,upper), (-1,lower)]:
        plate(arm,"edge_wing", -10.12,35.53+dy*1.34,5.07,5.05,1.61,2.42,
              dy*41,dy*11,-8)
        plate(shell,"mid_wing", -6.94,35.54+dy*1.31,5.15,4.14,1.35,2.35,
              dy*43,dy*17,-6)
        plate(arm,"cutwater", -11.51,35.53+dy*1.27,4.65,4.91,1.18,2.06,
              dy*25,-dy*17,-8,IRON)
    plate(shell,"impact_keel",-11.78,35.54,5.11,3.79,1.24,1.97,0,0,-12)
    plate(shell,"keel_cut",-7.79,35.57,5.24,1.41,1.41,2.07,45,-10,0)
    seam([(-7.04,37.86,4.81),(-9.56,35.54,5.31),(-7.16,33.34,4.89)], .59)
    seam([(-4.13,38.55,5.32),(-6.47,35.66,5.56),(-4.72,33.65,5.03)], .62)

    plate(shell,"drive_point",-5.02,35.83,5.14,1.5,1.75,2.06,42,9,2)
    plate(lower,"jaw_point",-5.27,33.12,4.98,2.52,1.23,1.72,-13,-19,7)
    plate(upper,"brow_fold",-6.18,39.19,4.69,3.57,1.55,1.74,37,-26,-7)

    # Shoulder plates fan from the throat toward the hammered ridge.
    plate(shell,"cheek",-2.12,35.28,4.14,6.8,4.28,2.94,-23,12,4)
    plate(shell,"temple",2.18,36.69,3.92,6.57,5.59,2.69,18,-8,9,IRON)
    plate(shell,"jowl",-.09,33.2,3.55,4.1,3.02,2.28,-20,15,-6,IRON)
    plate(shell,"cheek_fan",-3.32,35.86,4.71,4.39,2.17,2.15,-9,-14,5)
    plate(shell,"malar_edge",-2.19,34.73,5.02,6.12,1.73,1.64,-33,11,10,IRON)
    plate(shell,"malar_cut",-2.29,34.89,5.38,5.58,.81,1.39,-28,-24,10)
    plate(lower,"scarf",1.62,32.94,3.88,2.78,6.22,2.37,-16,18,-6,IRON)
    plate(lower,"gullet",1.34,31.06,3.19,1.27,5.34,1.77,-12,17,11)
    for x,y,z in [(-1.83,34.57,6.09),(-.47,33.88,5.81),(1.29,32.25,4.95)]:
        plate(shell,"scale_rivet",x,y,z-.06,.54,.54,1.05,45,17,0,BRASS)

    # The dorsal scales fold around the crown. The inner faces are buried in the anvil.
    plate(upper,"fore_scale",-5.24,39.65,4.21,3.36,4.31,2.53,-34,-21,-16)
    plate(upper,"brow",-3.55,39.17,4.91,2.52,4.79,2.57,-16,-12,-9)
    plate(upper,"brow_crest",-2.91,41.79,4.46,3.48,2.45,2.17,19,-33,-4)
    plate(upper,"brow_tip",-3.1,37.4,5.13,2.27,1.8,2.17,29,-6,-14)
    plate(upper,"ridge_scale",.07,39.39,5.01,3.24,4.92,2.53,-12,-13,3)
    plate(upper,"ridge_crest",.89,42.14,4.21,2.87,2.76,2.66,7,-33,-1)
    plate(upper,"high_scale",1.75,41.43,4.66,2.36,2.48,2.19,40,-12,3)
    plate(upper,"high_crest",5.03,41.95,3.88,4.95,2.74,2.34,-31,-31,15)
    plate(shell,"occipital",4.13,39.82,4.81,5.37,2.12,2.19,36,-18,12)
    plate(shell,"occipital_roll",2.62,38,5.03,2.81,1.69,2.17,51,-3,14)
    plate(upper,"heel",6.48,38.64,3.67,2.64,4.89,2.55,-18,-9,26,IRON)
    plate(lower,"heel_scale",5.18,37.08,4.16,5.33,2.2,2.52,28,8,15)
    plate(lower,"heel_lip",4.57,34.87,3.84,4.61,2.03,2.41,18,17,18,IRON)
    plate(lower,"heel_point",3.22,32.86,3.35,3.05,3.19,1.97,-28,12,8,IRON)
    # Thick rolled edges curl over each fracture, leaving a narrow, irregular slot.
    plate(upper,"brow_roll",-2.92,39.12,5.34,1.1,3.56,1.75,-19,-12,19)
    plate(upper,"brow_chamfer",-1.83,41.78,4.93,1.16,3.08,1.69,-32,-24,18)
    plate(upper,"ridge_corner",-.03,37.68,5.42,2.71,1.66,1.68,-29,19,14)
    plate(upper,"keystone",1.45,41.49,4.95,1.39,2.83,1.87,28,-22,16)
    plate(shell,"occipital_bevel",3.48,39.36,5.11,3.53,1.35,1.78,48,-19,11)
    plate(upper,"heel_roll",5.48,39.79,4.86,4.02,1.52,1.82,23,-11,19)
    plate(lower,"heel_fold",5.4,37.49,4.84,3.86,1.53,1.98,26,-15,16)
    plate(lower,"heel_boss",6.81,37.16,4.24,2.02,1.68,1.75,26,8,21)
    plate(lower,"heel_scute",5.42,35.1,4.6,3.84,1.43,1.93,14,18,17,IRON)
    plate(lower,"heel_bevel",3.26,35.51,5.0,2.46,1.25,1.73,-32,20,13)
    plate(shell,"temple_cap",.61,35.86,5.05,4.52,1.88,1.84,-29,4,16,IRON)
    plate(shell,"throat_seam",1.69,33.8,4.58,1.85,4.41,1.73,-35,16,13,IRON)
    seam([(-.19,42.74,4.62),(-1.53,40.85,5.54),(-1.6,39.87,5.7),
          (-2.31,37.43,5.19)], .6, crown=True)
    seam([(1.89,43.22,4.39),(3.46,41.08,5.34),(1.91,39.76,5.63),
          (.82,38.06,5.17)], .65, crown=True)
    seam([(7.29,39.7,3.21),(4.32,38.38,5.43),(2.87,36.73,4.89)], .59)
    seam([(6.86,36.61,3.95),(5.12,35.82,5.18),(3.68,36.14,4.93)], .5)


def build():
    h = Hammer()
    root = h.bone("hammer_root", (0,14,0))
    haft(h, root)
    throat(h, root)
    back_iron(h, root)
    head = anvil(h, root)
    crest(h, head)
    jaw(h, head)
    for s in (1,-1):
        cheeks(h, head, s)
    h.save()
    scene = preview.BBScene(MODEL)
    print(len(h.cubes), "cubes,", len(h.groups), "bones")
    print("Minimum edge", round(min(min(V(e["to"])-e["from"]) for e in h.cubes), 5), "BB")
    for clip,t in [(None,0),("charge_lvl3",1)]:
        _, pts = scene.collect_quads(clip, t)
        print(clip or "drawn", vec(np.ptp(pts, axis=0)), "BB", vec(pts.min(0)), vec(pts.max(0)))
    return scene


# Plate layout. All images, including the detail crops, come from the saved model.
PAPER = (236, 234, 226)
STONE = (221, 222, 215)
INK = (33, 39, 52)
MUTED = (77, 83, 88)
RULE = (183, 184, 178)
RUST = (166, 65, 22)


def contact_light(quads, points, spec, frame):
    """Soft contact shading for the proof only. Reuse the supplied rasterizer
    with camera Z as the U coordinate of a gray ramp to obtain a depth image.
    """
    ramp = np.full((1, 224, 4), 255, dtype=np.uint8)
    ramp[0, :, :3] = np.arange(224)[:, None]
    texture = dict(arr=ramp, w=224, h=1, uv_w=224, uv_h=1, emissive=True, frames=1)
    low = points[:, 2].min()
    span = np.ptp(points[:, 2])
    depth_faces = []
    for verts, _, _ in quads:
        u = 1 + 222*(verts[:, 2]-low)/span
        depth_faces.append((verts, [(v, 0) for v in u], 0))
    zpass = preview.rasterize_scene(SimpleNamespace(textures=[texture]), depth_faces,
                                   points, spec, (0, 0, 0), fixed_pts=frame)
    z = np.asarray(zpass, dtype=np.float32)[:, :, 0] * (span/249)
    pixels = min(spec["res"] / np.ptp(frame[:, :2], axis=0)) / spec["margin"]
    shade = np.zeros_like(z)
    for radius in (.17, .42, .91):
        step = max(1, round(radius * pixels))
        for axis in (0, 1):
            for sign in (-1, 1):
                dz = np.roll(z, sign*step, axis=axis)-z
                shade += np.clip((dz-radius*.55)/(radius+.17), 0, 1) * np.clip(1-dz/6, 0, 1)
    shading = Image.fromarray(np.uint8(255*np.minimum(.48, shade*.099)))
    smooth = shading.filter(ImageFilter.GaussianBlur(max(1.1, .06*pixels)))
    return 1.14 - np.asarray(smooth, dtype=np.float32)/255


def shot(scene, size, direction, time=0, roll=0, focus=None, bg=PAPER, margin=1.06):
    # Transform the camera basis to keep the same studio key on every side.
    view = preview.VIEW_DIRS[direction] if isinstance(direction, str) else V(direction)
    axes = rotation(0, 0, roll) @ np.stack(preview.build_camera_basis(view))
    quads, points = scene.collect_quads("charge_lvl3", time)
    quads = [(v @ axes.T, uv, tex) for v, uv, tex in quads]
    points = points @ axes.T
    frame = points if focus is None else V(focus)
    spec = dict(view="south", res=size, margin=margin, ortho=True)
    rgb = preview.rasterize_scene(scene, quads, points, spec, bg, fixed_pts=frame)
    light = contact_light(quads, points, spec, frame)
    pixels = np.array(rgb)
    metal = (pixels[:, :, 0] < 145)
    pixels[metal] = np.clip(pixels[metal] * light[metal, None], 0, 255).astype(np.uint8)
    return Image.fromarray(pixels)


def face(which, size):
    fonts = Path("/System/Library/Fonts")
    files = {"title": ("Supplemental/Iowan Old Style.ttc", 1, "DejaVuSerif-Bold.ttf"),
             "label": ("Avenir Next.ttc", 2, "DejaVuSans-Bold.ttf"),
             "bold": ("Avenir Next.ttc", 0, "DejaVuSans-Bold.ttf"),
             "mono": ("Menlo.ttc", 0, "DejaVuSansMono.ttf")}
    name, index, fallback = files[which]
    if (fonts / name).exists():
        return ImageFont.truetype(str(fonts / name), size, index=index)
    try:
        return ImageFont.truetype(fallback, size)
    except OSError:
        return ImageFont.load_default(size=size)


def make_sheet(scene):
    sheet = Image.new("RGB", (3840, 2880), PAPER)
    draw = ImageDraw.Draw(sheet)

    def label(x, y, text, font="label", size=31, color=INK, align="lm"):
        draw.text((x, y), text, font=face(font, size), fill=color, anchor=align)

    def line(start, end, fill=RULE, width=2):
        draw.line([start, end], fill=fill, width=width)

    def panel(x, y, w, height, view, **kwargs):
        # Oversample only the render. The typography is drawn at native size.
        res = [round(1.35*n) for n in (w, height)]
        art = shot(scene, res, view, **kwargs)
        sheet.paste(art.resize((w,height), Image.Resampling.LANCZOS), (x,y))

    label(74, 53, "21   /   GOGMAZIOS     ·     GOGMA ARTIAN HAMMER", "mono", 28, RUST)
    label(70, 125, "Bound Admonition", "title", 92)
    names = ["Oiled iron", "Abyss indigo", "Tarnished gold", "Charred leather", "Fire blast", "Hot core"]
    for i, (name, color) in enumerate(zip(names, PALETTE.values())):
        x = 1642+i*360
        draw.rectangle((x, 65, x+328, 107), fill=color)
        label(x, 146, name, "label", 28)
    line((72,210), (3768,210), INK, 3)

    # An oblique view of the impact surface and a fixed pair of broadside details.
    panel(72,244,1456,1264,(-.50,.29,1),roll=54,margin=1.065,bg=STONE)
    label(117, 300, "HERO   /   3/4", "bold", 31)
    line((981,334),(1480,334),MUTED)
    label(982, 383, "POMMEL   /   PISTONS", "mono", 26, MUTED)
    panel(981,419,500,342,(.35,.05,1),roll=90,bg=STONE,margin=1,
          focus=[[-14.5,-7.42,0],[1.58,3.96,0]])
    label(117, 1449, "DRAWN", "mono", 28, MUTED)
    for x, t, caption in [(1552,0,"HEAD & ARC BRACE"), (2672,1,"CHARGE LV. 3")]:
        panel(x,344,1096,1164,(.155,.105,1),time=t,
              focus=[[-15.4,19.4,0],[14.55,52.5,0]],margin=1)
        label(x+548,290,caption,"bold",33, RUST if t else INK, "mm")
    line((2660,256),(2660,1508))
    line((72,1540),(3768,1540),INK,3)

    angles = [("south","Front","+Z"), ("north","Rear","−Z"),
              ("west","Left","−X"), ("east","Right","+X"),
              ((.81,.32,-1),"Rear","3/4"), ("south","Charged","LV. 3")]
    for i, (view, title, axis) in enumerate(angles):
        x = 72 + i*616
        if i:
            line((x,1584), (x,2715))
        label(x+304,1612,title,"bold",35,INK,"rm")
        label(x+327,1614,axis,"mono",29,RUST)
        cx = (-.42, .42, 0, 0, 2.12, -.42)[i]
        panel(x+3,1660,610,1060,view,time=int(i==5),
              focus=[[cx-15.15,-1,0],[cx+15.15,52.9,0]],margin=1)
    line((72,2755), (3768,2755),INK,3)
    label(74,2813,"W1    /    SILHOUETTE & FLAT PALETTE","bold",29)
    label(1920,2814, f"{len(scene.elements)} CUBES    ·    {len(scene.groups)} BONES    ·    0 MESHES",
          "mono",27,MUTED,"mm")
    _, points = scene.collect_quads()
    dim = " × ".join(f"{n:.2f}" for n in np.ptp(points, axis=0))
    label(3767,2814, f"DRAWN     {dim} BB","mono",27,MUTED,"rm")
    SHEET.parent.mkdir(exist_ok=True)
    sheet.save(SHEET)


if __name__ == "__main__":
    make_sheet(build())
