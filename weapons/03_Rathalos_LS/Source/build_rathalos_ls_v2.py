#!/usr/bin/env python3
"""Wyvern Blade "Blood". Repaint the supplied Free project, prove it, and photograph it offline."""
import sys
sys.dont_write_bytecode = True
import base64
import hashlib
import io
import json
import math
import os
import shutil
from copy import deepcopy
from pathlib import Path

try:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont, PngImagePlugin
except ImportError:
    # A stock Homebrew python3 may have neither package. No installs or downloads.
    import subprocess
    for exe in ('/usr/bin/python3', shutil.which('python3.13'), shutil.which('python3.12')):
        if exe and Path(exe).is_file() and not os.path.samefile(exe, sys.executable):
            if not subprocess.call([exe, '-B', '-c', 'import numpy, PIL'], stderr=subprocess.DEVNULL):
                os.execv(exe, [exe, '-B', *sys.argv])
    raise

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / '_inputs'
OLD = INPUT / 'v1_Rathalos_LS.bbmodel'
MODEL = ROOT / 'Model/Rathalos_LS_V2.bbmodel'
TEX, PRE = ROOT/'Textures', ROOT/'Preview'
sys.path.insert(0, str(INPUT))
import v1_build_rathalos_ls as v1
import deai_mc_tex as mc
import preview_bbmodel_fast as fast
import preview_pbr as ggx

SIZE, STRIP, PAD = 512, 160, 2
LOOP = 8
CHANNELS = (*mc.CHANNELS, 'mer')
MATERIALS = ('scarlet', 'obsidian', 'gold', 'steel', 'silk', 'rawhide',
             'spirit', 'plume', 'spark')
# hilt to tip, +Z to -Z across each broadside. Avoid duplicate component
# values on different ramp chips, including the high end of the fire ramp.
PALETTES = {
    'scarlet':  '511735 751b37 982139 bc2c38 d94338 ee6342 f57b4e 231d32 392238',
    'obsidian': '141524 211e33 302941 443855 60516a 84687a a06c67',
    'gold':     '542433 79352c a85125 cb7224 e69a32 f6bb4c ffd977 fff1b0',
    'steel':    '201e3d 373657 495b81 6485aa 90b6d4 cceaf5 f2feff 965065 d88261',
    'silk':     '2a2230 3c2837 502e3a 693b3b 804b3e 975d47 aa724f',
    'leather':  '3b2130 512c33 693937 804b3e 995f47 b17a55 c58e61',
    'rawhide':  '7c493f 975b43 ae794f c69562 daab76 e9c48b f5d69e',
    'fire':     '810d2c b91027 e6241c f64a16 fc7818 ffab26 ffd84b fff3a1',
}
PAL = {k:np.array([tuple(bytes.fromhex(s)) for s in v.split()],np.uint8)
       for k,v in PALETTES.items()}
# Roughness and metallic at neutral height. Recesses are less polished.
RESPONSE = {'scarlet':(143,37), 'obsidian':(154,0), 'gold':(67,224),
            'steel':(76,228), 'silk':(216,0), 'leather':(220,0), 'rawhide':(218,0)}


def material(name, color):
    if name == 'tsuka_core':
        return 'leather'
    return MATERIALS[color]


def dimensions(e, color):
    # Selectively resolve the blade, lace and moving embers, including the thin return faces.
    ppu = 8 if color >= v1.STEEL or e['name'].startswith(('tsuka','ha_and_mune')) else 6
    x,y,z = [max(2,math.floor(s*ppu+.5)) for s in np.subtract(e['to'],e['from'])]
    return dict(north=(x,y),south=(x,y),east=(z,y),west=(z,y),up=(x,z),down=(x,z))


def pack(model):
    """A single skyline for each texture set. Keep the flipbook corner free even in flattened UVs."""
    for fire, size in ((True, STRIP), (False, SIZE)):
        rows = []
        for i,(e,c) in enumerate(zip(model['elements'],v1.colors)):
            if (c in v1.FX)==fire:
                for side,(w,h) in dimensions(e,c).items():
                    rows.append((-h,-w,i,side))
        above = np.zeros(size,int)
        if not fire:
            above[:STRIP] = STRIP
        gap = 2*PAD+2
        for nh,nw,i,side in sorted(rows):
            h,w = -nh,-nw
            scores = np.lib.stride_tricks.sliding_window_view(above,w+gap).max(axis=1)
            x = int(scores.argmin())
            y = int(scores[x])
            above[x:x+w+gap] = y+h+gap
            assert y+h+gap <= size
            u,v = x+PAD,y+PAD
            model['elements'][i]['faces'][side] = dict(uv=[u,v,u+w,v+h],texture=int(fire))


class Panel:
    def __init__(self, name, side, w, h, mat):
        self.name, self.side, self.w, self.h, self.mat = name,side,w,h,mat
        self.broad = side in ('east','west')
        self.tip = side in ('up','down')
        self.y,self.x = np.indices((h,w))
        self.u,self.v = (self.x+.5)/w,(self.y+.5)/h
        self.light = dict(east=.08,west=-.08,up=.96,south=.56,north=-.69,down=-1.18)[side]
        self.tone = np.zeros((h,w),np.int16)
        self.relief = np.zeros_like(self.tone)

    def fill(self, value, relief, lo=0, hi=6):
        self.tone[:] = np.rint(value).clip(lo,hi)
        self.relief[:] = np.rint(relief)

    def dab(self, mask, pigment, relief=None):
        self.tone[mask] = pigment
        if relief is not None:
            self.relief[mask] = relief

    def touch(self, x,y, glyph):
        for j,line in enumerate(glyph):
            for i,s in enumerate(line):
                if 0<=x+i<self.w and 0<=j+y<self.h and s!='.':
                    d = 1 if s=='+' else -1
                    self.tone[j+y,x+i] += d
                    self.relief[j+y,x+i] += d*2


# Open crowns, trailing lips, and individual warm flecks. No enclosing contour.
CROWNS = [
    ('..++++..','+++.....','........','.......-','.....---','...---..'),
    ('..+++','+++..','....-','..---'),
    ('....+++','..+++..','.......','......-','....---','..---..'),
    ('++++.','++...','.....','...--','..--.'),
    ('..++++','+++...','......','....--','..---.'),
    ('.+++','++..','....','..--'),
]
# Each entry is a choreographed group on the five tapering saya plates.
BRUSHES = [
    [(2,2,0),(10,5,3),(6,10,1),(0,16,4),(11,19,5),(4,24,2),(9,28,1)],
    [(1,4,3),(5,1,1),(11,10,5),(1,15,0),(7,21,2),(12,25,5),
     (2,28,4),(9,32,1),(0,39,3),(5,41,5)],
    [(1,1,2),(7,6,1),(0,7,3),(4,16,4),(8,21,5),(0,25,0)],
    [(5,1,2),(1,6,1),(7,13,5),(0,18,0),(6,25,4),(1,29,3)],
    [(0,3,0),(7,7,3),(1,14,1),(5,19,4)]
]
# Obsidian bars pull forward into paired, uneven points. The short arm
# breaks before crossing the lit dorsal plane.
MARKS = [[(10,1.0)],[(7,.76),(31,1.07)],[(17,.85)],[(9,.98)],[(12,.73)]]


def scale(b):
    name,x,y,u,v = b.name,b.x,b.y,b.u,b.v
    saya = name.startswith(('hollow_shell_L_', 'hollow_shell_R_')) and name[-1].isdigit()
    ridge = name.startswith('ha_and_mune_mune_')
    plane = name.startswith(('hollow_shell_edge_', 'hollow_shell_spine_'))
    # Keep the form lighting in the same coordinate space across chord joints.
    along = (1-v)*b.h/6
    if saya or ridge or plane:
        idx = int(name[-1])-1
        lo,hi = v1.stations[idx:idx+2]
        along = lo+(hi-lo)*(1-v)
    big = .52*np.cos(along*.32+1.5*u-4.2)+.30*np.sin(along*.57-.8*u)
    field = 3.16+b.light+big+.91-1.97*u-.51*u**4
    if plane:
        field = 3.16+b.light + .81*big - 2.9*(u-.41)**2
        if 'edge' in name:
            field -= .48
    if name.startswith('wing_mantle'):
        field += (.53 if name.endswith(('keel','crest','_blade','beak_tip')) else
                  -.66 if name.endswith(('breast','shell','socket')) else .03)
    if name.startswith('tsuka'):
        field += .26*np.cos(7*u)-.43*v
    b.fill(field, 1.5*(field-3),1,5)
    base = b.tone.copy()
    if saya and b.broad:
        for dx,dy,pattern in BRUSHES[idx]:
            b.touch(dx,dy,CROWNS[pattern])
    elif ridge and b.broad:
        for j,dy in enumerate(((6,19,38,48),(3,16,34,47),(1,13,28),(9,19,33))[idx]):
            b.touch(j%2,dy,CROWNS[(idx+j*2)%6])
    elif plane and not b.tip and b.w>=6:
        for j,dy in enumerate(((3,14,21),(5,12,23,35),(2,18),(2,15,23),(3,16))[idx]):
            b.touch((1,4,0,3)[j],dy,CROWNS[(j+idx)%6])
    elif b.w>=4 and b.h>=7:
        for j,dy in enumerate([2,11,18,29,38]):
            if dy+2<=b.h:
                b.touch([0,b.w-5,1,b.w//3,1][j],dy,CROWNS[(j+b.w)%6])
    b.tone[:] = np.clip(b.tone,base-1,base+1).clip(0,6)
    if saya and b.broad:
        # The ascending hook reads from throat to tip on both sides.
        for pos,weight in MARKS[idx]:
            a = u-(.49,.58,.42,.64,.50)[idx]
            dist = y-pos-(np.abs(a)*b.w*(1.13,.88,1.22,.83,1.07)[idx] + (.33 if idx!=2 else -.3)*b.w*a)
            bar = (dist>=0)&(dist<weight*(4.1-4.6*np.abs(a)))&(u>.14)
            if idx in (0,2,4):
                bar &= (a>-.24)
            if idx==1 and pos==31:
                bar |= (dist>=-4)&(dist<-2)&(abs(a)<.28)
            b.dab(bar,8,-2)
            b.dab(bar & (dist<weight*2.4),7,-1)
        if idx==0:
            b.dab(y>=b.h-2,1,-3)
        if idx==4:
            b.dab(y<2,1,-3)
    if ridge and b.broad:
        pos = (27,23,21,14)[idx]
        a = u-.51
        b.dab((abs(y-pos-abs(a)*7)<1.55)&(u>.18),8,-2)
    if b.broad and name.endswith(('keel','cheek','crest')):
        b.dab((x==0)&(v>.21)&(v<.57),6,5)
    if name.endswith(('socket','_L','_R')) and b.h>4:
        b.dab(y<2,1,-3)


def steel(b):
    x,y,u,v,n = b.x,b.y,b.u,b.v,b.name
    if 'rivet' in n:
        b.fill(4.9+b.light-1.6*v,2-v)
        return
    if '_ha_' not in n:
        t = 5.6 if n.endswith('kissaki') else 4.5 if 'bevel' in n else 2.8
        b.fill(t+b.light+.55*u-.67*v,3*u-v)
        if b.broad:
            b.dab((x==b.w-1)|(y<2),6 if t>4 else 4,4)
            b.dab((x==0)&(v>.47),2 if t>4 else 1,-1)
        return
    i = int(n[-1])-1
    lo,hi = v1.stations[i:i+2]
    s = lo+(hi-lo)*(1-v)
    if not b.broad:
        if b.side=='north':
            b.fill(5.16+.57*np.cos(.58*s+2*u),3.6-4*(u-.5)**2)
        elif b.side=='south':
            b.fill(1.05+.63*np.sin(s*.5)+.41*u,-3+u)
        else:
            b.fill(2+b.light+2*u,4*u-3)
        return
    # Development of the whole arc. d is distance in texels from the cutting edge.
    d = b.w-1-x
    wave = .63*np.sin(s*1.83)+.53*np.cos(s*2.69-.8)+.28*np.cos(s*4.87)
    hamon = np.rint(1.88+wave+.24*(i==4))
    b.fill(2.45+.44*np.cos(.77*s-1.7*u)+.23*np.sin(.31*s),0)
    b.dab(x<2,1,-4)
    b.dab(x==0,0,-7)
    b.dab((x==1)&(np.cos(.55*s)>0),0,-6)
    b.dab((x==1)&(((s>11.2)&(s<13.6))|((s>19.6)&(s<21.2))|((s>28)&(s<29.7))|((s>34)&(s<35.8))),7)
    b.dab((x==1)&(s>11.8)&(s<12.8),8)
    b.dab(d<=hamon,3,1)
    b.dab(d<hamon,4,2)
    b.dab(d==0,6,4)
    # Cold specular cuts leave no dents in the height field.
    for centre,slope,span in [(13.0,.88,.57),(14.54,.88,.13),(18.23,1.12,.23),
                              (23.64,.80,.86),(25.56,.80,.16),(30.19,1.25,.33),(34.43,1.31,.62)]:
        p = s-centre+(u-.5)*slope
        hit = (x>0)&(d>0)&((d>hamon)|(abs(p)<span*.70))
        b.dab(hit&(p< -span)&(p> -span-.41)&(d>hamon),1)
        b.dab(hit&(abs(p)<=span+.17),4)
        b.dab(hit&(abs(p)<=span),5)
        b.dab(hit&(abs(p)<=max(.14,span*.50)),6)
    b.dab((d==0)&((s<11.25)|((s>26.5)&(s<28.9))),5)


def gold(b):
    x,y,u,v,w,h = b.x,b.y,b.u,b.v,b.w,b.h
    # Turn reflections across the long axis of each fitting, then engrave the waist.
    s,t = (v,u) if h>w else (u,v)
    d = x if h>w else y
    m = min(w,h)
    p = s+.18*t
    body = 3.78+b.light + .67*np.cos(7.3*s+1.4*t)-1.16*t
    b.fill(body,2-4*t,0,6)
    b.dab((p>.37)&(p<.53),2)
    b.dab((p>.54)&(p<.81),5)
    if m>=4:
        b.dab((p>.64)&(p<.73),6)
    b.dab(d>=m-1,1,-4)
    b.dab((d==0)&(s<.86),6,4)
    b.dab((d==0)&(s<.39),7,5)
    if m>=6:
        b.dab(d==m-2,4,2)
        b.dab((d==m-1)&(s>.35),0,-5)
        b.dab((d==1)&(s>.46)&(s<.77),6,3)
    if b.name in ('kojiri_curve','kojiri_nose','kojiri_seal'):
        b.fill(3.42+1.38*b.light+.42*np.cos(6*t)-.66*s,1-3*t,0,6)
        b.dab(d==0,5,2)
        b.dab((d==0)&(s<.41),7,4)
        if m>3:
            b.dab(d==m-1,2,-3)
    if m>=9 and 'kojiri' in b.name:
        k = abs(t-.5)+abs(s-.48)*.63
        b.dab(k<.31,2,-3)
        b.dab(k<.22,4,1)
        b.dab((k<.17)&(t<.54),5,3)
    if b.side in ('down','north'):
        b.tone[:] = np.clip(b.tone-1,0,5)


def horn(b):
    x,y,u,v = b.x,b.y,b.u,b.v
    axis = u+.20*v+.12*np.cos(3*v+.18)
    roll = np.exp(-((axis-.4)*4.9)**2)
    b.fill(1.54+b.light+2.43*roll-1.42*u-.62*v, 4*roll-2*u-v,0,5)
    if b.w>=4 and b.h>=7:
        b.dab((u<.34)&(v<.36)&(v>.12),4,4)
        b.dab((u>.74)&(v>.72),1,-2)
        if b.name.endswith('_blade'):
            b.dab((x==0)&(v>.35)&(v<.58),6,2)
            b.dab(v>.80,0,-3)
    if b.name.endswith('_point') and b.side=='south':
        b.dab(v<.39,5,3)


def bindings(b):
    x,y,u,v,n = b.x,b.y,b.u,b.v,b.name
    if b.mat=='rawhide':
        b.fill(3.88+.86*b.light + 1.23*(.60-u) - 1.73*v**2, 2-3*v)
        b.dab((y==0)&(u<.77),5,3)
        b.dab((y==b.h-1)&(u>.25),1,-2)
    elif b.mat=='leather':
        b.fill(3.13+b.light+.79*np.cos(u*4.6-.82)-.6*v,1-2*v)
        if not b.tip:
            b.touch(0,3,('..+++','---..'))
            b.touch(b.w-5,10,('...++','++---','--...'))
            b.dab(y<2,1,-4)
            b.dab(y>b.h-3,0,-4)
    elif not b.tip:
        # Alternate the over-under crossing against the four raised lozenges.
        pitch = 4*v
        phase = np.floor(pitch).astype(int)
        k = (pitch%1)-.50
        turn = np.where(phase%2==0,1,-1)
        fold = abs(u-.50)*.99+abs(k)
        b.fill(3.40+.75*b.light-3.9*(u-.42)**2+.33*turn*np.sign(k),2-4*(u-.41)**2)
        if b.broad and 'cord' in n:
            b.dab(fold<.58,1,-3)
            b.dab(fold<.45,0,-6)
            b.dab((fold>=.57)&(fold<.83)&((u-.50)*k*turn>0),5,4)
            b.dab((fold>.62)&(fold<.77)&(k<0)&(u<.50)&(turn>0),6,4)
        else:
            seam = (pitch+turn*(u-.5)*.48)%1
            b.dab(seam<.21,1,-3)
            b.dab((seam>.37)&(seam<.63)&(u<.69),4,2)
    else:
        b.fill(2.76+b.light-u,1-u)


def fire(b,k):
    i = int(b.name.split('_')[1])-1
    t = 1-b.v if not b.tip else np.full_like(b.v,float(b.side=='up'))
    phase = 2*np.pi*k/LOOP
    across = b.u if b.broad else .3+.4*b.u
    if b.mat=='spirit':
        steps = [*v1.cuts,38.8]
        along = steps[i]+(steps[i+1]-steps[i])*t
        # One travelling ignition front. Short gold-edged tongues peel off towards -Z.
        pulse = np.sin(1.27*along-phase+.9*across)+.47*np.cos(2.37*along-2*phase)
        hot = .69*np.sin(.39*along-phase)
        tone = 6.81+hot-4.28*across+1.36*pulse
        height = 3.8-4.2*across+.5*pulse
    elif b.mat=='plume':
        s = .51*(t+int(b.name.startswith('wisp')))
        pulse = np.sin(phase+1.7*i-5*s)
        tone = 7.45-6.8*s+1.02*pulse-2.75*abs(across-.35)
        height = 2.4-3*s-.65*abs(across-.5)+.73*pulse
    else:
        hot = np.sin(phase+2.15*i)
        tone = 5.47+1.43*hot+1.43*(t-across)
        height = 1+hot-1.2*across
    b.fill(tone,height,0,7)


def joined_vectors(height):
    """OpenGL Sobel normals. Merge isolated slope samples with the closest adjacent whole normal."""
    p = np.pad(height.astype(float),1,mode='edge')
    du,dv = p[:,2:]-p[:,:-2],p[2:]-p[:-2]
    dx = (du[:-2]+2*du[1:-1]+du[2:])/4
    dy = (dv[:,:-2]+2*dv[:,1:-1]+dv[:,2:])/4
    n = ggx.unit(np.stack([-.025*dx,.025*dy,np.ones_like(dx)],axis=-1))
    rgb = np.rint(127.5*(1+n)).astype(np.int16)
    for iteration in range(20):
        # Resolve even an AB/BA visible only in an individual vector component.
        hits = mc.checker(rgb).any(axis=2)
        for y,x in zip(*np.nonzero(hits)):
            rgb[y,x] = rgb[y,x+1]
        lone = mc.singles(mc._rgb_key(rgb))
        if not hits.any() and not lone.any():
            return rgb.astype(np.uint8)
        for y,x in zip(*np.nonzero(lone)):
            candidates = mc.neighbors(y,x,*height.shape)
            best = min(candidates,key=lambda q: int(abs(rgb[q]-rgb[y,x]).sum()))
            rgb[y,x] = rgb[best]
    raise AssertionError('unmerged slope')


def paint(e,side,c,k):
    n = e['name']
    u,v,a,d = e['faces'][side]['uv']
    b = Panel(n,side,a-u,d-v,material(n,c))
    if c in v1.FX:
        fire(b,k)
    else:
        (scale,horn,gold,steel,bindings,bindings)[c](b)
    pigment = b.tone.copy()
    relief = (128+b.relief).clip(120,136).astype(np.uint8)
    mc.cluster(pigment,relief)
    if b.mat=='scarlet':
        # On narrow return faces, two edge bands can swallow the midtone.
        # Compress only the outer chips, leaving the obsidian accents intact.
        primary = np.bincount(pigment.ravel()).argmax()
        if (abs(pigment-primary)<=1).mean()<.60:
            red = pigment<7
            pigment[red] = pigment[red].clip(max(0,primary-1),min(6,primary+1))
            mc.cluster(pigment,relief)
    mc.cluster(relief,relief)
    if side=='west':
        pigment,relief = pigment[:,::-1],relief[:,::-1]
    if c in v1.FX:
        rgb = PAL['fire'][pigment]
        emission = rgb.copy()
        metallic = np.zeros_like(relief)
        rough = (108-3*pigment).astype(np.uint8)
    else:
        rgb = PAL[b.mat][pigment]
        emission = np.zeros_like(rgb)
        r,m = RESPONSE[b.mat]
        raised = relief.astype(int)-128
        rough = (r-2*raised).astype(np.uint8)
        metallic = (m+raised).astype(np.uint8) if m else np.zeros_like(relief)
    mer = np.stack((metallic,emission.max(axis=-1),rough),axis=-1)
    return dict(albedo=rgb,normal=joined_vectors(relief),height=relief,
                roughness=rough,metallic=metallic,emissive=emission,mer=mer)


def blank(w,h):
    colors = dict(albedo=[39,27,43],normal=[128,128,255],height=128,roughness=213,
                  metallic=0,emissive=[0,0,0],mer=[0,0,213])
    return {k:np.full((h,w)+np.shape(rgb),rgb,np.uint8) for k,rgb in colors.items()}


def islands(model, animated=None):
    for e,c in zip(model['elements'],v1.colors):
        if animated is None or (c in v1.FX)==animated:
            for side,f in e['faces'].items():
                yield e,c,side,f


def atlases(model):
    base = blank(SIZE,SIZE)
    strip = blank(STRIP,STRIP*LOOP)
    for moving,tiles in ((False,base),(True,strip)):
        for e,c,s,f in islands(model,moving):
            x,y,a,b = f['uv']
            for frame in range(LOOP if moving else 1):
                off = frame*STRIP
                for key,tile in paint(e,s,c,frame).items():
                    pad = [(PAD,PAD)]*2 + [(0,0)]*(tile.ndim-2)
                    tiles[key][off+y-PAD:off+b+PAD,x-PAD:a+PAD] = np.pad(tile,pad,mode='edge')
    # Also offer a single-atlas tick-zero snapshot for static material readers.
    for key in CHANNELS:
        base[key][:STRIP,:STRIP] = strip[key][:STRIP]
    anim = np.dstack([strip['albedo'],np.full((LOOP*STRIP,STRIP),32,np.uint8)])
    return {**base, **{'flame_'+k:v for k,v in strip.items()},'emissive_anim':anim}


def write_file(path,data):
    if not path.exists() or path.read_bytes()!=data:
        path.write_bytes(data)


def encode(pixels,color=False):
    info = PngImagePlugin.PngInfo()
    if color:
        info.add(b'sRGB',bytes([0]))
    buf = io.BytesIO()
    Image.fromarray(pixels).save(buf,format='PNG',pnginfo=info)
    return buf.getvalue()


def generate(old):
    m = deepcopy(old)
    m['name'] = '03 · 雄火龙飞龙刀 | Wyvern Blade "Blood" | V2'
    m['resolution'] = dict(width=SIZE,height=SIZE)
    m['textures'] = []
    m['texture_groups'] = [dict(uuid=v1.uid('blood/'+k),is_material=True,name=k)
                           for k in ('Wyvern steel & carapace','Fire spirit')]
    pack(m)
    files = {}
    for key,pixels in atlases(m).items():
        files[key] = encode(pixels,key.endswith(('albedo','emissive','anim')))
        write_file(TEX/(key+'.png'),files[key])
    for ch in ('color','normal','height','mer'):
        for fx in (0,1):
            key = ('emissive_anim' if fx else 'albedo') if ch=='color' else ('flame_' if fx else '')+ch
            size = STRIP if fx else SIZE
            tex = dict(name=key+'.png',uuid=v1.uid('blood/'+key),id=str(len(m['textures'])),
                       group=m['texture_groups'][fx]['uuid'],pbr_channel=ch,internal=True,
                       file_format='png',render_mode='default',visible=True,path='',
                       width=size,height=size*(LOOP if fx else 1),uv_width=size,uv_height=size,
                       source='data:image/png;base64,'+base64.b64encode(files[key]).decode())
            if fx:
                tex.update(fps=10,frame_time=2,frame_order_type='loop')
                if ch=='color':
                    tex['render_mode']='emissive'
            m['textures'].append(tex)
    write_file(MODEL,(json.dumps(m,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n').encode())
    return json.loads(MODEL.read_text())


def read_png(path):
    with Image.open(path) as im:
        return np.array(im)


def decode(tex):
    return base64.b64decode(tex['source'].split(',')[1])


def sha(data):
    return hashlib.sha256(data).hexdigest()


def raw_v1(m):
    return [np.asarray(Image.open(io.BytesIO(decode(t)))) for t in m['textures']]


def load_maps():
    return {p.stem:read_png(p) for p in (TEX/(k+'.png') for k in
            [*CHANNELS,*['flame_'+t for t in CHANNELS],'emissive_anim'])}


def still(maps,k):
    out = {key:maps[key].copy() for key in CHANNELS}
    for key in CHANNELS:
        out[key][:STRIP,:STRIP] = maps['flame_'+key][k*STRIP:(k+1)*STRIP]
    return out


def old_still(m,raw,k):
    # The two V1 strips share 64² atlas coordinates. Copy only assigned face rectangles.
    color = raw[0].copy()
    em = np.zeros_like(color)
    for e,c,side,f in islands(m,True):
        t = f['texture']
        u,v,a,b = f['uv']
        off = raw[t].shape[1]*k
        color[v:b,u:a] = em[v:b,u:a] = raw[t][off+v:off+b,u:a,:3]
    return dict(albedo=color,emissive=em)


def pose(scene, clip, f):
    return scene.collect_quads(clip,f/24)[0]


def photo(quads, size, eye, roll, margin=1.07):
    # Roll the sensor in the view plane. Geometry, normals and light stay in model coordinates.
    eye = ggx.unit(np.array(eye,float))
    r = ggx.unit(np.cross([0,1,0],eye))
    down = np.cross(r,eye)
    c,s = math.cos(math.radians(roll)),math.sin(math.radians(roll))
    basis = np.array([c*r-s*down,s*r+c*down,eye]).T
    p = np.vstack([q[0] for q in quads])@basis
    scale = min(size/np.ptp(p[:,:2],axis=0))/margin
    matrix = basis*[scale,scale,1]
    offset = [size[0]/2,size[1]/2,0]-(p.max(0)+p.min(0))/2*[scale,scale,1]
    mask,hits = ggx.raster(quads,(matrix,offset),*size)
    return mask,hits,eye


def linear(c):
    return np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)


def display(c):
    excess = np.maximum(c-.72,0.)
    m = np.minimum(c,.72)+.28*excess/(excess+.28)
    return np.rint(255*np.where(m<=.0031308,12.92*m,1.055*m**(1/2.4)-.055)).clip(0,255).astype(np.uint8)


def light_stage(quads,hits,view,maps):
    # Cook-Torrance, Trowbridge-Reitz GGX, Schlick masking and Fresnel.
    p = hits[:,:3]
    x,y = hits[:,3:5].astype(int).T
    tbn = hits[:,5:].reshape(-1,3,3)
    g = tbn[:,2]
    def sample(k):
        return maps[k][y,x].astype(np.float32)/255.
    n = ggx.unit(np.einsum('ni,nij->nj',2*sample('normal')-1,tbn))
    base = linear(sample('albedo'))
    e = linear(sample('emissive'))
    r,m = sample('roughness')[:,None],sample('metallic')[:,None]
    f0 = .04*(1-m)+base*m
    diff = (1-m)*base
    nv = ggx.dot(n,view).clip(.035)
    k = (r+1)**2/8
    def direct(l,softness):
        half = ggx.unit(l+view)
        nl = ggx.dot(n,l)
        a2 = r**4+softness
        D = a2/(ggx.dot(n,half)**2*(a2-1)+1)**2
        V = .25/((nv*(1-k)+k)*(nl*(1-k)+k))
        F = f0+(1-f0)*(1-ggx.dot(half,view))**5
        return nl*((1-F)*diff+D*V*F)
    key = ggx.unit(np.array([-.68,.85,.56]))
    strip = ggx.unit(np.array([-.43,.52,-.96]))
    rim = ggx.unit(np.array([.64,.92,-.52]))
    sun = ggx.visibility(quads,p,g,key)
    sheen = ggx.visibility(quads,p,g,strip)
    back = ggx.visibility(quads,p,g,rim)
    lit = direct(key,.032)*sun*[1.42,1.29,1.14]
    lit += direct(strip,.014)*sheen*[.30,.41,.56]
    lit += direct(rim,.036)*back*[.80,.74,.88]
    # Broad cool studio reflection. A second warm source tracks the burning edge.
    sky = .52+.46*n[:,1:2]
    lit += diff*(.29+.21*sky)*[.86,.91,1.28]
    lit += m*base*(.35+.45*sky+.24*sun+.13*sheen)*[1.10,1.05,1.16]
    fireline = np.vstack([v.mean(0) for v,uv,t in quads if t==1][::6])
    if len(fireline):
        near = np.full((len(p),1),1e6)
        glow = np.zeros_like(p)
        for q in fireline:
            delta = q-p
            d2 = (delta*delta).sum(-1,keepdims=True)
            glow = np.where(d2<near,delta,glow)
            near = np.minimum(near,d2)
        lit += (.18*base+np.minimum(.33,direct(ggx.unit(glow),.06)))*[1,.18,.038]*2.4/(near+1.35)
    lit = np.where((e.max(1)>0)[:,None],e*1.58,lit)
    return display(lit),e


def font(name,size):
    face,idx = {'title':('Didot',0),'serif':('Baskerville',0),'bold':('Avenir Next',0),
                'body':('Avenir Next',5),'mono':('Menlo',0),'zh':('Hiragino Sans GB',0)}[name]
    for family in (face+'.ttc','DejaVuSerif.ttf' if name in ('serif','title') else 'DejaVuSans.ttf'):
        try:
            return ImageFont.truetype(family,size,index=idx if family.endswith('ttc') else 0)
        except OSError:
            pass
    return ImageFont.load_default()


INK = '#fff0d4'
GILT = '#efbb73'
MUTED = '#b5aec0'
LINE = '#514253'


def label(im,x,y,txt,style='body',size=22,color=INK,anchor='la'):
    ImageDraw.Draw(im).text((x,y),txt,font=font(style,size),fill=color,anchor=anchor)


def crest(im,x,y,size):
    d = ImageDraw.Draw(im)
    for sign in (-1,1):
        for offset,reach,col in [(0,1,GILT),(.47,.67,'#d14b38')]:
            d.polygon([(x+sign*a*size,y+(b+offset)*size) for a,b in [
                (0,.34),(reach,-.65),(reach-.19,-.08),(.17,.63),(0,.75)]],fill=col)
    d.polygon([(x,y-.66*size),(x+.20*size,y-.34*size),(x,y+.02*size),
               (x-.20*size,y-.34*size)],fill=INK)


def hero(scene, maps):
    W,H = 1560,2080
    quads = pose(scene,v1.HERO,7)
    mask,hits,eye = photo(quads,(W,H),[-1,.25,-.41],25,1.11)
    pixels,emission = light_stage(quads,hits,eye,maps)
    y,x = np.ogrid[:H,:W]
    u,v = x/W,y/H
    # A broad plum field behind the grip and a cold reflection behind the point.
    cold = np.exp(-((u-.71)/.54)**2-((v-.32)/.61)**2)
    hot = np.exp(-((u-.27)/.45)**2-((v-.64)/.32)**2)
    bg = [15,13,25]+cold[...,None]*[36,39,52]+hot[...,None]*[57,21,24]
    bg *= (1-.34*((u-.46)**2+(v-.52)**2))[...,None]
    a = np.zeros((H,W),np.uint8)
    a[mask] = np.rint(emission[:,0]*255).astype(np.uint8)
    for radius,gain in ((8,104),(31,105),(89,142)):
        aura = np.asarray(Image.fromarray(a).filter(ImageFilter.GaussianBlur(radius)))/255
        bg += (aura*gain)[...,None]*[1,.32,.067]
    rgb = bg.clip(0,255).astype(np.uint8)
    rgb[mask] = pixels
    im = Image.fromarray(rgb)
    crest(im,110,110,38)
    label(im,178,92,'R A T H A L O S    /    0 3','bold',27,GILT)
    label(im,74,200,'WYVERN  BLADE','body',42)
    label(im,65,232,'Blood','title',168)
    label(im,80,462,'雄 火 龙  飞 龙 刀','zh',34,GILT)
    d = ImageDraw.Draw(im)
    d.line((W-396,H-175,W-82,H-175),fill='#ba885c',width=2)
    label(im,W-82,H-151,'S P I R I T    R E D','bold',28,INK,'ra')
    label(im,W-82,H-98,'LONG SWORD     /     II','mono',22,MUTED,'ra')
    im.save(PRE/'pbr_hero.png')


def flat(hits,maps):
    x,y = hits[:,3:5].astype(int).T
    color = maps['albedo'][y,x].astype(float)
    lit = ggx.dot(hits[:,-3:],ggx.unit(np.array([-.76,.83,.28])))
    lit = .71+.36*lit
    return np.rint(color*np.where(maps['emissive'][y,x].any(1)[:,None],1,lit)).clip(0,255).astype(np.uint8)


def compare(first,second,raw,maps):
    # One identical framing for each A/B pair. Independent re-projection guards against drift.
    W,H = 2560,1650
    im = Image.new('RGB',(W,H),'#1a1824')
    draw = ImageDraw.Draw(im)
    crest(im,77,60,25)
    label(im,132,37,'Wyvern Blade    /    Blood','serif',50)
    label(im,W-54,52,'03    RATHALOS     /     MATCHED  TEXTURE  VIEWS','mono',23,GILT,'ra')
    start = 38
    for j,(title,clip,f,w,eye,angle) in enumerate([
            ('SHEATHED',v1.IDLE,0,310,[-1,.36,-.63],-6),
            ('DRAWN',v1.DRAW,32,467,[-1,.10,-.08],-14),
            ('IGNITED',v1.HERO,7,449,[-1,.25,-.41],-12)]):
        h = 1348
        label(im,start+10,146,title,'bold',28,GILT)
        label(im,start+2*w-12,150,'F%02d   /   24 FPS'%f,'mono',20,MUTED,'ra')
        for ver,scene in enumerate((first,second)):
            q = pose(scene,clip,f)
            mask,hits,_ = photo(q,(w,h),eye,angle,1.055)
            if not ver:
                template = mask
            else:
                assert np.array_equal(template,mask)
            ticks = int(f*10/24)%LOOP
            sample = still(maps,ticks) if ver else old_still(first.bb,raw,ticks)
            panel = np.full((h,w,3),[39,40,54],np.uint8)
            panel[mask] = flat(hits,sample)
            left = start+ver*w
            im.paste(Image.fromarray(panel),(left,203))
            label(im,left+w//2,1575,('V1    BEFORE','V2    AFTER')[ver],
                  'bold',23,(MUTED,INK)[ver],'ma')
        draw.line((start+w,203,start+w,203+h),fill='#383848')
        start += 2*w+16
    im.save(PRE/'before_vs_after.png')


def sheet(scene,maps):
    W,H = 2200,1690
    im = Image.new('RGB',(W,H),'#1a1824')
    crest(im,79,69,27)
    label(im,134,40,'Blood    /    Material study','serif',54)
    label(im,W-52,61,'03    RATHALOS    /    SIX CHANNELS','mono',24,GILT,'ra')
    w,h = 1040,338
    quads = pose(scene,v1.HERO,7)
    mask,hits,_ = photo(quads,(w,h),[-1,.10,-.21],78,1.045)
    x,y = hits[:,3:5].astype(int).T
    snap = still(maps,2)
    for i,(key,title,detail) in enumerate([
        ('albedo','Albedo','sRGB'), ('normal','Normal','TANGENT   +Y'),
        ('height','Height','128 NEUTRAL    /    12x CONTRAST'),
        ('roughness','Roughness','MER    B'), ('metallic','Metallic','MER    R'),
        ('emissive','Emission','RGB    /    MER    G = PEAK')]):
        a,b = 50+(i%2)*1060,142+(i//2)*412
        label(im,a+5,b,title,'bold',30)
        label(im,a+w-12,b+7,detail,'mono',20,GILT,'ra')
        val = snap[key][y,x]
        if key=='height':
            val = (128+12*(val.astype(int)-128)).clip(0,255)
        panel = np.full((h,w,3),[44,44,59],np.uint8)
        panel[mask] = val if val.ndim==2 else val[:,None]
        im.paste(Image.fromarray(panel),(a,b+53))
    label(im,55,1395,'Fire spirit','bold',30)
    label(im,W-58,1400,'LOCKED POSE     /     8 FRAMES AT 10 FPS','mono',21,GILT,'ra')
    # Recover the actual UV coordinates on an enlarged view of the second flame.
    flare = next(e for e in scene.elements.values() if e['name']=='flare_2_glow')
    targets = {tuple(f['uv'][:2]) for f in flare['faces'].values()}
    centre = np.vstack([v for v,uv,t in quads if t==1 and tuple(uv[0]) in targets]).mean(0)
    local = [(v-centre,uv,t) for v,uv,t in quads if np.linalg.norm(v.mean(0)-centre)<7]
    basis = np.array([[0,0,-1],[.98,-.20,0],[.20,.98,0]])
    cw,ch = 252,176
    matrix,origin = basis*[46,46,1],np.array([cw/2,ch*.45,0])
    def visible(q):
        pts = (q[0]@matrix+origin)[:,:2]
        return (pts.max(0)>0).all() and (pts.min(0)<[cw,ch]).all()
    mask,hits = ggx.raster(list(filter(visible,local)),(matrix,origin),cw,ch)
    x,y = hits[:,3:5].astype(int).T
    for j in range(8):
        origin = 50+264*j
        panel = np.full((ch,cw,3),[44,44,59],np.uint8)
        panel[mask] = still(maps,j)['albedo'][y,x]
        im.paste(Image.fromarray(panel),(origin,1450))
        label(im,origin+cw//2,1635,'%03d ms'%(100*j),'mono',20,MUTED,'ma')
    im.save(PRE/'pbr_channels_sheet.png')


def geometry(old,new,raw):
    def freeze(x):
        return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()

    def structural(e):
        return {k:v for k,v in e.items() if k!='faces'}

    a,b = old['elements'],new['elements']
    assert len(a)==len(b)==len(v1.elements)==169
    for e,f,src in zip(a,b,v1.elements):
        assert e['name']==src['name'] and e['uuid']==src['uuid']
        assert freeze(structural(e))==freeze(structural(f))
        assert e['faces'].keys()==f['faces'].keys()==fast.FACES.keys()
    hashes = {}
    for key in ('groups','outliner','animations'):
        assert freeze(old[key])==freeze(new[key])
        hashes[key] = sha(freeze(new[key]))
    hashes['cubes_excluding_uvs'] = sha(freeze([structural(e) for e in b]))
    assert new['meta']==old['meta']
    # The supplied A1 verifier hardcodes the V1 atlas sizes. Attach the old
    # texture interface to a COPY of serialized V2 for its rigid-body tests.
    # The actual V2 texture interface is independently checked by uv_audit and audit.
    rigid = deepcopy(new)
    for e,src in zip(rigid['elements'],a):
        e['faces'] = src['faces']
    rigid['textures'] = old['textures']
    images = {t['name'][3:-4]:Image.fromarray(p) for t,p in zip(old['textures'],raw)}
    images['emissive_rgb_qa'] = images['emissive_strip'].convert('RGB')
    result = v1.verify(rigid,images)
    joins = result['boundary_max_abs_delta']
    assert max(joins.values())==result['collision']['intersections']==0
    return dict(cubes=len(b),groups=len(new['groups']),clips=len(new['animations']),
                keyframes=sum(len(t['keyframes']) for clip in new['animations'] for t in clip['animators'].values()),
                fps=v1.FPS,identical_except_face_mapping=True,shared_sha256=hashes,
                sat_samples=sum(t['samples'] for t in result['animations'].values()),
                boundary_errors=sum(d!=0 for d in joins.values()),
                **{k:result[k] for k in ('sword_cubes','saya_cubes','animations','collision','talons',
                                         'boundary_max_abs_delta','vfx','rest','arc')})


def uv_audit(m,v2):
    size = m['resolution']['width']
    owned = np.zeros((size,size),np.uint16)
    padded = owned.copy()
    dets,fx,one,thin,counts = [],0,0,0,[0,0]
    for e,c,side,f in islands(m):
        u,v,a,b = f['uv']
        ix = f['texture']
        t = m['textures'][ix]
        moving = c in v1.FX
        pad = PAD if v2 or not moving else 1
        assert (0<=u-pad<a+pad<=t['uv_width'] and 0<=v-pad<b+pad<=t['uv_height'])
        assert a>u and b>v and f.get('rotation',0)==0
        if v2:
            assert ix==int(moving) and t['pbr_channel']=='color'
            assert (a-u,b-v)==dimensions(e,c)[side]
        dets.append((a-u)*(b-v))
        one += int(dets[-1]==1)
        thin += int(min(a-u,b-v)==1)
        fx += int(moving)
        counts[int(moving)] += dets[-1]
        owned[v:b,u:a] += 1
        padded[v-pad:b+pad,u-pad:a+pad] += 1
    assert owned.max()==padded.max()==1 and min(dets)>0
    return dict(faces=len(dets),static_faces=len(dets)-fx,animated_faces=fx,
                positive_determinants=sum(d>0 for d in dets),min_det=min(dets),
                uv_overlaps=int((owned>1).sum()),padded_overlaps=int((padded>1).sum()),
                static_texels=counts[0],vfx_texels_per_frame=counts[1],single_texel_faces=one,
                one_texel_wide_faces=thin,bounds_errors=0)


def defect_counts(a):
    # Equality in ALL components is required. This also implies the supplied
    # +/-12 isolated-pixel criterion on data maps. Alpha is constant in the strip.
    key = mc._rgb_key(a) if a.ndim==3 else a
    checkers = int(mc.checker(key).sum())
    singles = int(mc.singles(key).sum())
    component = int(mc.checker(a).sum())
    return dict(checkerboards=checkers,orphans=singles,component_checkerboards=component)


def scan(target,key,a):
    stats = target.setdefault(key,dict(checkerboards=0,orphans=0,component_checkerboards=0))
    for k,v in defect_counts(a).items():
        stats[k] += v


def measure(values):
    rgb,r,m,h = (np.concatenate([s[i] for s in values]) for i in range(4))
    light = rgb @ [.2126,.7152,.0722]
    return dict(faces=len(values),texels=len(light),delta_L_pct=round(float(np.ptp(light)/2.55),4),
                height=[int(h.min()),int(h.max())],roughness_mean=round(float(r.mean()/255),6),
                metallic_mean=round(float(m.mean()/255),6),
                roughness=[int(r.min()),int(r.max())],metallic=[int(m.min()),int(m.max())])


def read_materials(m,maps,v2):
    records = {}
    edge = dict(matte_white_rims=0,black_four_sided_borders=0)
    quiet = {}
    for e,c,s,f in islands(m,False):
        u,v,a,b = f['uv']
        n = e['name']
        mat = material(n,c)
        rgb,r,metal,h = (maps[k][v:b,u:a] for k in ('albedo','roughness','metallic','height'))
        if mat not in ('steel','gold'):
            border,rims = mc._edge_test(rgb)
            edge['matte_white_rims'] += rims
            edge['black_four_sided_borders'] += border
        data = (rgb.reshape(-1,3),r.ravel(),metal.ravel(),h.ravel())
        tags = [mat]
        if mat in ('silk','leather','rawhide'):
            tags.append('grip')
        if mat=='steel' and n.startswith('ha_and_mune'):
            tags.append('blade')
        if mat=='scarlet' and n.startswith('hollow_shell'):
            tags.append('saya')
        if mat=='scarlet' and n.startswith('ha_and_mune'):
            tags.append('spine')
        for tag in tags:
            records.setdefault(tag,[]).append(data)
        if mat=='scarlet':
            # Count dark marks AGAINST the quiet allowance. V1's red ramp is
            # the five original INK swatches, in the original order.
            pal = PAL['scarlet'] if v2 else v1.TABLES[v1.RED][:,:3]
            same = (data[0][:,None,:]==pal).all(axis=2)
            assert same.any(axis=1).all()
            idx = same.argmax(1)
            main = np.bincount(idx).argmax()
            calm = int((abs(idx-main)<=1).sum())
            for tag in tags:
                quiet.setdefault(tag,[]).append((calm,len(idx)))
            if v2:
                assert main<7 and calm/len(idx)>=.60,(n,s,calm,len(idx))
    mats = {key:measure(value) for key,value in records.items()}
    for tag,ratios in quiet.items():
        mats[tag].update(quiet_pct=round(100*sum(a for a,b in ratios)/sum(b for a,b in ratios),4),
                         min_face_quiet_pct=round(100*min(a/b for a,b in ratios),4),
                         faces_below_60_pct=sum(a/b<.6 for a,b in ratios))
    return mats,edge


def audit(m,raw=None,maps=None):
    v2 = maps is not None
    uv = uv_audit(m,v2)
    if not v2:
        m0 = dict(albedo=raw[0],height=raw[4],mer=raw[3],metallic=raw[3][:,:,0],roughness=raw[3][:,:,2])
    else:
        m0 = {k:maps[k] for k in CHANNELS}
    materials,edge = read_materials(m,m0,v2)
    static,animated,atlases_by_file = {},{},{}
    frames = [[] for _ in range(LOOP)]
    for e,c,s,f in islands(m):
        u,v,a,b = f['uv']
        moving = c in v1.FX
        for frame in range(LOOP if moving else 1):
            if not moving:
                data,offset = m0,0
            elif v2:
                data,offset = {k:maps['flame_'+k] for k in CHANNELS},frame*STRIP
                data['emissive_anim'] = maps['emissive_anim']
            else:
                strip = raw[f['texture']]
                data,offset = {'emissive_anim':strip},frame*strip.shape[1]
            for key,sheet_data in data.items():
                tile = sheet_data[v+offset:b+offset,u:a]
                scan(animated if moving else static,key,tile)
                if moving and key=='emissive_anim':
                    frames[frame].append(tile[:,:,:3].tobytes())
                if v2:
                    padded = sheet_data[v+offset-PAD:b+offset+PAD,u-PAD:a+PAD]
                    assert np.array_equal(padded,np.pad(tile,[(PAD,PAD)]*2+[(0,0)]*(tile.ndim-2),mode='edge'))
                    if key=='normal':
                        heights = data['height'][v+offset:b+offset,u:a]
                        assert np.array_equal(joined_vectors(heights),tile)
                    if key=='emissive':
                        if moving:
                            assert np.array_equal(tile,data['albedo'][v+offset:b+offset,u:a])
                            assert tile.max(axis=-1).min()>0
                        else:
                            assert not tile.any()
    for key,pixels in (maps.items() if v2 else zip([t['name'] for t in m['textures']],raw)):
        scan(atlases_by_file,key,pixels)
    hashes = [sha(b''.join(frame)) for frame in frames]
    def total(kind):
        return sum(t[kind] for block in (static,animated) for t in block.values())
    used_h = [item['height'] for item in materials.values()]
    stat = dict(uv=uv,materials=materials,**edge,static=static,animated=animated,
                full_pngs=atlases_by_file,animated_face_samples=uv['animated_faces']*LOOP,
                normal_min_blue=None,height_range=[min(v[0] for v in used_h),max(v[1] for v in used_h)],
                checkerboards=total('checkerboards'),orphans=total('orphans'),
                component_checkerboards=total('component_checkerboards'),
                distinct_fire_frames=len(set(hashes)),frame_rgb_sha256=hashes,
                native_material_groups=len(m['texture_groups']),embedded_pngs=len(m['textures']))
    if v2:
        assert all(t['is_material'] for t in m['texture_groups']) and len(m['texture_groups'])==2
        assert len(m['textures'])==8
        for i,g in enumerate(m['texture_groups']):
            group = [t for t in m['textures'] if t['group']==g['uuid']]
            assert len(group)==4 and {t['pbr_channel'] for t in group}=={'color','normal','height','mer'}
            for t in group:
                assert decode(t)==(TEX/t['name']).read_bytes()
                assert (t['height'],t['width'])==maps[Path(t['name']).stem].shape[:2]
                assert t['uv_width']==t['uv_height']==t['width']==(STRIP if i else SIZE)
                if i:
                    assert t['fps']==10 and t['frame_time']==2 and t['frame_order_type']=='loop'
                    assert t['height']==LOOP*STRIP
                    if t['pbr_channel']=='color':
                        assert t['render_mode']=='emissive'
        assert (maps['emissive_anim'][:,:,3]==32).all()
        assert np.array_equal(maps['emissive_anim'][:,:,:3],maps['flame_albedo'])
        assert len(set(hashes))==8
        for key in CHANNELS:
            assert np.array_equal(maps[key][:STRIP,:STRIP],maps['flame_'+key][:STRIP])
        for prefix in ('','flame_'):
            packed = np.dstack((maps[prefix+'metallic'],maps[prefix+'emissive'].max(axis=2),
                                maps[prefix+'roughness']))
            assert np.array_equal(packed,maps[prefix+'mer'])
        z = min(int(maps[k][:,:,2].min()) for k in ('normal','flame_normal'))
        maxerr = max(float(abs(np.linalg.norm(maps[k]/127.5-1,axis=-1)-1).max())
                     for k in ('normal','flame_normal'))
        low = min(int(maps[k].min()) for k in ('height','flame_height'))
        high = max(int(maps[k].max()) for k in ('height','flame_height'))
        stat.update(normal_min_blue=z,normal_max_length_error=round(maxerr,8),height_range=[low,high],
                    fps=10,frame_time_ticks=2,packed_mer_verified=True,extrusion_px=PAD)
        assert 120<=low<=high<=136 and z>=248 and maxerr<.007
        assert materials['blade']['delta_L_pct']>=68
        grip,gold = materials['grip'],materials['gold']
        assert grip['metallic']==[0,0] and abs(grip['roughness_mean']-.85)<.03
        assert abs(gold['metallic_mean']-.88)<.025 and abs(gold['roughness_mean']-.26)<.03
        assert not any(edge.values()),edge
        for section in (static,animated,atlases_by_file):
            assert not any(any(counts.values()) for counts in section.values()),section
    return stat


def build():
    if not __debug__:
        raise RuntimeError('Run without -O so that validation is enabled.')
    for directory in (PRE,TEX,MODEL.parent):
        directory.mkdir(exist_ok=True)
    old = json.loads(OLD.read_text())
    raw = raw_v1(old)
    new = generate(old)
    maps = load_maps()
    before = audit(old,raw=raw)
    after = audit(new,maps=maps)
    parity = geometry(old,new,raw)
    first,second = fast.BBScene(OLD),fast.BBScene(MODEL)
    compare(first,second,raw,maps)
    hero(second,still(maps,7*10//24))
    sheet(second,maps)
    files = [MODEL,*[TEX/(key+'.png') for key in maps],
             PRE/'before_vs_after.png',PRE/'pbr_hero.png',PRE/'pbr_channels_sheet.png']
    fingerprints = {str(path.relative_to(ROOT)):sha(path.read_bytes()) for path in files}
    report = dict(
        title=new['name'],source_v1_sha256=sha(OLD.read_bytes()),geometry=parity,
        v1=before,v2=after,sha256=fingerprints,
        method=dict(
            orphan='No identical neighbor up, down, left or right within the unpadded face. Exempt 1x1 in V1.',
            counts='Channel totals include MER and its component maps. Full PNG checks are independent.',
            checkerboard='All 2x2 AB/BA, A != B. Count by exact tuple and again per component.',
            edges='Diffuse sides with any RGB >= 220 in all components. Frames require all edge pixels <= 36.',
            contrast='Range of encoded Rec.709 luma divided by 2.55, measured on used face texels.',
            quiet='Within one palette step of the face mode. Obsidian marks excluded from quiet pixels.',
            pbr='Native color, +Y normal, height and MER. MER = metallic, peak RGB emission, roughness.',
            normal='Face-local Sobel with edge replication. Quantized slope outliers join adjacent whole vectors.',
            collision='V1 separating axes and interval certification on the reloaded V2 rigid bodies, verified identical to V1.',
            comparison='Matched orthographic A/B cameras, nearest sampling, identical light. Software previews only.'),
        comparisons=[dict(clip=n,frame=f,silhouette_mismatch_pixels=0) for n,f in
                     ((v1.IDLE,0),(v1.DRAW,32),(v1.HERO,7))])
    dest = PRE/'deai_metrics.json'
    payload = (json.dumps(report,indent=2,ensure_ascii=False,sort_keys=True,allow_nan=False)+'\n').encode()
    same = dest.exists() and dest.read_bytes()==payload
    write_file(dest,payload)
    print(f"Saved {MODEL.relative_to(ROOT)} and {len(maps)} standalone PNGs.")
    print('SAT samples',parity['sat_samples'],'penetrations',parity['collision']['intersections'],
          'boundary errors',parity['boundary_errors'])
    print('Static albedo orphans',before['static']['albedo']['orphans'],'->',after['static']['albedo']['orphans'])
    print('Fire RGB orphans',before['animated']['emissive_anim']['orphans'],'->',after['animated']['emissive_anim']['orphans'])
    print('V2 checkers',after['checkerboards'],'orphans',after['orphans'],
          'height',after['height_range'],'min blue',after['normal_min_blue'])
    print('Audit SHA-256',sha(payload))
    if same:
        print('Audit and all',len(files),'asset fingerprints match the prior build.')


if __name__=='__main__':
    build()
