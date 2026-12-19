---
type: Procedure
title: "Effects and per-unit slots"
description: "How a unit gets an identity (slot in a row) and an effect at sync time, how the firmware renders it, and how to add an effect."
tags: [lightning-bugs, effects, chaser, slot]
generated: { by: "claude-code/claude-sonnet-5-5", at: "2026-12-08T00:00:00Z" }
sources:
  - id: lb-ino
    resource: https://github.com/studcavity/Vape-Hacks/blob/main/lightning_bugs/firmware/lightning_bugs/lightning_bugs.ino
    title: lightning_bugs.ino (EFFECTS table)
---

Every unit runs the same firmware. What differs is one sync-block word, `show_cfg` = `effect | slot << 8 | nslots << 16`,
written by the host together with the sync (before the final `seq`, so the unit adopts it atomically with the grid).[^lb-ino]
`0` plays the comet exactly as before.

```sh
python3 host/lb_sync.py sync   --every 3600 --effect chaser --slot 0 --nslots 4   # first unit of four
python3 host/lb_sync.py sync   --every 3600 --effect chaser --assign row.txt      # slot = this UID's line in row.txt
python3 host/lb_sync.py resync --slot 2                                           # change only the slot
python3 host/lb_sync.py resync                                                    # keeps effect/slot/nslots
```

- **For test runs, use `--every 15`** (a show every 15 s) and `--duration 60` (about a minute of sampling instead of ten): `python3 host/lb_sync.py sync --every 15 --duration 60 --effect chaser --slot 0 --nslots 4`. `--every 60` makes you wait up to a minute per look. The short fit is rough (a 60 s rate estimate is still moving); use the default duration and a real cadence for a lasting sync.
- `--assign` takes a file (one UID per line in slot order, `#` comments) or a comma-separated list, full 32-hex or short UIDs as `status` prints them. It sets `--slot` and `--nslots` from the unit's position and length of the list; combining it with either is refused, as is a unit that is not listed.
- `--list-assign` (with `--assign`, on `sync` or `resync`) prints the slot order and checks each entry looks like a UID, then exits without needing a probe: `lb_sync.py sync --assign row.txt --list-assign`.
- Omitted flags keep what the unit has, so the hourly `resync` preserves identity. The RAM block is wiped by a reset, like the grid, so a full `sync` is needed after one (give the flags again).
- **Rendering.** An `Effect` is `{step_ms, frames(ctx), render(ctx)}` and `ctx = {k, slot, nslots}`. A frame is a pure function of the step `k` since the show started (master time), so late or resynced units draw the right frame. Differences between units are arithmetic on `slot`, e.g. `k - slot * offset`.
- **Chaser.** The whole halo flashes for 2 steps of 25 ms (full, then a dim fade) in slot order, so a show lasts `nslots * 50 ms`. Its accuracy is the sync accuracy (milliseconds, see [sync design](sync-design.md)).
- **Adding an effect.** Write `frames`/`render` in `lightning_bugs.ino`, append to `EFFECTS[]` with a `// <id>` comment, add the name to `EFFECT_NAMES` in `host/lb_catalog.py`; a test checks the two tables agree.
- The wire-format change amends 4.0 (word 34), allowed because no unit has been flashed; see [wire format](wire-format-and-compat.md).

[^lb-ino]: lightning_bugs.ino
