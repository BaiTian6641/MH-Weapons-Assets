# 15 · Eternal Cusp / 巨戟龙双剑 · V3.5

[Five-element comparison](Preview/element_variants_sheet.png) · [Fire + Blast hero](Preview/pbr_hero.png) · [Studio views](Preview/showcase_sheet.png) · [Motion](Preview/morph_strip.png) · [Channels](Preview/pbr_channels_sheet.png) · [Audit](Preview/deai_metrics.json)

Open the [primary project](Model/Gogmazios_DB.bbmodel) in Blockbench Free. It is identical to the Fire + Blast variant. Every project embeds its own textures and five clips. In **Animate**, select `dual_wield_idle` for the reverse grip or `demon_flurry_loop` for full elemental heat. Leave the independent texture player paused so the animation timeline controls the material.

## Gogma Artian variants

| Element | Standalone Blockbench file | PBR maps |
| --- | --- | --- |
| Fire + Blast | [fire_blast](Model/Variants/Gogmazios_DB_fire_blast.bbmodel) | [Textures](Textures/Variants/fire_blast/) |
| Dragon Violet | [dragon_violet](Model/Variants/Gogmazios_DB_dragon_violet.bbmodel) | [Textures](Textures/Variants/dragon_violet/) |
| Thunder Gold | [thunder_gold](Model/Variants/Gogmazios_DB_thunder_gold.bbmodel) | [Textures](Textures/Variants/thunder_gold/) |
| Ice Cyan | [ice_cyan](Model/Variants/Gogmazios_DB_ice_cyan.bbmodel) | [Textures](Textures/Variants/ice_cyan/) |
| Poison Green | [poison_green](Model/Variants/Gogmazios_DB_poison_green.bbmodel) | [Textures](Textures/Variants/poison_green/) |

Each pack uses the same 704 × 704 UV layout at 4 px/BB, with two pixels of edge padding. Albedo, +Y tangent normals, height, metallic and roughness are identical across packs. The RGB emission, eight-frame RGB strip and emission component of MER carry the selected element. MER stores metallic in R, peak emission strength in G and roughness in B. For external playback, sample the 704 × 5632 strip as eight 704 × 704 frames at 10 fps. Treat color and RGB emission as sRGB.

## Sculpt and motion

The [pair closeup](_inputs/refs/01_asymmetric_pair_closeup.png) guided the arch, crossbar and forearm blade. The [combat profile](_inputs/refs/02_demon_mode_cage_blade.png) guided the relative thickness and recesses. The glyphs are an original interpretation of the pictured script.

Blade B has 243 cubes. Four long pikes rise from the iron arch and crossbar. Its four-link chain hangs from the guard. Blade A has 157 cubes. Its two 5.5 × 19 BB recessed faces each hold a 22 × 76 px inscription. The indigo fin sweeps past the open wrist. Six independently keyed links hang from a shackle on the pommel. The V3.5 draw, idle and ignition widen the reverse guard to clear the longer side spike.

| Clip | Frames at 24 fps | Action |
| --- | --- | --- |
| `sheathed_back` | 0–48 | Crossed carry loop with zero emission |
| `unsheathe_split` | 0–36 | Reverse draw and cleaver recovery |
| `dual_wield_idle` | 0–48 | Low, breathing cage light and unlit engraved metal |
| `demon_mode_ignite` | 0–36 | The weapons cross and the two surfaces ignite |
| `demon_flurry_loop` | 0–96 | Asymmetric cuts and hook pulls with delayed chain follow-through |

The two rune faces and eighteen fault faces occupy the upper left 128 × 128 area of the master layout. The animated material uses 16 rows with matching coordinates. Row 0 is cold, 1–4 are the banked coals, 5–7 are ignition, and 8–15 are the eight fully active frames. The Molang blend expression sets `variable.cusp_frame` and returns unit weight. Blockbench reads the value via `preview.texture_frame`. Other importers may need equivalent frame selection.

## Rebuild and verification

Run `/usr/bin/python3 -B Source/build_gogmazios_db_v35.py` from this folder with NumPy and Pillow. The [builder](Source/build_gogmazios_db_v35.py) uses the [W1 source geometry](Model/Gogmazios_DB_W1.bbmodel), W1 and V3 Python helpers, and the three modules in `_inputs/`. The older scripts target their respective revisions.

The build reloads the texture files for the face audit and compares the embedded models' geometry, motions and pixels outside the light masks. All four transitions and three loop boundaries match across 14 channels. The images use the saved rigs and software GGX lighting. The local Blockbench Molang parser agreed with the preview clock at 269 clip samples. Live viewport playback remains unverified.
