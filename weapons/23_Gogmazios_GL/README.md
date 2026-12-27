# 23 · Auguring Omen / 巨戟龙铳枪

Monster Hunter Wilds TU4 · Gogma Artian gunlance and shield · W2

[Fire Blast model](Model/Gogmazios_GL.bbmodel) · [Showcase](Preview/showcase_sheet.png) · [Motion](Preview/morph_strip.png) · [Five elements](Preview/element_variants_sheet.png) · [Channels](Preview/pbr_channels_sheet.png) · [Measurements](Preview/deai_metrics.json)

![Auguring Omen in guard](Preview/pbr_hero.png)

## Playback

Open the standalone Free project in Blockbench. Use Animate to preview the five clips at 24 fps. Enable texture animation for the faint eight-frame pulse. Each clip enters and exits at the same guard pose. The carry clip includes stowing and drawing so it can join any of the actions.

| Clip | Frames | What to inspect |
|---|---|---|
| `idle_guard` | 0–96 | Four-second breathing loop with dim shield seals, barrel cuts and neck slits. |
| `break_action_reload` | 0–64 | The barrel swings 41° by F21. Six chambers index one station, settle at 60° at F35 and lock after a small latch rebound at F46. |
| `wyrmstake_thrust` | 0–52 | The stake travels 12 BB at F17. The shroud kicks back 0.84 BB at F18. The point clears the muzzle on return by F35. |
| `wyverns_fire` | 0–96 | Four shutters open 51° by F31. Inspect the white-gold core at F42, 1.34 BB recoil at F45 and closed vents at F80. |
| `sheathed_carry` | 0–192 | Stow behind the shield, settle into the carry from F43 to F151 and draw into guard again. |

The middle three rows of the motion sheet follow the hand to isolate the mechanisms. The outer rows include both moving roots. The drum turns around a fixed spindle. Its six identical stations allow the closed drum to reset its angle at the end without reversing the visible rotation.

## Surface and rig

The [approved W1 silhouette](Preview/w1_silhouette_sheet.png) retains the broad bore, swept bayonet and seven seated drums. The transverse grip and both arched cuffs sit on the −Z rear face. See showcase views 03 and 04 for the grip clearance and buckles.

The final project has 421 cubes, 32 bones and zero meshes. The 39 flat W1 marking cubes became engraved pixels. Thirty thin, solid inserts carry three heat grades behind the barrel facets and furnace windows. Animation keys bring one grade at a time to the surface. The hottest maps are hidden in idle. The separate 10 fps texture cycle only modulates the selected grade. The slide carries the jacket, chains, stake and engraved inserts together.

The midnight grain follows the developed barrel and shield faces. Groove relief drives the OpenGL +Y normal map. Oil-iron edge wear is confined to broken ridges, with charred leather on the grips and tarnished gold at the buckles and rivets.

## Element pack

| Project | Textures | Changed non-emissive pixels |
|---|---|---:|
| [fire_blast](Variants/Gogmazios_GL_fire_blast.bbmodel) | [Maps](Textures/Variants/fire_blast/) | 0 |
| [dragon_violet](Variants/Gogmazios_GL_dragon_violet.bbmodel) | [Maps](Textures/Variants/dragon_violet/) | 0 |
| [thunder_gold](Variants/Gogmazios_GL_thunder_gold.bbmodel) | [Maps](Textures/Variants/thunder_gold/) | 0 |
| [ice_cyan](Variants/Gogmazios_GL_ice_cyan.bbmodel) | [Maps](Textures/Variants/ice_cyan/) | 0 |
| [poison_green](Variants/Gogmazios_GL_poison_green.bbmodel) | [Maps](Textures/Variants/poison_green/) | 0 |

The primary file and root textures use Fire Blast. All five projects embed static and animated material groups. The same UVs address all six channels at 960 × 960, using 4 px/BB rounded to whole texels and 2 px of edge extension. Albedo and emission use sRGB. The height, roughness and metallic maps are scalar data. MER packs metallic in red, peak RGB emission in green and roughness in blue. The external emission strip stacks eight RGB frames vertically. The embedded animated color strip also carries the dark substrate, with fullbright alpha 32 confined to the glowing strokes.

## Verification and rebuild

The saved PNG audit measured 2,526 faces, 93.2004% quiet coverage across unlit texels and 56.8% minimum per face. It found zero overlaps, checkerboards, orphan pixels or emission leaks. The comparison covers all eight PNGs per finish, including padding and the full strip. All ten clip boundaries have 0.0 BB maximum displacement from the same guard pose.

Run `/usr/bin/python3 Source/build_gogmazios_gl_v3.py` on this workstation with NumPy and Pillow. The builder reads the W1 model and the three supplied modules in `_inputs/`. Use `--export` for assets, metrics and documentation, or `--preview` to render the five previews from the exported projects. The previews use the supplied Python renderers. Native editor playback and the W2 blind review remain unverified.
