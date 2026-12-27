"""24 fps mechanics and native exposure of the existing inserts in Crimson Blade."""
import math
from uuid import NAMESPACE_URL, uuid5

import numpy as np

FPS = 24
AXE = "axe_idle_cold"
OPEN = "morph_axe_to_sword"
SWORD = "sword_idle_charged"
FIRE = "zero_sum_dragon_discharge"
CLOSE = "morph_sword_to_axe"
LENGTH = {AXE: 96, OPEN: 48, SWORD: 96, FIRE: 96, CLOSE: 48}
SIDES = ("port", "starboard")
PEAK = 48
ROOT = "reddnaught_dunat"
# Only the exposed planes of these eight existing W1 parts receive the live material.
GATES = {
    "phial_lens": ["dragon_phial_glass", "dragon_phial_facet"],
    "fissure_root": ["dragon_fuller_bed_"+s for s in SIDES],
    "fissure_tip": ["dragon_fuller_jet_"+s for s in SIDES],
    **{"burner_"+s: ["thruster_"+s+"_plenum"] for s in SIDES},
}


def uid(label):
    return str(uuid5(NAMESPACE_URL, "Tass/04_Valstrax_SA/W2/"+label))


def live_face(name, side):
    if name in GATES["phial_lens"] and side in ("east", "west"):
        return "phial"
    if name.endswith("_plenum") and side == "up":
        return "exhaust"
    if any(name in GATES[g] for g in ("fissure_root", "fissure_tip")):
        if side == ("west" if name.endswith("_port") else "east"):
            return "fissure"
    return None


def mount(bb):
    """Reparent just the light inserts in place. Preserve order of every W1 leaf."""
    names = {e["name"]: e for e in bb["elements"]}
    nodes = {}

    def collect(tree):
        for item in tree:
            if isinstance(item, dict):
                collect(item["children"])
            else:
                nodes[item] = tree
    collect(bb["outliner"])
    for name, parts in GATES.items():
        items = [names[p] for p in parts]
        pivot = np.mean([e["origin"] for e in items], axis=0).tolist()
        group = dict(name=name, uuid=uid(name), origin=pivot, rotation=[0, 0, 0], isOpen=False)
        bb["groups"].append(group)
        ids = [e["uuid"] for e in items]
        tree = nodes[ids[0]]
        k = tree.index(ids[0])
        assert ids == tree[k:k+len(items)]
        tree[k:k+len(ids)] = [dict(uuid=uid(name), children=ids)]


def ease(t):
    u = max(0., min(1., t))
    return u*u*(3-2*u)


def ramp(t, start, stop):
    return ease((t-start)/(stop-start))


def hermite(x, y, t):
    """Shape-preserving tangents. Stop at changes in the direction of travel."""
    x, y = np.array(x, float), np.array(y, float)
    d = np.diff(y, axis=0)/np.diff(x)[:, None]
    slope = np.zeros_like(y)
    a, b = d[:-1], d[1:]
    np.divide(2*a*b, a+b, out=slope[1:-1], where=(a*b > 0))
    i = min(len(x)-2, max(0, np.searchsorted(x, t)-1))
    span = x[i+1]-x[i]
    u = (t-x[i])/span
    return (y[i] + (y[i+1]-y[i])*ease(u) +
            span*u*(1-u)*((1-u)*slope[i]-u*slope[i+1]))


def actuator_paths(clay):
    tracks = {}
    for bone in clay["animators"].values():
        for channel in ("position", "rotation"):
            keys = [k for k in bone["keyframes"] if k["channel"] == channel]
            if keys:
                x = [k["time"] for k in keys]
                y = [[float(k["data_points"][0][a]) for a in "xyz"] for k in keys]
                tracks[bone["name"], channel] = (x, y)
    travel = []
    for f in range(LENGTH[OPEN]+1):
        t = np.clip((f-4)/36, 0., 1.)
        travel.append({key: hermite(x, y, t) for key, (x, y) in tracks.items()})
    return travel


# Poses are specified at the grip. Each mark is (axial BB, lateral BB, pitch,
# roll). F37–F66 of the discharge delivers three unequal compression strokes.
WINDUP = {
    OPEN: {0:(0,0,0,0), 5:(-.24,.08,1.7,-3), 15:(.14,-.27,-4,6),
           28:(.58,.28,-6.1,10), 38:(.32,-.07,.9,-2.2), 40:(-.32,.12,1.7,-3.2),
           43:(.09,-.04,-.7,1.2), 48:(0,0,0,0)},
    CLOSE: {0:(0,0,0,0), 7:(.12,.15,-2,2.9), 12:(-.34,-.07,2.8,-3.8),
            24:(-.52,-.32,5,-9.3), 39:(.1,.1,-.9,2), 44:(-.26,.04,-1.4,2.7),
            46:(.055,-.01,.48,-1.1), 48:(0,0,0,0)},
    FIRE: {0:(0,0,0,0), 10:(-.5,.19,2.8,-4), 22:(-2.7,.42,10.3,-13),
           27:(-3.02,.27,9.6,-11), 34:(4.9,-.62,-5.8,6.5),
           37:(3.22,.11,-2.1,1.8), 41:(4.3,-.22,-3.5,4.4),
           44:(3.35,.08,-1.8,2.3), 48:(5.15,0,-2,0), 51:(3.28,.11,-.2,-3),
           56:(4.45,-.14,-2.7,1.6), 60:(3.69,.09,-.95,-1.5),
           65:(5.47,-.18,-3.6,2.7), 69:(1.16,.5,4,-6.3),
           76:(-.79,.27,6.1,-7.7), 87:(.29,-.08,-1.31,1.74), 96:(0,0,0,0)}
}


def stance(clip, f):
    if clip in (AXE, SWORD):
        v = math.tau*f/LENGTH[clip]
        sway = 1 if clip == AXE else -.79
        return np.array([.21*math.sin(v), .085*math.sin(2*v), sway*1.18*math.sin(v),
                         2.8*sway*math.sin(v) - .54*math.sin(2*v)])
    marks = WINDUP[clip]
    y = hermite(list(marks), list(marks.values()), f)
    if f < 5:
        lead = stance(SWORD if clip != OPEN else AXE, f)
        return lead + (y-lead)*ramp(f,1,5)
    if f > LENGTH[clip]-5:
        tail = stance(AXE if clip == CLOSE else SWORD, f-LENGTH[clip])
        return tail + (y-tail)*ramp(LENGTH[clip]-f,1,5)
    return y


def exposure(t, clip, f):
    # Tint and intensity travel in the actual flipbook. The actuator moves a
    # sub-BB distance between a fully shielded face and its W1 surface.
    burst = clip == FIRE
    prime = ramp(f, 17, 32)*(1-ramp(f, 68, 82)) if burst else 0.
    lens = .94 + .025*ramp(t,.32,.59) + .035*prime
    base = .78 + .22*ramp(t,.44,.79)
    tip = .55 + .45*prime
    out = {("phial_lens", "scale"): (lens, 1, 1),
           ("fissure_root", "scale"): (base, 1, 1),
           ("fissure_tip", "scale"): (tip, 1, 1)}
    for i, side in enumerate(SIDES):
        gate = 0.
        if burst:
            gate = ramp(f, 22+2*i, 34+2*i)*(1-ramp(f, 67+i, 78+i))
        stroke = -.184*(1-gate)
        a = math.radians(10)
        out["burner_"+side, "position"] = (0, stroke*math.cos(a), stroke*math.sin(a))
    return out


def animate(bb):
    mount(bb)
    ids = {b["name"]:b["uuid"] for b in bb["groups"]}
    path = actuator_paths(bb["animations"][0])
    loops = {AXE, SWORD}
    clips = []
    for clip, n in LENGTH.items():
        poses = []
        for f in range(n+1):
            frame = {AXE:0, OPEN:f, SWORD:48, FIRE:48, CLOSE:48-f}[clip]
            t = np.clip((frame-4)/36, 0., 1.)
            pose = dict(path[frame])
            pose.update(exposure(t, clip, f))
            y,z,rx,ry = stance(clip, f)
            pose[ROOT, "position"] = (0,y,z)
            pose[ROOT, "rotation"] = (rx,ry,0)
            if clip == FIRE:
                for i, side in enumerate(SIDES):
                    # The louvers pull clear of the inlet and flutter under load.
                    load = ramp(f, 15+i, 30+i)*(1-ramp(f, 68, 83))
                    pulse = math.sin(.73*(f-i))**2
                    pose["louvers_thruster_"+side, "position"] = (0,0,.167-load*(.088+.064*pulse))
            poses.append(pose)

        animators = {}
        for bone, channel in poses[0]:
            data = np.round([p[bone, channel] for p in poses], 9)
            track = animators.setdefault(ids[bone], dict(name=bone, type="bone",
                quaternion_interpolation=False, keyframes=[]))
            for i, v in enumerate(data.tolist()):
                if 0<i<n and np.array_equal(data[i-1],v) and np.array_equal(data[i+1],v):
                    continue
                track["keyframes"].append(dict(uuid=uid(f"{clip}/{bone}/{channel}/{i}"),
                    channel=channel, interpolation="linear", time=i/FPS,
                    data_points=[{key:str(value or 0) for key, value in zip("xyz", v)}]))
        clips.append(dict(name=clip, uuid=uid(clip), snapping=FPS, length=n/FPS,
                          loop="loop" if clip in loops else "hold", animators=animators))
    bb["animations"] = clips


def joins(scene):
    """Compare world corners read back at every valid boundary."""
    exits = {AXE:[AXE,OPEN], OPEN:[SWORD,FIRE,CLOSE], SWORD:[SWORD,FIRE,CLOSE],
             FIRE:[SWORD,FIRE,CLOSE], CLOSE:[AXE,OPEN]}
    limits = {name:[scene.collect_quads(name,t/FPS)[1] for t in (0,n)] for name,n in LENGTH.items()}
    delta = {a+" -> "+b:float(np.abs(limits[a][1]-limits[b][0]).max())
             for a,targets in exits.items() for b in targets}
    assert max(delta.values()) == 0
    return dict(fps=FPS, end_frames=LENGTH, join_errors_bb=delta,
                max_join_error_bb=max(delta.values()), corners_per_pose=len(limits[AXE][0]))
