#!/usr/bin/env python3
"""Malzeno Lance W2. Reuse the approved W1 sculpt, with no external art dependencies."""
import argparse
import base64
from collections import Counter
from copy import copy
import io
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

W1 = ROOT / "Model/Malzeno_Lance_W1.bbmodel"
FINAL = ROOT / "Model/Malzeno_Lance.bbmodel"
OUT, ART = ROOT / "Preview", ROOT / "Textures"
N, PAD, PPU = 736, 2, 4
FPS = 24
PULSE = (.24, .33, .54, .82, 1., .86, .56, .34)
CLIPS = {"sheathed_back": 96, "unsheathe_extend": 58, "noble_guard": 96,
         "blood_thrust_counter": 40, "sheathe_retract": 58}
CARRY, DRAW, GUARD, STRIKE, RETURN = CLIPS
rot = fast.matrix_zyx


def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "malzeno/lance/v3/" + key))


def write_json(path, obj, compact=False):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=None if compact else 2,
                               separators=(",", ":") if compact else None) + "\n", encoding="utf8")


def group_map(scene):
    result = {}

    def visit(node):
        name = scene.groups[node["uuid"]]["name"]
        for child in node["children"]:
            if isinstance(child, dict):
                visit(child)
            else:
                result[child] = name

    for root in scene.bb["outliner"]:
        visit(root)
    return result


# Motion is authored at the grips. Each row holds shield translation, shield
# angles, lance translation, lance angles, then the inner tube's local Y.
def euler(m):
    return np.degrees([math.atan2(m[2, 1], m[2, 2]), math.asin(-m[2, 0]),
                       math.atan2(m[1, 0], m[0, 0])])


def interpolate(frame, keys):
    for (a, p), (b, q) in zip(keys, keys[1:]):
        if frame <= b:
            t = max(0., (frame-a)/(b-a))
            return np.asarray(p) + (np.asarray(q)-p)*t*t*(3-2*t)
    return np.asarray(keys[-1][1])


def choreography(scene):
    groups = {g["name"]: g for g in scene.groups.values()}
    sh, ln = (np.array(groups[k]["origin"]) for k in ("shield_root", "lance_root"))
    # At a 34 degree roll the shaft rests on both inclined lips. Solve the
    # two supporting lines of the open saddle in the shield's XY elevation.
    cant = rot(90, 0, 34)
    pole = np.vstack([scene.cube_data[k][0] for k, e in scene.elements.items()
                      if e["name"] == "Inner pole"])
    cross = ((pole-ln) @ cant.T)[:, :2]
    lips = [scene.cube_data[k][0] for k, e in scene.elements.items()
            if e["name"] == "Rest lining" and e["origin"][0] > sh[0]]
    lips_xy, seats = [], []
    for verts, ends in [(lips[1], [6, 4]), (lips[3], [2, 0])]:
        a, b = verts[ends] - sh
        slope = (b[1]-a[1])/(b[0]-a[0])
        intercept = a[1]-slope*a[0]
        lips_xy.append((slope,intercept))
        seats.append((slope,intercept+max(slope*cross[:,0]-cross[:,1])))
    (m, c), (u, v) = seats
    x = (v-c)/(m-u)
    anchor = np.array([x, m*x+c, -sh[2]])

    def brace(params):
        shift, angle, station = params[:3], params[3:6], params[6]
        matrix = rot(*angle)
        hand = sh + shift + matrix @ (anchor - [0, 0, station-ln[1]])
        return np.r_[shift, angle, hand-ln, euler(matrix @ cant), 0.]

    ready = np.array([3.8, -1.4, 7.85, -3, 6, -3, 22.0])
    lock = brace(ready)
    carry = np.array([7.5, 2.4, 0, 0, 0, 0, -15.8, .5, -8.1, 0, 0, -31, -12.])
    salute = np.array([2., .1, 5., -6, -18, -5, -1., 6, -6, 16, -5, -34, 0.])
    lift = lock.copy()
    lift[6:9] += [1.25, 3.6, -.7]
    lift[9] -= 6
    motion = {}
    motion[CARRY] = [carry + math.sin(math.pi*i/CLIPS[CARRY])**2 *
                     np.array([.13,.34,.12, .9,-1.2,.7, .08,.38,.09, .7,-1.,.65,0])
                     for i in range(CLIPS[CARRY]+1)]
    sweep = [
        (0, carry),
        (7, [6.8,2.6,1, -3,-7,-2, -13.7,2,-11, 0,-4,-39,-12]),
        (15,[2.2,1.25,5, -8,-22,-11, -1,7,-10, 5,-10,-41,-12]),
        (20,[1.6,.7,5.6, -9,-20,-8, .7,8.5,-7, 13,-8,-29,-12]),
        (28,salute),
        (30,salute + [0,-.12,0, 0,0,0, -.22,-.46,-.31, 1,0,1,0]),
        (36,[2.8,-.6,7.1, -8,-4,-5, 1.5,11,-8, 52,6,-11,0]),
        (43,lift), (48,lock)]
    motion[DRAW] = [interpolate(i, sweep) for i in range(49)]
    # Let the shield take the weight of the shaft, then settle. Both loops
    # span exactly five pulses. Each transition ends in the first pulse cell.
    settle = np.array([.12,-.28,.58,-.6,.4,-.5,-.35])
    motion[DRAW].extend(brace(ready+settle*math.sin(math.pi*i/10)**2)
                        for i in range(1,11))
    for i, row in enumerate(motion[DRAW]):
        row[-1] = interpolate(i, [(18,-12.),(23,-7.85),(27,-.84),(28,0.)])
    breath = np.array([-.3,.32,.82,-1.25,1.4,1.,-.38])
    weight = np.array([.22,-.16,.38,.52,-.8,.42,-.22])
    motion[GUARD] = [brace(ready + breath*math.sin(math.pi*i/48)**2 +
                           weight*math.sin(math.pi*i/96)**2) for i in range(97)]
    counter = [(0,ready), (6,[3.45,-1.9,6.75,-5,8,-5,24.45]),
               (10,[4.22,-1.05,13.25,-1.8,4.5,-1.3,16.45]),
               (12,[4.17,-1.15,12.9,-2.2,4.6,-1.55,16.55]),
               (18,[3.63,-1.9,9.2,-4.5,6,-4,20.5]),
               (27,[3.55,-1.55,7.4,-3.5,6.4,-3.9,22.65]), (40,ready)]
    motion[STRIKE] = [brace(interpolate(i,counter)) for i in range(41)]
    stow = [(0,lock), (7,lift), (16,[3.4,-.1,6.4,-7,-3,-4,1.7,9,-8,53,2,-13,0]),
            (23,salute), (31,[1.1,1.55,5.75,-6,-22,-9,.6,7,-8,9,-9,-30,-8]),
            (38,[2.2,1.1,4.9,-4,-16,-8,-.25,5.4,-11,3,-5,-45,-12]),
            (48,[6.65,2.6,1.3,1,-6,-2,-14.,1.75,-10.3,0,-1,-34,-12]), (58,carry)]
    motion[RETURN] = [interpolate(i,stow) for i in range(59)]
    for i, row in enumerate(motion[RETURN]):
        row[-1] = interpolate(i, [(23,0.),(26,-1.2),(34,-11.5),(36,-12.)])

    animations = []
    for clip, rows in motion.items():
        assert len(rows)==CLIPS[clip]+1
        animators = {}
        for name, offset in (("shield_root",0), ("lance_root",6), ("telescoping_shaft",12)):
            frames = []
            for i, row in enumerate(rows):
                if offset == 12:
                    values = {"position": (0.,row[12],0.)}
                else:
                    values = {"position": row[offset:offset+3], "rotation": row[offset+3:offset+6]}
                for channel, value in values.items():
                    point = dict(zip("xyz", [str(round(float(n),9)) for n in value]))
                    frames.append(dict(uuid=uid(f"{clip}/{i}/{name}/{channel}"), time=i/FPS,
                                       channel=channel, data_points=[point], interpolation="linear"))
            animators[groups[name]["uuid"]] = dict(name=name, type="bone", keyframes=frames)
        animations.append(dict(name=clip, uuid=uid(clip), length=CLIPS[clip]/FPS, snapping=FPS,
                               loop="loop" if clip in (CARRY,GUARD) else "hold",
                               override=True, animators=animators))
    return animations, lips_xy


# Material studies. Local recipe variants leave the supplied audit, the
# original ramps and the material contrast ceilings intact.
SILVER, IVORY, GOLD, IRON, VELVET, JEWEL = (
    "malzeno_silver", "alabaster_bone", "tarnished_gold", "oiled_iron",
    "malzeno_velvet", "malzeno_blood_gem")
CHAMPAGNE, SHAFT, GARNET = "champagne_gold", "fluted_iron", "unlit_garnet"
tex.RECIPES[CHAMPAGNE] = tex.Recipe(
    "785636 906840 a57e50 bd9860 d1b07b e5ca97 f7e3b9",
    (57,91), (214,249), tex.RECIPES[GOLD].limit)
tex.RECIPES[SHAFT] = tex.Recipe(
    "161522 211f2f 2e2b40 39374e 4c4a64 636179 9593a8",
    (88,128), (185,227), tex.RECIPES[IRON].limit)
tex.RECIPES[GARNET] = tex.RECIPES[JEWEL]
SHADOW_GOLD = {"Mount", "Rear arc", "Rear arch", "Dark return", "Quill point",
               "Wing root", "Pommel", "Rivet plate", "Heel", "Gable", "Elbow"}
INSETS = {"Table", "Rose cut", "Ruby", "Brilliant", "Table highlight"}
FACING = {"south", "north"}
AXES = {"north": (0,1), "south": (0,1), "up": (0,2), "down": (0,2),
        "east": (2,1), "west": (2,1)}


def material(e, bone):
    name = e["name"]
    if bone == "blood_gem" or (bone == "crimson_escutcheon" and name in INSETS):
        return JEWEL
    if bone.startswith("halberd") and name in ("Velvet edge", "Velvet arch"):
        return GARNET
    if name in ("Inner pole", "Sleeve", "Neck"):
        return SHAFT
    if name in ("Transverse grip", "Tail", "Forearm bed"):
        return VELVET
    if e["color"] == 2 and name not in SHADOW_GOLD:
        return CHAMPAGNE
    return (SILVER, IVORY, GOLD, IRON, VELVET, JEWEL)[e["color"]]


def layout(scene):
    """Pack whole faces in height-ordered shelves. Every island owns its bleed."""
    dims = {}
    for key, e in scene.elements.items():
        size = np.floor(PPU*np.subtract(e["to"], e["from"])+.5).astype(int)
        for face, (a,b) in AXES.items():
            dims[key,face] = int(size[a]), int(size[b])
    shelves, uv, y = [], {}, 0
    for key, (w,h) in sorted(dims.items(), key=lambda t: t[1][::-1], reverse=True):
        line = next((row for row in reversed(shelves) if row[0]+w+2*PAD+2 <= N), None)
        if line is None:
            line = [0,y]
            shelves.append(line)
            y += h+2*PAD+2
        x0, y0 = line[0]+PAD, line[1]+PAD
        uv[key] = (x0,y0,x0+w,y0+h)
        line[0] += w+2*PAD+2
    assert y <= N, y
    return uv


def shield_gold(scene, ids):
    trim = [scene.elements[k] for k in ids if scene.elements[k]["color"] == 2]
    return (np.array([e["origin"] for e in trim]),
            np.array([rot(*e["rotation"]) for e in trim]),
            np.array([np.subtract(e["to"],e["from"])/2 for e in trim]))


def contact(points, normal, trim, e):
    """Bake short shadows toward the underside of the actual sculpted ribs."""
    center, matrix, half = trim
    source = points.reshape(-1,3) + normal*.22 + [-.06,.21,.02]
    near = np.linalg.norm(center-e["origin"],axis=1)
    select = (near < np.linalg.norm(half,axis=1) +
              np.linalg.norm(np.subtract(e["to"],e["from"]))/2 + .8) & (near > .001)
    if not select.any():
        return np.zeros(points.shape[:2],int)
    offsets = source[:,None,:] - center[select]
    q = np.abs(np.einsum("pji,jik->pjk", offsets, matrix[select]))-half[select]
    dist = np.min(q.max(axis=2),axis=1).reshape(points.shape[:2])
    return (dist < .38).astype(int) + (dist < .14)


def stroke(b, path, tone, relief, width=1):
    """Control points run from 0 to 100 in a panel's local engraving window."""
    mask = Image.new("1", (b.w,b.h))
    line = [(round((b.w-1)*x/100),round((b.h-1)*y/100)) for x,y in path]
    ImageDraw.Draw(mask).line(line, 1, width=width)
    b.dab(np.asarray(mask), tone, relief)


def armor(b, mat, name, side, seed):
    # The crown, pauldrons and lower lames each have a separate carving.
    pearl = mat == IVORY
    bright = side in ("south","up","west")
    mid = (4 if pearl else 5) if bright else (3 if pearl else 4)
    x,y = b.u,b.v
    plane = .52 - .83*x - .40*y + .16*np.sin(4.7*y+seed)
    b.tone[:] = np.clip(np.rint(mid+plane),2,6)
    b.height[:] = np.rint(130 + 3*plane)
    if name in ("Needle","Honed edge","Head ridge","Foible","Median ridge","Bevel"):
        b.dab((x<.48)&(y<.68),5 if pearl else 6,133)
        b.dab((x>.62)&(y>.47),3 if pearl else 4,127)
        b.dab((y+.095*x<.27)&(y+.095*x>.145), 6, 132)
    elif b.w >= 5 and b.h >= 10:
        b.dab((x+.38*y<.23)&(y>.07),5 if pearl else 6,133)
        if side in FACING:
            if name in ("Shoulder fan","Breast","Guard bell","Mantle"):
                stroke(b, [(12,86),(12,52),(22,30),(42,19),(49,6),
                           (62,24),(82,36),(87,68)],2 if pearl else 3,121)
                stroke(b, [(23,68),(27,48),(44,33),(48,22),(68,40),(70,58)],5,134)
                stroke(b, [(48,75),(48,57),(39,46),(48,40),(58,46),(48,55)],3,124)
            elif name in ("Lower vane","Pale shoulder","Calyx","Breast rim","Inner flight"):
                stroke(b, [(14,24),(33,36),(44,63),(53,72),(72,59),(93,14)],2 if pearl else 3,122)
                stroke(b, [(24,7),(43,30),(58,55),(72,24)],5 if pearl else 6,134)
            else:
                stroke(b, [(21,4),(19,44),(41,77),(44,91)],mid-1,124)
                stroke(b, [(32,10),(32,41),(56,69)],mid+1,133)
    if pearl:
        edges = (b.x==0)|(b.x==b.w-1)|(b.y==0)|(b.y==b.h-1)
        b.tone[edges] = b.tone[edges].clip(max=4)


def metal(b, mat, name, side, seed, p):
    # Turn the brush with the long direction of the casting.
    tall = b.h >= b.w
    u,v = (b.u,b.v) if tall else (b.v,b.u)
    small, long = min(b.w,b.h), max(b.w,b.h)
    if mat == SHAFT:
        # One continuous helical groove across all eight flats of the tube.
        theta = np.arctan2(p[:,:,0]-6,p[:,:,2]) / (2*math.pi)
        flute = (theta*2. + p[:,:,1]/4.85) % 1.
        b.tone[:] = np.where(u<.44, 3, 2)
        b.height[:] = np.where(u<.44,130,128)
        b.dab(flute<.23,1,122)
        b.dab((flute>.22)&(flute<.44),4,133)
        b.dab((p[:,:,1]>25.68)&(p[:,:,1]<26.25),5,132)
        return
    gold = mat in (GOLD, CHAMPAGNE)
    light = side in ("south","west","up")
    mid = (4 if light else 3) if mat == CHAMPAGNE else (5 if light else 4) if gold else (3 if light else 2)
    bias = .54-u*.93 + .38*np.cos(v*4.7+seed*.63)
    b.tone[:] = np.clip(np.rint(mid+bias),1,6)
    b.height[:] = np.rint(129+3.6*bias)
    if long>=5:
        sweep = v+.15*u
        a = (.16,.57,.34,.72,.27)[seed%5]
        b.dab((sweep>a)&(sweep<a+.145),min(6,mid+1),131)
        if gold:
            b.dab((u<.29)&(sweep>a-.065)&(sweep<a+.14),6,134)
            b.dab((u>.72)&(v>.18)&(v<.8),mid-1,126)
        if small>=4 and long>=10:
            b.dab((u<.2)&(v<.68),min(6,mid+1),133)
            b.dab((u>.26)&(u<.45)&(v>.44)&(v<.91),mid-1,125)
    if gold and small>=5 and long>=11:
        ink = {"h":(min(6,mid+1),133), "r":(mid-1,126)}
        b.stamp(b.w//3-1,b.h//3,("...h","..hh","rh..","rr..","r..."),ink)
        if name in ("Shoulder socket","Upper pennon","Outer blade","Wing blade","Shoulder"):
            stroke(b, [(17,55),(29,34),(54,22),(76,12),(68,42),(48,62),(38,87)],mid-1,123)
            stroke(b, [(41,46),(48,35),(64,27)],min(6,mid+2),134)
    # The crossed billets have a shared end plane. Give that plane one
    # continuous finish so its centre stays still when seen edge on.
    if side in ("up","down") and name in ("Lower collar","Skirt","Bushing","Lock","Stone seat"):
        b.tone[:] = 4 if side=="up" else 3
        b.height[:] = 130
    if name in ("Clasp rim","Clasp cheek","Tongue","Keeper","Ferrule") and side=="north":
        b.dab(v<.38,6,134)
        b.dab((v>=.38)&(v<.74),4,131)


def leather(b, name):
    # Rolled piping, tapered stitch ends, and folds at the load points.
    horizontal = b.w > b.h
    u,v = (b.v,b.u) if horizontal else (b.u,b.v)
    center = name in ("Padded lining","Velvet lining","Wrapped leather","Leather loop","Bridge")
    bend = .71 - 3.9*(u-.38)**2 - .68*v
    b.tone[:] = np.rint((3.35 if center else 2.63)+bend).clip(1,5)
    b.height[:] = np.rint(129+4*bend)
    if min(b.w,b.h)>=4:
        b.dab((u<.17)|(u>.88),2,124)
        if name in ("Velvet grip","Wrapped leather","Transverse grip"):
            for t in (.15,.39,.62,.84):
                b.dab(abs(v-.15*u-t)<.045,1,122)
                b.dab(abs(v-.15*u-t+.064)<.032,4,132)
        elif name in ("Padded lining","Inner lining","Velvet lining","Forearm bed"):
            b.stamp(1,2,("....ff..","...ffcc.","..ffc...","..cc....","cc......"),
                    {"f":(4,132),"c":(2,124)})
            if b.w>=8 and b.h>=16:
                stroke(b, [(20,20),(46,30),(80,20)],2,123)
                stroke(b, [(17,52),(48,66),(84,49)],2,124)
                stroke(b, [(22,49),(49,60),(80,47)],4,132)
                for row in (5,12,20,25,32):
                    b.stamp(1,row,("s","s"),{"s":(5,132)})
                    b.stamp(b.w-2,row,("s","s"),{"s":(5,132)})
        elif name in ("Leather loop","Leather bend","Bridge","Tail"):
            for t in (.17,.52,.83):
                b.dab((u<.38)&(u>.13)&(abs(v-t)<.09),5,132)
            b.dab((u>.55)&(v+.26*u>.94),2,124)


# Facets are drawn across the stones in model space. Each column spans a
# quarter BB. Contours continue over the angled cubes of the cut.
SHIELD_CUT = (
    "0001111000","0012322100","0123433210","0123534210","1234554321",
    "1234654321","2346654431","2456543321","2345533221","1234432232",
    "1223433242","1122344431","0112354321","0122343210","0012332110",
    "0012321100","0001211000","0000110000")
LANCE_CUT = (
    "00011000","00011000","00021000","00122100","00122100","00132100",
    "00132100","01133210","01233210","01234210","01234310","01234321",
    "01345321","02345321","12355321","13454332","13444332","23454322",
    "23565322","24565322","23554332","23444342","12334442","12334532",
    "12345532","12234432","11233321","01233221","01233210","00122100",
    "00112100","00011000")


def jewel(b, p, name, shield):
    design = SHIELD_CUT if shield else LANCE_CUT
    picture = np.array([list(row) for row in design],dtype=np.uint8)
    cx, top = (-7.5,22.92) if shield else (6.,40.59)
    u = (p[:,:,0]-cx)*np.where(p[:,:,2]<0,-1,1)
    x = np.floor(u*4+picture.shape[1]/2).astype(int).clip(0,picture.shape[1]-1)
    y = np.floor((top-p[:,:,1])*4).astype(int).clip(0,len(design)-1)
    b.tone[:] = picture[y,x]
    if name in ("Catchlight","Table highlight"):
        b.tone[:] = 6
    if name in ("Rose cut","Table"):
        b.tone[:] = np.minimum(b.tone,2)
    b.height[:] = np.take([123,124,126,130,132,133,134], b.tone)


def finish(b, mat, zone):
    # Pigment and relief remain independent. On narrow facets merge clipped
    # brush ends and keep a dominant three-step band on each face.
    c, h = b.tone, b.height
    tex.cluster(c,h)
    if c.size > 1:
        main = np.bincount(c.ravel()).argmax()
        if np.mean(abs(c.astype(int)-main)<=1) < .55:
            c[:] = c.clip(max(0,main-1),main+1)
    tile = tex.channels(mat,c,h)
    if mat in (GOLD,CHAMPAGNE):
        r = tex.RECIPES[mat]
        for key, pair, base in (("metallic",r.metallic,r.metallic[1]-6),
                                ("roughness",r.roughness,r.roughness[0]+6)):
            sign = 1 if key=="metallic" else -1
            tile.maps[key][:] = (base+sign*(h.astype(int)-129)).clip(*pair)
    if mat == JEWEL:
        light = np.array([[0,0,0],[0,0,0],[0,0,0],[45,1,5],[90,4,13],
                          [144,20,36],[186,72,79]],np.uint8)
        if zone=="rim":
            light = np.array([[0,0,0]]*3+[[14,1,2]]*4,np.uint8)
        tile.maps["emissive"] = light[c]
        if not tile.maps["emissive"].any():
            tile.material = GARNET
    return tile


def paint(scene, uv):
    bones = group_map(scene)
    shield = set()
    def collect(node):
        for child in node["children"]:
            if isinstance(child,str):
                shield.add(child)
            else:
                collect(child)
    collect(scene.bb["outliner"][0])
    trim = shield_gold(scene,shield)
    tiles, zones, shadows = {}, {}, Counter()
    for i, (key,e) in enumerate(scene.elements.items()):
        bone, name = bones[key], e["name"]
        verts, faces = scene.cube_data[key]
        for j,(side,(idx,_,_)) in enumerate(zip(fast.FACES,faces)):
            face = key,side
            x,y,x1,y1 = uv[face]
            seed = i*13+j
            b = tex.Brush(x1-x,y1-y,side,seed)
            a,v,_,u = verts[idx]
            points = a + (u-a)*b.u[:,:,None] + (v-a)*b.v[:,:,None]
            normal = pbr.unit(np.cross(v-a,u-a))
            mat = material(e,bone)
            zone = ""
            if mat == JEWEL:
                zone = "crest" if key in shield else "pillar"
                jewel(b,points,name,key in shield)
            elif mat == GARNET:
                # A thin, red glass return lines the inside of the opening.
                inner = np.abs(points[:,:,0]-6)
                b.tone[:] = np.where(b.u>.5,1,2)
                b.height[:] = 126
                if side in FACING and name=="Velvet edge":
                    lip = (inner < (2.36-(points[:,:,1]-33.19)*.11)) & (points[:,:,1]<37.35)
                    b.dab(lip,3,131)
                    mat,zone = JEWEL,"rim"
            elif mat == VELVET:
                leather(b,name)
            elif mat in (SILVER,IVORY):
                armor(b,mat,name,side,seed)
            else:
                metal(b,mat,name,side,seed,points)
            if key in shield and mat not in (JEWEL,GARNET):
                occlusion = contact(points,normal,trim,e)
                if mat in (CHAMPAGNE,GOLD):
                    occlusion = (occlusion>1).astype(int)
                floor = 1 if mat in (SILVER,VELVET,GOLD) else 0
                old = b.tone.copy()
                b.tone[:] = np.maximum(floor, b.tone.astype(int)-occlusion)
                shadows[mat] += int(np.count_nonzero(old>b.tone))
            tile = finish(b,mat,zone)
            tiles[face] = tile
            if tile.material == JEWEL:
                zones[face] = zone
            e["faces"][side] = dict(uv=uv[face], texture=4 if face in zones else 0)
    return tiles,zones,dict(shadows)


def make_atlas(tiles,zones,uv):
    maps = {k: np.zeros((N,N)+v.shape[2:],np.uint8)
            for k,v in next(iter(tiles.values())).maps.items()}
    maps["normal"][:] = (128,128,255)
    maps["height"][:] = 128
    maps["roughness"][:] = 225
    owner = np.zeros((N,N),np.uint8)
    light_zone = np.zeros((N,N),np.uint8)
    for face,(x,y,right,bottom) in uv.items():
        region = np.s_[y-PAD:bottom+PAD,x-PAD:right+PAD]
        owner[region] += 1
        if face in zones:
            light_zone[region] = {"crest":1, "pillar":2, "rim":3}[zones[face]]
        for key, pixels in tiles[face].maps.items():
            padding = [(PAD,PAD)]*2 + [(0,0)]*(pixels.ndim-2)
            maps[key][region] = np.pad(pixels,padding,mode="edge")
    assert owner.max()==1
    maps["mer"] = np.dstack([maps["metallic"],maps["emissive"].max(axis=2),maps["roughness"]])
    strip = np.vstack([np.rint(maps["emissive"]*t).astype(np.uint8) for t in PULSE])
    for k,v in maps.items():
        tex.save_channel(ART/(k+".png"),k,v)
    tex.save_channel(ART/"emissive_anim.png","emissive",strip)
    saved = {k:np.asarray(Image.open(ART/(k+".png"))) for k in maps}
    metrics = tex.audit_deai_textures(tiles,uvs=uv,atlas={k:saved[k] for k in tex.CHANNELS})
    frames = np.asarray(Image.open(ART/"emissive_anim.png")).reshape(8,N,N,3)
    glow = saved["emissive"].any(axis=2)
    leaks = int(np.count_nonzero(frames[:,~glow])) + int(np.count_nonzero(glow & (light_zone==0)))
    assert leaks==0
    count = Counter()
    for face,zone in zones.items():
        count[zone] += int(np.count_nonzero(tiles[face].maps["emissive"].max(axis=2)))
    # Extend the standard quiet-area measurement to the gems as well.
    quiet, base, gem_quiet, ratios = 0,0,0,[]
    for t in tiles.values():
        c = t.maps["albedo"][:,:,:3]
        chip = (c[:,:,None,:]==tex.RECIPES[t.material].palette).all(axis=-1).argmax(axis=-1)
        calm = int((abs(chip-np.bincount(chip.ravel()).argmax())<=1).sum())
        ratios.append(calm/chip.size)
        if t.material == JEWEL:
            gem_quiet += calm
        else:
            base += chip.size
            quiet += calm
    assert min(ratios)>=.55
    packed_errors = tex.pixel_defects(saved["mer"],"mer")
    pulse_errors = tex.pixel_defects(frames.reshape(-1,N,3),"emissive")
    assert not any(packed_errors+pulse_errors)
    metrics.update(ppu=PPU,pad_px=PAD,padded_overlaps=int((owner>1).sum()),
                   quiet_pct=round(quiet/base*100,3),
                   quiet_including_gems_pct=round((quiet+gem_quiet)/metrics["texels"]*100,3),
                   min_face_quiet_pct=round(100*min(ratios),3),
                   mer_checkers=packed_errors[0],mer_orphans=packed_errors[1],
                   strip_checkers=pulse_errors[0],strip_orphans=pulse_errors[1],
                   emissive_leaks=leaks, emissive_texels=dict(count), pulse_gain=PULSE,
                   flipbook_frames=8, flipbook_fps=10)
    return saved,frames,metrics


def embedded(name, index, family, channel, pixels=None):
    if pixels is None:
        raw = (ART/name).read_bytes()
    else:
        buf = io.BytesIO()
        Image.fromarray(pixels).save(buf,format="PNG",compress_level=6)
        raw = buf.getvalue()
    animated = index>=4
    t = dict(name=name, id=str(index), uuid=uid(name), group=uid(family), pbr_channel=channel,
             internal=True,path="",width=N,height=8*N if animated else N,
             uv_width=N,uv_height=N,visible=True,file_format="png",
             render_mode="emissive" if index==4 else "default",
             source="data:image/png;base64,"+base64.b64encode(raw).decode("ascii"))
    if animated:
        t.update(fps=10, frame_time=2, frame_order_type="loop", frame_interpolate=False)
    return t


def package(scene, maps, frames, zones, uv):
    # The external strip stores light only. In the editor's animated colour
    # channel, dark facets keep their albedo. Fullbright applies only to
    # the selected, luminous texels of each inlay.
    bb = scene.bb
    body, ruby = "Moon silver and champagne", "Blood crystal"
    bb.update(name=FINAL.stem, model_identifier="malzeno_lance",
              resolution=dict(width=N,height=N),
              texture_groups=[dict(name=name,uuid=uid(name),is_material=True,material_config={})
                              for name in (body,ruby)])
    channels = ("color","normal","height","mer")
    bb["textures"] = [embedded(file+".png",i,body,channels[i])
                      for i,file in enumerate(("albedo","normal","height","mer"))]
    active = np.zeros((N,N),bool)
    for face in zones:
        x,y,r,b = uv[face]
        active[y-PAD:b+PAD,x-PAD:r+PAD] = True
    lit = maps["emissive"].any(axis=2)
    assert not (lit & ~active).any()
    for i,key in enumerate(("albedo","normal","height","mer")):
        base = maps[key].copy()
        base[~active] = {"normal":(128,128,255),"height":128,"mer":(0,0,255),
                         "albedo":(0,0,0,255)}[key]
        strip = np.stack([base]*8)
        if key=="albedo":
            for page, light in zip(strip,frames):
                page[lit,:3] = np.rint(base[lit,:3]*.76+light[lit]*.58).clip(0,255)
                page[lit,3] = 32
        if key=="mer":
            strip[:,:,:,1] = frames.max(axis=3)
        name = "emissive_anim.png" if i==0 else "crystal_"+key+".png"
        bb["textures"].append(embedded(name,4+i,ruby,channels[i],np.vstack(strip)))
    bb["animations"], seats = choreography(scene)
    write_json(FINAL,bb,True)
    return seats


def sample(scene, name=None, frame=0, branch=None):
    view = copy(scene)
    if branch:
        roots = [root for root in scene.bb["outliner"] if scene.groups[root["uuid"]]["name"]==branch]
        view.bb = dict(scene.bb,outliner=roots)
    return view.collect_quads(name,frame/FPS)


def audit_motion(scene, seats):
    joins = {}
    for a,b in ((CARRY,CARRY),(CARRY,DRAW),(DRAW,GUARD),(DRAW,STRIKE),(DRAW,RETURN),
                (GUARD,GUARD),(GUARD,STRIKE),(GUARD,RETURN),(STRIKE,GUARD),(STRIKE,STRIKE),
                (STRIKE,RETURN),(RETURN,CARRY),(RETURN,DRAW)):
        pa = sample(scene,a,CLIPS[a])[1]
        pb = sample(scene,b,0)[1]
        joins[a+" -> "+b] = float(abs(pa-pb).max())
    assert max(joins.values())==0
    last_phase = {k:(n*10//FPS)%len(PULSE) for k,n in CLIPS.items()}
    assert not any(last_phase.values())
    assert all(set(c["telescoping_shaft"])=={"position"} and
               all("scale" not in tracks for tracks in c.values()) for c in scene.clips.values())
    lengths = {}
    for clip,tracks in scene.clips.items():
        slide = np.array([fast.eval_channel(tracks["telescoping_shaft"]["position"], i/FPS, [0]*3)
                          for i in range(CLIPS[clip]+1)])
        assert not slide[:,[0,2]].any()
        assert -12 <= slide[:,1].min() <= slide[:,1].max() <= 0
        lengths[clip] = [float(60+slide[0,1]),float(60+slide[-1,1])]
    assert lengths[DRAW]==[48.,60.] and lengths[RETURN]==[60.,48.]
    # Re-read the authored grips and measure the octagon's support points
    # in shield space at every braced frame.
    groups = {v["name"]:np.array(v["origin"]) for v in scene.groups.values()}
    sh, ln = groups["shield_root"],groups["lance_root"]
    cross = np.vstack([scene.cube_data[k][0] for k,e in scene.elements.items()
                       if e["name"]=="Inner pole"])-ln
    err,tip,stations = [],[],[]
    for clip in (GUARD,STRIKE):
        for i in range(CLIPS[clip]+1):
            def track(bone,channel):
                return fast.eval_channel(scene.clips[clip][bone][channel],i/FPS,[0.,0.,0.])
            shield = rot(*track("shield_root","rotation"))
            lance = rot(*track("lance_root","rotation"))
            pivot = ln + track("lance_root","position")
            origin = (pivot-sh-track("shield_root","position")) @ shield
            section = cross @ lance.T @ shield + origin
            for slope,intercept in seats:
                err.append(abs(float(min(section[:,1]-section[:,0]*slope-intercept))))
            stations.append(float(-sh[2]-origin[2]+ln[1]))
            if clip==STRIKE:
                tip.append(pivot+lance@[0,60-ln[1],0])
    assert max(err) < 1e-6
    return dict(fps=FPS,end_frames=CLIPS,joins_bb=joins,max_join_bb=max(joins.values()),
                end_pulse_indices=last_phase, clip_lengths_bb=lengths,
                shaft_travel_bb=lengths[DRAW][1]-lengths[DRAW][0], scale_tracks=0,
                grip_to_tip_extended_bb=60-ln[1],
                rest_samples=len(err)//2, max_rest_gap_bb=max(err), rest_stations_bb=[min(stations),max(stations)],
                counter_peak_frame=10, lunge_bb=round(float(np.linalg.norm(tip[10]-tip[6])),5),
                pulse_peak_frame=int(10/FPS*10))


def export():
    scene = fast.BBScene(W1)
    uv = layout(scene)
    tiles,zones,ao = paint(scene,uv)
    maps,frames,metrics = make_atlas(tiles,zones,uv)
    seats = package(scene,maps,frames,zones,uv)
    final = fast.BBScene(FINAL)
    assert all((scene.cube_data[k][0]==final.cube_data[k][0]).all() for k in scene.elements)
    dimensions = {root:np.ptp(sample(final,branch=root)[1],axis=0).round(6).tolist()
                  for root in ("lance_root","shield_root")}
    metrics.update(cubes=len(final.elements),meshes=len(final.bb["elements"])-len(final.elements),
                   bones=len(final.groups),shield_contact_texels=ao,dimensions_bb=dimensions,
                   min_dimension_bb=round(min(min(np.subtract(e["to"],e["from"]))
                                              for e in final.elements.values()),6),
                   animation=audit_motion(final,seats))
    write_json(OUT/"deai_metrics.json",metrics)
    print("Exported",FINAL.name,metrics["faces"],"faces",metrics["quiet_pct"],"% quiet")
    return metrics


def transform(quads, matrix, pivot=(0,0,0), location=(0,0,0)):
    return [((p-pivot) @ matrix.T+location,uv,i) for p,uv,i in quads]


def load_maps():
    return {k:np.asarray(Image.open(ART/(k+".png"))) for k in tex.CHANNELS}


def linear_to_rgb(color):
    tail = np.maximum(color-.63,0)
    soft = np.minimum(color,.63)+.37*tail/(tail+.37)
    result = np.where(soft<=.0031308,12.92*soft,1.055*soft.clip(0)**(1/2.4)-.055)
    return np.rint(result*255).clip(0,255).astype(np.uint8)


def proof(quads, maps, size, margin=1.08, frame=None, phase=3, bg=(31,35,49), studio=False):
    w,h = size
    view = pbr.camera([0,0,1],quads if frame is None else frame,w,h,margin)
    visible = quads
    if frame is not None:
        screen = np.array([q[0] for q in quads]) @ view[0]+view[1]
        inside = (screen.max(axis=1)[:,:2]>=0).all(axis=1)&(screen.min(axis=1)[:,:2]<[w,h]).all(axis=1)
        visible = [q for q,keep in zip(quads,inside) if keep]
    mask,hits = pbr.raster(visible,view,w,h)
    luminous = np.rint(maps["emissive"]*PULSE[phase]).astype(np.uint8)
    color, emission = pbr.shade(quads,hits,view[0][:,2],dict(maps,emissive=luminous),
                                np.array([800.,600.,900.]))
    # Two narrow studio softboxes reflected along polished facets.
    x,y = hits[:,3:5].astype(int).T
    basis = hits[:,5:].reshape(-1,3,3)
    normal = pbr.unit(np.einsum("ni,nij->nj",maps["normal"][y,x]/127.5-1,basis))
    r = maps["roughness"][y,x,None]/255
    metal = maps["metallic"][y,x,None]/255
    spec = (maps["albedo"][y,x,:3]/255)**2.2
    refl = 2*normal*normal[:,2:3]-[0,0,1]
    glint = np.exp(-((refl[:,0:1]+.58)/(.08+r*.42))**2)
    rim = np.exp(-((refl[:,0:1]-.86)/(.12+r*.35))**2)
    color += (glint*[1.13,1.08,1.04]+rim*[.75,.89,1.13])*(metal*spec+.035)*(1-r)**2
    color *= (.94 if studio else .99)
    rgb = np.empty((h,w,3),np.uint8)
    rgb[:] = bg
    if studio:
        v,u = np.ogrid[:h,:w]
        u,v = u/w,v/h
        cloud = np.exp(-3.4*((u-.44)**2+(v-.38)**2))
        band = np.exp(-((u*.88+v-.99)/.27)**2)
        edge = np.exp(-6*((u-.91)**2+(v-.78)**2))
        rgb[:] = ([10,12,23]+cloud[:,:,None]*[39,47,62]+
                  band[:,:,None]*[16,17,24]+edge[:,:,None]*[24,9,15])
        silhouette = Image.fromarray(mask.astype(np.uint8)*255)
        shadow = np.asarray(silhouette.filter(ImageFilter.GaussianBlur(w*.018)))/255.
        rgb[:] = rgb*(1-.53*np.roll(shadow,(int(w*.019),int(w*.013)),axis=(0,1))[:,:,None])
    rgb[mask] = linear_to_rgb(color)
    if emission.any():
        light = np.zeros((h,w),np.uint8)
        light[mask] = (emission[:,0]*255).astype(np.uint8)
        glow = np.asarray(Image.fromarray(light).filter(ImageFilter.GaussianBlur(w*.008)))
        rgb[:] = np.clip(rgb+glow[:,:,None]*[.18,.027,.056],0,255)
    return Image.fromarray(rgb)


def hero_quads(scene):
    shield = sample(scene,branch="shield_root")[0]
    lance = sample(scene,branch="lance_root")[0]
    return (transform(shield,rot(-3,-16,-9),(-7.5,14,0),(-5.7,4,0))+
            transform(lance,rot(15,4,-51),(6,30,0),(11,-1,0)))


INK, PAPER, PALE, BRASS = "#131825","#f7f2e9","#bec7d9","#e8c793"
BG, ALT = (38,46,64),(32,38,56)


def text_at(canvas, pos, words, size=30, color=PAPER, serif=False, anchor="lm"):
    path = Path("/System/Library/Fonts") / ("Supplemental/Baskerville.ttc" if serif else "Avenir Next.ttc")
    if path.exists():
        face = ImageFont.truetype(str(path),size,index=0 if serif else 2)
    else:
        try:
            face = ImageFont.truetype("DejaVuSerif.ttf" if serif else "DejaVuSans.ttf",size)
        except OSError:
            face = ImageFont.load_default(size=size)
    ImageDraw.Draw(canvas).text(pos,words,fill=color,font=face,anchor=anchor)


def board(size, heading, subhead):
    page = Image.new("RGB",size,INK)
    text_at(page,(50,42),"28     /     MALZENO    •    LANCE",25,BRASS)
    text_at(page,(46,105),heading,68,serif=True)
    text_at(page,(size[0]-47,93),subhead,29,PALE,anchor="rm")
    return page


def panel(page, rect, title, detail="", bg=BG):
    x,y,w,h = rect
    ImageDraw.Draw(page).rectangle((x,y,x+w-1,y+h-1),bg)
    text_at(page,(x+32,y+46),title,32)
    if detail:
        text_at(page,(x+w-32,y+46),detail,24,BRASS,anchor="rm")
    return (x,y+89),(w,h-89)


def crop_frame(width,height):
    return [(np.array([[-width/2,-height/2,0],[width/2,height/2,0]]),None,None)]


def showcase(scene,maps):
    page = board((3500,2180),"Duke’s Impaler   /   Mastlayer",
                 "W2     /     MOON SILVER     •     ANTIQUE GOLD     •     BLOOD CRYSTAL")
    shield = sample(scene,branch="shield_root")[0]
    for i,(title,detail,angle) in enumerate([
        ("Winged tower shield","+Z",(0,0,0)),("Transverse grip","−Z",(0,180,0)),
        ("Buckled forearm cuffs","REAR  ¾",(-28,137,0))]):
        pos,size = panel(page,(22+650*i,174,638,974),title,detail)
        page.paste(proof(transform(shield,rot(*angle)),maps,size,bg=BG),pos)
    lance = sample(scene,branch="lance_root")[0]
    head = transform(lance,rot(10,-7,-46),(6,36,0))
    pos,size = panel(page,(1972,174,1506,974),"Blood crystal","THROAT   /   PEAK PULSE",ALT)
    page.paste(proof(head,maps,size,1,crop_frame(23,14.5),4,ALT),pos)
    guard = sample(scene,GUARD,0)[0]
    pos,size = panel(page,(22,1160,1676,998),"Noble guard","60 BB   /   FULL EXTENSION",ALT)
    page.paste(proof(transform(guard,rot(14,62,0)),maps,size,bg=ALT),pos)
    pos,size = panel(page,(1710,1160,988,998),"Crown rest","SHAFT CONTACT",BG)
    notch = transform(guard,rot(11,-44,0),(1.36,22.15,7.45))
    page.paste(proof(notch,maps,size,1,crop_frame(9.25,8.45),2,BG),pos)
    pos,size = panel(page,(2710,1160,768,998),"Sheathed","48 BB   /   CARRY",ALT)
    carry = transform(sample(scene,CARRY)[0],rot(6,-7,0))
    page.paste(proof(carry,maps,size,bg=ALT),pos)
    page.save(OUT/"showcase_sheet.png")


def motion_strip(scene,maps):
    page = board((3360,2260),"From the shoulder to the counter",
                 "24 FPS    /    12 BB SHAFT TRAVEL    /    8-FRAME RUBY PULSE")
    shots = [(CARRY,0,"Back carry","48 BB"),(DRAW,17,"Clear the crown","48 BB"),
             (DRAW,23,"Extend","52.15 BB"),(DRAW,28,"Snap lock","60 BB"),
             (GUARD,0,"Brace","60 BB"),(STRIKE,6,"Draw back","LOAD"),
             (STRIKE,10,"Counter thrust","PEAK PULSE"),
             (STRIKE,40,"Recover","GUARD"),(RETURN,23,"Lift clear","60 BB"),
             (RETURN,36,"Retract","48 BB"),(RETURN,58,"Settle","48 BB")]
    quads = []
    for j,(clip,i,_,_) in enumerate(shots):
        angle = (5,-8,0) if j<4 or j>=8 else (12,70,0)
        quads.append(transform(sample(scene,clip,i)[0],rot(*angle)))
    # Lock the camera through extension and the counter's windup, strike and recovery.
    common = {1:quads[1]+quads[2]+quads[3], 4:quads[4]+quads[5]+quads[6]}
    for j,((clip,i,title,tag),q) in enumerate(zip(shots,quads)):
        row = 0 if j<4 else 1 if j<7 else 2
        index = j-(0,4,7)[row]
        stride = (832,1110,832)[row]
        x,y = 20+index*stride,172+row*690
        bg = BG if row!=1 else ALT
        pos,size = panel(page,(x,y,stride-12,678),title,tag,bg)
        name = {CARRY:"CARRY",DRAW:"DRAW",GUARD:"GUARD",STRIKE:"COUNTER",RETURN:"SHEATHE"}[clip]
        text_at(page,(x+32,y+636),f"{j+1:02}    /    {name}    F{i:02}",23,PALE)
        frame = common[1] if 1<=j<=3 else common[4] if 4<=j<=6 else None
        phase = int(i/FPS*10)%8
        im = proof(q,maps,(size[0],size[1]-73),1.045,frame,phase,bg)
        page.paste(im,pos)
    page.save(OUT/"morph_strip.png")


def map_view(quads, size, atlas):
    """Unlit projections use the same exported UVs as the material renders."""
    w,h = size
    camera = pbr.camera([0,0,1],quads,w,h,1.04)
    mask,data = pbr.raster(quads,camera,w,h)
    u,v = data[:,3:5].astype(int).T
    pixels = np.zeros((h,w,3),np.uint8)
    pixels[:] = BG
    pixels[mask] = atlas[v,u,:3] if atlas.ndim==3 else atlas[v,u,None]
    return Image.fromarray(pixels)


def channel_sheet(scene,maps):
    page = board((3360,2192),"Material atlas   /   Blood pulse",
                 f"{N} × {N} PX    /    4 PX PER BB    /    OPENGL +Y    /    2 PX BLEED")
    shield = sample(scene,branch="shield_root")[0]
    for j,(key,name,tag) in enumerate([
            ("albedo","Albedo","sRGB"),("normal","Tangent normal","+Y"),("height","Height","LINEAR"),
            ("roughness","Roughness","MATTE  /  POLISHED"),("metallic","Metallic","CONDUCTOR"),
            ("emissive","Emission","PEAK   /   sRGB")]):
        x,y = 20+(j%3)*1110,172+(j//3)*769
        panel(page,(x,y,1098,757),name,tag)
        atlas = maps[key]
        tile = Image.fromarray(atlas).convert("RGB").resize((630,630),Image.Resampling.NEAREST)
        page.paste(tile,(x+24,y+99))
        page.paste(map_view(shield,(407,633),atlas),(x+675,y+97))
    text_at(page,(45,1753),"Crimson pulse",40,serif=True)
    text_at(page,(3316,1753),"EMISSION ONLY    /    10 FPS    /    0.80 s LOOP",25,BRASS,anchor="rm")
    head = sample(scene,branch="lance_root")[0]
    # Compare actual emission on both sculpted stones in the same exposure.
    unlit = [q for q in shield+head if q[2]==4]
    pairing = []
    for q in unlit:
        x,y,z = q[0].mean(axis=0)
        pivot = (-7.5,20.6,0) if x<0 else (6,36,0)
        pairing += transform([q],rot(0,0,0),pivot,(-2.2 if x<0 else 2.2,0,0))
    frames = np.asarray(Image.open(ART/"emissive_anim.png")).reshape(8,N,N,3)
    for k,frame in enumerate(frames):
        x = 20+416*k
        page.paste(map_view(pairing,(403,289),frame),(x,1800))
        text_at(page,(x+201,2136),f"{k+1:02}     /     {k/10:.1f} s",24,PALE,anchor="mm")
    page.save(OUT/"pbr_channels_sheet.png")


def render():
    scene, maps = fast.BBScene(FINAL), load_maps()
    proof(hero_quads(scene),maps,(2320,1824),1.08,phase=4,studio=True).save(OUT/"pbr_hero.png")
    for make in (showcase,motion_strip,channel_sheet):
        make(scene,maps)
        print("Rendered",make.__name__)


def document(audit):
    motion = audit["animation"]
    previews = ["Preview/"+k+".png" for k in
                ("pbr_hero","showcase_sheet","morph_strip","pbr_channels_sheet")]
    metadata = dict(
        id="28",folder="28_Malzeno_Lance",name_en="Duke's Impaler / Mastlayer (Malzeno Lance)",
        name_zh="爵银龙长枪",monster="Malzeno",game="Monster Hunter Rise: Sunbreak",
        weapon_class="Lance",family="Wave_B_Legends",version="v3",status="w2_ready_for_review",
        w1_blind_audit_score=9.4,blind_audit_score=None,cubes=audit["cubes"],
        bones=audit["bones"],meshes=audit["meshes"],dimensions_bb=audit["dimensions_bb"],
        bbmodel="Model/"+FINAL.name,source="Source/build_malzeno_lance_v3.py",
        animations=list(CLIPS),fps=FPS,animation_end_frames=CLIPS,
        shaft_travel_bb=motion["shaft_travel_bb"],retracted_length_bb=48,extended_length_bb=60,
        resolution=dict(width=N,height=N),pixels_per_bb=PPU,padding_px=PAD,
        texture_channels=list(tex.CHANNELS),texture_paths={k:f"Textures/{k}.png" for k in tex.CHANNELS},
        packed_texture="Textures/mer.png",normal_convention="OpenGL +Y",
        flipbook=dict(path="Textures/emissive_anim.png",frames=len(PULSE),fps=10,
                      peak_index=4,counter_frame=10),audit="Preview/deai_metrics.json",previews=previews,
        live_blockbench_validated=False)
    write_json(ROOT/"weapon.json",metadata)
    readme = f"""# 28 · Duke’s Impaler / Mastlayer

Monster Hunter Rise: Sunbreak · Malzeno Lance · W2

[Blockbench model](Model/Malzeno_Lance.bbmodel) · [Shield and lance details](Preview/showcase_sheet.png) · [Motion strip](Preview/morph_strip.png) · [Material channels](Preview/pbr_channels_sheet.png) · [Audit](Preview/deai_metrics.json)

![Malzeno lance and winged tower shield](Preview/pbr_hero.png)

## Playback

Open the standalone model in Blockbench Free. In **Animate**, enable **Play Flipbook Textures in Animation** so the eight-frame pulse follows the clip timeline. The shield faces +Z. The second and third showcase panels show the −Z grip, padded arm channel and buckled cuffs.

| Clip | Frames at {FPS} fps | Action |
|---|---|---|
| `sheathed_back` | 0–96 | Four-second carry loop with the lance tucked to 48 BB. |
| `unsheathe_extend` | 0–58 | Draw across the shoulder. Extend from F18 to F28, take the recoil, then settle into the right crown saddle. |
| `noble_guard` | 0–96 | Two breaths and a weight shift keep the shield braced under the shaft. |
| `blood_thrust_counter` | 0–40 | Gather at F6, lunge {motion['lunge_bb']:.2f} BB at the tip by F10 and recover into guard. |
| `sheathe_retract` | 0–58 | Lift clear, retract from F23 to F36, then return behind the shield. |

The two grip pivots are `shield_root` and `lance_root`. All 12 BB of travel comes from local Y translation on `telescoping_shaft`. The receiver holds 1 BB of the rod at full extension. All {len(motion['joins_bb'])} measured clip joins have 0.0 BB displacement. The largest shaft-to-saddle error across {motion['rest_samples']} guard and counter samples was {motion['max_rest_gap_bb']:.3g} BB. Both loops last five pulse cycles. Every clip begins and ends on pulse index 0.

## Finish

The [approved W1 sculpt](Preview/w1_silhouette_sheet.png) scored 9.4/10. W2 retains its {audit['cubes']} cubes, {audit['bones']} bones and zero meshes. Silver wing plates carry recessed lancet cuts. The gold rib positions determine the contact shadows on the shield. Brushed champagne edges sit over darker, tarnished recesses. The steel shaft has a continuous spiral flute. Matte burgundy leather covers the grip, arm pad and straps.

The shield crest and lance crystal use separate hand-drawn facet patterns. Only their cores and a dim red glass return on the inner window receive emission. The 10 fps strip peaks on its fifth image, which includes F10 of the counter. The external strip contains RGB emission alone. The embedded animated material combines crystal colour with a masked fullbright layer and matching normal, height and MER pages.

## Maps and checks

The {N} × {N} maps use {PPU} px/BB rounded to the nearest texel, with {PAD} px of edge extension on every side. [Albedo](Textures/albedo.png) and [emission](Textures/emissive.png) use sRGB. The [OpenGL +Y normal](Textures/normal.png) derives from [height](Textures/height.png) within each island. [MER](Textures/mer.png) packs [metallic](Textures/metallic.png), peak emission intensity and [roughness](Textures/roughness.png) in RGB order. The [pulse strip](Textures/emissive_anim.png) stacks eight frames vertically.

The supplied De-AI audit checked {audit['faces']:,} faces and {audit['texels']:,} unpadded texels. Quiet coverage is {audit['quiet_pct']:.3f}% on non-emissive materials and {audit['quiet_including_gems_pct']:.3f}% overall. The lowest face is {audit['min_face_quiet_pct']:.3f}%. UV overlaps, checkerboards, in-face orphans and emission leaks all measured zero.

## Rebuild

Run `python3 Source/build_malzeno_lance_v3.py` with NumPy and Pillow. On the authoring Mac, `/usr/bin/python3` has both packages. The builder reads the [W1 model](Model/Malzeno_Lance_W1.bbmodel) and uses the supplied CPU preview tools. Use `--export` for model, maps, metrics and documentation, or `--preview` to render from existing files. The saved project was reloaded for verification in the Python previewer. Live editor playback and the W2 blind audit remain unverified.
"""
    (ROOT/"README.md").write_text(readme,encoding="utf8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--preview",action="store_true",help="render the exported project only")
    mode.add_argument("--export",action="store_true",help="write the asset and audit without rendering")
    args = parser.parse_args()
    for folder in (OUT,ART):
        folder.mkdir(exist_ok=True)
    if not args.preview:
        document(export())
    if not args.export:
        render()


if __name__ == "__main__":
    main()
