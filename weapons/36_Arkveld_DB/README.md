# 36 · Inspired Ywain

Arkveld twin crescent chain blades · Monster Hunter Wilds · W2

[Blockbench project](Model/Arkveld_DB.bbmodel) · [Showcase](Preview/showcase_sheet.png) · [Motion strip](Preview/morph_strip.png) · [Surface channels](Preview/pbr_channels_sheet.png) · [Texture audit](Preview/deai_metrics.json) · [Catalog entry](weapon.json)

![Paired Demon Mode crescents with the articulated chains extended](Preview/pbr_hero.png)

## Model

The [W1 silhouette](Preview/w1_silhouette_sheet.png) received a 9.6/10 W1 pass. The final model retains the paired silhouette, grip pivots and 428 cubes. Each crescent has a long upper hook, a shorter reverse hook and an iron bar spanning the knuckle guard. Each wing holds a four-link chain. Its terminal hook stays attached to the last pin throughout the stroke.

The 20 violet W1 inserts now form separate front and rear fissures and four recessed chain outlets. Twelve additional bones drive these inserts. They stay inside the opaque shell in both cold clips. Opening the cover plates and extending the links exposes the moving inserts. Only 28 faces use the animated material.

## Animation

Select a clip in Blockbench's Animate workspace. Frames below start at zero. All four clips use 24 fps and rigid translation and rotation.

| Clip | Frames | Playback |
| --- | --- | --- |
| `idle_normal` | 0–48 | The two closed crescents settle into the ready pose. Loops. |
| `demon_mode_transform` | 0–24 | The plates part in sequence. The chains travel out and the tips whip into lock. Hold frame 24 for the deployed pose. |
| `demon_flurry_slash` | 0–96 | The wrists pass at different depths. The outer pins follow the cut, then rebound. The opposite hand leads the second half. Loops at full deployment. |
| `dual_sheathed` | 0–48 | From ready, fold into the paired rest pose, hold on frames 11–37 and return to ready. Loop or pause at frame 24. |

Play idle → transform → flurry. To sheath from Demon Mode, play the transform in reverse from frame 24 to frame 0, then play `dual_sheathed`. The reverse pass closes the wings and conceals the luminous inserts. A direct cut from flurry to sheathed skips that transition.

The [studio portrait](Preview/pbr_hero.png) uses the two locked blades at transform frame 24, rotated and staggered independently to show both inner grips. The [motion strip](Preview/morph_strip.png) keeps one camera per row. Only the preview framing changes for the portrait.

## Materials

The model embeds both native material groups with color, OpenGL +Y normal, height and MER maps. The [texture directory](Textures/) also contains each individual channel. MER stores metallic in red, emission strength in green and roughness in blue.

| Surface | Metallic | Roughness | Treatment |
| --- | --- | --- | --- |
| Glacial bone and frost plates | 0 | 0.580–0.737 | Forked slate fissures, raised lips and cool overlap shadows |
| Sickle tips | 0 | 0.580–0.737 | Slate violet at the shoulder, charred violet at the point |
| Forged iron | 0.843–0.918 | 0.282–0.400 | Oiled steel, silver wear and dark rivet seats |

The 768 × 768 body atlas has a black emission channel. Each `fracture_*.png` strip stacks eight 96 × 96 frames at 10 fps. `emissive_anim.png` carries the Blockbench color and fullbright alpha convention. `fracture_emissive.png` carries unattenuated RGB for other renderers. The texture clock is independent of the skeletal clips. Visibility follows the mechanical inserts, so the cold state does not depend on the texture tick.

The [channel sheet](Preview/pbr_channels_sheet.png) expands height values 121–135 for readability. The PNGs retain the original linear values. The bottom row isolates the pulse across one wing.

## Build and verification

Run from this weapon directory with NumPy and Pillow available.

```sh
/usr/bin/python3 Source/build_arkveld_db_v3.py
```

The [builder](Source/build_arkveld_db_v3.py) reads the [approved W1 model](Model/Arkveld_DB_W1.bbmodel) and the supplied helpers in `_inputs/`. It writes the final model, atlases, manifest and previews. PBR previews use a NumPy depth buffer, GGX lighting and shadow maps. All four images were visually reviewed. No Blender render was used.

| Check | Result |
| --- | --- |
| Geometry | 428 cubes, 78 bones, 0 meshes, minimum edge 0.33 BB |
| UVs | 2,568 faces at 4 px/BB, 2 px dilation, minimum determinant 1, 0 overlaps |
| Pixel audit | 0 checkerboards, 0 orphan pixels, 0 white rims, 0 dark frames |
| Quiet area | 76.883% of non-emitting face texels, minimum 55.102% on any such face |
| Cold emission | 0 body emission pixels, 0 visible luminous pixels in each of ten views per cold pose |
| Motion | 0 scale keys, 0.0 BB maximum displacement at the five playback joins and three loop boundaries |

Verification used the saved project, reloaded PNGs, the supplied De-AI audit and software previews. Live Blockbench playback and in-game rendering remain unverified. The W1 score applies only to the original silhouette.
