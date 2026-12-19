"""LED layouts (hardware / stock-firmware revisions): the registry, the dump classifier, and the docs agree.

lb_catalog.LAYOUTS / KNOWN_IMAGES  <->  LAYOUTS[] in lightning_bugs.ino and its table headers  <->  docs/hardware/revisions.md.
The upstream project's Jam backup (committed in the PY* folder, read only) is the one real image the tests can use."""
import argparse
import hashlib
import os
import pathlib
import re
import subprocess
import sys

import pytest

LB = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LB / "host"))
sys.path.insert(0, str(LB / "tools"))
import lb_catalog  # noqa: E402
import lb_flash  # noqa: E402
import lb_images  # noqa: E402

FW = LB / "firmware" / "lightning_bugs"
DOC = LB.parent / "docs" / "hardware" / "revisions.md"
UPSTREAM = next((LB.parent / d / "backup_flash.bin" for d in os.listdir(LB.parent) if d.startswith("PY32F030EK28")), None)
needs_upstream = pytest.mark.skipif(UPSTREAM is None or not UPSTREAM.is_file(), reason="upstream backup_flash.bin not present")


def c_array(text, name):
    m = re.search(r"\b%s\s*\[[^\]]*\]\s*=\s*\{([^}]*)\}" % name, text)
    return [int(x, 0) for x in re.findall(r"0x[0-9A-Fa-f]+|\d+", re.sub(r"//[^\n]*", "", m.group(1)))]


# ─── registry <-> firmware ───────────────────────────────────────────────────
def test_layout_ids_are_dense_from_zero_and_names_unique():
    assert [l.id for l in lb_catalog.LAYOUTS] == list(range(len(lb_catalog.LAYOUTS)))
    assert len({l.name for l in lb_catalog.LAYOUTS}) == len(lb_catalog.LAYOUTS)


def test_firmware_has_exactly_the_registered_layouts():
    ino = (FW / "lightning_bugs.ino").read_text()
    assert int(re.search(r"#define LB_LAYOUT_COUNT (\d+)", ino).group(1)) == len(lb_catalog.LAYOUTS)
    rows = re.findall(r"^\s*\{ [^}]*\},\s*// (\d+) (\w+)\s*$", ino, re.M)
    assert [(int(i), n) for i, n in rows] == [(l.id, l.name) for l in lb_catalog.LAYOUTS]


def test_signatures_are_the_firmwares_own_ring_tables():
    sketch, pnb = (lb_catalog.LAYOUTS[i] for i in (0, 1))
    assert list(sketch.signature) == c_array((FW / "pulsex_map.h").read_text(), "LB_RING")
    # the pnb signature is what the *stock image* contains (upstream's table), not what the firmware draws
    mm = (FW / "matrix_map.h").read_text()
    assert list(pnb.signature) == c_array(mm, "HALO_MAP")


def test_pnb_layout_tables_are_the_ones_seen_on_pink_and_blue():
    jm = (FW / "pnb_map.h").read_text()
    assert c_array(jm, "LB_PNB_RING") == list(range(44, 32, -1)), "clockwise: the bytes run counterclockwise as they rise"
    assert c_array(jm, "LB_PNB_CENTER") == [45, 46, 47, 48]


def test_signatures_are_distinct_and_long_enough_to_be_distinctive():
    sigs = [l.signature for l in lb_catalog.LAYOUTS]
    assert len(set(sigs)) == len(sigs) and all(len(s) >= 12 for s in sigs)


def test_known_images_point_at_real_layouts_and_are_sha256():
    for sha, (lid, what) in lb_catalog.KNOWN_IMAGES.items():
        assert re.fullmatch(r"[0-9a-f]{64}", sha) and lid in lb_catalog.LAYOUT_IDS and what


def test_the_docs_list_every_layout_and_every_known_image():
    text = DOC.read_text()
    for l in lb_catalog.LAYOUTS:
        assert f"`{l.name}`" in text, f"revisions.md must mention layout `{l.name}`"
    for sha in lb_catalog.KNOWN_IMAGES:
        assert sha[:12] in text, f"revisions.md must mention image {sha[:12]}"


# ─── classifier ──────────────────────────────────────────────────────────────
def image_with(*sigs, size=65536, data_page=b""):
    img = bytearray(os.urandom(0) + bytes((i * 7 + 3) % 251 for i in range(size)))      # deterministic filler
    for off, sig in sigs:
        img[off:off + len(sig)] = sig
    img[lb_catalog.DATA_PAGE:lb_catalog.DATA_PAGE + len(data_page)] = data_page
    return bytes(img)


SKETCH_SIG, JAM_SIG = (lb_catalog.LAYOUTS[0].signature, lb_catalog.LAYOUTS[1].signature)


def test_a_dump_with_the_sketch_ring_table_is_layout_sketch():
    c = lb_images.classify(image_with((0x6DDA, SKETCH_SIG)))
    assert c.layout == "sketch" and c.layouts == ["sketch"] and c.signature_offsets["sketch"] == [0x6DDA]
    assert c.known_image is None


def test_a_dump_with_upstreams_halo_table_is_layout_pnb():
    assert lb_images.classify(image_with((0x77FA, JAM_SIG))).layout == "pnb"


def test_a_dump_with_neither_table_is_unknown_and_says_how_to_register_it():
    c = lb_images.classify(image_with())
    assert c.layout is None and c.layouts == []
    text = "\n".join(lb_images.describe(c))
    assert "UNKNOWN" in text and "KNOWN_IMAGES" in text and c.masked_sha in text


def test_both_tables_present_is_ambiguous_not_a_guess():
    c = lb_images.classify(image_with((0x1000, SKETCH_SIG), (0x2000, JAM_SIG)))
    assert c.layout is None and sorted(c.layouts) == ["pnb", "sketch"]
    assert "AMBIGUOUS" in "\n".join(lb_images.describe(c))


def test_the_per_unit_data_page_does_not_change_the_masked_hash():
    a = image_with((0x6DDA, SKETCH_SIG), data_page=b"\xaa\x55\xaa\x55\x01\x02\x03\x04")
    b = image_with((0x6DDA, SKETCH_SIG), data_page=b"\xaa\x55\xaa\x55\x09\x08\x07\x06")
    assert a != b and lb_images.masked_sha256(a) == lb_images.masked_sha256(b)
    assert lb_images.masked_sha256(image_with((0x6DDA, SKETCH_SIG))) != lb_images.masked_sha256(image_with((0x6DDB, SKETCH_SIG)))


def test_a_short_dump_is_classified_with_a_warning():
    c = lb_images.classify(image_with((0x100, SKETCH_SIG), size=4096))
    assert c.layout == "sketch" and any("not the full" in n for n in c.notes)


def test_a_known_image_with_a_contradicting_signature_is_flagged(monkeypatch):
    img = image_with((0x77FA, JAM_SIG))
    monkeypatch.setitem(lb_catalog.KNOWN_IMAGES, lb_images.masked_sha256(img), (0, "pretend sketch image"))
    c = lb_images.classify(img)
    assert c.layout is None and any("known image says" in n for n in c.notes)


@needs_upstream
def test_upstreams_own_jam_backup_is_recognised_as_the_known_jam_image():
    data = UPSTREAM.read_bytes()
    c = lb_images.classify(data)
    assert c.layout == "pnb" and c.known_layout == "pnb" and "Jam image" in c.known_image
    assert c.signature_offsets["pnb"] == [0x77FA]
    assert lb_images.masked_sha256(data) == "c71b0e3dbe9738a7957daed0dfbe5e94abeb299a8b33b1c1df097dd23ba2acaf"


@needs_upstream
def test_a_unit_with_upstreams_image_but_other_counters_is_still_known():
    data = bytearray(UPSTREAM.read_bytes())
    data[0xF004:0xF008] = b"\x11\x22\x33\x44"
    c = lb_images.classify(bytes(data))
    assert c.known_image and c.layout == "pnb"


# ─── CLI: classify, and dump prints the classification ───────────────────────
def test_classify_subcommand_needs_no_probe_and_reports_the_layout(tmp_path):
    f = tmp_path / "unit.bin"
    f.write_bytes(image_with((0x6DDA, SKETCH_SIG)))
    r = subprocess.run([sys.executable, str(LB / "tools" / "lb_flash.py"), "classify", str(f)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "LED layout 'sketch'" in r.stdout + r.stderr and "--layout sketch" in r.stdout + r.stderr


def test_classify_subcommand_rejects_a_missing_file(tmp_path):
    r = subprocess.run([sys.executable, str(LB / "tools" / "lb_flash.py"), "classify", str(tmp_path / "nope.bin")], capture_output=True, text=True)
    assert r.returncode == 1 and "no such file" in r.stdout + r.stderr


def test_dump_prints_the_classification_after_saving(tmp_path, monkeypatch, capsys):
    img = image_with((0x77FA, JAM_SIG))
    monkeypatch.setattr(lb_flash, "DUMP_DIR", tmp_path / "backups")
    monkeypatch.setattr(lb_flash, "read_flash", lambda args, size: img[:size])
    args = argparse.Namespace(probe=None, frequency=500_000, target="py32f030x8", output=None, size=len(img),
                              passes=2, poll=False, poll_timeout=5.0)
    out = lb_flash.cmd_dump(args)
    printed = capsys.readouterr().out + capsys.readouterr().err
    assert out.exists() and "LED layout 'pnb'" in printed
    assert hashlib.sha256(img).hexdigest()[:12] in out.name


def test_a_classifier_failure_never_hides_a_good_backup(tmp_path, monkeypatch, capsys):
    img = image_with((0x77FA, JAM_SIG))
    monkeypatch.setattr(lb_flash, "DUMP_DIR", tmp_path / "backups")
    monkeypatch.setattr(lb_flash, "read_flash", lambda args, size: img[:size])
    monkeypatch.setattr(lb_images, "classify", lambda data: 1 / 0)
    args = argparse.Namespace(probe=None, frequency=500_000, target="py32f030x8", output=None, size=len(img),
                              passes=2, poll=False, poll_timeout=5.0)
    out = lb_flash.cmd_dump(args)
    assert out.exists() and "could not classify" in capsys.readouterr().out


# ─── the layout is stored in the unit's flash and known from the first instant ─
CONFIG_H = FW / "lb_config.h"
CXX = __import__("shutil").which("g++")


def test_config_constants_agree_between_firmware_and_host():
    h = CONFIG_H.read_text()
    assert int(re.search(r"\(\(const volatile uint32_t \*\)(0x[0-9A-Fa-f]+)u\)", h).group(1), 16) == lb_catalog.CONFIG_ADDR
    assert int(re.search(r"#define LB_CONFIG_MAGIC (0x[0-9A-Fa-f]+)u", h).group(1), 16) == lb_catalog.CONFIG_MAGIC


def test_config_record_is_16_bytes_with_the_magic_and_an_inverse_check():
    r = lb_catalog.config_record(1)
    assert len(r) == 16 and r[:4] == b"LBLY"
    assert r[4:8] == (1).to_bytes(4, "little") and r[8:12] == (0xFFFFFFFE).to_bytes(4, "little") and r[12:] == bytes(4)


def test_the_config_sector_is_far_above_the_firmware():
    assert lb_catalog.CONFIG_ADDR - 0x0800_0000 >= 0xE000 and (lb_catalog.CONFIG_ADDR & 0xFFF) == 0, "sector aligned"


@pytest.fixture(scope="module")
def config_exe(tmp_path_factory):
    exe = tmp_path_factory.mktemp("config") / "config"
    subprocess.run([CXX, "-std=c++17", "-Wall", "-Wno-unused-function", "-I", str(LB / "tests" / "fake_arduino"),
                    "-I", str(FW), str(LB / "tests" / "fake_arduino" / "config_driver.cpp"), "-o", str(exe)], check=True)
    return exe


def boot(exe, *words):
    out = subprocess.run([str(exe), *[f"{w:x}" for w in words]], capture_output=True, text=True, check=True).stdout
    return dict(tok.split("=", 1) for tok in out.split() if "=" in tok)


def words(layout_id):
    r = lb_catalog.config_record(layout_id)
    return [int.from_bytes(r[i:i + 4], "little") for i in range(0, 16, 4)]


needs_cxx = pytest.mark.skipif(CXX is None, reason="no C++ compiler")


@needs_cxx
def test_a_unit_with_the_pnb_record_boots_with_that_layout_in_force(config_exe):
    r = boot(config_exe, *words(1))
    assert r["cfg_layout"] == r["block_layout"] == r["state_layout"] == "1"
    assert r["nring"] == "12" and r["ncenter"] == "4"


@needs_cxx
def test_before_any_sync_a_pnb_unit_blinks_its_own_x_and_spins_on_its_own_ring(config_exe):
    r = boot(config_exe, *words(1))
    assert r["blink"] == "45,46,47,48", "the X strokes, not the bottom digits the sketch layout would light"
    assert r["spinner"] == "44", "first step of the ring, which runs clockwise from byte 44"


@needs_cxx
@pytest.mark.parametrize("raw", [[0, 0, 0, 0], [0xFFFFFFFF] * 4, [lb_catalog.CONFIG_MAGIC, 1, 0, 0],
                                 [lb_catalog.CONFIG_MAGIC, 1, 0xFFFFFFFE ^ 1, 0], [0x12345678, 1, 0xFFFFFFFE, 0],
                                 [lb_catalog.CONFIG_MAGIC, 0x101, ~0x101 & 0xFFFFFFFF, 0]])
def test_no_record_or_a_damaged_one_means_the_sketch_layout(config_exe, raw):
    r = boot(config_exe, *raw)
    assert r["cfg_layout"] == "0" and r["state_layout"] == "0" and r["nring"] == "14"
    assert r["blink"] == ",".join(str(i) for i in range(16, 28)), "blank flash: today's behaviour"


@needs_cxx
def test_a_record_naming_an_unknown_layout_is_kept_but_draws_the_sketch_layout(config_exe):
    r = boot(config_exe, *words(77))
    assert r["state_layout"] == "77" and r["nring"] == "14"
