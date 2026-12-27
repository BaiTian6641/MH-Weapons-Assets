#!/usr/bin/env python3
"""Promised Abyss | W1. Run /usr/bin/python3 -B Source/build_gogmazios_cb_w1.py.
Requires Pillow, NumPy and the project's _inputs/preview_bbmodel_fast.py.
The Edit pose is drawn. The four Animate entries are single held poses.
All dimensions and hinge locations are in Blockbench units, front = +Z.
"""
from pathlib import Path
from math import atan2, degrees, sin, cos, radians, hypot, tan, pi
import io
import base64
import uuid
import json
import sys
import numpy as np
from PIL import Image, ImageFont, ImageFilter, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '_inputs'))
from preview_bbmodel_fast import BBScene, matrix_zyx

MODEL = ROOT / 'Model/Gogmazios_CB_W1.bbmodel'
SHEET = ROOT / 'Preview/w1_silhouette_sheet.png'
CLAY = dict(oiled_iron='#24272e', abyss_indigo='#1e2a42', cold_dark_steel='#4b535e',
            tarnished_gold='#866c3e', charred_leather='#2a2320', soul_sulphur='#9ad0b4')
IRON, BLUE, STEEL, GOLD, HIDE, SOUL = CLAY
O = (0, 0, 0)
STATE = ('sheathed_coffin', 'sns_drawn', 'morph_dock_mid', 'axe_mode_split')
SIDES = [(-1, 'west'), (1, 'east')]

def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'promised-abyss/W1/' + key))

def xyz(v):
    return [round(float(i), 6) for i in v]

class Sculpt:
    def __init__(self):
        self.tree, self.groups, self.cubes = [], [], []
        self.branch = {None: self.tree}
        self.centres = {}
        self.pose = {key:{} for key in STATE}

    def joint(self, name, parent=None, pivot=O):
        kids = []
        self.branch[parent].append(dict(uuid=uid(name), children=kids))
        self.branch[name] = kids
        self.groups.append(dict(name=name, origin=xyz(pivot), rotation=list(O),
                                uuid=uid(name), isOpen=parent is None))
        self.centres[name] = np.array(pivot)
        return name

    def block(self, part, name, mat, centre, size, rot=O):
        # One UV swatch per clay, including on submerged faces.
        n = tuple(CLAY).index(mat)
        uv = [n*16+2, 2, n*16+14, 14]
        faces = {f:dict(uv=uv, texture=0) for f in 'north south east west up down'.split()}
        p, half = np.asarray(centre), np.array(size)/2
        label = f'{name}_{len(self.cubes)+1:03}'
        cube = dict(type='cube', name=label, uuid=uid(label), origin=xyz(p),
                    to=xyz(p+half), rotation=xyz(rot), color=n, autouv=0,
                    box_uv=False, faces=faces)
        cube['from'] = xyz(p-half)
        self.branch[part].append(cube['uuid'])
        self.cubes.append(cube)

    def rib(self, part, name, mat, a, b, breadth, z, depth, roll=0, extra=0):
        # Local Y follows the facet. Roll cuts a real bevel across its width.
        x, y = a
        u, v = b
        self.block(part, name, mat, ((x+u)/2, (y+v)/2, z),
                   (breadth, hypot(u-x, v-y)+extra, depth),
                   (0, roll, degrees(atan2(x-u, v-y))))

    def set(self, state, bone, pos=O, rot=O):
        self.pose[state][bone] = dict(position=xyz(pos), rotation=xyz(rot))

    def save(self):
        image = Image.new('RGB', (96,16))
        for i, col in enumerate(CLAY.values()):
            image.paste(col, (16*i,0,16*i+16,16))
        buf = io.BytesIO()
        image.save(buf, 'PNG')
        atlas = dict(name='Promised_Abyss_W1_clay.png', id='0', uuid=uid('clay'), internal=True,
                     width=96, height=16, uv_width=96, uv_height=16, saved=False,
                     source='data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode())
        clips = []
        for state, tracks in self.pose.items():
            anim = {}
            for name, values in tracks.items():
                keys = []
                for channel, vec in values.items():
                    if not any(vec) and name != 'coffin': continue
                    keys.append(dict(channel=channel, time=0., interpolation='step',
                                     uuid=uid('/'.join((state,name,channel))),
                                     data_points=[dict(zip('xyz',map(str,vec)))]))
                if keys: anim[uid(name)] = dict(type='bone', name=name, keyframes=keys)
            clips.append(dict(name=state, uuid=uid(state), length=1, loop='hold',
                              snapping=1, animators=anim))
        data = dict(meta=dict(format_version='5.0', model_format='free', box_uv=False),
                    name='Gogmazios_CB_W1', model_identifier='promised_abyss_w1',
                    resolution=dict(width=96,height=16), groups=self.groups,
                    elements=self.cubes, outliner=self.tree, textures=[atlas], animations=clips)
        MODEL.parent.mkdir(exist_ok=True)
        MODEL.write_text(json.dumps(data, ensure_ascii=False, separators=(',',':'))+'\n')

def seal(m, parent, x, y, number):
    """Eight tangent shoes form the black lip. The two crossed dies sit below it."""
    master = number == 5
    bone = m.joint('seal_%02d' % number, parent, (x,y,1.6))
    radius = 1.26 if master else 1.10
    thick = .35 if master else .30
    depth = 1.08 if master else 1.12
    top = 2.56 if master else 2.48
    for i in range(8):
        t = i*pi/4
        r = radius-thick/2
        m.block(bone,'black_octant',IRON,(x+r*sin(t), y+r*cos(t), top-depth/2-(i%2)*.035),
                (2*radius*tan(pi/8),thick,depth),(0,0,-45*i))
    for i in range(2):
        m.block(bone,'sunken_die',GOLD,(x,y,top-.60+i*.018),
                (1.897*(radius-thick),)*2+(.79,), (0,0,45*i))
    m.block(bone,'lozenge',IRON,(x,y,top-.32),(.52 if master else .42,.64,.32),(0,0,45))

def leaf(m, s, side):
    wing = m.joint(side+'_coffin_leaf','coffin',(0,3,0))
    plate = m.joint(side+'_vault',wing)
    edge = m.joint(side+'_cutting_edge',wing,(s*3.4,4,0))
    def box(name, mat, x,y,z, w,h,d, angle=0, roll=0, bone=plate):
        m.block(bone,name,mat,(s*x,y,z),(w,h,d),(0,s*roll,s*angle))
    def line(name, mat, a,b,w,z,d,roll=0,extra=0,bone=plate):
        m.rib(bone,name,mat,(s*a[0],a[1]),(s*b[0],b[1]),w,z,d,s*roll,extra)

    # The two solid doors meet over the reliquary. At the tail the whole
    # half-lid narrows to a single iron-shod lancet.
    box('lid',BLUE,1.04,-.74,1.39,2.08,27.92,.54)
    box('apse',BLUE,2.78,5.2,1.37,1.85,12.4,.56)
    box('cheek',BLUE,3.81,6.55,1.33,1.23,5.67,.62)
    line('tapered_leaf',BLUE,(1.12,-14.18),(3.4,6.2),1.92,1.35,.57)
    line('vault_fill',BLUE,(2.12,12.95),(4.17,8.29),1.69,1.31,.63)
    box('crypt',IRON,2.88,5,.01,1.45,12.58,2.8)
    line('shoulder_slab',IRON,(2.42,12.47),(4.12,8.5),1.08,.02,2.70)
    line('blade_slab',IRON,(2.48,-11.40),(3.78,8.65),1.11,.01,2.66)
    line('strongback',BLUE,(2.69,-4.4),(3.88,8.45),1.13,-1.13,.60)

    # Three long cuts instead of a stepped outline. The projecting blade
    # slides out from behind the full depth iron ferrule on each flank.
    cuts = [((1.92,-14.62),(3.94,2.56)),
            ((3.94,2.50),(4.74,8.57)),
            ((4.74,8.52),(2.50,13.04))]
    for j,(a,b) in enumerate(cuts):
        dx,dy=b[0]-a[0],b[1]-a[1]
        nx,ny=dy/hypot(dx,dy),-dx/hypot(dx,dy)
        def offset(p, r, t=0):
            return (p[0]+nx*r-ny*t,p[1]+ny*r+nx*t)
        line('coffin_rim',IRON,a,b,.94,0,3.45,0,.27)
        line('shoulder_chamfer',IRON,offset(a,.18),offset(b,.18),.65,1.68,.47,33,.20)
        line('inner_rebate',IRON,offset(a,-.32),offset(b,-.32),.48,1.79,.42,-26,.16)
        line('rear_chamfer',STEEL,offset(a,.12),offset(b,.12),.59,-1.62,.42,-32,.12)
        # Limit the glint to the turn of the rim.
        line('arris',STEEL,offset(a,.22,.16),offset(b,.22,-.16),.32,1.902,.34,32)
        # Head, belly and trailing point have separate grinds.
        # The long grind nests face-up above the blade bed, narrowing
        # towards the toe. The rear web stays inside the rim at rest.
        start,end = (.26 if j==0 else -.23),(.03 if j==2 else -.20)
        lead = -.87 if j==0 else .01
        tail = -.27 if j==2 else .01
        def grind(name,mat,da,db,w,z,d,roll=0):
            line(name,mat,offset(a,da,start),offset(b,db,-end),w,z,d,roll,.14,edge)
        grind('forged_web',IRON,-1.14,-1.14,2.12,.78,.62)
        grind('chisel_face',STEEL,lead-.50,tail-.50,1.44,.99,.32,23)
        grind('chisel_back',IRON,lead-.43,tail-.43,1.25,.67,.32,-13)
        grind('cutting_land',STEEL,lead+.18,tail+.18,.42,.72,.41)
    box('cap',IRON,1.37,13.15,1.29,2.74,.88,1.42)
    box('cap_return',STEEL,1.37,13.45,1.82,2.74,.38,.38,0)
    box('chape',IRON,1.16,-14.67,1.21,2.32,.92,1.51)
    line('chape_bevel',STEEL,(.10,-14.89),(2.13,-14.17),.34,1.9,.30)
    # Lancet arches on the lids, broken at the two medallions.
    line('lancet',IRON,(.20,-14.24),(1.82,-1.53),.56,1.73,.47,14)
    line('counter_lancet',IRON,(.19,-9.19),(2.36,-3.31),.38,1.72,.40,-16)
    line('flute',STEEL,(.61,-11.62),(1.41,-5.39),.29,1.89,.30,21)
    line('gothic_arch',IRON,(.12,12.68),(3.32,8.06),.44,1.74,.40,16)
    line('fork',GOLD,(.04,11.75),(1.47,10.52),.32,1.81,.40)
    line('ray',GOLD,(.37,9.70),(2.19,9.54),.30,1.81,.40)
    line('thorn',GOLD,(1.71,9.63),(2.14,9.04),.30,1.81,.40)
    line('dagger',IRON,(.15,7.89),(1.46,5.44),.43,1.84,.46,-18)
    line('dagger_inlay',GOLD,(.07,8.52),(.96,7.29),.30,1.88,.50)
    line('chevron',STEEL,(.12,-6.8),(1.47,-4.96),.35,1.89,.54)
    line('arrow',GOLD,(.10,-3.36),(.54,-1.15),.31,1.81,.40)
    # The diagonals are anchored in iron shoes, crossing at the heart.
    xchain = m.joint(side+'_bindings',wing)
    for k,(x,y,ax,ay) in enumerate(((3.05,6.46,4.92,8.55),(2.02,-.56,3.57,-3.2))):
        line('binding',IRON,(0,2.55),(ax,ay),.42,1.89,.57,0,.1,xchain)
        line('clasp',IRON,(ax-.59,ay-.44*(1-2*k)),(ax+.08,ay+.04*(1-2*k)),
             .72,1.68,1.14,0,0,xchain)
        box('strap_return',IRON,ax-.115,ay,-.03,.73,.76,3.82,0,0,xchain)
        box('chain_clasp',STEEL,ax+.19,ay,.02,.32,.43,1.88,0,0,xchain)
        for u in (.27,.57):
            box('link',STEEL,x*u,2.55+(y-2.55)*u,2.095,.48,.34,.30,
                -degrees(atan2(x,y-2.55)),0,xchain)
        seal(m,wing,s*x,y,1+2*k+(s>0))
    box('keystone',IRON,.27,2.53,2.0,.54,1.34,.77)
    line('key_cut',STEEL,(.04,2.22),(.40,2.66),.30,2.32,.32)
    line('toe_recess',IRON,(.12,-11.27),(1.11,-9.45),.37,1.82,.44)
    line('finial',GOLD,(.1,4.27),(.72,4.85),.36,1.83,.43)
    line('finial',GOLD,(.72,4.85),(.32,5.53),.33,1.83,.43)
    # Axle backs stay with their own wing. The moving rails engage the central yoke.
    for y in (-.06,8.88):
        box('outrigger',IRON,1.55,y,-1.41,3.29,1.12,.49)
    for state,spread,angle,travel in ((STATE[2],1.10,-1.5,.46),(STATE[3],3.29,-2.95,2.18)):
        m.set(state,wing,(s*spread,0,0),(0,0,s*angle))
        m.set(state,edge,(s*travel,0,-.344*travel))
    return wing

def shrine(m):
    spine = m.joint('dorsal_channel','coffin')
    # Flat bottom of the open channel. Two short keepers trap the sword
    # vertically, leaving its path visible from the back.
    m.block(spine,'scabbard_floor',BLUE,(0,2.1,.576),(3.78,21.98,.40))
    for s,side in SIDES:
        m.block(spine,'runner',IRON,(s*2.02,2.26,-.35),(.45,21.89,2.01))
        m.block(spine,'track',STEEL,(s*1.89,2.36,-1.35),(.35,21.42,.41))
        m.rib(spine,'feed_horn',STEEL,(s*1.98,11.44),(s*2.40,13.39),.39,-.69,1.72)
        m.block(spine,'guide',IRON,(s*1.56,2.31,.51),(.34,20.72,.36))
    for y in (-7.97, 11.90):
        m.block(spine,'keeper',IRON,(0,y,-1.37),(4.22,.73,.44))
        m.block(spine,'bridge',STEEL,(0,y,-1.53),(2.90,.32,.31))
    for y in (-.06,8.88):
        m.block(spine,'wing_journal',IRON,(0,y,-1.42),(7.09,1.38,.49))
        m.block(spine,'gib',STEEL,(0,y,-1.57),(5.22,.42,.31))
    m.block(spine,'seal_tenon',IRON,(0,9.76,1.18),(1.58,1.96,1.51))
    seal(m,'coffin',0,9.76,5)

    # The carving faces up when the coffin turns over. All of it is below
    # the two front doors in SnS, then the bed rises between the two ribs.
    bone = m.joint('ossuary','coffin',(0,4.44,.55))
    brow = m.joint('death_mask',bone,(0,4.44,.79))
    def surface(name):
        if name in ('supraorbital','cheekbone','nasal_cavity','incisor','fang',
                    'maxilla','palate','bridge','forehead','tusk','chin','mandible'):
            return brow
        return bone
    def skull(name,mat,x,y,z,w,h,d,a=0,roll=0):
        m.block(surface(name),name,mat,(x,4.44-y,z),(w,h,d),(0,roll,-a))
    def bar(name,mat,a,b,w,z,d,roll=0):
        m.rib(surface(name),name,mat,(a[0],4.44-a[1]),(b[0],4.44-b[1]),w,z,d,roll,.08)

    skull('niche',IRON,0,.18,.694,4.27,8.25,.63)
    skull('crown',SOUL,0,1.36,.876,2.54,1.72,.39)
    skull('cranium',SOUL,0,2.20,.93,1.90,.79,.40)
    skull('forehead',SOUL,0,1.10,.935,.85,1.39,.47,0,0)
    skull('bridge',SOUL,0,.18,.96,.48,1.39,.39)
    skull('palate',SOUL,0,-1.21,.94,1.53,.59,.36)
    skull('chin',SOUL,0,-2.76,.90,.99,.49,.35)
    skull('nasal_cavity',IRON,0,-.79,1.03,.44,.59,.30,45)
    for s,_ in SIDES:
        def pair(name,mat,a,b,w,z,d=.32,roll=0):
            bar(name,mat,(s*a[0],a[1]),(s*b[0],b[1]),w,z,d,s*roll)
        pair('temple',SOUL,(.81,2.32),(1.51,1.39),.71,.925)
        pair('orbital_wall',SOUL,(1.50,1.62),(1.43,-.26),.43,.897)
        pair('socket',IRON,(.45,-.15),(1.21,.13),.88,.909)
        pair('supraorbital',SOUL,(.14,.27),(1.58,.84),.37,.966,.48,-16)
        pair('cheekbone',SOUL,(1.62,-.32),(.66,-.92),.39,.946,.46,18)
        pair('tusk',SOUL,(1.48,-.40),(1.29,-1.21),.34,.917)
        pair('maxilla',SOUL,(.38,-.51),(.65,-1.41),.34,.938)
        pair('mandible',SOUL,(1.09,-1.46),(.53,-2.74),.33,.896)
        skull('incisor',SOUL,s*.196,-1.52,.934,.31,.52,.30)
        skull('fang',SOUL,s*.605,-1.78,.948,.31,1.01,.31,-s*6)
        pair('vault_arch',IRON,(.23,4.70),(2.25,2.09),.82,.85,.80,12)
        pair('buttress',IRON,(2.24,2.22),(2.05,-1.94),.77,.875,.85,-9)
        pair('jaw_brace',IRON,(2.08,-1.80),(.66,-4.39),.83,.86,.76,15)
        pair('brow_ridge',STEEL,(.49,4.29),(1.99,2.28),.31,1.125,.35,19)
        pair('hook',STEEL,(2.67,.96),(1.96,-.73),.38,1.128,.39,-16)
        pair('ossuary_rib',STEEL,(2.29,-1.46),(1.43,-2.70),.39,1.119,.39,-14)
        pair('pinnacle',IRON,(.05,2.08),(.68,2.94),.32,1.069,.34,17)
        pair('lower_jaw',SOUL,(.34,-2.34),(.32,-2.64),.29,.925)
        # Crown, flying buttresses and feet break up the straight rails
        # of the hidden scabbard when the two leaves slide apart.
        pair('spire',IRON,(.12,12.78),(1.89,5.22),.67,.754,.59,19)
        pair('spire_bevel',STEEL,(.35,10.85),(1.58,5.78),.31,1.012,.36,-14)
        pair('central_cusp',IRON,(0,5.18),(1.76,7.61),.48,.916,.48,16)
        pair('shoulder_tie',IRON,(1.68,2.10),(3.79,4.15),.65,.86,.61,-20)
        pair('pterygoid',IRON,(1.85,-.87),(3.21,1.53),.46,.845,.53,23)
        pair('brace',IRON,(.98,-4.92),(3.84,-3.04),.71,.886,.73,-21)
        pair('fin',STEEL,(.12,-8.98),(1.69,-6.54),.41,1.09,.33,-20)
        pair('throat',IRON,(.33,-8.92),(1.54,-6.28),.89,.81,.78,16)
    skull('crown_plate',IRON,0,10.04,.694,2.48,6.35,.63)
    skull('crown_cut',BLUE,0,11.49,.905,1.51,3.19,.37)
    skull('spine_gem',GOLD,0,7.81,.948,.59,.69,.38,45)
    m.set(STATE[3],bone,(0,0,.36))
    m.set(STATE[3],brow,(0,0,.29))

def rear(m, leaves):
    for s, side in SIDES:
        rack = m.joint(side+'_phial_rack',leaves[s],(s*3,6,-1.4))
        for i, y in enumerate((9.80,6.64,3.48) if s==1 else (8.28,5.12)):
            x = s*(3.08+.025*(y-6))
            slot = m.joint('phial_'+str(i+1+(0 if s==1 else 3)),rack,(x,y,-1.49))
            m.block(slot,'mortise',IRON,(x,y,-1.56),(1.32,2.35,.55))
            m.block(slot,'shutter',BLUE,(x,y,-1.79),(.88,1.69,.36))
            for t in [-1,1]:
                m.block(slot,'iron_lip',STEEL,(x,y+t*.89,-1.91),(1.19,.40,.52))
            m.block(slot,'latch',GOLD,(x,y+.23,-1.94),(.65,.32,.30))
            m.block(slot,'shutter_bar',IRON,(x,y-.16,-1.965),(.86,.40,.30))
    for y,handle in ((3,True),(-3,False)):
        hinge = m.joint('folding_left_grip' if handle else 'forearm_arch','dorsal_channel',(0,y,-1.93))
        for s,_ in SIDES:
            x=s*2.04
            m.block('dorsal_channel','hinge_bed',IRON,(x,y,-1.57),(.83,1.4,.91))
            m.block(hinge,'pivot',STEEL,(x,y,-1.94),(1.06,.88,.85),(45,0,0))
            m.block(hinge,'grip_stay',IRON,(x,y,-3.03),(.57,.83,2.46))
            if handle:
                m.block(hinge,'return',STEEL,(x,y,-4.11),(.77,.94,.82))
                m.block(hinge,'ferrule',GOLD,(s*1.55,y,-4.26),(.32,.90,.88))
            else:
                m.block(hinge,'haunch',STEEL,(s*1.72,y,-4.41),(.6,1.20,1.40),(0,44*s,0))
                m.block(hinge,'lining',HIDE,(s*1.09,y,-4.91),(1.23,1.07,.52),(0,-s*17,0))
        if handle:
            m.block(hinge,'transverse_grip',HIDE,(0,y,-4.26),(3.91,.75,.76))
        else:
            m.block(hinge,'brace',IRON,(0,y,-5.06),(1.90,1.19,.57))
            m.block(hinge,'buckle',GOLD,(.20,y,-5.34),(1.26,1.37,.30))
            m.block(hinge,'strap',HIDE,(.02,y,-5.51),(1.19,.69,.31))
            m.block(hinge,'pin',STEEL,(.61,y,-5.65),(.88,.33,.30))
        for state in (STATE[0],STATE[2],STATE[3]):
            m.set(state,hinge,rot=(90 if handle else -90,0,0))

# The sword points along +Y and the pommel points down. All four poses
# use the very same blade, point, grip, cuff, and five medallions.
SWORD = np.array([-10.50,-9.65,-.36])
def sword(m):
    pivot = m.joint('sword','promised_abyss',SWORD)
    forte = m.joint('black_forte',pivot,SWORD)
    slide = m.joint('blade_slide',forte,SWORD+(0,15,0))
    lance = m.joint('lance_slide',slide,SWORD+(0,15,0))
    point = m.joint('runic_point',lance,SWORD+(0,15,0))
    collar = m.joint('crossguard',pivot,SWORD)
    grip = m.joint('haft_socket',pivot,SWORD)
    sleeve = m.joint('haft_middle',grip,SWORD)
    shaft = m.joint('haft_end',sleeve,SWORD)
    def block(parent,name,mat,x,y,z,w,h,d,a=0,roll=0):
        m.block(parent,name,mat,SWORD+(x,y,z),(w,h,d),(0,roll,a))
    def rib(parent,name,mat,a,b,w,z,d,roll=0,extra=0):
        m.rib(parent,name,mat,SWORD[:2]+a,SWORD[:2]+b,w,SWORD[2]+z,d,roll,extra)

    # The unbroken dark forte becomes the exposed neck below the open leaves.
    block(forte,'blade',IRON,0,7.92,0,2.23,15.98,.91)
    block(forte,'fuller',BLUE,0,8.14,.433,1.31,15.14,.33)
    block(forte,'back_fuller',BLUE,0,8.19,-.41,1.04,14.81,.32)
    block(forte,'mark',GOLD,0,2.6,.55,.39,1.79,.30)
    for s,side in SIDES:
        rib(forte,'long_hone',STEEL,(s*1.56,.69),(s*1.27,15.68),.49,.09,.44)
        rib(forte,'bevel',IRON,(s*1.26,.60),(s*.99,15.89),.62,.25,.45,22*s)
        rib(forte,'return_bevel',STEEL,(s*1.32,.60),(s*1.00,15.89),.52,-.24,.42,-s*23)
        rib(forte,'quill',STEEL,(s*.14,1.82),(s*1.24,3.72),.31,.53,.32)
        rib(forte,'chevron',IRON,(0,6.30),(s*1.06,4.19),.43,.49,.34)
        rib(forte,'heel',IRON,(s*1.46,1.93),(s*1.76,.31),.51,.00,1.02)
    # Nested stages have 2 BB or more purchase at maximum travel.
    block(slide,'sleeve',IRON,0,8.44,0,2.15,14.50,.81)
    block(slide,'panel',BLUE,0,8.54,.31,1.15,14.22,.31)
    block(lance,'shank',IRON,0,8.53,0,2.71,14.39,.68)
    block(lance,'gutter',BLUE,0,8.54,.27,1.27,14.28,.30)
    for s,_ in SIDES:
        rib(lance,'hollow_grind',STEEL,(s*1.11,6.25),(s*1.38,15.69),.38,.04,.42,s*20)
        rib(lance,'rune',STEEL,(s*.04,12.12),(s*1.02,13.63),.35,.252,.30,s*16)
    block(point,'leaf',IRON,0,19.01,0,2.29,7.37,.87)
    block(point,'midrib',BLUE,0,19.54,.39,1.34,7.12,.34)
    block(point,'backbone',BLUE,0,19.53,-.38,1.24,7.08,.32)
    block(point,'diamond',IRON,0,23.30,0,1.08,4.58,.67)
    block(point,'barb',IRON,0,25.34,0,.35,2.88,.49)
    for s,_ in SIDES:
        for a,b,w,mat in [((1.39,15.33),(1.35,21.45),.44,STEEL),
                          ((1.35,21.31),(.18,26.05),.42,STEEL)]:
            rib(point,'lancet_edge',mat,(a[0]*s,a[1]),(b[0]*s,b[1]),w,.00,.40,s*11,.13)
            rib(point,'swage',IRON,((a[0]-.23)*s,a[1]),((b[0]-.23)*s,b[1]),w+.16,.24,.43,s*27,.14)
        rib(point,'spine',IRON,(s*.83,21.07),(s*.24,24.45),.57,-.13,.61)
        rib(point,'tip_cut',STEEL,(s*.76,22.34),(s*.18,24.87),.31,.34,.31,s*19)
        # Three broad, cut-in arrow forms echo the chevrons on the coffin.
        rib(point,'forked_rune',STEEL,(0,20.13),(s*1.17,21.83),.41,.50,.30,s*19)
        rib(point,'forked_rune',GOLD,(0,19.07),(s*1.09,20.34),.31,.51,.30)
        rib(point,'forked_rune',STEEL,(0,17.57),(s*1.16,18.88),.38,.49,.30,s*17)
        rib(point,'recess',IRON,(s*.16,16.33),(s*1.20,17.40),.37,.47,.31)
    block(point,'tang',GOLD,0,21.64,.51,.36,1.18,.31)
    block(point,'tenon',IRON,0,15.64,0,2.77,.78,1.14)

    # Mirrored horns have a square root, a scooped inside curve and a
    # hooked tip. The projecting thorn is attached to the elbow of the bow.
    block(collar,'quillon',IRON,0,0,0,3.20,1.20,1.63)
    block(collar,'lozenge',IRON,0,.23,.39,1.91,1.91,1.47,45)
    block(collar,'stone_bezel',STEEL,0,.23,1.01,1.31,1.31,.48,45)
    block(collar,'seal',BLUE,0,.23,1.24,.91,.91,.38,45)
    block(collar,'stud',GOLD,0,.23,1.40,.37,.37,.30,45)
    block(collar,'rear_lock',STEEL,0,0,-.80,1.28,1.28,.55,45)
    for s,side in SIDES:
        guard = m.joint(side+'_folding_crescent',collar,SWORD+(s*1.30,0,0))
        def horn(name,mat,a,b,w,z,d,roll=0):
            rib(guard,name,mat,(s*a[0],a[1]),(s*b[0],b[1]),w,z,d,s*roll,.18)
        horn('shoulder',IRON,(1.28,.01),(2.64,.45),1.05,0,1.39)
        horn('crook',IRON,(2.52,.40),(3.58,1.44),.89,0,1.17)
        horn('hook',IRON,(3.55,1.38),(3.95,2.73),.63,.02,.92)
        horn('prick',IRON,(3.94,2.58),(3.39,4.21),.38,.04,.54)
        horn('pinion',IRON,(2.99,.95),(4.34,.66),.56,-.02,.76)
        horn('barb',IRON,(4.09,.73),(5.02,1.24),.32,.00,.45)
        horn('fillet',STEEL,(1.13,.44),(2.51,.85),.34,.58,.31,23)
        horn('gorge',STEEL,(2.28,.79),(3.21,1.66),.34,.46,.34,20)
        horn('hook_bevel',STEEL,(3.23,1.56),(3.68,2.82),.30,.32,.33,18)
        horn('butt',IRON,(1.17,-.15),(2.67,-.90),.47,-.11,.75)
        horn('recurve',IRON,(3.44,4.07),(2.82,4.50),.29,.03,.41)
        horn('fang',STEEL,(3.66,2.67),(3.45,3.73),.30,.19,.30,18)
        block(guard,'axle',STEEL,s*1.65,.08,.62,.57,.57,.42,45)
        for state,angle in ((STATE[0],48),(STATE[2],-112),(STATE[3],-24)):
            m.set(state,guard,rot=(0,0,s*angle))

    block(grip,'grip',HIDE,0,-3.24,0,1.12,5.8,1.12)
    block(grip,'bolster',STEEL,0,-.91,0,1.45,.78,1.43)
    for y in (-1.53,-5.65):
        block(grip,'band',IRON,0,y,0,1.26,.68,1.26)
        block(grip,'wire',GOLD,0,y-.26,0,1.30,.30,1.30)
    block(sleeve,'sliding_haft',IRON,0,-3.41,0,.99,5.87,.99)
    block(sleeve,'ferrule',STEEL,0,-6.12,0,1.19,.60,1.19)
    block(shaft,'sliding_grip',HIDE,0,-3.72,0,.88,5.85,.88)
    block(shaft,'knop',IRON,0,-6.63,0,1.18,.73,1.23)
    block(shaft,'counterweight',STEEL,0,-7.05,0,1.41,1.41,1.25,45)
    block(shaft,'end_stone',IRON,0,-7.06,.55,1.02,1.02,.52,45)
    block(shaft,'rivet',GOLD,0,-7.06,.75,.40,.40,.34,45)
    block(shaft,'nail',IRON,0,-8.14,0,.33,2.12,.51)
    for s,_ in SIDES:
        rib(shaft,'talon',IRON,(s*.49,-7.48),(s*.09,-8.96),.36,0,.66)

    m.set(STATE[0],grip,pos=(0,2.83,0))
    # Local positive Y always means tip first, even when the scabbard
    # mouth faces up. Moving both nests avoids any size/UV animation.
    for state,y,turn,advance,draw in ((STATE[0],12.25,180,0,0),
                                      (STATE[2],-22.46,0,2.72,2.25),
                                      (STATE[3],-23.92,0,11.96,4.48)):
        m.set(state,pivot,(-SWORD[0],y-SWORD[1],0),(0,0,turn))
        for name in (slide,lance):
            m.set(state,name,(0,advance,0))
        for name in (sleeve,shaft):
            m.set(state,name,(0,-draw,0))

def build():
    m = Sculpt()
    root = m.joint('promised_abyss')
    m.joint('coffin',root)
    leaves = {s:leaf(m,s,side) for s,side in SIDES}
    shrine(m)
    rear(m,leaves)
    sword(m)
    for i,state in enumerate(STATE):
        m.set(state,'coffin',rot=(0,0,180 if i>=2 else 0))
    m.save()
    return BBScene(MODEL)

# ---------- Orthographic clay proofs, read back from the saved file ----------
def parts(scene, state, name=None):
    # Filter at the outliner, never alter any pose or manually place a cube
    # for a view. This also allows uncluttered orthographic rear studies.
    tree = scene.bb['outliner']
    if name is not None:
        def find(nodes):
            for node in nodes:
                if isinstance(node,dict):
                    if scene.groups[node['uuid']]['name'] == name: return node
                    result = find(node['children'])
                    if result is not None: return result
        scene.bb['outliner'] = [find(tree)]
    try:
        return scene.collect_quads(state)
    finally:
        scene.bb['outliner'] = tree

def proof(scene, state, width, height, turn=0, pitch=0, tilt=0,
          only=None, focus=None, zoom=None, ss=1):
    """Flat face colours, diffuse light and short contact shadows at the joins."""
    quads, pts = parts(scene,state,only)
    R = matrix_zyx(pitch,0,tilt) @ matrix_zyx(0,turn,0)
    R[1] *= -1
    W,H = width*ss,height*ss
    p = pts @ R.T
    scale = ss*zoom if zoom else .958*min(W/np.ptp(p[:,0]), H/np.ptp(p[:,1]))
    center = R@focus if focus is not None else .5*(p.min(0)+p.max(0))
    shift = np.array([W*.5,H*.5,0])-center*scale
    zbuf = np.full((H,W),-1.e5,dtype=np.float32)
    ids = np.zeros((H,W),np.int32)
    shades = [[0,0,0]]
    norms = [[0,0,1]]
    tex = scene.textures[0]['arr']
    v = np.array([q[0] for q in quads]) @ R.T
    n = np.cross(v[:,3]-v[:,0],v[:,1]-v[:,0])
    n /= np.linalg.norm(n,axis=1)[:,None]
    v = (v*scale+shift).astype('f')
    for i in np.flatnonzero(n[:,2]>1e-6):
        q = v[i]
        xmin,ymin = np.maximum(0,np.ceil(q.min(0)[:2])).astype(int)
        xmax,ymax = np.minimum([W,H],np.floor(q.max(0)[:2])+1).astype(int)
        if xmin>=xmax or ymin>=ymax: continue
        a,b = q[1]-q[0], q[3]-q[0]
        det = a[0]*b[1]-a[1]*b[0]
        if abs(det)<1e-6: continue
        X = np.arange(xmin,xmax,dtype='f')[None,:]-q[0,0]
        Y = np.arange(ymin,ymax,dtype='f')[:,None]-q[0,1]
        u = (X*b[1]-Y*b[0])/det
        t = (Y*a[0]-X*a[1])/det
        depths = q[0,2]+a[2]*u+b[2]*t
        region = np.s_[ymin:ymax,xmin:xmax]
        mask = (u>=-1.e-5)&(t>=-1.e-5)&(u<=1.00001)&(t<=1.00001)&(zbuf[region]<depths)
        zbuf[region][mask] = depths[mask]
        ids[region][mask] = len(shades)
        U,V = quads[i][1][0]
        rgb = tex[int(V),int(U),:3]
        x,y,z = n[i]
        key = max(0,-.55*x-.63*y+.55*z)
        fill = max(0,.78*x-.45*y+.43*z)
        edge = max(0,.85*x-.53*y-.22*z)
        lambert = .45+.81*key+.40*fill+.23*edge
        shades.append(rgb*lambert+np.array([5,7,9])*edge)
        norms.append(n[i])
    # Short-range obscurance from the depth pass, with face slope removed.
    out = np.zeros((H,W,4),np.uint8)
    for start in range(0,H,224):
        yy,xx = np.nonzero(ids[start:start+224])
        if not len(xx): continue
        yy += start
        ix = ids[yy,xx]
        depth = zbuf[yy,xx]
        nx,ny,nz = np.asarray(norms,dtype='f')[ix].T
        shade = np.zeros_like(depth)
        for j in range(24):
            a = (j%8+.26*(j//8))*pi/4
            r = (.088,.26,.63)[j//8]*scale
            dx,dy = int(round(r*cos(a))),int(round(r*sin(a)))
            dz = zbuf[(yy+dy).clip(0,H-1),(xx+dx).clip(0,W-1)]-depth
            rise = (dz*nz+dx*nx+dy*ny-.014*scale)/r
            shade += np.clip(rise*1.5,0,1)*np.clip(1-abs(dz)/scale*.29,0,1)
        out[yy,xx,:3] = np.clip(np.asarray(shades,dtype='f')[ix]*(1-shade[:,None]*.041),0,255)
        out[yy,xx,3] = 255
    im=Image.fromarray(out)
    return im.resize((width,height),Image.Resampling.LANCZOS) if ss>1 else im

def dimensions(scene):
    # Measure projected vertex extrema, keeping the stowed pommel out of
    # the shield height. The apex datum is the taller split wing tip.
    _,closed = parts(scene,STATE[0],'coffin')
    _,wings = parts(scene,STATE[3],'coffin')
    _,axe = parts(scene,STATE[3])
    h,w = np.ptp(closed[:,1]),np.ptp(closed[:,0])
    rise = axe[:,1].max()-wings[:,1].max()
    head_h = np.ptp(wings[:,1])
    minimum = min(min(np.subtract(e['to'],e['from'])) for e in scene.elements.values())
    print(f'{len(scene.elements)} cubes, {len(scene.bb["elements"])-len(scene.elements)} non-cubes, '
          f'{len(scene.groups)} groups, minimum dimension {minimum:.3f} BB')
    print(f'Shield {h:.3f} × {w:.3f} BB = {h/w:.3f}:1')
    print(f'Spear {rise:.3f} BB / wing height {head_h:.3f} BB = {rise/head_h:.2%}')
    print(f'Axe {np.ptp(axe[:,1]):.3f} BB = {np.ptp(axe[:,1])/h:.3f} shield lengths')
    return h/w,rise/head_h

def sheet(scene,ratio,apex):
    # A double row of uncluttered orthographic studies. Each pair in a
    # panel shares a scale, except for the explicitly cropped detail views.
    W,H = 4800,3720
    ink,accent = '#222936','#89683f'
    paper,field,line = '#efece5','#e0e1df','#b6b8b9'
    canvas = Image.new('RGB',(W,H),paper)
    pen = ImageDraw.Draw(canvas)
    fonts = Path('/System/Library/Fonts')
    faces = {'roman':('Supplemental/Baskerville',0),'book':('Supplemental/Baskerville',4),
             'han':('Supplemental/Songti',6),'label':('Avenir Next',2),
             'num':('Avenir Next Condensed',2),'small':('Avenir Next',5)}
    def label(x,y,message,size,face='label',color=ink,anchor='lm'):
        name,ix = faces[face]
        font = ImageFont.truetype(str(fonts/(name+'.ttc')),size,index=ix)
        pen.text((x,y),message,font=font,fill=color,anchor=anchor)
    def rule(a,b,color=line,width=2):
        pen.line((a,b),fill=color,width=width)
    def frame(x,y,r,n,title,info):
        label(x+50,y+65,f'{n:02}',52,'num',accent)
        rule((x+126,y+44),(x+126,y+87),accent)
        label(x+158,y+66,title,52,'book')
        label(x+52,y+131,info,29,'small','#505761')
        rule((x+52,y+177),(r-52,y+177))
    def show(state,rect,*camera,only=None,focus=None,zoom=None,ss=2):
        x,y,w,h=rect
        im = proof(scene,STATE[state],w,h,*camera,only=only,focus=focus,zoom=zoom,ss=ss)
        # Soft paper shadow is restricted to the plate, not the texture.
        shadow = im.getchannel('A').filter(ImageFilter.GaussianBlur(12)).point(lambda a:int(a*.21))
        canvas.paste('#273247',(x+10,y+16,x+w+10,y+h+16),shadow)
        canvas.paste(im,(x,y),im)

    pen.rectangle((0,0,W,209),fill=ink)
    for dx,dy in ((57,76),(39,55),(15,24)):
        pen.line([(109,105-dy),(109+dx,105),(109,105+dy),(109-dx,105),(109,105-dy)],
                 fill='#b99c69',width=5,joint='curve')
    label(213,112,'Promised Abyss',119,'roman',paper)
    label(1127,107,'巨戟龙盾斧',68,'han','#c9b58b')
    label(1810,109,'17    /    GOGMAZIOS     ·     CHARGE BLADE',39,'label','#e1e2df')
    label(3510,109,'W1    /    SIX-COLOUR CLAY',36,'label','#e1e2df')
    for i,color in enumerate(CLAY.values()):
        x=4124+i*100
        pen.rectangle((x,74,x+86,138),color,'#a6a8a7',width=2)

    top,mid = 210,1830
    pen.rectangle((935,top,2075,mid),field)
    pen.rectangle((3655,top,W,mid),field)
    pen.rectangle((913,mid,2425,H),'#d6d9db')
    for x in [935,2075,3655]: rule((x,top),(x,mid))
    for x in [913,2425]: rule((x,mid),(x,H))
    rule((0,mid),(W,mid))
    frame(0,top,935,1,'Sheathed coffin',f'Front  +Z     /     Edge profile     /     Shield  {ratio:.2f} : 1')
    frame(935,top,2075,2,'Sword and shield','Drawn     /     Crescent guard open')
    frame(2075,top,3655,3,'Shield rear','Rear  −Z     /     Five shuttered phials     /     Transverse grip and forearm cuff')
    frame(3655,top,W,4,'Mid-dock','Blade in the dorsal channel     /     Grip folded')
    frame(0,mid,913,5,'Split axe',f'Front  +Z     /     Spear rise  {apex:.2%} of wing height')
    frame(913,mid,2425,6,'Pole-axe','Three-quarter view     /     Cutting edges deployed')
    frame(2425,mid,W,7,'Core and crossguard','Recessed skull and lower seal     /     Blackened iron crescent')
    show(0,(52,416,488,1350),zoom=39.1)
    show(0,(571,416,298,1350),90,0,0,zoom=39.1)
    show(1,(956,413,1100,1362),-23,8,6)
    show(1,(2120,415,570,1356),180,0,0,only='coffin',zoom=44.4)
    show(1,(2735,415,875,1356),-125,17,-15,only='coffin',zoom=44.4)
    show(2,(3683,417,1081,1354),-25,-8,32)
    label(3712,1165,'Folded     /     Rear  −Z',27,'small','#505761')
    rule((3712,1206),(4055,1206))
    show(2,(3702,1235,361,513),172,9,0,focus=(0,-4,-1),zoom=22)
    show(3,(80,2044,753,1618))
    show(3,(954,2054,1432,1614),-27,-5,40)
    show(3,(2477,2054,1258,1605),-13,8,0,focus=(0,-4.55,.85),zoom=77)
    show(1,(3768,2054,978,1605),19,9,-7,only='sword',focus=SWORD+(0,-1.47,0),zoom=91)
    SHEET.parent.mkdir(exist_ok=True)
    canvas.save(SHEET,compress_level=5)

if __name__ == '__main__':
    scene = build()
    sheet(scene,*dimensions(scene))
