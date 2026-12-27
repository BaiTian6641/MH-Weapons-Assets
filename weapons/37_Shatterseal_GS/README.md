# Shatterseal · 破碎封镜之剑

**Great Sword · MH Wilds · 37 · W2 v3.1**

Based on [Nolan Lu’s contest concept and four-cluster rig sheet](../../references/37_Shatterseal_GS/01_nolan_lu_official_concept.png).

[Open the Blockbench project](Model/Shatterseal_GS.bbmodel) · [Play the 24 fps loop](Preview/shattering_reflection_loop.webp) · [Inspect the showcase](Preview/showcase_sheet.png)

![Shatterseal floating with its glass fragments separated](Preview/pbr_hero.png)

## Viewing the model

The Blockbench Free project embeds two material groups. In Blockbench 5.2, use Textured view to see the glass alpha. Material view uses the embedded PBR maps and may display the glass as opaque. The edit pose is the sealed mirror with a cold impact scar. For the suspended silhouette, select `idle_shattered` in Animate. Select `shattering_reflection_loop` for the full action and enable animated texture playback for the changing colors of the rift.

The hilt points up along +Y. The +Z face shows the gold spine on the left and the cutting land on the right. The sealed weapon is approximately 66 BB long with a 12 BB blade, a 2 BB mirror core and a 0.56 BB cutting land. The back-carry pose has a fixed 27° cant and a 2.6 BB offset behind the grip. It is a weapon-only pose, with no hunter model attached.

## Rig and motion

The approved silhouette is built from 430 cubes and 55 bones. The four primary groups sit directly under `shatterseal`. Children handle secondary splinters, paired bevels, and the eight short-travel inlay controls.

| Group | What moves |
|---|---|
| `cluster_1_core_anchor` | Ivory grip, five collars, pommel, gold scrolls and upper-left mirror |
| `cluster_2_upper_right_corner` | Detached corner, quillon cap, lancet and radial fan |
| `cluster_3_mid_lower_splinters` | Long central fragments, lower-left tip and edge slivers |
| `cluster_4_lower_right_shards` | Outer foot, needle and corner chip |

All clips use 24 fps position and rotation keys. Frame numbers start at zero. The last key of a loop closes onto its first key.

| Animation | Frames | Action |
|---|---|---|
| `idle_shattered` | 0–72 | Three seconds of phase-offset levitation |
| `charge_lv1_to_lv3` | 0–40 | Lv1 at F9, Lv2 at F23, final pull from F31 and Lv3 lock at F34 |
| `tcs_sealed_monolith` | 0–48 | Starts sealed, winds up at F8, impacts at F14, opens on F15 and rebounds at F20 |
| `sheathed_back` | 0–48 | Closed diagonal carry with the glow buried |
| `shattering_reflection_loop` | 0–160 | Idle, charge and cleave joined at F72 and F112, with impact at F126 |

The [charge strip](Preview/morph_strip.png) uses a locked front camera across the top row. The lower row follows the cleave and magnifies the break. The [motion proof](Preview/shattering_reflection_loop.webp) is silent, with 160 frames in 6.667 seconds.

## Surface and light

The build projects two hand-authored pixel paintings from the sealed blade onto the individual shards. The two horizons differ. Both sides share the crater and branching hairlines. Reflection bands change color without cutting into the height map. The crater floor descends to 118 and its rim reaches 136. Inclined cuts and slightly recessed glass lips prevent the beveled faces from fighting the silver flats. W2 replaces buried W1 edge fillers with deeper bevels and uses the recovered cube budget for 14 solid rift inlays.

[Six-channel sheet and rift frames](Preview/pbr_channels_sheet.png) · [Texture files](Textures/) · [Manifest](weapon.json)

- The 768 × 768 PNG set is the combined frame-zero atlas. The embedded `albedo.png` matches the exported straight-alpha RGBA image. The color and emission channels use sRGB. The normal map uses OpenGL +Y. Height, metallic, transmission and roughness use linear 8-bit values. `mer.png` packs metallic, emissive strength and roughness into R, G and B.
- In Cycles, load [transmission.png](Textures/transmission.png) as Non-Color and connect its Color output to Principled BSDF → Transmission Weight on the same UVs. Use the albedo RGB for Base Color and leave shader Alpha at 1 to avoid applying transparency twice. The studio preview uses an IOR of 1.52.
- The upper-left 64 × 64 reservation holds the 14 luminous face islands. Blockbench uses a separate animated material at those UVs. The static group's MER has zero emission. The inlays draw last against the glass depth buffer so only exposed parts of the outward faces can glow. For a Cycles animation, enable the rift emission only during the lock and impact, from F106 through F126 in the combined loop.
- `shatterseal_rift_glow_*.png` holds eight vertically stacked 64 × 64 frames at 10 fps. The inlays stay inside the host fragments until the final catch. Only their slanted edges appear at peak charge. They retract at the break. Each file uses the same layout and two-pixel edge padding.
- The build runs the shared De-AI audit on the painted pigments and PBR maps before applying alpha. It checks the saved RGBA pixels, alpha and transmission separately on the atlas and individual islands. The original tools and W1 project remain unchanged.

The following ranges are measured on the face islands, in bytes. The glass retains 76.969% quiet area across the three finishes.

| Material | Alpha | Transmission | Metallic | Roughness |
|---|---:|---:|---:|---:|
| Clear crystal | 95–145 | 215–242 | 6–26 | 16–40 |
| Reflection strokes and prism streaks | 175–215 | 166–203 | 6–15 | 17–34 |
| Frosted crater, cracks and bevels | 205–245 | 105–155 | 0–26 | 72–118 |
| Antique frame | 255 | 0 | 220–239 | 65–86 |
| Polished gold trim | 255 | 0 | 223–237 | 65–82 |
| Porcelain | 255 | 0 | 0 | 137–152 |

## Verification

[Full De-AI and pose metrics](Preview/deai_metrics.json)

- 430 cubes, zero meshes, 0.32 BB minimum dimension, no scale tracks.
- 2,580 face islands at 4 px/BB, rounded to the nearest whole texel with a one-texel minimum. The minimum UV determinant is 1. There are zero UV or padding overlaps, padding mismatches, checkerboards, or orphan pixels.
- 79,479 of 104,210 non-emissive face texels are quiet, or 76.268%. The least quiet face measures 55.102%. The maximum normal length error is 0.0051081.
- The full atlas and all eight strip frames have zero emission outside the allowed inlay islands and their padding. Four viewing angles at four idle times and the back-carry pose show zero visible emission.
- All 3,440 exported cube corners match the opening TCS pose with 0.0 BB maximum deviation throughout charge F34–40. The three clip joins and three loop boundaries have 0.0 BB maximum deviation. A separate glass-only coverage test at 100 samples per BB on each axis finds zero uncovered samples on either side of the sealed rectangle.

The supplied Blockbench reader and NumPy rasterizer evaluate the saved project. The CPU studio renderer sorts overlapping surfaces per pixel and composites them back to front in linear light. It uses GGX lighting, Fresnel reflections, a refracted studio backdrop and cool absorption along the edges. Live Blockbench and in-game validation have not been run. No Blender rendering is involved.

## Rebuild

Run from the weapon directory with Python 3, NumPy and Pillow. The build reads [the approved W1 model](Model/Shatterseal_GS_W1.bbmodel) and imports the texture and preview modules from [the repository tools directory](../../tools/). It writes the W2 model, texture maps, manifest, audit and four PNG previews.

```sh
./Source/build_shatterseal_gs_v3.py
```

Pass `--webp` to regenerate the separate animated preview as well. That option needs Pillow with animated WebP support. The five model clips are always included.

[Build source](Source/build_shatterseal_gs_v3.py) · [W1 silhouette reference](Preview/w1_silhouette_sheet.png)
