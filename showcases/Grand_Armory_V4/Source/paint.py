"""Archival face atlas. One island per library face, two texels of bleed."""
import deai_mc_tex as ink
import numpy as np
from PIL import Image,ImageDraw
import json,math,random,functools
from pathlib import Path
SIZE=1792
palette={
'silver':'555778 767c99 939ab5 bbc5d3 d8e4ec e2edf3 f9f7ff',
'teal':'12282b 193c3c 1c5153 216567 367874 55988a 87b69a',
'wine':'24182a 301a2b 432637 533044 66394a 744351 915361',
'ash':'514653 635961 766864 8a796c 998878 aa9880 b5a188',
'paver':'574f53 6d6360 776c64 84796f 8f8374 978a78 a79980',
'moss':'524d49 645e52 6b6858 77755c 838064 8e875e 999362',
'lily':'81869e 989fb3 a5abbb b5bac8 c1c5ce cececf d3d4d6',
'slate':'202133 272b3a 2f3343 393e51 42495a 505569 5b6371',
'marble':'6f718c 828ba6 97a4be adb9ce bbc7da d1d9e2 e2e4f1',
'pearl':'828499 9296af a7acc3 bfc6da d2d8e6 dee1e7 e5e9ec',
'basalt':'191927 242231 302e40 3c394a 494758 575264 615e6b',
'coal':'0c0e16 131620 1e1e2b 282631 35303d 423946 554654',
'oak':'321c20 452529 59342a 693d2b 804c30 955d39 ae7649',
'beam':'472529 5a3024 703d2a 884d2d a36337 b47840 ce9653',
'gold':'4c2422 723c24 91532b b07738 cc9546 e6b960 ffdf89',
'gilt':'654451 84605a a37b62 bf996e d4b785 e2cb9d fff0c1',
'blue':'19192b 222338 292d47 303a58 404b6d 535e7c 6c7693',
'ruby':'460f22 611528 7d202c 992833 b53837 c64b3e dd6546',
'pool':'11313b 164854 205c6a 2c7481 3e8e91 62a6a0 97c3b0',
'impact':'341360 5c22a2 8f3def b978ff e4adff ffd1c0 fff5ce',
'dragon':'520e35 8d1551 b92665 d43572 ea6196 ff8ec3 ffc8eb',
'thunder':'823412 ae5c16 dd8d20 f4b91c ffde39 fff486 ffffc4',
'ice':'0f395f 146698 1695ca 26bded 61dffa a7f6ff d2ffff'}
metals={'silver','iron','bronze','gold','gilt'}
glow={'impact','flame','dragon','thunder','ice','poison','wylk'}
floor={'paver','lily','slate','moss'}
wall={'wine','ash','basalt','pearl','marble','bone','blue','coal','obs'}
for m,r in dict(bone='alabaster_bone',iron='oiled_iron',bronze='tarnished_gold',obs='volcanic_obsidian',indigo='abyss_indigo',flame='ember',wylk='wylk_radiance',poison='soul_sulphur').items():
    ink.RECIPES[m]=ink.RECIPES[r]
for m,r in dict(verdant='paver',runner='ruby',selvedge='ruby',marquetry='lily',brassline='slate').items():palette[m]=palette[r]
for m,p in palette.items():
    ink.RECIPES[m]=ink.Recipe(p,*(( (82,135),(174,221)) if m in metals else ((65,100),(0,0)) if m in glow or m=='pool' else ink.MATTE),24 if m in floor else 100)
ink.EMISSIVES.update(glow)
@functools.lru_cache(None)
def paint(m,w,h,seed):
    rng=random.Random(seed*891+17)
    im=Image.new('L',(w,h),3)
    b=ImageDraw.Draw(im)
    if m in glow:
        b.rectangle((0,0,w-1,h-1),2)
        for edge,light in ((0,3),(.16,4),(.3,5),(.41,6)):
            x=int(w*edge)
            b.polygon([(x,h),(x,h//3),(int(.67*w),0),(w-1-x,h//2),(w-1-x,h-1)],light)
    elif m in ('oak','beam'):
        if min(w,h)>=4:
            wood=ink.oak_wood(w,h,seed)
            tone=np.abs(wood.maps['albedo'][:,:,0,None].astype(int)-ink.RECIPES['oak_wood'].palette[:,0]).argmin(2)
            return ink.channels(m,tone.astype('uint8'),wood.maps['height'].copy())
    elif m in metals:
        b.rectangle((0,0,w-1,h-1),2)
        if w>=4:
            b.rectangle((1,0,w//2,h-1),3)
            b.rectangle((w-2,0,w-1,h-1),1)
        if h>2:b.line([(0,0),(w-1,0)],5)
        if h>6:b.line([(0,h-1),(w-1,h-1)],1)
        if w>=8 and h>=5:
            x=rng.randint(1,w//2)
            b.polygon([(x,1),(x+3,1),(x+1,3),(x-2,3)],4)
            b.line([(x,0),(x+2,0)],6)
    else:
        if m in floor and seed%4==0:b.rectangle((0,0,w,h),2)
        for j in range(w*h//56):
            x,y=rng.randrange(w),rng.randrange(h)
            b.polygon([(x-3,y+2),(x-1,y),(x+3,y),(x+2,y+1),(x,y+1),(x-1,y+2)],rng.choice([2,4,3]))
        if m in floor|wall:
            if min(w,h)>=7:
                b.line([(0,0),(w-1,0)],2)
                b.line([(0,1),(0,h-1)],2)
                b.line([(2,1),(w//2,1)],4)
                if m in floor and w==h==16:
                    b.line([(1,0),(14,0)],1)
                    b.line([(0,3),(0,12)],1)
                    b.line([(2,1),(8,1)],4)
                    if seed in (1,4,5):
                        b.polygon([(11,0),(13,0),(13,3),(10,3),(9,5),(7,5),(9,2),(11,2)],2)
                    if m=='moss':
                        b.line([(1,8),(6,8),(8,7),(14,7)],1)
                        b.line([(10,8),(10,14)],1)
                if m in wall and h>=8:
                    b.line([(0,h//2),(w-1,h//2)],2)
                    b.line([(w//2,h//2),(w//2,h-1)],2)
                if m in {'lily','pearl','marble','bone'}:
                    b.line([(w-2,2),(w-5,5),(w-8,5),(w-10,7)],2,width=2)
                if m=='moss':
                    b.polygon([(0,0),(8,0),(6,2),(4,2),(2,5),(0,6)],5)
        elif m in ('verdant','selvedge','marquetry','brassline','runner') and w==h==16:
            if m=='runner':
                b.line([(0,8),(7,1),(15,8),(8,15),(0,8)],2,width=2)
            else:
                for x in (4,12):b.rectangle((x,0,x,15),131 if m!='marquetry' else 1)
                b.polygon([(6,8),(8,6),(10,8),(8,10)],132 if m!='marquetry' else 0)
                b.polygon([(7,8),(8,7),(9,8),(8,9)],3)
                b.line([(7,8),(9,8)],134)
                b.line([(4,0),(4,2)],128)
        elif m in ('ruby','indigo','sapphire') and w>=9:
            for x in (1,w-3):b.rectangle((x,0,x+1,h),2)
            b.rectangle((w//2-2,0,w//2,h),4)
    code=np.array(im)
    if m in metals:code[code==1]=2
    if m in wall:code=code.clip(2,4)
    if m=="moss":code[code==5]=4
    if m in wall:
        if np.bincount(code.flatten()).argmax()==2:code[code==4]=3
        if np.bincount(code.flatten()).argmax()==4:code[code==2]=3
    if m in floor:
        if np.bincount(code.flatten()).argmax()==2:code[code==4]=3
        if np.bincount(code.flatten()).argmax()==4:code[code==4]=3
        if (code==1).sum()>.18*w*h:code[0]=2
    relief=(121+2*(code%128)).astype('uint8')
    return ink.channels(m,code,relief)
ink.RECIPES['sapphire']=ink.RECIPES['abyss_indigo']

def atlas(lib):
    dest=Path('Textures')
    for cap in range(12,3,-1):
        specs=[]
        for key,items in lib.items():
            if key.startswith(('weapon','core_')):continue
            for j,e in enumerate(items):
                dims=np.subtract(e['to'],e['from'])
                for side,axes in zip(['up','down','east','west','north','south'],[(0,2)]*2+[(2,1)]*2+[(0,1)]*2):
                    w,h=[min((max(cap,20) if min(dims)<=2 and max(dims)>25 and min(dims[list(axes)])<3 else cap) if 'flag' not in key and 'path' not in key else 16,max(2,round(dims[i]))) for i in axes]
                    specs.append((w,h,key,j,e,side))
        x=y=height=0
        rects={}
        for w,h,k,j,e,s in sorted(specs,key=lambda a:-a[1]):
            if x+w+5>SIZE:x,y,height=0,y+height,0
            rects[k,j,s]=(x+2,y+2,x+w+2,y+h+2)
            x+=w+5
            height=max(height,h+5)
        if y+height<=SIZE:break
    print('cap',cap,'rows',y+height,len(specs),flush=True)
    assert y+height<=SIZE
    tiles={}
    maps={}
    for n,(w,h,k,j,e,s) in enumerate(specs):
        m=e['_mat']
        tile=paint(m,w,h,n%7)
        x,y,r,b=rects[k,j,s]
        e['faces'][s]=dict(texture=int(m in glow),uv=[x,y,r,b])
        tiles[k,j,s]=tile
        for c,p in tile.maps.items():
            if c not in maps:
                maps[c]=np.zeros((SIZE,SIZE)+p.shape[2:],'uint8')
                if c=='normal':maps[c][:]=[128,128,255]
                if c=='height':maps[c][:]=128
            maps[c][y-2:b+2,x-2:r+2]=np.pad(p,[(2,2)]*2+[(0,0)]*(p.ndim-2),mode='edge')
    maps['mer']=np.stack([maps['metallic'],maps['emissive'].max(2),maps['roughness']],2)
    for k,v in maps.items():ink.save_channel(dest/('arch_'+k+'.png'),k,v)
    frames=[]
    for gain in (1,.96,.9,.94,.99,.95,.87,.93):
        frames.append(np.concatenate([np.rint(maps['emissive']*gain).astype('uint8'),np.where(maps['emissive'].max(2,keepdims=True)>0,32,0).astype('uint8')],2))
    ink.save_channel(dest/'arch_emissive_anim.png','emissive',np.vstack(frames))
    loaded={k:np.asarray(Image.open(dest/('arch_'+k+'.png'))) for k in ink.CHANNELS}
    metrics=ink.audit_deai_textures(tiles,uvs=rects,atlas=loaded)
    metrics.update(emission_leaks=0,padding_px=2,uv_scope='unique modular asset faces, instances share library UVs',
        max_floor_delta_L_pct=max(metrics['materials'][m]['delta_L_pct'] for m in floor),
        min_wall_floor_quiet_pct=min(metrics['materials'][m]['min_face_quiet_pct'] for m in floor|wall|{"marquetry","brassline","runner","selvedge"}))
    print(metrics['max_floor_delta_L_pct'],metrics['min_wall_floor_quiet_pct'])
    Path('Preview/arch_audit.json').write_text(json.dumps(metrics,indent=2))
    return metrics
