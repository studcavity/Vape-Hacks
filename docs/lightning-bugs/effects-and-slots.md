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

Every unit runs the same firmware. What differs is one sync-block word, `show_cfg` = `effect | slot << 8 | nslots << 16 | layout << 24`,
written by the host together with the sync (before the final `seq`, so the unit adopts it atomically with the grid).[^lb-ino]
`0` plays the comet exactly as before.

```sh
python3 host/lb_sync.py sync   --every 3600 --effect chaser --slot 0 --nslots 4   # first unit of four
python3 host/lb_sync.py sync   --every 3600 --effect chaser --assign row.txt      # slot = this UID's line in row.txt
python3 host/lb_sync.py resync --slot 2                                           # change only the slot
python3 host/lb_sync.py sync   --every 3600 --effect comet --layout pnb           # a unit whose stock image is upstream's Jam image
python3 host/lb_sync.py resync                                                    # keeps effect/slot/nslots/layout
```

- **For test runs, use `--every 15`** (a show every 15 s) and `--duration 60` (about a minute of sampling instead of ten): `python3 host/lb_sync.py sync --every 15 --duration 60 --effect chaser --slot 0 --nslots 4`. `--every 60` makes you wait up to a minute per look. The short fit is rough (a 60 s rate estimate is still moving); use the default duration and a real cadence for a lasting sync.
- `--assign` takes a file (one UID per line in slot order, `#` comments) or a comma-separated list, full 32-hex or short UIDs as `status` prints them. It sets `--slot` and `--nslots` from the unit's position and length of the list; combining it with either is refused, as is a unit that is not listed.
- `--list-assign` (with `--assign`, on `sync` or `resync`) prints the slot order and checks each entry looks like a UID, then exits without needing a probe: `lb_sync.py sync --assign row.txt --list-assign`.
- Omitted flags keep what the unit has, so the hourly `resync` preserves identity. The RAM block is wiped by a reset, like the grid, so a full `sync` is needed after one (give the flags again).
- **Rendering.** An `Effect` is `{step_ms, frames(ctx), render(ctx)}` and `ctx = {k, slot, nslots}`. A frame is a pure function of the step `k` since the show started (master time), so late or resynced units draw the right frame. Differences between units are arithmetic on `slot`, e.g. `k - slot * offset`.
- **Chaser.** The whole halo flashes for 2 steps of 25 ms (full, then a dim fade) in slot order, so a show lasts `nslots * 50 ms`. Its accuracy is the sync accuracy (milliseconds, see [sync design](sync-design.md)).
- **Comet (id 0).** A bright head circles the 14 halo sectors with a two-step tail; the X logo breathes. 9 laps, 126 steps of 50 ms, 6.3 s. Position does not matter.
- **Wipe (id 2).** A bright bar with a fading tail sweeps **left to right across the whole row**, over every LED, as if the row were one display. It sweeps each LED's position **across the curved front of the body** (`SKP_X` in `sketch_pos.h`, tenths of a millimetre, firmware 0.7.0+; the sketch unrolled onto the display glass: 29 mm flat, half circle, 13 mm flat; see [body geometry](../display/pulsex-body-geometry.md)), so the bar crosses the sides at the speed a viewer sees. Before 0.7.0 it swept the flat sketch. Slot N is taken to sit `WIPE_PITCH` (52 mm) to the right of slot 0, so **arrange the units left to right in slot order, about that far apart centre to centre** (a wider gap just makes the bar look slightly faster across it, a tighter one slower). Steps are 20 ms; the bar moves 1 mm per step (50 mm/s), so a row of 4 takes 3.86 s and one unit 0.74 s. The firmware only knows its slot and the slot count, never where the units really are, so any other arrangement gets the same left-to-right bar in each unit's own frame. The [simulator](simulator.md) shows that. Try it: `lb_sync.py sync --every 15 --duration 60 --effect wipe --slot 0 --nslots 1`.
- **Layout (LED numbering), firmware 0.6.0+.** `--layout sketch|pnb` says which LED numbering the unit has (stock images differ; see [revisions](../hardware/revisions.md); `lb_flash.py dump` prints it). It is the top byte of `show_cfg`, so it is written with the slot and survives `resync`. A unit also keeps its layout **in flash** (`lb_flash.py set-layout NAME`, [revisions](../hardware/revisions.md)) so it is right before the first sync; `--layout` then overrides it in RAM until the next reset. With no stored record the default is `sketch`, so units set up before this existed behave as before. The `pnb` layout has a 12-LED ring (5.4 s comet) and a 4-stroke X, from `lb_scan` on pink&blue, and **no LED positions yet**, so a `pnb` unit plays the **comet** during a wipe. Older firmware ignores the byte; the host refuses `--layout` for it.
- **Adding an effect.** Write `frames`/`render` in `lightning_bugs.ino`, append to `EFFECTS[]` with a `// <id>` comment, add the name to `EFFECT_NAMES` in `host/lb_catalog.py`; a test checks the two tables agree. Mirror it in `lightning_bugs/sim/lb_effects.js` too: `tests/test_lb_sim.py` compares every frame of every effect with the firmware.
- The wire-format change amends 4.0 (word 34), allowed because no unit has been flashed; see [wire format](wire-format-and-compat.md).

[^lb-ino]: lightning_bugs.ino
