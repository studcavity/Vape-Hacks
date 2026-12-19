---
type: Reference
title: "Pulse X display sketch: approximate LED positions"
description: "Our own approximate x/y positions for the 144 LEDs of a Geek Bar Pulse X display, read from a third party's hand-drawn sketch; the sketch's LED numbering conflicts with ours, so the positions are not yet tied to our byte indices."
tags: [display, leds, layout, geometry, unverified]
generated: { by: "claude-code/claude-sonnet-5-5", at: "2026-12-19T00:00:00Z" }
sources:
  - id: sm-readme
    resource: https://github.com/sm2013-vapehack/geekbar_pulse_x_screen_reuse/blob/main/README.md
    title: geekbar_pulse_x_screen_reuse README (display mappings, photos, wiring)
  - id: sm-sketch
    resource: https://github.com/sm2013-vapehack/geekbar_pulse_x_screen_reuse/blob/main/pulsex/FullMap.jpeg
    title: pulsex/FullMap.jpeg (hand-drawn sketch, "for reference only", LEDs numbered 0 to 143)
  - id: sm-ino
    resource: https://github.com/sm2013-vapehack/geekbar_pulse_x_screen_reuse/blob/main/pulsex/CompleteDisplayMap.ino
    title: pulsex/CompleteDisplayMap.ino (byte/bit tables, scan command)
  - id: layout
    resource: https://github.com/studcavity/Vape-Hacks/blob/main/docs/display/led-frame-layout.md
    title: Our LED frame layout (confirmed Pulse X numbering; upstream Jam numbering it replaces)
---

Where the LEDs sit on the glass. Upstream's notes give only the *order* of the rings and columns (see
[LED frame layout](led-frame-layout.md)), not positions.[^layout] A third-party repo for the regular Geek Bar Pulse X
has a hand-drawn sketch that places all 144 numbered LEDs on the page, so we read approximate positions off it.[^sm-sketch]

**What this is.** [`pulsex-sketch-coords.csv`](pulsex-sketch-coords.csv) has one row per sketch number (0 to 143):
`sketch_id, u, v, region, confidence`. The positions are **our own reading** of the picture (we placed each point by eye on a gridded
copy and checked the result by overlaying our points on the sketch). Nothing was copied from the repo: not the
image, not its code, not its tables. The repo is cited as the source of the *idea* and of the numbering.

**Units.** Origin is the centre of the halo ring, `u` is right, `v` is **down**, and 1.0 is about one halo-ring radius
(roughly 340 px of a 1800 px-wide copy of the photo). The sketch is a photo of paper, so expect a few percent of
perspective error and uneven drawing. It is meant for a schematic render, not for dimensions.

**Confidence column.**

| Value | Meaning |
|---|---|
| A | A solid mark or stroke drawn for that number; position is the mark's centre. |
| B | Only the number's label is clearly placed (the LED is a cluster of tiny dots, or a ring sector); position is the label. |
| C | The label could belong to more than one nearby stroke. Ids 23, 24, 90, 91, 93, 106, 107. |

**Regions in the sketch's numbering.**

| Ids | Region | Notes |
|---|---|---|
| 0 to 15 | Top digits | Two 7-segment digits plus a partial "1" at left (7, 15). Segment order A to G, same as ours. |
| 40 to 55 | Bottom digits | Same shape; the partial "1" is 47, 55. |
| 16 to 27 | The big "X" logo | Twelve strokes, drawn as outline strokes. |
| 28, 29, 74, 76 | Lightning bolt | Above the top digits. |
| 30 to 39, 56 to 59 | Halo ring | Fourteen sectors, clockwise from the top. |
| 60, 61, 112, 113 | Droplet icon | Below the bottom digits. |
| 62 to 73, 75, 77 to 111, 114 to 117 | Left field | Scattered dots and short strokes; a fan-like cluster at the left edge. |
| 118 to 143 | Right field | The same on the right; 129 to 131 form a Y-shaped group and 132 is a long vertical stroke. |

**On the Pulse X canary, the sketch's numbering is the right one.** (The canary is a regular Pulse X, not a Jam; see [units](../lightning-bugs/units.md).) Three spot checks with `lb_scan` (owner's observation, 2026-12-19):
byte 16 lights a stroke of the X logo, byte 28 the lightning bolt, byte 40 part of the bottom digits. All three match this sketch's
numbering and contradict upstream's `matrix_map.h` (where 16 and 28 are bottom-row digit segments and 40 is a halo LED). So for this unit
the sketch id is the frame byte, and the coordinates in the CSV are positions of frame bytes. Then `lb_sweep` on its HIGH band
played every region, the two bar sweeps and the expanding ring under this numbering, and the owner reported it correct (2026-12-19). So the
numbering is confirmed for the whole display, and the positions are as good as that check: coherent to the eye, not measured.

The sketch's numbers are *its* byte numbers, and they disagree with the upstream tables we copied
for the same SPI header (`5A FF 01 5A 24 21 3D 01 83 …`):[^sm-ino]

| Feature | Sketch / repo (Pulse X) | Upstream project's tables (written for the Pulse X **Jam**) |
|---|---|---|
| Top digits | bytes 0 to 15 | bytes 0 to 15 (same) |
| Bottom digits | bytes 40 to 55 | bytes 16 to 31 |
| Halo | bytes 30 to 39 and 56 to 59 | bytes 33 to 48 |
| Bolt | 28, 29 (+ 74, 76) | 32 |
| Bytes 16 to 27 | The X logo | Bottom digits |

The disagreement is now explained: the sketch is for the **Pulse X** and so is our canary, while the upstream tables were written for the **Pulse X Jam**, a
different product (the sketch's repo also says the regular Pulse X and the special editions differ). The canary follows the sketch; whether a Jam
follows upstream's tables is **untested**, because we have no Jam. `lb_sweep`'s MID band (J) plays upstream's tables and is the way to find out: run it on a Jam.

**Bits versus bytes: settled on the canary.** The repo's code addresses single *bits* of each byte (bit 3 for digits, bit 5 for the halo,
bit 7 in the README), whereas upstream treats any non-zero byte as on and the driver as 8-bit grayscale. Running the
[`lb_scan` probe](../tooling/led-probe-firmware.md) on the Pulse X canary (observed by the unit's owner, 2026-12-19) showed:
the byte lap lights **one LED per byte**, and the bit lap lights **one LED at rising brightness** as the value goes 0x01, 0x02 ... 0x80.
So a byte is one LED and its value is its brightness; "bit 3" or "bit 5" in the third-party code is just a brightness level.
This holds for the bytes that were watched; the full byte-to-LED table is still to be recorded.

**The photo.** The README's photo of a lit unit shows the digit, X and icon LEDs in a column at the right and green dot
fields to the left, strongly foreshortened because it is shot from the side.[^sm-readme] It is not usable for
coordinates, and it suggests the real field LEDs are dense dot clusters rather than single points, so a render
should draw each numbered LED as a small group of dots, not one pixel.

**Licence.** At the time of reading, GitHub reports no licence file for the repo. We did not reuse any of its files, but
the numbering and the fact that a given feature lies in a given place are its author's observations. Keep the citation, and
check the licence again before copying anything further.

**To close the gap.** Flash the [`lb_scan` and `lb_sweep` probes](../tooling/led-probe-firmware.md) to the canary (or use the repo's `scan`), note which feature lights, and write
a table from *our* byte index to a sketch id or directly to `(u, v)`. That would also settle the duplicate
`LEFT_COL`/`RIGHT_COL` entries in upstream's `matrix_map.h`.

[^layout]: Our LED frame layout
[^sm-sketch]: pulsex/FullMap.jpeg
[^sm-ino]: pulsex/CompleteDisplayMap.ino
[^sm-readme]: geekbar_pulse_x_screen_reuse README
