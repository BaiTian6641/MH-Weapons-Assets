#!/usr/bin/env python3
"""Impact 702 • Blockbench Free. Run with --w1 for the flat silhouette study."""
import base64
from dataclasses import dataclass
import io
import json
import math
from pathlib import Path
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
SRC, INP, MODEL, TEX, PRE = [ROOT / p for p in ('Source','_inputs','Model','Textures','Preview')]
sys.path[:0] = [str(SRC), str(INP)]
import build_wyvern_ignition_v2 as v2   # runtime fallback, original hardware and blueprints
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import deai_mc_tex as pen
import preview_bbmodel_fast as fast
import preview_pbr as studio

uid = v2.old.uid
W1 = MODEL / 'Wyvern_Ignition_W1.bbmodel'
FINAL = MODEL / 'Wyvern_Ignition.bbmodel'
ALIAS = MODEL / 'Wyvern_Ignition_V2.bbmodel'
CLIPS = [('idle_cold',48,'loop'), ('charge_lvl1_vents_open',24,'hold'),
         ('charge_lvl2_furnace_heat',32,'hold'), ('tcs_level3_afterburner',28,'hold'),
         ('cooldown_close',36,'hold')]
FPS, FRAMES = 24, 8
PLUS = 3.75
BAY = 31.75 + PLUS
SIDES = (1,-1)
Z = (0,0,0)
BROAD = ('east','west')
MAIN, MID = 'thruster_main','thruster_mid'
HULL, BLADE = 'housing_assembly','blade_assembly'
COLORS = dict(razor='bfd6e5', gunmetal='59677a', oxide='78404a', blueing='667688',
              soot='1b212e', enamel='316488', brass='bb814d', tanned_leather='6d3936',
              rim='a0b5c1', temper='424867', coal='bd2a13', fire='ff5116', sun='ffcb53',
              white='fffae2', orange='ff871a', crimson='e62113')
HOT = {'coal','fire','sun','white','orange','crimson'}


def vec(a):
    return np.round(a,7).tolist()


def euler(r):
    return np.degrees([math.atan2(r[2,1],r[2,2]), math.asin(np.clip(-r[2,0],-1,1)),
                       math.atan2(r[1,0],r[0,0])])


@dataclass
class Insert:
    """Store effect stock inside the metal in Edit. The first active key seats it at the port."""
    kind: str
    socket: tuple
    store: tuple
    ratio: float
    fold: float


class Sword:
    def __init__(self):
        self.doc = dict(meta=dict(format_version="5.0",model_format="free",box_uv=False),
                        name='Wyvern Ignition "Impact" / 702 • V3',model_identifier='wyvern_ignition',
                        visible_box=[3,4,1], groups=[],elements=[],outliner=[],animations=[])
        self.nodes = {None:self.doc['outliner']}
        self.mat, self.size, self.fx = {}, {}, {}
        self.bone('root',Z,None)

    def bone(self, name, pivot, parent='root'):
        self.doc['groups'].append(dict(name=name,uuid=uid(name),origin=vec(pivot),rotation=list(Z),
                                       export=True,visibility=True,locked=False,isOpen=not parent))
        self.nodes[parent].append(dict(uuid=uid(name),children=[]))
        self.nodes[name] = self.nodes[parent][-1]['children']
        return name

    def insert(self, parent, name, kind, socket, store, ratio=1, fold=0):
        self.fx[name] = Insert(kind,socket,store,ratio,fold)
        return self.bone(name,store,parent)

    def block(self, bone, name, mat, center, size, rotation=Z):
        center, size = np.asarray(center,float), np.asarray(size,float)
        self.size[name] = size
        self.mat[name] = mat
        if bone in self.fx:
            f = self.fx[bone]
            fold = fast.matrix_zyx(f.fold,0,0)
            center = f.store + f.ratio * (fold @ (center-f.socket))
            size = size*f.ratio
            if f.fold:
                rotation = euler(fold @ fast.matrix_zyx(*rotation))
        assert min(size) >= .28-1e-7, (name,size)
        self.doc['elements'].append(dict(name=name,type="cube",uuid=uid(name),origin=vec(center),
             **{'from':vec(center-size/2),'to':vec(center+size/2)},rotation=vec(rotation),
             box_uv=False,autouv=0,rescale=False,shade=False,visibility=True,export=True,faces={}))
        self.nodes[bone].append(uid(name))

    def run(self, bone, name, mat, a, b, width, depth, roll=0):
        """Beam along local +Z with optional axial twist."""
        axis = np.subtract(b,a)
        length = np.linalg.norm(axis)
        x,y,z = axis/length
        ang = (-math.degrees(math.asin(y)),math.degrees(math.atan2(x,z)),0)
        if roll:
            ang = euler(fast.matrix_zyx(*ang) @ fast.matrix_zyx(0,0,roll))
        self.block(bone,name,mat,np.add(a,b)*.5,(width,depth,length),ang)


def hardware(m):
    # V2 kept V1's exact hard parts. Read that immutable source so the V2 alias
    # may be overwritten safely. X is thickness, +Y tip, +Z exhaust.
    src = json.loads(v2.V1.read_text())
    names = {g['uuid']:g['name'] for g in src['groups']}
    owner = {}
    def walk(nodes, parent=None):
        for n in nodes:
            if isinstance(n,str):
                owner[n] = parent
            else:
                walk(n['children'],names[n['uuid']])
    walk(src['outliner'])
    for g,p in [('grip_assembly',Z), (HULL,(0,6.5,0)), (BLADE,(0,10,0)),
                (MAIN,(0,BAY,2)), (MID,(0,24.25,3.5))]:
        m.bone(g,p)
    m.bone('trigger_lever',(0,6.5,-1.5),'grip_assembly')
    for e in src['elements']:
        n,g = e['name'],owner[e['uuid']]
        if g not in m.nodes or g in ('root',BLADE):
            continue
        if g==MAIN and n.startswith('flap_'):
            continue
        lo,hi,p = (np.array(e[k],float) for k in ('from','to','origin'))
        c = p + fast.matrix_zyx(*e['rotation']) @ ((hi+lo)/2-p)
        d = np.maximum(.32,hi-lo)
        mat = v2.alloy(n,'south' if n.startswith('B_vent_cavity') else 'east')
        if g==MAIN:
            c[1] += PLUS
        if g==MID:
            c[1] += 1
            if n.startswith(('supply_aft','twin_seat')):
                c[1] -= .5
                d[1] += 1
            if n.startswith('supply_fore'):
                c[1] += (PLUS-1)*.5
                d[1] += PLUS-1
            if n.startswith('feed_socket'):
                c[1] += PLUS-1
        if '_barrel_' in n or n.startswith('B_vent_cavity'):
            mat = 'soot'
        if n=='A_U_return':
            c[0]+=.08
            c[2]+=.035
        if n=='B_vent_cavity_45':
            c[0]+=.032
        if n.startswith('B_vent_louver'):
            c[0] = -2.33
        if n.startswith('A_U_') and 'flange' not in n:
            mat = 'brass'
        if n.startswith('fuel_') and n.endswith('_sleeve'):
            mat = 'gunmetal'
        m.block(g,n,mat,c,d,e['rotation'])
    # Cold combustion gauge and nozzle wells are opaque in Edit and idle.
    for n,y,z,dy,dz in [('gauge',12,4.46,4,.49), ('gauge_peak',12.75,4.93,2,.54)]:
        m.block(HULL,n,'soot',(0,y,z),(1.52,dy,dz))
    gauge = m.insert(HULL,'pilot_pressure','ember',(0,12,4.2),(0,12,1.8))
    m.block(gauge,'pressure_coal','coal',(0,12,4.53),(1.48,3.94,.48))
    m.block(gauge,'pressure_lens','fire',(0,12.75,5.04),(1.54,2.05,.55))


def grind(m):
    def plate(n,mat,w,y0,y1,z0,z1):
        m.block(BLADE,n,mat,(0,(y0+y1)/2,(z0+z1)/2),(w,y1-y0,z1-z0))
    # The swept grind is one continuous slope between two long lands.
    for tag,a,b,low,high in [('heel',9.9,21,-5.5,-5.5),('sweep',20.9,26.2,-5.46,-7.03),
                             ('belly',26,39.05,-7,-7)]:
        angle = math.degrees(math.atan2(high-low,b-a))
        for role,w,base,thick,mat in [('edge',.56,0,.65,'razor'),('bevel',1.22,.62,1.15,'razor'),
                ('grind',2.08,1.72,.88,'razor'),('land',2.96,2.52,1.75,'gunmetal')]:
            if tag=='belly' and role=='land':
                continue
            c = (0,(a+b)/2,(high+low)/2+base+thick/2)
            m.block(BLADE,tag+'_'+role,mat,c,(w+(.032 if tag=='sweep' else 0),math.hypot(b-a,high-low)+.09,thick),(angle,0,0))
    plate('root_land','gunmetal',2.93,10,20.98,-2.1,1.4)
    plate('spine_heel','oxide',3.03,14.5,21.02,0,3.5)
    plate('bridge','gunmetal',2.91,20.92,31,-3.03,-.43)
    plate('heel_key','gunmetal',2.95,20.65,22.5,-1.05,.96)
    plate('broad_sole','gunmetal',2.95,25.36,31,-4.48,-2.16)
    plate('spine_rail','oxide',3.06,20.94,31.2,.92,3.5)
    # The daylight under the rail terminates in two opposed, forged shoulders.
    for n,y,z,a in [('heel',22.46,.12,-35),('fore',30.65,.15,-35)]:
        m.block(BLADE,n+'_scarf','gunmetal',(0,y,z),(2.92,1.5,2.2),(a,0,0))
    plate('web_recess','soot',1.36,22,30.92,-.65,.16)
    plate('sill','gunmetal',3,30.55,39.02,-4.5,-4)
    plate('flat','gunmetal',3,30.6,39.02,-2.53,-1.36)
    plate('spine_nose','oxide',3.04,30.82,39.12,-1.45,.55)
    plate('bucket_support','oxide',3,30.7,32.42,.4,3.5)
    for i,(y0,y1) in enumerate([(30.58,31.14),(33.86,34.34),(37.3,39.02)]):
        plate(f'stop_{i}','gunmetal',3,y0,y1,-4,-2.5)
    for i,(y0,y1) in enumerate([(31.14,33.86),(34.34,37.3)]):
        plate(f'pocket_{i}','soot',2.45,y0,y1,-4,-2.5)
        for j,y in enumerate((y0,y1)):
            for k,z in enumerate((-4,-2.5)):
                m.block(BLADE,f'miter_{i}{j}{k}','gunmetal',(0,y,z),(2.94,.78,.78),(45,0,0))
    # A chisel tip with a clipped spine corner and converging silver facets.
    for i,(y0,y1,w,z0,z1) in enumerate([(38.78,39.52,2.88,-4.56,2.4),
              (39.12,40.16,2.04,-5.65,2.54),(39,40.69,1.12,-6.4,2.43),
              (39,41.27,.48,-6.98,2.13)]):
        plate(f'chisel_{i}','gunmetal' if i==0 else 'razor',w,y0,y1,z0,z1)
    m.block(BLADE,'chisel_crown','razor',(0,40.21,2.24),(.74,1.81,1.05),(-34,0,0))
    # Raised load path. Bolt heads stand a little proud of both faces.
    for s in SIDES:
        m.block(BLADE,f'reinforcement_{s}','oxide',(1.59*s,26.16,2.88),(.38,9.27,.78))
        m.block(BLADE,f'retainer_{s}','temper',(1.61*s,35,-.95),(.4,7.85,.68))
        for i,(y,z) in enumerate([(22.35,2.84),(26.4,2.84),(30,2.84),(31.8,-.95),
                                   (35,-.95),(38.28,-.95),(38.18,-3.3)]):
            m.block(BLADE,f'lock_{s}_{i}','rim',(s*(1.88 if i!=6 else 1.54),y,z),
                    (.32,.47,.47),(45,0,0))


def engine(m):
    # Side cheeks form a trapezoid even before the hydraulics open. The thin
    # blue shutters turn independently in the three deep slots on either side.
    m.block(MAIN,'soot_pan','soot',(0,BAY,2.51),(4.58,8.18,.35))
    heat = m.insert(MAIN,'combustor_bed','ember',(0,BAY,2.5),(0,BAY,2.12))
    m.block(heat,'bed_coal','coal',(0,BAY,2.63),(4.41,8.06,.34))
    for s in SIDES:
        pivot = (s*2.31,BAY,1.48)
        cheek = m.bone(f'cheek_{s}',pivot,MAIN)
        m.block(cheek,f'heel_plate_{s}','temper',(s*2.29,BAY,1.36),(.83,6.32,1.65))
        m.block(cheek,f'hinge_bar_{s}','rim',(s*2.66,BAY,1.39),(.38,5.7,.49))
        m.block(cheek,f'cheek_sill_{s}','blueing',(s*2.53,BAY,2.21),(.73,6.82,1.02))
        for j in SIDES:
            m.block(cheek,f'hydraulic_{s}_{j}','blueing',(s*2.48,BAY+j*3.51,4.24),
                    (.85,1.26,5.52),(-j*19,0,0))
            m.block(cheek,f'cheek_rib_{s}_{j}','rim',(s*2.62,BAY+j*3.95,4.55),
                    (.66,.52,5.35),(-j*20,0,0))
            m.block(cheek,f'ram_pin_{s}_{j}','brass',(s*2.96,BAY+j*2.78,1.73),
                    (.39,.64,.64),(45,0,0))
            m.block(cheek,f'vent_stile_{s}_{j}','blueing',(s*2.62,BAY+j*.91,4.23),
                    (.63,.62,3.84),(-j*3.8,0,0))
            m.block(cheek,f'lintel_{s}_{j}','blueing',(s*2.53,BAY+j*2.09,6.12),
                    (.86,4.51,.83),(j*7,0,0))
            m.block(cheek,f'lug_{s}_{j}','rim',(s*2.62,BAY+j*1.03,6.57),(.8,.99,.54))
        for j in (-1,0,1):
            y = BAY+j*1.81
            vane = m.bone(f'louver_{s}_{j}',(s*2.36,y-.59,4.2),cheek)
            m.block(vane,f'shutter_{s}_{j}','temper',(s*2.36,y,4.18),
                    (.39,1.37 if j else 1.46,3.44),(-j*5,0,0))
        # Continuous soot backing, a red-hot refractory layer and a hotter lip.
        m.block(cheek,f'liner_{s}','soot',(s*1.94,BAY,4.03),(.32,6.38,3.84))
        socket = (s*1.94,BAY,4)
        f = m.insert(cheek,f'wall_{s}','ember',socket,(s*.52,BAY,.26))
        m.block(f,f'kiln_{s}','coal',(s*1.94,BAY,4.03),(.42,6.28,3.81))
        f = m.insert(cheek,f'wall_hot_{s}','heat',socket,(s*.48,BAY,.18))
        m.block(f,f'refractory_{s}','fire',(s*1.94,BAY,4.09),(.5,6.16,3.34))
        # The slag crust breaks the rim of the glow into two short crescents.
        for j,(y,z,w) in enumerate([(-1.5,4.48,1.75),(.94,4.78,2.14)]):
            m.block(f,f'fireline_{s}_{j}','fire',(s*1.94,BAY+y,z),(.55,w,.43),((1-2*j)*7,0,0))

        # Hinges span the end of the pan. A perforated flap swings out beyond
        # the rim. Only its inward-facing liner heats.
        y = BAY+s*3.86
        flap = m.bone(f'flap_{s}',(0,y,3.46),MAIN)
        m.block(MAIN,f'bulkhead_{s}','temper',(0,y,2.86),(4.69,.81,1.52))
        m.block(flap,f'trunnion_{s}','blueing',(0,y,3.56),(5.05,1.08,.98))
        m.block(flap,f'carbon_{s}','soot',(0,y,4.38),(4.74,.6,1.34))
        for j,x in enumerate([-2.1,-.71,.71,2.1]):
            m.block(flap,f'flap_fin_{s}_{j}','blueing',(x,y,5.67),(.57,.64,2.12))
        m.block(flap,f'flap_rail_{s}','rim',(0,y,5.77),(4.63,.62,.35))
        m.block(flap,f'flap_cap_{s}','blueing',(0,y+s*.16,6.83),(4.89,.99,.54),(-s*15,0,0))
        f = m.insert(flap,f'flap_hot_{s}','heat',(0,y,4.4),(0,BAY+s*2.15,2.23+s*.34),1,90)
        m.block(f,f'flap_lining_{s}','fire',(0,y-s*.34,4.48),(4.37,.33,1.4))
    for s in SIDES:
        for i,(a,b) in enumerate([((s*.86,26.02,4.15),(s*1.04,27.38,4.87)),
                                  ((s*1.04,27.38,4.87),(s*1.16,28.59,4.84)),
                                  ((s*1.16,28.59,4.84),(s*1.22,29.65,3.7))]):
            m.run(MID,f'feed_bend_{s}_{i}','brass',a,b,.36,.36)
    # Four burners in the main pan, two staggered independent pilots aft.
    for i,(x,y,z,w) in enumerate([(0,BAY,5,1.51),(0,BAY-2.5,4.25,.86),
            (1.125,BAY+2.5,4.25,.86),(-1.125,BAY+2.5,4.25,.86),
            (0,22.5,4.75,.86),(0,25.5,4.75,.86)]):
        assembly = MAIN if i<4 else MID
        m.block(assembly,f'bore_{i}','soot',(x,y,z-.21),(w,w,.44))
        f = m.insert(assembly,f'nozzle_{i}','pulse',(x,y,z-.14),(x*.5,y,1.86))
        m.block(f,f'incandescent_{i}','sun',(x,y,z-.05),(w*.96,w*.96,.38))
        if i==0:
            m.block(f,'turbine_pupil','white',(0,y,z+.08),(.82,.82,.38),(0,0,45))


def exhaust(m):
    # Nested bright compression cells with four oblique, swept paths around
    # their perimeter. No independent particles or stacked square end caps.
    jet = m.insert(MAIN,'plume_main','plume',(0,BAY,5.06),(0,BAY+2.55,-1.39),.37,90)
    def stroke(tag, mat, a, b, w, d, roll=0):
        m.run(jet,tag,mat,np.add(a,(0,BAY,5)),np.add(b,(0,BAY,5)),w,d,roll)
    stroke('arc_root','white',(0,0,-.23),(.05,.13,4.9),1.56,1.68,13)
    stroke('core_white','white',(.05,-.12,2),(-.26,.42,8.65),2.72,3.58,-17)
    stroke('core_slash','white',(.94,-.65,2.76),(.45,.63,10.8),1.83,2.19,24)
    stroke('core_gold','sun',(-.06,.37,6.7),(.32,-.28,14.2),2.2,2.48,-19)
    stroke('core_lance','sun',(.68,-.16,8),(.03,.73,16.3),1.32,1.34,21)
    stroke('last_cell','orange',(-.42,-.03,12.7),(.23,.52,18.55),1.38,1.36,-24)
    stroke('excision','crimson',(.18,.48,16.4),(-.4,-.63,20.95),.84,.83,26)
    for i,(x,y,end) in enumerate([(0,-2.5,9.2),(1.125,2.5,8.6),(-1.125,2.5,7.4)]):
        f=m.insert(MAIN,f'plume_port_{i}','port',(x,BAY+y,4.25),(0,BAY,-1.54),.56,90)
        m.run(f,f'feed_{i}','white',(x,BAY+y,4.01),(x,BAY+y,7.88),.86,.89)
        m.run(f,f'flame_{i}','sun',(x,BAY+y,6.8),(x*.4,BAY+.48*y,5+end),1.43,1.81,22)
    # Opposed shock fronts. Their ridges advance around the core with height.
    for i in range(4):
        def at(z,r,deg):
            a = math.radians(90*i+deg)
            return (r*.75*math.cos(a),r*math.sin(a)+.22,z)
        lead = [.3,-.75,.58,-.31][i]
        a,b,c = at(2.3,1.45,-49),at(5.6+lead,3.05,0),at(10+lead,1.25,42)
        d,e = at(12.7+lead,2.15,74),at(16.8+lead,.62,118)
        stroke(f'fan_{i}','orange',a,b,1.46,1.68,15*i)
        stroke(f'shock_I_{i}','orange' if i==0 else 'crimson',b,c,1.13,1.35,19*i)
        stroke(f'shock_II_{i}','orange',c,d,1.04,1.15,-12*i)
        stroke(f'shock_tail_{i}','crimson',d,e,.8,.82,17*i)
        stroke(f'shear_{i}','crimson',at(4.0,2.32,-22),
               at([7.46,8.4,7.81,7.68][i],3.35,29),.79,.90,31)
        stroke(f'vortex_{i}','orange',at(6.8,3.19,25),at(10.3+lead,1.31,60),.82,.82,41)
    # Swept tails of the second compression cell. Both are rooted in the core.
    stroke('last_whorl_a','orange',(-.07,-.67,13.9),(.23,1.21,18.27),.94,1.12,-24)
    stroke('last_whorl_b','crimson',(.01,1.14,17.39),(-.44,.18,19.34),.8,.81,9)
    for j,(y,h) in enumerate(((22.5,7.5),(25.5,9.25))):
        f = m.insert(MID,f'plume_mid_{j}','pilot',(0,y,4.75),(0,y,1.73),.56,90)
        direction=1 if j else -1
        for i,(mat,a,b,w) in enumerate([
            ('white',(0,y,4.53),(0,y+.17,7.71),.92),
            ('sun',(0,y-.1,6.35),(.22,y+.44*direction,5+h*.64),1.21),
            ('orange',(0,y+.23,7.3),(.12,y-.38*direction,5+h*.86),.79),
            ('crimson',(.07,y-.22,5+h*.61),(.05,y+.52*direction,5+h),.55),
            ('crimson',(-.33,y+.34,6.22),(.24,y+.98*direction,5+h*.62),.56),
            ('orange',(.14,y-.29,5.4),(.32,y-.84*direction,5+h*.5),.59),
            ('sun',(.41,y+.14,6.03),(.53,y+.09,5+h*.72),.54)]):
            m.run(f,f'bleed_{j}_{i}',mat,a,b,w,w,12+11*i)


def sculpt():
    m = Sword()
    hardware(m)
    grind(m)
    engine(m)
    exhaust(m)
    print(len(m.mat),'cubes',len(m.doc['groups']),'bones')
    return m


def pose(m, doors, burn, heat, thrust, pulse=0, kick=0, twist=0, surge=0, stagger=0):
    out = {('root','position'):(0,0,-kick),('root','rotation'):(-.28*kick,0,0),
           ('trigger_lever','rotation'):(-13*min(1,doors*2),0,0)}
    for s in SIDES:
        out[f'cheek_{s}','rotation'] = (0,s*(10*doors+7*heat),0)
        out[f'flap_{s}','rotation'] = (-s*(34*doors+18*heat),0,0)
        for j in (-1,0,1):
            amount = max(0,min(1,doors+j*stagger))
            out[f'louver_{s}_{j}','rotation'] = (0,0,-s*(65*amount+11*heat))
    for name,f in m.fx.items():
        power = {'ember':burn,'heat':heat,'pulse':min(1,burn*.56+heat*.44),
                 'plume':thrust,'port':thrust,'pilot':thrust}[f.kind]
        out[name,'position'] = np.subtract(f.socket,f.store)
        scale = np.repeat(float(power),3)
        rotation = [-f.fold,0,0]
        if name.startswith('wall_'):
            # Uncover the hot lining from its foot. Let it emerge through
            # the cold steel early instead of popping through as a rectangle.
            scale[0]=ease(power,0,.14)
            scale[1]=ease(power,0,.34)
            out[name,'position'][2]-=1.54*(1-power)
        if f.kind=='pulse':
            scale[2] *= 1+pulse*.44
        if f.kind in ('plume','port','pilot'):
            # In stored coordinates the long axis is -Y.
            scale[1] *= 1+surge*(1 if f.kind=='plume' else .65)
            scale[[0,2]] *= 1-.22*surge
            if f.kind=='plume':
                rotation[2] = twist
        if f.kind=='heat':
            scale[2] *= 1+.035*pulse
        out[name,'rotation'] = rotation
        out[name,'scale'] = scale/f.ratio
    return out


def clip(name, poses, loop='hold'):
    n = len(poses)-1
    animators = {}
    for group,ch in poses[0]:
        track = animators.setdefault(uid(group),dict(name=group,type='bone',keyframes=[]))
        data = np.round([p[group,ch] for p in poses],7)
        for i,v in enumerate(data):
            if 0<i<n and np.max(abs(data[i-1]+data[i+1]-2*v)) < 1e-8:
                continue
            point = {k:str(value) if value else '0' for k,value in zip('xyz',v)}
            track['keyframes'].append(dict(uuid=uid(f'{name}/{group}/{ch}/{i}'),channel=ch,
                time=i/FPS,interpolation='linear',data_points=[point],color=-1))
    return dict(name=name,uuid=uid(name),length=n/FPS,loop=loop,snapping=FPS,
                override=False,selected=False,animators=animators)


def encode_png(blob):
    return 'data:image/png;base64,'+base64.b64encode(blob).decode()


def serialize(doc):
    return (json.dumps(doc,separators=(',',':'),allow_nan=False)+'\n').encode()


def w1(m):
    d = m.doc
    d['name'] = 'Impact 702 / W1'
    img = Image.new('RGB',(64,64))
    for i,(name,color) in enumerate(COLORS.items()):
        x,y = i%4*16,i//4*16
        img.paste('#'+color,(x,y,x+16,y+16))
    for e in d['elements']:
        i = list(COLORS).index(m.mat[e['name']])
        x,y = i%4*16,i//4*16
        e['faces'] = {s:dict(uv=[x+2,y+2,x+14,y+14],texture=0) for s in fast.FACES}
    b = io.BytesIO()
    img.save(b,format='PNG')
    d['resolution'] = dict(width=64,height=64)
    d['textures'] = [dict(uuid=uid('clay'),name='clay.png',id='0',internal=True,visible=True,
                          width=64,height=64,uv_width=64,uv_height=64,source=encode_png(b.getvalue()))]
    for name,state in zip(['Cold','Vents','Hot','TCS'],[(0,0,0,0),(1,1,0,0),(1,1,1,0),(1,1,1,1)]):
        d['animations'].append(clip(name,[pose(m,*state)]*2))
    W1.write_bytes(serialize(d))
    scene = fast.BBScene(W1)
    paper = Image.new('RGB',(2220,1840),v2.PAPER)
    for i,(state,eye,title) in enumerate([
            ('Cold',(1,0,0),'A    CLOSED'), ('Hot',(-1,-.13,.4),'B    FURNACE'),
            ('Vents',(0,.0001,1),'+Z    VENTS'),('Cold',(0,0,-1),'-Z    EDGE'),
            ('Hot',(1,.42,.6),'A    LINERS'),('TCS',(1,.23,.25),'TCS    EXHAUST'),
            ('Cold',(-1,0,0),'B    CLOSED'),('TCS',(-1,-.46,.68),'B    IGNITION')]):
        q,_=scene.collect_quads(state,0)
        view=studio.camera(eye,q,425,1080,1.075)
        mask,hits=studio.raster(q,view,425,1080)
        x,y=hits[:,3:5].astype(int).T
        rgb=np.full((1080,425,3),[37,44,57],np.uint8)
        normal=hits[:,-3:]
        rgb[mask]=np.clip(np.array(img)[y,x]*(.65+.41*abs(normal[:,:1])+.22*normal[:,2:3]+
                           .10*normal[:,1:2]),0,255)
        tile=Image.fromarray(rgb).transpose(Image.Transpose.ROTATE_90 if eye[0]<0 else Image.Transpose.ROTATE_270)
        a,b=20+1100*(i%2),18+455*(i//2)
        v2.label(tile,16,14,title,18,v2.GOLD,'mono')
        paper.paste(tile,(a,b))
    paper.save(PRE/'w1_silhouette_sheet.png')


# W2 • keys in frame coordinates. The exact endpoints are shared by adjacent clips.
def ease(x,lo,hi):
    t=max(0,min(1,(x-lo)/(hi-lo)))
    return t*t*(3-2*t)


def perform(m,i,f):
    n=CLIPS[i][1]
    t=f/n
    if i==0:
        p=pose(m,0,0,0,0)
        breath=math.sin(math.pi*t)**2 if f not in (0,n) else 0
        p['root','position']=(0,.068*breath,.025*breath)
        p['root','rotation']=(.37*breath,0,0)
        return p
    if i==1:
        a=ease(f,1,21)
        return pose(m,a,ease(f,5,23),0,0,stagger=.1*math.sin(math.pi*a))
    if i==2:
        h=ease(f,0,27)
        flicker=math.sin(8*math.pi*t)*math.sin(math.pi*t)
        return pose(m,1,1,h,0,pulse=flicker,kick=.036*flicker)
    if i==3:
        # A short valve delay, hard ignition, expansion and settling at full thrust.
        sustain=ease(f,1,6)
        burst=ease(f,2,6)*(1-ease(f,6,12))
        beat=math.sin(2*math.pi*f/5.5)*math.sin(math.pi*t)
        vibration=math.sin(2*math.pi*f/3.7)*math.sin(math.pi*t)
        return pose(m,1,1,1,sustain,pulse=.7*beat,
                    kick=.64*burst+.16*vibration,twist=10*beat+6*burst,
                    surge=.17*burst+.077*beat)
    return pose(m,1-ease(f,16,35),1-ease(f,13,29),1-ease(f,6,20),1-ease(f,0,8))


def animate(m):
    for i,(name,n,loop) in enumerate(CLIPS):
        m.doc['animations'].append(clip(name,[perform(m,i,f) for f in range(n+1)],loop))


# Materials. Cold, heat-tinted steel and oxide have distinct roughness curves.
def pigments():
    v2.palette('gunmetal','1b2330 283446 3a485c 4f6072 697e8f 91a6b4 ccd5dd 534855 755255',
               (79,129),(202,232),(2,3))
    v2.palette('razor','2d3649 465970 697e94 8fa1b4 b1c4d1 d4e3e7 f7fcf9 927675',
               (52,89),(223,243),(3,))
    v2.palette('oxide','281f2e 402936 5d333d 81484a 9c6256 be8468 d5aa8b 5b4149',
               (97,142),(180,211),(2,))
    v2.palette('blueing','121a2b 232c45 324059 4b6278 70899d 99afbb cde2e3 59465e 77545a',
               (73,116),(195,229),(2,3))
    v2.palette('temper','15192b 222543 313754 454968 5c6983 8493a3 b3c4cd 5a394c 8a5c55',
               (100,156),(181,215),(2,3))
    v2.palette('rim','252638 3a4259 53647b 748799 98aeb8 c4d5d8 e2efee 756174',
               (68,101),(209,237),(3,))
    v2.palette('soot','151528 1a1c2c 242635 303542 404859 565e6f 6d7583',
               (158,207),(90,146),limit=45)

    v2.palette('enamel','102539 16364f 1e4c69 2d6484 4082a1 79adbd b1cbd2 e7d6bd af9b97 d1bfb0 544353',
               (94,153),(64,129),(6,5,6,2),limit=81)
    v2.palette('brass','351f27 532e2a 7a4735 a36b43 cd9357 eabd77 ffe5ad 864f41',
               (69,112),(198,232),(2,))
    v2.palette('tanned_leather','311e26 442330 5d2f33 733b37 884939 99563d ad7051',
               (209,236),(0,0),limit=40)
    for name,ramp in {
        'coal':'510f18 791619 961819 b62516 d33315 eb4a14 fd6216',
        'fire':'ab1020 c71718 d82511 ec3514 f6540d fe7212 ff9715',
        'sun':'e34709 f47d12 fba421 fcbe33 fddf5a fee97a fff5ac',
        'white':'f49e22 f9c843 fbda67 fce79c fdf3bf fef8db fffef6',
        'orange':'cd1014 dc2210 ed3a0b f76409 fc8710 feae24 ffe369',
        'crimson':'960d26 b71023 d7141a ea2415 f5430d fc660e ff9718'
    }.items():
        pen.RECIPES[name] = pen.Recipe(ramp,(119,151),(0,0),100)
        pen.EMISSIVES.add(name)


def receiver(side):
    """Draw once per broadside. Plate edges don't restart the paint or stencil."""
    y,x=np.indices((56,104))
    a=x if side=='east' else 103-x
    c=np.full(x.shape,3)
    c[(a<10)|(y>25)|(a+y>90)]=2
    c[(a<5)|(y>43)|(a+y>101)]=1
    c[(a<10)&(y>14)&(y<42)]=0
    c[(a>12)&(y<9)&(a+y<85)]=4
    c[(a>15)&(a<82)&(y<2)]=5
    c[(a>25)&(a<46)&(y>30)&(y<37)]=3
    c[(a>13)&(a<35)&(y==47)]=4
    c[(a>53)&(y>9)&(a+y//2<75)&(y<20)]=4
    c[(a>78)&(y<6)]=2
    if side=='east':
        # The two warm paint values and one smoked value share one cut stencil.
        # Use wide bridges so the number still reads at inventory scale.
        c[3:27,10:57]=3
        c[18:28,10:57]=2
        c[27:29,13:24]=4
        c[27:29,27:32]=4
        c[27:28,32:46]=3
        c[5:7,57:68]=5
        c[6:8,68:74]=4
        c[8:11,60:64]=4
        c[19:23,8:14]=1
        c[18:20,10:16]=2
        c[21:23,9:12]=10
        c[4:8,8:13]=2
        c[3:5,9:11]=1
        c[11:13,53:59]=2
        c[14:16,51:54]=2
        mask=np.repeat(np.repeat(v2.STENCIL,2,axis=0),2,axis=1)
        plate=c[4:24,12:56]
        plate[mask]=7
        # Eroded corners, notches and soot swept back from the return pipe.
        for i,j,w,h,ink in [(0,0,2,1,3),(0,2,4,2,9),(1,0,2,2,8),(8,4,2,2,9),
                            (6,13,2,2,8),(4,18,2,2,2),(4,15,2,3,9),
                            (16,0,2,2,3),(26,18,2,2,2),(16,17,4,1,9),
                            (16,12,2,1,3),(26,9,2,3,9),(19,18,4,2,8),
                            (32,2,2,1,3),(42,0,2,2,3),(38,0,3,2,9),
                            (41,10,3,2,9),(33,14,3,2,8),(40,18,4,2,9)]:
            patch=plate[j:j+h,i:i+w]
            patch[mask[j:j+h,i:i+w]]=ink
        c[30:44,28:40]=2
        c[32:34,18:24]=3
        c[35:37,13:18]=1
    else:
        c[6:9,34:49]=4
        c[10:11,46:52]=5
        c[16:20,42:72]=2
        c[18:19,35:54]=4
        c[26:41,79:96]=1
        c[32:35,64:71]=3
        c[22:24,63:70]=4
        c[43:45,83:91]=3
    return c.astype(np.uint8)


def steel(n,side,w,h,mat):
    y,x=np.indices((h,w))
    a,b,L,D=(x,y,w,h) if w>=h else (y,x,h,w)
    key=dict(east=3,west=3,south=4,north=2,up=4,down=2)[side]
    c=np.full((h,w),key)
    if D>=3:
        c[b==0]=min(5,key+1)
        c[b==D-1]=max(1,key-1)
    if D>=5:
        c[(a<2)&(b>0)]=max(1,key-1)
        c[(a>L*.71)&(b>=D-2)]=max(1,key-1)
        c[(a>2)&(a<L*.43)&(b==0)]=min(6,key+2)
    if mat=='soot':
        c[:]=1
        if D>2:
            c[b==0]=3
            c[(b>1)&(a<L*.6)]=0
        if n.startswith(('gauge','pocket_','web_')):
            c[:]=2
            c[b==0]=0
            c[(b==1)&(a<L*.67)]=1
            c[(b==D-1)&(a>=2)]=4
    elif mat=='razor':
        if side in BROAD:
            if n.endswith('edge'):
                c[:]=5
                c[y==h-1]=6
                c[(y==0)&(x<w*.26)]=4
                if n=='belly_edge':
                    c[:2,11:14]=3
                    c[-1:,12:14]=1
                    c[-1:,33:36]=4
                if n=='heel_edge':
                    c[-1:,28:30]=2
            elif n.endswith('bevel'):
                c[:]=4
                c[y==0]=3
                c[(y==1)&(x>w*.57)]=3
                c[(y==h-1)&(x<w*.66)]=5
                c[(y==h-2)&(x>w*.34)&(x<w*.61)]=5
            elif n.endswith('grind'):
                c[:]=3
                c[y==0]=1
                c[(y==1)&(x>w*.64)]=2
                c[(y==h-1)&(x<w*.36)]=4
            else:
                c[:]=dict(chisel_1=3,chisel_2=4,chisel_3=6,chisel_crown=4)[n]
                if w>=3:
                    c[:,0]=2 if n=='chisel_1' else 4
                    c[(x==w-1)&(y<h*.65)]=5
                if n=='chisel_3': c[y<h*.35]=5
        elif side in ('up','north'):
            c[:]=5
            c[(a<L*.26)]=4
            c[(b==0)&(a>=L*.23)]=6
    elif mat=='gunmetal' and side in BROAD:
        # Low-contrast brush trails along the tang. Only the cutting land
        # catches the white of the sky. No transverse scratch pattern.
        c[:]=3
        if n.startswith(('sill','stop','flat','miter','chisel')):
            c[:]=3
            if n=='sill':
                c[y==h-1]=4
                c[0,3:20]=2
            if n=='flat':
                c[y<2]=2
                c[2,7:24]=3
                c[2,14:20]=4
            if n.startswith('stop'):
                c[y<2]=2
        elif n.endswith('_sleeve'):
            c[:]=np.where(y==0,5,2)
            c[(x<2)|(x>=w-2)]=1
            c[(x>=2)&(x<6)&(y==1)]=4
        elif D>=4:
            c[y<2]=2
            c[(x>w*.67)&(y==2)]=2
            c[(x>2)&(y==h-2)&(x<w*.52)]=4
            if n.endswith('land'):
                c[y==h-1]=4
                c[(y==h-2)&(x>w*.46)]=3
            if n=='bridge':
                c[0:2,1:19]=1
                c[4,13:28]=4
                c[5,25:30]=4
                c[2,8:15]=2
    elif mat=='oxide':
        if side in BROAD and n.startswith(('reinforcement','spine_','bow_')):
            c[:]=3
            c[y==0]=4
            c[y==h-1]=2
            if h>5:
                c[(y>h-4)&(x<w*.41)]=2
                c[(x>w*.74)&(y<3)]=7
                c[3,4:11]=4
            if n.startswith('reinforcement'):
                c[0,3:11]=5
                c[0,21:28]=4
                c[0,-7:]=7
    elif mat in ('rim','blueing','temper'):
        if n.startswith(('hydraulic','cheek_rib','vent_stile','shutter','flap_fin','liner')):
            # Straw / plum / indigo oxidation at the hot end of the cage.
            if L>=8:
                rev = a if side in BROAD+('up','down') else L-1-a
                c[(rev<L*.42)]=2
                c[(rev<L*.29)]=7
                c[(rev<L*.17)]=3
                c[(rev<2)]=4
                if D>=2:
                    c[(b==0)&(a<L*.54)]=4
                    c[(b==0)&(a>=L*.54)]=5
                    c[(b==D-1)&(a>L*.38)]=3 if D==2 else 1
            if n.startswith('shutter'):
                c[(b>=D-2)&(a>L*.39)]=1
        if L>=6 and n.startswith(('lintel','hinge_bar','flap_cap','cheek_sill')):
            c[:]=3
            c[b==D-1]=2
            c[b==0]=5
            c[(b==0)&(a>2)&(a<L*.68)]=6
            c[(b==1)&(a>L*.74)]=7
        if n.startswith(('lock_','ram_pin_')) and side in BROAD:
            c[:]=3
            c[y==0]=5
        if '_cuff_' in n or '_miter_' in n:
            c[:]=4 if side=='south' else 2
            c[b==0]=5 if side=='south' else 7
    if side=='west': c=c[:,::-1]
    return c.copy()


def hot_strokes(n,mat,w,h,side,frame):
    """Swept, stepped incandescent fronts crossing the facets of each ribbon."""
    y,x=np.indices((h,w))
    if h>=w:
        a,b,L,D=h-1-y,x,h,w
    else:
        a,b,L,D=x,y,w,h
    shift=sum(map(ord,n))%8
    phase=2*math.pi*((frame+shift)%8)/8
    u,v=(a+.5)/L,(b+.5)/D
    if n.startswith(('kiln','refractory','flap_lining','bed_coal','pressure')):
        field=2.68+1.4*np.cos((v-.44)*4.6)+.77*np.sin(9*u+phase+v*2)
        field+=.48*np.sin(15*u+phase-v*4)
        field[(b==0)|(b==D-1)]-=1.55
        if n.startswith('refractory'):
            field+=np.sin(12*u+phase+5*v)-.5*np.cos(17*u-phase+v)
    elif n.startswith('fireline'):
        field=4.3+1.3*np.cos(5*u-2.5)+.68*np.sin(9*u+phase)
    elif n.startswith(('incandescent','turbine')):
        field=4.3+.94*math.sin(phase)-1.4*abs(v-.5)-1.2*abs(u-.5)
    else:
        field=4.35-2.15*u-1.65*abs(v-.45)+1.1*np.sin(7*u-phase+3*v)
        field+=.75*np.cos(4*v-2*u+phase)
        if mat=='white': field+=.84
        if mat=='crimson': field-=.3
    c=np.clip(np.rint(field),0,6).astype(np.uint8)
    pen.cluster(c,c)
    return c


def paint(e,side,mat,w,h,panels):
    n=e['name']
    y,x=np.indices((h,w))
    a,b,L,D=(x,y,w,h) if w>=h else (y,x,h,w)
    z=np.full((h,w),128,np.uint8)
    if mat in HOT:
        c=hot_strokes(n,mat,w,h,side,0)
    else:
        if D>=3:
            z[b==0]=131
            z[b==D-1]=126
        if D>=6:
            z[b==1]=130
        if mat=='enamel' and side in BROAD and n.startswith(('armor_','receiver')):
            left=round(8*(e['from'][1]-6.5 if side=='east' else 19.5-e['to'][1]))
            top=round(8*(3.5-e['to'][2]))
            c=panels[side][top:top+h,left:left+w].copy()
            z[:]=128
            if top==0:
                z[y==0]=132
                z[y==1]=130
        elif mat in ('brass','tanned_leather') or n=='blue_collar':
            c=v2.drybrush(e,side,w,h,mat)
            if 'shaft' in n:
                folds=[126,127,129,130,129,125,124,127,129,129,128,124,124,127,130,129,126,125]
                z[:]=np.array(folds)[a]
            if mat=='brass' and D>=3: z[b==1]=133
        else:
            c=steel(n,side,w,h,mat)
            if mat=='razor' and side in BROAD and n.endswith(('edge','bevel','grind')):
                z[:]=np.rint(125+8*y/max(1,h-1))
            if mat=='soot': z[:]=124
    c=c.astype(np.uint8)
    pen.cluster(c,c)
    tile=pen.channels(mat,c,z)
    tile.maps['mer']=v2.pack_mer(tile.maps)
    return tile


ATLAS, FILM, RESERVED, PAD = 768,320,300,2
CHANNELS = (*pen.CHANNELS,'mer')
VIEWS = ((1,0,0),(-1,0,0),(0,0,1),(0,0,-1),(0,1,.0001),(0,-1,.0001),
         (1,.35,.52),(-1,.1,.7),(1,-.33,-.25),(-1,.41,-.32))


def pack(m):
    # Both materials use disjoint UVs, even when laid over the same origin.
    # This lets the six scalar/vector exports describe *every* island at frame 0.
    panels={s:receiver(s) for s in BROAD}
    uvs,tiles={},{}
    for dynamic,span,start in [(True,FILM,0),(False,ATLAS,RESERVED)]:
        pending=[]
        for e in m.doc['elements']:
            n=e['name']
            if (m.mat[n] in HOT)!=dynamic:
                continue
            ppu=8 if n.startswith(('receiver','armor_')) else 4
            lengths=[max(2,round(x*ppu)) for x in m.size[n]]
            for side,(a,b) in v2.old.AXES.items():
                pending.append((lengths[b],lengths[a],e,side))
        x,line,y=0,0,start
        for h,w,e,side in sorted(pending,key=lambda t:(-t[0],-t[1])):
            if x+w+6>span:
                y+=line
                x=line=0
            assert y+h+6<=(RESERVED if dynamic else span)
            key=e['name'],side
            u,v=x+3,y+3
            box=uvs[key]=(u,v,u+w,v+h)
            rotation={'east':270,'west':90}.get(side,0)
            e['faces'][side]=dict(uv=list(box),texture=int(dynamic),rotation=rotation)
            tiles[key]=paint(e,side,m.mat[key[0]],w,h,panels)
            line=max(line,h+6)
            x+=w+6
    return tiles,uvs


def make_maps(tiles,uvs):
    default=dict(albedo=[27,33,45,255],normal=[128,128,255],height=128,
                 metallic=0,roughness=222,emissive=[0,0,0],mer=[0,0,222])
    out={k:np.full((ATLAS,ATLAS)+np.shape(v),v,np.uint8) for k,v in default.items()}
    flip=np.zeros((FRAMES,FILM,FILM,4),np.uint8)
    flip[...,3]=32   # BB emissive shader, RGB carries the radiance
    for key,tile in tiles.items():
        window=v2.surround(uvs[key])
        for k,pixels in tile.maps.items():
            v2.rect(out[k],window)[:]=v2.pad(pixels)
        if tile.material in HOT:
            w,h=tile.size
            for f in range(FRAMES):
                idx=hot_strokes(key[0],tile.material,w,h,key[1],f)
                rgb=pen.RECIPES[tile.material].palette[idx]
                v2.rect(flip[f],window)[...,:3]=v2.pad(rgb)
    # Companion maps repeat the same surface relief. Only emission varies.
    for k in ('normal','height','metallic','roughness'):
        base=out[k][:FILM,:FILM].copy()
        base[RESERVED:]=default[k]
        strip=np.repeat(base[None,...],FRAMES,axis=0)
        out['jet_'+k]=np.concatenate(strip)
    out['emissive_anim']=np.concatenate(flip)
    out['jet_emissive']=out['emissive_anim'][...,:3]
    out['jet_mer']=v2.pack_mer({k:out['jet_'+k] for k in ('metallic','emissive','roughness')})
    return out


def publish(m,maps):
    for k,v in maps.items():
        pen.save_channel(TEX/(k+'.png'),'emissive' if 'emissive' in k else k,v)
    d=m.doc
    d['resolution']=dict(width=ATLAS,height=ATLAS)
    d['texture_groups']=[dict(name=n,uuid=uid('v3/'+n),is_material=True,material_config={})
                          for n in ('702 • Forged steel','Ignition • 10 fps')]
    d['textures']=[]
    for i,(k,g,channel) in enumerate(v2.BINDINGS):
        size=FILM if g else ATLAS
        path=TEX/(k+'.png')
        t=dict(name=path.name,id=str(i),uuid=uid('v3/texture/'+k),path='',internal=True,
               width=size,height=size*(FRAMES if g else 1),uv_width=size,uv_height=size,
               file_format='png',visible=True,render_sides='double',
               render_mode='emissive' if i==1 else 'default',group=d['texture_groups'][g]['uuid'],
               pbr_channel=channel,source=encode_png(path.read_bytes()))
        if g:
            t.update(fps=10,frame_time=2,frame_order_type='loop',frame_interpolate=False)
        d['textures'].append(t)
    data=serialize(d)
    FINAL.write_bytes(data)
    ALIAS.write_bytes(data)


def read_maps():
    return {p.stem:np.array(Image.open(p)) for p in (TEX/(k+'.png') for k in
            [*CHANNELS,'emissive_anim',*['jet_'+k for k in CHANNELS if k!='albedo']])}


def check_motion(scene,m):
    # Match every deployed corner as well as the individual bone channels.
    clips,poses={},[]
    for track in scene.bb['animations']:
        name=track['name']
        n=round(track['length']*FPS)
        assert track['snapping']==FPS
        bones=scene.clips[name]
        poses.append([])
        for i in (0,n):
            _,pts=scene.collect_quads(name,i/FPS)
            state=[fast.eval_channel(keys,i/FPS,None) for b in bones.values() for keys in b.values()]
            poses[-1].append((pts,np.array(state)))
        clips[name]=dict(frames=n,loop=track['loop'],keys=sum(len(t['keyframes'])
                         for t in track['animators'].values()))
    joins={}
    for i,(name,n,loop) in enumerate(CLIPS):
        for j in ([i,(i+1)%len(CLIPS)] if loop=='loop' else [(i+1)%len(CLIPS)]):
            (a,b),(c,d)=poses[i][1],poses[j][0]
            assert np.array_equal(b,d), (name,CLIPS[j][0])
            joins[name+' -> '+CLIPS[j][0]]=float(np.abs(a-c).max())
    assert not max(joins.values())
    for i,(name,n,loop) in enumerate(CLIPS):
        for b,fx in m.fx.items():
            scale=scene.clips[name][b]['scale']
            if i==0 or (i<=2 and fx.kind in ('plume','port','pilot')):
                assert all(fast.eval_channel(scale,t/48,None)==[0,0,0] for t in range(2*n+1))
            if i==4:
                assert fast.eval_channel(scale,n/FPS,None)==[0,0,0]
    return dict(fps=FPS,clips=clips,joins_bb=joins,max_join_error_bb=max(joins.values()))


def check_light(scene,m,maps,uvs):
    # Compare the authorization mask with all eight RGB frames, including
    # the two-pixel gutters. No static hardware can sample a luminous texel.
    legal=np.zeros((ATLAS,ATLAS),bool)
    uses=np.zeros_like(legal,dtype=np.uint8)
    for key,box in uvs.items():
        v2.rect(uses,v2.surround(box))[:]+=1
        if m.mat[key[0]] in HOT:
            v2.rect(legal,v2.surround(box))[:]=True
    assert uses.max()==1
    leak=int(np.count_nonzero(maps['emissive'].any(-1)&~legal))
    frames=np.split(maps['jet_emissive'],FRAMES)
    for img in frames:
        leak+=int(np.sum(img.any(-1)&~legal[:FILM,:FILM]))
    assert leak==0
    assert len({im.tobytes() for im in frames})==8
    # In Edit even the folded effect stock is occluded. In idle it has
    # zero geometry, a stronger guarantee than hiding an emissive texture.
    visible={}
    for tag,clip_name,time in [('edit',None,0),('idle_cold',CLIPS[0][0],0),
                               ('cooldown_close',CLIPS[-1][0],CLIPS[-1][1]/FPS)]:
        q,_=scene.collect_quads(clip_name,time)
        if clip_name: assert not any(i==1 for _,_,i in q)
        count=0
        for eye in VIEWS:
            view=studio.camera(eye,q,420,1150,1.05)
            mask,hits=studio.raster(q,view,420,1150)
            x,y=hits[:,3:5].astype(int).T
            count+=int(legal[y,x].sum())
        visible[tag]=count
    assert not any(visible.values()),visible
    return dict(unauthorized_emission_pixels=leak,visible_emission_pixels=visible,
                views_per_pose=len(VIEWS),pre_tcs_plume_scale=[0,0,0])


def audit(m,tiles,uvs,maps):
    assert FINAL.read_bytes()==ALIAS.read_bytes()
    scene=fast.BBScene(FINAL)
    doc=scene.bb
    assert len(scene.elements)==len(doc['elements'])==len(m.mat)
    assert 350<=len(scene.elements)<=425
    minimum=min(float(np.min(np.subtract(e['to'],e['from']))) for e in scene.elements.values())
    assert minimum>=.28
    assert len(scene.cube_data)==len(doc['elements'])
    for t in doc['textures']:
        assert v2.raw(t)==(TEX/t['name']).read_bytes()
    shipped={(e['name'],s):tuple(f['uv']) for e in scene.elements.values() for s,f in e['faces'].items()}
    assert shipped==uvs
    for e in doc['elements']:
        n=e['name']
        for side,face in e['faces'].items():
            assert face['texture']==int(m.mat[n] in HOT)
            assert face['rotation']=={'east':270,'west':90}.get(side,0)
    for (name,side),box in shipped.items():
        if name.startswith(('receiver','armor_')) and side in BROAD:
            pigments_used=v2.rect(maps['albedo'],box)[:,:,:3]
            marked=(pigments_used[:,:,None,:]==pen.RECIPES['enamel'].palette[7:10]).all(-1)
            if side=='west':
                assert not marked.any()
            elif name in ('receiver','armor_0','armor_1','armor_2'):
                assert marked.any()
    for prefix in ('','jet_'):
        assert np.array_equal(v2.pack_mer({k:maps[prefix+k] for k in ('metallic','emissive','roughness')}),
                              maps[prefix+'mer'])
    a=pen.audit_deai_textures(tiles,uvs=shipped,atlas={k:maps[k] for k in CHANNELS})
    fx={k:r for k,r in shipped.items() if tiles[k].material in HOT}
    static={k:maps[k][None] for k in CHANNELS}
    jets={k:np.stack(np.split(maps['emissive_anim' if k=='albedo' else 'jet_'+k],FRAMES))
          for k in CHANNELS}
    assert np.array_equal(jets['albedo'][...,:3],jets['emissive'])
    for key,region in fx.items():
        assert np.array_equal(v2.rect(maps['emissive'],region),v2.rect(jets['emissive'][0],region))
    for label,data,regions in [('static',static,shipped),('animated',jets,fx)]:
        counts=a[label]=v2.defects(data,regions)
        for k,result in counts.items():
            assert not any(result.values()),(label,k,result)
        for stack in data.values():
            for img in stack:
                for region in regions.values():
                    assert np.array_equal(v2.rect(img,v2.surround(region)),v2.pad(v2.rect(img,region)))
    mats=[v for v in a['materials'].values() if 'quiet_pct' in v]
    # Survey the same section on each version, using the receiver shoulder
    # (Y=10) as datum and the uninterrupted belly for the chord measurement.
    def survey(model, tip):
        cubes={e['name']:model.cube_data[k][0] for k,e in model.elements.items()}
        span=cubes[tip][:,1].max()-cubes['receiver'][:,1].max()
        chord=cubes['spine_rail'][:,2].max()-cubes['belly_edge'][:,2].min()
        return round(float(span),5),round(float(chord),5)
    v2_span,c0=survey(fast.BBScene(v2.V1),'razor_cap')
    v3_span,c1=survey(scene,'chisel_3')
    gain=100*(v3_span/c1/(v2_span/c0)-1)
    assert 10<=gain<=14 and c0==c1
    a.update(quiet_pct=round(sum(v['quiet_pct']*v['texels'] for v in mats)/sum(v['texels'] for v in mats),3),
        min_face_quiet_pct=min(v['min_face_quiet_pct'] for v in mats),cubes=len(scene.elements),
        min_dimension_bb=round(minimum,6),meshes=0,bones=len(scene.groups),padding_per_face=PAD,
        blade=dict(v2_span_bb=v2_span,v3_span_bb=v3_span,chord_bb=c1,
                   aspect_gain_pct=round(gain,3)),
        density='4 px/BB, 8 on enamel receiver, minimum two texels per axis',
        normal_space='tangent +Y',positive_determinants=len(shipped),
        embedded_material_groups=len(doc['texture_groups']),byte_identical_aliases=True,
        stencil='702 / east only',flipbook=dict(frames=8,fps=10,alpha=32,faces=len(fx),
                 size=[FILM,FILM*8]),animation=check_motion(scene,m),**check_light(scene,m,maps,uvs))
    (PRE/'deai_metrics.json').write_text(json.dumps(a,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
    print('Checks passed • quiet',a['quiet_pct'],'• joins',a['animation']['max_join_error_bb'],
          '• visible emission',a['visible_emission_pixels'])


def build(m):
    pigments()
    animate(m)
    tiles,uvs=pack(m)
    publish(m,make_maps(tiles,uvs))
    audit(m,tiles,uvs,read_maps())


# Studio • fetch posed, UV-oriented quads from the serialized model. The same
# face indices drive the portrait, guides, motion strip and diagnostic plates.
class Camera:
    def __init__(self):
        self.scene=fast.BBScene(FINAL)
        self.maps=read_maps()

    def quads(self,i,f):
        raw,_=self.scene.collect_quads(CLIPS[i][0],f/FPS)
        q=[]
        for world,uv,index in raw:
            # TL BL BR TR in texture space, including the rotated 702 face.
            uv=np.array(uv)
            shift=-np.argmin(uv.sum(axis=1))
            q.append((np.roll(world,shift,axis=0),np.roll(uv,shift,axis=0),index))
        return q

    def samples(self,f,sub=None):
        j=int(f*10/FPS)%8 if sub is None else sub
        maps=self.maps.copy()
        for k in CHANNELS:
            name='emissive_anim' if k=='albedo' else 'jet_'+k
            maps[k]=maps[k].copy()
            # Only the upper strip is allocated to animated islands.
            maps[k][:RESERVED,:FILM]=np.split(self.maps[name],8)[j][:RESERVED]
        return maps

    def shot(self,i,f,w,h,eye=(1,.28,.32),roll=0,margin=1.08,view=None,
             focus=None,span=None,sub=None,flat=False,background=None):
        q=self.quads(i,f)
        if view is None:
            view=v2.camera(q,w,h,eye,roll,margin)
        if focus is not None:
            matrix=view[0].copy()
            matrix[:,:2]*=(w/span)/np.linalg.norm(matrix[:,0])
            view=matrix, np.array([w*.5,h*.5,0])-np.array(focus)@matrix
        def visible(quad):
            xy=(quad[0]@view[0]+view[1])[:,:2]
            return (xy.max(0)>0).all() and (xy.min(0)<[w,h]).all()
        frame=[face for face in q if visible(face)] if focus is not None else q
        mask,hit=studio.raster(frame,view,w,h)
        maps=self.samples(f,sub)
        if flat:
            x,y=hit[:,3:5].astype(int).T
            image=np.full((h,w,3),v2.PANEL,np.uint8)
            image[mask]=maps['albedo'][y,x,:3]
            return Image.fromarray(image)
        rgb=backdrop(w,h,background)
        power=0 if i==0 or (i==4 and f>=29) else (.28 if i==1 else 1)
        lit,emit=light(q,hit,view[0][:,2],maps,power)
        rgb[mask]=lit
        if power:
            glow=np.zeros((h,w,3),np.uint8)
            glow[mask]=np.uint8(255*np.clip(emit,0,1))
            layer=Image.fromarray(glow)
            unit=np.linalg.norm(view[0][:,0])
            for radius,gain in [(.23,.22),(.93,.24),(2.7,.17),(5.8,.087)]:
                blur=layer.filter(ImageFilter.GaussianBlur(float(radius*unit)))
                rgb+=np.asarray(blur,dtype=np.float32)*(gain/255)*[1,.53,.25]
        return v2.encode(rgb)


def backdrop(w,h,background):
    if background:
        return np.full((h,w,3),v2.linear(np.array(background)/255),np.float32)
    v,u=np.ogrid[:h,:w]
    u,v=u/w,v/h
    field=np.exp(-3.98*((u-.55)**2+1.19*(v-.48)**2))
    warm=np.exp(-8.2*((u-.18)**2+(v-.16)**2))
    blue=np.exp(-6.74*((u-.82)**2+(v-.57)**2))
    bg=[8,12,21]+field[...,None]*[29,34,45]+warm[...,None]*[24,8,7]+blue[...,None]*[6,15,24]
    return v2.linear(bg.astype(np.float32)/255)


def light(q,hits,view,maps,power):
    """GGX, Smith masking, split cool/warm softboxes, and six local burner sources."""
    unit,dot=studio.unit,studio.dot
    x,y=hits[:,3:5].astype(int).T
    P=hits[:,:3]
    frame=hits[:,5:].reshape(-1,3,3)
    geo=frame[:,2]
    def sample(k):
        return maps[k][y,x].astype(np.float32)/255
    N=unit(np.einsum('ni,nij->nj',2*sample('normal')-1,frame))
    nv=dot(N,view).clip(.026)
    base=v2.linear(sample('albedo')[:,:3])
    metal,energy,r=np.split(sample('mer'),3,axis=1)
    emit=v2.linear(sample('emissive'))
    F0=.04*(1-metal)+metal*base
    diffuse=(1-metal)*base
    k=(r+1)**2/8
    a2=r**4
    def direct(L):
        H=unit(view+L)
        nh,nl=dot(N,H),dot(N,L)
        fresnel=F0+(1-F0)*(1-dot(H,view))**5
        D=a2/(nh*nh*(a2-1)+1)**2
        G=1/(4*(nv*(1-k)+k)*(nl*(1-k)+k))
        return (nl/math.pi)*(diffuse*(1-fresnel)+fresnel*D*G)
    result=np.zeros_like(P)
    ao=np.zeros_like(nv)
    sign=1 if view[0]>0 else -1
    for direction,radiance,weight in (
            ((.92*sign,-.48,.77),[2.12,2.23,2.55],.33),
            ((.56*sign,.55,-.91),[1.28,1.50,1.77],.24),
            ((-.46*sign,.37,.95),[1.86,1.65,1.47],.095),
            ((.41*sign,-.89,-.39),[1.11,.65,.59],.145),
            ((.80*sign,.88,.19),[.97,.79,.72],.19)):
        L=unit(np.array(direction))
        vis=studio.visibility(q,P,geo,L)
        result+=direct(L)*vis*radiance
        ao+=vis*weight
    sky=.5+.5*N[:,2:3]
    reflected=2*nv*N-view
    a,b=reflected[:,1:2],reflected[:,2:3]
    # Narrow strips sweep along the wide grind. Their light turns as the
    # surface rotates, so we can leave the underlying brushed pigment calm.
    t=(P[:,1:2]-.60*P[:,2:3]-21)/16 + .67*b-.42*a
    env=.37+.47*sky+.60*np.exp(-((t-.43)/(.23+.55*r))**2)
    env+=.39*np.exp(-((t+.66)/(.25+.48*r))**2)
    strip=(P[:,1:2]-.34*P[:,2:3]-14.3)/10+.53*b-.32*a
    env+=1.06*np.exp(-((strip+.05)/(.085+.28*r))**2)
    env+=.99*np.exp(-((strip-1.91)/(.08+.25*r))**2)
    env+=.84*np.exp(-((b+.71)/(.07+.24*r))**2)
    fill=diffuse*(.28+.24*sky)*[.72,.86,1.13]
    fill+=F0*env*(1-.2*r)*[.94,1,1.12]
    fill+=F0*(1-sky)**3*[.38,.21,.14]
    result+=fill*(.13+ao)
    if power:
        for lamp,flux,tint in [((0,BAY,7.7),240,[1,.24,.031]),
                ((0,BAY,13.1),143,[1,.38,.044]),((0,22.5,6.45),28,[1,.31,.08]),
                ((0,25.5,6.45),30,[1,.22,.051]),((0,12,5.2),12,[1,.16,.04]),
                ((sign*3.8,BAY,4.8),27,[1,.14,.022])]:
            vector=lamp-P
            L=unit(vector)
            spill=power*flux/((vector*vector).sum(1,keepdims=True)+5)
            result+=tint*spill*(np.minimum(.26,direct(L))+.115*base*dot(geo,L)+.009)
    flame=emit*[1.69,1.30,1.07]*(.77+.23*nv)
    return np.where(energy>0,flame,result),emit


PEAK=6


def portrait(cam,w=1800,h=2400):
    return cam.shot(3,PEAK,w,h,eye=(1,.255,.36),roll=54,margin=1.087)


# Printed guides share a quiet ink field. The hero itself has no overlays.
INK=(14,19,28)
CARD=(27,35,48)
ACCENT=(255,162,87)
PALE=(231,235,240)
DIM=(159,178,197)
label=v2.label


def page(w,h,title,sub):
    im=Image.new('RGB',(w,h),INK)
    label(im,34,32,'01',31,ACCENT,'bold')
    label(im,101,31,title,32,PALE,'bold')
    label(im,w-36,40,sub,18,DIM,'mono','rt')
    ImageDraw.Draw(im).line((36,85,w-36,85),fill=(62,75,90),width=2)
    return im


def caption(im,x,y,w,name,detail):
    label(im,x+3,y+4,name,22,PALE,'bold')
    label(im,x+w-3,y+8,detail,16,ACCENT,'mono','rt')


def showcase(cam):
    im=page(2304,1858,'Wyvern Ignition  “Impact”','702    /    HARDWARE STUDY')
    for y,h,tag,detail,i,f,eye in [
        (112,452,'Cold steel','A    /    +X',0,0,(1,0,0)),
        (624,502,'Reverse and intake','B    /    REAR THREE-QUARTER',2,32,(-1,-.21,.33)),
        (1186,292,'Combustion chamber','SPINE    /    +Z',2,32,(.000001,0,1)),
        (1538,245,'Cutting land','EDGE    /    −Z',0,0,(.000001,0,-1))]:
        caption(im,36,y,1440,tag,detail)
        image=cam.shot(i,f,1440,h,eye=eye,margin=1.064,background=CARD)
        im.paste(image,(36,y+39))
    for y,h,tag,detail,i,f,eye,at,width in [
        (112,509,'Painted receiver','702',0,0,(1,.21,.33),(0,11.7,.56),16.45),
        (681,508,'Refractory lining','LEVEL  2',2,32,(1,-.24,.86),(0,BAY,4.35),17.42),
        (1249,534,'Ignition','LEVEL  3',3,6,(-1,-.32,.64),(0,31.68,6.0),24.5)]:
        caption(im,1500,y,768,tag,detail)
        tile=cam.shot(i,f,768,h,eye=eye,focus=at,span=width,background=CARD)
        im.paste(tile,(1500,y+39))
    im.save(PRE/'showcase_sheet.png')


def strip(cam):
    w,h=496,788
    im=page(2624,1424,'Ignition cycle','24 FPS    /    MATCHED CAMERAS')
    samples=[(0,'Cold idle'),(24,'Level 1   Vents open'),(32,'Level 2   Furnace'),
             (PEAK,'Level 3   TCS'),(36,'Cooldown closed')]
    eye=(1,.17,.38)
    q=[e for i,(f,_) in enumerate(samples) for e in cam.quads(i,f)]
    view=v2.camera(q,w,h,eye,73,1.065)
    for i,(f,title) in enumerate(samples):
        left=36+514*i
        label(im,left+2,117,f'0{i+1}',23,ACCENT,'mono')
        label(im,left+58,115,title,25,PALE,'bold')
        label(im,left+w-3,121,'F %02d'%f,17,DIM,'mono','rt')
        full=cam.shot(i,f,w,h,view=view,background=CARD)
        macro=cam.shot(i,f,w,410,eye=(1,-.20,.83),focus=(0,BAY,4.14),span=16.8,background=CARD)
        im.paste(full,(left,164))
        im.paste(macro,(left,970))
    im.save(PRE/'morph_strip.png')


def channels(cam):
    w,h=1104,344
    im=page(2304,2220,'Surface response','PBR    /    768 × 768    /    LEVEL 2')
    q=cam.quads(2,32)
    eye=(1,.12,.38)
    view=v2.camera(q,w,h,eye,0,1.055)
    mask,hit=studio.raster(q,view,w,h)
    x,y=hit[:,3:5].astype(int).T
    samples=cam.samples(32,0)
    for i,(k,title,meta) in enumerate([
        ('albedo','Albedo','sRGB'),('normal','Tangent normal','+Y    /    RGB'),
        ('height','Height','128 ± 8    /    EXPANDED'),('mer','Packed MER','METAL    /    EMISSION    /    ROUGHNESS'),
        ('metallic','Metallic','LINEAR'),('roughness','Roughness','LINEAR'),
        ('emissive','Emission','RGB    /    01'),('lit','Studio','GGX')]):
        left,top=36+(i%2)*1128,110+(i//2)*401
        caption(im,left,top,w,title,meta)
        if k=='lit':
            img=cam.shot(2,32,w,h,view=view,sub=0,background=CARD)
        else:
            rgb=np.full((h,w,3),CARD,np.uint8)
            pix=samples[k][y,x].astype(int)
            if k=='height': pix=np.clip((pix-128)*16+128,0,255)
            rgb[mask]=pix[:,None] if pix.ndim==1 else pix[:,:3]
            img=Image.fromarray(rgb)
        im.paste(img,(left,top+38))
    caption(im,36,1724,2232,'Afterburner emission','8 FRAMES    /    10 FPS    /    FIXED TCS POSE')
    # Fixed geometry and camera so the differences are only the actual strip.
    q=cam.quads(3,PEAK)
    view=v2.camera(q,265,396,(1,.25,.36),0,1.05)
    r=view[0]
    r[:,:2]*=11.66/np.linalg.norm(r[:,0])
    offset=[132,198,0]-np.array([0,32.08,13.8])@r
    def intersects(face):
        xy=(face[0]@r+offset)[:,:2]
        return (xy.max(0)>0).all() and (xy.min(0)<[265,396]).all()
    q=[f for f in q if intersects(f)]
    mask,hit=studio.raster(q,(r,offset),265,396)
    x,y=hit[:,3:5].astype(int).T
    for j in range(FRAMES):
        rgb=np.full((396,265,3),CARD,np.uint8)
        rgb[mask]=cam.samples(PEAK,j)['albedo'][y,x,:3]
        tile=Image.fromarray(rgb)
        label(tile,13,12,'0'+str(j+1),16,ACCENT,'mono')
        im.paste(tile,(36+j*281,1777))
    im.save(PRE/'pbr_channels_sheet.png')


def main():
    for dest in (TEX,MODEL,PRE):
        dest.mkdir(exist_ok=True)
    if '--w1' in sys.argv:
        w1(sculpt())
        return
    if '--render-only' not in sys.argv:
        build(sculpt())
    cam=Camera()
    for fn in (portrait,showcase,strip,channels):
        print('Rendering',fn.__name__,flush=True)
        img=fn(cam)
        if img is not None:
            img.save(PRE/'pbr_hero.png')


if __name__=='__main__':
    main()
