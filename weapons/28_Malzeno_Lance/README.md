# 28 · Duke’s Impaler / Mastlayer

Monster Hunter Rise: Sunbreak · Malzeno Lance · W2

[Blockbench model](Model/Malzeno_Lance.bbmodel) · [Shield and lance details](Preview/showcase_sheet.png) · [Motion strip](Preview/morph_strip.png) · [Material channels](Preview/pbr_channels_sheet.png) · [Audit](Preview/deai_metrics.json)

![Malzeno lance and winged tower shield](Preview/pbr_hero.png)

## Playback

Open the standalone model in Blockbench Free. In **Animate**, enable **Play Flipbook Textures in Animation** so the eight-frame pulse follows the clip timeline. The shield faces +Z. The second and third showcase panels show the −Z grip, padded arm channel and buckled cuffs.

| Clip | Frames at 24 fps | Action |
|---|---|---|
| `sheathed_back` | 0–96 | Four-second carry loop with the lance tucked to 48 BB. |
| `unsheathe_extend` | 0–58 | Draw across the shoulder. Extend from F18 to F28, take the recoil, then settle into the right crown saddle. |
| `noble_guard` | 0–96 | Two breaths and a weight shift keep the shield braced under the shaft. |
| `blood_thrust_counter` | 0–40 | Gather at F6, lunge 15.53 BB at the tip by F10 and recover into guard. |
| `sheathe_retract` | 0–58 | Lift clear, retract from F23 to F36, then return behind the shield. |

The two grip pivots are `shield_root` and `lance_root`. All 12 BB of travel comes from local Y translation on `telescoping_shaft`. The receiver holds 1 BB of the rod at full extension. All 13 measured clip joins have 0.0 BB displacement. The largest shaft-to-saddle error across 138 guard and counter samples was 1.18e-09 BB. Both loops last five pulse cycles. Every clip begins and ends on pulse index 0.

## Finish

The [approved W1 sculpt](Preview/w1_silhouette_sheet.png) scored 9.4/10. W2 retains its 427 cubes, 19 bones and zero meshes. Silver wing plates carry recessed lancet cuts. The gold rib positions determine the contact shadows on the shield. Brushed champagne edges sit over darker, tarnished recesses. The steel shaft has a continuous spiral flute. Matte burgundy leather covers the grip, arm pad and straps.

The shield crest and lance crystal use separate hand-drawn facet patterns. Only their cores and a dim red glass return on the inner window receive emission. The 10 fps strip peaks on its fifth image, which includes F10 of the counter. The external strip contains RGB emission alone. The embedded animated material combines crystal colour with a masked fullbright layer and matching normal, height and MER pages.

## Maps and checks

The 736 × 736 maps use 4 px/BB rounded to the nearest texel, with 2 px of edge extension on every side. [Albedo](Textures/albedo.png) and [emission](Textures/emissive.png) use sRGB. The [OpenGL +Y normal](Textures/normal.png) derives from [height](Textures/height.png) within each island. [MER](Textures/mer.png) packs [metallic](Textures/metallic.png), peak emission intensity and [roughness](Textures/roughness.png) in RGB order. The [pulse strip](Textures/emissive_anim.png) stacks eight frames vertically.

The supplied De-AI audit checked 2,562 faces and 126,486 unpadded texels. Quiet coverage is 87.085% on non-emissive materials and 86.986% overall. The lowest face is 55.128%. UV overlaps, checkerboards, in-face orphans and emission leaks all measured zero.

## Rebuild

Run `python3 Source/build_malzeno_lance_v3.py` with NumPy and Pillow. On the authoring Mac, `/usr/bin/python3` has both packages. The builder reads the [W1 model](Model/Malzeno_Lance_W1.bbmodel) and uses the supplied CPU preview tools. Use `--export` for model, maps, metrics and documentation, or `--preview` to render from existing files. The saved project was reloaded for verification in the Python previewer. Live editor playback and the W2 blind audit remain unverified.
