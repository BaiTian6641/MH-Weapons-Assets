#!/usr/bin/python3
"""Precipice Mateptro. Build the final model from the approved W1 file, then proof the export."""
import base64
import hashlib
import io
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
import deai_mc_tex as tex
import preview_bbmodel_fast as bb
import preview_pbr as studio

BASE = ROOT / "Model/JinDahaad_SnS_W1.bbmodel"
MODEL = ROOT / "Model/JinDahaad_SnS.bbmodel"
OUT = ROOT / "Preview"
TEX = ROOT / "Textures"
SIZE, PAD, PPU, FPS = 704, 2, 4, 24
CAST, EDGE, SAGE, UMBER, HIDE = ("jindahaad_bronze_fin", "tarnished_gold",
                                "jindahaad_verdigris", "espresso_iron", "charred_leather")
# Local color ramps. All scalar bounds round *inwards* to the requested 8-bit interval.
tex.RECIPES.update({
    CAST: tex.Recipe("442d20 5a3424 81482d a6643c c58753 deab71 eabe83", (67,96), (210,234), 58),
    EDGE: tex.Recipe("65472e 784627 985f37 bc814b d39d60 e7b879 f3d39a", (67,96), (210,234), 55),
    SAGE: tex.Recipe("2a413a 2d4c47 426959 588875 71a18b 90b09a a3bca6 73604b",
                     (166,204), (21,45), 48, (2,)),
    UMBER: tex.Recipe("191318 281b1a 35231e 462e24 5e3b2e 76543b 876649", (131,174), (92,138), 40),
    HIDE: tex.Recipe("2b1f1c 32201d 45291f 5a3526 71452f 85563b 986b47", (210,229), (0,0), 32),
})


def uid(name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "34/meteoric/" + name))


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def prepare():
    model = json.loads(BASE.read_text())
    model["name"] = MODEL.stem
    model["resolution"] = dict(width=SIZE, height=SIZE)
    groups = {g["name"]: g for g in model["groups"]}
    nodes = {}

    def index(items):
        for node in items:
            if isinstance(node, dict):
                nodes[node["uuid"]] = node["children"]
                index(node["children"])
    index(model["outliner"])
    moves = {}

    # Give the bows clearance at both ends of the arc while retaining the
    # exact pin centers. The crook bisects the free sector of the upper eye.
    fittings = {e["name"]: e for e in model["elements"]}
    def fit(cube, center, size):
        center, half = np.array(center), np.array(size)/2
        cube.update(origin=center.tolist(), **{"from": (center-half).tolist(), "to": (center+half).tolist()})

    top = groups["chain_link_1"]["origin"]
    bottom = groups["radiator_mace"]["origin"]
    fit(fittings["swivel"],top,(.60,.60,1.27))
    fit(fittings["socket"],bottom,(.74,.74,1.18))
    fit(fittings["swivel shank"],np.subtract(bottom,(0,.9,0)),(.72,1.46,.72))
    arm = bb.matrix_zyx(0,0,-73)[:,1]
    fit(fittings["crook"],top+.92*arm,(.52,1.98,.89))
    fittings["crook"]["rotation"] = [0,0,-73]

    def valve(cube, name, parent, rest, size, travel):
        # The hot material is buried inside the cold casting until this rigid
        # insert reaches its recess. Its outer face never leaves the recess.
        fit(cube,rest,size)
        cube["name"] = name
        group = dict(name=name, uuid=uid(name), origin=cube["origin"], rotation=[0,0,0],
                     color=5, visibility=True, export=True)
        model["groups"].append(group)
        nodes[groups[parent]["uuid"]].append(dict(uuid=group["uuid"], children=[cube["uuid"]]))
        moves[name] = np.array(travel)

    mace = groups["radiator_mace"]
    center = np.array(mace["origin"]) - [0,7.94,0]
    for i, cube in enumerate(e for e in model["elements"] if e["name"] == "core vent"):
        axis = np.rint(bb.matrix_zyx(*cube["rotation"])[:,2])
        nodes[mace["uuid"]].remove(cube["uuid"])
        valve(cube, "slot_%d" % (i+1), "radiator_mace", center+1.55*axis,
              (0.95,8.55,0.78), 1.16*axis)
    accent = dict(uuid=uid("slit insert"), type="cube", color=5, rotation=[0,0,45],
                  box_uv=False, autouv=0, faces={f:{} for f in bb.FACES})
    model["elements"].append(accent)
    valve(accent, "slit_ember", "offhand_shield", (9.85,17.65,0.73),
          (1.12,1.12,0.48), (0,0,1.13))
    return model, moves


def substrate(cube):
    name = cube["name"]
    if name in ("grip core", "grip ridge", "buckle tongue"):
        return HIDE
    if name in ("filet", "rib fillet", "arch bevel", "soffit", "cross pin"):
        return EDGE
    if name in ("full tang", "rolled hoop", "swivel shank", "radiator core"):
        return CAST
    return (CAST, EDGE, SAGE, UMBER, HIDE, UMBER)[cube["color"]]


def contact_field(elements):
    """Sample the neighboring castings just outside the painted plane, in rest space."""
    centers = np.array([e["origin"] for e in elements])
    sizes = np.array([np.subtract(e["to"], e["from"])/2 for e in elements])
    axes = np.array([bb.matrix_zyx(*e["rotation"]) for e in elements])
    radii = np.linalg.norm(sizes, axis=1)
    signs = np.array([[1 if k & (1<<i) else -1 for i in range(3)] for k in range(8)])

    def field(i, face, w, h):
        near = np.linalg.norm(centers-centers[i], axis=1) < radii+radii[i]+0.7
        near[i] = False
        corners = centers[i] + (signs[list(bb.FACES[face])]*sizes[i]) @ axes[i].T
        u, v = corners[1]-corners[0], corners[2]-corners[0]
        n = studio.unit(np.cross(v, u))
        y, x = np.mgrid[:h,:w]
        points = (corners[0] + n*0.14 + (x[...,None]+0.5)*u/w + (y[...,None]+0.5)*v/h)
        delta = points.reshape(-1,1,3) - centers[near]
        local = np.einsum("pni,nij->pnj", delta, axes[near])
        edge = (np.abs(local)-sizes[near]).max(axis=2).min(axis=1, initial=1.)
        return edge.reshape(h,w), n
    return field


# Distinct strokes run along the long grain. An oxide deposit has a broken,
# chalky leading lip and a darker trailing edge. Rubs land on the raised metal.
DEPOSITS = [
    ("....hh", "..hhpp", ".hppp.", ".ppp..", ".pd...", "dd...."),
    ("...hh.", "..hp..", ".hppp.", ".ppp..", "ppp...", "ddp...", ".dd..."),
    ("..hh..", ".hpp..", ".ppph.", "..ppp.", "...pd.", "...dd."),
    ("...hh.", "...hp.", "..hppp", ".pppp.", ".ddp..", "d....."),
]
RUBS = [("..hh", ".hh.", ".p..", "pp.."), (".hh", "hh.", "p.."),
        ("..h", ".hh", ".p.", "pp.", "p..")]
CREASES = [("...dd", "..dd.", ".dp..", "pp..."), ("..dd", ".dd.", ".p..", "pp..")]


def paint(mat, name, side, w, h, seed, distance, n):
    # One brush along each long axis, with the right-handed UVs restored before
    # computing the +Y normals. Only actual intersections get the deepest umber.
    wide = w > h
    if wide:
        w, h, distance = h, w, distance.T
    b = tex.Brush(w, h, side, seed)
    rand = b.rng
    raised = mat in (EDGE, CAST)
    value = {CAST:3.22, EDGE:3.82, SAGE:3.32, UMBER:2.34, HIDE:2.92}[mat]
    if name in ("grip core", "groove", "sunken flute", "octagon", "slit_ember"):
        value -= 0.86
    if name in ("horn", "tip", "point", "patina facet"):
        value += 0.34
    if name in ("strap chamfer", "cross wrap", "return wrap", "cross grip"):
        value += 0.44
    if name in ("scallop", "rake", "talon", "waist barb", "lance point"):
        value += 0.36
    high = rand.uniform(0.18,0.53)
    across = b.u if n[0] < 0.1 else 1-b.u
    roll = 0.65 - 1.65*abs(across-0.28) - 1.24*abs(b.v-high)
    b.light = n @ [-0.16,0.39,0.16] + rand.uniform(-0.27,0.26)
    b.volume(value+roll, 3.8*roll)
    if raised:
        # Narrow turned highlights stop before the foot of the casting.
        if w >= 3:
            b.dab((across < 1/w) & (b.v < rand.uniform(0.40,0.88)),
                  5 if mat == CAST else 6, 134)
            b.dab((across > 1-1/w) & (b.v > 0.38), 2 if mat == CAST else 3, 125)
        if h >= 5:
            y = int(high*h)
            b.dab((b.y >= y-1) & (b.y < y+1) & (across < 0.6), 6, 133)
        if w >= 4 and h >= 8:
            b.stamp(rand.randint(0,w-3), rand.randrange(1,h-4), rand.choice(RUBS),
                    {"h": (6,135), "p": (5,131)})
        if name in ("rolled hoop", "arch", "full tang", "corbel") and h > 10:
            b.stamp(0,h-6,("pp..","dpp.","ddp.","..pp"),{"p":(3,126),"d":(1,123)})
    elif mat == SAGE:
        ink = {"h":(6,132),"p":(4,130),"d":(2,125)}
        if w >= 3 and h >= 6:
            for y in range(rand.randint(-2,2), h-2, rand.randint(7,11)):
                x = rand.randrange(-2,max(0,w-3))
                b.stamp(x, y, rand.choice(DEPOSITS), ink)
            if w >= 5:
                b.stamp(w-4,h-7,("...t","..tt","..od",".ood","ood.","dd.."),
                        {"t":(7,123),"o":(2,125),"d":(1,122)})
    elif mat == HIDE:
        if w >= 3 and h >= 6:
            b.dab((across < 1/w) & (b.v < .8), 4, 131)
            b.dab((across > 1-1/w) & (b.v > .32), 2, 125)
            b.stamp(0,h//3,rand.choice(CREASES),{"d":(2,124),"p":(4,131)})
        if name in ("arch","leather riser","strap chamfer") and w >= 5:
            b.dab(b.x == 0, 1, 123)
            b.dab((b.x == 1) & (b.v > .29), 4, 130)
    elif w >= 4:
        b.dab((b.x == 0) & (b.v < .64), 3, 130)
    # Contact grime is colored into the albedo rather than brightening the metal.
    for depth, cap, relief in ((.27,3,126), (.11,2,124), (-.015,1,122)):
        mask = distance < depth
        b.tone[mask] = np.minimum(b.tone[mask], cap)
        b.height[mask] = np.minimum(b.height[mask], relief)
    if w > 1:
        b.dab((distance < -.10) & (b.v > .23), 0, 121)
    if wide:
        b.tone, b.height = b.tone.T.copy(), b.height.T.copy()
    tex.cluster(b.tone, b.height)
    steps = tex.RECIPES[mat].steps[b.tone]
    primary = np.bincount(steps.ravel()).argmax()
    if np.mean(abs(steps-primary) <= 1) < .55:
        # Calm only the tips farthest from this face's dominant band.
        sel = abs(steps-primary) > 1
        b.tone[sel] = np.clip(steps[sel], max(0,primary-1), min(6,primary+1))
    return b.finish(mat)


def atlas(model, moves):
    tiles, rects, thermal = {}, {}, {}
    elements = model["elements"]
    field = contact_field(elements)
    for i, cube in enumerate(elements):
        dims = np.floor(np.subtract(cube["to"], cube["from"])*PPU + .50001).astype(int)
        for j, face in enumerate(bb.FACES):
            w,h = map(int, dims[((2,1),(2,1),(0,2),(0,2),(0,1),(0,1))[j],])
            key = (i,face)
            name = cube["name"]
            tiles[key] = paint(substrate(cube),name,face,w,h,6*i+j,*field(i,face,w,h))
            if name in moves and (face == "south" or (name.startswith("slot") and face in ("east","west"))):
                thermal[key] = name
    # Two texels of real edge dilation, plus two empty texels between shelves.
    maps = {k:np.zeros((SIZE,SIZE)+a.shape[2:],np.uint8) for k,a in tiles[0,"east"].maps.items()}
    maps["normal"][:] = [128,128,255]
    maps["height"][:] = 128
    maps["albedo"][:] = [35,27,24,255]
    maps["roughness"][:] = 188
    x = y = PAD
    row = 0
    for key in sorted(tiles, key=lambda k:tiles[k].size[::-1], reverse=True):
        i,face = key
        w,h = tiles[key].size
        if x+w+PAD > SIZE:
            x, y, row = PAD, y+row+2*PAD+2, 0
        rects[key] = [x,y,x+w,y+h]
        elements[i]["faces"][face] = dict(uv=rects[key], texture=4 if key in thermal else 0)
        for k,a in tiles[key].maps.items():
            maps[k][y-PAD:y+h+PAD,x-PAD:x+w+PAD] = np.pad(a,[(PAD,PAD)]*2+[(0,0)]*(a.ndim-2),mode="edge")
        x += w+2*PAD+2
        row = max(row,h)
    for k,a in maps.items():
        tex.save_channel(TEX/(k+".png"), k, a)
    maps = {k:np.asarray(Image.open(TEX/(k+".png"))) for k in maps}
    stats = tex.audit_deai_textures(tiles, uvs=rects, atlas=maps)
    stats.update(px_per_BB=PPU, padding_px=PAD, min_face_quiet_pct=min(
                 s["min_face_quiet_pct"] for s in stats["materials"].values()))
    return maps, rects, thermal, stats


def materials(model, maps, rects, thermal, stats):
    cold = np.dstack([maps[k] for k in ("metallic","height","roughness")])
    cold[:,:,1] = 0
    tex.save_channel(TEX/"mer.png", "mer", cold)
    # Frame four is the first exposed frame at t = 0.4 s. This phase also
    # works with previews sampling a free-running 10 Hz clock from clip zero.
    pulse = np.array([(255,188,133), (244,143,82), (194,96,54), (119,60,35),
                      (100,132,150), (173,218,232), (234,249,255), (255,230,204)])
    frames = np.zeros((8,SIZE,SIZE,3), np.uint8)
    allowed = np.zeros((SIZE,SIZE), bool)
    for key, name in thermal.items():
        x,y,u,v = rects[key]
        h,w = v-y,u-x
        if name == "slit_ember":
            response = np.full((h,w),.44)
        else:
            response = np.ones((h,w))
            response[:5] = .56
            response[-5:] = .6
            response[5:10] = .83
            response[-10:-5] = .86
            if key[1] != "south":
                response *= .68
        zone = np.s_[y-PAD:v+PAD,x-PAD:u+PAD]
        allowed[zone] = True
        frames[:,zone[0],zone[1]] = np.rint(pulse[:,None,None,:] *
            np.pad(response,PAD,mode="edge")[None,:,:,None])
    strip = frames.reshape(-1,SIZE,3)
    tex.save_channel(TEX/"emissive_anim.png","emissive",strip)
    frames = np.asarray(Image.open(TEX/"emissive_anim.png")).reshape(frames.shape)
    stats["thermal"] = dict(frames=8, fps=10, window_seconds=[0.4,1.2],
        cold_emission_pixels=int(maps["emissive"].any(2).sum()),
        emission_leaks=int(frames[:,~allowed].any(2).sum()), exposed_faces=len(thermal),
        active_texels=sum((rects[k][2]-rects[k][0])*(rects[k][3]-rects[k][1]) for k in thermal))
    stats["thermal"]["checkers"],stats["thermal"]["orphans"] = tex.pixel_defects(strip, "emissive")
    # Native material groups for both solid and heated surfaces. RGB strips
    # on disk stay straight sRGB. Only the editor's fullbright color uses alpha 32.
    model["texture_groups"] = [dict(name=n,uuid=uid(n),is_material=True,material_config={})
                               for n in ("Oxidized bronze","Radiator pulse")]
    textures = model["textures"] = []

    def embed(name, channel, pixels, animated=False):
        buf = io.BytesIO()
        Image.fromarray(pixels).save(buf,"PNG")
        t = dict(name=name+".png",id=str(len(textures)),uuid=uid(name+".png"),
                 group=model["texture_groups"][int(animated)]["uuid"],pbr_channel=channel,
                 width=SIZE,height=len(pixels),uv_width=SIZE,uv_height=SIZE,
                 file_format="png",internal=True,path="",visible=True,render_mode="default",
                 source="data:image/png;base64,"+base64.b64encode(buf.getvalue()).decode())
        if animated:
            t.update(fps=10,frame_time=2,frame_order_type="loop",frame_interpolate=False)
            if channel=="color":
                t["render_mode"]="emissive"
        textures.append(t)

    embed("albedo","color",maps["albedo"])
    embed("normal","normal",maps["normal"])
    embed("height","height",maps["height"])
    embed("mer","mer",cold)
    embed("emissive_anim","color",np.dstack([strip,np.full(strip.shape[:2],32,np.uint8)]),True)
    # The insert uses the same relief in every frame.
    for k in ("normal","height"):
        m = maps[k].copy()
        m[~allowed] = [128,128,255] if k=="normal" else 128
        embed("pulse_"+k,k,np.concatenate([m]*8),True)
    hot = cold.copy()
    hot[~allowed] = 0
    hot[allowed,1] = 255
    embed("pulse_mer","mer",np.concatenate([hot]*8),True)


def curve(keys, length):
    """Monotone cubic Hermite interpolation of the blocking, sampled at 24 Hz."""
    a = np.asarray(keys, float)
    times, y = a[:,0], a[:,1:]
    slopes = np.diff(y,axis=0)/np.diff(times)[:,None]
    tangent = np.zeros_like(y)
    lo,hi = slopes[:-1], slopes[1:]
    np.divide(2*lo*hi,lo+hi,out=tangent[1:-1],where=lo*hi>0)
    f = np.arange(length+1)
    i = np.searchsorted(times[1:],f).clip(max=len(times)-2)
    span = (times[i+1]-times[i])[:,None]
    t = (f[:,None]-times[i,None])/span
    return (y[i]+(3-2*t)*t*t*(y[i+1]-y[i]) +
            span*t*(1-t)*((1-t)*tangent[i]-t*tangent[i+1]))


def animate(model, moves):
    ids = {g["name"]:g["uuid"] for g in model["groups"]}
    flail, guard, head = "main_flail", "offhand_shield", "radiator_mace"
    links = ["chain_link_1","chain_link_2","chain_link_3"]
    clips = model["animations"] = []

    def clip(name, end, tracks, loop=False):
        tracks_out = {}
        for part,channel,values in tracks:
            animator = tracks_out.setdefault(ids[part],dict(name=part,type="bone",keyframes=[]))
            for i,p in enumerate(values):
                xyz = {k:str(round(float(v),7)) for k,v in zip("xyz",p)}
                animator["keyframes"].append(dict(uuid=uid(f"{name}/{part}/{channel}/{i}"),
                    channel=channel,time=i/FPS,interpolation="linear",data_points=[xyz]))
        clips.append(dict(name=name,uuid=uid(name),length=end/FPS,snapping=FPS,
                          loop="loop" if loop else "hold",animators=tracks_out))

    def rot(p, v):
        return p,"rotation",v

    def pos(p, v):
        return p,"position",v

    def sway(base, amplitude, delay=0):
        wave = np.sin(2*np.pi*np.arange(49)/48 - delay)+np.sin(delay)
        return np.array(base)+wave[:,None]*amplitude

    zero = (0,0,0)
    clip("idle_drawn",48,[
        rot(flail,sway(zero,(.48,-.78,.92))),pos(flail,sway(zero,(0,.18,.06))),
        rot(links[0],sway(zero,(-.53,.12,-1.38),.32)),
        rot(links[1],sway(zero,(.11,.14,-.32),.63)),
        rot(links[2],sway(zero,(.08,.15,-.25),.94)),
        rot(head,sway(zero,(.08,1.8,.34),1.1)),
        rot(guard,sway(zero,(.86,-1.32,.56))),pos(guard,sway(zero,(.02,.13,.08)))],True)

    # Sequential lag at release, near-collinear links at impact, then a
    # falling head and a small damped return. All values here are local degrees.
    end = 44
    wrist = curve([(0,0,0,0),(5,1,-8,-5),(9,1,-4,1),(13,-2,10,19),
                   (16,2,19,35),(19,3,24,38),(22,1,29,51),(25,-4,22,56),
                   (30,-2,8,35),(36,1,-2,8),(40,0,-1,-1),(44,0,0,0)],end)
    travel = curve([(0,0,0,0),(5,-.7,1,-.5),(9,-1,.3,0),(13,-4.85,-1,1.2),
                    (16,-7.25,-3.2,2.7),(19,-8,-5.15,4.9),(23,-8.3,-6.4,5.4),
                    (30,-6.5,-3.5,2.2),(36,-2.55,-1,.4),(40,-.35,.1,0),(44,0,0,0)],end)
    z = curve([(0,0,0,0,0),(5,2,1,0,0),(9,-6,1,1,1),(13,-40,-9,-4,-3),
               (16,-110,-19,-11,-5),(19,-146,-4,-2,1),(21,-148,-1,1,2),
               (24,-132,-6,-4,-2),(29,-81,-13,-12,-6),(34,-21,-18,-10,-3),
               (38,-3,-3,-4,0),(41,1.6,1,.5,.3),(44,0,0,0,0)],end)
    tracks = [rot(flail,wrist),pos(flail,travel)]
    for j,part in enumerate(links+[head]):
        angle = np.zeros_like(wrist)
        angle[:,2] = z[:,j]
        if part==head:
            angle[:,1] = curve([(0,0),(9,-3),(16,5),(19,17),(24,26),(34,7),(41,-1),(44,0)],end)[:,0]
        tracks.append(rot(part,angle))
    tracks += [rot(guard,curve([(0,0,0,0),(8,5,-7,-2),(18,12,-13,-10),
                               (24,8,-15,-13),(34,2,-5,-2),(44,0,0,0)],end)),
               pos(guard,curve([(0,0,0,0),(8,.6,0,1),(20,1,-.6,1.8),(32,.4,0,.4),(44,0,0,0)],end))]
    exposure = curve([(0,0),(9,0),(10,.94),(13,.99),(19,1),(26,.99),(28,.94),(29,0),(44,0)],end)
    tracks.extend(pos(p,exposure*delta) for p,delta in moves.items())
    clip("flail_whip_swing",end,tracks)

    end = 32
    brace = curve([(0,0,0,0),(6,1,1,-1.4),(10,-1,.8,3.8),(13,-3,1.6,10),
                   (15,-2.8,1.4,9.2),(20,-1.45,.5,4.6),(26,-.62,.8,3),(32,0,0,0)],end)
    counter = curve([(0,0,0,0),(7,-2,0,-2),(13,-5,-.8,-3.1),
                     (20,-3,-.6,-1.9),(28,-.6,0,-.2),(32,0,0,0)],end)
    tracks = [pos(guard,brace),pos(flail,counter),
              rot(guard,curve([(0,0,0,0),(6,9,19,-11),(11,-7,-8,4),(13,-13,-18,11),
                               (16,-5,-14,8),(21,6,-8,1),(27,4,-4,-2),(32,0,0,0)],end)),
              rot(flail,curve([(0,0,0,0),(8,3,5,6),(14,-2,13,13),(23,-2,4,6),(32,0,0,0)],end))]
    for j,p in enumerate(links+[head]):
        tracks.append(rot(p,curve([(0,0,0,0),(7+j,-1,0,(-7,-2,-1,-1)[j]),
                    (13+j,2,1,(-18,-4,-3,-2)[j]),(21+j,1,0,(-5,-2,0,1)[j]),
                    (27+j,0,0,1/(j+1)),(32,0,0,0)],end)))
    clip("shield_bash_guard",end,tracks)

    drift = (.03,.105,.07)
    clip("sheathed_back",48,[
        pos(flail,sway((6.65,.69,-3.25),drift)),rot(flail,sway((0,0,12),(.2,0,.3))),
        rot(links[0],sway((0,0,-15),(-.2,0,-.42),.1)),
        rot(links[1],sway((0,0,2),(0,0,-.21),.2)),rot(links[2],sway((0,0,1),(0,0,-.1),.3)),
        rot(head,sway((0,11,0),(0,.55,.18),.45)),
        pos(guard,sway((-5.35,0,2),drift)),rot(guard,sway((0,0,-8),(.2,0,.3))),
        rot("forearm_cuff",sway((-22,0,0),zero))],True)


def build():
    TEX.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    model,moves = prepare()
    maps,rects,thermal,stats = atlas(model,moves)
    materials(model,maps,rects,thermal,stats)
    animate(model,moves)
    MODEL.write_text(json.dumps(model,separators=(",",":")))
    print("Saved",MODEL.name,flush=True)
    return stats


def linear(color):
    c = np.asarray(color, np.float32)/255
    return np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)


def encode(light):
    excess = np.maximum(light-.55,0)
    c = np.minimum(.55,light)+.45*excess/(excess+.45)
    return np.rint(255*np.where(c<=.0031308,12.92*c,1.055*c**(1/2.4)-.055)).astype(np.uint8)


class Studio:
    """Orthographic GGX proof with the project rasterizer, two shadow maps and strip lights."""
    def __init__(self):
        self.scene = bb.BBScene(MODEL)
        self.maps = {k:np.asarray(Image.open(TEX/(k+".png"))) for k in tex.CHANNELS}
        self.pulse = np.asarray(Image.open(TEX/"emissive_anim.png")).reshape(8,SIZE,SIZE,3)
        self.names = list(self.scene.clips)
        self.view_cache = {}

    def pose(self, clip, frame, part=None):
        key = clip,frame,part
        if key not in self.view_cache:
            s = self.scene
            nodes = s.bb["outliner"]
            if part is not None:
                s.bb["outliner"] = [nodes[part]]
            self.view_cache[key] = s.collect_quads(self.names[clip],frame/FPS)[0]
            s.bb["outliner"] = nodes
        return self.view_cache[key]

    def shade(self, quads, hits, eye, emit):
        p = hits[:,:3]
        u,v = hits[:,3:5].astype(int).T
        frame = hits[:,5:].reshape(-1,3,3)
        geo = frame[:,2]
        unit,dot = studio.unit,studio.dot
        def sample(ch):
            return self.maps[ch][v,u].astype(np.float32)/255
        n = unit(np.einsum("ni,nij->nj",2*sample("normal")-1,frame))
        albedo = linear(self.maps["albedo"][v,u,:3])
        metal = sample("metallic")[:,None]
        r = sample("roughness")[:,None]
        glow = linear(emit[v,u])
        f0 = .04*(1-metal)+metal*albedo
        diffuse = albedo*(1-metal)
        nv = dot(n,eye).clip(.04)
        k = (r+1)**2/8
        a2 = r**4
        def direct(l):
            half = unit(l+eye)
            nl = dot(n,l)
            fresnel = f0+(1-f0)*(1-dot(half,eye))**5
            distribution = a2/(1+(a2-1)*dot(n,half)**2)**2
            geometry = .25/((nv*(1-k)+k)*(nl*(1-k)+k))
            return nl*((1-fresnel)*diffuse+fresnel*distribution*geometry)

        # Sweep the key across the visible faces, including the rear audit.
        right = unit(np.cross([0,1,0],eye))
        up = np.cross(eye,right)
        key = unit(-.82*right+.91*up+.83*eye)
        rim = unit(.79*right+.52*up-.64*eye)
        sun = studio.visibility(quads,p,geo,key)
        edge = studio.visibility(quads,p,geo,rim)
        color = direct(key)*sun*[1.24,1.06,.89] + direct(rim)*edge*[.84,1.18,1.4]
        color += direct(unit(eye+right*.82-up*.42))*[.24,.23,.28]
        reflect = 2*nv*n-eye
        rx = (reflect@right)[:,None]
        ry = (reflect@up)[:,None]
        sky = .5+.5*ry
        softbox = np.exp(-((rx+.36+.17*ry)/(.08+.38*r))**2)
        strip = np.exp(-((rx-.81+.12*ry)/(.055+.22*r))**2)
        sweep = np.exp(-((ry-.78)/(.1+.25*r))**2)
        env = (.17+.41*sky+.24*sun+.13*edge)*[1.04,1,.99]
        env += (softbox*1.48+sweep*.97)*[1.11,1.01,.86] + strip*[1.1,1.46,1.72]
        color += (f0+(1-f0)*.25*(1-nv)**5)*env*(1-.56*r)*(.45+.55*sun)
        color += diffuse*(.29+.28*sky)*[.84,1.02,1.31]
        return color*.76+glow*1.85,glow

    def render(self,clip,frame,eye,res,margin=1.085,part=None,cam=None,hero=False,channels=()):
        quads = self.pose(clip,frame,part)
        w,h = res
        visible = quads
        if cam is None:
            cam = studio.camera(eye,quads,w,h,margin)
        else:
            # Clip off-screen faces before a cropped detail pass. The full
            # assembly still casts shadows into the crop.
            xy = np.array([q[0] for q in quads]) @ cam[0][:,:2] + cam[1][:2]
            keep = ((xy.max(1)>0) & (xy.min(1)<[w,h])).all(1)
            visible = [q for q,inside in zip(quads,keep) if inside]
        mask,hits = studio.raster(visible,cam,w,h)
        # UVs are disjoint across BOTH groups. A cold frame never samples a
        # heat texel because its face is behind the casting's depth.
        emit = self.pulse[int(frame*10/FPS)%8]
        flat = (29,36,43)
        if channels:
            u,v = hits[:,3:5].astype(int).T
            result = []
            for channel in channels:
                data = emit if channel=="emissive" else self.maps[channel]
                rgb = np.full((h,w,3),flat,np.uint8)
                values = data[v,u]
                if channel=="height":
                    values = (128+8*(values.astype(int)-128)).clip(0,255).astype(np.uint8)
                rgb[mask] = values[:,:3] if values.ndim==2 else values[:,None]
                result.append(Image.fromarray(rgb))
            return result
        color,emission = self.shade(quads,hits,cam[0][:,2],emit)
        if hero:
            y,x = np.ogrid[:h,:w]
            u,v = x.astype(np.float32)/w,y.astype(np.float32)/h
            halo = np.exp(-3.9*((u-.45)**2+1.23*(v-.42)**2))
            mist = np.exp(-((v-.79)/.165)**2-((u-.6)/.67)**2)
            bg = [7,10,17]+halo[...,None]*[28,41,44]+mist[...,None]*[16,18,23]
            for loc in (.19,.81):
                floor = np.exp(-((v-.943)/.028)**2-((u-loc)/.145)**2)
                bg *= 1-.61*floor[...,None]
            rgb = linear(bg)
        else:
            rgb = np.full((h,w,3),linear(flat),np.float32)
        rgb[mask] = color
        if emission.any():
            seed = np.zeros((h,w,3),np.uint8)
            seed[mask] = np.rint(emission*255)
            for rad,gain in ((.006,.69),(.021,.55),(.046,.22)):
                blurred = Image.fromarray(seed).filter(ImageFilter.GaussianBlur(rad*h))
                rgb += np.asarray(blurred,dtype=np.float32)*(gain/255)
        return Image.fromarray(encode(rgb))


def measure(scene):
    """Read each pin back from both animated solids, including the handle and socket."""
    groups = {g["name"]:g for g in scene.groups.values()}
    def ordered(nodes):
        for item in nodes:
            if isinstance(item,str):
                yield scene.elements[item]["name"]
            else:
                yield from ordered(item["children"])
    names = list(ordered(scene.bb["outliner"]))
    pins = [i for i,n in enumerate(names) if n=="cross pin"]
    # W1 end bars are in lower, upper order in each link.
    joints = np.array([[names.index("swivel"),pins[1]], [pins[0],pins[3]],
                       [pins[2],pins[5]], [pins[4],names.index("socket")]])
    pivots = np.array([groups[k]["origin"] for k in
                       ("chain_link_1","chain_link_2","chain_link_3","radiator_mace")])
    rest = scene.collect_quads()[1].reshape(-1,8,3)
    def basis(c):
        return c[:,[1,2,4]]-c[:,0,None]
    # Barycentric position of each shared pin in its two parent pieces.
    boxes = rest[joints.ravel()]
    weights = np.einsum("ij,ijk->ik",np.repeat(pivots,2,axis=0)-boxes[:,0],
                        np.linalg.inv(basis(boxes)))
    seat = np.minimum(weights,1-weights)*np.linalg.norm(basis(boxes),axis=2)
    assert seat.min()>0
    report = dict(joints=4,links=3,link_pitch_BB=3.26,minimum_pin_seat_BB=round(float(seat.min()),6),
                  scale_tracks=0,clips={})
    home = scene.collect_quads("idle_drawn",0)[1]
    valves = [names.index("slot_"+str(i)) for i in range(1,5)]+[names.index("slit_ember")]
    casings = [names.index("octagon")]*4+[names.index("cuirass")]
    for clip in scene.bb["animations"]:
        name = clip["name"]
        frames = round(clip["length"]*FPS)
        report["scale_tracks"] += sum("scale" in ch for ch in scene.clips[name].values())
        hot_frames = []
        error = pitch = 0.
        for f in range(frames+1):
            points = scene.collect_quads(name,f/FPS)[1]
            if f == 0:
                first = points
            geometry = points.reshape(-1,8,3)
            # Cold means the entire insert is inside its parent casting.
            covers = geometry[casings]
            xyz = (geometry[valves]-covers[:,0:1]) @ np.linalg.inv(basis(covers))
            if (xyz<0).any() or (xyz>1).any():
                hot_frames.append(f)
            c = geometry[joints.ravel()]
            anchors = (c[:,0]+np.einsum("ij,ijk->ik",weights,basis(c))).reshape(4,2,3)
            error = max(error,float(np.linalg.norm(anchors[:,0]-anchors[:,1],axis=1).max()))
            lengths = np.linalg.norm(np.diff(anchors[:,0],axis=0),axis=1)
            pitch = max(pitch,float(abs(lengths-3.26).max()))
        data = dict(frames_sampled=frames+1,exposed_frames=hot_frames,
                    max_join_gap_BB=round(error,10),
                    max_pitch_error_BB=round(pitch,10),
                    endpoint_error_BB=float(abs(first-points).max()))
        if name != "sheathed_back":
            data["idle_boundary_error_BB"] = float(abs(home-first).max())
        assert hot_frames == (list(range(10,29)) if name=="flail_whip_swing" else [])
        assert max(error,pitch,data["endpoint_error_BB"]) <= 1e-6
        report["clips"][name] = data
    return report


BG, PAPER, GOLD, MINT, RULE = (29,36,43), "#f1ebde", "#edbc84", "#92cbb5", "#46535b"


class Sheet:
    def __init__(self, width, height, title, note):
        self.im = Image.new("RGB",(width,height),BG)
        self.draw = ImageDraw.Draw(self.im)
        self.label(58,78,"34",60,GOLD,serif=True)
        self.label(175,78,"Precipice Mateptro",67,PAPER,serif=True)
        self.label(width-58,58,title,39,MINT,anchor="rm")
        self.label(width-58,112,note,28,PAPER,anchor="rm")
        self.line(50,166,width-50,166)
        self.line(50,height-39,width-50,height-39)

    def label(self,x,y,text,size=32,color=PAPER,serif=False,anchor="lm"):
        name = "Supplemental/Georgia.ttf" if serif else "Avenir Next.ttc"
        try:
            f = ImageFont.truetype("/System/Library/Fonts/"+name,size,index=0 if serif else 2)
        except OSError:
            f = ImageFont.load_default(size=size)
        self.draw.text((x,y),text,font=f,fill=color,anchor=anchor)

    def line(self,x,y,u,v):
        self.draw.line((x,y,u,v),fill=RULE,width=2)

    def panel(self,x,y,num,caption,im):
        self.label(x+14,y+30,num,32,GOLD)
        self.label(x+90,y+30,caption)
        self.im.paste(im,(x,y+80))

    def save(self,name):
        self.im.save(OUT/name)
        print("Saved",name,flush=True)


def showcase(s):
    sheet = Sheet(3840,2840,"JIN DAHAAD    /    FLAIL & SHIELD","W2    ·    BURNISHED BRONZE & VERDIGRIS")
    for n,txt,x,y,clip,f,angle,size,part in [
        ("01","DRAWN    /    FRONT +Z",55,206,0,0,[0,0,1],(1310,1154),None),
        ("02","DRAWN    /    REAR −Z",1405,206,0,0,[0,0,-1],(1310,1154),None),
        ("03","GRIP & FOREARM CUFF",2755,206,0,0,[.99,.56,-1],(1010,1154),1),
        ("04","WHIP    /    FULL EXTENSION",55,1510,1,20,[.08,.12,1],(1690,1150),None),
        ("05","SHIELD BASH",1785,1510,2,13,[-.29,.14,1],(1120,1150),None),
        ("06","SHEATHED",2945,1510,3,0,[.15,.11,1],(820,1150),None)]:
        im = s.render(clip,f,angle,size,margin=1.05,part=part)
        sheet.panel(x,y,n,txt,im)
    for x in (1385,2735):
        sheet.line(x,213,x,1445)
    for x in (1765,2925):
        sheet.line(x,1526,x,2740)
    sheet.line(50,1475,3790,1475)
    sheet.save("showcase_sheet.png")


def channel_sheet(s):
    sheet = Sheet(3600,2080,"SIX MATERIAL CHANNELS","4 PX / BB    ·    704 × 704    ·    2 PX GUTTERS")
    order = ("albedo","metallic","roughness","normal","height","emissive")
    captions = ("ALBEDO","METALLIC","ROUGHNESS","NORMAL    /    +Y",
                "HEIGHT    /    8× CONTRAST","EMISSION    /    SWING ONLY")
    images = s.render(1,12,[.065,.14,1],(1120,770),channels=order)
    for i,im in enumerate(images):
        x,y = 70+1170*(i%3),210+922*(i//3)
        sheet.panel(x,y,"0"+str(i+1),captions[i],im)
    for x in (1215,2385):
        sheet.line(x,213,x,1990)
    sheet.line(50,1090,3550,1090)
    sheet.save("pbr_channels_sheet.png")


def motion_sheet(s):
    sheet = Sheet(4080,2260,"THREE-LINK WHIP    /    24 FPS","LOCKED CAMERA    ·    3.26 BB LINK PITCH")
    stages = [(0,"HANG"),(9,"LOAD"),(13,"RELEASE"),(16,"ACCELERATE"),
              (19,"EXTEND"),(24,"FOLLOW THROUGH"),(32,"RETURN"),(44,"SETTLE")]
    gaze = [0,.035,1]
    cam = studio.camera([*gaze],[q for f,_ in stages for q in s.pose(1,f,0)],970,701,1.055)
    for i,(f,title) in enumerate(stages):
        x,y = 55+1000*(i%4),206+805*(i//4)
        im = s.render(1,f,gaze,(970,701),part=0,cam=cam)
        sheet.panel(x,y,f"{f:02d}",title,im)
    for x in (1040,2040,3040):
        sheet.line(x,212,x,1776)
    sheet.line(50,985,4030,985)
    sheet.line(50,1805,4030,1805)
    sheet.label(69,1869,"THERMAL PULSE    /    10 FPS",35,MINT)
    sheet.label(4010,1869,"RECESSED MACE SLOT    ·    0.40–1.20 S",30,GOLD,anchor="rm")
    # Track the same face in mace space. Each crop samples a different frame
    # of the exported motion and a different phase of its eight-frame strip.
    slot = next(e for e in s.scene.elements.values() if e["name"]=="slot_1")
    for i,f in enumerate((11,13,16,18,20,23,25,28)):
        quads = s.pose(1,f,0)
        # The animated vent's local basis comes from its actual south face.
        face = next(v for v,uv,idx in quads if idx==4 and list(uv[0])==slot["faces"]["south"]["uv"][:2])
        right = studio.unit(face[3]-face[0])
        down = studio.unit(face[1]-face[0])
        normal = np.cross(down,right)
        axes = np.array([-down,right,normal]).T*[54,54,1]
        detail = (axes,[230,120,0]-face.mean(0)@axes)
        im = s.render(1,f,normal,(460,240),part=0,cam=detail)
        x = 61+500*i
        sheet.im.paste(im,(x,1930))
        sheet.label(x+230,2195,f"{.4+i*.1:.2f} s",23,PAPER,anchor="mm")
    sheet.save("morph_strip.png")


def hero(s):
    image = s.render(1,12,[.065,.14,1],(3520,2496),hero=True)
    image.resize((2640,1872), Image.Resampling.LANCZOS).save(OUT/"pbr_hero.png")
    print("Saved pbr_hero.png",flush=True)


def manifest(s, stats):
    scene = s.scene
    stats["kinematics"] = measure(scene)
    stats["quiet_pct"] = round(sum(m["quiet_pct"]*m["texels"] for m in
                               stats["materials"].values())/stats["texels"],3)
    stats["min_cube_dimension_BB"] = round(float(min(min(np.subtract(e["to"],e["from"]))
                                            for e in scene.elements.values())),6)
    stats.update(cubes=len(scene.elements),bones=len(scene.groups),meshes=0)
    write_json(OUT/"deai_metrics.json",stats)
    info = dict(id="34",folder="34_JinDahaad_SnS",name_en="Precipice Mateptro (Jin Dahaad Flail SnS)",
                name_zh="冻峰龙连枷片手剑",monster="Jin Dahaad",weapon_class="Sword & Shield",
                family="Wave_C_Wilds",version="v3",status="completed",blind_audit_score=None,
                w1_blind_audit_score=9.8,cubes=stats["cubes"],bones=stats["bones"],meshes=stats["meshes"],
                primary_element="ice",variant_elements=[],variant_bbmodels=[],
                bbmodel=str(MODEL.relative_to(ROOT)),bbmodel_sha256=hashlib.sha256(MODEL.read_bytes()).hexdigest(),
                animations=s.names,fps=FPS,resolution=scene.bb["resolution"],
                texture_channels=tex.CHANNELS,packed_texture="Textures/mer.png",
                flipbook=dict(path="Textures/emissive_anim.png",frames=8,fps=10,clip="flail_whip_swing",
                              window_seconds=[.4,1.2],first_exposed_frame=4,
                              phase="floor(10 * clip_seconds) % 8"),
                audit="Preview/deai_metrics.json",live_blockbench_validated=False)
    write_json(ROOT/"weapon.json",info)
    print(stats["kinematics"],flush=True)


if __name__ == "__main__":
    metrics = build()
    renderer = Studio()
    manifest(renderer,metrics)
    hero(renderer)
    showcase(renderer)
    channel_sheet(renderer)
    motion_sheet(renderer)
