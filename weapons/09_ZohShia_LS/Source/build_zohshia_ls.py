#!/usr/bin/python3
"""Blazing Rafel • V3.5 • W1.1 backbone and live porcelain shell."""
import base64, json, sys, uuid
from math import cos, sin, pi, radians
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '_inputs'))
import deai_mc_tex as mc
import preview_bbmodel_fast as fast
import preview_pbr as ggx

tex, out = ROOT/'Textures', ROOT/'Preview'
model = ROOT/'Model/ZohShia_LS_V2.bbmodel'
source = model.with_name('ZohShia_LS_W1.bbmodel')
bb = json.loads(source.read_text())
elements = bb['elements']
groups = {g['name']:g for g in bb['groups']}
names = {g['uuid']:g['name'] for g in bb['groups']}
owner = {e:names[node['uuid']] for node in bb['outliner'][0]['children'] for e in node['children']}
bones = [owner[e['uuid']] for e in elements]
limits = {n:max(float(t['keyframes'][0]['data_points'][0]['x'])
                for a in bb['animations'] for t in a['animators'].values() if t['name']==n)
          for n in set(bones) if n.startswith(('silk_', 'core_', 'wylk_', 'iai_'))}
bb.update(name="ZohShia_LS", textures=[], animations=[], texture_groups=[])
def uid(token):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'zoh-shia/rafel/release/'+token))

# V3.5 keeps the W1 spine and hand fit. The three new carvings use its local units.
nodes = {names[n['uuid']]:n for n in bb['outliner'][0]['children']}
keep = [i for i,g in enumerate(bones) if g!='kissaki' and not g.startswith('silk_')
        and elements[i]['name']!='Carved bezel']
elements[:] = [elements[i] for i in keep]
bones = [bones[i] for i in keep]
for node in nodes.values():
    node['children'].clear()
for e,g in zip(elements,bones):
    nodes[g]['children'].append(e['uuid'])
U = 1.22
def world(pt):
    return np.array(pt)*U+[0,8,0]

def vector(p):
    return np.round(p,6).tolist()

def solid(g,title,center,size,rot):
    scale = limits.get(g,1)
    pivot = np.array(groups[g]['origin'])
    c = pivot+(world(center)-pivot)/scale
    half = np.maximum(.27,np.array(size)*U)/(2*scale)
    key = uid(f'35/{g}/{title}/{len(elements)}')
    elements.append(dict(name=title,uuid=key,type='cube',box_uv=False,autouv=0,
        origin=vector(c),rotation=vector(rot),faces={},to=vector(c+half),**{'from':vector(c-half)}))
    nodes[g]['children'].append(key)
    bones.append(g)

def arc(g,title,points,widths,depths,z=0,lap=.15):
    for a,b,w,d in zip(points,points[1:],widths,depths):
        x,y = np.subtract(b,a)
        solid(g,title,[*(np.add(a,b)*.5),z],(np.hypot(x,y)+min(lap,.47*w),w,d),
              (0,0,np.degrees(np.arctan2(y,x))))

def axis(x):
    return .0042*x*(x-33.8) if x>0 else -.045*x

# Two meandering vines cross between the stones. Alternating relief lets the
# upper and lower tendrils exchange places on both broad faces.
eyes = [i for i,e in enumerate(elements) if e['name']=='Crystal bed']
settings = [(1.14,.94,.11,-13),(4.72,1.17,-.06,4),(8.12,.82,.12,-11),
            (10.79,.58,-.08,-18),(12.83,.44,.07,2),(14.37,.34,-.04,-13)]
crossings = [(-.52,-.18),(2.77,.04),(6.67,-.81),(9.63,-.91),(11.90,-1.26),(13.7,-1.08),(15.19,-1.22)]
for j,(i,(x,r,off,tilt)) in enumerate(zip(eyes,settings)):
    e = elements[i]
    y = axis(x)+off
    delta = world([x,y,0])-e['origin']
    for k in ('origin','from','to'):
        e[k] = vector(delta+e[k])
    e['rotation'] = [0,0,tilt]
    for s in [-1,1]:
        sign = s if j%2==0 else -s
        w = .24+.23*r
        d = 1.23+.35*r
        path = [crossings[j],(x-(.8-.15*s)*r,y+.76*s*r-.014*r*tilt),
                (x+.16*s*r,y+1.02*s*r),(x+(.83+.1*s)*r,y+.68*s*r+.014*r*tilt),crossings[j+1]]
        arc('habaki','S vine',path,[w*1.06,w*.78,w*.92,w*1.08],
            [d+.15*sign,d+.1*sign,d-.07*sign,d-.14*sign],lap=.21)
for s in [-1,1]:
    arc('habaki','Twining spur',[(.4,.86*s),(1.62,1.45*s-.13),(2.78,1.42*s-.24),
        (3.88,1.73*s-.37),(4.42,2.03*s-.44)],[.58,.47,.32,.23],[1.35,1.14,.78,.37])
    arc('habaki','Twining spur',[(5.14,1.01*s-.56),(6.5,.95*s-.68),
        (7.7,1.22*s-.83),(8.93,1.12*s-.9)],[.45,.32,.23],[1.38,1,.51])

# Hairpin return over the existing rim. The other vine passes behind it.
arc('habaki','Porcelain tendril',[(-.66,.17),(.10,1.02),(1.19,1.27),(2.27,.81),
     (3.51,-1.13),(4.43,-1.83),(5.73,-1.78),(7.46,-.27),(8.53,-.08)],
    [.36,.46,.48,.42,.37,.31,.28,.23],[1.61,1.75,1.88,1.94,1.96,1.87,1.75,1.62])
# A continuous solid belly carries the fan. The gaps are between vanes,
# above the edge, and every vane has an individual bend and a tapered quill.
def moon(title,points,widths,depths,z=0):
    arc('kissaki',title,points,widths,depths,z,.19)
moon('Crescent lip',[(35,-.45),(37.44,-.26),(39.45,-.93),(41.81,-.92),
     (44.11,-.33),(45.79,.83),(46.9,2.49),(47.46,4.22),(47.63,5.62),(47.59,6.68)],
     [.42,.57,.58,.54,.49,.44,.39,.31,.225],[.32,.35,.36,.34,.32,.31,.27,.25,.23])
moon('Moon blade',[(35.62,.34),(38.04,.51),(40.39,.29),(42.56,.45),(44.5,1.01),
     (46,2),(46.9,3.3),(47.36,4.86),(47.59,6.21)],
     [1.51,2.02,2.40,2.30,1.93,1.37,.77,.34],[.56,.6,.68,.63,.58,.46,.33,.26])
moon('Heel hook',[(39.85,.28),(38.64,-.72),(37.83,-1.4),(37.58,-2.01)],
     [1.08,.62,.26],[.57,.37,.235])
moon('Pierced crest',[(34.86,.65),(37.75,1.84),(40.18,2.42),(42.58,2.83),
     (44.35,2.93),(46.17,3.15),(47.1,4.01)],[.57,.46,.41,.39,.33,.29],[.52,.48,.44,.38,.35,.30])
fan = [
 [(35.64,.69),(37.27,1.51),(38.06,1.86),(38.85,2.51),(39.46,2.92)],
 [(36.66,.63),(38.66,1.88),(39.68,2.30),(40.47,3.16),(40.99,3.84)],
 [(37.82,.58),(40.43,2.19),(41.52,2.76),(42.25,3.86),(42.52,4.62)],
 [(39.13,.31),(42.4,2.5),(43.34,3.05),(44.10,4.39),(44.11,5.31)],
 [(40.81,.18),(44.16,2.64),(45.35,3.49),(45.95,5.01),(45.81,6.02)]]
for j,path in enumerate(fan):
    moon('Angel feather '+str(j+1),path,[.42+.016*j,.74+.069*j,.59+.044*j,.30+.017*j],
         [.66+.016*j,.54,.37,.225])
for s in [-1,1]:
    moon('Fluted cheek',[(35.5,.49),(38.53,.3),(40.74,.07),(42.82,.41),(44.92,1.32),(46.49,2.93)],
         [.23,.5,.68,.51,.25],[.23]*5,.259*s)
    for j,path in enumerate(fan):
        a = (36.03+j*.98,.38-.13*j)
        moon('Ivory flute',[a,(path[1][0]-.38,path[1][1]-.33),path[2]],
             [.4,.26],[.26,.235],s*(.286+.012*j))

# The conical guard, waist and flared end are continuous around the blade.
# Coordinates are sampled on an elliptical section to keep the edge view lean.
stations = [-12.3,-10.45,-7.5,-3.7,2.4,10.7,17.7,22.95,27.05,31.1,35.17,41.04,46.18]
def spine(x):
    y = axis(x) if x<36 else np.interp(x,[36,39,42,44,46.32],[axis(36),.7,.85,1.27,2.98])
    return np.array([x,y,0])
def skin(x,strand):
    radius = np.interp(x,[-12.3,-8,-3,1,5,9,14,21,26,32,36,40,43,46.18],
                        [.4,1.32,2.59,3.82,4.48,4.37,3.71,2.84,2.06,1.74,2.1,2.85,2.63,.58])
    phase = pi*np.interp(x,stations,range(len(stations)))
    theta = phase-.97+strand*(2.83+.16*cos(phase+.65))
    a = theta+.10*sin(2*theta)
    n = np.array([0,cos(a),sin(a)])
    return spine(x)+radius*n*[1,1,.82],n,radius

def band(g,title,a,b,n,w,depth):
    u = ggx.unit(b-a)
    v = ggx.unit(np.cross(n,u))
    normal = np.cross(u,v)
    rot = np.degrees([np.arctan2(v[2],normal[2]),-np.arcsin(u[2]),np.arctan2(u[1],u[0])])
    solid(g,title,(a+b)/2,[np.linalg.norm(b-a)+depth*.46,w,depth],rot)

silk = {}
for strand in range(2):
    for half,(lo,hi) in enumerate(zip(stations,stations[1:])):
        group = f'silk_{strand+1}_{half+1:02}'
        limits[group] = 36
        count = 6 if half in (3,4,5,6,10,11) else 5
        steps = np.linspace(lo,hi,count+1)
        for j,(x,t) in enumerate(zip(steps,steps[1:])):
            a,b = skin(x,strand)[0],skin(t,strand)[0]
            _,n,r = skin((x+t)/2,strand)
            width = (.56+.865*r)*(1-.18*strand)*(1+.105*sin(x*.52+2*strand))
            silk[len(elements)] = (strand,half,j,count)
            band(group,'Porcelain silk',a,b,n,width,.31+.087*r)
# A divided leaf peels away from its parent turn. Both tips share the same
# scale and pivot as the root, even during the fast Iai release.
def fork(strand,half,x,path,short):
    group = f'silk_{strand+1}_{half+1:02}'
    root = skin(x,strand)[0]
    def sweep(points,widths):
        for a,b,w in zip(points,points[1:],widths):
            band(group,'Trailing silk',np.asarray(a),np.asarray(b),[0,0,1],w,.24+.2*w)
    sweep([root]+path,[1.29,.91,.59,.26])
    sweep([path[0]]+short,[.69,.41,.24])
fork(0,4,6.04,[(4.13,4.06,1.1),(2.03,4.73,.65),(-.3,4.64,.3),(-2.6,3.86,.07)],
     [(2.66,5.36,1.06),(1.6,6.11,.73),(-.19,6.19,.56)])
fork(0,5,12.83,[(11.32,-5.4,.4),(9.28,-6.21,.12),(7.13,-6.36,.26),(4.55,-5.81,.67)],
     [(10.24,-6.42,-.11),(8.96,-7.35,.16),(7.65,-7.66,.44)])
fork(0,8,29.43,[(29.06,1.51,.61),(27.65,2.08,.32),(25.92,2.32,-.1),(24.47,2.23,-.34)],
     [(28.1,2.54,.33),(26.97,3.19,.23),(26.04,3.27,.13)])
fork(0,11,42.40,[(44.15,-1.25,1.12),(46.12,-1.21,.98),(48.17,-.51,.89),(49.97,.77,.61)],
     [(45.3,-2.08,.95),(46.15,-2.64,.65),(47.21,-2.86,.47)])

# Free format uses a common texture clock. Reserve its leading hold for all
# three cool clips. The long Iai clip alone reaches the warm exposures.
idle, draw, iai, put = 'sheathed_spiral_idle','unsheathe_collapse','spirit_iai_loop','sheathe_bloom'
fps = 24
lengths = {idle:36,draw:32,iai:96,put:32}
exposures = [(0,0),(.22,0),(.47,0),(.74,0),(1,0),(.87,.24),
             (.62,.55),(.28,.86),(0,1),(0,.80),(0,.52),(0,.23)]
cues = [(0,0),(38,1),(40,2),(42,3),(45,4),(50,3),(52,4),(55,5),
        (57,6),(59,7),(61,8),(71,9),(74,8),(78,9),(82,10),(86,11),(90,0)]
order = [max((a,k) for a,k in cues if a<=f)[1] for f in range(lengths[iai])]

def ease(t,start,end):
    u = min(1,max(0,(t-start)/(end-start)))
    return u*u*(3-2*u)

def motion(clip,f):
    # Grip wind-up, held sheathe, six-frame cut, then wrist follow-through.
    phase = 2*pi*(f%36)/36
    if clip==iai:
        tilt = (-18*ease(f,3,31) - 7*ease(f,44,54) + 63*ease(f,55,62)
                - 42*ease(f,63,88) + 4*ease(f,88,96))
    elif clip==idle:
        tilt = .72*sin(phase)
    else:
        t = f if clip==draw else 32-f
        tilt = 10*(ease(t,1,15)-ease(t,16,32))
    yield 'blade','rotation',(0,0,tilt)
    for name,full in limits.items():
        shell = name.startswith('silk_')
        if shell:
            strand,j = map(int,name.split('_')[1:])
            station = (j-1)//2
            step = station + .24*((j-1)%2) + .09*(strand-1)
        else:
            step = [1.5,2.05,2.38,2.83,3.53,4.22,4.9][int(name.split('_')[-1])]
        if clip==idle:
            s = 1
        elif clip==iai:
            s = ease(f,12+(5.33-step)*2.65,23+(5.33-step)*2.65)*(1-ease(f,51+step,58+step))
        else:
            t = f if clip==draw else 32-f
            s = 1-ease(t,1+3.25*step,14+3.25*step)
        if (name.startswith('iai_core_') and clip!=iai) or (name.startswith('wylk_') and clip==iai):
            s = 0
        # Keep the span of the ribbon until it has settled into the blade.
        # The local tangent follows the bow as the radius shrinks.
        radial = 1+(full-1)*s
        axial = 1+(full-1)*ease(s,0,.22)
        if shell:
            swell = .022*(sin(phase-step*.68)-sin(-step*.68)) if clip==idle else 0
            tangent = [-2.6,-2.6,-3,-6,-5,-2,1,4,6,8,6,22][j-1]
            turn = 4*swell+13*sin(pi*s) if 0<s<1 else 4*swell
            yield name,'rotation',(turn,0,tangent*(1-s)*ease(s,0,.22))
            radial *= 1+swell
        yield name,'scale',(axial,radial,radial)

for clip,count in lengths.items():
    samples, tracks = {}, {}
    for f in range(count+1):
        for g,ch,v in motion(clip,f):
            samples.setdefault((g,ch),[]).append(tuple(round(float(n),8) or 0 for n in v))
    for (g,ch),seq in samples.items():
        tr = tracks.setdefault(groups[g]['uuid'],dict(name=g,type='bone',keyframes=[]))
        for f,v in enumerate(seq):
            if 0<f<count and seq[f-1]==v==seq[f+1]:
                continue
            tr['keyframes'].append(dict(uuid=uid(f'{clip}/{g}/{ch}/{f}'),time=f/fps,channel=ch,
                interpolation='linear',data_points=[dict(zip('xyz',map(str,v)))]))
    bb['animations'].append(dict(name=clip,uuid=uid(clip),length=count/fps,snapping=fps,
        loop='loop' if clip in (idle,iai) else 'hold',animators=tracks))

# Pack once. All exposures use the same nonmirrored UVs, including the back.
L, PAD, PPU = 656, 2, 4
bb['resolution'] = dict(width=L,height=L)
faces,uvs = {},{}
for i,e in enumerate(elements):
    size = np.subtract(e['to'],e['from'])*limits.get(bones[i],1)
    x,y,z = np.maximum(2,np.floor(size*PPU+.5).astype(int)).tolist()
    for side in fast.FACES:
        faces[i,side] = (z,y) if side in ('east','west') else (x,z) if side in ('up','down') else (x,y)
sky = np.zeros(L,int)
for key,(w,h) in sorted(faces.items(),key=lambda it:(-it[1][1],-it[1][0])):
    i,side = key
    span = np.lib.stride_tricks.sliding_window_view(sky,w+6).max(1)
    a = int(span.argmin())
    b = int(span[a])
    sky[a:a+w+6] = b+h+6
    x,y = a+3,b+3
    uvs[key] = [x,y,x+w,y+h]
    elements[i]['faces'][side] = dict(texture=0,uv=uvs[key])
print('Packed',len(uvs),'faces in',L,'x',max(sky),flush=True)

# Material palette. The polished cutting bevel and dark ferrules are the only
# metal-bearing surfaces. The stone itself and the matte shell stay dielectric.
bone,glass,ice = 'alabaster_bone','volcanic_obsidian','wylk_radiance'
recipes = mc.RECIPES
recipes['pearl_edge'] = mc.Recipe('777d9a 969ab6 a6b2cf c8d0e0 e3e6eb f1f1ee fffbf3',(64,111),(62,148),56)
recipes['black_ferrule'] = mc.Recipe('11101e 181827 22223c 333550 414965 5a6182 74799a',(89,140),(115,176),45)
recipes['carved_silk'] = mc.Recipe('797895 898aa9 9e9ebc c0bfd4 e0e1e8 f2f1ec fbf8eb',(155,210),(0,0),58)
recipes['crystal_well'] = mc.Recipe('0a0b12 17132e 302658 474594 7387df aabffd dce6ff',(75,124),(0,0),100)
mc.EMISSIVES.add('crystal_well')
# Hand-paired pixel runs for each of the six actual openings. The raised
# lip occludes the corners, exposing a broken blue reflection in dark glass.
wells = [
 ['0011221100','1122443311','2233114422','1133663322','0011442211','0000221100'],
 ['000011110000','001122334400','002244334400','113311553311','113311663311','002244333322','001122332211','000011110000'],
 ['00112200','11334411','22115522','22331122','00112200'],
 ['112211','224411','113322','001111'],
 ['11331','11551','11221'],['1331','1441']]
# Pointed arches and branching lancets follow the material along each turn.
# The light arris and the lavender cut share a contour, including across seams.
tracery = [
 ((.05,.72),(.16,.56),(.32,.32),(.45,.29),(.61,.55),(.77,.62),(.96,.27)),
 ((.03,.31),(.18,.5),(.29,.63),(.41,.53),(.58,.26),(.66,.31),(.86,.68),(.98,.64)),
 ((.02,.64),(.14,.53),(.31,.27),(.4,.36),(.54,.64),(.64,.59),(.81,.28),(.96,.41)),
 ((.02,.28),(.19,.61),(.32,.47),(.49,.26),(.6,.41),(.74,.71),(.93,.46)),
 ((.02,.6),(.16,.68),(.31,.47),(.42,.31),(.57,.47),(.72,.65),(.9,.54),(.98,.24)),
 ((.02,.57),(.10,.37),(.24,.24),(.4,.58),(.55,.71),(.69,.41),(.79,.28),(.96,.61))]
leaves = [
 ((.12,.56,.39),(.62,.95,.43)),
 ((.03,.33,.46),(.4,.8,.35)),
 ((.11,.45,.42),(.45,.72,.33),(.71,.98,.42)),
 ((.06,.36,.41),(.57,.9,.37)),
 ((.21,.62,.35),(.62,.97,.44)),
 ((.01,.32,.43),(.29,.65,.34),(.63,.93,.45))]

def lace(b,u,v,index,inside):
    strand,half,j,count = silk[index]
    t = (j+u)/count
    turn = half//2
    if strand: t = 1-t
    if half%2: v = 1-v
    if inside: v = 1-v
    b.tone.fill(4)
    b.dab(v<.14,3,126)
    b.dab(v>.82,3 if inside else 5,127)
    b.dab((v>.72)&(v<.84),5 if inside else 6,132)
    if b.h<5:
        b.dab(v<.33,3 if inside else 4,127)
        return
    def cut(line,sel,shade):
        d = v-line
        b.dab(sel&(d<-.02)&(d>-.13),5,133)
        b.dab(sel&(abs(d)<.045),shade,123)
    tx,ty = zip(*tracery[turn])
    stem = np.interp(t,tx,ty)
    cut(stem,t>.015,3 if inside else 2)
    if b.h>=8:
        for a,z,spread in leaves[turn]:
            q = (t-a)/(z-a)
            sel = (q>=0)&(q<=1)
            # Pinched ogive with a small, off-center fork inside each lobe.
            lift = np.interp(q,[0,.17,.43,.61,.85,1],[0,.51,.82,1,.42,0])
            sign = -1 if np.interp(a+.5*(z-a),tx,ty)>.46 else 1
            branch = stem+sign*spread*lift
            cut(branch,sel,3 if strand or inside else 2)
            if b.h>=12 and not inside:
                spur = stem+sign*spread*np.interp(q,[.32,.56,.76,.9],[0,.38,.49,.2])
                cut(spur,sel&(q>.32)&(q<.9),3)
        b.dab((v>.89)&(v<.97),3,126)
    if inside:
        b.dab(v>.91,2,124)

def carve(key,w,h):
    i,side = key
    e = elements[i]
    title = e['name']
    g = bones[i]
    b = mc.Brush(w,h,side,i)
    u,v = b.u,b.v
    front = side in ('south','north')
    if side=='north':
        u = 1-u
    cut = b.dab
    # Small faces use two linked strokes, never isolated flecks.
    def stroke(points,thick,tone,z,lo=0,hi=1):
        path = np.interp(u,np.linspace(lo,hi,len(points)),points)
        cut((u>=lo)&(u<hi)&(abs(v-path)<=thick),tone,z)
    mat = bone
    kind = None
    glow = np.zeros((h,w),np.uint8)
    b.tone.fill(4)
    if title in ('Porcelain silk','Trailing silk'):
        mat = 'carved_silk'
        inside = side=='north'
        if front:
            if title=='Porcelain silk':
                lace(b,u,v,i,inside)
            else:
                stroke([.88,.52,.26],.14,3,126)
                stroke([.65,.33,.16],.15,6,133)
            # Backlight falls across the inner surface, reaching only the
            # scooped lower edge of the outside.
            if inside:
                glow[:] = np.rint(1+3*v+1.2*np.maximum(0,1-abs(u-.57)*2))
            else:
                glow[:] = np.clip(np.floor(8*(v-.62+.12*(u-.45))),0,3)
        else:
            b.tone.fill(dict(up=5,down=3,west=3,east=4)[side])
            cut((u<.36)&(v>.33),2 if side!='up' else 4,125)
            facing = 1-v if side=='up' else v if side=='down' else 1-u if side=='east' else u
            glow[:] = np.round((1.3 if side=='up' else 3.6)*facing)
        kind = 'bloom'
    elif title=='Crystal bed' and front:
        mat = 'crystal_well'
        rows = wells[eyes.index(i)]
        pigment = np.array([list(row) for row in rows],np.uint8)
        b.tone[:] = pigment if side=='south' else pigment[:,::-1]
        b.height[:] = 121+b.tone*2
    elif title in ('Obsidian haft','Obsidian spine','Dark ground','Throat','Crystal bed','Grip facet','Spire flank'):
        mat = 'black_ferrule' if title in ('Throat','Spire flank') else glass
        b.tone.fill(1)
        stroke([.08,.42,.24,.15],.18,2,130)
        stroke([.79,.63,.86],.13,0,124)
        if front and h>=4:
            stroke([.42,.26,.35],.09,4 if mat==glass else 5,132,.06,.59)
            stroke([.92,.65,.65],.08,3,130,.62,1)
        if title=='Obsidian spine' and front:
            kind = 'bloom'
            glow[:] = np.clip(4-np.floor(abs(v-.42)*10),0,4)
    elif title in ('Inner Wylk','Wylk thorn','Exposed vein','Grip glint'):
        mat = ice
        b.tone.fill(4 if title!='Wylk thorn' else 3)
        stroke([.19,.67,.45,.31],.19,5,131,.04,.75)
        stroke([.78,.69,.19],.12,3,125,.26,.92)
        if title=='Inner Wylk':
            stroke([.32,.32,.61,.65],.23,6,132,.34,.81)
        if g.startswith('iai_core'):
            kind,mat = 'bloom',glass
            glow[:] = b.tone
            b.tone[:] -= 3
        if title=='Grip glint':
            b.tone.fill(5)
    elif title in ('Honed edge','Crescent lip','Heel hook'):
        mat = 'pearl_edge'
        b.tone.fill(5 if side!='up' else 4)
        stroke([.24,.21,.45,.25],.21,4,125)
        cut(v>.64,6,133)
        if w>=9: stroke([.41,.57],.1,4,130,.12,.61)
        kind = 'spirit'
        glow[:] = np.clip(np.floor(1.8+5.2*v),1,6) if front else (6 if side=='down' else 3)
    elif title in ('Ground facet','Fluted cheek'):
        b.tone.fill(2)
        stroke([.18,.31,.58,.28] if i in (59,63,81,85) else [.24,.5,.2],.29,3,128)
        stroke([.9,.5,.68],.16,1,123,.16,.84)
        kind = 'spirit'
        glow[:] = np.where(v<.5,3,5)
        glow[(u>.31)&(u<.53)&(v>.5)] = 6
        glow[(u>.76)&(v<.5)] = 4
    else:
        if title in ('Folded binding','Twisted ferrule'):
            cut(v>.54,3,126)
            cut((u>.49)&(v>.68),2,124)
            cut((v<.48)&(u>.38),5,131)
        elif title=='Porcelain tendril':
            mat = 'carved_silk'
            b.tone.fill(6 if front else 4)
            cut(v>.65,4,126)
            cut((u<.33)&(v<.53),5,131)
        elif title in ('S vine','Twining spur'):
            cut(v>.58,3,126)
            cut((u<.32)&(v>.4),2,124)
            if h>=4: stroke([.14,.49,.15],.13,5,133)
            if front:
                cut(v<.4,4,132)
                cut((v>.60)&(u<.85),2,125)
        else:
            stroke([.8,.74,.88,.81] if i in (53,75,86) else [.86,.91,.65,.82],.13,3,126)
            if h>=4 and w>=5:
                stroke([.48,.32,.54,.38],.10,5,132,.04,.83)
                stroke([.66,.51,.68],.068,2,124,.17,.79)
            if title.startswith('Angel feather') and front:
                stroke([.85,.63,.42],.19,2,124)
                stroke([.65,.45,.23],.18,5,133)
            if title=='Moon blade' and front:
                stroke([.83,.51,.42,.17],.12,3,125)
                stroke([.73,.4,.28,.15],.065,5,133)
            if title in ('Solid heart','Moon blade','Ivory flute','Mune','Pierced crest') or title.startswith('Angel feather'):
                kind = 'spirit'
                if title in ('Solid heart','Moon blade'):
                    glow[:] = np.floor(np.clip(8*(v-.56),0,4))
                    glow[(abs(v-.37)<.09)&(u>.18)] = 3
                else:
                    glow[:] = np.where(v>.56,2,0)
        if side=='down':
            b.tone[:] = np.minimum(3,b.tone)
        if title in ('Quillon','Calyx') and w>=5:
            stroke([.23,.6,.47],.18,2,125,.16,.74)
    if mat==bone:
        edge = (b.x==0)|(b.y==0)|(b.x==w-1)|(b.y==h-1)
        b.tone[edge] = np.minimum(b.tone[edge],4)
    tile = b.finish(mat)
    # A continuous polish across each inlaid face keeps both the cool and hot
    # versions of the packed MER surface quiet where the light crosses relief.
    if kind:
        for channel in ('roughness','metallic'):
            values = tile.maps[channel].astype(float)
            lo,hi = values.min(),values.max()
            if hi-lo>11:
                mid = (lo+hi)/2
                tile.maps[channel] = np.rint(mid+(values-mid)*10/(hi-lo)).astype(np.uint8)
    if mat in mc.EMISSIVES:
        # The deepest three tones are a non-emitting stone seat.
        power = np.array([0,0,0,.32,.58,.83,1])
        tile.maps['emissive'][:] = np.rint(tile.maps['albedo'][:,:,:3]*power[b.tone,None])
    mc.cluster(glow,glow)
    return tile,kind,glow

# Heated palettes use the same relief, F0 and roughness as their substrates.
# Index zero is reserved for unlit areas, including the recesses.
def ramp(hexes):
    return np.array([list(bytes.fromhex(s)) for s in hexes.split()],float)
tints = dict(
    bloom=ramp('000000 621328 982a43 c64659 e87380 f6a5aa ffc2bc'),
    spirit=ramp('000000 8e1329 ab182f b6122f e83148 ff9792 fff5e9'))
weights = dict(bloom=[0,.15,.27,.4,.55,.67,.8],spirit=[0,.17,.36,.81,.90,.94,.99])
power = dict(bloom=[0,.25,.4,.56,.69,.82,.93],spirit=[0,.34,.52,.62,.84,1,1])
prepared = {}
def pigment_lut(material,kind,amount):
    key = (material,kind,amount)
    if key not in prepared:
        recipe = recipes[material]
        name = f'{material}_{kind}_{round(amount*100)}'
        rgb = recipe.palette[None].astype(float)
        tint = tints[kind][:,None]
        mix = np.array(weights[kind])[:,None,None]*amount
        light = np.array(power[kind])[:,None,None]*amount
        pigment = np.rint(rgb*(1-mix)+tint*mix).astype(np.uint8)
        emit = np.rint(tint*light).astype(np.uint8)[:,0]
        colors = ' '.join(bytes(c).hex() for c in pigment.reshape(-1,3))
        recipes[name] = mc.Recipe(colors,recipe.roughness,recipe.metallic,100)
        mc.EMISSIVES.add(name)
        prepared[key] = name,pigment,emit
    return prepared[key]

def illuminate(base,kind,glow,amount):
    if not amount or not glow.any():
        return base
    name,lut,emission = pigment_lut(base.material,kind,amount)
    maps = base.maps.copy()
    rgb = maps['albedo'][...,:3]
    tone = (rgb[...,None]==recipes[base.material].palette.T).all(axis=2).argmax(axis=2)
    # Join a clipped end of a stroke before tinting it. The emission mask
    # stays fixed across the pulse.
    code = glow.astype(int)*16+tone
    mc.cluster(code,code)
    level = code//16
    rgba = maps['albedo'].copy()
    rgba[...,:3] = lut[level,code%16]
    maps.update(albedo=rgba,emissive=emission[level])
    return mc.Tile(name,maps,base.inlay)

channels = dict(albedo=[19,18,33,255],normal=[128,128,255],height=128,
                roughness=217,metallic=0,emissive=[0,0,0])
rows = len(exposures)
maps = {ch:np.tile(np.uint8(value),(L*rows,L,1) if isinstance(value,list) else (L*rows,L))
        for ch,value in channels.items()}
tiles,strip_uvs = {},{}
mask = np.zeros((L*rows,L),bool)
for key,(w,h) in faces.items():
    base,kind,glow = carve(key,w,h)
    x,y,r,b = uvs[key]
    variants = {0:base}
    for tick,(bloom,fire) in enumerate(exposures):
        amount = bloom if kind=='bloom' else fire if kind=='spirit' else 0
        if amount not in variants:
            variants[amount] = illuminate(base,kind,glow,amount)
        tile = variants[amount]
        y0,y1 = y+tick*L,b+tick*L
        tiles[tick,key] = tile
        strip_uvs[tick,key] = [x,y0,r,y1]
        region = np.s_[y0-PAD:y1+PAD,x-PAD:r+PAD]
        for ch,pixels in tile.maps.items():
            borders = [(PAD,PAD),(PAD,PAD)]+([(0,0)] if pixels.ndim==3 else [])
            maps[ch][region] = np.pad(pixels,borders,mode='edge')
        if kind and amount:
            lit = glow>0
        elif base.material in mc.EMISSIVES:
            lut = recipes[base.material].palette
            lit = (base.maps['albedo'][...,:3,None]==lut.T).all(2).argmax(2)>=3
        else:
            continue
        mask[region] = np.pad(lit,PAD,mode='edge')

maps['mer'] = np.stack([maps['metallic'],maps['emissive'].max(2),maps['roughness']],axis=2)
for ch,pixels in maps.items():
    mc.save_channel(tex/(ch+'.png'),ch,pixels[:L])
    mc.save_channel(tex/('spirit_'+ch+'.png'),ch,pixels)
alpha = np.where(maps['mer'][:,:,1]>0,32,0).astype(np.uint8)
mc.save_channel(tex/'emissive_anim.png','emissive',np.dstack((maps['emissive'],alpha)))
# Native Free material. Custom indices use the same clock as the 24 Hz rig.
material_id = uid('Rafel • Wylk')
bb['texture_groups'] = [dict(name='Rafel • Wylk',uuid=material_id,is_material=True)]
for i,ch in enumerate(('albedo','normal','height','mer')):
    name = 'spirit_'+ch+'.png'
    blob = base64.b64encode((tex/name).read_bytes()).decode()
    bb['textures'].append(dict(uuid=uid(name),name=name,id=str(i),group=material_id,internal=True,
        file_format='png',visible=True,render_mode='default',pbr_channel='color' if not i else ch,
        source='data:image/png;base64,'+blob,width=L,height=rows*L,uv_width=L,uv_height=L,
        fps=fps,frame_order_type='custom',frame_order=' '.join(map(str,order)),frame_interpolate=False))
payload = json.dumps(bb,ensure_ascii=False,separators=(',',':')).encode()
model.write_bytes(payload)
model.with_name('ZohShia_LS.bbmodel').write_bytes(payload)
scene = fast.BBScene(model)
maps = {ch:np.asarray(Image.open(tex/('spirit_'+ch+'.png'))) for ch in maps}
print('Saved',len(elements),'cubes and',rows,'material frames',flush=True)

# Native validation and photography both read the project from disk.
pairs = [(idle,idle),(idle,draw),(draw,iai),(iai,iai),(iai,put),(put,idle),(draw,put)]
joins = {}
for a,b in pairs:
    end = scene.collect_quads(a,lengths[a]/fps)[1]
    start = scene.collect_quads(b,0)[1]
    joins[a+' -> '+b] = float(np.linalg.norm(end-start,axis=1).max())
print('Boundary errors (BB)',joins,flush=True)

def pose(clip=None,f=0):
    # Free mode animates the flipbook on Timeline.time, shared by every clip.
    tick = int(scene.bb['textures'][0]['frame_order'].split()[f%len(order)])
    return scene.collect_quads(clip,f/fps)[0],tick

def studio(W,H):
    # One orthographic studio with two exposures of the same animated sword.
    # Light directions are in camera space. Each exposure uses its own UV frame.
    y,x = np.ogrid[:H,:W]
    u,v = x.astype(np.float32)/W,y.astype(np.float32)/H
    pool = np.exp(-4.3*((u-.46)**2+(v-.46)**2))
    key = np.exp(-((v+.83*u-.73)/.34)**2 - ((u-.39)/.68)**2)
    bg = np.float32([7,10,22])+pool[:,:,None]*np.float32([26,28,40])+key[:,:,None]*np.float32([27,36,47])
    color,glow = [np.zeros((H,W,3),np.uint8) for _ in range(2)]
    occupied = np.zeros((H,W),bool)
    for (quads,tick),eye,angle,span,center in [
        (pose(idle),(-.29,.23,1),16.5,.79,(.431,.368)),
        (pose(iai,65),(.18,.16,1),-19,.83,(.545,.636))]:
        basis = fast.matrix_zyx(0,0,angle) @ fast.build_camera_basis(ggx.unit(np.array(eye)))
        quads = [(p@basis.T,uv,k) for p,uv,k in quads]
        xyz = np.vstack([p for p,_,_ in quads])
        scale = W*span/np.ptp(xyz[:,0])
        mid = (xyz.min(0)+xyz.max(0))/2
        projection = np.diag([scale,-scale,1])
        offset = [W*center[0],H*center[1],0] - mid@projection
        hit,data = ggx.raster(quads,(projection,offset),W,H)
        bank = {k:img[L*tick:L*(tick+1)] for k,img in maps.items()}
        rgb,emit = [np.empty((len(data),3),np.uint8) for _ in range(2)]
        for start in range(0,len(data),230000):
            part = slice(start,start+230000)
            light,em = ggx.shade(quads,data[part],np.array([0.,0.,1.]),bank,[-13,22,33])
            light = .87*light+.24*em if not tick else .81*light-.18*em
            shoulder = np.maximum(light-.61,0)
            mapped = np.minimum(light,.61)+.39*shoulder/(shoulder+.39)
            rgb[part] = np.uint8(255*np.where(mapped<.00313,12.92*mapped,1.055*mapped**(1/2.4)-.055))
            emit[part] = np.uint8(255*em)
        occupied |= hit
        color[hit],glow[hit] = rgb,emit
    shadow = Image.fromarray(occupied.astype(np.uint8)*255).filter(ImageFilter.GaussianBlur(.036*H))
    fall = int(.04*H)
    bg[fall:] *= 1-.47*np.asarray(shadow)[:-fall,:,None]/255
    bg[occupied] = color[occupied]
    for radius,strength in [(.004,.35),(.020,.56),(.055,.62)]:
        veil = Image.fromarray(glow).filter(ImageFilter.GaussianBlur(radius*H))
        bg += np.asarray(veil)*np.float32(strength)
    return Image.fromarray(np.uint8(np.clip(bg,0,255)))

def photo(state,W,H,eye=(0,0,1),roll=0,margin=1.08,focus=None,channel=None):
    q,tick = state
    bank = {ch:p[tick*L:(tick+1)*L] for ch,p in maps.items()}
    d = ggx.unit(np.array(eye,float))
    right,up,_ = fast.build_camera_basis(d)
    cs,sn = cos(radians(roll)),sin(radians(roll))
    axes = np.stack([cs*right-sn*up,-sn*right-cs*up,d],1)
    pts = np.vstack([p for p,uv,k in q])@axes
    mid = (pts.max(0)+pts.min(0))/2
    scale = min([W,H]/np.ptp(pts[:,:2],axis=0))/margin
    if focus:
        mid = np.array(focus[:3])@axes
        scale = W/focus[3]
    view = axes*[scale,scale,1],[W/2,H/2,0]-mid*[scale,scale,1]
    if focus:
        def visible(v):
            xy = (v@view[0]+view[1])[:,:2]
            return (xy.max(0)>0).all() and (xy.min(0)<[W,H]).all()
        q = [quad for quad in q if visible(quad[0])]
    pixels,data = ggx.raster(q,view,W,H)
    y,x = np.ogrid[:H,:W]
    u,v = x.astype(np.float32)/W,y.astype(np.float32)/H
    field = np.exp(-3.7*((u-.50)**2+(v-.43)**2))
    bg = np.uint8([12,14,30]+field[:,:,None]*np.array([33,42,61],np.float32))
    if channel:
        a,b = data[:,3:5].astype(int).T
        sample = bank[channel][b,a]
        if channel=='height':
            sample = np.clip(128+(sample.astype(float)-128)*14,0,255)
        bg[pixels] = sample[:,None] if sample.ndim==1 else sample[:,:3]
        return Image.fromarray(bg)
    glow = np.zeros_like(bg)
    result = np.empty((len(data),3),np.uint8)
    light = np.empty_like(result)
    for start in range(0,len(data),260000):
        s = slice(start,start+260000)
        color,em = ggx.shade(q,data[s],d,bank,np.array([-25,39,40]))
        color = color*.92+em*.33
        upper = np.maximum(color-.61,0)
        mapped = np.minimum(.61,color)+.39*upper/(upper+.39)
        result[s] = np.uint8(255*np.where(mapped<=.0031308,12.92*mapped,1.055*mapped**(1/2.4)-.055))
        light[s] = np.uint8(255*em)
    bg[pixels],glow[pixels] = result,light
    for r,gain in [(max(2,scale*.35),.55),(scale*1.12,.48),(scale*2.1,.41)]:
        halo = np.asarray(Image.fromarray(glow).filter(ImageFilter.GaussianBlur(r)))
        bg = np.uint8(np.minimum(bg+gain*halo,255))
    return Image.fromarray(bg)

# One audit of all physical strip frames, including the packed MER atlas.
audit = mc.audit_deai_textures(tiles,uvs=strip_uvs,atlas=maps)
leaks = np.count_nonzero(np.any(maps['emissive'],axis=2)&~mask)
assert not leaks and not max(joins.values())
same_files = model.read_bytes()==model.with_name('ZohShia_LS.bbmodel').read_bytes()
assert same_files
sizes = np.array([np.subtract(e['to'],e['from'])*limits.get(g,1)
                  for e,g in zip(elements,bones)])
fan_min = float(sizes[np.array(bones)=='kissaki'].min())
assert fan_min>=.26
metrics = dict(version='3.5',byte_identical_models=same_files,
    geometry=dict(source=source.name,cubes=len(scene.elements),meshes=sum(e['type']=='mesh' for e in elements),
    ribbon_cubes=len(silk),turns=6,tail_forks=4,tail_cubes=sum(e['name']=='Trailing silk' for e in elements),
    fan_ribs=len(fan),kissaki_min_BB=round(fan_min,6),crystal_beds=len(eyes),
    vine_cubes=sum(e['name'] in ('S vine','Porcelain tendril') for e in elements)),
    motion=dict(fps=fps,clips=lengths,join_errors_BB=joins,max_join_error_BB=max(joins.values())),
    uv=dict(density=PPU,pad=PAD,positive=len(uvs),min_det=audit['min_uv_det'],overlaps=audit['uv_overlaps']),
    texture=dict(atlas=[L,L],strip=[L,L*rows],frames=rows,frame_order=order,emission_leaks=int(leaks),
    checkerboards=audit['checkers'],orphans=audit['orphans'],channels=list(mc.CHANNELS)),
    audit=audit)
(out/'deai_metrics.json').write_text(json.dumps(metrics,indent=2)+'\n')
print('Audited',audit['faces'],'face samples, leaks',leaks,flush=True)

fonts = Path('/System/Library/Fonts/Supplemental')
pearl, gold, mist, rose = '#f7f2e8','#dbcaa8','#9eb6db','#f29a9d'
serif, sans = 'Baskerville.ttc','DIN Alternate Bold.ttf'
def text(im,xy,msg,size,color=pearl,font=sans,anchor='lm'):
    face = ImageFont.truetype(str(fonts/font),size)
    ImageDraw.Draw(im).text(xy,msg,font=face,fill=color,anchor=anchor)

def seal(im,x,y,r):
    pen = ImageDraw.Draw(im)
    for s in [-1,1]:
        pen.line([(x,y-r),(x+s*r*.62,y),(x,y+r)],fill=gold,width=3)
        pen.polygon([(x+s*r*.87,y),(x,y-r*.17),(x,y+r*.17)],fill=gold)
    pen.polygon([(x-r*.13,y),(x,y-r*.59),(x+r*.13,y),(x,y+r*.59)],fill=pearl)

def sheet(h,subject,caption):
    im = Image.new('RGB',(3840,h),'#0c0e1d')
    seal(im,110,101,42)
    text(im,(187,101),'Blazing Rafel',89,pearl,serif)
    text(im,(748,103),subject,39,gold)
    text(im,(3768,103),caption,35,mist,anchor='rm')
    ImageDraw.Draw(im).line((70,186,3770,186),fill='#776d61',width=2)
    return im

def panel(im,x,y,picture,label,note):
    text(im,(x+3,y+40),label,51,pearl,serif)
    text(im,(x+picture.width-4,y+43),note,31,mist,anchor='rm')
    im.paste(picture,(x,y+90))

studio(3840,2160).save(out/'pbr_hero.png')
print('Studio pair saved',flush=True)

folio = sheet(3840,'LIVING SHELL   /   V3.5','ZOH SHIA    /    LONG SWORD')
panel(folio,70,206,photo(pose(),3700,472,margin=1.10),'Drawn blade','FRONT    /    +Z')
panel(folio,70,788,photo(pose(),3700,472,(0,0,-1),margin=1.10),'True rear','REAR    /    −Z')
panel(folio,70,1370,photo(pose(),1808,596,(-.23,.25,1),4,focus=(7.8,7.5,0,23.3)),
      'Porcelain vines','COLLAR    /    WYLK')
panel(folio,1962,1370,photo(pose(),1808,596,(-.11,.18,1),-10,focus=(50.3,10.7,0,30.6)),
      'Five-feather crest','KISSAKI    /    BONE')
panel(folio,70,2080,photo(pose(idle),3700,722,(-.1,.26,1),0,1.075),
      'Spiral cocoon','SHEATHED    /    00')
panel(folio,70,2910,photo(pose(iai,47),3700,737,(.04,-.19,1),19.5,1.075),
      'Crimson backlight','IAI BLOOM    /    47')
folio.save(out/'showcase_sheet.png')
del folio
print('Showcase saved',flush=True)

# A grip-relative camera keeps the collapse readable through the slash.
strip = sheet(2180,'DRAW AND RETURN','24 FPS    /    CLIP FRAME')
cards = [(idle,0,'At rest','IDLE'),(draw,11,'First fold','DRAW'),(draw,19,'Tip release','DRAW'),
         (draw,32,'Drawn','DRAW'),(iai,47,'Iai bloom','IAI'),(iai,56,'Breakaway','IAI'),
         (iai,65,'Spirit Red','IAI'),(put,18,'Return','SHEATHE')]
for n,(clip,f,title,sub) in enumerate(cards):
    x = 70+465*n
    tilt = scene.clips[clip]['blade']['rotation']
    angle = fast.eval_channel(tilt,f/fps,[0]*3)[2]
    strip.paste(photo(pose(clip,f),445,1705,(.06,.16,1),79-angle,1.09),(x,225))
    accent = rose if clip==iai else gold
    ImageDraw.Draw(strip).line((x,1931,x+444,1931),fill=accent,width=3)
    text(strip,(x+20,2000),title,56,pearl,serif)
    text(strip,(x+22,2083),f'{sub}    /    {f:02d}',33,accent)
strip.save(out/'morph_strip.png')
del strip
print('Motion strip saved',flush=True)

proof = sheet(2520,'SIX CHANNELS','IAI BLOOM    /    47        •        SPIRIT RED    /    65')
items = [('albedo','Albedo','sRGB'),('normal','Normal','TANGENT    /    +Y'),
         ('roughness','Roughness','LINEAR'),('metallic','Metallic','LINEAR'),
         ('height','Height','RELIEF ×14    /    MID 128'),('emissive','Emission','sRGB    /    NO BLOOM')]
for i,(ch,title,note) in enumerate(items):
    pair = Image.new('RGB',(1829,634),'#0c0e1d')
    for j,(f,roll) in enumerate([(47,18),(65,-38)]):
        pair.paste(photo(pose(iai,f),1829,311,(0,0,1),roll,1.06,channel=ch),(0,j*323))
    panel(proof,70+i%2*1870,211+i//2*762,pair,title,note)
proof.save(out/'pbr_channels_sheet.png')
print('Channel sheet saved',flush=True)
