---
type: Procedure
title: "Multi-unit simulator"
description: "Open lb_sim.html to see the real light-show effects on several units in any arrangement; how it is generated and how its frames are checked against the firmware."
tags: [lightning-bugs, simulator, effects, wipe]
generated: { by: "claude-code/claude-sonnet-5-5", at: "2026-12-19T00:00:00Z" }
sources:
  - id: sim
    resource: https://github.com/studcavity/Vape-Hacks/tree/main/lightning_bugs/sim
    title: lightning_bugs/sim (lb_effects.js, lb_sim.template.html)
  - id: coords
    resource: https://github.com/studcavity/Vape-Hacks/blob/main/docs/display/pulsex-sketch-coords.csv
    title: pulsex-sketch-coords.csv (our approximate LED positions)
---

`lightning_bugs/sim/lb_sim.html` is one self-contained file: open it in any browser, no server and no network.[^sim] It draws several Pulse X units, each LED at its
position from [our coordinates](../display/pulsex-sketch-layout.md), and plays the show's effects (comet, chaser, wipe) on them.

- **Arrangement.** Presets (row at the firmware's spacing, wide row, column, grid, ring, row with alternate units upside down), or drag units, edit x, y and rotation
  in the table, add or remove units. Each unit also has a **layout** (its LED numbering: `sketch` or `pnb`, see [revisions](../hardware/revisions.md)); a unit whose layout has no LED positions plays the comet during a wipe, as the firmware does. Up/down arrows renumber slots; "Slots by x" sorts them left to right.
- **Views.** *Front* (default) draws each unit as its body seen from the front, LEDs placed on the glass from the owner's flattened-pane scan (29 mm flat left, half circle, 13 mm flat right; ring centred on the front), those facing away squeezed and dimmed, a **viewing-angle slider** to look along the flats, and a dashed line where the wipe's bar is on the glass. *Top-down* is a plan of the row: the glass drawn as a blue line, the LEDs along it and the wipe plane crossing it (only position along the row matters there). *Flat sketch* is the old unrolled drawing. The geometry is [documented](../display/pulsex-body-geometry.md) and only affects drawing: LED positions come from the scan, matched to the sketch's byte numbers (see that page for what is verified), and the wipe is still the firmware's constant-speed sweep of the flat sketch.
- **Playback.** Pause, scrub step by step, speed 0.25 to 2x, and the dark gap between shows (set it to your `--every` minus the show length).
- **What it can and cannot show.** The firmware knows a unit's **slot** and the **slot count** only, never where units are. The page feeds each unit exactly those two
  numbers, so it shows what the units will really do. A wipe over units that are not a left-to-right row at about 52 mm (5.2 radii) looks wrong, and the page says so; that is the
  firmware, not a bug in the page. Positions are approximate (read by eye from a hand-drawn sketch), and colours are indicative (digits, X, bolt and droplet blue; halo and dot
  fields green).

**Files.** `lb_effects.js` mirrors the effects with integer arithmetic identical to the C. `lb_data.js` and `lb_sim.html` are **generated**: `python3 lightning_bugs/tools/gen_sim.py`
reads the coordinates CSV, `tools/body_geometry.py` and `docs/display/pulsex-scan-positions.csv` (where LEDs sit on the body, for drawing), `pulsex_map.h`, `matrix_map.h` (the breathe table) and the `#define`s in `lightning_bugs.ino`, so nothing is typed in twice; `--check` fails if
they are stale. After changing an effect or the CSV, regenerate and commit all three.

**Tests.** `lightning_bugs/tests/test_lb_sim.py` compiles the real sketch natively, dumps every frame of every effect for 1, 3 and 6 units and every slot, and requires
`lb_effects.js` (run under node) to match byte for byte. It also checks the generated files are current, the page is offline, and its scripts parse. Needs `node` and
`g++`; skipped without them. The page's UI itself was checked in headless Chromium (no console errors, screenshots of the front, top-down and flat views); that check is not part of the test suite. The dashed wipe line and the facing shading are drawn only (the line comes from `wipeHead()` and a table of glass positions, which the tests do not compare).

[^sim]: lightning_bugs/sim (lb_effects.js, lb_sim.template.html)
