"""W2 build and readback. The approved W1 file is the geometry source."""
import base64
import json
import math
from pathlib import Path

import numpy as np

import build_rathalos_ls_v3 as clay
from build_rathalos_ls_v3 import fast
from rathalos_motion import DURATIONS, FPS, SLEEP, DRAW, READY, FIRE, RETURN, rig
from rathalos_paint import T, CELL, paint_atlas
from rathalos_studio import P, publish

FINAL = clay.ROOT / "Model/Rathalos_LS.bbmodel"
ALIAS = FINAL.with_name("Rathalos_LS_V2.bbmodel")


def joints(scene):
    """Read each independent endpoint from the serialized animation tracks."""
    endpoints = {}
    for clip,end in DURATIONS.items():
        for f in (0,end):
            endpoints[clip,f] = scene.collect_quads(clip,f/FPS)[1]
    joins = [(SLEEP,SLEEP), (READY,READY), (SLEEP,DRAW), (DRAW,READY),
             (READY,FIRE), (FIRE,READY), (FIRE,RETURN), (READY,RETURN), (RETURN,SLEEP)]
    errors = {}
    for a,b in joins:
        delta = endpoints[a,DURATIONS[a]]-endpoints[b,0]
        errors[a+" -> "+b] = float(np.linalg.norm(delta,axis=1).max())
    assert max(errors.values())==0., errors
    return errors


def fit(scene, approved):
    """Check the saved W1 geometry and the shape and timing of the W2 draw."""
    sword, saya = clay.assemblies(approved)
    fields = ("from","to","origin","rotation","uuid","type")
    for key, original in approved.elements.items():
        assert all(original[field]==scene.elements[key][field] for field in fields)
    elements = list(scene.elements.values())
    extra = [e for e in elements if e["uuid"] not in approved.elements]
    assert len(extra)==10 and all(e["name"].startswith("hamon_") for e in extra)
    assert len(elements)<=430 and all(e["type"]=="cube" for e in elements)
    edge = min(min(np.subtract(e["to"],e["from"])) for e in elements)
    assert edge>=.28
    assert np.array_equal(scene.collect_quads()[1][:len(sword)*8],approved.collect_quads()[1][:len(sword)*8])
    # The inlay rests inside the steel, with even less depth in the cold clips.
    # Include its entire rest stock in the continuous circular fit calculation.
    for e in extra:
        points,faces = scene.cube_data[e["uuid"]]
        sword[e["name"]] = (points-clay.ORIGIN, faces)
    gap = clay.clearance(sword,saya)
    tight = min(gap,key=gap.get)
    assert gap[tight]>=.22
    tip = max(clay.envelope(p)[1] for p,_ in sword.values())
    lip = min(clay.envelope(p)[0] for p,_ in saya.values())
    free_angle = math.degrees(tip-lip)
    # Away from the throat both rigid assemblies occupy separate depth planes.
    # The common bearing rotation is factored out. Linear keys between full
    # splits retain the same depth gap, including through the downward slash.
    cross_depth = max(abs(p[:,2]).max() for p,_ in sword.values()) + max(
        abs(p[:,2]).max() for p,_ in saya.values())
    sampled, angles = 0, {}
    hidden = {}
    for clip,end in DURATIONS.items():
        tracks = scene.clips[clip]
        def sample(name, ch, f):
            return np.array(fast.eval_channel(tracks[name][ch],f/FPS,[0,0,0]))
        sweep = []
        for f in np.arange(0,end+.125,.25):
            wrist = sample("katana","rotation",f)
            carrier = sample("sword_carrier","position",f)
            mount = sample("saya_root","position",f)
            angle = -sample("draw_arc_pivot","rotation",f)[2]
            sweep.append(angle)
            if clip in (DRAW, RETURN, SLEEP) and carrier[2]-mount[2]<cross_depth+.22:
                assert not wrist.any() and not carrier[:2].any()
                assert np.array_equal(mount[:2],[0.,clay.DISPLAY_GAP])
                if carrier[2]!=mount[2]:
                    assert angle>free_angle, (clip,f,angle)
            else:
                # The combat idle rolls very slightly about the grip's X axis.
                allowance = 8*abs(math.sin(math.radians(wrist[0])))
                assert carrier[2]-mount[2]-allowance-cross_depth>=.22
            sampled += 1
        angles[clip] = float(max(sweep))
        gates = [t for key,t in tracks.items() if key.startswith("hamon_")]
        if clip!=FIRE:
            assert all(float(k["data_points"][0]["z"])==0. for track in gates for k in track["scale"])
            hidden[clip] = True
    return dict(cubes=len(elements), meshes=0, minimum_dimension_bb=round(float(edge),6),
                original_cubes_unchanged=len(approved.elements), heat_inserts=len(extra),
                blade_segments=len(clay.STATIONS)-1, radius_bb=clay.R, groups=len(scene.groups),
                clearance_lower_bound_bb=math.floor(gap[tight]*1e6)/1e6, closest=tight,
                angular_exit_deg=free_angle, sweep_degrees=angles, quarter_frame_checks=sampled,
                cold_clips=hidden, method="Continuous radial bounds along the circle, then transverse separation in the bearing frame.")


def light_check(scene):
    """Count actual glowing samples from the material atlas in the actor poses."""
    import preview_pbr as pbr
    strip = next(t for t in scene.textures if t["emissive"])
    assert (strip["frames"],strip["fps"])==(8,10)
    power = strip["arr"].reshape(8,CELL,CELL,4)[4,:,:,3]
    lit = []
    for clip,f in [(None,0),(SLEEP,0),(DRAW,16),(READY,24),(FIRE,0),(FIRE,29),
                   (FIRE,96),(RETURN,49)]:
        q,_ = scene.collect_quads(clip,f/FPS)
        for direction in ([0.,0.,1.],[0.,0.,-1.]):
            view = pbr.camera(direction,q,1152,468,1.045)
            _,hits = pbr.raster(q,view,1152,468)
            x,y = hits[:,3:5].astype(int).T
            select = (x<CELL)&(y<CELL)
            pixels = int(np.count_nonzero(power[y[select],x[select]]))
            assert (pixels>0)==(clip==FIRE and f==29), (clip,f,pixels)
            lit.append(dict(clip=clip or "edit",frame=f,side="south" if direction[2]>0 else "north",
                            visible_heat_pixels=pixels))
    return lit


def build():
    source = clay.MODEL.read_bytes()
    bb = json.loads(source)
    bb.update(name='Wyvern Blade “Fall” • 雄火龙太刀',model_identifier="rathalos_ls")
    rig(bb)
    print("Painting faces and auditing the PNG readback",flush=True)
    report = paint_atlas(bb)
    data = (json.dumps(bb,ensure_ascii=False,separators=(",",":"))+"\n").encode()
    # Only publish an alias after the written model and all endpoints agree.
    FINAL.write_bytes(data)
    scene = fast.BBScene(FINAL)
    assert all(base64.b64decode(t["source"].split(",",1)[1])==(T/t["name"]).read_bytes()
               for t in scene.bb["textures"])
    assert all(a["snapping"]==FPS and a["length"]*FPS==DURATIONS[a["name"]]
               for a in scene.bb["animations"])
    shape = fit(scene,fast.BBScene(clay.MODEL))
    errors = joints(scene)
    print("Shape and draw",shape,"\nJoins",errors,flush=True)
    report.update(geometry=shape, animations=dict(fps=FPS, frame_lengths=DURATIONS,
                  join_error_bb=errors,max_join_error_bb=max(errors.values())),
                  heat_readback=light_check(scene))
    ALIAS.write_bytes(data)
    assert ALIAS.read_bytes()==FINAL.read_bytes() and clay.MODEL.read_bytes()==source
    report.update(models_identical=True,clay_preserved=True,embedded_pngs_verified=len(bb["textures"]),
                  renderer="BBScene + preview_pbr GGX, offline")
    publish(scene)
    (P/"deai_metrics.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print("Finished",FINAL.name,ALIAS.name,flush=True)
