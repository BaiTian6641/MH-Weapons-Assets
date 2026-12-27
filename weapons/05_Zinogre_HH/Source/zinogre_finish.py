"""W2. Bind the W1 solids, paint their six faces and export a self-contained Free project."""
import base64
import json
import math
from pathlib import Path
import numpy as np
from PIL import Image
import preview_bbmodel_fast as bb
import deai_mc_tex as tex

BASE = Path(__file__).resolve().parents[1]
TEX, PRE = BASE/'Textures', BASE/'Preview'
MODEL = BASE/'Model/Zinogre_HH.bbmodel'
LINK = MODEL.with_name('Zinogre_HH_V2.bbmodel')
N, F = 1024, 128
CARRY, DRAW, IDLE, PLAY, STOW = ('idle_sheathed_carry', 'draw_unsheathe', 'combat_idle',
                                 'recital_thunder_shred', 'sheathe_stow')
LENGTHS = {CARRY:72, DRAW:48, IDLE:72, PLAY:96, STOW:48}
PULSE = (.38, .5, .71, .92, 1., .8, .58, .43)
ROOT = 'usurpers_growl'
NECK = 'neck_fold_x'  # Retain the approved rig's UUID and binding.
CARRY_POSITION = np.array([5., -9., -4.8])
CARRY_ROTATION = np.array([5., -6., -139.])


def bind(s):
    """Seat small sliding light inserts inside the existing reeds and pickup housings."""
    ids = {g['name']:g for g in s.groups}
    ids[ROOT]['origin'] = (0,6.9,1)
    strings, inserts = [], []
    for idx,(key,name,clay,center,size,rotation) in enumerate(list(s.parts)):
        if '_string_' in name:
            heel = name.startswith('heel')
            parent = 'bridge_and_pickups' if heel else 'fretted_neck'
            pivot = center.copy()
            pivot[1] *= 2
            bone = s.bone('wire_'+name,parent,pivot.tolist())
            s.tree[parent].remove(key)
            s.tree[bone].append(key)
            strings.append((bone,int(name[-1])-1,float(pivot[1])))
        if name.startswith('lip_') and name.count('_')==2:
            # Lay the two cut edges into the scale at different depths and angles.
            _,lane,side = name.split('_')
            direction = int(side)*(1 if int(lane)<3 else -1)
            center += bb.matrix_zyx(*rotation) @ [int(side)*.095,.22*direction,-.068]
            size += [.17,.32,.04]
            rotation = np.array(rotation)+[3*direction, int(side)*16, 5*direction]
            s.parts[idx] = key,name,clay,center,size,rotation
        # Stagger matching facet ends on the underside of the horn. Preserve
        # the cutting profile and the exact common plane of both bearings.
        if name.startswith('edge_') and name.endswith('_heart') and 2 <= int(name.split('_')[1]) <= 8:
            size[2] *= .79
        if name.endswith('back_facet'):
            size[1] -= .048
        if name=='bass_lug':
            size[2] -= .038
        if name.startswith('pickup_') or name.startswith('rail_'):
            center[2] -= .085
        if name.startswith(('reed_','rail_')):
            rail = name.startswith('rail_')
            if rail:
                # Extend the back of the socket into the pickup without changing its face.
                center[2] -= .046
                size[2] += .092
            lane = int(name[-1]) + (6 if rail else 0)
            parent = 'bridge_and_pickups' if rail else 'resonance_slots'
            normal = bb.matrix_zyx(*rotation)[:,2]
            # Only the south face uses the flipbook. At rest all six faces are buried.
            pos = center+normal*(size[2]/2-.36)
            bone = s.bone('resonance_'+str(lane),parent,pos.tolist())
            dims = (3.06,.52,.38) if rail else (.485,size[1]-.17,.38)
            s.box(bone,'plasma_'+str(lane),3,pos,dims,rotation)
            inserts.append((bone,lane,normal))
    return strings,inserts


def ease(t):
    x = min(1.,max(0.,t))
    return x*x*(3-2*x)


def sling_pose(frame, duration, draw):
    """Lift off the back, swing the whole instrument around the grip and settle."""
    t = frame if draw else duration-frame
    # The grip leads the heavy soundbox on draw and trails it on return.
    angle = ease((t-6)/34)
    travel = ease((t-2)/37) if draw else ease((t-8)/36)
    arc = math.sin(math.pi*travel)**2
    lift = ease(t/12)*(1-ease((t-16)/24))
    settle = math.sin(math.pi*ease((t-34)/14)) if draw else -math.sin(math.pi*ease(t/12))
    pos = CARRY_POSITION*(1-travel) + [5.7*arc, 4.2*lift-.32*settle, 6.9*arc]
    rot = CARRY_ROTATION*(1-angle) + [9*lift, -31*arc, 2.2*settle]
    return pos,rot


def motion(s,strings,inserts):
    """Only the root moves during carry, draw and stow. Keep the neck rigid."""
    from build_zinogre_hh_v3 import uid
    ids = {g['name']:g['uuid'] for g in s.groups}
    clips = []
    for clip,count in LENGTHS.items():
        tracks = {}
        def key(bone,ch,v):
            track = tracks.setdefault(ids[bone],dict(name=bone,type='bone',
                                                    quaternion_interpolation=False,keyframes=[]))
            data = dict(zip('xyz',[str(round(float(x),14) or 0.) for x in v]))
            track['keyframes'].append(dict(uuid=uid(f'{clip}/{bone}/{ch}/{f}'), time=f/24,
                channel=ch, interpolation='linear', data_points=[data]))

        for f in range(count+1):
            phase = math.tau*f/count
            wave = math.sin(phase)
            lift = 1-math.cos(phase)
            if clip == CARRY:
                pos = CARRY_POSITION + [.055*wave,.085*lift,0.]
                rot = CARRY_ROTATION + [.26*wave,.19*lift,-.53*wave]
            elif clip == IDLE:
                pos,rot = (0,.119*lift,.04*wave),(.86*wave,.68*math.sin(phase*2),.68*wave)
            elif clip in (DRAW,STOW):
                pos,rot = sling_pose(f,count,clip==DRAW)
            else:
                phrase = ease(f/19)*(1-ease((f-71)/25))
                accent = sum(math.exp(-((f-strike)/3)**2) for strike in (19,33,48,64,73))
                pos = (1.78*phrase,phrase*(2.4+.57*accent),.54*math.sin(phase*3)*phrase)
                rot = ((-6+4*math.sin(phase*3))*phrase,(10+5*math.sin(phase*2))*phrase,
                       (-57-5*math.sin(phase*3)-3*accent)*phrase)
            key(ROOT,'position',pos)
            key(ROOT,'rotation',rot)
            key(NECK,'rotation',(0.,0.,0.))
            if clip != PLAY:
                continue
            for bone,i,end in strings:
                drift = 0.
                for t,direction in ((12,1),(27,-1),(42,1),(57,-1),(70,1)):
                    age = f-t-(i if direction==1 else 3-i)
                    if age>=0:
                        drift += direction*.119*math.exp(-age/6.1)*math.sin((1.39+.149*i)*age)
                drift *= ease((count-f)/9)
                key(bone,'rotation',(0,0,math.degrees(math.atan(drift/end))))
                key(bone,'scale',(1,math.hypot(1,drift/end),1))
            for bone,lane,normal in inserts:
                delay = (1,3,5,2,4,6,0,1)[lane]
                gate = ease((f-9-delay)/5)*(1-ease((f-76-delay)/8))
                vibration = .011*math.sin(f*1.98-lane*.78)
                reach = (.214 if lane>=6 else .239) + vibration
                key(bone,'position',normal*reach*gate)
            # The soundboard drives a short outward wave through the three mane layers.
            for i,bone in enumerate(('spinal_ruff','swept_undercoat','crest')):
                t = f-1.5*i
                displacement = sum(math.exp(-((t-strike)/3.1)**2) for strike in (19,33,48,64,73))
                key(bone,'position',np.array([-.104,.068,-.109])*displacement*phrase)
            key('back_rest','position',(0,0,.053*math.sin(f*1.83)*phrase))
        clips.append(dict(name=clip,uuid=uid(clip),length=count/24,snapping=24,
                          loop='loop' if clip in (CARRY,IDLE) else 'once', animators=tracks))
    return clips


# Pigment stops progress from occlusion to rim. Root and tip locks share the
# same cool ramp, while keratin and metal never share a surface response.
def recipes():
    specifications = {
        'jade_scale': ('0b2330 103b48 12555f 197479 2d9290 59b5a4 a1d4b4',(128,183),(4,18),69),
        'deep_scale': ('0c1f2e 112f40 154353 19596a 207380 419892 7dc1a6',(138,190),(2,15),62),
        'amber_chitin': ('42211c 64321e 854823 a96427 b8762c d4964a e5b36e',(163,201),(0,24),68),
        'wolf_silk': ('445f80 607e9b 89a5ba b1c6d5 cbdde3 e8ece8 fff6df',(225,234),(0,0),65),
        'indigo_wrap': ('151529 201f36 2b2846 393657 49446a 5d5d84 8983a0',(191,231),(0,0),45),
        'fingerboard': ('0b111e 101828 1c2638 283345 344155 43566b 748599',(145,195),(0,5),43),
        'cold_core': ('091927 0a2734 0c3641 0e434e 125664 227181 4c999a',(105,149),(4,12),49),
        'thunder': ('0d4152 13627b 118093 059eab 17c1d5 38dae6 74f1f5',(75,104),(0,0),100),
        'etched_iron': ('0e111c 161e2b 212e3c 303e50 4c5c70 768ca0 b5ccd4',(91,136),(162,210),76),
        'silver_wire': ('24263b 353a50 57667d 74879c 9aafbc cddfeb fdf9eb',(53,88),(210,234),48),
        'aged_brass': ('402429 623633 92502d b27437 d6984e f2c47a ffe6b0',(68,104),(210,233),48),
        'moonstone': ('132b40 1e495e 326079 5893a2 79b4b8 9fd6d3 c6ebe1',(96,128),(8,31),72)
    }
    for k,values in specifications.items():
        tex.RECIPES[k] = tex.Recipe(*values)
    tex.METALS.update(('silver_wire','aged_brass'))
    tex.EMISSIVES.add('thunder')


def surface(name,clay,side):
    if name.startswith('plasma_'):
        return 'thunder' if side=='south' else 'cold_core'
    if name.startswith('lip_') and name.count('_')==2:
        return 'jade_scale'
    if name.startswith('mortise_'):
        return 'deep_scale'
    if name.endswith('_fingerboard') or name=='scroll':
        return 'fingerboard'
    if name.startswith(('edge_','flange_','talon_','lip_','pommel_spike','beak','tip_facet')) or name=='horn_cap':
        return 'amber_chitin'
    if name.startswith(('octave_','crest_gem')):
        return 'moonstone'
    if '_string_' in name or name.startswith(('leader_','button_','screw_','saddle_','shaft_','bridge_bolt','fret_')):
        return 'silver_wire'
    if name.startswith(('tuner_', 'spool_')) or clay==1:
        return 'aged_brass'
    if clay==0 and (name.startswith(('dorsal','heel','slope','treble','cutaway','shoulder','haunch','bass_','neck_bed','soundbox')) or
                     name in ('mantle_08','mantle_10','mantle_12','cuirass_02','cuirass_08','keel')):
        return 'deep_scale'
    return ('jade_scale','amber_chitin','wolf_silk','etched_iron','cold_core','indigo_wrap')[clay]


def shell(b,name,side):
    """Broken scallops along each plate, picked out only on the leading shoulder."""
    lit = side in ('south','north','up')
    u,v = b.u,b.v
    if name.startswith('lip_'):
        # Long jade edges and chipped sallies around an open dark fissure.
        u = 1-u if name.endswith('_-1') else u
        b.tone[:] = np.where(u<.48,2,3) if lit else 2
        b.dab((v>.13)&(v<.51)&(u>.5),4,131)
        b.dab((v>.71)&(u<.55),1,124)
        b.dab((v>.62)&(u>.5),2,126)
        b.dab(v<.14,3,130)
        return
    if name.startswith('mortise'):
        b.tone[:] = 1 if lit else 2
        b.dab((u+v<.45)|(u+v>1.7),3,130)
        return
    if name.startswith(('mantle','haunch','shoulder','bass')) == (side=='south'):
        u = 1-u
    arch = v+.27*u-.18*np.cos(3*u)
    b.tone[:] = 3 if lit else 2
    b.dab(arch>.91,2 if lit else 1,126)
    b.dab((u<.37)&(arch<.54),4 if lit else 3,130)
    if min(b.w,b.h)<4:
        return
    # Each group of three or four lamellae leans toward the neck.
    if lit:
        r = b.rng
        for row, y in enumerate(range(-3,b.h,7)):
            start = -5 if row%2 else -1
            while start < b.w:
                span = r.choice((7,9,10,11))
                cx = start+span*.48
                d = (u*b.w-cx)/span
                ledge = (b.y-y - np.floor(2.3-6.6*d*d+2*d))
                short = (d>-.42)&(d<.46)
                b.dab(short&(ledge==2)&(d>-.23),1 if row%3 else 2,123)
                b.dab(short&(ledge==1)&(d<.28),4 if row%3 else 5,132)
                if r.random()<.47:
                    b.dab(short&(ledge==0)&(d>-.16)&(d<.18),5,132)
                start+=span
        if b.w>=8:
            b.dab((v>.69)&(u+v>1.58)&(u<.88),1,124)
            b.dab((u<.13)&(v<.54)&(v>.09),5,132)
    else:
        b.dab((u<.21)&(v<.61),3,130)
        b.dab((u>.58)&(v>.65),1,125)


def amber(b,name,side):
    """Cut lengthwise grain, dark growth folds and a satin hone into the horn."""
    u,v = b.u,b.v
    if side=='north':
        u = 1-u
    flank = side in ('south','north','east','west')
    step = 1 if 'honed' in name or 'point' in name else 0
    b.tone[:] = 3+step if flank else 2
    grain = u + .12*v - .21*(v-.32)**2
    b.dab(grain<.2,2+step,126)
    b.dab((grain>.53)&(grain<.82),4+step,130)
    if not flank:
        b.dab((u>.55)&(u+v<1.05),3,130)
        return
    for x in range(1,b.w,4):
        j = b.rng.uniform(.09,.47)
        stripe = (grain*b.w>=x-.36)&(grain*b.w<x+.68)
        b.dab(stripe&(v>j)&(v<j+.44), 2 if x%3 else 4,126 if x%3 else 131)
    b.dab((grain>.79)&(grain<.92)&(v<.36),5,131)
    b.dab((v<.09+.14*u)&(u>.23),1,123)
    b.dab((v<.067)&(u>.49),0,122)
    if min(b.w,b.h)>3:
        b.dab((u>.58)&(v>.76)&(v<.9),5,132)
        b.dab((grain>.58)&(grain<.7)&(v>.52)&(v<.78),6,132)


def fur(b,name,side):
    """Local +Y goes root to tip, even around the hooked underside of the bout."""
    tier = name.split('_')[-1]
    base = {'root':3,'sweep':4,'wisp':5}[tier]
    if tier!='wisp' and name.startswith(('train_','crest_','ruff_')) and side=='north':
        base -= 1
    if side=='down':
        base = max(1,base-2)
    elif side=='up':
        base = min(6,base+1)
    elif side in ('west','east'):
        base -= 1
    b.tone[:] = base
    if side in ('up','down'):
        b.dab(b.u+.26*b.v<.32, max(0,base-1),126)
        return
    # A long broken ice-blue shadow at the root bleeds out between light fibres.
    strand = b.u-.125*b.v+.08*(b.v-.43)**2
    b.dab((b.v>.52+.17*b.u),max(0,base-1),126)
    b.dab((b.v<.38)&(strand<.52),min(6,base+1),130)
    if tier=='root':
        b.dab((b.v>.71)&(strand>.37),max(0,base-2),124)
    for x in range(1,b.w,4):
        lo = b.rng.uniform(.06,.33)
        shaft = (strand*b.w>x-.26)&(strand*b.w<x+.89)
        b.dab(shaft&(b.v>lo)&(b.v<lo+.48),min(6,base+1),132)
        b.dab(shaft&(b.v>lo+.49),max(0,base-2),125)
    if b.w>5 and tier!='root':
        b.dab((b.x==b.w-2)&(b.v<.51),min(6,base+2),131)


def hardware(b,name,side,material):
    lit = side in ('up','south','west')
    u,v = b.u,b.v
    if '_string_' in name or name.startswith('leader_'):
        b.tone[:] = 4 if lit else 2
        b.dab((b.x==0)&(v<.82),5 if lit else 3,131)
        b.dab((v>.23)&(v<.41)&(b.x==0),6 if lit else 4,131)
        b.dab((v>.76)&(v<.85),3 if lit else 2,127)
        return
    bright = material!='etched_iron'
    b.tone[:] = 3 if lit else 2
    if min(b.w,b.h)>2:
        b.dab(u+1.4*v>1.62,1,125)
        b.dab((b.y==b.h-1)&(u<.48),2,126)
        b.dab((u+.32*v<.25)&(v<.78),4,130)
        if b.w>=5 and b.h>=5 and lit:
            slash = u+.52*v
            b.dab((slash>.55)&(slash<.87)&(v<.72),4,129)
            b.dab((slash>.62)&(slash<.78)&(v<.55),5,130)
    b.dab(b.y==0,4 if lit else 3,131)
    if bright and lit:
        b.dab((b.y==0)&(u<.36),6,134)
        b.dab((b.y==0)&(u>.77),5,132)
    if name.startswith('fret_'):
        b.dab(b.y==b.h-1,2,126)
        b.dab((b.y==0)&(u>.65),5,132)


def details(b,name,side,material):
    u,v = b.u,b.v
    if material=='indigo_wrap':
        b.tone[:] = 3 if side in ('south','north','up') else 2
        b.dab(v>.74,2,126)
        b.dab((v<.32)&(u<.64),4,130)
        b.dab((u+.42*v>.92)&(u+.42*v<1.14),2,127)
        if min(b.w,b.h)>3:
            b.dab((v<.2)&(u>.28)&(u<.53),5,131)
        return
    if material=='fingerboard':
        b.tone[:] = 2
        b.dab((u<.125)|(u>.9),4,131)
        b.dab((u>.29)&(u<.46)&(v>.27),1,126)
        b.dab((u>.65)&(u<.82)&(v<.74),3,129)
    else:
        b.tone[:] = 2 if material=='cold_core' else 4
        b.dab(v+.4*u<.46, b.tone[0,0]+1,130)
        b.dab(u+v>1.46,1 if material=='cold_core' else 3,125)


def paint(e,clay,side,w,h,seed):
    name = e['name']
    mat = surface(name,clay,side)
    b = tex.Brush(w,h,side,seed)
    endcap = (side=='up' and e['to'][1]==0) or (side=='down' and e['from'][1]==0)
    cheek = side in ('east','west') and (name.startswith('drum_') or '_ear_' in name or name=='hinge_leaf')
    if (endcap and not any(e['rotation'])) or cheek:
        b.tone[:] = 2
        return b.finish('etched_iron')
    if mat.endswith('scale'):
        shell(b,name,side)
    elif mat=='wolf_silk':
        fur(b,name,side)
    elif mat=='amber_chitin':
        amber(b,name,side)
    elif mat in ('etched_iron','aged_brass','silver_wire'):
        hardware(b,name,side,mat)
    elif mat=='thunder':
        # The luminous vein runs diagonally through the aperture. It has
        # two joined ends and an off-centre fork on the longer cuts.
        n = int(name[-1])
        length = max(w,h)
        stripe = np.array([[1,1],[2,4],[2,4],[5,5],[6,6],[5,3],[5,3],[2,2],[1,1]],'B')
        if length==6:
            stripe = stripe[[0,1,2,4,5,6]]
        if length==12:
            stripe = stripe[[0,1,2,3,3,4,4,5,6,6,7,8]]
        if length==7:
            stripe = stripe[[0,1,2,4,5,6,8]]
        if n%2:
            stripe = stripe[::-1,::-1]
        b.tone[:] = stripe.T if w>h else stripe
        b.height[:] = 125+b.tone
    else:
        details(b,name,side,mat)
    if mat!='thunder':
        # Keep a connected half-plane of the dominant value on clipped bevels.
        # Thin hardware retains its hot edge at the expense of the second bounce.
        tex.cluster(b.tone,b.height)
        counts = np.bincount(b.tone.ravel(),minlength=7)
        mid = counts.argmax()
        if counts[max(0,mid-1):mid+2].sum()*2 < w*h:
            b.tone[:] = b.tone.clip(max(0,mid-1),mid+1)
    return b.finish(mat)


def texture_book(s,project,write=True):
    recipes()
    tiles,uvs = {},{}
    sizes = []
    for i,e in enumerate(project['elements']):
        dx,dy,dz = np.maximum(2,np.floor(np.subtract(e['to'],e['from'])*4+.5)).astype(int).tolist()
        for side,(w,h) in zip(bb.FACES,[(dz,dy),(dz,dy),(dx,dz),(dx,dz),(dx,dy),(dx,dy)]):
            dynamic = e['name'].startswith('plasma_') and side=='south'
            sizes.append((not dynamic,-h,-w,i,side))
    fill = dict(albedo=[16,25,34,255],normal=[128,128,255],roughness=217,metallic=0,
                emissive=[0,0,0],height=128)
    atlas = {k:np.broadcast_to(np.array(c,np.uint8),(N,N)+np.shape(c)).copy() for k,c in fill.items()}
    strip = np.zeros((8,F,F,4),np.uint8)
    active = np.zeros((N,N),bool)
    owners = np.zeros((N,N),np.uint8)
    x=y=3
    row = 0
    for solid,nh,nw,i,side in sorted(sizes):
        w,h = -nw,-nh
        e = project['elements'][i]
        if x+w+3 > (N if solid else F):
            x,y,row = 3,y+row+7,0
        face = (e['name'],side)
        rect = [x,y,x+w,y+h]
        tile = paint(e,s.parts[i][2],side,w,h,17*i+list(bb.FACES).index(side))
        tiles[face],uvs[face] = tile,rect
        e['faces'][side] = dict(uv=rect,texture=int(not solid))
        pad = np.s_[y-2:y+h+2,x-2:x+w+2]
        owners[pad] += 1
        for k,src in tile.maps.items():
            atlas[k][pad] = np.pad(src,[(2,2),(2,2)]+[(0,0)]*(src.ndim-2),mode='edge')
        if not solid:
            active[pad] = True
            lane = int(e['name'][-1])
            level = .64 if lane>=6 else (1.,.87,.72)[lane%3]
            for t,strength in enumerate(PULSE):
                rgb = np.rint(atlas['emissive'][pad]*strength*level).astype('uint8')
                strip[t][pad] = np.dstack((rgb,np.full(rgb.shape[:2],32,'uint8')))
            # The static emission atlas shows the common peak, including falloff.
            tile.maps['emissive'] = strip[4,y:y+h,x:x+w,:3].copy()
            atlas['emissive'][pad] = strip[4][pad][:,:,:3]
        x,row = x+w+7,max(h,row)
    atlas['mer'] = np.dstack((atlas['metallic'],atlas['emissive'].max(2),atlas['roughness']))
    if write:
        TEX.mkdir(exist_ok=True)
        for k,v in atlas.items():
            tex.save_channel(TEX/(k+'.png'),k,v)
        tex.save_channel(TEX/'emissive_anim.png','emissive',strip.reshape(8*F,F,4))
    loaded = {k:np.asarray(Image.open(TEX/(k+'.png'))) for k in tex.CHANNELS}
    metrics = tex.audit_deai_textures(tiles,uvs=uvs,atlas=loaded)
    metrics['padded_overlaps'] = int((owners>1).sum())
    metrics['frame_pixels'] = F
    metrics['strip_fps'] = 10
    metrics['strip_frames'] = 8
    metrics['quiet_pct'] = round(sum(v['texels']*v['quiet_pct'] for v in metrics['materials'].values()
                                      if 'quiet_pct' in v)/sum(v['texels'] for v in metrics['materials'].values()
                                      if 'quiet_pct' in v),3)
    metrics['pixels_per_bb'] = 4
    metrics['edge_padding'] = 2
    metrics['atlas_rows_used'] = y+row+2
    metrics['min_face_quiet_pct'] = min(v.get('min_face_quiet_pct',100.) for v in metrics['materials'].values())
    film = np.asarray(Image.open(TEX/'emissive_anim.png')).reshape(8,F,F,4)
    leaks = np.any(loaded['emissive']>0,2) & ~active
    animated_leaks = np.any(film>0,3) & ~active[:F,:F]
    strip_defects = np.zeros(2,int)
    for face,(x,y,x2,y2) in uvs.items():
        if tiles[face].material=='thunder':
            for img in film:
                strip_defects += tex.pixel_defects(img[y:y2,x:x2,:3],'albedo')
    mer = np.asarray(Image.open(TEX/'mer.png'))
    metrics.update(emission_leaks=int(leaks.sum()+animated_leaks.sum()),
                   emission_faces=sum(t.material=='thunder' for t in tiles.values()),
                   strip_checkers=int(strip_defects[0]),strip_orphans=int(strip_defects[1]),
                   strip_atlas_defects=tex.pixel_defects(film.reshape(-1,F,4),'albedo'),
                   mer_defects=tex.pixel_defects(mer,'mer'),mer_mismatches=int(np.count_nonzero(mer!=atlas['mer'])))
    defect_keys = ('uv_overlaps','padded_overlaps','emission_leaks','checkers','orphans',
                   'atlas_checkers','atlas_orphans','dark_frames','white_rims',
                   'strip_checkers','strip_orphans','mer_mismatches')
    metrics['pbr_defects'] = (sum(metrics[k] for k in defect_keys)
                              + sum(metrics['strip_atlas_defects']) + sum(metrics['mer_defects']))
    assert metrics['pbr_defects']==0 and metrics['min_face_quiet_pct']>=50
    assert np.array_equal(film,strip)
    print('Paint',len(tiles),'faces,',metrics['atlas_rows_used'],'rows,',
          metrics['min_face_quiet_pct'],'% minimum quiet area',flush=True)
    return metrics


def embed(project):
    from build_zinogre_hh_v3 import uid
    group = dict(name='Usurper · horn, scales and ice silk',uuid=uid('pbr'),is_material=True)
    textures = []
    for number,k in enumerate(('albedo','emissive_anim','normal','height','mer')):
        animated = number==1
        width = F if animated else N
        png = (TEX/(k+'.png')).read_bytes()
        source = 'data:image/png;base64,'+base64.b64encode(png).decode()
        tx = dict(name=k+'.png',id=str(number),uuid=uid(k),internal=True,path='',visible=True,
                  file_format='png',width=width,height=F*8 if animated else N,uv_width=width,
                  uv_height=width,render_mode='default',source=source)
        if animated:
            tx.update(render_mode='emissive',fps=10,frame_time=2,frame_order_type='loop')
        else:
            tx.update(group=group['uuid'],pbr_channel='color' if k=='albedo' else k)
        textures.append(tx)
    project.update(name="Usurper’s Growl · 雷狼龙狩猎笛",model_identifier='zinogre_hh',
                   resolution=dict(width=N,height=N),textures=textures,texture_groups=[group])


def check_motion(scene):
    """Measure the posed inserts and four courses from each exported key time."""
    order = []
    def visit(nodes):
        for node in nodes:
            if isinstance(node,str):
                order.append(scene.elements[node]['name'])
            else:
                visit(node['children'])
    visit(scene.bb['outliner'])
    at = {name:i for i,name in enumerate(order)}
    glow = [at[f'plasma_{i}'] for i in range(8)]
    sockets = [at[f'reed_{i}'] for i in range(6)]+[at['rail_0'],at['rail_1']]
    heel = [at['heel_string_'+str(i)] for i in range(1,5)]
    neck = [at['neck_string_'+str(i)] for i in range(1,5)]
    cold_clearance = []
    peak = []
    joins = []
    count = 0
    neck_max = {}
    assert set(scene.clips)==set(LENGTHS)
    for clip,duration in LENGTHS.items():
        track = scene.clips[clip][NECK]
        assert set(track)=={'rotation'}
        keys = track['rotation']
        assert len(keys)==duration+1
        neck_max[clip] = 0.
        for f in range(duration+1):
            assert keys[f]['time']==f/24 and keys[f]['interpolation']=='linear'
            angles = bb.eval_channel(keys,f/24,[0,0,0])
            neck_max[clip] = max(neck_max[clip],*map(abs,angles))
            count += 1
            _,vertices = scene.collect_quads(clip,f/24)
            boxes = vertices.reshape(-1,8,3)
            seat = boxes[sockets]
            axes = seat[:,[1,2,4]]-seat[:,0:1]
            size = np.linalg.norm(axes,axis=2)
            delta = boxes[glow]-seat.mean(1,keepdims=True)
            local = delta@(axes/size[:,:,None]).transpose(0,2,1)
            if clip!=PLAY:
                cold_clearance.append(float(np.min(size/2-abs(local).max(1))))
            elif f==48:
                peak = (local[:,:,2].max(1)-size[:,2]/2).round(6).tolist()
            if clip in (PLAY,IDLE):
                p = boxes[heel][:,[2,3,6,7]].mean(axis=1)
                q = boxes[neck][:,[0,1,4,5]].mean(axis=1)
                joins.append(float(np.linalg.norm(p-q,axis=1).max()))
    return dict(samples=count,neck_max_abs_rotation_deg_by_clip=neck_max,
                nonrecital_min_inset_bb=round(min(cold_clearance),6),
                recital_f48_exposure_bb=peak,playing_string_seam_bb=round(max(joins),10),
                exposed_outside_recital=sum(v<=0 for v in cold_clearance))


def inspect(metrics):
    scene = bb.BBScene(MODEL)
    items = list(scene.elements.values())
    sizes = np.array([np.subtract(e['to'],e['from']) for e in items])
    clay = json.loads((MODEL.parent/'Zinogre_HH_W1.bbmodel').read_text())
    elements = {e['uuid']:e for e in clay['elements']}
    changed = [e['name'] for e in items if e['uuid'] in elements and
               any(elements[e['uuid']][k]!=e[k] for k in ('origin','rotation','from','to'))]
    metrics.update(cubes=len(items),meshes=sum(e['type']=='mesh' for e in scene.bb['elements']),
                   minimum_dimension_bb=round(float(sizes.min()),6),groups=len(scene.groups),
                   w1_retained_ids=len(elements.keys()&scene.elements.keys()),adjusted_w1_parts=changed,
                   identical_models=MODEL.read_bytes()==LINK.read_bytes(),
                   embedded_png_matches=all(base64.b64decode(t['source'].split(',')[1])==
                       (TEX/t['name']).read_bytes() for t in scene.bb['textures']))
    start,end = {},{}
    for clip,n in LENGTHS.items():
        start[clip] = scene.collect_quads(clip,0)[1]
        end[clip] = scene.collect_quads(clip,n/24)[1]
    joins = [(CARRY,CARRY),(CARRY,DRAW),(DRAW,IDLE),(DRAW,PLAY),(DRAW,STOW),
             (IDLE,IDLE),(IDLE,PLAY),(PLAY,IDLE),(PLAY,PLAY),(PLAY,STOW),
             (IDLE,STOW),(STOW,CARRY),(STOW,DRAW)]
    errors = {a+' -> '+b:float(np.linalg.norm(end[a]-start[b],axis=1).max()) for a,b in joins}
    metrics.update(joins_bb=errors,max_join_error_bb=max(errors.values()),frames_24fps=LENGTHS,
                   diagonal_carry_bounds_bb=np.ptp(start[CARRY],axis=0).round(6).tolist(),
                   upright_bounds_bb=np.ptp(start[IDLE],axis=0).round(6).tolist())
    metrics['animation_readback'] = check_motion(scene)
    metrics['neck_fold_x_max_abs_rotation_deg'] = max(
        metrics['animation_readback']['neck_max_abs_rotation_deg_by_clip'].values())
    assert metrics['neck_fold_x_max_abs_rotation_deg']==0.0
    assert metrics['embedded_png_matches'] and metrics['pbr_defects']==0
    print('Join error',metrics['max_join_error_bb'],'BB,',len(items),'cubes')
    print('Animation', metrics['animation_readback'])
    assert metrics['max_join_error_bb']==0 and metrics['identical_models']
    assert metrics['animation_readback']['exposed_outside_recital']==0
    return scene


def release(s,task):
    PRE.mkdir(exist_ok=True)
    if task!='studio':
        strings,inserts = bind(s)
        project = s.clay_project()
        project['animations'] = motion(s,strings,inserts)
        metrics = texture_book(s,project,write=task!='motion')
        embed(project)
        if task=='motion':
            original = json.loads(MODEL.read_bytes())
            prior = {a['name']:a for a in original.pop('animations')}
            assert original == json.loads(json.dumps({k:v for k,v in project.items() if k!='animations'}))
            for clip in project['animations']:
                if clip['name'] in (IDLE,PLAY):
                    assert prior[clip['name']]==clip
        data = json.dumps(project,ensure_ascii=False,separators=(',',':')).encode()
        MODEL.write_bytes(data)
        LINK.write_bytes(data)
        inspect(metrics)
        (PRE/'deai_metrics.json').write_text(json.dumps(metrics,indent=2)+'\n')
    if task!='model':
        from zinogre_studio import publish
        publish(bb.BBScene(MODEL),motion_only=task=='motion')
