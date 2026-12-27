"""Read-only native texture extraction and double precision Stage 1 corner reference."""
import sys,io,base64,json,hashlib,math
from pathlib import Path
import numpy as np
from PIL import Image
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'_inputs'))
from preview_bbmodel_fast import FACES,QUAD_ORDER,BBScene,matrix_zyx
from roundtrip import leaves
OUT=ROOT/'Work'/'Native'
OUT.mkdir(exist_ok=True)
def read(path):return json.loads(Path(path).read_bytes())
meta=read(ROOT/'Guide/scene_manifest.json')
bb=read(ROOT/'Model/Grand_Armory_V3.bbmodel')
M={m['group']:m for m in meta['weapons']}
def put(name,raw):
    p=OUT/(name+'.png')
    if isinstance(raw,bytes):p.write_bytes(raw)
    else:raw.save(p)
    return str(p)
def crop(key,path,size,rows):
    with Image.open(path) as im:
        assert im.width>=size and im.height%im.width==0
        a=Image.new(im.mode,(size,len(rows)*size))
        for j,row in enumerate(rows):
            y=row*im.width
            a.paste(im.crop((0,y,size,y+size)),(0,j*size))
    return put(key,a)
def filedata(tex):return base64.b64decode(tex['source'].split(',')[1])
peaks={'01':4,'02':4,'03':3,'04':5,'05':4,'06':6,'06B':2,'07':7,'08':4,'10':0,'11':0,'12':1,'13':4,'14':4,'15':7,'16':2,'17':0,'18':0,'19':0}
channels='albedo normal height roughness metallic emissive'.split()
materials={}
def register(slot,name,maps,peak=0,offset=0):
    n=meta['texture_slots'][slot]['uv_width']
    files={}
    for key,p in maps.items():
        with Image.open(p) as im:
            assert im.width==n and im.height in (n,n*8,n*16),(slot,p,im.size)
            files[key]=dict(path=str(p),rows=im.height//n,sha256=hashlib.sha256(Path(p).read_bytes()).hexdigest())
    materials[slot]=dict(name=name,maps=files,size=n,peak=peak,offset=offset)
arch=meta['architecture']['maps']
for slot,name in [(0,'Masonry'),(1,'Practical')]:
    register(slot,name,{k:arch['emissive_anim' if k=='emissive' and slot else k] for k in channels})
def weapon_materials(m,source):
    id=m['id']; slots=m['source_slot_to_scene'];p=m['maps'];s=slots['0']
    if id=='09':
        register(s,id+' Spirit VIII',{k:crop(id+'_'+k,p['spirit_'+k],656,[8]) for k in channels})
        return
    base={k:p[k] for k in channels}
    if len(slots)==1:base['emissive']=p['emissive_anim']
    register(s,id+' Body',base,peaks[id])
    if len(slots)==1:return
    si,slot=next((int(k),v) for k,v in slots.items() if k!='0')
    t=source.bb['textures'][si]; w=t['width']
    assert filedata(t)==filedata(bb['textures'][slot])
    sub={'albedo':put(id+'_color',filedata(t))}
    for tt in source.bb['textures']:
        c=tt.get('pbr_channel')
        if c in ('normal','height','mer') and tt['width']==w and tt['height']==t['height']:
            sub[c]=put(id+'_'+c,filedata(tt))
    if id in ('06','06B','15'):
        sub['emissive']=crop(id+'_emission',p['emissive_anim'],w,range(8))
    else:sub['emissive']=p['emissive_anim']
    register(slot,id+' Inlay',sub,peaks[id],8 if id=='15' else 0)
def convert():
    E={e['uuid']:e for e in bb['elements']};G={g['uuid']:g['name'] for g in bb['groups']}
    points=[];original=[];uv=[];slots=[];index=[];groups=[];replaced=0
    signs=np.array([[.5 if i&(1<<j) else -.5 for j in range(3)]for i in range(8)])
    for region in bb['outliner']:
        for node in region['children']:
            name=G[node['uuid']]; m=M.get(name)
            groups.append([G[region['uuid']],name,m['id'] if m else ''])
            if m:
                src=BBScene(Path(m['bbmodel']));weapon_materials(m,src)
                _,xyz=src.collect_quads(m['clip'],m['timestamp_s'])
                ids=[n for n in leaves(src.bb['outliner']) if n not in m['hidden']]
                yaw=matrix_zyx(0,m['yaw_deg'],0)
                ref=(xyz@matrix_zyx(*m['mount_zyx_deg']).T-m['subtract_bb'])@yaw.T+[m[k+'_bb'] for k in 'xyz']
                ref=dict(zip(ids,ref.reshape(-1,8,3)))
            for j,n in enumerate(node['children']):
                e=E[n];assert e['type']=='cube'
                if not e['visibility']:continue
                basis=matrix_zyx(*e['rotation'])@np.diag(np.subtract(e['to'],e['from']))
                if m:
                    key=src.bb['elements'][j]['uuid']
                    if key in m['exact_affine_overrides']:
                        basis=yaw@np.array(m['exact_affine_overrides'][key]['edge_vectors_columns_bb'])
                        replaced+=1
                pts=signs@basis.T+e['origin']
                original.append(ref[key] if m else pts)
                points.append(pts);index.append(len(groups)-1)
                for side in FACES:
                    f=e['faces'][side];s=f['texture']
                    a,b,c,d=f['uv']; size=materials[s]['size']
                    rect=np.array([[a,b],[c,b],[a,d],[c,d]],float)/size
                    assert rect.min()>=0 and rect.max()<=1
                    rect[:,1]=1-rect[:,1]
                    for _ in range(f.get('rotation',0)//90):rect=rect[[2,0,3,1]]
                    uv.append(rect[list(QUAD_ORDER)]);slots.append(s)
    q=np.array(list(FACES.values()))[:,list(QUAD_ORDER)]
    xyz=np.array(points);original=np.array(original)
    assert len(E)==13332 and len(points)==13258 and replaced==200
    err=np.linalg.norm(original-xyz,axis=-1).max()
    assert err<1e-6
    np.savez(OUT/'geometry.npz',xyz=xyz,original=original,uv=np.array(uv).reshape(-1,6,4,2),
        slots=np.array(slots).reshape(-1,6),group=np.array(index),q=q)
    (OUT/'index.json').write_text(json.dumps(dict(groups=groups,materials=materials,source_cubes=len(E),overrides=replaced),indent=2))
    print(len(xyz),'visible cubes',len(materials),'slot bindings',err,'max BB delta')
if __name__=='__main__':convert()
