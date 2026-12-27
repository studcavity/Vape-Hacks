"""lb_hash_decode.py on synthetic photo sets with a known answer: random LED positions (one to three spots each, like
the mask over the real LEDs), scenes drawn from the real codes (host/lb_hash.py), each photo moved a little as a handheld
shot would be."""
import json
import pathlib
import subprocess
import sys

import pytest

np = pytest.importorskip("numpy")
cv2 = pytest.importorskip("cv2")
pytest.importorskip("PIL")

LB = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LB / "tools"))
sys.path.insert(0, str(LB / "host"))
import lb_hash  # noqa: E402
import lb_hash_decode as dec  # noqa: E402

SIZE = 900


def make_layout(pane, seed):
    """{byte: [(x, y), ...]}: spots at least 45 px apart."""
    rng = np.random.RandomState(seed)
    base, count, _ = lb_hash.PANES[pane]
    taken, layout = [], {}
    for b in range(base, base + count):
        pts = []
        for _ in range(rng.randint(1, 4)):
            while True:
                p = rng.uniform(60, SIZE - 60, 2)
                if all(np.linalg.norm(p - t) > 45 for t in taken):
                    break
            taken.append(p)
            pts.append(tuple(p))
        layout[b] = pts
    return layout


def render(layout, lit, shift):
    img = np.zeros((SIZE, SIZE), np.uint8)
    for b in lit:
        for x, y in layout[b]:
            cv2.circle(img, (int(x), int(y)), 6, 255, -1)
    dx, dy, deg, sc = shift
    M = cv2.getRotationMatrix2D((SIZE / 2, SIZE / 2), deg, sc)
    M[:, 2] += (dx, dy)
    img = cv2.warpAffine(img, M, (SIZE, SIZE))
    return cv2.cvtColor(cv2.GaussianBlur(img, (0, 0), 1.5), cv2.COLOR_GRAY2BGR), M


@pytest.mark.parametrize("pane", ["left", "right"])
def test_decode_recovers_every_byte_of_a_synthetic_set(tmp_path, pane):
    layout = make_layout(pane, 7)
    rng = np.random.RandomState(1)
    scenes, mats = {}, {}
    for s in range(lb_hash.SCENES):
        for rep in range(2 if s == 3 else 1):                      # one scene shot twice
            shift = (0, 0, 0, 1) if (s, rep) == (0, 0) else (rng.uniform(-12, 12), rng.uniform(-12, 12), rng.uniform(-1.5, 1.5), rng.uniform(0.98, 1.02))
            img, M = render(layout, lb_hash.scene_bytes(pane, s), shift)
            name = f"s{s}_{rep}.png"
            cv2.imwrite(str(tmp_path / name), img)
            scenes[name] = s
            mats[name] = M
    result, _ = dec.decode(pane, scenes, (0, 0, SIZE, SIZE), tmp_path)
    s = result["summary"]
    assert not result["warnings"], result["warnings"]
    assert s["bytes_found"] == s["bytes_expected"] and not result["missing_bytes"]
    assert s["valid_fraction"] > 0.95
    for b, pts in layout.items():                                  # each byte's decoded spots are its own
        got = result["bytes"][str(b)]
        for (x, y) in pts:
            assert min(np.hypot(x - sp["x"], y - sp["y"]) for sp in got["spots"]) < 4, f"byte {b}"
        assert len(got["spots"]) == len(pts)
        cx = np.mean([p[0] for p in pts]); cy = np.mean([p[1] for p in pts])
        assert np.hypot(cx - got["centroid"][0], cy - got["centroid"][1]) < 12
        assert got["bbox"][0] <= got["centroid"][0] <= got["bbox"][2]


def test_decode_refuses_a_set_with_a_missing_scene(tmp_path):
    layout = make_layout("right", 3)
    scenes = {}
    for s in (0, 1, 2, 3, 4, 5, 6):                                # scene 7 never photographed
        img, _ = render(layout, lb_hash.scene_bytes("right", s), (0, 0, 0, 1))
        cv2.imwrite(str(tmp_path / f"s{s}.png"), img)
        scenes[f"s{s}.png"] = s
    with pytest.raises(SystemExit, match=r"scene\(s\) \[7\]"):
        dec.decode("right", scenes, (0, 0, SIZE, SIZE), tmp_path)


def test_cli_writes_json_and_overlay(tmp_path):
    layout = make_layout("right", 5)
    scenes = {}
    for s in range(lb_hash.SCENES):
        img, _ = render(layout, lb_hash.scene_bytes("right", s), (0, 0, 0, 1))
        cv2.imwrite(str(tmp_path / f"s{s}.png"), img)
        scenes[f"s{s}.png"] = s
    (tmp_path / "scenes.json").write_text(json.dumps(scenes))
    out = tmp_path / "out"
    r = subprocess.run([sys.executable, str(LB / "tools" / "lb_hash_decode.py"), "right", str(tmp_path / "scenes.json"), str(tmp_path),
                        "--roi", f"0,0,{SIZE},{SIZE}", "--out", str(out)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    res = json.loads((out / "decoded_right.json").read_text())
    assert res["summary"]["bytes_found"] == 39 and (out / "overlay_right.jpg").stat().st_size > 1000
    assert "39 of 39 bytes found" in r.stdout
