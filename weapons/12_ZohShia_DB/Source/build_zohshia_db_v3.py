#!/usr/bin/env python3
"""Blazing Liel • V3.5. Run /usr/bin/python3 -B Source/build_zohshia_db_v3.py."""
import base64, copy, json, math, sys, uuid
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE/'_inputs'))
import deai_mc_tex as ink
import preview_bbmodel_fast as fast
import preview_pbr as ggx

TEX, ART = BASE/'Textures', BASE/'Preview'
MODEL = BASE/'Model/ZohShia_DB.bbmodel'
w1 = fast.BBScene(BASE/'Model/ZohShia_DB_W1.bbmodel')
project = copy.deepcopy(w1.bb)
cubes, bones, tree = [project[k] for k in ['elements','groups','outliner']]
# Preserve the two upper helices, including the first full turn above the windows.
# Recut the first 14 links on each side as crossing over-and-under porcelain bands.
def uid(s): return str(uuid.uuid5(uuid.NAMESPACE_URL,'Liel/3/'+s))
def nest(parent,name,pivot,children):
    bones.append(dict(name=name,uuid=uid(name),origin=list(pivot),rotation=[0,0,0],visibility=True,export=True))
    parent.append(dict(uuid=uid(name),children=children,isOpen=False))

def cut(cube,label,center,size,rot,chip):
    mid,half=np.array(center),np.array(size)/2
    def vec(a): return np.round(a,5).tolist()
    cube.update(name=label,origin=vec(mid),to=vec(mid+half),rotation=vec(rot),box_uv=False,
                autouv=0,visibility=True,faces={s:dict(uv=[3+16*chip,3,0,0]) for s in fast.FACES})
    cube['from']=vec(mid-half)
    return cube['uuid']

def blank(label):
    cubes.append(dict(type='cube',uuid=uid(f'3.5/{label}/{len(cubes)}')))
    return cubes[-1]

def carve(part,label,a,b,width,depth,f,chip=0,original=None):
    a,b=np.array(a),np.array(b)
    v=ggx.unit(b-a)
    u=ggx.unit(np.cross(v,[0,0,f]))
    m=np.column_stack((u,v,np.cross(u,v)))
    angles=np.degrees([math.atan2(m[2,1],m[2,2]),math.asin(-m[2,0]),math.atan2(m[1,0],m[0,0])])
    key=cut(original if original else blank(label),label,(a+b)/2+[5.5,0,0],
            (width,np.linalg.norm(b-a)+.144,depth),angles,chip)
    part.append(key)

def lower_lance():
    parent=tree[0]['children']
    links={c['uuid']:c for c in cubes if c['name']=='twisted ivory' and c['origin'][1]<20.3}
    for node in parent:
        node['children']=[k for k in node['children'] if k not in links]
    reuse=iter(links.values())
    ribs,rims,core=[],[],[]
    for part,name in [(ribs,'porcelain_tracery'),(rims,'lancet_edges'),(core,'frost_crystal')]:
        nest(parent,name,[5.5,10,0],part)
    for s in [-1,1]:
        outline=[(1.46,9.13),(2.37,11.66),(2.12,13.46),(1.70,16.47),(1.24,18.66),(.89,20.49)]
        for j,((x,y),(u,v)) in enumerate(zip(outline,outline[1:])):
            carve(rims,'lancet edge',(s*x,y,0),(s*u,v,0),[.85,.82,.7,.55,.4][j],
                  [1.32,1.25,1.03,.82,.62][j],1,2)
        for f in [-1,1]:
            lean=s*f
            points=[(1.51,9.21,.78),(.02,10.53,1.24+.14*lean),(-1.94,12.69,.66),
                    (-1.12,13.75,.99),(.02,14.84,1.10-.15*lean),(1.49,16.67,.58),
                    (.01,18.65,.88+.12*lean),(-.90,20.42,.22)]
            arc=np.array(points)*[s,1,f]
            for j,(a,b) in enumerate(zip(arc,arc[1:])):
                w=[.82,.67,.62,.62,.58,.51,.53][j]
                carve(ribs,'crossing ribbon',a,b,w+(j in (2,3,6))*.08,.41 if j<4 else .36,
                      f,0 if lean==1 else 1,next(reuse))
            # A continuous bright lip and a darker undercut along each cutting edge.
            rail=np.array([(1.21,9.19,.78),(2.20,11.62,.73),(1.91,13.62,.67),
                           (1.51,16.39,.58),(1.14,18.71,.44),(.91,20.15,.31)])*[s,1,f]
            for a,b,w in zip(rail,rail[1:],[.66,.57,.48,.42,.32]):
                carve(rims,'ivory lip',a,b,w,.38,f,0)
            root=np.array([(.41,9.66,1.16),(1.62,10.97,1.02),(2.14,12.16,.68)])*[s,1,f]
            for a,b,w in zip(root,root[1:],[.48,.31]):
                carve(rims,'wing return',a,b,w,.32,f,1)
        # Paired, shallow ice facets hug the central spine behind the filigree.
        crystal=[(.20,10.63),(.51,12.37),(.23,14.84),(.39,16.52),(.11,18.89)]
        for j,((x,y),(u,v)) in enumerate(zip(crystal,crystal[1:])):
            carve(core,'ice facet',(x*s,y,0),(u*s,v,0),[.52,.46,.36,.30][j],
                  [.76,.71,.62,.54][j],1,2)
    assert next(reuse,None) is None
    return set(links)
recut=lower_lance()

# Three widths follow the taper of the stiletto. Auxiliary inlays sit inside the
# tang in Edit mode. Each pair grows along the same axis as its original bezel.
panes=[(10.24,17.74,1.50,12,60),(17.74,25.24,1.25,10,60),(25.24,29.24,.75,6,32)]
extra={}
for j in [1,2]:
    for face in [-1,1]:
        extra[len(cubes)]=(j,face)
        cut(blank('fault'),'fault',[-5.5,2.7+j*1.17,face*.19],[.52,.52,.30],[0,0,45],2)
def vertices(c):
    d=np.array(c['to'])-c['from']
    offsets=np.array([[((i>>k)&1)-.5 for k in range(3)] for i in range(8)])*d
    return offsets@fast.matrix_zyx(*c['rotation']).T+c['origin']

ids = {c['uuid']:i for i,c in enumerate(cubes)}
names = [c['name'] for c in cubes]
centers = np.array([c['origin'] for c in cubes])
sizes = np.array([np.subtract(c['to'],c['from']) for c in cubes])
corners = np.array([vertices(c) for c in cubes])
axes = ggx.unit(corners[:,[1,2,4]]-corners[:,0:1])
sides = np.sign(centers[:,0])
RIGHT, LEFT = 'blade_right_root','blade_left_root'
LOCK,DRAW,REST,FIRE,PEAK = 'combined_sheathed','unsheathe_split','dual_wield_idle','demon_mode_ignite','demon_mode_loop'
DUR = {LOCK:48,DRAW:60,REST:96,FIRE:20,PEAK:96}
FPS,HZ,N,F,PAD = 24,10,640,192,2
ZERO, ONE = (0,0,0),(1,1,1)
fx, pupils = {}, {}
for root in tree:
    for node in root['children']:
        if node['uuid'] not in w1.groups or not w1.groups[node['uuid']]['name'].endswith('reliquary'): continue
        entries=node['children']
        for face in [-1,1]:
            batch=[ids[k] for k in entries if isinstance(k,str) and face*centers[ids[k],2]>0]
            for label in ['bezel','crystal heart','crystal facet']:
                selected=[i for i in batch if names[i]==label]
                i=selected[0]
                keys=[cubes[j]['uuid'] for j in selected]
                for k in keys: entries.remove(k)
                right=sides[i]>0
                suffix=('right_' if right else 'left_')+('front' if face==1 else 'back')
                if label=='crystal facet':
                    pupils['iris_'+suffix]=face
                    nest(entries,'iris_'+suffix,[5.5*sides[i],8.58,1.15*face],keys)
                    continue
                pivot=centers[i].copy()
                eye=label=='crystal heart'
                name=('fx_eye_' if eye else 'fx_seam_')+suffix
                fx[i]=(name,eye,right,face)
                inner=[]
                nest(entries,name,pivot,inner)
                if eye:
                    inner.extend(keys)
                else:
                    nest(inner,'align_'+suffix,pivot,keys)

for i,(j,f) in extra.items():
    suffix=f'left_{j}_'+('front' if f>0 else 'back')
    name='fx_seam_'+suffix
    fx[i]=(name,False,False,f)
    inner=[]
    nest(tree[1]['children'],name,centers[i],inner)
    nest(inner,'align_'+suffix,centers[i],[cubes[i]['uuid']])

BONE, GLASS, HORN, GOLD, ICE, RED = ('alabaster_bone','volcanic_obsidian','obsidian_horn',
                                     'tarnished_gold','wylk_radiance','furnace_ember')
# Warm porcelain half-tones and smoked violet glints stay on the source response ramps.
def chips(material, hues, levels):
    r=ink.RECIPES[material]
    ink.RECIPES[material]=ink.Recipe(r.colors+' '+hues,r.roughness,r.metallic,r.limit,r.extra_steps+levels)
chips(BONE,'eae3d5 f4ecdb dcd6cf c2bed0 fff9e9 9795ae',(5,5,4,3,6,1))
chips(GLASS,'0b0a11 171421 2d283a 443c55 5f566f 252134',(0,1,2,3,4,2))
chips(ICE,'53668a 849cbe acc6df d0e4f9 f7fbff',(2,3,4,5,6))
chips(RED,'31050a 57060b 81090e ab0d0d d71511 f92e16 ff8036 fff1cf 0b0a11 171421 2d283a',(0,1,2,3,4,5,6,6,0,1,2))
# The dormant pupil is a non-emitting, cool lilac gemstone.
OPAL='dormant_wylk'
ink.RECIPES[OPAL]=ink.Recipe('241f41 443968 63588a 8b7eb0 aea7d7 d6d4ed f2edfe',(100,138),(0,0),90)
ink.RECIPES['pale_ice']=ink.Recipe('424769 575f84 7686a7 98accb b9cde3 d9ebf5 efedf2',(106,143),(0,0),85)
faces={}
for i,c in enumerate(cubes):
    for side,idx in fast.FACES.items():
        p,u,v,_=corners[i,list(idx)]
        chip=c['faces'][side]['uv']
        swatch=int(chip[0]//16+4*(chip[1]//16))
        w,h=[max(2,round(4*np.linalg.norm(d-p))) for d in (u,v)]
        live=False
        if i in fx:
            _,eye,right,f=fx[i]
            live=side==('south' if (f==1)==eye else 'north')
            if live:
                w,h=(5,5) if eye else (4,86) if right else panes[extra.get(i,(0,f))[0]][3:]
        faces[i,side]=(w,h,swatch,live)

# Sample the crossing shadows on the actual tilted planes. Adjacent turns share one grain.
radius=np.linalg.norm(sizes,axis=1)/2
near=[]
for i,c in enumerate(centers):
    js=np.flatnonzero((np.linalg.norm(centers-c,axis=1)<radius[i]+radius+.68)&(sides==sides[i]))
    near.append([j for j in js if i!=j and j not in fx and not
                 (names[i]==names[j] and names[i] in ['twisted ivory','flame','tongue','overwrap','primary','vault'])])
def coords(i,side,b):
    a,u,v,_=corners[i,list(fast.FACES[side])]
    return a+b.u[...,None]*(u-a)+b.v[...,None]*(v-a),ggx.unit(np.cross(v-a,u-a))
def shade_cut(i,side,b):
    j=np.array(near[i],int)
    if not len(j): return np.zeros_like(b.u)
    p,n=coords(i,side,b)
    delta=(p+.18*n).reshape(-1,1,3)-centers[j]
    d=np.abs(np.einsum('pji,jki->pjk',delta,axes[j]))-sizes[j]*.5
    dist=np.linalg.norm(d.clip(0),axis=2).min(1).reshape(b.u.shape)
    return np.interp(dist,[0,.07,.22,.43],[1,.87,.42,0])

def finish(mat,t):
    # Merge clipped chips into their nearest stroke, keeping the long faces calm.
    ramp=ink.RECIPES[mat].steps
    ink.cluster(t,t)
    values=ramp[t]
    mode=np.bincount(values.ravel()).argmax()
    if (np.abs(values-mode)<=1).mean()<.5:
        t[:]=np.clip(values,max(0,mode-1),min(6,mode+1))
        ink.cluster(t,t)
    if mat==BONE and ink._edge_test(ink.RECIPES[BONE].palette[t])[1]:
        t[np.isin(t,[5,6,12])]=9
        ink.cluster(t,t)
    relief=np.take(np.array([121,123,125,127,129,132,134],np.uint8),ramp[t])
    return ink.channels(mat,t,relief)

def ivory(i,side,b,swatch):
    name=names[i]
    a=b.tone
    t=a if b.h>=b.w else a.T
    if side in ('north','west'): t=t[:,::-1]
    h,w=t.shape
    if name=='ice facet' or (name=='keel' and centers[i,1]<15):
        a[:]=3 if side=='south' else 2
        t[:,0]=5 if side in ('south','north') else 3
        if w>1: t[h//2:,-1]=4
        return finish('pale_ice',a)
    if name=='twisted ivory':
        p,n=coords(i,side,b)
        y=p[...,1]
        # Sweep the chisel through successive cuboids instead of restarting it at every joint.
        if side=='south':
            a[:]=8 if swatch==0 else 4
            line=np.interp(y,[10,12,14,18,22,24,29,31,34,37],[.05,.18,.28,.13,.32,.45,.19,.21,.37,.12])
            a[b.u<line]=10
            a[b.u>line+.42]=9
            a[(b.u>line+.22)&(b.u<line+.46)]=9 if swatch==0 else 8
            a[b.u>.84]=3
            a[(y>18.4)&(y<20.7)&(b.u<.45)]=4
            for loc,size in [(10.6,2.25),(14.15,1.65),(19.75,2.7),(25.4,1.9),(30.1,1.35)]:
                along=(y-loc)/size
                blade=(along>0)&(along<1)
                a[blade&(b.u>.52-.23*along)&(b.u<.84-.23*along)]=11
                a[blade&(b.u>.23-.2*along)&(b.u<.52-.23*along)]=9
        elif side=='north':
            a[:]=2
            a[b.u<.39]=11
            a[(b.u>.5)&(y>24)]=3
        elif side in ('west','east'):
            a[:]=11 if side=='east' else 4
            a[(b.u<.48) if side=='east' else (b.u>.52)]=3
        else: a[:]=4 if side=='up' else 3
    else:
        bright=swatch<2 and side not in ('east','down')
        t[:]=8 if bright else 3
        if swatch==2: t[:]=11 if side!='down' else 2
        if w>=2:
            t[:,-1]=3 if bright else 2
            if side not in ('down','north'): t[:,0]=9 if bright else 4
        if w>=3 and h>=4:
            t[1:-1,1]=6 if bright else 4
            if w>=4: t[1:h//2+1,2]=10 if bright else 11
            if h>=6:
                # Paired cuts in a feather root, a hooked barb and a long unbroken lip.
                if name in ('primary','vault','rising quillon','ogive'):
                    t[1:3,-1]=11
                    t[h//2-1:h//2+1,-2]=3
                    t[h-3:h-1,1]=12 if bright else 8
                elif name in ('wing bone','mantle','secondary','counterwing','pinion'):
                    t[1:4,0]=4
                    t[2:4,1]=8
                    t[-3:,-1]=7
                    if w>4: t[-4:-2,2:4]=3
                elif name=='pommel': t[2:-1,1:3]=8
        if name in ('flame','tongue'):
            t[:,0]=9 if name=='flame' else 4
            t[:,-1]=4 if side!='north' else 3
        if name=='overwrap':
            a[:]=8 if side in ('south','north','up') else 3
            a[-1]=11
    if name not in ('flame','tongue','overwrap'):
        contact=shade_cut(i,side,b)
        for strength,code in [(0.28,3),(.53,2),(.78,1),(.96,0)]:
            a[(contact>strength)&(ink.RECIPES[BONE].steps[a]>code)]=code
    if name in ('crossing ribbon','ivory lip'):
        # Warm, uninterrupted front ridges, lavender in the carved returns.
        a[a==6]=9
        if side=='south':
            a[a==0]=2
            a[a==1]=3
    # White is a cut inside the face. Warm lip colours remain below the matte rim threshold.
    edge=np.zeros_like(a,bool)
    edge[[0,-1],:]=True
    edge[:,[0,-1]]=True
    for _ in range(3):
        a[edge & np.isin(a,[5,6,12])]=9
        ink.cluster(a,a)
    return finish(BONE,a)

def mineral(i,side,b):
    a=b.tone
    name=names[i]
    p,n=coords(i,side,b)
    x,y,z=p.transpose(2,0,1)
    x=x+5.5
    front=n[2]>0
    t=a if b.h>=b.w else a.T
    if side in ('north','west'): t=t[:,::-1]
    h,w=t.shape
    if name=='bezel' and sides[i]>0 and side in ('east','west'):
        t[:]=2
        t[:,0]=3
        return finish(BONE,a)
    if name=='ferrule':
        t[:]=2 if side!='down' else 1
        t[:,0]=4
        t[:h//2,0]=5
        if w>2: t[:,-1]=7
        return finish(GOLD,a)
    if name=='crystal facet' or (name=='seal' and sides[i]>0):
        a[:]=3 if n[1]<0 else 4
        if abs(n[2])>.65:
            a[:]=5 if n[0]*n[2]<0 else 3
            a[:b.h//2,:]=6 if n[0]*n[2]<0 else 4
        return finish(OPAL,a)
    if name in ('overwrap','tang','pommel inset','thorn'):
        if name=='thorn':
            t[:]=1 if abs(n[2])<.45 else 3
            t[:,0]=4 if n[0]<0 else 2
            t[-2:,0]=5
        elif name=='overwrap':
            t[:]=2
            t[:,-1]=1
            a[-1]=0
            if b.w>=4: a[0,:2]=3
        else:
            a[:]=1
            t[:,0]=2
        return finish(HORN,a)
    # Unbroken pitch-dark flats with a chipped bevel on the lit side only.
    a[:]=0
    if name=='black glass':
        width=np.interp(y,[9.4,11.6,14,21,26.5,28.8,31],[1.01,1.21,1.15,1,.83,.63,.15])
        u=np.abs(x)/width
        a[:]=8
        a[u<.47]=0
        if centers[i,1]>31: a[:]=3 if side in ('up','west') else 9
        a[(u>.55)&(x*z>0)]=1
        a[(u>.78)&(x*z>0)]=9
        if b.h>8:
            # A fracture starts under the throat, then fades before the point.
            cut=np.interp(y,[10,13.1,14.3,16,18,21,23.6,26,29],[.85,.6,.36,.53,.4,.6,.27,.46,.28])
            a[(u<cut+.13)&(u>cut-.08)&(x*z<0)]=2
            a[(y>16.7)&(y<20)&(x*z<0)&(u<.55)]=8
    elif name=='arris':
        t[:]=3 if n[0]*n[2]<0 else 1
        if abs(n[2])>.2:
            a[np.abs(x)<.19]=10 if n[0]*n[2]<0 else 9
            a[(np.abs(x)<.19)&(((y>12)&(y<14.8))|((y>21.2)&(y<23.8))|(y>27))]=11
            if n[0]*n[2]<0:
                a[(np.abs(x)<.16)&(((y>14)&(y<18.4))|((y>23.4)&(y<25.9)))]=5
            a[np.abs(x)>.29]=8
    elif name in ('long bevel','knapped edge'):
        t[:]=1 if abs(n[2])<.4 else (9 if n[0]*n[2]>0 else 2)
        if name=='long bevel' and side=='south':
            t[:,0]=11 if front==(centers[i,0]>-5.5) else 3
            a[((y>14.8)&(y<17.8))|((y>23.2)&(y<25.6))|(y>28.2)]=3
            a[((y>15.2)&(y<17.1))& (b.u<.52)]=11
            a[(y>19.4)&(y<21.9)]=1
        if name=='knapped edge' and abs(n[0])>.7: a[:]=3
    elif name=='well':
        t[:]=0
        t[:,0]=3
        if w>3: t[:,-1]=9
    else:
        t[:]=8
        t[:,0]=2
        if w>3: t[1:-1,1]=9
    return finish(GLASS,a)

# The centre cut is laid out from tip to guard. Each stroke specifies a run,
# its width and a secondary fracture. Leave obsidian shoulders between flares.
ICE_CUT=[(0,2,2),(4,1,2),(9,1,3),(14,2,3),(17,1,2),(19,1,1),(21,0,2),
         (24,1,2),(27,2,3),(30,2,2),(32,1,3),(36,1,2),(40,0,2)]
# A single drawing, root to tip, across the three decreasing face widths.
# Each control point specifies the transverse position, row and local aperture.
FAULT=[(5,0,3),(6,2,4),(4,6,3),(3,7,2),(6,9,3),(3,14,2),(5,13,2),
       (8,16,3),(7,20,4),(4,22,3),(6,22,2),(3,27,1),(6,29,2),
       (7,32,3),(5,34,2),(4,35,1),(7,36,2),(8,39,4),(5,43,3),
       (4,42,2),(3,46,2),(6,48,1),(5,51,2),(7,50,2),(8,55,3),
       (4,58,2),(5,61,2),(6,62,1),(4,66,2),(7,68,2),(5,72,1),(6,75,1)]
FORKS=[[(4,6),(7,5),(9,7),(11,9)],[(6,10),(3,11),(1,14),(1,16)],
       [(7,16),(10,14),(9,12)],[(7,19),(9,21),(9,24),(11,23)],
       [(4,22),(2,20),(0,21)],[(4,26),(2,26),(1,29)],
       [(6,32),(8,30),(10,31)],[(5,34),(2,33),(2,36)],
       [(7,40),(9,43),(8,44),(9,47)],[(4,43),(2,41),(1,42)],
       [(5,48),(8,47),(9,49)],[(6,52),(4,53),(2,52),(1,55)],
       [(6,57),(8,59),(8,61)],[(5,63),(7,64),(7,66)],[(6,69),(4,71)]]

def vein_drawing():
    heat=np.zeros((76,12),np.uint8)
    def stroke(points,branch):
        for a,b in zip(points,points[1:]):
            count=max(abs(b[0]-a[0]),abs(b[1]-a[1]))
            last=a[0]
            for x,y,w in np.rint(np.linspace(a,b,count+1)).astype(int):
                bridge=heat[y,min(last,x):max(last,x)+1]
                bridge[:]=np.maximum(bridge,1 if branch else 2)
                last=x
                start=x-w//2
                cut=heat[y,start:start+w]
                cut[:]=np.maximum(cut,1 if branch else 2)
                heat[y,x]=max(heat[y,x],1 if branch else 3+(w>=3))
    for line in FORKS:
        stroke([(x,y,1) for x,y in line],True)
    stroke(FAULT,False)
    # Heat collects inside the broader splinters and dies along the fine edges.
    for y,x,length in [(2,6,2),(8,5,2),(17,7,3),(21,5,2),(31,7,2),
                       (38,8,2),(41,6,2),(54,8,2),(58,4,2),(67,6,2)]:
        heat[y:y+length,x]=5
    # Join stepped corners horizontally before doubling the scanlines.
    for y in range(1,len(heat)):
        for x in range(1,12):
            prev,now=heat[y-1],heat[y]
            if (not prev[x])==(not now[x-1])!=(not now[x])==(not prev[x-1]):
                heat[y,x if not now[x] else x-1]=1
    return heat

FAULT_INK=vein_drawing()
def fracture(i,f):
    j=extra.get(i,(0,f))[0]
    _,_,_,w,h=panes[j]
    start=sum(p[4] for p in panes[:j])//2
    left=(12-w)//2
    level=FAULT_INK[start:start+h//2,left:left+w][::-1].copy()
    if f>0: level=level[:,::-1]
    # The recessed walls use the same near-black chips as the adjacent blade.
    wall=np.full(level.shape,16,np.uint8)
    wall[:,0]=17
    wall[:,-1]=15
    wall[level>0]=np.take([0,7,8,9,10,12],level[level>0])
    def paired(a):
        # A sharp bend can swap two neighbouring levels. Continue the warmer
        # chip across the elbow without moving either bank of the fissure.
        for y in range(1,len(a)):
            for x in range(1,w):
                if a[y-1,x-1]==a[y,x]!=a[y-1,x]==a[y,x-1]:
                    a[y,x]=a[y,x-1]
        return np.repeat(a,2,axis=0)
    t=paired(wall)
    tile=ink.channels(RED,t,paired(np.take(np.array([128,124,123,122,125,128],np.uint8),level)))
    palette=ink.RECIPES[RED].palette[7:15]
    pos=(start+np.arange(h//2)[::-1,None])/76
    frames=[]
    for k in range(8):
        wave=np.cos(math.tau*(k/8-.66*pos+.24))
        speed=np.cos(math.tau*(k/8-.32*pos+.12))
        hot=np.take([0,1,2,4,5,7],level)+np.rint(wave*1.56+speed*.34).astype(int)
        hot=np.where(level==1,np.clip(hot,0,3),np.clip(hot,0,7))
        lut=np.vstack([np.zeros((1,3),np.uint8),palette])
        values=paired(np.where(level==0,0,hot+1))
        frames.append(lut[values])
    vein=np.repeat(level>0,2,axis=0)
    assert all(np.array_equal(frame.any(2),vein) for frame in frames)
    tile.maps['emissive']=frames[0]
    return tile,frames

def live_ink(i,b):
    _,eye,right,f=fx[i]
    if not eye and not right: return fracture(i,f)
    mat=ICE if right else RED
    t=b.tone
    if eye:
        level=np.array([[1,2,2,1,1],[1,3,3,2,1],[2,4,4,2,1],[2,4,4,3,2],[1,1,3,3,2]])
        if f<0: level=level[:,::-1]
    else:
        drawing=ICE_CUT
        level=np.zeros((b.h//2,b.w),int)
        for j,(y,a,c) in enumerate(drawing):
            stop=drawing[j+1][0] if j+1<len(drawing) else len(level)
            level[y:stop,a:c+1]=2
            level[y:stop,(a+c)//2]=3
            if c-a>=2: level[y:stop,c]=1
        level[8:12,1]=4
        level[25:28,2]=4
        level[33:35,1]=4
        level=np.repeat(level,2,axis=0)
        if f<0: level=level[:,::-1]
    t[:]=np.take([7,8,9,10,11] if right else [7,8,9,10,12],level)
    tile=ink.channels(mat,t,(122+level*2).astype('uint8'))
    # A single travelling crest, staggered along the cut. Keep the tips of the
    # flame white-hot for one beat and its roots red even at maximum energy.
    pal=ink.RECIPES[mat].palette[7:]
    frames=[]
    for k in range(8):
        phase=0 if eye else (b.y//2)/(b.h//2)*.53
        pulse=np.cos(math.tau*(k/8+phase-.25))
        if right:
            index=np.clip(level-1+np.rint(pulse*.96).astype(int),0,4)
            rgb=pal[index]*(.88+.1*np.asarray(pulse)[...,None])
        else:
            index=np.clip(np.take([0,1,2,4,6],level)+np.rint(pulse*1.38).astype(int),0,7)
            rgb=pal[index]*(.92+.08*np.asarray(pulse)[...,None])
        rgb[level==0]=0
        rgb=np.rint(rgb).astype('uint8')
        if not eye:
            # At a bend, let the darker side of the cut run across the paired rows.
            for y,x in zip(*np.nonzero(ink.checker(ink._rgb_key(rgb)))):
                rgb[y-1:y+1,x:x+2]=rgb[y,x:x+2].min(0) if rgb[y,x:x+2].all() else rgb[y,x:x+2].max(0)
        frames.append(rgb)
    tile.maps['emissive']=frames[0]
    return tile,frames

def pad(a):
    return np.pad(a,[(PAD,PAD)]*2+[(0,0)]*(a.ndim-2),'edge')
def bake():
    defaults=dict(albedo=[24,22,36,255],normal=[128,128,255],height=128,
                  roughness=218,metallic=0,emissive=[0,0,0])
    atlas={k:np.full((N,N)+np.shape(v),v,np.uint8) for k,v in defaults.items()}
    light=np.zeros((8,F,F,3),np.uint8)
    tiles,uvs={},{}
    for animated,limit in ((True,F),(False,N)):
        x,y,row=0 if animated else F,0,0
        for (i,side),(w,h,chip,live) in sorted(faces.items(),key=lambda pair:-pair[1][1]):
            if live!=animated: continue
            if x+w+6>limit:
                y+=row
                row=0
                x=F if not animated and y<F else 0
            assert y+h+4<=limit,(i,side,y)
            b=ink.Brush(w,h,side,i)
            if live:
                tile,data=live_ink(i,b)
                for j,k in enumerate(data): light[j,y:y+h+4,x:x+w+4]=pad(k)
            elif names[i] in ('ferrule','crystal facet','tang','thorn','seal','socket','shoulder',
                               'bezel','well','crystal heart','pommel inset','long bevel','black glass',
                               'knapped edge','arris','fault') or (names[i]=='overwrap' and sides[i]>0):
                tile=mineral(i,side,b)
            else:
                tile=ivory(i,side,b,chip)
            uv=uvs[i,side]=[x+2,y+2,x+w+2,y+h+2]
            tiles[i,side]=tile
            cubes[i]['faces'][side]=dict(uv=uv,texture=4 if live else 0)
            for ch,a in tile.maps.items(): atlas[ch][y:y+h+4,x:x+w+4]=pad(a)
            x+=w+6
            row=max(row,h+6)
    atlas['mer']=np.dstack([atlas['metallic'],atlas['emissive'].max(2),atlas['roughness']])
    for key,a in atlas.items():
        ink.save_channel(TEX/(key+'.png'),key,a)
        strip=np.repeat(a[None,:F,:F],8,0)
        if key=='emissive': strip=light
        elif key=='mer': strip[...,1]=light.max(-1)
        elif key=='albedo':
            hit=light.any(-1)
            strip[hit,:3]=light[hit]
            strip[hit,3]=32
        ink.save_channel(TEX/(key+'_anim.png'),key,strip.reshape((F*8,F)+a.shape[2:]))
    return tiles,uvs

def audit(tiles,uvs):
    keys=(*ink.CHANNELS,'mer')
    atlas={k:np.asarray(Image.open(TEX/(k+'.png'))) for k in keys}
    strips={k:np.asarray(Image.open(TEX/(k+'_anim.png'))) for k in keys}
    metrics=ink.audit_deai_textures(tiles,uvs=uvs,atlas=atlas)
    allowed=np.zeros((N,N),bool)
    live=[]
    for face,t in tiles.items():
        x,y,r,b=uvs[face]
        if t.material in (ICE,RED):
            allowed[y-2:b+2,x-2:r+2]=True
            live.append((x,y,r,b))
    leaks=int(atlas['emissive'][~allowed].any(-1).sum())
    assert np.array_equal(atlas['mer'],np.dstack([atlas['metallic'],atlas['emissive'].max(2),atlas['roughness']]))
    for ch,a in strips.items():
        assert ink.pixel_defects(a,ch)==(0,0),(ch,ink.pixel_defects(a,ch))
    for j in range(8):
        m={k:v[F*j:F*(j+1)] for k,v in strips.items()}
        leaks+=int(m['emissive'][~allowed[:F,:F]].any(-1).sum())
        assert np.array_equal(m['albedo'][...,3]<255,m['emissive'].any(-1))
        assert np.array_equal(m['mer'][...,1],m['emissive'].max(2))
        for x,y,r,b in live:
            for ch,a in m.items():
                errors=ink.pixel_defects(a[y:b,x:r],ch)
                assert errors==(0,0),(j,x,y,ch,errors)
    assert not leaks
    metrics.update(emission_leaks=leaks,px_per_BB=4,padding_px=2,flipbook=dict(
                   frames=8,fps=HZ,size=F,emissive_faces=len(live),orphans=0,checkers=0))
    print('PBR audit',metrics['faces'],'faces',metrics['texels'],'texels',flush=True)
    return metrics,atlas,strips

# The rest and lock keys are read from the approved root and folding controls.
def w1key(name,channel,clip=LOCK):
    return tuple(fast.eval_channel(w1.clips[clip][name][channel],0,ZERO))
def curve(f,marks):
    """Ease to a held pose without overshooting a guard or switching coordinate spaces."""
    if f<=marks[0][0]: return np.array(marks[0][1],float)
    for (a,v),(b,w) in zip(marks,marks[1:]):
        if f<=b:
            u=(f-a)/(b-a)
            return np.array(v)+(np.subtract(w,v)*(u*u*(3-2*u)))
    return np.array(marks[-1][1],float)

# The first 22 frames are strictly coaxial. Move apart only after the point clears.
grip=np.r_[w1key(RIGHT,'position'),ZERO,w1key(LEFT,'position'),ZERO]
stand=np.zeros(12)
ready=np.array([.8,-.6,0, -3,7,-8,  -.8,4.15,0,  3,8,10])
draw=[(0,grip),(3,grip),(22,grip+[0,10,0,0,0,0, 0,-22.3,0,0,0,0]),
      (31,[1.4,10,0,0,0,0, -1.6,-22.335,.09,0,0,0]),
      (39,[3.9,5,-1,-4,11,-16, -4,-7,1,7,-17,23]),
      (49,[1.15,-.42,0,2,4,-4, -1,2.3,0,-2,-5,6]),(60,stand)]
ignite=[(0,stand),(4,[-.25,.35,0,1,-3,1, .25,-.5,0,-1,3,-1]),
        (13,[1.4,-.84,0,-5,9,-11, -1.35,5.35,0,5,11,14]),(20,ready)]
def frames_at(clip,f):
    tau=math.tau*f/DUR[clip]
    beat=math.sin(tau)
    breath=math.sin(tau*5) if clip==PEAK else beat
    if clip==LOCK: pose=grip
    if clip==DRAW: pose=curve(f,draw)
    if clip==REST:
        pose=stand+beat*np.array([.16,.33,0,1.25,2,-1.1, -.15,-.33,0,-1.4,-1.2,1.6])
        pose[7]+=(1-math.cos(tau))*.65
    if clip==FIRE: pose=curve(f,ignite)
    if clip==PEAK:
        pose=ready+beat*np.array([.42,.54,0,1.6,3.4,-2.8,-.45,-.65,0,-2.8,-4,3.1])
        pose[1]+=breath*.06
        pose[7]-=breath*.08
    out={}
    for name,base in [(RIGHT,0),(LEFT,6)]:
        out[name]=dict(position=pose[base:base+3],rotation=pose[base+3:base+6])
    for sign,wing in [(-1,'west'),(1,'east')]:
        for prefix,lag in [('quillon_',0),('spur_',3)]:
            name=prefix+wing
            lock=w1key(name,'rotation')[2]
            angle=lock if clip==LOCK else 0
            if clip==DRAW:
                angle=curve(f,[(23+lag,lock),(37+lag,-lock*.11),(48+lag,0)])
            out[name]=dict(rotation=[0,0,float(angle)])
        # The basket stays closed during withdrawal, then flexes from the existing hinge.
        spread=curve(f,[(25,0),(37,6),(50,0)]) if clip==DRAW else 0
        out['dove_'+wing]=dict(rotation=[0,0,sign*float(spread)])
    iris=(.045*beat if clip==REST else (.055*breath if clip==PEAK else 0))
    for name,face in pupils.items():
        out[name]=dict(scale=(1+iris,1+.6*iris,1),position=(0,0,iris*.28*face))
    for i,(name,eye,right,face) in fx.items():
        power=0
        if clip==FIRE:
            power=float(curve(f,[(2 if eye else 5,0),(10 if eye else 17,1.06),(20,1)]))
        if clip==PEAK: power=1+(.105 if eye else .036)*breath
        if eye:
            z=face*.117*power
            out[name]=dict(position=[0,0,z],scale=[.66*power,1.05*power,.99*power])
        else:
            align=name.replace('fx_seam_','align_')
            out[align]=dict(rotation=(0,0,-45))
            if right:
                lo,hi,width,depth,z0,z1=12.65,34.15,.26,.31,.515,.237
                length=(hi-lo)*min(1,power)
            else:
                j=extra.get(i,(0,face))[0]
                lo,hi,width,_,_=panes[j]
                z0,z1=[.64,.58,.51,.395][j:j+2]
                depth=.32
                # Grow only the newly exposed end. The completed cracks stay registered.
                length=float(np.clip(10.24+19*min(1,power)-lo,0,hi-lo))
                power=min(1,length/.16)
            # Draw from the socket. The underside stays sunk in the spine as the light advances.
            rise=(z1-z0)/(hi-lo)
            z=-face*(z0+rise*length/2-depth/2)
            shift=[0,lo+length/2-centers[i,1],z-centers[i,2]]
            angle=-face*math.degrees(math.atan(rise))
            if power==0 and not (clip==FIRE and f>=4 or clip==PEAK): shift,angle=ZERO,0
            out[name]=dict(position=shift,rotation=(angle,0,0),
                scale=np.divide([width*power,length,depth*min(1,power)],sizes[i]))
    return out

def numeric(v): return [round(float(x),9) if abs(x)>1e-9 else 0 for x in v]
def animate():
    refs={g['name']:g['uuid'] for g in bones}
    clips=[]
    for clip,n in DUR.items():
        frames=[frames_at(clip,f) for f in range(n+1)]
        tracks={}
        for name,channels in frames[0].items():
            keys=[]
            for channel in channels:
                values=[numeric(frame[name][channel]) for frame in frames]
                for f,value in enumerate(values):
                    if 0<f<n and values[f-1]==value==values[f+1]: continue
                    keys.append(dict(uuid=uid(f'{clip}/{name}/{channel}/{f}'),time=f/FPS,channel=channel,
                        interpolation='linear',data_points=[dict(zip('xyz',map(str,value)))]))
            tracks[refs[name]]=dict(name=name,type='bone',rotation_global=False,keyframes=keys)
        clips.append(dict(name=clip,uuid=uid(clip),snapping=FPS,length=n/FPS,
                          loop='hold' if clip in (DRAW,FIRE) else 'loop',animators=tracks))
    project['animations']=clips

def save_model():
    project.update(name='Blazing Liel · 炽光双剑耶利亚',model_identifier='zohshia_db',
                   resolution=dict(width=N,height=N),textures=[],texture_groups=[])
    for title,width,count in [('Alabaster and volcanic glass',N,1),('Wylk frost and dragon fire',F,8)]:
        project['texture_groups'].append(dict(name=title,uuid=uid(title),is_material=True))
        for ch in ('albedo','normal','height','mer'):
            filename=ch+('_anim' if count==8 else '')+'.png'
            data=base64.b64encode((TEX/filename).read_bytes()).decode()
            project['textures'].append(dict(name=filename,uuid=uid(filename),group=uid(title),
                id=str(len(project['textures'])),path='',internal=True,mode='bitmap',visible=True,
                file_format='png',source='data:image/png;base64,'+data,width=width,height=width*count,
                uv_width=width,uv_height=width,render_mode='emissive' if count==8 and ch=='albedo' else 'default',
                pbr_channel='color' if ch=='albedo' else ch,fps=HZ,frame_time=2,
                frame_order_type='loop',frame_interpolate=False))
    MODEL.write_text(json.dumps(project,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf8')
    return fast.BBScene(MODEL)

def verify(scene,metrics):
    assert len(scene.elements)==len(cubes) and 375<=len(cubes)<=420
    assert set(w1.elements).issubset(scene.elements) and sizes.min()>=.25-1e-6
    keep=set(w1.elements)-recut
    assert len(recut)==28 and all(w1.elements[k]['name']=='twisted ivory' for k in recut)
    for t in scene.bb['textures']:
        assert base64.b64decode(t['source'].split(',')[1])==(TEX/t['name']).read_bytes()
    for (i,side),(_,_,_,live) in faces.items():
        ch=scene.elements[cubes[i]['uuid']]['faces'][side]['texture']
        assert ch==(4 if live else 0)
    assert all(c['type']=='cube' for c in scene.bb['elements'])
    for key,e in scene.elements.items():
        if key in keep:
            assert all(e[k]==w1.elements[key][k] for k in ('name','type','from','to','rotation','origin'))
        assert all(e['faces'][s]['uv']==list(uv) for s,uv in
                   ((s,cubes[ids[key]]['faces'][s]['uv']) for s in fast.FACES))
    # Compare in UUID order even when a zero-scale light is omitted by the previewer.
    def pose(source,clip=None,f=0):
        saved=source.cube_data
        source.cube_data={k:(v,[(range(8),None,k)]) for k,(v,_) in saved.items()}
        q,_=source.collect_quads(clip,f/FPS)
        source.cube_data=saved
        return {k:v for v,uv,k in q}
    def gap(a,b):
        assert set(a)==set(b)
        return float(np.max(np.linalg.norm(np.stack([a[k]-b[k] for k in a]),axis=2)))
    errors={}
    for a,b in [(LOCK,LOCK),(LOCK,DRAW),(DRAW,REST),(REST,REST),(REST,FIRE),(FIRE,PEAK),(PEAK,PEAK)]:
        errors[a+' -> '+b]=gap(pose(scene,a,DUR[a]),pose(scene,b,0))
    assert max(errors.values())<=1e-6,errors
    # Only the 28 re-cut links are allowed to move among the W1 base cubes.
    compare={}
    for clip,ref in [(None,None),(LOCK,LOCK),(REST,'dual_wield')]:
        old=pose(w1,ref)
        new=pose(scene,clip)
        fixed=keep if clip is None else keep-{cubes[i]['uuid'] for i in fx}
        compare[clip or 'edit']=gap({k:old[k] for k in fixed},{k:new[k] for k in fixed})
    lattice=np.vstack([corners[i] for i,n in enumerate(names) if n in
                       ('crossing ribbon','lancet edge','wing return','ice facet','ivory lip')])
    metrics['revision']='3.5'
    metrics['geometry']=dict(original_cubes_retained=len(keep),lower_turns_recut=len(recut),
        lattice_additions=len(cubes)-len(w1.elements)-len(extra),additional_inlays=len(extra),
        minimum_edge_BB=round(float(sizes.min()),6),lattice_width_BB=round(float(np.ptp(lattice[:,0])),3),
        lattice_span_Y_BB=[round(float(v),3) for v in (lattice[:,1].min(),lattice[:,1].max())])
    assert max(compare.values())<=1e-6,compare
    for clip in [LOCK,DRAW,REST]:
        for name,_,_,_ in fx.values():
            track=scene.clips[clip][name]['scale']
            assert all(list(map(float,k['data_points'][0].values()))==list(ZERO) for k in track)
    # Verify the change stays inside the lower third, including both back views.
    drift={}
    for clip,ref in [(LOCK,LOCK),(REST,'dual_wield')]:
        src=w1.collect_quads(ref)[0]
        dst=scene.collect_quads(clip)[0]
        for label,angle in [('front',[0,0,1]),('edge',[1,0,0]),('rear',[0,0,-1])]:
            cam=ggx.camera(angle,src,640,1152,1.05)
            masks=[np.isfinite(ggx.raster(q,cam,640,1152,True)) for q in [src,dst]]
            world_y=(np.arange(1152)+.5-cam[1][1])/cam[0][1,1]
            outside=(world_y<8.6)|(world_y>20.8)
            drift[clip+' '+label]=int(np.count_nonzero((masks[0]!=masks[1])[outside]))
    assert not any(drift.values()),drift
    metrics['changed_pixels_outside_lattice_640x1152']=drift
    metrics['veins']=dict(connected_forks=len(FORKS),panels_per_side=len(panes),fps=HZ,
                          active_texels_per_BB=8,ink_height_px=sum(piece[4] for piece in panes))
    metrics.update(cubes=len(cubes),meshes=0,bones=len(bones),fps=FPS,frames=DUR,
                   join_errors_BB=errors,retained_geometry_error_BB=compare,
                   dormant_fx_scale=ZERO,fx_controls=len(fx))
    (ART/'deai_metrics.json').write_text(json.dumps(metrics,indent=2)+'\n')
    print('Retained W1 cubes:',compare,'joins:',max(errors.values()),flush=True)

class Studio:
    def __init__(self,scene,atlas,strips):
        self.scene,self.atlas,self.strips=scene,atlas,strips
        self.roots=scene.bb['outliner']

    def pose(self,clip,f,angles,only):
        self.scene.bb['outliner']=self.roots if only is None else [self.roots[only]]
        raw=self.scene.collect_quads(clip,f/FPS)[0]
        self.scene.bb['outliner']=self.roots
        turn=fast.matrix_zyx(*angles)
        return [(points@turn.T,uv,k) for points,uv,k in raw]

    def still(self,w,h,clip=PEAK,f=0,angles=ZERO,only=None,detail=None,margin=1.09,aa=1.35,diagnostic=False):
        q=self.pose(clip,f,angles,only)
        W,H=round(w*aa),round(h*aa)
        if detail is None:
            cam=ggx.camera([0,0,1],q,W,H,margin)
        else:
            # Detail targets are coordinates on the unposed weapon, in BB units.
            y,span=detail
            root=RIGHT if only==0 else LEFT
            tr=self.scene.clips[clip][root]
            origin=np.array([5.5 if only==0 else -5.5,4.25,0])
            position=fast.eval_channel(tr['position'],f/FPS,ZERO)
            local=fast.matrix_zyx(*fast.eval_channel(tr['rotation'],f/FPS,ZERO))
            target=fast.matrix_zyx(*angles)@(origin+position+local@[0,y-4.25,0])
            cam=np.diag([W/span,-W/span,1.])
            cam=cam,np.array([W/2,H/2,0])-target@cam
        projected=np.stack([a for a,_,_ in q])@cam[0]+cam[1]
        keep=((projected[:,:,:2].min(1)<[W,H])&(projected[:,:,:2].max(1)>0)).all(1)
        mask,hits=ggx.raster([face for face,k in zip(q,keep) if k],cam,W,H)
        maps=dict(self.atlas)
        j=int(f*HZ/FPS)%8
        for key in ('emissive','mer'):
            maps[key]=maps[key].copy()
            maps[key][:F,:F]=self.strips[key][j*F:(j+1)*F]
        x,y=hits[:,3:5].astype(int).T
        if diagnostic:
            results={}
            for k in ink.CHANNELS:
                img=np.full((H,W,3),[41,43,56],np.uint8)
                pix=maps[k][y,x].astype('f')
                if k=='height': pix=np.clip(128+16*(pix-128),0,255)
                img[mask]=pix[:,:3] if pix.ndim==2 else pix[:,None]
                results[k]=Image.fromarray(img).resize((w,h),Image.Resampling.LANCZOS)
            return results
        color,emission=ggx.shade(q,hits,np.array([0,0,1]),maps,np.array([0,0,5000]))
        # Keep the polished black edge separated from a matte, violet-grey ground.
        pigment=maps['albedo'][y,x,:3].mean(1,keepdims=True)/255
        stone=(pigment<.38)&(maps['metallic'][y,x,None]<60)
        lit=(color-emission*1.55)*np.where(stone,.75,.88)*[1.01,.985,1]
        lit+=emission*np.where(emission[:,2:3]>emission[:,0:1],1.42,1.95)
        upper=np.maximum(0,lit-.54)
        rgb=np.minimum(lit,.54)+.46*upper/(upper+.46)
        v,u=np.ogrid[0:H,0:W]
        u,v=u.astype('f')/W,v.astype('f')/H
        fog=np.exp(-4.8*((u-.42)**2+(v-.4)**2))
        warm=np.exp(-10*((u-.19)**2+(v-.35)**2))
        canvas=np.array([16,18,30],'f')+fog[...,None]*np.array([55,61,75],'f')
        canvas+=warm[...,None]*np.array([33,22,23],'f')
        canvas[mask]=255*np.where(rgb<=.0031308,12.92*rgb,1.055*rgb**(1/2.4)-.055)
        if emission.any():
            light=np.zeros((H,W,3),np.uint8)
            light[mask]=np.rint(emission*255).astype(np.uint8)
            src=Image.fromarray(light)
            for rad,gain in [(.14,.29),(.43,.42),(1.14,.37)]:
                blur=src.filter(ImageFilter.GaussianBlur(rad*cam[0][0,0]))
                canvas+=np.asarray(blur,dtype='f')*gain
        return Image.fromarray(np.rint(canvas.clip(0,255)).astype('uint8')).resize((w,h),Image.Resampling.LANCZOS)

# The plates only use poses and UVs reloaded from the saved Blockbench model.
PAPER,INK,MIST,COPPER='#181a24','#f3efe6','#bebbd2','#d7b18a'
def letter(img,xy,words,size,style=0,color=INK,anchor='lm'):
    name,index=[('Avenir Next',2),('Supplemental/Baskerville',0),('Menlo',0),('Hiragino Sans GB',0)][style]
    font=ImageFont.truetype('/System/Library/Fonts/'+name+'.ttc',size,index=index)
    ImageDraw.Draw(img).text(xy,words,font=font,fill=color,anchor=anchor)
def page(w,h,section):
    result=Image.new('RGB',(w,h),PAPER)
    letter(result,(55,68),'Blazing Liel',78,1)
    letter(result,(505,73),'炽光双剑耶利亚',33,3,MIST)
    letter(result,(w-54,72),'12     /     ZOH SHIA      +      DUAL BLADES                  '+section,28,0,MIST,'rm')
    return result
def header(img,x,y,w,num,title):
    d=ImageDraw.Draw(img)
    d.line((x,y,x+w,y),fill='#7b7789',width=2)
    letter(img,(x+9,y+40),f'{num:02}',24,2,COPPER)
    letter(img,(x+77,y+40),title,27)
def proof(img,filename):
    img.save(ART/filename)
    print('Saved',filename,img.size,flush=True)

def render(studio):
    S=studio.still
    hero=(-10,-23,-39)
    proof(S(2460,2304,angles=hero,f=1,aa=1.2,margin=1.11),'pbr_hero.png')
    plate=page(3400,2390,'V3.5     /     STUDIO')
    def panel(i,x,y,w,title,img):
        header(plate,x,y,w,i,title)
        plate.paste(img,(x,y+77))
    panel(1,52,134,866,'DORMANT    /    FRONT  +Z',S(866,1180,REST,0))
    panel(2,938,134,1350,'DEMON MODE    /    THREE-QUARTER',S(1350,1180,PEAK,0,(7,21,-41)))
    panel(3,2308,134,1040,'NESTED    /    BACK CARRY',S(1040,1180,LOCK,0,(-5,-16,-149)))
    panel(4,52,1425,1091,'PORCELAIN LATTICE    /    ICE CORE',S(1091,838,PEAK,0,(0,-21,-56),0,(15.1,16.2)))
    panel(5,1163,1425,1074,'OBSIDIAN    /    DRAGON FIRE',S(1074,606,PEAK,0,(-4,-19,-18),1,(9.86,15.9)))
    plate.paste(S(1074,216,PEAK,0,(0,-13,-100),1,(19.75,21.85)),(1163,2124))
    panel(6,2257,1425,1091,'DOVE WINGS    /    SPLIT FLAME',S(1091,606,PEAK,2,(-7,-20,8),0,(5.48,21.9)))
    plate.paste(S(1091,216,PEAK,0,(0,-23,-82),0,(37.55,13.6)),(2257,2124))
    proof(plate,'showcase_sheet.png')

    # Keep +Y upright for all six beats, including the two stages of the axial draw.
    motion=page(3610,1390,'MOTION     /     24 FPS')
    steps=[(LOCK,0,'Combined sheathed'),(DRAW,13,'Axial draw'),(DRAW,43,'Wings unfold'),
           (REST,0,'Dual wield'),(FIRE,12,'Ignition'),(PEAK,1,'Demon peak')]
    for i,(clip,f,words) in enumerate(steps):
        x=50+i*588
        header(motion,x,140,570,i+1,words)
        motion.paste(S(570,1065,clip,f,(-3,-13,0),margin=1.10),(x,217))
        letter(motion,(x+8,1332),clip,21,2,MIST)
        letter(motion,(x+560,1332),f'F{f:02}',23,2,COPPER,'rm')
    proof(motion,'morph_strip.png')

    diag=page(3000,2280,'PBR     /     MATERIAL CHANNELS')
    passes=S(950,852,PEAK,0,hero,diagnostic=True)
    for i,(key,desc) in enumerate([('albedo','ALBEDO    /    sRGB'),('normal','NORMAL    /    TANGENT +Y'),
                    ('height','HEIGHT    /    16× CONTRAST'),('roughness','ROUGHNESS    /    LINEAR'),
                    ('metallic','METALLIC    /    LINEAR'),('emissive','EMISSIVE    /    sRGB')]):
        x,y=55+(i%3)*970,132+(i//3)*960
        header(diag,x,y,950,i+1,desc)
        diag.paste(passes[key],(x,y+77))
    letter(diag,(58,2097),'FROST   +   CRIMSON',24,0,MIST)
    letter(diag,(58,2147),'8 FRAMES    /    10 FPS',22,2,COPPER)
    for j in range(8):
        x=411+j*320
        letter(diag,(x,2097),f'{100*j:03} ms',22,2,MIST)
        for row,hand in enumerate([True,False]):
            parts=[]
            for i,(_,eye,right,f) in fx.items():
                if eye or right!=hand or f!=-1: continue
                u,v,a,b=cubes[i]['faces']['south']['uv']
                light=studio.strips['emissive'][j*F+v:j*F+b,u:a]
                rim=0 if hand else (12-light.shape[1])//2
                parts.append(np.pad(light,((0,0),(rim,rim),(0,0))))
            light=np.vstack(parts[::-1])
            img=Image.fromarray(np.rot90(light,-1)).resize((298,37),Image.Resampling.NEAREST)
            diag.paste(img,(x,2132+row*47))
    proof(diag,'pbr_channels_sheet.png')

if __name__=='__main__':
    stats,atlas,strips=audit(*bake())
    animate()
    scene=save_model()
    verify(scene,stats)
    render(Studio(scene,atlas,strips))
