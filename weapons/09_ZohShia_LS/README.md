# 09 · Blazing Rafel · 炽光太刀拉斐尔 · V3.5

[Blockbench model](Model/ZohShia_LS.bbmodel) · [Identical V2 filename](Model/ZohShia_LS_V2.bbmodel) · [4K studio pair](Preview/pbr_hero.png) · [Showcase](Preview/showcase_sheet.png) · [Draw and return](Preview/morph_strip.png) · [PBR channels](Preview/pbr_channels_sheet.png) · [Audit](Preview/deai_metrics.json)

The [studio image](Preview/pbr_hero.png) pairs the sheathed sword with the same sword at frame 65 of Spirit Red. Each project file contains a single **425-cube** sword. Both filenames carry identical bytes.

The [W1.1 file](Model/ZohShia_LS_W1.bbmodel) supplies the curved blade, grip, spire and animation pivots. V3.5 widens the six turns of the cocoon at the guard and tapers them along the blade. The ribbons use 132 cubes. Another 28 form four forked tails, each attached to its parent turn. All of them retract into the weapon in the drawn pose.

The [draw close-up](_inputs/refs/gimmick_02_step_1907_shot_2_ls_draw_seq_a.png) and [drawn profile](_inputs/refs/gimmick_04_step_1907_shot_4_ls_draw_seq_c.png) guided the five feather ribs above the solid crescent. The smallest dimension on the kissaki is 0.2745 BB. Two crossing porcelain vines curl around six violet crystal wells.

## Playback in Blockbench

Open either project file in Animate mode. Enable **Play Flipbook Textures in Animation** to follow the material cues on the timeline. Play one clip at a time from its start. For a quick review, scrub `spirit_iai_loop` to frame **47** for the backlit cocoon and **65** for the ignited cutting edge.

| Clip at 24 fps | Duration | Motion |
| --- | --- | --- |
| `sheathed_spiral_idle` | 36 frames · 1.50 s | A slight roll and a traveling change in radius make the cocoon breathe. |
| `unsheathe_collapse` | 32 frames · 1.33 s | The two strands draw inward from grip to tip. The ribbons flatten along the blade before contracting into it. |
| `spirit_iai_loop` | 96 frames · 4.00 s | The drawn sword lowers, the shell unfurls, and rose light gathers inside it. The cut starts at frame 55. The blade cools as it returns to the drawn pose. |
| `sheathe_bloom` | 32 frames · 1.33 s | The tip opens first. The remaining turns follow toward the grip. |

The idle and Iai clips loop. The two transitions hold their final pose. Frame numbers start at zero. The [motion strip](Preview/morph_strip.png) follows the grip to make the changing silhouette easy to compare.

The [sheathed silhouette](_inputs/refs/01_sheathed_helix_scabbard.png), [draw sequence](_inputs/refs/gimmick_03_step_1907_shot_3_ls_draw_seq_b.png), [Iai stance](_inputs/refs/gimmick_06_step_257_shot_1_ls_iai_frame1.png), [cool crystal wells](_inputs/refs/gimmick_09_step_265_shot_1_ls_late_1.png) and [ignited blade](_inputs/refs/gimmick_10_step_265_shot_3_ls_late_3.png) guided the animation and paint. The stagger, easing and slash timing are interpretations of the supplied stills.

## Paint and lighting

The ribbon engraving follows the turns in pointed arches, forked leaves and raised ivory margins. Cool lavender shading and warm inner light suggest translucent porcelain on opaque faces. Each crystal has its own pixel pattern in a recessed obsidian seat. During Iai the light moves from the core through the inner folds and into the blade fissure and bevel.

The [texture folder](Textures/) contains the cool **656 × 656** atlas and matching **656 × 7872** strips with 12 stacked material frames. Each face has its own UV island at 4 px per deployed BB unit, rounded to whole pixels with a two-pixel minimum and two pixels of extruded padding.

| Files | Use |
| --- | --- |
| `albedo.png`, `emissive.png` | sRGB color and emitted light |
| `normal.png`, `height.png` | Tangent-space +Y normals and linear relief centered at 128 |
| `roughness.png`, `metallic.png`, `mer.png` | Linear surface maps. MER packs metallic in red, peak emission in green and roughness in blue. |
| `spirit_*.png` | The seven aligned strips. Blockbench embeds the color, normal, height and MER strips as one material. |
| `emissive_anim.png` | Full-color emission strip for external use. Read RGB for light intensity. Alpha is 32 on lit texels and zero elsewhere. |

The custom 96-frame texture order holds the cool atlas through frame 37, keeping the shorter clips cool. It reaches the warmest cocoon state at frame 45, peaks on the blade at frame 61 and returns to cool at frame 90. For an external player, use `texture.frame_order` in the [metrics](Preview/deai_metrics.json) with the clip-local frame number. The offline GGX previews add studio light and soft bloom. The channel sheet shows raw emission and amplifies relief contrast by 14×.

## Build and checks

Keep the W1.1 file and `_inputs` in place. From this directory, run the [release builder](Source/build_zohshia_ls.py) with NumPy, Pillow and the macOS fonts used for the sheets.

```sh
/usr/bin/python3 -B Source/build_zohshia_ls.py
```

The builder checked both files for byte equality and measured the cube corners across seven animation joins. The maximum difference was **0.0 BB**. The 2,550 positive-area UV islands had zero overlaps. The texture audit covered 30,600 face samples across 12 material frames with zero checkerboards, orphan pixels or unauthorized emission. A separate visibility check found no ribbon or tail pixels in the drawn view from the front, back, above, below or a three-quarter angle.

All four previews were inspected with the project’s offline renderer. Live Blockbench playback remains unverified.
