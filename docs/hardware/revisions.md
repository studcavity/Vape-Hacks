---
type: Reference
title: "Hardware and stock-firmware revisions"
description: "How the units we flash differ: two stock images with different LED numbering, how to tell them apart from a flash dump, and which unit is which."
tags: [hardware, revisions, stock-firmware, led-numbering, dump]
generated: { by: "claude-code/claude-sonnet-5-5", at: "2026-12-19T00:00:00Z" }
sources:
  - id: dumps
    resource: lightning_bugs/backups/ (git-ignored; owner holds the copies) and the upstream backup_flash.bin
    title: Flash dumps of pink&blue and Blackberry Blueberry, compared with the upstream project's backup_flash.bin
  - id: matrix
    resource: https://github.com/studcavity/Vape-Hacks/blob/main/lightning_bugs/firmware/lightning_bugs/matrix_map.h
    title: matrix_map.h (copy of upstream's LED tables; HALO_MAP)
  - id: pulsex-map
    resource: https://github.com/studcavity/Vape-Hacks/blob/main/lightning_bugs/firmware/lightning_bugs/pulsex_map.h
    title: pulsex_map.h (the sketch-numbering ring and X-logo tables confirmed on the canary)
---

Two stock firmware images are in the units we hold, and they number the LEDs differently. The evidence is in the dumps, and it was found by comparing bytes (2026-12-19).[^dumps]

| Image | Units | LED numbering | How it shows in the dump |
|---|---|---|---|
| **J** (upstream's Jam image) | pink&blue `0c-567f4f00`; Peach Jam (dump matches; layout confirmed by eye through byte 104, right side likely) | upstream's `matrix_map.h` tables | Byte-identical to the upstream project's `backup_flash.bin` in bytes `0x0000` to `0xEFFF`; it contains upstream's `HALO_MAP` (`33..45, 48, 47, 46`) at `0x77FA`. |
| **S** (third-party sketch numbering) | Blackberry Blueberry `0d-59b10b01`; the canary Orange `18-54bdc600` (confirmed on hardware with `lb_scan`/`lb_sweep`; its dump is not in this sandbox) | the sketch's numbering | A different build (57% of bytes equal; different vector table). It contains our confirmed ring table `30..39, 56..59` as a literal array at `0x6DDA`. |

## The registry

A **layout** is one LED numbering. It has an id (written to the unit at sync time, `lb_sync.py --layout NAME`), a name, and a **signature**: a table that images with that numbering contain. The registry is `LAYOUTS` and `KNOWN_IMAGES` in `lightning_bugs/host/lb_catalog.py`; the firmware's tables are `LAYOUTS[]` in `lightning_bugs.ino`. Tests keep the three in step.

| Id | Name | Numbering | Ring / centre | LED positions | Signature (a byte run in the stock image) |
|---|---|---|---|---|---|
| 0 | `sketch` | the third-party Pulse X sketch's (confirmed on the canary) | 14 ring, 12-LED X logo | yes (`pulsex-sketch-coords.csv`) | ring `30..39, 56..59` |
| 1 | `pnb` | pink&blue's own map (below), close to upstream's `matrix_map.h` | 12 ring (33 to 44), 4-stroke X (45 to 48) | **no** | upstream's `HALO_MAP`: `33..45, 48, 47, 46` (what the stock image contains) |

**Why `pnb` and not `jam`:** pink&blue's stock image is upstream's Jam image, but the owner's unit is sold as a Pulse X and its LED map differs from upstream's Jam tables (see below). Whether it is a repackaged Jam or a third revision is unknown, so the layout is named for the unit it was measured on. The *image* is still called upstream's Jam image, because that is a fact about the bytes.

Default is `sketch` (what every unit used before layouts existed). A `pnb` unit plays the comet during a wipe, because the wipe needs positions. `pnb`'s ring and centre come from `lb_scan` on pink&blue (above); the ring's order is assumed to be numeric and has not been checked yet. The signature is upstream's table because that is what the stock image contains.

Known stock images (the sha256 is of the dump with the data page blanked):

| Masked sha256 | Layout | Seen on |
|---|---|---|
| `c71b0e3dbe97…` | `pnb` | the upstream project's `backup_flash.bin`; pink&blue; Peach Jam (dumped 2026-12-20; `lb_scan` by eye agrees with pink&blue's map) |
| `aff8d5a694ca…` | `sketch` | Strawberry B-Burst (same image, dumped 2026-12-19) and Blackberry Blueberry (layout from its table signature, **confirmed by eye**: its comet and wipe look right under `sketch`, owner 2026-12-19) |

## Procedure for a new unit

1. Quick read-only connect check (`lb_flash.py options --poll --timeout 20`), reversing the harness if it fails (see [SWD wiring](../tooling/swd-wiring.md)).
2. `lb_flash.py dump --poll -o backups/NAME.bin`. It prints the layout, the `--layout` to use, and the masked hash. Copy the dump out of the sandbox.
3. If it says `UNKNOWN` or `AMBIGUOUS`, this is a **new revision**: keep the dump, flash a probe or the show, run `lb_scan`/`lb_sweep` to see which numbering it follows, then add a `Layout` and/or a `KNOWN_IMAGES` row, the firmware table and a line here.
4. Flash, then **store the layout in the unit**: `lb_flash.py set-layout NAME` (see below), reset the unit, and check that `status` says `layout NAME`. From then on the firmware knows its layout from the first instant (boot spinner, "not synced" blink, low-battery blink all light the right LEDs), and a plain `sync` needs no `--layout`. `sync --layout NAME` still overrides it in RAM until the next reset.
5. Confirm by eye (the comet should circle the halo cleanly) or with `lb_scan`/`lb_sweep`; record it in [units](../lightning-bugs/units.md).

**The stored layout.** `set-layout` writes a 16-byte record (magic `LBLY`, layout id, its bitwise inverse, 0) to the flash sector at `0x0800E000`, far above the firmware (the tool refuses a firmware image that would reach it). The firmware only reads it. A blank or damaged record means `sketch`, the behaviour before layouts. It exists because a layout that came only from the sync was unknown before the first sync: on 2026-12-19 pink&blue's unsynced blink flashed its *bottom digits* (the `sketch` layout's X logo bytes 16 to 27) until the sync arrived. The stock firmware's own data page (`0xF000`) is not touched. The sector holds stock code remnants from before our flash, which our firmware never uses.

**Reading a dump later:** `lb_flash.py classify backups/NAME.bin` (no probe).

## What pink&blue showed under the probe (2026-12-19, owner's observations)

`lb_sweep`'s MID band ("J") plays upstream's tables on a unit. On pink&blue, scene by scene:

| Scene | Bytes (upstream's meaning) | Seen |
|---|---|---|
| 1 | 0 to 15, top digits | looks right |
| 2 | 16 to 31, bottom digits | looks right |
| 3 | 33 to 45, upstream's 13-LED ring | **wrong**: part of the ring plus the top-left arm of the X; ring LEDs missing on the right |
| 4 | 46, 47, 48, upstream's centre | part of the X, nothing else (so these are X strokes, as upstream says) |
| 5 | 32 and 49, upstream's bolt and droplet | both the bolt and the droplet light (as upstream says) |
| 6 onward | outer ring, bars, columns | "disordered" (not detailed) |

## pink&blue's byte map (`lb_scan` byte lap, owner's observations, 2026-12-19)

| Bytes | What lights | Source |
|---|---|---|
| 0 to 15 | top digits | `lb_sweep` J scene 1 |
| 16 to 31 | bottom digits | `lb_sweep` J scene 2 |
| 32 | lightning bolt | `lb_scan` |
| 33 to 44 | the ring, 12 LEDs | `lb_scan` |
| 45 to 48 | the X: **4 strokes only** (the owner never saw it light again later in the lap) | `lb_scan` |
| 49 | droplet | `lb_scan` |
| 50 to 104 | the left side (55 LEDs) | `lb_scan` |
| 105 to 143 | the right side (39 LEDs; the owner later said that on Peach Jam, which matches this map, byte 133 is one LED straddling below the bottom digits, 105 to 132 and 134 to the end are right side, pretty sure, 2026-12-20) | `lb_scan`; the owner later confirmed bytes 133 to 143 are on the right too (133 first looked "kind of in the middle") |

The ring's bytes run **counterclockwise as they rise** (owner, 2026-12-19; checked by watching the show's comet go round in order), so the `pnb` table lists them 44 down to 33 to make the comet clockwise like the sketch layout's. Not yet known: where the circle starts, where the left and right LEDs sit. This is the `pnb` layout's real table. Compared with the `sketch` numbering it is a different panel: the X has 4 strokes (the Pulse X canary has 12), the bolt and droplet are single LEDs at 32 and 49, and the digits are at 0 to 31. Upstream's table for the same image says ring 33 to 45 and centre 46 to 48, so upstream is off by one byte at the ring/X boundary (byte 45) for this unit.

So pink&blue agrees with upstream for the digits, the bolt (32), the droplet (49) and the three centre strokes, and **disagrees for the ring table**. That is neither the `sketch` numbering (where bytes 16 to 27 are the X, and the bolt and droplet are 28/29 and 60/61) nor upstream's `HALO_MAP` as written. Upstream's other tables (outer ring, bars, columns) are probably also off. A byte-by-byte `lb_scan` of pink&blue is the way to get the real table; until then the `pnb` layout's ring in the firmware is known to be partly wrong, 

**Peach Jam under `lb_sweep` (owner, 2026-12-20):** the same picture as pink&blue: the J band's groups up to the outer ring are right, everything after is scattered, the comets run counterclockwise ending on the centre logo (the byte 45 issue), and the bars and columns are only partly ordered; the S band is scattered. Detail in its [unit log](../lightning-bugs/units/peach-jam.md). So the outer ring, bar and column tables for `pnb` still need an `lb_scan` byte lap of the left and right fields.

**What the dumps do not show.** Both images have the same stack pointer (`0x20000A78`), reset vector (`0x080000D9`) and extent (61,568 bytes). Whether pink&blue is a Pulse X that ships the Jam image or is a Jam sold or labelled as a Pulse X is **not known** from the dump: the image alone cannot say.

**Per-unit data page.** `0xF000` onwards holds records of the form `aa 55 aa 55 <4 bytes> 78 56 34 12` (a counter or timestamp the stock firmware writes). It differs per unit, and it is *not* part of the image. Mask it (take bytes `0x0000` to `0xEFFF`) before comparing or hashing images: pink&blue and the upstream Jam backup then have the same sha256 `c71b0e3dbe97…`; Blackberry Blueberry's is `aff8d5a694ca…`. Our flash writes only the first 20 KB, so this page survives a flash.

**Consequence for the show.** `lightning_bugs` draws the S numbering (`pulsex_map.h`, `sketch_pos.h`). On a J-numbered unit the same bytes light the wrong LEDs, so pink&blue's display looks disordered (reported by its owner, 2026-12-19). That is expected, not a fault in the unit.

**Telling images apart from a dump (how a tool could do it).** Search the dump for each known table: S = the byte run `1e 1f ... 27 38 39 3a 3b` (ring `30..39, 56..59`); J = upstream's `HALO_MAP`. Report the match, or "unknown image" when neither is found. A new image becomes a new revision once its numbering is checked with `lb_scan` and `lb_sweep` after the flash.

[^dumps]: Flash dumps of pink&blue and Blackberry Blueberry, compared with upstream's backup_flash.bin
