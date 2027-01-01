"""No build may run the cell flat: every sketch under firmware/ must reach STOP when the battery is low.

New sketches are picked up automatically. Runs natively against tests/fake_arduino; needs g++."""
import pathlib
import shutil
import subprocess

import pytest

LB = pathlib.Path(__file__).resolve().parents[1]
CXX = shutil.which("g++")
SKETCHES = sorted((LB / "firmware").glob("*/*.ino"))


@pytest.mark.skipif(CXX is None, reason="no C++ compiler")
@pytest.mark.parametrize("sketch", SKETCHES, ids=lambda p: p.stem)
def test_low_battery_always_ends_in_stop_and_hold_holds(sketch, tmp_path):
    exe = tmp_path / "battery"
    subprocess.run([CXX, "-std=c++17", "-Wall", "-Wno-unused-function", "-I", str(LB / "tests" / "fake_arduino"),
                    f'-DSKETCH="{sketch}"', str(LB / "tests" / "fake_arduino" / "battery_driver.cpp"), "-o", str(exe)],
                   check=True)
    def run(mode):
        out = subprocess.run([str(exe), mode], capture_output=True, text=True, timeout=120)
        assert out.returncode == 0, f"{mode}: {out.stdout}{out.stderr}"
        return out.stdout

    for mode in ("idle", "hold", "busy", "moved"):
        assert "lit=0 detached=0" in run(mode), mode        # dark, and the slide switch can still wake it
    assert "held" in run("healthy")
