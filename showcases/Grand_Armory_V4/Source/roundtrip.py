"""Replay source poses with the provided preview evaluator and compare serialized world corners."""
from core import *
from PIL import Image
import io
def leaves(nodes):
    for node in nodes:
        if isinstance(node,str):yield node
        else:yield from leaves(node['children'])
def run():
    scene=json.loads(MODEL.read_bytes())
    meta=json.load(open('Guide/scene_manifest.json'))
    book={}
    for g in scene['groups']:book[g['uuid']]=g['name']
    inst={book[i['uuid']]:list(leaves(i['children'])) for d in scene['outliner'] for i in d['children']}
    cubes={e['uuid']:e for e in scene['elements']}
    signs=A([[.5 if i&(1<<axis) else -.5 for axis in range(3)] for i in range(8)])
    result={}
    for m in meta['weapons']+meta['flame_cores']:
        src=BBScene(REPO/m['bbmodel'])
        _,pts=src.collect_quads(m['clip'],m['timestamp_s'])
        ids=[n for n in leaves(src.bb['outliner']) if n not in m['hidden']]
        assert len(ids)*8==len(pts)
        mapping=dict(zip(ids,pts.reshape(-1,8,3)))
        yaw=rot(0,m['yaw_deg'],0)
        pos=A([m['x_bb'],m['y_bb'],m['z_bb']])
        ref=rot(*m['mount_zyx_deg'])
        err=[];exact=[];posed={}
        indices=m['source_indices'] or range(len(src.bb['elements']))
        for index,world in zip(indices,inst[m['group']]):
            orig=src.bb['elements'][index]
            e=cubes[world]
            n=orig['uuid']
            assert e['visibility']==(n in mapping)
            if n not in mapping:continue
            target=(mapping[n]@ref.T-m['subtract_bb'])@yaw.T+pos
            reconstructed=(signs*np.subtract(e['to'],e['from']))@rot(*e['rotation']).T+e['origin']
            posed[n]=reconstructed
            err.append(float(np.linalg.norm(target-reconstructed,axis=1).max()))
            if n in m['exact_affine_overrides']:
                reconstructed=signs@A(m['exact_affine_overrides'][n]['edge_vectors_columns_bb']).T@yaw.T+e['origin']
            exact.append(float(np.linalg.norm(target-reconstructed,axis=1).max()))
        result[m['id']]=dict(visible_corners=len(err)*8,baked_max_bb=max(err),with_overrides_max_bb=max(exact))
        if m['id'] in ('25','33'):
            # Measure the full glaive along the placed spar, excluding cuff and insect.
            root=next(g for g in src.bb['outliner'] if src.groups[g['uuid']]['name']=='glaive_root')
            shaft=[e['uuid'] for e in src.bb['elements'] if e['name']=='shaft' or
                   e['name'] in ('straight_shaft_01_spar','straight_shaft_02_handle','straight_shaft_04_reed')]
            def axis(k):
                direction=posed[k][1]-posed[k][0]
                return direction/np.linalg.norm(direction)
            direction=axis(shaft[0])
            alignment=max(np.linalg.norm(np.cross(direction,axis(k))) for k in shaft)
            assert alignment<1e-7 and len(shaft)>=2
            length=np.ptp(np.vstack([posed[k] for k in leaves(root['children'])])@direction)
            assert abs(length-{'25':60,'33':63}[m['id']])<1e-6,(m['id'],length)
            result[m['id']].update(glaive_length_bb=float(length),max_shaft_axis_sine=float(alignment))
        assert max(exact)<1e-6,(m['id'],max(exact))
    for i,t in enumerate(scene['textures']):
        im=Image.open(io.BytesIO(base64.b64decode(t['source'].split(',')[1])))
        assert im.size==(t['width'],t['height'])
        im.verify()
    n=meta["architecture"]["atlas_size"]
    for k,path in meta['architecture']['maps'].items():
        im=Image.open(path)
        assert im.size==(n,8*n if k=='emissive_anim' else n)
        if k=='emissive_anim':
            frames=A(im).reshape(8,n,n,4)
            assert all(not np.array_equal(a,b) for a,b in itertools.combinations(frames,2))
    print('Pose corners',sum(r['visible_corners'] for r in result.values()),'max BB',max(r['baked_max_bb'] for r in result.values()),'affine',max(r['with_overrides_max_bb'] for r in result.values()))
    Path('Preview/pose_readback.json').write_text(json.dumps(result,indent=2))
if __name__=='__main__':run()
