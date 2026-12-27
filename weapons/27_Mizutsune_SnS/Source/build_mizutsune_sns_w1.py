#!/usr/bin/python3
"""Kurenawi Ougi • W1. Run with Python 3, NumPy and Pillow.

The fan opens in Edit mode. Its two pose clips are also the endpoints of
fan_fold. The plate is rendered from the saved Blockbench file.
"""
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
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "_inputs"))
import preview_bbmodel_fast as preview

MODEL = ROOT / "Model/Mizutsune_SnS_W1.bbmodel"
SHEET = ROOT / "Preview/w1_silhouette_sheet.png"
PLUM, RED, PINK, PEARL, GOLD, INK = range(6)
PALETTE = ("#71204F", "#C72749", "#F9A8BE", "#FFF6E8", "#E3AC59", "#301D3F")
PIN, WRIST = (0, 14, 0), (-19.5, 10.65, 0)
OPEN, CLOSED, FOLD = "fan_open", "fan_folded_blade", "fan_fold"
RIBS = range(-8, 9)
ZERO = (0, 0, 0)


def uid(path):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "mizutsune/sns/w1/" + path))


def vec(values):
    return [round(float(x), 6) for x in values]


def turn(x, y, degrees):
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return x*c - y*s, x*s + y*c


def palette_texture():
    # One shared, opaque swatch per colour. Leave an inset around each UV.
    im = Image.new("RGB", (48, 8))
    for i, color in enumerate(PALETTE):
        im.paste(color, (8*i, 0, 8*i+8, 8))
    data = io.BytesIO()
    im.save(data, "PNG")
    return dict(name="Kurenawi_W1_palette.png", id="0", uuid=uid("flat"),
                width=48, height=8, uv_width=48, uv_height=8, file_format="png",
                path="", internal=True, visible=True, render_mode="default",
                source="data:image/png;base64," + base64.b64encode(data.getvalue()).decode())


class Sculpt:
    """All pivots and cube centres are given relative to the pin or wrist."""
    def __init__(self):
        self.elements = []
        self.groups = []
        self.outliner = []
        self.children = {}
        self.offset = {}

    def bone(self, name, parent=None, pivot=ZERO, angle=0, base=None):
        self.offset[name] = base if parent is None else self.offset[parent]
        origin = vec(np.add(self.offset[name], pivot))
        self.groups.append(dict(name=name, uuid=uid(name), origin=origin,
                                rotation=[0, 0, angle], autouv=0, export=True,
                                visibility=True, isOpen=False, locked=False))
        nodes = self.outliner if parent is None else self.children[parent]
        self.children[name] = []
        nodes.append(dict(uuid=uid(name), isOpen=False, children=self.children[name]))
        return name

    def block(self, bone, name, color, center, size, z=0, y=0, x=0):
        ctr = np.add(self.offset[bone], center)
        d = np.array(size) * 0.5
        key = uid(f"{bone}/{name}")
        u = color * 8
        faces = {face: dict(uv=[u+1, 1, u+7, 7], texture=0) for face in preview.FACES}
        self.elements.append({"name": name, "type": "cube", "uuid": key,
                              "from": vec(ctr-d), "to": vec(ctr+d), "origin": vec(ctr),
                              "rotation": vec((x, y, z)), "color": color, "faces": faces,
                              "box_uv": False, "autouv": 0, "visibility": True, "export": True})
        self.children[bone].append(key)

    def write(self):
        model = dict(meta=dict(format_version="5.0", model_format="free", box_uv=False),
                     name="Kurenawi Ougi • Mizutsune SnS W1", model_identifier="mizutsune_sns_w1",
                     resolution=dict(width=48, height=8), elements=self.elements, groups=self.groups,
                     outliner=self.outliner, textures=[palette_texture()],
                     animations=[clip(OPEN, [0]), clip(CLOSED, [1]),
                                 clip(FOLD, [0, .15, .5, .85, 1])])
        MODEL.parent.mkdir(exist_ok=True)
        MODEL.write_text(json.dumps(model, ensure_ascii=False, indent=2), encoding="utf-8")


def blossom(s, bone, center, radius, twist, depth, color=PINK):
    """Five solid petals share a gold seed. The fan inlays show through both faces."""
    x, y, z = center
    for j in range(5):
        a = twist + j*72
        dx, dy = turn(0, .57*radius, a)
        s.block(bone, f"petal_{j+1}", color, (x+dx, y+dy, z),
                (.58*radius, .86*radius, depth), a+4)
    s.block(bone, "pollen", GOLD, center, (.53*radius, .53*radius, depth+.2), twist+45)


def hilt(s, fan):
    b = s.bone("tsuka", fan, (0, -4.25, 0))
    put = s.block
    put(b, "wrapped_grip", RED, (0, -4.25, 0), (1.42, 6.42, 1.33))
    put(b, "cord_core", PLUM, (0, -4.25, 0), (1.65, 6.45, .94))
    for i in range(6):
        put(b, f"braid_{i+1}", INK, (0, -1.93-i*.92, 0), (.54, .54, 1.45), 45)
    put(b, "fuchi", INK, (0, -1.15, 0), (1.84, .65, 1.72))
    put(b, "tsuba", GOLD, (0, -.72, 0), (3.76, .55, 2.15))
    put(b, "tsuba_core", PLUM, (0, -.36, 0), (3.1, .51, 2.35))
    for side in (-1, 1):
        put(b, f"quillon_{side}", GOLD, (side*1.91, -.43, 0), (.98, .72, 1.5), side*31)
    put(b, "kashira_band", GOLD, (0, -7.38, 0), (1.86, .53, 1.66))
    put(b, "kashira", INK, (0, -7.9, 0), (2.02, .72, 1.75))
    put(b, "pommel", GOLD, (0, -8.32, 0), (1.44, .51, 1.36))
    put(b, "pommel_jewel", PINK, (0, -7.94, 0), (.66, .66, 1.85), 45)

    b = s.bone("kaname", fan)
    put(b, "pivot_seat", INK, (0, .27, 0), (2.38, 2.38, 2.65), 45)
    put(b, "gilded_pin", GOLD, (0, 0, 0), (1.88, 1.88, 2.68), 45)
    put(b, "boss", GOLD, (0, 0, 0), (1.94, 1.94, 2.67))
    put(b, "lacquer", RED, (0, 0, 0), (1.18, 1.18, 2.85), 45)
    put(b, "pin_pearl", PEARL, (0, 0, 0), (.74, .74, 3.02), 45)


def rib_names(i):
    n = f"{i+9:02d}"
    return "fan_rib_"+n, "pleat_"+n, "kissaki_"+n


def sensu(s):
    fan = s.bone("fan_root", pivot=(0, -4.25, 0), base=PIN)
    hilt(s, fan)
    put = s.block
    flowers = {-6: (13.6, .96, 20), -3: (11.5, .83, 39), -1: (14.3, 1.22, 7),
               2: (12.7, 1.09, 27), 6: (14.1, 1.18, 48)}
    buds = {-7: (11.7, -24), -5: (14.75, 38), -2: (12.7, -33), 0: (13.3, 32),
            3: (14.2, -38), 5: (12.15, 45), 7: (12.82, -21)}
    for i in RIBS:
        rib, leaf, end = rib_names(i)
        s.bone(rib, fan, angle=9*i)
        # The round paper throat stops short of the silk, leaving actual windows.
        put(rib, "gold_stick", GOLD, (0, 4.45, 0), (.39, 8.95, .74))
        put(rib, "ivory_throat", PEARL, (0, 3.22, 0), (1.04, 5.89, 1.1))
        put(rib, "sakura_binding", PINK, (0, 5.61, 0), (.97, .39, 1.18))
        put(rib, "gold_binding", GOLD, (0, 6.08, 0), (1.05, .32, 1.16))
        if i == 0:
            put(rib, "heart", GOLD, (0, 3.45, 0), (1.54, 1.54, 1.46), 45)
            put(rib, "leaf", GOLD, (.19, 4.23, 0), (.51, 1.46, 1.36), -23)
            put(rib, "leaf_sprout", GOLD, (-.34, 3.94, 0), (.39, .89, 1.32), 30)
            put(rib, "inner_heart", RED, (0, 3.45, 0), (.88, .88, 1.61), 45)

        # The two canted planes form a ridge. The two guard sticks need half a bay.
        s.bone(leaf, rib, (0, 8.15, 0))
        for side in (-1, 1):
            if i*side == -8:
                continue
            put(leaf, f"silk_{side}", PLUM, (side*.455, 12.28, 0),
                (1.38, 8.0, .54), -side*4.37, side*23)
        put(leaf, "pleat_foot", INK, (0, 8.55, .02), (1.44, .68, .92))
        put(leaf, "gold_ridge", GOLD, (0, 10.96, .08), (.32, 5.9, 1.08))
        if i in flowers:
            r, size, angle = flowers[i]
            blossom(s, leaf, (0, r, .02), size, angle, 1.34)
        if i in buds:
            r, angle = buds[i]
            put(leaf, "falling_petal", PINK, (.25, r, .04), (.54, 1.09, 1.32), angle)

        # Overlapping swept rhombi leave an actual scallop on the silhouette.
        s.bone(end, leaf, (0, 15.72, 0))
        put(end, "trailing_band", RED, (0, 16.22, -.03), (2.66, 1.28, 1.16), -5)
        put(end, "hem", INK, (0, 16.96, .01), (2.79, .79, 1.23), -5)
        put(end, "fin", INK, (.22, 17.49, 0), (2.03, 2.52, .77), -44)
        put(end, "petal", PLUM, (.14, 17.46, .01), (1.49, 2.18, .95), -44)
        if abs(i) == 8:
            # A pair of pale outer sticks becomes the spine and edge when shut.
            side = -1 if i > 0 else 1
            put(rib, "oyabone", PEARL, (.025*side, 4.5, 0), (1.87, 8.51, 1.41))
            put(rib, "rail", GOLD, (.95*side, 4.38, 0), (.36, 8.36, 1.5))
            put(leaf, "lower_edge", PEARL, (.16*side, 10.34, 0), (1.8, 4.82, 1.37))
            put(leaf, "upper_edge", PINK, (.34*side, 13.37, 0), (1.44, 3.56, 1.45), -side*8)
            put(leaf, "edge_seam", GOLD, (1.04*side, 11.83, 0), (.35, 7.69, 1.54), -side*2.8)
            put(end, "guard_tip", INK, (.69*side, 17, 0), (.83, 2.79, .91), -side*6)
            put(leaf, "lacquer_spine", PLUM, (-.44*side, 13.92, 0), (1.02, 4.08, 1.4), side*6)
            put(leaf, "edge_petal", PEARL, (.18*side, 11.9, 0), (.57, 1.3, 1.56), -side*41)
            if i == -8:
                point = s.bone("blade_point", leaf, (0, 17, 0))
                put(point, "tip_heel", INK, (.27, 14.58, 0), (2.16, 4.25, .88), -5)
                put(point, "blade_silk", PLUM, (.29, 15.05, 0), (1.69, 4.25, 1.49), -6)
                put(point, "point", PLUM, (.55, 17.04, 0), (1.11, 2.24, .98), -21)
                put(point, "honed_tip", PINK, (1.16, 16.22, 0), (.38, 4.14, 1.58), -5)
                put(point, "kissaki", PINK, (1.387, 18.05, 0), (.32, 1.6, .66), -10)
                put(point, "tip_bevel", PLUM, (1.01, 17.86, 0), (.54, 1.87, .64), -31)
                put(point, "scale", RED, (-.61, 14.7, 0), (.71, 2.13, 1.18), -33)
                put(point, "scale_tip", INK, (-.45, 15.79, 0), (.79, 1.92, 1.24), -32)
            else:
                put(leaf, "cord_eye", GOLD, (-1, 10.9, 0), (1.03, 1.03, 1.83), 45)
                tassel(s, leaf, "fan", (-1.15, 10.9, .31), -72, 1.0)


def tassel(s, parent, name, start, angle, length):
    """Cord, head and brush have separate load points. Local down is -Y."""
    x, y, z = start
    cord = s.bone(name+"_cord", parent, start, angle)
    head = s.bone(name+"_knot", cord, (x, y-1.5*length, z))
    silk = s.bone(name+"_tassel", head, (x, y-2.66*length, z))

    def piece(bone, label, color, dx, dy, dz, w, h, d, a=0):
        s.block(bone, label, color, (x+dx, y+dy*length, z+dz), (w, h*length, d), a)

    piece(cord, "anchor", INK, 0, -.24, 0, .62, .81, .62, 24)
    piece(cord, "silk_loop", RED, 0, -.99, 0, .42, 1.43, .44)
    piece(head, "knot", GOLD, 0, -1.72, 0, .88, .88, .85, 45)
    piece(head, "ribbon", PLUM, 0, -2.34, 0, 1.05, .67, .98)
    piece(head, "binding", GOLD, 0, -2.65, 0, 1.19, .42, 1.07)
    piece(silk, "hank", RED, 0, -4.34, 0, 1.09, 3.5, .94)
    for sign in (-1, 1):
        piece(silk, f"flare_{sign}", RED, .54*sign, -4.62, 0,
              .55, 3.68-.3*sign, .74, 7*sign)
    piece(silk, "silk_fold", PLUM, -.43, -4.7, .33, .32, 3.29, .32, -8)
    piece(silk, "tucked_silk", PLUM, -.28, -5.38, -.11, .83, 2.17, .83, -9)
    piece(silk, "loose_ends", RED, .46, -6.04, .02, .68, 1.11, .8, -13)


def bracelet(s):
    root = s.bone("bracelet_root", base=WRIST)
    cuff = s.bone("wrist_cuff", root)
    beads = s.bone("prayer_beads", root)
    put = s.block
    # A slim polygonal bangle sits behind the threaded beads. Its inner faces
    # lie on tangents to a circle of radius 2.8. No bar crosses the channel.
    for i in range(12):
        a = 30*i
        x, y = turn(0, 3.03, a)
        put(cuff, f"lining_{i}", INK, (x, y, -.79), (1.77, .46, 1.21), a)
        if i in (0, 1, 2, 3, 9, 10, 11):
            u, v = turn(0, 3.10, a)
            put(cuff, f"rim_{i}", GOLD, (u, v, -1.35), (1.85, .52, .41), a)
        u, v = turn(0, 3.79, a+15)
        put(beads, f"thread_{i}", RED, (u, v, 0), (1.08, .52, .64), a+15)
        put(beads, f"spacer_{i}", GOLD, (u, v, 0), (.32, .91, .81), a+15)
        if i == 0:
            continue
        # Three stepped caps give the beads the same profile on all three axes.
        x, y = turn(0, 3.93, a)
        color = PINK if i in (2, 5, 7, 10) else PEARL
        name = f"bead_{i:02d}_"
        put(beads, name+"body", color, (x, y, 0), (1.3, 1.3, 1.3), a)
        put(beads, name+"crown", color, (x, y, 0), (.88, .88, 1.78), a)
        put(beads, name+"meridian", color, (x, y, 0), (1.78, .88, .88), a)
        put(beads, name+"shoulder", color, (x, y, 0), (.88, 1.78, .88), a)

    crest = s.bone("sakura_medallion", root, (0, 4.37, 0))
    put(crest, "bridge", GOLD, (0, 3.8, -.12), (2.91, 1.38, 1.32))
    put(crest, "setting", GOLD, (0, 4.41, 0), (2.38, 2.38, 1.51))
    put(crest, "setting_bevel", GOLD, (0, 4.41, 0), (2.22, 2.22, 1.48), 45)
    put(crest, "cloisonne", PLUM, (0, 4.41, 0), (1.97, 1.97, 1.67))
    put(crest, "cloisonne_bevel", PLUM, (0, 4.41, 0), (1.89, 1.89, 1.66), 45)
    blossom(s, crest, (0, 4.41, 0), 1.17, 0, 1.93)
    put(crest, "dewdrop", PEARL, (0, 4.41, 0), (.39, .39, 2.27), 32)

    knot = s.bone("bracelet_bow", root, (0, -4.79, .14))
    for side in (-1, 1):
        put(knot, f"loop_{side}", RED, (.83*side, -4.92, .18),
            (1.61, .65, .71), side*20)
        put(knot, f"fold_{side}", PLUM, (.74*side, -5.23, .06),
            (1.31, .49, .59), side*33)
        put(knot, f"ribbon_{side}", RED, (.64*side, -5.77, .03),
            (.47, 1.9, .55), side*29)
    put(knot, "tie", GOLD, (0, -5.06, .22), (.89, .89, 1), 45)
    tassel(s, knot, "bracelet", (0, -5.15, .21), 6, .79)


def pose(f):
    """Use the same sticks for the entire stroke. Z separation stacks the
    layers on the pin. Two distal pivots put the sweep into the cutting edge.
    """
    tracks = {}

    def rotate(bone, z, y=0, x=0):
        tracks[(bone, "rotation")] = (x, y, z)

    tilt = 60*f
    swing = math.sin(math.pi*f)
    rotate("fan_root", tilt, 6*f, f)
    rotate("bracelet_root", -11*f, 27*f, 11*f)
    tracks["bracelet_root", "position"] = (-1.8*f, -1.8*f, 3.6*f)
    for i in RIBS:
        rib, leaf, end = rib_names(i)
        t = i/8
        base = .4*t
        mid = -7.5-.3*t
        tip = -15-.7*t
        rotate(rib, f*(base-9*i))
        tracks[rib, "position"] = (0, 0, (.34*t + .24*t**9)*f)
        rotate(leaf, f*(mid-base))
        rotate(end, f*(tip-mid), 31*swing)
        tracks[end, "position"] = (0, -(.65+.24*t)*f, -(.30*t+.23*t**9)*f)
    rotate("blade_point", -9.5*f)
    tracks["blade_point", "position"] = (.05*f, 2.5*f, .58*f)
    # The fan pendant hangs from the left guard stick, not from the hilt.
    rotate("fan_cord", 72*f-tilt+7.8*f-13*swing)
    rotate("fan_knot", 7*swing+6*f)
    rotate("fan_tassel", 13*swing-11*f)
    rotate("bracelet_cord", 8*f+10*swing)
    rotate("bracelet_knot", 3*f-8*swing)
    rotate("bracelet_tassel", -8*f-12*swing)
    return tracks


def clip(name, values):
    animators = {}
    for index, fraction in enumerate(values):
        time = index / max(1, len(values)-1)
        for (bone, channel), xyz in pose(fraction).items():
            animator = animators.setdefault(uid(bone), dict(name=bone, type="bone", keyframes=[]))
            animator["keyframes"].append(dict(uuid=uid(f"{name}/{bone}/{channel}/{index}"),
                                              channel=channel, time=time, interpolation="linear",
                                              data_points=[dict(zip("xyz", map(str, vec(xyz))))]))
    return dict(name=name, uuid=uid(name), snapping=8, override=False, length=1,
                loop="hold", animators=animators)


def build():
    s = Sculpt()
    sensu(s)
    bracelet(s)
    s.write()


def font(size, serif=False):
    mac = Path("/System/Library/Fonts")
    if serif:
        paths = [(mac/"Supplemental/Baskerville.ttc", 0), ("DejaVuSerif.ttf", 0)]
    else:
        paths = [(mac/"Avenir Next.ttc", 2), ("DejaVuSans.ttf", 0)]
    for path, face in paths:
        try:
            return ImageFont.truetype(str(path), size, index=face)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def assembly(scene, part, animation, time=0):
    """Isolate a root for the orthographic plates, keeping the saved pose."""
    roots = scene.bb["outliner"]
    if part:
        scene.bb["outliner"] = [node for node in roots if scene.groups[node["uuid"]]["name"] == part]
    try:
        return scene.collect_quads(animation, time)
    finally:
        scene.bb["outliner"] = roots


def render_sheet(scene):
    paper, text, brass = "#252734", "#F9F2E7", "#E7B96B"
    sheet = Image.new("RGB", (3600, 2340), paper)
    draw = ImageDraw.Draw(sheet)
    title = "Kurenawi Ougi"
    display = font(102, True)
    if display.getlength(title) > 710:
        display = font(88, True)
    draw.text((39, 94), title, text, display, anchor="lm")
    draw.line((785, 55, 785, 133), fill=brass, width=3)
    draw.text((835, 97), "27    /    MIZUTSUNE     •     SWORD & SHIELD", text, font(35), anchor="lm")
    draw.text((3032, 97), "W1     /     SILHOUETTE   +   FLAT PALETTE", text, font(33), anchor="rm")
    for i, color in enumerate(PALETTE):
        x = 3090 + 81*i
        draw.rectangle((x, 62, x+68, 130), fill=color, outline="#717281", width=1)

    rest = assembly(scene, "fan_root", OPEN)
    wrist = assembly(scene, "bracelet_root", OPEN)
    fold = assembly(scene, "fan_root", FOLD, .5)
    combat = assembly(scene, None, CLOSED)

    def tile(index, name, geom, view, rect, gain=1.19):
        x, y, w, h = rect
        # A neutral exposure adjustment compensates for the dim rear fill.
        # Use a reserved background value so every tile has the same paper.
        spec = dict(view=view, res=(w, h), margin=1.095, ortho=True)
        image = preview.rasterize_scene(scene, *geom, spec, bg_rgb=(0, 0, 0))
        ramp = [min(255, round(k*gain)) for k in range(1, 256)]
        image = image.point([n for c in (151, 165, 179) for n in [c]+ramp])
        sheet.paste(image, (x, y))
        draw.text((x+6, y+h+40), f"{index:02}", brass, font(29), anchor="lm")
        draw.text((x+74, y+h+40), name, text, font(30), anchor="lm")

    tile(1, "Open fan   /   Three-quarter", rest, [.63, .36, 1], (36, 178, 1284, 1140))
    tile(2, "Mid-fold   /   50%", fold, [.39, .24, 1], (1338, 178, 892, 1140))
    tile(3, "Drawn stance   /   Folded blade and bracelet", combat, [.16, .21, 1],
         (2248, 178, 1316, 1140))
    tile(4, "Fan front   /   +Z", rest, "south", (36, 1410, 1096, 830))
    tile(5, "Fan rear   /   −Z", rest, "north", (1150, 1410, 1096, 830), 1.56)
    tile(6, "Edge", rest, "east", (2264, 1410, 214, 830))
    tile(7, "Prayer beads", wrist, [.57, .28, 1], (2496, 1410, 525, 830))
    tile(8, "Wrist channel   /   −Z", wrist, "north", (3039, 1410, 525, 830), 1.56)
    SHEET.parent.mkdir(exist_ok=True)
    sheet.save(SHEET)


def report(scene):
    elements = scene.bb["elements"]
    smallest = min(min(np.subtract(e["to"], e["from"])) for e in elements)
    print(f"{len(elements)} cubes, {len(scene.groups)} bones, {smallest:.3f} BB minimum")
    for part, name in (("fan_root", OPEN), ("fan_root", CLOSED), ("bracelet_root", OPEN),
                       (None, OPEN), (None, CLOSED)):
        _, points = assembly(scene, part, name)
        dims = " × ".join(f"{n:.3f}" for n in np.ptp(points, axis=0))
        print(f"{part or 'pair'} / {name}   {len(points)//8} cubes   {dims} BB")
    _, blade = assembly(scene, "fan_root", CLOSED)
    rotation = preview.eval_channel(scene.clips[CLOSED]["fan_root"]["rotation"], 0, ZERO)
    grip_axis = preview.matrix_zyx(*rotation)[:, 1]
    print(f"Folded length along grip axis   {np.ptp(blade @ grip_axis):.3f} BB")


if __name__ == "__main__":
    build()
    model = preview.BBScene(MODEL)
    render_sheet(model)
    report(model)
