"""Stage 2.5. Edit the verified packed master only. No geometry generation or rendering."""
from pathlib import Path
import sys,math,shutil
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from armory_common import *
import bpy
import numpy as np
from mathutils import Vector
assert bpy.app.version==(5,3,1)
BASE=ROOT/'Work/Stage25/base'
BASE.mkdir(exist_ok=True,parents=True)
for p in [MASTER,BATCH/(KEYS[0]+'.blend'),ROOT/'Guide/stage2_cameras.csv',ROOT/'Reviews/stage2_blender_audit.json']:
    if not (BASE/p.name).exists():shutil.copyfile(p,BASE/p.name)
pilot=read(BASE/'stage2_blender_audit.json')
def load(p,ref):
    assert sha(p)==ref['sha256']
    bpy.ops.wm.open_mainfile(filepath=str(p),load_ui=False,use_scripts=False)
    return bpy.context.scene
cutscene=load(BASE/(KEYS[0]+'.blend'),pilot['batches'][KEYS[0]])
hidden={o.name for o in cutscene.objects if o.hide_render}
sc=load(BASE/MASTER.name,pilot['master'])
bpy.context.preferences.filepaths.save_version=0
bpy.context.preferences.filepaths.file_preview_type='NONE'
sc['lookdev']='Stage 2.5 | Twilight'
def world(bb):return Vector((bb[0]/16,-bb[2]/16,bb[1]/16))
def aim(o,bb):o.rotation_euler=(world(bb)-o.location).to_track_quat('-Z','Y').to_euler()
def node(t,kind,label,x,y):
    n=t.nodes.new('ShaderNode'+kind)
    n.name=n.label=label;n.location=(x,y);return n
def connect(tree,src,dst):tree.links.new(src,dst)
def ramp(t,name,x,y,stops,interpolation='LINEAR'):
    n=node(t,'ValToRGB',name,x,y)
    r=n.color_ramp;r.interpolation=interpolation
    r.elements.remove(r.elements[1])
    for j,(at,rgb) in enumerate(stops):
        el=r.elements.new(at) if j else r.elements[0]
        el.position=at;el.color=(*rgb,1)
    return n
def multiply(t,name,x,y,a,b):
    n=node(t,'VectorMath',name,x,y);n.operation='MULTIPLY'
    connect(t,a,n.inputs[0])
    if isinstance(b,tuple):n.inputs[1].default_value=b
    else:connect(t,b,n.inputs[1])
    return n.outputs[0]
def remap(m,kind,visible,indirect):
    t=m.node_tree;bs=t.nodes['Pixel PBR']
    path=node(t,'LightPath','Ray type',-365,-1490)
    mix=node(t,'Mix','Camera and bounce',-80,-1490)
    mix.data_type='FLOAT';mix.clamp_factor=True
    mix.inputs[2].default_value=indirect;mix.inputs[3].default_value=visible
    connect(t,path.outputs['Is Camera Ray'],mix.inputs[0])
    connect(t,mix.outputs[0],bs.inputs['Emission Strength'])
    color=t.nodes['emissive'].outputs[0]
    if kind=='jet':
        # Separate violet fringe, shock reds and the high-value core in linear RGB.
        gamma=node(t,'Gamma','Vortex chroma',-380,-890)
        gamma.inputs['Gamma'].default_value=1.64
        connect(t,color,gamma.inputs[0])
        color=multiply(t,'Violet fringe',-130,-870,gamma.outputs[0],(.92,.72,1.04))
    else:
        value=node(t,'RGBToBW','Painted flame value',-440,-1020)
        connect(t,color,value.inputs[0])
        if kind=='jewel':
            # World X in BB metres separates each vial. The animated atlas retains its facets.
            pos=node(t,'NewGeometry','Vial position',-1640,-1190)
            axis=node(t,'SeparateXYZ','East',-1420,-1190)
            connect(t,pos.outputs['Position'],axis.inputs[0])
            norm=node(t,'MapRange','Cabinet',-1200,-1190)
            norm.inputs['From Min'].default_value=23/16;norm.inputs['From Max'].default_value=63/16
            connect(t,axis.outputs[0],norm.inputs['Value'])
            hues=ramp(t,'Five glass tints',-955,-1210,[(0,(.38,.022,1)),(.2,(1,.057,.006)),(.4,(.87,.009,.21)),(.6,(1,.53,.015)),(.8,(.01,.64,1))],'CONSTANT')
            connect(t,norm.outputs[0],hues.inputs[0])
            contrast=node(t,'Math','Crystal depth',-214,-1150);contrast.operation='POWER'
            connect(t,value.outputs[0],contrast.inputs[0]);contrast.inputs[1].default_value=.62
            color=multiply(t,'Jewel radiance',30,-1060,hues.outputs[0],contrast.outputs[0])
        else:
            pigment=ramp(t,'Hot coals',-170,-1010,[(0,(.08,.002,.0004)),(.22,(.53,.021,.001)),(.53,(.92,.11,.004)),(.82,(1,.29,.012)),(1,(1,.57,.065))])
            connect(t,value.outputs[0],pigment.inputs[0]);color=pigment.outputs[0]
    connect(t,color,bs.inputs['Emission Color'])
    # Limit reflected energy on the emissive patches themselves.
    pigment=multiply(t,'Pigment filter',-15,-640,t.nodes['albedo'].outputs[0],color)
    base=multiply(t,'Hot pigment',185,-740,pigment,(.085,)*3)
    connect(t,base,bs.inputs['Base Color']);bs.inputs['Specular IOR Level'].default_value=.09
    m['split']=kind
def slot(i,variant):
    return next(m for m in bpy.data.materials if m.get('source_slot')==i and m.get('variant')==variant)
def isolate(prefix,src,name):
    clone=src.copy();clone.name=name
    for o in sc.objects:
        if o.type=='MESH' and o.name.startswith(prefix):
            for entry in o.material_slots:
                if entry.material==src:entry.material=clone
    assert clone.users>0
    # Isolate this material's action before freezing the still files.
    tree=clone.node_tree
    if tree.animation_data:tree.animation_data.action=tree.animation_data.action.copy()
    return clone
vials=isolate('overdrive_cores',slot(1,' Jewel'),'01 Overdrive • cut jewels')
oil=isolate('cinder_brazier',slot(1,''),'01 Vault • oil flame')
remap(slot(6,''),'jet',1.90,5.10)
remap(vials,'jewel',1.65,4.10)
remap(slot(1,' Hearth'),'hearth',1.65,4.10)
remap(oil,'oil',1.75,4.30)
def sky(studio):
    t=sc.world.node_tree;t.nodes.clear()
    uv=node(t,'TexCoord','Sky direction',-1010,40)
    axis=node(t,'SeparateXYZ','Horizon',-780,40)
    # Orthographic rays are parallel. Window Y gives the studio its vertical falloff.
    connect(t,uv.outputs['Window' if studio else 'Generated'],axis.inputs[0])
    stops=([(0,(.012,.019,.035)),(.55,(.033,.053,.093)),(1,(.081,.117,.187))] if studio else
        [(0,(.67,.303,.125)),(.115,(.37,.19,.21)),(.285,(.155,.125,.275)),(.54,(.05,.062,.218)),(1,(.015,.019,.094))])
    gradient=ramp(t,'Slate sweep' if studio else 'Amber to indigo',-560,60,stops,'EASE')
    connect(t,axis.outputs['Y' if studio else 'Z'],gradient.inputs[0])
    path=node(t,'LightPath','Sky visibility',-485,-300)
    mix=node(t,'MixRGB','Independent sky fill',-210,60)
    mix.inputs[1].default_value=(.152,.198,.285,1) if not studio else (.058,.086,.14,1)
    connect(t,path.outputs['Is Camera Ray'],mix.inputs[0]);connect(t,gradient.outputs[0],mix.inputs[2])
    bg=node(t,'Background','Studio slate' if studio else 'Twilight',50,60)
    connect(t,mix.outputs[0],bg.inputs[0])
    out=node(t,'OutputWorld','World Output',300,60);connect(t,bg.outputs[0],out.inputs['Surface'])
    sc.world['sky']='slate' if studio else 'twilight'
sky(False)
rig=bpy.data.collections['Illumination']
def light(label,kind,eye,target,power,rgb,size,angle=56):
    data=bpy.data.lights.new(label,kind)
    ob=bpy.data.objects.new(label,data);rig.objects.link(ob)
    ob.location=world(eye);aim(ob,target);data.energy=power;data.color=rgb
    if kind=='AREA':
        data.shape='DISK';data.size=size
    else:
        data.spot_size=math.radians(angle);data.spot_blend=.68;data.shadow_soft_size=size
    ob['stage25']=True;return ob
sun=next(o for o in sc.objects if o.type=='LIGHT' and o.data.type=='SUN')
sun.data.energy=1.58;sun.data.angle=math.radians(3.0)
sun.location=world((-57,212,-43));aim(sun,(0,0,0))
coals=sc.objects['Recessed coals'];coals.location=world((-5,21,-137))
def channels(data):
    for layer in data.animation_data.action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                if bag.slot==data.animation_data.action_slot:yield from bag.fcurves
for fc in channels(coals.data):
    for k in fc.keyframe_points:k.co.y*=.72
    fc.update()
sc.objects['Chimney bounce'].data.energy=21
sc.objects['Afterburner violet spill'].data.energy=4.5
for m in read(ROOT/'Guide/scene_manifest.json')['weapons']:
    w=m['id'];d=m['wing']
    if d.startswith('central'):continue
    a=math.radians(m['yaw_deg'])
    p=np.array([m['x_bb'],m['y_bb'],m['z_bb']],float)
    def off(x,y,z):return p+[math.cos(a)*x+math.sin(a)*z,y,-math.sin(a)*x+math.cos(a)*z]
    if d.startswith('east'):
        # Large cool reflectors catch metal seen from the portal. Edge lights separate black iron.
        scale={'13':1.16,'14':1.04,'15':1.03,'16':1.1,'17':.89,'18':1.15,'19':1.27}[w]
        focus={'13':39,'14':42,'15':24,'16':39,'17':36,'18':20,'19':46}[w]
        light(w+' • silver edge','AREA',off(24,focus+16,-15),off(0,focus,0),87*scale,(.58,.78,1),1.38)
        light(w+' • blue steel','SPOT',off(-24,focus+24,36),off(0,focus,0),145*scale,(.65,.81,1),.31,62)
        light(w+' • amber return','AREA',off(7,1,16),off(0,focus*.75,0),9.5*scale,(1,.394,.107),.66)
    else:
        light(w+' • porcelain crown','SPOT',off(-14,81,11),off(0,36,0),42,(.712,.842,1),.32,46)
        light(w+' • low gilding','AREA',off(12,1,-12),off(0,28,0),10,(1,.657,.28),.74)
light('Indigo • vent fill','AREA',(258,112,0),(277,37,0),205,(.36,.46,1),6.5)
light('Ivory • top key','AREA',(-294,113,13),(-316,44,-2),74,(.74,.86,1),4.4)
east_fill=light('Cutaway • east softbox','AREA',(269,176,103),(291,22,0),865,(.61,.75,1),8.5)
east_fill.hide_render=east_fill.hide_viewport=True
from lookdev_shots import VIEWS,SHIFTS,OVERVIEW_BB,crossing
def lens(vfov):return 10.125/math.tan(math.radians(vfov/2))
ids=[m['id'] for m in read(ROOT/'Guide/scene_manifest.json')['weapons']]
for key,(eye,target,fov,subset) in VIEWS.items():
    cam=sc.objects[key]
    cam.location=world(eye);aim(cam,target)
    cam.data.shift_x,cam.data.shift_y=SHIFTS.get(key,(0,0))
    if fov:cam.data.lens=lens(fov)
    else:cam.data.ortho_scale=OVERVIEW_BB/16
    cam['aim_bb']=list(target);cam['featured']=[ids[i] for i in subset]
walk=sc.camera
for owner in [walk,walk.data]:
    for fc in channels(owner):
        for k in fc.keyframe_points:
            f=round(k.co.x)
            rise,back,pitch,delay,widen=crossing(f)
            if fc.data_path=='location':
                k.co.y+=[0,-back/16,rise/16][fc.array_index]
            elif fc.data_path=='rotation_euler':
                k.co.y+=math.radians([pitch,0,delay][fc.array_index])
            elif fc.data_path=='lens' and widen:
                k.co.y=lens(math.degrees(2*math.atan(10.125/k.co.y))+widen)
        fc.update()
sc.frame_set(1)
def save(path):
    assert not list(bpy.utils.blend_paths(absolute=True,packed=False))
    assert 'FINISHED' in bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True,copy=True,relative_remap=False)
    print(path.name,path.stat().st_size,flush=True)
def batch(key):
    p=BATCH/(key+'.blend')
    a=payload(key)
    sc.frame_end=a['frames'];sc.cycles.samples=a['samples']
    sc.render.resolution_x=a['width'];sc.render.resolution_y=a['height']
    cam=sc.objects[key];sc.camera=cam;sc.frame_set(1);bpy.context.view_layer.update()
    save(p)
    x,y,z=cam.location
    a.update(file_sha256=sha(p),drivers=0,camera=cam.name,scene=sc.name,stage=2.5,
        coordinates=dict(position_m=[x,y,z],eye_bb=[x*16,z*16,-y*16],rotation_xyz=list(cam.rotation_euler),
         lens_mm=cam.data.lens,ortho_m=cam.data.ortho_scale if cam.data.type=='ORTHO' else None,
         shift=[cam.data.shift_x,cam.data.shift_y]))
    write(p.with_suffix('.json'),a)
bpy.context.view_layer.update()
save(MASTER)
batch(MOVIE)
# Freeze only material clocks and practical lights. Reuse the existing packed topology.
for mat in bpy.data.materials:
    nt=mat.node_tree
    clocks=[n for n in nt.nodes if n.type=='MAPPING']
    if not clocks:continue
    nt.animation_data_clear()
    for mp in clocks:
        socket=mp.inputs['Location']
        socket.default_value[1]=1-(mp['peak']+mp['offset']+1)/mp['rows']
        socket.keyframe_insert('default_value',index=1,frame=1)
    for fc in channels(nt):
        for pt in fc.keyframe_points:pt.interpolation='CONSTANT'
for lamp in bpy.data.lights:
    if lamp.animation_data:lamp.animation_data_clear()
sc.camera=sc.objects[KEYS[1]]
bpy.data.objects.remove(walk,do_unlink=True)
bpy.data.orphans_purge(do_recursive=True)
for key in KEYS[1:-1]:batch(key)
sky(True)
for name in hidden:
    ob=sc.objects[name];ob.hide_render=True
    if ob.type=='MESH':ob.hide_viewport=True
east_fill.hide_render=east_fill.hide_viewport=False
batch(KEYS[0])
