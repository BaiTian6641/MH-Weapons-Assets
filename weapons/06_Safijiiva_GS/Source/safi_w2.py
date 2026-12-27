"""The approved clay file supplies every shell pivot and both terminal poses.
Run through build_safijiiva_gs_v3.py --stage w2. Only the finish stage writes V2.
"""
import base64
from collections import Counter
import io
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import deai_mc_tex as ink
import preview_bbmodel_fast as fast
import preview_pbr as pbr

ROOT = Path(__file__).resolve().parents[1]
TEX, PRE = ROOT / "Textures", ROOT / "Preview"
FINAL, ALIAS = (ROOT / "Model" / f"Safijiiva_GS{suffix}.bbmodel" for suffix in ("", "_V2"))
N, LIVE, PAD = 1024, 256, 2
FPS, HZ = 24, 10
COLD, OPEN, IDLE, TCS, CLOSE = ("dormant_idle", "awaken_unseal", "awakened_idle_blink",
                                "tcs_supercritical_surge", "seal_dormant")
FRAMES = {COLD: 96, OPEN: 48, IDLE: 96, TCS: 48, CLOSE: 48}
PULSE = [1., .92, .84, .9, 1., 1.07, 1.21, 1.09]
BROADSIDE = ("south", "north")


def prepare(clay, uid):
    bb = clay.bb
    bb.update(name="Safi’s Shatterblade", model_identifier="safijiiva_gs",
              resolution={"width": N, "height": N})
    # The front and reverse each have the same two collar tabs.
    for c in bb["elements"]:
        name = c["name"]
        if "_horn_socket_" in name or "_horn_cuff_" in name:
            tuck = math.copysign(.20, c["origin"][2])
            for key in ("from", "origin", "to"):
                c[key][2] = round(c[key][2] - tuck, 6)
        # A few W1 returns shared a plane with the part underneath. Break
        # those ties in depth while retaining their exact broadside silhouettes.
        if "_horn_blade_" in name or name.startswith(("bone_keel_return", "pommel_claw_08",
                                                      "sawback_point_31", "sawback_point_50")):
            c["from"][2] -= .035
            c["to"][2] += .035
        if name.startswith("pommel_claw"):
            for axis, gain in [(1, .09), (2, .155)]:
                c["from"][axis] -= gain
                c["to"][axis] += gain
        if name.startswith("pommel_fang"):
            c["from"][1] -= .15
            c["to"][1] += .15

    # Two short facets taper the wine-red heart inside the pincer. Both
    # shoulders are part of the counterweight, with no emissive material.
    handle = next(n for n in bb["outliner"][0]["children"] if n["uuid"] == uid("grip"))
    pommel = next(n for n in handle["children"] if isinstance(n, dict) and n["uuid"] == uid("pommel"))
    fang = next(c for c in bb["elements"] if c["name"] == "pommel_fang_14")
    for j, label in [(1, "upper"), (-1, "lower")]:
        center = np.array(fang["origin"])+[-.91, .43*j, 0]
        half = np.array([.995, .38, .735+.055*j])
        name = "pommel_garnet_"+label
        c = dict(fang, name=name, uuid=uid(name), origin=center.tolist(), rotation=[0, 0, j*23],
                 faces={side:dict(texture=0) for side in fast.FACES})
        c["from"], c["to"] = (center-half).tolist(), (center+half).tolist()
        bb["elements"].append(c)
        pommel["children"].append(c["uuid"])

    # Set the iris and pupil inside their own socket so the immobile brow
    # can cover them during a blink. The pupil contracts in the charge.
    by_id = {c["uuid"]: c for c in bb["elements"]}
    def visit(nodes):
        for node in nodes:
            if isinstance(node, str):
                continue
            children = node["children"]
            visit(children)
            for s, side in [(1, "near"), (-1, "far")]:
                if node["uuid"] != uid("eye_"+side):
                    continue
                for kind, parts in [("pupil", ("pupil", "slit")), ("iris", ("iris",))]:
                    name = kind+"_"+side
                    group = [k for k in children if isinstance(k, str) and
                             any("_"+part in by_id[k]["name"] for part in parts)]
                    pivot = by_id[group[0]]["origin"].copy()
                    children[:] = [k for k in children if k not in group]
                    children.append(dict(uuid=uid(name), children=group, isOpen=False))
                    bb["groups"].append(dict(name=name, uuid=uid(name), origin=pivot,
                                             rotation=[0, 0, 0], isOpen=False, visibility=True, export=True))
    visit(bb["outliner"])
    return bb


def ease(a, b, f):
    x = min(1., max(0., (f-a)/(b-a)))
    return x*x*(3-2*x)


def performance(clip, f, closed):
    # One continuous pressure wave. The lid strikes shut in three frames, with
    # a longer reopening and a small follow-through in the lower shutter.
    t = f/FRAMES[clip]
    breath = math.sin(math.pi*t)**2
    phase = 2*math.pi*t
    pose = {}
    eye = 0 if clip == COLD else 1
    heat = recoil = strain = blink = 0.
    lift = roll = 0.
    if clip == COLD:
        lift, roll = .075*breath, -.23*breath
    elif clip in (OPEN, CLOSE):
        k = f if clip == OPEN else 48-f
        eye = ease(6, 20, k) + .06*(ease(17, 21, k)-ease(21, 27, k))
        roll = -1.4*ease(1, 9, k) + 3*ease(9, 24, k) - 1.6*ease(24, 46, k)
        lift = .2*math.sin(phase)*breath
    elif clip == IDLE:
        blink = ease(47, 50, f)-ease(52, 59, f)
        eye = 1-blink
        lift, roll = .14*breath, .48*math.sin(phase)*breath
    elif clip == TCS:
        strain = ease(1, 23, f)-ease(23, 31, f)
        heat = ease(19, 31, f)-ease(33, 47, f)
        recoil = ease(29, 34, f)-ease(34, 46, f)
        roll = 4.7*strain - 6.4*recoil
        lift = .32*strain - .4*recoil
        eye = 1-.20*strain+.14*heat
    pose["shatterblade"] = dict(position=(0, lift, 0), rotation=(0, 0, roll))
    for name, shut in closed.items():
        if "lid" in name:
            opening = eye
            if clip == IDLE and name.startswith("lower"):
                opening = 1-ease(48, 50, f)+ease(52, 58, f)
            if clip == IDLE:
                opening += .024*breath*math.sin(phase)*(1-blink)
        else:
            station = int(name[-2:])-1
            lag = station*2 + int(name.startswith("ventral"))
            if clip in (OPEN, CLOSE):
                opening = ease(3+lag, 20+lag, k) + .08*(ease(16+lag, 21+lag, k)-ease(21+lag, 28+lag, k))
            elif clip == IDLE:
                opening = 1 + .115*breath*math.sin(phase*1.5-station*.33)
            elif clip == TCS:
                wave = ease(15+station, 26+station*.6, f)-ease(33+station*.5, 48, f)
                opening = 1-.19*strain+.56*wave+.07*heat
            else:
                opening = 0
        pose[name] = dict(position=shut*(1-opening))
    for s, side in [(1, "near"), (-1, "far")]:
        seat = -s*.52*max(0, 1-eye)
        focus = .06*breath*math.sin(phase) if clip == IDLE else 0
        pose["iris_"+side] = dict(position=(0, 0, seat))
        pose["pupil_"+side] = dict(position=(0, focus, seat), scale=(1-.29*heat+.09*strain+focus, 1, 1))
    # The vein stays buried inside the red keel at rest. No particle geometry.
    if clip in (OPEN, CLOSE):
        depth = .55+.45*ease(0, 12, k)
    else:
        depth = .55 if clip == COLD else 1.
    pose["living_core"] = dict(scale=(1, 1, depth))
    return pose


def animate(bb, clay, uid):
    tracks = next(iter(clay.clips.values()))
    closed = {g:np.array(fast.eval_channel(ch["position"], 0, [0]*3)) for g, ch in tracks.items()}
    bb["animations"] = []
    for clip, end in FRAMES.items():
        frames = [performance(clip, f, closed) for f in range(end+1)]
        animators = {}
        for g, channels in frames[0].items():
            keys = []
            for channel in channels:
                path = np.array([p[g][channel] for p in frames]).round(7)
                for f, v in enumerate(path):
                    if 0 < f < end and np.array_equal(v, path[f-1]) and np.array_equal(v, path[f+1]):
                        continue
                    point = {a:format(x, ".7f").rstrip("0").rstrip(".") if x else "0"
                             for a, x in zip("xyz", v)}
                    keys.append(dict(channel=channel, time=f/FPS, uuid=uid(f"{clip}/{g}/{channel}/{f}"),
                                     interpolation="linear", data_points=[point]))
            animators[uid(g)] = dict(name=g, type="bone", keyframes=keys, quaternion_interpolation=False)
        bb["animations"].append(dict(name=clip, uuid=uid(clip), length=end/FPS, snapping=FPS,
                                     loop="loop" if clip in (COLD, IDLE) else "hold",
                                     animators=animators, override=False))


# Retain the dragon_scale vermilion and orange chips. Add cooler oxblood
# and dried wine below the original midtones for the overlapping sockets.
SCALE, HORN, EDGE, WRAP, LID, IRIS, PLASMA = (
    "safi_crimson", "black_glass", "forged_chitin", "burnt_hide",
    "orbital_obsidian", "safi_iris", "safi_plasma")


def recipes():
    red = ink.RECIPES["dragon_scale"]
    ink.RECIPES.update({
        SCALE: ink.Recipe("330f20 511426 751929 99202b "+" ".join(red.colors.split()[3:6]),
                          red.roughness, red.metallic, red.limit),
        HORN: ink.Recipe("090912 10111d 191a29 26283a 383b52 515772 727990",
                         (81, 149), (38, 100), 46),
        EDGE: ink.Recipe("25131d 39191e 522321 713127 924831 b56740 e29461",
                         (77, 139), (123, 204), 60),
        WRAP: ink.Recipe("20141b 2b1c21 392429 482d2c 593934 71483b 8b5d47",
                         ink.MATTE[0], ink.MATTE[1], 34),
        LID: ink.Recipe("090811 15111b 211a28 35222a 603431 914a2e c57438",
                        (99, 159), (18, 61), 52),
        IRIS: ink.Recipe("53141f 942913 cb4b0e eb8111 f9ac18 ffd339 fff087",
                         (82, 110), (0, 0), 100),
        PLASMA: ink.Recipe("160e30 2e144a 4e1c70 7a2292 b836ac e86bbf ffcdd7",
                           (100, 139), (0, 0), 100)
    })
    ink.MATTE_FACES.update((SCALE, WRAP))
    ink.EMISSIVES.update((IRIS, PLASMA))


def kind(c, side):
    name = c["name"]
    clay = c["faces"][side]["texture"]
    if clay == 4:
        return PLASMA if side in BROADSIDE else HORN
    if clay == 3:
        # Carry the radial pigment over the tiny returns between the iris tiers.
        back = "north" if "near" in name else "south"
        return LID if side == back else IRIS
    if "_horn_socket" in name or "_horn_cuff" in name or "crossguard_heart" in name:
        return HORN
    if name.startswith(("pommel_fang", "pommel_point", "pommel_heel")):
        return SCALE
    if ("_lid_" in name or name.startswith("eye_")) and clay == 1:
        return LID
    return (SCALE, HORN, EDGE, IRIS, PLASMA, WRAP)[clay]


class Faces:
    """Sample the actual neighboring armor in the open pose for painted contact."""
    def __init__(self, bb):
        cubes = bb["elements"]
        self.centers = np.array([c["origin"] for c in cubes])
        self.radii = np.array([np.subtract(c["to"], c["from"])*.5 for c in cubes])
        self.basis = np.array([fast.matrix_zyx(*c["rotation"]) for c in cubes])
        self.bounds = np.einsum("ijk,ik->ij", abs(self.basis), self.radii)
        self.near = []
        for i, p in enumerate(self.centers):
            close = np.all(abs(self.centers-p) < self.bounds+self.bounds[i]+.64, axis=1)
            close[i] = False
            self.near.append(np.where(close)[0])

    def surface(self, i, side, density):
        corners = (np.arange(8)[:, None] >> np.arange(3) & 1)*2-1
        p, r, b = self.centers[i], self.radii[i], self.basis[i]
        tl, tr, bl, _ = p + (corners[list(fast.FACES[side])] * r) @ b.T
        u, v = tr-tl, bl-tl
        w, h = (max(2, int(np.linalg.norm(a)*density+.5)) for a in (u, v))
        brush = ink.Brush(w, h, side, i*17+list(fast.FACES).index(side))
        xyz = tl + brush.u[..., None]*u + brush.v[..., None]*v
        return brush, xyz, pbr.unit(np.cross(v, u))

    def shade(self, i, xyz, normal):
        at = xyz.reshape(-1, 3)+.11*normal
        adj = self.near[i]
        local = np.einsum("ijk,jkl->ijl", at[:, None]-self.centers[adj], self.basis[adj])
        distances = (np.abs(local)-self.radii[adj]).max(2)
        nearest = np.min(distances, axis=1, initial=2)
        return np.clip((.52-nearest)/.5, 0, 1).reshape(xyz.shape[:2])


def clean_codes(a, mat):
    # Preserve the crown and contact clusters. On a narrow facet with competing
    # pigments, soften the least populous stroke towards the body of the face.
    while True:
        ink.cluster(a, a)
        if mat in ink.EMISSIVES:
            return
        count = np.bincount(a.ravel(), minlength=7)
        mid = count.argmax()
        if count[max(0, mid-1):mid+2].sum() >= a.size*.53:
            return
        far = np.where((count > 0)&(abs(np.arange(7)-mid) > 1))[0]
        k = min(far, key=lambda c: count[c])
        a[a == k] = mid + (1 if k > mid else -1)


def finish_face(b, mat):
    clean_codes(b.tone, mat)
    # Keep equal physical properties in each painted cluster. Small height steps
    # preserve the silhouette of the pigment even on grazing surfaces.
    relief = np.array([122, 124, 126, 128, 130, 132, 134], np.uint8)
    if mat in (IRIS, PLASMA):
        relief = np.array([125, 126, 127, 128, 129, 130, 131], np.uint8)
    b.height[:] = relief[b.tone]
    return b.finish(mat)


# Directional pixel strokes, selected by the area available on a single facet.
FOLD = [("...++++", ".+++...", "....---", "..---.."),
        ("....++", "..+++.", ".++...", "...---", ".---.."),
        ("..+++..", ".++....", ".....--", "...---."),
        ("...+++.", ".+++...", "++.....", "....---", "..---..")]
CHIP = [("..+++", ".++.."), ("++...", ".+++."), ("..---", "---.."),
        ("..++", "++..", "..--"), ("..---", ".--..")]


def strokes(b, count, shapes, mirror=False, reverse=False):
    for _ in range(count):
        glyph = b.rng.choice(shapes)
        if mirror:
            glyph = [s[::-1] for s in glyph]
        if reverse:
            glyph = glyph[::-1]
        b.stamp(b.rng.randint(-1, max(0, b.w-len(glyph[0])+1)),
                b.rng.randint(-1, max(0, b.h-len(glyph)+1)), glyph, ink.SOFT)


def paint_scale(b, name, side, pos, n, ao):
    # A plate grows from the grip towards the point. The scooped lip always
    # faces the fissure, on both sides and even where the blade turns uphill.
    rev = side == "north"
    upper = "ventral" not in name and not name.startswith("lower")
    u, v = 1-b.u if rev else b.u, b.v if upper else 1-b.v
    x, y, z = np.moveaxis(pos, -1, 0)
    crown = .91 - 2.75*(v-.42+.22*(u-.45))**2
    fold = v - .35*u + .19*(u-.68)**2
    field = 2.16 + .57*u + .63*crown + .55*n[1] + .27*abs(n[2])
    field += .28*np.sin(.47*x-.32*y) + b.rng.uniform(-.24, .22)
    field -= .58*(fold > .48) + .52*(fold > .72)
    if "_root_" in name or "backbone" in name:
        field -= .92
    if "barb" in name or "covert" in name:
        field += .22
    if "covert" in name:
        # The worn lip cuts across alternate plates at different depths.
        crest = b.rng.uniform(.32, .68)
        field += .66*(abs(v-.27*u-crest) < .12) - .53*(u+v < .72)
    if "pommel" in name:
        field += np.where(x < -8.2, .40, .06)
        if "point" in name:
            field -= .9
        if "garnet" in name:
            field += np.where(abs(y) < .46, .8, -.48)
    b.tone[:] = np.rint(field).clip(1, 5)
    if min(b.w, b.h) >= 5:
        strokes(b, 1+b.w*b.h//137, FOLD, rev, not upper)
    elif max(b.w, b.h) >= 6:
        strokes(b, 1, CHIP, rev, not upper)
    tone = b.tone.astype(int)
    tone -= np.rint(ao*2.1).astype(int)
    # Keratin polish along a short part of a turning edge, never a complete border.
    if side in BROADSIDE and min(b.w, b.h) >= 4:
        bank = .52 + b.rng.uniform(-.21, .14)
        lip = (u > .48)&(abs(v-(bank+.34*(u-.55))) < .7/b.h)&(ao < .25)
        tone[lip] += 1
        if any(part in name for part in ("barb", "brow", "cheek", "scale", "covert", "fang")):
            nick = (u > 1-1.1/b.w)&(v > .28)&(v < .78)&(ao < .31)
            tone[nick] += 1
    b.tone[:] = tone.clip(0, 6)


def paint_horn(b, name, n, ao):
    u, v = (b.u, b.v) if b.w >= b.h else (b.v, b.u)
    s = b.rng.uniform(-.16, .14)
    grain = v + .16*u + .21*(u-.47)**2 + s
    plane = 1.6 + .52*n[1] + .27*abs(n[2]) + .43*u
    ridge = np.exp(-((grain-.41)*6.1)**2)
    field = plane+1.86*ridge-.78*(grain > .82)-1.18*ao
    if "_socket_" in name or "_cuff_" in name or "crossguard" in name:
        field -= .45
    if "pommel" in name:
        field += .31
    b.tone[:] = np.rint(field).clip(0, 5)
    if min(b.w, b.h) > 4:
        strokes(b, 1+b.w*b.h//160, CHIP)
    if b.w*b.h > 38 and n[1] > -.5:
        cut = (grain > .31)&(grain < .44)&(u < .52)&(ao < .28)
        b.tone[cut] = 5 if "pommel" not in name else 6


def paint_edge(b, name, side, pos, n, ao):
    u, v = (1-b.u if side == "north" else b.u), b.v
    x, y, z = np.moveaxis(pos, -1, 0)
    # The copper reflection crosses each cutting segment at the same angle.
    sweep = .44*np.cos(.4*x+.55*y) + .17*np.sin(.58*x-.38*y)
    a = 2.38 + sweep + n[1]*.53 + .42*abs(n[2]) - 1.47*ao
    a += .54*v-.4*(u < .25)
    if "cut" in name or "talon" in name:
        a += .48
    if "rim" in name or "heart" in name:
        a -= .39
    b.tone[:] = np.rint(a).clip(0, 5)
    if min(b.w, b.h) >= 4:
        strokes(b, 1+b.w*b.h//105, CHIP, side == "north")
    if "bone_keel" in name and side in BROADSIDE:
        buff = (v > 1-1.1/b.h)&(ao < .35)
        b.tone[buff] = (4+(sweep[buff] > .08).astype(int))
        if b.h > 4 and "bevel" in name:
            b.tone[(v > .54)&(v < .78)&(sweep > .35)&(ao < .18)] = 5
        if "cut" in name:
            b.tone[buff&(sweep > .43)] = 6


def orbit_ink(b, name, pos, ao):
    x, y, z = np.moveaxis(pos, -1, 0)
    if "pupil" in name or "slit" in name:
        b.tone[:] = np.where(x+.23*y < 2.11, 1, 0)
    else:
        r = np.hypot((x-2.27)*.83, y+.16*(x-2.27))
        # Amber bounce on the inner cut is pigment. It cannot emit when closed.
        lip = np.clip((2.65-r)*1.8, 0, 1)
        b.tone[:] = np.rint(1.3+2.9*lip+.55*b.u-.94*ao).clip(0, 5)


def iris(b, pos):
    # All three stepped iris faces share the same coordinates, including the
    # far cheek. Radial dark striae bend towards a small sunlit inner collar.
    x, y, z = np.moveaxis(pos, -1, 0)
    dx, dy = x-2.34+.12*y, y+.08
    theta = np.arctan2(dy, dx)
    r = np.hypot(dx*.87, dy*1.02)
    streak = np.sin(17*theta+1.6*r) + .52*np.cos(33*theta-1.3*r)
    a = 5.38 - 1.66*(r-.58)**2 - .35*r
    a -= (dy > .75)*.72 + .34*(dx > 0)
    a += .86*streak + .34*(np.abs(dx) < .78)
    b.tone[:] = np.rint(a).clip(0, 6)
    b.tone[(dx+.93)**2+(dy-.52)**2 < .09] = 6


def fissure(b, pos):
    # A single irregular fault follows the whole keel. Two tributaries branch
    # out from the high-pressure pockets rather than restarting on each cube.
    x, y, z = np.moveaxis(pos, -1, 0)
    axis = [4, 6, 8, 9, 10, 11.5, 12.8, 14, 16.2, 17.4, 18.4, 20.2, 21.2, 22.4, 23, 24.4,
            25.1, 26.3, 27, 28.3, 29, 30.8, 31.6, 32.6, 34, 35.7, 38.1]
    river = [-.06, -.35, -.84, -.62, -.99, -1.51, -1.18, -1.77, -2.32, -2.12, -2.35,
             -2.85, -2.54, -3.07, -2.74, -2.78, -3.13, -2.81, -2.95, -2.18, -2.39,
             -1.73, -.77, -.35, 1.28, 2.99, 5.91]
    center = np.interp(x, axis, river)
    d = y-center
    offset = .07*np.sin(2.7*x+.65*y)
    r = np.abs(d+offset) * np.where(x < 32, 1., .7)
    up = np.interp(x, [6, 9, 11, 13, 15, 17.3, 20, 22, 24.6, 26.3, 28.3, 31, 34.5],
                   [-1.2, -.16, -.54, .16, .94, .4, 0, -.45, -.88, -.32, .38, .15, -.52])
    fork = np.interp(x, [5, 7.2, 9.1, 10.5, 12, 13.6, 16.5, 18, 19, 20.5, 22, 25.3, 27.3, 28.4, 30.5, 32, 34],
                     [.7, .23, .69, -.18, -.85, .1, -.4, -.76, .09, .6, -.2, -.65, .1, -.19, .64, -.3, -.77])
    width = np.interp(x, [5, 9, 11.5, 12.8, 14.8, 17, 18.7, 20, 21, 23, 24.5, 27, 28, 29, 31, 34, 38],
                      [.65, 1.02, .67, 1.33, .6, .91, 1.16, .68, 1.22, .73, .99, .72, 1.09, .62, 1.04, .78, .4])
    r /= width
    tone = np.select([r < .092, r < .19, r < .34, r < .56, r < .78], [5, 4, 3, 2, 1], 0)
    branch = np.minimum(np.abs(d-up), np.abs(d-fork))
    tone = np.maximum(tone, np.select([branch < .086, branch < .16, branch < .24], [3, 2, 1], 0))
    tone += ((abs(d-fork) < .08)&(abs(fork) < .45)&(r > .26)).astype(int)
    heat = np.interp(x, [4, 8, 10, 12, 14, 16, 18, 21, 23, 25, 26, 28, 30, 31, 34, 38],
                     [0, .2, .86, .43, .74, .33, .91, .86, .23, .36, .88, 1, .6, .96, .56, 0])
    tone += ((heat > .78)&(r < .31)).astype(int)
    tone -= ((heat < .42)&(tone > 1)).astype(int)
    b.tone[:] = tone.clip(0, 6)


def paint(bb, grip):
    faces = Faces(bb)
    tiles = {}
    for i, cube in enumerate(bb["elements"]):
        name = cube["name"]
        for side in fast.FACES:
            mat = kind(cube, side)
            b, xyz, n = faces.surface(i, side, 8 if mat in ink.EMISSIVES else 4)
            pos = xyz-grip
            if mat == IRIS:
                iris(b, pos)
            elif mat == PLASMA:
                fissure(b, pos)
            elif mat == WRAP:
                b.tone[:] = np.rint(3.2+.45*n[1]-.8*b.v+.55*b.u).clip(1, 4)
                b.tone[b.x == 0] = 1
                strokes(b, 1, CHIP)
            else:
                ao = faces.shade(i, xyz, n)
                if mat == SCALE:
                    paint_scale(b, name, side, pos, n, ao)
                elif mat == HORN:
                    paint_horn(b, name, n, ao)
                elif mat == EDGE:
                    paint_edge(b, name, side, pos, n, ao)
                else:
                    orbit_ink(b, name, pos, ao)
            tiles[i, side] = finish_face(b, mat)
    return tiles


def pack(tiles):
    # Reserve a square at the upper left for the animated material. The UVs
    # remain in pixels so a complete single-atlas export has the same islands.
    rects = {}
    for live in (True, False):
        limit = LIVE if live else N
        floor = np.zeros(limit//2, int)
        if not live:
            floor[:LIVE//2+1] = LIVE+2
        work = [k for k, t in tiles.items() if (t.material in ink.EMISSIVES) == live]
        work.sort(key=lambda k: tiles[k].size[::-1], reverse=True)
        for k in work:
            w, h = tiles[k].size
            width, height = (w+1)//2+PAD+1, h+h%2+PAD*2+2
            levels = np.lib.stride_tricks.sliding_window_view(floor, width).max(axis=1)
            left = int(levels.argmin())
            base = int(levels[left])
            if base+height > limit:
                raise ValueError(f"Increase painting area for {k}")
            floor[left:left+width] = base+height
            x, y = left*2+PAD, base+PAD
            rects[k] = [x, y, x+w, y+h]
    return rects


def padded(a):
    return np.pad(a, [(PAD, PAD+h%2) for h in a.shape[:2]]+[(0, 0)]*(a.ndim-2), mode="edge")


def atlas(bb, tiles):
    rects = pack(tiles)
    base = dict(albedo=[20, 14, 22, 255], normal=[128, 128, 255], roughness=161, metallic=0,
                height=128, emissive=[0, 0, 0])
    maps = {k:np.full((N, N)+np.shape(v), v, np.uint8) for k, v in base.items()}
    live_mask = np.zeros((N, N), np.uint8)
    gutter = np.zeros((N, N), np.uint8)
    for key, t in tiles.items():
        i, side = key
        rect = rects[key]
        x, y, r, d = rect
        live = t.material in ink.EMISSIVES
        bb["elements"][i]["faces"][side] = dict(texture=4 if live else 0, uv=rect, rotation=0)
        region = np.s_[y-PAD:d+PAD+(d-y)%2, x-PAD:r+PAD+(r-x)%2]
        gutter[region] += 1
        for k, a in t.maps.items():
            maps[k][region] = padded(a)
        if live:
            live_mask[region] = 1 if t.material == IRIS else 2
    maps["mer"] = np.dstack([maps["metallic"], maps["emissive"].max(2), maps["roughness"]])
    for k, a in maps.items():
        ink.save_channel(TEX/(k+".png"), k, a)
    maps = {k:np.asarray(Image.open(TEX/(k+".png"))) for k in maps}
    # The blue-magenta wave thickens along one section at a time. Equal
    # modulation on the two broad faces keeps the pulse coherent in a turn.
    phase = np.zeros((N, N), np.float32)
    for key, t in tiles.items():
        if t.material == PLASMA:
            x, y, r, d = rects[key]
            segment = int(bb["elements"][key[0]]["name"][-2:])
            phase[y-PAD:d+PAD+(d-y)%2, x-PAD:r+PAD+(r-x)%2] = segment*.48
    frames = np.zeros((8, N, N, 3), np.uint8)
    for i, power in enumerate(PULSE):
        for code, amount in [(1, 1+.33*(power-1)), (2, power)]:
            selected = live_mask == code
            lit = maps["emissive"][selected].astype(float)
            if code == 2:
                phase_at = phase[selected, None]
                wave = np.sin(i*math.pi/4-phase_at)+np.sin(phase_at)
                lit *= 1+.095*wave*np.array([.83, 1.08, .43])
            frames[i, selected] = np.rint(lit*amount).clip(0, 255)
    ink.save_channel(TEX/"emissive_anim.png", "emissive", frames.reshape(8*N, N, 3))
    frames = np.asarray(Image.open(TEX/"emissive_anim.png")).reshape(8, N, N, 3)
    report = ink.audit_deai_textures(tiles, uvs=rects, atlas=maps)
    report.update(padding_px=PAD, padded_overlaps=int((gutter > 1).sum()), texels_per_BB=4,
                  focal_texels_per_BB=8, flipbook_frames=8, flipbook_fps=HZ)
    counts = Counter()
    for i, frame in enumerate(frames):
        counts["emission_leaks"] += int(np.count_nonzero(frame[live_mask == 0]))
        ck, solo = ink.pixel_defects(frame, "emissive")
        counts["strip_checkers"] += ck
        counts["strip_orphans"] += solo
        for k, t in tiles.items():
            if t.material in ink.EMISSIVES:
                x, y, r, d = rects[k]
                ck, solo = ink.pixel_defects(frame[y:d, x:r], "emissive")
                counts["strip_face_checkers"] += ck
                counts["strip_face_orphans"] += solo
    report.update(counts)
    report["min_face_quiet_pct"] = min(m["min_face_quiet_pct"] for m in report["materials"].values()
                                        if "min_face_quiet_pct" in m)
    report["emission_surfaces"] = dict(Counter(t.material for t in tiles.values() if t.material in ink.EMISSIVES))
    assert not any(counts.values()) and not report["padded_overlaps"], counts
    print(f"Painted {len(tiles)} islands. Texture audit passed.", flush=True)
    return maps, frames, report


def package(bb, maps, frames, uid):
    """Two native material groups with independent UV resolutions.
    The small embedded flipbook is cropped from the full external UV sheet.
    Its alpha encodes Blockbench emission strength, not punched-out geometry.
    """
    bb["texture_groups"] = [
        dict(name=label, uuid=uid(key), is_material=(key != "sources"))
        for key, label in [("chitin", "Safi • Carapace"), ("marrow", "Safi • Living core"),
                          ("sources", "Separated channels")]]
    bb["textures"] = []

    def add(name, key, channel, pixels=None, luminous=False):
        if pixels is None:
            data = (TEX/(name+".png")).read_bytes()
            w, h = Image.open(io.BytesIO(data)).size
        else:
            buf = io.BytesIO()
            Image.fromarray(pixels).save(buf, format="PNG")
            data = buf.getvalue()
            h, w = pixels.shape[:2]
        bb["textures"].append(dict(
            name=name+".png", id=str(len(bb["textures"])), uuid=uid("map/"+name),
            path="", mode="bitmap", internal=True, visible=channel == "color" and key != "sources",
            width=w, height=h, uv_width=w, uv_height=w, file_format="png", group=uid(key),
            pbr_channel=channel, render_mode="emissive" if luminous else "default",
            fps=HZ, frame_time=2, frame_order_type="loop", frame_interpolate=False,
            source="data:image/png;base64,"+base64.b64encode(data).decode()))
    channels = dict(albedo="color", normal="normal", height="height", mer="mer")
    for k, channel in channels.items():
        add(k, "chitin", channel)
    for k, channel in channels.items():
        crop = np.repeat(maps[k][None, :LIVE, :LIVE], 8, axis=0)
        glow = frames[:, :LIVE, :LIVE]
        if k == "mer":
            crop[..., 1] = glow.max(3)
        elif k == "albedo":
            crop[..., :3] = glow
            crop[..., 3] = np.where(glow.any(3), 32, 255)
        strip = crop.reshape((8*LIVE, LIVE)+crop.shape[3:])
        add(k+"_anim", "marrow", channel, strip, k == "albedo")
    for k in ("roughness", "metallic", "emissive", "emissive_anim"):
        add(k, "sources", "color")
    payload = json.dumps(bb, ensure_ascii=False, separators=(",", ":")).encode()
    for target in (FINAL, ALIAS):
        target.write_bytes(payload)
    return fast.BBScene(FINAL)


def pose(scene, clip, f, rotation):
    quads, _ = scene.collect_quads(clip, f/FPS)
    return [(v @ rotation.T, uv, t) for v, uv, t in quads]


def project(q, w, h, margin, focus, span):
    matrix, off = pbr.camera([0, 0, 1], q, w, h, margin)
    if focus is not None:
        matrix = np.diag([w/span, -w/span, 1])
        off = np.array([w/2, h/2, 0])-focus @ matrix
    corners = np.stack([v for v, _, _ in q]) @ matrix+off
    keep = ((corners[:, :, :2].min(1) < [w, h])&(corners[:, :, :2].max(1) > 0)).all(1)
    region = [face for face, in_frame in zip(q, keep) if in_frame]
    mask, hits = pbr.raster(region, (matrix, off), w, h)
    return mask, hits, float(matrix[0, 0])


def verify(scene, maps, frames, report):
    names = Counter(c["type"] for c in scene.bb["elements"])
    dims = [np.subtract(c["to"], c["from"]) for c in scene.elements.values()]
    report.update(cubes=names["cube"], meshes=names["mesh"], min_dimension_bb=round(float(np.min(dims)), 6),
                  groups=len(scene.groups), copies_identical=FINAL.read_bytes() == ALIAS.read_bytes())
    def leaves(nodes):
        for n in nodes:
            if isinstance(n, str):
                yield n
            else:
                yield from leaves(n["children"])
    assert Counter(leaves(scene.bb["outliner"])) == Counter(scene.elements.keys())
    assert report["copies_identical"] and names["cube"] <= 430 and not names["mesh"] and np.min(dims) >= .30
    assert np.array_equal(maps["mer"], np.stack([maps["metallic"], maps["emissive"].max(2),
                                               maps["roughness"]], axis=2))
    live = scene.textures[4]["arr"].reshape(8, LIVE, LIVE, 4)
    assert np.array_equal(live[..., :3], frames[:, :LIVE, :LIVE])
    assert np.array_equal(live[..., 3] == 32, live[..., :3].any(3))
    assert np.array_equal(scene.textures[7]["arr"].reshape(8, LIVE, LIVE, 4)[..., 1], live[..., :3].max(3))
    report["clips"] = {a["name"]:dict(fps=a["snapping"], frames=FRAMES[a["name"]],
                       keys=sum(len(t["keyframes"]) for t in a["animators"].values()))
                       for a in scene.bb["animations"]}
    endpoints = {k:[scene.collect_quads(k, t)[1] for t in (0, f/FPS)] for k, f in FRAMES.items()}
    joins = [(COLD, COLD), (COLD, OPEN), (OPEN, IDLE), (OPEN, TCS), (OPEN, CLOSE), (IDLE, IDLE),
             (IDLE, TCS), (TCS, IDLE), (TCS, TCS), (IDLE, CLOSE), (TCS, CLOSE), (CLOSE, COLD)]
    errors = {a+" > "+b:float(np.max(np.abs(endpoints[a][1]-endpoints[b][0]))) for a, b in joins}
    report["joins_bb"] = errors
    report["max_join_error_bb"] = max(errors.values())
    assert max(errors.values()) == 0.
    # Only pixels visible to the camera count. Read the same map addresses as GGX.
    iris_uv = np.zeros((N, N), bool)
    for c in scene.elements.values():
        if "_iris_" in c["name"]:
            for face in c["faces"].values():
                if face["texture"] == 4:
                    x, y, r, b = face["uv"]
                    iris_uv[y:b, x:r] = True

    def sample(clip, f, view):
        q = pose(scene, clip, f, view)
        _, hits, scale = project(q, 1088, 440, 1.04, None, None)
        u, v = hits[:, 3:5].astype(int).T
        rgb = frames[f*HZ//FPS%8, v, u]
        iris = iris_uv[v, u] & rgb.any(1)
        return dict(iris_pixels=int(iris.sum()), seam_pixels=int(rgb.any(1).sum()-iris.sum()),
                    energy=round(float(((rgb/255.)**2.2).sum()/scale**2), 4))
    views = [(0, 0), (0, 180), (22, 31), (-28, 52), (34, -137), (-13, 209), (0, 88), (80, 0), (-80, 0)]
    dorm = [sample(COLD, 48, fast.matrix_zyx(x, y, 0)) for x, y in views]
    report["dormant_emitting_pixels"] = sum(x["iris_pixels"]+x["seam_pixels"] for x in dorm)
    report["dormant_views"] = len(dorm)
    stages = [(COLD, 0), (OPEN, 12), (OPEN, 20), (OPEN, 30), (IDLE, 0), (IDLE, 51), (TCS, 34), (CLOSE, 48)]
    tests = {f"{clip}/{f}":sample(clip, f, np.eye(3)) for clip, f in stages}
    report["visible_emission"] = tests
    print("Verified", len(errors), "pose joins and", len(dorm), "dormant views.", flush=True)
    assert report["dormant_emitting_pixels"] == 0 and tests[IDLE+"/51"]["iris_pixels"] == 0
    assert tests[TCS+"/34"]["energy"] > tests[IDLE+"/0"]["energy"]
    assert tests[CLOSE+"/48"]["energy"] == 0
    return report


def build(clayfile, grip, uid):
    recipes()
    clay = fast.BBScene(clayfile)
    bb = prepare(clay, uid)
    animate(bb, clay, uid)
    tiles = paint(bb, grip)
    maps, frames, report = atlas(bb, tiles)
    scene = package(bb, maps, frames, uid)
    verify(scene, maps, frames, report)
    (PRE/"deai_metrics.json").write_text(json.dumps(report, indent=2, ensure_ascii=False)+"\n")
    return scene, maps, frames


def studio(size, portrait):
    # A broad softbox reflected in a charcoal cyclorama, no texture or particles.
    y, x = np.mgrid[0:300, 0:300].astype(np.float32)/299
    if portrait:
        field = np.exp(-3.9*((x-.53)**2+.88*(y-.44)**2))
        wash = np.exp(-((x+.53*y-.68)/.35)**2 - 3.2*(y-.43)**2)
        wine = np.exp(-((x-.91)**2+(y-.72)**2)/.083)
        c = [5, 6, 13]+field[..., None]*[45, 46, 57]+wash[..., None]*[34, 39, 51]
        c += wine[..., None]*[31, 13, 15]
    else:
        field = np.exp(-2.8*((x-.50)**2+.77*(y-.35)**2))
        c = [49, 48, 61]+field[..., None]*[67, 69, 74]-y[..., None]*7
    return Image.fromarray(np.rint(c).astype(np.uint8)).resize(size, Image.Resampling.BICUBIC)


def cavity(a, y, x, depth, px):
    nx, ny, nz = a[:, 11:14].T
    occ = np.zeros(len(a), np.float32)
    edge = np.zeros_like(occ)
    h, w = depth.shape
    for j in range(10):
        angle = math.pi*j/5
        best = np.zeros_like(occ)
        for radius in (.075, .25, .68):
            r = max(1.4, radius*px)
            dx, dy = round(r*math.cos(angle)), round(r*math.sin(angle))
            dz = depth[(y+dy).clip(0, h-1), (x+dx).clip(0, w-1)]-a[:, 2]
            d2 = dz*dz+(dx*dx+dy*dy)/(px*px)
            dot = nx*(dx/px)-ny*(dy/px)+nz*dz
            best = np.maximum(best, (dot/np.sqrt(d2)-.045)/(1+.36*d2))
            if radius == .075:
                edge += np.maximum(0., -.71*math.cos(angle)-.74*math.sin(angle)+.10)*(dz < -.29)
        occ += best
    return np.maximum(.45, 1-.078*occ[:, None]), edge[:, None]


class Studio:
    def __init__(self, scene, maps, frames, grip, orient):
        self.scene, self.maps, self.frames = scene, maps, frames
        self.grip, self.orient = grip, orient

    def render(self, size, clip=IDLE, f=0, angles=(0, 0, 0), target=None, span=None,
               margin=1.07, portrait=False, aa=1, channel=None):
        view = self.orient(*angles)
        q = pose(self.scene, clip, f, view)
        w, h = (round(d*aa) for d in size)
        focus = None if target is None else view @ (self.grip+target)
        mask, hits, scale = project(q, w, h, margin, focus, span)
        bg = studio((w, h), portrait)
        maps = {**self.maps, "emissive": self.frames[f*HZ//FPS%8]}
        if channel:
            u, v = hits[:, 3:5].astype(int).T
            flat = maps[channel][v, u]
            if channel == "height":
                flat = ((flat.astype(float)-128)*13+128).clip(0, 255).astype(np.uint8)
            if channel == "emissive":
                bg = Image.new("RGB", (w, h), "#0e0a14")
            rgb = np.array(bg)
            rgb[mask] = flat[:, None] if flat.ndim == 1 else flat[:, :3]
            return Image.fromarray(rgb).resize(size, Image.Resampling.LANCZOS)
        yy, xx = np.nonzero(mask)
        depth = np.full((h, w), -999., np.float32)
        depth[mask] = hits[:, 2]
        local = np.zeros((h, w, 3), np.uint8)
        glow = np.zeros_like(local)
        camera = np.array([0., 0., 1.])
        for start in range(0, len(hits), 285000):
            part = slice(start, start+285000)
            a = hits[part]
            y, x = yy[part], xx[part]
            light, em = pbr.shade(q, a, camera, maps, np.array([650., 570., 1000.]))
            occ, edge = cavity(a, y, x, depth, scale)
            nx, ny, nz = a[:, 11:14].T
            u, v = a[:, 3:5].astype(int).T
            base = maps["albedo"][v, u, :3].astype(float)/255.
            polish = 1-maps["roughness"][v, u, None]/255.
            response = np.maximum(0, light-1.55*em)
            # Tone down pin reflections from the point-source GGX demonstration.
            # The colored return light follows the actual face normals.
            shoulder = .052+1.02*base**2
            response = response/(1+.41*response/shoulder)
            response = response*occ*[1.23, 1.16, 1.12]+.23*base**2*occ
            return_light = np.maximum(0, .86*nx-.42*ny+.08*nz)**4
            response += return_light[:, None]*polish*(.024+base**2*.65)*[1.32, .64, .43]*occ
            cool = np.maximum(0, -.78*nx+.53*ny+.11*nz)**4
            response += cool[:, None]*polish**2*[.093, .118, .16]*occ
            response += edge*polish*[.016, .022, .032]*occ
            on = em.max(1) > 0
            response[on] = 1.12*em[on]+.03*response[on]
            hot = np.maximum(response-.64, 0)
            mapped = np.minimum(response, .64)+.36*hot/(hot+.36)
            srgb = np.where(mapped <= .0031308, 12.92*mapped, 1.055*mapped**(1/2.4)-.055)
            local[y, x] = np.rint(255*srgb).clip(0, 255)
            glow[y, x] = np.rint(em*255).clip(0, 255)
        alpha = Image.fromarray(mask.astype(np.uint8)*255)
        blur = alpha.filter(ImageFilter.GaussianBlur(.92*scale)).point(lambda a:a*.33)
        k = round(.61*scale)
        bg.paste((6, 5, 15), (k, k, w+k, h+k), blur)
        bg.paste(Image.fromarray(local), mask=alpha)
        if glow.any():
            # A narrow corneal slit absorbs the iris return instead of
            # catching the same amber spill as the outward-facing lids.
            u, v = hits[:, 3:5].astype(int).T
            albedo = maps["albedo"][v, u, :3]
            pupil = (albedo == ink.RECIPES[LID].palette[:2, None, :]).all(2).any(0)
            # Visible emission only. A restrained warm reflection reaches the inner lids.
            lit = np.asarray(bg, dtype=np.float32)
            for radius, gain in [(.34, .30), (.97, .32), (2.6, .18)]:
                halo = Image.fromarray(glow).filter(ImageFilter.GaussianBlur(radius*scale))
                lit += np.asarray(halo, dtype=np.float32)*gain*(1-lit/255.)
            lit[yy[pupil], xx[pupil]] = local[yy[pupil], xx[pupil]]*.66
            bg = Image.fromarray(np.rint(lit).clip(0, 255).astype(np.uint8))
        return bg.resize(size, Image.Resampling.LANCZOS)


class Plate:
    """Shared print layout for the three inspection sheets."""
    gutter, cap, header = 8, 56, 128

    def __init__(self, font, widths, heights, subtitle):
        self.font = font
        self.widths, self.heights = widths, heights
        w = sum(widths)+self.gutter*(len(widths)+1)
        h = sum(heights)+self.header+(self.cap+self.gutter)*len(heights)
        self.image = Image.new("RGB", (w, h), "#14131d")
        self.draw = ImageDraw.Draw(self.image)
        self.label = font("DIN Alternate Bold.ttf", 30)
        self.small = font("DIN Alternate Bold.ttf", 26)
        self.draw.text((35, 61), "Safi’s Shatterblade", font=font("Georgia.ttf", 61),
                       fill="#f9efe2", anchor="lm")
        self.draw.text((w-38, 65), "06   /   GREAT SWORD      •      "+subtitle,
                       font=self.label, fill="#dcb583", anchor="rm")

    def put(self, row, col, label, note, picture):
        x = sum(self.widths[:col])+self.gutter*(col+1)
        y = self.header+sum(self.heights[:row])+row*(self.cap+self.gutter)
        w = self.widths[col]
        self.draw.rectangle((x, y, x+w-1, y+self.cap-1), fill="#302b36")
        self.draw.rectangle((x, y+14, x+5, y+self.cap-14), fill="#e7ad62")
        self.draw.text((x+26, y+27), label, font=self.label, fill="#f8f0e6", anchor="lm")
        self.draw.text((x+w-27, y+27), note, font=self.small, fill="#ddd0c4", anchor="rm")
        self.image.paste(picture, (x, y+self.cap))

    def save(self, name):
        self.image.save(PRE/name)
        print("Rendered", name, flush=True)


def portrait(st):
    # The portrait has its own full-bleed camera, with no sheet typography.
    hero = st.render((1800, 2520), f=34, angles=(22, -7, 112), portrait=True, margin=1.10, aa=1.32)
    hero.save(PRE/"pbr_hero.png")
    print("Rendered pbr_hero.png", flush=True)


def showcase(st, font):
    table = Plate(font, [1440]*2, [554, 626, 970, 770], "AWAKENED ARMAMENT")
    shots = [
        ("DORMANT", "CLOSED SHUTTERS", dict(clip=COLD)),
        ("AWAKENED", "OPEN CARAPACE", dict(f=34)),
        ("REVERSE FACE", "NORTH", dict(angles=(180, 0, 0), f=12)),
        ("SPINE", "REAR THREE-QUARTER", dict(angles=(-149, 52, 14), f=12)),
        ("OBSIDIAN GUARD", "AMBER IRIS", dict(angles=(-12, 10, -9), target=(2.65, .48, 0), span=33.5, f=7)),
        ("DORSAL PLATES", "BIOENERGY FISSURE", dict(angles=(10, 12, 6), target=(21.55, 0, 0), span=21.7, f=34)),
        ("CLAW POMMEL", "CHARRED LEATHER", dict(angles=(-19, 17, 17), target=(-15.8, -.85, 0), span=17.8)),
        ("HOOK", "FORGED CHITIN", dict(angles=(14, -12, -19), target=(31.7, .1, 0), span=32, f=34)),
    ]
    for i, (label, detail, opts) in enumerate(shots):
        r, c = divmod(i, 2)
        table.put(r, c, label, detail, st.render((1440, table.heights[r]), aa=1.24, **opts))
    table.save("showcase_sheet.png")


def progression(st, font):
    table = Plate(font, [1320, 514], [554]*6, "AWAKENING    /    24 FPS")
    samples = [("DORMANT", COLD, 0), ("UNSEALING", OPEN, 15), ("AWAKENED", IDLE, 34),
               ("BLINK", IDLE, 51), ("TRUE CHARGED SLASH", TCS, 34), ("RESEALED", CLOSE, 48)]
    for row, (caption, clip, f) in enumerate(samples):
        full = st.render((1320, 554), clip, f, span=69.5, target=(11.55, -1.26, 0), aa=1.25)
        table.put(row, 0, f"{row+1:02d}    {caption}", clip, full)
        # Follow the orbital centre during recoil without rotating the camera.
        root = st.scene.clips[clip]["shatterblade"]
        turn = fast.eval_channel(root["rotation"], f/FPS, [0, 0, 0])
        lift = fast.eval_channel(root["position"], f/FPS, [0, 0, 0])
        target = fast.matrix_zyx(*turn) @ (st.grip+[2.26, 0, 0])+lift-st.grip
        eye = st.render((514, 554), clip, f, span=10.35, target=target, aa=1.36)
        table.put(row, 1, "ORBIT", f"FRAME  {f:02d}", eye)
    table.save("morph_strip.png")


def channels(st, font):
    table = Plate(font, [1200, 1200], [464]*4, "PBR    /    SURFACE CHANNELS")
    labels = [("ALBEDO", "sRGB", "albedo"), ("NORMAL", "TANGENT  +Y", "normal"),
              ("HEIGHT", "13×  AROUND 128", "height"), ("ROUGHNESS", "LINEAR", "roughness"),
              ("METALLIC", "LINEAR", "metallic"), ("EMISSION", "FRAME 00", "emissive"),
              ("MER", "METALLIC   /   EMISSION   /   ROUGHNESS", "mer"),
              ("SHADED", "GGX    /    AWAKENED", None)]
    for i, (title, note, ch) in enumerate(labels):
        r, c = divmod(i, 2)
        picture = st.render((1200, 464), channel=ch, aa=1.25)
        table.put(r, c, title, note, picture)
    table.save("pbr_channels_sheet.png")


def finish(clayfile, grip, uid, orient, font):
    scene, maps, frames = build(clayfile, grip, uid)
    studio_view = Studio(scene, maps, frames, grip, orient)
    portrait(studio_view)
    showcase(studio_view, font)
    progression(studio_view, font)
    channels(studio_view, font)
