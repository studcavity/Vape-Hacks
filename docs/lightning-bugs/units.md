---
type: Reference
title: "Units"
description: "The physical units we flash: all regular Geek Bar Pulse X, all sealed; which one is the canary and what has been checked on which."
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

All three units are regular **Geek Bar Pulse X** (not the Pulse X **Jam** that the upstream project targets), and all are **sealed**.[^owner]

| Name (owner's) | Short UID | Model | State |
|---|---|---|---|
| Orange Fucking Fab | `18-54bdc600` | Pulse X | **The canary.** Wired for SWD; a flash backup exists (owner holds it). Has run `lb_scan`, `lb_sweep`, the light show 0.4.1 and 0.5.0 (comet and wipe watched and correct). Slot 0 of 3. Sketch-numbering family. |
| pink&blue | `0c-567f4f00` | Pulse X (its stock image is upstream's *Jam* image, see [revisions](../hardware/revisions.md)) | Not used before as far as the repo records. Flashed with 0.5.0 (build `813846fc`) on 2026-12-19; slot 1 of 3. **Stock flash dumped 2026-12-19** (65536 B, 2 identical reads, sha256 `91211743388da5ecb9edbd8d8b239a64c6220306d895559ef5658e36eec09298`, connected on poll attempt 65). Copy held by the owner, checksum verified. |
| Blackberry Blueberry | `0d-59b10b01` | Pulse X (sketch-numbering image) | Not used before as far as the repo records. Flashed with 0.5.0 (build `813846fc`) on 2026-12-19; slot 2 of 3. **Stock flash dumped 2026-12-19** (65536 B, 2 identical reads, sha256 `fb84bcc8dd996d130bdf88c025597d1b8f752b5d818dd93deda7872beab1f582`, poll attempt 513). Copy held by the owner, checksum verified. |

**Firmware (2026-12-19):** all three units run 0.6.0, build `8ea67d6c` (commit `8ea67d6`), canary-tested on pink&blue (the owner's choice for this build). pink&blue has layout `pnb` stored in its flash (`lb_flash.py set-layout pnb`); Orange and Blackberry Blueberry have no stored record, so they use `sketch`. Blackberry Blueberry's `sketch` layout was inferred from its stock image and then confirmed by eye (the owner says it looks fine).

**Clock rate (watch this):** quick 60 s syncs gave Orange rate corrections of +496, +254, +1590 and +2441 ppm on successive runs, while the other two stayed within a few hundred ppm. The fit residuals were always small, so the line fits well; the unit's clock rate itself seems to vary between runs (supply, temperature, or the harness powering it are candidates; not investigated). Do a 10-minute `sync` and later `resync` drift reads before trusting the row's timing.

**pink&blue was restored to its stock firmware (2026-12-19)** from the verified dump with `pyocd flash` (not `lb_flash.py flash`, which rejects a stock image because stock code contains flash-unlock keys). A read-back was byte-identical to the dump (sha256 `91211743…`, including the data page), so the layout config sector is gone too. It is now a normal stock unit again: SWD only answers in short windows after waking it, so use `--poll`/`--wait`. Reason: the owner has two more units to try, and decided not to give cross-effect synchronicity (a `pnb` unit playing its comet in time with a neighbour's wipe) its own mechanism: effects stay independent.

**Restoring a unit to stock: `lb_flash.py restore IMAGE`** (owner's plan, 2026-12-19: put every unit back on stock firmware before leaving the project for a while, for reliable sleep). `IMAGE` is a full 64 KB dump
of a unit with the **same stock image** (`classify` says which; the image must be a registered one). Our flash only wrote the first 20 KB, so a unit's own data page (`0xF000`+, `aa 55 aa 55 <counter> 78 56 34 12` records)
is intact and must stay: `restore` writes only `0x0000` to `0xEFFF` of the image (`pyocd flash`, not `lb_flash.py flash`, which refuses stock code), reads the whole flash back, and fails unless the code equals the image
and the data page is byte-for-byte what it was before. `--dry-run` only reads and reports how many bytes differ (expect them all inside the first 20 KB). A unit with no dump of its own can take another unit's image of the
same family: the images are identical outside the data page (Blackberry Blueberry and Strawberry B-Burst share one; so presumably Orange, whose dump is held by the owner). After a restore the unit is stock again: it answers
SWD only in short windows after waking (`--poll`/`--wait`), and Strawberry B-Burst wakes only from the power cable.

**Blackberry Blueberry was restored to stock (2026-12-19)** with `restore` from its own dump: pyocd erased and programmed the first 20 KB, the rest was already identical, the data page was not touched. The read-back **was not done**: the unit restarted on stock firmware and slept, and the owner chose to skip verifying this one. `restore` now polls for the unit after writing (`--verify-wait`, wake it then) so the read-back happens, and does the whole read inside the one polled session (a stock unit closes its SWD window within a moment of answering; a poll that only reads one word loses the race).

**Strawberry B-Burst was restored to stock (2026-12-19)** the same way, from its own dump. Written: 5 sectors erased and programmed, 40 KB already identical. **Read back (cable wake, connected on poll attempt 250): the code is identical to the image, and its data page hash (`16f22c05abdf…`) is the same as before the restore.** It is stock again; it wakes only from the power cable.

**Orange was restored to stock (2026-12-19)** with Blackberry Blueberry's image (Orange's own dump is not in the sandbox). Before writing, a dry run showed Orange's flash from `0x5000` to `0xEFFF` equal to that image byte for byte (only the first 20 KB, our firmware, differed), so the two share a stock image; its own data page (`9b47cade…`) was kept. Read back (slide-switch wake, connected on poll attempt 132): code identical to the image, data page unchanged. Afterwards it slept and stopped answering SWD for the next 60 s, as stock does. The first 20 KB of Orange's own stock code were not recoverable, so that part is the shared image's, not Orange's own.

**State at the end of 2026-12-19: every unit we flashed is back on stock firmware** (Orange, Blackberry Blueberry (written, read-back skipped), Strawberry B-Burst, pink&blue); Blue Rancher was never touched and has no dump. The "current row" below is therefore no longer running; relight it by flashing the canary-tested build again (see the canary rules above).

**Current row (2026-12-19, no longer running):** Orange slot 0, Strawberry B-Burst slot 1, Blackberry Blueberry slot 2, all `wipe`, `--nslots 3`, a show every 15 s. pink&blue is back on stock firmware and not in the row.

**Row order for the wipe (owner, 2026-12-19), left to right = slot:** 0 Orange Fucking Fab, 1 pink&blue, 2 Blackberry Blueberry (`--nslots 3`, about 5.2 halo radii centre to centre).
| Strawberry B-Burst | `09-5c438500` | Pulse X | **Stock flash dumped 2026-12-19** (65536 B, 2 identical reads, sha256 `462432eecb2766bbb3f076ffd50fcb6d2420788ff7742c6a14c553e34d9ba7a6`, connected on poll attempt 1 after reversing the harness). Copy held by the owner, checksum verified. Same stock image as Blackberry Blueberry (identical outside the data page), so layout `sketch`. **Flashed with 0.6.0 (build `8ea67d6c`) and synced as slot 1 of 3 with the wipe, 2026-12-19** (flashed from a detached checkout at the tested commit `8ea67d6`). **Its slide switch no longer wakes it: from stock firmware it must be woken with the power cable (USB).** |
| Blue Rancher | not read yet | Pulse X | **Not dumped yet (2026-12-19).** The USB-C port is wiggly, and the harness and the power cable share it. The one time it answered (a brief debug-link hit followed by a refused flash read, `FAULT ACK` at `0x08000000`), it had just been woken by plugging in the power cable and the harness had been swapped in quickly. Several polls of 60 to 150 s (hundreds of attempts) otherwise saw nothing, in both harness orientations. Whether it is read-protected has **not** been determined: no option bytes have been read. |

**What "canary" means here.** `lb_flash.py` flashes a sealed unit only with a build that has already passed on the canary (recorded by hash in the git-ignored `.lb_canary.json`).[^flash-py]
Because the canary and the new units are the same model, a canary pass is meaningful for them. It would not be for a Jam.

**Checked on a Pulse X (the canary):** the MCU is a PY32F030 flashed as `py32f030x8`; the PLS916H display protocol works; the LED numbering is the third-party Pulse X sketch's, not upstream's
([layout](../display/led-frame-layout.md)).

**Decision (owner, 2026-12-19):** with the backups safe, the new units get the show without first running the README's canary-only power checks below. The risk is accepted, not removed.

**Not checked (README's canary-only list):** that "USB input" follows plugging, that each slide-switch position wakes the unit from sleep, that SWD and `millis()` are right after a wake, and that the 3.60 V
low-battery latch behaves. Until they are, a sealed unit is exposed to the 3.40 V floor as its only protection if one of the assumptions is wrong.

The dumps live outside this repo (`backups/*.bin` is git-ignored and the sandbox is ephemeral). Both start with the same stack pointer (`0x20000a78`) and reset vector (`0x080000d9`) and are about 61.5 KB long; they differ in about 27,700 bytes, so they are not identical images.

**Flashing the new units (2026-12-19).** The sealed-unit gate wants the exact canary-tested binary, and the binary embeds the git commit it was built from, so any commit after the canary flash makes it stale. The units were flashed from a detached checkout at the tested commit `813846f` (rebuilt byte-identical, sha256 `1f70f785597b…`), not from the branch tip.

**A Pulse X Jam** is untested: its LED numbering may follow upstream's tables, and the show would then draw the wrong LEDs. Add a model id before flashing one (`lb_catalog.py`), and run `lb_sweep` (MID band, J) on it first.

[^owner]: Owner's statement of models and names
[^flash-py]: lb_flash.py (canary-first policy, .lb_canary.json)

**pink&blue under the probes (2026-12-19):** it now runs `lb_sweep`/`lb_scan` (it was made the canary for the probe builds by the owner's decision). Upstream's tables are right for its digits, bolt, droplet and centre, wrong for the ring; see [revisions](../hardware/revisions.md).

**pink&blue's disordered LEDs** were the show drawing the `sketch` numbering on a `pnb`-numbered unit. Firmware 0.6.0 adds layouts; store its layout with `lb_flash.py set-layout pnb` ([revisions](../hardware/revisions.md)). It then plays the comet (no positions yet, so no wipe). Seen on it: the ring runs in order, the X breathes once per lap, nothing stray; and the pre-sync blink lit the bottom digits until the layout was stored in flash.

**Strawberry B-Burst's switch.** Its slide switch no longer wakes it (owner, 2026-12-19): wake it from stock firmware by plugging in the power cable, then connect (`--poll`). Our firmware also wakes on the switch edge as well as on USB, so if this unit ever enters the low-battery sleep, plugging in USB is the way back out. Until we know whether the switch is broken or the unit differs, its probe/`--wait` sessions must be started with the cable plugged in.

**Row relit (2026-12-20):** firmware 0.6.0, build `b649318f` (commit `b649318`), flashed to all three (Orange first as canary, then the other two), each synced with a 60 s fit, `wipe`, a show every 15 s, `--nslots 3`. Slot 0 Strawberry B-Burst (rate -745 ppm, 0.76 ms RMS), slot 1 Blackberry Blueberry (+9 ppm, 0.97 ms), slot 2 Orange (+2443 ppm, 1.09 ms). Only a 60 s fit: do a 10-minute `sync` and `resync` drift reads before trusting the timing.
