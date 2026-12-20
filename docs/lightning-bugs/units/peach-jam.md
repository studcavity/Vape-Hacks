---
type: Reference
title: "Unit log: Peach Jam"
description: "History of Peach Jam: stock flash dump, which known image it carries (upstream's Jam image, layout pnb), and observations."
tags: [lightning-bugs, units, peach-jam]
generated: { by: "claude-code/claude-sonnet-5-5", at: "2026-12-20T00:00:00Z" }
sources:
  - id: owner
    resource: conversation with the units' owner, 2026-12-20
    title: Owner's statement that Peach Jam is a new unit to analyse
---

| | |
|---|---|
| Name | Peach Jam |
| Short UID | `15-4ce8b200` (UID `56345041153833354ce8b200787c0447`) |
| Model | Not stated; assumed a regular Geek Bar Pulse X, sealed, until the dump says otherwise |
| Stock image / layout | **J image (upstream's Jam image), layout `pnb`**, same as pink&blue ([revisions](../../hardware/revisions.md)). Not yet confirmed by eye or `lb_scan` on this unit. |
| State (2026-12-20) | Firmware 0.6.0, build `b649318f`; layout `pnb` stored in flash; not synced, no slot |

## Log

- **2026-12-20, added** at the owner's request, to be analysed before any flash: dump it, classify the image, and if it matches neither known image treat it as a new revision (procedure in [revisions](../../hardware/revisions.md)).[^owner]
- **2026-12-20, stock flash dumped:** 65536 B, 2 identical reads, sha256 `0e5fb92082c57ed9e1727ce2fd63a980374404045235f25cddae90a03b8225fc`, connected on poll attempt 1. Held only in the sandbox (`backups/peach-jam.bin`, git-ignored) until the owner copies it out. `classify` says: layout `pnb`, upstream's Jam image, table signature at `0x77FA`. Masked sha256 (data page `0xF000`+ blanked) `c71b0e3dbe97…`, identical to pink&blue and the upstream `backup_flash.bin`. Same stack pointer (`0x20000a78`) and reset vector (`0x080000d9`) as the other images; code ends at byte 30948 (`0x78E4`).
- **2026-12-20, option bytes:** RDP `0xAA` (level 0, no read protection), IWDG/WWDG software, BOR off, no write protection.
- **2026-12-20, flashed** with 0.6.0, build `b649318f` (commit `b649318`, the canary-tested binary, from a detached worktree at that commit because the gate refuses a rebuild at a later commit). All three SWD reconnect checks passed. Then `lb_flash.py set-layout pnb`: read back correctly; after a reset `status` says layout `pnb`, show `comet`, slot unset. Not synced. Its UID was read from `status`.
- **Not known:** whether it is a Pulse X shipping the Jam image or a Jam sold under another name (the dump cannot say, as for pink&blue); that `pnb` numbering really is right for this unit (needs `lb_scan`/`lb_sweep` after a flash). Check it by eye or with `lb_scan`/`lb_sweep`. A `pnb` unit has no LED positions, so it plays the comet during a wipe.

[^owner]: Owner's statement that Peach Jam is a new unit to analyse
