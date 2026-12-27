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
sys.path.insert(0,str(ROOT.parents[1]/"tools"))
from preview_bbmodel_fast import BBScene, matrix_zyx as rot, eval_channel, FACES
TITLE = 'Grand_Armory_V4'
MODEL = ROOT/'Model'/(TITLE+'.bbmodel')
MANIFEST = json.loads((IN/'weapons_manifest_v4.json').read_text())['weapons']
REPO=ROOT.parents[1]
C,W,E,F,B='Champion_Nave','Alabaster_Frost','Gogmazios_Vault','Forbidden_Legends','Wilds_Frontier'
ZONES=(C,W,E,F,B)
ARTIAN=['fire_blast','dragon_violet','thunder_gold','ice_cyan','poison_green']
CORES=['impact_violet','fire_blast','dragon_abyss','thunder_arc','ice_cryo']
def variant(m,v):
    return next(p for p in m['variant_bbmodels_rel'] if p.endswith('_'+v+'.bbmodel'))
for m in MANIFEST:
    i=m['id']
    n=int(i[:2])
    m['wing']=C if n<=6 or n==37 else W if 8<=n<=12 or n in [28,33] else E if 13<=n<=26 else F if n in (27,29,30,31,32) else B
    v=ARTIAN[(n-13)%5] if m['wing']==E else 'impact_violet' if i=='01' else 'native'
    m.update(variant=v,bbmodel=variant(m,v) if m['wing']==E else m['bbmodel_rel'],
             textures_dir=m['textures_dir_rel']+('/Variants/'+v if m['wing']==E else ''))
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

# Clip index, 24 fps sample, orientation into a south-facing museum rack.
POSES=[
 (3,28,(0,-90,-12)), (3,0,(0,15,-7)), (3,30,ZERO), (2,0,(0,90,7)),
 (3,48,(0,0,41)), (2,0,(0,0,78)), (2,0,(0,0,8)), (2,14,ZERO),
 (2,0,(0,0,-77)), (2,65,(0,0,41)), (2,0,ZERO), (2,0,(0,0,-6)),
 (1,60,ZERO), (3,31,ZERO), (4,0,(0,0,36)), (4,0,ZERO),
 (3,91,(0,0,-12)), (3,0,(0,0,6)), (2,0,(0,52,15)), (4,0,(0,0,59)),
 (4,17,ZERO), (1,68,(0,0,12)), (2,16,(0,65,60)), (3,42,ZERO),
 (3,45,ZERO), (3,26,(0,0,60)), (3,5,(0,90,55)), (1,36,ZERO),
 (2,16,(0,65,55)), (3,74,(0,0,55)), (2,72,(64,-90,8)), (2,0,(0,-90,5)),
 (1,48,(0,0,-9)), (3,24,(0,0,60)), (1,20,(0,0,44)), (1,24,(0,90,60)),
 (1,24,ZERO), (0,18,(0,0,9))]
def pose(i,core=None):
    m=MANIFEST[i]
    clip,frame,mount=POSES[i]
    if core:
        mount=(-90,0,0)
        m=dict(m,bbmodel=variant(m,core))
    bb=json.load(open(REPO/m['bbmodel']))
    bones={g['uuid']:g for g in bb['groups']}
    els={e['uuid']:e for e in bb['elements']}
    anim=bb['animations'][clip]
    t=frame/24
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
    walk(bb['outliner'],rot(*mount),np.zeros(3),[],False)
    indices=[j for j,n in enumerate(els) if not core or 'thruster_main' in data[n][1]]
    els={bb['elements'][j]['uuid']:bb['elements'][j] for j in indices}
    parts,paths=zip(*(data[n] for n in els))
    active=[e for e in parts if e['visibility']]
    lo,hi=bounds(active)
    offset=(hi+lo)/2
    offset[1]=lo[1]
    for e in parts:
        for k in ['origin','from','to']:e[k]=vec(A(e[k])-offset)
    assert len(parts)==len(els) and (core or len(parts)==m['cubes'])
    assert not affine, (i, errors[:2])
    print(m['id'],(hi-lo).round(1),len(parts)-len(active),'hidden',len(errors),'shears',max(errors,default=0))
    return list(parts),paths,dict(source_indices=indices if core else None,clip=anim['name'],timestamp_s=t,frame=frame,mount_zyx_deg=mount,subtract_bb=vec(offset),hidden=[n for n in els if not data[n][0]['visibility']],shear_count=len(errors),exact_affine_overrides=affine,max_corner_error_bb=max(errors,default=(0,))[0]),bb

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

