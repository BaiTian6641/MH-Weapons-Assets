#!/usr/bin/env python3
"""Onyx Choros • W1. Run with /usr/bin/python3 on this Mac (NumPy, Pillow).
Only the Free project and its plate are written. All distances are BB units.
The single embedded palette is shared across faces. No final texture maps.
"""
from pathlib import Path
import base64
from collections import Counter
from io import BytesIO
import json
from math import atan2, cos, degrees, radians, sin, tan
import sys
import uuid

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "_inputs"))
sys.dont_write_bytecode = True
from preview_bbmodel_fast import BBScene, matrix_zyx as rot

MODEL = HERE / "Model/Gogmazios_HH_W1.bbmodel"
PLATE = HERE / "Preview/w1_silhouette_sheet.png"
SWATCH = dict(oiled_iron="#262930", abyss_indigo="#202b44",
              tarnished_gold="#8b7040", charred_leather="#2d2623",
              furnace_ember="#cf4a1c", forged_dark_bronze="#3f3834")
FE, BLUE, AU, HIDE, FIRE, BR = range(6)
CARRY, REST, PLAY = "sheathed_folded", "drawn_closed", "playing_open"
SPLAY = 28
ZERO = (0, 0, 0)
X,Y,Z = np.eye(3)
vec = lambda p: np.asarray(p, dtype=float)


def unit(v):
    return vec(v) / np.linalg.norm(v)


def euler(m):
    # Blockbench Free 5.0 stores Rz Ry Rx.
    pitch = atan2(-m[2,0], np.hypot(m[0,0],m[1,0]))
    if abs(cos(pitch)) < 1.e-7:
        return degrees(atan2(-m[1,2],m[1,1])), degrees(pitch), 0.
    return degrees(atan2(m[2,1],m[2,2])), degrees(pitch), degrees(atan2(m[1,0],m[0,0]))


def tidy(v):
    return [round(float(x), 6) for x in v]


def uid(name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "onyx.choros/w1/"+name))


def swatch_rect(i):
    x, y = 16*(i%3), 16*(i//3)
    return [x+3, y+3, x+13, y+13]


def atlas():
    img = Image.new("RGB", (48,32))
    for i, hex_color in enumerate(SWATCH.values()):
        x,y,_,_ = swatch_rect(i)
        img.paste(hex_color, (x-3,y-3,x+13,y+13))
    b = BytesIO()
    img.save(b, "PNG")
    return dict(name="Onyx_clay_W1.png", uuid=uid("clay"), id="0", internal=True,
                path="", visible=True, file_format="png", width=48, height=32,
                uv_width=48, uv_height=32, source="data:image/png;base64,"+
                base64.b64encode(b.getvalue()).decode())


class Sculpt:
    def __init__(self):
        self.parts, self.groups, self.tree, self.nodes = [], [], [], {}
        self.counts = Counter()

    def bone(self, name, parent=None, at=ZERO):
        self.groups.append(dict(name=name, uuid=uid(name), origin=tidy(at),
                                rotation=ZERO, isOpen=parent is None))
        self.nodes[name] = []
        (self.tree if parent is None else self.nodes[parent]).append(
            dict(uuid=uid(name), children=self.nodes[name]))
        return name

    def box(self, g, name, pos, dims, mat=FE, angles=ZERO):
        self.counts[g] += 1
        key = uid(f"{g}/{name}/{self.counts[g]}")
        p, r = vec(pos), vec(dims)*.5
        if np.ndim(angles) == 2:
            angles = euler(angles)
        faces = {side:dict(texture=0, uv=swatch_rect(mat)) for side in
                 ("north","south","up","down","east","west")}
        self.parts.append({"name":name, "type":"cube", "uuid":key, "origin":tidy(p),
                           "from":tidy(p-r), "to":tidy(p+r), "rotation":tidy(angles),
                           "color":mat, "box_uv":False, "autouv":0, "faces":faces})
        self.nodes[g].append(key)

    def bar(self, g, name, a, b, w, d, mat=FE, normal=Z, lap=.12, roll=0):
        # A local Y spar is clocked about its long axis against a reference normal.
        y = unit(vec(b)-vec(a))
        x = unit(np.cross(y, normal))
        m = np.column_stack((x, y, np.cross(x,y))) @ rot(0,roll,0)
        self.box(g,name,(vec(a)+b)/2,(w,np.linalg.norm(vec(b)-a)+lap,d),mat,m)

    def pose(self, name):
        k = SPLAY if name == PLAY else 0
        h = 174 if name == CARRY else 0
        tracks = dict(drum_left_half=(0,0,k), drum_right_half=(0,0,-k),
                      upper_knuckle=(h,0,0), lower_knuckle=(-h,0,0))
        anim = {}
        for g, a in tracks.items():
            point = dict(zip("xyz",map(str,a)))
            frame = dict(channel="rotation",uuid=uid(name+"/"+g),time=0.,
                         interpolation="linear",data_points=[point])
            anim[uid(g)] = dict(type="bone", name=g,keyframes=[frame])
        return dict(name=name, uuid=uid(name), length=1., loop="hold", snapping=1,
                    override=True, animators=anim)

    def export(self):
        data = dict(meta=dict(format_version="5.0",model_format="free",box_uv=False),
                    name="Gogmazios_HH_W1", model_identifier="onyx_choros_w1",
                    resolution=dict(width=48,height=32),elements=self.parts,groups=self.groups,
                    outliner=self.tree, textures=[atlas()],
                    animations=[self.pose(n) for n in (CARRY,REST,PLAY)])
        MODEL.parent.mkdir(exist_ok=True)
        MODEL.write_text(json.dumps(data,ensure_ascii=False,separators=(",",":"))+"\n")
        print(dict(self.counts))
        minimum = min(min(vec(c["to"])-c["from"]) for c in self.parts)
        print(f"{len(self.parts)} cubes, minimum {minimum:.3f} BB, +/-{SPLAY} deg")


def chain(s, g, a, b, surface, thickness=.43, width=1.57):
    """Solid square-stock link. Both end returns are set inside the side rails."""
    y = unit(vec(b)-vec(a))
    x = unit(np.cross(y,surface))
    m = np.column_stack((x,y,np.cross(x,y)))
    c = .5*(vec(a)+vec(b))
    length = np.linalg.norm(vec(b)-a)
    for hand in (-1,1):
        s.box(g,"link rail",c+hand*x*(width-thickness)*.5,
              (thickness,length,thickness*1.2),BR,m)
        s.box(g,"link return",c+hand*y*(length-thickness)*.5,
              (width-thickness*1.8,thickness,thickness*1.27),BR,m)


def shells(s):
    # The two open-backed cages share the heel yoke. Each has six real facets.
    # The split runs through the two valleys on the +/- Z meridians.
    def radius(y):
        return 6.38+.085*(y-9.65)
    for sign, side in [(-1,"left"),(1,"right")]:
        pivot = (5.65*sign,8.92,-3.05)
        shell = s.bone("drum_"+side+"_half","censer",pivot)
        armor = s.bone("strakes_"+side,shell,pivot)
        hoops = s.bone("girths_"+side,shell,pivot)
        for i in range(6):
            az = sign*(15+30*i)
            m = rot(0,az,0)
            n = m @ Z
            s.box(armor,"fluted stave",n*(radius(19.25)-1.09)+Y*19.25,
                  (2.51,20.63,1.30),BLUE,m@rot(4.85,0,0))
            for j,(y,h) in enumerate([(9.65,1.48),(13.58,2.08),(18.98,2.32),
                                       (24.37,2.08),(29.58,2.37)]):
                r = radius(y)
                length = 2*r*tan(radians(15))
                s.box(hoops,"foot hoop" if j==0 else "black iron girdle",
                      n*(r-.65)+Y*y,(length,h,1.30),FE,m)
                if j:
                    size = 1.67 if j!=4 else 1.87
                    s.box(hoops,"square rivet",n*(r+.34)+Y*y,(size,size,1.03),
                          BR,m@rot(0,0,sign*(17 if i%2 else -17)))
        for f in (-1,1):
            s.box(armor,"lock stile",(.343*sign,19.6,7.10*f),(.62,21.8,1.02),
                  FE,rot(f*4.85,0,0)@rot(0,sign*f*5,0))
        # Shallow end grating sunk below the lip. The staves remain open-sided.
        for i,depth in enumerate((14.15,13.4,11.5,7.65)):
            s.box(armor,"crown grille",((.87+i*1.93)*sign,29.67,0),
                  (1.46,1.23,depth),BLUE if i%2 else FE)
        hinge = s.bone("hinge_"+side,shell,pivot)
        s.box(hinge,"cast cheek",(sign*5.82,10.47,0),(2.24,4.28,3.22),FE,(0,0,-sign*7))
        s.box(hinge,"axle barrel",(sign*5.65,8.92,0),(2.33,2.33,6.34),BR,(0,0,45))
        for f in (-1,1):
            s.box(hinge,"pivot boss",(sign*5.65,8.92,3.36*f),(1.84,1.84,.73),FE,(0,0,14*sign))
            s.box(hinge,"keeper",(sign*5.65,8.92,3.81*f),(1.04,1.04,.46),AU,(0,0,45))
        s.box(hinge,"strap bridge",(7.70*sign,21.48,0),(1.45,6.2,1.84),FE,(0,0,-sign*4.85))
        for y in (19.1,24.18):
            s.box(hinge,"pin barrel",((radius(y)+.56)*sign,y,0),(1.74,1.68,3.32),BR,
                  (0,0,sign*12))
        chainbone = s.bone("shoulder_chain_"+side,shell,pivot)
        # A taut diagonal following the change in radius and azimuth.
        def along(t, outer=0):
            y = 9.58+t*9.58
            a = radians((10+51*t)*sign)
            n = vec((sin(a),0,cos(a)))
            return n*(radius(y)+.25+outer)+Y*y, n
        for i in range(3):
            a,_ = along((i+.115)/3,-.16)
            b,_ = along((i+.885)/3,-.16)
            _,surface = along((i+.5)/3)
            chain(s,chainbone,a,b,surface,.53,1.89)
        for i in range(4):
            a,n = along((i-.216)/3)
            b,_ = along((i+.216)/3)
            s.bar(chainbone,"turned shackle",a,b,.75,1.49,FE,n,roll=14*sign)
        for t in (0,1):
            pt,n = along(t,-.25)
            s.box(chainbone,"anchor lug",pt,(1.36,1.44,1.49),BR,(0,sign*(10+51*t),0))


def hearth(s):
    g = s.bone("acoustic_chamber","censer",(0,8,0))
    B = s.box
    B(g,"hollow stock",(0,5.8,0),(6.3,5.7,5.9),BLUE)
    B(g,"anvil",(0,7.92,0),(11.32,1.95,4.4),FE)
    for a in (0,45,90,135,180,225,270,315):
        m = rot(0,a,0)
        B(g,"sloped shoulder",m@vec((0,7.61,4.12)),(2.31,4.49,1.35),
          BLUE,m@rot(52,0,0))
    # Recessed coal bed inside the cage. A vaulted back and splayed cheeks
    # give the paired lancets and their fire a real wall thickness in profile.
    B(g,"sounding board",(0,15.08,-2.21),(6.3,12.85,1.76),FE)
    B(g,"hearth",(0,10.07,0),(8.52,3.2,6.85),BR)
    B(g,"ash pit",(0,12.38,.28),(7.74,1.52,5.46),FE)
    B(g,"ember bed",(0,15.36,-.38),(5.9,5.82,2.11),FIRE)
    B(g,"live heart",(0,18.14,-.28),(4.55,4.55,2.14),FIRE,(0,0,45))
    B(g,"keystone",(0,21.44,-1.3),(4.45,4.45,2.98),FE,(0,0,45))
    for side in (-1,1):
        B(g,"obsidian return",(side*3.64,16.18,-.36),(1.85,9.69,4.83),BLUE,(0,side*26,0))
        B(g,"vault haunch",(side*2.1,21.37,.21),(1.96,6.05,3.61),FE,(0,0,side*44))
        B(g,"firebrick sill",(2.64*side,14,1.58),(2.1,2.96,1.46),FE,(0,0,side*27))
        s.bar(g,"grille upright",(side*1.46,12.6,2.39),(side*1.94,18.47,2.39),.74,.94,FE)
        s.bar(g,"pointed arch",(side*1.94,18.28,2.39),(0,21.44,2.39),.78,.94,FE,lap=.36)
        s.bar(g,"tracery",(0,15.04,2.43),(side*1.83,17.98,2.43),.51,.71,BR)
        s.bar(g,"grille tooth",(side*3.76,15.1,1.45),(side*1.75,16.5,1.81),.67,1.12,FE)
        s.bar(g,"grille tooth",(side*3.76,17.5,1.35),(side*1.04,20.24,1.81),.71,1.13,FE)
    B(g,"mullion",(0,14.1,2.53),(.72,4.34,.84),FE)
    B(g,"hood pin",(0,21.46,1.98),(1.63,1.63,1.45),BR,(0,0,45))


def clasp(s):
    g = s.bone("dragon_clasp","censer",(0,3.2,2.4))
    B = s.box
    B(g,"occiput",(0,2.62,2.08),(6.23,5.57,4.83),BLUE,(8,0,0))
    B(g,"forehead",(0,4.4,4.16),(3.1,3.1,2.91),FE,(0,0,45))
    B(g,"nasal ridge",(0,3.12,6.05),(1.51,2.16,3.2),BLUE,(30,0,0))
    B(g,"upper jaw",(0,1.96,6.43),(3.84,1.38,3.75),FE,(16,0,0))
    B(g,"hooked muzzle",(0,1.31,8.12),(2.57,1.68,1.39),BLUE,(32,0,0))
    B(g,"downturned tip",(0,.75,8.52),(1.39,1.21,.97),FE,(12,0,0))
    B(g,"chin",(0,-2.51,4.42),(3.68,1.73,4.48),BLUE,(12,0,0))
    for h, side in ((1,"east"),(-1,"west")):
        def p(x,y,z):
            return (h*x,y,z)
        def horn(name,a,b,w,d,mat=FE):
            s.bar(g,name,p(*a),p(*b),w,d,mat,lap=.43)
        # High temple sweep, hooked back at the last joint.
        horn("horn root",(2.11,3.91,3.21),(5.34,5.09,4.19),2.08,2.28)
        horn("horn blade",(5.02,4.92,4.14),(7.18,7.11,5.21),1.48,1.75,BLUE)
        horn("horn hook",(7.05,6.98,5.16),(7.85,9.61,5.57),.98,1.20)
        horn("horn tip",(7.83,9.48,5.56),(7.61,11.23,5.37),.47,.69)
        horn("cheek fin",(2.01,1.71,3.79),(5.72,3.74,3.12),1.28,1.82,FE)
        horn("jaw barb",(2.51,.61,3.04),(4.56,1.04,3.34),.92,1.26,BLUE)
        horn("mandible",(2.76,2.31,4.42),(1.51,-2.31,4.78),1.33,2.17,FE)
        B(g,"canted orbit",p(1.81,3.11,5.01),(2.64,1.71,1.54),HIDE,(9,h*22,h*29))
        B(g,"ember eye",p(1.86,3.1,5.88),(1.66,.55,.52),FIRE,(0,h*22,h*29))
        B(g,"brow plate",p(2.02,3.99,5.62),(3.7,.99,1.77),BLUE,(8,h*19,h*32))
        B(g,"malar",p(2.16,2.36,5.34),(2.31,.69,1.47),BR,(3,h*22,h*32))
        B(g,"nostril",p(.95,1.87,8.63),(.58,.43,.48),HIDE,(12,0,h*21))
        B(g,"fang",p(1.60,.46,7.73),(.72,2.42,.86),BR,(9,h*6,-h*13))
        B(g,"canine point",p(1.29,-.89,7.51),(.44,1.01,.57),AU,(23,0,-h*19))
        # Short stay between the lug and the brow, below the two moving chains.
        a,b = p(1.13,5.08,5.1),p(3.78,7.56,4.29)
        chain(s,g,a,b,(h*.32,0,1),.50,1.54)
        s.bar(g,"bridle pin",p(3.04,6.95,4.49),p(5.33,8.63,3.49),.83,.85,FE)
    tablet = s.bone("rune_seal",g,(0,-1.63,6.23))
    # A clipped octagonal die, visible between recurved fangs.
    B(tablet,"bezel",(0,-1.54,5.96),(3.66,3.66,1.25),BR,(0,0,45))
    B(tablet,"central strike",(0,-1.55,6.86),(4.14,1.73,1.03),AU)
    B(tablet,"central strike",(0,-1.55,6.82),(1.73,4.14,1.03),AU)
    for a in (45,135,225,315):
        m = rot(0,0,a)
        B(tablet,"chamfer",vec((0,-1.55,6.76))+m@Y*1.59,(1.71,.96,1.05),AU,m)
    # Raised, bifurcated foundry mark cut in dark metal.
    for h in (-1,1):
        s.bar(tablet,"chisel",(h*.95,-1.24,7.43),(h*.64,-1.98,7.43),.32,.39,BR)
        s.bar(tablet,"chisel",(h*.68,-1.93,7.43),(0,-2.34,7.43),.32,.41,BR)
    B(tablet,"thorn",(0,-1.87,7.47),(.36,2.12,.41),FE)
    B(tablet,"rune crown",(0,-.82,7.5),(.57,.57,.42),BR,(0,0,45))


def wheel(s):
    c = vec((0,.30,-.9))
    g = s.bone("torture_wheel","onyx",c)
    B = s.box
    B(g,"nave",c,(6.08,6.08,4.86),FE,(0,0,45))
    B(g,"counterweight",c-2.1*Z,(5.38,5.38,2.05),BLUE)
    B(g,"rear medallion",c-3.19*Z,(3.65,3.65,.97),BR,(0,0,45))
    B(g,"arbor",c-3.73*Z,(2.72,2.72,.73),FE)
    # The crescent opens upward, against the reservoir. The teeth face
    # alternately into the spoke windows and out between the five bells.
    for i in range(-4,5):
        m = rot(0,0,i*22.5)
        B(g,"felloe",c-m@Y*7.20,(3.20,1.65,2.38),FE,m)
        B(g,"inner hoop",c-m@Y*4.92,(2.16,.98,2.05),BR,m)
    for i in range(-5,5):
        m = rot(0,0,(i+.5)*22.5)
        B(g,"spoke",c-m@Y*5.51,(.95,4.65,1.39),FE,m)
        if abs(i+.5) not in (1.5,3.5):
            B(g,"rim dog",c+m@vec((0,-7.17,1.19)),(1.03,1.03,.54),BR,m@rot(0,0,45))
    for i in (-3,-1,1,3):
        m = rot(0,0,i*22.5)
        B(g,"inner prong",c+m@vec((0,-4.42,1)),(1.63,1.63,1.18),FE,m@rot(0,0,45))
        m = rot(0,0,i*21.)
        B(g,"tooth",c-m@Y*8.05,(2.90,2.90,1.85),FE,m@rot(0,0,45))
    for h in (-1,1):
        B(g,"crown spike",c+vec((h*7.47,1.64,0)),(1.85,2.48,1.95),FE,(0,0,-h*23))
        B(g,"crown point",c+vec((h*8.41,3.29,0)),(.95,2.32,1),FE,(0,0,-h*36))
    for i in range(5):
        m = rot(0,0,(i-2)*45)
        pivot = c+m@vec((0,-7.49,2.90))
        b = s.bone(f"bell_{i+1}",g,pivot)
        # The rim forms the returning fourth side of each iron eye.
        for h in (-1,1):
            B(b,"eye",pivot+m@vec((h*.5,-.13,-1.04)),(.44,1.62,2.5),FE,m)
        B(b,"eye pin",pivot-m@Y*.86,(1.47,.51,.98),BR,m)
        m2 = rot(0,0,(i-2)*23)
        at = pivot-m@Y*.91
        for name,y,w,height,mat in [
            ("crown",.27,1.13,.98,BR),("waist",1.14,1.75,1.04,FE),
            ("flare",1.95,2.31,.83,BR),("sound bow",2.54,2.76,.51,AU),
            ("clapper",2.99,.84,.82,FE)
        ]:
            B(b,name,at-m2@Y*y,(w,height,w),mat,m2)


def haft(s):
    # The grub pins sit on opposite edges of the short link. Counter-rotation
    # brings the lower grip behind the upper, preserving the talon direction.
    a = s.bone("grip","onyx",(0,-5,-.9))
    b = s.bone("upper_knuckle",a,(0,-11.95,-2.24))
    d = s.bone("lower_knuckle",b,(0,-15.27,.44))
    B = s.box
    def shaft(g,name,y,w,h,mat):
        B(g,name,(0,y,-.9),(w,h,w),mat)
    shaft(a,"long iron",-7.21,2.36,9.56,FE)
    shaft(a,"socket",-4.24,3.22,1.48,BR)
    shaft(b,"folding link",-13.61,2.19,3.32,BLUE)
    shaft(d,"tang",-20.42,2.18,10.3,FE)
    for g,y,z in [(a,-11.95,-2.24),(b,-15.27,.44)]:
        B(g,"knuckle",(0,y,z),(2.86,1.62,1.61),BR,(45,0,0))
        B(g,"hinge pin",(0,y,z),(3.16,.94,.94),FE)
    shaft(d,"upper hand",-18.52,2.37,5.25,HIDE)
    shaft(d,"ferrule",-16.52,2.60,.82,BR)
    shaft(d,"lower hand",-24.15,2.38,4.24,HIDE)
    shaft(d,"heel",-25.96,2.76,.81,BR)
    mid = s.bone("spiked_guard",d,(0,-21.53,-.9))
    shaft(mid,"collar",-21.53,4.62,1.45,FE)
    B(mid,"collar bevel",(0,-21.51,-.9),(4.51,1.78,4.51),BR,(0,45,0))
    for i in range(8):
        m = rot(0,i*45,0)
        B(mid,"barb",vec((0,-21.39,-.9))+m@Z*2.86,(1.57,1.64,1.76),FE,m@rot(37,0,0))
        B(mid,"barb point",vec((0,-20.74,-.9))+m@Z*3.94,(.88,.79,1.96),FE,
          m@rot(-28,0,0)@rot(0,16,0))
    claw = s.bone("reaping_talon",d,(0,-26.3,-.9))
    yaw = rot(0,-30,0)
    def edge(name,u,v,w,depth,mat):
        def at(q):
            return vec((0,-26.2,-.9))+yaw@vec((q[0],q[1],0))
        s.bar(claw,name,at(u),at(v),w,depth,mat,yaw@Z,lap=.45)
    edge("blade root",(0,.01),(-.28,-3.31),3.55,2.70,FE)
    edge("hook",(-.24,-2.63),(-1.51,-5.96),3.35,2.34,FE)
    edge("draw",(-1.32,-5.54),(-3.56,-8.06),2.51,1.89,FE)
    edge("sickle",(-3.31,-7.9),(-6.07,-9.52),1.69,1.49,FE)
    edge("talon point",(-5.92,-9.47),(-8.66,-9.82),.83,.97,FE)
    edge("tip",(-8.37,-9.82),(-9.58,-9.53),.44,.58,FE)
    edge("recurved blade",(-1.06,-.82),(-2.26,-4.52),1.73,1.19,BLUE)
    edge("blade edge",(-2.21,-4.35),(-4.24,-7.32),1.49,1.04,BLUE)
    edge("blade edge",(-4.13,-7.19),(-6.43,-9.14),.99,.86,BLUE)
    edge("beak",(1.15,-3.22),(2.45,-1.67),1.07,1.54,FE)
    edge("heel ridge",(.9,-.02),(1.37,-2.89),.84,2.95,BLUE)


def build():
    s = Sculpt()
    s.bone("onyx",at=(0,-18.52,-.9))
    s.bone("censer","onyx",(0,.3,0))
    shells(s)
    hearth(s)
    clasp(s)
    wheel(s)
    haft(s)
    s.export()
    return BBScene(MODEL)


# Clay plate. This renderer reads back the saved project (including the atlas,
# group tree and held keyframes). Lighting never modifies the material swatches.
def camera(az, el, roll=0):
    return rot(0,0,roll) @ rot(el,0,0) @ rot(0,-az,0)


def raster(faces, frame, center, scale, size, ids=True):
    w,h = size
    q = (faces-center) @ frame.T
    q *= [scale,-scale,scale]
    q += [w/2-.5,h/2-.5,0]
    dep = np.full((h,w),-1.e6,np.float32)
    idx = np.full((h,w),-1,np.int32) if ids else None
    lo = np.maximum(0,np.ceil(q[:,:,:2].min(axis=1)).astype(int))
    hi = np.minimum([w,h],np.floor(q[:,:,:2].max(axis=1)).astype(int)+1)
    a = q[:,1]-q[:,0]
    b = q[:,3]-q[:,0]
    det = a[:,0]*b[:,1]-b[:,0]*a[:,1]
    visible = np.where((det<-.0001) & (hi>lo).all(axis=1))[0]
    for i in visible:
        x,y = lo[i]
        u,v = hi[i]
        p = q[i,0]
        dx = np.arange(x,u,dtype="f")-np.float32(p[0])
        dy = np.arange(y,v,dtype="f")[:,None]-np.float32(p[1])
        rx,ry,rz = a[i].astype("f")
        sx,sy,sz = b[i].astype("f")
        k = np.float32(1./det[i])
        r = (sy*dx-sx*dy)*k
        t = (rx*dy-ry*dx)*k
        z = np.float32(p[2])+r*rz+t*sz
        clip = dep[y:v,x:u]
        mask = (r>=-1.e-6)&(t>=-1.e-6)&(r<=1.000001)&(t<=1.000001)&(clip<z)
        np.copyto(clip,z,where=mask)
        if ids:
            idx[y:v,x:u][mask] = i
    return dep,idx


def clay(scene, pose, size, az=0, el=0, roll=0, focus=None, span=None, ss=1.3,
         quality=True):
    quads, pts = scene.collect_quads(pose)
    faces = np.array([f[0] for f in quads])
    atlas_rgb = scene.textures[0]["arr"][:,:,:3]
    colors = np.array([atlas_rgb[int(uv[0][1]),int(uv[0][0])] for _,uv,_ in quads],float)
    normal = np.cross(faces[:,1]-faces[:,0],faces[:,3]-faces[:,0])
    normal /= np.linalg.norm(normal,axis=1)[:,None]
    frame = camera(az,el,roll)
    w,h = dims = tuple(round(n*ss) for n in size)
    pv = pts@frame.T
    if focus is None:
        focus = ((pv.max(0)+pv.min(0))*.5)@frame
    if span is None:
        span = max(np.ptp(pv[:,1]),np.ptp(pv[:,0])*h/w)*1.056
    scale = h/span
    dep, ids = raster(faces,frame,vec(focus),scale,dims)
    y,x = np.nonzero(ids>=0)
    ii = ids[y,x]
    f = normal@frame.T
    # Broad overhead source, a cooler opposing fill and a narrow grazing rim.
    key = unit((-.56,.76,.63))
    fill = unit((.84,.26,.32))
    rim = unit((.54,.71,-.58))
    a = np.maximum(0,f@key)[:,None]
    b = np.maximum(0,f@fill)[:,None]
    c = np.maximum(0,f@rim)[:,None]
    up = f[:,1,None]
    ambient = colors*(.60+.12*up)+[2,3,5]
    direct = (colors*[1.08,1.01,.96]+[10,9,8])*a
    direct += (colors*[.38,.44,.52]+[2,4,6])*b
    direct += (colors*.61+[21,22,27])*c**1.85
    direct += [12,11,9]*a**6
    # At reduced resolution query the other quads along a fan of light rays.
    # Each ray projects actual cube geometry, including surfaces hidden in this view.
    dim = np.ones(len(ii),np.float32)
    if quality:
        div = max(1,round(scale/22))
        dd, jj = (dep,ids) if div==1 else raster(
            faces,frame,vec(focus),scale/div,((w+div-1)//div,(h+div-1)//div))
        hy,hx = np.nonzero(jj>=0)
        p = np.column_stack((hx+.5-dd.shape[1]/2,dd.shape[0]/2-hy-.5,dd[hy,hx]))
        p = p@frame / (scale/div)
        blocked = np.zeros(len(hy),np.float32)
        total = np.full(len(hy),.30,np.float32)
        lamps = [(-39,26,1.2),(-57,55,1.1),(-24,62,1.15),(-10,33,.9),
                 (12,73,.8),(57,21,.75),(87,43,.65),(122,19,.53),
                 (154,45,.5),(-120,27,.55),(-68,-17,.28),(25,-21,.30)]
        for lon,lat,power in lamps:
            light = camera(lon,lat)@frame
            lp = (pts-focus)@light.T
            res = 20.
            hw,hh = 3+np.ceil(np.abs(lp[:,:2]).max(0)*res).astype(int)
            depth,_ = raster(faces,light,vec(focus),res,(2*hw,2*hh),False)
            ray = (p@light.T*res).astype(np.float32)
            light_z = depth[(hh-ray[:,1]).astype(int),(hw+ray[:,0]).astype(int)]
            incidence = (normal@light[2])[jj[hy,hx]].astype(np.float32)
            weight = power*np.maximum(0,incidence)
            delta = (light_z-ray[:,2])/res
            shade = np.clip((delta-.038/np.maximum(.12,incidence))*14,0,1)
            blocked += shade*weight*(.62+.38*np.exp(-np.maximum(0,delta)*.55))
            total += weight
        buf = np.zeros_like(dd,dtype="uint8")
        buf[hy,hx] = 255*blocked/total
        sm = Image.fromarray(buf).filter(ImageFilter.GaussianBlur(.95))
        dim -= np.asarray(sm.resize(dims,Image.Resampling.BILINEAR))[y,x]/270.
    # Small contact shadows inside the mortises and at the feet of the studs.
    d = dep[y,x]
    shadow = np.zeros(len(d),np.float32)
    for k in range(16):
        radius = (.125,.31,.56,1.0)[k%4]
        dx = round(scale*radius*cos(k*2.4))
        dy = round(scale*radius*sin(k*2.4))
        if dx==dy==0:
            continue
        dz = (dep[(y+dy).clip(0,h-1),(x+dx).clip(0,w-1)]-d)/scale
        tangent = (f[:,0]*dx-f[:,1]*dy)[ii].astype("f")/scale
        lift = dz*f[:,2].astype("f")[ii]+tangent
        shadow += np.maximum(0,lift-.018)/np.sqrt(dz*dz+radius**2)*np.clip(1.-abs(dz)*.19,0,1)
    ao = np.maximum(.54,1.-shadow*.057)
    rgb = (ambient[ii]*(.83+.17*dim[:,None])+direct[ii]*dim[:,None])*ao[:,None]
    # Embedded coals and the deeply set eyes keep the ember clay's own value.
    rgb = np.where((colors[ii,0]>190)[:,None],np.maximum(rgb,colors[ii]*.94),rgb)
    canvas = np.zeros((h,w,4),dtype="uint8")
    canvas[y,x,:3] = np.clip(rgb,0,255)
    canvas[y,x,3] = 255
    return Image.fromarray(canvas).resize(size,Image.Resampling.LANCZOS)


def font(pt, family="sans", style=0):
    mac = Path("/System/Library/Fonts")
    face = {"serif":"Optima.ttc","sans":"Avenir Next.ttc","narrow":"Avenir Next Condensed.ttc"}[family]
    if (mac/face).exists():
        return ImageFont.truetype(str(mac/face),pt,index=style)
    try:
        return ImageFont.truetype("DejaVuSerif.ttf" if family=="serif" else
                                  "DejaVuSansCondensed-Bold.ttf",int(pt*.88))
    except OSError:
        return ImageFont.load_default(size=pt)


def plate(scene):
    paper, ink, accent = "#dbd9d2","#22262d","#805931"
    w,h = 5120,3740
    sheet = Image.new("RGB",(w,h),paper)
    pen = ImageDraw.Draw(sheet)
    def letters(x,y,label,face,fill,space):
        for char in label:
            pen.text((x,y),char,font=face,fill=fill,anchor="ls")
            x += pen.textlength(char,font=face)+space
    def line(a,b,width=2,color="#aba89f"):
        pen.line((a,b),fill=color,width=width)
    def label(x,y,num,message):
        pen.text((x,y),num,font=font(49,"narrow"),fill=accent,anchor="ls")
        pen.text((x+78,y),message,font=font(41,"sans",2),fill=ink,anchor="ls")
    def shot(bounds,pose,az,el,roll=0,focus=None,span=None):
        x0,y0,x1,y1 = bounds
        pic = clay(scene,pose,(x1-x0,y1-y0),az,el,roll,focus,span)
        sheet.paste(pic,(x0,y0),pic)

    pen.rectangle((0,0,w,224),fill=ink)
    letters(80,151,"ONYX CHOROS",font(118,"serif",1),"#f7f4ea",9)
    line((1120,52),(1120,175),3,"#857555")
    letters(1174,104,"GOGMAZIOS",font(43),"#d2b786",7)
    letters(1174,163,"HUNTING HORN",font(36,"sans",5),"#ebe9e1",5)
    letters(3520,133,"W1    /    SILHOUETTE",font(44,"sans",2),"#f7f4ea",5)
    for i,col in enumerate(SWATCH.values()):
        x = 4340+i*119
        pen.rectangle((x,69,x+100,156),fill=col,outline="#706f6d",width=2)
    line((0,224),(w,224),5,"#a68a5a")

    columns = (50,766,1570,2630,3660,5070)
    names = ("Drawn Closed Front","Drawn 3/4 Hero","Playing Open Clamshell Split Front",
             "Playing Open Clamshell 3/4","Sheathed Folded Profile")
    for i,name in enumerate(names):
        x = columns[i]
        label(x+26,318,str(i+1).zfill(2),name)
        if i:
            line((x,273),(x,2260))
    letters(4377,318,"REAR    /    −Z",font(32,"sans",2),accent,4)
    line((50,350),(5070,350))
    views = [(REST,0,0,0),(REST,-32,16,8),(PLAY,0,0,0),(PLAY,31,18,-8),
             (CARRY,90,0,0),(CARRY,180,0,0)]
    stops = columns[:-1]+(4310,5070)
    for i,view in enumerate(views):
        shot((stops[i]+8,361,stops[i+1]-8,2270),*view)
    line((50,2288),(5070,2288),4,ink)
    label(76,2370,"06","Closeup   /   Dragon Head + Seal + Tight Chains")
    label(2031,2370,"07","Closeup   /   Spoked Torture Wheel + 5 Bells + Talon Pommel")
    line((50,2400),(5070,2400))
    line((1990,2313),(1990,3688))
    line((4084,2414),(4084,3688))
    shot((50,2427,1963,3688),REST,15,5,-32,(0,6.04,4),20.1)
    shot((2017,2427,4060,3688),REST,-12,-9,4,(0,-3.15,1),18.8)
    shot((4106,2427,5070,3688),REST,-23,19,13,(-2.15,-27.8,-1.75),21.5)
    PLATE.parent.mkdir(exist_ok=True)
    sheet.save(PLATE)
    print(PLATE, sheet.size)


if __name__ == "__main__":
    plate(build())
