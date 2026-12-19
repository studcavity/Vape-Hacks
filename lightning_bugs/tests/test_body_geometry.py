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


def test_the_leds_cover_the_whole_glass_from_one_uniform_scale():
    left, right = geo.led(geo.U_LEFT, 0), geo.led(geo.U_RIGHT, 0)
    assert (left["x"], left["depth"]) == (-145, -290), "the far end of the 29 mm flat"
    assert (right["x"], right["depth"]) == (145, -130), "the far end of the 13 mm flat"
    assert left["ny"] == right["ny"] == 0, "both ends are on the flats, facing sideways"
    height = (geo.led(0, geo.V_TOP)["z"] - geo.led(0, geo.V_BOTTOM)["z"]) / 10
    assert abs(height - geo.HEIGHT) < 0.5, "the sketch's height lands on the window's 76 mm with the same scale as across"
    assert abs((geo.U_RIGHT - geo.U_LEFT) / (geo.V_BOTTOM - geo.V_TOP) - geo.S_TOTAL / geo.HEIGHT) < 0.01, "same aspect as the glass"


def test_one_scale_everywhere_no_piecewise_stretching():
    """Arc length along the glass is exactly proportional to u (walk the path and measure it)."""
    def arc_from_left(u):
        p = geo.led(u, 0)
        if p["nx"] == -1.0 and p["ny"] == 0.0:
            return geo.FLAT_LONG - math.hypot(p["x"] / 10 + geo.R, p["depth"] / 10)
        if p["nx"] == 1.0 and p["ny"] == 0.0:
            return geo.FLAT_LONG + math.pi * geo.R + math.hypot(p["x"] / 10 - geo.R, p["depth"] / 10)
        th = math.atan2(p["x"] / 10, p["depth"] / 10)                   # angle from the apex
        return geo.FLAT_LONG + geo.R * (th + math.pi / 2)
    for u in (-1.5, -0.7, 0.0, 0.4, 1.2):
        assert abs(arc_from_left(u) - geo.MM_PER_U * (u - geo.U_LEFT)) < 0.25, u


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
