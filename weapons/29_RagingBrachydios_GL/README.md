# 29 · Lightbreak Gunlance

Raging Brachydios · Monster Hunter World: Iceborne · W2

[Blockbench project](Model/RagingBrachydios_GL.bbmodel) · [Showcase](Preview/showcase_sheet.png) · [Motion strip](Preview/morph_strip.png) · [Material channels](Preview/pbr_channels_sheet.png) · [De-AI audit](Preview/deai_metrics.json)

![Lightbreak Gunlance in guard with its pointed diamond shield](Preview/pbr_hero.png)

## Playback

Open the Free project in Blockbench. In Animate, enable **Play Flipbook Textures in Animation** to follow the current clip. Stop independent texture playback before scrubbing. The gunlance points along +X in Edit. The shield faces +Z, with its transverse grip and two buckled cuffs on −Z.

| Clip | Frames at 24 fps | Motion |
|---|---|---|
| `idle_guard` | 0–36 | The grip rises on the breath, with a slight delay at the shield. The slime stays dark ochre. |
| `break_action_reload` | 0–37 | The hinge reaches 42° at F13. The cylinder advances 60° by F21. The receiver snaps shut at F28 and seats at F30. |
| `wyrmstake_thrust` | 0–54 | Brace, surge along the bore and hold the crimson spike at +6.5 BB from F44 to F46. The piston seats at F52. |
| `wyverns_fire` | 0–96 | The first pulse primes the chamber. Four aft plates open 34° and four forward plates open 21°. White-gold heat peaks at F72–76. Recoil crests at F75 and the last shutters close at F89. |
| `sheathed_carry` | 0–36 | Swing the gun behind the shield, hold the tucked pose around F18, then draw back into guard. |

All five clips share one guard pose at both ends. Guard and carry loop. The other three actions play once. The six-station index resets its local angle in one step under the closed receiver at the lock impact. This keeps the visible turn one-way. The reload and thrust rows on the motion strip follow the firing hand to isolate the mechanism travel.

## Materials and timing

The [approved W1 silhouette](Preview/w1_silhouette_sheet.png) scored 9.7/10. W2 keeps the original 427 cubes, 26 bones, pivots and outliner. Long splits in the obsidian plates catch a dark emerald and cold olive sheen. Raised crust surrounds recessed gas pockets on the shield, swept guards, barrel and spike. The pistol grip, crossbar, pad and both straps use matte charred leather with dark iron hardware.

The 800 × 800 atlas uses 4 px/BB rounded to whole texels and 2 px of edge extension on every side. The [albedo](Textures/albedo.png) and [idle emission](Textures/emissive.png) are sRGB. The [OpenGL +Y normal](Textures/normal.png) comes from each face’s [height](Textures/height.png). [MER](Textures/mer.png) packs [metallic](Textures/metallic.png), the maximum RGB component of idle emission, and [roughness](Textures/roughness.png).

The [emission strip](Textures/emissive_anim.png) contains eight RGB pages in vertical order. The embedded slime material pairs its animated colour and masked fullbright alpha with matching normal, height and MER pages. Only the raised live paste emits. The dark pits, chitin, metal and leather stay unlit throughout.

For external playback, read `flipbook.frame_order` in [weapon.json](weapon.json). At clip frame `f`, select entry `floor(f × 10 / 24) mod 40` from that array. Its value is the zero-based page. Reset the clock on each clip. The three key samples are page 0 for guard, page 3 at thrust F44 and page 7 at fire F72. The first 16 ticks hold idle so reload and carry never flash. The three temperature studies on the material sheet hold the camera and both display angles fixed.

## Verification and rebuild

The supplied audit checked 2,562 UV faces and 195,482 unpadded texels. Minimum determinant is 1 px². Overall quiet coverage is 73.6881%, with 55.0% or better on every face including slime. UV overlaps, checkerboards, orphan pixels and emission leaks measured zero. All 25 clip joins and both loop seams measured 0.0 BB. No scale tracks or meshes are present.

Run `/usr/bin/python3 Source/build_raging_brachy_gl_v3.py` on the authoring Mac, or use Python 3 with NumPy and Pillow. The builder reads the [W1 project](Model/RagingBrachydios_GL_W1.bbmodel) and the supplied Python modules in `_inputs/`. Use `--export` to rebuild the project, maps, metrics and documentation, or `--preview` to regenerate the four PNG proofs from saved files. The Python previewers reload the project and sample its poses. Live Blockbench playback and a W2 art review remain unverified.
