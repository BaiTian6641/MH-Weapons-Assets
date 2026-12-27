#!/usr/bin/python3
"""Kurenawi Ougi, W2. Paint the approved W1, key its existing bones and print the plates."""
import argparse
import base64
import json
import math
import sys
import uuid
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "_inputs"))
import deai_mc_tex as ink
import preview_bbmodel_fast as fast
import preview_pbr as pbr

MODEL = ROOT / "Model/Mizutsune_SnS.bbmodel"
W1 = ROOT / "Model/Mizutsune_SnS_W1.bbmodel"
TEX, PRE = ROOT / "Textures", ROOT / "Preview"
N, PPU, PAD, GAP = 640, 4, 2, 2
FPS = 24
IDLE, OPEN, DANCE, WARD, SHUT = (
    "folded_slash_idle", "fan_unfold_flourish", "ceremonial_fan_dance",
    "guard_bracelet_ward", "fan_fold_sheathe")
LENGTHS = {IDLE: 96, OPEN: 56, DANCE: 144, WARD: 64, SHUT: 56}
ROSE = (0, .22, .57, .94, 1, .66, .28, 0)
CUE = 34
ZERO = (0, 0, 0)


def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "mizutsune/sns/w2/" + key))


def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def owners(bb):
    names = {g["uuid"]: g["name"] for g in bb["groups"]}
    return {c: names[g["uuid"]] for g in walk(bb["outliner"])
            for c in g["children"] if isinstance(c, str)}


def walk(nodes):
    for g in nodes:
        if isinstance(g, dict):
            yield g
            yield from walk(g["children"])


# The workshop recipes provide the pigments and contrast budgets. Use separate
# finishes for the paper, the satin border, and the twisting strands of silk.
WASHI, IVORY = "mizutsune_crimson", "mizutsune_porcelain"
FIN, SELVEDGE, SATIN = "wet_fin", "fin_border", "red_satin"
PEACH, GOLD, SILK, URUSHI = "sakura_nacre", "brass", "crimson_silk", "plum_lacquer"
PEARL_RM = ((90, 117), (11, 20))
WET_RM = ((108, 140), (0, 0))
crimson, porcelain, brass = (ink.RECIPES[k] for k in (WASHI, IVORY, GOLD))
ink.RECIPES.update({
    WASHI: ink.Recipe("30132d 451636 591a42 71204f 8f315d b45a7d d88fa6 "
                      "532041 6b2b55 884266 aa698c cc90ae", (184, 214), (0, 0),
                      crimson.limit, (2, 3, 4, 5, 6)),
    IVORY: ink.Recipe(porcelain.colors + " b7a0ba fff4dc ebd7cb c9bfda",
                      *PEARL_RM, porcelain.limit, porcelain.extra_steps + (1, 5, 3, 2)),
    PEACH: ink.Recipe("92506e ac6384 ca7d99 e797ae f9afbc ffcac9 ffe6db "
                      "bb7c9d e9a4be", *PEARL_RM, 56, (2, 4)),
    GOLD: ink.Recipe("57303b 884532 ae6336 d48d45 eeb65b ffda86 fff2c2 b76744",
                     (64, 86), (217, 234), brass.limit, (2,)),
    FIN: ink.Recipe("291932 431c40 622552 822860 a54471 ca708e e6a6b0 "
                    "443059 73476d b478a0", *WET_RM, 56, (2, 3, 5)),
    SELVEDGE: ink.Recipe("18162c 261935 391d40 4b254c 68365b 985574 ba8194 "
                         "393050 65517a", *WET_RM, 52, (3, 4)),
    SATIN: ink.Recipe(crimson.colors, *WET_RM, crimson.limit, crimson.extra_steps),
    SILK: ink.Recipe("3c1028 64132e 891535 ac1c3e cc2846 e84a59 f87e7f 772444",
                     (210, 229), (0, 0), 50, (2,)),
    URUSHI: ink.Recipe("1d142b 291834 3a1a3c 511c47 702254 9a4166 c57386 "
                       "4b304d", (98, 134), (0, 0), 46, (3,))
})


def brush(cube, side):
    """Return the real UV axes and a position in the cube's unposed bone space."""
    size = np.subtract(cube["to"], cube["from"])
    def vertex(k):
        return size * np.array([.5 if k & bit else -.5 for bit in (1, 2, 4)])
    a, d, c, _ = map(vertex, fast.FACES[side])
    du, dv = d-a, c-a
    w, h = [max(1, math.floor(PPU*np.linalg.norm(v)+.50000001)) for v in (du,dv)]
    b = ink.Brush(w, h, side, 0)
    r = fast.matrix_zyx(*cube["rotation"])
    local = a + b.u[...,None]*du + b.v[...,None]*dv
    b.xyz = np.moveaxis(local @ r.T, -1, 0)
    b.side = side
    b.front = side in ("south", "north")
    b.name = cube["name"]
    b.xyz_fan = b.xyz + (np.array(cube["origin"]) - [0,14,0])[:,None,None]
    return b


def ground(b, pigment, relief):
    b.tone[:] = np.rint(np.clip(pigment, 0, 6))
    b.height[:] = np.rint(np.clip(128 + relief, 122, 134))


def finish(b, material):
    # Keep narrow edge planes legible. If three strong strokes crowd a tiny
    # face, pull the furthest accent one step back into the body colour.
    steps = ink.RECIPES[material].steps
    ink.cluster(b.tone, b.height)
    values = steps[b.tone]
    main = np.bincount(values.ravel()).argmax()
    if np.mean(abs(values-main) <= 1) < .55:
        outside = abs(values-main) > 1
        b.tone[outside] = np.clip(values[outside], max(0, main-1), min(6, main+1))
    return b.finish(material)


def curve(x, knots):
    return np.interp(x, *zip(*knots))


# A paper pattern unrolled around the kaname. Each knot is an angular
# position, a radial distance below the hem, and a half-width of the brush.
# Long trailing strokes bridge bays. Short rose glazes sit on their shoulders.
MIST = [
    (8, [(1,12,0),(9,10,2),(15,7,3),(21,7,4),(29,10,2),(37,9,0)]),
    (9, [(5,11,0),(11,10,1),(16,8,2),(18,6,2),(22,6,1),(28,9,0)]),
    (10,[(11,9,0),(15,8,1),(17,6,1.3),(20,5,0)]),
    (9, [(8,17,0),(12,16,1),(16,16,1),(21,14,0)]),
    (8, [(23,20,0),(34,18,2),(39,15,3),(42,14,2),(46,15,2),(56,18,0)]),
    (9, [(29,19,0),(36,17,1.4),(40,14,2),(44,14,1),(48,16,0)]),
    (10,[(34,16,0),(37,15,1),(40,13,1),(43,13,0)]),
    (9, [(43,9,0),(50,7,1.2),(56,8,0)]),
    (8, [(52,13,0),(60,13,2),(67,10,4),(73,9,3),(83,12,2),(89,12,0)]),
    (9, [(56,12,0),(65,10,2),(68,8,2),(72,7,2),(76,8,1),(82,10,0)]),
    (10,[(60,11,0),(66,9,1.1),(68,7,1.2),(71,6,0)]),
    (11,[(74,13,0),(77,12,1.2),(81,12,0)]),
    (9, [(65,19,0),(71,18,1),(77,19,0)]),
    (8, [(81,21,0),(87,19,2),(94,16,4),(101,15,3),(109,17,2),(121,14,0)]),
    (9, [(85,20,0),(90,18,1.6),(94,15,2),(98,14,2),(105,16,0)]),
    (10,[(90,17,0),(93,15,1),(95,14,1.4),(100,14,0)]),
    (8, [(92,9,0),(101,7,2),(110,8,2),(116,10,1),(123,10,0)]),
    (9, [(97,8,0),(103,7,1),(107,8,2),(111,8,1),(117,10,0)]),
    (10,[(106,6,0),(110,7,1.1),(114,9,0)]),
    (9, [(103,22,0),(108,21,1),(113,19,1),(118,19,0)])
]


def paper(b, rib):
    x,y,_ = b.xyz_fan
    az = np.degrees(np.arctan2(x,y))/9
    u, v = (8-rib+az)*8, (16.28-np.hypot(x,y))*4
    # Shade the re-entrant valley, the root and the underside of the rim.
    fold = abs(az)
    valley = curve(fold, [(0,.38),(.18,0),(.31,.4),(.47,1.65),(.6,1.85)])
    dye = curve(v, [(0,-1.2),(4,.28),(10,.68),(15,.04),(21,-.35),(27,-.6),(30,-1.9)])
    sweep = curve(u, [(0,-.1),(24,.32),(42,-.5),(70,.22),(83,-.25),(103,.45),(128,-.15)])
    ground(b, 3.16+dye+sweep-valley + .29*b.light + .2*np.sign(az), 3.6-4.5*valley)
    for tone, knots in MIST:
        xx, yy, span = zip(*knots)
        inside = abs(v-np.interp(u,xx,yy)) < np.interp(u,xx,span)
        # Wet pigment goes darker as it wraps around each fold.
        b.tone[inside] = np.maximum(b.tone[inside],
            np.clip(tone - (fold[inside]>.35).astype(int), 7, 11))
    if b.front:
        # Small drifting detached petals, painted in pairs along the trailing curls.
        for cx, cy, slope in [(26,14,.5),(31,8,-.8),(45,21,-.55),(51,20,-.3),
                              (58,7,-.7),(81,16,.6),(88,8,-.3),(100,20,.65),(118,12,-.6)]:
            petal = (abs(u-cx)<1.65) & (abs(v-cy-(u-cx)*slope)<1.05)
            b.tone[petal] = 11
    return WASHI


def fins(b, rib):
    x,y,_ = b.xyz_fan
    n = b.name
    gleam = curve(rib,[(-8,-.4),(-6,.5),(-2,-.35),(2,.45),(4,-.1),(7,.6),(8,.1)])
    if n in ("fin","petal"):
        # The tips turn cool on their leading planes. The root reflects the red cord.
        vein = x-.77*(y-17.45)
        wet = curve(vein,[(-1.9,-1),(-.92,-.4),(-.42,1),(-.14,1.65),(.16,.6),(.65,-.4),(1.4,-1)])
        high = curve(y,[(16,-1.4),(17.2,-.8),(17.75,.05),(18.4,.7),(19.2,.42)])
        ground(b, 2.5+.45*b.light+wet+high+gleam, 2.6*wet+high)
        b.dab((vein<-.49)&(y>17.7), 7, 129)
        if n == "petal":
            b.dab((vein>-.37)&(vein<-.03)&(y>17.82+gleam*.5), 9, 132)
            b.dab((y>18.46)&(vein>0), 8, 130)
            return FIN
        return SELVEDGE
    if n == "hem":
        ground(b, 1.9+.45*b.light+gleam+.75*(1-b.v)+.46*x,
               2.4-8*(b.v-.42)**2)
        if b.front:
            b.dab((b.y==0)&(x>-.46)&(x<1+gleam), 7, 131)
            b.dab((b.v>.7)&(x<-.27),1,124)
        return SELVEDGE
    # Turned-over satin. A short calligraphic hook is carried by the bias seam.
    v = b.v + .23*b.u
    ground(b, 2.3+.42*b.light+gleam+.8*np.cos((v-.54)*4.7)-.47*x, 3-15*(v-.57)**2)
    if b.front:
        b.dab((v>.72)&(v<.98)&(x>-.65), 1, 125)
        b.stamp(1,1,("....rrr", "..rrr..", "rrr...."), {"r": (4,131)})
    return SATIN


def gild(b, rib):
    # Follow the brush down the long axis, turning around the base of the ribs.
    s,t = (b.u,b.v) if b.h>=b.w else (b.v,b.u)
    band = curve(t,[(0,-.8),(.18,.24),(.3,.81),(.56,.2),(.78,-.53),(.93,.25),(1,-.7)])
    ground(b, 3.62 + band + b.light - .98*(s-.5), 3.3-11*(s-.35)**2-4*(t-.37)**2)
    if b.name in ("gold_stick","rail","edge_seam","gold_ridge"):
        p = t-.016*rib+.075*(s-.5)
        b.dab((p>.18)&(p<.32), 5, 131)
        b.dab((p>.215)&(p<.295)&(s<.65), 6, 133)
        b.dab((p>.7)&(p<.81)&(s>.47), 2, 126)
        b.dab(t>.94, 2, 124)
        if b.name=="gold_ridge":
            b.dab(t<.09, 5, 132)
    elif b.w>=3 and b.h>=3:
        b.dab((b.x==0)&(b.v<.72), 5, 132)
        b.dab((b.y==0)&(b.u<.47), 6, 134)
        b.dab((b.v>.74)&(b.u>.44), 1, 124)
        b.dab((b.v>.68)&(b.u>.82), 0, 122)
    return GOLD


def bead(b, pink):
    # All four caps sample one volume. In the local bead frame, ±X points
    # along the string and -Y faces the shadow cast by the wrist lining.
    x,y,z = b.xyz
    a = math.radians(int(b.name.split("_")[1])*30)
    s = x*math.cos(a)+y*math.sin(a)
    r = -x*math.sin(a)+y*math.cos(a)
    contact = np.clip((abs(s)-.46)*1.9,0,1) + .46*np.clip(-r-.15,0,1)
    body = 3.8+.85*abs(z)+.74*y-.55*x-2.6*contact-.5*(z<-.2)
    ground(b, body, 3.2*abs(z)-2.3*contact-1.7*(x*x+y*y))
    b.dab((r<-.36)&(abs(s)>.38), 7 if pink else 8, 125)
    b.dab((abs(z)>.6)&(y<-.15)&(x>.01), 8 if pink else 11, 129)
    b.dab((abs(z)>.79)&(y>-.05)&(x<.16), 6, 132)
    b.dab((abs(z)>.79)&(y<-.16)&(x<.03), 5 if pink else 9, 131)
    return PEACH if pink else IVORY


def nacre(b, pink, rib):
    n = b.name
    if n.startswith("bead_"):
        return bead(b, pink)
    u,v = b.u,b.v
    if b.side=="north":
        u = 1-u
    if rib>0 and n!="ivory_throat":
        u = 1-u
    roll = 1.12-4.1*(u-.32)**2-1.55*(v-.36)**2
    light = .43*b.light+.3*math.cos(.4*rib)
    ground(b, 3.27+roll+light, 2.9*roll)
    if n.startswith("petal_") or n=="falling_petal":
        ground(b, 5.47-2.65*v-.64*u+.52*b.light, 3.85-7.6*v*v)
        if b.front:
            b.dab((u<.58)&(v<.39), 6, 132)
            b.dab(v>.72, 2, 126)
    elif n=="ivory_throat":
        # Front and reverse expose opposite edges in the overlapping throat.
        edge = b.u if b.front else u
        b.dab(v>.72, 2, 126)
        b.dab((v<.29)&(edge>.4)&(edge<.77), 5, 132)
        b.dab((v>.24+.013*rib)&(v<.67)&(edge>.73), 7, 125)
        b.dab((v>.57)&(v<.75)&(edge>.73), 11, 126)
    elif b.h>9 and b.w>=4:
        ridge = u-.29+.12*np.cos(5.6*v)
        b.dab((ridge<.15)&(ridge>-.15)&(v<.77), 5 if pink else 9, 131)
        b.dab((u<.24)&(v<.5)&(v>.22),6,133)
        b.dab((u>.71)&(v>.56),7,125)
        b.dab((u>.55)&(u<.8)&(v>.11)&(v<.4), 8 if pink else 10, 128)
        # Rose shadows on the feather joints, a narrow reflected lavender edge.
        b.dab((u>.8)&(v<.55), 2 if pink else 11, 126)
        b.dab((u+.68*v>1.29), 1 if pink else 8, 124)
    return PEACH if pink else IVORY


def thread(b):
    n = b.name
    u,v = b.u,b.v
    if n.startswith("braid_"):
        ground(b, .88+.35*b.light+.32*(1-v), 1.5-2*u)
    elif n in ("hank","silk_fold","tucked_silk","loose_ends") or n.startswith("flare_"):
        # Four warp threads in the main hank, continued through the flared ends.
        threads = {"hank":[2,4,3,2], "flare_1":[3,2], "flare_-1":[2,4],
                   "silk_fold":[1], "tucked_silk":[2,1,2], "loose_ends":[4,3,2]}
        lay = threads[n]
        warp = np.array(lay)[np.floor(u*len(lay)).astype(int)]
        fall = curve(v,[(0,-1.38),(.24,.12),(.51,.47),(.76,-.15),(1,-.92)])
        ground(b, warp+fall+.52*b.light, 2.35*(warp-3)+fall)
        if n=="hank":
            b.dab((b.x==1)&(v>.32)&(v<.66),5,132)
            b.dab((b.x==b.w-1)&(v<.4),1,124)
    elif n in ("wrapped_grip","cord_core"):
        ground(b, 3.1-4.6*(u-.4)**2+.6*b.light, 2-8*(u-.5)**2)
        for j,k in enumerate((2,6,9,13,17,20,24)):
            diagonal = b.y-k + (u-.5)*(3.6 if j in (1,3,5) else -3.6)
            b.dab((diagonal>=0)&(diagonal<1.27),2,125)
            b.dab((diagonal>=-1.31)&(diagonal<0)&(u<.68),4,131)
    else:
        s,t = (u,v) if b.h>b.w else (v,u)
        fold = .72-4.5*(s-.33)**2-1.4*(t-.58)**2
        ground(b, (1.9 if n.startswith("fold") else 3.04)+fold+.51*b.light, 3*fold)
        b.dab((s>.66)&(t<.39),1,125)
    return SILK


def lacquer(b, red):
    s,t = (b.u,b.v) if b.h>b.w else (b.v,b.u)
    edge = 1.36-3.6*(s-.35)**2-2.6*(t-.26)**2
    ground(b, 2.34+edge+.63*b.light, 2.8*edge)
    if b.name in ("blade_silk","point","lacquer_spine","tip_bevel","scale"):
        glint = s+.42*t
        b.dab((glint>.34)&(glint<.62)&(t<.62), 4, 131)
        b.dab((glint>.38)&(glint<.56)&(t<.42), 5, 133)
        b.dab((glint>1.07), 1, 124)
        return FIN
    if b.name in ("inner_heart","lacquer","pommel_jewel"):
        b.dab((s<.48)&(t<.52), 5, 132)
    return SATIN if red else URUSHI


def paint(cube, side, bone):
    b = brush(cube,side)
    name, swatch = b.name, cube["color"]
    rib = int(bone[-2:])-9 if bone.startswith(("fan_rib_","pleat_","kissaki_")) else 0
    if name in ("silk_1","silk_-1"):
        mat = paper(b,rib)
    elif name in ("fin","petal","hem","trailing_band"):
        mat = fins(b,rib)
    elif swatch==4:
        mat = gild(b,rib)
    elif swatch in (2,3):
        mat = nacre(b,swatch==2,rib)
    elif (bone.endswith(("_tassel","_cord","_knot","_bow")) or
          name.startswith(("thread_","braid_")) or name in ("wrapped_grip","cord_core")):
        mat = thread(b)
    else:
        mat = lacquer(b,swatch==1)
    return finish(b,mat)


def layout(bb):
    by_id = owners(bb)
    tiles, faces, uvs = {}, {}, {}
    for e in bb["elements"]:
        bone = by_id[e["uuid"]]
        for side, face in e["faces"].items():
            key = bone, e["name"], side
            tiles[key] = paint(e,side,bone)
            faces[key] = face
    # Shelves of equal height, with a two-pixel clear lane between extrusions.
    x, y, shelf = PAD, PAD, 0
    for k in sorted(tiles, key=lambda k: tiles[k].size[::-1], reverse=True):
        w, h = tiles[k].size
        if x+w+PAD>N:
            x, y, shelf = PAD, y+shelf+2*PAD+GAP, 0
        assert y+h+PAD<=N, (k,y+h+PAD)
        uvs[k] = [x,y,x+w,y+h]
        faces[k].update(uv=uvs[k], texture=0)
        x += w+2*PAD+GAP
        shelf = max(shelf,h)
    return tiles,uvs


def shimmer(key):
    bone,name,side = key
    return side in ("north","south") and (
        (bone=="kaname" and name in ("lacquer","pin_pearl")) or
        (bone=="sakura_medallion" and name in ("dewdrop","pollen","petal_1","petal_2",
                                                 "petal_3","petal_4","petal_5")))


def maps_from_disk():
    return {k: np.array(Image.open(TEX/(k+".png"))) for k in ink.CHANNELS+("mer","emissive_anim")}


def textures(tiles, uvs):
    clear = dict(albedo=(39,24,44,255), normal=(128,128,255), roughness=202,
                 metallic=0, height=128, emissive=(0,0,0))
    maps = {k:np.full((N,N)+np.shape(v),v,dtype=np.uint8) for k,v in clear.items()}
    peak = np.zeros_like(maps["emissive"])
    permitted = np.zeros((N,N),bool)
    for k,(x,y,r,d) in uvs.items():
        for c,a in tiles[k].maps.items():
            pads = [(PAD,PAD)]*2 + [(0,0)]*(a.ndim-2)
            maps[c][y-PAD:d+PAD,x-PAD:r+PAD] = np.pad(a,pads,mode="edge")
        if shimmer(k):
            # The strip is additive light only. Keep even the unused border black.
            permitted[y:d,x:r] = True
            col = (91,60,49) if k[1] in ("lacquer","pollen") else (108,69,82)
            if k[1].startswith("petal"):
                col = (65,34,47)
            peak[y:d,x:r] = col
    maps["mer"] = np.dstack([maps["metallic"],maps["emissive"].max(2),maps["roughness"]])
    maps["emissive_anim"] = np.vstack([np.rint(peak*a).astype(np.uint8) for a in ROSE])
    for k,v in maps.items():
        ink.save_channel(TEX/(k+".png"),"emissive" if k=="emissive_anim" else k,v)

    disk = maps_from_disk()
    report = ink.audit_deai_textures(tiles,uvs=uvs,atlas={k:disk[k] for k in ink.CHANNELS})
    assert np.array_equal(disk["mer"],np.dstack([disk["metallic"],disk["emissive"].max(2),disk["roughness"]]))
    frames = disk["emissive_anim"].reshape(len(ROSE),N,N,3)
    leaks = np.count_nonzero(disk["emissive"]) + np.count_nonzero(frames[:,~permitted])
    assert not leaks and not frames[[0,-1]].any() and frames[4].any()
    for k in ("mer","emissive_anim"):
        assert ink.pixel_defects(disk[k], k)==(0,0)
    quiet, total = 0,0
    for key,t in tiles.items():
        codes = ink._rgb_key(t.maps["albedo"])
        recipe = ink.RECIPES[t.material]
        ramp = recipe.steps[(codes[...,None]==ink._rgb_key(recipe.palette)).argmax(2)]
        q = np.count_nonzero(abs(ramp-np.bincount(ramp.ravel()).argmax())<=1)
        assert q>=.55*ramp.size, (key,q/ramp.size)
        quiet += q
        total += ramp.size
    report.update(px_per_bb=PPU, pad_px=PAD, gutter_px=GAP,
                  quiet_pct=round(100*quiet/total,4),
                  min_face_quiet_pct=min(m["min_face_quiet_pct"] for m in report["materials"].values()),
                  emission_leaks=int(leaks), static_emissive_pixels=int(disk["emissive"].any(2).sum()),
                  peak_emissive_pixels=int(frames[4].any(2).sum()),
                  flipbook_frames=len(ROSE), flipbook_active_frames=[CUE+1,CUE+len(ROSE)-2],
                  sampled_pleats=len({k[0] for k,t in tiles.items() if t.material==WASHI}))
    return disk,report


def embed(bb):
    group = uid("nacre")
    bb.update(name="Kurenawi Ougi • Mizutsune SnS", model_identifier="mizutsune_sns",
              resolution=dict(width=N,height=N), textures=[],
              texture_groups=[dict(name="Washi & nacre",uuid=group,is_material=True,material_config={})])
    for k, channel in (("albedo","color"),("normal","normal"),("height","height"),("mer","mer")):
        source = base64.b64encode((TEX/(k+".png")).read_bytes()).decode()
        bb["textures"].append(dict(name=k+".png",id=str(len(bb["textures"])),uuid=uid(k),
                                   group=group,pbr_channel=channel,width=N,height=N,
                                   uv_width=N,uv_height=N,path="",visible=True,internal=True,
                                   render_mode="default",file_format="png",
                                   source="data:image/png;base64,"+source))


# Choreography. Each line gives frame, closure, fan roll/yaw/pitch, hand XYZ,
# then wrist roll/yaw/pitch and XYZ. Both roots keep their original W1 pivots.
FOLDED = (1,60,6,1, 0,0,0, -11,27,11, -1.8,-1.8,3.6)
UNFOLDED = (0,)*13
SCORES = {
    IDLE: [(0,*FOLDED),
           (21,1,58,8,2, .18,.38,-.14, -13,24,10, -1.5,-1.55,3.36),
           (46,1,59.3,4.5,-1, .32,.14,.23, -9,25,8, -1.42,-1.3,3.56),
           (73,1,61.6,4,.2, -.16,-.27,.16, -8,29,12, -1.97,-1.99,3.88),
           (96,*FOLDED)],
    OPEN: [(0,*FOLDED),
           (7,1,66,12,4, -1,-.72,.38, -18,29,13, -2.3,-2,3.28),
           (16,.82,51,18,6, .45,.78,1.2, -12,17,7, -1.7,-1.48,2.5),
           (25,.37,23,12,3, 1.32,1.38,1.5, -1,6,-3, -.45,.32,1.3),
           (36,0,-5,-6,-4, .66,.78,.32, 7,-5,0, .35,.45,.45),
           (46,0,.7,-2,-.3, .01,.13,-.1, 1,1,2, -.12,-.06,0),
           (56,*UNFOLDED)],
    DANCE: [(0,*UNFOLDED),
            (17,0,-12,18,6, 1.65,1.28,-1, -8,11,-5, 1.35,-.7,.9),
            (34,.18,-36,42,13, 2.4,3.45,1.4, -25,30,14, 3.5,2.68,3.7),
            (52,.11,-19,22,7, 1.22,4.16,2.3, -7,22,7, 1.7,4.2,2.1),
            (72,0,12,-12,-5, -1.24,2.61,.4, 18,-8,-8, -.8,1.8,2.6),
            (91,.28,38,-42,12, -.2,1.32,-.84, 28,-28,6, -2.75,.22,4.4),
            (111,.16,19,-25,3, -.5,-.56,-1.34, 7,4,11, -.37,-1.4,2.4),
            (130,0,-6,8,-5, .51,-.26,.28, -6,8,0, .33,-.38,.32),
            (144,*UNFOLDED)],
    WARD: [(0,*UNFOLDED),
           (9,.04,6,11,6, 1.4,.62,-.28, -20,27,12, -1.4,-1.28,-.4),
           (21,.25,-19,29,11, 3.68,1.12,-2.3, 12,-14,-11, 6.5,6.2,8.5),
           (28,.24,-22,33,8, 4.08,.68,-2.74, 17,-21,-6, 7,6.55,9.2),
           (38,.18,-17,22,3, 3.35,.28,-1.8, 13,-11,2, 5.9,5.72,8.2),
           (52,0,2,-5,-1, .68,-.25,.2, -5,8,9, -.1,.28,1.25),
           (64,*UNFOLDED)],
    SHUT: [(0,*UNFOLDED),
           (9,0,-8,-12,2, 1.4,1.46,-.65, 9,-6,4, .45,.7,.55),
           (20,.28,13,12,7, 1.26,2.41,.4, 3,6,-6, -.7,-.3,1.7),
           (29,.76,43,26,9, .08,1.65,1.18, -7,22,2, -1.7,-1,3),
           (39,1,64,13,4, -.46,-.47,.4, -15,31,13, -2.06,-2,3.82),
           (48,1,59,4,0, .08,.04,-.12, -10,28,12, -1.84,-1.82,3.62),
           (56,*FOLDED)]
}


def phrasing(score):
    """Cubic interpolation with a zero velocity at every change of direction."""
    keys = np.array(score,float)
    t,p = keys[:,0],keys[:,1:]
    slopes = np.diff(p,axis=0)/np.diff(t)[:,None]
    a,b = slopes[:-1],slopes[1:]
    tangent = np.zeros_like(p)
    np.divide(2*a*b,a+b,out=tangent[1:-1],where=a*b>0)
    for k in range(len(t)-1):
        dt = int(t[k+1]-t[k])
        for j in range(dt):
            f = j/dt
            blend = f*f*(3-2*f)
            yield (p[k]*(1-blend)+p[k+1]*blend +
                   dt*f*(1-f)*((1-f)*tangent[k]-f*tangent[k+1]))
    yield p[-1]


def body(line):
    shut, roll,yaw,pitch, x,y,z, turn,bank,lift, u,v,w = line
    tracks = {("fan_root","rotation"):(pitch,yaw,roll), ("fan_root","position"):(x,y,z),
              ("bracelet_root","rotation"):(lift,bank,turn), ("bracelet_root","position"):(u,v,w)}
    for i in range(-8,9):
        num = f"{i+9:02d}"
        s = i/8
        # The guard draws the paper out from the centre, two folds at a time.
        # Round the hand-off between ribs over one bay on either side.
        travel = (1-shut)*8
        catch = max(0,1-abs(travel-abs(i)))
        stop = min(abs(i),travel) - (.25*catch**2 if 0<abs(i)<8 else 0)
        arc = math.copysign(9*stop,i)
        # Nest the unused leaves under each guard, then distribute their
        # thickness along the pin as the folds come off the stack.
        bundle = min(1,travel/1.4)
        bundle = bundle*bundle*(3-2*bundle)
        depth = .064*s + shut*((1-bundle)*(.275*s+.248*s**9)
                       + bundle*(.021*s+.502*arc/max(9*travel,1)))
        tracks["fan_rib_"+num,"rotation"] = (0,0,arc-9*i)
        tracks["fan_rib_"+num,"position"] = (0,0,depth)
        tracks["pleat_"+num,"rotation"] = (0,0,-7.5*shut)
        tracks["kissaki_"+num,"rotation"] = (0,18*math.sin(math.pi*shut),-7.5*shut)
        tracks["kissaki_"+num,"position"] = (0,-(.65+.24*s)*shut,.076*s-depth)
    tracks["blade_point","rotation"] = (0,0,-9.5*shut)
    tracks["blade_point","position"] = (.05*shut,2.5*shut,.58*shut)
    return tracks


def suspension(pose, groups, chain):
    """World pivot of the cord eye and the local axes before cord swing."""
    rot, offset = np.eye(3),np.zeros(3)
    for name in chain:
        g = groups[name]
        origin = np.array(g["origin"])
        hinge = offset+rot@(origin+pose.get((name,"position"),ZERO))
        rot = rot@fast.matrix_zyx(*g["rotation"])@fast.matrix_zyx(*pose.get((name,"rotation"),ZERO))
        offset = hinge-rot@origin
    return hinge,rot


def hang(poses, groups, prefix, chain):
    # A damped pendulum driven by the moving anchor. Resolve two horizontal
    # components of acceleration. Silk follows the weighted knot with a delay.
    samples = [suspension(p,groups,chain) for p in poses]
    anchor = np.array([s[0] for s in samples])
    acc = np.gradient(np.gradient(anchor,axis=0),axis=0)*FPS**2
    length = 3.85 if prefix=="fan" else 3.04
    theta, speed = np.zeros(2),np.zeros(2)
    knot, skirt = np.zeros(2),np.zeros(2)
    dt = 1/(FPS*8)
    for j,(p,(_,axes)) in enumerate(zip(poses,samples)):
        # Gravity is 9.81 m/s² at 16 BB per metre. Keep the brush weighted
        # through the arrest of the guard and the upward sweep of the dance.
        if j:
            for sub in range(8):
                a = acc[j-1]+(acc[j]-acc[j-1])*(sub+.5)/8
                drive = 115*np.tanh(a[[0,2]]/115)
                gravity = 156.96 + 67*math.tanh(a[1]/67)
                speed -= dt*((gravity*np.sin(theta)+drive*np.cos(theta))/length+6.4*speed)
                theta += dt*speed
                knot += dt*16*(theta-knot)
                skirt += dt*11*(knot-skirt)
        settle = min(1,j/6,(len(poses)-1-j)/11)
        ease = settle**2*(3-2*settle)
        for bone,tilt in (("cord",theta),("knot",knot),("tassel",skirt)):
            tx,tz = .58*np.tanh(tilt/.58)*ease
            direction = np.array([math.tan(tx),-1,math.tan(tz)])
            dx,dy,dz = axes.T@(direction/np.linalg.norm(direction))
            angles = (math.degrees(-math.asin(dz)),0,math.degrees(math.atan2(dx,-dy)))
            p[prefix+"_"+bone,"rotation"] = angles
            axes = axes@fast.matrix_zyx(*angles)


def clip(name, groups):
    poses = [body(line) for line in phrasing(SCORES[name])]
    hang(poses,groups,"fan",["fan_root","fan_rib_17","pleat_17","fan_cord"])
    hang(poses,groups,"bracelet",["bracelet_root","bracelet_bow","bracelet_cord"])
    animators = {}
    for bone,channel in poses[0]:
        values = [tuple(round(float(x),8) or 0 for x in p[bone,channel]) for p in poses]
        if not any(v!=ZERO for v in values) and not bone.startswith("fan_rib_"):
            continue
        tr = animators.setdefault(groups[bone]["uuid"],dict(name=bone,type="bone",keyframes=[]))
        for j,xyz in enumerate(values):
            # A constant plateau only needs its two ends.
            if 0<j<len(values)-1 and values[j-1]==xyz==values[j+1]:
                continue
            tr["keyframes"].append(dict(uuid=uid(f"{name}/{bone}/{channel}/{j}"),
                                         channel=channel,time=j/FPS,interpolation="linear",
                                         data_points=[dict(zip("xyz",map(str,xyz)))]))
    markers = []
    if name==OPEN:
        markers = [dict(name=label,time=(CUE+j)/FPS,color=1)
                   for j,label in [(0,"Sakura in"),(4,"Pearl peak"),(7,"Sakura out")]]
    return dict(name=name,uuid=uid(name),snapping=FPS,override=False,length=LENGTHS[name]/FPS,
                loop="loop" if name in (IDLE,DANCE) else "hold",animators=animators,markers=markers)


def check_playback(scene):
    # Read the saved tracks, including channels omitted because they are zero.
    folded = [(IDLE,0),(IDLE,96),(OPEN,0),(SHUT,56)]
    opened = [(OPEN,56),(DANCE,0),(DANCE,144),(WARD,0),(WARD,64),(SHUT,0)]
    corner_gap, track_gap = 0.,0.
    for family in (folded,opened):
        points,channels = [],[]
        for name,f in family:
            tracks = scene.clips[name]
            points.append(scene.collect_quads(name,f/FPS)[1])
            channels.append([fast.eval_channel(tracks.get(g["name"],{}).get(ch),f/FPS,ZERO)
                             for g in scene.groups.values() for ch in ("rotation","position")])
        corner_gap = max(corner_gap,float(np.max(np.ptp(points,axis=0))))
        track_gap = max(track_gap,float(np.max(np.ptp(channels,axis=0))))
    assert corner_gap==track_gap==0
    rib_rest = np.arange(-72,73,9)
    angles = {}
    for name,tracks in scene.clips.items():
        assert all(set(channel)<= {"rotation","position"} for channel in tracks.values())
        ribs = [tracks[f"fan_rib_{i:02d}"] for i in range(1,18)]
        spread = []
        for j in range(2*LENGTHS[name]+1):
            t = j/(FPS*2)
            angle = rib_rest + [fast.eval_channel(r.get("rotation"),t,ZERO)[2] for r in ribs]
            z = [fast.eval_channel(r["position"],t,ZERO)[2] for r in ribs]
            assert np.min(np.diff(angle))>=-1e-7 and np.min(np.diff(z))>0
            spread.append(float(np.ptp(angle)))
        angles[name] = [min(spread),max(spread)]
        if name in (OPEN,SHUT):
            assert angles[name]==[0,144] and np.min(np.diff(spread)*(1 if name==OPEN else -1))>=-1e-7
    return dict(fps=FPS,frames=LENGTHS,scale_tracks=0,max_join_bb=corner_gap,
                max_loop_channel_error=track_gap,rib_spread_deg=angles,
                angular_order_reversals=0,depth_order_reversals=0)


def export():
    bb = json.loads(W1.read_text(encoding="utf-8"))
    groups = {g["name"]:g for g in bb["groups"]}
    tiles,uvs = layout(bb)
    maps,report = textures(tiles,uvs)
    embed(bb)
    bb["animations"] = [clip(name,groups) for name in LENGTHS]
    MODEL.write_text(json.dumps(bb,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    scene = fast.BBScene(MODEL)
    assert np.array_equal(scene.textures[0]["arr"],maps["albedo"])
    report.update(cubes=len(scene.elements),bones=len(scene.groups),
                  meshes=len(bb["elements"])-len(scene.elements),animation=check_playback(scene))
    write_json(PRE/"deai_metrics.json",report)
    print(json.dumps({k:v for k,v in report.items() if k!="materials"},indent=2))


# Studio plates. Read the delivered UVs, animation tracks and maps back from disk.
PAPER, WHITE, AMBER, LILAC = "#211f30", "#fff2e4", "#edbd78", "#c6bed4"


def font(size, face="sans"):
    mac = Path("/System/Library/Fonts")
    if face=="serif":
        choices = [(mac/"Supplemental/Baskerville.ttc",0),("DejaVuSerif.ttf",0)]
    else:
        choices = [(mac/"Avenir Next.ttc",2 if face=="bold" else 5),("DejaVuSans.ttf",0)]
    for path,index in choices:
        try:
            return ImageFont.truetype(str(path),size,index=index)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def page(size, title):
    w,h = size
    sheet = Image.new("RGB",size,PAPER)
    draw = ImageDraw.Draw(sheet)
    draw.text((51,83),"Kurenawi Ougi",fill=WHITE,font=font(83,"serif"),anchor="lm")
    draw.text((w-50,90),title,fill=AMBER,font=font(30,"bold"),anchor="rm")
    draw.line((52,158,w-52,158),fill="#71617a",width=2)
    return sheet,draw


def sample(scene,name,frame,part=None):
    roots = scene.bb["outliner"]
    if part:
        scene.bb["outliner"] = [r for r in roots if scene.groups[r["uuid"]]["name"]==part]
    try:
        return scene.collect_quads(name,frame/FPS)
    finally:
        scene.bb["outliner"] = roots


def active_maps(maps, name, frame):
    if name==OPEN and CUE<=frame<CUE+len(ROSE):
        start = N*(frame-CUE)
        return dict(maps,emissive=maps["emissive_anim"][start:start+N])
    return maps


def studio(quads, direction, size, maps, margin=1.11, hero=False, camera=None):
    """GGX under the supplied key and rim. A seamless backdrop receives a soft shadow."""
    w,h = size
    view = camera if camera is not None else pbr.camera(direction,quads,w,h,margin)
    mask,data = pbr.raster(quads,view,w,h)
    y,x = np.ogrid[:h,:w]
    u,v = x.astype(np.float32)/w, y.astype(np.float32)/h
    halo = np.exp(-4.6*((u-.48)**2+(v-.37)**2))
    bounce = np.exp(-10*((u-.81)**2+(v-.71)**2))
    if hero:
        bg = [18,18,33]+halo[...,None]*np.float32([62,63,82])+bounce[...,None]*np.float32([31,16,20])
        shadow = Image.fromarray(mask.astype(np.uint8)*255)
        shadow = shadow.filter(ImageFilter.GaussianBlur(w*.024))
        cast = Image.new("L",size)
        cast.paste(shadow,(int(.022*w),int(.032*h)))
        bg *= 1-.45*np.asarray(cast)[...,None]/255
    else:
        bg = [48,46,66]+halo[...,None]*np.float32([30,28,39])
    pixels = np.rint(bg).astype(np.uint8)
    # Keep memory bounded on the larger plates. The diorama point light
    # is parked at infinity so the pair receives only the studio rig.
    rows,cols = np.where(mask)
    for start in range(0,len(data),320000):
        sl = slice(start,start+320000)
        color,_ = pbr.shade(quads,data[sl],view[0][:,2],maps,np.array([0.,1e6,0.]))
        color *= .97
        knee = np.maximum(color-.63,0)
        color = np.minimum(.63,color)+.37*knee/(knee+.37)
        srgb = np.where(color<=.0031308,color*12.92,1.055*color**(1/2.4)-.055)
        pixels[rows[sl],cols[sl]] = np.rint(255*srgb).astype(np.uint8)
    return Image.fromarray(pixels)


def hero_plate(scene, maps):
    # The two hands are independent. Seat the wrist just below the rising
    # guard on the studio plate, retaining the same BB scale and projection.
    fan,_ = sample(scene,DANCE,72,"fan_root")
    wrist,_ = sample(scene,DANCE,72,"bracelet_root")
    pin = np.array([-19.5,10.65,0])+fast.eval_channel(
        scene.clips[DANCE]["bracelet_root"]["position"],72/FPS,ZERO)
    turn = fast.matrix_zyx(5,0,-9)
    wrist = [((p-pin)@turn.T+[11.7,13.3,1],uv,idx) for p,uv,idx in wrist]
    im = studio(fan+wrist,[.27,.24,1],(2048,1952),maps,1.125,True)
    im.save(PRE/"pbr_hero.png")


def flat(scene,geom,view,size,fixed=None,gain=1.19,margin=1.09):
    opts = dict(view=view,ortho=True,res=size,margin=margin)
    im = fast.rasterize_scene(scene,*geom,opts,bg_rgb=(0,0,0),fixed_pts=fixed)
    lut = [min(255,round(k*gain)) for k in range(1,256)]
    return im.point([item for c in (83,83,105) for item in [c]+lut])


def showcase(scene,maps):
    sheet,draw = page((3060,2120),"27     /     MIZUTSUNE     •     SWORD & SHIELD")
    def panel(i,label,box,name,f,part,view):
        x,y,w,h = box
        geom = sample(scene,name,f,part)
        if i<=3:
            tile = studio(geom[0],view,(w,h),active_maps(maps,name,f),1.095)
        else:
            tile = flat(scene,geom,view,(w,h),gain=1.61 if view=="north" else 1.19)
        sheet.paste(tile,(x,y))
        draw.text((x+4,y+h+39),f"{i:02}",fill=AMBER,font=font(26,"bold"),anchor="lm")
        draw.text((x+61,y+h+39),label,fill=WHITE,font=font(29),anchor="lm")
    panel(1,"Open fan   /   144°",(50,191,1230,936),OPEN,38,"fan_root",[.34,.19,1])
    panel(2,"Folded blade   /   Slash stance",(1300,191,1080,936),IDLE,0,None,[.16,.21,1])
    panel(3,"Prayer beads   /   Crest",(2400,191,610,936),OPEN,38,"bracelet_root",[.42,.18,1])
    panel(4,"Front   /   +Z",(50,1222,1040,795),DANCE,0,"fan_root","south")
    panel(5,"Reverse   /   −Z",(1110,1222,1040,795),DANCE,0,"fan_root","north")
    panel(6,"Edge",(2170,1222,235,795),DANCE,0,"fan_root","east")
    panel(7,"Open cuff   /   −Z",(2425,1222,585,795),DANCE,0,"bracelet_root","north")
    sheet.save(PRE/"showcase_sheet.png")


def motion_sheet(scene):
    # Within each row all frames share a camera and pixel scale.
    rows = [
        (IDLE,"Folded slash idle",[0,21,46,73,96]),
        (OPEN,"Unfold flourish",[0,16,22,28,38]),
        (DANCE,"Ceremonial dance",[17,34,52,72,91]),
        (WARD,"Bracelet ward",[0,9,21,28,52]),
        (SHUT,"Fold and sheathe",[9,19,25,31,47])]
    sheet,draw = page((2960,2500),"MOTION STUDIES     /     24 FPS")
    for row,(clip_name,title,times) in enumerate(rows):
        top = 191+row*455
        draw.text((54,top+16),f"0{row+1}",font=font(26,"bold"),fill=AMBER,anchor="lm")
        draw.text((115,top+16),title,font=font(31),fill=WHITE,anchor="lm")
        frames = [sample(scene,clip_name,f) for f in times]
        fixed = np.vstack([pts for q,pts in frames])
        for i,(num,geom) in enumerate(zip(times,frames)):
            x = 50+575*i
            image = flat(scene,geom,[.14,.13,1],(560,370),fixed,1.22,1.06)
            sheet.paste(image,(x,top+49))
            draw.text((x+538,top+383),f"F{num:02}",font=font(23,"bold"),fill=WHITE,anchor="rm")
    sheet.save(PRE/"morph_strip.png")


def channel_sheet(scene,maps):
    # Nearest UV lookups with no illumination, including a black rest emission
    # atlas and the two small surfaces that can catch the flourish.
    sheet,draw = page((3050,2240),"MATERIAL STUDIES     /     4 PX PER BB")
    quads,_ = sample(scene,OPEN,38)
    w,h = 970,655
    view = pbr.camera([.13,.08,1],quads,w,h,1.09)
    mask,data = pbr.raster(quads,view,w,h)
    x,y = data[:,3:5].astype(int).T
    cluster = active_maps(maps,OPEN,38)
    entries = [("albedo","Base colour","sRGB"),("normal","Normal","OpenGL  +Y"),
               ("height","Height","relief × 10"),("roughness","Roughness","linear"),
               ("metallic","Metallic","linear"),("emissive","Emission","flourish   /   F38")]
    for i,(channel,title,note) in enumerate(entries):
        px,py = 50+(i%3)*990,192+(i//3)*748
        im = np.full((h,w,3),[67,65,88],np.uint8)
        a = cluster[channel][y,x].astype(float)
        if channel=="height":
            a = 128+(a-128)*10
        if a.ndim==1:
            a = np.repeat(a[:,None],3,axis=1)
        im[mask] = np.clip(a[:,:3],0,255).astype(np.uint8)
        sheet.paste(Image.fromarray(im),(px,py))
        draw.text((px+5,py+h+38),title,fill=WHITE,font=font(32),anchor="lm")
        draw.text((px+w-5,py+h+38),note,fill=LILAC,font=font(26),anchor="rm")
        sx = 50+i*495
        raw = Image.fromarray(maps[channel]).convert("RGB")
        sheet.paste(raw.resize((476,476),Image.Resampling.NEAREST),(sx,1690))
        draw.text((sx+3,2199),channel+".png",fill=AMBER,font=font(25,"bold"),anchor="lm")
    sheet.save(PRE/"pbr_channels_sheet.png")


def preview():
    scene,maps = fast.BBScene(MODEL),maps_from_disk()
    hero_plate(scene,maps)
    showcase(scene,maps)
    motion_sheet(scene)
    channel_sheet(scene,maps)


MOVIE = (864,648)
EYE = [.14,.12,1]


def render_sequence(job):
    name,begin,end,camera = job
    scene,maps = fast.BBScene(MODEL),maps_from_disk()
    return [studio(sample(scene,name,f)[0],EYE,MOVIE,active_maps(maps,name,f),camera=camera)
            for f in range(begin,end)]


def playblast():
    """Optional silent proof with clip-synchronous emission and a locked lens."""
    from concurrent.futures import ProcessPoolExecutor
    scene = fast.BBScene(MODEL)
    bounds = [(sample(scene,n,i)[1],None,None) for n,count in LENGTHS.items()
              for i in range(0,count,4)]
    view = pbr.camera(EYE,bounds,*MOVIE,1.09)
    jobs = [(n,i,min(i+12,count),view) for n,count in LENGTHS.items() for i in range(0,count,12)]
    with ProcessPoolExecutor(max_workers=3) as pool:
        frames = []
        for batch in pool.map(render_sequence,jobs):
            frames.extend(batch)
            print("Playback",len(frames),"/",sum(LENGTHS.values()),flush=True)
    # Distribute fractional milliseconds over the frames without clock drift.
    duration = np.diff(np.rint(1000*np.arange(len(frames)+1)/FPS)).astype(int).tolist()
    frames[0].save(PRE/"ceremony.webp",save_all=True,append_images=frames[1:],
                   duration=duration,loop=0,lossless=True,method=3)



def documentation():
    stats = json.loads((PRE/"deai_metrics.json").read_text(encoding="utf-8"))
    manifest = dict(
        id="27", folder="27_Mizutsune_SnS", name_en="Kurenawi Ougi (Mizutsune SnS)",
        name_zh="泡狐龙片手剑", monster="Mizutsune", weapon_class="Sword & Shield",
        family="Wave_B_Legends", version="v3", status="completed",
        w1_blind_audit_score=9.7, blind_audit_score=None,
        cubes=stats["cubes"], bones=stats["bones"], meshes=stats["meshes"],
        bbmodel=MODEL.relative_to(ROOT).as_posix(), primary_element="water",
        variant_elements=[], variant_bbmodels=[], animations=list(LENGTHS),
        fps=FPS, animation_frames=LENGTHS, resolution=dict(width=N,height=N),
        texture_channels=list(ink.CHANNELS), packed_texture="Textures/mer.png",
        flipbook=dict(path="Textures/emissive_anim.png",frames=len(ROSE),fps=FPS,
                      clip=OPEN,start_frame=CUE,peak_frame=CUE+4,end_frame=CUE+len(ROSE)-1,
                      loop=False,layout="vertical",mode="additive",outside_cue="black",
                      targets=["kaname","sakura_medallion"]),
        audit="Preview/deai_metrics.json", live_blockbench_validated=False,
        source="Source/build_mizutsune_sns_v3.py",
        previews=["Preview/"+s for s in ("pbr_hero.png","showcase_sheet.png","morph_strip.png",
                                         "pbr_channels_sheet.png","ceremony.webp")])
    write_json(ROOT/"weapon.json",manifest)

    def span(channel,*materials):
        values = [stats["materials"][k][channel] for k in materials]
        low,high = min(v[0] for v in values),max(v[1] for v in values)
        return f"{low/255:.3f}–{high/255:.3f}" if low!=high else f"{low/255:.3f}"

    finishes = [("Mulberry washi",WASHI), ("Satin fins and hem",FIN,SELVEDGE,SATIN),
                ("Ivory and sakura pearl",IVORY,PEACH), ("Imperial gold",GOLD),
                ("Woven crimson silk",SILK), ("Plum lacquer",URUSHI)]
    table = "\n".join(f"| {label} | {span('metallic',*ids)} | {span('roughness',*ids)} |"
                      for label,*ids in finishes)
    readme = f"""# 27 · Kurenawi Ougi / 泡狐龙片手剑

Mizutsune · Sword & Shield · W2 · Blockbench 5 Free

[Open the model](Model/Mizutsune_SnS.bbmodel) · [Watch the sequence](Preview/ceremony.webp) · [Showcase](Preview/showcase_sheet.png) · [Motion strip](Preview/morph_strip.png) · [PBR channels](Preview/pbr_channels_sheet.png) · [Audit](Preview/deai_metrics.json)

![The open mulberry fan with a pearl prayer bracelet](Preview/pbr_hero.png)

## Playback

Edit mode shows the open fan. In Animate, play these clips in order at 24 fps. The idle and dance loop. Each of the other clips holds its final pose.

| Clip | Frames | Action |
|---|---|---|
| `folded_slash_idle` | 0–96 | Hold the curved blade on a slow breath. |
| `fan_unfold_flourish` | 0–56 | Draw back, open from the center to 144° at F36 and settle. |
| `ceremonial_fan_dance` | 0–144 | Lead with the wrist through two sweeps and return to full spread. |
| `guard_bracelet_ward` | 0–64 | Lift the bracelet forward, brace at F21–28 and recover. |
| `fan_fold_sheathe` | 0–56 | Gather the pleats to 0° at F39 and return to the idle grip. |

Each cord follows its attachment point. The knot and skirt trail the cord under gravity. The joint angles are baked at 24 fps. No simulation or scale tracks are needed for playback.

The [W1 project](Model/Mizutsune_SnS_W1.bbmodel) and [silhouette](Preview/w1_silhouette_sheet.png) received 9.7/10. The final rig retains all {stats['cubes']} cubes, {stats['bones']} bones, pivots and parent links. The 17 ribs open in order from center to edge. The ivory roots and scallops meet in overlapping layers, and the covered leaves nest inside the folded blade. The audit checks rib order and joins. It does not certify physical separation of those overlapping solids. The hero shows dance frame 72 with the bracelet repositioned as a separate prop at the same scale.

## Finish

The cloud washes follow the arc in [the open-fan reference](_inputs/refs/01_fan_open.png). Each pleat carries its own valley shadow. A cool reflected edge runs across the wet fin tips. The eleven beads share lavender contact shadows along the string. The [blade reference](_inputs/refs/02_blade_and_bracelet.png) guides the hanging direction of the tassels.

| Surface | Metallic | Roughness |
|---|---:|---:|
{table}

[Albedo](Textures/albedo.png) and [emission](Textures/emissive.png) are sRGB. The [OpenGL +Y normals](Textures/normal.png) come from the [height map](Textures/height.png) inside each face. [MER](Textures/mer.png) packs [metallic](Textures/metallic.png), emission intensity and [roughness](Textures/roughness.png) into R, G and B. The model embeds base colour, normals, height and MER.

### One-shot shimmer

The embedded material and the static emission map stay dark. The [eight-frame RGB strip](Textures/emissive_anim.png) is a separate additive cue. The Blockbench timeline marks its start, peak and end. The [animated preview](Preview/ceremony.webp) applies it in sync. Native material playback stays unlit by emission throughout.

For a runtime material, sample tile `frame − 34` from top to bottom on frames 34–41 of `fan_unfold_flourish` only. Each tile uses the same {N} × {N} UV space. Use black at every other time. The ends are black and the peak at F38 covers {stats['peak_emissive_pixels']} texels on the diamond pin and sakura crest. [weapon.json](weapon.json) records the timing.

## Verification and rebuild

The saved project and PNGs were checked with the supplied Python tools. The {stats['faces']:,} face islands use {PPU} px/BB with {PAD} px of edge extension and a further {GAP} px of clearance. The minimum UV determinant is {stats['min_uv_det']}. The audit found {stats['uv_overlaps']} overlaps, {stats['checkers']} checkerboards, {stats['orphans']} in-face orphan pixels and {stats['emission_leaks']} emission leaks. The quiet zone covers {stats['quiet_pct']:.2f}% overall and at least {stats['min_face_quiet_pct']:.2f}% on every face. Maximum corner displacement at clip joins is {stats['animation']['max_join_bb']} BB. Loop channel error is {stats['animation']['max_loop_channel_error']}. Live editor playback and W2 art review remain unverified.

Run `/usr/bin/python3 -B Source/build_mizutsune_sns_v3.py` from this directory with NumPy and Pillow. The [builder](Source/build_mizutsune_sns_v3.py) reads W1 and uses `_inputs/deai_mc_tex.py`, `_inputs/preview_pbr.py` and `_inputs/preview_bbmodel_fast.py`. Add `--motion` to regenerate the animated WebP with a WebP-enabled Pillow build. Use `--preview` to refresh just the four PNG plates from an existing export.
"""
    (ROOT/"README.md").write_text(readme,encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview",action="store_true",help="Reuse the exported model and maps")
    parser.add_argument("--motion",action="store_true",help="Also render the silent 24 fps WebP")
    args = parser.parse_args()
    for path in (PRE,TEX):
        path.mkdir(exist_ok=True)
    if not args.preview:
        export()
        documentation()
    preview()
    if args.motion:
        playblast()


if __name__=="__main__":
    main()

