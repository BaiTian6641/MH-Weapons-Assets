#!/usr/bin/env python3
"""Chained Acumen | Free 5 cube rig, pixel painting, readback tests and software plates."""
import sys, os, json, math, base64, hashlib, uuid
from pathlib import Path
from collections import Counter, defaultdict

sys.dont_write_bytecode = True
if not __debug__:
    raise RuntimeError("The build includes assertions. Disable -O.")
ROOT = Path(__file__).resolve().parents[1]
PRE, TEX, MODEL = ROOT/'Preview', ROOT/'Textures', ROOT/'Model/Arkveld_CB.bbmodel'
try:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
except ImportError:
    runtime = Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3'
    if runtime.is_file() and not runtime.samefile(sys.executable):
        os.execv(str(runtime), [str(runtime), '-B', *sys.argv])
    raise
sys.path.insert(0, str(ROOT/'_inputs'))
import preview_bbmodel_fast as bb
import preview_pbr as studio
import deai_mc_tex as art

P, I, S, B, L, E, C = 'arkveld_plate gothic_iron silver_filigree blade_steel dark_leather chain_energy carved_gunmetal'.split()
SNS, DRAW, AXE, BACK = 'sns_idle morph_to_axe axe_charged_loop morph_to_sns'.split()
FRAMES = {SNS:48, DRAW:58, AXE:96, BACK:48}
CARRY='back_carry_study'
# The study is evaluated separately and never exported as a fifth clip.
MOUTH,EXIT,STROKE=14.4,39.8,13.4
CX,R,Y0=(MOUTH+EXIT)/2,.735,1.72
HAND_X,CUFF_X,PHIAL_Y=CX+3.20,CX-3.20,-4.94
SADDLES=[(4.76,-.44,0),(11.64,0,.32),(18.52,.44,0)]
CHAINS=[(-10.3,-3.56,3,1.62),(-6.94,-4.91,4,1.71),(-3.57,-5.83,3,2.12),(-.17,-6.32,3,2.41)]
ZERO = [0,0,0]
SIZE, CELL, PAD = 640, 160, 2
MAPS = (*art.CHANNELS, 'mer')
SIDES = ('south','north')
material = {}
def uid(tag):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'tass/wilds/07/gawain/'+tag))

def sculpt():
    model = dict(meta=dict(format_version="5.0",model_format="free",box_uv=False),
                 name="07 · Chained Acumen  |  锁刃龙盾斧  |  V2.3",model_identifier="arkveld_cb",
                 resolution=dict(width=SIZE,height=SIZE),elements=[],groups=[],outliner=[])
    nodes = {None:model['outliner']}
    def joint(name,parent,origin=ZERO):
        assert name not in nodes
        model['groups'].append(dict(name=name,uuid=uid(name),origin=list(origin),rotation=ZERO,isOpen=False))
        nodes[name]=[]
        nodes[parent].append(dict(uuid=uid(name),children=nodes[name],isOpen=False))
        return name

    def block(bone,name,mat,x,y,z,w,h,d,a=0):
        assert w>0 and h>0 and d>0
        if name in ('choir','scythe','shield_apse') or name.endswith(('_edge','_tracer','_buttress')):
            mat=C
        material[name]=mat
        dims=np.array([w,h,d])
        c=np.array([x,y,z]).round(7)
        cube={'type':'cube','name':name,'uuid':uid(name),'origin':c.tolist(),
              'from':(c-dims/2).round(7).tolist(),'to':(c+dims/2).round(7).tolist(),
              'rotation':[0,0,a],'box_uv':False,'autouv':0,'faces':{},'color':[7,5,1,3,4,6,5][[P,I,S,B,L,E,C].index(mat)]}
        nodes[bone].append(uid(name))
        model['elements'].append(cube)

    joint('root',None)
    sword=joint('sword_root','root')
    shield=joint('shield_root','root',(CX,0,0))
    def h(*args): block(sword,*args)

    # Two hollow, four-wall square tubes and a sliding inner rod. The facing
    # lands are tangent throughout their stroke. All dimensions here are BB.
    mid=joint('handle_mid',sword,(-8,0,0))
    tail=joint('handle_tail',mid,(-14,0,0))
    # The front grip wall still meets the quillon at z=.93. More section
    # across Y gives a stout lock without moving that bearing or the sliders.
    def tube(bone,tag,mat,left,right,ry,rz,by,bz):
        x=(left+right)/2
        for k in (-1,1):
            block(bone,f'{tag}_wrap_{k}',mat,x,0,k*(rz+bz)/2,right-left,2*ry,rz-bz)
            block(bone,f'{tag}_rail_{k}',I,x,k*(ry+by)/2,0,right-left,ry-by,2*bz)
    tube(sword,'hilt',L,-8,-.31,1.03,.93,.73,.64)
    tube(mid,'drawtube',I,-14,-7.08,.73,.64,.43,.35)
    block(tail,'tail_rod',I,-17.1,0,0,6.8,.86,.70)
    tube(sword,'lock',I,-8.23,-7.13,1.27,1.13,.73,.64)
    tube(sword,'ferrule',S,-7.61,-7.26,1.30,1.17,.73,.64)
    for k in (-1,1):
        h(f'lock_latch_{k}',I,-7.86,0,k*1.15,.77,.77,.36,45)
        h(f'lock_peg_{k}',S,-7.86,0,k*1.27,.42,.42,.31,45)
    def t(*args):block(tail,*args)
    t('pommel_neck',I,-20.91,0,0,1.06,1.28,1.18)
    t('pommel_band',S,-21.33,0,0,.51,1.46,1.32)
    t('pommel_swell',I,-21.83,0,0,1.19,1.19,1.17,45)
    t('pommel_pike',I,-22.55,0,0,1.36,.75,.75)
    t('pommel_point',I,-23.21,0,0,.5,.5,.5,45)

    # Collapsible iron quillons. Artwork is authored in the folded edit pose.
    h('guard',I,.04,0,0,1.92,4.38,1.86)
    h('guard_rose',I,.18,0,1.08,1.15,1.15,.48,45)
    h('guard_saltire',S,.04,0,1.35,1.03,1.03,.43,45)
    h('guard_eye',I,.04,0,1.55,.69,.69,.4,45)
    for k,tag in ((1,'top'),(-1,'bot')):
        org=np.array([-.74,k*.99,.93])
        wing=joint('guard_'+tag+'_wing',sword,org)
        def quillon(key,mat,dx,dy,z,w,hgt,d,a=0):
            x,y,_=org+bb.matrix_zyx(0,0,k*63)@[dx,k*dy,0]
            block(wing,tag+'_'+key,mat,x,y,z,w,hgt,d,k*(63+a))
        quillon('quillon',I,0,1.24,1.22,.99,3.29,.58)
        quillon('fleury',I,.02,2.58,1.25,1.38,.77,.64,-17)
        
        if k<0:
            x,y,_=org+bb.matrix_zyx(0,0,-63)@[0,-2.6,0]
            pendant=joint('guard_pendant',wing,(x,y,1.57))
            block(pendant,'pendant_scroll',I,x-.83,y,1.8,2.16,.8,.46)
            block(pendant,'pendant_tip',S,x-1.78,y,1.83,.58,.58,.52,45)

    # Sliding diamond runs in the central slot between the two steel cheeks.
    # A pair of inclined cheeks sweeps inward to a narrow waist. The straight
    # shaft has room for the spear diamond even at maximum retraction.
    h('spine_back',P,12.88,0,-1.035,24.44,2.02,1.03)
    h('spine_front',I,12.88,0,.31,24.44,2.06,.30)
    for k in (-1,1):
        for section,x,y,w,a in [('heel',5.79,1.36,10.10,-4.4),
                                ('waist',11.67,1.01,2.70,0),
                                ('flare',16.17,1.31,6.80,5.55),
                                ('nose',22.23,1.64,5.69,0)]:
            h(f'spine_rail_{section}_{k}',B,x,k*y,-.54,w,.52,1.83-.01*('heel','waist','flare','nose').index(section),k*a)
            if section!='waist':
                h(f'spine_haunch_{section}_{k}',P,x,k*(y-.35),-1.01,w,1.05,.98,k*a)
                h(f'spine_fillet_{section}_{k}',I,x,k*(y-.27),.306,w,.86,.288+.002*('heel','flare','nose').index(section),k*a)
    h('beak_axle',P,23.68,0,.75,2.72,3.24,.58)
    h('beak_crown',P,24.95,0,.76,2.24,2.24,.53,45)
    spear=joint('blade_apex_spear',sword,(21,0,0))
    def tip(key,mat,x,y,z,*args):
        block(spear,key,mat,x,y,z-.18,*args)
    tip('spear_tang',I,23.63,0,0,7.51,1.02,.68)
    tip('spear_collar',S,26.65,0,0,.53,1.86,.67)
    tip('spear_diamond',I,27.55,0,0,1.86,1.86,.65,45)
    tip('spear_heart',I,28.96,0,0,3.53,1.53,.64)
    for k in (-1,1):
        tip('spear_bevel_'+str(k),I,29.43,k*.63,0,3.97,.45,.653+.011*k,-k*12)
    tip('spear_point',I,31.28,0,0,.69,.69,.68,45)
    # The cold chain runs inside a channel under three sliding saddles.
    vein=joint('sword_chain_vein',sword,(1.2,0,.6))
    for j in range(3):
        block(vein,f'vein_{j}',I,5.48+6.34*j,0,.61-j*.002,6.4,.91,.30-j*.004)

    for j,(x,dx,dy) in enumerate(SADDLES):
        center=x+dx
        shell=joint('blade_shell_'+str(j),sword,(center,dy,.6))
        def lamina(key,mat,u,v,z,w,ht,depth,a=0):
            block(shell,f'saddle_{j}_{key}',mat,center+u,dy+v,z,w,ht,depth,a)
        # Two angled cutting lips echo the waist. The small saddle travels
        # up by .32 BB in axe mode, leaving the dark chain channel visible.
        wing,slope=(1.33,-4.4) if j==0 else (1.035,0) if j==1 else (1.42,5.1)
        for k in (-1,1):
            lamina('runner'+str(k),P,0,k*wing,.628,6.18,.47,.336,k*slope)
            lamina('tooth'+str(k),P,-.24,k*(wing-.31),.903,5.55,.94,.286,k*(slope+2))
            lamina('quill'+str(k),P,1.55,k*(wing-.37),.91,3.04,.62,.29,k*(slope-10))
            lamina('chevron'+str(k),P,-1.01,k*.54,.928,2.38,.62,.31,k*27)
        lamina('yoke',P,-1.52,0,.914,1.25,2*wing-.32,.3,-23)
        lamina('tongue',P,1.99,.03,.916,2.10,1.06,.298,-11)
    # Separate beak halves tuck side by side on the forward axle. The swept
    # return edges fold toward the hilt, exposing the telescoping spear.
    for k,tag in ((1,'upper_hook'),(-1,'lower_beard')):
        beak=joint('beak_'+tag,sword,(24.88,.6*k,1.04))
        def horn(key,mat,x,y,z,w,ht,d,angle=0):
            block(beak,tag+'_'+key,mat,24.1+x,k*y,z,w,ht,d,k*angle)
        reach=.56 if k<0 else 0
        horn('palm',P,-.14,.81,1.285,2.12,1.52,.49)
        horn('turn',P,-1.33,1.16,1.302,1.91,1.47,.436,-11)
        horn('throat',P,-1.18,.67,1.30,1.41,.76,.42,-24)
        horn('grind',B,-.98,1.565,1.287,2.66,.54,.484,-10)
        horn('return',P,-2.51-reach/2,1.08,1.296,1.91+reach,1.01,.438,21)
        horn('keel',B,-2.54-reach/2,1.38,1.298,1.76+reach,.48,.478,23)
        horn('ridge',P,-1.85,.85,1.31,2.26,.68,.46,13)
        horn('sting',B,-3.35-reach,.68,1.30,1.39,.64,.43,39)
        horn('spur',P,-3.93-reach,.43,1.295,1.02,.34,.37,54)
        horn('hinge',S,.07,.76,1.40,.66,.66,.30,45)

    # True four-wall scabbard. Both guide planes are continuous through the
    # head. Socket planes at X = MOUTH and X = EXIT are open on the axis.
    def g(*args):block(shield,*args)
    for k,side in ((1,'front'),(-1,'back')):
        g(side+'_cheek',I,CX,0,k*1.84,EXIT-MOUTH,4.96,.58)
        g(side+'_wall',I,CX,k*2.30,0,EXIT-MOUTH,.42,3.54)
        g(side+'_rim',S,MOUTH+.54,k*2.47,0,.97,.54,3.93)
        g(side+'_jaw',B,EXIT-.89,k*2.46,0,1.70,.54,4.1)
    g('shield_apse',I,CX,-4.08,.25,15.36,3.96,3.73)
    g('choir',I,CX,-4.16,2.13,13.86,3.89,.62)
    g('scythe',I,CX+.5,-6.29,.64,8.24,1.37,3.82)
    for k,side in [(-1,'west'),(1,'east')]:
        g(side+'_buttress',I,CX+k*8.11,-3.38,.25,5.34,2.43,3.51)
        g(side+'_edge',I,CX+k*7.83,-4.94,.61,8.26,1.46,3.87,k*26)
        g(side+'_tracer',S,CX+k*7.91,-5.36,.36,7.78,.39,3.72,k*26)
    # A tapered pale frame surrounding a narrow, dark sword-shaped mortise.
    g('key_bed',P,CX,-.15,2.51,20.12,2.47,1.15)
    g('key_pommel',P,CX+4.2,-.15,3.25,4.45,4.45,1.64,45)
    g('key_stem',I,CX-.98,-.15,3.55,14.24,1.2,1.16)
    g('key_needle',I,CX-8.4,-.15,3.54,3.85,.46,.82)
    for k in (-1,1):
        g('key_ivory_'+str(k),P,CX-.45,-.15+k*1.17,3.31,16.7,1.27,1.22+.03*k,k*5)
        g('key_facet_'+str(k),S,CX-1.82,-.15+k*.86,4.01,14.1,.47,.52,k*4)
        g('key_fleur_'+str(k),I,CX+4.48,-.15+k*1.19,4.32,.96,2.74,.68+.03*k,-k*14)
    g('key_trident',I,CX+5.20,-.15,4.29,4.86,.84,.62)
    g('key_crown',I,CX+4.14,-.15,4.27,2.36,2.36,.94,45)
    g('key_seal',S,CX+4.14,-.15,4.74,.98,.98,.42,45)
    g('key_inset',I,CX+4.14,-.15,4.94,.58,.58,.38,45)
    # Compact the arc to the new bore. The three indexed levels are the
    # back rail, cable plane and white shingles. Z=2.65 seats the pistons.
    def arc(bone,name,mat,x,y,z,w,hgt,d,a=0):
        block(bone,name,mat,CX+x*R,Y0+y*R,2.65+(z-3.25)*R,w*R,hgt*R,d*R,a)
    arc(shield,'vault',I,0,3.55,1.95,15.68,5.81,2.6)
    for k,tag in [(-1,'port'),(1,'starboard')]:
        
        arc(shield,tag+'_sleeve',I,k*8.73,3.31,2.33,4.55,4.25,1.84)
        arc(shield,tag+'_shoulder',P,k*11.28,1.72,2.52,5.24,2.63,1.43,-k*39)
    arc(shield,'bridge',I,0,.59,3.31,23.8,1.24,1.41)
    arc(shield,'chain_pin',I,0,2.7,3.44,1.45,3.2,.62)
    for j,(x,y,w,a) in enumerate([(-10.1,1.38,4.46,22),(-6.49,1.98,3.98,0),
                (-3.1,2,3.74,12),(.23,2,3.6,0),(3.74,1.95,3.82,0),
                (7.2,1.53,3.87,-13),(10.68,1.03,4.25,-25)]):
        arc(shield,f'root_scale_{j}',P,x,y,4.975,w,2.97,.87+.06*(j%2),a)
    arc(shield,'clasp',I,0,.62,4.18,22.54,1.04,1.62)
    # Overlapping shingle lips have their own depth interval. Paired slides behind the Xs.
    for j,k in enumerate((-1,1)):
        for outer in (False,True):
            tag=('right' if k==1 else 'left')+('_outer' if outer else '_inner')
            X=k*(8.55 if outer else 3.17)
            dx,dy=k*(1.13 if outer else .15),(3.27 if outer else 4.12)
            bone=joint('plate_'+tag,shield,(CX+(X+dx)*R,Y0+(4+dy)*R,2.65))
            def p(name,mat,x,y,*args):arc(bone,tag+'_'+name,mat,x+dx,y+dy,*args)
            p('piston',I,X,3.29,3.5,1.44,3.57,.5)
            p('socket',I,X,4.71,4.73,1.79,1.12,2.64)
            # In the shut position the central flight feathers have to pass
            # above their neighbours. The outer flight lies under the quills.
            def plume(key,x,y,w,hgt,a,z,d,mat=P):
                p(key,mat,k*x,y,z,w,hgt,d,k*a)
            if outer:
                plume('fan',9.34,4.83,5.24,3.51,-29,6.24,1.44)
                plume('fang',11.64,2.76,4.61,2.43,-42,6.21,1.34)
                plume('bevel',10.48,5.58,6.12,1.77,-32,6.33,1.60)
                plume('rim',10.62,6.45,5.82,.60,-32,6.26,1.26,B)
                plume('lip',10.21,4.96,4.83,1.11,-31,7.03,.52)
                plume('barb',11.22,3.55,4.46,.71,-42,7.06,.45)
                plume('down',9.32,2.71,3.89,1.35,-39,6.46,1.21)
                plume('fork',10.77,1.11,2.38,.61,-51,6.50,.87)
                if k>0:
                    plume('mantle',12.90,3.46,5.31,1.79,-51,6.54,1.29)
                    plume('sickle',13.26,2.58,5.16,2.04,-55,6.32,1.51)
                    plume('claw',14.23,2.48,5.39,.86,-59,6.36,1.24,B)
                    plume('curve',14.25,-.13,4.50,2.04,-74,6.37,1.34)
                    plume('blade',15.13,-.34,4.26,.82,-78,6.33,1.11,B)
                    plume('needle',14.73,-2.60,3.12,1.52,-88,6.39,.92)
                    plume('lance',14.94,-4.30,2.80,.81,-97,6.40,.67,B)
                    plume('carina',14.45,-2.53,3.76,.72,-79,6.86,.62)
                    plume('finial',14.53,-5.76,2.37,.41,-111,6.38,.65,B)
                    plume('under',12.47,.15,4.26,1.23,-66,6.30,1.19)
                    plume('return',13.39,-1.38,3.71,.78,-72,6.66,1.12)
                    plume('quill',13.10,1.26,4.43,1.08,-62,7.10,.49)
                    plume('rachis',13.23,2.47,4.49,.93,-58,7.04,.47)
                    plume('hook',14.12,.28,2.7,.54,-73,7.02,.44)
                else:
                    plume('sabre',14.66,5.07,2.52,.47,-12,6.68,.87,B)
                    plume('crest',12.72,5.08,5.35,1.34,-25,6.48,1.29)
                    plume('keen',14.62,4.50,3.13,.61,-14,6.54,.92,B)
                    plume('slit',12.63,4.68,4.72,.83,-32,7.05,.45)
                    plume('claw',13.53,3.34,4.30,1.10,-45,6.38,1.26)
                    plume('split',13.13,2.20,4.04,.76,-46,6.39,1.10)
                    plume('needle',14.91,1.72,2.33,.52,-54,6.41,.98,B)
                    plume('barblet',13.11,3.40,3.32,.65,-50,6.98,.48)
                    plume('spur',13.98,.91,2.56,.45,-62,6.51,.91,B)
            else:
                plume('fan',3.15,6.41,4.82,4.05,-10,6.47,1.91)
                plume('root',2.24,5.32,2.83,2.46,-26,6.51,1.80)
                plume('bevel',3.05,8.65,5.19,1.81,-8,6.55,2.02)
                plume('rim',3.18,9.60,5.44,.62,-8,6.52,1.41,B)
                plume('lip',3.71,7.66,5.38,1.24,-17,7.56,.78)
                plume('overhang',5.48,8.34,4.8,1.51,-21,7.66,.74)
                plume('cutting_edge',8.47,6.86,2.5,.42,-39,7.62,.56,B)
                plume('needle',7.73,7.21,2.58,.72,-31,7.65,.62)
                plume('flash',6.38,8.63,4.49,.47,-22,7.65,.57,B)
                plume('sweep',4.99,6.40,5.19,1.56,-24,7.55,.59)
                plume('barb',6.97,5.19,3.54,.66,-35,7.63,.61)
                plume('denticle',3.31,4.85,3.93,1.52,-32,6.76,1.80)
                plume('pinion',4.92,3.91,3.52,.87,-37,7.61,.56)
                plume('tip',6.14,2.86,2.1,.46,-46,7.61,.42)
                plume('flute',2.75,6.45,4.69,1.38,-20,7.57,.69)
                plume('crest',2.65,8.89,4.86,.77,-9,7.47,.59)
                plume('slot',3.11,4.51,3.67,.96,-41,7.46,.83)
                plume('rachis',3.96,5.45,4.77,.62,-26,7.93,.49)

    # Four chains. Alternate link widths and depth planes leave an open eye.
    for i,(u,y,n,pitch) in enumerate(CHAINS):
        x=CX+u
        tag=f'chain_{i+1}'
        g(tag+'_ear',I,x,y,3.16,1.34,1.42,2.12)
        prev=shield
        for j in range(n):
            pref=tag+f'_link_{j+1}'
            prev=joint(pref,prev,(x,y,4.77))
            z=4.495+.55*(j%2)
            for sign,side in [(-1,'l'),(1,'r')]:
                block(prev,pref+'_'+side,I,x+sign*(.39-.095*(j%2)),y-pitch/2,z,.35,pitch+.02,.47)
            block(prev,pref+'_pin',I,x,y,z,1.11-.17*(j%2),.56,.55)
            y-=pitch
            block(prev,pref+'_clevis',I,x,y,z,1.07-.17*(j%2),.51,.55)
        block(prev,tag+'_spade',I,x,y-.73,z,1.29,1.29,.69,45)
        block(prev,tag+'_lancet',I,x,y-1.52,z,.91,1.54,.66)
        block(prev,tag+'_tip',I,x,y-2.36,z,.58,.58,.52,45)
    lattice=joint('chain_energy',shield,(CX,Y0+2.35*R,2.65+.5*R))
    for j,(x,y,w,ht) in enumerate([(-7.2,4.15,5,4.15),(-2.4,4.8,4.8,4.9),(2.4,4.8,4.8,4.9),(7.2,4.15,5,4.15)]):
        for k in [-1,1]:
            arc(lattice,f'cable_{j}_{k}',E,x,y,4.107+k*.031,math.hypot(w,ht)+.26,1.02,.61+j*.009,
                  k*math.degrees(math.atan2(ht,w)))
        arc(lattice,f'arc_{j}',E,x,y,4.195,1.24,1.24,.61)
    for j,x in enumerate((0,)):
        arc(lattice,f'spark_{j}',E,x,2.48,4.105,1.67,.88,.71)

    # Rear harness, designed in the folded edit pose. The forearm travels
    # along +X, with the hand closing around a transverse Y-axis bar.
    # The paired hinge lugs bear on the Y end faces of the moving arms.
    g('harness_inlay',I,CX,0,-2.115,21.25,3.78,.29)
    grip=joint('shield_grip_hinge',shield,(HAND_X,0,-2.85))
    cuff=joint('shield_cuff_hinge',shield,(CUFF_X,0,-3.09))
    def rear(bone,name,mat,x,y,z,w,hgt,d,angle=0,axis=2):
        block(bone,name,mat,x,y,z,w,hgt,d)
        model['elements'][-1]['rotation'][axis]=angle

    for k,label in ((-1,'low'),(1,'high')):
        g('grip_lug_'+label,I,HAND_X,k*2.36,-2.82,1.25,.56,1.38)
        g('grip_boss_'+label,S,HAND_X,k*2.36,-3.525,.62,.46,.29)
        rear(grip,'grip_stanchion_'+label,I,HAND_X+.92,k*1.82,-2.85,2.57,.52,.76)
        rear(grip,'grip_ferrule_'+label,S,HAND_X+1.84,k*1.73,-2.85,1.02,.38,1.04)
        # Outboard pivots leave the middle of the strap clear for the arm.
        g('cuff_foot_'+label,I,CUFF_X,k*2.635,-2.205,1.55,1.14,.29)
        g('cuff_lug_'+label,I,CUFF_X,k*2.88,-2.95,1.26,.56,1.38)
        g('cuff_boss_'+label,S,CUFF_X,k*2.88,-3.635,.65,.49,.29)
        rear(cuff,'cuff_arm_'+label,I,CUFF_X-.66,k*2.34,-3.09,1.99,.52,1.03)
        rear(cuff,'cuff_return_'+label,L,CUFF_X-2.35,k*2.38,-3.09,2.41,.68,1.23)
        rear(cuff,'cuff_keeper_'+label,S,CUFF_X-1.54,k*2.42,-3.09,.36,.74,1.33)
        rear(cuff,'cuff_turn_'+label,L,CUFF_X-3.80,k*2.15,-3.09,.92,.65,1.29,k*25)
    rear(grip,'grip_bar',L,HAND_X+1.84,0,-2.85,.92,3.70,.92)
    rear(cuff,'cuff_arch',L,CUFF_X-3.66,0,-3.09,.65,4.24,1.40)
    rear(cuff,'cuff_buckle',S,CUFF_X-4.02,0,-3.09,.35,1.08,1.08,45,0)
    rear(cuff,'cuff_buckle_inset',I,CUFF_X-4.22,0,-3.09,.29,.69,.69,45,0)
    rear(cuff,'cuff_buckle_stud',S,CUFF_X-4.37,0,-3.09,.29,.4,.4,45,0)

    # Five separately timed crystals rise off a shared recessed iron bed.
    # The bed bears against the apse, underneath the two harness pivots.
    rack=joint('rear_phials',shield,(CX,PHIAL_Y,-1.615))
    rear(rack,'rack_recess',I,CX,PHIAL_Y,-1.925,9.96,2.76,.62)
    for k,label in ((-1,'foot'),(1,'crown')):
        rear(rack,'rack_'+label,I,CX,PHIAL_Y+k*1.18,-2.47,10.37,.43,.94)
        rear(rack,'rack_wire_'+label,S,CX,PHIAL_Y+k*1.20,-2.915,9.44,.38,.29)
    for j in range(6):
        rear(rack,'rack_rib_'+str(j),I,CX+(j-2.5)*1.86,PHIAL_Y,-2.52,.41,2.31,.84)
    for j in range(5):
        x=CX+(j-2)*1.86
        crystal=joint('phial_cell_'+str(j+1),rack,(x,PHIAL_Y,-2.235))
        rear(crystal,'phial_'+str(j+1),E,x,PHIAL_Y,-2.525,1.18,1.77,.58)

    model['animations']=[animation(name) for name in FRAMES]
    return model

def ramp(t,a,b):
    p=max(0,min(1,(t-a)/(b-a)))
    return p*p*(3-2*p)

def pose(name,f):
    # One reversible mechanical schedule. Axial travel cannot start until
    # both jaws are folded and the entire sword has cleared the neck.
    idle=name==SNS
    axe=name==AXE
    carry=name==CARRY
    a=f if name==DRAW else 58*(1-f/48) if name==BACK else 58 if axe else 0
    if carry:a=40
    t=math.tau*f/FRAMES.get(name,1)
    wave=math.sin(t)
    aligned=ramp(a,19,30)
    guard=ramp(a,3,17)
    beak=ramp(a,5,16)
    point=ramp(a,12,19)
    mid=ramp(a,0,13)
    end=ramp(a,4,18)
    if carry:point=mid=end=0
    spark=ramp(a,48,55)
    drive=recoil=0
    if axe:
        drive=ramp(f,29,41)-ramp(f,58,77)
        recoil=ramp(f,17,27)-ramp(f,27,36)
    advance=STROKE*drive-.82*recoil
    sword_x=-3-17*ramp(a,13,25)+20*ramp(a,30,40)+advance
    sword_y=-6*(1-aligned)
    sword_turn=74*(1-aligned)
    shield_x=-6.22*(1-aligned)
    shield_y=5.37*(1-aligned)
    shield_turn=48*(1-aligned)
    hover=tilt=push=0
    if idle:
        sword_y+=.25*wave
        shield_y-=.19*wave
        sword_turn+=1.45*wave
        shield_turn-=1.1*wave
    if axe:
        push=1.38*drive-1.7*recoil
        hover=.24*math.sin(2*t)+.42*recoil-.39*drive
        tilt=(-30*(ramp(f,0,13)-ramp(f,17,33))-12.5*drive
              +3.3*recoil+1.55*math.sin(2*t))
    if carry:
        sword_x=EXIT+1
        sword_turn=180
        tilt=51
    tracks={}
    def key(bone,move=None,angle=None,scale=None):
        if move is not None:tracks[bone,'position']=move
        if angle is not None:tracks[bone,'rotation']=(0,0,angle)
        if scale is not None:tracks[bone,'scale']=(scale,)*3
    key('root',(push,hover,0),tilt)
    key('sword_root',(sword_x,sword_y,0),sword_turn)
    key('shield_root',(shield_x,shield_y,0),shield_turn)
    key('handle_mid',(6*(1-mid),0,0))
    key('handle_tail',(6*(1-end),0,0))
    key('guard_top_wing',angle=-63*(1-guard))
    key('guard_bot_wing',angle=63*(1-guard))
    key('guard_pendant',angle=27*(1-ramp(a,2,14)))
    key('beak_upper_hook',angle=-56*(1-beak))
    key('beak_lower_beard',angle=56*(1-beak))
    key('blade_apex_spear',(-6.92*(1-point),0,0))
    for j,(_,dx,dy) in enumerate(SADDLES):
        q=ramp(a,40+j*2,49+j*2)
        key(f'blade_shell_{j}',(dx*(q-1),dy*(q-1),0))
    for k,side in [(-1,'left'),(1,'right')]:
        for outer,part in enumerate(('inner','outer')):
            q=ramp(a,40+outer*2,54+outer*2)
            if axe:q+=.011*math.sin(4*t)
            key('plate_'+side+'_'+part,(R*k*(q-1)*(1.13 if outer else .15),R*(q-1)*(3.27 if outer else 4.12),0),
                -k*(q-1)*(8 if outer else 1.5))
    key('chain_energy',scale=spark)
    for i,(_,_,n,_) in enumerate(CHAINS):
        prev=shield_turn+tilt
        for j in range(n):
            if carry:angle=0
            elif idle:angle=wave*(2+.34*j)+math.sin(2*t)*(.17*i-.31*j)
            elif axe:
                lag=f-j*.83
                angle=2.55*math.sin(2*t)+(.9+j*.24)*wave
                angle+=(-8.4*(ramp(lag,25,39)-ramp(lag,39,50))
                        +6.5*(ramp(lag,40,52)-ramp(lag,52,64))
                        +4.8*(ramp(lag,62,75)-ramp(lag,75,89)))
            else:
                angle=(1 if name==DRAW else -1)*(9+j)*math.sin(.5*t)*math.sin(2*t-.15*j+.035*i)
            key(f'chain_{i+1}_link_{j+1}',angle=angle-prev)
            prev=angle
    # Each bail rotates about its transverse pin only. Reversing the shared
    # schedule opens the cuff first, then returns the grip to the palm.
    tracks['shield_grip_hinge','rotation']=(0,90*(1-ramp(a,4,20)),0)
    tracks['shield_cuff_hinge','rotation']=(0,-90*(1-ramp(a,7,24)),0)
    for j in range(5):
        key('phial_cell_'+str(j+1),scale=ramp(a,43+j*1.5,49+j*1.5))
    return tracks

def animation(name):
    frames=1 if name==CARRY else FRAMES[name]
    poses=[pose(name,i) for i in range(frames+1)]
    animators={}
    for bone,ch in poses[0]:
        track=animators.setdefault(uid(bone),dict(type='bone',name=bone,keyframes=[]))
        vals=np.array([p[bone,ch] for p in poses]).round(7)
        for i,v in enumerate(vals):
            if 0<i<frames and np.array_equal(v,vals[i-1]) and np.array_equal(v,vals[i+1]): continue
            point={a:str(float(x) or 0) for a,x in zip('xyz',v)}
            track['keyframes'].append(dict(channel=ch,uuid=uid(f'{name}/{bone}/{ch}/{i}'),
                time=i/24,interpolation='linear',data_points=[point]))
    return dict(name=name,uuid=uid(name),length=frames/24,snapping=24,
                loop='loop' if name in (SNS,AXE) else 'once',animators=animators)

def faces(m):
    for e in m['elements']:
        for side,face in e['faces'].items():
            yield e['name'],side,face

def layout(m,painter=None):
    if painter is None:painter=paint
    queues=[[],[]]
    for e in m['elements']:
        mat=material[e['name']]
        x,y,z=np.maximum(1,np.floor(.5+(np.subtract(e['to'],e['from']))*4)).astype(int).tolist()
        for side in bb.FACES:
            w,h=(x,y) if side in SIDES else (x,z) if side in ('up','down') else (z,y)
            face=e['faces'][side]=dict(texture=int(mat==E))
            queues[int(mat==E)].append((w,h,face,e['name'],side))
    body=canvas(SIZE)
    frames=[canvas(CELL) for _ in range(8)]
    for index,items in enumerate(queues):
        size=(SIZE,CELL)[index]
        # Adjacent islands retain separate 2px edge extensions. Test the
        # perimeter for alternating diagonal pairs before accepting a join.
        skyline=np.full(size,2,dtype=int)
        skyline[:2]=skyline[-2:]=size+1
        if not index: skyline[2:CELL+2]=CELL+2
        tables=frames if index else [body]
        def packed(batch):
            return np.concatenate([p if p.ndim==3 else p[:,:,None]
                                   for tile in batch for p in (tile[k] for k in MAPS)],axis=-1)
        checks=packed(tables)
        filled=np.zeros((size+1,size),bool)
        if not index:filled[:CELL,:CELL]=True
        for w,h,face,name,side in sorted(items,key=lambda item:(-item[1],-item[0])):
            tiles=[{k:padded(a) for k,a in painter(name,side,w,h,f).items()} for f in range(len(tables))]
            patch=packed(tiles)
            H,W=patch.shape[:2]
            heights=np.lib.stride_tricks.sliding_window_view(skyline,W).max(1)
            for start in np.argsort(heights,kind='stable'):
                top=int(heights[start])
                assert top+H<size,(index,name,top,H)
                region=checks[top-1:top+H+1,start-1:start+W+1].copy()
                region[1:-1,1:-1]=patch
                if any(art.checker(border).any() for border in
                       (region[:2],region[-2:],region[:,:2],region[:,-2:])):
                    continue
                # Do not close off a lone background texel in a packing cavity.
                occ=filled[top-2:top+H+2,start-2:start+W+2].copy()
                occ[2:-2,2:-2]=True
                if (~occ[1:-1,1:-1]&occ[:-2,1:-1]&occ[2:,1:-1]&occ[1:-1,:-2]&occ[1:-1,2:]).any():continue
                break
            else:raise ValueError('No clean placement',name,side)
            x,y=int(start)+PAD,top+PAD
            checks[top:top+H,start:start+W]=patch
            filled[top:top+H,start:start+W]=True
            for atlas,tile in zip(tables,tiles):
                for k,p in tile.items():atlas[k][top:top+H,start:start+W]=p
            skyline[start:start+W]=top+H
            face.update(uv=[x,y,x+w,y+h])
        print('Atlas',size,'used height',skyline[2:-2].max(),flush=True)
        assert skyline[2:-2].max()<=size
    return generate(body,frames)

# Track and collision data are reconstructed from the serialized project.
class Rig:
    def __init__(self,m):
        self.m=m
        self.names=[e['name'] for e in m['elements']]
        groups={g['uuid']:g for g in m['groups']}
        self.bones=[]
        self.parent=[]
        self.origin=[]
        owner={}
        def visit(nodes,parent):
            for n in nodes:
                if isinstance(n,str):
                    assert n not in owner
                    owner[n]=parent
                else:
                    g=groups[n['uuid']]
                    idx=len(self.bones)
                    self.bones.append(g['name'])
                    self.parent.append(parent)
                    self.origin.append(np.array(g['origin']))
                    assert g['rotation']==ZERO
                    visit(n['children'],idx)
        visit(m['outliner'],-1)
        self.owner=np.array([owner[e['uuid']] for e in m['elements']])
        assert len(owner)==len(self.owner) and len(set(self.bones))==len(groups)
        self.centers=np.array([e['origin'] for e in m['elements']])
        self.extents=np.array([np.subtract(e['to'],e['from'])/2 for e in m['elements']])
        assert np.allclose(self.centers,[np.add(e['to'],e['from'])/2 for e in m['elements']],rtol=0,atol=1e-8)
        self.bases=np.array([bb.matrix_zyx(*e['rotation']).T for e in m['elements']])
        self.tracks={}
        for anim in m['animations']:
            tracks={}
            for k,tr in anim['animators'].items():
                assert tr['name']==groups[k]['name']
                curves=tracks[tr['name']]=defaultdict(list)
                for key in tr['keyframes']:
                    assert key['interpolation']=='linear' and abs(round(key['time']*24)-key['time']*24)<1e-7
                    curves[key['channel']].append(key)
            self.tracks[anim['name']]=tracks
        a,b=np.triu_indices(len(self.names),1)
        other=self.owner[a]!=self.owner[b]
        self.rigid=a[~other],b[~other]
        self.pairs=a[other],b[other]

    def sample(self,clip=None,t=0):
        M=[None]*len(self.bones)+[np.eye(3)]
        T=[None]*len(self.bones)+[np.zeros(3)]
        for i,bone in enumerate(self.bones):
            curves=self.tracks.get(clip,{}).get(bone,{})
            def read(ch,default=ZERO):
                return bb.eval_channel(curves.get(ch),t,default)
            parent,p=self.parent[i],self.origin[i]
            angle=read('rotation')
            scale=read('scale',[1]*3)
            assert scale[0]==scale[1]==scale[2] and min(scale)>=0
            M[i]=M[parent]@(bb.matrix_zyx(*angle)*scale[0])
            T[i]=T[parent]+M[parent]@(p+read('position'))-M[i]@p
        mat=np.array(M)[self.owner]
        center=np.einsum('nij,nj->ni',mat,self.centers)+np.array(T)[self.owner]
        edges=(self.bases@mat.transpose(0,2,1))*self.extents[:,:,None]
        return center,edges

    @staticmethod
    def sat(center,edges,i,j):
        # Signed maximum separation on the 3 + 3 face normals and 9 cross axes.
        a,b=edges[i],edges[j]
        axes=np.concatenate([a,b,np.cross(a[:,:,None],b[:,None]).reshape(-1,9,3)],1)
        norm=np.linalg.norm(axes,axis=2)
        axes/=np.maximum(norm[:,:,None],1e-14)
        radius=np.abs(axes@a.transpose(0,2,1)).sum(2)+np.abs(axes@b.transpose(0,2,1)).sum(2)
        d=abs(np.einsum('nij,nj->ni',axes,center[i]-center[j]))-radius
        return np.where(norm>1e-13,d,-np.inf).max(1)

    def contacts(self,boxes,rigid=False):
        center,edges=boxes
        lo,hi=center-abs(edges).sum(1),center+abs(edges).sum(1)
        i,j=self.rigid if rigid else self.pairs
        active=np.linalg.norm(edges[:,0],axis=1)>1e-12
        keep=active[i]&active[j]
        total=int(keep.sum())
        for axis in (2,0,1):
            l,r=lo[:,axis],hi[:,axis]+1e-7
            keep &= (l[i]<=r[j]) & (l[j]<=r[i])
        i,j=i[keep],j[keep]
        return i,j,self.sat(center,edges,i,j),total

    def connections(self,boxes):
        i,j,d,_=self.contacts(boxes,True)
        merged=[{k} for k in range(len(self.names))]
        for a,b in zip(i[d<=1e-7],j[d<=1e-7]):
            if merged[a] is merged[b]: continue
            part=merged[a]|merged[b]
            for n in part: merged[n]=part
        return [sorted(c) for n,c in enumerate(merged) if n==min(c)]


# Pigment, relief and finish are separate. The silver damascene uses codes 16..22.
PAL={name:np.array([tuple(bytes.fromhex(c)) for c in colors.split()],np.uint8) for name,colors in {
 P:'60728c 8299b4 a2bbce bed3dd d3e2e6 dbeae9 f8f6ee',
 I:'141622 1f2331 2d3241 3b4352 505b6d 6b788a 8c98a6',
 C:'191b23 232730 303540 3c424b 49515c 5a6470 727d86',
 S:'28293a 414659 586479 788594 94a1ac b2bcbf d6dbd8',
 B:'292f45 455776 6f91aa 99b7ce bdd6e1 e1ebed f5f8f6',
 L:'201d24 28242b 302c33 40393d 514749 605456 706365',
 E:'17141f 302039 4b2c62 70449b 9f335f db4254 ff8976'
}.items()}
FINISH={P:((183,139),(14,39)),I:((126,85),(184,215)),C:((143,95),(163,209)),
        S:((104,76),(198,226)),B:((92,69),(210,232)),L:((227,208),(0,0)),E:((119,90),(0,0))}
RELIEF={P:[123,125,127,128,129,131,132],I:[123,126,128,129,130,130,130],
        C:[123,124,127,128,129,130,132],
        S:[124,126,128,129,131,132,132],B:[124,126,127,129,130,130,130],
        L:[123,125,127,128,130,131,132],E:[124,127,128,129,130,130,130]}

def stamp(rows,w,h):
    a=np.array([list(s) for s in rows.split()],int)
    return a[(np.arange(h)*len(a)//h)[:,None],np.arange(w)*a.shape[1]//w]

def script(w,h,paths,width=1):
    canvas=Image.new('L',(w,h))
    pen=ImageDraw.Draw(canvas)
    for path in paths:
        pen.line(path,fill=1,width=width)
    return np.array(canvas,dtype=bool)

# The long curve forks over a second undercut. Short pieces use a separate brush.
SHELL=(
 '455555444444 555554444444 555444444433 544444433333 444433333334 443333334444 '
 '433333444444 333444444433 344444433322 444433322223 443332222333 332222333333',
 '344455555544 444555554444 455555444443 455544444333 444444333333 444333333334 '
 '333333344444 333344444433 333444433333 344433333322 433332222222 333222223333',
 '444444444455 444444445555 433344455555 333344444555 333333444444 334433334444 '
 '344444333333 444444444333 433334444444 333333333344 322222233333 222333322222')
DABS=[('..++++..','+++.....','......--','..-----.'),('...+++','..++..','++....','...---'),
      ('....++..','..+++++.','++......','....--..','..---...'),('..--..','----..','....++','..+++.')]

def frost(name,side,w,h,seed):
    y,x=np.indices((h,w))
    u,v=(x+.5)/w,(y+.5)/h
    left=name.startswith('left')
    b=art.Brush(w,h,side,seed)
    if side in SIDES:
        a=stamp(SHELL[seed%3],w,h)
        if name.startswith(('left_','right_')):
            # The low part of each vane grows out of blue shale. The raised
            # shaft splits into two long, ivory ridges just before the tip.
            if name.endswith(('_fan','_fang','_root','_mantle','_down','_sickle')):
                a=stamp('4444444444445555 3334444455555544 3333444555544433 '
                        '2233444444443333 2334444333333344 3344433333444444 '
                        '3344333344444333 3343333443333222 3333444333322222 '
                        '3334433322211222 2333332222222333 2232222233333333',w,h)
            elif name.endswith(('_bevel','_lip','_rachis','_overhang','_crest','_flute')):
                a=stamp('3444445555555555 4445555555444444 5555544444444445 '
                        '4444444333344455 3333333344444444 2233444444443333',w,h)
            else:
                a=stamp('333444445555 334445555444 334444444444 233333333344 223333334444',w,h)
        if name.startswith('root_scale'):
            a=stamp(SHELL[2],w,h)
            a[(v<.27)&(u<.7)]=2
            a[(v>.75)&(u>.6)]=2
        if name.startswith('saddle_'):
            a=stamp('33444445555555444433 44445555544444443332 43333333444444333221 32222233333333222111',w,h)
            if name.endswith('-1'):a=a[::-1].copy()
            if 'yoke' in name or 'tongue' in name:
                a=stamp('34444433 34445544 33344443 22333332 11223333',w,h)
            if 'runner' in name:a=stamp('555555544444554444 333444444444444333 222233333333333322',w,h)
        if name.startswith('key_'):
            a=stamp('34445555 44445554 44334444 43333344 33222333 33222222',w,h)
        if 'beak' in name or '_turn' in name or 'beard' in name:
            a=stamp('333344444555 333334445555 433334445555 443333444455 444433344445 344443334444 334444333444 233444433344',w,h)
        if side=='north': a=np.maximum(a-1,1)
    else:
        a=np.rint(3.08+art.LIGHT[side]+.55*np.cos(4*u+2*v)-.68*v).astype(int)
    b.tone[:]=a
    if min(w,h)>=4 and not name.startswith(('left_', 'right_')):
        for j in range(1+w*h//67):
            b.stamp(b.rng.randrange(-2,max(1,w-3)),b.rng.randrange(-1,max(1,h-1)),b.rng.choice(DABS),art.SOFT)
    a=np.clip(b.tone.astype(int),a-1,a+1).clip(1,5)
    if min(w,h)>=10 and side in SIDES:
        b.tone[:]=a
        b.stamp(w//5,h//2,('.........--','......----.','..----.....','++.........'),
                {'-':(-1,-1),'+':(1,1)})
        a=b.tone.astype(int)
        a[(v<.25)&(u>.18)&(u<.52)&(a==5)&(x>=2)&(y>=2)&(x<w-2)]=6
    if name.startswith(('left_','right_')):
        if side in SIDES:
            if name.endswith(('_fan','_root','_mantle','_down','_fang','_sickle','_slot')):
                a=np.maximum(1,a-1)
            elif name.endswith(('_lip','_flute','_crest','_overhang','_bevel','_rachis')):
                a[(v>.64)&(u<.67)]=2
                a[(v<.35)&(u>.45)]=5
            elif name.endswith(('_sweep','_hook','_barb','_pinion','_quill')):
                a[(v>.54)&(u<.46)]=2
        elif side in ('down','east','west'):
            a=np.maximum(a-1,1)
    if left: a=a[:,::-1]
    if (name.startswith(('upper_hook','lower_beard','beak_')) or
            name.startswith('saddle_') and 'chevron' in name) and side in SIDES:
        a=stamp('44455555444 33444444444 23333333444 22333344445 23334445555',w,h)
        if 'beard' in name or name.endswith('-1'):a=a[::-1]

    # Keep the small plates from splitting into alternating bands.
    mode=np.bincount(a.ravel()).argmax()
    if (abs(a-mode)<=1).mean()<.71: a=a.clip(mode-1,mode+1)
    return a

def hide(name,side,w,h):
    if name.startswith('hilt_wrap') and side in SIDES:
        strap=stamp('2233344433322233444333322333444 3344433332223344433222333444333 '
                    '4443333222334443332223344433322 3333322233444333222334443332223 '
                    '3332223344433322233444333222334 3222334443332223344433322233444 '
                    '2233444333222334443332223344433 3344433322233444333222334443332',w,h)
        strap[:,1:3]=2
        return strap
    if name=='grip_bar':
        # The crossed wraps run along the transverse bar, with a worn outer roll.
        return stamp('2332 2454 3542 4311 2134 1443 3432 3211 2134 1444 3542 4311 2144 2432 2322',w,h)
    if name.startswith('cuff_'):
        strap=stamp('122333 142234 144234 133234 231134 242234 144334 143334 133224 233224 244224 144234 133224 133334 244334 143224 122224',w,h)
        if side in ('east','west'):strap=stamp(
            '222222 233344 433324 433324 333324 533224 533234 333334 433334 433334 '
            '333334 533224 533224 333234 433334 433324 223324',w,h)
        if side in ('north','west'):strap=strap[:,::-1]
        return strap
    if side in ('east','west'): return stamp('2233 3333 3322 2211',w,h)
    a=stamp('233333444333 333444433333 333333333333 332223333332 222222222222',w,h)
    for x in ((-2,6,15) if name=='long_wrap' else (0,7,14,21,27)):
        for i,row in enumerate(('...21..','..2144.','32144..','2133...','133....')):
            for j,c in enumerate(row):
                if c!='.' and 0<=x+j<w and i<h: a[i,x+j]=int(c)
    if side in ('down','north'): a=a[:,::-1]-1
    a=a.clip(0,5)
    if side in SIDES:
        a[:,1:3]=19
        a[:,-3:-1]=18
    return a

def knot(name,w,h):
    # Over-under turns on the choir and the underside of the shield, in texel space.
    paths=[]
    if name in ('choir','shield_bed','shield_apse'):
        mid=w//2
        def pt(x,y):return int(round(x*(mid-1)/26)), int(round(y*(h-1)/19))
        for route in [[(0,3),(5,3),(11,9),(16,9),(22,3),(19,0),(15,0),(8,7),(4,7),(0,11)],
                      [(1,16),(5,12),(12,12),(17,17),(20,17),(23,14),(23,10),(20,7)],
                      [(4,19),(8,15),(11,15),(15,19)],
                      [(24,1),(24,4),(19,9),(14,14),(10,10),(10,6),(14,2)],
                      [(0,14),(2,14),(6,10)]]:
            path=[pt(*p) for p in route]
            paths.extend([path,[(w-1-x,y) for x,y in path]])
    elif name in ('guard','top_quillon','bot_quillon','pommel','guard_rose','pendant_scroll'):
        for y in range(-1,h,9):
            paths+=[[(0,y+1),(w-2,y+6),(w-2,y+8),(1,y+4),(1,y+1)],
                    [(w-1,y),(w-1,y+2),(0,y+8)]]
    elif name.endswith(('_edge','_cut')) or name in ('scythe','upper_channel','sword_socket'):
        paths=[[(0,1),(w//3,1),(w//3+3,h-2),(w*2//3,h-2),(w*2//3+3,1),(w-1,1)],
               [(2,h-2),(6,h-2),(9,1),(w-5,1),(w-2,h-2)]]
    elif name.endswith(('buttress','barb','langet','fleury')) or name=='cross_shadow':
        paths=[[(0,h//2),(w//2,0),(w-1,h//2),(w//2,h-1),(0,h//2)]]
    if not paths:return None
    single=script(w,h,paths)
    # Lay a fine highlight next to each diagonal so it's a connected thread.
    return single | np.pad(single[:,:-1],((0,0),(1,0)))

def metal(name,side,w,h,mat,seed):
    y,x=np.indices((h,w))
    u,v=(x+.5)/w,(y+.5)/h
    vertical=h>w
    a,b=(v,u) if vertical else (u,v)
    lit=side in ('south','up','west')
    if name=='harness_inlay' and side=='north':
        # Interlocking pointed arches. Leave the strap lands and the central
        # quatrefoil legible with the grip in either position.
        x0=abs(x-w//2)
        y0=abs(y-h//2)
        c=np.where(x0<37,2,1)
        c[(y0<=4)&(x0<34)]=3
        c[((x0>=9)&(x0<16))|((x0>=18)&(x0<=24))]=4
        c[(x0<=8)&(x0+y0<10)]=1
        c[(x0>=26)&(y0>=3)]=2
        c[(x0+y0>=5)&(x0+y0<=6)]=19
        c[(x0+y0<=2)]=18
        c[(y0==6)&(x0>=7)&(x0<=28)]=18
        c[(y0==5)&(x0>=9)&(x0<=23)]=2
        c[(x0+y0>=32)&(x0+y0<=33)]=19
        c[(x0-y0>=27)&(x0-y0<=28)]=17
        c[(x0>=36)&(x0<=39)&(y0<=1)]=19
        return c
    if mat==I and name.startswith(('grip_','cuff_','rack_')):
        # Cold hammered stanchions, polished pivot rims and five dark wells.
        if name=='rack_recess' and side=='north':
            c=np.full((h,w),1)
            for i in range(5):
                px=(i-2)*1.86*4+w/2
                x0,y0=abs(x+.5-px),abs(y+.5-h/2)
                c[(x0<3)&(y0<4)]=0
                c[(x0<2.5)&(y0>2.5)&(y0<=4.5)]=3
                c[(x0<2.5)&(x0+y0>1.8)&(x0+y0<3.5)]=2
            return c
        if name=='rack_crown' or name=='rack_foot':
            return stamp('33344555444333333444433445554333 22223333333222222233322223333222 11112222211111111222111111111122',w,h)
        if name.startswith('rack_rib'):
            return stamp('44 33 32 31 21 22 32 43 44',w,h)
        if 'inset' in name:return stamp('111 221 112',w,h)
        if 'lug' in name:return stamp('345554 233333 112222',w,h)
        return stamp('4445544433 3344433222 2222333322 1111222332',w,h)
    if mat==S and name.startswith(('cuff_','grip_','rack_')):
        return stamp('566655 445554 233444 123334',w,h)
    if mat==C:
        # Hammered flats, two short polishing passes, and the lower lip
        # catching light under an incised interlaced chain. No silver ink.
        c=np.rint(2.62+.47*np.cos(4*u+1.7*v)+.41*art.LIGHT[side]-.5*v).astype(int)
        if name.endswith('_tracer'):
            return np.where(b<.48,5,4)
        if side not in SIDES:return c
        if name in ('shield_apse','choir'):
            mid=(w-1)/2
            def weave(route):
                path=[(round(x*mid/27),round(y*(h-1)/15)) for x,y in route]
                return script(w,h,[path,[(w-1-i,j) for i,j in path]],2)
            first=weave([(0,3),(5,3),(9,7),(14,7),(20,1),(24,1),(24,5),
                         (18,11),(12,11),(8,7),(5,7),(0,12)])
            second=weave([(2,14),(10,14),(16,8),(16,4),(12,0),(8,0),
                          (8,3),(14,9),(19,14),(22,14),(27,10)])
            groove=(first|second)
            groove[(abs(x-mid)>16)&(v>.35)&(v<.6)&~first]=False
            groove[(abs(x-mid)<12)&(v>.52)&(v<.75)&~second]=False
        elif name.endswith('_buttress'):
            groove=script(w,h,[[(0,h-2),(5,2),(w-6,2),(w-1,h-3)]],2)
        else:
            groove=script(w,h,[[(0,h-3),(w//4,h-3),(w//4+2,h-5),
                               (w-7,h-5),(w-4,h-3),(w-1,h-3)]],2)
            c[y==h-1]=4
        lip=np.pad(groove[:-1],((1,0),(0,0)))&~groove
        # The cuts turn through 45 degrees. Extend the chased lip in the
        # direction of the tool so no single diagonal texel breaks the line.
        lip |= np.pad(lip[:,:-1],((0,0),(1,0)))
        c[groove]=1
        c[lip]=4
        c[lip&((u<.28)|((u>.56)&(u<.75)))]=5
        return c
    if mat==I:
        p=2.12+.66*np.cos(a*4+b*2)-.48*b+art.LIGHT[side]*.66
        c=np.rint(p).astype(int).clip(0,4)
        if 'vault' in name or 'sleeve' in name or 'piston' in name: c=np.maximum(c-1,0)
        if min(w,h)>=3:
            c[(b<.18)&(a<.7)]=4 if lit else 3
            c[(b>.77)&(a>.31)]=0
            c[(b>.85)&(a>.58)&(a<.83)]=2
        if side in SIDES and name not in ('choir','shield_bed','shield_apse','vault') and min(w,h)>=4:
            t=a+(.14+.23*(seed%3))*b-(.26+.15*(seed%4))
            c[abs(t)<.115]=3
            c[(abs(t)<.068)&(b<.65)]=4
            c[(abs(t)<.032)&(b<.48)]=6 if lit else 5
        if side in SIDES:
            if name=='spear_heart':
                c=stamp('34555554333344 22333223333323 11441114411122 01223441144112 12221122211123 33334444333334',w,h)
            elif name=='spear_diamond':
                c=stamp('55555444 52222224 52444424 52411424 42411423 42444423 42222223 44333333',w,h)
            elif name.startswith('spear_bevel'):
                c=stamp('4444445566655333 2223333333322222',w,h)
                if name.endswith('-1'):c=c[::-1]
            elif name=='spear_tang':
                c=stamp('3343444554433222 1111222221334333 1122111111122222 2333322233332233',w,h)
            elif name=='key_stem':
                c=stamp('3333444444444443333333322 1211222222222223222223322 1111111112221111111111111 2333344444433322222111222 2222222222222233333333333',w,h)
            elif name=='key_crown':
                c=stamp('344444333 421111124 412222214 411233214 412342114 412232214 412222214 421111124 344444443',w,h)
            elif name.endswith('cheek'):
                c=stamp('544333222222222223334445 344222222222222222222443 233322222222222222223332 222333222222222222233322 122222111111111111222221 333322222222222222233333 333443333333333333344443 111222222222222222222111',w,h)
                c[((x==3)|(x==4)|(x==w-5)|(x==w-4)) & (v>.12)&(v<.88)]=18
                c[((x==0)|(x==1)|(x==w-1))&(v<.58)]=4
            elif name.startswith(('pommel_','spear_')):
                c=stamp('3444444443444 2222233222223 1122211111111 1233333322222',w,h)
        if name.startswith('vein_'):
            c=stamp('11222222211122222211122 22234432222333432223332 '
                    '23332223332222223333222 11222222211222222211122',w,h)
        if name.startswith('drawtube') or name=='tail_rod':
            c=stamp('333444444333332233345543 222222222111222211222222 111111122111122111111111 222233333222222233333333',w,h)
            if side in SIDES+('up','down'):
                c[:,1:3]=19
                c[:,4:6]=2
        if name.startswith('chain_') and side in SIDES:
            if name.endswith(('_pin','_clevis')):
                c=stamp('34553 12221',w,h)
            elif name.endswith(('_l','_r')):
                c=stamp('22 34 23 12 24 35 22 12',w,h)
                if name.endswith('_l'): c=c[:,::-1]
            elif name.endswith('_spade'): c=stamp('33455 23445 12234 11223 22234',w,h)
            elif name.endswith('_lancet'): c=stamp('2223 4213 4313 4312 3212 3212 3322',w,h)
            elif name.endswith('_tip'):c=stamp('443 323 222',w,h)
        if side in SIDES:
            inlay=knot(name,w,h)
            if inlay is not None:
                c[np.pad(inlay[:-1,:],((1,0),(0,0)))]=0
                c[inlay]=16+np.rint(3.18+1.19*np.cos(6*a+3*b)-.52*b)[inlay].astype(int)
                if name=='pendant_scroll':
                    c=stamp('442114422 214441144 442114422',w,h)
                    c[c==4]=20
                if name.endswith('_quillon'):
                    c=stamp('2222 4334 3223 1321 1331 3113 3223 1331 1331 3223 3223 1331 2222',w,h)
                    c[c>=3]=4
                if name=='guard':
                    c=stamp('22233444 23333443 33334433 34444332 34333222 43222223 '
                            '32223334 23333444 33334433 34444332 34333222 43222223 '
                            '32223334 23333444 33334433 34444332 34333222 43222223',w,h)
    else:
        c=np.rint(3.7+1.2*np.cos(3.9*b-.17+1.3*a)+.7*art.LIGHT[side]).astype(int)
        if name.startswith('beard') or name in ('keel_grind','scythe_wire'): b=1-b
        t=a+.34*b-(.38+.08*(seed%6))
        c[abs(t)<.14]=5
        c[abs(t)<.069]=6
        c[(b<.23)&(a<.72)]=6 if lit else 4
        c[(b>.81)&(a>.24)]=1
        if name in ('sickle_flash','beak_back','hook_grind','beard_grind','beard_keen','hook_return') and side in SIDES:
            c=stamp('4555556666 3344455666 1233444555 1233334455 2333344445 2333444455 3344455556 3445555666',w,h)
            if 'return' in name: c=c.T[::-1].copy().T
        if name.endswith('_lancet') and side in SIDES:
            c=stamp('222 233 234 245 345 346 236 135',w,h)
        if name.startswith('rose') or name.endswith(('_finial','_saltire')):
            c=stamp('55555566 54444456 54222456 54233455 54334455 54444444 34444443 22333332',w,h)
        if side in ('down','east','north'):c=np.maximum(0,c-1)
        if name.startswith(('left_','right_','upper_hook','lower_beard')):
            c=stamp('444445555555 344445555444 334444433333 223333333334',w,h)
            if name.startswith('left_'):c=c[:,::-1]
            if name.startswith('lower_beard'):c=c[::-1]
    return c

def charge(name,side,w,h,frame):
    y,x=np.indices((h,w))
    i=int(name.split('_')[1])
    if name.startswith('arc_') and side in SIDES:
        c=stamp('0110 1221 1221 0110',w,h)
        c[c==2]=(5,6,5,4,3,3,4,5)[(frame-i*2)%8]
        return c
    if name.startswith('phial_'):
        # Pulses move from heel to toe. Chamfered indigo glass encloses a
        # narrower two-pixel luminous inclusion.
        level=(4,5,6,5,4,3,3,4)[(frame-i)%8]
        c=stamp('00110 01220 12331 12331 12221 01220 00110',w,h)
        c[c==3]=level
        c[c==2]=max(2,level-1)
        return c
    if name.startswith('cable'):
        p=(x+.5)/w
        if name.endswith('-1'): p=1-p
        dist=abs((p*.66+.15+i*.25-frame/8+.5)%1-.5)
        c=np.select([dist<.068,dist<.15,dist<.28],[6,5,4],3)
        if side in ('up','down','east','west'): c=c-1
        c[(y==0)|(y==h-1)]=0
        if h<3: c[:]=2
    else:
        c=np.full((h,w),[6,5,4,3,2,3,4,5][(frame-i*2)%8])
        if min(w,h)>=4:
            c[(y==0)|(x==w-1)]=1
            c[(y==h-1)|(x==0)]=0
    return c


def key_of(a):
    return art._rgb_key(a) if a.ndim==3 else a

def knit(a):
    """Join clipped ends of single-pixel brush strokes without blurring the palette."""
    a=np.ascontiguousarray(a)
    if a.ndim==2:
        art.cluster(a,a)
        return a
    for _ in range(32):
        lone=art.singles(key_of(a))
        bad=np.logical_or.reduce([art.checker(ch) for ch in a.transpose(2,0,1)])
        if not (lone.any() or bad.any()):return a
        for y,x in zip(*np.nonzero(lone)):
            value=a[y,x].astype(int)
            q=min(art.neighbors(y,x,*a.shape[:2]),key=lambda p:int(((a[p]-value)**2).sum()))
            a[y,x]=a[q]
        for y,x in zip(*np.nonzero(bad)):
            a[y,x]=a[y,x+1]
    raise ValueError('Unresolved pixel junction')

def normal(z):
    return art.normals(z)

def paint(name,side,w,h,f):
    mat=material[name]
    seed=int(hashlib.sha256((name+'/'+side).encode()).hexdigest()[:8],16)
    if mat==P: code=frost(name,side,w,h,seed)
    elif mat==L:code=hide(name,side,w,h)
    elif mat==E:code=charge(name,side,w,h,f)
    else:code=metal(name,side,w,h,mat,seed)
    if side=='north': code=code[:,::-1]
    code=knit(code.astype(np.uint8))
    if name=='spine_back' and side=='north':
        y,x=np.indices(code.shape)
        cut=(x+abs(y-h//2)*2)%27
        code[(cut<3)&(x>4)]=33
        code[(y>=h//2-1)&(y<=h//2+1)&(x>w*.37)]=32
        code[(y==h//2-1)&(x>w*.48)]=35
        code=knit(code)
    if mat==P:
        for border in (code[0],code[-1],code[:,0],code[:,-1]):
            border[border==6]=5
        code=knit(code)
    # Keep every facet readable at one texel per pixel. On tiny surfaces
    # bring secondary chips back toward the dominant value.
    if mat!=E:
        mode=np.bincount(code.ravel()%16).argmax()
        if (abs((code%16).astype(int)-mode)<=1).mean()<.61:
            code=knit((code//16*16+(code%16).clip(max(0,mode-1),min(6,mode+1))).astype(np.uint8))
    rgb=PAL[mat][code%16]
    z=np.array(RELIEF[mat],np.uint8)[code%16]
    steel=code>=32
    silver=(code>=16)&~steel
    rgb[steel]=PAL[B][code[steel]-32]
    z[steel]=124
    rgb[silver]=PAL[S][code[silver]-16]
    z[silver]=np.where(code[silver]>=20,134,132)
    if name.startswith(('vein','phial_')):z[:]=129
    if mat==C and side in SIDES:
        z[code==1]=123
        z[code==4]=130
        z[code==5]=131
    z=knit(z)
    rough,metalness=np.zeros_like(z),np.zeros_like(z)
    for label,mask in ((mat,~(silver|steel)),(S,silver),(B,steel)):
        if not mask.any():continue
        wear=np.clip((z[mask].astype(float)-122)/12,0,1)
        for dst,(lo,hi) in zip((rough,metalness),FINISH[label]):
            dst[mask]=np.rint(lo+(hi-lo)*wear)
    emission=np.zeros_like(rgb)
    if mat==E:
        rgb=knit(rgb)
        hot=(rgb!=PAL[E][0]).any(2)&(rgb!=PAL[E][1]).any(2)
        emission[hot]=rgb[hot]
    mer=knit(np.stack([metalness,emission.max(2),rough],2))
    assert np.array_equal(mer[:,:,1],emission.max(2)),(name,side,f)
    return dict(albedo=rgb,height=z,normal=normal(z),roughness=mer[:,:,2],
                metallic=mer[:,:,0],mer=mer,emissive=emission)

def canvas(n):
    return {k:np.broadcast_to(np.array(value,np.uint8),(n,n)+np.shape(value)).copy()
        for k,value in dict(albedo=[18,24,41],normal=[128,128,255],roughness=216,
            metallic=0,height=128,mer=[0,0,216],emissive=[0,0,0]).items()}

def padded(p):
    return np.pad(p,[(PAD,PAD)]*2+[(0,0)]*(p.ndim-2),mode='edge')

def generate(body,frames):
    # The static atlas is cold. The shared corner is composed only by the lens.
    strip={k:np.vstack([frame[k] for frame in frames]) for k in MAPS}
    strip['anim']=np.dstack((strip['albedo'],np.where(strip['emissive'].max(2)>0,32,255).astype(np.uint8)))
    return body,strip

def texpath(i,k):
    return TEX/('emissive_anim.png' if k=='anim' else ('chain_' if i else '')+k+'.png')

def save(m,atlases):
    for i,atlas in enumerate(atlases):
        for k,p in atlas.items():
            art.save_channel(texpath(i,k),'albedo' if k=='anim' else k,p)
    m['texture_groups']=[dict(name=label,uuid=uid(label),is_material=True,material_config={})
                         for label in ('Gawain / Chitin & steel','Dragon lattice / 10 fps')]
    m['textures']=[]
    for chan in ('color','normal','height','mer'):
        for i,n in enumerate([SIZE,CELL]):
            path=texpath(i,('anim' if i else 'albedo') if chan=='color' else chan)
            t=dict(name=path.name,uuid=uid(path.name),id=str(len(m['textures'])),internal=True,path='',
                   visible=True,group=m['texture_groups'][i]['uuid'],pbr_channel=chan,file_format='png',
                   width=n,height=n*(8 if i else 1),uv_width=n,uv_height=n,
                   source='data:image/png;base64,'+base64.b64encode(path.read_bytes()).decode(),
                   render_mode='emissive' if i and chan=='color' else 'default')
            if i:t.update(fps=10,frame_time=2,frame_order_type='loop')
            m['textures'].append(t)
    payload=(json.dumps(m,ensure_ascii=False,separators=(',',':'))+'\n').encode()
    MODEL.write_bytes(payload)
    MODEL.with_name('Arkveld_CB_V2.bbmodel').write_bytes(payload)

def reread(m,generated):
    loaded=[]
    for i,atlas in enumerate(generated):
        data={}
        for k,p in atlas.items():
            with Image.open(texpath(i,k)) as img:data[k]=np.array(img)
            assert np.array_equal(p,data[k])
        loaded.append(data)
    assert len(m['textures'])==8 and len(m['texture_groups'])==2
    for i,t in enumerate(m['textures']):
        group=m['texture_groups'][i%2]
        chan=['color','normal','height','mer'][i//2]
        assert group['is_material'] and t['group']==group['uuid'] and t['pbr_channel']==chan
        assert t['name']==texpath(i%2,('anim' if i else 'albedo') if chan=='color' else chan).name
        assert base64.b64decode(t['source'].split(',')[1])==(TEX/t['name']).read_bytes()
        assert t['width']==t['uv_width']==t['uv_height']==(CELL if i%2 else SIZE)
        assert t['height']==(CELL*8 if i%2 else SIZE)
        if i%2: assert t['frame_time']==2 and t['fps']==10 and t['frame_order_type']=='loop'
    assert m['textures'][1]['render_mode']=='emissive'
    assert np.array_equal(loaded[1]['anim'][:,:,3],np.where(loaded[1]['emissive'].max(2)>0,32,255)) and np.array_equal(loaded[1]['anim'][:,:,:3],loaded[1]['albedo'])
    assert len(set(a.tobytes() for a in np.split(loaded[1]['emissive'],8)))==8
    assert not loaded[0]['emissive'].any() and not loaded[0]['mer'][:,:,1].any()
    return loaded


def verify_rig(m):
    """V2.2 baseline including the eight harness groups. New cubes may be
    added within a group without changing a pivot, parent or animation."""
    def tree(nodes):
        return [(n['uuid'],tree(n['children'])) for n in nodes if isinstance(n,dict)]
    def signature(value):
        return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    expected=dict(groups='755abe0b5556c95a97d758310a83e5332ddcdc1fac8a2d156666be2c19c17c19',
                  hierarchy='622be221acd15c85f784b3864cf72ead2946dfd5834b349a378e69cfe5f25e2f',
                  animations='e85e75d8bb73e543080a54c1e134f4ab9c79e0b8d1f565487f7a41d2bfae5ee4')
    result=dict(groups=signature(m['groups']),hierarchy=signature(tree(m['outliner'])),
                animations=signature(m['animations']))
    assert result==expected, 'V2.2 rig or animation changed'
    return result


def audit_surfaces(m,atlases):
    """Run the supplied independent validator on the actual atlas and all
    eight ticks. Register local palettes including the few two-metal faces."""
    limits={P:56,I:55,C:40,L:35,B:82,S:72,E:64}
    def recipe(mat,accent=None):
        label=mat if not accent else mat+'_'+accent
        colors=PAL[mat]
        extras=()
        rough,metal=FINISH[mat]
        if accent:
            # Place an accent on the closest step of the base pigment by luma.
            luma=np.array([.2126,.7152,.0722])
            extras=tuple(abs((PAL[accent]@luma)[:,None]-colors@luma).argmin(1))
            colors=np.vstack([colors,PAL[accent]])
            rough+=FINISH[accent][0]
            metal+=FINISH[accent][1]
        art.RECIPES[label]=art.Recipe(' '.join(c.tobytes().hex() for c in colors),
            (min(rough),max(rough)),(min(metal),max(metal)),limits[mat] if not accent else 80,extras)
        return label
    art.EMISSIVES.add(E)
    art.MATTE_FACES.update((P,L))
    for mat in PAL:recipe(mat)
    art.RECIPES['unlit_glass']=art.RECIPES[E]
    extras={P:B,I:S,L:S}
    for mat,accent in extras.items():recipe(mat,accent)
    def check(atlas,index):
        tiles,uvs={},{}
        data={k:atlas[k] for k in art.CHANNELS}
        data['albedo']=np.dstack([atlas['albedo'],np.full_like(atlas['height'],255)])
        for n,side,face in faces(m):
            if face['texture']!=index:continue
            x,y,X,Y=uvs[n,side]=face['uv']
            maps={k:v[y:Y,x:X] for k,v in data.items()}
            mat=material[n]
            if mat==E and (maps['albedo'][:,:,:3,None]==PAL[E][:2].T).all(2).any(2).all():
                mat='unlit_glass'
            if mat in extras and (maps['albedo'][:,:,:3,None]==PAL[extras[mat]].T).all(2).any():
                mat+='_'+extras[mat]
            tiles[n,side]=art.Tile(mat,maps,np.zeros((Y-y,X-x),bool))
        return art.audit_deai_textures(tiles,uvs=uvs,atlas=data)
    cold=check(atlases[0],0)
    ticks=[check({k:v[f*CELL:(f+1)*CELL] for k,v in atlases[1].items()},1) for f in range(8)]
    return dict(body=cold,ticks=ticks)


def check_motion(m):
    rig=Rig(m)
    elems=m['elements']
    assert all(e['type']=='cube' and set(e['faces'])==set(bb.FACES) for e in elems)
    assert len({e['uuid'] for e in elems+m['groups']})==len(elems)+len(m['groups'])
    rotations=np.array([e['rotation'] for e in elems])
    assert np.count_nonzero(rotations,axis=1).max()==1
    ortho=int((rotations%90==0).all(1).sum())
    minimum=round(float(rig.extents.min()*2),7)
    assert minimum>=.28 and len(elems)<=425
    rest=rig.sample()
    parts=rig.connections(rest)
    assert sorted(parts)==sorted([list(np.flatnonzero(rig.owner==i)) for i in set(rig.owner)])
    assert set(rig.tracks)==set(FRAMES)
    idx={s:i for i,s in enumerate(rig.names)}
    sid=rig.bones.index('shield_root')
    fx=rig.owner==rig.bones.index('chain_energy')
    head=rig.owner>=sid
    blade=np.array([b<sid and (b>=rig.bones.index('blade_apex_spear') or
            s.startswith(('spine_','beak_axle'))) for b,s in zip(rig.owner,rig.names)])
    hooks=np.array([rig.bones[b].startswith('beak_') for b in rig.owner])
    refs=[idx['front_cheek'],idx['back_cheek']]
    guide=idx['spine_back']
    guard=idx['guard']
    def limits(boxes,reference,center):
        c,e=boxes
        axes=unit(e[reference])
        q=(c-center)@axes.T
        half=abs(e@axes.T).sum(1)
        return q-half,q+half
    def measure(boxes):
        c,e=boxes
        lo,hi=limits(boxes,guard,c[guard]-.04*unit(e[guard,0]))
        return dict(grip_bb=-lo[idx['pommel_point'],0],shaft_bb=hi[head,0].max()-lo[~head,0].min(),
            shield_bb=hi[head,0].max()-lo[head,0].min(),
            beak_span_bb=hi[hooks,1].max()-lo[hooks,1].min(),
            spear_x_bb=hi[idx['spear_point'],0],apex_bb=hi[idx['spear_point'],0]-hi[head,0].max(),
            blade_bb=hi[guide,0]-hi[guard,0],exposed_bb=lo[refs[0],0]-hi[guard,0])
    sns=measure(rig.sample(SNS,0))
    normal=measure(rest)
    plunged=measure(rig.sample(AXE,48/24))
    # Probe the full rectangular bore in shield space. Static walls are rigid
    # relative to the probe. Each moving component is checked at every step.
    bore_extent=np.array([(EXIT-MOUTH)/2,2.09,1.55])
    def bore_test(boxes,static):
        c,e=boxes
        mid=c[refs].mean(0)
        p=unit(e[refs[0]])*bore_extent[:,None]
        candidates=np.flatnonzero((rig.owner==sid) if static else (rig.owner>sid))
        active=candidates[np.linalg.norm(e[candidates,0],axis=1)>1e-12]
        keep=(abs(c[active]-mid)<abs(e[active]).sum(1)+abs(p).sum(0)+1e-7).all(1)
        ids=active[keep]
        gaps=rig.sat(np.vstack((c,mid)),np.concatenate((e,[p])),ids,np.full(len(ids),len(c)))
        assert not (gaps< -1e-6).any(),[rig.names[i] for i in ids[gaps< -1e-6]]
    bore_test(rest,True)
    # Require actual planar engagement at each moving joint. For telescopes
    # this checks the sliding guide faces, independently of the outside shell.
    tested=narrow=contacts=engaged=probes=0
    width_min=float('inf')
    y_err=z_err=theta_err=0.
    lateral_clearance=float('inf')
    travel=[]
    max_sway=0.
    link_names=[f'chain_{i+1}_link_{j+1}' for i,(_,_,n,_) in enumerate(CHAINS) for j in range(n)]
    for i,(_,_,n,_) in enumerate(CHAINS):
        for j in range(n):
            bone=f'chain_{i+1}_link_{j+1}'
            assert rig.bones[rig.parent[rig.bones.index(bone)]]==('shield_root' if j==0 else f'chain_{i+1}_link_{j}')
    links=[idx[s+'_pin'] for s in link_names]
    hinges={'shield_grip_hinge':'grip','shield_cuff_hinge':'cuff'}
    bulbs={f'phial_cell_{n}':idx[f'phial_{n}'] for n in range(1,6)}
    hinge_parent=rig.bones.index('shield_root')
    for name in (*hinges,'rear_phials'):
        assert rig.parent[rig.bones.index(name)]==hinge_parent
    for name,item in bulbs.items():
        assert rig.bones[rig.owner[item]]==name and rig.bones[rig.parent[rig.owner[item]]]=='rear_phials'
        assert all(f['texture']==1 for f in elems[item]['faces'].values())
    pad_pairs=[]
    for bone,stem in hinges.items():
        arm='stanchion' if stem=='grip' else 'arm'
        for side in ('low','high'):
            pad_pairs.append((idx[f'{stem}_lug_{side}'],idx[f'{stem}_{arm}_{side}']))
    fixed,moving=np.array(pad_pairs).T
    hinge_groups=[rig.bones.index(b) for b in hinges]
    moving_mask=np.isin(rig.owner,hinge_groups)
    grip_bar,cuff_arch=idx['grip_bar'],idx['cuff_arch']
    back=idx['back_cheek']
    hinge_min=float('inf')
    harness_checks=0
    arm_space=np.array([10.,4.,4.])
    fist_space=np.array([3.,3.,1.91])
    def bearing_test(c,e):
        # Lug and stanchion meet at their Y end faces. Run the 2D rectangle
        # SAT in the common XZ plane as the arms revolve about local Y.
        pivot=unit(e[back,1])
        delta=c[fixed]-c[moving]
        a,b=e[fixed][:,(0,2)],e[moving][:,(0,2)]
        axes=unit(np.concatenate([a,b],axis=1))
        separation=abs(delta@pivot)-abs(e[fixed,1]@pivot)-abs(e[moving,1]@pivot)
        assert np.max(abs(separation))<1e-7
        span=abs(axes@a.transpose(0,2,1)).sum(2)+abs(axes@b.transpose(0,2,1)).sum(2)
        widths=(span-abs(np.einsum('nij,nj->ni',axes,delta))).min(1)
        assert min(widths)>.1
        return widths

    def clearance(boxes):
        c,e=boxes
        # Express true deployed coordinates in shield space. Keep the bare
        # cheek and the nearer inlay separate in the reported clearances.
        basis=unit(e[back])
        local=(c-c[back])@basis.T+np.array([CX,0,-1.84])
        vectors=e@basis.T
        lo,hi=local-abs(vectors).sum(1),local+abs(vectors).sum(1)
        assert abs(unit(vectors[grip_bar,1])[1]-1)<1e-9
        assert abs(local[grip_bar,1])+abs(local[cuff_arch,1])<1e-7
        def free(center,size):
            ix=np.flatnonzero(np.linalg.norm(vectors[:,0],axis=1)>1e-12)
            gaps=rig.sat(np.vstack([local,center]),np.concatenate([vectors,[np.diag(size/2)]]),
                         ix,np.full_like(ix,len(local)))
            assert gaps.min()>0,(rig.names[ix[gaps.argmin()]],gaps.min())
            return round(float(gaps.min()),7)
        def measure(a):return round(float(a),7)
        bare=lo[back,2]
        lining=lo[idx['harness_inlay'],2]
        assert abs(bare+2.13)<1e-7
        return dict(grip_knuckle_gap_bb=measure(lining-hi[grip_bar,2]),
            cuff_forearm_gap_bb=measure(lining-hi[cuff_arch,2]),
            grip_gap_to_back_cheek_bb=measure(bare-hi[grip_bar,2]),
            cuff_gap_to_back_cheek_bb=measure(bare-hi[cuff_arch,2]),
            grip_bar_width_y_bb=measure(hi[grip_bar,1]-lo[grip_bar,1]),
            grip_bar_thickness_bb=measure(hi[grip_bar,2]-lo[grip_bar,2]),
            grip_axis='Y',forearm_axis='X',forearm_spacing_bb=measure(local[grip_bar,0]-local[cuff_arch,0]),
            forearm_probe_bb=arm_space.tolist(),knuckle_probe_bb=fist_space.tolist(),
            forearm_probe_min_sat_gap_bb=free([23,0,-4.30],arm_space),
            knuckle_probe_min_sat_gap_bb=free([HAND_X,0,-3.245],fist_space))

    deployed=clearance(rig.sample(SNS,0))
    assert deployed['grip_knuckle_gap_bb']>=1.9 and deployed['cuff_forearm_gap_bb']>=2.2
    assert 5.5<=deployed['forearm_spacing_bb']<=7.0 and 3.2<=deployed['grip_bar_width_y_bb']<=3.8
    assert .85<=deployed['grip_bar_thickness_bb']<=1

    def test(boxes,clip='edit',f=0):
        nonlocal hinge_min,harness_checks
        nonlocal tested,narrow,contacts,engaged,probes,width_min,max_sway
        nonlocal y_err,z_err,theta_err,lateral_clearance
        c,e=boxes
        live=bool(e[fx].any())
        if clip in (SNS,CARRY):assert not live
        if clip in (AXE,'edit'):assert live
        a,b,d,n=rig.contacts(boxes)
        tested+=n
        narrow+=len(a)
        bad=d< -1e-6
        assert not bad.any(),[(rig.names[x],rig.names[y],v) for x,y,v in zip(a[bad],b[bad],d[bad])]
        touching={}
        ia,ib=a[d<=1e-7],b[d<=1e-7]
        av,bv=e[ia,:2,:2],e[ib,:2,:2]
        ax=unit(np.concatenate((av,bv),axis=1))
        span=abs(ax@av.transpose(0,2,1)).sum(2)+abs(ax@bv.transpose(0,2,1)).sum(2)
        projected=abs(np.einsum('nij,nj->ni',ax,c[ia,:2]-c[ib,:2]))
        z_gap=abs(c[ia,2]-c[ib,2])-e[ia,2,2]-e[ib,2,2]
        for x,y,width,gap in zip(ia,ib,(span-projected).min(1),z_gap):
            pair=rig.bones[rig.owner[x]],rig.bones[rig.owner[y]]
            if pair[1] not in hinges and abs(gap)<1e-7 and width>1e-7:
                touching[pair]=max(touching.get(pair,0.),float(width))
        widths=bearing_test(c,e)
        hinge_min=min(hinge_min,float(min(widths)))
        harness_checks+=len(widths)
        for j,bone in enumerate(hinges):
            touching['shield_root',bone]=float(min(widths[2*j:2*j+2]))
        # No part of either moving bail may enter the back plate, even
        # during the spring return. Both use only the local Y axis.
        zface=c[back,2]-abs(e[back,:,2]).sum()
        assert (c[moving_mask,2]+abs(e[moving_mask,:,2]).sum(1)<=zface+1e-7).all()
        assert abs(unit(e[grip_bar,1])@unit(e[back,1])-1)<1e-8
        for bone,item in bulbs.items():
            on=bool(e[item].any())
            if clip in (SNS,CARRY):assert not on
            if clip in (AXE,'edit'):assert on
        if clip==SNS:assert clearance(boxes)==deployed
        for bone,parent in zip(rig.bones,rig.parent):
            if parent<=0 or (bone=='chain_energy' and not live):continue
            if bone in bulbs and not e[bulbs[bone]].any():continue
            pair=rig.bones[parent],bone
            assert pair in touching,(bone,'lost bearing')
            if bone!='chain_energy' and bone not in bulbs:width_min=min(width_min,touching[pair])
            contacts+=1
        max_sway=max(max_sway,float(np.max(abs(np.degrees(np.arctan2(e[links,0,1],e[links,0,0]))))))
        bore_test(boxes,False)
        registered=clip in ('edit',AXE,CARRY) or clip==DRAW and f>=30 or clip==BACK and f<=23
        seated=False
        if registered:
            probes+=1
            lo,hi=limits(boxes,refs[0],c[refs].mean(0))
            center=(lo[guard]+hi[guard])/2
            y_err=max(y_err,abs(center[1]))
            z_err=max(z_err,abs(center[2]))
            theta_err=max(theta_err,abs(unit(e[guard,0])@unit(e[refs[0],1])))
            assert abs(center[1])+abs(center[2])<1e-7
            reach=np.maximum(abs(lo[blade]),abs(hi[blade])).max(0)
            lateral_clearance=min(lateral_clearance,2.09-reach[1])
            assert reach[1]<=2.09+1e-7 and reach[2]<=1.55+1e-7,reach
            seated=hi[guide,0]>-bore_extent[0]+1e-7 if clip!=CARRY else lo[guide,0]<bore_extent[0]-1e-7
            if clip==AXE:
                exposed=lo[refs[0],0]-hi[guard,0]
                projection=hi[idx['spear_point'],0]-hi[refs[0],0]
                if f.is_integer():travel.append([int(f),round(float(exposed),6),round(float(projection),6)])
                assert exposed>=-1e-7 and seated
                if 41<=f<=58:
                    assert abs(exposed)<1e-7 and projection>5
                    assert any(x==guard and rig.names[y].endswith('_wall') for x,y in zip(ia,ib))
            if clip in (DRAW,BACK) and hi[blade,0].max()>-bore_extent[0]:
                assert hi[hooks,1].max()-lo[hooks,1].min()<4.18
        if seated:engaged+=1
        assert (('sword_root','shield_root') in touching)==seated,(seated,touching.keys())
        return seated
    test(rest)
    carry=Rig(dict(m,animations=[animation(CARRY)]))
    test(carry.sample(CARRY,0),CARRY)
    stats={}
    ends={}
    steps=16
    for clip in m['animations']:
        name=clip['name']
        frames=FRAMES[name]
        assert clip['snapping']==24 and clip['length']==frames/24
        samples=frames*steps+1
        key_count=0
        endpoints=[{},{}]
        for bone,curves in rig.tracks[name].items():
            for ch,ks in curves.items():
                key_count+=len(ks)
                assert ks[0]['time']==0 and ks[-1]['time']==clip['length']
                assert all(a['time']<b['time'] for a,b in zip(ks,ks[1:]))
                assert ch!='scale' or bone=='chain_energy' or bone in bulbs
                for key in ks:
                    p=key['data_points'][0]
                    if ch=='rotation':
                        other='z' if bone in hinges else 'y'
                        assert float(p['x'])==float(p[other])==0
                    if bone in ('handle_mid','handle_tail','blade_apex_spear'):
                        assert ch=='position' and float(p['y'])==float(p['z'])==0
                endpoints[0][bone,ch]=ks[0]['data_points']
                endpoints[1][bone,ch]=ks[-1]['data_points']
        seating=[]
        for sub in range(samples):
            f=sub/steps
            boxes=rig.sample(name,f/24)
            try:
                if test(boxes,name,f):seating.append(f)
            except AssertionError as exc:raise AssertionError((name,f,exc)) from exc
            if sub in (0,samples-1):
                end=int(sub!=0)
                ends[name,end]=endpoints[end],boxes
        stats[name]=dict(samples=samples,frames=frames,keys=key_count,
                         guide_contact_frames=[seating[0],seating[-1]] if seating else [])
    joins=[]
    for a,b in [(SNS,SNS),(SNS,DRAW),(DRAW,AXE),(AXE,AXE),(AXE,BACK),(BACK,SNS)]:
        old,pa=ends[a,1]
        new,pb=ends[b,0]
        assert old==new
        err=max(float(np.abs(x-y).max()) for x,y in zip(pa,pb))
        assert err==0.
        joins.append(dict(end=a,start=b,max_error=err))
    assert all(np.array_equal(x,y) for x,y in zip(rest,ends[AXE,0][1]))
    assert max(y_err,z_err,theta_err)<1e-7 and width_min>.01 and max_sway<14
    def value(clip,bone,ch,f):
        return np.array(bb.eval_channel(rig.tracks[clip][bone][ch],f/24,ZERO))
    def delta(bone,ch):
        return value(AXE,bone,ch,0)-value(SNS,bone,ch,0)
    def rounded(number):return round(float(number),7)
    mechanics=dict(handle_compact_bb=rounded(sns['grip_bb']),handle_extended_bb=rounded(normal['grip_bb']),
        extension_bb=rounded(normal['grip_bb']-sns['grip_bb']),shaft_scale_tracks=0,
        handle_slides_bb=[rounded(delta(s,'position')[0]) for s in ('handle_mid','handle_tail')],
        guard_fold_deg=[rounded(delta(s,'rotation')[2]) for s in ('guard_top_wing','guard_bot_wing')],
        pendant_relative_fold_deg=rounded(delta('guard_pendant','rotation')[2]),
        beak_fold_deg=[rounded(delta(s,'rotation')[2]) for s in ('beak_upper_hook','beak_lower_beard')],
        beak_span_bb=[rounded(p['beak_span_bb']) for p in (sns,normal)],
        spear_travel_bb=rounded(delta('blade_apex_spear','position')[0]),
        blade_shell_shifts_bb=[rounded(np.linalg.norm(delta('blade_shell_'+str(j),'position'))) for j in range(3)],
        shield_length_bb=rounded(normal['shield_bb']),normal_axe_length_bb=rounded(normal['shaft_bb']),
        axe_to_shield_ratio=rounded(normal['shaft_bb']/normal['shield_bb']),
        blade_length_bb=rounded(normal['blade_bb']),normal_exposed_bb=rounded(normal['exposed_bb']),
        normal_exposed_pct=rounded(100*normal['exposed_bb']/normal['blade_bb']),
        plunge_stroke_bb=rounded(normal['exposed_bb']-plunged['exposed_bb']),
        plunged_guard_gap_bb=abs(rounded(plunged['exposed_bb'])),
        apex_spear_protrusion_bb=rounded(plunged['apex_bb']),normal_apex_setback_bb=rounded(-normal['apex_bb']),
        coaxial_z_error_bb=rounded(z_err),coaxial_y_error_bb=rounded(y_err),max_axis_sine=rounded(theta_err),
        folded_bore_clearance_y_bb=rounded(lateral_clearance),bore_bb=[25.4,4.18,3.1],
        registered_samples=probes,seated_samples=engaged,chain_links=[row[2] for row in CHAINS],
        chain_count=len(CHAINS),max_chain_angle_from_vertical_deg=rounded(max_sway),
        plunge_columns=['frame','guard to mouth BB','signed spear projection BB'],plunge=travel)
    assert 11<=mechanics['extension_bb']<=13 and 11<=sns['grip_bb']<=12
    assert 58<=normal['shaft_bb']<=64 and mechanics['axe_to_shield_ratio']>2.1
    assert 55<=mechanics['normal_exposed_pct']<=60 and all(.3<=v<=.6 for v in mechanics['blade_shell_shifts_bb'])
    assert all(55<=abs(v)<=68 for v in mechanics['guard_fold_deg'])
    print('Axe length, exposed %, plunge and apex BB',*[mechanics[k] for k in ('normal_axe_length_bb','normal_exposed_pct','plunge_stroke_bb','apex_spear_protrusion_bb')],flush=True)
    folds=[abs(rounded(delta(bone,'rotation')[1])) for bone in hinges]
    assert folds==[90,90]
    rear=dict(**deployed,grip_fold_deg=folds[0],cuff_fold_deg=folds[1],
              rear_phials=len(bulbs),hinge_face_tests=harness_checks,
              min_hinge_overlap_bb=rounded(hinge_min),fold_axis='Y',
              folded_profile_bb=rounded(-2.13-(rest[0][moving_mask,2]-abs(rest[1][moving_mask,:,2]).sum(1)).min()))
    print('Rear harness',rear,flush=True)
    return dict(rear_harness=rear,sword_transformation=mechanics,min_structural_bearing_overlap_bb=rounded(width_min),cubes=len(elems),min_dimension_bb=minimum,
                meshes=0,orthogonal=ortho,orthogonal_pct=round(100*ortho/len(elems),3),
                single_axis=len(elems)-ortho,multi_axis=0,groups=len(rig.bones),welded_components=len(parts),
                fps=24,substeps=steps,animated_samples=sum(v['samples'] for v in stats.values()),
                rest_checked=True,back_carry_checked=True,clips=stats,joins=joins,boundary_errors=0,keys=sum(v['keys'] for v in stats.values()),
                sat_axes=15,cross_bone_pairs=len(rig.pairs[0]),active_pair_tests=tested,
                narrow_phase_sat_tests=narrow,bearing_contacts_verified=contacts,
                penetrations=0,detachments=0,tolerance_bb=1e-6,contact_tolerance_bb=1e-7)

def defects(table,k,p):
    # Use the staged auditor's vector-distance criterion on normals. Separate
    # components of a valid +Y unit vector need not be piecewise constant.
    if k=='normal' or 'normal.png' in k:
        row=table.setdefault(k,dict(samples=0,texels=0,checkerboards=0,orphans=0))
        row['samples']+=1
        row['texels']+=p.shape[0]*p.shape[1]
        c,s=art.pixel_defects(p,'normal')
        row['checkerboards']+=c
        row['orphans']+=s
        assert not (c or s),(k,c,s)
        return
    def record(label,a):
        row=table.setdefault(label,dict(samples=0,texels=0,checkerboards=0,orphans=0))
        row['samples']+=1
        row['texels']+=a.size
        c,s=int(art.checker(a).sum()),int(art.singles(a).sum())
        row['checkerboards']+=c
        row['orphans']+=s
        assert c==s==0,(label,c,s)
    record(k,key_of(p))
    if p.ndim==3:
        for channel,v in zip('RGBA',p.transpose(2,0,1)):record(k+'.'+channel,v)

def check_paint(m,atlases):
    owners=np.zeros((SIZE,SIZE),np.uint16)
    padded_owners=owners.copy()
    report=dict(static={},animated={},whole_png={},matte_white_rims=0,matte_black_frames=0,
                normal_min_blue=255,normal_max_length_error=0,height=[255,0])
    stats=defaultdict(lambda:dict(faces=0,texels=0,quiet=0,min_face_quiet_pct=100,luma=[255.,0.],
                    metallic=[255,0],roughness=[255,0],roughness_sum=0,metallic_sum=0))
    det=[]
    counts=Counter()
    for i,atlas in enumerate(atlases):
        for k,p in atlas.items():defects(report['whole_png'],texpath(i,k).name,p)
        assert np.array_equal(atlas['mer'],np.stack([atlas['metallic'],atlas['emissive'].max(2),atlas['roughness']],2))
        n=atlas['normal']
        err=float(abs(np.linalg.norm(n/127.5-1,axis=2)-1).max())
        report['normal_max_length_error']=max(round(err,7),report['normal_max_length_error'])
        report['normal_min_blue']=min(report['normal_min_blue'],int(n[:,:,2].min()))
        z=atlas['height']
        report['height']=[min(int(z.min()),report['height'][0]),max(int(z.max()),report['height'][1])]
    assert report['normal_min_blue']>=248 and report['normal_max_length_error']<=.007
    assert report['height'][0]>=120 and report['height'][1]<=136
    dims={e['name']:np.floor(.5+4*np.subtract(e['to'],e['from'])).astype(int) for e in m['elements']}
    for name,side,face in faces(m):
        x,y,X,Y=face['uv']
        dx,dy,dz=dims[name]
        expected=(dx,dy) if side in SIDES else (dx,dz) if side in ('up','down') else (dz,dy)
        assert (X-x,Y-y)==expected
        i=face['texture']
        n=(SIZE,CELL)[i]
        assert i==int(material[name]==E)
        assert PAD<=x<X<=n-PAD and PAD<=y<Y<=n-PAD and not face.get('rotation')
        det.append((X-x)*(Y-y))
        counts['animated' if i else 'static']+=1
        owners[y:Y,x:X]+=1
        padded_owners[y-PAD:Y+PAD,x-PAD:X+PAD]+=1
        for f in range(8 if i else 1):
            t,b=y+f*CELL,Y+f*CELL
            maps={}
            for k,p in atlases[i].items():
                tile=maps[k]=p[t:b,x:X]
                defects(report['animated' if i else 'static'],k,tile)
                assert np.array_equal(padded(tile),p[t-PAD:b+PAD,x-PAD:X+PAD])
            rgb=maps['albedo']
            assert np.array_equal(normal(maps['height']),maps['normal'])
            if i:assert np.array_equal(maps['emissive'],np.where((rgb[:,:,None]==PAL[E][:2]).all(3).any(2)[:,:,None],0,rgb))
            else:assert not maps['emissive'].any()
            if material[name] in (P,L):
                frame,rims=art._edge_test(rgb)
                report['matte_black_frames']+=frame
                report['matte_white_rims']+=rims
                assert not (frame or rims),(name,side)
            total=0
            for mat in ({I:[I,S],P:[P,B],L:[L,S]}.get(material[name],[material[name]])):
                match=(rgb[:,:,None]==PAL[mat]).all(3)
                mask=match.any(2)
                if not mask.any():continue
                row=stats[mat]
                steps=match[mask].argmax(1)
                calm=int((abs(steps-np.bincount(steps).argmax())<=1).sum())
                row['faces']+=1
                row['texels']+=len(steps)
                total+=len(steps)
                row['quiet']+=calm
                row['min_face_quiet_pct']=min(row['min_face_quiet_pct'],round(100*calm/len(steps),3))
                luma=rgb[mask]@[.2126,.7152,.0722]
                row['luma']=[min(row['luma'][0],float(luma.min())),max(row['luma'][1],float(luma.max()))]
                for k,limits in zip(['roughness','metallic'],FINISH[mat]):
                    vals=maps[k][mask]
                    row[k+'_sum']+=int(vals.sum())
                    row[k]=[min(row[k][0],int(vals.min())),max(row[k][1],int(vals.max()))]
                    assert min(limits)<=row[k][0]<=row[k][1]<=max(limits),(name,k,row[k])
            assert total==(Y-y)*(X-x)
    for mat,row in stats.items():
        row['quiet_pct']=round(row.pop('quiet')*100/row['texels'],3)
        row['delta_L_pct']=round((row['luma'][1]-row['luma'][0])/2.55,3)
        row['luma']=[round(v,3) for v in row['luma']]
        for k in ('roughness','metallic'):row[k+'_mean']=round(row.pop(k+'_sum')/row['texels']/255,5)
    assert stats[P]['min_face_quiet_pct']>=65 and stats[P]['quiet_pct']>=65,stats[P]
    assert stats[C]['quiet_pct']>=75 and stats[C]['delta_L_pct']<=40
    assert stats[L]['metallic']==[0,0] and abs(stats[L]['roughness_mean']-.85)<.03
    assert len(det)==len(m['elements'])*6 and min(det)>0 and owners.max()==padded_owners.max()==1
    report.update(uv=dict(counts,faces=len(det),positive=len(det),min_det=min(det),texels=int(owners.sum()),
                          overlaps=int((owners>1).sum()),padded_overlaps=int((padded_owners>1).sum()),padding_px=PAD),
                  materials=dict(stats),checkerboards=sum(r['checkerboards'] for bucket in ('static','animated')
                    for r in report[bucket].values()),unpadded_face_interior_orphans=sum(r['orphans']
                    for bucket in ('static','animated') for r in report[bucket].values()))
    return report


# ---- Orthographic plate camera. Every quad and UV is read back from Blockbench JSON. ----
unit,dot=studio.unit,studio.dot

def shot(scene,clip,f,part=None,roll=0):
    if clip==CARRY and clip not in scene.clips:
        temp=Rig(dict(scene.bb,animations=[animation(CARRY)]))
        scene.clips[clip]=temp.tracks[clip]
    faces_3d,_=scene.collect_quads(clip,f/24)
    rig=scene.rig
    shield=rig.bones.index('shield_root')
    # Each selection is used to aim the lens. Only isolated sword views and
    # the labeled technical cutaway remove any geometry.
    selection={
        'tip':lambda j,n:rig.bones[j].startswith('beak_') or n=='beak_axle',
        'apex':lambda j,n:n.startswith('spear_') and n!='spear_tang',
        'blade':lambda j,n:j<shield,
        'shield':lambda j,n:j>=shield,
        'harness':lambda j,n:n.startswith(('cuff_','grip_','rack_','phial_')),
        'detail':lambda j,n:j<shield and (n.startswith(('saddle_','upper_hook','lower_beard','beak_axle'))),
        'feathers':lambda j,n:n.startswith(('right_outer_','right_inner_')),
        'collar':lambda j,n:n.startswith(('lock_', 'ferrule_')),
        'throat':lambda j,n:n in ('front_rim','back_rim','upper_hook_palm','lower_beard_palm'),
        'cable':lambda j,n:n.startswith(('cable_1_','cable_2_')),
        'section':lambda j,n: j<shield or not (n.startswith(('key_','front_cheek','front_rim','front_jaw','root_scale_','clasp')))}
    selected=set()
    if part:
        for e,j in zip(scene.bb['elements'],rig.owner):
            if selection[part](j,e['name']):
                selected.update(tuple(f['uv'][:2]) for f in e['faces'].values())
    R=bb.matrix_zyx(0,0,roll).T
    q=[(v@R,uv,tex) for v,uv,tex in faces_3d]
    frame=q if not part else [item for item in q if tuple(item[1][0]) in selected]
    if part in ('blade','section','shield'):q=frame
    if part=='harness':
        sword_uv={tuple(f['uv'][:2]) for e,j in zip(scene.bb['elements'],rig.owner) if j<shield for f in e['faces'].values()}
        q=[row for row in q if tuple(row[1][0]) not in sword_uv]
    return q,frame

def sample(scene,clip,f,eye,w,h,part=None,roll=0,margin=1.075):
    q,frame=shot(scene,clip,f,part,roll)
    cam=studio.camera(eye,frame,w,h,margin)
    def visible(triplet):
        p=(triplet[0]@cam[0]+cam[1])[:,:2]
        return (p.max(0)>0).all() and (p.min(0)<[w,h]).all()
    mask,hits=studio.raster(list(filter(visible,q)),cam,w,h)
    if part in (None,'blade','section','shield'):
        assert not any(e.any() for e in (mask[0],mask[-1],mask[:,0],mask[:,-1]))
    return q,mask,hits,cam[0][:,2]

def current(atlases,tick):
    maps={k:p.copy() for k,p in atlases[0].items()}
    for k,p in maps.items():p[:CELL,:CELL]=np.split(atlases[1][k],8)[tick%8]
    return maps

def picture(rgb):
    return Image.fromarray(np.rint(rgb.clip(0,255)).astype(np.uint8))

def linear(x):
    return np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4)

def encoded(x):
    return np.where(x<=.0031308,x*12.92,1.055*x.clip(0)**(1/2.4)-.055)

def lighting(q,hits,eye,maps):
    # Cook-Torrance GGX with a warm key, blue-white rim and reflected strip boxes.
    pos=hits[:,:3]
    x,y=hits[:,3:5].astype(int).T
    tangent=hits[:,5:].reshape(-1,3,3)
    def sample(k):
        return maps[k][y,x].astype(np.float32)/255
    n=unit(np.einsum('nij,ni->nj',tangent,sample('normal')*2-1))
    base=linear(sample('albedo'))
    m,e,r=sample('mer').T
    m,r=m[:,None],r[:,None]
    emit=linear(sample('emissive'))
    spec=.04*(1-m)+m*base
    diffuse=(1-m)*base
    nv=dot(n,eye).clip(.025)
    k=(r+1)**2/8
    a2=r**4
    def direct(l):
        h=unit(l+eye)
        nl=dot(n,l)
        F=spec+(1-spec)*(1-dot(h,eye))**5
        D=a2/((dot(n,h)**2*(a2-1)+1)**2)
        G=.25/((nv*(1-k)+k)*(nl*(1-k)+k))
        return nl*((1-F)*diffuse+F*D*G)
    lamp=unit(np.array([-.64,.91,.76]))
    kicker=unit(np.array([.92,.65,-.56]))
    bounce=unit(np.array([.68,-.37,.42]))
    sun,rim,fill=[studio.visibility(q,pos,tangent[:,2],l) for l in (lamp,kicker,bounce)]
    c=direct(lamp)*sun*[1.12,1.02,.90]+direct(kicker)*rim*[.87,1.56,2.3]+direct(bounce)*fill*[.24,.30,.45]
    sky=.5+.5*n[:,1:2]
    c+=diffuse*(.115+.12*sky+.07*sun)*[.7,.94,1.29]
    ref=2*nv*n-eye
    window=dot(ref,unit(np.array([-.6,.42,.68])))**10
    low=dot(ref,unit(np.array([.66,-.61,.52])))**7
    env=(.22+.21*sky+.31*sun+.14*rim)*[.86,.98,1.21]
    env+=window*(.20+.22*sun)*[1.25,1.14,.97]+low*[.48,.63,.97]
    # Narrow strip-box reflections run along the sharpened upper faces.
    env+=dot(ref,unit(np.array([.49,-.14,.87])))**15*(.16+.34*sun)*[1.,.97,.92]
    c+=spec*env+(.21+.74*rim)*(1-nv)**4*[.17,.43,.62]*(base+.38)
    # Soft skylight is occluded by the overlapping barbs. Sample hemispheric
    # visibility with the same software depth maps used for the key.
    if eye.ndim>1:
        ao=0.
        for l in ((1,.4,.37),(-1,-.5,.47),(-.24,1,.36),(.35,-1,.34),(.38,.36,1)):
            ao+=studio.visibility(q,pos,tangent[:,2],unit(np.array(l)))*.2
        c*=.53+.46*ao
    # Only outward glass facets spill onto nearby chitin. The masked
    # strip travels in the cable recess, with narrow crimson bounce.
    for verts,uv,tex in q:
        if tex!=1:continue
        u,v=verts[3]-verts[0],verts[1]-verts[0]
        if np.cross(v,u)[2]<=0 or verts[:,2].mean()<0:continue
        axis=unit(u)
        half=np.linalg.norm(u)*.5
        delta=verts.mean(0)-pos
        near=(np.abs(delta)<half+3.5).all(1)
        delta=delta[near]
        delta-=np.einsum('ij,j->i',delta,axis).clip(-half,half)[:,None]*axis
        dist=(delta*delta).sum(1,keepdims=True)
        falloff=(.22 if half>1 else .095)*np.maximum(0,1-dist/12)**2/(.27+dist)
        c[near]+=falloff*(.22+dot(n[near],unit(delta)))*[.93,.077,.47]*(base[near]+.21)
    return c+emit*1.24,emit


def portrait(scene,w,h,angle=-16,gaze=(.51,-.112,1),distance=70,
             blade_angle=109,placement=(.197,.629,-3),jitter=(0.,0.)):
    """Pinhole camera for the hero. Intersect view rays with each actual
    rectangular face so the texel grid foreshortens with the long shaft."""
    q,_=shot(scene,AXE,14,None,angle)
    sword,_=shot(scene,SNS,0,'blade',blade_angle-74)
    basis=unit(studio.camera(gaze,q,w,h,1)[0].T).T
    def points(items):
        return np.vstack([p for p,_,_ in items])
    def mid(a):
        return (a.max(0)+a.min(0))*.5
    eye=mid(points(q))+basis[:,2]*distance
    def project(p):
        pos=(p-eye)@basis
        return -pos[:,:2]/pos[:,2:]
    xy=project(points(q))
    focal=min([w,h]/np.ptp(xy,axis=0))/1.085
    zero=np.array([w,h])*.5-mid(xy)*focal
    u,v,z=placement
    delta=eye-basis[:,2]*(distance-z)-mid(points(sword))
    for _ in range(5):
        d=np.array([u*w,v*h])-zero-mid(project(points(sword)+delta))*focal
        delta+=basis[:,:2]@d*(distance-z)/focal
    q+=[(p+delta,uv,t) for p,uv,t in sword]
    xy=project(points(q))*focal+zero
    assert (xy.min(0)>0).all() and (xy.max(0)<[w,h]).all(),(xy.min(0),xy.max(0))
    depth=np.full((h,w),np.inf)
    hit=np.empty((h,w,14),np.float32)
    for p,uv,_ in q:
        du,dv=p[3]-p[0],p[1]-p[0]
        n=unit(np.cross(dv,du))
        if n@(eye-p[0])<=0:continue
        xy=project(p)*focal+zero
        x0,y0=np.floor(xy.min(0)).astype(int)
        x1,y1=np.ceil(xy.max(0)).astype(int)
        y,x=np.ogrid[y0:y1,x0:x1]
        rx=(x+.5+jitter[0]-zero[0])/focal
        ry=(y+.5+jitter[1]-zero[1])/focal
        def towards(axis):
            a,b,c=axis@basis
            return rx*a+ry*b-c
        t=((eye-p[0])@n)/np.maximum(-towards(n),1e-9)
        def local(axis):
            return ((eye-p[0])@axis+t*towards(axis))/(axis@axis)
        a,b=local(du),local(dv)
        tile=depth[y0:y1,x0:x1]
        inside=(t<tile)&(a>=0)&(b>=0)&(a<=1)&(b<=1)
        if not inside.any():continue
        tile[inside]=t[inside]
        a,b=a[inside,None],b[inside,None]
        tex=np.floor(uv[0]+np.hstack([a,b]).clip(0,.999999)*np.subtract(uv[2],uv[0]))
        hit[y0:y1,x0:x1][inside]=np.hstack([p[0]+a*du+b*dv,tex,
                     np.broadcast_to(np.r_[unit(du),-unit(dv),n],(len(a),9))])
    mask=np.isfinite(depth)
    return q,mask,hit[mask],eye


def hero(scene,atlases,w=1920,h=2160):
    y,x=np.ogrid[:h,:w]
    u,v=x/w,y/h
    # A diffused, diagonal bank of light separates the four iron drops.
    core=np.exp(-((u-.48)/.51)**2-((v-.54)/.48)**2)
    blue=np.exp(-((u-.265)/.43)**2-((v-.32)/.45)**2)
    pool=np.exp(-((u-.54)/.32)**2-((v-.79)/.28)**2)
    haze=np.exp(-((u-.91)/.39)**2-((v-.55)/.38)**2)
    bg=[5,8,17]+core[...,None]*[26,39,50]+blue[...,None]*[33,60,76]
    bg+=pool[...,None]*[57,68,72]+haze[...,None]*[22,11,21]
    # A rotated grid samples fine bevels on both diagonals. Integrate in
    # linear light, then bloom the glass. Texture reads stay nearest-neighbour.
    grid=((0.,0.),(.2,.4),(-.2,-.4),(.4,-.2),(-.4,.2))
    rgb=linear(bg/255).astype(np.float32)
    glow=np.zeros_like(rgb)
    backdrop=rgb.copy()
    maps=current(atlases,5)
    for offset in grid:
        q,mask,hits,eye=portrait(scene,w,h,jitter=offset)
        c,emit=lighting(q,hits,unit(eye-hits[:,:3]),maps)
        rgb[mask]+=(c-backdrop[mask])/len(grid)
        glow[mask]+=emit/len(grid)
        del c,emit,hits
    glow=np.rint(255*glow).astype(np.uint8)
    for radius,gain in [(4,.54),(17,.55),(58,.42)]:
        aura=Image.fromarray(glow).filter(ImageFilter.GaussianBlur(radius*w/1920))
        rgb+=np.asarray(aura).astype(np.float32)/255*gain
    over=(rgb-.61).clip(0)
    result=picture(255*encoded(np.minimum(rgb,.61)+.39*over/(over+.39)))
    result.save(PRE/'pbr_hero.png')

BG=(13,19,31)
PANEL=(35,46,62)
TYPE=(232,236,233)
GOLD=(215,185,133)
FADE=(160,179,201)
LILAC=(171,156,252)
def label(im,x,y,s,size,color=TYPE,style=0,anchor='la'):
    fonts=[('Avenir Next.ttc',0),('Supplemental/Baskerville.ttc',0),('Menlo.ttc',0),('Avenir Next.ttc',2)]
    path,index=fonts[style]
    file=Path('/System/Library/Fonts')/path
    font=ImageFont.truetype(str(file),size,index=index) if file.exists() else ImageFont.load_default(size=size)
    ImageDraw.Draw(im).text((x,y),s,font=font,fill=color,anchor=anchor)

def trim(im,y):
    ImageDraw.Draw(im).line((54,y,im.width-54,y),fill=(72,86,110),width=2)

def header(im,subtitle):
    label(im,52,21,'Chained Acumen',70,TYPE,1)
    label(im,im.width-54,34,'07   /   ARKVELD     +     CHARGE BLADE',24,GOLD,2,'ra')
    label(im,im.width-54,79,subtitle,21,FADE,0,'ra')
    trim(im,129)

def flat(scene,atlases,w,h,clip,f,eye,part=None,roll=0,margin=1.09):
    q,mask,hits,view=sample(scene,clip,f,eye,2*w,2*h,part,roll,margin)
    return illustrate(q,mask,hits,view,atlases,f,w,h,scene.bb['name'].endswith('W1'))

def illustrate(q,mask,hits,view,atlases,f,w,h,study=False):
    maps=current(atlases,int(f*10/24))
    x,y=hits[:,3:5].astype(int).T
    n=hits[:,-3:]
    lamp=unit(np.array([-.52,.78,.81*np.sign(view[2])]))
    vis=studio.visibility(q,hits[:,:3],n,lamp)
    shade=.55+.57*dot(n,lamp)*(.23+.77*vis)+.10*n[:,1:2]
    # Keep dark iron and its open links clear of the slate background.
    p=np.empty((2*h,2*w,3),np.uint8)
    y0,x0=np.ogrid[:2*h,:2*w]
    vignette=np.exp(-((x0/w-1)**2+(y0/h-1)**2)*.96)
    p[:]=[53,69,89]+vignette[:,:,None]*[30,33,33]
    if study:p[:]=PANEL
    light=maps['emissive'][y,x].astype(float)
    p[mask]=(maps['albedo'][y,x]*shade+light*.36).clip(0,255)
    return Image.fromarray(p).resize((w,h),Image.Resampling.LANCZOS)

def rear_view(scene,atlases,w,h,clip,f,eye,part,roll,margin):
    # Turn the complete lighting setup to the rear. A proper Y half-turn
    # preserves the UV tangent basis and the handedness of the buckle.
    q,mask,hits,gaze=sample(scene,clip,f,eye,w,h,part,roll,margin)
    half=np.array([-1,1,-1])
    q=[(v*half,uv,i) for v,uv,i in q]
    hits[:,:3]*=half
    hits[:,5:]*=np.tile(half,3)
    maps=current(atlases,int(f*10/24))
    rgb,emit=lighting(q,hits,gaze*half,maps)
    y,x=np.ogrid[:h,:w]
    soft=np.exp(-((x/w-.52)/.57)**2-((y/h-.56)/.60)**2)
    canvas=linear(([25,36,53]+soft[...,None]*[61,73,81])/255)
    canvas[mask]=rgb*1.09
    glow=np.zeros((h,w),np.uint8)
    glow[mask]=np.rint(255*emit.max(1)).astype(np.uint8)
    for radius,gain in ((3,.42),(13,.33),(29,.12)):
        blur=Image.fromarray(glow).filter(ImageFilter.GaussianBlur(radius))
        canvas+=(np.asarray(blur)/255*gain)[...,None]*[.8,.12,.46]
    high=(canvas-.67).clip(0)
    return picture(255*encoded(np.minimum(canvas,.67)+.33*high/(high+.33)))

def rear_study(scene,atlases,rear):
    im=Image.new('RGB',(2660,1986),BG)
    header(im,'V2.3   /   Rear harness     ·     Forearm along X     ·     Grip across Y')
    def panel(x,y,w,h,number,title,tag,sub,*args):
        im.paste(rear_view(scene,atlases,w,h,*args),(x,y))
        label(im,x,y+h+18,number,24,GOLD,2)
        label(im,x+62,y+h+12,title,29,TYPE,0)
        label(im,x+w,y+h+18,tag,19,LILAC,2,'ra')
        label(im,x,y+h+57,sub,22,FADE,3)
    panel(54,160,1264,782,'01','Grip and silver clasp','SNS  /  −Z',
          '3.70 BB leather grip   ·   6.40 BB from grip to cuff   ·   Five dark chambers',
          SNS,0,[0,0,-1],'harness',-48,1.48)
    panel(1342,160,1264,782,'02','Open hand and forearm channels','SNS  /  THREE-QUARTER',
          f"{rear['grip_knuckle_gap_bb']:.2f} BB knuckle clearance   ·   {rear['cuff_forearm_gap_bb']:.3f} BB forearm clearance",
          SNS,0,[1.43,.25,-1],'harness',-48,1.20)
    trim(im,1064)
    panel(54,1090,1604,752,'03','Stowed harness and charged phials','EXTENDED AXE  /  −Z',
          'Full shaft   ·   Both hinges folded 90°   ·   Five illuminated cells',
          AXE,0,[0,0,-1],None,0,1.055)
    panel(1682,1090,924,752,'04','Folded profile','AXE  /  THREE-QUARTER',
          'Four hanging chains   ·   Grip and cuff flat against the spine',
          AXE,0,[.93,.36,-1],'shield',0,1.08)
    im.save(PRE/'rear_grip_study.png')

def showcase(scene,atlases):
    im=Image.new('RGB',(2310,2590),BG)
    header(im,'V2.3    /    Form studies     ·     Blockbench Free     ·     24 fps')
    def view(x,y,w,h,num,title,note,*args):
        im.paste(flat(scene,atlases,w,h,*args),(x,y))
        label(im,x,y+h+13,num,22,GOLD,2)
        label(im,x+56,y+h+9,title,25,TYPE,0)
        label(im,x+w,y+h+14,note,18,FADE,2,'ra')
    view(54,162,666,678,'01','Sword & shield','SNS  /  00',SNS,0,[-.095,.12,1])
    view(736,162,467,678,'02','Back carry','SHEATHED',CARRY,0,[.17,.09,1])
    view(1219,162,1037,678,'03','Axial entry','MORPH  /  35',DRAW,35,[-.60,.26,1],None,-17)
    view(54,922,1164,679,'04','Extended axe','CHARGED  /  14',AXE,14,[-.16,.18,1])
    view(1234,922,1022,679,'05','AED plunge','CHARGED  /  48',AXE,48,[-.08,.17,1])
    view(54,1683,494,310,'06','Crescent hinge','',SNS,0,[.1,.19,1],'tip',-24,1.16)
    view(564,1683,696,310,'07','Layered flight feathers','',AXE,14,[-.23,.24,1],'feathers',65,1.02)
    view(1276,1683,472,310,'08','Hollow throat','',DRAW,30,[-1.86,.47,1],'throat',0,1.27)
    view(1764,1683,492,310,'09','Pole lock','',AXE,0,[-.37,.32,1],'collar',-18,3.1)
    trim(im,2079)
    view(54,2110,727,390,'10','Grip and forearm cuff','SNS  /  −Z',SNS,0,[0,0,-1],'harness',-48,1.14)
    view(797,2110,717,390,'11','Transverse grip','SNS  /  REAR',SNS,0,[1.12,.16,-1],'harness',-48,1.18)
    view(1530,2110,726,390,'12','Five phials','AXE  /  REAR',AXE,0,[.12,.18,-1],'harness',0,1.09)
    im.save(PRE/'showcase_sheet.png')


def strip(scene,atlases):
    # Keep the guard on the same screen column for rows 1 and 2. Rows 3–5
    # share a view fixed to the throat so the entire throw can be measured.
    W=2136
    im=Image.new('RGB',(W,4850),BG)
    header(im,'V2.3    /    Sword transformation     ·     24 fps')
    rows=[
        (SNS,0,'blade',484,'SnS sword','Open crescent   /   flared guard   /   compact grip'),
        (DRAW,19,'blade',350,'Sword folded','Twin slides extended   /   guard and beak tucked'),
        (DRAW,35,'section',748,'Coaxial insertion  ·  cutaway','Front cover removed to show the locking spear'),
        (AXE,0,None,748,'Extended axe','Open shell   /   55.6% of blade exposed'),
        (AXE,48,None,748,'AED plunge','Guard seated   /   5.37 BB spear projection'),
        (SNS,0,'detail',316,'Blade detail','Tapered waist   /   recessed chain   /   crescent hinge')]
    y=152
    w=W-108
    for i,(clip,f,part,h,title,note) in enumerate(rows):
        label(im,54,y,f'{i+1:02d}',25,GOLD,2)
        label(im,120,y-5,title,31,TYPE,0)
        label(im,W-55,y+2,note,23,FADE,3,'ra')
        y+=49
        angle=pose(clip,f)['root','rotation'][2]
        if part in ('blade','detail'):angle+=pose(clip,f)['sword_root','rotation'][2]
        q,frame=shot(scene,clip,f,part,-angle)
        center,edges=scene.rig.sample(clip,f/24)
        guard=scene.rig.names.index('guard')
        cheek=scene.rig.names.index('front_cheek')
        if i in (0,1,5):
            origin=center[guard]-.04*unit(edges[guard,0])
            anchor=(878,h*.44) if i<2 else (-46,h*.5)
            pixels=34 if i<2 else 73
        else:
            origin=center[cheek]-edges[cheek,0]-1.84*unit(edges[cheek,2])
            anchor=(1250,326)
            pixels=22.45
        R=bb.matrix_zyx(0,0,-angle).T
        basis=studio.camera([0,.09 if i!=5 else .24,1],frame,2*w,2*h,1.)[0]
        scale=unit(basis.T).T*[2*pixels,2*pixels,1]
        offset=np.r_[np.array(anchor)*2,0]-origin@R@scale
        def visible(item):
            xy=(item[0]@scale+offset)[:,:2]
            return (xy.max(0)>0).all() and (xy.min(0)<[2*w,2*h]).all()
        mask,hits=studio.raster(list(filter(visible,q)),(scale,offset),2*w,2*h)
        if i<5:assert not any(a.any() for a in (mask[0],mask[-1],mask[:,0],mask[:,-1])),i
        tile=illustrate(q,mask,hits,scale[:,2],atlases,f,w,h)
        pen=ImageDraw.Draw(tile)
        if i<5:
            tag={SNS:'SNS',DRAW:'MORPH',AXE:'AXE'}[clip]
            label(tile,26,20,f'{tag}  /  F{f:02d}',21,(206,218,230),2)
        if i in (0,1):
            u=anchor[0]
            left=u-(11.5635534+i*12)*pixels
            ry=h-39
            pen.line((left,ry,u,ry),GOLD,2)
            for xx in (left,u):pen.line((xx,ry-8,xx,ry+8),GOLD,2)
            label(tile,(left+u)/2,ry-35,('11.56 BB','23.56 BB')[i],20,GOLD,2,'ma')
        if i in (2,3,4):
            x0=anchor[0]
            xx=x0+25.4*pixels
            for x,t in ((x0,'NECK'),(xx,'APEX')):
                label(tile,x,18,t,18,TYPE,2,'ma')
                pen.line((x,44,x,60),GOLD,2)
                pen.polygon([(x-6,56),(x+6,56),(x,65)],GOLD)
            line_y=116 if i==2 else 467
            if i==2:
                left,right=x0,x0+(31.7679-10-14.4)*pixels
                cap='7.37 BB inside'
            elif i==3:
                left,right=x0-13.4*pixels,x0
                cap='13.40 BB exposed'
            else:
                left,right=xx,xx+5.3679*pixels
                cap='5.37 BB'
            pen.line((left,line_y,right,line_y),GOLD,2)
            for x in (left,right):pen.line((x,line_y-8,x,line_y+8),GOLD,2)
            label(tile,(left+right)/2,line_y+(-38 if i==2 else 14),cap,19,GOLD,2,'ma')
        im.paste(tile,(54,y))
        y+=h+28
    label(im,54,y,'07',25,GOLD,2)
    label(im,120,y-5,'Return to sword and shield',31,TYPE,0)
    label(im,W-55,y+2,'Close    /    withdraw    /    unfold',23,FADE,3,'ra')
    y+=49
    for i,f in enumerate((7,21,38,48)):
        tile=flat(scene,atlases,495,487,BACK,f,[-.13,.14,1],None,-24 if i<2 else 0,1.12)
        im.paste(tile,(54+i*511,y))
        label(im,54+i*511,y+499,f'RETURN  /  F{f:02d}',19,FADE,2)
    im=im.crop((0,0,W,y+558))
    im.save(PRE/'morph_strip.png')
    (PRE/'sword_morph_strip.png').write_bytes((PRE/'morph_strip.png').read_bytes())

def channels(scene,atlases):
    im=Image.new('RGB',(2028,1710),BG)
    header(im,'Surface studies     ·     4 pixels per BB unit     ·     640 × 640')
    w,h=628,513
    _,mask,hits,_=sample(scene,AXE,14,[-.12,.18,1],2*w,2*h,roll=-3,margin=1.065)
    x,y=hits[:,3:5].astype(int).T
    maps=current(atlases,5)
    entries=[('albedo','sRGB'),('normal','TANGENT  +Y'),('height','120–136  /  EXPANDED'),
             ('metallic','MER  /  R'),('roughness','MER  /  B'),('emissive','PEAK  /  MER G')]
    for j,(k,note) in enumerate(entries):
        u,v=54+(j%3)*646,161+(j//3)*586
        p=maps[k][y,x].astype(float)
        if k=='height':p=(p-120)*255/16
        rgb=np.full((2*h,2*w,3),(61,78,99) if k=='albedo' else PANEL,np.uint8)
        rgb[mask]=p if p.ndim==2 else p[:,None]
        im.paste(Image.fromarray(rgb).resize((w,h),Image.Resampling.BOX),(u,v))
        label(im,u,v+h+7,k.title(),26,TYPE,0)
        label(im,u+w,v+h+14,note,18,FADE,2,'ra')
    trim(im,1332)
    label(im,54,1353,'Dragon chain   /   Emission sequence',29,LILAC)
    label(im,1974,1360,'8 FRAMES   ·   10 FPS   ·   0.8 s',20,GOLD,2,'ra')
    _,mask,hits,_=sample(scene,AXE,14,[.02,.07,1],452,400,part='cable',roll=8,margin=.81)
    x,y=hits[:,3:5].astype(int).T
    for i in range(8):
        rgb=np.full((400,452,3),PANEL,np.uint8)
        a=current(atlases,i)
        rgb[mask]=np.minimum(255,a['albedo'][y,x]*.46+a['emissive'][y,x]*.76)
        im.paste(Image.fromarray(rgb).resize((226,200),Image.Resampling.BOX),(54+i*242,1418))
        label(im,167+i*242,1637,f'{i*100:03d} ms',21,FADE,2,'ma')
    im.save(PRE/'pbr_channels_sheet.png')


def motion_preview(scene,atlases):
    """One playback of the four saved clips at 24 fps with a continuous texture clock."""
    w,h=1024,736
    timeline=[(c,f) for c,n in FRAMES.items() for f in range(n)]
    materials=[current(atlases,i) for i in range(8)]
    gaze=unit(np.array([-.18,.15,1.]))
    right=unit(np.cross([0.,1.,0.],gaze))
    axes=np.array([right,np.cross(right,gaze),gaze]).T
    limits=[]
    for clip,f in timeline:
        c,e=scene.rig.sample(clip,f/24)
        mid=c@axes
        rad=abs(e@axes).sum(1)
        limits.append([(mid-rad).min(0),(mid+rad).max(0)])
    lo,hi=np.array(limits).transpose(1,0,2)[:,:,:2]
    def smooth(values,span):
        weight=np.hanning(span*2+3)[1:-1]
        return sum(np.roll(values,k-span,axis=0)*v for k,v in enumerate(weight/weight.sum()))
    centers=smooth((lo+hi)*.5,9)
    half=np.array([w*.47,h*.401])
    bounds=(np.maximum(hi-centers,centers-lo)/half).max(1)
    # Ease out in advance of the large backswing. Limit only the tightest lens.
    zoom=1/np.maximum(bounds,smooth(np.maximum.reduce([np.roll(bounds,j) for j in range(-5,6)]),7))
    y,x=np.ogrid[:h,:w]
    haze=np.exp(-((x/w-.54)/.58)**2-((y/h-.51)/.57)**2)
    bg=np.rint([18,27,43]+haze[...,None]*[49,65,78]).astype(np.uint8)
    labels=['Sword & shield','Fold & extend','Align','Insert','Open & ignite',
            'Charged axe','AED plunge','Recoil','Close','Extract','Unfold']
    def stage(c,f):
        if c==SNS:return 0
        if c==DRAW:return 1 if f<19 else 2 if f<30 else 3 if f<40 else 4
        if c==AXE:return 5 if f<29 or f>=77 else 6 if f<=58 else 7
        return 8 if f<15 else 9 if f<31 else 10
    def render(i):
        clip,f=timeline[i]
        q,_=scene.collect_quads(clip,f/24)
        matrix=axes*[zoom[i],zoom[i],1]
        offset=np.r_[[w/2,h/2+7]-centers[i]*zoom[i],0]
        mask,hits=studio.raster(q,(matrix,offset),w,h)
        assert not any(m.any() for m in (mask[0],mask[-1],mask[:,0],mask[:,-1]))
        maps=materials[i*10//24%8]
        u,v=hits[:,3:5].astype(int).T
        strength=.53+.56*dot(hits[:,-3:],unit(np.array([-.5,.63,1.])))
        light=maps['emissive'][v,u]
        rgb=bg.copy()
        rgb[mask]=np.minimum(255,maps['albedo'][v,u]*strength+light*.36)
        glow=np.zeros((h,w),np.uint8)
        glow[mask]=light.max(1)
        blur=Image.fromarray(glow).filter(ImageFilter.GaussianBlur(6))
        tile=picture(rgb+np.asarray(blur)[:,:,None]*np.array([.53,.09,.32],np.float32))
        label(tile,27,16,'Chained Acumen',32,TYPE,1)
        label(tile,w-26,19,labels[stage(clip,f)],23,TYPE,0,'ra')
        label(tile,28,h-43,clip.upper(),16,TYPE,2)
        label(tile,w-27,h-43,f'F {f:02d}   /   {FRAMES[clip]}',16,GOLD,2,'ra')
        pen=ImageDraw.Draw(tile)
        pen.line((29,h-14,w-29,h-14),(81,100,124),3)
        pen.line((29,h-14,29+(w-58)*(i+1)/len(timeline),h-14),GOLD,3)
        return tile
    dest=PRE/'sword_motion.webp'
    frames=len(timeline)
    ms=[round(1000*i/24) for i in range(frames+1)]
    render(0).save(dest.with_suffix('.new.webp'),save_all=True,append_images=[render(i) for i in range(1,frames)],
        loop=0,duration=np.diff(ms).tolist(),quality=91,method=3)
    dest.with_suffix('.new.webp').replace(dest)
    with Image.open(dest) as playback:
        assert playback.n_frames==frames
        playback.seek(frames-1)
        playback.load()
    return dict(frames=frames,ms=ms[-1],fps=24)

def rear_motion(scene,atlases):
    """Follow the shield through both transitions, keeping its X axis level."""
    w,h=800,504
    timeline=[(SNS,f) for f in range(30,48)]+[(DRAW,f) for f in range(58)]
    timeline+=[(AXE,f) for f in range(20)]+[(BACK,f) for f in range(48)]
    maps=[current(atlases,i) for i in range(8)]
    eye=unit(np.array([1.12,.21,-1]))
    right=unit(np.cross([0.,1.,0.],eye))
    mat=np.array([right,np.cross(right,eye),eye]).T*[40,40,1]
    origin=np.array([CX,-1.65,-3.38])
    offset=[w/2,h/2,0]-origin@mat
    # Rebuild the local view from the actual exported cheek, so that the
    # camera follows the shield even during the swing into alignment.
    def frame(i):
        clip,f=timeline[i]
        q,_=shot(scene,clip,f,'shield')
        j=scene.rig.names.index('back_cheek')
        centers,edges=scene.rig.sample(clip,f/24)
        target=centers[j]
        basis=unit(edges[j]).T
        visible=[]
        for p,uv,t in q:
            pos=(p-target)@basis+[CX,0,-1.84]
            xy=(pos@mat+offset)[:,:2]
            if (xy.max(0)>0).all() and (xy.min(0)<[w,h]).all():
                visible.append((pos,uv,t))
        mask,hits=studio.raster(visible,(mat,offset),w,h)
        u,v=hits[:,3:5].astype(int).T
        data=maps[i*10//24%8]
        strength=.58+.54*dot(hits[:,-3:],unit(np.array([.60,.56,-1.])))
        light=data['emissive'][v,u]
        rgb=np.full((h,w,3),PANEL,np.uint8)
        rgb[mask]=np.minimum(255,data['albedo'][v,u]*strength+light*.4)
        glow=np.zeros((h,w),np.uint8)
        glow[mask]=light.max(1)
        aura=np.asarray(Image.fromarray(glow).filter(ImageFilter.GaussianBlur(8)))
        out=Image.new('RGB',(w,h+56),BG)
        out.paste(picture(rgb+aura[:,:,None]*np.array([.44,.08,.28],np.float32)),(0,56))
        label(out,18,11,'Rear harness',24,TYPE,0)
        label(out,w-18,17,f'{clip.upper()}   /   F {f:02d}',18,GOLD,2,'ra')
        return out
    n=len(timeline)
    durations=np.diff([round(1000*i/24) for i in range(n+1)]).tolist()
    dest=PRE/'rear_motion.webp'
    frame(0).save(dest.with_suffix('.new.webp'),save_all=True,append_images=[frame(i) for i in range(1,n)],
        duration=durations,quality=92,method=3,loop=0)
    dest.with_suffix('.new.webp').replace(dest)
    with Image.open(dest) as playback:
        assert playback.n_frames==n
        playback.seek(n-1)
        playback.load()
    return dict(frames=n,fps=24,ms=sum(durations))

def compare_coordinates(scene):
    """Cross-check the collision transform against the previewer's independent tree walk."""
    rig=scene.rig
    signs=np.array([[1 if i&(1<<j) else -1 for j in range(3)] for i in range(8)])
    worst=0.
    poses=0
    # Use the unique UV origins to recover cube order after the outliner traversal.
    index={tuple(e['faces']['south']['uv'][:2]):i for i,e in enumerate(scene.bb['elements'])}
    for clip,frames in FRAMES.items():
        for f in np.linspace(0,frames,17):
            center,edges=rig.sample(clip,f/24)
            q,points=scene.collect_quads(clip,f/24)
            ids=[index[tuple(uv[0])] for _,uv,_ in q if tuple(uv[0]) in index]
            assert len(ids)==int((np.linalg.norm(edges[:,0],axis=1)>1e-12).sum())
            error=abs(center[ids,None,:]+signs@edges[ids]-points.reshape(-1,8,3)).max()
            worst=max(worst,float(error))
            poses+=1
    assert worst<1e-6
    return dict(samples=poses,max_corner_error_bb=worst)

def hashes(paths):
    return {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}

def exposure(scene,atlases):
    # Prove idle darkness structurally, independent of camera or texture time.
    # Only the lattice and the five phials use material 1. All of them are
    # collapsed through idle. The body atlas has no luminous pixels at all.
    rig=scene.rig
    fx=np.array([material[n]==E for n in rig.names])
    allowed={'chain_energy'}|{f'phial_cell_{j}' for j in range(1,6)}
    assert {rig.bones[i] for i in rig.owner[fx]}==allowed
    assert not atlases[0]['emissive'].any()
    for f in range(FRAMES[SNS]+1):
        _,e=rig.sample(SNS,f/24)
        assert not e[fx].any()
    # Keep an independent broadside comparison for the mechanical blade vein.
    result=[]
    for f in (40,54):
        q,_=shot(scene,DRAW,f,'blade')
        if not result:cam=studio.camera([0,0,1],q,2000,300,1.1)
        _,hits=studio.raster(q,cam,2000,300)
        x,y=hits[:,3:5].astype(int).T
        visible=np.zeros(len(x),bool)
        for n,side,face in faces(scene.bb):
            if n.startswith('vein_'):
                l,t,r,b=face['uv']
                visible|=(x>=l)&(x<r)&(y>=t)&(y<b)
        result.append(int(visible.sum()))
    assert result[1]>result[0]>0,result
    return dict(idle_visible_emission=0,unauthorized_emission_leaks=0,emitter_groups=sorted(allowed),
                static_emission_texels=0,chain_vein_pixels_f40_f54=result)

def silhouette():
    def paint(name,side,w,h,f):
        base=canvas(1)
        mat=material[name]
        c={P:[198,221,232],I:[87,96,111],C:[70,77,89],L:[71,56,60],S:[169,188,199],B:[236,246,249],E:[160,64,105]}[mat]
        if name.endswith(('_rim','_needle','_lip','_rachis')): c=[230,240,248]
        if name.endswith(('_fan','_fang','_root')): c=[145,174,192]
        base['albedo'][:]=c
        return {k:np.broadcast_to(a,(h,w)+a.shape[2:]) for k,a in base.items()}
    m=sculpt()
    m['name']+='  |  W1'
    a=layout(m,paint)
    m['textures']=[]
    for i,maps in enumerate(a):
        import io
        buffer=io.BytesIO()
        image=Image.fromarray(maps['albedo'][:CELL] if i else maps['albedo'])
        image.save(buffer,format='PNG')
        m['textures'].append(dict(name=f'palette_{i}.png',uuid=uid(f'w1/{i}'),id=str(i),
                                 internal=True,visible=True,path='',width=image.width,
                                 height=image.height,uv_width=image.width,uv_height=image.height,
                                 source='data:image/png;base64,'+base64.b64encode(buffer.getvalue()).decode()))
    path=MODEL.with_name('Arkveld_CB_W1.bbmodel')
    path.write_text(json.dumps(m,ensure_ascii=False,separators=(',',':'))+'\n')
    scene=bb.BBScene(path)
    scene.rig=Rig(m)
    out=Image.new('RGB',(2120,1960),BG)
    header(out,'Form study   /   V2.3     ·     Flat palette')
    for x,y,w,h,title,args in [
    (48,155,794,698,'01    /    Closed    +Z',(SNS,0,[0,0,1],'shield',-48)),
    (860,155,794,698,'02    /    Open    +Z',(AXE,0,[0,0,1],'shield',0)),
    (1672,155,400,698,'03    /    Edge',(SNS,0,[-.01,1,.16],'shield',12)),
    (48,931,742,613,'04    /    Rear    −Z',(SNS,0,[0,0,-1],'shield',-48)),
    (808,931,1264,613,'05    /    Charged axe',(AXE,14,[-.33,.26,1],None,5)),
    (48,1620,2024,265,'06    /    Crescent and sliding cheeks',(SNS,0,[0,.05,1],'blade',-74))]:
        out.paste(flat(scene,a,w,h,*args),(x,y))
        label(out,x,y+h+6,title,24)
    out.save(PRE/'w1_silhouette_sheet.png')


def document(motion,a):
    shell,iron,leather=[a['materials'][k] for k in (P,C,L)]
    rear=motion['rear_harness']
    (ROOT/'README.md').write_text(f"""# 07 · Chained Acumen · 锁刃龙盾斧 · V2.3

[Blockbench model](Model/Arkveld_CB.bbmodel) · [Identical V2 copy](Model/Arkveld_CB_V2.bbmodel) · [Rear study](Preview/rear_grip_study.png) · [Harness motion](Preview/rear_motion.webp) · [Full playback](Preview/sword_motion.webp) · [Showcase](Preview/showcase_sheet.png) · [Morph strip](Preview/morph_strip.png) · [GGX hero](Preview/pbr_hero.png) · [Channels](Preview/pbr_channels_sheet.png) · [Audit](Preview/deai_metrics.json)

![Cold sword and charged axe](Preview/pbr_hero.png)

## V2.3 changes

The four shield plates sweep from short barbs at the shaft to a longer sickle at the far jaw. Raised quills slide over the neighbouring plates as the wings close. Inclined steel rails narrow the blade waist around the spear. A common crown backs the two crescent hooks. The forged lower plate carries recessed, pewter-edged interlace. Wider hollow slides and a pinned collar reinforce the pole.

The portrait pairs the sword from `sns_idle` with the complete axe from frame 14 of `axe_charged_loop`. The second view of the sword appears only in the portrait. The source screenshots and the V2.2 project use the name *Abiding Gawain*. This edition uses *Chained Acumen*.

## Rear fittings

The left forearm passes through the cuff along shield X. The 3.70 × 0.92 BB leather grip crosses it along Y, 6.40 BB forward of the cuff. Both parts pivot 90° about separate Y pins on the outside of the rear cheek. The grip closes on frames 4–20 and the cuff on 7–24 of `morph_to_axe`. They reopen in reverse order. Five recessed phials light in sequence on frames 43–55 and retract completely in SnS.

| Deployed clearance | From bare cheek | From raised inlay |
| --- | ---: | ---: |
| Knuckles | {rear['grip_gap_to_back_cheek_bb']:.2f} BB | {rear['grip_knuckle_gap_bb']:.2f} BB |
| Forearm | {rear['cuff_gap_to_back_cheek_bb']:.3f} BB | {rear['cuff_forearm_gap_bb']:.3f} BB |

Every idle sample clears a 10 × 4 × 4 BB forearm block and a 3 × 3 × 1.91 BB knuckle block. The mounts are an original mechanical interpretation. The fit test uses rectangular gauges, without a character rig.

## Preserved sword transformation

The edit pose is the extended open axe. Two 6 BB telescopes, ±63° quillons, ±56° hooks and three sliding blade shells engage a hollow spine. The 63.36 BB axe shows 55.60% of the blade. A 13.40 BB plunge seats the guard and projects the spear 5.37 BB beyond the apex. Four chains carry 3, 4, 3 and 3 links.

The five stages of sword and shield, docking, axe lock, extended discharge and return span four clips. At 24 fps, play `sns_idle` (48 frames), `morph_to_axe` (58), `axe_charged_loop` (96, full plunge on 41–58) and `morph_to_sns` (48). The cutaway hides the front cover in panel 03. The back-carry study uses the opposite opening for storage. Both are preview views. The rear movie follows the shield through excerpts of the same four clips.

## Build and verification

Run `python3 Source/build_arkveld_cb.py` with NumPy, Pillow with WebP, and the staged Python helpers. The builder can use the installed Codex Python runtime. Use `--w1` to regenerate the [flat study](Preview/w1_silhouette_sheet.png) and its [model](Model/Arkveld_CB_W1.bbmodel).

The sword vein is recessed dark steel. Only the moving lattice and the five phials use the crimson-violet strip. They collapse to zero in idle. The body emission and its MER green channel stay black. The animated color sheet uses alpha 32 on luminous texels and 255 elsewhere.

- {motion['cubes']} cubes, minimum dimension {motion['min_dimension_bb']} BB. Zero meshes. All 33 original groups and eight rear groups match V2.2, including their pivots, parentage and {motion['keys']:,} keyframes. The front and rear fittings that were thinner than 0.28 BB now meet the minimum.
- The 15-axis SAT sweep checked {motion['animated_samples']:,} poses at 384 Hz plus edit and carry. Zero sampled penetrations or detachments and 0.0 BB error at all six joins. The checks include four hinge bearing faces per pose and the full sword channel. Verification used the saved JSON and the two supplied software renderers. The local Blockbench bridge was unavailable. This pass has no new live validation or external art score.
- The 640 × 640 sheet uses 4 px/BB and 2 px gutters. Both native groups embed color, +Y normal, height and MER. The companion 160 × 1280 maps run eight frames at 10 fps. Peak emission fills MER green. Standalone RGB emission retains hue.
- {a['uv']['positive']:,} positive UV determinants. Zero overlaps, checkerboards, unpadded orphans, matte white rims or black frames. Minimum normal blue {a['normal_min_blue']}. Height {a['height'][0]}–{a['height'][1]}. Overall quiet area {a['quiet_pct']}% across all sampled face texels, counting all eight ticks. Shell quiet area {shell['quiet_pct']}%. Carved gunmetal quiet area {iron['quiet_pct']}%, ΔL {iron['delta_L_pct']}%, metallic {iron['metallic_mean']}, roughness {iron['roughness_mean']}. Leather roughness {leather['roughness_mean']}, metallic zero.

| Date and object | Observation | Change | Evidence | Scope |
| --- | --- | --- | --- | --- |
| 2026-12-25 · Rear hinge | A Z-plane contact check alone misses transverse pin engagement. | Check contact along Y and projected overlap in XZ. | Minimum bearing overlap {rear['min_hinge_overlap_bb']} BB over {rear['hinge_face_tests']:,} hinge tests. | Rigid transverse pins |
| 2026-12-26 · Folding crescent | A thicker lower edge entered the guide during the first fit check. | Reduce the outward offset of the grind and check the full folded envelope at the slot. | Minimum lateral clearance {motion['sword_transformation']['folded_bore_clearance_y_bb']:.5f} BB. All six joins match. | Measured on this linear rig. Retest after rounding or retargeting. |
""",encoding='utf-8')

def build():
    for d in (MODEL.parent,TEX,PRE):d.mkdir(exist_ok=True)
    if '--w1' in sys.argv:return silhouette()
    model=sculpt()
    generated=layout(model)
    save(model,generated)
    twin=MODEL.with_name('Arkveld_CB_V2.bbmodel')
    assert twin.read_bytes()==MODEL.read_bytes()
    saved=json.loads(MODEL.read_text())
    atlases=reread(saved,generated)
    audit=check_paint(saved,atlases)
    print('PNG & native readback passed.',audit['uv'],flush=True)
    prior=verify_rig(saved)
    deai=audit_surfaces(saved,atlases)
    print('Native rig and independent face audit passed.',flush=True)
    motion=check_motion(saved)
    motion['v22_rig_sha256']=prior
    scene=bb.BBScene(MODEL)
    scene.rig=Rig(saved)
    motion['preview_comparison']=compare_coordinates(scene)
    print(f"{motion['animated_samples']} poses. All contacts, joins and preview coordinates passed.",flush=True)
    audit['emission']=exposure(scene,atlases)
    audit['unauthorized_emission_leaks']=audit['emission']['unauthorized_emission_leaks']
    audit['idle_visible_emission']=audit['emission']['idle_visible_emission']
    audit['quiet_pct']=round(sum(row['texels']*row['quiet_pct'] for row in audit['materials'].values())/
                             sum(row['texels'] for row in audit['materials'].values()),3)
    hero(scene,atlases)
    print('Hero complete.',flush=True)
    strip(scene,atlases)
    showcase(scene,atlases)
    channels(scene,atlases)
    rear_study(scene,atlases,motion['rear_harness'])
    print('Rendered all five stills. Encoding both 24 fps previews.',flush=True)
    motion['rear_playback']=rear_motion(scene,atlases)
    motion['playback']=motion_preview(scene,atlases)
    document(motion,audit)
    products=[MODEL,twin,ROOT/'README.md']+[texpath(i,k) for i,a in enumerate(atlases) for k in a]
    products+=[PRE/n for n in ('pbr_hero.png','morph_strip.png','pbr_channels_sheet.png','showcase_sheet.png','sword_morph_strip.png','sword_motion.webp','rear_grip_study.png','rear_motion.webp')]
    report=dict(weapon='07 · Chained Acumen',version='2.3',motion=motion,v2=audit,audit_deai_textures=deai,
        packing=dict(main_px=[SIZE,SIZE],chain_px=[CELL,CELL*8],px_per_bb=4,frames=8,fps=10,
                     channels=list(art.CHANNELS),native=['color','normal','height','mer'],
                     mer=['metallic','max(emissive RGB)','roughness'],emissive_alpha=32,unlit_alpha=255),
        methods=dict(
            motion='Read serialized linear channels at 384 Hz, including both endpoints. All pairs across populated bones, AABB rejection followed by the 15 SAT axes. Parallel cross products are discarded.',
            contact='Require one connected rigid component per populated group. Check both hinge bearings per mount in XZ on the local Y pins, and all remaining live parent-child bearings in XY on Z. Sword and shield meet only in the seated intervals. Hidden zero-scale effects are inactive.',
            harness='Clear gap from inner grip or arch surface to raised inlay. Bare cheek readings are separate. Physical gauges checked at every sampled idle pose.',
            regression='Compare V2.2 fingerprints for the complete 41-group skeleton, recursive parent tree and four animations.',
            continuity='Exact equality of keyed channels, world centers and edge vectors across two loop seams and four handoffs. The 10 fps texture clock runs independently.',
            exposure='Measure visible dark steel chain texels at docking frames 40 and 54. Verify all emitter groups collapse in idle and the static atlas is cold.',
            pixels='Audit face interiors before padding, every tick and every whole PNG. Use the staged normal-vector test and exact four-neighbor color and scalar tests.',
            matte='Check chitin and hide for four-sided maxRGB <= 36 borders and any minRGB >= 220 perimeter pixel.',
            contrast='Encoded Rec.709 luma span divided by 2.55. Quiet area is within one ramp step of the modal index for each face and material.',
            normals='Island-local +Y Sobel slopes from height, nearest connected quantized vectors.',
            hero='Perspective GGX, complete axe at loop frame 14 and isolated sword at SnS frame 0, shadow maps, skylight occlusion and cable spill.'),
        sha256=hashes(products))
    metrics=PRE/'deai_metrics.json'
    metrics.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f"{len(products)+1} outputs. Normal B >= {audit['normal_min_blue']}, height {audit['height']}.")
    return hashes(products+[metrics])

if __name__=='__main__':
    build()


