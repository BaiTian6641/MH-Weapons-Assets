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
sc.name='Grand Armory III'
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
sc.cycles.seed=173;sc.frame_start=1;sc.frame_end=240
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
    for n in range(100):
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
    feed(bs.outputs[0],out.inputs['Surface'])
    base=outputs['albedo']
    if variant in (' Recess',' Jewel'):
        mix=node('MixRGB','Recess pigment',-240,640);mix.blend_type='MULTIPLY'
        mix.inputs[0].default_value=1
        v=.54 if variant==' Recess' else .36
        mix.inputs[2].default_value=(v,v,v,1);feed(base,mix.inputs[1]);base=mix.outputs[0]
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
    emission=outputs['emissive']
    if variant==' Jewel':
        hue=node('HueSaturation','Chromatic glass',-35,-470)
        hue.inputs['Saturation'].default_value=1.38;hue.inputs['Value'].default_value=.86
        feed(emission,hue.inputs['Color']);emission=hue.outputs['Color']
    feed(emission,bs.inputs['Emission Color'])
    power={0:0,1:3.1,6:3.35,37:2.3,38:2.55,39:2.25,40:2.65}.get(slot,1.95)
    if variant==' Jewel':power=1.52
    if variant==' Hearth':power=2.3
    bs.inputs['Emission Strength'].default_value=power
    return mat
for s,spec in idx['materials'].items():materials[int(s),'']=surface(int(s),spec)
for s,variant in [(1,' Jewel'),(1,' Hearth'),(0,' Recess')]:
    materials[s,variant]=surface(s,idx['materials'][str(s)],variant)
print('Bound',len(materials),'materials',len(images),'images',flush=True)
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
for j,g in enumerate(groups):buckets[int(g),tuple(anchor[j]),float(factors[j])].append(j)
districts={};weapons={};WEPS={};cut=[]
def section(name,ctr):
    x,y,z=ctr
    if name.startswith(('weapon_','stand_')):return False
    if 'lightwell' in name:return z>=-55
    if 'hammer_vault' in name:return not name.startswith('guild_hammer_vault_0421')
    if 'pendant' in name:return True
    if 'portal' in name:return name.startswith('guild_')
    if z>93 and any(w in name for w in ('lancet','standard','pier','corner_return')):return True
    if abs(x)<129 and z>-104 and any(w in name for w in ('pier','lancet','standard')):return True
    return False
for (g,offset,scale),js in buckets.items():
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
        variant=''
        if s==1 and name.startswith(('overdrive','artian')):variant=' Jewel'
        if s==1 and name.startswith('grand_hearth'):variant=' Hearth'
        if s==0 and name.startswith('ivory_apse'):variant=' Recess'
        mesh.materials.append(materials[int(s),variant])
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
        for f in range(1,242,3):
            data.energy=watts*(1+.042*math.sin(.51*f+phase)+.028*math.sin(.216*f+phase)+.021*math.sin(.808*f))
            data.keyframe_insert('energy',frame=f)
        pulses.append(data)
    return obj
amber=(1,.365,.097);honey=(1,.718,.42);ice=(.53,.76,1);pearl=(1,.86,.65)
light('Slant through the open ridge','SUN',(-48,208,-30),1.65,(1,.812,.58),4.5,(0,0,0))
for z in [-104,12,118]:
    light('Honey roof bounce','AREA',(-9,126,z),310,honey,4.75,(0,8,z+17))
for g,(d,n,w) in enumerate(idx['groups']):
    if 'pendant' in n:
        a=xyz[groups==g].mean((0,1))
        light(n,'POINT',(a[0],68,a[2]),18 if d.startswith('central') else 12,
              ice if d.startswith('west') else amber,.32)
light('Recessed coals','POINT',(0,22,-133),52,(1,.238,.043),.53,pulse=True)
light('Chimney bounce','AREA',(0,34,-128),26,amber,1.4,(0,18,-150))
light('Receiver • brass return','AREA',(27,61,-54),48,pearl,1.65,(0,42,-88))
light('Afterburner violet spill','POINT',(-17,65,-83),6,(.54,.16,1),.29)
for x in [-178,-268,-350]:
    sky=light('Lancet • 6900 K','AREA',(x,118,-21),190,(.947,.968,1),3.8,(x-16,15,5))
    if hasattr(sky.data,'use_temperature'):
        sky.data.use_temperature=True;sky.data.temperature=6900;sky.data.color=(1,1,1)
    light('Northern clerestory','SPOT',(x,101,-132),340,ice,.46,(x+12,18,-10),48)
    light('Ivory return','AREA',(x,55,89),60,(.72,.84,1),2.8,(x,26,0))
for x in [195,283,354]:
    light('Barred vent','AREA',(x,128,0),178,(.445,.66,1),2.25,(x-7,35,0))
for z in [-94,94]:
    for x in [328,365]:light('Brazier','POINT',(x,40,z*.92),44,amber,.32,pulse=True)
for m in manifest['weapons']:
    w=m['id'];a=math.radians(m['yaw_deg'])
    P=xyz[WEPS[w]]
    target=.5*(P.min((0,1))+P.max((0,1)))
    forward=np.array([math.sin(a),0,math.cos(a)]);right=np.array([math.cos(a),0,-math.sin(a)])
    def offset(dx,dy,dz):return target+right*dx+forward*dz+[0,dy,0]
    if m['wing'].startswith('east'):
        boost=1.30 if w=='17' else 1
        light(w+' • amber pool','SPOT',offset(14,47,24),195*boost,(1,.59,.29),.34,target,53)
        light(w+' • steel edge','AREA',offset(-23,19,-15),86*boost,(.48,.70,1),1.4,target)
        light(w+' • softbox','AREA',offset(-12,16,36),51*boost,(.83,.9,1),1.8,target)
    elif m['wing'].startswith('west'):
        light(w+' • ivory rim','AREA',offset(19,24,-21),55,pearl,1.25,target)
        light(w+' • porcelain','SPOT',offset(-13,33,30),65,ice,.36,target,60)
    else:
        light(w+' • gallery key','AREA',offset(-16,29,33),55,(1,.83,.63),1.45,target)
        light(w+' • tempered edge','AREA',offset(18,22,-16),41,ice,1.3,target)
print('Lit',len(rig.objects),'sources',flush=True)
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
    if key.startswith('06_'):
        proj=np.vstack([proj]+[points[groups==g].reshape(-1,3) for g,(_,n,_) in enumerate(idx['groups']) if n.startswith('overdrive')])
    if key.startswith(('04_','08_')):
        proj=np.vstack([proj]+[points[groups==g].reshape(-1,3) for g,(_,n,_) in enumerate(idx['groups']) if n.startswith('artian')])
    local=(proj/16-np.array(cam.location))@np.array(cam.rotation_euler.to_matrix())
    assert local[:,2].max()<0
    if fov:
        extent=(np.abs(local[:,:2])/-local[:,2:]).max(0)
        cam.data.lens=min(lens(fov),.93*18/max(extent[0],extent[1]*16/9))
    else:
        cam.data.type='ORTHO';cam.data.ortho_scale=945/16
    cam['aim_bb']=list(look);cam['featured']=[ids[j] for j in which]
    plates[key]=cam
walk=new_camera(MOVIE)
# Hermite glide, heading measured in the plane from north toward east.
# Frame, x, height, south, heading, tilt, vertical FOV.
knots=np.array([
 (1,0,26,191,0,7,78),(23,2,27,129,-3,7,73),(44,-6,28,52,-32,7,67),
 (60,-41,29,9,-78,6,62),(76,-113,30,0,-90,6,58),
 (94,-189,31,-6,-87,7,56),(106,-211,31,-8,-82,8,53),
 (120,-165,30,-3,-71,8,58),(137,-68,28,1,-39,7,62),
 (152,-8,27,-11,1,7,62),(162,5,27,-16,6,7,61),
 (175,48,28,-5,47,8,67),(192,129,30,0,91,9,79),
 (210,207,31,5,91,9,67),(228,259,30,0,89,12,61),
 (240,274,29,-2,89,15,60)],float)
def glide(f):
    i=min(len(knots)-2,np.searchsorted(knots[:,0],f,side='right')-1)
    def tangent(j):
        if j==0 or j==len(knots)-1:return np.zeros(6)
        a,b,c=knots[j-1:j+2]
        v=(b[1:]-a[1:])/(b[0]-a[0]);w=(c[1:]-b[1:])/(c[0]-b[0])
        return np.where(v*w>0,2*v*w/np.where(v+w==0,1,v+w),0)
    a,b=knots[i:i+2];h=b[0]-a[0];t=(f-a[0])/h
    return a[1:]+(b[1:]-a[1:])*t*t*(3-2*t)+h*t*(1-t)*((1-t)*tangent(i)-t*tangent(i+1))
for f in range(1,241):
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
    a.update(file_sha256=sha(path),drivers=0,camera=sc.camera.name,scene=sc.name,coordinates=cam_meta(sc.camera))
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
    bg.inputs[0].default_value=(.09,.14,.23,1) if overview else (.57,.75,1,1)
    sc.camera=cam;a=setup(key);batch(key,a)
