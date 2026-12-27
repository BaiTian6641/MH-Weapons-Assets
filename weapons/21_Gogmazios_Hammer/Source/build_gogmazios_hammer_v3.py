#!/usr/bin/env python3
"""Bound Admonition · W2. Build the five standalone Free projects and proof sheets.

Run with /usr/bin/python3 -B Source/build_gogmazios_hammer_v3.py
Dependencies: NumPy, Pillow, the W1 project and the three armory helpers.
"""
import argparse
import base64
import copy
import io
import hashlib
import json
import math
from pathlib import Path
import shutil
import sys
import uuid

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "_inputs" if (ROOT / "_inputs").exists() else ROOT.parents[1] / "tools"))
import deai_mc_tex as ink
import preview_bbmodel_fast as fast
import preview_pbr as studio

NAME = "Gogmazios_Hammer"
BASE = ROOT / "Model" / (NAME + "_W1.bbmodel")
FINAL = ROOT / "Model" / (NAME + ".bbmodel")
TEX, PROOF = ROOT / "Textures", ROOT / "Preview"
FPS, DENSITY, PAD, GAP = 24, 4, 2, 2
IDLE, CHARGE, LOOP, SLAM, COOL = CLIPS = (
    "idle_dormant", "charge_lv1_to_lv3", "power_charge_loop",
    "crushing_slam_release", "cooldown_retract")
DURATION = dict(zip(CLIPS, [96, 84, 48, 44, 40]))
ELEMENTS = {
    # Two banked coals, three molten steps, two incandescent chips.
    "fire_blast":   "78170c ab2c0b d83908 f2600c ff8819 ffce62 fff4bc",
    "dragon_violet":"4a167a 7621a4 9023d6 b644f2 d567ff e8a0ff f9d7ff",
    "thunder_gold": "733409 9b5307 ce7d06 f6ab0c ffcd22 ffe376 fffbb1",
    "ice_cyan":     "113c69 155c8a 1086bb 12b6e0 46def7 88efff d1fcff",
    "poison_green": "314e0b 517c0b 79aa0f 9bce1d bce836 d7fa69 edffa0",
}
PULSE = (.94, .98, 1., .97, .91, .86, .84, .88)
SIDES = ("front", "rear")
IRON, INDIGO, GOLD, LEATHER, HIDE = (
    "oiled_iron", "abyss_indigo", "tarnished_gold", "charred_leather", "oil_slate_hide")
ink.RECIPES[HIDE] = ink.Recipe("151b22 202932 2d3942 3a4851 495b61 617275 738383 333532",
                               (151, 197), (5, 24), 40, (2,))
for name, colors in ELEMENTS.items():
    ink.RECIPES[name] = ink.Recipe(colors, (91, 130), (0, 0), 100)
    ink.EMISSIVES.add(name)
PRIMARY = "fire_blast"


def uid(name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "gogma/21/final/" + name))


def dump(path, obj, readable=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2 if readable else None,
                               separators=None if readable else (",", ":")) + "\n", encoding="utf8")


def project(element):
    return ROOT / "Variants" / f"{NAME}_{element}.bbmodel"


def rig():
    """Retain W1 pivots. Only the recessed inserts and piston rods need new geometry."""
    bb = json.loads(BASE.read_text())
    bb.update(name="Bound Admonition", model_identifier="gogmazios_hammer")
    groups = {b["uuid"]: b for b in bb["groups"]}
    nodes = {}

    def visit(items):
        for item in items:
            if isinstance(item, dict):
                nodes[groups[item["uuid"]]["name"]] = item["children"]
                visit(item["children"])
    visit(bb["outliner"])

    def add(name, pivot, parent):
        bone = dict(name=name, origin=pivot, uuid=uid(name), rotation=[0, 0, 0],
                    visibility=True, export=True, autouv=0, isOpen=False)
        bb["groups"].append(bone)
        nodes[name] = []
        nodes[parent].append(dict(uuid=bone["uuid"], isOpen=False, children=nodes[name]))

    for i, y in enumerate((8.4, 9.64, 10.88), 1):
        add(f"piston_{i}", [0, y, 0], "pommel_crook")
    for side, s in zip(SIDES, (1, -1)):
        add(side+"_incandescent", [0, 36, s*4.2], side+"_hot_core")
    owners = {key: n for n, children in nodes.items() for key in children if isinstance(key, str)}
    materials, bands = {}, {}
    hot_count = dict.fromkeys(SIDES, 0)

    def bury(e, offset):
        for field in ("origin", "from", "to"):
            e[field][0] = round(e[field][0] - 1.05, 6)
            e[field][2] = round(e[field][2] - offset, 6)

    for e in list(bb["elements"]):
        key, n = e["uuid"], e["name"]
        x, y, z = e["origin"]
        group = owners[key]
        if group == "pommel_crook" and (n.startswith("piston_") or n == "pin_boss"):
            index = round((y-8.4)/1.24)+1
            nodes[group].remove(key)
            nodes[f"piston_{index}"].append(key)
            if n == f"piston_{index}":
                # The hidden part of each rod stays inside the pump housing at full throw.
                e["from"][0] = -.64
                e["origin"][0] = (e["to"][0]-.64)/2
        if e["color"] < 4:
            mat = (IRON, INDIGO, GOLD, LEATHER)[e["color"]]
            if group == "ribbed_neck":
                mat = HIDE
            if n.endswith("_root") or n in ("horn_flank", "rack"):
                mat = IRON
            materials[key] = mat
            continue
        s, side = (1, "front") if z > 0 else (-1, "rear")
        materials[key] = PRIMARY
        if e["color"] == 4:
            bands[key] = 1
            e["name"] = "fissure_wall"
            bury(e, 1.85*s)
        else:
            bands[key] = 2
            i = hot_count[side]
            hot_count[side] += 1
            # A short white heart inside selected bends, below the scute lips.
            if i in (0, 2, 3, 6, 8, 10):
                heart = copy.deepcopy(e)
                heart.update(name="fissure_heart", uuid=uid("heart/"+key))
                size = np.subtract(e["to"], e["from"])*[.72, .79, .7]
                size[0] = max(size[0], .32)
                heart["from"] = (np.array(heart["origin"])-size/2).round(6).tolist()
                heart["to"] = (np.array(heart["origin"])+size/2).round(6).tolist()
                bury(heart, 3.95*s)
                bb["elements"].append(heart)
                nodes[side+"_incandescent"].append(heart["uuid"])
                materials[heart["uuid"]] = PRIMARY
                bands[heart["uuid"]] = 3
            e["name"] = "fissure_mantle"
            bury(e, 2.85*s)
    for group in bb["groups"]:
        if group["name"].endswith("_fire_blast"):
            group["name"] = group["name"].replace("_fire_blast", "_grooves")
        if group["name"].endswith(("_grooves", "_hot_core", "_incandescent")):
            group["origin"] = [0, 36, 0]
    bb["animations"] = [motion(bb, c) for c in CLIPS]
    return bb, materials, bands


def ease(x):
    t = min(1., max(0., x))
    return t*t*(3-2*t)


def sample(f, keys):
    for (a, x), (b, y) in zip(keys, keys[1:]):
        if f <= b:
            return np.asarray(x) + (np.subtract(y, x))*ease((f-a)/(b-a))
    return np.asarray(keys[-1][1])


REST = (0, 0, 0, 0, 0, 0)
LOCK = (-7, -11, 26, .65, 2.8, -.7)
RECOVER = (3, 6, 64, -1.8, 5.9, .8)


def pose(clip, f):
    """The first three tracks are the roll, pitch and swing of the two-hand pivot."""
    u = f/DURATION[clip]
    wave, swell = math.sin(math.tau*u), math.sin(math.pi*u)**2
    travel = np.zeros(3)
    if clip == IDLE:
        root = (1.2*swell, 2.6*wave, 1.35*wave, .16*wave, .31*swell, 0)
        charge = 0.
    elif clip == CHARGE:
        root = sample(f, [(0, REST), (14, (4, 7, -8, .55, .65, 0)),
                          (24, (1, 2, 2, 0, .38, 0)), (39, (-5, -7, 12, -.3, 1.65, .5)),
                          (49, (-3, -3, 7, -.1, 1.2, .3)), (69, (-11, -15, 32, 1, 3.6, -.8)),
                          (76, (-6, -10, 24, .5, 2.6, -.65)), (84, LOCK)])
        charge = float(sample(f, [(0, 0), (17, .87), (21, 1), (28, 1), (44, 2),
                                  (52, 2), (69, 3.08), (75, 2.99), (84, 3)]))
        for i, beat in enumerate((18, 42, 67)):
            travel[i] = float(sample(f, [(0, 0), (beat-8, 0), (beat-2, -.17),
                                         (beat+1, 1.13), (beat+5, .63), (beat+9, .82)]))
    elif clip == LOOP:
        root = np.add(LOCK, [1.5*swell, -2.3*wave, 2.1*wave, .18*wave, .38*swell, 0])
        charge = 3 + .065*math.sin(2*math.tau*u)
        travel[:] = .82 + .065*math.sin(2*math.tau*u)
    elif clip == SLAM:
        # Load backward, accelerate continuously through the arc, arrest on the anvil.
        # Three of the 24 frames around contact span most of the swing.
        root = sample(f, [(0, LOCK), (9, (-19, -23, -12, 3, 7, -3)),
                          (13, (-22, -19, -18, 3.2, 8.7, -3.9)),
                          (20, (0, 0, 110, -5, 7.308026, 1.8)),
                          (21, (.5, 1, 109, -5.1, 7.125548, 1.85)), (22, (1, 2, 108, -5.2, 6.924929, 1.9)),
                          (26, (5, 6, 93, -4, 8.5, 1.6)),
                          (31, (1, 2, 101, -4.1, 7.4, 1.2)), (44, RECOVER)])
        if 13 < f < 20:
            k = ((f-13)/7)**2
            root = np.add((-22,-19,-18,3.2,8.7,-3.9), np.array([22,19,128,-8.2,-1.4,5.7])*k)
        charge = float(sample(f, [(0, 3), (13, 3.06), (19, 3), (20, 3.13),
                                  (23, 2.56), (26, 2.76), (33, 2.3), (44, 2)]))
        for i in range(3):
            travel[i] = sample(f, [(0,.82), (14,.93), (19,.93), (21+i,-.17),
                                    (26+i,.58), (31+i,.28), (44,.34)])
    else:
        root = sample(f, [(0, RECOVER), (7, (6, 9, 57, -1, 6.3, 1.3)),
                          (28, (1, -4, -5, .5, .75, 0)), (34, (0, 1, 1.4, 0, .32, 0)),
                          (40, REST)])
        charge = float(sample(f, [(0, 2), (9, 1.2), (14, 1), (26, 0), (40, 0)]))
        for i in range(3):
            travel[i] = sample(f, [(0, .34), (11-3*i, .34), (16-3*i, -.12), (21-3*i, 0)])
    # Use identical constants at each handoff, including the loop wrap.
    if f in (0, DURATION[clip]):
        state = {IDLE:(0,0), CHARGE:(0,3), LOOP:(3,3), SLAM:(3,2), COOL:(2,0)}[clip][int(f>0)]
        root, charge, travel[:] = {0:(REST,0,0.), 2:(RECOVER,2,.34), 3:(LOCK,3,.82)}[state]
    q = charge/3
    red, amber, white = (ease(charge-i) for i in range(3))
    tracks = {("hammer_root", "rotation"): root[:3], ("hammer_root", "position"): root[3:]}
    moves = {"dorsal_crown": (0, .62*q, 0), "lower_jaw": (0, -.56*q, 0)}
    for i, t in enumerate(travel, 1):
        moves[f"piston_{i}"] = (t, 0, 0)
    for side, s in zip(SIDES, (1, -1)):
        moves.update({
            side+"_scales": (0, 0, s*.23*q),
            side+"_upper_plates": (0, .53*q, s*.12*q),
            side+"_lower_plates": (0, -.39*q, s*.11*q),
            side+"_grooves": (1.05*ease(charge*2), 0, s*(1.85*red+.40*q)),
            side+"_hot_core": (0, 0, s*(1.45*amber+.036*white)),
            side+"_crown_ember": (0, .34*q, s*.11*q),
            side+"_incandescent": (0, .14*white, s*1.375*white),
        })
        # Collapse only the unlit strata into the anvil. A view through the
        # brace cannot see an amber or white layer before its piston catches.
        for level, suffix in enumerate(("_grooves", "_hot_core", "_incandescent")):
            visibility = ease((charge-level)/.53)
            tracks[side+suffix, "scale"] = (visibility,)*3
    tracks.update({(name, "position"): v for name, v in moves.items()})
    return tracks


def motion(bb, clip):
    ids = {b["name"]: b["uuid"] for b in bb["groups"]}
    animators = {}
    frames = [pose(clip, f) for f in range(DURATION[clip]+1)]
    for name, channel in frames[0]:
        track = animators.setdefault(ids[name], dict(name=name, type="bone", keyframes=[]))
        values = np.array([frame[name, channel] for frame in frames]).round(8)
        for f, v in enumerate(values):
            if 0 < f < len(frames)-1 and np.array_equal(v, values[f-1]) and np.array_equal(v, values[f+1]):
                continue
            point = {k: f"{x:.8f}" if x else "0" for k,x in zip("xyz", v)}
            track["keyframes"].append(dict(uuid=uid(f"{clip}/{name}/{channel}/{f}"),
                channel=channel, interpolation="linear", time=f/FPS, data_points=[point]))
    return dict(uuid=uid(clip), name=clip, snapping=FPS, length=DURATION[clip]/FPS,
                override=True, loop="loop" if clip in (IDLE, LOOP) else "hold", animators=animators)


# Paint in a face-local frame with the long axis pointing down the workbench.
# The three curved cuts differ in the shape of the heel and the return of the tip.
RIDGES = (
    [(13,99),(18,76),(32,56),(62,39),(74,25),(77,4)],
    [(2,81),(23,74),(51,54),(58,27),(69,16),(94,6)],
    [(6,99),(13,71),(34,48),(67,38),(85,20),(91,2)],
)
LAPS = (
    [(0,2),(3,3),(6,3),(10,1),(16,0)],
    [(0,0),(4,0),(8,2),(13,3),(16,3)],
    [(0,2),(6,2),(11,1),(14,0),(16,0)],
)


def paint_face(w, h, mat, side, seed, name, band, azimuth):
    vertical = w < h
    a, b = (h, w) if vertical else (w, h)
    brush = ink.Brush(a, b, side, seed)
    base = {IRON:1, INDIGO:3, HIDE:3, LEATHER:2, GOLD:3, PRIMARY:0}[mat]
    if side in ("down", "north") and mat in (INDIGO, HIDE, GOLD):
        base -= 1
    if mat == IRON and side in ("up", "south"):
        base = 2
    brush.dab(np.ones((b,a),bool), base, 127)
    rng = brush.rng

    def stroke(points, chip, depth, size=1):
        # Integer strokes run along the local grain. Keep their cuts in the height field.
        for (x,y),(xx,yy) in zip(points, points[1:]):
            length = max(1, abs(xx-x), abs(yy-y))
            for i in range(length+1):
                col = round(x+(xx-x)*i/length)
                row = round(y+(yy-y)*i/length)
                if 0 <= col < a and 0 <= row < b:
                    brush.tone[row:row+size,col] = chip
                    brush.height[row:row+size,col] = depth

    def mark(points, chip, level, size=1, dx=0, dy=0):
        stroke([(round(x*(a-1)/100)+dx,round(y*(b-1)/100)+dy) for x,y in points],
               chip, level, size)

    if band:
        # Glazed ember walls, amber bed and a short, nearly white vein.
        floor, mid, tip = [(0,0,1), (2,3,4), (4,5,6)][band-1]
        brush.tone[:] = mid
        brush.height[:] = 124+band
        start = rng.randrange(max(1, a//4))
        mark([(0, 16),(31, 16),(58, 32),(98, 28)], floor, 123)
        stroke([(start,b//2),(a//2,b//2),(a-2,max(0,b//2-1))], tip, 130)
    elif mat == INDIGO:
        # Irregular raised shell ridges, worn crest and a cut returning into the foot.
        if b >= 5:
            path = rng.choice(RIDGES)
            mark(path, 2, 124, max(1,b//6), dy=1)
            mark(path, 1, 121)
            mark(path[1:5], 4, 132, max(1,b//9), dy=-max(1,b//8))
            mark(path[2:4], 5, 134, dy=-max(1,b//8))
            if a >= 12 and b >= 9:
                mark([(48,98),(61,78),(77,68),(93,44)], 2, 124)
                mark([(54,97),(69,77),(85,66)], 4, 131)
                mark([(1,28),(22,18),(32,2)], 4, 131)
                # Broad, shallow hammer dents, paired with one lifted edge.
                ox, oy = int(a*.70), int(b*.47)
                stroke([(ox,oy),(ox+2,oy),(ox+3,oy+1)], 2, 121, 2)
                stroke([(ox+1,oy+2),(ox+3,oy+2)], 3, 132)
        elif a >= 4:
            mark([(0,62),(38,62),(67,28),(99,28)], 2, 124)
        if a >= 4:
            stroke([(0,0),(a//2,0)], 4, 132)
            stroke([(a*3//4,b-1),(a-1,b-1)], 1, 122)
        if a >= 10 and b >= 4:
            stroke([(0,0),(a//5,0)], 5, 135)
    elif mat == HIDE:
        # Broken, overlapping rows of slate scales with a lighter tucked shoulder.
        if name == "rib" and b >= 4:
            # Paired, flattened U cuts nest under the lip of the next rib.
            for x in range(-rng.choice((1,4)), a, 7):
                stroke([(x,0),(x+1,0),(x+1,1),(x+2,1),(x+2,2),
                        (x+5,2),(x+5,1),(x+6,1),(x+6,0),(x+7,0)], 1, 121)
                stroke([(x+2,0),(x+4,0)], 4, 133)
                stroke([(x+3,1),(x+4,1)], 3, 130)
                stroke([(x+4,3),(x+6,3)], 2, 125)
        elif a >= 4 and b >= 3:
            y = -1
            while y < b-1:
                x = -rng.choice((1,3,5))
                while x < a:
                    points = [(x,y),(x+2,y+2),(x+4,y+2),(x+6,y)]
                    stroke(points, 1, 121)
                    stroke([(x+1,y),(x+2,y+1),(x+4,y+1)], 4, 132)
                    if b > 6:
                        stroke([(x+2,y+3),(x+5,y+3)], 2, 125)
                    x += 6
                y += 4
        else:
            stroke([(0,0),(a//2,0)], 4, 132)
    elif mat == IRON:
        if a >= 4:
            end = rng.randint(max(1,a//3), max(2,a-2))
            stroke([(0,0),(end,0)], 3, 132)
            if a >= 7:
                stroke([(0,0),(a//4,0)], 4, 134)
            if b >= 3:
                stroke([(end//2,b-1),(a-1,b-1)], 1, 123)
            if b >= 6:
                mark([(12,68),(44,62),(71,43),(96,44)], 1, 125, max(1,b//5))
                mark([(32,78),(58,68),(70,52)], 2, 130)
                if a >= 11:
                    mark([(44,34),(61,30),(72,19)], 3, 131)
                    mark([(0,92),(22,86)], 7, 124)
        if name in ("canted_collar","bow","bowed_knuckle_guard","pin_block") and b >= 4:
            stroke([(0,b-2),(a*2//3,b-2)],3,131)
            stroke([(a//2,1),(a-1,1)],1,122)
    elif mat == GOLD:
        stroke([(0,0),(a-1,0)], 4, 132)
        if b > 2:
            stroke([(0,b-1),(a-1,b-1)], 2, 123)
        if a >= 5:
            stroke([(0,0),(a//3,0)], 5, 134)
            stroke([(a*2//3,b-1),(a-1,b-1)], 7, 122)
        if name.startswith("piston_") and a >= 8:
            # Oil darkens the submerged portion of the brass ram.
            begin = a-1 if side == "north" else 0
            stroke([(begin,0), (begin+(-2 if begin else 2),0)], 2, 125, b)

    elif mat == LEATHER:
        # The eight exposed facets share one helical leather seam. The lap
        # drops six pixels per turn and reverses handedness on the second grip.
        if side in ("east", "west"):
            facet = int(azimuth/45) + (4 if side == "west" else 0)
            offsets = (0,1,2,2,3,4,5,5)
            brush.tone[:] = 2
            start = offsets[facet] if name == "lower_grip" else 5-offsets[facet]
            for x in range(start, a, 6):
                stroke([(x,0),(x,b-1)],1,120)
                stroke([(x+1,0),(x+1,b-1)],4,133)
                stroke([(x+2,0),(x+2,b-1)],3,129)
        else:
            for x, lap in zip((0,6,12,18,24), (0,2,1,2,0)):
                stroke([(x+round(j/6),min(b-1,k)) for j,k in LAPS[lap]],2,123)
    codes, height = brush.tone, brush.height
    if (side in ("north","east") and mat not in (LEATHER,GOLD)) or name in ("heel_lip","hook_edge"):
        codes, height = codes[:,::-1], height[:,::-1]
    if vertical:
        codes, height = codes.T, height.T
    codes, height = codes.copy(), height.copy()
    ink.cluster(codes, height)
    if not band:
        # Keep the narrowest facets calm even when only a few texels fit the edge.
        steps = ink.RECIPES[mat].steps[codes]
        main = int(np.bincount(steps.flatten()).argmax())
        if np.mean(abs(steps-main) <= 1) < .55:
            codes[:] = np.clip(steps, max(0, main-1), min(6, main+1))
            if mat == LEATHER:
                codes[:] = np.maximum(codes, 2)
    if mat == LEATHER and ink._edge_test(ink.RECIPES[mat].palette[codes])[0]:
        codes[:] = np.maximum(codes, 2)
    tile = ink.channels(mat, codes, height)
    if mat == IRON:
        # The oxidized bevel still takes light, but has a broad reflection.
        rough = tile.maps["roughness"]
        rough[:] = 121 + np.rint((rough.astype(float)-95)*.48).astype(np.uint8)
    return tile


def paint(bb, materials, bands):
    tiles, faces = {}, {}
    orders = dict(south=(0,1), north=(0,1), west=(2,1), east=(2,1), up=(0,2), down=(0,2))
    for i,e in enumerate(bb["elements"]):
        dims = np.maximum(1, np.floor(np.subtract(e["to"],e["from"])*DENSITY + .5)).astype(int)
        key = e["uuid"]
        for j,(side,(u,v)) in enumerate(orders.items()):
            fid = key, side
            tile = paint_face(int(dims[u]), int(dims[v]), materials[key], side, i*11+j,
                              e["name"], bands.get(key), e["rotation"][1])
            tiles[fid] = tile
            faces[fid] = e["faces"][side]
    # Two pixels of extension plus a neutral moat between adjacent painted islands.
    border = 2*PAD+GAP
    area = sum((t.size[0]+border)*(t.size[1]+border) for t in tiles.values())
    size = math.ceil(math.sqrt(area*1.1)/32)*32
    uvs = {}
    x = y = row = 0
    for fid in sorted(tiles, key=lambda k: tiles[k].size[::-1], reverse=True):
        w,h = tiles[fid].size
        if x+w+border > size:
            x, y, row = 0, y+row, 0
        p, q = x+PAD+1, y+PAD+1
        uvs[fid] = p,q,p+w,q+h
        faces[fid].update(uv=uvs[fid], texture=4 if fid[0] in bands else 0)
        x += w+border
        row = max(row, h+border)
    size = max(size, math.ceil((y+row)/32)*32)
    bb["resolution"] = dict(width=size, height=size)
    return tiles, uvs, size


def atlas(tiles, uvs, size):
    neutral = dict(albedo=(13,16,24,255), normal=(128,128,255), roughness=211,
                   metallic=0, height=128, emissive=(0,0,0))
    maps = {k:np.full((size,size)+np.shape(v), v, np.uint8) for k,v in neutral.items()}
    mask = np.zeros((size,size), bool)
    for fid, t in tiles.items():
        x,y,r,b = uvs[fid]
        rect = np.s_[y-PAD:b+PAD,x-PAD:r+PAD]
        for k,img in t.maps.items():
            maps[k][rect] = np.pad(img, ((PAD,PAD),)*2+((0,0),)*(img.ndim-2), mode="edge")
        if t.material in ELEMENTS:
            mask[rect] = True
    return maps, mask


def recolor(tiles, element):
    """Only the three emissive strata get a new set of pigments."""
    result = tiles.copy()
    if element != PRIMARY:
        old = ink.RECIPES[PRIMARY].palette
        for fid,t in tiles.items():
            if t.material != PRIMARY:
                continue
            maps = t.maps.copy()
            codes = np.all(t.maps["emissive"][:,:,None] == old, axis=-1).argmax(-1)
            color = ink.RECIPES[element].palette[codes]
            maps["albedo"] = np.dstack((color, np.full(codes.shape,255,np.uint8)))
            maps["emissive"] = color
            result[fid] = ink.Tile(element, maps, t.inlay)
    return result


def write_maps(directory, maps):
    directory.mkdir(parents=True, exist_ok=True)
    mer = np.dstack((maps["metallic"], maps["emissive"].max(2), maps["roughness"]))
    strip = np.vstack([np.rint(maps["emissive"]*gain).astype(np.uint8) for gain in PULSE])
    for channel, img in dict(maps, mer=mer, emissive_anim=strip).items():
        ink.save_channel(directory/(channel+".png"),
                         "emissive" if channel=="emissive_anim" else channel, img)


def read_maps(directory):
    return {k:np.asarray(Image.open(directory/(k+".png")))
            for k in (*ink.CHANNELS, "mer", "emissive_anim")}


def embed(bb, element, maps, mask):
    n = mask.shape[0]
    group_ids = [uid("chassis"), uid("veins")]
    bb["texture_groups"] = [dict(uuid=k, name=label, is_material=True, material_config={})
                            for k,label in zip(group_ids, ("Oil, scale and iron", element))]
    textures = []
    for animated, group in enumerate(group_ids):
        for channel, field in [("color","albedo"), ("normal","normal"), ("height","height"), ("mer","mer")]:
            arr = maps[field]
            name = field
            if animated:
                name = "vein_"+field
                if field == "albedo":
                    name = "emissive_anim"
                    alpha = np.where(mask,32,255).astype(np.uint8)
                    arr = np.dstack((maps[name], np.tile(alpha,(8,1))))
                elif field == "mer":
                    arr = np.tile(arr,(8,1,1))
                    arr[:,:,1] = maps["emissive_anim"].max(2)
                else:
                    arr = np.concatenate([arr]*8, axis=0)
            data = io.BytesIO()
            Image.fromarray(arr).save(data, format="PNG")
            tex = dict(name=name+".png", id=str(len(textures)), uuid=uid("tex/"+name),
                       group=group, pbr_channel=channel, internal=True, visible=True,
                       file_format="png", path="", width=n, height=arr.shape[0],
                       uv_width=n, uv_height=n, render_mode="emissive" if name=="emissive_anim" else "default",
                       source="data:image/png;base64,"+base64.b64encode(data.getvalue()).decode())
            if animated:
                tex.update(fps=10, frame_time=2, frame_order_type="loop", frame_interpolate=False)
            textures.append(tex)
    bb["textures"] = textures
    bb["name"] = "Bound Admonition · " + element.replace("_", " ").title()
    dump(project(element),bb)


def check_variant(element, maps, reference, mask):
    # Compare the decoded exports, including all gutters and unused atlas space.
    diffs = {}
    leaks = 0
    for k, arr in maps.items():
        diff = arr != reference[k]
        if arr.ndim == 3:
            diff = diff.any(2)
        active = np.tile(mask, (8,1)) if k=="emissive_anim" else mask
        diffs[k] = int((diff & ~active).sum())
        if k in ("normal","roughness","height","metallic"):
            assert not diff.any()
        if k in ("emissive","emissive_anim","mer"):
            strength = arr[:,:,1] if k=="mer" else arr.max(2)
            leaks += int((~active & (strength != 0)).sum())
            assert np.all(strength[active] > 0)
        if k in ("mer","emissive_anim"):
            assert ink.pixel_defects(arr, k) == (0,0)
    assert leaks == sum(diffs.values()) == 0
    assert np.array_equal(maps["mer"][:,:,1], maps["emissive"].max(2))
    bb = json.loads(project(element).read_text())
    master = json.loads(FINAL.read_text())
    for k in ("elements", "groups", "outliner", "animations", "resolution"):
        assert bb[k] == master[k], (element,k)
    for i,t in enumerate(bb["textures"]):
        a = np.asarray(Image.open(io.BytesIO(base64.b64decode(t["source"].split(",")[1]))))
        if i < 4:
            assert np.array_equal(a, maps[("albedo","normal","height","mer")[i]])
        elif i == 4:
            assert np.array_equal(a[:,:,:3], maps["emissive_anim"])
            assert np.array_equal(a[:,:,3]==32, np.tile(mask, (8,1)))
        elif i == 7:
            assert np.array_equal(a[:,:,1], maps["emissive_anim"].max(2))
    return dict(chassis_pixel_diff=sum(diffs.values()), by_map=diffs,
                emission_leaks=leaks, changed_lit_pixels=int(np.count_nonzero(
                    np.any(maps["emissive"]!=reference["emissive"],axis=2))))


def check_motion():
    scene = fast.BBScene(FINAL)
    edges = [(IDLE,IDLE),(IDLE,CHARGE),(CHARGE,LOOP),(LOOP,LOOP),
             (CHARGE,SLAM),(LOOP,SLAM),(SLAM,COOL),(COOL,IDLE),(COOL,CHARGE)]
    joins = {}
    for a,b in edges:
        p = scene.collect_quads(a,DURATION[a]/FPS)[1]
        q = scene.collect_quads(b,0)[1]
        joins[f"{a} -> {b}"] = float(np.linalg.norm(p-q,axis=1).max())
    assert max(joins.values()) == 0
    contact = [float(scene.collect_quads(SLAM,f/FPS)[1][:,1].min()) for f in (20,21,22)]
    assert max(abs(v) for v in contact) < 1e-6
    stages = {}
    for f, count in [(0,0), (21,28), (44,56), (84,68)]:
        faces, _ = scene.collect_quads(CHARGE,f/FPS)
        n = sum(tx==4 for _,_,tx in faces)//6
        assert n == count
        stages[f"frame_{f}"] = n
    pins = {}
    for i in (1,2,3):
        ks = scene.clips[CHARGE][f"piston_{i}"]["position"]
        stroke, peak = max((float(k["data_points"][0]["x"]),round(k["time"]*FPS)) for k in ks)
        pins[str(i)] = dict(extension_bb=stroke, peak_frame=peak)
    return dict(fps=FPS, clip_frames=DURATION, joins_bb=joins, max_join_bb=max(joins.values()),
                impact_contact_y_bb=contact, piston_charge=pins, active_fissure_cubes=stages)


def export():
    bb, materials, bands = rig()
    tiles, uvs, size = paint(bb, materials, bands)
    variants = {}
    for element in ELEMENTS:
        art = recolor(tiles, element)
        maps, mask = atlas(art, uvs, size)
        path = TEX/"Variants"/element
        write_maps(path, maps)
        maps = read_maps(path)
        audit = ink.audit_deai_textures(art, uvs=uvs, atlas={k:maps[k] for k in ink.CHANNELS})
        embed(bb, element, maps, mask)
        if element == PRIMARY:
            reference, stats = maps, audit
            FINAL.parent.mkdir(exist_ok=True)
            shutil.copyfile(project(element), FINAL)
            for k in maps:
                shutil.copyfile(path/(k+".png"), TEX/(k+".png"))
        result = check_variant(element, maps, reference, mask)
        result.update(checkers=audit["checkers"], orphans=audit["orphans"],
                      uv_overlaps=audit["uv_overlaps"])
        variants[element] = result
        print(element, result["chassis_pixel_diff"], "chassis differences", flush=True)
    body = [m for m in stats["materials"].values() if "quiet_pct" in m]
    calm = 0
    for tile in tiles.values():
        if tile.material in ELEMENTS:
            continue
        recipe = ink.RECIPES[tile.material]
        palette = ink._rgb_key(recipe.palette)
        pixels = ink._rgb_key(tile.maps["albedo"])
        levels = recipe.steps[(pixels[:,:,None]==palette).argmax(2)]
        dominant = np.bincount(levels.ravel()).argmax()
        calm += int((abs(levels-dominant)<=1).sum())
    quiet = 100*calm/sum(m["texels"] for m in body)
    minimum = min(m["min_face_quiet_pct"] for m in body)
    assert minimum >= 55
    stats.update(cubes=len(bb["elements"]), meshes=0, bones=len(bb["groups"]), px_per_bb=DENSITY,
                 pad_px=PAD, gap_px=GAP, quiet_pixels=calm, quiet_pct=round(quiet,3), min_face_quiet_pct=minimum,
                 non_emissive_chassis_pixel_diff=max(v["chassis_pixel_diff"] for v in variants.values()),
                 emission_leaks=sum(v["emission_leaks"] for v in variants.values()),
                 variants=variants, animation=check_motion(),
                 flipbook=dict(frames=8,fps=10,frame_size=[size,size]),
                 primary_element=PRIMARY)
    dump(PROOF/"deai_metrics.json", stats, True)
    print("Verified",stats["faces"],"UVs. Quiet",stats["quiet_pct"],"%")
    return stats


# Orthographic proof studio. The fast previewer evaluates the serialized tracks and
# provides the face winding and UVs for both the pixel and GGX passes.
PAPER = (236,234,226)
STONE = (220,221,216)
TEXT = (29,34,45)
RULE = (173,175,175)
ACCENT = (159,61,19)
HERO = (.31,.24,1)
DETAIL = (.13,.095,1)
HEAD = (-.35,36.05,30.7,33.8)
SHAFT = (-6.6,-1.34,15.6,12.1)


def framed(scene, clip, frame, direction, roll=0, stabilize=True):
    quads, xyz = scene.collect_quads(clip, frame/FPS)
    if isinstance(direction,str):
        direction = fast.VIEW_DIRS[direction]
    basis = fast.matrix_zyx(0,0,roll) @ np.stack(fast.build_camera_basis(np.array(direction)))
    offset = np.zeros(3)
    if stabilize:
        # Lock the camera to the hand so a comparison only shows the mechanism.
        track = scene.clips[clip]["hammer_root"]
        p = np.array([0,14,0])
        pos = np.array(fast.eval_channel(track["position"], frame/FPS, [0]*3))
        rot = fast.matrix_zyx(*fast.eval_channel(track["rotation"], frame/FPS, [0]*3))
        offset = basis @ (p-rot.T@(p+pos))
        basis = basis @ rot.T
    return [(v@basis.T+offset,uv,t) for v,uv,t in quads], xyz@basis.T+offset


def bounds(box):
    x,y,w,h = box
    return np.array([[x-w/2,y-h/2,0],[x+w/2,y+h/2,0]])


def flat(scene, size, clip, frame, direction="south", roll=0, box=None, bg=PAPER, stabilize=True):
    quads, points = framed(scene, clip, frame, direction, roll, stabilize)
    fixed = bounds(box) if box else None
    spec = dict(view="south", ortho=True, res=size, margin=1 if box else 1.065, t=frame/FPS)
    return fast.rasterize_scene(scene,quads,points,spec,bg,fixed_pts=fixed)


def pbr(scene, maps, size, clip=CHARGE, frame=84, direction=DETAIL, roll=0,
        box=None, bg=None, stabilize=True):
    w,h = size
    quads, points = framed(scene,clip,frame,direction,roll,stabilize)
    ref = bounds(box) if box else points
    cam = studio.camera([0,0,1], [(ref,)], w,h,1 if box else 1.06)
    visible = quads
    if box:
        corners = np.stack([q[0] for q in quads])@cam[0]+cam[1]
        inside = (corners[:,:,:2].max(1)>0).all(1) & (corners[:,:,:2].min(1)<[w,h]).all(1)
        visible = [q for q,keep in zip(quads,inside) if keep]
    mask, data = studio.raster(visible,cam,w,h)
    pulse = maps["emissive_anim"].reshape(8,*maps["emissive"].shape)[int(frame*10/FPS)%8]
    # Suppress the helper's diorama lamp. All energy originates in the inlaid faces.
    lit, emission = studio.shade(quads,data,cam[0][:,2],dict(maps,emissive=pulse),np.full(3,1e6))
    del data
    if bg is None:
        y,x = np.ogrid[:h,:w]
        light = np.exp(-3.5*((x/w-.46)**2+(y/h-.39)**2))
        plate = np.array([67,72,83])+light[...,None]*[95,94,85]
    else:
        plate = np.full((h,w,3),bg,np.float32)
    rgb = np.float32(((plate/255+.055)/1.055)**2.4)
    rgb[mask] = lit
    # Scale near-field bloom to the actual luminous pixels and keep the iron dark.
    radiance = np.zeros((h,w,3),np.uint8)
    radiance[mask] = np.rint(255*emission).astype(np.uint8)
    for radius, gain in ((.21,.145),(.58,.048)):
        blur = Image.fromarray(radiance).filter(ImageFilter.GaussianBlur(max(1,cam[0][0,0]*radius)))
        rgb += np.float32(np.asarray(blur)/255.)*gain
    over = np.maximum(rgb-.66,0)
    film = np.minimum(.66,rgb)+.34*over/(over+.34)
    encoded = np.where(film<=.0031308,12.92*film,1.055*film**(1/2.4)-.055)
    result = Image.fromarray(np.rint(255*encoded).astype(np.uint8))
    if bg:
        result.paste(bg,(0,0,w,h),Image.fromarray(~mask))
    return result


def font(style, size):
    name, index, fallback = {
        "title": ("Supplemental/Iowan Old Style.ttc", 1, "DejaVuSerif-Bold.ttf"),
        "label": ("Avenir Next.ttc", 0, "DejaVuSans-Bold.ttf"),
        "mono": ("Menlo.ttc", 0, "DejaVuSansMono.ttf")
    }[style]
    path = Path("/System/Library/Fonts")/name
    if path.exists():
        return ImageFont.truetype(str(path),size,index=index)
    try:
        return ImageFont.truetype(fallback,size)
    except OSError:
        return ImageFont.load_default(size=size)


class Sheet:
    def __init__(self, w, h, title, tag):
        self.w = w
        self.image = Image.new("RGB", (w,h), PAPER)
        self.draw = ImageDraw.Draw(self.image)
        self.text(61,48,"21   /   GOGMAZIOS    ·    GOGMA ARTIAN HAMMER",25,"mono",ACCENT)
        self.text(58,119,title,76,"title")
        self.text(w-60,115,tag,29,"mono",TEXT,"rm")
        self.rule(60,183,w-60,183,TEXT,3)

    def rule(self, x, y, x1, y1, color=RULE, width=2):
        self.draw.line((x,y,x1,y1), fill=color, width=width)

    def text(self, x, y, text, size=30, face="label", color=TEXT, align="lm"):
        self.draw.text((x,y),text,fill=color,font=font(face,size),anchor=align)

    def place(self, x, y, im, size=None):
        if size:
            im = im.resize(size,Image.Resampling.LANCZOS)
        self.image.paste(im,(x,y))

    def save(self, name):
        self.image.save(PROOF/(name+".png"))
        print("Rendered",name,flush=True)


def showcase(scene, maps):
    out = Sheet(3480,2390,"Bound Admonition","V3    /    FIRE BLAST    ·    24 FPS")
    # A horizontal drawn pose echoes the supplied three-quarter screenshot.
    out.place(60,218,pbr(scene,maps,(1890,1140),direction=(.19,.17,1),roll=107,bg=STONE))
    out.text(101,273,"LEVEL 3    /    DRAWN",27,"mono")
    for i,(d,caption) in enumerate([("south","Front   +Z"),("north","Rear   −Z"),
                                    ("west","Left   −X"),("east","Right   +X")]):
        x = 1970+i*366
        out.text(x+180,274,caption,31,"label",TEXT,"mm")
        center = [-.42,.42,0,0][i]
        img = flat(scene,(618,1100),IDLE,0,d,box=(center,25.55,30.4,54))
        out.place(x,340,img,(352,627))
        if i:
            out.rule(x-8,235,x-8,975)
    out.rule(1974,994,3420,994)
    out.text(1994,1054,"Dormant    /    Orthographic views",34)
    out.text(1994,1140,f"{len(scene.elements)} cubes    ·    {len(scene.groups)} bones    ·    0 meshes",30,"mono")
    out.text(1994,1215,"22.5 BB shaft    ·    51.09 BB overall",30,"mono")
    out.text(1994,1290,"800 × 800 atlas    ·    4 px/BB",30,"mono")
    out.rule(60,1393,3420,1393,TEXT,3)
    details = [
        ("Carapace", "LV. 3", DETAIL,0, HEAD),
        ("Arc brace", "REAR 3/4", (.69,.29,-1),0,(2,34,31,34)),
        ("Ribbed neck", "SLATE HIDE", (.22,-.12,1),0,(.2,26.7,15.2,15.7)),
        ("Piston lock", "3 OF 3", (.34,.09,1),90,SHAFT)]
    for i,(title,tag,view,roll,box) in enumerate(details):
        x = 60+i*840
        if i:
            out.rule(x,1440,x,2335)
        out.text(x+25,1470,title,36)
        out.text(x+812,1470,tag,25,"mono",ACCENT,"rm")
        img = pbr(scene,maps,(953,974),direction=view,roll=roll,box=box,bg=PAPER)
        out.place(x+24,1530,img,(792,810))
    out.save("showcase_sheet")


def action_sheet(scene, maps):
    out = Sheet(3520,2180,"Charge & release","FIRE BLAST    /    24 FPS")
    steps = [(IDLE,0,"Dormant"),(CHARGE,21,"Level 1"),(CHARGE,44,"Level 2"),
             (CHARGE,84,"Level 3"),(COOL,10,"Retraction")]
    for i,(clip,f,label) in enumerate(steps):
        x = 60+680*i
        if i:
            out.rule(x,224,x,1274)
        out.text(x+27,263,label,40)
        out.text(x+651,263,("IDLE" if not i else "COOL" if i==4 else "CHARGE")+f"   F{f:02}",
                 26,"mono",ACCENT,"rm")
        im = pbr(scene,maps,(800,860),clip,f,box=HEAD,bg=PAPER)
        out.place(x+20,327,im,(640,688))
        out.rule(x+26,1045,x+654,1045)
        # A separate locked crop follows the pins in the same pose.
        im = flat(scene,(900,316),clip,f,(.28,.045,1),roll=90,box=(-8.73,1.8,14.9,5.2))
        out.place(x+23,1052,im,(634,222))
    out.rule(60,1321,3460,1321,TEXT,3)
    out.text(61,1386,"Crushing slam",44)
    out.text(3458,1386,"RELEASE    /    GROUND CONTACT AT F20",27,"mono",ACCENT,"rm")
    for i,(frame,title) in enumerate([(13,"Wind-up"),(18,"Drive"),(20,"Impact"),
                                      (26,"Rebound"),(44,"Recovery")]):
        x = 60+i*680
        _, pts = framed(scene,SLAM,frame,"south",stabilize=False)
        cx = .5*(pts[:,0].max()+pts[:,0].min())
        img = flat(scene,(828,767),SLAM,frame,"south",box=(cx,27.6,63,58.4),
                   bg=STONE,stabilize=False)
        out.place(x+14,1445,img,(652,604))
        out.rule(x+14,2033,x+665,2033,(137,138,135))
        out.text(x+22,2104,title,34)
        out.text(x+652,2104,f"F{frame:02}",27,"mono",ACCENT,"rm")
    out.save("morph_strip")


def channel_sheet(scene, maps):
    out = Sheet(3180,1980,"Material channels","4 PX/BB    /    OPENGL +Y    ·    MER")
    quads, _ = framed(scene,CHARGE,84,DETAIL)
    w,h = 705,756
    cam = studio.camera([0,0,1],[(bounds(HEAD),)],w,h,1)
    mask, data = studio.raster(quads,cam,w,h)
    u,v = data[:,3:5].astype(int).T
    fields = [("albedo","Albedo","sRGB"),("normal","Normal","+Y"),("height","Height","118–136"),
              ("metallic","Metallic","MER / R"),("emissive","Emission","MER / G"),("roughness","Roughness","MER / B")]
    for i,(k,name,note) in enumerate(fields):
        x, y = 60+(i%3)*1020, 217+(i//3)*862
        if i%3:
            out.rule(x,y+4,x,y+838)
        if i==3:
            out.rule(60,y-11,3120,y-11)
        out.text(x+24,y+36,name,37)
        out.text(x+994,y+36,note,25,"mono",ACCENT,"rm")
        arr = maps[k]
        if k=="height":
            arr = np.uint8(np.clip((arr.astype(float)-118)*255/18,0,255))
        if arr.ndim == 2:
            arr = np.repeat(arr[:,:,None],3,2)
        rgb = arr[:,:,:3]
        photo = np.full((h,w,3), (37,42,53) if k in ("normal","emissive") else STONE,np.uint8)
        photo[mask] = rgb[v,u]
        out.place(x+24,y+78,Image.fromarray(photo))
        out.place(x+752,y+78,Image.fromarray(rgb).resize((242,242),Image.Resampling.NEAREST))
        out.text(x+873,y+352,"ATLAS",22,"mono",TEXT,"mm")
        # A one-to-one patch of the crown, enlarged with nearest filtering.
        crop = Image.fromarray(photo).crop((276,240,392,403))
        out.place(x+756,y+459,crop.resize((232,326),Image.Resampling.NEAREST))
        out.text(x+873,y+813,"RIDGE   2×",21,"mono",TEXT,"mm")
    out.save("pbr_channels_sheet")


def finishes():
    out = Sheet(3520,1570,"Gogma Artian finishes","LEVEL 3    /    0 CHASSIS PIXELS CHANGED")
    for i,element in enumerate(ELEMENTS):
        scene = fast.BBScene(project(element))
        maps = read_maps(TEX/"Variants"/element)
        x = 60+680*i
        if i:
            out.rule(x,222,x,1516)
        out.text(x+26,262,element.replace("_"," ").title(),38)
        chips = ink.RECIPES[element].palette
        for j,c in enumerate(chips):
            out.draw.rectangle((x+26+j*90,322,x+115+j*90,342),fill=tuple(map(int,c)))
        im = pbr(scene,maps,(796,862),box=HEAD,bg=PAPER)
        out.place(x+20,390,im,(640,693))
        im = flat(scene,(970,582),CHARGE,84,(.20,.1,1),roll=107,bg=STONE)
        out.place(x+16,1125,im,(648,389))
        del scene, maps
    out.save("element_variants_sheet")


def render():
    scene = fast.BBScene(FINAL)
    maps = read_maps(TEX)
    pbr(scene,maps,(2420,2000),direction=HERO,roll=54).resize(
        (2178,1800), Image.Resampling.LANCZOS).save(PROOF/"pbr_hero.png")
    print("Rendered pbr_hero",flush=True)
    showcase(scene,maps)
    action_sheet(scene,maps)
    channel_sheet(scene,maps)
    finishes()



def documentation(metrics):
    size = metrics["atlas"][0]
    catalog = dict(id="21", folder="21_Gogmazios_Hammer", name_en="Bound Admonition",
                   name_zh="巨戟龙大锤", monster="Gogmazios", weapon_class="Hammer",
                   family="Wave_A_Gogmazios", version="v3", status="completed",
                   blind_audit_score=None, w1_blind_audit_score=9.6,
                   cubes=metrics["cubes"], bones=metrics["bones"], meshes=0,
                   bbmodel=str(FINAL.relative_to(ROOT)),
                   bbmodel_sha256=hashlib.sha256(FINAL.read_bytes()).hexdigest(),
                   primary_element=PRIMARY, variant_elements=list(ELEMENTS),
                   variant_bbmodels=[str(project(e).relative_to(ROOT)) for e in ELEMENTS],
                   animations=list(CLIPS), fps=FPS, resolution=dict(width=size,height=size),
                   texture_channels=list(ink.CHANNELS), packed_texture="Textures/mer.png",
                   flipbook=dict(path="Textures/emissive_anim.png", frames=8, fps=10),
                   audit="Preview/deai_metrics.json",
                   previews=[f"Preview/{k}.png" for k in ("pbr_hero","showcase_sheet","morph_strip",
                                                         "pbr_channels_sheet","element_variants_sheet")])
    dump(ROOT/"weapon.json", catalog, True)
    rows = "\n".join(
        f"| [{e.replace('_',' ').title()}]({project(e).relative_to(ROOT)}) | "
        f"[Maps](Textures/Variants/{e}/) | {metrics['variants'][e]['chassis_pixel_diff']} |"
        for e in ELEMENTS)
    readme = f"""# 21 · Bound Admonition

Gogmazios · Gogma Artian Hammer · Monster Hunter Wilds TU4 · V3

[Open Fire Blast](Model/Gogmazios_Hammer.bbmodel) · [Showcase](Preview/showcase_sheet.png) · [Charge and release](Preview/morph_strip.png) · [Material channels](Preview/pbr_channels_sheet.png) · [All finishes](Preview/element_variants_sheet.png)

![Charged hammer with its three pistons locked](Preview/pbr_hero.png)

## Playback

Open a standalone project in Blockbench Free. In Animate, start with `idle_dormant` and play the clips in table order. Repeat `power_charge_loop` as needed or go directly from charge to release. Enable animated textures for the subtle eight-frame pulse. The rig controls ignition even when texture animation is paused.

| Clip | Frames at 24 fps | Action |
|---|---|---|
| `idle_dormant` | 0–96 | A slow hand movement keeps all three layers of the furnace closed. |
| `charge_lv1_to_lv3` | 0–84 | The rams peak at F19, F43 and F68. Inspect F21, F44 and F84 for the three stages. |
| `power_charge_loop` | 0–48 | The plates and locked pistons breathe under load. |
| `crushing_slam_release` | 0–44 | The hammer pulls back at F13, contacts the ground at F20–22 and rebounds. |
| `cooldown_retract` | 0–40 | The pins seat in reverse order and the shell closes into idle. |

The [approved W1](Model/Gogmazios_Hammer_W1.bbmodel) scored 9.6/10. The outer profile and 22.5 BB shaft carry over. The finished rig adds three piston bones and two bones for twelve recessed core pieces. Hidden rod length maintains contact throughout each stroke. The three light layers withdraw inside the anvil and collapse there while unlit. The timing and impact path are authored interpretations of the supplied stills.

## Standalone finishes

The primary project and root texture set use Fire Blast. All five projects share the same geometry, UVs, rig, animations and dark materials. Only the fissure pigments change. The comparison covers the decoded maps and all eight pulse frames outside the padded light islands.

| Project | Textures | Changed chassis pixels |
|---|---|---:|
{rows}

## Materials and checks

The {size} × {size} atlas has {metrics['faces']:,} unique face rectangles at 4 px/BB, rounded to the nearest whole pixel. Each face has a 2 px edge extension and a further 2 px gap between padded islands. The armor uses carved indigo ridges, oiled iron sockets and a separate slate scale hide. Matte charred leather spirals around the grip. Oxidized gold caps mark the bolt seats.

[Albedo](Textures/albedo.png) and [emission](Textures/emissive.png) use sRGB. The [OpenGL +Y normals](Textures/normal.png) derive from [height](Textures/height.png) within each face. The [packed MER map](Textures/mer.png) stores [metallic](Textures/metallic.png), peak RGB emission, and [roughness](Textures/roughness.png) in that order. The [RGB strip](Textures/emissive_anim.png) cycles at 10 fps. The embedded emissive material carries Blockbench fullbright alpha on lit texels and a synchronized MER strip.

[Offline metrics](Preview/deai_metrics.json) record {metrics['cubes']} cubes, {metrics['bones']} bones, zero meshes, zero UV overlaps, zero checkerboards, zero orphan pixels and zero emission leaks. Quiet area is {metrics['quiet_pct']}% overall and at least {metrics['min_face_quiet_pct']}% per non-emissive face. All nine tested clip boundaries and loops have 0.0 BB maximum corner displacement. The shortest full-face UV determinant is {metrics['min_uv_det']} px².

## Rebuild

Run `/usr/bin/python3 -B Source/build_gogmazios_hammer_v3.py` with NumPy and Pillow. Use `--export` for the projects, maps, metadata and metrics, or `--preview` for the five sheets and stills from existing exports. The [builder](Source/build_gogmazios_hammer_v3.py) reads the W1 file and uses the armory's De-AI painter, fast Blockbench previewer and GGX previewer. The channel proof expands the height range 118–136 for display. The rendered checks use the saved projects. Live editor playback and W2 art review remain unverified.
"""
    (ROOT/"README.md").write_text(readme, encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    only = parser.add_mutually_exclusive_group()
    only.add_argument("--export", action="store_true", help="Build projects, maps, audit and catalog entry")
    only.add_argument("--preview", action="store_true", help="Render proof sheets from saved projects")
    args = parser.parse_args()
    if not args.preview:
        documentation(export())
    if not args.export:
        render()
