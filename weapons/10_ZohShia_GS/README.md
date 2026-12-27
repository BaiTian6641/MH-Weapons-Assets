# 10 · Blazing Orian · V3.5

[Open the Blockbench model](Model/ZohShia_GS.bbmodel) · [Identical V2 filename](Model/ZohShia_GS_V2.bbmodel) · [Charged portrait](Preview/pbr_hero.png) · [Six studio views](Preview/showcase_sheet.png) · [Charge and release](Preview/morph_strip.png) · [Material channels](Preview/pbr_channels_sheet.png) · [Audit](Preview/deai_metrics.json)

## Playback

Open the model in Blockbench Free, switch to Animate and enable **Play Flipbook Textures in Animation**. The model embeds both material groups. The four combat clips play in the order below. The back-carry clip is a separate loop.

| Clip | Frames at 24 fps | What to look for |
| --- | --- | --- |
| `dormant_idle` | 0–96 | The grip rocks slightly. The shell stays folded around the pulsing stone. |
| `charge_level1_to_level3` | 0–58 | The lowest feather moves first. Each of the next eight follows one frame later. Check the three catches at frames 19, 38 and 58. |
| `level3_charged_loop` | 0–96 | The nine vanes breathe and tremble over five cycles of the Wylk current. |
| `tcs_slash_and_retract` | 0–39 | The grip winds back, then drives the edge into contact at frame 12. The shell snaps shut during recovery. |
| `sheathed_back` | 0–96 | The pommel sits above the shoulder and the folded blade points down across the back. Both wind controls have zero scale. |

V3.5 retains all five V3 animation clips and the nine feather pivots from the [W1 sculpt](Model/ZohShia_GS_W1.bbmodel). The porcelain rails now cross over recessed obsidian. Short bridges move with their feathers while the fixed weave stays seated. Each outer feather ends in two angled facets. Two buried guard blocks form the brief four-point reflection at impact and return to their original locations. Their scale reaches zero before they travel between the guard and the edge.

## Surface and light

A single drawing in blade coordinates carries cobalt, violet and ice-white veins across the exposed facets. The current starts at Y 3.85 BB. Its upper limit rose from Y 23.35 to 26.275 BB, extending the painted run by 15%. A silver-blue crest continues behind the ivory crossings. The eight-frame pulse runs at 10 fps while the staggered opening exposes more of the drawing at each catch.

The alabaster shadows use distances sampled on the new geometry in both endpoint poses. The painter preserves sharp shadows at fixed crossings and softens shadows from sliding feathers. The guard has cool cut edges, an obsidian socket and a nested Wylk pupil. Only the two grip ferrules use tarnished gold.

| Asset | Sampling |
| --- | --- |
| [Albedo](Textures/albedo.png) and [emission](Textures/emissive.png) | sRGB, 768 × 768, nearest sampling |
| [Normal](Textures/normal.png) and [height](Textures/height.png) | Tangent-space +Y and linear relief centered at 128. The diagnostic sheet expands height contrast 14×. |
| [Roughness](Textures/roughness.png) and [metallic](Textures/metallic.png) | Linear scalar maps |
| [MER](Textures/mer.png) | Red stores metallic, green stores peak RGB emission and blue stores roughness. |
| [Animated RGB emission](Textures/emissive_anim.png) | Eight 320 × 320 frames stacked vertically at 100 ms per frame |

For external playback, use the base maps and replace the upper-left 320 × 320 region of the emission map with the current frame. Keep the static albedo for GGX shading. Blockbench uses the matching animated colour, normal, height and MER strips. Its emissive colour strip uses alpha 32 for light and opaque alpha for the surrounding stone.

## Checks and rebuild

The [audit](Preview/deai_metrics.json) checks the saved model, both release files and the reloaded maps. The sword has 424 cubes and no meshes. The smallest dimension is 0.268 BB. All 2,544 faces have independent positive UVs at 4 px per BB, rounded to at least two pixels per axis with two pixels of edge padding. Seven loop and transition checks measured 0.0 BB maximum displacement. The supplied offline renderers produced the four previews. Live editor playback remains unverified.

Run `/usr/bin/python3 -B Source/build_zohshia_gs_v3.py` from this folder on the project Mac. The [builder](Source/build_zohshia_gs_v3.py) uses Python 3, NumPy, Pillow, the supplied modules in `_inputs/` and the macOS studio fonts. It writes the same V3.5 payload under both release filenames and regenerates the maps, previews and audit.
