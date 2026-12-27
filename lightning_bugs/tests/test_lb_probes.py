"""The LED-mapping probe firmwares (lb_scan, lb_sweep) compiled natively against tests/fake_arduino and run under a
simulated clock. This checks what frames they produce and when, and that the switch and battery stop them; whether
the real display shows what the frames say is exactly what the probes are for."""
import csv
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

LB = pathlib.Path(__file__).resolve().parents[1]
FW = LB / "firmware"
FAKE = LB / "tests" / "fake_arduino"
CXX = shutil.which("g++")
pytestmark = pytest.mark.skipif(CXX is None, reason="no C++ compiler")


def build(tmp_path_factory, driver):
    exe = tmp_path_factory.mktemp(driver) / driver
    subprocess.run([CXX, "-std=c++17", "-Wall", "-Wno-unused-function", "-I", str(FAKE), str(FAKE / f"{driver}.cpp"),
                    "-o", str(exe)], check=True)
    return exe


@pytest.fixture(scope="module")
def scan_exe(tmp_path_factory):
    return build(tmp_path_factory, "scan_driver")


@pytest.fixture(scope="module")
def sweep_exe(tmp_path_factory):
    return build(tmp_path_factory, "sweep_driver")


def bar_groups():
    """BAR_LEVELS as a list of byte lists (the C rows are 0xFF-terminated and zero-padded, so split on the sentinel)."""
    groups, cur = [], []
    for b in table("BAR_LEVELS"):
        if b == 0xFF:
            groups.append(cur)
            cur = []
        else:
            cur.append(b)
    assert len(groups) == 10 and not cur
    return groups


def table(name, header="lightning_bugs/matrix_map.h"):
    """A uint8_t array out of a C header, as a list."""
    text = (FW / header).read_text()
    body = re.search(r"\b%s\[[^\]]*\](?:\[[^\]]*\])?\s*=\s*\{(.*?)\n?\};" % name, text, re.S).group(1)
    body = re.sub(r"//[^\n]*", "", body)
    return [int(x, 0) for x in re.findall(r"0x[0-9A-Fa-f]+|\d+", body)]


# ─── lb_scan ─────────────────────────────────────────────────────────────────
def scan_frames(exe, band):
    out = subprocess.run([str(exe), str(band)], capture_output=True, text=True, timeout=300, check=True).stdout.split("\n")
    boot = next(i for i, line in enumerate(out) if line.startswith("boot_done"))
    frames = []                                       # (t, lit, value, bytes) after the boot guard
    for line in out[boot + 1:]:
        m = re.match(r"t=(\d+) lit=(\d+) val=(\d+) bytes=(.*)", line)
        if m:
            frames.append((int(m[1]), int(m[2]), int(m[3]), [int(x) for x in m[4].split(",") if x]))
    return frames, out[-2]


def decode_label(lit):
    """Read a top-row number back out of lit bytes the way a person would."""
    flat = table("NUMBER_TABLE")
    rows = [flat[7 * d: 7 * d + 7] for d in range(10)]
    digits = {tuple(i for i, on in enumerate(row) if on): d for d, row in enumerate(rows)}
    s = set(lit)
    tens = tuple(sorted(b for b in s if 0 <= b <= 6))
    ones = tuple(sorted(b - 8 for b in s if 8 <= b <= 14))
    hundreds = 7 in s and 15 in s
    return (100 if hundreds else 0) + digits[tens] * 10 + digits[ones]


@pytest.fixture(scope="module")
def byte_lap(scan_exe):
    return scan_frames(scan_exe, 2)


def test_byte_lap_starts_with_three_whole_display_flashes(byte_lap):
    frames, _ = byte_lap
    assert [f[1] for f in frames[:6]] == [144, 0, 144, 0, 144, 0]
    assert all(f[2] == 255 for f in frames[:6] if f[1])


def test_byte_lap_labels_each_byte_then_lights_exactly_that_byte(byte_lap):
    frames, last = byte_lap
    assert last.startswith("lap_done=1")
    steps = frames[6:]                                # label, dark, test, dark per byte
    assert len(steps) == 144 * 4
    for n in range(144):
        label, dark1, test, dark2 = steps[4 * n: 4 * n + 4]
        assert decode_label(label[3]) == n
        assert dark1[1] == 0 and dark2[1] == 0
        assert test[1:] == (1, 255, [n]), f"byte {n}"
        assert dark2[0] - test[0] == 900 and test[0] - label[0] == 850


def test_byte_lap_timing_matches_the_schedule_in_the_header(byte_lap):
    frames, _ = byte_lap
    lap0 = frames[0][0]
    for n in (0, 1, 77, 143):
        test = frames[6 + 4 * n + 2]
        assert test[0] - lap0 == 1500 + n * 1900 + 850


@pytest.fixture(scope="module")
def bit_lap(scan_exe):
    return scan_frames(scan_exe, 1)


def test_bit_lap_lights_one_bit_of_one_byte_at_a_time_in_ascending_order(bit_lap):
    frames, last = bit_lap
    assert last.startswith("lap_done=1")
    steps = frames[6:]                                # label, dark, then 8 x (value, dark) per byte (trailing gaps merge)
    per_byte = 2 + 16
    assert len(steps) == 144 * per_byte
    for n in (0, 1, 15, 16, 100, 143):
        chunk = steps[per_byte * n: per_byte * (n + 1)]
        assert decode_label(chunk[0][3]) == n
        values = [(f[2], f[3]) for f in chunk[2:] if f[1]]
        assert values == [(1 << b, [n]) for b in range(8)], f"byte {n}"


# ─── lb_sweep ────────────────────────────────────────────────────────────────
def render(exe, which):
    out = subprocess.run([str(exe), "render", which], capture_output=True, text=True, check=True).stdout.split("\n")
    length = int(out[0].split("=")[1])
    steps = {}
    for line in out[1:]:
        if line:
            t, rest = line.split(":")
            steps[int(t)] = {int(a): int(b) for a, b in (kv.split("=") for kv in rest.split(",") if kv)}
    return length, steps


def at(steps, t):
    """The frame showing at time t (the renderer was sampled every 40 ms from 0)."""
    return steps[t - t % 40]


def sketch_rows():
    rows = list(csv.DictReader((LB.parent / "docs" / "display" / "pulsex-sketch-coords.csv").open()))
    return [(int(r["sketch_id"]), float(r["u"]), float(r["v"]), r["region"]) for r in rows]


REGION_ORDER = ["digit-top", "digit-bottom", "x-logo", "bolt", "halo", "blob", "field-left", "field-right"]


def test_sketch_header_is_generated_from_the_csv():
    r = subprocess.run([sys.executable, str(LB / "tools" / "gen_sketch_pos.py"), "--check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout


@pytest.fixture(scope="module")
def sketch(sweep_exe):
    return render(sweep_exe, "S")


def test_sketch_sequence_runs_25_5_seconds_and_starts_with_the_whole_display_flashing(sketch):
    length, steps = sketch
    assert length == 25500
    assert [len(at(steps, t)) for t in (40, 200, 320, 480, 640, 800, 1000)] == [144, 0, 144, 0, 144, 0, 0]


def test_sketch_region_walk_lights_each_region_in_turn(sketch):
    _, steps = sketch
    rows = sketch_rows()
    for i, region in enumerate(REGION_ORDER):
        t0 = 1500 + i * 1800
        want = {r[0] for r in rows if r[3] == region}
        assert set(at(steps, t0 + 100)) == want, region
        assert set(at(steps, t0 + 1400)) == want
        assert at(steps, t0 + 1600) == {}             # 300 ms dark after each region


@pytest.mark.parametrize("phase, axis", [(0, 1), (1, 2)])
def test_sketch_bar_sweeps_cross_the_glass_in_order(sketch, phase, axis):
    _, steps = sketch
    rows = {r[0]: r for r in sketch_rows()}
    t0 = 1500 + 8 * 1800 + phase * 3000
    centroids, seen = [], set()
    for t in range(t0, t0 + 3000, 40):
        lit = at(steps, t)
        seen |= set(lit)
        if lit:
            centroids.append(sum(rows[i][axis] * v for i, v in lit.items()) / sum(lit.values()))
    assert seen == set(range(144)), "every LED must be crossed by the bar"
    assert centroids[0] < centroids[-1]
    assert sum(b < a - 0.5 for a, b in zip(centroids, centroids[1:])) == 0, "bar must not jump backwards"


def test_sketch_ring_sweep_grows_from_the_centre_and_reaches_every_led(sketch):
    _, steps = sketch
    rows = {r[0]: r for r in sketch_rows()}
    t0 = 1500 + 8 * 1800 + 6000
    seen, radii = set(), []
    for t in range(t0, t0 + 3000, 40):
        lit = at(steps, t)
        seen |= set(lit)
        if lit:
            radii.append(sum((rows[i][1] ** 2 + rows[i][2] ** 2) ** 0.5 * v for i, v in lit.items()) / sum(lit.values()))
    assert seen == set(range(144))
    assert radii[0] < radii[-1]


@pytest.fixture(scope="module")
def jam(sweep_exe):
    return render(sweep_exe, "J")


def test_jam_sequence_runs_44_seconds_and_starts_with_the_whole_display_flashing(jam):
    length, steps = jam
    assert length == 44000
    assert len(at(steps, 40)) == 144 and at(steps, 200) == {}


def test_jam_group_walk_lights_upstreams_tables(jam):
    _, steps = jam
    bars = {b for g in bar_groups() for b in g}
    halo = table("HALO_MAP")
    want = [set(range(16)), set(range(16, 32)), set(halo[:13]), set(halo[13:]), {32, 49}, set(table("OUTER_SWEEP")),
            bars, set(table("LEFT_COL")), set(table("RIGHT_COL")), set(table("EXTRA_LEDS"))]
    for g, expected in enumerate(want):
        assert set(at(steps, 1500 + g * 1800 + 100)) == expected, f"group {g}"


def comet_heads(steps, t0, t1, step):
    """The brightest LED in the middle of each step."""
    frames = [at(steps, t + step // 2) for t in range(t0, t1, step)]
    return [max(f, key=f.get) for f in frames]


def test_jam_comets_follow_the_table_order(jam):
    _, steps = jam
    t = 1500 + 10 * 1800
    outer = table("OUTER_SWEEP")
    assert comet_heads(steps, t, t + 8000, 80) == outer + outer
    t += 8000
    ring = table("HALO_MAP")[:13]
    assert comet_heads(steps, t, t + 3900, 150) == ring + ring


def test_jam_bars_fill_cumulatively_and_columns_run_top_to_bottom(jam):
    _, steps = jam
    t = 1500 + 10 * 1800 + 8000 + 3900
    groups = bar_groups()
    for lvl in range(10):
        want = {b for g in groups[:lvl + 1] for b in g}
        assert set(at(steps, t + 600 * lvl + 100)) == want, f"level {lvl}"
    t += 6000
    assert comet_heads_single(steps, t, 20) == table("LEFT_COL")
    assert comet_heads_single(steps, t + 3000, 20) == table("RIGHT_COL")


def comet_heads_single(steps, t, n):
    return [next(iter(at(steps, t + 150 * i + 75))) for i in range(n)]


@pytest.mark.parametrize("which", ["S", "J"])
def test_a_whole_sequence_plays_in_real_length(sweep_exe, which):
    out = subprocess.run([str(sweep_exe), "play", which], capture_output=True, text=True, check=True).stdout
    assert "done=1" in out
    elapsed = int(re.search(r"elapsed=(\d+)", out)[1])
    assert abs(elapsed - (25500 if which == "S" else 44000)) < 100


@pytest.mark.parametrize("which", ["S", "J"])
def test_moving_the_switch_to_low_stops_a_sequence_within_50_ms(sweep_exe, which):
    out = subprocess.run([str(sweep_exe), "switch", which], capture_output=True, text=True, check=True).stdout
    assert "done=0" in out
    assert 5000 <= int(re.search(r"elapsed=(\d+)", out)[1]) <= 5050


def test_a_low_battery_stops_the_sequence_and_latches_the_policy(sweep_exe):
    out = subprocess.run([str(sweep_exe), "lowbatt", "J"], capture_output=True, text=True, check=True).stdout
    assert "done=0" in out and "latched=1" in out
    assert int(re.search(r"elapsed=(\d+)", out)[1]) < 44000


# ─── lb_hash ─────────────────────────────────────────────────────────────────
sys.path.insert(0, str(LB / "host"))
import lb_hash  # noqa: E402


@pytest.fixture(scope="module")
def hash_exe(tmp_path_factory):
    return build(tmp_path_factory, "hash_driver")


def hash_scenes(exe, band):
    """The run's scenes, in order: (label number, {byte: value} for the bytes above the digit row). Dark gaps dropped."""
    out = subprocess.run([str(exe), str(band)], capture_output=True, text=True, timeout=300, check=True).stdout.split("\n")
    boot = next(i for i, line in enumerate(out) if line.startswith("boot_done"))
    scenes = []
    for line in out[boot + 1:]:
        m = re.match(r"t=(\d+) bytes=(.*)", line)
        if m and m[2]:
            lit = {int(a): int(b) for a, b in (kv.split(":") for kv in m[2].split(","))}
            scenes.append((decode_label([b for b in lit if b < 16]), {b: v for b, v in lit.items() if b >= 16}))
    return scenes, out[-2]


@pytest.mark.parametrize("band, pane", [(2, "left"), (1, "right")])
def test_hash_scenes_follow_the_codes_and_are_labelled(hash_exe, band, pane):
    scenes, tail = hash_scenes(hash_exe, band)
    assert "run_done=1" in tail
    assert [n for n, _ in scenes] == [lb_hash.scene_number(pane, s) for s in range(lb_hash.SCENES)]
    base, count, _ = lb_hash.PANES[pane]
    for s, (_, lit) in enumerate(scenes):
        assert set(lit) == lb_hash.scene_bytes(pane, s), f"scene {s}"
        assert set(lit.values()) == {0x80}
        assert all(base <= b < base + count for b in lit)
    assert set(scenes[0][1]) == set(range(base, base + count))


@pytest.mark.parametrize("pane", ["left", "right"])
def test_hash_codes_name_every_byte_and_a_misread_bit_is_caught(pane):
    codes = lb_hash.pane_codes(pane)
    base, count, _ = lb_hash.PANES[pane]
    assert len(codes) == count and len(set(codes.values())) == count
    for c in codes.values():
        assert 0 < c < 1 << lb_hash.BITS and bin(c).count("1") % 2 == 0
        for bit in range(lb_hash.BITS):
            assert (c ^ (1 << bit)) not in codes.values(), "one flipped bit must not land on another byte"
    # read back from the scenes alone, the way a photo decoder would
    pattern = {b: sum(1 << (s - 1) for s in range(1, lb_hash.SCENES) if b in lb_hash.scene_bytes(pane, s)) for b in codes}
    assert pattern == codes
    assert lb_hash.lookup(pane) == {c: b for b, c in codes.items()}


def test_hash_panes_are_the_left_and_right_fields_and_do_not_overlap_the_digits():
    assert lb_hash.PANES["left"][:2] == (50, 55) and lb_hash.PANES["right"][:2] == (105, 39)
    assert lb_hash.PANES["left"][0] + lb_hash.PANES["left"][1] == lb_hash.PANES["right"][0]
    assert lb_hash.PANES["right"][0] + lb_hash.PANES["right"][1] == 144
    # about half of each pane is lit per scene: the codes are mostly weight 4
    for pane in lb_hash.PANES:
        frac = sum(bin(c).count("1") for c in lb_hash.pane_codes(pane).values()) / (lb_hash.BITS * len(lb_hash.pane_codes(pane)))
        assert 0.4 < frac < 0.6
