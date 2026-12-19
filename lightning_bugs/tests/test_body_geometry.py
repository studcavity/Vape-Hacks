"""The body model (tools/body_geometry.py), used only to draw the simulator; the firmware does not use it."""
import csv
import math
import sys
from pathlib import Path

LB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LB / "tools"))
import body_geometry as geo  # noqa: E402

ROWS = list(csv.DictReader((LB.parent / "docs" / "display" / "pulsex-sketch-coords.csv").open()))
US = [float(r["u"]) for r in ROWS]
VS = [float(r["v"]) for r in ROWS]


def test_the_extent_constants_are_the_csv_extent():
    assert (geo.U_LEFT, geo.U_RIGHT) == (min(US), max(US))
    assert (geo.V_TOP, geo.V_BOTTOM) == (min(VS), max(VS))


def test_the_ring_is_dead_centre_on_the_front():
    for u in (0.0,):
        p = geo.led(u, 0)
        assert p["x"] == 0 and p["depth"] == 145 and p["ny"] == 1.0
    halo = [float(r["u"]) for r in ROWS if r["region"] == "halo"]
    assert abs((min(halo) + max(halo)) / 2) < 0.02, "the ring really is centred on sketch u = 0"


def test_every_led_is_on_the_glass_and_the_short_side_limits_the_scale():
    for u in US:
        p = geo.led(u, 0)
        assert p["depth"] >= -130 and p["x"] >= -145, f"u {u} is past the end of a flat"
    assert geo.led(geo.U_RIGHT, 0)["depth"] == -130, "the rightmost LED is exactly at the far end of the 13 mm flat"
    assert geo.led(geo.U_LEFT, 0)["depth"] > -290, "and the left side stops short of the end of the 29 mm flat"


def test_one_scale_everywhere_no_piecewise_stretching():
    """Arc length along the glass is exactly proportional to the distance from the ring (walk the path and measure it)."""
    def arc_from_apex(u):
        p = geo.led(u, 0)
        if p["nx"] == -1.0 and p["ny"] == 0.0:
            return -(geo._ARC / 2 + math.hypot(p["x"] / 10 + geo.R, p["depth"] / 10))
        if p["nx"] == 1.0 and p["ny"] == 0.0:
            return geo._ARC / 2 + math.hypot(p["x"] / 10 - geo.R, p["depth"] / 10)
        return geo.R * math.atan2(p["x"] / 10, p["depth"] / 10)
    for u in (-2.0, -1.5, -0.7, 0.4, 1.2, 2.3):
        assert abs(arc_from_apex(u) - geo.MM_PER_U * u) < 0.25, u


def test_x_never_goes_backward_along_the_glass():
    xs = [geo.led(u / 20, 0)["x"] for u in range(-43, 48)]
    assert xs == sorted(xs)


def test_the_surface_table_agrees_with_the_model():
    t = geo.surface()
    i = 17
    p = geo.led(t["u0"] + i * t["du"], 0)
    assert (t["x"][i], t["depth"][i]) == (p["x"], p["depth"])


def test_the_body_matches_the_owners_numbers():
    b = geo.body()
    assert (b["width"], b["breadth"], b["height"]) == (290, 580, 760)
    assert (b["flat_long"], b["flat_short"]) == (290, 130)
