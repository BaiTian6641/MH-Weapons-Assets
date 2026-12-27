#!/usr/bin/env python3
"""Headsman's Hamus • a folding war scythe. Y up, blade to the right, south is +Z."""
import base64, io, json, math, sys, uuid
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '_inputs'))
import deai_mc_tex as ink
import preview_pbr as pbr
import preview_bbmodel_fast as fast

MODEL = ROOT / 'Model/Gogmazios_LS_V2.bbmodel'
ART, TEX = ROOT/'Preview', ROOT/'Textures'
HAFT, HOOK, SEAL, FIRE, RED = 'Hamus', 'Elbow', 'Oath', 'Tar_fire', 'Spirit_rim'
O, PIN = (0,0,0), (0,56,0)
cubes, bones, tree, faces, sparks = [], [], {}, {}, {}
IRON, BLUE, BLACK = 'forged_metal', 'indigo', 'chain'

def uid(label):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'Tass/Hamus/'+label))

def bone(name, parent, pivot):
    bones.append(dict(name=name, origin=pivot, uuid=uid(name), rotation=O, color=3, export=True))
    tree[name] = dict(uuid=uid(name), children=[], isOpen=False)
    if parent:
        tree[parent]['children'].append(tree[name])

def along(x, y, a, run, rise=0):
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    return x+run*c-rise*s, y+run*s+rise*c

def park(c):
    return np.array(PIN)+(np.array(c)-PIN)/32

def box(name, mat, x, y, z, w, h, d, a=0, owner=HAFT):
    i = len(cubes)
    name = f'{name} {i+1:03}'
    live = owner not in (HAFT, HOOK)
    c = park((x,y,z)) if live else np.array([x,y,z])
    r = np.array([w,h,d])/(64 if live else 2)
    part = dict(name=name, type='cube', uuid=uid(name), origin=c.round(7).tolist(), rotation=[0,0,a],
                faces={}, box_uv=False, autouv=0, visibility=True, export=True, shade=True)
    part['from'], part['to'] = (c-r).round(7).tolist(), (c+r).round(7).tolist()
    tree[owner]['children'].append(part['uuid'])
    cubes.append(part)
    u,v,t = [max(1,int(s*4+.5)) for s in (w,h,d)]
    for side,(W,H) in zip(fast.FACES, [(t,v),(t,v),(u,t),(u,t),(u,v),(u,v)]):
        faces[i,side] = mat,W,H,live

bone(HAFT,None,(0,33.5,0))
bone(HOOK,HAFT,PIN)
for bank in (SEAL,FIRE,RED):
    bone(bank, HAFT if bank==SEAL else HOOK, PIN)

# Leaf-shaped ferrule, long saddle hide grip and two iron stops.
box('Bodkin','steel',0,2.25,0,.5,4.5,.5)
box('Lance',BLACK,0,3.05,0,1,3.7,1)
for s in (-1,1):
    box('Spear facet','steel',s*.53,3.15,0,.5,3.25,1.125,-15*s)
    box('Tang',BLUE,0,3.8,s*.56,.75,2.25,.25)
box('Butt socket',IRON,0,4.83,0,2,1.25,1.875)
box('Grip','tanned_leather',0,14,0,1.625,17,1.625)
for j in range(11):
    box('Overlap','hide',0,6.5+j*1.5,0,1.75,.625,1.75)
for y in (5.5,22.5):
    box('Binding',BLACK,0,y,0,2.125,.75,2.125)
    box('Bronze wire','brass',0,y,0,2.25,.25,2.25)

# Open iron half-wheels. The head carries its studs on the left, the grip on the right.
def wheel(x, y, r, top):
    k = 1 if top else .75
    for a in range(-90,91,30):
        angle = a+180 if top else a
        px,py = along(x,y,angle,r)
        span = .54*r+.43
        thick = k*(1.75 if a%60 else 1.5)
        if abs(a)==90:
            box('Rim',IRON,px,py,0,span,1.25*k,thick)
        else:
            box('Felloe',IRON,px,py,0,1.25*k,span,thick,a)
        box('Clench',BLACK,px,py,0,.75*k,.75*k,thick+.32)
    for a in ([90,135,180,225] if top else [-45,0,45]):
        start = (4 if a==90 else 3.45) if top else .5
        for name,mat,t,l,b,d in [('Spoke',BLACK,(start+r)/2,r-start+.5,.75*k,1*k),
                ('Shoulder',IRON,r+.05*k,1.5*k,1*k,1.9*k),('Stud',BLACK,r+1.15*k,1.5*k,.8*k,1*k),
                ('Anvil',IRON,r+1.95*k,.75*k,1.55*k,1.625*k),('Flare','steel',r+2.375*k,.375*k,2*k,2*k)]:
            px,py = along(x,y,a,t)
            if a==90:
                box(name,mat,px,py,0,b,l,d)
            else:
                box(name,mat,px,py,0,l,b,d,(a+90)%180-90)

wheel(0,20.75,5.5,False)
wheel(-1.25,56,8.25,True)
box('Palm stop',BLUE,0,23.75,0,2.75,3.25,2.6)
box('Guard eye',IRON,0,20.75,0,2.25,2.25,2.375,45)
box('Knuckle pin','brass',0,20.75,0,1,1,2.75)
box('Haft',BLUE,0,37,0,2.5,28,2.5)
for y,w,h,d,mat in [(25.75,3.5,1,3,IRON),(26.5,3,.625,2.75,BLACK),(27.5,3.5,1.5,3,BLUE),
        (33.5,4,11,3,BLUE),(28.5,4.25,.75,3.75,IRON),(38.5,4.75,.75,3.875,IRON),
        (39.38,4.25,1.125,3.5,BLACK),(45.25,4.75,11.5,4,BLUE),(48.88,5,1.25,4.25,IRON)]:
    box('Cuirass',mat,0,y,0,w,h,d)
for s in (-1,1):
    box('Oath tablet','script',0,33.5,s*1.6,2.5,9,.25)
    box('Gold lettering','letters',0,33.5,s*1.95,2.5,9,.25,0,SEAL)
    for t in (-1,1):
        box('Fluted rail',BLUE,1.72*t,33.5,1.5*s,.75,9.5,.75)
        box('Gate tooth',IRON,1.72*t,37.125,1.72*s,.75,1.75,.625)
        box('Gorget',BLUE,1.54*t,28.15,1.14*s,.875,3,.75,-t*22.5)
    box('Greave',BLUE,s*2.19,45,0,.75,10.5,2.75)
    box('Knee fang',BLUE,s*2.35,49,0,1,3,2,-s*22.5)
    box('Chain bed',BLACK,0,45,s*2.02,1.625,10,.25)
    box('Torn seam','brass',-.18*s,44.6,s*2.15,.25,4.5,.25,15*s)

# Two runs of oblong open links with edge-on connecting links and square returns.
for y in (41.25,47.75):
    for s in (-1,1):
        for x in (-1.375,1.375):
            for t in (-1,1):
                box('Link bow',BLACK,x,y+t*.5625,s*2.4,2.375,.375,.625)
                box('Link heel',IRON,x+t,y,s*2.4,.375,1.125,.625)
        box('Cross link',BLACK,0,y,s*2.685,1.75,.625,.5)
        box('Return',BLACK,s*2.63,y,0,.625,.75,5.25)
        for t in (-1,1):
            box('Side eye',IRON,s*2.74,y+t*.56,0,.625,.375,3.25)
            box('Side turn',BLACK,s*2.74,y,t*1.44,.625,1.125,.375)

# Clevis. Only the paired cheeks rise past Y 51 on the blade side.
box('Bridge',BLACK,-4.15,56,0,1.5,6.75,5.5)
box('Crown seat',IRON,-1.25,60.125,0,2,1,5)
for s in (-1,1):
    box('Fork',BLUE,-.625,55,s*2.375,6.5,9.75,1)
    box('Pauldron',BLUE,-.25,51.375,s*2.32,5.5,4.5,.875)
    box('Tar crack','fissure',0,51.25,s*3,3.75,4,.375)
    box('Seeping pitch','veins',0,51.25,s*3.4125,3.75,4,.25,0,SEAL)
    box('Temple',BLACK,0,56.75,s*2.8,5.5,5.5,.75,45)
    box('Hinge ring',IRON,0,56,s*3.2,4.75,4.75,.625)
    box('Lock nut',BLACK,0,56,s*3.55,3.375,3.375,.5,45)
    box('Oculus','brass',0,56,s*3.86,2.25,2.25,.375)
    box('Horn seat',BLUE,-1.125,56.3,s*4,3.75,1.875,1,-15)
    box('Back horn',BLUE,-3.75,57.15,s*4,4,1.375,.875,-22.5)
    box('Barb',BLUE,-6,58.55,s*4,2.5,.875,.625,-45)
    box('Point',BLACK,-7,59.7,s*4,1.25,.375,.375,-60)
    for t in (-1,1):
        box('Bearing bolt','steel',1.81*t,57.81,s*3.6,.5,.5,.375)

# Walk the inside of the hook. The spine overlaps on the outside of each turn.
box('Journal',IRON,0,56,0,4.5,4.5,3.5,0,HOOK)
box('Heel',BLUE,1.1,56,0,3,5.5,3,0,HOOK)
x,y = 1.75,53.5
path = [(7,15,5.75),(6.75,0,5.5),(5.75,-15,4.75),(4.75,-30,4),
        (3.75,-45,3.25),(2.75,-60,2.375),(2.5,-75,1.5),(1.75,-90,.5)]
for j,(length,a,h) in enumerate(path):
    def cut(label,mat,u,v,z,w,b,d,parent=HOOK):
        box(label,mat,*along(x,y,a,u,v),z,w,b,d,a,parent)
    mid = length/2
    depth = 2.25-.03*(j%2) if j<6 else 1.125
    if j<7:
        cut('Pitch iron','cold'+str(j),mid,h/2+.31,0,length+h*.32,h-.625,depth)
        cut('Dorsal ridge',BLUE,mid,h-.25,0,length+h*.37,.75,depth-.25)
    cut('Honed lip','steel',mid,.5 if j<7 else .25,0,length,1 if j<7 else .5,.75-.125*(j%2))
    if j in range(1,6):
        for s in (-1,1):
            cut('Oil tongues','flame'+str(j),mid,(h+.375)/2,1.345*s if j%2 else 1.36*s,
                length+h*.28,h-.875,.25,FIRE)
    trim = 1.25 if j==0 else 0
    cut('Blood temper','red',mid+trim/2,-.35,0,length-trim,.5,.5-.0625*(j%2),RED)
    if 0<j<7:
        name = f'Cinder_{j}'
        pos = (*along(x,y,a,mid,-.95),0)
        bone(name,RED,park(pos).tolist())
        sparks[name] = (a,j)
        box('Cinder','coal',*pos,.625,.5,.5,a,name)
    x,y = along(x,y,a,length)

# The four marks read from the joint to the grip on BOTH sides.
glyphs = ['..##..#/..##.##/######./..##.../.####../##..##./....##.',
          '.#####./##...##/##..##./.####../...##../.####../...##..',
          '##...##/##..##./.####../...##../..###../.##.##./##..##.',
          '...##../.######/##.##../...###./.###.##/##...##/....##.']
cracks = ['......###......','......##...##..','...##.##..##...','....#######....',
          '....####.......','..###..##......','.##....###.....','.......#####...',
          '......##..###..','.....##.....##.','....###.....##.','....##.........',
          '.....##........','.....##........','....##.........','....##.........']
# Heights along each oil flame, in texels. Leave a cold silver heel and a blue hook.
licks = {1:[2,2,4,2,3,9,4,2,2,6,3,2,5,4,10,5,6], 2:[5,9,6,14,11,9,12,8,7,4,8,2,3,5,2],
         3:[2,3,7,4,5,11,6,4,7,3,2,2], 4:[2,6,3,2,4,7,4,2,3,2], 5:[2,2,4,1,2,3,1]}
ink.RECIPES.update({
    BLUE: ink.Recipe('0d1023 121933 18274a 1b3968 24518a 3276ae 65aed0',(83,136),(71,134),40),
    BLACK: ink.Recipe('10101c 181826 242432 343441 51515c 77767b 989399',(94,126),(172,215),50),
    IRON: ink.Recipe('171824 252533 383746 514e55 747078 a89d92 e3ddd2',*ink.STEEL,45),
    'tanned_leather':ink.Recipe('341e24 41262a 513334 664338 805846 936b53 a57b60',*ink.MATTE,38),
    'ember':ink.Recipe('0b1022 0e1832 122549 193566 224878 335b88 83152e '
                       'bd1835 ed3b1e ff7022 c87a18 f29e26 f5c242 ffd762 fff0a8',
                       (81,119),(0,0),100,tuple(range(8)))})
heat = ink.RECIPES['ember'].palette

def paint(i,side,mat,w,h,live):
    b = ink.Brush(w,h,side,i)
    x,y,t = b.x,b.y,b.tone
    front = side in ('south','north')
    u,v = (y,x) if h>w else (x,y)
    l,d = max(w,h),min(w,h)
    base = dict(south=3,north=3,up=4,down=2,east=2,west=3)[side]
    recipe = mat
    if mat in ('script','letters','fissure','veins'):
        recipe = BLUE
        t.fill(1)
        if front:
            if mat in ('script','letters'):
                for n,glyph in enumerate(glyphs):
                    b.stamp(1,2+8*n,glyph.split('/'),{'#':(132,132)})
            else:
                b.stamp(0,0,cracks,{'#':(131,131)})
            t[(t>128)&((y+x//3)%7<2)] = 133
        if live:
            t[:] = np.where(t>128,t.astype(int)-120,t)
    elif mat.startswith(('cold','flame')) or mat==BLUE:
        recipe = BLUE
        j = int(mat[-1]) if mat!=BLUE else 0
        if mat!=BLUE and front:
            u,v,l,d = (w-1-x if side=='north' else x),y,w,h
        # Strata roll up around the heel, then flatten toward the hook.
        warp = v + np.floor(1.7*np.sin(u*.22+j)+.28*u)
        t.fill(base)
        t[(warp%8<3)|(v>.78*d)] = base-1
        if d>=6 and l>=11 and (not j or live):
            t[(warp%8==3)&(u>.12*l)&(u<.8*l)] = base+1
        if front and j in licks:
            bank = np.array(licks[j])
            plume = bank[(u*len(bank))//l]
            if not live:
                t[h-1-y<plume//2] = 131
                t[(h-1-y<plume//3)&(u%9<5)] = 132
        if live:
            t[:] = np.minimum(t,4)
    elif mat in ('red','coal'):
        t[:] = 8 if mat=='red' else 12
    elif mat in ('hide','tanned_leather'):
        recipe = 'tanned_leather'
        t.fill(base)
        if mat=='hide':
            t[y==h-1] = base-1
            t[(x>=w//3)&(x<2*w//3)&(y==0)] = base+1
        else:
            t[(y+x//2)%6<2] = base-1
    else:
        recipe = IRON if mat=='steel' else mat
        base += int(mat=='steel')
        t.fill(base)
        t[(v+.5>d*.72)|(u<l*.10)] = base-1
        if d>=4 and l>=8:
            cut = u+v*.72-l*(.3+.07*(i%4))
            t[(cut>=0)&(cut<.17*l)&(v<d*.6)] = base+1
            t[(v==0)&(u>.16*l)&(u<l*.52)] = 5 if recipe==BLACK else 6
        if mat=='steel' and d<=4 and l>=6:
            t[:] = base
            t[(v==d-1)|(u+v*2<l*.25)] = min(base+1,6)
    if not live:
        relief = np.where(t>=128, t.astype(int)-1, 122+2*t).astype(np.uint8)
        return ink.channels(recipe,t,relief),None
    # A travelling crest raises individual tongues, then runs down the crimson rim.
    frames = []
    for f in range(8):
        wave = np.sin(math.tau*f/8 - .34*u - .26*v - i*.4)
        p = t.copy()
        if mat.startswith('flame') and front:
            rise = plume+np.rint(wave*1.35)
            level = h-1-y
            p[level<rise] = 10
            p[level<rise*.80] = 11
            p[level<rise*.56] = 12
            p[level<rise*.32] = 13
            p[(level<rise*.18)&(wave>-.2)] = 14
            p[(level>=rise-1)&(level<rise+1)&(rise>4)] = 8
        elif mat=='red':
            p[:] = np.where(v==0,9,7)+np.rint(wave)
        elif mat=='coal':
            p[:] = 12+round(2*math.sin(math.tau*f/8+i))
        elif mat in ('letters','veins'):
            p[t>5] = np.clip(t[t>5]+np.rint(wave[t>5]),10,14)
        ink.cluster(p,p.copy())
        frames.append(p)
    return ink.channels('ember',frames[0],121+frames[0]),heat[np.stack(frames)]

# All islands share one coordinate system. The animated material occupies its NW corner.
N,F = 768,256
maps = {k:np.full((N,N)+np.shape(v),v,np.uint8) for k,v in
        dict(albedo=[18,19,32,255],normal=[128,128,255],height=128,roughness=215,
             metallic=0,emissive=[0,0,0]).items()}
anim = np.zeros((8,F,F,4),np.uint8)
anim[:,:,:,3] = 32
tiles,uvs = {},{}
for moving,size in [(True,F),(False,N)]:
    x,y,row = (0 if moving else F),0,0
    for key,(mat,w,h,live) in sorted(faces.items(),key=lambda item:-item[1][2]):
        if live!=moving:
            continue
        if x+w+6>size:
            y += row
            x,row = (F if not moving and y<F else 0),0
        i,side = key
        tile,frames = paint(i,side,mat,w,h,live)
        tiles[key] = tile
        rect = uvs[key] = [x+2,y+2,x+w+2,y+h+2]
        cubes[i]['faces'][side] = dict(uv=rect,texture=4 if live else 0)
        for ch,pixels in tile.maps.items():
            maps[ch][y:y+h+4,x:x+w+4] = np.pad(pixels,[(2,2)]*2+[(0,0)]*(pixels.ndim-2),'edge')
        if live:
            anim[:,y:y+h+4,x:x+w+4,:3] = np.pad(frames,[(0,0),(2,2),(2,2),(0,0)],'edge')
        row,x = max(row,h+6),x+w+6
maps['mer'] = np.dstack([maps['metallic'],maps['emissive'].max(2),maps['roughness']])
strip = anim.reshape(8*F,F,4)
for ch,pixels in dict(maps,emissive_anim=strip).items():
    ink.save_channel(TEX/(ch+'.png'),ch,pixels)

# Same pose values at each join. The three fire banks deploy at the pin on step keys.
IDLE, DRAW = 'idle_sheathed_tucked','draw_and_snap_open'
LOOP, HOME = 'spirit_molten_loop','sheathe_and_quench'
clips = []
poses = {IDLE:[(0,-30,-22),(48,-30,-22)],
         DRAW:[(0,-30,-22),(4,-32,-22),(8,-19,-22),(11,-7,-15),(14,1,0),(18,0,0),(24,0,0)],
         LOOP:[(0,0,0),(96,0,0)],
         HOME:[(0,0,0),(12,0,0),(16,-3,-3),(24,-21,-17),(29,-29,-21),(33,-30,-22),(36,-30,-22)]}

def keys(owner,channel,points,interp='linear'):
    track = tracks.setdefault(uid(owner),dict(name=owner,type='bone',keyframes=[]))
    for f,xyz in points:
        dp = dict(zip('xyz',map(str,xyz)))
        track['keyframes'].append(dict(channel=channel,time=f/24,data_points=[dp],interpolation=interp,
                                      uuid=uid(f'{clip}/{owner}/{channel}/{f}')))

for clip,pose in poses.items():
    tracks = {}
    end = pose[-1][0]
    keys(HAFT,'rotation',[(f,(0,0,r)) for f,r,a in pose])
    keys(HOOK,'rotation',[(f,(0,0,a)) for f,r,a in pose])
    for bank,on,off in [(SEAL,8,11),(FIRE,15,8),(RED,20,4)]:
        full = (32,32,32)
        cue = {IDLE:[(0,O),(end,O)],DRAW:[(0,O),(on,full),(end,full)],
               LOOP:[(0,full),(end,full)],HOME:[(0,full),(off,O),(end,O)]}
        keys(bank,'scale',cue[clip],'step')
    for name,(a,j) in sparks.items():
        size,drift = [(0,O)],[(0,O)]
        if clip==LOOP:
            for start in range(j*3,80,32):
                for dt,s,u in [(0,0,-.72),(4,1,-.54),(12,1,.36),(16,0,.72)]:
                    dx,dy = along(0,0,a,u,.25*(1-s))
                    drift.append((start+dt,(dx/32,dy/32,0)))
                    size.append((start+dt,(s,s,s)))
        keys(name,'position',drift+[(end,O)])
        keys(name,'scale',size+[(end,O)])
    clips.append(dict(uuid=uid(clip),name=clip,length=end/24,snapping=24,animators=tracks,
                      loop='loop' if clip in (IDLE,LOOP) else 'once'))

materials,textures = [],[]
for group,n,count in [('Indigo iron',N,1),('Burning pitch',F,8)]:
    materials.append(dict(uuid=uid(group),name=group,is_material=True))
    for ch in ('albedo','normal','height','mer'):
        pixels = maps[ch]
        label = ch
        if count==8:
            label = 'emissive_anim' if ch=='albedo' else ch+'_anim'
            pixels = strip if ch=='albedo' else np.tile(pixels[:F,:F],(8,1)+(1,)*(pixels.ndim-2))
            if ch=='mer':
                pixels[:,:,1] = strip[:,:,:3].max(2)
        buf = io.BytesIO()
        Image.fromarray(pixels).save(buf,format='PNG')
        textures.append(dict(name=label+'.png',id=str(len(textures)),uuid=uid(label),group=uid(group),
            internal=True,visible=True,path='',file_format='png',width=n,height=n*count,uv_width=n,uv_height=n,
            pbr_channel='color' if ch=='albedo' else ch,render_mode='emissive' if pixels is strip else 'default',
            fps=10,frame_time=2,frame_order_type='loop',source='data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode()))
project = dict(meta=dict(format_version='5.0',model_format='free',box_uv=False),
               name="14 · Headsman's Hamus / 巨戟龙太刀",model_identifier='gogmazios_ls_v2',
               resolution=dict(width=N,height=N),elements=cubes,groups=bones,outliner=[tree[HAFT]],
               animations=clips,textures=textures,texture_groups=materials)
MODEL.write_text(json.dumps(project,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
print(len(cubes),'cubes and',len(bones),'bones')

# Gallery. All views use the authored clip poses and the supplied GGX lights.
scene = fast.BBScene(MODEL)
inkwell, paper, gilt, grey = '#0e141f','#f6efdc','#edba73','#a9bacb'
fonts = ['DIN Alternate Bold.ttf','Baskerville.ttc','Songti.ttc']

def label(im,x,y,s,pt,color=paper,face=0,anchor='lt'):
    font = ImageFont.truetype('/System/Library/Fonts/Supplemental/'+fonts[face],pt)
    ImageDraw.Draw(im).text((x,y),s,font=font,fill=color,anchor=anchor)

def heading(w,h,left,right):
    im = Image.new('RGB',(w,h),inkwell)
    label(im,48,41,'14',48,gilt)
    label(im,128,38,'Headsman’s Hamus',55,paper,1)
    label(im,622,52,'巨戟龙太刀',29,gilt,2)
    label(im,w-48,35,left,28,paper,0,'rt')
    label(im,w-48,76,right,21,grey,0,'rt')
    ImageDraw.Draw(im).line((48,120,w-48,120),'#625344',2)
    return im

def studio(w,h,clip=LOOP,f=14,angles=O,focus=None,zoom=1,passes=False,hero=False):
    raw,_ = scene.collect_quads(clip,f/24)
    turn = fast.matrix_zyx(*angles)
    quads = [(p@turn.T,uv,n) for p,uv,n in raw]
    if focus is None:
        cam = pbr.camera([0,0,1],quads,w,h,1.115)
    else:
        axis = np.diag([zoom,-zoom,1.])
        cam = axis, np.array([w/2,h/2,0])-(np.array(focus)@turn.T)@axis
    screen = np.array([q[0] for q in quads])@cam[0]+cam[1]
    keep = ((screen[:,:,:2].max(1)>0)&(screen[:,:,:2].min(1)<[w,h])).all(1)
    mask,hits = pbr.raster([q for q,k in zip(quads,keep) if k],cam,w,h)
    atlas = dict(maps,albedo=maps['albedo'].copy(),emissive=maps['emissive'].copy(),mer=maps['mer'].copy())
    sample = anim[int(f*10/24)%8,:,:,:3]
    atlas['albedo'][:F,:F,:3] = atlas['emissive'][:F,:F] = sample
    atlas['mer'][:F,:F,1] = sample.max(2)
    if passes:
        panels = []
        xx,yy = hits[:,3:5].astype(int).T
        for channel,pixels in atlas.items():
            rgb = np.full((h,w,3),[27,35,48],np.uint8)
            colors = pixels[yy,xx]
            rgb[mask] = colors[:,:3] if colors.ndim==2 else colors[:,None]
            panels.append(Image.fromarray(rgb))
        return panels
    lamp = np.array([17,54,4])@turn.T if clip==LOOP or clip==DRAW and f>15 else np.array([0,0,500])
    light,emission = pbr.shade(quads,hits,np.array([0,0,1]),atlas,lamp)
    y,x = np.ogrid[:h,:w]
    u,v = x/w,y/h
    pool = np.exp(-4*((u-.51)**2+(v-.42)**2))
    backdrop = [16,21,33]+pool[:,:,None]*[53,63,70]
    if hero:
        backdrop += np.exp(-10*((u-.83)**2+(v-.62)**2))[:,:,None]*[40,13,3]
    rgb = (backdrop.astype(np.float32)/255)**2.2
    rgb[mask] = (light-1.55*emission)*1.16+emission*.90
    glow = np.zeros((h,w),np.uint8)
    glow[mask] = np.uint8(emission[:,0]*255)
    for radius,gain in [(max(2,w*.005),.21),(w*.024,.18)]:
        blur = Image.fromarray(glow).filter(ImageFilter.GaussianBlur(radius))
        rgb += (np.asarray(blur)/255*gain)[:,:,None]*[1,.29,.035]
    upper = np.maximum(0,rgb-.64)
    mapped = np.minimum(.64,rgb)+.36*upper/(upper+.36)
    encoded = np.where(mapped<=.0031308,12.92*mapped,1.055*mapped**(1/2.4)-.055)
    return Image.fromarray(np.rint(255*encoded).astype(np.uint8))

hero = studio(1920,1776,angles=(-10,14,-45),hero=True)
label(hero,92,100,'14     /     GOGMAZIOS     •     LONG SWORD',32,gilt)
ImageDraw.Draw(hero).line((93,165,710,165),'#a08059',2)
label(hero,86,217,'Headsman’s',126,paper,1)
label(hero,86,348,'Hamus',126,paper,1)
label(hero,94,512,'巨 戟 龙 太 刀',43,gilt,2)
hero.save(ART/'pbr_hero.png')

show = heading(2688,1490,'FORM     /     01','Drawn       •       Spirit fire')
for i,(direction,caption) in enumerate([(0,'01     /     +Z     FRONT'),(180,'02     /     −Z     REAR')]):
    x = 48+758*i
    show.paste(studio(736,1220,angles=(0,direction,0)),(x,148))
    label(show,x,1402,caption,27,gilt)
for i,(angles,center,z,caption) in enumerate([
        ((-7,12,8),(10,54.5,0),23,'03     /     Hinge, wheel crest and burning edge'),
        ((-9,-18,-71),(1.5,27.5,0),32,'04     /     Gilt inscription and handguard')]):
    y = 148+i*650
    show.paste(studio(1076,570,angles=angles,focus=center,zoom=z),(1564,y))
    label(show,1564,y+604,caption,27,gilt)
show.save(ART/'showcase_sheet.png')

film = heading(2704,1060,'MOTION     /     02','Fixed camera       •       24 fps')
for i,(clip,f,caption) in enumerate([(IDLE,0,'Tucked'),(DRAW,11,'Snapping open'),(DRAW,18,'Drawn stance'),
                                      (LOOP,14,'Spirit fire'),(HOME,10,'Quenching')]):
    x = 48+i*526
    film.paste(studio(504,758,clip,f,focus=(7.25,33.5,0),zoom=10.15),(x,148))
    label(film,x,940,f'0{i+1}',32,gilt)
    label(film,x+60,939,caption,38,paper,1)
    label(film,x+60,993,f'{clip}     /     F{f:02}',21,grey)
film.save(ART/'morph_strip.png')

sheet = heading(2440,1930,'MATERIALS     /     03','4 px per BB       •       2 px bleed')
panels = studio(568,645,angles=(-9,16,-32),passes=True)
panels.append(studio(568,645,angles=(-9,16,-32)))
for j,(pane,title) in enumerate(zip(panels,['Albedo','Normal   +Y','Height','Roughness',
                                            'Metallic','Emission','MER','Lit composite'])):
    x,y = 48+(j%4)*592,150+(j//4)*724
    sheet.paste(pane,(x,y))
    label(sheet,x,y+668,f'0{j+1}     /     '+title,26,gilt)
label(sheet,48,1623,'OIL FLAME     /     8 FRAMES AT 10 FPS',26,paper)
for j in range(8):
    x = 48+j*296
    pane = studio(272,150,LOOP,(j+.25)*2.4,focus=(18.5,56,0),zoom=24)
    sheet.paste(pane,(x,1684))
    label(sheet,x,1860,f'{j*100} ms',21,grey)
sheet.save(ART/'pbr_channels_sheet.png')

saved = {k:np.asarray(Image.open(TEX/(k+'.png'))) for k in (*ink.CHANNELS,'emissive_anim')}
metrics = ink.audit_deai_textures(tiles,uvs=uvs,atlas=saved)
ortho = sum(c['rotation'][2]%90==0 for c in cubes)
metrics.update(cubes=len(cubes),orthogonal=ortho,orthogonal_pct=round(100*ortho/len(cubes),2),
               bones=len(bones),px_per_BB=4,padding_px=2,flipbook=dict(size=F,frames=8,fps=10))
(ART/'deai_metrics.json').write_text(json.dumps(metrics,indent=2)+'\n')
print(metrics['orthogonal_pct'],'% orthogonal,',metrics['faces'],'faces,',metrics['orphans'],'orphans')
