"""Compiles the real lightning_bugs.ino natively against tests/fake_arduino/Arduino.h and runs its loop() under a
simulated clock. This tests the sketch's own control flow; whether the chip behaves as the fake assumes is not covered.
Needs g++; skipped without one."""
import pathlib
import shutil
import subprocess
import sys

import pytest

LB = pathlib.Path(__file__).resolve().parents[1]
CXX = shutil.which("g++")
pytestmark = pytest.mark.skipif(CXX is None, reason="no C++ compiler")


@pytest.fixture(scope="module")
def show_run(tmp_path_factory):
    d = tmp_path_factory.mktemp("sketch")
    exe = d / "show"
    subprocess.run([CXX, "-std=c++17", "-Wall", "-Wno-unused-function", "-I", str(LB / "tests" / "fake_arduino"),
                    "-I", str(LB / "firmware" / "lightning_bugs"), str(LB / "tests" / "fake_arduino" / "show_driver.cpp"),
                    "-o", str(exe)], check=True)
    out = subprocess.run([str(exe)], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stdout + out.stderr
    return dict(line.split("=") for part in out.stdout.split("\n") for line in part.split() if "=" in line)


def test_resync_that_cuts_a_show_short_leaves_the_leds_unpowered_until_the_next_show(show_run):
    assert show_run["show_cut_short"] == "1"
    assert int(show_run["wait_samples"]) > 3_000_000, "should have waited most of an hour"
    assert show_run["powered_while_waiting"] == "0"


@pytest.fixture(scope="module")
def effects_exe(tmp_path_factory):
    exe = tmp_path_factory.mktemp("effects") / "effects"
    subprocess.run([CXX, "-std=c++17", "-Wall", "-Wno-unused-function", "-I", str(LB / "tests" / "fake_arduino"),
                    "-I", str(LB / "firmware" / "lightning_bugs"), str(LB / "tests" / "fake_arduino" / "effects_driver.cpp"),
                    "-o", str(exe)], check=True)
    return exe


def render(exe, effect, nslots, layout=0):
    out = subprocess.run([str(exe), str(effect), str(nslots), str(layout)], capture_output=True, text=True, check=True).stdout.split("\n")
    head = dict(kv.split("=") for kv in out[0].split())
    rows = [tuple(map(int, line.split())) for line in out[1:] if line and not line.startswith(("bytes=", "frame "))]      # (k, slot, lit LEDs, brightest)
    return int(head["step_ms"]), int(head["frames"]), rows


def test_unconfigured_unit_plays_the_comet_for_6_3_s(effects_exe):
    step_ms, frames, _ = render(effects_exe, 0, 0)
    assert step_ms * frames == 6300


def test_unknown_effect_id_falls_back_to_the_comet(effects_exe):
    assert render(effects_exe, 99, 4)[:2] == render(effects_exe, 0, 4)[:2]


def test_chaser_lights_one_slot_at_a_time_in_slot_order(effects_exe):
    n = 4
    step_ms, frames, rows = render(effects_exe, 1, n)
    assert step_ms * frames == n * 50                       # 50 ms per unit
    lit_by_step = {}
    for k, slot, lit, _ in rows:
        if lit:
            lit_by_step.setdefault(k, []).append(slot)
    assert all(len(v) == 1 for v in lit_by_step.values()), "two units lit at once"
    order = [lit_by_step[k][0] for k in sorted(lit_by_step)]
    assert order == [0, 0, 1, 1, 2, 2, 3, 3]                # every slot gets its dwell, in order
    assert {r[3] for r in rows if r[1] == 2 and r[2]} == {0xFF, 0x30}   # flash then fade


def test_chaser_with_no_slot_count_is_a_row_of_one(effects_exe):
    assert render(effects_exe, 1, 0)[1] == 2


def touched_bytes(exe, effect, nslots):
    out = subprocess.run([str(exe), str(effect), str(nslots)], capture_output=True, text=True, check=True).stdout
    line = next(l for l in out.split("\n") if l.startswith("bytes="))
    return {int(x) for x in line[6:].split(",") if x}


@pytest.mark.parametrize("effect, nslots", [(0, 0), (1, 4)])
def test_the_show_draws_only_the_halo_ring_and_the_x_logo(effects_exe, effect, nslots):
    """The verified tables (pulsex_map.h): the 14 halo sectors and the 12 X strokes, nothing else, and all of them."""
    assert touched_bytes(effects_exe, effect, nslots) == set(range(30, 40)) | {56, 57, 58, 59} | set(range(16, 28))


# ─── wipe ────────────────────────────────────────────────────────────────────
def dump_frames(exe, effect, nslots, layout=0):
    """{(slot, k): [144 brightness values]} from the sketch's own render()."""
    out = subprocess.run([str(exe), str(effect), str(nslots), str(layout), "dump"], capture_output=True, text=True, check=True).stdout
    frames = {}
    for line in out.split("\n"):
        if line.startswith("frame "):
            _, k, s, hexs = line.split()
            frames[(int(s), int(k))] = [int(hexs[i:i + 2], 16) for i in range(0, 288, 2)]
    return frames


def sketch_u():
    """Each LED's position across the curved front, tenths of a mm: what the wipe sweeps (tools/body_geometry.py)."""
    import csv
    sys.path.insert(0, str(LB / "tools"))
    import body_geometry as geo
    rows = csv.DictReader((LB.parent / "docs" / "display" / "pulsex-sketch-coords.csv").open())
    return [geo.led(float(r["u"]), float(r["v"]))["x"] for r in rows]


WIPE, PITCH = 2, 520


def test_wipe_runs_as_long_as_the_bar_needs_to_clear_the_last_unit(effects_exe):
    u = sketch_u()
    for n in (1, 4):
        step_ms, frames, _ = render(effects_exe, WIPE, n)
        assert step_ms == 20
        assert frames == ((n - 1) * PITCH + max(u) - min(u) + 6 + 70) // 10 + 1


def test_wipe_with_no_slot_count_is_a_row_of_one(effects_exe):
    assert render(effects_exe, WIPE, 0)[:2] == render(effects_exe, WIPE, 1)[:2]


def test_wipe_sweeps_left_to_right_over_the_whole_row(effects_exe):
    u, n = sketch_u(), 4
    frames = dump_frames(effects_exe, WIPE, n)
    total = render(effects_exe, WIPE, n)[1]
    first_lit = {}
    head_x = []
    for k in range(total):
        centre_num = centre_den = 0
        for s in range(n):
            f = frames[(s, k)]
            for i, v in enumerate(f):
                if v:
                    first_lit.setdefault((s, i), k)
                if v == 255:
                    centre_num += u[i] + s * PITCH
                    centre_den += 1
        if centre_den:
            head_x.append(centre_num / centre_den)
    assert len(first_lit) == n * 144, "every LED of every unit is reached by the bar"
    assert head_x == sorted(head_x), "the bright head only moves right"
    firsts = [min(first_lit[(s, i)] for i in range(144)) for s in range(n)]
    assert firsts == sorted(firsts) and len(set(firsts)) == n, "units light up in slot order"
    # within one unit, an LED further right is first lit no earlier than one further left
    order = sorted(range(144), key=lambda i: u[i])
    assert [first_lit[(1, i)] for i in order] == sorted(first_lit[(1, i)] for i in order)


def test_wipe_ends_dark_and_has_a_fading_tail(effects_exe):
    n = 2
    frames = dump_frames(effects_exe, WIPE, n)
    total = render(effects_exe, WIPE, n)[1]
    assert not any(frames[(s, total - 1)][i] == 255 for s in range(n) for i in range(144)), "the head has left"
    assert any(255 in frames[(0, k)] and any(0 < v < 255 for v in frames[(0, k)]) for k in range(total)), "bright head plus a graded tail"


# ─── layouts (LED numbering chosen at sync time) ─────────────────────────────
PNB_RING = list(range(33, 45))            # the pnb layout (pink&blue): 12-LED ring, bytes 33..44
PNB_CENTRE = [45, 46, 47, 48]            # and a 4-stroke X


def touched(exe, effect, nslots, layout):
    out = subprocess.run([str(exe), str(effect), str(nslots), str(layout)], capture_output=True, text=True, check=True).stdout
    line = next(l for l in out.split("\n") if l.startswith("bytes="))
    return sorted(int(x) for x in line[6:].split(",")) if line[6:] else []


def test_pnb_layout_comet_is_a_12_led_ring_for_5_4_s(effects_exe):
    step_ms, frames, _ = render(effects_exe, 0, 0, 1)
    assert (step_ms, frames, step_ms * frames) == (50, 108, 5400)


def test_pnb_layout_draws_only_its_ring_and_x_bytes(effects_exe):
    for effect in (0, 1):
        assert touched(effects_exe, effect, 3, 1) == sorted(PNB_RING + PNB_CENTRE)


def test_sketch_layout_is_unchanged_by_the_layout_argument(effects_exe):
    assert render(effects_exe, 0, 0, 0) == render(effects_exe, 0, 0)
    assert touched(effects_exe, 0, 0, 0) == sorted(set(range(16, 28)) | set(range(30, 40)) | set(range(56, 60)))


def test_an_unknown_layout_id_means_the_sketch_layout(effects_exe):
    assert dump_frames(effects_exe, 0, 1, 77) == dump_frames(effects_exe, 0, 1, 0)


def test_a_layout_without_positions_plays_the_comet_instead_of_the_wipe(effects_exe):
    assert dump_frames(effects_exe, WIPE, 3, 1) == dump_frames(effects_exe, 0, 3, 1)
    assert render(effects_exe, WIPE, 3, 1)[:2] == (50, 108)
    assert render(effects_exe, WIPE, 3, 0)[0] == 20, "the sketch layout still wipes"
