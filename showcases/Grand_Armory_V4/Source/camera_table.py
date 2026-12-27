"""Audit digest comparison and compact, human-readable camera positions."""
import sys,csv
sys.dont_write_bytecode=True
from armory_common import *
a=read(ROOT/'Reviews/stage2_blender_audit.json')
assert a['ok'] and len(a['batches'])==11 and a['master']['sha256']==sha(MASTER)
assert len(list(BATCH.glob('*.blend')))==len(list(BATCH.glob('*.json')))==11
for key in KEYS:
    path=BATCH/(key+'.blend')
    b=a['batches'][key]
    assert sha(path)==b['sha256']==read(path.with_suffix('.json'))['file_sha256']
    assert path.stat().st_size==b['bytes']
    assert not any(b[k] for k in ('drivers','smooth_faces','collisions','unpacked_paths'))
    print(key,b['bytes'],sum(s.get('neighbor_hits',0) for s in b.get('framing',{}).values() if isinstance(s,dict)))
print('master',MASTER.stat().st_size,'payload total',sum(b['bytes'] for b in a['batches'].values()))
with (ROOT/'Guide/stage2_cameras.csv').open('w',newline='') as file:
    table=csv.writer(file)
    table.writerow('batch frame x_bb y_bb z_bb x_m y_m z_m direction_x direction_y direction_z lens_mm ortho_width_m shift_x shift_y'.split())
    for key in KEYS:
        b=a['batches'][key]
        for pose in b['path'] if key==MOVIE else [b['camera']]:
            values=[*pose['bb'],*pose['m'],*pose['forward_m']]
            table.writerow([key,pose['frame'],*(round(c,8) for c in values),round(pose['lens_mm'],6) if key!=KEYS[0] else '',pose['ortho_width_m'] if key==KEYS[0] else '',*pose['shift_xy']])

write(ROOT/'Guide/stage2_manifest.json',dict(stage=a['stage'],blender=a['version'],master=dict(file=MASTER.name,sha256=a['master']['sha256']),
    root='renders/Grand_Armory_V4',batches={key:dict(file='Batches/'+key+'.blend',
        sha256=a['batches'][key]['sha256'],pilot=request_for(key,True),production=request_for(key,False)) for key in KEYS}))
