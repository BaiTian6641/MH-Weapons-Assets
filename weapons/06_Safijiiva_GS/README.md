# 06 · Safi’s Shatterblade · 冥赤龙觉醒大剑

[Blockbench project](Model/Safijiiva_GS.bbmodel) · [V2 filename](Model/Safijiiva_GS_V2.bbmodel) · [Studio portrait](Preview/pbr_hero.png) · [Showcase](Preview/showcase_sheet.png) · [Pose strip](Preview/morph_strip.png) · [PBR channels](Preview/pbr_channels_sheet.png) · [Audit](Preview/deai_metrics.json)

The two final projects contain identical bytes. Both use Blockbench Free 5.0 with embedded textures. The sword opens in its awakened pose in Edit mode. In Animate mode, select a clip at frame zero for its starting state. The handle is centred at the origin. The hook points along +X, the spines face +Y and the front broadside faces +Z.

The [W1 clay project](Model/Safijiiva_GS_W1.bbmodel) and [clay sheet](Preview/w1_clay_sheet.png) preserve the silhouette that received the 9.5/10 W1 pass from Gemini Neon High. W2 retains the sweeping keel, 40 movable scale groups and four shutters. It recesses both pairs of horn collars by 0.20 BB, deepens the overlapping scute shadows and thickens the pommel claws around two new crimson facets. Small depth offsets separate previously coplanar returns.

## Animation

All five clips use 24 fps. Frame numbers start at zero.

| Clip | Duration | Action |
| --- | ---: | --- |
| `dormant_idle` | 4 s | Closed armor and eye, slight resting motion |
| `awaken_unseal` | 2 s | Shutters part and a wave travels from the throat to the tip |
| `awakened_idle_blink` | 4 s | Breathing plates and a blink, fully closed at frame 51 |
| `tcs_supercritical_surge` | 2 s | Windup, pupil contraction, scale flare and recoil around frame 34 |
| `seal_dormant` | 2 s | Armor settles back over the core and the eyelids meet |

The two idle clips loop. The other three hold their final poses. Unseal ends in the open state, which also starts and ends the surge. Sealing returns to the dormant state.

## Materials

The [texture directory](Textures/) contains six 1024 × 1024 channels. Albedo and emission are sRGB. The tangent normal uses +Y. Height is centred on 128, and roughness and metallic are linear. The packed [MER map](Textures/mer.png) stores metallic in R, maximum RGB emission in G and roughness in B. Only the channel sheet amplifies height contrast by 13×.

The [RGB flipbook](Textures/emissive_anim.png) has eight 1024 × 1024 frames stacked vertically at 10 fps. Frame zero matches [emissive.png](Textures/emissive.png). Emission is confined to the recessed vein and the two irises. The obsidian pupil, warm eyelid reflection, edge and pommel remain unlit by emission.

The native animated material uses the top-left 256 × 256 region of each frame, with the same pixel UV addresses. Its embedded color strip uses Blockbench emissive alpha 32. The animated MER strip carries the corresponding intensity. The static body uses 4 px/BB and the iris and vein use 8 px/BB for radial striae and branching light. Every face has its own island with at least two pixels of extrusion.

The preview samples the flipbook from each clip’s local time. Editors and engines can run texture playback on a separate clock. The shutters, iris retraction, recessed core and flare are driven by the rig. The clip joins below measure geometry. The previous build’s two `safijiiva_*_strip.png` files and `before_vs_after.png` are historical and unused by W2.

## Rebuild and checks

Run from this folder with Python 3, NumPy and Pillow. On the project Mac the entry point can use the installed Codex Python runtime.

```sh
python3 Source/build_safijiiva_gs_v3.py --stage w2
```

The [entry point](Source/build_safijiiva_gs_v3.py) loads the [W2 finish module](Source/safi_w2.py). W2 reads the approved clay file without rewriting it. The separate `--stage w1` command regenerates clay only. The preview pipeline reopens the exported project with `_inputs/preview_bbmodel_fast.py` and uses `_inputs/preview_pbr.py` for projection, rasterization, shadows and GGX shading.

| Offline check | W2 result |
| --- | ---: |
| Cubes / meshes / groups | 421 / 0 / 62 |
| Smallest local cube dimension | 0.39 BB |
| Face islands / padded overlaps | 2,526 / 0 |
| Checkerboards / unpadded orphans / emission leaks | 0 / 0 / 0 |
| Minimum quiet area on an audited non-emissive face | 53.125% |
| Crimson carapace ΔL / weighted quiet area | 41.38% / 93.785% |
| Visible dormant emission across nine sampled views | 0 pixels |
| Maximum world-space corner error over 12 joins | 0.0 BB |

The texture audit uses `audit_deai_textures()` on individual islands and reloaded atlases. The strip checks include all eight frames. The pose checks use the saved model and compare all transformed cube corners. These are offline results. Live Blockbench playback and the independent W2 art review remain unverified.
