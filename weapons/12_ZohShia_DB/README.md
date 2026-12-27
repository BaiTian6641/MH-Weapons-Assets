# 12 · Blazing Liel / 炽光双剑耶利亚 · V3.5

[Blockbench project](Model/ZohShia_DB.bbmodel) · [Demon Mode portrait](Preview/pbr_hero.png) · [Studio sheet](Preview/showcase_sheet.png) · [Draw and ignition](Preview/morph_strip.png) · [Material channels](Preview/pbr_channels_sheet.png) · [Audit](Preview/deai_metrics.json)

## Playback

Open the project in Blockbench Free. In Animate, enable **Play Flipbook Textures in Animation** and play one clip at a time. Use the first frame of `dual_wield_idle` to inspect the dormant pair. The model embeds both material groups.

| Clip | Frames at 24 fps | Motion |
| --- | --- | --- |
| `combined_sheathed` | 0–48, loop | The folded quillons and spurs close around the nested lance. |
| `unsheathe_split` | 0–60, hold | The blades draw apart on the same axis through frame 22. The two grips separate, the quillons open and the basket flexes. |
| `dual_wield_idle` | 0–96, loop | The two grips shift in opposite directions. The lilac facets breathe under the ivory guards. |
| `demon_mode_ignite` | 0–20, hold | The guard eyes light first. The two currents advance from the sockets towards the tips. |
| `demon_mode_loop` | 0–96, loop | Five cycles of frost and crimson play in four seconds. |

## Geometry and materials

The 409-cube project keeps 331 cubes from the [approved W1 model](Model/ZohShia_DB_W1.bbmodel) unchanged. The lower 28 helix links now cross over two diamond openings. Another 46 cubes form the swept ivory edges, wing returns and pale crystal facets. The lattice reaches 5.59 BB across and joins the original upper helix. The lance measures 43.59 BB and the stiletto 31.32 BB. Their cores overlap intentionally in back carry. The studio camera turns the combined weapon point-down. The motion sheet keeps +Y upright.

The stiletto carries a single branching fracture on each side. A 152-pixel drawing follows the three widths of the blade at 8 px per BB. The narrow branches cool to deep crimson while the wider pockets pulse through ember orange to white. The inset below panel 05 shows the full vein. Four extra cubes supply the middle and tip sections on both sides. All twelve light controls have zero scale in the first three clips.

The [texture folder](Textures/) contains the 640 × 640 atlas and matching eight-frame vertical strips. Base surfaces use 4 px per BB, rounded to at least two texels per axis with 2 px edge padding. The luminous faces use custom UVs for their extended dimensions. Only the grip ferrules use tarnished gold.

| Maps | Usage |
| --- | --- |
| [Albedo](Textures/albedo.png) and [emission](Textures/emissive.png) | sRGB, nearest sampling |
| [Normal](Textures/normal.png) and [height](Textures/height.png) | Tangent-space +Y and linear relief around 128. The channel sheet expands height contrast 16×. |
| [Roughness](Textures/roughness.png) and [metallic](Textures/metallic.png) | Linear scalar channels |
| [MER](Textures/mer.png) | Red stores metallic, green stores peak RGB emission, blue stores roughness. |
| [Animated emission](Textures/emissive_anim.png) | Eight 192 × 192 frames, 100 ms each, stacked from the top |

For external GGX playback, use the static albedo and sample the current RGB emission frame in the upper-left 192 × 192 region of the atlas. Blockbench uses the matching animated colour, normal, height and MER textures. The animated colour uses alpha 32 for luminous texels and 255 for shaded ones.

## Verification and rebuild

The [audit](Preview/deai_metrics.json) covers all 2,454 UV islands and the reloaded PNGs. It found zero overlaps, checkerboards, orphan pixels or emission outside the light inlays. Seven clip joins and loop boundaries measured 0.0 BB maximum vertex displacement. Outside the lattice, the front, rear and edge silhouettes of both starting poses matched W1 at 640 × 1152. The blade and wing keyframes match the [archived V3 model](Model/ZohShia_DB_V3.bbmodel). All checks used the supplied offline renderers. Live editor playback remains unverified.

Run `/usr/bin/python3 -B Source/build_zohshia_db_v3.py` from this directory on the project Mac. The [builder](Source/build_zohshia_db_v3.py) uses NumPy, Pillow, the modules in `_inputs/` and the macOS studio fonts. It regenerates the V3.5 project, textures, previews and metrics. The [earlier V2 model](Model/ZohShia_DB_V2.bbmodel) retains its embedded textures.
