#!/usr/bin/env python3
"""Offline build of the V2 skin, native material, texture audits and studio proofs.

Run from the weapon folder with python3 Source/build_zinogre_hh_v2.py.
The immutable V1 model is the rig source. The V1 builder provides the independent
kinematics tests. All painting and proof lighting is local to this file.
"""
import sys
sys.dont_write_bytecode = True
import os
from pathlib import Path

# The project Mac ships NumPy and Pillow with the system Python. Prefer the
# caller's environment when it has both modules. No installs or cache writes.
try:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont, ImageFilter, PngImagePlugin
except ImportError:
    local = Path('/usr/bin/python3')
    if sys.platform == 'darwin' and local.exists() and Path(sys.executable).resolve() != local.resolve():
        os.execv(str(local), [str(local), '-B', *sys.argv])
    raise

import base64
from copy import deepcopy
from functools import lru_cache
import hashlib
import io
import json
import math

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / '_inputs'
SRC = INPUT / 'v1_Zinogre_HH.bbmodel'
DEST = ROOT / 'Model/Zinogre_HH_V2.bbmodel'
TEX = ROOT / 'Textures'
PRE = ROOT / 'Preview'
sys.path.insert(0, str(INPUT))
import v1_build_zinogre_hh as rig
import deai_mc_tex as audit
import preview_bbmodel_fast as fast
import preview_pbr as studio

LUMA = np.array([.2126, .7152, .0722])
SCALE = 2  # one V1 texel becomes a 2x2 paint cell. Preserve normalized UVs.
SIZE = 256 * SCALE
STRIPS = {'emissive_strip': 32*SCALE, 'emissive_long': 64*SCALE}
SLOTS = ('albedo', *STRIPS, 'mer', 'height', 'normal')
STATIC = (*audit.CHANNELS, 'mer')
PULSE = (1., .89, .61, .26, 0., .13, .46, .79)
# Each pair below is (roughness, metalness), in linear 8-bit units.
# Deliberate hue turns. Chip 8 of gold is a reflected cyan light, not a white glint.
PIGMENTS = {
    'carapace': ('1c3165 1c4984 11688e 0f818e 0e9590 35a99a 72bf9c', (144,39)),
    'gold':     ('512530 7d3721 a95622 cb7929 f29c21 ffc34a ffe08b fff4c9 8ecabe', (75,224)),
    'ivory':    ('84523b a4724e be9267 d4b184 e5c89e f2dfba fdecd1', (218,0)),
    'shock_fur':('535878 687696 859ab1 aabdc7 cfd7cf e9e3cb fff0d6 b3e4eb', (220,0)),
    'rosewood': ('422336 593039 703c38 884939 9d5c3e b27345 c48751', (215,0)),
    'leather':  ('2b2033 3c2938 50303a 633b3e 784a41 8c5c48 a97552', (219,0)),
    'ebony':    ('16182b 201e35 2b2840 37334a 4a4057 665267 8ab5ac', (211,0)),
    'blued_iron':('121527 202539 2b3550 3d5067 5d748d 89a6bc bcd7df', (94,211)),
    'steel':    ('263151 405678 587894 84a2b9 accee0 d2eaf2 f5fbff', (68,230)),
    'electric': ('16379d 1256cd 0b7de5 069df9 10c3ff 3ae0ff 83f6ff c6ffff f3fffe', (91,0)),
}
PAL = {k:rig.palette(v[0]) for k,v in PIGMENTS.items()}
MATTE = {'leather','ebony','carapace','ivory','rosewood','shock_fur'}
# Disjoint branches ensure each of the original 221 cubes has a material.
def material(name,side=None):
    # The two bearing caps share a plane at y = -0.03 in V1. Carry the
    # same leather over both, without moving or hiding either cube.
    if name=='heel_socket' and side=='up': return 'leather'
    if name in ('neck_stock',): return 'rosewood'
    if name in ('nape','heel_strap','collar'): return 'leather'
    if name.startswith(('horn_plate_', 'guard_point', 'guard_hook', 'guard_bevel')): return 'ivory'
    if name.startswith(('fret_', 'tuner_', 'pole_', 'fine_tuner_')): return 'gold'
    if name.endswith(('_ebony','_centreline')) or name=='crown': return 'ebony'
    return {rig.T:'carapace', rig.G:'gold', rig.C:'electric', rig.W:'shock_fur',
            rig.S:'steel', rig.D:'blued_iron'}[rig.paint[name]]


def key(a):
    return audit._rgb_key(a) if a.ndim==3 else a


def quiet(chips, mat):
    # Accents share the value step of a nearby ramp chip, as in deai_mc_tex.
    vals = chips
    if mat=='gold': vals = np.where(chips==8,5,chips)
    if mat=='shock_fur': vals = np.where(chips==7,5,chips)
    modes = np.bincount(vals.ravel()).argmax()
    return abs(vals.astype(int)-modes)<=1


def stamp(dst, x, y, pattern):
    """Signed brush dabs or absolute chips, with transparent dots."""
    for j,row in enumerate(pattern.split()):
        for i,ch in enumerate(row):
            if ch=='.' or not (0<=y+j<len(dst) and 0<=x+i<dst.shape[1]): continue
            p = (y+j,x+i)
            dst[p] = dst[p]+(1 if ch=='+' else -1) if ch in '+-' else int(ch)


def clean(a):
    a=a.copy()
    audit.cluster(a,a)
    return a


def world_face(cube,side,u,v):
    corner = np.array([[1 if i&(1<<j) else -1 for j in range(3)] for i in fast.FACES[side]])
    half = np.subtract(cube['to'],cube['from'])/2
    orient = rig.matrix(*cube['rotation'])
    point = corner[0]+(corner[1]-corner[0])*u[...,None]+(corner[2]-corner[0])*v[...,None]
    coord = point*half @ orient.T + cube['origin']
    normal = orient @ corner.mean(0)
    return (*coord.transpose(2,0,1),normal)


# Scutes, from broad back feathers down to the split guard. The open ends of
# each gesture leave the main tone continuous between plates.
SCUTES = (
    '...++++. .++++... ++...... .......- .....--- ...---..',
    '......++ ...++++. ..++.... ........ ..---... ----....',
    '++....... ++++..... ..+++.... ......... ---...... ..----...',
    '....+++.. ..+++.... ......... .......-- ......--- ...----..',
)
# Hand-placed crests on the broad faces. Local +Y often points towards
# the tail, so the light field below uses world coordinates.
LAYOUT = {
    'dorsal_plate_1':((1,4,1),(4,13,3),(-2,20,0)),
    'dorsal_plate_2':((7,1,3),(1,8,0),(8,12,1)),
    'dorsal_plate_3':((2,3,2),(-1,11,3),(4,19,2),(0,24,1)),
    'dorsal_plate_4':((4,1,0),(0,7,1),(4,17,0),(1,22,3)),
    'throat_guard':((1,2,3),(-1,11,1),(3,17,0)),
    'flank_guard':((3,2,2),(0,8,0),(2,15,3)),
    'bridge_bed':((3,1,3),(14,6,1),(6,9,0),(1,15,2),(11,18,3)),
    'right_bout':((0,3,2),(4,11,3),(-2,17,0)),
    'rising_bout':((10,2,1),(1,10,0),(9,16,3),(4,22,0)),
    'withers':((1,4,1),(5,11,3),(3,18,0)),
    'scythe_bed':((3,2,0),(0,11,1),(4,16,2)),
    'notch_arch':((4,1,3),(1,10,0)),
    'notch_lip':((2,2,0),),
    'left_haunch':((3,1,1),(11,7,0),(1,12,3),(8,17,2)),
    'lower_bout':((3,1,3),(7,9,1),(0,14,0)),
}
# Fur locks are combed from socket to tip. Each row of the small patterns
# is sampled in local space, with distinct free ends and warmer middle tufts.
LOCKS = (
    '66665555 66665554 56555544 55554443 55444433 55443433 54443432 44433322 44333222 33322221 33222111',
    '55566777 55566677 45566655 45556555 44555554 34455444 33454444 33344432 23334432 22333322 12223221',
    '77666655 76666555 55565544 45555544 45555444 44555434 34454333 34444333 23343322 23333222 22232211',
    '55666666 55566665 45556655 44555554 44455544 43445443 43444433 33344323 23333322 22333221 22222111',
)

def sample_art(pattern, w,h):
    rows=pattern.split()
    return rig.motif(rows,w,h).astype(np.int16)


def pigment(cube, side, w,h):
    name=cube['name']
    mat=material(name,side)
    y,x=np.indices((h,w))
    u,v=(x+.5)/w,(y+.5)/h
    X,Y,Z,N=world_face(cube,side,u,v)
    broad=side in ('south','north')
    sidewall=side in ('west','east')
    lit=float(N @ [-.53,.77,.38])
    var=sum((i+1)*ord(c) for i,c in enumerate(name))
    relief=np.zeros((h,w),np.int16)
    def chip(field):
        return np.rint(field).astype(np.int16)
    if mat=='carapace':
        # Emerald along the shoulder, cooler cobalt on the hinges and return.
        level = 3.85+.90*lit+np.clip((Y+8)*.138,-1.4,.75)-.37*(X/6)
        level += .40*np.sin(.68*Y-.48*X+.4) + .24*np.cos(.95*X+.43*Y)
        if broad:
            if side=='south':
                level -= 1.26*((abs(X)<2.62)&(Y< -6)&(Y> -11.2))
                level -= .58*((abs(X)<1.38)&(Y>=-6))
            else:
                level += .75
                level -= .82*((abs(X)<1.48)&(Y>-4.6))
            if name in ('flank_guard','throat_guard','brow','crescent_scale'):
                level += .56
        base=chip(level).clip(1,5)
        marks=np.zeros_like(base)
        if min(w,h)>=6:
            places = LAYOUT.get(name, ((w//3-1,h//3-1,var%4),))
            for i,j,k in places if broad else [(w//2-3,h//3-1,(var+1)%4)]:
                stamp(marks,i,j,SCUTES[k])
        if side=='north': marks=marks[:,::-1]
        relief = 3*marks.clip(-1,1)
        relief += np.where((u<.15)&(v<.72),2,0).astype(np.int16)
        grades=base+marks.clip(-1,1)
        if broad and name in LAYOUT:
            # Dark teal pockets beneath only the lifted tips.
            grades[(marks<0)&(base>=4)]-=1
            grades[(marks>0)&(base<=2)]+=1
        if broad and name in ('withers','flank_guard','throat_guard','brow','cutaway_root','dorsal_plate_3'):
            # A single lit corner on the side closest to the headstock.
            corner=grades if Y[0].mean()>Y[-1].mean() else grades[::-1]
            if N[2]<0: corner=corner[:,::-1]
            stamp(corner,0,0,'66666. 666... 65.... 55....')
    elif mat=='shock_fur':
        tip=name.startswith(('sweep','mantle_sweep','wind','tassel','plume_fold','plume_crown'))
        tuft=int(name[-1]) if name[-1].isdigit() else 2
        if broad or sidewall:
            idx=(tuft+int(tip)+int(sidewall))%4
            if not tip and idx in (1,2) and name.startswith(('ruff','mantle')): idx=3
            grades=sample_art(LOCKS[idx],w,h)
            if side in ('north','east'): grades=grades[:,::-1].copy()
            if tip: grades=np.minimum(grades+1,6)
            if tip and tuft in (2,3,5,6) and broad:
                grades[(v<.19+.09*(u<.55))&(u<.71)]=7
            if lit<-.4: grades[grades<7]-=1
            if name.startswith('forelock'):
                grades[(v<.23)&(u<.63)]=6
            relief = chip(1.9*np.cos(5*(u+.25*v))+.9-2.5*v)
        else:
            grades = chip(3.9+lit+1.15*N[1]+.63*(1-u-v))
            if tip and side=='up': grades[u+.34*v<.77]=7
    elif mat=='ivory':
        # Carved amber sockets and the grain left by one long gouge.
        a=1-u if side=='north' else u
        flute=a+.21*v+.08*np.sin(5*v+.5*(var%5))
        grades=chip(4.8+.76*lit-2.04*v+.76*np.cos(4.4*flute-1.8))
        if broad or sidewall:
            grades[(flute<.33)&(v<.58)]+=1
            grades[(flute>.62)&(flute<.76)&(v>.36)&(v<.84)]-=1
            grades[(v>.78+.12*a)&(a>.34)]-=1
            relief=chip(2*np.cos(6.6*flute-2)-2*(v>.81))
            if min(w,h)>=7:
                stamp(grades,w//3,2+var%3,'..++ .+++ .++.')
                stamp(grades,w//2-1,h-6,'..-- .--. --..')
        if name.startswith('guard_'): grades+=1
    elif mat in ('rosewood','ebony'):
        # Grain is strongest on the exposed cheeks of the carved stock.
        grain=u+.10*np.sin(v*9+1.1)+.05*np.cos(v*19)
        grades=chip((3.24 if mat=='rosewood' else 1.48)+.8*lit+
                    .60*np.cos(7*grain-2)+.37*np.sin(8*v+u))
        relief=chip(1.65*np.cos(8*grain)+.7*np.sin(21*v))
        if h>14 and w>=4:
            for i,j,lines in [(0,3,'..++ .+++ .++ .++'),(w-4,h//4,'..-- .--- .-- .-- --'),
                              (1,h//2,'++ ++ .++ .++ ..++ ..++'),(w-5,h-11,'..++ .++ .++ ++ ++')]:
                stamp(grades,i,j,lines)
            if mat=='rosewood' and sidewall:
                stamp(grades,1,23,'..44. .4433 44223 43223 43334 .3344 .444. ..44.')
            if mat=='ebony' and name=='neck_ebony' and side=='south':
                for j in (5,18,30):
                    stamp(grades,3,j,'.44. 4664 .44.')
    elif mat=='leather':
        grades=chip(2.83+.66*lit+.54*np.cos(5*u-1)+.37*np.sin(v*13+u))
        if name=='nape' and (broad or sidewall):
            for j in (7,23,40,54):
                stamp(grades,0,j,'....11 ..111. 1122.. 344... 44....')
                stamp(relief,0,j,'....-- ..---. --.... .++... ++....')
            if side=='north':
                for j in (3,14,19,30,35,47,51,59):
                    stamp(grades,w-2,j,'6 6')
                    stamp(relief,w-2,j,'2 2')
            relief=relief*2+chip(1.8*np.sin(4*u))
        elif w>=6 and h<=3:
            for i in range(1,w-2,5): stamp(grades,i,0,'66')
    elif mat=='gold':
        edge=name.startswith(('honed_edge','tail_lancet','spear_edge'))
        facet=name.startswith('blade_facet')
        # Cast reflection bands traverse the plate, with one compressed core.
        a=1-u if side=='north' else u
        field=a*.78+v+.05*np.sin(8*a+3*v)
        grades=chip(3.7+1.45*lit+.46*np.sin(6*a+3*v)-1.28*v)
        grades[field>1.38]-=1
        if min(w,h)>=4:
            grades[(field>1.48)&(lit<.5)]=0
            relief=chip(1.7*np.cos(7*a-2)-1.5*v)
            relief[(x==0)&(v<.75)]=4
            relief[(v>.85)&(a>.34)]=-4
            if lit>-.34 or (facet and broad):
                t=.55+.055*(var%6)
                grades[(abs(field-t)<.23)&(v<.8)]=5
                grades[(abs(field-t)<.105)&(v<.76)]=7
                grades[(a<.20)&(v<.37)]=6
            if broad and facet:
                i=int(name[-1])
                grades[a>.70]=np.minimum(grades[a>.70],3)
                if i in (2,4,5):
                    grades[(v>.32)&(v<.53)&(a>.72)]=8
                if i in (1,3,5,6):
                    grades[(v>.12)&(v<.67)&(a>.79)]=2
                if i in (1,3,5): grades[(a<.24)&(v<.48)]=7
            if name=='pickup_rim' and broad:
                grades[y==0]=6
                grades[(x<3)&(y<3)]=7
                grades[(x>=w-4)&(y>=h-2)]=8
        if min(w,h)<4:
            axis=v if h>w else a
            grades=chip(3.8+1.38*lit-1.4*axis+.53*np.sin(axis*8))
            if lit>-.25:
                grades[axis<.25]=6
                if w*h>=10: grades[(axis>.37)&(axis<.54)]=7
            if h>w*4: relief=chip(2-3*u)
        if edge and broad:
            grades=chip(5.6-2.3*a-1.55*v)
            grades[(a<.4)&(v<.78)]=6
            grades[(a<.4)&(v<.42)]=7
            relief=chip(4.5-7*a)
        if name.startswith('fret_') and broad:
            c=2+(int(name[-2:])//3)%5
            grades[:]=4
            grades[:,0:2]=2
            grades[:,c:c+2]=6 if c!=4 else 7
            grades[:,-2:]=5
        if name.startswith(('pole_','tuner_', 'fine_tuner_')) and broad:
            grades[:]=5
            grades[:,0]=7
            if w>=4: grades[:,-1]=3
        if name.endswith(('_fang','_tooth')) and broad:
            grades[:,0 if name.startswith('bass') else -1]=6
            if name.endswith('_fang'):
                grades[1:4,-1 if name.startswith('bass') else 0]=8
    elif mat=='steel':
        grades=chip(3.87+1.55*lit+.84*np.sin(4*u+2*v))
        if side=='down': grades[:]=0
        if name.startswith('wire_'):
            grades[:]=4 if broad else 2
            if side=='south':
                grades[:,0]=6
                grades[(v>.61)&(v<.78)]=5
                grades[(v<.24)&(x>0)]=3
            if side=='west': grades[:]=5
            relief=chip(2-4*u)
        elif lit>.14: grades[u+.63*v<.68]=6
    elif mat=='blued_iron':
        grades=chip(2.18+1.23*lit+.60*np.cos(4*u+3*v)-.8*v)
        if broad and w>=4 and h>=4:
            grades[(v<.21)&(u<.68)]=4
            grades[(u+.84*v<.43)]=5
            grades[(v>.77)&(u>.26)]=0
            relief=chip(2.4-4.6*v)
        if name in ('pickup_recess','bridge_plinth','pole_rail'):
            grades[:]=1
            grades[(u<.16)&(v<.65)]=3
    else:
        grades=chip(2.7+.81*lit-1.2*v)
    if side=='up' and name in ('heel_socket','collar'):
        grades[:]=3
        relief[:]=0
    grades=clean(grades.clip(0,len(PAL[mat])-1))
    # Anchor tiny, heavily foreshortened crops to one coherent midtone.
    if mat=='carapace' and quiet(grades,mat).mean()<.65:
        mid=int(np.median(grades).round())
        grades=clean(grades.clip(mid-1,mid+1))
    if mat in ('shock_fur','gold') and quiet(grades,mat).mean()<.50:
        # Keep the extremal glint and the deep socket. Consolidate nearby
        # semitones before giving up any width from the reflection band.
        for lo,hi in ((3,4),(1,2),(5,4),(6,5),(2,3),(0,1),(5,4),(1,2),(7,6)):
            grades[grades==lo]=hi
            grades=clean(grades)
            if quiet(grades,mat).mean()>=.5: break
    return grades,relief


def energized(name,side,w,h):
    """A single cool-to-hot wave per loop. Quantize the *spatial* clusters first."""
    y,x=np.indices((h,w))
    u,v=(x+.5)/w,(y+.5)/h
    if name.endswith('_inlay'):
        t=v if name.startswith('heel') else 1-v
        field=.63-.47*t-.16*(abs(u-.5)>.31)
    elif name=='electric_pickup':
        field=.66-.27*abs(u*2-1)-.16*abs(v-.5)
    elif name.startswith('sonic_ring_'):
        field=(.24 if '_b_' in name else .48)+.105*(1-v)
    elif name.startswith('lightning_'):
        field=.20+.36*(1-v)
    elif name.startswith('fulgur_wing'):
        field=.21+.18*(1-u)
    elif name.startswith('note_head'):
        field=.72-.28*v+.13*u
    elif name.startswith('note_'):
        field=.36+.21*(1-v)
    else:
        field=.5+.12*(1-v)
    if side not in ('up','south'): field-=.10
    shape=clean(np.rint(11*np.maximum(field,0)).astype(np.int16))
    # A clipped spatial brush tip cannot become a single-pixel flash later.
    def light(q):
        return np.rint(np.stack([np.interp(q,np.linspace(0,1,9),channel)
                                 for channel in PAL['electric'].T],-1)).astype(np.uint8)
    return np.stack([light(.034+shape*.78/11+p*(.31+.012*shape)) for p in PULSE])


def resolve_checks(a, interior=False):
    """Merge channel ties. On a packed page only the outer bleed can change.

    Require no new orphan from the merge, including at a cut edge. Check each
    RGB component as well as the stricter vector equality test for singletons.
    """
    h,w=a.shape[:2]
    for _ in range(12):
        hits=np.argwhere(checker_mask(a))
        if not len(hits): return a
        for y,x in hits:
            best=None
            for i,j in ((y,x),(y+1,x),(y,x+1),(y+1,x+1)):
                # Keep a boundary edit inside this 2x2 collision.
                for ii,jj in ((y+1-(i-y),j),(i,x+1-(j-x))):
                    d=np.abs(a[i,j].astype(int)-a[ii,jj]).sum()
                    if d==0: continue
                    top,left=max(0,i-2),max(0,j-2)
                    crop=a[top:i+3,left:j+3].copy()
                    cy,cx=i-top,j-left
                    crop[cy,cx]=a[ii,jj]
                    if audit.singles(key(crop))[max(0,cy-1):cy+2,max(0,cx-1):cx+2].any(): continue
                    if checker_mask(crop)[max(0,cy-1):cy+1,max(0,cx-1):cx+1].any(): continue
                    candidate=(d,i,j,ii,jj)
                    if best is None or candidate<best: best=candidate
            if best is not None:
                _,i,j,ii,jj=best
                a[i,j]=a[ii,jj]
            elif interior:
                # A cluster of two samples can require a shared new value.
                a[y:y+2,x:x+2]=a[y,x]
                if a.ndim==2: audit.cluster(a,a)
    raise AssertionError(('unmerged channel ties',a.shape,hits[:3]))


def paired_normals(height):
    """+Y Sobel tangent normals, with an exact same-vector neighbor even at bends.

    Only replace whole encoded vectors. Align a clipped tip with the angularly
    closest adjacent patch. A thin alternating saddle gets a paired brush stroke.
    """
    a=audit.normals(height)
    for _ in range(18):
        codes=key(a)
        solo=audit.singles(codes)
        checks=audit.checker(codes)
        if not (solo.any() or checks.any()):
            resolve_checks(a,True)
            if not audit.singles(key(a)).any(): return a
        for y,x in zip(*np.nonzero(checks)):
            a[y,x]=a[y,x+1]
        for y,x in zip(*np.nonzero(solo)):
            opts=audit.neighbors(y,x,*height.shape)
            best=min(opts,key=lambda p:np.square(a[p].astype(float)-a[y,x]).sum())
            a[y,x]=a[best]
    raise AssertionError('normal patch did not converge')


def painted_face(cube,side,w,h,active):
    mat=material(cube['name'],side)
    grades,relief=pigment(cube,side,w,h)
    color=PAL[mat][grades]
    film=None
    if not active: resolve_checks(color,True)
    if active:
        film=energized(cube['name'],side,w,h)
        color=film[0]
    rough,metal=PIGMENTS[mat][1]
    relief=clean(relief.clip(-7,7))
    height=(128+relief).astype(np.uint8)
    normal=paired_normals(height)
    roughness=(rough-relief*(2 if mat=='gold' else 1)).clip(64,234).astype(np.uint8)
    metallic=np.full_like(height,metal)
    emissive=color if active else np.zeros_like(color)
    mer=np.dstack((metallic,np.full_like(height,255*active),roughness))
    albedo=np.dstack((color,np.full_like(height,255)))
    return dict(albedo=albedo,normal=normal,height=height,metallic=metallic,
                roughness=roughness,mer=mer,emissive=emissive),film


def faces(m):
    for cube in m['elements']:
        for side,f in cube['faces'].items():
            yield cube,side,f['texture'],tuple(f['uv'])


def bands(a):
    return [key(a)] if a.ndim==2 else [key(a),*a[:,:,:3].transpose(2,0,1)]


def checker_mask(a):
    return np.logical_or.reduce([audit.checker(b) for b in bands(a)])


def assemble(m):
    fill=dict(albedo=[20,24,42,255], normal=[128,128,255], height=128,
              metallic=0, roughness=208, mer=[0,0,208], emissive=[0,0,0])
    atlas={k:np.broadcast_to(np.array(v,np.uint8),(SIZE,SIZE)+np.shape(v)).copy() for k,v in fill.items()}
    lamps={k:np.full((8,n,n,4),[9,37,121,32],np.uint8) for k,n in STRIPS.items()}
    owners=np.zeros((SIZE,SIZE),bool)
    for cube,side,tex,(x,y,X,Y) in faces(m):
        maps,film=painted_face(cube,side,X-x,Y-y,bool(tex))
        rect=np.s_[y-2:Y+2,x-2:X+2]
        assert not owners[rect].any()
        owners[rect]=True
        for k,a in maps.items():
            atlas[k][rect]=np.pad(a,[(2,2),(2,2)]+[(0,0)]*(a.ndim-2),'edge')
        if tex:
            lamps[SLOTS[tex]][(slice(None),)+rect+(slice(0,3),)] = np.pad(film,((0,0),(2,2),(2,2),(0,0)),'edge')
    for k,a in lamps.items(): atlas[k]=a.reshape(-1,STRIPS[k],4)
    for channel,a in atlas.items():
        if checker_mask(a).any():
            resolve_checks(a)
    return atlas


def skin(original):
    m=deepcopy(original)
    m['name']="Zinogre HH | Despot's Thunderclap | V2"
    m['resolution']=dict(width=SIZE,height=SIZE)
    m['texture_groups'][0]['name']='Thunderclap • verdigris, ivory & royal gold'
    for cube in m['elements']:
        for f in cube['faces'].values(): f['uv']=[u*SCALE for u in f['uv']]
    return m


def encode(a,is_color):
    info=PngImagePlugin.PngInfo()
    if is_color: info.add(b'sRGB',bytes([0]))
    buf=io.BytesIO()
    Image.fromarray(a).save(buf,format='PNG',pnginfo=info)
    return buf.getvalue()


def encoded(m):
    pages=assemble(m)
    files={k:encode(a,k=='albedo' or k.startswith('emissive')) for k,a in pages.items()}
    textures=[]
    for i,k in enumerate(SLOTS):
        tex=deepcopy(m['textures'][i if i<5 else 0])
        h,w=pages[k].shape[:2]
        tex.update(id=str(i),uuid=rig.uid('v2/'+k),name=k+'.png',width=w,height=h,uv_width=w,uv_height=w,
                   source='data:image/png;base64,'+base64.b64encode(files[k]).decode('ascii'))
        if k=='normal': tex['pbr_channel']='normal'
        textures.append(tex)
    m['textures']=textures
    return json.dumps(m,ensure_ascii=False,separators=(',',':')).encode(),files


def export():
    for folder in (TEX,DEST.parent,PRE): folder.mkdir(exist_ok=True)
    original=json.loads(SRC.read_bytes())
    m=skin(original)
    model,files=encoded(m)
    DEST.write_bytes(model)
    for k,data in files.items(): (TEX/(k+'.png')).write_bytes(data)
    return original,json.loads(DEST.read_bytes()),files


def load_channels(m):
    channels={}
    for k,t in zip(SLOTS,m['textures']):
        payload=base64.b64decode(t['source'].split(',')[1])
        channels[k]=np.asarray(Image.open(io.BytesIO(payload)))
    mer=channels['mer']
    channels['metallic']=mer[:,:,0]
    channels['roughness']=mer[:,:,2]
    channels['emissive']=np.where(mer[:,:,1:2]>0,channels['albedo'][:,:,:3],0).astype(np.uint8)
    return channels


def lit_frame(m,frame):
    # UV islands on the two animated textures occupy the corresponding
    # locations of the static atlas. Sample RGB, with BB alpha reserved for glow.
    maps=load_channels(m)
    col=maps['albedo'].copy()
    for c,s,t,(x,y,r,b) in faces(m):
        if t:
            strip=maps[SLOTS[t]]
            j=frame*strip.shape[1]
            col[y:b,x:r,:3]=strip[y+j:b+j,x:r,:3]
    maps.update(albedo=col,emissive=np.where(maps['mer'][:,:,1:2]>0,col[:,:,:3],0))
    return maps


def pose(scene,clip,f):
    # Use the clean hold between releasing the hinge and the first string attack.
    return scene.collect_quads(clip,f/24)[0]


def camera(q,dir,w,h,roll=0.,margin=1.1):
    gaze=studio.unit(np.array(dir,float))
    right=studio.unit(np.cross([0,1,0],gaze))
    basis=np.array([right,np.cross(right,gaze),gaze]).T @ rig.matrix(0,0,roll)
    p=np.vstack([e[0] for e in q])@basis
    span=np.ptp(p[:,:2],axis=0)
    center=(p.min(0)+p.max(0))*.5
    mult=min(w/span[0],h/span[1])/margin
    scale=np.array([mult,mult,1.])
    return basis*scale, [w/2,h/2,0]-center*scale


def matte(maps,hit,cam):
    x,y=hit[:,3:5].astype(int).T
    col=maps['albedo'][y,x,:3]
    glow=maps['emissive'][y,x].any(-1)
    basis=studio.unit(cam[0].T)
    weight=.745+.26*(hit[:,-3:]@studio.unit(np.array([-.38,-.82,.51])@basis))
    weight[glow]=1
    return np.clip(col*weight[:,None],0,255).astype(np.uint8)


def srgb(c):
    return np.where(c<=.0031308,12.92*c,1.055*c**(1/2.4)-.055)


def linear(c):
    return np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)


def environment(q,cam):
    """Shadow-map the real geometry from studio key, rim and broad fill samples."""
    basis=studio.unit(cam[0].T)
    lights=[]
    for axis,power in [((-.56,-.78,.96),(1.21,1.04,.83)),
                       ((.89,-.43,-.38),(.64,1.14,1.48)),
                       ((-.87,.26,-.34),(.23,.52,.91)),
                       ((.45,.7,.81),(.22,.23,.35))]:
        d=studio.unit(np.array(axis)@basis)
        size=1536
        light_cam=camera(q,d,size,size,margin=1.09)
        z=studio.raster(q,light_cam,size,size,True)
        lights.append((d.astype(np.float32),np.array(power,np.float32),light_cam,z))
    return basis.astype(np.float32),lights


def studio_light(hit,maps,lighting,lamp):
    basis,lights=lighting
    view=basis[2]
    p=hit[:,:3]
    x,y=hit[:,3:5].astype(int).T
    frame=hit[:,5:].reshape(-1,3,3)
    geom=frame[:,2]
    def sample(k):
        return maps[k][y,x].astype(np.float32)/255
    n=studio.unit(np.einsum('ni,nij->nj',sample('normal')*2-1,frame))
    base=linear(sample('albedo')[:,:3])
    emissive=linear(sample('emissive'))
    rough=sample('roughness')[:,None]
    metal=sample('metallic')[:,None]
    f0=.04*(1-metal)+metal*base
    nv=studio.dot(n,view).clip(.025)
    k=(rough+1)**2/8
    alpha2=rough**4
    diffuse=base*(1-metal)

    def ggx(light):
        half=studio.unit(light+view)
        nl=studio.dot(n,light)
        fresnel=f0+(1-f0)*(1-studio.dot(half,view))**5
        d=alpha2/(studio.dot(n,half)**2*(alpha2-1)+1)**2
        vis=1/(4*(nv*(1-k)+k)*(nl*(1-k)+k))
        return nl*(diffuse*(1-fresnel) + np.minimum(fresnel*d*vis,1.8))

    direct=np.zeros_like(base)
    occ=np.zeros_like(nv)
    for direction,strength,(matrix,offset),depth in lights:
        # Small receiver bias relative to the normal, with bilinear comparison.
        pos=(p+.042*geom)@matrix+offset
        xy=pos[:,:2]-.5
        i,j=xy.astype(int).T
        u,v=xy.T-[i,j]
        shadow=np.zeros(len(p),np.float32)
        for di,wx in enumerate((1-u,u)):
            for dj,wy in enumerate((1-v,v)):
                shadow+=wx*wy*(pos[:,2]>=depth[j+dj,i+di]-.026)
        occ+=shadow[:,None]*.25
        direct+=ggx(direction)*strength*shadow[:,None]
    # Broad reflection cards leave the painted gold visible between tight glints.
    reflected=2*nv*n-view
    rx,ry,rz=(reflected@basis.T).T
    lobe=np.exp(-((rx-.47)/(.22+rough[:,0]*.3))**2-((ry+.31)/.67)**2)
    softbox=np.exp(-((rx+.36)/.49)**2-((ry-.15)/.83)**2)
    sky=.5-.5*(n@basis[1])[:,None]
    indirect=(.35+.18*sky+.13*occ)*np.array([.78,.91,1.11])
    indirect*=.63+.39*occ
    reflections=(.54+.42*sky+.2*occ+.49*lobe[:,None]+.57*softbox[:,None])
    light=.62*diffuse*indirect+metal*base*reflections*(.54+.35*occ)+.54*direct
    light+=(1-nv)**4*(1-rough)*(.16+.4*metal)*[.36,.76,1.]
    delta=lamp-p
    radiance=10/(5+(delta*delta).sum(1,keepdims=True))
    light+=radiance*(.045*base+np.minimum(ggx(studio.unit(delta)),.52))*[.03,.7,1.]
    mask=emissive.any(axis=1)
    light[mask]=emissive[mask]*1.12
    return light


def hero(scene,f=24.75,direction=(.132,.155,1),roll=-27,W=1240,H=1664):
    w,h=3*W//2,3*H//2
    q=pose(scene,rig.SHRED,f)
    cam=camera(q,direction,w,h,roll=roll,margin=1.105)
    maps=lit_frame(scene.bb,int(f*10/24)%8)
    mask,hits=studio.raster(q,cam,w,h)
    lighting=environment(q,cam)
    y,x=np.ogrid[:h,:w]
    u,v=x.astype(np.float32)/w,y.astype(np.float32)/h
    lit=np.exp(-((u-.38)/.55)**2-((v-.54)/.48)**2)
    upper=np.exp(-((u-.72)/.34)**2-((v-.21)/.22)**2)
    bg=np.array([6,10,24],np.float32)+lit[...,None]*np.array([17,34,39],np.float32)
    bg+=upper[...,None]*np.array([15,14,24],np.float32)
    rgb=linear(bg/255)
    idx=np.nonzero(mask)
    for i in range(0,len(hits),100000):
        block=slice(i,i+100000)
        rgb[idx[0][block],idx[1][block]]=studio_light(hits[block],maps,lighting,np.array([0,-7.32,4.4],np.float32))
    x,y=hits[:,3:5].astype(int).T
    glow=np.zeros(mask.shape,np.uint8)
    glow[mask]=maps['emissive'][y,x,1]
    for radius,gain,tint in [(6,.25,[.015,.67,1]),(22,.17,[.01,.51,1]),(74,.14,[.025,.34,1])]:
        layer=np.asarray(Image.fromarray(glow).filter(ImageFilter.GaussianBlur(radius)),np.float32)
        rgb+=layer[...,None]*(gain/255)*np.array(tint,np.float32)
    peak=np.maximum(rgb-.72,0)
    mapped=np.minimum(.72,rgb)+.28*peak/(peak+.28)
    img=Image.fromarray(np.rint(255*srgb(mapped)).astype(np.uint8))
    return img.resize((W,H),Image.Resampling.LANCZOS)


def digest(v):
    raw=v if isinstance(v,bytes) else json.dumps(v,sort_keys=True,separators=(',',':')).encode()
    return hashlib.sha256(raw).hexdigest()


def parity(original,m):
    # Reverse exactly the change of UV units and compare every key, even metadata
    # like autouv, Euler order, note scale and animation interpolation.
    normalized=deepcopy(m['elements'])
    for c in normalized:
        for f in c['faces'].values():
            assert all(i%SCALE==0 for i in f['uv'])
            f['uv']=[i//SCALE for i in f['uv']]
    sections=dict(elements=normalized,groups=m['groups'],outliner=m['outliner'],animations=m['animations'])
    assert all(original[k]==v for k,v in sections.items())
    assert all(original[k]==m[k] for k in ('meta','model_identifier'))
    assert len(normalized)==221 and all(c['type']=='cube' for c in normalized)
    return dict(identical_after_uv_unit_conversion=True,normalized_uv_scale=SCALE,
                section_sha256={k:digest(v) for k,v in sections.items()},
                clip_keyframes={a['name']:sum(len(b['keyframes']) for b in a['animators'].values())
                                 for a in m['animations']})


def span(values):
    return [int(np.min(values)),int(np.max(values))]


def channel_audit(a,rects,animated):
    """The face counts are computed *before* including even one gutter sample."""
    frames=np.split(a,8 if animated else 1)
    stats=[]
    for frame in frames:
        checks=solos=samples=0
        for x,y,r,b in rects:
            tile=frame[y:b,x:r]
            assert tile.shape[:2]==(b-y,r-x)
            keys=key(tile)
            samples+=keys.size
            checks+=int(audit.checker(keys).sum())
            solos+=int(audit.singles(keys).sum())
        stats.append(dict(texels=samples,checkers=checks,orphans=solos))
    return dict(faces=len(rects),frames=len(frames),face_frames=len(rects)*len(frames),
                checkerboards=sum(v['checkers'] for v in stats),
                orphans=sum(v['orphans'] for v in stats),
                atlas_checkerboards=int(audit.checker(key(a)).sum()),
                any_component_checkerboards=int(checker_mask(a).sum()),
                atlas_orphans=int(audit.singles(key(a)).sum()),per_frame=stats)


def metrics(m,maps,v2):
    page=np.zeros(maps['height'].shape,np.uint8)
    bleed=np.zeros_like(page)
    rects=[[],[],[]]
    owners={}
    mats={}
    white=dark=0
    for cube,side,idx,rect in faces(m):
        x,y,X,Y=rect
        f=cube['faces'][side]
        t=m['textures'][idx]
        assert not f.get('rotation') and idx in (0,1,2)
        assert 0<=x<X<=t['uv_width'] and 0<=y<Y<=t['uv_height']
        assert (X-x)*(Y-y)>0
        rects[idx].append(rect)
        page[y:Y,x:X]+=1
        pad=SCALE if v2 else 1
        bleed[y-pad:Y+pad,x-pad:X+pad]+=1
        name=cube['name']
        mat=material(name,side) if v2 else {rig.G:'gold',rig.T:'carapace',rig.W:'shock_fur',rig.S:'steel',
                                      rig.D:'dark',rig.C:'electric'}[rig.paint[name]]
        owners.setdefault(mat,set()).add(name)
        rgb=maps['albedo'][y:Y,x:X,:3]
        h=maps['height'][y:Y,x:X]
        if v2:
            assert min(h.shape)>=2
            assert np.array_equal(paired_normals(h),maps['normal'][y:Y,x:X]),(name,side)
            assert (maps['mer'][y:Y,x:X,1]==(255 if idx else 0)).all()
            if idx:
                anim=maps[SLOTS[idx]].reshape(8,t['uv_width'],t['uv_width'],4)[:,y:Y,x:X,:3]
                assert np.array_equal(rgb,anim[0])
                brightness=anim@LUMA
                assert np.all(np.ptp(brightness,axis=0)>0)
                assert np.diff(brightness[:5],axis=0).max()<=.1
                assert np.diff(brightness[4:],axis=0).min()>=-.1
            # Validate that an exact full inner bleed still surrounds each
            # unpadded face, including at every animation frame.
            for k,a in maps.items():
                if k in STRIPS and k!=SLOTS[idx]: continue
                frames=a.reshape((-1,a.shape[1],a.shape[1])+a.shape[2:])
                crop=frames[:,y:Y,x:X]
                assert np.array_equal(frames[:,y-1:Y+1,x-1:X+1],
                       np.pad(crop,[(0,0),(1,1),(1,1)]+[(0,0)]*(a.ndim-2),'edge')),(name,side,k)
        if mat in MATTE:
            black,bright=audit._edge_test(rgb)
            dark+=black
            white+=bright
        entry=mats.setdefault(mat,dict(faces=0,texels=0,light=[],roughness=[],metallic=[],height=[],
                                       quiet=0,min_quiet=1.,modal=0))
        entry['faces']+=1
        entry['texels']+=h.size
        entry['light'].append((rgb@LUMA).ravel())
        for k in ('roughness','metallic','height'):
            entry[k].append(maps[k][y:Y,x:X].ravel())
        if mat!='electric':
            palette=PAL[mat] if v2 else rig.RAMPS[rig.paint[name]]
            match=(rgb[:,:,None,:]==palette).all(-1)
            assert match.any(-1).all()
            chips=match.argmax(-1)
            quiet_px=quiet(chips,mat) if v2 else abs(chips-np.bincount(chips.ravel()).argmax())<=1
            entry['quiet']+=int(quiet_px.sum())
            entry['modal']+=int(np.bincount(chips.ravel()).max())
            entry['min_quiet']=min(entry['min_quiet'],float(quiet_px.mean()))
    assert page.max()==bleed.max()==1
    for mat,entry in mats.items():
        light=np.concatenate(entry.pop('light'))
        entry['delta_L_pct']=round(float(np.ptp(light))/2.55,3)
        entry['cubes']=len(owners[mat])
        for k in ('roughness','metallic','height'):
            a=np.concatenate(entry[k])
            entry[k]=span(a)
            if k!='height': entry[k+'_mean']=round(float(a.mean())/255,5)
        calm,low,modal=entry.pop('quiet'),entry.pop('min_quiet'),entry.pop('modal')
        if mat!='electric':
            entry.update(quiet_pct=round(100*calm/len(light),3),min_face_quiet_pct=round(100*low,3),
                         modal_chip_pct=round(100*modal/len(light),3))
    all_faces=sum(rects,[])
    channels={k:channel_audit(a,rects[SLOTS.index(k)] if k in STRIPS else all_faces,k in STRIPS)
              for k,a in maps.items()}
    def total(field): return sum(c[field] for c in channels.values())
    n=maps.get('normal')
    result=dict(faces=len(all_faces),faces_by_texture=list(map(len,rects)),atlas=list(page.shape),
                used_texels=int(page.sum()),positive_determinants=len(all_faces),
                min_uv_det=min((r-x)*(b-y) for x,y,r,b in all_faces),uv_overlaps=int((page>1).sum()),
                padded_uv_overlaps=int((bleed>1).sum()),reserved_bleed_px=pad,
                opaque_albedo=bool((maps['albedo'][:,:,3]==255).all()),
                height=span(maps['height']),materials=mats,channels=channels,
                normal_min_blue=int(n[:,:,2].min()) if n is not None else None,
                normal_max_length_error=round(float(abs(np.linalg.norm(n/127.5-1,axis=2)-1).max()),7) if n is not None else None,
                checkers=total('checkerboards'),orphans=total('orphans'),unpad_face_samples=total('face_frames'),
                unpadded_face_interior_orphans=total('orphans'),atlas_orphans=total('atlas_orphans'),
                atlas_checkers=total('atlas_checkerboards'),component_checkers=total('any_component_checkerboards'),
                dark_frames=dark,white_rims=white)
    if v2:
        assert result['normal_min_blue']>=248 and result['normal_max_length_error']<=.007
        assert 120<=result['height'][0]<=result['height'][1]<=136
        assert result['opaque_albedo'] and result['positive_determinants']==1326
        assert not any(result[k] for k in ('orphans','checkers','atlas_orphans','atlas_checkers',
                                           'component_checkers','dark_frames','white_rims'))
        assert mats['gold']['delta_L_pct']>=70
        assert mats['carapace']['min_face_quiet_pct']>=65
        assert all(v.get('min_face_quiet_pct',100)>=50 for v in mats.values())
        for mat in ('ivory','shock_fur','leather','rosewood'):
            assert mats[mat]['metallic']==[0,0] and 204<=mats[mat]['roughness'][0]<=mats[mat]['roughness'][1]<=240
        assert 64<=mats['gold']['roughness'][0]<=mats['gold']['roughness'][1]<=84
        assert mats['gold']['metallic']==[224,224] and mats['steel']['metallic']==[230,230]
    return result


def verify_maps(m,files):
    assert len(m['textures'])==len(SLOTS)
    group,=m['texture_groups']
    assert group['is_material']
    data={}
    for k,payload in files.items():
        disk=(TEX/(k+'.png')).read_bytes()
        assert payload==disk
        data[k]=np.asarray(Image.open(io.BytesIO(disk)))
    for i,(tex,k) in enumerate(zip(m['textures'],SLOTS)):
        assert tex['name']==k+'.png' and tex['id']==str(i) and tex['internal']
        assert base64.b64decode(tex['source'].split(',')[1])==files[k]
        assert data[k].shape[:2]==(tex['height'],tex['width'])
        assert tex['uv_width']==tex['uv_height']==tex['width']
        if k in STRIPS:
            assert tex['render_mode']=='emissive' and tex['frame_order_type']=='loop'
            assert tex['fps']==10 and tex['frame_time']==2 and tex['height']==8*STRIPS[k]
            assert (data[k][:,:,3]==32).all()
            assert len({v.tobytes() for v in np.split(data[k],8)})==8
            assert 'group' not in tex
        else:
            assert tex['group']==group['uuid'] and tex['pbr_channel']==('color' if k=='albedo' else k)
            assert tex['height']==tex['width']==SIZE
    # The two overlapping caps must give the same sample for every map,
    # regardless of depth tie ordering or the local UV on the other surface.
    caps=[r for c,s,t,r in faces(m) if c['name'] in ('collar','heel_socket') and s=='up']
    assert len(caps)==2
    for k in STATIC:
        attr=data[k]
        ref=attr[caps[0][1],caps[0][0]]
        assert all((attr[y:b,x:r]==ref).all() for x,y,r,b in caps)
    assert np.array_equal(data['mer'][:,:,0],data['metallic'])
    assert np.array_equal(data['mer'][:,:,2],data['roughness'])
    assert np.array_equal(data['emissive'],np.where(data['mer'][:,:,1:2]>0,data['albedo'][:,:,:3],0))
    return metrics(m,data,True)


def verify(original,m,files):
    same=parity(original,m)
    before=metrics(original,load_channels(original),False)
    # Use the actual V1 proof, including continuous hinge interval bounds, the
    # quarter-frame FX checks and six joins. Only replace its V1-specific ink
    # hash/atlas decoder with the V2 re-read and strict multi-channel checks.
    old=rig.inspect_maps
    try:
        rig.inspect_maps=verify_maps
        proof=rig.verify(m,files)
    finally:
        rig.inspect_maps=old
    after=proof.pop('atlas')
    proof.update(stage='V2',model=DEST.name)
    joins=proof['joins'].values()
    proof['boundary_errors']=sum(v['max_channel_error']>0 or v['max_corner_error_bb']>0 for v in joins)
    proof['sat_penetrations']=sum(v['intersections'] for v in proof['validation']['clips'].values())
    assert proof['boundary_errors']==proof['sat_penetrations']==proof['vfx']['inward_visible_intervals']==0
    # Independent in-memory build from the original bytes, including all PNG encoders.
    replay,pages=encoded(skin(json.loads(SRC.read_bytes())))
    assert replay==DEST.read_bytes() and files==pages
    after['coplanar_cap_channels_equal']=list(STATIC)
    after['emission_animation']=dict(frames=8,fps=10,period_ms=800,animated_faces=220,
                                     frame_sizes=dict(STRIPS),render_mode='emissive')
    return dict(method=dict(orphans='Exact equal four-neighbor inside each UV cut, edges included. A 1x1 V1 plane has no testable neighbor.',
                            checkers='Exact AB/BA on vector texels and per-component full-page check with frame seams.',
                            contrast='Full used Rec.709 encoded luma span, per original or repainted material.',
                            quiet='Face mode +/- one ramp step. Gold bounce and cold fur tips use step 5. Excludes emission.',
                            v1_maps='Embedded images plus MER.R, MER.B and RGB color masked by MER.G, no inferred normal.',
                            flipbooks='Each assigned face in each of 8 frames. RGB drives light. Alpha 32 is the BB emissive control.',
                            normal='Face-local +Y Sobel, unit vectors joined to nearest angular neighbor at isolated corners.'),
                V1=before,V2=after,parity=same,geometry=proof,deterministic_rebuild=True,
                sha256={str(p.relative_to(ROOT)):digest(p.read_bytes()) for p in
                        [SRC,DEST,*[TEX/(k+'.png') for k in sorted(files)]]})


# Proof layouts. Each pair uses one camera matrix for both versions.
INK='#101723'
PANEL=(36,41,52)
TYPE='#f5f0de'
ICE='#6de7e9'
AMBER='#f6c169'
SILVER='#a6b8c9'


@lru_cache(None)
def font(size,style):
    family,index={'title':('Avenir Next.ttc',0),'body':('Avenir Next.ttc',5),
                  'mono':('Menlo.ttc',0),'bold':('Menlo.ttc',1)}[style]
    for path,ix in [(Path('/System/Library/Fonts')/family,index),
                    (Path('/usr/share/fonts/truetype/dejavu')/
                     ('DejaVuSans-Bold.ttf' if style in ('title','bold') else 'DejaVuSans.ttf'),0)]:
        if path.exists(): return ImageFont.truetype(str(path),size,index=ix)
    return ImageFont.load_default(size=size)


def label(image,x,y,words,size,style='body',color=TYPE,align='lm'):
    ImageDraw.Draw(image).text((x,y),words,fill=color,font=font(size,style),anchor=align)


def header(im,heading,tag):
    d=ImageDraw.Draw(im)
    d.rectangle((48,38,56,114),fill=AMBER)
    label(im,82,51,'05   /   Z I N O G R E     +     H U N T I N G   H O R N',18,'bold',AMBER)
    label(im,80,94,heading,43,'title')
    label(im,im.width-48,85,tag,21,'mono',ICE,'rm')
    d.line((48,145,im.width-48,145),fill='#445064',width=2)


def compare(v1,v2):
    W,H=424,810
    im=Image.new('RGB',(96+4*W+3*16,1926),INK)
    header(im,'Despot’s Thunderclap','V1 BEFORE    /    V2 AFTER')
    setups=[('Rear reference',rig.TUNE,18,[-.95,.85,-1],1024/735*H/1024),
            ('Combat ready',rig.TUNE,18,[.32,.17,1],1.095),
            ('Performing',rig.SHRED,24,[-.08,.13,1],1.075),
            ('Sheathed   −175°',rig.IDLE,0,[1,.27,-.63],1.13)]
    for col,(caption,clip,f,axis,margin) in enumerate(setups):
        x0=48+col*(W+16)
        label(im,x0+W//2,184,caption,25,'title',TYPE,'mm')
        for row,scene in enumerate((v1,v2)):
            y0=218+row*(H+16)
            q=pose(scene,clip,f)
            if row==0:
                cam=camera(q,axis,W*2,H*2,margin=margin)
                geometry=np.asarray([v for v,uv,tex in q])
            else:
                assert np.array_equal(geometry,np.asarray([v for v,uv,tex in q]))
            if col==0 and row==0:
                # The original live capture, with only excess background cropped.
                panel=Image.open(INPUT/'before_v1_bb.png').convert('RGB').crop(
                    ((1024-W)//2,(1024-H)//2,(1024+W)//2,(1024+H)//2))
            else:
                mask,hit=studio.raster(q,cam,2*W,2*H)
                panel=np.full((2*H,2*W,3),PANEL,np.uint8)
                panel[mask]=matte(lit_frame(scene.bb,int(10*f/24)%8),hit,cam)
                assert not (mask[0].any() or mask[-1].any() or mask[:,0].any() or mask[:,-1].any())
                panel=Image.fromarray(panel).resize((W,H),Image.Resampling.LANCZOS)
            im.paste(panel,(x0,y0))
            label(im,x0+16,y0+25,'V2' if row else 'V1',21,'bold',ICE if row else SILVER)
    label(im,48,1892,'Rear   /   V1 live Blockbench 5.2.4 capture    ·    V2 approximate camera match',18,'body',SILVER)
    label(im,im.width-48,1892,'Combat, performance and fold   /   matched software views, 24 fps',18,'body',SILVER,'rm')
    return im


def project(values,mask,bg=(23,31,45)):
    a=np.full((*mask.shape,3),bg,np.uint8)
    a[mask]=values if values.ndim==2 else values[:,None]
    return Image.fromarray(a)


def channel_sheet(scene):
    w,h=610,614
    im=Image.new('RGB',(96+3*w+2*18,1790),INK)
    header(im,'Surface channels','V2    /    512 × 512    /    MER')
    maps=lit_frame(scene.bb,0)
    q=pose(scene,rig.SHRED,0)
    ww,hh=287,522
    cam=camera(q,[.11,.10,1],ww*2,hh*2,margin=1.045)
    mask,hit=studio.raster(q,cam,2*ww,2*hh)
    x,y=hit[:,3:5].astype(int).T
    captions=[
        ('albedo','Albedo','sRGB  /  solid alpha 255','Unlit base color'),
        ('normal','Normal','+Y  /  tangent space','XY deviations ×4 in view'),
        ('height','Height','Linear  /  neutral 128','Height offset ×18 in view'),
        ('roughness','Roughness','Linear  /  MER blue','White is rough'),
        ('metallic','Metallic','Linear  /  MER red','White is metallic'),
        ('emissive','Emissive','sRGB  /  MER green mask','Pulse frame 01'),
    ]
    for i,(k,caption,what,desc) in enumerate(captions):
        left=48+(w+18)*(i%3)
        top=175+(h+18)*(i//3)
        tile=Image.new('RGB',(w,h),(23,31,45))
        values=maps[k][y,x].copy()
        if k=='albedo': values=values[:,:3]
        if k=='normal': values[:,:2]=np.clip((values[:,:2].astype(int)-128)*4+128,0,255)
        if k=='height': values=np.clip((values.astype(int)-128)*18+128,0,255)
        shot=project(values,mask).resize((ww,hh),Image.Resampling.LANCZOS)
        tile.paste(shot,(10,75))
        label(tile,24,38,'0'+str(i+1),21,'bold',AMBER)
        label(tile,79,38,caption,31,'title')
        label(tile,w-24,40,'UV',17,'mono',SILVER,'rm')
        ImageDraw.Draw(tile).line((24,66,w-24,66),fill='#354458')
        p=Image.fromarray(maps[k]).convert('RGB')
        tile.paste(p.resize((288,288),Image.Resampling.NEAREST),(w-312,137))
        label(tile,w-312,108,'RAW ATLAS',16,'bold',ICE)
        label(tile,w-312,468,what,19,'body')
        label(tile,w-312,504,desc,18,'body',SILVER)
        im.paste(tile,(left,top))
    # Use the real note-head, stem and flag quads as a fixed test object.
    # Expose every strip frame without geometry motion or glow postprocessing.
    lookup={tuple(f['uv']) for c in scene.bb['elements'] if c['name'].startswith('note_')
            and c['name'].endswith('_1') for f in c['faces'].values()}
    note=[item for item in q if tuple([*item[1][0],*item[1][2]]) in lookup]
    assert len(note)==18
    cam=camera(note,[.34,.13,1],201,173,margin=1.12)
    mask,hit=studio.raster(note,cam,201,173)
    x,y=hit[:,3:5].astype(int).T
    label(im,48,1478,'Electric pulse',30,'title')
    label(im,im.width-48,1478,'8 FRAMES    /    10 FPS    /    FIXED NOTE POSE',18,'mono',ICE,'rm')
    for j in range(8):
        left=48+int((im.width-96+12)*j/8)
        card=Image.new('RGB',(220,229),(23,31,45))
        card.paste(project(lit_frame(scene.bb,j)['emissive'][y,x],mask),(9,7))
        label(card,110,200,f'{j*100:03d} ms',17,'mono',SILVER,'mm')
        im.paste(card,(left,1518))
    return im


def main():
    if not __debug__: raise RuntimeError('Run without -O to enable all geometry and texture assertions')
    report=verify(*export())
    a=fast.BBScene(SRC)
    b=fast.BBScene(DEST)
    for name,render in (('before_vs_after',lambda:compare(a,b)),
                        ('pbr_hero',lambda:hero(b)),
                        ('pbr_channels_sheet',lambda:channel_sheet(b))):
        path=PRE/(name+'.png')
        image=render()
        data=encode(np.asarray(image),True)
        path.write_bytes(data)
        assert np.array_equal(np.asarray(Image.open(path)),np.asarray(image))
        report['sha256'][str(path.relative_to(ROOT))]=digest(data)
    (PRE/'deai_metrics.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print('Wrote',DEST.relative_to(ROOT),digest(DEST.read_bytes()))
    print('Geometry, groups, normalized UV, all 24 fps tracks and deterministic rebuild verified.')
    for v in ('V1','V2'):
        r=report[v]
        print(v,'orphans',r['orphans'],'checkers',r['checkers'],'height',r['height'],
              'gold ΔL %',r['materials']['gold']['delta_L_pct'],
              'min. carapace quiet %',r['materials']['carapace']['min_face_quiet_pct'])


if __name__=='__main__':
    main()
