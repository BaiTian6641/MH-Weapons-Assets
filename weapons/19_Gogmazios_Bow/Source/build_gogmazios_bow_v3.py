#!/usr/bin/env python3
"""Calamitous Angel • Blockbench Free W2
/usr/bin/python3 -B Source/build_gogmazios_bow_v3.py
--asset-only to build and audit, --preview to light the saved model.
"""
import base64
import json
import math as m
from pathlib import Path
import sys
import uuid
from collections import Counter, defaultdict

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode=True
sys.path.insert(0,str(ROOT/'_inputs'))
import preview_bbmodel_fast as bb
import preview_pbr as pbr
import deai_mc_tex as tex
import build_gogmazios_bow_w1 as clay
from build_gogmazios_bow_w1 import (X,Y,Z,V,euler,eye,hook_position,NOCK,HIP,
                                    SIDES,IDLE,DRAW,CARRY,LEAN)
MODEL=ROOT/'Model/Gogmazios_Bow.bbmodel'
TEX=ROOT/'Textures'
OUT=ROOT/'Preview'
REPORT=OUT/'deai_metrics.json'
UNFOLD,SHOT,AIM='unfold_and_nock','full_draw_and_release','full_draw_charge_loop'
HEAT='needle_heat'
P,R,S='position','rotation','scale'
ZERO=V(0,0,0)
ONE=V(1,1,1)
FPS=24
CLIPS={CARRY:72,UNFOLD:84,IDLE:72,SHOT:132,AIM:96}
PEAK=72
N=768
uid=lambda name:str(uuid.uuid5(uuid.NAMESPACE_URL,'Tass/Gogmazios/Bow/W2/'+name))
def walk(tree):
    for n in tree:
        if isinstance(n,dict):
            yield n
            yield from walk(n['children'])


def owners_of(model):
    g={g['uuid']:g['name'] for g in model['groups']}
    return {k:g[n['uuid']] for n in walk(model['outliner'])
            for k in n['children'] if isinstance(k,str)}


# --- Animation. All dimensions and W1 hinge pivots are in model coordinates. ---
def ease(t,a,b):
    u=max(0.,min(1.,(t-a)/(b-a)))
    return u*u*(3-2*u)


def stops(t,*pairs):
    v=pairs[0][1]
    for (l,a),(r,b) in zip(pairs,pairs[1:]):
        if t<=r:
            return a+(b-a)*ease(t,l,r)
        v=b
    return v


def thermal(clip,f):
    # Red starts only in the last loaded portion. Green follows it and
    # the white core is the first to die after the string is loosed.
    if clip==AIM:
        return ONE
    if clip!=SHOT:
        return ZERO
    return V(ease(f,48,63)*(1-ease(f,76,88)),
             ease(f,55,67)*(1-ease(f,75,84)),
             ease(f,62,71)*(1-ease(f,75,81)))


def fit_hinge(s,nock,bend):
    # Solve the two slightly unequal free lengths independently.
    length=np.linalg.norm(NOCK-eye(s))
    if np.array_equal(nock,NOCK) and bend==0:
        return 0.
    a,b=-2.,27.
    for _ in range(43):
        angle=(a+b)/2
        if np.linalg.norm(nock-hook_position(s,angle,bend,ZERO))>length:
            a=angle
        else:
            b=angle
    return (a+b)/2


def fit_string(s,hook,target):
    ray=s*(hook-target)
    size=np.linalg.norm(ray)
    rot=np.degrees([m.asin(ray[2]/size),0.,m.atan2(-ray[0],ray[1])])
    return {P:hook-eye(s),R:rot,S:V(1,size/np.linalg.norm(NOCK-eye(s)),1)}


def nocking(f):
    """Local 32-frame reload. The sight lid opens for side entry, then latches."""
    gate=stops(f,(0,0),(8,-84),(15,-84),(22,-67),(27,3),(30,0))
    if f<4:
        return V(-45,-18,7),V(2,-23,44),False,gate
    offset=V(stops(f,(4,-28),(10,-14),(17,-2.4),(23,0)),
             stops(f,(4,-44),(7,-26),(10,-5),(16,1.43),(21,1.43),(25,0)),
             stops(f,(4,9),(10,8.5),(16,4.35),(21,0)))
    rot=V(stops(f,(4,18),(13,6),(21,0)),
          stops(f,(4,-66),(8,-27),(12,-4),(19,0)),
          stops(f,(4,16),(7,25),(10,12),(16,0)))
    return NOCK+offset,rot,True,gate


def snapshot(clip,f):
    # Rigid motion of the weapon takes place about the left palm. A slower,
    # separately weighted hip socket lets the quiver lag behind it.
    duration=CLIPS[clip]
    phase=2*m.pi*f/duration
    breath=m.sin(phase)
    sway=m.sin(2*phase)
    fold=slide=cant=hinge=secondary=pull=0.
    nock=NOCK.copy()
    rock=shift=hip_rot=hip_shift=ZERO
    limb_kick=0.

    arrow_rot=ZERO
    arrow=NOCK.copy()
    visible=True
    gate=0.
    flight=False
    if clip==CARRY:
        fold=slide=1.
        hinge,secondary,cant=91.,20.,5.
        rock=V(.34*sway,0,.68*breath)
        shift=V(.09*sway,.31*breath,0)
        hip_rot=V(.55*breath,0,-1.06*breath+.21*sway)
        hip_shift=V(-.12*sway,.18*breath,0)
    elif clip==UNFOLD:
        fold=1-ease(f,4,32)
        # Lift, pull off the back, unlock on opposite cheeks, swing and
        # sink the journals into their seats before the cable settles.
        arc=m.sin(m.pi*ease(f,0,45))
        shift=V(2.1*arc,3.7*arc,4.4*arc)
        rock=V(6*arc,0,stops(f,(0,0),(9,-12),(25,8),(40,-3),(47,1.1),(54,0)))
        hip_rot=V(0,0,stops(f,(0,0),(11,-6),(34,3.6),(44,-1.3),(55,0)))
        slide=1-ease(f,33,43)
        hinge=stops(f,(0,91),(9,91),(14,93),(37,-1.3),(42,.42),(46,0))
        secondary=stops(f,(0,20),(17,20),(39,-2.2),(44,.77),(48,0))
        cant=5*(1-ease(f,8,19))
    elif clip==IDLE:
        rock=V(.36*sway,-.62*breath,.65*breath+.17*sway)
        shift=V(.11*sway,.23*breath,-.09*breath)
        hip_rot=V(.36*breath,0,-.86*breath+.18*sway)
        hip_shift=V(-.13*sway,.14*breath,.05*sway)
    elif clip==AIM:
        tremor=m.sin(phase*14)*.037+m.sin(phase*21)*.014
        pull=1.+(.082*breath+tremor)/13.412
        rock=V(.17*sway,.21*breath,.16*breath+tremor*1.3)
        shift=V(.04*sway,.092*breath+tremor,.04*sway)
        hip_rot=V(.3*breath,0,.52*sway)
    elif clip==SHOT:
        # The load builds slowly past the first stop, then becomes almost
        # still. Frame 72 is the cut point to and from the aiming loop.
        pull=stops(f,(0,0),(6,.033),(13,.115),(46,.865),(59,.986),
                   (64,1.004),(69,.997),(71,1),(75,1),(76,.895),(77,.545),(78,0))
        pitch=stops(f,(0,0),(7,-3.5),(29,2.8),(52,.45),(63,-.28),(71,0),
                    (80,0),(83,-4.2),(88,1.43),(95,-.62),(113,0))
        # Keep the projectile on its line through clearance of the sight.
        rock=V(0,stops(f,(0,0),(20,-3.7),(55,1.3),(71,0)),pitch)
        shift=V(stops(f,(0,0),(7,-.45),(29,.47),(71,0),(78,0),(80,.63),(85,-.3),(96,0)),
                stops(f,(0,0),(10,-.6),(35,.38),(71,0),(80,0),(84,-1.2),(101,0)),0)
        hip_rot=V(0,0,stops(f,(0,0),(18,1.7),(47,-1.2),(71,0),(80,0),(85,-2),(103,0)))
        if f>=79:
            # The string and the iron recover on different time scales.
            u=f-79
            limb_kick=-1.58*m.exp(-.19*u)*m.cos(1.09*u)*(1-ease(f,94,101))
            nock=NOCK+V(1.81*m.exp(-.228*u)*m.cos(2.56*u)*(1-ease(f,93,98)),0,0)
            flight=True
    tracks={}
    pivot=V(-15.35,-1,-.56) if clip not in (CARRY,UNFOLD) else ZERO
    bow_rot=rock+V(0,90*fold,0)
    body=bb.matrix_zyx(*bow_rot)
    offset=shift+pivot-body@pivot
    tracks['bow']={P:offset,R:bow_rot}
    hip_t=fold if clip!=UNFOLD else 1-ease(f,3,36)
    socket=V(-15.95,-8.,9.)
    hip_carry=euler(Y(23)@Z(28)@X(3)@Y(4)@LEAN.T)
    tracks['hip_quiver']={P:(socket-HIP)*hip_t+hip_shift,R:hip_carry*hip_t+hip_rot}
    if clip in (CARRY,UNFOLD):
        # When the tips exchange sides the common seat stays just behind
        # the travelling hooks. Both lines pay out on the same take-up cam.
        progress=0. if clip==CARRY else ease(f,12,44)
        hx=hook_position(1,hinge,secondary,ZERO,cant)[0]
        parked=-6.63-hook_position(1,91,20,ZERO,5)[0]
        cable_x=hx+parked*(1-progress)-4.15*m.sin(m.pi*progress)
        if clip==UNFOLD and f>=39:
            cable_x=stops(f,(39,cable_x),(44,NOCK[0]-1.3),(46,NOCK[0]+.68),
                          (48,NOCK[0]-.28),(50,NOCK[0]+.09),(52,NOCK[0]))
        nock=V(cable_x,NOCK[1]*progress,-.52+(NOCK[2]+.52)*progress)
    elif pull:
        nock=NOCK+pull*(V(-32.1,clay.NY,clay.NZ)-NOCK)
    for s,side in SIDES:
        move=V(0,0,s*4.18*slide)
        turn,bend=hinge,secondary
        if pull:
            bend=4*pull**2
            turn=fit_hinge(s,nock,bend)
        if limb_kick:
            turn=limb_kick
            bend=.63*limb_kick
        rot=euler(X(cant)@Z(s*turn))
        tracks[side+'_limb']={P:move,R:rot}
        tracks[side+'_flex']={R:V(0,0,s*bend)}
        tracks[side+'_pin']={P:.89*move}
        hook=hook_position(s,turn,bend,move,cant)
        tracks[side+'_string']=fit_string(s,hook,nock)
    arrow=nock
    if clip==CARRY or (clip==UNFOLD and f<52):
        visible=False
        arrow=socket
    elif clip==UNFOLD or (clip==SHOT and f>=100):
        arrow,arrow_rot,visible,gate=nocking(f-(52 if clip==UNFOLD else 100))
    elif flight:
        # Leave at speed, with the flights flexing through the open guide.
        dist=f-78
        arrow=NOCK+V(10.84*dist,-.024*max(0,dist-3)**2,0)
        arrow_rot=V(0,0,-.24*max(0,dist-3))
        visible=f<88
        gate=stops(f,(79,-54),(80,-84),(82,-84),(89,0))
    elif clip==SHOT:
        gate=stops(f,(0,0),(77,0),(79,-54))
    if clip==CARRY:
        world_arrow=socket
    elif not visible:
        world_arrow=socket if clip==UNFOLD and f==0 else arrow
    elif flight and clip==SHOT and f<100:
        world_arrow=arrow
    else:
        world_arrow=offset+body@arrow
        arrow_rot=euler(body@bb.matrix_zyx(*arrow_rot))
    tracks['lance_arrow']={P:world_arrow-NOCK,R:arrow_rot,S:ONE if visible else ZERO}
    flight_fold=stops(f,(0,1),(78,1),(79,.7),(80,.23),(81,.98),(82,1)) if clip==SHOT else 1.
    tracks['gold_fletching']={S:V(1,flight_fold,flight_fold)}
    tracks['sight_latch']={R:V(gate,0,0)}
    tracks[HEAT]={P:thermal(clip,f)}
    return tracks


def rig(model):
    # Add a hinge to the existing sight lid. All four cubes retain their
    # exact W1 transforms. No second bow, emission shells or proxy arrow.
    names={e['uuid']:e['name'] for e in model['elements']}
    rest=next(n for n in walk(model['outliner']) if n['uuid']==clay.uid('toothed_rest'))
    lid=[i for i in rest['children'] if names[i].startswith('sight_')]
    rest['children']=[i for i in rest['children'] if i not in lid]
    for name,origin,tree,kids in [('sight_latch',[-6.65,2.83,-.12],rest['children'],lid),
                                  (HEAT,[0,0,0],model['outliner'],[])]:
        model['groups'].append(dict(name=name,uuid=uid(name),origin=origin,rotation=[0,0,0],isOpen=False))
        tree.append(dict(uuid=uid(name),children=kids,isOpen=False))
    ids={g['name']:g['uuid'] for g in model['groups']}
    approved={a['name']:{(bone['name'],k['channel']):V(*map(float,k['data_points'][0].values()))
              for bone in a['animators'].values() for k in bone['keyframes']}
              for a in model['animations']}
    model['animations']=[]
    for clip,end in CLIPS.items():
        frames=[snapshot(clip,f) for f in range(end+1)]
        for f in range(end+1):
            reference=None
            if clip==CARRY and f in (0,end) or clip==UNFOLD and f==0:
                reference=CARRY
            elif clip==IDLE and f in (0,end) or clip==UNFOLD and f==end or clip==SHOT and f in (0,end):
                reference=IDLE
            elif clip==AIM and f in (0,end) or clip==SHOT and f==PEAK:
                reference=DRAW
            if reference:
                for (bone,ch),v in approved[reference].items():
                    frames[f][bone][ch]=v.copy()
        animators={}
        for bone,channels in frames[0].items():
            keys=[]
            for ch in channels:
                values=np.round([fr[bone][ch] for fr in frames],10)
                for i,v in enumerate(values):
                    if 0<i<end and np.array_equal(values[i-1],v) and np.array_equal(v,values[i+1]):
                        continue
                    # 24 discrete exposures keep both cable endpoints coincident
                    # even when scrubbing the interval between two baked poses.
                    interp='step' if bone in ('upper_string','lower_string','upper_limb',
                        'lower_limb','upper_flex','lower_flex','upper_pin','lower_pin',
                        'lance_arrow','bow','sight_latch','gold_fletching') else 'linear'
                    keys.append(dict(uuid=uid(f'{clip}/{bone}/{ch}/{i}'),channel=ch,
                                     time=i/FPS,interpolation=interp,
                                     data_points=[dict(zip('xyz',map(str,v.tolist())))]))
            animators[ids[bone]]=dict(name=bone,type='bone',
                                      keyframes=sorted(keys,key=lambda k:k['time']))
        model['animations'].append(dict(name=clip,uuid=uid(clip),snapping=24,override=True,
            length=end/FPS,loop='loop' if clip in (CARRY,IDLE,AIM) else 'hold',animators=animators))

# --- Pigments and face-local engraving. No filtering across UV boundaries. ---
IRON='oiled_iron'
BLUE='abyss_indigo'
GOLD='tarnished_gold'
HIDE='charred_leather'
FIRE='furnace_ember'
FEATHER='ochre_vane'
# Same ochre pigments as the brass fittings, deposited on dry keratin.
gilt=tex.RECIPES[GOLD]
tex.RECIPES[FEATHER]=tex.Recipe(gilt.colors,*tex.MATTE,gilt.limit,gilt.extra_steps)
tex.MATTE_FACES.add(FEATHER)
DIMS=dict(south=(0,1),north=(0,1),east=(2,1),west=(2,1),up=(0,2),down=(0,2))


def stroke(b,axis,values,width,shade,relief,transverse=None):
    # A tapered, broken brush stroke following an artist-specified spine.
    cross=b.y if transverse is None else transverse
    xs,ys=zip(*values)
    d=cross-np.interp(axis,xs,ys)
    b.dab((axis>=xs[0])&(axis<=xs[-1])&(d>=-.5)&(d<width-.5),shade,relief)


def finish(b,material,transpose=False):
    if transpose:
        b.tone,b.height=b.tone.T.copy(),b.height.T.copy()
    # Join the cut ends of a stroke before classifying the quiet body plane.
    tex.cluster(b.tone,b.height)
    steps=tex.RECIPES[material].steps
    codes=steps[b.tone]
    main=np.bincount(codes.ravel()).argmax()
    if np.count_nonzero(abs(codes-main)<=1)*2<codes.size:
        # On narrow cuts retain the dominant midtone on the shaded side.
        if main<=2:
            b.tone[:]=np.minimum(codes,main+1)
        else:
            b.tone[:]=np.maximum(codes,main-1)
    return b.finish(material)


def iron(b,stem,edge,side,owner):
    w,h=b.w,b.h
    x,y,u,v=b.x,b.y,b.u,b.v
    lit=side in ('south','up','east')
    wire=stem=='steel_cable'
    broad=owner=='broadhead'
    nail=any(mark in stem for mark in ('rivet','nail','bolt','pin_wedge','hub','bearing'))
    # Satin centre and the shadow under the rolled lip. Three different
    # hammer passes, selected by part rather than isotropic grain.
    value=2 if not edge else 3
    if h<4 and not edge:
        value=2
    if stem in ('thorn_root','thorn_spine','thorn_pike','coal_tip','stud','stud_point'):
        value=1
    b.tone[:]=value
    b.height[:]=128
    if wire:
        b.tone[:]=3
        for i,j in [(1,5),(18,21),(36,43),(58,62)]:
            b.dab((x>=i)&(x<=j),4,130)
        return
    if h<2:
        if w>5:
            b.dab((u>.5)&(u<.86),max(1,value-1),126)
            if edge: b.dab(u<.24,4,131)
        return
    if h>=3:
        b.dab(v>.69,max(0,value-1),126)
        if h>5: b.dab((v>.86)&(u>.31),max(value-2,0),123)
        if w>8:
            b.dab((v<.59)&(u+.21*v<.42),value+1,129)
    if h>=5 and w>=7:
        # Long, cold compression facets and the warm oxide below the shoulder.
        r=b.rng
        start=r.choice([-.16,.03,.32,.46])
        ax=u+(.46 if broad else .28)*v
        b.dab((ax>start+.12)&(ax<start+.35)&(v<.72),min(value+1,4),129)
        if h>=7:
            b.dab((ax>start+.32)&(ax<start+.48)&(v>.46),1,125)
            b.dab((v>.79)&(u>.08)&(u<.37),7,124)
        if stem in ('mouth','hoop','trunnion','bearing','lock','corner','clamp') or nail:
            b.dab((x<=1)&(y<h-2),value+1,131)
            b.dab((x==w-1)&(v>.23),1,125)
            b.dab((x>=w-3)&(y>=h-3)&(x+y>=w+h-5),0,121)
        if broad and w>=12:
            stroke(b,x,[(0,h-2),(w*.37,h-3),(w*.49,h-3),(w*.7,1),(w-2,1)],
                   1,3,131)
            b.dab((y==h-1)&(u>.35),1,124)
        if w>=13 and not nail:
            # Short forge folds left by drawing the strip through the die.
            loc=r.choice([1,w//4,w//2])
            stroke(b,x,[(loc,3),(loc+2,3),(loc+4,2),(loc+6,2)],1,1,124)
            if h>=8:
                stroke(b,x,[(loc+3,4),(loc+5,3),(loc+6,3)],1,3,130)
    if nail and min(h,w)>=3:
        b.dab((y==0)|(x==0),4,131)
        b.dab((v>.66)&(u>.3),1,125)
        if h>=7:
            b.dab((v>.28)&(v<.74)&(u>.28)&(u<.74),1,121)
            b.dab((v<.25)&(u>.65),5,133)
    if h>=2:
        b.dab(y==0,3 if not edge or not lit else 4,131)
        if w>4 and lit:
            length=b.rng.choice([.24,.33,.47,.60])
            b.dab((y==0)&(u<length),5 if edge else 4,134)
            if w>=12:
                b.dab((y==0)&(u>.73)&(u<.9),value,127)
        if h>=5 and w>=12 and stem in ('bead','hoop','outer_tyre','fork','mouth','rail','brace'):
            b.dab((y==h-2)&(u>.21)&(u<.67),2,127)
            b.dab((y==1)&(u>.52)&(u<.8),1,124)
    if h>=5 and w>30 and stem in ('lance','shaft','raised_spine','forte'):
        stroke(b,x,[(1,3),(12,3),(24,2),(w-3,2)],1,2,125)


def damascus(b,stem,side,section,s):
    w,h=b.w,b.h
    x,y=b.x,b.y
    if stem=='wheel_web' and side in ('south','north'):
        # Paint one continuous 140-texel ribbon from the hinge to the beak.
        # The second limb runs with the opposite winding.
        along=(section-1)*20+(19-x if s>0 else x)
        depth=y if side=='south' else h-1-y
        b.tone[:]=2
        b.dab(depth>=7,1,125)
        b.dab(depth<=1,1,126)
        for shade,level,pts in [
            (3,130,[(0,5),(7,4),(14,4),(20,2),(29,2),(33,3),(42,3),(54,6),(67,6),
                    (76,4),(84,4),(93,2),(99,2),(112,5),(120,5),(132,3),(139,3)]),
            (1,124,[(3,7),(11,6),(19,6),(28,4),(33,4),(41,5),(49,7)]),
            (3,129,[(36,1),(44,1),(53,3),(58,3),(65,2),(71,2)]),
            (1,125,[(47,2),(55,4),(62,4),(68,3),(78,3),(83,2)]),
            (3,131,[(82,6),(90,4),(96,4),(100,5),(104,5)]),
            (1,124,[(99,3),(109,6),(117,7),(132,5),(137,5)])]:
            stroke(b,along,pts,1,shade,level,depth)
    elif stem=='stave' and w>=52 and h>=8:
        # Each stave has a different long knot. The raised centre rib hides
        # the narrow return, leaving tapered crescents on the two arrises.
        b.tone[:]=2
        cross=y if section in (1,3,4,7) else h-1-y
        b.dab(cross<=1,1,125)
        b.dab(cross>=h-2,1,126)
        off=[0,-3,3,1,-1,2,4,-2][section-1]
        for shade,z,pts in [
            (3,130,[(1,3),(14,3),(20,2),(29,2),(41,5),(45,5),(54,3),(62,3)]),
            (1,124,[(15,4),(24,3),(29,3),(39,6),(48,6),(60,4)]),
            (3,130,[(4,7),(13,6),(20,6),(31,8),(37,8),(43,7),(49,7),(56,8)]),
            (1,123,[(11,9),(16,8),(21,8),(27,9),(38,10),(49,9)]),
            (3,129,[(34,2),(41,3),(46,3),(50,2)])]:
            stroke(b,x+off,pts,1,shade,z,cross)
        b.dab((x<9)|(x>51),1,125)
    else:
        b.tone[:]=2
        if h>2:
            b.dab((b.u+.3*b.v<.49)&(b.v<.63),3,130)
            b.dab(b.v>.71,1,124)
            if h>5:
                b.dab((y==1)&(b.u>.23)&(b.u<.67),1,125)


def leather(b,stem):
    x,y,w,h=b.x,b.y,b.w,b.h
    b.tone[:]=2
    if stem=='leather_core' and w>20:
        # Uneven overlap, shadows and worn cloth at the cut edges.
        for j,k,rise in [(0,5,1),(6,12,2),(13,18,1),(19,26,2),(27,32,2),(33,39,1)]:
            d=x-np.rint(b.v*rise)
            b.dab((d>=j)&(d<k-1),2,129)
            b.dab((d>=j)&(d<j+2),3,132)
            b.dab((d>=k-1)&(d<=k),0,121)
            b.dab((d==j)&(b.v<.5),4,134)
    elif stem.startswith('binding'):
        b.dab(b.v<.45,3,131)
        b.dab((b.v>.5)&(b.u>.5),1,124)
    elif h>=4:
        b.dab(b.v>.66,1,125)
        b.dab((y==0)&(b.u<.75),3,131)
        if w>8:
            stroke(b,x,[(1,2),(4,2),(8,1)],1,1,124)
            if h>5: b.dab((x<4)&(y==4),3,130)


def vanes(b,side,stem,reverse):
    # Quills are cut along the length of the face. Sweep barbs toward the
    # heel. The ridges below drive the normal, height and roughness together.
    w,h=b.w,b.h
    x=w-1-b.x if reverse else b.x
    y=h-1-b.y if 'lower' in stem else b.y
    b.tone[:]=4 if side in ('up','south','east') else 3
    b.height[:]=128
    if h>=2 and w>4:
        b.dab(y==h-1,3,126)
        b.dab((x<w*.24)&(y>=h//2),2,123)
        for left in ([2,8,14,21] if w>=14 else [2,8]):
            dx=x-left+np.rint(.78*y).astype(int)
            b.dab((dx>=0)&(dx<=1),2,120)
            b.dab((dx>=2)&(dx<=3),5,134)
        b.dab((x>=w-2)&(y<h//2),3,126)
    elif w>=4:
        b.dab(x<w*.35,3,125)
        b.dab(x>=w*.72,5,133)


def cold_face(e,side,owner,idx):
    stem=e['name']
    section=0
    if stem[:2].isdigit():
        section,stem=stem.split('_',1)
        section=int(section)
    sizes=np.subtract(e['to'],e['from'])
    w,h=[max(1,m.floor(sizes[j]*4+.5)) for j in DIMS[side]]
    swap=h>w
    b=tex.Brush(max(w,h),min(w,h),side,idx)
    c=e['color']
    if c==4:
        mat=HIDE
        leather(b,stem)
    elif c==3 and (owner.startswith('reserve') or owner=='gold_fletching'):
        mat=FEATHER
        vanes(b,side,stem,owner.startswith('reserve') or side=='north')
    elif c==3:
        mat=GOLD
        b.tone[:]=3
        if b.h>=2:
            b.dab((b.y==0)&(b.u<.68),5,132)
            b.dab(b.v>.63,2,124)
    elif c==1 and owner!='broadhead':
        mat=BLUE
        damascus(b,stem,side,section,1 if owner.startswith('upper') else -1)
    else:
        mat=IRON
        iron(b,stem,c==2,side,owner)
    return finish(b,mat,swap),section,stem


FIRE_RGB=np.array([tuple(bytes.fromhex(c)) for c in
                   '000000 590e0b 91200d c63e10 f87c17 ffc548 fff1b2'.split()],np.uint8)


def hot_face(tile,section,stem,side):
    # Only the upper third of the thorn and a few interrupted one-pixel
    # incisions on the inside of the wheel accept the fired material.
    w,h=tile.size
    b=tex.Brush(w,h,side,0)
    kind=0
    if stem in ('thorn_pike','thorn_spine','thorn_bevel_-1','thorn_bevel_1','coal_tip'):
        kind=1
        local=b.u if side!='north' else 1-b.u
        if side in ('west','east'):
            local=np.full_like(b.u,1 if side=='east' else 0)
        if stem=='coal_tip':
            b.tone[:]=6
        else:
            start,span=(.09,.64) if stem=='thorn_spine' else ((.575,.41) if stem=='thorn_pike' else (-.0185,.917))
            along=start+span*local
            # A cool wedge running up one cheek of the barb.
            fork=np.interp(b.v,[0,.3,.56,.75,1],[.024,.005,-.05,-.016,.03])
            b.tone[:]=np.digitize(along+fork,[.47,.575,.66,.742,.825,.95])
            if side=='west': b.tone[:]=0
    elif stem=='inside_lip' and side in ('south','north','west') and section in (2,4,6):
        kind=2
        left,right={2:(.2,.59),4:(.37,.85),6:(.08,.45)}[section]
        if side=='west':
            groove=b.x==(1 if section==2 else w-2)
        else:
            groove=b.x==(0 if side=='south' else w-1)
        b.dab(groove&(b.v>=left)&(b.v<=right),2,121)
        b.dab(groove&(b.v>=left+.11)&(b.v<=right-.05),3,120)
    else:
        return tile,0
    b.height[:]=tile.maps['height']
    if kind==2:
        b.height[b.tone>0]=121
        tile.maps['height'][b.tone>0]=121
        tex.cluster(tile.maps['height'],tile.maps['height'])
        tile.maps['normal']=tex.normals(tile.maps['height'])
    t=b.finish(FIRE)
    if not b.tone.any():
        return tile,0
    t.maps['emissive'][:]=FIRE_RGB[b.tone]
    if kind==2:
        t.maps['emissive'][:]=np.rint(t.maps['emissive']*.59).astype('uint8')
    return t,kind


def pack(model):
    owners=owners_of(model)
    cold,hot,zones,uvs={},{},{},{}
    for i,e in enumerate(model['elements']):
        owner=owners[e['uuid']]
        for j,side in enumerate(bb.FACES):
            key=owner,e['name'],side
            cold[key],section,stem=cold_face(e,side,owner,i*6+j)
            hot[key],zones[key]=hot_face(cold[key],section,stem,side)
    assert len(cold)==2490
    # Skyline packing with extruded 2 px borders and 2 px of unowned gutter.
    blank={'albedo':[17,19,26,255],'normal':[128,128,255],'height':128,
           'roughness':148,'metallic':0,'emissive':[0,0,0]}
    def canvas():
        return {k:np.tile(np.uint8(c),(N,N,1)) if isinstance(c,list)
                else np.full((N,N),c,np.uint8) for k,c in blank.items()}
    peak,base=canvas(),canvas()
    zone=np.zeros((N,N),np.uint8)
    skyline=np.zeros(N,int)
    hits=Counter()
    for key in sorted(cold,key=lambda k:cold[k].size[::-1],reverse=True):
        w,h=cold[key].size
        row=np.lib.stride_tricks.sliding_window_view(skyline,w+6).max(1)
        x=int(row.argmin())
        y=int(row[x])
        skyline[x:x+w+6]=y+h+6
        assert y+h+6<=N,(key,y)
        uvs[key]=[x+2,y+2,x+w+2,y+h+2]
        rect=np.s_[y:y+h+4,x:x+w+4]
        for bank,maps in ((hot,peak),(cold,base)):
            for ch,data in bank[key].maps.items():
                maps[ch][rect]=np.pad(data,[(2,2),(2,2)]+[(0,0)]*(data.ndim-2),'edge')
        if zones[key]:
            kind=zones[key]
            owner,part,side=key
            assert owner in ('upper_limb','lower_limb','upper_flex','lower_flex')
            assert part.endswith('inside_lip') if kind==2 else part[3:] in (
                'coal_tip','thorn_pike','thorn_bevel_-1','thorn_bevel_1','thorn_spine')
            zone[rect]=np.where(peak['emissive'][rect].any(2),kind,0)
            hits[kind]+=int(hot[key].maps['emissive'].any(2).sum())
    for e in model['elements']:
        for side in bb.FACES:
            e['faces'][side]=dict(uv=uvs[owners[e['uuid']],e['name'],side],texture=0)
    model['resolution']=dict(width=N,height=N)
    reports=[]
    for bank,maps,prefix in [(hot,peak,''),(cold,base,'dormant_')]:
        for ch,data in maps.items():
            tex.save_channel(TEX/(prefix+ch+'.png'),ch,data)
        reloaded={ch:np.asarray(Image.open(TEX/(prefix+ch+'.png'))) for ch in maps}
        reports.append(tex.audit_deai_textures(bank,uvs=uvs,atlas=reloaded))
        mer=np.dstack([maps['metallic'],maps['emissive'].max(2),maps['roughness']])
        assert tex.pixel_defects(mer,'mer')==(0,0)
        tex.save_channel(TEX/(prefix+'mer.png'),'mer',mer)
    assert not base['emissive'].any()
    report=reports[0]
    report.update(dormant=reports[1],padding=2,gutter=2,ppu=4,
                  occupied_height=int(skyline.max()),thermal_texels={'thorns':hits[1],'grooves':hits[2]})
    cap_ids={(k[0],k[1]) for k in hot if k[1].endswith('coal_tip') and hot[k].maps['emissive'].any()}
    assert len(cap_ids)==8
    report['incandescent_tips']=len(cap_ids)
    report['unauthorized_emission_pixels']=int(np.count_nonzero(peak['emissive'][zone==0]))
    assert not report['unauthorized_emission_pixels']
    # The tip pulse is one continuous stroke down the needle. Cooler
    # grooves reach their maximum two exposures later than the point.
    cycles=np.array([[0]*8,[1,.986,.957,.927,.918,.939,.968,.994],
                     [.947,.98,1,.991,.966,.94,.922,.931]])
    strip=[]
    for i in range(8):
        frame=np.rint(peak['emissive']*cycles[zone,i,None]).astype('uint8')
        assert tex.pixel_defects(frame,'emissive')==(0,0) and not frame[zone==0].any()
        strip.append(frame)
    tex.save_channel(TEX/'emissive_anim.png','emissive',np.vstack(strip))
    strip=np.asarray(Image.open(TEX/'emissive_anim.png'))
    assert tex.pixel_defects(strip,'emissive')==(0,0)
    assert not strip.reshape(8,N,N,3)[:,zone==0].any()
    report['flipbook']=dict(frames=8,fps=10,checkers=0,orphans=0,leaks=0)
    return report


def attach(model):
    model.update(name='Gogmazios_Bow',model_identifier='calamitous_angel',
                 textures=[],texture_groups=[])
    def add(stem,channel='color',group=None):
        path=TEX/(stem+'.png')
        w,h=Image.open(path).size
        source='data:image/png;base64,'+base64.b64encode(path.read_bytes()).decode()
        t=dict(name=path.name,uuid=uid(stem),id=str(len(model['textures'])),internal=True,
               file_format='png',path='',visible=True,pbr_channel=channel,width=w,height=h,
               uv_width=w,uv_height=w,render_mode='default',source=source)
        if group:
            t['group']=uid(group)
        if stem=='emissive_anim':
            t.update(fps=10,frame_time=2,frame_order_type='loop',render_mode='emissive')
        model['textures'].append(t)
    for mode,prefix in [('Quenched','dormant_'),('White heat','')]:
        name='Calamitous Angel · '+mode
        model['texture_groups'].append(dict(name=name,uuid=uid(name),is_material=True,material_config={}))
        for ch in ('albedo','normal','height','mer'):
            add(prefix+ch,'color' if ch=='albedo' else ch,name)
    for name in ('roughness','metallic','emissive','emissive_anim'):
        add(name)
    MODEL.write_text(json.dumps(model,ensure_ascii=False,separators=(',',':'))+'\n')


def at(frame):
    # The supplied previewer treats both ends of a step interval as closed.
    # Seek the first representable instant of the new exposure.
    return m.nextafter(frame/FPS,m.inf)


def controller(scene,clip,f):
    return np.array(bb.eval_channel(scene.clips[clip][HEAT][P],f/FPS,ZERO))


def flicker_index(clip,frame):
    return m.floor((frame-(PEAK if clip==SHOT else 0))*10/FPS+1.e-8)%8


def error(a,b):
    return float(np.linalg.norm(a-b,axis=-1).max())


def validate(scene,report):
    w1=bb.BBScene(clay.MODEL)
    assert len(w1.elements)==len(scene.elements)==len(scene.bb['elements'])==415
    for k,e in scene.elements.items():
        assert all(e[field]==v for field,v in w1.elements[k].items() if field!='faces')
    assert all(scene.groups[k]==g for k,g in w1.groups.items())
    def flatten(nodes):
        for node in nodes:
            if isinstance(node,str):
                yield node
            else:
                yield from flatten(node['children'])
    ids=list(flatten(scene.bb['outliner']))
    assert ids==list(flatten(w1.bb['outliner']))
    parts=[len(list(flatten([n]))) for n in scene.bb['outliner'][:3]]
    assert parts==[211,44,160]
    report.update(cubes=415,meshes=0,bow=211,lance=44,quiver=160,
                  min_bb=round(min(min(np.subtract(e['to'],e['from'])) for e in scene.elements.values()),6),
                  pose_errors_bb={},joins_bb={},charge_joins={},fps=FPS,clip_end_frames=CLIPS)
    def points(c,f):
        return scene.collect_quads(c,at(f))[1]
    for clip,f,ref in [(CARRY,0,CARRY),(IDLE,0,IDLE),(SHOT,PEAK,DRAW),(AIM,0,DRAW)]:
        report['pose_errors_bb'][clip]=error(points(clip,f),w1.collect_quads(ref,0)[1])
    assert max(report['pose_errors_bb'].values())<1e-6
    check_motion(scene,ids,report)
    REPORT.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    print('Readback:',report['pose_errors_bb'],report['max_error_bb'])
    print('Cubes',report['cubes'],'islands',report['faces'],'heat',report['thermal_texels'])


def check_motion(scene,ids,report):
    """Read the moving pins, string and nock independently of the arrowhead design."""
    def points(c,f):
        return scene.collect_quads(c,at(f))[1]
    for c,f,d,g in [(CARRY,72,CARRY,0),(CARRY,72,UNFOLD,0),(UNFOLD,84,IDLE,0),
                    (IDLE,72,IDLE,0),(IDLE,72,SHOT,0),(SHOT,72,AIM,0),(AIM,96,AIM,0),
                    (AIM,96,SHOT,72),(SHOT,132,IDLE,0)]:
        label=f'{c}[{f}] -> {d}[{g}]'
        report['joins_bb'][label]=error(points(c,f),points(d,g))
        report['charge_joins'][label]=float(np.max(abs(controller(scene,c,f)-controller(scene,d,g))))
        if controller(scene,c,f).any():
            assert flicker_index(c,f)==flicker_index(d,g)
    for name in ('joins_bb','charge_joins'):
        assert max(report[name].values())<1e-6,(name,report[name])
    height=lambda c:float(np.ptp(points(c,0)[:8*211,1]))
    report.update(folded_height=height(CARRY),idle_height=height(IDLE),fold_ratio=height(CARRY)/height(IDLE))
    # Use actual transformed corners of the exported hooks, cable ends and
    # arrow collar. The solver functions are deliberately not used below.
    peaks=defaultdict(float)
    count=0
    sub=bb.BBScene(scene.bb_path)
    keep={'cable_axle','steel_cable','nock_link'}
    wanted=[k for k in ids if scene.elements[k]['name'].endswith(tuple(keep))]
    def prune(nodes):
        return [(n if isinstance(n,str) else dict(n,children=prune(n['children'])))
                for n in nodes if not isinstance(n,str) or n in wanted]
    sub.bb['outliner']=prune(sub.bb['outliner'])
    for clip,end in CLIPS.items():
        for sample in range(end*2+1):
            f=sample/2
            count+=1
            _,p=sub.collect_quads(clip,at(f))
            anchors=p.reshape(-1,8,3)
            leads=[]
            for side,s in enumerate((1,-1)):
                axle,cable=anchors[side*2:side*2+2]
                pin=axle.mean(0)+clay.NZ*pbr.unit(axle[4]-axle[0])
                ends=[cable[[0,1,4,5]].mean(0),cable[[2,3,6,7]].mean(0)]
                peaks['hook']=max(peaks['hook'],error(ends[1-side],pin))
                leads.append(ends[side])
                if clip==AIM or (clip==SHOT and f<=78) or clip==IDLE:
                    length=np.linalg.norm(eye(s)-NOCK)
                    peaks['loaded_length']=max(peaks['loaded_length'],float(abs(length-np.linalg.norm(ends[1]-ends[0]))))
            peaks['joint']=max(peaks['joint'],error(*leads))
            nocked=(clip in (AIM,IDLE) or clip==UNFOLD and f>=77 or clip==SHOT and (f<79 or f>=125))
            if nocked:
                peaks['nock']=max(peaks['nock'],error(leads[0],anchors[-1].mean(0)))
            if clip not in (SHOT,AIM) or clip==SHOT and (f<=48 or f>=88):
                assert not controller(scene,clip,f).any()
    report['cable_samples']=count
    report['max_error_bb']=dict(peaks)
    assert max(peaks.values())<=1e-6,peaks


def build():
    TEX.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    model=json.loads(clay.MODEL.read_text())
    rig(model)
    report=pack(model)
    attach(model)
    validate(bb.BBScene(MODEL),report)


# --- Studio. The embedded maps and actual animation tracks supply the
# instruments for both the viewport and the GGX renders. ---
class Studio:
    def __init__(self,path=MODEL):
        self.scene=bb.BBScene(path)
        self.layers={t['name'][:-4]:d['arr'] for t,d in zip(self.scene.bb['textures'],self.scene.textures)}
        self.strip=self.layers['emissive_anim'][:,:,:3].reshape(8,N,N,3)
        self.nodes={self.scene.groups[n['uuid']]['name']:n for n in walk(self.scene.bb['outliner'])}

    def maps(self,clip,frame):
        light=self.strip[flicker_index(clip,frame)]
        fire=np.floor(light*controller(self.scene,clip,frame)+.5).astype(np.uint8)
        mer=self.layers['dormant_mer']
        return dict(albedo=self.layers['dormant_albedo'],normal=self.layers['dormant_normal'][:,:,:3],
                    metallic=mer[:,:,0],roughness=mer[:,:,2],emissive=fire)

    def geometry(self,clip,frame,parts):
        sc=self.scene
        tree=sc.bb['outliner']
        def select(nodes):
            for n in nodes:
                if isinstance(n,str):
                    continue
                if sc.groups[n['uuid']]['name'] in parts:
                    yield n
                else:
                    keep=list(select(n['children']))
                    if keep:
                        yield dict(n,children=keep)
        if parts:
            sc.bb['outliner']=list(select(tree))
        try:
            return sc.collect_quads(clip,at(frame))[0]
        finally:
            sc.bb['outliner']=tree

    def photo(self,clip,frame,size,parts=None,angles=(0,0,0),turn=None,
              margin=1.06,aa=1.22,exposure=1.0,lock=None,light_roll=0):
        w,h=size
        W,H=round(w*aa),round(h*aa)
        q=self.geometry(clip,frame,parts)
        yaw,pitch,roll=angles or (0,0,0)
        rot=Z(roll)@X(pitch)@Y(yaw) if turn is None else turn
        q=[(v@rot.T,uv,t) for v,uv,t in q]
        if lock is not None:
            scale,centre=lock
            mat=np.diag([aa*scale,-aa*scale,1])
            cam=mat,np.array([W*.5,H*.5,0])-mat@rot@np.array(centre)
            def intersects(face):
                v=(face[0]@cam[0]+cam[1])[:,:2]
                return (v.max(0)>0).all() and (v.min(0)<[W,H]).all()
            q=[face for face in q if intersects(face)]
        else:
            cam=pbr.camera((0,0,1),q,W,H,margin)
        mask,hits=pbr.raster(q,cam,W,H)
        maps=self.maps(clip,frame)
        # Set the studio azimuth independently from the fixed camera.
        lit_hits=hits
        if light_roll:
            spin=Z(light_roll)
            q=[(v@spin.T,uv,t) for v,uv,t in q]
            lit_hits=hits.copy()
            lit_hits[:,:3]=hits[:,:3]@spin.T
            lit_hits[:,5:]=(hits[:,5:].reshape(-1,3)@spin.T).reshape(-1,9)
        light,emission=pbr.shade(q,lit_hits,cam[0][:,2],maps,V(-9,5,20000))
        # Preserve shadow detail in the iron. Contact shade follows actual
        # depth discontinuities and subtracts the slope of the receiving face.
        y,x=np.nonzero(mask)
        z=np.full((H,W),-2000.,np.float32)
        z[mask]=hits[:,2]
        nx,ny,nz=hits[:,11:].T
        occlusion=np.zeros(len(x),np.float32)
        pix=cam[0][0,0]
        for i in range(16):
            a=i*m.pi/4+.27*(i//8)
            r=(.11,.46)[i//8]
            dx,dy=round(r*pix*m.cos(a)),round(r*pix*m.sin(a))
            dz=z[(y+dy).clip(0,H-1),(x+dx).clip(0,W-1)]-hits[:,2]
            rise=(dz*nz+(nx*dx-ny*dy)/pix-.018)/r
            occlusion+=np.clip(rise,0,1)*np.clip(1-abs(dz)*.32,0,1)
        raw=np.maximum(light-1.55*emission,0)
        metal=maps['metallic'][hits[:,4].astype(int),hits[:,3].astype(int)]
        dark=np.where(metal[:,None]>140,.26,.56)
        # A polarizer in the studio keeps bright reflections off the dark
        # forging. The true emitted radiance is added after this compression.
        raw=raw*exposure*(1-.045*occlusion[:,None])
        surplus=np.maximum(raw-dark*.55,0)
        base=np.minimum(raw,dark*.55)+dark*.45*surplus/(surplus+dark*.45)
        rgb=base+emission*1.62
        shoulder=np.maximum(rgb-.73,0)
        rgb=np.minimum(rgb,.73)+.27*shoulder/(shoulder+.27)
        out=np.where(rgb<.0031308,12.92*rgb,1.055*rgb**(1/2.4)-.055)
        rgba=np.zeros((H,W,4),np.uint8)
        rgba[mask,:3]=np.rint(out*255).astype(np.uint8)
        rgba[mask,3]=255
        pixels=Image.fromarray(rgba)
        glow=np.zeros((H,W),np.uint8)
        glow[mask]=np.rint(255*emission.max(axis=1)**.68).astype('uint8')
        hot=Image.fromarray(glow)
        if aa!=1:
            pixels=pixels.resize(size,Image.Resampling.LANCZOS)
            hot=hot.resize(size,Image.Resampling.LANCZOS)
        return pixels,hot


def composite(im,pair,x=0,y=0,halo=0,shadow=0,tint=(.94,.42,.09)):
    obj,hot=pair
    if shadow:
        a=obj.getchannel('A').filter(ImageFilter.GaussianBlur(shadow))
        im.paste((7,11,18),(x+shadow//2,y+shadow,x+shadow//2+obj.width,y+shadow+obj.height),
                 a.point(lambda v:int(.39*v)))
    im.paste(obj,(x,y),obj)
    if halo and hot.getbbox():
        # Bloom comes solely from the actual emission buffer.
        left,top,right,bottom=hot.getbbox()
        bounds=(max(0,left-6*halo),max(0,top-6*halo),
                min(obj.width,right+6*halo),min(obj.height,bottom+6*halo))
        base=im.crop((x+bounds[0],y+bounds[1],x+bounds[2],y+bounds[3]))
        intensity=hot.crop(bounds)
        field=np.zeros(intensity.size[::-1],np.float32)
        for radius,gain in [(.42,.33),(1.25,.52),(2.8,.55)]:
            field+=gain*np.asarray(intensity.filter(ImageFilter.GaussianBlur(halo*radius)))
        color=np.asarray(base,dtype=np.float32)
        color+=(255-color)*(field[:,:,None]/255)*np.float32(tint)
        im.paste(Image.fromarray(color.clip(0,255).astype(np.uint8)),(x+bounds[0],y+bounds[1]))


def backdrop(size,low,high,origin=(.5,.44),radius=(.64,.68)):
    w,h=size
    x=np.arange(w,dtype=np.float32)[None,:]/w
    y=np.arange(h,dtype=np.float32)[:,None]/h
    alpha=np.exp(-((x-origin[0])/radius[0])**2-((y-origin[1])/radius[1])**2)
    return Image.fromarray((np.float32(low)+alpha[:,:,None]*(np.float32(high)-low)).clip(0,255).astype(np.uint8))


def title(im,xy,t,px,kind='sub',color='#f4ecdf',anchor='lm'):
    ImageDraw.Draw(im).text(xy,t,fill=color,font=clay.font(kind,px),anchor=anchor)


# Optional 24 fps review reel. The two cuts at the drawn hold use the same
# camera transform and the same phase of the material animation.
MOVIE=OUT/'calamitous_angel_24fps.mp4'
REEL=[(CARRY,0,72),(UNFOLD,0,84),(IDLE,0,72),(SHOT,0,72),(AIM,0,96),(SHOT,72,132)]
VIDEO_SIZE=(1440,900)
def reel_camera(clip,f):
    if clip==CARRY:
        k=ease(f,0,72)
        return (-39+20*k,9,-6), (17.8,(-9,0,7))
    if clip==UNFOLD:
        a=ease(f,0,33)
        b=ease(f,5,47)
        return (-19+35*b,9-2*b,-6+4*b),(17.8-4.8*a,(-9+b,0,7-7*b))
    if clip==IDLE:
        k=ease(f,0,72)
        return (16-16*k,7-7*k,-2+2*k),(13,(-8,0,0))
    if clip==AIM:
        k=m.sin(f/96*m.pi)**2
        return (23+11*k,10-21*k,-7+16*k),(14.35+.55*k,(-16,0,0))
    k=ease(f,0,72)
    j=ease(f,72,105)
    return (23*k-23*j,10*k-10*j,-7*k+7*j),(13+1.35*k-1.35*ease(f,73,77),(-8-8*k+8*ease(f,73,82),0,0))


def init_reel(studio_type=Studio):
    global reel_studio,reel_bg
    reel_studio=studio_type()
    reel_bg=backdrop(VIDEO_SIZE,(20,28,42),(131,143,151),radius=(.6,.68))


def exposure(item):
    clip,f=item
    labels={CARRY:'BACK CARRY',UNFOLD:'UNFOLD   /   NOCK',IDLE:'DRAWN IDLE',AIM:'FULL CHARGE',
            SHOT:'DRAW' if f<72 else 'RELEASE' if f<=98 else 'RELOAD'}
    angles,lock=reel_camera(clip,f)
    im=reel_bg.copy()
    composite(im,reel_studio.photo(clip,f,im.size,angles=angles,lock=lock,aa=1.,exposure=1.2),
              halo=9,shadow=12)
    title(im,(43,43),'Calamitous Angel',32,'title')
    title(im,(1396,47),labels[clip],22,'label','#efcf92','rm')
    return im.tobytes()


def movie(studio_type=Studio):
    import av
    from concurrent.futures import ProcessPoolExecutor
    frames=[(c,i) for c,l,r in REEL for i in range(l,r)]
    # Bound the render queue to one second of RGB data.
    with av.open(str(MOVIE),'w') as out, ProcessPoolExecutor(3,initializer=init_reel,initargs=(studio_type,)) as pool:
        stream=out.add_stream('libx264',rate=FPS)
        stream.width,stream.height=VIDEO_SIZE
        stream.pix_fmt='yuv420p'
        stream.options={'crf':'15','preset':'fast'}
        for j in range(0,len(frames),24):
            for pixels in pool.map(exposure,frames[j:j+24]):
                img=np.frombuffer(pixels,np.uint8).reshape(VIDEO_SIZE[1],VIDEO_SIZE[0],3)
                frame=av.VideoFrame.from_ndarray(img,format='rgb24')
                for packet in stream.encode(frame):
                    out.mux(packet)
            print(j+24,'of',len(frames),flush=True)
        for packet in stream.encode():
            out.mux(packet)


# --- Final plates. A common type scale and iron / parchment studio for 19. ---
INK='#161e2a'
BRASS='#e6c187'
WHITE='#f5f0e6'
DUST='#b6c1cc'


def hero(st):
    size=(3600,2700)
    im=backdrop(size,(11,16,27),(128,141,151),(.508,.44),(.518,.57))
    d=ImageDraw.Draw(im,'RGBA')
    # Engraved register behind the broken wheel, kept below silhouette contrast.
    cx,cy=1787,1099
    for radius in (966,994):
        for a,b in [(19,58),(65,94),(111,145),(194,245),(255,292),(307,337)]:
            d.arc((cx-radius,cy-radius,cx+radius,cy+radius),a,b,(231,201,145,54),width=2)
    for a in range(0,360,3):
        if any(i<a<j for i,j in [(19,58),(65,94),(111,145),(194,245),(255,292),(307,337)]):
            dx,dy=m.cos(m.radians(a)),m.sin(m.radians(a))
            end=1007 if a%15==0 else 988
            d.line((cx+968*dx,cy+968*dy,cx+end*dx,cy+end*dy),(251,204,144,55),width=3)
    composite(im,st.photo(SHOT,PEAK,size,angles=(28,-13,24),margin=1.112,aa=1.07,exposure=1.23),
              halo=24,shadow=34)
    d=ImageDraw.Draw(im)
    title(im,(147,160),'19     /     GOGMAZIOS',62,'label',BRASS)
    d.line((150,236,761,236),fill=BRASS,width=4)
    title(im,(150,315),'BOW     ·     FULL DRAW',46,'sub',WHITE)
    title(im,(3448,1968),'Calamitous',184,'title',WHITE,'rm')
    title(im,(3448,2188),'Angel',184,'title',WHITE,'rm')
    d.line((2710,2380,3445,2380),fill=BRASS,width=4)
    title(im,(3448,2496),'巨 戟 龙 弓' if (clay.FONT_DIR/clay.FONTS['chinese'][0]).exists() else 'GOGMAZIOS',
          72,'chinese',BRASS,'rm')
    im.save(OUT/'pbr_hero.png')
    print('Saved hero',flush=True)


def header(im,right,tag):
    d=ImageDraw.Draw(im)
    title(im,(72,96),'19',79,'serial',BRASS)
    d.line((185,41,185,142),fill='#536172',width=3)
    title(im,(243,83),'Calamitous Angel',88,'title')
    title(im,(im.width-70,66),right,45,'label',BRASS,'rm')
    title(im,(im.width-70,132),tag,35,'sub',DUST,'rm')


def panel(im,bounds,number,name,caption='',night=False):
    x,y,r,b=bounds
    title(im,(x+12,y+48),number,52,'serial',BRASS)
    title(im,(x+88,y+44),name,42,'label',WHITE)
    if caption:
        title(im,(r-15,y+43),caption,35,'sub',DUST,'rm')
    low,high=((41,51,65),(130,144,152)) if night else ((120,132,148),(205,209,207))
    return backdrop((r-x,b-y-100),low,high,radius=(.77,.83))


def showcase(st):
    im=Image.new('RGB',(4800,3060),INK)
    header(im,'GOGMAZIOS    /    BOW','ELDER DRAGON ARMORY     ·     XII')
    shots=[
        ((38,207,1662,1581),'DRAWN IDLE','Cold iron   /   +Z',IDLE,0,['bow','lance_arrow'],(0,0,0)),
        ((1689,207,3467,1581),'FULL DRAW','Maximum tension',SHOT,PEAK,['bow','lance_arrow'],(27,14,-11)),
        ((3494,207,4762,1581),'SHEATHED','Back carry',CARRY,0,[],(-20,7,-6)),
        ((38,1599,1388,3020),'CAGE RISER','Grip and toothed rest',IDLE,0,
         ['cage','upper_pin','lower_pin'],(-17,15,-3)),
        ((1415,1599,3515,3020),'WHEEL AND LANCE','Heated tips   /   Broadhead and fletching',SHOT,PEAK,[],None),
        ((3542,1599,4762,3020),'HIP QUIVER','Four reserve lances',IDLE,0,['hip_quiver'],None)]
    for j,(bounds,name,caption,clip,f,parts,angles) in enumerate(shots,1):
        p=panel(im,bounds,'%02d'%j,name,caption,j in (2,5))
        if j==5:
            # Two separated studies on the right and a whole hinged limb on the left.
            composite(p,st.photo(clip,f,(1220,1160),['upper_limb'],(13,24,-4),
                                 margin=1.075,exposure=1.28),0,72,halo=22,shadow=14)
            composite(p,st.photo(clip,f,(811,525),['gold_fletching'],(-21,20,16),
                                 margin=1.105,exposure=1.13),1222,94,shadow=15)
            composite(p,st.photo(clip,f,(960,555),['broadhead'],(-14,21,24),
                                 margin=1.11,exposure=1.23),1130,663,shadow=12)
        else:
            turn=Z(37)@X(17)@Y(4)@LEAN.T if j==6 else None
            img=st.photo(clip,f,p.size,parts,angles,turn,
                         margin=1.087 if j!=2 else 1.062,exposure=1.23,light_roll=-36 if j==3 else 0)
            composite(p,img,halo=13 if j==2 else 0,shadow=15)
        im.paste(p,(bounds[0],bounds[1]+100))
    im.save(OUT/'showcase_sheet.png')
    print('Saved studio sheet',flush=True)


def progression(st):
    im=Image.new('RGB',(5520,1210),INK)
    header(im,'DRAW AND RELEASE    /    24 FPS','GOGMAZIOS    ·    BOW')
    shots=[
        (CARRY,0,'Folded',(-20,7,-6)),(UNFOLD,33,'Unfold and lock',(21,10,0)),
        (IDLE,0,'Nocked',(0,0,0)),(SHOT,33,'Draw',(0,0,0)),
        (SHOT,72,'Peak tension',(0,0,0)),(SHOT,81,'Release',(0,0,0))]
    for j,(clip,f,caption,angles) in enumerate(shots):
        x=35+911*j
        bounds=(x,203,x+893,1172)
        p=panel(im,bounds,'%02d'%(j+1),caption.upper(),f'F{f:02d}',j in (4,5))
        parts=[] if j==0 else ['bow','lance_arrow']
        composite(p,st.photo(clip,f,p.size,parts,angles,margin=1.11 if j==1 else 1.066,
                             exposure=1.22,aa=1.46,light_roll=-36 if j==0 else 0),shadow=9,halo=9)
        im.paste(p,(x,303))
    im.save(OUT/'morph_strip.png')
    print('Saved progression',flush=True)


def diagnostics(st):
    # One atlas pixel per image pixel. The corresponding unlit UV sample
    # on the right makes the narrow tip mask easier to locate on the bow.
    im=Image.new('RGB',(5400,2190),INK)
    header(im,'MATERIAL CHANNELS    /    PEAK DRAW','768 × 768 ATLAS     ·     4 PX / BB     ·     2 PX PADDING')
    names=['albedo','normal','height','roughness','metallic','emissive']
    q=st.geometry(SHOT,PEAK,[])
    camera=pbr.camera([-.28,-.13,1],q,950,820,1.03)
    mask,data=pbr.raster(q,camera,950,820)
    ix,iy=data[:,3:5].astype(int).T
    for k,name in enumerate(names):
        x,y=34+(k%3)*1786,207+(k//3)*975
        pic=Image.open(TEX/(name+'.png')).convert('RGB')
        title(im,(x+12,y+45),'%02d'%(k+1),51,'serial',BRASS)
        title(im,(x+90,y+40),name.upper(),44,'label',WHITE)
        tag=['sRGB','Tangent   +Y','Linear','Linear','Linear','RGB   /   10 fps'][k]
        title(im,(x+1740,y+40),tag,34,'sub',DUST,'rm')
        mat=Image.new('RGB',(1760,848),'#343f4e' if k!=5 else '#0b1019')
        mat.paste(pic,(32,40))
        layout=np.zeros((820,950,4),np.uint8)
        layout[mask,:3]=np.asarray(pic)[iy,ix]
        layout[mask,3]=255
        fig=Image.fromarray(layout)
        mat.paste(fig,(803,14),fig)
        im.paste(mat,(x,y+93))
    im.save(OUT/'pbr_channels_sheet.png')
    print('Saved channels',flush=True)


if __name__=='__main__':
    if '--movie' in sys.argv:
        movie()
    else:
        if '--preview' not in sys.argv:
            build()
        if '--asset-only' not in sys.argv:
            studio=Studio()
            hero(studio)
            showcase(studio)
            progression(studio)
            diagnostics(studio)
