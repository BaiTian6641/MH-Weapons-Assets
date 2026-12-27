# Grand Armory IV · Stage 2.6b thin crystal handoff

The master and stills 01–04 use Shatterseal V3.1 with the thin crystal shader. The stand-alone walkthrough and stills 05–10 keep their exact Stage 2.5 files, including the earlier Shatterseal material. The master therefore differs from the walkthrough payload even though their camera paths match. Existing cluster images and videos have not been replaced.

[Master](../../../renders/Grand_Armory_V4/Grand_Armory_V4_Master.blend) · [Batch folder](../../../renders/Grand_Armory_V4/Batches/) · [Camera table](stage2_cameras.csv) · [Requests and hashes](stage2_manifest.json) · [Cold-open audit](../Reviews/stage2_blender_audit.json)

## Selective rerender on the control Mac

From `showcases/Grand_Armory_V4`, check the files offline, then submit just the dual altar pilot.

```sh
python3 -B Source/dispatch_armory.py check
python3 -B Source/dispatch_armory.py pilot 03_World_x_Wilds_Dual_Altar
python3 -B Source/dispatch_armory.py wait 03_World_x_Wilds_Dual_Altar --pilot
```

Inspect `Pilot/Stills/03_World_x_Wilds_Dual_Altar.png` under the render root. Check the backplate through the panes, reflections along the bevels, the frosted impact centre and opaque gold. The offline audit validates the node connections, packed map hashes and bounce budgets. The pilot establishes the visual result.

After review, run the four 3840 × 2160 stills at 128 samples and refresh only the still gallery.

```sh
set -- 01_Grand_Cathedral_Overview 02_Central_Nave_Oblique 03_World_x_Wilds_Dual_Altar 04_South_Portal_Entrance
python3 -B Source/dispatch_armory.py production "$@"
python3 -B Source/dispatch_armory.py wait "$@" --production
/usr/bin/python3 -B Source/assemble_deliverables.py stills
```

The standalone Blockbench display and the combined model use the upgraded straight-alpha texture in slot 73. The rift strip in slot 74 is identical. The [placement record](../Reviews/stage26_blockbench.json) includes the element hashes. Both primary Blender materials take Alpha from albedo, direct metallic and roughness, and 0.55 times the linear transmission map. The glass uses IOR 1.09, coat weight 0.38 and coat roughness 0.05. Total, transmission and transparent bounce budgets are each 16.

The 45° catchlight is linked to Shatterseal at 23.4 W, down from 36 W. An 18 W vertical area lamp in pale cyan (0.72, 0.88, 1.0) lights the backing and stem only. Use the new 03 pilot to judge upper-pane glare, lower-shard bands and visibility of the stone and stem through the blade. The earlier 03 image predates this adjustment.

## Retained Stage 2.5 adjustments

- **01** raises just the existing overhead softboxes from 780 to 936 W in the northwest and from 1,560 to 1,872 W in the east.
- **07** adds steel and crimson spots linked individually to weapons 29, 30 and 31. Each adds 45% of the corresponding pilot lamp's power. The original 29 used area lights, so its gallery key and tempered edge provide the power and aim references. Existing lamps continue to light the chapel. The new spots exclude the walls from direct illumination.
- **10** moves 28 BB east to (561, 26, −3) BB. The 30.5 mm lens, 7.579° upward pitch and small film shifts frame 17, 25, the Scarab and all five pillars. Both 16 and 22 and their plinths are outside the new crop. A small part of the shared altar footing falls below the frame. Centre clearance is 26 BB.

The master retains the approved walkthrough as the active camera. The overview fills and six 07 spots are disabled there for playback. Each is active in its assigned still batch only. The 10 lens is updated in the master.

## Verified package

Blender 5.3.1 reopened the master and all eleven payloads with automatic execution disabled. The offline dispatcher verified all eleven batch hashes and both sets of request overrides. No jobs were sent.

| Cold-open measurement | Result |
| --- | --- |
| Packed images and nearest image nodes | 369 and 478 in crystal files, 368 and 476 in preserved batches |
| Drivers, unpacked paths and non-Closest image nodes | 0 each |
| Flat outward faces | 172,944 of 172,944 |
| Maximum native mesh error | 9.841 × 10⁻⁷ BB |
| Maximum reconstructed error | 1.672 × 10⁻⁹ BB |
| Camera clearance at 300 frames | 26.000 BB minimum |
| Conservative clearance across 299 connecting segments | 25.838 BB minimum |
| Master and batch paths | Identical, zero collisions |

Only the reconstructed coordinates satisfy the 2 × 10⁻⁹ BB tolerance. Blender's single-precision render mesh retains the separately measured rounding error.

All named subjects fit the camera frusta. Each has visible first-hit rays in the assigned shot. One of 129 representative overview probes struck the stand of 24. Ten of 52 probes in the long east view met nearer displays, including two aimed at the altar. Camera 10 clears all six representative weapon probes and all ten pillar probes. In camera 03, both champions clear every sampled centre and the tallest point has 17.2% headroom. These ray tests measure geometric visibility. Brightness needs the pilot images.

## Queue reference

The following presets also support whole-queue submissions. Use the selective commands above for this update.

| Queue | Ten stills | Walkthrough |
| --- | --- | --- |
| Pilot | 1280 × 720 at 16 samples | 960 × 540 at 12 samples, frames 1 through 300 with step 25 |
| Production | 3840 × 2160 at 128 samples | 1920 × 1080 at 48 samples, every frame from 1 through 300 |

Pilot frame numbers are 1, 26, 51, 76, 101, 126, 151, 176, 201, 226, 251 and 276. The pilot creates `Preview/pilot_contact_sheet.png` and `Preview/pilot_walkthrough_strip.png`. Check the two champions against their backplates, the violet exhaust and five distinct flame hues, the mirror catchlight, the butterfly and scarab outlines, shadow detail on iron, the twilight gradient and the turns into the north galleries. The pilot must establish exposure, clipping and cross-device appearance.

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

Every material uses a Light Path camera-ray switch between two emission closures. The visible and indirect strengths are 1.72 and 4.65 for architectural lights, 1.8 and 5.05 for jets, and 2.05 and 4.4 for other surfaces. Dark texels retain the emission masks. A narrow rectangular light catches Shatterseal’s coated crystal panes. The painted gold keeps its native response. Each of the fourteen vault weapons and both Fatalis and Alatreon has steel-blue and amber spotlights. Practical sources and doorway fill supplement indirect lighting.

## Fidelity and repeatability

One metre equals 16 BB. The coordinate conversion is (x, −z, y) / 16. The scene preserves 28,824 visible eight-vertex cubes from the 28,910-element source. It omits only the 86 hidden zero-scale helpers. The source order and placement groups are indexed in `Native/` under the render root. Each mesh holds its cube indices, UVs, and a low component of each vertex position. The packed files require no cache at render time.

The cold reader checks raw single-precision mesh coordinates separately from the lossless transfer representation. For the latter, transform each local vertex to world metres in double precision, multiply by 16 and add its `BB_remainder` point vector in Blender axes. The remainder was calculated from Stage 1 placement coordinates before comparing against independently sampled weapon animations. Cycles uses the native geometry. The low component is archival data.

Images are packed with nearest sampling, sRGB for colour and emission, and Non-Color for data. The northern mirror, ice transmission, 09 spirit row, 15 cusp bank, 17 variant strip, 30 and 31 fixed pages and rectangular 35 rail strip have separate material handling. The animated strips have 125 constant keys at 10 fps. Stills hold a single selected row per strip. Sampling uses seed 173, fixed samples, GPU Cycles, AgX Medium High Contrast and OpenImageDenoise. Persistent data, animated seed, adaptive sampling and drivers are disabled. The jobs request strict fidelity, replay verification and unified OIDN for stills, and native finalization with preserved scene denoising for the animation pool. Backend selection belongs to the workers. Deterministic scene inputs alone cannot prove pixel identity on CUDA, OptiX and Metal.

## Rebuild or recheck

```sh
sh Source/headless.sh thin
sh Source/headless.sh verify
```

The thin command reads the verified Stage 2.6 snapshots in `Stage26b/Baseline/` in the render root and updates only the master and stills 01–04. It checks all 164 Blockbench file hashes without changing the files. The verify command alone reopens the complete set and updates the audit, camera table and dispatch manifest. The original Stage 2 and Stage 2.5 build modes regenerate older versions and would invalidate the approved hashes. Keep the original native index for verification of the preserved files. The cold reader fetches the new map digests independently for the five crystal files.
