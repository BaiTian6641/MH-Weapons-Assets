#!/usr/bin/python3
"""Ostrak Oblivion / W2. Build from the signed-off Free model with NumPy and Pillow."""
import base64
import json
import math
import sys
import uuid
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT/'_inputs'))
import deai_mc_tex as ink
import preview_bbmodel_fast as bb
import preview_pbr as ggx

MODEL = ROOT/'Model/Gogmazios_GS.bbmodel'
W1 = ROOT/'Model/Gogmazios_GS_W1.bbmodel'
TEX, PRE = ROOT/'Textures', ROOT/'Preview'
IRON, STONE, HIDE, GOLD, FIRE = 'oiled_iron','abyss_indigo','charred_leather','tarnished_gold','furnace_ember'
BACK, IDLE, RISE, HIT, PULSE = ('sheathed_back','dormant_idle','charge_unseal_l1_to_l3',
                                 'tcs_monolith_slam','level3_unsealed_loop')
SIZE, PAD = 1024, 2
FPS = 24
MATERIAL = 'Ostrak | blackened iron'
CTRL = 'groove_heat'
DARK = (0.,0.,0.)


def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'tass/ostrak/final/'+key))


def parents(m):
    names = {g['uuid']:g['name'] for g in m['groups']}
    def visit(nodes, group=None):
        for n in nodes:
            if isinstance(n,str):
                yield n, group
            else:
                yield from visit(n['children'],names[n['uuid']])
    return dict(visit(m['outliner']))


def coordinates(e, side, w, h):
    # Pixel centres in bind space, shared across the turned bevels.
    low, high, p = (np.array(e[q]) for q in ['from','to','origin'])
    ids = bb.FACES[side]
    def corner(k):
        return np.where(k & np.array([1,2,4]),high,low)
    a, b, c = map(corner,ids[:3])
    v,u = np.indices((h,w),dtype=float)
    points = a+(b-a)*((u+.5)/w)[...,None]+(c-a)*((v+.5)/h)[...,None]
    return np.moveaxis((points-p)@bb.matrix_zyx(*e['rotation']).T+p,-1,0)


def mask(w,h,paths):
    """Filled cut shapes. Coordinates are in the local design grid of each motif."""
    im = Image.new('L',(w,h))
    draw = ImageDraw.Draw(im)
    for path in paths:
        draw.polygon(path,fill=255)
    return np.asarray(im)>0


# Each ductus is built from individual chisel cuts. The shoulder of the cut
# is broad, with the trailing stroke one half as wide. No font or rune grid.
CUTS = [
 [[(0,1),(9,0),(7,3),(4,4),(3,10),(1,12),(1,4)],[(5,6),(9,4),(8,9),(5,11)]],
 [[(0,0),(4,2),(9,1),(8,4),(1,5)],[(2,6),(5,6),(9,11),(5,11),(0,9)]],
 [[(0,2),(8,0),(9,4),(4,10),(1,12),(5,4),(1,5)]],
 [[(1,0),(4,2),(4,7),(8,5),(9,8),(0,12)],[(6,0),(9,0),(8,3),(6,3)]],
 [[(0,1),(3,1),(4,6),(7,6),(8,0),(10,1),(9,9),(4,9),(1,12)]],
 [[(0,8),(4,1),(8,0),(5,5),(9,7),(8,11),(4,8),(0,11)]],
 [[(0,0),(8,1),(9,4),(3,4),(2,6),(8,7),(7,10),(1,10)]],
 [[(0,2),(5,0),(3,7),(8,5),(6,12),(4,9),(0,10)]],
 [[(0,3),(3,0),(9,1),(8,6),(5,4)],[(1,5),(3,6),(4,8),(9,8),(6,12),(0,10)]],
 [[(1,0),(6,1),(9,5),(5,5),(3,3),(3,10),(0,12)],[(6,7),(9,6),(9,10),(6,11)]],
 [[(0,1),(9,0),(7,3),(4,3),(9,9),(8,12),(1,6)]],
 [[(0,9),(2,4),(6,3),(7,0),(10,0),(9,7),(4,7),(2,11)]],
 [[(0,1),(3,0),(5,4),(9,2),(9,6),(5,7),(5,11),(2,12)]],
 [[(0,0),(9,0),(7,3),(1,4)],[(2,6),(8,5),(9,11),(6,12),(6,8),(1,10)]],
 [[(0,0),(5,2),(1,7)],[(3,9),(9,1),(9,10),(6,8),(5,12)]],
 [[(0,5),(4,1),(9,1),(6,4),(3,6),(8,7),(8,10),(0,11)]],
]
VERSES = [
 (3.36,[3,0,11,6,2]), (4.05,[9,7,10,4,1,12]),
 (4.75,[1,13,12,5,8,14,3]), (5.36,[7,6,0,15,11,9,4,10]),
 (5.26,[12,2,8,3,14,6,5,11]), (4.86,[4,15,6,1,7,10,13]),
 (4.13,[8,9,11,2,12,0]), (3.46,[5,1,13,3,6])]
# Opposed triangles with an open centre and the separate lower return.
SEAL = [[(0,2),(14,0),(14,4),(6,5),(11,11),(9,15)],
        [(17,0),(31,2),(22,15),(20,11),(25,5),(17,4)],
        [(7,20),(15,10),(24,20),(19,20),(15,16),(11,20)],
        [(12,6),(19,6),(16,10)]]


def script(e, w,h):
    out = Image.new('L',(w*4,h*4))
    pen = ImageDraw.Draw(out)
    def centre(y):
        return (e['to'][1]-y)*h/(e['to'][1]-e['from'][1])
    def stamp(paths, x,y, width,height, sw,sh):
        for path in paths:
            pen.polygon([(round(4*(x+(u/sw-.5)*width)),round(4*(y+(v/sh-.5)*height)))
                         for u,v in path],fill=255)
    for i,(width,verse) in enumerate(VERSES):
        pitch = width*w/6.48/len(verse)
        for j,sign in enumerate(verse):
            x = w*.5+(j+.5-.5*len(verse))*pitch
            stamp(CUTS[sign],x,centre(21.6+(3.5-i)*1.25),pitch-2,13,10,12)
    for y in [28.14,15.06]:
        stamp(SEAL,w*.5,centre(y),32,21,31,20)
    return np.asarray(out.resize((w,h),Image.Resampling.BOX))>168


def laid_stone(b, x, y):
    # Long folds change direction around the lower lock. Broad quiet bands
    # share their contours across the arch, the flanks and the face.
    x = np.floor(x*4)/4
    y = np.floor(y*4)/4
    b.tone.fill(2)
    b.height.fill(127)
    def stroke(path, band, color, dh=0):
        dist = np.full(x.shape,100.)
        for (a,c),(d,f) in zip(path,path[1:]):
            u,v = d-a,f-c
            t = ((x-a)*u+(y-c)*v)/(u*u+v*v)
            t = np.clip(t,0,1)
            dist = np.minimum(dist, np.hypot(x-a-t*u,y-c-t*v))
        b.dab(dist<band,color,127+dh)
    fold = [(-5,2),(-1.5,5),(1.1,9),(1.6,11),(.6,13.1),(-2,14.9),(-3.7,18),(-5,24)]
    stroke(fold,1.48,1,-1)
    stroke(fold,1.03,2)
    stroke(fold,.52,3,1)
    stroke(fold,.29,2)
    stroke([(-3,5),(-1,8),(-.3,10.3),(-1.7,12.6),(-4,14)],.48,1,-1)
    stroke([(4,7),(3.3,11),(3.8,14),(5,16)],1.3,1)
    stroke([(-4,19),(-2.75,22),(-2.95,25),(-4,28)],.68,1)
    stroke([(4,15),(2.5,19),(2,24),(2.75,27),(5,30)],.61,1,-1)
    stroke([(6,26),(2.6,31),(-1.2,34),(-2,37),(-1.4,39),(1.4,39.8),(3,38),(3.9,34)],1.24,1,-1)
    stroke([(5,28),(.5,33),(-1.7,36),(-1.3,38.5),(.7,39),(1.9,37.6),(1.4,36)],.52,2)
    stroke([(-4,34),(-3,38.7),(-1.9,40.5),(1.2,41.75),(4.3,40.8)],.58,3,1)
    stroke([(-4,33),(-3.3,39),(-2,41),(1,42),(3,42)],.24,2)
    stroke([(4,37),(3,34),(1,33),(0,31.8)],.33,3)
    stroke([(-5,28),(-2,30),(-1,32)],.32,1)


def iron(b,group,name,side,n):
    h,w = b.h,b.w
    chain = group.endswith('_bonds') or group=='bail'
    crown = group.startswith('crown_T')
    lock = group.endswith('_locks')
    lit = side in ('up','south','north','west')
    broad = side in ('south','north')
    outer = name in ('front_chamfer','back_chamfer','descending_cut','talon','edge')
    b.tone.fill(2 if lit else 1)
    if chain:
        # Worn bridge, dark return. Even the narrowest link has a legible strike.
        b.tone.fill(3 if lit else 2)
        if min(w,h)>1:
            b.dab((b.x==0 if w<h else b.y==0),4 if lit else 3,130)
        b.dab((b.v>.69) if h>w else (b.u>.73),2 if lit else 1,126)
        if max(w,h)>=6 and lit:
            b.dab((b.x==0)&(b.v<.34) if h>w else (b.y==0)&(b.u<.33),5,132)
        return
    if crown and name=='foot':
        b.dab((b.y==0)&(b.u<.74),3,130)
        return
    if min(w,h)<2:
        if lit and max(w,h)>=4:
            b.dab((b.u<.37) if w>h else (b.v<.37),3,130)
        return
    u,v = b.u,b.v
    if group.startswith('west') or side=='north':
        u = 1-u
    if outer and broad:
        b.tone.fill(3)
    if name in ('key_key','heel_key','right_key','left_key','recessed_witness'):
        b.tone.fill(1)
    if h>=3*w:
        # The light comes and goes on the long forged bevels. Short nicks
        # break the grain only where the rail faces out.
        b.dab((u>.7)&(v>.14),1 if not outer else 2,126)
        b.dab((v+.065*u<.13)|(v-.07*u>.84),1 if not outer else 2,126)
        b.dab((u<.3)&(v<.78),3 if not outer else 4,130)
        bands = [(0.075,.22),(.29,.32),(.64,.75),(.79,.82)]
        for lo,hi in bands:
            b.dab((u<=.55/w)&(v>lo)&(v<hi),4 if lit else 3,132)
        if h>25 and w>=4:
            for start,run,extent in [(.23, .13,.55),(.54,.045,.31),(.77,.11,.59)]:
                lobe = (v>start-.025*u)&(v<start+run*(1-u))
                b.dab(lobe&(u<extent),3,129)
            b.dab((u<=.55/w)&(v>.33)&(v<.395),5 if lit else 3,132)
    else:
        b.dab(v+.33*u>1.04,1 if lit else 0,125)
        b.dab((u+.42*v<.55)&(v<.56),3 if lit else 2,129)
        if not lock or not broad:
            b.dab((b.y==0)&(u<.86),4 if lit else 3,131)
            if lit and w>=5:
                b.dab((b.y==0)&(u<.38),4 if crown else 5,132)
        if w>=7 and h>=4:
            b.dab((u+.24*v>.65)&(u+.24*v<.88)&(v<.63),3 if lit else 2,129)
            b.dab((b.x==w-1)&(v>.65),0,124)
        if lock and min(w,h)>=7:
            b.dab((v<.12)&(u<.78),4,131)
            b.dab((u>.87)&(v>.39),1,125)
        if crown:
            b.dab((v>.56)&(u>.45),1,126)
    if group=='stepped_arch' and broad:
        # The W1 arch stones meet in a common plane. Both sides of each
        # mitre share the same resting pigment and height across the joint.
        b.height.fill(127)
        if name.startswith('deep_soffit'):
            b.tone.fill(1)
        else:
            b.tone.fill(2)
            centre=(u>.27)&(u<.73)
            b.dab(centre&(v<.34),3,128)
            b.dab(centre&(v<.17)&(u<.61),4,129)
            b.dab(centre&(v>.72),1,126)


def leather(b):
    b.tone.fill(2)
    b.dab(b.v+.24*b.u>.97,1,125)
    b.dab((b.v+.33*b.u<.44)&(b.u<.76),3,130)
    b.dab((b.u>.67)&(b.v>.56),1,124)
    b.dab((b.x==0)&(b.v<.53),2,129)


def rim_grooves(b, xyz):
    # Three interrupted concentric cuts on the east cuff. The same centre
    # is projected onto the cheeks, through-pin and its raised square jaw.
    x,y,z=xyz
    r=np.hypot(x-5.72,y-21.6)
    b.tone[:]=2
    for radius in (1.04,1.79,2.47):
        b.dab((r>=radius-.02)&(r<radius+.18),1,121)
        b.dab((r>=radius+.18)&(r<radius+.28),4,131)


def paint_face(e, side, g, n):
    name = e['name']
    x,y,z = np.subtract(e['to'],e['from'])
    u,v = (x,z) if side in ('up','down') else (z,y) if side in ('east','west') else (x,y)
    broad = side in ('south','north')
    tablet = name=='through_stone' and broad
    seal = g.endswith('_locks') and side==('south' if g.startswith('obverse') else 'north')
    seal = seal and name.endswith('_key')
    ring = g=='east_shackle' and broad
    # Keep the 4 px/BB body grain and use fine local cuts on the inlays.
    density = 16 if tablet else 32 if seal else 12 if ring else 4
    w,h = [max(1,math.floor(q*density+.5)) for q in (u,v)]
    b=ink.Brush(w,h,side,n)
    mat=IRON
    if g=='indigo_tablet':
        mat=STONE
        xx,yy,_=coordinates(e,side,w,h)
        laid_stone(b,xx,yy)
    elif name in ('guard_pin','wire','butt_wire'):
        mat=GOLD
        b.tone.fill(3)
        b.dab((b.u<.42)&(b.v<.84),4,131)
        b.dab(b.u>.83,2,125)
    elif name.startswith('binding_'):
        mat=HIDE
        leather(b)
    else:
        iron(b,g,name,side,n)
        if ring:
            rim_grooves(b,coordinates(e,side,w,h))
    live=np.zeros((h,w),bool)
    if tablet:
        live=script(e,w,h)
    if seal:
        b.tone.fill(1)
        b.height.fill(127)
        design={'key_key':0,'left_key':10,'right_key':4,'heel_key':3}[name]
        live=mask(w,h,[[(round(2+a*(w-5)/10),round(3+d*(h-7)/12)) for a,d in cut]
                       for cut in CUTS[design]])
    # Make the groove edge a continuous recess before laying its gold leaf.
    if live.any():
        # Close diagonal joins before shading so each incised stroke is 4-connected.
        for row,col in zip(*np.nonzero(ink.checker(live))):
            live[row,col:col+2]=True
        expanded=np.asarray(Image.fromarray(live).convert('L').filter(ImageFilter.MaxFilter(3)))>0
        b.dab(expanded,0,123)
        # The warm and cool faces of a chisel mark meet in short plateaux.
        upper=live & ~np.roll(live,1,axis=0)
        gilt=np.where(upper,5,4)
        gilt[(b.x+2*b.y)//13%5==2]=3
        b.tone[live]=gilt[live]+16
        b.height[live]=120
    ink.cluster(b.tone,b.height)
    if live.any():
        for row,col in zip(*np.nonzero(ink.checker(b.tone>=16))):
            b.tone[row,col:col+2]=20
            b.height[row,col:col+2]=120
        ink.cluster(b.tone,b.height)
    live=b.tone>=16
    ink.cluster(b.height,b.height)
    # Paint substrate and inlay separately with the supplied material ramps.
    tone = np.where(live,1,b.tone).astype(np.uint8)
    base = ink.channels(mat,tone,b.height.copy())
    if not live.any():
        return base,live,None
    lay=b.tone.copy()
    lay[live]-=16
    color=base.maps['albedo']
    color[live,:3]=ink.RECIPES[GOLD].palette[lay[live]]
    # The complete normal is taken across the cut, never across UV neighbours.
    base.maps['height']=b.height
    base.maps['normal']=ink.normals(b.height)
    for channel,lo in [('roughness',116),('metallic',206)]:
        base.maps[channel][live]=lo
    return base,live,mat


def add_inlay_recipe(substrate):
    """The stock Tile.inlay flag means bright brass only. Register the actual
    oxidised composite as a separate material for the ten mixed faces.
    Per-pigment limits and the emission stencil are also checked below.
    """
    name=substrate+'_with_recessed_gold'
    body, gold = ink.RECIPES[substrate], ink.RECIPES[GOLD]
    def bounds(a,b):
        return min(a[0],b[0]), max(a[1],b[1])
    colors=body.colors+' '+' '.join(gold.colors.split()[3:6])
    ramp=np.vstack((body.palette,gold.palette[3:6]))
    limit=np.ptp(ramp @ [.2126,.7152,.0722])/2.55
    ink.RECIPES[name]=ink.Recipe(colors,bounds(body.roughness,gold.roughness),
                                 bounds(body.metallic,gold.metallic),limit+1.e-6,
                                 (*body.extra_steps,3,4,5))
    ink.EMISSIVES.add(name)
    return name


def finish_live(t, live, mat, obj):
    # Restrict emission to the exact recessed pigment, never the host face.
    colors=t.maps['albedo'][:,:,:3]
    for medium,selection in [(mat,~live),(GOLD,live)]:
        r=ink.RECIPES[medium]
        code=ink._rgb_key(colors[selection])
        lookup=code[:,None]==ink._rgb_key(r.palette)
        assert lookup.any(axis=1).all()
        for k in ('roughness','metallic'):
            a=t.maps[k][selection]
            lo,hi=getattr(r,k)
            assert lo<=a.min()<=a.max()<=hi
        lum=colors[selection]@[.2126,.7152,.0722]
        assert np.ptp(lum)/2.55<=r.limit
        if medium==mat:
            steps=r.steps[lookup.argmax(1)]
            assert (abs(steps-np.bincount(steps).argmax())<=1).sum()>=.5*live.size
    # White hot in the heart of the widest strokes, honey on the narrow cuts.
    core=np.asarray(Image.fromarray(live).convert('L').filter(ImageFilter.MinFilter(3)))>0
    for _ in range(4):
        core[ink.singles(core)]=False
        a,b=np.nonzero(ink.checker(core))
        core[a,b]=False
        core[a,b+1]=False
    t.material=add_inlay_recipe(mat)
    heat=ink.RECIPES[FIRE].palette[6].astype(int)
    t.maps['emissive'][live]=[210,141,49]
    t.maps['emissive'][core]=np.minimum(255,heat+[0,11,47])
    w,h=t.size
    if mat==STONE:
        y=(obj['to'][1]-(np.arange(h)+.5)*(obj['to'][1]-obj['from'][1])/h)
        cuts=np.array([15.06]+[21.6+(i-3.5)*1.25 for i in range(8)]+[28.14])
        levels=np.argmin(abs(y[:,None]-cuts),axis=1)+1
        order=(16+levels[:,None]*18)*live
    else:
        order=live*{'heel_key':16,'key_key':214,'left_key':232,'right_key':232}[obj['name']]
    return order.astype(np.uint8)


def layout(tiles):
    # Pack by decreasing height into shelves. Align padded ends in pairs
    # to avoid one-pixel slivers in the unused canvas.
    rows=[]
    uvs={}
    for k,t in sorted(tiles.items(),key=lambda item:(-item[1].size[1],-item[1].size[0])):
        w,h=t.size
        a,b=(w+1)//2*2+PAD*2+2,(h+1)//2*2+PAD*2+2
        row=next((q for q in rows if q[0]+a<=SIZE and q[2]>=b),None)
        if row is None:
            row=[0,sum(r[2] for r in rows),b]
            rows.append(row)
        x,y=row[0]+PAD,row[1]+PAD
        assert y+b-PAD<=SIZE
        row[0]+=a
        uvs[k]=[x,y,x+w,y+h]
    return uvs


BEAT=np.array([.85,.925,1.,.94,.865,.82,.81,.82])


def surfaces(model):
    groups=parents(model)
    tiles,orders,labels={}, {}, {}
    for i,obj in enumerate(model['elements']):
        g=groups[obj['uuid']]
        for side in obj['faces']:
            key=(i,side)
            t,live,mat=paint_face(obj,side,g,i)
            if mat:
                orders[key]=finish_live(t,live,mat,obj)
            tiles[key]=t
            labels[key]=(g,obj['name'],side)
    uvs=layout(tiles)
    fills=dict(albedo=(18,19,25,255),normal=(128,128,255),height=128,roughness=145,
               metallic=0, emissive=(0,0,0),groove_order=0)
    maps={c:np.full((SIZE,SIZE)+np.shape(value),value,np.uint8) for c,value in fills.items()}
    for k,t in tiles.items():
        i,side=k
        x,y,x1,y1=uvs[k]
        model['elements'][i]['faces'][side]=dict(uv=uvs[k],rotation=0,texture=0)
        for c,m in t.maps.items():
            pad=[(PAD,PAD+m.shape[0]%2),(PAD,PAD+m.shape[1]%2)]+[(0,0)]*(m.ndim-2)
            buf=np.pad(m,pad,mode='edge')
            maps[c][y-PAD:y-PAD+buf.shape[0],x-PAD:x-PAD+buf.shape[1]]=buf
        if k in orders:
            maps['groove_order'][y:y1,x:x1]=orders[k]
    mer=np.dstack([maps['metallic'],maps['emissive'].max(2),maps['roughness']])
    maps['mer']=mer
    maps['mer_dormant']=mer.copy()
    maps['mer_dormant'][:,:,1]=0
    maps['emissive_anim']=np.vstack([np.rint(maps['emissive']*v).astype(np.uint8) for v in BEAT])
    for name,pixels in maps.items():
        ink.save_channel(TEX/(name+'.png'),name,pixels)
    atlas={k:np.asarray(Image.open(TEX/(k+'.png'))) for k in maps}
    # Read all delivered islands and padding back from PNGs, including MER.
    audit=ink.audit_deai_textures(tiles,uvs=uvs,atlas={c:atlas[c] for c in (*ink.CHANNELS,'mer','mer_dormant','groove_order')})
    em=atlas['emissive']
    active=atlas['groove_order']>0
    pigment=ink._rgb_key(atlas['albedo'])
    gold=np.isin(pigment,ink._rgb_key(ink.RECIPES[GOLD].palette))
    assert np.all(gold[active]) and (atlas['height'][active]<=123).all()
    assert np.array_equal(active,em.any(2))
    assert np.array_equal(atlas['mer'],np.dstack([atlas['metallic'],em.max(2),atlas['roughness']]))
    assert not atlas['mer_dormant'][:,:,1].any()
    assert len(orders)==10
    for (i,side) in orders:
        x0,y0,x1,y1=uvs[i,side]
        assert np.array_equal(orders[i,side],atlas['groove_order'][y0:y1,x0:x1])
        if labels[i,side][0]=='indigo_tablet':
            bands=np.unique(orders[i,side])
            assert np.array_equal(bands[1:],np.arange(34,197,18))
    audit['texels_per_BB']=dict(body=4,tablet_broad=16,clasp_script=32,east_cuff_relief=12)
    audit['mixed_faces']='Oxidised gold in indigo and iron. Each pigment checked against its own recipe before compositing.'

    for k,(x,y,x1,y1) in uvs.items():
        if k not in orders:
            assert not em[y:y1,x:x1].any(),labels[k]
    assert ink.pixel_defects(atlas['emissive_anim'],'emissive')==(0,0)
    for frame in np.split(atlas['emissive_anim'],8):
        assert np.array_equal(frame.any(2),active)
        for k in orders:
            x,y,x1,y1=uvs[k]
            assert ink.pixel_defects(frame[y:y1,x:x1],'emissive')==(0,0)
    audit.update(emission_leaks=int((em.any(2)&~gold).sum()),groove_texels=int(active.sum()),
                 crown_emission=0,dormant_emission=0,flipbook_frames=8,flipbook_fps=10,
                 pad=PAD,anchored_glyph_faces=[list(labels[k]) for k in orders])
    print('Atlas',audit['atlas'],audit['faces'],'faces',audit['groove_texels'],'groove texels',flush=True)
    return atlas,audit


def textures(model):
    model['name']='Ostrak Oblivion | Gogmazios GS'
    model['model_identifier']='gogmazios_gs_ostrak'
    model['resolution']=dict(width=SIZE,height=SIZE)
    model['texture_groups']=[dict(name=MATERIAL,uuid=uid('material'),is_material=True),
                             dict(name='Unsealing | channels',uuid=uid('aux'),is_material=False)]
    ts=[]
    channels={'albedo':'color','normal':'normal','height':'height','mer_dormant':'mer'}
    for i,name in enumerate([*channels,'roughness','metallic','emissive','mer','emissive_anim','groove_order']):
        frames=8 if name=='emissive_anim' else 1
        raw=(TEX/(name+'.png')).read_bytes()
        ts.append(dict(name=name+'.png',uuid=uid('texture/'+name),id=str(i),internal=True,
                       visible=True,path='',file_format='png',width=SIZE,height=SIZE*frames,
                       uv_width=SIZE,uv_height=SIZE,group=uid('material' if name in channels else 'aux'),
                       pbr_channel=channels.get(name,'color'),fps=10,frame_time=2,frame_order_type='loop',
                       render_mode='emissive' if frames==8 else 'default',
                       source='data:image/png;base64,'+base64.b64encode(raw).decode()))
    model['textures']=ts


def rig(m):
    # All original nodes keep their rest transforms. Group the four sides
    # of each existing bail link under its own rigid pivot.
    def node_for(nodes,uuid):
        for item in nodes:
            if not isinstance(item,dict):
                continue
            if item['uuid']==uuid:
                return item
            found=node_for(item['children'],uuid)
            if found:
                return found
    bail=next(t for t in m['groups'] if t['name']=='bail')
    parent=node_for(m['outliner'],bail['uuid'])
    def bone(name,org,children,tree):
        n=dict(name=name,uuid=uid(name),origin=org,rotation=[0,0,0],visibility=True,
               export=True,locked=False,isOpen=False)
        m['groups'].append(n)
        tree.append(dict(uuid=n['uuid'],children=children))
    for j in range(10):
        prefix='bight_%02d'%(j+1)
        parts=[e for e in m['elements'] if e['name'].startswith(prefix+'_')]
        assert len(parts)==4
        ids=[e['uuid'] for e in parts]
        for i in ids:
            parent['children'].remove(i)
        center=np.mean([p['origin'] for p in parts],axis=0).round(6).tolist()
        bone(prefix,center,ids,parent['children'])
    # Empty, unparented native track. X is the rising front, Y intensity,
    # Z is the transition from amber to white. No geometry follows it.
    bone(CTRL,[0,0,0],[],m['outliner'])


def ease(keys,f):
    """Monotone Hermite interpolation through timed poses with true holds."""
    a=np.asarray(keys,dtype=float)
    x,y=a[:,0],a[:,1:]
    if f<=x[0]:
        return y[0]
    if f>=x[-1]:
        return y[-1]
    i=np.searchsorted(x,f,side='right')-1
    slopes=np.diff(y,axis=0)/np.diff(x)[:,None]
    def tangent(j):
        if not 0<j<len(x)-1:
            return 0
        l,r=slopes[j-1],slopes[j]
        return np.divide(2*l*r,l+r,out=np.zeros_like(l),where=l*r>0)
    d=x[i+1]-x[i]
    t=(f-x[i])/d
    return y[i]+(y[i+1]-y[i])*t*t*(3-2*t)+d*t*(1-t)*((1-t)*tangent(i)-t*tangent(i+1))


# frame, tilt, roll about blade, sweep, hand displacement XYZ, bail swing,
# travelling chain impulse, groove height, heat, white core
NEUTRAL=[0]*11
READY=[-7, -20, 43, -2, 3.6, .8, -22, 0, 1, 1, 1]
CHARGE=[
 [0,*NEUTRAL],
 [9, 2, 6,-13, 1.1,-2.1,.4, 7, .25, .02,0,0],
 [18, 3, 8,-16, 1.5,-2.5,.3, 16, .12, .17,.38,0],
 [28, 1, 3, 6, .1,-1,.2, 13,-.20, .36,.69,.08],
 [34, 1, 2, 4, .3,-1.4,.25, -2,.18, .38,.66,.09],
 [49,-1,-7,24,-1,1.2,.4, -8,-.16, .57,.73,.25],
 [57,-2,-8,26,-1.1,1.7,.46,-15,.08, .69,.81,.33],
 [62,-1,-7,24.5,-1,1.3,.47,-17,.05, .71,.76,.34],
 [78,-5,-14,38,-1.7,2.6,.60,-13,-.14, .91,.93,.67],
 [87,-7,-20,44,-2.1,3.8,.84,-25,.18, 1,1.10,1],
 [96,*READY]]
SLAM=[
 [0,*READY],
 [11,-12,-29,66,-3.3,5.1,1.3,-9,.18,1,1.02,1],
 [17,-14,-33,70,-3.7,5.9,1.6,-14,.06,1,1.05,1],
 [27,-10,-21,30,-.8,9.3,.55,-33,-.33,1,1.08,1],
 [32,-10,-21,30,-.8,9.3,.55,-19,.17,1,1.08,1],
 [35,-9,-20,27,-.55,9.1,.47,-16,.04,1,1.12,1],
 [38,-7,-16,12,.85,7.8,.25,-21,.21,1,1.14,1],
 [41,-3,-15,-26,3.4,4.2,.13,-28,.55,1,1.16,1],
 [43,-1,-16,-71,5.2,-.06,.1,-47,.74,1,1.18,1],
 [45, 0,-19,-128,6,-5.6,0,-81,1,1,1.33,1],
 [46, 0,-20,-130,6,-5.9,0,-112,.81,1,1.36,1],
 [48, 1,-23,-125.5,5.8,-5.35,0,-156,-.93,1,1.12,.95],
 [51, 2,-25,-116,5.6,-4.33,0,-169,-.67,1,.92,.70],
 [56, 1,-23,-124,5.7,-5.24,0,-122,.72,.97,.69,.45],
 [63, 0,-22,-120,5.3,-5.02,0,-145,-.34,.80,.43,.22],
 [70, 0,-18,-116,5.1,-4.8,0,-139,.19,.48,.28,.12],
 [82, 4, 4,-60,2.7,-2.2,.4,-65,-.3,.16,.11,0],
 [91,-1, 2, 2,-.2,.1,.1, 9,.16,0,0,0],
 [96,*NEUTRAL]]


def frame_pose(clip,f):
    a=f*math.tau/96
    s,c=math.sin(a), math.cos(a)
    if clip==BACK:
        state=[.22*s,180+.32*s,134+.21*s,0,16+.095*s,6,-172+.6*s,.025*s,0,0,0]
    elif clip==IDLE:
        sway=math.sin(2*a)
        state=[.33*s,.92*s,.81*s,.085*s,.21*s,0,6.3*sway,.11*sway,0,0,0]
    elif clip==PULSE:
        beat=math.sin(5*a)
        state=READY.copy()
        state[:3]=np.array(READY[:3])+[.15*math.sin(19*a),.24*math.sin(14*a),.16*math.sin(18*a)]
        state[4]+=.067*math.sin(15*a)
        state[6]+=2.1*math.sin(2*a)
        state[7]=.08*beat
        state[9]+=.067*beat
    else:
        state=ease(CHARGE if clip==RISE else SLAM,f)
    rx,ry,rz,x,y,z,swing,kick,tip,heat,white=state
    pose={'weapon':{'rotation':[rx,ry,rz],'position':[x,y,z]},
          'bail':{'rotation':[0,swing,0]},CTRL:{'position':[tip,heat,white]}}
    for j in range(10):
        # Both endpoints remain seated. Compression travels from the guard
        # along the bight in 3.5 frames and returns from the weighted heel.
        q=j/9
        env=math.sin(math.pi*q)
        if clip==HIT:
            wave=ease(SLAM,f-3.5*q)[7]
            echo=ease(SLAM,f-3.5*(2-q))[7]
            pressure=(wave*.77+echo*.23)*env*min(1.,(96-f)/6)**2
        else:
            pressure=kick*env*(1-.45*q)
        pose['bight_%02d'%(j+1)]=dict(position=[-.18*pressure,-.10*pressure,.64*pressure],
                                     rotation=[5.2*pressure*(1-2*q),10*pressure,3*pressure])
    # Compression at the shackles is confined to the face plane.
    for g in ('obverse_bonds','reverse_bonds'):
        pose[g]=dict(scale=[1-.024*heat,1+.004*heat,1])
    return pose


def animations(m):
    rig(m)
    m['animations']=[]
    gids={g['name']:g['uuid'] for g in m['groups']}
    for clip in [BACK,IDLE,RISE,HIT,PULSE]:
        animators={}
        frames=[frame_pose(clip,f) for f in range(97)]
        for bone,channels in frames[0].items():
            kfs=[]
            for channel in channels:
                path=np.array([p[bone][channel] for p in frames]).round(8)
                for f,xyz in enumerate(path):
                    if 0<f<96 and np.array_equal(xyz,path[f-1]) and np.array_equal(xyz,path[f+1]):
                        continue
                    values={axis:format(val,'.8f').rstrip('0').rstrip('.') if val else '0'
                            for axis,val in zip('xyz',xyz)}
                    kfs.append(dict(channel=channel,time=f/FPS,interpolation='linear',color=-1,
                                    uuid=uid(f'{clip}/{bone}/{channel}/{f}'), data_points=[values]))
            animators[gids[bone]]=dict(name=bone,type='bone',keyframes=kfs)
        m['animations'].append(dict(name=clip,uuid=uid(clip),length=4.0,snapping=FPS,
                                    loop='loop' if clip in (IDLE,BACK,PULSE) else 'hold',
                                    selected=False,override=False,animators=animators))


def output_model(m):
    textures(m)
    animations(m)
    MODEL.write_text(json.dumps(m,separators=(',',':'),ensure_ascii=False))
    return bb.BBScene(MODEL)


def controls(scene,clip,f):
    return bb.eval_channel(scene.clips[clip][CTRL]['position'],f/FPS,DARK)


def emission(scene,maps,clip,f):
    top, heat, white = controls(scene,clip,f)
    order=maps['groove_order'].astype(np.float32)
    k=math.floor(f*10/FPS)%8
    power=np.clip((top*278-order)/46,0,1)*heat
    color=maps['emissive_anim'][k*SIZE:(k+1)*SIZE].astype(np.float32)
    color*=np.array([1,.75+.25*white,.41+.59*white])
    return np.rint(np.minimum(color*power[...,None],255)).astype(np.uint8)


def verify(scene,audit,atlas):
    old=bb.BBScene(W1)
    assert len(scene.bb['elements'])==len(scene.elements)==389
    assert list(old.elements)==list(scene.elements)
    for key,e in scene.elements.items():
        assert all(e[k]==old.elements[key][k] for k in ('type','from','to','origin','rotation'))
    def points(sc,clip=None,f=0):
        return sc.collect_quads(clip,f/FPS)[1]
    # Compare in UUID order, independent of grouping.
    def ordered(sc):
        p=points(sc).reshape(-1,8,3)
        def leaves(nodes):
            for n in nodes:
                if isinstance(n,str):
                    yield n
                else:
                    yield from leaves(n['children'])
        keys=list(leaves(sc.bb['outliner']))
        assert len(set(keys))==len(keys)==389
        return p[np.argsort(keys)]
    drift=abs(ordered(old)-ordered(scene)).max()
    assert drift==0
    joins={}
    for a,b in [(BACK,BACK),(IDLE,IDLE),(IDLE,RISE),(RISE,PULSE),(PULSE,PULSE),
                (PULSE,HIT),(RISE,HIT),(HIT,IDLE)]:
        error=abs(points(scene,a,96)-points(scene,b,0)).max()
        for g,channels in scene.clips[a].items():
            for k,track in channels.items():
                left=bb.eval_channel(track,4.,DARK)
                right=bb.eval_channel(scene.clips[b][g][k],0.,DARK)
                error=max(error,abs(np.subtract(left,right)).max())
        assert np.array_equal(emission(scene,atlas,a,96),emission(scene,atlas,b,0))
        assert error<=1.e-6
        joins[a+' -> '+b]=float(error)
    for clip in (BACK,IDLE):
        assert all(not any(controls(scene,clip,f)) for f in range(97))
    audit.update(cubes=389,meshes=0,rest_max_delta_BB=float(drift),fps=FPS,joins=joins,
                 clips=list(scene.clips),max_boundary_error=max(joins.values()))
    (PRE/'deai_metrics.json').write_text(json.dumps(audit,indent=2)+'\n')
    print('Rest drift',drift,'max boundary error',max(joins.values()),flush=True)


def camera(yaw=0,pitch=0,roll=0):
    return bb.matrix_zyx(0,0,roll)@bb.matrix_zyx(pitch,0,0)@bb.matrix_zyx(0,-yaw,0)


def read_maps():
    return {file.stem:np.asarray(Image.open(file)) for file in TEX.glob('*.png')}


def shoot(scene, maps, size, clip=IDLE, f=0, angles=(0,0,0), centre=None, span=None, margin=1.06, aa=1.0):
    # All studio images come from the re-opened BB file. Keep UV and frame
    # evaluation in the supplied reader, and use the supplied GGX raster & BRDF.
    raw,_=scene.collect_quads(clip,f/FPS)
    mat=angles if isinstance(angles,np.ndarray) else camera(*angles)
    quads=[(verts@mat.T,uv,t) for verts,uv,t in raw]
    w,h=[round(v*aa) for v in size]
    eye=np.array([0.,0.,1.])
    projection,off=ggx.camera(eye,quads,w,h,margin)
    if centre is not None:
        projection=np.diag([h/span,-h/span,1])
        off=np.array([w/2,h/2,0])-np.asarray(centre)@mat.T@projection
    # Cull faces wholly outside the detail camera before sending to raster().
    boxes=np.stack([q[0] for q in quads])@projection+off
    inside=((boxes[:,:,:2].max(axis=1)>0)&(boxes[:,:,:2].min(axis=1)<[w,h])).all(axis=1)
    visible=[q for q,yes in zip(quads,inside) if yes]
    mask,hit=ggx.raster(visible,(projection,off),w,h)
    yy,xx=np.nonzero(mask)
    depth=np.full((h,w),-999,np.float32)
    depth[yy,xx]=hit[:,2]
    # A later finish may switch both the inlay pigment and its light.
    layers=maps(clip,f) if callable(maps) else {**maps,'emissive':emission(scene,maps,clip,f)}
    rgba=np.zeros((h,w,4),np.uint8)
    px=projection[0,0]
    for start in range(0,len(hit),240000):
        area=slice(start,start+240000)
        a=hit[area]
        y,x=yy[area],xx[area]
        # The reference scene's warm point lamp is kept far from the blade.
        light,lit=ggx.shade(quads,a,eye,layers,np.array([-550.,860.,380.]))
        nx,ny,nz=a[:,11:14].T
        occ=np.zeros(len(a),np.float32)
        border=np.zeros_like(occ)
        for j in range(8):
            angle=math.pi*j/4
            best=np.zeros_like(occ)
            for r in (.09,.31,.90):
                dx,dy=round(max(1,r*px)*math.cos(angle)),round(max(1,r*px)*math.sin(angle))
                dz=depth[(y+dy).clip(0,h-1),(x+dx).clip(0,w-1)]-a[:,2]
                d2=dz*dz+(dx*dx+dy*dy)/(px*px)
                dp=nx*(dx/px)-ny*(dy/px)+nz*dz
                best=np.maximum(best,(dp/np.sqrt(d2)-.03)/(1+.32*d2))
                if r==.09:
                    border+=np.maximum(0.,-.68*math.cos(angle)-.55*math.sin(angle))*(dz<-.17)
            occ+=best
        # Contact in the rail, and a broad cool grazing reflection. No bloom.
        shade=np.clip(1-.11*occ,.42,1)
        response=(light-lit*1.55)*shade[:,None]*[1.11,1.13,1.10]
        response+=border[:,None]*[.0022,.0031,.0042]
        # Compress the reflected high end on cold surfaces. Brass and
        # live pigment have their own highlight range.
        uv=a[:,3:5].astype(int)
        albedo=layers['albedo'][uv[:,1],uv[:,0],:3]
        cold=albedo[:,0]<=albedo[:,2]
        knee=np.maximum(0,response[cold]-.058)
        response[cold]=np.minimum(response[cold],.058)+.124*knee/(knee+.124)
        response+=lit*1.32
        excess=np.maximum(0,response-.57)
        response=np.minimum(.57,response)+.43*excess/(.43+excess)
        srgb=np.where(response<.0031308,12.92*response,1.055*np.maximum(response,0)**(1/2.4)-.055)
        rgba[y,x,:3]=np.clip(np.rint(255*srgb),0,255)
        rgba[y,x,3]=255
    plate=Image.fromarray(rgba)
    return plate if aa==1 else plate.resize(size,Image.Resampling.LANCZOS)


def background(size,hero=False):
    y,x=np.mgrid[0:240,0:240].astype(np.float32)/239
    if hero:
        field=np.exp(-2.85*((x-.52)**2+(.95*y-.39)**2))
        band=np.exp(-((x+.64*y-.87)/.28)**2)
        c=[12,15,22]+field[...,None]*[62,69,77]+band[...,None]*[39,44,50]
        c+=np.exp(-((x-.83)**2+(y-.07)**2)/.062)[...,None]*[38,29,18]
    else:
        field=np.exp(-2.4*((x-.50)**2+.52*(y-.30)**2))
        c=[113,122,132]+field[...,None]*[59,57,55]-y[...,None]*14
    return Image.fromarray(c.astype(np.uint8)).resize(size,Image.Resampling.BICUBIC)


def mount(card,cutout,shadow=1):
    if shadow:
        alpha=cutout.getchannel('A').filter(ImageFilter.GaussianBlur(19*shadow))
        shade=Image.new('RGB',cutout.size,(11,16,25))
        card.paste(shade,(round(12*shadow),round(23*shadow)),alpha.point(lambda a:.24*a))
    card.paste(cutout,(0,0),cutout)
    return card


INK='#19212e'
PAPER='#ece9e1'
GILT='#ceaa6d'


def label(img,pt,txt,size,fill=PAPER,kind='DIN',anchor='lm'):
    files={'DIN':['DIN Alternate Bold.ttf','DejaVuSans-Bold.ttf'],
           'serif':['Baskerville.ttc','DejaVuSerif.ttf'],
           'body':['Arial.ttf','DejaVuSans.ttf']}
    for name in files[kind]:
        try:
            file=Path('/System/Library/Fonts/Supplemental')/name
            font=ImageFont.truetype(str(file) if file.exists() else name,size)
            break
        except OSError:
            font=None
    ImageDraw.Draw(img).text(pt,txt,font=font,fill=fill,anchor=anchor)


def header(im,subtitle):
    w=im.width
    label(im,(50,87),'16',58,GILT)
    ImageDraw.Draw(im).line((161,47,161,127),'#66727c',2)
    label(im,(213,90),'OSTRAK OBLIVION',83,PAPER,'serif')
    label(im,(1120,90),'GOGMAZIOS    /    GREAT SWORD',39,'#a4afbc')
    label(im,(w-52,89),subtitle,40,GILT,anchor='rm')


def caption(im,x,y,num,txt):
    label(im,(x,y),num,36,GILT)
    label(im,(x+65,y),txt,36)


def figure(card):
    # A muted backing only, not part of the exported weapon.
    w,h=card.size
    pen=ImageDraw.Draw(card,'RGBA')
    def slab(x,y,dx,dy,a):
        x,y,dx,dy=x*w,y*h,dx*w,dy*h
        pen.rectangle((x,y,x+dx,y+dy),(19,27,42,a))
        pen.rectangle((x+.85*dx,y,x+dx,y+dy),(25,28,39,17))
        pen.rectangle((x,y+.86*dy,x+dx,y+dy),(25,28,39,22))
    slab(.407,.06,.18,.211,60)
    slab(.369,.28,.26,.39,74)
    slab(.368,.65,.262,.04,65)
    for x in [.37,.504]:
        slab(x,.69,.127,.31,65)
    for x in [.24,.64]:
        slab(x,.29,.12,.363,60)
        slab(x-.01,.279,.14,.103,42)
        slab(x-.01,.54,.14,.09,35)


def hero(scene,m):
    size=(2380,3320)
    image=background(size,True)
    obj=shoot(scene,m,size,IDLE,0,(26,10,-27.5),margin=1.105,aa=1.16)
    mount(image,obj,2.1)
    pen=ImageDraw.Draw(image)
    label(image,(134,190),'16    /    GOGMAZIOS',45,GILT)
    pen.line((134,269,685,269),'#907755',3)
    label(image,(123,398),'OSTRAK',134,PAPER,'serif')
    label(image,(123,539),'OBLIVION',134,PAPER,'serif')
    label(image,(135,684),'G R E A T    S W O R D',39,'#c4cdd6')
    image.save(PRE/'pbr_hero.png')
    print('Hero saved',flush=True)


def showcase(scene,m):
    sheet=Image.new('RGB',(4760,3030),INK)
    header(sheet,'STUDIO    /    SEALED AND UNSEALED')
    def put(x,y,w,h,carry=False,**kw):
        bg=background((w,h))
        if carry:
            figure(bg)
        sheet.paste(mount(bg,shoot(scene,m,(w,h),aa=1.2,**kw)),(x,y))
    for x,w,i,name in [(45,645,1,'DORMANT   +Z'),(706,645,2,'DORMANT   −Z'),(1367,1030,3,'LEVEL III   /   UNSEALED'),
                       (2413,1246,4,'SHEATHED   /   BACK CARRY'),(3675,1040,6,'CROWN   /   RICASSO   /   HILT')]:
        caption(sheet,x,222,f'{i:02}',name)
    put(45,277,645,2708)
    put(706,277,645,2708,angles=(180,0,0))
    put(1367,277,1030,2708,clip=PULSE,f=5,angles=(-4,1,-55))
    put(2413,277,1246,1048,carry=True,clip=BACK,margin=1.08)
    caption(sheet,2413,1389,'05','EIGHT VERSES   /   EAST CUFF')
    put(2413,1451,1246,1534,centre=(0,21.6,0),span=26.95,angles=(8,3,0))
    put(3675,277,1040,787,centre=(0,42.0,0),span=12.6,angles=(-12,15,0))
    put(3675,1080,1040,812,centre=(.76,1.21,0),span=14.7,angles=(-12,-6,0))
    put(3675,1908,1040,1077,centre=(-1.0,-9.36,0),span=22.7,angles=(-23,11,-26))
    sheet.save(PRE/'showcase_sheet.png')
    print('Studio views saved',flush=True)


def follow(scene,clip,f,p):
    channels=scene.clips[clip]['weapon']
    rot=bb.matrix_zyx(*bb.eval_channel(channels['rotation'],f/FPS,DARK))
    move=np.array(bb.eval_channel(channels['position'],f/FPS,DARK))
    pivot=np.array([0,-6,0])
    return pivot+move+rot@(np.asarray(p)-pivot),rot.T


def progression(scene,m):
    image=Image.new('RGB',(4632,1800),INK)
    header(image,'UNSEALING    /    24 FPS')
    frames=[(BACK,0,'SHEATHED'),(IDLE,0,'DORMANT'),(RISE,28,'CHARGE I'),(RISE,57,'CHARGE II'),
            (PULSE,5,'LEVEL III'),(HIT,47,'SLAM   /   REBOUND')]
    for i,(clip,f,title) in enumerate(frames):
        x=46+759*i
        caption(image,x,226,'0'+str(i+1),title)
        label(image,(x+686,226),'F%02d'%f,30,'#9faeba',anchor='rm')
        size=(744,894)
        plate=background(size)
        if clip==BACK:
            figure(plate)
        mount(plate,shoot(scene,m,size,clip,f,aa=1.36,margin=1.085))
        image.paste(plate,(x,278))
        size=(744,562)
        plate=background(size)
        # Match the field of view of the diamond in all five states.
        # The final detail follows the moving iron bight instead.
        at,undo=follow(scene,clip,f,[0,21.6,0] if i<5 else [-1,-9.35,0])
        if i<5:
            cam=camera(0,0,-90)@undo
            height=13.45
        else:
            cam=camera(15,-15,65)@undo
            height=16.9
        plate=mount(plate,shoot(scene,m,size,clip,f,cam,at,height,aa=1.35),.55)
        image.paste(plate,(x,1190))
    image.save(PRE/'morph_strip.png')
    print('Pose strip saved',flush=True)


def diagnostic(scene,m):
    sheet=Image.new('RGB',(4428,2718),INK)
    header(sheet,'MATERIALS    /    1024 × 1024')
    q,_=scene.collect_quads(IDLE,0)
    size=(396,1024)
    matrix=np.diag([38.,-38.,1.])
    shift=np.array([198,512,0])-np.array([0,21.6,0])@matrix
    corners = np.stack([q0[0] for q0 in q])@matrix+shift
    in_frame=((corners[:,:,:2].max(1)>0)&(corners[:,:,:2].min(1)<size)).all(1)
    selected=[face for face,visible in zip(q,in_frame) if visible]
    hit,frag=ggx.raster(selected,(matrix,shift),*size)
    u,v=frag[:,3:5].astype(int).T
    for n,c in enumerate(ink.CHANNELS):
        x=45+n%3*1450
        y=264+n//3*1168
        caption(sheet,x,y-48,'0'+str(n+1),c.upper())
        label(sheet,(x+1419,y-48),'ATLAS    /    FACE',28,'#acb5c0',anchor='rm')
        a=m[c]
        sheet.paste(Image.fromarray(a).convert('RGB'),(x,y))
        layer=np.zeros((1024,396)+a.shape[2:],np.uint8)
        layer[hit]=a[v,u]
        sheet.paste(Image.fromarray(layer).convert('RGB'),(x+1034,y))
    label(sheet,(48,2584),'MER',36,GILT)
    label(sheet,(155,2584),'R   Metallic         G   Peak emission         B   Roughness',35)
    label(sheet,(48,2653),'The emissive plate shows the peak mask. Carry and idle use zero emission.',32,'#adb9c5','body')
    label(sheet,(4382,2619),'8 FRAMES     /     10 FPS',40,GILT,anchor='rm')
    sheet.save(PRE/'pbr_channels_sheet.png')
    print('PBR channels saved',flush=True)


def previews(scene,m):
    hero(scene,m)
    showcase(scene,m)
    progression(scene,m)
    diagnostic(scene,m)


def main():
    TEX.mkdir(exist_ok=True)
    PRE.mkdir(exist_ok=True)
    if '--preview' in sys.argv:
        scene,m=bb.BBScene(MODEL),read_maps()
    else:
        model=json.loads(W1.read_text())
        m,audit=surfaces(model)
        scene=output_model(model)
        verify(scene,audit,m)
    previews(scene,m)


if __name__=='__main__':
    main()
