# 22 · Aether Pike / 巨戟龙长枪

Monster Hunter Wilds TU4 · Gogma Artian lance and tower shield · V3

[Open Fire Blast](Model/Gogmazios_Lance.bbmodel) · [Showcase and rear grip](Preview/showcase_sheet.png) · [Motion](Preview/morph_strip.png) · [Five finishes](Preview/element_variants_sheet.png) · [Surface maps](Preview/pbr_channels_sheet.png) · [Audit](Preview/deai_metrics.json)

![Aether Pike at extension lock](Preview/pbr_hero.png)

## Playback

Open any standalone project in Blockbench Free and choose **Animate**. The grip pivots are on `shield_root` and `lance_root`. The shield faces +Z. Panels 03 and 04 of the showcase show the transverse handgrip and two buckled forearm cuffs from behind. The upper right saddle supports the lance during guard and all three counters.

| Clip | Frames at 24 fps | Action |
|---|---|---|
| `sheathed_back` | 0–72 | A three-second carry loop with the lance tucked to 48 BB. |
| `unsheathe_extend` | 0–60 | Clear the shoulder, extend from F17 to F29, kick back at F31, then lower into the rest. |
| `power_guard` | 0–48 | Brace forward at F16, take the load and return to the guard loop. |
| `triple_counter_thrust` | 0–72 | Jab at F11, rise at F24 and commit to a longer lunge at F43. Recover to guard. |
| `sheathe_retract` | 0–54 | Lift clear, withdraw the tube from F23 to F36 and return to carry. |

The 12 BB stroke is local Y translation on `telescoping_shaft`. The receiver overlaps the moving tube by 1.25 BB at full reach. Grip, cage and lower chain remain together. The 13 checked clip boundaries have 0.0 BB maximum corner displacement. Across 122 sampled guard and thrust frames, the largest distance between the lowest shaft edge and the saddle plane is 7.69e-08 BB.

## Finishes

The primary project and the [root maps](Textures/) use Fire Blast. Each project embeds both material groups. Enable animated textures for the eight-frame cycle at 10 fps. The shield spikes, engraved shield and ring seals, and guard teeth breathe together. The blade grooves stay dim and steady. Ice Cyan follows the cyan glow in the supplied views.

| Project | Textures | Changed pixels outside the emission mask |
|---|---|---:|
| [fire_blast](Variants/Gogmazios_Lance_fire_blast.bbmodel) | [Maps](Textures/Variants/fire_blast/) | 0 |
| [dragon_violet](Variants/Gogmazios_Lance_dragon_violet.bbmodel) | [Maps](Textures/Variants/dragon_violet/) | 0 |
| [thunder_gold](Variants/Gogmazios_Lance_thunder_gold.bbmodel) | [Maps](Textures/Variants/thunder_gold/) | 0 |
| [ice_cyan](Variants/Gogmazios_Lance_ice_cyan.bbmodel) | [Maps](Textures/Variants/ice_cyan/) | 0 |
| [poison_green](Variants/Gogmazios_Lance_poison_green.bbmodel) | [Maps](Textures/Variants/poison_green/) | 0 |

The comparison covers all eight saved PNGs per finish, including the full animation strip and padding. Geometry, animation, UVs, normal, height, roughness and metallic response are shared. Only the colour of lit texels and their emission change.

## Surface construction

The approved [W1 silhouette](Preview/w1_silhouette_sheet.png) has 430 cubes, 20 bones and no meshes. Each pair of raised W1 marks became a flush iron bezel and cut inscription. Layered indigo plates carry lengthwise grain and painted shadow at their overlaps. Oil darkens the cross-wrapped cage and lower links. The edge facets use cold dark steel, and diagonal charred leather wraps the handgrips and cuffs.

The 704 × 704 atlases use 4 px per BB rounded to the nearest whole texel and 2 px of edge extension per side. Albedo and emission are sRGB. Normal uses OpenGL +Y and derives from local height. The packed MER image stores metallic in red, peak emission in green and roughness in blue. The external emission strip stacks eight RGB frames vertically. Embedded animated colour keeps unlit iron opaque and applies Blockbench fullbright alpha only to the lit strokes.

The saved maps passed the supplied De-AI checks on 2,580 unique faces. Quiet coverage is 92.092% of unlit texels, with a minimum of 56.111% per face containing unlit texels. No UV overlap, checkerboards, orphan pixels or dark-pixel emission were detected.

## Rebuild

Run `python3 Source/build_gogmazios_lance_v3.py` with NumPy and Pillow installed. The builder reads [the W1 model](Model/Gogmazios_Lance_W1.bbmodel) and the supplied modules in `_inputs/`. Use `--export` for models, maps, measurements and documentation or `--preview` to regenerate the five PNG proofs from existing outputs. The previews use the supplied CPU renderers. Native editor playback and a W2 art-director score have not been verified here.
