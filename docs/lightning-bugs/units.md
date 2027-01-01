---
type: Reference
title: "Units"
description: "The units we flash (all regular Geek Bar Pulse X, sealed) with links to each unit's own log, plus the shared policy: canary, restore to stock and the flash gate."
tags: [lightning-bugs, units, canary, pulse-x]
generated: { by: "claude-code/claude-sonnet-5-5", at: "2026-12-19T00:00:00Z" }
sources:
  - id: owner
    resource: conversation with the units' owner, 2026-12-19
    title: Owner's statement of models and names
  - id: flash-py
    resource: https://github.com/studcavity/Vape-Hacks/blob/main/lightning_bugs/tools/lb_flash.py
    title: lb_flash.py (canary-first policy, .lb_canary.json)
---

All our units are (as far as we know) regular **Geek Bar Pulse X** (not the Pulse X **Jam** that the upstream project targets), and all are **sealed**.[^owner]
Each unit has its own history in [units/](units/index.md); this page keeps what applies to all of them.

| Name (owner's) | Short UID | State (2026-12-20) | Log |
|---|---|---|---|
| Orange Fucking Fab | `18-54bdc600` | **The canary.** 0.6.0 `b649318f`, slot 2 of 3, wipe | [log](units/orange-fucking-fab.md) |
| Blackberry Blueberry | `0d-59b10b01` | 0.6.0 `b649318f`, slot 1 of 3, wipe | [log](units/blackberry-blueberry.md) |
| Strawberry B-Burst | `09-5c438500` | 0.6.0 `b649318f`, slot 0 of 3, wipe; wakes only from the power cable when on stock | [log](units/strawberry-b-burst.md) |
| pink&blue | `0c-567f4f00` | Stock firmware (its image is upstream's *Jam* image, layout `pnb`) | [log](units/pink-and-blue.md) |
| Blue Rancher | not read yet | Untouched, no dump | [log](units/blue-rancher.md) |
| Peach Jam | `15-4ce8b200` | Stock image is upstream's Jam image (layout `pnb`, like pink&blue); flashed 2026-12-20 with 0.6.0 `b649318f`, layout stored; `lb_scan` agrees with `pnb`; currently running the `lb_hash` probe | [log](units/peach-jam.md) |

**Current row (2026-12-20):** slot 0 Strawberry B-Burst, slot 1 Blackberry Blueberry, slot 2 Orange, all `wipe`, `--nslots 3`, a show every 15 s, flashed with 0.6.0 build `b649318f` (commit `b649318`). The row of 2026-12-19 (Orange, Strawberry, Blackberry; and the owner's earlier plan with pink&blue in slot 1) is in the unit logs.

**Restoring a unit to stock: `lb_flash.py restore IMAGE`** (owner's plan, 2026-12-19: put every unit back on stock firmware before leaving the project for a while, for reliable sleep). `IMAGE` is a full 64 KB dump
of a unit with the **same stock image** (`classify` says which; the image must be a registered one). Our flash only wrote the first 20 KB, so a unit's own data page (`0xF000`+, `aa 55 aa 55 <counter> 78 56 34 12` records)
is intact and must stay: `restore` writes only `0x0000` to `0xEFFF` of the image (`pyocd flash`, not `lb_flash.py flash`, which refuses stock code), reads the whole flash back, and fails unless the code equals the image
and the data page is byte-for-byte what it was before. `--dry-run` only reads and reports how many bytes differ (expect them all inside the first 20 KB). A unit with no dump of its own can take another unit's image of the
same family: the images are identical outside the data page (Blackberry Blueberry and Strawberry B-Burst share one; Orange does too, see its log). `restore` polls for the unit after writing (`--verify-wait`, wake it then) so the read-back happens, and does the whole read inside the one polled session (a stock unit closes its SWD window within a moment of answering; a poll that only reads one word loses the race). After a restore the unit is stock again: it answers
SWD only in short windows after waking (`--poll`/`--wait`).

**What "canary" means here.** `lb_flash.py` flashes a sealed unit only with a build that has already passed on the canary (recorded by hash in the git-ignored `.lb_canary.json`).[^flash-py]
Because the canary and the new units are the same model, a canary pass is meaningful for them. It would not be for a Jam. The record lives in the sandbox, so a fresh sandbox has none: flash the canary first.

**Checked on a Pulse X (the canary):** the MCU is a PY32F030 flashed as `py32f030x8`; the PLS916H display protocol works; the LED numbering is the third-party Pulse X sketch's, not upstream's
([layout](../display/led-frame-layout.md)).

**Decision (owner, 2026-12-19):** with the backups safe, the new units get the show without first running the README's canary-only power checks below. The risk is accepted, not removed.

**Not checked (README's canary-only list):** that "USB input" follows plugging, that each slide-switch position wakes the unit from sleep, that SWD and `millis()` are right after a wake, and that the 3.71 V
low-battery latch behaves. Until they are, a sealed unit is exposed to the USB floor (3.40 V up to 0.6.0, 3.66 V from 0.6.1) as its only protection if one of the assumptions is wrong.

The dumps live outside this repo (`backups/*.bin` is git-ignored and the sandbox is ephemeral); the owner holds them. An early comparison of two dumps (the original note did not name which) found both start with the same stack pointer (`0x20000a78`) and reset vector (`0x080000d9`), are about 61.5 KB long, and differ in about 27,700 bytes, so they are not identical images.

**Flashing from a fixed commit.** The sealed-unit gate wants the exact canary-tested binary, and the binary embeds the git commit it was built from, so any commit after the canary flash makes it stale. Flash the canary from the commit you want to ship, commit nothing before the other flashes (or flash from a detached checkout at that commit).

**A Pulse X Jam** is untested: its LED numbering may follow upstream's tables, and the show would then draw the wrong LEDs. Add a model id before flashing one (`lb_catalog.py`), and run `lb_sweep` (MID band, J) on it first.

[^owner]: Owner's statement of models and names
[^flash-py]: lb_flash.py (canary-first policy, .lb_canary.json)
