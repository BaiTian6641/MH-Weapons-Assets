# Grand Armory IV · Stage 1

**Sightline blind audit pending — Gemini Neon (High).** No Blender build, local Blender render, or cluster job has been started.

[Floor plan and five cutaways](../Preview/layout_plan_and_wings.png) · [Six player views](../Preview/eye_sightlines.png) · [East aisle study](../Preview/east_vault_details.png) · [Blockbench scene](../Model/Grand_Armory_V4.bbmodel) · [Metrics](../Preview/stage1_metrics.json)

## Walk the cathedral

Open the Free model with +Y up and +Z south. The floor is at Y = 0. One block spans 16 BB. Start at (0, 26, 363) looking north. From the crossing, turn west for the sanctuary or east for the vault. Each side hall has a north door into one of the two transept galleries. The four zones use five outliner groups so the two galleries can be inspected separately.

| Zone | Masters | Landmarks |
| --- | --- | --- |
| Champion Nave | 01–06, 06B, 37 | Red runner, six oak and basalt racks, shared raised dais, five working flame cores and the shattered mirror |
| Alabaster & Frost | 08–12, 28, 33 | Silver lancets, Zoh Shia colonnade, Malzeno guard and the butterfly at the west apse |
| Gogmazios Vault | 13–26 | Seven facing pairs, fourteen matching braziers and a five-element high altar |
| Transepts | 27, 29–32 in the northwest and 07, 34–36 in the northeast | Crimson Evil Eye shrine and the paired Arkveld entrance to the verdigris gallery |

The overhead trace marks a tested 48 BB wide corridor. Its full width has a continuous floor and at least 64 BB of headroom, including corner footprints. The eastern transept approach follows X = 324, four BB east of the centre of the portal to clear the brazier. The five doorway sections separately clear 64 × 64 BB through the wall. The avatar test envelope is 16 × 32 × 16 BB with eyes at 26 BB. The roof leaves a 76 BB longitudinal opening between the stepped cornices, crossed by arches and, in the vault, iron bars.

## Pose and material transfer

[Placements](placements.csv) identify every asset, group, origin, Y rotation and scale. [Scene manifest](scene_manifest.json) gives source files, clips, frames, transformations and texture bindings. Paths beginning with `weapons/` are relative to the repository. Other paths are relative to this showcase. Each asset is oriented in its local rack space. Apply the placement once to that asset. The complete scene already contains world-space elements.

To replay the source, evaluate the hierarchy at `frame / 24` seconds, rotate around X, Y and Z in order using `mount_zyx_deg`, subtract `subtract_bb`, then yaw around Y and translate. All placements use scale 1. Each master's element order matches the source. Preserve the 86 hidden, export-disabled zero-scale helpers and skip them when drawing. No shear correction is required at the selected samples. [Independent corner readback](../Preview/pose_readback.json) covers the visible masters and the extra cores.

- 01 uses sustained afterburner F28. Each extra hearth core is the complete 158-cube `thruster_main` subtree of its named variant, turned upright. The manifest records the source indices. These are separate from the 38 masters. The forged arc runs through impact violet, fire blast, dragon abyss, thunder arc and ice cryo.
- 37 uses `idle_shattered` F18 with the original four cluster transforms. The rear supports leave the point suspended above the obsidian deck.
- The selected frames prioritize exact cube geometry. The maximum thrust transient of 01, glowing eye scale on 12 and stretched bonds on 16 can shear rotated details. 12 is fully separated at the end of the draw. 16 uses the straightened F91 recovery of the monolith slam with the charged ice-cyan finish. These are deliberate display choices.
- 08 and 13 retain the source straight horn shafts. 25 and 33 use flight F26 and F24 respectively. The measured pole lengths are 60 and 63 BB along the baked spar axes, excluding cuffs and Kinsects.
- The northwest displays use the 144° fan at F36, eight open radiator plates at F74, Fatalis at F72 with eye page 7, the drawn war-scythe and the fully extended 36-spike hammer. In the northeast, 36 and 35 hold their expanded F24 poses, opposite the charged 07 and the flail at F20.

Use nearest sampling. Read colour and emission RGB as sRGB and data maps as linear. Normals use +Y. MER packs metallic, peak emission and roughness. Architecture uses albedo slot 0, an eight-row light strip at 10 fps in slot 1, and normal, height and MER in slots 2–4. The six uncombined maps, packed MER and strip are in [Textures](../Textures/). Two-pixel bleed belongs to the corresponding face. Instances share their module's UVs.

For each weapon, follow `face_bindings` and `source_slot_to_scene` using the source texture's own UV size. The scene embeds face colours and strips. Full weapon PBR maps remain in the repository and the corresponding source projects. Stand-alone weapon and core assets reserve unused lower slot numbers with transparent pixels so their faces match the scene. For 09, 30 and 31, `fixed_row` selects the source animation page. For 16–19, `replace_with` selects the charged albedo over the dormant edit material. Use the selected 17 project's embedded emission strip and the common physical maps. Respect secondary materials such as 33's ice glaze and 35's rectangular rail strip.

## Audit notes

The placement checker compared all 28,910 elements across 2,680 placements with zero differences. The assembly contains 15,938 master cubes, 790 core cubes and 12,182 architectural cubes. The architecture is 85.955% orthogonal, including oriented stands. The 15-axis collision sweep includes hidden geometry and compares separate placements at a tolerance of 0.000001 BB. Sculpted joins inside a single module are outside that test. [Texture audit](../Preview/arch_audit.json) covers unique architectural faces and their reloaded six-channel atlas. The metrics also check the animated emission mask against the lit UVs.

The six perspective views use the full visible scene. Cutaways remove roof structure, portals and near masonry. The CPU previews use directional shading, a sky gradient, depth-based contact shadows, local glow and exposure lifts for weapons. They approximate lighting and use a common strip preview time of 0.2 seconds. Live editor playback, glass transmission and dusk bounce lighting remain untested.

The long vault view compresses seven pairs of displays into one perspective. Only 30.942% of 16's projected silhouette is visible there. The additional aisle study shows 99.611% of 16 and at least 98.493% of every vault weapon. Percentages compare visible pixels against each isolated weapon at the same camera. The metrics retain both the overview and close readings.

## Rebuild

Run these commands inside `showcases/Grand_Armory_V4` using NumPy, Pillow and the macOS Georgia and Arial fonts. The build reads the supplied manifest and repository sources. Intermediate views go to `Work/`.

```sh
export PYTHONDONTWRITEBYTECODE=1
/usr/bin/python3 Source/build.py
/usr/bin/python3 Source/roundtrip.py
/usr/bin/python3 Source/verify.py
/usr/bin/python3 Source/views.py
/usr/bin/python3 Source/vault.py
/usr/bin/python3 Source/boards.py
```

The checker joins its scene argument to the showcase root. The local relative symlink `showcases/Grand_Armory_V4/Model` inside V4 points back to V4's own `Model` directory so the requested repository-root command resolves to the same file. Verification creates that alias if absent. A checkout without symlink support can use `--scene Model/Grand_Armory_V4.bbmodel` with the same first two arguments.

```sh
python3 tools/check_placements.py showcases/Grand_Armory_V4 showcases/Grand_Armory_V4/Guide/placements.csv --scene showcases/Grand_Armory_V4/Model/Grand_Armory_V4.bbmodel
```
