"""Build the release directly from the approved Free model, then read it back."""
import base64
import json
from pathlib import Path

import numpy as np

import preview_bbmodel_fast as fast
import preview_pbr as pbr
import valstrax_motion as motion
import valstrax_paint as paint
import valstrax_studio as studio

ROOT = Path(__file__).resolve().parents[1]
M, T, P = (ROOT/name for name in ("Model","Textures","Preview"))
MASTER = M/"Valstrax_SA.bbmodel"
ALIAS = M/"Valstrax_SA_V2.bbmodel"
CLAY = M/"Valstrax_SA_W1.bbmodel"
REPORT = P/"deai_metrics.json"


def check_project(scene):
    model = scene.bb
    clay = json.loads(CLAY.read_bytes())
    cubes = model["elements"]
    geometry = lambda bb: [{k:v for k,v in e.items() if k!="faces"} for e in bb["elements"]]
    assert geometry(model)==geometry(clay)
    assert model["groups"][:len(clay["groups"])]==clay["groups"]
    assert len(cubes)==len(scene.elements)==430
    assert len({e["uuid"] for e in cubes})==430 and all(e["type"]=="cube" for e in cubes)
    assert all(len(e["faces"])==6 for e in cubes)
    shortest = min(min(np.subtract(e["to"],e["from"])) for e in cubes)
    assert shortest>=.28
    assert all(c["snapping"]==24 for c in model["animations"])
    assert [a["name"] for a in model["animations"]]==list(motion.LENGTH)
    assert all(abs(k["time"]*24-round(k["time"]*24))<1e-8 for a in model["animations"]
               for track in a["animators"].values() for k in track["keyframes"])
    assert all(bool(motion.live_face(e["name"],side))==(face["texture"]==4)
               for e in cubes for side,face in e["faces"].items())
    for name in (*paint.ink.CHANNELS,"mer","emissive_anim"):
        tex = next(t for t in model["textures"] if t["name"]==name+".png")
        assert base64.b64decode(tex["source"].split(",")[1])==(T/tex["name"]).read_bytes()
    assert MASTER.read_bytes()==ALIAS.read_bytes()
    return dict(cubes=len(cubes), meshes=0, groups=len(model["groups"]),
                min_dimension_bb=round(float(shortest),6), w1_cube_records_unchanged=True,
                w1_original_group_records_unchanged=True, identical_release_files=True,
                embedded_disk_maps_verified=8)


def light_check(scene):
    """Count lit surface samples before any studio bloom or reflected lighting."""
    zones = np.zeros((paint.SIZE,paint.SIZE),"B")
    keys = ["other","phial","exhaust","fissure"]
    for e in scene.elements.values():
        for side,face in e["faces"].items():
            zone = motion.live_face(e["name"],side)
            if zone:
                x,y,r,d = face["uv"]
                zones[y:d,x:r] = keys.index(zone)
    views = [(0,0,0),(0,180,0),(90,0,0),(-90,0,0),(0,90,0),(0,-90,0),
             (21,39,0),(-13,-34,0),(21,142,0),(-17,-138,0)]
    counts = {}
    for clip,frame in [(motion.AXE,0),(motion.SWORD,0),(motion.FIRE,motion.PEAK),
                       (motion.CLOSE,motion.LENGTH[motion.CLOSE])]:
        quads,_ = scene.collect_quads(clip,frame/motion.FPS)
        total = np.zeros(4,int)
        phase = frame*10//motion.FPS % 8
        strip = scene.textures[4]["arr"].reshape(8,paint.CELL,paint.CELL,4)
        for view in views:
            rotation = fast.matrix_zyx(*view)@studio.PROFILE
            items = [(v@rotation.T,uv,k) for v,uv,k in quads]
            camera = pbr.camera(studio.EYE,items,640,392,1.06)
            mask,hits = pbr.raster(items,camera,640,392)
            x,y = hits[:,3:5].astype(int).T
            live = zones[y,x]
            selected = live>0
            assert strip[phase,y[selected],x[selected],:3].max(1).all()
            total += np.bincount(live,minlength=4)
        counts[clip] = {key:int(total[i]) for i,key in enumerate(keys) if i}
    assert sum(counts[motion.AXE].values()) == sum(counts[motion.CLOSE].values()) == 0
    assert counts[motion.SWORD]["exhaust"] == 0 and counts[motion.SWORD]["phial"]>0
    assert counts[motion.SWORD]["fissure"]>0 and min(counts[motion.FIRE].values())>0
    return dict(views=len(views), resolution=[640,392], cold_visible_emission_pixels=0,
                visible_emitting_pixels_by_zone=counts)


def release(part, dense):
    P.mkdir(exist_ok=True)
    if part!="studio":
        bb = json.loads(CLAY.read_bytes())
        bb["name"] = "04   /   Crimson Blade   ·   Valstrax Switch Axe"
        bb["model_identifier"] = "valstrax_sa"
        motion.animate(bb)
        tiles,rects = paint.paint(bb,T)
        textures = paint.audit(T,tiles,rects)
        paint.embed(bb,T)
        payload = (json.dumps(bb,ensure_ascii=False,allow_nan=False,separators=(",",":"))+"\n").encode()
        MASTER.write_bytes(payload)
        ALIAS.write_bytes(payload)
        scene = fast.BBScene(MASTER)
        result = dict(geometry=check_project(scene), textures=textures, animations=motion.joins(scene),
                      emission=light_check(scene))
        print("Audited",textures["faces"],"faces.",result["emission"],flush=True)
        if dense:
            import valstrax_clearance
            result["clearance"] = valstrax_clearance.inspect(fast.BBScene(MASTER))
        REPORT.write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    if part!="model":
        studio.publish(fast.BBScene(MASTER),T,P)
