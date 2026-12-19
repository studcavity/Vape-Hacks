"""The curved-body model (tools/body_geometry.py) and the data derived from it."""
import csv
import math
import re
import sys
from pathlib import Path

LB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LB / "tools"))
import body_geometry as geo  # noqa: E402

ROWS = list(csv.DictReader((LB.parent / "docs" / "display" / "pulsex-sketch-coords.csv").open()))
US = [float(r["u"]) for r in ROWS]


def test_the_glass_ends_are_the_outermost_leds_of_the_sketch():
    assert (geo.U_LEFT, geo.U_RIGHT) == (min(US), max(US))


def test_the_glass_is_29_flat_then_a_half_circle_then_13_flat():
    left, right = geo.led(geo.U_LEFT, 0), geo.led(geo.U_RIGHT, 0)
    assert (left["x"], left["depth"]) == (-145, -290), "far end of the 29 mm flat, at the back"
    assert (right["x"], right["depth"]) == (145, -130), "far end of the 13 mm flat"
    assert left["facing"] == right["facing"] == 0, "the flats face sideways"
    # arc length along the glass is proportional to u: the left end to the first tangent point is 29 of the 87.6 mm
    u_tangent = geo.U_LEFT + (geo.U_RIGHT - geo.U_LEFT) * geo.FLAT_LONG / geo.S_TOTAL
    t = geo.led(u_tangent + 1e-6, 0)
    assert t["x"] == -145 and abs(t["depth"]) <= 1


def test_the_apex_is_where_the_arc_is_nearest_the_viewer():
    u_apex = geo.U_LEFT + (geo.U_RIGHT - geo.U_LEFT) * (geo.FLAT_LONG + math.pi * geo.R / 2) / geo.S_TOTAL
    a = geo.led(u_apex, 0)
    assert a["x"] == 0 and a["depth"] == 145 and a["facing"] == 1


def test_x_never_goes_backward_across_the_arc_and_stays_inside_the_body():
    xs = [geo.led(u, 0)["x"] for u in (geo.U_LEFT + i * 0.01 for i in range(451))]
    assert xs == sorted(xs) and xs[0] == -145 and xs[-1] == 145


def test_the_left_side_is_longer_than_the_right():
    left_of_apex = [u for u in US if geo.led(u, 0)["x"] < 0]
    right_of_apex = [u for u in US if geo.led(u, 0)["x"] > 0]
    assert len(left_of_apex) > 0 and len(right_of_apex) > 0
    s = lambda u: (u - geo.U_LEFT) / (geo.U_RIGHT - geo.U_LEFT) * geo.S_TOTAL
    assert (geo.FLAT_LONG + geo.R * math.pi / 2) > (geo.FLAT_SHORT + geo.R * math.pi / 2)
    assert s(geo.U_RIGHT) - s(geo.U_LEFT) == geo.S_TOTAL or abs(s(geo.U_RIGHT) - geo.S_TOTAL) < 1e-9


def test_firmware_table_matches_the_model():
    text = (LB / "firmware" / "lightning_bugs" / "sketch_pos.h").read_text()
    m = re.search(r"SKP_X\[144\] = \{([^}]*)\}", text)
    assert [int(x) for x in re.findall(r"-?\d+", m.group(1))] == [geo.led(float(r["u"]), float(r["v"]))["x"] for r in ROWS]


def test_the_body_matches_the_owners_numbers():
    b = geo.body()
    assert (b["width"], b["breadth"], b["height"]) == (290, 580, 760)
    assert (b["flat_long"], b["flat_short"]) == (290, 130)
