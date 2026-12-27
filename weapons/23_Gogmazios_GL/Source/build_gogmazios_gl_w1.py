#!/usr/bin/python3
"""Auguring Omen • W1. Run with /usr/bin/python3 on this workstation (NumPy + Pillow).

The lance points up in Edit, with its cutting edge on +X. The shield faces +Z.
Static swatches and simple travel keys are intentional at this review stage.
"""
import base64
import io
import json
import math
import sys
import uuid
from pathlib import Path

import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "Model" / "Gogmazios_GL_W1.bbmodel"
SHEET = ROOT / "Preview" / "w1_silhouette_sheet.png"
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "_inputs"))
from preview_bbmodel_fast import BBScene, FACES, matrix_zyx, rasterize_scene

INK, INDIGO, EDGE, BRASS, HIDE, FIRE = range(6)
COLORS = {
    "oiled_iron": "#252632", "abyss_indigo": "#314277", "iron_edge": "#626878",
    "tarnished_gold": "#a07a4b", "charred_leather": "#4e4045", "fire_blast": "#ef591a"
}
O = (0, 0, 0)
IDENTITY = np.eye(3)
SHIELD = np.array([-10., 20., 0.])
GUN = np.array([10., 0., 0.])
GRIP = (0, 3.2, -4.42)
HAND = (1.0, 11.65, 0)
AXLE = (4.35, 23.65, 0)
OPEN = 41
VENT_OPEN = 51
INDEX = 60
TRAVEL = 12
RADIUS = 6.53
PITCH = 2 * RADIUS * math.tan(math.pi / 12)


def uid(label):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "mh23/auguring-omen/w1/" + label))


def xyz(value):
    return np.round(value, 6).tolist()


def rx(a):
    return matrix_zyx(a, 0, 0)


def ry(a):
    return matrix_zyx(0, a, 0)


def rz(a):
    return matrix_zyx(0, 0, a)


def euler(r):
    """Bake each construction frame into a cube in Blockbench's ZYX convention."""
    y = math.asin(np.clip(-r[2, 0], -1., 1.))
    if abs(math.cos(y)) < 1e-7:
        x, z = math.atan2(-r[1, 2], r[1, 1]), 0.
    else:
        x, z = math.atan2(r[2, 1], r[2, 2]), math.atan2(r[1, 0], r[0, 0])
    return xyz(np.degrees([x, y, z]))


def swatches():
    textures = []
    for i, (name, color) in enumerate(COLORS.items()):
        png = io.BytesIO()
        Image.new("RGB", (16, 16), color).save(png, "PNG")
        textures.append(dict(name=name + ".png", id=str(i), uuid=uid(name),
                             path="", internal=True, visible=True, file_format="png",
                             width=16, height=16, uv_width=16, uv_height=16,
                             render_mode="emissive" if i == FIRE else "default",
                             source="data:image/png;base64," + base64.b64encode(png.getvalue()).decode()))
    return textures


class Model:
    def __init__(self):
        self.elements, self.groups, self.roots, self.animations = [], [], [], []

    def bone(self, name, base, pivot=O, parent=None):
        self.groups.append(dict(name=name, uuid=uid(name), origin=xyz(base + pivot),
                                rotation=O, export=True, visibility=True, autouv=0))
        children = []
        (self.roots if parent is None else parent.children).append(
            dict(uuid=uid(name), isOpen=False, children=children))
        return Frame(self, children, base)

    def pose(self, name, tracks):
        animators = {}
        for bone, channel, start, stop in tracks:
            tr = animators.setdefault(uid(bone), dict(name=bone, type="bone", keyframes=[]))
            for time, value in enumerate((start, stop)):
                tr["keyframes"].append(dict(
                    uuid=uid(f"{name}/{bone}/{channel}/{time}"), channel=channel,
                    time=time, interpolation="linear", data_points=[dict(zip("xyz", map(str, xyz(value))))]))
        self.animations.append(dict(name=name, uuid=uid(name), snapping=1, override=True,
                                    length=1, loop="hold", animators=animators))

    def export(self):
        project = dict(meta=dict(format_version="5.0", model_format="free", box_uv=False),
                       name=MODEL.stem, model_identifier="gogmazios_gl_w1",
                       resolution=dict(width=16, height=16), textures=swatches(),
                       elements=self.elements, groups=self.groups, outliner=self.roots,
                       animations=self.animations)
        MODEL.parent.mkdir(exist_ok=True)
        MODEL.write_text(json.dumps(project, indent=2), encoding="utf-8")


class Frame:
    """Local drawing axes. Only explicitly named bones become groups."""
    def __init__(self, model, children, origin, axes=IDENTITY):
        self.model, self.children, self.origin, self.axes = model, children, origin, axes

    def at(self, point=O, turn=IDENTITY):
        return Frame(self.model, self.children, self.origin + self.axes @ point, self.axes @ turn)

    def box(self, label, point, size, color, turn=IDENTITY, **faces):
        c = self.origin + self.axes @ point
        h = np.asarray(size) / 2
        name = f"{label}_{len(self.model.elements)+1:03}"
        cube = dict(name=name, uuid=uid(name), type="cube", origin=xyz(c), rotation=euler(self.axes @ turn),
                    box_uv=False, autouv=0, color=color, visibility=True, export=True,
                    faces={f: dict(uv=[1, 1, 15, 15], texture=faces.get(f, color)) for f in FACES})
        cube["from"], cube["to"] = xyz(c - h), xyz(c + h)
        self.model.elements.append(cube)
        self.children.append(cube["uuid"])

    def disk(self, name, radius, back, front, mat, sides=8, **faces):
        """Solid regular polygon along local Z. Stagger the coplanar end faces slightly."""
        chord = 2 * radius * math.tan(math.pi / sides)
        for i in range(sides // 2):
            self.box(name, (0, 0, (back + front) / 2),
                     (2 * radius, chord, front - back - i * .006),
                     mat, rz(i * 360 / sides), **faces)

    def shaft(self, name, radius, a, b, mat, sides=8, **faces):
        self.at(turn=rx(-90)).disk(name, radius, a, b, mat, sides, **faces)


def shield_bowl(frame):
    # A straight cut through the right rim leaves a saddle for the lance.
    frame.disk("shield_back", 8.91, -.96, 1.03, INK, 16, north=INDIGO)
    for i in range(16):
        station = frame.at(turn=rz(i * 22.5))
        station.box("domed_plate", (6.29, 0, 1.44), (6.24, 3.56, 1.24),
                    INDIGO, ry(23))
        if i == 0:
            continue
        depth = (0, .08, -.05, .04, -.10, .02, .09, -.03)[i % 8]
        station.box("forged_rim", (9.52 + depth / 2, 0, -.09), (1.83 + depth, 4.19, 3.04 + depth),
                    INK, east=EDGE, north=EDGE)
        station.box("hammered_lip", (9.54, 0, 1.32 + depth / 2),
                    (1.68, 4.03, .68), EDGE, ry(17), east=INK, west=INK)
    frame.disk("dome_crown", 4.38, .85, 3.26, INDIGO, 12)
    frame.box("lance_rest", (8.76, 0, -.03), (.46, 4.04, 2.58), HIDE)
    for side in (-1, 1):
        frame.box("saddle_jaw", (9.48, side * 1.92, .05), (1.68, .6, 3.41),
                  BRASS, rz(side * 11))


def shield_boss(frame, x, y, tilt, rune):
    # Tilt each drum into the curve, sinking a wide foot through the shell.
    r = math.hypot(x, y)
    a = math.degrees(math.atan2(y, x))
    seat = 3.26 if r < 4.36 else 1.44 + .62 / math.cos(math.radians(23)) + (6.29-r)*.4245
    drum = frame.at((x, y, seat), rz(a) @ ry(tilt) @ rz(-a))
    drum.box("boss_foot", (0, 0, -.05), (2.24, 2.24, 1.68), INK, rz(45))
    drum.disk("rune_drum", 1.68, .36, 2.04, EDGE, south=INK)
    # Twin raised jaws protect a narrow, sunken, orange seal.
    for side in (-1, 1):
        drum.box("seal_cheek", (0, side * 1.19, 2.10), (1.79, .46, .44), EDGE)
    glyph = drum.at(turn=rz(rune))
    lean = 1 if rune < 0 else -1
    glyph.box("seal_stem", (0, 0, 2.02), (.32, 1.25, .32), FIRE, rz(lean*19))
    glyph.box("seal_left", (-.62, .11*lean, 2.02), (.32, .77, .32), FIRE, rz(-lean*33))
    glyph.box("seal_right", (.62, -.11*lean, 2.02), (.32, .82, .32), FIRE, rz(36))


def harness(frame):
    for side in (-1, 1):
        x = side * 3.14
        frame.box("harness_rail", (x, -.57, -1.06), (1.27, 10.48, .86), INK)
        frame.box("knuckle_post", (x, 3.2, -2.87), (1.06, 1.59, 3.84), EDGE, ry(-side * 4))
        frame.box("grip_ferrule", (x * .87, 3.2, -4.42), (.72, 1.67, 1.64), BRASS)
        frame.box("post_pin", (x * 1.04, 3.2, -4.88), (.74, .74, .5), INK, rz(45))
    frame.box("transverse_handgrip", GRIP, (5.9, 1.22, 1.22), HIDE, rx(14))
    frame.box("bracer_pad", (0, -3.05, -1.1), (5.47, 5.85, .74), INK)
    for y in (-1.69, -4.56):
        for side in (-1, 1):
            frame.box("cuff_foot", (3.14 * side, y, -1.65), (1.4, 1.93, 1.03), EDGE)
            frame.box("cuff_riser", (side * 3.06, y, -3.25), (.89, 1.47, 3.36), HIDE, ry(5 * side))
            frame.box("cuff_arch", (side * 2.27, y, -5.36), (2.24, 1.47, .91), HIDE, ry(-side * 46))
        frame.box("cuff_bridge", (0, y, -6.01), (3.53, 1.47, .87), HIDE)
        frame.box("cuff_buckle", (1.02, y, -6.09), (1.05, 1.84, 1.12), BRASS)
        frame.box("buckle_tongue", (1.02, y, -6.58), (.44, .95, .36), INK)


def make_shield(model):
    root = model.bone("shield_root", SHIELD, GRIP)
    shield_bowl(root)
    bosses = model.bone("seven_seals", SHIELD, (0, 0, 2), root)
    for angle, twist in [(79, -8), (118, 9), (157, -9), (196, 8), (235, -12)]:
        x, y, _ = rz(angle) @ (6.13, 0, 0)
        shield_boss(bosses, x, y, 22, twist)
    shield_boss(bosses, 1.28, 2.29, 6, 13)
    shield_boss(bosses, .3, -1.92, 5, -7)
    harness(model.bone("rear_grip_and_cuffs", SHIELD, GRIP, root))


def stock(frame):
    # Counterweight, narrow tang and a raked pistol grip with a clear trigger loop.
    frame.box("butt_quillon", (-1.27, 1.16, 0), (1.16, 2.32, 1.14), INK, ry(45))
    for side in (-1, 1):
        frame.box("pommel_flare", (-1.27 + side * .91, 2.82, 0),
                  (1.27, 4.08, 2.33), INDIGO, rz(-side * 16), up=EDGE)
    frame.box("butt_collar", (-1.27, 4.52, 0), (3.95, .87, 3.08), EDGE)
    frame.box("stock_tang", (-1.39, 8.53, 0), (1.79, 13.42, 1.82), INK)
    frame.box("tang_band", (-1.39, 6.13, 0), (2.19, .63, 2.23), BRASS)
    frame.box("pistol_grip", HAND, (6.31, 1.51, 1.56), HIDE, rz(-19))
    frame.box("heel_cap", (3.91, 10.65, 0), (.89, 1.93, 1.91), EDGE, rz(-19))
    frame.box("guard_spine", (-1.07, 15.26, 0), (3.24, 2.68, 3.28), INDIGO, rz(-8))
    frame.box("trigger", (.72, 14.28, 0), (.56, 1.65, .71), BRASS, rz(-24))
    frame.box("trigger_guard", (2.72, 13.92, 0), (.62, 3.46, 1.07), EDGE, rz(9))
    frame.box("guard_return", (1.92, 12.17, 0), (2.58, .58, 1.07), EDGE, rz(9))
    frame.shaft("guard_collar", 3.26, 15.43, 17.23, INK, north=EDGE)
    frame.shaft("drum_cup", 3.95, 17.16, 18.65, EDGE, south=INK)


def breech(model, root):
    # Stationary yoke under the receiver. The pin passes through the moving knuckle.
    cheek = root.at(AXLE)
    cheek.box("hinge_yoke", (-.27, -2.62, 0), (1.73, 6.37, 4.76), INK, rz(-8))
    cheek.disk("trunnion", 1.47, -2.77, 2.77, EDGE)
    for side in (-1, 1):
        cheek.box("hinge_bushing", (0, 0, 2.84 * side), (1.88, 1.88, .48), BRASS, rz(45))
        cheek.box("axle_head", (0, 0, 3.08 * side), (1.01, 1.01, .42), INK, rz(12))

    rotor = model.bone("shell_drum", GUN, (0, 21, 0), root)
    rotor.shaft("rotor", 3.18, 18.53, 23.13, INK, south=EDGE)
    rotor.box("ejector_hub", (0, 23.02, 0), (1.36, .58, 1.36), INK, ry(45))
    for n in range(6):
        socket = rotor.at(turn=ry(n * INDEX))
        socket.box("chamber_flute", (0, 20.77, 2.76), (2, 4.42, 1.64), INDIGO)
        socket.box("shell_rim", (0, 22.94, 2.22), (1.67, .94, 1.67), BRASS, ry(45))
        socket.box("primer", (0, 23.37, 2.22), (.85, .36, .85), FIRE if n == 0 else INK)

    # Swept-back lower fang, tied into the fixed side of the hinge and the guard.
    blade = model.bone("bayonet_lug", GUN, AXLE, root)
    blade.box("bayonet_root", (4.88, 19.02, 0), (2.26, 7.59, 3.18), INDIGO, rz(-7))
    blade.box("bayonet_ridge", (5.53, 15.48, 0), (1.66, 9.32, 1.98), INK, rz(5))
    blade.box("bayonet_edge", (6.24, 17.24, 0), (1.05, 12.46, 1.05), EDGE, rz(-2.5))
    blade.box("bayonet_point", (6.05, 11.09, 0), (.86, 6.46, .87), EDGE, rz(7))
    blade.box("bayonet_swage", (5.92, 13.13, 0), (1.2, 7.78, 1.31), INDIGO, rz(9))
    blade.box("lug", (3.58, 16.83, 0), (4.53, 1.49, 2.76), INK, rz(-6))


def radiator(model, hinge):
    hinge.shaft("breech_seat", 3.88, 23.32, 24.88, INK, north=EDGE)
    hinge.box("knuckle", (3.71, 25.45, 0), (2.15, 4.66, 3.56), EDGE, rz(18))
    hinge.box("furnace", (0, 27.88, 0), (5.7, 6.86, 5.7), INK)
    tracks = []
    for theta, side in [(0, "outer"), (90, "lower"), (180, "inner"), (-90, "upper")]:
        local = ry(theta)
        base = hinge.at(turn=local)
        base.box("core_window", (0, 27.63, 3.18), (2.62, 6.11, 1.12), FIRE, rx(7))
        base.box("corner_rib", (2.65, 27.87, 2.65), (3.05, 7.02, 1.21), INK, ry(45))
        pivot = local @ (0, 24.54, 3.53)
        bone = "radiator_" + side
        flap = model.bone(bone, GUN, pivot, hinge)
        if side == "lower":
            flap.box("blade_mantle", (5.40, 27.63, 0), (2.26, 7.67, 2.71), INDIGO, rz(-7))
            flap.box("mantle_edge", (6.49, 27.64, 0), (.81, 8.51, 1.12), EDGE, rz(1))
        panel = flap.at(pivot, local)
        for hand in (-1, 1):
            panel.box("split_shutter", (hand * 1.021, 3.14, .55), (1.58, 6.92, .94),
                      INDIGO, rx(7), up=EDGE, down=EDGE)
        panel.box("radiator_hinge", (0, .13, .12), (3.69, 1.11, 1.25), EDGE)
        panel.box("flap_lip", (0, 6.39, 1.16), (3.54, 1.11, 1.45), INK, rx(7), up=EDGE)
        tracks.append((bone, "rotation", O, euler(local @ rx(VENT_OPEN) @ local.T)))
    model.pose("wyverns_fire_vents", tracks)


def cannon(frame):
    # A continuous indigo field between bell shoulder and through-bored iron lip.
    frame.shaft("cannon", RADIUS, 30.61, 55.93, INDIGO, 12, south=INK, north=INK)
    for i in range(12):
        sector = frame.at(turn=ry(30 * i))
        sector.box("bell_shoulder", (0, 30.69, 5.07), (3.52, 3.01, 1.58),
                   INK, rx(37), south=INDIGO)
        sector.box("muzzle_wall", (0, 57.84, 5.31), (3.54, 4.32, 2.45),
                   INDIGO, up=EDGE, north=INK)
        sector.box("muzzle_lip", (0, 59.53, 5.78), (3.63, .94, 1.99),
                   INK, up=EDGE)


def stake(model, hinge):
    point = model.bone("wyrmstake_spike", GUN, (0, 50, 0), hinge)
    point.box("stake_plunger", (0, 48.24, 0), (1.64, 15.84, 1.64), INK, ry(45))
    point.box("stake_band", (0, 53.17, 0), (2.76, 1.12, 2.76), BRASS, ry(45))
    for angle in (0, 90, 180, 270):
        point.at(turn=ry(angle)).box("lancet", (0, 56.12, .99), (.93, 6.32, .91),
                                    EDGE, rx(-17))
    point.box("stake_tip", (0, 56.17, 0), (.58, 7.01, .58), EDGE, ry(45))
    model.pose("wyrmstake_thrust", [("wyrmstake_spike", "position", O, (0, TRAVEL, 0))])


def skin(frame, u, height):
    """Develop the dodecagonal surface in facet widths. Bridge corners on the bisector."""
    face = round(u)
    if abs(abs(u-face) - .5) < .01:
        return frame.at(turn=ry(30*u)).at((0, height, RADIUS / math.cos(math.pi/12)))
    return frame.at(turn=ry(30 * face)).at(((u-face)*PITCH, height, RADIUS))


def anchor(seat, tall):
    seat.disk("brass_escutcheon", 1.36, -.39, .68, BRASS)
    seat.box("rivet", (0, 0, .78), (1.78, 1.78, .84), INK, rz(45))
    seat.box("rivet_head", (0, 0, 1.21), (.88, .88, .41), EDGE if tall else BRASS, rz(45))


def chain_span(frame, top, bottom):
    # Three broad open links alternate with edge-on links sunk into the jacket.
    slope, drop = (top[0]-bottom[0])*PITCH, top[1]-bottom[1]
    step = math.hypot(slope, drop) / 3
    angle = math.degrees(math.atan2(-slope, drop))
    for i in range(1, 6):
        u, y = np.array(bottom) + (np.array(top)-bottom) * i/6
        link = skin(frame, u, y).at(turn=rz(angle))
        if i % 2:
            length = step * .74
            for sign in (-1, 1):
                link.box("chain_rail", (sign * .716, 0, .19), (.49, length-.32, .76), EDGE)
                link.box("chain_bow", (0, sign * (length-.5)/2, .19),
                         (1.77, .56, .78), EDGE)
        else:
            link.box("edge_link", (0, 0, .4), (.63, .55*step, 1.22), INK, ry(15), south=EDGE)


def bindings(frame):
    for spin in (0, 180):
        side = frame.at(turn=ry(spin))
        muzzle, mid, heel = (-2, 57.25), (-1, 42.46), (1, 32.38)
        chain_span(side, muzzle, mid)
        chain_span(side, mid, heel)
        for pos in (muzzle, mid, heel, (2, 57.25)):
            anchor(skin(side, *pos), pos[1] > 55)
        # Thin inlaid lines meet at the small secondary nodes seen in 02 and 04.
        for u, y, angle, span in [(1.25, 46.16, -13.32, 7.8), (1.75, 53.56, -13.32, 7.8),
                                  (1, 37.48, 0, 8.86), (-.75, 42.23, 75.28, 2.17),
                                  (0, 41.99, 90, 3.63), (.75, 42.23, 104.72, 2.17)]:
            skin(side, u, y).box("inlaid_trace", (0, 0, -.11), (.31, span, .35),
                                 FIRE, rz(angle))
        rune = skin(side, 0, 49.65)
        for x, y, length, angle in [(-.72, .57, 1.52, 38), (0, 0, 2.77, -19), (.74, -.5, 1.65, 38)]:
            rune.box("furnace_seal", (x, y, -.09), (.36, length, .37), INK, rz(angle), south=FIRE)
        for facet, height in [(0, 41.99), (1, 42.46)]:
            node = skin(side, facet, height)
            node.box("index_setting", (0, 0, -.02), (1.55, 1.55, .38), BRASS, rz(45))
            node.box("index_seal", (0, 0, .09), (1.01, 1.01, .38), INK, rz(45), south=FIRE)


def make_gun(model):
    gun = model.bone("gunlance_root", GUN, HAND)
    stock(gun)
    breech(model, gun)
    hinge = model.bone("barrel_hinge", GUN, AXLE, gun)
    radiator(model, hinge)
    cannon(hinge)
    bindings(model.bone("barrel_chains", GUN, (0, 42.46, 0), hinge))
    stake(model, hinge)
    model.pose("break_action_reload", [("barrel_hinge", "rotation", O, (0, 0, -OPEN)),
                                       ("shell_drum", "rotation", O, (0, INDEX, 0))])


def combat(model):
    model.pose("drawn_combat", [
        ("gunlance_root", "rotation", O, euler(rz(-28) @ rx(31) @ ry(2))),
        ("shield_root", "rotation", O, euler(ry(36) @ rx(-8) @ rz(-14))),
        ("shield_root", "position", O, (2.7, -3.25, 6)),
    ])


def font(size, style="regular"):
    family, index = {"regular": ("Avenir Next", 5), "bold": ("Avenir Next", 0),
                     "mono": ("Menlo", 0), "strong": ("Menlo", 1)}[style]
    mac = Path("/System/Library/Fonts") / (family + ".ttc")
    if mac.is_file():
        return ImageFont.truetype(str(mac), size, index=index)
    suffix = ("Mono" if family == "Menlo" else "") + ("-Bold" if style in ["bold", "strong"] else "")
    return ImageFont.truetype("DejaVuSans" + suffix + ".ttf", size)


def sheet(scene):
    """Use the supplied renderer for every view, including the two detail crops."""
    paper, cool, detail = "#e5e7e8", "#cbd2d8", "#d5dbe0"
    ink, muted, accent, rule = "#161e30", "#495564", "#ab421d", "#a2acb5"
    out = Image.new("RGB", (3400, 2360), paper)
    draw = ImageDraw.Draw(out)
    roots = {scene.groups[n["uuid"]]["name"]: n for n in scene.bb["outliner"]}

    def label(x, y, text, size=28, style="regular", color=ink, align="lm"):
        draw.text((x, y), text, font=font(size, style), fill=color, anchor=align)

    def heading(x, y, number, title, edge, state):
        label(x, y, number, 25, "strong", accent)
        label(x+58, y, title, 36, "bold")
        label(edge, y, state, 23, "mono", muted, "rm")

    def shot(area, part=None, clip=None, turn=IDENTITY, view="south", fill=paper,
             margin=1.05, crop=None):
        # Root filters isolate a piece. Rigid turns roll the whole piece for the page.
        scene.bb["outliner"] = [roots[part]] if part else list(roots.values())
        quads, points = scene.collect_quads(clip, 1.)
        scene.bb["outliner"] = list(roots.values())
        quads = [(v @ turn.T, uv, tex) for v, uv, tex in quads]
        points = points @ turn.T
        if crop:
            center, diameter = crop
            c = turn @ (GUN + center)
            points = np.array([c - np.array([diameter/2, 0, 0]), c + np.array([diameter/2, 0, 0])])
        x, y, w, h = area
        background = ImageColor.getrgb(fill)
        im = rasterize_scene(scene, quads, points, dict(res=(w, h), view=view, t=1.,
                                                       margin=margin), bg_rgb=background)
        out.paste(im, (x, y))

    # The title band and neutral sheet stay outside the model's six-color palette.
    draw.rectangle((0, 0, 3400, 151), ink)
    draw.rectangle((64, 39, 73, 113), "#f17237")
    label(110, 80, "AUGURING OMEN", 76, "bold", "white")
    label(907, 82, "GOGMAZIOS   /   GUNLANCE", 35, "mono", cool)
    label(3336, 81, "W1    /    SILHOUETTE & FLAT COLOR", 32, "strong", "white", "rm")

    gl, sh = "gunlance_root", "shield_root"
    draw.rectangle((56, 190, 1459, 1629), cool)
    shot((78, 252, 1360, 1354), clip="drawn_combat", fill=cool, margin=1.04)
    heading(92, 240, "01", "Drawn combat", 1420, "3/4")

    for x, num, name, state, turn in [
        (1510, "02", "Shield front", "+Z", IDENTITY),
        (2126, "03", "Shield rear", "−Z", ry(180)),
        (2742, "04", "Grip & cuffs", "REAR 3/4", rx(15) @ ry(120)),
    ]:
        heading(x, 229, num, name, x+577, state)
        shot((x, 273, 577, 557), sh, turn=turn, margin=1.035)

    draw.line((1510, 860, 3336, 860), rule, 2)
    heading(1510, 912, "05", "Gunlance profile", 3336, "CLOSED   /   60 BB")
    shot((1510, 961, 1826, 450), gl, turn=rz(-90), margin=1.025)

    reload_pose, vents = "break_action_reload", "wyverns_fire_vents"
    draw.line((1510, 1434, 3336, 1434), rule, 2)
    heading(1510, 1482, "06", "Break-action reload", 3336, f"{OPEN}° OPEN   /   {INDEX}° DRUM INDEX")
    shot((1510, 1523, 1356, 314), gl, reload_pose, rz(-65), margin=1.045)
    shot((2887, 1523, 449, 314), gl, reload_pose, ry(44) @ rx(29),
         fill=detail, crop=((0, 23.7, 0), 15.3))

    draw.line((1510, 1860, 3336, 1860), rule, 2)
    heading(1510, 1907, "07", "Wyvern’s Fire", 3336, f"FOUR VENTS   /   {VENT_OPEN}° OPEN")
    shot((1510, 1951, 1356, 322), gl, vents, rz(-85) @ ry(20), view=[.16, .42, 1], margin=1.04)
    shot((2887, 1951, 449, 322), gl, vents, rz(-72) @ ry(40),
         fill=detail, crop=((0, 28.1, 0), 22))

    heading(64, 1702, "08", "Wyrmstake", 1452, f"{TRAVEL} BB   /   STROKE")
    shot((56, 1758, 1404, 489), gl, "wyrmstake_thrust", rz(-77) @ ry(12),
         view=[.28, .11, 1], margin=1.035)

    draw.line((64, 2296, 3336, 2296), rule, 2)
    label(64, 2329, f"23   /   GOGMA ARTIAN       {len(scene.elements)} CUBES   ·   "
          f"0 MESHES   ·   {len(scene.groups)} BONES", 23, "strong")
    x = 1510
    for name, color in COLORS.items():
        draw.rectangle((x, 2314, x+30, 2344), color)
        label(x+44, 2330, name.replace("_", " ").upper(), 21, "mono", muted)
        x += 312
    SHEET.parent.mkdir(exist_ok=True)
    out.save(SHEET)


def main():
    model = Model()
    make_shield(model)
    make_gun(model)
    combat(model)
    model.export()
    scene = BBScene(MODEL)
    print(f"{len(scene.elements)} cubes, {len(scene.groups)} bones. Local minimum",
          min(round(b-a, 6) for e in model.elements for a, b in zip(e["from"], e["to"])), "BB")
    for part in [*model.roots, None]:
        scene.bb["outliner"] = [part] if part else model.roots
        _, points = scene.collect_quads()
        name = scene.groups[part["uuid"]]["name"] if part else "Edit"
        print(name, len(points)//8, "cubes, XYZ in BB", xyz(np.ptp(points, axis=0)))
    sheet(scene)
    print(MODEL, SHEET, sep="\n")


if __name__ == "__main__":
    main()
