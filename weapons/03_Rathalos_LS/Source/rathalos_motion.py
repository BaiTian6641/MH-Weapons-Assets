"""Rigid draw, wrist stroke and recessed hamon tracks. All times are frames."""
import math
import numpy as np

import build_rathalos_ls_v3 as clay
from build_rathalos_ls_v3 import fast, uid, R, ORIGIN, DISPLAY_GAP

FPS = 24
SLEEP, DRAW, READY, FIRE, RETURN = (
    "idle_sheathed", "iai_draw_slash", "combat_idle", "spirit_red_ignition", "sheathe_return")
DURATIONS = {SLEEP: 96, DRAW: 64, READY: 96, FIRE: 96, RETURN: 72}
# 41.5 BB of travel leaves the kissaki another 3.8 BB past the opening.
EXIT = 41.5
HAND = ORIGIN + [-3.7, -.78, 0]
PIVOT = ORIGIN + [*clay.CENTER, 0]
ZERO = np.zeros(3)
MOUNT = np.array([-9., 0., -2.25])
POSE = np.array([0., 0., 2.25])
LIP = np.array([0., DISPLAY_GAP, 0])
# These stations follow the lower grind. The base stock lies inside the steel
# in Edit mode. Only a small fraction of its thickness emerges during the pulse.
EDGES = (13.32, 16.55, 19.67, 22.92, 26.06, 29.33, 32.58, 35.76, 38.9, 42.09, 44.28)


def taper(s):
    return (s-10.1)/33.7


def hamon(s):
    """Irregular shallow wave shared between the polish and the inlaid seam."""
    return (-.595+.184*taper(s)+np.interp(s,
        [12.5, 14.6, 15.8, 17., 18.5, 21., 22.7, 24.1, 25.4, 28.8, 30.3, 32.8,
         34.1, 35.9, 37.2, 39.5, 40.8, 41.7, 43.6, 45.1],
        [0, .041, -.024, -.03, .048, -.048, .034, .051, -.019, .034, -.019, -.041,
         .049, -.024, -.031, .052, .013, .029, -.036, .054]))


def fit_rig(bb):
    """Parent the unchanged W1 assemblies and place ten solid vein inserts."""
    nodes = {}
    def index(node):
        if isinstance(node, str):
            return
        nodes[node["uuid"]] = node["children"]
        for child in node["children"]:
            index(child)

    sword, saya = bb["outliner"]
    index(sword)
    def parent(key, at, children):
        bb["groups"].append(dict(name=key, uuid=uid(key), origin=clay.coords(at),
                            rotation=[0,0,0], visibility=True, export=True, isOpen=False))
        return dict(uuid=uid(key), children=children, isOpen=False)

    inserts = []
    stock = clay.Sculpt()
    for i, (a,b) in enumerate(zip(EDGES, EDGES[1:])):
        k = f"hamon_{i+1:02d}"
        mid = (a+b)/2
        stock.group(k, None, clay.arc(mid))
        level = -.595+.184*taper(mid)
        stock.strake("inset", a,b, level-.153, level+.153, .302, clay.STEEL, lap=.46)
        e = stock.elements[-1]
        bb["elements"].append(e)
        inserts.append(parent(k, e["origin"], [e["uuid"]]))
    nodes[uid("katana")].extend(inserts)
    bb["outliner"] = [parent("bearing", ORIGIN+[12., 0., 0.],
                           [parent("sword_carrier", HAND, [sword]), saya])]


def ease(f, a, b):
    t = min(1., max(0., (f-a)/(b-a)))
    return t*t*t*(10+t*(6*t-15))


def curve(f, *keys):
    """Cubic Hermite easing, stopping at reversals, through-moving elsewhere."""
    if f <= keys[0][0]:
        return float(keys[0][1])
    if f >= keys[-1][0]:
        return float(keys[-1][1])
    def velocity(j):
        if j == 0 or j == len(keys)-1:
            return 0.
        (a,x),(b,y),(c,z) = keys[j-1:j+2]
        if (z-y)*(y-x) <= 0:
            return 0.
        return 2/((c-b)/(z-y)+(b-a)/(y-x))
    j = next(i for i in range(len(keys)-1) if f <= keys[i+1][0])
    (a,x),(b,y) = keys[j:j+2]
    t = (f-a)/(b-a)
    return x+(y-x)*t*t*(3-2*t) + (b-a)*t*(1-t)*((1-t)*velocity(j)-t*velocity(j+1))


def pose(clip, f):
    root, rest, grip, tilt = ZERO.copy(), ZERO.copy(), ZERO.copy(), 0.
    bank = 0.
    phase = 2*math.pi*(f % 96)/96
    sweep = 0.
    travel, lift, away = POSE.copy(), MOUNT.copy(), 0.
    if clip in (SLEEP, READY):
        breath = .5-.5*math.cos(phase)
        root[1] = breath*.26
        rest = np.array([1.36*math.sin(phase), 0., .79*breath])
        if clip == SLEEP:
            travel, lift = ZERO, LIP
        else:
            bank = 2.65*math.sin(phase)
            tilt = .57*breath
            lift[1] -= .32*breath
    elif clip in (DRAW, RETURN):
        # Identical rigid slide in either direction. Before leaving the mouth
        # only the common frame and the single circular pivot can move.
        t = f if clip == DRAW else (72-f)*.89
        away = ease(t, 6, 26)
        sweep = -math.degrees(EXIT/R)*away
        split = ease(t, 26, 33)
        travel = np.array([0., 0., split*POSE[2]])
        lift = LIP + [0., 0., split*MOUNT[2]]
        root[0] = curve(t,(0,0),(6,-.86),(18,8.8),(27,18),(37,14),(51,-1.2),(63,0))
        root[1] = curve(t,(0,0),(7,-.45),(26,-6.5),(34,-5.2),(46,.76),(63,0))
        rest[2] = curve(t,(0,0),(7,-4.25),(26,3.6),(37,2.7),(55,-.65),(63,0))
        if t >= 33:
            # Rebase the hand after the two weapons occupy separate Z planes.
            # The fixed wrist point cancels the offset of the distant arc pivot.
            sweep *= 1-ease(t,33,53)
            pivot_turn = fast.matrix_zyx(0,0,sweep)
            palm_shift = (pivot_turn-np.eye(3)) @ (HAND-PIVOT)
            start_shift = (fast.matrix_zyx(0,0,-math.degrees(EXIT/R))-np.eye(3)) @ (HAND-PIVOT)
            travel += start_shift*(1-ease(t,33,51))-palm_shift
            lift[:2] += (MOUNT-LIP)[:2]*ease(t,33,55)
            if clip == DRAW:
                tilt = curve(t,(33,-math.degrees(EXIT/R)),(39,37),(43,9),
                             (46,-22),(50,-15),(56,2.9),(64,0)) - sweep
                travel[1] += curve(t,(33,0),(40,2.1),(47,-1.8),(54,.44),(64,0))
                travel[0] += curve(t,(33,0),(39,-1.1),(47,3.6),(60,0))
            else:
                tilt = curve(t,(33,-math.degrees(EXIT/R)),(43,10),(53,6),(62,0))-sweep
                travel[1] += curve(t,(33,0),(43,.89),(52,1.53),(62,0))
    elif clip == FIRE:
        # Poised for the first surge, rising wind-up, fast descending cut, return.
        tilt = curve(f,(0,0),(12,-3.5),(23,0),(38,0),(53,63),(57,60),
                     (61,7),(64,-38),(68,-43),(78,6),(86,-1),(96,0))
        travel[0] += curve(f,(0,0),(11,-1),(23,0),(38,0),(54,-4),(64,4),(76,2),(96,0))
        travel[1] += curve(f,(0,0),(11,-.8),(23,0),(38,0),(55,7),(63,-3.8),(79,1),(96,0))
        rest[0] = curve(f,(0,0),(17,-2),(23,0),(38,0),(52,-16),(66,9),(81,-2),(96,0))
        lift[1] -= curve(f,(0,0),(23,.58),(38,.58),(56,2.16),(79,.54),(96,0))

    tracks = {"bearing":dict(position=root, rotation=rest), "sword_carrier":dict(position=travel),
              "draw_arc_pivot":dict(rotation=(0,0,sweep)), "katana":dict(rotation=(bank,0,tilt)),
              "saya_root":dict(position=lift)}
    for i,(a,b) in enumerate(zip(EDGES, EDGES[1:])):
        # Scales only across the steel. The strip never travels along the edge.
        gate = 0.
        if clip == FIRE:
            gate = ease(f, 4+i*1.26, 11+i*1.26)*(1-ease(f,72+i*.95,80+i*.95))
        reach = .465-.109*taper((a+b)/2)
        tracks[f"hamon_{i+1:02d}"] = dict(scale=(1.,1.,gate*reach/.151))
    return tracks


def rig(bb):
    fit_rig(bb)
    bb["animations"] = []
    for clip, end in DURATIONS.items():
        samples = [pose(clip, f) for f in range(end+1)]
        animators = {}
        for group, channels in samples[0].items():
            keys = []
            for channel in channels:
                data = np.round([s[group][channel] for s in samples], 9)+0.
                for f, xyz in enumerate(data):
                    if 0 < f < end and np.array_equal(data[f-1], xyz) and np.array_equal(xyz,data[f+1]):
                        continue
                    keys.append(dict(channel=channel, time=f/FPS, interpolation="linear",
                                uuid=uid(f"{clip}/{group}/{channel}/{f}"),
                                data_points=[dict(zip("xyz",map(str,xyz.tolist())))]))
            animators[uid(group)] = dict(type="bone", name=group, rotation_global=False, keyframes=keys)
        bb["animations"].append(dict(name=clip, uuid=uid(clip), length=end/FPS, snapping=FPS,
                loop="loop" if clip in (SLEEP, READY) else "hold", override=True, animators=animators))
