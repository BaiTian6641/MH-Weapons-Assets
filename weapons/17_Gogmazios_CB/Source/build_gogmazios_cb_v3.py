#!/usr/bin/python3
"""Promised Abyss, W2. Build with /usr/bin/python3 -B Source/build_gogmazios_cb_v3.py.
The approved W1 file supplies geometry, bone pivots, endpoints and paint assignments.
Use --preview to rephotograph the saved native model and its maps.
"""
import base64
import io
import json
import math
from pathlib import Path
import sys
import uuid
from collections import defaultdict
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'_inputs'))
import deai_mc_tex as tex
import preview_bbmodel_fast as bb
import preview_pbr as pbr

W1 = ROOT/'Model/Gogmazios_CB_W1.bbmodel'
MODEL = ROOT/'Model/Gogmazios_CB.bbmodel'
OUT, TEX = ROOT/'Preview', ROOT/'Textures'
REPORT = OUT/'deai_metrics.json'
ATLAS = 768
FPS = 24
ZERO = (0,0,0)
IRON, BLUE, GOLD, HIDE, SOUL, HEAT = ('oiled_iron','abyss_indigo','tarnished_gold',
                                       'charred_leather','soul_sulphur','furnace_ember')
SHEATH, SNS, MORPH, AXE, SAED = ('sheathed_coffin','sns_idle','morph_to_axe',
                                'axe_idle_charged','axe_saed_unleash')
CONTROL = 'charge_core_runes_edge'
def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL,'promised_abyss/v3/'+key))

def animation(model):
    """Author in 24 fps frames. All pivots remain those of the W1 export.
    The empty controller carries RGB-like gains, independent of geometry.
    """
    poses = {}
    for clip in model['animations']:
        poses[clip['name']] = {(b['name'], k['channel']):tuple(map(float,k['data_points'][0].values()))
                               for b in clip['animators'].values() for k in b['keyframes']}
    docked, combat, mid, split = (poses[n] for n in (SHEATH,'sns_drawn','morph_dock_mid','axe_mode_split'))
    model['groups'].append(dict(name=CONTROL,uuid=uid(CONTROL),origin=list(ZERO),
                                rotation=list(ZERO),isOpen=False))
    model['outliner'].append(dict(uuid=uid(CONTROL),children=[]))
    ids = {g['name']:g['uuid'] for g in model['groups']}
    model['animations'] = []
    P,R = 'position','rotation'
    charged = (.81,.77,.85)

    def clip(name,end,loop=False):
        nonlocal keys
        keys = defaultdict(dict)
        model['animations'].append(dict(name=name,uuid=uid(name),length=end/FPS,snapping=FPS,
            loop='loop' if loop else 'hold',animators={}))
    def put(b,ch,frames):
        keys[b,ch].update(frames)
    def hold(pose):
        for k,v in pose.items(): keys[k].update({0:v,end:v})
    def ramp(b,ch,steps):
        for k,v in steps:
            keys[b,ch][k] = v
    def z(b,pairs):
        ramp(b,R,[(f,(0,0,v)) for f,v in pairs])
    def y(b,pairs):
        ramp(b,P,[(f,(0,v,0)) for f,v in pairs])
    def finish():
        a = model['animations'][-1]
        for (bone,ch),seq in keys.items():
            tr = a['animators'].setdefault(ids[bone],dict(type='bone',name=bone,keyframes=[]))
            for f,value in sorted(seq.items()):
                xyz = {k:str(round(float(v),9)) for k,v in zip('xyz',value)}
                tr['keyframes'].append(dict(channel=ch,time=f/FPS,interpolation='linear',
                    uuid=uid(f"{a['name']}/{bone}/{ch}/{f}"),data_points=[xyz]))
    def around(keys_):
        # The palms pivot at the lower end of the grip. Bake compensating
        # translations into the original root instead of adding a parent.
        fulcrum = np.array([0.,-33.4,-.36])
        for frame,angles,travel in keys_:
            offset = fulcrum - bb.matrix_zyx(*angles) @ fulcrum + travel
            keys['promised_abyss',R][frame] = angles
            keys['promised_abyss',P][frame] = offset

    keys = {}
    # A quiet carry, release the catch, draw straight out of the throat,
    # then turn outboard. A short final draw makes the SnS join continuous.
    end=96
    clip(SHEATH,end)
    hold(docked)
    ramp('promised_abyss',P,[(0,ZERO),(13,(.08,.31,0)),(25,(.14,.40,-.09)),(39,ZERO),(96,ZERO)])
    z('promised_abyss',[(0,0),(24,-.82),(39,0),(96,0)])
    y('haft_socket',[(40,2.83),(43,2.56),(48,.13),(50,0),(96,0)])
    ramp('sword',P,[(49,(10.5,21.9,0)),(52,(10.5,23,0)),(57,(10.5,33,0)),
         (63,(10.5,48.6,0)),(65,(10.5,51.6,0)),(68,(6.5,50,0)),
         (72,(-1.1,40,1)),(77,(-4.6,19,2.5)),(83,(-3.1,4,2)),
         (89,(-.85,-.65,.52)),(93,(0,-.13,.07)),(96,ZERO)])
    z('sword',[(65,180),(68,176),(72,151),(77,99),(83,34),(89,-3),(93,-.6),(96,0)])
    for n,sgn in [('folding_left_grip',1),('forearm_arch',-1)]:
        ramp(n,R,[(f,(v*sgn,0,0)) for f,v in [(66,90),(69,86),(76,27),(80,2),(83,0),(96,0)]])
    for side,s in [('west',-1),('east',1)]:
        z(side+'_folding_crescent',[(65,48*s),(69,46*s),(76,7*s),(79,-2*s),(83,0),(96,0)])
    finish()

    clip(SNS,72,True)
    for b,amplitude in [('coffin',1),('sword',-1)]:
        ramp(b,P,[(0,ZERO),(10,(.19*amplitude,.20,.17)),(24,(.37*amplitude,.41,.22)),
                  (39,(.09*amplitude,.05,.04)),(55,(-.11*amplitude,-.22,-.14)),
                  (66,(-.02*amplitude,-.05,-.04)),(72,ZERO)])
        ramp(b,R,[(0,ZERO),(13,(1.1,2*amplitude,-2*amplitude)),(27,(.5,3*amplitude,-3*amplitude)),
                  (51,(-1,-1.2*amplitude,1.8*amplitude)),(65,(-.2,-.18*amplitude,.27*amplitude)),(72,ZERO)])
    finish()

    end=96
    clip(MORPH,end)
    # Shutter the two arm fittings independently. Hold while the blade clears
    # the radius of the rotating shield. The nests do not grow until entry.
    for (b,ch),v in split.items():
        keys[b,ch].update({0:ZERO,64:mid.get((b,ch),ZERO),end:v})
    for b,sgn,lag in [('folding_left_grip',1,0),('forearm_arch',-1,2)]:
        ramp(b,R,[(f+lag,(a*sgn,0,0)) for f,a in [(2,0),(5,8),(10,75),(12,90),(16,90)]])
    z('coffin',[(16,0),(19,-3),(22,2),(27,34),(32,97),(37,158),(40,178),
                (42,181),(44,180),(49,180)])
    ramp('coffin',P,[(0,ZERO),(12,(1.4,.3,.2)),(23,(3.1,2.1,2.2)),(34,(2.7,5.2,1.7)),
                     (41,(.25,1,.05)),(45,ZERO),(51,ZERO)])
    ramp('sword',P,[(0,ZERO),(6,(-1.2,-.7,-1.7)),(15,(-4.9,-4.4,-5.6)),
        (24,(-7,-12,-6.3)),(31,(-5,-23,-5.6)),(37,(1.8,-31.4,-2.8)),
        (42,(8.3,-32,-.6)),(45,(10.5,-31.75,0)),(49,(10.5,-31.75,0)),
        (52,(10.5,-30.7,0)),(56,(10.5,-22,0)),(60,(10.5,-14.14,0)),
        (62,(10.5,-12.69,0)),(67,mid['sword',P]),(74,(10.5,-13.30,0)),
        (81,(10.5,-14.27,0)),(96,split['sword',P])])
    ramp('sword',R,[(0,ZERO),(8,(1,0,4)),(22,(3,-11,12)),(32,(4,-7,6)),(43,ZERO),(96,ZERO)])
    for side,s in [('west',-1),('east',1)]:
        b=side+'_folding_crescent'
        z(b,[(10,0),(15,-s*9),(24,-s*89),(28,-s*112),(67,-s*112),(71,-s*106),
             (79,-s*33),(82,-s*22),(84,-s*24)])
        for suffix,start,brake,lock in [('coffin_leaf',59,76,82),('cutting_edge',61,81,88)]:
            b=side+'_'+suffix
            for ch in [P,R] if suffix=='coffin_leaf' else [P]:
                v=np.array(split[b,ch])
                keys[b,ch].update({start:ZERO,67:mid[b,ch],brake:v*.90,lock-2:v,lock:v,96:v})
    for b,start,stop in [('blade_slide',55,77),('lance_slide',60,82),
                         ('haft_middle',52,74),('haft_end',58,80)]:
        k=(b,P)
        ramp(b,P,[(start,ZERO),(start+2,np.array(mid[k])*.16),(66,mid[k]),
                  (stop-4,np.array(split[k])*.88),(stop,split[k]),(96,split[k])])
    for b,lock in [('ossuary',79),('death_mask',82)]:
        v=np.array(split[b,P])
        ramp(b,P,[(69,ZERO),(73,v*.23),(lock,v),(96,v)])
    ramp('promised_abyss',P,[(0,ZERO),(49,ZERO),(60,(0,.62,0)),(64,ZERO),(76,ZERO),
                             (81,(0,.57,-.17)),(84,(0,-.21,.05)),(89,ZERO),(96,ZERO)])
    ramp(CONTROL,P,[(0,ZERO),(64,ZERO),(69,(.18,0,0)),(74,(.62,.1,0)),
                   (80,(.87,.60,.08)),(85,(.78,.75,.48)),(90,charged),(96,charged)])
    finish()

    end=96
    clip(AXE,end,True)
    hold(split)
    put(CONTROL,P,{0:charged,96:charged})
    around([(0,ZERO,ZERO),(13,(.4,1.2,1.05),(0,.27,0)),(26,(.75,1.8,1.5),(.1,.41,0)),
            (39,(.56,.7,.75),(0,.20,0)),(54,(0,0,-.3),(0,-.11,0)),
            (72,(-.62,-1.65,-1.27),(-.1,-.28,.18)),(86,(-.21,-.52,-.45),(0,-.1,0)),(96,ZERO,ZERO)])
    finish()

    clip(SAED,end)
    hold(split)
    # Sample the palm arc every frame during the 9-frame downstroke. A
    # two-frame arrest at contact separates the strike from its recoil.
    beats=[(0,ZERO,ZERO),(8,(-6,8,9),(1,-2,1)),(14,(-2,5,6),(1,-1,1)),
           (24,(12,-13,-35),(-2,6,-2)),(32,(20,-24,-64),(-4,10,-5)),
           (36,(21,-25,-67),(-4,10.5,-5)),(40,(21,-25,-67),(-4,10.5,-5)),
           (43,(18,-19,-54),(-3,9,-4)),(46,(10,-12,-12),(-1,4,0)),
           (49,(1,-4,62),(2,-2,3)),(51,(-4,5,102),(4,-7,4)),(53,(-4,5,102),(4,-7,4)),
           (56,(-2,3,96),(4,-5.8,4)),(60,(-4,5,100),(4,-6.7,4)),
           (65,(-4,5,100),(4,-6.7,4)),(72,(-7,4,91),(4,-5,3)),
           (80,(-9,2,56),(2,-1,2)),(88,(-3,-2,9),(0,.6,1)),
           (92,(0,-1,-1),(0,.18,0)),(96,ZERO,ZERO)]
    around(beats)
    for (a,r0,p0),(b,r1,p1) in zip(beats,beats[1:]):
        if a<40 and b<=40: continue
        for f in range(a+1,b):
            t=(f-a)/(b-a)
            around([(f,np.array(r0)*(1-t)+np.array(r1)*t,np.array(p0)*(1-t)+np.array(p1)*t)])
    ramp(CONTROL,P,[(0,charged),(13,(.67,.42,.67)),(30,(.87,.59,.78)),(40,(.98,.85,.89)),
        (48,(1,.96,.95)),(51,(1.24,1.29,1.16)),(53,(1.24,1.29,1.16)),
        (59,(.98,.90,.99)),(68,(.58,.43,.56)),(82,(.72,.66,.72)),(96,charged)])
    finish()

# --------------------------- Pixel carving ----------------------------------
# A small composite palette for antique lettering. These are literal chips from
# the two source recipes. Their independent roughness/metal response is kept.
SCRIPT = 'indigo_with_tarnished_lettering'
blue, gold = tex.RECIPES[BLUE], tex.RECIPES[GOLD]
tex.RECIPES[SCRIPT] = tex.Recipe(blue.colors+' '+' '.join(gold.colors.split()[2:5]),
    (gold.roughness[0],blue.roughness[1]),(blue.metallic[0],gold.metallic[1]),
    blue.limit,(3,7,7,7))

def incision(img, shade, width, points):
    ImageDraw.Draw(img).line(points,fill=shade,width=width,joint='curve')

def damask():
    """A single projected sheet of folded metal. Draw from arch to point
    before the two doors split, with the outer creases swept into the waist.
    """
    face=Image.new('L',(45,119),2)
    def cut(index,width,*p): incision(face,index,width,p)
    # Right and left laminae take different paths under the chains.
    cut(3,8,(2,4),(9,19),(11,33),(8,47),(13,62),(13,74),(19,92),(19,112))
    cut(3,8,(41,1),(33,18),(33,28),(37,40),(31,60),(32,74),(26,90),(25,111))
    cut(3,6,(23,1),(18,17),(21,31),(16,50),(20,62),(21,71))
    cut(1,2,(3,20),(9,31),(8,40),(10,45),(15,52),(16,60),(14,69),(14,75),(21,99))
    cut(2,2,(4,15),(12,30),(10,39),(16,48),(18,55),(17,70))
    cut(4,2,(3,13),(6,22),(9,26),(10,31),(10,35))
    cut(4,2,(9,42),(12,46),(14,50),(15,58))
    cut(1,2,(12,0),(16,11),(16,17),(22,29),(22,34),(18,41),(18,45))
    cut(4,1,(10,0),(14,10),(15,18),(20,29))
    cut(4,1,(12,21),(16,28),(17,33),(15,36),(14,41))
    cut(4,2,(20,4),(18,11),(19,15))
    cut(1,2,(37,3),(31,17),(31,25),(35,37),(34,44),(29,53),(28,62),(30,71),(28,78))
    cut(4,1,(37,7),(34,16),(34,26),(37,36),(37,40))
    cut(2,2,(39,10),(36,19),(36,24),(39,32),(39,40))
    cut(4,2,(36,44),(32,51),(30,58),(32,68))
    cut(3,3,(30,0),(24,16),(25,25),(29,37),(26,44),(23,50))
    cut(4,1,(28,7),(26,14),(27,24),(31,33),(31,38))
    cut(1,1,(33,3),(28,17),(29,25),(33,35),(32,42),(26,53),(25,61))
    cut(4,1,(21,58),(23,67),(22,78),(25,88))
    cut(1,2,(20,58),(21,67),(19,77),(20,84),(24,94),(24,107))
    cut(4,1,(14,76),(18,86),(21,96),(21,101))
    cut(1,2,(32,76),(26,91),(26,98),(23,112))
    cut(3,2,(18,77),(18,81),(22,92),(22,99))
    # Border shadow falls only under the rebates, not around each UV island.
    for pts in [[(6,12),(2,22),(5,45),(8,62),(12,101)],
                [(38,13),(42,22),(39,51),(35,73),(32,105)]]:
        incision(face,1,3,pts)
    # Keep the four-texel folds. The lettering, like the seals, is cut
    # into the individual grains at three times that sampling rate.
    plate=face.resize((135,357),Image.Resampling.NEAREST)
    def etch(shade,*points):
        incision(plate,shade,1,points)
    # Short passages in the triangles between the shoulder and the bindings.
    # Several etchings have lost one end or an entire return to wear.
    def phrase(x,y,parts):
        for i,part in enumerate(parts):
            etch(10 if i in (0,3,7) else 9,*[(x+u,y+v) for u,v in part])
    phrase(30,98,[[(0,5),(2,1),(7,1)],[(5,1),(4,7),(7,6)],
                  [(10,1),(9,6),(12,4),(14,1),(14,7)],[(17,2),(21,2),(19,7)],
                  [(20,4),(23,4)],[(2,11),(10,11),(12,9)],[(15,11),(18,11)]])
    phrase(34,114,[[(0,1),(4,1),(6,4)],[(4,0),(3,6),(7,6)],
                   [(10,2),(13,1),(12,5),(15,5)],[(4,10),(12,10)]])
    phrase(85,102,[[(1,2),(4,1),(4,6),(8,4)],[(11,0),(10,6),(13,5)],
                   [(12,2),(17,2),(16,6)],[(1,10),(11,10)],[(15,10),(19,9)]])
    phrase(82,116,[[(2,0),(0,5),(2,6),(5,2),(5,6)],[(9,1),(14,1),(12,6)],
                   [(11,4),(16,4)],[(9,10),(14,10)]])
    phrase(52,141,[[(0,1),(4,1),(3,6)],[(9,0),(8,6),(12,4)],
                   [(14,2),(19,0),(16,6)],[(19,3),(23,3),(24,6)],
                   [(5,9),(12,10)],[(16,10),(21,10)]])
    phrase(44,29,[[(0,3),(5,1),(4,6)],[(9,1),(8,5),(11,5)],[(13,1),(16,1)]])
    phrase(77,29,[[(0,2),(4,1),(3,7)],[(8,2),(12,2),(10,5)],[(13,3),(16,3)]])
    # Needle under the crest and two long, eroded tips on the chape.
    etch(9,(58,88),(64,85),(66,82),(68,85),(74,88))
    etch(10,(65,90),(65,98),(62,101))
    etch(10,(68,90),(68,98),(71,101))
    etch(9,(62,188),(66,193),(70,188))
    etch(9,(63,199),(66,203),(69,199))
    etch(9,(66,205),(66,218))
    etch(8,(60,257),(63,266),(64,276))
    etch(8,(73,256),(70,264),(69,273))
    return np.asarray(plate)

DAMASK = damask()
PANELS = ('lid','apse','tapered_leaf','vault_fill','cheek')
def paint_panel(e,b):
    size = np.subtract(e['to'],e['from'])
    u,v = (b.u-.5)*size[0],(.5-b.v)*size[1]
    a=math.radians(e['rotation'][2])
    X=e['origin'][0]+u*math.cos(a)-v*math.sin(a)
    Y=e['origin'][1]+v*math.cos(a)+u*math.sin(a)
    b.tone[:]=DAMASK[np.rint(163-12*Y).astype(int).clip(0,356),np.rint(67+12*X).astype(int).clip(0,134)]
    b.height[:]=np.where(b.tone>=8,124,125+b.tone)
    t=b.finish(SCRIPT)
    # Store only the surface response of the gilt pixels in the engraving.
    words=b.tone>=8
    g=tex.channels(GOLD,np.full(b.tone.shape,3,np.uint8),b.height.copy())
    for k in ['roughness','metallic']:
        t.maps[k][words]=g.maps[k][words]
    indigo=tex.channels(BLUE,np.full(b.tone.shape,2,np.uint8),b.height.copy())
    for k in ['roughness','metallic']:
        t.maps[k][~words]=indigo.maps[k][~words]
    return t

def seals(b,serial):
    # The dies are doubled at 45 degrees in W1. Keep the dark well
    # under the lettering, interrupted traces of the outer rim, no gold halo.
    w,h=b.w,b.h
    im=Image.new('L',(w,h),1)
    def stroke(n,pts):
        incision(im,n,1,[(round(x*(w-1)/17),round(y*(h-1)/17)) for x,y in pts])
    stroke(2,[(1,4),(5,1),(11,1),(16,5)])
    stroke(3,[(0,7),(1,4),(6,1)])
    stroke(4,[(3,3),(5,2),(9,2)])
    stroke(3,[(16,11),(14,14),(10,16),(5,15)])
    # Five broken seals. Each contains a different cut and return stroke.
    cuts=[
        [[(2,10),(6,6),(10,6),(14,3)],[(5,13),(5,10),(9,10)],[(10,14),(14,10),(14,7)]],
        [[(3,6),(4,10),(7,12)],[(4,4),(7,7),(11,7),(14,4)],[(13,7),(13,11),(9,15)]],
        [[(3,10),(6,13),(11,13)],[(4,7),(6,5),(11,5),(14,8)],[(9,10),(13,10),(13,12)]],
        [[(3,9),(7,5),(11,5)],[(4,12),(8,12),(13,7)],[(11,14),(14,11),(14,6)]],
        [[(3,6),(7,6),(9,3),(11,6),(15,6)],[(3,10),(7,14),(11,14),(15,10)],
         [(4,7),(4,10),(7,10)],[(13,7),(13,10),(11,10)]]
    ]
    for i,pts in enumerate(cuts[serial-1]):
        stroke(5 if i!=1 else 6,pts)
    b.tone[:]=np.asarray(im)
    b.height[:]=np.where(b.tone>=4,131,124+b.tone)
    return b.finish(GOLD)

def wrap(b):
    # Wind the seams over the long dimension. Cut each end of a wrap
    # independently, so the crossbar and long grip break at different places.
    across = b.w>b.h
    x,y,L=(b.y,b.x,b.w) if across else (b.x,b.y,b.h)
    b.tone[:]=2
    b.height[:]=128
    b.dab(x==0,3,130)
    for i,(n,rise) in enumerate([(1,2),(6,3),(10,2),(15,2),(20,3),(26,2)]):
        if n>=L: break
        line=y-n-np.floor(x*rise/max(3,x.max()+1))
        b.dab(line==0,1,122)
        b.dab(line==1,3+(i==2),132)
    if b.w*b.h<11: b.tone[:]=2
    return b.finish(HIDE)

def iron(b,stem,accent,side):
    # Long, faceted planes with broken burnishing and short, paired nicks.
    # No white rim and no independent single-pixel noise.
    x,y,w,h=(b.x,b.y,b.w,b.h) if b.h>=b.w else (b.y,b.x,b.h,b.w)
    s,t=(x+.5)/w,(y+.5)/h
    rng=b.rng
    facing={'north':-.23,'south':.08,'up':.45,'down':-.48,'east':-.21,'west':0}[side]
    sheen=1 if accent else 0
    if stem in ('black_octant','socket','niche','nasal_cavity','mortise','inner_rebate'):
        sheen=-1
    base=1.87+facing+.84*sheen
    b.tone[:]=np.rint(base+.64*(1-2*s)+.46*(1-2*t)+rng.uniform(-.30,.27)).clip(0,4)
    b.height[:]=np.rint(125+2.7*(1-s)+2.1*(1-t))
    if w>=3:
        b.dab((x==0)&(t<.68),3+int(accent),131)
        b.dab((x==w-1)&(t>.32),max(0,1+sheen),123)
    if w>=4 and h>=7:
        start=rng.randint(1,max(2,h//2))
        d=y-start+np.floor(x*.65)
        b.dab((d>=0)&(d<=max(1,w//3))&(x>0),3+int(accent),129)
        if w>=6:
            b.dab((x>=1)&(x<=w//2)&(d==0),4+int(accent),132)
        b.dab((x>w*.57)&(t>.66)&(t<.91),1+int(accent),124)
    if stem=='binding':
        b.tone[:]=1
        for n in (0,6,13,20,26):
            b.dab((y>=n)&(y<n+3)&(x==0),3,131)
            b.dab((y>=n+3)&(y<n+5),0,122)
    elif h>=5:
        # Scratches run with the grind. Endpoints are deliberately staggered.
        start=rng.randint(0,max(1,h//4))
        while start<h:
            stop=start+rng.randint(2,min(9,max(2,h//3)))
            x0=rng.choice([0,0,max(0,w//2-1)])
            value=min(5,max(1,2+sheen+rng.choice([-1,0,1,1,2])))
            b.dab((x==x0)&(y>=start)&(y<stop),value,126+value)
            start=stop+rng.randint(4,11)
    if w==1 and side in ('east','west') and accent:
        b.tone[:]=b.tone.clip(2,3)
    if stem=='black_octant':
        b.tone[:]=np.minimum(b.tone,2)
        if side=='south' and rng.random()<.43: b.dab(y<2,3,130)
    if stem in ('socket','nasal_cavity'): b.tone[:]=0
    return b.finish(IRON)

def field(b,material,side):
    if material==GOLD:
        b.tone[:]=np.clip(np.rint(3.9-b.u-1.16*b.v+b.light*.47),1,4)
        b.height[:]=np.rint(126+5*(1-b.u))
        if side in ('south','up','north'):
            b.dab((b.x==0)&(b.v<.54),5,133)
        if b.h>=7:b.dab((b.y>=.48*b.h)&(b.y<.71*b.h),2,124)
    else:
        u,v=(b.u,b.v) if b.h>=b.w else (b.v,b.u)
        b.tone[:]=np.rint(2.31-.91*u+.55*(1-v)+.50*b.light).clip(1,4)
        b.height[:]=np.rint(127+2.3*(1-u))
        if max(b.w,b.h)>10:
            for n,c in [(.04,3),(.31,1),(.70,3)]:
                d=u-.27*np.interp(v,[0,.13,.32,.45,.70,1],[0,.50,.85,.62,.12,.45])
                b.dab((d>n)&(d<n+.18)&(v>.07)&(v<.91),c,125+c)
    return b.finish(material)

# Separate light-bearing strokes. Albedo is calibrated independently of the
# colour of radiated light. The cold layer is also a complete audited tile.
def light_tile(b,stem,side,kind,e):
    x,y,u,v=b.x,b.y,b.u,b.v
    mat=HEAT if kind in (3,4) else SOUL
    if kind==1:
        # The cheek planes fall into deep green shadow under the socket.
        # Faces point down in the closed rig. The skull turns over on release.
        b.tone[:]=2
        if side=='south':
            b.tone[:]=np.where((u<.18)|(u>.84),2,3)
            b.dab((v>.53)&(u>.14)&(u<.81),4,130)
            if stem in ('supraorbital','bridge','fang','incisor','lower_jaw'):
                b.tone[:]=4
                b.dab((v>.45)&(v<.87),5,132)
            if stem=='crown':
                b.dab((x<2)|(x>=b.w-2),1,123)
                b.dab((x>=2)&(x<5)&(y>=2)&(y<5),4,132)
            if stem in ('temple','orbital_wall','tusk','mandible'): b.tone[:]=np.minimum(b.tone,3)
            if stem=='forehead':
                b.tone[:]=3
                b.dab((x==1)&(v>.30)&(v<.77),5,131)
                b.dab((x==0)&(v>.59),2,123)
            if stem=='socket':
                b.tone[:]=0
                b.dab((x==1)&(v>.30)&(v<.93),3,122)
        else:
            b.tone[:]=1 if side in ('north','west','down') else 2
    elif kind==2:
        b.tone[:]=2
        b.dab((x==0)&(v>.13)&(v<.90),4,131)
        b.dab((v>.78),1,121)
    elif kind==3:
        b.tone[:]=4
        b.dab(y==0,3,129)
    else:
        # Forge scale is cold at the shoulder, incandescent only at the lip.
        # Follow the same physical outside on both faces of both leaves.
        right=e['origin'][0]>0
        outward = (side=='east')==right
        dist=u if right else 1-u
        if side=='north': dist=1-dist
        if side in ('east','west'):dist=np.full_like(u,.99 if outward else .04)
        if stem=='forged_web':
            # At the taper the edge of the web itself becomes the final
            # cutting surface. Carry the weld over the joint only outboard.
            b.tone[:]=np.digitize(dist,[.48,.59,.67,.76,.85,.97])
            if b.h>40:
                b.dab((dist>.91)&(v>.51),6,135)
                b.dab((dist>.80)&(dist<.90)&(v>.69),5,134)
            for start,stop in [(.09,.17),(.46,.54),(.81,.89)]:
                b.dab((dist>.70)&(dist<.9)&(v>start)&(v<stop),4,131)
            if side in ('east','west') and outward:
                b.tone[:]=5
                b.dab((v>.55)&(v<.94),6,135)
        elif stem=='cutting_land':
            b.tone[:]=np.where(dist>.44,6,5)
            b.dab((v<.06)|(v>.94),5,130)
            b.dab((v>.29)&(v<.37)&(dist<.56),4,128)
        else:
            b.tone[:]=np.digitize(dist,[.14,.31,.49,.65,.84])
            # Chiseled scallops and a few short dark laps in the weld.
            for a,c,k in [(0,.084,.38),(.16,.23,.59),(.37,.46,.43),(.49,.54,.69),
                          (.71,.8,.51),(.92,1,.42)]:
                b.dab((v>=a)&(v<c)&(dist<k-.09*(v-a)/(c-a)),1,122)
            b.dab((v>.23)&(v<.29)&(dist>.42)&(dist<.68),4,132)
            b.dab((v>.72)&(v<.79)&(dist>.64),5,133)
        # Hot spots on the shoulder, quenched bites at the heel and the
        # uneven line of the hammer. Keep the final edge continuous.
        if side in ('north','south') and stem=='forged_web':
            for start,stop,threshold,value in [
                    (.025,.085,.73,5),(.125,.185,.82,4),(.225,.286,.76,5),
                    (.35,.39,.68,4),(.54,.61,.69,3),(.62,.72,.79,5),
                    (.74,.81,.69,4),(.88,.93,.72,5)]:
                band=(v>start)&(v<stop)&(dist>threshold+.14*(v-start)/(stop-start))
                b.dab(band&(dist<.91),value,130)
            if b.h>40:
                b.dab((v>.55)&(v<.6)&(dist>.9),5,129)
                b.dab((v>.81)&(v<.875)&(dist>.9),5,129)
        if stem=='cutting_land' and side in ('north','south'):
            b.dab((dist<.49)&(v>.58)&(v<.72),4,128)
            b.dab((dist<.49)&(v>.09)&(v<.19),6,133)
        b.height[:]=np.take([122,124,127,131,129,133,135],b.tone)
    t=b.finish(mat)
    lights={
        1:['000000','10211e','346653','74ac93','acdfc2','d2f9e5','e2fff0'],
        2:['000000','081914','245344','448c74','7ddaba','a6eaca','cefbe5'],
        3:['000000','2e0d0c','6c1c12','c15125','e99242','f7ab40','ffe08a'],
        4:['000000','3e080e','8e1823','d74248','ff8270','ffc2a4','fff6e9']
    }
    # A completely black island belongs to the dormant iron group.
    values=np.array([list(bytes.fromhex(s)) for s in lights[kind]],np.uint8)
    t.maps['emissive'][:]=values[b.tone]
    return t

def island(e,side,seed,owner):
    stem=e['name'].rsplit('_',1)[0]
    swatch=e['faces'][side]['uv'][0]//16
    die=stem=='sunken_die' and side=='south'
    lettering=stem in PANELS and side=='south'
    size=np.subtract(e['to'],e['from'])
    dims={'south':(0,1),'north':(0,1),'east':(2,1),'west':(2,1),'up':(0,2),'down':(0,2)}
    # Only inscription faces use the finer cutting tool.
    w,h=(max(1,math.floor(size[i]*(12 if (die or lettering) else 4)+.5)) for i in dims[side])
    def brush():return tex.Brush(w,h,side,seed)
    b=brush()
    if die:
        cold=seals(b,int(owner[-2:]))
    elif lettering:
        cold=paint_panel(e,b)
    elif swatch==4:
        cold=wrap(b)
    elif swatch in (1,3) and stem not in ('latch','shutter'):
        cold=field(b,BLUE if swatch==1 else GOLD,side)
    elif stem=='latch' and side=='north':
        b.tone[:]=2
        cold=b.finish(GOLD)
    else:
        cold=iron(b,stem,swatch==2,side)
    kind=0
    if swatch==5 or (stem=='socket' and side=='south'): kind=1
    if stem in ('rune','forked_rune','tang','mark','spine_gem') and side=='south': kind=2
    if stem=='latch' and side=='north': kind=3
    if stem in ('chisel_face','chisel_back','cutting_land','forged_web'): kind=4
    if kind:
        hot=light_tile(brush(),stem,side,kind,e)
        if hot.maps['emissive'].any(): return hot,cold,kind
    return cold,cold,0

def pack(model):
    groups={g['uuid']:g['name'] for g in model['groups']}
    owners={element:groups[node['uuid']] for node in walk(model['outliner'])
            for element in node['children'] if isinstance(element,str)}
    tiles,base,kinds,uvs={},{},{},{}
    for i,e in enumerate(model['elements']):
        for j,f in enumerate(bb.FACES):
            k=e['name'],f
            tiles[k],base[k],kinds[k]=island(e,f,i*19+j,owners[e['uuid']])
    defaults=dict(albedo=[16,18,27,255],normal=[128,128,255],roughness=151,
                  metallic=0,height=128,emissive=[0,0,0])
    def blank():
        return {k:np.tile(np.uint8(c),(ATLAS,ATLAS,1)) if isinstance(c,list)
                else np.full((ATLAS,ATLAS),c,np.uint8) for k,c in defaults.items()}
    hot,cold=blank(),blank()
    heat=np.zeros((ATLAS,ATLAS),np.uint8)
    skyline=np.zeros(ATLAS,int)
    for k in sorted(tiles,key=lambda k:tiles[k].size[::-1],reverse=True):
        w,h=tiles[k].size
        levels=np.lib.stride_tricks.sliding_window_view(skyline,w+6).max(1)
        x=int(levels.argmin())
        y=int(levels[x])
        skyline[x:x+w+6]=y+h+6
        assert y+h+6<=ATLAS,(k,y)
        uvs[k]=[x+2,y+2,x+w+2,y+h+2]
        region=np.s_[y:y+h+4,x:x+w+4]
        for maps,source in [(hot,tiles[k]),(cold,base[k])]:
            for channel,arr in source.maps.items():
                maps[channel][region]=np.pad(arr,[(2,2),(2,2)]+[(0,0)]*(arr.ndim-2),'edge')
        heat[region]=np.where(hot['emissive'][region].any(2),kinds[k],0)
    print('Atlas occupied height',int(skyline.max()))
    for e in model['elements']:
        for f in bb.FACES:
            e['faces'][f]=dict(uv=uvs[e['name'],f],texture=0)
    model['resolution']=dict(width=ATLAS,height=ATLAS)

    # Reload the persisted files for the supplied audit. No changes to the
    # audit code or to the six installed pigment recipes.
    reports=[]
    for data,bank,prefix in [(hot,tiles,''),(cold,base,'dormant_')]:
        for channel,img in data.items():
            tex.save_channel(TEX/(prefix+channel+'.png'),channel,img)
        reload={k:np.asarray(Image.open(TEX/(prefix+k+'.png'))) for k in data}
        reports.append(tex.audit_deai_textures(bank,uvs=uvs,atlas=reload))
        mer=np.dstack([data['metallic'],data['emissive'].max(2),data['roughness']])
        tex.save_channel(TEX/(prefix+'mer.png'),'mer',mer)
    report=reports[0]
    report['dormant']=reports[1]
    report['light_pixels_by_family']={}
    for i,n in enumerate(('skull','runes','phials','grinds'),1):
        report['light_pixels_by_family'][n]=sum(int(t.maps['emissive'].any(2).sum()) for k,t in tiles.items() if kinds[k]==i)
    report['phials']=sum(v==3 for v in kinds.values())
    report['unauthorized_emission_pixels']=sum(int(t.maps['emissive'].any(2).sum()) for k,t in tiles.items() if not kinds[k])
    assert report['phials']==5 and not report['unauthorized_emission_pixels']
    assert not cold['emissive'].any()
    # Different phases for the haunting, inlaid runes, rear windows and weld.
    cycles=np.array([[1.00,.99,.94,.88,.84,.86,.92,.97],
                     [.93,.97,1,.97,.92,.89,.87,.90],
                     [.94,.98,1,.99,.96,.94,.91,.92],
                     [1,.995,.985,.97,.96,.967,.978,.994]])
    strip=[]
    for i in range(8):
        factor=np.r_[0,cycles[:,i]][heat]
        frame=np.rint(hot['emissive']*factor[:,:,None]).astype('uint8')
        assert not frame[heat==0].any()
        assert tex.pixel_defects(frame,'emissive')==(0,0)
        strip.append(frame)
    strip=np.vstack(strip)
    assert tex.pixel_defects(strip,'emissive')==(0,0)
    tex.save_channel(TEX/'emissive_anim.png','emissive',strip)
    Image.fromarray(heat*50).save(TEX/'charge_zones.png')
    report.update(flipbook=dict(frames=8,fps=10,orphans=0,checkers=0,leaks=0),ppu=4,inscription_face_ppu=12,padding=2)
    return report

def walk(nodes):
    for node in nodes:
        if isinstance(node,dict):
            yield node
            yield from walk(node['children'])

def attach(model):
    model['name']='Gogmazios_CB'
    model['model_identifier']='promised_abyss'
    model['textures']=[]
    model['texture_groups']=[]
    def add(name,ch,group=None):
        path=TEX/(name+'.png')
        w,h=Image.open(path).size
        source='data:image/png;base64,'+base64.b64encode(path.read_bytes()).decode()
        d=dict(name=path.name,uuid=uid(name),id=str(len(model['textures'])),internal=True,
               file_format='png',path='',visible=True,pbr_channel=ch,width=w,height=h,
               uv_width=w,uv_height=w,render_mode='default',source=source)
        if group:d['group']=uid(group)
        if name=='emissive_anim':
            d.update(fps=10,frame_time=2,frame_order_type='loop',render_mode='emissive')
        model['textures'].append(d)
    for group,prefix in [('Promised Abyss · dormant','dormant_'),('Promised Abyss · discharge','')]:
        model['texture_groups'].append(dict(name=group,uuid=uid(group),is_material=True,material_config={}))
        for key in ('albedo','normal','height','mer'):
            add(prefix+key,'color' if key=='albedo' else key,group)
    for n in ['roughness','metallic','emissive','charge_zones','emissive_anim']:add(n,'color')
    MODEL.write_text(json.dumps(model,ensure_ascii=False,separators=(',',':'))+'\n')

def validate(scene,report):
    clay=bb.BBScene(W1)
    assert len(scene.elements)==len(clay.elements)==len(scene.bb['elements'])==430
    assert all({k:v for k,v in e.items() if k!='faces'}==
               {k:v for k,v in clay.elements[i].items() if k!='faces'} for i,e in scene.elements.items())
    assert all(scene.groups[k]==g for k,g in clay.groups.items())
    def verts(s,clip,f):return s.collect_quads(clip,f/FPS)[1]
    def error(a,b): return float(np.linalg.norm(a-b,axis=1).max())
    def ctrl(clip,f):
        return np.asarray(bb.eval_channel(scene.clips[clip].get(CONTROL,{}).get('position'),f/FPS,ZERO))
    report.update(cubes=len(scene.elements),meshes=0,min_bb=round(min(min(np.subtract(e['to'],e['from'])) for e in scene.elements.values()),6),
                  pose_errors_bb={},joins_bb={},charge_joins={})
    for a,f,c in [(SHEATH,0,SHEATH),(SNS,0,'sns_drawn'),(MORPH,64,'morph_dock_mid'),(AXE,0,'axe_mode_split')]:
        report['pose_errors_bb'][c]=error(verts(scene,a,f),verts(clay,c,0))
    for a,f,b in [(SHEATH,96,SNS),(SNS,72,SNS),(SNS,72,MORPH),(MORPH,96,AXE),
                  (AXE,96,AXE),(AXE,96,SAED),(SAED,96,AXE)]:
        k=a+' -> '+b
        report['joins_bb'][k]=error(verts(scene,a,f),verts(scene,b,0))
        report['charge_joins'][k]=float(abs(ctrl(a,f)-ctrl(b,0)).max())
        if ctrl(a,f).any():assert (f*10//24)%8==0
    for field in ('pose_errors_bb','joins_bb','charge_joins'):
        assert max(report[field].values())<=1e-6,report[field]
    assert not any(ctrl(c,i).any() for c in (SHEATH,SNS) for i in range(97))
    REPORT.write_text(json.dumps(report,indent=2)+'\n')
    print('Audited',report['faces'],'islands.',report['pose_errors_bb'],report['joins_bb'])

def export():
    model=json.loads(W1.read_text())
    TEX.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    animation(model)
    report=pack(model)
    attach(model)
    scene=bb.BBScene(MODEL)
    validate(scene,report)

# -------------------- Photographs from native readback -----------------------
class Studio:
    def __init__(self):
        self.scene=bb.BBScene(MODEL)
        self.layers={t['name'][:-4]:a['arr'] for t,a in zip(self.scene.bb['textures'],self.scene.textures)}
        self.zones=self.layers['charge_zones'][:,:,0]//50

    def materials(self,clip,frame):
        ctl=self.scene.clips[clip].get(CONTROL,{}).get('position')
        soul,words,edge=bb.eval_channel(ctl,frame/24,ZERO)
        phase=(int(frame*10/24)%8)*ATLAS
        gain=np.array([0,soul,words,words,edge],float)[self.zones]
        light=self.layers['emissive_anim'][phase:phase+ATLAS,:,:3]
        # The steel substrate persists through the heat cycle. The dormant
        # material is also what the viewport driver illuminates in Blockbench.
        mer=self.layers['dormant_mer']
        return dict(albedo=self.layers['dormant_albedo'],normal=self.layers['dormant_normal'][:,:,:3],
                    roughness=mer[:,:,2],metallic=mer[:,:,0],
                    emissive=np.floor(light*gain[:,:,None].astype(float)+.500001).clip(0,255).astype('uint8'))

    def quads(self,clip,frame,part=None):
        tree=self.scene.bb['outliner'][0]
        children=tree['children']
        tree['children']={'shield':children[:1],'sword':children[1:]}.get(part,children)
        try:
            return self.scene.collect_quads(clip,frame/24)[0]
        finally:
            tree['children']=children

    def photo(self,clip,frame,w,h,yaw=0,pitch=0,roll=0,part=None,focus=None,
              scale=None,margin=1.065,exposure=1.0,ss=1):
        q=self.quads(clip,frame,part)
        R=bb.matrix_zyx(pitch,0,roll)@bb.matrix_zyx(0,yaw,0)
        q=[(v@R.T,uv,t) for v,uv,t in q]
        W,H=w*ss,h*ss
        view=pbr.camera([0,0,1],q,W,H,margin)
        if scale:
            mat=np.diag([scale*ss,-scale*ss,1.])
            view=mat,np.array([W*.5,H*.5,0])-mat@R@np.asarray(focus)
            # The supplied rasterizer expects all boxes to meet the viewport.
            def meets(v):
                xy=(v@view[0]+view[1])[:,:2]
                return np.all(xy.max(0)>0) and np.all(xy.min(0)<[W,H])
            q=[k for k in q if meets(k[0])]
        mask,points=pbr.raster(q,view,W,H)
        maps=self.materials(clip,frame)
        # A far lamp removes the example studio's orange point source.
        # The two real key/rim visibility passes still use the full relief.
        rgb,em=pbr.shade(q,points,view[0][:,2],maps,np.array([0.,0.,9000.]))
        zbuf=np.full((H,W),-1000,np.float32)
        zbuf[mask]=points[:,2]
        yy,xx=np.nonzero(mask)
        # Short contact shadows in the recesses. Discount the slope of the face.
        occ=np.zeros(len(points),np.float32)
        nx,ny,nz=points[:,11:].T
        pix=view[0][0,0]
        for j in range(12):
            a=j*np.pi/3+.32*(j//6)
            r=(.13,.41)[j//6]
            dx,dy=round(pix*r*np.cos(a)),round(pix*r*np.sin(a))
            dz=zbuf[(yy+dy).clip(0,H-1),(xx+dx).clip(0,W-1)]-points[:,2]
            gap=(dz*nz+(nx*dx-ny*dy)/pix-.015)/r
            occ+=np.clip(gap,0,1)*np.clip(1-abs(dz)*.35,0,1)
        base=np.maximum(0,rgb-1.55*em)*(1-occ*.06)[:,None]*exposure
        rgb=base+em*1.49
        upper=np.maximum(0,rgb-.72)
        rgb=np.minimum(.72,rgb)+.28*upper/(.28+upper)
        srgb=np.where(rgb<=.0031308,rgb*12.92,1.055*rgb**(1/2.4)-.055)
        rgba=np.zeros((H,W,4),np.uint8)
        rgba[mask,:3]=np.rint(srgb*255).astype('uint8')
        rgba[mask,3]=255
        im=Image.fromarray(rgba)
        lit=np.zeros((H,W,3),np.uint8)
        lit[mask]=np.rint(255*em**.68).astype('uint8')
        light=Image.fromarray(lit)
        if ss>1:
            im=im.resize((w,h),Image.Resampling.LANCZOS)
            light=light.resize((w,h),Image.Resampling.LANCZOS)
        return im,light

# ------------------------------ Plates --------------------------------------
PAPER='#e4e4e0'
INK='#182132'
COPPER='#81582c'
PALE='#f3eee4'
GILT='#d2b47a'
SUB='#536172'
def text(im,pos,words,size,colour=INK,style='title',anchor='lm'):
    faces={'title':('Supplemental/Baskerville',4),'roman':('Supplemental/Baskerville',0),
           'han':('Supplemental/Songti',6),'body':('Avenir Next',5),
           'small':('Avenir Next',2),'num':('Avenir Next Condensed',2),'mono':('Menlo',0)}
    face,idx=faces[style]
    f=ImageFont.truetype('/System/Library/Fonts/'+face+'.ttc',size,index=idx)
    ImageDraw.Draw(im).text(pos,words,font=f,fill=colour,anchor=anchor)

def line(im,p,q,col='#a7b0b4',width=2):
    ImageDraw.Draw(im).line([p,q],fill=col,width=width)

def banner(im,subtitle):
    w=im.width
    d=ImageDraw.Draw(im)
    d.rectangle((0,0,w,175),INK)
    for dx,dy in [(47,65),(31,46),(12,18)]:
        d.line([(95,86-dy),(95+dx,86),(95,86+dy),(95-dx,86),(95,86-dy)],GILT,4,joint='curve')
    text(im,(183,93),'Promised Abyss',95,PALE,'roman')
    text(im,(909,90),'巨戟龙盾斧',56,GILT,'han')
    text(im,(w-52,91),subtitle,38,PALE,'small','rm')

def panel(im,bounds,i,title,sub,fill):
    x,y,w,h=bounds
    d=ImageDraw.Draw(im)
    d.rectangle((x,y,x+w-1,y+h-1),fill)
    line(im,(x,y),(x,y+h))
    line(im,(x,y),(x+w,y))
    text(im,(x+42,y+58),f'{i:02}',46,COPPER,'num')
    line(im,(x+111,y+36),(x+111,y+80),COPPER)
    text(im,(x+139,y+62),title,50)
    text(im,(x+43,y+120),sub,30,SUB,'body')
    line(im,(x+42,y+162),(x+w-42,y+162))

def paste(im,xy,pair,shadow=14,bloom=0):
    pic,lit=pair
    x,y=xy
    mask=pic.getchannel('A')
    if shadow:
        sigma=shadow
        alpha=mask.filter(ImageFilter.GaussianBlur(sigma)).point(lambda n:round(n*.27))
        im.paste('#11192c',(x+sigma,y+sigma,x+sigma+pic.width,y+sigma+pic.height),alpha)
    if bloom and lit.getbbox():
        # Only the surrounding air receives bloom. Opaque material pixels
        # are composited last, preserving the dark borders at every seal.
        patch=np.array(im.crop((x,y,x+pic.width,y+pic.height)),np.float32)
        for radius,k in [(bloom,.40),(3*bloom,.17)]:
            patch+=np.asarray(lit.filter(ImageFilter.GaussianBlur(radius)),np.float32)*k
        im.paste(Image.fromarray(np.uint8(patch.clip(0,255))),xy)
    im.paste(pic,xy,pic)

def hero(s):
    # The line of the blade runs from the far shoulder up through the light.
    w,h=2560,2880
    im=Image.new('RGB',(w,h))
    for row in range(0,h,160):
        y,x=np.ogrid[row:min(h,row+160),:w]
        u=x.astype('f')/w
        v=y.astype('f')/h
        pool=np.exp(-3.2*((u-.44)**2+(v-.42)**2))
        back=np.exp(-6.9*((u-.37)**2+(v-.40)**2))
        silk=np.exp(-12.5*(v-.84*u-.085)**2)
        key=np.exp(-46*(v-.83*u-.095)**2)
        shade=np.exp(-4.2*((u-.97)**2+(v-.03)**2))
        col=np.array([13,18,30],dtype='f')+pool[...,None]*[39,47,54]+back[...,None]*[43,50,51]
        col+=silk[...,None]*[22,24,23]+key[...,None]*[11,12,14]-shade[...,None]*[7,8,12]
        im.paste(Image.fromarray(np.uint8(col.clip(0,255))),(0,row))
    # A fine engraved register around the cutting head stays behind the silhouette.
    over=Image.new('RGBA',(w,h))
    d=ImageDraw.Draw(over)
    a,b=1015,1150
    for r,width,alpha in [(781,2,67),(797,1,69),(855,2,36)]:
        d.arc((a-r,b-r,a+r,b+r),-95,203,(228,213,175,alpha),width)
    for j in range(-18,40):
        t=math.radians(5*j)
        r=821 if j%6==0 else 807
        d.line([(a+rad*math.cos(t),b+rad*math.sin(t)) for rad in (798,r)],fill=(233,220,193,80),width=2)
    im.paste(over,(0,0),over)
    del over
    photo=s.photo(AXE,0,2460,2760,-24,-4,40,margin=1.045,exposure=1.07)
    paste(im,(50,59),photo,34,19)
    text(im,(2430,185),'17    /    GOGMAZIOS',45,GILT,'small','rm')
    line(im,(1745,258),(2430,258),GILT,3)
    text(im,(2438,413),'Promised',177,PALE,'roman','rm')
    text(im,(2438,595),'Abyss',190,PALE,'roman','rm')
    text(im,(2428,769),'巨 戟 龙 盾 斧',56,GILT,'han','rm')
    line(im,(128,2550),(768,2550),GILT,3)
    text(im,(126,2640),'CHARGE BLADE',52,PALE,'small')
    text(im,(126,2727),'Split axe    /    Charged',47,'#cad5df','body')
    im.save(OUT/'pbr_hero.png')

def showcase(s):
    im=Image.new('RGB',(4520,3520),PAPER)
    banner(im,'17   /   GOGMAZIOS     ·     CHARGE BLADE     /     MATERIAL STUDIES')
    top,mid=176,1776
    light,grey,blue='#eae8e2','#d9ddde','#bcc5ce'
    panels=[((0,top,1050,1600),'Coffin shield','Sheathed    /    Front +Z and edge profile',light),
            ((1050,top,1380,1600),'Sword and shield','Drawn    /    Open crescent and leather grips',grey),
            ((2430,top,2090,1600),'Rear fittings','Rear −Z    /    Dorsal channel, five phials, transverse grip and cuff',light),
            ((0,mid,970,1744),'Split pole-axe','Front +Z    /    40.05% spear rise',grey),
            ((970,mid,1890,1744),'The fifth seal','Charged    /    Recessed sulphur skull and heated cutting bevels',blue),
            ((2860,mid,1660,1744),'Iron and inscription','Sword crossguard    /    Seals in the closed coffin',light)]
    for i,(box,title,sub,bg) in enumerate(panels): panel(im,box,i+1,title,sub,bg)
    def mount(x,y,w,h,clip,f,*angle,bloom=0,**kw):
        paste(im,(x,y),s.photo(clip,f,w,h,*angle,**kw),12,bloom)
    mount(43,366,538,1351,SHEATH,0,0,0,0,ss=2)
    mount(605,366,368,1351,SHEATH,0,90,0,0,ss=2)
    mount(1080,367,1320,1352,SNS,21,-19,6,7,ss=2)
    mount(2465,365,626,1353,SNS,0,180,0,0,part='shield',ss=2)
    mount(3098,365,911,1353,SNS,0,-121,19,-17,part='shield',ss=2)
    text(im,(4243,465),'FOLDED',29,COPPER,'small','mm')
    mount(4028,523,430,1081,MORPH,48,169,5,0,part='shield',ss=2)
    mount(45,1974,880,1492,AXE,0,0,0,0,bloom=8,ss=2)
    mount(1010,1980,1808,1480,AXE,0,-7,5,0,focus=(0,-4.34,.82),scale=76,bloom=13)
    mount(2898,1980,826,1480,SNS,0,22,7,-6,part='sword',focus=(-10.5,-11.41,-.36),scale=80)
    mount(3759,1980,720,1480,SHEATH,0,-14,-6,0,focus=(0,5.08,1.69),scale=77)
    im.save(OUT/'showcase_sheet.png')

def motion(s):
    steps=[(556,'Coffin','01    /    Sheathed',SHEATH,0,(0,0,0)),
           (715,'Draw','02    /    Combat guard',SNS,22,(-10,4,3)),
           (512,'Fold','03    /    Alignment',MORPH,48,(164,5,0)),
           (592,'Dock','03    /    Spine insertion',MORPH,64,(-24,10,11)),
           (622,'Latch','03    /    Full extension',MORPH,96,(0,0,0)),
           (1215,'SAED','05    /    Impact and discharge',SAED,52,(-15,9,16))]
    im=Image.new('RGB',(sum(t[0] for t in steps),1480),PAPER)
    banner(im,'24 FPS    /    MORPH AND DISCHARGE')
    x=0
    for i,(w,title,sub,c,f,angle) in enumerate(steps):
        bg=['#eae8e2','#dde0df','#d5dadd','#cdd3d8','#c0c9d2','#acbac9'][i]
        panel(im,(x,176,w,1304),i+1,title,sub.split('    /    ')[1],bg)
        pic=s.photo(c,f,w-48,991,*angle,ss=2)
        paste(im,(x+23,362),pic,10,9)
        line(im,(x+42,1374),(x+w-42,1374),'#919eaa')
        text(im,(x+42,1427),c,26,INK,'mono')
        text(im,(x+w-42,1427),f'F{f:02}',27,INK,'mono','rm')
        x+=w
    im.save(OUT/'morph_strip.png')

def diagnostics(_studio):
    im=Image.new('RGB',(3*906,2080),'#202837')
    banner(im,'SIX CHANNELS     /     768 × 768')
    for i,(name,desc) in enumerate([('albedo','sRGB'),('normal','Tangent  +Y'),('height','Linear'),
            ('roughness','Linear'),('metallic','Linear'),('emissive','RGB  /  Peak')]):
        x,y=68+906*(i%3),224+927*(i//3)
        text(im,(x,y+24),name.capitalize(),48,PALE)
        text(im,(x+768,y+27),desc,29,'#c1cddd','body','rm')
        img=Image.open(TEX/(name+'.png')).convert('RGB')
        im.paste(img,(x,y+80))
        ImageDraw.Draw(im).rectangle((x-1,y+79,x+768,y+848),None,'#485363',1)
    im.save(OUT/'pbr_channels_sheet.png')

if __name__ == '__main__':
    if '--preview' not in sys.argv: export()
    studio=Studio()
    for routine in (hero,showcase,motion,diagnostics):
        print('Rendering',routine.__name__,flush=True)
        routine(studio)
