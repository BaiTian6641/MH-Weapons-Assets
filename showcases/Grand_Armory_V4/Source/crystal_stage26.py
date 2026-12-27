"""V3.1 crystal transfer. Run once in system Python and once in headless Blender."""
import sys, math, base64, shutil, subprocess
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from armory_common import *

BASE=OUTPUT/'Stage26'/'Baseline'
AUDIT='stage2_blender_audit.json'
TEX=REPO/'weapons/37_Shatterseal_GS/Textures'
CHANNELS=('albedo','metallic','roughness','normal','transmission')
VALUES={'IOR':1.52,'Coat Weight':.25,'Coat Roughness':.06,'Alpha':1.}
DEPTH={'max_bounces':16,'transmission_bounces':16,'transparent_max_bounces':16}

def baseline():
    BASE.mkdir(exist_ok=True,parents=True)
    if (BASE/AUDIT).is_file():return
    previous=read(ROOT/'Reviews'/AUDIT)
    assert previous['ok'] and previous['stage']==2.5
    assert sha(MASTER)==previous['master']['sha256']
    for key in KEYS:
        path=BATCH/(key+'.blend')
        sidecar=path.with_suffix('.json')
        assert sha(path)==previous['batches'][key]['sha256']==read(sidecar)['file_sha256']
        shutil.copyfile(sidecar,BASE/sidecar.name)
        if key in KEYS[:4]:shutil.copyfile(path,BASE/path.name)
    shutil.copyfile(MASTER,BASE/MASTER.name)
    for f in ['scene_manifest.json','stage2_manifest.json','stage2_cameras.csv']:
        shutil.copyfile(ROOT/'Guide'/f,BASE/f)
    shutil.copyfile(CACHE/'index.json',BASE/'index.json')
    write(BASE/AUDIT,previous)

def refresh():
    import io
    from PIL import Image
    import numpy as np
    from verify import placement_check
    baseline()
    meta=read(BASE/'scene_manifest.json')
    m=next(w for w in meta['weapons'] if w['id']=='37')
    src=read(REPO/m['bbmodel'])
    assert len(src['elements'])==430 and len(src['groups'])==55
    assert m['source_slot_to_scene']=={'0':73,'4':74}
    raw=src['textures'][0]['source']
    albedo=np.asarray(Image.open(io.BytesIO(base64.b64decode(raw.split(',')[1]))))
    assert np.array_equal(albedo,np.asarray(Image.open(TEX/'albedo.png')))
    trans=np.asarray(Image.open(TEX/'transmission.png'))
    assert not trans[albedo[:,:,3]==255].any() and trans.max()==242
    detail={}
    for path in (ROOT/m['asset'],ROOT/meta['scene']):
        before=path.read_bytes()
        bb=json.loads(before)
        old=bb['textures'][73]['source']
        assert bb['textures'][73]['name']=='37_albedo.png'
        assert bb['textures'][74]['source']==src['textures'][4]['source']
        assert before.count(old.encode())==1
        after=before.replace(old.encode(),raw.encode(),1)
        bb['textures'][73]['source']=raw
        assert json.loads(after)==bb
        if after!=before:
            tmp=path.with_suffix('.writing')
            tmp.write_bytes(after);tmp.replace(path)
        detail[path.name]=dict(cubes=len(bb['elements']),changed_slot=73,
            elements_sha256=hashlib.sha256(json.dumps(bb['elements'],separators=(',',':')).encode()).hexdigest(),
            sha256=sha(path))
    m['maps']['transmission']=str((TEX/'transmission.png').relative_to(REPO))
    path=ROOT/'Guide/scene_manifest.json'
    assert read(path) in (read(BASE/'scene_manifest.json'),meta)
    path.write_text(json.dumps(meta,indent=2,ensure_ascii=False))
    proc=placement_check()
    print(proc.stdout,proc.stderr)
    assert proc.returncode==0 and not (ROOT/'showcases').exists()
    write(ROOT/'Reviews/stage26_blockbench.json',dict(files=detail,placements=proc.stdout.strip(),
        exit_code=proc.returncode,embedded_albedo_matches=True,opaque_emitting_transmission_pixels=0,
        maps={c:sha(TEX/(c+'.png')) for c in CHANNELS}))

def crystal(sc):
    import bpy
    primary=[m for m in bpy.data.materials if m.get('source_slot')==73]
    assert len(primary)==2 and {m.get('variant') for m in primary}=={'','Mercury'}
    for ob in sc.objects:
        if ob.type=='MESH' and any(m in primary for m in ob.data.materials):
            assert ob.get('weapon')=='37'
    # Rebind nodes only on the two body materials. Never reload a shared image in place.
    maps={}
    for ch in CHANNELS:
        path=TEX/(ch+'.png')
        digest=sha(path)
        image=primary[0].node_tree.nodes[ch].image if ch!='transmission' else None
        if image is None or hashlib.sha256(image.packed_file.data).hexdigest()!=digest:
            image=bpy.data.images.load(str(path),check_existing=False)
            image.name='37 Crystal '+digest[:9]+' '+path.name
            image.colorspace_settings.name='sRGB' if ch=='albedo' else 'Non-Color'
            image.alpha_mode='CHANNEL_PACKED'
            image.pack()
        maps[ch]=image
    replaced=set()
    for mat in primary:
        tree=mat.node_tree
        nodes=tree.nodes
        bs=nodes['Pixel PBR']
        for label in ('metallic polish','roughness polish'):
            if nodes.get(label):nodes.remove(nodes[label])
        uv=nodes['albedo'].inputs['Vector'].links[0].from_socket
        tr=nodes.new('ShaderNodeTexImage')
        tr.name=tr.label='transmission';tr.location=(-650,-1400)
        tree.links.new(uv,tr.inputs['Vector'])
        for ch,img in maps.items():
            node=nodes[ch]
            if node.image and node.image!=img:replaced.add(node.image)
            node.image=img;node.interpolation='Closest';node.extension='EXTEND'
            node['sha256']=sha(TEX/(ch+'.png'))
        for channel,socket in [('albedo','Base Color'),('metallic','Metallic'),('roughness','Roughness'),('transmission','Transmission Weight')]:
            tree.links.new(nodes[channel].outputs['Color'],bs.inputs[socket])
        for socket,value in VALUES.items():bs.inputs[socket].default_value=value
        mat['shatterseal_finish']='V3.1 Crystal'
    for img in replaced:
        if not img.users:bpy.data.images.remove(img)
    for k,v in DEPTH.items():setattr(sc.cycles,k,max(v,getattr(sc.cycles,k)))
    sc['crystal_stage']=2.6
    bpy.ops.file.pack_all()
    assert not list(bpy.utils.blend_paths(absolute=True,packed=False))

def repack():
    import bpy
    assert bpy.app.version==(5,3,1)
    old=read(BASE/AUDIT)
    for key in KEYS[4:]:
        assert sha(BATCH/(key+'.blend'))==old['batches'][key]['sha256']
        assert sha(BATCH/(key+'.json'))==sha(BASE/(key+'.json'))
    for key in [KEYS[2],KEYS[0],KEYS[1],KEYS[3],None]:
        dest=MASTER if key is None else BATCH/(key+'.blend')
        origin=BASE/dest.name
        ref=old['master'] if key is None else old['batches'][key]
        assert sha(origin)==ref['sha256']
        bpy.ops.wm.open_mainfile(filepath=str(origin),load_ui=False,use_scripts=False)
        bpy.context.preferences.filepaths.save_version=0
        bpy.context.preferences.filepaths.file_preview_type='NONE'
        scene=bpy.context.scene
        assert scene.camera.name==(key or MOVIE)
        crystal(scene)
        tmp=BASE.parent/dest.name
        assert 'FINISHED' in bpy.ops.wm.save_as_mainfile(filepath=str(tmp),copy=True,compress=True,relative_remap=False)
        tmp.replace(dest)
        digest=sha(dest)
        if key:
            doc=read(BASE/(key+'.json'))
            doc.update(stage=2.6,shatterseal='V3.1 Crystal',file_sha256=digest)
            write(dest.with_suffix('.json'),doc)
        print('Packed',dest.name,digest,flush=True)

if __name__=='__main__':
    if 'bpy' in sys.modules:repack()
    else:refresh()
