# 24 · Wicked Regnum / 巨戟龙斩斧

Monster Hunter Wilds TU4 · Gogma Artian Switch Axe · W2

[Open Fire Blast](Model/Gogmazios_SA.bbmodel) · [Forms](Preview/showcase_sheet.png) · [Motion](Preview/morph_strip.png) · [Materials](Preview/pbr_channels_sheet.png) · [Elements](Preview/element_variants_sheet.png) · [Measured results](Preview/deai_metrics.json)

![Wicked Regnum in sword mode](Preview/pbr_hero.png)

## Playback

Open the standalone Free project in Blockbench. Edit mode shows the axe. Select one clip at a time in Animate and enable animated textures for the phial pulse. The mechanical tracks run at 24 fps. The texture strip runs independently at 10 fps, so scrubbing a bone track alone does not select the texture exposure.

| Clip | Frames | Action |
|---|---:|---|
| `sheathed_folded` | 0–96 | The grip rests behind the blade at 173° throughout the breathing loop. |
| `unsheathe_axe` | 0–48 | The heel swings clear, the pin seats and the two sleeves extend in sequence. |
| `morph_axe_to_sword` | 0–48 | The rib cage turns through 67° and descends to the guard. Two 5.75 BB strokes retract the shaft. The bit passes its stop at F35 and settles by F44. |
| `sword_amped_surge` | 0–96 | The shutters draw back. The talon, knuckle and wrist lift in order around the F45 discharge. The blade recoils and returns to the sword lock. |
| `morph_sword_to_axe` | 0–48 | The carriage lifts first, the cleaver nests and the grip extends back to the axe pose. |

The first and fourth clips loop. The last clip ends in the extended axe pose and joins the forward morph. The draw starts folded. The shaft travels 11.5 BB by translation alone. No track uses scale or detached particles.

## Surface

The [accepted W1 silhouette](Preview/w1_silhouette_sheet.png) scored 9.7/10. The build retains all 410 cubes and 21 bones. The long cold-steel folds follow the blade edge, with polished ridges against indigo plates, black oil-iron ribs, worn gold fasteners and diagonal leather wraps. The fracture drawing crosses the extended blade and knuckle joints. Each section carries its own pixels through the fold.

The 896 × 896 atlas has 2,460 separate face rectangles at 4 px/BB rounded to whole pixels, with 2 px of edge extension on each side. Albedo and emission use sRGB. The other maps contain +Y tangent normals, height, roughness and metallic data. MER stores metallic in red, emission strength in green and roughness in blue. Both material groups are embedded.

The external emission strip stacks eight RGB frames vertically. The animated Blockbench material keeps its unlit substrate opaque and uses fullbright alpha 32 only on the glowing cuts. Light peaks first at the diamond core and then at the cheeks, knuckles, blade and tip. Five pulse cycles fit one four-second surge loop.

## Gogma Artian elements

The primary file and root texture folder use Fire Blast. Dragon Violet follows the violet and pink energy in the supplied gameplay views. Every element uses the same physical maps, hierarchy, keyframes and UV layout.

| Standalone project | Textures | Changed non-emissive pixels |
|---|---|---:|
| [fire_blast](Variants/Gogmazios_SA_fire_blast.bbmodel) | [Maps](Textures/Variants/fire_blast/) | 0 |
| [dragon_violet](Variants/Gogmazios_SA_dragon_violet.bbmodel) | [Maps](Textures/Variants/dragon_violet/) | 0 |
| [thunder_gold](Variants/Gogmazios_SA_thunder_gold.bbmodel) | [Maps](Textures/Variants/thunder_gold/) | 0 |
| [ice_cyan](Variants/Gogmazios_SA_ice_cyan.bbmodel) | [Maps](Textures/Variants/ice_cyan/) | 0 |
| [poison_green](Variants/Gogmazios_SA_poison_green.bbmodel) | [Maps](Textures/Variants/poison_green/) | 0 |

## Verification

The exported maps measure 87.5464% quiet coverage over non-emissive face pixels and 55.5556% on the least quiet face. The audit found zero checkerboards, orphan pixels, overlaps or emission leaks. All UV determinants are positive. The variant comparison includes padding and all eight exposures. Replaying the saved files through the supplied Python tools measured 0.0 BB endpoint drift from the approved poses and 0.0 BB join and loop error.

Run `/usr/bin/python3 Source/build_gogmazios_sa_v3.py` from this folder with NumPy and Pillow. The builder reads the W1 model and the supplied modules in `_inputs/`. Use `--export` for models, maps, metrics and documentation or `--preview` to rerender the five sheets from existing exports. All proofs use the supplied Python renderers. Native Blockbench playback and a W2 blind review have not been verified.
