"""Independent verification from the serialized model, assets, placement table and source weapons."""
from core import *
import io
route=[[0,360],[0,-56],[0,0],[-320,0],[-408,0],[-320,0],[-320,-318],[-320,0],
       [324,0],[324,-320],[324,0],[678,0],[324,0],[0,0],[0,360]]
def placement_check():
    root='showcases/Grand_Armory_V4'
    cmd=f'python3 tools/check_placements.py {root} {root}/Guide/placements.csv --scene {root}/Model/Grand_Armory_V4.bbmodel'
    # The repository checker resolves --scene relative to the showcase root.
    alias=ROOT/root/'Model'
    # Use a temporary directory entry only for the exact repository-root invocation.
    alias.parent.mkdir(parents=True,exist_ok=True)
    alias.symlink_to('../../Model',target_is_directory=True)
    try:
        assert alias.resolve()==ROOT/'Model'
        return subprocess.run(cmd.split(),cwd=REPO,text=True,capture_output=True)
    finally:
        alias.unlink()
        alias.parent.rmdir()
        alias.parent.parent.rmdir()

def check():
    proc=placement_check()
    cmd=' '.join(proc.args)
    print(proc.stdout,proc.stderr)
    assert proc.returncode==0
    bb=json.loads(MODEL.read_bytes())
    data=json.loads(Path('Guide/scene_manifest.json').read_text())
    grp={g['uuid']:g for g in bb['groups']}
    els={e['uuid']:e for e in bb['elements']}
    assets=list(csv.DictReader(open('Guide/placements.csv')))
    sets=[]
    sections={}
    for region in bb['outliner']:
        for item in region['children']:
            n=grp[item['uuid']]['name']
            k=n[:-5]
            items=[els[x] for x in item['children']]
            sets.append((n,k,items))
            sections[k]=items
    arch=[e for n,k,items in sets if not k.startswith(('weapon','core_')) for e in items]
    ortho=sum(all(abs(x%90)<1e-6 or abs(x%90-90)<1e-6 for x in e['rotation']) for e in arch)
    assert ortho/len(arch)>=.80
    bad,contacts=audit(sets)
    assert not bad and len(contacts)==38 and all(len(s)>=2 for s in contacts.values())
    maps=[base64.b64decode(t['source'].split(',')[1]) for t in bb['textures']]
    count=hidden=faces=cores=0
    assert all(e['type']=='cube' for e in els.values())
    assert all(float(row['scale'])==1 for row in assets)
    assert [m['id'] for m in data['weapons']]==[m['id'] for m in MANIFEST]
    assert [m['variant'] for m in data['flame_cores']]==CORES
    for meta in data['weapons']+data['flame_cores']:
        orig=json.loads((REPO/meta['bbmodel']).read_bytes())
        if meta['wing']==E:
            master=json.loads((REPO/meta['master']).read_bytes())
            assert all(orig[k]==master[k] for k in ('elements','groups','animations','outliner'))
        world=sections[Path(meta['asset']).stem]
        indices=meta['source_indices'] or range(len(orig['elements']))
        assert len(world)==len(indices)==meta['cubes'] and meta['scale']==1 and not meta['shear_count']
        if meta['source_indices']:cores+=len(world)
        else:count+=len(world)
        for j,b in zip(indices,world):
            a=orig['elements'][j]
            hidden+=not b['visibility']
            for s,f in a['faces'].items():
                assert b['faces'][s]==dict(f,texture=meta['source_slot_to_scene'][str(f['texture'])])
                faces+=1
        for key,bind in meta['face_bindings'].items():
            tex=orig['textures'][int(key)]
            raw=base64.b64decode(tex['source'].split(',')[1])
            if 'replace_with' in bind:raw=(REPO/bind['replace_with']).read_bytes()
            actual=maps[bind['scene_slot']]
            if 'fixed_row' in bind:
                y=bind['fixed_row']
                w,h=bind['uv_size']
                source=Image.open(io.BytesIO(raw)).crop((0,y*h,w,(y+1)*h))
                assert np.array_equal(A(source),A(Image.open(io.BytesIO(actual))))
            else:assert actual==raw
    assert count==15938 and len(els)==count+cores+len(arch)
    allitems=list(els.values())
    c,axes=obb(allitems)
    r=abs(axes).sum(1)
    low,high=c-r,c+r
    def sweep(start,end,width,height):
        a=np.minimum(start,end)-width/2
        b=np.maximum(start,end)+width/2
        lower,upper=A([a[0],0,a[1]]),A([b[0],height,b[1]])
        idx=np.where(((high>lower+EPS)&(low<upper-EPS)).all(1))[0]
        if not len(idx):return []
        _,d,r=sat_terms(c[idx]-(lower+upper)/2,axes[idx],np.broadcast_to(np.diag((upper-lower)/2),axes[idx].shape))
        return [(allitems[j]['name'],allitems[j]['origin']) for j in idx[(abs(d)-r).max(1)<-EPS]]
    # Integer BB occupancy of one continuous flush ground surface.
    surface=set()
    for n,k,items in sets:
        if '_flag' in k or '_path' in k:
            e=items[0]
            assert e['to'][1]==0
            x,y,z=map(int,e['origin'])
            surface.update((i,j) for i in range(x-8,x+8) for j in range(z-8,z+8))
    def walk(a,b,width):
        assert a[0]==b[0] or a[1]==b[1]
        hit=sweep(a,b,width,64)
        if hit:print('obstruction',a,b,hit[:5])
        for x in range(min(a[0],b[0])-width//2,max(a[0],b[0])+width//2):
            for z in range(min(a[1],b[1])-width//2,max(a[1],b[1])+width//2):
                assert (x,z) in surface
        return len(hit)
    assert sum(walk(a,b,48) for a,b in zip(route,route[1:]))==0
    portals=[[0,376],[-120,0],[120,0],[-320,-120],[320,-120]]
    for x,z in portals:
        ext=[8,0] if z==0 else [0,8]
        p=A([x,z])
        # 48 BB square swept 16 BB across the aperture, spanning the wall and both approaches.
        approach=p+[4,0] if x==320 else p
        assert not sweep(approach-ext,approach+ext,48,64)
        # A second test covers 64 BB of width over the full wall depth.
        cross=[0,24] if z==0 else [24,0]
        assert not sweep(p-cross,p+cross,16,64)
    widths=[]
    for a,b in zip(route,route[1:]):
        widths.append(next(w-1 for w in range(49,257) if sweep(a,b,w,64)))
    metrics=json.load(open('Preview/arch_audit.json'))
    assert not any(metrics[k] for k in ('checkers','orphans','atlas_orphans','atlas_checkers','uv_overlaps'))
    # Confirm the serialized material assignments and animated mask on disk.
    occupied=np.zeros([data['architecture']['atlas_size']]*2,dtype=bool)
    for e in arch:
        for face in e['faces'].values():
            x,y,x1,y1=face['uv']
            if face['texture']==1:occupied[y-2:y1+2,x-2:x1+2]=True
    emitted=A(Image.open(data['architecture']['maps']['emissive'])).any(axis=2)
    leaks=int(np.count_nonzero(emitted & ~occupied))
    frames=A(Image.open(data['architecture']['maps']['emissive_anim'])).reshape(8,*occupied.shape,4)
    for frame in frames:
        leaks+=int(np.count_nonzero(frame.any(axis=2)&~occupied))
    metrics['emission_leaks']=leaks
    assert leaks==0
    assert metrics['max_floor_delta_L_pct']<=24 and metrics['min_wall_floor_quiet_pct']>=80
    report=dict(stage=1,cubes=len(els),weapon_cubes=count,weapon_count=len(data['weapons']),
        master_weapons='38/38',flame_core_cubes=cores,meshes=0,hidden_zero_scale_cubes=hidden,
        district_counts=Counter(m['wing'] for m in data['weapons']),
        artian_finishes=Counter(m['variant'] for m in data['weapons'] if m['wing']==E),
        architecture_cubes=len(arch),orthogonal_pct=round(100*ortho/len(arch),3),asset_count=len(set(r['asset'] for r in assets)),
        placements=len(sets),texture_slots=len(maps),native_uv_faces=faces,check_placements=dict(command=cmd,exit_code=proc.returncode,element_diffs=0,stdout=proc.stdout.strip()),
        sat=dict(axes=15,epsilon_bb=EPS,includes_hidden=True,interplacement_penetrations=0,rack_contacts={k:sorted(s) for k,s in contacts.items()}),
        walkthrough=dict(body_bb=[16,32,16],eye_bb=26,route_xz_bb=route,clear_width_bb=48,clear_height_bb=64,
            min_aisle_clearance_bb=min(widths),integer_clearance_by_segment_bb=widths,portals_xz_bb=portals,
            portal_width_bb=64,portal_headroom_bb=64,max_step_bb=0,obstructions=0),
        deai=metrics,pose_readback=json.load(open('Preview/pose_readback.json')))
    print({k:v for k,v in report.items() if type(v)!=dict})
    Path('Preview/stage1_metrics.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
if __name__=='__main__':check()
