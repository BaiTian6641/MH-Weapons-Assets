#!/usr/bin/python3
"""Ostrak Oblivion | W1. Run with Python 3, NumPy and Pillow.
The palette is inside the Free project. Only the W1 model and review sheet are written.
"""
import base64
import io
import json
import math
import sys
import uuid
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

BASE = Path(__file__).resolve().parents[1]
MODEL = BASE / 'Model/Gogmazios_GS_W1.bbmodel'
SHEET = BASE / 'Preview/w1_silhouette_sheet.png'
sys.dont_write_bytecode = True
sys.path.insert(0, str(BASE / '_inputs'))
from preview_bbmodel_fast import BBScene, matrix_zyx

CLAY = dict(oiled_iron='#24272e', abyss_indigo='#1e2a42', cold_dark_steel='#444b56',
            tarnished_gold='#866c3e', charred_leather='#2a2320', furnace_ember='#b63f1a')
IRON, STONE, STEEL, GOLD, HIDE, EMBER = CLAY
ZERO = (0, 0, 0)
SIDES = (-1, 1)
FRONT, REAR = 1, -1
DRAW, BACK, POISE = 'drawn_monolith', 'sheathed_back', 'charged_slammed_poise'
STONE_Z = 1.12


def uid(label):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'tass/ostrak/w1/' + label))


def vec(v):
    return [round(float(x), 6) for x in v]


def turn(z):
    return (0, 0, z)


def palette():
    # Two rows of three 16-pixel clay swatches, no other material maps.
    img = Image.new('RGB', (48, 32))
    for i, color in enumerate(CLAY.values()):
        x, y = 16*(i % 3), 16*(i // 3)
        img.paste(color, (x, y, x+16, y+16))
    stream = io.BytesIO()
    img.save(stream, 'PNG')
    return dict(name='Ostrak_W1_clay.png', id='0', uuid=uid('clay'), path='', internal=True,
                width=48, height=32, uv_width=48, uv_height=32, file_format='png', visible=True,
                render_mode='default', render_sides='double',
                source='data:image/png;base64,'+base64.b64encode(stream.getvalue()).decode())


def faces(mat):
    i = list(CLAY).index(mat)
    x, y = 16*(i % 3), 16*(i // 3)
    return {k: dict(uv=[x+3, y+3, x+13, y+13], texture=0, rotation=0)
            for k in ['up', 'down', 'north', 'south', 'west', 'east']}


class Sculpt:
    def __init__(self):
        self.parts, self.bones, self.tree, self.nodes, self.poses = [], [], [], {}, []
        self.group('weapon', None, (0, -6, 0))
        self.group('monolith')
        self.group('hilt')

    def group(self, name, parent='weapon', pivot=ZERO):
        node = dict(uuid=uid(name), children=[])
        self.nodes[name] = node
        (self.tree if parent is None else self.nodes[parent]['children']).append(node)
        self.bones.append(dict(name=name, uuid=uid(name), origin=vec(pivot), rotation=list(ZERO),
                               export=True, visibility=True, locked=False, isOpen=parent is None))
        return name

    def box(self, group, label, center, size, mat=IRON, rot=ZERO):
        c, r = np.array(center), np.array(size)/2
        key = uid(group+'/'+label)
        self.parts.append({'type':'cube', 'name':label, 'uuid':key, 'origin':vec(c),
                           'from':vec(c-r), 'to':vec(c+r), 'rotation':vec(rot), 'faces':faces(mat),
                           'box_uv':False, 'autouv':0, 'rescale':False, 'shade':True,
                           'visibility':True, 'export':True})
        self.nodes[group]['children'].append(key)

    def spar(self, g, label, a, b, width, depth, mat=IRON, z=0, tilt=0):
        # Local Y runs along a cut edge. A local Y bevel is applied before its rake.
        dx, dy = np.subtract(b, a)
        center = (*np.mean([a, b], axis=0), z)
        self.box(g, label, center, (width, math.hypot(dx, dy), depth), mat,
                 (0, tilt, -math.degrees(math.atan2(dx, dy))))

    def pose(self, name, tracks):
        anim = dict(name=name, uuid=uid(name), length=1., loop='hold', override=False,
                    selected=False, animators={})
        for bone, channels in tracks.items():
            keys = []
            for channel, values in channels.items():
                keys.append(dict(uuid=uid(name+'/'+bone+'/'+channel), channel=channel, time=0.,
                                 interpolation='step', color=-1,
                                 data_points=[dict(zip('xyz', map(str, vec(values))))]))
            anim['animators'][uid(bone)] = dict(name=bone, type='bone', keyframes=keys)
        self.poses.append(anim)

    def write(self):
        data = dict(meta=dict(format_version='5.0', model_format='free', box_uv=False),
                    name='Ostrak Oblivion | Gogmazios GS | W1', model_identifier='gogmazios_gs_w1',
                    resolution=dict(width=48, height=32), elements=self.parts, groups=self.bones,
                    outliner=self.tree, textures=[palette()], animations=self.poses)
        MODEL.parent.mkdir(exist_ok=True)
        MODEL.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf8')


def body(m):
    b, spar = m.box, m.spar
    g = m.group('indigo_tablet', 'monolith')
    b(g, 'through_stone', (0, 22.93, 0), (6.48, 35.74, 2*STONE_Z), STONE)
    b(g, 'vault', (0, 41, 0), (8.05, 3.45, 2.224), STONE)
    b(g, 'vault_head', (0, 43.12, 0), (5.2, 1.32, 2.217), STONE)
    for s, side in zip(SIDES, ('west', 'east')):
        spar(g, side+'_splayed_stone', (s*2.33, 5.05), (s*3.99, 41.73), 1.52, 2.23, STONE)
        rail = m.group(side+'_armour', 'monolith')
        def run(name, inset, width, depth, z=0, tilt=0, mat=IRON):
            spar(rail, name, (s*(4.30-inset), 4.98), (s*(5.8-inset), 38.58),
                 width, depth, mat, z, tilt)
        run('spine', .83, 1.66, 2.45)
        run('raised_rebate', 1.23, .52, 3.67)
        for f, face in zip(SIDES, ('back', 'front')):
            run(face+'_chamfer', .68, 1.50, .74, f*1.093, f*s*35)
        spar(rail, 'flared_impost', (s*4.81, 36.59), (s*6.06, 41.24), 1.65, 3.32)
        spar(rail, 'impost_inner', (s*4.05, 36.94), (s*5.44, 42.24), .84, 2.86)
        b(rail, 'springer', (s*6.01, 40.99, 0), (1.61, 1.28, 3.67))
    # A step on the left, a long broken diagonal on the right.
    g = m.group('stepped_ricasso', 'monolith')
    b(g, 'throat', (0, 2.83, 0), (4.23, 5.07, 2.79))
    b(g, 'square_return', (-3.29, 5.83, 0), (2.86, 1.89, 3.77))
    b(g, 'lower_return', (-2.56, 4.38, 0), (1.19, 1.91, 3.21))
    spar(g, 'undercut', (-1.35, 1.06), (-2.34, 4.17), 1.15, 3.04)
    spar(g, 'left_lancet', (-1.21, 1.5), (-2.36, 5.26), 1.05, 3.39)
    g = m.group('coffin_beak', 'monolith')
    b(g, 'keel', (2.62, 1.49, 0), (1.82, 2.97, 2.84))
    b(g, 'barb_root', (2.88, 3.48, 0), (2.77, 5.11, 2.97))
    spar(g, 'descending_cut', (1.43, 4.55), (4.47, -.39), 1.93, 3.09)
    spar(g, 'outer_blade', (3.47, 5.01), (5.4, -2.13), 1.55, 2.36)
    spar(g, 'talon', (3.15, 2.79), (6.17, -3.80), .93, 1.75)
    spar(g, 'edge', (4.79, .66), (6.73, -4.96), .47, .94)
    for f, name in zip(SIDES, ('back','front')):
        spar(g, name+'_facet', (2.12, 5.25), (4.67, -.39), 1.28, .69, IRON, f*1.39, -f*24)
    for s, tag in zip(SIDES, ('left','right')):
        at = (s*3.01,5.79,0)
        b(g, tag+'_fetter', at, (1.56,1.69,4.25), IRON)
        b(g, tag+'_clinch', at, (.81,.81,4.66), STEEL, turn(45))


def crown(m):
    g = m.group('stepped_arch', 'monolith')
    b = m.box
    # Each cap follows its own arch stone. The T neck starts inside that stone.
    for i in range(-2, 3):
        s = np.sign(i)
        x, y, rake, span, slide = [(0, 44.49, 0, 3.17, 0),
                                  (2.75, 43.98, 23, 3.48, .06),
                                  (5.22, 42.23, 52, 3.50, -.85)][abs(i)]
        p = np.array([s*x, y, 0])
        rot = turn(-rake*s)
        axes = matrix_zyx(*rot)
        b(g, 'arch_block_'+str(i+3), p, (span, 1.48, 3.83), IRON, rot)
        b(g, 'deep_soffit_'+str(i+3), p-axes[:,1]*.91, (span*.91, 1.09, 3.02), IRON, rot)
        origin = p + axes[:,0]*(slide*s)
        stud = m.group('crown_T_%02d'%(i+3), g, origin)
        for name, h, width, height, thick in [
                ('foot', .76, 1.70, .38, 2.61), ('tenon', 1.27, 1.14, 1.34, 2.04),
                ('hammer_cap', 1.955, 2.08, .77, 2.87), ('poll', 2.34, 1.48, .31, 2.31)]:
            b(stud, name, origin+axes[:,1]*h, (width, height, thick), IRON, rot)


def link(m, g, tag, p, angle, length, width, bar, standing=False):
    """Closed broad links alternate with links turned through the eyes.
    The free hanging chain has four full sides even on the edge-on links.
    """
    r = matrix_zyx(0, 0, angle)
    def part(label, xyz, dims):
        m.box(g, tag+'_'+label, p+r@xyz, dims, STEEL, turn(angle))
    a, w = (length-bar)/2, (width-bar)/2
    if not standing:
        for s, label in zip(SIDES, ('a', 'b')):
            part('stile_'+label, [s*w, 0, 0], (bar, length-1.52*bar, bar*1.2))
            part('end_'+label, [0, s*a, 0], (width, bar, bar*1.1))
    else:
        for s, label in zip(SIDES, ('a', 'b')):
            part('stile_'+label, [0, 0, s*w], (bar*1.1, length-1.6*bar, bar))
            part('end_'+label, [0, s*a, 0], (bar, bar, width))


def bindings(m):
    U, L, M = 32.7, 10.5, 21.6
    for face, title in ((FRONT, 'obverse'), (REAR, 'reverse')):
        g = m.group(title+'_bonds', 'monolith', (0, M, face*STONE_Z))
        def line(tag, start, end, n, pitch, wide, wire):
            distance = np.subtract(end, start)
            angle = -math.degrees(math.atan2(*distance))
            unit = distance/np.linalg.norm(distance)
            h = STONE_Z+wire*.54
            for j in range(n):
                xy = np.mean([start,end], axis=0)+(j-(n-1)/2)*pitch*unit
                p = np.array([*xy, face*h])
                k = tag+'_%02d'%(j+1)
                # Narrow edge-on links thread the two adjoining eyes. The buried
                # section is solid, since it sits below the face of the stone.
                if n == 7 and j in (2, 4) and face == FRONT:
                    # Two sloping shoulders plunge through neighbouring windows.
                    # Only the underpass runs beneath the tablet surface.
                    for end_sign in SIDES:
                        v = matrix_zyx(0,0,angle) @ [0, end_sign*.54, .407]
                        m.box(g, k+('_in' if end_sign<0 else '_out'), p+v, (.458,1.48,.49),
                              STEEL, (-end_sign*34,0,angle))
                elif (j%2 == 0) == (n == 7 or 'tail' in tag):
                    m.box(g, k+'_hasp', p+[0,0,face*.067], (wire*1.32, pitch+.97, 1.25),
                          STEEL, (0, face*14, angle))
                else:
                    link(m, g, k, p, angle, pitch+wire*2.40, wide, wire)
        for s, side in zip(SIDES, ('l', 'r')):
            shackle = (s*4.79, M)
            line(side+'_upper', (0, U), shackle, 7, 1.55, 1.42, .374)
            line(side+'_lower', shackle, (0, L), 7, 1.55, 1.42, .374)
            line(side+'_fork', (0,U), (s*3.18,39.04), 3, 1.71, 1.36, .365)
            line(side+'_tail', (0,L), (s*3.01,5.79), 3, 1.59, 1.36, .365)
        m.box(g, 'head_tie', (0, 39.04, face*1.21), (6.31,.51,.59))
        seal = m.group(title+'_locks', 'monolith')
        for tag, x, y, r in [('key', 0, U, 1.53), ('heel', 0, L, 1.51),
                             ('left',-3.18,39.04,1.17), ('right',3.18,39.04,1.17)]:
            def plate(label, z, dx, dy, dz, mat, yaw=0):
                m.box(seal, tag+'_'+label, (x,y,z*face), (r*dx,r*dy,dz), mat, turn(yaw))
            plate('bolster',1.65,1.73,1.73,1.25,IRON,45)
            plate('boss',1.82,1.79,1.79,1.22,IRON)
            if face==FRONT or not x:
                plate('seat',2.39,1.30,1.30,.39,STEEL,45)
            if not x:
                plate('plug',2.52,1.025,1.025,.40,IRON,45)
            plate('key',2.67 if not x else 2.50,.37,.56,.32,GOLD,34 if not x else 45)
        # A small, unlit core, below the flanks of the guard-facing seal.
        m.box(seal, 'recessed_witness', (.37, L-.16, face*2.63), (.31,.59,.34), EMBER, turn(-29))
    for s, name in zip(SIDES,('west','east')):
        g = m.group(name+'_shackle', 'monolith', (s*4.83,M,0))
        m.box(g, 'edge_strap', (s*4.95, M, 0), (1.38,4.3,4.38))
        m.box(g, 'through_pin', (s*4.58, M,0), (1.36,1.36,5.29), STEEL, turn(45))
        for f, tag in zip(SIDES, ('back','front')):
            for sign, loc in zip(SIDES, ('foot','head')):
                m.spar(g, tag+'_'+loc, (s*3.77,M+sign*1.11), (s*4.75,M+sign*3.24),
                       1.05,.96, IRON, f*1.93)
            m.box(g, tag+'_jaw', (s*3.94,M,f*1.98), (1.30,2.94,.93))
            m.box(g, tag+'_nut', (s*4.58,M,f*2.63), (.82,.82,.40), IRON, turn(45))


def furniture(m):
    b = m.box
    g = m.group('bolster', 'hilt')
    b(g, 'shoulders', (0, .90, 0), (4.36, 1.32, 3.91))
    b(g, 'cross_guard', (0, .24, 0), (5.92, 1.04, 4.17))
    b(g, 'block', (0, -.04, 0), (3.67, 1.55, 3.58))
    b(g, 'neck', (0, -.79, 0), (2.79, .68, 2.63), STEEL)
    b(g, 'ferrule', (0, -1.11, 0), (2.57, .44, 2.43))
    b(g, 'guard_key', (0, .92, 0), (1.87, 1.87, 4.54), IRON, turn(45))
    b(g, 'guard_pin', (0, .92, 0), (.76, .76, 4.83), GOLD, turn(45))

    g = m.group('charred_leather', 'hilt', (0, -6, 0))
    b(g, 'tang', (0,-8.6,0), (1.97, 15.56, 1.94), IRON)
    for i in range(9):
        y = -2.15 - 1.656*i
        b(g, 'binding_%02d'%(i+1), (0,y,0), (2.22,1.32,2.16), HIDE, turn(-10))
    b(g, 'wire', (0,-1.49,0), (2.37,.32,2.32), GOLD)
    b(g, 'butt_wire', (0,-16.22,0), (2.37,.32,2.32), GOLD)

    g = m.group('coffin_pommel', 'hilt', (0,-16,0))
    b(g, 'heel_band',(0,-16.59,0),(2.69,.66,2.48), STEEL)
    b(g, 'counterweight', (0,-17.39,0),(3.08,1.41,2.86))
    b(g, 'coffin', (0,-17.52,0),(2.39,2.39,2.62), IRON, (0,45,0))
    b(g, 'peen', (0,-17.44,0),(1.34,1.34,3.21), IRON, turn(45))
    b(g, 'spike_root', (0,-18.63,0),(1.34,.99,1.34), IRON, (0,45,0))
    b(g, 'spike', (0,-19.52,0),(.72,1.24,.72), STEEL, (0,45,0))
    for s, side in zip(SIDES, ('west','east')):
        m.spar(g, side+'_spur',(s*1.03,-17.26),(s*2.05,-18.72),.73,1.37)

    # The two anchors share one hinge line. Gravity turns the entire bight
    # around it when carried. No translation of the sockets is needed.
    g = m.group('bail', 'hilt', (-1.16, -.55,-1.42))
    for name, y in [('guard',-.52), ('pommel',-17.3)]:
        b(g, name+'_axle', (-1.16,y,-1.42),(1.36,1.1,1.52), IRON, turn(45))
    stations = np.array([[-1.16,-.52],[-2.47,-1.59],[-3.44,-3.46],[-4.25,-5.49],
                         [-4.96,-7.57],[-5.51,-9.69],[-5.89,-11.85],[-6.04,-14.03],
                         [-5.67,-16.19],[-4.06,-17.65],[-1.93,-17.36],[-1.16,-17.3]])
    for i in range(1,len(stations)-1):
        angle = -math.degrees(math.atan2(*(stations[i+1]-stations[i-1])))
        link(m, g, 'bight_%02d'%i, np.array([*stations[i],-1.42]), angle,
             3.22, 1.68, .452, i%2==0)


def poses(m):
    # Hold keys are three independent W1 snapshots. No in-between animation.
    m.pose(DRAW, {'weapon':dict(rotation=ZERO)})
    m.pose(BACK, {'weapon':dict(rotation=[0,180,134], position=[0,16,6]),
                  'bail':dict(rotation=[0,-172,0])})
    m.pose(POISE, {'weapon':dict(rotation=[0,-24,-128], position=[0,9,0]),
                   'bail':dict(rotation=[0,-127,0]),
                   'obverse_bonds':dict(scale=[.965,1.006,1]),
                   'reverse_bonds':dict(scale=[.965,1.006,1])})


def build():
    m = Sculpt()
    for fn in (body, crown, bindings, furniture, poses):
        fn(m)
    m.write()
    scene = BBScene(MODEL)
    _, pts = scene.collect_quads(DRAW)
    blade = np.vstack([scene.cube_data[x][0] for x in group_members(m, 'monolith')])
    extent = np.ptp(blade, axis=0)
    sizes = np.array([e['to'] for e in m.parts])-np.array([e['from'] for e in m.parts])
    count = len(scene.elements)
    print(f'{count} cubes, {len(scene.bb["elements"])-count} non-cubes, minimum {sizes.min():.3f} BB')
    print('Blade extents', vec(blade.min(0)), vec(blade.max(0)))
    print(f'Blade {extent[1]:.3f} / {extent[0]:.3f} = {extent[1]/extent[0]:.4f}')
    y = {e['name']:scene.cube_data[k][0][:,1] for k,e in scene.elements.items()}
    grip = y['ferrule'].min()-y['heel_band'].max()
    total = np.ptp(pts[:,1])
    print(f'Overall {total:.3f} BB, exposed grip {grip:.2f} BB ({grip/total:.1%})')
    return scene


def group_members(m, root):
    for node in m.nodes[root]['children']:
        if isinstance(node, str):
            yield node
        else:
            name = next(g['name'] for g in m.bones if g['uuid']==node['uuid'])
            yield from group_members(m, name)


# Orthographic clay photography of the saved project. A small depth buffer
# retains the contact shadows at rebates without baking any light into the atlas.
def camera(yaw=0, elevation=0, roll=0):
    return matrix_zyx(0,0,roll) @ matrix_zyx(elevation,0,0) @ matrix_zyx(0,-yaw,0)


def render(scene, pose, size, view, target=None, span=None, margin=1.05):
    quads, pts = scene.collect_quads(pose)
    W,H = size
    v = pts @ view.T
    center = (v.max(0)+v.min(0))/2 if target is None else view@target
    scale = H/span if span else min(W/np.ptp(v[:,0]),H/np.ptp(v[:,1]))/margin
    zbuf = np.full((H,W),-1000, dtype=np.float32)
    rgba = np.zeros((H,W,4),np.uint8)
    normals = np.zeros((H,W,3), np.float32)
    for corners, uv, slot in quads:
        points = corners@view.T-center
        a, b = points[1]-points[0], points[3]-points[0]
        n = np.cross(a,b)
        if n[2] < 1.e-8:
            continue
        n /= np.linalg.norm(n)
        p = points*[scale,-scale,1]+[W/2,H/2,0]
        x0, y0 = np.maximum(0,np.floor(p[:,:2].min(0))).astype(int)
        x1, y1 = np.minimum([W,H],np.ceil(p[:,:2].max(0))).astype(int)
        if x0>=x1 or y0>=y1:
            continue
        ax, ay, az = p[1]-p[0]
        bx, by, bz = p[3]-p[0]
        det = ax*by-ay*bx
        py = np.arange(y0,y1)[:,None]+.5-p[0,1]
        px = np.arange(x0,x1)[None,:]+.5-p[0,0]
        u = (by*px-bx*py)/det
        v = (ax*py-ay*px)/det
        region = np.s_[y0:y1,x0:x1]
        z = p[0,2]+az*u+bz*v
        vis = (u>=-1.e-7)&(u<=1.0000001)&(v>=-1.e-7)&(v<=1.0000001)&(z>zbuf[region])
        if not np.any(vis):
            continue
        zbuf[region][vis] = z[vis]
        normals[region][vis] = n
        tu,tv = np.mean(uv,axis=0).astype(int)
        base = scene.textures[slot]['arr'][tv,tu,:3].astype(float)
        # Broad key, cool return and a top light. The recessed tablet stays dark.
        gain = .52 + .66*max(0,n@[-.63,.61,.48]) + .34*max(0,n@[.79,.21,.49])
        gain += .35*max(0,n@[.18,.92,.26]) + .16*n[2]
        fill = max(0,n@[-.68,.64,.35])**4*12 + max(0,n@[.7,.64,.31])**4*10
        rgba[region][vis] = [*np.minimum(255,base*gain+fill),255]

    # Horizon samples against the actual visible depth. Measure height over
    # the tangent plane, so a straight bevel never shadows itself.
    y,x = np.nonzero(rgba[:,:,3])
    def shade(y, x):
        nx,ny,nz = normals[y,x].T
        depth = zbuf[y,x]
        ao = np.zeros(len(x),np.float32)
        rim = np.zeros_like(ao)
        for k in range(8):
            theta = math.pi*k/4
            maximum = np.zeros_like(ao)
            for j, distance in enumerate([.07,.22,.54,1.15]):
                a = theta + (.13 if j%2 else 0.)
                d = max(1,scale*distance)
                i, t = round(math.cos(a)*d), round(math.sin(a)*d)
                delta = zbuf[(y+t).clip(0,H-1),(x+i).clip(0,W-1)] - depth
                dot = nx*(i/scale)-ny*(t/scale)+nz*delta
                r2 = (i*i+t*t)/scale**2 + delta*delta
                w = np.maximum(0.,dot/np.sqrt(r2)-.055)/(1+.26*r2)
                maximum = np.maximum(maximum,w)
                if j==0:
                    rim += (delta<-.115)*max(0., .63*math.sin(-a)-.51*math.cos(a)+.14)
            ao += maximum
        lum = (1.-.107*ao).clip(.39,1.0)
        rgba[y,x,:3] = np.minimum(255,(rgba[y,x,:3]+rim[:,None]*4.5)*lum[:,None])
    for start in range(0, len(x), 280000):
        shade(y[start:start+280000], x[start:start+280000])
    return Image.fromarray(rgba)


# The sheet is in print pixels. The carried sword is shown against a quiet
# block figure for orientation, drawn only on the backing of that panel.
def backing(w, h, hero=False):
    y,x = np.mgrid[0:192,0:128]
    if hero:
        l = 165 + 36*np.exp(-((x-64)/65)**2-((y-85)/109)**2) - .102*y
        tint = [-16,-6,0]
    else:
        l = 214 + 13*np.exp(-((x-54)/80)**2-((y-68)/111)**2) - .063*y
        tint = [0,1,-1]
    return Image.fromarray((l[:,:,None]+tint).astype(np.uint8)).resize((w,h),Image.Resampling.BICUBIC)


def dummy(card):
    w, h = card.size
    draw = ImageDraw.Draw(card, 'RGBA')
    def block(x, y, a, b, opacity):
        x,y,a,b = w*x/100,h*y/100,w*a/100,h*b/100
        draw.rectangle((x,y,x+a,y+b),fill=(64,75,86,opacity))
        draw.rectangle((x+a*.88,y,x+a,y+b),fill=(64,75,86,10))
        draw.rectangle((x,y+b*.91,x+a,y+b),fill=(64,75,86,12))
    block(42,7,18,21,50)
    block(38,29,26,36,63)
    block(38,65,26,4,84)
    block(38,69,12.8,31,48)
    block(51.2,69,12.8,31,48)
    for x in [25,65]:
        block(x,30,12,35,47)
        block(x-1,29,14,11,36)
        block(x-.4,53,12.8,8,28)


def font(kind, size):
    root = Path('/System/Library/Fonts/Supplemental')
    for fn in {'title':['Baskerville.ttc','Georgia.ttf','DejaVuSerif.ttf'],
               'label':['DIN Alternate Bold.ttf','Arial Bold.ttf','DejaVuSans-Bold.ttf'],
               'normal':['Arial.ttf','DejaVuSans.ttf']}[kind]:
        try:
            return ImageFont.truetype(str(root/fn if (root/fn).exists() else fn),size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def review_sheet(scene):
    paper, ink, copper = '#f1efea', '#1c2530', '#926634'
    sheet = Image.new('RGB',(5000,3300),paper)
    d = ImageDraw.Draw(sheet)
    def text(x, y, string, px, color=ink, face='label', anchor='lm'):
        d.text((x,y),string,font=font(face,px),fill=color,anchor=anchor)
    d.rectangle((0,0,5000,187),fill=ink)
    text(65,94,'16',64,'#c8aa75')
    d.line((187,50,187,140),'#7c8182',3)
    text(242,98,'OSTRAK OBLIVION',94,paper,'title')
    text(1250,99,'GOGMAZIOS    /    GREAT SWORD',43,'#bdc7cb')
    text(4214,100,'W1     /     SILHOUETTE STUDY',42,paper,'label','rm')
    for i, color in enumerate(CLAY.values()):
        x = 4292+109*i
        d.rectangle((x,57,x+96,130),fill=color,outline='#67717b',width=2)

    def title(x,y,n,caption):
        if n:
            text(x,y,n,43,copper)
            x += 77
        text(x,y,caption,43)
    def shot(rect, cam, clip=DRAW, target=None, span=None, margin=1.05, hero=False, ss=1.2):
        x0,y0,x1,y1 = rect
        w,h = x1-x0,y1-y0
        card = backing(w,h,hero)
        if clip==BACK:
            dummy(card)
        clay = render(scene,clip,(round(w*ss),round(h*ss)),cam,target,span,margin)
        clay = clay.resize((w,h), Image.Resampling.LANCZOS)
        # Diffuse plate shadow, with no change to the model's actual silhouette.
        shadow = clay.getchannel('A').filter(ImageFilter.GaussianBlur(24)).point(lambda a:a*.16)
        card.paste((26,37,48),(12,19,w+12,h+19),shadow)
        card.paste(clay,(0,0),clay)
        sheet.paste(card,(x0,y0))
    for left,right,number,caption,view in [
            (58,742,'01','DRAWN FRONT   +Z',camera()),
            (754,1438,'02','DRAWN REAR   −Z',camera(180)),
            (1450,2545,'03','DRAWN  3/4 HERO',camera(25,-8,-12.5)),
            (2557,2907,'04','EDGE   +X',camera(90))]:
        title(left+8,263,number,caption)
        shot((left,319,right,3240),view,hero=number=='03',ss=1.14)

    left, mid, right = 2964,3958,4940
    title(left,263,'05','SHEATHED BACK CARRY')
    title(mid,263,'','CHARGED SLAM POISE')
    shot((left,319,mid-12,1180), camera(), BACK, margin=1.067, ss=1.55)
    shot((mid,319,right,1180), camera(-11,9), POISE, margin=1.055, ss=1.55)
    title(left,1247,'06','FIVE T-STUDS   /   STEPPED ARCH')
    title(mid,1247,'','RICASSO NOTCH   /   BEAK')
    shot((left,1300,mid-12,2145),camera(-12,13),target=(0,41.1,0),span=14.35)
    shot((mid,1300,right,2145),camera(-10,-5),target=(.82,1.28,0),span=15.1)
    title(left,2210,'07','FORGED X-CHAINS   /   SHACKLES')
    title(mid,2210,'','GRIP   /   DRAPED CHAIN')
    shot((left,2263,mid-12,3240),camera(29,14,-4),target=(0,27.0,1),span=19.2)
    shot((mid,2263,right,3240),camera(-24,9,-26),target=(-1,-9.33,0),span=22.3)
    SHEET.parent.mkdir(exist_ok=True)
    sheet.save(SHEET,compress_level=4)
    print(SHEET.name, sheet.size)


if __name__ == '__main__':
    review_sheet(build())
