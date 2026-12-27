#!/usr/bin/env python3
"""lb_hash_decode.py: decode a set of `lb_hash` photos into byte -> LED spots (shape) and centroid.

`firmware/lb_hash` lights binary-coded subsets of one pane per scene (host/lb_hash.py has the codes). Photograph the
display in each scene, tell this tool which photo shows which scene, and it reports, for every frame byte of the pane,
where its LED shows up in the all-lit reference photo:

  * shape    every spot that decoded to that byte (the mask over the LEDs can turn one LED into several spots), with the
             spots' bounding box and convex hull;
  * centroid the area-weighted centre of those spots.

Method (docs/lightning-bugs/mapping-leds-from-photos.md): detect bright spots in each photo; register every photo to the
reference with ORB body features followed by ECC on blurred spot maps (handheld shots move); for each spot of the
reference, measure its brightness in each scene photo relative to the reference, giving a 7-bit lit/unlit pattern; look the
pattern up in the pane's code table. Decoding is by CODE, never by counting spots.

    python3 tools/lb_hash_decode.py left scenes_left.json /tmp/photos --roi 950,1550,1900,3200 --out /tmp/decode_left

`scenes_left.json` maps a photo file name (in the photo directory) to its scene number 0..7, several photos per scene allowed:
    {"IMG_1.jpg": 0, "IMG_2.jpg": 1, ...}
Coordinates in the output are pixels of the reference photo after its EXIF rotation, in the full frame (not the ROI).
Needs numpy, opencv-python-headless and pillow (requirements-dev.txt).
"""
import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "host"))
import lb_hash  # noqa: E402

try:
    import cv2
    import numpy as np
    from PIL import Image, ImageOps
except ImportError as e:                                    # pragma: no cover
    sys.exit(f"lb_hash_decode needs numpy, opencv-python-headless and pillow ({e}); see requirements-dev.txt")

LUM_THRESHOLD = 170          # a pixel is part of a spot above this brightness (0..255)
MIN_SPOT_AREA = 6            # pixels
MIN_REF_BRIGHT = 120         # a reference spot dimmer than this is too weak to read a ratio from
PRESENT_RATIO = 0.5          # brightness in a scene photo / in the reference above which the spot counts as lit
WINDOW = 19                  # px: spots are looked up in a window this wide, to absorb registration error
MIN_ECC = 0.3                # a photo that registers worse than this is dropped
MIN_AGREEMENT = 0.85         # photos of the same scene should agree on this share of spots


def load_rgb(path):
    return np.array(ImageOps.exif_transpose(Image.open(path)).convert("RGB"))


def spot_mask(rgb, roi):
    """Boolean mask of bright, non-orange, non-blue pixels inside the ROI (orange = body, blue = the scene digits)."""
    x0, y0, x1, y1 = roi
    hsv = cv2.cvtColor(rgb[y0:y1, x0:x1], cv2.COLOR_RGB2HSV)
    h, s = hsv[..., 0].astype(int) * 2, hsv[..., 1].astype(int)
    lum = rgb[y0:y1, x0:x1].max(2).astype(int)
    body = (h >= 5) & (h <= 30) & (s > 120) & (hsv[..., 2] > 90)
    digits = (h >= 190) & (h <= 250) & (s > 120)
    m = ((lum > LUM_THRESHOLD) & ~body & ~digits).astype(np.uint8)
    return cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))


def detect_spots(rgb, roi):
    """[(x, y, area)] in full-frame pixels, plus the blurred spot map used for registration."""
    x0, y0, x1, y1 = roi
    m = spot_mask(rgb, roi)
    n, _, stats, cen = cv2.connectedComponentsWithStats(m, connectivity=8)
    spots = [(float(cen[k][0] + x0), float(cen[k][1] + y0), int(stats[k][4])) for k in range(1, n) if stats[k][4] >= MIN_SPOT_AREA]
    full = np.zeros(rgb.shape[:2], np.float32)
    full[y0:y1, x0:x1] = m
    return spots, cv2.GaussianBlur(full, (0, 0), 6)


def lum_image(rgb):
    """Brightness with the orange body and blue digits zeroed."""
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    h, s = hsv[..., 0].astype(int) * 2, hsv[..., 1]
    out = rgb.max(2).astype(np.float32)
    out[((h >= 5) & (h <= 30) & (s > 120)) | ((h >= 190) & (h <= 250) & (s > 120))] = 0
    return out


def orb_homography(ref, img, roi):
    """Homography ref -> img from ORB matches on the unit's body (the spots barely matter), or (None, 0)."""
    x0, y0, x1, y1 = roi
    mask = np.zeros(ref.shape[:2], np.uint8)
    mask[max(0, y0 - 300):y1 + 300, max(0, x0 - 300):x1 + 300] = 255
    orb = cv2.ORB_create(4000)
    gray = lambda im: cv2.cvtColor(im, cv2.COLOR_RGB2GRAY)      # noqa: E731
    k1, d1 = orb.detectAndCompute(gray(ref), mask)
    k2, d2 = orb.detectAndCompute(gray(img), mask)
    if d1 is None or d2 is None:
        return None, 0
    m = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True).match(d1, d2)
    if len(m) < 12:
        return None, 0
    a = np.float32([k1[x.queryIdx].pt for x in m])
    b = np.float32([k2[x.trainIdx].pt for x in m])
    H, inl = cv2.findHomography(a, b, cv2.RANSAC, 6.0)
    return (H, int(inl.sum())) if H is not None and inl is not None else (None, 0)


def ecc_register(ref_map, img_map, init):
    """Refine a homography ref -> img by maximising the correlation of the blurred spot maps, coarse to fine."""
    w = init.astype(np.float32).copy()
    crit = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 300, 1e-6)
    cc = 0.0
    for sc in (8, 4, 2, 1):
        a = cv2.resize(ref_map, None, fx=1 / sc, fy=1 / sc)
        b = cv2.resize(img_map, None, fx=1 / sc, fy=1 / sc)
        S = np.diag([1 / sc, 1 / sc, 1]).astype(np.float32)
        cc, ww = cv2.findTransformECC(a, b, (S @ w @ np.linalg.inv(S)).astype(np.float32), cv2.MOTION_HOMOGRAPHY, crit, None, 5)
        w = np.linalg.inv(S) @ ww @ S
    return w, float(cc)


def decode(pane, scenes, roi, photo_dir=".", ref=None, log=print):
    """scenes: {photo file name: scene 0..7}. Returns the result dict (see the module docstring)."""
    codes = lb_hash.pane_codes(pane)
    lut = lb_hash.lookup(pane)
    names = sorted(scenes)
    missing_scenes = sorted(set(range(lb_hash.SCENES)) - set(scenes.values()))
    if missing_scenes:
        raise SystemExit(f"no photo for scene(s) {missing_scenes}: every scene 0..{lb_hash.SCENES - 1} is needed")
    rgbs = {n: load_rgb(pathlib.Path(photo_dir) / n) for n in names}
    det = {n: detect_spots(rgbs[n], roi) for n in names}
    if ref is None:       # the scene-0 photo with the most spots is the all-lit view
        ref = max((n for n in names if scenes[n] == 0), key=lambda n: len(det[n][0]))
    elif scenes.get(ref) != 0:
        raise SystemExit(f"--ref {ref} is not a scene-0 photo")
    warnings, photos, warped = [], {}, {}
    for n in names:
        if n == ref:
            H, cc, inl = np.eye(3), 1.0, 0
        else:
            h0, inl = orb_homography(rgbs[ref], rgbs[n], roi)
            H, cc = np.eye(3), -1.0
            for init in ([h0] if h0 is not None and inl >= 15 else []) + [np.eye(3)]:     # a bad ORB guess falls back to "no move"
                try:
                    H, cc = ecc_register(det[ref][1], det[n][1], init)
                    break
                except cv2.error:
                    continue
            if cc < MIN_ECC:
                warnings.append(f"{n} (scene {scenes[n]}) registered badly (ECC {cc:.2f}) and was dropped")
                continue
        photos[n] = {"scene": scenes[n], "ecc": round(cc, 3), "orb_inliers": inl}
        h, w = rgbs[ref].shape[:2]
        warped[n] = cv2.dilate(cv2.warpPerspective(lum_image(rgbs[n]), H, (w, h), flags=cv2.WARP_INVERSE_MAP | cv2.INTER_LINEAR),
                               cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (WINDOW, WINDOW)))
    for s in range(lb_hash.SCENES):
        if not any(p["scene"] == s for p in photos.values()):
            raise SystemExit(f"scene {s} has no usable photo left ({warnings})")

    spots = det[ref][0]
    xy = np.array([(x, y) for x, y, _ in spots])
    sample = lambda n: np.array([warped[n][int(round(y)), int(round(x))] for x, y in xy])      # noqa: E731
    by_scene = {s: [n for n in photos if photos[n]["scene"] == s] for s in range(lb_hash.SCENES)}
    ref_val = np.mean([sample(n) for n in by_scene[0]], axis=0)
    bright = ref_val >= MIN_REF_BRIGHT
    q = np.array([np.mean([np.clip(sample(n) / np.maximum(ref_val, 1), 0, 1.5) for n in by_scene[s]], axis=0)
                  for s in range(1, lb_hash.SCENES)])
    pat = ((q > PRESENT_RATIO) * (1 << np.arange(lb_hash.BITS))[:, None]).sum(0)

    # do photos of one scene agree? (a wrong scene label, or a blurred shot, shows up here)
    agreement = {}
    for s in range(lb_hash.SCENES):
        ns = by_scene[s]
        for i in range(len(ns)):
            for j in range(i + 1, len(ns)):
                pi, pj = sample(ns[i]) / np.maximum(ref_val, 1) > PRESENT_RATIO, sample(ns[j]) / np.maximum(ref_val, 1) > PRESENT_RATIO
                a = float(np.mean(pi[bright] == pj[bright]))
                agreement[f"{ns[i]} vs {ns[j]}"] = round(a, 3)
                if a < MIN_AGREEMENT:
                    warnings.append(f"scene {s}: {ns[i]} and {ns[j]} agree on only {a:.0%} of spots; one may be mislabelled or blurred")

    found, unresolved = {}, []
    for k in range(len(spots)):
        if not bright[k]:
            continue
        if int(pat[k]) in lut:
            found.setdefault(lut[int(pat[k])], []).append(k)
        else:
            near = sorted(b for c, b in lut.items() if bin(c ^ int(pat[k])).count("1") == 1)
            unresolved.append({"x": round(spots[k][0], 1), "y": round(spots[k][1], 1), "area": spots[k][2],
                               "pattern": format(int(pat[k]), f"0{lb_hash.BITS}b")[::-1], "one_bit_from": near})
    result_bytes = {}
    for b, ks in sorted(found.items()):
        pts = np.array([spots[k][:2] for k in ks], np.float32)
        areas = np.array([spots[k][2] for k in ks], float)
        hull = cv2.convexHull(pts).reshape(-1, 2) if len(pts) >= 3 else pts
        result_bytes[str(b)] = {
            "centroid": [round(float(np.average(pts[:, 0], weights=areas)), 1), round(float(np.average(pts[:, 1], weights=areas)), 1)],
            "spots": [{"x": round(spots[k][0], 1), "y": round(spots[k][1], 1), "area": spots[k][2]} for k in ks],
            "bbox": [round(float(pts[:, 0].min()), 1), round(float(pts[:, 1].min()), 1), round(float(pts[:, 0].max()), 1), round(float(pts[:, 1].max()), 1)],
            "hull": [[round(float(x), 1), round(float(y), 1)] for x, y in hull],
        }
    cen = {b: np.array(v["centroid"]) for b, v in ((int(k), v) for k, v in result_bytes.items())}
    pairs = [np.linalg.norm(cen[b] - cen[b + 1]) for b in cen if b + 1 in cen]
    allc = np.array(list(cen.values())) if cen else np.zeros((0, 2))
    rnd = float(np.mean(np.linalg.norm(allc[:, None] - allc[None], axis=2))) if len(allc) > 1 else 0.0
    n_valid = sum(len(v) for v in found.values())
    summary = {
        "reference_spots": len(spots), "bright_spots": int(bright.sum()), "valid_spots": n_valid,
        "valid_fraction": round(n_valid / max(1, int(bright.sum())), 3), "chance_fraction": round(len(codes) / (2 ** lb_hash.BITS - 1), 3),
        "bytes_found": len(found), "bytes_expected": len(codes),
        "ambiguous_presence": round(float(((q > 0.3) & (q < 0.7))[:, bright].mean()), 3) if bright.any() else None,
        "neighbour_distance_ratio": round(float(np.mean(pairs)) / rnd, 3) if pairs and rnd else None,
        "neighbour_pairs": len(pairs), "same_scene_agreement": agreement,
    }
    return {"pane": pane, "reference": ref, "roi": list(roi), "frame": "pixels of the reference photo after EXIF rotation, full frame",
            "photos": photos, "summary": summary, "bytes": result_bytes, "unresolved_spots": unresolved,
            "missing_bytes": sorted(set(codes) - set(found)), "warnings": warnings}, rgbs[ref]


def draw_overlay(result, ref_rgb, path):
    """The reference photo, darkened and cropped to the ROI, with each decoded byte's spots circled and numbered."""
    x0, y0, x1, y1 = result["roi"]
    img = (cv2.cvtColor(ref_rgb[y0:y1, x0:x1], cv2.COLOR_RGB2BGR) * 0.55).astype(np.uint8)
    rng = np.random.RandomState(3)
    for b, v in result["bytes"].items():
        col = tuple(int(c) for c in rng.randint(90, 255, 3))
        for s in v["spots"]:
            cv2.circle(img, (int(s["x"] - x0), int(s["y"] - y0)), 9, col, 2)
        cv2.putText(img, b, (int(v["centroid"][0] - x0) + 10, int(v["centroid"][1] - y0) - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2, cv2.LINE_AA)
    for u in result["unresolved_spots"]:
        cv2.circle(img, (int(u["x"] - x0), int(u["y"] - y0)), 4, (120, 120, 120), 1)
    cv2.imwrite(str(path), img, [cv2.IMWRITE_JPEG_QUALITY, 80])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pane", choices=sorted(lb_hash.PANES))
    ap.add_argument("scenes", help="JSON file: photo file name -> scene number")
    ap.add_argument("photo_dir")
    ap.add_argument("--roi", required=True, help="x0,y0,x1,y1 of the glass in the (EXIF-rotated) photo, wide enough for every photo")
    ap.add_argument("--ref", help="the scene-0 photo to use as the reference (default: the one with the most spots)")
    ap.add_argument("--out", default=".", help="directory for decoded_<pane>.json and overlay_<pane>.jpg")
    a = ap.parse_args(argv)
    roi = tuple(int(v) for v in a.roi.split(","))
    scenes = json.loads(pathlib.Path(a.scenes).read_text())
    result, ref_rgb = decode(a.pane, scenes, roi, a.photo_dir, a.ref)
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"decoded_{a.pane}.json").write_text(json.dumps(result, indent=1))
    draw_overlay(result, ref_rgb, out / f"overlay_{a.pane}.jpg")
    s = result["summary"]
    print(f"{a.pane}: reference {result['reference']}; {s['reference_spots']} spots ({s['bright_spots']} bright), "
          f"{s['valid_spots']} decode to a valid code ({s['valid_fraction']:.0%}, chance {s['chance_fraction']:.0%}); "
          f"{s['bytes_found']} of {s['bytes_expected']} bytes found; neighbour-byte distance / random-pair distance = {s['neighbour_distance_ratio']}")
    print("never seen:", result["missing_bytes"])
    for w in result["warnings"]:
        print("warning:", w)
    return 0


if __name__ == "__main__":
    sys.exit(main())
