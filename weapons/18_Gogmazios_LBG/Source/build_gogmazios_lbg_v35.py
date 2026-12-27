#!/usr/bin/python3
"""Bethorned Agony • V3.5. Run with /usr/bin/python3 -B and NumPy + Pillow.
V3 is the frozen sculpt, UV layout and rig. All finishes share one extension
and the same mechanical keys. The four shots of light are viewport effects.
"""
import sys
sys.dont_write_bytecode = True
from copy import deepcopy
import base64
import io
import json
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import build_gogmazios_lbg_v3 as v3
from build_gogmazios_lbg_v3 import (MODEL,TEX,PRE,REPORT,FLAME,FPS,FIRE,CARRY,DEPLOY,AIM,
    LIGHT,FLASH,ROOTB,IRON,GOLD,LIMBS,N,Z,bb,ggx,ink,v,rot,uid,control,seconds,nodes,
    faces_by_group,put,save_image)

V3=MODEL.with_name('Gogmazios_LBG_V3.bbmodel')
PRIMARY='fire_blast'
ELEMENTS={
    PRIMARY:         ('8c180f','d94f1c','f2a33a','fff1c8'),
    'dragon_violet': ('4c1248','a81e4a','c44dff','f0c4ff'),
    'thunder_gold':  ('7a4c10','dca026','ffe15a','fff9d6'),
    'ice_cyan':      ('14486b','2ca9d4','8ee8ff','e8fbff'),
    'poison_green':  ('1b4d2e','45a86b','95e8b2','dcffea'),
}
LABELS=['Fire / Blast','Dragon','Thunder','Ice','Poison']
HAN=['火 / 爆破','龙','雷','冰','毒']
# Passive trim replaces only the brass stops. These chips retain the response
# of the polished inset metal and have no entry in the light mask.
TRIM={'ice_cyan':      '192431 29394a 41556a 59738c 8099af 9fb3c5 b6c7d4',
      'dragon_violet': '201a29 36293f 554060 735482 966da2 b68ac4 c89bd4',
      'poison_green':  '162321 223733 38544d 537867 78a48e 89baa8 acccb9'}
STROKE=3.5
SLEEVE='telescoping_muzzle'
FACES=v3.FACE_AXES
PARTS=('lance_flute','lance_fillets','beak','fang')
JET_NAMES=[e[0] for e in FLAME]

def model_path(el):
    return MODEL if el==PRIMARY else MODEL.parent/'Variants'/f'Gogmazios_LBG_{el}.bbmodel'

def colour(code):
    return tuple(bytes.fromhex(code))

def euler(M):
    x=math.atan2(M[2,1],M[2,2])
    y=math.atan2(-M[2,0],math.hypot(M[0,0],M[1,0]))
    z=math.atan2(M[1,0],M[0,0])
    return np.degrees([x,y,z]).round(8).tolist()

def place(c,center,r):
    half=(v(c['to'])-c['from'])*.5
    c.update(origin=center.round(8).tolist(),rotation=r,to=(center+half).round(8).tolist())
    c['from']=(center-half).round(8).tolist()

def small_end(c):
    return c['name'].startswith('lancet_') and c['name'].endswith('_1')

def recut(doc):
    gs={g['name']:g for g in doc['groups']}
    tree={item['uuid']:item for item in nodes(doc['outliner'])}
    barrel=tree[gs['barrel_recoil']['uuid']]['children']
    flash=tree[gs[FLASH]['uuid']]
    barrel.remove(flash)
    axis=[0.,0.,15.35]
    doc['groups'].append(dict(name=SLEEVE,uuid=uid(SLEEVE),origin=axis,rotation=[0]*3,isOpen=False))
    children=[]
    barrel.append(dict(uuid=uid(SLEEVE),children=children))
    for g in doc['groups']:
        if g['name']==FLASH or g['name'].startswith('jet_'):
            g['origin'][2]+=STROKE
    for c in doc['elements']:
        if small_end(c):
            # Split the former 32-degree twist across the shoulder and
            # draw the socket 0.08 units into the iron. The point stays put.
            m=rot(*c['rotation'])
            place(c,v(c['origin'])-.08*m[:,2],euler(m@rot(0,0,-18)))
        elif c['name'] in ('beak','fang'):
            p=v(c['origin'])
            p[:2]*=(1.125/1.33 if c['name']=='beak' else .81/.94)
            p[2]+=STROKE
            r=list(c['rotation'])
            if c['name']=='beak': r[0]=11.5
            place(c,p,r)
            barrel.remove(c['uuid'])
            children.append(c['uuid'])
    # A true hollow, eight-stave inner barrel and four swept continuation
    # ribs. The sleeve sits inside the existing octagonal shroud at both stops.
    def stave(name,j,radius,depth,size,pitch,chip):
        c=dict(type='cube',uuid=uid(name+str(j)),name=name,box_uv=False,autouv=0,
               color=chip,faces={},to=list(size))
        c['from']=[0,0,0]
        place(c,rot(0,0,j*45)@v([0,radius,depth]),[pitch,0,j*45])
        doc['elements'].append(c)
        children.append(c['uuid'])
    for j in range(8):
        stave('lance_flute',j,.968,17.90,(1.033,.535,5.19),4.45,0)
        if not j%2:
            stave('lance_fillets',j,1.266,17.985,(.615,.394,4.13),4.29,2)
    children.append(flash)
    for clip in doc['animations']:
        stops=[(0,-STROKE if clip['name'] in (CARRY,DEPLOY) else 0.)]
        if clip['name']==DEPLOY:
            stops.extend([(22,-STROKE),(24,-3.24),(26,-2.09),(28,-.46),(29,0.)])
        stops.append((round(FPS*clip['length']),stops[-1][1]))
        keys=[dict(channel='position',interpolation='linear',time=f/FPS,
                   data_points=[dict(x='0',y='0',z=str(z))],uuid=uid(f"{clip['name']}/sleeve/{f}"))
              for f,z in stops]
        clip['animators'][uid(SLEEVE)]=dict(name=SLEEVE,type='bone',keyframes=keys)

def read_original(doc):
    return {tx['name'][:-4]:io.BytesIO(base64.b64decode(tx['source'].split(',')[1]))
            for tx in doc['textures']}

def physical(original):
    def data(k):
        return np.array(Image.open(original['dormant_'+k]))
    m=data('mer')
    return dict(albedo=data('albedo'),normal=data('normal'),height=data('height'),
                roughness=m[:,:,2],metallic=m[:,:,0],emissive=np.zeros((N,N,3),np.uint8))

def cut_tile(tables,uv,material):
    x,y,X,Y=uv
    maps={c:p[y:Y,x:X].copy() for c,p in tables.items()}
    return ink.Tile(material,maps,np.zeros((Y-y,X-x),bool))

def polish(e,face,w,h):
    b=ink.Brush(w,h,face,0)
    # The longitudinal cuts run to the bevel instead of ringing each step.
    if small_end(e):
        b.tone[:]=2
        b.height[:]=126
        if face in ('east','west','up','down'):
            d={'east':1-b.u,'west':b.u,'up':b.v,'down':1-b.v}[face]
            s=b.v if face in ('east','west') else b.u
            b.dab(d<.27,1,124)
            b.dab((d>.3)&(s<.67-.28*d),3,129)
            b.dab((s<.25)&(d>.38)&(d<.89),4,131)
        elif face=='south':
            b.dab(b.v<.28,3,129)
    else:
        fillet=e['name']=='lance_fillets'
        b.tone[:]=3 if fillet else 2
        if face in ('up','down','east','west'):
            d={'east':1-b.u,'west':b.u,'up':b.v,'down':1-b.v}[face]
            s=b.v if face in ('east','west') else b.u
            b.dab(s>.6,1,124)
            b.dab((s<.32)&(d>.28),4 if fillet else 3,131)
            b.dab((d<.39)&(s>.35),1,125)
            b.dab((s<.39)&(d>.425)&(d<.64),5 if fillet else 4,133)
            b.dab((s>.4)&(d>.88),2,127)
            if face=='down' and not fillet:
                b.tone[:]=1
                b.dab(s>.61,0,123)
    return b.finish(IRON)

def islands(doc,base):
    owners=faces_by_group(doc)
    uv={}
    cold={}
    trim=[]
    masks={}
    # V3 has unoccupied space below all of its face islands. Keep the original
    # UV of every existing face, including both small vent chambers.
    start=max(f['uv'][3] for e in doc['elements'] for f in e['faces'].values())+6
    x,y,tall=2,start,0
    def alloc(w,h):
        nonlocal x,y,tall
        if x+w+3>N:
            x,y,tall=2,y+tall+6,0
        here=[x,y,x+w,y+h]
        assert here[3]+3<=N
        x+=w+6
        tall=max(tall,h)
        return here
    for i,e in enumerate(doc['elements']):
        g=owners[e['uuid']]
        size=np.maximum(1,np.floor(4*(v(e['to'])-e['from'])+.5)).astype(int)
        for j,(face,axes) in enumerate(FACES.items()):
            k=(i,face)
            w,h=map(int,size[list(axes)])
            if face not in e['faces']:
                e['faces'][face]=dict(uv=alloc(w,h),texture=0)
            rect=uv[k]=e['faces'][face]['uv']
            if e['name'] in PARTS[:2] or small_end(e):
                cold[k]=polish(e,face,w,h)
            else:
                mat=v3.paint(e,g,face,w,h,7*i+j).material
                cold[k]=cut_tile(base,rect,mat)
                if mat==GOLD:trim.append(k)
            if e['name']=='channel' and face=='up':
                assert (w,h)==(3,71)
                levels=np.zeros((h,w),np.uint8)
                # Two fine recessed slits separated by an unlit bridge.
                levels[13:36,1]=[1]*2+[2]*3+[3]*13+[2]*3+[1]*2
                levels[39:56,1]=[1]*2+[2]*3+[3]*7+[2]*3+[1]*2
                masks[k]=levels
            if e['name']=='hot_chamber' and face==('east' if e['origin'][0]>0 else 'west'):
                assert (w,h)==(13,3)
                levels=np.zeros((h,w),np.uint8)
                # One central line of fire seen through the three canted vents.
                # The drum occludes the middle row from the side. Place
                # the slit on the upper row and align its peaks to the gaps.
                slit=[3,3,3,1,1,3,3,2,2,3,3,3,0]
                levels[0]=slit if face=='west' else slit[::-1]
                masks[k]=levels
    assert len(masks)==3
    for j,name in enumerate(JET_NAMES):
        uv[name]=alloc(4,4)
        masks[name]=np.full((4,4),j+1,np.uint8)
    return cold,trim,uv,masks

def register(el):
    # Register exact sRGB pigments as extra material recipes for this build.
    # The common audit checks them against the existing iron and ember limits.
    steel=ink.RECIPES[IRON]
    hot=ink.RECIPES[v3.EMBER]
    for name,r in (('slot_',steel),('shot_',hot)):
        chips=r.colors+' '+' '.join(ELEMENTS[el])
        ink.RECIPES[name+el]=ink.Recipe(chips,r.roughness,r.metallic,100,r.extra_steps+(1,3,5,6))
        ink.EMISSIVES.add(name+el)
    if el in TRIM:
        old=ink.RECIPES[GOLD]
        ink.RECIPES['inset_'+el]=ink.Recipe(TRIM[el],old.roughness,old.metallic,old.limit)

def banks(el,source,trim,masks):
    register(el)
    cold=dict(source)
    if el in TRIM:
        metal=ink.RECIPES['inset_'+el].palette
        chips=ink.RECIPES[GOLD].palette
        for key in trim:
            src=source[key]
            tint=src.maps['albedo'].copy()
            indices=(tint[:,:,None,:3]==chips).all(-1).argmax(2)
            tint[:,:,:3]=metal[indices]
            cold[key]=ink.Tile('inset_'+el,dict(src.maps,albedo=tint),src.inlay)
    active=dict(cold)
    pigments=np.uint8([(0,0,0)]+[colour(c) for c in ELEMENTS[el]])
    for key,levels in masks.items():
        fx=key in JET_NAMES
        if fx:
            src=ink.channels(v3.EMBER,np.full((4,4),2,np.uint8),np.full((4,4),128,np.uint8))
        else:
            src=cold[key]
        pigment=src.maps['albedo'].copy()
        on=levels>0
        rgb=pigments[levels]
        pigment[on,:3]=rgb[on]
        maps=dict(src.maps,albedo=pigment,emissive=rgb)
        active[key]=ink.Tile(('shot_' if fx else 'slot_')+el,maps,src.inlay)
    return cold,active

def pad(a):
    return np.pad(a,[(2,2),(2,2)]+[(0,0)]*(a.ndim-2),'edge')

def region(uv):
    x,y,X,Y=uv
    return np.s_[y-2:Y+2,x-2:X+2]

def persist(folder,name,channel,a):
    tmp=folder/('.'+name+'.png')
    ink.save_channel(tmp,channel,a)
    tmp.replace(folder/(name+'.png'))
    return np.array(Image.open(folder/(name+'.png')))

def material(folder,bank,uv,prefix):
    blanks=dict(albedo=[18,19,25,255],normal=[128,128,255],height=128,
                metallic=0,roughness=148,emissive=[0,0,0])
    atlas={k:np.full((N,N)+np.shape(col),col,np.uint8) for k,col in blanks.items()}
    for k,t in bank.items():
        area=region(uv[k])
        for ch,p in t.maps.items():atlas[ch][area]=pad(p)
    atlas['mer']=np.dstack([atlas['metallic'],atlas['emissive'].max(2),atlas['roughness']])
    maps={k:persist(folder,prefix+k,k,p) for k,p in atlas.items()}
    assert np.array_equal(maps['mer'],np.dstack([maps['metallic'],maps['emissive'].max(2),maps['roughness']]))
    report=ink.audit_deai_textures(bank,uvs={k:uv[k] for k in bank},atlas=maps)
    if prefix:assert not maps['emissive'].any()
    return maps,report

def light_maps(folder,el,lit,uv,masks,report):
    zones=np.zeros((N,N),np.uint8)
    for k,levels in masks.items():
        slot=2+JET_NAMES.index(k) if k in JET_NAMES else 1
        zones[region(uv[k])]=np.where(pad(levels)>0,slot,0)
    rail=next(k for k in masks if k not in JET_NAMES and k[1]=='up')
    cheek=[k for k in masks if k not in JET_NAMES and k!=rail]
    assert (masks[rail]>0).sum(1).max()==1
    assert all((masks[k]>0).sum(0).max()==1 for k in cheek)
    forbidden=(zones==0)
    leaks=int(np.count_nonzero(lit['emissive'][forbidden]))
    assert leaks==0
    allowed=set(map(colour,ELEMENTS[el]))
    sampled=set(map(tuple,lit['emissive'][~forbidden]))
    assert sampled==allowed
    frames=[]
    for rail_gain,jet_gain in zip([1,.98,.94,.89,.87,.90,.95,.99],[1,.93,.82,.91,1,.89,.81,.94]):
        gain=np.where(zones==1,rail_gain,jet_gain)
        frame=np.rint(lit['emissive']*gain[:,:,None]).astype(np.uint8)
        assert not frame[forbidden].any()
        frames.append(frame)
    strip=persist(folder,'emissive_anim','emissive',np.vstack(frames))
    assert ink.pixel_defects(strip,'emissive')==(0,0)
    persist(folder,'emission_zones','zones',zones*40)
    report.update(rail_uv=uv[rail],rail_max_width=1,rail_texels=int(np.count_nonzero(masks[rail])),
                  cheek_uv=[uv[k] for k in cheek],cheek_width=1,cheek_texels_per_side=int(np.count_nonzero(masks[cheek[0]])),
                  fx_uv={k:uv[k] for k in JET_NAMES},unauthorized_emission_pixels=leaks,
                  element_stops=['#'+x for x in ELEMENTS[el]],flipbook=dict(frames=8,fps=10,leaks=0,orphans=0,checkers=0))
    return zones

def embed(doc,folder,el):
    # Keep the V3 sampler UUIDs so the light driver can service any one open tab.
    data=dict(doc,textures=deepcopy(doc['textures']),name=model_path(el).stem,
              model_identifier='bethorned_agony_'+el)
    for entry in data['textures']:
        p=folder/entry['name']
        entry['source']='data:image/png;base64,'+base64.b64encode(p.read_bytes()).decode('ascii')
    path=model_path(el)
    path.parent.mkdir(exist_ok=True)
    put(path,json.dumps(data,ensure_ascii=False,separators=(',',':')).encode())

def ordered(items):
    for it in items:
        if isinstance(it,str):yield it
        else:yield from ordered(it['children'])

def measure(scene):
    old=bb.BBScene(V3)
    assert len(scene.elements)==len(scene.bb['elements'])==427
    orig=v3.faces_by_group(old.bb)
    gr=v3.faces_by_group(scene.bb)
    for k,src in old.elements.items():
        dest=scene.elements[k]
        if not small_end(src) and src['name'] not in ('beak','fang'):
            assert dest==src,k
        assert dest['faces']==src['faces']
        if src['name'] not in ('beak','fang'):assert orig[k]==gr[k]
    for k,g in old.groups.items():
        if g['name'] not in [FLASH,*['jet_'+p for p in JET_NAMES]]:assert scene.groups[k]==g
    for prior,clip in zip(old.bb['animations'],scene.bb['animations']):
        assert all(clip[k]==a for k,a in prior.items() if k!='animators')
        assert {k:t for k,t in clip['animators'].items() if k!=uid(SLEEVE)}==prior['animators']
    order=list(ordered(scene.bb['outliner']))
    assert sorted(order)==sorted(scene.elements)
    def points(clip,f):
        p=scene.collect_quads(clip,seconds(f))[1].reshape(-1,8,3)
        assert len(p)==len(order)
        return dict(zip(order,p))
    stops={clip:[points(clip,0),points(clip,n)] for clip,n in v3.DURATION.items()}
    pairs=[(CARRY,CARRY),(CARRY,DEPLOY),(DEPLOY,AIM),(AIM,AIM),(AIM,FIRE),
           (FIRE,AIM),(FIRE,v3.RELOAD),(v3.RELOAD,AIM),(AIM,v3.RELOAD)]
    joins={}
    for a,b in pairs:
        p,q=stops[a][1],stops[b][0]
        joins[a+' -> '+b]=float(np.linalg.norm(np.vstack([p[k]-q[k] for k in order]),axis=1).max())
        for g,ch in [(FLASH,'scale'),(LIGHT,'position')]:
            assert np.array_equal(control(scene,a,v3.DURATION[a],g,ch),control(scene,b,0,g,ch))
    assert max(joins.values())==0.
    dimensions={}
    deltas={}
    for clip in (CARRY,AIM):
        p=np.vstack(list(stops[clip][0].values()))
        q=old.collect_quads(clip,0)[1]
        dimensions[clip]=np.ptp(p,axis=0).round(6).tolist()
        deltas[clip]=float(p[:,2].max()-q[:,2].max())
        assert np.allclose(np.ptp(p,axis=0)[:2],np.ptp(q,axis=0)[:2],atol=1e-7,rtol=0)
        assert abs(deltas[clip]-(STROKE if clip==AIM else 0))<1.e-7
    groups={g['name']:v(g['origin']) for g in scene.groups.values()}
    arms=[]
    for side in LIMBS:
        g=side+'_bowstring'
        cord=next(i for i in order if gr[i]==g+'_pitch')
        hook=next(i for i in order if gr[i]==side+'_return' and scene.elements[i]['name']=='string_shoe')
        arms.append((g,cord,hook))
    worst=0.
    seat=10.
    jets=[]
    for clip,n in v3.DURATION.items():
        for f in range(n+1):
            p=points(clip,f)
            R=rot(*control(scene,clip,f,ROOTB,'rotation'))
            A=control(scene,clip,f,ROOTB)+groups[ROOTB]-R@groups[ROOTB]
            for g,cord,hook in arms:
                a,b=p[cord][:4].mean(0),p[cord][4:].mean(0)
                d=ggx.unit(b-a)
                sled=groups[g]+control(scene,clip,f,'string_track')+control(scene,clip,f,g)
                for anchor in [p[hook].mean(0),A+R@sled]:
                    # Measure distance to the finite wire, with overrun beyond the socket centre.
                    length=np.dot(anchor-a,d)
                    seat=min(seat,length,np.linalg.norm(b-a)-length)
                    worst=max(worst,float(np.linalg.norm(anchor-a-length*d)))
            power=control(scene,clip,f,LIGHT)[0]
            if clip==CARRY:assert power==0
            if clip==AIM:assert 0<power<.6
            size=control(scene,clip,f,FLASH,'scale')
            if clip==FIRE and any(f in (j,j+1) for j in v3.SHOTS):
                jets.append(f)
                assert size.min()>0 and power>=.75
                start=groups[FLASH]+control(scene,clip,f,'barrel_recoil')+control(scene,clip,f,SLEEVE)
                tip=max(((p[k]-A)@R)[:,2].max() for k in order if scene.elements[k]['name']=='fang')
                assert 0<tip-start[2]<1
            else:assert not size.any()
    assert worst<=1.e-6 and seat>0
    print('Muzzle travel',deltas,'worst join',max(joins.values()),'wire error',worst,flush=True)
    return dict(cubes=len(scene.elements),meshes=0,bones=len(scene.groups),fps=FPS,
                unchanged_old_cubes=sum(scene.elements[i]==e for i,e in old.elements.items()),
                original_keys_unchanged=True,minimum_cube_bb=round(min(float(np.min(v(c['to'])-c['from']))
                    for c in scene.elements.values()),6),dimensions_bb=dimensions,muzzle_extension_bb=deltas,
                clip_end_frames=v3.DURATION,sample_count=sum(d+1 for d in v3.DURATION.values()),
                firing_frames=jets,nonfiring_flash_frames=0,sheathed_light=0,joins_bb=joins,
                wire_error_bb=worst,min_buried_wire_bb=float(seat))

def export():
    doc=json.loads(V3.read_text())
    recut(doc)
    base=physical(read_original(doc))
    source,trim,uv,masks=islands(doc,base)
    reports={}
    reference=None
    for el in ELEMENTS:
        print('Auditing',el,flush=True)
        folder=TEX/'Variants'/el
        folder.mkdir(exist_ok=True,parents=True)
        cold,bank=banks(el,source,trim,masks)
        off,off_report=material(folder,cold,uv,'dormant_')
        lit,report=material(folder,bank,uv,'')
        zones=light_maps(folder,el,lit,uv,masks,report)
        allowed=zones>0
        if reference is None:
            reference=lit
            first_zones=zones
            for path in folder.glob('*.png'):
                put(TEX/path.name,path.read_bytes())
        assert np.array_equal(zones,first_zones)
        trim_allowed=allowed.copy()
        for k in trim:trim_allowed[region(uv[k])]=True
        assert np.array_equal(lit['albedo'][~trim_allowed],reference['albedo'][~trim_allowed])
        assert np.array_equal(lit['albedo'][~allowed],off['albedo'][~allowed])
        for name in ['height','normal','metallic','roughness']:
            assert np.array_equal(lit[name],reference[name])
        for k in cold:
            if k not in masks:assert not bank[k].maps['emissive'].any()
        report['dormant']=off_report
        report['identical_chassis']=True
        reports[el]=report
        embed(doc,folder,el)
        saved=bb.BBScene(model_path(el))
        for key in ['outliner','groups','elements','animations']:assert saved.bb[key]==doc[key]
        for tx in saved.bb['textures']:
            assert base64.b64decode(tx['source'].split(',')[1])==(folder/tx['name']).read_bytes()
        if el==PRIMARY:
            measurements=measure(saved)
    metrics=dict(reports[PRIMARY],primary=PRIMARY,variants=reports,cube_faces=len(source),
                 effect_swatches=4,ppu=4,padding=2,**measurements)
    put(REPORT,(json.dumps(metrics,indent=2)+'\n').encode())


# --- Gallery lighting. Sample the embedded light masks from each individual model.
# Suppress the sample diorama's fixed orange lamp. The flash casts only its own hue.
BRASS='#ddb76f'
IVORY='#f6f1e6'
BLUEBLACK='#171f2e'
HANFONT='/System/Library/Fonts/Supplemental/Songti.ttc'
SANS='/System/Library/Fonts/Supplemental/DIN Alternate Bold.ttf'
BOOK='/System/Library/Fonts/Supplemental/Baskerville.ttc'

def text(im,pos,words,size,colour=IVORY,font=SANS,anchor='lm'):
    face=ImageFont.truetype(font,size)
    ImageDraw.Draw(im).text(pos,words,font=face,fill=colour,anchor=anchor)

def background(w,h,focus=(.52,.46),spread=(.57,.54)):
    im=Image.new('RGB',(w,h))
    for row in range(0,h,160):
        y,x=np.ogrid[row:min(h,row+160),:w]
        a,b=x/w,y/h
        light=np.exp(-1.43*(((a-focus[0])/spread[0])**2+((b-focus[1])/spread[1])**2))
        top=np.exp(-6*(a-.45)**2-16*(b-.2)**2)
        rgb=np.array([12,17,26])+light[:,:,None]*[107,119,126]+top[:,:,None]*[10,10,11]
        im.paste(Image.fromarray(rgb.round().astype('uint8')),(0,row))
    return im

class Studio(v3.Studio):
    def __init__(self,el=PRIMARY):
        self.el=el
        self.s=bb.BBScene(model_path(el))
        self.stats=json.loads(REPORT.read_text())['variants'][el]
        self.tex={t['name'][:-4]:p['arr'] for t,p in zip(self.s.bb['textures'],self.s.textures)}
        self.pulse=self.tex['emissive_anim'][:,:,:3].reshape(8,N,N,3)
        self.index=self.tex['emission_zones'][:,:,0]//40
        self.cold=dict(albedo=self.tex['dormant_albedo'],normal=self.tex['dormant_normal'][:,:,:3],
                       roughness=self.tex['dormant_mer'][:,:,2],metallic=self.tex['dormant_mer'][:,:,0])

    def setup(self,clip,f):
        q,mats,lamp=super().setup(clip,f)
        gain=control(self.s,clip,f,LIGHT)[0]**.64
        curve=self.pulse[int(f*10/FPS)%8]
        both=self.index==1
        mats['emissive'][both]=np.rint(gain*curve[both])
        return q,mats,lamp

    def photo(self,w,h,eye,clip=AIM,f=0,roll=0,distance=None,center=None,span=None,
              margin=1.075,aa=1.1,exposure=1.13):
        q,mats,lamp=self.setup(clip,f)
        W,H=round(w*aa),round(h*aa)
        basis=rot(0,0,roll)@np.stack(bb.build_camera_basis(v(eye)))
        q=[(p@basis.T,u,k) for p,u,k in q]
        if distance:
            mask,hits,cam,scale=v3.perspective(q,W,H,distance,basis@v(center) if center is not None else None,span,margin)
        else:
            M,o=ggx.camera(Z,q,W,H,margin)
            if center is not None:
                M=np.diag([W/span,-W/span,1.])
                o=[W/2,H/2,0]-M@basis@v(center)
            def inside(quad):
                xy=(quad[0]@M+o)[:,:2]
                return (xy.max(0)>0).all() and (xy.min(0)<[W,H]).all()
            mask,hits=ggx.raster([p for p in q if inside(p)],(M,o),W,H)
            scale=M[0,0]
        coverage=v3.contact(mask,hits,scale)
        out=np.zeros((H,W,4),np.uint8)
        bloom=np.zeros((H,W,3),np.uint8)
        y,x=np.nonzero(mask)
        flash=control(self.s,clip,f,FLASH,'scale')[2]
        for i in range(0,len(hits),400000):
            sl=slice(i,i+400000)
            data=hits[sl]
            view=ggx.unit(cam-data[:,:3]) if distance else Z
            color,em=ggx.shade(q,data,view,mats,v([1e6,1e6,1e6]))
            u,t=data[:,3:5].astype(int).T
            local=mats['normal'][t,u].astype(float)/127.5-1
            n=ggx.unit(np.einsum('ni,nij->nj',local,data[:,5:].reshape(-1,3,3)))
            metal=mats['metallic'][t,u,None]/255.
            # Narrow reflection along the flutes. Keep the unlit iron dark.
            rim=(1-ggx.dot(n,view))**3*(.24+.76*np.maximum(0,n[:,1:2]))
            color+=rim*(.22+.78*metal)*[.079,.107,.148]
            if flash:
                ray=basis@lamp-data[:,:3]
                gain=ggx.dot(n,ggx.unit(ray))*flash/(1+(ray*ray).sum(1,keepdims=True)/10)
                hue=v(colour(ELEMENTS[self.el][1]))/255
                color+=gain*(hue**1.9)*.265
            color*=exposure*coverage[sl,None]
            peak=color.max(1,keepdims=True)
            bright=np.maximum(0,peak-.137)
            color*=np.where(metal>.55,(peak-bright+.123*bright/(bright+.123))/np.maximum(1.e-8,peak),1)
            excess=np.maximum(0,color-.47)
            curve=np.minimum(color,.47)+.53*excess/(excess+.53)
            rgb=np.where(curve<.0031308,curve*12.92,1.055*curve**(1/2.4)-.055)
            # Incandescent cuts stay legible even inside a dark iron recess.
            slit=self.index[t,u]==1
            rgb[slit]=np.maximum(rgb[slit],mats['emissive'][t[slit],u[slit]]/255.)
            # Do not let a white reflection wash the hue out of the four
            # incandescent stops. Read their actual sRGB from the flipbook.
            jet=self.index[t,u]>1
            rgb[jet]=mats['emissive'][t[jet],u[jet]]/255.
            out[y[sl],x[sl],:3]=np.rint(255*rgb).clip(0,255).astype('uint8')
            out[y[sl],x[sl],3]=255
            bloom[y[sl],x[sl]]=np.rint(255*em).clip(0,255).astype('uint8')
        size=(w,h)
        return (Image.fromarray(out).resize(size,Image.Resampling.LANCZOS),
                Image.fromarray(bloom).resize(size,Image.Resampling.LANCZOS),scale/aa)

    def shot(self,w,h,eye,bg=v3.PAPER,hero=False,**kw):
        im=background(w,h,spread=(.66,.65)) if hero else Image.new('RGB',(w,h),bg)
        lay(im,self.photo(w,h,eye,**kw),shade=w*.008 if hero else 0)
        return im

def lay(im,pic,at=(0,0),shade=0):
    image,glow,scale=pic
    a=image.getchannel('A')
    x,y=at
    if shade:
        cast=a.filter(ImageFilter.GaussianBlur(shade)).point(lambda t:round(t*.43))
        left,top=x+int(.35*shade),y+int(.9*shade)
        im.paste((4,10,18),(left,top,left+cast.width,top+cast.height),cast)
    im.paste(image,at,a)
    if glow.getbbox():
        lit=im.crop((x,y,x+glow.width,y+glow.height))
        for sigma,strength in ((.115,.3),(.39,.31)):
            aura=glow.filter(ImageFilter.GaussianBlur(max(1,scale*sigma)))
            lit=ImageChops.add(lit,aura.point(lambda t:round(t*strength)))
        im.paste(lit,at)

def graduations(im,hub,r):
    d=ImageDraw.Draw(im,'RGBA')
    x,y=hub
    for a,b in [(12,58),(69,99),(106,148),(162,183),(232,263),(272,300),(309,341)]:
        for radius in (r,r*1.028):
            d.arc((x-radius,y-radius,x+radius,y+radius),a,b,(230,195,132,45),width=max(1,round(r/600)))
        for t in range(a+1,b,3):
            dx,dy=math.cos(math.radians(t)),math.sin(math.radians(t))
            length=r*(1.036 if (t-a)%15==1 else 1.016)
            d.line((x+r*dx,y+r*dy,x+length*dx,y+length*dy),(230,195,132,58),width=max(1,round(r/560)))

def hero(s,w=3600):
    h=w*3//4
    im=background(w,h,focus=(.515,.485),spread=(.626,.59))
    graduations(im,(.539*w,.51*h),w*.307)
    pic=s.photo(w,h,(-.59,.485,1),FIRE,9,distance=110,roll=11,margin=1.101,
                aa=1.19,exposure=1.22)
    # Soft pool behind the low tips, where the edge of the vignette is darkest.
    pool=pic[0].getchannel('A').filter(ImageFilter.GaussianBlur(.038*w))
    im.paste((148,161,175),(0,0,w,h),pool.point(lambda a:min(86,a//2)))
    lay(im,pic,shade=w*.009)
    r=w/3600
    def mark(x,y,title,point,color=IVORY,font=SANS,anchor='lm'):
        text(im,(x*r,y*r),title,round(point*r),color,font,anchor)
    def rule(x,X,y):
        ImageDraw.Draw(im).line((r*x,r*y,r*X,r*y),fill=BRASS,width=max(1,round(3*r)))
    mark(152,161,'18     /     GOGMAZIOS',60,BRASS)
    rule(151,811,235)
    mark(143,374,'Bethorned',181,IVORY,BOOK)
    mark(143,563,'Agony',181,IVORY,BOOK)
    mark(153,738,'巨 戟 龙 轻 弩',63,BRASS,HANFONT)
    rule(2784,3442,2300)
    mark(3442,2400,'LIGHT BOWGUN',62,IVORY,SANS,'rm')
    mark(3442,2500,'Fire / Blast     •     Rapid fire',53,BRASS,BOOK,'rm')
    return im

def nameplate(im,w,h,title):
    d=ImageDraw.Draw(im)
    d.rectangle((0,0,w,h-1),fill=BLUEBLACK)
    for r in (58,40,15):
        cx,cy=98,h//2
        points=[(cx,cy-r),(cx+r*.73,cy),(cx,cy+r),(cx-r*.73,cy)]
        d.line(points+[points[0]],fill=BRASS,width=3)
    text(im,(192,h/2),'Bethorned Agony',86,IVORY,BOOK)
    text(im,(923,h/2+3),'巨 戟 龙 轻 弩',45,BRASS,HANFONT)
    text(im,(w-66,h/2),title,40,IVORY,SANS,'rm')

def element_sheet():
    # Each column shows the exact same F09 exposure and a second, physically
    # framed camera looking into the shallow rail slot at that moment.
    width,height=1096,2056
    im=Image.new('RGB',(width*5,height),BLUEBLACK)
    nameplate(im,im.width,174,'18     /     GOGMA ARTIAN     /     LIGHT BOWGUN     /     ELEMENTS')
    for i,el in enumerate(ELEMENTS):
        s=Studio(el)
        panel=background(width,height-174,focus=(.52,.325),spread=(.57,.383))
        d=ImageDraw.Draw(panel)
        stops=['#'+c for c in ELEMENTS[el]]
        d.line((57,32,width-57,32),fill='#647081',width=2)
        text(panel,(58,126),f'0{i+1}',51,stops[2])
        text(panel,(width//2,127),LABELS[i],87,IVORY,BOOK,'mm')
        text(panel,(width-60,126),HAN[i],46,stops[3],HANFONT,'rm')
        wide=s.photo(width,936,(-.634,.52,1),FIRE,9,roll=11,distance=107,
                     margin=1.09,aa=1.45,exposure=1.23)
        lay(panel,wide,(0,171),shade=14)
        # Identical crop and exposure for the narrow vent + rail detail.
        close=s.photo(width,491,(-.95,.67,.065),FIRE,9,center=(0,.2,-4.3),
                      span=19.8,distance=78,roll=0,aa=1.4,exposure=1.17)
        detail=background(width,491,spread=(.87,1.07))
        lay(detail,close,shade=10)
        panel.paste(detail,(0,1120))
        for y in (1119,1611):d.line((0,y,width,y),fill='#647081',width=2)
        for j,c in enumerate(stops):
            x=width//2-263+132*j
            d.polygon([(x,1720),(x+18,1676),(x+130,1676),(x+112,1720)],fill=c)
        text(panel,(width//2,1793),el,39,'#c8ced7',SANS,'mm')
        if i:d.line((0,0,0,height),fill='#606d80',width=3)
        im.paste(panel,(width*i,174))
        print('Element study',el,flush=True)
    save_image(PRE/'element_variants_sheet.png',im)


def gallery(s):
    width,height=4376,4500
    im=Image.new('RGB',(width,height),v3.PAPER)
    d=ImageDraw.Draw(im)
    nameplate(im,width,193,'18     /     LIGHT BOWGUN      /      FIRE / BLAST      /      STUDIO VIEWS')
    upper,middle,bottom=193,2044,3366
    split=width//2
    d.rectangle((0,middle,width,bottom),fill=v3.LIMESTONE)
    def pane(bounds,index,title,eye,tag='',**options):
        x,y,r,b=bounds
        v3.caption(im,x,y,index,title,tag,r-x)
        shot=s.shot(r-x,b-y-114,eye,aa=1.22,bg=v3.LIMESTONE if y==middle else v3.PAPER,**options)
        im.paste(shot,(x,y+114))
        print('Studio view',index,flush=True)
    pane((0,upper,2372,middle),1,'DEPLOYED    /    FRONT THREE-QUARTER',(-.565,.483,1),
         '56.45 BB SPAN',distance=114,roll=6.5)
    pane((2372,upper,width,middle),2,'DEPLOYED    /    SIDE PROFILE',(-1,0,0),
         '+3.50 BB MUZZLE TRAVEL',margin=1.065)
    pane((0,middle,split,bottom),3,'AIMING    /    DOWN THE SIGHTS',(0,.082,-1),
         '1 TEXEL    /    RAIL',distance=33.6,center=(0,3.74,10),span=75.4)
    pane((split,middle,width,bottom),4,'SHEATHED    /    RETRACTED MUZZLE',(1.13,1.14,-.65),
         '21.74 BB WIDE',clip=CARRY,roll=7)
    pane((0,bottom,split,height),5,'TELESCOPING FLUTES, HINGE & ENGRAVED RETURN',(-.322,.184,1),
         center=(-9.23,.18,10.6),span=44,distance=101,roll=1.5,exposure=1.19)
    pane((split,bottom,width,height),6,'VENT SLOTS, CHARRED LEATHER, DRUM & FOLDING STOCK',(-.97,-.11,-.21),
         center=(0,-2.53,-12.21),span=33.7,distance=67,exposure=1.14)
    for y in [middle,bottom]:d.line((0,y,width,y),fill=v3.RULE,width=3)
    for x,a,b in [(2372,upper,middle),(split,middle,height)]:d.line((x,a,x,b),fill=v3.RULE,width=2)
    save_image(PRE/'showcase_sheet.png',im)

def motion(s):
    w,h,head=1280,1148,193
    im=Image.new('RGB',(w*3,h*2+head),v3.PAPER)
    nameplate(im,w*3,head,'18     /     LIGHT BOWGUN      /      FIRE / BLAST      /      24 FPS')
    d=ImageDraw.Draw(im)
    spec=[
        ('FOLDED CARRY',CARRY,0,(.99,1.13,-.88),dict(roll=-5)),
        ('STOCK LOCK',DEPLOY,11,(.99,1.13,-.88),dict(roll=-5)),
        ('LIMBS UNFURL',DEPLOY,19,(.75,1.45,-.91),dict(roll=-4)),
        ('MUZZLE EXTENDED',AIM,0,(-.56,.47,1),dict(roll=6,distance=103)),
        ('RAPID FIRE',FIRE,9,(-.95,.865,.30),dict(roll=-15,hero=True)),
        ('DRUM RETURN',v3.RELOAD,17,(-.91,-.04,-.27),dict(center=(0,-3.1,-10),span=38,distance=79))]
    for j,(title,clip,f,eye,params) in enumerate(spec):
        x,y=w*(j%3),h*(j//3)+head
        dark=clip==FIRE
        if dark:d.rectangle((x,y,x+w,y+h),fill=BLUEBLACK)
        v3.caption(im,x,y,j+1,title,f'F{f:02d}',w,dark)
        shot=s.shot(w,h-116,eye,clip=clip,f=f,aa=1.28,bg=v3.PAPER,**params)
        im.paste(shot,(x,y+116))
        print('Motion frame',j+1,flush=True)
    for x in (w,2*w):d.line((x,head,x,im.height),fill=v3.RULE,width=2)
    d.line((0,h+head,w*3,h+head),fill=v3.RULE,width=3)
    save_image(PRE/'morph_strip.png',im)

def channels(s):
    # The main panels are raw sampled maps. Each inset magnifies the seven
    # actual chased panels, except for the separate emission comparison.
    w,h,head=1216,1190,187
    im=Image.new('RGB',(3*w,head+2*h),v3.BLACK)
    nameplate(im,w*3,head,'18     /     FIRE / BLAST     /     768 × 768     /     4 PX PER BB')
    d=ImageDraw.Draw(im)
    q,_=s.s.collect_quads(AIM)
    basis=rot(0,0,6)@np.stack(bb.build_camera_basis(v([-.52,.43,1.])))
    q=[(p@basis.T,uv,t) for p,uv,t in q]
    mask,hits=ggx.raster(q,ggx.camera(Z,q,w,816,1.04),w,816)
    u,t=hits[:,3:5].astype(int).T
    groups=faces_by_group(s.s.bb)
    faces=[e['faces']['east']['uv'] for e in s.s.elements.values()
           if e['name'].startswith('arc_') and groups[e['uuid']].startswith('port_')]
    settings=[('ALBEDO','sRGB'),('NORMAL','TANGENT  +Y'),('HEIGHT','RAW    /    DETAIL ×8'),
              ('ROUGHNESS','LINEAR'),('METALLIC','LINEAR'),('EMISSIVE','PEAK RGB')]
    for i,(title,tag) in enumerate(settings):
        x,y=(i%3)*w,head+(i//3)*h
        v3.caption(im,x,y,i+1,title,tag,w,True)
        k=title.lower()
        raw=s.tex[k][:,:,:3]
        plate=np.full((816,w,3),[85,93,102] if not i else [45,51,62],np.uint8)
        plate[mask]=raw[t,u]
        im.paste(Image.fromarray(plate),(x,y+100))
        if k!='emissive':
            text(im,(x+48,y+954),'PORT LIMB    /    ENGRAVED FACES',27,BRASS)
            xx=x+49
            for a,b,A,B in faces:
                arr=raw[b:B,a:A][:,::-1]
                if k=='height':arr=np.clip(128+(arr.astype(int)-128)*8,0,255).astype('uint8')
                chip=Image.fromarray(arr).resize((arr.shape[1]*8,arr.shape[0]*8),Image.Resampling.NEAREST)
                im.paste(chip,(xx,y+1061-chip.height//2))
                xx+=chip.width+7
        else:
            for dx,title in [(48,'RAIL    /    8 FRAMES AT 10 FPS'),(680,'CHEEK'),(884,'JET    /    FIRE ONLY')]:
                text(im,(x+dx,y+954),title,27,BRASS)
            for z,frame in enumerate(s.pulse):
                dy=y+981+z*21
                for dx,ww,rect in [(48,587,s.stats['rail_uv']),(680,156,s.stats['cheek_uv'][0])]:
                    a,b,A,B=rect
                    cut=frame[b:B,a:A]
                    if dx==48:cut=cut.transpose(1,0,2)
                    im.paste(Image.fromarray(cut).resize((ww,17),Image.Resampling.NEAREST),(x+dx,dy))
                for j,name in enumerate(JET_NAMES):
                    xx,yy,_,_=s.stats['fx_uv'][name]
                    dx=x+884+71*j
                    d.rectangle((dx,dy,dx+64,dy+16),fill=tuple(frame[yy,xx]))
        if i%3:d.line((x,y,x,y+h),fill=v3.SLATE,width=2)
    d.line((0,head+h,w*3,head+h),fill=v3.SLATE,width=2)
    save_image(PRE/'pbr_channels_sheet.png',im)

if __name__=='__main__':
    if not set(sys.argv[1:]) & {'--preview','--elements'}:export()
    if '--export' not in sys.argv:
        if '--elements' not in sys.argv:
            primary=Studio()
            save_image(PRE/'pbr_hero.png',hero(primary))
            gallery(primary)
            motion(primary)
            channels(primary)
        element_sheet()
