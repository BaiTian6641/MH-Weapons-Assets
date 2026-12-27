#!/usr/bin/env python3
"""Limbo Llor • V3.1. Rebuild from the approved W1 project with NumPy and Pillow."""
import base64
from collections import Counter, defaultdict
from copy import copy, deepcopy
from functools import lru_cache
import io
import json
import math
from pathlib import Path
import shutil
import sys
import uuid

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "_inputs"))
import deai_mc_tex as tex
import preview_bbmodel_fast as fast
import preview_pbr as pbr

STEM = 'Gogmazios_IG'
MODEL = ROOT/'Model'/f'{STEM}.bbmodel'
TEXTURES, PREVIEW, VARIANTS = [ROOT/d for d in ('Textures','Preview','Variants')]
SIZE, PAD, PPU, FPS = 640, 2, 4, 24
BANK = 'sheathed_straight_idle'
DRAW = 'unsheathe_draw'
MARK = 'combat_twirl_and_mark'
FLY = 'kinsect_launch_harvest'
REST = 'perched_idle'
# All clip endpoints sample the opening phase of the eight-frame strip at 10 Hz.
LENGTHS = {BANK:96, DRAW:39, MARK:77, FLY:135, REST:96}
ELEMENTS = {
    'fire_blast':    '671510 a92310 d73912 f15a16 ff8a20 ffc158 fff2ba',
    'dragon_violet': '38103d 6e216c 9a369e c556dc e78afa f5baff fff0ff',
    'thunder_gold':  '513309 83520b b37c0e e1a818 f7cf3a ffe774 fff8cd',
    'ice_cyan':      '102f50 125379 147ca5 25abcc 54d8ef 98f4ff e5ffff',
    'poison_green':  '123314 225922 398331 53ae39 80d64f b6ee72 efffc2',
}
PRIMARY = 'fire_blast'
CHANNELS = (*tex.CHANNELS, 'mer', 'emissive_anim')
AXES = {'south':(0,1),'north':(0,1),'up':(0,2),'down':(0,2),'east':(2,1),'west':(2,1)}
# The split indigo ramp shifts into petrol at grazing edges of the shell.
tex.RECIPES.update(
    elytra=tex.Recipe('0b1020 111932 192949 223b5b 29516a 38657a 527e8a 34335b 285660',
                      (88,145),(89,143),45,(3,4)),
    smoked_wing=tex.Recipe('111426 191d35 25304a 32415b 435371 566784 718197 33324d',
                           (145,180),(12,38),44,(3,)),
)
ZERO = (0,0,0)


def uid(name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'limbo-llor/w2/'+name))


def index(doc):
    bones = {g['uuid']:g['name'] for g in doc['groups']}
    nodes, owner = {}, {}
    def visit(node):
        name = bones[node['uuid']]
        nodes[name] = node
        for child in node['children']:
            if isinstance(child, str):
                owner[child] = name
            else:
                visit(child)
    for node in doc['outliner']:
        visit(node)
    return nodes,owner


def rig():
    doc = json.loads(MODEL.with_name(STEM+'_W1.bbmodel').read_text())
    doc.update(animations=[], textures=[], resolution=dict(width=SIZE,height=SIZE))
    nodes,owner = index(doc)
    parts = {(owner[e['uuid']],e['name']):e for e in doc['elements']}

    def box(e, center, size):
        e['origin'] = list(center)
        for key,s in [('from',-1),('to',1)]:
            e[key] = np.round(np.array(center)+s*np.array(size)/2,6).tolist()

    def add(parent, template, name, center, size):
        e = deepcopy(template)
        e.update(name=name, uuid=uid(name),rotation=list(ZERO))
        box(e, center, size)
        doc['elements'].append(e)
        nodes[parent]['children'].append(e['uuid'])
        parts[parent,name] = e
        return e

    def drive(parent, bone, names):
        origin = parts[parent,names[0]]['origin']
        key = uid(bone)
        doc['groups'].append(dict(name=bone,uuid=key,origin=origin,rotation=list(ZERO),
                                  export=True,visibility=True,autouv=0,isOpen=False,locked=False))
        ids = [parts[parent,n]['uuid'] for n in names]
        children = nodes[parent]['children']
        for k in ids:
            children.remove(k)
        children.append(dict(uuid=key,children=ids))

    # Cold pilot rods remain on axis while the lit sleeves retract inside their grips.
    head, tail, tip = 'head_spiral','tail_spiral','pheromone_mark_nozzle'
    for grip,center,size in [('forward_grip',9.52,10.2),('aft_grip',-21.83,12.34)]:
        e = parts[grip,'covered_core']
        e['name'] = 'banked_core'
        box(e, (center,0,0),(size,.54,.54))
    rod = parts[head,'fire_blast_rod']
    box(rod,(8.08,0,0),(5.90,.91,.91))
    parts[head,'hot_lance']['rotation'] = [3,0,0]
    # Seat one half of each taper just inside its mate to remove coplanar shimmer.
    for e in (parts[head,'hot_flank_-1'],parts[tip,'mark_spike_-1']):
        e['from'][2] += .015
        e['to'][2] -= .015
    add(head,rod,'banked_lance',(15.14,0,0),(1.85,.31,.31))
    add(tip,rod,'banked_needle',(-28.46,0,0),(1.32,.31,.31))
    add(tip,rod,'pressure_front',(-25.99,0,0),(.62,.55,.55))
    drive(head,'neck_sleeve',['fire_blast_rod'])
    drive(head,'lance_sleeve',['hot_lance'])
    drive(head,'lance_point',['hot_flank_1','hot_flank_-1','hot_tip'])
    drive(tail,'tail_sleeve',['fire_blast_rod'])
    drive(tip,'nozzle_sleeve',['injector','mark_spike_-1','mark_spike_1','mark_point'])
    drive(tip,'mark_burst',['pressure_front'])

    for i in range(1,5):
        e = parts['abdomen',f'vent_{i}']
        x,y,z = e['origin']
        add('abdomen',e,f'banked_vent_{i}',(x,y+.078,z),(.34,.37,2.45))
    drive('abdomen','vent_bellows',[f'vent_{i}' for i in range(1,5)])
    for side,sign in [('l',-1),('r',1)]:
        drive('abdomen','spiracles_'+side,[f'spiracle_{sign}_{i}' for i in range(1,5)])
        drive('thorax','neck_seam_'+side,[f'collar_vent_{side}_{i}' for i in range(3)])
    return doc


def ease(f, a, b):
    t = np.clip((f-a)/(b-a),0.,1.)
    return t*t*(3-2*t)


def path(f,*stops):
    # Monotone cubic tangents carry speed through a sweep and stop at reversals.
    def velocity(i):
        if i==0 or i==len(stops)-1:
            return 0.
        (a,p),(b,q),(c,r)=stops[i-1:i+2]
        left=np.subtract(q,p)/(b-a)
        right=np.subtract(r,q)/(c-b)
        return np.where(left*right>0,np.sign(left)*np.minimum(abs(left),abs(right)),0.)
    for i,((a,p),(b,q)) in enumerate(zip(stops,stops[1:])):
        if f <= b:
            t=(f-a)/(b-a)
            tangent=(b-a)*t*(1-t)*((1-t)*velocity(i)-t*velocity(i+1))
            return np.array(p)+ease(f,a,b)*np.subtract(q,p)+tangent
    return np.array(stops[-1][1])


def pose(clip,f):
    """24 Hz exposures. Root translations are in model space, joint rotations are local."""
    values = {}
    def key(name, rotation=None, position=None):
        for channel,v in [('position',position),('rotation',rotation)]:
            if v is not None:
                values[name,channel] = tuple(round(float(x),6) for x in v)

    breath = math.sin(math.pi*f/LENGTHS[clip])**2
    pulse = math.sin(2*math.pi*f/LENGTHS[clip])**2
    cold = int(clip==BANK)
    pop = airborne = opening = sweep = flap = hover = 0.
    rod = point = nozzle = seam = 1-cold
    angle = shift = bug_position = bug_rotation = ZERO
    if clip == BANK:
        shift = (0,1+.19*breath,-6.5)
        angle = (1.4*breath,0,-35-.7*breath)
    elif clip == DRAW:
        # Lift from the shoulder, clear the back and settle the entire pole in the hand.
        angle = path(f,(0,(0,0,-35)),(6,(-9,1,-40)),(16,(6,-3,-16)),
                     (22,(0,0,2)),(33,ZERO))
        shift = path(f,(0,(0,1,-6.5)),(6,(-1.3,2.85,-6.9)),(18,(1.6,1.2,-2.3)),
                     (23,(.7,.3,0)),(34,ZERO))
        rod,point = ease(f,8,18),ease(f,14,23)
        nozzle,seam = ease(f,13,22),ease(f,17,28)
    elif clip == MARK:
        # Take the weapon behind the forearm before sweeping through the vertical.
        angle = path(f,(0,ZERO),(8,(13,0,5)),(17,(-14,0,-8)),(23,(-6,0,-6)),
                     (32,(34,0,-89)),(41,(18,0,-184)),(47,(5,0,-177)),
                     (54,(-21,0,-171)),(62,(-12,0,-48)),(68,(1,0,2)),(72,ZERO))
        shift = path(f,(0,ZERO),(8,(-3,1,-9)),(16,(8.8,.8,-10)),(20,(8,1,-10)),
                     (26,(-1,1.6,-11)),(39,(0,2,-11)),(47,(5.8,1.3,-10)),
                     (53,(3,.7,-11)),(65,(-1,1,-10)),(72,ZERO))
        pop = ease(f,42,47)*(1-ease(f,48,54))
    elif clip == FLY:
        shift = path(f,(0,ZERO),(12,(0,1.7,-10.6)),(32,(2,1,-10.6)),(61,(4,-1,-8)),
                     (97,(0,1.2,-10.6)),(112,(0,1.7,-10.6)),(120,ZERO))
        angle = path(f,(0,ZERO),(20,(7,0,4)),(54,(-8,0,-5)),(92,(6,0,2)),(120,ZERO))
        opening = ease(f,4,13)*(1-ease(f,108,117))
        sweep = ease(f,10,18)*(1-ease(f,101,110))
        airborne = ease(f,18,25)*(1-ease(f,94,102))
        hover = ease(f,15,20)*(1-ease(f,100,106))
        flap = hover*(31*math.cos(math.pi*(f-20)/2)-5)
        bug_position = path(f,(0,ZERO),(16,ZERO),(26,(3,11.5,6)),(36,(10,15,10)),
                            (47,(29,15,11)),(52,(34,14,12)),(80,(34,14,12)),
                            (88,(15,15,11)),(97,(1.1,5.3,3)),(105,ZERO))
        # A banked circuit just above the points. Tangent, roll and jaw lead the return.
        lap = 2*math.pi*ease(f,52,80)
        bug_position = bug_position + [5.4*math.sin(lap),3.25*(1-math.cos(lap)),2.9*math.sin(lap)]
        bug_rotation = path(f,(0,ZERO),(16,ZERO),(25,(-8,-14,13)),(40,(8,-4,-9)),
                            (52,(-22,12,5)),(60,(-31,-12,14)),(70,(29,31,-12)),
                            (76,(19,-32,4)),(82,(9,-161,-5)),(89,(-6,-175,8)),
                            (96,(-8,-56,-7)),(101,(0,-4,-2)),(105,ZERO))
    elif clip == REST:
        shift = (.13*pulse,.32*breath,-.23*breath)
        angle = (2.5*breath,-.6*breath,.65*breath)

    key('glaive_root',angle,shift)
    key('kinsect_root',bug_rotation,bug_position)
    key('neck_sleeve',position=(-6.12*(1-rod),0,0))
    key('lance_sleeve',position=(-9.66*(1-point),0,0))
    key('lance_point',position=(-12.06*(1-point),0,0))
    key('tail_sleeve',position=(12.24*(1-nozzle),0,0))
    key('nozzle_sleeve',position=(14.1*(1-nozzle)-.30*pop,0,0))
    key('mark_burst',position=(-3.87*pop,0,0))
    key('vent_bellows',position=(0,.86*(1-seam)-seam*(.082*pulse+.056*airborne),0))
    key('head',(0,0,2*breath-4*airborne))
    for s,side in [(-1,'l'),(1,'r')]:
        key('spiracles_'+side,position=(0,.73*(1-seam),s*(.077*seam*pulse-.57*(1-seam))))
        key('neck_seam_'+side,position=(-.42*(1-seam),-.64*(1-seam),-s*.24*(1-seam)))
        key('elytron_'+side,(0,s*29*opening,-39*opening))
        key('wing_'+side,(s*flap,0,0))
        key('sweep_'+side,(0,s*(92*sweep+4*hover*math.sin(math.pi*f/2)),0))
        key('fan_'+side,(0,-176*s*ease(sweep,.22,1),0))
        key('mandible_'+side,(0,-s*(3.7*breath+6*airborne+5*pop),1.8*pulse))
        key('antenna_'+side,(0,-s*(4*pulse+7*airborne),3*breath-11*airborne))
        for label,tilt in [('fore',-18),('mid',-31),('hind',-38)]:
            key(label+'_leg_'+side,(s*11*airborne,0,tilt*airborne))
    return values


def animate(doc):
    nodes,_ = index(doc)
    for clip,last in LENGTHS.items():
        frames = [pose(clip,i) for i in range(last+1)]
        animators = {}
        for name,channel in frames[0]:
            track = [frame[name,channel] for frame in frames]
            if all(v==ZERO for v in track):
                continue
            bone = nodes[name]['uuid']
            target = animators.setdefault(bone,dict(name=name,type='bone',keyframes=[]))
            for i,v in enumerate(track):
                if 0<i<last and track[i-1]==v==track[i+1]:
                    continue
                data = dict(zip('xyz',map(str,v)))
                target['keyframes'].append(dict(uuid=uid(f'{clip}/{name}/{channel}/{i}'),time=i/FPS,
                                                 channel=channel, interpolation='linear',data_points=[data]))
        doc['animations'].append(dict(name=clip,uuid=uid(clip),snapping=FPS,override=True,
                                      length=last/FPS,loop='hold' if clip==DRAW else 'loop',
                                      animators=animators))


def surface(part,name,side,chip):
    if name.startswith('banked'):
        return 'pilot'
    if name.startswith('eye_') or name.startswith('clasp_'):
        return 'tarnished_gold'
    if chip==5:
        return 'radiant'
    if name.startswith(('lining_','strap_','bound_hide_')):
        return 'charred_leather'
    if name.startswith('ribbon_'):
        return 'oiled_iron' if side in ('north','down') else 'abyss_indigo'
    if part.startswith(('blade_','crescent_')):
        return 'abyss_indigo'
    if '_leg_' in part or part.startswith('mandible_') or part=='hinge_pin':
        return 'oiled_iron'
    if part.startswith('elytron_') and name not in ('suture','suture_end','outer_lip','tail_lip'):
        return 'elytra'
    if part.startswith(('fan_','sweep_')):
        return 'oiled_iron' if name in ('costa','outer_margin','humeral_plate') else 'smoked_wing'
    if chip==4:
        return 'tarnished_gold'
    if part in ('head','thorax','abdomen','tail_spiral','pheromone_mark_nozzle') and chip in (1,2):
        return 'abyss_indigo'
    return 'oiled_iron'


# Stroke stations are measured along each polished face, with the first row at the spine.
# Long sweeps, a split returning line and a shorter hooked pool form the folded steel.
GRAIN = [
    [(0,.53),(.20,.47),(.38,.20),(.56,.25),(.78,.57),(1,.64)],
    [(0,.61),(.17,.40),(.35,.48),(.62,.70),(.78,.54),(.93,.26),(1,.26)],
    [(0,.27),(.25,.34),(.46,.62),(.55,.64),(.72,.36),(1,.29)],
    [(0,.68),(.24,.56),(.44,.23),(.66,.25),(.85,.42),(1,.31)],
]
BEVEL = ('cutting_', 'rim_', 'tip','horn_tip','ridge','tooth')
DARK = ('inside_', 'brow', 'armpit', 'concave_', 'under_claw', 'heel','hook')


def stroke(b, stations, pigment, level, width=1, offset=0):
    xx,yy = np.array(stations).T
    x = (np.arange(b.w)+.5)/b.w
    y = np.clip(np.floor(np.interp(x,xx,yy)*b.h).astype(int),0,b.h-1)+offset
    active = (x>=xx[0])&(x<=xx[-1])
    b.dab(active & (b.y>=y) & (b.y<y+width),pigment,level)


def steel(b, name, side, seed):
    edge = name.startswith(BEVEL)
    shadow = name.startswith(DARK)
    ribbon = name.startswith('ribbon')
    tone = 4 if edge else 2 if shadow else 3
    tone -= int(side in ('down','east','west') and not edge)
    b.tone[:] = tone
    grain = GRAIN[seed%4]
    # Inner troughs double back beneath the cutting plane.
    if b.h>=3:
        b.dab(b.y>=.66*b.h,max(1,tone-1),125)
        stroke(b,grain,max(1,tone-1),123)
        stroke(b,grain,min(5,tone+1),133,offset=-1)
        if b.w>=10:
            stroke(b,[(.04,.52),(.26,.65),(.51,.86),(.74,.76)],tone,130)
            stroke(b,[(.34,.85),(.58,.67),(.67,.68),(.80,.84)],max(1,tone-1),124)
        if b.h>=5:
            stroke(b,[(.15,.78),(.41,.50),(.6,.37),(.78,.40),(.94,.56)],tone+1,132)
    elif b.h==2:
        b.dab(b.y==1,max(1,tone-1),125)
        b.dab(b.y==0,tone,131)
    if b.w>=4:
        start = (.04,.22,.36,.1)[seed%4]
        stroke(b,[(start,0),(min(1,start+.47),0)],min(6,tone+1),133)
    if ribbon:
        b.dab(b.y==b.h-1,2,124)
        if b.h>=3:
            b.dab(b.y==0,4,132)
    elif edge and b.w>=9:
        stroke(b,[(.06,0),(.32,0)],6,135)
        stroke(b,[(.81,0),(.995,0)],5,133)


def shell(b,name):
    # A single oil highlight travels from the shoulder over the long split in the cases.
    crown = name in ('crest','crest_tip','haunch','haunch_tip')
    b.tone[:] = 3 if crown else 2
    if b.h>=2:
        b.dab(b.v>.68,1 if not crown else 2,125)
        stroke(b,[(0,.52),(.30,.24),(.70,.22),(1,.43)],4 if crown else 3,132)
    if b.w>=5:
        stroke(b,[(.03,.72),(.31,.55),(.62,.60),(.77,.73)],7,127)
        stroke(b,[(.15,.43),(.44,.20),(.76,.26),(.96,.40)],8,131)
        if b.w>=9:
            stroke(b,[(.37,.17),(.64,.15)],6 if crown else 5,134)
            stroke(b,[(.12,.40),(.39,.30)],4,132,offset=1)
    if b.h>=4:
        b.dab((b.u>.60)&(b.v>.8),1,124)


def wing(b,name):
    b.tone[:] = 3
    if name in ('radius','radial_fold'):
        b.tone[:] = 2
        stroke(b,[(.15,.2),(.73,.2)],4,131)
        return
    b.dab(b.v>.68,7,126)
    stroke(b,[(0,.14),(.42,.27),(.73,.40),(1,.46)],2,131)
    if b.h>=4:
        stroke(b,[(.42,.28),(.67,.64),(.79,.92)],2,130)
        stroke(b,[(.65,.19),(.82,.25),(.97,.30)],4,128)
        stroke(b,[(0,.79),(.18,.61),(.31,.28)],2,130)


def hardware(b,mat,name,side,seed):
    leather = mat=='charred_leather'
    gold = mat=='tarnished_gold'
    tone = (3 if side in ('up','south','north') else 2) if gold else 2
    if leather:
        tone = 3 if name.startswith('bound_') and seed%5 in (0,3) else 2
    b.tone[:] = tone
    if b.h>=3:
        b.dab((b.v>.68)&(b.u>.21),max(1,tone-1),125)
    if b.h>=2:
        b.dab(b.y==0,tone+1,131 if not leather else 130)
    if b.w>=5:
        v = .14 if not leather else .39
        start = (.26,.10,.07,.35)[seed%4]
        stroke(b,[(start,v),(start+.29,v),(start+.47,max(v-.21,0))],
               min(5,tone+(1 if leather else 2)),133 if not leather else 130)
        if b.h>=4:
            stroke(b,[(.18,.86),(.36,.61),(.58,.59)],1 if not gold else 2,123)
        if leather and b.w>=10 and b.h>=4:
            stroke(b,[(.56,.56),(.70,.49),(.93,.22)],3,131)
            stroke(b,[(.55,.65),(.66,.61),(.87,.48)],1,124)
    if gold and b.w>=4:
        stroke(b,[(.08,.08),(.58,.08)],5,134)


def energy(b,name,mat,seed):
    # The long white seam is broken where the molten material rolls under a lip.
    b.tone[:] = 3
    if name=='pressure_front':
        b.tone[:]=6
    elif name.startswith(('vent_', 'spiracle_', 'collar_')):
        b.tone[:] = 3 if 'collar' in name else 4
        if b.w>=4:
            stroke(b,[(.2,.46),(.77,.54)],5,130)
            b.dab(b.u<.18,2,126)
    elif b.h>=2:
        b.dab(b.v>.66,2,126)
        b.dab(b.v<.34,4,130)
        curve = [(.0,.6),(.16,.4),(.36,.26),(.68,.5),(.81,.62),(1,.42)]
        stroke(b,curve,5,132)
        if b.w>=7:
            stroke(b,[(.17,.38),(.38,.29),(.53,.42)],6,133)
            stroke(b,[(.21,.9),(.41,.84),(.65,.91)],1,124)
    elif b.w>=4:
        b.dab((b.u>.24)&(b.u<.8),5,131)
    if name in ('fire_blast_rod','hot_lance','injector') and b.w>=6:
        # Long uninterrupted heat strikes must survive on a three-texel rod.
        b.dab((b.y==b.h//2)&(b.u>.28)&(b.u<.76),6,134)
        b.dab((b.y==b.h-1)&(b.u>.7),2,125)
    if mat=='pilot':
        b.tone[:] = np.clip(b.tone,1,4)


def painted(mat,name,side,seed,w,h):
    vertical = h>w and not name.startswith('ribbon_')
    b = tex.Brush(h,w,side,seed) if vertical else tex.Brush(w,h,side,seed)
    if mat=='abyss_indigo':
        steel(b,name,side,seed)
    elif mat=='elytra':
        shell(b,name)
    elif mat=='smoked_wing':
        wing(b,name)
    elif mat in ('pilot','radiant'):
        energy(b,name,mat,seed)
    else:
        hardware(b,mat,name,side,seed)
    if vertical:
        b.tone,b.height=b.tone.T.copy(),b.height.T.copy()
    tex.cluster(b.tone,b.height)
    if mat not in tex.EMISSIVES:
        steps=tex.RECIPES[mat].steps[b.tone]
        center=int(np.bincount(steps.ravel()).argmax())
        if np.mean(abs(steps-center)<=1)<.55:
            b.tone[:] = np.clip(steps, max(0,center-1),min(6,center+1))
        if mat=='charred_leather' and b.tone.max()<2:
            b.tone[:]=2
    tile=b.finish(mat)
    return tile, b.tone.copy()


def ramp(element):
    tex.RECIPES['radiant']=tex.Recipe(ELEMENTS[element],(98,124),(0,0),100)
    pilot = (tex.RECIPES['radiant'].palette*.34).round().astype(np.uint8)
    tex.RECIPES['pilot']=tex.Recipe(' '.join(row.tobytes().hex() for row in pilot),(108,132),(0,0),100)
    tex.EMISSIVES.update(('pilot','radiant'))


def layout(doc):
    ramp(PRIMARY)
    _,owners=index(doc)
    islands,uvs,inks={}, {}, {}
    for i,e in enumerate(doc['elements']):
        part,name = owners[e['uuid']],e['name']
        dims = np.maximum(1,np.floor(np.subtract(e['to'],e['from'])*PPU+.5)).astype(int)
        for j,(side,(a,b)) in enumerate(AXES.items()):
            face=e['faces'][side]
            mat=surface(part,name,side,face['texture'])
            key = part+'/'+name+'/'+side
            tile,codes=painted(mat,name,side,7*i+j,int(dims[a]),int(dims[b]))
            islands[key]=tile
            uvs[key]=face
            if mat in tex.EMISSIVES:
                inks[key]=codes
    # Identical shelf heights and an empty two-pixel gutter beyond the edge extension.
    x=y=row=1
    for k,tile in sorted(islands.items(),key=lambda pair:pair[1].size[::-1],reverse=True):
        w,h = tile.size
        if x+w+2*PAD>=SIZE:
            x,y=1,y+row
            row=0
        u,v = x+PAD,y+PAD
        assert v+h+PAD<SIZE
        rect=[u,v,u+w,v+h]
        uvs[k].update(uv=rect, texture=4 if k in inks else 0)
        uvs[k]=rect
        x+=w+2*PAD+2
        row=max(row,h+2*PAD+2)
    assert len(islands)==6*len(doc['elements'])
    return islands,uvs,inks


def palettes(islands,inks,element):
    ramp(element)
    for key,codes in inks.items():
        tile=islands[key]
        rgb=tex.RECIPES[tile.material].palette[codes]
        tile.maps['albedo'][...,:3]=rgb
        strength=.78 if tile.material=='pilot' else 1.
        tile.maps['emissive']=np.rint(rgb*strength).astype(np.uint8)


def atlas(islands,uvs):
    base = dict(albedo=(17,20,30,255),normal=(128,128,255),height=128,
                metallic=0,roughness=155,emissive=(0,0,0))
    maps={k:np.full((SIZE,SIZE)+np.shape(v),v,np.uint8) for k,v in base.items()}
    zones=np.zeros((SIZE,SIZE),np.uint8)
    for k,t in islands.items():
        u,v,x,y=uvs[k]
        patch=np.s_[v-PAD:y+PAD,u-PAD:x+PAD]
        for channel,arr in t.maps.items():
            pad=[(PAD,PAD)]*2+[(0,0)]*(arr.ndim-2)
            maps[channel][patch]=np.pad(arr,pad,mode='edge')
        if t.material in tex.EMISSIVES:
            zones[patch] = (1 if t.material=='pilot' else 2 if 'vent' in k or 'spiracle' in k
                            else 3 if 'nozzle' in k or 'mark_' in k else 4)
    maps['mer']=np.dstack((maps['metallic'],maps['emissive'].max(2),maps['roughness']))
    # Cyclic 10 fps. The stagger lets the amber abdominal slits breathe separately.
    response=np.array([[0,1,.94,.85,.80],[0,.97,.84,.92,.87],[0,.92,.73,1,.95],
                       [0,.87,.66,.93,1],[0,.83,.69,.86,.97],[0,.86,.78,.8,.91],
                       [0,.91,.91,.77,.83],[0,.97,1,.8,.78]],dtype=np.float32)
    maps['emissive_anim']=np.concatenate([np.rint(maps['emissive']*v[zones,None]).astype(np.uint8)
                                           for v in response])
    return maps,zones


def model_path(element):
    return VARIANTS/f'{STEM}_{element}.bbmodel'


def directory(element):
    return TEXTURES/'Variants'/element


def readmaps(folder):
    return {k:np.array(Image.open(folder/(k+'.png'))) for k in CHANNELS}


def embed(doc,element,maps):
    doc.update(name='Limbo Llor • '+element,model_identifier='limbo_llor_'+element,
               textures=[],texture_groups=[])
    for group in ('Oil iron and indigo','Core and vents'):
        doc['texture_groups'].append(dict(name=group,uuid=uid(group),is_material=True,material_config={}))
    def insert(name,channel,data,animated):
        buf=io.BytesIO()
        Image.fromarray(data).save(buf,format='PNG')
        t=dict(name=name+'.png',uuid=uid(name),id=str(len(doc['textures'])),path='',
               internal=True,visible=True,file_format='png',pbr_channel=channel,
               width=SIZE,height=len(data),uv_width=SIZE,uv_height=SIZE,
               group=doc['texture_groups'][int(animated)]['uuid'],
               render_mode='emissive' if name=='emissive_anim' else 'default',
               source='data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode())
        if animated:
            t.update(fps=10,frame_time=2,frame_order_type='loop',frame_interpolate=False)
        doc['textures'].append(t)
    for k,ch in [('albedo','color'),('normal','normal'),('height','height'),('mer','mer')]:
        insert(k,ch,maps[k],False)
    strip=maps['emissive_anim']
    # Texture preview reads inverse alpha as emission strength. MER drives Material view.
    alpha=np.where(strip.any(2),32,255).astype(np.uint8)
    insert('emissive_anim','color',np.dstack((strip,alpha)),True)
    for channel,neutral in [('normal',[128,128,255]),('height',128),('mer',[0,0,155])]:
        a=maps[channel].copy()
        a[~maps['emissive'].any(2)]=neutral
        out=np.concatenate([a]*8)
        if channel=='mer':
            out[...,1]=strip.max(2)
        insert('core_'+channel,channel,out,True)
    model_path(element).write_text(json.dumps(doc,separators=(',',':'))+'\n',encoding='utf8')


def rigid_pole(doc):
    """Retain V3 atlas slots for every surviving face. Remove only the W1 joint assembly."""
    nodes,owners=index(doc)
    obsolete={'fold_joint','hinge_pin'}
    removed=set()
    parts={}
    for e in doc['elements']:
        part,name=owners[e['uuid']],e['name']
        parts[part,name]=e
        if part=='hinge_pin' or (part in ('forward_grip','aft_grip') and name.startswith(('knuckle_','lock_'))):
            removed.add(e['uuid'])
    root=nodes['glaive_root']
    root['children']=[n for n in root['children'] if n not in [nodes[k] for k in obsolete]]
    root['children'].extend(nodes['fold_joint']['children'])
    doc['groups']=[g for g in doc['groups'] if g['name'] not in obsolete]
    doc['elements']=[e for e in doc['elements'] if e['uuid'] not in removed]
    # Both flush runs and their chamfers belong directly to the pole. No joint pivot.
    for part,end in [('aft_grip','to'),('forward_grip','from')]:
        branch=nodes[part]
        for name in ('shaft','grip_chamfer'):
            e=parts[part,name]
            e[end][0]=-1.25
            e['origin'][0]=round((e['from'][0]+e['to'][0])/2,6)
            root['children'].append(e['uuid'])
        branch['children']=[k for k in branch['children'] if k not in removed and k not in root['children']]

    # The dim pilot defines the permanent butt. The pressure pulse still travels
    # its full keyed stroke, ending just inside the fixed silhouette.
    def move_x(e,dx):
        for key in ('from','to','origin'):
            e[key][0]+=dx

    blade=parts['blade_upper','tip']
    half=np.subtract(blade['to'],blade['from'])/2
    front=blade['origin'][0]+abs(fast.matrix_zyx(*blade['rotation'])[0])@half
    pilot=parts['pheromone_mark_nozzle','banked_needle']
    # A slight bevel keeps the dim pilot below the lit face without coplanar flicker.
    pilot['rotation'][1]=1.
    half=np.subtract(pilot['to'],pilot['from'])/2
    extent=abs(fast.matrix_zyx(*pilot['rotation'])[0])@half
    move_x(pilot,front-60.0+extent-pilot['origin'][0])
    move_x(parts['aft_grip','banked_core'],-.81)
    # The cap ignites with the core. The moving pressure sleeve cannot extend the pole.
    cap=parts['nozzle_sleeve','mark_point']['uuid']
    nodes['nozzle_sleeve']['children'].remove(cap)
    nodes['tail_sleeve']['children'].append(cap)
    pulse=parts['mark_burst','pressure_front']
    pulse['from'][0]=-26.12
    pulse['origin'][0]=-25.90


def shaft_audit(scene):
    """Measure world-space corners from every saved frame, including both endpoints."""
    pole=subject(scene,GLAIVE)
    def ordered(items):
        for n in items:
            if isinstance(n,str):
                yield n
            else:
                yield from ordered(n['children'])
    ids=list(ordered(pole.bb['outliner']))
    shafts=[j for j,k in enumerate(ids) if pole.elements[k]['name']=='shaft']
    shafts.sort(key=lambda j:pole.elements[ids[j]]['origin'][0])
    assert len(shafts)==2
    frames={}
    for clip,last in LENGTHS.items():
        spans=[]
        bends=[]
        for frame in range(last+1):
            _,points=pole.collect_quads(clip,frame/FPS)
            blocks=points.reshape(-1,8,3)
            a,b=blocks[shafts]
            # Independent end-face centers expose both a kink and any center separation.
            near,join_a=a[::2].mean(0),a[1::2].mean(0)
            join_b,far=b[::2].mean(0),b[1::2].mean(0)
            left,right=join_a-near,far-join_b
            bend=math.degrees(math.atan2(np.linalg.norm(np.cross(left,right)),left@right))
            axis=(far-near)/np.linalg.norm(far-near)
            length=float(np.ptp(points@axis))
            assert np.linalg.norm(join_a-join_b)<1e-9 and bend<1e-9, (clip,frame,bend)
            assert abs(length-60.)<1e-9, (clip,frame,length)
            spans.append(length)
            bends.append(bend)
        frames[clip]=dict(frames=last+1,max_bend_deg=round(max(bends),9),
                          min_len=round(min(spans),9),max_len=round(max(spans),9))
    return dict(frames_checked=sum(t['frames'] for t in frames.values()),clips=frames,
                max_bend_deg=max(t['max_bend_deg'] for t in frames.values()),
                max_length_change_bb=max(t['max_len'] for t in frames.values())-
                                     min(t['min_len'] for t in frames.values()),
                drawn_len=frames[REST]['max_len'],sheathed_len=frames[BANK]['max_len'])


def measure_motion(scene):
    endpoints={}
    for clip,last in LENGTHS.items():
        endpoints[clip]=[scene.collect_quads(clip,i/FPS)[1] for i in (0,last)]
    pairs=[(BANK,BANK),(BANK,DRAW),(DRAW,REST),(DRAW,MARK),(DRAW,FLY)]
    pairs.extend((a,b) for a in (REST,MARK,FLY) for b in (REST,MARK,FLY))
    errors={a+' -> '+b:float(np.linalg.norm(endpoints[a][1]-endpoints[b][0],axis=1).max())
            for a,b in pairs}
    maxi=max(errors.values())
    assert maxi<=1e-6
    phases={k:int(last*10/FPS)%8 for k,last in LENGTHS.items()}
    assert not any(phases.values())
    channels=Counter(k['channel'] for clip in scene.bb['animations']
                     for tr in clip['animators'].values() for k in tr['keyframes'])
    assert channels['scale']==0
    return dict(fps=FPS,last_frames=LENGTHS,endpoint_flipbook_phase=phases,scale_channels=channels['scale'],keys=dict(channels),
                maximum_join_error_bb=maxi,joins_bb=errors)


def verify_maps(islands,uvs,inks,maps,zones,reference):
    report=tex.audit_deai_textures(islands,uvs=uvs,atlas={k:maps[k] for k in tex.CHANNELS})
    calm=[v for v in report['materials'].values() if 'quiet_pct' in v]
    report['min_face_quiet_pct']=min(t['min_face_quiet_pct'] for t in calm)
    assert report['min_face_quiet_pct']>=55
    quiet=body=0
    allowed=np.zeros_like(zones,dtype=bool)
    for k,t in islands.items():
        u,v,x,y=uvs[k]
        if k in inks:
            assert k.split('/')[0] in {'forward_grip','aft_grip','head_spiral','pheromone_mark_nozzle',
                      'neck_sleeve','lance_sleeve','lance_point','tail_sleeve','nozzle_sleeve',
                      'mark_burst','abdomen','vent_bellows','spiracles_l','spiracles_r','neck_seam_l','neck_seam_r'}
            allowed[v-PAD:y+PAD,u-PAD:x+PAD]=True
        else:
            recipe=tex.RECIPES[t.material]
            c=tex._rgb_key(t.maps['albedo'])
            values=recipe.steps[(c[...,None]==tex._rgb_key(recipe.palette)).argmax(2)]
            primary=np.bincount(values.ravel()).argmax()
            quiet+=int((abs(values-primary)<=1).sum())
            body+=values.size
        assert tex.pixel_defects(maps['mer'][v:y,u:x],'mer')==(0,0)
    report['quiet_pct']=round(100*quiet/body,4)
    assert np.array_equal(allowed,zones!=0)
    strip=maps['emissive_anim'].reshape(8,SIZE,SIZE,3)
    assert tex.pixel_defects(maps['emissive_anim'],'emissive')==(0,0)
    assert tex.pixel_defects(maps['mer'],'mer')==(0,0)
    for key in inks:
        u,v,x,y=uvs[key]
        for frame in strip:
            assert tex.pixel_defects(frame[v:y,u:x],'emissive')==(0,0)
    assert np.array_equal(maps['mer'],np.dstack((maps['metallic'],maps['emissive'].max(2),maps['roughness'])))
    leaks=int(np.count_nonzero(maps['emissive'][~allowed]))+int(np.count_nonzero(strip[:,~allowed]))
    assert leaks==0
    assert np.array_equal(allowed,reference['emissive'].any(2))
    changed={}
    for k,a in maps.items():
        test=a!=reference[k]
        if k=='emissive_anim':
            test=test.reshape(8,SIZE,SIZE,3)[:,~allowed]
        elif k not in ('metallic','normal','roughness','height'):
            test=test[~allowed]
        changed[k]=int(np.count_nonzero(test))
    assert not any(changed.values())
    return report,dict(chassis_pixel_diff=sum(changed.values()),differences=changed,
                       emission_leaks=leaks,mask_texels_with_padding=int(allowed.sum()),
                       emissive_faces=len(inks),strip_checkers=0,strip_orphans=0,
                       quiet_pct=report['quiet_pct'],min_face_quiet_pct=report['min_face_quiet_pct'],
                       checkers=report['checkers'],orphans=report['orphans'])


def ember_views(scene,zones,maps):
    # Measure visible surface texels, so bright moving surfaces inside the grips are excluded.
    output={}
    for roots in (GLAIVE,BUG):
        quads,_=subject(scene,roots).collect_quads(BANK)
        visible=hot=peak=0
        for d in [(.1,.1,1),(-.1,.2,-1),(0,-1,.24),(.1,1,.2),(1,.2,.2),(-1,.2,.2)]:
            _,hits=pbr.raster(quads,pbr.camera(d,quads,640,400,1.06),640,400)
            u,v=hits[:,3:5].astype(int).T
            hot+=int(np.count_nonzero(zones[v,u]>1))
            visible+=int(np.count_nonzero(zones[v,u]==1))
            peak=max(peak,int(maps['emissive'][v,u].max()))
        assert visible and hot==0
        output[roots[0]]=dict(views=6,bright_samples=hot,ember_peak_8bit=peak)
    return output


def dimensions(scene):
    results={}
    for name,roots,clip,frame in [('drawn',GLAIVE,REST,0),('sheathed',GLAIVE,BANK,0),
                                  ('perched',BUG,REST,0),('cuff',('wrist_cuff',),REST,0),
                                  ('flight_f33',BUG,FLY,33)]:
        _,points=subject(scene,roots).collect_quads(clip,frame/FPS)
        results[name]=dict(cubes=len(points)//8,xyz=np.ptp(points,axis=0).round(4).tolist())
    return results


def export():
    for folder in (VARIANTS,TEXTURES,PREVIEW):
        folder.mkdir(exist_ok=True)
    doc=rig()
    animate(doc)
    islands,uvs,inks=layout(doc)
    rigid_pole(doc)
    occupied={tuple(f['uv']) for e in doc['elements'] for f in e['faces'].values()}
    used={k:v for k,v in islands.items() if tuple(uvs[k]) in occupied}
    live_uvs={k:uvs[k] for k in used}
    reference=None
    variants={}
    for el in ELEMENTS:
        palettes(islands,inks,el)
        maps,zones=atlas(islands,uvs)
        dest=directory(el)
        dest.mkdir(parents=True,exist_ok=True)
        for k,a in maps.items():
            tex.save_channel(dest/(k+'.png'),'emissive' if k=='emissive_anim' else k,a)
        maps=readmaps(dest)
        if reference is None:
            reference=maps
        stats,variants[el]=verify_maps(used,live_uvs,inks,maps,zones,reference)
        embed(doc,el,maps)
        scene=fast.BBScene(model_path(el))
        assert np.array_equal(scene.textures[0]['arr'],maps['albedo'])
        assert np.array_equal(scene.textures[4]['arr'][...,:3],maps['emissive_anim'])
        assert np.array_equal(scene.textures[7]['arr'][...,1],maps['emissive_anim'].max(2))
        if el==PRIMARY:
            for k in CHANNELS:
                shutil.copyfile(dest/(k+'.png'),TEXTURES/(k+'.png'))
            shutil.copyfile(model_path(el),MODEL)
            primary=fast.BBScene(MODEL)
            report=stats
            report['sheathed_exposure']=ember_views(primary,zones,maps)
            report['dimensions_bb']=dimensions(primary)
            report['straight_shaft']=shaft_audit(primary)
        for key in ['elements','outliner','groups','animations','resolution']:
            assert primary.bb[key]==scene.bb[key]
        print(el,variants[el],flush=True)
    sizes=np.array([np.subtract(e['to'],e['from']) for e in doc['elements']])
    report.update(cubes=len(primary.elements),bones=len(primary.groups),meshes=len(doc['elements'])-len(primary.elements),
                  min_dimension_bb=round(float(sizes.min()),5),padding_px=PAD,gutter_px=2,px_per_bb=PPU,
                  variant_chassis_diff_pixels=max(v['chassis_pixel_diff'] for v in variants.values()),
                  emission_leaks=max(v['emission_leaks'] for v in variants.values()),
                  variants=variants,animation=measure_motion(primary),emission_frames=8,emission_fps=10)
    assert len(primary.elements)==len(doc['elements']) and len(live_uvs)==6*len(primary.elements)
    (PREVIEW/'deai_metrics.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report['cubes'],report['bones'],report['animation'],flush=True)
    return report


@lru_cache(maxsize=3)
def project(element):
    return fast.BBScene(model_path(element)),readmaps(directory(element))


def subject(scene,roots):
    if not roots:
        return scene
    def subset(tree):
        for node in tree:
            if not isinstance(node,dict):
                if scene.elements[node]['name'] in roots:
                    yield node
                continue
            if scene.groups[node['uuid']]['name'] in roots:
                yield node
            else:
                sub=list(subset(node['children']))
                if sub:
                    yield dict(node,children=sub)
    result=copy(scene)
    result.bb=dict(scene.bb,outliner=list(subset(scene.bb['outliner'])))
    return result


GLAIVE=('glaive_root',)
BUG=('kinsect_root',)
PERCH=BUG+('wrist_cuff',)
HEAD=('head_spiral',)
TAIL=('tail_spiral',)


def shot(size,roots=(),view=(.5,.4,1),clip=REST,f=0,el=PRIMARY,margin=1.05,roll=0,phase=None):
    """Orthographic material proof using the exported UVs, animation and texture frames."""
    w,h=size
    scene,maps=project(el)
    q,_=subject(scene,roots).collect_quads(clip,f/FPS)
    if roll:
        rotation=fast.matrix_zyx(0,0,roll)
        q=[(v@rotation.T,uv,idx) for v,uv,idx in q]
    camera=pbr.camera(view,q,w,h,margin)
    mask,hits=pbr.raster(q,camera,w,h)
    index=int(f*10/FPS)%8 if phase is None else phase
    energy=maps['emissive_anim'][SIZE*index:SIZE*(index+1)]
    light,emission=pbr.shade(q,hits,camera[0][:,2],dict(maps,emissive=energy),np.array([0,1.e6,0]))
    # The strip is already an sRGB radiance design. Preserve its dark reds and pale cores.
    body=light-1.55*emission
    body=body/(1+body*1.22)
    encoded=np.where(body<=.0031308,body*12.92,1.055*np.maximum(body,0)**(1/2.4)-.055)
    u,v=hits[:,3:5].astype(int).T
    lit=emission.any(1)
    radiance=energy[v[lit],u[lit]]/255
    encoded[lit]=np.clip(radiance*1.13,0,1)
    # Only the empty field receives the halo. Do not tint a single chassis texel.
    haze=np.zeros((h,w,3),dtype=np.uint8)
    haze[mask]=np.uint8(np.minimum(emission*255,255))
    rgba=np.zeros((h,w,4),dtype=np.uint8)
    rgba[mask,:3]=np.clip(np.rint(encoded*255),0,255).astype(np.uint8)
    rgba[mask,3]=255
    image=Image.fromarray(rgba)
    image.info['light']=Image.fromarray(haze)
    return image


def field(size,base=(64,73,91),lift=(100,108,112)):
    w,h=size
    y,x=np.ogrid[:h,:w]
    t=np.exp(-2.75*((x/w-.56)**2+(y/h-.41)**2)).astype(np.float32)
    return Image.fromarray(np.stack([(a+b*t).round().astype(np.uint8) for a,b in zip(base,lift)],2))


def place(page,rect,*args,aa=1,**kwargs):
    x,y,w,h=rect
    obj=shot((int(w*aa),int(h*aa)),*args,**kwargs)
    light=obj.info['light'].resize((w,h),Image.Resampling.BILINEAR)
    if aa!=1:
        obj=obj.resize((w,h),Image.Resampling.LANCZOS)
    region=np.array(page.crop((x,y,x+w,y+h)),dtype=np.float32)
    for k,gain in ((.014,.30),(.047,.16)):
        region+=np.asarray(light.filter(ImageFilter.GaussianBlur(max(2,h*k))))*gain
    page.paste(Image.fromarray(region.clip(0,255).astype(np.uint8)),(x,y))
    page.paste(obj,(x,y),obj)


INK='#131c2a'
PAPER='#edf3f6'
MUTED='#b8c9db'
AMBER='#ffb064'


@lru_cache(None)
def font(size,kind='bold'):
    family,index={'bold':('Avenir Next.ttc',0),'title':('Avenir Next Condensed.ttc',8),
                  'mono':('Menlo.ttc',0)}[kind]
    try:
        return ImageFont.truetype('/System/Library/Fonts/'+family,size,index=index)
    except OSError:
        try:
            return ImageFont.truetype('DejaVuSansMono.ttf' if kind=='mono' else 'DejaVuSans-Bold.ttf',size)
        except OSError:
            return ImageFont.load_default(size=size)


def label(img,x,y,s,size,color=PAPER,kind='bold',anchor='lm'):
    ImageDraw.Draw(img).text((x,y),s,font=font(size,kind),fill=color,anchor=anchor)


def plate(size,title,sub):
    page=Image.new('RGB',size,INK)
    label(page,44,79,'LIMBO LLOR',84,kind='title')
    label(page,582,83,title,39)
    label(page,size[0]-46,82,sub,31,AMBER,'mono','rm')
    ImageDraw.Draw(page).line((44,154,size[0]-44,154),fill='#516880',width=2)
    return page


def panel(page,rect,title,info,*args,**kwargs):
    x,y,w,h=rect
    label(page,x+2,y+34,title,33)
    label(page,x+w-2,y+35,info,25,MUTED,'mono','rm')
    art=field((w,h-74),(108,121,138),(82,86,86))
    place(art,(8,8,w-16,h-90),*args,**kwargs)
    page.paste(art,(x,y+74))


def hero():
    page=field((3200,1770),(13,19,35),(135,142,150))
    place(page,(40,97,3120,1576),view=(.69,.46,1),roll=-8,phase=3,aa=1.3)
    label(page,3086,131,'25    /    GOGMA ARTIAN',36,AMBER,'mono','rm')
    label(page,3094,278,'LIMBO LLOR',177,PAPER,'title','rm')
    label(page,3086,420,'INSECT GLAIVE   +   KINSECT',41,PAPER,'bold','rm')
    ImageDraw.Draw(page).line((108,1615,200,1615),fill=AMBER,width=6)
    label(page,230,1615,'FIRE  /  BLAST',37,AMBER,'mono')
    page.save(PREVIEW/'pbr_hero.png')


def showcase():
    page=plate((3240,3670),'INSECT GLAIVE   +   KINSECT','GOGMA ARTIAN   /   FIRE + BLAST')
    panel(page,(44,180,2130,810),'01   Drawn with perched Kinsect','FRONT   +Z',view=(0,0,1),aa=1.4,phase=3)
    panel(page,(2202,180,994,810),'02   Wrist cuff','AT REST',PERCH,(.82,.68,1),aa=1.45)
    panel(page,(44,1010,1610,918),'03   Twin blades','INDIGO STEEL',HEAD,(.4,.42,1),aa=1.35,phase=3)
    panel(page,(1682,1010,1514,404),'04   Mark nozzle','TAIL',TAIL,(-.2,.19,1),aa=1.4,phase=2)
    panel(page,(1682,1434,1514,494),'05   Reverse','REAR   -Z',GLAIVE,(0,0,-1),aa=1.5)
    panel(page,(44,1948,1550,746),'06   Diagonal back carry','RIGID   /   60.00 BB',(),(.43,.32,1),BANK,0,aa=1.3)
    panel(page,(1622,1948,1574,746),'07   Drawn','REAR THREE-QUARTER   /   60.00 BB',GLAIVE,(-.94,.52,-1),aa=1.5)
    panel(page,(44,2714,1092,910),'08   Wing spread','DORSAL',BUG,(.01,1,.04),FLY,33,aa=1.4)
    panel(page,(1164,2714,1146,910),'09   Flight','HARVEST',BUG,(.89,.82,.98),FLY,36,aa=1.4)
    panel(page,(2338,2714,858,467),'10   Mandibles','SIDE',BUG,(.05,.05,1),FLY,38,aa=1.45)
    panel(page,(2338,3201,858,423),'11   Abdomen','VENTS',('abdomen',),(.04,-1,.43),FLY,33,aa=1.6)
    page.save(PREVIEW/'showcase_sheet.png')


def comparison():
    page=plate((3260,2730),'ELEMENT FINISHES','GOGMA ARTIAN    /    05')
    for x,w,text in [(44,1746,'DRAWN PROFILE'),(1822,630,'MARK NOZZLE'),(2484,732,'KINSECT   /   VENTRAL')]:
        label(page,x,212,text,30,MUTED,'mono')
    for i,el in enumerate(ELEMENTS):
        y=266+i*490
        strip=field((3172,464),(100,111,127),(79,84,89))
        place(strip,(2,12,1746,440),GLAIVE,(0,0,1),el=el,phase=3,aa=1.3)
        place(strip,(1780,128,630,190),TAIL,(-.37,.26,1),el=el,phase=2,aa=1.4)
        place(strip,(2440,3,730,458),BUG,(.24,-.53,1),FLY,33,el,aa=1.35)
        dr=ImageDraw.Draw(strip)
        dr.rectangle((0,0,480,74),fill=INK)
        dr.rectangle((0,5,11,55),fill='#'+ELEMENTS[el].split()[4])
        label(strip,30,31,el.replace('_','  /  ').upper(),32)
        page.paste(strip,(44,y))
    page.save(PREVIEW/'element_variants_sheet.png')


def motion_strip():
    scene,_=project(PRIMARY)
    page=plate((3360,2750),'MOVEMENT STUDY','24 FPS    /    FIRE + BLAST')
    def frame(rect,title,clip,f,roots,view,margin=1.055):
        x,y,w,h=rect
        label(page,x,y+31,title,32)
        label(page,x+w,y+32,'F%03d'%f,27,AMBER,'mono','rm')
        q,p=subject(scene,roots).collect_quads(clip,f/FPS)
        spec=dict(res=(2*w,2*(h-68)),view=view,margin=margin,t=f/FPS)
        im=fast.rasterize_scene(scene,q,p,spec,bg_rgb=(166,180,195))
        page.paste(im.resize((w,h-68),Image.Resampling.LANCZOS),(x,y+68))

    def row(y,title):
        ImageDraw.Draw(page).line((44,y+38,3316,y+38),fill='#3b4a5d',width=2)
        label(page,44,y,title,31,AMBER,'mono')

    row(217,'01    DIAGONAL BACK CARRY    /    RIGID DRAW    /    60.00 BB')
    frame((44,270,900,482),'Sheathed',BANK,0,(),(.43,.32,1))
    frame((968,270,800,482),'Shoulder draw',DRAW,16,GLAIVE,(0,.23,1))
    frame((1792,270,1524,482),'Drawn and ignited',DRAW,26,GLAIVE,(.31,.34,1))
    row(812,'02    COMBAT TWIRL AND MARK')
    frame((44,864,1180,510),'Thrust',MARK,16,GLAIVE,(1.19,.23,1))
    frame((1248,864,460,510),'Twirl',MARK,31,GLAIVE,(.45,1,.44))
    frame((1732,864,880,510),'Reverse grip',MARK,41,GLAIVE,(-1,.36,1))
    frame((2636,864,680,510),'Mark pulse',MARK,47,('pheromone_mark_nozzle','mark_point'),(.84,.16,1))
    row(1436,'03    KINSECT LAUNCH AND HARVEST')
    for i,(title,f,roots) in enumerate([('Open cases',12,PERCH),('Lift',21,PERCH),
                                         ('Orbit',61,BUG),('Approach',92,BUG),('Touchdown',105,PERCH)]):
        frame((44+i*660,1490,632,514),title,FLY,f,roots,(.49,.74,1))
    row(2065,'04    FORMATION AND RETURN TO PERCHED IDLE')
    frame((44,2120,1282,580),'Outbound',FLY,39,(),(.07,-.16,1))
    frame((1350,2120,1230,580),'Harvest',FLY,66,(),(.1,-.14,1))
    frame((2604,2120,712,580),'Folded cases',REST,24,PERCH,(.73,.63,1))
    page.save(PREVIEW/'morph_strip.png')


def material_plate():
    page=plate((2800,2120),'MATERIAL CHANNELS','640 × 640    /    4 PX PER BB')
    scene,maps=project(PRIMARY)
    # Keep all occupied rows. Enlarge the same case face under each channel.
    e=next(e for e in scene.elements.values() if e['name']=='vault')
    focus=e['faces']['up']['uv']
    for i,(k,name,info) in enumerate([
        ('albedo','Albedo','sRGB'),('normal','Normal','+Y'),('height','Height','LINEAR'),
        ('metallic','Metallic','LINEAR'),('roughness','Roughness','LINEAR'),('emissive','Emission','sRGB')]):
        x=44+(i%3)*912
        y=185+(i//3)*758
        label(page,x,y+26,name,34)
        label(page,x+888,y+26,info,26,MUTED,'mono','rm')
        im=Image.fromarray(maps[k]).convert('RGB')
        page.paste(im.crop((0,0,SIZE,480)).resize((888,666),Image.Resampling.NEAREST),(x,y+66))
    label(page,44,1747,'Elytron detail',31)
    label(page,270,1747,'ALBEDO    /    +Y NORMAL    /    ROUGHNESS',24,MUTED,'mono')
    for i,k in enumerate(['albedo','normal','roughness']):
        tile=Image.fromarray(maps[k]).crop(focus).convert('RGB')
        page.paste(tile.resize((498,235),Image.Resampling.NEAREST),(44+i*514,1812))
    label(page,1660,1747,'Ventral pulse',31)
    label(page,2756,1747,'8 FRAMES   /   10 FPS',25,AMBER,'mono','rm')
    vent=next(e for e in scene.elements.values() if e['name']=='vent_2')['faces']['down']['uv']
    for i,frame in enumerate(maps['emissive_anim'].reshape(8,SIZE,SIZE,3)):
        tile=Image.fromarray(frame).crop(vent)
        page.paste(tile.resize((114,235),Image.Resampling.NEAREST),(1660+i*140,1812))
        label(page,1717+i*140,2080,str(i+1),23,MUTED,'mono','mm')
    page.save(PREVIEW/'pbr_channels_sheet.png')


def documentation(stats):
    from hashlib import sha256
    metadata=dict(id='25',folder=ROOT.name,name_en='Limbo Llor',name_zh='巨戟龙操虫棍',
                  monster='Gogmazios',weapon_class='Insect Glaive',family='Wave_A_Gogmazios',
                  version='v3.1',status='completed',blind_audit_score=None,v3_blind_audit_score=9.9,
                  straight_shaft=stats['straight_shaft'],w1_blind_audit_score=9.7,
                  w1_kinsect_cuff_score=9.8,cubes=stats['cubes'],bones=stats['bones'],meshes=stats['meshes'],
                  bbmodel=str(MODEL.relative_to(ROOT)),bbmodel_sha256=sha256(MODEL.read_bytes()).hexdigest(),
                  primary_element=PRIMARY,variant_elements=list(ELEMENTS),
                  variant_bbmodels=[str(model_path(e).relative_to(ROOT)) for e in ELEMENTS],
                  animations=list(LENGTHS),fps=FPS,resolution=dict(width=SIZE,height=SIZE),
                  texture_channels=list(tex.CHANNELS),packed_texture='Textures/mer.png',
                  flipbook=dict(path='Textures/emissive_anim.png',frames=8,fps=10),
                  audit='Preview/deai_metrics.json')
    (ROOT/'weapon.json').write_text(json.dumps(metadata,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    rows=[]
    for e in ELEMENTS:
        rows.append(f"| {e.replace('_',' ').title()} | [Project](Variants/{model_path(e).name}) | [Textures](Textures/Variants/{e}/) |")
    text=f"""# 25 · Limbo Llor · V3.1

[Open the Fire Blast model](Model/Gogmazios_IG.bbmodel) · [Showcase](Preview/showcase_sheet.png) · [Motion](Preview/morph_strip.png) · [Elements](Preview/element_variants_sheet.png) · [Channels](Preview/pbr_channels_sheet.png) · [Metrics](Preview/deai_metrics.json)

![Limbo Llor and perched scarab](Preview/pbr_hero.png)

## Playback

Open the standalone Blockbench Free project in Animate. The glaive, left wrist cuff and Kinsect have separate roots. The cuff stays at the perch as the Kinsect leaves. The edit pose is drawn and the five clips use 24 fps. Frames below include both endpoints.

| Clip | Frames | Action |
| --- | --- | --- |
| `sheathed_straight_idle` | 0–96 | The straight pole rests diagonally across the back. Only the dim inner rods and vent recesses remain visible. |
| `unsheathe_draw` | 0–39 | The full pole lifts off the shoulder and settles into the combat grip as the cores ignite. |
| `combat_twirl_and_mark` | 0–77 | The thrust leads into a reverse sweep. The nozzle reaches peak extension at F47. |
| `kinsect_launch_harvest` | 0–135 | The cases open, the membrane fans unfold and the wings beat at 6 Hz. The beetle orbits from F52 to F80, lands at F105 and closes its cases by F117. |
| `perched_idle` | 0–96 | The jaws breathe, antennae tilt and the vent openings pulse. |

Play the draw from diagonal carry, then switch between combat, harvest and perched idle at their boundaries. Reverse the draw to stow. Their motion uses rotation and translation only. The emissive animation is an eight-frame vertical strip at 10 fps. The hot sleeves and vent shutters move with the rig, so stowing works independently of the texture clock.

## Finishes

| Element | Blockbench | Eight PNG files |
| --- | --- | --- |
{chr(10).join(rows)}

The main project and [root texture set](Textures/) duplicate Fire Blast. Dragon Violet uses a lavender core and violet abdominal slits. The five projects share their geometry, UVs, animation tracks and non-emitting pixels. The eye facets are unlit tarnished gold. Emission is restricted to the two core assemblies, nozzle, Kinsect collar and abdomen.

The six channels are sRGB albedo, OpenGL +Y normal, height, metallic, roughness and sRGB emission. [MER](Textures/mer.png) packs metallic, maximum emission and roughness in RGB order. The [emission strip](Textures/emissive_anim.png) uses 640 × 640 frames. The project embeds separate static and animated PBR materials. Smoked veins and a satin response give the flight membranes their appearance on opaque cube faces.

## Construction and verification

The straight pole measures 60.00 BB in every pose. The rig has {stats['cubes']} cubes, {stats['bones']} bones and zero meshes. The shaft and both chamfers are fixed to the glaive root. The mark pulse travels within the fixed nozzle tip.

The builder measures both shaft axes and their shared center on all {stats['straight_shaft']['frames_checked']} frames, including clip endpoints. The maximum bend is {stats['straight_shaft']['max_bend_deg']}°. Projecting every glaive corner onto the moving shaft axis gives a maximum length change of {stats['straight_shaft']['max_length_change_bb']} BB.

The supplied face audit covers {stats['faces']:,} islands at 4 px/BB with two pixels of edge padding and a two-pixel gutter. Quiet coverage is {stats['quiet_pct']:.2f}% overall and at least {stats['min_face_quiet_pct']:.3f}% per non-emissive face. The checks found zero UV overlaps, checkerboards, orphan pixels, emission leaks or changed chassis pixels. All {len(stats['animation']['joins_bb'])} tested clip joins have 0.0 BB corner displacement. Six sheathed views per subject exposed no active glow surfaces.

The NumPy previewers produced the renders and animation checks. Visual review covers sampled poses. Live Blockbench playback and independent W2 grading remain unverified.

## Rebuild

Run `/usr/bin/python3 -B Source/build_gogmazios_ig_v3.py` with NumPy, Pillow, the W1 project and the three supplied modules in `_inputs/`. The builder writes the final models, textures, audit, previews and metadata. It leaves W1 intact.
"""
    (ROOT/'README.md').write_text(text,encoding='utf8')


if __name__=='__main__':
    report=export()
    documentation(report)
    for render in (hero,showcase,motion_strip,material_plate,comparison):
        render()
        print('Rendered',render.__name__,flush=True)
