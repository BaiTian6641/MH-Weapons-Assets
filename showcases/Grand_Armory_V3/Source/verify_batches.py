"""Cold read the master and nine Blender files with embedded code disabled."""
import sys,math
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from armory_common import *
from lookdev_shots import VIEWS
import bpy,numpy as np
from mathutils.bvhtree import BVHTree
assert bpy.app.version==(5,3,1)
meta=read(CACHE/'index.json')
manifest=read(ROOT/'Guide/scene_manifest.json')
ids=[m['id'] for m in manifest['weapons']]
geom=dict(np.load(CACHE/'geometry.npz'))
n=len(geom['xyz'])
def check(condition,*info):
    if not condition:raise RuntimeError(str(info))
def drivers():
    all_ids=set(bpy.data.user_map())
    all_ids.update(o.node_tree for o in list(bpy.data.materials)+list(bpy.data.worlds)+list(bpy.data.lights) if getattr(o,'node_tree',None))
    return sum(len(o.animation_data.drivers) for o in all_ids if getattr(o,'animation_data',None))
def texture_audit(moving):
    count=steps=0
    image_hash={}
    for im in bpy.data.images:
        if im.type in ('RENDER_RESULT','COMPOSITING'):continue
        check(im.packed_file,im.name,'unpacked')
        image_hash[im.name]=hashlib.sha256(im.packed_file.data).hexdigest()
    for mat in bpy.data.materials:
        tree=mat.node_tree
        source=meta['materials'][str(mat['source_slot'])]
        for k,desc in source['maps'].items():
            t=tree.nodes[k];im=t.image
            check(t.type=='TEX_IMAGE' and t.interpolation=='Closest' and t.outputs[0].is_linked,mat.name,k)
            check(image_hash[im.name]==desc['sha256'],im.name,'changed')
            check(im.colorspace_settings.name==('sRGB' if k in ('albedo','emissive') else 'Non-Color'),mat.name,k,'space')
            check(tuple(im.size)==(source['size'],source['size']*desc['rows']),im.name,tuple(im.size))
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
            check(len(keys)==(100 if moving else 1),mat.name,len(keys))
            check(mp['offset']==(8 if mp['rows']==16 else 0),mat.name,'offset')
            for i,k in enumerate(keys):
                row=mp['offset']+(mp['peak']+i)%8
                check(k.interpolation=='CONSTANT' and abs(k.co.x-(1+2.4*i))<1e-4 and abs(k.co.y-(1-(row+1)/mp['rows']))<1e-6,mat.name,i)
    check(steps>=20,steps)
    return dict(packed_images=len(image_hash),closest_nodes=count,animated_materials=steps,keys_per_strip=100 if moving else 1)
def geometry(scene,overview):
    seen=np.zeros(n,'i');points=np.empty((n,8,3));tex=np.empty((n,6,4,2))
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
        U=np.empty(sz*48,'f');mesh.uv_layers['BB_UV'].uv.foreach_get('vector',U)
        tex[ii]=U.reshape(-1,6,4,2)
        S=np.empty(sz*6,bool);mesh.polygons.foreach_get('use_smooth',S);smooth+=int(S.sum())
        N=np.empty(sz*18,'f');mesh.polygons.foreach_get('normal',N);face_normals[ii]=N.reshape(-1,6,3)
        A=np.empty(sz*6,'i');mesh.polygons.foreach_get('material_index',A)
        check(np.array_equal(np.array([m['source_slot'] for m in mesh.materials])[A].reshape(-1,6),geom['slots'][ii]),ob.name,'slots')
        L=np.empty(sz*24,'i');mesh.loops.foreach_get('vertex_index',L)
        check(np.array_equal(L.reshape(-1,6,4),geom['q'][None]+8*np.arange(sz)[:,None,None]),ob.name,'winding')
    check(not smooth and np.all(seen==1) and len(weapons)==20,smooth,len(weapons))
    check(all(weapons[m['id']]==m['cubes']-len(m['hidden_indices']) for m in manifest['weapons']),weapons)
    err=np.linalg.norm(points[:,:,[0,2,1]]*[1,1,-1]-geom['original'],axis=2)
    check(err.max()<1e-6,err.max(),int(err.argmax()//8))
    du=tex[:,:,1]-tex[:,:,0];dv=tex[:,:,3]-tex[:,:,0]
    det=du[:,:,0]*dv[:,:,1]-du[:,:,1]*dv[:,:,0]
    check(det.min()>0 and abs(tex-geom['uv']).max()<1e-7,det.min(),'UV')
    outward=(points[:,geom['q']].mean(2)-points.mean(1)[:,None,:])
    dots=(outward*face_normals).sum(2)
    check(dots.min()>0,dots.min(),'normals')
    report=dict(cube_count=n,mesh_objects=sum(o.type=='MESH' for o in scene.objects),hidden_in_cutaway=int((~allowed).sum()),
        flat_faces=n*6,smooth_faces=smooth,weapon_cubes=weapons,corner_max_bb=float(err.max()),weapon_corner_max_bb=float(err[tags>=0].max()),
        min_uv_det=float(det.min()),uv_max_delta=float(abs(tex-geom['uv']).max()),outward_faces=int((dots>0).sum()))
    return report,points,allowed,tags
def cameras(sc,key,points,allowed,tags):
    cam=sc.camera;lo=points.min(1);hi=points.max(1);centers=points.mean(1)
    coords=[];minimum=99999;aspect=16/9
    crown=points[tags==ids.index('06B')].reshape(-1,3)
    safe_top={}
    for f in range(1,sc.frame_end+1):
        sc.frame_set(f)
        T=np.array(cam.matrix_world);eye=T[:3,3]*16
        dist=np.linalg.norm(np.maximum(np.maximum(lo-eye,eye-hi),0),axis=1)
        minimum=min(minimum,float(dist.min()))
        check(dist.min()>1.,key,f,'camera AABB',dist.min())
        if sc.frame_end>1:check(25.9999<=eye[2]<=32.0001,key,f,eye)
        if sc.frame_end>1 and 145<=f<=195:
            local=(crown-eye)@T[:3,:3]
            visible=(local[:,2]<0)&(abs(local[:,0])*cam.data.lens<=-18*local[:,2])
            if visible.any():
                a=local[visible]
                top=(.5-a[:,1]*cam.data.lens/(a[:,2]*20.25)).max()
                safe_top[f]=float(1-top)
        coords.append(dict(shift_xy=[cam.data.shift_x,cam.data.shift_y],ortho_width_m=cam.data.ortho_scale if cam.data.type=='ORTHO' else 0,frame=f,bb=(eye[[0,2,1]]*[1,1,-1]).tolist(),m=(eye/16).tolist(),lens_mm=cam.data.lens,forward_m=(-T[:3,2]).tolist()))
    if sc.frame_end>1:
        check(sum(x.type=='LIGHT' and x.data.animation_data is not None for x in sc.objects)>=5,'pulse')
        # The swept segment bounding prism conservatively encloses the linear interpolation.
        for a,b in zip(coords,coords[1:]):
            left=np.minimum(a['m'],b['m'])*16-1;right=np.maximum(a['m'],b['m'])*16+1
            check(not ((hi>=left)&(lo<=right)).all(1).any(),a['frame'],'between-frame obstruction')
        check(minimum>=20,'camera clearance',minimum)
        print('Hammer top margins',safe_top,flush=True)
        check(safe_top[169]>.04 and min(safe_top.values())>.015,'hammer crop',safe_top)
        return dict(min_clearance_bb=minimum,collisions=0,frames_checked=len(coords),path=coords,hammer_top_margin=safe_top)
    featured=VIEWS[key][3]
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
    for prefix in (['artian_reliquary'] if key.startswith(('04_','08_')) else ['overdrive_cores'] if key.startswith(('02_','05_','06_')) else []):
        keep=np.array([g[1].startswith(prefix) for g in meta['groups']])[geom['group']]
        box,near,far=bounds(keep)
        check(min(box[:2])>0 and max(box[2:])<1,key,prefix,box)
        frame[prefix]=dict(bounds_LBRT=box)
        luminous=keep&(geom['slots'][:,0]==1)
        for i in np.flatnonzero(luminous & ((hi[:,2]-lo[:,2])>6)):
            sight(centers[i],prefix)
    if key==KEYS[5]:
        ark=(points[tags==7].reshape(-1,3)-eye)@T[:3,:3]
        ark=ark[ark[:,2]<0]
        rightmost=.5-cam.data.shift_x+(ark[:,0]*cam.data.lens/(-36*ark[:,2])).max()
        check(rightmost<0,key,'Arkveld edge',rightmost)
        check(frame['01']['bounds_LBRT'][3]<.89,key,'jet tip')
        frame['07_offscreen_rightmost']=float(rightmost)
    blocked=[r for r in checks if not r['clear']]
    print('Sightlines',key,len(checks),blocked,flush=True)
    check(not blocked,key,blocked)
    return dict(min_clearance_bb=minimum,collisions=0,frames_checked=1,camera=coords[0],framing=frame,
        primary_rays=checks,camera_obstructions=len(blocked),clear_pct=100.0)
def lookdev(sc,key):
    splits={}
    for mat in bpy.data.materials:
        if 'split' not in mat:continue
        t=mat.node_tree;mix=t.nodes['Camera and bounce'];bs=t.nodes['Pixel PBR']
        check(mix.data_type=='FLOAT' and mix.inputs[0].links[0].from_socket.name=='Is Camera Ray' and
              mix.inputs[0].links[0].from_node.type=='LIGHT_PATH' and bs.inputs['Emission Strength'].links[0].from_node==mix,mat.name)
        splits[mat['split']]=[round(mix.inputs[i].default_value,3) for i in (3,2)]
    check(splits==dict(jet=[1.9,5.1],jewel=[1.65,4.1],hearth=[1.65,4.1],oil=[1.75,4.3]),'emission',splits)
    skies=sc.world.node_tree.nodes
    sky=sc.world['sky']
    check(sky==('slate' if key==KEYS[0] else 'twilight'),sky)
    check(skies['Horizon'].inputs[0].links[0].from_socket.name==('Window' if sky=='slate' else 'Generated'),key,'sky vector')
    lights=[o for o in sc.objects if o.type=='LIGHT' and not o.hide_render]
    check(sum(o.data.type=='SUN' for o in lights)==1,key,'sun count')
    return dict(visible_indirect=splits,sky=sky,lights=len(lights),new_lights=sum(bool(o.get('stage25')) for o in lights))
def verify(key,path,master=False):
    a=payload(key);digest=sha(path)
    if not master:
        data=read(path.with_suffix('.json'))
        check(all(data[k]==v for k,v in a.items()) and data['file_sha256']==digest and data['drivers']==0,key,'metadata')
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    sc=bpy.context.scene;render=sc.render
    count=drivers();external=list(bpy.utils.blend_paths(absolute=True,packed=False))
    check(not count and not external,count,external)
    if key in KEYS[4:8]:check(abs(sc.camera.location.z-1.625)<1e-6,'eye height')
    check(sc.camera.name==key and render.engine=='CYCLES' and sc.cycles.device=='GPU' and sc.cycles.samples==a['samples'],key,'device')
    check(render.image_settings.file_format=='PNG' and render.image_settings.color_mode=='RGB' and render.fps==24 and render.fps_base==1,key,'PNG/fps')
    check(sc.view_settings.view_transform=='AgX' and sc.view_settings.look=='AgX - Medium High Contrast','AgX')
    check((render.resolution_x,render.resolution_y,render.resolution_percentage,sc.frame_start,sc.frame_end,sc.frame_step)==(a['width'],a['height'],100,1,a['frames'],1),key,'range')
    tx=texture_audit(key==MOVIE)
    g,points,allowed,tags=geometry(sc,key==KEYS[0])
    view=cameras(sc,key,points,allowed,tags)
    g["lookdev"]=lookdev(sc,key)
    print('PASS',path.name,path.stat().st_size,'error',g['corner_max_bb'],'clear',view['min_clearance_bb'],flush=True)
    return dict(**a,blend=path.name,bytes=path.stat().st_size,sha256=digest,drivers=count,unpacked_paths=len(external),**tx,**g,**view)
result={}
for key in KEYS:
    result[key]=verify(key,BATCH/(key+'.blend'))
master=verify(MOVIE,MASTER,True)
write(ROOT/'Reviews/stage2_blender_audit.json',dict(ok=True,stage=2.5,sightline_method='Three direct rays to actual cube centers at lower, middle and upper thirds of each featured weapon, plus lit pillars in the featured alcoves. Framing counts separately include every cube center, even rack contacts.',version=bpy.app.version_string,autoexec=False,local_renders=0,
    source_cubes=13332,skipped_hidden=74,affine_cubes=200,master=master,batches=result))
