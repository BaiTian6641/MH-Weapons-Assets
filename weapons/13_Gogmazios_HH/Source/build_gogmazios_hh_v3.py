#!/usr/bin/env python3
"""Onyx Choros W2. Run /usr/bin/python3 -B Source/build_gogmazios_hh_v3.py.
The approved W1 file is the only source of geometry. No mesh conversion.
"""
import base64
from collections import defaultdict
from copy import deepcopy
import json
from math import sin, cos, pi, tau, exp, floor
from pathlib import Path
import sys
import uuid

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageFilter
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'_inputs'))
sys.dont_write_bytecode = True
import deai_mc_tex as tex
import preview_bbmodel_fast as fast
import preview_pbr as pbr

W1 = ROOT/'Model/Gogmazios_HH_W1.bbmodel'
OUT = ROOT/'Model/Gogmazios_HH.bbmodel'
T = ROOT/'Textures'
P = ROOT/'Preview'
N,F = 1024,192
FPS = 24
CARRY,DRAW,IDLE,SPLIT,ENCORE = ('sheathed_folded','unsheathe_unfold','drawn_idle',
                                'perform_clamshell_split','encore_resonance_loop')
IRON,INDIGO,GOLD,LEATHER,COAL,ROCK = ('oiled_iron','abyss_indigo','tarnished_gold',
                                      'charred_leather','furnace_ember','volcanic_obsidian')
CHAINS = {'link rail','link return','turned shackle','bridle pin','eye','eye pin'}
BOSSES = {'square rivet','pivot boss','anchor lug','rim dog','hood pin','arbor'}
TALON = {'blade root','hook','draw','sickle','talon point','tip','recurved blade',
         'blade edge','beak','heel ridge'}
CAST = {'cast cheek','strap bridge','folding link','knuckle','pin barrel','axle barrel'}
HINGES = {'hinge pin','knuckle','folding link'}
VAULT = {'obsidian return','firebrick sill','sounding board','ash pit','keystone','hearth'}
STRAPS = {'felloe','inner hoop','black iron girdle','foot hoop','collar','collar bevel'}
SCALES = {'fluted stave','sloped shoulder','occiput','forehead','nasal ridge','hooked muzzle',
          'cheek fin','jaw barb','horn blade','brow plate','hollow stock','chin','counterweight'}
uid = lambda name:str(uuid.uuid5(uuid.NAMESPACE_URL,'onyx.choros/w2/'+name))


def store(path, data):
    # Existing V2 assets may also be linked into the archive.
    tmp = path.with_suffix('.partial')
    tmp.write_bytes(data)
    tmp.replace(path)


def save(path,image,channel=None):
    tmp = path.with_name('.'+path.name)
    if channel:
        tex.save_channel(tmp,channel,image)
    else:
        image.save(tmp)
    tmp.replace(path)


def material(e,face):
    n=e['name']
    # Only the two *inward* cheeks of the closed seam carry a sliver of
    # clinker. The external faces of the lock and every steel tile stay cold.
    if n=='lock stile' and e['origin'][2]>0 and face==('west' if e['origin'][0]>0 else 'east'):
        return COAL
    if n in ('ember eye','live heart','ember bed'):
        return COAL
    if n in ('lower hand','upper hand'):
        return LEATHER
    if n in VAULT or n in ('canted orbit','nostril'):
        return ROCK
    if n in ('central strike','chamfer','sound bow','keeper','canine point'):
        return GOLD
    if n=='brow plate' and face=='south' or n=='lock stile' and face in ('west','east'):
        return GOLD
    if n in SCALES:
        return INDIGO
    return IRON


def streak(b,points,pigment,depth,width=1):
    # Pixel coordinates of a chisel pass. Cross-section is constant on a run.
    for (x0,y0),(x1,y1) in zip(points,points[1:]):
        count = int(max(abs(x1-x0),abs(y1-y0)))+1
        xs,ys = [np.rint(np.linspace(l,r,count)).astype(int)
                 for l,r in ((x0,x1),(y0,y1))]
        for dx in range(width):
            x=xs+dx
            valid=(x>=0)&(x<b.w)&(ys>=0)&(ys<b.h)
            loc=ys[valid],x[valid]
            b.tone[loc]=pigment
            b.height[loc]=depth


def oil(b,n,side):
    x,y,u,v,w,h,r=b.x,b.y,b.u,b.v,b.w,b.h,b.rng
    lit=side in ('south','up','west')
    # Soot on the leeward plane. A long facet holds a broad reflected value.
    body=1.9+(.27 if lit else -.18)+r.uniform(-.29,.22)
    swell=.53-.83*v-.42*u+.42*np.cos(4.6*u+1.61*v+r.uniform(-1,1))
    b.volume(body+swell,1.9*swell)
    if n in CHAINS:
        long=y if h>w else x
        length=max(w,h)
        rub=(long<max(1,round(length*.24))) | (long>=length-max(1,round(length*.2)))
        b.dab(rub,4 if lit else 3,130)
        if lit and length>=5:
            b.dab((long<2)&((x if h>w else y)==0),5,133)
        if n in ('turned shackle','bridle pin') and h>4:
            b.dab((v>.42)&(v<.74),1,124)
        return
    if n in BOSSES and side in ('south','north','up','east') and min(w,h)>=4:
        # Upset head, broad crown, broken angled glint and brown oxide at its foot.
        b.dab((x+y<w*.58)|(x+y>w+h-3),1,125)
        b.dab((u+.47*v<.98)&(v<.67)&(x+y>1),3,131)
        b.dab((y==h-1)&(x>1),7,126)
        if side=='south':
            catchlight=r.choice([('..aa.', '.bbb.', 'bb...','c....','c....'),
                                 ('..aaa','bbb..','cc...'),('..aa.','.aa..','bb...','bb...'),
                                 ('...aa','.aaa.','cc...','cc...')])
            b.stamp(r.choice((0,1)),0,catchlight,
                    {'a':(4,132),'b':(5,134),'c':(3,130)})
            if r.random()<.52:
                b.dab((x==w-1)&(y>=h-3),1,125)
        return
    if n in CAST or n=='hinge pin':
        if n=='hinge pin':
            b.dab(v<.46,4,130)
            if side in ('east','west'):
                b.dab(y==0,5,133)
                b.dab((v>.26)&(v<.74),2,123)
                b.dab((x==0)&(y>1),4,131)
            return
        b.dab((v>.64)&(x+y//2>w*.49),0,124)
        if min(w,h)>=5:
            b.dab((y==1)&(x<w-2),3,130)
            b.dab((y==h-2)&(x>1),7,126)
            if n=='folding link':
                b.dab((x>=w-3)&(v>.21)&(v<.85),1,123)
                b.dab((x==w-3)&(v>.21)&(v<.85),3,131)
                b.dab((v>.39)&(v<.60),0,123)
            cap={'s':(0,124),'c':(3,131),'p':(5,134),'d':(7,129)}
            b.stamp(0,0,('.ss.','spps','sccd','.dd.'),cap)
            if w>=8 or h>=10:
                b.stamp(w-4,h-4,('.ss.','spps','sccd','.dd.'),cap)
        return
    if n in TALON:
        # Continue the land of the edge across the draw and recurved tip.
        if side in ('south','north') and w>=3:
            face=x if side=='south' else w-1-x
            b.dab(face<max(2,w*.33),1,125)
            b.dab((face==1)&(v<.69),3,130)
            b.dab(face==0,4,132)
            b.dab((face==0)&(v>.28)&(v<.54),5,134)
            if w>=7:
                streak(b,[(w-2,0),(w-2,h//3),(w-4,h//2),(w-4,h-4)],3,131,2)
                b.dab((u>.78)&(v>.71),0,124)
        return
    if n in STRAPS:
        if h>=4 and side not in ('up','down'):
            b.dab((v>.7)&(u>.20),1,125)
            b.dab((y==h-1)&(u>.55),7,126)
            b.dab((y==0)&(u<r.uniform(.49,.97)),4 if lit else 3,132)
            if lit and w>8:
                a=r.randrange(1,w//2)
                b.dab((x>=a)&(x<a+r.randrange(2,5))&(y==0),5,133)
            if n=='black iron girdle' and side=='south':
                b.dab((u>.22)&(u<.78)&(v>.14)&(v<.9),0,123)
        return
    if min(w,h)>=4:
        b.dab((u+.37*v>1.09)&(v>.25),1,125)
        if w*h>60:
            b.stamp(r.randrange(max(1,w-5)),r.randrange(max(1,h-4)),
                    r.choice([('...--','.--..','--...'),('++...','..+++'),('...++','+++..')]),tex.SOFT)
        if lit:
            b.dab((y==0)&(x<max(2,w*r.uniform(.33,.89))),4,132)
            if h>9:
                b.dab((x==0)&(v>.16)&(v<.52),3,130)
    if n in ('pointed arch','grille upright','mullion','grille tooth','tracery'):
        b.dab(u<.45,1,126)
        b.dab((u>.54)&(v>.22)&(v<.72),7,129)
    if n in ('thorn','chisel','rune crown','nostril','canted orbit'):
        b.dab(u>=0,0,124)
    if n=='fang' and side=='south':
        b.dab((x==0)&(v<.73),4,132)


def lacquer(b,n,side):
    x,y,u,v,w,h,r=b.x,b.y,b.u,b.v,b.w,b.h,b.rng
    offset=r.uniform(-.13,.14)
    rib=u+offset+.073*np.sin(v*8)
    fold=.91-3.47*abs(rib-.41)-.57*v
    b.volume(2.1+fold,3.1*fold)
    if n=='fluted stave' and h>40:
        # Staves run under four hoops. Long split-scale strokes have an
        # unbroken root followed by a torn tip with oil pooled in its hollow.
        b.dab((rib>.69)&(rib<.89),1,124)
        b.dab((rib>.80)&(v>.24)&(v<.69),0,122)
        paths=[[(0,0),(0,5),(2,9),(2,14),(1,17)],
               [(1,0),(1,4),(0,7),(0,9),(3,13),(3,16)],
               [(2,0),(2,7),(0,10),(0,16)],
               [(1,0),(1,3),(3,6),(3,12),(2,16)]]
        for j,start in enumerate((3,24,46,65)):
            dx=r.randint(0,max(0,w-6))
            path=[(dx+a,start+b) for a,b in r.choice(paths)]
            streak(b,[(a+2,c) for a,c in path],1,124,2)
            streak(b,path,3,130,2)
            if side=='south':
                crest=r.choice([('...aa','..aa.','aa...','a....'),
                                ('...aa','.aa..','aa...'), ('aa...','.aaa.','...aa')])
                b.stamp(dx,start+r.choice([3,6,8]),crest,{'a':(4,132)})
                if j in (1,3):
                    b.stamp(dx+1,start+8,('...tt','..tt.','tt...','t....'),{'t':(7,123)})
        for line in (0,20,41,62,79):
            b.dab((y>=line)&(y<line+3),1,124)
    elif min(w,h)>=4:
        b.dab((v>.38)&(u+.54*v>.93),1,125)
        if n in ('forehead','nasal ridge','horn blade','cheek fin','brow plate','hooked muzzle'):
            streak(b,[(1,0),(1,h//3),(w//2,h//2),(w//2,h-1)],1,123)
            streak(b,[(2,0),(2,h//3),(w//2+1,h//2)],4,132,2)
        if w*h>=120:
            b.stamp(w//2-2,h//2,('....++','.+++..','++....','..---.','--....'),tex.SOFT)


def gild(b,n,side,hand):
    x,y,u,v,w,h,r=b.x,b.y,b.u,b.v,b.w,b.h,b.rng
    if n=='brow plate':
        b.dab(x>=0,0,126)
        b.dab((y==0)&(x<12),1,129)
        b.stamp(1,0,('...........oo.','....tt...ooo..','..oooggggo....','ooo....gg.....'),
                {'o':(2,124),'t':(1,123),'g':(4,131)})
        if hand<0:
            b.tone=b.tone[:,::-1].copy()
            b.height=b.height[:,::-1].copy()
        return
    if n=='lock stile':
        b.dab(x>=0,0,126)
        for j in (6,32,48,71):
            b.stamp(0,j,('..tt','..tt','.tt.','gg..','g...','t...','t...'),
                    {'t':(1,123),'g':(3,129)})
        return
    b.volume(3.25+.75*(1-u-v),2.-3*v)
    if n=='sound bow':
        if h<=3:
            b.dab(y==h-1,2,125)
            b.dab((y==0)&(x>=2)&(x<=6),4,131)
            b.dab((x>=7)&(x<=8),1,123)
        else:
            b.dab((v>.21)&(v<.78)&(u>.21)&(u<.78),0,121)
            streak(b,[(0,1),(3,1),(5,3),(8,3)],2,124)
        return
    if min(w,h)>=4:
        b.dab((v>.76)&(u>.33),2,125)
        b.dab((y==0)&(u<.7),5 if side=='south' else 4,133)
    if n=='central strike' and side=='south':
        # Short incised channels abut the existing raised fork. Leave the
        # centre to the modeled glyph, with the opposing wedges cut deeper.
        b.dab((u<.18)|(u>.82),2,126)
        b.dab((u>.27)&(u<.73)&(v>.27)&(v<.81),4,131)
        if w>h:
            notch={'a':(1,121),'b':(5,133),'c':(3,128)}
            b.stamp(0,1,('.baa.', '.ba..','..baa','...ba','...cc'),notch)
            b.stamp(w-5,1,('.aab.','..ab.','aab..','ab...','cc...'),notch)
        else:
            b.dab((x==1)&(v>.6)&(v<.88),5,132)
            b.dab((x==w-2)&(v>.51)&(v<.8),1,123)


def leather(b):
    x,y,u,v,w,h=b.x,b.y,b.u,b.v,b.w,b.h
    b.volume(2.17+.53*np.cos(3.4*u)-.27*v,1.-2*v)
    if h>=14:
        for start,turn in [(2,2),(8,3),(15,1)]:
            crease=[(0,start),(2,start),(w-3,start+turn),(w-1,start+turn)]
            streak(b,crease,0,123)
            streak(b,[(i,j+1) for i,j in crease[:-1]],3,131)
        b.dab((x==w-2)&(v>.18)&(v<.76),1,126)
        for y0 in (4,11):
            b.dab((x>=w-3)&(x<=w-2)&(y==y0),4,132)
    b.dab((x<=1)&(y<=1),2,129)


def melt(b,n,side,f):
    # A cutaway of the same bed of coals, drawn in BB coordinates on both
    # overlapping front faces. The topmost burnt crust is cold at every phase.
    x,y,u,v,w,h=b.x,b.y,b.u,b.v,b.w,b.h
    if n=='ember eye':
        b.tone[:]=1
        if side=='south':
            b.tone[:,1:5]=2
        return
    if n=='lock stile':
        b.tone[:]=0
        for a,bottom in [(33,36),(38,40),(51,60),(64,69)]:
            b.dab((y>=a)&(y<bottom),1,124)
        b.dab((y>=53)&(y<57),2,126)
        return
    if side!='south':
        b.tone[:]=0
        b.dab((u>.3)&(u<.65)&(v>.3)&(v<.6),1,126)
        return
    if n=='live heart':
        X=(u+v-1)*3.218
        Y=18.14+(u-v)*3.218
    else:
        X=(u-.5)*5.9
        Y=15.36+(.5-v)*5.82
    # Asymmetric alternating updrafts, darker seams between the three lobes.
    left,core,right = [(0,.11,.37),(.27,.24,.1),(.63,.54,.26),
                       (1,.85,.51),(.78,1,.83),(.35,.89,1),
                       (.20,.62,.81),(.06,.3,.55)][f]
    def lobe(cx,cy,rx,ry,tilt):
        y=(Y-cy)/ry
        x=(X-cx-tilt*y-.18*np.sin(2.5*y))/rx
        return np.clip(1.-abs(x)**1.46-abs(y)**1.35,0,1)
    plume=lobe(-.38+.55*right,15.65+core,1.58,2.5+core*.83,.42-.94*left)
    pocket=lobe(-1.82,14.64+left,1.18,2.41+left*.8,.65)
    tongue=lobe(1.53,15.2+right,1.12,2.98+right*.84,-.69)
    heat=np.maximum.reduce([plume*(.58+core*.65),pocket*(.33+left*.72),tongue*(.36+.65*right)])
    contour=.11*np.cos(3.2*X+Y*.83)+.09*np.sin(2.3*Y-1.65*X+core)
    b.tone[:]=np.clip(np.floor(.83+5.5*heat*(.45+.55*min(1.,core*1.8))+contour),0,6)
    b.dab((Y>19.35)|(Y<12.9),0,124)
    b.dab((Y>19.32)&(Y<20.45)&(X>-.5)&(X<.8),1,126)
    b.height[:]=np.clip(124+b.tone.astype(int)*2,124,134)


def paint(e,side,w,h,seed,frame=4):
    n=e['name']
    m=material(e,side)
    b=tex.Brush(w,h,side,seed)
    if m==IRON:
        oil(b,n,side)
    elif m==INDIGO:
        lacquer(b,n,side)
    elif m==LEATHER:
        leather(b)
    elif m==GOLD:
        gild(b,n,side,np.sign(e['origin'][0]))
    elif m==COAL:
        melt(b,n,side,frame)
    else:
        b.volume(1.7+.56*np.sin(3.7*b.u+1.6*b.v)-.7*b.v,2-3*b.v)
        b.dab((b.v>.46)&(b.u+b.v>1.19),0,125)
    # Keep the broadest connected plane on very small bevels. Their edges
    # are often clipped portions of a painted stroke on the adjoining side.
    tex.cluster(b.tone,b.height)
    if m!=COAL:
        a=tex.RECIPES[m].steps[b.tone]
        main=np.bincount(a.ravel()).argmax()
        if np.mean(abs(a-main)<=1)<.5:
            b.tone[:]=np.clip(a,max(0,main-1),min(6,main+1))
    tile=tex.channels(m,b.tone,b.height)
    if m==COAL:
        # Dim eyes breathe through all five clips. Preserve cool pockets
        # between the coals, including the dark return faces of the firebox.
        em=tile.maps['emissive']
        if n in ('ember eye','lock stile'):
            if n=='lock stile':
                em[em[:,:,0]<70]=0
            level=[.95,1.,1.11,1.29,1.42,1.27,1.11,1.02][frame]
            if n=='lock stile':
                level*=.71
            em[:]=np.rint(em*[level,level*.68,level*.71]).astype('B')
        else:
            em[em[:,:,0]<70]=[25,6,5]
            em[(em[:,:,0]>70)&(em[:,:,0]<100)]=[78,15,9]
    return tile


def pad(a):
    return np.pad(a,[(2,2),(2,2)]+[(0,0)]*(a.ndim-2),'edge')


def textures(model):
    faces=[]
    for i,e in enumerate(model['elements']):
        x,y,z=np.maximum(1,np.floor(np.subtract(e['to'],e['from'])*4+.5)).astype(int).tolist()
        for side,(w,h) in zip(fast.FACES,[(z,y),(z,y),(x,z),(x,z),(x,y),(x,y)]):
            faces.append((material(e,side)!=COAL,-h,-w,i,side))
    maps={k:np.zeros((N,N)+{'albedo':(4,),'emissive':(3,),'normal':(3,)}.get(k,()),'B')
          for k in tex.CHANNELS}
    maps['normal'][:]=[128,128,255]
    maps['height'][:]=128
    maps['albedo'][:]=[12,12,16,255]
    strip=np.zeros((8,F,F,4),'B')
    off=np.ones((N,N),bool)
    tiles,uvs={},{}
    x=y=3
    row=0
    for ix,(opaque,nh,nw,i,side) in enumerate(sorted(faces)):
        w,h,e=-nw,-nh,model['elements'][i]
        limit=N if opaque else F
        if x+w+3>limit:
            x,y,row=3,y+row+6,0
        assert y+h+3<=limit
        key=(i,side)
        tile=tiles[key]=paint(e,side,w,h,ix)
        rect=uvs[key]=[x,y,x+w,y+h]
        e['faces'][side]=dict(uv=rect,texture=int(not opaque))
        area=np.s_[y-2:y+h+2,x-2:x+w+2]
        for name,v in tile.maps.items():
            maps[name][area]=pad(v)
        if not opaque:
            off[area]=False
            for f in range(8):
                em=paint(e,side,w,h,ix,f).maps['emissive']
                assert tex.pixel_defects(em,'emissive')==(0,0), (key,f)
                strip[f][area][:,:,:3]=pad(em)
                strip[f][area][:,:,3]=32
        x,row=x+w+6,max(row,h)
    maps['mer']=np.dstack([maps['metallic'],maps['emissive'].max(2),maps['roughness']])
    for k,a in maps.items():
        save(T/(k+'.png'),a,k)
    save(T/'emissive_anim.png',strip.reshape(F*8,F,4),'emissive')
    # Reopen the delivered maps. Audit the actual rectangles without their pads.
    data={name:np.array(Image.open(T/(name+'.png'))) for name in maps}
    strip=np.array(Image.open(T/'emissive_anim.png')).reshape(8,F,F,4)
    stats=tex.audit_deai_textures(tiles,uvs=uvs,atlas=data)
    assert np.array_equal(data['mer'],np.dstack([data['metallic'],
        data['emissive'].max(2),data['roughness']]))
    assert np.array_equal(strip[4,:,:,:3],data['emissive'][:F,:F])
    leaks=int(np.count_nonzero(data['mer'][:,:,1][off])+np.count_nonzero(data['emissive'][off]))
    leaks+=int(np.count_nonzero(strip[:,off[:F,:F],:3]))
    assert leaks==0
    assert all(tex.pixel_defects(im[:,:,:3],'emissive')==(0,0) for im in strip)
    stats.update(emission_leaks=leaks,pixels_per_BB=4,padding_px=2,animated_frames=8,
                 texture_fps=10,distinct_frames=len({im.tobytes() for im in strip}),
                 frame_size=[F,F],frame_peak_red=[int(im[:,:,0].max()) for im in strip])
    assert stats['distinct_frames']==8
    model['resolution']=dict(width=N,height=N)
    model['textures']=[]
    model['texture_groups']=[dict(name='Black foundry',uuid=uid('iron'),is_material=True)]
    for i,k in enumerate(['albedo','emissive_anim','normal','height','mer',
                          'roughness','metallic','emissive']):
        name=k+'.png'
        size=F if i==1 else N
        src=base64.b64encode((T/name).read_bytes()).decode()
        t=dict(name=name,uuid=uid(k),id=str(i),width=size,height=8*size if i==1 else size,
               uv_width=size,uv_height=size,visible=True,internal=True,path='',
               file_format='png',source='data:image/png;base64,'+src)
        if i==1:
            t.update(render_mode='emissive',fps=10,frame_time=2,frame_order_type='loop')
        elif i<5:
            t.update(group=uid('iron'),pbr_channel='color' if i==0 else k)
        model['textures'].append(t)
    print('Atlas audit',stats,flush=True)
    return stats


def fit(t,a,b):
    z=min(1.,max(0.,(t-a)/(b-a)))
    return z*z*(3-2*z)


def beats(t,keys):
    for (start,x),(end,y) in zip(keys,keys[1:]):
        if t<=end:
            return x+(y-x)*fit(t,start,end)
    return keys[-1][1]


def recoil(f,at,scale,period,decay):
    t=max(0,f-at)
    return scale*sin(t*tau/period)*exp(-t/decay)


def chorus(f):
    # One four-second phrase. The grip carries the large motion, while the
    # small quick vertical stroke is the recoil of the resonator.
    t=tau*(f%96)/96
    roll=.86*sin(t)+.47*sin(3*t)
    pos=[.23*sin(t),.11*sin(4*t)+.046*sin(12*t),.13*sin(2*t)]
    rot=[.49*sin(4*t),2.24*sin(t),roll]
    bells=[(10+1.9*i)*sin(4*t-.29*i)+2.1*sin(2*t+.37*i) for i in range(5)]
    return pos,rot,28-.65*sin(4*t)**2,1.,bells


def pose(clip,f):
    pos=[0.,0.,0.]
    rot=[0.,0.,0.]
    fold=angle=rise=0.
    bells=[0.]*5
    if clip in (CARRY,IDLE):
        t=tau*(f%96)/96
        amt=.27 if clip==CARRY else 1.
        fold=174. if clip==CARRY else 0.
        pos=[.085*amt*sin(t),.19*amt*(1-cos(t)),.04*amt*sin(t*2)]
        rot=[.47*amt*sin(t),1.52*amt*sin(t),.84*amt*sin(2*t)]
        bells=[amt*(3.4+.35*i)*sin(2*t-.25*i)*sin(t*.5)**2 for i in range(5)]
    elif clip==DRAW:
        fold=beats(f,[(0,174),(5,174),(9,167),(14,123),(19,43),
                      (22,6),(23,0),(25,2.3),(27,0),(39,0)])
        envelope=1-fit(f,28,39)
        rot=[beats(f,[(0,0),(9,-4),(19,8),(23,-2.3),(31,0)]),
             beats(f,[(0,0),(15,-13),(23,1.4),(31,0)]),
             beats(f,[(0,0),(8,4.8),(18,-6),(24,1.7),(33,0)])]
        pos=[.21*rot[2],beats(f,[(0,0),(8,-.54),(20,1.08),(24,-.35),(31,0)]),
             .19*rot[0]]
        for i in range(5):
            bells[i]=envelope*(recoil(f,6+i*.4,-9,23,24)+recoil(f,21+i*.2,13,14+i,9))
    elif clip==ENCORE or 58<=f<=154:
        pos,rot,angle,rise,bells=chorus(f if clip==ENCORE else f-58)
    elif f<58:
        # Wind up against the catch. It breaks free on the downbeat.
        rumble=fit(f,0,17)*(1-fit(f,23,27))
        mix=fit(f,38,58)
        shock=recoil(f,27,1,8,9)
        angle=beats(f,[(0,0),(22,0),(25,1.2),(28,16.5),(31,28),
                       (36,25.4),(41,28),(46,27.3),(53,28)])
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
        angle=env*k+(1-env)*beats(f,[(154,28),(162,28),(165,21),(169,0),
                                       (171,1.2),(174,0)])
        rise=1-fit(f,160,169)
        pos=[p[0]*env,p[1]*env+.38*sin(pi*fit(f,156,169))-1.07*hit,p[2]*env]
        rot=[q[0]*env+3.2*hit,q[1]*env-1.8*hit,q[2]*env+2.62*hit]
        bells=[env*z[i]+mute*(recoil(f,161+i*.48,12,22+i,18)
                             -recoil(f,168+i*.24,27-i,15+i*.53,10)) for i in range(5)]
    result={('onyx','position'):pos,('onyx','rotation'):rot,
            ('upper_knuckle','rotation'):(fold,0,0),
            ('lower_knuckle','rotation'):(-fold,0,0),
            ('drum_left_half','rotation'):(0,0,angle),
            ('drum_right_half','rotation'):(0,0,-angle),
            ('firebox_lift','position'):(0,-6.84*(1-rise),0)}
    for i,swing in enumerate(bells):
        result[(f'bell_{i+1}','rotation')]=[.045*swing,(2-i)*.043*swing,swing]
    return result


DURATION={CARRY:96,DRAW:39,IDLE:96,SPLIT:192,ENCORE:96}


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
            values=np.round([frame[g,channel] for frame in frames],7)
            for f,v in enumerate(values):
                if 0<f<end and np.array_equal(values[f-1],v) and np.array_equal(values[f+1],v):
                    continue
                point={axis:format(float(a),'.7f').rstrip('0').rstrip('.') if a else '0'
                       for axis,a in zip('xyz',v)}
                track['keyframes'].append(dict(channel=channel,time=f/FPS,
                      uuid=uid(f'{name}/{g}/{channel}/{f}'),interpolation='linear',data_points=[point]))
        loop='loop' if name in (CARRY,IDLE,ENCORE) else 'hold'
        model['animations'].append(dict(name=name,uuid=uid(name),length=end/FPS,
            snapping=FPS,loop=loop,override=True,animators=tracks))


def verify(scene,base):
    saved=scene.bb
    assert len(saved['elements'])==len(base['elements'])==409
    for a,b in zip(base['elements'],saved['elements']):
        assert a['type']=='cube'
        assert {k:v for k,v in a.items() if k!='faces'}=={k:v for k,v in b.items() if k!='faces'}
    assert saved['groups'][:-1]==base['groups']
    assert set(scene.clips)==set(DURATION)
    # Compare independent playback of the stored tracks, including the branch
    # into and out of the encore. The UV order of the two coals is immaterial.
    joins=[(CARRY,96,CARRY,0),(CARRY,96,DRAW,0),(DRAW,39,IDLE,0),
           (IDLE,96,IDLE,0),(IDLE,96,SPLIT,0),(SPLIT,192,IDLE,0),
           (SPLIT,58,ENCORE,0),(ENCORE,96,ENCORE,0),(ENCORE,96,SPLIT,154)]
    err=vertex_err=0.
    def sample(name,f):
        return np.array([fast.eval_channel(track,f/24,[0,0,0])
                         for bone,ch in sorted(scene.clips[name].items())
                         for _,track in sorted(ch.items())])
    for a,f,b,g in joins:
        err=max(err,float(np.abs(sample(a,f)-sample(b,g)).max()))
        pa=scene.collect_quads(a,f/24)[1]
        pb=scene.collect_quads(b,g/24)[1]
        vertex_err=max(vertex_err,float(abs(pa-pb).max()))
        assert (f*10//24)%8==(g*10//24)%8
    assert max(err,vertex_err)<=1.e-6
    peak=defaultdict(float)
    for name,chan in scene.clips.items():
        assert all(abs(round(k['time']*24)-k['time']*24)<1.e-6
                   for t in chan.values() for keys in t.values() for k in keys)
        for f in range(DURATION[name]+1):
            assert np.isfinite(sample(name,f)).all()
            get=lambda bone:fast.eval_channel(chan[bone]['rotation'],f/24,[0,0,0])
            assert abs(get('upper_knuckle')[0]+get('lower_knuckle')[0])<1.e-7
            assert abs(get('drum_left_half')[2]+get('drum_right_half')[2])<1.e-7
            for b in ['drum_left_half']+[f'bell_{i+1}' for i in range(5)]:
                peak[b]=max(peak[b],abs(get(b)[2]))
    assert peak['drum_left_half']==28.
    print('Saved poses',dict(peak),'join errors',err,vertex_err,flush=True)
    return dict(cubes=409,meshes=0,unchanged_W1_cubes=409,groups=len(saved['groups']),
                fps=24,clip_end_frames=DURATION,peak_angles_deg=dict(peak),joins_checked=len(joins),
                max_channel_error=err,max_vertex_error_BB=vertex_err)


def build():
    base=json.loads(W1.read_text())
    model=deepcopy(base)
    model.update(name='Onyx Choros · 巨戟龙狩猎笛',model_identifier='gogmazios_hh')
    stats=textures(model)
    animate(model)
    store(OUT,(json.dumps(model,ensure_ascii=False,separators=(',',':'))+'\n').encode())
    scene=fast.BBScene(OUT)
    stats.update(verify(scene,base))
    store(P/'deai_metrics.json',(json.dumps(stats,indent=2)+'\n').encode())
    return scene


def view_rotation(yaw,pitch,roll):
    return fast.matrix_zyx(0,0,roll)@fast.matrix_zyx(pitch,0,0)@fast.matrix_zyx(0,-yaw,0)


def paper(w,h,style):
    # Broad studio gradient, without decorative elements or baked texture.
    y,x=np.mgrid[:320,:320]/319.
    if style=='hero':
        a=np.exp(-3.7*((x-.48)**2+(y-.44)**2))
        b=np.exp(-6.6*((x-.65)**2+(y-.18)**2))
        c=np.exp(-9*((x-.13)**2+(y-.81)**2))
        rgb=([11,13,19]+a[...,None]*[66,78,89]+b[...,None]*[48,32,11]+
             c[...,None]*[45,57,69])
    elif style=='sequence':
        field=np.exp(-3.1*((x-.5)**2+.66*(y-.48)**2))
        rgb=[36,39,45]+field[...,None]*[66,72,81]
    else:
        field=np.exp(-4*((x-.42)**2+(y-.38)**2))
        rgb=[184,184,182]+field[...,None]*[42,40,34]
    return np.array(Image.fromarray(rgb.astype('B')).resize((w,h)),copy=True)


def srgb(linear):
    high=np.maximum(0,linear-.52)
    value=np.minimum(linear,.52)+.48*high/(high+.48)
    encoded=np.where(value<=.0031308,12.92*value,1.055*np.maximum(value,0)**(1/2.4)-.055)
    return np.clip(255*encoded+.5,0,255).astype('B')


class Studio:
    def __init__(self,scene):
        self.scene=scene
        self.maps={k:np.array(Image.open(T/(k+'.png'))) for k in tex.CHANNELS}
        self.strip=scene.textures[1]['arr'].reshape(8,F,F,4)
        self.cache={}

    def current(self,clip,frame):
        if (clip,frame) not in self.cache:
            self.cache[clip,frame]=self.scene.collect_quads(clip,frame/FPS)[0]
        qs=self.cache[clip,frame]
        i=(frame*10//FPS)%8
        tile=self.strip[i]
        maps=dict(self.maps)
        for k in ('albedo','emissive'):
            arr=maps[k].copy()
            # The packed strip occupies exactly the same UV coordinates as
            # its static tiles, with non-emissive islands sharing no texels.
            take=tile[:,:,3]>0
            arr[:F,:F,:3][take]=tile[:,:,:3][take]
            maps[k]=arr
        return qs,maps

    def exposure(self,size,clip,frame,angles,focus=None,span=None,margin=1.055):
        source,maps=self.current(clip,frame)
        turn=view_rotation(*angles)
        quads=[(p@turn.T,uv,k) for p,uv,k in source]
        w,h=size
        if focus is None:
            camera=pbr.camera([0,0,1],quads,w,h,margin)
            visible=quads
        else:
            m=np.diag([h/span,-h/span,1.])
            offset=np.array([w/2,h/2,0])-m@turn@focus
            camera=(m,offset)
            visible=[]
            for q in quads:
                rect=(q[0]@m+offset)[:,:2]
                if (rect.max(0)>0).all() and (rect.min(0)<[w,h]).all():
                    visible.append(q)
        mask,hits=pbr.raster(visible,camera,w,h)
        return quads,maps,mask,hits,camera

    def photo(self,size,clip,frame,angles,focus=None,span=None,style='studio',ss=1.2,margin=1.055):
        w,h=dims=tuple(round(n*ss) for n in size)
        qs,maps,mask,hits,cam=self.exposure(dims,clip,frame,angles,focus,span,margin)
        back=paper(w,h,style)
        blit=np.zeros((h,w),'B')
        lift=fast.eval_channel(self.scene.clips[clip]['firebox_lift']['position'],frame/24,[0,0,0])[1]
        strength=1.+lift/6.84
        fire=np.vstack([q[0] for q in qs if q[2]==1 and np.ptp(q[0],axis=0).max()<8
                         and np.mean(q[0][:,1])>4])
        lamp=np.mean(fire,axis=0)+[0,.3,2.45]
        if strength<.25:
            lamp=[0.,0.,-300.]
        # Keep the GGX integration bounded for high-resolution plates.
        shaded=np.zeros((len(hits),3),'B')
        light=np.zeros(len(hits),'B')
        for start in range(0,len(hits),400000):
            chunk=slice(start,start+400000)
            data=hits[chunk]
            col,em=pbr.shade(qs,data,cam[0][:,2],maps,lamp)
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
            burning=em.any(1)
            col[burning]=em[burning]*1.21
            light[chunk]=np.uint8(np.clip(em[:,0]*255,0,255))
            shaded[chunk]=srgb(col)
        back[mask]=shaded
        blit[mask]=light
        result=Image.fromarray(back)
        if blit.any():
            radiance=Image.fromarray(blit)
            for radius,power in [(.31,.30),(1.28,.24),(3.1,.11)]:
                blur=radiance.filter(ImageFilter.GaussianBlur(radius*cam[0][0,0]))
                glow=Image.merge('RGB',[blur.point(lambda x:x*power*f) for f in (1.,.37,.08)])
                result=ImageChops.screen(result,glow)
        return result.resize(size,Image.Resampling.LANCZOS)


def hero(s):
    image=s.photo((2432,3104),SPLIT,49,(-18,8,-25),style='hero',ss=1.20,margin=1.095)
    save(P/'pbr_hero.png',image)
    print('Hero',image.size,flush=True)


INK='#191e26'
IVORY='#ede9df'
GILT='#d1b077'


def font(n,style='sans'):
    face,weight={'serif':('Optima',1),'sans':('Avenir Next',2),'thin':('Avenir Next',5),
                 'num':('Avenir Next Condensed',0)}[style]
    path=Path('/System/Library/Fonts')/(face+'.ttc')
    if path.is_file():
        return ImageFont.truetype(str(path),n,index=weight)
    try:
        return ImageFont.truetype('DejaVuSerif.ttf' if style=='serif'
                                  else 'DejaVuSansCondensed.ttf',round(.90*n))
    except OSError:
        return ImageFont.load_default(size=n)


def lettering(draw,x,y,string,face,col,space=0):
    for ch in string:
        draw.text((x,y),ch,col,font=face,anchor='ls')
        x+=draw.textlength(ch,font=face)+space


def header(size,title,subtitle):
    w,h=size
    img=Image.new('RGB',size,INK)
    d=ImageDraw.Draw(img)
    lettering(d,58,124,'ONYX CHOROS',font(88,'serif'),IVORY,6)
    d.line((865,46,865,146),'#796044',3)
    lettering(d,911,93,'GOGMAZIOS',font(33),GILT,5)
    lettering(d,911,139,'HUNTING HORN',font(28,'thin'),IVORY,3)
    d.text((w-60,91),title,font=font(46),fill=IVORY,anchor='rs')
    d.text((w-60,140),subtitle,font=font(30,'thin'),fill=GILT,anchor='rs')
    d.line((0,187,w,187),'#927549',4)
    return img,d


def label(d,x,y,index,name,dark=False):
    d.text((x,y),f'{index:02d}',font=font(46,'num'),fill=GILT if dark else '#77532c',anchor='ls')
    d.text((x+70,y),name,font=font(40),fill=IVORY if dark else INK,anchor='ls')


def showcase(s):
    im,d=header((4608,3860),'Studio views','Blackened iron    /    midnight indigo    /    antique gold')
    d.rectangle((0,190,4608,3860),fill='#dad7d0')
    def panel(x,y,right,bottom,*args):
        im.paste(s.photo((right-x,bottom-y),*args),(x,y))
    bounds=(40,972,1985,3285,4570)
    for i,(name,clip,f,angles) in enumerate([
            ('Drawn closed   /   Front', IDLE,0,(0,0,0)),
            ('Drawn closed   /   3/4', IDLE,9,(-34,14,6)),
            ('Playing open   /   Split front',SPLIT,49,(0,0,0)),
            ('Playing open   /   3/4',SPLIT,31,(28,14,-8))]):
        x=bounds[i]
        label(d,x+15,262,i+1,name)
        panel(x+6,299,bounds[i+1]-6,2417,clip,f,angles)
    label(d,56,2499,5,'Dragon head, rune seal and chains')
    label(d,1998,2499,6,'Spoked wheel and five bells')
    d.text((3686,2499),'Z-fold knuckles and talon',font=font(40),fill=INK,anchor='ls')
    panel(46,2534,1978,3818,IDLE,8,(14,4,-27),(0,6.44,4),20.05)
    panel(1990,2534,3661,3818,IDLE,0,(-11,-8,3),(0,-3.18,1),19.1)
    panel(3673,2534,4564,3818,CARRY,0,(-76,1,0),(0,-18.55,-5.91),26.48)
    save(P/'showcase_sheet.png',im)
    print('Studio',im.size,flush=True)


def motion(s):
    im,d=header((4800,2016),'Siege performance','24 fps    /    hinge lock, ignition and recovery')
    shots=[
        ('Sheathed Z-fold',CARRY,0,(-83,0,0)),
        ('Lock straight',DRAW,23,(-64,3,0)),
        ('Drawn idle',IDLE,12,(-18,4,0)),
        ('Pre-split rumble',SPLIT,20,(-18,4,0)),
        ('Furnace surge',SPLIT,31,(-8,3,0)),
        ('Slam-shut recovery',SPLIT,173,(-18,4,0))]
    bounds=(36,759,1482,2240,2998,3983,4764)
    for i,(title,clip,f,angles) in enumerate(shots):
        left,right=bounds[i:i+2]
        label(d,left+17,280,i+1,title,dark=True)
        shot=s.photo((right-left-12,1532),clip,f,angles,(0,-2.6,-.8),73.1,
                     style='sequence',ss=1.2)
        im.paste(shot,(left+6,327))
        d.text((left+18,1936),clip,font=font(32,'thin'),fill='#cac9c5',anchor='ls')
        d.text((right-24,1936),f'F {f:03d}',font=font(36,'num'),fill=GILT,anchor='rs')
    save(P/'morph_strip.png',im)
    print('Motion',im.size,flush=True)


def channels(s):
    im,d=header((4200,2040),'Surface channels','4 px / BB    ·    +Y normals    ·    2 px edge padding')
    dims=(675,1260)
    _,maps,mask,data,_=s.exposure(dims,SPLIT,49,(-13,6,-3))
    u,v=data[:,3:5].astype(int).T
    for i,k in enumerate(tex.CHANNELS[:2]+('height','roughness','metallic','emissive')):
        x=36+691*i
        label(d,x+14,272,i+1,k.capitalize(),dark=True)
        bg=[93,95,101] if k!='emissive' else [11,13,17]
        value=maps[k][v,u]
        pixels=np.full((dims[1],dims[0],3),bg,'B')
        pixels[mask]=value[:,:3] if value.ndim==2 else value[:,None]
        im.paste(Image.fromarray(pixels),(x,303))
    d.text((50,1647),'Emissive strip    /    Lancet hearth',font=font(40),fill=IVORY,anchor='ls')
    d.text((4150,1647),'8 frames    ·    10 fps    ·    0.8 s',font=font(36),fill=GILT,anchor='rs')
    _,_,mask,data,_=s.exposure((490,292),SPLIT,49,(0,0,0),(0,16.7,0),11.35)
    u,v=data[:,3:5].astype(int).T
    for f,strip in enumerate(s.strip):
        a=np.full((292,490,3),[10,11,15],'B')
        lit=(u<F)&(v<F)
        rgb=np.zeros((len(u),3),'B')
        rgb[lit]=strip[v[lit],u[lit],:3]
        a[mask]=rgb
        x=38+f*518
        im.paste(Image.fromarray(a),(x,1696))
        d.text((x+17,1739),f'{f+1:02d}',font=font(31,'num'),fill='#ab9e84',anchor='ls')
    save(P/'pbr_channels_sheet.png',im)
    print('Channels',im.size,flush=True)


if __name__=='__main__':
    studio=Studio(build())
    hero(studio)
    showcase(studio)
    motion(studio)
    channels(studio)
