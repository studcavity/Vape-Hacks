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
| Stock image / layout | **J image (upstream's Jam image), layout `pnb`**, same as pink&blue ([revisions](../../hardware/revisions.md)). Confirmed by eye with `lb_scan` (see the log). |
| State (2026-12-20) | Running the `lb_hash` probe (0.1.0); the show (0.6.0 `b649318f`) with layout `pnb` stored in flash is to be put back |

## Log

- **2026-12-20, added** at the owner's request, to be analysed before any flash: dump it, classify the image, and if it matches neither known image treat it as a new revision (procedure in [revisions](../../hardware/revisions.md)).[^owner]
- **2026-12-20, stock flash dumped:** 65536 B, 2 identical reads, sha256 `0e5fb92082c57ed9e1727ce2fd63a980374404045235f25cddae90a03b8225fc`, connected on poll attempt 1. Held only in the sandbox (`backups/peach-jam.bin`, git-ignored) until the owner copies it out. `classify` says: layout `pnb`, upstream's Jam image, table signature at `0x77FA`. Masked sha256 (data page `0xF000`+ blanked) `c71b0e3dbe97…`, identical to pink&blue and the upstream `backup_flash.bin`. Same stack pointer (`0x20000a78`) and reset vector (`0x080000d9`) as the other images; code ends at byte 30948 (`0x78E4`).
- **2026-12-20, option bytes:** RDP `0xAA` (level 0, no read protection), IWDG/WWDG software, BOR off, no write protection.
- **2026-12-20, flashed** with 0.6.0, build `b649318f` (commit `b649318`, the canary-tested binary, from a detached worktree at that commit because the gate refuses a rebuild at a later commit). All three SWD reconnect checks passed. Then `lb_flash.py set-layout pnb`: read back correctly; after a reset `status` says layout `pnb`, show `comet`, slot unset. Not synced. Its UID was read from `status`.
- **2026-12-20, `lb_scan` byte lap (owner watching), flashed with `--canary` at the owner's request (sealed unit, owner's declaration; probe 0.1.0, build `270ca8e7`):** the owner's reading matches pink&blue's `pnb` byte map through byte 104 (digits, bolt, ring, X, droplet, left side) and, they are fairly sure, 105 to the end too (133 sits below the digits, the rest on the right side, as on pink&blue). So Peach Jam is one mapping with pink&blue: layout `pnb` confirmed by eye, no new revision. An early report in the same session that put the boundaries one byte off was withdrawn by the owner as a misreading. The right side beyond 104 was not checked byte by byte.
- **2026-12-20, owner's statement for bytes 105 to the end (pretty sure, not checked byte by byte):** `pnb`'s layout is what was reported in the session: bytes 105 to 132 are on the right side; byte 133 is one LED that straddles below the bottom digits; and from 134 to the end of the lap it is all right-hand side again.[^owner]
- **2026-12-20, `lb_sweep` flashed** with `--canary` (probe 0.1.0, build `5296873676e5` recorded; three SWD reconnect checks passed). Owner's observations, with the switch in the middle position (HIGH band, "S") and fully on (MID band, "J"):
  - **HIGH band (S, the sketch numbering): scattered**, as expected on a `pnb` unit.
  - **MID band (J, upstream's tables), group walk:** every group up to the outer ring is correct (bytes 0 to 15, 16 to 31, halo ring, halo centre, icons); then everything after it is scattered. (The owner's wording was "up til the outer ring"; whether the outer ring itself was right was not asked.)
  - **Comets:** run **counterclockwise**, and the very last LED in the sequence is on the centre logo, so the table may be off by one. Inference, not observed: upstream's `HALO_MAP` is `33..45, 48, 47, 46`, and byte 45 is an X stroke on a `pnb` unit (12-LED ring, 33 to 44), which fits "off by one at the ring/X boundary" ([revisions](../../hardware/revisions.md)).
  - **Bars and columns:** "somewhat ordered but somewhat not".
  - Same results the notes on pink&blue led us to expect: upstream's tables hold for digits, ring (to within the byte 45 issue), centre and icons, and not for the outer ring, bars and columns.
- **2026-12-20, mask artifacts (owner):** in the `lb_scan` byte lap most bytes in the left and right panes looked like several LEDs lit, because of the silk-screen-like mask over the LEDs; one LED can look like several spots. So spots must be read by code, not counted; this is why `lb_hash` decodes by code ([probes](../../tooling/led-probe-firmware.md)). The owner also said Peach Jam and pink&blue (and not Blue Rancher, which was misattributed and has no dump) share the byte mapping; each unit's mask differs.
- **2026-12-20, `lb_hash` flashed** with `--canary` (probe 0.1.0, sketch id 3, built from the committed tree, canary record `2d1e67eab32a`); three SWD reconnect checks passed. Middle switch position = left pane run, fully on = right pane run. Photos not taken yet.
- **Not known:** whether it is a Pulse X shipping the Jam image or a Jam sold under another name (the dump cannot say, as for pink&blue); the right side (105 to the end) byte by byte (the owner is pretty sure of it, see above). A `pnb` unit has no LED positions, so it plays the comet during a wipe.

[^owner]: Owner's statement that Peach Jam is a new unit to analyse
