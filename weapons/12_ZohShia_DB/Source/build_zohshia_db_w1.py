#!/usr/bin/env python3
"""Blazing Liel • W1. Run /usr/bin/python3 -B Source/build_zohshia_db_w1.py"""
import base64, io, json, sys, uuid
from pathlib import Path
from math import sin, cos, atan2, pi, hypot
import numpy as np
from PIL import Image, ImageDraw, ImageFont
BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / '_inputs'))
from preview_bbmodel_fast import BBScene, FACES, matrix_zyx as rot, rasterize_scene

# Matte face swatches. No lighting, emission or surface detail baked into the atlas.
chalk, bone, pearl, slate, dusk, glass, coal, flint, edge, ice, lilac, wine = range(12)
colors = 'fffdf1 e8e6dd c4c4d3 9294b0 565875 0c0a12 191723 302d40 514d64 e6e2ff b8abed 791f38'.split()
atlas = Image.new('RGB', (64,64))
for i,c in enumerate(colors):
    x,y = i%4*16,i//4*16
    atlas.paste('#'+c, (x,y,x+16,y+16))
buf = io.BytesIO()
atlas.save(buf,'PNG')
def uid(s): return str(uuid.uuid5(uuid.NAMESPACE_URL, 'BlazingLiel/W1/'+s))
def vec(a): return np.round(a,5).tolist()
def unit(a): return a/np.linalg.norm(a)
def euler(m):
    return np.degrees([atan2(m[2,1],m[2,2]), atan2(-m[2,0],hypot(*m[:2,0])), atan2(m[1,0],m[0,0])])

elements, groups, tree = [], [], []
def group(name,y,parent,x=0):
    groups.append(dict(uuid=uid(name),name=name,origin=[offset+x,y,0],rotation=[0,0,0],export=True,visibility=True))
    node = dict(uuid=uid(name),children=[],isOpen=False)
    parent.append(node)
    return node['children']

def box(label,p,d,mat,angles=(0,0,0),faces=None):
    key = uid(f'{side}/{label}/{len(elements)}')
    center,half = np.array(p)+[offset,0,0],np.array(d)/2
    uv = {}
    for face in FACES:
        k = (faces or {}).get(face,mat)
        x,y = k%4*16+3,k//4*16+3
        uv[face] = dict(uv=[x,y,x+10,y+10],texture=0)
    elements.append({'name':label,'uuid':key,'type':'cube','from':vec(center-half),'to':vec(center+half),
        'origin':vec(center),'rotation':vec(angles),'faces':uv,'box_uv':False,'autouv':0,'visibility':True})
    part.append(key)

def span(label,a,b,w,t,mat,normal=(0,0,1),lap=.12,faces=None):
    a,b = np.array(a),np.array(b)
    y = unit(b-a)
    x = unit(np.cross(y,normal))
    box(label,(a+b)/2,(w,np.linalg.norm(b-a)+lap,t),mat,euler(np.column_stack((x,y,np.cross(x,y)))),faces)

def plume(name,points,widths,depth,mat,s=1,f=1):
    pts = np.array(points)*[s,1,f]
    for a,b,w in zip(pts,pts[1:],widths):
        span(name,a,b,w,min(depth,w+.08),mat,(0,0,f),min(.19,w*.31),{'south':chalk if mat==bone else mat,'north':pearl})

for side,offset in [('right',5.5),('left',-5.5)]:
    R = side=='right'
    root = group('blade_'+side+'_root',4.25,tree)
    part = group(side+'_bound_hilt',4,root)
    box('tang',(0,4.35,0),(1.05,6.55,1.09),coal if R else slate,(0,0,0))
    for j in range(8):
        box('overwrap',(0,1.94+.68*j,0),(1.22,.59,1.21 if R else 1.26),dusk if R else bone,(0,0,17 if R else -17),
            {'up':pearl if not R else slate,'down':slate if not R else coal})
    for y in [1.49,7.05]:
        box('ferrule',(0,y,0),(1.34,.44,1.33),pearl,(0,45,0))
    box('pommel',(0,.88,0),(1.25,1.25,1.15),bone,(0,0,45))
    for f in [-1,1]:
        box('pommel inset',(0,.89,.55*f),(.63,.63,.26),flint,(0,0,45))
        box('seal',(0,.89,.68*f),(.33,.33,.26),lilac if R else wine,(0,0,45))

    # A double-sided lancet setting recessed between raised ivory lips.
    part = group(side+'_reliquary',8.55,root)
    box('socket',(0,8.65,0),(2.05,2.05,1.84),glass,(0,0,45))
    box('shoulder',(0,9.62,0),(1.85,1.48,1.49),coal,(0,45,0))
    for f in [-1,1]:
        box('bezel',(0,8.58,.95*f),(1.57,1.57,.41),flint,(0,0,45))
        box('well',(0,8.58,1.09*f),(1.32,1.32,.34),glass,(0,0,45))
        box('crystal heart',(0,8.58,1.24*f),(.81,.81,.33),lilac,(0,0,45))
        for s in [-1,1]:
            span('crystal facet',(0,7.81,1.26*f),(.22*s,8.59,1.35*f),.32,.26,lilac if s==f else slate)
            span('crystal facet',(.22*s,8.59,1.35*f),(0,9.38,1.26*f),.32,.27,ice if s==f else lilac)
            plume('ogive',[(0,7.12,1.1),(.99,8.42,1.43),(.76,9.42,1.31),(.27,10.42,.87)],
                  [.39,.46,.26],.41,bone,s,f)

    if R:
        # Broad folded primaries, shorter inner vanes and paired arches over the hand.
        for s in [-1,1]:
            part = group('dove_'+('east' if s==1 else 'west'),8.8,root)
            plume('mantle',[(.51,10.3,0),(1.58,9.15,0),(2.69,7.37,0),(3.51,5.24,0),
                  (3.97,3.28,-.10),(4.28,1.68,-.08),(4.61,.88,-.09)],[1.16,1.51,1.4,1.02,.63,.32],1.38,pearl,s)
            for f in [-1,1]:
                plume('primary',[(.55,10.95,.21),(1.57,9.21,.58),(2.86,7.47,.8),(3.47,5.26,.77),
                      (4.06,3.61,.52),(4.60,2.58,.27)],[.44,1.0,1.04,.81,.41],.62,bone,s,f)
                plume('secondary',[(.8,9.18,.96),(1.85,8.1,1.25),(2.65,6.64,1.32),
                      (3.29,5.26,1.17),(4.07,4.34,.74)],[.69,.89,.68,.41],.55,pearl,s,f)
                plume('vault',[(.24,9.96,1.04),(1.59,8.49,1.58),(2.01,6.97,1.69),
                      (2.14,5.12,1.56),(2.92,3.46,1.07),(4.21,2.08,.13)],[.37,.65,.61,.51,.37],.42,bone,s,f)
                plume('return',[(.22,7.28,1.21),(1.66,8.08,1.6),(2.33,8.59,.83)],
                      [.44,.29],.4,bone,s,f)
        part = group('lance_axis',9.5,root)
        for y,h,w in [(9.7,2.4,1.32),(11.9,3.7,.65),(15.4,7,.41),(22.25,7.6,.34),(29.75,6.9,.28)]:
            box('keel',(0,y+h/2,0),(w,h,w),slate if w<1 else pearl,(0,45,0))
        for s in [-1,1]:
            part = group('helix_'+('dawn' if s==1 else 'vesper'),10,root)
            def ribbon(u):
                phase = .22+2*pi*(2.59*u-.53*u*u)
                radius = 1.14-.56*u-.31*u**8
                return np.array([s*radius*cos(phase),10+26.5*u,s*radius*sin(phase)])
            for j in range(36):
                u = (j+.5)/36
                a,b = ribbon(j/36),ribbon((j+1)/36)
                span('twisted ivory',a,b,1.11-.64*u,.56-.26*u,bone if s==1 else pearl,
                     (a+b)*[1,0,1],.083-.042*u,{'south':chalk if s==1 else bone,'north':slate,'east':pearl})
            end = ribbon(1)*[s,1,1]
            if s==1:
                plume('flame',[end,(.29,37.9,.07),(.34,39.6,-.21),(.03,41.2,-.24),
                      (-.2,42.53,-.1),(.13,43.49,-.18)],[.46,.42,.38,.34,.26],.39,bone)
            else:
                plume('tongue',[end,(.31,37.4,-.08),(.335,38.53,.14),(.37,39.72,.25),(.29,40.48,.26)],
                      [.42,.46,.35,.25],.33,pearl,s)
    else:
        cross = group('seraph_crossguard',8.62,root)
        for s,wing in [(-1,'west'),(1,'east')]:
            part = group('quillon_'+wing,8.6,cross,1.14*s)
            plume('wing bone',[(.52,7.95,0),(1.84,8.76,0),(3.07,9.8,0),(3.98,11.21,0),
                  (4.86,12.39,-.04)],[1.37,1.4,.98,.42],1.15,pearl,s)
            for f in [-1,1]:
                plume('rising quillon',[(.27,7.24,1.09),(1.82,8.49,1.32),(3.16,9.79,.81),
                      (4.02,11.29,.44),(4.92,12.52,0)],[.51,.91,.71,.36],.56,bone,s,f)
                plume('pinion',[(1.23,8.29,1.03),(2.33,9.77,1.05),(2.75,11.24,.77),
                      (3.29,12.01,.5)],[.89,.79,.37],.49,pearl,s,f)
            part = group('spur_'+wing,8.62,cross,1.14*s)
            for f in [-1,1]:
                plume('counterwing',[(.32,10.57,.75),(1.29,9.43,1.16),(2.33,8.39,1.03),
                      (3.57,7.33,.76),(4.48,6.89,.27)],[.35,.69,.61,.3],.45,bone,s,f)
        part = group('volcanic_obsidian',9.65,root)
        # Paired bevel planes converge on a raised spine. A long black fuller stays quiet.
        stations = [(9.35,1.0),(11.6,1.21),(14,1.15),(21,1.0),(26.5,.83),(28.8,.63),(30.92,.175),(31.28,.13)]
        for i,((a,w),(b,v)) in enumerate(zip(stations,stations[1:])):
            h,m = b-a,(b+a)/2
            d = [.92,.91,.84,.77,.63,.45,.28][i]
            box('black glass',(0,m,0),(max(.26,2*v-.32),h+.066,d*.83 if i<6 else .25),glass)
            if i==6: continue
            box('arris',(0,m,0),(d*.89,h+.1,d*.89),edge,(0,45,0),{'south':flint,'north':flint})
            for s in [-1,1]:
                span('knapped edge',(s*(w-.16),a,0),(s*(v-.16),b,0),.32,d*.57,coal,lap=.08)
                for f in [-1,1]:
                    span('long bevel',(s*(w-.33),a,f*d*.26),(s*max(.02,v-.33),b-(.68 if i==5 else 0),f*d*.26),
                         .52 if i<4 else .32,.26,glass,(s*.58,0,f),.07,{'south':flint if s==f else coal})
        for s in [-1,1]:
            for f in [-1,1]:
                plume('thorn',[(s*.09,10,.54),(s*.64,11.41,.61),(s*.96,12.88,.38)],
                      [.39,.25],.31,edge,1,f)

def pose(name,fold):
    tracks = {}
    for side,x in [('left',5.5),('right',-5.5)]:
        n = 'blade_'+side+'_root'
        p = [x,-.035 if side=='left' else 0,.09 if side=='left' else 0] if fold else [0,0,0]
        k = dict(channel='position',time=0,interpolation='step',uuid=uid(name+n),data_points=[dict(zip('xyz',map(str,p)))])
        tracks[uid(n)] = dict(name=n,type='bone',keyframes=[k])
    # Rest the opposing vanes along the lance and basket when the axes coincide.
    for s,wing in [(-1,'west'),(1,'east')]:
        for n,angle in [('quillon_'+wing,37),('spur_'+wing,-29)]:
            key = dict(channel='rotation',time=0,interpolation='step',uuid=uid(name+n),
                       data_points=[dict(x='0',y='0',z=str(s*angle if fold else 0))])
            tracks[uid(n)] = dict(name=n,type='bone',keyframes=[key])
    return dict(name=name,uuid=uid(name),loop='hold',length=1,animators=tracks)

tex = dict(name='W1_matte.png',uuid=uid('palette'),id='0',width=64,height=64,uv_width=64,uv_height=64,
           internal=True,saved=False,source='data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode())
bb = dict(meta=dict(format_version='5.0',model_format='free',box_uv=False),name='ZohShia_DB_W1',
          resolution=dict(width=64,height=64),elements=elements,groups=groups,outliner=tree,textures=[tex],
          animations=[pose('dual_wield',False),pose('combined_sheathed',True)])
path = BASE/'Model/ZohShia_DB_W1.bbmodel'
path.write_text(json.dumps(bb,separators=(',',':')))
print(len(elements),'cubes',len(groups),'groups')

# Read the actual export for the plate. Orthographic cameras share a studio key.
scene = BBScene(path)
dual,combined = [scene.collect_quads(n)[0] for n in ('dual_wield','combined_sheathed')]
L = [q for q in dual if q[0][:,0].mean()<0]
R = [q for q in dual if q[0][:,0].mean()>0]
def turn(q,xyz):
    m = rot(*xyz)
    return [(v@m.T,uv,k) for v,uv,k in q]

W,H = 3600,2440
sheet = Image.new('RGB',(W,H),'#1d202b')
draw = ImageDraw.Draw(sheet)
def label(x,y,s,size=28,font='Avenir Next',index=5,color='#e4e2ed',anchor='lm'):
    face = ImageFont.truetype('/System/Library/Fonts/'+font+'.ttc',size,index=index)
    draw.text((x,y),s,fill=color,font=face,anchor=anchor)
def shot(frame,q,angle=(0,0,0),window=None,margin=1.06):
    x,y,w,h = frame
    view = turn(q,angle)
    pts = np.vstack([v for v,_,_ in view])
    if window:
        cx,cy,span = window
        pts = np.array([[cx-span/2,cy,0],[cx+span/2,cy,0]])
        margin = 1
    # Key out the empty background only. All silhouettes are depth-tested cube faces.
    img = rasterize_scene(scene,view,pts,dict(res=(w*2,h*2),margin=margin),(0,255,0))
    a = np.asarray(img)
    mask = (a[:,:,1]==255)&(a[:,:,0]==0)
    yy,xx = np.ogrid[-1:1:2*h*1j,-1:1:2*w*1j]
    field = np.exp(-.88*xx*xx-.62*yy*yy)
    out = np.clip(a*1.18,0,255).astype('uint8')
    out[mask] = (field[mask,None]*[43,45,50]+[46,50,64]).astype('uint8')
    sheet.paste(Image.fromarray(out).resize((w,h),Image.Resampling.LANCZOS),(x,y))

label(60,74,'Blazing Liel',83,'Supplemental/Baskerville',0,'#faf6ed')
label(526,80,'炽光双剑耶利亚',37,'Hiragino Sans GB',0,'#c3bedc')
label(3536,79,'12    /    ZOH SHIA     +     DUAL BLADES                         W1     /     SILHOUETTE STUDY',31,'Avenir Next',2,anchor='rm')
def panel(x,w,n,caption,top=145):
    draw.line((x,top,x+w,top),fill='#827e98',width=2)
    label(x+10,top+40,n,25,'Menlo',0,'#b7aedc')
    label(x+82,top+40,caption,28,'Avenir Next',2)
for x,w,n,title in [(56,1140,'01','DUAL WIELD    /    3⁄4'),(1214,670,'02','FRONT    +Z'),
                    (1902,670,'03','REAR    −Z'),(2590,422,'04','EDGE    +X'),(3030,514,'05','SHEATHED')]:
    panel(x,w,n,title)
shot((56,222,1140,1270),dual,(-10,-32,-24))
shot((1214,222,670,1270),dual)
shot((1902,222,670,1270),dual,(0,180,0))
shot((2590,222,422,1270),[(v+[-3.3,0,0],uv,k) for v,uv,k in turn(L,(0,90,0))]+[(v+[3.3,0,0],uv,k) for v,uv,k in turn(R,(0,90,0))])
shot((3030,222,514,1270),combined,(-5,15,-169))
panel(56,944,'06','DOVE WINGS    /    BASKET',1526)
panel(1018,1564,'07','DOUBLE HELIX    /    SPLIT FLAME    /    OBSIDIAN RIDGE',1526)
panel(2600,944,'08','OBSIDIAN    /    CROSSGUARD',1526)
shot((56,1603,944,754),R,(-8,-18,0),(5.2,5.68,15.15))
shot((1018,1603,1564,275),R,(0,0,-90),(20,-5.5,19.1))
shot((1018,1892,1564,221),R,(0,-19,-90),(35.36,-5.2,17.8))
shot((1018,2127,1564,230),L,(0,-13,-90),(21.3,5.35,21.7))
shot((2600,1603,944,754),L,(6,16,0),(-5.27,9.98,12.9))
label(60,2401,'ALABASTER BONE     /     VOLCANIC OBSIDIAN',23,'Avenir Next',5,'#bdbbd0')
label(3540,2401,f'{len(elements)} CUBES      •      2 POSES      •      BLOCKBENCH FREE',23,'Avenir Next',5,'#bdbbd0','rm')
sheet.save(BASE/'Preview/w1_silhouette_sheet.png')
