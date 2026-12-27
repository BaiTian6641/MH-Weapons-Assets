# Precipice Mateptro

**34 · Jin Dahaad · Sword & Shield · Monster Hunter Wilds**

[Open the Blockbench model](Model/JinDahaad_SnS.bbmodel) · [Studio hero](Preview/pbr_hero.png) · [Pose sheet](Preview/showcase_sheet.png) · [Swing and heat sequence](Preview/morph_strip.png) · [Material channels](Preview/pbr_channels_sheet.png)

![Bronze flail with the radiator opening beside the four-horned shield](Preview/pbr_hero.png)

## Rig

The W2 model contains 430 cubes, 19 bones and no meshes. The smallest cube dimension is 0.34 BB. The shaft stays straight in all four clips. The three studded links pivot at the shaft eye and two interlocking cross pins, with the mace seated on a fourth pin. The narrower swivel and socket leave room for the bows during extension. The links keep a 3.26 BB pitch.

The shield faces +Z. Its transverse grip runs along X on the −Z side. The open cuff sits 6 BB below the bar, with a leather strap, metal pivot and bronze buckle. Views 02 and 03 of the pose sheet show the back and grip clearance.

| Clip | Frames at 24 fps | Playback |
| --- | --- | --- |
| `idle_drawn` | 0–48 | Loop with a suspended head and a braced shield |
| `flail_whip_swing` | 0–44 | Load, release, full reach around frames 19–21, follow-through and return to idle |
| `shield_bash_guard` | 0–32 | Forward impact at frame 13, guard and recovery |
| `sheathed_back` | 0–48 | Compact carry loop with the mace beside the shield |

## Materials and thermal timing

The embedded Blockbench material groups contain color, OpenGL +Y normal, height and MER. The separate [texture maps](Textures/) use a 704 × 704 atlas at 4 px/BB with 2 px of edge dilation per face. Albedo and emission are sRGB. Treat the other channels as data. The channel sheet magnifies height differences around 128 by 8× for inspection.

| Surface | Metallic, 8-bit | Roughness, 8-bit |
| --- | --- | --- |
| Cast bronze and polished fillets | 210–234 | 67–96 |
| Sage verdigris | 21–40 | 174–204 |
| Charred brown leather | 0 | 215–229 |
| Recessed espresso iron | 92–122 | 146–174 |

`mer.png` packs metallic, emission and roughness into R, G and B. Its green channel and the entire static `emissive.png` are black. Four existing mace slots and one new shield insert move within their castings. Only swing frames 10–28 expose these surfaces. The other clips keep all five inserts buried. The mountings and the bronze exterior stay cold.

To see the color cycle in Blockbench, enable animated texture playback at 10 fps and play the swing. The bone keys control exposure. A separate texture clock can shift the hue at impact. The synchronized preview samples the eight vertical 704 px frames of `emissive_anim.png` using `floor(10 * clip_seconds) % 8`. The 0.40–1.20 s pulse therefore reads strip indices 4, 5, 6, 7, 0, 1, 2, 3, from frost white to peach and ember. Frame numbers are zero-based. The text-free hero uses swing frame 12.

## Rebuild and audit

From this folder, run the following command with NumPy and Pillow available.

```sh
/usr/bin/python3 Source/build_jindahaad_sns_v3.py
```

The script reads the approved [W1 sculpt](Model/JinDahaad_SnS_W1.bbmodel), paints and audits the maps with `_inputs/deai_mc_tex.py`, and writes the W2 model, [manifest](weapon.json), [metrics](Preview/deai_metrics.json) and previews. It uses the supplied Python Blockbench reader and GGX rasterizer. No Blender session is required.

The audit reloaded all six maps and checked 2,580 face islands. The minimum UV determinant is 1. The atlas has no overlapping UVs, checkerboards, orphan pixels or emission leaks. The area-weighted quiet score is 87.292%, with a 55% minimum per face.

The exported animation check sampled 176 poses including endpoints. It measured 0.0 BB maximum pin separation, pitch error and endpoint drift, with no scale tracks. The pins intentionally sit inside both adjoining solids. Clearance was reviewed in rendered poses and sampled at the moving link corners. Live Blockbench playback was not tested.
