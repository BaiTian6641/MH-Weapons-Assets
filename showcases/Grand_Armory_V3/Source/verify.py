"""Independent verification from the serialized model, assets, placement table and source weapons."""
from build import *
import os
route=[[0,200],[0,-42],[0,0],[-158,0],[-158,8],[-288,8],[-288,-8],[-158,-8],[-158,0],
       [158,0],[158,-8],[288,-8],[288,8],[158,8],[158,0],[0,0],[0,200]]
def check():
    cmd='python3 _inputs/check_placements.py . Guide/placements.csv --scene Model/Grand_Armory_V3.bbmodel'
    proc=subprocess.run(cmd.split(),text=True,capture_output=True)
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
    arch=[e for n,k,items in sets if not k.startswith('weapon') for e in items]
    ortho=sum(all(abs(x%90)<1e-6 or abs(x%90-90)<1e-6 for x in e['rotation']) for e in arch)
    assert ortho/len(arch)>=.82
    bad,contacts=audit(sets)
    assert not bad and len(contacts)==20 and all(len(s)>=2 for s in contacts.values())
    maps=[base64.b64decode(t['source'].split(',')[1]) for t in bb['textures']]
    count=hidden=faces=0
    for m,meta in zip(MANIFEST,data['weapons']):
        orig=json.load(open(m['bbmodel']))
        k='weapon_'+m['folder']
        assert maps[meta['albedo_slot']]==Path(meta['maps']['albedo']).read_bytes()
        world=sections[k]
        assert len(world)==len(orig['elements'])==m['cubes']
        count+=len(world)
        for a,b in zip(orig['elements'],world):
            hidden+=not b['visibility']
            for s,f in a['faces'].items():
                assert b['faces'][s]==dict(f,texture=meta['source_slot_to_scene'][str(f['texture'])])
                faces+=1
        for s,t in meta['source_slot_to_scene'].items():
            if int(s)>0:assert maps[t]==base64.b64decode(orig['textures'][int(s)]['source'].split(',')[1])
    assert count==8362 and len(els)==count+len(arch)
    deck=min(e['origin'][1]-abs((rot(*e['rotation'])@np.diag(np.subtract(e['to'],e['from'])/2))[1]).sum() for e in sections['weapon_07_Arkveld_CB'])-BAYS[7][3]
    assert deck>=6
    # Continuous axis-aligned Minkowski sweeps. The three thresholds are the
    # only walkable overlays. Grow the swept height by their entire rise.
    allitems=[e for _,k,items in sets if not k.endswith('_threshold') for e in items]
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
        return [allitems[j]['name'] for j in idx[(abs(d)-r).max(1)<-EPS]]
    # Integer BB occupancy of one continuous flush ground surface.
    surface=set()
    for n,k,items in sets:
        if '_flag' in k or '_path' in k:
            e=items[0]
            assert e['to'][1]==0
            x,y,z=map(int,e['origin'])
            surface.update((i,j) for i in range(x-8,x+8) for j in range(z-8,z+8))
        if '_threshold' in k:assert max(e['to'][1] for e in items)==2
    for a,b in zip(route,route[1:]):
        assert a[0]==b[0] or a[1]==b[1]
        for w,h in [(16,34),(44,58)]:
            hit=sweep(a,b,w,h)
            assert not hit,(a,b,w,h,hit[:8])
        for x in range(min(a[0],b[0])-8,max(a[0],b[0])+8):
            for z in range(min(a[1],b[1])-8,max(a[1],b[1])+8):
                assert (x,z) in surface
    for a,b in [([0,200],[0,200]),([-120,0],[-120,0]),([120,0],[120,0])]:
        assert not sweep(a,b,64,66),(a,b,sweep(a,b,64,66))
    metrics=json.load(open('Preview/arch_audit.json'))
    assert not any(metrics[k] for k in ('checkers','orphans','atlas_orphans','atlas_checkers','uv_overlaps'))
    assert metrics['max_floor_delta_L_pct']<=24 and metrics['min_wall_floor_quiet_pct']>=80
    report=dict(stage=1,cubes=len(els),weapon_cubes=count,weapon_count=20,meshes=0,hidden_zero_scale_cubes=hidden,
        architecture_cubes=len(arch),orthogonal_pct=round(100*ortho/len(arch),3),asset_count=len(set(r['asset'] for r in assets)),
        placements=len(sets),texture_slots=len(maps),native_uv_faces=faces,check_placements=dict(command=cmd,exit_code=proc.returncode,element_diffs=0,stdout=proc.stdout.strip()),
        sat=dict(axes=15,epsilon_bb=EPS,includes_hidden=True,interplacement_penetrations=0,rack_contacts={k:sorted(s) for k,s in contacts.items()},
            arkveld_min_above_deck_bb=round(float(deck),6)),
        walkthrough=dict(body_bb=[16,32,16],eye_bb=26,route_xz_bb=route,clear_width_bb=44,clear_height_bb=56,portal_width_bb=64,portal_headroom_bb=64,max_step_bb=2,obstructions=0),
        deai=metrics,pose_corner_error_bb={m['id']:m['max_corner_error_bb'] for m in data['weapons']})
    print({k:v for k,v in report.items() if type(v)!=dict})
    Path('Preview/stage1_metrics.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
if __name__=='__main__':check()
