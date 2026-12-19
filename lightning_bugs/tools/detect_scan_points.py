#!/usr/bin/env python3
"""Find the big constellation points in the owner's flattened-pane scan and write docs/display/pulsex-scan-points.csv.

Each big point in the constellation is one LED (owner, 2026-12-19). Needs `pip install numpy scipy pillow` (not project dependencies; this is a
one-off analysis, its output is committed). Usage: detect_scan_points.py [SCAN_IMAGE] (default: docs/display/pulsex-pane-scan.webp, the 1080 x 1897 px scan the owner supplied). Method: threshold the yellow ink, close and fill the green-centred rings, open with a disk of radius 5 px so the small dots and the
thin constellation lines vanish, and take the centre of each remaining blob.
"""
import csv
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

DOCS = Path(__file__).resolve().parent.parent.parent / "docs" / "display"
OUT, SCAN = DOCS / "pulsex-scan-points.csv", DOCS / "pulsex-pane-scan.webp"
GLASS_TOP_PX = 240            # the scan's strip above this row is the flex PCB, not glass


def disk(r):
    y, x = np.ogrid[-r:r + 1, -r:r + 1]
    return x * x + y * y <= r * r


def main(path):
    im = np.asarray(Image.open(path).convert("RGB")).astype(int)
    r, g, b = im[..., 0], im[..., 1], im[..., 2]
    yellow = (r > 150) & (g > 130) & (b < 120)
    yellow[:GLASS_TOP_PX] = False
    filled = ndi.binary_fill_holes(ndi.binary_closing(yellow, structure=disk(2)))
    op = ndi.binary_opening(filled, structure=disk(5))
    lab, n = ndi.label(op)
    cs = ndi.center_of_mass(op, lab, range(1, n + 1))
    area = ndi.sum(op, lab, range(1, n + 1))
    pts = sorted(((round(cx, 1), round(cy, 1), int(a)) for (cy, cx), a in zip(cs, area)), key=lambda p: (p[1], p[0]))
    with OUT.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["x_px", "y_px", "area_px"])
        w.writerows(pts)
    print(f"wrote {len(pts)} points to {OUT}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else SCAN)
