---
type: Reference
title: "LED frame layout"
description: "Which frame byte drives which LED on a Geek Bar Pulse X (verified on the canary: one byte per LED, value = brightness); upstream's Jam tables, which do not match it."
tags: [display, leds, layout]
generated: { by: "claude-code/claude-sonnet-5-5", at: "2026-12-19T00:00:00Z" }
sources:
  - id: sm-readme
    resource: https://github.com/sm2013-vapehack/geekbar_pulse_x_screen_reuse/blob/main/README.md
    title: geekbar_pulse_x_screen_reuse README (digit segment to byte table)
  - id: sm-sketch
    resource: https://github.com/sm2013-vapehack/geekbar_pulse_x_screen_reuse/blob/main/pulsex/FullMap.jpeg
    title: pulsex/FullMap.jpeg (hand-drawn sketch numbering every LED 0 to 143)
  - id: coords
    resource: https://github.com/studcavity/Vape-Hacks/blob/main/docs/display/pulsex-sketch-layout.md
    title: Pulse X display sketch (our positions, and how the numbering was checked on the canary)
  - id: upstream-matrix
    resource: https://github.com/studcavity/Vape-Hacks/blob/main/PY32F030EK28%20-%20Geek%20Bar%20Pulse%20X%20Jam/PY32F030EK28/matrix_map.h
    title: Upstream matrix_map.h (superseded for the canary; kept as the "J" probe hypothesis)
---

The 144-byte LED block of the [SPI frame](pls916h-spi-protocol.md) is **one byte per LED, and the byte's value is its brightness**
(0 off, 0xFF full; a bit probe showed one LED rising in brightness through 0x01, 0x02 ... 0x80).[^coords]
Which byte is which LED was settled on the Pulse X canary in two steps (owner's observation, 2026-12-19): `lb_scan` showed byte 16 is an X logo stroke,
28 the lightning bolt, 40 a bottom-row digit; then `lb_sweep` played every region and sweep under this numbering and it looked right everywhere.
The numbering is the third-party Pulse X sketch's.[^sm-sketch] The table below is that numbering grouped by feature;
positions of each byte are in [Pulse X display sketch](pulsex-sketch-layout.md) and `pulsex-sketch-coords.csv`.

| Bytes | What they light |
|---|---|
| 0 to 6 | top row, tens digit, segments A to G (A top, B upper right, C lower right, D bottom, E lower left, F upper left, G middle) |
| 7, 15 | top row, the partial "1" left of the tens digit: two vertical strokes (upper, lower) |
| 8 to 14 | top row, ones digit, segments A to G |
| 16 to 27 | the big "X" logo in the middle of the halo: 12 strokes |
| 28, 29, 74, 76 | the lightning bolt above the top row |
| 30 to 39, 56 to 59 | the halo ring: 14 sectors, clockwise from the top (30 at the top, 56 to 59 up the left side) |
| 40 to 46 | bottom row, tens digit, segments A to G |
| 47, 55 | bottom row, the partial "1" (upper, lower) |
| 48 to 54 | bottom row, ones digit, segments A to G |
| 60, 61, 112, 113 | the droplet icon below the bottom row |
| 62 to 73, 75, 77 to 111, 114 to 143 | the decorative dot fields to the left and right of the X; one LED each, grouped by region in the coordinates file |

Each of those field LEDs is a small cluster of dots on the glass (the sketch's photo shows dot patterns, not single points), so a render should draw them as groups.
Within a region the order is the order of the numbers, not necessarily a visual order.

**What it replaces.** The canary is a regular Pulse X; upstream's tables were written for the Pulse X **Jam**, which may well follow them (untested: no Jam here). Upstream's `matrix_map.h` (copied into `lightning_bugs/firmware/lightning_bugs/matrix_map.h`) puts the bottom digits at bytes 16 to 31, the bolt at 32,
the halo at 33 to 48 and the icons, bars and columns at other bytes. Only the top digits (0 to 15) agree. Its tables are kept as the "J" probe in
`lb_sweep`, so a Jam can be checked, but they do not match a Pulse X, and the sketch's numbering is what the light show now uses (`pulsex_map.h`: the 14 halo sectors and the X logo).

[^coords]: Pulse X display sketch (our positions, and how the numbering was checked on the canary)
[^sm-sketch]: pulsex/FullMap.jpeg (hand-drawn sketch numbering every LED 0 to 143)
