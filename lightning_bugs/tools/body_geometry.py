"""Where the sketch's LEDs are on a real Pulse X, for drawing the simulator. The firmware does NOT use this.

Used by tools/gen_sim.py. Sources, confidence and the reasoning are in docs/display/pulsex-body-geometry.md. Lengths in millimetres.

The sketch is fitted onto the display glass by a translation and ONE uniform scale of the whole array (no per-region stretching, the
owner's rule): the sketch's bounding box (4.50 x 3.89 units) has the same shape as the glass window (87.6 x 76 mm), so one scale,
MM_PER_U, puts the leftmost LED at the far end of the long flat, the rightmost at the far end of the short flat, and the top and bottom
LEDs at the top and bottom of the window. The glass is a path of three parts, in plan view (viewer in front, depth toward the viewer is
positive): the LONG flat (FLAT_LONG mm, x = -R, left), the half circle of radius R = WIDTH / 2 whose apex is nearest the viewer, and
the SHORT flat (FLAT_SHORT mm, x = +R, right). A sketch LED's arc length from the long end is MM_PER_U * (u - U_LEFT).
The wipe is unchanged: it sweeps the flat sketch u at a constant speed in firmware; this only says where each LED really is.
"""
import math

WIDTH = 29.0            # body thickness = diameter of the rounded front (owner, 2026-12-19)
BREADTH = 58.0          # front to back
HEIGHT = 76.0           # body without the mouthpiece
FLAT_LONG = 29.0        # flat glass on the long (left) side before the curve begins (owner)
FLAT_SHORT = 13.0       # the same on the short (right) side (owner)
R = WIDTH / 2
S_TOTAL = FLAT_LONG + math.pi * R + FLAT_SHORT
U_LEFT, U_RIGHT = -2.13, 2.37   # the sketch's horizontal extent (the CSV's min and max u; a test checks)
V_TOP, V_BOTTOM = -1.71, 2.18   # and vertical extent (v is DOWN)
MM_PER_U = S_TOTAL / (U_RIGHT - U_LEFT)   # 19.46: one halo-ring radius, the same across and down. ASSUMED: the sketch's extent is the glass window
                                          # (the aspect ratios agree to 0.2 %: sketch 1.155, glass 87.6 / 76 = 1.153)
_ARC = math.pi * R


def led(u: float, v: float) -> dict:
    """Physical placement of an LED at sketch (u, v). Lengths in tenths of a millimetre (ints).

    x across and depth toward the viewer (plan view), nx/ny the outward normal in the same axes (facing for a viewer at plan angle psi
    is nx sin psi + ny cos psi), z up."""
    a = MM_PER_U * (u - U_LEFT) - FLAT_LONG - _ARC / 2   # arc length from the apex, + to the right
    if a < -_ARC / 2:                                    # on the long flat
        x, d, nx, ny = -R, -(-a - _ARC / 2), -1.0, 0.0
    elif a <= _ARC / 2:                                  # on the half circle
        th = a / R
        x, d, nx, ny = R * math.sin(th), R * math.cos(th), math.sin(th), math.cos(th)
    else:                                                # on the short flat
        x, d, nx, ny = R, -(a - _ARC / 2), 1.0, 0.0
    return {"x": round(x * 10), "depth": round(d * 10), "nx": round(nx, 3), "ny": round(ny, 3), "z": round(-(v - (V_TOP + V_BOTTOM) / 2) * MM_PER_U * 10)}      # up, 0 at the middle of the window


def surface(u0: float = -2.4, u1: float = 2.6, du: float = 0.05) -> dict:
    """The glass path sampled by sketch u, so a page can draw a line on it (the wipe's bar) without redoing the maths."""
    n = round((u1 - u0) / du) + 1
    pts = [led(u0 + i * du, 0) for i in range(n)]
    return {"u0": u0, "du": du, **{k: [p[k] for p in pts] for k in ("x", "depth", "nx", "ny")}}


def body() -> dict:
    """Outline numbers for drawing, tenths of a millimetre (mm_per_u is mm; v_mid a sketch v)."""
    t = lambda mm: round(mm * 10)
    return {"width": t(WIDTH), "breadth": t(BREADTH), "height": t(HEIGHT), "radius": t(R),
            "flat_long": t(FLAT_LONG), "flat_short": t(FLAT_SHORT), "mm_per_u": MM_PER_U, "v_mid": (V_TOP + V_BOTTOM) / 2}
