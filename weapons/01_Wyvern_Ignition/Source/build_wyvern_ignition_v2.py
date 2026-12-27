#!/usr/bin/env python3
"""Wyvern Ignition "Impact" • editable pixel plates, native PBR and offline proofs.
Run with Python 3, NumPy and Pillow. _inputs is read only. No DCC or network.
"""
import base64
import copy
import hashlib
import io
import json
import math
import os
from pathlib import Path
import sys
from unittest.mock import patch

sys.dont_write_bytecode = True
try:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
except ImportError:
    # The system python on the authoring Mac is bare. Reuse its installed runtime.
    py = Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3'
    if py.exists() and not py.samefile(sys.executable):
        os.execv(py, [str(py), '-B', *sys.argv])
    raise

ROOT = Path(__file__).resolve().parents[1]
INP, TEX, PRE = [ROOT/f for f in ('_inputs', 'Textures', 'Preview')]
V1 = INP/'v1_Wyvern_Ignition.bbmodel'
V2 = ROOT/'Model/Wyvern_Ignition_V2.bbmodel'
sys.path.insert(0, str(INP))
import v1_build_wyvern_ignition as old
import deai_mc_tex as pen
import preview_bbmodel_fast as fast
import preview_pbr as studio

SIDES = ('east', 'west')
SIZE = (512, 256)
PAD = 2
FRAMES = 8
MAPS = (*pen.CHANNELS, 'mer')
ANIM = 'emissive_anim'
PNG = lambda name: TEX/(name+'.png')


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def raw(t):
    return base64.b64decode(t['source'].split(',')[1], validate=True)


def source_data():
    """Recover the two unembedded V1 data maps in memory, verify paint provenance."""
    doc = json.loads(V1.read_text())
    static = {k:v for k,v in doc.items() if k != 'animations'}
    assert sha(json.dumps(static, sort_keys=True).encode()) == old.T2B_STATIC
    maps = {}
    def capture(image, path):
        maps[path.stem[3:]] = np.array(image)
    with patch.object(old, 'texture_asset', capture):
        old.pack_atlas()
    assert doc['elements'] == old.elements
    for t in doc['textures']:
        assert sha(raw(t)) == old.T2B_PNG[t['name']]
    assert np.array_equal(maps['albedo'], Image.open(io.BytesIO(raw(doc['textures'][0]))))
    return doc, maps, np.array(Image.open(io.BytesIO(raw(doc['textures'][1])))).reshape(8,32,32,4)


# Seven value steps. The last swatches on the metal ramps are heat reflections.
# Endpoints are roughness and metallic in bytes, independent of pigment value.
def palette(key, colors, rough, metal, extra=(), limit=45):
    pen.RECIPES[key] = pen.Recipe(colors, rough, metal, limit, extra)
    if metal[0] >= 180:
        pen.METALS.add(key)


palette('gunmetal', '22253b 30344c 3f4c67 52627a 7894ac adcbdd cae9f5 745265 966968',
        (71,96), (212,233), (2,3))
palette('razor', '292b43 3b3b5b 5c7293 849fbc afcbdc d1e7ee e5f5fb 885f70 b37763',
        (62,88), (219,239), (2,2))
palette('oxide', '30243b 43273a 593441 74404a 935557 b97a65 e0afa0 634360',
        (79,103), (194,222), (2,))
palette('blueing', '202238 282f4c 344464 476387 718fad abc9d7 d5eff0 674267 9c5657',
        (70,97), (211,232), (2,3))
palette('soot', '191929 242439 35354d 49435b 664762 93515a c07b61',
        (117,182), (84,162), limit=55)
palette('enamel', '18273f 1d3953 235172 316b91 508eb1 85b6c9 c8dfe1 ddc6b8 8d7a89',
        (98,146), (44,90), (6,4), limit=80)
palette('brass', '502739 703638 934b36 bd713b dc9947 f2c46a ffe7a3 995040',
        (62,89), (220,234), (2,))
palette('tanned_leather', '482334 5d2931 743437 883f36 9e513c a95c43 ba7550',
        (215,232), (0,0), limit=38)
palette('ember', '43182d 632036 8d2a30 af3925 e05b21 f89032 ffc750',
        (137,171), (0,0), limit=100)
pen.MATTE_FACES.add('soot')
INK = 7
MARK = (
    '######..######..######',
    '######..######..######',
    '....##..##..##......##',
    '....##..##..##......##',
    '...###..##..##..######',
    '...##...##..##..######',
    '..###...##..##..##....',
    '..##....##..##..##....',
    '..##....######..######',
    '..##....######..######',
)
STENCIL = np.array([[c == '#' for c in row] for row in MARK])


def alloy(n, side):
    face = side in SIDES
    if n.startswith(('forward_', 'rear_shaft','pommel_1','pommel_2','pommel_4')):
        return 'tanned_leather'
    if n.startswith('B_vent_cavity') and side == 'west':
        return 'ember'
    if n.startswith('cheek_') and face and ('pos' in n) != (side=='east'):
        return 'soot'
    if n.startswith('flap_') and side == ('down' if 'front' in n else 'up'):
        return 'soot'
    if n.startswith(('A_U_', 'supply_aft', 'supply_fore','trigger_', 'bolster_', 'front_ferrule',
                     'pommel_3','rivet_1_', 'rivet_-1_')) or n.endswith('_bolt'):
        return 'brass'
    if n.startswith(('fuller_27','fuller_30','lip_')): return 'gunmetal'
    if '_barrel_' in n or n in ('twin_seat','bucket_floor'):
        return 'soot' if side in ('south','down') or n=='bucket_floor' else 'blueing'
    if n.startswith(('mid_', 'flap_', 'primary_', 'fore_', 'aft_', 'feed_', 'supply_', 'bucket_')):
        return 'blueing'
    return dict(edge='razor', steel='gunmetal', spine='oxide', blue='enamel',
                cowl='blueing', grip='soot', brass='brass')[old.materials[n]]


def plates(side):
    """One painting over ten stair-stepped receiver plates, in reading order."""
    y,x = np.indices((28,52))
    a = x if side=='east' else 51-x
    c = np.full(x.shape, 3)
    c[(a<5) | (y>13) | (a+y>43)] = 2
    c[(a<2) | (y>20) | (a+y>50)] = 1
    c[(y<5) & (a>=8) & (a+y<44)] = 4
    c[(y==0) & (a>=10) & (a<41)] = 5
    c[(a>5) & (a<24) & (y>17) & (y<24) & (a+y<42)] = 3
    c[(a<5) & (y>7) & (y<21)] = 0
    c[(a>=8) & (a<=14) & (y==25)] = 4
    # Enameled return lip, reflected skylight, worn witness on the blind side.
    if side=='east':
        c[1:15,5:29] = 2
        c[1:8,6:29] = 3
        c[16:19,14:20] = 3
        c[2:12,6:28][STENCIL] = INK
        c[14:15,6:13] = 5
        c[14:15,15:18] = 5
        c[6:8,30:33] = 4
        c[2:6,31:34] = 4
        c[1:3,33:39] = 5
        c[3:4,33:36] = 5
    else:
        band = x + y*3//2
        c[(band>=21)&(band<33)&(y<12)] = 4
        c[(band>=25)&(band<29)&(y<9)] = 5
        c[(band>=34)&(band<37)&(y<6)] = 4
        c[9:11,24:30] = 3
        c[10:12,26:30] = 2
        c[4:6,38:41] = 4
        c[5:7,39:43] = 4
        c[13:22,39:48] = 1
    return c


BLUE = {s:plates(s) for s in SIDES}


def blade(n, side, mat, x, y, u, v, w, h):
    """Distance from the nose synchronizes grind, sky and floor across both flats."""
    p = u + (v*5)//4 + (0 if side=='east' else 3)
    if n.startswith(('fuller_27','fuller_30')):
        return np.select([y<2, y==h-1, x<2, x+y>10], [0,3,1,2], 1)
    if n.startswith('lip_'): return np.where(y<2,2,4)
    if mat=='razor':
        if n in ('tip_land','tip_bridge','razor_cap'):
            c = np.where(x==0, 6, 4)
            c[(y>4) & (y<13)] = 5
            c[(y>17) & (y<22)] = 3
            if n=='razor_cap': c[:]=np.where((y>12)&(y<24),5,6)
            return c
        edge = n.endswith('_edge')
        # Vary the *width* of the reflection. Only two interruptions touch the apex.
        c = np.full(x.shape, 3 if edge else 2)
        if not edge:
            c[(y<2)] = 1
            c[(y==0) & ((u<31)|(u>62))] = 0
            c[(y==1) & ((u<25)|((u>70)&(u<92)))] = 7
            c[(y==1)&(u>78)&(u<86)] = 8
            c[(y==2)&(u>=12)&(u<25)]=7
            c[(y==2)&(u>=14)&(u<19)]=8
            c[(y>=3)&(u>8)&(u<30)] = 3
            c[(y==5)&(u>68)] = 3
        else:
            c[y>=1] = 4
            if w<=8: c[(y==0)&(x<3)]=4
            c[(y==3)] = 6
            c[(y==2) & ((u<15)|((u>=52)&(u<80)))] = 5
        for a,b in ((36,43),(72,83),(114,119)):
            if edge or w>3:
                m=(p>=a)&(p<b)&(y>=(0 if edge else 2))
                c[m] = 5 if edge else 4
                c[m & (p>=a+3) & (p<b-2)] = 6 if edge else 5
        if edge:
            for start, depth in [(29,2),(83,1)]:
                c[(u>=start)&(u<start+2)&(y>=4-depth)] = 1
                c[(u>=start+2)&(u<start+4)&(y==3)] = 4
        return c
    # The two pocket floors catch less of the sky. Brush marks follow the long grind.
    c = np.full(x.shape,3)
    c[(v<16) | ((u>69)&(v<21)) | ((u<40)&(v>26))] = 2
    c[(v<10) | ((u>93)&(v<23))] = 1
    c[(v==24)&(u>=67)&(u<85)] = 4
    c[(v==25)&(u>=73)&(u<79)] = 4
    c[(v==19)&(u>43)&(u<52)] = 2
    if n=='fuller_sill': c[:] = 4
    if n=='tip_shoulder': c[:] = np.where(x<2,4,3)
    for a,b in ((36,43),(72,83),(114,119)):
        m=(p>=a)&(p<b)&(v>=12)
        c[m]=4
        c[m&(p>=a+3)&(p<b-2)]=5
        c[m&(p>=a+4)&(p<b-3)&(v>=15)&(v<26)]=6
        c[(p>=b+3)&(p<b+5)&(v>=16)&(v<23)] = 4
    return c


def hide(n, side, x, y, w, h):
    # The staggered seam is set into the pad. Lower values mark compressed folds.
    if side in ('up','down'): return np.full_like(x,2)
    along, across = (x,y) if side in SIDES else (y,x)
    if 'shaft' in n:
        lines = ('22334433322334433','23333332223333322',
                 '33222333333322233','32211333332111333')
        if n=='forward_shaft':
            lines = ('233344333322333443','333333332223333333',
                     '233332233333223333','221112333321123332')
        if side=='west': across = 3-across
        if side=='north': across = 3-across
        c = np.array([[int(i) for i in row] for row in lines])[across,along]
        if side in SIDES:
            for a in ((2,8,13) if n=='rear_shaft' else (4,9,14)):
                c[(across==1)&(along>=a)&(along<a+2)] = 6
        if side=='north': c = np.maximum(0,c-1)
        return c
    if 'pommel' in n:
        return np.select([across==0,across>=3], [4,2],3)
    return np.select([across<2,across>=4,along==0], [4,1,3],2)


def drybrush(e, side, w, h, mat):
    """Wide value groups first. Most tiny surfaces need only a single turned edge."""
    n = e['name']
    face = side in SIDES
    y,x = np.indices((h,w))
    u = x+round(4*(37.5-e['to'][1]))
    v = y+round(4*(3.5-e['to'][2]))
    a,b,L,D = (x,y,w,h) if w>=h else (y,x,h,w)
    key = dict(up=4,south=4,east=3,west=3,down=2,north=1)[side]
    c = np.full((h,w),key)
    if D>=3:
        c[b==0] = min(key+1,5)
        c[b==D-1] = max(key-1,1)
    if D>=5 and L>=7:
        c[(a+b<L*.62)&(b<3)] = min(key+1,5)
        c[(a+b>L*1.18)&(b>1)] = max(key-1,1)
        c[(a>=L//3)&(a<L//3+3)&(b==D-2)] = max(key-1,1)
    if mat=='tanned_leather':
        c=hide(n, side, x,y,w,h)
    elif mat=='ember':
        c = np.select([y<2, y>h-3, x+y//2<5, x+y//2>9], [0,1,2,3],4)
    elif face and n.startswith(('armor_','receiver')):
        left = round(4*(e['from'][1]-6.5 if side=='east' else 19.5-e['to'][1]))
        return BLUE[side][v,left+x].copy()
    elif face and mat in ('gunmetal','razor') and not n.endswith('_sleeve') and not n.startswith('B_'):
        c=blade(n,side,mat,x,y,u,v,w,h)
    elif mat=='razor' and side in ('up','north'):
        c[:] = 5
        c[(a<L*.25)|(a>L*.71)] = 4
        c[(b==0)|(b==D-1)]=6
        if side=='north' and n.endswith('_edge'):
            dist = y+round(4*(37.5-e['to'][1]))
            c[((dist>=29)&(dist<31)) | ((dist>=83)&(dist<85))] = 1
    elif mat=='brass':
        c[:] = min(4,key)
        if D>=2:
            c[b==0]=min(5,key+1)
            c[b==D-1]=max(1,key-1)
        if L>=5:
            c[a<2]=max(1,key-1)
            if L>=8: c[a>=L-2]=1 if side!='south' else 3
            # Hammered light on the outside radius. Shorter catches on alternate tubes.
            if side not in ('down','north'):
                offset = int(n.split('_')[2]) if n.startswith('fuel_') else 0
                mid = min(L-4,L//3+offset)
                c[(a>=mid)&(a<mid+3)&(b<max(1,D//2))] = 6
                if L>=12: c[(a>=L-5)&(a<L-2)&(b==0)] = 5
            if n=='A_U_barrel' and face:
                c[:] = np.array([1,2,3,2,1])[b]
                c[(a>=10)&(a<=15)] = 0
                c[(a<5)&(b==2)] = 5
                c[(a>=17)&(a<21)&(b==2)] = 4
                c[(a>6)&(a<9)&(b>=2)] = 1
            if n.startswith(('A_U_arch','A_U_elbow','A_U_return')) and face:
                c[:]=np.where(b==0,4,2)
                c[(b==1)&(a>1)&(a<6)]=5
                c[b==D-1]=1
        if n.endswith('_bolt') or n.startswith('rivet_'):
            c[:]=5 if face else 2
            if face: c[y==0]=6
    elif n.endswith('_sleeve') and face:
        c = np.select([x<2,x>=w-2,y==0,y==2], [1,2,5,1],3)
        c[(x>=3)&(x<6)&(y==1)] = 4
    elif n=='blue_collar' and face:
        c[:]=np.array([4,4,3,3,2,1])[:,None]
        for i in (2,6,10):
            c[2:4,i:i+2] = 1
            c[2,i:i+2] = 5
    elif n.startswith('rivet_bracket') and face:
        c[:]=np.where(x<2,3,2)
        c[x==w-1]=1
        c[(x==0)&(y>3)&(y<8)] = 6
    elif n.startswith('spine_') and face:
        c[:] = 3
        c[(v>=6)&(v<9)] = 2
        c[(v>10)|(u<10)] = 2
        c[(v==0)|(v==1)] = 4
        c[(v>=12)&(u>43)] = 1
        c[(u+v>=44)&(u+v<=51)] = 4
        c[(u+v>=51)&(u+v<=55)&(v<8)] = 3
        c[(u>=29)&(u<36)&(v==10)] = 4
        c[(v==8)&(u>=12)&(u<19)] = 7
        c[(u>=21)&(u<=23)&(v>=9)] = 1
        c[(v==6)&(u<33)] = 0
        if n=='spine_rail':
            c[3:5,1:7]=4
            c[4:6,2:6]=3
            c[4:6,12:14]=2
            c[5:7,11:13]=2
            c[2:4,17:19]=1
            c[4,17:19]=5
        if n=='spine_nose':
            c[1:3,4:22]=1
            c[3:5,3:8]=2
            c[5,10:14]=4
            c[4:6,23:25]=1
            c[6,23:25]=5
            c[5,16:21]=7
    elif n.startswith('bow_') and face:
        c = np.select([y==0,y==h-1,x<2], [4,2,2],3)
        if w>=10: c[1,3:8]=4
    elif mat=='soot':
        c[:] = np.where(b==0,2,1)
        if n=='bucket_floor' or 'barrel' in n:
            c[(b>D//2)&(a>1)] = 0
        if n.startswith(('flap_', 'shroud','cheek_')):
            c[(a<max(2,L//3))&(b==0)]=4
    elif n.startswith('cheek_') and face:
        # Heat tint at the tips, violet temper below the silver-blue lip.
        c[:] = 3
        c[v>=3] = 2
        c[(v<-4)&(u>13)] = 2
        c[(v==-7)|(v==-8)] = 7
        c[v<=-9] = 4
        c[(v<=-9)&(u>10)&(u<22)] = 5
        if '_rib_' in n:
            c[x==w-1] = 1 if w>3 else 2
            c[(x==0)&(y<6)] = 4
            c[(x==0)&(y>=6)] = 5
            if w>=6:
                c[2:4,1:4]=7
                c[4:6,2:5]=2
                c[0,1:5]=5
                c[7:9,2:4]=1
        if n.endswith('sill'):
            c[(y>=2)&(u<31)] = 4
            c[(y==3)&(u>16)&(u<28)] = 6
            c[(y==0)&(u>13)&(u<31)] = 1
            c[(y==1)&(u>21)&(u<27)] = 2
        if '_merlon_' in n: c[:] = 5
    elif n=='bucket_skirt' and face:
        c[:] = 2
        c[y==0] = 1
        c[(x+y>8)&(x+y<18)] = 3
        c[(y>=h-2)&(x<18)] = 4
        c[(y==0)&(x>4)&(x<20)] = 0
        c[(y==h-1)&(x>=4)&(x<13)] = 5
    elif '_barrel_' in n:
        c[:] = np.where(b<2, 7, 1)
        c[(b==0)&(a<L//2)] = 8
    elif '_miter_' in n or '_cuff_' in n:
        c[:] = 4 if side=='south' else 1
        c[b==0] = 5 if side=='south' else 3
    elif n.startswith('flap_'):
        c[:] = 4 if side=='south' else min(key,3)
        c[(b==0)&(a<L*.6)] = 5 if key>=3 else 3
    elif n.startswith('B_vent_louver') and face:
        c[:] = 4
        c[(a>1)&(a<6)] = 5
    if side=='east': c=c[:,::-1]
    if side=='up': c=c[::-1]
    return c.copy()


def relief(e, side, w, h, mat):
    """Tool profiles, independent of painted sky. Never emboss a specular stroke."""
    n = e['name']
    y,x = np.indices((h,w))
    a,b,L,D = (x,y,w,h) if w>=h else (y,x,h,w)
    z = np.full((h,w),128)
    if mat=='tanned_leather':
        if 'shaft' in n:
            folds = [126,127,129,130,129,125,124,127,129,129,128,124,124,127,130,129,126,125]
            z[:] = np.array(folds)[a]
        else: z[:] = np.where(b==0,130,126)
    elif mat=='brass':
        z[:] = 130
        if D>=3:
            z[b==0]=128
            z[b==D-1]=126
            z[b==1]=134
        elif L>=6:
            z[(a<2)|(a>=L-2)]=125
            z[(a>=2)&(a<4)]=133
    elif mat=='razor' and side in SIDES and n.endswith('_edge'):
        dist = x+round(4*(37.5-e['to'][1]))
        z[:] = 131
        z[(dist>=29)&(dist<31)] = 120
        z[(dist>=83)&(dist<85)] = 124
    elif mat=='razor' and side in SIDES and n.endswith('_bevel'):
        z[:] = np.array([125,126,128,130,131,133])[y]
    elif side in SIDES and n.startswith(('heel_land','rise_','bridge','shoulder','flat','spine_step')):
        # Shared uninterrupted planes between coplanar blocks. End the profile
        # at the joint with the bevel, not at each individual cube.
        v=y+round(4*(3.5-e['to'][2]))
        z[:]=np.where(v<17,127,128)
        z[y>=h-2]=130
    elif mat=='soot':
        z[:] = np.where(b<2,126,123)
    elif mat=='ember':
        z[:] = 125
    elif n.startswith(('receiver','armor_')) and side in SIDES:
        z[:] = 128
        if n not in ('receiver_web','receiver_foot'):
            z[y==0]=132
            z[y==1]=130
    elif min(w,h)>=2:
        z[b==0] = 132
        z[b==D-1] = 126
        if D>=5: z[b==1] = 130
        if n.startswith(('fuller_27','fuller_30')): z[:]=np.where(y<2,122,125)
    if side=='east': z=z[:,::-1]
    if side=='up': z=z[::-1]
    return z.astype('uint8')


def paint(e, side, w, h):
    mat=alloy(e['name'],side)
    c=drybrush(e,side,w,h,mat).astype('uint8')
    z=relief(e,side,w,h,mat)
    # Join clipped tips on each region independently. A mark cannot alter the grind.
    pen.cluster(c,c)
    pen.cluster(z,z)
    tile=pen.channels(mat,c,z)
    tile.maps['mer']=pack_mer(tile.maps)
    return tile


def pack_mer(maps):
    return np.dstack([maps['metallic'],maps['emissive'].max(-1),maps['roughness']])


def shell(f):
    u,v,U,V=f['uv']
    return (math.floor(u),math.floor(v),math.ceil(U),math.ceil(V))


def rect(a, bounds):
    x,y,X,Y=bounds
    return a[y:Y,x:X]


def layout(model):
    """Re-house UVs without changing winding, texture IDs or physical aspect ratio."""
    result=[]
    for idx, size in enumerate(SIZE):
        tiles=[]
        for e in model['elements']:
            for s,f in e['faces'].items():
                if f['texture']!=idx: continue
                u,v,U,V=f['uv']
                du,dv=2*(U-u),2*(V-v)
                # Keep the phase of V1 subtexel windows on the animated strip.
                if idx:
                    dx,dy=(2*u)%1,(2*v)%1
                else:
                    dx,dy=(math.ceil(du)-du)/2,(math.ceil(dv)-dv)/2
                w,h=math.ceil(du+dx), math.ceil(dv+dy)
                tiles.append((h,w,dx,dy,du,dv,e,s))
        x=y=line=0
        regions={}
        for h,w,dx,dy,du,dv,e,s in sorted(tiles,key=lambda t:(-t[0],-t[1])):
            if x+w+6>size:
                y+=line
                x=line=0
            assert y+h+6<=size
            f=e['faces'][s]
            X,Y=x+PAD+1,y+PAD+1
            f['uv']=[X+dx,Y+dy,X+dx+du,Y+dy+dv]
            regions[e['name'],s]=(X,Y,X+w,Y+h)
            assert shell(f)==regions[e['name'],s]
            line=max(line,h+6)
            x+=w+6
        result.append(regions)
    return result


def pad(a):
    return np.pad(a,[(PAD,PAD)]*2+[(0,0)]*(a.ndim-2),mode='edge')


def surround(bounds):
    x,y,X,Y=bounds
    return (x-PAD,y-PAD,X+PAD,Y+PAD)


def forge(model, regions):
    tiles={}
    maps={k:np.full((512,512)+np.shape(v),v,'uint8') for k,v in dict(
        albedo=[37,39,60,255],normal=[128,128,255],height=128,
        metallic=0,roughness=222,emissive=[0,0,0],mer=[0,0,222]).items()}
    for e in model['elements']:
        for s,f in e['faces'].items():
            if f['texture']: continue
            k=e['name'],s
            x,y,X,Y=regions[k]
            tile=tiles[k]=paint(e,s,X-x,Y-y)
            for role,data in tile.maps.items():
                rect(maps[role],surround(regions[k]))[:] = pad(data)
    return tiles,maps


def flipbook(src, film, regions):
    """Extract V1 windows, including fractional extents. Restrict repair to cut tips."""
    size=SIZE[1]
    out=np.zeros((FRAMES,size,size,4),np.uint8)
    out[...,3]=32
    rgb=film[...,:3]
    ramp=np.array([list(bytes.fromhex(c)) for c in old.PLASMA],np.uint8)
    jet, changes, samples=0,0,0
    for e in src['elements']:
        n=e['name']
        for s,f in e['faces'].items():
            if f['texture']!=1: continue
            x,y,X,Y=region=regions[n,s]
            u,v,U,V=f['uv']
            x0,y0=math.floor(u*2),math.floor(v*2)
            flame=n.startswith(('jet_', 'plume_mid_'))
            # Some V1 throat end caps sample the adjacent vent rather than the jet.
            rows=(y0+np.arange(Y-y))[:,None]//2
            cols=(x0+np.arange(X-x))//2
            source=rgb[:,rows,cols]
            tile=rgb[:,np.minimum(rows,23),cols] if flame else source
            for frame, colors in enumerate(tile):
                palette=ramp if flame else np.unique(colors.reshape(-1,3),axis=0)
                same=(colors[...,None,:]==palette).all(-1)
                assert same.any(-1).all(),(n,s,frame,f,colors)
                ranks=same.argmax(-1).astype(np.int16)
                pen.cluster(ranks,ranks)
                result=palette[ranks]
                if flame:
                    assert (np.diff(ranks,axis=0)<=0).all(),(n,s,frame,ranks)
                    jet+=int((result!=source[frame]).any(-1).sum())
                changes+=int((result!=source[frame]).any(-1).sum())
                samples+=ranks.size
                rect(out[frame],surround(region))[...,:3]=pad(result)
    report=dict(source_texels_at_4ppu=samples,changed_rgb_texels=changes,
                plume_rgb_edits=jet,plasma_reversals=0)
    strip=out.reshape(-1,size,4)
    base=strip.shape[:2]
    aux=dict(emissive=strip[...,:3],normal=np.full(base+(3,),[128,128,255],np.uint8),
             height=np.full(base,128,np.uint8),roughness=np.full(base,186,np.uint8),
             metallic=np.zeros(base,np.uint8))
    aux['mer']=pack_mer(aux)
    return {ANIM:strip,**{'jet_'+k:v for k,v in aux.items()}}, report


# Index 0 is hardware and index 1 is V1's emissive renderer. The subsequent
# channels are resolved by texture group UUID, never by the order of the PNGs.
BINDINGS=(('albedo',0,'color'),(ANIM,1,'color'),
          ('normal',0,'normal'),('height',0,'height'),('mer',0,'mer'),
          ('jet_normal',1,'normal'),('jet_height',1,'height'),('jet_mer',1,'mer'))


def export(doc, maps):
    for k,v in maps.items():
        pen.save_channel(PNG(k),'emissive' if k in (ANIM,'jet_emissive') else k,v)
    groups=doc['texture_groups']=[
        dict(name=name,uuid=old.uid('v2/'+name),is_material=True,material_config={})
        for name in ('702 / Forged surfaces','Ignition / 10 fps')]
    colors=doc['textures']
    doc['textures']=[]
    for i,(name,g,channel) in enumerate(BINDINGS):
        t=colors[g].copy()
        size=SIZE[g]
        t.update(name=PNG(name).name, id=str(i), group=groups[g]['uuid'], pbr_channel=channel,
                 width=size,height=size*(8 if g else 1),uv_width=size,uv_height=size,
                 source='data:image/png;base64,'+base64.b64encode(PNG(name).read_bytes()).decode())
        if i>=2:
            t.update(uuid=old.uid('v2/'+name),render_mode='default')
        doc['textures'].append(t)
    doc.update(name='Wyvern Ignition "Impact" / V2',resolution=dict(width=512,height=512))
    V2.write_text(json.dumps(doc,allow_nan=False,separators=(',',':'))+'\n')


def build():
    for d in (V2.parent,TEX,PRE): d.mkdir(exist_ok=True)
    src, v1maps, film = source_data()
    model=copy.deepcopy(src)
    regions=layout(model)
    tiles,maps=forge(model,regions[0])
    jets,delta=flipbook(src,film,regions[1])
    export(model,{**maps,**jets})
    return src,v1maps,film,tiles,regions,delta


# Orthographic renderer. Reorder both arrays to TL/BL/BR/TR so the tangent
# basis follows the texture on rotated +X / -X / +Y faces.
def pose(path, name, f, frame=None):
    scene=fast.BBScene(path)
    quads,_=scene.collect_quads(name,f/24)
    frame=int(f*10/24)%8 if frame is None else frame
    n=scene.textures[0]['w']
    result=[]
    for world,uv,i in quads:
        arr=np.array(uv,float)
        corner=np.argmin(arr.sum(axis=1))
        xyz=np.roll(world,-corner,axis=0)
        arr=np.roll(arr,-corner,axis=0)
        assert arr[0,0]==arr[1,0]<arr[2,0] and arr[0,1]==arr[3,1]<arr[2,1]
        if i: arr[:,1]+=n
        result.append((xyz,arr,i))
    a,b=scene.textures[:2]
    base=a['arr'][...,:3]
    jet=np.split(b['arr'],8)[frame][...,:3]
    return result, join(base,jet)


def join(a,b):
    return np.concatenate([a,np.pad(b,[(0,0),(0,a.shape[1]-b.shape[1])]+[(0,0)]*(a.ndim-2))])


def camera(quads,w,h,eye=(1,.11,.18),roll=0,margin=1.08):
    z=studio.unit(np.array(eye,float))
    x=studio.unit(np.cross([0,0,1],z))
    y=np.cross(x,z)
    angle=math.radians(roll)
    c,s=math.cos(angle),math.sin(angle)
    basis=np.stack([x*c+y*s,y*c-x*s,z],1)
    pts=np.vstack([v for v,uv,i in quads])@basis
    scale=min(np.array([w,h])/np.ptp(pts[:,:2],axis=0))/margin
    mid=(pts.max(0)+pts.min(0))/2
    return basis*[scale,scale,1], [w/2,h/2,0]-mid*[scale,scale,1]


def flat(quads,base,w,h,view,color=(33,39,53)):
    mask,data=studio.raster(quads,view,w,h)
    x,y=data[:,3:5].astype(int).T
    out=np.full((h,w,3),color,np.uint8)
    out[mask]=base[y,x]
    return Image.fromarray(out)


def linear(c):
    return np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)


def encode(rgb):
    rgb=np.maximum(rgb,0)
    shoulder=np.maximum(rgb-.68,0)
    rgb=np.minimum(rgb,.68)+.32*shoulder/(.32+shoulder)
    srgb=np.where(rgb<=.0031308,rgb*12.92,1.055*rgb**(1/2.4)-.055)
    return Image.fromarray(np.rint(255*srgb).astype('uint8'))


def illumination(q, hit, view, maps):
    """Cook-Torrance GGX with Schlick Fresnel, Smith masking and shadow maps."""
    unit,dot=studio.unit,studio.dot
    x,y=hit[:,3:5].astype(int).T
    P=hit[:,:3]
    basis=hit[:,5:].reshape(-1,3,3)
    geo=basis[:,2]
    def sample(key):
        return maps[key][y,x].astype('float32')/255
    N=unit(np.einsum('ni,nij->nj',2*sample('normal')-1,basis))
    base=linear(sample('albedo'))
    metal,energy,rough=np.split(sample('mer'),3,axis=1)
    emit=linear(sample('emissive'))
    jets=(y>=SIZE[0])[:,None]
    F0=.04*(1-metal)+metal*base
    diffuse=(1-metal)*base
    nv=dot(N,view).clip(.035)
    k=(rough+1)**2/8
    a2=rough**4
    def ggx(L):
        H=unit(view+L)
        nh=dot(N,H)
        nl=dot(N,L)
        F=F0+(1-F0)*(1-dot(H,view))**5
        D=a2/(nh*nh*(a2-1)+1)**2
        G=1/(4*(nv*(1-k)+k)*(nl*(1-k)+k))
        return (nl/math.pi)*(diffuse*(1-F)+F*D*G)
    light=np.zeros_like(P)
    ao=np.zeros_like(P[:,:1])
    for direction, power, weight in (
        ((.87,-.62,.87),[2.05,2.25,2.65],.25),
        ((.55,.66,-.76),[1.45,.73,.52],.18),
        ((-.65,.33,.96),[1.15,1.63,2.15],.10),
        ((.56,-.88,-.31),[.43,.43,.64],.17),
        ((.77,.72,.35),[.62,.52,.76],.30)):
        L=unit(np.array(direction))
        direct=studio.visibility(q,P,geo,L)
        light+=ggx(L)*direct*power
        ao+=direct*weight
    # Strip softboxes and a warm floor in the studio reflection.
    sky=.5+.5*N[:,2:3]
    refl=2*nv*N-view
    band=(P[:,1:2]-.95*P[:,2:3]-20)/18 + .7*refl[:,2:3]-.46*refl[:,1:2]
    spec=.50+.38*sky + .51*np.exp(-((band-.3)/(.22+rough*.62))**2)
    spec+=.30*np.exp(-((band+.85)/(.16+rough*.58))**2)
    # A narrow strip reflection grazing the brass bends and leading plane.
    strip=(P[:,1:2]-.53*P[:,2:3]-13.)/9+refl[:,2:3]-.38*refl[:,1:2]
    spec+=1.45*np.exp(-((strip+.07)/(.055+.35*rough))**2)
    spec+=.75*np.exp(-((strip-1.64)/(.08+.32*rough))**2)
    ambient=diffuse*(.28+.22*sky)*[.75,.88,1.18]
    ambient+=F0*spec*(1-.22*rough)*[.98,1.,1.1]
    ambient+=F0*(1-sky)**3*[.33,.13,.08]
    light+=ambient*(.18+.96*ao)
    # Colored spill falls off independently of the two image-space bloom scales.
    for lamp, tint, watts in (
        ((0,31.75,7.7),[1,.37,.095],135),
        ((0,31.75,14),[.92,.15,.64],105),
        ((0,23.5,6.2),[1,.31,.075],39),
        ((0,12.5,5.35),[1,.24,.035],10)):
        d=np.array(lamp)-P
        spill=watts/((d*d).sum(1,keepdims=True)+6)
        light+=tint*spill*(np.minimum(.25,ggx(unit(d)))+.12*base*dot(geo,unit(d))+.012)
    light+=emit*energy*1.4
    # Give the side facets of the plasma plume a cooler falloff. BB uses the
    # RGB flipbook and its emissive shader instead of the studio pass.
    plasma=emit*[1.22,1.,1.32]*(.72+.28*nv)
    return np.where(jets,plasma,light),emit


LIT=('charge_loop',9)
REST=('idle_sheathed',0)


def hero(maps,w=1440,h=1800):
    q,base=pose(V2,*LIT)
    frame=int(LIT[1]*10/24)%8
    def merge(k):
        return join(maps[k],np.split(maps['jet_'+k],8)[frame])
    channels={k:merge(k) for k in ('normal','mer','emissive')}
    channels['albedo']=base
    view=camera(q,w,h,eye=(1,.27,.23),roll=52,margin=1.115)
    mask,data=studio.raster(q,view,w,h)
    lit,emit=illumination(q,data,view[0][:,2],channels)
    y,x=np.ogrid[:h,:w]
    u,v=x/w,y/h
    field=np.exp(-3*((u-.46)**2+1.62*(v-.46)**2))
    plum=np.exp(-6*((u-.24)**2+(v-.15)**2))
    slate=np.exp(-7*((u-.8)**2+(v-.65)**2))
    bg=[9,12,22]+field[...,None]*[17,21,30]+plum[...,None]*[21,4,26]+slate[...,None]*[6,18,22]
    rgb=linear(bg/255)
    rgb[mask]=lit
    glow=np.zeros((h,w,3),'uint8')
    glow[mask]=np.rint(255*emit).astype('uint8')
    # Broadcast the chroma of the hot cores, peach fans and violet ends separately.
    for radius,gain in [(9,.16),(37,.19),(105,.12)]:
        blur=Image.fromarray(glow).filter(ImageFilter.GaussianBlur(radius*w/1440))
        rgb+=np.asarray(blur)/255*gain*[1,.62,.86]
    encode(rgb).save(PRE/'pbr_hero.png')


def parity(doc,src):
    """Leave only UV positions and extents out of the structural comparison."""
    for field in ('groups','outliner','animations','meta','model_identifier','visible_box'):
        assert src[field]==doc[field],field
    def structure(model):
        parts=copy.deepcopy(model['elements'])
        for e in parts:
            assert e['type']=='cube' and set(e['faces'])==set(fast.FACES)
            for f in e['faces'].values():
                del f['uv']
        return parts
    body=structure(doc)
    assert body==structure(src)
    hashes={key:sha(json.dumps(value,sort_keys=True).encode()) for key,value in
            [('geometry_without_uv',body)]+[(k,doc[k]) for k in ('groups','outliner','animations')]}
    scene=fast.BBScene(V2)
    cubes=list(scene.elements.values())
    by_uuid={e['uuid']:i for i,e in enumerate(cubes)}
    owners={}
    def walk(branch):
        for c in branch['children']:
            if isinstance(c,dict): walk(c)
            else:
                assert c not in owners
                owners[c]=branch['uuid']
    walk(doc['outliner'][0])
    assert len(owners)==len(cubes)==len(doc['elements'])==342
    owner=[scene.groups[owners[e['uuid']]]['name'] for e in cubes]
    hardware={i for i,b in enumerate(owner) if not b.startswith(('plume_', 'spark_'))}
    base=np.stack([scene.cube_data[e['uuid']][0] for e in cubes])
    assert len(scene.groups)==28 and len(scene.clips)==4
    report=[]
    crossings={}
    endpoints=[]
    for anim,(name,N,mode) in zip(doc['animations'],old.CLIPS):
        assert (anim['name'],anim['snapping'],anim['length'],anim['loop'])==(name,24,N/24,mode)
        tracks={(g,c):ks for g,d in scene.clips[name].items() for c,ks in d.items()}
        assert tracks.keys()==old.motion(name,0).keys()
        for ks in tracks.values():
            assert ks[0]['time']==0 and ks[-1]['time']==N/24
            assert all(0<=k['time']<=N/24 and abs(24*k['time']-round(24*k['time']))<1e-8
                       and k['interpolation']=='linear' for k in ks)
            assert all(a['time']<b['time'] for a,b in zip(ks,ks[1:]))
        max_error=0.
        for step in range(2*N+1):
            t=step/48
            pose_data={k:np.array(fast.eval_channel(frames,t,None)) for k,frames in tracks.items()}
            if step==0: first=pose_data
            if step%2==0:
                target=old.motion(name,step//2)
                max_error=max(max_error,max(float(abs(pose_data[k]-v).max()) for k,v in target.items()))
            for group,(a,b) in old.LIMITS.items():
                angle=pose_data[group,'rotation'][int(group in (old.pos,old.neg))]
                assert a<=angle<=b
            corners=base.copy()
            def transform(node,R,T):
                bone=scene.groups[node['uuid']]
                g=bone['name']
                p=np.array(bone['origin'])
                r=old.rotation(pose_data.get((g,'rotation'),[0]*3))
                scale=pose_data.get((g,'scale'),np.ones(3))
                assert min(scale)>=0
                M=r*scale
                offset=T+R@(p+pose_data.get((g,'position'),0)-M@p)
                basis=R@M
                for child in node['children']:
                    if isinstance(child,dict): transform(child,basis,offset)
                    else:
                        i=by_uuid[child]
                        corners[i]=base[i]@basis.T+offset
            transform(doc['outliner'][0],np.eye(3),np.zeros(3))
            edges=(corners[:,[1,2,4]]-corners[:,0:1])/2
            half=np.linalg.norm(edges,axis=2)
            axes=edges/np.maximum(half[:,:,None],1e-12)
            visible=half.min(1)>1e-10
            if name==REST[0]: assert set(np.flatnonzero(visible))==hardware
            graph=[set() for e in cubes]
            pairs=old.contacts(corners.mean(1),half,axes,corners.min(1),corners.max(1))
            for i,j,penetrates in pairs:
                if not visible[i] or not visible[j]: continue
                assert not penetrates or owner[i]==owner[j], (name,t,cubes[i]['name'],cubes[j]['name'])
                if i in hardware and j in hardware:
                    graph[i].add(j)
                    graph[j].add(i)
            seen=set()
            stack=[by_uuid[old.uid('blue_collar')]]
            while stack:
                i=stack.pop()
                if i not in seen:
                    seen.add(i)
                    stack.extend(graph[i]-seen)
            assert seen==hardware,(name,t,hardware-seen)
        assert max_error<1e-6
        loop_error=None
        if mode=='loop':
            loop_error=max(float(abs(first[k]-v).max()) for k,v in pose_data.items())
            assert loop_error==0
        endpoints.append((name,first,pose_data))
        report.append(dict(name=name,frames=N,mode=mode,samples=2*N+1,fps=24,
                           keys=sum(map(len,tracks.values())),channels=len(tracks),
                           loop_error=loop_error,max_error_vs_v1_motion=round(max_error,10)))
    for (name,_,end),(next_name,start,_) in zip(endpoints,endpoints[1:]+endpoints[:1]):
        jumps={f'{g}.{c}':round(float(abs(end[g,c]-v).max()),7) for (g,c),v in start.items()
               if not np.array_equal(end[g,c],v)}
        crossings[name+' -> '+next_name]=jumps
    return dict(cubes=len(cubes),meshes=0,mechanical_cubes=len(hardware),bones=len(scene.groups),
                clips=report,keys=sum(c['keys'] for c in report),samples=sum(c['samples'] for c in report),
                v1_matches_v2=True,matched_sha256=hashes,cross_bone_sat_penetrations=0,
                mechanical_detachments=0,track_boundary_errors=0,loop_boundary_errors=0,
                v1_to_v2_endpoint_changes=0,authored_cross_clip_deltas_both_versions=crossings)


def uv_report(doc, src, regions):
    counts=[]
    for i in (0,1):
        size=doc['textures'][i]['uv_width']
        occupied=np.zeros((size,size),int)
        padded=np.zeros_like(occupied)
        det=[]
        for e,a in zip(doc['elements'],src['elements']):
            for s,f in e['faces'].items():
                if f['texture']!=i: continue
                u,v,U,V=f['uv']
                assert 0<=u<U<=size and 0<=v<V<=size and f['rotation'] in (0,90,180,270)
                det.append((U-u)*(V-v))
                window=shell(f)
                rect(occupied,window)[:]+=1
                if regions is not None:
                    assert window==regions[i][e['name'],s]
                    x,y,X,Y=surround(window)
                    assert min(x,y)>=0 and max(X,Y)<=size
                    padded[y:Y,x:X]+=1
                    before=a['faces'][s]['uv']
                    assert np.allclose([U-u,V-v],2*np.subtract(before[2:],before[:2]),rtol=0,atol=1e-10)
        if regions is not None: assert padded.max()==1 and occupied.max()==1
        counts.append(dict(faces=len(det),min_uv_det=min(det),overlapping_texels=int((occupied>1).sum()),
                           covered_texels=int((occupied>0).sum()),frame_width=size))
    return dict(static=counts[0],animated=counts[1],boundary_errors=0,
                positive_determinants=sum(c['faces'] for c in counts),
                pixels_per_unit=4 if regions else 2,overlap_texels=sum(c['overlapping_texels'] for c in counts))


def defects(arrays, regions):
    """Require equality, even on scalar maps and normal vectors, at face boundaries too."""
    result={}
    for k,frames in arrays.items():
        check=solo=standard=0
        for img in frames:
            for window in regions.values():
                tile=rect(img,window)
                c,s=pen.pixel_defects(tile,'albedo') # exact RGB / scalar equality
                check+=c
                solo+=s
                standard+=s if k=='albedo' else int(pen.isolated(tile).sum())
        atlas=frames.reshape(-1,*frames.shape[2:])
        ac,ao=pen.pixel_defects(atlas,'albedo')
        result[k]=dict(checkers=check,orphans=solo,engine_orphans=standard,
                       atlas_checkers=ac,atlas_orphans=ao)
    return result


def baseline(doc, maps, film):
    regions=[{},{}]
    for e in doc['elements']:
        for s,f in e['faces'].items():
            regions[f['texture']][e['name'],s]=shell(f)
    v1=defects({k:v[None] for k,v in maps.items()},regions[0])
    anim=defects({'albedo':film},regions[1])
    # Compare identical areas by component name, including pommel parts
    # previously painted as metal that now belong to the leather wrap.
    mapped={}
    for mat in ('gunmetal','razor','tanned_leather','brass'):
        windows=[box for (n,s),box in regions[0].items() if alloy(n,s)==mat]
        mapped[mat]={}
        for channel in ('roughness','metallic'):
            pixels=np.concatenate([rect(maps[channel],r).ravel() for r in windows])
            mapped[mat][channel]=[int(pixels.min()),int(pixels.max())]
    return dict(static=v1,animated=anim,uv=uv_report(doc,doc,None),
                v1_bytes_on_v2_material_regions=mapped,
                embedded_material_groups=len(doc.get('texture_groups',[])))


def readback(doc):
    groups=doc['texture_groups']
    assert len(groups)==2 and all(g['is_material'] for g in groups)
    assert len(doc['textures'])==len(BINDINGS)==len({t['uuid'] for t in doc['textures']})
    for t,(k,i,ch) in zip(doc['textures'],BINDINGS):
        assert t['group']==groups[i]['uuid'] and t['pbr_channel']==ch
        assert t['internal'] and t['name']==PNG(k).name and raw(t)==PNG(k).read_bytes()
        assert t['width']==t['uv_width']==t['uv_height']==SIZE[i]
        assert t['height']==SIZE[i]*(8 if i else 1)
        if i:
            assert t['fps']==10 and t['frame_time']==2 and t['frame_order_type']=='loop'
            assert not t['frame_interpolate']
    assert doc['textures'][1]['render_mode']=='emissive'
    maps={}
    for k in (*MAPS, ANIM, *('jet_'+c for c in MAPS if c!='albedo')):
        with Image.open(PNG(k)) as im:
            size=(256,2048) if k==ANIM or k.startswith('jet_') else (512,512)
            assert im.size==size
            assert ('srgb' in im.info)==(k in ('albedo','emissive','jet_emissive',ANIM))
            maps[k]=np.array(im)
    assert np.all(maps[ANIM][...,3]==32)
    assert np.array_equal(maps[ANIM][...,:3],maps['jet_emissive'])
    for prefix in ('','jet_'):
        assert np.array_equal(maps[prefix+'mer'],pack_mer({k:maps[prefix+k] for k in
                              ('metallic','emissive','roughness')}))
    return maps


def audit(src, v1maps, film, tiles, regions, delta):
    doc=json.loads(V2.read_text())
    maps=readback(doc)
    stats=pen.audit_deai_textures(tiles,uvs=regions[0],atlas={k:maps[k] for k in MAPS})
    static={k:maps[k][None] for k in MAPS}
    jets={k:np.stack(np.split(maps[ANIM if k=='albedo' else 'jet_'+k],8)) for k in MAPS}
    assert len({frame.tobytes() for frame in jets['albedo']})==8
    assert np.all(jets['normal']==[128,128,255]) and np.all(jets['height']==128)
    for data,group in zip((static,jets),regions):
        for frames in data.values():
            for window in group.values():
                for frame in frames:
                    assert np.array_equal(rect(frame,surround(window)),pad(rect(frame,window)))
    counts=defects(static,regions[0])
    fx=defects(jets,regions[1])
    for table in (counts,fx):
        for k,items in table.items():
            assert not any(items.values()),(k,items)
    assert stats['normal_min_blue']>=248 and stats['white_rims']==stats['dark_frames']==0
    assert 120<=maps['height'].min()<=maps['height'].max()<=136
    for k in ('gunmetal','razor','tanned_leather'):
        assert stats['materials'][k]['min_face_quiet_pct']>=60
    assert all(not pen._edge_test(t.maps['albedo'][...,:3])[0] for t in tiles.values())
    stats['channel_checkers']['mer']=counts['mer']['checkers']
    stats['channel_orphans']['mer']=counts['mer']['orphans']
    # Reconstruct the asymmetric number from its individual shipped islands.
    panels={s:np.zeros((28,52),bool) for s in SIDES}
    number=pen.RECIPES['enamel'].palette[INK]
    for e in doc['elements']:
        if not e['name'].startswith(('armor_','receiver')):continue
        for s in SIDES:
            rgb=rect(maps['albedo'],shell(e['faces'][s]))[...,:3]
            v=round(4*(3.5-e['to'][2]))
            u=round(4*(e['from'][1]-6.5 if s=='east' else 19.5-e['to'][1]))
            panels[s][v:v+rgb.shape[0],u:u+rgb.shape[1]]=(rgb==number).all(2)
    assert np.array_equal(panels['east'],BLUE['east']==INK) and not panels['west'].any()
    stats.update(static=counts, animated=fx, uv=uv_report(doc,src,regions),
                 height_range=[int(maps['height'].min()),int(maps['height'].max())],
                 padding_per_face=PAD,embedded_material_groups=2,stencil='702 / east only',
                 normal_space='tangent +Y', mer='RGB = metallic, max(emissive), roughness',
                 flipbook=dict(frames=8,fps=10,alpha=32,**delta),
                 check_method='Unpadded floor/ceil face footprints. Exact AB/BA and exact four-neighbor equality on every channel. A 1x1 face has no neighbors. V1 shared windows counted per use.',
                 v1=baseline(src,v1maps,film),integrity=parity(doc,src))
    return maps,stats


# Proof sheets use actual material samples, nearest sampling and identical framing.
PAPER=(17,22,32)
PANEL=(29,36,50)
WHITE=(232,238,241)
MUTED=(157,176,197)
GOLD=(243,189,112)


def label(im,x,y,txt,size,color=WHITE,style='title',anchor='lt'):
    path,index={'title':('Avenir Next.ttc',2),'mono':('Menlo.ttc',0),
                'bold':('Avenir Next.ttc',0)}[style]
    try: font=ImageFont.truetype('/System/Library/Fonts/'+path,size,index=index)
    except OSError: font=ImageFont.load_default(size=size)
    ImageDraw.Draw(im).text((x,y),txt,font=font,fill=color,anchor=anchor)


def head(w,h,title,meta):
    im=Image.new('RGB',(w,h),PAPER)
    label(im,44,36,'01',32,GOLD,'bold')
    label(im,108,35,title,33,WHITE,'bold')
    label(im,w-44,44,meta,18,MUTED,'mono','rt')
    return im


def comparison():
    W=1080
    im=head(2*W+108,1440,'Wyvern Ignition  /  Impact','MATCHED ORTHOGRAPHIC    +X    /    UNLIT RGB')
    for i,title in enumerate(('V1    /    Original','V2    /    Forged steel')):
        x=44+i*(W+20)
        ImageDraw.Draw(im).line((x,99,x+W,99),fill=GOLD if i else MUTED,width=2)
        label(im,x,122,title,27)
    for (name,f),top,h,tag in ((REST,171,362,'DORMANT'),(LIT,551,835,'IGNITED')):
        pairs=[pose(p,name,f) for p in (V1,V2)]
        q0=pairs[0][0]
        assert all(np.array_equal(a[0],b[0]) for a,b in zip(q0,pairs[1][0]))
        view=camera(q0,W,h,(1,.10,.18),margin=1.085)
        for i,(q,base) in enumerate(pairs):
            x=44+i*(W+20)
            im.paste(flat(q,base,W,h,view,PANEL),(x,top))
            label(im,x+24,top+23,tag,17,GOLD,'mono')
            label(im,x+152,top+23,name+'   /   f'+str(f).zfill(2),17,MUTED,'mono')
            if name==LIT[0]:
                # A second matched camera covers the reverse-side vent and grip.
                b,rev=pose((V1,V2)[i],name,f)
                matrix,_=camera(b,650,225,(-1,.05,.31))
                basis=matrix/np.linalg.norm(matrix,axis=0)
                fixed=basis*[24,24,1]
                view_b=(fixed,[254,99,0]-np.array([0,.45,-.65])@fixed)
                cropped=[]
                for quad in b:
                    screen=(quad[0]@fixed+view_b[1])[:,:2]
                    if (screen.max(0)>0).all() and (screen.min(0)<[554,246]).all():
                        cropped.append(quad)
                detail=flat(cropped,rev,554,246,view_b,(23,29,41))
                im.paste(detail,(x+24,top+151))
                label(im,x+24,top+119,'REVERSE    /    GRIP & VENT',16,MUTED,'mono')
    im.save(PRE/'before_vs_after.png')


def channel_sheet(maps):
    W,H=900,300
    im=head(2*W+108,1674,'Surface channels','702    /    TANGENT +Y    /    MER')
    shots=[
        ('albedo','Albedo','sRGB'),
        ('normal','Normal','+Y   /   TANGENT'),
        ('height','Height','120 - 136   /   EXPANDED'),
        ('roughness','Roughness','LINEAR'),
        ('metallic','Metallic','LINEAR'),
        ('emissive','Emission','REVERSE   /   DARK GUIDE')]
    for i,(role,title,sub) in enumerate(shots):
        x=44+(i%2)*(W+20)
        y=109+(i//2)*364
        side=-1 if role=='emissive' else 1
        q,_=pose(V2,*REST)
        view=camera(q,W,H,(side,.08,.28),margin=1.075)
        mask,data=studio.raster(q,view,W,H)
        u,v=data[:,3:5].astype(int).T
        a=maps[role] if role!='albedo' else maps[role][...,:3]
        b=maps['jet_'+role] if role!='albedo' else maps[ANIM][...,:3]
        values=join(a,b[:256])[v,u]
        if role=='height': values=np.rint((values.astype(float)-120)*255/16)
        if values.ndim==1: values=np.repeat(values[:,None],3,axis=1)
        if role=='emissive': values[values.max(1)==0]=[45,54,73]
        panel=np.full((H,W,3),PANEL,np.uint8)
        panel[mask]=values
        im.paste(Image.fromarray(panel),(x,y+40))
        label(im,x+4,y+4,str(i+1).zfill(2),18,GOLD,'mono')
        label(im,x+48,y,title,24)
        label(im,x+W-4,y+4,sub,16,MUTED,'mono','rt')
    label(im,44,1210,'Ignition',26)
    label(im,im.width-44,1215,'8 FRAMES    /    10 FPS    /    EMISSION RGB',17,MUTED,'mono','rt')
    q,_=pose(V2,*LIT)
    for i in range(8):
        w,h=220,296
        qfx=[(v,t,j) for v,t,j in q if j and v[:,1].mean()>26]
        view=camera(qfx,w,h,(1,0,.05),margin=1.08)
        x=44+i*228
        tex=join(maps['emissive'],np.split(maps['jet_emissive'],8)[i])
        im.paste(flat(qfx,tex,w,h,view,PANEL),(x,1254))
        label(im,x+12,1267,str(i+1).zfill(2),16,MUTED,'mono')
    label(im,44,1596,'Packed MER',23)
    for x,rgb,txt in [(283,(241,135,109),'R   Metallic'),(540,(123,220,173),'G   Emission'),
                      (800,(128,179,248),'B   Roughness')]:
        ImageDraw.Draw(im).rectangle((x,1599,x+15,1614),fill=rgb)
        label(im,x+30,1598,txt,18,WHITE,'mono')
    label(im,im.width-44,1598,'512 x 512     /     256 x 2048',18,MUTED,'mono','rt')
    im.save(PRE/'pbr_channels_sheet.png')


def main():
    maps,stats=audit(*build())
    comparison()
    hero(maps)
    channel_sheet(maps)
    files=[V2]+[PNG(k) for k in maps]+[PRE/n for n in
           ('before_vs_after.png','pbr_hero.png','pbr_channels_sheet.png')]
    stats['sha256']={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in files}
    (PRE/'deai_metrics.json').write_text(json.dumps(stats,indent=2,sort_keys=True,allow_nan=False)+'\n')
    print('342 cubes, 28 bones, 4 clips, 1450 keys, 292 SAT samples, 2052 positive UVs')
    print('All static and animated channels passed. Model SHA256',sha(V2.read_bytes()))


if __name__=='__main__':
    main()
