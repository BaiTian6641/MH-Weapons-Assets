"""Replay source poses with the provided preview evaluator and compare serialized world corners."""
from build import *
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
    for m in meta['weapons']:
        src=BBScene(Path(m['bbmodel']))
        _,pts=src.collect_quads(m['clip'],m['timestamp_s'])
        ids=[n for n in leaves(src.bb['outliner']) if n not in m['hidden']]
        assert len(ids)*8==len(pts)
        mapping=dict(zip(ids,pts.reshape(-1,8,3)))
        yaw=rot(0,m['yaw_deg'],0)
        pos=A([m['x_bb'],m['y_bb'],m['z_bb']])
        ref=rot(*m['mount_zyx_deg'])
        err=[];exact=[]
        for orig,world in zip(src.bb['elements'],inst[m['group']]):
            e=cubes[world]
            n=orig['uuid']
            assert e['visibility']==(n in mapping)
            if n not in mapping:continue
            target=(mapping[n]@ref.T-m['subtract_bb'])@yaw.T+pos
            reconstructed=(signs*np.subtract(e['to'],e['from']))@rot(*e['rotation']).T+e['origin']
            err.append(float(np.linalg.norm(target-reconstructed,axis=1).max()))
            if n in m['exact_affine_overrides']:
                reconstructed=signs@A(m['exact_affine_overrides'][n]['edge_vectors_columns_bb']).T@yaw.T+e['origin']
            exact.append(float(np.linalg.norm(target-reconstructed,axis=1).max()))
        result[m['id']]=dict(visible_corners=len(pts),baked_max_bb=max(err),with_overrides_max_bb=max(exact))
        assert max(exact)<1e-6,(m['id'],max(exact))
    for i,t in enumerate(scene['textures']):
        im=Image.open(io.BytesIO(base64.b64decode(t['source'].split(',')[1])))
        assert im.size==(t['width'],t['height'])
        im.verify()
    for k,path in meta['architecture']['maps'].items():
        im=Image.open(path)
        assert im.size==(1024,8192 if k=='emissive_anim' else 1024)
        if k=='emissive_anim':
            frames=A(im).reshape(8,1024,1024,4)
            assert all(not np.array_equal(a,b) for a,b in itertools.combinations(frames,2))
    print('Pose corners',sum(r['visible_corners'] for r in result.values()),'max BB',max(r['baked_max_bb'] for r in result.values()),'affine',max(r['with_overrides_max_bb'] for r in result.values()))
    Path('Preview/pose_readback.json').write_text(json.dumps(result,indent=2))
if __name__=='__main__':run()
