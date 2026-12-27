# 02 · Despot’s Thundergale / 雷狼龙盾斧

**Wave 3 · W2 · Zinogre Charge Blade**

[Blockbench project](Model/Zinogre_CB.bbmodel) · [Identical V2 filename](Model/Zinogre_CB_V2.bbmodel) · [Studio portrait](Preview/pbr_hero.png) · [Showcase](Preview/showcase_sheet.png) · [Transformation](Preview/morph_strip.png) · [PBR channels](Preview/pbr_channels_sheet.png) · [Measured results](Preview/deai_metrics.json)

Open either release in Blockbench Free. The sword and shield start apart, with the brow facing +Z. Look from −Z for the transverse bar, cuff buckle, five phial chambers and two bridges over the sword channel. In Animate, select the clips in the order below. Run the animated texture at 10 fps to see the pulse.

The [approved W1 project](Model/Zinogre_CB_W1.bbmodel) and [clay sheet](Preview/w1_clay_sheet.png) remain intact. All 430 cube IDs, bounds, pivots and rotations carry through to W2. The finish uses 58 groups and no meshes. The smallest dimension is 0.28 BB. The [2592 × 3168 portrait](Preview/pbr_hero.png) stages the two dormant assemblies at equal scale. The first showcase panel retains their original front elevation for comparison with [reference 04](_inputs/refs/04_official_render_sns_isolated.png).

## Playback

| Clip | Frames at 24 fps | What to watch |
| --- | --- | --- |
| `sns_idle_uncharged` | 0–72, loop | The hand bar and cuff stay open through a small breathing motion. All recesses stay dark. |
| `sword_dock_phial_charge` | 0–96, hold | The shield clears the open fittings on +Z and turns 180°. The guard folds back 94°. The fork advances on axis from F49 and seats at F69. The fuller, five phials and shield fissures turn on in sequence through F92. |
| `morph_sns_to_axe` | 0–48, hold | The grip closes at F12 and the cuff at F17. The two wings spread, then the two shaft slides finish extending at F41. |
| `axe_saed_overload` | 0–96, loop | The axe winds up, strikes at F48, kicks the mane back and settles to the locked pose. |
| `morph_axe_to_sns` | 0–84, hold | The light closes down by F15, the shaft and wings retract and the blade withdraws before the shield turns back. Both fittings reopen. |

The texture clock runs independently of the skeletal clips. Start both at zero to line up the fifth strip frame with the SAED impact at 2.0 seconds. Each four-second SAED loop spans five texture cycles. The motion strip follows the root for close views and rolls the camera for the longer poses.

## Finish and charge

The amber scutes have longitudinal ochre growth lines and umber folds. Dark jade and narrow rust-red crevices interrupt the brow ring. The white locks transition from blue-slate roots to snow tips. The sword grip and cuff use burgundy cloth, with cold brushed steel along the fork and latches. The [W2 paint code](Source/thundergale_finish.py) uses the supplied [pixel brushes and audit](./_inputs/deai_mc_tex.py).

| Surface | Roughness | Metallic |
| --- | --- | --- |
| Amber chitin | 0.671–0.776 | 0.004–0.063 |
| Weathered brow horn | 0.706–0.784 | 0.008–0.051 |
| Thunder mane | 0.894–0.914 | 0 |
| Burgundy textile | 0.871–0.898 | 0 |
| Gunmetal | 0.333–0.463 | 0.773–0.886 |
| Honed steel | 0.247–0.333 | 0.859–0.925 |

Twelve existing inserts each have one luminous face. The five rear phials, two eyes, two jaw cuts, two wing fissures and sword fuller turn their dark faces outward at rest. The [rig](Source/thundergale_motion.py) turns each insert about its own long axis. The fuller also retracts into the steel web during that turn. This works with the built-in animation tracks and requires no plug-in, floating geometry or separate charged model.

The 1024² material group embeds [albedo](Textures/albedo.png), [OpenGL +Y normal](Textures/normal.png), [height](Textures/height.png) and [MER](Textures/mer.png). MER packs [metallic](Textures/metallic.png), peak [RGB emission](Textures/emissive.png) intensity and [roughness](Textures/roughness.png) into red, green and blue. Only the twelve inward faces use the separate embedded [128 × 1024 emissive strip](Textures/emissive_anim.png), with eight 128² frames and alpha 32 on luminous texels. The loose maps record the peak. The visible state depends on the insert orientations.

## Fit and verification

- The transverse grip opens 2.00 BB and the forearm cuff opens 3.56 BB. The grip and cuff centres are 6.34 BB apart. Both fold 90° in opposite directions and seat against the rear plate with 0.000 BB error. The closest harness edge stays 0.030 BB outside the 5.10 BB channel.
- The blade clears the side walls by 0.1635 BB, the roof by 0.1300 BB and the retaining bridges by 0.2800 BB. The fork clears the central tongue by 0.0918 BB. The web meets the stop with 0.000 BB axial gap. Two 3.825 BB slides give a 52.673 BB axe with 20.945 BB span.
- Readback covered 401 frame samples including endpoints. All eight tested loop and transition joins measured 0.0 BB maximum vertex displacement. All twelve luminous faces remained enclosed through every idle sample, with at least 0.025 BB cover.
- The PNG audit covers 2,580 face interiors at 4 px/BB, with a two-texel minimum face span and two pixels of extension. UV overlaps, padded overlaps, checkerboards, orphan pixels and unauthorized emission all measured zero. Quiet area measured 87.822% across non-emissive faces, with a minimum of 50% on each.
- The two releases match byte for byte. The [studio](Source/thundergale_studio.py) renders the saved hierarchy using the supplied fast previewer and GGX renderer. Measurements and visual checks were offline. Live Blockbench playback and independent W2 scoring remain unverified.

## Rebuild

Run from this folder with NumPy and Pillow. The [builder](Source/build_zinogre_cb_v3.py) can also use the local Codex Python runtime.

```sh
python3 Source/build_zinogre_cb_v3.py --stage w2
```

Use `--pass model` for the model, textures and audit or `--pass studio` for only the four previews. W2 reads the approved W1 file directly. The separate `--stage w1` command uses the [archived V2.1 rear fittings](Source/v21_rear.json) so it can reproduce the clay after the V2 filename has been reassigned. The old V2 generator, `thunder_*` maps and earlier rear studies belong to the previous build.

| Date and object | Observation | Change | Recheck | Scope |
| --- | --- | --- | --- | --- |
| 2026-12-26 · Blade fuller | Turning the long insert in place brought a corner within 0.064 BB of the channel roof. | Retract the insert into the web during the half turn, preserving both end poses. | The insert alone now clears the roof by 0.269 BB at sampled frames. The raised blade spine controls the 0.130 BB overall clearance. | These dimensions apply to this fork. For other inserts, check the rotating corners against their own recesses. |
