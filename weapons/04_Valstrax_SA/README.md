# 04 · Crimson Blade / 天彗龙斩斧

**Valstrax Switch Axe · Wave 3 · W2**

[Blockbench project](Model/Valstrax_SA.bbmodel) · [Identical V2 filename](Model/Valstrax_SA_V2.bbmodel) · [Showcase](Preview/showcase_sheet.png) · [Morph study](Preview/morph_strip.png) · [PBR channels](Preview/pbr_channels_sheet.png) · [Audit](Preview/deai_metrics.json)

[![The cold axe above the charged sword at the peak of discharge](Preview/pbr_hero.png)](Preview/pbr_hero.png)

The two release files contain the same Blockbench 5.0 Free project. All 430 cubes retain their [W1](Model/Valstrax_SA_W1.bbmodel) IDs, dimensions, angles and origins. The [clay sheet](Preview/w1_clay_sheet.png) records the silhouette that Gemini Neon High approved at 9.5/10.

## Playback

Open either release file. In **Animate**, select `axe_idle_cold` for the unlit weapon. Enable animated textures at 10 fps for the travelling pulse. Edit mode shows the raw cube positions and can expose the light inserts. The five clips control their visibility without a plug-in.

| Clip | Frames at 24 fps | Action |
| --- | --- | --- |
| `axe_idle_cold` | 0–96, loop | Deployed wings, extended grip and a half-covered phial. The eight light inserts are fully seated behind opaque surfaces. |
| `morph_axe_to_sword` | 0–48, hold | The shutter slides open. The upper cowl folds and the lower wing retracts 10.2 BB. Its hook draws in another 3.97 BB and turns 14.2°. The grip retracts 4.02 BB and the sword carriage advances 8.32 BB. |
| `sword_idle_charged` | 0–96, loop | The center of the diamond and the inner section of the fuller simmer. The two exhausts remain dark. |
| `zero_sum_dragon_discharge` | 0–96, hold | The thrust opens both exhausts, reveals the full diamond and extends the fissure toward the point. Three recoil pulses settle back into sword idle. |
| `morph_sword_to_axe` | 0–48, hold | The mechanism retraces its travel and the phial closes. The last pose matches the first cold frame. |

The [hero](Preview/pbr_hero.png) pairs axe frame 0 with discharge frame 48. The [showcase](Preview/showcase_sheet.png) looks directly into both sets of exhaust baffles in panel 06. The [morph study](Preview/morph_strip.png) keeps one fixed broadside camera through the stroke. Texture playback has an independent clock in the editor. The previews start the strip at phase zero for each clip, so frame 48 uses phase 04.

## Surface and light

The [wing detail](_inputs/refs/05_wing_scale_detail.png) guided the long brushed highlights and soft blue-gray shadows. The lower hook uses a matte carbon finish centered on `#161922`. The [sword reference](_inputs/refs/09_mhrise_sword_mode_closeup.png) guided the balance of the red cutting edge, dark arm and pale dorsal fins.

| Files | Use |
| --- | --- |
| [Albedo](Textures/albedo.png) | sRGB pigment on a 1024 × 1024 atlas, 4 px/BB on the body and 10 px/BB on the ten luminous faces |
| [Normal](Textures/normal.png) and [height](Textures/height.png) | Tangent +Y normals derived within each face. The channel sheet amplifies height 16× around 128 for display. |
| [Metallic](Textures/metallic.png) and [roughness](Textures/roughness.png) | Linear scalar maps for the metal, lacquer, carbon and wrap |
| [MER](Textures/mer.png) | R stores metallic, G stores maximum RGB emission intensity, B stores roughness. |
| [Emission](Textures/emissive.png) | Full-atlas RGB emission at phase 04, limited to the phial, twin plenums behind the baffles and blade fissure |
| [Animated emission](Textures/emissive_anim.png) | Eight unique 192 × 192 frames in a 192 × 1536 strip. The ramp runs from `#8B0018` through `#FF1E38` to `#FF8A9A`. |

The body and the animated inserts each have a native color, normal, height and MER material group. The animated group uses the same pixel addresses as the top-left 192² region of the main atlas. Alpha 32 on the strip is the Blockbench emissive convention. Use its RGB as emitted color in an external renderer. The embedded animated MER follows the intensity of each frame.

Five child groups drive the eight existing inserts. Only the light inserts change depth or retract into their housings. The telescoping shaft, blade and wings move by rigid translation and rotation. The older `vsa_*` maps and `before_vs_after.png` belong to the previous build.

## Verification

| Saved-project check | Result |
| --- | --- |
| Geometry | 430 cubes, 0 meshes, 28 groups, smallest dimension 0.304 BB |
| Clearance | 1,157 sampled poses, 0 moving assembly penetrations, 0.129575 BB minimum blade-to-cowl gap, 0 BB lift at 11 guide contacts |
| Motion | 13 loop and transition joins over 3,440 corners each, maximum displacement 0.0 BB |
| UV and pixels | 2,580 unique face islands, 2 px extrusion, 0 overlaps including padding, 0 checkerboards, 0 unpadded orphans |
| Quiet area | 84.568% overall on non-emitting materials, 91.987% on pearl titanium, 50% minimum per audited face |
| Emission | 0 unauthorized texels and 0 visible cold pixels across ten views, including the return pose |

The [solid check](Source/valstrax_clearance.py) tests intersections between moving assemblies in grip space. It preserves intentional overlaps within each assembly, including seated inserts. The morph clips use eight samples per frame interval. The cold check also subtracts the opaque housings from the eight inserts and finds zero exposed volume. These measurements and the four studio previews were checked offline. Live Blockbench playback and independent W2 sign-off remain pending.

## Rebuild

Use Python with NumPy, Pillow and the supplied `_inputs` folder. The full solid check uses `manifold3d` 3.5.4. Run from this directory.

```sh
python3 Source/build_valstrax_sa_v3.py --stage w2 --clearance
```

Omit `--clearance` for a faster rebuild that skips the solid check and its report section. Add `--pass model` to rebuild just the projects, textures and report. Use `--pass studio` to render the four PNGs from the saved release. W2 reads the approved clay file without modifying it. The separate `--stage w1` option regenerates the clay project and its sheet. The legacy V2 script targets some of the same release paths.

[Entry point](Source/build_valstrax_sa_v3.py) · [Motion](Source/valstrax_motion.py) · [Painting and texture audit](Source/valstrax_paint.py) · [Packaging and readback](Source/valstrax_finish.py) · [Studio](Source/valstrax_studio.py)
