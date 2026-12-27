"""Crimson Blade material studies. Face-local pixel brushes, UV layout and maps."""
import base64
import io
import math

import numpy as np
from PIL import Image

import deai_mc_tex as ink
import preview_bbmodel_fast as fast
from valstrax_motion import live_face, uid

SIZE, CELL, PAD = 1024, 192, 2
PEARL, EDGE, SLATE = "pearl_titanium", "polished_edge", "slate_alloy"
COAL, RUBY, BLOOD = "carbon_obsidian", "scarlet_lacquer", "garnet_laminate"
HIDE, CORD, LIGHT = "wrapped_hide", "silk_braid", "dragon_plasma"
BROAD = ("east", "west")
# The middle chip sets the broad plane. Pearl shadow stays slate blue.
ink.RECIPES.update({
    PEARL: ink.Recipe("7a89a4 95a4ba afbccd c4cbd4 d4dce5 e2edf1 f3f7f8", (79,122), (172,224), 47),
    EDGE: ink.Recipe("606e89 8293b0 aabdd3 c0d2e1 d9e4ea eaf3f8 f9fafa", (52,104), (194,241), 60),
    SLATE: ink.Recipe("151927 202533 2a3040 353c4e 424e60 596980 7688a0", (87,148), (137,205), 46),
    COAL: ink.Recipe("090c13 0d1119 12151e 161922 1e2330 2c3446 414958", (178,225), (9,46), 29),
    RUBY: ink.Recipe("490c20 6b0d23 8c1125 aa1829 c62536 df3f4e f5747a", (92,148), (51,110), 48),
    BLOOD: ink.Recipe("210919 310c1a 480e20 5d1023 7a122a 941c37 b73749", (131,189), (33,74), 34),
    HIDE: ink.Recipe("100f15 191820 201d25 292329 322d36 443b46 574e55", (198,236), (0,0), 30),
    CORD: ink.Recipe("28121c 381920 51212b 662633 82303d 97404e a4505b", (175,222), (0,0), 36),
    LIGHT: ink.Recipe("8b0018 af0522 de0f2c ff1e38 ff3854 ff5d72 ff8a9a", (108,152), (0,0), 100)
})
ink.EMISSIVES.add(LIGHT)


def material(e, swatch):
    name = e["name"]
    if name.startswith(("grip_sleeve_wrap", "grip_sleeve_cord", "grip_sleeve_binding")):
        return CORD
    if name.startswith("grip_sleeve_hide"):
        return HIDE
    if name.startswith(("delta_spar_", "folding_cutting_edge_", "notched_prow_", "lower_coverts_")):
        if swatch in (1, 2):
            return COAL
        if swatch in (3, 4):
            return BLOOD
    if name.startswith(("dragon_phial_facet", "dragon_phial_glass", "dragon_fuller_bed_",
                        "dragon_fuller_jet_")) or name.endswith("_plenum"):
        return COAL
    if swatch == 0 and any(k in name for k in ("bevel", "point", "leading", "tang", "grind",
                                              "edge_", "ferrule", "flange", "washer", "blade")):
        return EDGE
    if swatch == 0 and name.startswith("hooked_fangs_silver"):
        return PEARL
    if name.startswith(("thruster_", "dragon_phial_enamel", "obsidian_chassis_race")) and swatch==3:
        return BLOOD
    return (PEARL, SLATE, COAL, RUBY, RUBY, HIDE)[swatch]


def register(bb):
    """All faces use distinct absolute atlas addresses, including the live crop."""
    dims = dict(zip(fast.FACES, [(2,1), (2,1), (0,2), (0,2), (0,1), (0,1)]))
    items = []
    for i,e in enumerate(bb["elements"]):
        size = np.subtract(e["to"], e["from"])
        mat = material(e, e["faces"]["east"]["uv"][0]//8)
        for side,(u,v) in dims.items():
            zone = live_face(e["name"],side)
            density = 10 if zone else 4
            w,h = [max(2, round(size[a]*density)) for a in (u,v)]
            items.append((not zone,-h,-w,i,side,zone,mat))
    top = np.zeros(SIZE, int)
    for static,nh,nw,i,side,zone,mat in sorted(items):
        w,h = -nw,-nh
        bound = SIZE if static else CELL
        row = np.lib.stride_tricks.sliding_window_view(top[:bound], w+6).max(axis=1)
        x = int(row.argmin())
        y = int(row[x])
        if y+h+6>bound:
            raise ValueError("Face atlas capacity exceeded")
        top[x:x+w+6] = y+h+6
        x,y = x+3,y+3
        e = bb["elements"][i]
        uv = [x,y,x+w,y+h]
        e["faces"][side] = dict(uv=uv, texture=4 if zone else 0)
        yield e,side,uv,zone,mat


def relief(b, mat, nominal, bevel):
    # One brushed direction per plane. Keep the micro-bevel independent of
    # changes in pigment, especially across the broad faces of a feather.
    b.height.fill(nominal)
    if b.w >= 4:
        b.height[:, 0] = nominal-3
        b.height[:, -1] = nominal+bevel
        if b.w >= 7:
            b.height[:, 1] = nominal-1
            b.height[:, -2] = nominal+max(1,bevel-1)
        if b.w >= 10 and mat in (SLATE, EDGE, RUBY):
            b.height[:, b.w//2:b.w//2+2] = nominal-2
    elif b.h >= 6:
        b.height[:2] = nominal+1
        b.height[-2:] = nominal-2


def titanium(b, name, side, mat, variant):
    """Two-tier chisel cuts and long reflections under a satin oxide film."""
    u, t = b.u, b.v
    flare = mat == EDGE
    leading = side in BROAD
    tone = 3 if leading or side=="south" else (4 if side=="up" else 2)
    if "keel" in name and leading:
        tone = 2
    b.tone.fill(tone)
    # At the lower ends of the overlapping plates a soft diagonal blue
    # return crosses only part of the face. The opposite ridge catches light.
    slant = .116+.036*variant
    shadow = t+u*slant
    b.tone[shadow > .82+slant*.45] = tone-1
    if b.h >= 8:
        b.tone[shadow>1.01+slant*.22] = max(0,tone-2)
    glint = t - u*(.11+variant*.023)
    if b.w>=3:
        b.tone[(glint < .33) & (glint > .08)] = tone+1
    if b.h >= 7:
        b.tone[(glint < .145) & (glint > .045) & (u>.32)] = min(6,tone+2)
        b.tone[(b.x==b.w-1) & (t < .67) & (t>.16)] = tone+1
        b.tone[(b.x==0) & (t>.57)] = tone-1
    if b.h >= 12 and leading:
        seam = u + .43*t
        b.tone[(seam < .53) & (seam > .37) & (t>.44) & (t<.75)] = tone-1
        if b.w>=5:
            x = b.w//2 + (1 if variant==1 else -1)
            b.tone[(b.x==x)&(t>.24)&(t<.43)] = tone+1
    if flare and b.h>=6:
        b.tone[(u>.67) & (t<.65)] = 5
        b.tone[(b.x==b.w-1) & (t<.32)] = 6
        b.tone[(b.x==0) & (t>.34)] = 1


def frame_metal(b, name, side, mat, variant):
    u,t = b.u,b.v
    lining = any(k in name for k in ("insulator","recess","gasket","runner","base_beak"))
    tone = 2 if lining or side=="down" else 3
    b.tone.fill(tone)
    arc = u + (.14+variant*.03)*t
    b.tone[arc < .27] = tone-1
    b.tone[(t>.74) & (arc < .72)] = tone-1
    b.tone[(arc>.72) & (t<.75)] = tone+1
    if b.h >= 7:
        b.tone[(b.x==b.w-1)&(t>.17)&(t<.49)] = tone+2
        b.tone[(t<.14)&(u>.21)] = tone+1
    if b.w>=5 and b.h>=11:
        # The milled reveal widens into a shallow socket at its foot.
        b.tone[(b.x==1)&(t>.42)&(t<.86)] = tone-2
        b.tone[(b.x<3)&(t>.75)&(t<.86)] = tone-2
        b.tone[(b.x==3)&(t>.68)&(t<.83)] = tone+1
    if name.startswith(("thruster_","louvers_")):
        b.tone[(t < .19)&(u < .76)] = tone+1
        b.tone[(t > .68)&(u>.35)] = tone-1


def crimson(b, name, side, mat, variant):
    """Hand-cut garnet facets with a long stem and two staggered branches."""
    u,t = b.u,b.v
    pale = side in ("up","south")
    b.tone.fill(3 if pale or side in BROAD else 2)
    slope = .21+variant*.041
    bed = u+slope*t
    b.tone[(bed<.32) | (t>.83)] = 2
    b.tone[(bed<.19) & (t>.48)] = 1
    b.tone[(bed>.68)&(t<.68)] = 4
    if b.h>=7:
        b.tone[(b.x==b.w-1)&(t<.43)] = 5
        b.tone[(b.x==0)&(t>.48)] = 1
    if b.h>=12 and b.w>=4:
        # Offset branching cuts rather than a repeated all-over motif.
        off = .055*(variant-1)
        crease = t-.22*u+off
        b.tone[(crease>.48)&(crease<.63)&(u<.73)] = 2
        b.tone[(crease>.53)&(crease<.59)&(u<.51)] = 1
        b.tone[(crease>.41)&(crease<.48)&(u<.69)] = 4
        b.tone[(crease>.21)&(crease<.33)&(u>.46)] = 3
        if b.h>21:
            b.tone[(t>.49)&(t<.69)&(b.x==b.w-2)] = 5
            b.tone[(t>.26)&(t<.46)&(b.x==1)] = 3
    if name.endswith(("_pin_port","_pin_starboard","_enamel")):
        d = abs(u-.5)+abs(t-.5)
        b.tone[:] = np.select([d<.23,d<.48,d<.7],[4,3,2],1)


def leather(b, mat):
    u,t = b.u,b.v
    b.tone.fill(3)
    b.tone[(u<.22)|(t>.78)] = 2
    b.tone[(u>.55)&(t<.68)] = 4
    if b.h >= 10:
        for foot,run in [(.22,.26),(.61,.19)]:
            b.tone[(t>.1)&(t<.76)&(abs(u-.33*t-foot)<.11)] = 2
            b.tone[(u>foot)&(u<foot+run)&(t>.61)&(t<.75)] = 3


def surface(name, side, w, h, mat, i):
    b = ink.Brush(w,h,side,i)
    variant = (i//2 + int(side=="east"))%3
    if mat in (PEARL, EDGE):
        titanium(b,name,side,mat,variant)
    elif mat in (SLATE,COAL):
        frame_metal(b,name,side,mat,variant)
    elif mat in (RUBY,BLOOD):
        crimson(b,name,side,mat,variant)
    else:
        leather(b,mat)
    if side=="east":
        b.tone = b.tone[:,::-1].copy()
        b.height = b.height[:,::-1].copy()
    ink.cluster(b.tone,b.height)
    # Small facets need fewer chips than a full wing.
    for _ in range(4):
        count = np.bincount(b.tone.ravel(),minlength=7)
        mode = count.argmax()
        if count[max(mode-1,0):mode+2].sum()*2 >= b.w*b.h:
            break
        center = np.argmax(np.convolve(count,[1,1,1],"same"))
        b.tone = np.clip(b.tone, max(center-1,0), center+1).astype("B")
        ink.cluster(b.tone,b.height)
    # Shape relief afresh after joining chipped pigment tips. This keeps the
    # tangent field smooth across the brushwork.
    level = 126 if mat==BLOOD else (129 if mat==PEARL and side in BROAD else 128)
    relief(b,mat,level,{EDGE:4,RUBY:3,CORD:1,HIDE:1}.get(mat,2))
    if side=="east":
        b.height = b.height[:,::-1].copy()
    return b.finish(mat)


def plasma(name, zone, side, w, h):
    """The wave travels along the channel, through the phial and down each bell."""
    y,x = np.indices((h,w))
    u,t = (x+.5)/w,(y+.5)/h
    if side=="east":
        u = 1-u
    frames = []
    for tick in range(8):
        phase = math.tau*tick/8
        if zone=="fissure":
            s = (1-t)*12.747 if "_bed_" in name else (1-t)*7.29+10.81
            wave = phase + .76*s
            d = abs(u-.5-.115*np.sin(1.72*s+phase)-.052*np.sin(.52*s-phase))
            value = 5.6-10.7*d + 1.38*np.cos(wave)+.72*np.cos(1.6*s+phase)
        elif zone=="phial":
            radius = np.maximum(abs(u-.5),abs(t-.5)) if name.endswith("glass") else abs(u-.5)+abs(t-.5)
            value = 6.6 - radius*(9.8 if name.endswith("glass") else 4.5) + np.cos(phase-7*radius)
            value += .38*np.cos(8*u+phase+t*4)
        else:
            wave = phase+(.0 if "port" in name else math.pi*.5)
            value = 6.12-8.85*abs(u-.49)-3.8*abs(t-.5) + 1.54*np.cos(9*t-wave+.6*np.sin(9*u))
        tone = np.clip(np.rint(value),0,6).astype("B")
        ink.cluster(tone,np.zeros_like(tone))
        frames.append(tone)
    tile = ink.channels(LIGHT,frames[4].copy(),np.full((h,w),126,"B"))
    return tile, ink.RECIPES[LIGHT].palette[np.array(frames)]


def pad(a):
    return np.pad(a, ((PAD,PAD),(PAD,PAD))+((0,0),)*(a.ndim-2), mode="edge")


def paint(bb, directory):
    directory.mkdir(exist_ok=True)
    maps = {k:np.zeros((SIZE,SIZE)+{"albedo":(4,),"normal":(3,),"emissive":(3,)}.get(k,()),"B")
            for k in ink.CHANNELS}
    maps["albedo"][:] = [18,20,28,255]
    maps["normal"][:] = [128,128,255]
    maps["height"][:] = 128
    strip = np.zeros((8,CELL,CELL,4),"B")
    tiles, rects = {}, {}
    for e,side,rect,zone,mat in register(bb):
        x,y,r,d = rect
        area = np.s_[y-PAD:d+PAD,x-PAD:r+PAD]
        if zone:
            tile, frames = plasma(e["name"],zone,side,r-x,d-y)
            for k,frame in enumerate(frames):
                strip[k][area][:,:,:3] = pad(frame)
                strip[k][area][:,:,3] = 32
        else:
            tile = surface(e["name"],side,r-x,d-y,mat,len(tiles))
        key = (e["name"],side)
        tiles[key], rects[key] = tile,rect
        for ch,image in tile.maps.items():
            maps[ch][area] = pad(image)
    maps["mer"] = np.dstack((maps["metallic"],maps["emissive"].max(2),maps["roughness"]))
    for ch, a in maps.items():
        ink.save_channel(directory/(ch+".png"),ch,a)
    ink.save_channel(directory/"emissive_anim.png","emissive",strip.reshape(8*CELL,CELL,4))
    return tiles,rects


def load_maps(directory):
    return {ch:np.array(Image.open(directory/(ch+".png"))) for ch in (*ink.CHANNELS,"mer")}


def audit(directory, tiles, rects):
    maps = load_maps(directory)
    strip = np.array(Image.open(directory/"emissive_anim.png")).reshape(8,CELL,CELL,4)
    stats = ink.audit_deai_textures(tiles, uvs=rects, atlas=maps)
    assert np.array_equal(maps["mer"], np.dstack([maps["metallic"],maps["emissive"].max(2),
                                                  maps["roughness"]]))
    # Independent exact-equality test also covers vector/scalar maps and
    # packed MER, where the lab normally tolerates small normal variations.
    def defects(a):
        indices = ink._rgb_key(a) if a.ndim==3 else a
        return np.array([ink.checker(indices).sum(),ink.singles(indices).sum()])

    used = np.zeros((SIZE,SIZE),"B")
    live = np.zeros_like(used)
    totals = np.zeros(2,int)
    counts = {}
    for key,(x,y,r,d) in rects.items():
        zone = live_face(*key)
        area = np.s_[y-2:d+2,x-2:r+2]
        used[area] += 1
        for img in maps.values():
            totals += defects(img[y:d,x:r])
        if zone:
            counts[zone] = counts.get(zone,0)+1
            live[area] = 1
            for frame in strip:
                totals += defects(frame[y:d,x:r])
        for img in maps.values():
            assert np.array_equal(img[area], pad(img[y:d,x:r]))
    assert used.max()==1 and not totals.any(), (used.max(),totals)
    assert np.array_equal(strip[4,:,:,:3],maps["emissive"][:CELL,:CELL])
    assert all(ink.pixel_defects(frame,"emissive")== (0,0) for frame in strip)
    assert len({frame.tobytes() for frame in strip})==8
    mask = live[:CELL,:CELL].astype(bool)
    leaks = np.count_nonzero(strip[:,~mask]) + np.count_nonzero(maps["mer"][:,:,1][live==0])
    assert not leaks and np.all(strip[:,mask,3]==32)
    chips = np.unique(strip[:,mask,:3].reshape(-1,3),axis=0)
    assert sorted(chips.tolist()) == sorted(ink.RECIPES[LIGHT].palette.tolist())
    assert counts == {"fissure":4,"exhaust":2,"phial":4}
    quiet = [row for row in stats["materials"].values() if "quiet_pct" in row]
    stats.update(quiet_pct=round(sum(r["quiet_pct"]*r["texels"] for r in quiet)/
                 sum(r["texels"] for r in quiet),3), min_face_quiet_pct=min(
                 r["min_face_quiet_pct"] for r in quiet), uv_padding=2, padded_overlaps=0,
                 exact_unpadded_orphans=int(totals[1]), exact_unpadded_checkers=int(totals[0]),
                 emission_leaks=int(leaks), emission_faces=counts,
                 flipbook=dict(frame_size=[CELL,CELL], frames=8, fps=10, unique=8,
                               atlas_phase=4, palette=["#%02X%02X%02X"%tuple(c) for c in chips]))
    return stats


def embed(bb, directory):
    """A common UV address space, with a second 8-frame native PBR material."""
    maps = load_maps(directory)
    strip = np.array(Image.open(directory/"emissive_anim.png")).reshape(8,CELL,CELL,4)
    bb["resolution"] = dict(width=SIZE,height=SIZE)
    bb["textures"] = []
    bb["texture_groups"] = [dict(name=name,uuid=uid(code),is_material=code!="channels")
        for code,name in (("body","01  /  Pearl titanium"), ("plasma","02  /  Dragon energy"),
                          ("channels","03  /  Separated channels"))]

    def add(key, group, channel, pixels=None):
        if pixels is None:
            raw = (directory/(key+".png")).read_bytes()
            w,h = Image.open(io.BytesIO(raw)).size
        else:
            buf = io.BytesIO()
            Image.fromarray(pixels).save(buf,format="PNG")
            raw = buf.getvalue()
            h,w = pixels.shape[:2]
        tex = dict(name=key+".png", uuid=uid("map/"+key), path="", mode="bitmap", internal=True,
                   id=str(len(bb["textures"])), width=w,height=h,uv_width=w,uv_height=w,
                   file_format="png", group=uid(group), pbr_channel=channel,
                   visible=group!="channels" and channel=="color",
                   render_mode="emissive" if group=="plasma" and channel=="color" else "default",
                   source="data:image/png;base64,"+base64.b64encode(raw).decode())
        if h>w:
            tex.update(fps=10, frame_time=2, frame_order_type="loop", frame_interpolate=False)
        bb["textures"].append(tex)

    native = dict(albedo="color",normal="normal",height="height",mer="mer")
    for k,ch in native.items():
        add(k,"body",ch)
    add("emissive_anim","plasma","color")
    for k in ("normal","height","mer"):
        tile = maps[k][:CELL,:CELL]
        frames = np.repeat(tile[None],8,axis=0)
        if k=="mer":
            frames[:,:,:,1] = strip[:,:,:,:3].max(3)
        add(k+"_anim","plasma",k,frames.reshape((CELL*8,CELL)+tile.shape[2:]))
    for k in ("roughness","metallic","emissive"):
        add(k,"channels","color")
