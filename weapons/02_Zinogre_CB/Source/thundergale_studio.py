"""W2 contact sheets and a title-free studio portrait from saved Blockbench poses."""
from copy import copy
from pathlib import Path
import math
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

import preview_bbmodel_fast as bb
import preview_pbr as pbr
from build_zinogre_cb_v3 import uid, camera_quads, HAND, HUB, ZERO
from thundergale_motion import IDLE, CHARGE, MORPH, SAED, RETURN


def backdrop(w,h):
    y,x = np.ogrid[0:1:510j,0:1:460j]
    pool = np.exp(-6.4*(x-.52)**2-4.45*(y-.47)**2)
    blue = np.exp(-8.8*(x-.49)**2-12*(y-.23)**2)
    warm = np.exp(-12*(x-.21)**2-19*(y-.82)**2)
    rgb = [6,9,17]+pool[...,None]*[37,50,59]+blue[...,None]*[4,16,21]+warm[...,None]*[18,9,5]
    return Image.fromarray(rgb.astype("B")).resize((w,h),Image.Resampling.BICUBIC)


def ambient(mask,hits,scale):
    y,x = np.nonzero(mask)
    depth = np.full(mask.shape,-1000.,np.float32)
    depth[mask] = hits[:,2]
    shadow = np.zeros(len(hits),np.float32)
    for i in range(21):
        r = (.13,.45,1.13)[i%3]
        dx,dy = round(r*scale*math.cos(i*2.4)),round(r*scale*math.sin(i*2.4))
        dz = depth[(y+dy).clip(0,len(depth)-1),(x+dx).clip(0,depth.shape[1]-1)]-hits[:,2]
        value = (dx*hits[:,11]-dy*hits[:,12])/scale+dz*hits[:,13]
        shadow += (value/np.hypot(r,dz)-.053).clip(0,1)*(1-abs(dz)/5.3).clip(0,1)
    ao = np.zeros(mask.shape,"B")
    ao[mask] = np.minimum(172,shadow*14.8)
    smooth = Image.fromarray(ao).filter(ImageFilter.GaussianBlur(max(.68,.026*scale)))
    return np.asarray(smooth)[mask,None].astype("f")/255


class Studio:
    def __init__(self,scene,folder):
        self.scene = scene
        self.maps = {k:np.asarray(Image.open(folder/(k+".png"))) for k in
                     ("albedo","height","normal","roughness","metallic","emissive","mer")}
        self.film = scene.textures[1]["arr"].reshape(8,128,128,4)

    def pose(self,clip=IDLE,f=0,only=None,follow=True):
        scene = copy(self.scene)
        if only:
            branches = scene.bb["outliner"][0]["children"]
            root = dict(scene.bb["outliner"][0],children=[n for n in branches if n["uuid"]==uid(only)])
            scene.bb = dict(scene.bb,outliner=[root])
        quads, _ = scene.collect_quads(clip,f/24)
        if follow:
            # Track the weapon while leaving all internal motion visible.
            tracks = scene.clips[clip]["root"]
            r = bb.matrix_zyx(*bb.eval_channel(tracks["rotation"],f/24,ZERO))
            t = bb.eval_channel(tracks["position"],f/24,ZERO)
            quads = [((p-t)@r,uv,k) for p,uv,k in quads]
        return quads

    def view(self,w,h,direction=(0,0,1),roll=0,clip=IDLE,f=0,margin=1.075,crop=None,
             quads=None,**pose):
        if quads is None:
            quads = self.pose(clip,f,**pose)
        q = camera_quads(quads,direction,roll)
        if crop is None:
            view = pbr.camera([0,0,1],q,w,h,margin)
        else:
            focus,span = crop
            center = camera_quads([(np.array(focus),None,None)],direction,roll)[0][0]
            zoom = w/span
            extent = np.array([w,h])/(2*zoom)
            q = [t for t in q if np.all(t[0].max(0)[:2]>center[:2]-extent)
                 and np.all(t[0].min(0)[:2]<center[:2]+extent)]
            view = np.diag([zoom,-zoom,1]),np.array([w/2-center[0]*zoom,h/2+center[1]*zoom,0])
        mask,data = pbr.raster(q,view,w,h)
        maps = self.maps.copy()
        maps["emissive"] = np.zeros_like(maps["emissive"])
        maps["emissive"][:128,:128] = self.film[math.floor(10*f/24)%8,:,:,:3]
        return q,float(view[0][0,0]),mask,data,maps

    def shot(self,w,h,*args,**kw):
        quads,scale,mask,data,maps = self.view(w,h,*args,**kw)
        x,y = data[:,3:5].astype(int).T
        color,light = np.empty((2,len(data),3),"f")
        # Work in bands for the high resolution hero. Use the same lights for
        # both weapons so bevel changes still come from their actual surfaces.
        for i in range(0,len(data),500000):
            s = slice(i,i+500000)
            color[s],light[s] = pbr.shade(quads,data[s],np.array([0.,0.,1.]),maps,
                                          np.array([0.,0.,-1.e6]))
        base = (maps["albedo"][y,x,:3].astype("f")/255)**2.2
        rough = maps["roughness"][y,x,None].astype("f")/255
        n = data[:,11:]
        strip = (n@[.89,.34,-.19]).clip(0,1)[:,None]
        bounce = (n@[.54,-.72,.47]).clip(0,1)[:,None]
        fill = (n@[.04,.38,.89]).clip(0,1)[:,None]
        color += (base**.67)*(.17*fill*[.73,.97,1.14]+.22*bounce*[1,.72,.46])
        color += (base**.48)*strip**2*(1-rough*.53)*[.16,.35,.51]
        skim = (n@[.98,-.12,-.12]).clip(0,1)[:,None]
        color += (.027+.14*(1-rough))*skim**3*[.44,.82,1.1]
        color *= (.955-ambient(mask,data,scale))*[1.03,1.017,.995]
        live = light.any(1)
        color[live] = light[live]*1.96
        excess = (color-.61).clip(0)
        mapped = np.minimum(.61,color)+.39*excess/(excess+.39)
        encoded = np.where(mapped<.00313,mapped*12.92,1.055*mapped**(1/2.4)-.055)
        rgb = np.array(backdrop(w,h))
        rgb[mask] = np.rint((255*encoded).clip(0,255)).astype("B")
        im = Image.fromarray(rgb)
        if live.any():
            halo = np.zeros_like(rgb)
            halo[mask] = (light*210).astype("B")
            for radius,strength in ((.24,.48),(.78,.32)):
                blur = Image.fromarray(halo).filter(ImageFilter.GaussianBlur(scale*radius))
                im = ImageChops.add(im,blur.point(lambda x:x*strength))
        return im


PAPER,WHITE,GOLD,GREY,CYAN = "#0c151f","#f0f0ea","#e6aa68","#a8bcce","#74d6db"


def text(page,xy,content,size,ink=WHITE,font="label",anchor="lm"):
    names = {"title":"Baskerville.ttc","label":"DIN Alternate Bold.ttf",
             "regular":"Arial.ttf","mono":"Menlo.ttc"}
    for folder in ("/System/Library/Fonts/Supplemental","/System/Library/Fonts"):
        path = Path(folder)/names[font]
        if path.exists():
            face = ImageFont.truetype(str(path),size)
            break
    else:
        face = ImageFont.load_default(size)
    ImageDraw.Draw(page).text(xy,content,font=face,anchor=anchor,fill=ink)


def sheet(w,h,section,legend):
    page = Image.new("RGB",(w,h),PAPER)
    text(page,(46,81),"Despot’s Thundergale",76,font="title")
    text(page,(815,86),"02    /    ZINOGRE    CHARGE BLADE",29,GOLD)
    text(page,(w-46,66),section,36,anchor="rm")
    text(page,(w-46,112),legend,22,GREY,"mono","rm")
    return page


def panel(page,image,x,y,title,tag):
    page.paste(image,(x,y))
    text(page,(x+4,y+image.height+42),title,34)
    text(page,(x+image.width-4,y+image.height+42),tag,21,CYAN,"mono","rm")


def portrait(s):
    # Arrange the two dormant assemblies at equal scale. Aim the fork and
    # crown into separate negative spaces and retain a single lighting pass.
    quads = []
    for group,eye,roll,offset in (
            ("sword_root",(-.18,-.12,1),-13,(-8.27,11.8,-3)),
            ("shield_hub",(-.39,-.225,1),-32,ZERO)):
        q = camera_quads(s.pose(only=group),eye,roll)
        points = np.vstack([p for p,_,_ in q])
        center = (points.max(0)+points.min(0))/2
        quads.extend((p-center+offset,uv,t) for p,uv,t in q)
    image = s.shot(2916,3564,quads=quads,margin=1.095)
    return image.resize((2592,3168),Image.Resampling.LANCZOS)


def showcase(s):
    page = sheet(3336,2552,"FORM AND DETAIL","430 cubes    /    4 px per BB")
    w,h = 1064,1074
    shots = [
        ("Sword & shield","01   /   FRONT  +Z",(0,0,1),0,IDLE,0,None,None),
        ("Five dormant phials","02   /   REAR  −Z",(0,0,-1),0,IDLE,0,"shield_hub",None),
        ("Transverse grip & forearm cuff","03   /   OPEN",(.8,.36,-1),-5,IDLE,0,
         "shield_hub",((.36,19.96,-1.46),14.8)),
        ("Fork guard & woven hilt","04   /   CLOTH",(-.36,.14,1),-8,IDLE,0,
         "sword_root",((-19.18,16.7,.3),17.25)),
        ("Amber horn & thunder mane","05   /   BROW",(-.23,-.26,1),-8,IDLE,0,
         "shield_hub",((-.38,23.12,4.1),17.95)),
        ("Charged axe","06   /   SAED",(.18,.09,1),131,SAED,48,None,None)
    ]
    for i,(title,tag,eye,r,clip,f,part,crop) in enumerate(shots):
        img = s.shot(w,h,eye,r,clip,f,only=part,crop=crop,margin=1.09)
        panel(page,img,48+(w+24)*(i%3),166+1178*(i//3),title,tag)
    return page


def motion_strip(s):
    page = sheet(3720,1628,"SWORD TO AXE","24 fps    /    5 clips")
    rows = [
        ("01   Ready",IDLE,0,(-.32,-.09,1),5,"Dormant chambers",
         (0,0,-1),90,((-3.58,19.95,0),10.3),"shield_hub"),
        ("02   Dock",CHARGE,62,(.19,-.23,-1),-16,"Fork entering the guide",
         (.17,.16,-1),90,((0,13.97,-.32),14.9),None),
        ("03   Close & split",MORPH,28,(-.26,.08,-1),16,"Grip and cuff seated",
         (-.44,.3,-1),-90,((-4.46,16.76,-.46),10.1),"shield_hub"),
        ("04   Axe lock",MORPH,48,(0,0,1),-19,"Both slides extended",
         (.1,.32,1),90,((0,-11.7,0),23.4),"sword_root"),
        ("05   Overload",SAED,48,(.21,.24,1),149,"Brow and jaw discharge",
         (.05,.13,1),180,((0,19.53,5.7),13.8),"shield_hub"),
        ("06   Return",RETURN,84,(-.46,.12,1),10,"The transverse bar reopens",
         (1,.34,-1),0,((4.37,23.43,-1.49),8.6),"shield_hub")
    ]
    for i,(title,clip,f,direction,roll,detail,eye,r,crop,part) in enumerate(rows):
        x = 48+608*i
        im = s.shot(584,942,direction,roll,clip,f,margin=1.08)
        panel(page,im,x,168,title,f"F{f:02}")
        macro = s.shot(584,328,eye,r,clip,f,only=part,crop=crop)
        page.paste(macro,(x,1202))
        text(page,(x+2,1570),detail,25,GREY,"regular")
    return page


def channels(s):
    page = sheet(3200,2300,"SURFACE CHANNELS","1024 × 1024    /    OpenGL +Y")
    w,h = 758,746
    shot = dict(direction=(.17,.1,1),roll=143,clip=SAED,f=48,crop=((0,13.94,3.75),29.8))
    _,_,mask,hits,maps = s.view(w,h,**shot)
    x,y = hits[:,3:5].astype(int).T
    layers = [
        ("Albedo","sRGB",maps["albedo"][y,x,:3]),
        ("Normal","+Y",maps["normal"][y,x]),
        ("Height","×12  /  midpoint 128",((maps["height"][y,x].astype(int)-128)*12+128).clip(0,255)),
        ("Roughness","LINEAR",maps["roughness"][y,x]),
        ("Metallic","LINEAR",maps["metallic"][y,x]),
        ("Emission","RGB  /  PEAK",maps["emissive"][y,x]),
        ("Packed MER","M  ·  E  ·  R",maps["mer"][y,x]),
        ("Studio","GGX",None)]
    for i,(title,tag,values) in enumerate(layers):
        if values is None:
            im = s.shot(w,h,**shot)
        else:
            pixels = np.broadcast_to(np.array([38,51,64],"B"),(h,w,3)).copy()
            pixels[mask] = values if values.ndim==2 else values[:,None]
            im = Image.fromarray(pixels)
        panel(page,im,48+i%4*782,165+i//4*842,title,tag)
    text(page,(48,1888),"Phial pulse",39)
    text(page,(3152,1888),"128 × 1024    /    8 FRAMES AT 10 FPS",24,GOLD,"mono","rm")
    _,_,mask,hits,maps = s.view(374,280,(0,0,-1),90,SAED,48,only="shield_hub",
                               crop=((3.58,16.8,.14),9.95))
    x,y = hits[:,3:5].astype(int).T
    for i,film in enumerate(s.film):
        rgb = np.full((280,374,3),[20,32,43],"B")
        lit = (x<128)&(y<128)
        base = maps["albedo"][y,x,:3]*.42
        base[lit] = np.where(film[y[lit],x[lit],3,None]>0,film[y[lit],x[lit],:3],base[lit])
        rgb[mask] = base
        page.paste(Image.fromarray(rgb),(48+i*390,1934))
        text(page,(48+i*390,2250),f"{i*100} ms",23,GREY,"mono")
    return page


def publish(scene,tex,pre):
    studio = Studio(scene,tex)
    for name,painter in (("pbr_hero",portrait),("showcase_sheet",showcase),
                         ("morph_strip",motion_strip),("pbr_channels_sheet",channels)):
        print("Rendering", name, flush=True)
        painter(studio).save(pre/(name+".png"))
