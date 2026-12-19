---
type: Reference
title: "Pulse X body geometry: the display glass wraps the front"
description: "Where the 144 LEDs sit on the display glass of a Geek Bar Pulse X (29 mm flat, half circle, 13 mm flat): the sketch fitted by one uniform scale, the ring-off-centre tension, and why the firmware does not use it."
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

**Our model (fourth version; the owner steered each change).** The sketch is fitted onto the display glass by **one translation and one uniform scale of the whole array**, never by stretching parts of it
(the owner's rule). The glass is a path in the plan view (viewer in front): the 29 mm long flat on the left (`x = -R`, running front to back), the half circle (arc 45.6 mm, apex nearest the viewer),
the 13 mm short flat on the right; 87.6 mm in all. The owner's photos show LEDs over almost all of the glass on the left and all of it on the right (a smaller window), so the sketch's outermost LEDs go at the
two ends of the glass. The sketch's bounding box is 4.50 x 3.89 units and the glass window is 87.6 x 76 mm: **the aspect ratios agree to 0.2 % (1.155 and 1.153)**, so the same single scale,
`MM_PER_U` = 19.46 mm per halo-ring radius, also puts the top and bottom LEDs at the top and bottom of the 76 mm window. Each LED gets `x`, `depth`, an outward normal and a height; an LED's **facing** for a
viewer at plan angle `psi` from straight on is `normal . (sin psi, cos psi)`, which the simulator uses to squeeze and dim it.

**A tension to know about.** With that fit the halo ring (sketch u = 0.00) lands about **10 mm (40 degrees of arc) toward the long side of the apex**, not dead centre on the front as the owner describes. The
sketch has 2.13 units left of the ring and 2.37 to the right, but the glass has 51.8 mm on the long side of the apex and 35.8 mm on the short side (a 1.45 : 1 ratio, against the sketch's 0.9 : 1), so
no single scale and shift can both centre the ring and reach both glass ends. The flattened-pane scan the owner supplied agrees with the glass numbers (ring 660 px from the short end, 1000 px or more from the long end).
The sketch's asymmetry is therefore the inaccurate part. Two other single-scale fits, both rejected for now: apex at the ring with the scale set by the short side (LEDs cover only 59 % of the long flat), or by the long side
(LEDs would run 24 mm past the short end).

*History.* Version 1 put the LEDs only on the half circle, symmetrically, and swept the projected position `x`; version 2 was this same fit (rejected then because the ring was off-centre); version 3 laid the sketch at
10 mm per unit with the ring at the apex (rejected: the LEDs did not cover the glass). Alongside, the owner rejected a wipe tied to physical `x`: the units are watched from the left and at 45 degrees, so the **wipe keeps the
constant speed it has in firmware 0.5/0.6** (a sweep of the flat sketch). **The firmware does not use this model at all**; it only makes the simulator draw where LEDs really are.

**What is assumed, not measured (low confidence, change in `body_geometry.py` and regenerate).**

| Assumption | Value | Why |
|---|---|---|
| The sketch's extent is the glass window | outermost LEDs at the glass ends and the window's top and bottom | The owner's photos, and the matching aspect ratio. Then `MM_PER_U` = 87.6 mm / 4.50 = 19.46. |
| Body outline: back corner radius 8 mm | by eye | Only the top-down outline. |

**What uses it.** Only the [simulator](../lightning-bugs/simulator.md) (`tools/gen_sim.py`): the front view (with a viewing-angle slider), the top-down plan and the flat view. The wipe's bar is drawn as the line of constant sketch position on the glass, moving at the firmware's constant speed. Because the firmware measures the row spacing in sketch units, `WIPE_PITCH` (5.2 units) is about 101 mm on the glass, and the body views draw units that far apart.

**To check on real units.** Light a unit with `lb_scan` or the show and compare the simulator's front and 45-degree views with it; in particular check where the ring sits relative to the apex.
