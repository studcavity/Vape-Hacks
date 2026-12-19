#!/usr/bin/env python3
"""Give every LED a position on the display glass by registering the third-party sketch against the owner's flattened-pane scan.

Inputs: docs/display/pulsex-sketch-coords.csv (the sketch: only relative placing and byte numbers can be trusted, it is not to scale) and
docs/display/pulsex-scan-points.csv (the big constellation points found in the scan, tools/detect_scan_points.py).
Output: docs/display/pulsex-scan-positions.csv, one row per LED: scan pixel position, how it was obtained, and the position on the glass.
Needs `pip install numpy scipy` (not project dependencies; the output is committed, tests only check it, and re-run this if scipy is present).

How:
  * Field LEDs (the constellation points, 78 of them): the sketch's right field is the scan's top half and its left field the bottom half. In each,
    sketch LEDs are matched to scan points by repeated optimal assignment (Hungarian) under a transform that starts as a bounding-box fit, is refined
    as an affine map and then as a smooth thin-plate-spline warp (the sketch is hand drawn and not to scale, so it needs a warp, not a rescale).
    A sketch LED with no scan point left over (the right field has 26 LEDs and 25 points) takes the warp's predicted position (source "predicted").
  * Icons (digits, X, ring, bolt, droplet): placed by mapping the sketch group's bounding box onto that group's bounding box in the scan
    (GROUP_BOXES, read by eye from the scan; source "group"). Their order inside a group is the sketch's, not verified.
Scan to glass: the scan is the glass flattened with its long axis vertical. The ring centre is the apex (s = 0); s grows toward the top of the scan,
which is the short flat. PX_PER_MM is set so the top edge of the glass in the scan is at the end of the 13 mm flat (35.8 mm from the apex); the lowest
LEDs then land 51 mm the other way, 0.8 mm inside the end of the 29 mm flat, which supports the scale. z is up, 0 on the scan column through the X.
"""
import csv
from pathlib import Path

import numpy as np
from scipy.interpolate import RBFInterpolator
from scipy.optimize import linear_sum_assignment

DOCS = Path(__file__).resolve().parent.parent.parent / "docs" / "display"
SKETCH, POINTS, OUT = DOCS / "pulsex-sketch-coords.csv", DOCS / "pulsex-scan-points.csv", DOCS / "pulsex-scan-positions.csv"

# Scan pixel boxes (x0, y0, x1, y1) of each icon group, read by eye from the scan. The top digits (sketch bytes 0..15) are the left pair in the scan.
GROUP_BOXES = {
    "digit-top": (120, 800, 232, 1000), "digit-bottom": (815, 800, 922, 1000), "x-logo": (460, 818, 572, 982),
    "bolt": (0, 865, 75, 928), "blob": (958, 860, 1028, 932), "halo": (312, 708, 702, 1092),
}
RING_CENTRE_PX = (515.0, 900.0)       # scan pixel of the apex (x: the column through the X and the ring, y: the ring's middle)
GLASS_END_PX_Y = 235.0                # the scan's top edge of the glass = the far end of the 13 mm flat
FLAT_SHORT_MM, R_MM = 13.0, 14.5
PX_PER_MM = (RING_CENTRE_PX[1] - GLASS_END_PX_Y) / (FLAT_SHORT_MM + np.pi * R_MM / 2)
TOP_BOTTOM_SPLIT = (800, 1000)        # field points above / below these scan rows belong to the right / left field


def read_sketch():
    rows = list(csv.DictReader(SKETCH.open()))
    assert [int(r["sketch_id"]) for r in rows] == list(range(144))
    return rows, np.array([float(r["u"]) for r in rows]), np.array([float(r["v"]) for r in rows]), [r["region"] for r in rows]


def field_positions(rows, U, V, reg, pts):
    out = {}
    for name, sel in (("field-right", pts[:, 1] < TOP_BOTTOM_SPLIT[0]), ("field-left", pts[:, 1] > TOP_BOTTOM_SPLIT[1])):
        idx = np.array([i for i in range(144) if reg[i] == name])
        S, P = np.c_[V[idx], -U[idx]], pts[sel][:, :2]                 # sketch -> scan axes: x follows v, y follows -u
        lo, hi, plo, phi = S.min(0), S.max(0), P.min(0), P.max(0)
        A = (S - lo) / (hi - lo) * (phi - plo) + plo
        cost = lambda A: ((A[:, None, :] - P[None, :, :]) ** 2).sum(-1)
        for _ in range(30):                                            # affine, until the assignment settles
            r, c = linear_sum_assignment(cost(A))
            M, *_ = np.linalg.lstsq(np.c_[S[r], np.ones(len(r))], P[c], rcond=None)
            A = np.c_[S, np.ones(len(S))] @ M
        for smooth in (3000, 1000, 300, 100):                          # then an increasingly flexible smooth warp
            r, c = linear_sum_assignment(cost(A))
            A = RBFInterpolator(S[r], P[c], kernel="thin_plate_spline", smoothing=smooth)(S)
        r, c = linear_sum_assignment(cost(A))
        matched = dict(zip(r, c))
        for k, i in enumerate(idx):
            out[int(i)] = (tuple(P[matched[k]]), "matched") if k in matched else (tuple(A[k]), "predicted")
    return out


def group_positions(U, V, reg):
    out = {}
    for name, (x0, y0, x1, y1) in GROUP_BOXES.items():
        idx = [i for i in range(144) if reg[i] == name]
        u, v = U[idx], V[idx]
        for i in idx:                                                  # sketch box -> scan box, x follows v and y follows -u
            fx = (V[i] - v.min()) / max(v.max() - v.min(), 1e-9)
            fy = (U[i] - u.max()) / min(u.min() - u.max(), -1e-9)
            out[i] = ((x0 + fx * (x1 - x0), y0 + fy * (y1 - y0)), "group")
    return out


def to_glass(x, y):
    """Scan pixel -> (s mm along the glass from the apex, + toward the short flat; z mm up)."""
    return (RING_CENTRE_PX[1] - y) / PX_PER_MM, (RING_CENTRE_PX[0] - x) / PX_PER_MM


def main():
    rows, U, V, reg = read_sketch()
    pts = np.array([[float(r["x_px"]), float(r["y_px"])] for r in csv.DictReader(POINTS.open())])
    pos = {**group_positions(U, V, reg), **field_positions(rows, U, V, reg, pts)}
    assert sorted(pos) == list(range(144))
    with OUT.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["sketch_id", "region", "x_px", "y_px", "source", "s_mm", "z_mm"])
        for i in range(144):
            (x, y), src = pos[i]
            s, z = to_glass(x, y)
            w.writerow([i, reg[i], round(x, 1), round(y, 1), src, round(s, 2), round(z, 2)])
    print(f"wrote {OUT}; {PX_PER_MM:.2f} px per mm; sources:", {k: sum(1 for p in pos.values() if p[1] == k) for k in ("matched", "predicted", "group")})


if __name__ == "__main__":
    main()
