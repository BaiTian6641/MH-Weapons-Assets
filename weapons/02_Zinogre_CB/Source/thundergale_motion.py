"""Five 24 fps clips and a contact study read from the serialized hierarchy."""
import math
import numpy as np
import preview_bbmodel_fast as bb
from build_zinogre_cb_v3 import uid, ZERO, HAND, LOCK, SLIDE, SIDES

IDLE = "sns_idle_uncharged"
CHARGE = "sword_dock_phial_charge"
MORPH = "morph_sns_to_axe"
SAED = "axe_saed_overload"
RETURN = "morph_axe_to_sns"
LENGTHS = {IDLE:72, CHARGE:96, MORPH:48, SAED:96, RETURN:84}


def active_side(name):
    return "south" if name.startswith("rear_channel_socket") else "north"


def backing(name):
    if name.startswith("rear_channel_socket"):
        return "rear_channel_rack"
    if name.endswith("eye"):
        return name.replace("eye","socket")
    if name.endswith("split"):
        return name.replace("split","seam" if name.startswith("wing_") else "notch")
    return "leaf_blade_web"


def bind_lights(model):
    """Rotate the existing inserts about their long axes in their own sockets.
    C · Ry · C^-1 is identity in Edit. Both the clay cubes and the parent
    mechanisms retain their exact transforms. Each active side starts buried.
    """
    light = {e["uuid"]:e for e in model["elements"] if e["faces"]["south"]["uv"][:2]==[17,9]}
    gates = {}

    def visit(nodes):
        for i,child in enumerate(nodes):
            if isinstance(child,dict):
                visit(child["children"])
            elif child in light:
                e = light[child]
                n,r = e["name"], e["rotation"]
                def wrap(tag,angles,node):
                    bone = tag+n
                    model["groups"].append(dict(name=bone,uuid=uid(bone),origin=e["origin"],
                                                rotation=list(angles),isOpen=False))
                    return dict(uuid=uid(bone),children=[node])
                gate = "turn_"+n
                gates[gate] = n
                if any(r):
                    inv = bb.matrix_zyx(*r).T
                    angles = np.degrees([math.atan2(inv[2,1],inv[2,2]),math.asin(-inv[2,0]),
                                         math.atan2(inv[1,0],inv[0,0])]).tolist()
                    child = wrap("seat_",angles,child)
                child = wrap("turn_",ZERO,child)
                nodes[i] = wrap("axis_",r,child) if any(r) else child
    visit(model["outliner"])
    return gates


def ease(f,a,b):
    u = max(0.,min(1.,(f-a)/(b-a)))
    return u*u*(3-2*u)


def draw(f):
    """Wheel the hub while separated in Z. The fist stays in the open
    harness until the blade is seated. The last stroke is strictly coaxial.
    """
    advance = ease(f,9,39)
    wheel = ease(f,11,37)
    depth = 7.38*(ease(f,0,9)-ease(f,39,49))
    reach = ease(f,49,69)
    x = HAND[0]*(1-advance) - 3.8*math.sin(math.pi*advance)
    y = HAND[1] + (-21.2-HAND[1])*advance + (LOCK+21.2)*reach
    sword = (x,y,0)-HAND
    hub = (2.1*math.sin(math.pi*wheel),1.48*math.sin(math.pi*wheel),depth)
    return sword,30*advance,hub,-180*wheel,ease(f,12,32)


def flare(n):
    if n=="leaf_blade_fuller":
        return 0
    if n.startswith("rear_channel_socket"):
        return int(n[-1])*2
    return 12 if n.endswith("jaw_split") else 14 if n.endswith("eye") else 16


def tracks(clip,f,gates):
    phase = math.tau*f/LENGTHS[clip]
    wave, breath = math.sin(phase),1-math.cos(phase)
    travel = rot = ZERO
    grip = cuff = split = outer = inner = recoil = lift = 0.
    sword,sz,hub,hz,guard = draw(69)
    if clip == IDLE:
        sword,sz,hub,hz,guard = draw(0)
        sword = (-.28*breath,.27*wave,.13*breath)
        hub = (.14*breath,-.19*wave,0.)
        sz,hz = 1.25*wave,-.79*wave
        rot = (.32*wave,.68*math.sin(2*phase),-.24*wave)
    elif clip == CHARGE:
        sword,sz,hub,hz,guard = draw(f)
        recoil = ease(f,67,70)-ease(f,70,78)
        travel = (0,.31*recoil,0)
        rot = (-1.64*recoil,0,1.84*math.sin(phase)*ease(f,0,16)*ease(96-f,0,23))
    elif clip == MORPH:
        grip,cuff = ease(f,1,12),ease(f,5,17)
        split = ease(f,17,35)
        outer,inner = ease(f,19,35),ease(f,25,41)
        lift = .16*(ease(f,25,35)-ease(f,35,42))
        recoil = ease(f,38,41)-ease(f,41,47)
        travel = (0,-1.24*breath+.42*recoil,.19*breath)
        rot = (2.5*wave,3.8*breath,-4.3*wave)
    elif clip == SAED:
        grip = cuff = split = outer = inner = 1.
        # Wind up, cut through centre, arrest on the grounded head and recover.
        wind = ease(f,2,30)
        cut = ease(f,31,48)
        recover = ease(f,58,95)
        recoil = ease(f,46,48)-ease(f,48,56)
        follow = ease(f,49,54)-ease(f,54,65)
        angle = -36*wind+159*cut-123*recover-6*follow
        rot = (10*wind-16*cut+6*recover, -17*wind+27*cut-10*recover,angle)
        pivot = np.array([0.,-10.,0.])
        travel = pivot-bb.matrix_zyx(*rot)@pivot + [0,3*wind-6*cut+3*recover-.91*recoil,0]
        lift = .27*(ease(f,33,47)-ease(f,48,59))-.06*follow
    else:
        grip,cuff = 1-ease(f,70,81),1-ease(f,67,78)
        outer,inner = 1-ease(f,6,22),1-ease(f,1,17)
        split = 1-ease(f,7,22)
        sword,sz,hub,hz,guard = draw(max(0,69-(f-23)*69/59))
        travel = (0,1.18*breath,0)
        rot = (1.8*wave,-2.4*breath,2.3*wave)
    values = {}
    def put(name,move=None,angles=None):
        if move is not None:
            values[name,"position"] = move
        if angles is not None:
            values[name,"rotation"] = angles
    put("root",travel,rot)
    put("sword_root",sword,(0,0,sz))
    put("shield_hub",hub,(0,0,hz))
    put("shield_grip_hinge",angles=(90*grip,0,0))
    put("shield_cuff_hinge",angles=(-90*cuff,0,0))
    put("middle_tube",(0,-SLIDE*outer,0))
    put("lower_grip",(0,-SLIDE*inner,0))
    put("wolf_mane",(0,-.16*recoil,.21*recoil))
    for s,side in SIDES:
        put("guard_"+side,angles=(0,0,-94*s*guard))
        put("wing_"+side,(-s*(1.84*split+lift),0,0),(0,0,-s*(8.8*split+2*lift)))
        put("ruff_"+side,(-s*.15*recoil,-.14*recoil,.04*recoil))
    for bone,n in gates.items():
        lag = flare(n)
        if clip==CHARGE:
            amount = ease(f,69+lag,76+lag)
        elif clip==RETURN:
            amount = 1-ease(f,8-lag/2,15-lag/2)
        else:
            amount = float(clip!=IDLE)
        # Cam the long blade insert into the web as it turns. Only the
        # dormant and charged faces meet the lip, never the diagonal.
        cam = (0,0,-.30*math.sin(math.pi*amount)) if n=="leaf_blade_fuller" else None
        put(bone,cam,(0,180*amount,0))
    return values


def animate(model):
    gates = bind_lights(model)
    clips = []
    for clip,end in LENGTHS.items():
        samples = [tracks(clip,f,gates) for f in range(end+1)]
        bones = {}
        for bone,channel in samples[0]:
            seq = [tuple(round(float(x),10) or 0 for x in sample[bone,channel]) for sample in samples]
            tr = bones.setdefault(uid(bone),dict(name=bone,type="bone",keyframes=[],
                                                  quaternion_interpolation=False))
            # Keep a key at both ends of a hold. Moving sections are sampled at 24 fps.
            for f,value in enumerate(seq):
                if 0<f<end and seq[f-1]==value==seq[f+1]:
                    continue
                point = dict(zip("xyz",map(str,value)))
                tr["keyframes"].append(dict(uuid=uid(f"{clip}/{bone}/{channel}/{f}"),time=f/24,
                                            channel=channel,interpolation="linear",data_points=[point]))
        clips.append(dict(uuid=uid(clip),name=clip,snapping=24,length=end/24,
                          loop="loop" if clip in (IDLE,SAED) else "hold",animators=bones))
    model["animations"] = clips


def readback(scene, clay):
    def walk(nodes):
        for node in nodes:
            if isinstance(node,str):
                yield scene.elements[node]["name"]
            else:
                yield from walk(node["children"])
    names = list(walk(scene.bb["outliner"]))
    items = {e["name"]:e for e in scene.elements.values()}
    count = len(items)
    for k,original in clay.elements.items():
        for field in ("name","from","to","rotation","origin"):
            assert original[field]==scene.elements[k][field]
    rest = scene.collect_quads()[1]
    edit_delta = np.linalg.norm(rest-clay.collect_quads()[1],axis=1).max()
    assert edit_delta<1e-10
    live = {n:face for n,e in items.items() for face,data in e["faces"].items() if data["texture"]==1}
    expected = {e["name"]:active_side(e["name"]) for e in clay.elements.values()
                if e["faces"]["south"]["uv"][:2]==[17,9]}
    assert live==expected and len(live)==12
    starts, ends, samples = {}, {}, 0
    hidden = dict.fromkeys(live, math.inf)
    grips = ("harness_grip_wrap","harness_cuff_arch")
    idle_gap, seat, axis = {}, {}, 0.
    turning = math.inf
    for clip,end in LENGTHS.items():
        for f in range(end+1):
            _,points = scene.collect_quads(clip,f/24)
            samples += 1
            if f==0:
                starts[clip] = points
            if f==end:
                ends[clip] = points
            cubes = dict(zip(names,points.reshape(count,8,3)))
            if clip==IDLE:
                # A convex backing completely encloses a face if it contains
                # all four corners. This holds for every phase of the strip.
                for n,side in live.items():
                    corners = cubes[n][list(bb.FACES[side])]
                    bed = cubes[backing(n)]
                    axes = bed[[1,2,4]]-bed[0]
                    lengths = np.linalg.norm(axes,axis=1)
                    local = (corners-bed.mean(0)) @ (axes/lengths[:,None]).T
                    hidden[n] = min(hidden[n],float(np.min(lengths/2-abs(local))))
            if clip in (CHARGE,MORPH,SAED,RETURN):
                # Measure the transverse offset once the tip enters the slot.
                if (clip==CHARGE and f>=49) or (clip==RETURN and f<=40) or clip in (MORPH,SAED):
                    bed = cubes["rear_channel_bed"]
                    normal = bed[4]-bed[0]
                    gap = (bed[0]-cubes["leaf_blade_fuller"]) @ normal / np.linalg.norm(normal)
                    turning = min(turning,float(gap.min()))
                    a = cubes["left_saddle_0"]
                    tangent = a[1]-a[0]
                    rail = (a.mean(0)+cubes["right_saddle_0"].mean(0))/2
                    axis = max(axis,abs(np.dot(cubes["leaf_blade_web"].mean(0)-rail,tangent)) /
                               np.linalg.norm(tangent))
            if (clip==IDLE or clip==MORPH) and f==end:
                gaps = {k:round(float(cubes["harness_backplate"][:,2].min()-cubes[k][:,2].max()),7)
                        for k in grips}
                if clip==IDLE:
                    idle_gap = gaps
                else:
                    seat = gaps
                    locked = cubes
    assert min(hidden.values())>0 and axis<1e-8
    pairs = [(IDLE,IDLE),(IDLE,CHARGE),(CHARGE,MORPH),(MORPH,SAED),
             (SAED,SAED),(SAED,RETURN),(MORPH,RETURN),(RETURN,IDLE)]
    joins = {a+" -> "+b:float(np.linalg.norm(ends[a]-starts[b],axis=1).max()) for a,b in pairs}
    assert not any(joins.values())
    assert list(idle_gap.values())==[2.,3.56] and not any(seat.values())

    def group(prefix):
        return np.vstack([v for n,v in locked.items() if n.startswith(prefix)])
    blade = group(("edges_", "leaf_blade_"))
    wall = abs(locked["left_saddle_0"][:,0].max())
    web = locked["leaf_blade_web"]
    key = locked["fork_key"]
    throat = dict(side=wall-abs(blade[:,0]).max(),
                  roof=locked["rear_channel_bed"][:,2].min()-blade[:,2].max(),
                  bridge=blade[:,2].min()-locked["retainer_0"][:,2].max(),
                  harness=-wall-group("harness_")[:,0].max(),
                  tongue=min(v[:,0].min() for n,v in locked.items()
                             if n.startswith("edges_right") and v[:,1].max()>=key[:,1].min())-key[:,0].max(),
                  stop_gap=key[:,1].min()-web[:,1].max())
    throat["fuller_turn"] = turning
    assert min(throat.values())>-1e-8
    motion = dict(fps=24,frames=LENGTHS,frame_samples=samples,join_errors_bb=joins,
                  maximum_join_error_bb=max(joins.values()),idle_emitting_faces=0,
                  idle_burial_bb={k:round(v,6) for k,v in hidden.items()},
                  deployed_gaps_bb=idle_gap,folded_seating_error_bb=seat,
                  slot_clearance_bb={k:round(float(v),7) for k,v in throat.items()},
                  maximum_axial_offset_bb=round(float(axis),9),
                  axe_length_bb=round(float(np.ptp(ends[MORPH][:,1])),6),
                  axe_span_bb=round(float(np.ptp(group("wing_")[:,0])),6),
                  sleeve_travel_bb=2*SLIDE,phials=5)
    print("Readback", samples, "samples, max join",max(joins.values()),"BB,",
          motion["axe_length_bb"],"BB axe",flush=True)
    return dict(cubes=count,meshes=0,groups=len(scene.groups),motion=motion,
                minimum_dimension_bb=round(min(float(min(np.subtract(e["to"],e["from"])))
                                               for e in items.values()),7),
                w1_unchanged_elements=count,w1_max_rest_delta_bb=float(edit_delta))
