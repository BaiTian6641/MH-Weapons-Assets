# ART-FIRST MANDATE (V3.0 — Supersedes Rigid Engineering Quotas!)

> **THIS DOCUMENT TAKES ABSOLUTE PRIORITY OVER ANY OLDER QUOTAS IN `SKILL.md` OR `mh-weapon-class-checklists.md`!**

A blind 3A Art Director review (`Gemini Neon High`) of `08`–`18` against in-game 4K screenshots proved that rigid defensive engineering quotas were destroying visual beauty. From V3.0 onward, **3-second silhouette majesty, authentic curvature/proportions, true dark-gothic / sacred-bone material weight, and hand-crafted pixel artistry come FIRST.**

---

## 1. FOUR ENGINEERING HANDCUFFS OFFICIALLY ABOLISHED

1. **ABOLISHED — `>= 60%` Orthogonal Quota & `0` Multi-Axis Rotation Ban**:
   - Do **NOT** flatten curved scythes, Gothic C-arc crossbow arms, tapered angelic wings, or coiled helices just to hit an orthogonal percentage!
   - Keep pure `cube`s (`0` meshes) with **chunky, bold Minecraft Dungeons / Cobblemon sculptural mass** (NO tiny `0.25 BB` MagicaVoxel stair-stepping, NO thin popsicle-stick scaffolding), and **freely use multi-stepped angles and compound rotations wherever authentic curves/horns/wings/arcs demand them**.
2. **ABOLISHED — Zero-Collision Obsession on Tucked, Sheathed, or Embedded Parts**:
   - **NEVER** hollow out a sleek sword into a fat square storage pipe (`09`), **NEVER** bloat a narrow coffin shield into a chubby bento box (`17`), **NEVER** float crown studs/medallions/chains `0.11–0.25 BB` in air (`16`/`17`), and **NEVER** split a solid gunstock into ugly bent wire rails (`18`) just to avoid SAT intersection!
   - Tightly embedded chains, flush-seated crown studs/seals, overlapping sculpted wing feathers, and tucked/retracted shells hidden cleanly inside solid blades are **standard AAA game-art practice**. Only keep gross unintended clipping out of active hero poses (judged visually!).
3. **ABOLISHED — High-Luminance Metal Bleaching & Procedural Formula Doodles**:
   - Use the new dark-preserving recipes in `_inputs/deai_mc_tex.py`:
     - **Gogmazios (巨戟龙)**: `oiled_iron` (pitch-black oil-soaked forged iron — **NEVER** bright silver `forged_metal`/`honed_blade`!), `abyss_indigo` (deep midnight indigo — **NEVER** bright denim/sky blue!), `tarnished_gold` (aged oxidized dark antique gold — **NEVER** blinding yellow-orange donuts!), `charred_leather` (ash-black grip — **NEVER** bright chestnut brown baseball bats!), `furnace_ember` / `soul_sulphur` (subtle deep recessed glow ONLY, `emissive = 0` on ALL non-glowing dark pixels!).
     - **Zoh Shia (白炽龙)**: `alabaster_bone` (carved cool-ivory bone with cool slate-lavender shadows), `volcanic_obsidian` (pitch-black volcanic stone), `wylk_radiance` (restrained sacred ice-lavender/cobalt-violet glow — **NEVER** bright neon cyan + hot Barbie pink!).
   - **BANNED PROCEDURAL DOODLES**: NO 7×7 ASCII stick-figure runes, NO modulo checkerboard grip wraps, NO 1D bar-chart equalizer flames, NO isolated polar mosquito-coil circles, NO flat Voronoi sticker patches! Paint **organic, flowing, hand-crafted pixel clusters & chiseled edge highlights**.
4. **ABOLISHED — Uncanonical Arcade / Toy VFX**:
   - **BANNED** unless literally visible in the 4K in-game screenshots: cartoon Mario `♪`/`♫` notes, giant neon octagon rings, floating fluorescent hot-dog firebars, floating pixel confetti/dead-pixel specks, and neon LED gaming lightstrips!

---

## 2. MANDATORY TWO-STAGE WORKFLOW (`W1 Silhouette` -> `W2 Final`)

### Stage 1 (`W1` — Pure Sculpted Silhouette & Flat-Palette Blockout, ~2–4 min)
- Build the complete sculpted pure-cube geometry + flat/clean palette color blocking across ALL key silhouettes (e.g., Sheathed/Dormant, Drawn, Charged/Transformed/Folded).
- Do **NOT** waste time writing detailed pixel-art shaders, 8-frame emissive flipbooks, or full 24fps polish animations yet!
- Output `Model/<Weapon>_W1.bbmodel` + `Preview/w1_silhouette_sheet.png` (clean multi-angle + key-state sheet clearly showing Front `+Z`, Rear `-Z`, Side/Edge profile, Hero 3/4, and Transformed/Folded/Charged silhouette at crisp resolution).
- **STOP and hand over to `Gemini Neon (High)` Art Director** for direct side-by-side comparison against the 4K in-game screenshots.

### Stage 2 (`W2` — Final Hand-Crafted PBR Textures + Authentic Animations, ONLY after `W1 PASS`)
- Once `Gemini Neon (High)` approves the W1 silhouette & proportions, add hand-crafted De-AI 6-channel PBR pixel textures (`4 px/BB`, `pad >= 2 px`, `det > 0`, `0` UV overlaps, `0` non-glowing emission leaks) and authentic 24fps animations (`0.0 BB` exact joins).
- Output `Model/<Weapon>_V2.bbmodel`, `Textures/*`, `Preview/{pbr_hero.png, showcase_sheet.png, morph_strip.png, pbr_channels_sheet.png, deai_metrics.json}`, and `README.md`.
- **ZERO defensive programming**: NO custom SAT provers, NO double-run SHA256 determinism harnesses! Run your script cleanly until all deliverables succeed and visually inspect every preview before concluding.
