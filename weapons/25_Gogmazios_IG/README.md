# 25 · Limbo Llor · V3.1

[Open the Fire Blast model](Model/Gogmazios_IG.bbmodel) · [Showcase](Preview/showcase_sheet.png) · [Motion](Preview/morph_strip.png) · [Elements](Preview/element_variants_sheet.png) · [Channels](Preview/pbr_channels_sheet.png) · [Metrics](Preview/deai_metrics.json)

![Limbo Llor and perched scarab](Preview/pbr_hero.png)

## Playback

Open the standalone Blockbench Free project in Animate. The glaive, left wrist cuff and Kinsect have separate roots. The cuff stays at the perch as the Kinsect leaves. The edit pose is drawn and the five clips use 24 fps. Frames below include both endpoints.

| Clip | Frames | Action |
| --- | --- | --- |
| `sheathed_straight_idle` | 0–96 | The straight pole rests diagonally across the back. Only the dim inner rods and vent recesses remain visible. |
| `unsheathe_draw` | 0–39 | The full pole lifts off the shoulder and settles into the combat grip as the cores ignite. |
| `combat_twirl_and_mark` | 0–77 | The thrust leads into a reverse sweep. The nozzle reaches peak extension at F47. |
| `kinsect_launch_harvest` | 0–135 | The cases open, the membrane fans unfold and the wings beat at 6 Hz. The beetle orbits from F52 to F80, lands at F105 and closes its cases by F117. |
| `perched_idle` | 0–96 | The jaws breathe, antennae tilt and the vent openings pulse. |

Play the draw from diagonal carry, then switch between combat, harvest and perched idle at their boundaries. Reverse the draw to stow. Their motion uses rotation and translation only. The emissive animation is an eight-frame vertical strip at 10 fps. The hot sleeves and vent shutters move with the rig, so stowing works independently of the texture clock.

## Finishes

| Element | Blockbench | Eight PNG files |
| --- | --- | --- |
| Fire Blast | [Project](Variants/Gogmazios_IG_fire_blast.bbmodel) | [Textures](Textures/Variants/fire_blast/) |
| Dragon Violet | [Project](Variants/Gogmazios_IG_dragon_violet.bbmodel) | [Textures](Textures/Variants/dragon_violet/) |
| Thunder Gold | [Project](Variants/Gogmazios_IG_thunder_gold.bbmodel) | [Textures](Textures/Variants/thunder_gold/) |
| Ice Cyan | [Project](Variants/Gogmazios_IG_ice_cyan.bbmodel) | [Textures](Textures/Variants/ice_cyan/) |
| Poison Green | [Project](Variants/Gogmazios_IG_poison_green.bbmodel) | [Textures](Textures/Variants/poison_green/) |

The main project and [root texture set](Textures/) duplicate Fire Blast. Dragon Violet uses a lavender core and violet abdominal slits. The five projects share their geometry, UVs, animation tracks and non-emitting pixels. The eye facets are unlit tarnished gold. Emission is restricted to the two core assemblies, nozzle, Kinsect collar and abdomen.

The six channels are sRGB albedo, OpenGL +Y normal, height, metallic, roughness and sRGB emission. [MER](Textures/mer.png) packs metallic, maximum emission and roughness in RGB order. The [emission strip](Textures/emissive_anim.png) uses 640 × 640 frames. The project embeds separate static and animated PBR materials. Smoked veins and a satin response give the flight membranes their appearance on opaque cube faces.

## Construction and verification

The straight pole measures 60.00 BB in every pose. The rig has 409 cubes, 45 bones and zero meshes. The shaft and both chamfers are fixed to the glaive root. The mark pulse travels within the fixed nozzle tip.

The builder measures both shaft axes and their shared center on all 448 frames, including clip endpoints. The maximum bend is 0.0°. Projecting every glaive corner onto the moving shaft axis gives a maximum length change of 0.0 BB.

The supplied face audit covers 2,454 islands at 4 px/BB with two pixels of edge padding and a two-pixel gutter. Quiet coverage is 83.35% overall and at least 55.556% per non-emissive face. The checks found zero UV overlaps, checkerboards, orphan pixels, emission leaks or changed chassis pixels. All 14 tested clip joins have 0.0 BB corner displacement. Six sheathed views per subject exposed no active glow surfaces.

The NumPy previewers produced the renders and animation checks. Visual review covers sampled poses. Live Blockbench playback and independent W2 grading remain unverified.

## Rebuild

Run `/usr/bin/python3 -B Source/build_gogmazios_ig_v3.py` with NumPy, Pillow, the W1 project and the three supplied modules in `_inputs/`. The builder writes the final models, textures, audit, previews and metadata. It leaves W1 intact.
