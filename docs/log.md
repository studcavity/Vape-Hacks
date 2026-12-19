## 2026-12-19

- Curved-body geometry (branch 05): owner gave the body (29 x 58 x 76 mm, semicircular front, glass 29 mm flat + half circle + 13 mm flat) and a flattened-pane scan, and said the third-party sketch is not to scale. The simulator draws a stand-in placement (ring centred on the front, one uniform scale of 15.1 mm per unit) with a front view (viewing-angle slider), a top-down plan and the flat view; `display/pulsex-body-geometry.md` records the model. Earlier attempts (a wipe sweeping projected x, a stretched sketch, 10 mm per unit, a fit to the glass ends) were rejected by the owner; the firmware wipe is unchanged (constant speed over the flat sketch). Next: positions from the scan.
- Blue Rancher: could not be dumped yet (wiggly USB-C port; woken only by the power cable then swapped for the harness). Orange confirmed the probe and harness are fine. Procedure for cable-woken units added to `tooling/swd-wiring.md`.
- Strawberry B-Burst (`09-5c438500`) flashed with 0.6.0 and synced as slot 1 of 3 (wipe). Row: Orange 0, Strawberry 1, Blackberry Blueberry 2.
- Dumped Strawberry B-Burst (same stock image as Blackberry Blueberry; owner holds a verified copy). Its slide switch no longer wakes it: wake with the USB cable.
- pink&blue restored to its stock firmware from the verified dump (read-back byte-identical). Blackberry Blueberry's `sketch` layout confirmed by eye. pink&blue's bytes 105 to 143 are all on the right.
- Rolled firmware 0.6.0 (build 8ea67d6c) out to all three units; pink&blue was the canary for it. Orange's quick-sync rate varies a lot between runs (+254 to +2441 ppm).
- A unit's layout is now stored in its own flash config sector (`lb_flash.py set-layout`, firmware reads `lb_config.h` first thing), so the pre-sync blink and boot spinner light the right LEDs; the pnb ring is listed clockwise (its bytes run counterclockwise).
- pink&blue run with `lb_sweep` (J band): digits, bolt, droplet, centre match upstream; the ring table does not. `lb_scan` flashed to map it byte by byte.
- Renamed the second layout `jam` -> `pnb` (pink&blue): its identity (repackaged Jam or a third revision) is unknown.
- Firmware 0.6.0: LED layouts (`sketch`, `pnb`) selected at sync time (`--layout`, `show_cfg` bits 24..31); `lb_flash.py dump` classifies the stock image, `classify FILE` does it offline; registry in `lb_catalog.py`, doc in `hardware/revisions.md`.
- Wrote `lightning-bugs/plan-curved-geometry.md`, a plan for modelling the vape's wrapped display (not started).
- Compared the stock dumps: pink&blue is upstream's Jam image (LED numbering J), Blackberry Blueberry is a different image with the sketch numbering (S). New `hardware/revisions.md`.
- `tooling/swd-wiring.md`: reversing the USB-C harness is the first thing to try when a unit stops answering SWD.
- Dumped the stock flash of pink&blue and Blackberry Blueberry (both verified and copied out by the owner); recorded in `lightning-bugs/units.md`.
- Owner: the canary ("Orange Fucking Fab"), pink&blue and Blackberry Blueberry are regular Pulse X, not Jam, and all sealed. Reworded the display docs (the sketch numbering is the Pulse X's; upstream's tables are the Jam's, untested) and added `lightning-bugs/units.md`.
- Wipe effect (id 2, firmware 0.5.0) and the multi-unit simulator `lightning_bugs/sim/lb_sim.html`; `sketch_pos.h` moved next to the show so both use it. Test runs: `--every 15`.
- `display/led-frame-layout.md` rewritten to the confirmed numbering; the light show now draws the 14-sector halo and X logo (`pulsex_map.h`), firmware 0.4.1, comet 6.3 s. `lb_sweep` S confirmed by the owner.
- `display/`: canary spot checks (bytes 16, 28, 40) match the third-party numbering, not upstream's tables; `led-frame-layout.md` now warns.
- `display/pulsex-sketch-layout.md`: first canary result from `lb_scan`: one byte = one LED, value = brightness (not bit-addressed).
- `lightning-bugs/sketch-ids.md`: sketch id (bits 8..15 of header word `fw_flags`) with a registry in `lb_catalog.py`; the probes now report their own version (0.1.0) instead of borrowing 0.90/0.91. No wire-format change.
- `tooling/led-probe-firmware.md`: the `lb_scan` and `lb_sweep` probe firmwares, `lb_flash.py --sketch`, and how to read the results (not yet run on a unit).
- `display/pulsex-sketch-layout.md` and `pulsex-sketch-coords.csv`: our own approximate LED positions read from the sm2013-vapehack sketch; records the numbering conflict with our byte map.

## 2026-12-08

- `lightning-bugs/effects-and-slots.md`: per-unit slot and effect table (chaser); `show_cfg` word amends wire format 4.0.

## 2026-11-19

- Converted the lasting parts of `toolchain.md`, `swd-recovery.md` and `py32c642-prior-art.md` into `tooling/` and `references/`; linked the migrated code-review bundle from `lightning-bugs/`. The 2026-11-17 checkpoint was only mined for the canary's option bytes.
- `references/pdf-sources.md`: noted that `poppler-utils` is pre-installed once the deps-file change merges.
- Created the bundle: hardware, display, firmware, lightning-bugs, tooling and references.
- Recorded the first PDF findings (UID, factory config, Vrefint range) in `references/`.
