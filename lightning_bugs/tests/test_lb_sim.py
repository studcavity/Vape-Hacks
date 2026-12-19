"""The multi-unit simulator (sim/): its effects must be the firmware's effects, frame for frame.

The sketch is compiled natively against the fake Arduino and every frame of every effect, for several row sizes and
every slot, is compared with what sim/lb_effects.js produces under node. Skipped when node is not installed."""
import json
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

from test_lightning_bugs_sketch import dump_frames, render

LB = pathlib.Path(__file__).resolve().parents[1]
SIM = LB / "sim"
NODE = shutil.which("node")
CXX = shutil.which("g++")
needs_node = pytest.mark.skipif(NODE is None or CXX is None, reason="node or g++ is not installed")


@pytest.fixture(scope="module")
def firmware_exe(tmp_path_factory):
    """The real sketch's effect table, compiled natively (same driver as test_lightning_bugs_sketch.py)."""
    exe = tmp_path_factory.mktemp("effects") / "effects"
    subprocess.run([CXX, "-std=c++17", "-Wall", "-Wno-unused-function", "-I", str(LB / "tests" / "fake_arduino"),
                    "-I", str(LB / "firmware" / "lightning_bugs"), str(LB / "tests" / "fake_arduino" / "effects_driver.cpp"),
                    "-o", str(exe)], check=True)
    return exe

EFFECTS = {"comet": 0, "chaser": 1, "wipe": 2}


def js_frames(name, nslots, layout=0):
    script = (
        f"const D=require({json.dumps(str(SIM / 'lb_data.js'))});"
        f"const E=require({json.dumps(str(SIM / 'lb_effects.js'))}).create(D);"
        f"const n={nslots},L={layout},nm={json.dumps(name)};"
        "const out={frames:E.framesOf(nm,n,L),stepMs:E.stepMsOf(nm,L),f:{}};"
        "for(let s=0;s<(n||1);s++)for(let k=0;k<out.frames;k++)out.f[s+','+k]=Array.from(E.frame("
        "nm,k,s,n,L));"
        "console.log(JSON.stringify(out));"
    )
    return json.loads(subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True).stdout)


@needs_node
@pytest.mark.parametrize("name", EFFECTS)
@pytest.mark.parametrize("nslots", [1, 3, 6])
@pytest.mark.parametrize("layout", [0, 1])
def test_sim_effect_matches_the_firmware_frame_for_frame(firmware_exe, name, nslots, layout):
    step_ms, frames, _ = render(firmware_exe, EFFECTS[name], nslots, layout)
    sim = js_frames(name, nslots, layout)
    assert (sim["stepMs"], sim["frames"]) == (step_ms, frames)
    fw = dump_frames(firmware_exe, EFFECTS[name], nslots, layout)
    assert len(fw) == nslots * frames
    for (slot, k), values in fw.items():
        assert sim["f"][f"{slot},{k}"] == values, f"{name} n={nslots} layout {layout} slot {slot} step {k}"


@needs_node
def test_sim_with_no_slot_count_is_a_row_of_one():
    for name in EFFECTS:
        assert js_frames(name, 0)["f"] == js_frames(name, 1)["f"]


def test_generated_sim_files_are_up_to_date():
    r = subprocess.run([sys.executable, str(LB / "tools" / "gen_sim.py"), "--check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_sim_html_is_self_contained():
    html = (SIM / "lb_sim.html").read_text()
    assert "/*__LB_" not in html, "template markers must all be replaced"
    assert not re.search(r"""(src|href)\s*=\s*["']https?://""", html), "no network resources: it must work offline"
    assert "<script src" not in html


@needs_node
def test_sim_html_scripts_parse():
    html = (SIM / "lb_sim.html").read_text()
    scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
    assert len(scripts) == 3
    for body in scripts:
        r = subprocess.run([NODE, "--check", "--input-type=commonjs", "-"], input=body, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
