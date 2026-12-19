"""Where the sketch's LEDs are on a real Pulse X, for drawing the simulator. The firmware does NOT use this.

Used by tools/gen_sim.py. Sources, confidence and the reasoning are in docs/display/pulsex-body-geometry.md. Lengths in millimetres.

The third-party sketch is NOT to scale (owner, 2026-12-19): it is only a reference for where LEDs sit relative to each other and for their
byte numbers. So this is a stand-in until real positions exist: the halo ring (sketch u = 0) is centred on the front, at the apex of the half
circle, and the whole sketch is scaled by one uniform factor, MM_PER_U, the largest that keeps every LED on the glass (the short side
limits it). The glass is a path in plan view (viewer in front, depth toward the viewer positive): the LONG flat (FLAT_LONG mm, x = -R,
left), the half circle of radius R = WIDTH / 2 whose apex is nearest the viewer, and the SHORT flat (FLAT_SHORT mm, x = +R, right).
The wipe is unchanged: it sweeps the flat sketch u at a constant speed in firmware; this only says where each LED is drawn.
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
U_APEX = 0.0                    # the halo ring's centre is dead centre on the front (owner)
_ARC = math.pi * R
MM_PER_U = (FLAT_SHORT + _ARC / 2) / (U_RIGHT - U_APEX)   # 15.1: the largest scale that keeps the rightmost LED on the short flat


def led(u: float, v: float) -> dict:
    """Physical placement of an LED at sketch (u, v). Lengths in tenths of a millimetre (ints).

    x across and depth toward the viewer (plan view), nx/ny the outward normal in the same axes (facing for a viewer at plan angle psi
    is nx sin psi + ny cos psi), z up."""
    a = MM_PER_U * (u - U_APEX)                          # arc length from the apex, + to the right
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
