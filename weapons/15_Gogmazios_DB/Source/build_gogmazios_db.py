"""Eternal Cusp • Free 5.0 • run with /usr/bin/python3 -B Source/build_gogmazios_db.py"""
import base64, io, json, math, sys, uuid
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '_inputs'))
import deai_mc_tex as ink
import preview_pbr as pbr
import preview_bbmodel_fast as fast

MODEL = ROOT/'Model/Gogmazios_DB_V2.bbmodel'
TEX, PRE = ROOT/'Textures', ROOT/'Preview'
O = (0, 0, 0)
L, R = 'blade_left_root', 'blade_right_root'
offset = {L:-6.25, R:6.25}
bones, cubes, tree, faces, fx = [], [], {}, {}, {}

def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'eternal-cusp/'+key))

def bone(name, pivot, parent=None, roll=0):
    bones.append(dict(name=name, uuid=uid(name), origin=pivot, rotation=[0,0,roll], export=True))
    tree[name] = dict(uuid=uid(name), children=[], isOpen=False)
    if parent:
        tree[parent]['children'].append(tree[name])
    return name

def block(name, mat, x,y,z, w,h,d, angle=0, owner=None):
    group = owner or root
    center = np.array([x+offset[root], y, z])
    size = np.array([w,h,d])
    if group in fx:  # Fold the lit surfaces and wisps into the stone for Edit.
        pivot = fx[group][0]
        center = pivot + (center-pivot)/32
        size = size/32
    i = len(cubes)
    title = f'{name} {i+1:03}'
    box = dict(type='cube', name=title, uuid=uid(title), origin=center.tolist(), rotation=[0,0,angle],
               faces={}, box_uv=False, autouv=0, visibility=True, export=True, shade=True)
    box['from'], box['to'] = (center-size/2).tolist(), (center+size/2).tolist()
    tree[group]['children'].append(box['uuid'])
    cubes.append(box)
    for side,(u,v) in zip(fast.FACES, [(d,h)]*2+[(w,d)]*2+[(w,h)]*2):
        faces[i,side] = (mat, max(1,int(u*4+.5)), max(1,int(v*4+.5)), group in fx)

def bar(name, mat, x,y, angle, start,end, width, depth, z=0):
    a = math.radians(angle)
    m = (start+end)/2
    block(name,mat,x+m*math.cos(a),y+m*math.sin(a),z,abs(end-start),width,depth,angle)

# Two wrapped handles. The bottom eye lies across X, the first free link across Z.
for root,side,roll in [(L,'L',15),(R,'R',-15)]:
    X = offset[root]
    bone(root, [X,5,0], roll=roll)
    block('Tang','black',0,5,0,1.22,8,1.22)
    for i in range(10):
        block('Cross wrap','wrap',0,1.625+i*.75,0,1.5,.7,1.5)
    for y in (1.05,8.95):
        block('Ferrule','iron',0,y,0,1.9,.4,1.9)
        block('Gilt wire','gold',0,y+(.29 if y>5 else -.29),0,2,.2,2)
    block('Bell','black',0,.41,0,2.1,.68,2.1)
    block('Foot','iron',0,.08,0,1.62,.25,1.62)
    for s in (-1,1):
        block('Square bail','black',s*.56,-.46,0,.27,1.1,.32)
        block('Pommel seal','gold',0,.45,s*1.08,.55,.55,.2,45)
    block('Bail pin','black',0,-1,0,1.38,.25,.3)
    parent = root
    for j in range(4):
        y = -.5-1.2*j
        parent = bone(f'{side}_link_{j+1}', [X,y,0], parent, -roll if j==0 else 0)
        a,b = j%2, 1-j%2
        for s in (-1,1):
            block('Cheek','chain',s*.5*a,y-.875,s*.5*b,.25,1.5,.25,owner=parent)
            block('Crown','chain',0,y-.875+s*.875,0,.25+a,.25,.25+b,owner=parent)

# Left • a long blue ground, a thick spine and three progressively thinner grinds.
root = L
block('Belly','indigo',.25,17.875,0,3.5,16.75,1.86)
block('Tablet','script',.25,18.25,0,2.75,15.5,2)
block('Back','indigo',2.13,18.65,0,.88,16.7,1.69)
block('Back flute','midnight',2.52,18.5,0,.35,16.25,1.17)
block('Hollow grind','blue',-1.61,17.9,0,1.15,15.95,1.49)
block('Bevel','blue',-2.27,17.9,0,.68,15.68,.91)
block('Cutting lip','ice',-2.65,17.75,0,.31,15.83,.38)
block('Sloping crown','indigo',.84,26.05,0,3.32,1.9,1.79,22.5)
block('Spine cap','midnight',2.18,27.12,0,.68,1.13,1.48)
block('Chisel','blue',.01,26.49,0,5.42,.79,1.36,22.5)
block('Honed clip','ice',-.115,26.82,0,5.48,.28,.72,22.5)
for s in (-1,1):
    for x in (-1.4,1.9):
        block('Engraving gutter','black',x,18.25,s*.95,.35,15.76,.38)
        block('Burnished rail','iron',x,18.25,s*1.14,.24,15.28,.18)
    block('Keystone','black',.25,10.0,s*.91,2.92,.68,.62)
    block('Cross pattée','gold',.25,9.81,s*1.25,.8,.8,.24,45)
    block('Seal heart','black',.25,9.81,s*1.39,.4,.4,.16,45)
block('Gorget','iron',0,9.65,0,4.5,.77,2.24)
block('Quillon','midnight',2.02,9.49,0,2.25,.9,1.68,-30)
block('Quillon beak','blue',3.01,8.88,0,1.24,.52,.83,-45)
block('Heel','indigo',-1.98,10.23,0,2.47,1.62,1.82,30)
block('Swept knuckle','midnight',-2.99,8.19,0,1.36,4.2,1.36,-15)
block('Hook belly','indigo',-3.48,5.61,0,1.08,2.7,1.1)
block('Hook bill','blue',-3.22,3.68,0,.8,2.2,.78,22.5)
block('Hook sting','ice',-2.68,2.57,0,.42,1.17,.46,30)
for s in (-1,1):
    block('Hook plate','iron',-2.35,9.43,s*.88,1.39,1.39,.5,45)
    block('Hook stud','gold',-2.35,9.43,s*1.18,.56,.56,.2)
    block('Tendon','blue',-3.16,7.58,s*.69,.54,3.25,.28,-15)

# Right • a bowed rack. Each binding passes in front of and behind the stone.
root = R
block('Socket','black',0,9.62,0,3.52,.92,2.51)
block('Lower jaw','iron',0,9.78,0,4.25,1.03,2.05)
block('Pitch tenon','midnight',0,17.4,0,2.75,15.13,1.45)
block('Pitch heart','vein',0,17.375,0,3.5,13.75,1.625)
block('Upper jaw','iron',0,24.96,0,3.36,1.11,2.4)
for s in (-1,1):
    block('Crown arch','black',s*1.96,24.05,0,1,3.03,1.43,s*45)
    block('Root arch','black',s*1.95,10.54,0,.96,2.99,1.41,-s*45)
    block('High bow','iron',s*3.04,21.43+s*.81,0,.91,4.5,1.32,s*15)
    block('Low bow','iron',s*3.04,13.24+s*.81,0,.91,4.44,1.32,-s*15)
    block('Side rail','black',s*3.43,17.17+s*.91,0,.86,4.31,1.52)
    block('Hammered boss','iron',0,9.32,s*1.39,1.43,1.42,.43,45)
    block('Jaw pin','gold',0,9.32,s*1.65,.7,.7,.21)
    block('High cramp','black',0,25,s*1.15,1.83,1.19,.5)
    block('Sun rivet','gold',0,25,s*1.48,.71,.71,.25,45)
for j,(x,y) in enumerate([(2.63,11.51),(3.4,15.25),(3.4,19.1),(2.68,22.82)]):
    for s in (-1,1):
        X,Y = s*x,y+s*x*math.tan(math.radians(15))
        block('Staple','black',X,Y,0,1.13,1.29,4.21)
        block('Rib','iron',0,y,s*1.72,2*x/.966+.4,.88,.73,15)
        for z in (-1,1):
            block('Anchor','iron',X,Y,z*2.12,1.26,1.23,.38)
            block('Rivet','gold' if (j+s)%3==0 else 'steel',X,Y,z*2.37,.59,.59,.22)
    if j in (0,2):
        block('Side fang','iron',-x-.48,y-x*.268,0,1.52,.81,1.12,30)

# Seven square-forged, tapering teeth. The flank pair sits on the opposite rail.
for j,(x,y,angle,sign,length) in enumerate([
        (2.63,12.21,-15,1,3.8),(3.4,16.16,0,1,4.65),(3.4,20.01,15,1,5.45),
        (2.68,23.54,30,1,5.9),(.05,25,0,1,4),(-3.4,14.34,-15,-1,3.72),(-2.68,22.1,-45,-1,4.44)]):
    for a,b,t,mat in [(.06,.32,1.22,'black'),(.26,.61,.87,'iron'),(.54,.84,.56,'iron'),(.78,1,.29,'steel')]:
        if j==4:
            block('Crown thorn',mat,x,y+length*(a+b)/2,0,t,(b-a)*length,t)
        else:
            bar('Impaler',mat,x,y,angle,sign*length*a,sign*length*b,t,t*.97)

# The lit skins stand 0.11 BB clear of the two broad faces.
for root,tag,x,y,w,h,depth in [(L,'script',.25,18.25,2.75,15.5,1),(R,'vein',0,17.375,3.5,13.75,.8125)]:
    anchor = np.array([offset[root]+x,y,0])
    bank = bone('ignite_'+tag,anchor.tolist(),root)
    fx[bank] = anchor,-1,0
    for s in (-1,1):
        block('Incandescence',tag,x,y,s*(depth+.235),w,h,.25,owner=bank)
    for j,(sign,Y) in enumerate([(-1,12.1),(1,15.6),(-1,20.2),(1,23.1)]):
        bank = bone(tag+'_wisp_'+str(j+1),anchor.tolist(),root)
        fx[bank] = anchor,(j*6+3*(root==R))%24,sign
        X,Z = (sign*3.38,.18) if root==L else (sign*3.17,3.02*(-1 if j==1 else 1))
        b = [1,.68,1.17,.83][j]
        block('Flare','red',X,Y,Z,.62,1.58*b,.55,owner=bank)
        block('Tongue','fire',X+sign*.24,Y+.63*b,Z,.49,1.31*b,.49,owner=bank)
        block('Spark','fire',X+sign*.45,Y+1.56*b,Z,.32,.72*b,.34,owner=bank)
        block('Cinder','red',X-sign*.21,Y+2.28*b,Z,.32,.45,.31,owner=bank)

# Pigments. Cold hammer facets, oily indigo strata and warm cuts through the oxide.
for name,ramp in {
    'black':'0f101b 181a25 212432 30323e 444653 696570 a19892',
    'iron':'13141e 1e202a 2d303c 414552 5a606e 818996 b7bfbe',
    'chain':'10101b 171924 222532 323544 474957 666471 908c91',
    'steel':'20222d 303442 444956 565e6d 778292 97a3ae d2d6cf',
    'brass':'592935 893b21 aa5727 d89a2c efb841 ffd46a ffe28a'
}.items():
    ink.RECIPES[name] = ink.Recipe(ramp,(76,135),(193,236),45)
    ink.METALS.add(name)
for name,ramp in {
    'midnight':'101328 171b34 202542 2b3150 383f62 485578 616f8e',
    'indigo':'121732 1d2345 242f58 303c6b 394c81 4e679b 6c87b7',
    'blue':'141e3c 202e54 283e6f 354f88 44679e 5984b8 709dcc',
    'ice':'293554 344972 476492 5987b8 7aabd3 99c4de bbdce7'
}.items():
    ink.RECIPES[name] = ink.Recipe(ramp,(148,198),(9,30),40)
ink.RECIPES['tanned_leather'] = ink.Recipe('1e1822 29202c 362b38 433544 564351 6c565c 836b69',*ink.MATTE,38)
ink.RECIPES['ember'] = ink.Recipe(
    '090c17 0e1122 141934 1b2345 23315a 2d4070 405588 '
    '61202a 962022 cb2822 f5481b ff7117 ff9e1f ffc13a ffe16b fff4ad',
    (148,198),(0,0),100,tuple(range(7,16)))
heat = ink.RECIPES['ember'].palette

# A lance head, fork, broken lozenge, double spur, barb and descending sigil.
def engraving(mat,w,h):
    canvas = Image.new('L',(w,h))
    pen = ImageDraw.Draw(canvas)
    if mat=='script':
        paths = [
            [(5,1),(5,5)],[(0,8),(2,8),(5,4),(8,8),(10,8)],[(2,8),(5,11),(8,8)],
            [(2,13),(2,20),(7,16),(7,13)],[(7,16),(7,20)],
            [(1,23),(8,23),(3,29),(7,29),(7,27)],
            [(5,31),(5,39)],[(0,35),(3,35),(8,32)],[(5,37),(9,35)],
            [(2,40),(2,47),(8,42)],[(6,44),(8,48)],
            [(2,50),(5,53),(8,50)],[(5,52),(5,60)],[(2,54),(5,57),(8,54)]]
        for line in paths:
            pen.line(line,3,2)
        pen.rectangle((4,7,6,8),0)
        pen.line([(9,12),(9,29)],3,1)
    else:
        pen.line([(9,0),(7,6),(8,9),(3,15),(6,20),(5,23),(10,28),(8,34),
                  (3,40),(4,45),(8,49),(6,54)],2,3)
        for path in [[(7,6),(4,7),(0,3)],[(3,15),(0,16)],[(6,20),(9,18),(12,12),(13,12)],
                     [(8,26),(4,28),(0,26)],[(8,34),(13,31)],[(4,40),(9,41),(13,38)],
                     [(8,49),(11,48),(13,51)],[(5,46),(0,51)]]:
            pen.line(path,1,2)
        pen.line([(9,0),(7,6),(8,9),(3,15),(6,20),(5,23),(10,28),(8,34),
                  (3,40),(4,45),(8,49),(6,54)],4,1)
    return np.asarray(canvas)

def paint(i,side,mat,w,h,live):
    y,x = np.indices((h,w))
    u,v,l,d = (y,x,h,w) if h>w else (x,y,w,h)
    k = i*7+list(fast.FACES).index(side)
    front = side in ('south','north')
    lit = side in ('south','up','west')
    if mat=='wrap' and h==3:
        t = np.array([2,3,5],np.uint8)[(y+x//2)%3] if lit else np.array([1,2,4],np.uint8)[(y+x//2)%3]
        return ink.channels('tanned_leather',t,121+2*t),None
    if mat=='wrap':
        return ink.tanned_leather(w,h,k,side,variant='strap',stitch=False),None
    if mat in ('iron','chain','steel','black','gold'):
        recipe = 'brass' if mat=='gold' else mat
        t = np.full((h,w),3 if lit or mat=='gold' else 2,np.uint8)
        t[(v+.5>d*.71)|(u+v<l*.13)] -= 1
        if d>=3 and l>=5:
            a = u+.82*v-(.31+.09*(k%4))*l
            t[(a>=0)&(a<max(2,.17*l))&(v<.7*d)] = 4 if lit else 3
            t[(v==0)&(u>=l*.1)&(u<l*.57)] = 5 if lit else 3
            t[(v==d-1)&(u>.65*l)] = 1
            if lit and d>=4:
                t[(a>=0)&(a<1.5)&(v<.48*d)] = 6
        elif d>1:
            t[v==0] = 4+int(mat in ('steel','gold'))
        elif l>=4:
            t[u<.35*l] = (6 if k%5==0 else 4) if lit else 3
        if mat=='gold' and front:
            t[y==0] = 6
        return ink.channels(recipe,t,122+2*t),None

    # Fold the strata along the cutting direction. Keep the script bed nearly black.
    recipe = 'midnight' if mat in ('script','vein') else mat
    phase = .7*(k%9)
    fold = v + .78*np.sin(u*.19+phase) + .035*u
    t = np.full((h,w),3,np.uint8)
    t[(fold<d*.22)|(fold>d*.81)] -= 1
    if l>=9 and d>1:
        t[(fold>=d*.29)&(fold<d*.29+1.24)] = 4
        t[(u>l*.52)&(fold>d*.62)&(fold<d*.62+1)] = 2
        t[(v==0)&(u<l*.46)] = 5 if d>=5 else 4
        t[(v==d-1)&(u>l*.77)] = 2
    cut = np.zeros_like(t)
    if mat in ('script','vein') and front:
        cut = engraving(mat,w,h)
        if mat=='script':
            t[:] = 1
            t[(v==0)|(v==d-1)] = 2
            t[cut>0] = (131+((x<5)+(y%9<3).astype(int)*2))[cut>0]
        elif not live:
            t[cut>0] = (7+cut[cut>0])
            return ink.channels('ember',t,np.where(cut>0,123,130).astype('uint8')),None
    if not live:
        relief = np.where(t>=128,124,123+2*t).astype('uint8')
        return ink.channels(recipe,t,relief),None

    frames = []
    for f in range(8):
        wave = np.sin(math.tau*f/8 + .29*y + .13*x + .34*i)
        if mat in ('fire','red'):
            p = np.rint((12 if mat=='fire' else 9)+1.4*wave+1.6*(y>h*.66))
        else:
            hot = (13.6 if mat=='script' else 10.5+cut*.83)+wave*1.5
            p = np.where(cut>0,np.rint(hot),t)
        p = np.clip(p,0,15).astype('uint8')
        ink.cluster(p,p.copy())
        frames.append(p)
    return ink.channels('ember',frames[0],126+3*(frames[0]//8)),heat[np.stack(frames)]

# Pack one island per face, reserving the first 256 square for the hot material.
N,F = 576,256
maps = {k:np.full((N,N)+np.shape(fill),fill,np.uint8) for k,fill in
        dict(albedo=[16,18,28,255],normal=[128,128,255],roughness=210,metallic=0,
             height=128,emissive=[0,0,0]).items()}
anim = np.zeros((8,F,F,4),np.uint8)
anim[:,:,:,3] = 32
tiles,uvs = {},{}
for moving,width in [(True,F),(False,N)]:
    x,y,row = 0 if moving else F,0,0
    for key,(mat,w,h,live) in sorted(faces.items(),key=lambda kv:-kv[1][2]):
        if moving!=live:
            continue
        if x+w+6>width:
            y += row
            x,row = (F if not live and y<F else 0),0
        i,side = key
        tile,frames = paint(i,side,mat,w,h,live)
        tiles[key] = tile
        uvs[key] = [x+2,y+2,x+w+2,y+h+2]
        cubes[i]['faces'][side] = dict(uv=uvs[key],texture=4 if live else 0)
        for channel,pixels in tile.maps.items():
            gutter = [(2,2)]*2 + [(0,0)]*(pixels.ndim-2)
            maps[channel][y:y+h+4,x:x+w+4] = np.pad(pixels,gutter,'edge')
        if live:
            anim[:,y:y+h+4,x:x+w+4,:3] = np.pad(frames,[(0,0),(2,2),(2,2),(0,0)],'edge')
        x,row = x+w+6,max(row,h+6)
strip = anim.reshape(8*F,F,4)
maps['mer'] = np.dstack((maps['metallic'],maps['emissive'].max(2),maps['roughness']))
for channel,pixels in dict(maps,emissive_anim=strip).items():
    ink.save_channel(TEX/(channel+'.png'),channel,pixels)
atlas = {k:np.asarray(Image.open(TEX/(k+'.png'))) for k in (*ink.CHANNELS,'mer','emissive_anim')}
audit = ink.audit_deai_textures(tiles,uvs=uvs,atlas=atlas)
audit.update(cubes=len(cubes),orthogonal=sum(b['rotation']==[0,0,0] for b in cubes),bones=len(bones),
             meshes=0, multi_axis=sum(np.count_nonzero(b['rotation'])>1 for b in cubes),px_per_bb=4,padding=2,
             flipbook=dict(size=F,frames=8,fps=10))
(PRE/'deai_metrics.json').write_text(json.dumps(audit,indent=2)+'\n')
print('Painted',len(cubes),'cubes •',audit['faces'],'islands')

# Wrist keys • frame, then world X, lift, depth, roll and chain drag for each hand.
IDLE,DRAW,LOOP,HOME = 'idle_sheathed','draw_demon_ignite','demon_mode_loop','sheathe_quench'
stow = ((-2.9,1,2.4,6,0),(2.9,-1,-2.4,6,0))
ready = ((-6.5,.75,.6,18,-2),(6.75,-.75,-.6,-16,2))
poses = {
    IDLE:[(0,*stow),(12,(-2.9,1.12,2.4,6,.6),(2.9,-.94,-2.4,6,-.4)),
          (24,(-2.9,1.18,2.4,6,0),(2.9,-.82,-2.4,6,0)),
          (36,(-2.9,1.06,2.4,6,-.6),(2.9,-.88,-2.4,6,.4)),(48,*stow)],
    DRAW:[(0,*stow),(5,(-2.5,-.5,2.6,-3,3),(2.5,-2,-2.6,12,-3)),
          (10,(-6,4,3,15,8),(5,.25,-3,18,-6)),(15,(-10.5,3,2.5,54,6),(8,3,-2.5,-7,-9)),
          (19,(-10,-.4,1.5,41,-10),(10.5,2,-1.5,-49,-4)),
          (24,(-7,-.25,.9,14,-12),(9,-1,-.9,-33,11)),(28,(-6.3,.45,.6,15,3),(7,-1.3,-.6,-14,7)),(32,*ready)],
    LOOP:[(0,*ready),(8,(-7,1.3,.9,22,4),(6.4,-.4,-.5,-13,6)),
          (17,(-8.6,.35,1.5,35,8),(6.5,1,-1,-10,-4)),(24,(-8,-1,1,27,-9),(7,.7,-1,-18,-7)),
          (33,(-6.4,-.6,.7,12,-8),(8.7,.25,-1.4,-34,-6)),(40,(-6.6,.4,.5,14,2),(8.6,-1.6,-.6,-30,9)),
          (48,(-7.5,1,.6,24,7),(7.2,-1,-.8,-20,7)),(56,(-7,.5,.7,20,-6),(6.8,-.3,-1,-14,-4)),
          (66,(-6.4,1.6,1,10,-8),(7,1,-1.3,-20,-8)),(75,(-7.8,1.3,1.2,22,8),(8,0,-1,-27,5)),
          (83,(-8,-.5,1,29,6),(7,-1.6,-.6,-22,8)),(90,(-7,0,.6,21,-7),(6.5,-1,-.5,-17,-2)),(96,*ready)],
    HOME:[(0,*ready),(6,(-6.5,.9,.6,18,3),(6.75,-.6,-.6,-16,-3)),
          (10,(-6.5,.75,.6,18,1),(6.75,-.75,-.6,-16,-1)),
          (15,(-7.5,1.6,2.6,27,7),(8,1,-2.6,-26,-7)),(22,(-4,2.1,2.6,5,-8),(4,.4,-2.6,4,9)),
          (27,(-2.7,.6,2.4,4,-3),(2.7,-1.4,-2.4,9,4)),(32,*stow)]}

def keys(owner,channel,points,interp='linear'):
    track = tracks.setdefault(uid(owner),dict(name=owner,type='bone',keyframes=[]))
    for f,values in points:
        data = dict(zip('xyz',[str(round(float(n),6)) for n in values]))
        track['keyframes'].append(dict(uuid=uid(f'{clip}/{owner}/{channel}/{f}'),channel=channel,
                                       time=f/24,interpolation=interp,data_points=[data]))

clips = []
for clip,pose in poses.items():
    tracks = {}
    end = pose[-1][0]
    for hand,(root,tag,rest) in enumerate([(L,'L',15),(R,'R',-15)],1):
        path = [(p[0],*p[hand]) for p in pose]
        keys(root,'position',[(f,(x-offset[root],y,z)) for f,x,y,z,r,g in path])
        keys(root,'rotation',[(f,(0,0,r-rest)) for f,x,y,z,r,g in path])
        for j in range(4):
            swing = []
            for k,(f,x,y,z,r,g) in enumerate(path):
                # The last three links share the remaining deflection and trail the wrist.
                lag = path[k-1][-1] if 0<k<len(path)-1 else g
                neck = np.clip(g-r,-18,18)
                angle = rest+neck if j==0 else np.clip((-r-neck)/3+(g*(4-j)+lag*j)/7,-7,7)
                swing.append((f,(0,0,angle)))
            keys(f'{tag}_link_{j+1}','rotation',swing)
    for name,(anchor,phase,direction) in fx.items():
        on,off = (16,9) if 'script' in name else (19,7)
        scales,drift = [],[]
        for f in range(end+1):
            clock = f-end if clip==DRAW else f
            age = (clock+phase)%24
            lit = clip==LOOP or (clip==DRAW and f>=on) or (clip==HOME and f<off)
            if direction:
                travel = clip==LOOP or (clip==DRAW and f>=22) or (clip==HOME and f<=5)
                lit = travel and 2<=age<19 and not (clip==HOME and f==5)
                if f in (0,end) or age in (0,2,19,23) or (clip==HOME and f==5) or (clip==DRAW and f==22):
                    u = (age-2)/17 if travel and 2<=age<=19 else 0
                    drift.append((f,(direction*1.28*u,2.28*u,0)))
            size = (32,)*3 if lit else O
            if not scales or scales[-1][1]!=size or f==end:
                scales.append((f,size))
        keys(name,'scale',scales,'step')
        if direction:
            keys(name,'position',drift)
    clips.append(dict(name=clip,uuid=uid(clip),length=end/24,snapping=24,
                      loop='loop' if clip in (IDLE,LOOP) else 'once',animators=tracks))

# Embed native material groups so the project can travel on its own.
textures,materials = [],[]
for group,n,count in [('Cobalt and gunmetal',N,1),('Molten pitch',F,8)]:
    materials.append(dict(name=group,uuid=uid(group),is_material=True))
    for ch in ('albedo','normal','height','mer'):
        label,pixels = ch,maps[ch]
        if count==8:
            label = 'emissive_anim' if ch=='albedo' else ch+'_anim'
            pixels = strip if ch=='albedo' else np.tile(pixels[:F,:F],(8,1)+(1,)*(pixels.ndim-2))
            if ch=='mer':
                pixels[:,:,1] = strip[:,:,:3].max(2)
        buf = io.BytesIO()
        Image.fromarray(pixels).save(buf,'PNG')
        textures.append(dict(name=label+'.png',id=str(len(textures)),uuid=uid(label),group=uid(group),
            internal=True,visible=True,path='',file_format='png',width=n,height=n*count,uv_width=n,uv_height=n,
            pbr_channel='color' if ch=='albedo' else ch,render_mode='emissive' if pixels is strip else 'default',
            fps=10,frame_time=2,frame_order_type='loop',source='data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode()))
model = dict(meta=dict(format_version='5.0',model_format='free',box_uv=False),
             name='15 · Eternal Cusp / 巨戟龙双剑',model_identifier='gogmazios_db_v2',resolution=dict(width=N,height=N),
             elements=cubes,groups=bones,outliner=[tree[L],tree[R]],animations=clips,textures=textures,texture_groups=materials)
MODEL.write_text(json.dumps(model,ensure_ascii=False,separators=(',',':')),encoding='utf8')

# Gallery • all views read the exported rig. The rear view uses the opposite camera.
scene = fast.BBScene(MODEL)
paper, gold, grey, dark = '#fff2d7','#f5ba68','#bac7d4','#10141e'

def letter(im,x,y,copy,size,color=paper,font=0,anchor='lt'):
    family = ['DIN Alternate Bold.ttf','Baskerville.ttc','Songti.ttc'][font]
    face = ImageFont.truetype('/System/Library/Fonts/Supplemental/'+family,size)
    ImageDraw.Draw(im).text((x,y),copy,font=face,fill=color,anchor=anchor)

def page(w,h,title,info):
    im = Image.new('RGB',(w,h),dark)
    letter(im,44,37,'15',48,gold)
    letter(im,123,34,'Eternal Cusp',58,paper,1)
    letter(im,466,47,'巨戟龙双剑',30,gold,2)
    letter(im,w-44,32,title,28,paper,0,'rt')
    letter(im,w-44,74,info,22,grey,0,'rt')
    ImageDraw.Draw(im).line((44,119,w-44,119),'#766049',2)
    return im

def photo(w,h,clip=None,f=0,view=(0,0,1),roll=0,focus=None,zoom=1,passes=False,hero=False):
    raw,_ = scene.collect_quads(clip,f/24)
    turn = fast.matrix_zyx(0,0,roll)
    q = [(p@turn.T,uv,n) for p,uv,n in raw]
    camera = pbr.camera(view,q,w,h,1.125 if hero else 1.09)
    if focus is not None:
        axes = camera[0].copy()
        axes[:,:2] *= zoom/np.linalg.norm(axes[:,0])
        camera = axes,[w/2,h/2,0]-np.array(focus)@turn.T@axes
    screen = np.array([a for a,uv,n in q])@camera[0]+camera[1]
    visible = ((screen[:,:,:2].max(1)>0)&(screen[:,:,:2].min(1)<[w,h])).all(1)
    mask,data = pbr.raster([a for a,keep in zip(q,visible) if keep],camera,w,h)
    sample = {k:maps[k].copy() for k in (*ink.CHANNELS,'mer')}
    pulse = anim[int(f*10/24)%8,:,:,:3]
    sample['albedo'][:F,:F,:3] = sample['emissive'][:F,:F] = pulse
    sample['mer'][:F,:F,1] = pulse.max(2)
    if passes:
        panels = []
        x,y = data[:,3:5].astype(int).T
        for name in ('albedo','normal','height','roughness','metallic','emissive','mer'):
            rgb = np.full((h,w,3),[30,38,51],np.uint8)
            c = sample[name][y,x]
            rgb[mask] = c[:,:3] if c.ndim==2 else c[:,None]
            panels.append(Image.fromarray(rgb))
        return panels
    lamp = (np.array([9,18,8])@turn.T if clip==LOOP or clip==DRAW and f>=19 else np.array([0,0,500]))
    light,emission = pbr.shade(q,data,camera[0][:,2],sample,lamp)
    y,x = np.ogrid[:h,:w]
    u,v = x/w,y/h
    pool = np.exp(-3.8*((u-.5)**2+(v-.51)**2))
    sky = [13,16,28]+pool[:,:,None]*[49,63,83]
    if hero:
        sky += np.exp(-10*((u-.85)**2+(v-.40)**2))[:,:,None]*[55,21,4]
        sky += np.exp(-10*((u-.17)**2+(v-.34)**2))[:,:,None]*[12,27,39]
    sky += np.exp(-14*((u-.49)**2+(v-.86)**2))[:,:,None]*[22,25,25]
    rgb = (sky.astype('float32')/255)**2.2
    rgb[mask] = (light-1.55*emission)*1.24+.85*emission
    glow = np.zeros((h,w),np.uint8)
    glow[mask] = (255*emission[:,0]).astype('uint8')
    for radius,strength in [(.004,.29),(.018,.27),(.054,.10)]:
        blur = Image.fromarray(glow).filter(ImageFilter.GaussianBlur(w*radius))
        rgb += (np.asarray(blur)/255*strength)[:,:,None]*[1,.32,.036]
    high = np.maximum(rgb-.62,0)
    rgb = np.minimum(rgb,.62)+.38*high/(high+.38)
    encoded = np.where(rgb<=.0031308,12.92*rgb,1.055*rgb**(1/2.4)-.055)
    return Image.fromarray(np.rint(encoded*255).astype('uint8'))

hero = photo(1920,1776,LOOP,4,(.42,.24,1),2,hero=True)
letter(hero,857,139,'15     /     GOGMAZIOS     •     DUAL  BLADES',26,gold,0,'mt')
letter(hero,855,210,'Eternal Cusp',98,paper,1,'mt')
letter(hero,855,342,'巨  戟  龙  双  剑',36,gold,2,'mt')
pen = ImageDraw.Draw(hero)
for s in (-1,1):
    pen.line((855+s*22,449,855+s*164,449),'#b89863',2)
pen.polygon([(855,433),(865,449),(855,465),(845,449)],fill=gold)
hero.save(PRE/'pbr_hero.png')

# Detail windows center on the joints of the exported project.
show = page(3016,1510,'FORM     /     01','Edit pose     •     Details at full ignition')
for j,(axis,title) in enumerate([(1,'+Z     FRONT'),(-1,'−Z     REAR')]):
    x = 44+986*j
    show.paste(photo(966,1254,view=(0,0,axis)),(x,146))
    letter(show,x,1431,f'0{j+1}      /      '+title,28,gold)
for j,(y,h,root,clip,f,center,angle,zoom,title) in enumerate([
        (146,332,L,DRAW,21,(.25,18.25,1),88,47,'Tablet     /     Gilded inscription'),
        (550,263,L,LOOP,0,(-1.1,.25,0),96,65,'Pommel     /     Four forged links'),
        (885,515,R,DRAW,21,(1.2,18.6,0),-90,29,'Iron cage     /     Molten pitch')]):
    track = scene.clips[clip][root]
    r = fast.eval_channel(track['rotation'],f/24,O)[2]+(15 if root==L else -15)
    wrist = np.array([offset[root],5,0])+fast.eval_channel(track['position'],f/24,O)
    target = wrist+fast.matrix_zyx(0,0,r)@(np.array(center)-[0,5,0])
    show.paste(photo(956,h,clip,f,(.15,.35,1),angle-r,target,zoom),(2016,y))
    letter(show,2016,y+h+22,f'0{j+3}      /      '+title,26,gold)
show.save(PRE/'showcase_sheet.png')

strip_page = page(2996,1016,'MOTION     /     02','Four animations     •     24 fps')
for j,(clip,f,title) in enumerate([(IDLE,0,'Sheathed'),(DRAW,18,'Draw & ignite'),(DRAW,24,'Dual-wield'),
                                    (LOOP,4,'Molten surge'),(HOME,21,'Quench')]):
    x = 44+585*j
    strip_page.paste(photo(568,700,clip,f,(.14,.06,1)),(x,145))
    letter(strip_page,x,881,f'0{j+1}',32,gold)
    letter(strip_page,x+57,876,title,42,paper,1)
    letter(strip_page,x+57,943,f'{clip}     /     F{f:02}',23,grey)
strip_page.save(PRE/'morph_strip.png')

sheet = page(2464,1910,'MATERIALS     /     03','4 px per BB     •     2 px gutter')
params = (578,640,LOOP,0,(.29,.12,1))
panels = photo(*params,passes=True)+[photo(*params)]
for j,title in enumerate(['Albedo','Normal   +Y','Height','Roughness','Metallic','Emission','MER','GGX lighting']):
    x,y = 44+j%4*599,147+j//4*716
    sheet.paste(panels[j],(x,y))
    letter(sheet,x,y+666,f'0{j+1}      /      '+title,26,gold)
letter(sheet,44,1591,'TAR FIRE      /      8 FRAMES AT 10 FPS',28)
heart_uv = next(uvs[k] for k,v in faces.items() if v[0]=='vein' and v[3] and k[1]=='south')
for j in range(8):
    x = 44+j*299
    pane = Image.fromarray(anim[j,:,:,:3]).crop(heart_uv).transpose(Image.Transpose.ROTATE_90)
    sheet.paste(pane.resize((279,71),Image.Resampling.NEAREST),(x,1686))
    letter(sheet,x,1809,f'{j*100} ms',23,grey)
sheet.save(PRE/'pbr_channels_sheet.png')
