---
type: Reference
title: "Pulse X body geometry: the display glass wraps the front"
description: "Where the 144 LEDs sit on the display glass of a Geek Bar Pulse X (29 mm flat, half circle, 13 mm flat): the stand-in placement (ring centred, one uniform scale), the flattened-pane scan, and why the firmware does not use it."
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

**The sketch is not to scale (owner, 2026-12-19).** It is only a reference for where LEDs sit *relative to each other* and for their byte numbers. Its size and its left/right balance (2.13 units left of the ring, 2.37 right,
against 51.8 mm and 35.8 mm of glass on the two sides of the apex) cannot be trusted. Real positions are to come from the owner's flattened-pane scan (see below); until then the simulator uses a stand-in.

**Stand-in model (used now).** The glass is a path in the plan view (viewer in front): the 29 mm long flat on the left (`x = -R`, running front to back), the half circle (arc 45.6 mm, apex nearest the viewer), the 13 mm
short flat on the right. The **halo ring is centred on the apex**, dead centre on the front, and the whole sketch is scaled by **one uniform factor**, `MM_PER_U` = 15.1 mm per halo-ring radius: the largest that keeps every LED
on the glass (the short side limits it, the rightmost LED lands exactly at the end of the 13 mm flat). No per-region stretching. Each LED gets `x`, `depth`, an outward normal and a height; an LED's **facing** for a viewer at plan angle
`psi` from straight on is `normal . (sin psi, cos psi)`, which the simulator uses to squeeze and dim it. Consequence: the LEDs cover the half circle and the short flat fully, but the long flat only to 9 mm short of its end;
the owner's photos show LEDs over almost all of it, which is one reason to replace this with scan positions.

*History.* Version 1 put the LEDs only on the half circle and swept projected `x`; version 2 fitted the sketch's whole extent to the glass (ring 10 mm off the apex); version 3 used 10 mm per unit. Rejected in turn for wrong coverage
or an off-centre ring. The owner also rejected a wipe tied to physical `x` (units are watched from the left and at 45 degrees), so the **wipe keeps the constant speed it has in firmware 0.5/0.6** (a sweep of the flat sketch).
**The firmware does not use this model at all**; it only makes the simulator draw where LEDs are.

| Assumption | Value | Why |
|---|---|---|
| Ring centred at the apex | `U_APEX` = 0 | Owner: the ring and digits are dead centre on the front. |
| Uniform scale | 15.1 mm per unit | Largest that keeps the sketch on the glass; the sketch is not to scale, so this is a placeholder. |
| Body outline: back corner radius 8 mm | by eye | Only the top-down outline. |

**What uses it.** Only the [simulator](../lightning-bugs/simulator.md) (`tools/gen_sim.py`): the front view (with a viewing-angle slider), the top-down plan and the flat view. The wipe's bar is drawn as the line of constant sketch position on the glass, moving at the firmware's constant speed. Because the firmware measures the row spacing in sketch units, `WIPE_PITCH` (5.2 units) is about 78 mm in the body views, which draw units that far apart.

**To check on real units.** Light a unit with `lb_scan` or the show and compare the simulator's front and 45-degree views with it; in particular check where the ring sits relative to the apex.
