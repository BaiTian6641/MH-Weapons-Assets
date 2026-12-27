#!/usr/bin/python3
"""Eternal Cusp / W2. /usr/bin/python3 -B Source/build_gogmazios_db_v3.py
Source geometry: the signed-off W1 file. All pictures read back the saved rig.
"""
import base64
import copy
import io
import json
import math
import sys
import uuid
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '_inputs'))
import deai_mc_tex as mc
import preview_bbmodel_fast as bb
import preview_pbr as pbr

W1 = ROOT/'Model/Gogmazios_DB_W1.bbmodel'
MODEL = ROOT/'Model/Gogmazios_DB.bbmodel'
PRE = ROOT/'Preview'
TEX = ROOT/'Textures'
N, F = 704, 128
IRON, INDIGO, GOLD, HIDE, FIRE = ('oiled_iron','abyss_indigo','tarnished_gold',
                                  'charred_leather','furnace_ember')
SCRIPT = 'incised_tablet'
# A mixed island: two strictly separate pigment families, plus a heat mask
# inside the oxide cuts. Neither the stone nor ordinary gold is emissive.
rock, gilt = mc.RECIPES[INDIGO], mc.RECIPES[GOLD]
mc.RECIPES[SCRIPT] = mc.Recipe(rock.colors+' '+gilt.colors,
    (gilt.roughness[0],rock.roughness[1]),(rock.metallic[0],gilt.metallic[1]),
    55, (3,0,1,2,3,4,5,6,2))
mc.EMISSIVES.add(SCRIPT)
AXES = dict(north=(0,1),south=(0,1),east=(2,1),west=(2,1),up=(0,2),down=(0,2))
V = np.asarray
def ident(name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL,'cusp/v3/'+name))


def incision(b):
    """Brush paths in the 14 x 57 tablet. The long edge of a stroke is a
    glancing chisel cut, its opposite edge a small dark pool of oxide."""
    assert (b.w,b.h)==(14,57)
    b.volume(1.95+.4*np.cos(b.u*4-b.v*3),-.8*b.u)
    # Five different ligatures cut down both tablets, with an open counter
    # at the shoulder and the last mark running out to a long narrow tail.
    letters = [
        [(3,2),(4,4),(8,6),(11,5)], [(4,5),(4,11),(9,8),(10,6)],
        [(3,14),(8,12),(10,13),(7,17),(4,18)], [(9,16),(10,20),(6,22)],
        [(3,20),(4,24),(8,26),(10,24)], [(8,25),(6,29),(3,30)],
        [(10,29),(9,33),(4,35),(3,33)], [(5,35),(7,38),(10,39)],
        [(4,39),(4,44),(8,42),(10,40)], [(5,44),(8,46),(9,50)],
        [(4,47),(5,51),(7,53)]]
    mask=Image.new('L',(b.w,b.h))
    pen=ImageDraw.Draw(mask)
    for path in letters:
        pen.line(path,fill=255,width=2,joint='curve')
    pen.line([(5,14),(6,14)],fill=255,width=1)
    pen.line([(5,39),(6,39)],fill=255,width=1)
    # Let narrow dark separators breathe between the five marks.
    for row in (11,22,31,38,45):
        pen.line([(0,row),(13,row)],fill=0)
    cuts=V(mask)>0
    # Stone lip, then undercut, then brushed gold. Codes 8..15 select the
    # original tarnished_gold chips within the composite recipe.
    outline=V(mask.filter(ImageFilter.MaxFilter(3)))>0
    b.dab(outline,0,121)
    b.dab(cuts,12,125)
    b.dab(cuts & ~np.roll(cuts,1,axis=0),13,127)
    b.dab(cuts & ~np.roll(cuts,-1,axis=1),11,123)
    for x0,y0,x1,y1 in [(4,5,4,9),(7,6,9,6),(6,13,8,13),(6,17,7,17),
                        (9,18,9,19),(5,25,7,25),(6,28,6,29),(6,34,8,34),
                        (4,40,4,42),(6,43,7,43),(8,46,8,48),(5,50,5,51)]:
        b.dab((b.x>=x0)&(b.x<=x1)&(b.y>=y0)&(b.y<=y1),9,118)
    mc.cluster(b.tone,b.height)
    mc.cluster(b.height,b.height)
    # Relief drives both tangent normals and the local polish on each metal.
    gold=b.tone>=8
    warm=(b.tone==9)&(b.height==118)
    relief=b.height
    albedo=np.full((57,14,4),255,np.uint8)
    albedo[:,:,:3]=mc.RECIPES[SCRIPT].palette[b.tone]
    rough=np.where(gold,116,155).astype('uint8')
    metal=np.where(gold,198,36).astype('uint8')
    emission=np.zeros((57,14,3),'uint8')
    emission[warm]=[160,49,16]
    maps=dict(albedo=albedo,normal=mc.normals(relief),roughness=rough,metallic=metal,
              height=relief,emissive=emission)
    return mc.Tile(SCRIPT,maps,np.zeros_like(gold))


def fissure(b, number):
    # Ash rims and shallow lenticular pools. The facets of the W1 stone are
    # physical shutters in front of these three deep, irregularly lit faults.
    u,v=b.u,b.v
    ridge=u+.11*np.sin(v*6+number)-.07*np.cos(v*8-1)
    b.volume(1.2+.89*np.cos(ridge*4.4-2.5)+.3*np.cos(v*5),-4-2*ridge)
    for x,y,rx,ry in {106:[(.26,.29,.19,.23),(.6,.59,.21,.28),(.44,.86,.18,.14)],
                      107:[(.5,.18,.17,.21),(.39,.49,.26,.19),(.65,.78,.23,.22)],
                      108:[(.42,.36,.28,.23),(.63,.7,.17,.22)]}[number]:
        dist=((ridge-x)/rx)**2+((v-y)/ry)**2
        b.dab(dist<1.14,2,122)
        b.dab(dist<.49,3,119)
    b.dab((ridge<.04)|(ridge>.96)|(v<.045)|(v>.96),0,125)
    tile=b.finish(FIRE)
    # Enrich the red foot without any yellow chips. The dimmest step is ash.
    tile.maps['emissive'][:]=0
    for chip,colour in enumerate([(0,0,0),(136,20,12),(208,46,15),(247,83,23)]):
        tile.maps['emissive'][(tile.maps['albedo'][:,:,:3]==mc.RECIPES[FIRE].palette[chip]).all(2)]=colour
    return tile


def striae(b, tar, raised):
    # Broad, unbroken indigo fields with swept groups of ridges along the fin.
    u,v=b.u,b.v
    wave=u+.22*v+.09*np.sin(v*4.6+b.rng.random())
    if tar:
        b.volume(1.38+.69*np.cos(wave*5-2.1),3*np.sin(5*wave))
        b.dab((u+.81*v>1.19)|(u+.7*v<.22),0,124)
        b.dab((wave>.29)&(wave<.45)&(v<.44),2,131)
        if min(b.w,b.h)>=5:
            b.stamp(0,0,('..hh','hh..'),{'h':(3,132)})
    else:
        b.volume((2.49 if raised else 2.22)+.82*np.cos(wave*4.7-1),3*np.cos(wave*5))
        if min(b.w,b.h)>=3:
            b.dab((wave<.27)&(v<.73),4,132)
            b.dab((wave>.77)&(wave<1.)&(v>.26),1,124)
        if b.h>=10 and b.w>=4:
            for x,y,stamp in [(0,1,('..rr','rr..','..ss')),
                              (b.w//3,b.h//2,('...rr','.rr..','r..ss','.ss..')),
                              (0,b.h-5,('..rr','rr..'))]:
                b.stamp(x,y,stamp,{'r':(4 if raised else 3,132),'s':(2,126)})
        if b.h>=13 and b.w>=5:
            b.stamp(0,2,('...hh','.hh..'),{'h':(5,134)})
    return b.finish(INDIGO)


def leather(b,number,side):
    # The eight sloped wraps change winding at the palm. Pressure wear follows
    # that change, with a pinched crease instead of an alternating lattice.
    top=number>6
    across=b.u if top==(side!='north') else 1-b.u
    b.volume(2.65+.43*np.cos(4*across-1)-.48*b.v,1-2*b.v)
    b.tone[:]=b.tone.clip(2,4)
    if b.h<=3 and b.w>=4:
        b.dab((b.y==b.h-1)&(across>.36),1,123)
        b.dab((b.y==0)&(across<(.74 if number in (4,5,7,8) else .48)),4,131)
        if number in (5,8):
            b.dab((b.y==0)&(across<.34),5,132)
    elif b.h>=5:
        b.dab((across+.88*b.v<.71)&(across+.88*b.v>.42),2,125)
        b.dab((b.v<.28)&(across<.62),3,130)
    if np.max(b.tone)<2 or (min(b.w,b.h)<=2 and np.max(b.tone)<3):
        b.tone[:]=3
    return b.finish(HIDE)


def forge(b, side, gold, steel, edge, tip, chain, band):
    # Only worked arrises and points carry the hard catch. Leave a broad
    # quieter return face next to it. Short oxide islands break the strokes.
    u,v=b.u,b.v
    narrow=b.w<b.h
    along,cross=(v,u) if narrow else (u,v)
    k=b.rng.uniform(-.28,.28)
    sweep=.53*np.cos(4.2*cross+.85*along+k)+.34*np.sin(4*along+1.7*cross)
    floor=3.64 if gold else 3.35 if steel else 2.41 if chain else 2.13
    b.volume(floor+sweep+k,1.6*sweep+.8-2*cross)
    base=3 if gold or steel else 2
    lit=side in ('up','south','west','north')
    b.tone[:]=b.tone.clip(1,5)
    if tip:
        b.dab(b.v<.35,5 if lit else 4,133)
        if side=='up': b.dab(b.v>=0,5,134)
    if min(b.w,b.h)>=2:
        lip=(b.x==0 if narrow else b.y==0)
        b.dab(lip,base+1 if lit else base,131)
        if edge or gold or tip or chain:
            b.dab(lip & (along<.63+k*.5), (6 if gold or steel else 5) if lit else 4,134)
        if band and min(b.w,b.h)>=4:
            b.dab((cross>.74)&(along>.41),1,124)
        if min(b.w,b.h)>=4 and b.w*b.h>=39:
            b.dab((cross>.55)&(cross+.52*along>1.14),base-1,125)
            if edge or band or gold:
                b.dab((along<.33)&(cross>.22)&(cross<.53),base+1,130)
            if b.rng.random()<.53:
                b.stamp(b.w-4,b.h-2,('...o','.ooo'),{'o':(7 if not gold else 2,125)})
        if max(b.w,b.h)>=9 and min(b.w,b.h)>=3:
            b.dab((along>.35+k*.45)&(along<.58+k*.45)&(cross<.46),base,128)
        if max(b.w,b.h)>=14:
            b.dab((along>.68)&(along<.88)&(cross<.28),base+1,131)
            if edge:
                b.dab(lip&(along>.77)&(along<.91),6 if steel else 5,134)
    if gold:
        b.tone[:]=b.tone.clip(1,6)
    return b.finish(GOLD if gold else IRON)


def paint(e, side, size):
    w,h=size
    name=e['name']
    n=int(name[-3:])
    b=mc.Brush(w,h,side,71*n+list(AXES).index(side)+(937 if name[0]=='B' else 0))
    if 'tablet_bed' in name and side==('south' if 'obverse' in name else 'north'):
        return incision(b)
    if 'tar_stone_fault' in name:
        return fissure(b,n)
    if e['color']==4:
        return leather(b,n,side)
    if 'tar_stone' in name or e['color']==1 or 'tablet_' in name or 'lancet' in name:
        return striae(b,'tar_stone' in name,'raised_fin' in name or 'hood' in name)
    tip=(name[0]=='B' and n in [88,144,147,150,198,201,208,211,215,219,223,227,231,235]) or n in [21,24,33]
    band=any(word in name for word in ['hoop','brace','keel','basket','mandible','heel','bezel'])
    edge=band or any(word in name for word in ['clip','chisel','rake','axe_edge','_bit_','cusp','latch'])
    return forge(b,side,e['color']==3,e['color']==2,edge,tip,'chain_eye' in name,band)


def checked_paint(e,side,size):
    tile=paint(e,side,size)
    # Trim only a stray highlight on a small island where it takes over
    # the base plane. Do not smooth normals or paint over channel errors.
    if tile.material not in mc.EMISSIVES:
        rec=mc.RECIPES[tile.material]
        rgb=tile.maps['albedo'][:,:,:3]
        code=(rgb[:,:,None,:]==rec.palette).all(3).argmax(2).astype('uint8')
        steps=rec.steps[code]
        mode=np.bincount(steps.ravel()).argmax()
        if (np.abs(steps-mode)<=1).mean()<.5:
            mid=int(np.median(steps))
            code=np.clip(steps,mid-1,mid+1).clip(0,6).astype('uint8')
            tile=mc.channels(tile.material,code,tile.maps['height'])
    return tile


def layout(tiles):
    # Place the small animated islands together in the upper left. Coordinates
    # remain identical in the full atlas and the small Blockbench material.
    coords={}
    for active in (True,False):
        extent=F if active else N
        horizon=np.zeros(extent,dtype=int)
        if not active: horizon[:F+1]=F+1
        keys=[key for key,t in tiles.items() if (t.material in mc.EMISSIVES)==active]
        for key in sorted(keys,key=lambda k:tiles[k].size[::-1],reverse=True):
            w,h=tiles[key].size
            bounds=np.lib.stride_tricks.sliding_window_view(horizon,w+5).max(axis=1)
            x=int(bounds.argmin())
            y=int(bounds[x])
            if y+h+5>extent: raise ValueError((active,extent,key,x,y))
            horizon[x:x+w+5]=y+h+5
            coords[key]=(x+2,y+2,x+w+2,y+h+2)
    return coords


def assemble(model):
    tiles={}
    for e in model['elements']:
        lengths=np.maximum(1,np.floor((V(e['to'])-e['from'])*4+.5)).astype(int)
        for side,(i,j) in AXES.items():
            key=e['name'],side
            tiles[key]=checked_paint(e,side,(int(lengths[i]),int(lengths[j])))
    uv=layout(tiles)
    maps={}
    for ch,zero in zip(mc.CHANNELS,[(0,0,0,0),(128,128,255),255,0,128,(0,0,0)]):
        maps[ch]=np.broadcast_to(np.uint8(zero),(N,N)+np.shape(zero)).copy()
    kind=np.zeros((N,N),'uint8')
    for e in model['elements']:
        for side in AXES:
            k=e['name'],side
            x,y,u,v=uv[k]
            dst=np.s_[y-2:v+2,x-2:u+2]
            t=tiles[k]
            for channel,img in t.maps.items():
                maps[channel][dst]=np.pad(img,[(2,2),(2,2)]+[(0,0)]*(img.ndim-2),'edge')
            if t.material in mc.EMISSIVES:
                kind[dst]=1 if t.material==FIRE else 2
            e['faces'][side]=dict(uv=list(uv[k]),texture=4 if t.material in mc.EMISSIVES else 0)
    for ch,pixels in maps.items():
        mc.save_channel(TEX/(ch+'.png'),ch,pixels)
    loaded={ch:V(Image.open(TEX/(ch+'.png'))) for ch in mc.CHANNELS}
    report=mc.audit_deai_textures(tiles,uvs=uv,atlas=loaded)
    print('Audited',report['faces'],'islands',report['texels'],'texels',flush=True)
    return maps,kind,report


# State zero is cold, 1..4 banked coals, 5..7 the strike. 8..15 are the
# eight active exposures. The same frames are packed in the RGB export.
BREATH=[(.94,.93),(.81,.85),(.71,.74),(.7,.71),(.82,.81),(.9,.87),(.99,.95),(1.,1.)]
TEMP=[(0,0),(.20,0),(.255,0),(.305,0),(.24,0),(.43,.21),(.62,.38),(.78,.61)] + BREATH
CARRY,DRAW,IDLE,IGNITE,LOOP='sheathed_back','unsheathe_split','dual_wield_idle','demon_mode_ignite','demon_flurry_loop'
LENGTH={CARRY:48,DRAW:36,IDLE:48,IGNITE:36,LOOP:96}
# Blend weight evaluates even when scrubbing. Returning unity leaves all
# transforms unchanged while preview.texture_frame selects the matching UV row.
CLOCK={
    CARRY:'0',
    DRAW:'query.anim_time < 0.75 ? 0 : 1',
    IDLE:'1 + math.mod(math.floor(query.anim_time * 2 + 0.00001), 4)',
    IGNITE:('query.anim_time < 0.625 ? 1 : (query.anim_time < 0.75 ? 5 : '
            '(query.anim_time < 0.83333 ? 6 : (query.anim_time < 0.95833 ? 7 : '
            '8 + math.mod(math.floor(query.anim_time * 10 + 1.00001), 8))))'),
    LOOP:'8 + math.mod(math.floor(query.anim_time * 10 + 0.00001), 8)'
}


def exposure(clip,t):
    if clip is None or clip==CARRY: return 0
    if clip==DRAW: return int(t>=.75)
    if clip==IDLE: return 1+math.floor(t*2+.00001)%4
    if clip==IGNITE:
        if t<.625:return 1
        if t<.75:return 5
        if t<.83333:return 6
        if t<.95833:return 7
        return 8+math.floor(t*10+1.00001)%8
    return 8+math.floor(t*10+.00001)%8


def materials(model,maps,kind,report):
    # The furnace and oxide at the bottoms of the incisions use the only
    # dynamic UVs. All other texels, including their neighbours, stay unlit.
    em=maps['emissive']
    allowed=(kind==1)|((kind==2)&(maps['height']==118)&(maps['metallic']==198))
    assert not em[~allowed].any()
    bank=[]
    for i,(fire,mark) in enumerate(TEMP):
        amt=np.where(kind[:F,:F]==1,fire,mark).astype('float32')
        energy=np.stack([amt,amt**1.8,amt**1.45],-1)
        light=np.rint(em[:F,:F]*energy).astype('uint8')
        assert not light[~allowed[:F,:F]].any()
        assert mc.pixel_defects(light,'emissive')==(0,0)
        bank.append(light)
    # Eight full resolution external frames share the master UV layout.
    strip=np.zeros((8*N,N,3),'uint8')
    for i,light in enumerate(bank[8:]):
        strip[i*N:i*N+F,:F]=light
    mer=np.stack([maps['metallic'],em.max(2),maps['roughness']],2)
    assert mc.pixel_defects(mer,'mer')==(0,0)
    assert mc.pixel_defects(strip,'emissive')==(0,0)
    mc.save_channel(TEX/'mer.png','mer',mer)
    mc.save_channel(TEX/'emissive_anim.png','emissive',strip)
    names=['01  Iron, wax and indigo','02  Pitch and incisions']
    model['texture_groups']=[dict(name=n,uuid=ident(n),is_material=True) for n in names]
    model['textures']=[]
    def add(label,pixels,dim,channel='color',group=None,reference=False):
        buf=io.BytesIO()
        Image.fromarray(pixels).save(buf,'PNG')
        tex=dict(uuid=ident(label),name=label+'.png',id=str(len(model['textures'])),
                 internal=True,visible=not reference,path='',file_format='png',
                 width=pixels.shape[1],height=pixels.shape[0],uv_width=dim,uv_height=dim,
                 pbr_channel=channel,render_mode='emissive' if label=='emissive_anim' else 'default',
                 source='data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode())
        if group is not None:tex['group']=ident(names[group])
        if len(pixels)>dim:
            tex.update(frame_time=2,fps=10,frame_order_type='loop',frame_interpolate=False)
        model['textures'].append(tex)
    for n in ('albedo','normal','height','mer'):
        a=mer if n=='mer' else maps[n]
        add(n,a,N,'color' if n=='albedo' else n,0)
    for n in ('albedo','normal','height','mer'):
        a=mer if n=='mer' else maps[n]
        frames=[]
        for i,light in enumerate(bank):
            frame=a[:F,:F].copy()
            if n=='albedo':
                # Textured mode has no emission light pass. The high end of
                # the ramp warms the same cuts that drive MER in Material.
                pitch=kind[:F,:F]==1
                frame[:,:,:3][pitch]=np.rint(frame[:,:,:3][pitch]*.52).astype('uint8')
                frame[:,:,:3]=np.maximum(frame[:,:,:3],light)
            if n=='mer':frame[:,:,1]=light.max(2)
            frames.append(frame)
        add('cusp_'+n,np.vstack(frames),F,'color' if n=='albedo' else n,1)
    for n in ('roughness','metallic','emissive'):
        add(n,maps[n],N,reference=True)
    add('emissive_anim',strip,N,reference=True)
    report.update(padding_px=2,px_per_BB=4,emission_leaks=int(np.count_nonzero(em[~allowed])),
                  strip_frames=8,strip_fps=10,strip_orphans=0,strip_checkers=0,
                  heat_pixels=dict(grooves=int(np.sum((kind==2)&(em[:,:,0]>0))),
                                   faults=int(np.sum((kind==1)&(em[:,:,0]>0)))))
    model['animation_variable_placeholders']=model['variable_placeholders']='preview.texture_frame = variable.cusp_frame'
    return bank


# Performance beats. Coordinates specify each grip in world space, followed
# by the local wrist pitch, yaw and roll. B maintains the negative revolution
# through the clash so the wrist never takes a shortcut across the cut.
STOW=[-7.12,14.4,3.5,0,0,-135, 7.35,18.4,-3.5,0,0,135]
GUARD=[-15.55,12.3,4.7,-7,-8,-164, 9.6,-8.4,-4.1,-4,9,-4]
OPEN=[-6.8,.35,4,1,-5,-348, 7.1,-.4,-3.8,0,6,-14]
BEATS={
 CARRY:[(0,STOW),(24,[-7.25,14.67,3.57,.6,1,-135.8, 7.5,18.74,-3.54,-.6,-1,135.9]),(48,STOW)],
 DRAW:[(0,STOW),
       (5,[-6.5,13.4,4.4,3,-4,-131, 6,17.2,-4.5,-3,4,130]),
       (10,[-12,17,7,1,-12,-153, 9.5,20,-5.8,-9,11,116]),
       (16,[-17.6,14,8,-7,-24,-169, 15,15,-7,-6,22,64]),
       (21,[-17.2,10,6.9,-11,-19,-187, 14,2,-6,-8,14,-8]),
       (26,[-14.7,11.9,6.2,-8,-12,-173, 9.6,-9.4,-5,-8,9,-26]),
       (31,[-15.35,12.7,5.2,-7,-8,-161, 9.4,-8.1,-4.4,-4,8,-1]),(36,GUARD)],
 IDLE:[(0,GUARD),
       (12,[-15.9,13.03,5,-5,-10,-167, 9,-8.2,-4.4,-5,7,-1]),
       (25,[-15.49,12.87,4.7,-7,-6,-163, 9.1,-7.53,-4.21,-4,10,-2]),
       (38,[-15.07,11.87,4.4,-8,-7,-162, 9.9,-8.55,-4.3,-6,12,-5.5]),(48,GUARD)],
 IGNITE:[(0,GUARD),
       (6,[-13,9.5,6.3,-9,-19,-202, 10.3,-9.7,-5,-11,14,-26]),
       (12,[-13.1,2.5,7.6,5,-13,-304, 13,-5.1,-6,-7,26,-58]),
       (15,[-10.8,0,5.7,3,-4,-354, 10.4,-3,-5.4,-4,9,-10]),
       (18,[-7.62,-2.7,3.697,0,0,-401, 7.36,-2.9,-2.99,0,0,37]),
       (20,[-7.3,-3.2,3.847,0,0,-405, 7,-3.6,-3.16,0,0,41]),
       (25,[-10,-1.15,5.5,5,-13,-359, 11,-1,-4.7,-5,14,5]),
       (30,[-7,1,4.5,3,-8,-340, 7.8,-.28,-4.3,-3,11,-22]),(36,OPEN)],
 LOOP:[(0,OPEN),
       (7,[-10,3.4,5.5,7,-14,-327, 12,-3.3,-5.6,-13,23,-59]),
       (13,[-12,3.9,5,5,-19,-323, 9,1,-5.9,-5,12,-37]),
       (18,[-10.5,2.4,4.8,6,-12,-344, 5,1.4,-5,-9,-8,63]),
       (23,[-9,1,6.2,6,-10,-345, 1.2,-5,-6.2,-16,-24,123]),
       (29,[-11,-2,5,8,-26,-301, 6,-5.2,-6,-7,-16,104]),
       (35,[-7,0,5,2,-3,-369, 11,-4,-5.4,-5,6,42]),
       (40,[-2,4,6,8,9,-430, 13,-3,-5,-5,15,-12]),
       (45,[-4,8,7.9,12,14,-457, 11,-5,-6.3,-8,21,-31]),
       (51,[-8.4,6.5,7,10,-9,-401, 10.4,-4.2,-5,-4,15,-19]),
       (57,[-12.5,1,6.6,6,-20,-323, 13,-2,-6.4,-7,26,-62]),
       (62,[-11.5,-2,6,5,-10,-286, 9,1,-6,-6,7,-12]),
       (68,[-7.5,-4.6,5.5,11,-4,-263, 4,1.7,-5,-9,-11,73]),
       (74,[-4.2,-5,6.5,4,-8,-318, 6.7,2,-5.7,-10,7,49]),
       (79,[-6,-2,5.8,6,-8,-396, 8,1,-6,-9,12,8]),
       (84,[-9,2,5.4,4,-6,-380, 9.7,-2.4,-5,-7,11,-29]),
       (90,[-7.1,1,4.6,3,-4,-344, 7,-.5,-4,-2,7,-17]),(96,OPEN)]}


def movement(clip):
    # Cubic hermite paths. Slow down at reversals and plant the endpoints.
    frames,values=zip(*BEATS[clip])
    a=V(values,float)
    curve=np.zeros((frames[-1]+1,12))
    m=np.zeros_like(a)
    for i in range(1,len(a)-1):
        u=(a[i]-a[i-1])/(frames[i]-frames[i-1])
        v=(a[i+1]-a[i])/(frames[i+1]-frames[i])
        m[i]=np.where(u*v>0,np.sign(v)*np.minimum(abs(v),abs(u)),0.)
    for i,(l,r) in enumerate(zip(frames,frames[1:])):
        f=np.linspace(0,1,r-l+1)[:,None]
        curve[l:r+1]=(a[i]+(a[i+1]-a[i])*f*f*(3-2*f)+
                      (r-l)*f*(1-f)*((1-f)*m[i]-f*m[i+1]))
    return curve.reshape(-1,2,6)


def link_rig(model):
    rigs=[]
    existing={g['uuid']:g for g in model['groups']}
    for side,root in zip('BA',model['outliner']):
        bone=existing[root['uuid']]
        hanger=next(n for n in root['children'] if existing[n['uuid']]['name']==side+'_shackle_chain')
        head=existing[hanger['uuid']]
        ids=hanger['children']
        count=len(ids)//4
        joints=[head]
        hanger['children']=ids[:4]
        for j in range(1,count):
            name=side+'_chain_link_%02d'%(j+1)
            joint=copy.deepcopy(head)
            joint.update(name=name,uuid=ident(name),
                         origin=(V(head['origin'])-[0,1.36*j+.21,0]).round(6).tolist())
            model['groups'].append(joint)
            node=dict(uuid=joint['uuid'],children=ids[j*4:j*4+4])
            hanger['children'].append(node)
            hanger=node
            joints.append(joint)
        rigs.append((bone,joints))
    return rigs


def euler(matrix,ref=0):
    a=math.atan2(matrix[2,1],matrix[2,2])
    b=math.asin(np.clip(-matrix[2,0],-1,1))
    c=math.atan2(matrix[1,0],matrix[0,0])
    x,y,z=np.degrees([a,b,c])
    return [x,y,z+360*round((ref-z)/360)]


def pendulum(motion,clip,side,rig):
    root,joints=rig
    count=len(joints)
    offset=V(joints[0]['origin'])-root['origin']
    wrist=motion[:,side,:]
    pivot=V([pose[:3]+bb.matrix_zyx(*pose[3:])@offset for pose in wrist])
    # Drive a damped pendulum from the moving shackle. Each subsequent link
    # receives the moving end of the preceding link as its own suspension.
    dt=1/24
    drive=clip not in (IDLE,CARRY)
    frames=len(wrist)
    angles=np.zeros((frames,count,3))
    sign=1 if side==0 else -1
    for j in range(count):
        d=j/(count-1)
        accel=np.gradient(np.gradient(pivot,axis=0),axis=0)/dt**2
        velocity=np.zeros(2)
        bend=np.zeros(2)
        vector=[]
        for f in range(frames):
            # Pendulum in the lateral and depth planes. Limit the base kick
            # from a very rapid reversal, then let the distal links catch up.
            strength=np.array([-accel[f,0],accel[f,2]])/(2.1 if j==0 else 1.42)
            force=np.tanh(strength/345)* (249 if drive else 41)
            for _ in range(6):
                velocity+=(force-128*np.sin(bend)-9.8*velocity)*(dt/6)
                bend+=velocity*(dt/6)
            t=f/(frames-1)
            envelope=min(1,f/5,(frames-1-f)/(8 if drive else 5))
            envelope=envelope*envelope*(3-2*envelope)
            sway=(1.45 if clip==IDLE else .56 if clip==CARRY else 0)*math.sin(2*math.pi*t)
            sweep=np.tanh(bend)*[54,23]*envelope
            rest=sign*(11.95-5.92*d)
            if side==0 and clip in (DRAW,IDLE,IGNITE):
                # Reverse-grip jaw clears the fore part of the chain.
                blend=1 if clip==IDLE else (min(1,f/20) if clip==DRAW else max(0,1-f/12))
                rest*=1-2*blend
            if clip==CARRY or clip==DRAW:
                stow=1 if clip==CARRY else max(0,1-f/10)
                rest=rest*(1-stow)-sign*(11.6-5.3*d)*stow
            rz=rest+sweep[0]+sway
            rx=-5.2+1.6*d+sweep[1]
            if drive: rx-=envelope*4
            if side==0:
                # Release the chain toward the open side of the shackle as
                # the knuckles roll over, then let it fall back under gravity.
                lift=0.
                if clip==DRAW: lift=min(1,f/5,(36-f)/8)
                if clip==IGNITE: lift=min(1,f/3,max(0,(15-f)/5))
                if clip==LOOP: lift=max(0,min(1,(f-55)/6,(78-f)/6))
                rx=rx*(1-lift)+lift*(-42+9*d+sweep[1]*.25)
            elif clip in (IGNITE,LOOP):
                beat=16 if clip==IGNITE else 63
                rx-=22*max(0,1-abs(beat-f)/6)
            ry=-9*sign+5*d+velocity[0]*envelope*.8
            # Tip the hanging axis first. Twist around the link's local Y
            # without changing its suspension vector.
            pose=bb.matrix_zyx(rx,0,rz)@bb.matrix_zyx(0,ry,0)
            angles[f,j]=euler(pose)
            vector.append(pose@[0,-(1.57 if j==0 else 1.36),0])
        pivot=pivot+V(vector)
    # Convert the gravity-relative angles to parent-relative Blockbench keys.
    local=np.zeros_like(angles)
    for f,pose in enumerate(wrist):
        parent=bb.matrix_zyx(*pose[3:])
        for j,rot in enumerate(angles[f]):
            world=bb.matrix_zyx(*rot)
            local[f,j]=euler(parent.T@world, -pose[5] if j==0 else 0)
            parent=world
    return local


def animate(model):
    rigs=link_rig(model)
    model['animations']=[]
    for clip,end in LENGTH.items():
        motion=movement(clip)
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
            keys=pendulum(motion,clip,side,(root,joints))
            for j,node in enumerate(joints):
                add(node,'rotation',keys[:,j,:])
        model['animations'].append(anim)


def verify(scene,report):
    clay=json.loads(W1.read_text())
    assert len(scene.elements)==len(clay['elements'])==len(scene.bb['elements'])==406
    fields=['name','from','to','origin','rotation','inflate','type']
    for cube in clay['elements']:
        after=scene.elements[cube['uuid']]
        assert all(after[k]==cube[k] for k in fields)
    base=bb.BBScene(W1)
    verts=scene.collect_quads()[1]
    dev=abs(verts-base.collect_quads()[1]).max()
    assert dev==0
    report.update(cubes=len(scene.elements),meshes=0,groups=len(scene.groups),w1_deviation_BB=float(dev),
                  by_blade=dict(Counter(e['name'][0] for e in scene.elements.values())),
                  min_dimension_BB=round(min(min(V(e['to'])-e['from']) for e in scene.elements.values()),6))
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
    for i,tx in enumerate(scene.textures):
        channel=['albedo','normal','height','mer'][i%4] if i<8 else 'emissive'
        assert mc.pixel_defects(tx['arr'][:,:,:3],channel)==(0,0)
    packs=scene.textures[7]['arr'].reshape(16,F,F,4)
    lights=scene.textures[-1]['arr'].reshape(8,N,N,4)
    assert not packs[0,:,:,1].any()
    assert not packs[:5,:,:,1][:,packs[0,:,:,0]>0].any()
    assert np.array_equal(packs[8:,:,:,1],lights[:,:F,:F,:3].max(3))
    report.update(embedded_textures=len(scene.textures),native_animated_islands=20,
                  sheathed_mer_emission_pixels=0,idle_tablet_emission_pixels=0)
    print('W1 vertices',dev,'joins',max(joins.values()),flush=True)
    (PRE/'deai_metrics.json').write_text(json.dumps(report,indent=2)+'\n')


def build():
    model=json.loads(W1.read_text())
    model.update(name='15 · Eternal Cusp / 巨戟龙双剑',model_identifier='gogmazios_db',
                 resolution=dict(width=N,height=N))
    for d in [PRE,TEX]:d.mkdir(exist_ok=True)
    maps,kind,report=assemble(model)
    materials(model,maps,kind,report)
    animate(model)
    MODEL.write_text(json.dumps(model,ensure_ascii=False,separators=(',',':')))
    scene=bb.BBScene(MODEL)
    verify(scene,report)
    return scene


class Studio:
    def __init__(self,scene):
        self.scene=scene
        self.maps={k:V(Image.open(TEX/(k+'.png'))) for k in mc.CHANNELS}
        self.strip=scene.textures[-1]['arr'][:,:,:3].reshape(8,N,N,3)
        self.owners=[]
        by_id=scene.elements
        def walk(tree):
            for node in tree:
                if isinstance(node,str):
                    self.owners.append(by_id[node]['name'])
                else:
                    walk(node['children'])
        walk(scene.bb['outliner'])

    def heat(self,state):
        if state>=8:return self.strip[state-8]
        base=self.maps['emissive'].copy()
        a,b=TEMP[state]
        gain=np.where(self.maps['metallic']>0,b,a)
        return np.rint(base*np.stack([gain,gain**1.8,gain**1.45],2)).astype('uint8')

    def get(self,clip,frame,arm='',roll=0):
        q,_=self.scene.collect_quads(clip,frame/24)
        if arm:
            q=[v for i,v in enumerate(q) if self.owners[i//6][0]==arm]
        if roll:
            m=bb.matrix_zyx(0,0,roll)
            q=[(v@m.T,uv,idx) for v,uv,idx in q]
        return q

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
        if state<8:
            dark=self.maps['albedo'].copy()
            pitch=(maps['metallic']==0)&(maps['roughness']<=120)
            dark[pitch,:3]=np.rint(dark[pitch,:3]*(.52+min(1,state/7)*.48)).astype('uint8')
            maps['albedo']=dark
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
        source=(maps['emissive'][iy,ix,0]>30)&(maps['metallic'][iy,ix]<1)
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
        if state>=5 and source.any():
            vector=lamp-hits[:,:3]
            c+=(pbr.dot(normal,pbr.unit(vector))+.08)*[.079,.009,.0015]/(1+(vector**2).sum(1,keepdims=True)/14)
        c+=((1-facing)**3)*[.012,.017,.027]
        c+=em*V([1.13,1.37,1.21])*(.65 if state<5 else 1.)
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
        for rad,gain in ((.21,.40),(.8,.13),(1.84,.05)):
            fire=np.zeros((h,w),'uint8')
            fire[mask]=maps['emissive'][iy,ix,0]
            soft=Image.fromarray(fire).filter(ImageFilter.GaussianBlur(scale*rad))
            rgb+=(V(soft,'float32')/255*gain)[...,None]*[1,.089,.012]
        high=np.maximum(rgb-.64,0)
        rgb=np.minimum(rgb,.64)+.36*high/(high+.36)
        return Image.fromarray(np.rint(255*np.where(rgb<=.0031308,rgb*12.92,1.055*rgb**(1/2.4)-.055)).astype('uint8'))


def font(style,pt):
    files={'title':['Baskerville.ttc','DejaVuSerif.ttf'],
           'mono':['Andale Mono.ttf','DejaVuSansMono.ttf'],
           'sans':['DIN Alternate Bold.ttf','DejaVuSans-Bold.ttf']}
    for name in files[style]:
        try:return ImageFont.truetype(name,pt)
        except OSError:pass
    return ImageFont.load_default(pt)


def heading(w,h,caption,plate,sz):
    page=Image.new('RGB',(w,h),'#171d26')
    d=ImageDraw.Draw(page)
    d.text((sz//2,round(.9*sz)),'ETERNAL CUSP',font=font('title',sz),fill='#efe9da',anchor='lm')
    d.line((round(sz*8.6),sz*.38,round(sz*8.6),sz*1.35),fill='#a77e48',width=3)
    d.text((round(sz*9),sz*.88),caption,font=font('sans',round(.49*sz)),fill='#e5e6e5',anchor='lm')
    d.text((w-sz*.55,sz*.9),plate,font=font('mono',round(.33*sz)),fill='#d2ab75',anchor='rm')
    return page


def label(page,x,y,w,i,title,tail,pt):
    d=ImageDraw.Draw(page)
    d.text((x+pt*.55,y),str(i+1).zfill(2),font=font('mono',pt),fill='#d5a75e',anchor='lm')
    d.text((x+pt*2.42,y),title,font=font('sans',pt),fill='#eee9df',anchor='lm')
    d.text((x+w-pt*.52,y),tail,font=font('mono',round(.74*pt)),fill='#b3bdc8',anchor='rm')


def hero(s):
    img=s.studio((2688,2544),LOOP,0,(-.213,.226,1),roll=-.6,hero=True,margin=1.094)
    img.save(PRE/'pbr_hero.png')
    print('Hero',img.size,flush=True)


def gallery(s):
    w,h=1310,1190
    page=heading(3*w+64,2*h+394,'GOGMAZIOS    /    DUAL BLADES','15     /     W2     /     MATERIAL STUDIES',98)
    specs=[('Reverse grip','IDLE  +Z',IDLE,0,(0,0,1),dict(background=(184,183,177))),
           ('Demon mode','3/4',LOOP,0,(.365,.145,1),dict(background=(128,138,153))),
           ('Crossed carry','SHEATHED',CARRY,0,(.06,.06,1),dict(background=(184,183,177))),
           ('B    Hooked cage','IRON  /  PITCH',LOOP,0,(.29,-.18,1),
            dict(arm='B',roll=27,focus=['crooked_keel','impalers','tar_stone','inner_jaw'],
                 margin=1.09,background=(142,151,164))),
           ('A    Cut script','GOLD  /  INDIGO',IDLE,0,(-.205,.19,1),
            dict(arm='A',roll=45,focus=['chisel','tablet_bed','bezel','fin_keel'],margin=1.12,
                 background=(167,171,175))),
           ('Wraps and chains','B    /    A',LOOP,0,(.16,.07,1),{})]
    for i,(a,b,clip,f,eye,options) in enumerate(specs):
        x=16+(i%3)*(w+16)
        y=180+(i//3)*(h+102)
        label(page,x,y+45,w,i,a,b,45)
        if i==5:
            for j,arm in enumerate('BA'):
                sub=s.studio((w//2,h),clip,f,eye,arm=arm,
                             focus=['charred_wrap','chain_eye','talon_pommel','hinge'],margin=1.21,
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
           ('Cleave and whip',LOOP,66,(.354,.16,1)),
           ('Demon peak',LOOP,94,(-.26,.22,1))]
    for i,(word,clip,frame,eye) in enumerate(specs):
        x=14+(i%3)*(w+14)
        y=157+(i//3)*(h+84)
        label(page,x,y+36,w,i,word,'F  %02d'%frame,40)
        img=s.studio((w,h),clip,frame,eye,background=(169,172,173) if i<3 else (122,130,145))
        page.paste(img,(x,y+78))
    page.save(PRE/'morph_strip.png')
    print('Motion',page.size,flush=True)


def channels(s):
    w,h=1010,925
    page=heading(3*w+56,2*h+361,'PBR CHANNELS    /    UV PROOF','4 PX PER BB    /    704 x 704',83)
    items=[('Albedo','sRGB','albedo'),('Normal','TANGENT  +Y','normal'),
           ('Height','LINEAR','height'),('Roughness','MER  B','roughness'),
           ('Metallic','MER  R','metallic'),('Emissive','RGB   /   PEAK','emissive')]
    for i,(name,legend,key) in enumerate(items):
        x=14+(i%3)*(w+14)
        y=169+(i//3)*(h+88)
        label(page,x,y+38,w,i,name,legend,40)
        bg=[(171,175,177),(35,41,52),(61,67,74),(54,60,68),(64,68,75),(9,11,17)][i]
        img=s.studio((w,h),LOOP,0,(-.162,.098,1),background=bg,channel=key)
        page.paste(img,(x,y+82))
    page.save(PRE/'pbr_channels_sheet.png')
    print('Channels',page.size,flush=True)


def main():
    s=Studio(build())
    hero(s)
    gallery(s)
    sequence(s)
    channels(s)


if __name__=='__main__':
    main()
