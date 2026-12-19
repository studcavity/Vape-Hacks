---
type: Reference
title: "Pulse X body geometry: the display glass wraps the front"
description: "Where the 144 LEDs sit on the display glass of a Geek Bar Pulse X (29 mm flat, half circle, 13 mm flat): the owner's scan registered against the (not to scale) sketch, what is verified and what is not, and why the firmware does not use it."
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
against 51.8 mm and 35.8 mm of glass on the two sides of the apex) cannot be trusted. Real positions come from the owner's flattened-pane scan (below).

**Positions from the scan (used now; tools/detect_scan_points.py, tools/register_scan.py, docs/display/`pulsex-scan-points.csv` and `pulsex-scan-positions.csv`).** The owner's flattened-pane scan (1080 x 1897 px, the
glass laid flat with its long axis vertical; committed as [`pulsex-pane-scan.webp`](pulsex-pane-scan.webp), sha256 `004da066074a126a880e47e204905dd18ddf68d05ab8a1231dd31a7a7d5cd7a7`; supplied by the owner on 2026-12-19 as a GitHub-hosted image, whose original author and licence we have not confirmed) shows the LEDs' real layout: big constellation points, the digits, the X, the ring, the bolt and the droplet. Each big point is one LED (owner). The scan runs
**sketch right = scan top = the short flat**, sketch top = scan left.
1. *Detect.* 81 big points (yellow rings with green centres and the slightly smaller plain ones), found by thresholding the yellow ink, filling the rings and opening with a 5 px disk.
2. *Match the field LEDs* (78: sketch 62 to 73, 75, 77 to 111, 114 to 117 on the left; 118 to 143 on the right). The sketch's right field goes with the scan's top half (25 points for 26 LEDs) and its left field with the bottom half
   (56 points for 52 LEDs). Within each, repeated optimal assignment under a transform that starts as a bounding-box fit, becomes affine, then a smooth thin-plate-spline warp, because the sketch is hand drawn and not to scale.
   Result: 77 LEDs matched to a scan point, 1 (no point left over) placed at the warp's prediction, 4 scan points unused. **Checked by eye** on an overlay with the sketch numbers: chains the sketch numbers together
   (125-126-127, 66-67-70, 94-97-98-99, 81-82-86-87) lie along the scan's constellation lines. **Not verified on hardware.**
3. *Place the icons* (digits 0 to 15 and 40 to 55, X 16 to 27, ring 30 to 39 and 56 to 59, bolt, droplet; 66 LEDs): the sketch group's bounding box is mapped onto that group's bounding box in the scan. Which digit segment or
   ring sector is which *inside* a group is the sketch's order, **not verified**.
4. *To the glass.* The ring centre is the apex (`s` = 0, dead centre on the front); `s` is the distance along the glass toward the short flat, `z` the height, from the scan at `PX_PER_MM` = 18.6, set so the scan's
   top edge of the glass is the far end of the 13 mm flat. That puts the lowest LEDs 46.9 mm toward the long side, 5 mm short of the end of the 29 mm flat (about 83 % of it covered; the owner's photo shows "almost all").
   LEDs span 26.8 mm toward the short side (the scan's topmost LEDs are about 8 mm short of the glass edge) and +-27.7 mm in height.

The simulator's wipe bar is only a guide: the firmware sweeps the flat sketch's `u`, and on the real layout a line of constant `u` is not straight. The page draws the bar at the glass position of a monotone fit of the LEDs'
(u, s) pairs; the lit LEDs themselves are what is accurate.

*History.* Versions 1 to 5 were placements of the sketch itself. Version 1 put the LEDs only on the half circle and swept projected `x`; version 2 fitted the sketch's whole extent to the glass (ring 10 mm off the apex); version 3 used 10 mm per unit. Rejected in turn for wrong coverage
or an off-centre ring; version 5 (ring centred, one uniform scale of 15.1 mm per unit) was the stand-in before the scan. The owner also rejected a wipe tied to physical `x` (units are watched from the left and at 45 degrees), so the **wipe keeps the constant speed it has in firmware 0.5/0.6** (a sweep of the flat sketch).
**The firmware does not use this model at all**; it only makes the simulator draw where LEDs are.

| Assumption | Value | Why |
|---|---|---|
| Ring centre = apex | the scan's ring centre | Owner: the ring and digits are dead centre on the front. |
| Scan scale | 18.6 px per mm | The scan's top glass edge is taken as the end of the 13 mm flat; the lowest LEDs then land 5 mm inside the end of the long flat, consistent. |
| Icon positions inside a group | the sketch's order | Only the group boxes come from the scan. |
| Body outline: back corner radius 8 mm | by eye | Only the top-down outline. |

**What uses it.** Only the [simulator](../lightning-bugs/simulator.md) (`tools/gen_sim.py`): the front view (with a viewing-angle slider), the top-down plan and the flat view. The wipe's bar is drawn as the line of constant sketch position on the glass, moving at the firmware's constant speed. Because the firmware measures the row spacing in sketch units, `WIPE_PITCH` (5.2 units) is about 78 mm in the body views, which draw units that far apart.

**Open items (owner, 2026-12-19, plus our own).** None of these is started.
1. **Straighten the digits.** The icon groups are placed by a bounding box each, so the digits are only roughly square. Detect each digit's segments in the scan (white bars) and snap each digit to a plumb, square grid, the two digit columns to the same vertical line, and the segments to their true shapes.
2. **Test on a real unit.** Light a handful of single LEDs with `lb_scan` (or the show) and compare with the scan and with the simulator: the ring against the apex, the digits against their column, and the long flat's end. Record the result next to this table.
3. **Map the LEDs directly onto the constellations with a test firmware.** Replace the sketch-based matching for the field LEDs by observation: a probe sketch that lights one LED at a time (or in a binary-coded sequence, so a phone video can decode all 144 in seconds) and a way to record which constellation point lights. That gives byte number to scan point with no sketch in between, and settles the 77 matched, 1 predicted and 4 unused points. It also tells us whether the plain medium dots and the fans of tiny dots are LEDs.
4. **Per-segment icons.** Detect the X strokes (blue), the bolt and droplet, and the ring's 14 sectors (green clusters) in the scan, so icon LEDs have their own positions and not a box position; verify the segment order inside the digits.
5. **Dewarp the scan.** The foil is creased and the scan is slightly skewed (see the curved edge near the bottom and the unevenly spaced rows): fit a smooth warp from the scan to a flat plane using the regular dot rows before reading positions off it.
6. **Calibrate the scale.** `PX_PER_MM` (18.6) is derived from the glass edge and the apex; a ruler or a known feature (the digit height, the flex's pad pitch, the connector) would confirm or replace it. Same for the apex: confirm the ring centre is exactly dead centre.
7. **Unused scan points and fans.** Four big points are matched to no sketch LED, and the corner fans of tiny dots (probably one LED per fan, or per row) are not in the table; decide what they are.
8. **Hand the positions to the firmware, if wanted.** The wipe still sweeps the flat sketch; sweeping from the real positions (or from distance along the glass) is possible once the positions are trusted, but the owner wants constant speed, so it would need design.
9. **Keep the simulator honest.** Show each LED's `source` (matched, predicted or group) in the page so shaky positions are visible, and re-run `tools/register_scan.py` after any change to the points.

**To check on real units.** Light a unit with `lb_scan` or the show and compare the simulator's front and 45-degree views with it; in particular check where the ring sits relative to the apex.
