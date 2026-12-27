#!/usr/bin/env python3
"""Calamitous Angel, V3.5. Build from the frozen V3 Free project.
Use --export, --preview, --elements or --movie to run just one stage.
"""
import sys
sys.dont_write_bytecode=True
import base64
from copy import deepcopy
import json
import math
from pathlib import Path
import shutil
import numpy as np
from PIL import Image,ImageDraw
import build_gogmazios_bow_v3 as v3
from build_gogmazios_bow_v3 import (MODEL,OUT,REPORT,TEX,NOCK,N,IDLE,CARRY,SHOT,
    AIM,PEAK,IRON,bb,tex,clay,uid,owners_of,at,controller,flicker_index)

V3=MODEL.with_name('Gogmazios_Bow_V3.bbmodel')
PRIMARY='fire_blast'
ELEMENTS={
    PRIMARY:          '8c180f d94f1c f2a33a fff1c8',
    'dragon_violet':  '4c1248 a81e4a c44dff f0c4ff',
    'thunder_gold':   '7a4c10 dca026 ffe15a fff9d6',
    'ice_cyan':       '14486b 2ca9d4 8ee8ff e8fbff',
    'poison_green':   '1b4d2e 45a86b 95e8b2 dcffea',
}
LABELS=('Fire / Blast','Dragon Violet','Thunder Gold','Ice Cyan','Poison Green')
NEEDLES=('thorn_spine','thorn_bevel_-1','thorn_bevel_1','thorn_pike','coal_tip')
def palette(el):
    return np.uint8([(0,0,0)]+[tuple(bytes.fromhex(c)) for c in ELEMENTS[el].split()])


def variant(el):
    return MODEL.parent/'Variants'/f'Gogmazios_Bow_{el}.bbmodel'


def folder(el):
    return TEX/'Variants'/el


def corners(scene,owner):
    groups=owners_of(scene.bb)
    return np.vstack([scene.cube_data[k][0] for k in scene.elements if groups[k]==owner])


def reforge(doc,base):
    """Re-cut each sloped blade along its centreline and its perpendicular.
    Preserve the rear socket station and the small square peen on the spine.
    """
    groups=owners_of(doc)
    anchor=corners(base,'broadhead')[:,0].min()
    sx,sy,sz=1.18,.84,.90
    for e in doc['elements']:
        if groups[e['uuid']]!='broadhead':
            continue
        c=np.array(e['origin'])
        c[0]=anchor+(c[0]-anchor)*sx
        c[1]=NOCK[1]+(c[1]-NOCK[1])*sy
        dims=np.subtract(e['to'],e['from'])
        if e['name'] in ('lock','peen'):
            dims[:2]*=.88
        else:
            a=math.radians(e['rotation'][2])
            x,y=sx*math.cos(a),sy*math.sin(a)
            t=math.hypot(x,y)
            e['rotation'][2]=round(math.degrees(math.atan2(y,x)),9)
            dims[0]*=t
            dims[1]*=sx*sy/t
        dims[2]*=sz
        # The two steel lands lap at the point. Recess one, so the flats
        # sharing that small area don't fight over the same displayed pixel.
        if e['name'] in ('lower_edge','lower_blade','lower_facet'):
            dims[2]-=.024
        if e['name']=='piercer':
            dims[1]=.30
        e['origin']=clay.vec(c)
        e['from']=clay.vec(c-.5*dims)
        e['to']=clay.vec(c+.5*dims)


def frozen_maps(scene):
    t={entry['name'][:-4]:arr['arr'] for entry,arr in zip(scene.bb['textures'],scene.textures)}
    mer=t['dormant_mer']
    return dict(albedo=t['dormant_albedo'],normal=t['dormant_normal'][:,:,:3],
                height=t['dormant_height'][:,:,0],metallic=mer[:,:,0],roughness=mer[:,:,2],
                emissive=np.zeros((N,N,3),np.uint8)),t['emissive'][:,:,:3]


def slice_uv(uv,pad=0):
    l,t,r,b=uv
    return np.s_[t-pad:b+pad,l-pad:r+pad]


def extend(p):
    return np.pad(p,[(2,2),(2,2)]+[(0,0)]*(p.ndim-2),'edge')


def material(e,owner):
    if e['color']==1 and owner!='broadhead': return v3.BLUE
    if e['color']==3:
        return v3.FEATHER if owner=='gold_fletching' or owner.startswith('reserve') else v3.GOLD
    return v3.HIDE if e['color']==4 else IRON


def cuts(name,side,original,substrate):
    # Preserve the old fire front on the tips. Read the six V3 heat levels
    # as *positions* on a thorn. No RGB value from V3 enters a new palette.
    strength=original.max(2)
    if name.endswith('inside_lip'):
        # One narrow cut, with a cooler return on the far side of the curve.
        # Indices 5..7 are the three reflective tiers. Tier 4 is tip-only.
        lo,hi=np.nonzero(strength)[0][[0,-1]]
        index=int(name[:2])
        # End the last stroke a texel before the split heel.
        if index==6: lo+=1
        steps={2:[5,5,6,6,6,7,7],4:[5,5,6,6,7,7,6,6],6:[7,7,6,6,5,5]}[index]
        mask=np.zeros_like(strength)
        x=int(np.nonzero(strength)[1][0])
        assert hi-lo+1==len(steps)
        mask[lo:hi+1,x]=steps
        assert np.count_nonzero(mask,axis=1).max()==1
        return mask
    assert name[3:] in NEEDLES
    level=np.digitize(strength,[1,160,228]).astype(np.uint8)
    level[original[:,:,2]>=160]=4
    # Keep the pair of grey edge pixels at a cut which would otherwise
    # leave an isolated grey nick on the first row of the hot blade.
    if level.shape[1]>3 and side in ('south','up'):
        rim=np.flatnonzero(level[0])
        if rim.size and rim[0]>=2:
            x=rim[0]
            if (np.array_equal(substrate[0,x-1],substrate[0,x]) and
                    not np.array_equal(substrate[0,x-2],substrate[0,x])):
                level[0,x]=0
    return level


def islands(doc,base):
    prev,glow=frozen_maps(base)
    owners=owners_of(doc)
    cold,uv,masks={},{},{}
    # All untouched faces retain the exact V3 coordinates. Use the unused
    # band below the V3 atlas only for lands which outgrow their old space.
    top=max(f['uv'][3] for e in doc['elements'] for f in e['faces'].values())+6
    skyline=np.full(N,top-2,int)
    bigger=[]
    for i,e in enumerate(doc['elements']):
        owner=owners[e['uuid']]
        for j,face in enumerate(bb.FACES):
            rect=e['faces'][face]['uv']
            key=owner,e['name'],face
            if owner=='broadhead':
                cold[key]=v3.cold_face(e,face,owner,6*i+j)[0]
                w,h=cold[key].size
                x,y,r,b=rect
                if w>r-x or h>b-y:
                    bigger.append((key,rect))
                else:
                    rect[:]=[x,y,x+w,y+h]
            else:
                box=slice_uv(rect)
                maps={k:p[box].copy() for k,p in prev.items()}
                cold[key]=tex.Tile(material(e,owner),maps,np.zeros(maps['height'].shape,bool))
                if glow[box].any():
                    assert owner in ('upper_limb','upper_flex','lower_limb','lower_flex')
                    assert material(e,owner)==IRON
                    masks[key]=cuts(e['name'],face,glow[box],maps['albedo'])
            uv[key]=rect
    for key,rect in sorted(bigger,key=lambda pair:cold[pair[0]].size[::-1],reverse=True):
        w,h=cold[key].size
        row=np.lib.stride_tricks.sliding_window_view(skyline,w+6).max(1)
        x=int(row.argmin())
        y=int(row[x])
        assert y+h+6<=N
        rect[:]=[x+2,y+2,x+w+2,y+h+2]
        skyline[x:x+w+6]=y+h+6
    print('Faces',len(cold),'relocated head faces',len(bigger),'atlas height',skyline.max())
    return cold,uv,masks


def heat_bank(cold,masks,el):
    # The lit face carries the original iron roughness, metal, relief and
    # all its cold pigments. Add just the four authored radiance stops.
    name='tempered_'+el
    steel=tex.RECIPES[IRON]
    tex.RECIPES[name]=tex.Recipe(steel.colors+' '+ELEMENTS[el],steel.roughness,
                                 steel.metallic,tex.RECIPES[v3.FIRE].limit,
                                 steel.extra_steps+(1,3,5,6))
    tex.EMISSIVES.add(name)
    pigments=palette(el)
    result=dict(cold)
    for key,level in masks.items():
        src=cold[key]
        paint=src.maps['albedo'].copy()
        emitted=pigments[np.where(level>4,level-4,level)]
        on=level>0
        paint[on,:3]=emitted[on]
        maps=dict(src.maps,albedo=paint,emissive=emitted)
        result[key]=tex.Tile(name,maps,src.inlay)
    return result


def save(folder,name,channel,data):
    path=folder/(name+'.png')
    tex.save_channel(path,channel,data)
    return np.asarray(Image.open(path))


def atlas(bank,uv):
    fill=dict(albedo=[17,19,26,255],normal=[128,128,255],height=128,
              metallic=0,roughness=148,emissive=[0,0,0])
    maps={ch:np.full((N,N)+np.shape(c),c,np.uint8) for ch,c in fill.items()}
    for k,t in bank.items():
        region=slice_uv(uv[k],2)
        for channel,data in t.maps.items():
            maps[channel][region]=extend(data)
    maps['mer']=np.dstack([maps['metallic'],maps['emissive'].max(2),maps['roughness']])
    return maps


def persist(directory,bank,uv,prefix=''):
    saved={ch:save(directory,prefix+ch,ch,data) for ch,data in atlas(bank,uv).items()}
    assert np.array_equal(saved['mer'],np.dstack([saved['metallic'],saved['emissive'].max(2),
                                                   saved['roughness']]))
    return saved,tex.audit_deai_textures(bank,uvs=uv,atlas=saved)


def zone_map(uv,masks):
    buffer=np.zeros((N,N),np.uint8)
    for k,m in masks.items():
        buffer[slice_uv(uv[k],2)]=extend(m)
    return buffer


def pulse(directory,el,maps,zones,report):
    # Scalar modulation per colour, preserving hue even at partial power.
    # Reflected light on the bevel peaks below direct light on the tips.
    points=np.array([1.,.986,.957,.927,.918,.939,.968,.994])
    grooves=np.array([.69,.71,.72,.715,.69,.67,.65,.66])
    count=maps['emissive'].any(2)
    on=zones>0
    assert np.array_equal(count,on)
    allowed=palette(el)[1:]
    unique=np.unique(maps['emissive'][on],axis=0)
    assert set(map(tuple,unique))==set(map(tuple,allowed))
    assert np.array_equal(maps['albedo'][on,:3],maps['emissive'][on])
    frames=[]
    for level,reflection in zip(points,grooves):
        factor=np.where(zones>4,reflection,level)
        frames.append(np.rint(maps['emissive']*factor[:,:,None]).astype(np.uint8))
    strip=save(directory,'emissive_anim','emissive',np.vstack(frames))
    assert np.array_equal(strip,np.vstack(frames))
    assert tex.pixel_defects(strip,'emissive')==(0,0)
    assert not strip.reshape(8,N,N,3)[:,~on].any()
    stored=save(directory,'emission_zones','zones',zones*32)
    assert np.array_equal(stored,zones*32)
    report.update(element_stops=['#'+c for c in ELEMENTS[el].split()],
                  unauthorized_emission_pixels=int(np.count_nonzero(maps['emissive'][~on])),
                  flipbook=dict(frames=8,fps=10,orphans=0,checkers=0,leaks=0))


def embed(doc,el):
    # Only this finish's maps are embedded. Retain the controller and texture
    # IDs so the one viewport plug-in also works after a project-tab switch.
    directory=folder(el)
    data=dict(doc,name=MODEL.stem if el==PRIMARY else variant(el).stem,
              model_identifier='calamitous_angel_'+el,textures=deepcopy(doc['textures']),
              texture_groups=deepcopy(doc['texture_groups']))
    data['texture_groups'][1]['name']='Calamitous Angel · '+LABELS[list(ELEMENTS).index(el)]
    data['textures'].append(dict(name='emission_zones.png',uuid=uid('emission_zones'),
        id=str(len(data['textures'])),internal=True,file_format='png',path='',visible=True,
        pbr_channel='color',width=N,height=N,uv_width=N,uv_height=N,render_mode='default'))
    for t in data['textures']:
        b=(directory/t['name']).read_bytes()
        t['source']='data:image/png;base64,'+base64.b64encode(b).decode('ascii')
    variant(el).write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'))+'\n')


def order(tree):
    for node in tree:
        if isinstance(node,str):
            yield node
        else:
            yield from order(node['children'])


def dimensions(scene):
    p=corners(scene,'broadhead')
    l,w,d=np.ptp(p,axis=0)
    return dict(length=float(l),width=float(w),depth=float(d),aspect=float(l/w))


def geometry_check(scene,base,report):
    ids=list(order(scene.bb['outliner']))
    owners=owners_of(base.bb)
    assert ids==list(order(base.bb['outliner']))
    assert all(scene.bb[k]==base.bb[k] for k in ('animations','groups','outliner'))
    assert len(ids)==len(scene.bb['elements'])==len(scene.elements)==415
    assert all(scene.elements[k]==base.elements[k] for k in ids if owners[k]!='broadhead')
    assert all(e['type']=='cube' for e in scene.bb['elements'])
    size=min(float(min(np.subtract(e['to'],e['from']))) for e in scene.elements.values())
    assert size>=.28
    before=dimensions(base)
    after=dimensions(scene)
    changes={k:100*(after[k]/before[k]-1) for k in ('length','width','depth')}
    assert 15<=changes['length']<=20 and -20<=changes['width']<0
    parts=[len(list(order([n]))) for n in scene.bb['outliner'][:3]]
    assert parts==[211,44,160]
    stable={}
    for c,f in [(CARRY,0),(IDLE,0),(SHOT,PEAK),(AIM,0)]:
        a=scene.collect_quads(c,at(f))[1]
        b=base.collect_quads(c,at(f))[1]
        visible=[k for k in ids if c!=CARRY or owners[k] not in ('shaft','broadhead','gold_fletching')]
        mask=np.repeat([owners[k]!='broadhead' for k in visible],8)
        stable[c]=v3.error(a[mask],b[mask])
    assert max(stable.values())==0.
    report.update(cubes=len(ids),meshes=0,bow=parts[0],lance=parts[1],quiver=parts[2],
                  min_bb=round(size,6),unchanged_cubes=sum(owners[k]!='broadhead' for k in ids),
                  head=dict(v3_bb=before,v35_bb=after,change_pct=changes),
                  non_head_pose_errors_bb=stable,joins_bb={},charge_joins={},fps=v3.FPS,
                  clip_end_frames=v3.CLIPS)
    v3.check_motion(scene,ids,report)
    assert abs(report['folded_height']-42.4144672693457)<1.e-6


def build():
    source=bb.BBScene(V3)
    doc=deepcopy(source.bb)
    reforge(doc,source)
    cold,uv,masks=islands(doc,source)
    zone=zone_map(uv,masks)
    variant(PRIMARY).parent.mkdir(exist_ok=True)
    folder(PRIMARY).mkdir(exist_ok=True,parents=True)
    base,dormant=persist(folder(PRIMARY),cold,uv,'dormant_')
    assert not base['emissive'].any() and not base['mer'][:,:,1].any()
    original,_=frozen_maps(source)
    for k,r in uv.items():
        if k[0]=='broadhead':
            continue
        for channel,data in original.items():
            assert np.array_equal(base[channel][slice_uv(r)],data[slice_uv(r)]),(k,channel)
    tips={(k[0],k[1]) for k in masks if k[1].endswith('_coal_tip')}
    seam=[k for k in masks if k[1].endswith('_inside_lip')]
    assert len(tips)==8 and len(seam)==18
    support=dict(thorns=sum(int(np.count_nonzero(v)) for k,v in masks.items() if k not in seam),
                 grooves=sum(int(np.count_nonzero(masks[k])) for k in seam))
    print('Cold atlas passed, light texels',support,flush=True)
    reports={}
    for el in ELEMENTS:
        out=folder(el)
        out.mkdir(exist_ok=True,parents=True)
        if el!=PRIMARY:
            for name in base:
                path=folder(PRIMARY)/('dormant_'+name+'.png')
                shutil.copyfile(path,out/path.name)
                assert np.array_equal(np.asarray(Image.open(out/path.name)),base[name])
        hot=heat_bank(cold,masks,el)
        charged,info=persist(out,hot,uv)
        # Check every texel, including padded borders and unused atlas space.
        diffs={ch:int(np.count_nonzero(data[zone==0]!=base[ch][zone==0]))
               for ch,data in charged.items()}
        assert not any(diffs.values()),diffs
        for ch in ('normal','height','metallic','roughness'):
            assert np.array_equal(charged[ch],base[ch])
        pulse(out,el,charged,zone,info)
        info.update(unlit_chassis_diffs=sum(diffs.values()),incandescent_tips=len(tips),
                    thermal_texels=support,seam_max_width_px=1,cold_emission_pixels=0,
                    shared_surface_diffs=0)
        embed(doc,el)
        # Each project passes the same animation and geometry checks by
        # reading the exported keys and face boxes back, including UVs.
        sc=bb.BBScene(variant(el))
        for field in ('elements','groups','outliner','animations'):
            assert sc.bb[field]==doc[field]
        for t in sc.bb['textures']:
            assert base64.b64decode(t['source'].split(',',1)[1])==(out/t['name']).read_bytes()
        reports[el]=info
        print(el,'passed',info['faces'],'faces, palette',info['element_stops'],flush=True)
    for p in folder(PRIMARY).glob('*.png'):
        shutil.copyfile(p,TEX/p.name)
        assert p.read_bytes()==(TEX/p.name).read_bytes()
    shutil.copyfile(variant(PRIMARY),MODEL)
    assert MODEL.read_bytes()==variant(PRIMARY).read_bytes()
    report=dict(reports[PRIMARY],dormant=dormant,variants=reports,primary=PRIMARY,
                padding=2,gutter=2,ppu=4,version='3.5',unlit_v3_non_head_diffs=0,
                occupied_height=max(r[3] for r in uv.values())+2)
    geometry_check(bb.BBScene(MODEL),source,report)
    REPORT.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    print(report['head'],report['max_error_bb'],flush=True)


class Studio(v3.Studio):
    """Sample the current project's flipbook, with the same gains as the plug-in."""
    def __init__(self,path=MODEL):
        super().__init__(path)
        self.zones=self.layers['emission_zones'][:,:,0]//32

    def maps(self,clip,frame):
        x,y,z=controller(self.scene,clip,frame)
        weights=np.array([0,x,.55*x+.45*y,.18*x+.82*y,.2*y+.8*z])
        gain=weights[[0,1,2,3,4,1,2,3]][self.zones]
        light=self.strip[flicker_index(clip,frame)]
        em=np.floor(light*gain[:,:,None]+.5).astype(np.uint8)
        mer=self.layers['dormant_mer']
        return dict(albedo=self.layers['dormant_albedo'],normal=self.layers['dormant_normal'][:,:,:3],
                    metallic=mer[:,:,0],roughness=mer[:,:,2],emissive=em)


def element_sheet():
    """Matched view and exposure. The second row examines the same two spikes."""
    width,gap=1120,20
    board=Image.new('RGB',(width*5+gap*4+80,2040),v3.INK)
    v3.header(board,'GOGMA ARTIAN    /    FIVE ELEMENTS','GOGMAZIOS    ·    BOW      /      FULL DRAW')
    paint=ImageDraw.Draw(board)
    paint.line((40,185,board.width-40,185),fill='#455164',width=2)
    for j,(el,name) in enumerate(zip(ELEMENTS,LABELS)):
        st=Studio(variant(el))
        left=40+j*(width+gap)
        ramp=palette(el)[1:]
        tint=ramp[2].astype(float)/255
        ink=tuple(int(c) for c in ramp[2])
        v3.title(board,(left+17,269),f'{j+1:02d}',58,'serial',ink)
        v3.title(board,(left+102,265),name.upper(),49,'label',v3.WHITE)
        for i,c in enumerate(ramp):
            x=left+width-309+75*i
            paint.rectangle((x,248,x+68,277),tuple(int(a) for a in c))
        full=v3.backdrop((width,956),(28,39,55),(135,146,156),(.49,.48),(.64,.76))
        pair=st.photo(SHOT,PEAK,full.size,['bow','lance_arrow'],(23,11,-11),
                      exposure=1.23,aa=1.33,margin=1.069)
        v3.composite(full,pair,halo=11,shadow=14,tint=tint)
        board.paste(full,(left,341))
        detail=v3.backdrop((width,680),(18,25,41),(93,111,128),(.53,.67),(.7,.73))
        pair=st.photo(SHOT,PEAK,detail.size,['upper_limb'],(9,-14,5),
                      exposure=1.23,aa=1.26,lock=(55,(-12.1,17.7,0)))
        v3.composite(detail,pair,halo=17,shadow=10,tint=tint)
        board.paste(detail,(left,1315))
    board.save(OUT/'element_variants_sheet.png')
    print('Saved five-element comparison',flush=True)


def plates():
    st=Studio()
    v3.hero(st)
    v3.showcase(st)
    v3.progression(st)
    v3.diagnostics(st)
    element_sheet()


if __name__=='__main__':
    if '--elements' in sys.argv:
        element_sheet()
    elif '--movie' in sys.argv:
        v3.movie(Studio)
    else:
        if '--preview' not in sys.argv:
            build()
        if '--export' not in sys.argv:
            plates()
