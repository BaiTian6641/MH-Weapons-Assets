#!/usr/bin/python3
"""Bethorned Agony | W2. Run with /usr/bin/python3 -B, NumPy and Pillow.
The W1 file is the sole geometry source. --export and --preview run each half.
"""
import base64
import io
import json
import math
from pathlib import Path
import sys
import uuid
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'_inputs'))
import deai_mc_tex as ink
import preview_bbmodel_fast as bb
import preview_pbr as ggx

W1 = ROOT/'Model/Gogmazios_LBG_W1.bbmodel'
MODEL = ROOT/'Model/Gogmazios_LBG.bbmodel'
PRE, TEX = ROOT/'Preview', ROOT/'Textures'
REPORT = PRE/'deai_metrics.json'
FPS, N = 24, 768
CARRY, DEPLOY, AIM, FIRE, RELOAD = ('sheathed_folded','deploy_and_cock','deployed_aiming_idle',
                                    'rapid_fire_recoil','drum_magazine_reload')
DURATION = {CARRY:24,DEPLOY:40,AIM:96,FIRE:24,RELOAD:36}
SHOTS = (3,9,15)
LIMBS = ('port','starboard','keel','crown')
ROOTB = 'bethorned_agony'
IRON, INDIGO, GOLD, LEATHER, SIGHT, EMBER = ('oiled_iron','abyss_indigo','tarnished_gold',
                                             'charred_leather','soul_sulphur','furnace_ember')
LIGHT, FLASH = 'rail_intensity','muzzle_flash'
# Transient volumes, local to the tip, axial distances from the launch point.
# Each control's XYZ scale gives the actual dimensions of one band of light.
FLAME = [('ignition',.72,.71,.71,1.44,2), ('plume',1.98,.92,.84,1.18,4),
         ('white_core',3.59,.59,.56,2.15,6), ('needle',5.46,.30,.30,1.65,6)]
ZERO = np.zeros(3)
Z = np.array([0.,0.,1.])
v = lambda x:np.asarray(x,dtype=float)
uid = lambda s:str(uuid.uuid5(uuid.NAMESPACE_URL,'tass/bethorned/w2/'+s))
rot = bb.matrix_zyx

def put(path, data):
    # Some older V2 outputs have other directory entries. Replace this entry alone.
    scratch = path.with_name('.'+path.name+'.part')
    scratch.write_bytes(data)
    scratch.replace(path)

def save_image(path, image):
    stream=io.BytesIO()
    image.save(stream,'PNG',compress_level=5)
    put(path,stream.getvalue())

def nodes(items):
    for node in items:
        if isinstance(node,dict):
            yield node
            yield from nodes(node['children'])

def faces_by_group(model):
    gs = {g['uuid']:g['name'] for g in model['groups']}
    return {c:gs[n['uuid']] for n in nodes(model['outliner']) for c in n['children'] if isinstance(c,str)}

def ramp(f,a,b):
    t = np.clip((f-a)/(b-a),0,1)
    return float(t*t*(3-2*t))

def curve(f,points):
    if f<=points[0][0]:
        return points[0][1]
    for (a,l),(b,h) in zip(points,points[1:]):
        if f<=b:
            return l+(h-l)*ramp(f,a,b)
    return points[-1][1]

def moves(doc):
    clay = bb.BBScene(W1)
    groups = {g['name']:g for g in doc['groups']}
    tree = {n['uuid']:n for n in nodes(doc['outliner'])}
    orig = faces_by_group(doc)
    def members(g):
        return tree[groups[g]['uuid']]['children']
    def bone(name,parent,pivot):
        g = dict(uuid=uid(name),name=name,origin=list(pivot),rotation=[0]*3,isOpen=False)
        groups[name] = g
        doc['groups'].append(g)
        node = dict(uuid=g['uuid'],children=[])
        tree[g['uuid']]=node
        members(parent).append(node)
    piv = lambda k:v(groups[k]['origin'])
    def w1(clip,g,ch='rotation'):
        return v(bb.eval_channel(clay.clips[clip].get(g,{}).get(ch),0,
                                 [1]*3 if ch=='scale' else ZERO))

    # Rest yaw and local pitch keep the strings drawn even in Edit mode.
    # Separate axes give identical composition in Blockbench and BBScene.
    anchors = {}
    for side in LIMBS:
        g = side+'_bowstring'
        pitch = g+'_pitch'
        cube = members(g).pop()
        bone(pitch,g,piv(g))
        members(pitch).append(cube)
        rx,ry,_ = w1('deployed_aiming',g)
        groups[g]['rotation']=[0,ry,0]
        groups[pitch]['rotation']=[rx,0,0]
        hook = next(v(e['origin']) for e in doc['elements']
                    if orig[e['uuid']]==side+'_return' and e['name']=='string_shoe')
        anchors[side]=(hook,np.linalg.norm(hook-piv(g)),rx,ry)
    # Sliding catches move with the four cable roots. Child order is immaterial
    # to the vertices, which the round-trip test pairs by persistent cube UUID.
    bone('draw_sled','receiver',piv('string_track'))
    for e in doc['elements']:
        if e['name'] in ('string_catch','track_key','crown_string_stop'):
            members('receiver').remove(e['uuid'])
            members('draw_sled').append(e['uuid'])
    bone(LIGHT,ROOTB,[0,0,0])
    bone(FLASH,'barrel_recoil',[0,0,18.02])
    for part,z,*_ in FLAME:
        bone('jet_'+part,FLASH,[0,0,18.02+z])
    doc['animations']=[]
    for clip,end in DURATION.items():
        tracks={}
        def key(g,ch,f,value,kind='linear'):
            track = tracks.setdefault(groups[g]['uuid'],dict(name=g,type='bone',keyframes=[]))
            point = dict(zip('xyz',[format(float(t),'.15g') for t in value]))
            track['keyframes'].append(dict(channel=ch,time=f/FPS,interpolation=kind,
                data_points=[point],uuid=uid(f'{clip}/{g}/{ch}/{f}')))
        for part,z,x,y,d,tone in FLAME:
            key('jet_'+part,'scale',0,[x,y,d])
        for f in range(end+1):
            stock=closed=1. if clip==CARRY else 0.
            kick=flex=pull=trigger=chamber=0.
            ash = 0 if clip==CARRY else .43
            flare = ZERO
            translate,tilt,mag,tip=ZERO,ZERO,ZERO,ZERO
            if clip==DEPLOY:
                stock=curve(f,[(0,1),(2,1),(6,.39),(9,-.018),(11,0)])
                closed=curve(f,[(11,1),(14,.94),(20,.405),(25,.063),(28,-.021),(31,0)])
                pull=curve(f,[(12,0),(24,.38),(29,.82),(32,-.07),(35,0)])
                chamber=curve(f,[(25,0),(30,-.58),(32,.10),(35,0)])
                tilt=v([curve(f,[(0,0),(6,3),(10,-1),(17,0),(26,-2),(30,.55),(36,0)]),0,
                        curve(f,[(0,0),(5,4.6),(10,-1.3),(14,0)])])
                ash=curve(f,[(31,0),(34,.59),(39,.43)])
            if clip==AIM and 0<f<end:
                breath=2*math.pi*f/end
                translate=v([0,.115*math.sin(breath),.044*(1-math.cos(breath))])
                tilt=v([-.29*math.sin(breath),.16*(1-math.cos(breath)),.105*math.sin(2*breath)])
            if clip==FIRE:
                trigger=curve(f,[(0,0),(3,16),(15,16),(19,0)])
                for start in SHOTS:
                    dt=f-start
                    if 0<=dt<=5:
                        kick=[1,.78,.37,-.1,-.04,0][dt]
                        flex=[1.45,2.38,.53,-.81,.19,0][dt]
                        pull=[.67,.38,.06,-.067,.015,0][dt]
                        ash=[1,.75,.5,.43,.43,.43][dt]
                        if dt<2:
                            flare=v([1,1,1] if dt==0 else [.61,.62,.51])
                chamber=-.94*kick
                translate=v([0,.09*kick,-.66*kick])
                tilt=v([-1.48*kick,.17*kick,-.36*kick])
            if clip==RELOAD:
                # The hand takes the drum through a shallow arc. No hold key at
                # the bottom. A short upstroke takes the latch just past home.
                tr=lambda p:curve(f,p)
                tilt=v([tr([(1,0),(10,-3),(22,-4),(25,.86),(32,0)]),0,
                        tr([(0,0),(9,13),(18,16),(25,4),(31,-.52),(35,0)])])
                mag=v([tr([(7,0),(13,-.63),(17,.87),(22,0)]),
                       tr([(6,0),(8,-.42),(12,-3.29),(14,-3.97),(15,-4.04),(17,-3.68),
                           (21,-1.51),(23,.22),(25,-.11),(27,0)]),
                       tr([(6,0),(10,-.19),(14,-.73),(18,.18),(23,0)])])
                tip=v([tr([(8,0),(14,-18),(19,8),(23,0)]),
                       tr([(9,0),(13,7),(17,-6),(23,0)]),tr([(9,0),(15,9),(22,0)])])
                chamber=tr([(23,0),(28,-.55),(30,.075),(32,0)])
                pull=tr([(23,0),(28,.53),(30,-.055),(32,0)])
            for g,ch,val in [(ROOTB,'position',translate),(ROOTB,'rotation',tilt),
                             ('barrel_recoil','position',Z*chamber),('trigger','rotation',[trigger,0,0]),
                             ('folding_stock','rotation',[0,-179*stock,0]),
                             ('drop_magazine','position',mag),('drop_magazine','rotation',tip)]:
                if clip in (DEPLOY,FIRE,RELOAD,AIM) or f in (0,end):
                    key(g,ch,f,val)
            key(FLASH,'scale',f,flare,'step')
            key(LIGHT,'position',f,[ash,0,0],'step')
            # Holding all linked joints on the same 24 Hz exposures prevents
            # off-frame interpolated chords from slipping off a turning nock.
            if clip not in (DEPLOY,FIRE,RELOAD) and f not in (0,end):continue
            for g in ('draw_sled','string_track'):
                key(g,'position',f,Z*pull,'step')
            for side in LIMBS:
                vertical=side in ('keel','crown')
                axis={'crown':[-1,0,0],'keel':[1,0,0],'port':[0,-1,0],'starboard':[0,1,0]}[side]
                hook,length,rx,ry=anchors[side]
                endpt=hook.copy()
                for joint,twist in [('return',-.28),('spar',.47),('hinge',.69)]:
                    g=side+'_'+joint
                    r=w1(CARRY,g)*closed+twist*flex*v(axis)
                    # Lift the still-folded pair clear of the swinging butt.
                    # Full radial opening begins only after the stock locks.
                    if not vertical and joint=='hinge' and clip==DEPLOY and 0<f<11:
                        lift=curve(f,[(0,0),(2,18),(3,21),(5,18),(8,6),(11,0)])
                        r[2]=axis[1]*lift
                    key(g,'rotation',f,r,'step')
                    endpt=piv(g)+rot(*r)@(endpt-piv(g))
                keep=1 if clip==CARRY else 1-ramp(f,16,29) if clip==DEPLOY else 0
                for i in range(3 if vertical else 5):
                    g=f'{side}_thorn_{i+1}'
                    key(g,'rotation',f,w1(CARRY,g)*keep,'step')
                g=side+'_bowstring'
                slide=w1(CARRY,g,'position')*(1 if clip==CARRY else 1-ramp(f,11,15) if clip==DEPLOY else 0)
                d=endpt-piv(g)-slide-Z*pull
                distance=np.linalg.norm(d)
                pitch=-math.degrees(math.asin(np.clip(d[1]/distance,-1,1)))
                yaw=math.degrees(math.atan2(d[0],d[2]))
                scale=distance/length
                # Preserve W1's original six-place quantization at the stops.
                if not flex and not pull and closed in (0,1) and not (clip==DEPLOY and 0<f<11):
                    pose=CARRY if closed else 'deployed_aiming'
                    pitch,yaw,roll=w1(pose,g)
                    if roll==180:  # equivalent zero-roll decomposition on the aft hemisphere
                        yaw=180-yaw
                        pitch+=180 if pitch<0 else -180
                    scale=w1(pose,g,'scale')[2]
                key(g,'position',f,slide,'step')
                key(g,'rotation',f,[0,yaw-ry,0],'step')
                key(g+'_pitch','rotation',f,[pitch-rx,0,0],'step')
                key(g+'_pitch','scale',f,[1,1,scale],'step')
        # Compress identical key runs without moving a change of slope.
        for track in tracks.values():
            data=track['keyframes']
            track['keyframes']=[]
            for channel in ['position','rotation','scale']:
                lane=[p for p in data if p['channel']==channel]
                for j,k in enumerate(lane):
                    if 0<j<len(lane)-1 and lane[j-1]['data_points']==k['data_points']==lane[j+1]['data_points']:
                        continue
                    track['keyframes'].append(k)
        doc['animations'].append(dict(name=clip,uuid=uid(clip),length=end/FPS,snapping=FPS,
            loop='loop' if clip in (AIM,CARRY) else 'hold',animators=tracks))


def seconds(f):
    # Sample just inside the exposure. The bundled step evaluator treats the
    # exact upper endpoint as part of the preceding interval.
    return f/FPS+1.e-12 if f else 0.

def control(scene,clip,f,g,ch='position'):
    return v(bb.eval_channel(scene.clips[clip][g][ch],seconds(f),ZERO))

def readback(scene):
    w=bb.BBScene(W1)
    assert len(scene.elements)==len(scene.bb['elements'])==len(w.elements)==415
    for i,e in w.elements.items():
        assert all(scene.elements[i][k]==value for k,value in e.items() if k!='faces')
    def order(nodes):
        for n in nodes:
            if isinstance(n,str):
                yield n
            else:
                yield from order(n['children'])
    def verts(s,k,f):
        xyz=s.collect_quads(k,seconds(f))[1].reshape(-1,8,3)
        return dict(zip(order(s.bb['outliner']),xyz))
    def error(a,b):
        return float(np.linalg.norm(np.vstack([a[i]-b[i] for i in a]),axis=1).max())
    stops={k:[verts(scene,k,f) for f in (0,d)] for k,d in DURATION.items()}
    poses={k:error(verts(w,orig,0),stops[k][0]) for k,orig in [(CARRY,CARRY),(AIM,'deployed_aiming')]}
    joins={}
    for a,b in [(CARRY,CARRY),(CARRY,DEPLOY),(DEPLOY,AIM),(AIM,AIM),(AIM,FIRE),(FIRE,AIM),
                (FIRE,RELOAD),(RELOAD,AIM),(AIM,RELOAD)]:
        joins[a+' -> '+b]=max(error(stops[a][1],stops[b][0]),
            float(np.linalg.norm(control(scene,a,DURATION[a],LIGHT)-control(scene,b,0,LIGHT))))
    assert max([*joins.values(),*poses.values()])<1e-6,(joins,poses)
    gr=faces_by_group(scene.bb)
    def bounds(p):
        return [round(float(a),6) for a in np.ptp(np.vstack(list(p.values())),axis=0)]
    def part(g,n):
        return next(i for i,e in scene.elements.items() if gr[i]==g and e['name']==n)
    # The ends of each wire deliberately continue 0.09 units into the sockets.
    # Recover its two anchor stations from real, transformed cube corners.
    worst=0
    min_seat=999.
    bursts=[]
    minimum=999
    maximum=0
    for k,d in DURATION.items():
        for f in range(d+1):
            pts=verts(scene,k,f)
            assert len(pts)==415
            for side in LIMBS:
                g=side+'_bowstring'
                i=part(g+'_pitch','drawn_steel')
                end=part(side+'_return','string_shoe')
                e=scene.elements[i]
                root=v(scene.groups[next(u for u,n in scene.groups.items() if n['name']==g)]['origin'])
                a,b=pts[i][:4].mean(0),pts[i][4:].mean(0)
                length=e['to'][2]-e['from'][2]
                anchor=a+(b-a)*(.09/length)
                # Test the actual finite wire at the hook centre plane. W1's
                # rounded Z stretch varies the end buried beyond this plane.
                axis=(b-a)/np.linalg.norm(b-a)
                seat=(b-pts[end].mean(0))@axis
                min_seat=min(min_seat,seat,(anchor-a)@axis)
                hook=b-axis*seat
                org=v([-0.,-2.,-12.])
                tr=rot(*control(scene,k,f,ROOTB,'rotation'))
                socket=root+control(scene,k,f,g)+control(scene,k,f,'string_track')
                sled=org+control(scene,k,f,ROOTB)+tr@(socket-org)
                worst=max(worst,float(np.linalg.norm(anchor-sled)),float(np.linalg.norm(hook-pts[end].mean(0))))
                minimum=min(minimum,float(np.linalg.norm(b-a)))
                maximum=max(maximum,float(np.linalg.norm(b-a)))
            size=control(scene,k,f,FLASH,'scale')
            if k==CARRY:assert not control(scene,k,f,LIGHT).any()
            if k==FIRE and any(f in (j,j+1) for j in SHOTS):
                assert np.all(size>0)
                bursts.append(f)
            else:
                assert not size.any()
    print('Pose errors',poses,'max join',max(joins.values()),'wire socket deviation',worst,flush=True)
    assert worst<1e-6 and min_seat>0
    return dict(cubes=len(scene.elements),meshes=0,bones=len(scene.groups),minimum_cube_bb=round(min(
        float(np.min(v(e['to'])-e['from'])) for e in scene.elements.values()),6),
        dimensions_bb={k:bounds(stops[k][0]) for k in (CARRY,AIM)},fps=FPS,clip_end_frames=DURATION,
        firing_frames=bursts,nonfiring_flash_frames=0,sheathed_light=0,
        pose_errors_bb=poses,joins_bb=joins,wire_error_bb=worst,min_buried_wire_bb=float(min_seat),wire_length_range_bb=[minimum,maximum],
        sample_count=sum(d+1 for d in DURATION.values()),intrinsic_geometry_delta_bb=0.)


# ---- Cut steel and leather. All measurements below are texels at 4/BB. ----
FACE_AXES={'east':(2,1),'west':(2,1),'up':(0,2),'down':(0,2),'north':(0,1),'south':(0,1)}
# Drawn as connected runs of chasing. The splines are guides for the pixel
# brush, from the hinge to the turned lip. Tendrils branch at unequal intervals.
SIDE_VINE=[
 [(0,10),(7,8),(11,4),(17,3),(21,6),(20,10),(16,11),(14,8),(16,6),(18,7)],
 [(5,10),(11,12),(21,12),(29,7),(33,7),(38,11),(44,12),(52,8),
  (59,3),(66,3),(70,7),(68,11),(63,12),(60,9),(62,6),(65,6),(65,8)],
 [(19,3),(26,4),(33,2),(40,3),(44,6),(42,9),(39,8)],
 [(29,7),(34,5),(38,6)],[(47,11),(51,12),(56,12),(58,10)],
 [(67,3),(74,5),(78,10),(82,11),(90,5),(96,4),(99,7),(97,11),(93,10),(94,7)],
 [(74,5),(79,3),(85,4)],[(84,11),(90,12),(99,12),(107,6),(112,5),(115,7),(113,9)],
 [(98,5),(103,3),(110,3),(118,6),(124,6)]
]
CROWN_VINE=[
 [(0,11),(6,9),(10,5),(15,4),(18,7),(16,10),(13,9)],
 [(8,11),(15,13),(21,10),(25,5),(30,4),(37,9),(41,10),(47,7),(51,3),
  (57,3),(61,7),(58,11),(54,11),(52,8),(55,6),(57,7)],
 [(20,10),(23,12),(28,11),(28,8)],[(33,5),(38,3),(44,4)],
 [(42,11),(46,13),(52,12)],[(59,4),(65,5),(70,10),(76,10),(81,5),(86,4),(89,6)],
 [(69,8),(71,4),(74,3),(77,5)]
]

def flourish(guides,width):
    # Four samples between control points retain the narrow incised return
    # along the lower side. Single tips are joined after cutting each panel.
    im=Image.new('L',(width*4,16*4))
    d=ImageDraw.Draw(im)
    for seq in guides:
        p=v([seq[0],*seq,seq[-1]])
        points=[]
        for a,b,c,t in zip(p,p[1:],p[2:],p[3:]):
            for u in np.arange(0,1,.125):
                q=b+.5*u*((c-a)+u*((2*a-5*b+4*c-t)+u*(3*b-3*c+t-a)))
                points.append(tuple(np.round(4*q).astype(int)))
        points.append(tuple(4*v(seq[-1])))
        d.line(points,fill=255,width=6 if len(seq)>7 else 5,joint='curve')
    return np.array(im)
CARVING=[flourish(SIDE_VINE,128),flourish(CROWN_VINE,92)]

def carve(b,arm,side,j):
    # East UV runs from +Z to -Z. Mirroring the brush, never the UVs, lets
    # the raised sweep continue past the buried ends at each joint.
    vert=arm.startswith(('keel','crown'))
    stations=([0,16,34,51,68,83,99,112,123] if not vert else [0,10,20,30,42,54,64,74,83])
    start,finish=stations[j-1:j+1]
    s=1-b.u if side=='east' else b.u
    y=b.v
    if (vert and side=='west') or (not vert and (side=='east')==(arm.startswith('starboard'))):
        y=1-y
    x=start-1.25+(finish-start+2.5)*s
    master=CARVING[int(vert)]
    def cut(yshift=0,xshift=0):
        ix=(4*(x+xshift)).astype(int).clip(0,master.shape[1]-1)
        iy=(4*(y*16+yshift)).astype(int).clip(0,63)
        return master[iy,ix]>0
    b.tone[:]=2
    b.dab(y>.76,1,126)
    b.dab((y<.27)&(s>.18),3,130)
    b.dab(cut(-1.05,-.38),0,122)
    b.dab(cut(),1,124)
    b.dab(cut(1.2,.24),4,132)
    b.dab(cut(1.47,.30)&(y<.5)&(s<.64),5,134)
    b.dab(y<.085,3,130)
    if j in (2,4,6):
        b.dab((y<.094)&(s>.2)&(s<.72),5,133)

def surface_points(e,side,w,h):
    """World points at texel centres, for a wrap or relief shared across cubes."""
    a,c=v(e['from']),v(e['to'])
    corners=np.array([np.where(np.array([1,2,4]) & i,c,a) for i in bb.FACES[side]])
    y,x=np.indices((h,w))
    p=(corners[0]+(corners[1]-corners[0])*(x[...,None]+.5)/w+
       (corners[2]-corners[0])*(y[...,None]+.5)/h)
    return (p-v(e['origin']))@rot(*e['rotation']).T+e['origin']

def leather(b,e,g,side):
    # Soot settles in the lower turn of the wrap. The binding, palm sides and
    # finger stops share the same grip-space seam instead of restarting per face.
    p=surface_points(e,side,b.w,b.h)
    if g=='pistol_grip':
        x,y,z=np.moveaxis((p-[0,-1.41,-11.95])@rot(19,0,0),-1,0)
        line=-4*y+1.64*z+.38*x
        cuts=[4.8,10.6,16.6,22.05,27.85]
    else:
        x,y,z=np.moveaxis(p,-1,0)
        pad=(g=='folding_stock')
        line=(z+27)*4+.6*x if pad else z*4+1.5*x
        cuts=[3,27] if pad else [2.8,8.3,14.8,21.5,26.]
    b.tone[:]=2
    b.height[:]=127
    for j,c in enumerate(cuts):
        b.dab((line>=c-2.65)&(line<c-.8),3,130)
        b.dab((line>=c-.8)&(line<c+.55),1,123)
        b.dab((line>=c+.55)&(line<c+1.46),1 if g=='support_handguard' else 0,122)
        if j in (1,2,4):
            b.dab((line>=c-2.18)&(line<c-1.05)&(z<.58),4,132)
    if e['name']=='leather_binding' and b.h>=2:
        b.dab(b.y==0,3,131)
    if not (b.tone>=2).any() or min(b.w,b.h)<2:
        b.tone[:]=2
        b.height[:]=127

def drum_relief(b,e,side):
    # One asymmetric cut on each quadrant of the assembled octagonal cap.
    # The overlapping strips see the same engraving in the drum's plane.
    p=surface_points(e,side,b.w,b.h)
    y,z=(p[...,1]+3.86)*4,(p[...,2]+3.59)*4
    hi=np.maximum(abs(y),abs(z))
    lo=np.minimum(abs(y),abs(z))
    r=np.maximum(hi,(hi+lo)*.707107)
    b.tone[:]=2
    b.dab(y>3,3,130)
    b.dab((r>=6.12)&(r<7.25),0,122)
    b.dab((r>=7.25)&(r<8.3),4,131)
    b.dab((r>=8.3)&(y<0),1,125)
    b.dab((lo<1.22)&(hi>5.1),1,124)
    b.dab((lo<1.35)&(hi>7.54),4,133)
    b.dab((y>5.5)&(z>1.5)&(z<5.5)&(r>=7.2)&(r<8.5),5,134)

def iron(b,e,side,g,salt):
    # Work along the grain, with distinct chisel strokes for the long flats,
    # broad shoulders, socket blocks, and the fine longitudinal thorn facets.
    name=e['name']
    tall=b.h>b.w
    u,t,x,y,w,h=(b.v,b.u,b.y,b.x,b.h,b.w) if tall else (b.u,b.v,b.x,b.y,b.w,b.h)
    edge=e['color']==2 or name in ('rolled_arris','chased_hook','outer_cusp')
    dark=name in ('bore_floor','touch_hole','hot_chamber','channel','buttpad','drawn_steel')
    tine=name.startswith('lancet_')
    lit=side in ('west','up','south')
    field=3 if edge else 2
    if dark:field=0 if name!='drawn_steel' else 1
    if tine:field=2 if name[-1] in '123' else 3
    b.tone[:]=field
    b.height[:]=127
    if dark:
        if name=='drawn_steel' and w>=18:
            b.dab((u>.17)&(u<.36),2,129)
            b.dab((u>.79)&(u<.9),3,130)
        return
    if name=='cover' and side in ('east','west'):
        drum_relief(b,e,side)
        return
    if g=='drop_magazine' and name=='cylinder' and side not in ('east','west'):
        b.dab((b.u<.2)|(b.u>.8),1,124)
        b.dab((b.u>.21)&(b.u<.31),4,132)
        b.dab((b.v>.65)&(b.u>.36)&(b.u<.79),1,126)
    if h>=4:
        b.dab(t+.25*u>.91,max(0,field-1),125)
        b.dab((t<.42)&(u<.72-.41*t),field+1,129)
    if w>5 and h>=3:
        start=(.11,.54,.23,.38,.65,.26,.47)[salt%7]
        run=u+.19*t-start
        b.dab((run>0)&(run<.22)&(t<.78),min(4,field+1),129)
        if h>=6:
            b.dab((run>.084)&(run<.16)&(t<.47),min(5,field+2),130)
            b.dab((t>.7)&(u<.36)&(x>0),max(0,field-2),124)
        if h>=9:
            b.dab((t>.61)&(u-.2*t>.48)&(u-.2*t<.65),1,125)
    if tine and h>1:
        b.dab(y==h-1,2 if h<=3 else 1,124)
        b.dab((y==0)&(u<.82),4 if lit else 3,131)
        if h>=4 and w>=5:
            b.dab((y==0)&(u<.36),5,133)
            b.dab((x==0)&(y>=2),1,124)
        return
    if name in ('lock_plate','rear_fall','lancet','forward_cheek','cheek','wrist','spine') and w>=13 and h>=4:
        # Long swept ogee on the side plates, with a return cut under the comb.
        along=(1-u if side=='east' else u)
        arc=np.interp(along,[0,.14,.30,.49,.65,.84,1],[.62,.6,.32,.47,.72,.45,.40])
        groove=y+.5-h*arc
        b.dab((groove>-.44)&(groove<1.29),1,122)
        b.dab((groove>-1.5)&(groove<=-.44),4,132)
        b.dab((groove<-1.45)&(along>.5)&(along<.75),2,128)
    if name in ('muzzle_spur','fluted_bell','beak','breech_band') and w>=5:
        b.dab((t>.43)&(t<.77),2 if h<=3 else 1,124)
        b.dab((t<.31)&(u>.16),4,132)
        b.dab(u>.9,1,125)
    if h>=2:
        # Worn edges stop short at the mortise. Do not frame each cube.
        b.dab((y==0)&(u<(.85 if lit else .62)),4 if edge or lit else 3,131)
        if h>=3 and w>=4:
            k=[.04,.29,.55,.13,.43][salt%5]
            b.dab((y==0)&(u>=k)&(u<k+max(.19,2/w)),5 if lit or edge else 4,133)
            if edge and w>=8 and lit:
                b.dab((y==0)&(x>=1)&(x<4),6,134)
            if h>4:
                b.dab((y==h-1)&(u>.5),1,124)
    elif w>=5:
        b.dab((u>=.23)&(u<.5),min(5,field+1),131)
        b.dab((u>.74),max(1,field-1),126)

def paint(e,g,side,w,h,seed):
    name=e['name']
    b=ink.Brush(w,h,side,seed)
    mat=IRON
    if name.startswith(('arc_','volute_')) or name=='sight_arch':
        mat=INDIGO
        b.tone[:]=2
        if name.startswith(('arc_','volute_')) and side in ('east','west') and int(name.split('_')[1])<=8:
            carve(b,g,side,int(name.split('_')[1]))
        else:
            u,t=(b.v,b.u) if h>w else (b.u,b.v)
            b.dab(t>.71,1,125)
            b.dab((t<.39)&(u>.19),3,130)
            b.dab((t<.22)&(u>.32)&(u<.74),4,132)
    elif e['color']==4:
        mat=LEATHER
        leather(b,e,g,side)
    elif e['color']==3 and name in ('breech_band','rosette','pin','track_key','escutcheon','bushing'):
        mat=GOLD
        b.tone[:]=2
        b.dab(b.v<.48,3,130)
        b.dab((b.v<.26)&(b.u<.7),4,132)
        b.dab((b.v>.72)&(b.u>.22),1,124)
    else:
        iron(b,e,side,g,seed)
    tile=b.finish(mat)
    if mat==LEATHER and ink._edge_test(tile.maps['albedo'][:,:,:3])[0]:
        b.dab(b.y==0,2,127)
        tile=b.finish(mat)
    return tile

def energy_tiles(w,h):
    # A single texel across the 3-texel recess. Two pools of light separated
    # by cold steel. The green-black substrate is wholly dark when at rest.
    b=ink.Brush(w,h,'up',0)
    b.tone[:]=0
    cut=(b.x==w//2)&(((b.v>.19)&(b.v<.51))|((b.v>.55)&(b.v<.79)))
    b.dab(cut,3,124)
    b.dab(cut&(b.v>.37)&(b.v<.63),4,125)
    tile=b.finish(SIGHT)
    tile.maps['emissive'][:]=0
    tile.maps['emissive'][cut]=[115,196,186]
    tile.maps['emissive'][cut&(b.v>.37)&(b.v<.63)]=[163,231,220]
    return tile

def atlas(doc):
    groups=faces_by_group(doc)
    tiles,uvs={},{}
    rail=None
    for i,e in enumerate(doc['elements']):
        size=np.maximum(1,np.floor(4*(v(e['to'])-e['from'])+.5)).astype(int)
        for j,(side,axes) in enumerate(FACE_AXES.items()):
            w,h=map(int,size[list(axes)])
            k=(i,side)
            tile=paint(e,groups[e['uuid']],side,w,h,7*i+j)
            if e['name']=='channel' and side=='up':
                rail=k
            tiles[k]=tile
    cold=dict(tiles)
    tiles[rail]=energy_tiles(*cold[rail].size)
    # The four reserved swatches are only sampled by the transient jet.
    # They do not replace or illuminate a muzzle tile.
    for j,(part,z,x,y,d,tone) in enumerate(FLAME):
        b=ink.Brush(4,4,'south',0)
        b.tone[:]=tone
        jet=b.finish(EMBER)
        jet.maps['emissive'][:]=[(177,51,17),(255,124,41),(255,232,184),(255,250,226)][j]
        tiles[part]=jet
    base=dict(albedo=[18,19,25,255],normal=[128,128,255],roughness=148,
              height=128,metallic=0,emissive=[0,0,0])
    def fresh():
        return {k:np.full((N,N)+np.shape(a),a,np.uint8) for k,a in base.items()}
    off,on=fresh(),fresh()
    skyline=np.zeros(N,int)
    footprint=np.zeros((N,N),np.uint8)
    def assign(dst,t,box):
        for c,p in t.maps.items():
            dst[c][box]=np.pad(p,[(2,2),(2,2)]+[(0,0)]*(p.ndim-2),mode='edge')
    for k,tile in sorted(tiles.items(),key=lambda kv:-max(kv[1].size)):
        w,h=tile.size
        tops=np.lib.stride_tricks.sliding_window_view(skyline,w+6).max(1)
        x=int(tops.argmin())
        y=int(tops[x])
        skyline[x:x+w+6]=y+h+6
        assert y+h+6<=N
        uvs[k]=[x+2,y+2,x+w+2,y+h+2]
        block=np.s_[y:y+h+4,x:x+w+4]
        assign(on,tile,block)
        if k in cold:
            assign(off,cold[k],block)
            i,side=k
            doc['elements'][i]['faces'][side]=dict(uv=uvs[k],texture=0)
        if k==rail or isinstance(k,str):
            owner=1 if k==rail else 2+[m[0] for m in FLAME].index(k)
            footprint[block]=np.where(on['emissive'][block].any(2),owner,0)
    print('Packing height',max(skyline),flush=True)
    def store_channel(name,data):
        dest=TEX/(name+'.png')
        tmp=TEX/('.'+name+'.png')
        ink.save_channel(tmp,name.split('_')[-1],data)
        tmp.replace(dest)
        return np.asarray(Image.open(dest))
    def check(bank,mat,prefix):
        mat['mer']=np.dstack([mat['metallic'],mat['emissive'].max(2),mat['roughness']])
        reload={k:store_channel(prefix+k,img) for k,img in mat.items()}
        return ink.audit_deai_textures(bank,uvs={k:uvs[k] for k in bank},atlas=reload)
    report=check(tiles,on,'')
    report['dormant']=check(cold,off,'dormant_')
    assert not off['emissive'].any()
    assert not on['emissive'][footprint==0].any()
    widths=(tiles[rail].maps['emissive'].any(2)).sum(1)
    assert max(widths)==1
    frames=[]
    for j,(m,n) in enumerate(zip([1,.98,.94,.89,.87,.90,.95,.99],[1,.93,.82,.91,1,.89,.81,.94])):
        value=np.where(footprint==1,m,n)
        frame=np.rint(on['emissive']*value[:,:,None]).astype(np.uint8)
        assert not frame[footprint==0].any()
        frames.append(frame)
    strip=store_channel('emissive_anim',np.concatenate(frames))
    assert ink.pixel_defects(strip,'emissive')==(0,0)
    store_channel('emission_zones',footprint*40)
    report.update(cube_faces=len(cold),effect_swatches=len(FLAME),ppu=4,padding=2,
                  rail_uv=uvs[rail],rail_texels=int(sum(widths)),rail_max_width=int(max(widths)),
                  fx_uv={n:uvs[n] for n,*_ in FLAME},unauthorized_emission_pixels=0,
                  flipbook=dict(frames=8,fps=10,orphans=0,checkers=0,leaks=0))
    return report

def attach(doc):
    doc.update(name='Gogmazios_LBG',model_identifier='bethorned_agony',textures=[],texture_groups=[],
               resolution=dict(width=N,height=N))
    def embed(k,ch,group=None):
        path=TEX/(k+'.png')
        w,h=Image.open(path).size
        entry=dict(name=path.name,uuid=uid(k),id=str(len(doc['textures'])),internal=True,path='',
                   visible=True,file_format='png',render_mode='default',width=w,height=h,uv_width=N,
                   uv_height=N,pbr_channel=ch,source='data:image/png;base64,'+
                   base64.b64encode(path.read_bytes()).decode())
        if group:
            entry['group']=uid(group)
        if k=='emissive_anim':
            entry.update(fps=10,frame_time=2,frame_order_type='loop',render_mode='emissive')
        doc['textures'].append(entry)
    for group,prefix in [('Bethorned • cold steel','dormant_'),('Bethorned • peak response','')]:
        doc['texture_groups'].append(dict(uuid=uid(group),name=group,is_material=True,material_config={}))
        for ch in ('albedo','normal','height','mer'):
            embed(prefix+ch,'color' if ch=='albedo' else ch,group)
    for k in ('roughness','metallic','emissive','emissive_anim','emission_zones'):
        embed(k,'color')

def export():
    doc=json.loads(W1.read_text())
    moves(doc)
    report=atlas(doc)
    attach(doc)
    put(MODEL,json.dumps(doc,separators=(',',':'),ensure_ascii=False).encode())
    report.update(readback(bb.BBScene(MODEL)))
    put(REPORT,(json.dumps(report,indent=2)+'\n').encode())
    print('Saved',MODEL,flush=True)


# ---- Studio. The GGX material and its shadow maps use the bundled previewer.
# A planar ray intersection supplies the same hit record for perspective shots.
def perspective(quads,w,h,dist,center,span,margin):
    corners=np.vstack([q[0] for q in quads])
    mid=v(center) if center is not None else (corners.max(0)+corners.min(0))*.5
    eye=mid+Z*dist
    points=corners-eye
    flat=points[:,:2]*(dist/np.maximum(.01,-points[:,2:3]))
    scale=w/span if span else min([w,h]/np.ptp(flat,axis=0))/margin
    offset=v([w,h])*.5
    if center is None:
        offset-=(flat.max(0)+flat.min(0))*.5*[scale,-scale]
    depth=np.full((h,w),np.inf,dtype=np.float32)
    hit=np.zeros((h,w,14),np.float32)
    for vs,uv,_ in quads:
        p=vs-eye
        du=vs[3]-vs[0]
        dv=vs[1]-vs[0]
        n=np.cross(dv,du)
        m=n@p[0]
        if m>=-1.e-8 or p[:,2].max()>=-.01:continue
        screen=p[:,:2]*(-dist/p[:,2:3])*[scale,-scale]+offset
        x,y=np.maximum(0,np.floor(screen.min(0)).astype(int))
        X,Y=np.minimum([w,h],np.ceil(screen.max(0)).astype(int))
        if x>=X or y>=Y:continue
        ypix,xpix=np.ogrid[y:Y,x:X]
        sx=(xpix+.5-offset[0])/scale
        sy=(offset[1]-ypix-.5)/scale
        with np.errstate(divide='ignore',invalid='ignore'):
            delta=m/(sx*n[0]+sy*n[1]-dist*n[2])
            def coord(axis):
                return ((axis[0]*sx+axis[1]*sy-dist*axis[2])*delta-axis@p[0])/(axis@axis)
            a,b=coord(du),coord(dv)
        rect=np.s_[y:Y,x:X]
        ok=(delta>0)&(delta<depth[rect])&(a>=0)&(a<=1)&(b>=0)&(b<=1)
        if not ok.any():continue
        depth[rect][ok]=delta[ok]
        a,b=a[ok,None],b[ok,None]
        t=np.floor(uv[0]+np.minimum(.999999,np.hstack([a,b]))*(v(uv[2])-uv[0]))
        hit[rect][ok]=np.hstack((vs[0]+a*du+b*dv,t,
            np.broadcast_to(np.r_[ggx.unit(du),-ggx.unit(dv),ggx.unit(n)],(len(a),9))))
    mask=np.isfinite(depth)
    return mask,hit[mask],eye,scale

def box_light(center,dims,uv):
    corners=v([center+np.where(np.array([1,2,4])&i,1.,-1.)*dims*.5 for i in range(8)])
    x,y,X,Y=uv
    return [(corners[[inds[j] for j in bb.QUAD_ORDER]],[(x,y),(x,Y),(X,Y),(X,y)],0)
            for inds in bb.FACES.values()]

def contact(mask,hit,scale):
    h,w=mask.shape
    yy,xx=np.nonzero(mask)
    field=np.full((h,w),-1000,np.float32)
    field[mask]=hit[:,2]
    answer=np.zeros(len(yy),np.float32)
    # Short-range, normal-weighted contact at armour laps and wrap edges.
    for start in range(0,len(yy),240000):
        sl=slice(start,start+240000)
        y,x=yy[sl],xx[sl]
        n=hit[sl,11:14]
        for width in (.11,.39,.84):
            r=max(2,round(width*scale))
            for dx,dy in [(0,1),(0,-1),(1,0),(-1,0),(1,1),(-1,1),(-1,-1),(1,-1)]:
                a,b=r*dx,r*dy
                dz=(field[(y+b).clip(0,h-1),(x+a).clip(0,w-1)]-hit[sl,2])*scale
                facing=(a*n[:,0]-b*n[:,1]+dz*n[:,2])/np.sqrt(a*a+b*b+dz*dz)
                answer[sl]+=np.maximum(0,facing-.08)/(1+(dz/(scale*1.5))**2)
    return 1-np.minimum(.55,answer*.078)

class Studio:
    def __init__(self):
        self.s=bb.BBScene(MODEL)
        self.stats=json.loads(REPORT.read_text())
        tex={t['name'][:-4]:p['arr'] for t,p in zip(self.s.bb['textures'],self.s.textures)}
        self.pulse=tex['emissive_anim'][:,:,:3].reshape(8,N,N,3)
        self.index=tex['emission_zones'][:,:,0]//40
        self.cold=dict(albedo=tex['dormant_albedo'],normal=tex['dormant_normal'][:,:,:3],
                       roughness=tex['dormant_mer'][:,:,2],metallic=tex['dormant_mer'][:,:,0])
        self.tex=tex

    def setup(self,clip,f):
        s=self.s
        q,_=s.collect_quads(clip,seconds(f))
        glint=control(s,clip,f,LIGHT)[0]
        scale=control(s,clip,f,FLASH,'scale')
        stage=int(f*10/FPS)%8
        strength=np.array([0,glint]+[min(1.,scale[2]*1.28)]*4)
        em=np.rint(self.pulse[stage]*strength[self.index][:,:,None]).astype(np.uint8)
        mats=dict(self.cold,emissive=em)
        lamp=v([-120.,260.,370.])
        if scale.any():
            piv={g['name']:v(g['origin']) for g in s.groups.values()}
            root=piv[ROOTB]
            M=rot(*control(s,clip,f,ROOTB,'rotation'))
            shift=control(s,clip,f,ROOTB)+root-M@root
            origin=piv[FLASH]+control(s,clip,f,'barrel_recoil')
            lamp=M@(origin+Z*1.9)+shift
            for name,*_ in FLAME:
                g='jet_'+name
                center=origin+scale*(piv[g]-piv[FLASH])
                size=scale*control(s,clip,f,g,'scale')
                for corners,uv,idx in box_light(center,size,self.stats['fx_uv'][name]):
                    q.append((corners@M.T+shift,uv,idx))
        return q,mats,lamp

    def shot(self,w,h,eye,clip=AIM,f=0,roll=0,distance=None,center=None,span=None,
             margin=1.072,hero=False,bg=(231,230,224),aa=1.,exposure=1.):
        q,mats,lamp=self.setup(clip,f)
        W,H=round(w*aa),round(h*aa)
        basis=rot(0,0,roll)@np.stack(bb.build_camera_basis(v(eye)))
        q=[(p@basis.T,u,k) for p,u,k in q]
        if distance:
            mask,hits,cam,scale=perspective(q,W,H,distance,basis@v(center) if center is not None else None,span,margin)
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
        coverage=contact(mask,hits,scale)
        yy,xx=np.ogrid[:H,:W]
        if hero:
            u,vv=xx.astype(np.float32)/W,yy.astype(np.float32)/H
            mist=np.exp(-2.47*((u-.48)**2+1.12*(vv-.48)**2))
            amber=np.exp(-10*((u-.83)**2+(vv-.74)**2))
            bgpixels=v([37,42,51]).astype('float32')+mist[:,:,None]*np.float32([105,107,109])
            bgpixels+=amber[:,:,None]*np.float32([16,8,0])
            out=np.rint(bgpixels).astype(np.uint8)
        else:
            out=np.full((H,W,3),bg,np.uint8)
        y,x=np.nonzero(mask)
        bloom=np.zeros_like(out)
        for i in range(0,len(hits),360000):
            sl=slice(i,i+360000)
            data=hits[sl]
            view=ggx.unit(cam-data[:,:3]) if distance else Z
            color,em=ggx.shade(q,data,view,mats,basis@lamp)
            u,t=data[:,3:5].astype(int).T
            # Large cool bounce to separate iron faces from the midnight enamel.
            n=ggx.unit(np.einsum('ni,nij->nj',mats['normal'][t,u].astype(float)/127.5-1,
                                 data[:,5:].reshape(-1,3,3)))
            nv=ggx.dot(n,view)
            rim=(1-nv)**3*(.22+.78*np.maximum(0,n[:,1:2]))
            metal=mats['metallic'][t,u,None]/255.
            color+=rim*(.15+.85*metal)*[.052,.067,.101]
            color*=exposure*coverage[sl,None]
            # Roll down only the specular peaks of dark non-emitting steel.
            # Preserve chroma at glancing angles including the top return.
            intensity=color.max(1,keepdims=True)
            shine=np.maximum(0,intensity-.132)
            color*=np.where(metal>.55,(intensity-shine+.117*shine/(shine+.117))/np.maximum(1.e-7,intensity),1)
            excess=np.maximum(0,color-.44)
            curve=np.minimum(color,.44)+.56*excess/(excess+.56)
            rgb=np.where(curve<.0031308,curve*12.92,1.055*curve**(1/2.4)-.055)
            out[y[sl],x[sl]]=np.rint(255*rgb).clip(0,255).astype('uint8')
            bloom[y[sl],x[sl]]=np.rint(255*em).clip(0,255).astype('uint8')
        image=Image.fromarray(out)
        if clip==FIRE and f in self.stats['firing_frames']:
            from PIL import ImageChops
            for radius,gain in [(.15,.29),(.41,.36)]:
                blur=Image.fromarray(bloom).filter(ImageFilter.GaussianBlur(radius*scale))
                image=ImageChops.add(image,blur.point(lambda t:t*gain))
        return image.resize((w,h),Image.Resampling.LANCZOS) if aa!=1 else image


# ---- Presentation plates ----
BLACK='#191e28'
PAPER=(235,233,226)
LIMESTONE=(224,225,221)
BRONZE='#c6a676'
INK='#232935'
SLATE='#565c66'
UMBER='#806340'
RULE='#a6a599'
def label(im,x,y,t,size=42,colour=INK,font='sans',anchor='lm'):
    families={'sans':['DIN Alternate Bold.ttf','Arial Bold.ttf','DejaVuSans.ttf'],
              'book':['Baskerville.ttc','Georgia.ttf','DejaVuSerif.ttf']}
    for fn in families[font]:
        try:
            face=ImageFont.truetype(fn,size)
            break
        except OSError:
            face=ImageFont.load_default()
    ImageDraw.Draw(im).text((x,y),t,fill=colour,font=face,anchor=anchor)

def heading(im,title,sub,size=1.):
    w,h=im.size
    d=ImageDraw.Draw(im)
    S=lambda a:round(size*a)
    d.rectangle((0,0,w,S(212)),fill=BLACK)
    d.rectangle((0,S(207),w,S(212)),fill=BRONZE)
    # Compass and diamond on the same centre as the W1 proof mark.
    for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
        d.polygon([(S(130+dx*r-dy*l),S(104+dy*r+dx*l)) for r,l in
                   ((13,0),(34,9),(79,0),(34,-9))],fill=BRONZE)
    for r,col in [(65,BRONZE),(62,BLACK),(12,PAPER)]:
        # Only outline the two large diamonds.
        pts=[(S(130+dx*r),S(104+dy*r)) for dx,dy in ((1,0),(0,1),(-1,0),(0,-1))]
        if r>20:d.line(pts+[pts[0]],fill=col,width=S(2))
        else:d.polygon(pts,fill=col)
    label(im,S(252),S(59),'G O G M A Z I O S     /     L I G H T   B O W G U N',S(31),BRONZE)
    label(im,S(246),S(139),'Bethorned Agony',S(104),PAPER,'book')
    label(im,w-S(64),S(76),title,S(51),PAPER,anchor='rm')
    label(im,w-S(64),S(145),sub,S(35),BRONZE,anchor='rm')

def caption(im,x,y,num,words,tag='',width=0,night=False):
    label(im,x+44,y+59,f'{num:02d}',55,BRONZE if night else UMBER,'book')
    ImageDraw.Draw(im).line((x+123,y+39,x+123,y+78),fill=RULE,width=2)
    label(im,x+158,y+59,words,40,PAPER if night else INK)
    if tag:label(im,x+width-42,y+59,tag,32,BRONZE if night else SLATE,anchor='rm')

HERO=dict(eye=(-.585,.49,1),distance=101,roll=7.5,margin=1.089)
def hero(s):
    picture=s.shot(3264,2496,**HERO,hero=True,aa=1.19,exposure=1.08)
    save_image(PRE/'pbr_hero.png',picture)

def gallery(s):
    W,H=4376,4472
    image=Image.new('RGB',(W,H),PAPER)
    d=ImageDraw.Draw(image)
    heading(image,'W2    /    FORGED STEEL','415 CUBES     /     56.45 BB SPAN     /     24 FPS')
    # Keep the hero image free of titles and put the labels in the proof.
    y0,y1,y2=212,2062,3380
    x1,x2=2372,2188
    d.rectangle((0,y1,W,y2),fill=LIMESTONE)
    def pane(bounds,caption_text,index,eye,tag='',**kwargs):
        x,y,r,b=bounds
        caption(image,x,y,index,caption_text,tag,r-x)
        im=s.shot(r-x,b-y-114,eye,aa=1.22,bg=LIMESTONE if y==y1 else PAPER,**kwargs)
        image.paste(im,(x,y+114))
        print('Studio view',index,flush=True)
    pane((0,y0,x1,y1),'DEPLOYED    /    FRONT THREE-QUARTER',1,(-.545,.483,1),
         distance=114,roll=6.5,exposure=1.065)
    pane((x1,y0,W,y1),'DEPLOYED    /    SIDE PROFILE',2,(-1,0,0),'−X',margin=1.073)
    pane((0,y1,x2,y2),'AIMING    /    DOWN THE SIGHTS',3,(0,.082,-1),'1 TEXEL    /    RAIL',
         distance=33.6,center=(0,3.74,10),span=75.4)
    pane((x2,y1,W,y2),'SHEATHED    /    FOLDED CARRY',4,(1.13,1.14,-.65),'21.74 BB WIDE',
         clip=CARRY,roll=7)
    pane((0,y2,x2,H),'FLUTED MUZZLE, HINGES & ENGRAVED RETURN',5,(-.201,.21,1),
         center=(-10.85,.19,10.5),span=42.15,distance=96,roll=1,exposure=1.08)
    pane((x2,y2,W,H),'WRAPPED GRIP, TRIGGER GUARD, DRUM & STOCK',6,(-.97,-.16,-.226),
         center=(0,-2.53,-12.21),span=33.7,distance=67,exposure=1.065)
    for y in [y1,y2]:d.line((0,y,W,y),fill=RULE,width=3)
    for x,a,b in [(x1,y0,y1),(x2,y1,H)]:d.line((x,a,x,b),fill=RULE,width=2)
    save_image(PRE/'showcase_sheet.png',image)

def strip(s):
    w,h,head=1280,1148,193
    im=Image.new('RGB',(w*3,h*2+head),PAPER)
    heading(im,'W2    /    MOTION STUDIES','24 FPS     /     FRAME NUMBERS LOCAL TO EACH CLIP',.91)
    d=ImageDraw.Draw(im)
    spec=[
        ('FOLDED CARRY',CARRY,0,(.99,1.13,-.88),dict(roll=-5)),
        ('STOCK LOCK',DEPLOY,11,(.99,1.13,-.88),dict(roll=-5)),
        ('LIMBS UNFURL',DEPLOY,19,(.75,1.45,-.91),dict(roll=-4)),
        ('AIMING',AIM,0,(-.56,.47,1),dict(roll=6,distance=103)),
        ('RAPID FIRE',FIRE,9,(-.95,.87,.30),dict(roll=-15,hero=True)),
        ('DRUM RETURN',RELOAD,17,(-.91,-.04,-.27),dict(center=(0,-3.1,-10),span=38,distance=79))]
    for j,(title,clip,f,eye,params) in enumerate(spec):
        x,y=w*(j%3),h*(j//3)+head
        dark=clip==FIRE
        if dark:d.rectangle((x,y,x+w,y+h),fill=BLACK)
        caption(im,x,y,j+1,title,f'F{f:02d}',w,dark)
        shot=s.shot(w,h-116,eye,clip,f,aa=1.36,bg=PAPER,**params)
        im.paste(shot,(x,y+116))
        print('Motion frame',j+1,flush=True)
    for x in (w,2*w):d.line((x,head,x,im.height),fill=RULE,width=2)
    d.line((0,h+head,w*3,h+head),fill=RULE,width=3)
    save_image(PRE/'morph_strip.png',im)

def channels(s):
    # Project the actual sampled channels on the same pose and silhouette.
    # Insets below each use nearest sampling of the same run of engraved steel.
    w,h,head=1216,1190,187
    image=Image.new('RGB',(3*w,head+2*h),BLACK)
    heading(image,'W2    /    MATERIAL CHANNELS','768 × 768     /     4 PX PER BB     /     2 PX PADDING',.88)
    d=ImageDraw.Draw(image)
    q,_=s.s.collect_quads(AIM)
    basis=rot(0,0,6)@np.stack(bb.build_camera_basis(v([-.52,.43,1.])))
    q=[(p@basis.T,uv,t) for p,uv,t in q]
    W,H=w,816
    mask,hits=ggx.raster(q,ggx.camera(Z,q,W,H,1.035),W,H)
    u,t=hits[:,3:5].astype(int).T
    groups=faces_by_group(s.s.bb)
    faces=[e['faces']['east']['uv'] for e in s.s.elements.values()
           if e['name'].startswith('arc_') and groups[e['uuid']].startswith('port_')]
    ftiles=[(slice(y,Y),slice(x,X)) for x,y,X,Y in faces]
    settings=[
        ('ALBEDO','albedo','sRGB'),('NORMAL','normal','TANGENT  +Y'),('HEIGHT','height','RAW    /    DETAIL ×8'),
        ('ROUGHNESS','roughness','LINEAR'),('METALLIC','metallic','LINEAR'),('EMISSIVE','emissive','PEAK RGB')]
    for i,(title,k,tag) in enumerate(settings):
        x,y=(i%3)*w,head+(i//3)*h
        caption(image,x,y,i+1,title,tag,w,True)
        raw=s.tex[k][:,:,:3]
        plate=np.full((H,W,3),[45,51,62],np.uint8)
        plate[mask]=raw[t,u]
        image.paste(Image.fromarray(plate),(x,y+100))
        if k!='emissive':
            label(image,x+48,y+954,'PORT LIMB    /    ENGRAVED FACES',27,BRONZE)
            xx=x+49
            for sl in ftiles:
                arr=raw[sl][:,::-1]
                if k=='height':arr=np.clip(128+(arr.astype(int)-128)*8,0,255).astype('uint8')
                chip=Image.fromarray(arr).resize((arr.shape[1]*8,arr.shape[0]*8),Image.Resampling.NEAREST)
                image.paste(chip,(xx,y+1061-chip.height//2))
                xx+=chip.width+7
        else:
            label(image,x+48,y+954,'RAIL    /    8 FRAMES AT 10 FPS',27,BRONZE)
            label(image,x+865,y+954,'JET    /    FIRE ONLY',27,BRONZE)
            a,b,A,B=s.stats['rail_uv']
            for z,frame in enumerate(s.pulse):
                cut=frame[b:B,a:A].transpose(1,0,2)
                image.paste(Image.fromarray(cut).resize((780,17),Image.Resampling.NEAREST),
                            (x+48,y+981+z*21))
                for j,(name,*_) in enumerate(FLAME):
                    xx,yy,_,_=s.stats['fx_uv'][name]
                    dx,dy=x+868+74*j,y+981+z*21
                    d.rectangle((dx,dy,dx+67,dy+16),fill=tuple(frame[yy,xx]))
        if i%3:d.line((x,y,x,y+h),fill=SLATE,width=2)
    d.line((0,head+h,w*3,head+h),fill=SLATE,width=2)
    save_image(PRE/'pbr_channels_sheet.png',image)

if __name__=='__main__':
    if '--preview' not in sys.argv:
        export()
    if '--export' not in sys.argv:
        studio=Studio()
        channels(studio)
        hero(studio)
        gallery(studio)
        strip(studio)
