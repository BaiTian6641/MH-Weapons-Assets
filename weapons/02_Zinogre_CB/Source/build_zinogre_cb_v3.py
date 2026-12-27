#!/usr/bin/env python3
"""Despot's Thundergale | Wave 3, clay and finished releases.

python3 Source/build_zinogre_cb_v3.py --stage w1
python3 Source/build_zinogre_cb_v3.py --stage w2
W1 uses the archived V2.1 bearing geometry. W2 reads the approved clay file
without rebuilding it. Requires NumPy and Pillow. All dimensions are in BB.
"""
import argparse
import base64
import io
import json
import math
import os
import sys
from copy import copy
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
V2 = ROOT / "Source/v21_rear.json"
MODEL = ROOT / "Model/Zinogre_CB_W1.bbmodel"
SHEET = ROOT / "Preview/w1_clay_sheet.png"
sys.path.insert(0, str(ROOT / "_inputs"))
try:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    python = Path.home()/".cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3"
    if python.is_file() and not python.samefile(sys.executable):
        os.execv(str(python), [str(python), "-B", *sys.argv])
    raise
import preview_bbmodel_fast as bb

JADE, HORN, MANE, IRON, CLOTH, PHIAL = range(6)
COLORS = ("#1d6f7a", "#b8762c", "#e6ecee", "#2d333b", "#5a1a28", "#45c7d8")
ZERO = (0, 0, 0)
HAND = np.array([-17.8, 19.0, 0.])
HUB = (0, 18.375, 2.25)
SIDES = ((-1, "left"), (1, "right"))
SLIDE = 3.825
LOCK = -2.30
WEB_END = 20.74


def uid(name):
    return str(uuid5(NAMESPACE_URL, "tass/zinogre/v3/" + name))


def xyz(a):
    return np.round(a, 7).tolist()


def palette():
    tile = Image.new("RGB", (24, 16))
    for i, color in enumerate(COLORS):
        u, v = i % 3 * 8, i // 3 * 8
        tile.paste(color, (u, v, u+8, v+8))
    buf = io.BytesIO()
    tile.save(buf, "PNG")
    return dict(name="Thundergale_clay.png", id="0", uuid=uid("clay"), internal=True,
                path="", visible=True, render_mode="default", file_format="png",
                width=24, height=16, uv_width=24, uv_height=16,
                source="data:image/png;base64," + base64.b64encode(buf.getvalue()).decode())


class Sculpture:
    def __init__(self):
        self.groups, self.elements = [], []
        self.nodes = {None: []}

    def bone(self, name, parent=None, pivot=ZERO, angles=ZERO):
        self.groups.append(dict(name=name, uuid=uid(name), origin=xyz(pivot),
                                rotation=list(angles), isOpen=False))
        self.nodes[name] = []
        self.nodes[parent].append(dict(uuid=uid(name), children=self.nodes[name]))
        return name

    def block(self, parent, name, color, center, size, angles=ZERO):
        c = np.asarray(center)
        half = np.asarray(size)/2
        u, v = color % 3 * 8, color // 3 * 8
        faces = {side: dict(texture=0, uv=[u+1, v+1, u+7, v+7]) for side in bb.FACES}
        cube = dict(type="cube", name=name, uuid=uid(name), origin=xyz(c), rotation=xyz(angles),
                    faces=faces, box_uv=False, autouv=0)
        cube["from"], cube["to"] = xyz(c-half), xyz(c+half)
        self.elements.append(cube)
        self.nodes[parent].append(cube["uuid"])

    def save(self):
        model = dict(meta=dict(format_version="5.0", model_format="free", box_uv=False),
                     name="Despot's Thundergale | W1", model_identifier="zinogre_cb_w1",
                     resolution=dict(width=24, height=16), elements=self.elements,
                     groups=self.groups, outliner=self.nodes[None], textures=[palette()],
                     texture_groups=[], animations=[])
        MODEL.write_text(json.dumps(model, ensure_ascii=False, separators=(",", ":"))+"\n")


class Carver:
    """Draw in the upright SnS elevation. The shield's heel is at y=0.
    In the V2 bearing frame the muzzle is up and the fork enters from below.
    """
    def __init__(self, model, parent, sign=1, sword=False):
        self.model, self.parent, self.sign = model, parent, sign
        self.offset = HAND if sword else np.array([0., 30.375, 0.])
        self.flip = 1 if sword else -1

    def box(self, name, color, center, size, angles=ZERO):
        s, f = self.sign, self.flip
        c = self.offset + np.array(center)*[s*f, f, 1]
        self.model.block(self.parent, self.parent+"_"+name, color, c, size,
                         np.array(angles)*[f, s*f, s])

    def cut(self, name, color, a, b, width, depth, bank=0, root=0., end=0.):
        """Long local Y follows the chord, with the bevel rolled about Y."""
        delta = np.subtract(b, a)
        length = np.linalg.norm(delta)
        dx, dy, dz = delta
        pitch = math.degrees(math.atan2(dz, math.hypot(dx, dy)))
        heading = math.degrees(math.atan2(-dx, dy))
        center = np.add(a, b)/2 + delta*((end-root)/(2*length))
        # Bank before pitching when the two rotations do not commute.
        if bank and pitch:
            r = bb.matrix_zyx(pitch, 0, heading) @ bb.matrix_zyx(0, bank, 0)
            pitch, bank, heading = np.degrees([math.atan2(r[2,1], r[2,2]),
                                              math.asin(-r[2,0]), math.atan2(r[1,0], r[0,0])])
        self.box(name, color, center, (width, length+root+end, depth), (pitch, bank, heading))

    def sweep(self, name, color, points, sections, join=.36):
        """Adjacent chords extend into one another on both sides of a knuckle."""
        for i, (a, b, (width, depth, bank)) in enumerate(zip(points[:-1], points[1:], sections, strict=True)):
            self.cut(f"{name}_{i+1}", color, a, b, width, depth, bank,
                     join if i else 0, join if i+1 < len(sections) else 0)


def rear(m):
    """Carry the actual V2.1 harness, racks and bearings into the new shell.
    Build up thin fittings at their mounts. The pin centres, deployed gaps,
    grip, cuff arch, spacing and five visible phial faces stay on their datums.
    """
    old = json.loads(V2.read_text())
    channel = m.bone("rear_channel", "shield_hub")
    owners = {}
    for g in old["groups"]:
        if g["name"] in ("shield_grip_hinge", "shield_cuff_hinge"):
            angle = -90 if "grip" in g["name"] else 90
            name = m.bone(g["name"], channel, g["origin"], (angle, 0, 0))
            owners[g["uuid"]] = name

    def children(nodes):
        for node in nodes:
            if isinstance(node, dict):
                if node["uuid"] in owners:
                    for part in node["children"]:
                        owners[part] = owners[node["uuid"]]
                children(node["children"])
    children(old["outliner"])

    for e in old["elements"]:
        name = e["name"]
        if not name.startswith(("harness_", "rear_channel_")):
            continue
        lo, hi = np.array(e["from"]), np.array(e["to"])
        color = IRON
        if name.startswith("harness_"):
            left = "_left_" in name
            # Extend the bearing into the pin, keeping the free aperture and
            # the outside edge of each arm unchanged. The cap projects aft.
            if name.endswith(("_lug", "_rivet")):
                if left:
                    lo[0] = hi[0]-.28
                else:
                    hi[0] = lo[0]+.28
            if name.endswith("_stanchion"):
                if left:
                    hi[0] = lo[0]+.28
                else:
                    lo[0] = hi[0]-.28
            if name.endswith("_rivet"):
                lo[2] = hi[2]-.29
            if name.endswith(("_keeper", "_buckle", "_inset", "_stud")):
                if "grip" in name:
                    lo[1] = hi[1]-.29
                else:
                    hi[1] = lo[1]+.29
            if name.endswith("_keeper"):
                lo[0] += .017
                hi[0] -= .017
            if name.endswith(("_buckle", "_stud", "_rivet", "_keeper", "_ferrule")):
                color = HORN
            if name.endswith(("_strap", "_turn", "_arch")):
                color = CLOTH
            if name == "harness_backplate":
                color = JADE
        elif "_socket" in name:
            color, hi[2] = PHIAL, lo[2]+.32
        elif name.endswith("_rim"):
            color, hi[0] = JADE, lo[0]+.30
        elif name.endswith("_latch"):
            color, hi[2] = HORN, lo[2]+.30
            lo[0] += .05
            hi[0] -= .05
        elif name.endswith("_guide"):
            hi[2] = lo[2]+.32
        elif name.endswith("_bevel"):
            # Continue the throat roof through the new fork's longer travel.
            lo[2], hi[2] = 1.235, 1.62
            color = JADE
        elif not name.endswith(("_bed", "_rack", "_cheek")):
            color = JADE
        m.block(owners.get(e["uuid"], channel), name, color, (lo+hi)/2, hi-lo, e["rotation"])

    # Bridge the fork only at either end of the rack. The span between
    # the two saddles is reserved for the folding grip's inner arm.
    for i, y in enumerate((12.02, 21.55)):
        for s, side in SIDES:
            m.block(channel, f"{side}_saddle_{i}", JADE, (s*2.82,y,-.04), (.54,.97,3.24))
        m.block(channel, f"retainer_{i}", IRON, (0,y,-1.42), (5.83,.79,.50))
        m.block(channel, f"catch_{i}", HORN, (0,y,-1.74), (.77,.77,.34), (0,0,45))
    # The web shoulders against the end of this tongue at full insertion.
    m.block(channel, "fork_key", JADE, (0,WEB_END+LOCK+1.64,.50), (.54,3.28,1.93))
    for s, side in SIDES:
        m.block(channel, side+"_liner", JADE, (s*1.7,17.28,1.47), (2.7,11.7,.59))
    m.block(channel, "phial_spine", HORN, (4.49,16.8,.24), (.32,8.60,.39))
    m.block(channel, "seat", JADE, (-4.48,16.8,1.44), (3.08,8.68,.86))


def crescent(m, s, side):
    """Four nested blades. Long deep amber roots carry the edge between teeth."""
    wing = m.bone("wing_"+side, "shield_hub", (-s*6.65,12,2.25))
    c = Carver(m, wing, s)
    c.sweep("socket", IRON, [(2.46,3.57,2.98),(3.85,7,2.83),(4.53,12,2.64),
                              (4.86,15.7,2.79),(5.5,18.9,2.6)],
            [(1.31,1.51,8),(2.34,2.34,13),(2.57,2.61,18),(1.76,1.92,14)])
    c.sweep("heel", HORN, [(2.02,1.22,3.32),(2.56,2.63,3.47),(3.06,3.84,3.55),
                            (4.08,6.24,3.53),(4.43,8.58,3.12)],
            [(.37,.57,6),(.88,1.12,12),(1.56,1.81,17),(1.97,2.04,21)])
    c.sweep("talon", HORN, [(2.87,3.41,3.6),(4.09,5.49,3.7),(4.86,6.45,3.66),
                             (5.34,7.22,3.56),(5.76,8.06,3.36)],
            [(1.41,1.81,14),(1.08,1.33,19),(.66,.92,13),(.35,.55,6)])
    c.sweep("flank", HORN, [(3.47,5.68,3.32),(4.48,8.35,3.34),(5.06,9.99,3.24),
                             (5.96,11.27,3.03),(6.41,12.18,2.75),(6.85,13.47,2.46)],
            [(1.89,2.27,18),(2.24,2.55,18),(1.36,1.77,19),(.81,1.29,14),(.34,.54,6)])
    c.sweep("collar", HORN, [(3.91,9.82,3.25),(4.74,13.14,3.12),(5.34,14.77,3.16),
                              (6.21,16.08,3.11),(6.72,17.39,2.98),(7.03,18.36,2.75),
                              (7.47,19.75,2.25)],
            [(1.88,2.6,14),(2.48,2.88,18),(1.63,2.33,23),(1.18,1.69,18),
             (.73,1.01,14),(.37,.53,9)])
    c.sweep("sickle", HORN, [(4.25,14.05,3.34),(4.45,17.18,3.23),(5.06,19.34,2.99),
                              (6.03,20.98,2.75),(6.86,22.44,2.57),(7.29,23.56,2.4),
                              (7.39,24.99,1.88)],
            [(2.14,2.46,18),(2.35,2.55,15),(1.97,2.16,16),(1.21,1.68,14),
             (.67,.94,9),(.34,.43,6)])
    # The raised facets step forward over the roots of the next course.
    c.sweep("crown_ridge", HORN, [(4.18,15.31,4.19),(4.74,18.84,4.4),
                                  (5.85,20.72,3.96),(6.86,22.44,3.27),(7.36,24.54,2.13)],
            [(1.42,1.42,32),(1.15,1.19,35),(.69,.81,23),(.39,.53,15)])
    c.sweep("shoulder_ridge", HORN, [(3.52,9.36,3.87),(4.54,12.76,4.87),
                                     (5.02,14.68,4.78),(6.04,16.43,4.23),
                                     (6.91,18.01,3.57),(7.43,19.53,2.45)],
            [(1.26,1.4,34),(1.37,1.51,36),(1.07,1.16,37),(.58,.75,26),(.32,.47,14)])
    c.sweep("cheek_ridge", HORN, [(3.38,5.03,3.98),(4.06,7.72,4.88),
                                  (4.76,9.81,4.72),(5.93,11.53,3.99),(6.8,13.31,2.77)],
            [(.84,1.29,27),(1.21,1.49,38),(.89,1.04,31),(.42,.62,16)])
    c.sweep("heel_ridge", HORN, [(2.09,1.68,3.65),(2.92,3.94,4.48),(4.04,5.65,4.9),
                                  (5.14,6.95,4.25),(5.72,7.98,3.55)],
            [(.42,.68,17),(.89,1.03,28),(.65,.86,32),(.32,.53,21)])
    # Heel and cheek keys stay buried in the mask as the wings splay.
    c.cut("root", JADE, (2.15,6.88,2.43),(4.74,13.67,2.82), 2.17, 1.78, 9)
    c.cut("key", IRON, (1.1,11.81,2.58),(4.74,14.31,2.57), 2.03, 1.88, 2)
    c.cut("mantle", JADE, (2.66,10.61,3.36),(4.37,17.87,3.39),1.37,1.34,16)
    c.cut("mantle_seam", IRON, (3.33,12.4,4.41),(4.1,16.25,4.18),.68,.74,18)
    c.cut("mantle_split", PHIAL, (3.56,13.0,4.77),(4.08,15.81,4.57),.32,.32,18)


def carapace(m):
    mask = m.bone("shield_core", "shield_hub", HUB)
    c = Carver(m, mask)
    c.sweep("keel", JADE, [(0,.17,3.4),(0,1.29,3.6),(0,3.62,3.74),
                            (0,6.36,3.79),(0,10.23,3.6),(0,14.15,3.28)],
            [(.52,1.13,0),(1.55,2.07,0),(2.4,3.36,0),(4.25,3.87,0),(5.85,3.64,0)])
    c.box("chin", JADE, (0,.91,3.65),(1.31,1.31,1.47),(0,0,45))
    c.box("nasal", IRON, (0,8.33,5.41),(1.91,5.07,.89))
    c.box("forehead", JADE, (0,13.84,4.6),(3.48,3.48,1.68),(0,0,45))
    for s, side in SIDES:
        cheek = m.bone("jaw_"+side, mask, (-s*2.28,19,4))
        d = Carver(m, cheek, s)
        # Thick, pitched shingle courses narrow down the jaw.
        d.sweep("maxilla", IRON, [(.52,2.21,3.57),(1.69,5.1,3.48),
                                   (2.70,10.76,3.51),(3.23,14.27,3.38)],
                [(1.17,2.35,17),(2.06,3.10,16),(2.44,2.89,23)])
        d.sweep("jowl", JADE, [(.22,.7,4.19),(.79,2.64,4.79),(1.29,4.97,4.98),
                                (1.86,6.34,4.97)], [(.54,1.12,25),(1.46,1.8,29),(.84,1.1,24)])
        d.sweep("jaw", JADE, [(.45,3.14,4.93),(1.53,5.94,5.32),(1.88,7.51,5.38),
                               (2.55,9.27,5.12)], [(1.12,1.32,25),(1.52,1.44,20),(1.1,1.1,25)])
        d.sweep("malar", JADE, [(1.01,6.51,5.46),(2.63,9.82,5.42),
                                 (3.02,11.3,5.11),(3.33,12.38,4.67)],
                [(1.39,1.48,20),(1.54,1.7,30),(.92,1.09,24)])
        d.sweep("canine", HORN, [(2.62,9.82,6.12),(2.81,8.87,6.34),
                                  (2.48,7.15,6.09)], [(.71,.82,32),(.35,.51,20)])
        d.cut("jaw_notch", IRON, (1.61,5.95,5.89),(2.1,7.27,5.79),.58,.55,11)
        d.cut("jaw_split", PHIAL, (1.76,6.18,6.14),(2.07,7.04,6.08),.30,.33,11)
        d.sweep("ear", JADE, [(2.24,10.7,4.41),(2.62,13.05,4.79),(2.94,14.98,4.78),
                               (3.61,16.35,4.21)], [(2.04,2.07,21),(1.4,1.61,25),(.64,.86,22)])
        d.cut("socket", IRON, (1.02,10.44,6.05),(3.49,12.07,5.82),1.29,1.16,12)
        d.cut("eye", PHIAL, (1.61,10.75,6.57),(3.15,11.87,6.28),.39,.41,17)
        d.sweep("brow", JADE, [(1.32,11.44,6.16),(2.41,12.29,6.49),
                                (3.05,13.35,6.41),(3.61,14.91,5.62)],
                [(1.04,1.24,22),(1.19,1.35,32),(.61,.78,21)])
        d.cut("lower_lid", JADE, (1.44,9.96,6.18),(3.33,11.21,5.89),.61,.81,14)
        d.cut("nape", JADE, (1.14,12.14,5.32),(2.51,15.57,5.38),1.6,1.33,21)
        d.sweep("chin_rib", JADE, [(.1,.89,4.61),(.53,2.21,5.32),(1.49,4.33,5.53)],
                [(.52,.68,24),(.68,.91,30)])
        d.cut("cheekbone", JADE, (1.49,7.47,6.3),(3.49,10.96,5.86),.64,.94,27)
        d.cut("chevron", JADE, (.16,7.04,5.92),(1.45,9.77,5.85),1.14,1.16,17)
        d.cut("lip", JADE, (.13,3.31,5.35),(1.53,5.37,5.33),1.03,.96,23)
    for tag, y, z, r in (("muzzle",8.12,6.07,1.02),("chin",4.48,5.58,.77)):
        c.box(tag+"_boss", IRON, (0,y,z),(r*1.41,r*1.41,.58),(0,0,45))
        c.box(tag+"_stud", HORN, (0,y,z+.31),(r*.84,r*.84,.56),(0,0,45))
        c.cut(tag+"_quill", HORN, (0,y-.19,z+.44),(0,y+1.33*r,z+.91),r*.54,.64,45)
    # An eight-sided race, deep well and upturned locking horn.
    race = Carver(m, m.bone("pivot_crest", mask, (0,18.08,6)))
    cy = 12.295
    for k in range(8):
        a = k*math.pi/4
        race.box(f"rim_{k}", IRON, (1.5*math.sin(a),cy+1.5*math.cos(a),6.68),
                 (1.36,.49,1.07), (0,0,-45*k))
        race.box(f"lip_{k}", HORN, (1.44*math.sin(a),cy+1.44*math.cos(a),7.19),
                 (1.24,.32,.36), (0,0,-45*k))
    race.box("well", IRON, (0,cy,6.38), (2.53,2.53,.98))
    race.box("lock", JADE, (0,cy,6.96), (1.68,1.68,.66), (0,0,45))
    race.box("base", HORN, (0,cy,7.28), (1.11,1.11,.79), (0,0,45))
    race.sweep("thorn", HORN, [(0,11.87,7.36),(0,13.27,7.95),
                                (0,14.41,8.16),(0,15.46,8.04)],
               [(.86,.88,45),(.72,.74,45),(.39,.42,45)])


def thunder_mane(m):
    crest = m.bone("wolf_mane", "shield_hub", (0,16,4.5))
    c = Carver(m, crest)
    c.sweep("undercoat", MANE, [(0,13.65,3.44),(0,16.26,3.72),
                                (0,18.62,3.12),(0,20.31,2.63)],
            [(3.65,2.87,0),(2.72,2.48,0),(1.43,1.80,0)])
    c.sweep("forelock", MANE, [(0,14.91,5.04),(-.26,17.73,5.26),
                                (-.05,19.37,4.35),(.19,20.84,3.21),(.07,22.44,2.12)],
            [(1.68,1.55,-33),(1.24,1.36,-36),(.84,1.04,-27),(.42,.56,-14)])
    c.sweep("parting", MANE, [(-.12,15.36,5.21),(.12,16.62,5.95),(.48,18.39,5.13),
                               (.96,20.61,3.59)],[(1.29,1.05,37),(.82,.84,29),(.42,.58,23)])
    for s, side in SIDES:
        d = Carver(m, m.bone("ruff_"+side, crest), s)
        d.sweep("plume", MANE, [(.36,14.39,4.21),(.98,16.22,4.4),(1.28,18.4,3.91),
                                 (1.24,19.69,3.18),(.76,21.66,2.29)],
                [(2.03,2.22,13),(1.59,1.72,16),(1.07,1.22,24),(.47,.66,22)])
        d.cut("underfur", MANE, (1.21,14.86,3.43), (2.55,18.93,2.46),1.43,1.42,26)
        d.sweep("shoulder", MANE, [(1.23,14.22,3.88),(2.14,15.35,4.11),(2.79,17.01,3.65),
                                    (3.09,18.21,3.04),(3.36,19.7,2.12)],
                [(1.98,2.08,26),(1.68,1.56,24),(.83,.98,23),(.37,.53,18)])
        d.sweep("wind", MANE, [(1.24,14.36,4.95),(1.92,15.36,5.28),(2.37,16.69,4.96),
                                (2.97,19.05,3.76)],
                [(1.51,1.77,26),(1.31,1.39,23),(.53,.73,25)])
        d.sweep("hackle", MANE, [(.63,14.68,5.12),(1.16,15.47,5.73),(1.73,16.84,5.88),
                                  (1.81,18.77,5.06)],[(1.32,1.35,24),(1.,1.09,30),(.46,.56,28)])
        d.sweep("tuft", MANE, [(2.5,14.25,4.11),(3.22,15.54,4.59),(3.8,16.54,4.45),
                                (3.94,17.28,3.98)],[(1.28,1.26,23),(.76,.88,24),(.39,.56,25)])
        d.sweep("whorl", MANE, [(.32,14.78,5.19),(.63,15.86,5.67),
                                 (1.41,17.61,6.14)],[(.96,.98,27),(.56,.78,24)])


def blade(m):
    c = Carver(m, m.bone("leaf_blade","sword_root",HAND), sword=True)
    c.box("web",IRON,(0,(WEB_END+.4)/2,0),(1.72,WEB_END-.4,1.41))
    c.box("fuller",PHIAL,(0,12.45,.71),(.70,16.53,.37))
    c.box("reverse",JADE,(0,11.23,-.7),(.74,18.94,.38))
    c.box("ricasso",JADE,(0,2.41,.77),(1.01,3.93,.42))
    for i in range(3):
        c.box(f"spine_{i}",IRON,(0,2.57+i*.69,.89),(.66,.66,.30),(0,0,45))
    for s, side in SIDES:
        d = Carver(m, m.bone("edges_"+side, "leaf_blade", HAND), s, True)
        d.cut("lip", IRON, (.52,3.92,.8),(.52,20.64,.8),.32,.43)
        d.cut("root", IRON, (.91,1.12,0),(1.16,19.44,0),1.02,1.32)
        # A long exposed bevel on each rib, sweeping into a narrower tooth.
        for i,(y,x,reach,tip,h,bank) in enumerate([
                (1.13,.71,1.47,2.01,5.87,16), (4.85,.87,1.59,2.11,6.08,21),
                (8.65,.96,1.55,2.02,6.08,19), (12.72,.97,1.52,2.0,5.71,16),
                (16.16,.98,1.41,1.95,5.11,23)]):
            z = .16 if i%2 else .03
            d.sweep(f"edge_{i}",HORN, [(x-.05,y,z),(reach-.06,y+.48*h,z+.07),
                                      (tip-.35,y+.71*h,z),(tip+.08,y+h,z-.09)],
                    [(1.18,1.20,bank),(.76,.85,bank+3),(.32,.45,bank-10)], .32)
            d.cut(f"ridge_{i}",HORN,(x+.08,y+.23,.63),(reach+.33,y+.69*h,.59),
                  .69,.52,bank+9)
        d.sweep("prong",HORN, [(1.1,18.2,0),(1.11,20.32,.04),(1.08,22.19,.03),
                                 (.91,23.55,0),(.78,25.05,0)],
                [(1.09,1.36,21),(.87,1.04,22),(.57,.78,17),(.29,.38,8)])
        d.cut("fork_root", JADE, (.69,19.45,.57),(.90,20.96,.6),.53,.56,16)


def hilt(m):
    guard = m.bone("crossguard","sword_root",HAND)
    c = Carver(m,guard,sword=True)
    c.box("block",IRON,(0,.22,0),(2.39,1.52,2.21))
    c.box("lozenge",JADE,(0,.62,1.14),(1.77,1.77,.8),(0,0,45))
    c.box("socket",IRON,(0,.61,1.54),(1.14,1.14,.51),(0,0,45))
    c.box("bolt",HORN,(0,.61,1.83),(.72,.72,.42),(0,0,45))
    c.box("heel",JADE,(0,.56,-1.13),(1.57,1.57,.66),(0,0,45))
    c.box("neck",HORN,(0,-.52,0),(1.96,.37,1.94))
    for s,side in SIDES:
        knuckle = m.bone("guard_"+side,guard,HAND+[s*1.03,.3,0])
        d = Carver(m,knuckle,s,True)
        d.sweep("quillon",JADE, [(.69,.41,0),(2.26,.38,0),(3.35,1.09,.06),
                                  (4.02,1.8,.28)],
                [(1.14,1.91,5),(1.32,1.59,16),(.81,1.23,20)])
        d.sweep("horn",HORN, [(3.51,1.21,.21),(4.37,2.18,.36),(4.73,3.72,.44)],
                [(.81,.95,21),(.32,.45,19)])
        d.cut("spike", JADE,(2.09,.48,.03),(2.99,2.42,.08),.63,1.01,21)
        d.cut("vane",JADE,(1.36,.08,.88),(2.91,1.37,.76),.9,.65,25)
        d.cut("groove",IRON,(1.62,.28,1.23),(2.84,1.25,1.09),.4,.33,15)
        d.box("pin",HORN,(1.34,.39,1.04),(.52,.52,.55),(0,0,45))
    # The outer wrap, steel slide and inner staff telescope on Y.
    upper = m.bone("upper_wrap","sword_root",HAND)
    tube = m.bone("middle_tube",upper,HAND)
    lower = m.bone("lower_grip",tube,HAND)
    c = Carver(m,upper,sword=True)
    c.box("core",CLOTH,(0,-2.46,0),(1.12,4.46,1.12))
    c.box("binding",IRON,(0,-4.59,0),(1.43,.42,1.43))
    for i in range(6):
        c.box(f"fold_{i}",CLOTH,(0,-1.0-.583*i,0),(1.28,.39,1.29),(12,0,(-19,19)[i%2]))
    c = Carver(m,tube,sword=True)
    c.box("barrel",IRON,(0,-2.43,0),(.99,4.68,.99))
    c.box("collar",HORN,(0,-4.72,0),(1.28,.31,1.28))
    c = Carver(m,lower,sword=True)
    c.box("tang",JADE,(0,-2.66,0),(.86,5.16,.86))
    c.box("cloth",CLOTH,(0,-7.14,0),(1.22,4.62,1.22))
    for i in range(7):
        c.box(f"fold_{i}",CLOTH,(0,-5.26-.62*i,0),(1.42,.43,1.44),(14,0,-16))
    c.box("ferrule",IRON,(0,-9.38,0),(1.54,.6,1.54))
    c.box("collar",HORN,(0,-9.75,0),(1.37,.33,1.37))
    c.sweep("pommel",HORN, [(0,-9.75,0),(0,-10.5,.03),(0,-11.38,.05),(0,-12.32,0)],
            [(1.1,1.1,39),(.72,.72,39),(.32,.32,39)],.26)


def sculpt():
    m = Sculpture()
    m.bone("root")
    m.bone("shield_hub","root",HUB,(0,0,180))
    rear(m)
    for s, side in SIDES:
        crescent(m,s,side)
    carapace(m)
    thunder_mane(m)
    m.bone("sword_root","root",HAND,(0,0,-30))
    blade(m)
    hilt(m)
    return m


# Static stations for the clay review. Carry the folded shield clear on +Z,
# turn it over the separated fork, return to the axis, then seat and spread.
# The same stations in reverse describe the release.
def station(name):
    if name == "front":
        return {}
    if name == "hero":
        return {"sword_root": ((-1.9, .3, 0), (0, 0, 3))}
    pose = {"shield_grip_hinge": (ZERO,(90,0,0)),
            "shield_cuff_hinge": (ZERO,(-90,0,0))}
    turn, offset, elevation, spread = {
        "fold": (0,4.6,None,0), "turn": (90,4.6,-3,0),
        "clear": (180,4.6,-21.2,0), "align": (180,0,-21.2,0),
        "dock": (180,0,-7.6,0), "seat": (180,0,LOCK,0),
        "axe": (180,0,LOCK,1)
    }[name]
    pose["shield_hub"] = ((0,0,offset),(0,0,-turn))
    if elevation is not None:
        pivot = (-9, elevation, 0) if name == "turn" else (0, elevation, 0)
        pose["sword_root"] = (pivot-HAND,(0,0,15 if name == "turn" else 30))
        for s, side in SIDES:
            pose["guard_"+side] = (ZERO, (0,0,-s*94))
            pose["wing_"+side] = ((-s*1.84*spread,0,0),(0,0,-s*8.8*spread))
        for group in ("middle_tube","lower_grip"):
            pose[group] = ((0,-SLIDE*spread,0),ZERO)
    return pose


def pose_quads(scene, pose="front", only=None):
    # Use the previewer's native parent-space transforms. These offsets exist
    # only during rendering and never create a clip in the model.
    def channel(vector):
        return [dict(time=0,data_points=[dict(zip("xyz",vector))])]
    scene = copy(scene)
    tracks = {bone: dict(position=channel(move), rotation=channel(angles))
              for bone, (move, angles) in station(pose).items()}
    scene.clips = {"view": tracks}
    if only:
        branches = scene.bb["outliner"][0]["children"]
        scene.bb = dict(scene.bb, outliner=[node for node in branches if node["uuid"] == uid(only)])
    return scene.collect_quads("view")[0]


def camera_quads(quads, direction, roll=0):
    frame = np.array(bb.build_camera_basis(np.array(direction,float)))
    view = bb.matrix_zyx(0,0,roll) @ frame
    return [(p@view.T,uv,idx) for p,uv,idx in quads]


def pose_vertices(scene, pose):
    """Gather the six faces of each cube in the previewer's outliner order."""
    def names(nodes):
        for node in nodes:
            if isinstance(node, str):
                yield scene.elements[node]["name"]
            else:
                yield from names(node["children"])
    faces = iter(pose_quads(scene, pose))
    return {key: np.vstack([next(faces)[0] for _ in bb.FACES])
            for key in names(scene.bb["outliner"])}


def measure(scene):
    """Report the contact faces and clearances of the W1 rigid stations."""
    dims = np.array([np.subtract(e["to"], e["from"]) for e in scene.elements.values()])
    print(f"{len(scene.elements)} cubes, {len(scene.groups)} groups, minimum {dims.min():.3f} BB")
    front, axe = (pose_vertices(scene, key) for key in ("front", "axe"))
    bars = ("harness_grip_wrap", "harness_cuff_arch")
    for name in bars:
        opening = front["harness_backplate"][:,2].min() - front[name][:,2].max()
        seat = axe["harness_backplate"][:,2].min() - axe[name][:,2].max()
        print(f"{name}  opening {opening:.3f} BB  folded gap {seat:.3f} BB")
    spacing = front[bars[0]][:,1].mean() - front[bars[1]][:,1].mean()
    print(f"Fist to cuff {spacing:.3f} BB")
    # The unchanged X coordinates during the two folds bound the full arcs.
    wall = axe["left_saddle_0"][:,0].max()
    harness = max(p[:,0].max() for n,p in axe.items() if n.startswith("harness_"))
    print(f"Harness to channel {wall-harness:.3f} BB")
    blade = np.vstack([p for n,p in axe.items() if n.startswith(("edges_", "leaf_blade_"))])
    side = -wall-abs(blade[:,0]).max()
    roof = axe["rear_channel_bed"][:,2].min()-blade[:,2].max()
    bridge = blade[:,2].min()-axe["retainer_0"][:,2].max()
    print(f"Blade envelope  side {side:.4f}  roof {roof:.4f}  bridge {bridge:.4f} BB")
    key = axe["fork_key"]
    fork = min(p[:,0].min() for n,p in axe.items()
               if n.startswith("edges_right") and p[:,1].max() >= key[:,1].min())
    stop = key[:,1].min() - axe["leaf_blade_web"][:,1].max()
    print(f"Fork to key {fork-key[:,0].max():.4f} BB  axial stop gap {stop:.4f} BB")
    upper, tube, tang = (axe[n][:,1] for n in ("upper_wrap_core", "middle_tube_barrel",
                                               "lower_grip_tang"))
    print(f"Sleeve engagement {tube.max()-upper.min():.3f} / {tang.max()-tube.min():.3f} BB")
    for name,axis in (("fold",2), ("turn",2), ("clear",2), ("align",1)):
        shield, sword = (np.vstack([p for p,_,_ in pose_quads(scene,name,group)])
                         for group in ("shield_hub","sword_root"))
        separation = shield[:,axis].min() - sword[:,axis].max()
        print(f"{name}  {'YZ'[axis-1]} separation {separation:.3f} BB")
    length = np.ptp(np.vstack(list(axe.values()))[:,1])
    span = np.ptp(np.vstack([p for n,p in axe.items() if n.startswith("wing_")])[:,0])
    print(f"Locked axe {length:.3f} BB long, {span:.3f} BB wide")


def studio(scene, quads, size, direction=(0,0,1), roll=0, margin=1.08, crop=None):
    """Flat clay from the fast renderer, with soft contact shadows.
    crop = (world focus, view width). No texture or material effects.
    """
    from preview_pbr import raster, visibility  # only depth and shadow utilities
    w,h = size
    q = camera_quads(quads,direction,roll)
    points = np.vstack([p for p,_,_ in q])
    if crop:
        focus, span = crop
        center = camera_quads([(np.array(focus),None,None)],direction,roll)[0][0]
        points = center + np.array([[-1,-1,0],[1,1,0]])*[span/2,span*h/w/2,1]
        margin = 1
    else:
        center = (points.max(0)+points.min(0))/2
    scale = min([w,h]/np.ptp(points[:,:2],axis=0))/margin
    image = bb.rasterize_scene(scene,q,points,dict(view="south",res=size,margin=margin), (0,0,0))
    rgb = np.asarray(image)
    mask = rgb.any(2)
    # The auxiliary depth pass uses the same orthographic camera and pixel centres.
    proj = np.diag([scale,-scale,1.])
    extent = np.array(size)/(2*scale)
    visible = [face for face in q if np.all(face[0].max(0)[:2] > center[:2]-extent)
               and np.all(face[0].min(0)[:2] < center[:2]+extent)]
    hit, sample = raster(visible,(proj, [w/2,h/2,0]-center@proj),w,h)
    pos,n = sample[:,:3], sample[:,11:]
    light = np.zeros(len(pos), np.float32)
    for d in ((.46,.85,.78),(.89,.69,.52),(-.69,.44,.78)):
        light += visibility(q,pos,n,d)[:,0]/3
    y,x = np.where(hit)
    depth = np.full((h,w),-1000.,np.float32)
    depth[hit] = pos[:,2]
    shade = np.zeros(len(pos),np.float32)
    for i in range(28):
        a = 2.39996*i
        r = scale*(.075+1.85*((i+.5)/28)**1.75)
        dx,dy = round(r*math.cos(a)),round(r*math.sin(a))
        dz = depth[(y+dy).clip(0,h-1),(x+dx).clip(0,w-1)] - pos[:,2]
        dist = np.sqrt(dz*dz + (dx*dx+dy*dy)/(scale*scale))
        proj_n = dz*n[:,2] + (dx*n[:,0]-dy*n[:,1])/scale
        shade += np.maximum(proj_n-.012,0)/np.maximum(dist,.01)*np.maximum(1-dist*.2,0)/28
    y,x = np.ogrid[-1:1:h*1j,-1:1:w*1j]
    ramp = np.exp(-1.27*(x*x + (y+.09)**2))
    background = [37,49,62]+ramp[:,:,None]*[48,58,65]
    surface = rgb.astype(np.float32)
    gain = (1.06+.25*light)*(1-.92*shade)
    # Retain the plane changes on snow in direct light.
    peak = np.maximum(surface[hit].max(1)*gain, 1.)
    shoulder = 196 + 57*(1 - np.exp(-np.maximum(peak-196, 0)/57))
    surface[hit] *= (gain*np.minimum(1, shoulder/peak))[:,None]
    background[mask] = surface[mask]
    return Image.fromarray(background.clip(0,255).astype(np.uint8))


def lettering(draw, xy, text, size, color, bold=True, anchor="lm"):
    path = Path("/System/Library/Fonts/Avenir Next.ttc")
    if path.exists():
        face = ImageFont.truetype(str(path), size, index=0 if bold else 5)
    else:
        face = ImageFont.load_default(size)
    draw.text(xy, text, font=face, anchor=anchor, fill=color)


def render_sheet(scene):
    w,h = 1200,1152
    gap, header, bar = 18, 166, 96
    ink, paper, grey, gold = "#101c26", "#e6ecee", "#a7bcc6", "#f3b868"
    sheet = Image.new("RGB", (3*w+4*gap, header+2*(h+bar)+2*gap),ink)
    draw = ImageDraw.Draw(sheet)
    lettering(draw,(gap+20,56),"DESPOT’S THUNDERGALE",70,paper)
    lettering(draw,(gap+24,121),"02    /    ZINOGRE     •     CHARGE BLADE",30,gold)
    right = sheet.width-gap-22
    lettering(draw,(right,60),"W1    /    CLAY STUDY",42,paper,anchor="rm")
    for j, color in enumerate(COLORS):
        x = right-(6-j)*82
        draw.rectangle((x,103,x+74,132), fill=color)

    def panel(number, frame, title, note):
        row,col = divmod(number-1,3)
        x = gap + col*(w+gap)
        y = header + row*(h+bar+gap)
        sheet.paste(frame, (x,y))
        ty = y+h+bar//2
        lettering(draw,(x+14,ty),f"{number:02}",38,gold)
        lettering(draw,(x+94,ty),title,38,paper)
        lettering(draw,(x+w-16,ty),note,27,grey,False,"rm")
        print("Rendered", number, title, flush=True)

    front = pose_quads(scene)
    shield = pose_quads(scene,only="shield_hub")
    hero = studio(scene,pose_quads(scene,"hero"),(w,h),(-.85,-.21,1),16,1.085)
    panel(1,hero,"Sword & shield","THREE-QUARTER VIEW")
    panel(2,studio(scene,front,(w,h),margin=1.11),"Front silhouette","ORTHOGRAPHIC  +Z")

    gutter = 8
    main = 751
    detail = w-main-gutter
    rear_frame = Image.new("RGB",(w,h),ink)
    rear_frame.paste(studio(scene,shield,(main,h),(0,0,-1),margin=1.08))
    rh = (h-gutter)//2
    for i,(pose,label,z) in enumerate([("front","OPEN",-1.7),("fold","FOLDED",3.92)]):
        section = studio(scene,pose_quads(scene,pose,"shield_hub"),(detail,rh-62),
                         (1.03,.41,-1),-7,crop=((4.4,20.4,z),9.68))
        y = i*(rh+gutter)
        rear_frame.paste(section,(main+gutter,y))
        lettering(ImageDraw.Draw(rear_frame),(main+gutter+12,y+rh-30),label,26,grey)
    panel(3,rear_frame,"Grip, cuff & five phials","SHIELD REAR  −Z")

    dock = studio(scene,pose_quads(scene,"dock"),(w,h),(.24,-.24,-1),46,1.075)
    panel(4,dock,"Fork entering the channel","REAR THREE-QUARTER VIEW")
    axe = studio(scene,pose_quads(scene,"axe"),(w,h),(0,0,1),131,1.084)
    panel(5,axe,"Axe locked","FULL EXTENSION")

    study = Image.new("RGB",(w,h),ink)
    wide = 862
    study.paste(studio(scene,shield,(wide,h),(-.29,-.29,1),-6,crop=((-0.42,22.13,3.78),17.8)))
    study.paste(studio(scene,pose_quads(scene,only="sword_root"),(w-wide-gutter,h),
                       (-.28,.37,1),32,crop=((-20.32,14.25,.22),4.35)),(wide+gutter,0))
    panel(6,study,"Horn, mane & wolf crest","BURGUNDY WRAP")
    sheet.save(SHEET)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=["w1", "w2"], required=True)
    parser.add_argument("--pass", dest="task", choices=["model", "studio", "all"], default="all")
    args = parser.parse_args()
    if args.stage == "w2":
        import thundergale_finish
        thundergale_finish.release(args.task)
        return
    MODEL.parent.mkdir(exist_ok=True)
    SHEET.parent.mkdir(exist_ok=True)
    print(f"Building {args.stage.upper()} from {V2.name}", flush=True)
    sculpt().save()
    scene = bb.BBScene(MODEL)
    measure(scene)
    render_sheet(scene)


if __name__ == "__main__":
    main()
