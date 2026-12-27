"""Fall's six-channel brushes, face atlas and the eight-frame temper strip."""
import base64
import math
import re

import numpy as np
from PIL import Image, ImageDraw

import build_rathalos_ls_v3 as clay
from build_rathalos_ls_v3 import fast, uid
import deai_mc_tex as tex
from rathalos_motion import taper, hamon

T = clay.ROOT / "Textures"
SIZE, CELL, PAD = 1024, 160, 2
BROAD = ("north", "south")
SCALE, RUBY, BLACK, BRASS = "rathalos_plate", "wing_web", "black_horn", "old_brass"
CORD, SKIN, STEEL, LINER, FIRE = "navy_ito", "samegawa", "tempered", "lacquer", "spirit_hamon"
# Extend the project brushes with local pigments. Roughness and metal are
# driven by wear (height), independently of the authored colour breaks.
tex.RECIPES.update({
    SCALE: tex.Recipe("19131d 461622 621b25 84212a a4312f c54f38 e68754", (118,171),(13,33), 54),
    RUBY: tex.Recipe("2e1421 581626 84202c a32d30 c84332 dc623e ee9459", (133,181),(7,21), 59),
    BLACK: tex.Recipe("0a0a12 11101a 191823 24232d 353342 504a53 75626a", (99,160),(18,52), 40),
    BRASS: tex.Recipe("372326 59331f 80502a a87036 c59045 deb968 f3d994", (78,134),(199,219), 75),
    CORD: tex.Recipe("0b1120 111b32 182743 203256 2c4168 43577b 637597", (219,231),(0,0), 42),
    SKIN: tex.Recipe("80624d a88769 bca582 d6c19f e4d5b5 f2e5c9 fff4d6", (174,210),(0,0), 60),
    STEEL: tex.Recipe("191e28 252d3c 344151 48576a 697b8c 90a4b1 bdcdd1", (71,115),(196,230), 72),
    LINER: tex.Recipe("0b0a14 15121c 201721 2e1d27 442431 572c34 703536", (143,186),(8,22), 32),
    FIRE: tex.Recipe("481016 891d18 c32e1a e84c1b fc7028 ff9845 ffc475", (88,112),(5,22), 100),
})
tex.EMISSIVES.add(FIRE)
tex.MATTE_FACES.update((SCALE, RUBY, CORD))
LEVELS = np.array([119,122,125,128,130,133,136], dtype=np.uint8)


def identify(e):
    group, number, part = re.split(r"_(\d\d)_", e["name"], maxsplit=1)
    material = (STEEL, SCALE, BLACK, RUBY, CORD, SKIN)[e["color"]]
    if group=="hamon":
        material = STEEL
    elif ((group == "tsuba" and part in ("rim","seppa")) or
          (group == "koiguchi" and part in ("jamb","spine_lip","edge_lip","lip_sweep")) or
          (group == "kojiri" and part not in ("inlay","claw","hook")) or
          (group == "kashira" and part == "band") or
          (group == "nakago_fittings" and part == "lip") or
          (group == "wing_mantle" and part == "stud")):
        material = BRASS
    elif group == "hollow_liner" and part == "cheek":
        material = LINER
    return group, int(number), part, material


def coordinates(e, side, u, v):
    """Sample the rotated BB face at pixel centers, in the shared arc chart."""
    lo, hi = np.array(e["from"]), np.array(e["to"])
    bits = np.bitwise_and(np.array(fast.FACES[side][:3])[:,None], [1,2,4])
    a,b,c = np.where(bits, hi, lo)
    p = a + u[...,None]*(b-a) + v[...,None]*(c-a)
    origin = np.array(e["origin"])
    xyz = (p-origin) @ fast.matrix_zyx(*e["rotation"]).T + origin-clay.ORIGIN
    if e["name"].startswith(("saya_", "kojiri_", "koiguchi_", "carapace_", "hollow_liner_")):
        xyz[...,1] += clay.DISPLAY_GAP
    x, y = np.moveaxis(xyz[...,:2]-clay.CENTER, -1, 0)
    return clay.LOW+clay.R*np.arctan2(x,-y), clay.R-np.hypot(x,y)


# Fissures fork across the overlapping plates. Coordinates are BB, along / across
# the arc. Separate drawn paths for the dorsal seam, broken cells and wing roots.
FAULTS = [
    [(9.4,.9),(11.7,.71),(12.3,1.13),(13.5,.95),(14.2,.32),(15.6,.54),
     (16.46,.21),(17.8,.53),(18.4,1.18),(19.3,1.32),(20.65,.94),(21.2,.39),
     (22.68,.16),(23.9,.6),(25.2,.44),(25.85,.91),(27.12,.72),(28.22,.15),
     (29.63,.33),(30.46,-.28),(31.93,-.1),(33.19,.46),(34.82,.04),(35.67,.12),
     (36.28,-.24),(37.16,-.35),(38.08,.13),(39.9,.36),(40.77,.05),
     (42.31,.22),(43.6,-.2),(45.23,.08),(46.21,.79),(48.14,.56)],
    [(10.9,-1.5),(12.3,-.54),(12.3,.31),(12.7,1.04),(12.3,1.95),(13.6,2.98)],
    [(12.3,-.54),(13.14,-.8),(14.43,-.57),(14.2,.32),(14.63,1.33),(15.9,1.95),(15.91,3.48)],
    [(14.43,-.57),(15.53,-1.9)], [(15.9,1.95),(16.81,1.36),(17.8,1.34),(18.04,.8)],
    [(16.46,.21),(16.28,-.49),(16.82,-1.01),(18.25,-.64),(18.39,-.1),(17.8,.53)],
    [(18.25,-.64),(19.53,-1.54)], [(19.3,1.32),(19.29,2.02),(20.44,2.41),(21.02,3.2)],
    [(18.39,-.1),(19.5,.19),(20.19,-.16),(21.2,.39),(21.53,1.48),(22.11,1.99),
     (23.7,1.71),(23.9,.6)], [(20.19,-.16),(20.33,-.97),(21.92,-1.68)],
    [(22.68,.16),(22.88,-.8),(23.38,-1.18),(24.7,-.8),(25.2,.44)],
    [(23.7,1.71),(24.52,2.47),(24.14,3.2)], [(24.7,-.8),(26.1,-1.89)],
    [(26.6,2.35),(26.71,1.48),(27.12,.72),(26.97,-.1),(27.47,-.71),(28.58,-.82),(29.63,.33)],
    [(28.58,-.82),(28.85,-1.72)], [(29.63,.33),(29.34,1.05),(30.21,1.94)],
    [(31.34,-1.74),(31.68,-.86),(31.93,-.1),(31.52,.78),(32.76,1.58)],
    [(33.19,.46),(33.96,1.13),(35.12,1.34)],
    [(33.26,-1.35),(34.89,-.82),(34.82,.04),(35.19,.63)],
    [(36.28,-.24),(36.06,-1.09),(35.34,-1.59)],
    [(37.16,-.35),(37.14,.65),(37.85,1.23),(39,1.61)],
    [(38.08,.13),(39.09,-.93),(38.94,-1.55)],
    [(39.9,.36),(40.34,1.1),(41.28,1.77)],
    [(40.77,.05),(41.12,-.83),(42.55,-1.3)], [(42.31,.22),(42.8,.99),(43.97,1.59)],
    [(43.6,-.2),(44.02,-.99),(45.06,-1.52)], [(45.23,.08),(44.8,.91),(45.06,1.63)],
]
WING_CUTS = [
    [(-.53,1.91),(.67,.56),(1.94,.3),(2.43,-.51),(3.69,-.35),(4.18,.24),(5.41,.39),
     (6.54,-.28),(7.38,-.15),(8.36,.41),(9.29,.24),(10.68,-.2),(12.05,-.03),(13.38,-.6)],
    [(.68,.56),(.21,-.56),(.66,-1.36),(.18,-2.31),(.25,-3.88)],
    [(.66,-1.36),(1.91,-1.48),(2.43,-.51),(2.48,.96),(2.01,2.13)],
    [(1.91,-1.48),(2.49,-2.41),(3.57,-2.47),(4.12,-3.69)],
    [(3.57,-2.47),(3.69,-1.45),(3.22,-.89),(3.69,-.35),(3.67,.66),(4.42,1.93)],
    [(3.69,-1.45),(4.89,-1.38),(5.56,-2.34),(6.27,-2.47)],
    [(4.89,-1.38),(5.41,.39),(5.97,1.65)], [(6.54,-.28),(6.96,-1.49),(8.34,-2.29)],
    [(6.96,-1.49),(7.99,-1.15),(8.36,.41),(8.08,1.45)], [(9.29,.24),(9.6,-1.51)],
    [(10.68,-.2),(11.35,.96),(12.07,1.43)], [(12.05,-.03),(12.07,-1.08)]
]


def plate_chart(paths):
    """A wide root with narrow forks, low shadow, and a broken sun-facing lip."""
    image = Image.new("L", (656, 124), 3)
    pen = ImageDraw.Draw(image)
    for j, path in enumerate(paths):
        points = [(round((a+2)*12),round((5-b)*12)) for a,b in path]
        pen.line([(x,y-3) for x,y in points], 4, width=4, joint="curve")
        pen.line([(x,y+2) for x,y in points], 2, width=5, joint="curve")
        for k in range(0,len(points)-1,3):
            a,b = points[k],points[k+1]
            pen.line([(a[0],a[1]-2),((a[0]+2*b[0])//3,(a[1]+2*b[1])//3-2)],
                     5, width=2 if j % 3 else 3)
        pen.line(points, 1, width=4 if j==0 else 3, joint="curve")
        pen.line(points, 0, width=2 if j%4 else 3, joint="curve")
    return np.asarray(image)


SHELL_MAP, WING_MAP = plate_chart(FAULTS), plate_chart(WING_CUTS)


def shell(b, group, part, s, h):
    outer = group in ("carapace","saya_crest","koiguchi","hollow_liner","kojiri")
    if not outer and group not in ("shinogi","kissaki","dorsal_barb"):
        h = h + .26
    chart = SHELL_MAP if outer else WING_MAP
    if b.reverse:
        s = s+.23*np.cos(h*1.4)+.18
        h = h+.19*np.sin(s*1.3)
    field = .45*np.sin(2.3*h+.75*s)+.22*np.cos(3.5*s-2.2*h)
    skin = 3.09 + field + b.light*.5
    if part in ("scute","imbrication","covert","spar","flange"):
        skin += (.49-b.v)*1.28
    if group in ("shinogi","kissaki"):
        # A long, quieter dorsal skin, slashed by short sweeping seams.
        b.volume(2.64 + .62*h + .36*np.cos(.91*s+h*1.5), 1.3*field)
        b.dab(h<.184, 1, 123)
        for start, length, slope in [(13.8,1.81,.32),(16.43,1.39,.47),(19.,2.27,.28),
                                     (25.8,2.7,.219),(30.45,1.67,.367),(35.22,2.5,.245)]:
            t = s-start
            mark = h-.24-slope*t
            b.dab((t>0)&(t<length)&(abs(mark)<.075), 2, 125)
        b.dab((h>.845)&(np.cos(s*1.16)>.15), 5, 132)
        return
    base = np.rint(skin).clip(2,4).astype("B")
    ij = (np.rint((5-h)*12).astype(int).clip(0,123),np.rint((s+2)*12).astype(int).clip(0,655))
    lines = chart[ij]
    b.tone[:] = np.where(lines==3,base,lines)
    if part in ("imbrication","covert","root","knuckle","lip_sweep"):
        b.tone[(b.v<.24)&(b.tone==3)&(b.u<.75)] = 4
    b.height[:] = LEVELS[b.tone]


def brass(b):
    # Oxide collects along one side. Long rubbed areas break at the shoulders.
    across, along = (b.u,b.v) if b.h>b.w else (b.v,b.u)
    drift = b.rng.uniform(-.06,.06)
    b.volume(3.32+b.light*.61+.76*np.sin(5*across+.4)+.34*np.cos(12*along),
             2*np.sin(5*across))
    b.dab((across>.72+drift)&(along>.17), 2, 124)
    b.dab((across>.83)&(along>.49)&(along<.89), 1, 121)
    b.dab((across<.26+drift)&(along<.72), 5, 133)
    b.dab((across<.135)&(along>.14)&(along<.54), 6, 135)
    b.dab((along<.23)&(across>.31)&(across<.58), 2, 125)


def polished(b, part, s, h):
    if part in ("ha","return","cutting_point","point"):
        b.volume(5.18+b.light*.58+.39*np.cos(s*.77), 4+.88*np.cos(s*.71))
        b.dab((b.v<.43)&(h>-.7), 3, 128)
        return
    if part in ("back","back_cut","boshi","ji"):
        b.volume(2.41+b.light*.5+.48*np.sin(.61*s)+.23*np.cos(h*3+s*.4), .8*h)
        b.dab((h>.45)&(h<.59),3,129)
        b.dab((h>.563)&(s>40.),4,132)
        return
    distance = h-hamon(s)-np.maximum(s-44.39,0)*.364
    b.volume(1.93+b.light*.4+.41*np.sin(.64*s+h),-1.3)
    b.dab(distance<.081, 3, 129)
    b.dab(distance<-.087, 4, 132)
    b.dab((abs(distance)<.059)&(np.cos(1.21*s-.51)<.67), 4, 131)
    b.dab((distance<-.191)&(np.cos(.84*s)>.14),5,133)


def striation(b, mat, part):
    if mat==BLACK:
        length = b.rng.uniform(.38,.88)
        landing = b.rng.uniform(.15,.33)
        b.volume(2.11 + b.light*.65 + .47*np.cos(4*b.v)+.51*b.u, 1.42-3*b.v)
        b.dab((b.v<landing+.14*b.u)&(b.u<length),4,132)
        b.dab((b.v<.125)&(b.u>.13)&(b.u<length-.04),5,134)
        b.dab((b.v>.68+.16*b.u)&(b.u<.83),1,124)
        if part in ("talon","claw","flute","ear","spine"):
            b.dab((b.u<.23)&(b.v>.52),0,122)
    elif mat==CORD:
        b.volume(2.93+b.light*.45-.75*b.v+.24*np.sin(4.3*b.u), .9-1.3*b.v)
        bend = b.rng.uniform(.23,.55)
        b.dab((b.u>.17)&(b.u<bend)&(b.v<.56),4,131)
        b.dab((b.u>.71)&(b.v>.31), 2,125)
        if part=="fold":
            b.dab((b.v<.43)&(np.cos(b.x*.74+1.2)>.38),3,130)
    elif mat==SKIN:
        b.volume(4.05+.38*np.cos(3*b.v),.5)
        for y in range(1,b.h,3):
            for x in range(b.rng.randrange(4), b.w-1, 5):
                b.dab((b.y==y)&(b.x>=x)&(b.x<x+2),5,134)
                b.dab((b.y==y+1)&(b.x>=x+1)&(b.x<x+3),3,127)
    else:
        b.volume(1.71+.48*np.sin(3*b.v)+.38*b.light,-2)


def finish(b, mat):
    # Merge a clipped stroke at a face boundary with its closest tone. A tiny
    # island spanning several different crevices needs one dominant plane.
    tone = b.tone
    relief = b.height
    tex.cluster(tone,relief)
    if mat == SCALE and all(not edge.any() for edge in (tone[0],tone[-1],tone[:,0],tone[:,-1])):
        # A small end-grain face fully across a fissure keeps an oxide glint.
        tone[0] = 2
        relief[0] = 125
    for _ in range(6):
        counts = np.bincount(tone.ravel(),minlength=7)
        mode = counts.argmax()
        if counts[max(0,mode-1):mode+2].sum()*2 >= tone.size:
            break
        anchor = np.argmax(np.convolve(counts,[1,1,1],mode="same"))
        distant = np.abs(tone.astype(int)-anchor)>1
        tone[distant] = tone[distant]+np.where(tone[distant]>anchor,-1,1)
        tex.cluster(tone,relief)
    return tex.channels(mat,tone,relief)


def heat_face(b, s, h):
    """Pair successive texels along the edge so an ember never breaks loose."""
    mask = h-hamon(s)
    frames = []
    for k in range(8):
        wave = math.tau*k/8
        ribbon = mask+.027*np.sin(s*1.35-wave)
        pool = np.sin(.99*s-wave)+.53*np.sin(1.74*s-wave*2+.66)
        code = np.rint(3.45+pool*.87-abs(ribbon)*18).clip(0,5).astype("B")
        code[(abs(ribbon)<.044)&(pool>.38)] = 5
        tex.cluster(code,np.zeros_like(code))
        frames.append(code)
    tile = tex.channels(FIRE,frames[4].copy(),np.full_like(frames[4],129))
    return tile, tex.RECIPES[FIRE].palette[np.array(frames)]


def paint(e, side, w,h, seed):
    group,num,part,mat = identify(e)
    b = tex.Brush(w,h,side,seed)
    b.reverse = side=="north"
    if b.reverse:
        b.light = -.085
    if mat in (STEEL,SCALE,RUBY):
        s, alt = coordinates(e,side,b.u,b.v)
        if group=="hamon" and side in BROAD:
            return heat_face(b,s,alt)
        if mat==STEEL:
            polished(b,part,s,alt)
        else:
            shell(b,group,part,s,alt)
    elif mat==BRASS:
        brass(b)
    else:
        striation(b,mat,part)
    return finish(b,mat),None


def pad(a):
    return np.pad(a,((PAD,PAD),(PAD,PAD))+((0,0),)*(a.ndim-2), mode="edge")


def islands(bb):
    entries = []
    for i,e in enumerate(bb["elements"]):
        group,_,part,mat = identify(e)
        for side, axes in zip(fast.FACES, [(2,1),(2,1),(0,2),(0,2),(0,1),(0,1)]):
            hot = group=="hamon" and side in BROAD
            # Keep the base block scale. Reserve twice the density for the
            # cracked cheeks, exposed facets, twisted cord and cutting line.
            detailed = side in BROAD or mat in (BRASS,CORD,SKIN) or part in ("ha","grind")
            ppu = 10 if hot else 8 if detailed else 4
            size = np.subtract(e["to"],e["from"])
            w,h = (max(2,int(size[j]*ppu+.5)) for j in axes)
            entries.append((not hot, -h,-w,i,side,ppu))
    sky = np.zeros(SIZE,int)
    for cold, nh,nw,i,side,ppu in sorted(entries):
        w,h = -nw,-nh
        span = np.lib.stride_tricks.sliding_window_view(sky[:SIZE if cold else CELL],w+6).max(1)
        x = int(span.argmin())
        y = int(span[x])
        if y+h+6 > (SIZE if cold else CELL):
            raise ValueError("Atlas full")
        sky[x:x+w+6] = y+h+6
        rect = [x+3,y+3,x+w+3,y+h+3]
        e = bb["elements"][i]
        e["faces"][side] = dict(texture=int(not cold),uv=rect)
        yield e,side,rect,ppu


def paint_atlas(bb):
    T.mkdir(exist_ok=True)
    maps = {ch:np.zeros((SIZE,SIZE)+{"albedo":(4,), "normal":(3,), "emissive":(3,)}.get(ch,()),"B")
            for ch in tex.CHANNELS}
    maps["normal"][:] = (128,128,255)
    maps["height"][:] = 128
    maps["albedo"][:] = (16,13,19,255)
    strip = np.zeros((8,CELL,CELL,4),"B")
    domain = np.zeros((SIZE,SIZE),bool)
    tiles, rects, density = {}, {}, {}
    for i,(e,side,rect,ppu) in enumerate(islands(bb)):
        x,y,r,d = rect
        key = (e["name"],side)
        density[ppu] = density.get(ppu,0)+1
        area = np.s_[y-2:d+2,x-2:r+2]
        tile, frames = paint(e,side,r-x,d-y,157+i)
        tiles[key],rects[key] = tile,rect
        for ch,a in tile.maps.items():
            maps[ch][area] = pad(a)
        if frames is not None:
            domain[area] = True
            for tick,frame in enumerate(frames):
                strip[tick][area][:,:,:3] = pad(frame)
                strip[tick][area][:,:,3] = 32
    maps["mer"] = np.dstack([maps["metallic"],maps["emissive"].max(2),maps["roughness"]])
    for ch,a in maps.items():
        tex.save_channel(T/(ch+".png"),ch,a)
    tex.save_channel(T/"emissive_anim.png","emissive",strip.reshape(8*CELL,CELL,4))
    return audit(bb,tiles,rects,domain,density)


def audit(bb,tiles,rects,domain,density):
    maps = {ch:np.array(Image.open(T/(ch+".png"))) for ch in (*tex.CHANNELS,"mer")}
    strip = np.array(Image.open(T/"emissive_anim.png")).reshape(8,CELL,CELL,4)
    stats = tex.audit_deai_textures(tiles,uvs=rects,atlas=maps)
    assert np.array_equal(maps["mer"],np.dstack([maps["metallic"],maps["emissive"].max(2),maps["roughness"]]))
    assert np.array_equal(strip[4,:,:,:3],maps["emissive"][:CELL,:CELL])
    mask = domain[:CELL,:CELL]
    assert np.array_equal(domain,maps["emissive"].any(2))
    leaks = np.count_nonzero(maps["mer"][:,:,1][~domain])+np.count_nonzero(strip[:,~mask])
    assert not leaks and (strip[:,mask,3]==32).all()
    assert all(tex.pixel_defects(a,"emissive")== (0,0) for a in strip)
    hot = [key for key,tile in tiles.items() if tile.material==FIRE]
    for key in hot:
        x,y,r,d = rects[key]
        assert key[0].startswith("hamon_") and key[1] in BROAD
        for frame in strip:
            assert tex.pixel_defects(frame[y:d,x:r],"albedo")== (0,0)
    unique = len({a.tobytes() for a in strip})
    assert unique==8
    quiet = [v["min_face_quiet_pct"] for v in stats["materials"].values() if "min_face_quiet_pct" in v]
    stats.update(min_quiet_pct=min(quiet), face_density_px_per_bb=density, uv_padding=PAD,
                 emission_leaks=int(leaks), flipbook=dict(size=[CELL,CELL], frames=8,
                 fps=10,unique=unique,faces=len(hot),checkerboards=0,orphans=0))
    group = uid("brushed_metal")
    bb["texture_groups"] = [dict(name="Fall • Rathalos",uuid=group,is_material=True)]
    bb["resolution"] = dict(width=SIZE,height=SIZE)
    bb["textures"] = []
    for i,k in enumerate(("albedo","emissive_anim","normal","height","mer","roughness","metallic","emissive")):
        name = k+".png"
        size = CELL if i==1 else SIZE
        raw = base64.b64encode((T/name).read_bytes()).decode()
        t = dict(name=name,uuid=uid(k),id=str(i),width=size,height=size*8 if i==1 else size,
                 uv_width=size,uv_height=size,visible=True,internal=True,path="",file_format="png",
                 source="data:image/png;base64,"+raw,render_mode="default")
        if i==1:
            t.update(render_mode="emissive",fps=10,frame_time=2,frame_order_type="loop")
        elif i<5:
            t.update(group=group,pbr_channel="color" if i==0 else k)
        bb["textures"].append(t)
    return stats
