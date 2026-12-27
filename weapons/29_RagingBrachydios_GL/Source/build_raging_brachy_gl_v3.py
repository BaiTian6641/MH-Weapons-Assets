#!/usr/bin/python3
"""Build the Lightbreak Gunlance from its approved W1 project. NumPy + Pillow."""
import argparse
import base64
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
sys.path.insert(0, str(ROOT / '_inputs'))
import deai_mc_tex as tex
import preview_bbmodel_fast as fast
import preview_pbr as pbr

W1 = ROOT/'Model/RagingBrachydios_GL_W1.bbmodel'
MODEL = ROOT/'Model/RagingBrachydios_GL.bbmodel'
ART, PROOF = ROOT/'Textures', ROOT/'Preview'
SIDE, PPU, PAD = 800, 4, 2
FPS, RATE = 24, 10
GUARD, RELOAD, THRUST, FIRE, CARRY = (
    'idle_guard', 'break_action_reload', 'wyrmstake_thrust', 'wyverns_fire', 'sheathed_carry')
ENDS = {GUARD: 36, RELOAD: 37, THRUST: 54, FIRE: 96, CARRY: 36}
# Blockbench Free samples flipbooks on the local clip clock. Use the same
# lead-in for all actions. The first pressure pulse fires the stake. A second
# compression and a much hotter discharge are only reached in the long clip.
ORDER = (0,)*16 + (1, 2, 3, 3, 2, 1, 0, 0, 1, 2, 3, 4, 5, 6, 7, 7, 6, 5, 4, 3, 2, 1, 0, 0)
HORN, SHELL, RIDGE, IRON, HIDE, SLIME = range(6)
CHITIN, STEEL, LEATHER, PASTE = 'obsidian_emerald', 'black_iron', 'charred_leather', 'blast_slime'
tex.RECIPES.update({
    CHITIN: tex.Recipe('050708 0b1011 111a1a 1a2826 293f39 3e5a4c 5b7864 394732 29342a',
                       (92, 166), (39, 117), 46, (4, 3)),
    STEEL: tex.Recipe('0d0e10 181919 232624 303432 42463f 5c6056 797963 423828',
                      (99, 148), (169, 218), 44, (3,)),
    PASTE: tex.Recipe('28140b 49250d 75400c 985909 b6800f d09e22 e7bf45',
                      (158, 222), (0, 0), 100),
})
tex.EMISSIVES.add(PASTE)
# Indexed by relief colour on the same crust. Three low chips are inert soot
# and the bottoms of gas pockets, even under full pressure.
HEAT = np.array([[tuple(bytes.fromhex(rgb)) for rgb in row.split()] for row in (
    '000000 000000 000000 251000 492700 694300 95650a',
    '000000 000000 000000 500e01 7f2501 a54800 cd7506',
    '000000 000000 000000 8a0803 b51702 db3505 fc670b',
    '000000 000000 000000 af0506 e31304 ff3504 ff730c',
    '000000 000000 000000 c80705 fc2203 ff5a06 ffa01e',
    '000000 000000 000000 e81104 ff4504 ff8f0f ffca44',
    '000000 000000 000000 f61d04 ff6807 ffc233 fff49a',
    '000000 000000 000000 ff2705 ff890e ffea76 fffff0',
)], np.uint8)


def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'lightbreak/w2/' + key))


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='utf8')


def phase(frame):
    return ORDER[frame * RATE // FPS % len(ORDER)]


# Paint along the long axis, then orient the finished strokes in UV space.
# Each ridge has its own sloping shoulder and undercut. The silhouettes of
# these marks follow the grain of the plate, including the narrow bevels.
RIDGE_PATHS = (
    (.56, .47, .42, .32, .31, .34, .39, .46),
    (.31, .34, .32, .39, .47, .52, .52, .58),
    (.63, .56, .51, .46, .44, .37, .36, .30),
    (.35, .41, .46, .46, .42, .35, .30, .26),
)
SCARS = (
    ('....dd..', '...dds..', '..ddss..', '.dds....', '.ss.....'),
    ('.....ddd', '...dddss', '.ddds...', '.ss.....'),
    ('..dd....', '...dd...', '...ssd..', '.....dd.', '......ss'),
)
FLAKES = (('...hhh....', '.hh...cc..', '....cc....'),
          ('....hhhh..', '..hh....cc', '.......cc.'),
          ('..hh.....', '....hh...', '.ccc..hh.'))


def chitin(b, kind, name, lit):
    r, u, v = b.rng, b.u, b.v
    path = r.choice(RIDGE_PATHS)
    line = np.interp(u, np.linspace(0, 1, len(path)), path)
    d = v-line
    base = (1.45, 2.35, 3.05)[kind] + lit*.52
    # A deeper root on overlapping plates, with one continuous bright arris.
    root = np.clip((.21-u)*4, 0, 1)
    arc = np.maximum(0, 1-np.abs(d)*3.7)
    fall = np.maximum(0, d-.03)*2.0
    b.tone[:] = np.clip(np.rint(base + arc*1.48 - fall - root*.7), 0, 5)
    b.height[:] = np.rint(126 + 7*arc - 4*fall - 3*root)
    if b.h >= 4:
        b.dab((d > .14) & (d < .25) & (u < .8), 1 if kind else 0, 121)
        b.dab((d < -.22) & (u > .63) & (u < .89), 8 if kind else 2, 129)
    if b.w >= 7:
        ledge = abs(d)*b.h < .68
        b.dab(ledge & (u > .16) & (u < .78), 4 if kind else 3, 133)
        b.dab(ledge & (u > .43) & (u < .66), 5 if kind else 4, 135)
        if kind == RIDGE or name in ('chin_ridge','crest_facet','horn_ridge','blade','lance_plate'):
            b.stamp(b.w//3, int(b.h*path[3]), ('...sss', 'sss...'), {'s': (6, 136)})
        if b.h >= 3:
            start = r.randrange(0, max(1, b.w-7))
            b.stamp(start, 0, r.choice(FLAKES), {'h': (7 if r.random()<.37 else 4, 132),
                                                 'c': (2 if kind else 1, 124)})
    if b.w >= 9 and b.h >= 5:
        # Long paired ridges separated by an incision along their shared lip.
        if b.h >= 8:
            b.dab((d > .29) & (d < .40) & (u > .21), 3 if kind else 2, 130)
            for x in range(1, b.w-4, 13):
                b.stamp(x, r.randrange(b.h//2, b.h-1), r.choice(FLAKES),
                        {'h': (3 if kind else 2, 130), 'c': (0, 120)})
        if r.random() < .47 or name in ('vent_plate', 'brow_base', 'chin_cap', 'sweep'):
            b.stamp(r.randrange(0, b.w-6), r.randrange(0, max(1,b.h-4)),
                    r.choice(SCARS), {'d': (1, 119), 's': (7 if kind else 3, 132)})
    if name in ('crest','crest_facet','chin','chin_ridge','crown_edge','chin_edge','fin'):
        # Shield midrib. Split the leading edge into a black groove and a
        # cold green facet so the separate W1 plates read as one long horn.
        lip = b.h//2
        b.dab((b.y == lip) & (u < .83), 1, 120)
        b.dab((b.y == lip-1) & (u > .12), 4, 134)
        b.dab((b.y == lip-1) & (u > .29) & (u < .56), 6, 136)


def hardware(b, name, lit):
    # Forging scale and dark bevels. The hinge and shell rims get a rubbed lip.
    tone = 2 if lit < -.35 else 3
    b.dab(b.u >= 0, tone, 127)
    if b.h >= 3:
        b.dab(b.v > .68, tone-1, 124)
        b.dab(b.y == 0, 4, 131)
    b.dab((b.y == 0) & (b.u < .48), 5, 133)
    if b.w > 8:
        b.dab((b.x+.53*b.y > .61*b.w) & (b.x+.53*b.y < .78*b.w), 4, 128)
        b.stamp(1, b.h-2, ('...oo','ooo..'), {'o': (7, 123)})
    if name in ('shell', 'grip_bolt', 'hinge_bolt', 'buckle', 'tongue', 'grip_ferrule'):
        b.dab((b.y == 0) & (b.u > .31), 6, 135)


def hide(b, name):
    b.dab(b.u >= 0, 3, 128)
    if b.h >= 3:
        b.dab(b.y == b.h-1, 2, 125)
        b.dab((b.y == 0) & (b.u > .21), 4, 131)
    if name in ('arm_pad','pad_inlay') and b.h >= 6:
        # A crushed centre between the wrist and elbow, with twin sewn hems.
        b.dab((b.v > .28) & (b.v < .72), 2, 124)
        b.dab((b.y == 1) | (b.y == b.h-2), 1, 121)
        for x in range(2,b.w-2,5):
            b.stamp(x, 1, ('ss',), {'s':(4,132)})
            b.stamp(x, b.h-2, ('ss',), {'s':(4,132)})
        for x, y in [(4,2),(14,4),(27,3),(38,6)]:
            b.stamp(x,y,('dd.....', '.ddd...', '...dd..', '..hhdd.', '....hhh'),
                    {'d':(1,121),'h':(3,129)})
    elif name in ('grip', 'crossbar', 'wrist', 'backstrap'):
        # Broad strips wind around the grip, each tucked under the next.
        for x in (1, 7, 14, 20):
            b.stamp(x, 0, ('..ddhh','..ddhh','.ddhh.','.ddhh.',
                           'ddhh..','ddhh..','dd....'), {'d': (1, 121), 'h': (4, 132)})
    elif b.w >= 7:
        b.stamp(b.w//3-1, b.h//2-1, ('...dd', '.dd..', 'hh...'),
                {'d': (2, 123), 'h': (4, 130)})
        if b.h >= 5:
            b.stamp(1, 0, ('ss..ss...ss',), {'s': (5, 132)})


# Broken, undercut rims, pinched blisters and connected patches of clinker.
# A dot leaves the warm paste below untouched. No scattered single-pixel dust.
CRUST = (
    ('..ccgg...', '.caaagg..', 'dbba.ee..', '.dd...ee.', '...cc....'),
    ('..gge...', '.cc.eebb', 'baac..bb', 'baac.dd.', '.bbdd...'),
    ('.....gg..', '..gggeee.', '.ebbd..ec', 'ccabdd..c', '.ccc..bb.'),
    ('...gg...', '.ege..cc', 'bb..ccaa', 'bb.dddaa', '....ddcc'),
    ('.cc..eee', 'caaagg..', 'caab..dd', '.bbcdd..', '...c....'),
    ('..ddee..', 'bbee..gg', 'bb.cceee', '..caacc.', '..dbbd..'),
)
PINCH = (('..ee.gg...', '.bb..ee.cc', 'ccdd..cca.'),
         ('...gg..cc', '.eee..bcc', 'cc..dbb..'),
         ('bb..gee..', 'b.cc...ee', '..dd.bb..'))
CRUST_INK = dict(zip('abcdeg', [(0,118), (1,120), (2,123), (3,126), (5,132), (6,136)]))


def blast(b, name):
    r = b.rng
    b.dab(b.u >= 0, 4, 129)
    b.dab((b.u < .13) | (b.v > .81), 3, 126)
    if b.h >= 4:
        # The shield well gets a connected honeycomb of off-centre cavities.
        if name == 'slime_well' and b.h > 12:
            for x,y,i in [(0,-1,3),(8,0,1),(15,-2,4),(20,1,2),(3,3,2),(12,4,5),
                          (-2,7,5),(6,8,0),(15,8,1),(20,10,4),(1,11,1),(9,12,4),
                          (0,15,0),(6,17,3),(14,15,2),(18,18,0),(1,20,2),(11,20,5)]:
                b.stamp(x, y, CRUST[i], CRUST_INK)
        else:
            for y in range(-1, b.h-1, 4):
                x = r.randint(-3, 0)
                while x < b.w-1:
                    b.stamp(x, y+r.randint(0,1), r.choice(CRUST), CRUST_INK)
                    x += r.randint(7, 10)
    else:
        for x in range(-1, b.w-1, 8):
            b.stamp(x, 0, r.choice(PINCH), CRUST_INK)
    if name in ('hot_bore', 'stake_point', 'vein', 'blast_gland', 'fissure'):
        b.stamp(b.w//4, max(0,b.h//2-1), ('..ggg...eee..ggg', 'ee...eee...gg...'), CRUST_INK)
    # Very small cuts such as a primer edge still expose warm paste.
    if np.count_nonzero(b.tone >= 3) < max(2, b.w*b.h*.4):
        b.dab(b.y <= b.h//2, 4, 129)


def finish_brush(b, material, vertical):
    if vertical:
        b.tone, b.height = b.tone.T.copy(), b.height.T.copy()
    tone, relief = b.tone, b.height
    tex.cluster(tone, relief)
    # Fold stray, high-contrast tips back into the local midtone. Preserve
    # the carved relief when simplifying pigment on the smallest planes.
    steps = tex.RECIPES[material].steps
    for _ in range(5):
        values = steps[tone]
        main = np.bincount(values.ravel()).argmax()
        detail = abs(values-main) > 1
        if detail.sum() <= .45*values.size:
            break
        distance = abs(values-main)
        far = distance == distance.max()
        tone[far] = main + np.sign(values[far]-main)
        tex.cluster(tone, relief)
    if material == LEATHER and tone.max() < 2:
        tone[:] = 2
    if material == PASTE:
        # Keep the fracture between the dead pits and live paste connected,
        # even when two different dark pigments meet on the diagonal.
        for _ in range(6):
            y,x = np.nonzero(tex.checker(tone >= 3))
            if not len(y):
                main = np.bincount(tone.ravel()).argmax()
                if (abs(tone.astype(int)-main) <= 1).mean() >= .55:
                    break
                tone[:] = np.array([1,2,3,4,4,5,6])[tone]
            tone[y,x], relief[y,x] = tone[y,x+1], relief[y,x+1]
            tex.cluster(tone, relief)
        if not (tone >= 3).any():
            tone[:] = 4
        relief[:] = np.array([118,120,123,126,129,132,136],np.uint8)[tone]
    tile = b.finish(material)
    # Let the full range of carved depths take the polish. The stock brush
    # clips below 121 and above 135, merging distinct cuts in the MER pack.
    recipe = tex.RECIPES[material]
    polish = (relief.astype(float)-118)/18
    for key, weight in [('metallic', polish), ('roughness', 1-polish)]:
        low, high = getattr(recipe, key)
        tile.maps[key] = np.rint(low+(high-low)*weight).astype(np.uint8)
    if material == PASTE:
        tile.maps['emissive'] = HEAT[0, tone]
    return tile


def paint(cube, side, index):
    dims = np.subtract(cube['to'], cube['from'])
    corners = fast.FACES[side]
    axes = [(corners[0]^corners[i]).bit_length()-1 for i in (1, 2)]
    w,h = [max(1, math.floor(dims[i]*PPU+.500001)) for i in axes]
    normal = np.zeros(3)
    axis = 3-sum(axes)
    normal[axis] = 1 if corners[0] & (1 << axis) else -1
    direction = fast.matrix_zyx(*cube['rotation']) @ normal
    lit = float(direction @ [-.32, .85, .37])
    kind = cube['faces'][side]['texture']
    name = cube['name'].rsplit('_',1)[0]
    if name in ('backstrap', 'arm_pad', 'pad_inlay'):
        kind = HIDE
    # The stock pommel and the back of the shield liner are inert.
    if kind == SLIME and (name in ('heel','butt') or
                          (name in ('temple','jaw','cheek','root','slime_well') and direction[2] < -.5)):
        kind = HORN
    # The inside return of each fork has a narrow seam leading to its pocket.
    if name in ('guard_hook','guard_blade') and side == 'down':
        kind = SLIME
    b = tex.Brush(max(w,h), min(w,h), side, index)
    if kind == SLIME:
        blast(b, name)
        material = PASTE
    elif kind == HIDE:
        hide(b, name)
        material = LEATHER
    elif kind == IRON:
        hardware(b, name, lit)
        material = STEEL
    else:
        chitin(b, kind, name, lit)
        material = CHITIN
    return finish_brush(b, material, h>w)


def paint_faces(model):
    tiles = {}
    for cube in model['elements']:
        for side in fast.FACES:
            key = cube['name'], side
            tiles[key] = paint(cube, side, 2900+len(tiles))
    return tiles


def pack(model, tiles):
    # One continuous UV space for both material groups. Leave a further
    # two-texel neutral gutter between the extruded islands.
    model['resolution'] = dict(width=SIDE, height=SIDE)
    arrays = {k: np.zeros((SIDE,SIDE)+a.shape[2:], np.uint8)
              for k,a in next(iter(tiles.values())).maps.items()}
    for k,c in dict(albedo=(5,7,8,255), normal=(128,128,255), roughness=222, height=128).items():
        arrays[k][:] = c
    live = np.zeros((SIDE,SIDE), np.uint8)
    uvs = {}
    rows = sorted(tiles, key=lambda key: tiles[key].size[::-1], reverse=True)
    x,y,row = PAD,PAD,0
    for key in rows:
        tile = tiles[key]
        w,h = tile.size
        if x+w+PAD > SIDE:
            x,y,row = PAD,y+row+2*PAD+2,0
        assert y+h+PAD <= SIDE
        row = max(row,h)
        uvs[key] = [x,y,x+w,y+h]
        region = np.s_[y-PAD:y+h+PAD, x-PAD:x+w+PAD]
        for k,a in tile.maps.items():
            arrays[k][region] = np.pad(a, ((PAD,PAD),)*2+((0,0),)*(a.ndim-2), mode='edge')
        if tile.material == PASTE:
            col = arrays['albedo'][region][:,:,:3]
            for code,pigment in enumerate(tex.RECIPES[PASTE].palette):
                live[region][(col == pigment).all(axis=2)] = code
        x += w+2*PAD+2
    for cube in model['elements']:
        for side,face in cube['faces'].items():
            key = cube['name'], side
            face.update(texture=4 if tiles[key].material == PASTE else 0, uv=uvs[key], rotation=0)
    for k,a in arrays.items():
        tex.save_channel(ART/(k+'.png'), k, a)
    mer = np.dstack([arrays['metallic'], arrays['emissive'].max(2), arrays['roughness']])
    tex.save_channel(ART/'mer.png','mer',mer)
    tex.save_channel(ART/'emissive_anim.png', 'emissive', np.vstack(HEAT[:,live]))
    return uvs, live


def read_maps():
    return {k: np.array(Image.open(ART/(k+'.png'))) for k in (*tex.CHANNELS, 'mer', 'emissive_anim')}


# Animation is sampled at integer frames. A monotone cubic on each keyed
# interval gives the mechanisms distinct dwell, acceleration and arrest.
ZERO = (0,0,0)
GUN, SHIELD = 'gunlance_root', 'shield_root'
READY = [(7,-7,27), ZERO, (-6,34,-5), (5,7,2)]


def sample(keys):
    times = np.array([f for f,v in keys])
    points = np.array([v for f,v in keys], dtype=float)
    slopes = np.diff(points,axis=0) / np.diff(times)[:,None]
    velocity = np.zeros_like(points)
    a,b = slopes[:-1], slopes[1:]
    velocity[1:-1] = np.divide(2*a*b, a+b, out=np.zeros_like(a), where=a*b>0)
    for i,(start,stop) in enumerate(zip(times,times[1:])):
        for frame in range(start,stop):
            t = (frame-start)/(stop-start)
            k = t*t*(3-2*t)
            yield frame, (points[i]*(1-k) + points[i+1]*k +
                          (stop-start)*t*(1-t)*((1-t)*velocity[i]-t*velocity[i+1]))
    yield int(times[-1]), points[-1]


def euler(m):
    return np.degrees([math.atan2(m[2,1],m[2,2]), math.asin(-m[2,0]),
                       math.atan2(m[1,0],m[0,0])])


class Clip:
    def __init__(self, model, name):
        self.bones = {g['name']:g for g in model['groups']}
        self.name, self.end = name, ENDS[name]
        self.tracks = {}
        model['animations'].append(dict(name=name, uuid=uid(name), override=True,
            length=self.end/FPS, snapping=FPS, animators=self.tracks,
            loop='loop' if name in (GUARD, CARRY) else 'once'))

    def track(self, bone, channel, frames, step=None):
        tr = self.tracks.setdefault(self.bones[bone]['uuid'],
                                    dict(name=bone, type='bone', keyframes=[]))
        for f,v in frames:
            values = [str(round(float(a),7) or 0) for a in v]
            tr['keyframes'].append(dict(uuid=uid(f'{self.name}/{bone}/{channel}/{f}'),
                channel=channel, time=int(f)/FPS, interpolation='step' if f==step else 'linear',
                data_points=[dict(zip('xyz',values))]))

    def stance(self, *poses):
        keys = [(0,*READY), *poses, (self.end,*READY)]
        for i,(bone,ch) in enumerate([(GUN,'rotation'),(GUN,'position'),
                                      (SHIELD,'rotation'),(SHIELD,'position')],1):
            self.track(bone,ch,sample([(k[0], k[i]) for k in keys]))

    def axle(self, bone, channel, axis, marks, step=None):
        self.track(bone, channel, sample([(f,np.eye(3)[axis]*v) for f,v in marks]), step)

    def radiator(self, name):
        # Reconstruct the tangent axis from the original W1 pin. Rotate in
        # that plane at every frame, including the return through partial lift.
        _,y,z = self.bones[name]['origin']
        radial = fast.matrix_zyx(math.degrees(math.atan2(z,y)),0,0)
        if '_aft_' in name:
            marks = [(0,0),(32,0),(38,5),(45,11),(53,8),(59,14),(65,34),
                     (67,32),(70,34),(76,34),(81,24),(87,3),(89,0),(96,0)]
        else:
            marks = [(0,0),(37,0),(46,5),(54,2),(62,7),(68,21),(70,20),
                     (72,21),(76,21),(79,19),(85,0),(96,0)]
        def swing(angle):
            return euler(radial @ fast.matrix_zyx(0,0,-angle) @ radial.T)
        self.track(name,'rotation', ((f,swing(v[0])) for f,v in sample([(f,[a]) for f,a in marks])))


def animate(model):
    model['animations'] = []
    c = Clip(model, GUARD)
    c.stance(
        (8, (7.5,-6.6,27.9), (.08,.28,.06), (-5.6,33.3,-4.7), (5.10,7.16,2.05)),
        (15,(7.7,-6.5,28.1), (.13,.34,.09), (-5.3,33.1,-4.6), (5.15,7.23,2.08)),
        (27,(6.7,-7.2,26.6), (-.06,-.14,-.03), (-6.3,34.6,-5.2), (4.93,6.89,1.96)))
    c = Clip(model, RELOAD)
    c.stance(
        (4, (6,-8,30), (-.6,.32,0), (-5,35,-6), (4.7,7,2.3)),
        (11,(18,-5,16), (-.75,-.38,-.3), (-9,28,-8), (3.4,6.4,3)),
        (15,(21,-5,13), (-.5,-.62,-.2), (-9,27,-9), (3,6,3.1)),
        (22,(21,-5,14), (-.48,-.58,-.2), (-9,27,-9), (3,6,3.1)),
        (25,(15,-5,18), (-.2,-.06,0), (-8,30,-7), (4,6.5,2.6)),
        (28,(9,-6,30), (.62,.64,0), (-5,34,-4), (5,7.2,2.3)),
        (30,(7,-7,25.3), (-.18,-.12,0), (-6,35,-5), (5.1,7,2.1)),
        (33,(7,-7,27.4), (.06,.08,0), (-6,34,-5), (5,7,2)))
    c.axle('break_action','rotation',2,[(0,0),(4,0),(6,-4),(11,-39),(13,-42),
            (15,-41.2),(17,-42),(23,-42),(25,-33),(27,-9),(28,0),(29,-1.4),(30,0),(37,0)])
    # Six primed stations, one forward index. Rebase the periodic station
    # number under the shut receiver on the impact frame. No reverse spin.
    c.axle('rotary_shell_cylinder','rotation',0,[(0,0),(13,0),(15,6),(19,54),
            (21,60),(28,60),(29,0),(37,0)],step=28)

    c = Clip(model, THRUST)
    c.stance(
        (10,(4,-6,17), (1,-.34,-.32), (-4,27,-6), (6.4,6.8,2)),
        (21,(2,-3,7), (1.35,-.56,-.25), (-2,23,-8), (7.1,6.1,2)),
        (34,(-3,0,4), (-2.3,-.84,0), (-11,42,-10), (6,5.7,3)),
        (38,(-4,0,3), (-3.3,-.85,0), (-13,46,-11), (5,5.4,3.4)),
        (42,(1,0,2), (4.2,-.12,0), (-7,36,-7), (3.8,5.2,4)),
        (44,(3,0,2), (4.75,-.08,0), (-5,33,-6), (3.55,5,4)),
        (46,(1,0,4.4), (3.6,.14,0), (-4,32,-5), (3.85,5.3,3.6)),
        (49,(4,-3,12), (1.2,-.25,0), (-5,33,-5), (4.5,6,2.8)),
        (53,(7,-7,26.8), (.07,0,0), (-6,34,-5), (5,7,2)))
    c.axle('wyrmstake_spike','position',0,[(0,0),(40,0),(41,.24),(42,2.05),
            (43,5.48),(44,6.5),(46,6.5),(48,4.8),(51,.48),(52,0),(54,0)])

    c = Clip(model, FIRE)
    c.stance(
        (13,(9,-8,17), (-1,-.23,-.5), (-7,37,-3), (5.4,6.5,2.5)),
        (27,(4,-5,7), (-1.8,-1,-.2), (-8,42,1), (5.3,5.4,3.4)),
        (42,(1,-3,6), (-2,-1.25,0), (-11,49,3), (4.3,4.8,4.3)),
        (48,(3,-3,7.2), (-2.3,-1.16,0), (-10,48,2), (4.1,4.7,4.6)),
        (57,(2,-3,5.4), (-2.32,-1.45,0), (-12,51,3), (4.25,4.35,4.8)),
        (68,(0,-2,5), (-2.65,-1.64,0), (-12,51,4), (4,4.1,5)),
        (71,(0,-2,5.2), (-2.4,-1.53,0), (-12,51,4), (4,4.1,5)),
        (73,(-5,-3,12), (-6.6,-.78,-.48), (-15,54,7), (2.85,4.7,5.4)),
        (75,(-7,-4,15), (-7.1,-.35,-.7), (-14,53,6), (2.5,5,5.35)),
        (79,(3,-4,10), (-4.7,-1,-.35), (-9,44,1), (3.4,5.4,4.25)),
        (85,(5,-5,12), (-2.6,-.74,-.16), (-7,40,-2), (4.1,6,3.3)),
        (93,(7,-7,26), (-.12,0,0), (-6,34,-5), (5,7,2)))
    for name in c.bones:
        if name.startswith('radiator_'):
            c.radiator(name)

    c = Clip(model, CARRY)
    c.stance(
        (4,(13,-5,29), (1,-1,-1), (-4,27,-4), (5,6.2,3.1)),
        (10,(38,-2,53), (3,-3,-4.5), (-1,14,-6), (7,1,4.2)),
        (15,(49,1,63), (3.3,-4.6,-5), (2,9,-9), (16,-6.4,3.2)),
        (20,(48,1,62), (3.22,-4.3,-5), (2,9,-8), (16,-6.2,3.2)),
        (24,(48,1,62), (3.24,-4.44,-5), (2,9,-8), (16,-6.36,3.2)),
        (30,(22,-2,38), (2,-1.5,-2.8), (-2,24,-4), (6.4,4,3.5)),
        (34,(6,-7,26), (-.16,.12,0), (-6,34,-5), (5,7,2)))


def embed(model, maps, live):
    model.update(name=MODEL.stem, model_identifier='raging_brachydios_gl',
                 textures=[], texture_groups=[])
    # PBR channels share local UVs. The second group contains only the
    # paste islands so the rest of the model never samples a fullbright texel.
    seq = maps['emissive_anim'].reshape(len(HEAT),SIDE,SIDE,3)
    for animated, label in enumerate(('Obsidian | Iron | Hide', 'Volatile blast slime')):
        model['texture_groups'].append(dict(name=label,uuid=uid(label),is_material=True,material_config={}))
        for k in ('albedo','normal','height','mer'):
            name = k+'.png'
            a = maps[k]
            if animated:
                name = 'emissive_anim.png' if k == 'albedo' else 'slime_'+k+'.png'
                a = np.repeat(a[None],len(HEAT),axis=0)
                mask = live >= 3
                if k == 'albedo':
                    # Preserve the dark scabs even in the fullbright view.
                    inert = (live == 0) & (maps[k][:,:,:3] != tex.RECIPES[PASTE].palette[0]).any(2)
                    a[:,:,:,:3][:,inert] = 0
                    for i,light in enumerate(seq):
                        base = maps[k][:,:,:3][mask].astype(float)
                        strength = (1,.79,.47,.24,.23,.18,.14,.10)[i]
                        mixed = np.sqrt((base*strength)**2 + light[mask].astype(float)**2)
                        a[i,:,:,:3][mask] = np.rint(mixed.clip(0,255))
                        a[i,:,:,3][mask] = 32
                elif k == 'mer':
                    a[:,:,:,1] = seq.max(3)
                a = np.vstack(a)
            stream = io.BytesIO()
            Image.fromarray(a).save(stream, 'PNG')
            texture = dict(name=name,id=str(len(model['textures'])),uuid=uid(name),group=uid(label),
                pbr_channel='color' if k=='albedo' else k,internal=True,path='',file_format='png',
                width=SIDE,height=a.shape[0],uv_width=SIDE,uv_height=SIDE,visible=True,
                render_mode='emissive' if animated and k=='albedo' else 'default',
                source='data:image/png;base64,'+base64.b64encode(stream.getvalue()).decode())
            if animated:
                texture.update(fps=RATE, frame_time=2, frame_order_type='custom',
                               frame_order=' '.join(map(str, ORDER)), frame_interpolate=False)
            model['textures'].append(texture)
    write_json(MODEL, model)


def pose(scene, clip=None, frame=0, part=None, local=False):
    roots, tracks = scene.bb['outliner'], scene.clips.get(clip,{})
    if part:
        scene.bb['outliner'] = [r for r in roots if scene.groups[r['uuid']]['name']==part]
    # For mechanism close-ups only, mount the camera on the firing hand.
    if local:
        scene.clips[clip] = {k:v for k,v in tracks.items() if k != GUN}
    result = scene.collect_quads(clip,frame/FPS)
    scene.bb['outliner'] = roots
    if local:
        scene.clips[clip] = tracks
    return result


def soft(mask, width):
    im = Image.fromarray(np.uint8(mask*255))
    return np.asarray(im.filter(ImageFilter.GaussianBlur(width)),np.float32)/255


def studio(quads, maps, size, direction, frame=0, margin=1.075):
    """GGX material proof with a warm and cool studio sweep, using saved maps."""
    w,h = size
    view = pbr.camera(direction, quads, w,h,margin)
    mask, hits = pbr.raster(quads,view,w,h)
    k = phase(frame)
    light = maps['emissive_anim'].reshape(len(HEAT),SIDE,SIDE,3)[k]
    pigment = maps['albedo'].copy()
    active = light[:,:,0]>0
    pigment[active,:3] = pigment[active,:3] * (1,.79,.47,.24,.23,.18,.14,.10)[k]
    material = dict(maps, albedo=pigment, emissive=light)
    gaze = view[0][:,2]
    col,em = pbr.shade(quads,hits,gaze,material,np.array([27,14,17]) if k else np.array([34,29,65]))
    # A narrow green return on polished dark surfaces at grazing incidence.
    x,y = hits[:,3:5].astype(int).T
    geo = hits[:,11:14]
    grazing = (1-np.clip(geo@gaze,0,1))**3
    shell = (maps['metallic'][y,x]>0) & (maps['metallic'][y,x]<140)
    col[shell] *= [.71,.98,.90]
    col += (grazing*shell)[:,None]*[.023,.086,.070]
    col[shell] = col[shell] / (1 + col[shell]*[5.5,3.1,3.5])
    leather = (maps['metallic'][y,x]==0) & (maps['albedo'][y,x,2] > maps['albedo'][y,x,0])
    col[leather] *= [1.19,1.09,.74]
    # Keep a light falloff behind the silhouette. Only sampled emission
    # contributes to lens bloom. The maps themselves remain unfiltered.
    v,u = np.ogrid[:h,:w]
    u,v = u.astype('f')/w,v.astype('f')/h
    fill = np.exp(-2.9*((u-.52)**2+(v-.44)**2))
    warm = np.exp(-5.4*((u-.12)**2+(v-.18)**2))
    rim = np.exp(-6.2*((u-.88)**2+(v-.18)**2))
    background = np.empty((h,w,3),np.float32)
    foot = np.exp(-7*((u-.23)**2+(v-.77)**2))
    for i,values in enumerate(zip((9,12,14),(43,50,51),(57,43,21),(19,34,38))):
        base,top,amber,teal = values
        background[:,:,i] = base + fill*top + warm*amber + rim*teal + foot*(37,33,25)[i]
    dy,dx = max(1,int(.014*w)),max(1,int(.006*w))
    shadow = np.zeros_like(mask)
    shadow[dy:,dx:] = mask[:-dy,:-dx]
    background *= 1-.68*soft(shadow,.027*w)[:,:,None]
    high = np.maximum(col-.65,0)
    mapped = np.minimum(col,.65)+.35*high/(high+.35)
    srgb = np.where(mapped <= .0031308, 12.92*mapped, 1.055*mapped**(1/2.4)-.055)
    background[mask] = srgb*255
    if k:
        glow = np.zeros((h,w),np.float32)
        glow[mask] = em.max(axis=1)
        haze = soft(glow,w*.006)*.46 + soft(glow,w*.025)*.37
        background += haze[:,:,None]*[113,27+5*k,3]
    return Image.fromarray(np.uint8(np.clip(np.rint(background),0,255)))


def flat(scene, data, size, direction, frame=0, bg=(175,184,173), fixed=None, margin=1.07):
    # preview_bbmodel_fast only implements sequential strip playback, so
    # sample the page selected by Blockbench's custom order explicitly.
    spec = dict(view=direction,res=size,margin=margin,t=(phase(frame)+.1)/RATE)
    return fast.rasterize_scene(scene,*data,spec,bg_rgb=bg,fixed_pts=fixed)


def measure_motion(scene):
    starts, stops, loops, phases = {},{},{},{}
    tracks = [k for a in scene.bb['animations'] for tr in a['animators'].values()
              for k in tr['keyframes']]
    assert all(abs(round(k['time']*FPS)-k['time']*FPS)<1e-6 for k in tracks)
    order = list(map(int,scene.bb['textures'][4]['frame_order'].split()))
    assert tuple(order) == ORDER
    for a in scene.bb['animations']:
        clip = a['name']
        assert a['snapping']==FPS and a['length']==ENDS[clip]/FPS
        starts[clip] = scene.collect_quads(clip,0)[1]
        stops[clip] = scene.collect_quads(clip,a['length'])[1]
        if a['loop']=='loop':
            loops[clip] = float(abs(starts[clip]-stops[clip]).max())
        stages = [phase(f) for f in range(ENDS[clip]+1)]
        assert stages[0] == stages[-1] == 0
        phases[clip] = max(stages)
    assert phases == {GUARD:0,RELOAD:0,THRUST:3,FIRE:7,CARRY:0}
    joins = [float(np.linalg.norm(b-a,axis=1).max()) for a in stops.values() for b in starts.values()]
    assert max(joins) == 0 and max(loops.values()) <= 1e-6

    def curve(clip, name, channel='rotation'):
        return np.array([fast.eval_channel(scene.clips[clip][name][channel],f/FPS,ZERO)
                         for f in range(ENDS[clip]+1)])
    hinge = curve(RELOAD,'break_action')[:,2]
    drum = curve(RELOAD,'rotary_shell_cylinder')[:,0]
    stake = curve(THRUST,'wyrmstake_spike','position')[:,0]
    plates = {}
    for bone in scene.clips[FIRE]:
        if bone.startswith('radiator_'):
            r = curve(FIRE,bone)
            m = fast.matrix_zyx(*r[72])
            plates[bone] = round(math.degrees(math.acos((np.trace(m)-1)/2)),5)
            assert not r[89:].any()
    assert len(plates)==8 and sorted(plates.values()) == [21]*4+[34]*4
    assert hinge.min()==-42 and drum.max()==60 and stake.max()==6.5
    scale = sum(k['channel']=='scale' for k in tracks)
    assert scale==0
    return dict(fps=FPS, end_frames=ENDS, keyframes=len(tracks), scale_tracks=scale,
                joins_checked=len(joins), max_join_bb=max(joins), loop_error_bb=loops,
                break_deg=float(hinge.min()), cylinder_deg=float(drum.max()),
                shells=sum(e['name'].startswith('primer_') for e in scene.elements.values()),
                stake_travel_bb=float(stake.max()), radiator_degrees_f72=plates,
                peak_page=phases)


def audit(scene, tiles, live, maps):
    original = json.loads(W1.read_text())
    for k in ('groups','outliner'):
        assert original[k] == scene.bb[k]
    uvs = {}
    for old,cube in zip(original['elements'],scene.bb['elements']):
        assert all(old[k]==cube[k] for k in old if k!='faces')
        for side,face in cube['faces'].items():
            key = cube['name'],side
            assert face['texture']==(4 if tiles[key].material==PASTE else 0)
            uvs[key] = face['uv']
    assert len(scene.elements)==427 and len(scene.groups)==26 and set(uvs)==set(tiles)
    result = tex.audit_deai_textures(tiles, uvs=uvs, atlas={k:maps[k] for k in tex.CHANNELS})
    frames = maps['emissive_anim'].reshape(len(HEAT),SIDE,SIDE,3)
    assert np.array_equal(frames[0],maps['emissive'])
    assert np.array_equal(maps['mer'],np.dstack([maps['metallic'],frames[0].max(2),maps['roughness']]))
    mask = live >= 3
    rgb = maps['albedo'][:,:,:3]
    allowed = (rgb[:,:,None,:] == tex.RECIPES[PASTE].palette[None,None,3:,:]).all(3).any(2)
    assert np.array_equal(allowed,mask)
    embedded = scene.textures[4]['arr'].reshape(len(HEAT),SIDE,SIDE,4)
    mer = scene.textures[7]['arr'].reshape(len(HEAT),SIDE,SIDE,4)
    assert np.array_equal(embedded[:,:,:,3]==32, np.broadcast_to(mask, frames.shape[:3]))
    assert np.array_equal(mer[:,:,:,1],frames.max(3))
    leaks = int(np.any(frames[:,~allowed,:],axis=2).sum())
    assert leaks==0 and not maps['mer'][~mask,1].any()
    for channel in ('mer','emissive_anim'):
        assert tex.pixel_defects(maps[channel],channel)==(0,0)
    coverage = np.zeros((SIDE,SIDE),np.uint8)
    quiet, body_quiet, body, minimum = 0,0,0,1.
    for key,tile in tiles.items():
        x,y,x1,y1 = uvs[key]
        coverage[y-PAD:y1+PAD,x-PAD:x1+PAD] += 1
        region = np.s_[y:y1,x:x1]
        assert tex.pixel_defects(maps['mer'][region],'mer')==(0,0)
        if tile.material == PASTE:
            for fr in frames:
                assert tex.pixel_defects(fr[region],'emissive')==(0,0)
        else:
            assert not mask[region].any()
        recipe = tex.RECIPES[tile.material]
        indices = (rgb[region][:,:,None,:]==recipe.palette).all(3).argmax(2)
        values = recipe.steps[indices]
        mode = np.bincount(values.ravel()).argmax()
        calm = int((abs(values-mode)<=1).sum())
        quiet += calm
        minimum = min(minimum,calm/values.size)
        if tile.material != PASTE:
            body_quiet += calm
            body += values.size
    assert minimum >= .55 and coverage.max()==1
    result.update(cubes=len(scene.elements), bones=len(scene.groups), meshes=0,
                  w1_geometry_preserved=True, pixels_per_bb=PPU, padding_px=PAD,
                  padded_overlaps=int((coverage>1).sum()),
                  quiet_pct=round(100*quiet/result['texels'],4),
                  non_emissive_material_quiet_pct=round(100*body_quiet/body,4),
                  min_face_quiet_pct=round(100*minimum,4), emission_leaks=leaks,
                  flipbook_frames=len(HEAT), flipbook_fps=RATE,
                  extra_channels={k:dict(zip(('checkers','orphans'),tex.pixel_defects(maps[k],k)))
                                  for k in ('mer','emissive_anim')},
                  animation=measure_motion(scene))
    write_json(PROOF/'deai_metrics.json',result)
    return result


# Proof sheets. The hero is a separate, borderless studio image.
INK, GOLD, PAPER, DUST = '#101a19', '#edaf48', '#e5eadf', '#9eb2a9'
LIMESTONE, SAGE = (194,201,187), (157,176,169)
PREVIEWS = ('pbr_hero','showcase_sheet','morph_strip','pbr_channels_sheet')


def font(size, display=False):
    family = 'DIN Condensed Bold' if display else 'DIN Alternate Bold'
    for path in (Path('/System/Library/Fonts/Supplemental')/(family+'.ttf'),
                 Path('/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf'),
                 Path('C:/Windows/Fonts/arialbd.ttf')):
        if path.is_file():
            return ImageFont.truetype(str(path),size)
    return ImageFont.load_default(size=size)


def label(im, x, y, words, size=32, color=PAPER, anchor='lm', display=False):
    ImageDraw.Draw(im).text((x,y),words,font=font(size,display),fill=color,anchor=anchor)


def sheet(height, name, info):
    im = Image.new('RGB',(3000,height),INK)
    d = ImageDraw.Draw(im)
    d.rectangle((38,32,121,111), fill=GOLD)
    label(im,80,74,'29',49,INK,'mm')
    label(im,148,81,'LIGHTBREAK GUNLANCE',77,PAPER,display=True)
    label(im,846,53,'RAGING BRACHYDIOS',32,GOLD)
    label(im,846,96,'MONSTER HUNTER WORLD   /   ICEBORNE',24,DUST)
    label(im,2962,53,name,37,PAPER,'rm')
    label(im,2962,99,info,24,DUST,'rm')
    return im


def heading(im, x, y, w, num, title, note):
    d = ImageDraw.Draw(im)
    d.rectangle((x,y,x+w-1,y+61),fill='#20322e')
    label(im,x+17,y+31,num,29,GOLD)
    label(im,x+78,y+31,title,32)
    label(im,x+w-20,y+31,note,24,DUST,'rm')


def resize(im, size):
    return im.resize(size,Image.Resampling.LANCZOS)


def crop_points(center, width, view):
    right,up,_ = fast.build_camera_basis(np.array(view))
    return np.array(center) + width*np.array([-right,right,-up*.1,up*.1])*.5


def showcase(s, maps):
    im = sheet(2018, 'ARMORY   /   FORM & FUNCTION', '427 CUBES      26 BONES      3 MECHANISMS')
    def panel(rect, num, name, note, clip=None, frame=0, part=GUN, view='south',
              bg=LIMESTONE, local=False, crop=None, shaded=False):
        x,y,w,h = rect
        heading(im,x,y,w,num,name,note)
        h -= 62
        data = pose(s,clip,frame,part,local)
        if shaded:
            quads = data[0]
            if view[2] < 0:
                # Turn the back of the shield into the key light.
                turn = fast.matrix_zyx(0,180,0)
                quads = [(v@turn.T,uv,t) for v,uv,t in quads]
                view = turn @ view
            pic = studio(quads,maps,(w*2,h*2),view,frame,1.055)
        else:
            fixed = crop_points(*crop,view) if crop else None
            pic = flat(s,data,(w*2,h*2),view,frame,bg,fixed,1.055)
        im.paste(resize(pic,(w,h)),(x,y+62))
    panel((38,144,1592,408),'01','Locked profile','+Z    /    OCHRE CRUST')
    panel((38,568,1592,516),'02','Wyvern’s Fire','F72    /    EIGHT PLATES OPEN',
          FIRE,72,view=(.05,.32,1),local=True,shaded=True)
    panel((1646,144,428,940),'03','Shield','+Z',part=SHIELD,view=(0,0,1),shaded=True)
    panel((2090,144,428,940),'04','Rear grip','−Z',part=SHIELD,view=(0,0,-1),shaded=True)
    panel((2534,144,428,940),'05','Cuffs','OBLIQUE',part=SHIELD,view=(.88,-.48,-.86),shaded=True)
    panel((38,1100,1304,880),'06','Break-action reload','F21    /    42°',
          RELOAD,21,view=(-.14,.59,1),bg=SAGE,local=True)
    panel((1358,1100,786,476),'07','Six primers','F21    /    60° INDEX',
          RELOAD,21,view=(-.14,1,.72),local=True,crop=((25.2,-1,0),14.5))
    panel((1358,1592,786,388),'08','Wyrmstake','F44    /    +6.5 BB',
          THRUST,44,view=(.35,.18,1),local=True,crop=((51,0,0),20))
    panel((2160,1100,802,880),'09','Sheathed carry','F18',CARRY,18,part=None,
          view=(-.26,.12,1),bg=SAGE)
    im.save(PROOF/'showcase_sheet.png')


def motion_strip(s):
    im = sheet(2090,'MOTION   /   BLAST CYCLE','24 FPS      FRAME NUMBERS IN CLIP TIME')
    sequences = [
        (GUARD,'Idle guard','BRACE   /   BREATH', [0,8,15,20,27,36], (.25,.12,1),None),
        (RELOAD,'Break-action reload','HINGE   /   INDEX   /   SNAP LOCK',
         [0,8,13,17,21,30],(-.09,.92,1),((25.1,-2.2,0),24)),
        (THRUST,'Wyrmstake thrust','DRIVE   /   IMPACT   /   RETRACT',
         [36,41,43,44,48,52],(.12,.16,1),((51.5,0,0),20)),
        (FIRE,'Wyvern’s Fire','IGNITION   /   CRITICAL   /   RECOIL   /   COOLING',
         [27,44,64,72,75,89],(.055,.35,1),None),
        (CARRY,'Sheathed carry','STOW   /   CARRY   /   DRAW',
         [0,7,12,18,28,36],(-.14,.12,1),None)]
    for row,(clip,title,note,times,view,crop) in enumerate(sequences):
        y = 144+row*384
        heading(im,38,y,2924,f'{row+1:02}',title,note)
        part = GUN if clip in (RELOAD,THRUST,FIRE) else None
        data = [pose(s,clip,f,part,bool(crop)) for f in times]
        fixed = crop_points(*crop,view) if crop else np.vstack([p for q,p in data])
        bg = SAGE if row in (0,3) else LIMESTONE
        for j,(f,take) in enumerate(zip(times,data)):
            x = 38+489*j
            pic = flat(s,take,(958,534),view,f,bg,fixed,1.06)
            im.paste(resize(pic,(479,267)),(x,y+62))
            label(im,x+2,y+353,f'F{f:02}',25,GOLD if phase(f) else DUST)
            if clip==RELOAD:
                hinge = fast.eval_channel(s.clips[clip]['break_action']['rotation'],f/FPS,ZERO)[2]
                drum = fast.eval_channel(s.clips[clip]['rotary_shell_cylinder']['rotation'],f/FPS,ZERO)[0]
                desc = f'{abs(hinge):.0f}°   /   {drum:.0f}°' if f<28 else 'LOCKED'
            elif clip==THRUST:
                tip = fast.eval_channel(s.clips[clip]['wyrmstake_spike']['position'],f/FPS,ZERO)[0]
                desc = f'+{tip:.2f} BB'
            elif clip==FIRE:
                desc = ['BRACED','PREHEAT','OPENING','WHITE GOLD','KICK','SEALED'][j]
            else:
                desc = ''
            label(im,x+477,y+353,desc,23,PAPER,'rm')
    im.save(PROOF/'morph_strip.png')


def channel_sheet(s, maps):
    im = sheet(2264, 'SURFACE   /   MATERIAL CHANNELS', '800 × 800 PX      4 PX / BB      2 PX EDGE EXTENSION')
    titles = [('albedo','Albedo','sRGB'),('normal','Normal','OPENGL   /   +Y'),
              ('height','Height','118 – 136'),('roughness','Roughness','WHITE   /   MATTE'),
              ('metallic','Metallic','WHITE   /   METAL'),('emissive','Emission','IDLE   /   sRGB')]
    # The same raw, nearest-neighbour channel projected onto two objects.
    # No lighting, ambient occlusion or exposure adjustment in these six panels.
    for part,offset,width,direction in [(SHIELD,0,251,(.14,.04,1)),(GUN,251,1203,(.06,.31,1))]:
        quads = pose(s,FIRE,72,part,True)[0]
        w,h = 2*width,872
        view = pbr.camera(direction,quads,w,h,1.055)
        hit,points = pbr.raster(quads,view,w,h)
        u,v = points[:,3:5].astype(int).T
        for i,(key,name,note) in enumerate(titles):
            x,y = 38+(i%2)*1470,144+(i//2)*514
            if not offset:
                heading(im,x,y,1454,f'{i+1:02}',name,note)
            raw = maps[key][v,u]
            out = np.empty((h,w,3),np.uint8)
            out[:] = (101,113,106) if key in ('albedo','metallic') else (37,47,47)
            if key=='emissive':
                out[:] = (19,27,27)
            out[hit] = raw[:,:3] if raw.ndim==2 else raw[:,None]
            im.paste(resize(Image.fromarray(out),(width,436)),(x+offset,y+62))
    for i,(clip,f,title,note) in enumerate([(GUARD,0,'Smolder','F00   /   GUARD'),
                                         (THRUST,44,'Flare','F44   /   WYRMSTAKE'),
                                         (FIRE,72,'Critical','F72   /   WYVERN’S FIRE')]):
        x = 38+i*980
        heading(im,x,1686,964,f'{i+7:02}',title,note)
        # Hold both display angles constant across the three heat stages.
        gun = fast.matrix_zyx(2,-4,20)
        shield = fast.matrix_zyx(-5,26,-4)
        staged = [(v@gun.T,uv,t) for v,uv,t in pose(s,clip,f,GUN,True)[0]]
        staged += [((v-[-9,13,10])@shield.T+[-1,19,10],uv,t)
                   for v,uv,t in pose(s,None,0,SHIELD)[0]]
        pic = studio(staged,maps,(1446,717),(.21,.11,1),f,1.06)
        im.paste(resize(pic,(964,478)),(x,1748))
    im.save(PROOF/'pbr_channels_sheet.png')


def previews(s, maps):
    hero = studio(pose(s,GUARD,9)[0],maps,(3240,2160),(.23,.12,1),9,1.09)
    resize(hero,(2160,1440)).save(PROOF/'pbr_hero.png')
    print('Hero complete',flush=True)
    showcase(s,maps)
    print('Showcase complete',flush=True)
    channel_sheet(s,maps)
    print('Channels complete',flush=True)
    motion_strip(s)
    print('Motion strip complete',flush=True)


def documentation(s, metrics):
    asset = str(MODEL.relative_to(ROOT))
    manifest = dict(id='29',folder=ROOT.name,name_en='Lightbreak Gunlance',name_zh='猛爆碎龙铳枪',
        monster='Raging Brachydios',game='Monster Hunter World: Iceborne',weapon_class='Gunlance',
        family='Wave_B_Legends',version='v3',status='w2_ready_for_review',w1_blind_audit_score=9.7,
        cubes=metrics['cubes'],bones=metrics['bones'],meshes=metrics['meshes'],
        dimensions_bb={k:np.ptp(pose(s,part=k)[1],axis=0).round(6).tolist() for k in (GUN,SHIELD)},
        bbmodel=asset,source='Source/build_raging_brachy_gl_v3.py',primary_element='blast',
        animations=list(ENDS),fps=FPS,animation_end_frames=ENDS,mechanisms=dict(
            break_action_degrees=42, shell_count=6, cylinder_index_degrees=60,
            wyrmstake_travel_bb=6.5, radiator_flaps=8, aft_degrees=34, fore_degrees=21),
        resolution=s.bb['resolution'],pixels_per_bb=PPU,padding_px=PAD,
        texture_channels=list(tex.CHANNELS),texture_paths={k:f'Textures/{k}.png' for k in tex.CHANNELS},
        packed_texture='Textures/mer.png', normal_convention='OpenGL +Y',
        flipbook=dict(path='Textures/emissive_anim.png',frames=len(HEAT),fps=RATE,
            frame_order=list(ORDER),orientation='vertical',peak_index=7,
            phase_samples={GUARD:dict(frame=0,page=0), THRUST:dict(frame=44,page=3),
                           FIRE:dict(frame=72,page=7)}),
        audit='Preview/deai_metrics.json', previews=[f'Preview/{n}.png' for n in PREVIEWS],
        live_blockbench_validated=False)
    write_json(ROOT/'weapon.json', manifest)
    notes = f"""# 29 · Lightbreak Gunlance

Raging Brachydios · Monster Hunter World: Iceborne · W2

[Blockbench project]({asset}) · [Showcase](Preview/showcase_sheet.png) · [Motion strip](Preview/morph_strip.png) · [Material channels](Preview/pbr_channels_sheet.png) · [De-AI audit](Preview/deai_metrics.json)

![Lightbreak Gunlance in guard with its pointed diamond shield](Preview/pbr_hero.png)

## Playback

Open the Free project in Blockbench. In Animate, enable **Play Flipbook Textures in Animation** to follow the current clip. Stop independent texture playback before scrubbing. The gunlance points along +X in Edit. The shield faces +Z, with its transverse grip and two buckled cuffs on −Z.

| Clip | Frames at 24 fps | Motion |
|---|---|---|
| `idle_guard` | 0–36 | The grip rises on the breath, with a slight delay at the shield. The slime stays dark ochre. |
| `break_action_reload` | 0–37 | The hinge reaches 42° at F13. The cylinder advances 60° by F21. The receiver snaps shut at F28 and seats at F30. |
| `wyrmstake_thrust` | 0–54 | Brace, surge along the bore and hold the crimson spike at +6.5 BB from F44 to F46. The piston seats at F52. |
| `wyverns_fire` | 0–96 | The first pulse primes the chamber. Four aft plates open 34° and four forward plates open 21°. White-gold heat peaks at F72–76. Recoil crests at F75 and the last shutters close at F89. |
| `sheathed_carry` | 0–36 | Swing the gun behind the shield, hold the tucked pose around F18, then draw back into guard. |

All five clips share one guard pose at both ends. Guard and carry loop. The other three actions play once. The six-station index resets its local angle in one step under the closed receiver at the lock impact. This keeps the visible turn one-way. The reload and thrust rows on the motion strip follow the firing hand to isolate the mechanism travel.

## Materials and timing

The [approved W1 silhouette](Preview/w1_silhouette_sheet.png) scored 9.7/10. W2 keeps the original {metrics['cubes']} cubes, {metrics['bones']} bones, pivots and outliner. Long splits in the obsidian plates catch a dark emerald and cold olive sheen. Raised crust surrounds recessed gas pockets on the shield, swept guards, barrel and spike. The pistol grip, crossbar, pad and both straps use matte charred leather with dark iron hardware.

The 800 × 800 atlas uses 4 px/BB rounded to whole texels and 2 px of edge extension on every side. The [albedo](Textures/albedo.png) and [idle emission](Textures/emissive.png) are sRGB. The [OpenGL +Y normal](Textures/normal.png) comes from each face’s [height](Textures/height.png). [MER](Textures/mer.png) packs [metallic](Textures/metallic.png), the maximum RGB component of idle emission, and [roughness](Textures/roughness.png).

The [emission strip](Textures/emissive_anim.png) contains eight RGB pages in vertical order. The embedded slime material pairs its animated colour and masked fullbright alpha with matching normal, height and MER pages. Only the raised live paste emits. The dark pits, chitin, metal and leather stay unlit throughout.

For external playback, read `flipbook.frame_order` in [weapon.json](weapon.json). At clip frame `f`, select entry `floor(f × 10 / 24) mod 40` from that array. Its value is the zero-based page. Reset the clock on each clip. The three key samples are page 0 for guard, page 3 at thrust F44 and page 7 at fire F72. The first 16 ticks hold idle so reload and carry never flash. The three temperature studies on the material sheet hold the camera and both display angles fixed.

## Verification and rebuild

The supplied audit checked {metrics['faces']:,} UV faces and {metrics['texels']:,} unpadded texels. Minimum determinant is {metrics['min_uv_det']} px². Overall quiet coverage is {metrics['quiet_pct']}%, with {metrics['min_face_quiet_pct']}% or better on every face including slime. UV overlaps, checkerboards, orphan pixels and emission leaks measured zero. All {metrics['animation']['joins_checked']} clip joins and both loop seams measured 0.0 BB. No scale tracks or meshes are present.

Run `/usr/bin/python3 Source/build_raging_brachy_gl_v3.py` on the authoring Mac, or use Python 3 with NumPy and Pillow. The builder reads the [W1 project](Model/RagingBrachydios_GL_W1.bbmodel) and the supplied Python modules in `_inputs/`. Use `--export` to rebuild the project, maps, metrics and documentation, or `--preview` to regenerate the four PNG proofs from saved files. The Python previewers reload the project and sample its poses. Live Blockbench playback and a W2 art review remain unverified.
"""
    (ROOT/'README.md').write_text(notes,encoding='utf8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--export', action='store_true', help='Build assets and audit without rendering')
    modes.add_argument('--preview', action='store_true', help='Render from the existing model and maps')
    args = parser.parse_args()
    for path in (ART, PROOF):
        path.mkdir(exist_ok=True)
    if not args.preview:
        model = json.loads(W1.read_text(encoding='utf8'))
        tiles = paint_faces(model)
        _, live = pack(model,tiles)
        animate(model)
        embed(model,read_maps(),live)
    scene = fast.BBScene(MODEL)
    maps = read_maps()
    if not args.preview:
        result = audit(scene,tiles,live,maps)
        documentation(scene,result)
        print(f"{result['cubes']} cubes, {result['bones']} bones, {result['quiet_pct']}% quiet",
              flush=True)
    if not args.export:
        previews(scene,maps)


if __name__=='__main__':
    main()
