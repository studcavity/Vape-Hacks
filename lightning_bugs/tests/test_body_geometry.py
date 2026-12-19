"""The body model (tools/body_geometry.py), used only to draw the simulator; the firmware does not use it."""
import csv
import math
import sys
from pathlib import Path

LB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LB / "tools"))
import body_geometry as geo  # noqa: E402

ROWS = list(csv.DictReader((LB.parent / "docs" / "display" / "pulsex-sketch-coords.csv").open()))


def mean_u(region):
    us = [float(r["u"]) for r in ROWS if r["region"] == region]
    return (min(us) + max(us)) / 2


def test_the_ring_and_the_digits_are_dead_centre_on_the_front():
    for region in ("halo", "digit-top", "digit-bottom"):
        p = geo.led(mean_u(region), 0)
        assert abs(p["x"]) <= 15, f"{region} is within 1.5 mm of the middle of the front"
        assert p["ny"] > 0.99, "and faces the viewer"


def test_the_sketch_is_laid_on_undistorted():
    """Equal sketch distance is equal distance along the glass, across and down alike (on the arc, chord ~ arc near the apex)."""
    a, b = geo.led(geo.U0, 0), geo.led(geo.U0 + 0.1, 0)
    assert abs(math.hypot(b["x"] - a["x"], b["depth"] - a["depth"]) - geo.MM_PER_U) <= 1       # 0.1 u = 1 mm = 10 tenths
    assert geo.led(0, 1)["z"] - geo.led(0, 0)["z"] == -round(geo.MM_PER_U * 10)


def test_the_glass_is_29_flat_then_a_half_circle_then_13_flat():
    arc = math.pi * geo.R
    u_left_tangent = geo.U0 - arc / 2 / geo.MM_PER_U
    u_right_tangent = geo.U0 + arc / 2 / geo.MM_PER_U
    far_left = geo.led(u_left_tangent - geo.FLAT_LONG / geo.MM_PER_U, 0)
    assert (far_left["x"], far_left["depth"]) == (-145, -290)
    far_right = geo.led(u_right_tangent + geo.FLAT_SHORT / geo.MM_PER_U, 0)
    assert (far_right["x"], far_right["depth"]) == (145, -130)
    assert geo.led(u_left_tangent - 1, 0)["ny"] == 0 and geo.led(u_right_tangent + 1, 0)["ny"] == 0, "the flats face sideways"


def test_x_never_goes_backward_along_the_glass():
    xs = [geo.led(u / 20, 0)["x"] for u in range(-50, 54)]
    assert xs == sorted(xs)


def test_the_whole_sketch_is_on_the_glass_with_the_right_side_barely_past_the_curve():
    ends = [float(r["u"]) for r in ROWS]
    assert geo.led(min(ends), 0)["x"] > -145, "the left end is still on the half circle"
    assert geo.led(max(ends), 0)["depth"] >= -20, "the right end is within 2 mm of the end of the curve"


def test_the_surface_table_agrees_with_the_model():
    t = geo.surface()
    i = 17
    p = geo.led(t["u0"] + i * t["du"], 0)
    assert (t["x"][i], t["depth"][i]) == (p["x"], p["depth"])


def test_the_body_matches_the_owners_numbers():
    b = geo.body()
    assert (b["width"], b["breadth"], b["height"]) == (290, 580, 760)
    assert (b["flat_long"], b["flat_short"]) == (290, 130)
