# 11 · Blazing Mikal · Zoh Shia Hammer V3.5

[Blockbench Free model](Model/ZohShia_Hammer.bbmodel) · [Identical V2 filename](Model/ZohShia_Hammer_V2.bbmodel) · [Showcase](Preview/showcase_sheet.png) · [Charge and release](Preview/morph_strip.png) · [PBR channels](Preview/pbr_channels_sheet.png) · [Audit](Preview/deai_metrics.json)

[![Blazing Mikal at level III, showing silver-blue currents in the charcoal head and four tapered porcelain blades](Preview/pbr_hero.png)](Preview/pbr_hero.png)

## Playback

Open the model in Blockbench, switch to Animate and enable animated textures. Play the clips in the order below. The first and third clips loop. The model embeds its textures, so the separate PNGs are only needed for external use.

| Clip at 24 fps | Frame range | Action |
|---|---|---|
| `dormant_idle` | 0–96 | The grip rocks gently. Only glimpses of the Wylk show between the straps. |
| `charge_retract_shell` | 0–58 | The closure plates tuck in first. The sides, crown and feathers follow in three stages, with a short tremor at each catch. Inspect frames 19, 34 and 58. |
| `charged_core_loop` | 0–96 | The open shell holds at level III through five cycles of travelling light. |
| `charge_slam_settle` | 0–39 | The swing pivots at the grip. The striking face lands at frame 12, holds through 13, then rebounds. The shell closes and settles. |

The crown and side panels travel 9.12 BB along the raked head. Each feather assembly travels 1.16 BB. The texture runs independently at 10 fps. The charge reveals the brighter front of the stone as the darker rear passes under the shell. A faint current stays visible in the closed pose.

## Sculpture and materials

The builder starts from the [approved W1.1 sculpture](Model/ZohShia_Hammer_W1.bbmodel). V3.5 retains the 8° rake, six striking slabs and original rig. Each of the four blades on either flank ends in a separate tapered tip. The eight new tips bring the total to 425 cubes, with a minimum dimension of 0.28 BB. The inner weave sits slightly narrower than the sliding lattice so their edges stay distinct when the shell retracts.

Four short runs of weft concealed beneath the solid crown serve as impact glints. They retain their original positions in Edit mode. Their position offsets and scale are both zero during idle, charge and hold. They appear briefly during the rebound and return to zero by frame 21.

Silver-white and glacial-blue Damascus currents wrap from the side plates across the crown. The matte charcoal between them stays unlit. Violet accents appear inside the cage and in recessed veins. The bone shadows follow the crossing straps, and the feather grooves run along the length of each blade. The striking slabs, grip and collar stay nonmetallic.

| Output | Use |
|---|---|
| [Albedo](Textures/albedo.png) · [Emission](Textures/emissive.png) | sRGB colour and first-frame emission |
| [Normal](Textures/normal.png) · [Height](Textures/height.png) | Tangent-space +Y normals and scalar relief |
| [Roughness](Textures/roughness.png) · [Metallic](Textures/metallic.png) | Linear scalar maps. Metallic is zero throughout. |
| [MER](Textures/mer.png) | Red carries metallic, green carries peak emission intensity and blue carries roughness. |
| [Animated emission](Textures/emissive_anim.png) | Eight 512 × 512 RGB frames stacked vertically, 100 ms each |

For an external renderer, sample the 1024 × 1024 atlas with nearest filtering. Replace the upper-left 512 × 512 area of the emission map with the active frame. The embedded Blockbench material also carries the matching animated colour, normal, height and MER strips. In its emissive colour texture, opaque alpha preserves shading on dark stone and low alpha marks luminous pixels.

## Verification and rebuild

The [recorded audit](Preview/deai_metrics.json) covers 2,550 faces at 4 px/BB with 2 px edge padding. The minimum UV determinant is 1 px². It found zero meshes, UV overlaps, checkerboards, unpadded orphan pixels or unauthorized emission leaks. Charcoal occupies 60.268% of the core face texels and violet occupies 0.988%, excluding padding and impact glints.

All four transitions and both loop boundaries measured 0.0 BB maximum vertex displacement in the saved model. The previews were rendered and inspected using the supplied offline tools. Live Blockbench playback remains unverified.

Run the [release builder](Source/build_zohshia_hammer.py) from this directory. It uses Python 3, NumPy, Pillow, the supplied modules in `_inputs/` and the macOS Avenir Next, Baskerville, Hiragino Sans GB and Menlo fonts. The build writes the same model bytes to both release filenames, refreshes the maps, previews and audit, and keeps W1.1 intact.

```sh
/usr/bin/python3 -B Source/build_zohshia_hammer.py
```
