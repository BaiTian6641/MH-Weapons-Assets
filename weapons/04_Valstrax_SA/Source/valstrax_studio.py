"""Offline studio. All geometry, motion, facing and light masks come from the release."""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import preview_bbmodel_fast as fast
import preview_pbr as pbr
from valstrax_motion import AXE, OPEN, SWORD, FIRE, CLOSE, PEAK, FPS
from valstrax_paint import CELL, load_maps

EYE = np.array([0.,0.,1.])
PROFILE = np.array([[0.,-1,0],[0,0,1],[-1,0,0]])
INK, WHITE, FAINT = "#101722","#edf3fb","#a9bcd4"


def backdrop(w,h,hero=False):
    y,x = np.ogrid[:h,:w]
    u,v = x.astype("f")/w,y.astype("f")/h
    def pool(cx,cy,rx,ry):
        return np.exp(-((u-cx)/rx)**2-((v-cy)/ry)**2)[...,None]
    if hero:
        field = np.array([7,10,18],"f")+pool(.49,.48,.56,.64)*np.array([42,51,68],"f")
        field += pool(.31,.32,.31,.46)*np.array([11,17,22],"f")
        field += pool(.76,.58,.34,.39)*np.array([25,10,12],"f")
    else:
        field = np.array([27,35,49],"f")+pool(.49,.43,.65,.83)*np.array([42,49,58],"f")
    return field


def encode(light):
    over = np.maximum(light-.66,0)
    mapped = np.maximum(0,np.minimum(.66,light)+.34*over/(.34+over))
    return 255*np.where(mapped<=.0031308,12.92*mapped,1.055*mapped**(1/2.4)-.055)


def soft_contact(mask, hits, scale):
    """Short-range occlusion between overlapping feathers in camera space."""
    row,col = np.nonzero(mask)
    z = hits[:,2]
    normal = hits[:,11:]
    depth = np.full(mask.shape,-500.,"f")
    depth[row,col] = z
    occ = np.zeros_like(z)
    h,w = mask.shape
    for k in range(16):
        radius = (.115,.32,.71,1.44)[k%4]*scale
        a = k*2.3999632
        dx,dy = round(np.cos(a)*radius),round(np.sin(a)*radius)
        delta = depth[(row-dy).clip(0,h-1),(col+dx).clip(0,w-1)]-z
        dist = np.sqrt(delta*delta + (dx*dx+dy*dy)/(scale*scale))
        d = (normal[:,0]*dx+normal[:,1]*dy)/scale+delta*normal[:,2]
        occ += np.maximum(0,d-.01)/(dist+.01)*np.maximum(0,1-dist/4.8)
    return 1-np.minimum(.44,occ[:,None]*.078)


class Studio:
    def __init__(self, scene, textures):
        self.scene = scene
        self.maps = load_maps(textures)
        self.strip = np.array(Image.open(textures/"emissive_anim.png")).reshape(8,CELL,CELL,4)
        self.mask = self.strip[0,:,:,3]>0

    def tick(self,f):
        rgb = self.strip[(10*f//FPS)%8,:,:,:3]
        self.maps["emissive"][:CELL,:CELL] = rgb
        self.maps["albedo"][:CELL,:CELL,:3][self.mask] = rgb[self.mask]

    def pose(self,clip,f,angles):
        quads,_ = self.scene.collect_quads(clip,f/FPS)
        turn = fast.matrix_zyx(*angles)@PROFILE
        return [(v@turn.T,uv,k) for v,uv,k in quads],turn

    def render(self,clip,f,size,angles=(0,0,0),margin=1.095,crop=None):
        w,h = size
        self.tick(f)
        quads,turn = self.pose(clip,f,angles)
        if crop:
            center,span = crop
            view = np.diag([w/span,-w/span,1.])
            camera = view, np.array([w*.5,h*.5,0])-np.array(center)@turn.T@view
        else:
            camera = pbr.camera(EYE,quads,w,h,margin)
        # A cropped detail still receives shadows from the entire assembly.
        bounds = (np.array([q[0] for q in quads])@camera[0]+camera[1])[:,:,:2]
        visible = [q for q,on in zip(quads,(bounds.max(1)>0).all(1)&
                                    (bounds.min(1)<[w,h]).all(1)) if on]
        mask,hits = pbr.raster(visible,camera,w,h)
        x,y = hits[:,3:5].astype(int).T
        # The warm prop lamp of the supplied diorama is far outside the shot.
        # Replace its contribution with a cool strip light along the grind.
        lit,emission = pbr.shade(quads,hits,EYE,self.maps,np.array([1.e6,1.e6,1.e6]))
        n = pbr.unit(np.einsum("ni,nij->nj",self.maps["normal"][y,x]/127.5-1,
                              hits[:,5:].reshape(-1,3,3)))
        rough = self.maps["roughness"][y,x,None]/255.
        metal = self.maps["metallic"][y,x,None]/255.
        base = (self.maps["albedo"][y,x,:3]/255.)**2.2
        mirror = 2*n*n[:,2:3]-EYE
        key = np.exp(-((mirror[:,1:2]-.52)/(.13+.42*rough))**2)
        edge = np.exp(-((mirror[:,0:1]+.69)/(.07+.34*rough))**2)
        heft = np.maximum(0,1-n[:,2:3])**2
        luminous = emission[:,0]>0
        specular = np.maximum(lit-(.016+base*1.4),0)
        lit -= specular - .042*specular/(specular+.042)
        lit += metal*base*(.065 + .36*key+.19*edge)
        lit += (.12*heft+.04*key+.039*edge)*(1-rough)*[.67,.81,1.]
        lit += base*(1-metal)*.084
        lit *= soft_contact(mask,hits,camera[0][0,0])
        rgb = encode(lit*.94)
        # Preserve the red/pink chromaticity even on the recessed hot faces.
        rgb[luminous] = self.maps["emissive"][y[luminous],x[luminous]]
        image = np.zeros((h,w,4),"B")
        image[mask] = np.column_stack((np.rint(rgb).clip(0,255),np.full(len(hits),255)))
        glow = np.zeros((h,w),"B")
        glow[mask] = (emission[:,0]*255).astype("B")
        return Image.fromarray(image),Image.fromarray(glow)

    def photo(self,clip,f,size,angles=(0,0,0),margin=1.095,crop=None,hero=False,ss=1):
        w,h = size
        layer,light = self.render(clip,f,(w*ss,h*ss),angles,margin,crop)
        bg = Image.fromarray(backdrop(w,h,hero).astype("B"))
        return composite(bg,layer,light,(0,0),size)


def composite(bg,layer,light,pos,size):
    layer = layer.resize(size,Image.Resampling.LANCZOS)
    bg.paste(layer,pos,layer.getchannel("A"))
    if light.getbbox():
        bloom = Image.new("L",bg.size)
        bloom.paste(light.resize(size,Image.Resampling.BOX),pos)
        rgb = np.asarray(bg).astype("f")
        for radius,power in ((.0019,99),(.0055,95),(.014,67),(.033,44)):
            blur = bloom.filter(ImageFilter.GaussianBlur(max(1,max(size)*radius)))
            rgb += (np.asarray(blur,dtype="f")*(power/255.))[...,None]*np.array([1,.035,.084],"f")
        bg = Image.fromarray(np.rint(rgb).clip(0,255).astype("B"))
    return bg


def font(size, style="book"):
    name,index = {"title":("Avenir Next Condensed",9), "book":("Avenir Next",0),
                  "mono":("Menlo",0)}[style]
    path = Path("/System/Library/Fonts")/(name+".ttc")
    if path.exists():
        return ImageFont.truetype(str(path),size,index=index)
    return ImageFont.load_default(size=size)


def board(w,h,note):
    canvas = Image.new("RGB",(w,h),INK)
    draw = ImageDraw.Draw(canvas)
    draw.text((30,63),"CRIMSON BLADE",font=font(68,"title"),anchor="lm",fill=WHITE)
    draw.text((w-31,65),"04   /   VALSTRAX     •     "+note,font=font(26,"mono"),anchor="rm",fill=FAINT)
    return canvas


def label(canvas, pos, size, i, text, note=""):
    x,y = pos
    w,h = size
    panel = ImageDraw.Draw(canvas)
    panel.rectangle((x,y,x+w-1,y+61),fill="#212d40")
    panel.rectangle((x,y,x+7,y+61),fill="#cb233d")
    panel.text((x+25,y+32),f"{i:02d}",font=font(29,"mono"),fill="#ff8091",anchor="lm")
    panel.text((x+100,y+31),text,font=font(29),anchor="lm",fill=WHITE)
    panel.text((x+w-22,y+32),note,font=font(22,"mono"),fill=FAINT,anchor="rm")


def hero(studio,out):
    # Two real poses against a single uninterrupted studio background.
    w,h = 3000,2820
    img = Image.fromarray(backdrop(w,h,True).astype("B"))
    extent = Image.new("L",(w,h))
    for clip,f,angle,xy,wh in [
        (AXE,0,(11,23,-25),(235,24),(2703,1581)),
        (FIRE,PEAK,(1,-10,-25),(45,1240),(2900,1570)),
    ]:
        layer,light = studio.render(clip,f,tuple(round(v*1.27) for v in wh),angle,1.055)
        matte = layer.getchannel("A").resize(wh,Image.Resampling.BOX)
        previous = extent.crop((*xy,xy[0]+wh[0],xy[1]+wh[1]))
        assert not (np.asarray(previous).astype(bool)&np.asarray(matte).astype(bool)).any()
        extent.paste(matte,xy,matte)
        img = composite(img,layer,light,xy,wh)
    img.save(out/"pbr_hero.png")


def showcase(studio,out):
    w,h = 1400,668
    sheet = board(w*2+52,128+4*(h+76)+10,"SWITCH AXE     /     W2")
    views = [
        ("Axe mode","COLD   /   BROADSIDE",AXE,0,(0,0,0),None),
        ("Sword mode","CHARGED   /   BROADSIDE",SWORD,0,(0,0,0),None),
        ("Reverse face","DELTA WINGS",AXE,0,(13,153,-17),None),
        ("Zero Sum","DISCHARGE   /   F48",FIRE,PEAK,(-14,30,-19),None),
        ("Chevron scales","AXE WING",AXE,0,(-16,15,-19),((-2,24,-3.1),25)),
        ("Dragon energy","TWIN EXHAUSTS",FIRE,PEAK,(0,89,0),((0,27.9,1.46),19.4)),
        ("Diamond phial","SHUTTER OPEN",FIRE,PEAK,(4,-8,12),((0,9.34,-.16),13.8)),
        ("Serrated point","RECESSED FULLER",FIRE,PEAK,(11,26,6),((-1,36.25,-1.47),31.3)),
    ]
    for i,(title,note,clip,f,angles,crop) in enumerate(views):
        row,col = divmod(i,2)
        x,y = 20+col*(w+12),128+row*(h+76)
        label(sheet,(x,y),(w,h),i+1,title,note)
        shot = studio.photo(clip,f,(w,h),angles,1.075,crop,ss=1)
        sheet.paste(shot,(x,y+62))
    sheet.save(out/"showcase_sheet.png")


def strip(studio,out):
    w,h,d = 1570,692,664
    canvas = board(40+w+12+d,128+5*(h+76)+8,"MORPH STUDY     /     24 FPS")
    # A locked camera keeps the phial at the same datum except for real recoil.
    shots = [
        ("Cold axe",AXE,0,"PHIAL COVER",((0,3.5,0),10.6),(2,-7,0)),
        ("Mid-morph",OPEN,24,"WING PIVOT",((-2,15,-3.8),14.4),(18,-20,-18)),
        ("Charged sword",SWORD,0,"FISSURE",((-1,29.6,.04),13.8),(-14,-9,-25)),
        ("Zero Sum",FIRE,PEAK,"AFTERBURNERS",((0,28,1.89),13.5),(0,89,0)),
        ("Cold return",CLOSE,48,"PHIAL COVER",((0,3.5,0),10.6),(2,-7,0)),
    ]
    for i,(name,clip,f,detail,focus,angle) in enumerate(shots):
        y = 128+i*(h+76)
        label(canvas,(20,y),(w,h),i+1,name,f"{clip}    /    F{f:02d}")
        label(canvas,(32+w,y),(d,h),i+1,detail)
        canvas.paste(studio.photo(clip,f,(w,h),crop=((0,16.1,-4.28),75.8)),(20,y+62))
        canvas.paste(studio.photo(clip,f,(d,h),angle,crop=focus),(w+32,y+62))
    canvas.save(out/"morph_strip.png")


def channels(studio,out):
    w,h = 1256,502
    canvas = board(52+w*2,128+4*(h+76)+6,"SURFACE CHANNELS    /    4 PX PER BB   +   10 PX INLAYS")
    quads,_ = studio.pose(FIRE,PEAK,(0,0,0))
    cam = pbr.camera(EYE,quads,w,h,1.083)
    mask,hits = pbr.raster(quads,cam,w,h)
    u,v = hits[:,3:5].astype(int).T
    studio.tick(PEAK)
    for i,(title,key,note) in enumerate([
        ("Albedo","albedo","sRGB"),("Normal","normal","TANGENT  +Y"),
        ("Height","height","DISPLAY  16×  /  128"),("Roughness","roughness","LINEAR"),
        ("Metallic","metallic","LINEAR"),("Emission","emissive","RGB   /   PHASE 04"),
        ("MER","mer","METAL   /   EMISSION   /   ROUGHNESS"),("Studio","shaded","GGX   /   F48"),
    ]):
        row,col = divmod(i,2)
        x,y = 20+col*(w+12),128+row*(h+76)
        label(canvas,(x,y),(w,h),i+1,title,note)
        if key=="shaded":
            im = studio.photo(FIRE,PEAK,(w,h),margin=1.083)
        else:
            image = np.full((h,w,3),[59,69,86] if key!="emissive" else [30,32,46],"B")
            values = studio.maps[key][v,u]
            if key=="height":
                values = ((values.astype(float)-128)*16+128).clip(0,255)
            image[mask] = values[:,None] if values.ndim==1 else values[:,:3]
            im = Image.fromarray(image)
        canvas.paste(im,(x,y+62))
    canvas.save(out/"pbr_channels_sheet.png")


def publish(scene,directory,out):
    studio = Studio(scene,directory)
    for plate in (hero,showcase,strip,channels):
        plate(studio,out)
        print("Rendered",plate.__name__,flush=True)
