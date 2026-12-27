---
type: Reference
title: "Unit log: pink&blue"
description: "History of pink&blue (0c-567f4f00), a Pulse X whose stock image is upstream's Jam image: flashes, dump, restore and observations."
tags: [lightning-bugs, units, pink-and-blue,pnb]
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
| Name | pink&blue |
| Short UID | `0c-567f4f00` |
| Model | Geek Bar Pulse X, sealed; its stock image is upstream's *Jam* image (see [revisions](../../hardware/revisions.md)); layout `pnb` |
| State (2026-12-20) | Stock firmware; not in the current row |

## Log

- **Before 2026-12-19:** not used before as far as the repo records.[^owner]
- **2026-12-19, flashed** with 0.5.0 (build `813846fc`); slot 1 of 3.
- **2026-12-19, stock flash dumped:** 65536 B, 2 identical reads, sha256 `91211743388da5ecb9edbd8d8b239a64c6220306d895559ef5658e36eec09298`, connected on poll attempt 65. Copy held by the owner, checksum verified.
- **2026-12-19, under the probes:** it ran `lb_sweep`/`lb_scan` (made the canary for the probe builds by the owner's decision). Upstream's tables are right for its digits, bolt, droplet and centre, wrong for the ring; see [revisions](../../hardware/revisions.md).
- **2026-12-19, disordered LEDs:** the show was drawing the `sketch` numbering on a `pnb`-numbered unit. Firmware 0.6.0 adds layouts; the layout is stored with `lb_flash.py set-layout pnb`. It then plays the comet (no positions yet, so no wipe). Seen on it: the ring runs in order, the X breathes once per lap, nothing stray; the pre-sync blink lit the bottom digits until the layout was stored in flash.
- **2026-12-19, firmware:** ran 0.6.0, build `8ea67d6c` (commit `8ea67d6`), the canary for that build (the owner's choice), with layout `pnb` stored in its flash.
- **2026-12-19, row order (owner):** left to right = slot: 0 Orange, 1 pink&blue, 2 Blackberry Blueberry (`--nslots 3`).
- **2026-12-19, restored to stock** from the verified dump with `pyocd flash` (not `lb_flash.py flash`, which rejects a stock image because stock code contains flash-unlock keys). A read-back was byte-identical to the dump (sha256 `91211743…`, including the data page), so the layout config sector is gone too. It is a normal stock unit again: SWD only answers in short windows after waking it, so use `--poll`/`--wait`. Reason: the owner has two more units to try, and decided not to give cross-effect synchronicity (a `pnb` unit playing its comet in time with a neighbour's wipe) its own mechanism: effects stay independent.

[^owner]: Owner's statement of models and names
