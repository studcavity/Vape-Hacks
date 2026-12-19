"""Where the sketch's LEDs are on a real Pulse X, for drawing the simulator. The firmware does NOT use this.

Used by tools/gen_sim.py. Sources, confidence and the reasoning are in docs/display/pulsex-body-geometry.md. Lengths in millimetres.

The sketch is laid on the display glass **undistorted**: one sketch unit (one halo-ring radius) is MM_PER_U millimetres both across
and down, and the point U0 between the halo ring and the digit columns (which are dead centre on the front) sits at the apex of the
half circle. The glass is a path of three parts, in plan view (viewer in front, depth toward the viewer is positive):
the LONG flat (FLAT_LONG mm, x = -R, left), the half circle of radius R = WIDTH / 2, and the SHORT flat (FLAT_SHORT mm, x = +R, right).
Sketch distance to the right of the apex is distance along that path. The wipe is unchanged: it sweeps the flat sketch u at a constant
speed, so it is smooth over the whole surface from any viewing angle; this model only says where each LED really is.
"""
import math

WIDTH = 29.0            # body thickness = diameter of the rounded front (owner, 2026-12-19)
BREADTH = 58.0          # front to back
HEIGHT = 76.0           # body without the mouthpiece
FLAT_LONG = 29.0        # flat glass on the long (left) side before the curve begins (owner)
FLAT_SHORT = 13.0       # the same on the short (right) side (owner)
R = WIDTH / 2
MM_PER_U = 10.0         # ASSUMED: one halo-ring radius is about 10 mm, the same across and down (the sketch is not distorted)
U0 = -0.05              # sketch u of the apex: the halo ring is centred at u 0.00 and the digit columns at about -0.10; the owner says both are dead centre
BODY_CENTRE_ABOVE_LEDS = 5.0   # by eye from the product photo: the lit column sits a little below the middle of the body
_ARC = math.pi * R


def led(u: float, v: float) -> dict:
    """Physical placement of an LED at sketch (u, v). Lengths in tenths of a millimetre (ints).

    x across and depth toward the viewer (plan view), nx/ny the outward normal in the same axes (facing for a viewer at plan angle psi
    is nx sin psi + ny cos psi), z up."""
    a = MM_PER_U * (u - U0)                              # arc length from the apex, + to the right
    if a < -_ARC / 2:                                    # on the long flat
        x, d, nx, ny = -R, -(-a - _ARC / 2), -1.0, 0.0
    elif a <= _ARC / 2:                                  # on the half circle
        th = a / R
        x, d, nx, ny = R * math.sin(th), R * math.cos(th), math.sin(th), math.cos(th)
    else:                                                # on the short flat
        x, d, nx, ny = R, -(a - _ARC / 2), 1.0, 0.0
    return {"x": round(x * 10), "depth": round(d * 10), "nx": round(nx, 3), "ny": round(ny, 3), "z": round(-v * MM_PER_U * 10)}


def surface(u0: float = -2.4, u1: float = 2.6, du: float = 0.05) -> dict:
    """The glass path sampled by sketch u, so a page can draw a line on it (the wipe's bar) without redoing the maths."""
    n = round((u1 - u0) / du) + 1
    pts = [led(u0 + i * du, 0) for i in range(n)]
    return {"u0": u0, "du": du, **{k: [p[k] for p in pts] for k in ("x", "depth", "nx", "ny")}}


def body() -> dict:
    """Outline numbers for drawing, tenths of a millimetre."""
    t = lambda mm: round(mm * 10)
    return {"width": t(WIDTH), "breadth": t(BREADTH), "height": t(HEIGHT), "radius": t(R),
            "flat_long": t(FLAT_LONG), "flat_short": t(FLAT_SHORT), "centre_above_leds": t(BODY_CENTRE_ABOVE_LEDS)}
