"""Compiles the real lightning_bugs.ino natively against tests/fake_arduino/Arduino.h and runs its loop() under a
simulated clock. This tests the sketch's own control flow; whether the chip behaves as the fake assumes is not covered.
Needs g++; skipped without one."""
import pathlib
import shutil
import subprocess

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


def render(exe, effect, nslots):
    out = subprocess.run([str(exe), str(effect), str(nslots)], capture_output=True, text=True, check=True).stdout.split("\n")
    head = dict(kv.split("=") for kv in out[0].split())
    rows = [tuple(map(int, line.split())) for line in out[1:] if line and not line.startswith("bytes=")]      # (k, slot, lit LEDs, brightest)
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
