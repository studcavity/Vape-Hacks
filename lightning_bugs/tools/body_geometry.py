"""The Pulse X body as the LEDs see it: display glass that runs flat, around a half circle, then flat again.

One place for the numbers, used by tools/gen_sketch_pos.py (firmware SKP_X) and tools/gen_sim.py (simulator), so they cannot
disagree. Sources, confidence and the reasoning are in docs/display/pulsex-body-geometry.md. All lengths here are millimetres.

Model (top-down plan, viewer in front, depth toward the viewer is positive): the glass is a path of three parts, left to right:
  - the LONG flat, FLAT_LONG mm, on the left (x = -R, running from the back toward the front),
  - the half circle of radius R = WIDTH / 2, apex nearest the viewer,
  - the SHORT flat, FLAT_SHORT mm, on the right (x = +R, running from the front toward the back).
The sketch's horizontal axis is unrolled onto that path: its leftmost LED (U_LEFT) is the far end of the long flat, its rightmost
(U_RIGHT) the far end of the short flat, linearly in between. So an LED's position is its arc length along the glass:
    s = (u - U_LEFT) / (U_RIGHT - U_LEFT) * (FLAT_LONG + pi R + FLAT_SHORT)
and from s we get x (across, as seen from the front), depth, and the outward normal. Vertical position is sketch v times MM_PER_V
(the display does not curve vertically). The wipe sweeps x, so it crosses the half circle as a viewer in front sees it; the flats,
which run front to back, are hit all at once at the two edges.
"""
import math

WIDTH = 29.0            # body thickness = diameter of the rounded front (owner, 2026-12-19)
BREADTH = 58.0          # front to back
HEIGHT = 76.0           # body without the mouthpiece
FLAT_LONG = 29.0        # flat glass on the long (left) side before the curve begins (owner)
FLAT_SHORT = 13.0       # the same on the short (right) side (owner)
R = WIDTH / 2
S_TOTAL = FLAT_LONG + math.pi * R + FLAT_SHORT
U_LEFT, U_RIGHT = -2.13, 2.37   # ASSUMED: the sketch's outermost LEDs are at the two ends of the glass (tests check these equal the CSV's extent)
MM_PER_V = 10.0         # ASSUMED: one sketch v unit (one halo-ring radius) is about 10 mm of height (the lit column then spans ~39 mm)
BODY_CENTRE_ABOVE_LEDS = 5.0   # by eye from the product photo: the lit column sits a little below the middle of the body


def led(u: float, v: float) -> dict:
    """Physical placement of an LED at sketch (u, v). Lengths in tenths of a millimetre (ints), as the firmware wants.

    x across and depth toward the viewer (plan view), z up; nx, ny the outward normal in the same plan axes;
    facing = ny: how squarely it faces a viewer in front (1 face on, 0 edge on, negative would face away)."""
    s = min(max((u - U_LEFT) / (U_RIGHT - U_LEFT), 0.0), 1.0) * S_TOTAL
    if s <= FLAT_LONG:
        x, d, nx, ny = -R, -(FLAT_LONG - s), -1.0, 0.0
    elif s <= FLAT_LONG + math.pi * R:
        phi = (s - FLAT_LONG) / R                       # 0 at the left tangent point, pi/2 at the apex, pi at the right
        x, d, nx, ny = -R * math.cos(phi), R * math.sin(phi), -math.cos(phi), math.sin(phi)
    else:
        x, d, nx, ny = R, -(s - FLAT_LONG - math.pi * R), 1.0, 0.0
    return {"x": round(x * 10), "depth": round(d * 10), "nx": round(nx, 3), "ny": round(ny, 3),
            "facing": round(max(ny, 0.0), 3), "z": round(-v * MM_PER_V * 10)}


def body() -> dict:
    """Outline numbers for drawing, tenths of a millimetre."""
    t = lambda mm: round(mm * 10)
    return {"width": t(WIDTH), "breadth": t(BREADTH), "height": t(HEIGHT), "radius": t(R),
            "flat_long": t(FLAT_LONG), "flat_short": t(FLAT_SHORT), "centre_above_leds": t(BODY_CENTRE_ABOVE_LEDS),
            "mm_per_v": MM_PER_V}
