"""Run the supplied rasterizer with an extra object ID buffer and depth readout."""
from build import *
import preview_bbmodel_fast as fast
import inspect
from PIL import ImageDraw,ImageFont,ImageFilter
# Attach depth/face instrumentation only in memory. Cull solids in vector batches.
src=inspect.getsource(fast.rasterize_scene)
src=src.replace('for verts, q_uv, tex_idx in quads:', '''tag=np.zeros((H,W),np.int32)
    for verts, q_uv, tex_idx, ident in quads:''').replace('int(tex["arr"][:, :, 3].min())','255').replace('img[ys_w, xs_w] = rgb_lit','img[ys_w, xs_w] = rgb_lit; tag[ys_w,xs_w]=ident').replace('return Image.fromarray(img)','return img,zbuf,tag')
env=dict(vars(fast))
exec(src,env)
render=env['rasterize_scene']
SCENE=BBScene(MODEL)
for t in SCENE.textures:
    t['frames']=round(t['h']/t['uv_h'])
names={g['uuid']:g['name'] for g in SCENE.groups.values()}
pieces=[]
for region in SCENE.bb['outliner']:
    for group_ in region['children']:
        n=names[group_['uuid']][:-5]
        for uuid_ in group_['children']:
            if SCENE.elements[uuid_]['visibility']:pieces.append((names[region['uuid']],n,uuid_))
weps=['weapon_'+m['folder'] for m in MANIFEST]
def compose(idx,shot,select):
    q=[]
    for d,k,id in pieces:
        corners,faces=SCENE.cube_data[id]
        if not select(d,k,corners.mean(0)):continue
        ident=weps.index(k)+1 if k in weps else -2 if k.startswith('stand') else -1
        for face,uv,slot_ in faces:q.append((corners[face],uv,slot_,ident if slot_!=1 else -3))
    vs=A([f[0] for f in q])
    n=np.cross(vs[:,1]-vs[:,0],vs[:,2]-vs[:,0])
    eye=shot.get('eye')
    if eye:
        direction=A(eye)-shot['target']
        right,up,d=fast.build_camera_basis(direction)
        rays=vs-eye
        dist=-rays@d
        reach=dist*math.tan(math.radians(shot['fov']/2))
        width=reach*shot['res'][0]/shot['res'][1]
        keep=(n*(eye-vs.mean(1))).sum(1)>1.e-7
        for test in [dist-.1,width-rays@right,width+rays@right,reach-rays@up,reach+rays@up]:keep&=test.max(1)>0
    else:keep=n@A(shot['view'])>1.e-7
    qs=[q[i] for i in np.flatnonzero(keep)]
    print(idx,len(qs),flush=True)
    im,z,tag=render(SCENE,qs,vs.reshape(-1,3),shot,bg_rgb=(170,201,227) if eye else (23,30,42))
    ratios={}
    if eye:
        for j in dict(south=range(1,9),forge=[1],west=range(9,14),east=range(14,21))[idx]:
            only=[f for f in qs if f[3]==j]
            _,_,isolated=render(SCENE,only,None,shot)
            ys,xs=np.where(isolated==j)
            ratios[MANIFEST[j-1]['id']]=dict(silhouette_pct=round(100*int((tag==j).sum())/len(xs),3),
                border_px=int(min(xs.min(),ys.min(),shot['res'][0]-1-xs.max(),shot['res'][1]-1-ys.max())))
        print(idx,ratios,flush=True)
    # Short-range screen-space contact darkening using only measured depth
    ao=np.zeros_like(z)
    with np.errstate(invalid='ignore'):
        for span in [2,5,10,18]:
            for axis in (0,1):
                for s in [-span,span]:
                    diff=z-np.roll(z,s,axis)
                    ao+=(diff>1+span*.5)&(diff<18+span)
    rgb=im.astype(float)
    rgb*=1-.047*ao[:,:,None]
    rgb[tag>0]*=1.19
    rgb[tag>=14]*=1.58
    if eye:
        light=np.zeros_like(im)
        light[tag==-3]=im[tag==-3]
        for radius,gain in [(7,.32),(26,.34)]:
            rgb+=gain*np.asarray(Image.fromarray(light).filter(ImageFilter.GaussianBlur(radius)))
    final=Image.fromarray(np.clip(rgb,0,255).astype('uint8'))
    visible={m['id']:int((tag==j+1).sum()) for j,m in enumerate(MANIFEST) if (tag==j+1).any()}
    print(idx,visible,flush=True)
    final.save('Work/'+idx+'.png')
    Path('Work/'+idx+'.json').write_text(json.dumps(dict(camera=shot,visible_pixels=visible,solo_comparison=ratios)))
    return final,vs
def cut(d,k,c):
    return not any(a in k for a in ('hammer_vault','lightwell','pendant')) and (c[1]<100 or 'apse' in k or 'artian' in k)
def elev(d,k,c):
    if not cut(d,k,c):return False
    if c[2]>100 and c[1]>4 and not k.startswith(('weapon_','stand_')):return False
    if 'portal' in k:return False
    if abs(c[0])<126 and c[2]>-100 and c[1]>4 and ('pier' in k or 'lancet' in k or 'standard' in k):return False
    return True
def local(d):
    sign=1 if d==W else -1
    return lambda zone,k,c:zone==d and cut(zone,k,c) and 'portal' not in k and (k.startswith(('weapon_','stand_','cinder_')) or c[1]<5 or sign*c[2]<85 and not ('pier' in k and sign*c[2]>0))
shots=[
('south',dict(eye=[0,26,191],target=[0,58,-64],fov=78),lambda *a:True),
('forge',dict(eye=[9,26,-14],target=[12,35,-96],fov=58),lambda *a:True),
('west',dict(eye=[-137,26,0],target=[-332,49,0],fov=58),lambda *a:True),
('east',dict(eye=[109,26,0],target=[330,63,0],fov=85),lambda *a:True),
('plan',dict(view=[0,1,0],margin=1.05),lambda d,k,c:cut(d,k,c) and (c[1]<49 or k.startswith("weapon"))),
('grand',dict(view=[.26,.85,1],margin=1.04),elev),
('cloister',dict(view=[1,.8,.6],margin=1.04),local(W)),
('vault',dict(view=[-1,.8,-.6],margin=1.04),local(E))]
if __name__=='__main__':
    for name,cam,select in shots:
        if len(sys.argv)>1 and name not in sys.argv:continue
        cam.update(res=[1680,992],t=.2)
        im,vs=compose(name,cam,select)
        im.resize((800,472)).save('Work/'+name+'_small.jpg',quality=93)
