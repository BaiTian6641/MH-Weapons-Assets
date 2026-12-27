#!/usr/bin/env python3
"""Aether Pike V3. Finish the approved W1 project, audit the saved files and plate the proofs.

Python 3.9+, NumPy and Pillow. Run with no arguments for the full build, or
use --export / --preview to run just one stage. No editor or Blender required.
"""
import argparse
import base64
import copy
import hashlib
import io
import json
import math
import shutil
import sys
import uuid
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / '_inputs'))
import deai_mc_tex as ink
import preview_bbmodel_fast as fast
import preview_pbr as pbr

STEM = 'Gogmazios_Lance'
MODEL = ROOT / 'Model' / (STEM+'.bbmodel')
BLOCKOUT = MODEL.with_name(STEM+'_W1.bbmodel')
TEX, PREVIEW = ROOT/'Textures', ROOT/'Preview'
FPS, N, PAD, PPU = 24, 704, 2, 4
MAPS = (*ink.CHANNELS, 'mer', 'emissive_anim')
PULSE = (1., 1.035, 1.067, 1.045, .994, .938, .907, .942)
PRIMARY = 'fire_blast'
# Four cuts in each ramp: the constant fuller, then ember, body and hot edge.
RAMPS = {
    'fire_blast':    '792d14 c3440e ec6516 ee9a42',
    'dragon_violet': '592980 8c31be ba52e2 df9aed',
    'thunder_gold':  '7a6119 c89917 eac626 ece38a',
    'ice_cyan':      '185a70 1895b8 26cee1 96e9ed',
    'poison_green':  '296321 51a32b 88d538 bcea76',
}
IRON, INDIGO, STEEL, GOLD, LEATHER = (
    'oiled_iron', 'abyss_indigo', 'cold_dark_steel', 'tarnished_gold', 'charred_leather')
ink.RECIPES[STEEL] = ink.Recipe('141821 202531 2d3544 404c60 58667a 718196 92a0b3',
                                (77, 124), (184, 225), 55)
for element, colours in RAMPS.items():
    # Mixed faces have three unlit iron pigments and four element pigments.
    ink.RECIPES[element] = ink.Recipe('121319 1a1d26 242936 '+colours,
                                      (95,145), (160,210), 100)
    ink.EMISSIVES.add(element)


def uid(label):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'armory/22/aether-pike/v3/'+label))


def variant(element):
    return ROOT/'Variants'/f'{STEM}_{element}.bbmodel'


def directory(element):
    return TEX/'Variants'/element


def vec(a):
    return np.round(a, 7).tolist()


def rz(degrees):
    return fast.matrix_zyx(0, 0, degrees)


def euler(r):
    return vec(np.degrees([math.atan2(r[2,1], r[2,2]), math.asin(np.clip(-r[2,0], -1., 1.)),
                           math.atan2(r[1,0], r[0,0])]))


def owners(doc):
    names = {g['uuid']: g['name'] for g in doc['groups']}
    def walk(nodes, parent=None):
        for item in nodes:
            if isinstance(item, str):
                yield item, parent
            else:
                yield from walk(item['children'], names[item['uuid']])
    return dict(walk(doc['outliner']))


def dies(doc, groups):
    """Seat a hammered blank and engraved table inside each crossed octagonal rim.

    Reuse the two W1 orange marker blocks. The raised lip projects beyond the
    engraved cuts, with no separate rune geometry above the seal.
    """
    parts = {(groups[c['uuid']], c['name']): c for c in doc['elements']}
    for (g, name), rim in parts.items():
        if not name.endswith('_die_0'):
            continue
        r = (rim['to'][0]-rim['from'][0])/2
        frame = fast.matrix_zyx(*rim['rotation'])
        for tag, z, roll, span in [('spark', .113, 45, 1.465), ('brand', .122, 0, 1.48)]:
            c = parts[g, name[:-5]+tag]
            p = rim['origin'] + frame @ [0, 0, z]
            half = np.array([span*r, span*r, .32])/2
            c.update(origin=vec(p), to=vec(p+half), rotation=euler(frame @ rz(roll)))
            c['from'] = vec(p-half)
            c['name'] = name[:-5]+('engraving' if tag=='brand' else 'bezel')


# Pigment and relief are painted in face-local texels. Marks on the shell run
# out from under the preceding lip. The long outer ridge is kept quiet.
def stroke(b, points, thickness, tone, level):
    mask = Image.new('1', (b.w, b.h))
    ImageDraw.Draw(mask).line(points, 1, width=thickness)
    b.dab(np.asarray(mask), tone, level)


def finish(b, mat):
    c, h = b.tone, b.height
    ink.cluster(c,h)
    if mat not in ink.EMISSIVES:
        # Reserve the plane surrounding the main accent. A narrow bevel may
        # use only a handful of texels, even when the entire blade is long.
        tones = ink.RECIPES[mat].steps
        mode = np.bincount(tones[c].ravel()).argmax()
        if (abs(tones[c]-mode)<=1).mean() < .55:
            c[:] = np.clip(tones[c], max(0,mode-1), min(6,mode+1))
        if mat == LEATHER and c.max() < 2:
            c[:] = 2
    t = b.finish(mat)
    if mat in ink.EMISSIVES:
        t.maps['emissive'][c<3] = 0
    return t


def scute(b, name):
    row = int(name[4])-1
    w,h = b.w,b.h
    x,y = b.x,b.y
    # Off-centre, split grain following the convex leading edge of each scale.
    lanes = [
        [(0, .61), (.33,.47), (.65,.42), (1,.28)],
        [(0, .46), (.28,.55), (.54,.51), (1,.33)],
        [(0, .53), (.31,.47), (.72,.35), (1,.31)],
        [(0, .68), (.17,.61), (.51,.46), (1,.43)],
        [(0, .56), (.42,.53), (.77,.35), (1,.29)],
    ]
    a,v = zip(*lanes[row])
    axis = np.interp(b.v,a,v) - (.06 if '_R_' in name else 0)
    dist = b.u-axis
    b.dab(np.ones_like(x,bool), 3, 128)
    b.dab(abs(dist) < .18, 4, 129)
    b.dab((dist<-.29) | (dist>.34), 2, 126)
    b.dab((dist>.43) & (b.v>.26), 1, 125)
    # Shield-specific tapered strokes. Use paired pixels across bends.
    for x0,y0,x1,y1,shade in [
            (-.06,.16,-.11,.68,5), (.08,.31,.04,.84,3), (.19,.16,.20,.59,2),
            (-.17,.69,-.20,.95,3), (.24,.68,.19,.93,4), (.31,.43,.28,.77,3)]:
        y0 = int(h*y0)+b.rng.randint(-1,1)
        y1 = int(h*y1)+b.rng.randint(-1,1)
        col = axis*w+np.interp(y, [y0,y1],[w*x0,w*x1])
        b.dab((y>=y0)&(y<y1)&(abs(x-col)<.94), shade, 125+shade)
    # These irregular boundaries sit under the W1 courses, not on every edge.
    shadow = np.interp(b.u,[0,.19,.37,.66,.82,1],
                       [6,4,3,4,5,5] if row else [4,3,1,1,2,3])
    b.dab(y<shadow+1,2,126)
    b.dab(y<shadow-1,1,124)
    b.dab(y<shadow-3,0,124)
    b.dab((y>=h-2)&(dist<.30), 3, 127)
    b.dab((y==h-1)&(x>w*.33)&(x<w*.64), 5, 131)
    b.stamp(int(w*.4),int(h*.5)+row-2,('..ss','sss.'),{'s':(6,132)})
    if '_R_' in name:
        # Pressure shadow under the iron stamp, with a narrow broken catchlight.
        basin = np.maximum(abs(x-w+4),abs(y-h+6)) + .36*np.minimum(abs(x-w+4),abs(y-h+6))
        b.dab(basin<5.8, 2, 125)
        b.dab(basin<5.1, 1, 124)
        b.dab(basin<3.9, 0, 124)
    else:
        b.tone, b.height = b.tone[:,::-1].copy(), b.height[:,::-1].copy()
    return finish(b,INDIGO)


def hide(b, name):
    # Hand-laid seams run across the pull of the grip and cuff webbing.
    wide = b.w>b.h
    a,t = (b.x,b.y) if wide else (b.y,b.x)
    width,length = sorted([b.w,b.h])
    b.dab(t>=0,3,128)
    b.dab(t==width-1,2,126)
    b.dab((t==0)&(a<length*.64),4,130)
    if length>=5:
        cuts = [1,7,14,20,27,35] if name in ('haft','receiver') else [2,9,15,22,30]
        for k in cuts:
            if k>=length: break
            seam = a - (t*.64).astype(int) - k
            b.dab((seam>=-1)&(seam<=0), 1,125)
            b.dab((seam==1)&(t<width*.8),4,130)
        if length>=10 and width>=4:
            b.stamp(1,1,('..++','+++.'),ink.SOFT)
    return finish(b,LEATHER)


def forge(b, mat, name, side, group):
    w,h = b.w,b.h
    across,along = (b.x,b.y) if h>=w else (b.y,b.x)
    width,length = sorted([w,h])
    if group in ('cage_chains','shaft_chain'):
        # Tar sits in each link. Wear stops at the bent corners.
        b.tone[:] = 1
        b.dab((across==0)&(along<length*.67),2,129)
        if length>=4 and side in ('south','up','west','east'):
            b.dab((along<2)&(across==0), 3 if 'bow' in name else 2,131)
        return finish(b,IRON)
    if group in ('flank_medallions','ring_tip_seals') and mat==IRON:
        b.tone[:] = 1
        b.dab((b.y==0)&(b.x<=w*.57),2,130)
        b.dab((b.y==h-1)&(b.x>=w*.35),0,125)
        if min(w,h)>=3: b.stamp(w//2,1,('..--','---.'),ink.SOFT)
        return finish(b,IRON)
    bright = side in ('south','up','west')
    body = {INDIGO:3, STEEL:3, IRON:2, GOLD:3}[mat]
    if group=='iron_cage': body=1
    if side=='down': body-=1
    if name.endswith(('_cut','_point')): body=4
    b.tone[:] = body
    if length>=4:
        b.dab((across==width-1)&(along>length*.37), max(0,body-1),126)
        b.dab((across==0)&(along<length*.72), min(5,body+1),130)
        b.dab((across==0)&(along<max(2,length*.23))&bright,min(6,body+2),131)
    if width>=3 and length>=7:
        punches = [('..++','+++.'), ('--..','.---'), ('..--','---.'), ('+++.', '..++')]
        for i in range(1+w*h//43):
            b.stamp(b.rng.randrange(w-2),b.rng.randrange(h-1),b.rng.choice(punches),ink.SOFT)
    if mat==STEEL and length>14:
        # Interrupted grind line and cold hammer facets on the fork.
        for y0,y1 in [(1,4),(9,15),(23,25),(32,38)]:
            b.dab((across==0)&(along>=y0)&(along<=y1),6,132)
            b.dab((across==1)&(along>=y1)&(along<y1+3),2,126)
    if mat==INDIGO and width>=3:
        b.dab((across==width-1)&(along>=length*.53),1,125)
    if name.endswith('_lip'):
        b.dab(b.y==h-1,1,125)
    if mat==GOLD:
        b.tone[:] = b.tone.clip(1,5)
    b.height[:] = b.height.clip(124,132)
    return finish(b,mat)


def engraving(b, index):
    # A stepped chisel path and a separate counter-cut. Paths are laid in
    # the centre of the die, leaving the physical iron facets as the rim.
    w,h=b.w,b.h
    b.tone[:] = 1
    b.dab((b.y==0)&(b.x<w-1),2,130)
    b.dab((b.y==h-1)&(b.x>0),0,126)
    glyphs = [
        [[(1,3),(1,1),(4,1)],[(3,2),(3,4),(5,4)]],
        [[(1,4),(1,2),(3,2),(3,1)],[(3,5),(5,5),(5,3)]],
        [[(1,2),(1,4),(3,4),(3,1),(5,1)],[(4,5),(5,5)]],
        [[(1,1),(3,1),(3,3),(1,3)],[(5,2),(5,5),(3,5)]],
        [[(1,4),(1,2),(3,2)],[(3,4),(4,4),(4,1)]],
        [[(1,5),(1,2),(3,2),(3,1),(5,1)],[(3,4),(5,4),(5,6)]],
        [[(1,1),(3,1),(3,3),(5,3),(5,5)],[(1,3),(1,5),(3,5)]]
    ]
    for i,track in enumerate(glyphs[index]):
        stroke(b,track,1,5 if i==0 else 4,125)
    return finish(b,PRIMARY)


def paint(c, side, group, seed):
    name = c['name']
    dx,dy,dz = np.maximum(1,np.floor(np.subtract(c['to'],c['from'])*PPU+.5)).astype(int)
    w,h = ((dx,dy) if side in ('north','south') else
           (dz,dy) if side in ('east','west') else (dx,dz))
    b=ink.Brush(int(w),int(h),side,seed)
    if name.endswith('_engraving') and side=='south':
        index = int(name[4])-1 if name.startswith('row') else (5 if name.startswith('left') else 6)
        return engraving(b,index), 'runes'
    if name.endswith('_hollow') and side in ('north','south'):
        b.tone[:]=2
        x=0 if name.startswith('right') else w-1
        b.dab((b.x==x)&(((b.y>=4)&(b.y<14))|((b.y>=16)&(b.y<h-4))),3,124)
        b.dab((b.x==x)&(b.y>h-5),1,126)
        return finish(b,PRIMARY), 'grooves'
    if name.startswith('spur_') or (name.endswith(('_fang','_tip')) and group=='flank_spikes'):
        kind='spikes'
    elif group=='split_ring_guard' and ('_barb_' in name or name=='pilot'):
        kind='teeth'
    else:
        kind=None
    if kind:
        b.tone[:]=5 if side in ('south','east','up') else 4
        if h>=4:
            b.dab(b.y<2,6,130)
            if h>=6: b.dab(b.y>=h-2,4,125)
        return finish(b,PRIMARY),kind
    if name.endswith('_enamel') and side=='south':
        return scute(b,name),None
    swatch = c['faces'][side]['texture']
    mat = [IRON,INDIGO,STEEL,GOLD,LEATHER,IRON][swatch]
    if group in ('ring_tip_seals','flank_medallions'):
        mat=GOLD if swatch==3 else IRON
    if group in ('iron_cage','cage_chains','shaft_chain'): mat=IRON
    if group=='twin_blades' and not name.endswith(('_hollow','_shoulder','_tang')): mat=STEEL
    if name=='receiver': mat=LEATHER
    if mat==LEATHER: return hide(b,name),None
    return forge(b,mat,name,side,group),None


def region(uv,pad=0):
    x,y,u,v=uv
    return np.s_[y-pad:v+pad,x-pad:u+pad]


def unwrap(doc):
    by_id=owners(doc)
    dies(doc,by_id)
    tiles,features,faces,uvs={},{},{},{}
    for i,c in enumerate(doc['elements']):
        g=by_id[c['uuid']]
        for j,side in enumerate(fast.FACES):
            k=(g,c['name'],side)
            tiles[k],features[k]=paint(c,side,g,6*i+j)
            faces[k]=c['faces'][side]
    # Tall rectangles first, with a neutral two-pixel alley beyond both gutters.
    skyline=np.zeros(N,int)
    for k in sorted(tiles,key=lambda k:tiles[k].size[::-1],reverse=True):
        w,h=tiles[k].size
        span=w+2*PAD+2
        rows=np.lib.stride_tricks.sliding_window_view(skyline,span).max(1)
        x=int(rows.argmin())
        y=int(rows[x])
        skyline[x:x+span]=y+h+2*PAD+2
        uv=[x+PAD,y+PAD,x+w+PAD,y+h+PAD]
        uvs[k]=uv
        animated=features[k] in ('runes','spikes','teeth')
        faces[k].update(uv=uv,texture=4 if animated else 0)
    assert skyline.max()<=N and len(tiles)==6*len(doc['elements'])
    doc['resolution']=dict(width=N,height=N)
    return tiles,features,uvs


def colourway(tiles,element):
    result=tiles.copy()
    src=ink.RECIPES[PRIMARY].palette
    dst=ink.RECIPES[element].palette
    for key,t in tiles.items():
        if t.material!=PRIMARY: continue
        maps=t.maps.copy()
        a=maps['albedo'].copy()
        idx=(a[:,:,None,:3]==src).all(-1).argmax(-1)
        a[:,:,:3]=dst[idx]
        maps['albedo']=a
        maps['emissive']=np.where(idx[:,:,None]>=3,dst[idx],0)
        result[key]=ink.Tile(element,maps,t.inlay)
    return result


def padded(a):
    return np.pad(a,[(PAD,PAD),(PAD,PAD)]+[(0,0)]*(a.ndim-2),mode='edge')


def write_atlas(element,tiles,features,uvs):
    targets={'albedo':[18,19,25,255],'normal':[128,128,255],'height':128,
             'roughness':145,'metallic':0,'emissive':[0,0,0]}
    atlas={k:np.broadcast_to(np.uint8(v),(N,N)+np.shape(v)).copy() for k,v in targets.items()}
    pulse_area=np.zeros((N,N),bool)
    for key,t in tiles.items():
        loc=region(uvs[key],PAD)
        for k,pixels in t.maps.items():
            atlas[k][loc]=padded(pixels)
        if features[key] in ('spikes','teeth','runes'):
            pulse_area[loc]=True
    glow=atlas['emissive']
    atlas['mer']=np.dstack((atlas['metallic'],glow.max(2),atlas['roughness']))
    strip=np.tile(glow,(8,1,1)).reshape(8,N,N,3)
    for f,gain in enumerate(PULSE):
        strip[f,pulse_area]=np.rint(glow[pulse_area]*gain).astype(np.uint8)
    atlas['emissive_anim']=strip.reshape(8*N,N,3)
    directory(element).mkdir(parents=True,exist_ok=True)
    for k,v in atlas.items():
        ink.save_channel(directory(element)/(k+'.png'),'emissive' if k=='emissive_anim' else k,v)
    return pulse_area


def maps_at(folder):
    return {k:np.array(Image.open(folder/(k+'.png'))) for k in MAPS}


def embed(doc,element,maps,area):
    """A static PBR group and a timed group. Only the latter advances in the editor."""
    groups=['Chassis',element]
    doc.update(name=STEM if element==PRIMARY else STEM+'_'+element,
               model_identifier='aether_pike_'+element,textures=[],
               texture_groups=[dict(name=g,uuid=uid(g),is_material=True,material_config={})
                               for g in groups])
    def add(name,channel,pixels,timed):
        buf=io.BytesIO()
        Image.fromarray(pixels).save(buf,'PNG')
        t=dict(name=name+'.png',id=str(len(doc['textures'])),uuid=uid(name),
               group=uid(groups[int(timed)]),pbr_channel=channel,internal=True,path='',
               width=N,height=len(pixels),uv_width=N,uv_height=N,visible=True,
               render_mode='emissive' if timed and channel=='color' else 'default',
               file_format='png',source='data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode())
        if timed: t.update(fps=10,frame_time=2,frame_order_type='loop',frame_interpolate=False)
        doc['textures'].append(t)
    for k,ch in [('albedo','color'),('normal','normal'),('height','height'),('mer','mer')]:
        add(k,ch,maps[k],False)
    # Retain the dark substrate between strokes inside the animated UV islands.
    # Fullbright alpha is exclusive to the engraved strokes and incandescent tips.
    strip=maps['emissive_anim'].reshape(8,N,N,3)
    hot=area & maps['emissive'].any(2)
    for k,neutral in [('albedo',[18,19,25,255]),('normal',[128,128,255]),('height',128),('mer',[0,0,145])]:
        frame=maps[k].copy()
        frame[~area]=neutral
        frames=np.stack([frame]*8)
        if k=='albedo':
            frames[:,hot,:3]=strip[:,hot]
            frames[:,hot,3]=32
        elif k=='mer':
            frames[:,:,:,1]=np.where(area,strip.max(3),0)
        add('emissive_anim' if k=='albedo' else 'inlay_'+k,'color' if k=='albedo' else k,
            frames.reshape((-1,)+frame.shape[1:]),True)
    variant(element).write_text(json.dumps(doc,separators=(',',':'))+'\n',encoding='utf-8')


def verify_maps(tiles,uvs,features,maps,base,area):
    report=ink.audit_deai_textures(tiles,uvs=uvs,atlas={k:maps[k] for k in ink.CHANNELS})
    glow=maps['emissive']
    assert np.array_equal(maps['mer'],np.dstack((maps['metallic'],glow.max(2),maps['roughness'])))
    assert ink.pixel_defects(maps['mer'],'mer')==(0,0)
    active=base['emissive'].any(2)
    assert np.array_equal(active,glow.any(2))
    # A dark texel within a rune or a blade groove is still part of the chassis.
    assert np.array_equal(maps['albedo'][active,:3],glow[active])
    # Compare whole saved atlases, including edge extension and unused texels.
    changes={}
    for k,a in maps.items():
        diff=a!=base[k]
        if a.ndim==3: diff=diff.any(2)
        permitted=np.tile(active,(8,1)) if k=='emissive_anim' else active
        changes[k]=int((diff & ~permitted).sum())
        if k in ('normal','height','metallic','roughness'): assert not diff.any()
    assert not any(changes.values()),changes
    frames=maps['emissive_anim'].reshape(8,N,N,3)
    assert ink.pixel_defects(maps['emissive_anim'],'emissive')==(0,0)
    assert np.array_equal(frames[0],glow)
    assert not np.any(frames[:,~active])
    assert np.array_equal((np.ptp(frames,axis=0)>0).any(2),active & area)
    lit_counts=dict.fromkeys(('spikes','runes','teeth','grooves'),0)
    for key,t in tiles.items():
        loc=region(uvs[key])
        for ch in ink.CHANNELS:
            assert np.array_equal(maps[ch][region(uvs[key],PAD)],padded(t.maps[ch]))
        feature=features[key]
        if feature:
            chips=ink.RECIPES[t.material].palette[3:]
            luminous=(t.maps['albedo'][:,:,None,:3]==chips).all(-1).any(-1)
            assert np.array_equal(luminous,active[loc])
            lit_counts[feature]+=int(active[loc].sum())
            for f in frames:
                assert ink.pixel_defects(f[loc],'emissive')==(0,0)
        else: assert not active[loc].any()
        assert ink.pixel_defects(maps['mer'][loc],'mer')==(0,0)
    assert all(lit_counts.values())
    # Include the unlit iron portions of the mixed engraving and fuller faces.
    quiet=total=0
    minimum=1.
    for t in tiles.values():
        recipe=ink.RECIPES[t.material]
        mask=~t.maps['emissive'].any(2)
        if not mask.any(): continue
        idx=(t.maps['albedo'][mask,:3][:,None]==recipe.palette).all(-1).argmax(-1)
        steps=recipe.steps[idx]
        count=int((abs(steps-np.bincount(steps).argmax())<=1).sum())
        minimum=min(minimum,count/len(steps))
        quiet+=count
        total+=len(steps)
    assert minimum>=.55 and quiet/total>=.55
    report.update(quiet_pct=round(quiet*100/total,3),min_face_quiet_pct=round(minimum*100,3),
                  unlit_texels=total,quiet_texels=quiet,emissive_texels=lit_counts,
                  chassis_diff_by_map=changes,chassis_pixel_diff=sum(changes.values()),
                  emission_leaks=int(frames[:,~active].any(-1).sum()),animated_faces=sum(
                      t in ('spikes','runes','teeth') for t in features.values()))
    return report


# ---------------------- Hand pivots and mechanical rest ----------------------
SHIELD, LANCE, SLIDE = 'shield_root','lance_root','telescoping_shaft'
CARRY, DRAW, GUARD, COUNTER, STOW = ('sheathed_back','unsheathe_extend','power_guard',
                                    'triple_counter_thrust','sheathe_retract')


def curve(keys):
    """Sample a non-overshooting cubic on the frame grid. Each hold has zero velocity."""
    frames,values=zip(*keys)
    a=np.array(values,float)
    d=np.diff(a,axis=0)/np.diff(frames)[:,None]
    tangents=np.zeros_like(a)
    for j,(v,w) in enumerate(zip(d,d[1:]),1):
        same=v*w>0
        tangents[j,same]=2*v[same]*w[same]/(v[same]+w[same])
    samples=[]
    for i,span in enumerate(np.diff(frames)):
        for k in range(span):
            t=k/span
            e=t*t*(3-2*t)
            samples.append((1-e)*a[i]+e*a[i+1]+span*t*(1-t)*(
                (1-t)*tangents[i]-t*tangents[i+1]))
    return np.vstack([*samples,a[-1]])


def motion(doc):
    bones={g['name']:g for g in doc['groups']}
    sp,lp=(np.array(bones[k]['origin']) for k in (SHIELD,LANCE))
    parts={e['name']:e for e in doc['elements']}
    saddle=parts['saddle']
    # In shield-hand coordinates, local -X is the upward leather contact face.
    n=-fast.matrix_zyx(*saddle['rotation'])[:,0]
    seat=saddle['origin']-sp+n*(saddle['to'][0]-saddle['from'][0])/2
    barrel=fast.matrix_zyx(90,0,-77)
    tube=parts['inner_tube']
    rad=(tube['to'][0]-tube['from'][0])/2
    corner=rad*(abs(n@barrel[:,0])+abs(n@barrel[:,2]))
    seat=seat+n*corner
    seat[0]+=.26
    seat[1]-=.26*n[0]/n[1]
    def brace(push=0, thrust=0, down=0, yaw=0, pitch=0, bank=0):
        # The heavy front hand and the rear hand share a saddle axis. The
        # butt slides through the saddle as the hunter steps into the counter.
        hand=np.array([-5.,17.35-down,1.7+push])
        turn=fast.matrix_zyx(pitch,yaw,bank)
        other=hand+turn@(seat+[0,0,lp[1]-28.5+thrust])
        return np.r_[hand,[pitch,yaw,bank],other,euler(turn@barrel),0.]
    def pose(s,sa,l,la,stroke):
        return np.r_[s,sa,l,la,stroke]

    # Read the approved loaded carry directly from its two W1 hand tracks.
    clips={c['name']:c['animators'] for c in doc['animations']}
    def carried(k):
        tr=clips[CARRY][bones[k]['uuid']]
        values={kf['channel']:[float(kf['data_points'][0][a]) for a in 'xyz'] for kf in tr['keyframes']}
        return values['position'],values['rotation']
    ps,rs=carried(SHIELD)
    pl,rl=carried(LANCE)
    back=pose(sp+ps,rs,lp+pl,rl,-12.)
    idle=brace()
    lift=pose((-7,21,-1),(-3,-29,2),(10,14.5,10),(8,-20,-14),-12)
    clear=pose((-8.3,20.3,2),(1,-23,-13),(11,15.6,-2),(29,-12,-36),-12)
    swing=pose((-6,19.85,6.4),(2,-28,-22),(3.9,12.6,-5),(51,-4,-59),0)
    click=swing.copy()
    click[6:9]-=fast.matrix_zyx(*swing[9:12])[:,1]*.57
    above=idle.copy()
    above[7]+=3.55
    enter=pose((-5.55,18,3.4),(1,-6,-7),(3.85,24.9,-10.75),(81,0,-74),0)
    breathe=np.array([.055,.27,.1, 0,0,0, .055,.27,.1, 0,0,0, 0])
    draw=curve([(0,back),(10,lift),(17,clear),(29,swing),(31,click),(34,swing),
                (43,enter),(48,above),(54,brace(.15,0,.4)),(60,idle)])
    def seated(keys):
        # Sample the body drive and shield attitude first. Derive the
        # lance-hand transform on that frame's actual moving saddle.
        controls=curve([(key[0],key[1:]+(0,)*(7-len(key))) for key in keys])
        return np.array([brace(*v) for v in controls])
    guard=seated([(0,),(9,-.68,-.45,.68,0,1),(16,2.87,.35,1.1,2,2,-3),
                  (20,2.59,.15,1.22,2,2,-3),(33,2.64,.15,1.04,2,2,-3),
                  (39,1.6,0,.59,1,1,-1),(48,)])
    # Short parry and jab, a rising second point, then a two-beat full lunge.
    strikes=seated([(0,),(7,-.65,-2.25,1.0,-2,1),
                    (11,1.9,3.87,.37,1,-1),(13,1.81,3.58,.51,1,-1),
                    (20,-.41,-2.55,.86,2,2),(24,2.18,4.18,-.17,-2,-5),
                    (26,2.07,3.77,-.13,-2,-4),(34,-1.45,-3.02,1.56,-3,2,2),
                    (38,-1.55,-3.02,1.73,-3,2,2),(43,3.88,4.45,.49,1,-2,-1),
                    (46,3.86,4.25,.55,1,-2,-1),(50,2.8,3.61,.79,1,0),
                    (61,-.25,-.41,.62),(72,)])
    stow=curve([(0,idle),(6,above),(11,enter),(19,swing),(23,click),(36,clear),
                (43,lift),(54,back)])
    carry=np.array([back+breathe*(1-math.cos(2*math.pi*f/72))*.5 for f in range(73)])
    doc['animations']=[]
    for name,frames in [(CARRY,carry),(DRAW,draw),(GUARD,guard),(COUNTER,strikes),(STOW,stow)]:
        tracks={}
        for bone,channel,keys in [
            (SHIELD,'position',frames[:,:3]-sp),(SHIELD,'rotation',frames[:,3:6]),
            (LANCE,'position',frames[:,6:9]-lp),(LANCE,'rotation',frames[:,9:12]),
            (SLIDE,'position',frames[:,12:13]*np.array([[0,1,0]]))]:
            tr=tracks.setdefault(bones[bone]['uuid'],dict(name=bone,type='bone',keyframes=[]))
            for i,value in enumerate(keys):
                if 0<i<len(keys)-1 and np.array_equal(value,keys[i-1]) and np.array_equal(value,keys[i+1]):
                    continue
                tr['keyframes'].append(dict(uuid=uid(f'{name}/{bone}/{channel}/{i}'),time=i/FPS,
                     data_points=[dict(zip('xyz',map(str,vec(value))))],channel=channel,interpolation='linear'))
        doc['animations'].append(dict(name=name,uuid=uid(name),length=(len(frames)-1)/FPS,
            snapping=FPS,loop='loop' if name in (CARRY,GUARD) else 'hold',override=True,animators=tracks))


def branch(scene,root):
    if not root: return scene
    result=copy.copy(scene)
    result.bb=dict(scene.bb,outliner=[n for n in scene.bb['outliner'] if scene.groups[n['uuid']]['name']==root])
    return result


def verify_motion(scene):
    lengths={a['name']:round(a['length']*FPS) for a in scene.bb['animations']}
    end={}
    for name,length in lengths.items():
        tracks=scene.clips[name]
        assert all('scale' not in tr for tr in tracks.values()) and set(tracks[SLIDE])=={'position'}
        end[name]=[scene.collect_quads(name,f/FPS)[1] for f in (0,length)]
    joins={}
    for a,b in [(CARRY,CARRY),(CARRY,DRAW),(DRAW,GUARD),(DRAW,COUNTER),(DRAW,STOW),
                (GUARD,GUARD),(GUARD,COUNTER),(GUARD,STOW),(COUNTER,COUNTER),
                (COUNTER,GUARD),(COUNTER,STOW),(STOW,CARRY),(STOW,DRAW)]:
        joins[a+' -> '+b]=float(np.linalg.norm(end[a][1]-end[b][0],axis=1).max())
    assert max(joins.values())<=1e-6
    # Measure the two real ends along the evaluated local pike axis.
    pole=branch(scene,LANCE)
    for name in (DRAW,STOW):
        tr=scene.clips[name]
        samples=[]
        for i in range(lengths[name]+1):
            t=i/FPS
            axis=fast.matrix_zyx(*fast.eval_channel(tr[LANCE]['rotation'],t,None))[:,1]
            _,points=pole.collect_quads(name,t)
            samples.append(round(float(np.ptp(points@axis)),6))
        assert min(samples)==48 and max(samples)==60
        assert (np.diff(samples)*(1 if name==DRAW else -1)>=0).all()
    # Read back the lowest tube edge in the saddle's coordinates at each
    # braced frame, using the exported cube corners and hand transforms.
    cubes={c['name']:scene.cube_data[c['uuid']][0] for c in scene.elements.values()}
    pivots={g['name']:np.array(g['origin']) for g in scene.groups.values()}
    saddle=cubes['saddle']
    up=pbr.unit(saddle[0]-saddle[1])
    errors=[]
    for name in (GUARD,COUNTER):
        for i in range(lengths[name]+1):
            def transform(bone):
                tr=scene.clips[name][bone]
                p=pivots[bone]+fast.eval_channel(tr['position'],i/FPS,None)
                return p,fast.matrix_zyx(*fast.eval_channel(tr['rotation'],i/FPS,None))
            ps,rs=transform(SHIELD)
            pl,rl=transform(LANCE)
            corners=(cubes['inner_tube']-pivots[LANCE])@rl.T+pl
            distances=((corners-ps)@rs+pivots[SHIELD]-saddle[0])@up
            errors.append(abs(float(distances.min())))
    assert max(errors)<1e-6, max(errors)
    return dict(fps=FPS,frames=lengths,joins_bb=joins,max_join_bb=max(joins.values()),
                saddle_contact_frames=len(errors),max_saddle_error_bb=max(errors),
                lengths_bb=[48,60],stroke_bb=12,scale_tracks=0,lock_frame=29,thrust_frames=[11,24,43])


def export():
    doc=json.loads(BLOCKOUT.read_text())
    tiles,features,uvs=unwrap(doc)
    motion(doc)
    variant(PRIMARY).parent.mkdir(exist_ok=True)
    PREVIEW.mkdir(exist_ok=True)
    reports={}
    for element in RAMPS:
        art=colourway(tiles,element)
        area=write_atlas(element,art,features,uvs)
        maps=maps_at(directory(element))
        if element==PRIMARY: reference=maps
        reports[element]=verify_maps(art,uvs,features,maps,reference,area)
        embed(doc,element,maps,area)
        scene=fast.BBScene(variant(element))
        assert len(scene.elements)==len(doc['elements'])==430
        assert scene.bb['animations']==doc['animations'] and scene.bb['elements']==doc['elements']
        for i,k in enumerate(('albedo','normal','height','mer')):
            a=scene.textures[i]['arr']
            assert np.array_equal(a if i==0 else a[:,:,0] if i==2 else a[:,:,:3],maps[k])
        mask=np.tile(area & maps['emissive'].any(2),(8,1))
        data=scene.textures[4]['arr']
        assert np.array_equal(data[:,:,3]==32,mask)
        assert np.array_equal(data[:,:,:3][mask],maps['emissive_anim'][mask])
        dark=area & ~maps['emissive'].any(2)
        for frame in data.reshape(8,N,N,4):
            assert np.array_equal(frame[dark],maps['albedo'][dark])
        assert np.array_equal(scene.textures[7]['arr'][:,:,1],maps['emissive_anim'].max(2)*np.tile(area,(8,1)))
        print(element, 'chassis diff',reports[element]['chassis_pixel_diff'],flush=True)
    shutil.copyfile(variant(PRIMARY),MODEL)
    for k in MAPS:
        shutil.copyfile(directory(PRIMARY)/(k+'.png'),TEX/(k+'.png'))
    scene=fast.BBScene(MODEL)
    report=dict(reports[PRIMARY],cubes=len(scene.elements),bones=len(scene.groups),meshes=0,
        pixels_per_bb=PPU,padding_px=PAD,primary_element=PRIMARY,variants=reports,
        element_chassis_diffs={k:r['chassis_pixel_diff'] for k,r in reports.items()},
        flipbook=dict(frames=8,fps=10,animated=['runes','teeth','spikes'],steady=['grooves']),
        motion=verify_motion(scene))
    (PREVIEW/'deai_metrics.json').write_text(json.dumps(report,indent=2)+'\n')
    print('Quiet',report['quiet_pct'],'min',report['min_face_quiet_pct'],'joins',report['motion']['max_join_bb'])
    return report


# ------------------ CPU proofs from the serialized Blockbench files ------------------
def srgb(light):
    over=np.maximum(0,light-.58)
    light=np.minimum(light,.58)+.42*over/(over+.42)
    return np.uint8(np.rint(255*np.where(light<.0031308,12.92*light,1.055*light**(1/2.4)-.055)))


class Studio:
    def __init__(self,element=None):
        self.scene=fast.BBScene(variant(element) if element else MODEL)
        self.maps=maps_at(directory(element) if element else TEX)

    def shot(self,size,clip=None,f=0,eye=(0,0,1),root=None,turn=0,margin=1.075,
             crop=None,aa=1.28,phase=None):
        # Hold the entire object in the shadow maps even for small detail shots.
        q,_=branch(self.scene,root).collect_quads(clip,f/FPS)
        if turn:
            r=rz(turn)
            q=[(p@r.T,uv,k) for p,uv,k in q]
        w,h=[round(v*aa) for v in size]
        focus=q if crop is None else [a for a in q if crop(a[0].mean(0))]
        view=pbr.camera(eye,focus,w,h,margin)
        if crop:
            def visible(face):
                p=(face[0]@view[0]+view[1])[:,:2]
                return (p.max(0)>0).all() and (p.min(0)<[w,h]).all()
            camera_faces=[a for a in q if visible(a)]
        else: camera_faces=q
        mask,hits=pbr.raster(camera_faces,view,w,h)
        maps=self.maps.copy()
        phase=int(10*f/FPS)%8 if phase is None else phase
        maps['emissive']=maps['emissive_anim'][phase*N:(phase+1)*N]
        rgba=np.zeros((h,w,4),np.uint8)
        halo=np.zeros((h,w,3),np.uint8)
        lit=[]
        for start in range(0,len(hits),410000):
            part=hits[start:start+410000]
            # Remove the sample diorama's warm lamp. The fill follows the camera.
            light,em=pbr.shade(q,part,view[0][:,2],maps,np.array([0.,1.e6,0.]))
            x,y=part[:,3:5].astype(int).T
            base=maps['albedo'][y,x,:3]/255
            facing=np.maximum(0,part[:,11:14]@view[0][:,2])[:,None]
            fill=(base**2.2)*(.22+.32*facing)
            light=(light-1.55*em)*1.16 + fill
            hot=em.any(1)
            light[hot]=light[hot]*.34+em[hot]*1.23
            lit.append(srgb(light))
        rgba[mask,:3]=np.vstack(lit)
        rgba[mask,3]=255
        x,y=hits[:,3:5].astype(int).T
        halo[mask]=maps['emissive'][y,x]
        return tuple(Image.fromarray(a).resize(size,Image.Resampling.LANCZOS) for a in (rgba,halo))


def paste(board,xy,shot,shadow=0,bloom=.19):
    x,y=xy
    obj,hot=shot
    if shadow:
        r=shadow*3
        alpha=Image.new('L',(obj.width+2*r,obj.height+2*r))
        alpha.paste(obj.getchannel('A'),(r,r))
        alpha=alpha.filter(ImageFilter.GaussianBlur(shadow)).point(lambda a:a*.48)
        board.paste('#101321',(x-r+shadow//2,y-r+shadow,x-r+shadow//2+alpha.width,y-r+shadow+alpha.height),alpha)
    board.paste(obj,xy,obj)
    if bloom:
        box=(x,y,x+obj.width,y+obj.height)
        a=np.asarray(board.crop(box),np.float32)
        for width,gain in ((.007,.68),(.022,1.1)):
            a+=np.asarray(hot.filter(ImageFilter.GaussianBlur(min(hot.size)*width)),np.float32)*gain*bloom
        board.paste(Image.fromarray(np.minimum(255,a).astype(np.uint8)),xy)


def field(size):
    w,h=size
    y,x=np.ogrid[:h,:w]
    u,v=x/w,y/h
    falloff=np.exp(-3.8*((u-.5)**2+(v-.45)**2))
    rgb=[26,29,39]+falloff[:,:,None]*[89,96,105]
    return Image.fromarray(rgb.astype(np.uint8))


def hero(st):
    size=(2560,1600)
    page=field(size)
    paste(page,(0,0),st.shot(size,DRAW,30,(.038,.065,1),margin=1.105,aa=1.15),27,.28)
    page.save(PREVIEW/'pbr_hero.png')


PAPER='#e8e8e4'
INK='#202430'
SLATE='#49586a'
RUST='#ab421b'


def font(kind,px):
    mac=Path('/System/Library/Fonts')
    paths={'title':(mac/'Supplemental/Georgia.ttf','DejaVuSerif.ttf'),
           'label':(mac/'Supplemental/DIN Alternate Bold.ttf','DejaVuSans-Bold.ttf'),
           'mono':(mac/'Menlo.ttc','DejaVuSansMono.ttf')}
    for file in paths[kind]:
        try: return ImageFont.truetype(str(file),px)
        except OSError: pass
    return ImageFont.load_default(size=px)


def label(page,x,y,text,size=26,colour=INK,kind='mono',anchor='lm'):
    ImageDraw.Draw(page).text((x,y),text,fill=colour,font=font(kind,size),anchor=anchor)


def board(size,title,note):
    page=Image.new('RGB',size,PAPER)
    d=ImageDraw.Draw(page)
    d.rectangle((0,0,size[0],181),fill=INK)
    d.rectangle((68,43,76,142),fill='#ed661f')
    label(page,106,85,'Aether Pike',96,'#f5eee1','title')
    label(page,795,70,'GOGMA ARTIAN    /    LANCE + TOWER SHIELD',38,PAPER,'label')
    label(page,795,123,'22    /    GOGMAZIOS    /    WILDS  TU4',25,'#b4bcc8')
    label(page,size[0]-68,68,title,44,PAPER,'label','rm')
    label(page,size[0]-68,123,note,25,'#b4bcc8','mono','rm')
    return page


def panel(page,rect,number,title,note=''):
    x,y,w,h=rect
    ImageDraw.Draw(page).line((x,y,x+w-1,y),fill=INK,width=3)
    label(page,x,y+37,'%02d'%number,27,RUST)
    label(page,x+65,y+36,title,38,INK,'label')
    label(page,x+w-3,y+37,note,24,SLATE,'mono','rm')
    return x,y+74,w,h-74


def showcase(st):
    page=board((3840,2600),'FIRE BLAST    /    V3','430 CUBES     20 BONES     24 FPS')
    def plate(rect,i,title,detail,back=False,**kwargs):
        x,y,w,h=panel(page,rect,i,title,detail)
        if back: page.paste('#c3cbd1',(x,y,x+w,y+h))
        paste(page,(x,y),st.shot((w,h),**kwargs),9 if not back else 0)
    plate((68,224,1502,1048),1,'Extension lock','60 BB',True,clip=DRAW,f=30,eye=(.04,.06,1))
    plate((1600,224,672,1048),2,'Carapace','+Z',root=SHIELD)
    plate((2302,224,672,1048),3,'Grip + double cuffs','-Z',root=SHIELD,eye=(0,0,-1))
    plate((3004,224,768,1048),4,'Forearm channel','REAR 3/4',True,
          root=SHIELD,eye=(-.75,.78,-1),
          crop=lambda p: abs(p[0]+7.5)<4.2 and abs(p[1]-16)<8.5 and p[2]<-.45)
    plate((68,1316,752,1216),5,'Back carry','48 BB',True,clip=CARRY,eye=(.1,.07,1))
    plate((850,1316,1608,1216),6,'Power guard','F16    /    SEATED SHAFT',
          clip=GUARD,f=16,eye=(1.07,.29,.63),margin=1.04)
    plate((2488,1316,1284,659),7,'Split ring + fork','COLD DARK STEEL',True,
          root=LANCE,turn=-90,eye=(.065,.15,1),crop=lambda p:p[0]>34.4)
    plate((2488,2010,1284,522),8,'Cage + lower chain','OILED IRON',
          root=LANCE,turn=-90,eye=(.15,-.43,1),crop=lambda p:p[0]<21.5)
    page.save(PREVIEW/'showcase_sheet.png')


def elements():
    page=board((3840,2480),'ELEMENT FINISHES','SHARED CHASSIS    /    FIVE SINGLE-ELEMENT INLAYS')
    for i,element in enumerate(RAMPS):
        st=Studio(element)
        x=68+746*i
        swatches=ink.RECIPES[element].palette
        panel(page,(x,233,720,0),i+1,element.replace('_',' ').title())
        d=ImageDraw.Draw(page)
        for j,col in enumerate(swatches[3:]):
            d.rectangle((x+560+40*j,253,x+598+40*j,286),tuple(col))
        page.paste('#bec5cd',(x,312,x+720,1424))
        paste(page,(x,312),st.shot((720,1112),CARRY,0,(.055,.05,1),margin=1.06),10)
        # Same frame, angle, lighting and exposure across the row.
        paste(page,(x,1450),st.shot((720,384),root=LANCE,turn=-90,eye=(0,.16,1),
              crop=lambda p:p[0]>34,margin=1.045,aa=1.6),6)
        page.paste('#8b95a5',(x,1860,x+720,2330))
        paste(page,(x,1860),st.shot((720,470),root=SHIELD,eye=(.34,.08,1),aa=1.36,
              crop=lambda p: -9.<p[0]<-.8 and 14.<p[1]<16.9 and p[2]>.6,margin=1.02))
        label(page,x+360,2393,element,29,SLATE,'mono','mm')
    page.save(PREVIEW/'element_variants_sheet.png')


def sequence(st):
    page=board((3840,2380),'GUARD + COUNTER','24 FPS    /    12 BB AXIAL TRAVEL')
    rows=[
        ('Draw + extension','SHEATHED BACK     /     UNSHEATHE EXTEND',
         [(CARRY,0,'Carry'),(DRAW,17,'Clear'),(DRAW,23,'Slide'),(DRAW,29,'Lock'),(DRAW,48,'Above rest')]),
        ('Triple counter','FIXED CAMERA     /     THREE THRUSTS',
         [(COUNTER,7,'Load'),(COUNTER,11,'Jab'),(COUNTER,24,'Rising point'),
          (COUNTER,38,'Brace'),(COUNTER,43,'Full lunge')]),
        ('Brace + return','POWER GUARD     /     SHEATHE RETRACT',
         [(GUARD,16,'Power guard'),(STOW,6,'Lift'),(STOW,19,'Release'),(STOW,30,'Retract'),(STOW,54,'Carry')])]
    for row,(title,note,frames) in enumerate(rows):
        top=225+row*709
        panel(page,(68,top,3704,0),row+1,title,note)
        poses=[st.scene.collect_quads(c,f/FPS) for c,f,_ in frames]
        fixed=np.vstack([a[1] for a in poses]) if row==1 else None
        for i,((c,f,caption),(q,pts)) in enumerate(zip(frames,poses)):
            x=68+i*746
            if row==1: eye=[1.4,.2,.68]
            elif c==GUARD or (c==STOW and f<=6) or (c==DRAW and f==48): eye=[1.08,.29,.63]
            else: eye=[.057,.08,1]
            spec=dict(view=eye,t=f/FPS,res=(1080,810),margin=1.065,ortho=True)
            frame=fast.rasterize_scene(st.scene,q,pts,spec,bg_rgb=(194,201,207),fixed_pts=fixed)
            page.paste(frame.resize((720,540),Image.Resampling.LANCZOS),(x,top+75))
            label(page,x,top+651,f'F{f:02}',27,RUST)
            label(page,x+95,top+651,caption,33,INK,'label')
            slide=fast.eval_channel(st.scene.clips[c][SLIDE]['position'],f/FPS,None)[1]
            label(page,x+718,top+651,f'{60+slide:.1f} BB',25,SLATE,'mono','rm')
    page.save(PREVIEW/'morph_strip.png')


def channels(st):
    page=board((3160,2410),'SURFACE MAPS','704 PX     /     4 PX PER BB     /     2 PX PADDING')
    slots=[('albedo','Albedo','sRGB'),('normal','Normal','OPENGL  +Y'),
           ('height','Height','LINEAR'),('mer','MER','METAL  /  EMISSION  /  ROUGH'),
           ('roughness','Roughness','LINEAR'),('metallic','Metallic','LINEAR'),
           ('emissive','Emission','sRGB'),('detail','Engraved die','PBR')]
    for i,(k,title,tag) in enumerate(slots):
        x=68+774*(i%4)
        y=220+818*(i//4)
        panel(page,(x,y,N,0),i+1,title,tag)
        if k=='detail':
            page.paste('#8c97a4',(x,y+74,x+N,y+74+N))
            paste(page,(x,y+74),st.shot((N,N),root=SHIELD,eye=(.43,.01,1),margin=1.6,
                  crop=lambda p: np.linalg.norm(p-[-1.2,18.2,.5])<1.1))
        else:
            page.paste(Image.fromarray(st.maps[k]).convert('RGB'),(x,y+74))
    panel(page,(68,1856,3026,0),9,'Emission cycle','10 FPS    /    0.8 S    /    THIRD SHIELD SEAL')
    face=next(e for e in st.scene.elements.values() if e['name']=='row_3_R_engraving')
    clip=region(face['faces']['south']['uv'])
    for f,a in enumerate(st.maps['emissive_anim'].reshape(8,N,N,3)):
        x=68+384*f
        patch=Image.fromarray(a[clip]).resize((336,336),Image.Resampling.NEAREST)
        page.paste(patch,(x,1950))
        label(page,x+168,2334,f'{f/10:.1f} s',27,SLATE,'mono','mm')
    page.save(PREVIEW/'pbr_channels_sheet.png')


def documentation(report):
    stats=report['motion']
    paths=[variant(e).relative_to(ROOT).as_posix() for e in RAMPS]
    manifest=dict(id='22',folder=ROOT.name,name_en='Aether Pike',name_zh='巨戟龙长枪',
        monster='Gogmazios',weapon_class='Lance',family='Wave_A_Gogmazios',version='v3',
        status='completed',w1_blind_audit_score=9.7,blind_audit_score=None,
        cubes=report['cubes'],bones=report['bones'],meshes=report['meshes'],
        bbmodel=MODEL.relative_to(ROOT).as_posix(),bbmodel_sha256=hashlib.sha256(MODEL.read_bytes()).hexdigest(),
        primary_element=PRIMARY,variant_elements=list(RAMPS),variant_bbmodels=paths,
        variant_texture_dirs=[directory(e).relative_to(ROOT).as_posix() for e in RAMPS],
        animations=list(stats['frames']),fps=FPS,animation_end_frames=stats['frames'],
        shaft_travel_bb=12,resolution=dict(width=N,height=N),texture_channels=list(ink.CHANNELS),
        packed_texture='Textures/mer.png',flipbook=dict(path='Textures/emissive_anim.png',frames=8,fps=10),
        audit='Preview/deai_metrics.json',previews=['Preview/'+s+'.png' for s in
            ('pbr_hero','showcase_sheet','morph_strip','pbr_channels_sheet','element_variants_sheet')])
    (ROOT/'weapon.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
    finishes='\n'.join(f'| [{e}]({p}) | [Maps](Textures/Variants/{e}/) | {report["element_chassis_diffs"][e]} |'
                       for e,p in zip(RAMPS,paths))
    text=f"""# 22 · Aether Pike / 巨戟龙长枪

Monster Hunter Wilds TU4 · Gogma Artian lance and tower shield · V3

[Open Fire Blast](Model/Gogmazios_Lance.bbmodel) · [Showcase and rear grip](Preview/showcase_sheet.png) · [Motion](Preview/morph_strip.png) · [Five finishes](Preview/element_variants_sheet.png) · [Surface maps](Preview/pbr_channels_sheet.png) · [Audit](Preview/deai_metrics.json)

![Aether Pike at extension lock](Preview/pbr_hero.png)

## Playback

Open any standalone project in Blockbench Free and choose **Animate**. The grip pivots are on `shield_root` and `lance_root`. The shield faces +Z. Panels 03 and 04 of the showcase show the transverse handgrip and two buckled forearm cuffs from behind. The upper right saddle supports the lance during guard and all three counters.

| Clip | Frames at 24 fps | Action |
|---|---|---|
| `sheathed_back` | 0–72 | A three-second carry loop with the lance tucked to 48 BB. |
| `unsheathe_extend` | 0–60 | Clear the shoulder, extend from F17 to F29, kick back at F31, then lower into the rest. |
| `power_guard` | 0–48 | Brace forward at F16, take the load and return to the guard loop. |
| `triple_counter_thrust` | 0–72 | Jab at F11, rise at F24 and commit to a longer lunge at F43. Recover to guard. |
| `sheathe_retract` | 0–54 | Lift clear, withdraw the tube from F23 to F36 and return to carry. |

The 12 BB stroke is local Y translation on `telescoping_shaft`. The receiver overlaps the moving tube by 1.25 BB at full reach. Grip, cage and lower chain remain together. The 13 checked clip boundaries have {stats['max_join_bb']:.1f} BB maximum corner displacement. Across {stats['saddle_contact_frames']} sampled guard and thrust frames, the largest distance between the lowest shaft edge and the saddle plane is {stats['max_saddle_error_bb']:.3g} BB.

## Finishes

The primary project and the [root maps](Textures/) use Fire Blast. Each project embeds both material groups. Enable animated textures for the eight-frame cycle at 10 fps. The shield spikes, engraved shield and ring seals, and guard teeth breathe together. The blade grooves stay dim and steady. Ice Cyan follows the cyan glow in the supplied views.

| Project | Textures | Changed pixels outside the emission mask |
|---|---|---:|
{finishes}

The comparison covers all eight saved PNGs per finish, including the full animation strip and padding. Geometry, animation, UVs, normal, height, roughness and metallic response are shared. Only the colour of lit texels and their emission change.

## Surface construction

The approved [W1 silhouette](Preview/w1_silhouette_sheet.png) has {report['cubes']} cubes, {report['bones']} bones and no meshes. Each pair of raised W1 marks became a flush iron bezel and cut inscription. Layered indigo plates carry lengthwise grain and painted shadow at their overlaps. Oil darkens the cross-wrapped cage and lower links. The edge facets use cold dark steel, and diagonal charred leather wraps the handgrips and cuffs.

The {N} × {N} atlases use 4 px per BB rounded to the nearest whole texel and 2 px of edge extension per side. Albedo and emission are sRGB. Normal uses OpenGL +Y and derives from local height. The packed MER image stores metallic in red, peak emission in green and roughness in blue. The external emission strip stacks eight RGB frames vertically. Embedded animated colour keeps unlit iron opaque and applies Blockbench fullbright alpha only to the lit strokes.

The saved maps passed the supplied De-AI checks on {report['faces']:,} unique faces. Quiet coverage is {report['quiet_pct']:.3f}% of unlit texels, with a minimum of {report['min_face_quiet_pct']:.3f}% per face containing unlit texels. No UV overlap, checkerboards, orphan pixels or dark-pixel emission were detected.

## Rebuild

Run `python3 Source/build_gogmazios_lance_v3.py` with NumPy and Pillow installed. The builder reads [the W1 model](Model/Gogmazios_Lance_W1.bbmodel) and the supplied modules in `_inputs/`. Use `--export` for models, maps, measurements and documentation or `--preview` to regenerate the five PNG proofs from existing outputs. The previews use the supplied CPU renderers. Native editor playback and a W2 art-director score have not been verified here.
"""
    (ROOT/'README.md').write_text(text,encoding='utf-8')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    choice=parser.add_mutually_exclusive_group()
    choice.add_argument('--export',action='store_true',help='Write models, maps, metrics and documentation')
    choice.add_argument('--preview',action='store_true',help='Render the exported models only')
    args=parser.parse_args()
    if not args.preview:
        documentation(export())
    if not args.export:
        st=Studio()
        hero(st)
        showcase(st)
        sequence(st)
        channels(st)
        elements()


if __name__=='__main__':
    main()
