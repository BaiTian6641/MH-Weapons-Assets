# 21 · Bound Admonition

Gogmazios · Gogma Artian Hammer · Monster Hunter Wilds TU4 · V3

[Open Fire Blast](Model/Gogmazios_Hammer.bbmodel) · [Showcase](Preview/showcase_sheet.png) · [Charge and release](Preview/morph_strip.png) · [Material channels](Preview/pbr_channels_sheet.png) · [All finishes](Preview/element_variants_sheet.png)

![Charged hammer with its three pistons locked](Preview/pbr_hero.png)

## Playback

Open a standalone project in Blockbench Free. In Animate, start with `idle_dormant` and play the clips in table order. Repeat `power_charge_loop` as needed or go directly from charge to release. Enable animated textures for the subtle eight-frame pulse. The rig controls ignition even when texture animation is paused.

| Clip | Frames at 24 fps | Action |
|---|---|---|
| `idle_dormant` | 0–96 | A slow hand movement keeps all three layers of the furnace closed. |
| `charge_lv1_to_lv3` | 0–84 | The rams peak at F19, F43 and F68. Inspect F21, F44 and F84 for the three stages. |
| `power_charge_loop` | 0–48 | The plates and locked pistons breathe under load. |
| `crushing_slam_release` | 0–44 | The hammer pulls back at F13, contacts the ground at F20–22 and rebounds. |
| `cooldown_retract` | 0–40 | The pins seat in reverse order and the shell closes into idle. |

The [approved W1](Model/Gogmazios_Hammer_W1.bbmodel) scored 9.6/10. The outer profile and 22.5 BB shaft carry over. The finished rig adds three piston bones and two bones for twelve recessed core pieces. Hidden rod length maintains contact throughout each stroke. The three light layers withdraw inside the anvil and collapse there while unlit. The timing and impact path are authored interpretations of the supplied stills.

## Standalone finishes

The primary project and root texture set use Fire Blast. All five projects share the same geometry, UVs, rig, animations and dark materials. Only the fissure pigments change. The comparison covers the decoded maps and all eight pulse frames outside the padded light islands.

| Project | Textures | Changed chassis pixels |
|---|---|---:|
| [Fire Blast](Variants/Gogmazios_Hammer_fire_blast.bbmodel) | [Maps](Textures/Variants/fire_blast/) | 0 |
| [Dragon Violet](Variants/Gogmazios_Hammer_dragon_violet.bbmodel) | [Maps](Textures/Variants/dragon_violet/) | 0 |
| [Thunder Gold](Variants/Gogmazios_Hammer_thunder_gold.bbmodel) | [Maps](Textures/Variants/thunder_gold/) | 0 |
| [Ice Cyan](Variants/Gogmazios_Hammer_ice_cyan.bbmodel) | [Maps](Textures/Variants/ice_cyan/) | 0 |
| [Poison Green](Variants/Gogmazios_Hammer_poison_green.bbmodel) | [Maps](Textures/Variants/poison_green/) | 0 |

## Materials and checks

The 800 × 800 atlas has 2,520 unique face rectangles at 4 px/BB, rounded to the nearest whole pixel. Each face has a 2 px edge extension and a further 2 px gap between padded islands. The armor uses carved indigo ridges, oiled iron sockets and a separate slate scale hide. Matte charred leather spirals around the grip. Oxidized gold caps mark the bolt seats.

[Albedo](Textures/albedo.png) and [emission](Textures/emissive.png) use sRGB. The [OpenGL +Y normals](Textures/normal.png) derive from [height](Textures/height.png) within each face. The [packed MER map](Textures/mer.png) stores [metallic](Textures/metallic.png), peak RGB emission, and [roughness](Textures/roughness.png) in that order. The [RGB strip](Textures/emissive_anim.png) cycles at 10 fps. The embedded emissive material carries Blockbench fullbright alpha on lit texels and a synchronized MER strip.

[Offline metrics](Preview/deai_metrics.json) record 420 cubes, 26 bones, zero meshes, zero UV overlaps, zero checkerboards, zero orphan pixels and zero emission leaks. Quiet area is 87.392% overall and at least 55.0% per non-emissive face. All nine tested clip boundaries and loops have 0.0 BB maximum corner displacement. The shortest full-face UV determinant is 1 px².

## Rebuild

Run `/usr/bin/python3 -B Source/build_gogmazios_hammer_v3.py` with NumPy and Pillow. Use `--export` for the projects, maps, metadata and metrics, or `--preview` for the five sheets and stills from existing exports. The [builder](Source/build_gogmazios_hammer_v3.py) reads the W1 file and uses the armory's De-AI painter, fast Blockbench previewer and GGX previewer. The channel proof expands the height range 118–136 for display. The rendered checks use the saved projects. Live editor playback and W2 art review remain unverified.
