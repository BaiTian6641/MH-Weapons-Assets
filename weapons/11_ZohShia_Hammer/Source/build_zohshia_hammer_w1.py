#!/usr/bin/env python3
"""Blazing Uria • W1.1. Run with /usr/bin/python3 -B on the Tass workstation."""
import base64, io, json, math, sys, uuid
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '_inputs'))
import preview_bbmodel_fast as bb
import preview_pbr as studio

MODEL = ROOT / 'Model/ZohShia_Hammer_W1.bbmodel'
SHEET = ROOT / 'Preview/w1_silhouette_sheet.png'
CLOSED, OPEN = 'dormant_closed', 'charged_retracted'
H, ZERO = 41, (0,0,0)
# Four values of each matte material, sampled from the project swatches.
palette = dict(alabaster_bone='a9aec2 c3c7d6 eaebe8 f5f3ec',
               volcanic_obsidian='0a0b12 121420 1b1e30 343b57',
               wylk_radiance='252e66 3a4b99 7e96e8 aec2fa')
ash, chalk, bone, ivory, coal, glass, basalt, flint, indigo, cobalt, lilac, ice = range(12)
cubes, groups, tree, nodes, travel = [], [], [], {}, {}

def uid(name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'Uria/W1/'+name))

def group(name, parent=None, tilt=0, stroke=0):
    children = nodes[name] = []
    groups.append(dict(name=name,uuid=uid(name),origin=(0,H,0),rotation=(0,0,tilt),visibility=True,export=True))
    (tree if not parent else nodes[parent]).append(dict(uuid=uid(name),children=children,isOpen=False))
    if stroke:
        travel[name] = stroke
    return name

def block(owner, part, tone, center, size, angles=ZERO):
    name = f'{part}_{len(cubes):03}'
    c, r = np.add(center,(0,H,0)), np.array(size)/2
    u = 4*(tone%4)
    faces = {f:dict(texture=tone//4,uv=[u+1,1,u+3,3]) for f in bb.FACES}
    cube = dict(type='cube',name=name,uuid=uid(name),origin=c.round(5).tolist(),rotation=angles,
                box_uv=False,autouv=0,shade=True,visibility=True,export=True,faces=faces)
    cube['from'], cube['to'] = (c-r).round(5).tolist(), (c+r).round(5).tolist()
    cubes.append(cube)
    nodes[owner].append(uid(name))

def span(owner, part, tone, p, q, width, depth, roll=0, overlap=.25):
    dx,dy,dz = np.subtract(q,p)
    yaw, pitch = -math.atan2(dz,math.hypot(dx,dy)), math.atan2(dy,dx)
    block(owner,part,tone,np.add(p,q)/2,(math.dist(p,q)+overlap,width,depth),
          (roll,math.degrees(yaw),math.degrees(pitch)))

root = group('Uria')
head = group('Raked_monolith',root,8)
rock = group('Impact',head)
block(rock,'Heart',glass,(-.4,0,0),(26,16.6,16.5))
block(rock,'Mantle',coal,(-1,.1,0),(24,18,14.8))
block(rock,'Wylk_bed',cobalt,(6,0,0),(13,16.8,16.8))
for s in (-1,1):
    block(rock,'Rake',basalt,(-9,8.64,s*3.9),(12.2,1.92,7.85),(s*3,0,-7))
    block(rock,'Cheek',basalt,(-7,.2,s*7.85),(13.7,15.7,1.53),(0,s*1.5,0))
    block(rock,'Fault',glass,(-9,-2,s*8.28),(9.5,9.6,1.1),(s*4,-s*3,19))
    for a,b,w,tone in [((-12,3),(-9,1.8),.45,cobalt),((-9,1.8),(-8,-.3),.51,lilac),
                       ((-8,-.3),(-5.4,-1.1),.72,cobalt),((-5.4,-1.1),(-3,-3),.49,indigo),
                       ((-8,-.3),(-8.3,-1.6),.37,lilac),((-8.3,-1.6),(-10.6,-4.7),.34,cobalt)]:
        span(rock,'Wylk',tone,(*a,s*(8.8+.08*w)),(*b,s*(8.54+.26*w)),w,.61,12*s)
    block(rock,'Shear',glass,(-7,5.9,s*8.2),(11,4.8,1.2),(s*6,-s*2,-12))
    block(rock,'Slate',basalt,(-6,s*8.42,0),(14,1.68,15.85),(0,0,-s*4))
    block(rock,'Vein',cobalt,(2,0,s*8.25),(3.6,16,.56),(0,0,12))
    block(rock,'Arris',basalt,(-13.2,.6,s*7.74),(3.3,15.7,2.25),(0,s*33,4))
    block(rock,'Bevel',basalt,(-13.2,s*7.9,0),(3.45,2.8,14.5),(0,0,-s*33))
block(rock,'Anvil',glass,(-13.5,0,0),(3.68,16.6,16.4))
# A broad sloping fault runs between two banks of stepped basalt. The seams
# sit just above the backing stone and below the working surfaces of the slabs.
for y,z,length,angle in [(2.08,-3.1,10.6,-19),(-2.59,3.53,8.44,-15)]:
    block(rock,'Seam',indigo,(-15.28,y,z),(.47,.56,length),(angle,0,0))
for x,y,z,h,w,twist,rake,lean,tone in [
    (-14.3,5.24,-4.22,5.93,7.33,-17,-7,9,basalt),(-14.36,6.23,3.3,4.7,9.11,-7,5,-7,glass),
    (-14.66,-1.15,-2.44,5.44,10.84,-20,-3,-5,basalt),(-14.04,1.18,5.1,5.58,5.72,-32,13,12,flint),
    (-14.33,-5.69,-3.73,4.22,8.44,6,-9,-6,glass),(-14.28,-5.19,3.35,4.89,8.92,-14,-8,6,basalt)]:
    block(rock,'Slab',tone,(x,y,z),(2.86,h,w),(twist,rake,lean))

# Five broad diagonal courses. The weft bends over and under continuous
# warp straps, so each visible crossing belongs to the ribbon itself.
def braid(owner, x0, count, s, radius, plane='side'):
    normal = np.eye(3)[{'side':2,'roof':1,'poll':0}[plane]]
    def knot(j,i,sign):
        a,b = x0+2.28*j, sign*(2*j+4*i-8)
        r = s*(radius + (0 if sign>0 else (.36 if j%2 else -.36)))
        return {'side':(a,b,r),'roof':(a,r,b),'poll':(r,b,a)}[plane]
    for sign in (1,-1):
        for i in range(-(count//2),5):
            a,b = max(0,-2*i),min(count,8-2*i)
            if b <= a:
                continue
            for j in range(a,b,b-a if sign>0 else 1):
                p,q = knot(j,i,sign),knot(b if sign>0 else j+1,i,sign)
                axis = studio.unit(np.subtract(q,p))
                width = studio.unit(np.cross(normal,axis))
                # Orient the broad face to the flank, crown or poll.
                right = studio.unit(np.cross([0,0,1],axis))
                roll = math.degrees(math.atan2(np.dot(width,np.cross(axis,right)),np.dot(width,right)))
                span(owner,'Warp' if sign>0 else 'Weft',bone if sign>0 else chalk,
                     p,q,1.63,.92,roll,.19)

poll = group('Poll',head)
braid(poll,-7.98,7,1,12.7,'poll')
braid(poll,1.72,5,1,9,'roof')
for s in (-1,1):
    braid(poll,1.72,5,s,8.49)
    block(poll,'Return',chalk,(12.6,0,s*8.27),(1.5,17.7,1.55))
    block(poll,'Return',bone,(12.54,s*8.54,0),(1.7,1.45,17.8))
    shell = group('Sun' if s>0 else 'Moon',head,stroke=9.12)
    braid(shell,-11.96,7,s,9)
    for t in (-1,1):
        block(shell,'Selvage',bone,(-4,t*8.51,s*(8.9 if t>0 else 8.16)),(16.5,1.21,1.6))
        block(poll,'Hock',chalk,(8.38,t*8.46,s*8.2),(9.3,1.35,1.56))
    # Recessed closure scales back the five staggered, diagonal strap ends.
    cuff = group('Mantle_R' if s>0 else 'Mantle_L',head,stroke=9.12)
    for y,x in [(-7.25,-12.17),(-3.81,-12.98),(0,-11.9),(3.74,-12.87),(7.14,-12.21)]:
        block(cuff,'Flute',chalk,(-12.57,y,s*8.89),(3.72,3.97,1.05),(s*8,0,6))
        block(shell,'Fold',ivory,(x,y,s*9.17),(3.94,1.71,1.02),(0,0,45))
        block(shell,'Return_fold',bone,(x+1.6,y+.14,s*9.01),(4.13,1.55,1.03),(0,0,-45))
    block(shell,'Keel',chalk,(-4,-9.1,s*6.7),(16.6,1.3,4.2))
    # The vanes slope down even after the head's 8 degree rake. The last
    # section tucks toward the midplane, inside the width of the binding.
    wing = group('Pinions_R' if s>0 else 'Pinions_L',head,stroke=1.16)
    for j,(x,y,end_x,end_y) in enumerate([
        (-4.9,-7.6,4.26,-17.79),(-1.8,-6.8,10.45,-19.98),
        (2.3,-5.9,12.98,-15.48),(6.08,-4.8,12.36,-11.49)]):
        def edge(t):
            return (x+(end_x-x)*t,y+(end_y-y)*t-2.81*t*(1-t),s*(8.64-.065*j-.69*t*t))
        for a,b,w,d,tone in [(0,.44,3.78,1.24,chalk),(.33,.69,2.83,1.18,bone),
                             (.58,.878,1.72,.96,bone),(.79,1,.69,.65,ivory)]:
            span(wing,'Pinion',tone,edge(a),edge(b),w,d,(12+15*a)*s,.38)
        ridge = np.array([-.38,-.19,.73*s])
        span(wing,'Quill',ivory,edge(.02)+ridge,edge(.61)+ridge,1.28,.51,s*13,.22)
        span(wing,'Edge',ivory,edge(.56)+ridge*.87,edge(.87)+ridge*.48,.71,.48,23*s,.23)

crown = group('Crown',head,stroke=9.12)
braid(crown,-11.96,7,1,9.32,'roof')
for x,y,w,d,tone,angle in [(-4,9.68,12,12,ash,45),(-4,10.04,10.9,10.9,bone,45),
                            (-4,10.25,3.1,18,chalk,0),(-5.04,10.52,18.98,3,ivory,0),
                            (-4,10.72,5.8,5.8,ash,45),(-4,11.05,4.6,4.6,bone,45),
                            (-4,11.44,2.55,2.55,ivory,45)]:
    block(crown,'Relief',tone,(x,y,0),(w,.88,d),(0,angle,0))
for s in (-1,1):
    block(crown,'Votive',ivory,(-4,10.72,s*5.95),(1.5,.8,5.5))
    for t in (-1,1):
        block(crown,'Chevron',bone,(-4+4.6*t,10.27,4.6*s),(7.8,1.05,1.38),(0,45*s*t,0))
    block(crown,'Brow',chalk,(-11.15,9.93,s*4.25),(3.55,1.21,9.13),(0,-15*s,-5))
    block(crown,'Arch',ivory,(-9.42,10.58,s*4.45),(8.91,.72,1.11),(0,39*s,0))
    for z,x in [(3.1,-12.72),(6.43,-12.07)]:
        block(crown,'Crown_fold',bone,(x,10.02,s*z),(3.82,1.04,1.61),(0,45*s,0))

haft = group('Haft',root)
for y,w,h,tone in [(17,2.65,28,glass),(9.8,2.88,8,basalt),(14.4,3.3,1.25,coal),
                   (19.35,3.33,8.55,glass),(24,4,1.4,basalt),(26.9,4.75,4.5,glass),
                   (30.8,6.6,5.4,coal),(5.4,3.8,1.2,glass),(3,5.2,4.1,glass),(1,3.9,2,basalt)]:
    block(haft,'Haft',tone,(0,y-H,0),(w,h,w))
for s in (-1,1):
    for t in (-1,1):
        block(haft,'Pommel',basalt,(s*1.87,2.92-H,t*1.87),(2.75,3.18,2.65),(12*t,45,-s*14))
        span(haft,'Socket',basalt,(0,-14,s*2),(t*5,-9,s*2.58),2.42,1.83,s*14)
    for y in (6.42,13.1,15.8,22.25):
        block(haft,'Cinch',glass if y<14 else basalt,(0,y-H,s*(1.49 if y<14 else 1.71)),
              (3.16 if y<14 else 3.6,.74,.44),(0,0,-s*13))
    block(haft,'Bolster',basalt,(0,-15.61,s*2.19),(2.86,4,1.16),(s*17,0,0))
    span(haft,'Claw',basalt,(s*2,-11,1),(s*6.7,-14.8,1.2),1.3,2.4,29*s)
    for a,b,w,d,tone in [(1.4,6,3.6,4.1,glass),(5,8.9,2.2,2.7,basalt),(8.2,11.7,1.2,1.77,glass),(11.4,13,.59,.8,basalt)]:
        span(haft,'Talon',tone,(a*s,-9-a*.68,0),(b*s,-9-b*.68,0),w,d,24*s)
    span(haft,'Spur',coal,(s*3,-12,0),(s*5.6,-18,0),1.52,2.42,s*31)
    span(haft,'Barb',basalt,(s*5.35,-17.2,0),(s*6,-19.75,0),.68,1.1,s*31)
    block(haft,'Throat',flint,(0,-12,s*3.25),(2.15,2.15,.76),(0,0,45))
    block(haft,'Inlay',lilac,(0,-12,s*3.61),(1.1,1.1,.55),(0,0,45))

def pose(name, state):
    tracks = {}
    for part,distance in travel.items():
        inset = (1 if part=='Mantle_L' else -1) if part.startswith('Mantle') else 0
        point = dict(x=str(distance*state),y='0',z=str(2*inset*state))
        key = dict(channel='position',time=0,data_points=[point],interpolation='linear',uuid=uid(name+part))
        tracks[uid(part)] = dict(type='bone',name=part,keyframes=[key])
    return dict(name=name,uuid=uid(name),length=1,loop='hold',snapping=24,animators=tracks)

def swatch(n,name,tones):
    im = Image.new('RGB',(16,16))
    for j,rgb in enumerate(tones.split()):
        im.paste('#'+rgb,(4*j,0,4*j+4,16))
    buf = io.BytesIO()
    im.save(buf,'PNG')
    return dict(name=name+'.png',uuid=uid(name),id=str(n),internal=True,mode='bitmap',visible=True,
                width=16,height=16,uv_width=16,uv_height=16,source='data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode())

def export():
    model = dict(meta=dict(format_version='5.0',model_format='free',box_uv=False),name='Blazing Uria • 炽光锤乌列尔 W1.1',
                 model_identifier='zohshia_hammer_w1',resolution=dict(width=16,height=16),elements=cubes,groups=groups,
                 outliner=tree,textures=[swatch(i,*item) for i,item in enumerate(palette.items())],
                 animations=[pose(CLOSED,0),pose(OPEN,1)])
    MODEL.write_text(json.dumps(model,ensure_ascii=False,separators=(',',':')),encoding='utf8')
    return bb.BBScene(MODEL)

# Orthographic proofs from the saved model. Only flat color, diffuse light and cast shadows.
def render(scene, clip, w, h, yaw=0, pitch=0, roll=0, focus=None):
    raw,_ = scene.collect_quads(clip)
    turn = bb.matrix_zyx(pitch,0,roll) @ bb.matrix_zyx(0,yaw,0)
    quads = [(v@turn.T,np.add(uv,[0,4*i]),i) for v,uv,i in raw]
    view = studio.camera([0,0,1],quads,w,h,1.09)
    if focus:
        x,y,z,scale = focus
        m = np.diag([scale,-scale,1])
        view = (m,[w/2,h/2,0]-np.array([x,y,z])@turn.T@m)
    mask,data = studio.raster(quads,view,w,h)
    p,n = data[:,:3],data[:,11:]
    # The temporary V offset encodes the material index for the flat raster pass.
    base = np.stack([tex['arr'][1,:,:3] for tex in scene.textures])
    rgb = base[data[:,4].astype(int)//4,data[:,3].astype(int)]
    light = studio.unit(np.array([.44,.74,.67]))
    key = studio.dot(n,light)*(.08+.92*studio.visibility(quads,p,n,light))
    rim = studio.dot(n,studio.unit(np.array([-.87,.48,-.32])))
    fill = studio.dot(n,studio.unit(np.array([-.81,.25,.47])))
    fill *= .2+.8*studio.visibility(quads,p,n,[-.81,.25,.47])
    shade = .33+.07*n[:,1:2]+.15*n[:,2:]+.44*key+.24*fill+.16*rim
    shade[(data[:,4]>=4)&(data[:,4]<8)] *= 1.18
    shade[data[:,4] >= 8] = .97
    y,x = np.ogrid[-1:1:h*1j,-1:1:w*1j]
    field = np.exp(-1.3*(x*x+(y+.09)**2))
    paper = ([41,48,67]+field[...,None]*[51,57,64]).astype('uint8')
    paper[mask] = np.clip(rgb*shade+key**4*18+rim**3*[41,51,64]+fill**4*[19,25,38],0,255)
    return Image.fromarray(paper)

def sheet(scene):
    page = Image.new('RGB',(2760,1800),'#121724')
    draw = ImageDraw.Draw(page)
    def label(x,y,words,size,ink='#f1f0ea',face='Avenir Next',index=2,anchor='lm'):
        font = ImageFont.truetype('/System/Library/Fonts/'+face+'.ttc',size,index)
        draw.text((x,y),words,fill=ink,font=font,anchor=anchor)
    accent = '#b4c6fe'
    label(53,50,'11     /     Z O H   S H I A       •       H A M M E R',24,accent)
    label(49,116,'Blazing Uria',75,'#f5f3ec','Supplemental/Baskerville',0)
    label(2707,54,'炽光锤乌列尔',36,'#f5f3ec','Hiragino Sans GB',0,'rm')
    label(2707,121,'W1.1      /      SILHOUETTE   STUDY',25,accent,anchor='rm')
    draw.line((54,172,2706,172),fill='#5e6982',width=2)
    for i,(x,y,w,h,title,clip,angles) in enumerate([
        (54,202,1240,1470,'Charged    /    Retracted shell',OPEN,(32,10,11)),
        (1320,202,680,764,'Dormant    /    Side    +Z',CLOSED,()),
        (2026,202,680,764,'Dormant    /    Rear    −Z',CLOSED,(180,)),
        (1320,1070,680,602,'Charged    /    Impact    −X',OPEN,(90,0,0,(0,H-1,0,30))),
        (2026,1070,680,602,'Dormant    /    Crown    +Y',CLOSED,(0,90,0,None))]):
        proof = render(scene,clip,w*3//2,h*3//2,*angles)
        page.paste(proof.resize((w,h),Image.Resampling.LANCZOS),(x,y))
        label(x,y+h+44,f'0{i+1}',25,accent,'Menlo',0)
        label(x+62,y+h+44,title,29)
    page.save(SHEET)

if __name__ == '__main__':
    sheet(export())
