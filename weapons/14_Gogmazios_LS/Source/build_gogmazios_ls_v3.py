#!/usr/bin/env python3
"""Headsman's Hamus. Build W2 from the approved, immutable W1 .bbmodel.
Run /usr/bin/python3 -B Source/build_gogmazios_ls_v3.py. Needs numpy, Pillow.
"""
import base64
from collections import Counter
import io
import json
import math
from pathlib import Path
import re
import sys
import uuid

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0,str(ROOT / '_inputs'))
import deai_mc_tex as tex
import preview_bbmodel_fast as fast
import preview_pbr as pbr

SOURCE = ROOT/'Model/Gogmazios_LS_W1.bbmodel'
OUT = ROOT/'Model/Gogmazios_LS.bbmodel'
P, T = ROOT/'Preview', ROOT/'Textures'
N, F = 1024, 128
FPS = 24
BACK, DRAW, IDLE, CUT, RED = ('sheathed_back', 'unsheathe_draw', 'drawn_idle',
                             'spirit_reckoning_cleave', 'spirit_red_loop')
IRON, INK, STEEL, GOLD, HIDE, COAL = ('oiled_iron','abyss_indigo','cold_dark_steel',
                                     'tarnished_gold','charred_leather','furnace_ember')
# Additional metal ramp, kept between quenched iron and a gunmetal arris.
tex.RECIPES[STEEL] = tex.Recipe('1b202a 29313c 364252 4b5867 616f7c 778b94 96a6ab',
                                 (79,127),(197,233),55)
# The ordinary brass preset is bright yellow. Instead define the materials
# used by the two-colour tiles explicitly. Their oxide and polish are sampled
# from the constituent recipes, including in the incised grooves.
MIX = {INK:'engraved_lacquer',STEEL:'damascene_edge'}
for substrate, alloy in MIX.items():
    r, g = tex.RECIPES[substrate], tex.RECIPES[GOLD]
    tex.RECIPES[alloy] = tex.Recipe(r.colors+' '+' '.join(g.colors.split()[:5]),
        (min(r.roughness[0],g.roughness[0]),max(r.roughness[1],g.roughness[1])),
        (min(r.metallic[0],g.metallic[0]),max(r.metallic[1],g.metallic[1])),
        r.limit, r.extra_steps+(1,2,2,3,4))

def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL,'Hamus/W2/'+key))

def store(path,data):
    # Atomic replacement also protects hard-linked historical art.
    tmp = path.with_name('.'+path.name)
    tmp.write_bytes(data)
    tmp.replace(path)

def save(path,img,ch=None):
    tmp = path.with_name('.'+path.name)
    if ch:
        tex.save_channel(tmp,ch,img)
    else:
        img.save(tmp)
    tmp.replace(path)

def parse(e):
    g,n,part = re.split(r'_(\d\d)_', e['name'])
    return g,int(n),part

def line(b,path,index,z,width=1):
    # The paths describe ribbons of pixel clusters. A little overlap at
    # the corners lets an incised line turn without diagonal pinholes.
    im = Image.new('1',(b.w,b.h))
    ImageDraw.Draw(im).line(path,fill=1,width=width,joint='curve')
    b.dab(np.asarray(im),index,z)

def patch(b,path,index,z):
    im = Image.new('1',(b.w,b.h))
    ImageDraw.Draw(im).polygon(path,fill=1)
    b.dab(np.asarray(im),index,z)

def shift(path,x,y):
    return [(i+x,j+y) for i,j in path]

def signs(b,paths,base,light):
    # Cut an asymmetric dark trough before bedding in the metal thread.
    for i,path in enumerate(paths):
        line(b,path,0,122,3)
        line(b,shift(path,-1,1),1,124,1)
        line(b,path,base+(2 if i in (0,3,6) else 1),125)
        x,y=path[0]
        if i in (0,2,3,6):
            line(b,[(x,y),(x+1,y)],base+light,130)

# There is no legible alphabet in the captures. Three individually drawn
# inscriptions occupy the open pockets beside the chain and the central keel.
SEAL = [
 [(18,24),(20,24),(22,22),(25,22),(25,24),(23,25),(21,25)],
 [(22,21),(22,19),(24,18),(27,18),(28,16)],
 [(27,24),(29,23),(30,20),(30,18)],
 [(16,4),(18,3),(20,3),(22,5),(20,7),(18,7)],
 [(23,3),(24,6),(26,7)]]
LITANY = [
 [(17,12),(20,12),(21,10),(24,10),(24,13),(22,13)],
 [(26,11),(28,11),(30,13),(31,13)],
 [(31,11),(34,11),(36,13),(38,13),(39,11)],
 [(40,13),(42,12),(43,10),(45,10)],
 [(28,4),(30,2),(33,2),(34,4),(32,5)],
 [(36,3),(39,3),(40,5),(42,5)]]
FRACTURE = [
 [(0,13),(3,13),(5,11),(9,11),(11,8),(13,7),(16,7),(18,5)],
 [(7,11),(9,14),(12,14),(14,16)],
 [(13,7),(12,4),(14,2),(17,2)],
 [(16,12),(19,12),(21,10),(22,8),(25,8)]]

def lampblack(b,group,num,part,side):
    x,y,u,v,w,h=b.x,b.y,b.u,b.v,b.w,b.h
    wheel=group in ('execution_wheel','hand_wheel')
    lit=side in ('up','west','north','south')
    face=side in ('south','north')
    b.tone[:]=2 if lit else 1
    if part in ('inner_lip','recess','tang','outer_rail','point'):
        b.tone[:]=1
    if min(w,h)<2:
        if max(w,h)>6:
            b.dab((u+v>.99)&(u+v<1.32),3,130)
        return
    # Uneven lap scars on the plane, bevels reserved for edges in use.
    slant=u+.39*v
    b.dab((v>.64)&(slant>.62),1 if lit else 0,125)
    if min(w,h)>=5:
        b.dab((slant>.24)&(slant<.48)&(v<.76),3 if lit else 2,130)
        b.dab((u>.62)&(u+.61*v>1.32),0,124)
        if w>=11:
            line(b,[(w-2,h-2),(w-5,h-2),(w-7,h-3),(w-8,h-3)],7,126)
    if not lit:
        return
    bevel = part in ('spike_tip','spike_edge','spike_head','felloe','boss','square_pin',
                     'outer_rail','cincture','inner_lip','bearing','quillon','iron_frog',
                     'black_spine','back_facet','socket','spoke_base','beak_back','spur')
    if group.startswith('chains'):
        b.dab((y==0)&(u<.84),3,131)
        if part in ('staple_key','cross_link'):
            b.dab((v<.56)&(u>.31),4,132)
        elif w>=5:
            b.dab((y==0)&(u>.17)&(u<.56),4,132)
        return
    if wheel and not bevel:
        if part=='spoke':
            b.dab((u>.66)&(v<.37),3,129)
        return
    if bevel or min(w,h)>=5:
        # On the wheel the exposed lip is local -Y. The other side faces
        # the inside of the hoop, where the forge scale stays almost black.
        edge=(y==h-1) if part=='felloe' else (y==0)
        b.dab(edge & (u<.86),3,130)
        if w>4:
            pivot=b.rng.choice([.13,.34,.61])
            b.dab(edge & (u>pivot)&(u<pivot+.29),4 if wheel else 5,133)
        if part in ('spike_edge','spike_tip','square_pin'):
            b.dab((x==w-1)&(v<.53),4,133)
    if group=='spear_butt' and part in ('diamond','arris','lance'):
        b.dab((y==0)&(u>.26)&(u<.89),4,131)
    if group=='axle' and part in ('seat','octagon') and face:
        for i,j in ((3,3),(w-6,3),(3,h-6),(w-6,h-6)):
            line(b,[(i,j),(i+2,j),(i+2,j+2)],0,122)
            line(b,[(i,j+1),(i+1,j+1)],4,131)

def enamel(b,group,num,part,side):
    x,y,u,v,w,h=b.x,b.y,b.u,b.v,b.w,b.h
    lit=side in ('north','south','up')
    b.tone[:]=2 if lit else 1
    if min(w,h)<3:
        if max(w,h)>6: b.dab(u+v>1.2,1,126)
        return
    b.dab((v>.68)&(u+.5*v>.66),1 if lit else 0,125)
    if not lit:
        b.dab((u<.51)&(v<.37),2,129)
        return
    if group=='central_horn':
        b.dab((v<.48)&(v+.37*u>.29),3,130)
        b.dab((u<.18)&(v>.31),1,125)
        b.dab((v>.40)&(v<.65)&(u>.51),2,129)
        if w>=9:
            line(b,[(2,1),(5,1),(7,0)],4,133)
            line(b,[(3,h-1),(3,h-3),(5,h-5)],1,124)
            line(b,[(4,h-1),(4,h-3),(6,h-5)],3,130)
        return
    if min(w,h)>=5:
        patch(b,[(0,h//2),(w//3,h//2-1),(w//2,h//4),(w-1,0),(w//3,0),(0,h//4)],3,130)
    if part in ('lapped_shell','indigo_web') and min(w,h)>=7:
        # Swept wing plates and two nested, branching oil folds. Each set
        # of strokes follows the bend toward the point.
        def cut(path,c,z,width):
            line(b,[(int(round(a*(w-1))),int(round(d*(h-1)))) for a,d in path],c,z,width)
        cut([(-.08,.27),(.16,.3),(.36,.58),(.64,.73),(1.1,.72)],1,125,3)
        cut([(-.08,.20),(.19,.24),(.39,.51),(.69,.64)],3,131,2)
        cut([(.39,0),(.44,.20),(.64,.43),(.93,.55),(1.03,.55)],1,124,2)
        cut([(.44,.03),(.49,.18),(.63,.33),(.83,.42)],3,129,2)
        if w>14:
            cut([(.04,.68),(.19,.67),(.46,.85),(.76,1.01)],1,125,2)
            cut([(.31,.78),(.42,.85),(.54,.88)],0,123,1)
            cut([(.44,.23),(.53,.35),(.68,.41)],4,132,1)
        if part=='lapped_shell':
            cut([(.0,.09),(.36,.12),(.7,.22),(.98,.22)],1,126,2)
            cut([(.02,.91),(.37,.90),(.65,.84),(.98,.85)],0,123,2)
    elif min(w,h)>=6:
        b.dab((y==1)&(u<.62),3,130)
        b.dab((x<2)&(v>.61),1,124)
        if w>=12:
            line(b,[(2,1),(6,1),(8,2),(10,2)],4,132)
            line(b,[(5,h-2),(8,h-2),(10,h-3)],1,125)
    if side not in ('south','north'):return
    start=len(tex.RECIPES[INK].palette)
    if part=='upper_plate':
        signs(b,SEAL,start,3)
    elif part=='long_cheek':
        signs(b,LITANY,start,3)
    elif part=='indigo_web' and num==8:
        signs(b,FRACTURE,start,3)
    elif part=='indigo_web' and num==13:
        signs(b,[[(0,8),(3,8),(5,6),(7,6)],[(3,8),(4,11),(8,12)]],start,3)
    elif part=='indigo_web' and num in (18,23,28,33):
        # Thin asymmetric quench lines behind the raised tips. The large
        # centre flame folds back towards the heel.
        for shape in {
          18:[[(10,20),(9,15),(7,13),(7,10),(8,13),(11,14),(13,18),(14,20)],
              [(18,20),(16,15),(18,16),(21,20)]],
          23:[[(0,17),(3,12),(5,9),(4,6),(7,8),(9,14),(11,14),(10,9),(14,5),
               (13,2),(17,5),(16,10),(19,12),(20,8),(22,11),(24,17)]],
          28:[[(0,17),(0,10),(3,12),(5,15),(6,13),(5,10),(8,11),(10,16)],
              [(12,16),(12,13),(15,11),(14,7),(17,9),(16,12),(20,17)]],
          33:[[(4,14),(6,10),(5,8),(9,10),(11,14)]]}[num]:
            patch(b,shape,start+2,128)
            line(b,shape,start,123)
            line(b,shift(shape,0,1),start+3,131)

def grind(b,num,side):
    x,y,u,v,w,h=b.x,b.y,b.u,b.v,b.w,b.h
    b.tone[:]=3 if side in ('north','south','down') else 2
    if w<3 or h<2: return
    # Cold laminated cutting line and asymmetric nicks ground into the flat.
    b.dab(v<.36,1,125)
    b.dab((v>=.36)&(v<.58),2,127)
    b.dab((u+.3*v<.44)&(v>.55),4,131)
    b.dab(y==h-1,4,132)
    if w>=7:
        b.dab((y==h-1)&(u>.27)&(u<.69),5,134)
    if h>=5 and w>=11:
        line(b,[(w-3,h-2),(w-7,h-2),(w-9,h-3)],2,126)
        line(b,[(2,h-4),(5,h-4),(7,h-3)],4,131)
    if side not in ('south','north') or num not in (12,17,22,27,32,37):return
    # Hand-shaped gilt returning over the lower lip of the relief. Cold
    # facets reappear between the different lengths of fired metal.
    antique=len(tex.RECIPES[STEEL].palette)
    if num in (17,22,27,32):
        # The ribbon grows out of the cutting lip under the high flame.
        # Leave cold silver at the heel and re-expose it before the point.
        if num==17:
            pool=(v>.25)&(u>.45-v*.4)
        elif num==32:
            pool=(v>.23)&(u<.4+v*.47)
        else:
            pool=v>.24
        b.dab(pool,antique+3,130)
        b.dab(pool & (y==h-1),antique+4,134)
        b.dab(pool & (v<.48),antique+1,124)
    for path in {
        12:[[(1,4),(6,4),(9,6),(13,6)],[(15,4),(18,4),(21,6)]],
        17:[[(1,5),(4,5),(7,7),(10,7)],[(11,5),(15,7),(21,7)]],
        22:[[(0,5),(4,7),(11,7),(16,5),(23,6)]],
        27:[[(0,6),(5,6),(8,4),(12,4),(16,6),(21,6)]],
        32:[[(0,5),(4,5),(7,3),(10,3)],[(10,3),(14,5),(18,5)]],
        37:[[(1,3),(4,3),(7,2),(10,2)]]}[num]:
        line(b,shift(path,0,-1),antique+1,124,3)
        line(b,shift(path,0,-1),antique+2,128,2)
        line(b,path,antique+3,130)
        line(b,path[:2],antique+4,132)

def leaf(b,group,num,part,side):
    x,y,u,v,w,h=b.x,b.y,b.u,b.v,b.w,b.h
    face=side in ('north','south')
    b.tone[:]=3 if face else 2
    if group=='cinder_relief' and face:
        b.tone[:]=4
        if min(w,h)>1:
            b.dab((y==h-1)&(u<.76),2,124)
            b.dab((u<.27)&(y<h-1),3,128)
            b.dab((v<.37)&(u>.26)&(u<.74),5,134)
        else:
            b.dab(u<.35,2,126)
        if h>=4:
            b.dab((y==h-1)&(u<.46),1,122)
            line(b,[(0,h-2),(w//3,h-2),(w//2,h-3)],2,126)
            line(b,[(w//2,h-2),(w-2,h-2)],4,130)
    elif face:
        b.dab((u+.3*v<.38),4,132)
        if min(w,h)>=4:
            b.dab((y==h-1)|(x==0),1,125)
            b.dab((y==0)&(u>.2)&(u<.78),5,133)
    else:
        b.dab(v>.65,1,126)
        b.dab((u>.61)&(v<.26),3,130)

def thong(b,part,side):
    x,y,u,v,w,h=b.x,b.y,b.u,b.v,b.w,b.h
    b.tone[:]=2
    if min(w,h)<2:return
    if part=='tang':
        if w>48:
            b.dab(v>.59,1,125)
            for a in range(3,w-3,11):
                line(b,[(a,0),(a+1,h//2),(a+2,h-1)],0,123,2)
                line(b,[(a+2,0),(a+3,h//2),(a+4,h-1)],3,130)
    else:
        b.dab((v>.65)&(u>.24),1,125)
        b.dab((u<.34)&(v<.65),3,130)
        b.dab((v>.7)&(u>.6),0,124)
        if side in ('north','south') and h>=3:
            line(b,[(2,0),(5,0),(6,1)],3,131)
            if b.rng.random()<.29:
                line(b,[(2,0),(3,0)],4,132)


# These texels are fully under adjacent raised tongues in the closed relief.
# Rectangles are exclusive on the right and bottom, viewed from +Z.
POCKETS = {
    11:[(0,0,3,1),(0,1,2,2)],
    21:[(0,1,4,2),(7,0,10,1),(8,1,11,2)],
    24:[(0,2,4,3),(2,1,5,2),(7,1,9,2)]}
PULSE = [0,.16,.43,.79,1.,.88,.53,.23]

def live(group,num,side):
    return side in ('north','south') and ((group=='axle' and num==8) or
                                          (group=='cinder_relief' and num in POCKETS))

def hearth(b,group,num,side):
    eye=group=='axle'
    x,y=b.x,b.y
    b.tone[:]=0
    b.height[:]=124
    if eye:
        b.dab(x>=0,1,125)
        b.dab((y>=1)&(y<=3),2,127)
        b.dab((y==2),3,130)
    else:
        for i,(x0,y0,x1,y1) in enumerate(POCKETS[num]):
            b.dab((x>=x0)&(x<x1)&(y>=y0)&(y<y1),1 if i==0 else 2,126)
    if side=='north':
        b.tone=b.tone[:,::-1].copy()
        b.height=b.height[:,::-1].copy()
    tile=tex.channels(COAL,b.tone,b.height)
    frames=[]
    for f,p in enumerate(PULSE):
        img=np.zeros((b.h,b.w,3),np.uint8)
        if eye:
            img[b.tone==1]=[73+23*p,12+4*p,11]
            img[b.tone==2]=[128+63*p,22+19*p,12+4*p]
            img[b.tone==3]=[164+66*p,35+44*p,14+6*p]
        else:
            q=PULSE[(f+{11:0,21:1,24:-1}[num])%8]
            img[b.tone==1]=[93+66*q,10+19*q,9+4*q]
            img[b.tone==2]=[127+65*q,17+38*q,10+4*q]
        frames.append(img)
    tile.maps['emissive']=frames[4]
    return tile,np.stack(frames)

def pigment(e,side,w,h,seed):
    g,i,part=parse(e)
    b=tex.Brush(w,h,side,seed)
    if live(g,i,side):
        return hearth(b,g,i,side)
    material=[IRON,INK,STEEL,GOLD,HIDE,IRON][e['color']]
    if g=='cinder_relief':material=GOLD
    if g in ('execution_wheel','hand_wheel','chains_obverse','chains_reverse'):material=IRON
    if material==IRON:lampblack(b,g,i,part,side)
    if material==INK:enamel(b,g,i,part,side)
    if material==GOLD:leaf(b,g,i,part,side)
    if material==STEEL:grind(b,i,side)
    if material==HIDE:thong(b,part,side)
    if side=='north' and g in ('crescent','cinder_relief','gorget'):
        b.tone=b.tone[:,::-1].copy()
        b.height=b.height[:,::-1].copy()
    if material in MIX and b.tone.max()>=len(tex.RECIPES[material].palette):
        m=MIX[material]
    else:
        m=material
    tex.cluster(b.tone,b.height)
    # Small clipped corner faces keep a single broad midtone.
    a=tex.RECIPES[m].steps[b.tone]
    mode=np.bincount(a.ravel()).argmax()
    if np.mean(abs(a-mode)<=1)<.5:
        b.tone[abs(a-mode)>1]=mode
    if m==HIDE and not ((b.tone[0]>=2).any() or (b.tone[-1]>=2).any()):
        b.dab((b.x<2)&(b.y<2),2,128)
    tile=tex.channels(m,b.tone,b.height)
    if m in MIX.values():
        # Resolve each pixel's BRDF from the metal or lacquer it actually uses.
        gold=b.tone>=len(tex.RECIPES[material].palette)
        for mask,k in [(gold,GOLD),(~gold,material)]:
            r=tex.RECIPES[k]
            levels=b.tone[mask].astype(float)
            if k==GOLD: levels-=len(tex.RECIPES[material].palette)
            for key,limits in [('metallic',r.metallic),('roughness',r.roughness)]:
                lo,hi=limits
                if k==GOLD:
                    val=189+9*levels if key=='metallic' else 128-8*levels
                else:
                    val=np.rint(lo+(hi-lo)*(levels/6 if key=='metallic' else 1-levels/6))
                tile.maps[key][mask]=val
    return tile,None

def pad(a):
    return np.pad(a,((2,2),(2,2))+((0,0),)*(a.ndim-2),mode='edge')

def atlases(model):
    faces=[]
    for j,e in enumerate(model['elements']):
        x,y,z=np.maximum(1,np.floor(np.subtract(e['to'],e['from'])*4+.5)).astype(int).tolist()
        g,i,_=parse(e)
        for side,(w,h) in zip(fast.FACES,[(z,y),(z,y),(x,z),(x,z),(x,y),(x,y)]):
            faces.append((not live(g,i,side),-h,-w,j,side))
    maps={k:np.zeros((N,N)+{'albedo':(4,),'emissive':(3,),'normal':(3,)}.get(k,()),'B')
          for k in tex.CHANNELS}
    maps['normal'][:]=[128,128,255]
    maps['height'][:]=128
    maps['albedo'][:]=[12,13,18,255]
    strip=np.zeros((8,F,F,4),'B')
    strip[:,:,:,3]=255
    tiles,uv={},{}
    allowed=np.zeros((N,N),bool)
    x=y=3
    row=0
    for ix,(opaque,nh,nw,j,side) in enumerate(sorted(faces)):
        w,h,e=-nw,-nh,model['elements'][j]
        if x+w+3>(N if opaque else F):
            x,y,row=3,y+row+6,0
        assert y+h+3<=(N if opaque else F)
        key=(e['name'],side)
        tile,frames=pigment(e,side,w,h,ix)
        for ch,a in tile.maps.items():
            if tex.pixel_defects(a,ch)!=(0,0):raise ValueError((key,ch,tex.pixel_defects(a,ch)))
        tiles[key]=tile
        rect=uv[key]=[x,y,x+w,y+h]
        e['faces'][side]=dict(uv=rect,texture=int(not opaque))
        area=np.s_[y-2:y+h+2,x-2:x+w+2]
        for name,v in tile.maps.items():
            maps[name][area]=pad(v)
        if frames is not None:
            allowed[area]=pad(frames[4].any(-1))
            for f,rgb in enumerate(frames):
                assert tex.pixel_defects(rgb,'emissive')==(0,0)
                hot=pad(rgb)
                strip[f][area][:,:,:3]=hot
                strip[f][area][:,:,3]=np.where(hot.any(-1),32,255)
        x,row=x+w+6,max(row,h)
    maps['mer']=np.dstack([maps['metallic'],maps['emissive'].max(2),maps['roughness']])
    for name,v in maps.items():
        save(T/(name+'.png'),v,name)
    save(T/'emissive_anim.png',strip.reshape(8*F,F,4),'emissive')
    maps={name:np.array(Image.open(T/(name+'.png'))) for name in maps}
    strip=np.array(Image.open(T/'emissive_anim.png')).reshape(8,F,F,4)
    report=tex.audit_deai_textures(tiles,uvs=uv,atlas=maps)
    assert np.array_equal(maps['mer'],np.dstack([maps['metallic'],maps['emissive'].max(2),maps['roughness']]))
    assert np.array_equal(strip[4,:,:,:3],maps['emissive'][:F,:F])
    leaks=int(np.count_nonzero(maps['mer'][:,:,1][~allowed])+np.count_nonzero(maps['emissive'][~allowed]))
    leaks+=int(np.count_nonzero(strip[:,~allowed[:F,:F],:3]))
    assert leaks==0
    assert all(tex.pixel_defects(a[:,:,:3],'emissive')==(0,0) for a in strip)
    report.update(uv_padding=2,px_per_BB=4,emission_leaks=leaks,emissive_tiles=sum(not v[0] for v in faces),
                  flipbook=dict(size=[F,F],fps=10,frames=8,unique=len({a.tobytes() for a in strip}),
                                peak_R=[int(a[:,:,0].max()) for a in strip]))
    model['resolution']=dict(width=N,height=N)
    model['textures']=[]
    model['texture_groups']=[dict(name='Hamus • oil and niello',uuid=uid('metal'),is_material=True)]
    for i,k in enumerate(('albedo','emissive_anim','normal','height','mer','roughness','metallic','emissive')):
        name=k+'.png'
        size=F if i==1 else N
        src=base64.b64encode((T/name).read_bytes()).decode()
        t=dict(name=name,uuid=uid(k),id=str(i),width=size,height=8*size if i==1 else size,
               uv_width=size,uv_height=size,visible=True,internal=True,path='',
               file_format='png',source='data:image/png;base64,'+src)
        if i==1:t.update(render_mode='emissive',fps=10,frame_time=2,frame_order_type='loop')
        elif i<5:t.update(group=uid('metal'),pbr_channel='color' if i==0 else k)
        model['textures'].append(t)
    print('Six channels:',report['faces'],'faces,',report['checkers'],'checkers,',report['orphans'],'orphans,',leaks,'leaks',flush=True)
    return report


# Motion is sampled in 24ths. The hands travel in world space. During the
# stroke the weapon rotates around the midpoint between two grip positions.
def vec(*xyz):
    return np.asarray(xyz,float)

K=vec(-1.6,-24,0)
C=vec(4.78616681,-45.53733540,0)
H=vec(-12.72830455,-41.80901002,0)
B=vec(-.8,22.8,5.35)
BACK_ROT=vec(0,180,87)
HOME=vec(0,16,8)
STANCE=vec(0,0,-21)
Z=vec(0,0,0)
ONE=vec(1,1,1)
CLIPS={BACK:96,DRAW:58,IDLE:96,CUT:96,RED:96}
rot=lambda v:fast.matrix_zyx(*v)

def ease(f,start,end):
    t=max(0,min(1,(f-start)/(end-start)))
    return t*t*(3-2*t)

def spline(f,keys):
    # Slope-limited Hermite interpolation keeps the grip planted at the
    # weight changes without braking at every passing pose.
    times=np.array([k[0] for k in keys])
    values=np.array([k[1:] for k in keys],float)
    if f<=times[0]:return values[0]
    if f>=times[-1]:return values[-1]
    i=np.searchsorted(times,f,side='right')-1
    sec=np.diff(values,axis=0)/np.diff(times)[:,None]
    def slope(j):
        if j==0 or j>=len(sec): return 0
        l,r=sec[j-1],sec[j]
        return np.divide(2*l*r,l+r,out=np.zeros_like(l),where=l*r>0)
    d=times[i+1]-times[i]
    t=(f-times[i])/d
    return values[i]+(values[i+1]-values[i])*t*t*(3-2*t)+d*t*(1-t)*((1-t)*slope(i)-t*slope(i+1))

def release(a):
    # B Ry(180) Rz(a) folds to Rz(87-a) Ry(180). Keep the case in its
    # own transform so translating the grip cannot drag the case along.
    arm=BACK_ROT-vec(0,0,a)
    hand=B+.45*rot(BACK_ROT)@(C+rot(vec(0,0,a))@(H-C)-K)
    return hand,arm

def beat(clip,f):
    t=math.tau*f/96
    hand,arm=HOME.copy(),STANCE.copy()
    carry=B.copy()
    mount=BACK_ROT.copy()
    scale,case,iris,heat=1.,0.,1.,0.
    if clip==BACK:
        carry+=vec(.04,.14,.08)*math.sin(t)
        mount+=vec(.09,.32,.36)*math.sin(t)
        hand=carry+.45*rot(mount)@(H-K)
        arm=mount
        scale,case,iris=.45,1.,0.
    elif clip==DRAW:
        if f<=20:
            # Pull up the blade tangent first, slide the thinner sections
            # through the wide mouth, then roll the grip into the second hand.
            a=spline(f,[(0,0),(4,2),(9,17),(14,48),(18,71),(20,78)])[0]
            hand,arm=release(a)
            scale=.45
        else:
            hand0,arm0=release(78)
            values=spline(f,[(20,*hand0,*arm0,.45),(23,16.6,21,10,8,158,8,.46),
                (28,13,17.6,16,22,89,-7,.59),(34,5.4,14.5,15,7,22,-21,.88),
                (39,-1.1,15.1,9,-6,-7,-28,1),(44,.18,16.33,7.6,1,1,-20,1),
                (51,-.11,15.82,8,-.48,-1,-21.52,1),(58,*HOME,*STANCE,1)])
            hand,arm,scale=values[:3],values[3:6],values[6]
        case=1-ease(f,22,30)
        iris=ease(f,23,36)
    elif clip in (IDLE,RED):
        s=math.sin(t)
        charged=clip==RED
        hand+=vec(.34*s,.52*math.sin(2*t),.31*s)
        arm+=vec(.86*math.sin(2*t),2.1*s,1.03*s+.32*math.sin(2*t))
        if charged:
            heat=1.
            arm+=vec(-3,-12,-8)*math.sin(t)**2
    elif clip==CUT:
        # Sixteen frames to load the rear hand, a passing blow at 31,
        # wrist arrest at 39 and a smaller backswing under the falling head.
        path=spline(f,[(0,*HOME,*STANCE),
            (8,-1.2,14.4,6.3,8,13,-29),(16,-3.8,18,5,16,30,12),
            (23,-4.5,21.4,5.4,20,42,57),(26,-3.9,21.6,6,15,35,61),
            (29,-1.3,20,10,3,18,24),(31,2.8,16.3,14,-9,-6,-30),
            (33,6.2,13,14.8,-21,-27,-78),(36,7.5,11.3,12,-26,-43,-114),
            (40,6.8,10.7,9,-20,-51,-126),(45,4.3,11.8,8,-13,-37,-105),
            (51,1,14.3,7,-4,-10,-49),(55,-.3,16.3,8,1,2,-18),
            (58,*HOME,*STANCE),(77,*HOME,*STANCE),
            (87,-.3,15.44,7.8,1,3,-24),(96,*HOME,*STANCE)])
        hand,arm=path[:3],path[3:]
        heat=ease(f,28,31)*(1-ease(f,78,87))
        if 58<=f<=77:
            u=(f-58)*math.pi/19
            hand+=vec(.2,.42,.17)*math.sin(u)**2
            arm+=vec(-1.1,-3.4,-2.6)*math.sin(u)**2
    # The back of the socket closes over the eye during carry. The tilted
    # idle shutter leaves one dark-red row. The banks lift by ~0.1 BB at red.
    tilt=3.6*iris*(1-heat)
    eye=.968+iris*.0105+.0215*heat
    return {'haft':dict(rotation=arm,position=hand-scale*rot(arm)@(H-K)-K,scale=ONE*scale),
            'case_mount':dict(rotation=mount,position=carry-K,scale=ONE*.45),
            'scabbard':dict(scale=ONE*case),
            'fire_channels':dict(scale=vec(1,1,1+.089*heat)),
            'eye_shutter':dict(rotation=vec(tilt,0,0),scale=vec(1,1,eye))}

def rig(model):
    bones={g['name']:g['uuid'] for g in model['groups']}
    nodes={}
    def visit(node):
        if isinstance(node,str):return
        nodes[node['uuid']]=node
        for item in node['children']:visit(item)
    visit(model['outliner'][0])
    def group(name,pivot,children,parent=None):
        gid=bones[name]=uid(name)
        model['groups'].append(dict(name=name,uuid=gid,origin=list(pivot),rotation=[0,0,0],
                                    export=True,visibility=True,isOpen=False))
        dest=model['outliner'] if not parent else nodes[bones[parent]]['children']
        graft=dict(uuid=gid,children=children,isOpen=False)
        nodes[gid]=graft
        dest.append(graft)
    case=nodes[bones['scabbard']]
    nodes[bones['haft']]['children'].remove(case)
    group('case_mount',K,[case])
    for source,ids,name,pivot in [('axle',{8},'eye_shutter',[0,-1.32,0]),
                                  ('cinder_relief',set(POCKETS),'fire_channels',[0,0,0])]:
        movable=[e['uuid'] for e in model['elements'] if parse(e)[0]==source and parse(e)[1] in ids]
        children=nodes[bones[source]]['children']
        for v in movable:children.remove(v)
        group(name,pivot,movable,source)

    model['animations']=[]
    def add_clip(name,duration):
        tracks={}
        samples=[beat(name,k) for k in range(duration+1)]
        for bone,channels in samples[0].items():
            keys=[]
            for ch in channels:
                data=np.round([s[bone][ch] for s in samples],10)
                for f,values in enumerate(data):
                    if f!=0 and np.array_equal(values,data[f-1]) and (f==duration or
                            np.array_equal(values,data[f+1])):continue
                    dp=dict(zip('xyz',[str(float(v)+0.) for v in values]))
                    keys.append(dict(channel=ch,time=f/FPS,interpolation='linear',
                                     uuid=uid(f'{name}/{bone}/{ch}/{f}'),data_points=[dp]))
            tracks[bones[bone]]=dict(type='bone',name=bone,rotation_global=False,keyframes=keys)
        model['animations'].append(dict(name=name,uuid=uid(name),snapping=FPS,
            loop='hold' if name in (CUT,DRAW) else 'loop',override=True,
            length=duration/FPS,animators=tracks))
    for name,duration in CLIPS.items():add_clip(name,duration)
    model['name']="Headsman's Hamus"
    model['model_identifier']='gogmazios_ls'
    store(OUT,(json.dumps(model,separators=(',',':'),ensure_ascii=False)+'\n').encode())

def check(report,scene):
    w1=fast.BBScene(SOURCE)
    assert len(scene.elements)==len(scene.bb['elements'])==398 and scene.elements.keys()==w1.elements.keys()
    for k,e in scene.elements.items():
        for prop in ('name','from','to','rotation','origin','type'):
            assert w1.elements[k][prop]==e[prop],(prop,e['name'])
    def rest(s):
        return np.vstack(sorted((v.tolist() for v in s.collect_quads()[1])))
    delta=float(np.max(abs(rest(w1)-rest(scene))))
    assert delta==0
    joins=[(clip,0,clip,96) for clip in (BACK,IDLE,RED)]
    joins += [(BACK,96,DRAW,0),(DRAW,58,IDLE,0),(IDLE,96,CUT,0),(CUT,96,IDLE,0),
              (CUT,58,RED,0),(RED,96,CUT,77)]
    motion={}
    for a,i,b,j in joins:
        A=scene.collect_quads(a,i/FPS)[1]
        Bp=scene.collect_quads(b,j/FPS)[1]
        err=float(np.max(np.linalg.norm(A-Bp,axis=1)))
        assert err<=1e-6 and int(i*10/FPS)%8==int(j*10/FPS)%8,(a,i,b,j,err)
        motion[f'{a} {i} to {b} {j}']=err
    report.update(cubes=398,meshes=0,rest_max_deviation_BB=delta,
        min_dimension_BB=round(float(min(min(np.subtract(e['to'],e['from'])) for e in scene.elements.values())),6),
        groups=len(scene.groups),fps=FPS,end_frames=CLIPS,joins_BB=motion,max_join_BB=max(motion.values()))
    print('Rest and joins in BB',delta,max(motion.values()),flush=True)

def build():
    model=json.loads(SOURCE.read_text())
    report=atlases(model)
    rig(model)
    scene=fast.BBScene(OUT)
    check(report,scene)
    return report,scene


# Rendering. BBScene resolves all clips from the exported UUID hierarchy.
# Put the key at camera left, even on a reverse or an extreme closeup.
def backdrop(w,h,dramatic=False):
    y,x=np.mgrid[0:1:244j,0:1:320j].astype('f')
    if dramatic:
        cloud=np.exp(-2.85*((x-.58)**2+.63*(y-.43)**2))
        warm=np.exp(-9*((x-.31)**2+(y-.79)**2))
        back=vec(9,14,22)+cloud[...,None]*vec(132,141,143)+warm[...,None]*vec(30,13,1)
        back+=np.exp(-((.45*x+.23-y)/.12)**2)[...,None]*vec(8,9,8)
    else:
        back=vec(161,165,167)+(1-.77*y-.6*x+.78*x*y)[...,None]*vec(61,55,44)
    return Image.fromarray(np.clip(back,0,255).astype('B')).resize((w,h),Image.Resampling.BILINEAR)


class Studio:
    def __init__(self,scene):
        self.scene=scene
        self.maps={ch:np.asarray(Image.open(T/(ch+'.png'))) for ch in tex.CHANNELS}
        self.strip=scene.textures[1]['arr'].reshape(8,F,F,4)[:,:,:,:3]
        self.count={}

    def view(self,clip,f,w,h,eye=(0,0,1),roll=0,focus=None,span=None,
             margin=1.06,drama=False,aa=1,local=False,manikin=False):
        # Local views cancel only the hand pose. The animated sockets and
        # scabbard remain exactly as sampled in the native model.
        q,pts=self.scene.collect_quads(clip,f/FPS)
        basis=rot([0,0,roll])@np.array(fast.build_camera_basis(vec(*eye)))
        camera_basis=basis.copy()
        offset=Z
        if local:
            state=beat(clip,f)['haft']
            offset=K+state['position']-rot(state['rotation'])@K
            basis=basis@rot(state['rotation']).T
        posed=(pts-offset)@basis.T
        mid=(posed.max(0)+posed.min(0))/2
        if focus is not None:
            mid[:2]=(camera_basis@vec(*focus))[:2] if len(focus)==3 else focus
        if span:
            scale=w/span
        else:
            scale=min(vec(w,h)/np.ptp(posed[:,:2],axis=0))/margin
        quads=[((v-offset)@basis.T-mid,uv,i) for v,uv,i in q]
        W,Hh=w*aa,h*aa
        # BB's V points down on the north and south faces. Flip screen Y
        # here instead of reversing the tangents used by the normal map.
        view=(np.diag([scale*aa,-scale*aa,1]),vec(W/2,Hh/2,0))
        qs=quads
        if focus is not None:
            half=vec(w,h)/(scale*2)
            qs=[a for a in quads if (a[0].min(0)[:2]<half).all() and (a[0].max(0)[:2]>-half).all()]
        mask,hits=pbr.raster(qs,view,W,Hh)
        emission=np.zeros_like(self.maps['emissive'])
        emission[:F,:F]=self.strip[int(f*10/FPS)%8]
        maps=dict(self.maps,emissive=emission)
        inside=emission[hits[:,4].astype(int),hits[:,3].astype(int),0]>0
        self.count[(clip,f)]=int(inside.sum())
        if clip==BACK: assert not inside.any(), 'visible carry emission'
        eye_local=rot(beat(clip,f)['haft']['rotation'])@(vec(0,-1.32,0)-K)+K+beat(clip,f)['haft']['position']
        lamp=basis@(eye_local-offset)-mid+vec(-9,5,45)
        if clip in (DRAW,BACK):
            lamp=vec(-50,30,70)
        rgb=np.empty((len(hits),3),'f')
        heat=np.empty_like(rgb)
        for a in range(0,len(hits),280000):
            run=slice(a,a+280000)
            rgb[run],heat[run]=pbr.shade(quads,hits[run],vec(0,0,1),maps,lamp)
        # Broad studio card and a grazing reflection off upper facets.
        u,v=hits[:,3:5].astype(int).T
        tangent=hits[:,5:].reshape(-1,3,3)
        n=pbr.unit(np.einsum('ni,nij->nj',maps['normal'][v,u].astype('f')/127.5-1,tangent))
        base=(maps['albedo'][v,u,:3].astype('f')/255.)**2.2
        metal=maps['metallic'][v,u,None]/255.
        rough=maps['roughness'][v,u,None]/255.
        reflected=2*n*n[:,2:3]-vec(0,0,1)
        glint=np.maximum(0,reflected@pbr.unit(vec(-.53,.73,.47)))[:,None]**(8+13*(1-rough))
        rgb+=glint*(.14*metal+base*2.4)*[.79,.88,1.03]
        rgb+=np.maximum(0,n@pbr.unit(vec(-.52,.65,-.32)))[:,None]**3*(.11*metal+base)*[.65,.78,1.]
        rgb+=base*.18
        # A low, warm card catches the hammered metal without changing
        # the cool oil shader on either wheel.
        gilt=(base[:,0:1]>base[:,2:3]*1.7)&(metal>.64)
        rgb+=base*gilt*vec(.62,.55,.30)
        rgb-=heat*.52
        gain=1.08 if drama else 1.03
        rgb=rgb*gain
        upper=np.maximum(rgb-.52,0)
        rgb=np.minimum(.52,rgb)+.48*upper/(upper+.48)
        encoded=np.where(rgb<=.0031308,rgb*12.92,1.055*rgb**(1/2.4)-.055)
        del n,tangent,base,metal,rough,reflected,glint,gilt,upper,rgb
        # A few tenths of a BB of occlusion at contacts. Avoid outlining
        # the color blocks themselves.
        ys,xs=np.nonzero(mask)
        depth=np.full(mask.shape,-1e6,'f')
        depth[mask]=hits[:,2]
        shade=np.zeros(len(xs),'f')
        gleam=np.zeros_like(shade)
        for r,g in [(.09,.24),(.36,.18),(.89,.13)]:
            z=max(1,int(r*scale*aa*(.45 if clip==BACK else 1)))
            for i,j in ((1,0),(-1,0),(0,1),(0,-1),(.71,.71),(.71,-.71),(-.71,.71),(-.71,-.71)):
                dz=depth[(ys+round(j*z))%Hh,(xs+round(i*z))%W]-hits[:,2]
                shade+=g/8*np.clip(dz*2/r-.42,0,1)*np.clip(1.3-dz*.2,0,1)
                if r<.1:
                    gleam+=max(0,-j-.54*i)*.36*np.clip(-dz/r-.25,0,1)
        encoded=encoded*(1-shade[:,None])+gleam[:,None]*vec(.054,.064,.076)
        bg=backdrop(W,Hh,drama)
        if manikin:
            pencil=ImageDraw.Draw(bg)
            def rect(l,t,r,b,lit):
                a=(vec(l,t)-mid[:2])*vec(scale*aa,-scale*aa)+vec(W/2,Hh/2)
                c=(vec(r,b)-mid[:2])*vec(scale*aa,-scale*aa)+vec(W/2,Hh/2)
                pencil.rectangle([tuple(a),tuple(c)],fill=lit)
            rect(-4,32,4,24,'#afb3b5')
            rect(-4,24,4,12,'#a5aaae')
            rect(-8.1,24,-4.1,12,'#b2b5b7')
            rect(4.1,24,8.1,12,'#b2b5b7')
            rect(-4,11.9,-.06,0,'#aaaeb1')
            rect(.06,11.9,4,0,'#aaaeb1')
        dst=np.array(bg)
        dst[mask]=np.clip(encoded*255+.5,0,255).astype('B')
        if inside.any():
            glow=np.zeros(mask.shape,'B')
            glow[mask]=(heat[:,0]*255).astype('B')
            for blur,amount in ((.18,.36),(.61,.19)):
                spill=np.asarray(Image.fromarray(glow).filter(ImageFilter.GaussianBlur(
                    max(.75,scale*aa*blur))))
                for ch,mul in enumerate((1,.23,.05)):
                    a=dst[:,:,ch]
                    a[:]=np.minimum(255,a+spill.astype('f')*amount*mul)
        im=Image.fromarray(dst)
        return im.resize((w,h),Image.Resampling.LANCZOS) if aa>1 else im


TEXT='#f1ebdb'
PAPER='#e8e4db'
BLACK='#121a25'
SLATE='#344354'
GILT='#cdab74'
CLOUD='#a9b6c4'

def label(im,xy,text,size,kind='sans',color=TEXT,anchor='ls'):
    font,index,fallback={
        'roman':('Supplemental/Baskerville.ttc',0,'DejaVuSerif.ttf'),
        'sans':('Avenir Next.ttc',5,'DejaVuSans.ttf'),
        'bold':('Avenir Next.ttc',2,'DejaVuSans-Bold.ttf'),
        'mono':('Menlo.ttc',0,'DejaVuSansMono.ttf'),
        'han':('Hiragino Sans GB.ttc',0,'DejaVuSans.ttf')}[kind]
    try:face=ImageFont.truetype('/System/Library/Fonts/'+font,size,index=index)
    except OSError:face=ImageFont.truetype(fallback,size)
    ImageDraw.Draw(im).text(xy,text,font=face,anchor=anchor,fill=color)

def head(im,name,slug):
    label(im,(54,64),'1 4    /    G O G M A Z I O S      •      L O N G   S W O R D',24,'bold',GILT)
    label(im,(50,159),'Headsman’s Hamus',92,'roman')
    if Path('/System/Library/Fonts/Hiragino Sans GB.ttc').is_file():
        label(im,(860,151),'巨戟龙太刀',44,'han',CLOUD)
    label(im,(im.width-48,85),name,44,'bold',TEXT,'rs')
    label(im,(im.width-50,146),slug,28,'mono',CLOUD,'rs')
    ImageDraw.Draw(im).line((50,201,im.width-50,201),fill=SLATE,width=2)

def caption(im,x,y,w,index,heading,note):
    label(im,(x+1,y),index,30,'mono',GILT)
    label(im,(x+75,y),heading,36,'bold')
    label(im,(x+w-1,y),note,25,'mono',CLOUD,'rs')

def hero(studio):
    im=studio.view(RED,9,3000,2250,eye=(.48,.29,1),roll=-26,drama=True,
                   margin=1.10,local=True,aa=2)
    save(P/'pbr_hero.png',im)
    print('Hero',im.size,flush=True)
    return im

def show(studio,beauty):
    w,h,g=1400,1300,24
    im=Image.new('RGB',(4300,3064),BLACK)
    head(im,'Executioner war-scythe','W2    /    398 CUBES    /    4 PX PER BB')
    for i,(name,note) in enumerate([('Drawn scythe','FRONT   +Z'),('Drawn scythe','REAR   −Z'),
            ('Three-quarter hero','SPIRIT RED'),('Back carry','CURVED SCABBARD'),
            ('Horn, wheel guards and chains','ETCHED CHEEK'),
            ('Edge and counterpoint','GILT STEEL  /  8.6 BB BUTT')]):
        x,y=26+(i%3)*(w+g),300+(i//3)*(h+104)
        caption(im,x,y-31,w,'0'+str(i+1),name,note)
        if i in (0,1):
            view=studio.view(IDLE,0,w,h,eye=(0,0,1-i*2),local=True,margin=1.08,aa=2)
        if i==2:
            view=studio.view(RED,9,w,h,eye=(.63,.36,1),roll=-16,drama=True,
                             local=True,margin=1.09,aa=2)
        if i==3:
            view=studio.view(BACK,0,w,h,manikin=True,margin=1.08,aa=2)
        if i==4:
            view=studio.view(RED,9,w,h,eye=(.38,.38,1),roll=-55,
                             local=True,focus=(-10.3,-4.8),span=53.8,aa=2)
        if i==5:
            view=Image.new('RGB',(w,h),BLACK)
            tip=studio.view(RED,9,w,723,eye=(.18,.26,1),roll=31,focus=(32,-12.3,0),
                            span=40.2,local=True,aa=2)
            heel=studio.view(IDLE,0,w,555,eye=(-.47,.28,1),roll=-39,focus=(-22.15,-57.1,0),
                             span=16.2,local=True,aa=2)
            view.paste(tip,(0,0))
            view.paste(heel,(0,h-555))
        im.paste(view,(x,y))
    save(P/'showcase_sheet.png',im)
    print('Studio',im.size,flush=True)

def motion(studio):
    w,h=1080,929
    im=Image.new('RGB',(3330,2310),BLACK)
    head(im,'Spirit Reckoning','24 FPS    /    SIX KEY POSES')
    for i,(clip,f,heading,eye) in enumerate([
        (BACK,0,'Sheathed back',(0,0,1)),
        (DRAW,14,'Unsheathe draw',(.09,.03,1)),
        (IDLE,0,'Combat poise',(.13,.1,1)),
        (CUT,24,'Windup tension',(-.17,.17,1)),
        (CUT,33,'Executioner cleave',(-.24,.1,1)),
        (RED,10,'Spirit Red recovery',(.38,.22,1))]):
        x,y=25+(i%3)*1100,300+(i//3)*1031
        caption(im,x,y-32,w,'0'+str(i+1),heading,'F %03d'%f)
        img=studio.view(clip,f,w,h,eye=eye,aa=2,margin=1.105,
                        drama=i in (4,5),manikin=i==0)
        im.paste(img,(x,y))
    save(P/'morph_strip.png',im)
    print('Motion',im.size,flush=True)

def channels(studio):
    # A 1:1 view of all occupied rows, followed by the same registered
    # hammerwork on the actual surfaces. Never stretch the scalar ranges.
    im=Image.new('RGB',(3184,2624),BLACK)
    head(im,'Material channels','1024 × 1024    /    USED ROWS  0–619    /    1:1')
    q,_=studio.scene.collect_quads(RED,9/FPS)
    state=beat(RED,9)['haft']
    offset=K+state['position']-rot(state['rotation'])@K
    basis=rot([0,0,28])@rot(state['rotation']).T
    mid=rot([0,0,28])@vec(26,-6,0)
    quads=[((v-offset)@basis.T-mid,uv,i) for v,uv,i in q]
    view=(np.diag([27,-27,1]),vec(512,186,0))
    qs=[a for a in quads if (a[0].min(0)[:2]<[19,7]).all() and (a[0].max(0)[:2]>[-19,-7]).all()]
    mask,hits=pbr.raster(qs,view,1024,360)
    u,v=hits[:,3:5].astype(int).T
    for i,(ch,note) in enumerate([('albedo','sRGB'),('normal','TANGENT  +Y'),('height','LINEAR'),
                                 ('roughness','LINEAR'),('metallic','LINEAR'),('emissive','PEAK   /   sRGB')]):
        x,y=32+(i%3)*1048,290+(i//3)*1096
        caption(im,x,y-27,1024,'0'+str(i+1),ch.capitalize(),note)
        data=studio.maps[ch]
        raw=Image.fromarray(data).convert('RGB')
        im.paste(raw.crop((0,0,1024,620)),(x,y))
        detail=np.full((360,1024,3),[25,36,50],np.uint8)
        detail[mask]=np.asarray(raw)[v,u]
        im.paste(Image.fromarray(detail),(x,y+628))
    label(im,(35,2453),'Recessed eye and flame roots',36,'bold')
    label(im,(3150,2452),'8 FRAMES   /   10 FPS   /   RGB EMISSION',27,'mono',CLOUD,'rs')
    for f,pixels in enumerate(studio.strip):
        tile=Image.new('RGB',(370,104),'#080b11')
        for j,n in enumerate(('axle_08_coal','cinder_relief_21_coal_bank',
                              'cinder_relief_11_forged_lick','cinder_relief_24_coal_bank')):
            rect=next(e['faces']['south']['uv'] for e in studio.scene.elements.values() if e['name']==n)
            sample=Image.fromarray(pixels).crop(rect)
            mul=16 if not j else 10
            sample=sample.resize((sample.width*mul,sample.height*mul),Image.Resampling.NEAREST)
            tile.paste(sample,[(12,12),(79,13),(267,13),(79,56)][j])
        im.paste(tile,(34+390*f,2480))
    save(P/'pbr_channels_sheet.png',im)
    print('Channels',im.size,flush=True)


def exposed(scene):
    # Check visibility through the actual depth buffer, including the banks
    # with fully occluded emissive pixels in the cold poses.
    channels=np.array(Image.open(T/'emissive.png'))[:,:,0]
    index=np.zeros_like(channels)
    for e in scene.elements.values():
        for face in e['faces'].values():
            if face['texture']==1:
                x,y,r,b=face['uv']
                index[y:b,x:r]=1 if e['name'].startswith('axle_') else 2
    data={}
    for clip,f in [(BACK,0),(IDLE,0),(CUT,24),(CUT,33),(RED,9)]:
        q,_=scene.collect_quads(clip,f/FPS)
        values={}
        for a,eye in [('front',[0,0,1]),('rear',[0,0,-1]),('hero',[.48,.32,1])]:
            mask,hit=pbr.raster(q,pbr.camera(eye,q,1400,1400,1.03),1400,1400)
            u,v=hit[:,3:5].astype(int).T
            kinds=index[v,u][channels[v,u]>0]
            vals={'eye':int((kinds==1).sum()),'seam':int((kinds==2).sum())}
            if clip==BACK:assert not len(kinds)
            if clip in (IDLE,BACK) or (clip==CUT and f==24):assert not vals['seam']
            if clip==RED:assert vals['eye'] and vals['seam']
            values[a]=vals
        data[f'{clip} {f}']=values
    return data

def publish(report,scene):
    report['visible_emissive_pixels_1400']=exposed(scene)
    store(P/'deai_metrics.json',(json.dumps(report,indent=2)+'\n').encode())
    studio=Studio(scene)
    channels(studio)
    motion(studio)
    beauty=hero(studio)
    show(studio,beauty)

if __name__=='__main__':
    publish(*build())
