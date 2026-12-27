# Grand Armory III • cluster handoff

[Master scene](../Model/Grand_Armory_V3_Master.blend) · [Nine payloads](../Work/Batches/) · [Cold-open audit](../Reviews/stage2_blender_audit.json) · [Camera positions](stage2_cameras.csv)

The master opens on the 240-frame shot. The eight named still cameras are in Lenses. The overview batch alone sections the shell, keeping the side portals, north slopes and rear truss. The walkthrough and other stills use the complete visible set. All dimensions use metres. A Blockbench point (x,y,z) becomes (x,−z,y) / 16. Camera positions, directions, and the full 240-frame route are recorded in the audit.

## Control terminal

Run from Grand_Armory_V3 on the Mac with the local companion running. The dispatcher imports the supplied manager client for pinned loopback TLS and reads credentials at runtime. It submits the already packed scenes and uses request overrides for pilot size, sampling and frame step.

```sh
python3 Source/dispatch_armory.py pilot
python3 Source/dispatch_armory.py status --pilot
python3 Source/dispatch_armory.py wait --pilot
/usr/bin/python3 Source/assemble_deliverables.py pilot
```

The pilot produces eight 1280 × 720 stills at 16 samples plus ten 960 × 540 animation frames at 12 samples, numbered 0001, 0025, 0049, 0073, 0097, 0121, 0145, 0169, 0193 and 0217. The review board is Preview/pilot_contact_sheet.png. Review the receiver lettering, the grip against the fire, the five core hues, porcelain recess contrast, and iron highlights here. The Blender audit measures geometry and camera visibility. Exposure and material response need the cluster images.

After the pilot gate, production uses the following commands.

```sh
python3 Source/dispatch_armory.py send
python3 Source/dispatch_armory.py wait --production
/usr/bin/python3 Source/assemble_deliverables.py final
```

Use pull for a single download pass. Status, wait and pull default to the most recently submitted queue. Add batch keys after the action to restrict a command to selected payloads. Local job records are in Reviews/RayFlock. The downloader validates SHA-256, PNG signature, frame number and resolution. Frame filenames are one-based.

Final assembly uses Renders/Stills and Work/Frames/Walkthrough_24fps. Pillow makes the gallery, keyframe sheet and full-size WebP. The MP4 encoder starts an empty Blender session with only the received image strip, Standard display transform, H.264 and no 3D camera. It does not open the Cycles scene.

## Materials and geometry

A cube remains an independent eight-vertex, six-quad solid in a Blender mesh datablock. Collections identify each weapon. Small groups of cubes share local origins so float storage stays precise. The cube_ids property indexes the visible-cube table in Work/Native/geometry.npz. The table retains all 200 sheared source transforms on 12 and 16. The audit checks saved local vertices and transforms against independently sampled animation corners in double precision.

Primary material paths come from the Stage 1 manifest. Color and emission are sRGB. Other channels are linear. The extra narrow strips use their own normalized UVs. MER provides red metallic and blue roughness on animated surfaces where those channels are packed. Emission-only overlays without their own MER use native RGB and a dielectric surface. Blockbench's fullbright alpha does not attenuate RGB. The 09 material is held at zero-based spirit row 8. Cusp plays charged rows 8 through 15 of its 16-row embedded bank and matching emission rows 0 through 7. The living strips for 06 and 06B use exact upper-left crops of their native emission frames. No resize operations are involved. Still plates hold the selected peak with single-frame keys.

## Repeat the local build and audit

The build reads the Stage 1 scene, source weapon files and supplied Python helpers. The installed system Python supplies Pillow and NumPy for extraction. The Blender scripts contain no rendering operations. Rebuilding changes the file digests, so keep one exported set together with its metadata and job records.

```sh
export PYTHONDONTWRITEBYTECODE=1
export TMPDIR="$PWD/Work" HOME="$PWD/Work/home"
export BLENDER_USER_RESOURCES="$PWD/Work/resources" BLENDER_USER_EXTENSIONS="$PWD/Work/extensions"
export XDG_CACHE_HOME="$PWD/Work/cache"
B=/Applications/Blender.app/Contents/MacOS/Blender
"$B" --background --factory-startup -Y -noaudio --python-exit-code 1 -P Source/build_blender_armory.py
"$B" --background --factory-startup -Y -noaudio --python-exit-code 1 -P Source/verify_batches.py
/usr/bin/python3 -B Source/camera_table.py
```
