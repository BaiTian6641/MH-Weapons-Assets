# 03 · Wyvern Blade “Fall” · 雄火龙太刀

[Blockbench project](Model/Rathalos_LS.bbmodel) · [V2 filename](Model/Rathalos_LS_V2.bbmodel) · [Studio views](Preview/showcase_sheet.png) · [Draw and return](Preview/morph_strip.png) · [Material channels](Preview/pbr_channels_sheet.png) · [Audit](Preview/deai_metrics.json)

![Wyvern Blade “Fall” and its armored saya in the Spirit Red pose](Preview/pbr_hero.png)

The two final files contain the same Blockbench 5.0 Free project. The [W1 model](Model/Rathalos_LS_W1.bbmodel) and [clay sheet](Preview/w1_clay_sheet.png) retain the silhouette approved at 9.6/10. The final project keeps those 420 cubes and adds ten recessed inlays along the steel bevel. The four wing claws fan out on the cutting side. The small red barb follows the concave spine.

## Playback

Edit opens with the two pieces separated. In Animate, start with `idle_sheathed` and play one clip at a time. Enable animated textures to see the 10 fps shimmer. The studio portrait uses frame 29 of `spirit_red_ignition`.

| Clip | Frames at 24 fps | Action |
| --- | --- | --- |
| `idle_sheathed` | 0–96, loop | The hilt and saya breathe together. |
| `iai_draw_slash` | 0–64, hold | The blade turns about the shared center from frame 6 to 26. Frame 16 shows half travel. The wrist turns after the point clears the mouth. |
| `combat_idle` | 0–96, loop | The cold sword rests parallel to the empty saya. |
| `spirit_red_ignition` | 0–96, hold | The temper line heats from the guard toward the tip, the blade rises and cuts downward, then cools back to the combat pose. |
| `sheathe_return` | 0–72, hold | The wrist aligns the point before the blade turns into the throat. The end pose matches the seated loop. |

After ignition, return to combat idle or go directly to the return clip. The sword and saya share a 116 BB radius. Their relative motion through the throat comes from `draw_arc_pivot` alone. The blade travels 41.5 BB along the arc before the free stroke. Once clear, the hand and scabbard move into separate depth planes.

## Materials

[The isolated blade](_inputs/refs/04_official_isolated_blade.png) guided the split navy wrap, ivory rayskin and guard fittings. [The isolated scabbard](_inputs/refs/05_official_isolated_scabbard.png) guided the angled brass mouth, weathered cap and branching cracks. The scale painter samples the same drawing along the curved shell across adjacent cubes. The blade uses a separate shallow temper line.

The project embeds all eight PNGs below. Surface maps use a 1024 × 1024 atlas with two pixels of edge extrusion. The base density is 4 px/BB, with 8 px/BB on detailed surfaces and 10 px/BB on the narrow emission faces.

| Texture | Use |
| --- | --- |
| [Albedo](Textures/albedo.png) | sRGB pigment, including crimson shell, obsidian claws and rubbed brass |
| [Normal](Textures/normal.png) and [height](Textures/height.png) | Tangent-space +Y normals derived from each face’s relief |
| [MER](Textures/mer.png) | Red stores metallic, green stores emission strength and blue stores roughness |
| [Metallic](Textures/metallic.png) and [roughness](Textures/roughness.png) | Brass metallic ranges from 199 to 219 out of 255. The navy cord has roughness 222–228 out of 255. |
| [Emission](Textures/emissive.png) | Reference heat at the fifth frame, confined to the inset UVs |
| [Shimmer strip](Textures/emissive_anim.png) | Eight unique 160 × 160 frames in a 160 × 1280 strip at 10 fps. The two broad faces of each inlay use this texture. |

The inlays stay buried in Edit. In the four cold clips their depth collapses inside the steel. Only the ignition clip exposes the moving line. The legacy `flame_*.png` files and `before_vs_after.png` belong to the previous build and have no role in this project.

## Rebuild and checks

Run from this folder with NumPy and Pillow available.

```sh
/usr/bin/python3 -B Source/build_rathalos_ls_v3.py --stage w2
```

W2 reads the approved clay model and writes both final files, the maps and the previews. The separate `--stage w1` option regenerates the clay model and sheet. The old V2 generator writes to some of the same paths.

[Motion](Source/rathalos_motion.py) · [Painting](Source/rathalos_paint.py) · [Studio](Source/rathalos_studio.py) · [Export and verification](Source/rathalos_finish.py)

| Saved-project check | Result |
| --- | --- |
| Geometry | 430 cubes, 0 meshes, 34 groups, 0.301 BB minimum dimension |
| Hollow draw | At least 0.221783 BB clearance, closest at the dorsal barb’s side plate |
| Animation | 1,701 quarter-frame samples, 0.0 BB maximum difference across nine loop and transition checks |
| Face and atlas audit | 2,580 faces, 0 UV overlaps, 0 checkerboards, 0 orphan pixels, 0 unauthorized emission leaks |
| Quiet area | At least 50% on each audited non-emissive face |
| Cold poses | No visible emission in sampled front or rear views. Both sides show the pulse at ignition frame 29. |

The clearance calculation bounds the continuous circular sweep using angular, radial and transverse extents of the saved solids. The motion check separately samples the handoff to the free stroke. The texture audit reads the saved PNGs back and checks the unpadded faces as well as the atlas. All eight embedded PNGs match the files on disk.

The four previews were inspected using the project’s offline Blockbench scene reader and GGX renderer. Live editor playback and the independent W2 art review remain unverified.
