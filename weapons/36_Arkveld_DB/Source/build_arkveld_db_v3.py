#!/usr/bin/python3
"""Inspired Ywain. Finish the approved W1, then render the exported project in NumPy."""
import base64
from collections import defaultdict
from hashlib import sha256
import json
from math import atan2, degrees, hypot
from pathlib import Path
import sys
import uuid

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / '_inputs'))
import deai_mc_tex as art
import preview_bbmodel_fast as bb
import preview_pbr as studio

W1 = ROOT / 'Model/Arkveld_DB_W1.bbmodel'
MODEL = ROOT / 'Model/Arkveld_DB.bbmodel'
TEX, PRE = ROOT / 'Textures', ROOT / 'Preview'
FPS, PPU, PAD = 24, 4, 2
SIZE, CELL = 768, 96
IDLE, OPEN, SLASH, REST = ('idle_normal', 'demon_mode_transform', 'demon_flurry_slash', 'dual_sheathed')
ZERO = (0, 0, 0)
SIDES = {'north': (0,1), 'south': (0,1), 'east': (2,1), 'west': (2,1),
         'up': (0,2), 'down': (0,2)}
HANDS = [('left',1), ('right',-1)]
WINGS = [('primary',1,1.14), ('reverse',-1,.875)]


def uid(name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'arkveld/ywain/v3/'+name))


def vec(values):
    return [round(float(n), 6) for n in values]


def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')


def inlays(m):
    """Reuse the five violet placeholders per wing. Bury the lit faces in marrow at rest."""
    groups = {g['name']:g for g in m['groups']}
    elements = {e['uuid']:e for e in m['elements']}
    tracks, lit = {}, set()
    for (hand, s), root in zip(HANDS, m['outliner']):
        for wing, v, k in WINGS:
            name = hand+'_'+wing
            arm = next(c for c in root['children'] if c['uuid']==groups[name]['uuid'])
            children = arm['children']
            ribs = [c for c in children if isinstance(c,str) and '_rift_' in elements[c]['name']]
            for c in ribs:
                children.remove(c)
            def driver(suffix, motion):
                label = name+'_'+suffix
                tracks[label] = motion
                children.append(dict(name=label, uuid=uid(label), children=[], isOpen=False))
                m['groups'].append(dict(name=label, uuid=uid(label), rotation=list(ZERO),
                    origin=groups[name+'_sickle']['origin'], export=True, visibility=True))
                return children[-1]['children']

            def inset(parent, a, b, z, width, depth, faces):
                x,y = a
                dx,dy = b[0]-x,b[1]-y
                center = np.array([s*(x+.5*dx-14.95), 22+v*(y+.5*dy), z])
                ext = np.array([hypot(dx,dy),width,depth])/2
                key = ribs.pop(0)
                e = elements[key]
                e.update(origin=vec(center), rotation=vec((0,0,degrees(atan2(v*dy,s*dx)))))
                e['from'],e['to'] = vec(center-ext),vec(center+ext)
                parent.append(key)
                lit.update((key,side) for side in faces)

            end = 7.5+8.25*k
            for face, sign in [('south',1),('north',-1)]:
                parent = driver(face+'_fissure',(0,0,.69*sign))
                inset(parent,(5.34,5.70),(6.92,7.5+2.92*k),.22*sign,.69,.50,[face])
                inset(parent,(6.86,7.5+2.73*k),(7.04,end-.21),.12*sign,.65,.48,[face])
            # The keeper stays inside the closed tip. Only the inset lip and end grain light.
            throat = driver('throat',(0,v*.53,0))
            inset(throat,(6.95,end-.81),(6.95,end-.08),0,1.43,1.36,['north','south','east'])
    return tracks,lit


# Two offset cuts followed by an opposite-hand answer. Frames are local to a 48-frame phrase.
# Values are wrist travel XYZ and additive Euler angles about the iron grip center.
LEAD = [
    (0,0,0,0,0,0,0), (4,-4,3,5,5,-8,13), (7,-6,5,11,7,-16,26),
    (10,1,1,12,-4,7,-30), (13,9,-4,10,-6,15,-91),
    (16,10,-6,10,-5,12,-104), (20,6,-4,11,-3,-4,-88),
    (24,-2,1,12,6,-14,-32), (27,-6,5,11,4,-11,31),
    (31,-5,4,10,-5,8,47), (35,-3,1,9,-4,10,30),
    (40,-2,-1,7,2,-5,-7), (44,-1,-.4,2,1,-3,-3), (48,0,0,0,0,0,0)]
ANSWER = [
    (0,0,0,0,0,0,0), (5,-3,-1,-6,-3,4,-6), (9,-4,-2,-10,-5,-11,-14),
    (14,-6,2,-11,4,-15,13), (17,-7,6,-12,6,-14,25),
    (20,-1,2,-12,3,-4,-23), (23,8,-3,-11,-5,13,-88),
    (26,9,-5,-10,-6,16,-110), (30,4,-3,-10,-3,7,-86),
    (34,-3,1,-10,4,-13,-15), (37,-6,3,-9,4,-6,31),
    (40,-5,2,-7,-3,8,26), (44,-2,.7,-2,-1,4,5), (48,0,0,0,0,0,0)]


def animate(m, inserts):
    groups = {g['name']:g['uuid'] for g in m['groups']}
    lock = next(a for a in m['animations'] if a['name']=='demon_mode_open')
    final = {}
    for tr in lock['animators'].values():
        if tr['name'].startswith('blade_'):
            continue
        for kf in tr['keyframes']:
            dp = kf['data_points'][0]
            final[tr['name'], kf['channel']] = np.array([float(dp[a]) for a in 'xyz'])
    for name, value in inserts.items():
        final[name,'position'] = np.array(value)

    m['animations'] = []
    for label,length in [(IDLE,48),(OPEN,24),(SLASH,96),(REST,48)]:
        anim = dict(name=label, uuid=uid(label), loop='hold' if label==OPEN else 'loop',
                    length=length/FPS, snapping=FPS, override=False, animators={})
        m['animations'].append(anim)
        def track(name,channel,samples):
            tr = anim['animators'].setdefault(groups[name],dict(type='bone',name=name,keyframes=[]))
            for frame,value in samples:
                tr['keyframes'].append(dict(uuid=uid(f'{label}/{name}/{channel}/{frame}'),
                    channel=channel, time=frame/FPS, interpolation='linear',
                    data_points=[dict(zip('xyz',vec(value)))]))

        for hand,s in HANDS:
            root = 'blade_'+hand
            if label == SLASH:
                cuts = (LEAD,ANSWER) if s==1 else (ANSWER,LEAD)
                rows = list(cuts[0])+[(f+48,*r) for f,*r in cuts[1][1:]]
                track(root,'position',[(f,(s*x,y,z)) for f,x,y,z,*_ in rows])
                track(root,'rotation',[(f,(rx,s*ry,s*rz)) for f,_,_,_,rx,ry,rz in rows])
            else:
                # Travel in X, Y, Z and splay in the plane. Both cold loops share the ready pose.
                rows = {
                    IDLE:[(0,0,0,0,0),(6,-.11,.13,.07,.3),(12,-.23,.28,.1,.65),
                          (18,-.17,.19,.07,.4),(24,0,0,0,0),(33,.15,-.19,-.1,-.61),
                          (41,.09,-.11,-.06,-.35),(48,0,0,0,0)],
                    OPEN:[(0,0,0,0,0),(4,.34,-.6,-.3,-3),(7,-.55,.35,0,1.5),
                          (11,-2.4,1.1,.8,4),(15,-2,.4,.65,2),(19,-.8,-.3,.2,-2),
                          (22,-.12,.1,0,.3),(24,0,0,0,0)],
                    REST:[(0,0,0,0,0),(3,.26,-.35,0,-3),(8,1.76,-1.85,0,-16.5),
                          (11,2.04,-2,0,-18.5),(37,2.04,-2,0,-18.5),
                          (40,1.76,-1.85,0,-16.5),(45,.26,-.35,0,-3),(48,0,0,0,0)]
                }[label]
                track(root,'position',[(f,(s*x,y,s*z)) for f,x,y,z,_ in rows])
                track(root,'rotation',[(f,(0,0,s*a)) for f,_,_,_,a in rows])

        if label not in (OPEN, SLASH):
            continue
        for (name,ch),amount in final.items():
            i = int(name[-1]) if name[-1].isdigit() else 0
            if label == OPEN:
                if name in inserts:
                    ramp = [(0,0),(10,0),(13,.42),(15,1),(24,1)]
                elif '_link_' in name:
                    f = 16-2*i
                    ramp = [(0,0),(f,0),(f+2,.24),(f+5,1.25),(f+8,.93),(24,1)]
                elif name.endswith('shuttle'):
                    ramp = [(0,0),(6,0),(9,.11),(12,.56),(15,.94),(17,1.012),
                            (20,.986),(24,1)]
                else:
                    ramp = [(0,0),(1+i,0),(3+i,.16),(6+i,1.11),(9+i,.94),(12+i,1),(24,1)]
                track(name,ch,[(f,mul*amount) for f,mul in ramp])
            elif '_link_' in name:
                # Proximal pins take up the cut first. The terminal hook lags and rebounds.
                s = 1 if name.startswith('left') else -1
                v = 1 if 'primary' in name else -1
                rows = [(0,amount)]
                for half in (0,1):
                    lead = (s==1) == (half==0)
                    lag = i-1
                    curve = ([(4,-1.3),(9,2.2),(13,4.2),(17,-3.1),(21,-1.4),
                              (25,-4.6),(30,2.7),(34,1.6),(38,-1.7),(42,.6)] if lead else
                             [(6,.9),(13,-1.7),(18,1.5),(22,4.9),(26,-2.6),
                              (31,-4.2),(36,2.4),(40,-1.3),(43,.3)])
                    for f, bend in curve:
                        delta = s*bend*(.56+.12*i)*(1 if v==1 else .82)
                        rows.append((48*half+f+lag, amount+[0,0,delta]))
                    rows.append((48*(half+1),amount))
                track(name,ch,rows)
            else:
                track(name,ch,[(0,amount),(96,amount)])


# Hand-mixed ramps. The blue shadow of the alabaster starts in the slate at the overlap.
ICE, GREY, HORN, IRON, RIFT = ('ice_alabaster','frost_marrow','slate_horn','worn_oiled_iron','dragon_violet')
BONE_RANGE = ((148,188), (0,0))
OIL = art.RECIPES['oiled_iron'].colors.split()
art.RECIPES.update({
    ICE: art.Recipe('70829d 8fa4bc acbfd3 c6d6e6 d6e4ef daeef9 f6faff', *BONE_RANGE, 58),
    GREY: art.Recipe('586b85 72869e 8da2b9 a5b9cf bbcfdd cddfe9 d8ebf7', *BONE_RANGE, 58),
    HORN: art.Recipe('171427 252039 332c49 453c5b 5b5475 746e90 948daf', *BONE_RANGE, 50),
    IRON: art.Recipe(' '.join(OIL[:4]+['49566b','7288a2','c1d6e5']), (72,102),(215,234),45),
    RIFT: art.Recipe('241543 422180 5d30a4 8042da a669fc cca3ff f4edff',
                     (96,123),(0,0),100)})
art.MATTE_FACES.update((ICE,GREY))
art.METALS.add(IRON)
art.EMISSIVES.add(RIFT)

# Each set is a main vein and its fine returning splits, drawn heel to tip on a 24 x 8 facet.
CRACKS = [
    [[(0,5),(5,5),(8,3),(12,3),(13,2),(17,2),(20,0)],[(8,3),(10,5),(14,6)]],
    [[(3,7),(6,5),(10,5),(11,3),(15,3),(18,1),(23,1)],[(15,3),(17,5),(21,5)]],
    [[(0,1),(4,1),(7,3),(13,3),(15,5),(18,5),(20,7)],[(11,3),(13,1),(16,1)]],
    [[(4,0),(7,2),(11,2),(14,4),(18,4),(21,6),(23,6)],[(14,4),(12,5),(8,6)]],
    [[(0,6),(4,6),(7,4),(10,4),(15,1),(19,1)],[(10,4),(14,5),(16,7)]],
    [[(7,7),(10,5),(15,5),(16,3),(20,3),(23,1)],[(16,3),(13,2),(9,2)]]]
# Holds and narrow penumbras are deliberately unequal on the rising and falling wave.
PULSE = np.array([1,2,4,5,6,5,3,2])
LEVEL = np.array([121,123,125,128,130,132,135],np.uint8)


def material(e):
    name = e['name']
    if any(word in name for word in ('_guard_', '_grip_', '_link_')):
        return IRON
    if '_sickle_' in name:
        return HORN
    return GREY if e['color']==1 or '_rift_' in name else ICE


def paint(e, side, w, h, frame=None):
    name = e['name']
    mat = material(e) if frame is None else RIFT
    part = name.split('_')[-2]
    index = int(name.split('_')[-1])
    broad = side in ('north','south')
    # Independently brush the inner and outer facets. The mirrored grip uses matching wear.
    seed = sum((j+1)*ord(ch) for j,ch in enumerate(name.split('_',1)[1]+'/'+side))
    brush = art.Brush(w,h,side,seed)
    x,y,u,v = brush.x,brush.y,brush.u,brush.v
    c = brush.tone
    if mat == RIFT:
        # A violet floor, two small pools and an advancing white core. No spill texture.
        first = index in (12,14)
        phase = 0 if first else (1 if index!=16 else 2)
        wave = PULSE[(frame-phase)%8]
        c[:] = max(0,wave-3)
        bank = (v>.25)&(v<.77)
        c[bank] = max(1,wave-1)
        c[bank & (((u>.12)&(u<.51)) | ((u>.62)&(u<.91)))] = wave
        if index==16:
            c[:] = max(0,wave-2)
            c[(y>=1)&(y<h-1)] = wave
    elif mat == HORN:
        # Sample distance down the actual arc, including the little end facets.
        k = 1.14 if 'primary' in name else .875
        xlen = (e['to'][0]-e['from'][0])
        axial = {'north':1-u,'east':1.,'west':0.}.get(side,u)
        along = (abs(e['origin'][1]-22) + (axial-.5)*xlen
                 * abs(np.sin(np.radians(e['rotation'][2])))-(7.5+8.25*k))/(7.87*k)
        band = .68-.95*v-.40*(u+.4*v>.86)
        c[:] = np.rint(4.5-4.4*along+band+(.86 if part=='crown' else 0)).clip(0,6)
        if h>=3 and broad:
            c[(y==0)&(u<.62)] = np.minimum(c[(y==0)&(u<.62)]+1,6)
            brush.stamp(w//3,h//2,('...---','---...'),art.SOFT)
    elif mat == IRON:
        # Oil blue under a broken, cold edge. The bearing walls stay black around the pin.
        c[:] = np.rint(2.68-.93*v+.36*(u<.35)-.38*(u>.84))
        if part in ('collar','tongue','pivot','bow','rail','quillon','ring'):
            c[:] = np.maximum(1,c-1)
        if part=='shaft':
            c[:] = 2
            c[(u<.15)|(u>.85)] = 1
            c[(y==0)&(u>.23)&(u<.72)] = 3
            for pos in (6,14,23):
                brush.stamp(pos,0,('..--','.---','--..'),art.SOFT)
            if h>=3:
                c[(y==0)&(u>.38)&(u<.54)]=5
        elif part in ('pin','stud','lock'):
            c[:] = 4 if broad else 3
            c[(y==0)&(u<.8)] = 6 if broad else 5
            if h>=4:
                c[y==h-1]=3
        else:
            if h>=3:
                c[(y==h-1)&(u>.22)] = 1
                c[(y==0)&(u<.81)] = 4 if broad else 3
            if broad and w>=4 and h>=2:
                start = (0,1,w//3,w//2)[seed%4]
                c[(y==0)&(x>=start)&(x<start+max(2,w//3))] = 6 if h>=3 else 5
                if part in ('ogee','rib','lancet','cheek','thorn','finial','tooth'):
                    c[(y==1)&(u>.38)&(u<.85)] = 4
                if h>=5:
                    brush.stamp(1,h-3,('..++','---.'),art.SOFT)
            if part in ('boss','shield','collar','pivot','socket','cheek') and broad:
                radius = abs(u-.5)+abs(v-.5)
                c[radius<.42] = 1
                c[radius<.29] = 0
                c[(v>.56)&(radius>.36)&(radius<.57)] = 4
    else:
        main = 4 if mat==ICE else 3
        c[:] = main
        c[(v<.36)&(u>.13)] = main+1
        c[(u+.28*v<.26)|(v>.78)] = main-1
        if part=='marrow' or part=='rift':
            c[:] = np.maximum(1,c-1)
        if w>=7 and h>=3:
            # Short stepped glazes follow the feather instead of outlining every block.
            brush.stamp(w//3,0,('....+++++','..++++...','++.......'),art.SOFT)
            brush.stamp(0,h-3,('---....','..----.','....---'),art.SOFT)
        if broad and w>=10 and h>=4 and part in ('plume','spine','marrow','knife','crown'):
            cut = Image.new('L',(w,h))
            pen = ImageDraw.Draw(cut)
            for i,path in enumerate(CRACKS[seed%len(CRACKS)]):
                pts = [(round(a*(w-1)/23),round(b*(h-1)/7)) for a,b in path]
                pen.line(pts,fill=2-i)
            fissure = np.array(cut)
            lip = np.zeros_like(c,dtype=bool)
            lip[1:] = (fissure[:-1]>0)&(fissure[1:]==0)
            c[lip] = np.minimum(c[lip]+1,6)
            deep = part=='plume' and (index>=2 or '_back_3' in name)
            c[fissure==1] = 2 if deep else 3
            c[fissure==2] = 1 if deep else 2
            c[(x<2)&(fissure>0)] = 0
        if mat==ICE:
            for border in [c[0],c[-1],c[:,0],c[:,-1]]:
                border[border>5] = 5
    if side=='north' and mat!=HORN:
        c = c[:,::-1]
    if ('reverse' in name) != name.startswith('right'):
        c = c[::-1]
    c = c.copy()
    art.cluster(c,c)
    if mat!=RIFT:
        # On a narrow bevel keep the longest strokes. Soften short, high-contrast cuts.
        for _ in range(5):
            base = int(np.bincount(c.ravel()).argmax())
            outlier = abs(c.astype(int)-base)>1
            if outlier.mean()<=.449:
                break
            amount = int(np.ceil(outlier.sum()-.42*c.size))
            yy,xx = np.nonzero(outlier)
            nearest = np.argsort(abs(c[yy,xx].astype(int)-base),kind='stable')[:amount]
            sel = yy[nearest],xx[nearest]
            c[sel] = np.clip(c[sel],max(0,base-1),base+1)
            art.cluster(c,c)
        if mat==ICE:
            # A joined crack lip can reach the edge during clustering. Recede the
            # whole highlight on these narrow facets, keeping the step continuous.
            if any(np.any(r==6) for r in [c[0],c[-1],c[:,0],c[:,-1]]):
                c[c==6] = 5
                art.cluster(c,c)
        base = int(np.bincount(c.ravel()).argmax())
        if (abs(c.astype(int)-base)<=1).mean()<.55:
            # Two-tone notches for rivet heads too small for a highlight and a pit.
            high = min(6,max(1,base+int(np.mean(c)>=base)))
            c[:] = c.clip(high-1,high)
            art.cluster(c,c)
    return art.channels(mat,c,LEVEL[c])


def canvas(n):
    return {key:np.broadcast_to(np.array(value,np.uint8),(n,n)+np.shape(value)).copy()
            for key,value in dict(albedo=[24,30,45,255],normal=[128,128,255],metallic=0,
                                  roughness=188,height=128,emissive=[0,0,0]).items()}


def layout(m,lit):
    jobs = [[],[]]
    for e in m['elements']:
        px = np.maximum(1,np.floor((np.subtract(e['to'],e['from']))*PPU+.5)).astype(int)
        for side,(a,b) in SIDES.items():
            key = e['uuid'],side
            jobs[int(key in lit)].append((e,side,int(px[a]),int(px[b])))
    for index,(faces,n) in enumerate(zip(jobs,(SIZE,CELL))):
        # A blank two-pixel lane separates neighboring dilations. Reserve the
        # strip's numeric UV square even though it has its own material.
        x,y,row = 0,0,0
        for e,side,w,h in sorted(faces,key=lambda f:(-f[3],-f[2])):
            if not index and y<CELL:
                x=max(x,CELL+2)
            if x+w+2*PAD>n:
                y+=row+2
                row=0
                x=CELL+2 if not index and y<CELL else 0
            l,t=x+PAD,y+PAD
            assert t+h+PAD<=n,(index,y,n)
            e['faces'][side] = dict(uv=[l,t,l+w,t+h],texture=index)
            row=max(row,h+2*PAD)
            x+=w+2*PAD+2
    return jobs


def atlas(faces,frame=None):
    maps = canvas(SIZE if frame is None else CELL)
    tiles,uvs = {},{}
    for e,side,w,h in faces:
        key = e['name']+'/'+side
        tile = paint(e,side,w,h,frame)
        uvs[key] = e['faces'][side]['uv']
        x,y,r,b = uvs[key]
        for channel,a in tile.maps.items():
            bounds = [(PAD,PAD)]*2+[(0,0)]*(a.ndim-2)
            maps[channel][y-PAD:b+PAD,x-PAD:r+PAD] = np.pad(a,bounds,mode='edge')
        tiles[key] = tile
    return maps,tiles,uvs


def texture_export(m,lit):
    body, pulse = layout(m,lit)
    frames = [atlas(body)] + [atlas(pulse,i) for i in range(8)]
    proof = []
    m['texture_groups'] = [dict(name=label,uuid=uid(label),is_material=True,material_config={})
                           for label in ('Ywain | Glacier and iron','Fractures | 10 fps')]
    for prefix,items,n in [('',frames[:1],SIZE),('fracture_',frames[1:],CELL)]:
        maps = {k:np.vstack([row[0][k] for row in items]) for k in art.CHANNELS}
        maps['mer'] = np.dstack((maps['metallic'],maps['emissive'].max(2),maps['roughness']))
        for k,pix in maps.items():
            art.save_channel(TEX/(prefix+k+'.png'),k,pix)
        if prefix:
            # The RGB channel sheet stays opaque for import into other renderers.
            anim = maps['albedo'].copy()
            anim[:,:,3] = np.where(maps['mer'][:,:,1]>0,32,255)
            art.save_channel(TEX/'emissive_anim.png','albedo',anim)
        loaded = read_maps(prefix)
        for k,a in maps.items():
            assert np.array_equal(a,loaded[k])
            assert art.pixel_defects(loaded[k],k)==(0,0),(prefix,k)
        for i,(_,tiles,uvs) in enumerate(items):
            page = {k:loaded[k][i*n:(i+1)*n] for k in art.CHANNELS}
            proof.append(art.audit_deai_textures(tiles,uvs=uvs,atlas=page))
    m['textures'] = []
    for channel in ('color','normal','height','mer'):
        for index, n in enumerate((SIZE,CELL)):
            file = ('fracture_' if index else '')+channel+'.png'
            if channel=='color':
                file = ('albedo.png','emissive_anim.png')[index]
            tex = dict(name=file, uuid=uid(file), id=str(len(m['textures'])),internal=True,
                path='', file_format='png', visible=True, pbr_channel=channel,
                group=m['texture_groups'][index]['uuid'], width=n, height=n*(8 if index else 1),
                uv_width=n, uv_height=n, render_mode='emissive' if file=='emissive_anim.png' else 'default',
                source='data:image/png;base64,'+base64.b64encode((TEX/file).read_bytes()).decode())
            if index:
                tex.update(fps=10,frame_time=2,frame_order_type='loop')
            m['textures'].append(tex)
    m.update(name='Inspired Ywain',model_identifier='arkveld_db',resolution=dict(width=SIZE,height=SIZE))
    MODEL.write_text(json.dumps(m,separators=(',',':'))+'\n', encoding='utf-8')
    return proof


def read_maps(prefix):
    return {k:np.asarray(Image.open(TEX/(prefix+k+'.png'))) for k in (*art.CHANNELS,'mer')}


def pose(scene,clip,f):
    return scene.collect_quads(clip,f/FPS)[0]


def proof_model(scene,proof,lit):
    m = scene.bb
    elements = list(scene.elements.values())
    occupied = np.zeros((SIZE,SIZE),np.uint8)
    leaked = 0
    for e in elements:
        for side,face in e['faces'].items():
            x,y,r,b = face['uv']
            occupied[y-PAD:b+PAD,x-PAD:r+PAD] += 1
            leaked += int((face['texture']==1) != ((e['uuid'],side) in lit))
    assert not leaked and occupied.max()==1
    def points(label,frame):
        return scene.collect_quads(label,frame/FPS)[1]
    def seam(a,f,b,g):
        return float(np.max(np.linalg.norm(points(a,f)-points(b,g), axis=1)))
    joins = {'ready_to_open':seam(IDLE,48,OPEN,0),'lock_to_slash':seam(OPEN,24,SLASH,0),
             'slash_to_reverse_transform':seam(SLASH,96,OPEN,24),
             'reverse_transform_to_sheath':seam(OPEN,0,REST,0),'sheath_to_idle':seam(REST,48,IDLE,0)}
    loops = {a['name']:seam(a['name'],0,a['name'],int(a['length']*FPS))
             for a in m['animations'] if a['loop']=='loop'}
    assert max(*joins.values(),*loops.values())==0
    tracks = [k for a in m['animations'] for tr in a['animators'].values() for k in tr['keyframes']]
    # Index the actual z-buffer hits by UV. Padding has a separate atlas region too.
    def glow(clip,f,d):
        quads=pose(scene,clip,f)
        view=studio.camera(d,quads,544,544,1.09)
        _,data=studio.raster(quads,view,544,544)
        x,y=data[:,3:5].T
        return int(((x<CELL)&(y<CELL)).sum())
    views = [(0,0,1),(0,0,-1),(1,0,0),(-1,0,0),(0,1,.001),(0,-1,.001),
             (.67,.45,1),(-.67,-.45,1),(.67,-.45,-1),(-.67,.45,-1)]
    cold = {label:[glow(label,t,d) for d in views] for label,t in ((IDLE,12),(REST,24))}
    assert not any(sum(cold.values(),[])),cold
    hot = glow(OPEN,24,(0,0,1))
    assert hot>0
    mats=proof[0]['materials']
    quiet=sum(stat['texels']*stat['quiet_pct'] for stat in mats.values())/proof[0]['texels']
    lowest=min(stat['min_face_quiet_pct'] for stat in mats.values())
    assert lowest>=55
    return dict(cubes=len(elements),bones=len(scene.groups),meshes=len(m['elements'])-len(elements),
        min_dimension_bb=round(min(min(np.subtract(e['to'],e['from'])) for e in elements),5),
        faces=6*len(elements),texels_per_bb=PPU,padding_px=PAD,
        min_uv_det=min(p['min_uv_det'] for p in proof),uv_overlaps=int((occupied>1).sum()),
        checkers=sum(p['checkers'] for p in proof),orphans=sum(p['orphans'] for p in proof),
        atlas_checkers=sum(p['atlas_checkers'] for p in proof),atlas_orphans=sum(p['atlas_orphans'] for p in proof),
        quiet_pct=round(quiet,3),min_face_quiet_pct=lowest,
        quiet_scope='Non-emitting face texels, weighted by area, excluding gutters',
        animation_fps=FPS,scale_keys=sum(k['channel']=='scale' for k in tracks),
        keyframes=len(tracks),joins_bb=joins,loop_errors_bb=loops,
        emission=dict(frames=8,fps=10,lit_faces=len(lit),non_fracture_faces_lit=leaked,
            body_emission_pixels=int(np.any(read_maps('')['emissive'],axis=2).sum()),
            cold_visible_pixels=cold,open_front_pixels=hot,view_resolution=544,
            directions=views,peak_values=[int(np.max(a)) for a in np.split(read_maps('fracture_')['emissive'],8)]),
        body=proof[0],pulse=proof[1:])


def export():
    m=json.loads(W1.read_text())
    inserts,lit=inlays(m)
    animate(m,inserts)
    report=texture_export(m,lit)
    scene=bb.BBScene(MODEL)
    metrics=proof_model(scene,report,lit)
    write_json(PRE/'deai_metrics.json',metrics)
    write_json(ROOT/'weapon.json',dict(id='36',folder=ROOT.name,name_en='Inspired Ywain',
        name_zh='锁刃龙双剑',monster='Arkveld',weapon_class='Dual Blades',family='Wilds',
        version='v3',status='completed',w1_blind_audit_score=9.6,
        cubes=metrics['cubes'],bones=metrics['bones'],meshes=metrics['meshes'],
        bbmodel='Model/'+MODEL.name,bbmodel_sha256=sha256(MODEL.read_bytes()).hexdigest(),
        variant_elements=[],variant_bbmodels=[],animations=list(scene.clips),resolution=m['resolution'],
        fps=FPS,material_groups=2,emission=dict(frames=8,fps=10,cell_px=CELL)))
    print(MODEL,metrics['cubes'],'cubes,',metrics['bones'],'bones, quiet',metrics['quiet_pct'])
    return scene


# Studio proof. The two materials occupy disjoint numeric UV rectangles. Composite their
# texels at the selected tick so the same z-buffer serves beauty and channel passes.
def surfaces(tick):
    maps = {k:v.copy() for k,v in read_maps('').items()}
    for k,v in read_maps('fracture_').items():
        maps[k][:CELL,:CELL] = v[tick*CELL:(tick+1)*CELL]
    return maps


def display(scene, clip, f, mounts):
    """Rigid mounts in a studio. Respect the entire pose below each hand bone."""
    quads = pose(scene,clip,f)
    result = []
    for s,roll,yaw,pitch,x,y,z in mounts:
        origin = np.array([-7.49*s,22,0])
        turn = bb.matrix_zyx(pitch,yaw,roll) @ bb.matrix_zyx(0,180 if s<0 else 0,0)
        turn = turn @ bb.matrix_zyx(0,0,-16*s)
        half = quads[:len(quads)//2] if s>0 else quads[len(quads)//2:]
        result.extend([((v-origin)@turn.T+[x,y,z],uv,k) for v,uv,k in half])
    return result


def hero_pair(scene):
    return display(scene,OPEN,24,[(1,50,15,6,6,8,2),(-1,38,-17,-14,-6,-8,-3)])


def linear(c):
    return np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)


def studio_light(quads,hit,direction,maps):
    """GGX, two shadow maps and cool strip reflections. Emission is added at hits only."""
    unit,dot = studio.unit,studio.dot
    x,y=hit[:,3:5].astype(int).T
    basis=hit[:,5:].reshape(-1,3,3)
    def sample(k):
        return maps[k][y,x].astype(np.float32)/255
    n=unit(np.einsum('ni,nij->nj',sample('normal')*2-1,basis))
    albedo=linear(sample('albedo')[:,:3])
    rough=sample('roughness')[:,None]
    metallic=sample('metallic')[:,None]
    emit=linear(sample('emissive'))
    v=unit(np.array(direction,np.float32))
    nv=dot(n,v).clip(.04)
    fresnel=.04*(1-metallic)+metallic*albedo
    diffusion=albedo*(1-metallic)
    a2=rough**4
    k=(rough+1)**2/8
    # Rotate the three softboxes along with the inspection camera.
    right=unit(np.cross([0,1,0],v))
    up=unit(np.cross(v,right))
    def lamp(dx,dy,dz,rgb,shadow=True):
        light=unit(dx*right+dy*up+dz*v).astype(np.float32)
        half=unit(light+v)
        nl=dot(n,light)
        f=fresnel+(1-fresnel)*(1-dot(half,v))**5
        distribution=a2/(1+(a2-1)*dot(n,half)**2)**2
        g=1/(4*(nv*(1-k)+k)*(nl*(1-k)+k))
        spec=f*distribution*g
        occ=studio.visibility(quads,hit[:,:3],basis[:,2],light) if shadow else 1.
        return (diffusion*(1-f)+spec)*nl*occ*np.array(rgb,np.float32)
    light=lamp(-.84,.91,.89,[1.04,1.09,1.15])
    light+=lamp(.89,.39,-.46,[.66,.95,1.52])
    light+=lamp(.61,-.84,.38,[.37,.30,.43],False)
    sky=.5+.5*(n@up)[:,None]
    bounce=(.21+.16*sky)*[.84,.94,1.08]
    reflected=2*nv*n-v
    strip=np.exp(-((reflected@right+.34)/.24)**2)[:,None]
    light+=diffusion*bounce+metallic*albedo*(.64+.29*sky+.47*strip)
    # The cold silver strip catches only steel bevels. Occlusion is painted into the pits.
    light+=metallic*strip*np.sqrt(albedo)*[.07,.09,.12]
    light*=.89+.13*((sample('height')[:,None]-121/255)*255/14).clip(0,1)
    light=np.where(emit.max(1,keepdims=True)>0,emit*1.58+.06*light,light)
    excess=np.maximum(light-.68,0)
    mapped=np.minimum(light,.68)+.32*excess/(excess+.32)
    return np.rint(255*np.where(mapped<=.0031308,mapped*12.92,
                    1.055*mapped**(1/2.4)-.055)).clip(0,255).astype(np.uint8)


def backdrop(w,h,hero):
    y,x=np.ogrid[:h,:w]
    u,v=x.astype(np.float32)/w,y.astype(np.float32)/h
    if hero:
        frost=np.exp(-3.65*((u-.32)**2+(v-.33)**2))
        dusk=np.exp(-7*((u-.81)**2+(v-.79)**2))
        base=np.array([10,14,29],np.float32)+frost[:,:,None]*np.array([67,97,122],np.float32)
        base+=dusk[:,:,None]*np.array([65,54,82],np.float32)
    else:
        field=np.exp(-3.3*((u-.45)**2+(v-.42)**2))
        base=[30,42,62]+field[:,:,None]*[51,66,76]
    return base.astype(np.uint8)


def render(quads,w,h,view=(0,0,1),tick=4,margin=1.08,hero=False,camera=None):
    lens=camera if camera is not None else studio.camera(view,quads,w,h,margin)
    mask,hits=studio.raster(quads,lens,w,h)
    rgb=backdrop(w,h,hero)
    if hero:
        shadow=Image.fromarray(mask.astype(np.uint8)*255)
        for radius,amount in ((w*.013,.23),(w*.04,.29)):
            occlusion=np.asarray(shadow.filter(ImageFilter.GaussianBlur(radius)))
            for c in range(3):
                rgb[:,:,c]=(rgb[:,:,c]*(1-np.roll(occlusion,(h//68,w//128),(0,1))*amount/255)).astype(np.uint8)
    rgb[mask]=studio_light(quads,hits,view,surfaces(tick))
    return Image.fromarray(rgb)


INK, SILVER, LILAC = '#101927','#c2d7e8','#d8c4ff'


def label(image,x,y,text,size,color='#f1f6fb',bold=False,right=False):
    font = Path('/System/Library/Fonts/Avenir Next.ttc')
    face = (ImageFont.truetype(str(font),size,index=0 if bold else 2) if font.exists()
            else ImageFont.truetype('DejaVuSans.ttf',size))
    ImageDraw.Draw(image).text((x,y),text,fill=color,font=face,anchor='rm' if right else 'lm')


def board(w,h,title,subtitle):
    im=Image.new('RGB',(w,h),INK)
    label(im,32,65,title,62,bold=True)
    label(im,w-34,70,subtitle,30,SILVER,right=True)
    return im


def panel(im,x,y,title,note,pic,accent=SILVER):
    w=pic.width
    ImageDraw.Draw(im).rectangle((x,y,x+w-1,y+65),fill='#1c2d40')
    label(im,x+20,y+33,title,33)
    label(im,x+w-20,y+34,note,25,accent,right=True)
    im.paste(pic,(x,y+66))


def detail(s,kind,size,tick=4):
    chain=kind=='chain'
    roll=43 if chain else 40
    quads=display(s,OPEN if chain else IDLE,24 if chain else 0,[(1,roll,10,6,0,0,0)])
    # All quads stay in the depth test. Select the framing box by outliner membership.
    def order(nodes):
        for node in nodes:
            if isinstance(node,str):
                yield s.elements[node]['name']
            else:
                yield from order(node['children'])
    term='primary_link_' if chain else 'knuckle_guard'
    focus=[q for i,name in enumerate(order(s.bb['outliner'][:1])) if term in name
           for q in quads[i*6:i*6+6]]
    lens=studio.camera((0,0,1),focus,*size,2.55 if chain else 1.24)
    # Crop only after projection. Skip faces entirely outside the image window.
    def visible(item):
        p=(item[0]@lens[0]+lens[1])[:,:2]
        return (p.max(0)>=0).all() and (p.min(0)<size).all()
    return render([q for q in quads if visible(q)],*size,tick=tick,camera=lens)


def showcase(s):
    sheet=board(3540,2560,'Inspired Ywain','36     /     ARKVELD     /     DUAL BLADES')
    idle=pose(s,IDLE,0)
    panel(sheet,30,135,'Normal','FRONT   +Z',render(idle,1110,1310))
    panel(sheet,1160,135,'Demon mode','CHAIN LOCK',render(pose(s,OPEN,24),1220,1310,
          (.53,.28,1),tick=5),LILAC)
    panel(sheet,2400,135,'Normal','REAR   −Z',render(idle,1110,1310,(0,0,-1)))
    panel(sheet,30,1531,'Sheathed','PAIR',render(pose(s,REST,24),540,933))
    panel(sheet,590,1531,'Edge','+X',render(idle[:len(idle)//2],270,933,(1,0,0)))
    panel(sheet,880,1531,'Knuckle guard','OILED IRON',detail(s,'grip',(1170,933)))
    panel(sheet,2070,1531,'Chain edge','OPEN FRACTURE',detail(s,'chain',(1440,933)),LILAC)
    sheet.save(PRE/'showcase_sheet.png')


def morph(s):
    sheet=board(3860,1640,'Twin crescents','24 FPS     /     TRANSFORMATION AND FLURRY')
    for row,(clip,title,frames,view) in enumerate([
            (OPEN,'Open',[0,6,11,14,17,24],(.28,.15,1)),
            (SLASH,'Flurry',[7,13,20,24,30,37],(.23,.24,1))]):
        shots=[pose(s,clip,t) for t in frames]
        lens=studio.camera(view,[q for shot in shots for q in shot],620,660,1.075)
        for i,(quads,t) in enumerate(zip(shots,frames)):
            tick=((24*row+t)*10//FPS)%8
            img=render(quads,620,660,view,tick,camera=lens)
            panel(sheet,20+640*i,140+746*row,title,f'F{t:02}',img,LILAC if row else SILVER)
    sheet.save(PRE/'morph_strip.png')


def channel_sheet(s):
    # Show the six exported signals in registration on one crescent, plus the actual flipbook.
    sheet=board(3020,2700,'Surface channels','4 PX / BB     /     OPEN CRESCENT')
    quads=display(s,OPEN,24,[(1,44,8,0,0,0,0)])
    view=studio.camera((0,0,1),quads,980,1030,1.09)
    mask,hits=studio.raster(quads,view,980,1030)
    x,y=hits[:,3:5].astype(int).T
    maps=surfaces(4)
    for i,(title,note,key) in enumerate([
            ('Albedo','sRGB','albedo'),('Normal','+Y','normal'),('Height','121–135   /   EXPANDED','height'),
            ('Metallic','IRON','metallic'),('Roughness','LINEAR','roughness'),('Emission','PULSE 05','emissive')]):
        p=maps[key][y,x]
        if key=='height':
            p=np.clip((p.astype(float)-121)*255/14,0,255).astype(np.uint8)
        pixel=p[:,:3] if p.ndim==2 else np.repeat(p[:,None],3,axis=1)
        rgb=np.full((1030,980,3),[52,68,89],np.uint8)
        rgb[mask]=pixel
        panel(sheet,20+1000*(i%3),130+1116*(i//3),title,note,Image.fromarray(rgb))
    label(sheet,26,2390,'Dragon violet',35)
    label(sheet,2990,2390,'8 FRAMES     /     10 FPS',28,LILAC,right=True)
    # Same unlit crop for all eight texture ticks, taken from the deployed wing.
    beam=display(s,OPEN,24,[(1,68,0,0,0,0,0)])
    focus=[q for q in beam if q[2]==1 and q[0][:,1].mean()>0]
    lens=studio.camera((0,0,1),focus,358,242,1.28)
    proj=studio.raster([q for q in beam if q[2]==1],lens,358,242)
    m,d=proj
    ix,iy=d[:,3:5].astype(int).T
    for tick in range(8):
        frame=np.full((242,358,3),[24,32,49],np.uint8)
        frame[m]=surfaces(tick)['emissive'][iy,ix]
        sheet.paste(Image.fromarray(frame),(22+374*tick,2432))
    sheet.save(PRE/'pbr_channels_sheet.png')


def main():
    scene=export()
    render(hero_pair(scene),2360,2560,hero=True).save(PRE/'pbr_hero.png')
    showcase(scene)
    morph(scene)
    channel_sheet(scene)
    print('Saved studio portrait, showcase, motion strip and channel proofs in',PRE)


if __name__=='__main__':
    main()
