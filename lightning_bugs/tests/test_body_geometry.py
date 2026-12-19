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


def test_the_apex_is_nearest_the_viewer_and_the_edges_are_edge_on():
    apex = geo.led(geo.U0, 0)
    assert apex["x"] == 0 and apex["depth"] == round(geo.R * 10) and apex["facing"] == 1
    edge = geo.led(geo.U0 + 99, 0)                       # far past the end: clamped to the side of the half circle
    assert edge["x"] == round(geo.R * 10) and edge["depth"] == 0 and edge["facing"] == 0


def test_the_whole_sketch_fits_on_the_semicircle_without_clamping():
    for r in ROWS:
        th = geo.MM_PER_U * (float(r["u"]) - geo.U0) / geo.R
        assert abs(th) <= math.pi / 2 + 0.05, f"LED {r['sketch_id']} would be past the side of the body"


def test_x_grows_with_u_and_compresses_toward_the_sides():
    xs = [geo.led(u / 10, 0)["x"] for u in range(-20, 24)]
    assert xs == sorted(xs)
    assert xs[22] - xs[21] > xs[-1] - xs[-2], "the same step of sketch moves less across the body near the side"


def test_firmware_table_matches_the_model():
    text = (LB / "firmware" / "lightning_bugs" / "sketch_pos.h").read_text()
    m = re.search(r"SKP_X\[144\] = \{([^}]*)\}", text)
    assert [int(x) for x in re.findall(r"-?\d+", m.group(1))] == [geo.led(float(r["u"]), float(r["v"]))["x"] for r in ROWS]


def test_the_body_matches_the_owners_numbers():
    b = geo.body()
    assert (b["width"], b["breadth"], b["height"]) == (290, 580, 760)
    assert (b["flat_long"], b["flat_short"]) == (290, 130)
