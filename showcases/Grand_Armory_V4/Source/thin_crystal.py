"""Headless 2.6b delta on the five verified crystal payloads. No model export."""
import sys,shutil
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from armory_common import *

BASELINE=OUTPUT/'Stage26b'/'Baseline'
REPORT='stage2_blender_audit.json'
SETTINGS={'IOR':1.09,'Coat Weight':.38,'Coat Roughness':.05}
RIM='37 Mercury catchlight'
WASH='37 Apse silver-cyan wash'
WALL_RGB=(.72,.88,1.)
WALL_POWER=18.0
RIM_POS=(84,57,-116)
RIM_TARGET=(44,57,-156)
WASH_POS=(66,56,-152)
WASH_TARGET=(48,56,-176)

def bb_hashes():
    return {str(p.relative_to(ROOT)):sha(p) for folder in ['Assets','Model']
            for p in sorted((ROOT/folder).glob('*.bbmodel'))}

def archive():
    BASELINE.mkdir(exist_ok=True,parents=True)
    if not (BASELINE/REPORT).exists():
        a=read(ROOT/'Reviews'/REPORT)
        assert a['ok'] and a['stage']==2.6 and sha(MASTER)==a['master']['sha256']
        for k in KEYS:
            path=BATCH/(k+'.blend')
            meta=path.with_suffix('.json')
            assert sha(path)==a['batches'][k]['sha256']==read(meta)['file_sha256']
            shutil.copyfile(meta,BASELINE/meta.name)
            if k in KEYS[:4]:shutil.copyfile(path,BASELINE/path.name)
        shutil.copyfile(MASTER,BASELINE/MASTER.name)
        for f in ['stage2_manifest.json','stage2_cameras.csv','scene_manifest.json']:
            shutil.copyfile(ROOT/'Guide'/f,BASELINE/f)
        write(BASELINE/'bb_hashes.json',bb_hashes())
        write(BASELINE/REPORT,a)
    a=read(BASELINE/REPORT)
    for k in KEYS[4:]:
        assert sha(BATCH/(k+'.blend'))==a['batches'][k]['sha256']
        assert sha(BATCH/(k+'.json'))==sha(BASELINE/(k+'.json'))
    assert bb_hashes()==read(BASELINE/'bb_hashes.json')
    return a

def place(ob,eye,target):
    from mathutils import Vector
    def world(v):return Vector((v[0],-v[2],v[1]))/16
    ob.location=world(eye)
    ob.rotation_euler=(world(target)-ob.location).to_track_quat('-Z','Y').to_euler()

def patch(sc):
    import bpy
    assert sc.get('crystal_stage')==2.6
    body=[m for m in bpy.data.materials if m.get('source_slot')==73]
    assert len(body)==2
    for m in body:
        t=m.node_tree
        bs=t.nodes['Pixel PBR']
        for name,val in SETTINGS.items():bs.inputs[name].default_value=val
        t.links.new(t.nodes['albedo'].outputs['Alpha'],bs.inputs['Alpha'])
        mul=t.nodes.new('ShaderNodeMath')
        mul.operation='MULTIPLY'
        mul.name=mul.label='Thin crystal transmission'
        mul.location=(-105,-1200)
        mul.inputs[1].default_value=.55
        t.links.new(t.nodes['transmission'].outputs['Color'],mul.inputs[0])
        t.links.new(mul.outputs[0],bs.inputs['Transmission Weight'])
        m['thin_crystal']=True
    assert (sc.cycles.max_bounces,sc.cycles.transmission_bounces,sc.cycles.transparent_max_bounces)==(16,16,16)
    rim=sc.objects[RIM]
    assert rim.data.energy==36
    rim.data.energy*=.65
    place(rim,RIM_POS,RIM_TARGET)
    rim.light_linking.receiver_collection=bpy.data.collections['weapon_37_Shatterseal_GS']
    # Assign only the obsidian backplate, inset masonry and the two stem assemblies.
    # The receiver collection is referenced by the lamp, never instanced in the scene.
    receivers=bpy.data.collections.new('37 Backplate and stem receivers')
    for ob in sc.objects:
        if ob.type!='MESH':continue
        if ob.name.startswith('auric_mirror_') and any(i in (2964,2965,2966,3009,3010) for i in ob['cube_ids']):
            receivers.objects.link(ob)
        if ob.name.startswith('stand_37_') and any(6965<=i<=6970 for i in ob['cube_ids']):
            receivers.objects.link(ob)
    assert len(receivers.objects)>1
    data=bpy.data.lights.new(WASH,'AREA')
    wash=bpy.data.objects.new(WASH,data)
    bpy.data.collections['Illumination'].objects.link(wash)
    data.shape='RECTANGLE';data.size=.65;data.size_y=3.1
    data.energy=WALL_POWER;data.color=WALL_RGB
    data.specular_factor=0
    place(wash,WASH_POS,WASH_TARGET)
    wash.light_linking.receiver_collection=receivers
    bpy.context.view_layer.update()
    assert not list(bpy.utils.blend_paths(absolute=True,packed=False))

def run():
    import bpy
    assert bpy.app.version==(5,3,1)
    old=archive()
    for key in [KEYS[2],KEYS[0],KEYS[1],KEYS[3],None]:
        path=BATCH/(key+'.blend') if key else MASTER
        src=BASELINE/path.name
        assert sha(src)==(old['batches'][key] if key else old['master'])['sha256']
        bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False,use_scripts=False)
        bpy.context.preferences.filepaths.save_version=0
        bpy.context.preferences.filepaths.file_preview_type='NONE'
        sc=bpy.context.scene
        assert sc.camera.name==(key or MOVIE)
        patch(sc)
        tmp=BASELINE.parent/path.name
        assert 'FINISHED' in bpy.ops.wm.save_as_mainfile(filepath=str(tmp),copy=True,compress=True,relative_remap=False)
        tmp.replace(path)
        digest=sha(path)
        if key:
            sidecar=read(src.with_suffix('.json'))
            sidecar.update(file_sha256=digest,stage='2.6b',shatterseal='V3.1 Thin crystal')
            write(path.with_suffix('.json'),sidecar)
        print('Repacked',path.name,digest,flush=True)
if __name__=='__main__':run()
