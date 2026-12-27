# Onyx Choros · 巨戟龙狩猎笛 · V3.5

[Gogmazios_HH.bbmodel](Model/Gogmazios_HH.bbmodel) is the **Fire Blast** Blockbench Free project. Its eight embedded PNGs match [fire_blast](Textures/Variants/fire_blast/) and the loose maps in [Textures](Textures/). The dragon faces +Z and the drum points up +Y.

[Five elements](Preview/element_variants_sheet.png) · [Hero](Preview/pbr_hero.png) · [Studio views](Preview/showcase_sheet.png) · [Motion strip](Preview/morph_strip.png) · [PBR channels](Preview/pbr_channels_sheet.png) · [Audit results](Preview/deai_metrics.json)

## Motion

The **shaft stays straight, rigid and full length in every clip**. The [back](_inputs/refs/01_sheathed_back.png) and [standing](_inputs/refs/04_full_standing_sheathed.png) views guide the carry pose. The instrument rests diagonally across the back at a 15° roll. During the draw, the root swings the entire horn over the shoulder. The grip, cross-guard and talon stay fixed relative to one another.

The existing `telescoping_sleeve` bone keeps its name for rig compatibility. Its local position is locked at `[0, 0, 0]` and its rotation stays at zero. Both grip sections share the axis X = 0, Z = −0.9 in model space.

The [clasp close-up](_inputs/refs/02_drum_hinges_clasp_closeup.png) guides the placement of 20 recessed pins, the narrow brow fissures and the round gag seal. Twelve inclined iron plates surround the engraved die. The five bells are 20% larger than V3 and hang from fixed crosspins. Their mouths measure 3.312 BB across. The [performance view](_inputs/refs/03_unfolded_playing.png) guides the open silhouette.

| Clip | Frames at 24 fps | Action |
| --- | --- | --- |
| `sheathed_carry` | 0–96, loop | Diagonal back carry with a closed drum and gentle bell sway |
| `unsheathe_draw` | 0–39, hold | The whole horn swings forward, the bells recoil and the instrument settles into drawn idle |
| `drawn_idle` | 0–96, loop | Closed drum with swaying bells and breathing pins |
| `perform_clamshell_split` | 0–192, hold | Opens to ±50° at frame 31, sustains the note and strikes shut at frame 169 |
| `encore_resonance_loop` | 0–96, loop | Open resonance with a small recoil below the 50° peak |

For longer playback, enter the encore at split frame **58**. After any whole number of loops, resume the split at frame **154**. The two existing coals lower 6.84 BB into the opaque stock when the shells close.

## Gogma Artian texture sets

Each directory contains the complete 1024 × 1024 maps and an eight-frame 192 × 1536 emissive strip. All five sets share the same UVs, normal, height, metallic, roughness and non-glowing albedo. Each element uses only its listed RGB stops for emitted light. The studio previews also show reflected light and bloom.

| Set | Emission ramp |
| --- | --- |
| [Fire Blast](Textures/Variants/fire_blast/) | `#8c180f` → `#d94f1c` → `#f2a33a` → `#fff1c8` |
| [Dragon Violet](Textures/Variants/dragon_violet/) | `#4c1248` → `#a81e4a` → `#c44dff` → `#f0c4ff` |
| [Thunder Gold](Textures/Variants/thunder_gold/) | `#7a4c10` → `#dca026` → `#ffe15a` → `#fff9d6` |
| [Ice Cyan](Textures/Variants/ice_cyan/) | `#14486b` → `#2ca9d4` → `#8ee8ff` → `#e8fbff` |
| [Poison Green](Textures/Variants/poison_green/) | `#1b4d2e` → `#45a86b` → `#95e8b2` → `#dcffea` |

To use another element, open a copy of the primary model and replace the embedded `albedo.png`, `mer.png`, `emissive.png` and `emissive_anim.png` with their same-named files from one folder. Save the copy under a different name. Keep the strip at 192 × 192 UV units per frame, 10 fps and loop order. Enable animated textures during playback. External renderers should read the strip's RGB values as emission. The static maps show the fifth frame. MER packs metallic, peak emission and roughness in RGB.

## Build and checks

Run `/usr/bin/python3 -B Source/build_gogmazios_hh_v35.py` in this directory with NumPy and Pillow. The [builder](Source/build_gogmazios_hh_v35.py) verifies the approved textures in place, refreshes the motion strip and studio sheet, and writes the [audit results](Preview/deai_metrics.json). The [V2 compatibility file](Model/Gogmazios_HH_V2.bbmodel) mirrors the primary model byte for byte. The hero, element comparison and channel sheet remain unchanged. Earlier builders can overwrite current output paths.

The model contains 430 cubes and 2,580 faces with 4 px/BB and 2 px edge extrusion. All five texture sets passed the supplied audit with zero differences on unlit surfaces. Offline playback checks covered 524 frame samples including endpoints. Local shaft translation and rotation stayed at zero, and all nine joins matched exactly. Live Blockbench playback remains unverified.
