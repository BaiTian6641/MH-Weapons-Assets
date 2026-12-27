# Wise Fylos / Icescepter

**33 · Velkhana Insect Glaive and Frost Butterfly Kinsect**  
Monster Hunter World: Iceborne · W2 ready for review

[Blockbench model](Model/Velkhana_IG.bbmodel) · [Play the motion preview](Preview/motion.webp) · [Showcase](Preview/showcase_sheet.png) · [Motion strip](Preview/morph_strip.png) · [Six channels](Preview/pbr_channels_sheet.png) · [Audit](Preview/deai_metrics.json)

![Wise Fylos with a spread-wing Frost Butterfly](Preview/pbr_hero.png)

## Playback

Open the self-contained Free project in Blockbench and select Animate. The edit pose has the Kinsect perched on the left cuff. The three roots are `glaive_root`, `kinsect_root` and `left_wrist_cuff`. All four clips use 24 fps. Frame numbers include both endpoints.

| Clip | Frames | Action |
| --- | --- | --- |
| `sheathed_straight_idle` | 0–96 | Looping 51° back carry with a small wrist lift and a resting wing movement. |
| `unsheathe_draw` | 0–36 | The pole clears the shoulder and levels into the ready pose. |
| `combat_twirl_and_mark` | 0–72 | A full turn and reverse sweep lead to the tail nozzle thrust at F57. |
| `kinsect_flight_harvest` | 0–120 | Release at F8, a complete crown orbit from F32 to F80, touchdown at F111 and folded wings by F117. |

The draw starts in the carry pose. Combat and harvest both start and end ready, so either can follow the draw or repeat. Reverse the draw to stow. The 16-second WebP plays these four clips in order, with brief holds and the reversed draw at the end. It uses simplified lighting and a closer camera during flight. The studio hero stages the pole and F24 butterfly separately to show both silhouettes.

## Materials

The [texture set](Textures/) uses 544 × 544 atlases at 4 px/BB. Each face has two pixels of edge extension, then a two-pixel gap. Use nearest sampling. Albedo and emission are sRGB. Roughness, metallic, height and OpenGL +Y normals are data maps.

The supplied helper includes the frost-crystal palette. The [W2 builder](Source/build_velkhana_ig_v3.py) registers three additional recipes in memory using the same painter and audit. They are `velkhana_ice_glaze`, `velkhana_silver_filigree` and `velkhana_deep_frost`. Recesses beneath the crown and diamond node sample the neighbouring fittings for contact shading. The [Kinsect reference](_inputs/refs/04_frost_kinsect.png) guided the dark vein frames, silver inner fans, glacier-blue scales and pale gold tip markings.

- [MER](Textures/mer.png) packs metallic, peak emission intensity and roughness into RGB.
- [Transmission](Textures/transmission.png) isolates the enamel. The embedded glaze uses inverse transmission as opacity. The studio renderer approximates a single refracting interface at index 1.31. The base albedo stays opaque for the six-map audit.
- [Aurora strip](Textures/emissive_anim.png) has eight vertically stacked 544 × 544 frames at 10 fps. Its clock runs independently of the 24 fps skeletal tracks. The violet pavilion and spire peak one exposure apart from the inner crystal. Only `heart_crystal` emits. The project embeds the animated colour and MER response together with the corresponding normals and heights.

## Verification

The [approved W1 model](Model/Velkhana_IG_W1.bbmodel) supplied the 429 pure cubes, 24 bones, four wing pivots and hierarchy unchanged. The builder compares them with the saved W2 model, then measures aligned shaft stations and projects every weapon corner onto the moving pole axis. Across 328 frame samples the pole measures 63.00 BB, with 0.0° bend and 0.0 BB length change at reporting precision. All eight intended joins have zero channel and corner error. The JSON audit records the unrounded measurements as well.

The face audit covers 2,574 UV islands and 38,256 used texels. It found zero overlaps, checkerboards, orphan pixels or emission leaks. Quiet coverage is 92.40% across non-emissive faces, with a minimum of 60.00% per face. The 2,058 emitting texels exclude padding.

The previews use the exported model and local CPU code. No Blender render was used. The files were checked with the supplied Blockbench reader. Live editor playback and a W2 blind score remain unverified.

## Rebuild

Run `/usr/bin/python3 -B Source/build_velkhana_ig_v3.py` from this folder. The builder needs NumPy, Pillow with animated WebP support, a C++17 compiler, the W1 model, the supplied Python modules in `_inputs/` and [ice_studio.cpp](Source/ice_studio.cpp). The studio uses the armory’s Footfall cube intersection and area-light code with a separate cold lighting setup and enamel shader. Compilation uses a temporary folder. W1 and the supplied inputs remain untouched.
