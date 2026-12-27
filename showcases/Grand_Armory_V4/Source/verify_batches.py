"""Cold read the master and eleven Blender files with embedded code disabled."""
import sys,math
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from armory_common import *
import thin_crystal as thin
from crystal_stage26 import BASE, TEX, VALUES, DEPTH, CHANNELS
VIEWS=SHOTS
import bpy,numpy as np
from mathutils.bvhtree import BVHTree
assert bpy.app.version==(5,3,1)
meta=read(CACHE/'index.json')
manifest=read(ROOT/'Guide/scene_manifest.json')
exhibits=manifest['weapons']+manifest['flame_cores']
ids=[m['id'] for m in exhibits]
geom=dict(np.load(CACHE/'geometry.npz'))
n=len(geom['xyz'])
def check(condition,*info):
    if not condition:raise RuntimeError(str(info))
def drivers():
    all_ids=set(bpy.data.user_map())
    all_ids.update(o.node_tree for o in list(bpy.data.materials)+list(bpy.data.worlds)+list(bpy.data.lights) if getattr(o,'node_tree',None))
    return sum(len(o.animation_data.drivers) for o in all_ids if getattr(o,'animation_data',None))
def texture_audit(moving,glass):
    count=steps=0
    image_hash={}
    for im in bpy.data.images:
        if im.type in ('RENDER_RESULT','COMPOSITING'):continue
        check(im.packed_file,im.name,'unpacked')
        image_hash[im.name]=hashlib.sha256(im.packed_file.data).hexdigest()
    for mat in bpy.data.materials:
        tree=mat.node_tree
        source=meta['materials'][str(mat['source_slot'])]
        if glass and mat['source_slot']==73:
            maps=dict(source['maps'])
            for ch in CHANNELS:
                maps[ch]=dict(rows=1,sha256=sha(TEX/(ch+'.png')))
            source=dict(source,maps=maps)
        for k,desc in source['maps'].items():
            t=tree.nodes[k];im=t.image
            check(t.type=='TEX_IMAGE' and t.interpolation=='Closest' and t.outputs[0].is_linked,mat.name,k)
            check(image_hash[im.name]==desc['sha256'],im.name,'changed')
            check(im.colorspace_settings.name==('sRGB' if k in ('albedo','emissive') else 'Non-Color'),mat.name,k,'space')
            check(tuple(im.size)==(source['size'],source['height']*desc['rows']),im.name,tuple(im.size))
            incoming=t.inputs[0].links[0].from_node
            check((incoming.type=='MAPPING' and incoming['rows']==desc['rows']) if desc['rows']>1 else incoming.type=='TEX_COORD',mat.name,k,'UV')
            count+=1
        mappers=[o for o in tree.nodes if o.type=='MAPPING']
        if not mappers:continue
        steps+=1
        ac=tree.animation_data.action
        curves=[f for layer in ac.layers for strip in layer.strips for bag in strip.channelbags for f in bag.fcurves]
        check(len(curves)==len(mappers),mat.name)
        for mp in mappers:
            fc,=[f for f in curves if f.array_index==1 and f.data_path==mp.inputs['Location'].path_from_id('default_value')]
            keys=fc.keyframe_points
            check(len(keys)==(125 if moving else 1),mat.name,len(keys))
            check(mp['offset']==(8 if mp['rows']==16 else 0),mat.name,'offset')
            for i,k in enumerate(keys):
                row=mp['offset']+(mp['peak']+i)%8
                check(k.interpolation=='CONSTANT' and abs(k.co.x-(1+2.4*i))<1e-4 and abs(k.co.y-(1-(row+1)/mp['rows']))<1e-6,mat.name,i)
    check(steps>=30,steps)
    nodes=[t for m in [*bpy.data.materials,*bpy.data.worlds,*bpy.data.lights] if m.node_tree for t in m.node_tree.nodes if t.type=='TEX_IMAGE']
    check(len(nodes)==count and all(t.interpolation=='Closest' for t in nodes),count,len(nodes))
    return dict(non_closest_nodes=0,packed_images=len(image_hash),closest_nodes=count,animated_materials=steps,keys_per_strip=125 if moving else 1)
def geometry(scene,overview):
    seen=np.zeros(n,'i');points=np.empty((n,8,3));tex=np.empty((n,6,4,2))
    low=np.empty_like(points)
    allowed=np.zeros(n,bool);smooth=0;tags=np.full(n,-1);weapons={};face_normals=np.empty((n,6,3))
    for ob in scene.objects:
        if ob.type!='MESH':continue
        mesh=ob.data;ii=np.array(ob['cube_ids']);w=ob['weapon'];sz=len(ii)
        check(len(mesh.vertices)==sz*8 and len(mesh.polygons)==sz*6 and not ob.modifiers,ob.name)
        seen[ii]+=1
        allowed[ii]=not ob.hide_render
        if ob.hide_render:check(overview and not w,ob.name)
        if w:
            tags[ii]=ids.index(w);weapons[w]=weapons.get(w,0)+sz
        V=np.empty(sz*24,'f');mesh.vertices.foreach_get('co',V)
        # Blender omits disabled viewport objects from the depsgraph.
        check(ob.parent is None and not any(ob.rotation_euler) and not ob.constraints,ob.name)
        T=np.diag([*ob.scale,1.]);T[:3,3]=ob.location
        if not ob.hide_viewport:check(abs(np.array(ob.matrix_world)-T).max()<1e-7,ob.name,'transform')
        points[ii]=(V.reshape(-1,8,3)@T[:3,:3].T+T[:3,3])*16
        res=np.empty(sz*24,'f')
        mesh.attributes['BB_remainder'].data.foreach_get('vector',res)
        low[ii]=res.reshape(-1,8,3)
        U=np.empty(sz*48,'f');mesh.uv_layers['BB_UV'].uv.foreach_get('vector',U)
        tex[ii]=U.reshape(-1,6,4,2)
        S=np.empty(sz*6,bool);mesh.polygons.foreach_get('use_smooth',S);smooth+=int(S.sum())
        N=np.empty(sz*18,'f');mesh.polygons.foreach_get('normal',N);face_normals[ii]=N.reshape(-1,6,3)
        A=np.empty(sz*6,'i');mesh.polygons.foreach_get('material_index',A)
        check(np.array_equal(np.array([m['source_slot'] for m in mesh.materials])[A].reshape(-1,6),geom['slots'][ii]),ob.name,'slots')
        L=np.empty(sz*24,'i');mesh.loops.foreach_get('vertex_index',L)
        check(np.array_equal(L.reshape(-1,6,4),geom['q'][None]+8*np.arange(sz)[:,None,None]),ob.name,'winding')
    check(not smooth and np.all(seen==1) and len(weapons)==len(exhibits),smooth,len(weapons))
    check(all(weapons[m['id']]==m['cubes']-len(m['hidden_indices']) for m in exhibits),weapons)
    native=np.linalg.norm(points[:,:,[0,2,1]]*[1,1,-1]-geom['original'],axis=2)
    check(native.max()<1.e-6 and np.linalg.norm(low,axis=2).max()<1.e-6,'mesh precision',native.max())
    archived=(points+low)[:,:,[0,2,1]]*[1,1,-1]
    check(np.linalg.norm(archived-geom['xyz'],axis=2).max()<1e-11,'Stage 1 readback')
    err=np.linalg.norm(archived-geom['original'],axis=2)
    check(err.max()<2e-9,err.max(),int(err.argmax()//8))
    du=tex[:,:,1]-tex[:,:,0];dv=tex[:,:,3]-tex[:,:,0]
    det=du[:,:,0]*dv[:,:,1]-du[:,:,1]*dv[:,:,0]
    check(det.min()>0 and abs(tex-geom['uv']).max()<1e-7,det.min(),'UV')
    outward=(points[:,geom['q']].mean(2)-points.mean(1)[:,None,:])
    dots=(outward*face_normals).sum(2)
    check(dots.min()>0,dots.min(),'normals')
    report=dict(cube_count=n,mesh_objects=sum(o.type=='MESH' for o in scene.objects),hidden_in_cutaway=int((~allowed).sum()),
        flat_faces=n*6,smooth_faces=smooth,weapon_cubes={w:weapons[w] for w in ids[:38]},core_cubes={w:weapons[w] for w in ids[38:]},native_mesh_max_bb=float(native.max()),reconstructed_vertex_max_bb=float(err.max()),corner_max_bb=float(err.max()),weapon_corner_max_bb=float(err[tags>=0].max()),
        min_uv_det=float(det.min()),uv_max_delta=float(abs(tex-geom['uv']).max()),outward_faces=int((dots>0).sum()))
    return report,points,allowed,tags
def cameras(sc,key,points,allowed,tags):
    cam=sc.camera;lo=points.min(1);hi=points.max(1);centers=points.mean(1)
    coords=[];minimum=99999;aspect=16/9
    for f in range(1,sc.frame_end+1):
        sc.frame_set(f)
        T=np.array(cam.matrix_world);eye=T[:3,3]*16
        dist=np.linalg.norm(np.maximum(np.maximum(lo-eye,eye-hi),0),axis=1)
        minimum=min(minimum,float(dist.min()))
        check(dist.min()>1.,key,f,'camera AABB',dist.min())
        coords.append(dict(clearance_bb=float(dist.min()),shift_xy=[cam.data.shift_x,cam.data.shift_y],ortho_width_m=cam.data.ortho_scale if cam.data.type=='ORTHO' else 0,frame=f,bb=(eye[[0,2,1]]*[1,1,-1]).tolist(),m=(eye/16).tolist(),lens_mm=cam.data.lens,forward_m=(-T[:3,2]).tolist()))
    if sc.frame_end>1:
        check(sum(x.type=='LIGHT' and x.data.animation_data is not None for x in sc.objects)>=5,'pulse')
        for owner in (cam,cam.data):
            curves=[fc for ly in owner.animation_data.action.layers for st in ly.strips for bag in st.channelbags if bag.slot==owner.animation_data.action_slot for fc in bag.fcurves]
            expected=({('location',i) for i in range(3)}|{('rotation_euler',i) for i in range(3)}) if owner==cam else {('lens',0)}
            channels={(fc.data_path,fc.array_index) for fc in curves}
            print('camera channels',owner.name,channels,flush=True)
            check(channels==expected,'camera channels',channels)
            for curve in curves:
                check(len(curve.keyframe_points)==300 and all(pt.interpolation=='LINEAR' and pt.co.x==f for f,pt in enumerate(curve.keyframe_points,1)),curve.data_path)
        # Conservative distance from every segment bounding prism to every cube AABB.
        between=99999.
        for a,b in zip(coords,coords[1:]):
            left=np.minimum(a['m'],b['m'])*16;right=np.maximum(a['m'],b['m'])*16
            gap=np.linalg.norm(np.maximum(np.maximum(lo-right,left-hi),0),axis=1)
            between=min(between,float(gap.min()))
        check(minimum>=20 and between>=20,'camera clearance',minimum,between)
        return dict(min_clearance_bb=minimum,between_frame_bound_bb=between,collisions=0,frames_checked=len(coords),path=coords)
    tight=key==KEYS[9] and sc.get('polish_stage')==2.5
    featured=[17,25] if tight else VIEWS[key][3]
    quads=(geom['q'][None]+8*np.arange(n)[:,None,None])[allowed].reshape(-1,4)
    bvh=BVHTree.FromPolygons(points.reshape(-1,3).tolist(),quads.tolist(),all_triangles=False)
    owners=np.repeat(tags[allowed],6)
    source_names=np.array([r[1][:-5] for r in meta['groups']])[geom['group']]
    faces_to_cube=np.repeat(np.flatnonzero(allowed),6)
    checks=[]
    def sight(pt,subject):
        direction=-T[:3,2] if ortho else (pt-eye)/np.linalg.norm(pt-eye)
        start=pt-direction*2000 if ortho else eye
        hit=bvh.ray_cast(start,direction)[2]
        check(hit is not None,subject,'no hit')
        i=faces_to_cube[hit]
        actual=ids[tags[i]] if tags[i]>=0 else source_names[i]
        checks.append(dict(target=subject,point_m=(pt/16).tolist(),hit=actual,clear=bool(subject==actual)))
    frame={};ortho=cam.data.type=='ORTHO'
    def bounds(mask):
        v=(points[mask].reshape(-1,3)-eye)@T[:3,:3]
        den=cam.data.ortho_scale*16 if ortho else -v[:,2:]*36/cam.data.lens
        xy=.5+v[:,:2]/den*[1,aspect]-np.array([cam.data.shift_x,cam.data.shift_y*aspect])
        view=np.array(cam.data.view_frame(scene=sc))
        frustum=view[:,:2] if ortho else view[:,:2]/-view[:,2:]
        normalized=v[:,:2]/16 if ortho else v[:,:2]/-v[:,2:]
        check(abs(xy-(normalized-frustum.min(0))/np.ptp(frustum,axis=0)).max()<1e-5,key,'filmback')
        return [*xy.min(0).tolist(),*xy.max(0).tolist()],-v[:,2].max(),-v[:,2].min()
    if ortho:
        rect,near,far=bounds(allowed)
        print('Overview extent',rect,flush=True)
        check(min(rect[:2])>0 and max(rect[2:])<1,'diorama framing',rect)
        frame['whole_scene']=dict(bounds_LBRT=rect)
    if key in (KEYS[0],KEYS[2]):featured=[*featured,*range(38,43)]
    for j in featured:
        mask=tags==j;box,near,far=bounds(mask)
        check(min(box[:2])>0 and max(box[2:])<1 and near>cam.data.clip_start*16 and far<cam.data.clip_end*16,key,ids[j],box)
        cloud=centers[mask]
        for q in (.33,.50,.67):
            goal=cloud.min(0)+np.ptp(cloud,axis=0)*[.5,.5,q]
            sight(cloud[np.argmin(np.linalg.norm(cloud-goal,axis=1))],ids[j])
        hits=blocked_by_weapon=0
        for pt in centers[mask]:
            direction=-T[:3,2] if ortho else (pt-eye)/np.linalg.norm(pt-eye)
            start=pt-direction*2000 if ortho else eye
            hit=bvh.ray_cast(start,direction)[2]
            if hit is not None and owners[hit]==j:hits+=1
            elif hit is not None and owners[hit]>=0:blocked_by_weapon+=1
        frame[ids[j]]=dict(bounds_LBRT=box,visible_center_rays=hits,neighbor_hits=blocked_by_weapon,tested=len(centers[mask]))
        check(hits>0,key,ids[j],'entirely obstructed')
    if key in (KEYS[8],KEYS[9]):
        keep=source_names=='artian_high_altar'
        if tight:
            check(minimum>=20 and abs(eye[2]-26)<1e-6,'east clearance',minimum)
            # Measure the five complete pillars above the common three-step base.
            keep=keep & (lo[:,2]>=24-1e-5)
            for prefix,side in [('stand_16_',-1),('stand_22_',1)]:
                box,near,far=bounds(np.char.startswith(source_names,prefix))
                check(near>0 and (box[2]<0 if side<0 else box[0]>1),prefix,'intrusion',box)
                frame[prefix]=dict(excluded_bounds_LBRT=box)
        box,near,far=bounds(keep)
        check(min(box[:2])>0 and max(box[2:])<1,key,'altar',box)
        frame['Artian']=dict(bounds_LBRT=box)
        for i in np.flatnonzero(keep&(geom['slots'][:,0]==1)&((hi[:,2]-lo[:,2])>10)):
            sight(centers[i],'artian_high_altar')
    if tight:
        pillars=[r for r in checks if r['target']=='artian_high_altar']
        check(len(pillars)==10 and all(r['clear'] for r in pillars),'pillar visibility',pillars)
        for w in ('17','25'):
            check(frame[w]['visible_center_rays']>.95*frame[w]['tested'],w,frame[w])
    blocked=[r for r in checks if not r['clear']]
    print('Sightlines',key,len(checks),'blocked probes',len(blocked),flush=True)
    if key==KEYS[2]:
        check(max(box['bounds_LBRT'][3] for box in frame.values())<.97,'altar headroom')
    return dict(min_clearance_bb=minimum,collisions=0,frames_checked=1,camera=coords[0],framing=frame,
        primary_rays=checks,camera_obstructions=len(blocked),clear_pct=100*(1-len(blocked)/max(1,len(checks)))
    )
def verify_crystal(sc):
    materials=[m for m in bpy.data.materials if m.get('source_slot')==73]
    check(len(materials)==2,'body material count')
    tuned=thin.WASH in sc.objects
    settings=thin.SETTINGS if tuned else VALUES
    for mat in materials:
        t=mat.node_tree
        bs=t.nodes['Pixel PBR']
        check(mat.get('shatterseal_finish')=='V3.1 Crystal',mat.name)
        for ch,socket in [('albedo','Base Color'),('metallic','Metallic'),('roughness','Roughness'),('transmission','Transmission Weight')]:
            link=bs.inputs[socket].links[0]
            if tuned and ch=='transmission':
                scale=link.from_node
                check(scale.type=='MATH' and scale.operation=='MULTIPLY' and not scale.inputs[1].is_linked and
                      abs(scale.inputs[1].default_value-.55)<1e-6,mat.name,'throughput')
                alpha=bs.inputs['Alpha'].links[0].from_socket
                check(alpha==t.nodes['albedo'].outputs['Alpha'] and mat['thin_crystal'],mat.name,'alpha')
                link=scale.inputs[0].links[0]
            check(link.from_node==t.nodes[ch] and link.from_socket.name=='Color',mat.name,socket)
        check(not any(n.type=='MAP_RANGE' for n in t.nodes),'old mercury override',mat.name)
        bump=bs.inputs['Normal'].links[0].from_node
        tangent=bump.inputs['Normal'].links[0].from_node
        check(tangent.inputs['Color'].links[0].from_node==t.nodes['normal'],'normal texture')
        for socket,value in settings.items():
            inp=bs.inputs[socket]
            check(not inp.is_linked and abs(inp.default_value-value)<1e-6,mat.name,socket)
        check(t.nodes['albedo'].image.alpha_mode=='CHANNEL_PACKED','straight RGB')
    depth={ch:getattr(sc.cycles,ch) for ch in DEPTH}
    check(min(depth.values())>=8,depth)
    result=dict(materials=[m.name for m in materials],sockets=settings,cycles=depth,
        direct_transmission=not tuned,map_hashes={ch:sha(TEX/(ch+'.png')) for ch in CHANNELS})
    if tuned:
        check(depth==DEPTH,'depth',depth)
        rim,wall=sc.objects[thin.RIM],sc.objects[thin.WASH]
        check(abs(rim.data.energy-23.4)<1e-5 and wall.data.energy==18,'local intensity')
        check(wall.data.shape=='RECTANGLE' and wall.data.size_y>wall.data.size and
              np.allclose(wall.data.color,[.72,.88,1]),'backplate wash')
        for lamp,start,target in [(rim,thin.RIM_POS,thin.RIM_TARGET),(wall,thin.WASH_POS,thin.WASH_TARGET)]:
            check(not lamp.hide_render and lamp.data.type=='AREA',lamp.name)
            T=np.array(lamp.matrix_world)
            bb=T[[0,2,1],3]*[16,16,-16]
            axis=-T[[0,2,1],2]*[1,1,-1]
            dest=np.array(target)-bb
            check(np.allclose(bb,start) and np.allclose(axis,dest/np.linalg.norm(dest),atol=1e-6),lamp.name,'aim')
        linked=wall.light_linking.receiver_collection.objects
        check(all(o.name.startswith(('auric_mirror_','stand_37_')) for o in linked),'wash spill')
        check({2964,6965,6968}<={i for o in linked for i in o['cube_ids']},'missing receivers')
        check(all(o.get('weapon')=='37' for o in rim.light_linking.receiver_collection.objects),'rim spill')
        result.update(alpha_source='albedo.Alpha',transmission_multiplier=.55,rim_w=round(rim.data.energy,3),
            rim_angle_deg=math.degrees(math.acos(float(rim.matrix_world[1][2]*-1))),
            wash_w=wall.data.energy,wash_rgb=list(wall.data.color),wash_receivers=sorted(o.name for o in linked))
        check(abs(result['rim_angle_deg']-45)<.001,'rim angle')
    return result

def lookdev(sc,key):
    splits={}
    for mat in bpy.data.materials:
        t=mat.node_tree;mix=t.nodes['Camera and bounce']
        check(mix.type=='MIX_SHADER' and mix.inputs[0].links[0].from_socket.name=='Is Camera Ray' and
              mix.inputs[0].links[0].from_node.type=='LIGHT_PATH',mat.name)
        branches=[mix.inputs[i].links[0].from_node for i in (2,1)]
        check(all(b.type=='EMISSION' and b.inputs[0].is_linked for b in branches),mat.name)
        energy=[round(b.inputs['Strength'].default_value,4) for b in branches]
        check(1.6<=energy[0]<=2.4 and 4.0<=energy[1]<=5.2,energy)
        add=t.nodes['Surface'].inputs[0].links[0].from_node
        check(add.type=='ADD_SHADER' and add.inputs[1].links[0].from_node==mix,'output')
        splits[mat.name]=energy
    mirror=next(m for m in bpy.data.materials if m.get('variant')=='Mercury')
    if sc.get('crystal_stage')!=2.6:
        for ch in ('Metallic','Roughness'):
            check(mirror.node_tree.nodes['Pixel PBR'].inputs[ch].links[0].from_node.type=='MAP_RANGE',ch)
    skies=sc.world.node_tree.nodes
    sky=sc.world['sky']
    check(sky==('slate' if key==KEYS[0] else 'twilight'),sky)
    check(skies['Horizon'].inputs[0].links[0].from_socket.name==('Window' if sky=='slate' else 'Generated'),key,'sky vector')
    lights=[o for o in sc.objects if o.type=='LIGHT' and not o.hide_render]
    check(sum(o.data.type=='SUN' for o in lights)==1,key,'sun count')
    check(sc.objects['37 Mercury catchlight'].data.type=='AREA','mirror glint')
    for i in [*range(13,27),30,31]:
        for role in ('Steel','Amber'):
            lamp=sc.objects[f'{i} {role} rim']
            check(lamp in lights and lamp.data.type=='SPOT',i,role)
    check(sum(o.name.startswith('Diorama ') for o in lights)==(2 if key==KEYS[0] else 0),'fills')
    return dict(visible_indirect=splits,sky=sky,lights=len(lights),rim_pairs=16,mirror_catchlight=True)
def verify(key,path,master=False):
    a=payload(key);digest=sha(path)
    if not master:
        data=read(path.with_suffix('.json'))
        check(all(data[k]==v for k,v in a.items()) and data['file_sha256']==digest and data['drivers']==0,key,'metadata')
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    sc=bpy.context.scene;render=sc.render
    count=drivers();external=list(bpy.utils.blend_paths(absolute=True,packed=False))
    check(not count and not external,count,external)
    if key==KEYS[3]:check(abs(sc.camera.location.z-1.625)<1e-6,'eye height')
    check(sc.camera.name==key and render.engine=='CYCLES' and sc.cycles.device=='GPU' and sc.cycles.samples==a['samples'],key,'device')
    check(render.image_settings.file_format=='PNG' and render.image_settings.color_mode=='RGB' and render.fps==24 and render.fps_base==1,key,'PNG/fps')
    check(sc.view_settings.view_transform=='AgX' and sc.view_settings.look=='AgX - Medium High Contrast','AgX')
    check((render.resolution_x,render.resolution_y,render.resolution_percentage,sc.frame_start,sc.frame_end,sc.frame_step)==(a['width'],a['height'],100,1,a['frames'],1),key,'range')
    check(sc.cycles.use_denoising and sc.cycles.denoiser=='OPENIMAGEDENOISE' and not render.use_persistent_data and not sc.cycles.use_adaptive_sampling and sc.cycles.seed==173 and not sc.cycles.use_animated_seed,'sampling')
    glass=sc.get('crystal_stage')==2.6
    tx=texture_audit(key==MOVIE,glass)
    if glass:tx['crystal']=verify_crystal(sc)
    g,points,allowed,tags=geometry(sc,key==KEYS[0])
    view=cameras(sc,key,points,allowed,tags)
    g["lookdev"]=lookdev(sc,key)
    if sc.get('polish_stage')==2.5:
        info=g['polish']={}
        if master or key==KEYS[9]:
            cam=sc.objects[KEYS[9]]
            check(tuple(cam.location)==(561/16,3/16,26/16) and cam.data.lens==30.5,'altar push')
            info['pitch_deg']=math.degrees(cam.rotation_euler.x)-90
        if master or key==KEYS[0]:
            for area,watts in [('NW',936),('East',1872)]:
                lamp=sc.objects['Diorama '+area]
                check(lamp.data.energy==watts and lamp.hide_render==master,area)
                info[area+'_watts']=lamp.data.energy
        if master or key==KEYS[6]:
            for w in ('29','30','31'):
                for tone in ('Steel','Crimson'):
                    lamp=sc.objects['07 '+w+' '+tone]
                    ref=sc.objects[lamp['pilot_reference']]
                    ratio=lamp.data.energy/ref.data.energy
                    collection=lamp.light_linking.receiver_collection
                    check(lamp.data.type=='SPOT' and lamp.hide_render==master and abs(ratio-.45)<1e-6,lamp.name)
                    check(collection and len(collection.objects)>0 and all(o.get('weapon')==w for o in collection.objects),'light links',w)
                    info[lamp.name]=dict(extra_w=lamp.data.energy,source=ref.name,receiver=collection.name,ratio=round(ratio,4))
    print('PASS',path.name,path.stat().st_size,'error',g['corner_max_bb'],'clear',view['min_clearance_bb'],flush=True)
    return dict(**a,blend=path.name,bytes=path.stat().st_size,sha256=digest,drivers=count,denoiser=sc.cycles.denoiser,persistent_data=render.use_persistent_data,unpacked_paths=len(external),**tx,**g,**view)
result={}
for key in [KEYS[2],KEYS[0],KEYS[1],*KEYS[3:]]:
    result[key]=verify(key,BATCH/(key+'.blend'))
master=verify(MOVIE,MASTER,True)
check(len({tuple(b['camera']['bb']) for k,b in result.items() if k!=MOVIE})==10,'distinct views')
check(result[MOVIE]['path']==master['path'],'master and batch disagree')
stage=2.5 if 'polish' in master else 2
preserved=[]
if 'crystal' in master:
    tuned='alpha_source' in master['crystal']
    stage='2.6b' if tuned else 2.6
    baseline=thin.BASELINE if tuned else BASE
    old=read(baseline/'stage2_blender_audit.json')
    if tuned:
        check(thin.bb_hashes()==read(baseline/'bb_hashes.json'),'Blockbench file changed')
        check(sha(ROOT/'Guide/scene_manifest.json')==sha(baseline/'scene_manifest.json'),'scene manifest')
        check(master['lookdev']==dict(old['master']['lookdev'],lights=old['master']['lookdev']['lights']+1),'master lighting')
    check(old['master']['path']==master['path'],'master motion changed')
    check(master['sha256']!=old['master']['sha256'],'master unchanged')
    for k,b in result.items():
        prev=old['batches'][k]
        for field in ('camera','path','framing','lookdev','polish','weapon_cubes','core_cubes','outward_faces','native_mesh_max_bb','uv_max_delta'):
            expected=prev.get(field)
            if field=='lookdev' and tuned and k in KEYS[:4]:
                expected=dict(expected,lights=expected['lights']+1)
            check(b.get(field)==expected,k,field,'regression')
        if k in KEYS[:4]:
            check(b.get('crystal')==master['crystal'] and b['sha256']!=prev['sha256'],k,'crystal patch')
        else:
            check(b['sha256']==prev['sha256'] and sha(BATCH/(k+'.json'))==sha(baseline/(k+'.json')),k,'changed')
            preserved.append(k)
elif stage==2.5:
    baseline=OUTPUT/'Stage25/Baseline'
    old=read(baseline/'stage2_blender_audit.json')
    check(master['path']==old['master']['path'],'master path changed')
    for k in KEYS:
        if k in (KEYS[0],KEYS[6],KEYS[9]):
            check('polish' in result[k] and old['batches'][k]['sha256']!=result[k]['sha256'],k)
            if k!=KEYS[9]:check(result[k]['camera']==old['batches'][k]['camera'],k,'camera moved')
        else:
            check(result[k]['sha256']==old['batches'][k]['sha256'] and sha(BATCH/(k+'.json'))==sha(baseline/(k+'.json')),k,'changed')
            preserved.append(k)
write(ROOT/'Reviews/stage2_blender_audit.json',dict(ok=True,stage=stage,preserved_batches=preserved,
    sightline_method='Frustum bounds of every featured vertex and first-hit rays to every featured cube centre. Three representative rays per exhibit are reported separately. Occlusion in a wide composition is recorded.',
    vertex_method='native_mesh_max_bb measures the native float32 positions with object transforms. reconstructed_vertex_max_bb includes the packed BB_remainder point attribute. Both are compared to independent source playback.',
    version=bpy.app.version_string,autoexec=False,local_renders=0,
    source_cubes=28910,skipped_hidden=86,affine_cubes=0,master=master,batches=result))
