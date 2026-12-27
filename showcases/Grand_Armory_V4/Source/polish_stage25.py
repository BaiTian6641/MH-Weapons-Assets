"""Patch the approved packed files in place, always starting from the pilot baseline."""
import sys, math, shutil
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from armory_common import *
import bpy
from mathutils import Vector
assert bpy.app.version==(5,3,1)
FLAGS=(KEYS[0],KEYS[6],KEYS[9])
BASE=OUTPUT/'Stage25'/'Baseline'
BASE.mkdir(exist_ok=True,parents=True)
snapshot=BASE/'stage2_blender_audit.json'
if not snapshot.exists():
    old=read(ROOT/'Reviews'/snapshot.name)
    assert old['ok'] and old['stage']==2
    for k in KEYS:
        p=BATCH/(k+'.blend')
        assert sha(p)==old['batches'][k]['sha256']==read(p.with_suffix('.json'))['file_sha256']
        assert sha(p)==read(ROOT/'Reviews/RayFlock/Pilot'/(k+'.json'))['source_sha256']
        shutil.copyfile(p.with_suffix('.json'),BASE/(k+'.json'))
        if k in FLAGS:shutil.copyfile(p,BASE/p.name)
    assert sha(MASTER)==old['master']['sha256']
    shutil.copyfile(MASTER,BASE/MASTER.name)
    for f in ['stage2_manifest.json','stage2_cameras.csv']:shutil.copyfile(ROOT/'Guide'/f,BASE/f)
    write(snapshot,old)
old=read(snapshot)
for k in set(KEYS)-set(FLAGS):
    assert sha(BATCH/(k+'.blend'))==old['batches'][k]['sha256']
    assert sha(BATCH/(k+'.json'))==sha(BASE/(k+'.json'))

def frame_altar(sc):
    cam=sc.objects[KEYS[9]]
    eye=Vector((561,26,-3))
    pitch=math.atan2(17,math.hypot(174,4))+math.radians(2)
    cam.location=(eye.x/16,-eye.z/16,eye.y/16)
    cam.rotation_euler=Vector((math.cos(pitch),0,math.sin(pitch))).to_track_quat('-Z','Y').to_euler()
    cam.data.lens=30.5
    cam.data.shift_x=-.006
    cam.data.shift_y=.032
    cam['featured']=['17','25']
    cam['aim_bb']=[707.,26+146*math.tan(pitch),-3.]
    return dict(eye_bb=list(eye),pitch_deg=math.degrees(pitch),advance_bb=28,lens_mm=30.5,
                shift_xy=[cam.data.shift_x,cam.data.shift_y],featured=['17','25','Artian pillars'])

def museum_keys(sc,master):
    # Keep the original wall illumination. Only the added 45% reaches the linked display.
    lights=bpy.data.collections['Illumination']
    changes={}
    for ident in ('29','30','31'):
        receivers=next(c for c in bpy.data.collections if c.name.startswith('weapon_'+ident+'_'))
        assert receivers.objects and all(o.get('weapon')==ident for o in receivers.objects)
        # 29 has an area key and edge in the pilot. Use their powers and aim as references.
        refs=('Gallery key','Tempered edge') if ident=='29' else ('Steel rim','Amber rim')
        for source,role,color in zip(refs,('Steel','Crimson'),((.54,.78,1),(1,.235,.155))):
            ref=sc.objects[ident+' '+source]
            name='07 '+ident+' '+role
            data=bpy.data.lights.new(name,'SPOT')
            lamp=bpy.data.objects.new(name,data)
            lights.objects.link(lamp)
            lamp.matrix_world=ref.matrix_world.copy()
            data.energy=ref.data.energy*.45
            data.color=color
            data.shadow_soft_size=.25
            data.spot_size=math.radians(74 if ident=='29' else 65)
            data.spot_blend=.62
            lamp.light_linking.receiver_collection=receivers
            lamp.hide_render=lamp.hide_viewport=master
            lamp['pilot_reference']=ref.name
            changes[name]=dict(source=ref.name,source_w=ref.data.energy,extra_w=data.energy,
                               receiver=receivers.name,enabled=not master)
    return changes

def patch(k=None):
    master=k is None
    dest=MASTER if master else BATCH/(k+'.blend')
    src=BASE/dest.name
    assert sha(src)==(old['master'] if master else old['batches'][k])['sha256']
    bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False,use_scripts=False)
    sc=bpy.context.scene
    assert sc.camera.name==(MOVIE if master else k)
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.preferences.filepaths.file_preview_type='NONE'
    changes={}
    if master or k==KEYS[0]:
        fills=changes['overview_w']={}
        for area in ('NW','East'):
            ob=sc.objects['Diorama '+area]
            assert ob.hide_render==master
            ob.data.energy*=1.2
            fills[area]=ob.data.energy
    if master or k==KEYS[6]:changes['spot_lifts']=museum_keys(sc,master)
    if master or k==KEYS[9]:changes['altar']=frame_altar(sc)
    sc['polish_stage']=2.5
    bpy.context.view_layer.update()
    assert not list(bpy.utils.blend_paths(absolute=True,packed=False))
    temp=BASE.parent/dest.name
    assert 'FINISHED' in bpy.ops.wm.save_as_mainfile(filepath=str(temp),copy=True,compress=True,relative_remap=False)
    temp.replace(dest)
    digest=sha(dest)
    if not master:
        data=read(BASE/(k+'.json'))
        data.update(stage=2.5,polish=changes,file_sha256=digest)
        if k==KEYS[9]:
            cam=sc.camera
            data['coordinates'].update(position_m=list(cam.location),eye_bb=changes['altar']['eye_bb'],
                rotation_xyz=list(cam.rotation_euler),lens_mm=cam.data.lens,shift_xy=changes['altar']['shift_xy'])
        write(dest.with_suffix('.json'),data)
    print('Repacked',dest.name,digest,flush=True)
for key in [KEYS[9],KEYS[6],KEYS[0],None]:patch(key)
