# Szelatya Clairgun

Rey Dau electromagnetic light bowgun · Monster Hunter Wilds · Armory 35 · W2

[Open the Blockbench model](Model/ReyDau_LBG.bbmodel) · [Studio hero](Preview/pbr_hero.png) · [Views and poses](Preview/showcase_sheet.png) · [Motion](Preview/morph_strip.png) · [PBR channels](Preview/pbr_channels_sheet.png)

The Free 5.0 project contains 428 cubes, 40 bones and seven clips. The muzzle points along +Z. Four dark bridges connect the parallel rails. The lower horn fins sweep out from the breech and bank to expose their channels. The stock retracts slightly for the diagonal carry pose.

## Playback

Open the model in Blockbench and use Material view for the embedded PBR groups. Play the clips individually in Animate mode. Enable animated texture playback at 10 fps to see the discharge change shape. Blockbench runs the texture clock independently of the skeletal timeline. The bones control when and where the arc is visible, so pausing the texture clock holds its pattern without leaving power visible in idle. The preview renderer samples the strip from clip time and carries its phase across the charge-to-fire transition.

| Clip in sequence | Duration at 24 fps | Action |
|---|---:|---|
| `idle_drawn` | 48 frames | Closed rails, cold coils, subtle breathing loop |
| `rail_charge_expanded` | 24 frames | Vents open, wings lock, chamber and four successive rail sections energize |
| `recoil_fire` | 18 frames | Two kicks on frames 1 and 6, short slide return, staged quench |
| `reload_canister` | 32 frames | Jaws release, canister travels 7.9 BB at 45°, pauses on frames 12–17 and reseats |
| `stow` | 16 frames | Close the fin clearance, retract stock and slide, tilt for back carry |
| `stowed_compact` | 24 frames | Cold carry loop |
| `draw` | 16 frames | Return to drawn idle |

The reload reuses one canister on its own bone. Its axial motion and the two catch tracks make the swap pause and latch visible. The rig uses position and rotation only.

## Material files

Every face has a separate, positively oriented UV island at 4 px per BB, rounded to whole texels. The 896 × 896 atlas reserves 2 px of padding around each island. Emission gutters stay black. Six channels are available in [Textures](Textures/) as albedo, OpenGL +Y normal, roughness, metallic, height and RGB emissive PNGs. Each set also includes a packed MER map with metalness in red, emission strength in green and roughness in blue.

| File pattern | Use |
|---|---|
| `cold_<channel>.png` | Full cold atlas with black emission |
| `<channel>.png` | Full active atlas with frame 0 of the arc for static inspection |
| `rail_arc_<channel>.png` | Eight vertically stacked 256 × 64 frames at 10 fps |

The model embeds color, normal, height and MER for the cold body and the animated material. Only 16 inward rail walls, two chamber faces and the bore throat use the animated group. These faces retract into dark seats for every unpowered clip. There are no spark cubes, bloom or lighting spill on the armor.

The horn plates use the supplied sand-gold ramp with scoured relief, charcoal roots and burnt-copper tips. The dark receiver and tarnished collar use separate iron and brass recipes. The cartridge shares one cylindrical painting across its facets and raised flutes. The channel sheet magnifies height contrast around neutral 128 for inspection.

## Rebuild and verification

From this directory run the following command with Python 3, NumPy and Pillow installed.

```sh
/usr/bin/python3 -B Source/build_reydau_lbg_v3.py
```

The builder reads the [approved W1 model](Model/ReyDau_LBG_W1.bbmodel). Keep that file and the supplied `_inputs` directory in place. It writes the W2 model, textures, previews, [metrics](Preview/deai_metrics.json) and [manifest](weapon.json). The W1 source and silhouette sheet are preserved.

The audit reloads the PNGs, checks the face islands, all eight arc frames and the MER packing, and compares world-space cube corners at the clip boundaries. Quiet area is measured on non-emissive material faces by the supplied De-AI auditor. The supplied Python preview tools evaluate the saved rig and render the studio views. No Blender render or live Blockbench validation was performed. The 9.7/10 blind-audit score applies to W1.
