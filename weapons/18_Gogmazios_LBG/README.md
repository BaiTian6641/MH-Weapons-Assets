# 18 · Bethorned Agony / 巨戟龙轻弩

Open the [Fire / Blast model](Model/Gogmazios_LBG.bbmodel) in Blockbench Free. The glint inside the top rail, the three shutter openings on each cheek and the short firing jet all use the furnace palette. The [five-finish comparison](Preview/element_variants_sheet.png) shows the same rapid-fire exposure at frame 9, with a close-up of each rail and vent below it.

[Hero](Preview/pbr_hero.png) · [Studio views](Preview/showcase_sheet.png) · [Motion studies](Preview/morph_strip.png) · [Six channels](Preview/pbr_channels_sheet.png) · [Audit](Preview/deai_metrics.json)

![Bethorned Agony on the second shot](Preview/pbr_hero.png)

## Choose a finish

| Gogma Artian element | Blockbench project | Complete texture set |
| --- | --- | --- |
| Fire / Blast · 火 / 爆破 | [Primary](Model/Gogmazios_LBG.bbmodel) | [fire_blast](Textures/Variants/fire_blast/) |
| Dragon · 龙 | [Dragon violet](Model/Variants/Gogmazios_LBG_dragon_violet.bbmodel) | [dragon_violet](Textures/Variants/dragon_violet/) |
| Thunder · 雷 | [Thunder gold](Model/Variants/Gogmazios_LBG_thunder_gold.bbmodel) | [thunder_gold](Textures/Variants/thunder_gold/) |
| Ice · 冰 | [Ice cyan](Model/Variants/Gogmazios_LBG_ice_cyan.bbmodel) | [ice_cyan](Textures/Variants/ice_cyan/) |
| Poison · 毒 | [Poison green](Model/Variants/Gogmazios_LBG_poison_green.bbmodel) | [poison_green](Textures/Variants/poison_green/) |

Each file embeds one palette. The five projects share the same 427 cubes, rig, UVs, engraved indigo, iron and leather. Fire and Thunder keep the aged gold inlays. Ice uses cold steel. Dragon and Poison use muted plum and green patinas on those same passive fittings. All four scalar and vector surface maps are identical across the five versions.

## Animate in Blockbench

The five mechanical animations play directly in the model. To see the synchronized light, choose **Plugins → Load Plugin from File** and select [bethorned_agony_light.js](Source/bethorned_agony_light.js). Reload the file if using the V3 plug-in. Version 1.1 reads the open model's embedded colors. Choose **Animate** and use Textured or Material view. Without the plug-in the viewport retains the dormant finish.

| Clip at 24 fps | Frames | Action |
| --- | --- | --- |
| `sheathed_folded` | 0–24 loop | Muzzle nested in the shroud, stock against the receiver, all lights off. |
| `deploy_and_cock` | 0–40 | The stock locks at F11. The four limbs open with taut cables. The muzzle extends between F22 and F29 and the sight wakes after F31. |
| `deployed_aiming_idle` | 0–96 loop | Four seconds of breathing with a one-texel line in the sight recess. |
| `rapid_fire_recoil` | 0–24 | The barrel kicks and the limbs rebound. The jet appears on F3–4, F9–10 and F15–16. |
| `drum_magazine_reload` | 0–36 | The drum drops, turns at F15 and seats with a short overtravel at F23. The sled returns. |

For external playback, use the dormant maps and the eight-frame, 10 fps RGB strip. In the zone map, 40 marks sight and cheek light. Its gain is the nonnegative X value of `rail_intensity` raised to 0.64. Values 80, 120, 160 and 200 identify the four jet swatches. Read the `muzzle_flash` scale and its four child controls for the jet's extent. The plug-in draws these temporary volumes in the viewport and removes them when playback ends. The model contains no permanent flash cubes.

## Dimensions and audit

The fluted sleeve travels 3.50 BB along +Z. Its eight faces and four raised ribs carry the original four terminal spurs. Deployed length is 49.59 BB and span is 56.45 BB. Folded size remains 21.74 × 22.14 × 36.10 BB in X, Y, Z order. The 16 thorn sockets have a shallower twist and sit 0.08 BB deeper. All original animation keys remain in place.

Each folder includes both the cold and peak materials at 768 × 768, 4 texels per BB and 2 texels of padding. MER stores metallic, maximum RGB emission and roughness in R, G and B respectively. The root [textures](Textures/) duplicate Fire / Blast. Only three weapon faces carry light. The four jet swatches occupy separate atlas islands.

The saved projects passed the offline checks for 2,562 cube faces and four light swatches per finish. The nine animation joins measured 0 BB. Maximum wire offset was below 0.000000129 BB in 225 frame samples. The preview plug-in passed simulated viewport checks on all five projects. Live editor playback and independent art approval remain pending.

## Rebuild in the source workspace

The [V3.5 builder](Source/build_gogmazios_lbg_v35.py) uses the archived [V3 project](Model/Gogmazios_LBG_V3.bbmodel), its [builder](Source/build_gogmazios_lbg_v3.py), NumPy, Pillow, the supplied modules and macOS fonts. The source workspace retains the older models. Earlier builders write to the same primary paths.

```sh
/usr/bin/python3 -B Source/build_gogmazios_lbg_v35.py
```

Use `--export` for the model, materials and audit, `--preview` for the five plates or `--elements` for the comparison alone.
