# Lightning Bugs

* [Lightning Bugs low-battery policy](power-policy.md) - When the firmware stops showing and sleeps to protect the unprotected cell: thresholds, confirmation, wake window and USB handling.
* [Lightning Bugs sync design](sync-design.md) - How devices share a time base over SWD: the RAM sync block, anchor, rate correction and beat grid, and what accuracy to expect.
* [Hourly resync, visit log and report](hourly-resync-and-log.md) - The routine visit workflow: first sync, `resync` each time you plug in, the JSONL log, temperature capture and `report`.
* [Sync block wire format and compatibility](wire-format-and-compat.md) - How a unit reports its wire format, firmware version and model, and how the host reads any version through lb_catalog.py.
* [Sketch ids](sketch-ids.md) - Which header byte says which sketch a unit runs, the id <-> sketch table, and how a sketch gets its own version.
* [Units](units.md) - The units we flash (all regular Pulse X, sealed), the shared canary/restore policy, and a log for each unit in [units/](units/index.md).
* [Effects and per-unit slots](effects-and-slots.md) - How a unit gets a slot in a row and an effect at sync time, the effect table, the chaser and the left-to-right wipe.
* [Mapping LEDs from photos with lb_hash](mapping-leds-from-photos.md) - How to find which frame byte is which LED in a pane from 8 binary-coded photos: shooting protocol, the decode tool, quality checks, lessons, and how to repeat it on another unit or layout.
* [Multi-unit simulator](simulator.md) - An offline page that plays the real effects on any arrangement of units, and how its frames are checked against the firmware.

* [Plan: curved-body geometry](plan-curved-geometry.md) - A plan for another session: make the wipe and the simulator follow the display's wrap around the vape; inputs still needed from the owner.

## Review
* [Code review, 2026-11-19](../../lightning_bugs/assessments/2026-11-19-code-review/index.md) - Its own OKF bundle: four defects fixed, three open, plus hardware and tooling risks.

The original assessments (`toolchain.md`, `swd-recovery.md`, `py32c642-prior-art.md`, the 2026-11-17 session checkpoint) stay in
[`lightning_bugs/assessments/`](../../lightning_bugs/assessments/) as dated history; code comments refer to them. Their lasting content
is in [tooling](../tooling/index.md) and [references](../references/index.md).
