"""Optional dense readback with the Manifold solid modeller.

The 8 little inlays sit inside their carrier solids by design. Each remains
part of that carrier when testing clearances against the other assemblies.
"""
import numpy as np

from valstrax_motion import ROOT, AXE, OPEN, SWORD, FIRE, CLOSE, LENGTH, FPS, GATES


def inspect(scene):
    from manifold3d import Manifold

    def cube(p):
        return Manifold.cube().transform(np.column_stack(((p[[1,2,4]]-p[0]).T,p[0])))

    # Ignore only the rigid motion shared by every part. The clip objects of
    # this independent reader are never saved back to the project.
    for clip in scene.clips.values():
        clip.pop(ROOT)
    modules = set(scene.clips[OPEN])-set(GATES)
    parts = []

    def visit(entries, parent):
        for entry in entries:
            if isinstance(entry, str):
                parts.append((scene.elements[entry]["name"],parent))
            else:
                name = scene.groups[entry["uuid"]]["name"]
                visit(entry["children"], name if name in modules else parent)
    visit(scene.bb["outliner"], ROOT)
    names, owners = zip(*parts)
    owners = np.array(owners)
    i,j = np.triu_indices(len(parts),1)
    cross = owners[i]!=owners[j]
    i,j = i[cross],j[cross]
    cowl = (owners[i]=="spine_slide") & (owners[j]=="sword_blade_carriage")
    cowl |= (owners[j]=="spine_slide") & (owners[i]=="sword_blade_carriage")
    ia,ib = i[cowl],j[cowl]
    seats = [("sword_blade_carriage_shoe","obsidian_chassis_runner_port"),
             ("telescoping_pole_drawbar","grip_sleeve_hide_port"),
             ("folding_cutting_edge_tongue","delta_spar_hook_guide_port")]
    for side in ("port","starboard"):
        seats.extend([("spine_slide_pivot_shoe_"+side,"obsidian_chassis_back_"+side),
                      ("axe_wing_shroud_pivot_shoe_"+side,"obsidian_chassis_truss_"+side),
                      ("phial_shutters_visor_"+side,"obsidian_chassis_shutter_bed_"+side),
                      (f"louvers_thruster_{side}_baffle_1",f"thruster_{side}_inner")])
    seats = [(names.index(a),names.index(b)) for a,b in seats]
    closest, lift = 2., 0.
    hits = set()
    steps = {AXE:1,OPEN:8,SWORD:1,FIRE:2,CLOSE:8}
    samples = {}
    for clip,sub in steps.items():
        count = LENGTH[clip]*sub+1
        samples[clip] = count
        for k in range(count):
            pts = scene.collect_quads(clip,k/(FPS*sub))[1].reshape(-1,8,3)
            lo,hi = pts.min(1),pts.max(1)
            bodies = {}

            def solid(ix):
                if ix not in bodies:
                    bodies[ix] = cube(pts[ix])
                return bodies[ix]

            if clip==AXE and k==0:
                # Subtract opaque neighbours from every light insert. This
                # tests the whole volume including faces hidden from the camera.
                hot = {names.index(n) for group in GATES.values() for n in group}
                exposed = 0.
                for a in hot:
                    body = solid(a)
                    region = (lo<hi[a]).all(1)&(hi>lo[a]).all(1)
                    for b in set(np.flatnonzero(region))-hot:
                        body = body-solid(b)
                    exposed += abs(body.volume())
                assert exposed < 1e-8, exposed
            # AABB pruning, then actual intersection volume of closed solids.
            overlap = (lo[i] < hi[j]-1e-7).all(1)&(lo[j] < hi[i]-1e-7).all(1)
            for a,b in zip(i[overlap],j[overlap]):
                if (solid(a)^solid(b)).volume()>1e-6:
                    hits.add((names[a],names[b]))
            near = (lo[ia]<hi[ib]+closest).all(1)&(lo[ib]<hi[ia]+closest).all(1)
            for a,b in zip(ia[near],ib[near]):
                gap = solid(a).min_gap(solid(b), closest)
                if gap < closest-1e-9:
                    closest = gap
                    pair = [names[a],names[b]]
            for a,b in seats:
                lift = max(lift,solid(a).min_gap(solid(b),.5))
    print("Moving intersections",hits,"seat gap",lift,"blade/cowl",closest,pair,flush=True)
    assert not hits and lift < 1e-6 and closest>=.1295
    return dict(samples=samples, total_samples=sum(samples.values()), substeps=steps,
                moving_pairs=len(i), penetrations=len(hits), volume_tolerance_bb3=1e-6,
                min_blade_to_cowl_bb=round(closest,9), closest_pair=pair,
                seat_count=len(seats), max_seat_lift_bb=round(lift,8),
                exposed_cold_insert_volume_bb3=round(exposed,9),
                method="Manifold intersection volumes and surface gaps in grip space. Seated light inserts travel with their carrier assemblies.")
