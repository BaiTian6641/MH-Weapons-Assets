#!/usr/bin/python3
"""Blazing Gariel | W1. Control points follow the supplied gimmick_04 profile."""
import base64, io, json, sys, uuid
from math import atan2, cos, degrees, hypot, radians, sin
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root/'_inputs'))
import preview_bbmodel_fast as bb
from preview_pbr import camera, raster, visibility

model = root/'Model/ZohShia_HH_W1.bbmodel'
B, I, S, O, V, D, L = range(7)
colors = 'e4e4e6 f9f6ec bbc1d4 121420 30354c 555e9d c5d1ff'.split()
palette = Image.new('RGB',(112,16))
for i,c in enumerate(colors):
    palette.paste('#'+c,(16*i,0,16*i+16,16))
buf = io.BytesIO()
palette.save(buf,'PNG')
swatch = dict(name='alabaster_bone · volcanic_obsidian · wylk_radiance.png',internal=True,
              width=112,height=16,uv_width=112,uv_height=16,visible=True,id='0',path='',
              source='data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode())
elements, groups, tree = [], [], []
def uid(name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL,'Gariel/W1/'+name))
def xyz(x,y,z=0):
    return np.array([x-340,354-y,z],float)/12.5
def group(name,pivot=(340,354,0)):
    groups.append(dict(name=name,uuid=uid(name),origin=xyz(*pivot).tolist(),rotation=[0]*3,isOpen=False))
    tree.append(dict(uuid=uid(name),children=[]))

def rib(name,path,width,depth,z=0,color=B,roll=0,lap=3):
    """Oriented solid with the local X axis along each span and roll across the bevel."""
    def at(v):
        return v[i] if isinstance(v,(list,tuple)) else v
    for i,(a,b) in enumerate(zip(path,path[1:])):
        p,q = [xyz(*pt) if len(pt)==3 else xyz(*pt,at(z)) for pt in (a,b)]
        x,y,h = q-p
        size = np.array([np.linalg.norm(q-p)+lap/12.5,at(width)/12.5,at(depth)/12.5])
        rot = [at(roll),-degrees(atan2(h,hypot(x,y))),degrees(atan2(y,x))]
        mid = (p+q)/2
        u = 16*at(color)
        label = f'{name}_{len(elements):03}'
        e = dict(name=label,uuid=uid(label),type='cube',autouv=0,box_uv=False,origin=mid.tolist(),
                 rotation=rot,to=(mid+size/2).tolist(),faces={f:dict(texture=0,uv=[u+2,2,u+14,14]) for f in bb.FACES})
        e['from'] = (mid-size/2).tolist()
        elements.append(e)
        tree[-1]['children'].append(e['uuid'])

# Five buttresses curve through both tiers and diminish to unequal swept finials.
group('Cathedral')
roots = [(151,367),(161,320),(183,282),(204,257),(231,240)]
knees = [(77,367),(98,313),(129,272),(163,235),(199,204)]
peaks = [(45,365),(66,300),(98,254),(137,212),(179,184)]
tips = [(-2,361),(12,279),(41,216),(93,170),(151,151)]
def mix(a,b,f,bend):
    x,y = np.subtract(b,a)
    return (a[0]+x*f-y*bend,a[1]+y*f+x*bend)
for r,k,p,t in zip(roots,knees,peaks,tips):
    path = [(*r,0),(*mix(r,k,.52,-.075),5),(*k,6),(*p,2),(*mix(p,t,.36,.055),2),
            (*mix(p,t,.68,.043),0),(*t,-3)]
    rib('Lancet',path,[19,13,12,13,8,4],[33,26,20,18,12,7],color=[B,I,B,I,I,I],lap=3)
for row in [knees,peaks]:
    for a,b in zip(row,row[1:]):
        rib('Ogee',[a,mix(a,b,.27,-.175),mix(a,b,.73,-.175),b],[12,7,12],
            17 if row is peaks else 22,2 if row is peaks else 5,I,lap=3)

# The shell closes the back of the pierced soundboard, bulging towards the eye.
def fan(r,a,z=0):
    return (321-r*cos(radians(a)),360+.81*r*sin(radians(a)),z)
group('Wing_shell')
for a in range(-45,46,15):
    rib('Soundbox',[fan(39,a,3),fan(164,a,3)],40,30,color=O)
    rib('Scapular',[fan(55,a,-29),fan(110,a,-28),fan(169,a,-15)],[38,46],[28,21],color=B,roll=-7)
    rib('Covert',[fan(66,a,-41),fan(105,a,-39),fan(158,a,-24)],[22,28],[14,12],color=I,roll=12)
group('Soundboard')
for radius,count,angle,w in [(166,6,51,16),(121,6,51,11),(79,5,46,11),(39,3,43,15)]:
    rib('Fan arch',[fan(radius,a,13) for a in np.linspace(-angle,angle,count+1)],w,34,color=B,lap=5)
for lo,hi,count,sweep in [(121,166,6,51),(79,121,5,46),(39,79,2,32)]:
    step = sweep/count
    for j in range(count+1):
        a = (2*j-count)*step
        rib('Stem',[fan(lo+8,a,13),fan(hi+1,a,13)],16 if count==6 else 11,34,color=B,lap=4)
        for side in [-1,1]:
            if (j==0 and side<0) or (j==count and side>0):
                continue
            rib('Fork',[fan(lo-3,a+step*side*.9,13),fan(lo+20,a,13)],11,34,color=B,lap=4)
            if count==6:
                rib('Lip',[fan(hi-20,a,13),fan(hi,a+side*step*.7,13)],11,34,color=B,lap=3)
for s in [-1,1]:
    rib('Fan return',[(210,360+s*106),(245,360+s*69),(272,360+s*44),(288,360+s*23)],
        [24,23,24],34,13,B,lap=7)
    rib('Vane',[(241,360+s*92),(302,360+s*32)],30,38,11,B,lap=6)

group('Crescent')
# The cutting edge follows one long tangent chain. Paired chamfers slope into a thin keel.
edge = [(57,365),(85,408),(128,450),(179,481),(232,499),(286,503),(337,496),(372,483),(397,465)]
rib('Edge',edge,[13,15,16,16,15,13,12,6],[15,15,14,13,12,11,9,6],color=I,lap=3)
for s in (-1,1):
    rib('Grind',[(66,363),(97,402),(136,439),(183,468),(235,486),(284,490),(330,483),(369,478)],
        [20,29,32,33,34,29,14],[18,20,22,23,23,19,12],[10*s,14*s,16*s,17*s,17*s,14*s,8*s],I,25*s,5)
rib('Sickle',[(83,383),(134,383),(167,431),(215,469),(289,461),(329,460)],
    [33,37,32,38,31],[37,47,48,51,38],lap=8)
rib('Heel',[(111,399),(160,440),(213,469)],30,47,0,B,lap=10)
rib('Cove',[(270,443),(318,433),(369,418),(424,411),(473,406),(534,402)],
    [48,43,34,39,42,39],[56,59,55,45,37,33],lap=7)
rib('Barb',[(322,447),(338,465),(363,473),(384,469)],[25,21,12],[34,26,13],color=B,lap=4)
rib('Shoulder',[(210,258),(264,248),(305,253),(361,275),(426,297),(488,307),(548,306)],
    [35,39,40,43,39,34],[44,49,57,54,43,35],lap=8)
rib('Breast',[(220,261),(287,269),(342,287)], [30,44],[45,62],lap=9)
for s in [-1,1]:
    rib('Throat',[(264,360-s*74),(318,354-s*60),(390,352-s*40),(420,349-s*29)],
        [34,35,39],[64,69,56],lap=10)
    rib('Waist',[(395,351-s*26),(412,350-s*17),(413,350)], [33,24],[49,45],lap=6)
    rib('Flute',[(222,360-s*106,19),(301,355-s*85,28),(369,354-s*56,26),(453,354-s*48,17)],
        [19,23,16],[10,13,10],color=I,roll=s*12)
    rib('Rear mantle',[(192,360-s*64,-20),(269,354-s*88,-30),(342,354-s*63,-35),(425,354-s*43,-19)],
        [44,40,32],[20,23,20],color=B,roll=-s*13,lap=6)
rib('Lower lip',[(286,420),(370,402),(439,395),(544,389)],17,[55,46,36],color=I,lap=5)
rib('Upper lip',[(372,314),(446,321),(548,319)],12,[46,36],color=I)

group('Oculus')
rib('Deep well',[(277,355),(410,355)],67,39,-14.5,O)
for s in [-1,1]:
    def arch(points,z):
        return [(x,354+s*y,z) for x,y in points]
    rib('Socket',arch([(275,20),(305,36),(334,46),(382,30),(418,14)],0),
        [26,30,29,26],76,color=B,lap=8)
    for side in [1,-1]:
        rib('Eyelid',arch([(280,0),(302,26),(329,39),(357,32),(413,0)],36*side),
            [13,11,11,10],16,color=I if side>0 else S,roll=s*side*17,lap=4)
        rib('Iris',arch([(312,0),(332,13),(354,0)],12 if side>0 else -39),9,16,color=D)
    rib('Kohl',arch([(282,0),(309,25),(333,30),(359,22),(408,0)],11),12,17,color=V,lap=5)
    rib('Tracery',arch([(296,23),(316,4),(344,20),(385,0)],23),[5,4,5],9,color=S)
    rib('Lace',arch([(308,29),(333,13),(369,22)],28),[3.8,3.6],8,color=I)
    rib('Crust',arch([(282,0),(320,24),(350,23),(399,0)],-37),10,14,color=O,lap=5)
for z in [14,-40]:
    rib('Wylk',[(321,356),(345,352)],13,20,z,L)
    rib('Slit',[(334,345),(331,363)],5,7,z+(10 if z>0 else -10),O)

group('Tuning_comb')
rib('Ridge',[(530,297),(590,294),(634,286),(671,268),(692,260)],[16,14,12,7],[28,24,18,11],color=I)
rib('Sill',[(530,318),(604,315),(654,310),(688,284)],[13,14,8],[31,25,15],color=B)
for j in range(6):
    x = 541+j*22
    rib('Key',[(x,318-j*1.4),(x+14+j*1.7,294-j*j*.99)],11,25-j,roll=-12)

group('Volute')
coil = [(549,393),(552,419),(565,435),(587,436),(606,424),(627,388),(662,330),(692,298),(730,292)]
rib('Scroll',coil,[19,23,25,27,29,32,34,29],[27,31,34,36,35,35,34,31],color=O,lap=8)
rib('Curl',[(546,402),(564,395),(580,404),(577,417),(565,414)],[16,13,11,8],27,color=O,lap=4)
rib('Purfling',[(559,420),(578,430),(600,420),(625,378),(665,317),(700,292)],
        [5,7,8,8,6],7,16,V,lap=3)
rib('Nut',[(527,418),(544,380)],12,40,color=S)
rib('Spine',[(692,296),(730,292)],26,36,color=O,lap=5)
group('Grip_fold',(724,291,-14))
rib('Grip',[(720,291),(759,291),(816,293),(864,286),(909,266),(944,251),(965,246)],
    [27,26,24,17,11,6],[29,26,24,18,12,7],color=O,lap=5)
rib('Horn',[(826,294),(864,265),(895,259),(915,264)],[13,10,6],[16,14,10],color=O)
rib('Arris',[(733,283,13),(760,283,12),(813,285,11),(857,280,10)],6,5,color=V)

group('Ivory_courses')
for a,b in [((214,326),(672,316)),((211,376),(652,346)),((219,413),(638,371)),((239,451),(616,399))]:
    rib('Silk',[a,b],2.65,2.65,46,I,lap=0)
    for pt,z in [(a,22),(b,14)]:
        x,y = pt
        rib('Seat',[(x-6,y+1),(x+6,y-1)],7,47-z,(47+z)/2,B)

poses = []
for name,angle in [('unfolded_playing',0),('folded_sheathed',175)]:
    key = dict(uuid=uid(name+'/key'),time=0,channel='rotation',interpolation='step',
               data_points=[dict(x='0',y=str(angle),z='0')])
    track = dict(name='Grip_fold',type='bone',keyframes=[key])
    poses.append(dict(name=name,uuid=uid(name),loop='hold',length=1,animators={uid('Grip_fold'):track}))
project = dict(meta=dict(format_version='5.0',model_format='free',box_uv=False),
    name='Blazing Gariel · 炽光笛加百列 · W1',model_identifier='zohshia_hh_w1',
    resolution=dict(width=112,height=16),elements=elements,groups=groups,outliner=tree,
    animations=poses,textures=[dict(swatch,uuid=uid('palette'))])
model.write_text(json.dumps(project,ensure_ascii=False,separators=(',',':')))
scene = bb.BBScene(model)
print(len(scene.elements),'cubes',list(scene.clips),flush=True)

# Read back each held pose. Only flat swatches and directional matte light are used.
def shade_edges(mask,hits,scale):
    # Sample depth above each face in a small neighbourhood for matte contact shadows.
    y,x = np.nonzero(mask)
    z = np.full(mask.shape,-1000,dtype='f')
    z[mask] = hits[:,2]
    dark = np.zeros(len(x),dtype='f')
    for j in range(20):
        r = (.13,.28,.53,1.03,1.76)[j%5]
        u,v = round(scale*r*cos(2.4*j)),round(scale*r*sin(2.4*j))
        d = z[(y+v)%len(z),(x+u)%z.shape[1]]-hits[:,2]
        above = hits[:,11]*(u/scale)-hits[:,12]*(v/scale)+d*hits[:,13]
        dark += (above/np.sqrt(r*r+d*d)-.07).clip(0,1)*(1-abs(d)*.22).clip(0,1)
    z.fill(0)
    z[mask] = dark*12
    return np.asarray(Image.fromarray(z.astype('B')).filter(ImageFilter.GaussianBlur(1.4)))[mask]/255

def photo(w,h,angles,fold=False,detail=None):
    quads,_ = scene.collect_quads(poses[int(fold)]['name'])
    rot = bb.matrix_zyx(*angles)
    qs = [(p@rot.T,uv,k) for p,uv,k in quads]
    view = camera([0,0,1],qs,w,h,1.08)
    if detail:
        x,y,span = detail
        cx,cy,_ = rot@xyz(x,y)
        k = w*12.5/span
        view = np.diag([k,-k,1]),np.array([w/2-k*cx,h/2+k*cy,0])
        qs = [q for q in qs if (abs(q[0][:,:2].mean(0)-[cx,cy]) <
              np.array([w,h])/(2*k)+np.ptp(q[0][:,:2],axis=0)/2).all()]
    mask,hits = raster(qs,view,w,h)
    n = hits[:,11:]
    lamp = np.array([-.48,.69,.54])
    light = visibility(qs,hits[:,:3],n,lamp).ravel()
    value = .46 + .21*n[:,2]+(.23+.21*light)*(n@lamp).clip(0,1)+.22*(n@[.9,.25,.3]).clip(0,1)
    value *= 1-shade_edges(mask,hits,view[0][0,0])
    u,v = hits[:,3:5].astype(int).T
    pixels = scene.textures[0]['arr'][v,u,:3]
    grid = np.linspace(-1,1,h)[:,None]**2 + np.linspace(-1,1,w)[None,:]**2*.53
    rgb = ([95,108,134]-grid[:,:,None]*22).astype('B')
    rgb[mask] = (pixels*value[:,None]).clip(0,255).astype('B')
    return Image.fromarray(rgb)

sheet = Image.new('RGB',(3240,2960),'#141a29')
draw = ImageDraw.Draw(sheet)
def text(x,y,copy,size,font='Menlo.ttc',color='#c3ceea',anchor='lt'):
    face = ImageFont.truetype('/System/Library/Fonts/'+font,size)
    draw.text((x,y),copy,fill=color,font=face,anchor=anchor)
text(58,36,'Blazing Gariel',86,'Supplemental/Baskerville.ttc','#f9f6ee')
text(622,62,'炽光笛加百列',39,'Supplemental/Songti.ttc')
text(3180,66,'08   /   ZOH SHIA     •     HUNTING HORN     /     W1    '+str(len(elements))+' CUBES',30,anchor='rt')
def panel(x,y,w,h,title,tag,*args):
    sheet.paste(photo(w*2,h*2,*args).resize((w,h),Image.Resampling.LANCZOS),(x,y))
    text(x+4,y+h+17,title,36,'Supplemental/DIN Alternate Bold.ttf','#faf6ed')
    text(x+w-4,y+h+20,tag,25,anchor='rt')
panel(54,155,1830,868,'Blazing Gariel','01   /   PLAYING   ·   THREE-QUARTER',(-18,32,16))
panel(1910,155,1276,868,'Grip folded behind the spine','02   /   SHEATHED   ·   175°',(-25,155,-9),True)
panel(54,1111,1553,631,'Harp and soundboard','03   /   FRONT   +Z',(0,0,0))
panel(1633,1111,1553,631,'Wing shell','04   /   REAR   −Z',(0,180,0))
panel(54,1830,3132,348,'Edge profile','05   /   TOP   +Y',(90,0,0))
panel(54,2266,1026,608,'Cathedral crown','06   /   LANCETS',(-11,16,-18),False,(126,276,468))
panel(1107,2266,1026,608,'Recessed eye','07   /   FILIGREE',(8,-10,0),False,(335,355,247))
panel(2160,2266,1026,608,'Crescent','08   /   RETURN BEVEL',(18,12,7),False,(229,436,416))
sheet.save(root/'Preview/w1_silhouette_sheet.png')
