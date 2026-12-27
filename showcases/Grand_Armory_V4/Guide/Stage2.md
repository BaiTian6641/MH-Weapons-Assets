# Grand Armory IV · Stage 2.5 cluster handoff

The first Cycles pilot received 9.6/10. Only 01, 07 and 10 need another pilot. The other eight pilot payloads and their JSON sidecars retain their approved hashes. The original PNGs remain in place until the host fetches the three replacement jobs. No local Cycles renders or submissions were made during this revision.

[Master](../../../renders/Grand_Armory_V4/Grand_Armory_V4_Master.blend) · [Batch folder](../../../renders/Grand_Armory_V4/Batches/) · [Camera table](stage2_cameras.csv) · [Requests and hashes](stage2_manifest.json) · [Cold-open audit](../Reviews/stage2_blender_audit.json)

## Three-shot pilot

From `showcases/Grand_Armory_V4` on the control Mac, run the following after the offline check. The dispatcher archives a completed job record when a replacement with a different source hash is submitted.

```sh
python3 -B Source/dispatch_armory.py check
python3 -B Source/dispatch_armory.py pilot 01_Grand_Cathedral_Overview 07_NW_Forbidden_Legends 10_East_Artian_High_Altar
python3 -B Source/dispatch_armory.py wait 01_Grand_Cathedral_Overview 07_NW_Forbidden_Legends 10_East_Artian_High_Altar --pilot
/usr/bin/python3 -B Source/assemble_deliverables.py pilot
```

- **01** raises just the existing overhead softboxes from 780 to 936 W in the northwest and from 1,560 to 1,872 W in the east.
- **07** adds steel and crimson spots linked individually to weapons 29, 30 and 31. Each adds 45% of the corresponding pilot lamp's power. The original 29 used area lights, so its gallery key and tempered edge provide the power and aim references. Existing lamps continue to light the chapel. The new spots exclude the walls from direct illumination.
- **10** moves 28 BB east to (561, 26, −3) BB. The 30.5 mm lens, 7.579° upward pitch and small film shifts frame 17, 25, the Scarab and all five pillars. Both 16 and 22 and their plinths are outside the new crop. A small part of the shared altar footing falls below the frame. Centre clearance is 26 BB.

The master retains the approved walkthrough as the active camera. The overview fills and six 07 spots are disabled there for playback. Each is active in its assigned still batch only. The 10 lens is updated in the master. Visual balance awaits the three new cluster images.

## Verified package

Blender 5.3.1 reopened the master and all eleven payloads with automatic execution disabled. The offline dispatcher verified all eleven batch hashes and both sets of request overrides. No jobs were sent. Temporary PNG fixtures exercised sequence validation, the four sheets and the WebP writer. The H.264 encoder remains unrun pending actual returns.

| Cold-open measurement | Result |
| --- | --- |
| Packed images and nearest image nodes per file | 368 and 476 |
| Drivers, unpacked paths and non-Closest image nodes | 0 each |
| Flat outward faces | 172,944 of 172,944 |
| Maximum native mesh error | 9.841 × 10⁻⁷ BB |
| Maximum reconstructed error | 1.672 × 10⁻⁹ BB |
| Camera clearance at 300 frames | 26.000 BB minimum |
| Conservative clearance across 299 connecting segments | 25.838 BB minimum |
| Master and batch paths | Identical, zero collisions |

Only the reconstructed coordinates satisfy the 2 × 10⁻⁹ BB tolerance. Blender's single-precision render mesh retains the separately measured rounding error.

All named subjects fit the camera frusta. Each has visible first-hit rays in the assigned shot. One of 129 representative overview probes struck the stand of 24. Ten of 52 probes in the long east view met nearer displays, including two aimed at the altar. Camera 10 clears all six representative weapon probes and all ten pillar probes. In camera 03, both champions clear every sampled centre and the tallest point has 17.2% headroom. These ray tests measure geometric visibility. Brightness needs the pilot images.

## Control Mac

Run the following from `showcases/Grand_Armory_V4` on the control Mac. Use the three-shot commands above for this revision. The general pilot commands below address the entire queue through the companion client, its pinned loopback endpoint and the host RayFlock CLI. The waiter retrieves the PNGs. Use the macOS system Python with Pillow for assembly.

```sh
python3 -B Source/dispatch_armory.py check
python3 -B Source/dispatch_armory.py pilot
python3 -B Source/dispatch_armory.py wait --pilot
/usr/bin/python3 -B Source/assemble_deliverables.py pilot
```

| Queue | Ten stills | Walkthrough |
| --- | --- | --- |
| Pilot | 1280 × 720 at 16 samples | 960 × 540 at 12 samples, frames 1 through 300 with step 25 |
| Production | 3840 × 2160 at 128 samples | 1920 × 1080 at 48 samples, every frame from 1 through 300 |

Pilot frame numbers are 1, 26, 51, 76, 101, 126, 151, 176, 201, 226, 251 and 276. The pilot creates `Preview/pilot_contact_sheet.png` and `Preview/pilot_walkthrough_strip.png`. Check the two champions against their backplates, the violet exhaust and five distinct flame hues, the mirror catchlight, the butterfly and scarab outlines, shadow detail on iron, the twilight gradient and the turns into the north galleries. The pilot must establish exposure, clipping and cross-device appearance.

For production after pilot review, use the following commands.

```sh
python3 -B Source/dispatch_armory.py production
python3 -B Source/dispatch_armory.py wait --production
/usr/bin/python3 -B Source/assemble_deliverables.py final
```

`send` is an alias for `production`. Use `status` to inspect a queue or `pull` to download once. Specify a batch stem after the action to restrict it to that payload. Append `--pilot` or `--production` to monitoring actions. The default is the last submitted queue. Existing matching completed and active jobs are reused. Job IDs, received artifact hashes and requests go to `Reviews/RayFlock/`. The client checks SHA-256, PNG signature, dimensions and frame sequence. It rejects auto-execution. Credentials are read by the supplied manager at runtime.

The render root is `renders/Grand_Armory_V4/` in the repository. Pilot and Production each contain `Stills/<camera>.png` and `Frames/0001.png` onward, using one-based filenames. Final assembly creates `Preview/final_stills_gallery.png`, `Preview/walkthrough_keyframes_sheet.png` and the looping 768 × 432 `Preview/walkthrough_preview_12fps.webp`. A separate empty Blender session uses only the received image sequence in the VSE, with Standard colour management and H.264, to write `Grand_Armory_V4_Walkthrough_24fps.mp4` in the render root. The 300-frame silent film runs for 12.5 seconds.

## Composition and light

The master opens on the tour. The Lenses collection holds all ten still cameras. Still 01 alone removes near masonry, portals, ribs, roof and pendants, uses a slate World gradient and enables the east and northwest softboxes. The remaining cameras see the intact cathedral and the amber-to-indigo sky. Camera 04 is the 26 BB entrance view. Each camera fits the projected corners of its featured pieces at 16:9.

| Still | Subject |
| --- | --- |
| 01 | Five-district cutaway with all 38 masters and the hearth |
| 02 | Elevated diagonal down the Champion Nave |
| 03 | Wyvern Ignition, the five variant thrusters and all four Shatterseal clusters |
| 04 | Symmetrical south entrance reveal |
| 05 | Seven sanctuary pieces under the silver arches |
| 06 | Velkhana and the Frost Butterfly with 10, 11 and 28 |
| 07 | Forbidden Legends and the awakened Fatalis altar |
| 08 | Arkveld sister pair, Jin Dahaad and expanded Rey Dau |
| 09 | Fourteen Gogmazios classes and five elemental fires |
| 10 | Poison Charge Blade, Insect Glaive, Scarab and the five Artian pillars |

The master and animation batch use a continuous, baked camera path through the nave, altar, west sanctuary, northwest gallery, northeast gallery and east vault. Camera transforms and focal length have linear keys at all 300 frames, sampled from a shape-preserving Hermite curve. The camera uses the clear aisles when backing out of the galleries. The audit checks distance from the optical centre to the bounding box of every solid and conservatively checks each connecting segment.

Every material uses a Light Path camera-ray switch between two emission closures. The visible and indirect strengths are 1.72 and 4.65 for architectural lights, 1.8 and 5.05 for jets, and 2.05 and 4.4 for other surfaces. Dark texels retain the emission masks. A narrow rectangular light catches Shatterseal's polished mercury surfaces. The painted gold keeps its native response. Each of the fourteen vault weapons and both Fatalis and Alatreon has steel-blue and amber spotlights. Practical sources and doorway fill supplement indirect lighting.

## Fidelity and repeatability

One metre equals 16 BB. The coordinate conversion is (x, −z, y) / 16. The scene preserves 28,824 visible eight-vertex cubes from the 28,910-element source. It omits only the 86 hidden zero-scale helpers. The source order and placement groups are indexed in `Native/` under the render root. Each mesh holds its cube indices, UVs, and a low component of each vertex position. The packed files require no cache at render time.

The cold reader checks raw single-precision mesh coordinates separately from the lossless transfer representation. For the latter, transform each local vertex to world metres in double precision, multiply by 16 and add its `BB_remainder` point vector in Blender axes. The remainder was calculated from Stage 1 placement coordinates before comparing against independently sampled weapon animations. Cycles uses the native geometry. The low component is archival data.

Images are packed with nearest sampling, sRGB for colour and emission, and Non-Color for data. The northern mirror, ice transmission, 09 spirit row, 15 cusp bank, 17 variant strip, 30 and 31 fixed pages and rectangular 35 rail strip have separate material handling. The animated strips have 125 constant keys at 10 fps. Stills hold a single selected row per strip. Sampling uses seed 173, fixed samples, GPU Cycles, AgX Medium High Contrast and OpenImageDenoise. Persistent data, animated seed, adaptive sampling and drivers are disabled. The jobs request strict fidelity, replay verification and unified OIDN for stills, and native finalization with preserved scene denoising for the animation pool. Backend selection belongs to the workers. Deterministic scene inputs alone cannot prove pixel identity on CUDA, OptiX and Metal.

## Rebuild or recheck

```sh
sh Source/headless.sh polish
sh Source/headless.sh verify
```

The first command repacks the master and only the three revised snapshots from the archived pilot files in the render root under `Stage25/Baseline/`. The second regenerates the cold audit and tables. Use only the second command to recheck existing files. The legacy `all` and `build` modes regenerate the full original Stage 2 set and would invalidate the eight preserved hashes. The launcher prepares textures with system Python, isolates Blender's home and caches inside the render root and runs Blender 5.3.1 in background factory mode with audio and automatic execution disabled. A rebuild changes file hashes. Keep each verified set with its matching guide manifest and job records.
