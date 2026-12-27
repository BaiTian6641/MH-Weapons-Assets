#!/usr/bin/env python3
"""Impact V3.5 • paint five standalone exhausts on the approved V3 project.

The original V3 generator supplies UVs, rest geometry, animation and all unlit
maps. The only writable islands belong to the combustor, nozzles and plumes.
"""
from pathlib import Path
import argparse
import copy
import json
import math
import shutil
import sys
import tempfile
from unittest.mock import patch

sys.dont_write_bytecode = True
import build_wyvern_ignition_v3 as v3
from build_wyvern_ignition_v3 import (
    MODEL, PRE, TEX, FINAL, ALIAS, ATLAS, FILM, FRAMES, HOT, CHANNELS, FPS,
    CLIPS, BAY, PEAK, RESERVED, pen, v2, fast, studio, np, Image, ImageDraw,
    ImageFilter,
)

DEFAULT = 'impact_violet'
# The same sixteen temperature steps travel through every material. The
# last three entries are cooler, purpose-made refractory wall shadows.
PALETTES = {
    'impact_violet': (
        'fffef0 fff7c5 ffe68a ffcb55 ff9e2c ff751a f94d16 ee3024 c11d32 '
        'a879ff 974bff b938ee 8931f8 7323e0 6c18b8 481086 8b1922 5e1021 39132d'),
    'fire_blast': (
        'fff8dc fff1aa ffe77c ffd44c ffae2b ff8a19 fc6312 e83e18 d82413 '
        'ff8d22 ff6614 f74312 e12a0b bd1909 8e120c 6b0e0d 9c1e0f 660e0a 420d0c'),
    'dragon_abyss': (
        'ffd6dc ff8194 ff4255 ff2442 ee1233 c00924 9c0e28 730622 490519 '
        'cc192b 991033 7a0d40 5c1278 360843 230625 1c051a 760b21 53051e 2d0517'),
    'thunder_arc': (
        'f6fdff fffacf fff283 ffe45e ffc12a ffa80c 70ebff 3cd8ff 17bafa '
        'cdfeff 87faff 50e9ff 30c1ff 268aff 1d5ce8 183baf 1169c4 153c83 102655'),
    'ice_cryo': (
        'f5ffff d8fdff b7f8ff 9aefff 65d7ff 47bdfd 2cadf2 28a2e8 277ee1 '
        'b6f5ff 83dbff 41b5ff 2487e3 2158c9 143a8a 102659 1359ae 123c79 101f49'),
}
LABELS = ['Impact Violet', 'Fire Blast', 'Dragon Abyss', 'Thunder Arc', 'Ice Cryo']
RAMPS = {k: np.array([tuple(bytes.fromhex(c)) for c in p.split()], np.uint8)
         for k, p in PALETTES.items()}
ANCHORS = {
    DEFAULT: (0, 2, 4, 7, 11, 14), 'fire_blast': (0, 4, 7, 14),
    'dragon_abyss': (0, 3, 6, 12, 15), 'thunder_arc': (0, 3, 7, 14),
    'ice_cryo': (0, 3, 7, 14),
}
CHANGING = {'emissive', 'emissive_anim', 'jet_emissive', 'mer', 'jet_mer'}
WALL = ('kiln_', 'bed_coal', 'refractory_', 'fireline_', 'flap_lining_')
PORT = ('incandescent_', 'turbine_pupil')
# A short injection of fuel, then expansion and an asymmetric decay. The
# frame following 7 is 0. A free-running strip never jumps to another element.
SURGE = (0., .24, .79, 1., .91, .65, .34, .095)


def plume_steps(n, side, w, h, f):
    """Paint along local +Z of each deployed flame, including its end faces."""
    y, x = np.indices((h, w))
    u, v = (x + .5) / w, (y + .5) / h
    t = v if side == 'up' else 1 - v
    if side in ('south', 'north'):
        t = np.full_like(v, 1. if side == 'south' else 0.)
    # Advect the bright fronts towards the tips, giving each of the four
    # spiral paths a quarter-cycle lead. Don't restart the phase per side.
    lane = int(n[-1]) if n[-1].isdigit() else 0
    angle = (8.4*t - 2*math.pi*f/FRAMES + lane*math.pi/2 + .8*u)
    trail = np.sin(angle) + .39*np.sin(1.7*t + 2*angle - 4*u)
    border = abs(2*u - 1)
    swell = SURGE[f]
    hot = .76*trail + .82*border
    ion = 11.04 + 2.73*t + 1.4*border - 1.22*trail - .71*swell
    # Two threshold fronts make a clean physical break between the hot
    # scarlet shock and the much cooler outer gases, without a pink blend.
    front = t + .14*border + .11*trail + .36*swell
    if n.startswith(('arc_root', 'core_white', 'core_slash', 'feed_')):
        field = -.72 + 1.53*t + hot - .56*swell
    elif n.startswith(('core_gold', 'core_lance')):
        field = .87 + 2.56*t + hot - .33*swell
    elif n.startswith('flame_'):
        field = .63 + 3.12*t + hot
    elif n.startswith('fan_'):
        field = 2.41 + 2.61*t + hot
    elif n.startswith('shock_I_'):
        field = 4.82 + 1.76*(1-t) + hot
        if lane:
            field = np.where(front > 1.27, ion, field + .68)
    elif n.startswith('shock_II_'):
        field = 4.15 + 2.46*t + hot
        field = np.where(front > 1.12, ion, field)
    elif n.startswith(('shear_', 'vortex_')):
        field = np.where(front > (.38 if n.startswith('shear_') else .62),
                         ion + .48, 5.5 + hot + t)
    elif n.startswith('shock_tail_'):
        field = np.where(front > .31, ion, 6.15 + hot)
    elif n == 'last_cell':
        field = np.where(front > 1.18, ion - 1, 2.3 + 3.4*t + hot)
    elif n == 'excision':
        field = 11.42 + 3.18*t - .86*trail - .64*swell + .46*border
    elif n.startswith('last_whorl'):
        field = np.where(front > (.58 if n.endswith('a') else .09), ion, 5.6 + hot)
    elif n.startswith('bleed_'):
        # Separate cores for the two auxiliary nozzles. Keep the jet
        # roots white-hot even at the crest of the overdrive cycle.
        slot = int(n[-1])
        if slot in (0, 1, 6):
            field = (-.66, .54, 0, 0, 0, 0, 1.07)[slot] + 2.85*t + hot
        else:
            gate = {2: .94, 3: .30, 4: .55, 5: .97}[slot]
            field = np.where(front > gate, ion + .34, 3.87 + 2.03*t + hot)
    else:
        raise ValueError(f'Unknown plume part {n}')
    return np.rint(field).clip(0, 15).astype(np.uint8)


def wall_steps(n, side, w, h, f):
    """Hotter broken crescents rise through the ceramic lining at level two."""
    y, x = np.indices((h, w))
    u, v = (x+.5)/w, (y+.5)/h
    a = 2*math.pi*f/FRAMES
    wave = np.sin(9*u + 2.2*v - a) + .42*np.sin(15*u - v - 2*a)
    if n == 'turbine_pupil':
        field = np.full_like(u, .5 + .45*math.cos(a))
    elif n.startswith('incandescent_'):
        field = 1.2 + .74*np.sin(a + int(n[-1])) + abs(u-.5)
    elif n.startswith('fireline_'):
        field = 3.46 - wave + .58*math.cos(a)
    elif n.startswith(('bed_coal', 'kiln_')):
        # The vent-opening stage is deliberately more subdued.
        b = np.rint(1.55 + 1.2*abs(2*v-1) + .95*wave).clip(0, 4).astype(int)
        field = np.array([6, 7, 8, 16, 17])[b]
    else:
        field = 4.72 + 2.64*abs(2*v-1) + 1.02*wave - .52*SURGE[f]
        field = np.where(v < .074 + .12*SURGE[f] + .055*wave,
                         12.4 - wave + 1.31*abs(2*u-1), field)
        if side == 'south':
            field = 12.27 + wave
        if side == 'north':
            field = 8 - .46*wave
    return np.rint(field).clip(0, 18).astype(np.uint8)


def flow(tiles):
    """Create the shared moving pigment indices. Gauge UVs are never repainted."""
    result = {}
    for key, tile in tiles.items():
        n, side = key
        if tile.material not in HOT or n.startswith('pressure_'):
            continue
        painter = wall_steps if n.startswith(WALL + PORT) else plume_steps
        frames = []
        for f in range(FRAMES):
            codes = painter(n, side, *tile.size, f)
            pen.cluster(codes, codes)
            frames.append(codes)
        result[key] = frames
    return result


def radiant(codes, colors):
    # Several different colours can share a MER maximum of 255. Resolve any
    # new AB/BA corner in the scalar projection by joining the actual strokes.
    peak = colors.max(1)
    for _ in range(12):
        y, x = np.nonzero(pen.checker(peak[codes]))
        if not len(y):
            return colors[codes]
        codes = codes.copy()
        codes[y, x] = codes[y, x+1]
        pen.cluster(codes, codes)
    raise ValueError('Unresolved MER corner')


def emission(base, uvs, motion, element):
    maps = dict(base)
    colors = RAMPS[element]
    flip = base['emissive_anim'].copy().reshape(FRAMES, FILM, FILM, 4)
    for key, frames in motion.items():
        rect = v2.surround(uvs[key])
        for f, codes in enumerate(frames):
            v2.rect(flip[f], rect)[..., :3] = v2.pad(radiant(codes, colors))
    maps['emissive_anim'] = np.concatenate(flip)
    maps['jet_emissive'] = maps['emissive_anim'][..., :3]
    maps['emissive'] = base['emissive'].copy()
    maps['emissive'][:RESERVED, :FILM] = flip[0, :RESERVED, :, :3]
    for k in ('', 'jet_'):
        maps[k+'mer'] = base[k+'mer'].copy()
        maps[k+'mer'][..., 1] = maps[k+'emissive'].max(-1)
    return maps


def material_maps(folder):
    return {p.stem: np.asarray(Image.open(p)) for p in folder.glob('*.png')}


class Studio(v3.Camera):
    """Read the same UVs as the V3 camera. Derive spill colours from each jet."""
    def __init__(self, element, project, maps):
        self.element = element
        self.scene = fast.BBScene(project)
        self.maps = maps

    def shot(self, i, f, w, h, eye=(1, .28, .32), roll=0, margin=1.08, view=None,
             focus=None, span=None, sub=None, background=None):
        if i == 0 or (i == 4 and f >= 29):
            return super().shot(i, f, w, h, eye, roll, margin, view, focus, span,
                                sub, background=background)
        q = self.quads(i, f)
        if view is None:
            view = v2.camera(q, w, h, eye, roll, margin)
        if focus is not None:
            matrix = view[0].copy()
            matrix[:, :2] *= (w/span) / np.linalg.norm(matrix[:, 0])
            view = matrix, np.array([w*.5, h*.5, 0]) - np.array(focus) @ matrix

        def visible(face):
            xy = (face[0] @ view[0] + view[1])[:, :2]
            return (xy.max(0) > 0).all() and (xy.min(0) < [w, h]).all()

        frame = [face for face in q if visible(face)] if focus is not None else q
        mask, hit = studio.raster(frame, view, w, h)
        maps = self.samples(f, sub)
        # Use the V3 softboxes and GGX exactly. Replace just the V3 orange
        # point sources with local lights matched to the running material.
        lit, emit = v3.light(q, hit, view[0][:, 2], maps, 0)
        ramp = v2.linear(RAMPS[self.element].astype(np.float32)/255)
        steel = ~emit.any(axis=1)
        p, normal = hit[steel, :3], hit[steel, -3:]
        x, y = hit[steel, 3:5].astype(int).T
        metal = v2.linear(maps['albedo'][y, x, :3].astype(np.float32)/255)
        power = .28 if i == 1 else 1.
        shade = lit[steel]
        for loc, tint, flux in (
            ((0, BAY, 7.0), ramp[5], 185), ((0, BAY, 12.), ramp[11], 117 if i == 3 else 0),
            ((3.8*np.sign(eye[0]), BAY, 4.3), ramp[7], 36),
            ((0, 22.5, 6.4), ramp[4], 22), ((0, 25.5, 6.4), ramp[5], 24),
            ((0, 12, 5.2), [1, .16, .04], 12)):
            d = loc - p
            att = power*flux / (np.sum(d*d, axis=1, keepdims=True)+5)
            nl = studio.dot(normal, studio.unit(d))
            shade += att * tint * (.009 + (.047 + .13*metal)*nl)
        lit[steel] = shade
        # Neutral gain on the plasma preserves saturated blues all the way
        # to the shear layer. Keep the black-red boundary of the dragon jet.
        nv = studio.dot(hit[~steel, -3:], view[0][:, 2])
        lit[~steel] = emit[~steel]*(1.05 + .28*nv)
        if background:
            rgb = v3.backdrop(w, h, background)
        else:
            rgb = v3.backdrop(w, h, None)
            if self.element != 'fire_blast':
                rgb[..., 0] *= .72
                rgb[..., 2] *= 1.11
        rgb[mask] = lit
        glow = np.zeros((h, w, 3), np.uint8)
        # Increase scatter from the thin blue-violet skin without lifting
        # its dark pigment or enlarging the solid core.
        violet = np.clip((emit[:, 2:3]-emit[:, 1:2])*2., 0, 1)
        scatter = np.minimum(1, emit*(.88 + 1.03*violet))
        if self.element == 'dragon_abyss':
            scatter = np.minimum(1, emit*[1.46, .64, .91])
        glow[mask] = np.rint(255*scatter).astype(np.uint8)
        layer = Image.fromarray(glow)
        unit = float(np.linalg.norm(view[0][:, 0]))
        for radius, gain in ((.19, .144), (.72, .146), (1.9, .106), (4.85, .064)):
            blur = layer.filter(ImageFilter.GaussianBlur(float(radius*unit)))
            halo = np.asarray(blur, np.float32)*(gain/255)
            # Preserve local contrast in the emissive material. Light still
            # reaches the metal rim and the air around every plume.
            halo[mask] *= np.where(steel, .82, .18)[:, None]
            if self.element == DEFAULT:
                halo[..., 2] *= 1.45
            rgb += halo
        return v2.encode(rgb)


def panel(cam, w=624, h=1104):
    return cam.shot(3, PEAK, w, h, eye=(1, .24, .35), roll=12,
                    focus=(0, 32.65, 10.75), span=26.0)


def gallery(cameras, path):
    w, h, outer, gap = 624, 1048, 36, 12
    width = 2*outer + 5*w + 4*gap
    sheet = Image.new('RGB', (width, h+230), v3.INK)
    v3.label(sheet, outer, 35, 'Wyvern Ignition  “Impact”', 42, v3.PALE, 'bold')
    v3.label(sheet, width-outer, 46, 'LEVEL 3     /     TCS AFTERBURNER     /     702', 23,
             v3.DIM, 'mono', 'rt')
    draw = ImageDraw.Draw(sheet)
    for j, (key, label) in enumerate(zip(RAMPS, LABELS)):
        left = outer + j*(w+gap)
        sheet.paste(panel(cameras[key], w, h), (left, 114))
        y = h+142
        v3.label(sheet, left+4, y+5, f'0{j+1}', 23, v3.DIM, 'mono')
        v3.label(sheet, left+63, y, label, 32, v3.PALE, 'bold')
        anchors = ANCHORS[key]
        for idx, k in enumerate(anchors):
            a = left+w-32*(len(anchors)-idx)-4
            hue = tuple(int(c) for c in RAMPS[key][k])
            draw.rectangle((a, y+4, a+26, y+27), fill=hue)
    sheet.save(path)


def model_name(element):
    return f'Wyvern_Ignition_{element}.bbmodel'


def save_variant(doc, element, maps, model_path, texture_dir, original):
    texture_dir.mkdir(exist_ok=True, parents=True)
    model_path.parent.mkdir(exist_ok=True, parents=True)
    for channel, values in maps.items():
        dest = texture_dir / (channel + '.png')
        if channel in CHANGING:
            role = 'emissive' if 'emissive' in channel else channel
            pen.save_channel(dest, role, values)
        else:
            # Preserve the V3 PNG byte streams including colour-space chunks.
            shutil.copyfile(original / dest.name, dest)
    bundle = copy.deepcopy(doc)
    label = LABELS[list(RAMPS).index(element)]
    bundle['name'] = f'Wyvern Ignition "Impact" / 702 • V3.5 / {label}'
    for tex in bundle['textures']:
        tex['source'] = v3.encode_png((texture_dir / tex['name']).read_bytes())
    model_path.write_bytes(v3.serialize(bundle))


def light_mask(uvs, motion):
    mask = np.zeros((ATLAS, ATLAS), bool)
    for key in motion:
        v2.rect(mask, v2.surround(uvs[key]))[:] = True
    return mask


def compare_materials(base, current, mask):
    """Diff against V3 outside the explicitly authorized heat islands and pads."""
    strip = np.tile(mask[:FILM, :FILM], (FRAMES, 1))
    changed = {}
    for k, pixels in base.items():
        other = current[k]
        assert pixels.shape == other.shape
        allowed = strip if pixels.shape[0] == FILM*FRAMES else mask
        delta = pixels != other
        if k in ('mer', 'jet_mer'):
            assert not delta[..., [0, 2]].any(), k
        if k == 'emissive_anim':
            assert not delta[..., 3].any() and (other[..., 3] == 32).all()
        if delta.ndim == 3:
            delta = delta.any(-1)
        changed[k] = int((delta & ~allowed).sum()) if k in CHANGING else int(delta.sum())
    assert not any(changed.values()), changed
    return changed


def variant_tiles(tiles, masks, maps):
    # V3's static albedo is deliberately immutable. Only live material 1
    # uses the animated colour; on material 0 the heat islands are unused.
    out = dict(tiles)
    for key, box in masks.items():
        tile = tiles[key]
        live = dict(tile.maps, emissive=v2.rect(maps['emissive'], box),
                    mer=v2.rect(maps['mer'], box))
        out[key] = pen.Tile(tile.material, live, tile.inlay)
    return out


def audit_element(element, path, folder, m, doc, base, tiles, uvs, mask):
    scene = fast.BBScene(path)
    saved = scene.bb
    for k in doc.keys() - {'name', 'textures'}:
        assert saved[k] == doc[k], (element, k)
    assert len(saved['textures']) == len(doc['textures'])
    for a, b in zip(saved['textures'], doc['textures']):
        assert a == dict(b, source=a['source'])
        assert a['internal'] and v2.raw(a) == (folder/a['name']).read_bytes()
    maps = material_maps(folder)
    diff = compare_materials(base, maps, mask)
    for prefix in ('', 'jet_'):
        parts = {k: maps[prefix+k] for k in ('emissive','metallic','roughness')}
        assert np.array_equal(v2.pack_mer(parts), maps[prefix+'mer'])
    assert np.array_equal(maps['jet_emissive'], maps['emissive_anim'][..., :3])
    assert np.array_equal(maps['emissive'][:RESERVED, :FILM],
                          maps['jet_emissive'][:RESERVED, :FILM])
    assert np.array_equal(maps['emissive'].any(-1), base['emissive'].any(-1))
    assert np.array_equal(maps['jet_emissive'].any(-1), base['jet_emissive'].any(-1))
    # Test each material against its own embedded geometry and decoded files.
    static = {k: maps[k] for k in CHANNELS}
    hot = {key: rect for key, rect in uvs.items() if tiles[key].material in HOT}
    live = variant_tiles(tiles, hot, maps)
    report = pen.audit_deai_textures(live, uvs=uvs, atlas=static)
    cold_counts = v2.defects({k: a[None] for k, a in static.items()}, uvs)
    moving = {k: np.stack(np.split(maps['emissive_anim' if k == 'albedo' else 'jet_'+k],
                                    FRAMES)) for k in CHANNELS}
    hot_counts = v2.defects(moving, hot)
    for group in (cold_counts, hot_counts):
        for k, counts in group.items():
            assert not any(counts.values()), (element, k, counts)
    for area, stacks in [(uvs, (a[None] for a in static.values())), (hot, moving.values())]:
        for stack in stacks:
            for frame in stack:
                for region in area.values():
                    assert np.array_equal(v2.rect(frame, v2.surround(region)),
                                          v2.pad(v2.rect(frame, region)))
    anim = v3.check_motion(scene, m)
    light = v3.check_light(scene, m, maps, uvs)
    # Confirm the actual pigment anchors are present inside active UVs.
    # Count the overdrive crest on the plume only, without its gutters.
    frames = moving['emissive']
    used = np.zeros((FILM, FILM), bool)
    for key, box in hot.items():
        if not key[0].startswith(WALL + PORT + ('pressure_',)):
            v2.rect(used, box)[:] = True
    plumes = frames[:, used]
    palette = RAMPS[element]
    anchors = ['#'+bytes(palette[i]).hex().upper() for i in ANCHORS[element]]
    for k in ANCHORS[element]:
        assert (plumes == palette[k]).all(-1).any(), (element, k)
    outer = np.isin(pen._rgb_key(plumes), pen._rgb_key(palette[9:16]))
    coverage = [round(100*float(v.mean()), 2) for v in outer]
    assert len({a.tobytes() for a in plumes}) == 8 and max(coverage)>min(coverage)
    result = dict(model=str(Path('Model/Variants') / path.name),
                  textures='Textures/Variants/'+element, anchors=anchors,
                  geometry_and_uvs_match_v3=saved['elements']==doc['elements'],
                  animations_match_v3=saved['animations']==doc['animations'],
                  unlit_chassis_pixel_diffs=sum(diff.values()), protected_map_diffs=diff,
                  distinct_plume_frames=len({a.tobytes() for a in plumes}),
                  outer_plasma_pct_by_frame=coverage, uv_overlaps=report['uv_overlaps'],
                  checkers=report['checkers']+sum(c['checkers'] for c in hot_counts.values()),
                  orphans=report['orphans']+sum(c['orphans'] for c in hot_counts.values()),
                  max_join_error_bb=anim['max_join_error_bb'], **light)
    report.update(static=cold_counts, animated=hot_counts, animation=anim, **light)
    return report, result


def reference(tmp):
    """Regenerate V3 away from the approved filenames. No dependence on a previous variant."""
    m = v3.sculpt()
    v3.pigments()
    v3.animate(m)
    tiles, uvs = v3.pack(m)
    maps = v3.make_maps(tiles, uvs)
    with patch.multiple(v3, TEX=tmp, FINAL=tmp/FINAL.name, ALIAS=tmp/ALIAS.name):
        v3.publish(m, maps)
    doc = json.loads((tmp/FINAL.name).read_bytes())
    assert len(doc['elements']) == 401 and len(doc['animations']) == 5
    if FINAL.exists():
        approved = json.loads(FINAL.read_bytes())
        for k in ('elements', 'groups', 'outliner', 'animations'):
            assert approved[k] == doc[k], f'V3 baseline mismatch in {k}'
    for name in maps.keys() - CHANGING:
        source = TEX / (name+'.png')
        if source.is_file():
            assert np.array_equal(maps[name], np.array(Image.open(source))), name
            shutil.copyfile(source, tmp/source.name)
    return m, doc, maps, tiles, uvs


def summary(m, audit, variants):
    cold = [v for v in audit['materials'].values() if 'quiet_pct' in v]
    minimum = min(min(np.subtract(e['to'], e['from'])) for e in m.doc['elements'])
    assert minimum >= .28
    def measure(elements, tip):
        by_name = {e['name']: e for e in elements}
        span = by_name[tip]['to'][1] - by_name['receiver']['to'][1]
        width = by_name['spine_rail']['to'][2] - by_name['belly_edge']['from'][2]
        return round(span, 5), round(width, 5)
    old, chord = measure(json.loads(v2.V1.read_bytes())['elements'], 'razor_cap')
    new, width = measure(m.doc['elements'], 'chisel_3')
    assert width == chord
    audit.update(
        release='V3.5', default_variant=DEFAULT, variants=variants,
        cubes=len(m.doc['elements']), bones=len(m.doc['groups']),
        meshes=sum(e['type']=='mesh' for e in m.doc['elements']),
        min_dimension_bb=round(float(minimum), 6), padding_per_face=v3.PAD,
        blade=dict(v2_span_bb=old, v3_span_bb=new, chord_bb=width,
                   aspect_gain_pct=round(100*(new/old-1), 3)),
        quiet_pct=round(sum(v['quiet_pct']*v['texels'] for v in cold)/sum(v['texels'] for v in cold), 3),
        min_face_quiet_pct=min(v['min_face_quiet_pct'] for v in cold),
        density='4 px/BB, 8 on enamel receiver, minimum two texels per axis',
        normal_space='tangent +Y', positive_determinants=audit['faces'],
        embedded_material_groups=len(m.doc['texture_groups']), stencil='702 / east only',
        unlit_chassis_pixel_diffs=sum(x['unlit_chassis_pixel_diffs'] for x in variants.values()),
        byte_identical_aliases=True, default_matches_named_variant=True,
        flipbook=dict(frames=FRAMES, fps=10, alpha=32, size=[FILM, FILM*FRAMES],
                      faces=6*sum(t in HOT for t in m.mat.values())),
        baseline='V3 geometry, UVs, rig, motion, base albedo and pressure gauge',
        comparison='All pixels outside the furnace, nozzle and plume UVs plus two-pixel extrusion. '
                   'All albedo, normal, height, metallic, roughness and opacity samples compared globally.')
    return audit


def build():
    model_dir = MODEL / 'Variants'
    texture_dir = TEX / 'Variants'
    PRE.mkdir(exist_ok=True)
    variants = {}
    with tempfile.TemporaryDirectory(prefix='impact35-') as temp:
        tmp = Path(temp)
        m, doc, base, tiles, uvs = reference(tmp)
        motion = flow(tiles)
        mask = light_mask(uvs, motion)
        for element in RAMPS:
            path = model_dir / model_name(element)
            folder = texture_dir / element
            maps = emission(base, uvs, motion, element)
            save_variant(doc, element, maps, path, folder, tmp)
            print('Checking', element, flush=True)
            record, proof = audit_element(element, path, folder, m, doc, base, tiles, uvs, mask)
            if element == DEFAULT:
                audit = record
            for k in base.keys() - CHANGING:
                assert (folder/(k+'.png')).read_bytes() == (tmp/(k+'.png')).read_bytes()
            variants[element] = proof
            print('Verified', element, proof['outer_plasma_pct_by_frame'], flush=True)
        # No default file is replaced until all five saved variants pass.
        primary = model_dir / model_name(DEFAULT)
        payload = primary.read_bytes()
        for dest in (FINAL, ALIAS):
            dest.write_bytes(payload)
        assert FINAL.read_bytes() == ALIAS.read_bytes() == payload
        for k in base:
            p = texture_dir / DEFAULT / (k+'.png')
            dest = TEX / p.name
            if not dest.exists() or dest.read_bytes() != p.read_bytes():
                shutil.copyfile(p, dest)
            assert dest.read_bytes() == p.read_bytes()
        report = summary(m, audit, variants)
        (PRE/'deai_metrics.json').write_text(json.dumps(report, indent=2, ensure_ascii=False,
                                                       allow_nan=False)+'\n')


def preview():
    cameras = {k: Studio(k, MODEL/'Variants'/model_name(k), material_maps(TEX/'Variants'/k))
               for k in RAMPS}
    cam = cameras[DEFAULT]
    print('Rendering hero', flush=True)
    v3.portrait(cam).save(PRE/'pbr_hero.png')
    print('Rendering elemental gallery', flush=True)
    gallery(cameras, PRE/'flame_variants_sheet.png')
    for draw in (v3.showcase, v3.strip, v3.channels):
        print('Rendering', draw.__name__, flush=True)
        draw(cam)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--render-only', action='store_true')
    mode.add_argument('--models-only', action='store_true')
    args = parser.parse_args()
    if not args.render_only:
        build()
    if not args.models_only:
        preview()
