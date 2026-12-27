# 30 · Black Fatalis Blade

Fatalis · Great Sword · Monster Hunter World: Iceborne

[Blockbench model](Model/Fatalis_GS.bbmodel) · [Showcase](Preview/showcase_sheet.png) · [Motion](Preview/morph_strip.png) · [Channels](Preview/pbr_channels_sheet.png) · [Audit](Preview/deai_metrics.json)

![Awakened Black Fatalis Blade](Preview/pbr_hero.png)

## Playback

**For synchronized eye playback, turn off Play Flipbook Textures in Animation in Blockbench’s Preview settings.** Stop independent texture playback and play one clip at a time in Animate. The global flipbook clock overrides clip timing when enabled, so its fallback holds the cold page.

The grip centre is the root. The unposed blade extends along +Y with the spine toward −Z. Look from +X for the shoulder and overhead cut.

| Clip | Frames at 24 fps | Action |
|---|---|---|
| `sheathed_back` | 0–48 | Loop on the diagonal back carry with the socket empty. |
| `unsheathe_shoulder` | 0–40 | Lift clear, turn the edge up and settle the blade behind the hand. |
| `idle_dormant` | 0–64 | Loop on a slight rise and fall at the shoulder. |
| `charge_lv1_to_lv3` | 0–72 | Brace through three pulses. The eye descends, both lids peel back and the pupil contracts. Hold F72 for full charge. |
| `true_charged_slash` | 0–84 | Release from F72 of charge. Pass overhead at F9, hit at F14, recoil at F18 and slam again at F21. The lids close by F54 before the return to shoulder. |

Draw ends at the shared idle and charge start. Slash ends there too. The [W1 project](Model/Fatalis_GS_W1.bbmodel) and [9.8/10 silhouette study](Preview/w1_silhouette_sheet.png) remain separate. W2 retains all 415 cubes, 16 bones, pivots and parent links, including the oval opening, nine dorsal spines and 10.70 BB grip.

## Surface and emission

The official render guided the dark scale flats and worn, smoked iron edge. Ash bone surrounds the crimson grip. The shoulder profile guided the nearly level, edge-up rest. The guard stays open beneath the awakened eye. The physical pupil is a fixed black slit. Painted shadows around it narrow on successive iris pages, without scaling the rig.

The 704 × 704 atlas uses 4 px/BB rounded to whole texels and 2 px of replicated padding on each edge. [Albedo](Textures/albedo.png) and [emission](Textures/emissive.png) use sRGB. [Height](Textures/height.png) supplies the [OpenGL +Y normals](Textures/normal.png). [MER](Textures/mer.png) stores [metallic](Textures/metallic.png), maximum cold emission and [roughness](Textures/roughness.png) in RGB.

The static emission map and page zero are black. The [vertical RGB strip](Textures/emissive_anim.png) holds eight emission pages. Pages 1–6 illuminate only the eye. Page 7 adds a few hairline embers beneath the dorsal hooks during the peak hold, including the first three frames of the slash before release. Nothing glows along the cutting edge.

The embedded animated material combines the underlying colour with fullbright alpha on hot texels and matching MER, height and normal pages. Each clip's MoLang blend expression sets `variable.fatalis_page` and returns unit weight. The project's `preview.texture_frame` reads that page. For an external player, index the clip's `flipbook.frame_order` in [weapon.json](weapon.json) at `floor(seconds × 10)`, resetting time per clip. Sample the corresponding page of the strip with the same UVs. Clamp at the final entry on holds.

## Rebuild and checks

Run `/usr/bin/python3 Source/build_fatalis_gs_v3.py` with Python 3.9+, NumPy and Pillow. Use `--export` for assets, metrics and documentation or `--preview` for the four PNG proofs. The builder reads the W1 model and uses the three supplied Python modules in `_inputs/`. All previews use the CPU rasterizers. No Blender renders were used.

The supplied texture audit measured 2,490 faces, 139,148 unpadded texels and 94.9342% quiet coverage, with a 55.0% minimum per face. UV overlap, checkerboard, orphan and emission leak counts are zero. The minimum UV determinant is 3 px². Reloaded vertices agree exactly at seven clip joins and two loop seams. There are no scale tracks. Live Blockbench playback and the W2 art review remain unverified.
