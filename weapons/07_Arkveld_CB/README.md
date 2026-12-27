# 07 · Chained Acumen · 锁刃龙盾斧 · V2.3

[Blockbench model](Model/Arkveld_CB.bbmodel) · [Identical V2 copy](Model/Arkveld_CB_V2.bbmodel) · [Rear study](Preview/rear_grip_study.png) · [Harness motion](Preview/rear_motion.webp) · [Full playback](Preview/sword_motion.webp) · [Showcase](Preview/showcase_sheet.png) · [Morph strip](Preview/morph_strip.png) · [GGX hero](Preview/pbr_hero.png) · [Channels](Preview/pbr_channels_sheet.png) · [Audit](Preview/deai_metrics.json)

![Cold sword and charged axe](Preview/pbr_hero.png)

## V2.3 changes

The four shield plates sweep from short barbs at the shaft to a longer sickle at the far jaw. Raised quills slide over the neighbouring plates as the wings close. Inclined steel rails narrow the blade waist around the spear. A common crown backs the two crescent hooks. The forged lower plate carries recessed, pewter-edged interlace. Wider hollow slides and a pinned collar reinforce the pole.

The portrait pairs the sword from `sns_idle` with the complete axe from frame 14 of `axe_charged_loop`. The second view of the sword appears only in the portrait. The source screenshots and the V2.2 project use the name *Abiding Gawain*. This edition uses *Chained Acumen*.

## Rear fittings

The left forearm passes through the cuff along shield X. The 3.70 × 0.92 BB leather grip crosses it along Y, 6.40 BB forward of the cuff. Both parts pivot 90° about separate Y pins on the outside of the rear cheek. The grip closes on frames 4–20 and the cuff on 7–24 of `morph_to_axe`. They reopen in reverse order. Five recessed phials light in sequence on frames 43–55 and retract completely in SnS.

| Deployed clearance | From bare cheek | From raised inlay |
| --- | ---: | ---: |
| Knuckles | 2.10 BB | 1.97 BB |
| Forearm | 4.295 BB | 4.165 BB |

Every idle sample clears a 10 × 4 × 4 BB forearm block and a 3 × 3 × 1.91 BB knuckle block. The mounts are an original mechanical interpretation. The fit test uses rectangular gauges, without a character rig.

## Preserved sword transformation

The edit pose is the extended open axe. Two 6 BB telescopes, ±63° quillons, ±56° hooks and three sliding blade shells engage a hollow spine. The 63.36 BB axe shows 55.60% of the blade. A 13.40 BB plunge seats the guard and projects the spear 5.37 BB beyond the apex. Four chains carry 3, 4, 3 and 3 links.

The five stages of sword and shield, docking, axe lock, extended discharge and return span four clips. At 24 fps, play `sns_idle` (48 frames), `morph_to_axe` (58), `axe_charged_loop` (96, full plunge on 41–58) and `morph_to_sns` (48). The cutaway hides the front cover in panel 03. The back-carry study uses the opposite opening for storage. Both are preview views. The rear movie follows the shield through excerpts of the same four clips.

## Build and verification

Run `python3 Source/build_arkveld_cb.py` with NumPy, Pillow with WebP, and the staged Python helpers. The builder can use the installed Codex Python runtime. Use `--w1` to regenerate the [flat study](Preview/w1_silhouette_sheet.png) and its [model](Model/Arkveld_CB_W1.bbmodel).

The sword vein is recessed dark steel. Only the moving lattice and the five phials use the crimson-violet strip. They collapse to zero in idle. The body emission and its MER green channel stay black. The animated color sheet uses alpha 32 on luminous texels and 255 elsewhere.

- 374 cubes, minimum dimension 0.286 BB. Zero meshes. All 33 original groups and eight rear groups match V2.2, including their pivots, parentage and 5,508 keyframes. The front and rear fittings that were thinner than 0.28 BB now meet the minimum.
- The 15-axis SAT sweep checked 4,004 poses at 384 Hz plus edit and carry. Zero sampled penetrations or detachments and 0.0 BB error at all six joins. The checks include four hinge bearing faces per pose and the full sword channel. Verification used the saved JSON and the two supplied software renderers. The local Blockbench bridge was unavailable. This pass has no new live validation or external art score.
- The 640 × 640 sheet uses 4 px/BB and 2 px gutters. Both native groups embed color, +Y normal, height and MER. The companion 160 × 1280 maps run eight frames at 10 fps. Peak emission fills MER green. Standalone RGB emission retains hue.
- 2,244 positive UV determinants. Zero overlaps, checkerboards, unpadded orphans, matte white rims or black frames. Minimum normal blue 252. Height 123–134. Overall quiet area 86.931% across all sampled face texels, counting all eight ticks. Shell quiet area 92.872%. Carved gunmetal quiet area 92.603%, ΔL 23.506%, metallic 0.71421, roughness 0.48261. Leather roughness 0.85338, metallic zero.

| Date and object | Observation | Change | Evidence | Scope |
| --- | --- | --- | --- | --- |
| 2026-12-25 · Rear hinge | A Z-plane contact check alone misses transverse pin engagement. | Check contact along Y and projected overlap in XZ. | Minimum bearing overlap 0.885 BB over 16,024 hinge tests. | Rigid transverse pins |
| 2026-12-26 · Folding crescent | A thicker lower edge entered the guide during the first fit check. | Reduce the outward offset of the grind and check the full folded envelope at the slot. | Minimum lateral clearance 0.02628 BB. All six joins match. | Measured on this linear rig. Retest after rounding or retargeting. |
