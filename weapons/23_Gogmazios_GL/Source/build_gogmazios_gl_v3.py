#!/usr/bin/python3
"""Auguring Omen, W2. Build from the approved W1 Blockbench file using NumPy and Pillow."""
import argparse
import base64
import copy
import io
import json
import math
import shutil
import sys
import uuid
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "_inputs"))
sys.dont_write_bytecode = True
import deai_mc_tex as ink
import preview_bbmodel_fast as fast
import preview_pbr as pbr

STEM = "Gogmazios_GL"
MODEL = ROOT / "Model" / (STEM + ".bbmodel")
TEX, PRE, VAR = [ROOT / path for path in ("Textures", "Preview", "Variants")]
N, PAD, FPS = 960, 2, 24
IRON, BLUE, HIDE, GOLD = "oiled_iron", "abyss_indigo", "charred_leather", "tarnished_gold"
GUARD, LOAD, STAKE, FIRE, CARRY = "idle_guard", "break_action_reload", "wyrmstake_thrust", "wyverns_fire", "sheathed_carry"
ENDS = {GUARD:96, LOAD:64, STAKE:52, FIRE:96, CARRY:192}
PRIMARY = "fire_blast"
# Three tones per heat level, shared in value order across all five finishes.
RAMPS = {
    PRIMARY: "66190e 922618 b83d1c  b32310 df3915 f35d19  d94311 f57816 ffac31  f47a16 ffb939 fff3ae",
    "dragon_violet": "4c246c 753398 9953bd  782aa0 a536d4 c366f0  9c3dd2 c96bff e795ff  c567f4 e6a4ff fce4ff",
    "thunder_gold": "70420b 995912 c48523  b06c08 d5920e f8b724  d89d12 f9c32a ffdf5b  f7bc18 ffe867 fffdd0",
    "ice_cyan": "0d5169 197589 2796af  1488aa 29aecb 59dfed  20accd 49d8f6 95f5ff  59dff2 9bfaff e4fdff",
    "poison_green": "215128 337537 58993d  428c20 63b72d 8ad945  61ab25 95de43 bbf964  8dde3d c4fa64 f2ffbc",
}
GLOW = {k: np.array([list(bytes.fromhex(c)) for c in s.split()], np.uint8) for k,s in RAMPS.items()}
PULSE = (1., .96, .93, .97, 1.03, 1.06, 1.025, .99)
MAPS = ink.CHANNELS + ("mer", "emissive_anim")
GUN, SHIELD = np.array([10.,0.,0.]), np.array([-10.,20.,0.])
ZERO = (0,0,0)
EYE = (0,0,1)
GL, SH = "gunlance_root", "shield_root"


def uid(tag):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "auguring-omen/v3/" + tag))


def vec(a):
    return np.round(np.asarray(a, float), 7).tolist()


def rz(a):
    return fast.matrix_zyx(0,0,a)


def ry(a):
    return fast.matrix_zyx(0,a,0)


def rx(a):
    return fast.matrix_zyx(a,0,0)


def kind(c):
    return c["name"].rsplit("_", 1)[0]


def variant(element):
    return VAR / f"{STEM}_{element}.bbmodel"


def directory(element):
    return TEX / "Variants" / element


def sculpt():
    doc = json.loads(MODEL.with_name(STEM+"_W1.bbmodel").read_text())
    doc["animations"] = []
    # Retire the flat W1 strokes. Their seats are now cut into the actual drum and barrel.
    stamps = {"seal_left","seal_right","seal_stem","inlaid_trace","furnace_seal"}
    doc["elements"] = [c for c in doc["elements"] if kind(c) not in stamps]
    cubes = {c["uuid"]:c for c in doc["elements"]}
    groups = {g["uuid"]:g["name"] for g in doc["groups"]}
    bones = {}
    def visit(nodes):
        nodes[:] = [n for n in nodes if isinstance(n,dict) or n in cubes]
        for n in nodes:
            if isinstance(n,dict):
                bones[groups[n["uuid"]]] = n["children"]
                visit(n["children"])
    visit(doc["outliner"])
    # The six chambers index around a fixed spindle. Only the sixfold pattern
    # resets by a station when the latch is shut.
    for item in bones["shell_drum"][:]:
        if kind(cubes[item]) in ("rotor","ejector_hub"):
            bones["shell_drum"].remove(item)
            bones[GL].append(item)

    def bone(name, parent, origin):
        doc["groups"].append(dict(name=name, uuid=uid(name), origin=vec(origin),
                                  rotation=list(ZERO), export=True, visibility=True, autouv=0))
        bones[name] = []
        bones[parent].append(dict(uuid=uid(name), isOpen=False, children=bones[name]))

    # The shroud rides over the flared neck. The trunnion and vent hinges stay seated.
    hinge, slide = "barrel_hinge", "barrel_recoil"
    bone(slide, hinge, GUN+[0,31,0])
    for n in bones[hinge][:]:
        if isinstance(n,dict):
            moving = groups.get(n["uuid"]) in ("barrel_chains","wyrmstake_spike")
        else:
            moving = kind(cubes[n]) in ("cannon","bell_shoulder","muzzle_wall","muzzle_lip")
        if moving:
            bones[hinge].remove(n)
            bones[slide].append(n)

    # A free-running flipbook must never flash the dormant barrel. Key three flush
    # pigment layers mechanically. Each is fully buried in its host in Edit and idle.
    # Copy face orientation so a lit strike registers with the same engraved groove.
    layers, travel = {}, {}
    for c in cubes.values():
        name = kind(c)
        if name not in ("cannon","core_window"):
            continue
        R = fast.matrix_zyx(*c["rotation"])
        size = np.subtract(c["to"],c["from"])
        for side,axis,sign in ([("east",0,1),("west",0,-1)] if name=="cannon" else [("south",2,1)]):
            normal = R[:,axis]*sign
            if name=="cannon" and abs(normal[2]) < .8:
                continue
            direction = np.eye(3)[np.argmax(abs(normal))]*np.sign(normal[np.argmax(abs(normal))])
            family = ("jacket" if name=="cannon" else "vent") + "_" + {
                (0,0,1):"front", (0,0,-1):"back",(1,0,0):"lower",(-1,0,0):"upper"
            }[tuple(direction)]
            for level, tone in enumerate(("red","amber","white"),1):
                label = family+"_"+tone
                distance = .19 + .125*level
                if label not in travel:
                    parent = slide if name=="cannon" else hinge
                    bone(label,parent,GUN+[0,43 if name=="cannon" else 28,0])
                    travel[label] = (level, direction*distance)
                face = copy.deepcopy(c)
                face["uuid"] = uid(c["name"]+side+tone)
                face["name"] = label+"_"+c["name"].split("_")[-1]
                dims = size.copy()
                dims[axis] = .34
                center = np.array(c["origin"]) + normal*(size[axis]/2-.17+.035) - direction*distance
                face.update(origin=vec(center),to=vec(center+dims/2))
                face["from"] = vec(center-dims/2)
                bones[label].append(face["uuid"])
                doc["elements"].append(face)
                layers[face["uuid"]] = (c,side,level)
    return doc,layers,travel


def curve(frame, keys):
    for (a,x), (b,y) in zip(keys,keys[1:]):
        if frame <= a:
            return np.array(x,float)
        if frame < b:
            t = (frame-a)/(b-a)
            return np.array(x)+(np.subtract(y,x)*t*t*(3-2*t))
    return np.array(keys[-1][1],float)


def animate(doc, travel):
    ids = {g["name"]:g["uuid"] for g in doc["groups"]}
    hold = (-28,31,2)
    guard = (-7.4,35,-14)
    left = (2.7,-3.25,6)
    # Author gun orientation as screen rake, elevation, then roll around the bore.
    def aim(v):
        r = rz(v[0]) @ rx(v[1]) @ ry(v[2])
        return np.degrees([math.atan2(r[2,1],r[2,2]),math.asin(-r[2,0]),math.atan2(r[1,0],r[0,0])])
    vents = {"radiator_outer":(1,0,0),"radiator_inner":(-1,0,0),
             "radiator_upper":(0,0,1),"radiator_lower":(0,0,-1)}
    for clip,end in ENDS.items():
        tracks = {}
        def channel(name,ch,values,step=False):
            key = ids[name]
            track = tracks.setdefault(key,dict(type="bone",name=name,keyframes=[]))
            for i,value in values:
                track["keyframes"].append(dict(uuid=uid(f"{clip}/{name}/{ch}/{i}"),
                    channel=ch,time=i/FPS,interpolation="step" if step else "linear",
                    data_points=[dict(zip("xyz",map(str,vec(value))))]))
        def line(base,*beats):
            return [(0,base),*beats,(end,base)]
        angle, shift, tilt, arm = line(hold),line(ZERO),line(guard),line(left)
        kick, advance, joint, stroke, flare = (line(0) for _ in range(5))
        energy = []
        if clip==GUARD:
            angle = line(hold,(23,(-27.2,31.6,1.5)),(51,(-28.65,30.5,2.4)),(76,(-28.3,30.8,2.1)))
            shift = line(ZERO,(24,(.08,.29,.07)),(56,(0,-.19,-.14)))
            tilt = line(guard,(27,(-8.3,34,-13.5)),(61,(-6.8,35.6,-14.6)))
            arm = line(left,(27,(2.68,-3.05,6.16)),(63,(2.78,-3.39,5.94)))
        elif clip==LOAD:
            angle = line(hold,(8,(-35,25,0)),(16,(-14,17,5)),(28,(-9,12,5)),
                         (37,(-12,12,3)),(43,(-25,24,1)),(46,(-21,20,2)),(54,(-29,31,2)))
            shift = line(ZERO,(13,(.6,1.36,-1.5)),(30,(1.4,1.8,-2)),(43,(.6,-.9,0)),(48,(0,.4,0)))
            tilt = line(guard,(16,(-15,26,-20)),(37,(-12,25,-18)))
            joint = line(0,(8,0),(11,5),(18,39),(21,41),(36,41),(40,31),(44,0),(46,2.2),(49,0))
            advance = [(0,0),(20,0),(24,9),(30,58),(32,61.7),(35,60),(end-1,60),(end,0)]
        elif clip==STAKE:
            angle = line(hold,(9,(-19,21,5)),(15,(-51,35,1)),(19,(-47,38,-2)),
                         (26,(-48,36,0)),(38,(-34,25,4)))
            shift = line(ZERO,(10,(-1,-1.2,-2.4)),(16,(3.8,1.1,4.9)),
                         (19,(2.65,.4,3.35)),(28,(2.9,.7,3.6)),(40,(-.25,0,-.8)))
            stroke = line(0,(13,0),(15,3),(17,12),(23,12),(26,10.8),(32,1.1),(35,0))
            kick = line(0,(16,0),(18,-.84),(22,-.41),(28,0))
            tilt = line(guard,(10,(-10,40,-18)),(18,(-4,22,-8)),(32,(-6,29,-11)))
            energy = [(9,1),(13,2),(16,3),(21,2),(29,1),(36,0)]
        elif clip==FIRE:
            angle = line(hold,(11,(-34,27,1)),(29,(-42,34,-5)),(42,(-41,35,-5)),
                         (46,(-32,41,-2)),(52,(-38,37,-3)),(61,(-36,35,-1)),(80,(-30,30,2)))
            shift = line(ZERO,(21,(1,-1,-1.2)),(42,(1.55,.3,1.4)),(46,(-1.35,-2.65,-2.6)),
                         (53,(.3,-1.25,-1.3)),(66,(.3,-1.1,-1.05)))
            tilt = line(guard,(24,(-12,29,-21)),(46,(-16,23,-17)),(61,(-10,27,-20)))
            arm = line(left,(23,(3.3,-2.7,7.5)),(46,(2.45,-3.65,6.1)),(60,(2.9,-3.15,6.75)))
            kick = line(0,(42,0),(45,-1.34),(49,-.91),(55,-.38),(65,0))
            flare = line(0,(9,0),(14,8),(25,43),(31,51),(59,51),(66,43),(76,7),(80,0))
            energy = [(12,1),(27,2),(39,3),(50,2),(61,1),(76,0)]
        else:
            # Stow, settle against the back, then take the same path out to guard.
            angle = line(hold,(12,(-17,14,6)),(32,(-19,-5,24)),(43,(-22,-7,22)),
                         (64,(-21,-6.3,23)),(98,(-22,-7,22)),(127,(-21,-6.3,23)),(151,(-21.5,-6.8,23)),(174,(-16,13,5)))
            shift = line(ZERO,(14,(-1,2,-3)),(36,(-6.4,-2.3,-7)),(54,(-6.25,-2,-7.2)),
                         (84,(-6.45,-2.5,-7.2)),(124,(-6.25,-2,-7.2)),(154,(-6.4,-2.3,-7)),(176,(-1,1.9,-3)))
            tilt = line(guard,(32,(4,12,11)),(68,(3,11,10)),(100,(4,12,11)),(128,(3,11,10)),(151,(4,12,11)))
            arm = line(left,(35,(6.1,-1.5,-1)),(60,(6.2,-1.3,-1.2)),(88,(6.1,-1.6,-1)),(128,(6.2,-1.3,-1.2)),(156,(6.1,-1.5,-1)))
        def sample(bone,ch,keys,fn=lambda v:v):
            channel(bone,ch,[(i,fn(curve(i,keys))) for i in range(end+1)])
        sample(GL,"rotation",angle,aim)
        sample(GL,"position",shift)
        sample(SH,"rotation",tilt)
        sample(SH,"position",arm)
        if clip==LOAD:
            sample("barrel_hinge","rotation",joint,lambda v:(0,0,-v))
            # Six identical stations. Drop the equivalent turn only behind the closed latch.
            sample("shell_drum","rotation",advance,lambda v:(0,v,0))
            tracks[ids["shell_drum"]]["keyframes"][-2]["interpolation"]="step"
        if clip in (STAKE,FIRE):
            sample("barrel_recoil","position",kick,lambda v:(0,v,0))
            if clip==STAKE:
                sample("wyrmstake_spike","position",stroke,lambda v:(0,v,0))
            else:
                for name,axis in vents.items():
                    sample(name,"rotation",flare,lambda v:np.multiply(axis,v))
            for name,(level,distance) in travel.items():
                channel(name,"position",[(i,distance if k==level else ZERO)
                                         for i,k in [(0,0),*energy,(end,0)]],True)
        doc["animations"].append(dict(name=clip, uuid=uid(clip), length=end/FPS, snapping=FPS,
            override=True, loop="loop" if clip in (CARRY,GUARD) else "hold", animators=tracks))


# Master drawings in developed barrel coordinates and on the shield plane.
# Each band is a hand-placed sweep with tapering layers of dark and bright steel.
def sweep(draw, points, widths):
    p = np.array([points[0], *points, points[-1]],float)
    line = []
    for a,b,c,d in zip(p,p[1:],p[2:],p[3:]):
        for t in np.linspace(0,1,16,endpoint=False):
            v = b + .5*t*((c-a)+t*((2*a-5*b+4*c-d)+t*(3*b-3*c+d-a)))
            line.append(tuple(np.rint(v).astype(int)))
    line.append(points[-1])
    for width,tone in widths:
        draw.line(line,fill=tone,width=width,joint="curve")


def damascus(shield=False):
    im = Image.new("L",(96,96) if shield else (84,128),2)
    pen = ImageDraw.Draw(im)
    wake = [(27,3),(22,2),(18,1),(15,3),(10,2),(7,4),(4,3),(2,2)]
    fold = [(16,2),(13,3),(10,2),(7,1),(4,3),(2,4)]
    ridge = [(6,2),(4,3),(2,4)]
    etch = [(4,2),(2,1)]
    if shield:
        paths = [
            (wake,[(-8,60),(14,54),(29,40),(23,28),(31,14),(55,6),(68,-8)]),
            (fold,[(23,-9),(17,12),(6,24),(-7,25)]),
            (wake,[(102,18),(68,17),(39,31),(44,52),(62,49),(64,36),(54,37),(53,42)]),
            (ridge,[(101,26),(77,24),(62,27),(49,35),(47,41)]),
            (fold,[(106,63),(84,54),(79,40),(91,36),(95,42)]),
            (etch,[(103,73),(87,67),(76,58),(72,47),(73,38)]),
            (wake,[(-6,102),(10,78),(30,65),(56,68),(71,61),(61,77),(62,96)]),
            (fold,[(42,99),(45,86),(37,80),(26,82),(17,95)]),
            (ridge,[(3,69),(23,56),(30,47),(36,55),(52,61)]),
            (etch,[(77,104),(70,83),(76,71),(89,78),(95,94)]),
            (ridge,[(55,0),(45,12),(32,21),(32,30)]),
        ]
    else:
        paths = [
            (wake,[(-12,18),(9,10),(29,20),(44,15),(49,-9)]),
            (fold,[(85,14),(67,19),(54,10),(60,-5)]),
            (wake,[(-9,59),(16,49),(27,34),(18,23),(4,29),(7,37),(13,35)]),
            (wake,[(88,62),(70,57),(62,35),(76,27),(80,38),(74,43),(71,38)]),
            (fold,[(37,0),(31,13),(37,30),(51,28),(56,19),(54,42),(42,49)]),
            (ridge,[(11,57),(28,47),(34,37),(42,41),(50,37)]),
            (etch,[(63,-3),(67,9),(83,7)]),
            (wake,[(-12,66),(14,73),(30,59),(50,62),(62,70),(78,66),(95,74)]),
            (fold,[(97,96),(77,91),(65,77),(52,78),(47,89),(55,92),(58,87)]),
            (wake,[(3,132),(19,106),(37,100),(37,82),(24,80),(15,90),(24,93),(27,89)]),
            (fold,[(-7,111),(6,97),(6,83),(-4,81)]),
            (wake,[(49,134),(50,111),(66,104),(79,115),(91,107)]),
            (ridge,[(37,124),(34,114),(44,104),(60,98),(68,100)]),
            (etch,[(84,82),(73,78),(67,72),(56,70)]),
        ]
    for widths,path in paths:
        sweep(pen,path,widths)
    return np.array(im)


def inscription():
    """Cut the branching meridians first, then the split triangular cartouches."""
    plate = Image.new("L",(84,128))
    pen = ImageDraw.Draw(plate)
    for path in [
        [(14,10),(42,72),(56,70),(70,10)],[(28,70),(42,72),(56,110)],
        [(28,70),(12,80),(4,112)],[(56,70),(72,77),(84,74)],[(0,74),(12,80)],
    ]:
        pen.line(path,1,2)
    for x,y in ((42,72),(56,70),(12,80),(72,77)):
        pen.polygon([(x-4,y),(x,y-4),(x+4,y),(x,y+4)],1)
        pen.polygon([(x-2,y),(x,y-2),(x+2,y),(x,y+2)],0)
    # The large paired seals follow the two clearings between the chain runs.
    for path in [
        [(36,51),(43,39),(49,51),(40,51)],[(42,47),(43,46)],
        [(32,42),(35,45),(37,40)],[(48,39),(51,43),(53,40)],
        [(38,36),(42,32),(46,36)],[(42,26),(42,30)],
        [(39,55),(42,59),(46,55)],[(42,62),(42,65)],
        [(37,85),(42,81),(48,86),(43,86)],[(39,89),(46,89),(43,95),(40,92)],
        [(44,99),(49,94),(49,100)],[(40,102),(43,108),(48,103)],
        [(23,52),(19,55),(23,60)],[(23,65),(20,67),(15,62),(20,61)],
        [(61,48),(66,41),(68,46)],[(63,51),(68,57),(71,50)],
    ]:
        pen.line(path,2,2,joint="curve")
    for line in [[(42,40),(40,44)],[(43,81),(46,84)],[(41,56),(43,57)],
                 [(40,89),(44,89)],[(43,33),(45,35)],[(40,70),(43,71)]]:
        pen.line(line,3,2)
    return np.array(plate)


BOWL, JACKET, SCRIPT = damascus(True), damascus(), inscription()


def register_materials():
    # Mixed tiles keep the original physical recipe. The last twelve pigment
    # entries are exclusively for the engraved portions of the same face.
    for elem,ramp in RAMPS.items():
        for name in (IRON, BLUE):
            r = ink.RECIPES[name]
            key = elem+"_"+name
            ink.RECIPES[key] = ink.Recipe(r.colors+" "+ramp,r.roughness,r.metallic,100,
                                          r.extra_steps + tuple(range(7,19)))
            ink.EMISSIVES.add(key)


def texel_centers(c,side,w,h):
    points = np.array([[c["to" if k & (1<<a) else "from"][a] for a in range(3)]
                       for k in fast.FACES[side]])
    center = np.array(c["origin"])
    tl,tr,bl,_ = center+(points-center) @ fast.matrix_zyx(*c["rotation"]).T
    v,u = np.indices((h,w))
    return tl + (tr-tl)*((u+.5)/w)[...,None] + (bl-tl)*((v+.5)/h)[...,None]


def dimensions(c,side):
    lengths = np.maximum(1,np.floor(np.subtract(c["to"],c["from"])*4+.500001)).astype(int)
    a,b = {"east":(2,1),"west":(2,1),"south":(0,1),"north":(0,1),
           "up":(0,2),"down":(0,2)}[side]
    return int(lengths[a]),int(lengths[b])


def forged(b,name,side,mat):
    x,y,w,h = b.x,b.y,b.w,b.h
    if h>w:
        x,y,w,h = y,x,h,w
    link = name in ("chain_bow","edge_link","chain_rail")
    raised = link or name in ("hammered_lip","seal_cheek","bayonet_edge","mantle_edge",
                              "lancet","stake_tip","trunnion","muzzle_lip","knuckle_post")
    center = 3 if raised or mat==GOLD else 2
    if name in ("muzzle_wall","cannon") and side in ("north","south"):
        center = 1
    b.dab(x>=0,center,128)
    # Short-edged hammer scallops, broken ridges and warm oxide trapped under the lip.
    if h>=3:
        b.dab((y==h-1)&(x>w*.21),max(0,center-1),125)
        b.dab((y==0)&(x<w*.8),min(4,center+1),131)
    if h>=5:
        shadow = (y>h*.56)&(x+.65*y>w*.85)
        b.dab(shadow,center-1,126)
        for _ in range(max(1,w*h//43)):
            cx,cy = b.rng.randrange(w),b.rng.randrange(h)
            sign = b.rng.choice((-1,-1,1))
            span = b.rng.choice((2,3,4,5))
            mark = (x>=cx)&(x<cx+span)&(y==cy-((x-cx)>=3))
            b.dab(mark,center+sign,128+sign*3)
            if b.rng.random()<.45:
                b.dab((x>=cx-1)&(x<=cx+1)&(y==cy+1),center,126)
        if mat==IRON and w>=10:
            b.dab((x>w*.3)&(x<w*.61)&(y==h-2),7,125)
    if raised and w>=4:
        stop = b.rng.randint(2,max(2,w//2))
        b.dab((x<stop)&(y==0),5,133)
        if h>2:
            b.dab((x>=stop+1)&(y==h-1),1,124)
    if name=="rune_drum" and side=="south":
        b.dab(x>=0,1,126)
        b.dab((x==0)|(x==w-1),3,130)
    if mat==GOLD and w>4:
        b.dab((x<.44*w)&(y==0),5,132)
    if name in ("muzzle_lip","muzzle_wall") and side=="up":
        # Pitted, oil-soaked crown. Keep high polish off the broad striking face.
        b.tone[:] = np.maximum(1,b.tone.astype(int)-1)
        b.height[:] -= 4


def leather(b,name):
    x,y,w,h = b.x,b.y,b.w,b.h
    if b.h>b.w:
        x,y,w,h = y,x,h,w
    b.dab(x>=0,2,128)
    b.dab((y<h*.45)&(x<w*.8),3,130)
    b.dab((y==h-1)&(x>w*.24),1,125)
    if name in ("pistol_grip","transverse_handgrip","stock_tang"):
        for start in (1,6,12,17,23,30,36,43,51):
            seam=x+np.floor(.53*y)-start
            b.dab(seam==0,1,122)
            b.dab((seam==1)&(y<h*.68),4,132)
    elif h>=4 and w>=5:
        b.dab((y==1)&(x>1)&(x<5),4,132)
        b.dab((y==h-2)&(x>=w-4),2,126)


def swirls(b,c,side):
    p = texel_centers(c,side,b.w,b.h)
    name = kind(c)
    if name in ("dome_crown","domed_plate","shield_back"):
        x,y,z = np.moveaxis(p-SHIELD,2,0)
        u,v = (48+4*x).astype(int),(48-4*y).astype(int)
        grain = BOWL[v,u]
        if side=="north":
            grain = np.maximum(1,grain.astype(int)-1)
        if side=="south":
            for angle in (79,118,157,196,235):
                a = math.radians(angle)
                grain[np.hypot(x-6.13*math.cos(a),y-6.13*math.sin(a))<1.91]=1
        marks = np.zeros_like(grain)
    else:
        x,y,z = np.moveaxis(p-GUN,2,0)
        u = np.floor(42+np.arctan2(x,z)*84/np.pi).astype(int)%84
        v = np.clip(np.floor(4*(60-y)).astype(int),0,127)
        grain = JACKET[v,u]
        marks = SCRIPT[v,u] if name in ("cannon","muzzle_wall") else np.zeros_like(grain)
    b.tone[:] = grain
    b.height[:] = 122+2*grain
    return marks


def seal(b,n):
    # Seven different chisel cuts across the broadest of the four crossing cap faces.
    paths = [
        [[(2,3),(4,1),(5,4),(7,1)],[(9,1),(10,3),(8,4)]],
        [[(2,4),(2,1),(5,1),(5,3),(4,3)],[(7,4),(9,4),(9,1),(10,1)],[(7,1),(7,2)]],
        [[(2,4),(3,1),(5,3)],[(7,1),(6,4),(10,2)]],
        [[(2,2),(5,1),(4,4)],[(6,3),(8,1),(10,3),(8,4)]],
        [[(2,1),(3,4),(6,2)],[(7,4),(9,1),(10,3)]],
        [[(2,3),(4,1),(6,4),(8,1)],[(9,4),(10,3)]],
        [[(2,1),(4,3),(6,1)],[(5,4),(7,3),(9,1),(10,4)]],
    ]
    plate = Image.new("L",(b.w,b.h))
    pen = ImageDraw.Draw(plate)
    for path in paths[n]:
        pen.line(path,2,1)
    for x,y in [paths[n][0][1],paths[n][1][0]]:
        pen.line(((x,y),(x+1,y)),3,1)
    return np.array(plate)


def furnace(b):
    # Layered tongues within the neck window, bounded by a cold rim.
    im = Image.new("L",(b.w,b.h))
    p = ImageDraw.Draw(im)
    p.polygon([(1,2),(5,0),(8,3),(8,10),(9,15),(7,22),(3,23),(1,17)],1)
    p.polygon([(3,3),(6,1),(6,7),(8,12),(6,20),(4,22),(4,15),(2,11),(4,8)],2)
    p.polygon([(4,5),(5,4),(5,9),(7,13),(5,18),(5,14),(4,12)],3)
    return np.array(im)


def finish(b,mat,marks,heat):
    if marks is not None and marks.any():
        marks = marks.copy()
        ink.cluster(marks,marks)
        lit = marks>0
        if lit.any():
            edge = np.pad(lit,1)
            rim = (edge[:-2,1:-1]|edge[2:,1:-1]|edge[1:-1,:-2]|edge[1:-1,2:]) & ~lit
            b.dab(rim,1,125)
            b.tone[lit] = 7+3*heat+marks[lit]
            b.height[lit] = 124-marks[lit]
            mat = PRIMARY+"_"+mat
    ink.cluster(b.tone,b.height)
    # Chipped highlights are subordinate to a continuous, quiet body color.
    body = b.tone<8
    if body.any():
        steps = np.minimum(b.tone,6).copy()
        steps[b.tone==7] = 3
        mode = np.bincount(steps[body]).argmax()
        quiet = abs(steps.astype(int)-mode)<=1
        if quiet[body].mean()<.56:
            b.tone[body] = np.clip(steps[body],max(0,mode-1),min(5,mode+1))
    tile = ink.channels(mat,b.tone,b.height)
    tile.maps["emissive"][b.tone<8]=0
    return tile


def paint(c,side,seed,layer):
    if layer and side==layer[1]:
        c,_,heat=layer
    else:
        heat=0
    name = kind(c)
    w,h = dimensions(c,side)
    if name in ("chamber_flute","shell_rim","primer"):
        seed = list(fast.FACES).index(side)
    b = ink.Brush(w,h,side,seed)
    marks = None
    mat = IRON
    if (name in ("domed_plate","dome_crown","shield_back") or
        (name=="cannon" and side in ("east","west")) or
        (name in ("muzzle_wall","bell_shoulder") and side=="south")):
        mat = BLUE
        marks = swirls(b,c,side)
    elif name in ("pistol_grip","transverse_handgrip","cuff_riser","cuff_bridge",
                  "cuff_arch","bracer_pad","lance_rest","stock_tang"):
        mat = HIDE
        leather(b,name)
    else:
        if name in ("cuff_buckle","grip_ferrule","post_pin","rivet_head","shell_rim",
                    "tang_band","hinge_bushing","trigger","saddle_jaw","stake_band",
                    "index_setting","buckle_tongue"):
            mat = GOLD
        if name=="brass_escutcheon" and side=="south":
            mat = GOLD
        forged(b,name,side,mat)
        if name=="core_window" and side=="south":
            marks = furnace(b)
        if name=="index_seal" and side=="south":
            marks = np.full((h,w),1,np.uint8)
            marks[1:-1,1:-1] = 2
        if name=="rune_drum" and side=="south":
            n,band = divmod(int(c["name"].split("_")[-1])-65,10)
            if band==0:
                marks = seal(b,n)
    return finish(b,mat,marks,heat)


def region(uv,border=0):
    x,y,u,v = uv
    return np.s_[y-border:v+border,x-border:u+border]


def atlas_faces(doc,layers):
    register_materials()
    tiles,faces,uvs = {},{},{}
    for i,c in enumerate(doc["elements"]):
        for j,side in enumerate(fast.FACES):
            key = (c["name"],side)
            faces[key] = c["faces"][side]
            tiles[key] = paint(c,side,i*6+j,layers.get(c["uuid"]))
    # Two pixels of extended edges plus a neutral two-pixel alley between islands.
    sky = np.zeros(N,int)
    for key in sorted(tiles,key=lambda k:tiles[k].size[::-1], reverse=True):
        t = tiles[key]
        w,h = t.size
        span = w+2*PAD+2
        line = np.lib.stride_tricks.sliding_window_view(sky,span).max(1)
        x = int(line.argmin())
        y = int(line[x])
        sky[x:x+span] = y+h+2*PAD+2
        uvs[key] = [x+PAD,y+PAD,x+PAD+w,y+PAD+h]
        faces[key].update(uv=uvs[key],texture=4 if t.maps["emissive"].any() else 0)
    assert sky.max()<=N and len(uvs)==len(doc["elements"])*6, sky.max()
    doc["resolution"] = dict(width=N,height=N)
    return tiles,uvs


def swatch_index(rgb,element):
    match = (rgb[:,None,:]==GLOW[element]).all(-1)
    assert match.any(1).all()
    return match.argmax(1)


def tint(tiles,elem):
    if elem==PRIMARY:
        return tiles
    result = tiles.copy()
    for key,t in tiles.items():
        emission = t.maps["emissive"]
        active = emission.any(2)
        if active.any():
            m = t.maps.copy()
            m["albedo"] = t.maps["albedo"].copy()
            m["emissive"] = emission.copy()
            shade = GLOW[elem][swatch_index(emission[active],PRIMARY)]
            m["emissive"][active] = shade
            m["albedo"][active,:3] = shade
            result[key] = ink.Tile(t.material.replace(PRIMARY,elem),m,t.inlay)
    return result


NEUTRAL = dict(albedo=[18,19,25,255],normal=[128,128,255],metallic=0,roughness=145,
               height=128,emissive=[0,0,0],mer=[0,0,145])


def maps_at(folder):
    return {k:np.array(Image.open(folder/(k+".png"))) for k in MAPS}


def save_maps(tiles,uvs,elem):
    atlas = {k:np.broadcast_to(np.uint8(NEUTRAL[k]),(N,N)+np.shape(NEUTRAL[k])).copy()
             for k in ink.CHANNELS}
    timed = np.zeros((N,N),bool)
    for key,t in tiles.items():
        loc = region(uvs[key],PAD)
        if t.maps["emissive"].any():
            timed[loc] = True
        for k,data in t.maps.items():
            atlas[k][loc] = np.pad(data,[(PAD,PAD),(PAD,PAD)]+[(0,0)]*(data.ndim-2),mode="edge")
    glow = atlas["emissive"]
    atlas["mer"] = np.dstack((atlas["metallic"],glow.max(2),atlas["roughness"]))
    frames = np.zeros((8,N,N,3),np.uint8)
    active = glow.any(2)
    for i,gain in enumerate(PULSE):
        frames[i,active] = np.uint8(np.rint(np.minimum(255,glow[active]*gain)))
    atlas["emissive_anim"] = frames.reshape(-1,N,3)
    folder = directory(elem)
    folder.mkdir(exist_ok=True,parents=True)
    for k,data in atlas.items():
        ink.save_channel(folder/(k+".png"),"emissive" if k=="emissive_anim" else k,data)
    return timed


def embed(doc,elem,maps,timed):
    doc.update(name=STEM if elem==PRIMARY else STEM+"_"+elem,
               model_identifier="auguring_omen_"+elem, textures=[],texture_groups=[])
    frames = maps["emissive_anim"].reshape(8,N,N,3)
    hot = maps["emissive"].any(2)
    for speed,name in enumerate(("Blackened steel",elem)):
        group = uid("material/"+name)
        doc["texture_groups"].append(dict(name=name,uuid=group,is_material=True,material_config={}))
        for k,ch in (("albedo","color"),("normal","normal"),("height","height"),("mer","mer")):
            pixels = maps[k]
            filename = k
            if speed:
                filename = "emissive_anim" if k=="albedo" else "engraved_"+k
                data = np.broadcast_to(np.uint8(NEUTRAL[k]),(8,)+pixels.shape).copy()
                data[:,timed] = pixels[timed]
                if k=="albedo":
                    data[:,hot,:3] = frames[:,hot]
                    data[:,hot,3] = 32
                elif k=="mer":
                    data[:,hot,1] = frames[:,hot].max(-1)
                pixels = data.reshape((-1,)+pixels.shape[1:])
            buf = io.BytesIO()
            Image.fromarray(pixels).save(buf,"PNG")
            tex = dict(name=filename+".png",uuid=uid(filename),id=str(len(doc["textures"])),
                       group=group,pbr_channel=ch,width=N,height=len(pixels),uv_width=N,uv_height=N,
                       path="",internal=True,visible=True,file_format="png",
                       render_mode="emissive" if speed and k=="albedo" else "default",
                       source="data:image/png;base64,"+base64.b64encode(buf.getvalue()).decode())
            if speed:
                tex.update(frame_time=2,frame_order_type="loop",frame_interpolate=False,fps=10)
            doc["textures"].append(tex)
    variant(elem).write_text(json.dumps(doc,separators=(",",":"))+"\n")


def verify(doc,tiles,uvs,elem,maps,base,timed):
    report = ink.audit_deai_textures(tiles,uvs=uvs,atlas={k:maps[k] for k in ink.CHANNELS})
    glow = maps["emissive"]
    hot = glow.any(2)
    frames = maps["emissive_anim"].reshape(8,N,N,3)
    assert np.array_equal(hot,base["emissive"].any(2))
    assert np.array_equal(frames[0],glow)
    assert np.array_equal(maps["albedo"][hot,:3],glow[hot])
    assert np.array_equal(maps["mer"],np.dstack((maps["metallic"],glow.max(2),maps["roughness"])))
    assert ink.pixel_defects(maps["mer"],"mer")== (0,0)
    for frame in frames:
        assert ink.pixel_defects(frame,"emissive")== (0,0)
    diffs = {}
    for k,a in maps.items():
        diff = (a!=base[k])
        if a.ndim==3:
            diff = diff.any(2)
        exclude = np.tile(hot,(8,1)) if k=="emissive_anim" else hot
        diffs[k] = int(np.count_nonzero(diff & ~exclude))
        if k in ("normal","roughness","metallic","height"):
            assert not diff.any()
    assert not any(diffs.values()),diffs
    # Include the unlit substrate on mixed faces in the quiet-area measurement.
    quiet = unlit = 0
    minimum = 1.
    counts = Counter()
    leaks = 0
    rune_pixels = {}
    for (cube,side),t in tiles.items():
        a = t.maps["albedo"][:,:,:3]
        # Determine permitted light from the painted pigment, independently
        # of the emissive map under test. Iron, leather and fittings stay black.
        lit = (a[:,:,None,:]==GLOW[elem]).all(3).any(2)
        assert np.array_equal(t.maps["emissive"].any(2),lit)
        if lit.any():
            part = cube.rsplit("_",1)[0]
            assert part in ("rune_drum","core_window","index_seal","cannon","muzzle_wall") or part.startswith(("jacket_","vent_"))
            counts[part] += int(lit.sum())
            if part=="rune_drum":
                rune_pixels[cube]=int(lit.sum())
            for frame in frames:
                assert ink.pixel_defects(frame[region(uvs[(cube,side)])],"emissive")== (0,0)
        leaks += int(np.count_nonzero(t.maps["emissive"][~lit]))
        if lit.all():
            continue
        r = ink.RECIPES[t.material]
        matches = (a[~lit,None,:]==r.palette).all(-1)
        values = r.steps[matches.argmax(1)]
        q = int((abs(values-np.bincount(values).argmax())<=1).sum())
        quiet += q
        unlit += len(values)
        minimum = min(minimum,q/len(values))
    leaks += int(np.count_nonzero(frames[:,~hot]))
    assert len(rune_pixels)==7 and minimum>=.55 and leaks==0,(minimum,leaks)
    scene = fast.BBScene(variant(elem))
    assert scene.bb["elements"]==doc["elements"] and scene.bb["animations"]==doc["animations"]
    assert scene.bb["groups"]==doc["groups"] and scene.bb["outliner"]==doc["outliner"]
    for i,k in enumerate(("albedo","normal","height","mer")):
        pixels = scene.textures[i]["arr"]
        recovered = pixels[:,:,0] if k=="height" else pixels[:,:,:maps[k].shape[2]]
        assert np.array_equal(recovered,maps[k])
    live = scene.textures[4]["arr"].reshape(8,N,N,4)
    assert np.all(live[:,~hot,3]==255) and np.all(live[:,hot,3]==32)
    assert np.array_equal(live[:,hot,:3],frames[:,hot])
    assert np.all(live[:,timed&~hot,:3]==maps["albedo"][timed&~hot,:3])
    assert np.array_equal(scene.textures[7]["arr"][:,:,1],maps["emissive_anim"].max(2))
    report.update(quiet_pct=round(100*quiet/unlit,4),min_face_quiet_pct=round(100*minimum,4),
                  quiet_texels=quiet,non_emissive_texels=unlit,emissive_texels=sum(counts.values()),
                  emission_by_part=dict(counts),shield_rune_pixels=rune_pixels,
                  emission_leaks=leaks,non_emissive_diff=diffs,
                  animated_faces=sum(t.maps["emissive"].any().item() for t in tiles.values()))
    return report


def measurements():
    scene = fast.BBScene(MODEL)
    assert len(scene.elements)==len(scene.bb["elements"])
    rest = scene.collect_quads(GUARD,0)[1]
    seams = {}
    for anim in scene.bb["animations"]:
        clip = anim["name"]
        assert anim["snapping"]==FPS and anim["length"]==ENDS[clip]/FPS
        for track in anim["animators"].values():
            assert all(abs(k["time"]*FPS-round(k["time"]*FPS))<1e-6 for k in track["keyframes"])
        for tag,t in (("start",0),("end",anim["length"])):
            pts = scene.collect_quads(clip,t)[1]
            seams[clip+"_"+tag] = float(np.linalg.norm(pts-rest,axis=1).max())
    assert max(seams.values())==0.
    def value(clip,bone,ch,frame):
        return np.array(fast.eval_channel(scene.clips[clip][bone][ch],frame/FPS,ZERO))
    assert value(LOAD,"barrel_hinge","rotation",21)[2]==-41
    assert value(LOAD,"shell_drum","rotation",35)[1]==60
    assert value(STAKE,"wyrmstake_spike","position",17)[1]==12
    for name in ("outer","lower","inner","upper"):
        assert np.linalg.norm(value(FIRE,"radiator_"+name,"rotation",42))==51
    assert value(STAKE,"barrel_recoil","position",18)[1]==-.84
    assert value(FIRE,"barrel_recoil","position",45)[1]==-1.34
    return dict(fps=FPS,frames=ENDS,max_join_bb=max(seams.values()),boundary_displacement_bb=seams,
                hinge_degrees=41,drum_degrees=60,stake_travel_bb=12,radiator_degrees=51,
                thrust_recoil_bb=.84,fire_recoil_bb=1.34)


def export():
    doc,layers,travel = sculpt()
    animate(doc,travel)
    tiles,uvs = atlas_faces(doc,layers)
    reports = {}
    for elem in RAMPS:
        art = tint(tiles,elem)
        timed = save_maps(art,uvs,elem)
        maps = maps_at(directory(elem))
        if elem==PRIMARY:
            base = maps
        embed(doc,elem,maps,timed)
        reports[elem] = verify(doc,art,uvs,elem,maps,base,timed)
        print(elem, "chassis diff",sum(reports[elem]["non_emissive_diff"].values()),flush=True)
    shutil.copyfile(variant(PRIMARY),MODEL)
    for k in MAPS:
        shutil.copyfile(directory(PRIMARY)/(k+".png"),TEX/(k+".png"))
    stats = dict(reports[PRIMARY],cubes=len(doc["elements"]),meshes=0,bones=len(doc["groups"]),
                 primary_element=PRIMARY,px_per_bb=4,pad_px=PAD,
                 min_dimension_bb=round(min(b-a for e in doc["elements"] for a,b in zip(e["from"],e["to"])),6),
                 motion=measurements(),variants=reports,flipbook=dict(fps=10,frames=8),
                 non_emissive_chassis_pixel_diff={k:sum(r["non_emissive_diff"].values()) for k,r in reports.items()})
    (PRE/"deai_metrics.json").write_text(json.dumps(stats,indent=2)+"\n")
    print("Audited",stats["faces"],"faces,",stats["quiet_pct"],"percent quiet")
    return stats


# The two CPU preview modules handle Blockbench transforms, projection, visibility
# and GGX shading. Use the actual animated islands at each sampled pose.
class Studio:
    def __init__(self,elem=None):
        self.scene = fast.BBScene(variant(elem) if elem else MODEL)
        self.maps = maps_at(directory(elem) if elem else TEX)
        self.roots = self.scene.bb["outliner"]

    def quads(self,part,clip,frame,turn,local=False):
        s = self.scene
        s.bb["outliner"] = [n for n in self.roots if not part or s.groups[n["uuid"]]["name"]==part]
        # Lock the camera to the hand for the close-ups of the internal mechanisms.
        tracks = s.clips.get(clip,{})
        hand = tracks.pop(part,None) if local else None
        quads,_ = s.collect_quads(clip,frame/FPS)
        if hand is not None:
            tracks[part] = hand
        s.bb["outliner"] = self.roots
        return [(p@turn.T,uv,i) for p,uv,i in quads]

    def render(self,size,part=None,clip=None,frame=0,turn=np.eye(3),eye=EYE,margin=1.055,
               focus=None,framing=None,channel=None,aa=1.1,local=False):
        q = self.quads(part,clip,frame,turn,local)
        w,h = [round(v*aa) for v in size]
        camera = framing or pbr.camera(eye,q,w,h,margin)
        visible = q
        if focus:
            center,span = focus
            center = (GUN+center)@turn.T
            box = center + np.array([[-span/2,-.1,0],[span/2,.1,0]])
            camera = pbr.camera(eye,[(box,None,0)],w,h,1)
            def inside(face):
                p = (face[0]@camera[0]+camera[1])[:,:2]
                return (p.max(0)>0).all() and (p.min(0)<[w,h]).all()
            visible = [face for face in q if inside(face)]
        mask,hit = pbr.raster(visible,camera,w,h)
        maps = self.maps.copy()
        phase = (frame*10//FPS)%8
        maps["emissive"] = maps["emissive_anim"][phase*N:(phase+1)*N]
        x,y = hit[:,3:5].astype(int).T
        result = np.zeros((h,w,4),np.uint8)
        result[mask,3] = 255
        if channel:
            data = maps[channel][y,x]
            if channel=="height":
                data = np.uint8(np.clip(128+(data.astype(float)-128)*13,0,255))
            result[mask,:3] = data[:,None] if data.ndim==1 else data[:,:3]
        else:
            colors = []
            for start in range(0,len(hit),420000):
                block = hit[start:start+420000]
                light,em = pbr.shade(q,block,camera[0][:,2],maps,np.array([0,1e6,0]))
                i,j = block[:,3:5].astype(int).T
                pigment = maps["albedo"][j,i,:3]/255
                ndv = (block[:,11:14]@camera[0][:,2]).clip(0,1)[:,None]
                # Broad camera-side bounce holds detail in the dark back iron.
                lit = (light-1.55*em)*1.02 + pigment**2.2*(.46+.28*ndv)
                # Compress the specular shoulder on the darkest steel under the rim light.
                steel = (maps["metallic"][j,i,None] > 150) & (pigment[:,0:1]<pigment[:,2:3])
                knee = .10 + .85*pigment**2.2
                high = np.maximum(0,lit-knee)
                lit = np.where(steel, np.minimum(lit,knee)+.085*high/(high+.085), lit)
                hot = em.any(1)
                lit[hot] = lit[hot]*.10 + em[hot]*1.28
                excess = np.maximum(0,lit-.68)
                lit = np.minimum(lit,.68)+excess*.32/(excess+.32)
                srgb = np.where(lit<=.0031308,12.92*lit,1.055*lit.clip(0)**(1/2.4)-.055)
                colors.append(np.uint8(np.rint(255*srgb)))
            result[mask,:3] = np.vstack(colors)
        light = np.zeros((h,w,3),np.uint8)
        if not channel:
            light[mask] = maps["emissive"][y,x]
        return tuple(Image.fromarray(a).resize(size,Image.Resampling.LANCZOS) for a in (result,light))


def mount(page,xy,render,shadow=0,bloom=.15):
    obj,glow = render
    x,y = xy
    if shadow:
        border = 3*shadow
        area = Image.new("L",(obj.width+2*border,obj.height+2*border))
        area.paste(obj.getchannel("A"),(border,border))
        shadow_mask = area.filter(ImageFilter.GaussianBlur(shadow)).point(lambda a:a*.4)
        page.paste((6,9,17),(x-border+shadow//2,y-border+shadow,
                           x-border+shadow//2+area.width,y-border+shadow+area.height),shadow_mask)
    page.paste(obj,xy,obj)
    if bloom:
        area = (x,y,x+obj.width,y+obj.height)
        field = np.asarray(page.crop(area)).astype(float)
        for radius,gain in [(4,bloom),(15,bloom*.65)]:
            field += np.asarray(glow.filter(ImageFilter.GaussianBlur(radius)))*gain
        page.paste(Image.fromarray(field.clip(0,255).astype(np.uint8)),xy)


def backdrop(w,h):
    y,x = np.ogrid[:h,:w]
    pool = np.exp(-2.3*((x/w-.46)**2+(y/h-.45)**2))
    rgb = np.array([37,44,59])+pool[...,None]*[96,101,104]
    return Image.fromarray(np.uint8(rgb))


PAPER, DARK, MUTED, RULE, RUST = "#dce1e6","#111b2a","#46576a","#9daab7","#a53715"
WHITE, COPPER = "#f3f5f6","#fc8650"


def label(page,x,y,text,px=26,color=DARK,style="bold",anchor="lm"):
    mono = style=="mono"
    path = Path("/System/Library/Fonts") / ("Menlo.ttc" if mono else "Avenir Next.ttc")
    if path.exists():
        font = ImageFont.truetype(str(path),px,index=0 if mono or style=="bold" else 5)
    else:
        font = ImageFont.truetype("DejaVuSans"+("Mono" if mono else "-Bold")+".ttf",px)
    ImageDraw.Draw(page).text((x,y),text,font=font,fill=color,anchor=anchor)


def board(size,title,right):
    im = Image.new("RGB",size,PAPER)
    pen = ImageDraw.Draw(im)
    pen.rectangle((0,0,size[0],126),DARK)
    pen.rectangle((48,34,55,92),COPPER)
    label(im,84,65,"AUGURING OMEN",57,WHITE)
    label(im,695,65,title,31,"#d5dee7","mono")
    label(im,size[0]-52,66,right,25,WHITE,"mono","rm")
    return im


def caption(page,x,y,number,title,state="",right=0):
    label(page,x,y,number,23,RUST,"mono")
    label(page,x+52,y,title,32)
    if state:
        label(page,right,y,state,22,MUTED,"mono","rm")


def hero(studio):
    size = (2000,1940)
    im = backdrop(*size)
    mount(im,(0,0),studio.render(size,clip=GUARD,frame=0,margin=1.094,aa=1.15),32,.21)
    im.save(PRE/"pbr_hero.png")


def showcase(s):
    im = board((3000,1990),"GOGMAZIOS    /    GUNLANCE","23    /    FIRE BLAST     +     PBR")
    pen = ImageDraw.Draw(im)
    im.paste(Image.open(PRE/"pbr_hero.png").resize((1200,1164),Image.Resampling.LANCZOS),(48,163))
    label(im,85,212,"01   Guard",33,WHITE)
    for i,(title,state,turn) in enumerate([("Shield","+Z",np.eye(3)),("Rear grip","−Z",ry(180)),
                                          ("Forearm cuffs","3/4",rx(16)@ry(122))]):
        x = 1298+i*560
        caption(im,x,205,f"0{i+2}",title,state,x+513)
        mount(im,(x,258),s.render((514,490),SH,turn=turn),8)
    pen.line((1298,785,2952,785),RULE,2)
    caption(im,1298,834,"05","Gunlance","CLOSED    /    60 BB",2952)
    mount(im,(1298,889),s.render((1654,422),GL,turn=rz(-90),margin=1.03),9)
    pen.line((48,1373,2952,1373),RULE,2)
    for x,number,title,state,clip,frame,turn,focus in [
        (48,"06","Reload","41° BREAK   /   60° INDEX",LOAD,36,ry(45)@rx(34),((0,23.6,0),14)),
        (1526,"07","Wyvern’s Fire","51° OPEN   /   PEAK",FIRE,42,rz(-73)@ry(40),((0,28,0),21))
    ]:
        caption(im,x,1423,number,title,state,x+1418)
        roll = rz(-65) if clip==LOAD else rz(-82)@ry(18)
        mount(im,(x,1490),s.render((956,426),GL,clip,frame,roll,local=True),9,.22)
        detail = backdrop(438,426)
        mount(detail,(0,0),s.render((438,426),GL,clip,frame,turn,local=True,focus=focus),bloom=.22)
        im.paste(detail,(x+980,1490))
    im.save(PRE/"showcase_sheet.png")


def motion_sheet(s):
    # The first and last rows show the actual stance. Side studies of the three
    # actions share one framing per row so recoil, timing and travel stay legible.
    rows = [
        (GUARD,"Guard",[0,23,48,71,96],np.eye(3)),
        (LOAD,"Break-action reload",[0,13,21,33,49],rz(-64)),
        (STAKE,"Wyrmstake thrust",[0,15,18,29,42],rz(-88)),
        (FIRE,"Wyvern’s Fire",[0,18,32,45,75],rz(-88)@ry(19)),
        (CARRY,"Sheathed carry",[0,18,55,145,192],np.eye(3)),
    ]
    im = board((3080,2680),"MOTION    /    24 FPS","05 CLIPS    /    FRAME NUMBERS")
    pen = ImageDraw.Draw(im)
    y = 156
    for n,(clip,title,times,turn) in enumerate(rows):
        full = clip in (GUARD,CARRY)
        h = 499 if full else 264
        w = 582
        root = None if full else GL
        caption(im,48,y+29,f"0{n+1}",title,
                f"{'STANCE' if full else 'HAND VIEW'}    /    F000 – F{ENDS[clip]:03}",3020)
        all_quads = []
        for f in times:
            all_quads.extend(s.quads(root,clip,f,turn,not full))
        framing = pbr.camera(EYE,all_quads,w,h,1.055)
        for col,f in enumerate(times):
            x = 48+600*col
            tile = Image.new("RGB",(w,h+53),"#cbd3db")
            mount(tile,(0,0),s.render((w,h),root,clip,f,turn,framing=framing,local=not full,aa=1),6,.17)
            label(tile,w//2,h+24,f"F{f:03}",22,DARK,"mono","mm")
            im.paste(tile,(x,y+68))
        y += h+144
        pen.line((48,y-9,3030,y-9),RULE,2)
    im = im.crop((0,0,3080,y+12))
    im.save(PRE/"morph_strip.png")


def variants_sheet():
    im = board((3200,1748),"GOGMA ARTIAN    /    FIVE ELEMENTS","FIXED LIGHTING    /    SHARED CHASSIS")
    for i,element in enumerate(RAMPS):
        s = Studio(element)
        x = 46+626*i
        tile = backdrop(602,1008)
        mount(tile,(0,0),s.render(tile.size,GL,FIRE,42,rz(-23)@rx(18)@ry(5),local=True,margin=1.071),14,.22)
        im.paste(tile,(x,277))
        label(im,x+2,210,element.replace("_"," ").title(),38)
        color = tuple(int(c) for c in GLOW[element][7])
        ImageDraw.Draw(im).rectangle((x+529,194,x+599,226),color)
        mount(im,(x,1309),s.render((602,353),SH,turn=ry(22),margin=1.027),6)
        del s
    label(im,46,1701,"WYVERN’S FIRE    /    F042          +          DORMANT SHIELD",24,MUTED,"mono")
    label(im,3150,1701,"NON-EMISSIVE PIXEL DIFFERENCE    0",24,MUTED,"mono","rm")
    im.save(PRE/"element_variants_sheet.png")


def channel_sheet(s):
    im = board((2930,1980),"PBR    /    SURFACE MAPS","960 × 960    /    4 PX PER BB")
    fields = [("albedo","Albedo","sRGB"),("normal","Normal","OPENGL  +Y"),
              ("height","Height","RELIEF ×13"),("roughness","Roughness","LINEAR"),
              ("metallic","Metallic","LINEAR"),("emissive","Emission","FIRE BLAST")]
    for i,(key,title,note) in enumerate(fields):
        x,y = 48+1444*(i%2),172+505*(i//2)
        caption(im,x,y+25,f"0{i+1}",title,note,x+1389)
        pane = Image.new("RGB",(965,397),"#404a58")
        mount(pane,(0,0),s.render(pane.size,GL,FIRE,42,rz(-90),channel=key,
                                  local=True,focus=((0,42.75,0),36.8),aa=1),bloom=0)
        im.paste(pane,(x,y+74))
        raw = Image.fromarray(s.maps[key]).convert("RGB")
        im.paste(raw.resize((397,397),Image.Resampling.NEAREST),(x+992,y+74))
    ImageDraw.Draw(im).line((48,1683,2882,1683),RULE,2)
    label(im,48,1735,"Emission cycle",32)
    label(im,2880,1735,"FURNACE DETAIL    /    8 FRAMES    /    10 FPS",22,MUTED,"mono","rm")
    window = next(e for e in s.scene.elements.values() if e["name"].startswith("vent_front_white"))
    for i,frame in enumerate(s.maps["emissive_anim"].reshape(8,N,N,3)):
        pane = Image.fromarray(frame).crop(window["faces"]["south"]["uv"]).transpose(Image.Transpose.ROTATE_90)
        im.paste(pane.resize((329,139),Image.Resampling.NEAREST),(48+357*i,1793))
    im.save(PRE/"pbr_channels_sheet.png")


def proofs():
    s = Studio()
    for func in (hero,showcase,motion_sheet,channel_sheet):
        func(s)
        print("Rendered",func.__name__,flush=True)
    variants_sheet()
    print("Rendered variants",flush=True)


def document(stats):
    from hashlib import sha256
    def rel(path):
        return path.relative_to(ROOT).as_posix()
    pack = dict(id="23",folder="23_Gogmazios_GL",name_en="Auguring Omen",name_zh="巨戟龙铳枪",
                monster="Gogmazios",weapon_class="Gunlance",family="Wave_A_Gogmazios",version="v3",
                status="completed",w1_blind_audit_score=9.6,w1_mechanics_score=9.7,blind_audit_score=None,
                cubes=stats["cubes"],bones=stats["bones"],meshes=0,bbmodel=rel(MODEL),
                bbmodel_sha256=sha256(MODEL.read_bytes()).hexdigest(),primary_element=PRIMARY,
                variant_elements=list(RAMPS),variant_bbmodels=[rel(variant(k)) for k in RAMPS],
                variant_texture_dirs=[rel(directory(k)) for k in RAMPS],
                animations=list(ENDS),fps=FPS,animation_end_frames=ENDS,
                resolution=dict(width=N,height=N),texture_channels=list(ink.CHANNELS),
                packed_texture="Textures/mer.png",flipbook=dict(path="Textures/emissive_anim.png",
                frames=8,fps=10),audit="Preview/deai_metrics.json",
                previews=["Preview/"+k+".png" for k in ("pbr_hero","showcase_sheet","morph_strip",
                                                        "pbr_channels_sheet","element_variants_sheet")])
    (ROOT/"weapon.json").write_text(json.dumps(pack,indent=2,ensure_ascii=False)+"\n")
    table = "\n".join(f"| [{elem}]({rel(variant(elem))}) | [Maps]({rel(directory(elem))}/) | "
                      f"{stats['non_emissive_chassis_pixel_diff'][elem]} |" for elem in RAMPS)
    readme = f"""# 23 · Auguring Omen / 巨戟龙铳枪

Monster Hunter Wilds TU4 · Gogma Artian gunlance and shield · W2

[Fire Blast model](Model/Gogmazios_GL.bbmodel) · [Showcase](Preview/showcase_sheet.png) · [Motion](Preview/morph_strip.png) · [Five elements](Preview/element_variants_sheet.png) · [Channels](Preview/pbr_channels_sheet.png) · [Measurements](Preview/deai_metrics.json)

![Auguring Omen in guard](Preview/pbr_hero.png)

## Playback

Open the standalone Free project in Blockbench. Use Animate to preview the five clips at 24 fps. Enable texture animation for the faint eight-frame pulse. Each clip enters and exits at the same guard pose. The carry clip includes stowing and drawing so it can join any of the actions.

| Clip | Frames | What to inspect |
|---|---|---|
| `idle_guard` | 0–96 | Four-second breathing loop with dim shield seals, barrel cuts and neck slits. |
| `break_action_reload` | 0–64 | The barrel swings 41° by F21. Six chambers index one station, settle at 60° at F35 and lock after a small latch rebound at F46. |
| `wyrmstake_thrust` | 0–52 | The stake travels 12 BB at F17. The shroud kicks back 0.84 BB at F18. The point clears the muzzle on return by F35. |
| `wyverns_fire` | 0–96 | Four shutters open 51° by F31. Inspect the white-gold core at F42, 1.34 BB recoil at F45 and closed vents at F80. |
| `sheathed_carry` | 0–192 | Stow behind the shield, settle into the carry from F43 to F151 and draw into guard again. |

The middle three rows of the motion sheet follow the hand to isolate the mechanisms. The outer rows include both moving roots. The drum turns around a fixed spindle. Its six identical stations allow the closed drum to reset its angle at the end without reversing the visible rotation.

## Surface and rig

The [approved W1 silhouette](Preview/w1_silhouette_sheet.png) retains the broad bore, swept bayonet and seven seated drums. The transverse grip and both arched cuffs sit on the −Z rear face. See showcase views 03 and 04 for the grip clearance and buckles.

The final project has {stats['cubes']} cubes, {stats['bones']} bones and zero meshes. The 39 flat W1 marking cubes became engraved pixels. Thirty thin, solid inserts carry three heat grades behind the barrel facets and furnace windows. Animation keys bring one grade at a time to the surface. The hottest maps are hidden in idle. The separate 10 fps texture cycle only modulates the selected grade. The slide carries the jacket, chains, stake and engraved inserts together.

The midnight grain follows the developed barrel and shield faces. Groove relief drives the OpenGL +Y normal map. Oil-iron edge wear is confined to broken ridges, with charred leather on the grips and tarnished gold at the buckles and rivets.

## Element pack

| Project | Textures | Changed non-emissive pixels |
|---|---|---:|
{table}

The primary file and root textures use Fire Blast. All five projects embed static and animated material groups. The same UVs address all six channels at {N} × {N}, using 4 px/BB rounded to whole texels and {PAD} px of edge extension. Albedo and emission use sRGB. The height, roughness and metallic maps are scalar data. MER packs metallic in red, peak RGB emission in green and roughness in blue. The external emission strip stacks eight RGB frames vertically. The embedded animated color strip also carries the dark substrate, with fullbright alpha 32 confined to the glowing strokes.

## Verification and rebuild

The saved PNG audit measured {stats['faces']:,} faces, {stats['quiet_pct']}% quiet coverage across unlit texels and {stats['min_face_quiet_pct']}% minimum per face. It found zero overlaps, checkerboards, orphan pixels or emission leaks. The comparison covers all eight PNGs per finish, including padding and the full strip. All ten clip boundaries have {stats['motion']['max_join_bb']} BB maximum displacement from the same guard pose.

Run `/usr/bin/python3 Source/build_gogmazios_gl_v3.py` on this workstation with NumPy and Pillow. The builder reads the W1 model and the three supplied modules in `_inputs/`. Use `--export` for assets, metrics and documentation, or `--preview` to render the five previews from the exported projects. The previews use the supplied Python renderers. Native editor playback and the W2 blind review remain unverified.
"""
    (ROOT/"README.md").write_text(readme,encoding="utf-8")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    choice = cli.add_mutually_exclusive_group()
    choice.add_argument("--export",action="store_true",help="Write assets, metrics and documentation")
    choice.add_argument("--preview",action="store_true",help="Render existing assets only")
    args = cli.parse_args()
    if not args.preview:
        document(export())
    if not args.export:
        proofs()


if __name__=="__main__":
    main()
