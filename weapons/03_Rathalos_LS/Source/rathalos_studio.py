"""Studio plates rendered from the saved BB5 scene, its animation and UVs."""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import build_rathalos_ls_v3 as clay
from build_rathalos_ls_v3 import fast, font
from rathalos_motion import FPS, SLEEP, DRAW, READY, FIRE, RETURN
from rathalos_paint import CELL, T, tex
import preview_pbr as pbr

P = clay.ROOT / "Preview"
SLATE, TEXT, GOLD, GRAY = "#141923", "#f0e9dc", "#d1a86c", "#aeb8c8"
FRONT = (0.,0.,1.)


def to_display(x):
    high = np.maximum(0, x-.68)
    y = np.maximum(0,np.minimum(x,.68)+.32*high/(.32+high))
    encoded = np.where(y<.0031308, 12.92*y, 1.055*y**(1/2.4)-.055)
    return np.rint(255*encoded).clip(0,255).astype("B")


def backdrop(w,h,dramatic):
    y,x = np.ogrid[:h,:w]
    u,v = x.astype("f")/w, y.astype("f")/h
    if dramatic:
        main = np.exp(-((u-.50)/.53)**2-((v-.46)/.64)**2)
        cool = np.exp(-((u-.78)/.34)**2-((v-.31)/.56)**2)
        bronze = np.exp(-((u-.21)/.31)**2-((v-.64)/.43)**2)
        bg = np.array([7,9,16],"f")+main[...,None]*np.array([54,59,70],"f")
        bg += cool[...,None]*np.array([9,16,25],"f")
        bg += bronze[...,None]*np.array([36,30,24],"f")
    else:
        main = np.exp(-((u-.5)/.61)**2-((v-.46)/.89)**2)
        bg = np.array([31,36,46],"f")+main[...,None]*np.array([36,41,46],"f")
    return bg


class Studio:
    def __init__(self, scene):
        self.scene = scene
        self.maps = {ch:np.array(Image.open(T/(ch+".png"))) for ch in tex.CHANNELS}
        self.strip = np.array(Image.open(T/"emissive_anim.png")).reshape(8,CELL,CELL,4)
        self.saya_count = 6*sum(e["name"].startswith(("hollow_liner_", "koiguchi_",
            "saya_crest_", "carapace_", "kojiri_")) for e in scene.elements.values())

    def posed(self,clip,f,select="pair"):
        quads,_ = self.scene.collect_quads(clip, f/FPS)
        if select=="blade":
            return quads[:-self.saya_count]
        if select=="saya":
            return quads[-self.saya_count:]
        return quads

    def camera(self,clip,f,size,eye=FRONT,roll=0.,margin=1.064,focus=None,span=None,select="pair"):
        w,h = size
        turn = fast.matrix_zyx(0,0,roll) @ clay.view_basis(eye)
        quads = [(p@turn.T,uv,t) for p,uv,t in self.posed(clip,f,select)]
        if focus is None:
            view = pbr.camera(FRONT,quads,w,h,margin)
        else:
            basis = np.diag([w/span,-w/span,1])
            offset = np.array([w/2,h/2,0])-np.array(focus)@turn.T@basis
            view = (basis,offset)
        return quads,view,turn

    def sample(self,f):
        # The hot faces occupy disjoint UV rectangles at the top left of
        # the master. The other faces keep their true material at every tick.
        phase = int(f*10/FPS)%8
        image = self.strip[phase]
        mask = image[:,:,3]>0
        for ch in ("albedo","emissive"):
            self.maps[ch][:CELL,:CELL,:3][mask] = image[:,:,:3][mask]
        return self.maps

    def plate(self,clip,f,size,dramatic=False,**camera):
        w,h = size
        quads,view,turn = self.camera(clip,f,size,**camera)
        visible = quads
        if "focus" in camera:
            # Cull the view crop only. Full geometry still casts shadows.
            xy = (np.stack([q[0] for q in quads])@view[0]+view[1])[...,:2]
            keep = (xy.max(1)>0).all(1)&(xy.min(1)<[w,h]).all(1)
            visible = [q for q,ok in zip(quads,keep) if ok]
        mask,hits = pbr.raster(visible,view,w,h)
        maps = self.sample(f)
        # Wide warm key and a cool overhead reflection on folded steel.
        key = turn @ (clay.ORIGIN+[3,8,42])
        lit,ember = pbr.shade(quads,hits,np.array(FRONT),maps,key)
        x,y = hits[:,3:5].astype(int).T
        n = pbr.unit(np.einsum("ni,nij->nj",maps["normal"][y,x]/127.5-1,
                              hits[:,5:].reshape(-1,3,3)))
        base = (maps["albedo"][y,x,:3]/255.)**2.2
        rough = maps["roughness"][y,x,None]/255.
        metal = maps["metallic"][y,x,None]/255.
        reflect = 2*n*n[:,2:3]-np.array(FRONT)
        softbox = np.exp(-((reflect[:,1:2]-.46)/(.16+.46*rough))**2)
        bounce = np.exp(-((reflect[:,1:2]+.74)/(.06+.30*rough))**2)
        sheen = (softbox*.46+bounce*.73)*(1-rough)**1.15
        lit += sheen*((.05+.06*metal)*[.62,.82,1.02]+base*metal*.44)
        # A grazing kicker separates dark keratin from the studio background.
        grazing = (1-n[:,2:3].clip(0,1))**2
        lit += grazing*(1-rough)*[.12,.152,.21]
        # Keep small, almost mirror-like facets below the sensor shoulder.
        # The much broader sky reflection carries the colour of the metal.
        excess = np.maximum(lit - (base*1.36+.034),0)
        lit -= metal*(excess - .069*excess/(.069+excess))
        lit += base*(.045+.082*metal)
        bg = backdrop(w,h,dramatic)
        bg[mask] = to_display(lit*.958)
        if ember.any():
            energy = np.zeros((h,w),"B")
            energy[mask] = np.rint(255*ember[:,0]).astype("B")
            for rad,gain in ((.0029,50),(.010,41),(.026,27)):
                glow = Image.fromarray(energy).filter(ImageFilter.GaussianBlur(max(1,w*rad)))
                bg += (np.asarray(glow,dtype="f")*(gain/255.))[...,None]*np.array([1,.295,.075],"f")
        return Image.fromarray(np.rint(bg).clip(0,255).astype("B"))


def label(image,xy,txt,style="head",size=30,fill=TEXT,anchor="lm"):
    ImageDraw.Draw(image).text(xy,txt,font=font(style,size),fill=fill,anchor=anchor)


def board(w,h,title,info):
    im = Image.new("RGB",(w,h),SLATE)
    label(im,(45,69),title,"title",58)
    label(im,(w-43,72),info,"mono",24,GOLD,"rm")
    ImageDraw.Draw(im).line((44,132,w-44,132),fill="#555660",width=2)
    return im


def panel(image,xy,n,title,photo,note=""):
    x,y = xy
    label(image,(x,y+36),f"{n:02d}","mono",23,GOLD)
    label(image,(x+65,y+36),title,"head",29)
    if note:
        label(image,(x+photo.width-6,y+36),note,"mono",22,GRAY,"rm")
    image.paste(photo,(x,y+72))


def hero(studio):
    # One instant from the actual ignition clip. No separate beauty geometry.
    still = studio.plate(FIRE,29,(3456,1944),eye=(-.415,-.055,1),
                         roll=20.55,margin=1.095,dramatic=True)
    still.resize((2880,1620),Image.Resampling.LANCZOS).save(P/"pbr_hero.png")


def showcase(studio):
    width,inner,col = 2640,2552,1264
    out = board(width,2900,'Wyvern Blade “Fall”',"RATHALOS    /    LONG SWORD     +     03")
    panel(out,(44,145),1,"Drawn blade",studio.plate(READY,0,(inner,498),
          select="blade",margin=1.071),"COLD STEEL   /   +Z")
    panel(out,(44,721),2,"Seated blade",studio.plate(SLEEP,0,(inner,566),
          margin=1.066),"CARAPACE   /   +Z")
    panel(out,(44,1367),3,"Wing guard and tsuka",studio.plate(READY,0,(col,492),
          eye=(-.23,.38,1),roll=-4,span=33.4,focus=(-17.7,13.38,2.25),select="blade"))
    panel(out,(44+col+24,1367),4,"Barb and tempered edge",studio.plate(FIRE,29,(col,492),
          eye=(-.16,.06,1),roll=1.25,span=29.5,focus=(19.4,16.84,2.25),select="blade"))
    panel(out,(44,1939),5,"Koiguchi",studio.plate(READY,0,(col,391),eye=(-.86,.24,.59),
          roll=-9,span=21.46,focus=(-4.04,2.68,-2.25),select="saya"))
    panel(out,(44+col+24,1939),6,"Kojiri",studio.plate(READY,0,(col,391),eye=(.35,.34,1),
          roll=-3,span=17.9,focus=(20.26,7.25,-2.25),select="saya"))
    panel(out,(44,2409),7,"Back of the wing and saya",studio.plate(SLEEP,0,(inner,378),
          eye=(.15,-.36,-1),roll=5,margin=1.055),"REVERSE   /   −Z")
    out.save(P/"showcase_sheet.png")


def motion_sheet(studio):
    frames = [
        (SLEEP,0, "Seated", 468, FRONT, 0.),
        (DRAW,16, "Half draw", 352, FRONT, 1.6),
        (READY,0, "Combat idle", 628, (-.2,.086,1), -4.),
        (FIRE,29, "Spirit red", 628, (-.31,.026,1), -2.5),
        (RETURN,72, "Return   /   Reverse", 468, (.29,.21,-1), 2.),
    ]
    out = board(2280,180+sum(84+p[3] for p in frames),
                "Draw and return","116 BB RADIUS    /    24 FPS")
    top = 146
    for i,(clip,f,title,h,eye,roll) in enumerate(frames,1):
        view = studio.plate(clip,f,(2192,h),eye=eye,roll=roll,margin=1.056)
        panel(out,(44,top),i,title,view,f"{clip}   /   {f:02d}")
        top += 84+h
    out.save(P/"morph_strip.png")


def channels(studio):
    # All six panels use one exact screen-to-atlas correspondence. The material
    # viewer below is unlit. Height and normals are displayed without remapping.
    width, height = 1264, 465
    im = board(2640,2410,"Material study","SIX CHANNELS    /    TANGENT +Y    /    1024²")
    qs,view,_ = studio.camera(FIRE,29,(width,height),eye=(-.18,.16,1),roll=-3.9)
    mask,hits = pbr.raster(qs,view,width,height)
    x,y = hits[:,3:5].astype(int).T
    maps = studio.sample(29)
    panels = (("albedo","Albedo"),("normal","Normal  +Y"),("height","Height"),
              ("roughness","Roughness"),("metallic","Metallic"),("emissive","Emission"))
    for i,(ch,title) in enumerate(panels):
        a = np.full((height,width,3),[36,42,52] if ch!="emissive" else [15,15,22],"B")
        values = maps[ch][y,x]
        a[mask] = values[:,:3] if values.ndim==2 else values[:,None]
        panel(im,(44+(i%2)*1288,147+(i//2)*548),i+1,title,Image.fromarray(a))
    label(im,(44,1843),"Hamon shimmer","title",42)
    label(im,(2596,1843),"08 FRAMES   /   10 FPS   /   0.80 s","mono",23,GOLD,"rm")
    # Direct texel strips from both sides of the inlay, in order from the
    # habaki to the kissaki. Exclude the extruded atlas gutters.
    insets = [e for e in studio.scene.elements.values() if e["name"].startswith("hamon_")]
    for tick,strip in enumerate(studio.strip):
        x0, y0 = 44+(tick//4)*1288, 1902+(tick%4)*115
        label(im,(x0,y0+39),f"{tick+1:02d}","mono",26,GOLD)
        samples = []
        for side in ("south","north"):
            line = []
            for e in insets:
                a,b,c,d = e["faces"][side]["uv"]
                patch = strip[b:d,a:c,:3]
                line.append(patch if side=="south" else patch[:,::-1])
            samples.append(np.hstack(line))
        for j,line in enumerate(samples):
            swatch = Image.fromarray(line).resize((1180,27),Image.Resampling.NEAREST)
            im.paste(swatch,(x0+84,y0+j*37))
    im.save(P/"pbr_channels_sheet.png")


def publish(scene):
    studio = Studio(scene)
    for render in (hero,showcase,motion_sheet,channels):
        print("Rendering",render.__name__,flush=True)
        render(studio)
