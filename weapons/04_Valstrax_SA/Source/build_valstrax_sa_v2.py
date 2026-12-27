#!/usr/bin/env python3
"""Paint and check Reddnaught Axe from the locked, supplied Free project.

Run python3 Source/build_valstrax_sa_v2.py. Dependencies are NumPy, Pillow
and the four local modules in _inputs. No editor, scene server or network.
"""
import base64
import copy
import hashlib
import io
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from uuid import uuid5, NAMESPACE_URL

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / '_inputs'
sys.path.insert(0, str(INPUT))
try:
    import numpy as np
    from PIL import Image, PngImagePlugin
except ImportError:
    # The workspace's default Homebrew interpreter can lack numeric packages.
    # Use an existing installation only. Never modify system site-packages.
    if __name__ != '__main__' or os.environ.get('VSA_REEXEC'):
        raise
    for python in ('/usr/bin/python3', str(Path.home() / '.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3')):
        if Path(python).is_file() and subprocess.run([python, '-B', '-c', 'import numpy, PIL'],
                                                     stderr=subprocess.DEVNULL).returncode == 0:
            os.execve(python, [python, '-B', *sys.argv], dict(os.environ, VSA_REEXEC='1'))
    raise

import deai_mc_tex as ink
import v1_build_valstrax_sa as rig

BEFORE = INPUT / 'v1_Valstrax_SA.bbmodel'
AFTER = ROOT / 'Model/Valstrax_SA_V2.bbmodel'
OUT = ROOT / 'Preview'
TEX = ROOT / 'Textures'
STATIC, FLOW = 512, 256
FX_ROWS = 96
PAD, PPU = 2, 4
SIDES = ('east', 'west')
CAPS = ('up', 'down')
CHANNELS = (*ink.CHANNELS, 'mer')
NATIVE = {'albedo':'color', 'normal':'normal', 'height':'height', 'mer':'mer'}
METAL = 'titanium'
CORE = 'carbon'
STEEL = 'gunmetal'
LEATHER = 'leather'
RED = 'lacquer'
EDGE = 'dragon_edge'
FIRE = 'afterburner'
# Low to high. The final two titanium chips are red reflections in the
# lower bevel. Cord and hide share a value range but have separate pigments.
SWATCH = {
    METAL:   '26314c 515d79 778ba9 99aec7 b8ccdf d6e8f4 effcff 995262 ff796c d01a33',
    CORE:    '0e1025 17192b 202237 2a2d47 393f5b 4d5877 7484a2 4e2844',
    STEEL:   '13162b 1e233d 2d3651 414e6b 5e7491 829bb8 b3cadb 69334d',
    LEATHER: '361c26 49262a 633530 774338 905840 a36b4a b87e55 561424 921f30 c63a3d',
    RED:     '410f29 69122a 981931 b92538 db343b f95543 ff9063',
    EDGE:    '65112c 961430 c52331 f63634 ff5942 ff8b55 ffd09a',
    FIRE:    '870b21 c31123 e41c25 ff3926 ff6828 ffaa45 ffd26c ffe9ae fff7e4'
}
RAMP = {k:np.array([list(bytes.fromhex(s)) for s in v.split()], np.uint8) for k,v in SWATCH.items()}
STEPS = {k:np.arange(len(v)) for k,v in RAMP.items()}
STEPS[METAL] = np.array([0,1,2,3,4,5,6,2,3,1])
STEPS[CORE] = STEPS[STEEL] = np.array([0,1,2,3,4,5,6,2])
STEPS[LEATHER] = np.array([0,1,2,3,4,5,6,1,2,3])
# Linear roughness and metal at the bottom of a groove and top of a rib.
RESPONSE = {METAL: (96,62,210,239), STEEL: (148,96,143,188), CORE: (170,134,23,51),
            LEATHER:(231,205,0,0), RED:(156,115,40,67), EDGE:(123,93,26,51), FIRE:(108,88,0,0)}
DEFAULT = dict(albedo=(24,26,43),normal=(128,128,255),height=128,roughness=184,
               metallic=0,emissive=(0,0,0),mer=(0,0,184))


def category(i):
    name = rig.cubes[i]['name']
    if 'phial_shutters_shutter' in name or 'dragon_phial_cage' in name:
        return CORE
    if 'draw_tube' in name:
        return STEEL
    return {rig.S:METAL, rig.B:CORE, rig.G:STEEL, rig.R:RED, rig.W:LEATHER, rig.H:EDGE}.get(rig.paint[i], FIRE)


def indices(a):
    return ink._rgb_key(a) if a.ndim == 3 else a


def join_tips(a):
    """Resolve cut ends inside each UV, never using a neighbor from padding.

    A replacement joins an existing stroke and is never an average color.
    Vectors stay unit length. Use *exact* neighbors even on data maps.
    """
    a = a.copy()
    for _ in range(32):
        ix = indices(a)
        lone = ink.singles(ix)
        check = ink.checker(ix)
        if not (lone.any() or check.any()):
            return a
        for y,x in zip(*np.nonzero(check)):
            a[y,x] = a[y,x+1]
        for y,x in zip(*np.nonzero(lone)):
            ns = ink.neighbors(y,x,*ix.shape)
            if any(np.array_equal(a[y,x],a[p]) for p in ns):
                continue
            p = min(ns, key=lambda k: int(np.max(np.abs(a[k].astype(int)-a[y,x]))))
            a[y,x] = a[p]
    raise AssertionError('brush topology')


def relief_normal(height):
    # Merge clipped, one-pixel tips of the Sobel field as complete +Y vectors.
    return join_tips(ink.normals(height))


def stamp(a, x, y, rows):
    h,w = a.shape
    for j,row in enumerate(rows,y):
        for i,c in enumerate(row,x):
            if c != '.' and 0 <= i < w and 0 <= j < h:
                a[j,i] = int(c)


def paint_face(i, side, w, h):
    """Paint in local span coordinates. +Z leads both broadside paintings."""
    name = rig.cubes[i]['name']
    family = category(i)
    broad, cap = side in SIDES, side in CAPS
    light = side in ('south','up')
    y,x = np.indices((h,w))
    u,v = (x+.5)/w, (y+.5)/h
    c = np.zeros((h,w),np.uint8)
    z = np.full_like(c,128)
    wing = name.startswith(('axe_wing','folding_','notched_prow','spine_slide'))
    # The three delta plates share a horizon. The small secondary cuts and
    # mirror catches are placed by hand at different distances from the tip.
    if family == METAL:
        value = dict(up=5, south=4, west=4, east=4, north=3, down=2)[side]
        c[:] = value
        if cap:
            c[u+.55*v < .54] = value+1
            if w>=5:
                c[:, -1] = value-1
                z[:, -1] = 125
        elif broad and wing and h >= 12:
            centers = {'delta_1':.55,'delta_2':.40,'delta_3':.27,'spine_A':.46,'spine_B':.46,
                       'upper_tine':.65,'upper_point':.51,'chine':.22,'edge_return':.61,
                       'quill':.34,'spear':.24,'splitter':.38,'lancet':.54}
            pos = next((p for n,p in centers.items() if n in name), .4)
            field = v+.23*u
            c[field<.29] = 5
            c[(field>.76)&(u>.26)] = 3
            c[(field>.96)&(u>.49)] = 2
            # Brushed draw, grouped along the spar, no grain noise.
            if w>=5:
                c[(x==1)&(v>.54)&(v<.80)] = 5
                c[(x==w-2)&(v>.20)&(v<.50)] = 3
                c[(x==0)&(v<.72)] = 5
                if w<7:
                    c[(x==0)&(v>.47)] = 4
                c[(x==w-1)&(v>.14)] = 1
                c[(x==w-1)&(v>.26)&(v<.53)] = 4
                if w==5:
                    c[(x==1)&(v>.54)&(v<.80)] = 4
                z[:,0],z[:,-1] = 132,124
                if h>=26:
                    c[(x==w-1)&(v>.62)&(v<.9)] = 0
                    c[(x==w-2)&(v>.82)] = 1
            # Icy sweep crossing the grind, two short counter-reflections.
            a = y + (x*2)//3 - int(h*pos)
            c[(a>=-2)&(a<4)&(u<.9)] = 5
            c[(a>=0)&(a<=1)&(u<.9)] = 6
            c[(x==0)&(v<(.28 if w>2 else .13))] = 6
            if h>34:
                c[(a>=6)&(a<8)&(u<.38)] = 5
            if w>=5 and ('spine' in name or 'delta' in name or 'dorsal' in name):
                c[(x==w-1)&(v>.83)&(v<.98)] = 7
            if 'delta_2' in name:
                # Twin comet inlays in the leading spar. One rides just
                # above the overlaid quill, one at the foot of the plate.
                stamp(c,1,12,('..00.','.090.','0990.','0980.','0880.','090..','00...'))
                z[13:18,2:4] = 125
                stamp(c,2,43,('...11','..110','..190','.1990','.1980','.1980','1990.',
                              '1900.','190..','10...','10...'))
                z[45:51,3:6] = 125
        else:
            c[(v+.42*u < .46)] = value+1
            c[(v+.31*u > 1.02)] = value-1
            if w>=4 and h>=6:
                c[(x==0)&(v<.71)] = 5
                c[(x==w-1)&(v>.17)] = 2
                z[:,0],z[:,-1] = 132,125
                # Swept shield brush, lifted at the fork and vent lips.
                a = y+x//2-h//2
                c[((a==0)|(a==1)) & (u<.8)] = 6 if light or broad else 5
                if name.startswith('thruster') or 'sweep' in name:
                    c[(v>.77)&(u>.6)] = 7
                    c[(v>.87)&(x==w-1)] = 8
                if 'fork' in name:
                    c[(v>.53)&(u<.24)] = 3
            elif w==2 and h>8:
                c[(x==0)&(v<.52)] = min(6,value+1)
                z[:,0] = 131
    elif family in (CORE,STEEL):
        # Satin facets. Recessed runs are confined to the rail or the slide.
        val = dict(up=4,south=3,east=2,west=2,north=1,down=1)[side]
        if 'draw_tube' in name:
            val = 2 if not light else 3
        if 'gasket' in name or 'tunnel' in name:
            val = 1 if light else 0
        c[:] = val
        r = v+.34*u
        if val:
            c[r>1.13] = val-1
            c[r<.41] = val+1
        if w>=4 and h>=5 and val:
            c[(x==0)&(v<.8)] = val+1
            z[:,0] = 132
            z[:,-1] = 125
            if w>=6 and h>=15:
                c[(u>.80)&(v>.54)] = val-1
                line = y+(x+1)//2
                shoulder = int(h*.33)+2
                c[(line==shoulder)&(u>.2)] = val-1
                c[(line==shoulder-1)&(u<.7)] = val+1
                z[(line==shoulder)&(u>.2)] = 123
                stamp(c,1,int(.64*h),('..33','333.','....','...1','..11'))
            if 'shutters' in name and broad:
                c[:] = 2
                stamp(c,0,0,('333333332','443333322','222222222','221111122','321111123',
                             '322222223','332222233','233222332','123333321','112333211'))
                z[3:5,2:7] = 122
                z[7:9,3:6] = 133
            if 'draw_tube' in name:
                c[(x==1)&(v>.2)] = 3
                c[v<.12] = 1
                z[3:5] = 124
            if 'phial_cage' in name or name.startswith('thruster'):
                c[(v<.32)&(x==w-1)] = 7
            if 'hooked' in name and broad:
                c[(u<.5)&(v<.32)] = 4
        elif h>=9:
            z[0:2] = 125
            if 'bevel' in name and wing:
                c[:] = 2
                c[v<.28] = 3
                c[v>.88] = 1
    elif family == LEATHER:
        # Two plies cross on the long walls. Dark oxblood underneath,
        # sun-faded upper twist. Soft elbow and thumb polish between laces.
        c[:] = 3 if side!='north' else 2
        c[(u+.82*v>1.24)] = 2
        if cap:
            c[:] = 1
        else:
            c[(v<.15)|(v>.85)] = 1
            if w>=4:
                stamp(c,0,4,('444.','4455','.44.','...1','..11'))
                stamp(c,w-4,13,('..11','11..','..44','.44.'))
            for y0,direction in [(1,1),(9,-1),(15,1)]:
                d = y-y0-(x if direction>0 else w-1-x)//2
                c[d==2],z[d==2] = 7,123
                c[(d>=0)&(d<=1)],z[(d>=0)&(d<=1)] = 8,131
                c[(d==0)&(u<.67)] = 9
            if broad and w==6:
                stamp(c,0,8, ('88....','788...','.788..','..7888','...799','....77'))
                z[10:12,2:4] = 133
    else:
        val = dict(up=4,south=4,east=3,west=3,north=2,down=1)[side]
        c[:] = val
        c[v+.3*u<.53] = val+1
        c[v+.27*u>1.] = val-1
        if family == EDGE:
            c[:] = 4
            c[u>.65] = 2
            c[(x==0)&(v<.78)] = 5
            c[(x==0)&(v<.22)] = 6
            z[:,0] = 133
        elif broad and w>=5 and h>=10:
            # Long red overlapping vanes. No tiled scale mesh.
            c[u<.14] = 1
            c[(u>.76)&(v<.8)] = 4
            c[(u>.49)&(v<.33)] = 5
            z[:,0] = 124
            z[:,-1] = 131
            for t,fall in ((.25,2),(.63,1)) if h>=26 else ((.52,1),):
                a = y+x*fall//2-int(h*t)-w//2
                c[(a>=0)&(a<=1)&(u<.73)] = 1
                c[(a>=-2)&(a<0)&(u>.28)] = 4
                z[(a>=0)&(a<=1)&(u<.73)] = 124
            if name.endswith('_web') and w>=12:
                # Widen the forward shadow into one dark wedge. Break the
                # very regular section cuts around the exposed sword midrib.
                c[(x+y<20)&(x<11)] = 2
                c[(x+y<14)&(x<7)] = 1
                c[(x+y<10)&(x<5)] = 0
                c[(y>26)&(x>7)&(x<13)&(v<.67)] = 3
                stamp(c,3,15,('.........55','.......5554','......5544.','....5544...',
                              '..55544....','..5544..22.','.444..222..','....222....',
                              '...2211....','..211......','.11........'))
                c[(x==1)&(v>.3)&(v<.8)] = 2
        elif 'rim' in name:
            c[v<.29] = 5
            c[v>.74] = 2
        if 'lens' in name:
            c[:] = 2
            c[(v+.36*u)<.64] = 4
    if side=='west':
        c,z = c[:,::-1],z[:,::-1]
    c = join_tips(c)
    return c, 126+c if family==EDGE else join_tips(z)


# Each beat is a hand-placed shift of an isotherm. Limit the palette of a
# given stage so stepped, overlapping geometry never re-ignites at a join.
BEATS = (0,1,3,4,5,4,2,1)


def flame(i,side,w,h,f):
    name = rig.cubes[i]['name']
    y,x = np.indices((h,w))
    u,v = (x+.5)/w,(y+.5)/h
    if i<rig.N:
        phase = f if 'plasma' in name else f-2*int(name.split('_')[1])
        distance = abs(u-.5)+abs(v-.5)
        base = 6.9 if 'plasma' in name else 5.5
        code = np.clip(np.floor(base+.54*BEATS[phase%8]-6.9*distance),1,8)
    else:
        kind,idx,*_ = rig.effects[name[:-6]]
        if kind=='jet':
            jet,j = idx
            # A traveling step crosses the outside of each square plume.
            # Coldest edge trails the white central jet, including its caps.
            beat = BEATS[(f-jet*2-j)%8]
            top,low = [(8,6),(6,4),(4,2),(2,0)][j]
            z = np.full_like(u, int(side=='up')) if side in CAPS else (1-v)
            if j==0:
                z = np.maximum(0,(z-.36)/.64)
            skew = np.floor(abs(2*u-1)*3)/3
            if side in CAPS:
                code = np.full_like(u, low if side=='up' else top)
            else:
                code = np.clip(np.floor(top+.39+.14*beat-2.48*z-.82*skew),low,top)
                code[0] = low
                code[-1] = top
        elif kind=='arc':
            code = np.clip(np.floor(2.45+.68*BEATS[(f-idx)%8]+2*v),2,7)
        elif kind=='spark':
            code = np.full((h,w),3+BEATS[(f+idx)%8])
        else:
            code = np.clip(np.floor(8.4+.28*BEATS[(f+idx)%8]-5.3*(abs(u-.5)+abs(v-.5))),3,8)
    code = join_tips(code.astype(np.uint8))
    # The plasma surface swells by one level per heat step.
    return code,125+code


def emission(rgb,mask):
    return ((rgb.astype(np.uint16)*mask[...,None]+127)//255).astype(np.uint8)


def material_maps(family,c,z):
    # Separate reflection paint from physical relief.
    color = RAMP[family][c]
    r0,r1,m0,m1 = RESPONSE[family]
    s = (z.astype(float)-120)/16
    rough = np.rint(r0+(r1-r0)*s).astype(np.uint8)
    metal = np.rint(m0+(m1-m0)*s).astype(np.uint8)
    intensity = np.zeros_like(z)
    if family==FIRE:
        intensity[:] = np.array([111,152,184,206,231,247,252,255,255],np.uint8)[c]
    if family==EDGE:
        intensity[:] = np.array([12,21,45,74,108,144,177],np.uint8)[c]
    return dict(albedo=color, normal=relief_normal(z), roughness=rough, metallic=metal, height=z,
                emissive=emission(color,intensity),mer=np.stack([metal,intensity,rough],axis=2))


def faces(e):
    w,h,d = [max(2,math.floor(PPU*length+.5)) for length in np.subtract(e['to'],e['from'])]
    return dict(north=(w,h),south=(w,h),east=(d,h),west=(d,h),up=(w,d),down=(w,d))


def group_uuid(layer):
    return str(uuid5(NAMESPACE_URL,'Tass/Valstrax_SA/V2/'+layer))


def filename(layer,key):
    return 'vsa_'+('fx_' if layer else '')+key+'.png'


def png(a,key):
    info = PngImagePlugin.PngInfo()
    if key in ('albedo','emissive'):
        info.add(b'sRGB',bytes([0]))
    data = io.BytesIO()
    im = Image.fromarray(a)
    if key=='albedo':
        # In Free textured mode the emissive shader reads 1-alpha as
        # brightness. Its output is opaque. RGB and MER stay independent.
        im.putalpha(32 if a.shape[0]>a.shape[1] else 255)
    im.save(data,format='PNG',pnginfo=info)
    return data.getvalue()


def blank(size,frames):
    result = {}
    for k in CHANNELS:
        value = np.array(DEFAULT[k],np.uint8)
        result[k] = np.broadcast_to(value,(frames,size,size)+value.shape).copy()
    return result


def padded(tile):
    return np.pad(tile,[(PAD,PAD)]*2+[(0,0)]*(tile.ndim-2),mode='edge')


def generate(original):
    model = copy.deepcopy(original)
    model.update(name='04  |  Valstrax  ·  Reddnaught Axe  /  V2',
                 resolution=dict(width=STATIC,height=STATIC),textures=[],texture_groups=[])
    # Keep the V1 face split. Reserve the occupied animation rectangle in the main
    # atlas so both layers can be flattened for UV inspection without aliasing.
    items = [[],[]]
    for i,e in enumerate(model['elements']):
        for side,(w,h) in faces(e).items():
            layer = int(bool(e['faces'][side]['texture']))
            items[layer].append((h,w,i,side))
    files = {}
    for layer,(size,frames,label) in enumerate(((STATIC,1,'01   /   Silver and obsidian'),
                                                (FLOW,8,'02   /   Dragon exhaust'))):
        group = group_uuid(label)
        model['texture_groups'].append(dict(name=label,uuid=group,is_material=True))
        sheets = blank(size,frames)
        skyline = np.zeros(size,int)
        if not layer:
            skyline[:FLOW+1] = FX_ROWS+1
        for h,w,i,side in sorted(items[layer],reverse=True):
            span = w+2*PAD
            ys = np.lib.stride_tricks.sliding_window_view(skyline,span+1).max(axis=1)
            x = int(ys.argmin())
            y = int(ys[x])
            skyline[x:x+span+1] = y+h+2*PAD+1
            assert y+h+2*PAD <= (FX_ROWS if layer else size)
            u,v = x+PAD,y+PAD
            model['elements'][i]['faces'][side] = dict(uv=[u,v,u+w,v+h],texture=layer)
            for frame in range(frames):
                if layer:
                    c,z = flame(i,side,w,h,frame)
                    family = FIRE
                else:
                    c,z = paint_face(i,side,w,h)
                    family = category(i)
                for k,a in material_maps(family,c,z).items():
                    sheets[k][frame,y:y+h+2*PAD,x:x+span] = padded(a)
        for k,stack in sheets.items():
            files[filename(layer,k)] = png(stack.reshape((frames*size,size)+stack.shape[3:]),k)
        for k,channel in NATIVE.items():
            name = filename(layer,k)
            tex = dict(name=name,uuid=group_uuid(name),internal=True,path='',width=size,height=size*frames,
                       uv_width=size,uv_height=size,group=group,pbr_channel=channel,visible=True,
                       render_mode='emissive' if layer and k=='albedo' else 'default',file_format='png',
                       source='data:image/png;base64,'+base64.b64encode(files[name]).decode())
            if layer:
                tex.update(frame_order_type='loop',fps=10,frame_time=2,frame_interpolate=False)
            model['textures'].append(tex)
    model['textures'].sort(key=lambda t:t['pbr_channel']!='color')
    for i,t in enumerate(model['textures']):
        t['id'] = str(i)
    return (json.dumps(model,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n').encode(),files


def read_maps(model,latest):
    if not latest:
        def raw(t):
            return np.asarray(Image.open(io.BytesIO(base64.b64decode(t['source'].split(',')[1]))))
        color,j1,j2,mer,height = [raw(t) for t in model['textures']]
        return [dict(albedo=color,mer=mer,height=height,metallic=mer[:,:,0],roughness=mer[:,:,2]),
                dict(emissive=j1[:,:,:3]),dict(emissive=j2[:,:,:3])]
    layers = []
    assert len(model['textures'])==8 and len(model['texture_groups'])==2
    for layer,g in enumerate(model['texture_groups']):
        assert g['is_material']
        size,frames = (FLOW,8) if layer else (STATIC,1)
        sub = {t['pbr_channel']:t for t in model['textures'] if t['group']==g['uuid']}
        assert model['textures'][layer]==sub['color'] and len(sub)==4
        for k,ch in NATIVE.items():
            t = sub[ch]
            assert t['width']==t['uv_width']==t['uv_height']==size and t['height']==frames*size
            assert t['name']==filename(layer,k) and t['internal']
            assert base64.b64decode(t['source'].split(',')[1],validate=True)==(TEX/t['name']).read_bytes()
            if layer:
                assert (t['fps'],t['frame_time'],t['frame_order_type'])==(10,2,'loop')
        maps = {k:np.asarray(Image.open(TEX/filename(layer,k))) for k in CHANNELS}
        assert maps['albedo'].shape==(frames*size,size,4)
        assert np.all(maps['albedo'][:,:,3]==(32 if layer else 255))
        maps['albedo'] = maps['albedo'][:,:,:3]
        for k,a in maps.items():
            assert a.shape==(size*frames,size)+np.shape(DEFAULT[k]) and a.dtype==np.uint8
        m,e,r = np.moveaxis(maps['mer'],-1,0)
        assert np.array_equal(m,maps['metallic']) and np.array_equal(r,maps['roughness'])
        assert np.array_equal(maps['emissive'],emission(maps['albedo'],e))
        assert np.any(e)
        if layer:
            assert sub['color']['render_mode']=='emissive'
            for k in ['albedo','emissive','mer']:
                assert len({a.tobytes() for a in np.split(maps[k],frames)})==frames
        layers.append(maps)
    return layers


def defects(a):
    ix = indices(a)
    return int(ink.checker(ix).sum()),int(ink.singles(ix).sum())


def tally(counts,k,a):
    check,lone = defects(a)
    entry = counts.setdefault(k,dict(checkerboards=0,orphans=0,tests=0))
    entry['checkerboards'] += check
    entry['orphans'] += lone
    entry['tests'] += 1


def tile_at(maps,face,frame):
    x,y,r,b = face['uv']
    offset = maps['emissive'].shape[1]*frame if frame else 0
    return {k:a[y+offset:b+offset,x:r] for k,a in maps.items()}


def measure(original,layers,latest):
    # One definition for both versions. Count exact matches even for
    # single-byte changes in a normal or scalar channel.
    owner = np.zeros((original['resolution']['height'],)*2,bool)
    counts = [0]*len(layers)
    mat,atlas = {},{}
    by_channel = {'static':{},'animated':{}}
    rims = frames = 0
    silver_luma = []
    standard = {'static':{},'animated':{}}
    guard = PAD if latest else 1
    minimum = owner.size
    z_min,z_max = 255,0
    err,blue = 0.,255
    for li,layer in enumerate(layers):
        for k,a in layer.items():
            tally(atlas,('animated.' if li else 'static.')+k,a)
            if k=='normal':
                blue = min(blue,int(a[:,:,2].min()))
                err = max(err,float(abs(np.linalg.norm(a/127.5-1,axis=2)-1).max()))
            if k=='height':
                z_min,z_max = min(z_min,int(a.min())),max(z_max,int(a.max()))
    for i,e in enumerate(original['elements']):
        assert len(e['faces'])==6
        for side,f in e['faces'].items():
            x,y,r,b = f['uv']
            layer = f['texture']
            dimension = original['textures'][layer]['uv_width']
            w,h = r-x,b-y
            assert (w,h)==(faces(e) if latest else rig.faces(e))[side] and not f.get('rotation')
            assert min(x,y,dimension-r,dimension-b)>=guard and min(w,h)>0
            minimum = min(minimum,w*h)
            area = owner[y-guard:b+guard,x-guard:r+guard]
            assert not area.any()
            area[:]=True
            counts[layer]+=1
            for frame in range(8 if layer else 1):
                sheet = layers[layer]
                tile = tile_at(sheet,f,frame)
                for k,a in tile.items():
                    scope = 'animated' if layer else 'static'
                    tally(by_channel[scope],k,a)
                    # The lab allows up to twelve levels of difference on
                    # data maps. Keep both baselines, including exact MER.
                    checks,orphans = ink.pixel_defects(a,k)
                    standard[scope][k] = standard[scope].get(k,0)+orphans
                    if latest:
                        assert checks==orphans==0
                    if latest:
                        dy = dimension*frame
                        actual = sheet[k][dy+y-PAD:dy+b+PAD,x-PAD:r+PAD]
                        assert np.array_equal(actual,padded(a)), (i,side,k,frame)
                if latest:
                    assert np.array_equal(tile['normal'],relief_normal(tile['height']))
                if layer:
                    continue
                family = category(i)
                color = tile['albedo'][:,:,:3]
                # Only diffuse materials are eligible for the diffuse rim test.
                if family in (CORE,LEATHER):
                    frame_hits,rim_hits = ink._edge_test(color)
                    frames += frame_hits
                    rims += rim_hits
                entry = mat.setdefault(family,dict(faces=0,pixels=0,quiet=0,lowest_face=1.,luma=[255.,0.],
                                                    roughness=[255,0],metallic=[255,0],rough_sum=0))
                entry['faces']+=1
                entry['pixels']+=w*h
                for k in ('roughness','metallic'):
                    a = tile[k]
                    entry[k] = [min(entry[k][0],int(a.min())),max(entry[k][1],int(a.max()))]
                entry['rough_sum']+=int(tile['roughness'].sum())
                luma = color @ [.2126,.7152,.0722]
                entry['luma']=[min(entry['luma'][0],float(luma.min())),max(entry['luma'][1],float(luma.max()))]
                if latest:
                    palette,steps = RAMP[family],STEPS[family]
                else:
                    key = rig.G if 'draw_tube' in e['name'] else rig.paint[i]
                    palette = rig.INK[rig.R if key==rig.H else key][:,:3]
                    steps = np.arange(len(palette))
                matches = (color[:,:,None,:]==palette).all(-1)
                matched = matches.any(-1)
                if family==METAL:
                    silver_luma.extend(luma[matches[:,:,:7].any(-1)].tolist())
                values = steps[matches.argmax(-1)[matched]]
                assert not latest or matched.all()
                quiet = int((abs(values-np.bincount(values).argmax())<=1).sum()) if values.size else 0
                entry['quiet']+=quiet
                entry['lowest_face'] = min(entry['lowest_face'],quiet/(w*h))
    for name,a in mat.items():
        lo,hi = a['luma']
        a['delta_L_pct'] = round((hi-lo)/2.55,3)
        a['luma'] = [round(lo,4),round(hi,4)]
        a['roughness_mean'] = round(a.pop('rough_sum')/a['pixels']/255,5)
        a['quiet_pct'] = round(a['quiet']/a['pixels']*100,3)
        a['min_face_quiet_pct'] = round(a.pop('lowest_face')*100,3)
    mat[METAL]['silver_only_delta_L_pct'] = round((max(silver_luma)-min(silver_luma))/2.55,3)
    totals = {k:sum(val[k] for channels in by_channel.values() for val in channels.values())
              for k in ('checkerboards','orphans','tests')}
    full = {k:sum(v[k] for v in atlas.values()) for k in ('checkerboards','orphans')}
    return dict(materials=mat,unpadded=totals,lab_orphans=standard,by_channel=by_channel,atlas=full,atlas_by_channel=atlas,
                matte_white_rims=rims,matte_dark_frames=frames,normal_min_blue=blue if latest else None,
                normal_max_length_error=round(err,7) if latest else None,height=[z_min,z_max],
                uv=dict(positive_determinants=sum(counts),min_determinant=minimum,overlaps=0,
                        bounds_errors=0,faces_by_texture=counts,edge_extrusion_px=guard))


def profiles(m,layers):
    lookup = {e['name']:e['faces'] for e in m['elements']}
    count = 0
    for frame in range(8):
        for jet in (1,2,3):
            for side in ('north','south','east','west'):
                for channel in ('albedo','emissive'):
                    # Piece widths differ. Check the full cross section, plus
                    # both extremes of every row, through all four segments.
                    rows = []
                    for step in (1,2,3,4):
                        face = lookup[f'plume_{jet}_{step}_light'][side]
                        assert face['texture']==1
                        a = tile_at(layers[1],face,frame)[channel][::-1].astype(int)
                        assert (np.diff(a,axis=0)<=0).all(),(frame,jet,side,step,channel)
                        rows.append(a[:,a.shape[1]//2])
                        if channel=='albedo':
                            assert (a[0]==RAMP[FIRE][10-2*step]).all() and (a[-1]==RAMP[FIRE][8-2*step]).all()
                    assert (np.diff(np.vstack(rows),axis=0)<=0).all()
                    count+=1
    return count


def verify_rig(v1,v2):
    def frozen(m):
        return dict(elements=[{k:v for k,v in e.items() if k!='faces'} for e in m['elements']],
                    groups=m['groups'],outliner=m['outliner'],animations=m['animations'])
    a,b = frozen(v1),frozen(v2)
    assert a==b and all(e['type']=='cube' for e in v2['elements'])
    assert rig.locked_digest(v1)==rig.T2_LOCK and v1['animations']==rig.animations
    assert rig.cubes==[dict(e,faces={}) for e in v1['elements']]
    assert all(bool(f['texture'])==bool(v2['elements'][i]['faces'][s]['texture'])
               for i,e in enumerate(v1['elements']) for s,f in e['faces'].items())
    k = rig.Kinematics(rig.structural(v2))
    pairs = int(np.triu(k.cross).sum())
    assert pairs==14162
    summary,poses = {},{}
    for clip in v2['animations']:
        name = clip['name']
        n = rig.DURATION[name]
        keys = k.sample(name,np.arange(n+1)/rig.FPS)
        poses[name] = keys
        dense = k.sample(name,np.linspace(0,clip['length'],1001))
        for pose in np.concatenate([keys,dense]):
            gap = np.maximum(k.xgap,k.separation(pose))
            assert not (k.cross & (gap < -rig.TOL)).any()
            assert rig.connected(gap<=rig.TOL).all()
        proofs = [rig.certify(k,l,r) for l,r in zip(keys,keys[1:])]
        summary[name] = dict(frames=n,fps=clip['snapping'],samples=len(dense),intervals=len(proofs),
                             subintervals=sum(u for u,_ in proofs),max_bisections=max(d for _,d in proofs),
                             keyframes=sum(len(t['keyframes']) for t in clip['animators'].values()))
    assert np.array_equal(poses[rig.SWEEP][5:31],poses[rig.RETURN][7:33][::-1])
    gate = rig.fx_channels(v2['animations'][1],rig.gate,'position',[0,42/24])
    assert np.allclose(gate,[[0,0,0],[0,2.12,.95]])
    return dict(geometry_hierarchy_animation_identical=True,cubes=len(b['elements']),groups=len(b['groups']),
                structural_cubes=rig.N,meshes=0,clips=summary,shutter_delta_bb=gate[1].tolist(),
                parity_sha256={k:rig.digest(v) for k,v in b.items()},
                sat=dict(cross_assembly_pairs=pairs,tolerance_bb=rig.TOL,penetrations=0,detached=0,
                         dense_samples=sum(s['samples'] for s in summary.values()),
                         continuous_intervals=sum(s['intervals'] for s in summary.values()),
                         scope='Moving structural assemblies, excluding fixed internal overlaps and intentional VFX contacts.'),
                boundary_errors_bb=rig.verify_joins(v2),tangents_match=True,
                vfx=rig.verify_effects(v2,k,poses[rig.SWORD][0]))


def main():
    if not __debug__:
        raise RuntimeError('Verification requires Python assertions')
    for directory in (AFTER.parent,TEX,OUT):
        directory.mkdir(exist_ok=True)
    v1 = json.loads(BEFORE.read_bytes())
    assert rig.locked_digest(v1)==rig.T2_LOCK
    payload,files = generate(v1)
    assert (payload,files)==generate(json.loads(BEFORE.read_bytes()))
    for name,data in files.items():
        (TEX/name).write_bytes(data)
    AFTER.write_bytes(payload)
    v2 = json.loads(AFTER.read_bytes())
    rig_report = verify_rig(v1,v2)
    layers = read_maps(v1,False),read_maps(v2,True)
    before,after = measure(v1,layers[0],False),measure(v2,layers[1],True)
    for scope in ('atlas','unpadded'):
        assert after[scope]['orphans']==after[scope]['checkerboards']==0
    assert after['matte_white_rims']==after['matte_dark_frames']==0
    assert 120<=after['height'][0]<=after['height'][1]<=136
    assert after['normal_max_length_error']<=.007 and after['normal_min_blue']>=248
    for k,a in after['materials'].items():
        assert a['min_face_quiet_pct']>={METAL:65,CORE:75,LEATHER:60}.get(k,50)
    assert after['materials'][METAL]['silver_only_delta_L_pct']>=70
    leather = after['materials'][LEATHER]
    assert abs(leather['roughness_mean']-.85)<.02 and leather['metallic']==[0,0]
    report = dict(v1=before,v2=after,rig=rig_report,deterministic_model_and_pngs=True,
                  source_sha256=hashlib.sha256(BEFORE.read_bytes()).hexdigest(),
                  flipbook=dict(frames=8,fps=10,monotonic_profiles=profiles(v2,layers[1]),
                                tests='3 jets x 4 side faces x 8 frames x albedo and emitted RGB'),
                  definitions=dict(
                      unpadded='All face texels including edges. Orphans have no identical 4-neighbor within the same face. 1x1 exempt. Checker = exact 2x2 AB/BA.',
                      lab_orphans='Supplemental supplied pixel_defects test. Albedo exact. Other maps use tolerance 12.',
                      silver_only='Used titanium pixels only, excluding ruby and warm bounce accents in both versions.',
                      coverage='V1 albedo, MER, height, MER.R, MER.B and animated RGB. V2 six separate channels plus packed MER on both layers. Counts include component and packed tests.',
                      matte='Carbon and leather. Reference _edge_test on all four edges, including uniformly dark faces.',
                      quiet='Area within one ramp step of each face mode. Collection by corresponding part, off-ramp inlays excluded from quiet count.',
                      delta_L='Full range of encoded Rec.709 luma in percent of 255, including inlays.',
                      normals='OpenGL +Y, local Sobel derivatives. Merge isolated quantized vectors to nearest neighboring vector.',
                      packed='Metallic / emission strength / roughness. RGB emission = round(albedo * G / 255).'))
    print('UV, motion, assembly SAT and all texture checks passed.',flush=True)
    import plates
    plates.publish(BEFORE,AFTER,layers,OUT)
    outputs = [AFTER,*(TEX/name for name in files),*(OUT/n for n in
               ('pbr_hero.png','before_vs_after.png','pbr_channels_sheet.png'))]
    report['sha256'] = {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in outputs}
    (OUT/'deai_metrics.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps(dict(sat=rig_report['sat'],uv=after['uv'],textures=after['unpadded'],
                          normal_min_blue=after['normal_min_blue'],height=after['height'])))


if __name__=='__main__':
    main()
