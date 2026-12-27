# 06B · Safi’s Shattercrusher · 冥赤龙觉醒大锤

[Blockbench model](Model/Safijiiva_Hammer.bbmodel) · [Compatibility copy](Model/Safijiiva_Hammer_V2.bbmodel) · [Portrait](Preview/pbr_hero.png) · [Showcase](Preview/showcase_sheet.png) · [Transformation](Preview/morph_strip.png) · [Six channels](Preview/pbr_channels_sheet.png) · [Audit](Preview/deai_metrics.json)

The two final files contain identical V3 data. Open either in Blockbench Free. Edit mode shows the awakened hammer. In Animate mode, select `dormant_idle` at frame 0 for the sealed pose. The grip origin sits between the hands. The head is above it along +Y, the bronze striking face points toward −X, and the eyes face ±Z.

## Sculpt and motion

The [silhouette study](Preview/w1_silhouette_sheet.png) and [clay model](Model/Safijiiva_Hammer_W1.bbmodel) show the assembly before paint. Each side has a recessed amber eye, two folding lids, a separate black slit and curved talons rising from the collar. Seven pairs of overlapping crown plates open in sequence over the veins. The haft bends through six vertebrae above twelve charred hide wraps.

All five clips run at 24 fps. Frame numbers start at zero.

| Clip | Duration | Motion |
| --- | ---: | --- |
| `dormant_idle` | 4 s | Sealed idle loop with a slight sway |
| `awaken_charge` | 2 s | The crown parts from the striking end and the lids fold back |
| `awakened_idle_blink` | 4 s | The scales breathe and both eyes blink shut at frames 50–52 |
| `big_bang_impact_surge` | 2 s | Windup, pupil contraction, contact at frame 26, flare and recoil |
| `seal_dormant` | 2 s | The lids meet and the plates settle over the retracted veins |

Both idle clips loop. The three actions hold their last pose. Charge ends in the open pose shared by the awakened loop, impact and start of sealing. Impact returns to that same pose.

## Materials

The [texture set](Textures/) contains six 1024 × 1024 maps. Albedo and RGB emission use sRGB. The tangent normal uses +Y. Height is centered on 128. Roughness and metallic are linear. The [MER map](Textures/mer.png) packs metallic, maximum RGB emission and roughness into red, green and blue respectively. The channel sheet amplifies height contrast 15× for inspection.

The [emission flipbook](Textures/emissive_anim.png) stacks eight 1024 × 1024 frames vertically at 10 fps. Frame 0 matches [static emission](Textures/emissive.png). The model embeds the living material as a 256 × 256 crop from the same UV origin in each frame. Its animated color strip uses Blockbench emissive alpha 32 on luminous texels. Its MER strip carries the matching intensity. Both the pupil geometry and the central backing pigment are non-emissive.

The body uses 4 px/BB and the iris and veins use 8 px/BB. Each face has its own UV island with at least two pixels of edge extrusion. The grip averages 0.858 roughness and has zero metallic. The previous `hammer_eye_strip.png`, `hammer_veins_strip.png` and `before_vs_after.png` are historical V2 files.

## Rebuild

Run the [V3 generator](Source/build_safijiiva_hammer_v3.py) with NumPy, Pillow and the supplied `_inputs` directory. The optional first command rebuilds the clay study. The second regenerates both final projects, textures, four previews and the audit. The old V2 generator writes some of the same paths.

```sh
python3 Source/build_safijiiva_hammer_v3.py --clay
python3 Source/build_safijiiva_hammer_v3.py
```

## Verification

The builder reloads the PNGs and runs `audit_deai_textures()` on all face islands and the assembled atlas. It reopens the exported project with [the Blockbench previewer](_inputs/preview_bbmodel_fast.py) and uses [the GGX renderer](_inputs/preview_pbr.py) for projection, shadows and shading.

| Offline check | Result |
| --- | ---: |
| Cubes / meshes / groups | 423 / 0 / 54 |
| Smallest local dimension | 0.32 BB |
| Face islands / overlaps including padding | 2,538 / 0 |
| Checkerboards / unpadded orphan pixels / emission leaks | 0 / 0 / 0 |
| Lowest quiet area on any audited non-emissive face | 56.078% |
| Visible dormant emission across 12 views | 0 pixels |
| Visible iris at the closed blink across 12 views | 0 pixels |
| Maximum world-space corner error over 13 clip joins | 0.0 BB |

All 16 luminous faces retract into solid opaque cubes. The audit places the four corners of each luminous face inside a single enclosing cube in the dormant pose, with at least 0.349 BB of cover. A cube is convex, so this also covers the interior of each face. The dormant motion moves the assembly as one unit.

The previews sample the flipbook using local clip time. Blockbench and external engines can advance textures on an independent clock. The join measurements cover geometry. Live editor playback and an independent Gemini Neon score remain unverified.
