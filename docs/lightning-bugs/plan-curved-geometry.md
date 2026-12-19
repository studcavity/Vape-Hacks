---
type: Procedure
title: "Plan: curved-body geometry for the wipe and the simulator"
description: "A self-contained plan for another session: model the vape's wrapped display, make the wipe travel in physical space, and draw the curved body in the simulator. Lists the inputs still needed from the owner."
tags: [lightning-bugs, plan, geometry, simulator, wipe]
generated: { by: "claude-code/claude-sonnet-5-5", at: "2026-12-19T00:00:00Z" }
sources:
  - id: sim
    resource: https://github.com/studcavity/Vape-Hacks/tree/main/lightning_bugs/sim
    title: lightning_bugs/sim (simulator, current flat model)
  - id: coords
    resource: https://github.com/studcavity/Vape-Hacks/blob/main/docs/display/pulsex-sketch-coords.csv
    title: pulsex-sketch-coords.csv (flat u,v per LED)
  - id: wipe
    resource: https://github.com/studcavity/Vape-Hacks/blob/main/lightning_bugs/firmware/lightning_bugs/lightning_bugs.ino
    title: lightning_bugs.ino (wipeRender, WIPE_PITCH)
---

**Status: done in part, 2026-12-19, branch `05-curved-geometry`: the simulator draws the curved body ([body geometry](../display/pulsex-body-geometry.md)). The owner rejected steps 3 and 4 (a wipe tied to physical x): he watches from the left and at 45 degrees, wants the constant speed of the flat sweep, and wants the sketch placed by translation and one uniform scale only (and now treats the sketch as not to scale), so the firmware is unchanged.** The plan below is kept as written, for its rationale.

# Problem

The display is a flat picture on the sketch, but on the vape it **wraps around the body**. The wipe (effect id 2) sweeps a bar across the flat coordinates `u` of the sketch, so on a real row it does not look like one bar moving
through space: LEDs on the curved sides are foreshortened or face away from the viewer, and the bar appears to speed up, bunch up or vanish near the edges. The owner reported that "the wave doesn't show quite as cleanly as it could"
(2026-12-19, after watching three units in a row). The simulator also draws a flat rectangle per unit, so it cannot show this.

# What exists now (read these first)

- LED positions: `docs/display/pulsex-sketch-coords.csv`, columns `sketch_id,u,v,region,confidence`. `u` is right, `v` is **down**, 1.0 about one halo-ring radius, origin at the ring centre. Our own reading of a hand-drawn sketch; confidence B/C rows are shaky. See `docs/display/pulsex-sketch-layout.md`.
- `lightning_bugs/tools/gen_sketch_pos.py` turns the CSV into `firmware/lightning_bugs/sketch_pos.h` (`SKP_U`, `SKP_V` in hundredths of a radius). `lb_sweep` and the show both include it.
- `wipeRender` in `firmware/lightning_bugs/lightning_bugs.ino` uses `SKP_U[i] + slot * WIPE_PITCH` (`WIPE_PITCH` 520 = 5.2 radii centre to centre, `WIPE_SPEED` 10, `WIPE_TAIL` 70, `WIPE_LEAD` 6, 20 ms steps).
- `lightning_bugs/sim/lb_effects.js` mirrors every effect with identical integer maths; `tools/gen_sim.py` generates `sim/lb_data.js` and `sim/lb_sim.html` from the CSV and the firmware headers; `tests/test_lb_sim.py` compares every frame of every effect against the firmware compiled natively (`tests/fake_arduino/effects_driver.cpp ... dump`). Needs `node` and `g++` (`sudo apt-get install nodejs`).
- The simulator was checked once in headless Chromium (Playwright in a throwaway venv outside the repo); there is no UI test in the suite.
- Related design: [Hardware and stock-firmware revisions](../hardware/revisions.md). The LED numbering differs between stock images (S and J); this plan is written for **S-numbered** units (the canary Orange and Blackberry Blueberry). `pnb`-layout units (pink&blue) have no positions at all yet.

# Inputs needed from the owner (not yet provided)

Ask for these first; do not guess them. Photos can be pushed into the sandbox with `incus file push photo.jpg keen-wiles/home/ubuntu/Vape-Hacks/lightning_bugs/sim/`.

1. The body's cross-section in mm: width, thickness and corner radii (a top-down photo or a traced outline next to a ruler is enough).
2. Which stretch of the perimeter the display covers (an angle or an arc length) and the window's height in mm.
3. How the sketch maps onto that surface: are the sketch's left and right edges the wrapped edges, and which way is up (mouthpiece end)?
4. How the units stand for the show (upright, side by side, viewed from the front?) and the real centre-to-centre spacing used so far (the firmware assumes 5.2 radii).
5. Whether all three units share one body shape (pink&blue's stock image is a Jam image, so its body may differ).

# Steps

1. **Record the geometry** in `docs/display/pulsex-body-geometry.md` (our own words, sources and confidence stated, owner's photos named). Model the cross-section as a parametric rounded rectangle (or a polyline) and the display as an arc-length interval `[s0, s1]` on its perimeter and a height range. Calibrate the scale with one known dimension (halo-ring diameter or window width in mm).
2. **Map each LED to 3D.** A script `tools/gen_body_positions.py` reads the CSV and the geometry and writes per-LED physical `x` (along the row, as seen by the viewer), `y` (depth), `z` (height) in mm, plus the outward normal. Add them to the generated data, never hand-edit. Note which LEDs face away from a front viewer (`normal . view < 0`).
3. **Change the wipe to physical x.** Generate `SKP_X` (hundredths of a radius or millimetres, pick one and say which) into `sketch_pos.h`; make `wipeRender` use it and make `WIPE_PITCH` the physical centre-to-centre spacing. Decide and document what happens to LEDs facing away (lit with their physical x, or skipped). Keep the old flat behaviour available only if the owner wants it, because every added option is a firmware size and test cost. Check flash use (`Sketch uses ...`, limit 65536; about 19.6 KB now).
4. **Mirror it in `sim/lb_effects.js`** and extend `tests/test_lb_sim.py` so the frames still match the firmware exactly (the existing parametrised test covers new effects automatically if the effect table is the same).
5. **Draw the body in the simulator.** At least a front orthographic projection with foreshortening and hidden LEDs, units placed on a floor line, each with a yaw; ideally also a top-down view of the cross-sections and the arrangement. Keep the file self-contained and offline. No Claude Artifacts: the owner does not want them (see the repo's `docs/lightning-bugs/simulator.md`).
6. **Bump the firmware** (`lb_version.h`, minor for a new behaviour; update the test that pins the version in `tests/test_lb_sketches.py`), add the effect semantics to `docs/lightning-bugs/effects-and-slots.md` and `simulator.md`, and add a line to `docs/log.md`.
7. **Verify:** full suite; screenshot the simulator in headless Chromium (Playwright from a venv outside the repo); then, with the owner, watch three units in a row and compare with the simulator.

# Rules that will bite you

- The sealed-unit flash gate requires the **exact binary that passed on the canary**, and the binary embeds the git commit it was built from. Any commit after the canary flash makes a sealed unit refuse the build. Flash the canary (Orange) from the commit you want to ship, commit nothing afterwards, then flash the others from that same commit (detached checkout if needed). See `docs/lightning-bugs/units.md`.
- First plug-in or moved harness: run the quick read-only connect check (`lb_flash.py options --poll --timeout 20`, or `lb_sync.py info`) before anything long; if SWD fails, reverse the USB-C harness first (repo `CLAUDE.md`).
- Never modify the `PY*` upstream folder. Do not commit `.bin` files. Test runs use `--every 15 --duration 60`.

# Done looks like

The wipe crosses a row of three real units as one smooth bar; the simulator's curved view agrees with the photos and with what the owner sees; every frame the simulator draws is still tested equal to the firmware's; the geometry doc states its sources and confidence.

# Open questions and options

- Physical x versus a viewing-angle weighting: a bar that fades LEDs by how much they face the viewer may look better than a hard x sweep. Try x first; add weighting only if the owner asks.
- Whether the wipe should be viewed from the front only, or also work when the row is viewed from other angles, is for the owner to decide.
