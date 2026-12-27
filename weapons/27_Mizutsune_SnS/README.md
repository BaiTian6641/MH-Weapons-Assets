# 27 · Kurenawi Ougi / 泡狐龙片手剑

Mizutsune · Sword & Shield · W2 · Blockbench 5 Free

[Open the model](Model/Mizutsune_SnS.bbmodel) · [Watch the sequence](Preview/ceremony.webp) · [Showcase](Preview/showcase_sheet.png) · [Motion strip](Preview/morph_strip.png) · [PBR channels](Preview/pbr_channels_sheet.png) · [Audit](Preview/deai_metrics.json)

![The open mulberry fan with a pearl prayer bracelet](Preview/pbr_hero.png)

## Playback

Edit mode shows the open fan. In Animate, play these clips in order at 24 fps. The idle and dance loop. Each of the other clips holds its final pose.

| Clip | Frames | Action |
|---|---|---|
| `folded_slash_idle` | 0–96 | Hold the curved blade on a slow breath. |
| `fan_unfold_flourish` | 0–56 | Draw back, open from the center to 144° at F36 and settle. |
| `ceremonial_fan_dance` | 0–144 | Lead with the wrist through two sweeps and return to full spread. |
| `guard_bracelet_ward` | 0–64 | Lift the bracelet forward, brace at F21–28 and recover. |
| `fan_fold_sheathe` | 0–56 | Gather the pleats to 0° at F39 and return to the idle grip. |

Each cord follows its attachment point. The knot and skirt trail the cord under gravity. The joint angles are baked at 24 fps. No simulation or scale tracks are needed for playback.

The [W1 project](Model/Mizutsune_SnS_W1.bbmodel) and [silhouette](Preview/w1_silhouette_sheet.png) received 9.7/10. The final rig retains all 418 cubes, 66 bones, pivots and parent links. The 17 ribs open in order from center to edge. The ivory roots and scallops meet in overlapping layers, and the covered leaves nest inside the folded blade. The audit checks rib order and joins. It does not certify physical separation of those overlapping solids. The hero shows dance frame 72 with the bracelet repositioned as a separate prop at the same scale.

## Finish

The cloud washes follow the arc in [the open-fan reference](_inputs/refs/01_fan_open.png). Each pleat carries its own valley shadow. A cool reflected edge runs across the wet fin tips. The eleven beads share lavender contact shadows along the string. The [blade reference](_inputs/refs/02_blade_and_bracelet.png) guides the hanging direction of the tassels.

| Surface | Metallic | Roughness |
|---|---:|---:|
| Mulberry washi | 0.000 | 0.745–0.824 |
| Satin fins and hem | 0.000 | 0.443–0.522 |
| Ivory and sakura pearl | 0.051–0.075 | 0.369–0.435 |
| Imperial gold | 0.855–0.914 | 0.259–0.329 |
| Woven crimson silk | 0.000 | 0.839–0.894 |
| Plum lacquer | 0.000 | 0.416–0.486 |

[Albedo](Textures/albedo.png) and [emission](Textures/emissive.png) are sRGB. The [OpenGL +Y normals](Textures/normal.png) come from the [height map](Textures/height.png) inside each face. [MER](Textures/mer.png) packs [metallic](Textures/metallic.png), emission intensity and [roughness](Textures/roughness.png) into R, G and B. The model embeds base colour, normals, height and MER.

### One-shot shimmer

The embedded material and the static emission map stay dark. The [eight-frame RGB strip](Textures/emissive_anim.png) is a separate additive cue. The Blockbench timeline marks its start, peak and end. The [animated preview](Preview/ceremony.webp) applies it in sync. Native material playback stays unlit by emission throughout.

For a runtime material, sample tile `frame − 34` from top to bottom on frames 34–41 of `fan_unfold_flourish` only. Each tile uses the same 640 × 640 UV space. Use black at every other time. The ends are black and the peak at F38 covers 204 texels on the diamond pin and sakura crest. [weapon.json](weapon.json) records the timing.

## Verification and rebuild

The saved project and PNGs were checked with the supplied Python tools. The 2,508 face islands use 4 px/BB with 2 px of edge extension and a further 2 px of clearance. The minimum UV determinant is 1. The audit found 0 overlaps, 0 checkerboards, 0 in-face orphan pixels and 0 emission leaks. The quiet zone covers 84.99% overall and at least 55.00% on every face. Maximum corner displacement at clip joins is 0.0 BB. Loop channel error is 0.0. Live editor playback and W2 art review remain unverified.

Run `/usr/bin/python3 -B Source/build_mizutsune_sns_v3.py` from this directory with NumPy and Pillow. The [builder](Source/build_mizutsune_sns_v3.py) reads W1 and uses `_inputs/deai_mc_tex.py`, `_inputs/preview_pbr.py` and `_inputs/preview_bbmodel_fast.py`. Add `--motion` to regenerate the animated WebP with a WebP-enabled Pillow build. Use `--preview` to refresh just the four PNG plates from an existing export.
