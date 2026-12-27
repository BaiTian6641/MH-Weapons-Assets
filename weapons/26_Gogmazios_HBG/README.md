# 26 · Trembling Hels

Gogma Artian Heavy Bowgun from Monster Hunter Wilds TU4. Open the [Fire Blast project](Model/Gogmazios_HBG.bbmodel) in Blockbench Free. The edit pose is drawn, with the muzzle pointing along +Z and the drum mounted on the left.

[Showcase](Preview/showcase_sheet.png) · [Motion](Preview/morph_strip.png) · [Element comparison](Preview/element_variants_sheet.png) · [Channels](Preview/pbr_channels_sheet.png) · [Audit](Preview/deai_metrics.json)

![Trembling Hels with the furnace lit](Preview/pbr_hero.png)

## Five finishes

Each project embeds the complete material set. The [main textures](Textures/) and main model duplicate Fire Blast. Thunder Gold gives the muzzle and furnace the amber light seen in the reference close-up. The cool iron, indigo, leather and smoked gold keep the same pixels in all five finishes.

| Element | Blockbench | Textures |
| --- | --- | --- |
| Fire Blast | [Model](Variants/Gogmazios_HBG_fire_blast.bbmodel) | [Eight maps](Textures/Variants/fire_blast/) |
| Dragon Violet | [Model](Variants/Gogmazios_HBG_dragon_violet.bbmodel) | [Eight maps](Textures/Variants/dragon_violet/) |
| Thunder Gold | [Model](Variants/Gogmazios_HBG_thunder_gold.bbmodel) | [Eight maps](Textures/Variants/thunder_gold/) |
| Ice Cyan | [Model](Variants/Gogmazios_HBG_ice_cyan.bbmodel) | [Eight maps](Textures/Variants/ice_cyan/) |
| Poison Green | [Model](Variants/Gogmazios_HBG_poison_green.bbmodel) | [Eight maps](Textures/Variants/poison_green/) |

## Motion at 24 fps

| Clip | Frames | Action |
| --- | --- | --- |
| `sheathed_folded` | 0–96 loop | The shoulder stock rests against the right side. The shields fold back and the slide retracts 5.18 BB. The bore and furnace close while the chart stays visible. |
| `unsheathe_unfold` | 0–58 | The 180° stock reaches its stop at F25. The cage extends, the two wings open and the cord ends feed through their guides. The furnace opens at F40. |
| `aiming_idle` | 0–96 loop | Four seconds of breathing around the shoulder contact. |
| `heavy_recoil_fire` | 0–39 | The barrel travels 2.68 BB at F5. The chamber follows with 0.94 BB at F7. The muzzle rises, the feed indexes and the spring settles. |
| `drum_reload` | 0–77 | The furnace closes and the drum moves outward before it drops. The six-sided drum seats at F60. The furnace opens again at F63. |

Start folded, play the unfold, then switch between aiming, recoil and reload at clip boundaries. Reverse the unfold for the return to carry. Each moving part uses rotation or translation. The 14 measured transitions, including both idle loops, have zero endpoint displacement.

## Engraving and heat

The chart wraps across eight indigo nose facets. A recessed bore face and eight moving furnace tiles share its element palette. Six lengthwise iron flutes and sixteen transverse ribs break up the furnace light. Retracting the tiles beneath the dark liner extinguishes the chamber on reload, independently of texture playback.

The 768 × 768 maps use 4 px/BB with 2 px of edge extension on each face. Albedo and emission are sRGB. The other maps store OpenGL +Y normals, height, metallic and roughness. The [MER map](Textures/mer.png) packs metallic, maximum emission and roughness in RGB order. The two embedded Blockbench material groups separate the static chassis and the moving light. Unlit portions of the glowing faces keep their underlying material.

The [emission strip](Textures/emissive_anim.png) has eight vertical cells at 10 fps. Start the texture clock at cell zero to align the peak with F5 of recoil and F63 of reload. For external playback use `floor(10 × clip_seconds) % 8`. A viewer that runs its texture clock independently can shift the pulse relative to the mechanical motion.

## Build and verification

The [approved W1 model](Model/Gogmazios_HBG_W1.bbmodel) supplies the original sculpt. The [W2 builder](Source/build_gogmazios_hbg_v3.py) replaces the raised nose guides, fits the hexagonal drum, adds the furnace assembly and exports 428 cubes, 31 bones and zero meshes. Length measures 73.618 BB drawn and 56.099 BB folded.

The saved maps passed the supplied face audit across 2,568 UV islands per finish. Quiet coverage on non-emissive faces is 91.43% overall and at least 55.56% per face. No UV overlaps, checkerboards, orphan pixels, emission leaks or changed chassis pixels were found. The model and animation checks use the supplied offline readers. Live Blockbench playback and the W2 blind grade remain unverified.

Run `/usr/bin/python3 -B Source/build_gogmazios_hbg_v3.py` with NumPy, Pillow, the W1 model and the three supplied modules in `_inputs/`. Use `--export` for models, maps, metrics and metadata, or `--preview` to rebuild the five plates from saved files.
