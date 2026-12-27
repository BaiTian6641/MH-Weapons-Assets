# Obliteration’s Footfall

32 · Nergigante Hammer · 灭尽龙大锤

[Open the Blockbench project](Model/Nergigante_Hammer.bbmodel) · [Watch the charge and slam](Preview/charge_slam.webp) · [Studio hero](Preview/pbr_hero.png) · [Showcase](Preview/showcase_sheet.png) · [Motion strip](Preview/morph_strip.png) · [PBR channels](Preview/pbr_channels_sheet.png)

The [approved W1 sculpture](Model/Nergigante_Hammer_W1.bbmodel) supplies all 430 cubes, 49 bones, pivots, rotations, UUIDs and parent relationships. Its 9.8/10 review applies to the [W1 silhouette](Preview/w1_silhouette_sheet.png). W2 is ready for art review.

## Playback

In Blockbench Animate, play one clip at a time. All four use 24 fps. The grip is at the origin. +Y runs up the haft, +Z shows the broadside, and +X faces the impact teeth. Scrub **power_charge_eruption** to frame 36 for the studio pose.

| Clip | Frames | Mode | Motion |
| --- | --- | --- | --- |
| `idle_drawn` | 0–72 | Loop | Slow lift and settle about the lower hand |
| `power_charge_eruption` | 0–48 | Hold | Short quills at 7, outer rows at 15, crown from 20, final lock at 36 |
| `big_bang_slam` | 0–64 | Hold | Charged windup to 14, impact at 21–23, recoil at 25, then release and recovery |
| `sheathed_back` | 0–48 | Loop | Parked inside the sockets, with the entire shaft at 0.0° |

The charge ends at the first pose of the slam. The slam returns to drawn idle or back carry. Both loops share a parked boundary. The silent WebP cuts from a close view of the charge to a fixed view of the swing and adds brief holds for viewing.

### Spike travel

Each of the 24 face and 12 crown bones translates an intact four-cube spike. The grip alone rotates the weapon. There are no scale keys, particles or moving shaft joints.

- **3.91–6.46 BB** from W1 short quills to Lv3. The original uncharged and charged poses match the saved model at charge frames 7 and 48.
- **4.25–8.47 BB** from fully parked to Lv3. The 24 front tips withdraw an extra 0.80–2.01 BB along their own axes in idle and back carry. The flank sockets already cover their tips. Edit mode retains the W1 short quills.
- The [audit](Preview/deai_metrics.json) lists every travel distance, extra inset and wave onset. The onset frame is the final key at the short-quill stop before the outward stroke.

## Surface

The [official reference](_inputs/refs/01_official_render.png) guided the dried crimson folds beneath charcoal keratin. The blade carries paired pits with cool, short honed edges. Crossed iron bands sit above the hide and the grip shows brown wear across the dark braid. The [charge reference](_inputs/refs/04_power_charge_spikes.png) guided the silhouette. Fluted brown roots transition to worn cream tips. The spikes reflect the studio lighting with zero emission.

| File | Interpretation |
| --- | --- |
| [Albedo](Textures/albedo.png) | sRGB with opaque faces |
| [Normal](Textures/normal.png) | Tangent space, OpenGL +Y, derived within each island |
| [Height](Textures/height.png) | Linear 8-bit relief, centered on 128 |
| [Metallic](Textures/metallic.png) | Linear, confined to iron |
| [Roughness](Textures/roughness.png) | Linear, higher across hide, leather and bone |
| [Emissive](Textures/emissive.png) | Black everywhere, including all padding and unused space |

Use Material view for the PBR finish. The project embeds albedo, normal, height and [MER](Textures/mer.png) in one material group. MER stores metalness in red, zero emission in green and roughness in blue.

## Verification and rebuild

[Face audit](Preview/deai_metrics.json) · [Manifest](weapon.json) · [Python builder](Source/build_nergigante_hammer_v3.py) · [CPU renderer](Source/footfall_studio.cpp)

The 768 × 768 atlas has 2,580 unique faces and 187,306 interior texels. UVs use 4 px/BB rounded to the nearest whole texel with 2 px of replicated padding per side. The smallest determinant is 1 px². All six saved PNGs pass the supplied De-AI checks with zero overlap, checkerboards, orphan texels, dark frames and white rims. Quiet coverage is 87.504938% overall and at least 56.25% on every face.

The saved project was reloaded through the supplied Python scene reader. All ten tested loop and clip joins agree exactly at every cube corner. Half-frame samples confirm axial motion. Eight views of back carry show zero exposed spike texels at 640 × 640. The studio uses CPU ray tracing and the supplied Python rasterizer. No Blender rendering or live Blockbench playback was used.

Run from this folder with Python 3.9+, NumPy and Pillow. The preview step needs a C++17 compiler and animated WebP support. On this Mac the working interpreter is `/usr/bin/python3`.

```sh
/usr/bin/python3 Source/build_nergigante_hammer_v3.py
```

Use `--export` for the model, maps, audit and documentation alone. Use `--preview` to rebuild the plates and WebP from the saved files. Keep the W1 model and the supplied files in `_inputs/` in place.
