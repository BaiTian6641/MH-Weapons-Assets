#!/usr/bin/env python3
"""Onyx Choros • V3.5. Run /usr/bin/python3 -B Source/build_gogmazios_hh_v35.py.
Reuses the original cube construction and V3 material brushes in this folder.
Each Artian atlas is the same set of islands with a different furnace palette.
"""
import base64
from collections import Counter, defaultdict
import json
from math import sin, cos, pi, radians, tan, tau
from pathlib import Path
import sys
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_gogmazios_hh_w1 as clay
from build_gogmazios_hh_w1 import FE, BR, AU, BLUE, HIDE, FIRE, Z, Y, rot, vec, chain
import build_gogmazios_hh_v3 as v3
from build_gogmazios_hh_v3 import (tex, pbr, fast, IDLE, SPLIT, ENCORE,
    IRON, GOLD, COAL, INDIGO, ROCK, LEATHER, FPS, OUT, T, P, N, F, store,
    save, uid, pad, fit, beats, recoil, font, label, header, GILT, IVORY, INK, srgb,
    view_rotation, paper)

SELECTION = 'fire_blast'
RAMPS = {
    'fire_blast':    '8c180f d94f1c f2a33a fff1c8',
    'dragon_violet': '4c1248 a81e4a c44dff f0c4ff',
    'thunder_gold':  '7a4c10 dca026 ffe15a fff9d6',
    'ice_cyan':      '14486b 2ca9d4 8ee8ff e8fbff',
    'poison_green':  '1b4d2e 45a86b 95e8b2 dcffea',
}
CARRY,DRAW='sheathed_carry','unsheathe_draw'
DURATION={CARRY:96,DRAW:39,IDLE:96,SPLIT:192,ENCORE:96}
SHAFT_GROUPS=('grip','telescoping_sleeve','spiked_guard','reaping_talon')
SUBTITLE='Rigid full-length shaft / 100° drum clamshell spread'
OPEN = 50.
BELL = 1.20
ACTIVE = {'live heart','ember bed','brow fissure','seal fissure','breath pin'}
VAR = T/'Variants'


def pins(s):
    # At 30-degree intervals the iron hoops bridge the slots between staves.
    # Only the outward 2 x 2 px tip catches light. Its heel enters the band.
    for hand,side in ((1,'right'),(-1,'left')):
        g=s.bone('vents_'+side,'drum_'+side+'_half',(5.65*hand,8.92,-3.05))
        for angle,levels in [
            (30, [(13.58,-1.04),(18.98,1.16),(29.58,-1.185)]),
            (60, [(13.58,1.04),(24.37,-1.04)]),
            (120,[(13.58,1.04),(24.37,-1.04)]),
            (150,[(13.58,-1.04),(18.98,1.16),(29.58,-1.185)])]:
            m=rot(0,hand*angle,0)
            for y,edge in levels:
                r=(6.38+.085*(y-9.65))/cos(radians(15))
                at=m@Z*(r-.65)+Y*(y+edge+np.sign(edge)*.145)
                s.box(g,'breath pin',at,(.48,.52,.78),FIRE,m)


def medallion(s,parent):
    # Twelve inclined rim facets around a recessed die. Their rear faces
    # key into the chin. The incisions only rise 0.03 above the die face.
    center=vec((0,-1.54,6.43))
    g=s.bone('iron_gag_seal',parent,center)
    s.box(g,'engraved die',center,(3.22,3.22,1.97),FE)
    for i in range(12):
        m=rot(0,0,i*30)
        s.box(g,'gag rim',center+m@Y*1.805,(2*2.315*tan(pi/12),.96,2.34),
              FE,m@rot(7.5,0,0))
    # Short hot cuts interrupted by dark iron, like the fractured stamp
    # at the end of a shank. Leave the connecting valleys to the engraver.
    for a,b in [((-.82,.48),(-.61,-.08)),((-.52,-.22),(-.05,-.48)),
                ((.04,.65),(-.02,.04)),((.17,-.14),(.74,.28)),
                ((-.06,-.57),(.03,-1.06))]:
        s.bar(g,'seal fissure',center+[*a,.857],center+[*b,.857],.29,.32,FIRE,lap=.02)


def dragon(s):
    g=s.bone('dragon_clasp','censer',(0,3.2,2.4))
    B=s.box
    B(g,'occiput',(0,2.62,2.08),(5.52,5.55,4.88),BLUE,(8,0,0))
    B(g,'forehead',(0,4.38,4.16),(2.83,2.83,2.99),FE,(0,0,45))
    B(g,'nasal ridge',(0,3.02,6.28),(1.26,1.94,3.78),BLUE,(34,0,0))
    B(g,'upper jaw',(0,1.94,6.58),(3.32,1.37,4.12),FE,(17,0,0))
    B(g,'hooked muzzle',(0,1.27,8.33),(2.17,1.53,1.37),BLUE,(37,0,0))
    B(g,'downturned tip',(0,.73,8.73),(1.12,1.35,.93),FE,(14,0,0))
    B(g,'chin',(0,-2.52,4.42),(3.50,1.79,4.54),BLUE,(12,0,0))
    for h in (1,-1):
        def p(x,y,z):
            return (h*x,y,z)
        def horn(name,a,b,w,d,mat=FE):
            s.bar(g,name,p(*a),p(*b),w,d,mat,lap=.41)
        horn('horn root',(1.88,3.94,3.23),(4.93,5.28,4.36),1.88,2.14)
        horn('horn blade',(4.71,5.12,4.22),(6.86,7.34,5.29),1.32,1.65,BLUE)
        horn('horn hook',(6.74,7.16,5.24),(7.41,9.94,5.92),.89,1.04)
        horn('horn tip',(7.37,9.78,5.93),(7.02,11.74,6.08),.42,.64)
        horn('cheek fin',(1.9,1.79,3.78),(5.29,3.91,3.2),1.17,1.68)
        horn('jaw barb',(2.31,.61,3.04),(4.32,1.16,3.34),.84,1.25,BLUE)
        horn('mandible',(2.53,2.29,4.46),(1.45,-2.29,5.18),1.22,2.26)
        B(g,'canted orbit',p(1.61,3.14,5.02),(2.5,1.64,1.52),HIDE,(9,h*22,h*31))
        B(g,'brow fissure',p(1.63,3.09,6.01),(1.22,.30,.43),FIRE,(0,h*21,h*32))
        B(g,'brow plate',p(1.85,3.88,5.70),(3.52,.93,1.68),BLUE,(6,h*21,h*35))
        B(g,'malar',p(1.89,2.48,5.47),(2.09,.66,1.49),BR,(3,h*23,h*32))
        B(g,'nostril',p(.76,1.77,8.89),(.51,.34,.41),HIDE,(10,0,h*28))
        B(g,'fang',p(1.5,.46,7.86),(.61,2.38,.83),BR,(9,h*6,-h*11))
        B(g,'canine point',p(1.21,-.91,7.60),(.39,1.01,.59),FE,(22,0,-h*18))
        chain(s,g,p(1.13,5.08,5.10),p(3.78,7.56,4.29),(h*.32,0,1),.50,1.54)
        s.bar(g,'bridle pin',p(3.04,6.95,4.49),p(5.33,8.63,3.49),.83,.85,FE)
    medallion(s,g)


def peal(s):
    # The two straps of each clevis are fixed to the outer hoop. Only
    # the pendant below the crosspin moves, even at the maximum swing.
    rim='torture_wheel'
    for i in range(5):
        m=rot(0,0,(i-2)*45)
        at=vec((0,.30,-.9))+m@vec((0,-7.49,3.46))
        pin=at-m@Y*(.86*BELL)
        g=s.bone(f'bell_{i+1}',rim,pin)
        for h in (-1,1):
            s.box(rim,'eye',at+BELL*(m@vec((h*.5,-.13,-1.04))),
                  BELL*vec((.44,1.62,2.5)),FE,m)
        s.box(rim,'eye pin',pin,BELL*vec((1.47,.51,.98)),BR,m)
        bell=rot(0,0,(i-2)*23)
        for name,y,w,height,mat in [
            ('crown',.27,1.13,.98,BR),('waist',1.14,1.75,1.04,FE),
            ('flare',1.95,2.31,.83,BR),('sound bow',2.54,2.76,.51,AU),
            ('clapper',2.99,.84,.82,FE)]:
            s.box(g,name,pin-bell@Y*((y+.05)*BELL),BELL*vec((w,height,w)),mat,bell)


def pole(s):
    a=s.bone('grip','onyx',(0,-5,-.9))
    d=s.bone('telescoping_sleeve',a,(0,-13.05,-.9))
    B=s.box
    def shaft(g,name,y,w,h,mat):
        B(g,name,(0,y,-.9),(w,h,w),mat)
    shaft(a,'receiver',-7.94,2.61,11.04,FE)
    shaft(a,'socket',-4.24,3.22,1.48,BR)
    shaft(a,'sleeve stop',-13.07,2.93,.96,FE)
    shaft(d,'sliding pole',-15.50,2.11,11.84,FE)
    shaft(d,'upper hand',-18.84,2.36,4.52,HIDE)
    shaft(d,'ferrule',-16.45,2.48,.78,BR)
    shaft(d,'lower hand',-24.15,2.38,4.24,HIDE)
    shaft(d,'heel',-25.96,2.76,.81,BR)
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
        B(g,"felloe",c-m@Y*7.20,(3.20,1.65,2.38+.05*(i%2)),FE,m)
        B(g,"inner hoop",c-m@Y*4.92,(2.16,.98,2.05+.04*(i%2)),BR,m)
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
    peal(s)


def sculpt():
    s=clay.Sculpt()
    s.bone('onyx',at=(0,-18.52,-.9))
    s.bone('censer','onyx',(0,.3,0))
    clay.shells(s)
    clay.hearth(s)
    # Stagger the two lap joints at the summit of the vault.
    for e in s.parts:
        if e['name'] in ('vault haunch','pointed arch') and e['origin'][0]>0:
            e['to'][2]+=.021
            e['from'][2]-=.021
    dragon(s)
    wheel(s)
    pole(s)
    pins(s)
    return dict(meta=dict(format_version='5.0',model_format='free',box_uv=False),
                name='Onyx Choros · 巨戟龙狩猎笛 · V3.5',model_identifier='gogmazios_hh',
                elements=s.parts,groups=s.groups,outliner=s.tree)


def chorus(f):
    # One four-second phrase. The grip carries the large motion, while the
    # small quick vertical stroke is the recoil of the resonator.
    t=tau*(f%96)/96
    roll=.86*sin(t)+.47*sin(3*t)
    pos=[.23*sin(t),.11*sin(4*t)+.046*sin(12*t),.13*sin(2*t)]
    rot=[.49*sin(4*t),2.24*sin(t),roll]
    bells=[(10+1.9*i)*sin(4*t-.29*i)+2.1*sin(2*t+.37*i) for i in range(5)]
    return pos,rot,OPEN-.86*sin(4*t)**2,1.,bells


def carry(f):
    # Mount across the back. All offsets act on the root at the hand.
    t=tau*(f%96)/96
    pos=np.array([-3.6+.052*sin(t),-.75+.105*(1-cos(t)),-4.1+.04*sin(2*t)])
    rot=np.array([-4.5+.14*sin(t),-10+.26*sin(t),-15+.22*sin(2*t)])
    bells=[6.25+.52*cos(i*.74)+(.95+.12*i)*sin(2*t-i*.26) for i in range(5)]
    return pos,rot,bells


def draw(f):
    # Unweight the horn, bring the entire shaft over the shoulder, then
    # arrest the swing. Overlapping eases keep the arc moving through the apex.
    pos,rot,bells=carry(0)
    take=fit(f,0,6)-fit(f,6,13)
    release=fit(f,5,28)
    lift=fit(f,3,15)-fit(f,15,29)
    sweep=fit(f,7,19)-fit(f,19,32)
    settle=fit(f,23,29)-fit(f,29,39)
    pos=pos*(1-release)+[-.6*take+2.2*sweep,3.5*lift-.47*settle,2.1*sweep]
    rot=rot*(1-release)+[-2*take+12*lift-2.1*settle,
                         -22*lift+4*settle,-3.2*take+26*sweep-3.6*settle]
    for i in range(5):
        lag=f-.38*i
        bells[i]=(bells[i]*(1-release)+recoil(lag,7,-20,23+i*.61,21)
                  +recoil(lag,20,11,16+i*.5,12))*(1-fit(f,30,39))
    return pos,rot,bells


def pose(clip,f):
    pos=[0.,0.,0.]
    rot=[0.,0.,0.]
    angle=rise=0.
    bells=[0.]*5
    if clip==CARRY:
        pos,rot,bells=carry(f)
    elif clip==DRAW:
        pos,rot,bells=draw(f)
    elif clip==IDLE:
        t=tau*(f%96)/96
        pos=[.085*sin(t),.19*(1-cos(t)),.04*sin(t*2)]
        rot=[.47*sin(t),1.52*sin(t),.84*sin(2*t)]
        bells=[(3.4+.35*i)*sin(2*t-.25*i)*sin(t*.5)**2 for i in range(5)]
    elif clip==ENCORE or 58<=f<=154:
        pos,rot,angle,rise,bells=chorus(f if clip==ENCORE else f-58)
    elif f<58:
        # Wind up against the catch. It breaks free on the downbeat.
        rumble=fit(f,0,17)*(1-fit(f,23,27))
        mix=fit(f,38,58)
        shock=recoil(f,27,1,8,9)
        angle=beats(f,[(0,0),(22,0),(25,2.2),(28,27.75),(31,OPEN),
                       (36,46.85),(41,OPEN),(46,49.25),(53,OPEN)])
        rise=fit(f,22,31)
        pos=[.073*rumble*sin(f*2.01),-1.02*rumble+.09*rumble*sin(f*2.64)
             +1.62*shock+.56*rise,.11*rumble*sin(f*1.63)]
        rot=[1.4*rumble-4.2*shock,3.8*rumble+2.3*shock,-2.6*rumble+3.6*shock]
        for i in range(5):
            phase=f-.38*i
            bells[i]=rumble*2.5*sin(.76*phase)+recoil(phase,25.5,34-i*1.8,21+i*.74,22)
        p,q,k,a,z=chorus(f-58)
        pos,rot,bells=[(1-mix)*np.array(l)+mix*np.array(r)
                       for l,r in ((pos,p),(rot,q),(bells,z))]
        angle+=mix*(k-angle)
    else:
        env=1-fit(f,154,167)
        mute=1-fit(f,182,192)
        p,q,k,_,z=chorus(f-154)
        hit=recoil(f,169,1.,7,6)*mute
        angle=env*k+(1-env)*beats(f,[(154,OPEN),(162,OPEN),(165,37.5),(169,0),
                                       (171,1.2),(174,0)])
        rise=1-fit(f,160,169)
        pos=[p[0]*env,p[1]*env+.38*sin(pi*fit(f,156,169))-1.07*hit,p[2]*env]
        rot=[q[0]*env+3.2*hit,q[1]*env-1.8*hit,q[2]*env+2.62*hit]
        bells=[env*z[i]+mute*(recoil(f,161+i*.48,12,22+i,18)
                             -recoil(f,168+i*.24,27-i,15+i*.53,10)) for i in range(5)]
    result={('onyx','position'):pos,('onyx','rotation'):rot,
            ('telescoping_sleeve','position'):(0,0,0),
            ('drum_left_half','rotation'):(0,0,angle),
            ('drum_right_half','rotation'):(0,0,-angle),
            ('firebox_lift','position'):(0,-6.84*(1-rise),0)}
    for i,swing in enumerate(bells):
        result[(f'bell_{i+1}','rotation')]=[.045*swing,(2-i)*.043*swing,swing]
    return result





def animate(model):
    groups={b['name']:b['uuid'] for b in model['groups']}
    hot={c['uuid'] for c in model['elements'] if c['name'] in ('ember bed','live heart')}
    # A guided vertical slide inside the existing opaque stock. In performance
    # the lifted coals are exactly at their W1 positions. Only these two move.
    def add_lift(nodes):
        for node in nodes:
            if isinstance(node,str):
                continue
            if node['uuid']==groups['acoustic_chamber']:
                kids=node['children']
                node['children']=[c for c in kids if c not in hot]+[
                    dict(uuid=uid('lift'),children=[c for c in kids if c in hot])]
                return
            add_lift(node['children'])
    add_lift(model['outliner'])
    model['groups'].append(dict(name='firebox_lift',uuid=uid('lift'),
                                origin=[0,12.45,0],rotation=[0,0,0],isOpen=False))
    groups['firebox_lift']=uid('lift')
    model['animations']=[]
    for name,end in DURATION.items():
        tracks={}
        frames=[pose(name,f) for f in range(end+1)]
        for g,channel in frames[0]:
            track=tracks.setdefault(groups[g],dict(name=g,type='bone',keyframes=[]))
            # Dyadic values make stored linear endpoints exactly representable.
            values=np.rint(np.array([frame[g,channel] for frame in frames])*2**20)/2**20
            for f,v in enumerate(values):
                if 0<f<end and np.array_equal(values[f-1],v) and np.array_equal(values[f+1],v):
                    continue
                point={axis:str(float(a)) if a else '0'
                       for axis,a in zip('xyz',v)}
                track['keyframes'].append(dict(channel=channel,time=f/FPS,
                      uuid=uid(f'{name}/{g}/{channel}/{f}'),interpolation='linear',data_points=[point]))
        loop='loop' if name in (CARRY,IDLE,ENCORE) else 'hold'
        model['animations'].append(dict(name=name,uuid=uid(name),length=end/FPS,
            snapping=FPS,loop=loop,override=True,animators=tracks))


def verify(scene):
    model=scene.bb
    parts=model['elements']
    assert all(c['type']=='cube' for c in parts)
    assert not any('knuckle' in b['name'] for b in model['groups'])
    assert set(scene.clips)==set(DURATION)
    def children(nodes):
        for node in nodes:
            if isinstance(node,str):
                yield node
            else:
                yield from children(node['children'])
    assert Counter(children(model['outliner']))==Counter(e['uuid'] for e in parts)
    minimum=min(float(np.min(np.subtract(e['to'],e['from']))) for e in parts)
    assert minimum>=.28 and len(parts)==430
    rests={b['name']:b['rotation'] for b in model['groups']}
    assert all(rests[g]==[0,0,0] for g in SHAFT_GROUPS)
    for e in parts:
        if e['name'] in ('receiver','sleeve stop','sliding pole','upper hand','lower hand','collar'):
            assert e['origin'][::2]==[0,-.9]
    joins=[(CARRY,96,CARRY,0),(CARRY,96,DRAW,0),(DRAW,39,IDLE,0),
           (IDLE,96,IDLE,0),(IDLE,96,SPLIT,0),(SPLIT,192,IDLE,0),
           (SPLIT,58,ENCORE,0),(ENCORE,96,ENCORE,0),(ENCORE,96,SPLIT,154)]
    def sample(c,f):
        return np.array([fast.eval_channel(t,f/FPS,[0,0,0])
                         for _,tracks in sorted(scene.clips[c].items())
                         for _,t in sorted(tracks.items())])
    channel_err=vertex_err=0.
    for a,f,b,g in joins:
        channel_err=max(channel_err,float(np.abs(sample(a,f)-sample(b,g)).max()))
        x=scene.collect_quads(a,f/FPS)[1]
        y=scene.collect_quads(b,g/FPS)[1]
        vertex_err=max(vertex_err,float(np.abs(x-y).max()))
        assert channel_err==vertex_err==0.,(a,f,b,g)
        assert f*10//24%8==g*10//24%8
    peaks={}
    rigidity={}
    for name,tracks in scene.clips.items():
        assert all(abs(round(k['time']*FPS)-k['time']*FPS)<1.e-6
                   for t in tracks.values() for keys in t.values() for k in keys)
        assert set(tracks['telescoping_sleeve'])=={'position'}
        # Local transforms only. The common parent 'onyx' carries the whole
        # horn. Absent rotation channels inherit the zero rest rotation.
        maxima={'position':0.,'rotation':0.}
        for bone in SHAFT_GROUPS:
            for channel,keys in tracks.get(bone,{}).items():
                assert channel in maxima and all(k['interpolation']=='linear' for k in keys)
                for f in range(DURATION[name]+1):
                    xyz=fast.eval_channel(keys,f/FPS,[0]*3)
                    maxima[channel]=max(maxima[channel],max(map(abs,xyz)))
        assert maxima['position']==maxima['rotation']==0.,name
        rigidity[name]=dict(frames=DURATION[name]+1,max_translation_bb=maxima['position'],
                            max_rotation_deg=maxima['rotation'])
        angles=[]
        for f in range(DURATION[name]+1):
            pair=[fast.eval_channel(tracks['drum_'+s+'_half']['rotation'],f/FPS,[0]*3)[2]
                  for s in ('left','right')]
            assert pair[0]==-pair[1] and 0<=pair[0]<=OPEN
            angles.append(pair[0])
        if name in (SPLIT,ENCORE):
            peaks[name]=max(angles)
            assert max(angles)==OPEN
        else:
            assert max(angles)==0.
    translation=max(r['max_translation_bb'] for r in rigidity.values())
    rotation=max(r['max_rotation_deg'] for r in rigidity.values())
    return dict(cubes=len(parts),min_cube_bb=round(minimum,6),meshes=0,
                groups=len(scene.groups),fps=FPS,clip_end_frames=DURATION,
                peak_half_angles_deg=peaks,bell_scale=BELL,bells=5,
                bell_mouth_width_bb=round(2.76*BELL,4),sleeve_travel_bb=translation,
                max_abs_sleeve_translation_bb=translation,max_shaft_rotation_deg=rotation,
                rigid_shaft_by_clip=rigidity,shaft_frames_checked=sum(r['frames'] for r in rigidity.values()),
                shaft_lateral_motion_bb=0,breath_pins=sum(e['name']=='breath pin' for e in parts),
                joins_checked=len(joins),max_vertex_error_BB=vertex_err,max_channel_error=channel_err)


def glow_face(e,side):
    return e['name'] in ACTIVE and side=='south'


def steel(e,side,w,h,seed):
    name=e['name']
    if name in ('live heart','ember bed','brow fissure','seal fissure','breath pin'):
        return v3.paint({'name':'nostril'},side,w,h,seed)
    if name=='lock stile':
        return v3.paint({'name':'strap bridge'},side,w,h,seed)
    if name not in ('engraved die','gag rim','brow plate','canine point',
                    'sliding pole','receiver','sleeve stop'):
        return v3.paint(e,side,w,h,seed)
    b=tex.Brush(w,h,side,seed)
    v3.oil(b,name,side)
    x,y,u,v=b.x,b.y,b.u,b.v
    if name=='engraved die' and side=='south':
        # Interrupted tool cuts follow the circular rim on the inside.
        b.dab((v>.63)&(u>.24),2,126)
        b.dab((u<.2)|(v<.17),1,124)
        for cut in [[(1,5),(2,4),(2,3),(4,2),(6,2)],
                    [(8,2),(10,2),(11,4),(11,6)],
                    [(1,7),(3,10),(5,11)],[(9,10),(11,8)]]:
            v3.streak(b,cut,0,121)
        v3.streak(b,[(2,6),(3,4),(6,3)],4,132)
        v3.streak(b,[(6,2),(6,6),(5,8),(6,11)],0,121,2)
        v3.streak(b,[(3,4),(3,7),(5,8)],0,121,2)
        v3.streak(b,[(7,7),(10,5),(10,4)],0,121,2)
        v3.streak(b,[(7,9),(9,8),(10,7)],3,130)
    elif name=='gag rim':
        # Dark oxidized edge with a hammered, turned land on the front.
        if side=='south':
            b.dab(y==0,5 if e['origin'][1]>-2.4 else 4,132)
            b.dab(y==h-1,1,125)
            b.dab((x==0)&(y>=1),2,127)
            if e['origin'][0]<-.5 and e['origin'][1]>-1.55:
                b.dab((x>=2)&(y==0),5,133)
        elif side=='up':
            b.dab((v>.48)&(v<.72),1,123)
    elif name=='brow plate' and side=='south':
        b.dab(y==h-1,0,122)
        v3.streak(b,[(1,2),(4,2),(6,1),(10,1),(12,0)],1,124)
        v3.streak(b,[(4,3),(7,2),(9,2)],3,131)
        if e['origin'][0]<0:
            b.tone=b.tone[:,::-1].copy()
            b.height=b.height[:,::-1].copy()
    elif name in ('sliding pole','receiver') and h>w:
        b.dab((x==1)&(v>.18)&(v<.88),3,131)
        b.dab((x==w-2)&(v>.09)&(v<.93),1,125)
        b.dab((v>.84)&(v<.9),7,126)
    elif name=='sleeve stop' and h<=5:
        b.dab(y==0,4,131)
        b.dab(y==h-1,1,125)
        b.dab((x>=4)&(x<=6)&(y==1),3,132)
    tex.cluster(b.tone,b.height)
    hist=np.bincount(tex.RECIPES[IRON].steps[b.tone].ravel())
    center=hist.argmax()
    if np.mean(abs(tex.RECIPES[IRON].steps[b.tone]-center)<=1)<.50:
        b.tone[:]=np.clip(tex.RECIPES[IRON].steps[b.tone],max(0,center-1),min(6,center+1))
    return tex.channels(IRON,b.tone,b.height)


def energy(e,w,h,seed,f):
    # Index zero is cold. Indices 1-4 are exactly the four supplied colors.
    b=tex.Brush(w,h,'south',seed)
    n=e['name']
    if n in ('live heart','ember bed'):
        v3.melt(b,n,'south',f)
        b.tone[:]=np.array([0,1,1,2,2,3,4],dtype='B')[b.tone]
        b.height[:]=124+2*b.tone
    elif n=='breath pin':
        phase=(seed+f)%8
        b.tone[:]=1
        b.tone[0,:]=3 if phase in (2,3) else 2
        b.height[:]=124
    elif n=='brow fissure':
        b.tone[:]=1
        if f in (3,4,5):
            b.tone[:,1:3]=2
        b.height[:]=122
    else:
        b.tone[:]=1
        b.height[:]=121
    tex.cluster(b.tone,b.height)
    return b.tone,b.height


def layout(model):
    pack=[]
    for i,e in enumerate(model['elements']):
        x,y,z=np.maximum(1,np.floor(np.subtract(e['to'],e['from'])*4+.5)).astype(int).tolist()
        for side,(w,h) in zip(fast.FACES,[(z,y),(z,y),(x,z),(x,z),(x,y),(x,y)]):
            pack.append((not glow_face(e,side),-h,-w,i,side))
    rects,cold,hot={},{},{}
    x=y=3
    row=0
    allowed=np.zeros((N,N),bool)
    for seed,(shell,nh,nw,i,side) in enumerate(sorted(pack)):
        w,h,e=-nw,-nh,model['elements'][i]
        limit=N if shell else F
        if x+w+3>limit:
            x,y,row=3,y+row+6,0
        assert y+h+3<=limit
        key=i,side
        rects[key]=[x,y,x+w,y+h]
        e['faces'][side]={'uv':rects[key],'texture':int(not shell)}
        if shell:
            cold[key]=steel(e,side,w,h,seed)
        else:
            hot[key]=[energy(e,w,h,seed,f) for f in range(8)]
            allowed[y-2:y+h+2,x-2:x+w+2]=True
        x,row=x+w+6,max(row,h)
    return rects,cold,hot,allowed


def variant(element,layout):
    rects,cold,hot,allowed=layout
    tiles=cold.copy()
    # Register only new emission pigments. Keep the library audit, supported
    # chassis recipes, relief and furnace response limits unchanged.
    mat='artian_'+element
    base=tex.RECIPES[COAL]
    tex.RECIPES[mat]=tex.Recipe('101117 '+RAMPS[element],base.roughness,base.metallic,base.limit)
    tex.EMISSIVES.add(mat)
    lut=tex.RECIPES[mat].palette.copy()
    lut[0]=0
    maps={k:np.zeros((N,N)+{'albedo':(4,),'emissive':(3,),'normal':(3,)}.get(k,()),'B')
          for k in tex.CHANNELS}
    maps['normal'][:]=[128,128,255]
    maps['height'][:]=128
    maps['albedo'][:]=[12,12,16,255]
    strip=np.zeros((8,F,F,4),'B')
    for key,(x,y,x1,y1) in rects.items():
        area=np.s_[y-2:y1+2,x-2:x1+2]
        if key in hot:
            tones,heights=hot[key][4]
            tile=tiles[key]=tex.channels(mat,tones.copy(),heights.copy())
            tile.maps['emissive'][:]=lut[tones]
            for f,(levels,_) in enumerate(hot[key]):
                glow=lut[levels]
                assert tex.pixel_defects(glow,'emissive')==(0,0),(key,f)
                strip[f][area][:,:,:3]=pad(glow)
                strip[f][area][:,:,3]=32
        for k,a in tiles[key].maps.items():
            maps[k][area]=pad(a)
    maps['mer']=np.dstack([maps['metallic'],maps['emissive'].max(2),maps['roughness']])
    folder=VAR/element
    folder.mkdir(exist_ok=True,parents=True)
    # Audit the approved PNGs in place. Only populate missing assets on a clean build.
    for k,a in maps.items():
        output=folder/(k+'.png')
        if not output.exists():
            save(output,a,k)
    if not (folder/'emissive_anim.png').exists():
        save(folder/'emissive_anim.png',strip.reshape(F*8,F,4),'emissive')
    data={name:np.array(Image.open(folder/(name+'.png'))) for name in maps}
    seq=np.array(Image.open(folder/'emissive_anim.png')).reshape(8,F,F,4)
    stats=tex.audit_deai_textures(tiles,uvs=rects,atlas=data)
    assert all(np.array_equal(data[k],a) for k,a in maps.items())
    assert np.array_equal(seq,strip)
    assert np.array_equal(data['mer'],np.dstack([data['metallic'],
        data['emissive'].max(2),data['roughness']]))
    assert np.array_equal(seq[4,:,:,:3],data['emissive'][:F,:F])
    assert not np.any(data['emissive'][F:]) and not np.any(data['emissive'][:,F:])
    assert not np.any(data['mer'][:,:,1][~allowed])
    assert np.array_equal(seq[:,:,:,3]!=0,np.broadcast_to(allowed[:F,:F],(8,F,F)))
    assert not np.any(seq[:,~allowed[:F,:F],:3])
    assert all(tex.pixel_defects(im[:,:,:3],'emissive')==(0,0) for im in seq)
    assert len({im.tobytes() for im in seq})==8
    # Compare actual decoded RGB tuples, including padded pixels, with the
    # element's whitelist. No shader, maximum-channel or hue approximation.
    palette=set(map(tuple,lut.tolist()))
    assert set(map(tuple,np.unique(seq[:,:,:,:3].reshape(-1,3),axis=0).tolist()))==palette
    for key in hot:
        x,y,u,v=rects[key]
        for frame in seq:
            assert frame[y:v,x:u,:3].any(),key
    print(element,'audited',stats['faces'],'faces',flush=True)
    return data,stats


def pack_variants(model):
    plan=layout(model)
    summary={}
    for elem in RAMPS:
        maps,stats=variant(elem,plan)
        if elem==SELECTION:
            primary=maps
            report=stats
            unlit=~primary['emissive'].any(2)
        else:
            for ch in ('normal','height','roughness','metallic'):
                assert np.array_equal(maps[ch],primary[ch])
            assert np.array_equal(maps['albedo'][~plan[-1]],primary['albedo'][~plan[-1]])
            assert np.array_equal(maps['emissive'].any(2),primary['emissive'].any(2))
        diffs=int(np.count_nonzero(np.any(maps['albedo']!=primary['albedo'],axis=2)&unlit))
        assert diffs==0,elem
        summary[elem]={k:stats[k] for k in ('faces','checkers','orphans','uv_overlaps','atlas_checkers',
                                           'atlas_orphans','min_uv_det')}
        summary[elem].update(ramp=['#'+c for c in RAMPS[elem].split()],unauthorized_emission=0,
                             non_elemental_texels_changed=0,off_palette_emission=0,unlit_diffs=diffs)
    model.update(resolution=dict(width=N,height=N),textures=[],
                 texture_groups=[dict(name='Onyx • fire_blast',uuid=uid('iron'),is_material=True)])
    for i,k in enumerate(['albedo','emissive_anim','normal','height','mer',
                          'roughness','metallic','emissive']):
        name=k+'.png'
        size=F if i==1 else N
        source=(VAR/SELECTION/name).read_bytes()
        if not (T/name).exists():
            store(T/name,source)
        assert (T/name).read_bytes()==source
        t=dict(name=name,uuid=uid(k),id=str(i),width=size,height=8*size if i==1 else size,
               uv_width=size,uv_height=size,visible=True,internal=True,path='',
               file_format='png',source='data:image/png;base64,'+base64.b64encode(source).decode())
        if i==1:
            t.update(render_mode='emissive',fps=10,frame_time=2,frame_order_type='loop')
        elif i<5:
            t.update(group=uid('iron'),pbr_channel='color' if i==0 else k)
        model['textures'].append(t)
    report.update(primary=SELECTION,variants=summary,pixels_per_BB=4,padding_px=2,
                  animated_frames=8,texture_fps=10,frame_size=[F,F],emission_leaks=0,
                  animated_faces=len(plan[2]))
    report['unlit_diffs']=sum(s['unlit_diffs'] for s in summary.values())
    report['pbr_defects']=sum(s[k] for s in summary.values() for k in
        ('checkers','orphans','uv_overlaps','atlas_checkers','atlas_orphans',
         'unauthorized_emission','off_palette_emission','unlit_diffs'))
    assert report['pbr_defects']==report['unlit_diffs']==0
    return report


def build():
    model=sculpt()
    animate(model)
    stats=pack_variants(model)
    release=(json.dumps(model,ensure_ascii=False,separators=(',',':'))+'\n').encode()
    if OUT.exists():
        approved=json.loads(OUT.read_bytes())
        updated=json.loads(release)
        assert approved.pop('animations')[2:]==updated.pop('animations')[2:]
        assert approved==updated,'Only carry and draw may change in this release'
    staged=OUT.with_suffix('.staged')
    store(staged,release)
    scene=fast.BBScene(staged)
    for t in scene.bb['textures']:
        assert base64.b64decode(t['source'].split(',')[1])==(VAR/SELECTION/t['name']).read_bytes()
    audit=verify(scene)
    staged.replace(OUT)
    mirror=OUT.with_name('Gogmazios_HH_V2.bbmodel')
    if mirror.exists():
        store(mirror,release)
        assert OUT.read_bytes()==mirror.read_bytes()
        stats['v2_byte_identical']=True
    print(audit,flush=True)
    stats.update(audit)
    store(P/'deai_metrics.json',(json.dumps(stats,indent=2)+'\n').encode())
    return fast.BBScene(OUT)


class Studio(v3.Studio):
    def __init__(self,scene,element=SELECTION):
        self.scene=scene
        self.element=element
        folder=VAR/element
        self.maps={k:np.array(Image.open(folder/(k+'.png'))) for k in tex.CHANNELS}
        self.strip=np.array(Image.open(folder/'emissive_anim.png')).reshape(8,F,F,4)
        self.cache={}
        self.source_uv={tuple(e['faces']['south']['uv'][:2]) for e in scene.elements.values()
                        if e['name'] in ('live heart','ember bed')}
        self.tint=np.array(list(bytes.fromhex(RAMPS[element].split()[1])))/255.
        self.tint/=self.tint.max()

    def photo(self,size,clip,frame,angles,focus=None,span=None,style='studio',ss=1.2,margin=1.055):
        w,h=dims=tuple(round(n*ss) for n in size)
        qs,maps,mask,hits,cam=self.exposure(dims,clip,frame,angles,focus,span,margin)
        back=paper(w,h,style)
        blit=np.zeros((h,w),'B')
        lift=fast.eval_channel(self.scene.clips[clip]['firebox_lift']['position'],frame/24,[0,0,0])[1]
        strength=1.+lift/6.84
        fire=np.vstack([q[0] for q in qs if q[2]==1 and tuple(q[1][0]) in self.source_uv])
        lamp=np.mean(fire,axis=0)+[0,.3,1.55]
        # Suppress the supplied orange studio point source. The scene's
        # bounced light follows the current element and the actual fire phase.
        activity=self.strip[frame*10//24%8,:,:,:3].max()/255
        color=self.tint**1.55
        # Keep the GGX integration bounded for high-resolution plates.
        shaded=np.zeros((len(hits),3),'B')
        light=np.zeros(len(hits),'B')
        for start in range(0,len(hits),400000):
            chunk=slice(start,start+400000)
            data=hits[chunk]
            col,em=pbr.shade(qs,data,cam[0][:,2],maps,np.array([0.,0.,-1e9]))
            normal=data[:,11:14]
            # A cool strip light rakes the turned edges. No alterations to
            # the underlying albedo, masks or tangents are made here.
            graze=np.maximum(0,normal@pbr.unit(np.array([.86,.48,-.14])))**4
            edge=(1-np.maximum(0,normal[:,2]))**2
            catch=np.maximum(0,normal@pbr.unit(np.array([-.87,.42,.11])))**5
            col=col*[1.17,1.16,1.12]+(graze*edge)[:,None]*[.085,.116,.16]
            col+=(catch*edge)[:,None]*[.098,.081,.064]
            if style=='hero':
                # The edge source passes across the head, not the whole shaft.
                accent=np.exp(-np.sum(data[:,:3]**2,axis=1)/245)
                col*=1.+.33*accent[:,None]
                col+=(graze*edge*accent)[:,None]*[.074,.092,.135]
            # Keep cold specular returns from washing the blackened steel
            # out to silver. Roll off luminance, retaining hue and warm spill.
            uv=data[:,3:5].astype(int)
            dark=maps['albedo'][uv[:,1],uv[:,0],0]<115
            peak=col.max(1)
            excess=np.maximum(0,peak-.098)
            rolloff=(.098+.099*excess/(excess+.099))/np.maximum(peak,.098)
            col[dark]*=rolloff[dark,None]
            if strength>0:
                offset=lamp-data[:,:3]
                distance2=np.sum(offset**2,axis=1)
                incidence=pbr.dot(pbr.unit(offset),normal)[:,0]
                power=(.065+incidence)*activity**2*strength**2*4.4/(distance2+16)
                col+=power[:,None]*color
            burning=em.any(1)
            col[burning]=em[burning]*1.21
            light[chunk]=np.uint8(np.clip(em.max(1)*255,0,255))
            shaded[chunk]=srgb(col)
        back[mask]=shaded
        blit[mask]=light
        result=Image.fromarray(back)
        if blit.any():
            radiance=Image.fromarray(blit)
            for radius,power in [(.31,.30),(1.28,.24),(3.1,.11)]:
                blur=radiance.filter(ImageFilter.GaussianBlur(radius*cam[0][0,0]))
                glow=Image.merge('RGB',[blur.point(lambda x:x*power*f) for f in self.tint])
                result=ImageChops.screen(result,glow)
        return result.resize(size,Image.Resampling.LANCZOS)


def hero(s):
    image=s.photo((2816,3200),SPLIT,31,(-20,10,-22),style='hero',ss=1.16,margin=1.095)
    save(P/'pbr_hero.png',image)
    print('Hero',image.size,flush=True)


def showcase(s):
    im,d=header((5184,3460),'Studio views',SUBTITLE)
    d.rectangle((0,190,5184,3460),fill='#dad7d0')
    def panel(x,y,right,bottom,*args):
        im.paste(s.photo((right-x,bottom-y),*args,ss=1.12),(x,y))
    bounds=(40,956,1700,2516,3835,5144)
    for i,(name,clip,f,angles) in enumerate([
            ('Back carry   /   Rear',CARRY,0,(170,0,0)),
            ('Drawn closed   /   Front', IDLE,0,(0,0,0)),
            ('Drawn closed   /   3/4', IDLE,9,(-34,14,6)),
            ('Playing open   /   Split front',SPLIT,31,(0,0,0)),
            ('Playing open   /   3/4',SPLIT,31,(28,14,-8))]):
        x=bounds[i]
        label(d,x+15,262,i+1,name)
        panel(x+6,299,bounds[i+1]-6,2000,clip,f,angles)
    label(d,56,2083,6,'Dragon head, forged chains and engraved gag seal')
    label(d,2143,2083,7,'Spoked wheel and five flared bells')
    label(d,4055,2083,8,'Rigid shaft, guard and talon')
    panel(46,2108,2118,3416,IDLE,9,(14,3,-28),(0,6.38,4),20.60)
    panel(2130,2108,4022,3416,IDLE,0,(-10,-6,3),(0,-3.5,1),19.45)
    panel(4034,2108,5138,3416,IDLE,0,(-32,5,0),(-1.7,-22.8,-1.85),31.6)
    save(P/'showcase_sheet.png',im)
    print('Studio',im.size,flush=True)


def motion(s):
    im,d=header((5160,2016),'Siege performance',SUBTITLE)
    shots=[
        ('Back carry',CARRY,0,(-10,1,0)),
        ('Draw swing',DRAW,18,(-10,1,0)),
        ('Drawn idle',IDLE,12,(-18,4,0)),
        ('Pre-split rumble',SPLIT,20,(-18,4,0)),
        ('Furnace surge',SPLIT,31,(-8,3,0)),
        ('Slam-shut recovery',SPLIT,173,(-18,4,0))]
    bounds=(36,860,1684,2418,3152,4342,5124)
    for i,(title,clip,f,angles) in enumerate(shots):
        left,right=bounds[i:i+2]
        label(d,left+17,280,i+1,title,dark=True)
        # Keep the same projection scale across the strip. Follow the
        # arc of the entire instrument as it clears the shoulder.
        focus=(-9.45,-.35,0) if clip==DRAW else (0,-2.6,-.8)
        shot=s.photo((right-left-12,1532),clip,f,angles,focus,73.1,
                     style='sequence',ss=1.12)
        im.paste(shot,(left+6,327))
        d.text((left+18,1936),clip,font=font(32,'thin'),fill='#cac9c5',anchor='ls')
        d.text((right-24,1936),f'F {f:03d}',font=font(36,'num'),fill=GILT,anchor='rs')
    save(P/'morph_strip.png',im)
    print('Motion',im.size,flush=True)


def channels(s):
    im,d=header((5000,1944),'Surface channels','Fire Blast    /    4 px per BB    /    +Y normals    /    2 px padding')
    dims=(805,1110)
    _,maps,mask,data,_=s.exposure(dims,SPLIT,31,(-13,6,-3))
    u,v=data[:,3:5].astype(int).T
    for i,k in enumerate(('albedo','normal','height','roughness','metallic','emissive')):
        x=45+821*i
        label(d,x+14,272,i+1,k.capitalize(),dark=True)
        bg=[93,95,101] if k!='emissive' else [17,20,25]
        value=maps[k][v,u]
        pixels=np.full((dims[1],dims[0],3),bg,'B')
        pixels[mask]=value[:,:3] if value.ndim==2 else value[:,None]
        im.paste(Image.fromarray(pixels),(x,303))
    d.text((50,1503),'Emissive strip    /    Lancet hearth',font=font(40),fill=IVORY,anchor='ls')
    d.text((4950,1503),'8 frames    ·    10 fps    ·    0.8 s',font=font(36),fill=GILT,anchor='rs')
    _,_,mask,data,_=s.exposure((596,344),SPLIT,31,(0,0,0),(0,16.7,0),11.35)
    u,v=data[:,3:5].astype(int).T
    for f,strip in enumerate(s.strip):
        a=np.full((344,596,3),[10,11,15],'B')
        lit=(u<F)&(v<F)
        rgb=np.zeros((len(u),3),'B')
        rgb[lit]=strip[v[lit],u[lit],:3]
        a[mask]=rgb
        x=46+f*616
        im.paste(Image.fromarray(a),(x,1556))
        d.text((x+17,1599),f'{f+1:02d}',font=font(31,'num'),fill='#ab9e84',anchor='ls')
    save(P/'pbr_channels_sheet.png',im)
    print('Channels',im.size,flush=True)


def variants(scene):
    im,d=header((5200,2460),'Gogma Artian    /    Five elements','Onyx Choros    ·    V3.5    ·    50° per shell')
    for i,(name,ramp) in enumerate(RAMPS.items()):
        left=42+1026*i
        colors=['#'+h for h in ramp.split()]
        s=Studio(scene,name)
        title=name.replace('_',' ').title()
        d.text((left+12,288),title,font=font(53),fill=IVORY,anchor='ls')
        for j,c in enumerate(colors):
            x=left+703+j*72
            d.rectangle((x,251,x+65,289),fill=c)
        full=s.photo((1010,1336),SPLIT,31,(-10,5,-4),style='sequence',ss=1.12,margin=1.09)
        im.paste(full,(left,335))
        # Same frame and camera on all five lancets, for direct comparison.
        detail=s.photo((1010,720),SPLIT,31,(-7,3,0),(0,16.8,.6),15.25,style='hero',ss=1.07)
        im.paste(detail,(left,1691))
        print(title,flush=True)
    save(P/'element_variants_sheet.png',im)


if __name__=='__main__':
    project=build()
    studio=Studio(project)
    if not (P/'pbr_hero.png').exists():
        hero(studio)
    if not (P/'element_variants_sheet.png').exists():
        variants(project)
    showcase(studio)
    motion(studio)
    if not (P/'pbr_channels_sheet.png').exists():
        channels(studio)
