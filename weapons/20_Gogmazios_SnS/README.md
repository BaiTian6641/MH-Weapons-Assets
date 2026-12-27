# 20 · Kyrie Verd / 巨戟龙片手剑

Gogma Artian Sword & Shield · Monster Hunter Wilds TU4 · V3

[Open Fire Blast](Model/Gogmazios_SnS.bbmodel) · [Showcase and rear grip](Preview/showcase_sheet.png) · [Combat sequence](Preview/morph_strip.png) · [Six channels](Preview/pbr_channels_sheet.png) · [Five elements](Preview/element_variants_sheet.png) · [Audit](Preview/deai_metrics.json)

![Kyrie Verd in combat stance](Preview/pbr_hero.png)

## Blockbench playback

Open any standalone project in Blockbench Free. Choose **Animate** for the five hand-pivoted clips. Enable animated textures to cycle the shield and blade together. The eight frames run at 10 fps on a shared 0.8-second cycle, independently of the 24 fps motion. The material channels and the texture strip are embedded.

| Clip | Frame range | Motion |
|---|---|---|
| `sheathed_carry` | 0–96 | The sword and buckler move together in a four-second loop. |
| `unsheathe_draw` | 0–40 | The sword clears the cuff, turns edge-on and settles into guard. |
| `combat_idle` | 0–96 | The two hands rise and fall slightly out of phase. |
| `guard_shield_bash` | 0–36 | Brace at F11, strike at F16 and recover. |
| `scimitar_cleave` | 0–44 | Raise the hooked blade at F17, follow through to F29 and recover. |

Start with carry and draw. Draw finishes at the shared combat pose. The idle loop and both strikes start and finish there. The saved tracks have 0.0 BB maximum corner displacement across 14 tested transitions and loops.

## Element finishes

All five versions use identical geometry, UVs, motion, normals, height, roughness and metal response. Only the recessed dome and the four scalloped blade openings change colour. The last column counts changed pixels outside the lit mask across all maps, including the eight frames. The main project and root [textures](Textures/) match Fire Blast.

| Element | Standalone file | Maps | Changed chassis pixels |
|---|---|---|---:|
| Fire Blast | [Blockbench project](Variants/Gogmazios_SnS_fire_blast.bbmodel) | [PNG set](Textures/Variants/fire_blast/) | 0 |
| Dragon Violet | [Blockbench project](Variants/Gogmazios_SnS_dragon_violet.bbmodel) | [PNG set](Textures/Variants/dragon_violet/) | 0 |
| Thunder Gold | [Blockbench project](Variants/Gogmazios_SnS_thunder_gold.bbmodel) | [PNG set](Textures/Variants/thunder_gold/) | 0 |
| Ice Cyan | [Blockbench project](Variants/Gogmazios_SnS_ice_cyan.bbmodel) | [PNG set](Textures/Variants/ice_cyan/) | 0 |
| Poison Green | [Blockbench project](Variants/Gogmazios_SnS_poison_green.bbmodel) | [PNG set](Textures/Variants/poison_green/) | 0 |

The [W1 silhouette](Preview/w1_silhouette_sheet.png) received a 9.6/10 pass. V3 keeps the outer profile and the rear fittings. A smaller dark boss and shorter inner vane tips reveal the hottest part of the shield. The transverse grip leaves 2.19 BB of knuckle clearance. The buckled cuff has 3.77 BB of open depth at its centre. The carry position and rear hardware interpret details hidden in the supplied views.

## Textures and verification

The 576 × 576 atlas has 2,274 separate faces at 4 px/BB with 2 px of edge extension and a further 2 px between padded islands. Curved strokes follow the blade in model space. A dark ground bevel, oiled iron, indigo, matte charred leather and oxidized gold form the shared surface.

- [Albedo](Textures/albedo.png) and [emission](Textures/emissive.png) use sRGB. The [normal](Textures/normal.png) uses OpenGL +Y and derives from the [height](Textures/height.png) within each face.
- [Packed MER](Textures/mer.png) stores [metallic](Textures/metallic.png), maximum emission intensity and [roughness](Textures/roughness.png) in RGB order.
- The [emission strip](Textures/emissive_anim.png) contains eight full RGB frames stacked vertically. Sample the same UV rectangle in each frame. In the project, only 64 faces use the animated material. Its colour strip carries the Blockbench fullbright alpha convention and its MER strip follows the same clock.

The offline audit found 0 UV overlaps, 0 checkerboards, 0 orphan pixels and 0 emission leaks. The non-emissive quiet area is 91.782% overall and at least 55.556% per face. Geometry totals are 379 cubes, 20 bones and 0 meshes. Playback checks use the supplied Python previewer. Live editor playback and W2 art review remain unverified.

## Rebuild

Run `/usr/bin/python3 -B Source/build_gogmazios_sns_v3.py` in the weapon folder with NumPy and Pillow. The [builder](Source/build_gogmazios_sns_v3.py) reads the [approved W1 project](Model/Gogmazios_SnS_W1.bbmodel) and uses the supplied painters and both Python preview tools in `_inputs`. A repository checkout can use the shared `tools` directory. Use `--export` for projects, PNG maps, metrics and documentation, or `--preview` to render the five plates from an existing export.
