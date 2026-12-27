# 17 · Promised Abyss / 巨戟龙盾斧

The [primary Blockbench Free model](Model/Gogmazios_CB.bbmodel) uses Fire / Blast throughout. The [five-finish sheet](Preview/element_variants_sheet.png) shows each charged axe at the same frame, camera angle and exposure.

[Hero](Preview/pbr_hero.png) · [Six views and details](Preview/showcase_sheet.png) · [Morph and SAED](Preview/morph_strip.png) · [PBR channels](Preview/pbr_channels_sheet.png) · [Audit](Preview/deai_metrics.json)

## Choose a finish

Each model contains one elemental palette, the shared dormant finish, five clips and its own eight-frame light strip. The texture folders contain the charged albedo, RGB emission and packed MER. For use outside Blockbench, combine those three maps with the common [normal +Y](Textures/normal.png), [height](Textures/height.png), [roughness](Textures/roughness.png) and [metallic](Textures/metallic.png) maps.

| Finish | Blockbench file | Texture set |
| --- | --- | --- |
| Fire / Blast · 火 / 爆破 | [Primary](Model/Gogmazios_CB.bbmodel) | [fire_blast](Textures/Variants/fire_blast/) |
| Dragon · 龙 | [Dragon violet](Model/Variants/Gogmazios_CB_dragon_violet.bbmodel) | [dragon_violet](Textures/Variants/dragon_violet/) |
| Thunder · 雷 | [Thunder gold](Model/Variants/Gogmazios_CB_thunder_gold.bbmodel) | [thunder_gold](Textures/Variants/thunder_gold/) |
| Ice · 冰 | [Ice cyan](Model/Variants/Gogmazios_CB_ice_cyan.bbmodel) | [ice_cyan](Textures/Variants/ice_cyan/) |
| Poison · 毒 | [Poison green](Model/Variants/Gogmazios_CB_poison_green.bbmodel) | [poison_green](Textures/Variants/poison_green/) |

## Play the charge

Load [promised_abyss_charge.js](Source/promised_abyss_charge.js) through **Plugins → Load Plugin from File** in Blockbench. Select the desired clip in Animate and use Textured or Material view. If you already loaded the V3 plug-in, reload the file to use version 1.1.0. Without the plug-in the motions play with the dormant material.

The viewport plug-in reads the palette from the open file. It changes only the active samplers, then restores them when the charge ends. Its controller is the original empty group named `charge_core_runes_edge`. X drives the skull, Y the inscriptions and rear phials, and Z the cutter bevels. The [zone map](Textures/charge_zones.png) encodes skull, writing, phials and cutters as 50, 100, 150 and 200 respectively. Zero never emits. The MER channels hold metallic, peak intensity and roughness in RGB order. Use the RGB emission map for hue.

| Clip at 24 fps | Frames | Action |
| --- | --- | --- |
| `sheathed_coffin` | 0–96 | Carry with folded fittings through F39. The sword draws straight out, then turns into the combat pose. |
| `sns_idle` | 0–72 | Loop with the transverse grip open. View from −Z to inspect the cuff, five shutters and docking channel. |
| `morph_to_axe` | 0–96 | Grip and cuff close by F14. The coffin turns, the blade enters at the broad end and the leaves part. F64 is the intermediate dock. Charge settles by F90. |
| `axe_idle_charged` | 0–96 | Five complete cycles of the 10 fps flipbook. The fifth shield seal remains below the skull. |
| `axe_saed_unleash` | 0–96 | Overhead hold at F36–40, impact at F51–53 and recovery to the charged loop. |

## V3.5 construction

The [split-wing capture](_inputs/refs/05_axe_split_wings_core.png) guided the chamfered apex and the small octagonal signet. Ten existing tip cubes form the new end. The remaining 420 cubes keep their original geometry. All 430 cube IDs, bone pivots, parents and animation keys are preserved. The axe measures 68.86 BB, with 40.05% spear rise above the wings. The closed shield measures 2.70:1 without the pommel.

The [molten-edge capture](_inputs/refs/04_axe_mode_molten_edges.png) guided the rose-amber temper of the primary bevel. Each section has its own pattern of scale and hammer marks. The seal shoes, panels outside the lettering, frame and leather stay unlit. Only the elemental pigment changes between finishes. The root [albedo](Textures/albedo.png), [emission](Textures/emissive.png), [MER](Textures/mer.png) and [flipbook](Textures/emissive_anim.png) belong to Fire / Blast.

## Rebuild

Run `/usr/bin/python3 -B Source/build_gogmazios_cb_v35.py` with NumPy, Pillow, the project fonts on macOS and the supplied modules. The [V3.5 builder](Source/build_gogmazios_cb_v35.py) reuses [V3](Source/build_gogmazios_cb_v3.py) for the animation curves, cold paint and studio, and [W1](Model/Gogmazios_CB_W1.bbmodel) for the sculpt. Running a legacy builder directly writes to the same preview and texture paths. Use `--preview` to render all five plates from the saved projects or `--elements` for just the comparison.

The 768 × 768 atlas uses 2 px edge padding and 4 px/BB base grain. The inscription faces use 12 px/BB and the five small raised die centres use 16 px/BB. The ten recut parts and five centre faces occupy fresh UV space. The other 2,515 face placements are unchanged.

The offline audit checks both the dormant finish and all five charged sets, including the packed MER maps, emission masks, four reference poses outside the tip and seven animation joins. The light plug-in was tested with simulated viewport callbacks. Live Blockbench playback and the independent final review are pending.
