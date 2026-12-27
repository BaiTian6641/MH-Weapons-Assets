#!/usr/bin/env python3
"""Calamitous Angel, W1. Run with Python 3 + numpy + Pillow, from any directory.
Y up, +X firing direction, +Z observer side. All positions are in BB units.
The three hold clips are pose bookmarks. No motion curves or PBR in this pass.
"""
import base64
import io
import json
import math as m
from collections import Counter
from pathlib import Path
import sys
import uuid
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / 'Model/Gogmazios_Bow_W1.bbmodel'
SHEET = ROOT / 'Preview/w1_silhouette_sheet.png'
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / '_inputs'))
from preview_bbmodel_fast import BBScene, matrix_zyx, build_camera_basis

MATERIALS = {
    'oiled_iron': '#24272e', 'abyss_indigo': '#1e2a42',
    'cold_dark_steel': '#4b535e', 'tarnished_gold': '#866c3e',
    'charred_leather': '#2a2320', 'furnace_ember': '#c8461d'
}
IRON, BLUE, STEEL, GOLD, HIDE, FIRE = range(6)
IDLE, DRAW, CARRY = 'drawn_idle', 'drawn_full_draw', 'sheathed_folded'
V = lambda *p: np.asarray(p, dtype=float)
Z = lambda a: matrix_zyx(0, 0, a)
Y = lambda a: matrix_zyx(0, a, 0)
X = lambda a: matrix_zyx(a, 0, 0)
unit = lambda a: Z(a)[:,0]
zero = (0., 0., 0.)
uid = lambda s: str(uuid.uuid5(uuid.NAMESPACE_URL, 'Tass/Gogmazios/Bow/W1/' + s))
vec = lambda p: np.round(np.array(p,dtype=float), 9).tolist()


def euler(r):
    return np.degrees((m.atan2(r[2,1], r[2,2]),
                       m.asin(np.clip(-r[2,0], -1., 1.)),
                       m.atan2(r[1,0], r[0,0])))


class Model:
    def __init__(self):
        self.nodes = {}
        self.groups = {}
        self.cubes = []
        self.tree = []
        self.clips = []

    def bone(self, name, parent=None, origin=zero):
        node = dict(uuid=uid(name), isOpen=False, children=[])
        self.nodes[name] = node
        self.groups[name] = dict(name=name, uuid=uid(name), origin=vec(origin),
                                 rotation=[0,0,0], export=True, visibility=True,
                                 color=0, isOpen=False, autouv=0, locked=False)
        (self.tree if parent is None else self.nodes[parent]['children']).append(node)
        return name

    def box(self, bone, name, center, size, mat, rot=0):
        if np.isscalar(rot):
            rot = [0, 0, rot]
        elif np.shape(rot) == (3,3):
            rot = euler(rot)
        half = np.array(size)*.5
        c = np.array(center)
        key = uid(bone+'/'+name)
        # Six shared swatches with a wide inset to prevent bleed in filtered views.
        u,v = (mat%3)*16 + 3, (mat//3)*16 + 3
        faces = {f:dict(uv=[u,v,u+10,v+10],texture=0)
                 for f in ('north','east','south','west','up','down')}
        self.cubes.append({'name':name, 'type':'cube','uuid':key, 'box_uv':False,
                           'from':vec(c-half),'to':vec(c+half),'origin':vec(c),
                           'rotation':vec(rot),'color':mat,'autouv':0,
                           'visibility':True,'export':True,'faces':faces})
        self.nodes[bone]['children'].append(key)

    def pose(self, name, tracks):
        animators = {}
        for bone, channels in tracks.items():
            keys = [dict(channel=ch, time=0, interpolation='linear',
                         uuid=uid(name+'/'+bone+'/'+ch),
                         data_points=[dict(zip('xyz',map(str,vec(vals))))])
                    for ch,vals in channels.items()]
            animators[uid(bone)] = dict(name=bone,type='bone',keyframes=keys)
        self.clips.append(dict(name=name,uuid=uid(name),loop='hold',override=True,
                               length=1, snapping=1,animators=animators))

    def export(self):
        im = Image.new('RGBA',(48,32))
        for i,col in enumerate(MATERIALS.values()):
            x,y = (i%3)*16, (i//3)*16
            im.paste(col,(x,y,x+16,y+16))
        data = io.BytesIO()
        im.save(data,'PNG')
        texture = dict(name='Gogmazios_W1_clay.png',uuid=uid('clay'),id='0',
                       width=48,height=32,uv_width=48,uv_height=32,
                       internal=True,path='',visible=True,render_mode='default',
                       source='data:image/png;base64,'+base64.b64encode(data.getvalue()).decode())
        obj = dict(meta=dict(format_version='5.0',model_format='free',box_uv=False),
                   name='Gogmazios_Bow_W1', model_identifier='gogmazios_bow_w1',
                   resolution=dict(width=48,height=32), elements=self.cubes,
                   outliner=self.tree,groups=list(self.groups.values()),
                   textures=[texture], animations=self.clips)
        MODEL.parent.mkdir(exist_ok=True)
        MODEL.write_text(json.dumps(obj,indent=2), encoding='utf8')


# Two matching wheel sectors, each with seven tangent shoes. The string eye
# sits on the penultimate shoe, leaving a free iron beak beyond the cable.
H, R, START = 7.05, 16.7, 12
EYE_ANGLE = 100
NY, NZ = .95, 1.75
HINGE = lambda s: V(0,s*H,0)
def arc(s, ang, radius=R):
    return HINGE(s) - R*unit(s*START) + radius*unit(s*ang)


def eye(s):
    return arc(s,EYE_ANGLE,13.55) + V(0,0,NZ)


NOCK = V(eye(1)[0], NY, NZ)
SIDES = [(1,'upper'),(-1,'lower')]


def make_limbs(bb):
    for s, side in SIDES:
        limb = bb.bone(side+'_limb', 'bow', HINGE(s))
        joint = bb.bone(side+'_flex',limb,arc(s,60))
        for i in range(7):
            ang = 20+i*16
            a = s*ang
            bone = limb if i<3 else joint
            p = arc(s,ang)
            def shoe(name,dr,dt,size,mat,rz=0,dz=0):
                bb.box(bone, f'{i+1:02d}_{name}', p+Z(a)@V(dr,dt*s,dz),
                       size, mat, a+s*rz)
            # Stagger the depths slightly so a shoe covers the preceding lap.
            w = [3.38,3.13,3.04,2.91,2.82,2.73,2.57][i]
            shoe('wheel_web',-.08,0,(2.26,5.05,w),BLUE)
            shoe('outer_tyre',.83,0,(.85,5.18,w+.22),IRON)
            shoe('inside_lip',-1.02,0,(.47,4.57,w+.11),STEEL)
            shoe('square_nail',-.10,0,(.68,.68,w+.42),STEEL,45)
            if i in (0,2,4,6):
                # Thick socket, inset forged core, inclined cutting cheeks,
                # then a pin-sized, unlit ember cap. The root bites into the tyre.
                L = {0:5.46,2:5.85,4:6.65,6:6.3}[i]
                f = (L-1.05)
                shoe('thorn_socket',1.23,0,(.92,2.73,2.7),IRON)
                shoe('thorn_bolster',1.67,0,(.38,2.32,2.34),STEEL)
                shoe('thorn_root',1.65+f*.135,0,(.36+f*.32,1.65,1.74),IRON)
                shoe('thorn_spine',1.65+f*.41,0,(.64*f,1.0,1.01),IRON)
                shoe('thorn_pike',1.65+f*.78,0,(.41*f,.52,.54),IRON)
                for j in [-1,1]:
                    shoe('thorn_bevel_'+str(j),1.65+.44*f,j*.54,
                         (.917*f,.41,.83),IRON,-j*m.degrees(m.atan(.78/(.917*f))))
                shoe('coal_tip',1.65+f*.991,0,(.57,.37,.39),FIRE)
            if i == 5:
                shoe('string_cleat',-1.82,-.36,(2.1,1.45,2.4),IRON,12)
                shoe('hook_jaw',-2.78,-.08,(1.26,1.48,2.75),IRON,-28)
                shoe('cable_axle',-3.15,0,(.74,.86,4.11),STEEL)
                shoe('hook_head',-3.15,0,(.66,.66,4.48),GOLD,45)
            if i == 6:
                shoe('split_tip',-.2,2.2,(2.92,1.06,3.04),IRON)
                shoe('beak',.36,3.06,(.85,1.8,2.53),STEEL,-10)
                shoe('heel',-1,2.87,(.69,1.37,2.2),IRON,9)
        # Independent carriage slides along the hinge pin on folding.
        bb.box(limb,'tang', HINGE(s)+V(.08,s*.64,0),(3.12,2.91,3.86),IRON,s*18)
        bb.box(limb,'heel_point', HINGE(s)+V(1.39,s*1.34,0),(1.06,2.48,2.41),IRON,s*-30)
        pin = bb.bone(side+'_pin', 'bow', HINGE(s))
        bb.box(pin,'axle', HINGE(s),(1.4,1.4,5.13),STEEL)
        cable = bb.bone(side+'_string','bow',eye(s))
        bb.box(cable,'steel_cable',(NOCK+eye(s))*.5,(.31,abs(NY-eye(s)[1]),.31),STEEL)


def make_cage(bb):
    frame = bb.bone('cage','bow',(-7,0,-.6))
    grip = bb.bone('left_grip',frame,(-15.35,-1,-.56))
    def b(n,x,y,z,w,h,d,mat=IRON,a=0,part=frame):
        bb.box(part,n,(x,y,z),(w,h,d),mat,a)
    # Recessed hand well. The sight and the shaft ride on the near side.
    b('front_post',-6.63,0,-.61,1.47,10.52,2.16)
    b('post_facing',-6.62,0,.45,.94,8.13,.56,BLUE)
    b('leather_core',-15.35,0,-.56,1.52,9.74,1.67,HIDE,0,grip)
    for k in range(4):
        b('binding_'+str(k),-15.35,-2.78+1.67*k,-.56,1.68,.58,1.83,HIDE,12,grip)
    for s,side in SIDES:
        def bar(name,x,y,z,w,h,d,mat=IRON,angle=0):
            b(side+'_'+name,x,s*y,z,w,h,d,mat,s*angle)
        bar('rail', -10.15,5.05,-.56,12.26,1.36,2.16)
        bar('rail_lip',-10.31,5.6,-.56,10.79,.43,2.39,STEEL)
        bar('brace',-4.28,5.9,-.49,7.52,2,2.88,IRON,22)
        bar('gusset',-4.38,5.8,-.42,5.1,.9,3.19,BLUE,22)
        bar('inside_chamfer',-7.88,3.71,-.56,3.49,.88,2.08,IRON,-42)
        bar('corner',-15.35,5,-.56,3.09,2.31,2.98,BLUE)
        bar('end_casting',-16.45,5.17,-.56,1.16,3.13,3.24,IRON,11)
        bar('corner_horn',-16.91,6.95,-.56,.72,1.79,1.91,IRON,16)
        bar('corner_rivet',-15.19,5,-.56,.92,.92,3.41,STEEL,45)
        bar('collar',-15.35,3.73,-.56,2.05,.68,2.04,STEEL)
        bar('clamp',-6.64,4.83,-.52,2.23,2.64,3.43,IRON,-17)
        bar('bolt',-6.64,4.83,-.52,.93,.93,3.94,STEEL,28)
        # Small outer arch with a triangular spur just behind either cheek.
        bar('fork',-.21,4.51,-.64,2.07,5.56,2.62,IRON,17)
        bar('bevel',.72,4.33,-.62,.5,4.32,2.86,STEEL,17)
        bar('spur',-2.67,7.48,-.52,1.51,3.55,2.36,IRON,29)
        bar('spur_end',-3.76,9.29,-.52,.72,1.57,1.53,IRON,36)
        bar('pin_cap',0,H,0,.58,.58,5.92,GOLD)
        bar('arch_claw',-1.31,2.35,-.55,2.35,1.04,1.85,IRON,23)
        bar('arch_fang',-2.29,2.68,-.55,1.38,.58,1.21,STEEL,12)
        bar('minor_claw',-.99,1.03,-.55,1.81,.74,1.88,IRON,14)
        bar('trunnion',0,H,0,3.7,3.67,4.23,IRON,32)
        bar('bearing',0,H,0,2.82,2.82,4.7,BLUE,0)
        bar('hub',0,H,0,2.16,2.16,4.92,STEEL,45)
        bar('pin_wedge',0,H,0,1.07,1.07,5.52,IRON,45)
    b('nose',.49,0,-.66,2.14,5.98,2.52)
    b('nose_rail',1.43,0,-.62,.47,5.24,2.96,STEEL)
    # A real U-channel under the lance, with a crenellated outside cheek.
    rest = bb.bone('toothed_rest', frame,(-6,.4,1.74))
    def detail(n,*args):
        b(n,*args,part=rest)
    detail('shelf',-4.85,-.105,1.35,5.13,1.11,3.01,IRON)
    detail('trough',-4.9,.26,1.7,5.16,.39,1.57,STEEL)
    detail('fence',-4.87,-.08,2.76,5.36,1.06,.54,BLUE)
    for k in range(5):
        detail('fang_'+str(k),-6.94+k*1.045,.59,2.75,.63,1.08+(k%2)*.37,.53,STEEL,-22)
    detail('sight_foot',-6.65,2.83,1.54,1.25,.7,3.47,IRON)
    detail('sight_upright',-6.65,1.49,3.07,.64,3.21,.66,IRON)
    detail('sight_pin',-6.65,2.37,2.02,.47,.79,.49,GOLD)
    detail('sight_bolt',-6.65,2.81,3.43,.57,.57,.47,STEEL,45)


def make_arrow(bb):
    root = bb.bone('lance_arrow',origin=NOCK)
    tail = bb.bone('gold_fletching',root,NOCK)
    shaft = bb.bone('shaft',root,NOCK)
    head = bb.bone('broadhead',root,NOCK+V(40,0,0))
    def a(part,n,x,y,z,l,h,w,mat,ang=0):
        bb.box(part,n,NOCK+V(x,y,z),(l,h,w),mat,ang)
    a(shaft,'lance',20.3,0,0,42.5,1.01,1.02,IRON)
    a(shaft,'raised_ridge',19.82,.05,0,37.3,.4,1.16,BLUE)
    a(shaft,'nock_link',0,0,0,1.47,1.29,1.36,STEEL)
    a(shaft,'nock_lashing',.93,0,0,.64,1.19,1.23,GOLD)
    a(shaft,'socket',37.88,0,0,4.24,1.32,1.33,IRON)
    a(shaft,'band',36.79,0,0,.62,1.68,1.68,STEEL)
    a(shaft,'locking_ring',37.48,0,0,.38,1.48,1.49,GOLD)
    # Flight feathers sweep out behind the string. Two shorter vanes
    # project across the plane of the bow so the tail also reads end-on.
    a(tail,'tail',-3.14,0,0,5.28,.91,.92,IRON)
    a(tail,'tail_cap',-5.93,0,0,.94,.56,.55,GOLD)
    for s,side in SIDES:
        a(tail,side+'_quill',-2.79,s*.67,0,4.81,.79,.75,IRON,-s*10)
        a(tail,side+'_flight',-2.62,s*1.13,0,4.76,.85,.54,GOLD,-s*19)
        a(tail,side+'_barb',-3.07,s*1.76,0,2.83,.62,.42,GOLD,-s*29)
        a(tail,side+'_notch',-4.34,s*1.02,0,1.87,.56,.69,GOLD,-s*15)
        a(tail,side+'_rudder',-2.95,0,s*.75,4.56,.49,1.03,GOLD,(0,s*14,0))
        a(tail,side+'_flue',-3.45,0,s*1.31,2.96,.41,.57,IRON,(0,s*26,0))
        a(head,side+'_shoulder',40.67,s*1.29,0,4.45,1.05,1.16,IRON,s*21)
        a(head,side+'_lug',39.72,s*1.44,0,2.77,.58,.79,STEEL,s*33)
        a(head,side+'_barb',41.04,s*2,0,3.16,.6,.76,IRON,s*10)
        a(head,side+'_edge',48.67,s*1.21,0,14.61,.53,.93,STEEL,-s*9.5)
        a(head,side+'_chisel',44.77,s*1.23,0,6.13,.56,1.54,IRON,-s*9.5)
        a(head,side+'_hook',40.23,s*2.12,0,3.86,.59,.81,IRON,s*11)
        a(head,side+'_blade',47.62,s*.89,0,11.35,.88,1.05,IRON,-s*8.7)
        a(head,side+'_facet',45.69,s*.66,0,8.17,.93,1.48,BLUE,-s*7.5)
    a(head,'forte',42.74,0,0,6.62,2.51,1.65,IRON)
    a(head,'raised_spine',44.64,0,0,9.11,1.23,1.81,IRON)
    a(head,'shaft_rib',45.35,0,0,9.67,.44,2.06,STEEL)
    a(head,'lock',40.56,0,0,1.33,1.33,2.18,IRON,45)
    a(head,'peen',40.56,0,0,.61,.61,2.34,GOLD,45)
    a(head,'point',50.47,0,0,7.11,.84,1.22,IRON)
    a(head,'piercer',54.90,0,0,2.97,.32,.37,IRON)


# The hip socket is an independent mount. The opening is local +Y.
HIP = V(-40.45,-14.65,-8)
LEAN = Z(101) @ X(6)


def make_quiver(bb):
    q = bb.bone('hip_quiver',origin=HIP)
    shell = bb.bone('barrel',q,HIP)
    belt = bb.bone('suspension',q,HIP)
    def piece(bone,n,center,dims,col,r=np.eye(3)):
        bb.box(bone,n,HIP+LEAN@center,dims,col,LEAN@r)
    # Octagonal hollow body. The stave ends sit inside the hoops.
    for k in range(8):
        orient = Y(45*k)
        def radial(n,r,y,w,h,d,col,angle=0):
            piece(shell,f'{k+1:02d}_'+n,orient@V(0,y,r),(w,h,d),col,
                  orient@Z(angle))
        radial('stave',3.27,-1.95,3.01,15.66,.73,BLUE)
        radial('flute',3.65,-2.11,.59,11.51,.42,IRON)
        radial('mouth',3.49,5.18,3.46,2.28,1.28,IRON)
        radial('bead',3.56,6.19,3.54,.54,1.41,STEEL)
        radial('hoop',3.38,-8.79,3.39,2.05,1.29,IRON)
        radial('foot',3.36,-9.82,3.42,.49,1.36,STEEL)
        radial('hoop_bolt',4.00,-8.72,.75,.75,.41,STEEL,45)
        radial('stud_socket',4.09,5.05,1.36,1.36,.59,STEEL,45)
        radial('stud',4.63,5.05,1.07,1.07,1.04,IRON,45)
        radial('stud_point',5.31,5.05,.67,.67,.99,IRON,45)
        radial('stud_tip',5.87,5.05,.34,.34,.65,IRON,45)
        radial('girdle',3.67,1.57,3.27,1.38,.52,HIDE)
    piece(shell,'bottom',(0,-9.8,0),(6.13,1.53,6.13),IRON)
    piece(shell,'bottom_wings',(0,-9.77,0),(6.15,1.42,6.15),IRON,Y(45))
    piece(shell,'heel_boss',(0,-10.59,0),(4.21,.81,4.21),BLUE,Y(45))
    piece(shell,'lining',(0,2.7,0),(5.93,1.86,5.93),HIDE,Y(45))
    piece(belt,'strap_bridge',(0,-.79,-4.32),(2.44,7.48,1.33),HIDE)
    for s,n in SIDES:
        piece(belt,n+'_loop',(0,-1+s*2.43,-5),(2.08,1.22,2.16),IRON)
        piece(belt,n+'_pin',(0,-1+s*2.43,-5.54),(2.57,.81,.89),STEEL)
    piece(belt,'retainer',(0,-1,-6.01),(2.12,6.02,.63),IRON)
    piece(belt,'belt_plate',(0,1.6,3.98),(2.22,2.27,.53),IRON,Z(45))
    piece(belt,'plate_rivet',(0,1.6,4.27),(1.13,1.15,.49),GOLD,Z(45))
    # Four cut-off reserve lances. Their feet are planted in the recessed plug.
    fan = [(-1.41,-.63,21,-6,15.93),(.56,-1.35,-6.1,-7,17.29),
           (-.51,1.37,6.3,7,16.96),(1.46,.51,-21,6,15.84)]
    for k,(x,z,splay,rake,height) in enumerate(fan):
        base=V(x,3.1,z)
        r=Z(splay)@X(rake)@Y([20,-17,-20,21][k])
        stem=bb.bone('reserve_%02d'%(k+1),q,HIP+LEAN@base)
        def end(n,y,sz,col,x=0,z=0,turn=np.eye(3)):
            piece(stem,n,base+r@V(x,y-3.1,z),sz,col,r@turn)
        end('shaft',(height+2.35)/2,(.86,height-2.35,.88),IRON)
        end('collar',height-5.45,(1.15,.62,1.17),STEEL)
        end('nock',height,(.68,.81,.65),GOLD)
        for t,suffix in SIDES:
            end('quill_'+suffix,height-2.37,(.68,4.52,.61),IRON,t*.56,0,Z(-t*8))
            end('flight_'+suffix,height-2.32,(.68,4.23,.55),GOLD,t*.85,0,Z(-t*14))
            end('barb_'+suffix,height-1.0,(.44,2.14,.39),GOLD,t*1.28,0,Z(-t*28))
            end('vane_'+suffix,height-2.35,(.46,3.79,.7),IRON,0,t*.61,X(12*t))
            end('vane_end_'+suffix,height-1.38,(.47,3.32,.64),GOLD,0,t*1.03,X(15*t))


def hook_position(s,turn,bend,slide,cant=0):
    h = HINGE(s)
    j = arc(s,60)
    return h + slide + X(cant)@Z(s*turn)@(j-h+Z(s*bend)@(eye(s)-j))


def bookmark(bb,name):
    fold = name==CARRY
    drawn = name==DRAW
    pull = V(-32.1,NY,NZ) if drawn else NOCK
    # Fold on opposite cheeks of the same extended axle. Turn the pack
    # so its two knuckles are readable from directly behind the hunter.
    carrier = Y(90) if fold else np.eye(3)
    pose = {'bow':dict(rotation=euler(carrier))}
    for s,side in SIDES:
        slide = V(0,0,s*4.18 if fold else 0)
        turn = 91 if fold else 0
        bend = 20 if fold else (4 if drawn else 0)
        length = np.linalg.norm(NOCK-eye(s))
        if drawn:
            # Fixed free length. The rest is above centre so solve the two
            # elastic limbs independently instead of mirroring the angles.
            lo,hi = 0.,28.
            for _ in range(45):
                turn=(lo+hi)*.5
                if np.linalg.norm(pull-hook_position(s,turn,bend,slide)) > length:
                    lo=turn
                else:
                    hi=turn
        # Close the two tips toward the back centreline after the
        # tang clears the hub. The axle slides rigidly in the bearing.
        cant=5 if fold else 0
        pose[side+'_limb']=dict(position=slide,rotation=euler(X(cant)@Z(s*turn)))
        pose[side+'_flex']=dict(rotation=(0,0,s*bend))
        pose[side+'_pin']=dict(position=slide*.89)
        # Use the hook as pivot. Rotate the local Y axis to the target
        # vector and reel the cable onto the axle only in the carry pose.
        hook = hook_position(s,turn,bend,slide,cant)
        target = V(-6.63,0,-.52) if fold else pull
        ray = -s*(target-hook)
        norm = np.linalg.norm(ray)
        angle = np.degrees([m.asin(ray[2]/norm),0,m.atan2(-ray[0],ray[1])])
        pose[side+'_string']=dict(position=hook-eye(s),rotation=angle,
                                   scale=(1,norm/length if fold else 1,1))
    pose['lance_arrow']=dict(position=pull-NOCK,scale=(1,1,1))
    if fold:
        socket = V(-15.95,-8.0,9)
        pose['hip_quiver']=dict(position=socket-HIP,rotation=euler(Y(23)@Z(28)@X(3)@Y(4)@LEAN.T))
        pose['lance_arrow']=dict(position=socket-NOCK,scale=zero)
    else:
        pose['hip_quiver']=dict(position=zero,rotation=zero)
    bb.pose(name,pose)


def sculpt():
    bb=Model()
    bb.bone('bow')
    make_limbs(bb)
    make_cage(bb)
    make_arrow(bb)
    make_quiver(bb)
    for name in (IDLE,DRAW,CARRY):
        bookmark(bb,name)
    bb.export()


def select(sc, pose, *names):
    """Isolate branches without losing any transforms on their way to the root."""
    tree = sc.bb['outliner']
    def keep(nodes):
        result = []
        for n in nodes:
            if isinstance(n,str):
                continue
            if sc.groups[n['uuid']]['name'] in names:
                result.append(n)
            else:
                kids=keep(n['children'])
                if kids:
                    result.append(dict(n,children=kids))
        return result
    if names:
        sc.bb['outliner'] = keep(tree)
    try:
        return sc.collect_quads(pose)
    finally:
        sc.bb['outliner']=tree


def inspect_model(sc):
    ids = {g['uuid']:g['name'] for g in sc.groups.values()}
    def leaves(nodes):
        for n in nodes:
            if isinstance(n,str):
                yield n
            else:
                yield from leaves(n['children'])
    parts = {ids[n['uuid']]:list(leaves(n['children'])) for n in sc.bb['outliner']}
    assert Counter(leaves(sc.bb['outliner'])) == Counter(list(sc.elements))
    data = sc.bb['elements']
    dims = np.array([e['to'] for e in data])-np.array([e['from'] for e in data])
    atlas = sc.textures[0]['arr'][:,:,:3]
    palette = {tuple(bytes.fromhex(c[1:])) for c in MATERIALS.values()}
    assert {tuple(c) for c in atlas.reshape(-1,3)} == palette
    print('Parts', {n:len(v) for n,v in parts.items()})
    print('Cubes',len(data),'minimum BB',round(dims.min(),5))
    assert all(e['type']=='cube' for e in data) and 340<=len(data)<=415
    assert dims.min()>=.28
    heights = {}
    for pose in (IDLE,DRAW,CARRY):
        _,p = select(sc,pose,'bow')
        heights[pose]=np.ptp(p,axis=0)[1]
        # Read the actual vertices from the file. The two Y ends are the
        # hook and the common nock. Cross-check the seated axle and collar.
        tips = []
        for s,side in SIDES:
            _,p = select(sc,pose,side+'_string')
            cable=p.reshape(8,3)
            ends = [cable[[0,1,4,5]].mean(0),cable[[2,3,6,7]].mean(0)]
            tips.append(ends[(1-s)//2])
            _,shoes = select(sc,pose,side+'_flex')
            ids_in_flex=list(leaves(sc.nodes_by_name[side+'_flex']['children']))
            idx=next(i for i,k in enumerate(ids_in_flex)
                     if sc.elements[k]['name'].endswith('cable_axle'))
            axle = shoes.reshape(-1,8,3)[idx]
            # Eye is 1.75 BB along the through-pin, measured in the limb frame.
            point=axle.mean(0)+NZ*(axle[4]-axle[0])/np.linalg.norm(axle[4]-axle[0])
            assert np.linalg.norm(ends[(1+s)//2]-point)<1e-6
        assert np.linalg.norm(tips[0]-tips[1])<1e-6
        if pose!=CARRY:
            _,arrow=select(sc,pose,'shaft')
            idx=next(i for i,k in enumerate(leaves(sc.nodes_by_name['shaft']['children']))
                     if sc.elements[k]['name']=='nock_link')
            assert np.linalg.norm(tips[0]-arrow.reshape(-1,8,3)[idx].mean(0))<1e-6
        print(pose, 'height %.4f BB'%heights[pose],'string joint',np.round(tips[0],4))
    print('Fold / idle %.2f%%'%(100*heights[CARRY]/heights[IDLE]))
    return heights


# Orthographic clay renderer. Geometry, materials and animation all come back
# from the serialized file via the project's BBScene. No painted light or maps.
def normal(v):
    return v/np.linalg.norm(v)


def plate(sc,pose,names,view,size,roll=0,margin=1.06,aa=1.35,turn=None):
    quads,pts=select(sc,pose,*names)
    camera=np.stack(build_camera_basis(normal(V(*view))))
    if turn is not None:
        camera=camera@turn
    cam=Z(roll)@camera
    points=pts@cam.T
    mid=(points.min(0)+points.max(0))/2
    w,h=[round(v*aa) for v in size]
    scale=min(w/np.ptp(points[:,0]),h/np.ptp(points[:,1]))/margin
    atlas=sc.textures[0]['arr']
    depth=np.full((h,w),-1e6,np.float32)
    index=np.zeros((h,w),np.int32)
    # A visible cube face is a parallelogram in this projection. Solve
    # its two local parameters, retaining the closest surface per sample.
    normals=[(0.,0.,1.)]
    colors=[(0.,0.,0.)]
    for vertices,texcoord,_ in quads:
        v=(vertices@cam.T-mid)*scale
        du,dv=v[1]-v[0],v[3]-v[0]
        n=np.cross(du,dv)
        if n[2] <= 1.e-6:
            continue
        v[:,0]+=w/2-.5
        v[:,1]+=h/2-.5
        x,y=np.ceil(v[:,:2].min(0)).astype(int)
        ex,ey=np.floor(v[:,:2].max(0)).astype(int)+1
        if x>=ex or y>=ey:
            continue
        v0=v[0]
        xx=np.arange(x,ex,dtype=np.float32)-float(v0[0])
        yy=np.arange(y,ey,dtype=np.float32)[:,None]-float(v0[1])
        u=xx*float(dv[1]/n[2])-yy*float(dv[0]/n[2])
        v=yy*float(du[0]/n[2])-xx*float(du[1]/n[2])
        z=float(v0[2])+u*float(du[2])+v*float(dv[2])
        d=depth[y:ey,x:ex]
        hit=(u>=-1e-6)&(u<=1.000001)&(v>=-1e-6)&(v<=1.000001)&(z>=d)
        d[hit]=z[hit]
        index[y:ey,x:ex][hit]=len(normals)
        normals.append(normal(n))
        tx,ty=map(int,np.mean(texcoord,axis=0))
        colors.append(atlas[ty,tx,:3])
    ns=np.asarray(normals,np.float32)
    base=np.asarray(colors,np.float32)
    key=np.maximum(0,ns@normal(V(-.52,.83,.60)))[:,None]
    fill=np.maximum(0,ns@normal(V(.85,.22,.25)))[:,None]
    rim=np.maximum(0,ns@normal(V(.18,.85,-.48)))[:,None]
    light=.62+key*.94+fill*.51+rim*.61
    tint=(base*light + key*V(6,6,6) + rim*V(7,8,10)).astype(np.float32)
    # Restrained contact shade at actual depth breaks. Subtract the slope
    # of each planar face to keep uninterrupted clay surfaces plain.
    y,x=np.nonzero(index)
    ids=index[y,x]
    z=depth[y,x]
    nx,ny,nz=ns[ids].T
    shade=np.ones(len(ids),np.float32)
    edge=np.zeros(len(ids),np.float32)
    for ring,(rad,k) in enumerate(((.09,.23),(.32,.22),(.87,.14))):
        r=max(2,round(scale*rad))
        for ang in range(0,360,45):
            dx,dy=np.round(unit(ang+ring*17)[:2]*r).astype(int)
            zz=depth[(y+dy).clip(0,h-1),(x+dx).clip(0,w-1)]
            dz=zz-z
            offset=dz*nz+dx*nx+dy*ny
            shade-=np.where((offset>.18*r)&(dz>-.4*r)&(dz<scale*3.0),
                            (k/5)*np.minimum(1,offset/r),0)
    r=max(1,round(.033*scale))
    for dx,dy,weight in [(-r,r,1.),(0,r,.74),(r,0,.39)]:
        zz=depth[(y+dy).clip(0,h-1),(x+dx).clip(0,w-1)]
        edge=np.maximum(edge,weight*((zz-z)*nz+dx*nx+dy*ny<-.53*r))
    pixels=tint[ids]*shade[:,None]+edge[:,None]*V(11,12,13)
    img=np.zeros((h,w,4),np.uint8)
    img[y,x,:3]=np.clip(pixels,0,255).astype('uint8')
    img[y,x,3]=255
    return Image.fromarray(img[::-1]).resize(size,Image.Resampling.LANCZOS)


def load_scene():
    scene=BBScene(MODEL)
    scene.nodes_by_name={}
    def visit(nodes):
        for n in nodes:
            if isinstance(n,dict):
                scene.nodes_by_name[scene.groups[n['uuid']]['name']]=n
                visit(n['children'])
    visit(scene.bb['outliner'])
    return scene


# Plate layout. The title, legends and dividers are outside the model.
PAPER='#deddd6'
INK='#20242c'
RUST='#934429'
RULE='#afafa8'
MUTED='#555b60'
GILT='#d2ae73'
PALE='#f0eae0'
FONT_DIR=Path('/System/Library/Fonts')
FONTS={'title':('Supplemental/Georgia.ttf',0),'chinese':('STHeiti Medium.ttc',0),
       'sub':('Avenir Next.ttc',2),'label':('Avenir Next.ttc',0),
       'serial':('Supplemental/DIN Condensed Bold.ttf',0),
       'fine':('Menlo.ttc',0)}


def font(kind,px):
    path,index=FONTS[kind]
    if (FONT_DIR/path).exists():
        return ImageFont.truetype(str(FONT_DIR/path),px,index=index)
    for f in ['DejaVuSerif.ttf' if kind=='title' else 'DejaVuSans.ttf','Arial.ttf']:
        try:
            return ImageFont.truetype(f,px)
        except OSError:
            pass
    return ImageFont.load_default()


class Layout:
    def __init__(self,scene,w,h):
        self.scene=scene
        self.image=Image.new('RGB',(w,h),PAPER)
        self.d=ImageDraw.Draw(self.image)
        self.w,self.h=w,h

    def line(self,x,y,u,v,color=RULE,width=3):
        self.d.line((x,y,u,v),fill=color,width=width)

    def words(self,x,y,t,kind,px,color=INK,anchor='lm'):
        f=font(kind,px)
        self.d.text((x,y),t,fill=color,font=f,anchor=anchor)

    def view(self,rect,pose,names,view=(0,0,1),**kw):
        left,top,right,bottom=rect
        im=plate(self.scene,pose,names,view,(right-left,bottom-top),**kw)
        self.image.paste(im,(left,top),im)

    def heading(self,x,y,number,title,note=None):
        self.words(x,y+5,number,'serial',73,RUST)
        self.words(x+104,y,title,'label',51)
        if note:
            self.words(x+104,y+66,note,'sub',36,MUTED)

    def crest(self,x,y):
        # A miniature wheel and lance for the armory folio.
        for r in (61,75):
            for start in (-86,94):
                self.d.arc((x-r,y-r,x+r,y+r),start,start+139,GILT,5)
        for a in (-69,-37,-5,27,111,143,175,207):
            c,s=unit(a)[:2]
            self.d.polygon([(x+c*75-s*8,y+s*75+c*8),(x+c*99,y+s*99),
                            (x+c*75+s*8,y+s*75-c*8)],GILT)
        self.line(x-87,y+74,x+71,y-67,GILT,6)
        self.d.polygon([(x+27,y-46),(x+95,y-84),(x+54,y-22),(x+26,y-20)],GILT)
        self.d.polygon([(x-14,y),(x,y-14),(x+14,y),(x,y+14)],PALE)

    def save(self,path):
        path.parent.mkdir(exist_ok=True)
        self.image.save(path,compress_level=5)


def main_plate(sc,heights):
    p=Layout(sc,5600,3350)
    p.d.rectangle((0,0,p.w,276),INK)
    p.crest(175,136)
    p.words(348,121,'Calamitous Angel','title',139,PALE)
    p.line(1512,79,1512,191,'#585b60',3)
    if (FONT_DIR/FONTS['chinese'][0]).exists():
        p.words(1575,133,'巨 戟 龙 弓','chinese',81,GILT)
    p.words(5510,92,'ELDER DRAGON ARMORY     /     XII','label',49,GILT,'rm')
    p.words(5510,178,'19    GOGMAZIOS    /    BOW                          W1    SILHOUETTE','sub',46,PALE,'rm')
    p.line(0,276,5600,276,'#b99662',6)
    y0,divide,foot=337,1845,3178
    for x in (1960,3790,4210):
        p.line(x,y0,x,divide-49)
    p.line(74,divide,5526,divide)
    for x in (1530,4150):
        p.line(x,divide+49,x,foot-47)
    p.heading(86,385,'01','DRAWN IDLE','Side profile   /   +Z     ·     Straight string and hip quiver')
    p.heading(2020,385,'02','FULL DRAW','Three-quarter profile     ·     Flexed limbs and nocked lance')
    p.heading(3847,385,'03','EDGE','Front   /   +X')
    p.heading(4270,385,'04','SHEATHED','Folded limbs and hip quiver   /   Back carry')
    p.heading(86,1950,'05','CAGE RISER','Leather grip, toothed rest and hinge pins')
    p.heading(1590,1950,'06','WHEEL AND LANCE','Riveted rim, radial spikes, broadhead and fletching')
    p.heading(4210,1950,'07','HIP QUIVER','Studded hoops and four reserve lances')

    p.view((63,498,1924,1763),IDLE,[],margin=1.035)
    p.view((1970,494,3775,1808),DRAW,['bow','lance_arrow'],(-.50,.29,1),
           roll=-10,margin=1.038)
    p.view((3810,520,4190,1784),IDLE,['bow','lance_arrow'],(1,0,0),margin=1.055)
    p.view((4224,505,5559,1777),CARRY,[],(.344,.108,1),roll=-6,margin=1.045)
    p.view((79,2049,1477,3140),IDLE,['cage','upper_pin','lower_pin'],(.29,.265,1),
           roll=-3,margin=1.067)
    p.view((1562,2072,3020,3108),IDLE,['upper_limb'],(-.19,.39,1),
           roll=14,margin=1.05)
    p.view((3137,2080,4027,2568),IDLE,['gold_fletching'],(-.38,.32,1),
           roll=13,margin=1.12)
    p.view((3050,2580,4120,3120),IDLE,['broadhead'],(.24,.41,1),
           roll=14,margin=1.064)
    p.view((4184,2055,5550,3143),IDLE,['hip_quiver'],
           turn=Z(42)@X(19)@Y(4)@LEAN.T,margin=1.036)

    p.line(74,foot,5526,foot)
    x=90
    for material,col in MATERIALS.items():
        text=material.replace('_',' ').upper()
        p.d.rectangle((x,foot+66,x+80,foot+107),col)
        p.words(x+106,foot+87,text,'sub',34)
        x+=int(font('sub',34).getlength(text))+182
    p.words(5505,foot+86,'BOW HEIGHT      %.2f BB    /    %.2f BB FOLDED'%(heights[IDLE],heights[CARRY]),
            'fine',38,MUTED,'rm')
    p.save(SHEET)


def reverse_plate(sc):
    p=Layout(sc,3840,1830)
    p.d.rectangle((0,0,p.w,176),INK)
    p.words(73,79,'Calamitous Angel','title',84,PALE)
    p.words(3770,88,'GOGMAZIOS    /    BOW         W1    REVERSE VIEWS','sub',39,GILT,'rm')
    for x in (1468,2870):
        p.line(x,229,x,1759)
    p.heading(68,284,'A','REAR','Idle   /   −Z')
    p.heading(1529,284,'B','REAR THREE-QUARTER','Full draw   /   Sight window and string')
    p.heading(2931,284,'C','FOLDED','Side   /   Nested wheel limbs')
    p.view((28,395,1449,1777),IDLE,['bow','lance_arrow'],(0,0,-1))
    p.view((1499,403,2840,1766),DRAW,['bow','lance_arrow'],(.79,.34,-1),roll=7)
    p.view((2900,395,3783,1795),CARRY,['bow'],(1,.09,.31))
    p.save(SHEET.with_name('w1_reverse_views.png'))


def main():
    sculpt()
    scene=load_scene()
    heights=inspect_model(scene)
    main_plate(scene,heights)
    reverse_plate(scene)


if __name__=='__main__':
    main()
