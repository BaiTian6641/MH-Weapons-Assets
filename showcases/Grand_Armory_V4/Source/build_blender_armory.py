"""Blender 5.3.1 background assembly only. No render operations."""
import sys,math,os,subprocess,collections
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from armory_common import *
import bpy,numpy as np
from mathutils import Vector
assert bpy.app.version==(5,3,1)
if '--prepared' not in sys.argv:
    subprocess.run(['/usr/bin/python3','-B',str(ROOT/'Source/prepare_stage2.py')],cwd=ROOT,check=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
bpy.context.preferences.filepaths.file_preview_type="NONE"
sc=bpy.context.scene
sc.name='Grand Armory V4'
sc.unit_settings.system='METRIC'; sc.unit_settings.scale_length=1
sc.render.engine='CYCLES'
sc.render.image_settings.file_format='PNG'
sc.render.image_settings.color_mode='RGB'
sc.render.image_settings.color_depth='8'
sc.render.fps=24;sc.render.fps_base=1
sc.render.filepath='//Armory_'
sc.render.resolution_percentage=100
sc.render.use_persistent_data=False
sc.view_settings.view_transform='AgX'
sc.view_settings.look='AgX - Medium High Contrast'
sc.view_settings.exposure=-.35
sc.cycles.device='GPU';sc.cycles.use_adaptive_sampling=False
sc.cycles.max_bounces=7;sc.cycles.diffuse_bounces=3;sc.cycles.glossy_bounces=3
sc.cycles.sample_clamp_indirect=5
sc.cycles.use_denoising=True;sc.cycles.denoiser='OPENIMAGEDENOISE'
sc.cycles.seed=173;sc.cycles.use_animated_seed=False;sc.frame_start=1;sc.frame_end=300
idx=read(CACHE/'index.json')
geo=np.load(CACHE/'geometry.npz')
xyz,uv,slots,groups,q=[geo[k] for k in ('xyz','uv','slots','group','q')]
manifest=read(ROOT/'Guide/scene_manifest.json')
ids=[m['id'] for m in manifest['weapons']]
def world(p):return Vector((p[0]/16,-p[2]/16,p[1]/16))
def folder(name,parent=None):
    c=bpy.data.collections.new(name);(parent or sc.collection).children.link(c);return c
def link(c,o):
    c.objects.link(o);return o
def curves(owner,method):
    ac=owner.animation_data.action
    for layer in ac.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    for key in fc.keyframe_points:key.interpolation=method
def animate(socket,rows,peak,offset):
    for n in range(125):
        row=offset+(n+peak)%8
        socket.default_value[1]=1-(row+1)/rows
        socket.keyframe_insert('default_value',index=1,frame=1+n*2.4)
    socket.default_value[1]=1-(offset+peak+1)/rows
images={};materials={}
def bitmap(info,srgb):
    key=(info['sha256'],srgb)
    if key not in images:
        img=bpy.data.images.load(info['path'],check_existing=False)
        img.name=info['sha256'][:9]+' '+Path(info['path']).name
        img.colorspace_settings.name='sRGB' if srgb else 'Non-Color'
        img.alpha_mode='CHANNEL_PACKED'
        images[key]=img
    return images[key]
def surface(slot,spec,variant=''):
    mat=bpy.data.materials.new('%02d '%slot+spec['name']+variant)
    mat.use_nodes=True;mat['source_slot']=slot;mat['variant']=variant
    tree=mat.node_tree; tree.nodes.clear()
    def node(kind,label,x,y):
        o=tree.nodes.new('ShaderNode'+kind);o.label=o.name=label;o.location=x,y;return o
    def feed(socket,target):tree.links.new(socket,target)
    uvnode=node('TexCoord','Blockbench UV',-1210,140).outputs['UV']
    vectors={1:uvnode}
    outputs={}
    for j,(ch,f) in enumerate(spec['maps'].items()):
        n=f['rows']
        if n not in vectors:
            mp=node('Mapping','Mapping',-960,-150)
            mp.vector_type='POINT';mp.inputs['Scale'].default_value=(1,1/n,1)
            feed(uvnode,mp.inputs['Vector'])
            offset=spec['offset'] if n==16 else 0
            animate(mp.inputs['Location'],n,spec['peak'],offset)
            mp['rows']=n;mp['offset']=offset;mp['peak']=spec['peak']
            vectors[n]=mp.outputs[0]
        t=node('TexImage',ch,-650,650-330*j)
        t.image=bitmap(f,ch in ('albedo','emissive'))
        t.interpolation='Closest';t.extension='EXTEND'; t['sha256']=f['sha256']
        feed(vectors[n],t.inputs['Vector']);outputs[ch]=t.outputs['Color']
    if len(vectors)>1:curves(tree,'CONSTANT')
    if 'mer' in outputs:
        sep=node('SeparateColor','MER • linear',-300,-410);feed(outputs['mer'],sep.inputs[0])
        outputs.update(metallic=sep.outputs[0],roughness=sep.outputs[2])
    bs=node('BsdfPrincipled','Pixel PBR',330,450)
    out=node('OutputMaterial','Surface',700,450)
    base=outputs['albedo']
    jet=spec['name'].endswith(' Inlay') and spec['name'].split()[0] in JETS
    if slot==1 or jet:
        pigment=node('VectorMath','Luminous substrate',-250,620)
        pigment.operation='SCALE';pigment.inputs['Scale'].default_value=.09 if slot==1 else .28
        feed(base,pigment.inputs[0]);base=pigment.outputs[0]
        bs.inputs['Specular IOR Level'].default_value=.12
    feed(base,bs.inputs['Base Color'])
    for key in ('metallic','roughness'):
        if key in outputs:feed(outputs[key],bs.inputs[key.capitalize()])
    if 'normal' in outputs:
        norm=node('NormalMap','OpenGL +Y',-220,230);norm.space='TANGENT'
        feed(outputs['normal'],norm.inputs['Color'])
        bump=node('Bump','Micro relief',50,50)
        bump.inputs['Strength'].default_value=.06;bump.inputs['Distance'].default_value=.008
        feed(norm.outputs[0],bump.inputs['Normal']);feed(outputs['height'],bump.inputs['Height'])
        feed(bump.outputs[0],bs.inputs['Normal'])
    from cathedral_lighting import emission_split
    emission_split(node,feed,outputs,bs,out,slot,variant,spec,jet)
    return mat
from cathedral_lighting import JETS,illuminate,sky
# Keep the 8 vertices of each closed cube independent. Local offsets bound float32 precision.
points=xyz[:,:,[0,2,1]]*[1,-1,1]
anchor=np.round(points.mean(1)/16)*16
factors=np.ones(len(xyz))
errors=np.linalg.norm((points-anchor[:,None]).astype('f')+anchor[:,None]-points,axis=2).max(1)
for j in np.flatnonzero(errors>9.88e-7):
    anchor[j]=np.round(points[j].mean(0))
    delta=points[j]-anchor[j]
    scales=np.linspace(.64,1.4,8192,dtype='f').astype(float)
    err=np.linalg.norm((delta/scales[:,None,None]).astype('f')*scales[:,None,None]-delta,axis=2).max(1)
    factors[j]=scales[np.argmin(err)]
    assert err.min()<9.9e-7,(j,err.min())
buckets=collections.defaultdict(list)
for j,g in enumerate(groups):buckets[int(g),tuple(anchor[j]),float(factors[j]),idx['finishes'][j]].append(j)
districts={};weapons={};WEPS={};cut=[]
def section(name,ctr):
    x,y,z=ctr
    if name.startswith(('weapon_','stand_','core_')):return False
    if any(k in name for k in ('clerestory','_rib','pendant','portal','crossbar')):return True
    if 'lancet' in name or '_return' in name:
        if name.startswith('Champion'):return z>-184
        if name.startswith(('Forbidden','Wilds')):return z>-391
        return z>0 and -492<x<745
    return False
for (g,offset,scale,finish),js in buckets.items():
    d,name,w=idx['groups'][g]
    if d not in districts:districts[d]=folder(d)
    parent=districts[d]
    if w:
        if w not in weapons:weapons[w]=folder(name[:-5],parent)
        parent=weapons[w];WEPS.setdefault(w,[]).extend(js)
    verts=(points[js]-offset)/(16*scale)
    faces=(q[None]+8*np.arange(len(js))[:,None,None]).reshape(-1,4)
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(verts.reshape(-1,3).tolist(),[],faces.tolist())
    mesh.polygons.foreach_set('use_smooth',np.zeros(len(faces),bool))
    layer=mesh.uv_layers.new(name='BB_UV')
    layer.uv.foreach_set('vector',uv[js].astype('f').ravel())
    indices=slots[js].ravel()
    for s in np.unique(indices):
        variant=finish if s==1 or s==73 else ''
        binding=(int(s),variant)
        if binding not in materials:materials[binding]=surface(int(s),idx['materials'][str(s)],variant)
        mesh.materials.append(materials[binding])
    # Low component in Blender-axis BB for lossless archival transfer and readback.
    low=points[js]-offset-verts.astype('f').astype(float)*(16*scale)
    attr=mesh.attributes.new('BB_remainder','FLOAT_VECTOR','POINT')
    attr.data.foreach_set('vector',low.astype('f').ravel())
    mesh.polygons.foreach_set('material_index',np.unique(indices,return_inverse=True)[1].astype('i').ravel())
    mesh.update()
    obj=link(parent,bpy.data.objects.new(name,mesh))
    obj.location=np.array(offset)/16;obj.scale=(scale,)*3
    obj['cube_ids']=js;obj['group_id']=g;obj['weapon']=w
    if section(name,xyz[js].mean((0,1))):cut.append(obj)
print('Geometry',len(buckets),'batches',len(weapons),'weapons',flush=True)
rig=folder('Illumination')
cams=folder('Lenses')
sk=bpy.data.worlds.new('Winter skylight');sc.world=sk;sk.use_nodes=True
bg=sk.node_tree.nodes.get('Background')
bg.inputs[0].default_value=(.57,.75,1,1);bg.inputs[1].default_value=.33
pulses=[]
def aim(ob,toward):
    ob.rotation_euler=(world(toward)-ob.location).to_track_quat('-Z','Y').to_euler()
def light(name,kind,p,watts,rgb,size,target=None,cone=55,pulse=False):
    data=bpy.data.lights.new(name,kind)
    obj=link(rig,bpy.data.objects.new(name,data));obj.location=world(p)
    data.energy=watts;data.color=rgb
    if target is not None:aim(obj,target)
    if kind=='SUN':data.angle=math.radians(size)
    elif kind=='AREA':
        data.shape='DISK';data.size=size
    else:
        data.shadow_soft_size=size
        if kind=='SPOT':data.spot_size=math.radians(cone);data.spot_blend=.55
    if pulse:
        phase=len(pulses)*1.87
        for f in range(1,301,3):
            data.energy=watts*(1+.042*math.sin(.51*f+phase)+.028*math.sin(.216*f+phase)+.021*math.sin(.808*f))
            data.keyframe_insert('energy',frame=f)
        pulses.append(data)
    return obj
sky(sc,False)
fills=illuminate(light,manifest,xyz,WEPS,groups,idx)
print('Bound',len(materials),'materials',len(images),'images',len(rig.objects),'lights',flush=True)
def new_camera(name):
    data=bpy.data.cameras.new(name);o=link(cams,bpy.data.objects.new(name,data))
    data.clip_start=.025;data.clip_end=250;data.sensor_fit='HORIZONTAL';data.sensor_width=36
    return o
def lens(fov):return 18/(16/9*math.tan(math.radians(fov/2)))
def cam_meta(cam):
    p=cam.location
    return dict(position_m=list(p),eye_bb=[p.x*16,p.z*16,-p.y*16],rotation_xyz=list(cam.rotation_euler),
        lens_mm=cam.data.lens,ortho_m=cam.data.ortho_scale if cam.data.type=='ORTHO' else None)
plates={}
for key,(eye,look,fov,which) in SHOTS.items():
    cam=new_camera(key);cam.location=world(eye);aim(cam,look)
    proj=np.vstack([points[WEPS[ids[j]]].reshape(-1,3) for j in which])
    if key==KEYS[2]:
        proj=np.vstack([proj]+[points[WEPS[m['id']]].reshape(-1,3) for m in manifest['flame_cores']])
    if key in (KEYS[8],KEYS[9]):
        altar=next(i for i,row in enumerate(idx['groups']) if row[1].startswith('artian_high_altar'))
        proj=np.vstack((proj,points[groups==altar].reshape(-1,3)))
    if not fov:
        mask=np.array([not section(idx['groups'][g][1],xyz[i].mean(0)) for i,g in enumerate(groups)])
        proj=points[mask].reshape(-1,3)
    local=(proj/16-np.array(cam.location))@np.array(cam.rotation_euler.to_matrix())
    assert local[:,2].max()<0
    if fov:
        extent=(np.abs(local[:,:2])/-local[:,2:]).max(0)
        cam.data.lens=min(lens(fov),.93*18/max(extent[0],extent[1]*16/9))
    else:
        span=np.ptp(local,axis=0)
        width=max(span[0],span[1]*16/9)*1.055
        cam.data.type='ORTHO';cam.data.ortho_scale=width
        cam.data.shift_x,cam.data.shift_y=(local.max(0)+local.min(0))[:2]/(2*width)
    cam['aim_bb']=list(look);cam['featured']=[ids[j] for j in which]
    plates[key]=cam
walk=new_camera(MOVIE)
# Hermite glide, heading measured in the plane from north toward east.
# Frame, x, height, south, heading, tilt, vertical FOV.
knots=np.array([
 (1,0,26,363,0,7,72),(24,-3,34,177,3,6,67),(44,1,35,24,0,6,58),
 (55,0,31,-38,0,10,54),(63,-12,32,-12,-35,8,61),(74,-111,36,0,-87,6,72),
 (92,-283,39,0,-90,5,65),(101,-332,37,0,-82,4,57),
 (114,-320,35,-97,-6,7,72),(129,-320,31,-220,0,9,62),
 (138,-320,31,-246,0,10,53),(150,-320,35,-115,22,7,68),
 (161,-308,37,0,80,3,68),(177,-111,42,0,91,2,63),
 (195,146,42,0,89,4,70),(209,310,35,0,56,5,70),
 (220,324,34,-108,1,7,72),(233,322,31,-230,0,6,60),
 (240,322,32,-240,8,7,57),(253,324,37,-94,38,6,69),
 (261,342,38,0,87,5,76),(274,462,37,0,90,6,70),
 (288,571,34,0,89,8,62),(300,630,31,0,90,8,54)],float)
def glide(f):
    i=min(len(knots)-2,np.searchsorted(knots[:,0],f,side='right')-1)
    def tangent(j):
        if j==0 or j==len(knots)-1:return np.zeros(6)
        a,b,c=knots[j-1:j+2]
        v=(b[1:]-a[1:])/(b[0]-a[0]);w=(c[1:]-b[1:])/(c[0]-b[0])
        return np.where(v*w>0,2*v*w/np.where(v+w==0,1,v+w),0)
    a,b=knots[i:i+2];h=b[0]-a[0];t=(f-a[0])/h
    return a[1:]+(b[1:]-a[1:])*t*t*(3-2*t)+h*t*(1-t)*((1-t)*tangent(i)-t*tangent(i+1))
for f in range(1,301):
    x,y,z,heading,elev,fov=glide(f)
    walk.location=world((x,y,z));walk.rotation_euler=(math.radians(90+elev),0,math.radians(-heading))
    walk.data.lens=lens(fov)
    for prop in ('location','rotation_euler'):walk.keyframe_insert(prop,frame=f)
    walk.data.keyframe_insert('lens',frame=f)
curves(walk,'LINEAR');curves(walk.data,'LINEAR')
sc.camera=walk
BATCH.mkdir(exist_ok=True,parents=True)
def setup(key):
    a=payload(key)
    sc.frame_end=a['frames'];sc.render.resolution_x=a['width'];sc.render.resolution_y=a['height']
    sc.cycles.samples=a['samples']
    sc.frame_set(1);bpy.context.view_layer.update()
    return a
def save(path):
    assert not list(bpy.utils.blend_paths(absolute=True,packed=False))
    assert 'FINISHED' in bpy.ops.wm.save_as_mainfile(filepath=str(path),copy=True,compress=True,relative_remap=False)
    print('Packed',path.name,path.stat().st_size,flush=True)
def batch(key,a):
    path=BATCH/(key+'.blend')
    save(path)
    a.update(stage=2,file_sha256=sha(path),drivers=0,camera=sc.camera.name,scene=sc.name,coordinates=cam_meta(sc.camera))
    write(path.with_suffix('.json'),a)
a=setup(MOVIE)
bpy.ops.file.pack_all()
save(MASTER)
batch(MOVIE,a)
# Freeze the live rigs on their per-material peak rows, retaining native constant keys.
for mat in materials.values():
    tree=mat.node_tree
    mappers=[o for o in tree.nodes if o.type=='MAPPING']
    if mappers:tree.animation_data_clear()
    for mp in mappers:
        so=mp.inputs['Location']
        so.default_value[1]=1-(mp['offset']+mp['peak']+1)/mp['rows']
        so.keyframe_insert('default_value',index=1,frame=1);curves(tree,'CONSTANT')
for data in pulses:data.animation_data_clear()
sc.camera=next(iter(plates.values()))
bpy.data.objects.remove(walk,do_unlink=True)
bpy.data.orphans_purge(do_recursive=True)
for key,cam in plates.items():
    overview=key.startswith('01_')
    for obj in cut:obj.hide_render=obj.hide_viewport=overview
    for ob in rig.objects:
        if 'pendant' in ob.name:ob.hide_render=overview
    for fill in fills:fill.hide_render=fill.hide_viewport=not overview
    sky(sc,overview)
    sc.camera=cam;a=setup(key);batch(key,a)
