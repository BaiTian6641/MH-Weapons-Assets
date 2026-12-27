# 16 · Ostrak Oblivion / 巨戟龙大剑

The [primary Blockbench Free project](Model/Gogmazios_GS.bbmodel) is the Fire / Blast edition. Each of the five standalone projects embeds a complete material set and all five animation clips. The blade points along +Y and faces +Z.

[Five elements at level III](Preview/element_variants_sheet.png) · [Fire / Blast hero](Preview/pbr_hero.png) · [Studio views](Preview/showcase_sheet.png) · [Unsealing sequence](Preview/morph_strip.png) · [PBR channels](Preview/pbr_channels_sheet.png) · [Audit](Preview/deai_metrics.json)

## Choose a finish

| Element | Standalone project | Complete texture pack |
| --- | --- | --- |
| Fire / Blast · 火 / 爆破 | [Fire / Blast](Model/Variants/Gogmazios_GS_fire_blast.bbmodel) | [fire_blast](Textures/Variants/fire_blast/) |
| Dragon · 龙 | [Dragon violet](Model/Variants/Gogmazios_GS_dragon_violet.bbmodel) | [dragon_violet](Textures/Variants/dragon_violet/) |
| Thunder · 雷 | [Thunder gold](Model/Variants/Gogmazios_GS_thunder_gold.bbmodel) | [thunder_gold](Textures/Variants/thunder_gold/) |
| Ice · 冰 | [Ice cyan](Model/Variants/Gogmazios_GS_ice_cyan.bbmodel) | [ice_cyan](Textures/Variants/ice_cyan/) |
| Poison · 毒 | [Poison green](Model/Variants/Gogmazios_GS_poison_green.bbmodel) | [poison_green](Textures/Variants/poison_green/) |

Thunder gold is the finish to compare with the gold inscription in the [Pinit closeup](_inputs/refs/01_slab_runes_chains_closeup.png). All five columns in the comparison sheet use the same camera, lighting and animation frame. The lower crops show the heel seal and lower inscription.

## Playback

For synchronized lighting, load or reload [Ostrak Unsealing 1.1.0](Source/ostrak_unseal.js) through **Plugins → Load Plugin from File** in Blockbench. In **Animate**, select a clip and use Textured or Material view. Without the plugin, motion plays with the dormant finish.

The plugin reads the open project's embedded strip. It applies the same gain to all RGB components and restores the original viewport material after the charge. The empty root group `groove_heat` holds the activation front, power and crest controls on X, Y and Z respectively.

| Clip | Range at 24 fps | Action |
| --- | --- | --- |
| `sheathed_back` | 0–96 loop | Resting carry with no emission. The grey figure is a studio scale guide. |
| `dormant_idle` | 0–96 loop | Ambient reflections and a slow pendulum swing through the ten-link chain. |
| `charge_unseal_l1_to_l3` | 0–96 hold | Light rises from the heel medallion through the two triangle seals and eight rows to the three upper medallions. Compare frames 28, 57 and 96. |
| `level3_unsealed_loop` | 0–96 loop | Five full pulses with a shallow tremor. |
| `tcs_monolith_slam` | 0–96 hold | Overhead hold at 27–32, contact at 45–46, then chain rebound and recovery. |

Play idle → charge → slam → idle. To hold at level III, insert whole cycles of the level-three loop after charging. Back carry loops separately.

## V3.5 construction

Four octagonal iron seals pass through the stone at the original chain junctions. Each has four interleaved backing bars, a recessed die engraved on both sides, and eight raised rim pieces. The two central seals span 4.08 and 4.00 BB. Both upper seals span 3.22 BB. The rune designs interpret the [full view](_inputs/refs/02_full_slab_crown_silhouette.png) and [carry view](_inputs/refs/03_sheathed_back_hilt_chain.png).

The model has 405 cubes, including 353 unchanged cubes and 52 new seal components. The blade measures 52.022 × 14.362 BB, or 3.62 to 1. The five crown fittings stay dark. The +X cuff retains its concentric engraving. Short diagonal cuts vary the colour, height, normals and roughness of the rails. The tablet’s currents share blade coordinates across the centre and flanks.

## Material files

Each pack includes the charged [albedo](Textures/albedo.png), [emission](Textures/emissive.png) and [MER](Textures/mer.png), plus the [dormant albedo](Textures/dormant_albedo.png) and [dormant MER](Textures/mer_dormant.png). MER packs metallic, peak emission and roughness in RGB. The shared [normal](Textures/normal.png) uses tangent-space +Y. Each folder also contains [height](Textures/height.png), [roughness](Textures/roughness.png) and [metallic](Textures/metallic.png).

The [flipbook](Textures/emissive_anim.png) stacks eight 1024² frames vertically at 10 fps. Frame index 2 holds the full palette. The [order mask](Textures/groove_order.png) gates the rising charge. Black never emits. Only the two inscription faces and eight medallion faces contain active texels.

## Rebuild and checks

Run `/usr/bin/python3 -B Source/build_gogmazios_gs_v35.py` with NumPy and Pillow. The [builder](Source/build_gogmazios_gs_v35.py) uses the [W1 base](Model/Gogmazios_GS_W1.bbmodel), the [V3 rig and GGX studio](Source/build_gogmazios_gs_v3.py) and the supplied modules in `_inputs`. Use `--build-only` to skip renders, `--preview` to render saved models or `--elements` for the five-element sheet alone. Older builders write some of the same output paths.

The 1024² atlas uses independent UV islands with at least 2 px edge extrusion. Base density is 4 px/BB. The steel grain and stone currents use 8 samples/BB, the cuff 12, the tablet 16 and the medallion dies 20. The audit checks the dormant and five charged atlases, including mixed-material recipes for the ten engraved faces. It also checks the separate substrate budgets, four pigment stops, every emission frame, eight motion joins and embedded PNGs.

Verification used the saved projects and simulated Blockbench viewport callbacks. Live editor playback and the independent art score remain pending.
