"""Run from V4. Bake source animation and material choices into modular Free files."""
from displays import *
import paint,io

def slot(j,name,data,w,h,uv,channel='color',glow=False,group='',fps=10):
    t=dict(name=name,uuid=uid('texture/'+name),id=str(j),width=w,height=h,
           uv_width=uv[0],uv_height=uv[1],internal=True,visible=True,path='',file_format='png',
           render_mode='emissive' if glow else 'default',pbr_channel=channel,
           source='data:image/png;base64,'+base64.b64encode(data).decode())
    if group:t['group']=group
    if h>uv[1]:t.update(fps=fps,frame_time=2,frame_order_type='loop')
    return t

def textures(records):
    groupid=uid('architecture')
    groups=[dict(name='Cathedral masonry',uuid=groupid,is_material=True,material_config={})]
    tex=[]
    arch={p.stem[5:]:str(p) for p in sorted(Path('Textures').glob('arch_*.png'))}
    n=paint.SIZE
    for j,k in enumerate(['albedo','emissive_anim','normal','height','mer']):
        p=Path(arch[k])
        tex.append(slot(j,p.name,p.read_bytes(),n,8*n if j==1 else n,[n,n],
                        'color' if j<2 else k,j==1,'' if j==1 else groupid))
    for key,(m,info) in records.items():
        i=m['id']
        bb=json.loads((REPO/m['bbmodel']).read_bytes())
        maps={p.stem:str(p.relative_to(REPO)) for p in sorted((REPO/m['textures_dir']).glob('*.png'))}
        if i=='17':
            for k in ['height','normal','roughness','metallic']:
                maps[k]=m['textures_dir_rel']+'/'+k+'.png'
        assert set(['albedo','height','normal','metallic','roughness','emissive'])<=maps.keys()
        used=sorted({f['texture'] for e in LIB[key] for f in e['faces'].values()})
        slots={}
        binding={}
        for j in used:
            t=bb['textures'][j]
            data=base64.b64decode(t['source'].split(',')[1])
            w,h=t['width'],t['height']
            uv=[t['uv_width'],t['uv_height']]
            name=t['name']
            row=None
            ref=dict(source_slot=j)
            if j==0 and i in ('16','17','18','19'):
                data=(REPO/maps['albedo']).read_bytes()
                name='albedo.png'
                ref.update(replace_with=maps['albedo'])
            if i=='09':
                row=int(t['frame_order'].split()[info['frame']])
            if i in ('30','31') and j==4:
                order=json.loads((REPO/'weapons'/m['folder']/'weapon.json').read_bytes())['flipbook']['frame_order'][info['clip']]
                row=order[min(len(order)-1,int(info['timestamp_s']*10))]
            if row is not None:
                h=uv[1]
                out=io.BytesIO()
                Image.open(io.BytesIO(data)).crop((0,row*h,w,(row+1)*h)).save(out,'PNG')
                data=out.getvalue()
                name='row%02d_'%row+name
                ref.update(fixed_row=row)
            slots[j]=len(tex)
            binding[j]=dict(ref,scene_slot=len(tex),uv_size=uv)
            tex.append(slot(len(tex),i+'_'+name,data,w,h,uv,glow=t.get('render_mode')=='emissive',fps=t.get('fps',10)))
        for e in LIB[key]:
            e['faces']={s:dict(f,texture=slots[f['texture']]) for s,f in e['faces'].items()}
        d,group,_,x,y,z,yaw=next(r for r in PLACES if r[2]==key)
        info.update({k:m[k] for k in ('id','name_en','name_zh','bbmodel','textures_dir','cubes','wing','variant')},
                    master=m['bbmodel_rel'],group=group,asset='Assets/'+key+'.bbmodel',scale=1.0,
                    x_bb=x,y_bb=y,z_bb=z,yaw_deg=yaw,maps=maps,source_slot_to_scene=slots,
                    face_bindings=binding,source_textures=[{k:v for k,v in t.items() if k not in ('source','path','relative_path')} for t in bb['textures']],
                    hidden_indices=[j for j,e in enumerate(LIB[key]) if not e['visibility']])
    return dict(textures=tex,texture_groups=groups),arch

def document(name,mats):
    return dict(meta=dict(format_version='5.0',model_format='free',box_uv=False),name=name,
            model_identifier=name.lower(),resolution=dict(width=paint.SIZE,height=paint.SIZE),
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
def export(records):
    mats,arch=textures(records)
    tex=mats['textures']
    empty=io.BytesIO()
    Image.new('RGBA',(1,1)).save(empty,'PNG')
    for k,es in LIB.items():
        for j,e in enumerate(es):
            e.pop('_mat',None)
            e['uuid']=uid(k+'/source/'+str(j))
        if k.startswith(('weapon','core_')):
            ids={f['texture'] for e in es for f in e['faces'].values()}
            ts=[tex[j] if j in ids else slot(j,'reserved_%02d.png'%j,empty.getvalue(),1,1,[1,1]) for j in range(max(ids)+1)]
            doc=document(k,dict(textures=ts,texture_groups=[]))
            doc['resolution']=dict(width=ts[max(5,min(ids))]['uv_width'],height=ts[min(ids)]['uv_height'])
        else:
            doc=document(k,dict(textures=tex[:5],texture_groups=mats['texture_groups']))
        doc['elements']=es
        group(doc,doc['outliner'],k,[0]*3).extend(e['uuid'] for e in es)
        save('Assets/'+k+'.bbmodel',doc)
    doc=document(TITLE,mats)
    districts={d:group(doc,doc['outliner'],d,[0]*3) for d in ZONES}
    with open('Guide/placements.csv','w',newline='') as fp:
        writer=csv.writer(fp)
        writer.writerow('district group asset x_bb y_bb z_bb yaw_deg scale elements'.split())
        for (d,n,k,p,items),row in zip(instances(),PLACES):
            group(doc,districts[d],n,p).extend(e['uuid'] for e in items)
            writer.writerow([d,n,k+'.bbmodel',*p,row[-1],1,len(items)])
            doc['elements'].extend(items)
    save(MODEL,doc)
    meta=dict(stage=1,bb_per_block=16,up='+Y',south='+Z',floor_y_bb=0,scene=str(MODEL.relative_to(ROOT)),
        placements='Guide/placements.csv',paths='weapons/ paths relative to repository root. Other paths relative to V4.',
        architecture=dict(maps=arch,albedo_slot=0,glow_slot=1,frames=8,fps=10,atlas_size=paint.SIZE),
        sampling='Nearest. Albedo and emission RGB sRGB, data maps linear, normal +Y. MER = metallic, max emission, roughness.',
        pose_convention='24 fps. Evaluate hierarchy, then rotate XYZ in order, subtract offset, yaw about Y and translate. Source order or explicit source_indices. Skip hidden_indices.',
        texture_policy='Resolve embedded maps by source slot and group in bbmodel. Respect fixed_row and replace_with. Use the variant maps for charged 16-19. For 17 take its animated strip from the selected project. Secondary UVs use native sizes.',
        texture_slots=[{k:t[k] for k in ('id','name','width','height','uv_width','uv_height','render_mode')} for t in tex],
        weapons=[r[1] for k,r in records.items() if k.startswith('weapon')],
        flame_cores=[r[1] for k,r in records.items() if k.startswith('core_')],
        total_weapon_cubes=sum(m['cubes'] for m in MANIFEST),artian_altar=ARTIAN)
    Path('Guide/scene_manifest.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False))

if __name__=='__main__':
    assert Path.cwd()==ROOT
    for folder in ('Assets','Textures','Model','Guide','Work','Preview'):Path(folder).mkdir(exist_ok=True)
    records=layout()
    paint.atlas(LIB)
    export(records)
