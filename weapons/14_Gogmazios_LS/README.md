# Headsman’s Hamus · 巨戟龙太刀 · V3.5

Open [Gogmazios_LS.bbmodel](Model/Gogmazios_LS.bbmodel) for **Fire Blast**. It is identical to the Fire Blast project below. The other four Blockbench Free projects also contain their own maps and animations. Select `drawn_idle` in Animate for the exposed blade. Enable flipbook textures in animation playback for the pulse.

[Five elements](Preview/element_variants_sheet.png) · [GGX hero](Preview/pbr_hero.png) · [Studio views](Preview/showcase_sheet.png) · [Six poses](Preview/morph_strip.png) · [PBR channels](Preview/pbr_channels_sheet.png) · [Audit](Preview/deai_metrics.json)

## Gogma Artian sets

| Blockbench project | Texture pack | Elemental RGB stops |
| --- | --- | --- |
| [Fire Blast](Model/Variants/Gogmazios_LS_fire_blast.bbmodel) | [fire_blast](Textures/Variants/fire_blast/) | `#8c180f` → `#d94f1c` → `#f2a33a` → `#fff1c8` |
| [Dragon Violet](Model/Variants/Gogmazios_LS_dragon_violet.bbmodel) | [dragon_violet](Textures/Variants/dragon_violet/) | `#4c1248` → `#a81e4a` → `#c44dff` → `#f0c4ff` |
| [Thunder Gold](Model/Variants/Gogmazios_LS_thunder_gold.bbmodel) | [thunder_gold](Textures/Variants/thunder_gold/) | `#7a4c10` → `#dca026` → `#ffe15a` → `#fff9d6` |
| [Ice Cyan](Model/Variants/Gogmazios_LS_ice_cyan.bbmodel) | [ice_cyan](Textures/Variants/ice_cyan/) | `#14486b` → `#2ca9d4` → `#8ee8ff` → `#e8fbff` |
| [Poison Green](Model/Variants/Gogmazios_LS_poison_green.bbmodel) | [poison_green](Textures/Variants/poison_green/) | `#1b4d2e` → `#45a86b` → `#95e8b2` → `#dcffea` |

**Thunder Gold** is the gold-flame comparison for the supplied profile. All five sets share geometry, UVs, keyframes, normals, height, roughness, metallic and unlit texels. Only the blade inlay, etched marks, four root channels and eye use the elemental palette. The small bronze scabbard fittings and grip trim are unlit hardware.

## Blade and neck

The model uses 412 cubes. The original 70° blade arc, 78.7% blade-to-shaft chord, single central horn, curved case and 8.6 BB spear-butt remain. One continuous drawing follows the arc on both blade faces. Folded steel leads into recessed wave-flame engraving, then reappears before the tip. The 28 raised flame pieces have been removed. At peak charge, the four insets sit within 0.004 BB of the cutting bevel.

A tapered six-section beam carries the curve into the lower wheel. The diagonal links have 0.57 BB rails and a second lashing near the grip. The upper wheel ends in four flared 2.92 BB bell lips. The enamel marks interpret the patterns in the supplied views. They do not transcribe an alphabet.

## Playback

| Clip | 24 fps frames | Action |
| --- | --- | --- |
| `sheathed_back` | 0–96, loop | The curved case and weapon ride together at 45% scale. The eye and inscriptions recess under the armor. |
| `unsheathe_draw` | 0–58, hold | The blade follows its arc through the mouth. The empty case scales out at frames 22–30. The weapon reaches full display scale at frame 39. |
| `drawn_idle` | 0–96, loop | The eye shows a faint glint. The root vents stay covered. |
| `spirit_reckoning_cleave` | 0–96, hold | The weight shifts back through frame 26. The stroke lands at 31–33 and brakes at 40. |
| `spirit_red_loop` | 0–96, loop | The charged guard sustains five cycles of the chosen element. |

Enter the charged loop at **cleave frame 58**. Resume the cleave at **frame 77** after any whole number of loops. The name Spirit Red denotes the combat state for every palette. The gray 32 BB figure is a preview guide.

## Texture and verification notes

Each project embeds six 1024 × 1024 maps, packed MER and a 384 × 3072 vertical strip. The engraving, eye and insets use 8 px/BB and the remaining faces use 4 px/BB. The 2 px edge extrusion is included in the texture comparisons. MER stores metallic, emission strength and roughness in RGB. Normals use tangent-space +Y. The eight 384 × 384 frames run at 10 fps. The static emissive atlas corresponds to frame five. The visible eye and seam pulse over the dark base inlay. The GGX previews use softer lighting for the engraved metal than for the open channels.

The workspace builder is `Source/build_gogmazios_ls_v35.py`. Run it with `/usr/bin/python3 -B` from the project folder. It imports the W1 and V3 helpers and the supplied modules in `_inputs`. It reads the archived `Model/Gogmazios_LS_V3.bbmodel` and replaces the current outputs. The older builders also write to several of these paths.

The audit checks each of the five saved texture sets and embedded images, all 2,472 faces per model and nine animation joins. The visibility samples use three cameras and the shared geometry and emission mask. All checks ran offline. Live editor playback and final art sign-off remain open.
