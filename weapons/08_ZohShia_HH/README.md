# 08 · Blazing Gariel · 炽光笛加百列

**Zoh Shia Hunting Horn · 白炽龙狩猎笛 · V4.5**

[Blockbench model](Model/ZohShia_HH.bbmodel) · [Identical V2 link](Model/ZohShia_HH_V2.bbmodel) · [Studio portrait](Preview/pbr_hero.png) · [Form and detail](Preview/showcase_sheet.png) · [Five clips](Preview/morph_strip.png) · [Material channels](Preview/pbr_channels_sheet.png) · [Audit](Preview/deai_metrics.json)

## Art review

The shaft stays **100% rigid and full length** in all five clips. In the [gameplay carry view](_inputs/refs/gimmick_01_step_1362_shot_1_hh_sheathed_1.png), the obsidian handle extends below the waist. The wing cape obscures part of it in the title shot. Panel 04 of the [showcase](Preview/showcase_sheet.png) shows the complete rear silhouette.

The model opens in Blockbench Free in its extended rest pose. The strings face +Z and the handle points along +X. Choose `drawn_idle` in Animate to see the illuminated eye. The [2688 × 3840 studio portrait](Preview/pbr_hero.png) uses that pose, with all five recital motes tucked inside the body.

| View | Reference | V4.5 change |
| --- | --- | --- |
| Front and tuning window | [Full profile](_inputs/refs/gimmick_04_step_306_shot_2_hh_2.png) and [side close-up](_inputs/refs/03_closeup_side_profile.png) | The eye-to-grip vector in the profile plane grew by 18%. Its horizontal span increased from 30.72 to 36.2496 BB. Five tall pointed arches follow the rising upper beam. |
| Alabaster fan | [Front profile](_inputs/refs/gimmick_04_step_306_shot_2_hh_2.png) | Feather grooves converge on the front socket. Their carved channels carry through to height and tangent normal. The five crown spires and the outlines of the 13 sound holes retain their W1 profiles. |
| Rear eye | [Sheathed view](_inputs/refs/01_sheathed_title.png) | Fifteen two-part obsidian thorns and six ivory splinters break through the shell. The rear crystal sits 0.32 BB deeper in the socket. |

The release has 425 cubes in 52 groups, including the animation helpers. The [W1 model](Model/ZohShia_HH_W1.bbmodel) remains the unmodified starting point for the [builder](Source/build_zohshia_hh.py). The scroll, bridge saddles and grip move as one with the longer neck. The arched ribs sit 0.012–0.031 BB above the adjoining forks to prevent flicker along the fan.

## Animation

The `Gariel` root carries and swings the whole instrument. The legacy `Grip_fold` bone stays at `[0, 0, 0]` throughout. The curved obsidian handle keeps its sculpted shape. The diagonal carry angle is an estimate from the gameplay view.

Use a 24 fps bone timeline and enable animated textures at 10 fps. The eye and soundboard flipbook has its own clock. Each four-second clip spans five complete texture cycles.

| Clip | Frames | Action |
| --- | --- | --- |
| `sheathed_carry` | 0–48 · loop | The horn rests diagonally across the back with a slight breathing sway. The eye stays dark and the strings stay still. |
| `unsheathe_draw` | 0–48 · once | The full horn lifts clear of the back and swings into playing position. The eye brightens as the four strings pluck in sequence. |
| `drawn_idle` | 0–96 · loop | The horn rests in playing position with a slow pulse behind the filigree. |
| `perform_recital` | 0–96 · once | The player lifts the fan around the grip, strikes two phrases, then returns to the drawn pose. |
| `encore_resonance` | 0–96 · once | Two shorter answering strokes draw a second pulse from the crystal and release pale motes. |

The recital and encore both finish at the start pose of `drawn_idle`. The [motion sheet](Preview/morph_strip.png) keeps the camera angle fixed for the last two rows. The four strings pivot at their saddles and change length in paired half-spans as the midpoint moves.

## Maps and verification

[Albedo](Textures/albedo.png) · [Tangent normal +Y](Textures/normal.png) · [Height](Textures/height.png) · [Roughness](Textures/roughness.png) · [Metallic](Textures/metallic.png) · [Emission](Textures/emissive.png) · [Packed MER](Textures/mer.png) · [Animated emission](Textures/emissive_anim.png)

The six 1024 × 1024 maps share a 4 px/BB layout with two pixels of edge extension. MER packs metallic, emission intensity and roughness into RGB. The separate 256 × 2048 strip holds eight 256 × 256 frames. Alpha 32 marks luminous pixels in Blockbench. Alpha 0 exposes the underlying stone.

The saved files compared byte for byte. The maximum absolute grip rotation was 0.0° across 389 frame samples, including the endpoints of every clip. All 14 tested transitions and loop seams measured 0.0 BB maximum vertex displacement. The 2,550-face audit found a minimum UV determinant of 2, zero UV overlaps, zero checkerboards, zero orphan pixels and zero emission leaks on non-glowing faces. A separate readback of 389 frame samples measured less than 0.000001 BB of anchor drift and midpoint separation in horn space.

The updated motion strip and showcase were rendered from the saved model and inspected against the carry reference. The 425 cubes, eight texture files, hero portrait, channel sheet and three playing clips match the approved V4.5 assets. Live Blockbench viewport playback remains unverified.

## Rebuild

Run from this directory with NumPy, Pillow, the supplied modules in `_inputs` and the macOS system fonts installed. The animation-only build checks the three protected clips and all non-animation model data against the existing V2 file. It writes both release copies, the audit, the showcase and the motion strip. It leaves the textures, hero and channel sheet untouched.

```sh
/usr/bin/python3 -B Source/build_zohshia_hh.py --animation-only
```

Omit `--animation-only` for a full asset rebuild from W1.
