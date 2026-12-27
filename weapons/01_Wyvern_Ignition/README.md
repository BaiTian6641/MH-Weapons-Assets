# Wyvern Ignition “Impact” · 喷气大剑 V3.5

[Open the Blockbench project](Model/Wyvern_Ignition.bbmodel) · [V2 filename](Model/Wyvern_Ignition_V2.bbmodel) · [Five flame variants](Preview/flame_variants_sheet.png) · [Hardware views](Preview/showcase_sheet.png) · [Ignition cycle](Preview/morph_strip.png) · [PBR channels](Preview/pbr_channels_sheet.png) · [Audit](Preview/deai_metrics.json)

![Impact Violet at peak thrust, TCS frame 6](Preview/pbr_hero.png)

**Impact Violet** is the default. The [main file](Model/Wyvern_Ignition.bbmodel), [V2 alias](Model/Wyvern_Ignition_V2.bbmodel) and [named violet variant](Model/Variants/Wyvern_Ignition_impact_violet.bbmodel) are byte-identical Blockbench 5.0 Free projects. The sword has 401 cubes, 37 bones and no meshes. The smallest modeled dimension is 0.2923 BB. The tip points along +Y, the engine exhausts along +Z, and the painted side faces +X.

## Choose an exhaust

Open one of the five standalone projects below. Each embeds its own materials. The chosen element stays fixed while its flame changes color with the charge stage and pulses at 10 fps. No plugin is needed to select a variant.

![Five TCS afterburners at the same angle and exposure](Preview/flame_variants_sheet.png)

| Standalone project | Exhaust | Maps |
| --- | --- | --- |
| [Impact Violet](Model/Variants/Wyvern_Ignition_impact_violet.bbmodel) · 经典紫边冲击超频 | White-gold core, orange and scarlet shock diamonds, amethyst edges and violet tips | [Textures](Textures/Variants/impact_violet/) |
| [Fire Blast](Model/Variants/Wyvern_Ignition_fire_blast.bbmodel) · 火 / 爆破 | Furnace gold and molten orange cooling to dark red | [Textures](Textures/Variants/fire_blast/) |
| [Dragon Abyss](Model/Variants/Wyvern_Ignition_dragon_abyss.bbmodel) · 龙属性 | Bright crimson, dark wine-red and near-black violet | [Textures](Textures/Variants/dragon_abyss/) |
| [Thunder Arc](Model/Variants/Wyvern_Ignition_thunder_arc.bbmodel) · 雷属性 | White and gold with cyan arcs and cobalt tips | [Textures](Textures/Variants/thunder_arc/) |
| [Ice Cryo](Model/Variants/Wyvern_Ignition_ice_cryo.bbmodel) · 冰属性 | Glacial white, pale cyan and deep blue | [Textures](Textures/Variants/ice_cryo/) |

[Shot 11](_inputs/refs/11_charged_ignited_official.png) guided the bright center and violet perimeter. The default keeps the white-gold core visible as the violet band travels along the four spiral paths and the two auxiliary jets. Across the eight frames, violet covers 13.27% to 23.71% of the unpadded plume texels. The furnace lining warms first. The pressure gauge beside the grip keeps its original amber color in every variant.

## Approved V3 chassis

The V3 review recorded **9.8/10** from Gemini Neon (High), review `77d9cf38`. V3.5 changes the emission treatment. The [broadside](_inputs/refs/02_broadside_full.png) proportions, brushed steel, weathered **702**, reverse intake and [four-port cowling](_inputs/refs/04_spine_thrusters_closeup.png) carry over unchanged. The shoulder-to-tip span measures 31.27 BB against V2’s 27.50 BB, a 13.71% gain in aspect ratio at the same 10.50 BB chord.

## Playback

In Animate, play the clips in order, one at a time. Enable texture animation for the eight-frame shimmer. Frame numbers start at zero. The [portrait](Preview/pbr_hero.png) uses frame 6 of the fourth clip.

| Clip | Frames at 24 fps | Motion |
| --- | --- | --- |
| `idle_cold` | 0–48, loop | Closed shutters, soot-black lining and slight resting motion. All hot inserts have zero scale. |
| `charge_lvl1_vents_open` | 0–24, hold | The trigger pulls, shutters turn in sequence and the lining begins to glow. |
| `charge_lvl2_furnace_heat` | 0–32, hold | The flaps reach their stops. The lining brightens, the turbine pulses and the housing trembles. |
| `tcs_level3_afterburner` | 0–28, hold | The main and auxiliary jets ignite. The recoil settles into sustained thrust. |
| `cooldown_close` | 0–36, hold | The jets reach zero scale at frame 8. The furnace darkens before the shutters seat. |

The rig holds each hot insert inside the steel in Edit mode. Its animation places it at its own nozzle or wall. All six plume bones stay at `[0, 0, 0]` scale through both charging clips. A continuous texture clock can run while the sword is cold.

## Materials and checks

The [texture folder](Textures/) contains the 768 × 768 [albedo](Textures/albedo.png), [+Y tangent normal](Textures/normal.png), [height](Textures/height.png), [metallic](Textures/metallic.png), [roughness](Textures/roughness.png), [emissive](Textures/emissive.png) and [packed MER](Textures/mer.png) maps. MER stores metalness in red, peak emissive intensity in green and roughness in blue. The static emission and MER maps include the first frame of the selected exhaust. The full V3 albedo PNG is byte-identical in every pack. The live heat faces use the animated color material, so the unused V3 swatches on the base atlas never appear on the jets.

Both embedded material groups carry color, normal, height and MER. [The vertical strip](Textures/emissive_anim.png) contains eight distinct 320 × 320 frames at 10 fps. Its alpha is 32 for the Blockbench emissive shader. [The RGB copy](Textures/jet_emissive.png) and the other `jet_*` maps use the same frame layout. Hardware uses 4 px/BB and the painted receiver uses 8 px/BB. Each face has at least two texels per axis and two texels of edge padding.

| Offline check | Result |
| --- | ---: |
| Unlit pixel differences from V3 across all five packs | 0 |
| Positive UV rectangles | 2,406 / 2,406 |
| Overlapping UV texels | 0 |
| Checkerboards and unpadded orphan texels | 0 / 0 |
| Quiet area across non-emissive faces | 90.137% |
| Quiet area on the least quiet face | 50% |
| Unauthorized emission pixels | 0 |
| Visible emission in Edit, cold idle and closed cooldown, ten views each | 0 / 0 / 0 |
| Maximum corner error across five clip transitions and the idle loop | 0.0 BB |

The [report](Preview/deai_metrics.json) includes a separate record for each variant. The builder reloads each project and its PNGs, runs `audit_deai_textures()`, checks the eight unpadded frames and compares the clip boundaries. V3.5 validation used the supplied Python renderers. Live Blockbench and in-game playback have not been tested for this release.

## Rebuild

Run from this folder with Python 3, NumPy and Pillow.

```sh
python3 Source/build_wyvern_ignition_v35.py
```

The [V3.5 generator](Source/build_wyvern_ignition_v35.py) uses the [V3 generator](Source/build_wyvern_ignition_v3.py), [V2 helpers](Source/build_wyvern_ignition_v2.py) and the supplied `_inputs/`. It regenerates the V3 baseline in a temporary directory. Only the three emission PNGs and the green channel of the two MER maps change. The builder verifies all five exports before updating the default files.

Use `--models-only` for the five packs, default aliases and audit. Use `--render-only` to refresh all five previews from the exported projects. Running the older V3 script directly restores the older red-orange default.

## Production note

| Date and asset | Observation | Change | Recheck | Scope |
| --- | --- | --- | --- | --- |
| 2026-12-26 · Impact 702 | A folded jet was visible through the spine slot in Edit even though the idle scale was zero. | Move the stored geometry inside the unbroken steel. Restore its position and orientation around the socket in Animate. | [Ten views per pose](Preview/deai_metrics.json) showed zero visible hot pixels in Edit, idle and closed cooldown. | Check Edit independently of idle on other rigs. The storage coordinates and fold angle depend on this blade. |
