# 31 · Dark Claw “Demise”

Alatreon · Long Sword · Monster Hunter World: Iceborne

[Blockbench project](Model/Alatreon_LS.bbmodel) · [Showcase](Preview/showcase_sheet.png) · [Motion](Preview/morph_strip.png) · [Channels](Preview/pbr_channels_sheet.png) · [Audit](Preview/deai_metrics.json)

![Drawn scythe in cold studio light](Preview/pbr_hero.png)

## Playback

In Blockbench, **turn off Play Flipbook Textures in Animation** in Preview settings and stop independent texture playback. Play one clip at a time in Animate. The global texture clock overrides clip-specific cues, so the standalone texture order holds page zero.

| Clip | Frames at 24 fps | Action |
|---|---|---|
| `sheathed_carry` | 0–64 | Loop with the crescent seated over the edge. |
| `iaijutsu_draw` | 0–36 | Brace, lift the hook through the open back and move the cover to the off hand. |
| `combat_idle` | 0–56 | Loop at the ready with the cover held away from the blade. |
| `spirit_reaper_slash` | 0–48 | Load, raise the scythe overhead, sweep through F24 and recover to ready. |
| `sheathe_return` | 0–44 | Align the point and throat at F28, seat the edge and settle into carry. |

The grip is at the origin. Look from +X toward the model with +Z up for the broadside. The [approved W1 project](Model/Alatreon_LS_W1.bbmodel) and [9.8/10 silhouette sheet](Preview/w1_silhouette_sheet.png) remain separate. The 417 cubes, ten primary talons, 14 bones, pivots and parent links match W1. The hero isolates the drawn weapon. The motion sheet shows both rigid assemblies.

## Dragon spirit

Two timeline markers divide the slash. `spirit_crimson_surge` starts at 0.3 s and `spirit_helmbreaker` at 0.9 s. At 1.6 s the channel goes dark. Only the east and west recesses on `ember_2` through `ember_8` receive light. The tip, scale ridges, grip and scabbard stay cold. The project contains no particles.

The [eight-page RGB strip](Textures/emissive_anim.png) runs at 10 fps with a cold first page. Each clip sets `variable.hamon` in its unit-weight MoLang expression. The project reads it through `preview.texture_frame`. The moving material carries synchronized colour, normal, height and MER pages. Fullbright alpha 32 applies only to lit pixels.

For external playback, read the clip's `flipbook.frame_order` in [weapon.json](weapon.json) at `floor(clip_seconds * 10)`, clamping to the final entry. Use the same UVs and add the selected page index times 704 to the pixel row.

## Materials

The [official render](_inputs/refs/01_official_render.png) guided the charcoal-indigo scales, cool bevels and ash-taupe wrap. The [in-game view](_inputs/refs/02_ingame_war_scythe.png) guided the short oblique glints across the smoked steel. The limited ramps use the supplied De-AI brushes, with separate relief strokes for the overlapping scales, cloth creases and recessed hamon.

| Surface | Roughness | Metallic |
|---|---|---|
| Volcanic obsidian | 0.341–0.478 | 0.153–0.318 |
| Reverse scales | 0.341–0.478 | 0.153–0.318 |
| Smoked Damascus | 0.231–0.318 | 0.863–0.933 |
| Ash linen | 0.855–0.918 | 0 |

[Albedo](Textures/albedo.png) and [emission](Textures/emissive.png) are sRGB. [Height](Textures/height.png) drives the [OpenGL +Y normals](Textures/normal.png). [MER](Textures/mer.png) packs [metallic](Textures/metallic.png), maximum cold emission and [roughness](Textures/roughness.png) in RGB order.

## Rebuild and checks

Run `/usr/bin/python3 Source/build_alatreon_ls_v3.py` with NumPy and Pillow. Use `--export` for the project, textures, audit and documentation, or `--preview` for the four preview PNGs. The [builder](Source/build_alatreon_ls_v3.py) reads the approved model directly. Both preview renderers are the supplied Python tools. No Blender rendering is involved.

The 704 × 704 atlas uses 4 px/BB rounded to whole texels and 2 px replicated padding per face. The audit covers 2,502 faces and 125,560 unpadded texels. Quiet coverage is 81.156% overall with a 55.0% minimum per face. The minimum UV determinant is 2 px². UV overlaps, checkerboards, orphans, cold emission pixels and emission leaks all measure zero.

Reloaded vertices agree exactly at nine clip joins and both loop seams. There are no scale tracks. Scabbard clearance was reviewed visually with the fitted W1 overlap intact. Live Blockbench playback and the W2 art review remain unverified.
