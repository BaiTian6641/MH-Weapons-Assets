#!/usr/bin/python3
"""Stage 1. The V2 euler, SAT, first_hit and instance helpers use BB units, south +Z."""
import sys
sys.dont_write_bytecode = True
from pathlib import Path
import csv, json, uuid, math, hashlib, subprocess, base64, itertools
from collections import Counter, defaultdict
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
IN = ROOT / '_inputs'
sys.path.insert(0,str(IN))
from preview_bbmodel_fast import BBScene, matrix_zyx as rot, eval_channel, FACES
TITLE = 'Grand_Armory_V3'
MODEL = ROOT/'Model'/(TITLE+'.bbmodel')
MANIFEST = json.loads((IN/'weapons_manifest_v3.json').read_text())['weapons']
C,W,E = [MANIFEST[i]['wing'] for i in (0,8,13)]
ZERO = (0,0,0)
EPS = 1e-6
A = np.asarray
def vec(x): return np.round(x,9).tolist()
def uid(s): return str(uuid.uuid5(uuid.NAMESPACE_URL,TITLE+'/'+s))
def euler(r):
    y = math.atan2(-r[2,0],math.hypot(r[0,0],r[1,0]))
    x,z = ((math.atan2(-r[1,2],r[1,1]),0) if abs(math.cos(y))<1e-8 else
           (math.atan2(r[2,1],r[2,2]),math.atan2(r[1,0],r[0,0])))
    angles = vec(np.degrees([x,y,z]))
    assert abs(rot(*angles)-r).max()<1.e-8
    return angles

def cube(name,center,size,angles=ZERO,faces=None):
    assert min(size)>0
    return {'type':'cube','name':name,'from':vec(A(center)-A(size)*.5),
            'to':vec(A(center)+A(size)*.5),'origin':vec(center),'rotation':vec(A(angles,float)),
            'autouv':0,'box_uv':False,'faces':faces or {},'visibility':True,'export':True}

def obb(items):
    c=A([e['origin'] for e in items],float)
    h=A([np.subtract(e['to'],e['from']) for e in items])*.5
    axes=A([rot(*e['rotation']).T for e in items])
    return c,h[:,:,None]*axes

def bounds(items):
    c,a=obb(items)
    r=abs(a).sum(1)
    return (c-r).min(0),(c+r).max(0)

def sat_terms(d,a,b):
    axes=np.concatenate((a,b,np.cross(a[:,:,None,:],b[:,None,:,:]).reshape(-1,9,3)),axis=1)
    lengths=np.linalg.norm(axes,axis=2)
    axes/=np.maximum(lengths[:,:,None],1e-15)
    dist=np.einsum('nij,nj->ni',axes,d)
    rad=abs(axes@a.transpose(0,2,1)).sum(2)+abs(axes@b.transpose(0,2,1)).sum(2)
    return axes,dist,np.where(lengths<1e-11,np.inf,rad)

def pairs(items):
    c,a=obb(items)
    r=abs(a).sum(1)
    order=np.argsort(c[:,0]-r[:,0])
    lo,hi=(c-r)[order],(c+r)[order]
    rows=[]
    for j,i in enumerate(order):
        end=np.searchsorted(lo[:,0],hi[j,0]+EPS,side='right')
        idx=np.flatnonzero(((lo[j+1:end,1:]<=hi[j,1:]+EPS)&(hi[j+1:end,1:]>=lo[j,1:]-EPS)).all(1))
        rows.extend((i,t) for t in order[idx+j+1])
    if not rows:return []
    i,j=A(rows).T
    _,d,r=sat_terms(c[i]-c[j],a[i],a[j])
    return list(zip(i,j,(abs(d)-r).max(1)))

def first_hit(items,center,dims,axis):
    """Sweep an axis-aligned contact pad from minus infinity to first touch."""
    c,a=obb(items)
    dims=list(dims)
    dims[axis]=1 # retain the axial SAT normal even for a swept end face
    b=np.broadcast_to(np.diag(A(dims)*.5),a.shape)
    u,d,r=sat_terms(c-A(center),a,b)
    v=u[:,:,axis]
    fixed=abs(v)<1e-10
    lo=d/np.where(fixed,1,v)-r/np.where(fixed,1,abs(v))
    hi=d/np.where(fixed,1,v)+r/np.where(fixed,1,abs(v))
    start=np.where(fixed,-np.inf,lo).max(1)
    end=np.where(fixed,np.inf,hi).min(1)
    ok=(~fixed|(abs(d)<r-EPS)).all(1)&(start<end-EPS)
    assert ok.any(),(center,dims,axis)
    return float(start[ok].min()+.5)

CLIPS=[3,3,3,2,3,2,2,2,2,2,2,2,4,3,4,4,4,3,2,4]
FRAMES=[28,0,30,0,48,0,0,14,0,65,0,0,0,31,0,0,0,0,0,0]
MOUNT=[(0,-90,-12),(0,15,-7),ZERO,(0,90,7),(0,0,41),(0,0,78),(0,0,8),ZERO,(0,0,-77),(0,0,41),ZERO,(0,0,-6),ZERO,ZERO,(0,0,36),ZERO,(0,0,-35),(0,0,6),(0,52,15),(0,0,59)]
def pose(i):
    m=MANIFEST[i]
    bb=json.load(open(m['bbmodel']))
    bones={g['uuid']:g for g in bb['groups']}
    els={e['uuid']:e for e in bb['elements']}
    anim=bb['animations'][CLIPS[i]]
    t=FRAMES[i]/24
    data={}
    errors=[]; affine={}
    def walk(nodes,R,T,path,hidden):
        for n in nodes:
            if isinstance(n,str):
                e=els[n]
                a,b,o=map(lambda k:A(e[k],float),('from','to','origin'))
                B=rot(*e.get('rotation',ZERO))
                mid=R@(o+B@((a+b)/2-o))+T
                M=R@B
                u,s,v=np.linalg.svd(M@np.diag((b-a)**2))
                Q=u@v
                dims=(b-a)*np.diag(Q.T@M)
                err=np.linalg.norm(M@np.diag(b-a)-Q@np.diag(dims))
                if err>1.e-6:
                    diff=M@np.diag(b-a)-Q@np.diag(dims)
                    err=float(max(np.linalg.norm(diff@A(q)/2) for q in itertools.product([-1,1],repeat=3)))
                    errors.append((err,path[-1]))
                    affine[n]=dict(edge_vectors_columns_bb=(M@np.diag(b-a)).tolist(),corner_error_bb=err)
                item=cube(e['name'],mid,dims,euler(Q),e['faces'])
                if hidden:item.update(visibility=False,export=False)
                data[n]=(item,path)
            else:
                g=bones[n['uuid']]
                ch=defaultdict(list)
                for f in anim['animators'].get(n['uuid'],{}).get('keyframes',[]):ch[f['channel']].append(f)
                def channel(c,d=ZERO):return A(eval_channel(sorted(ch[c],key=lambda f:f['time']),t,d))
                p=A(g['origin'])
                s=channel('scale',[1]*3)
                off=min(s)<1e-5
                L=rot(*g.get('rotation',ZERO))@rot(*channel('rotation'))@np.diag(np.ones(3) if off else s)
                walk(n['children'],R@L,T+R@(p+channel('position')-L@p),path+[g['name']],hidden or off)
    walk(bb['outliner'],rot(*MOUNT[i]),np.zeros(3),[],False)
    parts,paths=zip(*(data[n] for n in els))
    active=[e for e in parts if e['visibility']]
    lo,hi=bounds(active)
    offset=(hi+lo)/2
    offset[1]=lo[1]
    for e in parts:
        for k in ['origin','from','to']:e[k]=vec(A(e[k])-offset)
    assert len(parts)==len(els)==m['cubes']
    print(m['id'],(hi-lo).round(1),len(parts)-len(active),'hidden',len(errors),'shears',max(errors,default=0))
    return list(parts),paths,dict(clip=anim['name'],timestamp_s=t,frame=FRAMES[i],mount_zyx_deg=MOUNT[i],subtract_bb=vec(offset),hidden=[n for n in els if not data[n][0]['visibility']],shear_count=len(errors),exact_affine_overrides=affine,max_corner_error_bb=max(errors,default=(0,))[0]),bb

LIB={}
PLACES=[]
def part(key):
    assert key not in LIB
    items=LIB[key]=[]
    # x,z at centre and y at underside
    def add(mat,x,y,z,w,h,d,label='',tilt=0):
        e=cube(label or mat,[x,y+h/2,z],[w,h,d],(0,0,tilt))
        e['_mat']=mat
        items.append(e)
    return add
def place(d,k,x,y,z,yaw=0):
    PLACES.append((d,k+'_%04d'%len(PLACES),k,x,y,z,yaw))
def wing(d,k,u,y,v,yaw=0):
    if d==C:place(d,k,u,y,v,yaw)
    else:
        s=1 if d==W else -1
        place(d,k,s*(v-128),y,-s*u,90*s+yaw)
# Symmetric cross-section, with different mouldings for each order
orders={C:('guild','oak','beam','gold','ash','coal','ruby','flame'),
        W:('ivory','bone','marble','gilt','pearl','obs','sapphire','wylk'),
        E:('vesper','iron','blue','bronze','basalt','coal','indigo','flame')}
def floors(d):
    name,post,beam,gold,wall,dark,cloth,fire=orders[d]
    stone={C:'paver',W:'lily',E:'slate'}[d]
    for j in range(6):
        k=name+'_flag'+str(j)
        a=part(k)
        a('moss' if j==5 and d==C else stone,0,-4,0,16,4,16)
    for j in range(2):
        a=part(name+'_path'+str(j))
        a(['runner','selvedge','runner'][j] if d==C else [stone,'marquetry' if d==W else 'brassline',stone][j],0,-4,0,16,4,16)
    for u in range(-120,128,16):
        for v in (range(-168,208,16) if d==C else range(-280,0,16)):
            j=(u*73+v*23+(u//16)*(v//16)*5)%5
            k=name+'_flag'+str(5 if abs(u)>72 and (u//16+v//16)%4==1 else j)
            yaw=(j%4)*90
            if abs(u)<32 and (d!=C or v>=-64):
                k=name+'_path'+str(int(abs(u)>8))
                yaw=180 if u<0 else 0
            wing(d,k,u,0,v,yaw)
    a=part(name+'_border')
    a(wall,0,0,0,8,1,16)
    a(gold,-3,1,0,2,.5,16)
    for s in (-1,1):
        for v in (range(-152,192,16) if d==C else range(-264,0,16)):
            if d==C and abs(v)<64:continue
            wing(d,name+'_border',108*s,0,v,0 if s>0 else 180)
def pier(d):
    name,post,beam,gold,wall,dark,cloth,fire=orders[d]
    a=part(name+'_cluster_pier')
    for y,w,h,m in [(0,16,5,wall),(5,14,7,dark),(12,15,2,gold),(14,12,59,post),(73,14,3,gold),(76,16,8,beam),(84,16,20,post)]:
        a(m,0,y,0,w,h,w)
    for s in (-1,1):
        for t in (-1,1):
            a(beam,6*s,15,6*t,3,57,3)
            a(gold,6*s,68,6*t,4,3,4)
            a(dark,6*s,17,6*t,4,4,4)
    for z in ([-144,-64,64,144] if d==C else [-256,-176,-96,-16]):
        for s in (-1,1):wing(d,name+'_cluster_pier',96*s,0,z)
    # Roof galleries are supported at y104 by masonry and clustered columns.
    a=part(name+'_lightwell')
    length=352 if d==C else 272
    for s in (-1,1):
        for j in range(5):
            x=s*(120-16*j)
            a(beam if j%2==0 else post,x,104+8*j,0,16,10,length)
            a(gold if j in (0,4) else dark,x-s*7,104+8*j,0,2,3,length)
        a(beam,43*s,144,0,10,6,length)
    if d==E:
        for v in range(-128,129,16):a('iron',0,144,v,76,4,4)
    wing(d,name+'_lightwell',0,0,16 if d==C else -136)
    a=part(name+'_hammer_vault')
    for s in (-1,1):
        a(post,s*78,80,0,20,8,10)
        a(gold,s*72,77,0,6,15,12)
        a(beam,s*72,69,0,5,8,6)
        a(post,s*79,58,0,7,19,8,tilt=s*42)
        a(post,s*70,82,0,9,43,8,tilt=s*37)
        a(beam,s*50,113,0,8,27,8,tilt=s*43)
        a(gold,s*57,112,0,10,5,10)
        a(post,s*35,129,0,14,6,10)
        a(beam,s*25,131,0,8,22,7,tilt=s*57)
    a(post,0,144 if d!=E else 138,0,40,6,8)
    a(gold,0,137,0,9,12 if d!=E else 7,10)
    a(fire,0,133,0,5,4,5)
    for z in ([-144,-64,64,144] if d==C else [-256,-176,-96,-16]):
        wing(d,name+'_hammer_vault',0,0,z)
def walls(d):
    name,post,beam,gold,wall,dark,cloth,fire=orders[d]
    # Independent lancet bays, built on a 16 BB deep sill
    k=name+'_lancet'
    a=part(k)
    for y,h,m in [(0,8,dark),(8,21,wall),(29,3,beam),(32,2,gold),(96,8,beam)]:
        a(m,0,y,0,32,h,16)
    for s in (-1,1):
        a(wall,13*s,34,0,6,62,16)
        a(post,10*s,34,6,3,43,4)
        a(post,6*s,73,6,4,22,4,tilt=s*23)
        for j in range(3):a(wall,(9-1.6*j)*s,78+6*j,0,2+3.2*j,6,12)
    a(beam,0,34,0,2,59,5)
    a(gold,0,87,5,5,7,5)
    a(beam,0,65,0,20,3,6)
    if d==E:
        for x in (-6,6):a(post,x,34,0,2,49,4)
    for s in (-1,1):
        for v in ([-144,-112,-80,80,112,144,176] if d==C else list(range(-256,0,32))):
            wing(d,k,s*120,0,v,-90*s)
    if d!=C:
        a=part(name+'_corner_return')
        for y in range(0,104,8):a(wall,0,y,0,16,8,16)
        for s in (-1,1):wing(d,name+'_corner_return',s*120,0,-8)
    else:
        for x in (-112,-80,80,112):
            place(C,k,x,0,200,180)
            place(C,k,x,0,-168)
    # Carved banners, recessed pointed ends and a pierced heraldic diamond
    k=name+'_standard'
    a=part(k)
    a(gold,0,42,0,22,2,4)
    a(cloth,0,7,0,16,35,2)
    for s in (-1,1):
        a(gold,7*s,7,1,1,34,.55)
        a(cloth,5*s,2,0,6,6,2)
        a(gold,4*s,20,1.4,2,10,.8,tilt=s*27)
        a(gold,4*s,28,1.4,2,9,.8,tilt=-s*27)
    a(gold,0,17,1.6,2,18,.7)
    for s in (-1,1):
        for v in ([-112,112] if d==C else [-216,-56]):
            wing(d,k,s*110,44,v,-90*s)
def gate(d):
    name,post,beam,gold,wall,dark,cloth,fire=orders[d]
    k=name+'_portal'
    a=part(k)
    for s in (-1,1):
        a(wall,s*57,0,0,14,104,16)
        for y,w,h,m in [(0,14,8,dark),(8,10,50,post),(58,14,6,gold),(64,12,6,beam)]:
            a(m,s*45,y,0,w,h,16)
        for j in range(5):
            w=[14,18,25,34,44][j]
            a(wall,(50-w/2)*s,70+j*6,0,w,6,10)
        for z in (-6,6):
            a(post,35*s,65,z,7,20,4,tilt=30*s)
            a(post,18*s,76,z,7,28,4,tilt=52*s)
            a(gold,42*s,62,z,9,5,4)
            a(fire,44*s,30,z,4,14,4)
    a(beam,0,100,0,100,4,16)
    a(gold,0,88,0,9,15,16)
    a(fire,0,86,0,5,4,6)
    if d==C:place(d,k,0,0,200)
    else:place(d,k,-120 if d==W else 120,0,0,90 if d==W else -90)
    a=part(name+'_threshold')
    a(wall,0,0,0,72,1,16)
    a(beam,0,1,0,72,1,8)
    for s in (-1,1):a(gold,0,1,s*5,72,.5,2)
    if d==C:place(d,name+'_threshold',0,0,200)
    else:place(d,name+'_threshold',-120 if d==W else 120,0,0,90)
def lights(d):
    name,post,beam,gold,wall,dark,cloth,fire=orders[d]
    k=name+'_pendant'
    a=part(k)
    for j in range(6):
        y=-6*j-7
        for s in (-1,1):
            if j%2:a('iron',0,y,1.6*s,1.4,7,1.3)
            else:a('iron',1.6*s,y,0,1.3,7,1.4)
        for h in (0,6):a('iron',0,y+h,0,4,1,2)
    a(gold,0,-39,0,6,3,6)
    a(dark,0,-52,0,5,13,5)
    a(gold,0,-55,0,7,4,7)
    for s,t in ((1,0),(-1,0),(0,1),(0,-1)):
        a('iron',5*s,-50,5*t,3+7*abs(s),3,3+7*abs(t))
        a(gold,9*s,-51,9*t,6,4,6)
        a(fire,9*s,-47,9*t,4,9,4)
        a(dark,9*s,-38,9*t,6,2,6)
        a(gold,9*s,-36,9*t,3,2,3)
    for z in ([-64,64,144] if d==C else [-176,-96]):
        for s in (-1,1):wing(d,k,s*32,129,z)
    if d==E:
        k='cinder_brazier'
        a=part(k)
        for y,w,h,m in [(0,16,3,dark),(3,12,3,gold),(6,8,11,post),(17,14,3,gold),(20,18,3,dark),(23,15,2,'flame')]:
            a(m,0,y,0,min(w,16),h,w)
        for s in (-1,1):
            a('flame',s*4,24,0,5,10,6,tilt=s*15)
            a(post,s*8,19,0,3,9,4,tilt=-s*20)
        a('flame',0,24,0,5,16,5,tilt=-8)
        for u in (-94,94):
            for v in (-200,-237):wing(d,k,u,0,v)
def apse(d):
    name,post,beam,gold,wall,dark,cloth,fire=orders[d]
    k=name+'_apse'
    a=part(k)
    span=64 if d==C else 128
    for s in (-1,1):
        if d!=C:
            for u in (80,112):wing(d,name+'_lancet',s*u,0,-280)
        for j in range(7):
            a(wall,52*s,16*j,0,24,16,16)
        a(post,43*s,0,7,8,95,6)
        for y in (6,51,87):a(gold,43*s,y,7,10,4,7)
        a(post,s*26,86,4,9,54,8,tilt=s*39)
        a(gold,s*21,89,8,3,45,3,tilt=s*41)
        for j in range(3):
            a(beam,s*(34-5*j),104+j*10,0,12+10*j,10,8)
    a(gold,0,126,3,11,10,10)
    a(fire,0,122,4,6,6,6)
    a(wall,0,0,-5,80,90,6)
    a(beam,0,87,0,80,5,16)
    for j in range(-3,4):a(post,10*j,91,-1,3,38-abs(j)*10,6)
    if d==E:
        # Recess the five fires over the axe. Keep the black iron behind the blade quiet.
        LIB[k][:]=[e for e in LIB[k] if e['origin'][1]<94 or abs(e['origin'][0])>=40]
        a('basalt',0,90,-6,80,45,4)
        for s in (-1,1):
            a('bronze',s*31,0,1,4,90,6)
            a('blue',s*24,9,0,9,70,5)
            a('bronze',s*24,61,3.5,7,7,2,tilt=45)
            a('flame',s*24,63,4.9,3,3,2,tilt=45)
            a('iron',s*44,94,3,11,42,10)
            a('bronze',s*44,126,3,13,4,12)
        a('iron',0,133,0,80,4,9)
    if d==W:
        a('obs',0,2,-1,36,84,3)
        for s in (-1,1):
            for j in range(3):
                x=s*(10+10*j)
                a('obs',x,6,0,8,76-9*j,4)
                a('wylk',x,12,2,2,62-9*j,2)
                a('bone',x+4*s,27,4,4,44-8*j,4,tilt=-s*12)
        a('bone',0,74,4,16,16,7,tilt=45)
        a(gold,0,77,8,10,10,3,tilt=45)
        a('wylk',0,79,10,6,6,2,tilt=45)
    wing(d,k,0,0,-168 if d==C else -280)
def relics(d):
    compact=d==C
    k='overdrive_cores' if compact else 'artian_reliquary'
    a=part(k)
    r=8 if compact else 15
    h=14 if compact else 32
    for y in (0,h+3):
        a('iron',0,y,0,5*r+1,3,10)
        a('bronze',0,y+1,5,5*r,1,1)
    for j,m in enumerate(['impact','flame','dragon','thunder','ice'] if compact else ['flame','dragon','thunder','ice','poison']):
        x=(j-2)*r
        a('coal',x,3,-4 if compact else -6,r,h,2 if compact else 6)
        for s in (-1,1):
            a('iron',x+s*(r-2)/2,3,0,2,h,9)
            a('bronze',x+s*r*.21,h-3,2,1.6,6 if compact else 11,5,tilt=s*36)
        a('bronze',x,3,0,r-2,2,7)
        a(m,x,5,0,r*.52,h-6,5)
        a(m,x,h-3,0,r*.36,r*.36,4,tilt=45)
        if not compact:
            a('bronze',x,19,3,6,6,2,tilt=45)
            a(m,x,20,4,4,4,2,tilt=45)
    if compact:
        a('oak',0,-10,0,36,10,8)
        a('gold',0,-10,0,40,2,9)
        place(C,k,43,10,-96)
    else:wing(E,k,0,95,-275)
def forge():
    a=part('grand_hearth')
    for y,w,h,d,m in [(0,78,5,26,'coal'),(5,74,4,24,'ash'),(37,72,6,21,'iron'),(43,76,4,22,'gold'),(47,66,8,18,'beam'),(55,54,8,16,'ash'),(63,40,8,14,'coal'),(71,32,16,12,'ash')]:
        a(m,0,y,0,w,h,d)
    a('coal',0,9,-7,58,28,6)
    for s in (-1,1):
        a('ash',29*s,9,0,13,28,22)
        a('iron',23*s,9,8,5,27,7)
        a('bronze',25*s,30,6,10,6,12)
        a('iron',12*s,25,0,4,16,4,tilt=s*43)
        a('gold',11*s,52,10,5,20,3,tilt=s*36)
    a('flame',0,9,0,44,4,10)
    for x,y,w,h,r in [(-15,10,7,13,13),(-8,11,9,22,-16),(2,11,9,14,9),(9,11,6,19,18),(16,10,6,10,-24)]:
        a('flame',x,y,1,w,h,7,tilt=r)
    for x in range(-20,21,5):a('iron',x,9,9,2,8,3)
    a('iron',0,12,10,42,2,2)
    a('gold',0,51,11,15,15,3,tilt=45)
    a('ruby',0,54,13,9,9,2,tilt=45)
    a('flame',0,56,14,5,5,2,tilt=45)
    place(C,'grand_hearth',0,0,-147)
    a=part('anvil')
    for y,w,h,d,m in [(0,18,2,14,'iron'),(2,15,5,12,'oak'),(7,16,2,13,'bronze'),(9,8,4,8,'iron'),(13,18,4,10,'iron')]:a(m,0,y,0,w,h,d)
    a('iron',-12,14,0,7,3,6)
    a('iron',-17,15,0,4,2,4)
    place(C,'anvil',-34,0,-108)
    a=part('quench')
    a('oak',0,0,0,32,4,14)
    a('pool',0,4,0,28,7,10)
    for s in (-1,1):
        a('beam',15*s,4,0,2,9,14)
        a('oak',0,4,6*s,28,9,2)
        for t in (-1,1):a('iron',11*t,0,7*s,3,13,1)
    place(C,'quench',-64,0,-133)
    a=part('supply_crate')
    a('oak',0,0,0,15,15,15)
    for s in (-1,1):
        a('iron',0,1,8*s,16,2,1)
        a('iron',0,12,8*s,16,2,1)
        a('beam',0,2,8*s,3,13,1,tilt=44*s)
        a('gold',0,11,9*s,3,3,1)
    for s in (-1,1):
        for x in (76,94):place(C,'supply_crate',s*x,0,176)
        place(C,'supply_crate',94*s,15,176)
# local cross-aisle, depth, yaw, deck, gap, width. Depth is negative toward altar
BAYS=[(0,-88,0,14,4,40),(-80,112,39,9,5,31),(-69,57,80,14,6,62),
      (69,49,-42,9,4,30),(80,112,-38,9,4,38),(55,-123,-20,17,12,33),
      (70,-47,-23,10,4,34),(-59,-67,24,10,9,50),
      (-71,-124,39,9,4,42),(70,-124,-35,9,4,30),(0,-210,0,15,4,52),
      (-64,-205,20,11,5,39),(64,-205,-23,12,6,36),
      (-74,-152,32,9,4,49),(75,-65,-6,8,4,40),(50,-229,-22,10,6,49),
      (-56,-229,20,10,4,34),(0,-211,0,15,4,46),(67,-148,-29,17,7,48),(-75,-63,38,9,5,40)]
def stands(i,es,paths):
    m=MANIFEST[i]
    d=m['wing']
    name,post,beam,gold,wall,dark,cloth,fire=orders[d]
    x,v,yaw,h,gap,w=BAYS[i]
    k='stand_'+m['folder']
    a=part(k)
    active=[e for e in es if e['visibility']]
    lo,hi=bounds(active)
    depth=max(22,math.ceil(hi[2])*2+8)
    base=post if d==C else wall
    # Receding steps, brass fillet, recessed heraldic plaque
    a(dark,0,0,0,w,2,depth)
    a(base,0,2,0,w-3,h-5,depth-3)
    a(gold,0,h-3,0,w-2,1,depth-2)
    a(beam,0,h-2,0,w,2,depth)
    a(gold,0,h/2-2,depth/2-.5,5,4,2,tilt=45)
    a(fire,0,h/2-1,depth/2+.6,2,2,.6,tilt=45)
    for s in (-1,1):
        a(dark,s*(w/2-4),2,depth/2-2,4,h-4,4)
        a(gold,s*(w/2-4),h-4,depth/2,2,2,1)
    if i in (0,10,17):
        for j in range(3):
            a(wall if j!=1 else beam,0,0,depth/2+2+j*4,w-4-j*5,6-2*j,4)
            a(gold,0,5.2-2*j,depth/2+4+j*4,w-5-j*5,.7,.6)
        for s in (-1,1):
            a(dark,s*(w/2-3),0,depth/2+3,5,6,6)
            a(gold,s*(w/2-3),6,depth/2+3,4,1,5)
            for t in (-1,1):
                u=s*(w/2-3)
                a(post,u,h,t*8,4,5,4)
                a(gold,u,h+5,t*8,5,1,5)
                a(fire,u,h+6,t*8,3,3,3)
                a(dark,u,h+9,t*8,4,1,4)
    # Aim saddles at solid core mass near selected stations
    c,A3=obb(active)
    vol=np.prod(np.linalg.norm(A3,axis=2),axis=1)
    targets={2:[(-9,3),(19,4),(-22,13),(28,15)],7:[(-15,30),(17,18)],
      12:[(-7,13),(8,8)],14:[(-6,14),(0,40)],15:[(-7,20),(15,19)],
      18:[(-12,13),(6,16)],19:[(-5,2),(8,33)]}
    stations=targets.get(i,[(0,5),(0,hi[1]*.40)])
    for j,(u,y) in enumerate(stations):
        idx=np.argmin(np.linalg.norm(c[:,:2]-[u,y],axis=1)-np.minimum(2,vol**.333))
        xx,yy,zz=c[idx]
        if i==2:xx,zz=u,(-2.1 if j<2 else 2.3)
        xx=float(np.clip(xx,-w/2+3,w/2-3))
        if i==2 or j==0 or i in (12,15,18,7):
            try:
                width=1.65 if i in (2,8,15,18,19) else 2.5
                dz=2.3 if i==2 else 3
                hit=first_hit(active,[xx,0,zz],[width,1,dz],1)
                a('iron',xx,h,zz,width,gap+hit,dz,'fork_'+str(j))
                a(gold,xx,h,zz,width+1,2,dz+1)
                continue
            except AssertionError:pass
        end=first_hit(active,[xx,yy,0],[3,3,1],2)
        back=lo[2]-2
        a(post,xx,h,back,3,gap+yy+1.5,3,'stanchion')
        a('iron',xx,h+gap+yy-1.5,(end+back)/2,3,3,end-back,'saddle_'+str(j))
        a(gold,xx,h+gap+yy-2,back,4,4,3.5)
    wing(d,k,x,0,v,yaw)
    wing(d,'weapon_'+m['folder'],x,h+gap,v,yaw)
INFO=[]
def layout():
    for d in [C,W,E]:
        floors(d);pier(d);walls(d);gate(d);lights(d);apse(d)
        if d!=W:relics(d)
    forge()
    for i,m in enumerate(MANIFEST):
        es,paths,info,bb=pose(i)
        INFO.append(info)
        LIB['weapon_'+m['folder']]=es
        stands(i,es,paths)
def audit(sets):
    es=[];labels=[];hits=Counter();bad=Counter();contact=defaultdict(set)
    for n,k,items in sets:
        for e in items:
            labels.append((n,k));es.append(e)
    for i,j,g in pairs(es):
        n,k=labels[i];m,l=labels[j]
        if n==m:continue
        if g< -EPS:
            bad[' '.join(sorted([k,l]))]+=1
        elif g<=EPS and es[i]['visibility'] and es[j]['visibility']:
            for u,v,a,b in [(i,j,k,l),(j,i,l,k)]:
                if a.startswith('weapon') and b.startswith('stand'):
                    contact[a].add(es[v]['name'])
            hits[n]+=1;hits[m]+=1
    print(len(es),len({k for n,k,items in sets}),len(sets),'bad',sum(bad.values()))
    for k,v in bad.most_common(60):print(k,v)
    print('free', [n for n,k,items in sets if n not in hits][:30])
    print('contacts',len(contact),[k for k,v in contact.items() if len(v)<2])
    return bad,contact
def instances():
    for d,n,k,x,y,z,yaw in PLACES:
        pos=A([x,y,z])
        r=rot(0,yaw,0)
        items=[]
        for j,e in enumerate(LIB[k]):
            size=np.subtract(e['to'],e['from'])
            mid=r@e['origin']+pos
            item=cube(e['name'],mid,size,euler(r@rot(*e['rotation'])),e['faces'])
            item['uuid']=uid(n+'/'+str(j))
            item.update(visibility=e['visibility'],export=e['export']); items.append(item)
        yield d,n,k,pos.tolist(),items

import io
def slot(index,name,data,n,height=None,channel='color',glow=False,group=''):
    t=dict(name=name,uuid=uid('texture/'+name),id=str(index),width=n,height=height or n,
        uv_width=n,uv_height=n,internal=True,visible=True,path='',file_format='png',
        render_mode='emissive' if glow else 'default',pbr_channel=channel,
        source='data:image/png;base64,'+base64.b64encode(data).decode())
    if group:t['group']=group
    if height and height>n:t.update(fps=10,frame_time=2,frame_order_type='loop')
    return t
def textures():
    groupid=uid('architecture')
    groups=[dict(name='Guild masonry and timber',uuid=groupid,is_material=True,material_config={})]
    tex=[]
    arch={p.stem[5:]:str(p.resolve()) for p in sorted(Path('Textures').glob('arch_*.png'))}
    for j,k in enumerate(['albedo','emissive_anim','normal','height','mer']):
        p=Path(arch[k])
        tex.append(slot(j,p.name,p.read_bytes(),1024,8192 if j==1 else 1024,'color' if j<2 else k,j==1,'' if j==1 else groupid))
    for m,inf in zip(MANIFEST,INFO):
        k='weapon_'+m['folder']
        p=Path(m['textures_dir'])
        bb=json.load(open(m['bbmodel']))
        maps={f.stem:str(f) for f in sorted(p.glob('*.png'))}
        assert {'albedo','height','normal','metallic','roughness','emissive','emissive_anim'}<=maps.keys()
        used=sorted(set(f['texture'] for e in LIB[k] for f in e['faces'].values()))
        slots={}
        n=m['resolution']['width']
        idx=len(tex)
        tex.append(slot(idx,m['id']+'_albedo.png',(p/'albedo.png').read_bytes(),n))
        slots[0]=idx
        if m['id']=='09':
            raw=bb['textures'][0]
            frame=int(raw['frame_order'].split()[inf['frame']])
            im=Image.open(p/'spirit_albedo.png')
            buf=io.BytesIO()
            im.crop((0,frame*n,n,(frame+1)*n)).save(buf,'PNG')
            slots[0]=len(tex)
            tex.append(slot(len(tex),'09_spirit_f%02d.png'%frame,buf.getvalue(),n))
            inf['spirit_material_frame']=frame
        for j in used[1:]:
            t=bb['textures'][j]
            slots[j]=len(tex)
            raw=base64.b64decode(t['source'].split(',')[1])
            tex.append(slot(len(tex),m['id']+'_'+t['name'],raw,t['uv_width'],t['height'],glow=t.get('render_mode')=='emissive'))
        for j,e in enumerate(LIB[k]):
            e['faces']={s:dict(f,texture=slots[f['texture']]) for s,f in e['faces'].items()}
            assert all(f['uv']==bb['elements'][j]['faces'][s]['uv'] for s,f in e['faces'].items())
        d,group,_,x,y,z,yaw=next(r for r in PLACES if r[2]==k)
        with Image.open(maps['emissive_anim']) as im:size=im.size
        inf.update({a:m[a] for a in ['id','name_en','name_zh','bbmodel','textures_dir','cubes','wing','resolution']},
            group=group,asset='Assets/'+k+'.bbmodel',scale=1.0,x_bb=x,y_bb=y,z_bb=z,yaw_deg=yaw,
            maps=maps,source_slot_to_scene=slots,albedo_slot=idx,emissive_anim=dict(size=size,frames=size[1]//size[0],fps=24 if m['id']=='09' else 10),
            source_textures=m['textures'],variant='impact_violet' if m['id']=='01' else 'fire_blast' if d==E else 'native',
            hidden_indices=[i for i,e in enumerate(LIB[k]) if not e['visibility']])
    return dict(textures=tex,texture_groups=groups),arch
def document(name,mats):
    return dict(meta=dict(format_version='5.0',model_format='free',box_uv=False),name=name,
            model_identifier=name.lower(),resolution=dict(width=1024,height=1024),
            outliner=[],groups=[],elements=[],animations=[],**mats)
def group(doc,tree,name,pos):
    u=uid(doc['name']+'/group/'+name)
    doc['groups'].append(dict(name=name,uuid=u,origin=pos,rotation=[0,0,0],autouv=0,
                              export=True,isOpen=False,visibility=True))
    children=[]
    tree.append(dict(uuid=u,children=children))
    return children
def save(path,data):
    Path(path).write_text(json.dumps(data,separators=(',',':'),allow_nan=False)+'\n')
def export():
    mats,arch=textures()
    tex=mats['textures']
    empty=io.BytesIO()
    Image.new('RGBA',(1,1)).save(empty,'PNG')
    for k,es in LIB.items():
        for j,e in enumerate(es):
            e.pop('_mat',None)
            e['uuid']=uid(k+'/source/'+str(j))
        if k.startswith('weapon'):
            ids={f['texture'] for e in es for f in e['faces'].values()}
            ts=[tex[j] if j in ids else slot(j,'reserved_%02d.png'%j,empty.getvalue(),1) for j in range(max(ids)+1)]
            doc=document(k,dict(textures=ts,texture_groups=[]))
            doc['resolution']=dict(width=ts[max(5,min(ids))]['uv_width'],height=ts[min(ids)]['uv_height'])
        else:
            doc=document(k,dict(textures=tex[:5],texture_groups=mats['texture_groups']))
        doc['elements']=es
        group(doc,doc['outliner'],k,[0]*3).extend(e['uuid'] for e in es)
        save('Assets/'+k+'.bbmodel',doc)
    doc=document(TITLE,mats)
    districts={d:group(doc,doc['outliner'],d,[0]*3) for d in (C,W,E)}
    with open('Guide/placements.csv','w',newline='') as fp:
        writer=csv.writer(fp)
        writer.writerow('district group asset x_bb y_bb z_bb yaw_deg scale elements'.split())
        for (d,n,k,p,items),row in zip(instances(),PLACES):
            group(doc,districts[d],n,p).extend(e['uuid'] for e in items)
            writer.writerow([d,n,k+'.bbmodel',*p,row[-1],1,len(items)])
            doc['elements'].extend(items)
    save(MODEL,doc)
    meta=dict(stage=1,bb_per_block=16,up='+Y',south='+Z',scene=str(MODEL),placements='Guide/placements.csv',
        architecture=dict(maps=arch,albedo_slot=0,glow_slot=1,frames=8,fps=10),
        sampling='Nearest. Albedo and emission RGB sRGB, data maps linear, normal +Y. MER = metallic, max emission, roughness.',
        pose_convention='24 fps. Mount angles XYZ applied in order, then subtract offset, yaw about Y and translate. Indices match source element order. For exact shear, use source UUID override edge vectors in asset space about the baked cube center before placement yaw. Skip hidden_indices.',
        texture_policy='Primary maps are native charged albedos. For the 09 spirit set use the indicated row. Secondary face slots use embedded native strips and their own UV dimensions. Never index a full-size atlas with a secondary strip UV.',
        texture_slots=[{k:t[k] for k in ('id','name','width','height','uv_width','uv_height','render_mode')} for t in tex],
        weapons=INFO,total_weapon_cubes=sum(m['cubes'] for m in INFO))
    Path('Guide/scene_manifest.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False))
if __name__=='__main__':
    import paint
    layout()
    paint.atlas(LIB)
    export()
