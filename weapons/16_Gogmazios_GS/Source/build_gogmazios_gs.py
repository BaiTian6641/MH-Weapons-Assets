"""16 · Ostrak Oblivion | build with /usr/bin/python3 -B Source/build_gogmazios_gs.py"""
import base64, io, json, sys, uuid
from math import atan2, cos, degrees, hypot, radians, sin, tau
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '_inputs'))
import deai_mc_tex as ink
import preview_pbr as pbr
import preview_bbmodel_fast as fast

TEX, PRE = ROOT/'Textures', ROOT/'Preview'
MODEL = ROOT/'Model/Gogmazios_GS_V2.bbmodel'
for folder in (TEX, PRE, MODEL.parent):
    folder.mkdir(exist_ok=True)
cubes, bones, tree, faces = [], [], {}, {}
locks, vents, links, fires, sparks = {}, {}, [], {}, {}
root = 'Ostrak_Oblivion'
zero = [0,0,0]

def uid(s):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'tass/16/gogmazios/'+s))

def bone(name, origin, parent=root):
    bones.append(dict(name=name, uuid=uid(name), origin=origin, rotation=zero, export=True))
    tree[name] = dict(uuid=uid(name), children=[], isOpen=False)
    if parent:
        tree[parent]['children'].append(tree[name])
    return name

def box(part, mat, x,y,z, w,h,d, angle=0, owner=root):
    i = len(cubes)
    point = [round(v,5) for v in (x,y,z)]
    size = np.array([w,h,d])
    label = f'{part}_{i+1:03}'
    cube = dict(name=label, uuid=uid(label), type='cube', origin=point, rotation=[0,0,round(angle,5)],
                faces={}, box_uv=False, autouv=0, to=(point+size/2).round(6).tolist())
    cube['from'] = (point-size/2).round(6).tolist()
    cubes.append(cube)
    tree[owner]['children'].append(cube['uuid'])
    for side,(a,b) in zip(fast.FACES, [(d,h),(d,h),(w,d),(w,d),(w,h),(w,h)]):
        faces[i,side] = (mat, int(a*4+.5), int(b*4+.5), owner in fires or owner in sparks)

bone(root,[0,6.25,0],None)
# Tang, leather grip, two ferrules and the ring. The link eyes alternate XY and YZ.
box('Rawhide','hide',0,6.25,0, 2,12.5,2)
for y in (0,12.5):
    box('Ferrule','iron',0,y,0, 2.75,.5,2.75)
    box('Fillet','bronze',0,.375 if not y else 12.125,0, 2.25,.25,2.25)
for y,w,h in [(-.625,3.25,.75),(-1.125,2.5,.25),(12.875,3.25,.25),(13.5,4,.75)]:
    box('Pommel' if y<0 else 'Throat','black',0,y,0, w,h,3)
parent = root
for k in range(6):
    top = -1.25 - 1.375*k
    if k:
        parent = bone(f'Pendant_{k}',[0,top,0],parent)
        links.append(parent)
    for sign in (-1,1):
        for x,y,w,h in [(sign*.625,top-1,.25,2.25),(0,top-1+sign,1,.25)]:
            box('Shackle','chain',x if k%2 else 0,y,0 if k%2 else x,
                w if k%2 else .5,h,.5 if k%2 else w,owner=parent)

# A sealed box with a free bay from -5.75 to 5.75, Y 16..43.5, Z -1..1.
for s in (-1,1):
    box('Obsidian_leaf','tablet',0,29.75,s*1.25, 11.5,27.5,.5)
    box('Web','glass',s*6.125,29.75,0, .75,27.5,3)
    for y,h,w in [(20.5,9,7.25),(30,10,7.5),(39.25,8.5,7.75),(44.25,1.5,8.75)]:
        box('Honed_rim','blade',s*(w-.5),y,0, 1.25,h,1.25)
        box('Chisel','iron',s*(w-1),y,0, .75,h,2.25)
    for y,w,h in [(15.5,7,1),(14.75,6.5,.5),(14,6,.75)]:
        box('Notch','iron',s*w,y,0, 1.75,h,2.5)
    box('Talon','blade',s*7,13.875,0, 1.5,4,1.5,-s*22.5)
    box('Hip','glass',s*4.625,15.5,0, 3.25,1,2.75)
    box('Groin','black',s*3,14.625,0, 1.75,1.5,3.25,-s*30)
    box('Shoulder','iron',s*7.625,43.75,0, 2,3.25,3.25,-s*22.5)
for y,w,h,d in [(14.375,5,1.25,3.5),(15.5,6,1,3),(44.375,15.5,1.75,3)]:
    box('Keystone','glass',0,y,0, w,h,d)

# Domed vault and five independently translating mushroom-headed bolts.
for lo,hi,width in [(45.25,46.25,18),(46.25,47.75,16),(47.75,49.5,14),
                    (49.5,51.25,11.5),(51.25,52.5,8.5),(52.5,53.25,4.5)]:
    box('Archivolt','vault',0,(lo+hi)/2,0, width,hi-lo,3.75)
for j in range(-2,3):
    a = radians(j*30)
    r = (8.125,8.55,8.45)[abs(j)]
    if j:
        box('Socket','black',(r-.86)*sin(a),45.25+(r-.86)*cos(a),0, 2.5,1.5,3.5,-30*j)
    vent = bone(f'Crown_{j+3}',[r*sin(a),45.25+r*cos(a),0])
    vents[vent] = np.array([sin(a),cos(a),0])
    for part,offset,w,h,d in [('Foot',.25,2.25,.5,4),('Post',.875,1.5,.75,3),
                              ('Cap',1.625,2.75,.75,4.25),('Boss',2.125,1.75,.25,3.5)]:
        box(part,'black' if part!='Post' else 'bronze',(r+offset)*sin(a),45.25+(r+offset)*cos(a),
            0,w,h,d,-30*j,vent)

# The two crossings are on the lock axes. Link knuckles stand proud of the recessed eyes.
for s,side in [(1,'Recto'),(-1,'Verso')]:
    def span(name,mat,x1,y1,x2,y2,z,w,d,count=0):
        length = round(4*hypot(x2-x1,y2-y1))/4
        a = degrees(atan2(x1-x2,y2-y1))
        box(name,mat,(x1+x2)/2,(y1+y2)/2,z*s, w,length,d,a)
        for j in range(1,count):
            t = j/count
            box('Knuckle','chain',x1+(x2-x1)*t,y1+(y2-y1)*t,2.25*s, .75,1.5,.25,a)
    for direction in (-1,1):
        x = 6.125*direction
        box('Jamb','iron',x,29.75,1.625*s, .75,27.5,.25)
        box('Rebate','black',x,29.75,1.875*s, .5,27.5,.25)
        for level in (17.5,42.25):
            box('Clamp','black',x,level,2*s, 1,1,.5)
        span('Crown_chain','eye3',0,40,direction*4.75,46,2.125,1.5,.25,3)
        span('Heel_chain','eye3',0,19,direction*5.75,14.75,2.125,1.5,.25,3)
        box('Stop','chain',direction*5.75,14.75,2*s, 1.75,1.75,.75)
        for off,w,h in [(0,3,1.75),(-1.125,1.75,.5),(1.125,1.75,.5)]:
            box('Rivet','black',direction*4.75,46+off,2.375*s, w,h,.25)
        box('Signet','coin',direction*4.75,46,2.625*s, 1.75,1.75,.25)
        home = [1.5*direction,18.5 if s>0 else 40.5,0]
        fire = bone(f'{side}_Signet_{direction+2}',home)
        fires[fire] = (np.array([direction*4.75,46,3*s])-home,3)
        box('Lit_signet','firecoin',*home,1.75,1.75,.25,owner=fire)
    span('Tie','eye4',-4.75,46,4.75,46,2.125,1.25,.25,4)
    for j,cy in enumerate((19,40)):
        span('Votive_chain','eye5',0,cy,-6.75,29.5,2.125,1.5,.25,5)
        span('Inlaid_chevron','iron',0,cy,5.625,26+7*j,2.125,.75,.25)
        lock = bone(f'{side}_Seal_{j+1}',[0,cy,2.625*s])
        locks[lock] = s
        for off,w,h in [(0,4.75,2.25),(1.5,3.75,.75),(-1.5,3.75,.75),(2.125,2.25,.5),(-2.125,2.25,.5)]:
            box('Rim','rim',0,cy+off,2.625*s, w,h,.25,owner=lock)
        box('Seal','seal'+str(j),0,cy,2.675*s, 3,3,.25,owner=lock)
        home = [0,22+5*j+10*(s<0),0]
        fire = bone(f'{side}_Brand_{j+1}',home,lock)
        fires[fire] = (np.array([0,cy,3.05*s])-home,1+j)
        box('Lit_seal','brand'+str(j),*home,3,3,.25,owner=fire)
    box('Hasp','black',-6.75,29.5,1.875*s, 2.25,2.25,1)
    box('Hasp_pin','bronze',-6.75,29.5,2.5*s, 1,1,.25)
    # Inward-facing concentric half round, cut off flush on the east side.
    for off,w,h in [(0,4.5,3),(2.25,4,1.5),(-2.25,4,1.5),(3.5,3,1),(-3.5,3,1),
                    (4.375,1.5,.75),(-4.375,1.5,.75)]:
        box('Lunette','crest',8.5-w/2,29.5+off,2.25*s, w,h,.5)
    for off,w,h in [(0,2.5,2.5),(-1.75,1.75,1),(1.75,1.75,1)]:
        box('Boss','pupil',8.5-w/2,29.5+off,2.625*s, w,h,.25)
    fire = bone(side+'_Incantation',[0,29.75,.75*s])
    fires[fire] = (np.array([0,0,s]),2)
    box('Lit_leaf','script',0,29.75,.75*s, 11,27,.25,owner=fire)

# Close the wrap around the edges and key the inward crescent into the bevel.
box('Tie_back','chain',-7.625,29.5,0, .75,1.5,4)
box('Crescent_spine','black',7.875,29.5,0, 1.25,8,4)
for s in (-1,1):
    box('Crescent_hook','iron',7.625,29.5+s*4,0, 1.5,1.5,3.75)
    box('Heel_pin','chain',s*5.75,14.75,0, 1,1,3.5)

for i in range(8):
    x,y = (-3.75 if i%2 else 3.75), 19+5*(i//2)
    name = bone(f'Cinder_{i+1:02}',[x,y,0])
    sparks[name] = np.array([x,y,0])
    box('Cinder','flame',x,y,0, .75,1,.5,owner=name)
    box('Tongue','flame',x+.125,y+.75,0, .5,.5,.5,owner=name)
    box('Tip','flame',x+.375,y+1.25,0, .5,.5,.5,owner=name)

# Pigments. Keep warm polish on the chain, bluer flats on the hammered frame.
def ramp(name, colors, finish, limit, accents=()):
    ink.RECIPES[name] = ink.Recipe(colors,*finish,limit,accents)
    if finish == ink.STEEL:
        ink.METALS.add(name)

ramp('iron','101421 202738 333d51 4c5a70 69788b 95a4b1 c4d9e4 66514e 122049 1d3e7e 255aa1 3383c5',ink.STEEL,45,(3,2,3,4,5))
ramp('black','0c0c15 141520 20212c 2d2e38 43454d 706966 babbc1 4f3a31',ink.STEEL,45,(3,))
ramp('chain','090a10 16131b 191922 302e37 494452 896d56 d1ab7a 654535',ink.STEEL,45,(4,))
ramp('blade','223049 3b4a62 596b89 8191ac a5b6c8 c6d6df e3f4fc 826b65',ink.STEEL,45,(3,))
ramp('brass','583022 804423 a96725 d89a2c ecb547 ffd66b ffe28a',ink.STEEL,45)
ramp('hide','241a22 32212a 422b2f 543737 684739 835843 966c52',ink.MATTE,38)
blue = '0d1128 101b37 172950 203a6c 294f89 3066ae 3e7fbf 30283b 364468'
ramp('glass',blue,ink.SATIN,40,(2,3))
heat = blue+' 401929 7f2820 bf3917 e95813 fc8317 ffa72b ffc344 ffd360 ffe58b fff2b6 fffbdf'
ramp('ember',heat,((87,114),(0,0)),100,tuple(range(7,20)))
hot = ink.RECIPES['ember'].palette

# Four-stroke alphabet. Each broadside is written in its own viewer's coordinates.
letters = ['##./#../###/..#','..#/..#/###/#..','###/.#./.#./.##','#.#/#.#/###/..#',
           '#../###/#.#/#.#','###/#../#../##.','##./.#./.#./###','..#/..#/.##/##.',
           '#.#/#.#/#.#/###','###/..#/..#/.##','.#./###/.#./.#.','###/..#/###/#..']
verses = ['5a169','837b20','50a6318','9357064','7138249','a58013b','146097','b8427']
triad = ['#####.#####','##.##.##.##','.###...###.','..#..#..#..','....###....','...##.##...','..#######..']
def inscription(w,h,medal):
    mask = np.zeros((h,w),bool)
    def stamp(lines,cy):
        y,x = cy-len(lines)//2,(w-len(lines[0]))//2
        mask[y:y+len(lines),x:x+len(lines[0])] |= np.array([list(t) for t in lines])=='#'
    if medal:
        stamp(['#..#...##','##.#.#..#','.#.#.#..#','.#.#.#..#','...###.##'] if medal==1 else
              ['##...#..#','.#.#.#.##','.#.#.#.#.','.#.#.#.#.','##.###...'],h//2)
    else:
        mid = h//2+1
        for j,line in enumerate(verses):
            stamp(['.'.join(row) for row in zip(*(letters[int(v,16)].split('/') for v in line))],mid-17+5*j)
        stamp(triad,mid-26)
        stamp(triad[::-1],mid+26)
    return mask

def paint(i,side,mat,w,h,live):
    b = ink.Brush(w,h,side,1907+i)
    x,y,u,v = b.x,b.y,b.u,b.v
    front = side in ('south','north')
    X,Y,Z = cubes[i]['origin']
    dx,dy = x+.5-w/2, y+.5-h/2
    U,V = 4*X+(dx if side=='south' else -dx),dy-4*(Y-29.5)
    bead = mat.startswith(('brand','seal'))
    if front and (mat in ('tablet','script') or bead):
        mark = inscription(w,h,int(mat[-1])+1 if bead else 0)
        trench = np.roll(mark,1,0) | np.roll(mark,1,1) | np.roll(mark,-1,1)
        # Draw the folds across both nested leaves in the same stone coordinates.
        vein = U + 4*np.sin(.16*V+.6) + 2*np.sin(.38*V+.085*U)
        wave = np.sin(.33*vein+.16*V) + .6*np.cos(.66*vein-.08*V)
        field = 2.35+.68*wave + .4*np.cos(.22*V) + .29*(abs(V)>23)
        cut = abs(U)+abs(V)*.61
        field += .22*(cut>25) - .3*(cut<21)
        b.tone[:] = np.clip(np.rint(field),1,5)
        b.dab((cut>24)&(wave>1.1),6,130)
        b.dab((cut>24)&(wave<-.65),1,125)
        b.dab((cut<22)&(wave<-.95),8,127)
        crack = (abs(vein-13*np.sign(U))<1.1) & (cut>23) & (abs(V)<49)
        crack |= (abs(abs(V)-33-.53*U-2*np.cos(U*.5))<1.1)&(abs(U)>10)
        b.dab(crack,0,123)
        if bead:
            radius = np.hypot(dx,dy)
            b.tone[:] = np.where(radius<5,1,3)
            b.dab(radius>6,1,126)
            b.dab((radius>5)&(radius<6.5)&(dx+dy<-1),4,131)
            crack = np.zeros_like(mark)
        b.dab(trench,0,124)
        b.dab(mark,131,122)
        b.dab(mark & (np.sin(.41*dx+.29*dy)>-.3),133,123)
        b.dab(mark & (np.sin(.41*dx+.29*dy)>.78),134,124)
        if not live:
            return b.finish('black' if bead else 'glass'),None
        bed = np.where(b.tone>=128,0,b.tone)
        cycle = []
        for f in range(8):
            flash = np.rint(2.1*np.cos(tau*f/8+.145*dy+.09*dx)).astype(int)
            c = np.where(crack,12+flash,np.where(trench,9,bed))
            c = np.where(mark,16+flash,c).astype(np.uint8)
            ink.cluster(c,c.copy())
            cycle.append(c)
        return ink.channels('ember',cycle[0],b.height), hot[np.stack(cycle)]
    if live:
        phase = i*.63 + (0 if mat=='flame' else 1)
        level = (15 if cubes[i]['name'].startswith('Cinder') else 12) if mat=='flame' else 1
        c = np.full((8,h,w),level,np.uint8)
        if mat=='firecoin' and front:
            c[:,(abs(dx)==2)&(abs(dy)<2)] = 15
            c[:,(dx==0)&(abs(dy)<3)] = 18
        if mat=='flame':
            c[:] = np.rint(level+2*np.cos(np.arange(8)[:,None,None]*tau/8+phase))
        return ink.channels('ember',c[0],b.height),hot[c]
    if mat=='hide':
        seam = (y+x//2)%6
        b.volume(3.1+1.1*np.cos(4*u-1)-.27*seam,2-.9*seam)
        b.dab(seam==5,1,124)
        b.dab((seam==0)&(u<.65),5,131)
        return b.finish('hide'),None
    if mat=='glass':
        b.volume(2.9+.81*np.sin(.55*U+.23*V)+.49*np.cos(.37*V),2*np.cos(5*u))
        return b.finish('glass'),None
    material = {'bronze':'brass','rim':'black','vault':'iron','crest':'iron','pupil':'black',
                'coin':'black','tablet':'glass','seal0':'black','seal1':'black'}.get(mat,mat)
    if mat.startswith('eye'):
        material = 'chain'
    # Peened planes, a cool bevel and occasional short strikes from the hammer.
    field = 3.05+.67*np.cos(u*3+v*5+i)+.25*np.sin(x*.7+y*.48)
    b.volume(field + (.45 if side=='north' else 0), 1.4*np.cos(3*v+2*u))
    if min(w,h)>=3:
        for _ in range(w*h//52):
            b.stamp(b.rng.randrange(w-2),b.rng.randrange(h-2),b.rng.choice(
                [('..++','+++.'),('---','.--'),('++','++'),('..--','---.')]),ink.SOFT)
        if h>=w:
            b.dab(x==0,4,130)
            b.dab((x==0)&(v<.36),5,131)
            b.dab((x==w-1)&(v>.42),2,125)
        else:
            b.dab(y==0,4,130)
            b.dab((y==0)&(u<.45),5,131)
    if mat=='blade' and front:
        a = u if (X<0)==(side=='south') else 1-u
        b.dab(a<.25,5,131)
        b.dab((a<.25)&(v<.32),6,133)
        b.dab((a>.7)&(v>.65),0,125)
    if front and mat.startswith('eye'):
        t = (v*int(mat[-1]))%1
        b.tone[:] = 2
        b.dab((u<.34)|(u>.66),3,129)
        b.dab((u<.32)&(t>.15)&(t<.65),5,132)
        b.dab((t<.21)|(t>.84),4,131)
        b.dab(((t<.14)|(t>.88))&(abs(dx)>1.5),1,124)
        b.dab((u>.32)&(u<.68)&(t>.23)&(t<.78),0,123)
    if front and mat in ('crest','pupil','rim','vault'):
        r = np.hypot(U-(34 if mat in ('crest','pupil') else 0),
                     V+(63 if mat=='vault' else (42 if Y>29.5 else -42) if mat=='rim' else 0))
        a = (r-1)%7
        b.tone[:] = np.where(a<2,2,np.where(a<4,4,3))
        b.dab(a<1,0,123)
        b.dab((a>=2)&(a<3.4)&(dx+dy<2),5,132)
        if mat=='vault':
            fold = np.hypot(.84*U-5, V+65+3*np.sin(.25*U))
            b.dab(r<26,1,125)
            b.dab(r<24,8,127)
            b.dab((r<22)&(np.cos(.65*fold)>.06),9,128)
            b.dab((r<21)&(np.cos(.65*fold)>.64),10,130)
            b.dab((r<18)&(U>0)&(np.cos(.65*fold)>.88),11,130)
            b.dab(r>29,2,125)
        if mat=='rim':
            b.dab((r>7)&(r<9),4,132)
            b.dab((r>7)&(r<8.4)&(dx<0),5,133)
            b.dab(r>9,2,125)
    if mat=='coin' and front:
        b.dab((abs(dx)==2)&(abs(dy)<2),132,123)
        b.dab((dx==0)&(abs(dy)<3),133,124)
    if mat in ('chain','black','iron') and w>=5 and h>=4 and i%3==0:
        b.dab((x<3)&(y==0),6,133)
        b.dab((x>=w-2)&(y==h-1),0,124)
    return b.finish(material),None

# Reserve the top left of the shared UV space for the flipbook. Two extra gutter pixels
# separate the edge extrusions, so even adjacent metal and glass cannot bleed together.
N,F = 672,256
maps = {k:np.full((N,N)+np.shape(value),value,np.uint8) for k,value in
        dict(albedo=[14,17,29,255],normal=[128,128,255],roughness=210,
             metallic=0,height=128,emissive=[0,0,0]).items()}
movie = np.zeros((8,F,F,4),np.uint8)
movie[:,:,:,3] = 32
tiles,uvs = {},{}
for animated,width in [(True,F),(False,N)]:
    x,y,row = 0 if animated else F,0,0
    for key,(mat,w,h,live) in sorted(faces.items(),key=lambda pair:-pair[1][2]):
        if live!=animated:
            continue
        if x+w+6>width:
            y += row
            x,row = (F if not live and y<F else 0),0
        i,side = key
        tile,cycle = paint(i,side,mat,w,h,live)
        tiles[key] = tile
        uvs[key] = [x+2,y+2,x+w+2,y+h+2]
        cubes[i]['faces'][side] = dict(uv=uvs[key],texture=4 if live else 0)
        for channel,pixels in tile.maps.items():
            maps[channel][y:y+h+4,x:x+w+4] = np.pad(pixels,[(2,2)]*2+[(0,0)]*(pixels.ndim-2),'edge')
        if live:
            movie[:,y:y+h+4,x:x+w+4,:3] = np.pad(cycle,[(0,0),(2,2),(2,2),(0,0)],'edge')
        x,row = x+w+6,max(row,h+6)
maps['mer'] = np.dstack([maps['metallic'],maps['emissive'].max(2),maps['roughness']])
strip = movie.reshape(8*F,F,4)
for name,data in dict(maps,emissive_anim=strip).items():
    ink.save_channel(TEX/(name+'.png'),name,data)
atlas = {k:np.asarray(Image.open(TEX/(k+'.png'))) for k in (*ink.CHANNELS,'mer','emissive_anim')}
audit = ink.audit_deai_textures(tiles,uvs=uvs,atlas=atlas)
audit.update(cubes=len(cubes),bones=len(bones),meshes=0,orthogonal=sum(c['rotation']==zero for c in cubes),
             multi_axis=sum(np.count_nonzero(c['rotation'])>1 for c in cubes),px_per_bb=4,padding=2,
             flipbook=dict(size=F,frames=8,fps=10))
(PRE/'deai_metrics.json').write_text(json.dumps(audit,indent=2)+'\n')
print('Texture proof:',len(cubes),'cubes,',audit['faces'],'islands,',audit['orphans'],'orphans')

# Scores use frames, roll, root lift, seal travel and crown travel. Shared end poses.
still,full = (0,0,0,0),(7,.6,.36,.42)
idle,charge,loop,release = 'dormant_idle','charge_unseal_ignite','true_charge_loop','charge_release_settle'
scores = {
    idle:[(0,*still),(48,*still)],
    charge:[(0,*still),(7,-3,-.6,0,0),(12,2,.1,.26,.1),(19,1,0,.25,.07),
            (25,6,.45,.35,.28),(33,4,.3,.28,.2),(42,9,1,.45,.54),(48,*full)],
    loop:[(f,7+1.5*sin(f*tau/48),.6+.16*sin(f*tau/48),.36+.08*sin(f*tau/24),
           .42+.10*sin(f*tau/24)) for f in range(0,97,6)],
    release:[(0,*full),(3,14,1.25,.45,.58),(6,-53,-3.25,.39,.4),(8,-56,-4,.25,.3),
             (11,-41,-1.5,.15,.12),(14,-44,-2,.08,.05),(19,-24,-1,0,0),
             (27,3,.4,0,0),(32,-1,-.1,0,0),(36,*still)]}

def keys(b,channel,pairs,interp='linear'):
    lane = tracks.setdefault(uid(b),dict(name=b,type='bone',keyframes=[]))
    for f,values in pairs:
        data = dict(zip('xyz',[str(round(float(a),6)+0.) for a in values]))
        lane['keyframes'].append(dict(channel=channel,time=f/24,interpolation=interp,
            data_points=[data],uuid=uid(f'{clip}/{b}/{channel}/{f}')))

clips = []
for clip,score in scores.items():
    tracks,end = {},score[-1][0]
    keys(root,'rotation',[(f,[0,0,a]) for f,a,_,_,_ in score])
    keys(root,'position',[(f,[0,y,0]) for f,_,y,_,_ in score])
    for b,s in locks.items():
        keys(b,'position',[(f,[0,0,s*r]) for f,_,_,r,_ in score])
    for b,axis in vents.items():
        keys(b,'position',[(f,axis*r) for f,_,_,_,r in score])
    # Each joint lags the one above it as the guard rebounds.
    for j,b in enumerate(links):
        poses = []
        for f in range(0,end+1,2):
            t = f/end
            calm = 2.2*sin(tau*t-.33*j)
            blaze = -2.6 + 3.4*sin(2*tau*t-.46*j)
            angle = {idle:calm,loop:blaze,charge:(1-t)*calm+t*blaze,
                     release:np.interp(f,[0,4,8+j,15+j,24+j,30+j,end],
                          [-2.6+3.4*sin(-.46*j),-5,8,-7,4,-2,2.2*sin(-.33*j)])}[clip]
            poses.append((f,[0,0,angle]))
        keys(b,'rotation',poses)
    # A stepped change of both channels deploys solid insets without sweeping through the slab.
    for b,(shift,level) in fires.items():
        switches = {idle:[(0,0),(end,0)],charge:[(0,0),(12*level,1),(end,1)],
                    loop:[(0,1),(end,1)],release:[(0,1),(18-3*level,0),(end,0)]}[clip]
        keys(b,'position',[(f,shift*q) for f,q in switches],'step')
        keys(b,'scale',[(f,[q]*3) for f,q in switches],'step')
    for j,(b,home) in enumerate(sparks.items()):
        path,sizes = [],[]
        # Finish at zero size before wrapping a wisp back to the foot of its path.
        for f in ([0,end] if clip==idle else range(0,end+1,2)):
            t = ((f+2*j)%24)/22
            side = (-1)**j
            lift = np.array([side*(7.65+5*t+sin(t*tau+j)),16+8*(j//2)+16*t,4.5*(-1)**(j//2)])
            power = {idle:0,charge:np.clip((f-20-j*2)/8,0,1),loop:1,release:max(0,1-f/12)}[clip]
            size = power*min(1,5*t,3*(1-t))*(1.45-.14*(j%4))
            path.append((f,lift-home if power or (clip==charge and f==20+j*2) or
                         (clip==release and f==12) else zero))
            sizes.append((f,[size]*3))
        keys(b,'position',path)
        keys(b,'scale',sizes)
    clips.append(dict(name=clip,uuid=uid(clip),loop='loop' if clip in (idle,loop) else 'once',
                      snapping=24,length=end/24,animators=tracks))

# Embed the two native PBR groups, including frame-matched data maps.
textures,materials = [],[]
for group,n,count in [('Pitchstone & wrought iron',N,1),('The molten seal',F,8)]:
    materials.append(dict(name=group,uuid=uid(group),is_material=True))
    for channel in ('albedo','normal','height','mer'):
        pixels,label = maps[channel],channel
        if count==8:
            pixels = strip if channel=='albedo' else np.tile(pixels[:F,:F],(8,1)+(1,)*(pixels.ndim-2))
            label = 'emissive_anim' if channel=='albedo' else channel+'_anim'
            if channel=='mer':
                pixels[:,:,1] = strip[:,:,:3].max(2)
        buf = io.BytesIO()
        Image.fromarray(pixels).save(buf,'PNG')
        textures.append(dict(name=label+'.png',id=str(len(textures)),uuid=uid(label),group=uid(group),
            internal=True,visible=True,path='',file_format='png',width=n,height=n*count,uv_width=n,uv_height=n,
            pbr_channel='color' if channel=='albedo' else channel,render_mode='emissive' if pixels is strip else 'default',
            fps=10,frame_time=2,frame_order_type='loop',source='data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode()))
model = dict(meta=dict(format_version='5.0',model_format='free',box_uv=False),
             name='16 · Ostrak Oblivion / 巨戟龙大剑',model_identifier='gogmazios_gs_v2',resolution=dict(width=N,height=N),
             elements=cubes,groups=bones,outliner=[tree[root]],animations=clips,textures=textures,texture_groups=materials)
MODEL.write_text(json.dumps(model,ensure_ascii=False,separators=(',',':')),encoding='utf8')

# Gallery. Rotate the exported geometry under the same lights for the reverse view.
scene = fast.BBScene(MODEL)
gold,ivory,grey = '#ecb665','#f4eddb','#9dacc5'
def text(im,x,y,copy,n,color=ivory,font=0,anchor='lt'):
    face = ('DIN Alternate Bold.ttf','Baskerville.ttc','Songti.ttc')[font]
    f = ImageFont.truetype('/System/Library/Fonts/Supplemental/'+face,n)
    ImageDraw.Draw(im).text((x,y),copy,font=f,fill=color,anchor=anchor)

def shot(W,H,clip=None,f=0,angle=(0,0,0),focus=None,margin=1.08,channel=None):
    q,_ = scene.collect_quads(clip,f/24)
    rotation = fast.matrix_zyx(*angle).T
    q = [(p@rotation,uv,idx) for p,uv,idx in q]
    cam = pbr.camera([0,0,1],q,W,H,margin)
    if focus:
        x,y,z,span = focus
        lens = np.diag([H/span,-H/span,1])
        cam = (lens,[W/2,H/2,0]-np.array([x,y,z])@rotation@lens)
        q = [face for face in q if np.all((face[0]@lens+cam[1])[:,:2].max(0)>0)]
    mask,hit = pbr.raster(q,cam,W,H)
    Y,X = np.ogrid[:H,:W]
    sky = np.exp(-2.55*((X/W-.51)**2+1.25*(Y/H-.48)**2))
    bg = np.array([10,14,24])+sky[...,None]*[47,57,74]
    if channel:
        samples = maps[channel]
        u,v = hit[:,3:5].astype(int).T
        pix = samples[v,u].reshape(len(hit),-1)
        bg[mask] = pix[:,:3]
        return Image.fromarray(bg.astype(np.uint8))
    film = movie[int(f*10/24)%8,:,:,:3]
    paintset = dict(maps,albedo=maps['albedo'].copy(),emissive=maps['emissive'].copy())
    for k in ('albedo','emissive'):
        paintset[k][:F,:F,:3] = film
    color,em = pbr.shade(q,hit,cam[0][:,2],paintset,np.array([-22,39,55]))
    shade = Image.fromarray(mask.astype('uint8')*255).filter(ImageFilter.GaussianBlur(H*.018))
    shadow = Image.new('L',(W,H))
    shadow.paste(shade,(int(.01*H),int(.024*H)))
    rgb = (bg/255)**2.2*(1-np.asarray(shadow)[...,None]/370)
    rgb[mask] = color*.91+em*[.38,.12,.02]
    fire = np.zeros((H,W),np.uint8)
    fire[mask] = (em[:,0]*255).astype('uint8')
    for radius,gain in [(H*.006,.24),(H*.029,.16),(H*.081,.09)]:
        halo = Image.fromarray(fire).filter(ImageFilter.GaussianBlur(radius))
        rgb += (np.asarray(halo)/255*gain)[...,None]*[1,.26,.022]
    upper = np.maximum(rgb-.64,0)
    rgb = np.minimum(.64,rgb)+.36*upper/(upper+.36)
    return Image.fromarray(np.rint(255*rgb**(1/2.2)).astype('uint8'))

def page(w,h,title,subtitle):
    im = Image.new('RGB',(w,h),'#0b101c')
    text(im,45,37,'16',50,gold)
    text(im,132,37,title,52,ivory,1)
    text(im,w-45,50,subtitle,23,grey,0,'rt')
    ImageDraw.Draw(im).line((45,110,w-45,110),fill='#394458',width=2)
    return im

hero = shot(2048,1520,loop,10,(14,-6,-64),margin=1.095)
text(hero,92,95,'16     /     G O G M A Z I O S      •      G R E A T   S W O R D',26,gold)
text(hero,88,158,'Ostrak Oblivion',102,ivory,1)
text(hero,94,282,'巨 戟 龙 大 剑',37,grey,2)
text(hero,1956,1410,'III     /     M O L T E N    S E A L',25,gold,0,'rt')
hero.save(PRE/'pbr_hero.png')

sheet = page(2312,1620,'Ostrak Oblivion','GOGMAZIOS     /     GREAT SWORD     •     FORM & FITTINGS')
for x,angle,label in [(40,0,'01     SOUTH     /     +Z'),(508,180,'02     NORTH     /     −Z')]:
    sheet.paste(shot(456,1375,angle=(0,angle,0)),(x,135))
    text(sheet,x+8,1543,label,25,gold)
sheet.paste(shot(714,1375,angle=(2,-6,0),focus=(.375,29.5,1.5,33.25)),(976,135))
text(sheet,984,1543,'03     TABLET     /     EIGHT LINES UNDER SEAL',25,gold)
sheet.paste(shot(570,517,angle=(12,-15,0),focus=(0,47,1,19.5)),(1702,135))
text(sheet,1710,682,'04     CROWN     /     FIVE VENTS',25,gold)
sheet.paste(shot(570,748,idle,15,(6,35,-25),focus=(0,-3.25,0,16)),(1702,762))
text(sheet,1710,1543,'05     POMMEL     /     FIVE LINKS',25,gold)
sheet.save(PRE/'showcase_sheet.png')

motion = page(2660,1220,'The molten seal','OSTRAK OBLIVION     /     24 FPS')
for j,(clip,f,label) in enumerate([(idle,16,'Dormant'),(charge,14,'Lv I   ·   Unlock'),(charge,26,'Lv II   ·   Ignite'),
                                   (loop,10,'Lv III   ·   Blazing seal'),(release,8,'Release')]):
    x = 40+j*432
    motion.paste(shot(852 if j==4 else 420,920,clip,f,(3,-6,0),margin=1.07),(x,132))
    text(motion,x+8,1084,label,39,ivory,1)
    text(motion,x+8,1152,f'{clip}     /     F{f:02}',22,gold)
motion.save(PRE/'morph_strip.png')

proof = page(2470,1450,'Surface studies','4 PX / BB     •     OPENGL +Y     •     METALNESS / EMISSION / ROUGHNESS')
for j,name in enumerate(('albedo','normal','height','roughness','metallic','emissive','mer')):
    x = 40+342*j
    lit = name in ('emissive','mer')
    proof.paste(shot(334,856,loop if lit else None,0,(0,0,-7 if lit else 0),channel=name),(x,135))
    text(proof,x+8,1020,name.upper(),24,gold)
text(proof,48,1116,'ANIMATED EMISSION     /     8 FRAMES AT 10 FPS',25,ivory)
x,y,_,_ = uvs[next(k for k,a in faces.items() if a[0]=='script' and k[1]=='south')]
for j in range(8):
    tile = Image.fromarray(movie[j,y+16:y+46,x+4:x+40,:3]).resize((252,210),Image.Resampling.NEAREST)
    proof.paste(tile,(45+j*300,1184))
    text(proof,302+j*300,1186,f'{j+1:02}',17,grey)
proof.save(PRE/'pbr_channels_sheet.png')
