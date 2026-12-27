#!/usr/bin/python3
"""Ostrak Oblivion V3.5. Sculpt four shared seal dies, paint the materials once,
then colour the same engraved cuts with five independent elemental ramps.
Run with /usr/bin/python3 -B Source/build_gogmazios_gs_v35.py.
"""
import base64
from functools import lru_cache
import io
import json
import math
from pathlib import Path
import shutil
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.dont_write_bytecode = True
import build_gogmazios_gs_v3 as v3
from build_gogmazios_gs_v3 import (W1, MODEL, TEX, PRE, SIZE, PAD, IRON, STONE, GOLD,
                                    IDLE, BACK, RISE, PULSE, HIT, FPS, bb, ink, uid)

PRIMARY = 'fire_blast'
RAMPS = {
    PRIMARY:          ('8c180f', 'd94f1c', 'f2a33a', 'fff1c8'),
    'dragon_violet':  ('4c1248', 'a81e4a', 'c44dff', 'f0c4ff'),
    'thunder_gold':   ('7a4c10', 'dca026', 'ffe15a', 'fff9d6'),
    'ice_cyan':       ('14486b', '2ca9d4', '8ee8ff', 'e8fbff'),
    'poison_green':   ('1b4d2e', '45a86b', '95e8b2', 'dcffea'),
}
NAMES = dict(zip(RAMPS, ('Fire / Blast', 'Dragon', 'Thunder', 'Ice', 'Poison')))
# X, Y, across flats, activation threshold, in ascending order.
SEALS = {'heel': (0, 10.50, 4.08, 16), 'cross': (0, 32.70, 4.00, 214),
         'west': (-3.18, 39.04, 3.22, 232), 'east': (3.18, 39.04, 3.22, 232)}
VIEWS = ('north','south')
BEAT = (.86,.94,1.,.95,.87,.82,.80,.82)


def model_path(element):
    return MODEL.parent/'Variants'/f'Gogmazios_GS_{element}.bbmodel'


def tex_dir(element):
    return TEX/'Variants'/element


def palette(element):
    return np.array([(0,0,0)]+[tuple(bytes.fromhex(c)) for c in RAMPS[element]],np.uint8)


def sculpt():
    m=json.loads(W1.read_text())
    owner=v3.parents(m)
    old={g['uuid'] for g in m['groups'] if g['name'].endswith('_locks')}
    m['groups']=[g for g in m['groups'] if g['uuid'] not in old]
    m['elements']=[e for e in m['elements'] if not owner[e['uuid']].endswith('_locks')]
    root=next(g['uuid'] for g in m['groups'] if g['name']=='monolith')
    blade=next(n for n in m['outliner'][0]['children'] if n['uuid']==root)
    blade['children']=[n for n in blade['children'] if n['uuid'] not in old]
    for tag,(x,y,d,_) in SEALS.items():
        name='medallion_'+tag
        children=[]
        blade['children'].append(dict(uuid=uid(name),children=children))
        m['groups'].append(dict(name=name,uuid=uid(name),origin=[x,y,0],rotation=[0]*3,
                                export=True,visibility=True,locked=False,isOpen=False))
        def billet(suffix,delta,extent,spin):
            p=np.array([x,y,0])+delta
            r=np.array(extent)/2
            key=uid(name+'/'+suffix)
            children.append(key)
            m['elements'].append({'type':'cube','name':tag+'_'+suffix,'uuid':key,
                'origin':p.round(6).tolist(),'from':(p-r).round(6).tolist(),
                'to':(p+r).round(6).tolist(),'rotation':[0,0,spin],
                'box_uv':False,'autouv':0,'rescale':False,'shade':True,
                'visibility':True,'export':True,'faces':{k:{} for k in bb.FACES}})
        # Four intersecting flats through the stone make a single solid boss.
        # The square inscribed die is hidden under the lip at its corners.
        # Both stamps read upright. No duplicate surface or floating signet.
        width=d*math.tan(math.pi/8)
        rim=.385 if d>3.5 else .32
        for j in range(4):
            billet('bed_%d'%j,0,[d,width,4.444+j*.012],45*j)
        billet('die',0,[.702*d,.702*d,4.54],0)
        for j in range(8):
            theta=math.pi*j/4
            radius=(d-rim)/2
            billet('lip_%d'%j,[-radius*math.sin(theta),radius*math.cos(theta),0],
                   [width,rim,5.36+.036*(j%2)],45*j)
    return m


# Hand-set blade-space flow lines. Each group is an offset bundle with
# broad pools of shadow, a crest and a tapering return. Coordinates stay
# fixed when the stone crosses from its large face onto a splayed flank.
@lru_cache(maxsize=1)
def currents():
    scale=8
    size=(12*scale,42*scale)
    pigment=Image.new('L',size,2)
    relief=Image.new('L',size,127)
    pen,tool=ImageDraw.Draw(pigment),ImageDraw.Draw(relief)
    def fold(col,path,thickness,raise_by):
        pts=np.array(path,float)
        assert (len(pts)-1)%3==0 and len(thickness)==(len(pts)+2)//3
        for j in range(len(thickness)-1):
            a,b,c,d=pts[j*3:j*3+4]
            t=np.linspace(0,1,35)[:,None]
            u=1-t
            line=a*u**3+3*b*u*u*t+3*c*u*t*t+d*t**3
            perp=(u*u*(b-a)+2*t*u*(c-b)+t*t*(d-c))[:,::-1]*[-1,1]
            perp/=np.maximum(np.linalg.norm(perp,axis=1)[:,None],1.e-8)
            off=(thickness[j]*u+thickness[j+1]*t)*perp/2
            shape=np.vstack((line-off,(line+off)[::-1]))
            vertices=[tuple(v) for v in np.rint((shape+[6,-4])*scale).astype(int)]
            pen.polygon(vertices,fill=col)
            tool.polygon(vertices,fill=127+raise_by)
    # An upturned wave at the broad end flows behind the two small seals.
    tide=[(-5,34),(-3.2,35.4),(-4.6,39.8),(-1.3,41.4),
          (1.35,42.9),(5.38,41.1),(3.02,38.06),(1.5,36.22),(-1,35.4),(-1.22,31.1)]
    fold(1,tide,[.8,2.6,1.9,.1],-2)
    fold(2,tide,[.4,1.84,1.3,0],0)
    fold(3,tide,[0,.6,.36,0],2)
    fold(2,[(-2,41.03),(1,42.85),(4.76,40.96),(2.85,37.86)],[0,.23],0)
    fold(1,[(-4.1,31),(-1.6,33.3),(-3.5,37.41),(-.79,39.51),
            (1.1,41.02),(3.31,39.73),(1.23,37.97),(-.3,36.52),(-1.84,38.81),(.33,39.12)],
         [.12,.68,.62,0],-1)
    fold(3,[(-3.1,31),(-.5,33.1),(-2.9,37.59),(-.14,39.11)],[0,.22],1)
    fold(1,[(3.8,27),(2.7,30.4),(.13,31.24),(2.35,34.02),(3.9,35.93),(5,36.09),(5.41,39)],
         [.11,1.1,.29],-1)
    fold(3,[(5,36),(2.12,34.1),(.93,32.34),(3.2,30.47)],[.13,.17],1)
    # Broken folds down the margins turn away from the eight lines.
    fold(1,[(-4.22,33),(-.31,33.7),(-.06,30.94),(-2.14,28.55),
            (-4.36,25.84),(-4.72,23.22),(-3.94,19.11)],
         [.15,.93,1.18],-1)
    fold(3,[(-4.34,24.51),(-4.44,28.4),(-.21,28.63),(-.81,32.26)],[.12,.19],1)
    fold(1,[(.44,31.63),(2.91,29.33),(4.41,25.22),(3.68,22.54),
            (2.68,19.44),(3.25,17.27),(2.23,16.41)],[.32,.83,.22],-1)
    fold(3,[(1.31,30.15),(3.99,28.3),(4.64,24.5),(3.78,22.08)],[0,.13],1)
    fold(1,[(-4.6,20.12),(-3.59,18.33),(-3.81,15.68),(-.41,14.8),
            (1.54,14.29),(2.16,17.1),(3.55,16.97)],[.13,.6,0],-1)
    # The lower eddy wraps the heel medallion and doubles back into the barb.
    under=[(-4.06,10.08),(-1.76,10.14),(-2.49,13.75),(.26,13.77),
           (3.52,13.84),(1.85,9.42),(3.7,8.31)]
    fold(1,under,[.81,1.93,.59],-2)
    fold(2,under,[.42,1.14,.28],0)
    fold(3,under,[0,.34,.07],2)
    fold(1,[(-3.53,6.18),(-2.11,9.41),(-.65,7.05),(1.52,9.51),
            (2.97,11.10),(.65,13.52),(-1.63,11.86)],[.62,.93,.24],-2)
    fold(3,[(-2.92,5.04),(-3.01,8.96),(.63,6.89),(1.79,9.12)],[0,.32],1)
    fold(1,[(4,18.41),(4.62,16.39),(2.72,15.63),(2.98,13.07),
            (3.53,10.68),(4.55,12.12),(4.15,13.61)],[.48,.74,.18],-1)
    # Inward curls meet the triangle seals, leaving a clear line through
    # the middle of the text. A narrower return catches the light.
    fold(1,[(-2.36,27.64),(-1.83,26.20),(1.52,27.73),(1.16,28.82),
            (.81,30.08),(-1.16,29.74),(-.65,28.64)],[.16,.48,.03],-1)
    fold(3,[(-1.8,26.33),(-.21,27.35),(1.95,26.76),(1.39,29.08)],[.02,.16],1)
    fold(3,[(-2.22,28.99),(-1.07,29.23),(-.44,31.06),(.85,29.74)],[.2,.02],1)
    fold(1,[(-3.33,24.05),(-2.60,24.80),(-2.22,27.18),(.32,26.63)],[.58,.04],-1)
    fold(3,[(-3.26,22.94),(-3.32,25.22),(-2.09,26.41),(-1.5,26.76)],[.09,.04],1)
    fold(1,[(3.76,21.20),(2.74,20.50),(3.08,18.17),(1.87,17.35),
            (1.21,16.82),(1.09,16.24),(.82,15.80)],[.06,.26,.12],-2)
    fold(3,[(3.54,20.01),(3.33,17.53),(1.91,17.98),(1.42,16.49)],[.17,.04],1)
    fold(1,[(2.92,16.33),(.7,15.08),(-.82,17.41),(-1.51,15.64),
            (-2.04,14.26),(-.43,13.23),(.48,14.0)],[.08,.42,.07],-1)
    fold(3,[(-2.32,14.44),(-1.51,17.84),(.65,14.77),(2.14,15.77)],[.21,.04],2)
    fold(1,[(-1.97,5.62),(-.57,6.9),(1.21,5.72),(1.52,7.4),
            (1.72,8.96),(-.96,8.37),(-.44,7.18)],[.1,.65,.04],-1)
    fold(3,[(-1.71,5.32),(-.55,6.53),(1.3,5.6),(1.79,7.34)],[.08,.20],1)
    return np.asarray(pigment),np.asarray(relief)


def stone_surface(e,side,w,h):
    x,y,_=v3.coordinates(e,side,w,h)
    i=np.floor((x+6)*8).astype(int)
    j=np.floor((y-4)*8).astype(int)
    tone,heights=currents()
    p=np.clip(j,0,len(tone)-1),np.clip(i,0,tone.shape[1]-1)
    return ink.channels(STONE,tone[p],heights[p])


def brushed(e,side,g,index):
    dx,dy,dz=np.subtract(e['to'],e['from'])
    # Keep the coarser bevel planes. Cut the fine hammer striations at
    # eight samples/BB. Short staggered strokes temper the diagonal grain.
    width=dx if side in VIEWS else dz
    w,h=round(width*8),round(dy*8)
    b=ink.Brush(w,h,side,index)
    outer=e['name'].endswith('chamfer')
    near=(g=='east_armour')==(side=='south')
    u=b.u if near else 1-b.u
    x=(u-.5)*w
    y=b.y.astype(float)
    slant=.77 if near else -.69
    shear=y+slant*x+.004*x*y/9+.27*np.sin(y*.14)
    t=b.tone
    t.fill(2)
    b.height.fill(127)
    b.dab((u>.72)&(b.v<.72),3,129)
    b.dab((u<.2)|(b.v>.95),1,125)
    b.dab((u<.065)&(b.v>.18),2,128)
    if outer:
        b.dab((u<.58)&(u>.35),3,128)
        b.dab((u>.88)&(b.v>.24),2,128)
    # Bands of planer pressure alternate with long uncut flats.
    for start,end,left,right in [(6,24,.31,.92),(36,43,.14,.61),(69,88,.04,.73),
                                 (102,106,.3,.86),(149,166,.36,.93),(195,213,.17,.85),
                                 (218,223,.28,.91),(245,256,.08,.72)]:
        b.dab((shear>=start)&(shear<end)&(u>left)&(u<right),3 if outer else 2,129)
    # Uneven strike lengths and paired shallow valleys on each metal flat.
    strokes=[(9,.13,.76),(17,.04,.53),(21,.24,.92),(36,.37,.84),(49,.05,.59),
             (55,.36,.97),(63,.05,.76),(78,.21,.63),(83,.06,.9),(93,.31,.92),
             (104,.14,.73),(115,.39,.84),(126,.15,.56),(133,.25,.95),(151,.02,.51),
             (155,.08,.72),(163,.25,.78),(172,.49,.97),(183,.09,.67),(191,.33,.97),
             (203,.18,.75),(210,.21,.66),(219,.03,.93),(229,.41,.97),(241,.08,.63),
             (247,.16,.92),(260,.45,.93)]
    for j,(start,lo,hi) in enumerate(strokes):
        distance=shear-start-(3 if not near else 0)+.13*x*math.sin(j*2.71)
        cut=(u>=lo)&(u<=hi)
        b.dab(cut&(distance>=.5)&(distance<2.4),1 if j in (2,8,14,22) else 2,124)
        b.dab(cut&(distance>=-1.1)&(distance<.5),4 if outer and j in (0,3,7,10,15,18,22,25) else 3,131)
    for a,z in ((.058,.162),(.269,.343),(.572,.619),(.719,.78),(.86,.928)):
        b.dab((u>.89)&(b.v>a)&(b.v<z),4 if outer else 3,131)
    return ink.channels(IRON,t,b.height)


# Individual chisel strokes in a 40 unit round cartouche. Open joints and
# forked terminals echo the worn three-pronged mark in the reference.
CUTS={
    'heel': [
        [(4,24),(10,12),(14,10),(9,23),(7,27)],
        [(15,9),(19,6),(17,19),(22,26),(17,25),(13,20)],
        [(21,11),(26,17),(24,26),(21,21)],
        [(27,12),(35,14),(32,18),(30,18),(28,32),(24,35),(27,20)]],
    'cross': [
        [(4,20),(16,8),(20,8),(12,17),(17,25),(13,24),(9,20),(8,26)],
        [(13,16),(24,11),(21,18),(17,19)],
        [(20,20),(23,18),(27,23),(19,33),(16,31),(22,24)],
        [(26,7),(30,10),(30,14),(36,20),(30,27),(28,25),(32,20),(26,16)]],
    'west': [
        [(4,20),(11,11),(16,11),(10,19),(11,26),(8,29)],
        [(13,19),(24,5),(23,13),(19,17),(23,21),(20,24)],
        [(14,24),(22,28),(22,34),(13,28)],
        [(26,13),(34,18),(31,27),(27,30),(29,20),(24,18)]],
    'east': [
        [(5,17),(10,13),(10,22),(15,28),(9,26),(5,23)],
        [(12,14),(18,6),(29,14),(23,14),(19,11),(17,16)],
        [(12,20),(19,16),(26,20),(23,25),(20,20),(15,24)],
        [(32,13),(35,18),(28,24),(26,30),(18,34),(20,29),(24,27),(25,22)]],
}


def register_paint():
    """Describe the ten mixed faces to the same face-aware audit as V3.
    Masks, independent substrate budgets and pure RGB ramps are checked too.
    """
    for body in [IRON,STONE]:
        base=ink.RECIPES[body]
        gold=ink.RECIPES[GOLD]
        for kind in ['dormant',*RAMPS]:
            extra=gold.colors.split()[3:7] if kind=='dormant' else RAMPS[kind]
            label=body+'_'+kind
            ink.RECIPES[label]=ink.Recipe(base.colors+' '+' '.join(extra),
                (min(base.roughness[0],gold.roughness[0]),max(base.roughness[1],gold.roughness[1])),
                (min(base.metallic[0],gold.metallic[0]),max(base.metallic[1],gold.metallic[1])),
                66 if kind=='dormant' else 100,(*base.extra_steps,3,4,5,6))
            if kind!='dormant':
                ink.EMISSIVES.add(label)


def chisel(ground,live,order):
    """Assign four cutting depths. Join a stray tip to the same stroke.
    A black enamel moat separates pigment from the plane of the tablet."""
    a=ground.maps
    body=ground.material
    base=ink.RECIPES[body]
    keys=ink._rgb_key(a['albedo'])
    tone=(keys[...,None]==ink._rgb_key(base.palette)).argmax(2).astype(np.uint8)
    live=live.copy()
    for y,x in zip(*np.nonzero(ink.checker(live))):
        live[y,x:x+2]=True
    h,w=live.shape
    buf=Image.fromarray(live).convert('L')
    shadow=np.array(buf.filter(ImageFilter.MaxFilter(3)))>0
    core=np.array(buf.filter(ImageFilter.MinFilter(3)))>0
    shoulder=live&~np.roll(live,1,axis=0)
    foot=live&~np.roll(live,-1,axis=0)
    # Keep the brightest core to the broadest wedge strokes.
    rows,cols=np.indices((h,w))
    grades=np.full((h,w),2,np.uint8)
    grades[foot]=1
    grades[shoulder]=3
    grades[core]=3
    grades[core & ((cols+rows*.42)%13<5)]=4
    tone[shadow]=0
    tone[live]=grades[live]+16
    height=a['height'].copy()
    height[shadow]=124
    height[live]=120
    for _ in range(6):
        ink.cluster(tone,height)
        live=tone>16
        crossing=ink.checker(live)
        if not crossing.any():
            break
        for y,x in zip(*np.nonzero(crossing)):
            tone[y,x:x+2]=18
            height[y,x:x+2]=120
    assert not ink.checker(live).any()
    # Violet and ice share a 255 blue value on their top two steps.
    # At a diagonal corner, tuck the tip into its neighbouring stroke
    # before quantising to a single MER intensity.
    for y,x in zip(*np.nonzero(ink.checker(np.minimum(tone,19)))):
        if tone[y,x]==20 and tone[y,x+1]>16:
            tone[y,x]=tone[y,x+1]
    assert not ink.checker(tone).any()
    ink.cluster(height,height)
    # A uniform cut depth for the gilt, with the raised edges left in the
    # substrate. Never interpolate the gold normals from a neighbouring UV.
    a['height']=height
    a['normal']=ink.normals(height)
    a['albedo'][~live,:3]=base.palette[tone[~live]]
    a['albedo'][live,:3]=ink.RECIPES[GOLD].palette[tone[live]-14]
    wear=np.clip((height.astype(float)-121)/14,0,1)
    for prop,value,ratio in [('roughness',116,1-wear),('metallic',206,wear)]:
        lo,hi=getattr(base,prop)
        a[prop][:]=np.rint(lo+(hi-lo)*ratio)
        a[prop][live]=value
    ground.material=body+'_dormant'
    levels=np.where(live,tone-16,0).astype(np.uint8)
    return ground,levels,(live*order).astype(np.uint8)


def tablet(e,side):
    w,h=104,572
    tile=stone_surface(e,side,w,h)
    y=e['to'][1]-(np.arange(h)+.5)*(e['to'][1]-e['from'][1])/h
    cuts=[15.06]+[21.6+(i-3.5)*1.25 for i in range(8)]+[28.14]
    index=np.argmin(abs(y[:,None]-np.array(cuts)),axis=1)+1
    return chisel(tile,v3.script(e,w,h),(16+index[:,None]*18))


def seal(e,side):
    tag=e['name'].split('_')[0]
    x,y,d,threshold=SEALS[tag]
    n=round(.702*d*20)
    b=ink.Brush(n,n,side,0)
    u,v=b.u-.5,b.v-.5
    r=np.hypot(u,v)
    b.tone.fill(1)
    b.height.fill(126)
    b.dab(r>.455,0,124)
    b.dab((r>.464)&(r<.499),2,127)
    b.dab((r>.463)&(r<.486)&(u+v<-.19),3,128)
    b.dab((r>.394)&(r<.433)&(v-u>.14),2,127)
    b.dab((r>.38)&(r<.419)&(v+u<-.34),2,127)
    paths=[[(round(4*n*(.5+(a-20)*.021)),round(4*n*(.5+(k-20)*.021)))
            for a,k in path] for path in CUTS[tag]]
    cut=Image.new('L',(n*4,n*4))
    pen=ImageDraw.Draw(cut)
    for path in paths:
        pen.polygon(path,fill=255)
        pen.line(path+[path[0]],fill=0,width=4)
    for a,k,c,d0 in [(8,14,13,9),(27,30,31,26)]:
        pen.line([(.021*n*4*(i-20)+2*n,.021*n*4*(j-20)+2*n) for i,j in [(a,k),(c,d0)]],
                 fill=255,width=7)
    live=np.asarray(cut.resize((n,n),Image.Resampling.BOX))>142
    return chisel(b.finish(IRON),live,threshold)


def mount_iron(e,side):
    name=e['name']
    dx,dy,dz=np.subtract(e['to'],e['from'])
    a,b=(dx,dy) if side in VIEWS else (dx,dz) if side in ('up','down') else (dz,dy)
    rate=8 if side in VIEWS else 4
    w,h=max(1,round(a*rate)),max(1,round(b*rate))
    brush=ink.Brush(w,h,side,0)
    brush.tone.fill(1)
    brush.height.fill(126)
    if '_lip_' in name and side in VIEWS:
        index=int(name[-1])
        if side=='north':
            index=(-index)%8
        level=[3,3,2,2,1,2,2,2][index]
        brush.tone.fill(level)
        brush.dab((brush.v>.59)&(brush.v<.92),max(1,level-1),124)
        brush.dab((brush.v<.25)&(brush.u<.82),min(4,level+1),131)
    elif side in VIEWS:
        # The four buried blanks share a single dark pigment along the mitres.
        brush.tone.fill(0)
    elif '_lip_' in name:
        brush.dab((brush.u<.36)&(brush.v<.86),2,128)
        brush.dab((brush.v<.16)&(brush.u<.48),3,130)
    return brush.finish(IRON)


def face(obj,side,group,i):
    name=obj['name']
    if group.startswith('medallion_'):
        if name.endswith('_die') and side in VIEWS:
            return seal(obj,side)
        tile=mount_iron(obj,side)
    elif group=='indigo_tablet' and side in VIEWS:
        if name=='through_stone':
            return tablet(obj,side)
        dx,dy,dz=np.subtract(obj['to'],obj['from'])
        tile=stone_surface(obj,side,round(dx*8),round(dy*8))
    elif group.endswith('_armour') and side in (*VIEWS,'east','west') and name in (
            'spine','raised_rebate','front_chamfer','back_chamfer'):
        tile=brushed(obj,side,group,i)
    else:
        tile,_,_=v3.paint_face(obj,side,group,i)
    return tile,None,None


def pack(tiles):
    # Pack long bevels beside the two inscription islands. Even outside
    # widths leave at least two clear texels between extruded borders.
    skyline=np.zeros(SIZE//2,int)
    uvs={}
    for key,t in sorted(tiles.items(),key=lambda q:q[1].size[::-1],reverse=True):
        w,h=t.size
        cols=(w+1)//2+PAD+1
        top=np.lib.stride_tricks.sliding_window_view(skyline,cols).max(1)
        i=int(top.argmin())
        x,y=2*i+PAD,int(top[i])+PAD
        skyline[i:i+cols]=y+h+(h%2)+PAD+2
        uvs[key]=[x,y,x+w,y+h]
    assert skyline.max()<=SIZE,skyline.max()
    return uvs


def atlas_for(model):
    register_paint()
    groups=v3.parents(model)
    tiles,marks={},{}
    for i,obj in enumerate(model['elements']):
        g=groups[obj['uuid']]
        for side in bb.FACES:
            key=(i,side)
            t,grade,order=face(obj,side,g,i)
            tiles[key]=t
            if grade is not None:
                # Only the through-stone and four opposed die faces carry cuts.
                assert side in VIEWS and (obj['name']=='through_stone' or
                    (g.startswith('medallion_') and obj['name'].endswith('_die')))
                assert (grade>0).sum()>0 and np.array_equal(grade>0,order>0)
                assert set(np.unique(grade))=={0,1,2,3,4}
                marks[key]=(grade,order)
    assert len(marks)==10
    uv=pack(tiles)
    fill=dict(albedo=(18,19,25,255),normal=(128,128,255),roughness=145,
              metallic=0,height=128,emissive=(0,0,0),groove_order=0)
    base={k:np.full((SIZE,SIZE)+np.shape(v),v,np.uint8) for k,v in fill.items()}
    levels=np.zeros((SIZE,SIZE),np.uint8)
    for k,tile in tiles.items():
        i,side=k
        x,y,u,v=uv[k]
        model['elements'][i]['faces'][side]=dict(uv=uv[k],texture=0,rotation=0)
        for channel,t in tile.maps.items():
            padding=[(PAD,PAD+d%2) for d in t.shape[:2]]+[(0,0)]*(t.ndim-2)
            buf=np.pad(t,padding,mode='edge')
            base[channel][y-PAD:y-PAD+buf.shape[0],x-PAD:x-PAD+buf.shape[1]]=buf
        if k in marks:
            grade,order=marks[k]
            assert not (grade[0].any() or grade[-1].any() or grade[:,0].any() or grade[:,-1].any())
            levels[y:v,x:u]=grade
            base['groove_order'][y:v,x:u]=order
    mask=levels!=0
    assert (base['height'][mask]<=123).all()
    assert np.array_equal(mask,base['groove_order']>0)
    assert set(np.unique(base['groove_order']))=={0,16,*range(34,197,18),214,232}
    # Test actual substrate pixels on the ten faces against the original
    # stone and iron limits independently of their narrow inlays.
    for key,(grade,order) in marks.items():
        t=tiles[key]
        body=t.material[:-8]
        for medium,sel in [(body,grade==0),(GOLD,grade>0)]:
            r=ink.RECIPES[medium]
            rgb=t.maps['albedo'][sel,:3]
            assert np.isin(ink._rgb_key(rgb),ink._rgb_key(r.palette)).all()
            assert np.ptp(rgb@[.2126,.7152,.0722])/2.55<=r.limit
            for c in ('roughness','metallic'):
                a=t.maps[c][sel]
                lo,hi=getattr(r,c)
                assert lo<=a.min()<=a.max()<=hi
    base['mer']=np.dstack([base['metallic'],levels*0,base['roughness']])
    return tiles,uv,base,levels


def variant(tiles,base,levels,el):
    mask=levels>0
    light=palette(el)[levels]
    albedo=base['albedo'].copy()
    albedo[mask,:3]=light[mask]
    mer=np.dstack([base['metallic'],light.max(2),base['roughness']])
    live=dict(base,albedo=albedo,emissive=light,mer=mer)
    parts=tiles.copy()
    for k,t in tiles.items():
        if not t.material.endswith('_dormant'):
            continue
        # Convert the four steps of dormant patina to this file's four
        # pigments. The audit compares these faces with the reloaded PNGs.
        rgb=ink._rgb_key(t.maps['albedo'])
        steps=np.zeros_like(rgb,np.uint8)
        for j,col in enumerate(ink._rgb_key(ink.RECIPES[GOLD].palette[3:7]),1):
            steps[rgb==col]=j
        a=t.maps['albedo'].copy()
        em=palette(el)[steps]
        a[steps>0,:3]=em[steps>0]
        parts[k]=ink.Tile(t.material[:-7]+el,dict(t.maps,albedo=a,emissive=em),t.inlay)
    return live,parts


def png_maps(folder,maps):
    folder.mkdir(parents=True,exist_ok=True)
    for c,pixels in maps.items():
        ink.save_channel(folder/(c+'.png'),c,pixels)
    return {c:np.asarray(Image.open(folder/(c+'.png'))) for c in maps}


def bundle(model,el,folder,out):
    # Texture zero is always the unlit material. The other maps are
    # internal to this project, including its single elemental strip.
    m=dict(model)
    m['name']='Ostrak Oblivion | '+NAMES[el]
    m['model_identifier']='gogmazios_gs_'+el
    m['resolution']=dict(width=SIZE,height=SIZE)
    m['texture_groups']=[dict(name='Ostrak | dormant',uuid=uid('material'),is_material=True),
                         dict(name=NAMES[el]+' | grooves',uuid=uid('aux'),is_material=False)]
    channels={'dormant_albedo':'color','normal':'normal','height':'height','mer_dormant':'mer'}
    ts=[]
    for i,name in enumerate([*channels,'roughness','metallic','emissive','mer','emissive_anim',
                             'groove_order','albedo']):
        frames=8 if name=='emissive_anim' else 1
        raw=(folder/(name+'.png')).read_bytes()
        tex_id='albedo' if i==0 else 'charged_albedo' if name=='albedo' else name
        ts.append(dict(name=name+'.png',uuid=uid('texture/'+tex_id),id=str(i),internal=True,
                       visible=True,path='',file_format='png',width=SIZE,height=SIZE*frames,
                       uv_width=SIZE,uv_height=SIZE,group=uid('material' if name in channels else 'aux'),
                       pbr_channel=channels.get(name,'color'),fps=10,frame_time=2,frame_order_type='loop',
                       render_mode='emissive' if frames==8 else 'default',
                       source='data:image/png;base64,'+base64.b64encode(raw).decode()))
    m['textures']=ts
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(m,separators=(',',':'),ensure_ascii=False))


def verify_export(path,folder,model):
    saved=json.loads(path.read_text())
    assert all(saved[k]==model[k] for k in ('groups','elements','outliner','animations'))
    assert len(saved['textures'])==11 and saved['textures'][0]['name']=='dormant_albedo.png'
    for t in saved['textures']:
        assert t['internal'] and not t['path']
        assert base64.b64decode(t['source'].split(',')[1])==(folder/t['name']).read_bytes()


def check_light(saved,strip,el,levels,uv):
    mask=levels>0
    assert np.array_equal(saved['emissive'],palette(el)[levels])
    assert np.array_equal(saved['albedo'][mask,:3],saved['emissive'][mask])
    assert np.array_equal(saved['mer'][:,:,1],saved['emissive'].max(2))
    assert ink.pixel_defects(strip,'emissive')==(0,0)
    counts={}
    for i,(part,gain) in enumerate(zip(np.split(strip,8),BEAT)):
        assert np.array_equal(part.any(2),mask)
        assert np.array_equal(part[mask],np.rint(palette(el)[levels[mask]]*gain).astype(np.uint8))
    for k,(x,y,u,v) in uv.items():
        if mask[y:v,x:u].any():
            counts[str(k)]=int(mask[y:v,x:u].sum())
            for frame in np.split(strip,8):
                assert ink.pixel_defects(frame[y:v,x:u],'emissive')==(0,0)
    assert len(counts)==10
    return counts


def assemble():
    m=sculpt()
    tiles,uv,base,levels=atlas_for(m)
    # Paint the chain with its original bail material before rigging its links.
    v3.animations(m)
    mask=levels>0
    cold=png_maps(TEX,dict(dormant_albedo=base['albedo'],mer_dormant=base['mer']))
    dormant=ink.audit_deai_textures(tiles,uvs=uv,atlas=dict(base,albedo=cold['dormant_albedo'],mer=cold['mer_dormant']))
    assert not cold['mer_dormant'][:,:,1].any()
    print('Dormant',dormant['faces'],'islands,',dormant['texels'],'texels',flush=True)
    info={}
    for el in RAMPS:
        lit,parts=variant(tiles,base,levels,el)
        path=tex_dir(el)
        saved=png_maps(path,{**lit,**cold})
        audit=ink.audit_deai_textures(parts,uvs=uv,atlas=saved)
        strip=np.vstack([np.rint(lit['emissive']*gain).astype(np.uint8) for gain in BEAT])
        ink.save_channel(path/'emissive_anim.png','emissive',strip)
        counts=check_light(saved,np.asarray(Image.open(path/'emissive_anim.png')),el,levels,uv)
        diffs={}
        for channel,original in {**base,**cold}.items():
            img=saved[channel]
            diffs[channel]=int(np.count_nonzero(img[~mask]!=original[~mask]))
            if channel not in ('albedo','emissive','mer'):
                assert np.array_equal(original,img)
        assert not any(diffs.values())
        audit.update(chassis_diffs=sum(diffs.values()),unauthorized_emission=0,groove_texels=int(mask.sum()),
                     emission_islands=counts,ramp=['#'+c for c in RAMPS[el]],flipbook_frames=8,flipbook_fps=10)
        bundle(m,el,path,model_path(el))
        verify_export(model_path(el),path,m)
        info[el]=audit
        print(el,'saved and audited',flush=True)
    for p in tex_dir(PRIMARY).glob('*.png'):
        shutil.copyfile(p,TEX/p.name)
    shutil.copyfile(model_path(PRIMARY),MODEL)
    verify_export(MODEL,TEX,m)
    metrics=dict(info[PRIMARY],primary=PRIMARY,dormant=dormant,variants=info,pad=PAD)
    return metrics


class Finish:
    """Evaluate the selected BB file's own embedded pixels and heat track."""
    def __init__(self,path=MODEL):
        self.scene=bb.BBScene(path)
        self.maps={}
        for t in self.scene.bb['textures']:
            payload=base64.b64decode(t['source'].split(',')[1])
            self.maps[Path(t['name']).stem]=np.asarray(Image.open(io.BytesIO(payload)))
        self.mask=self.maps['groove_order']!=0
        self.order=self.maps['groove_order'][self.mask,None].astype(float)
        self.beats=np.stack([img[self.mask] for img in np.split(self.maps['emissive_anim'],8)])
        self.cold=self.maps['dormant_albedo'][self.mask,:3]
        self.hot=self.maps['albedo'][self.mask,:3]

    def sample(self,clip,f):
        top,power,crest=v3.controls(self.scene,clip,f)
        gain=np.clip((top*278-self.order)/46,0.,1.)*power
        amount=np.clip(gain*1.62,0,1)
        # One gain for all three components retains the selected spectrum.
        light=np.minimum(1,gain*(.76+.24*crest))*self.beats[math.floor(10*f/FPS)%8]
        pigment=self.cold*(1-amount)+.57*self.hot*amount
        return np.rint(pigment).astype(np.uint8),np.rint(light).astype(np.uint8)

    def __call__(self,clip,f):
        pigment,light=self.sample(clip,f)
        rgb=self.maps['dormant_albedo'].copy()
        rgb[self.mask,:3]=pigment
        em=np.zeros_like(self.maps['emissive'])
        em[self.mask]=light
        return dict(self.maps,albedo=rgb,emissive=em)

    def plate(self,size,clip=IDLE,f=0,**kw):
        return v3.shoot(self.scene,self,size,clip,f,**kw)


def locked(finish,size,angles,clip=PULSE,f=5,centre=None,**kw):
    at,undo=v3.follow(finish.scene,clip,f,centre if centre is not None else [0,0,0])
    return finish.plate(size,clip,f,angles=v3.camera(*angles)@undo,
                        centre=at if centre is not None else None,**kw)


def hero(fin):
    size=(2380,3320)
    image=v3.background(size,True)
    plate=locked(fin,size,(24,9,-27),aa=1.13,margin=1.10)
    v3.mount(image,plate,2)
    pen=ImageDraw.Draw(image)
    v3.label(image,(130,183),'16    /    GOGMAZIOS',46,v3.GILT)
    pen.line((130,253,690,253),'#96764e',3)
    v3.label(image,(120,382),'OSTRAK',134,v3.PAPER,'serif')
    v3.label(image,(120,520),'OBLIVION',134,v3.PAPER,'serif')
    v3.label(image,(132,666),'GREAT SWORD     /     FIRE & BLAST',39,'#ccd0d4')
    image.save(PRE/'pbr_hero.png')
    print('GGX hero saved',flush=True)


def comparison():
    # Same charge tick, view, shadow map, material response and exposure.
    w,h=910,1950
    image=Image.new('RGB',(5*(w+14)+76,2986),v3.INK)
    v3.header(image,'GOGMA ARTIAN    /    LEVEL III')
    pen=ImageDraw.Draw(image)
    pen.line((45,163,image.width-45,163),'#47515d',2)
    for i,element in enumerate(RAMPS):
        x=45+(w+14)*i
        label=NAMES[element]
        if i:
            pen.line((x-7,199,x-7,287),'#43505e',2)
        v3.label(image,(x+42,245),label,64,v3.PAPER,'serif')
        for j,hexcode in enumerate(RAMPS[element]):
            p=x+w-334+j*71
            pen.rectangle((p,224,p+63,262),fill='#'+hexcode)
        fin=Finish(model_path(element))
        plate=locked(fin,(w,h),(14,4,-12),aa=1.14,margin=1.068)
        y0,x0=np.mgrid[0:200,0:100]
        aperture=np.exp(-((x0-49+.14*(y0-100))/40)**2-.40*((y0-94)/92)**2)
        field=np.array([29,37,53])+aperture[...,None]*[96,99,103]
        paper=Image.fromarray(field.astype(np.uint8)).resize((w,h),Image.Resampling.BICUBIC)
        image.paste(v3.mount(paper,plate),(x,327))
        close=locked(fin,(w,630),(4,3,-90),centre=(0,14.05,0),span=8.78,aa=1.14)
        image.paste(v3.mount(v3.background(close.size),close,.6),(x,2291))
        print('Plate',element,flush=True)
    image.save(PRE/'element_variants_sheet.png')


def render():
    fin=Finish()
    hero(fin)
    v3.showcase(fin.scene,fin)
    v3.progression(fin.scene,fin)
    v3.diagnostic(fin.scene,fin.maps)
    comparison()


def verify(metrics):
    ref=json.loads(W1.read_text())
    owners=v3.parents(ref)
    v3.animations(ref)
    m=Finish()
    sc=m.scene
    current=v3.parents(sc.bb)
    remaining=[e for e in ref['elements'] if not owners[e['uuid']].endswith('_locks')]
    assert len(sc.bb['elements'])==len(sc.elements)==405 and len(remaining)==353
    assert sc.bb['animations']==ref['animations']
    original=v3.parents(ref)
    for o in remaining:
        key=o['uuid']
        assert current[key]==original[key]
        assert all(sc.elements[key][field]==o[field] for field in ('type','origin','rotation','to','from'))
    assert len(current)==len(sc.elements)
    stars=[key for key,g in current.items() if g.startswith('crown_T_')]
    assert len(stars)==20
    for k in stars:
        for f in sc.elements[k]['faces'].values():
            x,y,r,t=f['uv']
            assert not m.mask[y:t,x:r].any()
    blade=np.vstack([sc.cube_data[k][0] for k,group in current.items()
                     if not (group.startswith('bight_') or group in
                             ('bail','bolster','coffin_pommel','charred_leather'))])
    width,length,depth=np.ptp(blade,axis=0)
    assert round(length/width,2)==3.62
    joins={}
    for a,b in [(BACK,BACK),(IDLE,IDLE),(IDLE,RISE),(RISE,PULSE),(PULSE,PULSE),
                (PULSE,HIT),(RISE,HIT),(HIT,IDLE)]:
        error=np.abs(sc.collect_quads(a,4)[1]-sc.collect_quads(b,0)[1]).max()
        for name,channels in sc.clips[a].items():
            for c,track in channels.items():
                first=bb.eval_channel(track,4,v3.DARK)
                nextval=bb.eval_channel(sc.clips[b][name][c],0,v3.DARK)
                error=max(error,abs(np.subtract(first,nextval)).max())
        assert error<=1e-6
        joins[a+' -> '+b]=float(error)
    for el in RAMPS:
        fin=Finish(model_path(el))
        assert np.array_equal(fin.mask,m.mask)
        for a,b in ((pair.split(' -> ')) for pair in joins):
            assert all(np.array_equal(x,y) for x,y in zip(fin.sample(a,96),fin.sample(b,0)))
        for clip in (IDLE,BACK):
            for frame in range(97):
                pigment,em=fin.sample(clip,frame)
                assert not em.any() and np.array_equal(pigment,fin.cold)
        bands=[]
        for frame in range(97):
            live=fin.sample(RISE,frame)[1].any(1)
            cutoff=np.unique(fin.order[live]).tolist()
            assert cutoff[:len(bands)]==bands
            assert cutoff==np.unique(fin.order).tolist()[:len(cutoff)]
            bands=cutoff
        assert len(bands)==13 and live.all()
        metrics['variants'][el]['lit_groove_texels']={str(f):int(fin.sample(RISE,f)[1].any(1).sum())
                                                    for f in [0,28,57,96]}
    metrics.update(cubes=len(sc.elements),meshes=0,unchanged_cubes=len(remaining),
                   min_cube_BB=round(min(min(np.subtract(e['to'],e['from'])) for e in sc.elements.values()),6),
                   medallions=len(SEALS),engraved_medallion_faces=len(SEALS)*2,
                   medallion_spans_BB={tag:d[2] for tag,d in SEALS.items()},
                   blade_aspect=round(float(length/width),5),blade_width_BB=float(width),
                   blade_length_BB=float(length),crown_studs=len(stars)//4,crown_emission=0,
                   dormant_emission=0,emission_leaks=0,clips=list(sc.clips),fps=FPS,joins=joins,
                   max_boundary_error=max(joins.values()),dormant_chassis_diffs=0,
                   primary_matches_fire_variant=MODEL.read_bytes()==model_path(PRIMARY).read_bytes(),
                   density_px_per_BB=dict(body=4,rail_grain=8,stone_grain=8,tablet=16,
                                          medallion=20,cuff=12),variant_count=len(RAMPS))
    assert metrics['primary_matches_fire_variant']
    (PRE/'deai_metrics.json').write_text(json.dumps(metrics,indent=2)+'\n')
    print('Verified',len(sc.elements),'cubes;',round(length/width,3),'aspect;',
          max(joins.values()),'max boundary error',flush=True)


def main():
    if '--elements' in sys.argv:
        comparison()
        return
    if '--preview' not in sys.argv:
        verify(assemble())
    if '--build-only' not in sys.argv:
        render()


if __name__=='__main__':
    main()
