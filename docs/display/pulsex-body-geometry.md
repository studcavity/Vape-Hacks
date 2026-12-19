---
type: Reference
title: "Pulse X body geometry: the display glass wraps the front"
description: "Where the 144 LEDs sit on the display glass of a Geek Bar Pulse X (29 mm flat, half circle, 13 mm flat), with the sketch laid on undistorted: the owner's measurements, assumptions, and why the firmware does not use it."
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

**Our model (third version; the owner steered each change).** The sketch is laid on the glass **undistorted**: one halo-ring radius is `MM_PER_U` = 10 mm both across and down, and the point `U0` = -0.05
(between the halo ring, centred at u 0.00, and the digit columns, at about -0.10) sits at the **apex** of the half circle, because the owner says the ring and the digits are dead centre on the front and
vertically in line. Sketch distance to the right of the apex is distance along the glass path, in the plan view (viewer in front): the long flat on the left (`x = -R`, running front to back), the half
circle (arc 45.6 mm, apex nearest the viewer), the short flat on the right (`x = +R`). The sketch is 4.5 units (45 mm) wide, so it fills the half circle and reaches about 1.4 mm onto the short flat; the
29 mm and 13 mm flats are mostly glass beyond the LEDs. Each LED gets `x`, `depth`, an outward normal and a height; an LED's **facing** for a viewer at plan angle `psi` from straight on is
`normal . (sin psi, cos psi)`, which the simulator uses to squeeze and dim it.

*History.* Version 1 put the LEDs only on the half circle, symmetrically, and swept the projected position `x`; version 2 stretched the whole sketch across all 87.6 mm of glass. The owner rejected both: the
ring and digits must be dead centre, and the **wipe must keep the constant speed it has in firmware 0.5/0.6** (a sweep of the flat sketch), because the units are watched from the left and at 45 degrees, not just
the front, so a sweep tied to one viewing direction looks stretched and time-distorted from the others. So **the firmware does not use this model at all**; it only makes the simulator draw where LEDs really are.

**What is assumed, not measured (low confidence, change in `body_geometry.py` and regenerate).**

| Assumption | Value | Why |
|---|---|---|
| Undistorted scale (`MM_PER_U`) | 10 mm per halo-ring radius, across and down | The lit column (top digits to droplet) then spans about 39 mm, near the product photo; and the sketch then just fits the half circle. |
| Apex at sketch u -0.05 | `U0` | Ring and digits are dead centre (owner). |
| Body's vertical centre 5 mm above the lit column's | by eye | Only affects the drawn body outline. |
| Back corner radius 8 mm | by eye | Only the top-down outline. |

**What uses it.** Only the [simulator](../lightning-bugs/simulator.md) (`tools/gen_sim.py`): the front view (with a viewing-angle slider), the top-down plan and the flat view. The wipe's bar is drawn as the line of constant sketch position on the glass, moving at the firmware's constant speed.

**To check on real units.** Compare the simulator's front view, and the view from 45 degrees, with a lit unit. Measuring the lit column's height in mm would replace the main assumption.
