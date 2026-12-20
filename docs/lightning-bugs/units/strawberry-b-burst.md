---
type: Reference
title: "Unit log: Strawberry B-Burst"
description: "History of Strawberry B-Burst (09-5c438500): dump, flashes, restore and the power-cable wake quirk."
tags: [lightning-bugs, units, strawberry-b-burst]
generated: { by: "claude-code/claude-sonnet-5-5", at: "2026-12-20T00:00:00Z" }
sources:
  - id: owner
    resource: conversation with the units' owner, 2026-12-19
    title: Owner's statement of models and names
  - id: units-doc
    resource: /lightning-bugs/units.md
    title: Units (the former single listing this log was split from)
---

| | |
|---|---|
| Name | Strawberry B-Burst |
| Short UID | `09-5c438500` (UID `4a355041093736385c438500784c0547`) |
| Model | Geek Bar Pulse X, sealed; same stock image as Blackberry Blueberry (identical outside the data page), so layout `sketch` |
| State (2026-12-20) | Firmware 0.6.0, build `b649318f`; slot 0 of 3, wipe |

**Wake quirk (owner, 2026-12-19):** its slide switch no longer wakes it. From stock firmware it must be woken with the power cable (USB), so its probe/`--wait` sessions must be started with the cable plugged in. Our firmware also wakes on the switch edge as well as on USB, so if this unit ever enters the low-battery sleep, plugging in USB is the way back out. Whether the switch is broken or the unit differs is not known.[^owner]

## Log

- **2026-12-19, stock flash dumped:** 65536 B, 2 identical reads, sha256 `462432eecb2766bbb3f076ffd50fcb6d2420788ff7742c6a14c553e34d9ba7a6`, connected on poll attempt 1 after reversing the harness. Copy held by the owner, checksum verified.
- **2026-12-19, flashed** with 0.6.0 (build `8ea67d6c`), from a detached checkout at the tested commit `8ea67d6`, and synced as slot 1 of 3 with the wipe.
- **2026-12-19, restored to stock** from its own dump: 5 sectors erased and programmed, 40 KB already identical. Read back (cable wake, connected on poll attempt 250): the code is identical to the image, and its data page hash (`16f22c05abdf…`) is the same as before the restore.
- **2026-12-19, the "current row" at that time:** slot 1, `wipe`, `--nslots 3`, a show every 15 s.
- **2026-12-20:** flashed with 0.6.0, build `b649318f` (commit `b649318`), woken with the power cable; all three SWD reconnect checks passed. Synced as **slot 0 of 3**, `wipe`, a show every 15 s, 60 s fit: rate -745 ppm, residual 0.76 ms RMS. `status` confirms wipe, slot 0 of 3, layout `sketch`. Not watched by eye yet.

[^owner]: Owner's statement of models and names
