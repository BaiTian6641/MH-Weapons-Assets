# 19 · Calamitous Angel / 巨戟龙弓 · V3.5

[Fire / Blast model](Model/Gogmazios_Bow.bbmodel) · [Five-element comparison](Preview/element_variants_sheet.png) · [19-second motion preview](Preview/calamitous_angel_24fps.mp4) · [Hero](Preview/pbr_hero.png) · [Studio sheet](Preview/showcase_sheet.png) · [Draw sequence](Preview/morph_strip.png) · [Material channels](Preview/pbr_channels_sheet.png) · [Audit](Preview/deai_metrics.json)

## Gogma Artian finishes

Open any one of the five Blockbench Free projects. The primary model is identical to the Fire / Blast variant. Each project embeds its own maps and the same five 24 fps clips. The eight spike tips and short, one-texel cuts along the inner bevel carry the element. All five bows share the same cold iron, indigo inlays, wrapped grip, quiver and matte ochre vanes.

| Finish | Standalone model | Complete texture pack |
| --- | --- | --- |
| Fire / Blast | [Open model](Model/Variants/Gogmazios_Bow_fire_blast.bbmodel) | [fire_blast](Textures/Variants/fire_blast/) |
| Dragon Violet | [Open model](Model/Variants/Gogmazios_Bow_dragon_violet.bbmodel) | [dragon_violet](Textures/Variants/dragon_violet/) |
| Thunder Gold | [Open model](Model/Variants/Gogmazios_Bow_thunder_gold.bbmodel) | [thunder_gold](Textures/Variants/thunder_gold/) |
| Ice Cyan | [Open model](Model/Variants/Gogmazios_Bow_ice_cyan.bbmodel) | [ice_cyan](Textures/Variants/ice_cyan/) |
| Poison Green | [Open model](Model/Variants/Gogmazios_Bow_poison_green.bbmodel) | [poison_green](Textures/Variants/poison_green/) |

## Playback

Choose **Plugins → Load Plugin from File** and select [calamitous_angel_heat.js](Source/calamitous_angel_heat.js). Reload the file if version 1.0 is installed. Version 1.1 reads the active project's element. Select **Animate** and use Textured or Material view. Without the plug-in all mechanical motion plays with cold surfaces.

To inspect the strongest glow, use `full_draw_charge_loop` or frame 72 of `full_draw_and_release`. The plug-in switches only the viewport textures and restores them on cooldown, a mode change or leaving the project. The saved canvases stay untouched.

| Clip | Frames | Motion |
| --- | --- | --- |
| `sheathed_folded` | 0–72 | Nested carry loop with a separate hip mount. |
| `unfold_and_nock` | 0–84 | The limbs open on staggered pins, the cables straighten, and the hinged sight closes over the seated shaft. |
| `drawn_idle` | 0–72 | Breathing loop with a straight string and a cold rim. |
| `full_draw_and_release` | 0–132 | Pull to F72. Release starts after F75. The shaft leaves the string after F78, the tips are cold by F88, and the next arrow seats at F125. |
| `full_draw_charge_loop` | 0–96 | Aim tremor under load. Enter and leave at F72 of the shot. Four seconds contain five complete heat cycles. |

The [movie](Preview/calamitous_angel_24fps.mp4) plays the clips in sequence, inserting the hold into the shot. Mechanical keys use stepped 24 fps exposures to keep the nock and hooks coincident. Each half of the loaded string keeps its own free length because the arrow sits above the bow centre. The two halves reel in for carrying. The four reserve ends stay in the quiver while the separate projectile enters from below the frame on reload.

## Finish and geometry

Only the 23 existing broadhead cubes changed shape. The new head measures 21.33 × 4.68 × 2.11 BB along the firing, vertical and depth axes. It is 17.82% longer and 15.84% narrower than V3. Minimum cube dimension is 0.30 BB. The bow and string use 211 cubes, the lance 44 and the quiver 160. The bow spans 55.30 BB in idle and 42.41 BB folded, or 76.70% of its idle height.

The 768 × 768 atlas has 2,490 independently mapped faces at 4 px/BB, with 2 px of edge extension and a 2 px gutter. Each texture folder includes the six channels and packed MER for both cold and charged surfaces, the emission mask and the eight-frame strip. The root [textures](Textures/) duplicate Fire / Blast.

- [Albedo](Textures/albedo.png), [normal](Textures/normal.png), [height](Textures/height.png), [roughness](Textures/roughness.png), [metallic](Textures/metallic.png) and [emissive](Textures/emissive.png) describe peak colour. [MER](Textures/mer.png) stores metallic, maximum emission intensity and roughness in RGB order.
- The [cold material](Textures/dormant_albedo.png) has a [zero-emission MER](Textures/dormant_mer.png). The viewport helper and GGX renders use this substrate with [eight RGB frames](Textures/emissive_anim.png) at 10 fps. The inner reflection runs at 65–72% of the first three palette stops. The brightest stop stays on the needle points.
- For external playback divide [zone values](Textures/emission_zones.png) by 32. Zero stays dark. Zones 1–4 mark the spike tiers, 5–7 the three reflected tiers. Read X, Y and Z from `needle_heat`. Apply gains X, 0.55X + 0.45Y, 0.18X + 0.82Y and 0.2Y + 0.8Z to the four tiers. The reflections use the first three gains. Multiply all RGB components together by the selected gain. Flipbook phase zero is F72 of the shot and F0 of the hold.

## Verification

The offline [audit](Preview/deai_metrics.json) covers the cold atlas, all five charged atlases, their flipbooks, nine animation joins and 917 cable samples. It found zero overlaps, checkerboards, orphan pixels, unauthorized emission or differences in the unlit surfaces. The viewport helper was tested with simulated callbacks against the actual maps and animation keys. Live editor playback and independent V3.5 art review remain unverified.

## Rebuild in the source workspace

Run `/usr/bin/python3 -B Source/build_gogmazios_bow_v35.py` with NumPy, Pillow, the archived [V3 model](Model/Gogmazios_Bow_V3.bbmodel), [V3 utilities](Source/build_gogmazios_bow_v3.py), [W1 utilities](Source/build_gogmazios_bow_w1.py) and the supplied modules in `_inputs`. The [V3.5 builder](Source/build_gogmazios_bow_v35.py) takes `--export` for models, maps and audits, `--preview` for all five plates or `--elements` for the comparison sheet. Use `--movie` with PyAV and libx264 for the silent MP4. Earlier builders write to the same primary output paths.
