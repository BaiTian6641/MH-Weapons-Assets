#!/usr/bin/env python3
"""Blazing Veiah | W1. Run with /usr/bin/python3 -B on the project Mac."""
import base64, io, json, math, sys, uuid
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'_inputs'))
from preview_bbmodel_fast import BBScene, matrix_zyx, build_camera_basis, FACES

model = ROOT/'Model/ZohShia_GS_W1.bbmodel'
sheet = ROOT/'Preview/w1_silhouette_sheet.png'
poses = ['dormant_folded', 'charged_bristled']
palette = {'alabaster_bone':'f7f6ed e4e6ed c4cbdd 919ab5', 'volcanic_obsidian':'121321 242738 393f57 515a75',
           'wylk_radiance':'8597de cdd9ff'}
textures, groups, nodes, cubes, moves = [], [], [], [], {}
def uid(s):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'veiah/w1/'+s))
for material, colors in palette.items():
    for i, color in enumerate(colors.split()):
        name = material+'_'+str(i)
        png = io.BytesIO()
        Image.new('RGB',(8,8),'#'+color).save(png,'PNG')
        textures.append(dict(name=name+'.png',uuid=uid(name),id=str(len(textures)),mode='bitmap',internal=True,
            width=8,height=8,uv_width=8,uv_height=8,source='data:image/png;base64,'+base64.b64encode(png.getvalue()).decode()))

def group(name, pivot=(0,0), move=None):
    groups.append(dict(name=name,uuid=uid(name),origin=[*pivot,0],rotation=[0]*3,visibility=True,export=True))
    nodes.append(dict(uuid=uid(name),children=[],isOpen=False))
    if move:
        moves[name] = move

def box(p, size, color, angle=0, tilt=0, bank=0):
    key = groups[-1]['name']+'_%02d'%len(nodes[-1]['children'])
    h = np.array(size)*.5
    nodes[-1]['children'].append(uid(key))
    cubes.append({'name':key,'type':'cube','uuid':uid(key),'from':(p-h).round(5).tolist(),'to':(p+h).round(5).tolist(),
        'origin':list(p),'rotation':[tilt,bank,angle],'box_uv':False,'autouv':0,'shade':True,
        'faces':{k:dict(texture=color,uv=[1,1,7,7]) for k in FACES}})

def bar(a,b,w,d,c,z=0,lap=.1,tilt=0,bank=0):
    x,y = np.subtract(b,a)
    box([*(np.add(a,b)*.5),z],(w,math.hypot(x,y)+lap,d),c,math.degrees(math.atan2(-x,y)),tilt,bank)

# Sweep a thick quill along a quadratic centreline, narrowing in both axes.
def plume(a,b,c,w,d,ink,vein=None):
    def pt(t):
        return (1-t)**2*np.array(a)+2*t*(1-t)*np.array(b)+t*t*np.array(c)
    ts = (0,.29,.491,.668,.804,.923,1)
    widths=[max(.32,w*r) for r in (1,.916,.706,.46,.246,.095)]
    def flank(t,width):
        if a[0]==b[0]==c[0]: return pt(t)
        x,y=pt(t+.01)-pt(t-.01)
        return pt(t)+np.array([-y,x])*(max(0,w*(1.45-1.475*t))-width)*.41/math.hypot(x,y)
    for j,(f,g) in enumerate(zip(ts,ts[1:])):
        width=widths[j]
        start=flank(f,width) if j>=2 else pt(f)
        end=flank(g,width) if j>=2 else pt(g)
        bar(start,end,width,max(.36,d*(1,.909,.718,.49,.294,.143)[j]),
            ink[min(j,len(ink)-1)],lap=(.32 if j<4 else .095),bank=(0,0,6,10,9,6)[j] if vein==0 else 0)
    if vein is not None:
        for s in (-1,1):
            bar(pt(.084),pt(.484),w*.55,.71,vein,s*(d*.5-.24),.2,-4*s,-9*s)
            bar(pt(.409),pt(.796),w*.302,.61,vein,s*(d*.352-.139),.18,-13*s,-9*s)

# Basalt keel and paired pressure ridges, exposed from underneath the coverts.
group('Volcanic_keel')
for a,b,w,d in [((0,0),(0,8),6.2,2.25),((0,7),(-.15,19),5.2,1.96),((-.15,18),(-.2,28),6.2,1.82),
                ((-.2,27),(-1.4,35),6.35,1.62),((-1.4,34),(-4.55,41),4.3,1.4)]:
    bar(a,b,w,d,4)
for s in (-1,1):
    for j,(x,y,l) in enumerate([(-2.1,4,6.5),(-1.9,8,6),(-1.9,12,6.9),(-2.12,16.5,7.1),(-2.15,20,5.82)]):
        bar((x+1.55,y),(x-.32,y+l),1.29,.74,5,s*1.01,.08,-3*s,17*s)
        bar((x+.22,y+3),(x-1.25,y+l+.44),.71,.59,6,s*.94,.08,-4*s,16*s)
    for x,y,u,v in [(.82,4,.03,11),(.4,10,-.42,15.6),(-.43,15.4,.65,21.3)]:
        bar((x,y),(u,v),1.29,.73,5,s*1.02,.34,0,-21*s)
    bar((.68,9.5),(.35,12.7),.34,.47,7,s*1.28)
    bar((.29,12.45),(-.19,13.65),.34,.45,8,s*1.29)

# One uninterrupted edge. Each strip is specified by its OUTER two corners.
group('Hawk_beak')
edge = [(5.9,3),(4.38,7),(3.33,12),(3.36,16),(4.65,21.7),(4.96,25.3),(4.53,29.4),
        (3.22,33.9),(1.18,38.1),(-1.46,41.98),(-4.73,45.27),(-8.01,47.67),(-10.34,48.86),(-11.87,49.42)]
for j,(a,b) in enumerate(zip(edge,edge[1:])):
    x,y = np.subtract(b,a)
    normal = np.array([-y,x])/math.hypot(x,y)
    for inset,w,d,col in [(0,.79,1.05,0),(.54,1.36,2.12,1)]:
        if j==12:
            if inset: continue
            w,d=.32,.41
        if j==11:
            w,d=(.71,1.18) if inset else (.48,.72)
        offset = normal*(inset+w*.5)
        bar(a+offset,b+offset,w,d,col,lap=(.81 if inset and j<4 else .23 if j<4 else .08))
for a,b,w,d in [((.45,22),(.42,29),6.46,2.01),((.43,28),(-1.16,35.7),6.2,1.98),
                ((-1,34),(-4.22,40.37),5.92,1.91),((-4.34,39.4),(-7.67,44.53),4.53,1.78),
                ((-7.25,43.64),(-9.05,46.81),2.28,1.5)]:
    bar(a,b,w,d,2)
plume((-6.5,42.41),(-9.65,47.36),(-11.66,49.09),2.33,1.86,[1,1,0])
for s in (-1,1):
    for a,b,w,z in [((3.84,23.1),(3.26,29.8),1.06,1.15),((3.28,29.7),(.47,37.38),1.16,1.13),
                    ((.42,37.22),(-4.14,43.21),1.23,1.05),((-4,43.06),(-8.11,46.47),1.07,.96),
                    ((-8,46.44),(-10.27,48.03),.59,.59)]:
        bar(a,b,w,.67,0,s*z,.17,-s,15*s)

# Only these longitudinal vanes travel. Short lower coverts gather furthest forward.
vanes = [((3.19,3.97),(-4,6.83),(-6.24,12.28),2.68,(-.31,14.56,21)),
         ((2.52,6.93),(-3.18,9.95),(-6.12,15.26),2.66,(-.98,15.02,24)),
         ((2.37,9.93),(-3.22,13.18),(-6.13,18.35),2.76,(-1.77,15.07,26)),
         ((2.27,12.98),(-3.04,16.32),(-6.57,21.84),2.86,(-2.24,14.85,26)),
         ((2.63,16.35),(-3.67,19.35),(-7.09,25.38),3.14,(-2.95,14.35,25)),
         ((3.29,20.04),(-3.89,23.59),(-7.6,29.98),3.58,(-3.25,13.1,23)),
         ((3.48,24.51),(-5.69,27.85),(-9.02,35.09),3.92,(-2.85,10.82,19)),
         ((2.5,29.25),(-7.4,32.8),(-10.31,40.67),4.14,(-2.29,7.09,14)),
         ((-.08,35.04),(-8.58,38.53),(-10.8,45.19),3.65,(-1.23,3.41,8))]
for j,(a,b,c,w,move) in enumerate(vanes):
    group('Remex_%02d'%(j+1),a,move)
    plume(a,b,c,w,3.48-j*.057,[2,1,1,0],0)

# Stationary interlace. Raised crossings alternate with buried returns on both cheeks.
group('Ivory_interlace')
for s in (-1,1):
    for j,(x,y,u,v,w) in enumerate([(-2.63,18.91,3.23,24.2,1.09),(-3.17,22.77,3.34,28.51,1.28),
            (-3.84,26.84,2.25,33.29,1.44),(-4.3,31.45,.57,37.36,1.56),(-5.77,36.71,-2.09,41.18,1.72)]):
        a,b=np.array((x,y)),np.array((u,v))
        bar(a,b,w,.83,1,s*(1.274-.036*j),.08,1*s,-6*s)
        mid=a+(b-a)*(.409 if j%2 else .64)
        bar(mid-(b-a)*.235,mid+(b-a)*.235,w,.73,1,s*(1.676-.039*j),.13,1*s,-3*s)
    for j in range(4):
        x,y = 2.62+.17*abs(j-2),6.44+j*3.25
        bar((x-2.08,y-1.48),(x-.49,y+1.96),.97,.83,6,s*1.043,.16,6*s,-10*s)
    for a,b,w in [((3.15,5.03),(2.21,10.26),1.09),((2.27,9.84),(2.13,15.78),.75),
                  ((2.13,15.5),(3.39,22.61),.85)]:
        bar(a,b,w,.85,2,s*1.02,.23,1*s,-8*s)
    bar((1.15,7.32),(.58,13.93),.71,.48,6,s*1.091,.15,1*s,-23*s)
    bar((.59,13.82),(1.52,19.67),.84,.53,5,s*1.199,.16,-2*s,17*s)
    bar((-.97,7.71),(-2.37,14.01),.58,.52,6,s*1.24,.08,2*s,19*s)

# Asymmetric quillons. Deep notches separate the four curved fingers of the black wing.
group('Nightwing')
for j,(a,b,c,w) in enumerate([((-.68,3.3),(-6.59,3.17),(-7.98,8.95),2.92),
        ((-.89,2.66),(-8.84,1.46),(-11.76,7.12),3.46),((-1.3,1.25),(-8.91,-.86),(-12.13,2.26),3.06),
        ((-1.13,.36),(-6.32,-3.51),(-9.74,-1.67),2.53)]):
    plume(a,b,c,w,3.53-.24*j,[5,4,5,5,6],6)
plume((-2.6,.58),(-5.6,-1.84),(-5.91,-4.73),1.49,2.11,[4,5])
group('Moon_fang')
plume((2.32,5.62),(9.87,1.68),(7.18,-7.55),3.76,3.07,[1,0],0)
plume((2.12,3.1),(5.35,1.57),(5.81,-3.74),2.08,2.67,[2,1,0])
group('Cathedral')
box((0,2.24,0),(4.95,5.5,3.75),5)
for s in (-1,1):
    for m in (-1,1):
        for i in range(3):
            a,b=(m*.29,-.5+i*1.37),(m*(5.65-i*1.05)-(.86 if m>0 and i==2 else .38 if m>0 else 0),3.43+i*1.64)
            bar(a,b,1.26-i*.14,1.34,1+i%2,s*(1.79+.095*i),.1,-5*s,m*s*12)
            bar(b,(b[0]+m*.61,b[1]+.79),.41,.91,1,s*(1.67+.102*i),.33,-11*s)
        bar((m*.14,-.83),(m*1.87,2.36),.82,.84,0,s*2.42,.18,6*s)
        bar((m*1.87,2.27),(m*.26,6.92),.75,.81,1,s*2.53,.19,-3*s)
        bar((m*.46,4.79),(m*.16,8.45),.49,.83,0,s*2.27,.1,-9*s)
    box((0,2.42,2.29*s),(2.92,2.92,1.13),4,45)
    box((0,2.42,2.72*s),(1.84,1.84,.52),6,45)
    box((0,2.42,2.79*s),(1.41,1.41,.58),8,45,0,s*18)
    box((0,2.42,2.98*s),(.95,.95,.43),9,45,0,-s*18)

group('Ossuary_grip')
box((0,-6.49,0),(1.45,12.61,1.46),4)
for y in (-.89,-12.66):
    box((0,y,0),(2.35,.87,2.37),5,0,0,22.5)
    box((0,y,0),(2.5,.39,2.47),3,0,0,22.5)
# Two offset helical ribs wrap all the way around the square tang.
for hand in (-1,1):
    def rib(i):
        t = hand*math.pi*.5*i+1.07+hand*.94
        return np.array([1.14*math.cos(t),-12.39+.706*i,1.14*math.sin(t)])
    for i in range(16):
        a,b=rib(i),rib(i+1)
        x,y,z=b-a
        box((a+b)/2,(.81,np.linalg.norm(b-a)+.31,.79),1 if hand==1 else 3,
            math.degrees(math.atan2(-x,y)),math.degrees(math.atan2(z,math.hypot(x,y))))
group('Reliquary_spear')
plume((0,-12.8),(0,-16.46),(0,-20.71),2.39,2.21,[5,6,5])
for m in (-1,1):
    plume((m*.16,-15.99),(m*1.43,-14.48),(m*2.16,-12.25),1.15,1.74,[3,2,1])
    box((0,-14.27,m*1.02),(1.57,1.57,.63),4,45)
    box((0,-14.27,m*1.32),(.91,.91,.44),8,45)
    bar((0,-15),(0,-17.93),.45,.58,3,m*.87,.06,-9*m)

def pose(name):
    tracks = {}
    for part,(dx,dy,rz) in moves.items():
        keys=[]
        for channel,v in [('position',[dx,dy,0]),('rotation',[0,0,rz])]:
            value = dict(zip('xyz',map(str,v if name==poses[1] else [0]*3)))
            keys.append(dict(channel=channel,time=0,interpolation='linear',data_points=[value],uuid=uid(name+part+channel)))
        tracks[uid(part)]=dict(name=part,type='bone',keyframes=keys)
    return dict(name=name,uuid=uid(name),loop='hold',length=1,animators=tracks)
project = dict(meta=dict(format_version='5.0',model_format='free',box_uv=False),name='Blazing Veiah  /  炽光剑维亚  /  W1',
    model_identifier='zohshia_gs_w1',resolution=dict(width=8,height=8),elements=cubes,groups=groups,outliner=nodes,
    textures=textures,animations=list(map(pose,poses)))
model.write_text(json.dumps(project,ensure_ascii=False,separators=(',',':')),encoding='utf8')
scene = BBScene(model)
print(len(scene.elements),'cubes',list(scene.clips),flush=True)

# Orthographic matte study, computed from the saved model, including its pose tracks.
def view(state, size, axis=(0,0,1), roll=0, focus=None, span=None, bg=(83,94,114)):
    quads,verts=scene.collect_quads(poses[state])
    rot=matrix_zyx(0,0,roll)@np.array(build_camera_basis(np.array(axis,dtype=float)))
    pts=verts@rot.T
    w,h=size
    mid=(pts.min(0)+pts.max(0))/2 if focus is None else rot@focus
    scale=h/span if span else .946*min(w/np.ptp(pts[:,0]),h/np.ptp(pts[:,1]))
    depth=np.full((h,w),-1000,dtype='f')
    rgb=np.empty((h,w,3),dtype='uint8')
    Y,X=np.ogrid[-1:1:h*1j,-1:1:w*1j]
    rgb[:]=np.array(bg)+(10-14*(X*.78)**2-13*(Y+.15)**2)[...,None]
    for q,uv,idx in quads:
        p=q@rot.T-mid
        u,v=p[1]-p[0],p[3]-p[0]
        det=u[0]*v[1]-u[1]*v[0]
        if det<1e-6: continue
        x,y=(p[:,:2]*[scale,-scale]+[w/2,h/2]).T
        a,b=max(0,int(x.min())),min(w,int(x.max())+1)
        c,d=max(0,int(y.min())),min(h,int(y.max())+1)
        if a>=b or c>=d: continue
        dx=(np.arange(a,b)+.5-x[0])/scale
        dy=(y[0]-np.arange(c,d)[:,None]-.5)/scale
        l=(dx*v[1]-dy*v[0])/det
        r=(dy*u[0]-dx*u[1])/det
        z=p[0,2]+u[2]*l+v[2]*r
        mask=(l>=0)&(r>=0)&(l<=1)&(r<=1)&(z>depth[c:d,a:b])
        depth[c:d,a:b][mask]=z[mask]
        n=np.cross(u,v)
        nx,ny,nz=n/np.linalg.norm(n)
        light=.37+.55*max(0,.73*nz+.54*ny-.45*nx)+.175*nz+.24*max(0,nx+.4*ny)
        rgb[c:d,a:b][mask]=np.clip(scene.textures[idx]['arr'][0,0,:3]*light,0,255)
    # Small contact shadows reveal interlaced surfaces even in the axial views.
    y,x=np.where(depth>-999)
    occlusion=np.zeros(len(y),dtype='f')
    for t in range(12):
        r=scale*(.09,.24,.51)[t%3]
        delta=depth[(y+round(r*math.cos(t*2.4)))%h,(x+round(r*math.sin(t*2.4)))%w]-depth[y,x]
        occlusion+=np.clip((delta-.04)*3,0,1)*np.clip(1-delta*.16,0,1)
    rgb[y,x]=(rgb[y,x]*(1-.058*occlusion[:,None]))
    return Image.fromarray(rgb)

board=Image.new('RGB',(2880,1860),'#151b29')
draw=ImageDraw.Draw(board)
def label(x,y,txt,sz=26,color='#ced8ee',face='Arial Bold.ttf'):
    try:
        font=ImageFont.truetype('/System/Library/Fonts/Supplemental/'+face,sz)
    except OSError:
        font=ImageFont.truetype('DejaVuSerif.ttf' if 'Georgia' in face else 'DejaVuSans.ttf',sz)
    draw.text((x,y),txt,font=font,fill=color,anchor='lm')
def panel(rect,title,state,*args,**kwargs):
    x,y,w,h=rect
    frame=view(state,(w*2,(h-60)*2),*args,**kwargs)
    board.paste(frame.resize((w,h-60),Image.Resampling.LANCZOS),(x,y+60))
    label(x+4,y+30,title)
label(42,63,'Blazing Veiah',70,'#f6f5ed','Georgia.ttf')
label(532,70,'10    /    ZOH SHIA    +    GREAT SWORD',26,'#a7b5d2')
label(2140,70,'W1     /     SILHOUETTE      •      %d CUBES      /      0 MESHES'%len(cubes),23)
draw.line((40,120,2840,120),fill='#53607a',width=2)
panel((40,137,1030,1683),'01    /    LEVEL 3      •      CHARGED',1,(-.5,.195,1),16.8,bg=(89,99,121))
panel((1086,137,491,1683),'02    /    DORMANT      +Z',0)
panel((1593,137,491,1683),'03    /    DORMANT      −Z',0,(0,0,-1))
panel((2100,137,164,1683),'04    /    +X',0,(1,0,0))
panel((2280,137,560,690),'05    /    WING GUARD',0,(.16,.16,1),-8,(-1.8,1.1,0),26.75)
panel((2280,840,560,754),'06    /    HAWK BEAK',0,(.23,.17,1),-9,(-5.56,41.37,0),20.5)
panel((2280,1607,560,213),'07    /    CROWN      +Y',0,(0,1,0))
board.save(sheet)
