---
type: Reference
title: "Unit log: Blackberry Blueberry"
description: "History of Blackberry Blueberry (0d-59b10b01): flashes, dump, restore and observations."
tags: [lightning-bugs, units, blackberry-blueberry]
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
| Name | Blackberry Blueberry |
| Short UID | `0d-59b10b01` (UID `413550410d36383159b10b0178010547`) |
| Model | Geek Bar Pulse X, sealed; sketch-numbering image (layout `sketch`) |
| State (2026-12-20) | Firmware 0.6.0, build `b649318f`; slot 1 of 3, wipe |

## Log

- **Before 2026-12-19:** not used before as far as the repo records.[^owner]
- **2026-12-19, flashed** with 0.5.0 (build `813846fc`); slot 2 of 3.
- **2026-12-19, stock flash dumped:** 65536 B, 2 identical reads, sha256 `fb84bcc8dd996d130bdf88c025597d1b8f752b5d818dd93deda7872beab1f582`, poll attempt 513. Copy held by the owner, checksum verified. Its stock image is the one Strawberry B-Burst and Orange share (see [units](../units.md)).
- **2026-12-19, firmware:** ran 0.6.0, build `8ea67d6c` (commit `8ea67d6`). No stored layout record, so `sketch`; that layout was inferred from its stock image and then confirmed by eye (the owner says it looks fine).
- **2026-12-19, restored to stock** with `restore` from its own dump: pyocd erased and programmed the first 20 KB, the rest was already identical, the data page was not touched. The read-back **was not done**: the unit restarted on stock firmware and slept, and the owner chose to skip verifying this one. (`restore` now polls after writing so the read-back happens; see [units](../units.md).)
- **2026-12-19, the "current row" at that time:** slot 2, `wipe`, `--nslots 3`, a show every 15 s.
- **2026-12-20:** flashed with 0.6.0, build `b649318f` (commit `b649318`), woken with the slide switch; all three SWD reconnect checks passed. Synced as **slot 1 of 3**, `wipe`, a show every 15 s, 60 s fit: rate +9 ppm, residual 0.97 ms RMS. `status` confirms wipe, slot 1 of 3, layout `sketch`. Not watched by eye yet.

[^owner]: Owner's statement of models and names
