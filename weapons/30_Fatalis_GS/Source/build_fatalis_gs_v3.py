#!/usr/bin/env python3
"""Black Fatalis Blade • W2. Run with Python 3, NumPy and Pillow."""
import argparse
import base64
from io import BytesIO
import json
import math
from pathlib import Path
import sys
import uuid

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "_inputs"))
import deai_mc_tex as tex
import preview_bbmodel_fast as fast
import preview_pbr as pbr

W1 = ROOT / "Model/Fatalis_GS_W1.bbmodel"
MODEL = ROOT / "Model/Fatalis_GS.bbmodel"
OUT, PROOF = ROOT / "Textures", ROOT / "Preview"
DENSITY, PAD, SIZE = 4, 2, 704
FPS, HZ = 24, 10
SIDE = ("east", "west")
SCALE, VELVET = "fatalis_charred_scale", "malzeno_velvet"
IRON, BONE, EYE = "smoked_iron", "ash_dragon_bone", "wet_cornea"
# Extra ramps use the supplied engine's seven pigment stops. The eye's
# dark underpainting is also its unlit state. Heat is a separate RGB pass.
tex.RECIPES.update({
    "crimson_sinew": tex.Recipe("200b10 350e15 51151c 711c23 8c2a2b a43b35 b85648",
                               *tex.MATTE, 44),
    IRON: tex.Recipe("19181b 28272a 363539 48474a 5d5c5c 74716d 88837b",
                     (98, 159), (164, 218), 44),
    BONE: tex.Recipe("413a39 574f4a 6c655e 817c74 97938a ada99e c3bdad",
                     (183, 225), (0, 0), 54),
    EYE: tex.Recipe("010103 060405 0e0709 18090a 24090d 3d0d10 590e12",
                    (26, 56), (0, 0), 26),
})


def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "armory/30_fatalis/w2/" + key))


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def face_size(e, side):
    size = np.subtract(e["to"], e["from"])
    x, y, z = map(int, np.maximum(1, np.floor(DENSITY * size + .5)))
    if side in SIDE:
        return z, y
    return (x, z) if side in ("up", "down") else (x, y)


def substance(name):
    if name.startswith(("swept_edge_", "inner_crescent_")):
        return IRON
    if name.startswith("eye_cradle_") and not name.endswith("suspension"):
        return EYE
    if name.startswith("two_hand_"):
        if "rim_" in name:
            return BONE
        if "ferrule_" in name:
            return IRON
        if "fold_" in name:
            return "crimson_sinew"
        return VELVET if "binding" in name else "charred_leather"
    if name.startswith("flanged_"):
        return IRON if name.endswith(("weight", "neck")) or "chape" in name else BONE
    if name.startswith("bone_collar_"):
        i = int(name.split("_")[-1])
        if i < 5:
            return BONE
    return SCALE


def field(b, value, relief):
    b.tone[:] = np.clip(np.rint(value), 0, 6)
    b.height[:] = np.clip(np.rint(128 + relief), 120, 135)


def scales(b, name, side):
    """Sweep from each scute's buried root to its chipped, overhanging lip."""
    r, w, h = b.rng, b.w, b.h
    ridge = any(s in name for s in ("_ridge_", "_carina_", "_tooth_", "_peak_", "_crown_"))
    sunk = any(s in name for s in ("cleaver_core", "_keel_", "_haunch_", "_hook_", "_sill_"))
    dark = name.startswith(("eye_", "upper_", "lower_", "guard_hollow_brow"))
    if dark:
        field(b, .22 + 1.35*b.u + .35*b.v, 2 - 5*b.v)
        if w >= 3 and h >= 5:
            b.dab((b.x == w-1) & (b.v < .65), 2, 132)
        return
    if side not in SIDE:
        sun = {"north": .48, "up": .12, "south": -.45, "down": -.58}[side]
        plane = 2.2 + sun + .65*b.u - 1.1*b.v - .52*sunk + .48*ridge
        field(b, plane, 3*b.u - 3*b.v)
        if w >= 4 and h > 2:
            b.stamp(r.randrange(0, w-2), 0, r.choice([("+++", ".++"), ("..++","+++."), ("++",)]), tex.SOFT)
        return

    # Shoulder, paired mantle and fan have different root angles.
    if any(k in name for k in ("_keel_", "_belly_", "_spur_")):
        across = 1-b.u
    else:
        across = b.u
    vein = across + (.14 if ridge else .28)*b.v
    raised = 1 - abs(vein - r.uniform(.61, .89))*2.65
    bend = np.clip(.63*raised - .94*b.v, -1.45, .7)
    base = (2.94 + .69*ridge - .69*sunk + r.uniform(-.27, .27))
    field(b, base + 1.3*bend, 5*bend)
    if min(w, h) <= 2:
        return
    # Thin interrupted arrises on the illuminated shoulder. Avoid outlining.
    lip = (b.y == 0) & (across > r.uniform(.21,.56))
    b.dab(lip, 5 if ridge else 3 if sunk else 4, 133)
    if w >= 5 and h >= 6:
        x = r.randint(0, max(0, w-6))
        y = r.randint(0, h//3)
        if ridge or "_scute_" in name or "_point_" in name:
            facets = [
                ("...hh.", "..mmh.", ".mmm..", ".mm.dd", "....d.", "...dd."),
                ("..hh..", ".hhmm.", ".mm...", "..m.dd", "....dd"),
                (".mmm..", "..hhm.", "...hm.", "dd..mm", ".dd..."),
                ("...hh.", ".mmhh.", "mm....", "...dd.", "..dd.."),
            ]
            b.stamp(x, y, r.choice(facets),
                    {"h": (6 if ridge and r.random() < .38 else 5, 135),
                     "m": (4 if ridge else 3, 131), "d": (2 if ridge else 1, 124)})
        elif not sunk:
            b.stamp(x, y, r.choice([("...++", "..++.", ".++..", "....-", "...--"),
                                    ("..++.", "+++..", "...--", "..--.")]), tex.SOFT)
    if h >= 9:
        b.stamp(r.randint(-1, w-3), h-r.randint(4,6),
                r.choice([("..--", ".--.", ".-..", "....", "++.."),
                          ("--..", ".---", "...-", "..++"), (".---", "--..", "..++")]), tex.SOFT)
    if w > 10 and h > 11:
        for y in range(3, h-3, 6):
            b.stamp(r.randrange(1,w-4), y, ("...+++", ".+++..", "++..--", "..---."), tex.SOFT)


def iron(b, name, side):
    """Long bevel, smoke scale and broken peen marks on the inner course."""
    r, w, h = b.rng, b.w, b.h
    if "ferrule" in name or "flanged" in name:
        field(b, 1.65 + b.u - .68*b.v, 3 - 6*b.v)
        b.dab((b.y == 0) & (b.u < .71), 4, 132)
        return
    lip = ("cold_lip" in name or "jaw_lip" in name or
           ("sickle" in name and "back" not in name and "heel" not in name)
           or name.endswith(("point", "hook")))
    bed = any(s in name for s in ("bed", "root", "cheek", "recurve"))
    if side in SIDE:
        # The sweep and the recess both present +Z locally to the cutting edge.
        bevel = np.clip(1.1 - 2*b.u + .22*b.v, -1, 1)
        base = (3.58 if lip else 1.66 if bed else 2.77) + r.uniform(-.19, .19)
        field(b, base + 1.12*bevel, 4.7*bevel)
        if w >= 3 and h >= 5:
            y = r.randint(0,h-4)
            b.stamp(r.randrange(1,w-1), y, r.choice([
                ("dd..","ddd.",".d..","pp.."), ("...d",".ddd","ddpp","pp.."),
                ("..dd","dddd","..pp"), ("dd..","ddpp","....","...d","..dd")]),
                {"d": (2 if lip else 1, 122), "p": (4 if lip else 3, 130)})
        if not bed and h >= 3:
            b.dab(b.x == 0, 5 if lip else 4, 132)
            start = r.randint(0,h-2)
            if r.random() < .78:
                b.dab((b.x == 0) & (b.y >= start) & (b.y < start + r.randint(2,5)),
                      6 if lip else 5, 134)
            if h >= 7 and r.random() < .65:
                b.stamp(0, r.randint(1, h-3), ("cc.",".cc"), {"c": (3 if lip else 2, 124)})
    else:
        cut = side == "south"
        field(b, (3.8 if lip and cut else 2.8 if cut else 1.96) + b.u - b.v,
              2 - 3*b.v - 2*abs(b.u-.5))
        if h >= 4:
            b.stamp(0, r.randint(0,h-3), ("..++", ".++.", "--.."), tex.SOFT)


def bone(b, name, side):
    """Ash in the pores, cream where an old flange is worn through."""
    r = b.rng
    root = "bolster_" in name or "weight" in name
    arc = .86 - 2.65*(b.u-.62)**2 - 1.45*b.v
    field(b, 3.37 + 1.5*arc - .83*root + r.uniform(-.36,.33), 4.8*arc)
    if min(b.w,b.h) >= 3:
        b.dab((b.y == 0) & (b.u > .33), 5 if root else 6, 133)
        if b.h >= 5:
            b.stamp(r.randrange(b.w-2), r.randint(1,b.h-4),
                    r.choice([("..p", ".dp", ".d.", "dd.", "d.."), ("dp.", "dp.", ".dd", "..d"),
                              ("..p", ".pp", ".d.", ".dd", "..d")]),
                    {"d": (1 if root else 2, 123), "p": (4 if root else 5, 131)})


def leather(b, name, side):
    # The ten tilted pairs already carry the winding angle. Work across the
    # 5 by 4 broad facets, pulling a second crease along the binding.
    if "fold_" in name:
        i = int(name.split("_")[-1])
        fold = (2, 3, 3, 2, 2, 3, 2, 3, 3, 2)[i]
        field(b, fold + .6 - 1.1*b.v - .7*abs(2*b.u-1), 3 - 6*b.v)
        if side in SIDE:
            b.stamp(0, 0, b.rng.choice([
                ("ppp..", "..pp.", "....d", "..ddd"),
                (".pppp", ".mm..", "dd...", "..ddd"),
                ("...pp", ".ppp.", "....d", "..ddd"),
                ("pp...", ".ppmm", "dd...", ".ddd.")]),
                {"p": (4 if i in (1,3,7,8) else 3, 133), "m": (2,128), "d": (1,123)})
        return
    if "binding" in name:
        field(b, 1.54 + .73*b.u, 1-b.u)
        for y in (1, 6, 10, 15, 20, 24, 29, 33, 38, 43):
            b.stamp(0, y, ("..pp", "pp..", ".dd."), {"p": (3,131), "d": (1,124)})
    else:
        field(b, 1.92 + .7*b.u - .55*b.v, 2.6*b.u - 2*b.v)


def cornea(b, name, side):
    if name.endswith("pupil"):
        b.dab(True, 0, 130)
    else:
        dome = 1 - 2.2*((b.u-.5)**2 + (b.v-.5)**2)
        field(b, 1.35 + 1.86*dome, 8*dome - 1)


def finish(b, mat, side):
    # Join cut-off brush ends before measuring the modal pigment on this face.
    # Keep the nearest two neighboring steps on at least 55% of the facet.
    if side == "west":
        b.tone = b.tone[:, ::-1].copy()
        b.height = b.height[:, ::-1].copy()
    b.height = np.clip(b.height, 118, 136)
    tex.cluster(b.tone, b.height)
    while True:
        histogram = np.bincount(b.tone.ravel())
        mid = histogram.argmax()
        if (np.abs(b.tone.astype(int)-mid) <= 1).mean() >= .55:
            break
        lo, hi = np.flatnonzero(histogram)[[0,-1]]
        if hi-mid > mid-lo:
            b.tone[b.tone == hi] = hi-1
        else:
            b.tone[b.tone == lo] = lo+1
    return b.finish(mat)


def paint(model):
    tiles = {}
    for e in model["elements"]:
        name = e["name"]
        mat = substance(name)
        painter = {SCALE: scales, IRON: iron, BONE: bone, EYE: cornea,
                   VELVET: leather, "crimson_sinew": leather, "charred_leather": leather}[mat]
        for side in fast.FACES:
            b = tex.Brush(*face_size(e, side), side, name + side)
            painter(b, name, side)
            tiles[name, side] = finish(b, mat, side)
    return tiles


def pack(model, tiles):
    # Sort tallest first. Two unused pixels separate even the extruded edges.
    x = y = line = 0
    rects = {}
    for key, tile in sorted(tiles.items(), key=lambda pair: pair[1].size[::-1], reverse=True):
        w,h = tile.size
        if x + w + 2*PAD > SIZE:
            x, y, line = 0, y + line, 0
        rects[key] = (x+PAD, y+PAD, x+PAD+w, y+PAD+h)
        x += w + 2*PAD + 2
        line = max(line, h+2*PAD+2)
    assert y+line <= SIZE, y+line
    for e in model["elements"]:
        for side, face in e["faces"].items():
            face.update(uv=rects[e["name"], side], rotation=0, texture=0)
    return rects


def paste(dst, rect, pixels):
    x,y,x1,y1 = rect
    border = [(PAD,PAD)]*2 + [(0,0)]*(pixels.ndim-2)
    dst[y-PAD:y1+PAD,x-PAD:x1+PAD] = np.pad(pixels, border, mode="edge")


def atlas(tiles, rects):
    blank = dict(albedo=(16,14,17,255), height=128, normal=(128,128,255),
                 metallic=0, roughness=196, emissive=(0,0,0))
    maps = {k: np.broadcast_to(np.uint8(v), (SIZE,SIZE)+np.shape(v)).copy() for k,v in blank.items()}
    for key, tile in tiles.items():
        for channel, pixels in tile.maps.items():
            paste(maps[channel], rects[key], pixels)
    maps["mer"] = np.dstack((maps["metallic"], maps["emissive"].max(2), maps["roughness"]))
    for channel, pixels in maps.items():
        tex.save_channel(OUT / (channel+".png"), channel, pixels)
    return maps


# A heat path is laid out in the local UV of each existing face. The iris
# runs diagonally across its diamond. Negative indices are the dilated slit.
EYE_INK = {
    "iris":          ("3356", "4556", "4554", "4433"),
    "blood":         ("11222", "22331", "43332", "34443",
                      "33444", "23322", "11332", "22211"),
    "point_canthus": ("011", "110", "033", "331", "113", "332", "244"),
    "heel_canthus":  ("442", "233", "331", "133", "330", "011", "110"),
    "point_vein":    ("0", "0", "1", "1"),
    "heel_vein":     ("1", "1", "0", "0"),
}
# These slivers sit on the buried shoulder of the haunch under the hook.
# Offsets are measured from the occluded side of the plate.
FISSURES = {0: (6, 6, 3), 1: (7, 5, 3), 3: (5, 9, 2), 5: (4, 10, 3)}
PAGES = {
    "sheathed_back": [(0, 0)],
    "unsheathe_shoulder": [(0, 0)],
    "charge_lv1_to_lv3": [(0,0), (5,1), (7,2), (9,3), (11,2), (14,3),
                          (16,4), (18,5), (20,4), (22,5), (24,6), (26,5), (28,7)],
    "true_charged_slash": [(0,7), (1,6), (4,5), (5,6), (7,5), (9,4), (11,3),
                           (13,2), (15,1), (17,0)],
    "idle_dormant": [(0, 0)],
}


def page_at(clip, f):
    tick = math.floor(f * HZ / FPS)
    return next(page for t, page in reversed(PAGES[clip]) if t <= tick)


def page_driver(clip):
    # Blockbench evaluates blend_weight on every pose, even after a seek.
    # Keep weight unity and use the project texture-frame placeholder so
    # releasing a charge can start on page seven at t=0, cold loops on zero.
    changes = PAGES[clip]
    expr = str(changes[-1][1])
    for (_, page), (tick, _) in reversed(list(zip(changes, changes[1:]))):
        expr = f"(query.life_time * {HZ} < {tick} ? {page} : {expr})"
    return f"variable.fatalis_page = {expr}; return 1.0;"


def live_paint(key, shape, page):
    name, side = key
    image = np.zeros((*shape, 3), np.uint8)
    if side not in SIDE:
        return image
    part = name.removeprefix("eye_cradle_")
    if name.startswith("eye_cradle_") and part in EYE_INK:
        ink = np.array([list(row) for row in EYE_INK[part]], dtype=np.uint8)
        if part == "iris":
            if page <= 3:
                ink = np.array([[3,3,0,0], [5,0,0,0], [0,0,0,5], [0,0,4,4]], np.uint8)
            elif page <= 5:
                ink = np.array([[3,3,4,4], [6,0,0,4], [6,0,0,3], [4,4,3,3]], np.uint8)
        tex.cluster(ink, ink)
        # Crimson reaches the corners first. The last glint crosses the
        # golden upper quadrant when the dilated shadow draws inward.
        heat = tex.RECIPES["fatalis_eye_ember"].palette.copy()
        heat[0] = 0
        heat[1] = [73, 4, 7]
        heat[2] = [167, 12, 10]
        gain = [0, .41, .57, .72, .78, .90, .97, 1][page]
        image[:] = np.rint(heat[ink] * [gain, gain**1.72, gain**2.1])
    elif page == 7 and name.startswith("dorsal_spines_haunch_"):
        slot = int(name[-1])
        if slot in FISSURES:
            x, y, n = FISSURES[slot]
            image[y:y+n, x] = (113, 20, 7)
    if side == "west":
        image = image[:, ::-1].copy()
    return image


def flipbook(model, tiles, rects):
    strip = np.zeros((8,SIZE,SIZE,3), np.uint8)
    active = []
    for e in model["elements"]:
        for side, face in e["faces"].items():
            key = e["name"], side
            shape = tiles[key].size[::-1]
            if not live_paint(key, shape, 7).any():
                continue
            active.append(key)
            face["texture"] = 4
            for i in range(1,8):
                layer = live_paint(key, shape, i)
                assert tex.pixel_defects(layer, "emissive") == (0,0), (key, i)
                paste(strip[i], rects[key], layer)
    tex.save_channel(OUT / "emissive_anim.png", "emissive", strip.reshape(-1, SIZE, 3))
    return strip, active


def dynamic_maps(maps, strip, active, rects):
    """Reuse atlas coordinates, but store only the eye and seam islands."""
    cold = {k: np.zeros_like(maps[k]) for k in ("albedo","normal","height","mer")}
    for key in active:
        x,y,u,v = rects[key]
        for k in cold:
            paste(cold[k], rects[key], maps[k][y:v,x:u])
    pages = {k: np.tile(a, (8,1) + (1,)*(a.ndim-2)) for k,a in cold.items()}
    emit = strip.reshape(-1,SIZE,3)
    lit = emit.max(2) > 0
    # Animated color stores its own opaque non-emitting substrate. Only
    # pigment receiving heat uses the Blockbench fullbright alpha convention.
    pages["albedo"][lit, :3] = emit[lit]
    pages["albedo"][lit, 3] = 32
    pages["mer"][:,:,1] = emit.max(2)
    return pages


def embed(model, maps, moving):
    model.update(name="Black Fatalis Blade", model_identifier="fatalis_gs",
                 resolution=dict(width=SIZE, height=SIZE), textures=[], texture_groups=[],
                 variable_placeholders="preview.texture_frame = variable.fatalis_page")
    for live, group, layers in [(False, "Charred scale · Iron · Bone", maps),
                                (True, "Evil Eye · Smoulder", moving)]:
        model["texture_groups"].append(dict(name=group, uuid=uid(group), is_material=True,
                                            material_config={}))
        for key in ("albedo", "normal", "height", "mer"):
            buf = BytesIO()
            Image.fromarray(layers[key]).save(buf, format="PNG")
            color = key == "albedo"
            stem = ("emissive_anim" if color else "eye_"+key) if live else key
            texture = dict(name=stem+".png", id=str(len(model["textures"])), uuid=uid(stem),
                           group=uid(group), internal=True, file_format="png", visible=True, path="",
                           pbr_channel="color" if color else key,
                           render_mode="emissive" if live and color else "default",
                           width=SIZE, height=layers[key].shape[0], uv_width=SIZE, uv_height=SIZE,
                           source="data:image/png;base64," + base64.b64encode(buf.getvalue()).decode())
            if live:
                # The optional global animation clock runs after the MoLang
                # driver. It cannot see clip names, so fail cold if enabled.
                texture.update(fps=HZ, frame_time=2, frame_order_type="custom",
                               frame_order="0", frame_interpolate=False)
            model["textures"].append(texture)


# The grip centre is W1's root. Root poses are XYZ degrees, then hand travel
# in BB. In profile the edge must face up on the shoulder and lead the cut.
BACK = (-139,-86,20, -7.4,8,-7.8)
REST = (-86,0,0, 0,0,0)
LOAD = (-64,7,-6, -1.3,3.7,2.8)
CARRY = "sheathed_back"
DRAW = "unsheathe_shoulder"
CHARGE = "charge_lv1_to_lv3"
CUT = "true_charged_slash"
IDLE = "idle_dormant"
ROOT_POSES = {
    CARRY: [(0,*BACK), (11,-139.5,-86.4,20.3, -7.3,8.14,-7.89),
            (25,-138.8,-85.7,19.8, -7.4,7.96,-7.8),
            (37,-138.5,-85.9,19.7, -7.43,7.87,-7.76), (48,*BACK)],
    DRAW: [(0,*BACK), (4,-141,-84,20, -8,7.6,-7.5),
           (10,-136,-74,16, -7,10.4,-8.4), (16,-121,-48,1, -3.8,11,-4.7),
           (21,-95,-24,-10, -2.2,8.7,1.9), (26,-76,-5,-6, -.2,4.6,3.2),
           (30,-80,2,-2, .5,1.45,.88), (33,-88,1,1, .12,-.47,-.32),
           (36,-85.45,-.4,-.2, -.06,.13,.04), (40,*REST)],
    CHARGE: [(0,*REST), (7,-91,-3,2, .32,-1.1,-.8), (17,-76,4,-5, -.85,1.57,1.44),
             (23,-78.4,3,-3, -.68,.88,1.16), (33,-64,9,-9, -1.6,3.24,2.9),
             (42,-67.6,8,-7, -1.3,2.4,2.52), (53,-56.7,10,-11, -1.76,4.6,3.18),
             (62,-59.5,8,-9, -1.46,4.23,2.92), (68,-65,6,-5, -1.14,3.41,2.67), (72,*LOAD)],
    CUT: [(0,*LOAD), (3,-73,6,-4, -1.3,3,2.2), (7,-43,4,0, -.98,6.3,3.35),
          (9,-8,1,2, -.51,7.4,5.1), (11,45,-2,3, -.25,4.6,8.6),
          (13,95,-3,1, .3,-2.8,11.55), (14,107,-3,0, .35,-5.8,12.24),
          (15,106.6,-3,0, .33,-6.16,12.33), (18,97,-1,3, -.28,-3.15,10.65),
          (21,107.3,-2,1, .26,-5.61,11.83), (23,105.6,-2,1, .16,-5.25,11.61),
          (27,106.7,-2,1, .19,-5.66,11.65), (34,105,-4,3, .08,-5.46,11.03),
          (43,90,-12,10, -1.44,-3.82,8.55), (53,43,-19,16, -2.13,.7,5.24),
          (61,-19,-13,10, -1.6,4.6,3.31), (70,-75,-5,4, -.35,2.05,1.53),
          (75,-88,1,-1, .15,-.47,-.52), (80,-85.6,.3,.2, .06,.08,.1), (84,*REST)],
    IDLE: [(0,*REST), (14,-85.48,.29,-.32, -.09,.24,.08),
           (26,-85.61,.38,-.15, -.12,.18,.05), (42,-86.38,-.26,.21, .06,-.14,-.08),
           (53,-86.29,-.23,.27, .04,-.1,-.06), (64,*REST)]
}
# Slide the eye down the raked socket before the upper and lower leaves
# part. Each leaf has a second, small rotation around its existing pivot.
CLOSED = (0,0,0,0,0)
OPEN = (-1.20,.51,-.35,3.8,-3.2)
LIDS = {
    CHARGE: [(0,*CLOSED), (6,-.18,0,0,0,0), (11,-.66,.08,-.02,.4,-.3),
             (17,-.94,.19,-.14,1.2,-.8), (22,-1.02,.27,-.19,2.1,-1.5),
             (27,-.97,.17,-.11,1.2,-1), (37,-1.16,.41,-.26,3,-2.5),
             (45,-1.11,.32,-.23,2.4,-1.9), (54,-1.18,.48,-.33,3.5,-2.6),
             (60,-1.15,.42,-.29,3,-2.1), (67,*OPEN), (72,*OPEN)],
    CUT: [(0,*OPEN), (8,*OPEN), (14,-1.22,.54,-.38,4,-3.5),
          (16,-1.10,.24,-.17,1,-1), (21,-1.18,.46,-.29,2.7,-2.2),
          (28,-1.09,.36,-.19,2,-1.7), (38,-.79,.14,-.06,.8,-.6),
          (46,-.40,.02,0,0,0), (54,*CLOSED), (84,*CLOSED)]
}


def inbetweens(knots):
    """Sample a monotone Hermite arc. Rest at endpoints and direction changes."""
    table = np.array(knots, float)
    times, vals = table[:,0], table[:,1:]
    duration = np.diff(times)[:,None]
    rate = np.diff(vals,axis=0) / duration
    slopes = np.zeros_like(vals)
    a, b = rate[:-1], rate[1:]
    np.divide(2*a*b, a+b, out=slopes[1:-1], where=a*b > 0)
    result = []
    for i, span in enumerate(duration[:,0]):
        u = np.arange(int(span))[:,None] / span
        s = u*u*(3-2*u)
        result.extend((1-s)*vals[i] + s*vals[i+1] +
                      span*u*(1-u)*((1-u)*slopes[i] - u*slopes[i+1]))
    return np.vstack([result, vals[-1]])


def animate(model):
    bones = {g["name"]:g["uuid"] for g in model["groups"]}
    rake = np.radians(23.)
    up = np.array([0, np.sin(rake), -np.cos(rake)])
    model["animations"] = []
    for name, poses in ROOT_POSES.items():
        root = inbetweens(poses)
        end = len(root)-1
        tracks = {}

        def track(bone, channel, samples):
            tr = tracks.setdefault(bones[bone], dict(name=bone,type="bone",keyframes=[]))
            for f, row in enumerate(samples):
                xyz = dict(zip("xyz", (str(round(float(x),7)) for x in row)))
                tr["keyframes"].append(dict(channel=channel, time=f/FPS, interpolation="linear",
                    uuid=uid(f"{name}/{bone}/{channel}/{f}"), data_points=[xyz]))

        if name == CHARGE:
            # Braced pulses, an uneven two-handed shudder, then a dead stop.
            f = np.arange(end+1)
            amp = np.interp(f,[0,13,21,26,39,47,57,66,70,72],[0,0,.31,.1,.65,.26,.9,1,.4,0])
            twist = np.sin(1.69*f) + .43*np.cos(2.32*f)
            lag = np.sin(1.69*f-1.1)
            root += amp[:,None]*np.column_stack((.89*twist,.36*lag,.48*lag,
                                                  .089*lag,.115*twist,-.08*twist))
        track("fatalis_gs", "position", root[:,3:])
        track("fatalis_gs", "rotation", root[:,:3])
        if name in LIDS:
            eye = inbetweens(LIDS[name])
            for i, bone in enumerate(("eye_cradle","upper_lid","lower_lid")):
                track(bone, "position", eye[:,i,None]*up)
                if i:
                    track(bone, "rotation", eye[:,i+2,None]*[1,0,0])
        model["animations"].append(dict(name=name, uuid=uid(name), snapping=FPS,
            loop="loop" if name in (CARRY,IDLE) else "hold", length=end/FPS, override=True,
            blend_weight=page_driver(name), animators=tracks))


def read_maps():
    return {k: np.asarray(Image.open(OUT / (k+".png"))) for k in (*tex.CHANNELS,"mer")}


def read_strip():
    return np.asarray(Image.open(OUT / "emissive_anim.png")).reshape(8, SIZE, SIZE, 3)


def basis(direction=(1,0,0), roll=0, up=(0,0,-1)):
    return fast.matrix_zyx(0,0,-roll) @ np.array(fast.build_camera_basis(np.array(direction,float), up))


def pose(scene, clip, frame, transform, follow=False):
    """Either leave the camera in the world or ride the grip (material studies)."""
    t = frame/FPS
    quads, points = scene.collect_quads(clip, t)
    offset = np.zeros(3)
    if follow:
        root = scene.clips[clip]["fatalis_gs"]
        transform = transform @ fast.matrix_zyx(*fast.eval_channel(root["rotation"], t, [] )).T
        offset = np.array(fast.eval_channel(root["position"], t, []))
    return [((p-offset) @ transform.T, uv, i) for p,uv,i in quads], (points-offset) @ transform.T


def flat(scene, clip, f, size, view, bg, follow=False, crop=None, fixed=None, margin=1.075, aa=1.5):
    q,p = pose(scene,clip,f,view,follow)
    if crop:
        u,h,span = crop
        center = view @ np.array([0,u-8.3,-h])
        fixed = center + np.array([[-span/2,0,0],[span/2,0,0]])
        margin = 1
    # The standalone fast previewer expects linear time, not a MoLang page.
    shot = dict(res=[int(aa*n) for n in size], margin=margin, view="south",
                t=(page_at(clip,f)+.25)/HZ)
    frame = fast.rasterize_scene(scene,q,p,shot,bg_rgb=bg,fixed_pts=fixed)
    return frame.resize(size,Image.Resampling.LANCZOS)


def cyclorama(w,h):
    """Two broad studio pools on a smoked, warm grey sweep."""
    y,x = np.ogrid[:h,:w]
    u,v = x.astype(np.float32)/w, y.astype(np.float32)/h
    wall = np.exp(-((u-.27)/.47)**2 - ((v-.34)/.54)**2)
    bounce = np.exp(-((u-.64)/.36)**2 - ((v-.67)/.51)**2)
    sweep = np.exp(-((v-.62+.45*(u-.47))/.42)**2)
    rgb = ([11,10,13] + wall[...,None]*[72,74,80] +
           (bounce*sweep)[...,None]*[123,102,80] + sweep[...,None]*[15,15,14])
    return np.float32((rgb/255)**2.2)


def in_window(quads, cam, w, h):
    """Cull off-screen faces before the supplied rasterizer builds macro crops."""
    for face in quads:
        xy = (face[0] @ cam[0] + cam[1])[:,:2]
        if (xy.max(0) >= 0).all() and (xy.min(0) < [w,h]).all():
            yield face


def studio(scene, maps, strip, size, direction, roll, f=72, crop=None, aa=1.25):
    view = basis(direction, roll)
    q,_ = pose(scene, CHARGE, f, view, True)
    w,h = [int(n*aa) for n in size]
    cam = pbr.camera([0,0,1], q, w,h,1.078)
    if crop:
        u,z,span = crop
        center = view @ np.array([0,u-8.3,-z])
        mat = np.diag([w/span,-w/span,1])
        cam = mat, [w/2,h/2,0] - center @ mat
        visible = in_window(q,cam,w,h)
    else:
        visible = q
    mask, hits = pbr.raster(visible,cam,w,h)
    heat = strip[page_at(CHARGE,f)]
    # Direct and shadowed GGX contribution from the supplied previewer.
    radiance, emit = pbr.shade(q,hits,cam[0][:,2],dict(maps,emissive=heat),np.array([0.,0.,500.]))
    position, geo = hits[:,:3], hits[:,11:14]
    x,y = hits[:,3:5].astype(int).T
    n = pbr.unit(np.einsum("ni,nij->nj", maps["normal"][y,x]/127.5-1,hits[:,5:].reshape(-1,3,3)))
    # Narrow upper softbox and warm lower card. Contact shadows keep the
    # troughs between the plates dark even in near-broadside light.
    sky = pbr.visibility(q,position,geo,pbr.unit(np.array([-.33,1,.28])))
    low = pbr.visibility(q,position,geo,pbr.unit(np.array([.47,-1,.29])))
    shade = .32+.35*sky+.23*low
    metal = maps["metallic"][y,x,None]/255
    gloss = 1-maps["roughness"][y,x,None]/255
    edge = pbr.dot(n, np.array([-.31,.82,.48]))**7 * sky
    warm = pbr.dot(n, np.array([.17,-.92,.35]))**5 * low
    response = (gloss**2)*(.45+.44*metal)
    rgb = (radiance-emit*1.55)*shade*[.93,.99,.97] + emit*1.32
    rgb += response * (edge*[1.28,1.24,1.39] + warm*[.97,.77,.56])
    # Grazing reflection of a long strip across the worn lip of the blade.
    rolloff = pbr.dot(n, np.array([-.62,.08,.78]))**6
    rgb += (metal**3)*gloss*(.13+.46*rolloff)*sky*[.71,.66,.60]
    wet = gloss[:,0] > .8
    pupil = wet & (maps["albedo"][y,x,0] == 1)
    catch = pbr.unit(view[:,0] + [-.029,.046,0])
    rgb[wet] += (.96*pbr.dot(n[wet],catch)**2300 * emit[wet,:1])*[.81,.89,1.]
    iris = view @ np.array([0,21.23-8.3+.21,2.03])
    heat_dist = ((position-iris)**2).sum(1,keepdims=True)
    rgb += (.038*np.exp(-heat_dist/5)) * [1,.11,.015] * (page_at(CHARGE,f)/7)
    bg = cyclorama(w,h)
    bg[mask] = rgb
    glow = np.zeros((h,w),np.uint8)
    glow[mask] = np.rint(emit[:,0]*255)
    for width, power in ((.21,.19),(.92,.075)):
        halo = Image.fromarray(glow).filter(ImageFilter.GaussianBlur(width*cam[0][0,0]))
        bg += (np.asarray(halo,dtype=np.float32)*(power/255))[...,None]*[1,.14,.015]
    ink = np.zeros_like(mask)
    ink[mask] = pupil
    bg[ink] = [0.0004,0.00013,0.0002]
    upper = np.maximum(bg-.59,0)
    mapped = np.minimum(.59,bg)+.41*upper/(upper+.41)
    srgb = np.where(mapped <= .0031308,12.92*mapped,1.055*mapped**(1/2.4)-.055)
    return Image.fromarray(np.rint(255*srgb).astype(np.uint8)).resize(size,Image.Resampling.LANCZOS)


def inspect_project(scene, tiles, active):
    m, base = scene.bb, json.loads(W1.read_text())
    assert m["outliner"] == base["outliner"] and m["groups"] == base["groups"]
    def shape(model):
        return [{k:v for k,v in cube.items() if k != "faces"} for cube in model["elements"]]
    assert shape(m) == shape(base)
    assert len(scene.elements) == 415 and len(scene.groups) == 16
    uv = {(e["name"],side):face["uv"] for e in m["elements"] for side,face in e["faces"].items()}
    maps, strip = read_maps(), read_strip()
    stats = tex.audit_deai_textures(tiles, uvs=uv, atlas=maps)
    assert np.array_equal(maps["mer"], np.dstack([maps["metallic"],strip[0].max(2),maps["roughness"]]))
    used = np.zeros((SIZE,SIZE),bool)
    pad_mask = np.zeros_like(used)
    for key,(x,y,u,v) in uv.items():
        used[y:v,x:u] = True
        padded = pad_mask[y-PAD:v+PAD, x-PAD:u+PAD]
        assert not padded.any()
        padded[:] = True
    totals = stats["materials"].values()
    quiet = 0
    for tile in tiles.values():
        rgb = tile.maps["albedo"][:,:,:3]
        values = (rgb[:,:,None] == tex.RECIPES[tile.material].palette).all(3).argmax(2)
        quiet += np.count_nonzero(np.abs(values - np.bincount(values.ravel()).argmax()) <= 1)
    least = min(d["min_face_quiet_pct"] for d in totals)
    assert least >= 55
    stats.update(pixels_per_bb=DENSITY, padding_px=PAD, quiet_pixels=quiet,
                 quiet_pct=round(100*quiet/used.sum().item(),4), min_face_quiet_pct=least,
                 cubes=len(scene.elements), bones=len(scene.groups), meshes=0,
                 w1_geometry_preserved=True,
                 dimensions_bb=np.ptp(scene.collect_quads()[1],axis=0).round(6).tolist())

    # Inspect the actual output, including the unpadded flipbook faces and
    # both the MER and non-PBR masks in the saved project.
    allowed = np.zeros_like(strip,dtype=bool)
    eye, dorsal = np.zeros_like(used), np.zeros_like(used)
    moving = {}
    for texture in m["textures"][4:]:
        png = base64.b64decode(texture["source"].split(",")[1])
        layer = np.array(Image.open(BytesIO(png)))
        key = texture["pbr_channel"]
        moving[key] = layer.reshape(8,SIZE,SIZE,*layer.shape[2:])
    for name, side in active:
        x,y,u,v = uv[name,side]
        assert side in SIDE
        if name.startswith("eye_cradle_"):
            assert name[11:] in EYE_INK
            eye[y:v,x:u] = True
        else:
            assert name.startswith("dorsal_spines_haunch_") and int(name[-1]) in FISSURES
            dorsal[y:v,x:u] = True
        for i in range(8):
            surface = strip[i,y:v,x:u]
            assert tex.pixel_defects(surface,"emissive") == (0,0)
            for channel, layers in moving.items():
                assert tex.pixel_defects(layers[i,y:v,x:u],
                                         "albedo" if channel=="color" else channel) == (0,0)
            paste(allowed[i],uv[name,side],live_paint((name,side),surface.shape[:2],i)>0)
    assert not maps["emissive"].any() and not strip[0].any()
    assert tex.pixel_defects(strip.reshape(-1,SIZE,3),"emissive") == (0,0)
    leaks = np.count_nonzero((strip>0) & ~allowed)
    intensity = strip.max(3)
    assert not leaks and np.array_equal(moving["mer"][:,:,:,1],intensity)
    assert np.array_equal(moving["color"][:,:,:,3]==32,intensity>0)
    per_eye = np.count_nonzero(intensity[:,eye],axis=1).tolist()
    per_spine = np.count_nonzero(intensity[:,dorsal],axis=1).tolist()
    assert not any(per_spine[:7]) and per_spine[7] and all(per_eye[1:])
    stats["emission"] = dict(frames=8, fps=HZ, non_glowing_leaks=int(leaks),
        cold_pixels=int(np.count_nonzero(intensity[0])), eye_texels_by_page=per_eye,
        dorsal_texels_by_page=per_spine, flipbook_checkers=0, flipbook_orphans=0)

    ends = {}
    scale_count = 0
    for anim in m["animations"]:
        assert anim["snapping"] == FPS
        clip = anim["name"]
        ends[clip] = round(anim["length"] * FPS)
        for tr in anim["animators"].values():
            for kf in tr["keyframes"]:
                f = kf["time"] * FPS
                assert abs(f-round(f)) < 1e-6
                scale_count += kf["channel"] == "scale"
        if clip in (CARRY, DRAW, IDLE):
            assert all(page_at(clip,f)==0 for f in range(ends[clip]+1))
    edges = [(CARRY,DRAW),(DRAW,IDLE),(DRAW,CHARGE),(IDLE,CHARGE),
             (CHARGE,CUT),(CUT,IDLE),(CUT,CHARGE)]
    def seam(a,b):
        v = scene.collect_quads(a,ends[a]/FPS)[1]
        w = scene.collect_quads(b,0)[1]
        assert page_at(a,ends[a]) == page_at(b,0)
        return float(np.linalg.norm(v-w,axis=1).max())
    joins = {f"{a} -> {b}":seam(a,b) for a,b in edges}
    loops = {name:seam(name,name) for name in (IDLE,CARRY)}
    assert not scale_count and max(joins.values())==0 and max(loops.values())<=1e-6
    stats["animation"] = dict(fps=FPS, end_frames=ends, scale_tracks=scale_count,
                              max_vertex_delta_bb=joins, loop_delta_bb=loops)
    write_json(PROOF / "deai_metrics.json",stats)
    return stats


INK = (28,25,30)
PAPER, BONE_WHITE, ASH = (213,208,199), (233,229,220), (191,187,181)
RED = (133,41,37)
WORLD = (0,1,0)


def font(size, style):
    mac = Path("/System/Library/Fonts")
    files = {"title": ("Supplemental/Baskerville.ttc","DejaVuSerif.ttf"),
             "small": ("Menlo.ttc","DejaVuSansMono.ttf"),
             "label": ("Supplemental/Arial Bold.ttf","DejaVuSans-Bold.ttf")}
    local, portable = files[style]
    try:
        return ImageFont.truetype(str(mac / local),size)
    except OSError:
        return ImageFont.truetype(portable,size)


def label(sheet, x,y, msg, size=27, style="small", color=INK, right=False):
    ImageDraw.Draw(sheet).text((x,y),msg,fill=color,font=font(size,style),anchor="rm" if right else "lm")


def board(height, title, info):
    sheet = Image.new("RGB",(3200,height),INK)
    label(sheet,54,48,"30    /    FATALIS        +        GREAT SWORD",26,color=(219,167,122))
    label(sheet,52,117,"Black Fatalis Blade",84,"title",BONE_WHITE)
    label(sheet,3148,66,title,39,"label",BONE_WHITE,True)
    label(sheet,3148,124,info,26,"small",PAPER,True)
    return sheet


def caption(sheet, x,y, width, title, note, bg):
    ImageDraw.Draw(sheet).rectangle((x,y,x+width-1,y+67),fill=bg)
    label(sheet,x+32,y+37,title,29,"label")
    label(sheet,x+width-33,y+37,note,23,"small",RED,True)


def showcase(scene, maps, strip):
    sheet = board(2530,"FORM & MATERIAL","415 CUBES    /    16 BONES    /    56.81 BB")
    for i,(side, f, bg, name) in enumerate([
            (1,0,BONE_WHITE,"Dormant"), (-1,72,PAPER,"Awakened")]):
        y = 180 + i*635
        caption(sheet,0,y,2080,name,("+X" if side==1 else "−X")+"    /    BROADSIDE",bg)
        shot = flat(scene,CHARGE,f,(2080,563),basis((side,0,0)),bg, True)
        sheet.paste(shot,(0,y+68))
        title = "Guard hollow" if not i else "Evil Eye"
        caption(sheet,2084,y,1116,title,"COLD" if not i else "LEVEL III",bg)
        shot = studio(scene,maps,strip,(1116,563),(1,-.025,-.04),0,f,(21.23,-2.5,10.2))
        sheet.paste(shot,(2084,y+68))
    for x,width,title,note,crop,angle in [
        (0,1610,"Stepped spines","CHARRED SCALE",(31.7,2.54,24.8),(1,-.29,-.64)),
        (1614,1586,"Flanged crown & grip","ASH BONE    /    CRIMSON SINEW",(9.12,0,20.5),(1,-.1,.14))]:
        caption(sheet,x,1450,width,title,note,ASH)
        shot = flat(scene,CHARGE,72,(width,484),basis(angle),ASH,True,crop)
        sheet.paste(shot,(x,1518))
    for x,angle,title,note in [(0,(0,0,-1),"Dorsal profile","−Z"),(1602,(0,0,1),"Cutting edge","+Z")]:
        caption(sheet,x,2006,1598,title,note,BONE_WHITE)
        shot = flat(scene,CHARGE,0,(1598,192),basis(angle,0,(1,0,0)),BONE_WHITE,True)
        sheet.paste(shot,(x,2074))
    # The shoulder panel keeps the world axes from the draw animation.
    caption(sheet,0,2270,1060,"Shoulder rest","DRAW    /    F40",PAPER)
    sheet.paste(flat(scene,DRAW,40,(1060,192),basis((1,0,0),0,WORLD),PAPER),(0,2338))
    caption(sheet,1064,2270,2136,"Recessed crescent","SMOKED IRON",ASH)
    sheet.paste(flat(scene,CHARGE,0,(2136,192),basis((1,0,.09)),ASH,True,(34,-3.42,23.3)),(1064,2338))
    sheet.save(PROOF / "showcase_sheet.png")


def motion(scene):
    sheet = board(2490,"THE TRUE CHARGED SLASH","24 FPS    /    GRIP & GUARD STUDIES")
    def row(y,height,title,subtitle,stops,view,bg,crop=None,lock_y=False):
        label(sheet,45,y+36,title,33,"label",BONE_WHITE)
        label(sheet,3155,y+36,subtitle,24,"small",(219,167,122),True)
        y += 70
        # Keep scale consistent, centering each full pose. Socket strip stays
        # registered to the unmoving orbital frame through both clips.
        frames = [pose(scene,c,f,view)[1] for c,f,_ in stops]
        span = np.max([np.ptp(v,axis=0) for v in frames],axis=0)
        if lock_y:
            ys = np.vstack(frames)[:,1]
            span[1] = np.ptp(ys)
            center_y = (ys.max()+ys.min())/2
        for i,(clip,f,title) in enumerate(stops):
            x = 3200*i//len(stops)
            width = 3200*(i+1)//len(stops)-x-4
            mid = (frames[i].min(0)+frames[i].max(0))/2
            if lock_y:
                mid[1] = center_y
            shot = flat(scene,clip,f,(width,height-68),view,bg, crop is not None,crop,
                        np.array([mid-.5*span,mid+.5*span]),1.06)
            sheet.paste(shot,(x,y))
            caption(sheet,x,y+height-68,width,title,f"F{f:02}",bg)
    row(180,438,"I     Draw","BACK CARRY   /   UNSHEATHE TO SHOULDER",[
        (CARRY,0,"Sheathed"), (DRAW,12,"Lift"), (DRAW,20,"Turn"),
        (DRAW,27,"Clear"), (DRAW,40,"Settle")],basis((1,.12,.69),0,WORLD),PAPER)
    row(688,511,"II    Brace","DORMANT   /   CHARGE",[
        (IDLE,0,"Shoulder"), (CHARGE,22,"Level I"), (CHARGE,44,"Level II"),
        (CHARGE,72,"Level III")],basis((1,0,0),0,WORLD),BONE_WHITE)
    row(1269,355,"III   The Evil Eye","LOCKED TO THE GUARD    /    CHARGE  →  SLASH",[
        (CHARGE,0,"Cold"), (CHARGE,17,"Wake"), (CHARGE,44,"Focus"), (CHARGE,72,"Slit"),
        (CUT,37,"Fade"), (CUT,54,"Sealed")],basis(),ASH,(21.23,-2.5,8.95))
    row(1694,726,"IV   Cleave & recoil","TRUE CHARGED SLASH    /    RETURN TO IDLE",[
        (CUT,3,"Load"), (CUT,9,"Overhead"), (CUT,14,"Impact"), (CUT,18,"Recoil"),
        (CUT,21,"Second hit"), (CUT,84,"Recover")],basis((1,0,.07),0,WORLD),PAPER,lock_y=True)
    sheet.save(PROOF / "morph_strip.png")


def channels_sheet(scene,maps,strip):
    sheet = board(2202,"SURFACE CHANNELS","704 × 704    /    4 PX PER BB    /    2 PX PADDING")
    w,h = 1598,466
    q,_ = pose(scene,CHARGE,72,basis(),True)
    cam = pbr.camera([0,0,1],q,w*2,h*2,1.06)
    mask,hits = pbr.raster(q,cam,w*2,h*2)
    x,y = hits[:,3:5].astype(int).T
    for i,(key,title,note) in enumerate([
            ("albedo","Albedo","COLD   /   sRGB"), ("normal","Normal","OPENGL   /   +Y"),
            ("height","Height","118–136   /   EXPANDED"), ("roughness","Roughness","LINEAR"),
            ("metallic","Metallic","LINEAR"), ("emissive","Emission","LEVEL III   /   sRGB")]):
        col,row = i%2*1602,180+(i//2)*538
        caption(sheet,col,row,w,title,note,BONE_WHITE)
        panel = np.full((h*2,w*2,3),PAPER if i != 5 else (36,31,34),np.uint8)
        sample = strip[7,y,x] if i == 5 else maps[key][y,x]
        if key == "height":
            sample = np.rint((sample.astype(float)-118)*(255/18)).clip(0,255)
        panel[mask] = sample[:,None] if sample.ndim == 1 else sample[:,:3]
        sheet.paste(Image.fromarray(panel).resize((w,h),Image.Resampling.LANCZOS),(col,row+68))
    label(sheet,36,1831,"Eye emission",31,"label",BONE_WHITE)
    label(sheet,3165,1831,"8 PAGES   /   10 FPS   /   FIXED LIDS",24,"small",(219,167,122),True)
    close = basis()
    mat = np.diag([94,-94,1])
    offset = [396/2,250/2,0] - (close @ [0,21.45-8.3,2.02]) @ mat
    quads = in_window(q,(mat,offset),396,250)
    mask,hits = pbr.raster(quads,(mat,offset),396,250)
    x,y = hits[:,3:5].astype(int).T
    for i in range(8):
        panel = np.full((250,396,3),ASH,np.uint8)
        pigment = maps["albedo"][y,x,:3]*.62
        panel[mask] = np.where(strip[i,y,x].any(1)[:,None],strip[i,y,x],pigment)
        sheet.paste(Image.fromarray(panel),(400*i,1874))
        label(sheet,400*i+22,2162,f"0{i}",26,"small",PAPER)
    sheet.save(PROOF / "pbr_channels_sheet.png")


def previews():
    scene, maps, strip = fast.BBScene(MODEL), read_maps(), read_strip()
    studio(scene,maps,strip,(2560,1240),(1,-.25,-.24),14).save(PROOF / "pbr_hero.png")
    print("Studio proof saved",flush=True)
    showcase(scene,maps,strip)
    channels_sheet(scene,maps,strip)
    motion(scene)


def document(stats):
    preview_names = ["pbr_hero", "showcase_sheet", "morph_strip", "pbr_channels_sheet"]
    ends = stats["animation"]["end_frames"]
    metadata = dict(
        id="30", folder="30_Fatalis_GS", name_en="Black Fatalis Blade", name_zh="黑龙大剑",
        monster="Fatalis", game="Monster Hunter World: Iceborne", weapon_class="Great Sword",
        family="Wave_B_Legends", version="v3", status="w2_ready_for_review",
        w1_blind_audit_score=9.8, cubes=stats["cubes"], bones=stats["bones"], meshes=0,
        dimensions_bb=stats["dimensions_bb"], grip_bb=10.70, dorsal_spines=9,
        source="Source/build_fatalis_gs_v3.py", bbmodel="Model/Fatalis_GS.bbmodel",
        animations=list(ends), fps=FPS, animation_end_frames=ends, loops=[CARRY,IDLE],
        resolution=dict(width=SIZE,height=SIZE), pixels_per_bb=DENSITY, padding_px=PAD,
        texture_channels=list(tex.CHANNELS),
        texture_paths={k:f"Textures/{k}.png" for k in tex.CHANNELS},
        packed_texture="Textures/mer.png", normal_convention="OpenGL +Y",
        flipbook=dict(path="Textures/emissive_anim.png", frames=8, fps=HZ,
                      orientation="vertical",cold_index=0,peak_index=7,
                      blockbench=dict(driver="preview.texture_frame", flipbook_textures_in_animation=False),
                      tick_rule="floor(seconds * 10), starting at zero in each clip",
                      frame_order={c:[page_at(c,tick*FPS/HZ) for tick in range(f*HZ//FPS+1)]
                                   for c,f in ends.items()}),
        audit="Preview/deai_metrics.json", previews=[f"Preview/{k}.png" for k in preview_names],
        live_blockbench_validated=False)
    write_json(ROOT/"weapon.json",metadata)
    (ROOT/"README.md").write_text(f"""# 30 · Black Fatalis Blade

Fatalis · Great Sword · Monster Hunter World: Iceborne

[Blockbench model](Model/Fatalis_GS.bbmodel) · [Showcase](Preview/showcase_sheet.png) · [Motion](Preview/morph_strip.png) · [Channels](Preview/pbr_channels_sheet.png) · [Audit](Preview/deai_metrics.json)

![Awakened Black Fatalis Blade](Preview/pbr_hero.png)

## Playback

**For synchronized eye playback, turn off Play Flipbook Textures in Animation in Blockbench’s Preview settings.** Stop independent texture playback and play one clip at a time in Animate. The global flipbook clock overrides clip timing when enabled, so its fallback holds the cold page.

The grip centre is the root. The unposed blade extends along +Y with the spine toward −Z. Look from +X for the shoulder and overhead cut.

| Clip | Frames at 24 fps | Action |
|---|---|---|
| `sheathed_back` | 0–48 | Loop on the diagonal back carry with the socket empty. |
| `unsheathe_shoulder` | 0–40 | Lift clear, turn the edge up and settle the blade behind the hand. |
| `idle_dormant` | 0–64 | Loop on a slight rise and fall at the shoulder. |
| `charge_lv1_to_lv3` | 0–72 | Brace through three pulses. The eye descends, both lids peel back and the pupil contracts. Hold F72 for full charge. |
| `true_charged_slash` | 0–84 | Release from F72 of charge. Pass overhead at F9, hit at F14, recoil at F18 and slam again at F21. The lids close by F54 before the return to shoulder. |

Draw ends at the shared idle and charge start. Slash ends there too. The [W1 project](Model/Fatalis_GS_W1.bbmodel) and [9.8/10 silhouette study](Preview/w1_silhouette_sheet.png) remain separate. W2 retains all 415 cubes, 16 bones, pivots and parent links, including the oval opening, nine dorsal spines and 10.70 BB grip.

## Surface and emission

The official render guided the dark scale flats and worn, smoked iron edge. Ash bone surrounds the crimson grip. The shoulder profile guided the nearly level, edge-up rest. The guard stays open beneath the awakened eye. The physical pupil is a fixed black slit. Painted shadows around it narrow on successive iris pages, without scaling the rig.

The {SIZE} × {SIZE} atlas uses 4 px/BB rounded to whole texels and {PAD} px of replicated padding on each edge. [Albedo](Textures/albedo.png) and [emission](Textures/emissive.png) use sRGB. [Height](Textures/height.png) supplies the [OpenGL +Y normals](Textures/normal.png). [MER](Textures/mer.png) stores [metallic](Textures/metallic.png), maximum cold emission and [roughness](Textures/roughness.png) in RGB.

The static emission map and page zero are black. The [vertical RGB strip](Textures/emissive_anim.png) holds eight emission pages. Pages 1–6 illuminate only the eye. Page 7 adds a few hairline embers beneath the dorsal hooks during the peak hold, including the first three frames of the slash before release. Nothing glows along the cutting edge.

The embedded animated material combines the underlying colour with fullbright alpha on hot texels and matching MER, height and normal pages. Each clip's MoLang blend expression sets `variable.fatalis_page` and returns unit weight. The project's `preview.texture_frame` reads that page. For an external player, index the clip's `flipbook.frame_order` in [weapon.json](weapon.json) at `floor(seconds × 10)`, resetting time per clip. Sample the corresponding page of the strip with the same UVs. Clamp at the final entry on holds.

## Rebuild and checks

Run `/usr/bin/python3 Source/build_fatalis_gs_v3.py` with Python 3.9+, NumPy and Pillow. Use `--export` for assets, metrics and documentation or `--preview` for the four PNG proofs. The builder reads the W1 model and uses the three supplied Python modules in `_inputs/`. All previews use the CPU rasterizers. No Blender renders were used.

The supplied texture audit measured {stats['faces']:,} faces, {stats['texels']:,} unpadded texels and {stats['quiet_pct']}% quiet coverage, with a {stats['min_face_quiet_pct']}% minimum per face. UV overlap, checkerboard, orphan and emission leak counts are zero. The minimum UV determinant is {stats['min_uv_det']} px². Reloaded vertices agree exactly at seven clip joins and two loop seams. There are no scale tracks. Live Blockbench playback and the W2 art review remain unverified.
""",encoding="utf-8")


def export():
    model = json.loads(W1.read_text())
    tiles = paint(model)
    rects = pack(model,tiles)
    maps = atlas(tiles,rects)
    strip, active = flipbook(model,tiles,rects)
    embed(model,maps,dynamic_maps(maps,strip,active,rects))
    animate(model)
    write_json(MODEL,model)
    stats = inspect_project(fast.BBScene(MODEL),tiles,active)
    document(stats)
    print(f"{stats['cubes']} cubes, {stats['bones']} bones, {stats['faces']} faces, "
          f"{stats['quiet_pct']}% quiet. Saved {MODEL.name}",flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--export",action="store_true",help="Skip the four preview images")
    mode.add_argument("--preview",action="store_true",help="Use the existing model and textures")
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True)
    PROOF.mkdir(exist_ok=True)
    if not args.preview:
        export()
    if not args.export:
        previews()

