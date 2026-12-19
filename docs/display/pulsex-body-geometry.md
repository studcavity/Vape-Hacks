---
type: Reference
title: "Pulse X body geometry: the display wraps a half circle"
description: "How we place the 144 LEDs on the curved front of a Geek Bar Pulse X: the owner's measurements, our assumptions (scale and apex, marked low confidence), the maths, and what uses it."
tags: [display, geometry, leds, wipe, simulator, unverified]
generated: { by: "claude-code/claude-sonnet-5-5", at: "2026-12-19T00:00:00Z" }
sources:
  - id: owner
    resource: https://github.com/studcavity/Vape-Hacks/blob/main/docs/display/pulsex-body-geometry.md
    title: Owner's measurements, 2026-12-19 (body 29 x 58 x 76 mm, rounded front, flat glass 29 mm and 13 mm)
  - id: photo-left
    resource: https://oss.geekbar.com/products/pulsex/24050244/3.png
    title: Product photo, long side and part of the front (read by eye)
  - id: photo-right
    resource: https://d2svuhg8jeu25r.cloudfront.net/catalog/product/g/e/geek_bar_pulse_x_25k_disposable_-_atl_mint.png
    title: Product photo, short side (read by eye)
  - id: coords
    resource: https://github.com/studcavity/Vape-Hacks/blob/main/docs/display/pulsex-sketch-coords.csv
    title: pulsex-sketch-coords.csv (flat u,v per LED)
---

The display is not flat: its glass wraps around the rounded front of the body, so a bar sweeping the flat sketch does not look like one bar moving through space.
This page records the model that fixes that. The numbers live in one file, [`lightning_bugs/tools/body_geometry.py`](../../lightning_bugs/tools/body_geometry.py), which generates the firmware's `SKP_X` and the simulator's data.

**Measured by the owner (2026-12-19), all units share this body and LED window.** Width 29 mm, breadth 58 mm, height 76 mm (without the mouthpiece). The front, which carries the digits, is a
**perfect semicircle** of diameter 29 mm (radius 14.5 mm). The display glass runs about 29 mm flat along the long side and about 13 mm along the short side before the curve begins. The units
stand upright, as in the owner's photo of someone holding one.

**Our model.** Looking down on a unit, the front is a half circle. The sketch's horizontal axis `u` is unrolled onto that arc, so an LED at arc length `s` sits at angle `th = s / R`
from the apex, at `x = R sin th` across (what the viewer sees and what the wipe sweeps) and `R cos th` toward the viewer. Vertical position is the sketch's `v`, unchanged. An LED's
**facing** is `cos th` (1 face on, 0 edge on). The simulator uses it to squeeze and dim LEDs near the sides.

**What is assumed, not measured (low confidence, change in `body_geometry.py` and regenerate).**

| Assumption | Value | Why |
|---|---|---|
| Millimetres of arc per sketch unit (`MM_PER_U`) | 10 mm per halo-ring radius | The sketch's whole `u` range (-2.13 to 2.37) then just fits the half circle (arc 45.6 mm); the lit column (top digits to droplet) then spans about 39 mm, near what the product photo shows. |
| Apex at `u` = 0.12 (`U0`) | the middle of the sketch's `u` range | The ring and digits sit mid-sketch and, in the photos, on the rounded front. |
| LEDs only on the half circle | none on the flat panels | The 29 mm and 13 mm flat panels are glass beyond the LEDs. If LEDs do reach onto them, the model is wrong at the edges. |
| Body's vertical centre 5 mm above the lit column's | by eye | Only affects where the body outline is drawn. |
| Back corner radius 8 mm | by eye | Only the top-down outline. |

**What uses it.** The wipe ([effects](../lightning-bugs/effects-and-slots.md)) sweeps `x` in tenths of a millimetre (firmware 0.7.0), and `WIPE_PITCH` is the row's centre-to-centre spacing in the same unit
(520 = 52 mm, the old 5.2 radii). The [simulator](../lightning-bugs/simulator.md) draws the front, top-down and flat views. Nothing else changed: the comet and chaser do not use positions.

**To check on real units.** Watch three units in a row and compare with the simulator's front view. If the bar looks like it speeds up at the sides, the scale or the apex is off. Measuring the lit
column's height and the window's width in mm on a unit would replace the two key assumptions.
