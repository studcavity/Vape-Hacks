"""LED positions on the glass (tools/body_geometry.py, from the registered scan) and the CSVs behind them. Used only to draw the simulator."""
import csv
import math
import sys
from pathlib import Path

import pytest

LB = Path(__file__).resolve().parent.parent
DOCS = LB.parent / "docs" / "display"
sys.path.insert(0, str(LB / "tools"))
import body_geometry as geo  # noqa: E402

SKETCH = list(csv.DictReader((DOCS / "pulsex-sketch-coords.csv").open()))
POS = list(csv.DictReader((DOCS / "pulsex-scan-positions.csv").open()))
LEDS = geo.leds()


def test_one_row_per_led_in_sketch_order_with_the_sketchs_regions():
    assert [int(r["sketch_id"]) for r in POS] == list(range(144))
    assert [r["region"] for r in POS] == [r["region"] for r in SKETCH]


def test_every_field_led_is_a_scan_point_except_the_few_with_none_left():
    src = {i: r["source"] for i, r in enumerate(POS)}
    fields = [i for i, r in enumerate(SKETCH) if r["region"].startswith("field")]
    assert len(fields) == 78
    assert sum(1 for i in fields if src[i] == "matched") >= 75
    assert all(src[i] == "group" for i in range(144) if i not in fields), "icons are placed by group box, not matched"
    px = [(r["x_px"], r["y_px"]) for r in POS if r["source"] == "matched"]
    assert len(px) == len(set(px)), "no scan point is used twice"


def test_the_ring_and_digits_are_dead_centre_on_the_front():
    for region in ("halo", "digit-top", "digit-bottom", "x-logo"):
        ss = [p["s"] for p in LEDS if p["region"] == region]
        assert abs((min(ss) + max(ss)) / 2) < 3, f"{region} is within 3 mm of the apex"


def test_the_leds_reach_both_flats_and_stay_on_the_glass():
    ss = [p["s"] for p in LEDS]
    arc_half = math.pi * geo.R / 2
    assert min(ss) < -arc_half - 15, "well onto the 29 mm flat"
    assert max(ss) > arc_half + 2, "onto the 13 mm flat"
    assert min(ss) > -(arc_half + geo.FLAT_LONG) and max(ss) < arc_half + geo.FLAT_SHORT, "none past the end of a flat"
    assert all(abs(p["z"]) / 10 <= geo.HEIGHT / 2 for p in LEDS), "and inside the body's height"


def test_the_icons_keep_their_places_in_the_column():
    z = {r: [p["z"] for p in LEDS if p["region"] == r] for r in ("bolt", "digit-top", "x-logo", "digit-bottom", "blob")}
    top = [sum(z[r]) / len(z[r]) for r in ("bolt", "digit-top", "x-logo", "digit-bottom", "blob")]
    assert top == sorted(top, reverse=True), "bolt above the top digits above the X above the bottom digits above the droplet"


def test_place_puts_the_apex_nearest_the_viewer_and_the_flats_edge_on():
    a = geo.place(0, 0)
    assert (a["x"], a["depth"], a["ny"]) == (0, 145, 1.0)
    left, right = geo.place(-geo._ARC / 2 - 29, 0), geo.place(geo._ARC / 2 + 13, 0)
    assert (left["x"], left["depth"], left["ny"]) == (-145, -290, 0.0)
    assert (right["x"], right["depth"], right["ny"]) == (145, -130, 0.0)
    xs = [geo.place(s / 2, 0)["x"] for s in range(-150, 100)]
    assert xs == sorted(xs)


def test_the_wipe_bar_guide_moves_monotonically_across_the_glass():
    t = geo.surface()
    assert t["x"] == sorted(t["x"]), "x never goes backward as sketch u grows"
    assert t["x"][0] == -145 and t["x"][-1] == 145, "from the long flat's edge to the short flat's"
    assert len(t["x"]) == 101


def test_the_body_matches_the_owners_numbers():
    b = geo.body()
    assert (b["width"], b["breadth"], b["height"]) == (290, 580, 760)
    assert (b["flat_long"], b["flat_short"]) == (290, 130)
    assert 14 < b["mm_per_u"] < 19


def test_registration_is_reproducible():
    """Re-running tools/register_scan.py on the committed points gives the committed positions (needs scipy; skipped without)."""
    pytest.importorskip("scipy")
    import register_scan
    out = register_scan.OUT
    before = out.read_text()
    try:
        register_scan.main()
        assert out.read_text() == before
    finally:
        out.write_text(before)
