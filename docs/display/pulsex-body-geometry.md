---
type: Reference
title: "Pulse X body geometry: the display glass wraps the front"
description: "How we place the 144 LEDs on the display glass of a Geek Bar Pulse X (29 mm flat, half circle, 13 mm flat): the owner's measurements, our assumptions (marked low confidence), the maths, and what uses it."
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
**perfect semicircle** of diameter 29 mm (radius 14.5 mm). The display glass runs about **29 mm flat on the long (left) side** and about **13 mm flat on the short (right) side** before the curve
begins on each. The units stand upright, as in the owner's photo of someone holding one.

**Our model (revised the same day after the owner saw the first simulator).** The display covers the **whole glass**: from the far end of the 29 mm flat, around the half circle (arc 45.6 mm), to the far end
of the 13 mm flat, 87.6 mm in all. The sketch's horizontal axis is unrolled onto that path (leftmost LED at the long flat's far end, rightmost at the short flat's), so an LED's position is its arc length along the glass.
From that we get, in the plan view (viewer in front): `x` across, `depth` toward the viewer, and the outward normal. The long flat is at `x = -R` running front to back, the semicircle's apex is
nearest the viewer, the short flat is at `x = +R`. Vertical position is the sketch's `v` times `MM_PER_V`. An LED's **facing** for a viewer at angle `psi` from straight on is `normal . (sin psi, cos psi)`;
the simulator squeezes and dims LEDs by it. (The first version put the LEDs only on the half circle, symmetrically; that made the right side look twice its real size and left the flats out.)

**What is assumed, not measured (low confidence, change in `body_geometry.py` and regenerate).**

| Assumption | Value | Why |
|---|---|---|
| The sketch fills the glass end to end | leftmost LED = far end of the 29 mm flat, rightmost = far end of the 13 mm flat | The owner's description of the pane. If the LEDs stop short of the glass edges, the mapping is stretched a little. |
| Linear unrolling | equal sketch distance is equal glass distance, horizontally | The sketch is a flat drawing, so its horizontal scale (about 19 mm per halo-ring radius) differs from its vertical one. |
| Millimetres per sketch `v` unit (`MM_PER_V`) | 10 mm per halo-ring radius | The lit column (top digits to droplet) then spans about 39 mm, near what the product photo shows. |
| Body's vertical centre 5 mm above the lit column's | by eye | Only affects where the body outline is drawn. |
| Back corner radius 8 mm | by eye | Only the top-down outline. |

Result: the halo ring (sketch `u` = 0) lands about 10 mm to the left of the apex, on the curve toward the long side, which is where the ring sits in the product photo of the long side.

**What uses it.** The wipe ([effects](../lightning-bugs/effects-and-slots.md)) sweeps `x` in tenths of a millimetre (firmware 0.7.0): a bar plane moving along the row, which crosses the half circle as a viewer in front sees it. **The two flats run front to back, parallel to that plane, so each is lit all at once at its edge** of the unit; to a viewer straight in front they are edge on anyway. If the owner would rather the bar run along the glass (arc length), that is a different, simpler sweep but it brings back the uneven look on the curve, and `WIPE_PITCH` is the row's centre-to-centre spacing in the same unit
(520 = 52 mm, the old 5.2 radii). The [simulator](../lightning-bugs/simulator.md) draws the front (with a viewing-angle slider), top-down and flat views. Nothing else changed: the comet and chaser do not use positions.

**To check on real units.** Watch three units in a row and compare with the simulator's front view. Measuring the lit column's height and where the outermost LEDs sit relative to the glass edges, in mm, would replace the key assumptions.
