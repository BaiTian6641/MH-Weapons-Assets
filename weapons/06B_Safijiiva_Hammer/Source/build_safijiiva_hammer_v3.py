#!/usr/bin/env python3
"""Safi's Shattercrusher. Build the clay study with --clay, or the finished hammer by default."""
import argparse
import base64
import io
import json
import math
import os
from pathlib import Path
import sys
import uuid

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
MODEL, TEX, PRE, INPUT = [ROOT / s for s in ('Model', 'Textures', 'Preview', '_inputs')]
sys.path.insert(0, str(INPUT))
try:
    import numpy as np
    from PIL import Image, ImageFilter, ImageDraw, ImageFont
except ModuleNotFoundError:
    for rel in ('BlockBench-Skill/_venv/bin/python3',
                '.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3'):
        py = Path.home() / rel
        if __name__ == '__main__' and py.exists() and not py.samefile(sys.executable):
            os.execv(str(py), [str(py), '-B', *sys.argv])
    raise
import deai_mc_tex as ink
import preview_bbmodel_fast as fast
import preview_pbr as pbr

STEM = 'Safijiiva_Hammer'
FINAL, ALIAS, CLAY = [MODEL / (STEM+s+'.bbmodel') for s in ('', '_V2', '_W1')]
FPS, HZ, N, LIVE, PAD = 24, 10, 1024, 256, 2
COLD, WAKE, IDLE, SLAM, SEAL = ('dormant_idle', 'awaken_charge', 'awakened_idle_blink',
                                'big_bang_impact_surge', 'seal_dormant')
ENDS = {COLD:96, WAKE:48, IDLE:96, SLAM:48, SEAL:48}
# Construction coordinates are relative to the eyes. Export relative to the hands.
HEAD = np.array([0.,24.,0.])
ZERO = (0,0,0)
SWATCH = dict(scale='9c2332', wine='601529', glass='202034', basalt='121320',
              bronze='773529', edge='ac6443', hide='39282b', coal='0c0916',
              iris='ffbe23', plasma='c052ed')
SIDES = ((1,'near'),(-1,'far'))


def uid(s):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'Tass/06B/V3/'+s))


def vec(v):
    return np.round(v, 6).tolist()


def png(a):
    buf = io.BytesIO()
    Image.fromarray(a).save(buf, 'PNG')
    return buf.getvalue()


def texture(name, data, index, group=None, channel='color', glow=False):
    w, h = Image.open(io.BytesIO(data)).size
    t = dict(name=name+'.png', id=str(index), uuid=uid('texture/'+name), path='',
             mode='bitmap', internal=True, file_format='png', width=w, height=h,
             uv_width=w, uv_height=w, visible=channel=='color' and group!='sources',
             render_mode='emissive' if glow else 'default',
             source='data:image/png;base64,'+base64.b64encode(data).decode())
    if group:
        t.update(group=uid(group), pbr_channel=channel)
    if h>w:
        t.update(fps=HZ, frame_time=2, frame_order_type='loop', frame_interpolate=False)
    return t


class Sculpt:
    """Store the open pose. Each moving group knows the travel back to its seat."""
    def __init__(self):
        self.nodes, self.stroke, self.surfaces = {}, {}, {}
        self.bb = dict(meta=dict(format_version='5.0', model_format='free', box_uv=False),
                       name="Safi's Shattercrusher | 冥赤龙觉醒大锤 · V3",
                       model_identifier='safijiiva_hammer', resolution=dict(width=8,height=8),
                       groups=[], elements=[], outliner=[], animations=[], textures=[])
        self.group('grip', -HEAD, None)
        self.group('cranium', (0,-9,0))

    def group(self, name, pivot=ZERO, parent='grip', motion=None):
        node = dict(uuid=uid(name), children=[], isOpen=False)
        self.nodes[name] = node
        self.bb['groups'].append(dict(uuid=uid(name), name=name, origin=vec(HEAD+pivot),
                           rotation=list(ZERO), export=True, isOpen=False, visibility=True))
        (self.nodes[parent]['children'] if parent else self.bb['outliner']).append(node)
        if motion:
            self.stroke[name] = motion
        return name

    def box(self, g, tag, p, size, mat, rot=ZERO, live=None):
        name = f"{len(self.bb['elements']):03}_{tag}"
        key = uid(name)
        pos, radius = HEAD+p, np.array(size)/2
        faces = {}
        for side in fast.FACES:
            m = live[1] if live and side==live[0] else mat
            self.surfaces[key,side] = m
            faces[side] = dict(texture=list(SWATCH).index(m), uv=[0,0,8,8])
        e = dict(name=name, uuid=key, type='cube', origin=vec(pos), rotation=vec(rot),
                 box_uv=False, autouv=0, faces=faces, visibility=True, export=True)
        e['from'], e['to'] = vec(pos-radius), vec(pos+radius)
        self.bb['elements'].append(e)
        self.nodes[g]['children'].append(key)

    def span(self, g, tag, start, end, w, d, mat, lap=.4, roll=0):
        # The long local Y axis follows the chord. Roll the section around it
        # before the pitch and turn, keeping the scale crest on the outside.
        a, b = np.array(start), np.array(end)
        x,y,z = b-a
        angle = np.degrees([math.atan2(z,math.hypot(x,y)),0,math.atan2(-x,y)])
        if roll:
            r = fast.matrix_zyx(*angle) @ fast.matrix_zyx(0,roll,0)
            angle = np.degrees([math.atan2(r[2,1],r[2,2]),math.asin(-r[2,0]),
                                math.atan2(r[1,0],r[0,0])])
        self.box(g,tag,(a+b)*.5,(w,np.linalg.norm(b-a)+lap,d),mat,angle)

    def horn(self, g, tag, points, widths, ratio=.90, mat='glass'):
        for i,(a,b,w) in enumerate(zip(points,points[1:],widths)):
            self.span(g,tag,a,b,w,w*ratio,mat, min(.64,w*.54))

    def handle(self):
        g = self.group('sinew', (0,-24,0))
        # Keep two uninterrupted hand spans under the S bend.
        self.span(g,'tang',(-.76,-34,0),(.49,-20,.13),1.75,1.81,'wine')
        for i in range(12):
            t = i/11
            p = (-.74+1.2*t,-33.25+1.14*i,.12*t)
            w = 2.17+.15*math.cos(t*math.tau)
            self.box(g,'hide_lap',p,(w,1.27,w+.04),'hide',(2,16*t-7,-13+2*math.sin(i)))
        for y,x in [(-34,-.83),(-20,.5)]:
            self.box(g,'ferrule',(x,y,0),(2.54,.85,2.49),'bronze',(0,4,-6))
            self.box(g,'rolled_lip',(x,y+.18,0),(2.64,.32,2.58),'edge',(0,4,-6))
        n = self.group('vertebrae',(0,-20,0))
        route = [(.4,-20.3,.10), (1.38,-18.46,.15),(2.96,-16.93,.3),(3.46,-15.16,.24),
                 (2.94,-13.55,-.07),(1.38,-11.4,-.32),(.1,-9.1,0)]
        for i,(a,b) in enumerate(zip(route, route[1:])):
            w = [2.15,2.36,2.45,2.65,3.05,3.55][i]
            self.span(n,'vertebra',a,b,w,w*.91,'wine',.63,7*i-10)
            x,y,z = np.mean([a,b],axis=0)
            r = [1,1.16,1.23,1.38,1.54,1.63][i]
            for s,_ in SIDES:
                self.box(n,'spinal_scale',(x+.13,y+.08,z+s*w*.41),
                         (w*.83,1.92,.79),'scale',(s*11,s*-12,[-28,-50,-27,7,21,32][i]))
            self.span(n,'dorsal_fin',(x+.56*r,y+.4,z),(x+1.6*r,y-.48,z-.07*i),
                      1.25,1.42,'bronze' if i==0 else 'glass')
            self.span(n,'dorsal_tip',(x+1.39*r,y-.32,z-.07*i),(x+1.83*r,y-1.37,z-.1*i),
                      .59,.8,'glass')
        p = self.group('counterweight',(-.88,-34,0))
        self.box(p,'heel',(-1,-35.89,0),(3.57,3.3,3.4),'wine',(0,9,-12))
        self.box(p,'heart',(-1.02,-36.18,0),(2.66,3.58,3.87),'scale',(0,0,41))
        for s,_ in SIDES:
            self.horn(p,'heel_claw',[(-1+s*.9,-34,.05),(-1+s*2.54,-35.38,.3),
                         (-1+s*2.85,-36.84,.23),(-1+s*2.04,-38.45,.22),(-1+s*.79,-39.26,.17)],
                      [1.92,1.73,1.22,.65],1.2)
            self.box(p,'heel_scute',(-.96,-35.58,s*1.95),(2.15,1.5,.8),'scale',(0,s*16,-26))
            self.span(p,'heel_fang',(.37,-34.56,s*1.29),(-.91,-36.72,s*2.68),
                      1.13,1.05,'glass')
        self.box(p,'pommel_point',(-1.23,-37.45,0),(1.72,2.25,1.64),'bronze',(0,16,-20))

    def yoke(self):
        g = self.group('throat',(0,-10,0),'cranium')
        for y,w,d,h,paint in [(-12.1,4.35,3.9,1.22,'glass'),(-11.77,5.05,4.55,.62,'edge'),
                              (-11,6.32,5.6,1.27,'bronze'),(-10.3,7.4,6.7,.63,'basalt'),
                              (-9.42,8.13,7.63,1.76,'wine')]:
            self.box(g,'socket',(1.01-(y+11)*.41,y,0),(w,h,d),paint,(0,3,17))
        for s,_ in SIDES:
            self.box(g,'gorget',(.27,-10.1,3.32*s),(4.48,2.33,1.44),'scale',(s*20,0,12))
            self.box(g,'keystone',(.38,-10.1,4.1*s),(1.91,2.15,.92),'bronze',(s*15,0,43))
            for a in (-1,1):
                self.horn(g,'socket_spur',[(.4+2.12*a,-9.31,2.22*s),(.7+3.6*a,-10.33,3.01*s),
                                        (1.16+4.06*a,-11.93,3.48*s)],[1.61,.81])
                self.span(g,'gorget_wing',(.45+1.44*a,-10.6,2.4*s),
                          (.16+3.57*a,-8.41,3.67*s),1.84,1.78,'wine')

    def skull(self):
        g = self.group('marrow',ZERO,'cranium')
        self.box(g,'braincase',(0,-.28,0),(15.84,12.47,11.92),'wine')
        self.box(g,'sphenoid',(-.3,-.23,0),(19.46,8.87,10.67),'wine')
        self.box(g,'palate',(-.33,-6.74,0),(11.3,3.98,9.44),'wine',(0,0,3))
        for a in (-1,1):
            self.box(g,'mandible',(6.13*a,-5.49,0),(6.12,4.58,10.44),'wine',(0,0,33*a))
            self.box(g,'temple',(7.52*a,2.9,0),(4.22,6.16,10.24),'wine',(0,0,30*a))
        # A blunt octagonal striking surface. The edge rolls into the cheeks.
        g = self.group('striking_face',(-10,0,0),'cranium')
        for x,w,r,mat in [(-9.64,2.38,6.85,'wine'),(-11.18,2.01,6.32,'basalt'),
                          (-12.5,1.75,5.91,'bronze')]:
            self.box(g,'anvil',(x,-.4,0),(w,r*1.97,r*1.05),mat)
            self.box(g,'anvil',(x+.03,-.4,0),(w,r*1.04,1.94*r),mat)
            self.box(g,'chamfer',(x+.052,-.4,0),(w,r*1.46,r*1.48),mat,(45,0,0))
        for i in range(8):
            theta = math.radians(i*45)
            self.box(g,'strike_bevel',(-12.53,5.59*math.cos(theta)-.4,5.59*math.sin(theta)),
                     (1.72,.94,4.56),'edge' if i%4==0 else 'bronze',(i*45,0,0))
        self.box(g,'hammerstone',(-13.48,-.4,0),(.6,6.27,6.27),'bronze',(45,0,0))
        self.box(g,'hammerstone',(-13.51,-.4,0),(.68,5.7,5.7),'bronze')
        tail = self.group('occiput',(8,1,0),'cranium')
        self.box(tail,'poll',(8.83,.22,0),(4.37,8.58,8.96),'wine',(0,0,-14))
        for j,z in enumerate((-3.31,0,3.31)):
            for i in range(3):
                y = 3.65-3.36*i
                x = 9.23+.97*(j==1)-.49*i
                self.box(tail,'nuchal_plate',(x,y,z),(4.54,3.43,3.46),'scale',
                         (0, (1-j)*12,16-i*14))
                self.span(tail,'nuchal_horn',(x+1,y-.43,z),(x+3.2+.8*(j==1),y+1.36-i*.49,z*1.2),
                          2.21,2.48,'glass')
                self.span(tail,'nuchal_tip',(x+2.91+.8*(j==1),y+1.14-i*.49,z*1.17),
                          (x+4.02+1.58*(j==1),y+2.86-i*.86,z*1.17),1.06,1.39,'glass')

    def orbit(self,s,label):
        g = self.group(label+'_orbit',(0,0,s*6),'cranium')
        face = 'south' if s>0 else 'north'
        self.box(g,'sclera',(0,0,s*6.06),(10.35,9.87,1.04),'coal')
        eye = self.group(label+'_iris',(0,0,s*6.8),g,('eye',s))
        self.box(eye,'cornea',(0,0,s*6.71),(9.56,9.02,.8),'coal',live=(face,'iris'))
        pupil = self.group(label+'_pupil',(0,0,s*7.26),eye,('slit',s))
        for j,(w,h) in enumerate([(1.38,2.82),(1.04,4.36),(.69,5.91),(.34,6.97)]):
            self.box(pupil,'slit',(0,0,s*(7.35-.045*j)),(w,h,.52),'coal')
        for a in (-1,1):
            # Taper the aperture at both corners. Only the center shutters meet.
            self.box(g,'canthus',(a*5.02,.01,s*7.22),(1.42,6.06,2.37),'bronze',
                     (0,s*a*14,a*-4))
            for v in (-1,1):
                self.box(g,'tear_duct',(a*3.79,v*3.21,s*7.13),(2.08,3.82,1.85),'coal',
                         (0,0,41*a*v))
                self.box(g,'orbit_ridge',(a*4.65,v*3.96,s*7.39),(2.27,4.53,2.08),
                         'scale' if v>0 else 'wine', (s*v*-8,s*a*11,48*a*v))
        for v,title in ((1,'brow'),(-1,'cheek')):
            travel = 3.76 if v>0 else 3.58
            y = v*travel
            lid = self.group(label+'_'+title,(0,y,s*7.65),g,('lid',s,v,travel))
            # The outer half of the upper shutter tucks under the arch.
            pitch = -33*s if v>0 else s*19
            def fold(tag,x,h,z,size,material,r=ZERO):
                point = np.array([0,y,s*7.65])+fast.matrix_zyx(pitch,0,0) @ [x,v*h,s*z]
                self.box(lid,tag,point,size,material,(pitch+r[0],r[1],r[2]))
            fold('lid',0,2.48,.1*v,(9.54,5.24,1.22),'wine')
            fold('lash',0,.21,.55+.09*v,(6.5,.66,.75),'bronze',(0,0,v*3))
            fold('glabella',-.16,1.35,.81,(2.64,2.64,1.32),'scale',
                     (-s*v*9,0,38))
            for a in (-1,1):
                fold('lid_fold',2.59*a,1.46,.75,(4.44,2.68,1.46),'scale',
                         (s*v*12,s*a*7,-a*v*19))
                fold('lash_point',3.48*a,.32,.72,(3.55,.88,.97),
                         'bronze',(s*v*8,0,-a*v*32))
                fold('brow_crest',3.42*a,3.07,.16,(3.41,3.1,2.46),
                         'scale' if v>0 else 'wine',(s*v*14,s*a*9,a*v*28))
        for a in (-1,1):
            self.box(g,'squamosal',(a*6.88,-1.32,s*6.08),(4.82,6.12,2.51),'wine',
                     (0,a*s*13,a*-9))
            for i in range(3):
                self.box(g,'cheek_scale',(a*(5.78+.62*i),1.98-1.83*i,s*(7.21-.22*i)),
                         (2.39,3.22,1.32),'scale',(s*11,s*a*19,a*(20+i*6)))
            self.box(g,'jaw_scale',(a*4.1,-6.36,s*5.95),(4.62,3.34,2.62),'scale',
                     (-s*15,a*s*18,a*24))
        self.box(g,'chin',(0,-7.29,s*5.28),(5.87,3.47,2.82),'wine',(-s*25,0,0))
        self.box(g,'mentum',(0,-8.12,s*6.8),(2.65,2.81,2.19),'scale',(-s*21,0,42))

    def talons(self,s,label):
        g = self.group(label+'_talons',(0,-9,3*s),'cranium')
        def trace(points, widths, tag, ratio=1):
            self.horn(g,title+'_'+tag,[(a*x,y,s*z) for x,y,z in points],widths,ratio)

        # Broad knuckles at the throat, curved cutting edges sweeping inward.
        for a,title in [(-1,'anvil'),(1,'poll')]:
            self.box(g,'knuckle',(a*4.41,-8.02,s*4.37),(4.38,3.11,3.79),'basalt',
                     (-s*14,a*s*16,a*27))
            self.box(g,'carpal_scale',(a*4.82,-8.25,s*5.89),(3.72,2.53,1.82),'wine',
                     (-s*6,a*s*14,a*21))
            trace([(3.23,-9.14,3.63),(6.39,-8.31,5.05),(8.64,-6.62,6.18),
                   (9.76,-4.11,6.96),(9.32,-1.47,7.74),(7.37,.25,8.46),(5.08,.89,9.17)],
                  [3.71,3.65,3.25,2.77,2.07,1.08],'great_claw',1.05)
            trace([(5.31,-8.79,5.87),(7.76,-6.91,7.12),(8.85,-4.31,8.08),
                   (8.57,-2.19,8.67)],[1.74,1.48,.89],'facet')
            trace([(1.34,-9.37,4.23),(3.72,-7.91,6.65),(5.47,-5.84,8.01),
                   (5.62,-3.84,8.95),(4.62,-2.44,9.42),(3.01,-1.74,9.53)],
                  [2.74,2.64,2.03,1.35,.65],'sickle',1.06)
        for a in (-1,1):
            title = 'anvil' if a<0 else 'poll'
            g = self.group(label+('_left' if a<0 else '_right')+'_horn',
                           (a*5.28,5.56,s*6.32),'cranium',('horn',s,a))
            trace([(7.25,5.72,5.41),(6.22,5.69,7.68),(4.43,4.89,8.97),
                   (3.29,3.91,9.57),(2.32,2.25,9.61)],[2.96,2.49,1.78,.82],'brow_hook')
            trace([(6.18,4.87,6.38),(6.35,6.77,7.51),(7.35,9.24,7.47),
                   (8.87,10.88,6.79),(10.53,11.73,5.83)],[2.91,2.28,1.49,.65],'temple_horn')


    def crown(self):
        arc = [(-10.25,.09),(-9.12,3.63),(-6.32,6.41),(-2.53,7.85),
               (1.57,8.05),(5.32,7.2),(8.43,5.27),(10,1.75)]
        crest = self.group('dome',(0,5,0),'cranium')
        for i,(a,b) in enumerate(zip(arc,arc[1:])):
            x,y = np.mean([a,b],axis=0)
            dx,dy = np.subtract(b,a)
            width,theta = math.hypot(dx,dy),math.degrees(math.atan2(dy,dx))
            def local(u,r,z):
                return (x+(u*dx-r*dy)/width,y+(u*dy+r*dx)/width,z)
            self.box(crest,'vault',local(0,-.38,0),(width+1.62,4.64,12.85),'wine',(0,0,theta))
            self.box(crest,'keel',local(0,.73,0),(width+1.23,2.66,6.31),'scale',(0,0,theta-6))
            self.box(crest,'crown_spine',local(.53,1.89,0),(width*.85,1.56,3.33),'wine',
                     (0,0,theta+18))
            self.box(crest,'scute',local(1.27,2.81+.35*(i%2),0),(width*.87,1.52,2.16),'glass',
                     (0,0,theta+42))
            for s,label in SIDES:
                g = self.group(f'{label}_seam_{i}',local(0,0,s*6.45),'cranium',('seam',s,i))
                face = 'south' if s>0 else 'north'
                self.box(g,'fissure',local(0,-.04,s*(6.8+.053*(i%2))),
                         (width+.59,3.26,1.39),'basalt',(0,0,theta),live=(face,'plasma'))
                v = np.array([-dy/width,dx/width,0])
                g = self.group(f'{label}_plate_{i}',local(-.7,.1,s*2.46),'cranium',('plate',s,i,v))
                self.box(g,'shield_scale',local(-.18,2.34-.53*(i in (0,6)),s*4.45),(width+1.15,2.84,5.36),
                         'scale',(-s*13,0,theta-6))
                self.box(g,'overlap',local(.27,2.34-.71*(i in (0,6)),s*6.67),(width*.94,2.09,2.31),
                         'scale',(s*7,s*12,theta+17))
                self.box(g,'raised_rib',local(.56,3.34-.96*(i in (0,6)),s*4.2),(width*.73,1.35,3.67),
                         'wine' if i%3==0 else 'scale',(-s*16,0,theta+23))
                self.box(g,'incisor',local(-.77,1.06,s*7.22),(1.81,1.44,1.45),'wine',
                         (s*8,s*14,theta+37))

    def build(self):
        self.handle()
        self.yoke()
        self.skull()
        for s,label in SIDES:
            self.orbit(s,label)
            self.talons(s,label)
        self.crown()
        return self.bb


def pose(rig, opened, lids=None, flare=0., constrict=0., wave=0., sweep=None):
    result = {}
    for bone, (kind,s,*rest) in rig.stroke.items():
        closed = 1-opened
        if kind == 'lid':
            v, travel = rest
            k = (opened if lids is None else lids)
            result[bone] = dict(position=(0,-v*travel*(1-k),0),
                                rotation=(s*(33 if v>0 else -19)*(1-k),0,0))
        if kind == 'eye':
            result[bone] = dict(position=(0,0,-s*3.1*closed))
        if kind == 'slit':
            result[bone] = dict(scale=(1-.37*constrict,1+.08*constrict,1))
        if kind == 'horn':
            a, = rest
            result[bone] = dict(rotation=(s*6*closed,0,a*(6*closed-7*flare)))
        if kind in ('seam','plate'):
            i = rest[0]
            if sweep is not None:
                # Raise the shields first. Light follows them from the striking face.
                start = 2+1.6*i+(4 if kind=='seam' else 0)
                closed = 1-ease(sweep,start,start+18)
            breath = flare+wave*math.cos(.8*i-.4*s)
            if kind=='seam':
                result[bone] = dict(position=(0,0,s*(-3.19*closed+.18*breath)))
            else:
                shift = rest[1]*(1.14*breath-1.85*closed)
                shift[2] = s*(.27*breath-.24*closed)
                result[bone] = dict(position=shift,rotation=(s*(4*closed-6*breath),0,-4*breath))
    return result


def clip(rig,title,samples,loop=False):
    tracks = {}
    for bone, channels in samples[0][1].items():
        keys = []
        for ch in channels:
            values = [vec(p[bone][ch]) for _,p in samples]
            for i, (frame, _) in enumerate(samples):
                if 0<i<len(values)-1 and values[i-1]==values[i]==values[i+1]:
                    continue
                point = {k:str(v if v else 0) for k,v in zip('xyz',values[i])}
                keys.append(dict(uuid=uid(f'{title}/{bone}/{ch}/{frame}'), channel=ch,
                                 time=frame/FPS, data_points=[point], interpolation='linear'))
        tracks[uid(bone)] = dict(name=bone,type='bone',quaternion_interpolation=False,keyframes=keys)
    rig.bb['animations'].append(dict(name=title, uuid=uid(title), snapping=FPS, override=False,
                              loop='loop' if loop else 'hold', length=samples[-1][0]/FPS, animators=tracks))


def clay(rig):
    for i,(name,rgb) in enumerate(SWATCH.items()):
        pixels = np.tile(np.frombuffer(bytes.fromhex(rgb),np.uint8),(8,8,1))
        rig.bb['textures'].append(texture(name,png(pixels),i))
    clip(rig,'study',[(0,pose(rig,0)),(24,pose(rig,1)),(48,pose(rig,1,flare=1))])
    CLAY.write_text(json.dumps(rig.bb,ensure_ascii=False,separators=(',',':')))
    scene = fast.BBScene(CLAY)
    sheet = Image.new('RGB',(1800,1480),'#171622')
    for i,(d,t) in enumerate([('south',0),('south',1),('north',1),('west',1),
                              ('east',0),([-.52,.42,1],1),([.66,.29,-1],2),('top',1)]):
        q,p = scene.collect_quads('study',t)
        image = fast.rasterize_scene(scene,q,p,dict(res=[446,736],view=d,t=t,margin=1.09),
                                     bg_rgb=(92,90,109))
        sheet.paste(image,(450*(i%4),740*(i//4)))
    sheet.save(PRE/'w1_silhouette_sheet.png')


def ease(x, a, b):
    t = max(0.,min(1.,(x-a)/(b-a)))
    return t*t*(3-2*t)


def phrase(f, *points):
    for (a,v),(b,w) in zip(points,points[1:]):
        if f<=b:
            return v+(w-v)*ease(f,a,b)
    return points[-1][1]


def performance(rig, title, f):
    # All state changes end on one of two resting poses.
    t = f/ENDS[title]
    breath = math.sin(math.pi*t)**2
    sway, recoil, twist, hit, flare, focus, wave = [0.]*7
    opened = lids = 0. if title==COLD else 1.
    if title==COLD:
        sway = .37*breath
    elif title in (WAKE,SEAL):
        k = f if title==WAKE else ENDS[title]-f
        opened = ease(k,4,29)
        lids = ease(k,13,36)
        flare = phrase(k,(0,0),(12,0),(30,.49),(42,-.06),(48,0))
        focus = phrase(k,(0,0),(17,-.44),(34,.79),(48,0))
        sway = -.73*breath
        twist = 1.8*breath
    elif title==IDLE:
        lids = 1-ease(f,45,50)+ease(f,52,60)
        focus = .29*breath-.49*(1-lids)
        sway = .73*breath
        flare = .24*breath
        wave = .13*math.sin(math.tau*t)*breath
    elif title==SLAM:
        # Compression, anvil contact, delayed socket kick, two decaying returns.
        recoil = phrase(f,(0,0),(14,-7.4),(20,-9.1),(26,14.5),(30,-5.3),(35,2.45),(41,-.76),(48,0))
        twist = phrase(f,(0,0),(17,-4),(26,5.4),(32,-2.6),(39,.61),(48,0))
        hit = phrase(f,(0,0),(23,0),(26,1),(30,-.34),(36,.12),(45,0),(48,0))
        flare = phrase(f,(0,0),(13,.27),(21,.82),(24,.52),(27,1.29),(34,.29),(39,.42),(48,0))
        focus = phrase(f,(0,0),(14,-.52),(24,.98),(30,1),(43,-.17),(48,0))
        lids = 1-.25*ease(f,20,25)+.25*ease(f,26,34)
    p = pose(rig,opened,lids,flare,focus,wave,k if title in (WAKE,SEAL) else None)
    if title==IDLE:
        for s,label in SIDES:
            p[label+'_iris']['position'] = (0,0,-s*3.1*ease(1-lids,.72,1))
    p['grip'] = dict(rotation=(sway*.8,twist+sway,recoil+.42*sway),
                     position=(hit*.52,sway*.19-hit*.76,0))
    p['cranium'] = dict(rotation=(hit*1.9,0,-hit*3.21),position=(hit*.53,-hit*.27,0))
    return p


def animate(rig):
    for title,last in ENDS.items():
        samples = [(f,performance(rig,title,f)) for f in range(last+1)]
        clip(rig,title,samples,title in (COLD,IDLE))


# Color, finish and relief are authored separately. Cool plum in the cuts,
# oxblood across the shield scales, a little copper at the bearing edges.
def recipes():
    ink.RECIPES.update({
        'scale': ink.Recipe('2b0c1d 491024 671326 841826 a5202a bd3333 db5b40',
                            (110,161),(21,54),48),
        'wine': ink.Recipe('290e1c 3c0f1f 501122 651628 841c29 a32b2d b54436',
                           (133,175),(19,48),43),
        'glass': ink.Recipe('090912 0f101b 191a29 262537 373a50 535976 777f9e',
                            (62,113),(32,83),48),
        'basalt': ink.Recipe(ink.RECIPES['volcanic_obsidian'].colors,(95,149),(23,63),42,(3,)),
        'bronze': ink.Recipe('29141b 411a21 602421 7c3226 97442c b9613d db8755',
                             (74,135),(144,207),56),
        'edge': ink.Recipe('341a22 532324 713326 8b462e ae623c c88454 e5af77',
                           (71,125),(171,220),63),
        'hide': ink.Recipe('281922 2b1c26 35222b 422c31 543633 694136 7b5042',
                           (199,229),(0,0),32),
        'coal': ink.Recipe('06050b 0c0811 110c15 180f1c 21141e 301826 441e2b',
                           (130,156),(0,0),30),
        'iris': ink.Recipe('230f19 61141a 9f230e d04a09 eb7807 ffa511 ffca21 ffe768 fff9bc',
                           (77,123),(0,0),100,(7,8)),
        'plasma': ink.Recipe('180f26 2a113e 3f145f 60198c 9322b7 d140c3 f878d9 ffd8ed',
                             (89,134),(0,0),100,(7,))
    })
    ink.MATTE_FACES.update(('scale','wine','hide'))
    ink.EMISSIVES.update(('plasma','iris'))


def calm(a):
    """Join brush tips, then give tiny facets a coherent middle value."""
    while True:
        ink.cluster(a,a)
        count = np.bincount(a.ravel(),minlength=7)
        base = count.argmax()
        if count[max(0,base-1):base+2].sum() >= a.size*.56:
            return
        accents = np.flatnonzero((count>0)&(abs(np.arange(7)-base)>1))
        i = accents[count[accents].argmin()]
        a[a==i] = base+int(np.sign(i-base))


class Contact:
    """Sample nearby solid surfaces at the painted pixel centres in Edit pose."""
    def __init__(self, bb):
        parts = bb['elements']
        self.c = np.array([e['origin'] for e in parts])
        self.r = np.array([np.subtract(e['to'],e['from'])*.5 for e in parts])
        self.basis = np.array([fast.matrix_zyx(*e['rotation']) for e in parts])
        self.reach = np.linalg.norm(self.r,axis=1)
        self.bits = np.array([[1 if k & (1<<i) else -1 for i in range(3)] for k in range(8)])

    def sample(self,i,side,b):
        tl,tr,bl,_ = self.bits[list(fast.FACES[side])]
        xyz = self.c[i]+((tl+(tr-tl)*b.u[...,None]+(bl-tl)*b.v[...,None])*self.r[i])@self.basis[i].T
        p = xyz.reshape(-1,3)
        nearby = np.linalg.norm(self.c-self.c[i],axis=1)<self.reach+self.reach[i]+.8
        nearby[i] = False
        near = np.flatnonzero(nearby)
        # A small group of neighbors around each island provides contact shade
        # without baking the studio lights into the paint.
        d = np.linalg.norm(self.c[near]-p.mean(0),axis=1)-self.reach[near]
        j = near[np.argsort(d)[:20]]
        at = np.einsum('nji,jik->njk',p[:,None,:]-self.c[j],self.basis[j])
        dist = (abs(at)-self.r[j]).max(2).min(1,initial=2)
        ao = np.clip((.62-dist)/.65,0,1).reshape(b.v.shape)
        normal = self.basis[i]@np.cross(bl-tl,tr-tl)/4
        return ao,normal


CUTS = (('...++++','..++...','++....-','....---','..---..'),
        ('..++++..','+++...--','....---.','..---...'),
        ('.....++','...+++.', '.++....','....---','...--..'),
        ('..++..','++...-','...---','..--..'))
CHIPS = (('..+++','+++..'),('...--','---..'),('++..','..--'),('..---','---..'))


def accents(b,count,shapes,flip):
    for _ in range(count):
        mark = b.rng.choice(shapes)
        if flip:
            mark = tuple(s[::-1] for s in mark)
        b.stamp(b.rng.randint(-1,max(-1,b.w-len(mark[0]))),
                b.rng.randint(-1,max(-1,b.h-len(mark))),mark,ink.SOFT)


def surface(b,mat,tag,ao,n):
    h,w = b.h,b.w
    u,v = b.u,b.v
    light = float(n @ [-.29,.65,.04])+.25*abs(n[2])
    mirror = b.rng.random()<.5
    x = 1-u if mirror else u
    rng = b.rng
    if mat in ('scale','wine'):
        axis = .38+.22*np.sin(3.7*v+rng.uniform(-1,1))
        crest = .82-2.35*abs(x-axis)-.94*v
        plane = 3.22+light+crest+rng.uniform(-.18,.24)
        if tag in ('glabella','cheek_scale','raised_rib','spinal_scale','heel_scute'):
            plane += .42
        b.tone[:] = np.rint(plane).clip(1,5)
        if min(w,h)>=5:
            accents(b,1+w*h//103,CUTS if min(w,h)>=8 else CHIPS,mirror)
            # Folded chitin catches light on the lip, not along a whole contour.
            path = .05+.28*abs(x-.36)+.12*x
            top = (v<path+.76/h)&(x<.76)
            edge = (v>path-.54/h)&top&(x>.12)
            b.tone[top] = np.minimum(5,b.tone[top]+1)
            b.tone[edge&(x<.46)] = 5+(light>.39)
            b.tone[(v>.88-.22*x)&(x>.35)] = np.maximum(1,b.tone[(v>.88-.22*x)&(x>.35)]-1)
        shade = 1.85
    elif mat in ('glass','basalt'):
        cross,along = (x,v) if h>=w else (v,x)
        facet = cross+.23*along-.12*np.sin(3.6*along+rng.random())
        fold = 1.56*np.exp(-((facet-.34)*6)**2)-.92*cross-.43*along
        b.tone[:] = np.rint(2.93+light+fold).clip(1,5)
        if min(w,h)>=4:
            accents(b,1+w*h//125,CHIPS,mirror)
            b.tone[(facet>.24)&(facet<.4)&(along<.54)] = 5 if light>.08 else 4
            b.tone[(facet>.24)&(facet<.34)&(along<.26)&(light>.25)] = 6
            b.tone[(cross>.78)&(along>.42)] = 1
        shade = 1.55
    elif mat in ('bronze','edge'):
        field = .87*np.cos(3.8*x+2.4*v)-.36*v
        b.tone[:] = np.rint(3.15+light+field).clip(1,5)
        if min(w,h)>=4:
            accents(b,1+w*h//166,CHIPS,mirror)
            if tag=='hammerstone' and w>=16:
                # A worn striking field. Comet-shaped nicks taper into the bronze.
                for X,Y in [(.18,.39),(.36,.23),(.51,.61),(.29,.74),(.62,.34)]:
                    b.stamp(int(w*X),int(h*Y),('.....--','...---.', '.---++.','..++...'),ink.SOFT)
            line = x+.63*v
            b.tone[(line>.57)&(line<.71)&(v<.51)] = 5
            b.tone[(b.y==0)&(x<.68)] = 5
            b.tone[(b.y==0)&(x<.31)&(light>-.06)] = 6
            b.tone[(v>.84)&(x>.33)] = 1
        shade = 1.6
    elif mat=='hide':
        b.tone[:] = np.rint(3.13+light+.66*np.sin(u*3)-1.19*v).clip(1,5)
        if min(w,h)>3:
            b.tone[b.y==h-1] = 1
            b.tone[(b.y==0)&(u<.67)] = 4
            b.stamp(rng.randint(0,max(0,w-5)),1,('...--','.--++','++...'),ink.SOFT)
        shade = .72
    else:
        b.tone[:] = 0 if tag=='slit' else np.rint(1.75+light+u-v).clip(0,4)
        shade = 1
    b.tone[:] = np.rint(b.tone.astype(float)-shade*ao).clip(0,6)
    calm(b.tone)


def eye(b,far):
    # Long and short radial fibres, two corneal highlights and a dark limbus.
    u,v = (b.u-.5)*2,(b.v-.5)*2
    if far:
        u = -u
    r = np.hypot(u,v)
    angle = np.arctan2(v,u)
    teeth = [0,1,-1,0,2,1,0,-1,1,0,1,2,-1,0,1,-1,1,0,-1,0,2,1,0,-1,
             1,0,-1,2,1,0,1,-1,0,1,-1,1,0,-1,0,2,0,-1,1,2,0,-1,1,0]
    sector = np.floor((angle/math.tau+.5)*len(teeth)).astype(int)
    ray = np.take(teeth,sector,mode='wrap')
    lip = r+.023*np.cos(7*angle)+.015*np.sin(13*angle)
    gold = 8.17-5.27*lip+.69*ray+.49*v+.31*np.sin(22*angle+r*7)
    b.tone[:] = np.rint(gold).clip(2,7)
    b.tone[(lip>.76+.044*ray)] = 3
    b.tone[(lip>.86+.027*ray)] = 2
    b.tone[lip>.94] = 1
    b.tone[lip>1.015] = 0
    b.tone[(abs(u+.37)<.1)&(abs(v+.36)<.065)] = 8
    b.tone[(abs(u+.44)<.054)&(abs(v+.26)<.068)] = 8
    b.tone[(abs(u-.51)<.09)&(abs(v-.32)<.04)] = 7
    # The black slit is also backed with non-emitting pigment beneath the relief.
    b.tone[abs(u)<.096*np.clip(1.18-abs(v)*1.67,0,1)] = 0
    ink.cluster(b.tone,b.tone)


def fissure(b,index,far):
    # Each vein runs through two or three forks. Stroke ends join the next plate.
    x,y = (1-b.u if far else b.u),b.v
    paths = [
        [(0,.5),(.26,.27),(.53,.47),(.68,.36),(1,.5)],
        [(0,.5),(.22,.32),(.36,.6),(.74,.41),(1,.5)],
        [(0,.5),(.28,.37),(.42,.52),(.6,.28),(.83,.46),(1,.5)],
        [(0,.5),(.23,.36),(.48,.59),(.66,.32),(.8,.54),(1,.5)]]
    path = paths[index%4]
    def distance(points):
        d = np.ones(x.shape)
        for (a,c),(k,l) in zip(points,points[1:]):
            u,v = (k-a)*1.38,l-c
            px,py = (x-a)*1.38,y-c
            t = ((px*u+py*v)/(u*u+v*v)).clip(0,1)
            d = np.minimum(d,np.hypot(px-u*t,py-v*t))
        return d
    main = distance(path)
    root = path[2]
    split = distance([root,(root[0]-.08,.66),(.18,.81),(.12,.98)])
    fork = distance([path[-2],(.72,.24),(.58,.12),(.61,0)])
    minor = distance([(.31,.72),(.48,.8),(.62,.72),(.84,.92)])
    d = np.minimum.reduce([main,.011+split*1.58,.023+fork*1.6,.053+minor*1.55])
    codes = np.digitize(d,[.016,.046,.078,.113,.161,.213,.27])
    b.tone[:] = 7-codes
    b.tone[(y<.06)|(y>.93)] = np.minimum(1,b.tone[(y<.06)|(y>.93)])
    ink.cluster(b.tone,b.tone)


def material_tile(b,mat):
    # Model shallow fluting across the short axis, independently of paint.
    # Extrude a complete profile so even its quantized normal vectors form runs.
    w,h = b.w,b.h
    t = b.u if w<=h else b.v
    profile = (1-2*abs(t-.42))*6-2.4
    if mat in ('bronze','edge'):
        profile = np.where((t<.12)|(t>.90),-2,np.where(t<.23,3,1))
    if mat=='hide':
        profile = np.where(t<.25,2,np.where(t>.78,-3,0))
    if mat=='plasma':
        profile = -profile
    if mat in ('coal','iris') or min(w,h)<4:
        profile = profile*0
    b.height[:] = np.rint(128+profile)
    ink.cluster(b.height,b.height)
    t = b.finish(mat)
    for channel,limits,values in [('roughness',ink.RECIPES[mat].roughness,6-b.tone.astype(float)),
                                  ('metallic',ink.RECIPES[mat].metallic,b.tone.astype(float))]:
        lo,hi = limits
        t.maps[channel][:] = np.rint(lo+(hi-lo)*np.clip(values/6,0,1))
    if mat in ('iris','plasma'):
        t.maps['emissive'][b.tone<=1] = 0
    return t


def paint(rig):
    space = Contact(rig.bb)
    tiles, segments = {}, {}
    for i,e in enumerate(rig.bb['elements']):
        x,y,z = np.subtract(e['to'],e['from'])
        tag = e['name'][4:]
        for j,side in enumerate(fast.FACES):
            key = (i,side)
            m = rig.surfaces[e['uuid'],side]
            dims = (z,y) if j<2 else (x,z) if j<4 else (x,y)
            density = 8 if m in ink.EMISSIVES else 4
            w,h = [max(2,round(d*density)) for d in dims]
            b = ink.Brush(w,h,side,1301+i*7+j)
            if m=='iris':
                eye(b,side=='north')
            elif m=='plasma':
                segments[key] = len(segments)//2
                fissure(b,segments[key],side=='north')
            else:
                surface(b,m,tag,*space.sample(i,side,b))
            tiles[key] = material_tile(b,m)
    return tiles,segments


def layout(tiles):
    """Separate two-pixel extrusions by a blank pair. Live tiles use the NW square."""
    uv = {}
    for live in (True,False):
        size = LIVE if live else N
        line = np.zeros(size//2,int)
        if not live:
            line[:LIVE//2+1] = LIVE+2
        keys = [k for k,t in tiles.items() if (t.material in ink.EMISSIVES)==live]
        for k in sorted(keys,key=lambda i:tiles[i].size[::-1],reverse=True):
            w,h = tiles[k].size
            slots, rise = (w+1)//2+PAD+1,h+h%2+2*PAD+2
            base = np.lib.stride_tricks.sliding_window_view(line,slots).max(axis=1)
            ix = int(base.argmin())
            y = int(base[ix])
            if y+rise>size:
                raise ValueError(f'Atlas is full at {k}')
            line[ix:ix+slots] = y+rise
            x,y = ix*2+PAD,y+PAD
            uv[k] = [x,y,x+w,y+h]
    return uv


def extend(a):
    return np.pad(a,[(PAD,PAD+n%2) for n in a.shape[:2]]+[(0,0)]*(a.ndim-2),mode='edge')


def singletons(a):
    return int(ink.singles(ink._rgb_key(a) if a.ndim==3 else a).sum())


def atlases(rig):
    recipes()
    tiles,segments = paint(rig)
    rects = layout(tiles)
    fields = dict(albedo=(24,13,25,255),normal=(128,128,255),roughness=151,metallic=0,
                  height=128,emissive=(0,0,0))
    maps = {k:np.full((N,N)+np.shape(v),v,np.uint8) for k,v in fields.items()}
    mask, owners = np.zeros((N,N),np.uint8),np.zeros((N,N),np.uint16)
    frames = np.zeros((8,N,N,3),np.uint8)
    strict = 0
    for (i,face),tile in tiles.items():
        key = i,face
        x,y,r,d = rects[key]
        live = tile.material in ink.EMISSIVES
        rig.bb['elements'][i]['faces'][face] = dict(texture=4 if live else 0,uv=rects[key])
        region = np.s_[y-PAD:d+PAD+(d-y)%2,x-PAD:r+PAD+(r-x)%2]
        owners[region] += 1
        for ch,a in tile.maps.items():
            maps[ch][region] = extend(a)
            strict += singletons(a)
        if live:
            source = extend(tile.maps['emissive'])
            mask[region] = np.where(source.any(2),1 if tile.material=='iris' else 2,0)
            for k in range(8):
                t = k*math.tau/8
                if tile.material=='iris':
                    gain = 1+.047*math.sin(t)
                else:
                    phase = .76*segments[key]
                    gain = 1+.146*(math.sin(t-phase)+math.sin(phase))+.173*math.sin(t)
                    # The wavefront widens in the hotter frames. The cooler plum
                    # banks remain non-emissive even on the crest of the pulse.
                    gain *= (1+.19*max(math.sin(t),0)**4)
                frames[k][region] = np.rint(source.astype(float)*gain).clip(0,255)
    maps['mer'] = np.dstack([maps['metallic'],maps['emissive'].max(2),maps['roughness']])
    for ch,a in maps.items():
        ink.save_channel(TEX/(ch+'.png'),ch,a)
    ink.save_channel(TEX/'emissive_anim.png','emissive',frames.reshape(8*N,N,3))
    maps = {k:np.asarray(Image.open(TEX/(k+'.png'))) for k in maps}
    frames = np.asarray(Image.open(TEX/'emissive_anim.png')).reshape(8,N,N,3)
    report = ink.audit_deai_textures(tiles,uvs=rects,atlas=maps)
    assert np.array_equal(maps['emissive'],frames[0])
    assert np.array_equal(maps['mer'],np.dstack([maps['metallic'],frames[0].max(2),maps['roughness']]))
    errors = dict(padded_overlaps=int((owners>1).sum()),unpadded_orphans=strict,strip_checkers=0,
                  strip_orphans=0,emission_leaks=0,mer_checkers=0,mer_orphans=0)
    for frame in frames:
        errors['emission_leaks'] += int((frame.any(2)&(mask==0)).sum())
        errors['strip_checkers'] += ink.pixel_defects(frame,'emissive')[0]
        errors['strip_orphans'] += singletons(frame)
    for k,(x,y,r,d) in rects.items():
        a = maps['mer'][y:d,x:r]
        errors['mer_checkers'] += ink.pixel_defects(a,'mer')[0]
        errors['mer_orphans'] += singletons(a)
        if tiles[k].material in ink.EMISSIVES:
            for a in frames[:,y:d,x:r]:
                errors['strip_checkers'] += ink.pixel_defects(a,'emissive')[0]
                errors['strip_orphans'] += singletons(a)
    assert not any(errors.values()),errors
    hide = np.concatenate([t.maps['roughness'].ravel() for t in tiles.values() if t.material=='hide'])
    report.update(errors, padding_px=PAD,texels_per_BB=4,focal_texels_per_BB=8,
                  min_face_quiet_pct=min(m['min_face_quiet_pct'] for m in report['materials'].values()
                                         if 'min_face_quiet_pct' in m),
                  hide_mean_roughness=round(float(hide.mean()/255),6),
                  flipbook_frames=8,flipbook_fps=HZ,emission_surfaces={'iris':2,'plasma':len(segments)})
    return maps,frames,mask,report


def package(bb,maps,frames):
    bb['resolution'] = dict(width=N,height=N)
    bb['texture_groups'] = [dict(uuid=uid(k),name=title,is_material=k!='sources') for k,title in
              [('shell','Safi • Carapace'),('living','Safi • Living marrow'),('sources','Separate channels')]]
    textures = bb['textures']
    channels = dict(albedo='color',normal='normal',height='height',mer='mer')
    for k,ch in channels.items():
        textures.append(texture(k,(TEX/(k+'.png')).read_bytes(),len(textures),'shell',ch))
    # Animated color and MER share the pixel addresses of the external atlas.
    # The alpha code is only applied to luminous pixels of the native color strip.
    for k,ch in channels.items():
        strip = np.repeat(maps[k][None,:LIVE,:LIVE],8,axis=0)
        em = frames[:,:LIVE,:LIVE]
        if k=='albedo':
            lit = em.any(3)
            strip[lit,:3] = em[lit]
            strip[lit,3] = 32
        elif k=='mer':
            strip[...,1] = em.max(3)
        data = png(strip.reshape((8*LIVE,LIVE)+strip.shape[3:]))
        textures.append(texture('living_'+k,data,len(textures),'living',ch,k=='albedo'))
    for k in ('roughness','metallic','emissive','emissive_anim'):
        textures.append(texture(k,(TEX/(k+'.png')).read_bytes(),len(textures),'sources'))
    payload = json.dumps(bb,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
    FINAL.write_bytes(payload)
    ALIAS.write_bytes(payload)
    assert FINAL.read_bytes()==ALIAS.read_bytes()
    return fast.BBScene(FINAL)


def build():
    rig = Sculpt()
    rig.build()
    animate(rig)
    maps,frames,mask,report = atlases(rig)
    scene = package(rig.bb,maps,frames)
    print(len(scene.elements),'cubes,',len(scene.groups),'groups,',report['faces'],'UVs, grip',report['hide_mean_roughness'],flush=True)
    return scene,maps,frames,mask,report


def shot(scene,title,f,angles):
    r = fast.matrix_zyx(*angles)
    quads,_ = scene.collect_quads(title,f/FPS)
    return [(v@r.T,uv,t) for v,uv,t in quads]


def project(q,size,margin=1.1,focus=None,span=None):
    w,h = size
    m,offset = pbr.camera([0,0,1],q,w,h,margin)
    if focus is not None:
        scale = w/span
        m = np.diag([scale,-scale,1.])
        offset = [w*.5,h*.5,0]-focus@m
        pts = np.stack([v for v,uv,t in q])@m+offset
        keep = ((pts[:,:,:2].max(1)>0)&(pts[:,:,:2].min(1)<[w,h])).all(1)
        q = [a for a,in_frame in zip(q,keep) if in_frame]
    mask,hits = pbr.raster(q,(m,offset),w,h)
    return mask,hits,float(m[0,0])


def inspect_model(scene,mask,report):
    elements = scene.elements
    dims = np.array([np.subtract(e['to'],e['from']) for e in elements.values()])
    assert len(elements)==len(scene.bb['elements']) and 340<=len(elements)<=425 and dims.min()>=.28
    def walk(nodes):
        for node in nodes:
            if isinstance(node,str):
                yield node
            else:
                yield from walk(node['children'])
    order = list(walk(scene.bb['outliner']))
    assert len(order)==len(elements) and set(order)==set(elements)
    endpoints = {}
    info = {}
    for a in scene.bb['animations']:
        name = a['name']
        assert a['snapping']==FPS and a['length']==ENDS[name]/FPS
        count = 0
        for key,track in a['animators'].items():
            assert track['name']==scene.groups[key]['name']
            for k in track['keyframes']:
                t = k['time']*FPS
                assert abs(t-round(t))<1e-6 and 0<=t<=ENDS[name]
                count += 1
        info[name] = dict(frames=ENDS[name],keyframes=count,loop=a['loop'])
        endpoints[name] = [scene.collect_quads(name,t)[1] for t in (0,a['length'])]
    links = {COLD:(COLD,WAKE),WAKE:(IDLE,SLAM,SEAL),IDLE:(IDLE,SLAM,SEAL),
             SLAM:(SLAM,IDLE,SEAL),SEAL:(COLD,WAKE)}
    joins = {f'{a} -> {b}':float(abs(endpoints[a][1]-endpoints[b][0]).max())
             for a,dest in links.items() for b in dest}
    assert max(joins.values())==0.,joins

    # Prove full solid coverage in dormant pose, including all viewing directions.
    # A planar face whose four corners are inside one convex opaque solid is
    # entirely enclosed. The only idle motion is a shared rigid parent.
    corners = dict(zip(order,endpoints[COLD][0].reshape(-1,8,3)))
    beds = [u for u,e in elements.items() if e['name'][4:] in ('braincase','vault')]
    clearance = []
    for u,e in elements.items():
        for side,face in e['faces'].items():
            if face['texture']!=4:
                continue
            points = corners[u][list(fast.FACES[side])]
            depths = []
            for key in beds:
                bed = elements[key]
                radius = np.subtract(bed['to'],bed['from'])*.5
                p = (points-bed['origin'])@fast.matrix_zyx(*bed['rotation'])
                depths.append(float(np.min(radius-abs(p))))
            clearance.append(max(depths))
    assert len(clearance)==16 and min(clearance)>0,clearance
    for bone,ch in scene.clips[COLD].items():
        if bone!='grip':
            for keys in ch.values():
                assert all(k['data_points']==keys[0]['data_points'] for k in keys)
    checks = {}
    for title,f in [(COLD,0),(IDLE,0),(IDLE,51),(SLAM,28),(SEAL,48)]:
        views = {}
        for pitch,yaw in [(0,0),(0,180),(0,90),(0,-90),(90,0),(-90,0),
                          (27,42),(22,-43),(-32,37),(21,138),(-24,-140),(57,-45)]:
            q = shot(scene,title,f,(pitch,yaw,0))
            _,hit,_ = project(q,(300,450))
            x,y = hit[:,3:5].astype(int).T
            m = mask[y,x]
            views[f'{pitch}/{yaw}'] = [int((m==1).sum()),int((m==2).sum())]
        checks[f'{title}/{f}'] = views
    dormant = sum(sum(v) for v in checks[COLD+'/0'].values())
    blink = sum(v[0] for v in checks[IDLE+'/51'].values())
    assert dormant==blink==0 and sum(sum(v) for v in checks[SEAL+'/48'].values())==0
    assert all(min(checks[IDLE+'/0'][k])>0 for k in ['0/0','0/180'])
    live = scene.textures[4]['arr'].reshape(8,LIVE,LIVE,4)
    packed = scene.textures[7]['arr'].reshape(8,LIVE,LIVE,4)
    frames = scene.textures[11]['arr'].reshape(8,N,N,4)[:,:LIVE,:LIVE,:3]
    emitting = frames.any(axis=3)
    assert np.array_equal(packed[...,1],frames.max(3))
    assert np.array_equal(live[...,3]==32,emitting)
    assert np.array_equal(live[emitting,:3],frames[emitting])
    assert np.all(emitting==(mask[:LIVE,:LIVE]>0))
    report.update(native_strip_matches_external=True,
                  cubes=len(elements),meshes=0,min_dimension_bb=round(float(dims.min()),6),
                  copies_identical=FINAL.read_bytes()==ALIAS.read_bytes(),groups=len(scene.groups),fps=FPS,
                  clips=info,join_errors_bb=joins,max_join_error_bb=max(joins.values()),
                  dormant_visible_emission_pixels=dormant,blink_visible_iris_pixels=blink,
                  dormant_fully_enclosed_faces=len(clearance),
                  minimum_dormant_cover_bb=round(min(clearance),6),
                  visible_pixels_iris_and_crown=checks)
    (PRE/'deai_metrics.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print('Checked',len(joins),'joins. Dormant cover',min(clearance),'BB.',flush=True)


def cyclorama(size,hero):
    y,x = np.mgrid[0:320,0:320].astype(np.float32)/319
    if hero:
        wash = np.exp(-3.72*((x-.48)**2+.93*(y-.4)**2))
        light = np.exp(-((x+.38*y-.57)/.31)**2-4.4*(y-.41)**2)
        red = np.exp(-((x-.83)**2+(y-.47)**2)/.113)
        rgb = [6,6,14]+wash[...,None]*[45,46,61]+light[...,None]*[39,44,58]+red[...,None]*[29,9,10]
    else:
        wash = np.exp(-2.9*((x-.46)**2+.73*(y-.39)**2))
        rgb = [38,38,51]+wash[...,None]*[72,72,81]
    return Image.fromarray(np.rint(rgb).astype(np.uint8)).resize(size,Image.Resampling.BICUBIC)


def occlusion(hits,depth,px,yy,xx):
    """Local contact shadows with a short grazing-light return along broken edges."""
    h,w = depth.shape
    nx,ny,nz = hits[:,11:14].T
    shadow = np.zeros(len(nx),np.float32)
    edge = shadow.copy()
    for j in range(8):
        u,v = math.cos(j*math.pi/4),math.sin(j*math.pi/4)
        best = np.zeros_like(shadow)
        for radius in (.085,.27,.74):
            d = max(radius*px,1.5)
            dx,dy = round(u*d),round(v*d)
            dz = depth[(yy+dy).clip(0,h-1),(xx+dx).clip(0,w-1)]-hits[:,2]
            dist = dz**2+(dx**2+dy**2)/px**2
            facing = (nx*dx-ny*dy)/px+nz*dz
            best = np.maximum(best,(facing/np.sqrt(dist)-.05)/(1+.46*dist))
            if radius<.1:
                edge += max(0.,-.58*u-.73*v+.06)*(dz<-.34)
        shadow += best
    return np.maximum(.42,1-.103*shadow[:,None]),edge[:,None]


class Studio:
    def __init__(self,scene,maps,frames):
        self.scene,self.maps,self.frames = scene,maps,frames

    def photo(self,size,title=IDLE,f=0,angles=ZERO,focus=None,span=None,margin=1.09,
              hero=False,aa=1,channel=None,flip=None):
        width,height = [round(k*aa) for k in size]
        q = shot(self.scene,title,f,angles)
        target = None if focus is None else fast.matrix_zyx(*angles)@(HEAD+focus)
        mask,hits,px = project(q,(width,height),margin,target,span)
        bg = cyclorama((width,height),hero)
        maps = dict(self.maps,emissive=self.frames[f*HZ//FPS%8 if flip is None else flip])
        u,v = hits[:,3:5].astype(int).T
        if channel:
            a = np.array(bg)
            value = maps[channel][v,u]
            if channel=='emissive':
                a[:] = [13,10,21]
            if channel=='height':
                value = ((value.astype(float)-128)*15+128).clip(0,255).astype(np.uint8)
            a[mask] = value[:,None] if value.ndim==1 else value[:,:3]
            return Image.fromarray(a).resize(size,Image.Resampling.LANCZOS)
        yy,xx = np.nonzero(mask)
        depth = np.full(mask.shape,-1000.,np.float32)
        depth[mask] = hits[:,2]
        local = np.zeros((height,width,3),np.uint8)
        glow = np.zeros_like(local)
        for start in range(0,len(hits),290000):
            p = slice(start,start+290000)
            a = hits[p]
            y,x = yy[p],xx[p]
            light,em = pbr.shade(q,a,np.array([0.,0.,1.]),maps,np.array([800.,600.,700.]))
            ambient,ridge = occlusion(a,depth,px,y,x)
            base = maps['albedo'][v[p],u[p],:3].astype(np.float32)/255
            polish = 1-maps['roughness'][v[p],u[p],None]/255.
            # Broad studio reflections in the curved flutes of the obsidian.
            nx,ny,nz = a[:,11:14].T
            reflected = np.maximum(0,light-em*1.55)
            reflected /= 1+.40*reflected/(.052+base**2)
            reflected = (reflected*[1.21,1.12,1.10]+.24*base**2)*ambient
            warm = np.maximum(0,.81*nx-.48*ny+.14*nz)**4
            blue = np.maximum(0,-.75*nx+.63*ny+.09*nz)**4
            reflected += warm[:,None]*polish*(.028+base**2*.65)*[1.43,.63,.41]*ambient
            reflected += blue[:,None]*polish**2*[.103,.128,.173]*ambient
            reflected += ridge*ambient*polish*[.018,.024,.034]
            lit = em.max(1)>0
            reflected[lit] = 1.06*em[lit]+.047*reflected[lit]
            top = np.maximum(0,reflected-.64)
            color = np.minimum(.64,reflected)+.36*top/(.36+top)
            rgb = np.where(color<=.0031308,color*12.92,1.055*color**(1/2.4)-.055)
            local[y,x] = np.rint(rgb*255).clip(0,255)
            glow[y,x] = np.rint(em*255).astype(np.uint8)
        alpha = Image.fromarray(mask.astype(np.uint8)*255)
        soft = alpha.filter(ImageFilter.GaussianBlur(px*.95)).point(lambda v:v*.39)
        shift = round(.63*px)
        bg.paste((7,5,15),(shift,shift,width+shift,height+shift),soft)
        bg.paste(Image.fromarray(local),mask=alpha)
        if glow.any():
            lit = np.array(bg,dtype=np.float32)
            for radius,power in [(.32,.24),(.87,.25),(2.18,.16)]:
                halo = Image.fromarray(glow).filter(ImageFilter.GaussianBlur(radius*px))
                lit += np.asarray(halo,dtype=np.float32)*power*(1-lit/255.)
            slit = (maps['albedo'][v,u,:3]==ink.RECIPES['coal'].palette[0]).all(1)
            lit[yy[slit],xx[slit]] = local[yy[slit],xx[slit]]*.50
            bg = Image.fromarray(np.rint(lit).clip(0,255).astype(np.uint8))
        return bg.resize(size,Image.Resampling.LANCZOS)


def font(size,face='sans'):
    mac = Path('/System/Library/Fonts/Supplemental')
    linux = Path('/usr/share/fonts/truetype/dejavu')
    names = {'serif':('Georgia.ttf','DejaVuSerif.ttf'),
             'sans':('Arial.ttf','DejaVuSans.ttf'),
             'bold':('Arial Bold.ttf','DejaVuSans-Bold.ttf')}
    a,b = names[face]
    for path in (mac/a,linux/b,Path(a)):
        if path.exists():
            return ImageFont.truetype(str(path),size)
    return ImageFont.load_default(size=size)


class Sheet:
    """Shared print margins, caption bands and typography for the three studies."""
    def __init__(self,w,h,title,subtitle):
        self.img = Image.new('RGB',(w,h),'#12121c')
        self.draw = ImageDraw.Draw(self.img)
        self.draw.text((35,52),title,font=font(49,'serif'),fill='#f5e4d1',anchor='lm')
        self.draw.text((w-35,54),subtitle,font=font(20,'bold'),fill='#d8a56e',anchor='rm')
        self.draw.line((12,101,w-13,101),fill='#7f574b',width=2)

    def mount(self,x,y,img,label,note=''):
        w,h = img.size
        self.draw.rectangle((x,y,x+w-1,y+45),fill='#25232f')
        self.draw.rectangle((x,y+9,x+4,y+35),fill='#d5a066')
        self.draw.text((x+17,y+23),label,font=font(20,'bold'),fill='#f1dfcf',anchor='lm')
        if note:
            self.draw.text((x+w-16,y+23),note,font=font(18),fill='#cfc3bd',anchor='rm')
        self.img.paste(img,(x,y+46))

    def save(self,name):
        self.img.save(PRE/(name+'.png'))
        print('Saved',name,flush=True)


def portrait(st):
    im = st.photo((1600,2080),IDLE,33,(11,24,-25),margin=1.086,hero=True,aa=1.5)
    im.save(PRE/'pbr_hero.png')
    print('Saved portrait',flush=True)


def showcase(st):
    plate = Sheet(1992,2518,'Safi’s Shattercrusher','06B    /    HAMMER        •        AWAKENED ARMAMENT')
    for i,(label,note,angles,title) in enumerate([
        ('Dormant','Front',(0,0,0),COLD),('Awakened','Rear',(0,180,0),IDLE),
        ('Crown','Rear three-quarter',(18,141,15),IDLE),
        ('Strike','Profile',(0,90,0),IDLE)]):
        im = st.photo((483,886),title,0,angles,margin=1.085,aa=1.5)
        plate.mount(12+495*i,114,im,label,note)
    for i,(label,note,angles,target,span,f) in enumerate([
        ('Living eye','Amber iris and hooked brow',(4,-8,0),(0,0,7),25,0),
        ('Crown fissure','Raised carapace',(17,6,-7),(0,6.8,5.3),26,31),
        ('Crushing face','Bronze and black glass',(12,66,16),(-10,-.15,0),35,0),
        ('Socket','Lower talons and spine',(-3,-22,-11),(.84,-11.5,3),30.3,0),
        ('Haft','Charred hide and vertebrae',(3,-16,-77),(.95,-22.7,0),27.8,0),
        ('Counterweight','Obsidian claws',(7,21,65),(-.5,-35.73,0),19.5,0)]):
        im = st.photo((978,428),IDLE,f,angles,target,span,aa=1.4)
        plate.mount(12+990*(i%2),1058+486*(i//2),im,label,note)
    plate.save('showcase_sheet')


def motion_sheet(st):
    plate = Sheet(2736,612,'Awakening','06B    /    SHATTERCRUSHER        •        24 FPS')
    poses = [(COLD,0,'Dormant'),(WAKE,23,'Awaken'),(IDLE,31,'Eye open'),
             (IDLE,51,'Blink'),(SLAM,26,'Big Bang'),(SEAL,48,'Sealed')]
    for i,(title,f,name) in enumerate(poses):
        # Keep the optical axis and magnification fixed, follow only head translation.
        angle = (7,13,0)
        # Track the pair of iris faces through the impact and the recoil.
        q0,_ = st.scene.collect_quads(title,f/FPS)
        eyes = [v.mean(0) for v,uv,t in q0 if t==4 and abs(np.linalg.norm(v[3]-v[0])-9.56)<.01]
        focus = np.mean(eyes,axis=0)-HEAD+[.55,0,0]
        im = st.photo((442,440),title,f,angle,focus,35.5,aa=2)
        plate.mount(12+i*454,114,im,name,f'F {f:02d}')
    plate.save('morph_strip')


def channels(st):
    plate = Sheet(2136,1850,'Material study','06B    /    SIX CHANNELS        •        1024 × 1024')
    for i,(channel,label,note) in enumerate([
        ('albedo','Albedo','sRGB'),('normal','Tangent normal','+Y'),
        ('height','Height','Display contrast ×15'),('roughness','Roughness','Linear'),
        ('metallic','Metallic','Linear'),('emissive','Emission','sRGB    /    Frame 01')]):
        im = st.photo((696,554),IDLE,0,(10,27,-13),(.22,1.2,1),37.0,aa=1.5,channel=channel)
        plate.mount(12+708*(i%3),114+612*(i//3),im,label,note)
    plate.draw.text((22,1366),'Crown pulse',font=font(28,'serif'),fill='#f6e4d1',anchor='lm')
    plate.draw.text((2114,1366),'8 FRAMES     /     10 FPS',font=font(18,'bold'),fill='#d8a56e',anchor='rm')
    for i in range(8):
        # Fixed geometry isolates the pulse. Each sample uses its own flipbook frame.
        im = st.photo((519,164),IDLE,0,(7,0,0),(0,7.67,7),13.8,aa=1.5,
                      channel='emissive',flip=i)
        plate.mount(12+531*(i%4),1398+222*(i//4),im,f'{i+1:02d}',f'{i/10:.1f} s')
    plate.save('pbr_channels_sheet')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--clay',action='store_true',help='Only build the W1 silhouette study')
    args = ap.parse_args()
    for d in (PRE,TEX,MODEL):
        d.mkdir(exist_ok=True)
    if args.clay:
        rig = Sculpt()
        rig.build()
        clay(rig)
        return
    scene,maps,frames,mask,report = build()
    inspect_model(scene,mask,report)
    studio = Studio(scene,maps,frames)
    portrait(studio)
    motion_sheet(studio)
    showcase(studio)
    channels(studio)


if __name__=='__main__':
    main()
