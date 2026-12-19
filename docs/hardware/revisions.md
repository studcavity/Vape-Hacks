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
| **J** (upstream's Jam image) | pink&blue `0c-567f4f00` | upstream's `matrix_map.h` tables | Byte-identical to the upstream project's `backup_flash.bin` in bytes `0x0000` to `0xEFFF`; it contains upstream's `HALO_MAP` (`33..45, 48, 47, 46`) at `0x77FA`. |
| **S** (third-party sketch numbering) | Blackberry Blueberry `0d-59b10b01`; the canary Orange `18-54bdc600` (confirmed on hardware with `lb_scan`/`lb_sweep`; its dump is not in this sandbox) | the sketch's numbering | A different build (57% of bytes equal; different vector table). It contains our confirmed ring table `30..39, 56..59` as a literal array at `0x6DDA`. |

**What the dumps do not show.** Both images have the same stack pointer (`0x20000A78`), reset vector (`0x080000D9`) and extent (61,568 bytes). Whether pink&blue is a Pulse X that ships the Jam image or is a Jam sold or labelled as a Pulse X is **not known** from the dump: the image alone cannot say.

**Per-unit data page.** `0xF000` onwards holds records of the form `aa 55 aa 55 <4 bytes> 78 56 34 12` (a counter or timestamp the stock firmware writes). It differs per unit, and it is *not* part of the image. Mask it (take bytes `0x0000` to `0xEFFF`) before comparing or hashing images: pink&blue and the upstream Jam backup then have the same sha256 `c71b0e3dbe97…`; Blackberry Blueberry's is `aff8d5a694ca…`. Our flash writes only the first 20 KB, so this page survives a flash.

**Consequence for the show.** `lightning_bugs` draws the S numbering (`pulsex_map.h`, `sketch_pos.h`). On a J-numbered unit the same bytes light the wrong LEDs, so pink&blue's display looks disordered (reported by its owner, 2026-12-19). That is expected, not a fault in the unit.

**Telling images apart from a dump (how a tool could do it).** Search the dump for each known table: S = the byte run `1e 1f ... 27 38 39 3a 3b` (ring `30..39, 56..59`); J = upstream's `HALO_MAP`. Report the match, or "unknown image" when neither is found. A new image becomes a new revision once its numbering is checked with `lb_scan` and `lb_sweep` after the flash.

[^dumps]: Flash dumps of pink&blue and Blackberry Blueberry, compared with upstream's backup_flash.bin
