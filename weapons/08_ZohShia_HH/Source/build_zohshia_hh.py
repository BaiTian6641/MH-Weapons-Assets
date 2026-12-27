#!/usr/bin/python3
"""Blazing Gariel V4.5 • build both Blockbench releases from the approved W1 base."""
import base64, json, sys, uuid
from copy import deepcopy
from math import atan2, cos, degrees, exp, hypot, pi, radians, sin, tau
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root/'_inputs'))
import deai_mc_tex as tex
import preview_bbmodel_fast as bb
import preview_pbr as pbr

out = root/'Model/ZohShia_HH_V2.bbmodel'
textures, preview = root/'Textures', root/'Preview'
animation_only = '--animation-only' in sys.argv
master = json.loads((root/'Model/ZohShia_HH_W1.bbmodel').read_text())
project = deepcopy(master)
elements, groups, tree = (project[k] for k in ('elements','groups','outliner'))
zero = [0,0,0]
B,O,C,G,M = 'alabaster_bone','volcanic_obsidian','charred_leather','wylk_radiance','oiled_iron'

def uid(s):
    return str(uuid.uuid5(uuid.NAMESPACE_URL,'Gariel/W2/'+s))

def bone(name,origin=zero,parent=None,rotation=zero):
    group = dict(name=name,uuid=uid(name),origin=list(origin),rotation=rotation,isOpen=False)
    groups.append(group)
    children = []
    (tree if parent is None else parent).append(dict(uuid=group['uuid'],children=children))
    return children

def helper(name,origin,size,rotation,parent):
    p,r = np.array(origin),np.array(size)/2
    e = dict(name=name,uuid=uid(name),type='cube',box_uv=False,autouv=0,origin=list(origin),
             rotation=rotation,faces={},to=(p+r).tolist())
    e['from'] = (p-r).tolist()
    elements.append(e)
    parent.append(e['uuid'])
    return e

nodes = {g['name']:n for g,n in zip(groups,tree)}
original = tree[:]
tree.clear()
body = bone('Gariel')
body.extend(original)
# V4.5 • Preserve the fan and crescent in W1 coordinates. Stretch the eye-to-pin
# vector, then move the entire volute assembly rigidly to the new grip position.
pin = next(g['origin'] for g in groups if g['name']=='Grip_fold')
old_pin = np.array(pin)
travel = old_pin * [.18,.18,0]
pin[:] = (old_pin+travel).tolist()

def span(e,a,b,width,depth,roll=0,lap=.24):
    a,b = np.array(a,dtype=float),np.array(b,dtype=float)
    if len(a)==2:
        a,b = np.r_[a,0],np.r_[b,0]
    x,y,z = b-a
    r = np.array([np.linalg.norm(b-a)+lap,width,depth])/2
    p = (a+b)/2
    e.update(origin=p.tolist(),to=(p+r).tolist(),
             rotation=[roll,-degrees(atan2(z,hypot(x,y))),degrees(atan2(y,x))])
    e['from'] = (p-r).tolist()

def carve(parent,name,*args):
    e = helper(f'{name}_{len(elements):03}',zero,[1]*3,zero,parent)
    span(e,*args)

def course(start,path,widths,depths):
    for i,(a,b) in enumerate(zip(path,path[1:])):
        span(elements[start+i],a,b,widths[i],depths[i],lap=.44)

for e in elements:
    part = e['name'].split('_')[0]
    if part in ('Scroll','Curl','Purfling','Grip','Horn','Arris','Nut','Spine') or (part=='Seat' and e['origin'][0]>0):
        for k in ('origin','from','to'):
            e[k] = (np.array(e[k])+travel).tolist()
    if part=='Silk':
        r = np.subtract(e['to'],e['from'])/2
        d = bb.matrix_zyx(*e['rotation'])[:,0]*r[0]
        span(e,e['origin']-d,e['origin']+d+travel,2*r[1],2*r[2],lap=0)

# Seat the arch ring just above the mouths. Its chiseled accents used to
# compete for the same depth as the adjoining forks in the oblique view.
arches = [e for e in elements if e['name'].startswith('Fan arch_')]
for i,e in enumerate(arches):
    depth = .012+.001*i
    e['from'][2] -= depth
    e['to'][2] += depth

course(203,[(6.55,-4.48),(13.46,-3.63),(21.10,-3.04)],[2.93,3.02],[3.61,2.94])
course(212,[(6.69,4.61),(12.4,3.98),(18.36,4.14)],[3.09,2.51],[3.46,2.72])
course(240,[(7.66,-3.25),(21.76,-1.92)],[1.08],[2.89])
course(242,[(8.21,2.68),(18.74,2.98)],[.91],[2.8])
# The sill climbs towards the scroll. Each pair of voussoirs meets at a
# point under the continuous curved ridge, leaving five open lancets.
sill = [(18.1,3.04),(20.43,3.14),(22.8,3.30),(25.20,3.51),(27.62,3.81),(30.08,4.26)]
spring = [(18.54,4.92),(20.98,5.21),(23.49,5.55),(26.02,6.01),(28.58,6.58),(31.26,7.24)]
course(304,[(17.18,5.27),(21.27,6.97),(26.42,7.89),(31.16,9.26),(33.87,9.77)],
       [.88,.72,.72,.54],[1.34,1.18,1.03,.80])
course(308,[(17.5,3.01),(24.18,3.39),(30.18,4.22),(33.44,7.03)],
       [.84,.83,.62],[2.19,1.91,1.18])
for i,(foot,top) in enumerate(zip(sill,spring)):
    span(elements[311+i],foot,top,.64 if i!=5 else .76,1.28-.07*i,roll=-6,lap=.31)
    if i:
        apex = ((top[0]+spring[i-1][0])*.5+.18,top[1]+1.27+.08*i)
        for jamb in [spring[i-1],top]:
            carve(nodes['Tuning_comb']['children'],'Vault',jamb,apex,.55,1.04-.06*i,0,.22)

carve(nodes['Tuning_comb']['children'],'Crest',(31.17,7.04),(33.27,9.70),.64,.97,-8,.27)

# Asymmetric rupture on the reverse. The old inner lip becomes a broken
# obsidian ledge behind the teeth. Sink the crystal into the ledge.
for idx in (254,255,256,257,282,283,284,285):
    e = elements[idx]
    e['name'] = f'Rift_{idx}'
    for k in ('origin','from','to'):
        e[k][2] -= .57
    e['from'][2] -= .24
    e['origin'][2] -= .12
    e['from'][1] -= .26
    e['to'][1] += .26
for idx in (258,259,286,287,302,303):
    for k in ('origin','from','to'):
        elements[idx][k][2] += .32

tear = bone('Obsidian_rupture',parent=body)
# Individual blades step out of the shell in depth and split towards the tips.
for a,b,c,w in [
    ((-4.2,.20),(-5.45,.80),(-7.26,.38),1.24),
    ((-3.57,.89),(-5.11,2.21),(-6.36,2.61),1.37),
    ((-2.31,1.76),(-3.70,3.38),(-5.04,5.31),1.46),
    ((-1.42,2.01),(-1.90,3.33),(-1.74,4.03),1.08),
    ((-.55,1.86),(.48,3.69),(.13,5.98),1.33),
    ((1.51,1.44),(2.30,2.96),(3.57,3.56),1.05),
    ((2.67,1.06),(4.31,2.43),(6.11,2.97),1.16),
    ((3.31,.16),(5.07,.53),(6.03,1.36),1.09),
    ((3.15,-.86),(4.65,-1.45),(6.22,-2.81),1.24),
    ((1.77,-1.21),(2.71,-2.93),(4.84,-4.02),1.36),
    ((.62,-1.91),(.46,-3.12),(1.10,-4.22),1.04),
    ((-.88,-1.89),(-1.88,-3.62),(-2.63,-5.74),1.38),
    ((-2.18,-1.61),(-3.74,-3.38),(-4.83,-3.78),1.17),
    ((-3.26,-.81),(-5.53,-1.74),(-7.87,-3.50),1.30),
    ((-4.21,-.12),(-5.78,-.43),(-6.77,-.85),.98)]:
    knee = (*b,-3.93-.76*(w-1))
    carve(tear,'Fang',(*a,-3.53),knee,w*1.21,1.32,24,.32)
    carve(tear,'Splinter',knee,(*c,-3.10-max(0,-c[0])*.096),w*.38,.64,-29,.18)
for a,b in [((-6.9,3.55),(-3.58,1.79)),((-2.42,5.21),(-1.87,2.15)),
            ((3.72,4.07),(1.31,1.74)),((4.82,-3.33),(2.33,-1.57)),
            ((-3.75,-4.33),(-2.88,-1.75)),((-6.82,-1.41),(-4.16,-.7))]:
    carve(tear,'Shard',(*a,-3.11),(*b,-4.72),.64,.83,29,.24)

# Retain the V4.5 bone hierarchy and rest bases for compatibility.
# Only the Gariel root moves the shaft, including during the draw.
hinge = nodes['Grip_fold']
body.remove(hinge)
bone('Hinge_axis',pin,body,[0,0,180]).append(hinge)
shaft = hinge['children'][:]
hinge['children'].clear()
bone('Shaft_basis',pin,hinge['children'],[0,0,-180]).extend(shaft)

# A straight W1 course remains full length in Edit. Its return lies inside
# it. In Animate the two half-spans pivot about the original end centres.
strings = []
courses = nodes['Ivory_courses']['children']
for j,e in enumerate([e for e in elements if e['name'].startswith('Silk')]):
    centre,rot = np.array(e['origin']),e['rotation']
    size = np.subtract(e['to'],e['from'])
    axis = bb.matrix_zyx(*rot)[:,0]
    courses.remove(e['uuid'])
    for end in (-1,1):
        anchor = centre+end*axis*size[0]/2
        name = f'Course_{j+1}_'+('fan' if end<0 else 'bridge')
        base = bone(name+'_axis',anchor,courses,rot)
        link = bone(name,anchor,base)
        rest = bone(name+'_rest',anchor,link,[0,0,-rot[2]])
        if end<0:
            rest.append(e['uuid'])
        else:
            helper('Return_'+e['name'],centre+axis*size[0]*.25,size*[.5,.92,.92],rot,rest)
        strings.append((j,end,name,size[0]/2))

# Shallow moving inserts. All rest inside the dark well at the origin.
effects = bone('Resonance',parent=body)
emitters = {}
def insert(name,size,angle,point,side):
    children = bone(name,parent=effects)
    helper(name,zero,size,[0,0,angle],children)
    emitters[name] = (point,side)

for sign,side,label in [(1,'south','Front'),(-1,'north','Rear')]:
    insert('Veil_'+label,[8.6,3.9,.036],0,[-.1,0,1.63 if sign>0 else -3.47],side)
    insert('Heart_'+label,[2.04,.94,.044],9.46,[-.56,0,1.95 if sign>0 else -3.71],side)
# Five low glints just above the dark floor, below the perforated ivory.
for j,(x,y,angle) in enumerate([(191,313,-25),(182,379,10),(215,437,37),(225,359,0),(260,343,-17)]):
    insert('Reed_'+str(j),[1.58,.82,.04],angle,[(x-340)/12.5,(354-y)/12.5,1.47],'south')
# start, flight in frames, root, drift, roll. One pale barb at a time lifts from the crown.
flights = [(3,49,(-12,3.8,2.6),(-7.7,14.2,3.1),-31),
           (12,53,(-9,1.1,2.7),(6.2,22.4,3.7),23),
           (25,48,(-13,-2,2.6),(-17.3,5.1,3.9),-58),
           (37,48,(-4,2.1,3.2),(11.6,15.7,2.9),25),
           (49,43,(-11,2.3,2.8),(-4.8,16.9,3.4),-18)]
for j in range(len(flights)):
    insert('Down_'+str(j),[.34,1.21,.21],0,None,'all')

ids = {g['name']:g['uuid'] for g in groups}
idle,draw,hold,play,encore = ('sheathed_carry','unsheathe_draw','drawn_idle',
                              'perform_recital','encore_resonance')
def smooth(x):
    t = max(0,min(1,x))
    return t*t*(3-2*t)
def key(name,channel,values):
    track = tracks.setdefault(ids[name],dict(name=name,type='bone',keyframes=[]))
    point = {k:str(round(float(v),10)+0.) for k,v in zip('xyz',values)}
    track['keyframes'].append(dict(uuid=uid(f'{clip}/{name}/{channel}/{f}'),channel=channel,
        time=f/24,interpolation='linear',data_points=[point]))

# In the rear view the crown sits over the right shoulder and the grip
# trails below the left hip. Both clips share this exact root pose.
carry_position = np.array([-3.0,-1.8,-4.0])
carry_rotation = np.array([3.0,-9.0,-71.0])
clips = []
# The player carries the weight at the heel. Raise the fan on a single
# breath, then answer with a shorter second stroke on the encore.
next(g for g in groups if g['name']=='Gariel')['origin'] = [pin[0],pin[1],0]
for clip,last in [(idle,48),(draw,48),(hold,96),(play,96),(encore,96)]:
    tracks = {}
    clips.append(dict(name=clip,uuid=uid(clip),length=last/24,snapping=24,
                      loop='loop' if clip in (idle,hold) else 'once',animators=tracks))
    for f in range(last+1):
        t = 0 if clip==idle else f if clip==draw else 48
        a = tau*(f%last)/last
        live = clip in (play,encore)
        song = a if live else 0
        if clip==idle:
            offset = carry_position + [0,.13*sin(a),.035*sin(2*a)]
            pose = carry_rotation + [.12*sin(a),.18*sin(a),.29*sin(a)]
        elif clip==draw:
            # Lift off the back first, swing about the hand, then settle
            # under the opening chord. All offsets vanish at the last key.
            reach = smooth(f/34)
            swing = smooth((f-6)/32)
            lift = sin(pi*reach)**2
            settle = smooth((f-31)/7)*(1-smooth((f-38)/10))
            offset = carry_position*(1-reach) + [1.6*lift,4.2*lift,2.7*lift]
            pose = carry_rotation*(1-swing) + [5*lift,15*sin(pi*swing)**2,2.6*settle]
        elif clip==hold:
            offset,pose = [0,.13*sin(a),0],[.75*sin(a),.34*sin(a*2),-.4*sin(a)]
        elif clip==play:
            lift = smooth((f-5)/26)*(1-smooth((f-56)/34))
            pose = [lift*7,-11*lift,-58*lift+2.4*sin(3*a)*lift]
            offset = [1.2*lift,1.9*lift,.75*sin(a)*lift]
        else:
            lift = smooth(f/18)*(1-smooth((f-28)/24))
            echo = smooth((f-40)/16)*(1-smooth((f-65)/29))
            pose = [-9*lift+6*echo,14*lift-7*echo,-32*lift-45*echo]
            offset = [-lift+echo,1.3*lift+.84*echo,.65*lift]
        key('Gariel','position',offset)
        key('Gariel','rotation',pose)
        key('Grip_fold','rotation',zero)
        for j,end,name,half in strings:
            pluck = 0.
            attacks = {draw:[25+3*j],play:[14+j*2,45+3*j],encore:[17+2*j,50+2*(3-j)]}
            for attack in attacks.get(clip,[]):
                age = f-attack
                if age>0:
                    pluck += .258*sin(1.42*age)*exp(-.167*age)*smooth((last-f)/6)
            bow = pluck + (.084+.028*cos(3*song+j))*sin((15+j*2)*song)
            key(name,'rotation',[0,0,-end*degrees(atan2(bow,half))])
            stretch = hypot(half,bow)/half
            key(name,'scale',[stretch*.5,1,1] if end<0 else [stretch,1/.92,1/.92])
        on = smooth((t-19)/19)
        for name,(pos,side) in emitters.items():
            if pos is None:
                j = int(name[-1])
                start,life,origin,drift,angle = flights[j]
                u = (f-start)/life
                moving = live and 0<=u<=1
                scale = .67*sin(pi*u)**1.4 if moving and 0<u<1 else 0.
                loc = np.add(origin,np.multiply(drift,1-(1-u)**1.55)) + [.84*sin(tau*u),.46*sin(pi*u),.38*sin(tau*u)] if moving else zero
                key(name,'rotation',[0,18*sin(tau*u),angle+36*sin(pi*u+j)] if moving else zero)
            else:
                breath = .036*sin(2*a) if clip==hold else 0
                if name.startswith('Reed'):
                    w = .55+breath+.32*sin(song*3+int(name[-1]))*(1-cos(song))*.5
                else:
                    w = .89+breath+.085*sin(3*song)
                    if clip==encore:
                        w += .065*(lift+echo)
                scale = on*w
                loc = pos if t>16 else zero
            key(name,'position',loc)
            key(name,'scale',[scale]*3)

# Feather paths in the original side-profile coordinates. Each path is
# projected onto a face before rasterization. Adjacent slabs share the
# same quill even when their UV islands run in different directions.
tex.RECIPES['ivory_silk'] = tex.Recipe('918697 b1a6b6 c6bdc3 d9d2cc ece4d6 f8f0df fff9eb',
                                        (147,189),(0,0),49)
quills = [
    [(197,238),(239,266),(264,292),(293,336)],

    [(242,219),(274,253),(300,298),(311,322)],

    [(285,217),(304,247),(320,287),(326,317)],
    [(308,223),(325,260),(334,295),(334,317)],
    [(349,234),(348,276),(341,320)],
    [(380,255),(366,287),(352,319)],
    [(412,271),(388,291),(361,322)],
    [(454,281),(410,300),(375,326)],
    [(529,294),(460,298),(416,310),(386,333)],
    [(244,511),(273,463),(312,395)],

    [(282,503),(314,446),(338,391)],
    [(310,494),(323,446),(350,390)],

    [(366,460),(374,424),(385,401),(406,389)],
    [(420,448),(429,417),(451,396)],
    [(563,401),(489,406),(425,419),(373,441)],
    [(93,378),(127,407),(166,439),(215,470)],
    [(111,376),(148,406),(173,431)],
    [(244,474),(258,447),(283,406),(301,388)],
]
barbs = [[(243,240),(257,254),(268,270)],[(269,235),(282,254),(289,273)],
         [(291,236),(299,250),(308,266)],[(314,239),(317,258),(327,280)],
         [(337,246),(340,269),(340,285)],[(358,265),(352,279),(349,293)],
         [(389,283),(370,301)],[(422,294),(395,306)],
         [(292,458),(305,438),(312,420)],[(327,447),(333,426),(347,407)]]
reverse_barbs = [[(159,317),(212,329),(245,341),(294,350)],
                 [(171,285),(231,310),(270,335),(291,343)],
                 [(205,255),(239,289),(279,316),(299,341)],
                 [(152,359),(202,355),(254,362),(293,352)],
                 [(167,389),(221,378),(268,369),(292,360)],
                 [(174,429),(216,399),(258,381),(295,370)],
                 [(204,452),(249,419),(277,394),(308,373)]]

def feather(b,e,side):
    # Form each stair along its dominant axis. Join diagonal corners to
    # prevent isolated pits when a narrow cut crosses the texel grid.
    w,h = b.w,b.h
    size = np.subtract(e['to'],e['from'])
    axes = bb.matrix_zyx(*e['rotation'])
    sign = 1 if side=='south' else -1
    origin = e['origin']+axes[:,2]*sign*size[2]/2
    uv = np.linalg.inv(axes[:2,:2]) * np.array([[sign*w/size[0]],[-h/size[1]]])
    def line(points,tone,bank=False):
        xy = (np.array(points)-[340,354])*[.08,-.08]
        p = np.rint((xy-origin[:2])@uv.T+[(w-1)/2,(h-1)/2]).astype(int)
        if (p.max(0)<-1).any() or (p.min(0)>[w,h]).any():
            return
        for start,end in zip(p,p[1:]):
            dx,dy = end-start
            span = max(abs(dx),abs(dy))
            if not span:
                continue
            shift = np.array([1,0] if abs(dy)>abs(dx) else [0,-1]) if bank else np.zeros(2,int)
            path = np.rint(np.linspace(start,end,span+1)).astype(int)+shift
            if abs(dx)>=abs(dy):
                path = np.vstack((path,np.column_stack((path[1:,0],path[:-1,1]))))
            else:
                path = np.vstack((path,np.column_stack((path[:-1,0],path[1:,1]))))
            x,y = path.T
            valid = (x>=0)&(x<w)&(y>=0)&(y<h)
            b.tone[y[valid],x[valid]] = tone
    b.tone[:] = 4
    paths = quills if sign>0 else quills+reverse_barbs
    for path in paths[::2]:
        line(path,5,True)
    for path in barbs[::2]:
        line(path,5)
    for path in paths:
        line(path,3)

def pigments(b,ink):
    # Tapered stair clusters, laid down with a separate height for each cut.
    h,w = b.h,b.w
    pic = Image.fromarray(b.tone)
    brush = ImageDraw.Draw(pic)
    for level,points in ink:
        brush.line([(round(x*(w-1)/16),round(y*(h-1)/10)) for x,y in points],fill=level)
    b.tone[:] = np.array(pic)

def paint_bone(b,e,side,part,index):
    front_face = side in ('south','north')
    ridge = part in ('Lancet','Ogee','Edge','Grind','Covert','Eyelid','Flute','Barb','Lace','Tracery')
    if front_face:
        b.tone[:] = 4
        if part in ('Shoulder','Breast','Throat','Flute','Cove','Sickle','Heel','Rear mantle',
                    'Scapular','Covert','Socket','Barb','Waist','Lower lip','Upper lip'):
            feather(b,e,side)
        elif ridge or part in ('Ridge','Vault','Sill'):
            if b.h>=4:
                pigments(b,[(5,[(0,3),(6,2),(12,2),(16,3)])])
            if b.h>=6:
                pigments(b,[(6,[(3,3),(8,3)]),(3,[(2,8),(10,8),(14,7)])])
        if part in ('Fan arch','Fork','Stem','Lip','Fan return','Vane'):
            # Keep the fan junctions in one ivory tone.
            b.tone[:] = 4
            # Short cuts on the free spans, stopping before the lapped forks.
            if part=='Fan arch' and b.h>=5:
                b.dab((b.v>.58)&(b.v<.84)&(b.u>.24)&(b.u<.73),5,131)
                b.dab((b.v>.36)&(b.v<.55)&(b.u>.38)&(b.u<.70),3,125)

        if part=='Grind':
            # Long chamfers take the polish along the edge, across the seams.
            b.tone[:] = 4
            b.dab((b.v>.55)&(b.v<.9),5,131)
            b.dab((b.v<.3)&(b.u>.22)&(b.u<.69),3,125)
            if index in (179,182,185,187,189):
                b.dab((b.v>.44)&(b.v<.72)&(b.u>.35)&(b.u<.78),6,132)
        if part=='Shard':
            b.tone[:] = 3
            b.dab(b.v<.47,4,129)
    else:
        m = bb.matrix_zyx(*e['rotation'])
        normal = m @ {'up':[0,1,0],'down':[0,-1,0],'east':[1,0,0],'west':[-1,0,0]}[side]
        base = 4 if normal[1]>.32 else (2 if normal[1]<-.44 else 3)
        if part in ('Fork','Stem','Fan arch','Lip','Socket'):
            base = 2
        b.tone[:] = base
        if b.h>=4 and b.w>=5:
            pigments(b,[(base-1,[(0,8),(5,8),(10,7)]),(base+1,[(4,3),(9,2),(16,2)])])
            if index%3==1:
                pigments(b,[(base-1,[(11,7),(15,6),(16,6)])])
    # Leave the outermost matte texels unburnished. High spots sit one pixel in.
    rim = (b.x==0)|(b.x==b.w-1)|(b.y==0)|(b.y==b.h-1)
    b.tone[rim] = np.minimum(b.tone[rim],4)
    tex.cluster(b.tone,b.height)
    # Extend the neighbouring chalk under a short highlight ending at the bevel.
    for y,x in zip(*np.nonzero(rim & (b.tone>4))):
        v,u = min(tex.neighbors(y,x,b.h,b.w),key=lambda q:b.tone[q])
        b.tone[y,x] = b.tone[v,u] = min(4,b.tone[v,u])
    b.height[:] = np.array([119,122,124,125,129,131,133],dtype='B')[b.tone]
    return b.finish(B)

def dark(b,part,material,side,index):
    # Long reflected facets on the curl, small folded grain on the two handholds.
    if part in ('Fang','Splinter','Rift'):
        b.tone[:] = 1 if side in ('north','south') else 0
        if side in ('north','up','down'):
            b.dab(b.v<.45,2,129)
            b.dab((b.v<.29)&(b.u>.36),4,131)
            b.dab((b.v>.71)&(b.u<.68),0,123)
        if part=='Rift' and side=='north':
            b.tone[:] = 0
            b.dab((b.v>.5)&(b.u<.7),1,125)
    elif material==C:
        b.tone[:] = 2
        pigments(b,[(1,[(0,7),(5,8),(9,7),(14,8),(16,8)]),
                    (3,[(1,2),(6,3),(10,2)]),(1,[(4,10),(6,6),(7,2)]),
                    (3,[(12,5),(14,4),(16,4)])])
    elif material==M:
        b.tone[:] = 2
        pigments(b,[(4,[(1,2),(7,2),(10,3)]),(1,[(6,9),(16,8)])])
    elif part in ('Iris','Wylk','Kohl'):
        b.tone[:] = 2 if part=='Kohl' else (4 if part=='Wylk' else 3)
        pigments(b,[(1,[(0,8),(7,7),(10,9),(16,8)]),(4,[(3,3),(7,2),(13,3)])])
    elif part in ('Deep well','Soundbox','Slit','Crust') or part in emitters:
        b.tone[:] = 0
        if part!='Slit' and part not in emitters:
            pigments(b,[(1,[(1,5),(4,4),(9,4),(14,2)]),(1,[(5,9),(10,7),(14,7)])])
    else:
        b.tone[:] = 2 if part in ('Arris','Purfling') else 1
        if part=='Seat':
            b.tone[:] = 2 if side!='south' else 3
        elif side in ('south','north','up'):
            pigments(b,[(2,[(0,2),(6,2),(11,3),(15,2)]),(0,[(4,8),(11,8),(16,6)]),
                        (3,[(1,3),(5,3),(8,4)])])
            if part in ('Curl','Purfling','Arris','Horn'):
                pigments(b,[(4,[(4,2),(10,2)]),(2,[(8,5),(14,4)])])
    if part in ('Curl','Purfling','Horn','Arris'):
        b.tone[:] = b.tone.clip(2,4)
    b.height[:] = np.array([123,126,128,130,133,134,135],dtype='B')[b.tone]
    return b.finish(material)

# Eight hand-blocked passes of light. The two currents curl in from opposite
# corners. Each list travels along the previous cut and leaves a dimmer wake.
undertow = [[(3,8),(6,6),(10,6)],[(6,6),(10,5),(13,3)],[(10,5),(14,3),(18,3)],
            [(15,3),(19,3),(22,4)],[(20,4),(24,5),(26,7)],[(24,6),(27,8),(30,8)],
            [(23,8),(26,8),(29,9)],[(11,7),(8,8),(4,8)]]
def light_tile(name,side,w,h):
    frames = []
    for f in range(8):
        b = tex.Brush(w,h,side,0)
        if name.startswith('Veil'):
            pic = Image.new('L',(34,16))
            pen = ImageDraw.Draw(pic)
            for path,tone,width in [
              ([(2,8),(6,6),(9,6),(14,3),(18,3),(24,5),(27,8),(31,8)],1,3),
              ([(5,9),(9,10),(13,13),(19,13),(25,10),(28,9)],1,3),
              ([(6,8),(12,5),(16,4),(21,4)],2,2),
              ([(14,12),(20,12),(24,10)],2,2)]:
                pen.line(path,fill=tone,width=width)
            for trail,tone in [(2,2),(1,3),(0,4)]:
                pen.line(undertow[(f-trail)%8],fill=tone,width=2)
                pen.line([(33-x,15-y) for x,y in undertow[(f+2-trail)%8]],fill=tone-1,width=2)
            b.tone[:] = np.asarray(pic.resize((w,h),Image.Resampling.NEAREST))
            if side=='north':
                b.tone[:] = b.tone[:,::-1].copy()
        elif name.startswith('Heart'):
            b.tone[:] = [[0,2,2,3,3,3,0,0],[3,3,4,4,5,5,3,3],[2,2,3,3,3,3,2,2],[0,0,2,2,2,2,0,0]]
            x = [0,1,2,4,5,6,4,2][f]
            b.dab((b.x>=x)&(b.x<x+3)&(b.y<2),6 if f in (2,3,4) else 5,132)
        elif name.startswith('Reed'):
            phase = (f+int(name[-1])*2)%8
            b.tone[:] = [[0,0,1,1,0,0],[1,1,2,2,1,1],[0,1,1,0,0,0]][:h]
            b.dab((b.y==1)&(b.x>=2)&(b.x<4),[1,2,3,3,2,2,1,1][phase],130)
        else:
            b.tone[:] = 6 if f in (1,2,3,4) else 5
            if h>=4:
                b.dab(b.y>h-3,4,126)
        b.height[:] = 126+b.tone
        tile = b.finish(G)
        # Off is transparent on the flipbook and has no E in MER.
        power = tex.RECIPES[G].palette[b.tone].copy()
        power[b.tone==0] = 0
        # In the dark well the blue light scatters through milky crystal.
        cold = power.astype(float)
        frost = cold @ [.21,.57,.22]
        power = np.rint(cold*.58+frost[:,:,None]*[.48,.40,.39]).clip(0,255).astype('B')
        if name.startswith('Reed'):
            power = (power*.71).astype('B')
        if name.startswith('Down'):
            power = ((power.astype(float)*.64)+np.array([87,82,69])).clip(0,255).astype('B')
        frames.append(power)
        if f==0:
            base = tile
            base.maps['emissive'][:] = power
    return base,np.stack(frames)

def paint(e,side,w,h,index,lit):
    name = e['name']
    if lit:
        return light_tile(name,side,w,h)
    part = name if name in emitters else name.split('_')[0]
    brush = tex.Brush(w,h,side,index)
    if part in ('Silk','Return'):
        brush.tone[:] = 5
        brush.dab((brush.u<.07)|(brush.u>.96),3,126)
        return brush.finish('ivory_silk'),None
    if part=='Seat' and e['origin'][0]<0 and side=='south':
        brush.tone[:] = 4
        return brush.finish(B),None
    if part in emitters or part in ('Scroll','Curl','Arris','Grip','Purfling','Horn','Spine',
            'Seat','Slit','Soundbox','Deep well','Crust','Iris','Wylk','Kohl','Nut','Rift','Fang','Splinter'):
        mat = C if part=='Grip' and index in (336,337,338) else O
        if part=='Nut' or (part=='Seat' and side=='south'):
            mat = M
        return dark(brush,part,mat,side,index),None
    return paint_bone(brush,e,side,part,index),None

# Keep all texels in one coordinate system. Only lit faces use the compact
# upper-left window. A clear gutter separates two-pixel edge extensions.
N,F = 1024,256
sizes = []
for i,e in enumerate(elements):
    x,y,z = np.maximum(1,np.floor(np.subtract(e['to'],e['from'])*4+.5)).astype(int).tolist()
    for side,(w,h) in zip(bb.FACES,[(z,y),(z,y),(x,z),(x,z),(x,y),(x,y)]):
        lit = e['name'] in emitters and emitters[e['name']][1] in ('all',side)
        sizes.append((not lit,-h,-(w if w*h>1 else 2),i,side))

maps = {k:np.zeros((N,N)+{'albedo':(4,),'normal':(3,),'emissive':(3,)}.get(k,()),'B') for k in tex.CHANNELS}
maps['albedo'][:] = [19,22,35,255]
maps['normal'][:] = [128,128,255]
maps['height'][:] = 128
maps['roughness'][:] = 225
strip = np.zeros((8,F,F,4),'B')
tiles,uvs = {},{}
x=y=3
row=0
for solid,nh,nw,i,side in sorted(sizes):
    w,h,e = -nw,-nh,elements[i]
    if x+w+3>(N if solid else F):
        x,y,row = 3,y+row+7,0
    tile,sequence = paint(e,side,w,h,i,not solid)
    rect = [x,y,x+w,y+h]
    tiles[i,side],uvs[i,side] = tile,rect
    e['faces'][side] = dict(uv=rect,texture=int(not solid))
    for k,v in tile.maps.items():
        maps[k][y-2:y+h+2,x-2:x+w+2] = np.pad(v,[(2,2),(2,2)]+[(0,0)]*(v.ndim-2),'edge')
    if sequence is not None:
        strip[:,y-2:y+h+2,x-2:x+w+2,:3] = np.pad(sequence,((0,0),(2,2),(2,2),(0,0)),'edge')
    x,row = x+w+7,max(row,h)
strip[:,:,:,3] = strip[:,:,:,:3].any(3)*32
maps['mer'] = np.dstack([maps['metallic'],maps['emissive'].max(2),maps['roughness']])
if not animation_only:
    for k,v in maps.items():
        tex.save_channel(textures/(k+'.png'),k,v)
    tex.save_channel(textures/'emissive_anim.png','emissive',strip.reshape(8*F,F,4))
atlas = {k:np.asarray(Image.open(textures/(k+'.png'))) for k in tex.CHANNELS}
metrics = tex.audit_deai_textures(tiles,uvs=uvs,atlas=atlas)
print('Audited',metrics['faces'],'faces, last atlas row',y+row,flush=True)

native = []
for j,k in enumerate(['albedo','emissive_anim','normal','height','mer']):
    data = base64.b64encode((textures/(k+'.png')).read_bytes()).decode()
    width = F if j==1 else N
    entry = dict(uuid=uid(k),name=k+'.png',internal=True,id=str(j),path='',file_format='png',
                 width=width,height=8*F if j==1 else N,uv_width=width,uv_height=width,visible=True,
                 render_mode='default',source='data:image/png;base64,'+data)
    if j==1:
        entry.update(render_mode='emissive',fps=10,frame_time=2,frame_order_type='loop')
    else:
        entry.update(group=uid('Carved bone'),pbr_channel='color' if j==0 else k)
    native.append(entry)
project.update(name='Blazing Gariel · 炽光笛加百列 · V4.5',model_identifier='zohshia_hh_v2',
    resolution=dict(width=N,height=N),textures=native,animations=clips,
    texture_groups=[dict(name='Gariel · Alabaster and obsidian',uuid=uid('Carved bone'),is_material=True)])
if animation_only:
    approved = json.loads(out.read_bytes())
    assert approved.pop('animations')[2:] == clips[2:], 'Protected V4.5 clips changed'
    assert approved == {k:v for k,v in project.items() if k!='animations'}, 'V4.5 asset changed'
payload = json.dumps(project,ensure_ascii=False,separators=(',',':')).encode()
out.write_bytes(payload)
release = out.with_name('ZohShia_HH.bbmodel')
release.write_bytes(payload)
scene = bb.BBScene(out)

# Compare endpoints in the saved file, including parked bones and world corners.
def endpoint(name,end):
    tracks = scene.clips[name]
    time = next(a['length'] for a in clips if a['name']==name) if end else 0.
    data = [bb.eval_channel(track[k],time,zero) for _,track in sorted(tracks.items()) for k in sorted(track)]
    return np.array(data),scene.collect_quads(name,time)[1]
joins = {}
for a,b in [(idle,idle),(idle,draw),(draw,hold),(draw,play),(draw,encore),(hold,hold),
            (hold,play),(play,hold),(play,encore),(hold,encore),(encore,hold),(encore,play),(encore,encore),(play,play)]:
    lhs,rhs = endpoint(a,True),endpoint(b,False)
    joins[a+' -> '+b] = dict(transform_delta=float(np.max(abs(lhs[0]-rhs[0]))),
                             vertex_delta_BB=float(np.max(abs(lhs[1]-rhs[1]))))
same = sum(all(scene.elements[e['uuid']][k]==e[k] for k in ('from','to','origin','rotation')) for e in master['elements'])
animated = scene.textures[1]['arr'].reshape(8,F,F,4)
leaks = 0
for key,tile in tiles.items():
    if tile.material!=G:
        x,y,x1,y1 = uvs[key]
        leaks += int(np.count_nonzero(animated[:,y:y1,x:x1,:3].any(3)))
bad = [tex.pixel_defects(frame[:,:,:3],'emissive') for frame in animated]
metrics.update(release='4.5',cubes=len(scene.elements),meshes=sum(e['type']=='mesh' for e in elements),
               byte_identical=release.read_bytes()==out.read_bytes(),
               neck_x_BB=[old_pin[0],pin[0]],neck_growth_pct=round(100*(pin[0]/old_pin[0]-1),4),
               max_join_error_BB=max(v['vertex_delta_BB'] for v in joins.values()),
               clips={a['name']:round(24*a['length']) for a in clips},w1_cubes_unchanged=same,groups=len(groups),pixels_per_BB=4,
               bleed_px=2,animated_frames=8,animated_fps=10,animation_fps=24,joins=joins,
               non_glowing_emission_leaks=leaks,strip_checkers=sum(c for c,o in bad),
               strip_orphans=sum(o for c,o in bad),strip_lit_pixels=[int(a[:,:,:3].any(2).sum()) for a in animated])
# Evaluate all 389 saved frame samples, including both ends of each clip.
grip_max = {}
samples = 0
for name,last in metrics['clips'].items():
    keys = scene.clips[name]['Grip_fold']['rotation']
    assert len(keys)==last+1 and all(k['time']==i/24 for i,k in enumerate(keys))
    grip_max[name] = max(abs(v) for i in range(last+1) for v in bb.eval_channel(keys,i/24,zero))
    samples += last+1
defects = ('uv_overlaps','atlas_checkers','atlas_orphans','dark_frames','white_rims',
           'checkers','orphans','non_glowing_emission_leaks','strip_checkers','strip_orphans')
metrics.update(grip_fold_max_abs_rotation_deg=max(grip_max.values()),
               grip_fold_by_clip_deg=grip_max,grip_frames_checked=samples,
               pbr_defects=sum(metrics[k] for k in defects))
assert metrics['byte_identical'] and metrics['cubes']==425 and metrics['meshes']==0
assert metrics['grip_fold_max_abs_rotation_deg']==0.0
assert metrics['max_join_error_BB']==0.0 and all(v['transform_delta']==0 for v in joins.values())
assert metrics['pbr_defects']==0 and metrics['min_uv_det']>0
assert np.array_equal(animated,strip) and np.array_equal(Image.open(textures/'mer.png'),maps['mer'])
(preview/'deai_metrics.json').write_text(json.dumps(metrics,indent=2))
print(same,'W1 solids retained,',len(scene.elements),'including helpers',flush=True)

# Studio proofs read the embedded pose and flipbook data. Break a masked
# light face into visible scanline runs for the opaque software rasterizer.
def visible_face(p,uv,k,frame):
    x,y = map(int,uv[0])
    r,b = map(int,uv[2])
    if k==0 or frame[y:b,x:r,3].all():
        yield p,uv,k
        return
    dx,dy = (p[3]-p[0])/(r-x),(p[1]-p[0])/(b-y)
    for v,row in enumerate(frame[y:b,x:r,3]):
        bounds = np.flatnonzero(np.diff(np.pad(row>0,1)))
        for a,c in bounds.reshape(-1,2):
            q = p[0]+dx*a+dy*v
            span = (c-a)*dx
            yield np.array([q,q+dy,q+span+dy,q+span]),[(x+a,y+v),(x+a,y+v+1),(x+c,y+v+1),(x+c,y+v)],k

def contact(mask,hits,scale):
    y,x = np.nonzero(mask)
    z = np.full(mask.shape,-1000,dtype='f')
    z[mask] = hits[:,2]
    dark = np.zeros(len(x),dtype='f')
    for j in range(15):
        r = (.17,.47,1.14)[j%3]
        u,v = round(scale*r*cos(2.4*j)),round(scale*r*sin(2.4*j))
        dz = z[(y+v)%len(z),(x+u)%z.shape[1]]-hits[:,2]
        above = hits[:,11]*(u/scale)-hits[:,12]*(v/scale)+dz*hits[:,13]
        dark += (above/np.sqrt(r*r+dz*dz)-.09).clip(0,1)*(1-abs(dz)*.19).clip(0,1)
    z.fill(0)
    z[mask] = dark*14
    return np.asarray(Image.fromarray(z.astype('B')).filter(ImageFilter.GaussianBlur(1.65)))[mask,None]/255

def backdrop(w,h):
    v,u = np.mgrid[0:1:300j,0:1:440j]
    shade = ((u-.50)/.585)**2+((v-.49)/.565)**2
    pool = np.exp(-1.54*shade)
    fill = np.exp(-6.6*((u-.80)**2+(v-.81)**2))
    sky = [13,16,29]+pool[...,None]*[56,65,87]+fill[...,None]*[28,29,37]
    return np.array(Image.fromarray(sky.astype('B')).resize((w,h),Image.Resampling.BICUBIC))

def shot(w,h,angles=(0,0,0),clip=hold,f=0,crop=None,channels=False,margin=1.095,phase=None):
    quads,_ = scene.collect_quads(clip,f/24)
    rot = bb.matrix_zyx(*angles)
    frame = animated[int(f*10/24)%8 if phase is None else phase]
    qs = [q for p,uv,k in quads for q in visible_face(p@rot.T,uv,k,frame)]
    view = pbr.camera([0,0,1],qs,w,h,margin)
    if crop:
        cx,cy,span = crop
        k = w/span
        view = np.diag([k,-k,1]),np.array([w/2-k*cx,h/2+k*cy,0])
        qs = [q for q in qs if (abs(q[0][:,:2].mean(0)-[cx,cy]) <
              np.array([w,h])/(2*k)+np.ptp(q[0][:,:2],axis=0)/2).all()]
    mask,hits = pbr.raster(qs,view,w,h)
    x,y = hits[:,3:5].astype(int).T
    local = dict(atlas)
    local['emissive'] = np.zeros_like(atlas['emissive'])
    local['emissive'][:F,:F] = frame[:,:,:3]
    if channels:
        return mask,x,y,local
    rgb,light = pbr.shade(qs,hits,view[0][:,2],local,np.array([0,0,-1e5]))
    # Cool softbox along the glass edge, warm fill on the front planes.
    rough = local['roughness'][y,x].astype(float)/255
    normal = hits[:,11:]
    rim = (normal@[.76,.57,-.31]).clip(0,1)
    sheen = ((1-rough)**2*rim**2)[:,None]
    rgb += sheen*[.10,.14,.26]
    fill = (normal@[-.22,.28,.935]).clip(0,1)
    base = local['albedo'][y,x,:3]/255.
    rgb += (.155*fill[:,None])*base**2.2*[1.0,.943,.84]
    rgb *= (1.03-1.27*contact(mask,hits,view[0][0,0])).clip(.38,1.03)*[1.10,1.07,1.01]
    lit = light.any(1)
    rgb[lit] = light[lit]*1.65
    shoulder = (rgb-.72).clip(0)
    rgb = np.minimum(.72,rgb)+.28*shoulder/(shoulder+.28)
    back = backdrop(w,h)
    back[mask] = (255*np.where(rgb<=.00313,12.92*rgb,1.055*rgb**(1/2.4)-.055)).clip(0,255)
    result = Image.fromarray(back)
    if lit.any():
        glow = np.zeros_like(back)
        glow[mask] = (light*185).astype('B')
        for radius,gain in [(.005,.54),(.019,.35)]:
            halo = Image.fromarray(glow).filter(ImageFilter.GaussianBlur(h*radius))
            result = ImageChops.add(result,Image.blend(Image.new('RGB',(w,h)),halo,gain))
    return result

ink,paper,blue,gold = '#0e1221','#faf6e9','#bfcae8','#d0ba93'
fonts = dict(roman='Supplemental/Baskerville.ttc',cn='Supplemental/Songti.ttc',
             label='Supplemental/DIN Alternate Bold.ttf',mono='Menlo.ttc')
def type_at(im,x,y,copy,size,color=paper,font='label',anchor='lt'):
    face = ImageFont.truetype('/System/Library/Fonts/'+fonts[font],size)
    ImageDraw.Draw(im).text((x,y),copy,fill=color,font=face,anchor=anchor)

def plate(w,h,section):
    im = Image.new('RGB',(w,h),ink)
    type_at(im,52,36,'Blazing Gariel',83,paper,'roman')
    type_at(im,596,60,'炽光笛加百列',37,blue,'cn')
    type_at(im,w-55,65,'08    /    ZOH SHIA     ·     '+section,28,gold,'mono','rt')
    return im

def panel(im,img,x,y,caption,tag):
    im.paste(img,(x,y))
    type_at(im,x+4,y+img.height+16,caption,33)
    type_at(im,x+img.width-4,y+img.height+20,tag,24,blue,'mono','rt')

def hero_poster():
    # The drawn hold has a live crystal, with the five motes parked inside.
    shot(2688,3840,(-13,18,-62),hold,0,margin=1.085,phase=3).save(preview/'pbr_hero.png')

def showcase():
    im = plate(3220,3210,'V4.5   /   FORM AND DETAIL')
    for x,angle,title,tag in [(50,(0,0,0),'Harp and soundboard','01   /   FRONT   +Z'),
                              (1620,(0,180,0),'Ruptured shell','02   /   REAR   −Z')]:
        panel(im,shot(1548,635,angle,hold,0,phase=3),x,156,title,tag)
    panel(im,shot(3118,360,(90,0,0),hold,0),50,878,'String saddles and rigid shaft','03   /   EDGE   +Y')
    panel(im,shot(1040,1798,(0,180,0),idle,0,margin=1.075),50,1326,
          'Rigid back carry','04   /   DORMANT REAR')
    panel(im,shot(2054,544,(-8,169,3),hold,0,(1,0,50),phase=5),1114,1326,
          'Obsidian through bone','05   /   REAR EYE')
    panel(im,shot(2054,544,(3,-7,0),hold,0,(-3.25,.8,36),phase=3),1114,1953,
          'Carved vanes and filigree','06   /   FRONT EYE')
    panel(im,shot(2054,544,(-5,10,0),hold,0,(22,4.4,47)),1114,2580,
          'Five pointed arches','07   /   TUNING WINDOW')
    im.save(preview/'showcase_sheet.png')

def motion():
    im = plate(3220,4300,'V4.5   /   MOTION   ·   24 FPS')
    y = 154
    for clip,frames,title,h in [
            (idle,[0,12,36],'01    Rigid Sheathed Carry',950),
            (draw,[8,22,39],'02    Unsheathe Draw',810),
            (hold,[0,24,72],'03    Drawn Idle',514),
            (play,[14,40,76],'04    Perform Recital',722),
            (encore,[21,42,62],'05    Encore Resonance',722)]:
        for col,f in enumerate(frames):
            if clip==idle:
                angle = [(0,180,0),(-8,144,0),(-7,12,0)][col]
                img = shot(1024,h,angle,clip,f)
            elif clip==hold:
                img = shot(1024,h,[(0,0,0),(-7,-5,0),(4,175,0)][col],clip,f,
                           [None,(-.8,0,16.2),(1,.2,28)][col])
            else:
                img = shot(1024,h,(-7,10,0),clip,f,margin=1.12)
            panel(im,img,50+1048*col,y,title,f'F {f:02}   /   {clip}')
        y += h+82
    im.save(preview/'morph_strip.png')

def channels():
    im = plate(3220,3146,'V4.5   /   PBR   ·   4 PX PER BB')
    mask,x,y,local = shot(1548,631,(-9,13,0),hold,0,channels=True,phase=0)
    for j,(name,title,desc) in enumerate([
        ('albedo','Albedo','sRGB'),('normal','Tangent normal','+Y   /   XY × 4'),
        ('height','Height','128 CENTRE   /   × 12'),('roughness','Roughness','LINEAR'),
        ('metallic','Metallic','LINEAR'),('emissive','Emission','FRAME 01   /   sRGB')]):
        v = local[name][y,x].reshape(len(x),-1)[:,:3].astype(float)
        if name=='height':
            v = 128+12*(v-128)
        if name=='normal':
            v[:,:2] = 128+4*(v[:,:2]-128)
        rgb = np.full((*mask.shape,3),[25,30,44],'B')
        rgb[mask] = v.clip(0,255)
        panel(im,Image.fromarray(rgb),50+j%2*1570,154+j//2*712,title,desc)
    type_at(im,54,2300,'Wylk radiance',41)
    type_at(im,3164,2307,'RECESSED EYE    /    8 FRAMES    ·    10 FPS',26,gold,'mono','rt')
    for i in range(8):
        mask,x,y,local = shot(762,358,(0,0,0),draw,48,(-.35,0,11.7),True,phase=i)
        rgb = np.full((*mask.shape,3),[9,11,19],'B')
        rgb[mask] = local['emissive'][y,x]
        ix,iy = 50+(i%4)*785,2370+(i//4)*376
        im.paste(Image.fromarray(rgb),(ix,iy))
        type_at(im,ix+23,iy+24,f'{i+1:02}',24,blue,'mono')
    im.save(preview/'pbr_channels_sheet.png')

# Run plates after the native model has been written and read back.
plates = (showcase,motion) if animation_only else (hero_poster,showcase,motion,channels)
for render in plates:
    render()
    print('Rendered',render.__name__,flush=True)
