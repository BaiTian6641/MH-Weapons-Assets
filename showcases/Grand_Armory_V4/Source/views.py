"""Run the supplied rasterizer with an extra object ID buffer and depth readout."""
from core import *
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
def compose(idx,shot,select,subjects=None):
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
        if subjects is None:subjects=dict(south=[1,2,3,4,5,6,7,38],forge=[1,38],west=[9,10,11,12,13,29,34],east=range(14,28),legends=[28,30,31,32,33],wilds=[8,35,36,37])[idx]
        for j in subjects:
            only=[f for f in qs if f[3]==j]
            _,_,isolated=render(SCENE,only,None,shot)
            ys,xs=np.where(isolated==j)
            if not len(xs):continue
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
    rgb[(tag>=14)&(tag<=27)]*=1.49
    rgb[(tag>=30)&(tag<=33)]*=1.31
    if eye:
        # Twilight through real apertures. The depth and emissive masks come from fast.
        sky=~np.isfinite(z)
        top,bottom=([64,97,169],[248,193,149]) if idx!='west' else ([63,92,164],[193,225,252])
        height=im.shape[0]
        rgb[sky]=np.linspace(top,bottom,height)[np.nonzero(sky)[0]]
        light=np.zeros_like(im)
        light[tag==-3]=im[tag==-3]
        for radius,gain in [(6,.38),(28,.48),(80,.37)]:
            rgb+=gain*np.asarray(Image.fromarray(light).filter(ImageFilter.GaussianBlur(radius)))
        if idx=='west':rgb[tag<0]*=[.95,1.01,1.1]
        if idx=='east':rgb[tag<0]*=[1.02,1.07,1.16]
    final=Image.fromarray(np.clip(rgb,0,255).astype('uint8'))
    visible={m['id']:int((tag==j+1).sum()) for j,m in enumerate(MANIFEST) if (tag==j+1).any()}
    print(idx,visible,flush=True)
    final.save('Work/'+idx+'.png')
    Path('Work/'+idx+'.json').write_text(json.dumps(dict(camera=shot,visible_pixels=visible,solo_comparison=ratios)))
    return final,vs
def cut(d,k,c):
    return not any(a in k for a in ('_rib','clerestory','pendant','portal','crossbar')) and (c[1]<110 or 'reredos' in k or 'mirror' in k or 'cathedra' in k)
def local(zone):
    def select(d,k,c):
        if d!=zone or not cut(d,k,c):return False
        if 'lancet' in k or 'return' in k:
            if d==C:return c[0]<0 or c[2]<-185
            if d in (F,B):return c[0]<(-320 if d==F else 320) or c[2]<-390
            return c[2]<0 or abs(c[0])>(490 if d==W else 748)
        return True
    return select
def full(*args):return True
shots=[
 ('south',dict(eye=[0,26,363],target=[0,76,-25],fov=72),full),
 ('forge',dict(eye=[0,26,-20],target=[0,49,-156],fov=52),full),
 ('west',dict(eye=[-118,26,0],target=[-360,60,0],fov=78),full),
 ('east',dict(eye=[102,26,0],target=[380,62,0],fov=82),full),
 ('legends',dict(eye=[-320,26,-106],target=[-320,53,-340],fov=75),full),
 ('wilds',dict(eye=[320,26,-106],target=[320,54,-340],fov=75),full),
 ('plan',dict(view=[0,1,0],margin=1.08),lambda d,k,c:cut(d,k,c) and (c[1]<49 or k.startswith('weapon'))),
 ('grand',dict(view=[1,.9,.44],margin=1.04),local(C)),
 ('cloister',dict(view=[.41,.76,1],margin=1.04),local(W)),
 ('vault',dict(view=[-.32,.72,1],margin=1.04),local(E)),
 ('forbidden',dict(view=[.64,.77,1],margin=1.04),local(F)),
 ('frontier',dict(view=[.64,.77,1],margin=1.04),local(B))]
if __name__=='__main__':
    for name,cam,select in shots:
        if len(sys.argv)>1 and name not in sys.argv:continue
        cam.update(res=[1920,1120] if name!='plan' else [2688,1736],t=.2)
        im,vs=compose(name,cam,select)
        im.thumbnail((1000,650))
        im.save('Work/'+name+'_small.jpg',quality=94)
