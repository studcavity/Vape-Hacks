---
type: Reference
title: "Sketch ids"
description: "Which byte of the sync block header says which sketch a unit runs, the id <-> sketch table, and how a sketch gets its own version."
tags: [lightning-bugs, wire-format, sketches, firmware]
generated: { by: "claude-code/claude-sonnet-5-5", at: "2026-12-19T00:00:00Z" }
sources:
  - id: catalog
    resource: https://github.com/studcavity/Vape-Hacks/blob/main/lightning_bugs/host/lb_catalog.py
    title: lb_catalog.py (SKETCHES)
  - id: version-h
    resource: https://github.com/studcavity/Vape-Hacks/blob/main/lightning_bugs/firmware/lightning_bugs/lb_version.h
    title: lb_version.h (LB_SKETCH_ID and the version defaults)
  - id: sync-h
    resource: https://github.com/studcavity/Vape-Hacks/blob/main/lightning_bugs/firmware/lightning_bugs/lb_sync.h
    title: lb_sync.h (header words)
---

Every firmware under `lightning_bugs/firmware/` that includes `lb_sync.h` carries the same sync block, so `lb_sync.py info`
can read any of them. The block header says which one it is: **bits 8 to 15 of header word 6 (`fw_flags`) are the sketch id**
(one byte). Bit 0 of the same word is still "built from a dirty tree"; all other bits are 0.[^sync-h]

Word 4 (`fw_version`) is then **that sketch's own version**. The light show is 0.4.x; `lb_scan`, `lb_sweep` and `lb_hash` each started
at 0.1.0 and move independently. `info` prints the sketch name for any sketch other than the light show:
`firmware 0.1.0 (sketch lb_scan, build abb4b4f9), wire format 4.0`.

| id | Sketch | What it is |
|---|---|---|
| 0 | `lightning_bugs` | the synchronized light show (default; also what any build from before this field reports) |
| 1 | `lb_scan` | LED probe: which LED does frame byte N (and bit B) light |
| 2 | `lb_sweep` | LED probe: spatial sweeps under two byte-mapping hypotheses |
| 3 | `lb_hash` | LED probe: binary-coded subsets of one pane, photographed to map many LEDs at once |

The table is kept in `host/lb_catalog.py` (`SKETCHES`); `tests/test_lb_sketches.py` checks it against this page, the directories
under `firmware/`, and the `#define LB_SKETCH_ID` in each sketch.[^catalog]

**Adding a sketch.**

1. Pick the next unused id; never reuse or renumber one, because logs and flashed units hold the old meaning.
2. Add it to `SKETCHES` in `lb_catalog.py` and to the table above.
3. In the new `firmware/<name>/<name>.ino`, before including `lb_sync.h` (directly or through a shared header), define `LB_SKETCH_ID` and
   `LB_FW_MAJOR`, `LB_FW_MINOR`, `LB_FW_PATCH` (that sketch's own version). Without them a sketch would claim to be the light show.[^version-h]
4. Build it with `lb_flash.py --sketch <name> build`. After a flash, `lb_flash.py` fails if the unit reports a different sketch id than the
   binary it just wrote.

**What the version means for the host.** A `Firmware(min=...)` requirement in `lb_catalog.py` is about the light show's history, so it only
constrains sketch 0. Other sketches are taken to be built from the library current at their own version; if one ever is not, give it a
rule of its own with `Firmware(..., sketch=N)`. See [wire format](wire-format-and-compat.md).

[^sync-h]: lb_sync.h (header words)
[^catalog]: lb_catalog.py (SKETCHES)
[^version-h]: lb_version.h (LB_SKETCH_ID and the version defaults)
