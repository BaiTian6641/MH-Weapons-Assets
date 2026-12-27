#!/usr/bin/env python3
"""Promised Abyss V3.5. Run with /usr/bin/python3 -B Source/build_gogmazios_cb_v35.py.
Reuse the approved V3 rig, the dormant pixel painters and the GGX studio.
One temperature drawing supplies all five elemental material sets.
"""
import base64
from copy import deepcopy
import io
import json
import math
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw

import build_gogmazios_cb_v3 as v3
from build_gogmazios_cb_v3 import (ATLAS, AXE, CONTROL, FPS, GOLD, IRON, MODEL, MORPH,
    OUT, REPORT, SAED, SHEATH, SNS, TEX, W1, ZERO, bb, tex, uid)

PRIMARY = 'fire_blast'
COLOURS = {
    PRIMARY:          ('8c180f','d94f1c','f2a33a','fff1c8'),
    'dragon_violet':  ('4c1248','a81e4a','c44dff','f0c4ff'),
    'thunder_gold':   ('7a4c10','dca026','ffe15a','fff9d6'),
    'ice_cyan':       ('14486b','2ca9d4','8ee8ff','e8fbff'),
    'poison_green':   ('1b4d2e','45a86b','95e8b2','dcffea'),
}
LABELS = ('Fire / Blast','Dragon','Thunder','Ice','Poison')
VARIANTS = TEX/'Variants'
TIP = {359,360,363,364,365,366,373,374,375,376}
SIGNET = {365,366,375,376}
DIE_CENTRES = {68,85,160,177,213}
GRINDS = ('forged_web','chisel_face','chisel_back','cutting_land')
GLYPHS = ('forked_rune','rune','tang','mark','spine_gem')
ZONES = ('dark','skull','spine','phials','cutters','seals','script','tip')
# Derive per-frame light using the unchanged V3 control group's three tracks.
CONTROL_AXIS = (0,1,2,2,3,2,2,2)
CYCLES = np.array([[1,.99,.94,.88,.84,.86,.92,.97],
                   [.93,.97,1,.97,.92,.89,.87,.90],
                   [.94,.98,1,.99,.96,.94,.91,.92],
                   [1,.995,.985,.97,.96,.967,.978,.994]])
PULSE = (0,1,2,3,4,2,2,2)

def project_path(name):
    return MODEL if name==PRIMARY else MODEL.parent/'Variants'/('Gogmazios_CB_'+name+'.bbmodel')

def reshape(model):
    """Ten existing billets at the very end of runic_point. No reparenting.
    The original terminal plane is Y=17.13 in Edit and Y=26.78 in axe mode.
    """
    def billet(index,centre,length,rot=ZERO,label=None):
        e=model['elements'][index-1]
        assert int(e['name'][-3:])==index and index in TIP
        p=np.array(centre)+[-10.5,0,0]
        d=np.array(length)/2
        e.update(origin=p.round(6).tolist(),to=(p+d).round(6).tolist(),rotation=list(rot))
        e['from']=(p-d).round(6).tolist()
        if label: e['name']=f'{label}_{index:03}'
    billet(359,(0,13.92,-.36),(2.31,5.12,.84),label='executioner_flat')
    billet(360,(0,16.60,-.36),(1.77,1.06,.78),label='executioner_cap')
    for s,j in [(-1,363),(1,373)]:
        billet(j,(s*1.272,13.82,-.356),(.47,4.48,.66),(0,11*s,2.3*s),'executioner_hone')
        billet(j+1,(s*1.024,16.353,-.36),(.476,1.463,.811),(0,0,22*s),'executioner_chamfer')
    # Four crossed flats give a true octagonal section with a shallow black lip.
    for order,(i,angle) in enumerate(((365,45),(375,135),(366,90),(376,0))):
        billet(i,(0,14.81,.135+.009*order),(1.64,.67931,.352),(0,0,angle),'apex_signet')

def face_sizes(e):
    dim=np.subtract(e['to'],e['from'])
    letter=e['name'].rsplit('_',1)[0] in (*v3.PANELS,'sunken_die','apex_signet')
    for side,(a,b) in zip(bb.FACES,[(2,1)]*2+[(0,2)]*2+[(0,1)]*2):
        rate=12 if letter and side=='south' else 4
        yield side,tuple(max(1,math.floor(rate*dim[j]+.5)) for j in (a,b))

def layout(model):
    # Keep the previous skyline. The ten reshaped blocks and five engraved
    # centre faces fit in the unused margin at the foot of the old atlas.
    dim={(i,f):size for i,e in enumerate(model['elements'],1) for f,size in face_sizes(e)}
    uv={}
    sky=np.zeros(ATLAS,int)
    def allocate(items):
        for key in sorted(items,key=lambda k:dim[k][::-1],reverse=True):
            w,h=dim[key]
            level=np.lib.stride_tricks.sliding_window_view(sky,w+6).max(1)
            x=int(level.argmin())
            y=int(level[x])
            sky[x:x+w+6]=y+h+6
            uv[key]=(x+2,y+2,x+2+w,y+2+h)
    allocate(dim)
    sky[:]=sky.max()
    reshape(model)
    changed={(i,f):size for i in sorted(TIP) for f,size in face_sizes(model['elements'][i-1])}
    for i in sorted(DIE_CENTRES):
        e=model['elements'][i-1]
        assert e['name'].startswith('lozenge_')
        changed[i,'south']=tuple(np.rint(16*np.subtract(e['to'],e['from'])[:2]).astype(int).tolist())
    dim.update(changed)
    allocate(changed)
    assert sky.max()<=ATLAS
    return uv

def rgb(s):
    return tuple(bytes.fromhex(s))

def ramp(element,blade=False):
    # Odd stops preserve the requested pigments verbatim. Fire has a rose
    # transition on the cutting planes, with gold lettering everywhere else.
    a,b,c,d=map(rgb,COLOURS[element])
    def mix(x,y):return tuple((i+j)//2 for i,j in zip(x,y))
    tone=[(0,0,0),a,mix(a,b),b,mix(b,c),c,mix(c,d),d]
    if blade and element==PRIMARY:
        tone[2:7]=map(rgb,('ae2522','d34438','f5755a','ffa074','ffd2af'))
    return np.array(tone,dtype=np.uint8)

def local(e,face,b):
    """Cube face UV to world-space pigment location in the bind pose."""
    u,v=b.u-.5,.5-b.v
    k=np.full_like(u,.5)
    co={'south':(u,v,k),'north':(-u,v,-k),'east':(k,v,-u),'west':(-k,v,u),
        'up':(u,k,-v),'down':(u,-k,v)}[face]
    p=np.stack(co,axis=-1)*np.subtract(e['to'],e['from'])
    return np.moveaxis(p@bb.matrix_zyx(*e['rotation']).T+e['origin'],-1,0)

def signet_stamp():
    # Worn gold cuts on iron, with the narrow welt left dark where it meets
    # the bevel. Coordinates share one stamp across all four top faces.
    im=Image.new('L',(21,21),1)
    d=ImageDraw.Draw(im)
    d.line([(2,10),(2,7),(7,2),(13,2),(18,7)],fill=3,width=2)
    d.line([(18,9),(18,13),(13,18),(7,18),(3,14)],fill=2,width=2)
    d.line([(5,8),(9,5),(13,5)],fill=5,width=2)
    d.line([(10,6),(10,12),(7,15)],fill=6,width=2)
    d.line([(12,13),(15,10),(15,8)],fill=5,width=2)
    return np.asarray(im)
STAMP=signet_stamp()

def apex_paint(e,face,b,index):
    if index in SIGNET and face=='south':
        x,y,_=local(e,face,b)
        code=STAMP[np.rint(10-(y-14.81)*12).astype(int),np.rint(10+(x+10.5)*12).astype(int)]
        b.tone[:]=np.where(code>=5,code+3,code)
        tex.cluster(b.tone,b.height)
        b.height[:]=np.where(b.tone>=8,124,126)
        t=b.finish('black_signet')
        for mat,mask in [(IRON,b.tone<8),(GOLD,b.tone>=8)]:
            physical=tex.channels(mat,np.full(b.tone.shape,2,np.uint8),b.height.copy())
            for key in ('roughness','metallic'):
                t.maps[key][mask]=physical.maps[key][mask]
        return t,np.where(b.tone>=8,b.tone-2,0)
    if index==360 and face in ('south','north'):
        b.tone[:]=2
        b.dab(b.y==0,4,133)
        b.dab(b.y==1,3,130)
        b.dab((b.x<2)&(b.y==0),5,134)
        return b.finish(IRON),None
    return v3.iron(b,e['name'].rsplit('_',1)[0],index in (363,364,373,374),face),None

def skull(b,stem,face):
    # The head turns through 180 degrees. Preserve dark sockets, a warm
    # recessed slit, bright cheek and brow cuts and a shaded crown.
    x,y,u,v=b.x,b.y,b.u,b.v
    t=np.full_like(x,1)
    if face!='south':
        if face in ('up','east'):t[:]=2
    elif stem=='socket':
        t[:]=0
        t[(x==1)&(v>.24)&(v<.94)]=5
    elif stem in ('supraorbital','bridge','incisor','fang','lower_jaw'):
        t[:]=5
        t[(v>.34)&(v<.86)]=7
        if stem=='fang': t[v<.25]=3
    elif stem in ('temple','mandible','tusk','orbital_wall'):
        t[:]=3
        t[u<.28]=2
        t[v>.78]=1
    elif stem=='forehead':
        t[:]=4
        t[(v<.51)&(x==0)]=3
        t[(v>.26)&(v<.83)&(x==1)]=6
    else:
        t[:]=4
        t[(u<.17)|(u>.84)]=2
        t[(v>.45)&(u>.2)&(u<.78)]=5
        if stem=='crown':
            t[(x<2)|(x>=b.w-2)]=1
            t[(x>2)&(x<6)&(y>=2)&(y<5)]=5
    return t

# Real hammer marks, drawn along each section of the angular grind. A sweep
# is specified in BB from the cutting land back towards the blackened web.
CUTS=[((1.92,-14.62),(3.94,2.56),-.87,.01),
      ((3.94,2.50),(4.74,8.57),.01,.01),
      ((4.74,8.52),(2.50,13.04),.01,-.27)]
# Position, incursion of scale, length, depth of the soft shoulder.
SCARS=[
    [(0.06,.39,.066,.09),(.145,-.12,.077,.12),(.216,.19,.032,.14),
     (.263,.38,.050,.13),(.362,-.18,.11,.10),(.469,.30,.046,.10),
     (.515,.16,.024,.13),(.601,-.12,.072,.12),(.692,.33,.08,.10),
     (.771,-.12,.047,.08),(.866,.27,.059,.13),(.946,-.09,.043,.10)],
    [(.06,-.12,.17,.14),(.27,.39,.12,.13),(.43,.20,.11,.13),
     (.57,-.16,.18,.08),(.72,.29,.11,.10),(.92,.10,.15,.12)],
    [(.18,.29,.16,.16),(.34,-.11,.17,.09),(.59,.36,.15,.11),(.89,-.15,.20,.10)]]

def weld(e,b,face,index):
    j=((index-1)%92-14)//9
    a,c,start,end=CUTS[j]
    x,y,_=local(e,face,b)
    dx,dy=np.subtract(c,a)
    length=math.hypot(dx,dy)
    sx=np.abs(x)-a[0]
    sy=y-a[1]
    t=np.clip((sx*dx+sy*dy)/length**2,0,1)
    out=(sx*dy-sy*dx)/length
    edge=np.maximum(-.08,.39+start+(end-start)*t)
    distance=edge-out
    # A few irregular, hooked intrusions of scale. The two leaves share
    # a silhouette but the stops of the hammer never mirror each other.
    left=e['origin'][0]<0
    depth=distance.copy()
    for n,(centre,strength,span,lip) in enumerate(SCARS[j]):
        centre+=(-.034,.027,.01,-.045)[n%4] if left else 0
        d=(t-centre-.048*distance)/span
        scale=np.clip(np.minimum(1+d,1-2*d),0,1)
        depth+=scale*strength*np.clip((distance-.11)/.53,0,1)
        depth-=lip*((d>-.95)&(d<-.42)&(distance>.33)&(distance<.91))
    tone=7-np.digitize(depth,[.19,.38,.52,.67,.82,.99,1.16])
    # Small paired trapped-scale scars below the white lip. Keep the
    # sharp outer surface intact along the entire run of the edge.
    for centre,reach in ([(.14,.65),(.39,.77),(.73,.61),(.87,.92)] if j==0 else [(.18,.81),(.68,.71)]):
        cut=np.abs(t-centre-(.04 if left else 0)-.068*(distance-.42))
        pocket=(cut<.39/length)&(distance>.39)&(distance<reach)
        tone[pocket]=np.maximum(1,tone[pocket]-2)
    return tone

def register_palettes():
    # Mixed islands use the original substrate chips plus the exact seven
    # active colours. Surface properties still come from the unmodified
    # material recipes. The supplied auditor checks the saved mixed islands.
    iron,gold=tex.RECIPES[IRON],tex.RECIPES[GOLD]
    tex.RECIPES['black_signet']=tex.Recipe(iron.colors+' '+' '.join(gold.colors.split()[5:7]),
        (gold.roughness[0],iron.roughness[1]),(iron.metallic[0],gold.metallic[1]),65,(3,6,6))
    for el in COLOURS:
        for family in ('core','weld'):
            colours=' '.join(bytes(a).hex() for a in ramp(el,family=='weld')[1:])
            for substrate in [IRON,GOLD,v3.SCRIPT,'black_signet']:
                r=tex.RECIPES[substrate]
                name=f'{el}_{family}_{substrate}'
                tex.RECIPES[name]=tex.Recipe(r.colors+' '+colours,r.roughness,r.metallic,
                                             100,r.extra_steps+(6,)*7)
                tex.EMISSIVES.add(name)

def gilding(tile):
    pixels=tile.maps['albedo'][:,:,:3]
    grade=np.zeros(tile.size[::-1],np.int16)
    for i,colour in enumerate(tex.RECIPES[GOLD].palette[:7]):
        grade[(pixels==colour).all(2)]=i
    return grade

def seal_ink(b,number,centre):
    # The diamond die sits above the page of the seal. Let the inscription
    # continue onto its raised centre. The iron shoes have their own UVs.
    if centre:
        b.tone[:]=1
        b.dab((b.v>.13)&(b.v<.81)&(b.u>.31)&(b.u<.58),5,133)
        b.dab((b.v>.36)&(b.v<.59)&(b.u>.22)&(b.u<.88),6,131)
        b.dab((b.v<.20)&(b.u<.55),5,132)
        return b.finish(GOLD)
    v3.seals(b,number)
    # A single interrupted shoulder of gilt inside the black octagon.
    # Different dies meet the chain from different angles.
    arc=Image.new('L',(b.w,b.h))
    start=(210,291,176,236,196)[number-1]
    ImageDraw.Draw(arc).arc((1,1,b.w-2,b.h-2),start,start+77,fill=1,width=2)
    b.dab(np.asarray(arc).astype(bool),5,130)
    # A shallow impression keeps the reflection continuous at the point
    # where the lettering turns into the shoulder.
    b.height[:]=np.where(b.tone>=5,129,126)
    return b.finish(GOLD)

def paint(e,side,index,owner,seed,uv):
    name=e['name'].rsplit('_',1)[0]
    brush=tex.Brush(uv[2]-uv[0],uv[3]-uv[1],side,seed)
    x,y,u,v=brush.x,brush.y,brush.u,brush.v
    zone,values=0,None
    if index in TIP:
        cold,values=apex_paint(e,side,brush,index)
        if values is not None:zone=7
    elif side=='south' and (name=='sunken_die' or index in DIE_CENTRES):
        cold=seal_ink(brush,int(owner[-2:]),index in DIE_CENTRES)
        zone=5
        g=gilding(cold)
        values=np.where(g>=5,g+1,0)
    else:
        # Only the dormant channel of the earlier painter is reused.
        cold=v3.island(e,side,seed,owner)[1]
        if name in GRINDS:
            zone=4
            values=weld(e,brush,side,index)
        elif e['faces'][side]['uv'][0]//16==5 or (name=='socket' and side=='south'):
            zone=1
            values=skull(brush,name,side)
        elif name in GLYPHS and side=='south':
            zone=2
            if name=='mark':
                cold=tex.channels(GOLD,gilding(cold),cold.maps['height'].clip(126,129))
            values=np.where(x==0,6,3)
            values[v<.14]=4
            values[v>.86]=3
            if brush.h<=3:values[:]=5
        elif name=='latch' and side=='north':
            zone=3
            values=np.full_like(x,5)
        elif name in v3.PANELS and side=='south':
            zone=6
            g=gilding(cold)
            values=np.where(g>=2,g+2,0)
    assert cold.size==(brush.w,brush.h)
    if values is None:return cold,0,None
    values=values.astype(np.int16)
    if zone in (5,6,7):
        # Joining a terminal cut can only shorten it. A diagonal pair
        # must never convert an adjacent uncut texel into glowing script.
        pigment=tex._rgb_key(cold.maps['albedo'])
        for _ in range(16):
            cross=tex.checker(values)
            exposed=tex.singles(np.where(values>0,-values,pigment)) & (values==0)
            if not cross.any() and not exposed.any():break
            for j,i in zip(*np.nonzero(cross)):
                values[j,i+int(values[j,i]==0)]=0
            # When the end of a letter is quenched, leave two adjacent
            # gold texels together so that neither finish has a lone dot.
            for j,i in zip(*np.nonzero(exposed)):
                for p in tex.neighbors(j,i,*values.shape):
                    if pigment[p]==pigment[j,i]:
                        values[p]=0
                        break
            values[tex.singles(values)]=0
    else:
        tex.cluster(values,np.zeros_like(values))
    if not values.any():return cold,0,None
    if zone in (1,4):
        # Dark scale around a glowing bevel and inside the eye is still
        # oiled iron. Inset the cold pits into the normal and height maps.
        tone=np.where(values==0,1,np.where(values<4,2,3)).astype(np.int16)
        if name=='socket':tone[:]=0
        physical=np.take(np.uint8([122,124,125,126,127,129,131,133]),values)
        if name=='chisel_back': physical=physical.clip(125,128)
        cold=tex.channels(IRON,tone,physical)
    return cold,zone,values.astype(np.uint8)

def blank_maps():
    defaults=dict(albedo=[16,18,27,255],normal=[128,128,255],roughness=151,
                  metallic=0,height=128,emissive=[0,0,0])
    return {k:np.tile(np.uint8(c),(ATLAS,ATLAS,1)) if isinstance(c,list)
             else np.full((ATLAS,ATLAS),c,np.uint8) for k,c in defaults.items()}

def pad(pixels):
    return np.pad(pixels,[(2,2),(2,2)]+[(0,0)]*(pixels.ndim-2),'edge')

def engrave(model):
    register_palettes()
    uv=layout(model)
    groups={g['uuid']:g['name'] for g in model['groups']}
    owners={el:groups[n['uuid']] for n in v3.walk(model['outliner'])
            for el in n['children'] if isinstance(el,str)}
    bank={}
    zones=np.zeros((ATLAS,ATLAS),np.uint8)
    levels=np.zeros_like(zones)
    maps=blank_maps()
    active={}
    for i,e in enumerate(model['elements'],1):
        for j,f in enumerate(bb.FACES):
            k=i,f
            x,y,x1,y1=uv[k]
            cold,zone,heat=paint(e,f,i,owners[e['uuid']],(i-1)*19+j,uv[k])
            bank[k]=cold
            r=np.s_[y-2:y1+2,x-2:x1+2]
            for channel,img in cold.maps.items():maps[channel][r]=pad(img)
            if zone:
                active[k]=zone
                levels[r]=pad(heat)
                zones[r]=np.where(levels[r],zone,0)
        e['faces']={f:dict(uv=list(uv[i,f]),texture=0) for f in bb.FACES}
    model['resolution']=dict(width=ATLAS,height=ATLAS)
    return uv,bank,active,zones,levels,maps

def mer(maps):
    return np.dstack([maps['metallic'],maps['emissive'].max(2),maps['roughness']])

def write_maps(folder,maps,prefix='',channels=tex.CHANNELS):
    folder.mkdir(parents=True,exist_ok=True)
    for channel in channels:
        tex.save_channel(folder/(prefix+channel+'.png'),channel,maps[channel])
    tex.save_channel(folder/(prefix+'mer.png'),'mer',mer(maps))

def reload_maps(path,prefix='',common=None):
    result=dict(common or {})
    for channel in tex.CHANNELS:
        if channel in result and channel not in ('albedo','emissive'):continue
        result[channel]=np.asarray(Image.open(path/(prefix+channel+'.png')))
    packed=np.asarray(Image.open(path/(prefix+'mer.png')))
    assert np.array_equal(mer(result),packed)
    assert tex.pixel_defects(packed,'mer')==(0,0)
    return result

def active_bank(base,active,uv,el,lit):
    parts=base.copy()
    for k,zone in active.items():
        x,y,x1,y1=uv[k]
        cold=base[k]
        maps=dict(cold.maps)
        for channel in ('albedo','emissive'):
            maps[channel]=lit[channel][y:y1,x:x1]
        kind='weld' if zone==4 else 'core'
        parts[k]=tex.Tile(f'{el}_{kind}_{cold.material}',maps,cold.inlay)
    return parts

def colourise(el,cold,zones,levels):
    lit=dict(cold)
    rgb_lit=ramp(el)[levels]
    cutters=zones==4
    rgb_lit[cutters]=ramp(el,True)[levels[cutters]]
    lit['emissive']=rgb_lit
    lit['albedo']=cold['albedo'].copy()
    glow=zones>0
    lit['albedo'][glow,:3]=rgb_lit[glow]
    return lit

def flipbook(light,zones):
    # Loop the same four phase curves used by V3. Gilt inscriptions
    # and the signet travel with the runes, not the steel temper.
    factors=np.vstack([np.zeros(8),CYCLES])[list(PULSE)]
    frames=[]
    for phase in range(8):
        gain=factors[:,phase][zones]
        frame=np.rint(light*gain[:,:,None]).astype(np.uint8)
        assert not frame[zones==0].any()
        frames.append(frame)
    frames=np.vstack(frames)
    assert tex.pixel_defects(frames,'emissive')==(0,0)
    return frames

def native(model,el,folder,strip):
    """One stand-alone model per colour. No second elemental bank in a file."""
    data=dict(model,name=project_path(el).stem,model_identifier='promised_abyss_'+el,
              textures=[],texture_groups=[])
    def add(name,ch,group=None):
        if name=='emissive_anim':
            stream=io.BytesIO()
            Image.fromarray(strip).save(stream,'PNG')
            raw=stream.getvalue()
        else:
            loc=folder if name in ('albedo','emissive','mer') else TEX
            raw=(loc/(name+'.png')).read_bytes()
        w,h=Image.open(io.BytesIO(raw)).size
        src='data:image/png;base64,'+base64.b64encode(raw).decode()
        d=dict(name=name+'.png',uuid=uid(name),id=str(len(data['textures'])),internal=True,
               path='',file_format='png',visible=True,pbr_channel=ch,width=w,height=h,
               uv_width=w,uv_height=w,render_mode='default',source=src)
        if group:d['group']=uid(group)
        if name=='emissive_anim':
            d.update(fps=10,frame_time=2,frame_order_type='loop',render_mode='emissive')
        data['textures'].append(d)
    for name,prefix in [('Promised Abyss · dormant',''),('Promised Abyss · '+el,el)]:
        data['texture_groups'].append(dict(name=name,uuid=uid(name),is_material=True,material_config={}))
        for ch in ('albedo','normal','height','mer'):
            add(('' if prefix else 'dormant_')+ch,'color' if ch=='albedo' else ch,name)
    for key in ('roughness','metallic','emissive','charge_zones','emissive_anim'):add(key,'color')
    path=project_path(el)
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'))+'\n')

def check_masks(model,uv,bank,active,zones):
    # Independent face ownership checks against the native W1 outliner.
    labels={n['uuid']:n['name'] for n in model['groups']}
    parent={el:labels[n['uuid']] for n in v3.walk(model['outliner'])
            for el in n['children'] if isinstance(el,str)}
    coverage=dict.fromkeys(ZONES[1:],0)
    seals,phials=set(),set()
    for (i,f),tile in bank.items():
        e=model['elements'][i-1]
        name=e['name'].rsplit('_',1)[0]
        group=parent[e['uuid']]
        x,y,x1,y1=uv[i,f]
        z=zones[y:y1,x:x1]
        if not z.any():continue
        kind=active[i,f]
        mask=z!=0
        assert np.all(z[mask]==kind)
        if kind==1:
            assert group in ('ossuary','death_mask') and (e['color']==5 or name=='socket')
        elif kind==2:
            assert name in GLYPHS and f=='south'
        elif kind==3:
            assert name=='latch' and f=='north' and group.startswith('phial_')
            phials.add(group)
        elif kind==4:
            assert group.endswith('_cutting_edge') and name in GRINDS
        else:
            assert f=='south'
            grade=gilding(tile)
            assert (grade[mask]>=(2 if kind==6 else 5)).all()
            if kind==5:
                assert group.startswith('seal_') and name in ('sunken_die','lozenge')
                seals.add(group)
            if kind==6:assert name in v3.PANELS
            if kind==7:assert i in SIGNET and group=='runic_point'
        coverage[ZONES[kind]]+=int(mask.sum())
    assert len(seals)==len(phials)==5 and min(coverage.values())>0,coverage
    return coverage

def compile_materials(model):
    uv,bank,active,zones,levels,base=engrave(model)
    counts=check_masks(model,uv,bank,active,zones)
    print('Luminous texels inside UV islands',counts,flush=True)
    write_maps(TEX,base,'dormant_')
    cold=reload_maps(TEX,'dormant_')
    dormant=tex.audit_deai_textures(bank,uvs=uv,atlas=cold)
    assert not cold['emissive'].any()
    # Keep the four original mask values. A separate index retains ownership
    # for auditing, while the inscriptions share the rune gain in playback.
    controls=np.uint8([0,50,100,150,200,100,100,100])[zones]
    Image.fromarray(controls).save(TEX/'charge_zones.png')
    reports={}
    for el in COLOURS:
        folder=VARIANTS/el
        lit=colourise(el,base,zones,levels)
        write_maps(folder,lit,channels=['albedo','emissive'])
        if el==PRIMARY:write_maps(TEX,lit)
        saved=reload_maps(folder,common=cold)
        if el==PRIMARY:
            assert all(np.array_equal(img,saved[k]) for k,img in reload_maps(TEX).items())
        parts=active_bank(bank,active,uv,el,lit)
        report=tex.audit_deai_textures(parts,uvs=uv,atlas=saved)
        packed=mer(saved)
        for k,(x,y,x1,y1) in uv.items():
            assert tex.pixel_defects(packed[y:y1,x:x1],'mer')==(0,0),(el,k,'MER')
        report['packed_mer']=dict(checkers=0,orphans=0)
        dark=zones==0
        assert np.array_equal(saved['albedo'][dark],cold['albedo'][dark])
        for family in range(1,len(ZONES)):
            section=zones==family
            colours=np.unique(saved['emissive'][section],axis=0)
            palette=ramp(el,family==4)[1:]
            assert (colours[:,None]==palette).all(2).any(1).all(),(el,ZONES[family],colours)
        report['unauthorized_emission_pixels']=int(saved['emissive'][dark].any(1).sum())
        assert report['unauthorized_emission_pixels']==0
        strip=flipbook(lit['emissive'],zones)
        pixels=np.unique(saved['emissive'][~dark],axis=0)
        assert set(COLOURS[el]) <= {bytes(col).hex() for col in pixels}
        report['element_stops']=['#'+code for code in COLOURS[el]]
        report['unlit_chassis_differences']=int(np.count_nonzero(
            np.any(saved['albedo'][dark]!=cold['albedo'][dark],axis=1)))
        if el==PRIMARY:
            for image in (pixels,strip):
                assert (image[...,0]>=image[...,1]).all() and (image[...,1]>=image[...,2]).all()
        if el==PRIMARY:tex.save_channel(TEX/'emissive_anim.png','emissive',strip)
        native(model,el,folder,strip)
        reports[el]=report
        print(el,report['faces'],'faces verified',flush=True)
    result=dict(reports[PRIMARY],dormant=dormant,variants=reports,primary=PRIMARY,
                light_pixels_by_family=counts,phials=5,shield_seals=5,apex_seals=1,
                flipbook=dict(frames=8,fps=10,orphans=0,checkers=0,leaks=0),
                ppu=4,inscription_face_ppu=12,die_centre_ppu=16,padding=2)
    return result

class Studio(v3.Studio):
    """Sample the actual stand-alone file. All five share camera and lighting."""
    def __init__(self,element=PRIMARY):
        self.scene=bb.BBScene(project_path(element))
        self.layers={t['name'][:-4]:a['arr'] for t,a in zip(self.scene.bb['textures'],self.scene.textures)}
        self.zones=self.layers['charge_zones'][:,:,0]//50

    def materials(self,clip,frame):
        out=super().materials(clip,frame)
        track=self.scene.clips[clip].get(CONTROL,{}).get('position')
        core,letters,edge=bb.eval_channel(track,frame/FPS,ZERO)
        if max(core,letters,edge)>0:
            # Quench metallic reflections beneath hot characters. This
            # removes the old gold cast when the inscription burns cold blue.
            mask=self.zones>0
            weight=np.minimum(1,np.array([0,core,letters,letters,edge])[self.zones[mask]]*1.55)
            ground=out['albedo'].copy()
            ground[mask,:3]=np.rint(ground[mask,:3]*(1-weight[:,None])+
                                    self.layers['albedo'][mask,:3]*(.48*weight[:,None]))
            out['albedo']=ground
        return out

def validate(report):
    scene=bb.BBScene(MODEL)
    clay=bb.BBScene(W1)
    motion=deepcopy(clay.bb)
    v3.animation(motion)
    assert len(scene.elements)==len(scene.bb['elements'])==430
    for field in ('outliner','animations','groups'):
        assert scene.bb[field]==motion[field],field
    for i,e in enumerate(scene.elements.values(),1):
        old=clay.elements[e['uuid']]
        if i not in TIP:
            for field in ('from','to','origin','rotation'):
                assert e[field]==old[field]
    # Only the colour images and project label are different between editions.
    for el in COLOURS:
        file=json.loads(project_path(el).read_text())
        for field in ('outliner','animations','groups','elements'):
            assert file[field]==scene.bb[field]
        for t in file['textures']:
            filename=t['name']
            raw=base64.b64decode(t['source'].split(',')[1])
            if filename=='emissive_anim.png':
                assert t['fps']==10 and t['height']==8*t['uv_height']
                src=np.asarray(Image.open(io.BytesIO(raw)))
                if el==PRIMARY:assert np.array_equal(src,np.asarray(Image.open(TEX/filename)))
                for phase in range(8):
                    section=src[phase*ATLAS:(phase+1)*ATLAS]
                    assert not section[np.asarray(Image.open(TEX/'charge_zones.png'))==0].any()
                continue
            folder=VARIANTS/el if filename in ('albedo.png','mer.png','emissive.png') else TEX
            assert raw==(folder/filename).read_bytes()
    order=[]
    def flatten(nodes):
        for node in nodes:
            if isinstance(node,dict):flatten(node['children'])
            else:order.append(int(scene.elements[node]['name'][-3:]))
    flatten(scene.bb['outliner'])
    assert sorted(order)==list(range(1,431))
    ordinary=~np.isin(order,list(TIP))
    def vertices(obj,clip,f):
        return obj.collect_quads(clip,f/FPS)[1].reshape(-1,8,3)
    def delta(a,b):return float(np.linalg.norm(a-b,axis=-1).max())
    def control(clip,f):
        return np.array(bb.eval_channel(scene.clips[clip].get(CONTROL,{}).get('position'),f/FPS,ZERO))
    report.update(cubes=430,meshes=0,tip_cubes_recut=len(TIP),unchanged_cubes=430-len(TIP),
                  min_bb=round(min(min(np.subtract(e['to'],e['from'])) for e in scene.elements.values()),6),
                  pose_errors_outside_tip_bb={},joins_bb={},charge_joins={},rig_and_keys_preserved=True)
    for name,frame,pose in [(SHEATH,0,SHEATH),(SNS,0,'sns_drawn'),(MORPH,64,'morph_dock_mid'),(AXE,0,'axe_mode_split')]:
        a=vertices(scene,name,frame)[ordinary]
        b=vertices(clay,pose,0)[ordinary]
        report['pose_errors_outside_tip_bb'][pose]=delta(a,b)
    for a,f,b in [(SHEATH,96,SNS),(SNS,72,SNS),(SNS,72,MORPH),(MORPH,96,AXE),
                  (AXE,96,AXE),(AXE,96,SAED),(SAED,96,AXE)]:
        k=f'{a} -> {b}'
        report['joins_bb'][k]=delta(vertices(scene,a,f),vertices(scene,b,0))
        report['charge_joins'][k]=float(abs(control(a,f)-control(b,0)).max())
        if control(a,f).any():assert f*10//24%8==0
    for field in ('pose_errors_outside_tip_bb','joins_bb','charge_joins'):
        assert max(report[field].values())<=1.e-6,report[field]
    assert not any(control(n,f).any() for n in [SHEATH,SNS] for f in range(97))
    shield=np.array(order)<=331
    closed=vertices(scene,SHEATH,0)[shield].reshape(-1,3)
    axe=vertices(scene,AXE,0)
    head=axe[shield].reshape(-1,3)
    rise=axe[:,:,1].max()-head[:,1].max()
    report.update(shield_ratio=round(float(np.ptp(closed[:,1])/np.ptp(closed[:,0])),4),
                  spear_rise_pct=round(float(100*rise/np.ptp(head[:,1])),2),
                  axe_length_bb=round(float(np.ptp(axe[:,:,1])),4),
                  clips={c['name']:{'fps':c['snapping'],'frames':int(c['length']*FPS),
                     'keys':sum(len(tr['keyframes']) for tr in c['animators'].values())}
                     for c in scene.bb['animations']})
    REPORT.write_text(json.dumps(report,indent=2)+'\n')
    print('Axe, rise, maximum join error',report['axe_length_bb'],report['spear_rise_pct'],max(report['joins_bb'].values()))

def export():
    model=json.loads(W1.read_text())
    v3.animation(model)
    report=compile_materials(model)
    validate(report)

def showcase(s):
    """Keep the six W2 cameras and add the apex and rear charge details."""
    im=Image.new('RGB',(4520,3520),v3.PAPER)
    v3.banner(im,'17   /   GOGMAZIOS     ·     FIRE / BLAST     /     MATERIAL STUDIES')
    top,mid=176,1776
    light,grey,blue='#eae8e2','#d9ddde','#acb7c2'
    panels=[((0,top,1050,1600),'Coffin shield','Sheathed    /    Front +Z and edge profile',light),
            ((1050,top,1380,1600),'Sword and shield','Drawn    /    Open crescent and leather grips',grey),
            ((2430,top,2090,1600),'Rear fittings','Rear −Z    /    Dorsal channel, five phials, transverse grip and cuff',light),
            ((0,mid,970,1744),'Split pole-axe','Front +Z    /    40.05% spear rise',grey),
            ((970,mid,1890,1744),'The fifth seal','Fire / Blast    /    Furnace skull, lit inscriptions and hammered cutting bevels',blue),
            ((2860,mid,1660,1744),'Iron and inscription','Sword crossguard    /    Seals in the closed coffin',light)]
    for i,(box,title,sub,bg) in enumerate(panels): v3.panel(im,box,i+1,title,sub,bg)
    def mount(x,y,w,h,clip,f,*angle,bloom=0,**kw):
        v3.paste(im,(x,y),s.photo(clip,f,w,h,*angle,**kw),12,bloom)
    mount(43,366,538,1351,SHEATH,0,0,0,0,ss=2)
    mount(605,366,368,1351,SHEATH,0,90,0,0,ss=2)
    mount(1080,367,1320,1352,SNS,21,-19,6,7,ss=2)
    mount(2465,365,626,1353,SNS,0,180,0,0,part='shield',ss=2)
    mount(3098,365,911,1353,SNS,0,-121,19,-17,part='shield',ss=2)
    v3.text(im,(4243,465),'FOLDED',29,v3.COPPER,'small','mm')
    mount(4028,523,430,1081,MORPH,48,169,5,0,part='shield',ss=2)
    mount(33,1974,516,1492,AXE,0,0,0,0,bloom=8,ss=2)
    v3.line(im,(560,1995),(560,3440),'#a1a9ae')
    v3.text(im,(751,2040),'APEX SEAL',29,v3.COPPER,'small','mm')
    mount(592,2101,324,627,AXE,0,-13,6,0,focus=(0,21.3,0),scale=50,part='sword',ss=2)
    v3.text(im,(751,2865),'FIVE PHIALS',29,v3.COPPER,'small','mm')
    mount(583,2931,350,454,AXE,0,180,0,0,focus=(0,-6.3,-1.4),scale=19,ss=2)
    mount(1010,1980,1808,1480,AXE,0,-7,5,0,focus=(0,-4.34,.82),scale=76,bloom=13)
    mount(2898,1980,826,1480,SNS,0,22,7,-6,part='sword',focus=(-10.5,-11.41,-.36),scale=80)
    mount(3759,1980,720,1480,SHEATH,0,-14,-6,0,focus=(0,5.08,1.69),scale=77)
    im.save(OUT/'showcase_sheet.png')

def comparison():
    # Same camera, exposure, animation frame and neutral background. The
    # swatches under each hilt are the four requested, unlit sRGB references.
    w,h=936,2880
    im=Image.new('RGB',(5*w,h),v3.INK)
    v3.banner(im,'17    /    GOGMA ARTIAN     ·     CHARGE BLADE     /     ELEMENTS')
    panel=Image.new('RGB',(w,h-176))
    for y in range(0,panel.height,120):
        j,k=np.ogrid[y:min(panel.height,y+120),:w]
        u=k/w-.5
        v=j/panel.height
        head=np.exp(-4.1*u*u-9*(v-.43)**2)
        tail=np.exp(-8*u*u-18*(v-.80)**2)
        crown=np.exp(-9*(u+.08)**2-68*(v-.13)**2)
        pigment=np.array([25,32,46])+head[...,None]*[73,82,89]+tail[...,None]*[50,56,60]
        pigment+=crown[...,None]*[32,37,40]
        panel.paste(Image.fromarray(np.rint(pigment).astype(np.uint8)),(0,y))
    for i,el in enumerate(COLOURS):
        print('Photographing',el,flush=True)
        s=Studio(el)
        x=i*w
        im.paste(panel,(x,176))
        if i:v3.line(im,(x,176),(x,h),'#516071')
        v3.line(im,(x+60,210),(x+w-60,210),'#526071')
        v3.text(im,(x+62,298),f'0{i+1}',44,'#'+COLOURS[el][2],'num')
        v3.text(im,(x+w//2,302),LABELS[i],83,v3.PALE,'roman','mm')
        v3.text(im,(x+w-67,299),('火 / 爆破','龙','雷','冰','毒')[i],42,
                '#'+COLOURS[el][3],'han','rm')
        pic=s.photo(AXE,0,w-32,2340,-10,4,4,margin=1.04,ss=2)
        v3.paste(im,(x+13,365),pic,18,13)
        d=ImageDraw.Draw(im)
        for j,colour in enumerate(COLOURS[el]):
            a=x+w//2-218+j*111
            d.polygon([(a,2780),(a+13,2744),(a+111,2744),(a+98,2780)],'#'+colour)
        v3.text(im,(x+w//2,2823),el,25,'#c8ced4','mono','mm')
    im.save(OUT/'element_variants_sheet.png')

def render():
    s=Studio()
    for draw in (v3.hero,showcase,v3.motion,v3.diagnostics):
        print('Rendering',draw.__name__,flush=True)
        draw(s)

if __name__=='__main__':
    if '--preview' not in sys.argv and '--elements' not in sys.argv:
        export()
    comparison()
    if '--elements' not in sys.argv:
        render()
