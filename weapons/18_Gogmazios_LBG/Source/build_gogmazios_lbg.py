"""18 / Bethorned Agony. Blockbench Free, Y up, muzzle along +Z."""
import base64, io, json, math, sys, uuid
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '_inputs'))
import deai_mc_tex as ink
import preview_bbmodel_fast as fast
import preview_pbr as pbr

TEX, PRE = ROOT/'Textures', ROOT/'Preview'
MODEL = ROOT/'Model/Gogmazios_LBG_V2.bbmodel'
cubes, groups, tree, faces, clips = [], [], {}, {}, []
zero = (0,0,0)
def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'Tass/BethornedAgony/'+key))

def bone(name, pivot=zero, parent='receiver', rot=zero):
    groups.append(dict(name=name, uuid=uid(name), origin=pivot, rotation=rot, isOpen=False))
    tree[name] = dict(uuid=uid(name), children=[])
    if parent:
        tree[parent]['children'].append(tree[name])
    return name

def box(b, name, mat, pos, size, rot=zero):
    i = len(cubes)
    name = f'{name}_{i:03}'
    lo, hi = np.array(pos)-np.array(size)/2, np.array(pos)+np.array(size)/2
    cubes.append(dict(name=name, uuid=uid(name), type='cube', origin=pos, rotation=rot,
        box_uv=False, autouv=0, faces={}, **{'from':lo.tolist(), 'to':hi.tolist()}))
    tree[b]['children'].append(uid(name))
    x,y,z = (round(d*4) for d in size)
    for side,(w,h) in zip(fast.FACES, [(z,y)]*2+[(x,z)]*2+[(x,y)]*2):
        faces[i,side] = mat,w,h

def part(name, material, y, z, width, height, depth, pitch=0, x=0):
    box(owner,name,material,(x,y,z),(width,height,depth),(pitch,0,0))

# Breech and sight. The four-corner traveller has its own clear run on the nose.
body = owner = bone('receiver',parent=None)
part('Breech','iron',0,-3.875,3,3,15.75)
part('Keel','pitch',-1.375,-5.625,3.25,.5,12.25)
part('Tang','blue',.125,-10.875,3.75,3,2.5)
part('Lock bed','pitch',1.625,-4.875,2.5,.25,10.25)
part('Sight plinth','steel',1.875,-8.5,2.75,.5,2)
part('Sight notch','brass',2.375,-8.5,.25,.75,.5)
for s in (-1,1):
    part('Sight jamb','iron',2.875,-8.5,.5,1.75,1,0,s*1.0)
    box(body,'Ogee','steel',(.5*s,4,-8.5),(1.5,.5,.75),(0,0,-45*s))
    part('Runner','steel',1.875,-3.625,.5,.5,7.75,x=s*1.125)
    part('Lock plate','blue',.375,-5.75,.5,1.75,11,0,s*1.5)
    part('Lock border','steel',1.25,-5,.25,.25,9,x=s*1.75)
    part('Lock wheel','pitch',.25,-8.125,.5,2,2,45,s*1.75)
    part('Lock coin','brass',.25,-8.125,.25,1.25,1.25,x=s*2)
    part('Wheel eye','iron',.25,-8.125,.25,.5,.5,45,s*2.125)
    part('Chamber lip','steel',-.875,-2,.75,.5,4,x=s*1.625)
    part('Stock fork','blue',-1.875,-11.875,.5,2.5,1.75,x=s*1.125)
    part('Hinge screw','brass',-2.625,-12.25,.25,.75,.75,x=s*1.375)
    for z in (-5.625,-4.25,-2.875):
        part('Fish gill','pitch',.125,z,.25,1.5,.75,22.5,s*1.75)
        part('Sulphur','brass',.125,z,.25,1,.25,22.5,s*1.875)

# Hanging palm swell, trigger spur and open finger bow.
for name,mat,d,w,h,l in [('Grip lug','pitch',.25,2,1.5,2.25),('Palm','leather',3,1.75,5.5,2),
                         ('Ferrule','brass',1.15,2,.5,2.25),('Shoe','blue',5.75,2,.75,2.5),
                         ('Toe','steel',6.125,1.75,.25,2)]:
    part(name,mat,-1.25-.92388*d,-7.25-.382683*d,w,h,l,22.5)
part('Bow toe','steel',-2.25,-4.125,.75,2,.5)
part('Bow return','steel',-3.375,-4.5,1,.5,1.5,-45)
part('Guard','iron',-3.75,-6.125,.75,.5,3.0)
part('Trigger','brass',-2,-6,.5,1.5,.5,15)
part('Hook','steel',-2.75,-5.875,.75,.5,.75,30)
part('Well','pitch',-1.375,-1.5,3.75,.75,3.75)

# Split stock. The grip passes between the two iron rails as the butt swings under.
owner = bone('stock',(0,-2.625,-12.25))
part('Trunnion','steel',-2.625,-12.25,1.5,1.25,1.25)
part('Wrist','iron',-2.625,-13.25,1.25,.75,2)
part('Yoke','steel',-2.625,-14.375,3.75,1,1)
for s in (-1,1):
    part('Crook','blue',-1.5,-15.625,1,1.75,3.5,45,s*1.75)
    part('Comb rail','blue',.25,-18.125,1,1.75,4.25,15,s*1.8125)
    part('Strut','steel',-1.25,-17.75,.5,.5,4.25,x=s*1.75)
    part('Heel shield','iron',.25,-19.25,1.25,2.75,1.25,x=s*1.75)
    part('Heel stud','brass',.375,-19.25,.25,.75,.75,45,s*2.375)
part('Comb pad','leather',1.25,-19.25,4,1,2.25)
part('Butt plate','blue',.625,-20,4.5,3.25,1)
part('Heel piping','brass',.625,-20.5,4.25,3,.25)
part('Shoulder','leather',.625,-20.875,4.5,3.5,.75)

owner = bone('drum',(0,-2,-1.375))
part('Feed neck','steel',-2.375,-1.375,2.75,1,2.5)
part('Powder case','iron',-4.125,-1.375,3.5,3.75,2.5)
part('Drum belly','blue',-4.125,-1.375,3.25,2.5,3.5)
part('Floorplate','steel',-6,-1.375,3,.5,2)
for s in (-1,1):
    part('Drum flange','blue',-4.125,-1.375,.75,2.5,2.5,45,s*1.625)
    part('Rosette','pitch',-4.125,-1.375,.5,2.25,2.25,x=s*2)
    part('Ratchet','brass',-4.125,-1.375,.25,1.5,1.5,45,s*2.25)
    part('Boss','iron',-4.125,-1.375,.25,1,1,x=s*2.375)

# Open guide, under-barrel hand stop, and annular carriage.
owner = body
part('Guide floor','iron',-1.75,7.375,3.75,.5,7.25)
part('Handguard','leather',-2.125,6.625,3,.75,5.75)
part('Hand stop','blue',-2.5,4.375,3.25,1.75,1)
part('Nose shoe','steel',-2.1875,9.25,3.25,.75,1)
for s in (-1,1):
    part('Guide wall','blue',-.125,7.375,.5,3.25,7.25,x=s*1.75)
    part('Flute','steel',.875,7.25,.25,.5,6.5,x=s*2)
    part('Barrel clasp','iron',-.125,5.25,.5,3,1,x=s*2)
    part('Fin','brass',.25,5.25,.25,.75,.75,45,s*2.25)
    part('Finger shelf','iron',-1.5,6.875,.5,.5,5.75,x=s*1.875)

def sleeve(name,mat,r,wall,z,length):
    for s in (-1,1):
        part(name,mat,s*(r+wall/2),z,2*(r+wall),wall,length)
        part(name,mat,0,z,wall,2*r,length,x=s*(r+wall/2))

owner = bone('traveller',(0,0,1.75))
sleeve('Draw collar','steel',1.75,.75,1.125,.75)
owner = body
sleeve('Bastion','iron',1.5,.75,12.25,3.5)
sleeve('Mouth bevel','steel',1.5,.75,14.25,.5)
owner = bone('slide',(0,0,13.875))
sleeve('Black bore','pitch',.75,.5,9.5,8)
sleeve('Muzzle crown','iron',.75,.5,13.875,.75)
part('Bore plug','soot',0,11.5,2,2,.5)
part('Back cap','pitch',0,5.625,2,2,.5)
part('Sight rib','steel',1.375,7.875,2.25,.5,4.75)
part('Front bead','brass',1.875,9.625,.5,.75,.5)
owner = bone('ignite',(0,1.875,0))
for z,l,mat in [(-6.375,1.25,'aqua'),(-4.5,2,'aqua'),(-2.25,1.75,'aqua'),(-.75,.75,'gold')]:
    part('Rail slit',mat,2,z,.75,.25,l)
    for s in (-1,1):
        part('Pilot',mat,2,z,.25,.25,l-.25,x=1.625*s)
        box(body,'Bead frame','pitch',(1.625*s,1.5,z),(.75,.25,l))

# Draw each limb in its own radial / tangent / forward coordinates.
arms = []
for label,axis,s in [('east',0,1),('west',0,-1),('crown',1,1),('keel',1,-1)]:
    def xyz(r,t,z):
        return (s*r,t,z) if axis==0 else (t,s*r,z)
    def turn(a):
        return (0,s*a,0) if axis==0 else (-s*a,0,0)
    def bar(tag,mat,r,z,w,h,d,a=0,t=0,b=None):
        box(b or limb,tag,mat,xyz(r,t,z),(w,h,d) if not axis else (h,w,d),turn(a))
    limb = bone('limb_'+label,xyz(3.625,0,12))
    ext = 0 if axis else 3.75
    lane = 1.875 if axis else 1.625
    for k in (-1,1):
        bar('Clevis','iron',3.125,12,2.25,.5,2,0,k*1.625,body)
        bar('Pivot','brass',3.625,12,1,.25,1,0,k*1.95,body)
    bar('Port tooth','brass',1.875,14.625,.75,1,.5,b=body)
    bar('Draw stud','brass',2.625,1.28,.75,.75,.5,0,lane,'traveller')
    bar('Latch cheek','iron',2.75,1.625,1,.5,.75,0,lane+.5,'traveller')
    bar('Rose hinge','steel',3.625,12,1.5,2.5,1.5)
    bar('Spring heel','blue',4.625,12.75,2.75,2.25,1.25,-45)
    bar('Crest','blue',6.375+ext/2,13.5,3.5+ext,2.5,1.25)
    bar('Chased rim','steel',6.375+ext/2,13.5,3.5+ext,.25,1,0,-1.25)
    bar('Lip','iron',6.375+ext/2,13.5,3.5+ext,.25,1,0,1.25)
    bar('Ribbon','steel',8.5+ext,13.125,1.75,2.5,.5,45)
    if not axis:
        bar('Seal','pitch',7.375,14.125,2.75,2.25,.25)
        bar('Votive','blue',7.375,14.375,2.5,2,.5)
    bar('Sweep','blue',8+ext,12.75,2.75,2.25,1.25,45)
    bar('Crozier','blue',9.125+ext,11.5,1.25,2,2.25)
    bar('Return','blue',8.125+ext,10.625,2.75,1.75,1)
    bar('Curl','steel',6.875+ext,11.125,.75,1.5,1.5)
    bar('Curl button','blue',7.125+ext,11.625,1.25,1,.75)
    bar('Cable staple','brass',7.75+ext,10.625,.5,1.5,.5,0,lane-.5)
    bar('Reel','iron',7.75+ext,10.625,1,.25,1,0,lane+.375)
    # Overlapping square tapers. Every joint carries half a BB of the next tier.
    thorns = [(5.25,13.5,-15,3.75),(8.75+ext,12.25,30,4),(9.125+ext,11,90,3.5)]
    if not axis:
        thorns.insert(1,(9.5,13.625,15,3.75))
    for r,z,a,length in thorns:
        for start,end,d,mat in [(-.5,.75,1.5,'iron'),(.25,1.75,1,'thorn'),
                                (1.25,2.5,.75,'thorn'),(2,length,.5,'tip')]:
            mid = (start+end)/2
            dr,dz = math.sin(math.radians(a)),math.cos(math.radians(a))
            bar('Goad',mat,r+dr*mid,z+dz*mid,end-start if a==90 else d,d,
                d if a==90 else end-start,0 if a==90 else a)
    # The Edit cable is already drawn. Its local Z follows the rotating staple.
    angle = 30 if axis else 45
    span = 9.75 if axis else 12
    cord = bone('string_'+label,xyz(2.625,lane,1.75),rot=turn(angle))
    bar('Steel cord','wire',2.625,1.75+span/2,.25,.25,span,0,lane,cord)
    arms.append((limb,cord,axis,s,4.125+ext,angle,span))

# Behind the false floor. Both groups leave this pocket while at zero scale.
owner = bone('fire',(0,0,6.25))
part('Jet','white',0,7.25,.25,.25,2)
part('Flare','white',0,8.25,.75,.75,1)
part('Tongue','gold',0,9,.5,.5,1.5)
part('Afterburn','fire',0,10,.25,.25,1.5)
for s in (-1,1):
    part('Fork','gold',.375*s,8.75+.25*s,.25,.25,1.25)
    part('Fork','fire',0,8.625-.25*s,.25,.25,1,x=.375*s)
owner = bone('sparks',(0,0,6.25))
for s in (-1,1):
    part('Spit','gold',s*.5,6.75+s*.125,.25,.25,.5,x=s*.25)
    part('Cinder','fire',s*.25,7.25-s*.125,.25,.25,.5,x=-s*.5)

# Choreography in frames. Bones at the joins use the very same open and shut poses.
idle, deploy, fire, stow = 'idle_folded','deploy_and_cock','rapid_fire_and_reload_loop','stow_and_fold'
def ease(f,a,b):
    u = np.clip((f-a)/(b-a),0.,1.)
    return u*u*(3-2*u)

def key(b, ch, f, value, kind='linear'):
    track = tracks.setdefault(uid(b),dict(name=b,type='bone',keyframes=[]))
    data = dict(zip('xyz', [str(round(float(x),7)) for x in value]))
    track['keyframes'].append(dict(channel=ch, time=f/24, data_points=[data],
        uuid=uid(f'{clip}/{b}/{ch}/{f}'), interpolation=kind))

shots = [3,9,15]
for clip,end in [(idle,24),(deploy,30),(fire,48),(stow,28)]:
    tracks = {}
    for f in range(end+1):
        t = {idle:0, deploy:f, fire:30, stow:30-30*f/end}[clip]
        phase = min((f-a for a in shots if f>=a),default=99) if clip==fire else 99
        kick = np.interp(phase,[0,1,2,4],[1,.78,.31,0])
        draw = .875 + .625*ease(t,2,10) - 1.5*ease(t,18,27)
        if clip==fire:
            draw = 1.5*(1-ease(f,35,44)) if f>=15 else 1.5*(1-ease(phase,0,5))
        if clip==idle and 0<f<end:
            continue
        key('stock','rotation',f,(-175*(1-ease(t,1,15)),0,0))
        key('traveller','position',f,(0,0,draw))
        key('slide','position',f,(0,0,-.875*kick))
        key('ignite','scale',f,(1,ease(t,17,25)*(1+.8*kick),1))
        drop = ease(f,21,30)-ease(f,31,40) if clip==fire else 0
        key('drum','position',f,(0,-5.25*drop,.5*drop))
        key('drum','rotation',f,(-15*drop,0,0))
        for limb,cord,axis,s,r,angle,span in arms:
            def spin(a):
                return (-s*a,0,0) if axis else (0,s*a,0)
            fold = (72 if axis else 81)*(1-ease(t,4+axis*2,21+axis))
            c,d = math.cos(math.radians(fold)),math.sin(math.radians(fold))
            radial = 1+r*c-1.375*d
            back = 10.25-r*d-1.375*c-draw
            key(limb,'rotation',f,spin(fold))
            key(cord,'position',f,(0,0,draw))
            key(cord,'rotation',f,spin(math.degrees(math.atan2(radial,back))-angle))
            key(cord,'scale',f,(1,1,(math.hypot(radial,back)-.52)/span))
        # Flash opens only beyond the crown. The cinders advance until cut.
        for b,dz,scale in [('fire',6.5,[(4,4,1.8),(3.2,3.2,2),(1.7,1.7,1.55)]),
                           ('sparks',10+min(phase,4)*1.25,[(5,5,1),(6,6,2),(7,7,1.5),(8,8,1)])]:
            on = phase<len(scale)
            key(b,'position',f,(0,0,dz if on else 0),'step')
            key(b,'scale',f,scale[phase] if on else zero,'step')
    for track in tracks.values():
        keys = track['keyframes']
        track['keyframes'] = []
        for channel in ('rotation','position','scale'):
            line = [k for k in keys if k['channel']==channel]
            track['keyframes'].extend(k for j,k in enumerate(line) if j in (0,len(line)-1) or
                not line[j-1]['data_points']==k['data_points']==line[j+1]['data_points'])
    clips.append(dict(name=clip,uuid=uid(clip),snapping=24,length=end/24,
                      loop='loop' if clip in (idle,fire) else 'hold',animators=tracks))

# Temper colours from violet-black scale through cornflower highlights.
palettes = {
    'blue':'141630 20254b 293869 334f93 456bc0 72a1e7 c1e3ff',
    'pitch':'100f20 1a192b 262539 343249 494960 68789b a1b7cc',
    'iron':'16142a 272438 303349 464c64 606d87 899fbc c3d9ed',
    'steel':'25233b 343452 4e5671 707e98 90a5bc b9cede e1f5f9',
    'brass':'3a202b 593538 805043 a36e46 c79054 ecb96c ffe4a1',
    'thorn':'0b0a19 141328 23243a 303252 404876 636fac a5caff',
    'tip':'10122a 181d36 262b49 343c60 46588c 7284b0 93b2d8',
    'wire':'2b2d46 505473 78849d 98a8bd acbed2 d2e5f3 ffffff'}
for name,palette in palettes.items():
    ink.RECIPES[name] = ink.Recipe(palette,(72,111),(176,230),45)
    ink.METALS.add(name)
ink.RECIPES['tanned_leather'] = ink.Recipe('261d28 342531 43303a 573d40 6d4d47 805c4d 986d57',*ink.MATTE,38)
ink.RECIPES['soot'] = ink.Recipe('070609 0c0a10 110f1c 161320 201a28 251f2e 302633',*ink.MATTE,25)
ink.RECIPES['ember'] = ink.Recipe('e44e14 f67218 ff9425 ffbd42 ffd467 ffeb9a fffad9 '
    '20afc4 33cedb 49e2e9 7af7f8 b3ffff',(80,115),(0,0),100,(2,3,4,5,6))
pulse = {'white':5,'gold':3,'fire':1,'aqua':9}
scroll = ('...dddddd....','..ddllll.dd..','.dd..ddd..dd.','.d..dd.ll..dd',
          '.d..d..dd...d','.dd.dddd..lld','..dd.....lldd','...dddddddd..')
seal = ('..hh..','..hh..','hhddhh','hhddhh','..hh..','..hh..')

def paint(i,side,mat,w,h):
    seed = 1853+37*i+list(fast.FACES).index(side)
    if mat=='leather':
        return ink.tanned_leather(w,h,seed,side,stitch=False)
    W,H = max(w,h),min(w,h)
    b = ink.Brush(W,H,side,seed)
    x,y,u,v = b.x,b.y,b.u,b.v
    def finish(name):
        if h>w:
            return ink.channels(name,b.tone.T,b.height.T)
        return b.finish(name)
    if mat in pulse:
        b.tone[:] = pulse[mat]
        if W>=4 and H>=3:
            b.dab(y==0,pulse[mat]+1,131)
        return finish('ember')
    if mat=='soot':
        b.volume(1.65+.75*v,-3+2*v)
        return finish(mat)
    # Keep the turn of the metal along its long axis, including the vertical limbs.
    field = .75*np.cos(4*u+3*v+seed)+.45*np.sin(.48*x+.84*y)+.55-1.25*v
    b.tone[:] = np.clip(np.rint(3+.61*field+.24*b.light),2,4)
    b.height[:] = np.rint(128+field*1.8)
    if H>=3:
        b.dab(y==0,4,131)
        b.dab((y==0)&(u<.38),5,132)
        b.dab((y==H-1)&(u>.54),2,125)
    if H>=5 and W>=7:
        b.dab((y==0)&(x<3),6,133)
        b.dab((y==H-1)&(x>=W-3),0,123)
        if mat in ('steel','iron','brass','thorn','tip'):
            d = abs(x+.65*y-(.32+.12*(i%4))*W-.3*H)
            b.dab((d<1.25)&(v<.78),4,130)
        if mat=='blue' and H>=8 and W>=13:
            marks = scroll if seed%2 else tuple(row[::-1] for row in scroll)
            b.stamp((W-13)//2,(H-8)//2,marks,{'d':(2,123),'l':(4,132)})
        elif H>=8 and W>=8 and mat in ('pitch','brass','blue'):
            b.stamp((W-6)//2,(H-6)//2,seal,{'h':(4,132),'d':(1,123)})
        for _ in range(W*H//88):
            b.stamp(b.rng.randrange(W-3),b.rng.randint(1,H-3),
                    b.rng.choice([('..++','+++.'),('---.','..--'),('.+++','++..')]),ink.SOFT)
    if H<=4 and W>=5 and W*H>=10:
        if H<=2:
            b.tone[:] = 3
        b.dab((x<2)&(y==0),6,133)
        b.dab((x>=W-2)&(y==H-1),0,124)
    if cubes[i]['name'].startswith('Votive') and side=='south':
        curl = ('..llllll..','.lddddddl.','ld......dd','dd..ll..dd',
                'dd..dd..dd','.dd....dd.','..dddddd..','....llll..')
        b.tone[:] = 3
        b.stamp(0,0,curl,{'d':(2,122),'l':(5,133)})
    return finish(mat)

# Both UV spaces share an origin. Only explicit energy islands occupy the flipbook.
N,F = 576,128
maps = {k:np.full((N,N)+np.shape(v),v,np.uint8) for k,v in
        dict(albedo=[18,18,32,255],normal=[128,128,255],roughness=220,
             height=128,metallic=0,emissive=[0,0,0]).items()}
tiles,uvs = {},{}
strip = np.zeros((8,F,F,4),np.uint8)
strip[:,:,:,3] = 32
for live,width in ((True,F),(False,N)):
    x,y,row = (0 if live else F),0,0
    for k,(mat,w,h) in sorted(faces.items(),key=lambda f:-f[1][2]):
        if (mat in pulse)!=live:
            continue
        if x+w+6>width:
            y += row
            x,row = (F if not live and y<F else 0),0
        i,side = k
        tile = tiles[k] = paint(i,side,mat,w,h)
        uvs[k] = [x+2,y+2,x+w+2,y+h+2]
        cubes[i]['faces'][side] = dict(uv=uvs[k],texture=4 if live else 0)
        for channel,data in tile.maps.items():
            maps[channel][y:y+h+4,x:x+w+4] = np.pad(data,[(2,2),(2,2)]+[(0,0)]*(data.ndim-2),'edge')
        if live:
            rgb = maps['emissive'][y:y+h+4,x:x+w+4]
            for j,gain in enumerate([1,.97,.89,.77,.71,.75,.86,.95]):
                strip[j,y:y+h+4,x:x+w+4,:3] = np.rint(rgb*gain)
        x,row = x+w+6,max(row,h+6)
strip = strip.reshape(8*F,F,4)
maps['mer'] = np.dstack((maps['metallic'],maps['emissive'].max(2),maps['roughness']))
for name,data in dict(maps,emissive_anim=strip).items():
    ink.save_channel(TEX/(name+'.png'),name,data)
atlas = {k:np.asarray(Image.open(TEX/(k+'.png'))) for k in (*maps,'emissive_anim')}
report = ink.audit_deai_textures(tiles,uvs=uvs,atlas=atlas)
report.update(cubes=len(cubes),bones=len(groups),orthogonal=sum(not any(c['rotation']) for c in cubes),
    multi_axis=sum(np.count_nonzero(c['rotation'])>1 for c in cubes),meshes=0,px_per_bb=4,padding=2,
    flipbook=dict(frames=8,fps=10,size=F))
(PRE/'deai_metrics.json').write_text(json.dumps(report,indent=2)+'\n')
print('Audited',len(cubes),'cubes /',report['faces'],'islands /',report['orphans'],'orphans',flush=True)

materials,textures = [],[]
for title,n,frames in [('Vespers  /  tempered iron',N,1),('Sulphur  /  quickfire',F,8)]:
    materials.append(dict(name=title,uuid=uid(title),is_material=True))
    for k in ('albedo','normal','height','mer'):
        data,name = maps[k],k
        if frames==8:
            name = 'emissive_anim' if k=='albedo' else k+'_anim'
            data = strip if k=='albedo' else np.concatenate([data[:F,:F]]*8)
            if k=='mer':
                data[:,:,1] = strip[:,:,:3].max(2)
        buf = io.BytesIO()
        Image.fromarray(data).save(buf,'PNG')
        textures.append(dict(name=name+'.png',id=str(len(textures)),uuid=uid(name),group=uid(title),
            internal=True,visible=True,path='',file_format='png',width=n,height=n*frames,uv_width=n,uv_height=n,
            pbr_channel='color' if k=='albedo' else k,render_mode='emissive' if data is strip else 'default',
            fps=10,frame_time=2,frame_order_type='loop',source='data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode()))
model = dict(meta=dict(format_version='5.0',model_format='free',box_uv=False),
    name='18 · Bethorned Agony / 巨戟龙轻弩',model_identifier='gogmazios_lbg_v2',resolution=dict(width=N,height=N),
    elements=cubes,groups=groups,outliner=[tree[body]],animations=clips,textures=textures,texture_groups=materials)
MODEL.write_text(json.dumps(model,ensure_ascii=False,separators=(',',':')),encoding='utf8')

# Studio plates, sampled directly from the saved Free project.
scene = fast.BBScene(MODEL)
idle, deploy, fire, stow = scene.clips
atlas = {k:np.asarray(Image.open(TEX/(k+'.png'))) for k in (*ink.CHANNELS,'mer','emissive_anim')}
def project(w,h,eye,clip=fire,f=0,focus=None,margin=1.09,roll=0):
    quads,_ = scene.collect_quads(clip,(f+.00001)/24)
    mat,offset = pbr.camera(eye,quads,w,h,margin)
    if roll:
        rot = fast.matrix_zyx(0,0,roll)
        mat = mat@rot
        p = np.vstack([q[0] for q in quads])@mat
        mat[:,:2] *= min(np.array([w,h])/np.ptp(p[:,:2],axis=0))/margin
        p = np.vstack([q[0] for q in quads])@mat
        offset = [w/2,h/2,0]-(p.min(0)+p.max(0))/2
    if focus:
        x,y,z,span = focus
        mat[:,:2] = pbr.unit(mat[:,:2].T).T*(w/span)
        offset = [w/2,h/2,0]-np.array([x,y,z])@mat
    visible = quads
    if focus:
        p = np.array([q[0] for q in quads])@mat+offset
        keep = (p[:,:,:2].max(1)>0).all(1)&(p[:,:,:2].min(1)<[w,h]).all(1)
        visible = [q for q,k in zip(quads,keep) if k]
    mask,hits = pbr.raster(visible,(mat,offset),w,h)
    return quads,mat[:,2],mask,hits

def shot(w,h,eye,clip=fire,f=0,focus=None,margin=1.09,roll=0,hero=False):
    q,view,mask,hits = project(w,h,eye,clip,f,focus,margin,roll)
    burst = clip==fire and f in (3,4,5,9,10,11,15,16,17)
    lamp = np.array([0,1,16.5] if burst else [-6,10,24])
    maps = dict(atlas)
    cycle = atlas['emissive_anim'].reshape(8,128,128,4)[round(f*10/24)%8,:,:,:3]
    for k in ('emissive','albedo'):
        maps[k] = atlas[k].copy()
        maps[k][:128,:128,:3] = cycle
    color,glow = pbr.shade(q,hits,view,maps,lamp)
    y,x = np.ogrid[:h,:w]
    light = np.exp(-3.1*((x/w-.48)**2+1.25*(y/h-.45)**2))
    bg = [24,27,40]+light[...,None]*[119,120,124] if hero else [224,220,210]+light[...,None]*[24,23,19]
    rgb = (bg/255)**2.2
    rgb[mask] = color*1.03
    bloom = np.zeros((h,w,3),np.uint8)
    bloom[mask] = np.rint(glow*255)
    for radius,gain in [(w/140,.35),(w/45,.18)]:
        blur = Image.fromarray(bloom).filter(ImageFilter.GaussianBlur(radius))
        rgb += (np.asarray(blur)/255)**1.12*gain
    high = np.maximum(rgb-.65,0)
    rgb[mask] = (np.minimum(rgb,.65)+.35*high/(.35+high))[mask]
    return Image.fromarray(np.clip(255*rgb**(1/2.2),0,255).astype(np.uint8))

# Printed plates. A stepped cross and a narrow brass rule repeat the muzzle motif.
night, paper, gold = '#1b2032','#f5efe2','#dfb576'
fonts = Path('/System/Library/Fonts/Supplemental')
def label(im,xy,msg,pt,fill=paper,face='DIN Alternate Bold.ttf',anchor='lm'):
    font = ImageFont.truetype(str(fonts/face),pt)
    ImageDraw.Draw(im).text(xy,msg,fill,font,anchor=anchor)

def stamp(im,x,y):
    draw = ImageDraw.Draw(im)
    for dx,dy in [(6,23),(23,6),(12,12)]:
        draw.rectangle((x-dx,y-dy,x+dx,y+dy),fill=gold)
    draw.rectangle((x-5,y-5,x+5,y+5),fill=night)

def sheet(w,h,heading,tag):
    out = Image.new('RGB',(w,h),night)
    stamp(out,64,66)
    label(out,(114,68),heading,60,face='Baskerville.ttc')
    label(out,(w-40,68),tag,26,gold,anchor='rm')
    ImageDraw.Draw(out).line((36,126,w-36,126),gold,2)
    return out

hero = shot(2100,1500,[.95,.62,.89],margin=1.14,hero=True)
stamp(hero,96,86)
label(hero,(148,87),'18    /    GOGMAZIOS      +      LIGHT BOWGUN',30,gold)
label(hero,(2028,1314),'Bethorned Agony',102,face='Baskerville.ttc',anchor='rm')
label(hero,(2022,1410),'巨 戟 龙 轻 弩',38,gold,'Songti.ttc','rm')
hero.save(PRE/'pbr_hero.png')

views = sheet(2220,3158,'Bethorned Agony','18     /     GOGMAZIOS     •     LIGHT BOWGUN')
for j,(title,eye,clip,focus) in enumerate([
    ('Left profile   /   −X',[-1,0,0],fire,None),('Right profile   /   +X',[1,0,0],fire,None),
    ('Cruciform   /   muzzle & recurves',[.47,.19,1],fire,(0,0,11,37)),
    ('Folded   /   split stock & stowed limbs',[1,.08,.035],idle,None),
    ('Lockwork   /   sight, grip & removable drum',[1,.15,-.18],fire,(0,-1.25,-10,25)),
    ('Reverse   /   cable returns',[-.68,.43,-1],fire,None)]):
    x,y = 36+(j%2)*1086,[152,894,1830][j//2]
    h = 854 if j//2==1 else 660
    views.paste(shot(1062,h,eye,clip,focus=focus),(x,y))
    label(views,(x+2,y+h+35),f'{j+1:02}',25,gold)
    label(views,(x+64,y+h+35),title,29)
for j,(title,eye,roll) in enumerate([('Rear   /   −Z',[0,0,-1],0),
        ('Dorsal   /   firing rail',[0,1,.001],90),('Underside   /   handguard',[0,-1,.001],90)]):
    x = 36+724*j
    views.paste(shot(700,500,eye,roll=roll),(x,2572))
    label(views,(x+2,3112),f'{j+7:02}',25,gold)
    label(views,(x+64,3112),title,29)
views.save(PRE/'showcase_sheet.png')

poses = sheet(3300,730,'From carry to rapid fire','BETHORNED AGONY     /     24 FPS')
for j,(title,clip,f,eye) in enumerate([
    ('Folded',idle,0,[1,.1,.08]),('Deploying',deploy,11,[1,.28,.43]),
    ('Full cruciform',fire,0,[.62,.46,1]),('Rapid fire',fire,4,[1,.27,.42]),
    ('Reload',fire,30,[1,.06,.05])]):
    x = 36+j*649
    poses.paste(shot(632,460,eye,clip,f,hero=True),(x,153))
    label(poses,(x,663),f'0{j+1}',30,gold)
    label(poses,(x+60,663),title,38)
    label(poses,(x+624,663),f'F{f:02}',24,gold,anchor='rm')
poses.save(PRE/'morph_strip.png')

channels = sheet(2136,1376,'Material studies','4 PX / BB      •      576 × 576      •      2 PX BLEED')
_,_,mask,hit = project(672,446,[1,.5,.67],fire,3)
u,v = hit[:,3:5].astype(int).T
for j,(k,title) in enumerate([('albedo','Albedo'),('normal','Tangent normal  +Y'),('height','Height'),
                              ('metallic','Metallic'),('roughness','Roughness'),('emissive','Emission  RGB')]):
    x,y = 36+j%3*696,154+j//3*530
    data = atlas[k][v,u]
    patch = np.full((446,672,3),[58,62,77],np.uint8)
    patch[mask] = data[:,None] if data.ndim==1 else data[:,:3]
    channels.paste(Image.fromarray(patch),(x,y))
    label(channels,(x,y+482),f'{j+1:02}',25,gold)
    label(channels,(x+52,y+482),title,30)
label(channels,(36,1286),'Emission    /    8 frames at 10 fps',32)
label(channels,(36,1330),'MER     R   Metal       G   Emission       B   Roughness',24,gold)
for j,frame in enumerate(atlas['emissive_anim'].reshape(8,128,128,4)):
    tile = Image.fromarray(frame[:,:,:3])
    channels.paste(tile,(620+j*188,1220))
channels.save(PRE/'pbr_channels_sheet.png')
