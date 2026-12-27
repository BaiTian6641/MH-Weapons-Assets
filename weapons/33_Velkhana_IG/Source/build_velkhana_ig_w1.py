#!/usr/bin/env python3
"""Wise Fylos / Icescepter. Build W1 and render its pose sheet with NumPy and Pillow."""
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
MODEL = ROOT / "Model/Velkhana_IG_W1.bbmodel"
SHEET = ROOT / "Preview/w1_silhouette_sheet.png"
sys.path.insert(0, str(ROOT / "_inputs"))
sys.dont_write_bytecode = True
import preview_bbmodel_fast as preview

WHITE, SILVER, ICE, BLUE, SLATE, LILAC = range(6)
COLORS = ("#FCFDFF", "#CEDFEB", "#92E5FF", "#6293CD", "#303E63", "#D2ADFF")
ZERO = (0, 0, 0)
AXIS = np.array([0., 17., 0.])
WRIST = np.array([-3.5, 10.2, 0.])
PERCH = WRIST + [0, 0, 3.76]
TURN = -51
PERCH_YAW = -63
ROT = preview.matrix_zyx


def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "mhwi/velkhana/ig/w1/" + key))


def xyz(vec):
    return [round(float(x), 6) for x in vec]


def euler(m):
    # Recover intrinsic ZYX angles after composing the part, sweep and bevel.
    y = math.asin(np.clip(-m[2, 0], -1, 1))
    if abs(math.cos(y)) < 1e-7:
        x, z = math.atan2(-m[1, 2], m[1, 1]), 0
    else:
        x = math.atan2(m[2, 1], m[2, 2])
        z = math.atan2(m[1, 0], m[0, 0])
    return xyz(np.degrees([x, y, z]))


def swatches():
    im = Image.new("RGB", (48, 8))
    for i, color in enumerate(COLORS):
        im.paste(color, (8*i, 0, 8*i+8, 8))
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return dict(name="W1_frost_palette.png", uuid=uid("palette"), id="0", internal=True,
                path="", visible=True, width=48, height=8, uv_width=48, uv_height=8,
                render_mode="default", file_format="png",
                source="data:image/png;base64," + base64.b64encode(buf.getvalue()).decode())


class Model:
    def __init__(self):
        self.nodes = {}
        self.wrist_frame = ROT(0, PERCH_YAW, 0)
        self.bb = dict(meta=dict(format_version="5.0", model_format="free", box_uv=False),
                       name="Wise Fylos / Icescepter  -  W1", model_identifier="velkhana_ig_w1",
                       resolution=dict(width=48, height=8), textures=[swatches()],
                       groups=[], outliner=[], elements=[], animations=[])

    def bone(self, name, parent, pivot, offset=AXIS):
        key = uid(name)
        relative = offset is PERCH or offset is WRIST
        frame = self.wrist_frame if relative else np.eye(3)
        origin = WRIST + frame@(offset-WRIST) if relative else offset
        self.bb["groups"].append(dict(uuid=key, name=name, origin=xyz(origin+frame@pivot),
                                      rotation=ZERO, export=True, visibility=True, isOpen=False))
        node = {"uuid": key, "children": []}
        children = self.nodes[parent] if parent else self.bb["outliner"]
        children.append(node)
        self.nodes[name] = node["children"]
        return Part(self, name, origin, frame)

    def pose(self, name, tracks):
        animators = {}
        for bone, channels in tracks.items():
            keys = []
            for channel, value in channels.items():
                data = {axis: str(n) for axis, n in zip("xyz", value)}
                keys.append(dict(uuid=uid(name+bone+channel), channel=channel, time=0.0,
                                 interpolation="linear", data_points=[data]))
            animators[uid(bone)] = dict(name=bone, type="bone", keyframes=keys)
        self.bb["animations"].append(dict(name=name, uuid=uid(name), length=1,
                                          snapping=1, loop="hold", override=True, animators=animators))


class Part:
    """Local frame for a rigid carving or one independently pivoted wing."""
    def __init__(self, model, bone, base, frame):
        self.model, self.bone = model, bone
        self.base, self.frame = base, frame

    def turn(self, rotation, pivot=ZERO):
        r = ROT(*rotation)
        return Part(self.model, self.bone, self.base+self.frame@(pivot-r@pivot), self.frame@r)

    def box(self, name, color, c, size, rot=ZERO, facets=None):
        pieces = self.model.nodes[self.bone]
        label = "%s_%02d_%s" % (self.bone, len(pieces)+1, name)
        center = self.base + self.frame@c
        half = np.asarray(size)*.5
        faces = {}
        for face in preview.FACES:
            u = 8*(facets or {}).get(face, color)
            faces[face] = dict(uv=[u+2, 2, u+6, 6], texture=0)
        cube = dict(type="cube", name=label, uuid=uid(label), origin=xyz(center),
                    rotation=euler(self.frame@ROT(*rot)), box_uv=False, autouv=0,
                    color=color, faces=faces, visibility=True, export=True)
        cube["from"], cube["to"] = xyz(center-half), xyz(center+half)
        self.model.bb["elements"].append(cube)
        pieces.append(cube["uuid"])

    def rib(self, name, color, a, b, width, depth, roll=0, lap=.12, facets=None):
        """Align the long local X edge between stations, then roll the cross section."""
        a, b = np.asarray(a), np.asarray(b)
        d = b-a
        length = np.linalg.norm(d)
        pitch = -math.degrees(math.asin(d[2]/length))
        yaw = math.degrees(math.atan2(d[1], d[0]))
        self.box(name, color, (a+b)/2, (length+lap, width, depth), (roll, pitch, yaw), facets)


def crown(m):
    # Two longer leaves in profile. The other two form the shorter axial point
    # in the official broadside and separate into a second pair at three quarters.
    cup = m.bone("crown_socket", "glaive_root", (-17.7, 0, 0))
    cup.box("spline", SLATE, (-18.2, 0, 0), (4.1, 1.17, 1.17), (45, 0, 0))
    cup.box("ferrule", BLUE, (-17.43, 0, 0), (.98, 1.54, 1.54), (45, 0, 0))
    cup.box("lip", WHITE, (-17.05, 0, 0), (.36, 1.69, 1.69), (45, 0, 0))
    cup.box("throat", ICE, (-19.86, 0, 0), (2.94, .91, .91), (45, 0, 0))
    for k, side in enumerate(("upper", "near", "lower", "far")):
        p = m.bone("tine_"+side, "crown_socket", (-18, 0, 0)).turn((90*k, 0, 0))
        # Oak-leaf shaped socket, with a window between the two arched ribs.
        p.rib("root", SILVER, (-16.46,.46,0), (-18.47,.93,0), .54, .91, 16)
        p.rib("calyx", BLUE, (-17.88,.75,0), (-20.75,1.27,0), .62, .81, -18)
        p.rib("split", ICE, (-18.65,1,0), (-20.25,1.56,0), .38, .52, 14)
        p.rib("barb", WHITE, (-19.95,1.46,0), (-21.5,1.63,0), .30, .34, 24)
        p.rib("tracery", SILVER, (-18.75,.51,.48), (-21.46,1.47,.49), .33, .32, -12)
        p.rib("claw", SILVER, (-20.05,1.08,0), (-22.31,1.79,0), .62, .74, 28)
        p.rib("heel", ICE, (-20.82,1.17,0), (-22.75,1.47,0), .37, .5, 11)
        p.rib("brace", BLUE, (-22.42,1.7,0), (-23.09,.91,0), .39, .59, -17)
        p.rib("fang", WHITE, (-22.24,1.62,0), (-22.75,1.13,0), .30, .64, 16)
        if k % 2 == 0:
            p.rib("palm", BLUE, (-21.76,1.58,0), (-24.47,2.17,0), .74, .89, -20)
            p.rib("keel", ICE, (-22.38,1.81,0), (-25.73,2.39,0), .82, .91, 34)
            p.rib("ridge", WHITE, (-21.87,2.00,.05), (-25.68,2.82,.05), .33, .53, 15)
            p.rib("blade", SILVER, (-24.92,2.37,0), (-28.26,2.48,0), .68, .83, 23)
            p.rib("crest", WHITE, (-25.56,2.82,0), (-28.54,2.71,0), .32, .51, 12)
            p.rib("foible", ICE, (-27.7,2.41,0), (-29.78,2.26,0), .49, .61, 31)
            p.rib("chisel", WHITE, (-27.96,2.75,0), (-31.404967,2.01,0), .30, .32, 9)
            p.rib("knife", ICE, (-29.29,2.17,0), (-30.85,2.07,0), .31,.41, 24)
            p.rib("finial", SILVER, (-19.2,1.03,0), (-18.06,1.66,0), .38,.5,-24)
            p.rib("scroll", ICE, (-18.17,1.61,0), (-17.36,1.47,0), .31,.38,17)
            for s in (-1, 1):
                p.rib("fillet", SILVER, (-20.53,1.32,s*.31), (-23.79,2.14,s*.46), .3,.34, s*28)
                p.rib("flame", WHITE, (-23.41,2.06,s*.42), (-26.6,2.46,s*.35), .31,.31, s*20)
                p.rib("facet", ICE, (-25.94,2.23,s*.34), (-28.8,2.34,s*.22), .32,.3, s*30)
        else:
            p.rib("palm", BLUE, (-21.85,1.58,0), (-24.72,2.21,0), .55, .43, 8)
            p.rib("blade", ICE, (-23.07,1.99,0), (-26.34,2.31,0), .6, .36, 8)
            p.rib("crest", SILVER, (-21.85,1.91,0), (-25.58,2.66,0), .33,.32,-10)
            p.rib("edge", WHITE, (-25.32,2.65,0), (-27.3,2.53,0), .33, .32, 8)
            p.rib("foible", SILVER, (-26,2.23,0), (-28.44,2.12,0), .46, .34, 8)
            p.rib("chisel", WHITE, (-26.97,2.55,0), (-29.56,1.89,0), .32, .32, 27)
    jewel = m.bone("heart_crystal", "crown_socket", (-21,0,0))
    jewel.box("heart", LILAC, (-23.9,0,0), (3.36, 1.46, 1.46), (45,0,0))
    jewel.box("point", LILAC, (-26.35,0,0), (2.49, .86, .86), (45,0,0))
    jewel.box("lance", WHITE, (-27.96,0,0), (2.26, .34, .34), (45,0,0))
    jewel.box("stem", BLUE, (-21.52,0,0), (2.56, 1.02, 1.02), (45,0,0))
    for k in range(4):
        j = jewel.turn((18+k*90,0,0))
        j.rib("seat", BLUE, (-20.94,.32,0), (-23.41,.81,0), .38, .91,
              facets={"south":ICE})
        j.rib("pavilion", LILAC, (-22.26,.50,0), (-24.86,.91,0), .48, 1.03,
              facets={"south":ICE})
        j.rib("spire", LILAC, (-24.68,.91,0), (-27.48,.37,0), .44, .83,
              facets={"south":ICE})
        j.rib("point", ICE, (-27.12,.43,0), (-28.74,.11,0), .31, .42)
        j.rib("glint", LILAC, (-24.71,.84,.43), (-26.87,.35,.36), .35, .39, 32,
              facets={"south":WHITE})


def haft(m):
    pole = m.bone("straight_shaft", "glaive_root", ZERO)
    # One uninterrupted centre spar runs from the crown seat into the tail.
    pole.box("spar", SLATE, (0,0,0), (37.8,.67,.67), (45,0,0))
    pole.box("handle", SILVER, (-5.85,0,0), (13.85,.78,.78), (45,0,0))
    pole.box("wrap", WHITE, (-5.77,0,0), (13.1,.8,.8))
    pole.box("reed", ICE, (8.65,0,0), (14.94,.83,.83), (45,0,0))
    pole.box("neck", BLUE, (-14.71,0,0), (4.55,1.04,1.04), (45,0,0))
    for s in (-1,1):
        for x in (-11.16,-10.16,-9.16,-6.53,-5.53,-4.53,-1.9,-.9,.1):
            pole.rib("binding", SILVER, (x-.23,-.36,s*.314), (x+.23,.36,s*.314),
                     .32,.30, -12*s, .06)
    for x, size, width, mat in [(-16.17,1.44,.42,SLATE),(-15.68,1.28,.39,SILVER),
                                (-12.68,1.05,.44,SLATE),(-12.32,.96,.32,ICE),
                                (.58,.95,.33,SLATE),(1.72,1.87,.47,SLATE),
                                (1.98,1.7,.45,WHITE),(7.56,1.05,.39,BLUE)]:
        pole.box("ring", mat, (x,0,0), (width,size,size), (45,0,0))
    for k in range(4):
        p = pole.turn((90*k,0,0))
        p.rib("neck_leaf", SILVER, (-16.63,.63,0), (-13.23,.54,0), .35,.73, 27)
        p.rib("neck_inlay", ICE, (-15.41,.76,0), (-12.35,.43,0), .31,.34, -17)
        p.rib("lobes", SILVER, (-1.63,.35,0), (1.24,.83,0), .37,.48, 11)
        p.rib("shoulder", SILVER, (.55,.47,0), (1.78,1.07,0), .62,.94, 24)
        p.rib("bell", ICE, (1.86,.98,0), (4.37,.54,0), .56,.82, 26)
        p.rib("flute", WHITE, (2.11,1.21,0), (5.18,.53,0), .33,.39, 23)
        p.rib("rib", SILVER, (3.31,.68,0), (7.54,.49,0), .34,.48, -13)
        p.rib("ice_flute", ICE if k%2 == 0 else SILVER, (7.54,.46,0), (15.92,.33,0),
              .35,.42, 17, facets={"north":BLUE})
    spur = m.bone("frost_trigger", "glaive_root", (-13.56,-.56,0))
    spur.box("seat", SLATE, (-13.54,-.52,0), (1.26,.73,1.06), (0,0,-8))
    spur.rib("heel", SILVER, (-13.21,-.62,0), (-13.84,-1.32,0), .58,.67, 22)
    spur.rib("crook", BLUE, (-13.71,-1.32,0), (-14.64,-1.6,0), .46,.46, 23)
    spur.rib("sweep", ICE, (-14.4,-1.57,0), (-16.03,-1.77,0), .35,.43, -14)
    spur.rib("spur", LILAC, (-15.84,-1.72,0), (-16.97,-2.19,0), .31,.32, 17)
    for s in (-1,1):
        spur.box("stud", ICE, (-13.64,-.79,s*.47), (.52,.52,.31), (0,0,45))
        spur.rib("guard", WHITE, (-13.78,-1.14,s*.18), (-15.37,-1.59,s*.13), .3,.3,10)


def tail(m):
    t = m.bone("icicle_fork", "glaive_root", (15.,0,0))
    t.box("socket", BLUE, (15.6,0,0), (3.12,.84,.84), (45,0,0))
    t.box("root", SLATE, (17.95,0,0), (3.6,.69,.69), (45,0,0))
    for s in (-1,1):
        # Unequal outer quillons flanking the long dark needle in the render.
        p = t.turn((0 if s == 1 else 180,0,0))
        end = 23.71 if s == 1 else 21.96
        p.rib("spine", BLUE, (13.5,.36,0), (17.46,.55,0), .39,.68, 27)
        p.rib("shoulder", SLATE, (16.65,.4,0), (19.13,.93,0), .43,.59, -26)
        p.rib("hook", BLUE, (17.28,.56,0), (end-2.64,1.3,0), .45,.49, 35)
        p.rib("icicle", ICE, (end-2.87,1.27,0), (end-1.11,1.36,0), .44,.48, 12)
        p.rib("fang", SILVER, (end-1.7,1.35,0), (end,1.25,0), .30,.31, -15)
        p.rib("barb", ICE, (18.05,.65,0), (end-2.42,1.51,0), .3,.32, 11)
        for z in (-1,1):
            p.rib("vein", SILVER, (14.41,.28,z*.32), (17.88,.64,z*.19), .33,.3, 23*z)
            p.rib("facet", BLUE, (17.52,.51,z*.17), (end-2.51,1.32,z*.12), .32,.32, -14*z)
    n = m.bone("mark_nozzle", "icicle_fork", (18.5,0,0))
    n.box("lancet", SLATE, (22.76,0,0), (8.97,.58,.58), (45,0,0))
    # Recessed square muzzle with two extended cutting lips. It stays
    # open along X and the two lips line up in the official projection.
    for s in (-1,1):
        n.box("muzzle", BLUE, (27.26,.286*s,0), (1.38,.3,.84),
              facets={"east":SILVER,"down" if s>0 else "up":SLATE})
        n.box("channel", SLATE, (27.25,0,.30*s), (1.45,.35,.3), facets={"east":ICE})
        n.box("apex", BLUE, (29.59,0,.28*s), (3.82,.30,.30),
              facets={"up":ICE,"down":BLUE,"east":SILVER})
    for k in range(4):
        p = n.turn((90*k,0,0))
        p.rib("lip", BLUE, (18.39,.34,0), (19.62,.42,0), .33,.42, 12)
        p.rib("bevel", BLUE if k%2 else SLATE, (19.41,.34,0), (24.89,.21,0),
              .34,.32, 6, facets={"south":ICE})
        p.rib("edge", ICE if k==0 else BLUE, (23.26,.27,0), (26.85,.23,0), .30,.3, 15)


# The perched angles live in the cube transforms so Edit mode shows the landing
# pose. Flight simply unrolls each wing around its own thoracic attachment.
WINGS = {"wing_fl": (-1, 58), "wing_fr": (1, 58),
         "wing_hl": (-1, 46), "wing_hr": (1, 46)}


def wings(m):
    for bone, (s, angle) in WINGS.items():
        front = bone.startswith("wing_f")
        pivot = (.48*s, .54 if front else -.65, .18 if front else -.05)
        w = m.bone(bone, "kinsect_root", pivot, PERCH).turn((0,-s*angle,0), pivot)

        def vane(label, mat, a, b, width, depth, roll=0):
            w.rib(label, mat, (s*a[0], *a[1:]), (s*b[0], *b[1:]),
                  width, depth, s*roll, .10,
                  facets={"north": BLUE} if mat==SLATE else None)

        if front:
            # A continuous dark scalloped margin carries two nested fans.
            vane("base", SLATE, (.47,.28,0), (3.5,.62,.01), 2.03,.37, 4)
            vane("arch", SLATE, (2.9,.45,.02), (5.44,1.28,.08), 2.15,.38, -3)
            vane("hook", SLATE, (4.86,.88,.06), (6.6,2.37,.22), 1.73,.39, -6)
            vane("tip", SLATE, (6.18,1.99,.22), (7.32,3.39,.36), .81,.41, 12)
            vane("costa", SILVER, (.46,.87,.1), (3.68,1.97,.14), .47,.56, 18)
            vane("sweep", BLUE, (3.49,1.95,.12), (6.63,3.1,.26), .53,.53, 15)
            vane("apex", ICE, (6.18,2.93,.32), (7.49,3.64,.42), .43,.39, 14)
            # Long inner rays give way to much shorter porcelain coverts.
            for i, (x, y, width) in enumerate(((4.19,2.05,.52),(3.68,1.37,.58),
                                               (3.06,.65,.59),(2.54,.11,.61),(1.79,-.42,.59))):
                vane("plume", WHITE if i in (0,2,4) else SILVER,
                     (.53,.71-.21*i,.28), (x,y,.27+.025*i), width,.42, 12-6*i)
            vane("shoulder", SILVER, (.55,.43,.38), (1.27,1.25,.46), .47,.45, 17)
            # Distal row follows the trailing edge, turning around the tip.
            cells = ((1.05,-.51,1.36,-1.25,.61), (1.82,-.43,2.1,-1.13,.63),
                     (2.54,-.13,2.96,-.81,.69), (3.20,.24,3.77,-.51,.68),
                     (3.84,.73,4.53,-.02,.68), (4.39,1.26,5.25,.49,.65),
                     (4.87,1.83,5.94,1.21,.68), (5.33,2.36,6.61,2.04,.64))
            for i, (x,y,ex,ey,width) in enumerate(cells):
                z = .24 + .029*i
                vane("scallop", BLUE, (x-.15,y,.02+.021*i),
                     (ex+.12,ey-.22,.04+.021*i),width+.16,.42, 5)
                vane("frost", ICE, (x,y,z), (ex,ey,z+.02),width,.39, -16 if i<6 else 18)
            vane("eye", LILAC, (6.44,2.64,.47), (6.97,2.97,.51), .48,.33, 18)
            vane("tip_inlay", ICE, (5.58,1.26,-.18), (6.89,2.83,-.03), .57,.34, 16)
            vane("underwing", SILVER, (.53,.65,-.14), (4.35,2.1,-.15), .61,.39, -18)
            vane("underwing", WHITE, (.62,.47,-.14), (3.85,.82,-.17), .64,.35, -15)
            vane("underwing", SILVER, (.69,.11,-.15), (2.92,-.39,-.14), .53,.34, -20)
            vane("underspot", LILAC, (4.13,.47,-.14), (5.03,.92,-.14), .62,.32, 17)
        else:
            vane("fan", SLATE, (.51,-.84,-.13), (3.33,-1.79,-.29), 2.04,.37, 9)
            vane("scallop", SLATE, (2.69,-1.31,-.28), (4.89,-2.16,-.43), 1.52,.39,-12)
            vane("fringe", BLUE, (.93,-1.33,-.28), (2.01,-3.45,-.42), .85,.43,12)
            vane("tail", SLATE, (1.19,-2.19,-.34), (1.24,-4.94,-.61), .4,.33,8)
            vane("tail_tip", ICE, (1.24,-4.22,-.39), (1.67,-5.7,-.66), .32,.32, 16)
            vane("barb", BLUE, (1.21,-3.91,-.56), (.93,-5.13,-.53), .32,.34, 6)
            for i, (x,y,ex,ey) in enumerate(((.9,-1.04,1.85,-3.29),(1.61,-.99,2.86,-2.86),
                                           (2.24,-1.02,3.84,-2.63),(2.98,-.82,4.55,-2.38),
                                           (3.64,-.7,5.59,-1.96))):
                vane("ray", ICE if i<3 else BLUE, (x,y,.03), (ex,ey,-.15), .61,.4, 16)
                vane("rim", BLUE if i<3 else SLATE, (ex-.37,ey+.45,-.23),
                     (ex+.19,ey-.24,-.36), .71,.34, -14)
            vane("underwing", ICE, (1.43,-1.17,-.46), (2.31,-2.89,-.56), .53,.34, 14)
            vane("underwing", SILVER, (2.32,-1.12,-.51), (3.99,-2.38,-.59), .49,.36, 5)
            vane("glint", LILAC, (4.65,-1.83,-.02), (5.24,-2.13,-.08), .4,.32, 16)
            vane("edge", ICE, (4.13,-1.02,-.05), (5.48,-1.81,-.25), .32,.33,18)


def butterfly(m):
    m.bone("kinsect_root", None, ZERO, PERCH)
    b = m.bone("thorax", "kinsect_root", ZERO, PERCH)
    b.box("breast", SLATE, (0,.04,0), (1.12,2.12,1.08), (0,45,0))
    b.box("mantle", SILVER, (0,.52,.21), (1.19,1.48,1.06), (9,45,0))
    b.box("gorget", BLUE, (0,.04,.61), (.88,1.13,.5), (9,0,45))
    b.box("dew", LILAC, (0,.22,.88), (.52,.61,.32), (6,0,45))
    head = m.bone("head", "thorax", (0,1.15,0), PERCH)
    head.box("mask", SILVER, (0,1.65,.18), (1.31,1.05,1.15), (18,0,0))
    head.box("crest", WHITE, (0,1.54,.71), (1.01,1.01,.52), (17,0,45))
    head.box("brow", ICE, (0,2.01,.62), (.63,.63,.41), (9,0,45))
    for s in (-1,1):
        head.box("socket", SLATE, (s*.63,1.76,.29), (.58,.82,.91), (16,20*s,17*s))
        head.box("eye", ICE, (s*.74,1.87,.61), (.45,.58,.58), (26,18*s,24*s))
        b.rib("ruff", WHITE, (s*.38,.78,.36), (s*1.08,1.42,.22), .53,.61, 24)
        b.rib("pauldron", SILVER, (s*.56,.98,.19), (s*1.39,1.08,-.08), .45,.66, 21)
        b.rib("collar", WHITE, (s*.61,.77,.57), (s*.13,-.29,.62), .34,.38, 24)
        feeler = m.bone("antenna_"+("l" if s<0 else "r"), "head", (s*.27,2,.34), PERCH)
        feeler.rib("scape", SLATE, (s*.25,2.03,.28), (s*.58,2.85,.44), .32,.34)
        feeler.rib("club", SILVER, (s*.56,2.73,.43), (s*.88,3.48,.76), .33,.34,18)
        feeler.box("snowdrop", ICE, (s*.85,3.47,.76), (.44,.56,.48), (25,0,18*s))
        head.box("pupil", SLATE, (s*.72,1.9,.85), (.30,.31,.30), (23,s*22,15*s))
    a = m.bone("abdomen", "thorax", (0,-.85,0), PERCH)
    a.rib("spine", BLUE, (0,-.66,0), (0,-4.91,-.14), .53,.54,45)
    for i, (y,width,mat) in enumerate(((-1.1,.95,BLUE),(-1.76,.81,SILVER),
                                       (-2.43,.68,BLUE),(-3.14,.59,ICE),(-3.86,.51,BLUE))):
        a.box("scute", mat, (0,y,-.036*i), (width,.56,width), (9,45,0))
    a.box("terminal", SLATE, (0,-4.55,-.14), (.57,.49,.57), (9,45,0))
    a.rib("lancet", SILVER, (0,-.45,.53), (0,-1.59,.42), .43,.41, 30)
    for s in (-1,1):
        a.rib("cerci", LILAC, (s*.11,-4.38,-.12),(s*.52,-5.61,-.29), .32,.36, 12)
        legs = m.bone("tarsi_"+("l" if s<0 else "r"), "thorax", (s*.36,0,-.3), PERCH)
        for y,dy in ((.72,.76),(.06,.05),(-.63,-.72)):
            legs.rib("femur", SLATE, (s*.34,y,-.23),(s*1.11,y+dy*.41,-.56), .33,.33, 19)
            legs.rib("tibia", BLUE, (s*1.08,y+dy*.4,-.55),(s*.89,y+dy,-1.12), .3,.32,10)
            legs.rib("claw", SILVER, (s*.92,y+dy,-1.1),(s*.58,y+dy,-1.21), .3,.31)
    wings(m)


def cuff(m):
    c = m.bone("left_wrist_cuff", None, ZERO, WRIST)
    # Hollow bracer. Its axis follows the left forearm, independent of the bug.
    for k in range(8):
        p = c.turn((0,k*45,0))
        p.box("band", SLATE, (0,0,2.27), (1.94,3.09,.42))
        for end in (-1,1):
            p.box("welt", SILVER, (0,end*1.46,2.33), (2.03,.38,.57))
        if k:
            p.box("panel", BLUE if k%2 else SILVER, (0,0,2.4), (1.81,2.38,.32))
    for s in (-1,1):
        p = c.turn((0,s*45,0))
        for end in (-1,1):
            p.rib("filigree", ICE, (-.92*s,end*1.36,2.53), (.34*s,0,2.59), .4,.31, 15)
            p.rib("feather", WHITE, (.12*s,end*.23,2.59), (1.05*s,end*1.05,2.57), .32,.31, -18)
        p.box("seal", SILVER, (.3*s,0,2.67), (.72,.72,.36), (0,0,45))
        p.box("intaglio", LILAC, (.30*s,0,2.86), (.43,.43,.32), (0,0,45))
    c.box("roost", ICE, (0,0,2.49), (1.72,3.14,.36))
    c.box("saddle", BLUE, (0,0,2.63), (1.04,2.69,.38))


def poses(m):
    m.pose("drawn_perched", {"glaive_root": dict(rotation=ZERO),
                             "kinsect_root": dict(position=ZERO)})
    m.pose("sheathed_idle", {"glaive_root": dict(rotation=(0,0,TURN), position=(0,0,4.2)),
                             "kinsect_root": dict(position=(-2.5,3.65,0)),
                             "left_wrist_cuff": dict(position=(-2.5,3.65,0))})
    flight = {"kinsect_root": dict(position=(11,15,6), rotation=(0,-PERCH_YAW,0))}
    for name, (s, angle) in WINGS.items():
        flight[name] = dict(rotation=(0,s*angle,0))
    m.pose("flight_spread", flight)


GLAIVE = ("glaive_root",)
BUG = ("kinsect_root",)
BRACER = ("left_wrist_cuff",)
PERCHED = BUG + BRACER
ALL = GLAIVE + PERCHED


def pose_geometry(scene, roots, clip):
    """Collect the requested top-level branches, retaining their animated pivots."""
    tree = scene.bb["outliner"]
    scene.bb["outliner"] = [n for n in tree if scene.groups[n["uuid"]]["name"] in roots]
    try:
        return scene.collect_quads(clip)
    finally:
        scene.bb["outliner"] = tree


def measure(scene):
    cubes = scene.bb["elements"]
    assert len(scene.elements) == len(cubes) and 300 <= len(cubes) <= 430
    shortest = min(min(np.subtract(c["to"], c["from"])) for c in cubes)
    assert shortest >= .30 - 1e-6
    print(f"{len(cubes)} cubes, {len(scene.groups)} bones, smallest edge {shortest:.2f} BB")
    for roots, clip in [(GLAIVE,"drawn_perched"), (BUG,"drawn_perched"), (BUG,"flight_spread"),
                        (BRACER,"drawn_perched"), (ALL,"drawn_perched")]:
        _, pts = pose_geometry(scene, roots, clip)
        print(roots, clip, len(pts)//8, "cubes, XYZ in BB", xyz(np.ptp(pts,axis=0)))

    # Undo just the single root transform on every exported weapon corner.
    # A hinge, even one hidden by the grip, would fail this comparison.
    _, rest = pose_geometry(scene, GLAIVE, None)
    span = np.ptp(rest[:,0])
    assert 60 <= span <= 64
    # Look down the line of the centred fittings. Off-axis tines and the
    # projecting trigger are deliberately excluded from this angle.
    centers = rest.reshape(-1,8,3).mean(1)
    stations = np.flatnonzero(np.linalg.norm((centers-AXIS)[:,1:],axis=1) < 1e-5)
    ordered = stations[np.argsort(centers[stations,0])]
    probes = ordered[[0, len(ordered)//2, -1]]
    for clip, tracks in scene.clips.items():
        _, points = pose_geometry(scene, GLAIVE, clip)
        root = tracks.get("glaive_root", {})
        rot = ROT(*preview.eval_channel(root.get("rotation"), 0, ZERO))
        pos = preview.eval_channel(root.get("position"), 0, ZERO)
        local = (points - AXIS - pos) @ rot + AXIS
        assert np.allclose(local, rest, atol=1e-7, rtol=0)
        a, b, c = points.reshape(-1,8,3).mean(1)[probes]
        u, v = b-a, c-b
        bend = math.degrees(math.atan2(np.linalg.norm(np.cross(u,v)), u@v))
        travel = abs(np.ptp(local[:,0])-span)
        assert bend < 1e-6 and travel < 1e-6
        print(f"{clip}: bend {bend:.1f} deg, telescoping {travel:.1f} BB")
    return span


# The guide behind the carry study is sheet artwork only.
BG = (14, 25, 43)
SOFT = (20, 35, 56)
LINE = (52, 75, 97)
INK = (234, 243, 252)
MUTED = (157, 180, 202)
CYAN = (133, 220, 250)


def font(size, kind):
    apple = Path("/System/Library/Fonts")
    options = {"title": ("Supplemental/Georgia.ttf", 0, "DejaVuSerif.ttf"),
               "sans": ("Avenir Next.ttc", 2, "DejaVuSans-Bold.ttf"),
               "mono": ("Menlo.ttc", 0, "DejaVuSansMono.ttf")}
    face, index, fallback = options[kind]
    if (apple / face).is_file():
        return ImageFont.truetype(str(apple / face), size, index=index)
    try:
        return ImageFont.truetype(fallback, size)
    except OSError:
        return ImageFont.load_default(size=size)


def carry_guide(image, pts, margin):
    w,h = image.size
    lo, hi = pts[:,:2].min(0), pts[:,:2].max(0)
    cx, cy = (lo+hi)/2
    scale = min(w/(hi[0]-lo[0]), h/(hi[1]-lo[1]))/margin
    guide = Image.new("RGB", image.size, BG)
    g = ImageDraw.Draw(guide)

    def at(x,y):
        return (round(w*.5+(x-cx)*scale), round(h*.5-(y-cy)*scale))

    for x, y, dx, dy in [(-4,32,8,8), (-4,24,8,12), (-8,24,4,12), (4,24,4,12),
                         (-4,12,4,12), (0,12,4,12)]:
        g.rectangle((at(x,y), at(x+dx,y-dy)), fill=(24,41,62), outline=(61,83,107), width=3)
    mask = np.any(np.asarray(image) != BG, axis=2)
    guide.paste(image, mask=Image.fromarray(mask))
    return guide


def render_sheet(scene, span):
    canvas = Image.new("RGB", (3200,2600), BG)
    draw = ImageDraw.Draw(canvas)
    cache = {}

    def text(x, y, label, size=27, color=INK, kind="sans", anchor="lm"):
        draw.text((x,y), label, font=font(size,kind), fill=color, anchor=anchor)

    def rule(x,y,x2,y2,color=LINE):
        draw.line((x,y,x2,y2), fill=color, width=2)

    def label(x,y,no,title):
        text(x,y,no,24,CYAN,"mono")
        text(x+61,y,title,29)

    def photo(rect, roots=GLAIVE, view="south", clip="drawn_perched", margin=1.025,
              extent=None, bg=BG, guide=False):
        x,y,w,h = rect
        if (roots,clip) not in cache:
            cache[roots,clip] = pose_geometry(scene,roots,clip)
        faces, pts = cache[roots,clip]
        # Frame details using just the requested longitudinal interval. Keep
        # all the actual faces so the shaft continues to the crop boundary.
        focus = None
        if extent:
            a,b = extent
            focus = pts[(pts[:,0]>=a) & (pts[:,0]<=b)]
        shot = dict(view=view, ortho=True, res=[w*2,h*2], margin=margin)
        image = preview.rasterize_scene(scene, faces, pts, shot, bg_rgb=bg, fixed_pts=focus)
        if guide:
            image = carry_guide(image, pts, margin)
        canvas.paste(image.resize((w,h), Image.Resampling.LANCZOS), (x,y))

    # Nameplate and actual six swatches embedded in the project.
    text(71,83,"Wise Fylos",79,INK,"title")
    text(539,88,"/  ICESCEPTER",33,CYAN,"mono")
    text(1020,87,"33    VELKHANA    /    INSECT GLAIVE   +   FROST BUTTERFLY",28,MUTED,"mono")
    text(2455,87,"W1   /   FLAT PALETTE",26,INK,"mono")
    for i, swatch in enumerate(COLORS):
        x = 2860+i*46
        draw.polygon([(x,87),(x+19,68),(x+38,87),(x+19,106)], fill=swatch)
    rule(72,152,3128,152)
    rule(2160,190,2160,2510)

    label(72,204,"01","Drawn   /   +Z")
    text(2114,204,f"{span:.2f} BB   ·   CONTINUOUS SHAFT",24,MUTED,"mono","rm")
    photo((55,248,2078,510), ALL, margin=1.017)
    text(92,555,"FROST BUTTERFLY",25,CYAN,"mono")
    text(92,601,"Left wrist perch",29,INK)
    rule(356,599,546,599)
    rule(546,599,644,501)
    draw.ellipse((640,497,648,505),fill=CYAN)
    draw.rectangle((1185,468,2115,752), fill=SOFT)
    photo((1185,525,927,219), view=[1.18,.23,1], extent=(14.27,32), margin=1.12,bg=SOFT)
    label(1207,505,"02","Forked icicle   /   Mark nozzle")
    rule(72,790,2114,790)
    label(72,838,"03","Four-pronged crown   /   Crystal core")
    photo((56,875,2058,710), view=[-.53,.49,1], extent=(-32,-12.18), margin=1.045)
    text(1552,1467,"FROST TRIGGER",23,MUTED,"mono","mm")
    rule(1552,1429,1552,1326)
    draw.ellipse((1548,1322,1556,1330),fill=CYAN)
    photo((1814,1287,297,257), view="west", margin=1.04)
    text(1963,1578,"AXIAL  /  −X",22,MUTED,"mono","mm")
    rule(72,1620,2114,1620)
    label(72,1667,"04","Rear   /   −Z")
    photo((56,1700,2072,205), view="north", margin=1.02)
    rule(72,1938,2114,1938)
    label(72,1981,"05","Edge   /   +Y")
    photo((56,2019,2072,198), view=[0,1,0], margin=1.02)
    rule(72,2243,2114,2243)
    label(72,2284,"06","Front three-quarter")
    label(1135,2284,"07","Rear three-quarter")
    photo((62,2315,977,191), view=[-.92,.29,1], margin=1.027)
    photo((1110,2315,1004,191), view=[-.89,.29,-1], margin=1.027)

    label(2208,204,"08","Sheathed   /   Diagonal back carry")
    photo((2203,253,929,1041), ALL, clip="sheathed_idle", guide=True)
    text(3115,294,"32 BB",24,MUTED,"mono","rm")
    text(3115,331,"SCALE GUIDE",23,MUTED,"mono","rm")
    text(2212,1205,f"{abs(TURN)}°   ROOT ROTATION",24,CYAN,"mono")
    text(2212,1250,"0.0°   BEND",24,MUTED,"mono")
    text(2212,1291,"0.0 BB   TELESCOPING",24,MUTED,"mono")
    rule(2208,1331,3128,1331)
    label(2208,1378,"09","Perched   /   Left wrist cuff")
    photo((2200,1427,939,475), PERCHED, view=[.2,.53,1])
    rule(2208,1941,3128,1941)
    label(2208,1983,"10","Flight   /   Four wings spread")
    photo((2200,2032,939,479), BUG, view=[0,.19,1], clip="flight_spread")
    rule(72,2541,3128,2541)
    text(72,2572,"MHWI    /    VELKHANA     +     WISE FYLOS",22,MUTED,"mono")
    text(3128,2572,f"{len(scene.elements)} CUBES     /     0 MESHES     /     "
         f"{len(scene.groups)} BONES",22,CYAN,"mono","rm")
    canvas.save(SHEET)


def main():
    model = Model()
    model.bone("glaive_root", None, ZERO)
    crown(model)
    haft(model)
    tail(model)
    butterfly(model)
    cuff(model)
    poses(model)
    MODEL.parent.mkdir(exist_ok=True)
    SHEET.parent.mkdir(exist_ok=True)
    MODEL.write_text(json.dumps(model.bb, ensure_ascii=False, separators=(",",":")), encoding="utf-8")
    scene = preview.BBScene(MODEL)
    span = measure(scene)
    render_sheet(scene, span)
    print(MODEL, SHEET, sep="\n")


if __name__ == "__main__":
    main()
