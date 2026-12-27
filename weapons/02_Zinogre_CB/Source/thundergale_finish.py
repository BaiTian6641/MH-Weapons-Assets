"""Paint and assemble the W2 release from the frozen W1 outliner."""
import base64
import json
import math
from pathlib import Path
import numpy as np
from PIL import Image

import deai_mc_tex as tex
import preview_bbmodel_fast as bb
from build_zinogre_cb_v3 import MODEL as CLAY, ROOT, uid
from thundergale_motion import animate, readback, active_side

TEX, PRE = ROOT/"Textures", ROOT/"Preview"
MODEL = ROOT/"Model/Zinogre_CB.bbmodel"
ALIAS = ROOT/"Model/Zinogre_CB_V2.bbmodel"
N, FRAME = 1024, 128
PULSE = (.54, .63, .77, .92, 1., .87, .70, .59)


def recipes():
    # The two natural ramps share the Hunting Horn's umber and ice-silk stops.
    tex.RECIPES.update({
        "amber_chitin": tex.Recipe("42211c 64321e 854823 a96427 b8762c d4964a e5b36e",
                                    (163,201), (0,20), 68),
        "brow_horn": tex.Recipe("361d1c 53291f 773d23 955228 b07033 c88a47 dfaa68 "
                                 "1a4b51 122e39 65252a 87312b", (174,204), (0,16), 67, (2,1,1,2)),
        "wolf_silk": tex.Recipe("445f80 607e9b 89a5ba b1c6d5 cbdde3 e8ece8 fff6df",
                                 (225,234), (0,0), 65),
        "jade_scale": tex.Recipe("0b2532 103946 145260 197179 2a908f 55b4a5 9dd0b4 "
                                  "551e28 85302d ac4933", (130,183), (4,18), 69, (1,2,3)),
        "deep_scale": tex.Recipe("0a1e2a 102e3f 114555 195a69 237683 409993 7dc1a6 "
                                  "501e27 763030 9f4130", (144,191), (1,15), 64, (1,2,3)),
        "bloodcloth": tex.Recipe("2d101d 40121f 531627 6a2031 812f3e 9c414a bc6060",
                                  (218,232), (0,0), 44),
        "gunmetal": tex.Recipe("10131f 191f2e 273244 364458 546478 8093a4 baced3",
                                (79,124), (191,232), 49),
        "honed_steel": tex.Recipe("151c2b 232f40 35465d 52647d 7992a7 b4c8d3 e3ede8",
                                   (61,94), (211,238), 56),
        "dormant": tex.Recipe("08141f 0b202d 102e3e 123f50 1a5662 267078 428d8b",
                               (128,166), (0,12), 48),
        "fulgur": tex.Recipe("063c5b 075679 087d99 099fb9 12cde0 51eafa b2ffff",
                              (85,113), (0,0), 100)
    })
    tex.METALS.update(("gunmetal","honed_steel"))
    tex.EMISSIVES.add("fulgur")
    tex.MATTE_FACES.update(("amber_chitin","brow_horn","bloodcloth","jade_scale","deep_scale"))


def material(n, clay, side):
    if clay == 5:
        return "fulgur" if side == active_side(n) else "dormant"
    if clay == 2:
        return "wolf_silk"
    if clay == 4:
        return "bloodcloth"
    if n.startswith("harness_"):
        if n.endswith(("buckle","stud","ferrule","keeper","rivet")):
            return "honed_steel"
        return "deep_scale" if n.endswith("backplate") else "gunmetal"
    if n.startswith(("rear_channel_", "catch_", "retainer_", "phial_spine", "fork_key")):
        if n.endswith(("latch","rim")) or n.startswith(("catch_", "phial_spine")):
            return "honed_steel"
        return "deep_scale" if clay == 0 else "gunmetal"
    if n.startswith("pivot_crest_"):
        return "brow_horn" if clay == 1 else "deep_scale"
    if n.startswith(("middle_tube_", "upper_wrap_", "lower_grip_")) and "pommel" not in n:
        return "gunmetal" if n.endswith(("barrel","binding","tang")) else "honed_steel"
    if n.startswith("edges_"):
        inward = "east" if "_left_" in n else "west"
        if n.endswith(("_lip","_root")) or ("prong" in n and side == inward):
            return "honed_steel"
    if clay == 1:
        return "amber_chitin"
    if clay == 3:
        return "deep_scale" if n.startswith(("jaw_", "shield_core", "wing_")) else "gunmetal"
    dark = ("_jowl_", "_maxilla_", "_root", "_liner", "seat", "_crease", "_nasal",
            "_keel", "_key", "_chevron", "_chin", "_shoulder", "_lip", "_mantle")
    return "deep_scale" if any(k in n for k in dark) else "jade_scale"


def keratin(b,n,side,mat):
    """Split a long honey ridge with tapered umber folds. Preserve broad midtones."""
    u = 1-b.u if ("_left_" in n) != (side=="north") else b.u
    shield = n.startswith(("wing_", "jaw_", "shield_", "pivot_"))
    t = b.v if shield else 1-b.v
    end = side in ("up","down")
    front = side in ("south","north")
    ridge = "ridge" in n or "thorn" in n
    tip = n.endswith(("_5","_6")) or "prong_4" in n or n.endswith("horn_2")
    phase = b.rng.uniform(-.13,.13)
    if mat == "brow_horn" and "_lip_" in n:
        # A fractured brow above dark scale. Recess the two lateral joints.
        i = int(n[-1])
        b.tone[:] = (3,4,2,3,2,3,2,4)[i] if front else 2
        b.dab(b.v<.34, 4 if i in (3,4,5) else 3, 130)
        b.dab(u+.14*b.v<.35, (7,1,8,9,2,2,7,1)[i], 123)
        if i in (2,3,5,6):
            b.dab(u>.72, 5 if i in (3,5) else 10, 131 if i in (3,5) else 124)
        return
    level = 3 + int(ridge or tip)
    if end:
        level = min(5,level+1) if (side=="down")==shield else 2
        b.tone[:] = level
        b.dab(u+.37*b.v<.42, max(1,level-1), 126)
        b.dab(u+.45*b.v>1.12, min(6,level+1), 131)
        return
    if side in ("west","east"):
        level -= int((side=="east") == ("_right_" in n))
    b.tone[:] = level
    grain = u + (.21+phase)*(t-.4) - .19*(t-.39)**2
    b.dab(grain<.24, max(1,level-1), 125)
    b.dab((grain>.50)&(grain<.8), min(5,level+1), 131)
    b.dab((t<.14+.14*u)&(grain<.73), max(1,level-2), 123)
    if not ridge and not tip:
        b.dab((t<.085)&(grain<.5), 1, 122)
    if b.w>=4:
        ridge_line = grain*b.w
        for x in range(1,b.w,4):
            start = b.rng.uniform(.06,.4)
            stripe = (ridge_line>x-.23)&(ridge_line<x+.86)
            b.dab(stripe&(t>start)&(t<start+.43), max(1,level-1), 125)
            b.dab(stripe&(t>start+.47)&(t<start+.71), min(6,level+1), 131)
        b.dab((grain>.62)&(grain<.8)&(t>.62+phase)&(t<.92), 6 if ridge or tip else 5,132)
    if mat == "brow_horn":
        b.dab((t<.18)&(u<.61),7,124)
        b.dab((u<.27)&(t<.39),9,123)


def mantle(b,n,side,mat):
    """Irregular descending edges with a second, cooler plane beneath."""
    u = 1-b.u if ("_left_" in n) != (side=="north") else b.u
    t = b.v if n.startswith(("shield_", "jaw_", "wing_", "pivot_")) else 1-b.v
    lit = side in ("south","north","up")
    level = 3 if lit else 2
    if "socket" in n or "well" in n or "notch" in n or "seam" in n:
        level = 1
    if "rim" in n and n.startswith("pivot_"):
        level = 2
    b.tone[:] = level
    edge = t+.31*u-.12*np.cos(u*3)
    b.dab(edge<.24,max(0,level-1),124)
    b.dab((edge>.86)&(u<.63),min(5,level+1),131)
    if b.w>=4 and b.h>=4 and lit and level>=2:
        # One large plate on the smaller blocks, a loose course on the large ones.
        r = b.rng
        for row in range(-2,b.h,7):
            start = -r.choice((1,2,4))
            while start < b.w:
                span = r.choice((7,9,10,12))
                d = (u*b.w-start)/span
                arch = 2.4-7.1*(d-.41)**2+1.5*d
                trace = t*b.h-row-np.floor(arch)
                b.dab((d>.05)&(d<.76)&(trace>=0)&(trace<1), max(1,level-1),125)
                b.dab((d>.26)&(d<.89)&(trace>=1)&(trace<2), level+1,131)
                if r.random()<.52:
                    b.dab((d>.36)&(d<.68)&(trace>=1)&(trace<2), 5,132)
                start += span
        b.dab((u<.16)&(t>.39)&(t<.84),5,132)
    if side=="south" and n.startswith(("jaw_","shield_core_","pivot_")):
        # Crimson slivers stay in the low inner channel between jade scutes.
        if any(k in n for k in ("_brow_1","_malar_1","_jaw_2","_chevron","_ear_1","_chin_rib_2")):
            b.dab((u+.16*t<.33)&(t>.17)&(t<.77), 7,123)
            b.dab((u+.16*t<.29)&(t>.36)&(t<.71), 9,126)
        elif n.endswith(("muzzle_boss","chin_boss","nasal","rim_1","rim_7")):
            b.dab((u<.22)|(u>.78),8,123)
        elif n.endswith("lock"):
            b.dab((u<.32)&(t<.59),8,123)


def mane(b,n,side):
    # The shield was carved in elevation and turned over into the bearing frame.
    # Local -Y is the snowy tip, local +Y touches the brow.
    section = int(n[-1]) if n[-1].isdigit() else 2
    base = (0,3,4,5,5)[section]
    if "under" in n:
        base -= 1
    if side in ("east","west","north"):
        base -= 1
    if side in ("up","down"):
        base = min(6,base+1) if side=="down" else max(1,base-1)
        b.tone[:] = base
        b.dab(b.u+.23*b.v<.36, max(1,base-1),126)
        return
    t = b.v
    strand = b.u + (.19 if "left" in n else -.17)*(t-.4) + .08*(t-.32)**2
    b.tone[:] = base
    b.dab(t<.42-.12*b.u,max(0,base-1),125)
    b.dab((t>.61)&(strand<.59),min(6,base+1),130)
    if section==1:
        b.dab((t<.22)&(strand>.33),max(0,base-2),123)
    for i in range(1,b.w,4):
        v = b.rng.uniform(.1,.38)
        lock = (strand*b.w>i-.21)&(strand*b.w<i+.84)
        b.dab(lock&(t>v)&(t<v+.55),min(6,base+1),131)
        b.dab(lock&(t<v),max(0,base-1),125)


def hardware(b,n,side,mat):
    u,v = b.u,b.v
    bright = mat=="honed_steel"
    lit = side in ("south","west","up","north")
    lengthwise = b.h>=b.w
    x,y = (u,v) if lengthwise else (v,u)
    level = 3 if lit else 2
    if n.startswith("leaf_blade") and "spine" not in n:
        level -= 1
    b.tone[:] = level
    b.dab((x>.61)&(y>.35),max(1,level-1),126)
    b.dab((x<.24)&(y<.81),level+1,130)
    # A broad brushed reflection cut by a thinner bright facet.
    sheen = y+.21*x
    if lit:
        b.dab((sheen>.22)&(sheen<.41),4 if bright else 3,129)
        b.dab((sheen>.26)&(sheen<.34),5 if bright else 4,131)
        if max(b.w,b.h)>8:
            b.dab((x<.38)&(y>.68)&(y<.81),5 if bright else 4,130)
    if bright:
        b.dab((x<.31)&(y>.13)&(y<.63),5,132)
        b.dab((x<.31)&(y>.29)&(y<.48),6,134)
    elif min(b.w,b.h)>3:
        b.dab((x<.14)&(y>.24)&(y<.7),5,132)
        b.dab((x>.83)&(y>.58),1,123)
        if lit and any(k in n for k in ("retainer_", "_rail", "_block", "_barrel", "stanchion", "funnel")):
            b.dab((x<.18)&(y>.26)&(y<.59),6,133)
    if n.startswith(("harness_","rear_channel_")) and bright:
        b.dab((x>.43)&(y>.54),2,125)
        if side in ("north","down"):
            b.dab((x<.45)&(y<.31),3,128)
    if n=="rear_channel_rack":
        b.tone[:] = 1
        b.dab((x<.25)&(y<.84),2,128)


def textile(b,n,side):
    u,v = b.u,b.v
    fold = "_fold_" in n or n.endswith(("_arch","_turn","_strap"))
    phase = b.rng.uniform(-.14,.14)
    stripe = v+.24*u+phase
    b.tone[:] = 3 if fold else 2
    b.dab(stripe>.92,2 if fold else 1,125)
    b.dab((stripe<.52)&(u<.73),4 if fold else 3,130)
    b.dab((stripe<.25)&(u<.44),5 if fold else 3,131)
    if b.h>3:
        b.dab((u>.62)&(u<.85)&(stripe>.4)&(stripe<.79),2,126)
    if n.endswith("cuff_arch"):
        # The buckle interrupts the paired selvedges on the deployed strap.
        b.dab((v>.64)&(u<.38),4,130)
        b.dab((u>.7)&(v<.33),4,130)
        b.dab((u>.26)&(u<.73)&(v>.32),2,124)
    if side in ("east","west","down"):
        b.tone[:] = np.maximum(1,b.tone.astype(int)-1)


def aperture(b,n,mat):
    if mat=="dormant":
        b.tone[:] = 2
        b.dab((b.u<.52)&(b.v<.85),3,130)
        b.dab(b.v>.84,1,125)
        b.dab((b.u<.52)&(b.v<.28),4,131)
        return
    b.tone[:] = 4
    b.dab(b.u<.43,3,126)
    if n=="leaf_blade_fuller":
        for start,end,k in ((0,.08,2),(.21,.34,5),(.52,.7,5),(.75,.91,6)):
            b.dab((b.v>start)&(b.v<end)&(b.u>.3),k,130)
        b.dab((b.v>.36)&(b.v<.49)&(b.u<.34),2,124)
    elif n.startswith("rear_channel_socket"):
        b.dab(b.v<.63,5,130)
        b.dab(b.v<.32,6,132)
    else:
        b.dab(b.v>.66,5,131)
        b.dab((b.v>.12)&(b.v<.45),6,132)


def paint(n,mat,side,w,h,seed):
    b = tex.Brush(w,h,side,seed)
    if mat in ("amber_chitin","brow_horn"):
        keratin(b,n,side,mat)
    elif mat.endswith("scale"):
        mantle(b,n,side,mat)
    elif mat=="wolf_silk":
        mane(b,n,side)
    elif mat=="bloodcloth":
        textile(b,n,side)
    elif mat in ("fulgur","dormant"):
        aperture(b,n,mat)
    else:
        hardware(b,n,side,mat)
    tex.cluster(b.tone,b.height)
    # On the smallest faces keep the dominant pigment and merge the more
    # distant broken strokes into the adjacent tone, keeping shape and hue.
    if mat!="fulgur":
        steps = tex.RECIPES[mat].steps
        values = steps[b.tone]
        mid = np.bincount(values.ravel()).argmax()
        if (abs(values-mid)<=1).sum()*2<w*h:
            distant = abs(values-mid)>1
            b.tone[distant] = np.clip(values[distant], max(0,mid-1),min(6,mid+1))
    return b.finish(mat)


def texture_book(project):
    recipes()
    tiles, uvs = {}, {}
    sizes = []
    for i,e in enumerate(project["elements"]):
        u,v = e["faces"]["south"]["uv"][:2]
        clay = u//8 + 3*(v//8)
        dx,dy,dz = np.maximum(2,np.floor(np.subtract(e["to"],e["from"])*4+.5)).astype(int).tolist()
        spans = ((dz,dy),(dz,dy),(dx,dz),(dx,dz),(dx,dy),(dx,dy))
        for side,(w,h) in zip(bb.FACES,spans):
            mat = material(e["name"],clay,side)
            sizes.append((mat!="fulgur",-h,-w,i,side,mat))

    fill = dict(albedo=[16,25,34,255],normal=[128,128,255],roughness=217,metallic=0,
                emissive=[0,0,0],height=128)
    atlas = {k:np.broadcast_to(np.array(c,"B"),(N,N)+np.shape(c)).copy() for k,c in fill.items()}
    strip = np.zeros((8,FRAME,FRAME,4),"B")
    owners = np.zeros((N,N),"B")
    emitting = np.zeros((N,N),bool)
    # Reserve the first row for the common static / flipbook UV coordinates.
    x = y = 3
    row = 0
    for solid,nh,nw,i,side,mat in sorted(sizes):
        w,h = -nw,-nh
        e = project["elements"][i]
        name = e["name"]
        if x+w+3 > (N if solid else FRAME):
            x,y,row = 3,y+row+7,0
        assert y+h+3 <= (N if solid else FRAME)
        tile = paint(name,mat,side,w,h,17*i+tuple(bb.FACES).index(side))
        rect = [x,y,x+w,y+h]
        tiles[name,side], uvs[name,side] = tile, rect
        e["faces"][side] = dict(uv=rect,texture=int(not solid))
        pad = np.s_[y-2:y+h+2,x-2:x+w+2]
        owners[pad] += 1
        for k,src in tile.maps.items():
            atlas[k][pad] = np.pad(src,[(2,2),(2,2)]+[(0,0)]*(src.ndim-2),mode="edge")
        if not solid:
            emitting[pad] = True
            for tick,gain in enumerate(PULSE):
                strip[tick][pad][:,:,:3] = np.rint(atlas["emissive"][pad]*gain)
                strip[tick][pad][:,:,3] = 32
        x,row = x+w+7,max(row,h)
    atlas["mer"] = np.dstack((atlas["metallic"],atlas["emissive"].max(2),atlas["roughness"]))
    TEX.mkdir(exist_ok=True)
    for channel,arr in atlas.items():
        tex.save_channel(TEX/(channel+".png"),channel,arr)
    tex.save_channel(TEX/"emissive_anim.png","emissive",strip.reshape(8*FRAME,FRAME,4))

    images = {k:np.asarray(Image.open(TEX/(k+".png"))) for k in tex.CHANNELS}
    metrics = tex.audit_deai_textures(tiles,uvs=uvs,atlas=images)
    mer = np.asarray(Image.open(TEX/"mer.png"))
    film = np.asarray(Image.open(TEX/"emissive_anim.png")).reshape(strip.shape)
    defects = np.zeros(2,int)
    for face,(u,v,uu,vv) in uvs.items():
        if tiles[face].material=="fulgur":
            for tick in film:
                defects += tex.pixel_defects(tick[v:vv,u:uu,:3],"albedo")
    leaks = (images["emissive"].any(2) | (mer[:,:,1]>0)) & ~emitting
    strip_leaks = film.any(3) & ~emitting[:FRAME,:FRAME]
    materials = metrics["materials"].values()
    quiet = sum(m["texels"]*m.get("quiet_pct",0) for m in materials)
    area = sum(m["texels"] for m in materials if "quiet_pct" in m)
    metrics.update(pixels_per_bb=4,edge_padding=2,padded_overlaps=int((owners>1).sum()),
                   atlas_rows_used=y+row+2,frame_pixels=FRAME,strip_fps=10,strip_frames=8,
                   quiet_pct=round(quiet/area,3),
                   min_face_quiet_pct=min(m.get("min_face_quiet_pct",100) for m in materials),
                   emission_faces=sum(t.material=="fulgur" for t in tiles.values()),
                   emission_leaks=int(leaks.sum()+strip_leaks.sum()),
                   mer_mismatches=int(np.count_nonzero(mer!=atlas["mer"])),
                   mer_defects=tex.pixel_defects(mer,"mer"),
                   strip_checkers=int(defects[0]),strip_orphans=int(defects[1]),
                   strip_atlas_defects=tex.pixel_defects(film.reshape(-1,FRAME,4),"albedo"))
    assert not any(metrics[k] for k in ("padded_overlaps","emission_leaks","strip_checkers",
                                       "strip_orphans","mer_mismatches"))
    assert not any(metrics["mer_defects"]+metrics["strip_atlas_defects"])
    print("Reopened PNGs",len(tiles),"faces,",metrics["quiet_pct"],"% quiet",flush=True)
    return metrics


def embed(project):
    group = dict(name="Thundergale · horn, carapace and iron",uuid=uid("pbr"),is_material=True)
    textures = []
    for i,key in enumerate(("albedo","emissive_anim","normal","height","mer")):
        animated = key=="emissive_anim"
        w = FRAME if animated else N
        source = base64.b64encode((TEX/(key+".png")).read_bytes()).decode()
        item = dict(name=key+".png",id=str(i),uuid=uid("tex_"+key),internal=True,path="",
                    file_format="png",visible=True,width=w,height=w*8 if animated else w,
                    uv_width=w,uv_height=w,render_mode="default",
                    source="data:image/png;base64,"+source)
        if animated:
            item.update(render_mode="emissive",fps=10,frame_time=2,frame_order_type="loop")
        else:
            item.update(group=group["uuid"],pbr_channel="color" if key=="albedo" else key)
        textures.append(item)
    project.update(name="Despot’s Thundergale · 雷狼龙盾斧",model_identifier="zinogre_cb",
                   resolution=dict(width=N,height=N),textures=textures,texture_groups=[group])


def release(task):
    PRE.mkdir(exist_ok=True)
    if task != "studio":
        project = json.loads(CLAY.read_text())
        animate(project)
        metrics = texture_book(project)
        embed(project)
        data = (json.dumps(project,ensure_ascii=False,separators=(",",":"))+"\n").encode()
        MODEL.write_bytes(data)
        saved = bb.BBScene(MODEL)
        metrics.update(readback(saved,bb.BBScene(CLAY)))
        ALIAS.write_bytes(data)
        metrics["identical_models"] = MODEL.read_bytes()==ALIAS.read_bytes()
        (PRE/"deai_metrics.json").write_text(json.dumps(metrics,indent=2,ensure_ascii=False)+"\n")
    if task != "model":
        from thundergale_studio import publish
        publish(bb.BBScene(MODEL),TEX,PRE)
