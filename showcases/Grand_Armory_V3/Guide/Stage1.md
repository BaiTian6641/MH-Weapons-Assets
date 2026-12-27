# Grand Armory III · Stage 1

[Bay plan and cutaways](../Preview/layout_plan_and_wings.png) · [Player views](../Preview/eye_sightlines.png) · [Scene](../Model/Grand_Armory_V3.bbmodel) · [Placement table](placements.csv) · [Material and pose manifest](scene_manifest.json) · [Metrics](../Preview/stage1_metrics.json)

The gate is pending Gemini Neon (High) review. The Python previews use a directional lighting approximation, depth shading, and local glow. Weapon brightness is lifted for legibility, particularly in the vault. All four perspective views use the complete visible scene. Sectional views omit near walls and roof members. Lighting, performance and material playback in a live Blockbench session or in Blender remain untested.

## Reading the model

The floor is Y = 0. South is +Z. One block is 16 BB. Open the model in Free format. The three top-level groups contain placed instances in world space. Stand-alone assets use the same face slot numbers. Reserved slots in the smaller weapon files hold transparent 1 px placeholders to keep the used texture indices identical. The master contains only actual textures. Architectural slot 0 is the albedo and slots 2–4 are normal, height and MER. Slot 1 is the independent animated color for lit faces.

Match each weapon to the manifest by group name. In the source and baked asset, element order is identical. The source texture indices translate via `source_slot_to_scene`. A source element UUID identifies each affine override. All placements have scale 1. Each weapon was posed at the recorded frame, rigidly oriented for its rack and recentered. Keep the 74 zero-scale helpers hidden and excluded from export. The full SAT sweep includes their stored boxes.

### Pose fidelity

The source rigs of 12 and 16 apply nonuniform scale above rotated details. A Blockbench cube with a rigid rotation and three dimensions cannot encode shear. The asset keeps the exact posed center and fits orthogonal axes. The largest measured corner deviations are 0.11169 BB on four eye details of 12 and 0.00947 BB on 196 bond details of 16. [Independent corner playback](../Preview/pose_readback.json) compares all visible world corners to the original animations.

For exact future assembly, let C be the center of the already placed cube and R the Y-yaw matrix of its placement. For the affected source UUIDs, use the three columns of `edge_vectors_columns_bb` as M. For each corner sign vector s in {−1,+1}³ the world position is C + R M s / 2. Keep the original UV corner order. The other cubes use their serialized dimensions and rotations. Applying these corrections in the Python readback yielded a maximum error below 2 × 10⁻⁹ BB over 66,304 visible corners.

### Material binding

Use nearest sampling. Color and emission RGB use sRGB. Read height, normal (+Y), roughness, metallic and MER as linear data. MER stores metallic, peak emission and roughness in RGB order. For lit strips use RGB for emission. Low alpha marks fullbright texels. Every primary map path is listed in `maps`. Use the native albedo for the charged fire_blast poses of 16–19. The aperture and jet of 01 use impact_violet.

The architecture uses eight 1024 px frames at 10 fps. Weapon strips retain native dimensions. For 09 the source has a 12-row spirit set driven by a custom 24 fps order. The displayed snapshot uses row 8 at frame 65 and the original cool albedo is also embedded. For the secondary animated faces on 15, retain its separate 16-row cusp color strip. Its external emission atlas has eight rows. Use the source embedded maps of the matching dimensions for secondary faces, including animated normal, height and MER where provided. Avoid applying a secondary UV to a differently sized primary map.

## Validation

The route runs north from the gate, visits the hearth approach and returns to the crossing. Both wings have outbound and return lanes. Continuous box sweeps cover the straight segments and the full corner footprints, with 2 BB reserved for thresholds. The report gives conservative tested clearances. The portal cross-sections are separately tested through the wall thickness. The collision audit compares distinct placements with tolerance 10⁻⁶ BB. Internal sculpted intersections within one module are intentionally outside this test.

Silhouette percentages in the metrics compare each display's visible pixels against its isolated projection with the same camera. A contact post or adjacent architecture may hide a few pixels. These are sampled views. The route test proves physical access and does not guarantee every possible viewing direction.

| Date and subject | Observation | Change | Recheck | Scope |
| --- | --- | --- | --- | --- |
| 2026-12-26 · Bow and katana supports | The first isolated-view comparison found about 91% of the bow and 89% of the katana visible. | The bow now has a rear saddle. Katana supports flank the scabbard. | 100% bow and 99.445% katana in the final assigned views. | These values apply at the recorded cameras. Recheck after a placement or camera change. |

## Rebuild from Grand_Armory_V3

The scripts use Python with NumPy and Pillow. The boards use the macOS supplemental fonts. The build reads the two source trees without modifying them. The placement checker uses the standard library.

```sh
export PYTHONDONTWRITEBYTECODE=1
export TMPDIR="$PWD/Work"
/usr/bin/python3 Source/build.py
/usr/bin/python3 Source/verify.py
/usr/bin/python3 Source/roundtrip.py
/usr/bin/python3 Source/views.py
/usr/bin/python3 Source/boards.py
python3 _inputs/check_placements.py . Guide/placements.csv --scene Model/Grand_Armory_V3.bbmodel
```
