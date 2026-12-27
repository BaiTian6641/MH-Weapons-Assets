# 05 · Usurper’s Growl / 雷狼龙狩猎笛

**Zinogre Hunting Horn · Wave 3 · W2 · Rigid shaft**

[Blockbench project](Model/Zinogre_HH.bbmodel) · [Identical V2 filename](Model/Zinogre_HH_V2.bbmodel) · [Studio portrait](Preview/pbr_hero.png) · [Showcase](Preview/showcase_sheet.png) · [Motion](Preview/morph_strip.png) · [PBR channels](Preview/pbr_channels_sheet.png) · [Audit](Preview/deai_metrics.json)

Open either release file in Blockbench Free. The project opens extended with the strings facing +Z and the neck along +Y. Enable animated textures at 10 fps, select **Animate**, and play `recital_thunder_shred`. The [2592 × 3456 portrait](Preview/pbr_hero.png) shows the second half of the stroke at frame 48, with the texture clock starting at frame zero.

## Form and finish

The approved [W1 clay model](Model/Zinogre_HH_W1.bbmodel) is preserved. All 418 original cube IDs carry into W2. Eight embedded light inserts bring the release to **426 cubes, 40 groups and zero meshes**. The smallest dimension is 0.306 BB. The long amber blade, shoulder mane, open fork and headstock follow the [isolated silhouette](_inputs/refs/03_official_isolated_guitar.png), [front](_inputs/refs/01_guitar_front_body.png) and [mane reference](_inputs/refs/02_rear_mane_and_side.png).

The paired vent lips sit at staggered angles in the jade scales. Six dark reeds and two pickup rails cover the light inserts until the recital. The inner horn blocks sit below the outer bevels, and the rear facet ends are staggered to keep the edge clean. The audit lists the adjusted W1 parts.

| Surface | Brushwork | Roughness | Metallic |
| --- | --- | --- | --- |
| Amber horn | Long ochre grain and chestnut growth folds | 0.671–0.776 | 0.008–0.075 |
| Thunder mane | Slate and ice-blue roots, directional cream tips | 0.890–0.910 | 0 |
| Steel strings, frets and saddles | Narrow cold bevels and bright worn edges | 0.220–0.306 | 0.851–0.910 |
| Brass pegs and ferrules | Warm turned edges and dark seats | 0.278–0.369 | 0.851–0.906 |

## Playback

The instrument stays at full length with a **100% rigid straight shaft** in every clip. The root carries the entire guitar diagonally across the back, soundbox above the shoulder and headstock down toward the opposite knee. The rig retains the original bone name `neck_fold_x` for compatibility. Its local rotation is always `[0, 0, 0]`.

| Clip | Frames at 24 fps | Motion |
| --- | --- | --- |
| `idle_sheathed_carry` | 0–72, loop | The whole guitar sways gently in diagonal back carry. |
| `draw_unsheathe` | 0–48, once | The grip leads as the guitar lifts away from the back, swings out and settles into combat poise. |
| `combat_idle` | 0–72, loop | A quiet breathing motion keeps the instrument poised with dark vents. |
| `recital_thunder_shred` | 0–96, once | Five alternating strums flex the four strings. The pickups, vents, rear resonator and three layers of mane respond in sequence. |
| `sheathe_stow` | 0–48, once | The soundbox leads the return swing and settles into the carry loop. |

The string halves pivot at the bridge and nut. Their midpoints meet at the heel while vibrating. The instrument spans 63.748 BB along its upright axis. The projected height changes as the whole instrument turns.

The emission strip has an independent clock. The eight inserts slide out only during the recital, so idle stays dark at every strip phase. The recital lasts exactly five flipbook cycles. For the portrait pulse, start the strip and clip together and sample at 2.0 seconds. The motion is silent.

## Texture files

The 1024² atlas uses 4 px/BB with a two-texel minimum face span, two pixels of edge extension and a clear gutter. The native material group embeds [albedo](Textures/albedo.png), [OpenGL +Y normal](Textures/normal.png), [height](Textures/height.png) and [MER](Textures/mer.png). MER packs [metallic](Textures/metallic.png), peak [emission](Textures/emissive.png) intensity and [roughness](Textures/roughness.png) into red, green and blue respectively. The loose emission map preserves RGB at peak.

The separate embedded [emissive animation](Textures/emissive_anim.png) contains eight 128² frames stacked vertically. Alpha 32 marks the luminous texels. Only the front faces of the eight inserts reference this texture. The older `emissive_long.png`, `emissive_strip.png` and `before_vs_after.png` belong to the previous release and are unused here.

## Verification and rebuild

- The supplied `audit_deai_textures()` checked 2,556 unpadded faces and the reloaded six-channel atlas. UV overlaps, padded overlaps, checkerboards, orphans and unauthorized emission all measured zero. Quiet area was 82.974% overall and at least 50% on every audited non-emitting face.
- The two release files matched byte for byte. All 13 tested clip transitions and loop seams measured 0.0 BB maximum vertex displacement. Native pose readback covered 341 frame samples including endpoints. All eight inserts stayed inside their housings outside recital, with at least 0.040 BB clearance.
- The audit checks all three local rotation axes of `neck_fold_x` at every frame in every clip. Maximum absolute rotation was 0.0°. All keys use linear interpolation, keeping the shaft straight between samples.
- The motion update preserves the approved cube data, textures, combat and recital clips, and studio portrait. The two refreshed sheets use the saved model, `preview_bbmodel_fast.py` and `preview_pbr.py`. Verification was offline. Live Blockbench playback remains untested.

For a motion-only update, run the [builder](Source/build_zinogre_hh_v3.py) with NumPy, Pillow, the existing release and the local `_inputs` folder.

```sh
python3 Source/build_zinogre_hh_v3.py --stage w2 --pass motion
```

This pass checks the existing model and textures, writes both release files and the audit, and refreshes only the showcase and motion sheets. Omit `--pass motion` for a full W2 rebuild. Use `--pass model` for [finishing, animation and audits](Source/zinogre_finish.py) or `--pass studio` to [render the four plates](Source/zinogre_studio.py) from the current release. W2 leaves both W1 files untouched. The separate `--stage w1` option rebuilds the clay files.
