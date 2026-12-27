"""Every sketch reports which sketch it is (bits 8..15 of the header word fw_flags) and its own firmware version.
The registry is host/lb_catalog.py SKETCHES; docs/lightning-bugs/sketch-ids.md carries the same table. These tests keep
the registry, the firmware directories, each sketch's #define and the docs from drifting apart."""
import pathlib
import re
import shutil
import subprocess

import pytest

import lb_catalog
import lb_compat

LB = pathlib.Path(__file__).resolve().parents[1]
FW = LB / "firmware"
DOC = LB.parent / "docs" / "lightning-bugs" / "sketch-ids.md"
CXX = shutil.which("g++")


def sketch_dirs():
    return sorted(p.name for p in FW.iterdir() if (p / f"{p.name}.ino").is_file())


def test_ids_and_names_are_unique_and_fit_one_byte():
    ids = [s.id for s in lb_catalog.SKETCHES]
    names = [s.name for s in lb_catalog.SKETCHES]
    assert len(set(ids)) == len(ids) and len(set(names)) == len(names)
    assert all(0 <= i <= 255 for i in ids)


def test_the_light_show_is_sketch_0_because_older_builds_report_zero():
    assert lb_catalog.SKETCHES[0].id == 0 and lb_catalog.SKETCHES[0].name == "lightning_bugs"


def test_every_sketch_directory_is_registered_and_every_entry_has_one():
    assert sketch_dirs() == sorted(s.name for s in lb_catalog.SKETCHES)


def declared_id(name):
    """The id a sketch defines for itself; the light show defines none and takes the default in lb_version.h."""
    m = re.search(r"^#define\s+LB_SKETCH_ID\s+(\d+)", (FW / name / f"{name}.ino").read_text(), re.M)
    return int(m[1]) if m else 0


def test_each_sketch_defines_the_id_the_registry_gives_it():
    for s in lb_catalog.SKETCHES:
        assert declared_id(s.name) == s.id, s.name


def test_docs_table_matches_the_registry():
    rows = re.findall(r"^\|\s*(\d+)\s*\|\s*`(\w+)`\s*\|", DOC.read_text(), re.M)
    assert [(int(i), n) for i, n in rows] == [(s.id, s.name) for s in lb_catalog.SKETCHES]


@pytest.mark.skipif(CXX is None, reason="no C++ compiler")
@pytest.mark.parametrize("sketch, version", [("lightning_bugs", (0, 6, 0)), ("lb_scan", (0, 1, 0)), ("lb_sweep", (0, 1, 0)), ("lb_hash", (0, 1, 0))])
def test_each_sketch_builds_its_id_and_its_own_version_into_the_header(tmp_path, sketch, version):
    exe = tmp_path / "ident"
    ino = FW / sketch / f"{sketch}.ino"
    subprocess.run([CXX, "-std=c++17", "-Wall", "-Wno-unused-function", f'-DSKETCH_INO="{ino}"',
                    "-I", str(LB / "tests" / "fake_arduino"), str(LB / "tests" / "fake_arduino" / "ident_driver.cpp"),
                    "-o", str(exe)], check=True)
    out = dict(kv.split("=") for kv in subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout.split())
    fw, flags = int(out["fw_version"]), int(out["fw_flags"])
    assert (fw >> 16 & 0xFF, fw >> 8 & 0xFF, fw & 0xFF) == version
    words = [lb_compat.MAGIC0, lb_compat.MAGIC1, 4 << 16, 35, fw, 0, flags, 0x200002F8]
    h = lb_compat.parse_header(words)
    assert h.sketch == next(s.id for s in lb_catalog.SKETCHES if s.name == sketch)
    assert flags & ~0xFF01 == 0, "only bit 0 and bits 8..15 of fw_flags are defined"


def test_probe_versions_are_not_the_light_shows_series():
    """The probes used to borrow 0.90 / 0.91 to stand apart from the light show; the sketch id does that now."""
    for name in ("lb_scan", "lb_sweep", "lb_hash"):
        text = (FW / name / f"{name}.ino").read_text()
        assert "#define LB_FW_MINOR 1" in text and "0.90" not in text and "0.91" not in text


def test_the_shows_led_tables_are_the_halo_and_x_logo_of_the_verified_coordinates():
    import csv
    rows = list(csv.DictReader((LB.parent / "docs" / "display" / "pulsex-sketch-coords.csv").open()))

    def by_region(r):
        return sorted(int(x["sketch_id"]) for x in rows if x["region"] == r)
    text = (FW / "lightning_bugs" / "pulsex_map.h").read_text()

    def arr(name):
        return [int(x) for x in re.search(name + r"\[\w+\]\s*=\s*\{([^}]*)\}", text)[1].split(",")]
    assert sorted(arr("LB_RING")) == by_region("halo") and len(arr("LB_RING")) == 14
    assert sorted(arr("LB_CENTER")) == by_region("x-logo") and len(arr("LB_CENTER")) == 12
    assert arr("LB_RING") == sorted(arr("LB_RING"), key=lambda b: (b > 50, b)), "clockwise from the top: 30..39 then 56..59"
