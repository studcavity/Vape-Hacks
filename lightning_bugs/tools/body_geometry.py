"""Where the 144 LEDs are on a real Pulse X, for drawing the simulator. The firmware does NOT use this.

Used by tools/gen_sim.py. Sources, confidence and the reasoning are in docs/display/pulsex-body-geometry.md. Lengths in millimetres.

Positions come from docs/display/pulsex-scan-positions.csv (tools/register_scan.py: the third-party sketch, which is not to scale, registered against the
owner's flattened-pane scan): for each LED, s = distance along the glass from the apex, + toward the short flat, and z = height. The glass is a path
in plan view (viewer in front, depth toward the viewer positive): the LONG flat (FLAT_LONG mm, x = -R, left, running front to back), the half circle of
radius R = WIDTH / 2 whose apex is nearest the viewer, and the SHORT flat (FLAT_SHORT mm, x = +R, right). The wipe is unchanged: it sweeps the flat sketch
u at a constant speed in firmware; this only says where each LED is drawn.
"""
import csv
import math
from pathlib import Path

POSITIONS = Path(__file__).resolve().parent.parent.parent / "docs" / "display" / "pulsex-scan-positions.csv"
SKETCH = POSITIONS.with_name("pulsex-sketch-coords.csv")

WIDTH = 29.0            # body thickness = diameter of the rounded front (owner, 2026-12-19)
BREADTH = 58.0          # front to back
HEIGHT = 76.0           # body without the mouthpiece
FLAT_LONG = 29.0        # flat glass on the long (left) side before the curve begins (owner)
FLAT_SHORT = 13.0       # the same on the short (right) side (owner)
R = WIDTH / 2
_ARC = math.pi * R


def place(s: float, z: float) -> dict:
    """Plan position of the point s mm along the glass from the apex (+ toward the short flat), z mm up. Lengths in tenths of a mm (ints).

    x across and depth toward the viewer (plan view), nx/ny the outward normal in the same axes (facing for a viewer at plan angle psi
    is nx sin psi + ny cos psi). Past the end of a flat the flat just continues."""
    if s < -_ARC / 2:                                    # on the long flat
        x, d, nx, ny = -R, -(-s - _ARC / 2), -1.0, 0.0
    elif s <= _ARC / 2:                                  # on the half circle
        th = s / R
        x, d, nx, ny = R * math.sin(th), R * math.cos(th), math.sin(th), math.cos(th)
    else:                                                # on the short flat
        x, d, nx, ny = R, -(s - _ARC / 2), 1.0, 0.0
    return {"x": round(x * 10), "depth": round(d * 10), "nx": round(nx, 3), "ny": round(ny, 3), "z": round(z * 10)}


def leds() -> list[dict]:
    """The 144 LEDs in sketch-id order: region, source ('matched' to a scan point, 'predicted', or 'group') and place()."""
    rows = list(csv.DictReader(POSITIONS.open()))
    assert [int(r["sketch_id"]) for r in rows] == list(range(144))
    return [{"region": r["region"], "source": r["source"], "s": float(r["s_mm"]), **place(float(r["s_mm"]), float(r["z_mm"]))} for r in rows]


def surface() -> dict:
    """The glass sampled against sketch u, so a page can draw the wipe's bar (a line of constant sketch u in firmware) on it.

    The sketch is not to scale, so u and s are related only through the LEDs: s as a function of u is the monotone (isotonic) fit of the 144 LEDs'
    (u, s) pairs, then linearly interpolated, and the bar is drawn at that s. It is a guide to where the wipe is, not a measurement."""
    us = [float(r["u"]) for r in csv.DictReader(SKETCH.open())]
    ss = [p["s"] for p in leds()]
    order = sorted(range(144), key=lambda i: us[i])
    blocks = []                                          # pool adjacent violators: s grows with u (the short flat is the sketch's right)
    for i in order:
        blocks.append([ss[i], 1, us[i], us[i]])
        while len(blocks) > 1 and blocks[-2][0] / blocks[-2][1] > blocks[-1][0] / blocks[-1][1]:
            b = blocks.pop(); a = blocks.pop()
            blocks.append([a[0] + b[0], a[1] + b[1], a[2], b[3]])
    knots = [((b[2] + b[3]) / 2, b[0] / b[1]) for b in blocks]
    u0, du, n = -2.4, 0.05, 101
    grid = []
    for k in range(n):
        u = u0 + k * du
        if u <= knots[0][0]:
            s = knots[0][1]
        elif u >= knots[-1][0]:
            s = knots[-1][1]
        else:
            j = next(j for j in range(len(knots) - 1) if knots[j][0] <= u <= knots[j + 1][0])
            (ua, sa), (ub, sb) = knots[j], knots[j + 1]
            s = sa + (sb - sa) * (u - ua) / (ub - ua) if ub > ua else sa
        grid.append(place(s, 0))
    return {"u0": u0, "du": du, **{k: [p[k] for p in grid] for k in ("x", "depth", "nx", "ny")}}


def body() -> dict:
    """Outline numbers for drawing, tenths of a millimetre; mm_per_u is the mean scale of the sketch's width on the glass (a guide for spacing units)."""
    t = lambda mm: round(mm * 10)
    ss = [p["s"] for p in leds()]
    us = [float(r["u"]) for r in csv.DictReader(SKETCH.open())]
    return {"width": t(WIDTH), "breadth": t(BREADTH), "height": t(HEIGHT), "radius": t(R),
            "flat_long": t(FLAT_LONG), "flat_short": t(FLAT_SHORT), "mm_per_u": round((max(ss) - min(ss)) / (max(us) - min(us)), 3)}
