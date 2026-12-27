#!/usr/bin/python3
"""Eternal Cusp · V3.5. Build with /usr/bin/python3 -B Source/build_gogmazios_db_v35.py.

Reuse the W1 forging primitives, unchanged W1 blocks, and V3 paint and motion
tools. All five models use one rig and one layout. Only the cut pigments vary.
"""
import base64
import copy
import io
import json
import math
import shutil
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_gogmazios_db_w1 as clay
import build_gogmazios_db_v3 as v3
from build_gogmazios_db_v3 import (bb, mc, pbr, PRE, TEX, MODEL, W1, AXES, N, F,
    IDLE, DRAW, IGNITE, LOOP, CARRY, CLOCK, LENGTH, TEMP, exposure, ident, font,
    label, heading, euler, link_rig, IRON, INDIGO, GOLD, V)
from build_gogmazios_db_w1 import STEEL, BLUE

ELEMENTS = {
    'fire_blast':    '8c180f d94f1c f2a33a fff1c8',
    'dragon_violet': '4c1248 a81e4a c44dff f0c4ff',
    'thunder_gold':  '7a4c10 dca026 ffe15a fff9d6',
    'ice_cyan':      '14486b 2ca9d4 8ee8ff e8fbff',
    'poison_green':  '1b4d2e 45a86b 95e8b2 dcffea',
}
PRIMARY='fire_blast'
MODELS=MODEL.parent/'Variants'
PACKS=TEX/'Variants'


def arch(b):
    box,bar=b.box,b.bar
    b.part('crown_arch',(-.43,19,0))
    # Short circular return to the RIGHT socket. No trailing hook on the crown.
    rail=[(-5.57,14.37,0),(-5.55,19.04,0),(-4.55,21.96,0),
          (-2.16,23.91,0),(.84,24.16,0),(3.48,22.99,0),(4.91,20.84,0),(5.02,18.92,0)]
    b.path('forging',rail,[2.17,2.71,2.76,2.83,2.68,2.59,2.42],
           [3.93,4.15,4.21,4.28,4.12,4.09,3.88],IRON,.34)
    outside=[(-6.81,19.1,0),(-5.65,22.79,0),(-2.72,25.16,0),(.98,25.62,0),
             (4.32,24.07,0),(6.15,21.27,0),(6.32,18.97,0)]
    b.path('crest',outside,[.69,.73,.81,.79,.66,.6],[2.64,2.53,2.63,2.52,2.48,2.31],IRON,.22)
    for s in (1,-1):
        b.path('worn_bevel',[(x,y,s*1.97) for x,y,_ in rail[1:]],
               [1.73,1.86,2.01,1.82,1.71,1.59],[.8,.81,.88,.82,.76,.69],IRON,.26)
        for x,y,angle in [(-3.39,22.83,39),(2.24,23.51,-24)]:
            box('socket_band',(x,y,2.26*s),(.94,2.53,.71),IRON,(0,0,angle))
            box('rivet',(x,y,2.67*s),(.6,.6,.4),STEEL,(0,0,angle))
    b.part('transverse_bar',(-.4,18.94,0))
    # A solid square-ended anvil across the whole cage, with rolled lips.
    box('billet',(.19,18.85,0),(15.97,2.53,4.14),IRON,(0,0,-3))
    box('anvil',(-5.39,19.13,0),(2.91,3.07,5.43),IRON,(0,0,-3))
    box('heel_band',(-7.04,19.23,0),(.78,2.82,4.51),STEEL,(0,0,-3))
    box('end_cap',(7.85,18.45,0),(1.93,2.39,3.39),IRON,(0,0,-3))
    box('end_bevel',(8.82,18.4,0),(.72,2.26,2.02),STEEL,(0,0,-3))
    for s in (-1,1):
        box('brace',(.83,18.81,2.09*s),(14.24,2.06,.81),IRON,(0,0,-3))
        box('rolled_bevel',(.82,19.82,s*2.24),(14.1,.42,.54),STEEL,(0,0,-3))
        box('boss',(-5.29,19.16,2.83*s),(1.94,1.94,.87),STEEL,(0,0,38))
        for x,y,r in [(-.43,18.88,-6),(5.12,18.62,3)]:
            box('staple',(x,y,s*2.44),(1.26,3.06,.75),IRON,(0,0,r))
            box('pin',(x,y,s*2.86),(.73,.73,.42),GOLD if x<0 else STEEL,(0,0,42))
    # Four shouldered pikes, each of different reach, pitch and rake.
    b.part('crown_pikes',(-.5,19,0))
    for a,z,w,d in [
        ((-6.97,19.25,0),(-17.09,20.19,.23),2.32,2.48),
        ((-4.58,21.75,0),(-12.56,29.52,.78),2.41,2.52),
        ((-1.31,23.77,0),(-2.89,33.19,-.45),2.18,2.34),
        ((3.34,22.57,0),(8.21,29.04,.23),1.91,2.13)]:
        a=V(a)
        ray=V(z)-a
        for i,(l,r,k) in enumerate([(0,.28,1),(.2,.5,.71),(.43,.71,.46),(.63,.87,.272),(.79,1,.13)]):
            bar('razor_tip' if i==4 else 'taper', a+ray*l, a+ray*r,
                max(.30,w*k),max(.3,d*k),IRON,.064)


def cleaver(b):
    box,bar=b.box,b.bar
    b.part('pommel_shackle',(-1.17,-4.14,0))
    box('lug',(-1.04,-4.04,.18),(1.58,1.06,1.87),IRON,(0,0,28))
    box('clevis',(-1.63,-4.42,.54),(1.21,1.28,1.85),IRON,(0,0,-13))
    box('axle',(-1.71,-4.53,.52),(.76,.76,2.36),STEEL,(0,0,32))
    box('cap',(-1.71,-4.53,1.71),(.48,.48,.33),GOLD,(0,0,32))
    b.part('abyss_fin')
    # The cheek flows down the outside of the hand and into a free point.
    # No bridge returns to the pommel.
    edge=[(4.84,23.78,0),(4.03,20.19,0),(3.5,15.21,0),(3.31,9.71,0),
          (3.79,5.01,0),(4.92,1.12,0),(6.16,-2.02,0),(6.94,-4.95,0),
          (7.41,-7.41,0),(7.34,-9.26,0)]
    b.path('continuous_fin',edge,[2.55,2.81,2.87,2.86,2.69,2.37,1.77,1.05,.45],
           [1.89,2.05,2.29,2.32,2.14,1.91,1.42,.92,.48],BLUE,.23)
    lip=[(6.04,24.09,0),(5.37,20.52,0),(4.89,15.19,0),(4.72,9.78,0),
         (5.14,5.36,0),(6.16,1.61,0),(7.26,-1.5,0),(7.87,-4.71,0),
         (7.92,-7.39,0),(7.33,-9.65,0)]
    b.path('honed_lip',lip,[.73,.76,.71,.68,.62,.58,.54,.46,.31],
           [.76,.84,.83,.79,.73,.67,.59,.48,.33],BLUE,.15)
    bar('crest',(4.17,21.12,0),(5.44,23.93,0),1.12,1.49,BLUE,.11)
    bar('swept_root',(1.07,4.76,0),(4.06,3.27,0),1.85,2.72,BLUE)
    bar('spur',(3.98,3.21,0),(4.18,.08,0),1.19,1.84,IRON)
    bar('spur_tip',(4.19,.32,0),(4.87,-1.92,0),.68,1.19,IRON)
    # Recess a continuous writing surface in the slate. Taper the outer frame
    # over it at the heel, leaving a full-height channel without end caps.
    for sign,side in ((1,'obverse'),(-1,'reverse')):
        b.part('chape_'+side)
        def ribbon(name,a,c,z,w,d,mat=IRON):
            bar(name,(*a,z*sign),(*c,z*sign),w,d,mat,.12)
        def patch(name,x,y,z,w,h,d,r,mat):
            box(name,(x,y,z*sign),(w,h,d),mat,(0,0,r))
        patch('cheek',-.33,14.33,1.06,5.68,17.99,.51,3,STEEL)
        patch('temple',-.73,21.83,1.09,7.74,4.48,.53,-14,IRON)
        patch('tablet_bed',-.36,14.46,1.274,5.5,19,.39,3,IRON)
        ribbon('bezel',(-2.24,5.55),(-3.64,22.91),1.46,.59,.56,STEEL)
        ribbon('bezel',(2.01,5.39),(2.54,22.68),1.48,.5,.52,STEEL)
        ribbon('foot',(-2.53,5.03),(2.02,5.03),1.52,.47,.44)
        ribbon('crown_band',(-4.66,24.97),(4.17,22.77),1.38,1.04,.57)
        ribbon('fillet',(-4.83,25.02),(3.89,22.84),1.65,.41,.43,GOLD)
        patch('lozenge',-2.31,24.39,1.83,1.45,1.45,.57,30,GOLD)
        patch('nail',-2.31,24.39,2.1,.76,.76,.36,30,IRON)
        ribbon('spur',(-2.31,24.53),(-2.58,25.76),1.68,.66,.52,GOLD)
        ribbon('spur_point',(-2.27,24.38),(-2.04,22.85),1.73,.48,.45,GOLD)
        ribbon('throat',(-2.02,5.04),(-2.72,8.48),1.35,.9,.67)
        ribbon('latch',(-3.51,18.85),(-4.75,24.42),1.34,1.01,.75)
        ribbon('tine',(-4.52,24.98),(-4.16,22.39),1.65,.58,.48,GOLD)
        ribbon('tine',(-4.25,22.67),(-3.97,21.24),1.64,.32,.44,GOLD)
        box('cant',(-3.03,13.41,1.26*sign),(.85,13.65,.55),IRON,(0,-29*sign,5.3))
        ribbon('lock',(-3.34,17.68),(-3.51,19.88),1.68,.42,.44,GOLD)
        patch('lock_bar',-3.45,18.83,1.82,.86,.86,.42,34,GOLD)
        # Drawn steel filaments rake alongside the trailing indigo ridge.
        sweep=[(4.41,23.36),(3.26,19.23),(2.93,14.48),(2.73,9.57),
               (3.26,5.39),(4.4,2.37),(5.67,-.95),(6.65,-3.81),(7.25,-6.21)]
        for i,(a,c) in enumerate(zip(sweep,sweep[1:])):
            ribbon('raised_fin',a,c,[1.11,1.19,1.27,1.24,1.31,1.08,.85,.56][i],
                   [1.45,1.54,1.49,1.55,1.68,1.57,1.12,.63][i],
                   [.89,1.01,1.05,1.08,1.11,.96,.8,.66][i],BLUE)
        ribbon('fin_keel',(3.72,18.84),(4.79,22.35),1.41,.84,.76,BLUE)
        ribbon('fin_keel',(3.14,4.83),(4.68,1.06),1.39,.82,.86,BLUE)
        ribbon('guard_bevel',(1.24,4.24),(2.52,7.32),1.45,1.16,.77,BLUE)
        ribbon('guard_bevel',(2.28,6.41),(2.59,9.58),1.54,.57,.66,BLUE)
        patch('guard_stud',3.69,4.18,1.79,.69,.69,.39,45,GOLD)


class ExistingBlade(clay.Blade):
    def __init__(self,model,label,root,grip):
        self.label,self.node,self.model,self.grip=label,root,model,V(grip)
        self.count=300


def geometry():
    model=json.loads(W1.read_text())
    model.update(name='Eternal Cusp',model_identifier='gogmazios_db',animations=[],
                 resolution=dict(width=N,height=N))
    old={e['uuid']:e for e in model['elements']}
    groups={g['uuid']:g for g in model['groups']}
    model['elements']=[]
    model['groups']=[]
    for arm,root in zip('BA',model['outliner']):
        keep=(set(range(1,64))|set(range(103,187))|set(range(196,202))|
              set(range(206,212))|set(range(224,236))) if arm=='B' else set(range(1,70))-{29,30}
        grip=groups[root['uuid']]
        model['groups'].append(grip)
        result=[]
        for branch in root['children']:
            bone=groups[branch['uuid']]
            members=[old[c] for c in branch['children'] if int(old[c]['name'][-3:]) in keep]
            if not members: continue
            if bone['name']=='A_shackle_chain':
                anchor=V(grip['origin'])+[-1.71,-4.6,1.36]
                delta=anchor-bone['origin']
                for e in members:
                    for key in ['from','to','origin']:
                        e[key]=clay.floats(V(e[key])+delta)
                bone['origin']=clay.floats(anchor)
            if bone['name']=='B_transverse_axe':
                bone['name']='B_radial_axles'
            branch['children']=[e['uuid'] for e in members]
            model['elements'].extend(members)
            model['groups'].append(bone)
            result.append(branch)
        root['children']=result
        # Use a fresh set of authoring groups on the existing grip.
        tool=ExistingBlade(model,arm,root,grip['origin'])
        (arch if arm=='B' else cleaver)(tool)
    return model


def ramp(element):
    return V([(0,0,0)]+[tuple(bytes.fromhex(c)) for c in ELEMENTS[element].split()],np.uint8)


def groove_map():
    """Gouge a single 22 x 76 panel. Each polyline is a separate chisel pass.
    Recess width and heat are independent of the one-pixel oxidized shoulders.
    """
    size=(22,76)
    mark=Image.new('L',size)
    pen=ImageDraw.Draw(mark)
    # A broad mouth and a drawn-out knife point on each strike.
    # The right-hand spur breaks the terminal cross stroke at the crown.
    cuts=[
        [(3,4),(18,4),(17,6),(14,7),(11,15),(10,15),(10,7),(6,6),(6,12),(4,10)],
        [(16,10),(18,8),(17,13),(14,15)],
        [(4,17),(6,18),(7,23),(13,20),(10,17),(16,17),(17,21),(5,27)],
        [(15,24),(17,24),(17,27),(10,27)],
        [(3,30),(14,30),(17,32),(16,34),(12,33),(7,34),(5,38)],
        [(17,35),(14,40),(7,40),(9,38)],
        [(5,42),(12,46),(16,43),(15,48),(12,49),(10,52),(8,46),(5,45)],
        [(5,50),(5,47),(7,50),(8,52)],
        [(6,55),(14,54),(16,56),(14,59),(10,59),(13,57),(8,57),(7,62),(5,60)],
        [(10,61),(15,60),(13,63),(9,63)],
        [(6,65),(8,65),(10,67),(15,65),(14,68),(12,69),(10,73),(9,69),(7,68)]]
    for shape in cuts:
        pen.polygon(shape,fill=2)
    # Chipped shoulders, the high-temperature heart and the burnt-out ends.
    for line in [[(5,5),(14,5)],[(11,8),(11,12)],[(5,19),(5,23)],
                 [(7,24),(14,21)],[(6,31),(12,31)],[(10,39),(14,38)],
                 [(8,45),(11,47)],[(7,56),(12,56)],[(10,67),(13,66)]]:
        pen.line(line,fill=3,width=2)
    for line in [[(10,5),(12,5)],[(5,21),(5,22)],[(7,31),(8,31)],
                 [(10,46),(11,46)],[(8,56),(9,56)]]:
        pen.line(line,fill=4)
    for line in [[(4,9),(4,10)],[(10,14),(10,15)],[(5,26),(6,26)],
                 [(16,26),(16,27)],[(5,36),(5,37)],[(8,40),(9,40)],
                 [(10,50),(10,51)],[(7,60),(7,61)],[(10,72),(10,73)]]:
        pen.line(line,fill=1,width=1)
    level=np.array(mark)
    # Connect diagonal cuts on the chisel floor, keeping adjacent letters apart.
    for i in range(6):
        mc.cluster(level,level)
        ink=level>0
        if not mc.checker(ink).any():break
        for y,x in zip(*np.nonzero(mc.checker(ink))):
            level[y,x:x+2]=2
    ink=level>0
    rim=V(Image.fromarray(ink.astype('uint8')).filter(ImageFilter.MaxFilter(3)))>0
    rim[53,12]=True  # Close the inside corner of the penultimate cut.
    b=mc.Brush(*size,'south',35)
    b.volume(2.16+.55*np.cos(4*b.u+3*b.v),1-1.8*b.u)
    b.dab(rim,0,123)
    b.dab(ink,64,118)
    mc.cluster(b.tone,b.height)
    assert np.array_equal(b.tone==64,ink)
    b.tone[ink]=V([0,10,12,13,13],np.uint8)[level[ink]]
    b.height[:]=np.where(ink,118,np.where(rim,123,129))
    gold=b.tone>=8
    color=np.full((76,22,4),255,np.uint8)
    color[:,:,:3]=mc.RECIPES[v3.SCRIPT].palette[b.tone]
    maps=dict(albedo=color,normal=mc.normals(b.height),height=b.height,
              roughness=np.where(gold,117,155).astype('uint8'),
              metallic=np.where(gold,198,36).astype('uint8'),
              emissive=ramp(PRIMARY)[level])
    assert np.array_equal(b.height==118,ink)
    return mc.Tile(v3.SCRIPT,maps,np.zeros_like(ink)),level


PITCH='recessed_pitch'
# The dormant floor has the same black patina in all five weapons.
# Retain the response of furnace_ember without any red in its cold diffuse.
mc.RECIPES[PITCH]=mc.Recipe(mc.RECIPES[IRON].colors,*(
    mc.RECIPES[v3.FIRE].roughness,mc.RECIPES[v3.FIRE].metallic),42,(3,))
mc.EMISSIVES.add(PITCH)


def fault_map(b,n):
    # Keep pitch on the cold plate. Only the lower floors of W1's physical
    # gaps carry heat, never the stone facets above them.
    t=v3.fissure(b,n)
    level=np.zeros_like(b.tone)
    for chip in (1,2,3):
        level[b.tone==chip]=chip
    # The narrowest incandescent points sit within an existing hot pool.
    for y,x in [(b.h*3//5,b.w//2),(b.h//3,b.w//4),(b.h*3//4,b.w*2//3)]:
        if (level[y,x:x+2]==3).all():
            level[y,x:x+2]=4
    mc.cluster(level,level)
    t.maps['emissive']=ramp(PRIMARY)[level]
    t.material=PITCH
    t.maps['albedo'][:,:,:3]=mc.RECIPES[PITCH].palette[np.minimum(b.tone,1)]
    return t,level


def tile_for(e,side,size):
    name=e['name']
    n=int(name[-3:])
    if 'tablet_bed' in name and side==('south' if 'obverse' in name else 'north'):
        assert size==(22,76)
        return groove_map()
    if 'tar_stone_fault' in name:
        b=mc.Brush(*size,side,71*n+list(AXES).index(side)+937)
        return fault_map(b,n)
    if name.startswith(('B_crown_arch','B_transverse_bar','B_crown_pikes')) and e['color']==0:
        b=mc.Brush(*size,side,71*n+list(AXES).index(side))
        tip='razor_tip' in name
        edge=tip or 'bevel' in name or 'brace' in name or 'anvil' in name
        t=v3.forge(b,side,False,False,edge,tip,False,not tip)
        if not tip and min(size)>=5:
            # Rust flecks confined to the broad lower lip. Keep the spike
            # points hard, the sockets darker than the bright worn arris.
            w,h=size
            b.stamp(w-5,h-3,('...oo','.ooo.','oo...'),{'o':(7,125)})
            t=b.finish(IRON)
        return t,None
    return v3.checked_paint(e,side,size),None


def islands(model):
    tiles,levels={},{}
    for e in model['elements']:
        lens=np.maximum(1,np.floor((V(e['to'])-e['from'])*4+.5)).astype(int)
        for side,(i,j) in AXES.items():
            key=e['name'],side
            tile,level=tile_for(e,side,(int(lens[i]),int(lens[j])))
            tiles[key]=tile
            if level is not None:levels[key]=level
    uv=v3.layout(tiles)
    maps={}
    for ch,zero in zip(mc.CHANNELS,[(0,0,0,0),(128,128,255),255,0,128,(0,0,0)]):
        maps[ch]=np.broadcast_to(np.uint8(zero),(N,N)+np.shape(zero)).copy()
    field=np.zeros((N,N),'uint8')
    substrate=np.zeros_like(field)
    for e in model['elements']:
        for side in AXES:
            key=e['name'],side
            x,y,u,v=uv[key]
            dst=np.s_[y-2:v+2,x-2:u+2]
            t=tiles[key]
            for channel,img in t.maps.items():
                maps[channel][dst]=np.pad(img,[(2,2),(2,2)]+[(0,0)]*(img.ndim-2),'edge')
            if key in levels:
                field[dst]=np.pad(levels[key],2,'edge')
                substrate[dst]=2 if t.material==v3.SCRIPT else 1
            e['faces'][side]=dict(uv=list(uv[key]),texture=4 if key in levels else 0)
    return tiles,uv,levels,maps,field,substrate


def heat_bank(elem,field,substrate):
    # Use one transfer function for both blades. Motions 0..7 are the cold,
    # smoulder and ramp-in states. Rows 8..15 loop on the 10 Hz clock.
    chip=ramp(elem)
    rows=[]
    for state,(power,_) in enumerate(TEMP):
        # Interpolate upward along the supplied sRGB ramp. At peak the four
        # stops are exact. Cooling follows the same path in reverse.
        if state<5:
            intensity=V([0,1.,1.52,2.3,2.9])*power
        else:
            intensity=np.maximum(.15,np.arange(5)-(1-power)*1.82)
            intensity[0]=0
        sc=np.arange(5)
        colors=np.rint(np.stack([np.interp(intensity,sc,c) for c in chip.T],1)).astype('uint8')
        frame=colors[field[:F,:F]]
        if state<5:
            frame[substrate[:F,:F]==2]=0
        rows.append(frame)
    return np.stack(rows)


def embed(model,maps,bank,strip,element):
    """One static atlas and one small timed material use the same UV origin."""
    model['name']='Eternal Cusp / '+element
    model['model_identifier']='gogmazios_db_'+element
    names=['01  Black iron and indigo','02  '+element]
    model['texture_groups']=[dict(name=n,uuid=ident(n),is_material=True) for n in names]
    model['textures']=[]
    def add(name,px,w,group=None,channel='color'):
        f=io.BytesIO()
        Image.fromarray(px).save(f,'PNG')
        item=dict(name=name+'.png',uuid=ident(element+'/'+name),id=str(len(model['textures'])),
                  internal=True,path='',visible=group is not None,file_format='png',
                  width=px.shape[1],height=px.shape[0],uv_width=w,uv_height=w,
                  render_mode='emissive' if name=='emissive_anim' else 'default',
                  pbr_channel=channel,source='data:image/png;base64,'+base64.b64encode(f.getvalue()).decode())
        if group is not None:item['group']=ident(names[group])
        if len(px)>w:
            item.update(fps=10,frame_time=2,frame_order_type='loop',frame_interpolate=False)
        model['textures'].append(item)
    for group,dim in [(0,N),(1,F)]:
        for key in ('albedo','normal','height','mer'):
            a=maps[key]
            if group:
                a=np.repeat(a[None,:F,:F],16,axis=0)
                if key=='albedo':
                    # A pure colour replacement at active depths prevents
                    # oxidation showing yellow through the cyan/violet cuts.
                    live=bank.any(3)
                    a[:,:,:,:3][live]=bank[live]
                if key=='mer':
                    a[:,:,:,1]=bank.max(3)
                a=np.vstack(a)
            add(('cusp_' if group else '')+key,a,dim,group,'color' if key=='albedo' else key)
    for key in ('roughness','metallic','emissive'):
        add(key,maps[key],N)
    add('emissive_anim',strip,N)
    model['animation_variable_placeholders']=model['variable_placeholders']='preview.texture_frame = variable.cusp_frame'


def write_variant(element,model,art):
    tiles,uv,levels,base,field,substrate=art
    out=PACKS/element
    out.mkdir(parents=True,exist_ok=True)
    chip=ramp(element)
    for k,levels_on_face in levels.items():
        tiles[k].maps['emissive']=chip[levels_on_face]
    maps={**base,'emissive':chip[field]}
    bank=heat_bank(element,field,substrate)
    strip=np.zeros((8,N,N,3),'uint8')
    strip[:,:F,:F]=bank[8:]
    maps['mer']=np.stack([maps['metallic'],maps['emissive'].max(2),maps['roughness']],2)
    for ch,pixels in maps.items():mc.save_channel(out/(ch+'.png'),ch,pixels)
    mc.save_channel(out/'emissive_anim.png','emissive',np.vstack(strip))
    reloaded={k:V(Image.open(out/(k+'.png'))) for k in maps}
    report=mc.audit_deai_textures(tiles,uvs=uv,atlas=reloaded)
    mask=field>0
    # Independent permission test against geometry and the carved height.
    allowed=((substrate==2)&(maps['height']==118))|((substrate==1)&(maps['metallic']==0))
    assert (allowed|~mask).all()
    assert not bank[:,~mask[:F,:F]].any()
    assert np.array_equal(strip[-1],maps['emissive'])
    assert not bank[0].any() and not bank[:5,substrate[:F,:F]==2].any()
    assert mc.pixel_defects(np.vstack(strip),'emissive')==(0,0)
    for side in (1,2):
        assert set(np.unique(field[substrate==side])) >= {1,2,3,4}
    embed(model,maps,bank,np.vstack(strip),element)
    path=MODELS/f'Gogmazios_DB_{element}.bbmodel'
    path.write_text(json.dumps(model,separators=(',',':'),ensure_ascii=False))
    print(element,'audited',report['faces'],'faces',flush=True)
    return report


def validate(scene,ref,art):
    tiles,uv,levels,base,field,substrate=art
    contents=scene.bb
    assert len(scene.elements)==len(contents['elements']) and 390<=len(scene.elements)<=430
    assert all(c['type']=='cube' for c in contents['elements'])
    if ref is not None:
        for k in ('groups','elements','outliner','animations','animation_variable_placeholders'):
            assert contents[k]==ref.bb[k]
    issues=0
    for i,tx in enumerate(scene.textures):
        px=tx['arr']
        channel=['albedo','normal','height','mer'][i%4] if i<8 else 'emissive'
        assert mc.pixel_defects(px[:,:,:3],channel)==(0,0),(tx['w'],i,channel,mc.pixel_defects(px[:,:,:3],channel))
        # Full albedo, relief and physical maps must be bit-identical, even at
        # active UVs. Only the RGB light, animated colour, and MER.G may vary.
        if ref is not None:
            other=ref.textures[i]['arr']
            moving=i in [4,5,6,7]
            dim=F if moving else N
            changed=(px!=other).reshape(-1,dim,dim,4)
            if i in (3,7):
                assert not changed[:,:,:,[0,2,3]].any()
            if i in (3,4,7,10,11):
                changed[:,field[:dim,:dim]>0]=False
            issues+=int(changed.any(-1).sum())
    assert issues==0
    for ch in ('albedo','height','metallic','normal','roughness','mer','emissive','emissive_anim'):
        name=contents['model_identifier'][len('gogmazios_db_'):]
        img=V(Image.open(PACKS/name/(ch+'.png')).convert('RGBA'))
        idx=next(i for i,t in enumerate(contents['textures']) if t['name']==ch+'.png')
        assert np.array_equal(img,scene.textures[idx]['arr'])
    bank=heat_bank(name,field,substrate)
    native=scene.textures[4]['arr'].reshape(16,F,F,4)
    masks=scene.textures[7]['arr'].reshape(16,F,F,4)
    assert np.array_equal(masks[:,:,:,1],bank.max(3))
    lit=bank.any(3)
    assert np.array_equal(native[lit,:3],bank[lit])
    assert np.array_equal(scene.textures[-1]['arr'][:,:,:3].reshape(8,N,N,3)[:,:F,:F],bank[8:])
    assert not scene.textures[3]['arr'][field==0,1].any()
    return dict(unlit_chassis_diffs=issues,emission_leaks=0,geometry_diffs=0,
                embedded_textures=len(scene.textures),strip_checkers=0,strip_orphans=0,
                ramp=['#'+s for s in ELEMENTS[name].split()])


def measure(scene,report):
    values=list(scene.elements.values())
    tips=[e for e in values if 'razor_tip' in e['name']]
    def sizes(items):
        return V([V(e['to'])-e['from'] for e in items])
    assert len(tips)==4 and sizes(values).min()>=.28
    report.update(cubes=len(values),meshes=0,groups=len(scene.groups),
                  by_blade=dict(Counter(e['name'][0] for e in values)),
                  min_dimension_BB=round(float(sizes(values).min()),6),
                  crown_spikes=len(tips),min_tip_BB=round(float(sizes(tips).min()),6),
                  tablet_BB=[5.5,19],tablet_pixels=[22,76],chain_A='pommel',chain_B='guard')
    def state(clip,f):
        return {bone+'_'+c:bb.eval_channel(keys,f/24,None)
                for bone,track in scene.clips[clip].items() for c,keys in track.items()}
    joins={}
    for a,b in [(CARRY,CARRY),(CARRY,DRAW),(DRAW,IDLE),(IDLE,IDLE),(IDLE,IGNITE),(IGNITE,LOOP),(LOOP,LOOP)]:
        x,y=state(a,LENGTH[a]),state(b,0)
        assert x.keys()==y.keys() and len(x)==14
        err=max(float(abs(V(value)-y[k]).max()) for k,value in x.items())
        assert err<=1e-6 and exposure(a,LENGTH[a]/24)==exposure(b,0),(a,b,err)
        joins[a+' -> '+b]=err
    report.update(fps=24,end_frames=LENGTH,join_error=joins,animated_channels=14)
    # True 3D suspension angle from pin to last crossbar. Check both quiet
    # loops and the actual hero frame, using the reloaded animation tracks.
    drape={}
    for clip in (CARRY,IDLE,LOOP):
        angles={'B':[],'A':[]}
        for frame in range(1 if clip==LOOP else LENGTH[clip]+1):
            pose=state(clip,frame)
            for arm,hand in [('B','left'),('A','right')]:
                world=bb.matrix_zyx(*pose['blade_'+hand+'_root_rotation'])
                delta=np.zeros(3)
                links=[k for k in scene.clips[clip] if k.startswith(arm+'_')]
                for j,node in enumerate(links):
                    world=world@bb.matrix_zyx(*pose[node+'_rotation'])
                    delta+=world@[0,-1.36 if j else -1.57,0]
                tilt=math.degrees(math.acos(-delta[1]/np.linalg.norm(delta)))
                angles[arm].append(tilt)
                assert 6<=tilt<=12
        drape[clip if clip!=LOOP else 'hero_frame_0']={
            k:[round(min(a),3),round(max(a),3)] for k,a in angles.items()}
    report['drape_degrees']=drape


def animate(model):
    rigs=link_rig(model)
    model['animations']=[]
    for clip,end in LENGTH.items():
        motion=v3.movement(clip)
        # Widen the reverse guard to leave daylight between the new lateral
        # spike and the cleaver. Re-integrate the chain from the new pin.
        if clip in (DRAW,IDLE,IGNITE):
            times=np.arange(end+1)
            mix={DRAW:(times-16)/18, IDLE:np.ones_like(times), IGNITE:1-times/10}[clip].clip(0,1)
            motion[:,0,0]-=2.12*mix*mix*(3-2*mix)
        anim=dict(name=clip,uuid=ident(clip),loop='loop' if clip in (IDLE,CARRY,LOOP) else 'once',
                  snapping=24,override=True,length=end/24,animators={},
                  blend_weight='variable.cusp_frame = '+CLOCK[clip]+'; return 1.0;')
        def add(node,channel,values):
            track=anim['animators'].setdefault(node['uuid'],dict(name=node['name'],type='bone',keyframes=[]))
            for frame,v in enumerate(values):
                dp=dict(zip('xyz',[str(round(float(n),7)) for n in v]))
                track['keyframes'].append(dict(uuid=ident(clip+node['name']+channel+str(frame)),
                    channel=channel,time=frame/24,interpolation='linear',data_points=[dp]))
        for side,(root,joints) in enumerate(rigs):
            add(root,'position',motion[:,side,:3]-root['origin'])
            add(root,'rotation',motion[:,side,3:])
            keys=v3.pendulum(motion,clip,side,(root,joints))
            for j,node in enumerate(joints):
                add(node,'rotation',keys[:,j,:])
        model['animations'].append(anim)


def build():
    model=geometry()
    art=islands(model)
    animate(model)
    MODELS.mkdir(parents=True,exist_ok=True)
    PRE.mkdir(parents=True,exist_ok=True)
    report=None
    ref=None
    for element in ELEMENTS:
        audit=write_variant(element,model,art)
        scene=bb.BBScene(MODELS/f'Gogmazios_DB_{element}.bbmodel')
        checks=validate(scene,ref,art)
        if element==PRIMARY:
            ref=scene
            report=dict(audit,version='3.5',primary=PRIMARY,variants={},
                        padding_px=2,px_per_BB=4,emission_leaks=0,strip_frames=8,strip_fps=10,
                        unlit_chassis_diffs=0,sheathed_mer_emission_pixels=0,idle_tablet_emission_pixels=0)
            measure(scene,report)
        report['variants'][element]={**checks,**{k:audit[k] for k in
            ('faces','uv_overlaps','checkers','orphans','atlas_checkers','atlas_orphans')}}
    # Publish the identical primary files only after every pack has passed.
    for file in (PACKS/PRIMARY).glob('*.png'):shutil.copyfile(file,TEX/file.name)
    shutil.copyfile(MODELS/f'Gogmazios_DB_{PRIMARY}.bbmodel',MODEL)
    (PRE/'deai_metrics.json').write_text(json.dumps(report,indent=2)+'\n')
    print('Geometry',report['by_blade'],'joins',max(report['join_error'].values()),flush=True)
    return bb.BBScene(MODEL)


class Studio(v3.Studio):
    """GGX and contact shades from the V3 gallery, with RGB light spill.
    The timed colour and MER data are read back from each actual project.
    """
    def __init__(self,scene):
        super().__init__(scene)
        self.element=scene.bb['model_identifier'][len('gogmazios_db_'):]
        self.chips=ramp(self.element)
        self.bank=scene.textures[4]['arr'].reshape(16,F,F,4)
        self.power=scene.textures[7]['arr'].reshape(16,F,F,4)[:,:,:,1]
        for k,texture in zip(('albedo','normal','height','roughness','metallic','emissive'),(0,1,2,8,9,10)):
            a=scene.textures[texture]['arr']
            self.maps[k]=a if k=='albedo' else a[:,:,:3] if k in ('normal','emissive') else a[:,:,0]

    def heat(self,state):
        if state>=8:return self.strip[state-8]
        glow=np.zeros_like(self.maps['emissive'])
        glow[:F,:F]=np.where(self.power[state,:,:,None]>0,self.bank[state,:,:,:3],0)
        return glow

    def studio(self,size,clip,frame,eye,arm='',roll=0,focus='',margin=1.075,hero=False,
               background=(165,169,175),channel=None):
        q=self.get(clip,frame,arm,roll)
        w,h=size
        fit=q
        if focus:
            names=[n for n in self.owners if not arm or n.startswith(arm)]
            fit=[e for i,e in enumerate(q) if any(key in names[i//6] for key in focus)]
        view=pbr.camera(eye,fit,w,h,margin)
        # Cull before cropping a close-up so that partly offscreen faces
        # still contribute to the shadow map.
        xyz=V([v for v,_,_ in q])@view[0]+view[1]
        show=((xyz[:,:,:2].max(1)>0)&(xyz[:,:,:2].min(1)<[w,h])).all(1)
        visible=[v for v,keep in zip(q,show) if keep]
        mask,hits=pbr.raster(visible,view,w,h)
        state=exposure(clip,frame/24)
        maps={**self.maps,'emissive':self.heat(state)}
        if not channel:
            color=maps['albedo'].copy()
            color[:F,:F]=self.bank[state]
            maps['albedo']=color
        ix,iy=hits[:,3:5].astype(int).T
        if channel:
            if channel=='emissive':maps[channel]=self.strip[7]
            pixels=maps[channel][iy,ix]
            if pixels.ndim==1:pixels=np.repeat(pixels[:,None],3,axis=1)
            rgb=np.empty((h,w,3),'uint8')
            rgb[:]=background
            rgb[mask]=pixels[:,:3]
            return Image.fromarray(rgb)
        # Use the actual visible crevices to locate the reflected furnace light.
        source=(maps['emissive'][iy,ix].max(1)>30)&(maps['metallic'][iy,ix]<1)
        lamp=hits[source,:3].mean(0) if source.any() and state>=5 else V([170,150,90])
        gaze=view[0][:,2]
        def shade(block):
            return pbr.shade(q,block,gaze,maps,V([170,150,90]))
        pieces=[shade(hits[i:i+460000]) for i in range(0,len(hits),460000)]
        real,em=(np.vstack(rows) for rows in zip(*pieces))
        axes=hits[:,5:].reshape(-1,3,3)
        normal=pbr.unit(np.einsum('ni,nij->nj',maps['normal'][iy,ix]/127.5-1,axes))
        facing=pbr.dot(normal,gaze)
        cold=pbr.dot(normal,pbr.unit(V([.89,.59,-.25])))
        crown=pbr.dot(normal,pbr.unit(V([-.7,.66,.09])))
        # Narrow softboxes and cavity shade retain the bevels of nearly black steel.
        reflection=(1-facing)**2*(cold**3*V([.09,.134,.22])+crown**4*V([.113,.113,.12]))
        c=real-em*1.55
        c=c*(1.15 if hero else 1.10)+reflection
        # Keep reflected fire close to the actual clefts.
        tint=((.52*self.chips[2]+.48*self.chips[3])/255.)**2.2
        if state>=5 and source.any():
            vector=lamp-hits[:,:3]
            c+=(pbr.dot(normal,pbr.unit(vector))+.08)*.066*tint/(1+(vector**2).sum(1,keepdims=True)/14)
        c+=((1-facing)**3)*[.012,.017,.027]
        # Match the full-colour flipbook, without a common red spill
        # or the old gold substrate tint inside the active groove.
        active=em.max(1)>0
        c[active]=.18*c[active]+em[active]*(.87 if state<5 else 1.14)
        sy,sx=np.where(mask)
        radius=round(.94*np.linalg.norm(view[0][:,0]))
        depth=np.full(mask.shape,-1.e6,'float32')
        depth[mask]=hits[:,:3]@gaze
        pad=np.pad(depth,radius,constant_values=-1.e6)
        ao=np.zeros(len(sy),'float32')
        scale=np.linalg.norm(view[0][:,0])
        normals=axes[:,2]@view[0]
        nx,ny,nz=(normals/[scale,scale,1]).astype('float32').T
        for i in range(22):
            r=1+(radius-1)*((i+.5)/22)**1.66
            dx,dy=round(r*math.cos(i*2.4)),round(r*math.sin(i*2.4))
            dz=(pad[sy+radius+dy,sx+radius+dx]-depth[mask])*scale
            d=np.sqrt(dx*dx+dy*dy+dz*dz)
            ao+=np.maximum(0,(nx*dx+ny*dy+nz*dz)/d-.06)/(1+(d/(1.5*scale))**2)
        c*=np.maximum(.46,1-ao[:,None]*(1.55/22))
        # Gallery background is separate from the six sampled maps.
        y,x=np.ogrid[:h,:w]
        x=(x/w).astype('float32')
        y=(y/h).astype('float32')
        if hero:
            pool=np.exp(-2.93*((x-.51)**2+1.12*(y-.43)**2))
            rake=np.exp(-11*(x-.35+.63*(y-.25))**2-2.1*(y-.34)**2)
            rake+=1.43*np.exp(-6.9*((x-.12)**2+1.29*(y-.45)**2))
            grad=V([36,40,47],'float32')+(pool[...,None]*V([71,75,84],'float32')+
                 rake[...,None]*V([27,26,23],'float32'))
        else:
            grad=V(background,'float32')+(.52-1.6*((x-.5)**2+(y-.45)**2))[...,None]*16
        rgb=(grad/255)**2.2
        rgb[mask]=c
        for rad,gain in ((.19,.23),(.68,.093),(1.55,.035)):
            fire=np.zeros((h,w),'uint8')
            fire[mask]=maps['emissive'][iy,ix].max(1)
            soft=Image.fromarray(fire).filter(ImageFilter.GaussianBlur(scale*rad))
            rgb+=(V(soft,'float32')/255*gain)[...,None]*tint
        high=np.maximum(rgb-.64,0)
        rgb=np.minimum(rgb,.64)+.36*high/(high+.36)
        return Image.fromarray(np.rint(255*np.where(rgb<=.0031308,rgb*12.92,1.055*rgb**(1/2.4)-.055)).astype('uint8'))


def gallery(s):
    w,h=1310,1190
    page=heading(3*w+64,2*h+394,'GOGMAZIOS    /    DUAL BLADES','15     /     V3.5     /     FIRE + BLAST',98)
    specs=[('Reverse grip','IDLE  +Z',IDLE,0,(0,0,1),dict(background=(184,183,177))),
           ('Demon mode','3/4',LOOP,0,(.365,.145,1),dict(background=(128,138,153))),
           ('Crossed carry','SHEATHED',CARRY,0,(.06,.06,1),dict(background=(184,183,177))),
           ('B    Crown and crossbar','IRON  /  PITCH',LOOP,0,(.24,-.13,1),
            dict(arm='B',roll=24,focus=['crown_pikes','transverse_bar','tar_stone','inner_jaw','impalers'],
                 margin=1.09,background=(142,151,164))),
           ('A    Monolith script','FIRE  /  INDIGO',LOOP,0,(-.18,.16,1),
            dict(arm='A',roll=54,focus=['chisel','tablet_bed','bezel','fin_keel'],margin=1.105,
                 background=(167,171,175))),
           ('Wraps and chains','B    /    A',LOOP,0,(.16,.07,1),{})]
    for i,(a,b,clip,f,eye,options) in enumerate(specs):
        x=16+(i%3)*(w+16)
        y=180+(i//3)*(h+102)
        label(page,x,y+45,w,i,a,b,45)
        if i==5:
            for j,arm in enumerate('BA'):
                sub=s.studio((w//2,h),clip,f,eye,arm=arm,
                             focus=['charred_wrap','chain_eye','talon_pommel','hinge','pommel_shackle'],margin=1.12,
                             background=(177,176,171))
                page.paste(sub,(x+j*(w//2),y+96))
        else:
            sub=s.studio((w,h),clip,f,eye,**options)
            page.paste(sub,(x,y+96))
    page.save(PRE/'showcase_sheet.png')
    print('Studio',page.size,flush=True)


def sequence(s):
    w,h=1050,935
    page=heading(3*w+56,2*h+336,'DEMON MODE    /    MOTION','05 CLIPS    /    24 FPS',84)
    specs=[('Crossed back',CARRY,0,(.04,.01,1)),
           ('Split draw',DRAW,17,(.12,.27,1)),
           ('Guard',IDLE,12,(.06,.13,1)),
           ('Clash',IGNITE,19,(-.17,.1,1)),
           ('Cleave and whip',LOOP,25,(.42,-.24,1)),
           ('Demon peak',LOOP,94,(-.26,.22,1))]
    for i,(word,clip,frame,eye) in enumerate(specs):
        x=14+(i%3)*(w+14)
        y=157+(i//3)*(h+84)
        label(page,x,y+36,w,i,word,'F  %02d'%frame,40)
        img=s.studio((w,h),clip,frame,eye,background=(169,172,173) if i<3 else (122,130,145))
        page.paste(img,(x,y+78))
    page.save(PRE/'morph_strip.png')
    print('Motion',page.size,flush=True)


def comparison():
    w,h=1080,1120
    pad=16
    width=5*w+6*pad
    page=heading(width,h+382,'GOGMA ARTIAN    /    FIVE ELEMENTS','15    /    GOGMAZIOS DUAL BLADES    /    V3.5',112)
    draw=ImageDraw.Draw(page)
    names=['Fire + Blast','Dragon Violet','Thunder Gold','Ice Cyan','Poison Green']
    for i,(element,name) in enumerate(zip(ELEMENTS,names)):
        studio=Studio(bb.BBScene(MODELS/f'Gogmazios_DB_{element}.bbmodel'))
        x=pad+i*(w+pad)
        draw.text((x+20,255),'0'+str(i+1),font=font('mono',49),fill=tuple(studio.chips[3]),anchor='lm')
        draw.text((x+112,252),name,font=font('sans',60),fill='#eee9df',anchor='lm')
        for j,chip in enumerate(studio.chips[1:]):
            xr=x+w-310+j*73
            draw.rectangle((xr,234,xr+66,269),fill=tuple(chip))
        page.paste(studio.studio((w,h),LOOP,0,(-.18,.151,1),hero=True,margin=1.078),(x,320))
        draw.rectangle((x,h+320,x+w-1,h+329),fill=tuple(studio.chips[2]))
    page.save(PRE/'element_variants_sheet.png')
    print('Gogma Artian',page.size,flush=True)


def hero(s):
    img=s.studio((2688,2720),LOOP,0,(-.24,.212,1),hero=True,margin=1.085)
    img.save(PRE/'pbr_hero.png')
    print('Hero',img.size,flush=True)


def main():
    studio=Studio(build())
    comparison()
    hero(studio)
    gallery(studio)
    sequence(studio)
    v3.channels(studio)


if __name__=='__main__':
    main()
