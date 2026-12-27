#!/usr/bin/python3
"""Trembling Hels W2. Rebuild with Python, NumPy and Pillow, from any directory."""
import argparse
import base64
from collections import Counter
from functools import lru_cache
import hashlib
import io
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
sys.path.insert(0, str(ROOT / "_inputs"))
import deai_mc_tex as tex
import preview_bbmodel_fast as fast
import preview_pbr as pbr

STEM = "Gogmazios_HBG"
MODEL, TEXTURES, VARIANTS, PREVIEW = [ROOT / name for name in ("Model", "Textures", "Variants", "Preview")]
PRIMARY = "fire_blast"
PALETTES = {
    PRIMARY: "952113 c3330e e8400e ff5d10 ff8321 ffa839 ffde89",
    "dragon_violet": "451478 6420a4 8224d6 a33cff c65aff e790ff f7cbff",
    "thunder_gold": "97500b be670d e4870e ffa915 ffc138 ffdb65 fff0ad",
    "ice_cyan": "105280 0c71a2 139aca 20c0ed 4bdefc 88efff ccfaff",
    "poison_green": "185727 237a2b 359e2c 4bcf36 74ed47 abff78 e3ffb6",
}
AXES = {"east": (2,1), "west": (2,1), "up": (0,2), "down": (0,2), "south": (0,1), "north": (0,1)}
SIZE, PPU, PAD, FPS = 768, 4, 2, 24
FILES = (*tex.CHANNELS, "mer", "emissive_anim")
BANK, DRAW, AIM, SHOT, LOAD = ("sheathed_folded", "unsheathe_unfold", "aiming_idle",
                                "heavy_recoil_fire", "drum_reload")
ENDS = {BANK: 96, DRAW: 58, AIM: 96, SHOT: 39, LOAD: 77}
X,Y,Z = np.eye(3)
V = np.asarray
R = fast.matrix_zyx
ZERO = np.zeros(3)
HUB = V([-4.36, -5.37, -5.18])
IRON, BLUE, GOLD, HIDE = "oiled_iron", "abyss_indigo", "tarnished_gold", "charred_leather"


def uid(name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "trembling-hels/v3/" + name))


def xyz(point):
    return np.round(point, 8).tolist()


def variant(element):
    return VARIANTS / f"{STEM}_{element}.bbmodel"


def ownership(doc):
    names = {b["uuid"]: b["name"] for b in doc["groups"]}
    nodes, owner = {}, {}
    def walk(items, parent):
        for item in items:
            if isinstance(item, str):
                owner[item] = parent
            else:
                name = names[item["uuid"]]
                nodes[name] = item
                walk(item["children"], name)
    walk(doc["outliner"], None)
    return nodes, owner


def sculpt():
    """Keep the approved edit pose, hinges, cage and reach. Refit the working surfaces."""
    doc = json.loads((MODEL / (STEM+"_W1.bbmodel")).read_text())
    for g in doc["groups"]:
        if g["name"] == "fire_blast_chamber":
            g["name"] = "chamber_recoil"
        if g["name"] == "frame":
            g["origin"] = [0, -1.1, -31.65]  # shoulder contact for muzzle rise
    nodes, owner = ownership(doc)

    def joint(name, parent, origin):
        key = uid(name)
        nodes[name] = dict(uuid=key, children=[])
        nodes[parent]["children"].append(nodes[name])
        doc["groups"].append(dict(name=name, uuid=key, origin=xyz(origin), rotation=[0]*3,
                                  visibility=True, export=True, isOpen=False, autouv=0))
        return name

    def box(bone, name, c, dims, rotation, chip):
        half = V(dims)*.5
        key = uid(bone+"/"+name)
        cube = dict(type="cube", uuid=key, name=name, origin=xyz(c), to=xyz(c+half),
                    rotation=xyz(rotation), box_uv=False, autouv=0, export=True, visibility=True,
                    color=chip, faces={k:dict(texture=chip) for k in AXES})
        cube["from"] = xyz(c-half)
        doc["elements"].append(cube)
        nodes[bone]["children"].append(key)

    # Engraving takes the place of the W1 chevrons. A single recessed bore face
    # avoids coincident illuminated end caps. The drum keeps its W1 feed axis.
    keep = []
    for e in doc["elements"]:
        part, name = owner[e["uuid"]], e["name"]
        if name.startswith(("chevron_","boss_","recess_")) or (
                part in ("detachable_drum","ammo_index") and name.startswith(("shell_", "cap_", "rim_", "pawl_"))):
            nodes[part]["children"].remove(e["uuid"])
            continue
        if name.startswith("molten_glass"):
            e["name"] = name.replace("molten_glass","iron_liner")
            half = V([.94,2.27,3.69])
            e["from"],e["to"] = xyz(V(e["origin"])-half),xyz(V(e["origin"])+half)
        # Slightly proud stepped joints prevent coplanar texture flicker.
        if name.startswith("haunch_"):
            relief=.018*int(name.split("_")[1])
            e["from"][0]-=relief
            e["to"][0]+=relief
        if name.startswith(("forged_arc_","bore_inset_","bore_lip_","bushing_","locking_band_",
                            "muzzle_guide_","seal_","fore_seat_","slide_socket_")):
            relief=.006*int(name.rsplit("_",1)[1])
            e["from"][2]-=relief
            e["to"][2]+=relief
        keep.append(e)
    doc["elements"] = keep
    bore = joint("bore_valve","barrel_recoil",30.65*Z)
    box(bore,"ignition_well",Z*30.65,(3.27,3.27,.76),ZERO,5)
    box("barrel_recoil","bore_seat",Z*29.72,(3.35,3.35,.74),ZERO,0)

    # Eight refractory tiles seat individually behind the stationary cross ribs.
    for a in range(0,360,45):
        n = R(0,0,-a) @ Y
        c = n*2.28 - Z*.66
        bank = joint("ember_"+str(a),"chamber_recoil",c)
        box(bank,"kiln_tile_"+str(a),c,(2.07,.44,5.92),(0,0,-a),5)
    for s in (-1,1):
        for i,z in enumerate((-2.81,-1.40,.07,1.52)):
            box("chamber_recoil",f"grate_{s}_{i}",s*2.54*X+z*Z,
                (.52,3.30,.49 if i in (1,2) else .62),(0,0,0),0)
    for a in (45,135,225,315):
        for i,z in enumerate((-1.40,.07)):
            box("chamber_recoil",f"grate_shoulder_{a}_{i}",(R(0,0,-a)@Y)*2.53+z*Z,
                (2.35,.48,.53),(0,0,-a),0)

    for i in range(3):
        # The dark shell, inset cap and six indexing dogs share one hexagonal section.
        box("detachable_drum",f"shell_{i}",HUB,(3.81+.012*i,6.18,3.568),(60*i,0,0),0)
        box("ammo_index",f"cap_{i}",HUB-2.03*X,(.62+.012*i,5.23,3.02),(60*i,0,0),1)
    for i in range(6):
        n = R(60*i,0,0) @ Y
        box("detachable_drum",f"rim_{i}",HUB+2.99*n-1.84*X,(1.03,.74,3.88),(60*i,0,0),2)
        box("ammo_index",f"pawl_{i}",HUB+1.96*n-2.41*X,(.43,.95,.68),(60*i,0,0),3)
    return doc


def curve(f, *keys):
    """Time in frames, with heavier ease into a stop and brief keyed overshoot."""
    if f <= keys[0][0]:
        return keys[0][1]
    for (a,p),(b,q) in zip(keys,keys[1:]):
        if f <= b:
            t = (f-a)/(b-a)
            return p+(q-p)*t*t*(3-2*t)
    return keys[-1][1]


def pose(clip, f):
    tracks = {}
    def move(b, v):
        tracks[b,"position"] = v
    def turn(b, v):
        tracks[b,"rotation"] = v
    def valves(opening):
        for a in range(0,360,45):
            move("ember_"+str(a), (R(0,0,-a) @ Y)*((opening-1)*.46))
        move("bore_valve",Z*1.53*(opening-1))

    if clip in (BANK,DRAW):
        t = 0 if clip == BANK else f
        stock = curve(t,(0,-180),(5,-180),(10,-161),(22,-14),(25,2.4),(28,0))
        slide = curve(t,(0,-5.18),(14,-5.18),(30,.19),(33,0))
        fold = curve(t,(0,68),(24,68),(38,-2.3),(42,0))
        turn("folding_stock",Y*stock)
        move("trunnion_slide",Z*slide)
        valves(curve(t,(0,0),(32,0),(40,1.04),(44,1)))
        # The released end of each constant-length cord feeds through a fixed eye.
        for s,side in [(-1,"left"),(1,"right")]:
            pivot = V([7.52*s,0,20.35])
            end = V([13.92*s,0,17.47])
            eye = V([7.247193*s,0,7.2])
            turn("bow_shield_"+side,s*fold*Y)
            v = pivot + R(0,s*fold,0) @ (end-pivot) + Z*slide - eye
            yaw = lambda q: math.degrees(math.atan2(q[0],q[2]))
            turn("draw_cord_"+side,Y*(yaw(v)-yaw(end-eye)))
            move("draw_cord_"+side,v*(1-np.linalg.norm(end-eye)/np.linalg.norm(v)))
        if clip == DRAW:
            turn("frame", [curve(t,(0,0),(10,5),(23,-3.6),(32,1.8),(41,-.6),(53,0)),
                           curve(t,(0,0),(13,5.5),(27,-1.6),(46,0)),
                           curve(t,(0,0),(9,-11),(25,2.8),(46,0))])
            move("frame",Y*curve(t,(0,0),(9,-1.17),(26,.66),(40,-.14),(53,0)))
    if clip in (BANK,AIM):
        phase = 2*math.pi*f/ENDS[clip]
        breath = math.sin(phase) if f not in (0,ENDS[clip]) else 0
        move("frame",Y*breath*(.15 if clip==BANK else .10))
        turn("frame",V([-.35*breath,.16*math.sin(2*phase),.19*breath])*(.58 if clip==BANK else 1))
    if clip == SHOT:
        kick = curve(f,(0,0),(3,0),(5,-2.68),(7,-2.52),(17,.16),(21,-.055),(27,0))
        move("barrel_recoil",Z*kick)
        move("chamber_recoil",Z*curve(f,(0,0),(4,0),(7,-.94),(19,.055),(24,0)))
        move("bore_valve",Z*curve(f,(0,0),(3,0),(5,1.52),(8,1.15),(13,0)))
        turn("trigger",X*curve(f,(0,0),(3,14),(10,13),(17,0)))
        turn("ammo_index",X*curve(f,(0,0),(6,0),(11,63),(14,60),(20,60),(27,0)))
        turn("frame",[curve(f,(0,0),(3,.24),(7,-5.2),(10,-5.05),(23,.54),(29,-.14),(37,0)),
                      curve(f,(0,0),(4,0),(9,1.1),(26,0)),curve(f,(0,0),(8,-1.65),(28,0))])
        move("frame",Z*curve(f,(0,0),(3,0),(7,-1.28),(22,.06),(30,0)))
    if clip == LOAD:
        valves(curve(f,(0,1),(6,1),(13,0),(59,0),(63,1.13),(67,1)))
        turn("frame",[curve(f,(0,0),(17,6.3),(48,5.4),(61,-1.4),(69,.4),(77,0)),
                      curve(f,(0,0),(24,-3.1),(62,0)),curve(f,(0,0),(17,-16),(46,-14),(65,1),(74,0))])
        move("barrel_recoil",Z*curve(f,(0,0),(9,-.79),(58,-.79),(62,.22),(68,0)))
        move("detachable_drum",[curve(f,(0,0),(9,0),(15,-3.4),(29,-5.6),(41,-5.4),(54,-3.25),(60,.18),(63,0)),
                                curve(f,(0,0),(14,0),(28,-7.4),(37,-7.7),(54,0)),
                                curve(f,(0,0),(15,0),(32,-1.89),(53,0))])
        turn("detachable_drum",[curve(f,(0,0),(16,0),(35,-28),(53,0)),0,
                                curve(f,(0,0),(17,0),(32,18),(51,0))])
        turn("ammo_index", X*curve(f,(0,0),(8,-18),(16,-18),(39,42),(56,42),(61,-4),(66,0)))
    return tracks


def choreography(doc):
    nodes,_ = ownership(doc)
    doc["animations"] = []
    for name,last in ENDS.items():
        animators = {}
        frames = [pose(name,f) for f in range(last+1)]
        for bone,channel in frames[0]:
            track = animators.setdefault(nodes[bone]["uuid"],dict(name=bone,type="bone",keyframes=[]))
            points = np.round([row[bone,channel] for row in frames],8)
            points[points==0] = 0
            for f,p in enumerate(points):
                if 0 < f < last and np.array_equal(points[f-1],p) and np.array_equal(p,points[f+1]):
                    continue
                track["keyframes"].append(dict(channel=channel,time=f/FPS,interpolation="linear",
                    uuid=uid(f"{name}/{bone}/{channel}/{f}"),data_points=[dict(zip("xyz",map(str,p)))]))
        doc["animations"].append(dict(name=name,uuid=uid(name),length=last/FPS,snapping=FPS,
                                     loop="loop" if name in (BANK,AIM) else "hold",
                                     override=True,animators=animators))


# The mixed recipes keep a dark substrate on each illuminated face. Pigment
# indices 7..13 alone carry energy. 14..16 are unlit, oxidised gold incisions.
ZONES = {"star_chart":1, "firebox":2, "deep_bore":3}
SUBSTRATE = {"star_chart":BLUE, "firebox":IRON, "deep_bore":IRON}


def pigments(element):
    gilt = " ".join(tex.RECIPES[GOLD].colors.split()[2:5])
    for mat,base in SUBSTRATE.items():
        cold = " ".join(tex.RECIPES[base].colors.split()[:7])
        tex.RECIPES[mat] = tex.Recipe(f"{cold} {PALETTES[element]} {gilt}",(88,178),(0,216),100,
                                      (1,2,3,4,5,6,6,2,3,4))
        tex.EMISSIVES.add(mat)


def surface(bone, name, face, chip):
    if name.startswith("ogive_"):
        return "star_chart" if face=="up" else BLUE
    if name.startswith("kiln_tile"):
        return "firebox" if face=="up" else IRON
    if name=="ignition_well":
        return "deep_bore" if face=="south" else IRON
    if name.startswith(("forged_arc","bushing_","iron_liner","anvil_","horn_socket_","tie_",
                        "grate_","flute_","barb_","heel_fang","spoke_","swage_","rim_")):
        return IRON
    if name.startswith("lance_"):
        _,a,i = name.split("_")
        return IRON if int(i)==(2 if abs(float(a)) in (22.5,157.5) else 3) else BLUE
    if name.startswith(("haunch_", "cheek_", "taper_", "flare_", "crown_spoke", "comb_ridge")):
        return GOLD if name.startswith("cheek_inlay") else BLUE
    if name in ("backstrap","support_grip","palm_swell","shoulder_pad","keel"):
        return HIDE
    if name.startswith(("stop_", "ferrule")):
        return GOLD if face not in ("up","down") else IRON
    if name.startswith("seal_"):
        return GOLD if face in ("up","down") else IRON
    return (IRON,BLUE,IRON,GOLD,HIDE,IRON)[chip]


def stroke(data, path, value, width=1, closed=False):
    """Connected pixel cuts, following the specified corners and landings."""
    h,w = data.shape
    if closed:
        path = [*path,path[0]]
    def mark(x,y):
        data[max(0,y):max(0,y+width),max(0,x):max(0,x+width)] = value
    for (x,y),(u,v) in zip(path,path[1:]):
        count = max(1,abs(u-x),abs(v-y))
        last = y
        for i in range(count+1):
            a,b = round(x+(u-x)*i/count),round(y+(v-y)*i/count)
            mark(a,last)
            mark(a,b)
            last=b


def sweep(b, points, shade, relief, width=1):
    path = [(round(x*(b.w-1)),round(y*(b.h-1))) for x,y in points]
    stroke(b.tone,path,shade,width)
    stroke(b.height,path,relief,width)


def iron(b,name,side):
    w,h = b.w,b.h
    poll = name.endswith("poll")
    wear = poll or name.startswith(("swage","lance_")) or (
        name.startswith(("barb_","heel_fang")) and name.endswith("_2"))
    band = name.startswith(("forged_arc","bushing_","rim_","bore_lip"))
    low = 1 if name.startswith(("grate_", "iron_liner","cord","flute_")) else 2
    b.volume(low+.27-.52*b.v+.14*b.u,1.55-2.7*b.v)
    if band:
        # Heel of the forging, with a short bevel that continues around the circumference.
        b.tone[:]=2 if side in ("up","south","north") else 1
        b.dab(b.y==h-1,1,125)
        if h>=3:
            b.dab(b.y==0,3,131)
        if h>4 and w>5:
            b.dab((b.y==h-2)&(b.x<w*.68),2,126)
    if min(w,h)>=4:
        for _ in range(1+w*h//76):
            x,y=b.rng.randrange(0,w-2),b.rng.randrange(1,h-1)
            shade=b.rng.choice([low-1,low,low+1])
            b.stamp(x,y,b.rng.choice([("..cc","ccc."),("ccc.",".cc."),("ccccc","..cc."),("cc","cc")]),
                    {"c":(shade,b.rng.choice([125,127,129]))})
    if name.startswith("tie_") and min(w,h)>=2:
        if w>h:
            b.dab(b.y==0,3,130)
        else:
            b.dab(b.x==0,3,130)
    if wear:
        if min(w,h)>=3:
            b.dab((b.x==0)&(b.y<h*.65),3,130)
            b.dab((b.y==0)&(b.x<w*.72),4,132)
            b.dab((b.y==h-1)&(b.x>w*.48),1,124)
        if poll and side=="up":
            sweep(b,[(0,.63),(.31,.43),(.70,.38),(.92,.08)],4,132)
            b.dab((b.y==0)&(b.x<3),5,133)
        if name.startswith("lance_"):
            b.dab((b.y<2) if h>w else (b.x<2),4,131)
    if name in ("heel_plate","drum_lock","tang","bridge") and min(w,h)>6:
        sweep(b,[(0,.18),(.17,.18),(.27,.29),(.88,.29)],1,123)
        sweep(b,[(.26,.36),(.78,.36)],3,130)


def indigo(b,name,side):
    # All the long gestures follow the direction of the stock or the taper.
    w,h=b.w,b.h
    spine=name.startswith(("lance_","crown_spoke","taper","flare_"))
    b.volume(2.85 + .47*(1-b.v) - .57*b.u, 1.9-3*b.v)
    if min(w,h)<3 or max(w,h)<6:
        return
    upright=h>w
    def ridge(points,tone,level,width=1):
        sweep(b,[(y,x) for x,y in points] if upright else points,tone,level,width)
    if side in ("west","north"):
        ridge([(.01,.63),(.17,.51),(.42,.44),(.64,.23),(.87,.16)],2,125)
        ridge([(.03,.49),(.24,.34),(.41,.31),(.62,.13)],4,131)
        ridge([(.5,.89),(.68,.66),(.89,.56),(1,.31)],1,124)
    else:
        ridge([(0,.24),(.24,.19),(.57,.32),(.83,.28),(1,.09)],4,131)
        ridge([(.13,.44),(.31,.40),(.62,.52),(.77,.47),(.96,.30)],2,125)
        ridge([(.31,.87),(.59,.79),(.83,.58),(1,.52)],1,124)
    if spine:
        ridge([(0,.04),(.27,.03),(.42,.11)],4,132)
    if min(w,h)>=7:
        ridge([(.04,.74),(.14,.60),(.35,.58)],3,130)
        if name.startswith(("cheek","haunch","flank","scute","cap_")):
            ridge([(.49,.80),(.70,.57),(.83,.49),(.99,.49)],4,131)
            ridge([(.02,.17),(.26,.06)],5,132)
        b.stamp(w//3,h//3,("...dd",".ddd.","dd..."),{"d":(2,126)})


def binding(b, name):
    # Bias-cut leather. Each lap has a shadow, compressed seam and turned return.
    b.volume(2.76+.34*b.u-.50*b.v,1.5-3*b.v)
    b.tone[:]=b.tone.clip(2,4)
    if min(b.w,b.h)<4:
        return
    if name in ("palm_swell","backstrap","support_grip","keel"):
        vertical=name in ("palm_swell","backstrap")
        x,y=(b.x,b.y) if vertical else (b.y,b.x)
        span=b.h if vertical else b.w
        for start in (-5,2,9,15,22,29):
            seam=y-start-(x*.48).astype(int)
            b.dab(seam==0,1,123)
            b.dab((seam==1)&(x>0),3,130)
            b.dab((seam==2)&(x>1)&(x<7),4,132)
        b.dab((y<2)|(y>span-3),2,126)
    else:
        sweep(b,[(.09,.2),(.22,.13),(.77,.13)],4,131)
        sweep(b,[(.85,.28),(.85,.67),(.72,.79)],2,125)


def gilt(b):
    b.volume(2.73+.48*b.u-.94*b.v,1.8-3*b.v)
    b.tone[:]=b.tone.clip(1,4)
    if min(b.w,b.h)>=3:
        b.dab((b.y==0)&(b.x<.74*b.w),4,131)
        b.dab((b.y==b.h-1)&(b.x>b.w*.33),1,124)
    if min(b.w,b.h)>=5:
        b.stamp(1,1,("..oo","ooo."),{"o":(2,126)})


@lru_cache(None)
def chart(w,h):
    """One unwrapped chart per half revolution. The star sits above the lateral flat.
    The two meridians, equator, nodes and rays cross the adjoining bevels."""
    assert (w,h)==(9,23)
    grid=np.zeros((h,4*w),np.uint8)
    def line(points,t,loop=False):
        stroke(grid,points,t,closed=loop)
    # Engraved arcs and spokes. The faint outer orbit is aged leaf.
    line([(0,9),(3,9),(7,5),(12,4),(17,5),(21,8),(26,9),(29,13),(35,13)],14)
    line([(0,15),(5,15),(9,18),(16,19),(21,16),(25,16),(30,11),(35,11)],15)
    line([(5,11),(8,7),(15,6),(20,9),(21,13),(17,17),(9,17),(5,14)],15,True)
    line([(0,12),(6,12),(9,12)],9)
    line([(17,12),(24,12),(29,12),(35,12)],9)
    line([(3,6),(7,8),(10,9)],9)
    line([(16,14),(22,18)],9)
    line([(4,18),(8,15),(10,14)],9)
    line([(16,9),(22,6)],9)
    line([(13,4),(13,8)],10)
    line([(13,15),(13,19)],10)
    line([(10,10),(12,8),(15,8),(17,10),(17,13),(15,15),(12,15),(10,13)],11,True)
    line([(7,9),(10,6),(16,6),(19,9)],9)
    line([(7,14),(10,17),(16,17),(19,14)],9)
    grid[10:14,11:16]=0
    grid[11:13,12:14]=13
    for x,y in [(3,6),(20,7),(21,16),(26,11),(31,10),(5,15)]:
        grid[y:y+2,x:x+2]=11
    line([(26,12),(28,8),(31,8),(33,6)],15)
    line([(27,12),(30,16),(33,16),(35,18)],9)
    return grid


def kindle(b,mat,name):
    # Separate the dark iron between channels from the actual fire mask.
    h,w=b.h,b.w
    if mat=="star_chart":
        offset=((int(name.split("_")[1])//45-1)%4)*w
        marks=chart(w,h)[:,offset:offset+w].copy()
        b.tone[:]=np.minimum(4,b.tone)
        b.tone[marks>0]=marks[marks>0]
        b.height[marks>0]=123
        b.height[marks>10]=121
    elif mat=="firebox":
        # Slag shelves fold back around a seam of white-hot fuel. Stagger the
        # two sides while keeping the dark steel seats at the same heights.
        b.dab(b.x>=0,2,127)
        b.dab((b.x==0)|(b.x==w-1),1,129)
        b.dab((b.x>=1)&(b.x<w-1)&(b.y>1)&(b.y<h-2),7,124)
        sweep(b,[(.24,.12),(.34,.32),(.26,.58),(.58,.80)],9,123,3)
        sweep(b,[(.67,.22),(.56,.36),(.47,.55),(.23,.72),(.31,.86)],10,122,2)
        sweep(b,[(.41,.28),(.36,.48),(.49,.64)],11,121,2)
        b.stamp(3,9,("..ss",".ss.","ss.."),{"s":(12,121)})
        if name in ("kiln_tile_45","kiln_tile_225","kiln_tile_315"):
            b.tone[:]=b.tone[::-1].copy()
            b.height[:]=b.height[::-1].copy()
    else:
        b.dab(b.x>=0,1,128)
        b.dab((abs(b.x-6)+abs(b.y-6)<=7),8,125)
        b.dab((abs(b.x-6)+abs(b.y-6)<=5),10,123)
        b.dab((abs(b.x-6)+abs(b.y-6)<=3),12,121)
        b.dab((abs(b.u-.5)<.12)&(abs(b.v-.5)<.12),13,120)


def luminous(codes):
    return (codes>=7)&(codes<14)


def paint(mat,name,face,w,h,seed):
    b=tex.Brush(w,h,face,seed)
    base=SUBSTRATE.get(mat,mat)
    if base==BLUE:
        indigo(b,name,face)
    elif base==IRON:
        iron(b,name,face)
    elif base==HIDE:
        binding(b,name)
    else:
        gilt(b)
    if mat in ZONES:
        kindle(b,mat,name)
    tex.cluster(b.tone,b.height)
    if mat not in ZONES:
        middle=np.bincount(b.tone.ravel()).argmax()
        if np.mean(abs(b.tone.astype(int)-middle)<=1)<.55:
            b.tone[:]=b.tone.clip(max(0,int(middle)-1),int(middle)+1)
        if mat==HIDE and not (b.tone>=2).any():
            b.tone[:]=2
    tile=b.finish(mat)
    if mat in ZONES:
        cold=~luminous(b.tone)
        tile.maps["emissive"][cold]=0
        tile.maps["metallic"][~cold]=0
        tile.maps["roughness"][~cold]=112
        tile.maps["metallic"][cold]=np.where(b.tone[cold]>=14,204,48 if base==BLUE else 177)
        tile.maps["roughness"][cold]=np.where(b.tone[cold]>=14,113,155 if base==BLUE else 131)
    return tile, b.tone.copy()


def layout(doc):
    pigments(PRIMARY)
    _,owners=ownership(doc)
    faces,tiles,inks,uvs={},{},{},{}
    for i,e in enumerate(doc["elements"]):
        dims=np.maximum(1,np.floor(np.subtract(e["to"],e["from"])*PPU+.5)).astype(int)
        part,name=owners[e["uuid"]],e["name"]
        for j,(face,(a,b)) in enumerate(AXES.items()):
            k=f"{part}/{name}/{face}"
            f=e["faces"][face]
            mat=surface(part,name,face,f["texture"])
            tile,codes=paint(mat,name,face,int(dims[a]),int(dims[b]),11*i+j)
            if mat in ZONES:
                inks[k]=codes
            faces[k],tiles[k]=f,tile
    # 2 px edge dilation followed by 2 px of unoccupied space, including at shelf ends.
    x=y=1
    row=0
    for k,tile in sorted(tiles.items(),key=lambda p:p[1].size[::-1],reverse=True):
        w,h=tile.size
        if x+w+PAD*2>=SIZE:
            x,y,row=1,y+row,0
        u,v=x+PAD,y+PAD
        assert v+h+PAD<SIZE
        uvs[k]=[u,v,u+w,v+h]
        faces[k].update(uv=uvs[k],texture=4 if k in inks else 0)
        x+=w+2*PAD+2
        row=max(row,h+2*PAD+2)
    assert len(tiles)==6*len(doc["elements"])
    return tiles,inks,uvs


# At 10 fps the pressure front reaches the kiln in cell 1, bore and chart in
# cell 2. F5 of the shot and F63 of the reload both land on that peak.
GAINS=np.array([[0,.72,.67,.59],[0,.86,1,.79],[0,1,.96,1],[0,.90,.77,.85],
                [0,.81,.65,.69],[0,.73,.52,.56],[0,.67,.49,.52],[0,.69,.56,.55]])


def atlas(tiles,inks,uvs,element):
    pigments(element)
    base=dict(albedo=(15,17,25,255),normal=(128,128,255),height=128,metallic=0,
              roughness=153,emissive=(0,0,0))
    maps={k:np.full((SIZE,SIZE)+np.shape(v),v,np.uint8) for k,v in base.items()}
    zones=np.zeros((SIZE,SIZE),np.uint8)
    mixed=np.zeros_like(zones,bool)
    for k,t in tiles.items():
        u,v,r,s=uvs[k]
        patch=np.s_[v-PAD:s+PAD,u-PAD:r+PAD]
        if k in inks:
            codes=inks[k]
            hot=luminous(codes)
            rgb=tex.RECIPES[t.material].palette[codes]
            t.maps["albedo"][...,:3]=rgb
            t.maps["emissive"][:]=np.where(hot[...,None],rgb,0)
            zones[patch]=np.pad(hot,PAD,mode="edge")*ZONES[t.material]
            mixed[patch]=True
        for channel,arr in t.maps.items():
            maps[channel][patch]=np.pad(arr,[(PAD,PAD)]*2+[(0,0)]*(arr.ndim-2),mode="edge")
    maps["mer"]=np.dstack((maps["metallic"],maps["emissive"].max(2),maps["roughness"]))
    maps["emissive_anim"]=np.concatenate([
        np.rint(maps["emissive"]*gain[zones,None]).astype(np.uint8) for gain in GAINS])
    return maps,zones,mixed


def png_source(a):
    data=io.BytesIO()
    Image.fromarray(a).save(data,"PNG")
    return "data:image/png;base64,"+base64.b64encode(data.getvalue()).decode()


def embed(doc,element,maps,mixed):
    doc.update(name="Trembling Hels | "+element,model_identifier="trembling_hels_"+element,
               resolution=dict(width=SIZE,height=SIZE),textures=[],texture_groups=[])
    for name in ("Hels • Black iron", "Hels • "+element):
        doc["texture_groups"].append(dict(name=name,uuid=uid(name),is_material=True,material_config={}))

    def add(label,ch,a,moving=False):
        t=dict(name=label+".png",uuid=uid(label),id=str(len(doc["textures"])),path="",internal=True,
               visible=True,file_format="png",width=SIZE,height=len(a),uv_width=SIZE,uv_height=SIZE,
               group=doc["texture_groups"][int(moving)]["uuid"],pbr_channel=ch,source=png_source(a),
               render_mode="emissive" if moving and ch=="color" else "default")
        if moving:
            t.update(fps=10,frame_time=2,frame_order_type="loop",frame_interpolate=False)
        doc["textures"].append(t)
    for ch in ("albedo","normal","height","mer"):
        add(ch,"color" if ch=="albedo" else ch,maps[ch])
    # Active faces have passive metal and enamel on the same island. Preserve
    # their albedo and normal response even where the emission is exactly zero.
    strip=maps["emissive_anim"]
    backing=maps["albedo"].copy()
    backing[~mixed]=(15,17,25,255)
    movie=np.concatenate([backing]*8)
    hot=strip.any(2)
    movie[hot,:3]=strip[hot]
    movie[hot,3]=32
    add("emissive_anim","color",movie,True)
    for ch,neutral in (("normal",[128,128,255]),("height",128),("mer",[0,0,153])):
        texels=maps[ch].copy()
        texels[~mixed]=neutral
        movie=np.concatenate([texels]*8)
        if ch=="mer":
            movie[...,1]=strip.max(2)
        add("pulse_"+ch,ch,movie,True)
    variant(element).write_text(json.dumps(doc,ensure_ascii=False,separators=(",",":"))+"\n")


def maps_from(folder):
    return {k:np.array(Image.open(folder/(k+".png"))) for k in FILES}


def check_maps(tiles,inks,uvs,maps,zones,reference):
    result=tex.audit_deai_textures(tiles,uvs=uvs,atlas={ch:maps[ch] for ch in tex.CHANNELS})
    quiet=total=0
    minimum=100
    for name,t in tiles.items():
        u,v,r,s=uvs[name]
        if name not in inks:
            recipe=tex.RECIPES[t.material]
            keys=tex._rgb_key(t.maps["albedo"])
            tone=recipe.steps[(keys[...,None]==tex._rgb_key(recipe.palette)).argmax(2)]
            primary=np.bincount(tone.ravel()).argmax()
            calm=int((abs(tone-primary)<=1).sum())
            minimum=min(minimum,100*calm/tone.size)
            quiet+=calm
            total+=tone.size
        else:
            assert np.array_equal(zones[v:s,u:r]!=0,luminous(inks[name]))
        assert tex.pixel_defects(maps["mer"][v:s,u:r],"mer")== (0,0), name
    assert minimum>=55
    result.update(quiet_pct=round(100*quiet/total,4),min_face_quiet_pct=round(minimum,4),
                  quiet_texels=quiet,quiet_denominator=total)
    hot=zones>0
    frames=maps["emissive_anim"].reshape(8,SIZE,SIZE,3)
    assert np.array_equal(maps["emissive"].any(2),hot)
    assert np.array_equal(reference["emissive"].any(2),hot)
    assert np.array_equal(frames.any(3),np.broadcast_to(hot,frames.shape[:3]))
    assert np.array_equal(maps["mer"],np.dstack((maps["metallic"],maps["emissive"].max(2),maps["roughness"])))
    for k in ("mer","emissive_anim"):
        assert tex.pixel_defects(maps[k],k)==(0,0),k
    for k in inks:
        u,v,r,s=uvs[k]
        for a in frames:
            assert tex.pixel_defects(a[v:s,u:r],"emissive")== (0,0),k
    changed={}
    for key,image in maps.items():
        diff=image!=reference[key]
        if diff.ndim==3:
            diff=diff.any(2)
        if key=="emissive_anim":
            diff=diff.reshape(8,SIZE,SIZE)[:,~hot]
        elif key in ("mer","emissive","albedo"):
            diff=diff[~hot]
        changed[key]=int(diff.sum())
    assert not any(changed.values()),changed
    result.update(non_emissive_chassis_pixel_diff=sum(changed.values()),changes_by_map=changed,
                  emission_leaks=int(np.count_nonzero(maps["emissive"][~hot])+np.count_nonzero(frames[:,~hot])),
                  emissive_faces=len(inks),mask_pixels_including_pad=int(hot.sum()),
                  animated_orphans=0,animated_checkers=0,mer_checkers=0,mer_orphans=0)
    return result


def motion_audit(scene):
    channels=Counter(k["channel"] for a in scene.bb["animations"] for b in a["animators"].values()
                     for k in b["keyframes"])
    assert not channels["scale"]
    ends={k:[scene.collect_quads(k,f/FPS)[1] for f in (0,n)] for k,n in ENDS.items()}
    pairs=[(BANK,BANK),(BANK,DRAW)]+[(a,b) for a in (DRAW,AIM,SHOT,LOAD) for b in (AIM,SHOT,LOAD)]
    errors={f"{a} -> {b}":float(np.linalg.norm(ends[a][1]-ends[b][0],axis=1).max()) for a,b in pairs}
    assert max(errors.values())==0
    phases={k:math.floor(n*10/FPS)%8 for k,n in ENDS.items()}
    assert not any(phases.values())
    # Independently sample the exported cord endpoints at each 24 fps step.
    tracks=scene.clips[DRAW]
    slack=0.
    for f in range(ENDS[DRAW]+1):
        def value(b,ch):
            return V(fast.eval_channel(tracks[b][ch],f/FPS,ZERO))
        for s,side in [(-1,"left"),(1,"right")]:
            n=V([13.92*s,0,17.47])
            p=V([7.52*s,0,20.35])
            anchor=V([7.247193*s,0,7.2])
            eye="draw_cord_"+side
            arm=p+R(*value("bow_shield_"+side,"rotation"))@(n-p)+value("trunnion_slide","position")
            tip=anchor+R(*value(eye,"rotation"))@(n-anchor)+value(eye,"position")
            slack=max(slack,float(np.linalg.norm(tip-arm)))
    assert slack<=1e-6
    return dict(fps=FPS,last_frames=ENDS,scale_channels=channels["scale"],keyframes=dict(channels),
                max_cord_error_bb=slack,texture_end_cells=phases,joins_bb=errors,maximum_join_error_bb=max(errors.values()),
                dimensions_bb={k:xyz(np.ptp(ends[k][0],axis=0)) for k in (BANK,AIM)})


def export():
    doc=sculpt()
    choreography(doc)
    tiles,inks,uvs=layout(doc)
    reports={}
    for element in PALETTES:
        maps,zones,mixed=atlas(tiles,inks,uvs,element)
        folder=TEXTURES/"Variants"/element
        folder.mkdir(parents=True,exist_ok=True)
        for k,a in maps.items():
            tex.save_channel(folder/(k+".png"),"emissive" if k=="emissive_anim" else k,a)
        saved=maps_from(folder)
        if element==PRIMARY:
            reference=saved
        reports[element]=check_maps(tiles,inks,uvs,saved,zones,reference)
        embed(doc,element,saved,mixed)
        scene=fast.BBScene(variant(element))
        for key in ("elements","outliner","animations","groups"):
            assert scene.bb[key]==doc[key]
        for i,k in enumerate(("albedo","normal","height","mer")):
            a=scene.textures[i]["arr"]
            assert np.array_equal(a[...,0] if k=="height" else a[...,:saved[k].shape[2]],saved[k])
        light=saved["emissive_anim"]
        movie=scene.textures[4]["arr"]
        assert np.array_equal(movie[...,3]<255,light.any(2))
        assert np.array_equal(np.where(movie[...,3:4]<255,movie[...,:3],0),light)
        assert np.array_equal(scene.textures[7]["arr"][...,1],light.max(2))
        if element==PRIMARY:
            primary=scene
            shutil.copyfile(variant(element),MODEL/(STEM+".bbmodel"))
            for k in FILES:
                shutil.copyfile(folder/(k+".png"),TEXTURES/(k+".png"))
        print(element, "export and re-read OK",flush=True)
    assert (MODEL/(STEM+".bbmodel")).read_bytes()==variant(PRIMARY).read_bytes()
    audit=motion_audit(primary)
    stats=dict(**reports[PRIMARY],variants=reports,animation=audit,ppu=PPU,padding_px=PAD,
               cubes=len(primary.elements),bones=len(primary.groups),meshes=0,element=PRIMARY,
               min_dimension_bb=round(min(min(np.subtract(e["to"],e["from"])) for e in doc["elements"]),6),
               emission_frames=8,emission_fps=10,geometry_and_uv_identical=True)
    (PREVIEW/"deai_metrics.json").write_text(json.dumps(stats,indent=2)+"\n")
    print(stats["cubes"],stats["bones"],stats["quiet_pct"],audit)
    return stats


# Offline studio. Both projection and animation come from the saved models.
@lru_cache(maxsize=2)
def project(element):
    return fast.BBScene(variant(element)),maps_from(TEXTURES/"Variants"/element)


def lens(quads,size,direction,margin,roll=0,focus=None,extent=None):
    width,height=size
    basis,_=pbr.camera(direction,quads,width,height,1)
    basis=pbr.unit(basis.T).T @ R(0,0,roll)
    corners=np.vstack([q[0] for q in quads]) if extent is None else extent
    p=corners@basis
    center=(p.max(0)+p.min(0))*.5
    scale=min(np.array(size)/np.ptp(p[:,:2],axis=0))/margin
    if focus:
        target,span=focus
        center=V(target)@basis
        scale=width/span
    return basis*[scale,scale,1], [width*.5,height*.5,0]-center*[scale,scale,1]


def backdrop(size,base=(64,73,88),lift=(68,69,69)):
    w,h=size
    y,x=np.ogrid[0:h,0:w]
    k=np.exp(-2.65*((x/w-.53)**2+1.26*(y/h-.44)**2))
    return Image.fromarray(np.uint8(base+k[...,None]*lift))


def studio(size,direction,clip=AIM,f=0,element=PRIMARY,margin=1.09,roll=0,focus=None,
           extent=None,aa=1,phase=None,hero=False):
    scene,maps=project(element)
    quads,_=scene.collect_quads(clip,f/FPS)
    w,h=res=[round(n*aa) for n in size]
    camera=lens(quads,res,direction,margin,roll,focus,extent)
    visible=quads
    if focus:
        visible=[]
        for q in quads:
            xy=(q[0]@camera[0]+camera[1])[:,:2]
            if (xy.max(0)>=0).all() and (xy.min(0)<res).all():
                visible.append(q)
    mask,hits=pbr.raster(visible,camera,w,h)
    cell=int(f*10/FPS)%8 if phase is None else phase
    light=maps["emissive_anim"][cell*SIZE:(cell+1)*SIZE]
    diffuse=maps["albedo"].copy()
    lit=light.any(2)
    diffuse[lit,:3]=light[lit]
    # Park the diorama's fixed amber lamp out of range. Only the actual visible
    # hits from this finish supply the colored penumbra around the apertures.
    view=camera[0][:,2]
    rgb,emission=pbr.shade(quads,hits,view,dict(maps,albedo=diffuse,emissive=light),Y*1e5)
    fresnel=(1-np.clip(hits[:,11:14]@view,0,1))**3
    rgb+=fresnel[:,None]*[.013,.023,.044]
    rgb*=1.14
    upper=np.maximum(0,rgb-.60)
    rgb=np.minimum(rgb,.60)+.40*upper/(upper+.40)
    px=np.where(rgb<=.0031308,12.92*rgb,1.055*rgb**(1/2.4)-.055)
    if hero:
        page=backdrop(res,(22,29,46),(105,104,102))
    else:
        page=backdrop(res)
    field=np.array(page)
    field[mask]=np.rint(px*255).clip(0,255).astype(np.uint8)
    if lit.any():
        halo=np.zeros_like(field)
        halo[mask]=np.uint8(np.sqrt(emission.clip(0,1))*255)
        glow=Image.fromarray(halo)
        for r,gain in ((.005,.36),(.018,.22)):
            soft=np.asarray(glow.filter(ImageFilter.GaussianBlur(max(1,r*min(w,h)))))
            field=np.minimum(255,field+soft*gain).astype(np.uint8)
    out=Image.fromarray(field)
    return out if aa==1 else out.resize(size,Image.Resampling.LANCZOS)


INK="#111621"
PAPER="#F4EBDD"
MUTED="#ADBACB"
COPPER="#EEA058"


def label(canvas,p,text,size,color=PAPER,kind="title",anchor="lm"):
    family,index,fallback={
        "title":("Avenir Next Condensed.ttc",0,"DejaVuSans-Bold.ttf"),
        "body":("Avenir Next.ttc",2,"DejaVuSans.ttf"),
        "mono":("Menlo.ttc",0,"DejaVuSansMono.ttf")
    }[kind]
    try:
        font=ImageFont.truetype("/System/Library/Fonts/"+family,size,index=index)
    except OSError:
        font=ImageFont.truetype(fallback,size)
    ImageDraw.Draw(canvas).text(p,text,font=font,fill=color,anchor=anchor)


def page(size,title,note):
    w,h=size
    out=Image.new("RGB",size,INK)
    d=ImageDraw.Draw(out)
    d.rectangle((0,0,14,133),fill=COPPER)
    label(out,(50,67),"TREMBLING HELS",66)
    label(out,(805,68),title,38,COPPER,"body")
    label(out,(w-46,68),note,27,MUTED,"mono","rm")
    return out


def panel(canvas,rect,title,note,direction,**kwargs):
    x,y,w,h=rect
    label(canvas,(x+20,y+35),title,33)
    label(canvas,(x+w-22,y+36),note,23,MUTED,"mono","rm")
    canvas.paste(studio((w-4,h-72),direction,**kwargs),(x+2,y+69))


def hero():
    studio((2496,1440),(-.9,.54,1.08),margin=1.125,phase=2,aa=1.3,hero=True).save(PREVIEW/"pbr_hero.png")


def showcase():
    out=page((3360,2450),"GOGMA ARTIAN   /   HEAVY BOWGUN","26    GOGMAZIOS    /    FIRE BLAST")
    panel(out,(0,134,1680,635),"01    LEFT PROFILE","-X",(-1,0,0),phase=2,aa=1.35)
    panel(out,(1680,134,1680,635),"02    RIGHT PROFILE","+X",(1,0,0),phase=2,aa=1.35)
    panel(out,(0,769,1570,867),"03    AIMING","CROWN  /  DRAWN",(-.82,-.39,.98),phase=2,aa=1.25)
    panel(out,(1570,769,895,867),"04    BORE","+Z",(0,0,1),phase=2,aa=1.35)
    panel(out,(2465,769,895,867),"05    STOCK","-Z",(0,0,-1),aa=1.35)
    panel(out,(0,1636,1080,814),"06    ASTROLABE","NOSE CONE",(-.84,-.31,.88),
          focus=((0,0,29),15.9),phase=1,aa=1.25)
    panel(out,(1080,1636,1120,814),"07    FURNACE","FEED LOCK",(-1,.16,.23),
          focus=((-2,-2.44,-5.15),23.6),phase=2,aa=1.25)
    panel(out,(2200,1636,1160,814),"08    REAR THREE-QUARTER","SHOULDER REST",(1,.43,-.89),aa=1.25)
    out.save(PREVIEW/"showcase_sheet.png")


def variants_plate():
    out=page((3200,2840),"GOGMA ARTIAN   /   FIVE ELEMENTS","SAME CHASSIS    /    PULSE 03")
    for x,t in ((30,"ELEMENT"),(351,"DEPLOYED"),(1810,"ASTROLABE   /   BORE"),(2508,"FURNACE")):
        label(out,(x,178),t,30,MUTED)
    for i,el in enumerate(PALETTES):
        y=220+524*i
        hue="#"+PALETTES[el].split()[4]
        draw=ImageDraw.Draw(out)
        draw.line((30,y,298,y),fill="#3E4B60",width=2)
        label(out,(34,y+174),f"0{i+1}",30,hue,"mono")
        for j,name in enumerate(el.split("_")):
            label(out,(32,y+238+61*j),name.upper(),54,PAPER)
        for j,c in enumerate(PALETTES[el].split()):
            draw.rectangle((34+33*j,y+369,63+33*j,y+384),fill="#"+c)
        for x,w,angle,detail in [(326,1452,(-1,.223,.65),None),
                                 (1778,709,(-.8,-.31,.92),((0,0,29),15.2)),
                                 (2487,713,(-1,.18,.25),((-1,-.37,-.61),13.8))]:
            out.paste(studio((w-5,519),angle,element=el,focus=detail,phase=2,aa=1.2),(x,y))
    out.save(PREVIEW/"element_variants_sheet.png")


def motion():
    out=page((3500,2192),"MECHANICAL SEQUENCE","24 FPS    /    10 FPS LIGHT")
    panel(out,(0,134,1750,662),"01    SHEATHED FOLDED","F00   /   56.10 BB",
          (.63,1.7,.1),clip=BANK,aa=1.18)
    panel(out,(1750,134,1750,662),"02    AIMING IDLE","F00   /   73.62 BB",(-1,.05,.08),aa=1.18)
    scene,_=project(PRIMARY)
    rows=[
        (DRAW,"03    UNSHEATHE   /   UNFOLD","180° STOCK    +    TWIN BOW SHIELDS",
         (0,12,17,30,58),(.52,1.6,.08)),
        (SHOT,"04    HEAVY RECOIL","2.68 BB BARREL TRAVEL    +    0.94 BB CHAMBER TRAVEL",
         (0,5,8,16,39),(-1,-.08,.36)),
        (LOAD,"05    DRUM RELOAD","RELEASE    /    LOWER    /    RESEAT    /    IGNITE",
         (0,23,33,49,63),(-1,.05,.14))]
    for i,(clip,title,note,samples,view) in enumerate(rows):
        y=796+i*465
        label(out,(28,y+41),title,34)
        label(out,(3474,y+41),note,23,MUTED,"mono","rm")
        views=[scene.collect_quads(clip,f/FPS) for f in samples]
        bounds=np.vstack([p for q,p in views])
        for j,((q,p),f) in enumerate(zip(views,samples)):
            # The same projection at every stop retains recoil displacement.
            spec=dict(res=[1112,534],view=view,margin=1.085,t=f/FPS)
            im=fast.rasterize_scene(scene,q,p,spec,bg_rgb=(155,164,178),fixed_pts=bounds)
            out.paste(im.resize((696,334),Image.Resampling.LANCZOS),(j*700+2,y+77))
            label(out,(j*700+22,y+438),f"F{f:02d}",24,COPPER,"mono")
            label(out,(j*700+673,y+438),f"{f/FPS:.3f} s",21,MUTED,"mono","rm")
    out.save(PREVIEW/"morph_strip.png")


def materials():
    scene,maps=project(PRIMARY)
    out=page((2580,2332),"SIX PBR CHANNELS","768 PX   /   4 PX PER BB")
    items=[("albedo","ALBEDO","sRGB"),("normal","NORMAL","+Y"),("height","HEIGHT","LINEAR"),
           ("metallic","METALLIC","LINEAR"),("roughness","ROUGHNESS","LINEAR"),("emissive","EMISSION","sRGB")]
    for i,(name,title,note) in enumerate(items):
        x,y=46+860*(i%3),152+883*(i//3)
        label(out,(x,y+33),title,34)
        label(out,(x+768,y+33),note,24,MUTED,"mono","rm")
        out.paste(Image.fromarray(maps[name]).convert("RGB"),(x,y+77))
    label(out,(48,1951),"NOSE CONE   /   UNWRAPPED STAR CHART",32)
    label(out,(2532,1951),"8 CELLS   /   10 FPS",26,MUTED,"mono","rm")
    uv={e["name"]:e["faces"]["up"]["uv"] for e in scene.elements.values() if e["name"].startswith("ogive_")}
    for i,a in enumerate(maps["emissive_anim"].reshape(8,SIZE,SIZE,3)):
        sectors=[]
        for n in (45,90,135,180):
            x,y,r,b=uv[f"ogive_{n}"]
            sectors.append(a[y:b,x:r])
        tile=Image.fromarray(np.hstack(sectors)).resize((288,184),Image.Resampling.NEAREST)
        out.paste(tile,(47+314*i,2012))
        label(out,(47+314*i,2243),f"0{i+1}   {i*100:03d} ms",23,COPPER,"mono")
    out.save(PREVIEW/"pbr_channels_sheet.png")


def documentation(stats):
    main=MODEL/(STEM+".bbmodel")
    info=dict(id="26",folder=ROOT.name,name_en="Trembling Hels",name_zh="巨戟龙重弩",monster="Gogmazios",
              weapon_class="Heavy Bowgun",family="Wave_A_Gogmazios",version="v3",status="completed",
              blind_audit_score=None,w1_blind_audit_score=9.7,cubes=stats["cubes"],bones=stats["bones"],meshes=0,
              bbmodel=str(main.relative_to(ROOT)),bbmodel_sha256=hashlib.sha256(main.read_bytes()).hexdigest(),
              primary_element=PRIMARY,variant_elements=list(PALETTES),
              variant_bbmodels=[str(variant(el).relative_to(ROOT)) for el in PALETTES],
              animations=list(ENDS),fps=FPS,resolution=dict(width=SIZE,height=SIZE),
              dimensions_bb=stats["animation"]["dimensions_bb"],texture_channels=list(tex.CHANNELS),
              packed_texture="Textures/mer.png",flipbook=dict(path="Textures/emissive_anim.png",frames=8,fps=10),
              audit="Preview/deai_metrics.json")
    (ROOT/"weapon.json").write_text(json.dumps(info,indent=2,ensure_ascii=False)+"\n")
    links="\n".join(f"| {el.replace('_',' ').title()} | [Model]({variant(el).relative_to(ROOT)}) | "
                    f"[Eight maps](Textures/Variants/{el}/) |" for el in PALETTES)
    body=f"""# 26 · Trembling Hels

Gogma Artian Heavy Bowgun from Monster Hunter Wilds TU4. Open the [Fire Blast project](Model/Gogmazios_HBG.bbmodel) in Blockbench Free. The edit pose is drawn, with the muzzle pointing along +Z and the drum mounted on the left.

[Showcase](Preview/showcase_sheet.png) · [Motion](Preview/morph_strip.png) · [Element comparison](Preview/element_variants_sheet.png) · [Channels](Preview/pbr_channels_sheet.png) · [Audit](Preview/deai_metrics.json)

![Trembling Hels with the furnace lit](Preview/pbr_hero.png)

## Five finishes

Each project embeds the complete material set. The [main textures](Textures/) and main model duplicate Fire Blast. Thunder Gold gives the muzzle and furnace the amber light seen in the reference close-up. The cool iron, indigo, leather and smoked gold keep the same pixels in all five finishes.

| Element | Blockbench | Textures |
| --- | --- | --- |
{links}

## Motion at 24 fps

| Clip | Frames | Action |
| --- | --- | --- |
| `sheathed_folded` | 0–96 loop | The shoulder stock rests against the right side. The shields fold back and the slide retracts 5.18 BB. The bore and furnace close while the chart stays visible. |
| `unsheathe_unfold` | 0–58 | The 180° stock reaches its stop at F25. The cage extends, the two wings open and the cord ends feed through their guides. The furnace opens at F40. |
| `aiming_idle` | 0–96 loop | Four seconds of breathing around the shoulder contact. |
| `heavy_recoil_fire` | 0–39 | The barrel travels 2.68 BB at F5. The chamber follows with 0.94 BB at F7. The muzzle rises, the feed indexes and the spring settles. |
| `drum_reload` | 0–77 | The furnace closes and the drum moves outward before it drops. The six-sided drum seats at F60. The furnace opens again at F63. |

Start folded, play the unfold, then switch between aiming, recoil and reload at clip boundaries. Reverse the unfold for the return to carry. Each moving part uses rotation or translation. The 14 measured transitions, including both idle loops, have zero endpoint displacement.

## Engraving and heat

The chart wraps across eight indigo nose facets. A recessed bore face and eight moving furnace tiles share its element palette. Six lengthwise iron flutes and sixteen transverse ribs break up the furnace light. Retracting the tiles beneath the dark liner extinguishes the chamber on reload, independently of texture playback.

The 768 × 768 maps use 4 px/BB with 2 px of edge extension on each face. Albedo and emission are sRGB. The other maps store OpenGL +Y normals, height, metallic and roughness. The [MER map](Textures/mer.png) packs metallic, maximum emission and roughness in RGB order. The two embedded Blockbench material groups separate the static chassis and the moving light. Unlit portions of the glowing faces keep their underlying material.

The [emission strip](Textures/emissive_anim.png) has eight vertical cells at 10 fps. Start the texture clock at cell zero to align the peak with F5 of recoil and F63 of reload. For external playback use `floor(10 × clip_seconds) % 8`. A viewer that runs its texture clock independently can shift the pulse relative to the mechanical motion.

## Build and verification

The [approved W1 model](Model/Gogmazios_HBG_W1.bbmodel) supplies the original sculpt. The [W2 builder](Source/build_gogmazios_hbg_v3.py) replaces the raised nose guides, fits the hexagonal drum, adds the furnace assembly and exports {stats['cubes']} cubes, {stats['bones']} bones and zero meshes. Length measures 73.618 BB drawn and 56.099 BB folded.

The saved maps passed the supplied face audit across {stats['faces']:,} UV islands per finish. Quiet coverage on non-emissive faces is {stats['quiet_pct']:.2f}% overall and at least {stats['min_face_quiet_pct']:.2f}% per face. No UV overlaps, checkerboards, orphan pixels, emission leaks or changed chassis pixels were found. The model and animation checks use the supplied offline readers. Live Blockbench playback and the W2 blind grade remain unverified.

Run `/usr/bin/python3 -B Source/build_gogmazios_hbg_v3.py` with NumPy, Pillow, the W1 model and the three supplied modules in `_inputs/`. Use `--export` for models, maps, metrics and metadata, or `--preview` to rebuild the five plates from saved files.
"""
    (ROOT/"README.md").write_text(body,encoding="utf-8")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group()
    group.add_argument("--export",action="store_true",help="Build the models, maps, audit and documentation.")
    group.add_argument("--preview",action="store_true",help="Render the five plates from disk.")
    args=parser.parse_args()
    for folder in (MODEL,TEXTURES,VARIANTS,PREVIEW):
        folder.mkdir(parents=True,exist_ok=True)
    if not args.preview:
        documentation(export())
    if not args.export:
        for render in (hero,showcase,motion,materials,variants_plate):
            render()
            print(render.__name__,flush=True)


if __name__=="__main__":
    main()
