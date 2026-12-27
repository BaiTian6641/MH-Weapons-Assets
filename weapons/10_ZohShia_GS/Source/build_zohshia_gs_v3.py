#!/usr/bin/env python3
"""Blazing Orian • V3.5. Cut the porcelain lace and quill ends on the W1 armature."""
import base64, json, math, sys, uuid
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'_inputs'))
import deai_mc_tex as ink
import preview_bbmodel_fast as fast
import preview_pbr as ggx

W1, FINAL = [ROOT/'Model'/name for name in ('ZohShia_GS_W1.bbmodel','ZohShia_GS.bbmodel')]
ALIAS=FINAL.with_name('ZohShia_GS_V2.bbmodel')
TEX, OUT = ROOT/'Textures', ROOT/'Preview'
N,F,PAD = 768,320,2
FPS, HZ = 24,10
IDLE, PULL, HOLD, CUT, BACK = ('dormant_idle','charge_level1_to_level3','level3_charged_loop',
                               'tcs_slash_and_retract','sheathed_back')
LENGTH = {IDLE:96,PULL:58,HOLD:96,CUT:39,BACK:96}
ZERO, ONE = (0,0,0),(1,1,1)
w1=fast.BBScene(W1)
project=json.loads(W1.read_text())
cubes=project['elements']
bones={b['name']:b for b in project['groups']}
def uid(name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL,'veiah/v3/'+name))

def shape(c,origin,size,angles):
    p=np.asarray(origin)
    h=np.asarray(size)*.5
    c.update(origin=p.tolist(),rotation=list(angles))
    c['from'],c['to']=(p-h).round(6).tolist(),(p+h).round(6).tolist()

def stroke(owner,number,a,b,w,d,chip,z=0,tilt=0,bank=0):
    name=f'{owner}_{number:02}'
    c=dict(name=name,type='cube',uuid=uid(name),autouv=0,box_uv=False,shade=True,
           faces={k:dict(uv=[1,1,7,7],texture=chip) for k in fast.FACES})
    dx,dy=np.subtract(b,a)
    shape(c,[*np.mean([a,b],0),z],[w,math.hypot(dx,dy),d],
          [tilt,bank,math.degrees(math.atan2(-dx,dy))])
    cubes.append(c)
    node=next(n for n in project['outliner'] if n['uuid']==bones[owner]['uuid'])
    node['children'].append(c['uuid'])

def carve():
    # Close the hairline between the last outer bevels. Keep the convex
    # cutting line stationary by adding material only on the inside.
    # The edge and its shoulder recede together, leaving no coplanar lips.
    for j in range(11):
        for i,d in [(35+2*j,1.148-.019*j),(36+2*j,2.209-.017*j)]:
            c=cubes[i]
            w,h,_=np.subtract(c['to'],c['from'])
            shape(c,c['origin'],[w,h,d],c['rotation'])
    for i,width in [(57,.625),(59,.464)]:
        c=cubes[i]
        size=np.subtract(c['to'],c['from'])
        axis=fast.matrix_zyx(*c['rotation'])[:,0]
        origin=c['origin']-axis*(width-size[0])/2
        shape(c,origin,[width,size[1],size[2]],c['rotation'])
    c=cubes[58]
    shape(c,c['origin'],[.71,2.515,1.18],c['rotation'])
    stroke('Hawk_beak',54,(-11.5,49.042),(-12.13,49.295),.389,.353,0)
    stroke('Hawk_beak',55,(-11.996,49.238),(-12.260,49.345),.283,.315,0)
    cubes[-1]['rotation'][2]+=45
    # Seat the current just beneath the return of the porcelain. The exposed
    # stone retains its carved profile through the full hilt-to-tip charge.
    c=cubes[2]
    w,h,_=np.subtract(c['to'],c['from'])
    shape(c,c['origin'],[w,h,2.085],c['rotation'])
    for i in [*range(5,35),*range(181,185),*range(188,191),*range(201,205),*range(208,211)]:
        c=cubes[i]
        x,y,z=c['origin']
        inset=.348 if i in (182,183,202,203) else .166 if i in (19,34) else .195
        shape(c,(x,y,z-math.copysign(inset,z)),np.subtract(c['to'],c['from']),c['rotation'])
    # Lengthwise rails sit above the black glass. Clear the spaces between
    # neighbouring rails while keeping the through-thickness of the armour.
    widths=[1.84,1.77,1.76,1.84,1.97,2.25,2.65,2.95,2.78]
    seams=[5.55,8.49,11.54,14.59,17.91,21.98,26.17,30.37,35.15]
    for j,w in enumerate(widths):
        group=f'Remex_{j+1:02}'
        row=cubes[81+j*10:91+j*10]
        for k,width in [(0,w),(1,w*.96),(2,w*.83),(3,w*.589),(4,w*.313),(6,w*.74),(8,w*.74)]:
            c=row[k]
            size=np.subtract(c['to'],c['from'])
            size[0]=width
            shape(c,c['origin'],size,c['rotation'])
        # Roll the last facet into the quill, then turn the exposed corner
        # across it. The chisel converges in depth as well as in silhouette.
        c=row[5]
        r=fast.matrix_zyx(*c['rotation'])
        fwd,left=r[:2,1],-r[:2,0]
        center=np.array(c['origin'][:2])
        length=c['to'][1]-c['from'][1]
        a=center-fwd*(length*.5+.14)
        tip=center+fwd*(length*.5+(.34,.43,.44,.49,.53,.59,.68,.66,.36)[j])-.29*left
        mid=a*.36+tip*.64+.082*left
        dx,dy=mid-a
        shape(c,[*np.mean([a,mid],0),0],[.422+j*.012,math.hypot(dx,dy)+.12,.441],
              [0,-2,math.degrees(math.atan2(-dx,dy))])
        tx,ty=tip-mid
        tangent=(tip-mid)/math.hypot(tx,ty)
        stroke(group,10,mid-.132*tangent,tip-.008*tangent,.329,.295,0,bank=-9)
        stroke(group,11,tip-.167*tangent,tip+.103*tangent,.27,.268,0)
        r=fast.matrix_zyx(11,-13,cubes[-1]['rotation'][2])@fast.matrix_zyx(0,0,58)
        cubes[-1]['rotation']=np.degrees([math.atan2(r[2,1],r[2,2]),-math.asin(r[2,0]),
                                         math.atan2(r[1,0],r[0,0])]).tolist()
        # Short recessed bridges follow the slope of the weft. Each one is
        # rooted in a quill so that nothing swings across the fan on charge.
        if j<5:
            lo,hi=seams[j:j+2]
            for k,base in enumerate((4.14,7.48,10.83,14.29,17.74,21.3)):
                x=((lo+hi)*.5-base)/1.65
                if not -2.4<x<1.56: continue
                center=np.array([x,base+x])
                reach=np.array([.5,.5])*(hi-lo)/1.65
                stroke(group,12+k,center-reach,center+reach,.96+.04*j,3.35-.051*j,1,bank=-3)
            # The return of each plate shields the dormant current. Its face
            # recedes behind the two white ribs, then leaves with the quill.
            y=(lo+hi)*.5
            stroke(group,20,(1.98,y-1.321),(-2.45,y+1.724),1.66+.087*j,2.912-.039*j,4)
        if j==5:
            stroke(group,20,(1.9,23.02),(-3.09,26.12),1.873,2.529,4)
    # Set the upper weave over a solid, unlit obsidian bed inset from both
    # margins. Its facets are seen only between the crossing white strands.
    for j,(a,b,w,d) in enumerate([((-.47,24.3),(-.57,29.7),5.44,2.145),
            ((-.57,29.05),(-1.91,34.49),5.24,2.105),
            ((-1.95,33.75),(-4.81,39.33),4.98,2.052),
            ((-4.86,38.63),(-6.9,42.12),2.52,1.98)]):
        stroke('Hawk_beak',50+j,a,b,w,d,4)
    for k,sign in enumerate((-1,1)):
        stroke('Ivory_interlace',40+k,(-7.86,39.69),(-4.56,43.12),1.08,.71,1,sign*1.12,tilt=-7*sign)
        stroke('Ivory_interlace',42+k,(-6.42,34.53),(-3.29,38.52),1.11,.79,1,sign*1.328,tilt=3*sign)
    stroke('Volcanic_keel',35,(-1.27,19.82),(-2.78,26.42),1.49,2.324,5,bank=3)

carve()
labels=[c['name'].rsplit('_',1)[0] for c in cubes]
local=[int(c['name'].split('_')[-1]) for c in cubes]
chips=[c['faces']['south']['texture'] for c in cubes]
half=np.array([np.subtract(c['to'],c['from'])*.5 for c in cubes])
def pose_vertices(name):
    result=[]
    for i,c in enumerate(cubes):
        p=np.array(c['origin'])
        grid=np.array([[c['to' if j&(1<<k) else 'from'][k] for k in range(3)] for j in range(8)])
        pts=(grid-p)@fast.matrix_zyx(*c['rotation']).T+p
        if labels[i] in w1.clips[name]:
            tr=w1.clips[name][labels[i]]
            pivot=np.array(bones[labels[i]]['origin'])
            r=fast.matrix_zyx(*fast.eval_channel(tr['rotation'],0,ZERO))
            pts=(pts-pivot)@r.T+pivot+fast.eval_channel(tr['position'],0,ZERO)
        result.append(pts)
    return np.array(result)
POSES=[pose_vertices(name) for name in ('dormant_folded','charged_bristled')]
SWEEP=(251,252)  # Two completely buried Nightwing roots. Only visible on contact.
CORE={i for i,g in enumerate(labels) if (g=='Volcanic_keel' and i not in (3,4)) or
                                      (g=='Ivory_interlace' and chips[i]>=4)}
JEWELS={i for i,n in enumerate(chips) if n>=8 and i not in CORE}
ACTIVE=CORE|JEWELS|set(SWEEP)
ROOT_Y, OLD_END=3.85,23.35
END_Y=ROOT_Y+1.15*(OLD_END-ROOT_Y)

BONE,ROCK,HORN,FLOW,GOLD='alabaster_bone','volcanic_obsidian','obsidian_horn','wylk_radiance','tarnished_gold'
# Retain the source ramps and their response limits. Add porcelain and violet half-tones.
def extend(material,hues,steps):
    r=ink.RECIPES[material]
    ink.RECIPES[material]=ink.Recipe(r.colors+' '+hues,r.roughness,r.metallic,r.limit,r.extra_steps+steps)
extend(BONE,'e6e1d7 faf4e3 c8c4d3 dddbd6',(4,6,3,4))
extend(HORN,'101220 1a1d31 2b2d47 414463 555d7a 6b7490',(0,1,2,3,4,5))
extend(FLOW,'080916 101226 171b34 25223e 352668 5236a8 7354d6 8a83ec 223885 3659c7 5577ef 93adff e7f4ff',
       (0,1,1,1,2,3,4,4,2,3,4,5,6))
# 7..10 are the non-luminous walls of the crystal channels.
glass=ink.RECIPES[FLOW].palette

def settle(t,mat):
    """Keep gouges as paired pixels. Tight planes have less room for extreme chips."""
    steps=ink.RECIPES[mat].steps
    edge=np.zeros(t.shape,bool)
    if mat==BONE:
        edge[[0,-1],:]=True
        edge[:,[0,-1]]=True
    for _ in range(6):
        if mat==BONE:
            t[edge & np.isin(t,[5,6,9])]=4
        ink.cluster(t,t)
        val=steps[t]
        mode=np.bincount(val.ravel()).argmax()
        if (abs(val-mode)<=1).mean()>=.5 and not np.isin(t[edge],[5,6,9]).any():
            return
        if (abs(val-mode)<=1).mean()<.5:
            # On a narrow return merge the minority tones into the stepped bevel.
            t[:]=np.clip(val, max(mode-1,0),min(mode+1,6))
            if mat==HORN: t[:]=np.take([8,9,10,11,12,13,13],t)
    if mat==BONE:
        t[np.isin(t,[5,6,9])]=4
        ink.cluster(t,t)

def physical(mat,tone,heights):
    settle(tone,mat)
    return ink.channels(mat,tone,np.take(np.asarray(heights,np.uint8),tone))

# A surface-space contact pass at both endpoints. Deep crossings attached to the same
# feather stay sharp. A passing feather casts only a partial shadow in the pigment.
def contact_setup(verts):
    rot=verts[:,[1,2,4]]-verts[:,[0]]
    rot/=np.linalg.norm(rot,axis=2,keepdims=True)
    centers=verts.mean(1)
    reach=np.linalg.norm(half,axis=1)
    near=[]
    for i,pt in enumerate(centers):
        candidates=np.flatnonzero(np.linalg.norm(centers-pt,axis=1)<reach[i]+reach+.94)
        near.append([j for j in candidates if j!=i and j not in SWEEP])
    return centers,rot,near
frames3d=list(map(contact_setup,POSES))

def surface(i,side,b,pose=0):
    a,r,d,_=POSES[pose][i,list(fast.FACES[side])]
    return a+b.u[...,None]*(r-a)+b.v[...,None]*(d-a),ggx.unit(np.cross(d-a,r-a))

def occlusion(i,side,b):
    values=[]
    for k,(centers,axes,neighbors) in enumerate(frames3d):
        p,n=surface(i,side,b,k)
        j=np.array(neighbors[i],int)
        if not len(j):
            values.append(np.zeros_like(b.u))
            continue
        # Only material in front of this face can occlude it.
        cap=(centers[j]-p[0,0])@n+(abs(axes[j]@n)*half[j]).sum(1)
        j=j[cap>.055]
        if not len(j):
            values.append(np.zeros_like(b.u))
            continue
        ij=((p+.18*n).reshape(-1,1,3)-centers[j])
        delta=np.einsum('pji,jki->pjk',ij,axes[j])
        gap=np.maximum(abs(delta)-half[j],0)
        dist=np.sqrt(np.min((gap*gap).sum(-1),axis=1)).reshape(b.u.shape)
        values.append(np.interp(dist,[0,.075,.245,.53,.75],[1,.92,.61,.19,0]))
    a,c=values
    return np.minimum(a,c)+.44*abs(a-c)

# Notches are small freehand cuts in the shaft, drawn in the grain's coordinate system.
CUTS=[((0,0,4,3),(1,3,7,3),(2,3,6,5),(2,6,8,4)),
      ((0,2,6,5),(1,1,5,3),(1,5,7,2),(2,0,2,3)),
      ((0,4,8,3),(1,2,6,3),(2,0,4,5),(2,4,6,3)),
      ((0,0,3,2),(1,2,5,3),(2,2,4,5),(1,5,8,4))]
def ivory(i,side,b):
    name,chip=labels[i],chips[i]
    index=local[i]+list(fast.FACES).index(side)+(int(name[-2:]) if name.startswith('Remex') else 0)
    t=b.tone.T if b.h>=b.w else b.tone
    if side in ('south','west','up'): t=t[::-1]
    w,h=t.shape
    v,u=np.indices(t.shape)
    shaft=name.startswith('Remex') or name in ('Moon_fang','Hawk_beak')
    base=4 if chip!=3 else 3
    if side=='down' or (side in ('east','west') and chip>=2): base=3
    t.fill(base)
    if w>=2:
        t[-1,:]=3 if base==4 else 2
        t[0,:]=4 if chip else 8
        if h>=6: t[-1,:h//3]=10 if base==4 else 7
    if w>=3:
        if h>4: t[1,1:-1]=6 if chip<2 else 4
        if w>=5:
            # A warm plane, a cut-back return and an asymmetric ivory arris.
            t[1:w//2+1,1:-1]=8 if base==4 else 4
            t[1,1:-1]=5
            t[-2, h//4:]=10 if chip!=0 else 4
            if h>6:
                p=1+int((h-4)*(.12,.43,.18,.36,.58)[index%5])
                t[1,p:min(h-1,p+max(2,h//3))]=9
        if w>=6 and h>=8:
            vein=w*.31+np.interp(u/h,[0,.16,.52,.72,1],[1.2,.6,.3,-.63,-.75])
            t[(v>=vein)&(v<vein+1.2)&(u>1)&(u<h-2)]=5
            t[(v>=vein+1.2)&(v<vein+2.1)&(u>h*.32)&(u<h*.89)]=3
            start=1+int((h-8)*(.53,.22,.8,.13)[index%4])
            for row,a,c,paint in CUTS[index%4]:
                t[1+row,start+a:min(h-1,start+c)]=paint
        if shaft and w>=8 and h>=10:
            # Keep the barbs on one side of a quill. No bilateral outlines.
            offset=u+1.35*(v-w*.46)
            t[(v>w*.48)&(v<w-1)&(offset>h*.73)&(offset<h*.73+1.65)]=3
            t[(v>w*.48)&(v<w-1)&(offset>h*.73+1.65)&(offset<h*.73+3.3)]=5
        if name=='Cathedral' and h>=10:
            t[1,2:h//2]=9
            t[-2,h//2:h-2]=3
    shade=occlusion(i,side,b)
    tone=b.tone
    value=ink.RECIPES[BONE].steps[tone]
    for cutoff,dark,grade in [(.19,3,10),(.37,3,3),(.57,2,2),(.76,1,1),(.93,0,0)]:
        tone[(shade>=cutoff)&(value>dark)]=grade
    # Do not paint a black joint on the exposed face of a narrow serration.
    if w<=3 or (name=='Hawk_beak' and chip==0):
        tone[tone<2]=2
    if name=='Cathedral' and w>=3 and side in ('south','north'):
        t[1,2:-2]=np.maximum(t[1,2:-2],5)
        t[-1,:h//2]=2
    return physical(BONE,tone,[122,124,126,128,130,132,134,126,130,134,127,129])

def mineral(i,side,b):
    name=labels[i]
    if name=='Hawk_beak' or name.startswith('Remex'):
        # Blue-black glass in the depths and a cold reflected lip.
        b.tone.fill(0)
        b.tone[b.u+.21*b.v<.39]=1
        b.tone[b.u-.27*b.v>.72]=2
        return physical(ROCK,b.tone,[121,124,127,129,131,132,134,126])
    t=b.tone.T if b.h>=b.w else b.tone
    if side in ('north','east'): t=t[::-1]
    w,h=t.shape
    if i in (320,322):
        # Only the two rebated ferrules are tarnished metal.
        t.fill(2)
        t[0,:]=3
        t[0,h//3:2*h//3]=5
        if w>2: t[-1,:]=1
        return physical(GOLD,b.tone,[120,122,125,128,130,134,136,125])
    if name=='Nightwing':
        t.fill(10 if chips[i]!=4 else 9)
        v,u=np.indices(t.shape)
        # Long slate-violet bevel follows each demon-wing finger, with a broken reflection.
        if w>1:
            t[0,:]=12
            t[-1,:]=8
        if w>=3:
            t[1,:]=11
            t[0,h//5:3*h//4]=13
        if w>=5:
            t[(v>=w*.55+.21*u)&(v<w-1)]=9
            t[(v==2)&(u>h*.4)&(u<h*.88)]=3
            t[1,1:max(3,h//3)]=4
            if h>7: t[0,h//2:h//2+2]=12
        a=occlusion(i,side,b)
        b.tone[(a>.63)&(b.tone<12)]=9
        b.tone[a>.86]=8
        if side in ('south','north') and local[i]%10 in (6,7,8,9) and w>1:
            t.fill(10)
            t[-1,:]=9
            t[0,:]=11
            t[0,h//5:3*h//4]=12
            if w>=4: t[1,1:-1]=11
        return physical(HORN,b.tone,[123,125,127,129,131,133,134,123,124,126,128,131,133,134])
    t.fill(1)
    v,u=np.indices(t.shape)
    t[v+.23*u<w*.72]=2
    if w>2: t[0,:]=4
    if w>3: t[-1,:]=0
    if w>5:
        t[1,:h//2]=3
        t[-2,h//2:]=7
        t[0,1:1+h//3]=5
    if i in (292,293,314,315,367,376):
        r=np.minimum.reduce([v,u,w-1-v,h-1-u])
        t[:]=0
        t[r==0]=3
        t[(r==0)&(u<h*.49)]=5
        t[r==1]=7
        t[r==2]=1
    if name=='Reliquary_spear' and w>=3:
        t[1,1:h-1]=5
    return physical(ROCK,b.tone,[122,125,127,129,131,132,134,126])

# One drawing in blade space, sampled on the keel, ridges and interlace returns.
# Each row gives the lateral drift of the grain in quarter-BB steps.
def bend(t,points):
    t=np.clip(t,0,len(points)-1.00001)
    i=t.astype(int)
    u=t-i
    a,b,c,d=(np.take(points,i+k,mode='clip') for k in (-1,0,1,2))
    return b+.5*u*((c-a)+u*((2*a-5*b+4*c-d)+u*(3*(b-c)+d-a)))

def damascus(p):
    x,y,z=np.moveaxis(p,-1,0)
    # Ease the old river into the shoulder over a 15% longer run.
    v=(ROOT_Y+(y-ROOT_Y)/1.15)*4
    u=x*4+np.clip(1-abs(z),0,1)*np.sign(x)*2
    # Two folds squeeze around the dark island below the upper fork.
    v=v+bend((u+16)/4,[1,3,1,-3,-5,-2,4,6,4,3])
    q=u-bend(v/5,[0,1,2,1,-2,-4,-2,2,3.3,1.6,-1.3,-2.2,1,4,3.3,0,-3,-1,2,1,0])
    b=v+bend((q+20)/4,[1,4,1,-3,-1,4,2,-4,-5,0,4,2])
    q-=bend(b/4,[0,0,1,-1,0,1,-.1,1.8,1.1,-1.8,-1,1,1.25,-1,-1.1,1,2,-.6,0,1,1.9,-.8,-1,0,0])
    paths=np.array([-18,-13.9,-10.3,-6.85,-2.4,1.3,5.73,9.22,13.93,17.6])
    branch=np.searchsorted((paths[:-1]+paths[1:])*.5,q)
    pressure=bend((b+branch*1.45)/7,[.48,.7,.53,.8,1,.78,1.32,.84,1.03,1.26,.85,1,.55,.78,.56,.59])
    width=np.take([.52,.69,.78,.61,.92,.84,.58,.66,.83,.58],branch)*pressure
    delta=q-paths[branch]
    vein=np.abs(delta)/width
    violet=np.isin(branch,[1,3,6,8])
    bright=np.interp(b-.62*q,[0,15,21,27,32,37,41,48,52,57,65,70,75,81,94],
                     [0,.1,.3,.9,1.6,3.4,2,2.8,4.2,2.2,3.7,2.6,3,1.5,.3])
    bright+=np.take([-.7,.3,-.37,.24,.33,.49,0,-.7,.05,-.6],branch)-1.53*vein
    lit=np.clip(np.rint(bright),0,4).astype(int)
    color=np.where(violet,np.take([11,11,12,13,14],lit),np.take([15,15,16,17,18],lit))
    crown=(b>57)&(b<78)&np.isin(branch,[2,4,7])
    color[((bright>3.68)|(crown&(bright>2.78)))&(vein<.59)&~violet]=19
    # A reflected blue lip and a nearly black cut on the opposite bank.
    stone=np.select([delta<-1.8,delta>1.47,violet&(delta>0)],[7,9,10],default=8)
    code=np.where((vein<1)&(y>ROOT_Y)&(y<END_Y),color,stone)
    # A silver breaking crest travels up the narrow return beside the rim.
    # The violet echo dies underneath the last porcelain crossing.
    shoulder=(y>18.65)&(y<END_Y)&(x>.5)
    if shoulder.any():
        path=bend((y-18.65)/.85,[1.34,1.85,2.22,2.16,1.61,1.21,1.73,2.33,2.13,1.84])
        d=x-path
        shoulder_light=np.interp(y,[18.65,19.85,21,21.6,22.35,23.6,24.6,26.275],
                                 [1,2,3.8,4,2,3.3,1.7,.1])-abs(d)*3
        lip=np.take([15,16,17,18,19],np.rint(shoulder_light).clip(0,4).astype(int))
        secondary=(abs(d+.835)<.19)&(y<23.1)
        code=np.where(shoulder,np.where(abs(d)<.29,lip,np.where(secondary,12,stone)),code)
    # Assign phase to *clusters* so moving highlights never leave loose pixels.
    return code.astype(np.uint8),np.floor((b-.53*q)/6).astype(int)

def crystal(i,side,b):
    p,_=surface(i,side,b)
    if i in CORE:
        t,phase=damascus(p)
        # A pressure cut at the narrowest point preserves both banks of a fissure.
        # Cluster each bank independently, so a clipped lip cannot turn into
        # matrix or reopen a diagonal hole in the binary emission mask.
        sewn=(t>10).astype(np.uint8)
        ink.cluster(sewn,sewn)
        for r,c in zip(*np.nonzero(sewn!=(t>10))):
            peers=[q for q in ink.neighbors(r,c,b.h,b.w) if (t[q]>10)==sewn[r,c]]
            t[r,c]=t[peers[0]] if peers else (15 if sewn[r,c] else 8)
        for _ in range(8):
            for r,c in zip(*np.nonzero(ink.checker(t))):
                t[r,c]=t[r,c+1]
            solo=ink.singles(t)
            if not solo.any(): break
            for r,c in zip(*np.nonzero(solo)):
                peers=[q for q in ink.neighbors(r,c,b.h,b.w) if sewn[q]==sewn[r,c]]
                t[r,c]=t[min(peers,key=lambda q:abs(int(t[q])-int(t[r,c])))]
    elif i in SWEEP:
        t=np.where(b.v<.45,19,18).astype(np.uint8)
        phase=np.zeros_like(t,int)
    else:
        # The pupil is four texels wide. Its outer, middle and inner diamonds
        # live on separate nested W1 solids; the highlight sits off centre.
        rim=np.minimum.reduce([b.x,b.y,b.w-1-b.x,b.h-1-b.y])
        t=np.full(rim.shape,15,np.uint8)
        if i in (295,317):
            t[:]=12
            t[b.v>.49]=16
            if side in ('south','north'):
                t[rim>=1]=19
                t[(rim==0)&(b.v<.3)]=14
        else:
            t[rim==0]=11
            t[(rim==0)&(b.v>.48)]=15
            t[rim==1]=11
            t[rim>1]=18
            if i in (368,377): t[rim>0]=18
        phase=np.zeros_like(t,int)
    ink.cluster(t,t)
    if not (t>10).any():
        return physical(ROCK,np.take(np.array([0,1,2,3],np.uint8),t-7),[122,125,127,129,131,132,134,126]),None
    # Each luminous patch has a single shade and a single delay. Repair endings
    # alongside the stroke instead of moving any colour onto the dark matrix.
    for _ in range(4):
        both=t.astype(int)*64+phase
        for r,c in zip(*np.nonzero(ink.singles(both))):
            peers=[j for j in ink.neighbors(r,c,b.h,b.w) if t[j]==t[r,c]]
            if peers: phase[r,c]=phase[peers[0]]
    height=np.take(np.array([128]*7+[128,129,131,129,125,125,126,127,124,125,126,127,129],np.uint8),t)
    tile=ink.channels(FLOW,t,height)
    data=[]
    for step in range(8):
        wave=.5+.5*np.cos(math.tau*(phase-step)/8)
        gain=(.56+.44*wave)*(.91+.09*math.cos(math.tau*step/8))
        if i in JEWELS: gain=.73+.14*wave
        if i in SWEEP: gain=np.ones_like(wave)
        light=np.rint(glass[t]*gain[...,None]).astype(np.uint8)
        light[t<=10]=0
        for attempt in range(6):
            checks=ink.checker(ink._rgb_key(light))|ink.checker(light.max(2))
            lone=ink.isolated(light)
            if not (checks.any() or lone.any()): break
            for r,c in zip(*np.nonzero(checks)):
                if t[r,c]>10 and t[r,c+1]>10: light[r,c]=light[r,c+1]
            for r,c in zip(*np.nonzero(lone)):
                peers=[j for j in ink.neighbors(r,c,b.h,b.w) if t[j]==t[r,c]]
                if peers: light[r,c]=light[peers[0]]
        data.append(light)
    tile.maps['emissive']=data[0]
    return tile,np.array(data)

def padded(a):
    return np.pad(a,[(PAD,PAD)]*2+[(0,0)]*(a.ndim-2),mode='edge')

def paint():
    fill=dict(albedo=[10,11,18,255],normal=[128,128,255],height=128,roughness=218,
              metallic=0,emissive=[0,0,0])
    atlas={k:np.full((N,N)+np.shape(c),c,np.uint8) for k,c in fill.items()}
    lights=np.zeros((8,F,F,3),np.uint8)
    uvs,tiles,sizes={},{},{}
    for i,s in enumerate(half):
        x,y,z=np.maximum(2,(8*s+.5).astype(int)).tolist()
        for key,dims in zip(fast.FACES,[(z,y),(z,y),(x,z),(x,z),(x,y),(x,y)]):
            sizes[i,key]=dims
    for live,limit in [(True,F),(False,N)]:
        x,y,shelf=0 if live else F,0,0
        for (i,side),(w,h) in sorted(sizes.items(),key=lambda it:-it[1][1]):
            if (i in ACTIVE)!=live: continue
            if x+w+5>limit:
                y+=shelf
                shelf=0
                x=F if not live and y<F else 0
            assert y+h+5<=limit,(limit,x,y,w,h)
            b=ink.Brush(w,h,side,i)
            if live:
                tile,strip=crystal(i,side,b)
                if strip is not None:
                    for j,m in enumerate(strip): lights[j,y:y+h+4,x:x+w+4]=padded(m)
            elif chips[i]<=3 and i not in (320,322):
                tile=ivory(i,side,b)
            else:
                tile=mineral(i,side,b)
            tiles[i,side]=tile
            for k,m in tile.maps.items(): atlas[k][y:y+h+4,x:x+w+4]=padded(m)
            rect=uvs[i,side]=[x+2,y+2,x+w+2,y+h+2]
            cubes[i]['faces'][side]=dict(texture=4 if live else 0,uv=rect,rotation=0)
            x+=w+5
            shelf=max(shelf,h+5)
    atlas['mer']=np.dstack([atlas['metallic'],atlas['emissive'].max(2),atlas['roughness']])
    return tiles,uvs,atlas,lights

# The grip is the only global pivot. Remex endpoints come from the two approved poses.
def new_group(name,pivot,children):
    bones[name]=dict(name=name,uuid=uid(name),origin=list(pivot),rotation=ZERO,visibility=True,export=True)
    return dict(uuid=uid(name),children=children,isOpen=False)

def feather(clip,j,f):
    if clip in (IDLE,BACK): return 0.,0.
    if clip==PULL:
        # A one-frame offset between neighbours, with pressure released at each catch.
        f=f-j
        stops=[(1,0),(3,.036),(6,.227),(8,.312),(10,.288),(12,.288),
               (19,.288),(21,.333),(25,.573),(27,.657),(29,.619),(31,.619),
               (37,.619),(39,.664),(43,.923),(45,1.012),(47,.989),(49,1)]
        a=np.interp(f,*np.array(stops).T)
        return a, np.interp(f,[0,5,10,19,24,29,37,42,47,49],[0,-.46,0,0,-.72,0,0,-1,0,0])
    if clip==HOLD:
        if f in (0,96): return 1.,0.
        envelope=math.sin(math.pi*f/96)**2
        return (1+.0045*math.sin(math.tau*f/48),
                envelope*(.224*math.sin(math.tau*f/6-.58*j)+.093*math.sin(math.tau*f/4+.68*j)))
    # After the hit the small vanes land first and the crown follows.
    t=f-.65*j
    progress=np.interp(t,[16,18,20,24,27,29,31,33],[1,.972,.805,.213,.027,0,.009,0])
    kick=np.interp(f,[0,7,11,12,14,16,19,23],[0,-.4,1.15,-1.48,.94,-.45,.28,0])
    return progress,kick

# Frame, hand X/Y/Z, then ZYX Euler angles in Blockbench's XYZ field order.
cleave=[(0,0,0,0,0,0,0),(4,-.7,.63,-.48,-4,-6,12),(7,-1.53,1.67,-.84,-10,-11,26),
        (8,-1.34,1.92,-.61,-9,-10,24),(9,-.51,1.67,-.1,-6,-8,9),
        (10,.58,.89,.72,-1,-3,-18),(11,1.92,-.02,1.26,3,1,-55),
        (12,3.23,-1.84,1.56,7,3,-99),(13,3.24,-1.87,1.56,7,3,-99.25),
        (14,3.03,-1.49,1.57,5,4,-96.2),(16,3.21,-1.67,1.16,6,6,-98.1),
        (18,3.09,-1.61,.85,5,6,-96),(21,2.68,-.91,.4,3,5,-87),
        (25,1.39,.44,.02,2,3,-55),(29,.11,.71,-.15,-2,-2,-17),
        (32,-.16,.28,-.1,-1,-1,1.6),(34,-.09,.07,0,0,0,2.48),
        (37,.02,-.04,0,0,0,-.38),(39,0,0,0,0,0,0)]

def hand(clip,f):
    if clip==CUT:
        return [np.interp(f,*np.array(cleave)[:,[0,i]].T) for i in range(1,7)]
    if clip==PULL:
        rock=np.interp(f,[0,3,8,12,18,22,27,30,36,40,45,48,52,55,58],
                       [0,-.4,1,.38,.65,.2,1.74,.82,1.1,.76,2.4,1,1.51,.24,0])
        return [-rock*.16,rock*.43,-rock*.08,-rock*.5,rock*.46,rock]
    beat=math.sin(math.tau*f/96) if 0<f<96 else 0
    if clip==BACK: return [-2,7,-3,-6+beat*.3,-14,136+beat*.25]
    if clip==HOLD: return [0,.108*beat,0,-.21*beat,.4*beat,.15*beat]
    return [0,.162*beat,0,.42*beat,-.63*beat,-.36*beat]

def wind(j,clip,f):
    # Fold the two concealed roots away before transporting them. At impact they
    # become a two-stroke four-point glint which skims the cutting edge.
    if clip==BACK: return ZERO,ZERO,ZERO
    if clip!=CUT or f<8 or f>19: return ZERO,ZERO,ONE
    if f in (8,19): return ZERO,ZERO,ZERO
    x,y,a=np.array([(4.6,27,4),(4.51,29,11),(4.1,31,14),(3.51,33,18),
                    (2.96,34.5,23),(2.38,35.8,27),(1.56,37.37,30),
                    (.67,38.91,34),(-.34,40.4,36),(-1.38,41.8,39)])[f-9]
    c=cubes[SWEEP[j]]
    offset=np.subtract((x,y,1.48+.09*j),c['origin'])
    angle=a+(74 if j else -10)-c['rotation'][2]
    amp=[0,.12,.47,1,.68,.39,.16,.07,0,0][f-9]
    size=np.divide([.29 if j else .23,1.97 if j else 5.51,.24],half[SWEEP[j]]*2)*amp
    return offset,(0,0,angle),size

def animate():
    nodes=project['outliner']
    wing=next(b['children'] for b in nodes if b['uuid']==bones['Nightwing']['uuid'])
    for j,i in enumerate(SWEEP):
        c=cubes[i]
        wing[wing.index(c['uuid'])]=new_group('Wind_glint_'+str(j+1),c['origin'],[c['uuid']])
    project['outliner']=[new_group('Two_hand_pivot',(0,-5.85,0),nodes)]
    project['groups']=list(bones.values())
    project['animations']=[]
    for clip,n in LENGTH.items():
        tracks={}
        def write(name,channel,f,value):
            tr=tracks.setdefault(bones[name]['uuid'],dict(type='bone',name=name,rotation_global=False,keyframes=[]))
            point=dict(zip('xyz',[str(round(float(x),8)) for x in value]))
            tr['keyframes'].append(dict(channel=channel,time=f/FPS,uuid=uid(f'{clip}/{name}/{channel}/{f}'),
                                        interpolation='linear',data_points=[point],color=-1))
        for f in range(n+1):
            root=hand(clip,f)
            write('Two_hand_pivot','position',f,root[:3])
            write('Two_hand_pivot','rotation',f,root[3:])
            for j,(part,track) in enumerate(w1.clips['charged_bristled'].items()):
                if clip in (IDLE,BACK) and f not in (0,n): continue
                power,angle=feather(clip,j,f)
                offset=np.array(fast.eval_channel(track['position'],0,ZERO))
                rotation=np.array(fast.eval_channel(track['rotation'],0,ZERO))
                write(part,'position',f,offset*power)
                write(part,'rotation',f,rotation*power+[0,0,angle])
            if f in (0,n) or (clip==CUT and 7<=f<=20):
                for j in (0,1):
                    for channel,value in zip(('position','rotation','scale'),wind(j,clip,f)):
                        write('Wind_glint_'+str(j+1),channel,f,value)
        project['animations'].append(dict(name=clip,uuid=uid(clip),length=n/FPS,snapping=FPS,
            loop='loop' if clip in (IDLE,HOLD,BACK) else 'hold',animators=tracks))

def save_maps(atlas,lights):
    for key,a in atlas.items():
        ink.save_channel(TEX/(key+'.png'),key,a)
    strips={}
    for key,a in atlas.items():
        frames=np.repeat(a[None,:F,:F],8,axis=0)
        if key=='emissive': frames=lights
        if key=='mer': frames[...,1]=lights.max(3)
        if key=='albedo':
            # BB's emissive mode uses inverse alpha. Matrix pixels remain opaque.
            live=lights.any(3)
            frames[live,:3]=lights[live]
            frames[live,3]=32
        strips[key]=frames.reshape((F*8,F)+a.shape[2:])
        ink.save_channel(TEX/(key+'_anim.png'),key,strips[key])

def package():
    project.update(name='Blazing Orian · V3.5',model_identifier='zohshia_gs',
                   resolution=dict(width=N,height=N),textures=[],texture_groups=[])
    for group,w,count in [('Alabaster • Nightwing',N,1),('Wylk • Damascus',F,8)]:
        project['texture_groups'].append(dict(name=group,uuid=uid(group),is_material=True))
        for ch in ('albedo','normal','height','mer'):
            filename=ch+('_anim' if count>1 else '')+'.png'
            data=base64.b64encode((TEX/filename).read_bytes()).decode()
            glow=count==8 and ch=='albedo'
            project['textures'].append(dict(name=filename,uuid=uid(filename),group=uid(group),
                id=str(len(project['textures'])),path='',mode='bitmap',internal=True,visible=True,
                file_format='png',source='data:image/png;base64,'+data,width=w,height=w*count,
                uv_width=w,uv_height=w,render_mode='emissive' if glow else 'default',
                pbr_channel='color' if ch=='albedo' else ch,fps=HZ,frame_time=2,
                frame_interpolate=False,frame_order_type='loop'))
    payload=json.dumps(project,ensure_ascii=False,separators=(',',':')).encode()
    for path in (FINAL,ALIAS): path.write_bytes(payload)
    return fast.BBScene(FINAL)

def read_maps():
    keys=(*ink.CHANNELS,'mer')
    def read(name): return np.asarray(Image.open(TEX/(name+'.png')))
    return {k:read(k) for k in keys},{k:np.stack(np.split(read(k+'_anim'),8)) for k in keys}

def stage_maps(atlas,strips,f):
    frame=(f*HZ//FPS)%8
    m=atlas.copy()
    m['emissive']=atlas['emissive'].copy()
    m['emissive'][:F,:F]=strips['emissive'][frame]
    return m

def camera_mesh(scene,clip,f,pitch,yaw,roll):
    raw,_=scene.collect_quads(clip,f/FPS)
    turn=fast.matrix_zyx(pitch,0,roll)@fast.matrix_zyx(0,yaw,0)
    return [(points@turn.T,uv,idx) for points,uv,idx in raw],turn

def visible_energy(scene,atlas,strips,clip,f):
    q,_=camera_mesh(scene,clip,f,0,0,0)
    mat=np.diag([24.,-24.,1.])
    _,hits=ggx.raster(q,(mat,np.array([384,1370,0.])),768,1920)
    u,v=hits[:,3:5].astype(int).T
    rgb=stage_maps(atlas,strips,f)['emissive'][v,u]
    return round(float(((rgb/255.)**2.2).sum()/576),4)

def validate(scene,tiles,uvs,atlas,strips):
    report=ink.audit_deai_textures(tiles,uvs=uvs,atlas=atlas)
    assert np.array_equal(atlas['mer'],np.dstack([atlas['metallic'],atlas['emissive'].max(2),atlas['roughness']]))
    # Test both the physical frames and the unpadded islands. The coloured
    # material inside BB and the RGB emission-only map have different semantics.
    allowed=np.zeros((N,N),bool)
    for k,t in tiles.items():
        if t.material!=FLOW: continue
        x,y,r,b=uvs[k]
        live=t.maps['albedo'][...,:3].max(2)>=75
        allowed[y-2:b+2,x-2:r+2]=padded(live)
    leaks=[int(np.count_nonzero(atlas['emissive'][~allowed]))]
    for j in range(8):
        em=strips['emissive'][j]
        leaks.append(int(np.count_nonzero(em[~allowed[:F,:F]])))
        assert np.array_equal(em.max(2),strips['mer'][j,:,:,1])
        assert np.array_equal(strips['albedo'][j,:,:,3]<255,em.any(2))
        for ch,strip in strips.items():
            a=strip[j]
            assert ink.pixel_defects(a,ch)==(0,0),(j,ch,'strip',ink.pixel_defects(a,ch))
        for k,(x,y,r,b) in uvs.items():
            if k[0] not in ACTIVE: continue
            for ch in ('emissive','mer','albedo'):
                errors=ink.pixel_defects(strips[ch][j,y:b,x:r],ch)
                assert errors==(0,0),(k,j,ch,errors)
    assert not any(leaks),leaks
    fields=['uuid','name','type','origin','rotation','from','to']
    parts=list(scene.elements.values())
    meshes=sum(c['type']=='mesh' for c in scene.bb['elements'])
    minimum=round(min(float(min(np.subtract(c['to'],c['from']))) for c in parts),6)
    identical=FINAL.read_bytes()==ALIAS.read_bytes()
    assert identical and len(parts)==len(scene.bb['elements'])<=430 and not meshes and minimum>=.26
    unchanged=sum(all(c[k]==base[k] for k in fields) for c,base in zip(parts,w1.elements.values()))
    for i,c in enumerate(parts):
        assert all(c[k]==cubes[i][k] for k in fields)
        for side,face in c['faces'].items():
            assert face['uv']==uvs[i,side] and face['texture']==(4 if i in ACTIVE else 0)
    # The outliner interleaves each new solid with its parent feather. Compare
    # in that same order, including the two nested glint controls.
    indices={c['uuid']:i for i,c in enumerate(parts)}
    def flatten(tree):
        for node in tree:
            if isinstance(node,str): yield indices[node]
            else: yield from flatten(node['children'])
    order=list(flatten(scene.bb['outliner']))
    assert sorted(order)==list(range(len(parts)))
    def vertices(clip,f): return scene.collect_quads(clip,f/FPS)[1]
    pairs=[(IDLE,IDLE),(IDLE,PULL),(PULL,HOLD),(HOLD,HOLD),(HOLD,CUT),(CUT,IDLE),(BACK,BACK)]
    joins={a+' -> '+b:float(np.max(abs(vertices(a,LENGTH[a])-vertices(b,0)))) for a,b in pairs}
    lock={clip:float(np.max(abs(vertices(clip,0)-POSES[j][order].reshape(-1,3)))) for j,clip in enumerate((IDLE,HOLD))}
    assert max(joins.values())<=1e-6 and max(lock.values())<=1e-6
    assert all(n*HZ//FPS%8==0 for n in LENGTH.values())
    power=[visible_energy(scene,atlas,strips,PULL,f) for f in [0,19,38,58]]
    print('Visible light, folded to III',power,flush=True)
    assert np.all(np.diff(power)>0),power
    report.update(version='3.5',byte_identical_models=identical,cubes=len(parts),meshes=meshes,
        min_dimension_BB=minimum,unchanged_W1_cubes=unchanged,pose_roundtrip_error_BB=lock,
        damascus=dict(start_BB=ROOT_Y,v3_end_BB=OLD_END,end_BB=END_Y,extension_pct=15),
        padding_px=PAD,px_per_BB=4,emission_leaks=sum(leaks),bones=len(scene.groups),
        flipbook=dict(frames=8,fps=HZ,size=F,checkers=0,orphans=0,emission_leaks=leaks[1:],
                      charge_frames=[0,19,38,58],visible_RGB_linear_sum_BB2=power),
        motion=dict(fps=FPS,end_frames=LENGTH,joins_BB=joins,max_error_BB=max(joins.values()),
                    impact=12,feather_cascade_frames=8,back_glint_scale=ZERO))
    (OUT/'deai_metrics.json').write_text(json.dumps(report,indent=2)+'\n')
    print('Audit clean',report['faces'],'faces, maximum join error',max(joins.values()),'BB',flush=True)

def build():
    tiles,uvs,atlas,lights=paint()
    animate()
    save_maps(atlas,lights)
    scene=package()
    atlas,strips=read_maps()
    validate(scene,tiles,uvs,atlas,strips)
    return scene,atlas,strips

# GGX proof from saved faces, embedded animation and reloaded six-channel maps.
def cavity(mask,hits,scale):
    # Sample neighbours above the tangent plane in BB space. Grazing relief
    # under a crossing darkens the bed while the elevated ribs stay bright.
    depth=np.full(mask.shape,-1e3,np.float32)
    depth[mask]=hits[:,2]
    y,x=np.nonzero(mask)
    shade=np.zeros(len(x),np.float32)
    for j in range(15):
        r=(.16,.41,.92)[j%3]
        a=j*2.39996
        dx,dy=round(scale*r*math.cos(a)),round(scale*r*math.sin(a))
        dz=depth[(y+dy).clip(0,mask.shape[0]-1),(x+dx).clip(0,mask.shape[1]-1)]-hits[:,2]
        rise=(dx*hits[:,11]-dy*hits[:,12])/scale+dz*hits[:,13]
        shade+=(rise/np.sqrt(r*r+dz*dz)-.07).clip(0,1)*(1-abs(dz)*.24).clip(0,1)
    return (1.025-.086*shade).clip(.48,1.)[:,None]

class Studio:
    def __init__(self,scene,atlas,strips):
        self.scene,self.atlas,self.strips=scene,atlas,strips

    def view(self,w,h,clip=IDLE,f=0,yaw=0,pitch=0,roll=0,focus=None,span=None,
             margin=1.105,hero=False,layers=False,ss=1):
        w,h=w*ss,h*ss
        q,turn=camera_mesh(self.scene,clip,f,pitch,yaw,roll)
        if focus is None:
            cam=ggx.camera([0,0,1],q,w,h,margin)
        else:
            mat=np.diag([h/span,-h/span,1.])
            cam=(mat,np.array([w/2,h/2,0])-np.array(focus)@turn.T@mat)
        scale=cam[0][0,0]
        proj=np.array([k[0] for k in q])@cam[0]+cam[1]
        visible=((proj[:,:,:2].max(1)>0)&(proj[:,:,:2].min(1)<[w,h])).all(1)
        mask,hits=ggx.raster([piece for piece,use in zip(q,visible) if use],cam,w,h)
        m=stage_maps(self.atlas,self.strips,f)
        x,y=hits[:,3:5].astype(int).T
        def finish(pixels):
            im=Image.fromarray(np.rint(pixels.clip(0,255)).astype(np.uint8))
            return im.resize((w//ss,h//ss),Image.Resampling.LANCZOS) if ss>1 else im
        if layers:
            maps={}
            for channel in ink.CHANNELS:
                paper=np.full((h,w,3),[30,37,57],np.uint8)
                color=m[channel][y,x].astype(float)
                if channel=='height': color=128+(color-128)*14
                paper[mask]=np.clip(color[:,:3] if color.ndim==2 else color[:,None],0,255)
                maps[channel]=finish(paper)
            return maps
        colors=[]
        contact=cavity(mask,hits,scale)
        for start in range(0,len(hits),265000):
            batch=hits[start:start+265000]
            rgb,light=ggx.shade(q,batch,np.array([0,0,1]),m,np.array([0,0,99999]))
            px,py=batch[:,3:5].astype(int).T
            n=batch[:,11:]
            base=(m['albedo'][py,px,:3]/255)**2.2
            side=ggx.dot(n,ggx.unit(np.array([.82,.33,.67])))
            back=ggx.dot(n,ggx.unit(np.array([-.92,.05,.34])))
            # Softbox over the right quillons, steel-blue rim grazing the back.
            rgb=rgb*[.813,.806,.803]+side*base*[.55,.477,.39]+base*[.115,.101,.084]+back**4*[.025,.036,.078]
            rgb+=side**4*[.008,.011,.021]+light*.24
            rgb*=np.where(light.any(1)[:,None],1.,contact[start:start+len(batch)])
            white=np.maximum(rgb-.603,0.)
            rgb=np.minimum(rgb,.603)+.397*white/(white+.397)
            colors.append(255*np.where(rgb<.0031308,12.92*rgb,1.055*rgb**(1/2.4)-.055))
        yy,xx=np.ogrid[:h,:w]
        u,v=xx.astype('f')/w-.5,yy.astype('f')/h-.5
        if hero:
            pool=np.exp(-4.7*((u+.028)**2+(v+.035)**2))
            return_light=np.exp(-7.6*((u-.29)**2+(v-.31)**2))
            haze=.89*pool+.41*return_light
        else:
            haze=np.exp(-3.3*(u*u+.81*v*v))
        paper=np.array([12,16,29],dtype='f')+haze[...,None]*np.array([63,71,90],dtype='f')
        paper[mask]=np.vstack(colors)
        # Bloom uses the actual light buffer, including its black matrix.
        glow=np.zeros((h,w),np.uint8)
        glow[mask]=m['emissive'][y,x,2]
        for radius,gain in [(.255,.34),(1.19,.24),(3.3,.116 if hero else .05)]:
            aura=np.asarray(Image.fromarray(glow).filter(ImageFilter.GaussianBlur(radius*scale)))
            paper+=aura[...,None]*np.array([.235,.429,1.],dtype='f')*gain
        return finish(paper)

# Three matching exhibition plates. All views are rendered from the saved model.
PAPER,IVORY,BLUE,FAINT='#0f1422','#f7f3e9','#a9c4fc','#bac5df'
def label(page,x,y,text,size,color=IVORY,font='Avenir Next',index=2,anchor='lm'):
    try:
        face=ImageFont.truetype('/System/Library/Fonts/'+font+'.ttc',size,index)
    except OSError:
        face=ImageFont.truetype('DejaVuSerif.ttf' if 'Baskerville' in font else 'DejaVuSans.ttf',size)
    ImageDraw.Draw(page).text((x,y),text,font=face,anchor=anchor,fill=color)

def sheet(w,h,title,legend):
    page=Image.new('RGB',(w,h),PAPER)
    draw=ImageDraw.Draw(page)
    label(page,54,46,'10    /    Z O H   S H I A      ·      G R E A T   S W O R D',22,BLUE)
    label(page,52,110,title,72,IVORY,'Supplemental/Baskerville',0)
    label(page,w-54,48,'BLAZING ORIAN    /    V3.5',24,IVORY,'Avenir Next',5,'rm')
    label(page,w-54,111,legend,26,FAINT,'Avenir Next',5,'rm')
    draw.line((54,156,w-54,156),fill='#57617c',width=2)
    return page

def place(page,im,x,y,k,title,detail=None):
    page.paste(im,(x,y))
    label(page,x,y+im.height+35,'%02d'%k,24,BLUE,'Menlo',0)
    label(page,x+56,y+im.height+35,title,28)
    if detail: label(page,x+im.width-2,y+im.height+35,detail,23,FAINT,'Menlo',0,'rm')

def showcase(st):
    page=sheet(3016,2224,'Blazing Orian','Carved ivory, volcanic glass and Wylk')
    # Keep the paired orthographic views the same size. The opposite view is turned in 3D.
    place(page,st.view(548,1934,ss=2),54,181,1,'Dormant','+Z')
    place(page,st.view(548,1934,yaw=180,ss=2),620,181,2,'Dormant','−Z')
    place(page,st.view(794,1934,HOLD,0,-28,10,-25,margin=1.10,ss=2),1186,181,3,'Level III   /   Bristled','3/4')
    place(page,st.view(964,534,HOLD,0,16,6,-82,(-.65,16.43,0),13.6,ss=2),
          1998,181,4,'Damascus currents and woven shell')
    place(page,st.view(964,721,IDLE,0,14,5,-12,(-1.44,-.46,0),25.86,ss=2),
          1998,801,5,'Wing guard, recessed eye and spiral cage')
    place(page,st.view(964,510,IDLE,0,-49,8,-118,(-4.99,39.6,0),14.67,ss=2),
          1998,1605,6,'Hawk beak and spine')
    page.save(OUT/'showcase_sheet.png')

def sequence(st):
    page=sheet(3348,1448,'Charge and release','24 fps     /     Nine feathers in sequence')
    moments=[(IDLE,0,'Dormant'),(PULL,19,'Level I'),(PULL,38,'Level II'),(PULL,58,'Level III'),
             (CUT,12,'TCS impact'),(CUT,39,'Retracted')]
    x=54
    for j,(clip,f,caption) in enumerate(moments):
        if clip==CUT and f==12:
            # Keep the glint in frame across the full stroke, with the camera banked.
            w=846
            im=st.view(w,1144,clip,f,11,6,-46,margin=1.095,ss=2)
        else:
            w=462
            im=st.view(w,1144,clip,f,12,3,0,(-2.65,14,0),75.4,ss=2)
        place(page,im,x,181,j+1,caption,'F%02d'%f)
        x+=w+16
    page.save(OUT/'morph_strip.png')

def channels(st):
    page=sheet(2808,1630,'Material study','4 px / BB     ·     2 px extrusion     ·     8 frames at 10 fps')
    # Frame every pass identically. The height midtone is 128, expanded for inspection.
    layers=st.view(1332,382,HOLD,0,11,6,-86,margin=1.08,layers=True,ss=2)
    for j,(key,title,tag) in enumerate([('albedo','Albedo','sRGB'),('normal','Normal','+Y'),
            ('height','Height','14× contrast'),('roughness','Roughness','linear'),
            ('metallic','Metallic','linear'),('emissive','Emissive','RGB / 000 ms')]):
        place(page,layers[key],54+(j%2)*1368,182+(j//2)*475,j+1,title,tag)
    page.save(OUT/'pbr_channels_sheet.png')

def gallery(st):
    sequence(st)
    print('Motion strip ready',flush=True)
    showcase(st)
    print('Showcase ready',flush=True)
    channels(st)
    print('Channels ready',flush=True)
    portrait=st.view(3360,4800,HOLD,0,25,10,23,hero=True,margin=1.085)
    portrait.resize((2688,3840),Image.Resampling.LANCZOS).save(OUT/'pbr_hero.png')

if __name__=='__main__':
    gallery(Studio(*build()))
