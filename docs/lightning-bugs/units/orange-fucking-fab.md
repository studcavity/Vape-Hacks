---
type: Reference
title: "Unit log: Orange Fucking Fab"
description: "History of Orange Fucking Fab (18-54bdc600), the canary: flashes, restores and observations, newest last."
tags: [lightning-bugs, units, orange,canary]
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
| Name | Orange Fucking Fab |
| Short UID | `18-54bdc600` |
| Model | Geek Bar Pulse X, sealed; sketch-numbering image (layout `sketch`) |
| Role | **The canary** for the [flash gate](../units.md). Wired for SWD. |

A flash backup exists and the owner holds it; it is not in the sandbox.[^owner] Not in the sandbox either: its own stock dump (see 2026-12-19 below).

## Log

- **Before 2026-12-19:** has run `lb_scan`, `lb_sweep`, the light show 0.4.1 and 0.5.0 (comet and wipe watched and correct). Was slot 0 of 3.
- **2026-12-19, clock rate:** quick 60 s syncs gave Orange rate corrections of +496, +254, +1590 and +2441 ppm on successive runs, while the other units stayed within a few hundred ppm. The fit residuals were always small, so the line fits well; the unit's clock rate itself seems to vary between runs (supply, temperature, or the harness powering it are candidates; not investigated). Do a 10-minute `sync` and later `resync` drift reads before trusting the row's timing.
- **2026-12-19, firmware:** ran 0.6.0, build `8ea67d6c` (commit `8ea67d6`). No stored layout record, so it uses `sketch`.
- **2026-12-19, restored to stock** with Blackberry Blueberry's image (Orange's own dump is not in the sandbox). Before writing, a dry run showed Orange's flash from `0x5000` to `0xEFFF` equal to that image byte for byte (only the first 20 KB, our firmware, differed), so the two share a stock image; its own data page (`9b47cade…`) was kept. Read back (slide-switch wake, connected on poll attempt 132): code identical to the image, data page unchanged. Afterwards it slept and stopped answering SWD for the next 60 s, as stock does. The first 20 KB of Orange's own stock code were not recoverable, so that part is the shared image's, not Orange's own.
- **2026-12-19, the "current row" at that time:** slot 0, `wipe`, `--nslots 3`, a show every 15 s.
- **2026-12-20:** canary-flashed with firmware 0.6.0, build `b649318f` (commit `b649318`; canary record `228249e9ff7e`); all three SWD reconnect checks passed. Synced as **slot 2 of 3**, `wipe`, a show every 15 s, 60 s fit: rate +2443 ppm, residual 1.09 ms RMS. Not watched by eye yet.

[^owner]: Owner's statement of models and names
