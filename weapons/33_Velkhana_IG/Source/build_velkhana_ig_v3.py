#!/usr/bin/env python3
"""Wise Fylos / Icescepter. W2 material painting, flight rig, proofs and delivery."""
import base64
import ctypes
import io
import json
import math
import re
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
W1 = ROOT / 'Model/Velkhana_IG_W1.bbmodel'
MODEL = ROOT / 'Model/Velkhana_IG.bbmodel'
OUT = ROOT / 'Preview'
TEX = ROOT / 'Textures'
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / '_inputs'))
import deai_mc_tex as ink
import preview_bbmodel_fast as bb

SIZE, PAD, GAP, PPU, FPS = 544, 2, 2, 4, 24
ROT = bb.matrix_zyx
AXIS = np.array([0.,17.,0.])
POLE, BUG, CUFF = 'glaive_root', 'kinsect_root', 'left_wrist_cuff'
ALL = (POLE, BUG, CUFF)
WINGS = {'wing_fl':(-1,58), 'wing_fr':(1,58), 'wing_hl':(-1,46), 'wing_hr':(1,46)}
IDLE, DRAW, TWIRL, FLIGHT = 'sheathed_straight_idle','unsheathe_draw','combat_twirl_and_mark','kinsect_flight_harvest'
ENDS = {IDLE:96, DRAW:36, TWIRL:72, FLIGHT:120}
ZERO = (0,0,0)


def uid(label):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'velkhana/wise_fylos/w2/'+label))


def unit(a):
    return a / np.linalg.norm(a,axis=-1,keepdims=True)


def save_json(path, content):
    path.write_text(json.dumps(content,ensure_ascii=False,indent=2)+'\n', encoding='utf8')


# Extend the supplied recipe table for this project only. The W1 inputs expose
# frost_crystal and ice_glow, so use their chips as a starting point.
ICE = 'velkhana_ice_glaze'
PT = 'velkhana_silver_filigree'
DARK = 'velkhana_deep_frost'
CORE = 'aurora_violet'
LINING = 'midnight_leather'
INK = 'wing_venation'
SCALE = 'glacier_scale'
PEARL = 'moon_silver'
GOLD = 'pale_electrum'
frost = ink.RECIPES['velkhana_frost_crystal'].colors.split()
ink.RECIPES.update({
    ICE: ink.Recipe(' '.join(['465381','5873a4',frost[3],'8ebbe1','afd8f2','d4ecfc','f3fbff']),
                    (36,85),(0,0),68),
    PT: ink.Recipe('3a3c55 575f7f 7888a6 9dabc2 c2cfe2 e0eaf4 fafcff',
                   (54,100),(212,247),75),
    DARK: ink.Recipe('0c1025 171d38 242c50 354269 495986 657fa8 92abd0',
                     (74,128),(145,199),60),
    CORE: ink.Recipe('332b6a 55448f 7961b4 9983d6 baaaf2 e0deff f8fcff',
                     (39,85),(0,0),100),
    LINING: ink.Recipe('131728 1a2034 20273d 2b344e 3a455f 4c5771 657089',
                       *ink.MATTE,35),
    INK: ink.Recipe('060815 0b0e1e 101529 171e34 222b46 344462 4c6082',
                    (126,159),(21,47),36),
    SCALE: ink.Recipe('1c2342 283e67 3c618e 4e8cbf 77b9e0 a2daf1 c7e9f9',
                      (93,155),(16,44),75),
    PEARL: ink.Recipe('565875 797d9c 99a3bd b5c3d9 d4ddea eceff5 fffcf7',
                      (115,169),(40,77),67),
    GOLD: ink.Recipe('72604e 90754e b89760 d4b77b e9cc86 fbe4a0 fff3c6',
                     (75,124),(114,171),61),
})
ink.EMISSIVES.add(CORE)
ink.MATTE_FACES.add(LINING)


def material(bone,part,chip,side):
    if bone in WINGS:
        if part in ('eye','glint','underspot'):
            return GOLD
        if part in ('plume','shoulder') or (part=='underwing' and bone.startswith('wing_f')):
            return PEARL if side in ('north','south','east') else INK
        if part in ('ray','frost','tip_inlay','underwing'):
            return SCALE if side in ('north','south','east','west') else INK
        if part=="apex" and side in ("east","up" if bone.endswith("r") else "down"):
            return PEARL
        if part in ('rim','fringe','edge') and side in ('north','south'):
            return SCALE
        return INK
    if bone=='heart_crystal':
        return CORE if part in ('heart','point','pavilion','spire','glint') else (
            PT if part=='lance' else DARK)
    if bone==CUFF:
        if part in ('band','saddle'):
            return LINING
        if part=='intaglio' or (part=='panel' and chip==3):
            return DARK
        return PT
    if bone in ('head','thorax','abdomen') or bone.startswith(('tarsi_','antenna_')):
        if part in ('eye','dew','cerci','brow'):
            return SCALE
        if part in ('mask','crest','ruff','mantle','snowdrop','collar','pauldron'):
            return PEARL
        if part in ('scute','lancet','club'):
            return DARK if chip in (3,4) else PT
        return INK
    if bone=='icicle_fork' and part in ('hook','icicle','fang','barb','facet'):
        return ICE
    if bone=='straight_shaft':
        if part in ('reed','bell','neck_inlay'):
            return ICE
        if part in ('neck','wrap','spar'):
            return DARK
        if part=='ice_flute':
            return PT if chip==1 else ICE
    if bone.startswith('tine_') and part in ('blade','knife','keel','foible','facet','split'):
        return ICE
    if bone=='mark_nozzle':
        return (PT if side=='east' and part!='channel' else
                ICE if part in ('edge','apex') and chip==2 else DARK)
    return (PT,PT,ICE,DARK,DARK,DARK)[chip]


class Relief:
    """Sample occlusion by the fixed fittings at the two engraved sockets."""
    def __init__(self, cubes):
        pieces = [c for c in cubes if c['name'].startswith(('tine_','crown_socket','straight_shaft','frost_trigger'))]
        self.center = np.array([c['origin'] for c in pieces])
        self.half = np.array([np.subtract(c['to'],c['from'])*.5 for c in pieces])
        self.axes = np.array([ROT(*c['rotation']) for c in pieces])

    def recess(self, xyz, normal):
        # An outward probe darkens undercuts, leaving free edges clear.
        probes = xyz.reshape(-1,3) + normal*.19
        d = np.einsum('pji,jik->pjk',probes[:,None,:]-self.center,self.axes)
        clearance = np.max(np.abs(d)-self.half,axis=2)
        return np.clip((.17-clearance.min(1))/.29,0,1).reshape(xyz.shape[:2])


def make_tile(bone, part, index, mat, chip, side, vertices, relief):
    tl,bl,br,tr = vertices
    uaxis, vaxis = tr-tl, bl-tl
    w,h = np.floor(np.linalg.norm([uaxis,vaxis],axis=1)*PPU+.5).astype(int).clip(1)
    face = unit(np.cross(vaxis,uaxis))
    y,x = np.indices((h,w))
    a,b = (x+.5)/w,(y+.5)/h
    p = tl + a[...,None]*uaxis + b[...,None]*vaxis
    # Follow the local growth axis from the socket to the cutting end.
    u = 1-a if side=='north' else a
    v = b if side!='down' else 1-b
    if bone in WINGS and bone.endswith('l') and side in ('north','south'):
        v = 1-v
    if bone in WINGS or bone.startswith(('thorax','head','tarsi','abdomen','antenna')):
        face = ROT(0,63,0)@face
        if bone in WINGS:
            sign,angle = WINGS[bone]
            face = ROT(0,sign*angle,0)@face
    light = face @ [-.31,.80,.52]
    # Broad strokes. The long pieces have highlights that travel across several cubes.
    X,Y,Z = p[...,0],p[...,1]-17,p[...,2]
    sweep = .52*np.cos(.72*X-.56*Y+.4*Z) + .24*np.cos(1.87*X+.72*Z)
    facet = .67 - 1.25*v
    ao = 0.
    if bone.startswith(('tine_','crown_socket','straight_shaft')) and (
            -22.6<X.mean()<-12.2 or -1.8<X.mean()<5.4):
        ao = relief.recess(p,face)
    tone = 3.15 + .86*light + .77*facet + .57*sweep
    height = 128 + 2*facet + sweep
    if mat==PT:
        # Drawn silver leaf over a slate-violet chasing. Lights stretch along the grain.
        edge = part in ('crest','chisel','ridge','flute','flame','fillet','fang','barb','lip','feather')
        base = 4.79 if edge else 3.89 if part in ('welt','blade','binding','tracery','guard') else 3.45
        tone = base + .98*light + facet + .9*sweep - 1.48*ao
        height = 129.2 + 2.9*facet - 3.3*ao + .5*sweep
        cut = u + .24*v
        glint = (cut>.34)&(cut<.60)&(v<.76)
        if w>=6:
            tone += glint*1.25 - .56*((cut>.71)&(cut<.94))
            height += (v<.25)*2.2
        if part in ('root','claw','lobes','shoulder','rib','neck_leaf','finial','panel','seal','tracery'):
            # A split acanthus leaf. One deep cut bends up to meet the raised tip.
            long,across = (u,v) if w>=h else (v,u)
            arc = .64 - .41*(2*long-1)**2
            groove = (np.abs(across-arc)<.147)&(long>.11)&(long<.94)
            spur = (np.abs(across-(1.11-1.25*long))<.12)&(long>.37)&(long<.80)
            line = groove|spur
            rim = (across<arc-.15)&(across>arc-.43)&(long>.18)
            tone += .82*rim-2.15*line
            height += 2.35*rim-6.2*line
    elif mat==DARK:
        tone = 2.43 + .78*light + .65*facet + .75*sweep - ao
        height = 126.9+facet*2-3*ao+sweep
        if part=='wrap':
            # Swept leather-blue grip shadows under the three stations of silver ties.
            shadows = np.min(np.abs(X[...,None]-.57*Y[...,None] -
                                [-11.16,-10.16,-9.16,-6.53,-5.53,-4.53,-1.9,-.9,.1]),axis=2)
            tone += .64-1.53*(shadows<.32)+.48*(v<.35)
            height += 2.-3.7*(shadows<.36)
        elif bone=='mark_nozzle':
            tone += 1.26 if part in ('apex','edge') else -.64 if part in ('channel','lancet') else .36
            tone += .76*((u>.4)&(u<.78)&(v<.5))
        elif part in ('palm','calyx','ferrule','ring','crook','seat','panel'):
            hollow = (abs(v-.32-.52*(u-.36)**2)<.21)&(u>.18)
            tone += .8 - 1.56*hollow
            height += 2-5*hollow
    elif mat==ICE:
        caustic = u+.29*v
        tip = np.clip((np.abs(X)-20.)/9,0,1)
        tone = 3.28 + .83*light + .53*sweep + .74*facet + .78*tip - 1.1*ao
        height = 129.4 + 1.42*facet - 2*ao
        if part in ('hook','facet','barb') and bone=='icicle_fork':
            tone -= 1.3
        if part in ('reed','ice_flute'):
            tone += .51 - .31*(X-7).clip(0,7)
        # Alternating broad planes inside the glaze, with one withheld white reflection.
        plane = (caustic>.38)&(caustic<.70)
        flash = (caustic>.73)&(caustic<.94)&(v<.69)
        tone += 1.58*flash - .92*plane + .55*(v>.78)
        height += 2.22*flash - 2.1*plane
        if part=='bell':
            line = (abs(v-.72+.51*u)<.2)&(u<.87)
            tone -= 1.83*line
            height -= 4.8*line
    elif mat==CORE:
        # All pavilion planes share a single white focus. Violet returns on both tips.
        depth = np.abs(X+24.93+.32*Y-.19*Z)
        heart = np.clip(1-depth/2.8,0,1)
        tone = .76 + 4.83*heart + .74*light + .68*facet
        if part=='glint':
            tone += 1.53
        if part=='pavilion' and side=='south':
            tone -= 1.14
        if part=='point' and index>4:
            tone += 1.24
        height = 127.6 + 3.5*heart + 1.3*facet
    elif mat==LINING:
        tone = 2.47+.69*light+.52*facet+.44*sweep
        crease = ((a+.52*b>.65)&(a+.52*b<.86)&(b>.48))|((a-.42*b>.51)&(a-.42*b<.70)&(b<.44))
        tone += .68*(b<.19)-.94*crease
        height = 127.5+facet+1.2*(a<.25)-2.12*crease
    elif mat==INK:
        tone = 1.56+.6*light+.62*facet+.45*sweep
        if part in ('fringe','scallop','barb','rim','club','tail_tip','edge'):
            tone += 1.19
        height = 126.1+2.6*facet+.7*sweep
    elif mat==SCALE:
        if part in ('frost','tip_inlay'):
            tone = 5.04 + .53*light + .75*facet - 1.94*abs(u-.36) - .14*(index>24)
        elif part in ('ray','underwing'):
            tone = 5.89-4.12*u + .6*facet + .42*light - .41*(index>11)
        elif part in ('rim','edge','fringe'):
            tone = 1.64 + .53*light + facet - .86*u
        else:
            tone = 3.42+.95*light+facet+.61*sweep
        height = 128.6+2.7*facet+1.17*(u<.51)
    elif mat==PEARL:
        tone = 4.47+.71*light+.93*facet+.31*sweep
        if part in ('plume','underwing'):
            tone += .84 - 1.11*u - 1.52*(v>.65)
        height = 129.3+2.26*facet-u
    elif mat==GOLD:
        tone = 4.13+.61*light+.82*facet+.6*(u<.51)
        height = 131+1.3*facet-u
    codes = np.rint(tone).clip(0,6).astype(np.uint8)
    z = np.rint(height).clip(119,135).astype(np.uint8)
    ink.cluster(codes,z)
    # On small, clipped slivers keep one dominant plane either side of the fold.
    if mat!=CORE:
        key = int(np.bincount(codes.flatten()).argmax())
        if np.mean(abs(codes.astype(int)-key)<=1)<.6:
            codes = np.clip(codes,max(0,key-1),min(6,key+1))
    tile = ink.channels(mat,codes,z)
    if mat==CORE:
        tile.maps['emissive'] = np.rint(tile.maps['albedo'][...,:3]*[.41,.422,.465]).astype(np.uint8)
    return tile


def paint(doc):
    tiles, refs, slots = {},{},{}
    relief = Relief(doc['elements'])
    for c in doc['elements']:
        bone, serial, part = re.split(r'_(\d+)_',c['name'],maxsplit=1)
        points = np.array([[c['to' if i&(1<<d) else 'from'][d] for d in range(3)] for i in range(8)])
        points = (points-c['origin'])@ROT(*c['rotation']).T + c['origin']
        for side, indices in bb.FACES.items():
            ref = c['faces'][side]
            chip = int(ref['uv'][0]//8)
            key = c['name']+'.'+side
            mat = material(bone,part,chip,side)
            verts = points[[indices[i] for i in bb.QUAD_ORDER]]
            tiles[key] = make_tile(bone,part,int(serial),mat,chip,side,verts,relief)
            refs[key] = ref
    x,y,row = GAP,GAP,0
    for key in sorted(tiles,key=lambda k:tuple(-n for n in tiles[k].size[::-1])):
        tile = tiles[key]
        w,h = map(int,tile.size)
        if x+w+2*PAD+GAP>SIZE:
            y += row
            x,row = GAP,0
        u,v = x+PAD, y+PAD
        slots[key]=[u,v,u+w,v+h]
        assert v+h+PAD+GAP<=SIZE
        refs[key].update(uv=slots[key],texture={CORE:4,ICE:8}.get(tile.material,0))
        row = max(row,h+2*PAD+GAP)
        x += w+2*PAD+GAP
    return tiles,slots


# Eight continuous exposures. Adjacent planes pick up the peak one frame apart.
BREATH = np.array([.86,.89,.936,.982,1.,.972,.921,.877])
def export_png(tiles, slots):
    base = dict(albedo=(19,24,43,255),normal=(128,128,255),height=128,
                roughness=160,metallic=0,emissive=(0,0,0),transmission=0)
    maps = {k:np.full((SIZE,SIZE)+np.shape(v),v,np.uint8) for k,v in base.items()}
    phase = np.zeros((SIZE,SIZE),np.int8)
    padded = np.zeros_like(phase)
    for key,tile in tiles.items():
        x,y,r,b = slots[key]
        rect = np.s_[y-PAD:b+PAD,x-PAD:r+PAD]
        padded[rect] += 1
        for name,a in tile.maps.items():
            maps[name][rect] = np.pad(a, [(PAD,PAD)]*2+[(0,0)]*(a.ndim-2),mode='edge')
        if tile.material==CORE:
            phase[rect] = -1 if 'pavilion' in key else 1 if 'spire' in key or 'glint' in key else 0
        if tile.material==ICE:
            maps['transmission'][rect] = np.rint(30+maps['albedo'][rect][...,0]*.18).astype(np.uint8)
    assert padded.max()==1
    maps['mer'] = np.dstack((maps['metallic'],maps['emissive'].max(2),maps['roughness']))
    frames = [np.rint(maps['emissive']*BREATH[(i-phase)%8,None]).astype(np.uint8) for i in range(8)]
    maps['emissive_anim'] = np.concatenate(frames)
    for k,a in maps.items():
        ink.save_channel(TEX/(k+'.png'), 'emissive' if k=='emissive_anim' else k, a)
    return {k:np.array(Image.open(TEX/(k+'.png'))) for k in maps}


def embed(doc,maps):
    doc.update(name='Wise Fylos / Icescepter',model_identifier='velkhana_ig',textures=[],
               texture_groups=[],resolution=dict(width=SIZE,height=SIZE))
    def group(name):
        doc['texture_groups'].append(dict(uuid=uid(name),name=name,is_material=True,material_config={}))
    def insert(name,channel,arr,mode='default'):
        data = io.BytesIO()
        Image.fromarray(arr).save(data,'PNG')
        t = dict(name=name+'.png',uuid=uid(name),id=str(len(doc['textures'])),path='',
                 group=doc['texture_groups'][-1]['uuid'],internal=True,visible=True,file_format='png',
                 pbr_channel=channel,width=SIZE,height=len(arr),uv_width=SIZE,uv_height=SIZE,
                 render_mode=mode,source='data:image/png;base64,'+base64.b64encode(data.getvalue()).decode())
        if len(arr)>SIZE:
            t.update(fps=10,frame_time=2,frame_order_type='loop',frame_interpolate=False)
        if name=='ice_glaze':
            t['force_translucent']=True
        doc['textures'].append(t)
    group('Platinum • midnight • scales')
    insert('albedo','color',maps['albedo'])
    for ch in ('normal','height','mer'):
        insert(ch,ch,maps[ch])
    group('Aurora • 10 fps')
    active = maps['emissive'].any(2)
    strip = maps['emissive_anim']
    # Retain the violet pigment in the colour view. Inverse alpha controls glow
    # in Texture mode. The MER intensity drives the same pulse in Material mode.
    frame = np.broadcast_to(maps['albedo'],(8,SIZE,SIZE,4)).copy()
    frame[:,~active,:] = [0,0,0,255]
    frame = frame.reshape(-1,SIZE,4)
    amp = strip.max(2).astype(float)
    primary = np.tile(maps['emissive'].max(2),(8,1))
    shift = np.rint(.56*(amp-.93*primary))
    frame[...,:3] = (frame[...,:3]+shift[...,None]).clip(0,255)
    frame[...,3] = 255-np.rint(.68*amp)
    insert('aurora_emissive','color',frame,'emissive')
    neutral = dict(normal=[128,128,255],height=128,mer=[0,0,160])
    for ch in neutral:
        a = maps[ch].copy()
        a[~active] = neutral[ch]
        a = np.concatenate([a]*8)
        if ch=='mer':
            a[...,1] = strip.max(2)
        insert('aurora_'+ch,ch,a)
    group('Glacial enamel')
    enamel = maps['albedo'].copy()
    enamel[...,3] = 255-maps['transmission']
    insert('ice_glaze','color',enamel)
    for ch in neutral:
        a = maps[ch].copy()
        a[maps['transmission']==0] = neutral[ch]
        insert('glaze_'+ch,ch,a)


def ease(f,a,b):
    x = max(0.,min(1.,(f-a)/(b-a)))
    return x*x*(3-2*x)


def curve(f,*marks):
    """Cubic Hermite. Carry velocity through monotone keys, brake at reversals."""
    t = np.array([m[0] for m in marks])
    q = np.array([m[1] for m in marks],float)
    if f<=t[0]:
        return q[0]
    if f>=t[-1]:
        return q[-1]
    rates = np.diff(q,axis=0)/np.diff(t)[:,None]
    rates_at_keys = np.zeros_like(q)
    l,r = rates[:-1],rates[1:]
    rates_at_keys[1:-1] = np.where(l*r>0,np.sign(l)*np.minimum(abs(l),abs(r)),0.)
    i = np.searchsorted(t,f,side='right')-1
    dt = t[i+1]-t[i]
    a = (f-t[i])/dt
    return ((1-a)**2*((1+2*a)*q[i]+a*dt*rates_at_keys[i])
            + a*a*((3-2*a)*q[i+1]+(a-1)*dt*rates_at_keys[i+1]))


def orbit(f):
    # An ellipse centred on the heart with a near and far pass.
    t = (f-32)/48 * 2*math.pi
    a = -math.pi/3-t
    far = ease(f,42,54)*(1-ease(f,56,66))
    return np.array([-26.75+15.25*math.cos(a),17+11.8*math.sin(a),9.2-16.4*far])


def flight_path(f, perch):
    if 32<=f<=80:
        return orbit(f)
    if f<32:
        return curve(f,(8,perch),(12,perch+[-2.5,-.62,1.7]),(19,[-11.,10.,9.9]),
                     (26,[-13.1,9.6,11.3]),(31,orbit(31)),(32,orbit(32)))
    return curve(f,(80,orbit(80)),(81,orbit(81)),(85,[-22,3.68,8.3]),
                 (92,[-15.5,3.39,5.1]),(101,perch+[-3.22,.38,2.52]),
                 (107,perch+[-1.08,.14,.69]),(111,perch))


def choreography(name,f,perch):
    tracks = {}
    def key(bone,r=None,p=None):
        for channel,value in [('rotation',r),('position',p)]:
            if value is not None:
                tracks[bone,channel] = np.round(value,8)
    carry = (0,0,-51)
    stow = (0,0,4.2)
    wrist = (-2.5,3.65,0.)
    turn,shift,arm = ZERO,ZERO,ZERO
    air = opening = spring = twitch = 0.
    kin = np.zeros(3)
    bug_turn = np.zeros(3)
    phase = 2*math.pi*(f-24)/6
    if name==IDLE:
        breath = (1-math.cos(f*math.pi/24))*.5
        turn,shift = carry,np.array(stow)+[0,.148*breath,0]
        arm = np.array(wrist)+[-.06*breath,.20*breath,.08*breath]
        spring = 3.4*breath
        twitch = math.sin(2*math.pi*f/32)*breath
    elif name==DRAW:
        turn = curve(f,(0,carry),(5,(-3,3,-55)),(14,(12,20,-47)),(23,(32,-10,10)),
                     (29,(14,-5,4)),(36,ZERO))
        shift = curve(f,(0,stow),(5,(.4,-.5,5)),(13,(-2.6,4.2,6.5)),(22,(-1.1,3.45,5.8)),
                      (29,(.7,1.26,1.84)),(36,ZERO))
        arm = curve(f,(0,wrist),(9,(-3,2.5,-.9)),(21,(-1,-1.84,-2.4)),(36,ZERO))
        spring = 6.2*math.sin(f/36*math.pi)**2
    elif name==TWIRL:
        # Finger roll through one revolution, counter-sweep, nozzle jab and small recoil.
        turn = curve(f,(0,ZERO),(8,(20,9,-19)),(16,(43,12,83)),(24,(109,-9,257)),
                     (31,(142,-12,372)),(36,(126,-15,365)),(45,(55,4,178)),
                     (53,(-14,-6,-4)),(57,(-19,-8,6)),(60,(-12,-6,10)),(65,(3,-3,4)),(72,ZERO))
        shift = curve(f,(0,ZERO),(8,(1,2,8.9)),(18,(-1,4.4,12.4)),(28,(2,2.3,13.5)),
                      (38,(-1.6,2.7,12.2)),(48,(1,1.7,11.6)),(53,(-.9,1.8,9)),
                      (57,(5.7,1.4,7)),(60,(3,1.7,6)),(65,(1,.82,3.4)),(72,ZERO))
        arm = curve(f,(0,ZERO),(9,(2,-1,-2)),(26,(.52,-2.4,-4.6)),(45,(-1,-2.6,-3.1)),
                    (57,(2.2,-1.2,-1.7)),(72,ZERO))
        spring = 4*math.sin(f*math.pi/36)**2
    elif name==FLIGHT:
        kin = flight_path(f,perch)-perch
        air = ease(f,8,19)*(1-ease(f,99,111))
        opening = ease(f,5,17)*(1-ease(f,103,117))
        # Bank into the far turn. Resolve the bank in the low recovery arc.
        bug_turn = curve(f,(8,ZERO),(14,(-7,31,14)),(21,(1,60,7)),(26,(4,63,5)),
                         (34,(-7,48,32)),(44,(-13,68,13)),(55,(-6,80,-36)),
                         (64,(9,59,-41)),(73,(11,44,-15)),(82,(-5,55,27)),
                         (91,(-13,83,-38)),(101,(-6,38,-14)),(111,ZERO))
        kin[1] += .15*air*math.sin(phase+.5)
        twitch = air*math.sin(phase-.5)
    key(POLE,turn,shift)
    key(CUFF,p=arm)
    key(BUG,bug_turn,arm+kin)
    for wing,(side,fold) in WINGS.items():
        front = wing.startswith('wing_f')
        # Each hinge has its own timing. The hind pair lags and feathers a shorter stroke.
        a = phase - (0 if front else .89) + side*(.076 if front else .12)
        down = (34 if front else 26)*math.sin(a)
        flutter = (down-7+side*2.8*math.cos(a*.5))*air
        yaw = side*(fold*opening+flutter+spring*(1 if front else .68))
        pitch = (3.7 if front else -2.4)*math.cos(a)*air
        rake = side*air*(3 if front else 2.7)*math.sin(a-.86)
        key(wing,(pitch,yaw,rake))
    key('abdomen',(-3.1*air-2*twitch,-1.4*twitch,.62*spring+2.2*twitch))
    key('head',(1.6*twitch,1.1*spring,1.4*twitch))
    for side,ch in [(-1,'l'),(1,'r')]:
        key('antenna_'+ch,(2*twitch-5*air,0,side*(1.6*spring+3.6*twitch-9*air)))
        key('tarsi_'+ch,(0,side*air*17,side*air*7))
    return tracks


def animate(doc):
    ids = {g['name']:g['uuid'] for g in doc['groups']}
    perch = np.array(next(g['origin'] for g in doc['groups'] if g['name']==BUG))
    doc['animations'] = []
    for name,end in ENDS.items():
        poses = [choreography(name,f,perch) for f in range(end+1)]
        animators = {}
        for bone,channel in poses[0]:
            values = np.array([pose[bone,channel] for pose in poses])
            if not values.any():
                continue
            track = animators.setdefault(ids[bone],dict(name=bone,type='bone',keyframes=[]))
            for i,value in enumerate(values):
                if 0<i<end and np.array_equal(values[i-1],value) and np.array_equal(values[i+1],value):
                    continue
                dp = {k:str(float(a)) if a else '0' for k,a in zip('xyz',value)}
                track['keyframes'].append(dict(uuid=uid(f'{name}/{bone}/{channel}/{i}'),
                     channel=channel,time=i/FPS,interpolation='linear',data_points=[dp]))
        doc['animations'].append(dict(name=name,uuid=uid(name),loop='loop' if name==IDLE else 'hold',
                                     length=end/FPS,snapping=FPS,override=True,animators=animators))


def geometry(scene,roots=ALL,clip=None,f=0):
    tree = scene.bb['outliner']
    scene.bb['outliner'] = [n for n in tree if scene.groups[n['uuid']]['name'] in roots]
    try:
        return scene.collect_quads(clip,f/FPS)
    finally:
        scene.bb['outliner'] = tree


def build():
    doc = json.loads(W1.read_text())
    tiles,slots = paint(doc)
    maps = export_png(tiles,slots)
    embed(doc,maps)
    animate(doc)
    MODEL.write_text(json.dumps(doc,separators=(',',':'),ensure_ascii=False)+'\n',encoding='utf8')
    return bb.BBScene(MODEL),tiles,slots,maps


def motion_check(scene):
    """Use reloaded 5.0 hierarchy, including the cube rotations, at every exposure."""
    original = json.loads(W1.read_text())
    assert original['groups']==scene.bb['groups'] and original['outliner']==scene.bb['outliner']
    assert len(scene.groups)==24 and len(scene.elements)==len(scene.bb['elements'])==429
    for cube in original['elements']:
        assert all(cube[k]==scene.elements[cube['uuid']][k] for k in cube if k!='faces')
    _,rest = geometry(scene,(POLE,))
    span = float(np.ptp(rest[:,0]))
    assert abs(span-63)<1e-6
    centers = rest.reshape(-1,8,3).mean(1)
    central = np.flatnonzero(np.linalg.norm((centers-AXIS)[:,1:],axis=1)<1.e-6)
    stations = central[np.argsort(centers[central,0])]
    probes = stations[[0,len(stations)//2,-1]]
    report,ends = {},{}
    for clip,last in ENDS.items():
        tracks = scene.clips[clip]
        anim = next(a for a in scene.bb['animations'] if a['name']==clip)
        assert anim['snapping']==FPS and anim['length']==last/FPS
        for uuid_key,track in anim['animators'].items():
            assert scene.groups[uuid_key]['name']==track['name']
            assert all(k['channel']!='scale' and abs(k['time']*FPS-round(k['time']*FPS))<1e-8
                       for k in track['keyframes'])
        bends, lengths, drift, locked = [],[],[],[]
        for i in range(last+1):
            def sample(name,ch):
                return np.array(bb.eval_channel(tracks.get(name,{}).get(ch),i/FPS,ZERO))
            r = sample(POLE,'rotation')
            R = ROT(*r)
            t = sample(POLE,'position')
            _,points = geometry(scene,(POLE,),clip,i)
            local = (points-AXIS-t)@R+AXIS
            drift.append(float(np.linalg.norm(local-rest,axis=1).max()))
            lengths.append(float(np.ptp(points@R[:,0])))
            a,b,c = points.reshape(-1,8,3).mean(1)[probes]
            u,v = b-a,c-b
            bends.append(math.degrees(math.atan2(np.linalg.norm(np.cross(u,v)),u@v)))
            if clip==IDLE:
                assert tuple(r)==(0,0,-51)
            if clip!=FLIGHT or i<=8 or i>=111:
                locked.append(float(np.linalg.norm(sample(BUG,'position')-sample(CUFF,'position'))))
                assert not sample(BUG,'rotation').any()
            if i in (0,last):
                _,corners = geometry(scene,ALL,clip,i)
                values = np.concatenate([sample(n,ch) for n in sorted(g['name'] for g in scene.groups.values())
                                          for ch in ('position','rotation')])
                ends[clip,i] = corners,values
        delta = max(abs(n-span) for n in lengths)
        assert max(max(drift),max(bends),delta,max(locked))<=1.e-6
        report[clip]=dict(frames=last+1,min_len=round(min(lengths),5),max_len=round(max(lengths),5),
            max_bend_deg=round(max(bends),9),max_length_change_bb=round(delta,9),
            raw_max_bend_deg=max(bends),raw_max_length_change_bb=delta,
            max_corner_drift_bb=max(drift),perched_offset_error_bb=max(locked))
    links = [(IDLE,IDLE),(IDLE,DRAW)] + [(a,b) for a in (DRAW,TWIRL,FLIGHT) for b in (TWIRL,FLIGHT)]
    joins = {}
    for start,end in links:
        a,av = ends[start,ENDS[start]]
        b,bv = ends[end,0]
        d = float(np.linalg.norm(b-a,axis=1).max())
        e = float(np.abs(bv-av).max())
        assert max(d,e)<=1e-6
        joins[start+' → '+end] = dict(corner_bb=d,channel_error=e)
    return dict(clips=report,frames_checked=sum(ENDS.values())+len(ENDS),bind_span_bb=span,
                drawn_len=round(span,2),sheathed_len=round(span,2),carry_deg=51,
                max_bend_deg=max(m['max_bend_deg'] for m in report.values()),
                max_length_change_bb=max(m['max_length_change_bb'] for m in report.values()),
                boundaries=joins,max_boundary_error_bb=max(j['corner_bb'] for j in joins.values()))


def verify(s,tiles,slots,maps):
    actual = {c['name']+'.'+side:ref['uv'] for c in s.elements.values() for side,ref in c['faces'].items()}
    assert actual==slots
    data = ink.audit_deai_textures(tiles,uvs=actual,atlas={ch:maps[ch] for ch in ink.CHANNELS})
    strip = maps['emissive_anim'].reshape(8,SIZE,SIZE,3)
    emission = maps['emissive'].any(2)
    assert np.array_equal(strip.max(0),maps['emissive'])
    assert all(ink.pixel_defects(maps[k],k)==(0,0) for k in ('emissive_anim','mer','transmission'))
    assert np.array_equal(s.textures[0]['arr'],maps['albedo'])
    assert np.array_equal(s.textures[7]['arr'][...,1],maps['emissive_anim'].max(2))
    assert np.array_equal(s.textures[8]['arr'][...,3],255-maps['transmission'])
    assert s.textures[4]['frames']==8 and s.textures[4]['fps']==10
    permitted = np.zeros_like(emission)
    active = 0
    for cube in s.elements.values():
        for side,face in cube['faces'].items():
            u,v,x,y = face['uv']
            key = cube['name']+'.'+side
            gem = tiles[key].material==CORE
            assert (face['texture']==4)==gem
            assert (face['texture']==8)==(tiles[key].material==ICE)
            if gem:
                assert key.startswith('heart_crystal_')
                permitted[v-PAD:y+PAD,u-PAD:x+PAD] = True
                active += int(emission[v:y,u:x].sum())
            assert bool(maps['transmission'][v:y,u:x].any())==(tiles[key].material==ICE)
    leaks = int((emission&~permitted).sum()+strip[:,~permitted].any(2).sum())
    assert leaks==0 and active>0
    quiet = [m for m in data['materials'].values() if 'quiet_pct' in m]
    calm = sum(m['quiet_pct']*m['texels'] for m in quiet)/sum(m['texels'] for m in quiet)
    motion = motion_check(s)
    data.update(pixels_per_bb=PPU,padding_px=PAD,gutter_px=GAP,emission_leaks=leaks,
                emissive_texels=active,emissive_bones=['heart_crystal'],
                flipbook=dict(frames=8,fps=10,peak_rgb=[a.max((0,1)).tolist() for a in strip]),
                quiet_pct=round(calm,3),min_face_quiet_pct=min(m['min_face_quiet_pct'] for m in quiet),
                cubes=len(s.elements),bones=len(s.groups),meshes=0,unchanged_w1_geometry=True,
                fps=FPS,straight_shaft=motion,max_boundary_error_bb=motion['max_boundary_error_bb'])
    save_json(OUT/'deai_metrics.json',data)
    return data


def load_maps():
    return {k:np.asarray(Image.open(TEX/(k+'.png'))) for k in (*ink.CHANNELS,'transmission','emissive_anim')}


class Studio:
    """Render only the deserialized cubes. A row holds p, du, dv and its UV box."""
    def __init__(self,s,maps):
        with tempfile.TemporaryDirectory() as tmp:
            lib = str(Path(tmp)/'ice_studio.so')
            subprocess.run(['c++','-std=c++17','-O3','-shared','-fPIC',
                            str(ROOT/'Source/ice_studio.cpp'),'-o',lib],check=True)
            dll = ctypes.CDLL(lib)
            self.expose,self.proof = dll.expose,dll.proof
        ptr,integer,real = ctypes.c_void_p,ctypes.c_int,ctypes.c_float
        self.expose.argtypes = [ptr,integer,ptr,integer,integer,integer,real,real,integer,ptr]
        self.expose.restype = None
        self.proof.argtypes = [ptr,integer,ptr,integer,integer,integer,real,ptr]
        self.proof.restype = None
        self.s = s
        self.maps = maps
        def linear(a):
            x = a.astype(np.float32)/255.
            return np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4)
        self.mat = np.zeros((SIZE,SIZE,12),np.float32)
        self.mat[:,:,:3] = linear(maps['albedo'][...,:3])
        self.mat[:,:,3:6] = maps['normal'].astype(np.float32)/127.5-1
        for i,k in enumerate(('roughness','metallic','transmission')):
            self.mat[:,:,6+i] = maps[k]/255.
        self.light = linear(maps['emissive_anim'].reshape(8,SIZE,SIZE,3))
        self.cache = {}

    def pose(self,roots=(POLE,),clip=None,f=0):
        key = (roots,clip,f)
        if key not in self.cache:
            quads,_ = geometry(self.s,roots,clip,f)
            v = np.array([q[0] for q in quads])
            uv = np.array([q[1] for q in quads])
            self.cache[key] = v,np.hstack([uv[:,0],uv[:,2]-uv[:,0]])
        return self.cache[key]

    def shot(self,wh,roots=(POLE,),clip=None,f=0,angles=ZERO,pad=1.06,
             focus=None,scale=None,center=None,ss=2,taps=5,lens=0,pulse=None,hero=False):
        W,H = wh
        w,h = W*ss,H*ss
        verts,uv = self.pose(roots,clip,f)
        frame = ROT(*angles)
        points = verts.reshape(-1,3)
        focus_pts = points if focus is None else points[(points[:,0]>=focus[0])&(points[:,0]<=focus[1])]
        pivot = np.array(center) if center is not None else (focus_pts.min(0)+focus_pts.max(0))/2
        view = (verts-pivot)@frame.T
        p = (focus_pts-pivot)@frame.T
        if center is None:
            for _ in range(8 if lens else 1):
                plane = p[:,:2]/(1-p[:,2:3]/lens) if lens else p[:,:2]
                delta = (plane.min(0)+plane.max(0))*.5
                view[...,:2] -= delta
                p[:,:2] -= delta
        if scale is None:
            plane = p[:,:2]/(1-p[:,2:3]/lens) if lens else p[:,:2]
            scale = min(np.array(wh)/np.ptp(plane,axis=0))/pad
        if hero:
            # Independent display poses. Both use the same lens and BB scale.
            bv,bu = self.pose((BUG,),FLIGHT,24)
            pivotb = (bv.min((0,1))+bv.max((0,1)))/2
            fly = (bv-pivotb)@ROT(-5,-5,11).T
            z = 9.
            fly += [(W*.196)/scale*(1-z/lens),(H*.170)/scale*(1-z/lens),z]
            view = np.vstack((view,fly))
            uv = np.vstack((uv,bu))
        stream = np.ascontiguousarray(np.hstack([view[:,0],view[:,3]-view[:,0],
                                                view[:,1]-view[:,0],uv]),dtype=np.float32)
        assert len(stream)%6==0
        self.mat[:,:,9:] = self.light[int(f*10/FPS)%8 if pulse is None else pulse]
        plane = np.zeros((h,w,5),np.uint8)
        self.expose(stream.ctypes.data,len(stream)//6,self.mat.ctypes.data,SIZE,w,h,
                    scale*ss,lens,taps,plane.ctypes.data)
        rgba = Image.fromarray(plane[:,:,:4]).resize(wh,Image.Resampling.LANCZOS)
        emission = Image.fromarray(plane[:,:,4]).resize(wh,Image.Resampling.BOX)
        return rgba,emission


def backdrop(wh):
    W,H = wh
    y,x = np.ogrid[:H,:W]
    u,v = x.astype(np.float32)/W,y.astype(np.float32)/H
    def field(x,y,a,b):
        return np.exp(-((u-x)/a)**2-((v-y)/b)**2)
    field0 = field(.19,.27,.40,.60)
    field1 = field(.74,.17,.28,.53)
    field2 = field(.91,.87,.27,.25)
    # Wide feathered beams on an unmarked blue-grey backdrop.
    streak = np.exp(-((u+.56*v-.64)/.26)**2)*field(.47,.16,.70,.49)
    rgb = (np.array([5,8,18],np.float32) + field0[...,None]*np.float32([16,24,50])
           +field1[...,None]*np.float32([53,78,99])+field2[...,None]*np.float32([67,85,114])
           +streak[...,None]*np.float32([12,19,25]))
    # Reflected cool light in the lower sweep, fading away from the subject.
    wash = field(.18,.78,.50,.28)*np.exp(-((v-.32*u-.76)/.19)**2)
    rgb += wash[...,None]*np.float32([9,14,26])
    return Image.fromarray(np.rint(rgb).astype(np.uint8))


def photo(shot,bg,halo=0):
    rgba,glow = shot
    pic = bg.copy() if isinstance(bg,Image.Image) else Image.new('RGB',rgba.size,bg)
    pic.paste(rgba,(0,0),rgba)
    if halo and glow.getbbox():
        c = np.asarray(pic).astype(np.float32)
        for radius,gain in ((.53,.53),(1.80,.54),(4.5,.46)):
            mist = np.asarray(glow.filter(ImageFilter.GaussianBlur(halo*radius)),dtype=np.float32)
            c += (1.-c/255.)*mist[...,None]*np.float32([.50,.38,1.])*gain
        pic = Image.fromarray(c.clip(0,255).astype(np.uint8))
    return pic


def hero(studio, wh=(2880,1800),ss=2,taps=12):
    shot = studio.shot(wh,angles=(-18,41,-28),pad=1.099,lens=92,ss=ss,taps=taps,pulse=4,hero=True)
    return photo(shot,backdrop(wh),wh[0]/59)


BG = (13,20,37)
FIELD = (28,40,63)
PAPER = (236,241,250)
STEEL = (153,178,208)
GILT = (228,206,156)
LINE = (61,84,112)


def face(size,kind):
    fonts = Path('/System/Library/Fonts')
    path,idx,fallback = {
        'display':('Supplemental/Didot.ttc',0,'DejaVuSerif.ttf'),
        'italic':('Supplemental/Didot.ttc',1,'DejaVuSerif-Italic.ttf'),
        'body':('Avenir Next.ttc',2,'DejaVuSans.ttf'),
        'mono':('Menlo.ttc',0,'DejaVuSansMono.ttf')
    }[kind]
    if (fonts/path).exists():
        return ImageFont.truetype(str(fonts/path),size,index=idx)
    try:
        return ImageFont.truetype(fallback,size)
    except OSError:
        return ImageFont.load_default(size=size)


class Page:
    def __init__(self,wh,title,section,detail):
        self.canvas = Image.new('RGB',wh,BG)
        self.d = ImageDraw.Draw(self.canvas)
        self.w,self.h = wh
        self.text(74,57,'33    /    V E L K H A N A      ·      I N S E C T   G L A I V E',21,GILT)
        self.text(70,137,title,83,PAPER,'display')
        self.text(self.w-74,60,section,24,GILT,anchor='rm')
        self.text(self.w-74,143,detail,32,STEEL,'body','rm')
        self.rule(74,212,self.w-74,212)

    def text(self,x,y,s,size=24,color=PAPER,kind='mono',anchor='lm'):
        self.d.text((x,y),s,font=face(size,kind),fill=color,anchor=anchor)

    def label(self,x,y,n,name):
        self.text(x,y,n,23,GILT)
        self.text(x+65,y,name,36,PAPER,'body')

    def rule(self,x,y,r,b):
        self.d.line([(x,y),(r,b)],fill=LINE,width=2)

    def panel(self,x,y,w,h,color=FIELD):
        self.d.rectangle((x,y,x+w-1,y+h-1),fill=color)

    def place(self,studio,rect,halo=0,**kwargs):
        x,y,w,h = rect
        plate = studio.shot((w,h),**kwargs)
        bg = self.canvas.crop((x,y,x+w,y+h))
        self.canvas.paste(photo(plate,bg,halo),(x,y))

    def finish(self,left,right,name):
        self.rule(74,self.h-92,self.w-74,self.h-92)
        self.text(74,self.h-48,left,22,STEEL)
        self.text(self.w-74,self.h-48,right,22,GILT,anchor='rm')
        self.canvas.save(OUT/name)


def showcase(studio):
    page = Page((2640,2310),'Wise Fylos   /   Icescepter','01    /    FORM  &  FINISH',
                'Frost Butterfly Kinsect   ·   Ice element')
    page.label(74,266,'01','Broadside')
    page.text(2566,266,'+Z    /    63.00 BB',24,STEEL,anchor='rm')
    page.place(studio,(62,315,2516,257),pad=1.016,taps=4,halo=22)
    page.panel(74,636,1573,698)
    page.panel(1677,636,889,698)
    page.label(111,693,'02','Four-pronged crown')
    page.text(1608,694,'VIOLET  /  PLATINUM',21,STEEL,anchor='rm')
    page.place(studio,(74,754,1573,551),angles=(-19,33,0),focus=(-32,-12.6),
               pad=1.057,ss=1,taps=9,pulse=4,halo=52)
    page.label(1714,693,'03','Flight')
    page.text(2534,694,'FROST BUTTERFLY',21,STEEL,anchor='rm')
    page.place(studio,(1692,750,860,563),roots=(BUG,),clip=FLIGHT,f=24,angles=(-9,-4,-6),
               pad=1.039,ss=1,taps=9)
    page.label(74,1400,'04','Diamond ferrule')
    page.place(studio,(74,1440,1524,254),angles=(-21,9,0),focus=(-3.5,13.1),pad=1.07,taps=4)
    page.rule(74,1726,1610,1726)
    page.label(74,1786,'05','Forked tail and mark nozzle')
    page.place(studio,(74,1824,1524,325),angles=(-16,-36,0),focus=(12,32),pad=1.08,taps=4)
    page.rule(1660,1380,1660,2157)
    page.label(1714,1400,'06','Left wrist perch')
    page.place(studio,(1690,1444,876,450),roots=(BUG,CUFF),angles=(24,-11,0),pad=1.06,taps=4)
    page.place(studio,(1722,1920,296,252),roots=(CUFF,),angles=(40,28,-9),pad=1.04,taps=5)
    page.text(2055,2012,'Platinum outer ring',32,PAPER,'body')
    page.text(2055,2072,'Midnight leather lining',29,STEEL,'body')
    page.finish('W I S E   F Y L O S     /     ICEBORNE','429 CUBES   ·   24 BONES   ·   4 WING PIVOTS',
                'showcase_sheet.png')


def motion_sheet(studio):
    page = Page((2900,2336),'Carry, draw and flight','02    /    MOTION   ·   24 FPS',
                'Wise Fylos   /   Frost Butterfly')
    rows = [
        ('Straight carry  /  Draw','51° AT REST     ·     0.0° BEND     ·     0.0 BB STRETCH',
         [(IDLE,0,'Carry'),(DRAW,12,'Lift'),(DRAW,17,'Clear'),(DRAW,22,'Sweep'),(DRAW,36,'Ready')]),
        ('Twirl and mark','FULL TURN     /     COUNTERSWEEP     /     NOZZLE THRUST',
         [(TWIRL,f,name) for f,name in [(7,'Wind-up'),(16,'Roll'),(24,'Turn'),(45,'Reverse'),(57,'Mark')]]),
        ('Crown orbit','FIXED CAMERA     /     CROWN AND WRIST DETAIL',
         [(FLIGHT,f,name) for f,name in [(15,'Launch'),(36,'Near pass'),(48,'Round the tip'),(60,'Far pass'),(92,'Return')]]),
        ('Perch and wing stroke','FOUR INDEPENDENT HINGES     /     4 HZ',
         [(FLIGHT,f,name) for f,name in [(0,'Perched'),(22,'Upstroke'),(24,'Opening'),(26,'Downstroke'),(120,'Settled')]])
    ]
    for row,(title,note,items) in enumerate(rows):
        top = 220+row*503
        page.label(74,top+47,'0'+str(row+1),title)
        page.text(2826,top+48,note,22,STEEL,anchor='rm')
        for j,(clip,i,label) in enumerate(items):
            x,y = 74+555*j,top+96
            page.panel(x,y,532,383,(23,34,55) if row%2==0 else FIELD)
            opts = dict(roots=ALL,clip=clip,f=i,ss=2,taps=2)
            if row==0:
                opts.update(center=(0,18,0),scale=5.92)
            elif row==1:
                opts.update(center=(1,20,0),scale=4.92)
            elif row==2:
                opts.update(center=(-24,17,0),scale=7.82)
            elif j in (0,4):
                opts.update(roots=(BUG,CUFF),angles=(21,-10,0),pad=1.10)
            else:
                opts.update(roots=(BUG,),angles=(22,-1,0),pad=1.09)
            page.place(studio,(x,y,532,343),halo=6,**opts)
            page.text(x+19,y+354,f'F{i:03}',20,GILT)
            page.text(x+511,y+354,label,24,PAPER,'body','rm')
    page.finish('328 FRAME SAMPLES    /    8 JOINS','W I S E   F Y L O S     ·     0.0 BB BOUNDARY ERROR',
                'morph_strip.png')


def channels_sheet(studio,data):
    page = Page((1950,2080),'Surface studies','03    /    PBR MAPS',
                '544 × 544 px    ·    4 px per BB    ·    2 px padding')
    maps = studio.maps
    entries = [('albedo','sRGB'),('normal','OpenGL  +Y'),('roughness','linear'),
               ('metallic','linear'),('height','linear'),('emissive','sRGB')]
    for i,(key,space) in enumerate(entries):
        x,y = 74+(i%3)*613,238+(i//3)*663
        page.label(x,y+26,'0'+str(i+1),key.capitalize())
        page.text(x+576,y+26,space,22,STEEL,anchor='rm')
        page.panel(x,y+69,576,576,FIELD)
        page.canvas.paste(Image.fromarray(maps[key]).convert('RGB'),(x+16,y+85))
    page.label(74,1620,'07','Aurora frost')
    page.text(1876,1621,'CRYSTAL ONLY   /   8 FRAMES   /   10 FPS',23,STEEL,anchor='rm')
    # Read the actual flipbook through the UVs of the outward pavilion and point.
    q,_ = geometry(studio.s,(POLE,))
    q = [item for item in q if item[-1]==4]
    import preview_pbr as proof
    view = proof.camera([-.19,.53,1],q,418,224,1.067)
    mask,pixels = proof.raster(q,view,418,224)
    u,v = pixels[:,3:5].astype(int).T
    for i,em in enumerate(maps['emissive_anim'].reshape(8,SIZE,SIZE,3)):
        x = 74+i*227
        page.panel(x,1686,213,170,(7,11,24))
        patch = np.zeros((224,418,3),np.uint8)
        patch[mask] = em[v,u]
        page.canvas.paste(Image.fromarray(patch).resize((209,112),Image.Resampling.LANCZOS),(x+2,1688))
        page.text(x+106,1822,'%.1f s'%(i*.1),22,STEEL,anchor='mm')
    page.text(74,1926,'Peak emission is confined to the pavilion, spire and inner crystal.',29,PAPER,'body')
    page.finish(f"{data['faces']:,} ISLANDS    /    {data['texels']:,} TEXELS",
                f"{data['quiet_pct']:.2f}% QUIET    ·    {data['emission_leaks']} EMISSION LEAKS",
                'pbr_channels_sheet.png')


def sequence(studio):
    """One 16-second demonstration. The closing shot plays the draw in reverse."""
    wh = (800,600)
    bg = np.asarray(backdrop(wh))
    shots = ([(IDLE,f) for f in range(96)] + [(DRAW,f) for f in range(36)]
             + [(TWIRL,f) for f in range(72)] + [(TWIRL,72)]*12
             + [(FLIGHT,f) for f in range(120)] + [(FLIGHT,120)]*12
             + [(DRAW,36-f) for f in range(36)])
    for i,(clip,f) in enumerate(shots):
        # Degrees, screen centre in BB, vertical half-span. Keep the complete
        # pole in view through the draw and roll. Track the wings during flight.
        ax,ay,cx,cy,cz,half = curve(i,
            (0, (10,-14,0,17,4,29)),(53,(18,18,0,17,4,29)),
            (96,(5,1,0,17,4,29)),(108,(2,-6,0,18,3,30)),(129,(5,-9,0,17,2,27)),
            (145,(6,-5,0,20,7,35)),(184,(7,7,0,19,7,35)),
            (204,(10,13,0,14,3,27)),(216,(12,14,-7,13,3,23)),
            (232,(7,4,-16,12,4,16)),(250,(3,-6,-25,12,3,17)),
            (264,(4,-9,-31,17,0,16)),(276,(6,-6,-26,24,0,16)),
            (288,(7,2,-19,18,3,16)),(308,(6,8,-17,10,4,16)),
            (329,(14,6,-10,12,2,15)),(346,(10,4,0,15,1,27)),
            (369,(6,-4,0,18,4,30)),(384,(10,-14,0,17,4,29)))
        verts,uv = studio.pose(ALL,clip,f)
        view = (verts-[cx,cy,cz])@ROT(ax,ay,0).T
        stream = np.ascontiguousarray(np.hstack([view[:,0],view[:,3]-view[:,0],
                                                view[:,1]-view[:,0],uv]),dtype=np.float32)
        studio.mat[:,:,9:] = studio.light[(i*10//FPS)%8]
        rgb = bg.copy()
        studio.proof(stream.ctypes.data,len(stream),studio.mat.ctypes.data,SIZE,
                     wh[0]*2,wh[1]*2,600/half,rgb.ctypes.data)
        studio.cache.clear()
        if i%96==0:
            print('Motion proof',i,'/ 384',flush=True)
        yield Image.fromarray(rgb)


def motion_preview(studio):
    samples = sequence(studio)
    first = next(samples)
    duration = [round((i+1)*1000/FPS)-round(i*1000/FPS) for i in range(384)]
    first.save(OUT/'motion.webp',save_all=True,append_images=samples,
               duration=duration,loop=0,quality=90,method=3)


def manifest(data):
    motion = data['straight_shaft']
    meta = dict(id='33',folder='33_Velkhana_IG',name_en='Wise Fylos / Icescepter',
                name_zh='冰呪龙操虫棍',monster='Velkhana',game='Monster Hunter World: Iceborne',
                weapon_class='Insect Glaive',family='Wave_B_Legends',primary_element='ice',
                kinsect='Frost Butterfly',version='v3',status='w2_ready_for_review',
                w1_blind_audit_score=9.6,blind_audit_score=None,
                source='Source/build_velkhana_ig_v3.py',studio_source='Source/ice_studio.cpp',
                bbmodel=str(MODEL.relative_to(ROOT)),w1_bbmodel=str(W1.relative_to(ROOT)),
                cubes=data['cubes'],bones=data['bones'],meshes=0,roots=list(ALL),wing_pivots=list(WINGS),
                straight_shaft=motion,rigid_straight_pole_verified=True,shaft_bend_deg=motion['max_bend_deg'],
                max_length_change_bb=motion['max_length_change_bb'],max_boundary_error_bb=motion['max_boundary_error_bb'],
                fps=FPS,animations=list(ENDS),animation_end_frames=ENDS,loops=[IDLE],
                animation_markers={TWIRL:{'mark':57},FLIGHT:{'release':8,'orbit_start':32,
                                   'orbit_end':80,'touchdown':111,'closed':117}},
                marker_unit='frames',resolution=dict(width=SIZE,height=SIZE),pixels_per_bb=PPU,
                padding_px=PAD,materials=list(data['materials']),texture_channels=list(ink.CHANNELS),
                textures={c:'Textures/'+c+'.png' for c in ink.CHANNELS},
                packed_texture='Textures/mer.png',transmission='Textures/transmission.png',
                flipbook=dict(path='Textures/emissive_anim.png',frames=8,fps=10,bone='heart_crystal'),
                previews=['Preview/'+name for name in ['pbr_hero.png','showcase_sheet.png','morph_strip.png',
                                                       'pbr_channels_sheet.png','motion.webp']],
                audit='Preview/deai_metrics.json',live_blockbench_validated=False)
    save_json(ROOT/'weapon.json',meta)


def main():
    OUT.mkdir(exist_ok=True)
    TEX.mkdir(exist_ok=True)
    scene,tiles,slots,maps = build()
    summary = verify(scene,tiles,slots,maps)
    print('Verified',summary['faces'],'islands and',summary['straight_shaft']['frames_checked'],
          'frame samples.',flush=True)
    studio = Studio(scene,maps)
    hero(studio,taps=8).save(OUT/'pbr_hero.png')
    print('Studio hero saved.',flush=True)
    showcase(studio)
    motion_sheet(studio)
    channels_sheet(studio,summary)
    print('Review sheets saved.',flush=True)
    motion_preview(studio)
    manifest(summary)
    print('W2 export complete.',flush=True)


if __name__=='__main__':
    main()
