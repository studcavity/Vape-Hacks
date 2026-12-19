"""The Pulse X body as the LEDs see it: a semicircular front that the display wraps around.

One place for the numbers, used by tools/gen_sketch_pos.py (firmware SKP_X) and tools/gen_sim.py (simulator), so they cannot
disagree. Sources, confidence and the reasoning are in docs/display/pulsex-body-geometry.md. All lengths here are millimetres.

Model (top-down plan, viewer in front): the front of the body is a half circle of radius R = WIDTH / 2. The sketch's
horizontal axis `u` is unrolled onto that arc: u = U0 is the apex (nearest the viewer), and one sketch unit of u is
MM_PER_U millimetres of arc length. A LED at arc length s sits at angle th = s / R from the apex:
    x = R sin th   (across, as the viewer sees it)       depth = R cos th   (toward the viewer)
    outward normal = (sin th, cos th); facing = cos th (1 face on, 0 edge on)
Vertical position is just v (sketch v is DOWN, one unit = MM_PER_U mm): the display does not curve vertically.
"""
import math

WIDTH = 29.0            # body thickness = diameter of the rounded front, owner, 2026-12-19
BREADTH = 58.0          # front to back
HEIGHT = 76.0           # body without the mouthpiece
FLAT_LONG = 29.0        # flat glass on the long side before the curve begins (body outline only; owner)
FLAT_SHORT = 13.0       # the same on the short side (owner)
R = WIDTH / 2
MM_PER_U = 10.0         # ASSUMED: one halo-ring radius is about 10 mm. Chosen so the sketch's whole u range (-2.13 .. 2.37) just
                        # fits the half circle; cross-checked against the lit column's height in the product photos (about 8 mm).
U0 = 0.12               # ASSUMED: sketch u of the apex = the middle of the sketch's u range
BODY_CENTRE_ABOVE_LEDS = 5.0   # by eye from the product photo: the lit column sits a little below the middle of the body


def led(u: float, v: float) -> dict:
    """Physical placement of an LED at sketch (u, v) in radii. Lengths in tenths of a millimetre (ints), as the firmware wants."""
    th = max(-math.pi / 2, min(math.pi / 2, MM_PER_U * (u - U0) / R))
    return {
        "x": round(R * math.sin(th) * 10),
        "depth": round(R * math.cos(th) * 10),
        "facing": round(math.cos(th), 3),
        "z": round(-v * MM_PER_U * 10),            # up is positive
    }


def body() -> dict:
    """Outline numbers for drawing, tenths of a millimetre."""
    t = lambda mm: round(mm * 10)
    return {"width": t(WIDTH), "breadth": t(BREADTH), "height": t(HEIGHT), "radius": t(R),
            "flat_long": t(FLAT_LONG), "flat_short": t(FLAT_SHORT), "centre_above_leds": t(BODY_CENTRE_ABOVE_LEDS)}
