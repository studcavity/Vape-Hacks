#!/usr/bin/env python3
"""lb_flash.py — safety check, build and flash wrapper for Lightning Bugs.

Implements step 3 of assessments/swd-recovery.md:

  check   scan the sketch source for things that can cost us SWD
  build   run the check, then compile with arduino-cli (and check the binary)
  options read the option bytes (RDP, NRST, watchdog, BOR) and DBGMCU_CR over SWD; read-only
  watch   poll the chip's SWD debug port ~800 times a second and report when it answers and for how long
          (finds out whether a connect window exists and how long it is; reads no flash, halts nothing)
  dump    read the whole flash over SWD (twice by default, compared), and save it (do this before flashing a unit)
  flash   run check + build, (optionally --wait for the chip to answer,) flash over SWD, then confirm we can still reconnect
          (in the boot guard, after the guard, and 30 s later)

Canary policy: a build must be flashed to a canary unit (one you can power-cycle
or reset) with `flash --canary` and pass the reconnect checks before it can be
flashed to a sealed unit. The build's SHA-256 is recorded in .lb_canary.json.
The wrapper cannot tell units apart on its own, so --canary is your declaration.

Nothing here writes option bytes, and the flash step never mass-erases.

Register/pin details in the check patterns are from family knowledge and have
NOT been verified against the reference manual.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKETCH_DIR = ROOT / "firmware" / "lightning_bugs"   # `--sketch NAME` points this at firmware/NAME
# Directories next to the sketch whose headers sketches #include. The safety scan reads them too, so a
# rule cannot be dodged by moving code into a shared header.
SHARED_DIR_NAMES = ("lightning_bugs", "lb_probe_common")
BUILD_DIR = ROOT / "build"
CANARY_FILE = ROOT / ".lb_canary.json"
sys.path.insert(0, str(ROOT / "host"))
import lb_catalog  # noqa: E402  (pure data; the models lb_sync.py also knows)
import lb_images  # noqa: E402  (classifies a dump: which LED numbering)

# The py32duino board identifier depends on how the core was installed; override
# with --fqbn. Run `arduino-cli board listall PY32` to find yours.
DEFAULT_FQBN = "PY32Duino:PY32:GenF030:pnum=PY32F030x8"
DEFAULT_TARGET = "py32f030x8"
DEFAULT_FREQ = 500_000
FLASH_BASE = 0x0800_0000
FLASH_SIZE = 64 * 1024           # PY32F030x8; override with `dump --size`
DUMP_DIR = ROOT / "backups"      # git-ignored (*.bin); copy dumps somewhere durable
DUMP_CHUNK = 1024
# pyocd's own default is auto_unlock=True. lb_sync.open_session turns it off for every attach session; the
# `pyocd flash` / `pyocd reset` subprocesses must too, or "never mass-erases" would rest on the Puya pack's good manners.
NO_UNLOCK = ["-O", "auto_unlock=false"]

ALLOW = "lb-allow-swd-risk"   # put in a comment on the same line to waive a rule

# (regex, why). Matched against source with comments stripped, unless the raw
# line carries ALLOW.
SOURCE_RULES = [
    (r"\bPA1[34]\b", "uses PA13/PA14 (SWDIO/SWCLK)"),
    (r"\bGPIOA\s*->\s*(MODER|AFR\w*|OTYPER|OSPEEDR|PUPDR)\b", "raw GPIOA mode/alternate-function write"),
    (r"\bSLEEPDEEP\b|\bSCB\s*->\s*SCR\b", "deep-sleep bits"),
    (r"\bHAL_PWR_Enter(STOP|STANDBY)\w*|\bPWR_(CR|SR)\b|\bEnterSTOP|\bEnterSTANDBY", "STOP/STANDBY entry"),
    (r"\b(FLASH_OB\w*|HAL_FLASHEx_OB\w*|OPTKEY\w*|OPTR\b|FLASH->(OPTKEYR|OPTR|KEYR|CR|SR|ACR))", "flash/option-byte access"),
    (r"\bRCC\s*->\s*(CR|CFGR|ICSCR|CSR|BDCR)\b|\bHAL_RCC_\w*|\bSystemClock_Config\b",
     "clock configuration (never switch the system clock to LSI/LSE or slow it)"),
    (r"\bDBGMCU\b", "debug-MCU configuration (must be reviewed by a person)"),
]

# Symbols that must not appear in the linked ELF. HAL_RCC_OscConfig/ClockConfig
# are deliberately NOT listed: the core's own boot-time SystemClock_Config()
# links them into every sketch (verified: they are present in the stock build).
BINARY_SYMBOL_RULES = r"(HAL_FLASHEx_OB|HAL_FLASH_OB_Launch|HAL_PWR_Enter(STOP|STANDBY))"
# Flash-unlock key values (STM32-family; assumed the same on PY32). Little-endian in .bin.
UNLOCK_KEYS = {
    "FLASH_KEY1 0x45670123": bytes.fromhex("23016745"),
    "FLASH_KEY2 0xCDEF89AB": bytes.fromhex("AB89EFCD"),
    "OPT_KEY1   0x08192A3B": bytes.fromhex("3B2A1908"),
    "OPT_KEY2   0x4C5D6E7F": bytes.fromhex("7F6E5D4C"),
}


class Fail(Exception):
    pass


class Fatal(Fail):
    """A failure that retrying cannot fix (no probe, pyocd missing). `dump --poll` gives up on these at once."""


def log(msg: str) -> None:
    print(msg, flush=True)


# ─── check ───────────────────────────────────────────────────────────────────
def strip_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def check_source() -> list[str]:
    problems = []
    dirs = [SKETCH_DIR] + [d for d in (SKETCH_DIR.parent / n for n in SHARED_DIR_NAMES)
                           if d.is_dir() and d != SKETCH_DIR]
    for path in sorted(p for d in dirs for p in d.glob("*")):
        if path.suffix not in (".ino", ".h", ".c", ".cpp", ".hpp"):
            continue
        raw = path.read_text().splitlines()
        code = strip_comments(path.read_text()).splitlines()
        for i, line in enumerate(code):
            if ALLOW in raw[i]:
                continue
            for rx, why in SOURCE_RULES:
                if re.search(rx, line):
                    problems.append(f"{path.relative_to(ROOT)}:{i + 1}: {why}: {raw[i].strip()}")
    return problems


def arduino_data_dir() -> Path:
    """Where arduino-cli keeps cores and toolchains: $ARDUINO_DIRECTORIES_DATA (which arduino-cli itself
    honours, and which `setup.sh --i-know-this-modifies-my-system` points inside the repo), else ~/.arduino15."""
    env = os.environ.get("ARDUINO_DIRECTORIES_DATA")
    return Path(env) if env else Path.home() / ".arduino15"


def check_binary(elf: Path | None, binf: Path) -> list[str]:
    problems = []
    if elf and elf.exists():
        nm = shutil.which("arm-none-eabi-nm") or next(
            iter(sorted(arduino_data_dir().glob("packages/**/arm-none-eabi-nm"))), None)
        if nm:
            out = subprocess.run([str(nm), str(elf)], capture_output=True, text=True).stdout
            for line in out.splitlines():
                if re.search(BINARY_SYMBOL_RULES, line):
                    problems.append(f"{elf.name}: forbidden symbol linked: {line.split()[-1]}")
        else:
            log("warning: arm-none-eabi-nm not found; skipping symbol check")
    data = binf.read_bytes()
    for name, pat in UNLOCK_KEYS.items():
        if pat in data:
            problems.append(f"{binf.name}: contains flash unlock key {name}")
    if len(data) > lb_catalog.CONFIG_ADDR - FLASH_BASE:
        problems.append(f"{binf.name}: {len(data)} bytes would reach the unit config sector at "
                        f"0x{lb_catalog.CONFIG_ADDR:08X} (limit {lb_catalog.CONFIG_ADDR - FLASH_BASE})")
    return problems


def cmd_check(_args) -> None:
    problems = check_source()
    if problems:
        log("SAFETY CHECK FAILED:")
        for p in problems:
            log("  " + p)
        log(f"(a deliberate exception needs `// {ALLOW}` on that line)")
        raise Fail("source safety check failed")
    log("source safety check: ok")


# ─── build ───────────────────────────────────────────────────────────────────
def build_stamp() -> tuple[int, bool] | None:
    """(first 8 hex digits of HEAD as an int, tree has uncommitted changes), or None outside a git checkout.

    Stamped into the firmware (lb_version.h) so a unit can report exactly what it is running."""
    def git(*a):
        r = subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True)
        return r.stdout.strip() if r.returncode == 0 else None
    head = git("rev-parse", "--short=8", "HEAD")
    status = git("status", "--porcelain")
    if not head or status is None:
        return None
    try:
        return int(head[:8], 16), bool(status)
    except ValueError:
        return None


def embedded_header(binf: Path):
    """The sync-block header image inside a built .bin (the initialised lbBlock in flash), or None."""
    import lb_sync
    data = binf.read_bytes()
    for i in range(0, len(data) - 4 * lb_sync.HEADER_WORDS + 1, 4):
        if int.from_bytes(data[i:i + 4], "little") == lb_sync.MAGIC0 and \
                int.from_bytes(data[i + 4:i + 8], "little") == lb_sync.MAGIC1:
            words = [int.from_bytes(data[i + 4 * k:i + 4 * k + 4], "little") for k in range(lb_sync.HEADER_WORDS)]
            return lb_sync.parse_header(words)
    return None


def embedded_model_id(binf: Path) -> int | None:
    """The model_id word of the initialised lbBlock in a built .bin, or None if there is none to read."""
    import lb_sync
    hdr = embedded_header(binf)
    layout = lb_catalog.CATALOG.formats.layout(hdr.major, hdr.minor) if hdr and not hdr.legacy else None
    if layout is None or lb_catalog.CATALOG.model_field not in layout:
        return None
    data = binf.read_bytes()
    magic = lb_sync.MAGIC0.to_bytes(4, "little") + lb_sync.MAGIC1.to_bytes(4, "little")
    i = data.find(magic)
    off = i + 4 * layout.index[lb_catalog.CATALOG.model_field]
    return int.from_bytes(data[off:off + 4], "little") if i >= 0 and off + 4 <= len(data) else None


def pick_model(name: str | None):
    """The catalog Model for --model NAME (the first model when not given)."""
    models = list(lb_catalog.MODELS)
    if name is None:
        return models[0]
    for m in models:
        if m.name == name:
            return m
    raise Fail(f"unknown model {name!r}; known models: {', '.join(m.name for m in models)}")


def cmd_build(args) -> Path:
    cmd_check(args)
    model = pick_model(getattr(args, "model", None))
    cli = shutil.which("arduino-cli")
    if not cli:
        raise Fail("arduino-cli not found (install it, then `arduino-cli core install` the py32duino core)")
    BUILD_DIR.mkdir(exist_ok=True)
    stamp = build_stamp()
    cmd = [cli, "compile", "--fqbn", args.fqbn, "--output-dir", str(BUILD_DIR)]
    flags = [f"-DLB_MODEL_ID={model.id}u"]
    if stamp:
        flags += [f"-DLB_BUILD_ID=0x{stamp[0]:08x}u", f"-DLB_BUILD_DIRTY={int(stamp[1])}"]
    cmd += ["--build-property", "compiler.cpp.extra_flags=" + " ".join(flags)]
    log(f"model: {model.name} (id {model.id})")
    cmd.append(str(SKETCH_DIR))
    log("$ " + " ".join(cmd))
    if subprocess.run(cmd).returncode:
        raise Fail("build failed")
    binf = BUILD_DIR / f"{SKETCH_DIR.name}.ino.bin"
    elf = BUILD_DIR / f"{SKETCH_DIR.name}.ino.elf"
    if not binf.exists():
        raise Fail(f"expected {binf} after build; not found")
    problems = check_binary(elf, binf)
    if problems:
        log("BINARY SAFETY CHECK FAILED:")
        for p in problems:
            log("  " + p)
        raise Fail("binary safety check failed")
    log(f"binary safety check: ok ({binf.stat().st_size} bytes)")
    import lb_sync
    hdr = embedded_header(binf)
    if hdr is None:
        log("warning: no sync-block header found in the binary; cannot confirm what version it reports")
    else:
        log(f"this build reports: {lb_sync.describe_header(hdr)}")
        mid = embedded_model_id(binf)
        if mid is not None and mid != model.id:
            raise Fail(f"model id was not applied (binary says {mid}, expected {model.id} for {model.name}): "
                       "refusing to produce a build that reports the wrong model")
        if stamp and hdr.build != stamp[0]:
            raise Fail(f"build id was not stamped into the firmware (binary says {hdr.build:08x}, "
                       f"expected {stamp[0]:08x}): refusing to produce a build that cannot say what it is")
    return binf


# ─── flash ───────────────────────────────────────────────────────────────────
def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_canary() -> dict:
    try:
        return json.loads(CANARY_FILE.read_text())
    except (OSError, ValueError):
        return {}


def verify_connect(args, label: str) -> None:
    """Attach (no halt, no reset, no unlock) and find the sync block."""
    import lb_sync
    ns = argparse.Namespace(probe=args.probe, frequency=args.frequency, target=args.target)
    with lb_sync.open_session(ns) as session:
        dev = lb_sync.Device(session.board.target)
        blk = dev.read_block()
        log(f"  [{label}] SWD ok, sync block at 0x{dev.addr:08x}, hold={blk.hold}")
        return dev.header


def check_running_build(running, expected, label: str) -> None:
    """Fail unless the unit reports the firmware that was flashed (version, wire format, build ID, dirty flag).

    `expected` is the header embedded in the flashed .bin (None if it has none: nothing to compare). Without
    this, a flash that left the old firmware running would pass every reconnect check."""
    if expected is None or running is None:
        return
    diffs = []
    for what, got, want in (("sketch", running.sketch, expected.sketch),
                            ("firmware version", running.fw, expected.fw),
                            ("wire format", (running.major, running.minor), (expected.major, expected.minor)),
                            ("build", (running.build, running.dirty), (expected.build, expected.dirty))):
        if got != want:
            diffs.append(f"{what}: running {got}, flashed {want}")
    if diffs:
        raise Fail(f"[{label}] the unit is not running the build that was flashed ({'; '.join(diffs)})")


def verify_retry(args, label: str, timeout: float) -> None:
    end = time.monotonic() + timeout
    while True:
        try:
            return verify_connect(args, label)
        except Exception as e:
            if time.monotonic() >= end:
                raise Fail(f"[{label}] could not reconnect over SWD: {e}")
            time.sleep(0.3)


def check_bin_matches_source(binf: Path) -> None:
    """`flash --bin` runs the source scan on the working tree, which says nothing about a binary built from
    some other commit. Refuse a binary whose stamped commit is not the checked-out one."""
    hdr, stamp = embedded_header(binf), build_stamp()
    if hdr is None or hdr.legacy or stamp is None or not hdr.build:
        return                                   # unstamped build or no git: nothing to compare
    if hdr.build != stamp[0]:
        raise Fail(f"{binf.name} was built from commit {hdr.build:08x}, but the checked-out source (which the safety "
                   f"scan just read) is {stamp[0]:08x}: rebuild with `lb_flash.py build`, or check out that commit")
    if hdr.dirty:
        log(f"warning: {binf.name} was built from a tree with uncommitted changes; the source scan covers the "
            "tree as it is now, which may differ")


def cmd_flash(args) -> None:
    pyocd = shutil.which("pyocd")
    if not pyocd:
        raise Fail("pyocd not found (pip install pyocd, plus the Puya pack for py32f030x8)")
    if args.bin:
        binf = Path(args.bin)
        cmd_check(args)
        check_bin_matches_source(binf)
        elf = binf.with_suffix(".elf")
        problems = check_binary(elf if elf.exists() else None, binf)
        if problems:
            raise Fail("binary safety check failed: " + "; ".join(problems))
    else:
        binf = cmd_build(args)
    digest = sha(binf)
    canary = load_canary()
    if not args.canary and digest not in canary:
        raise Fail("this build has not passed on a canary unit.\n"
                   "  Flash it to a canary first:  lb_flash.py flash --canary ...\n"
                   "  (a canary is a unit you can power-cycle or reset without opening it)")
    if not args.canary and not args.yes:
        if input("Flash a SEALED unit with this canary-tested build? [y/N] ").strip().lower() != "y":
            raise Fail("aborted")

    if args.wait:
        # Start the flash inside the window: wait until the chip answers, then launch pyocd at once. This only
        # reads one word, so it is safe to repeat; the flash itself is run once, never retried (its exit code
        # cannot tell "never connected" from "failed halfway").
        poll_until(lambda: with_target(args, lambda target: target.read32(FLASH_BASE), "the chip"), args.wait)
    probe = ["-u", args.probe] if args.probe else []
    cmd = [pyocd, "flash", "-t", args.target, "-f", str(args.frequency), *probe, *NO_UNLOCK,
           "--base-address", "0x08000000", str(binf)]
    log("$ " + " ".join(cmd))
    if subprocess.run(cmd).returncode:
        raise Fail("pyocd flash failed")

    log("Resetting and verifying SWD stays reachable...")
    subprocess.run([pyocd, "reset", "-t", args.target, "-f", str(args.frequency), *probe, *NO_UNLOCK])
    time.sleep(0.5)
    expected = embedded_header(binf)
    if expected is None:
        log("warning: no sync-block header in the binary; cannot confirm the unit runs what was flashed")
    for label, pause in (("boot guard", 0), ("after guard", 4), ("after 30 s", 30)):
        if pause:
            log(f"  waiting {pause} s...")
            time.sleep(pause)
        check_running_build(verify_retry(args, label, 5), expected, label)   # guard holds the chip for 3 s

    if args.canary:
        canary[digest] = {"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "bin": binf.name}
        CANARY_FILE.write_text(json.dumps(canary, indent=2) + "\n")
        log(f"Build {digest[:12]} recorded as canary-tested in {CANARY_FILE.name}")
    log("flash ok")


# ─── set-layout ──────────────────────────────────────────────────────────────
def cmd_set_layout(args) -> None:
    """Write the unit's LED layout to its config sector (lb_config.h). Touches only that sector, never the firmware."""
    pyocd = shutil.which("pyocd")
    if not pyocd:
        raise Fail("pyocd not found (pip install pyocd, plus the Puya pack for py32f030x8)")
    if args.layout not in lb_catalog.LAYOUT_BY_NAME:
        raise Fail(f"unknown layout {args.layout!r}; known: {', '.join(lb_catalog.LAYOUT_BY_NAME)}")
    record = lb_catalog.config_record(lb_catalog.LAYOUT_BY_NAME[args.layout])
    if not args.yes:
        if input(f"Write layout '{args.layout}' to this unit's config sector (0x{lb_catalog.CONFIG_ADDR:08X})? [y/N] "
                 ).strip().lower() != "y":
            raise Fail("aborted")
    if args.wait:
        poll_until(lambda: with_target(args, lambda target: target.read32(FLASH_BASE), "the chip"), args.wait)
    BUILD_DIR.mkdir(exist_ok=True)
    rec = BUILD_DIR / "unit_config.bin"
    rec.write_bytes(record)
    probe = ["-u", args.probe] if args.probe else []
    cmd = [pyocd, "flash", "-t", args.target, "-f", str(args.frequency), *probe, *NO_UNLOCK,
           "--base-address", f"0x{lb_catalog.CONFIG_ADDR:08x}", str(rec)]
    log("$ " + " ".join(cmd))
    if subprocess.run(cmd).returncode:
        raise Fail("pyocd flash of the config sector failed")
    words = with_target(args, lambda target: [target.read32(lb_catalog.CONFIG_ADDR + 4 * i) for i in range(4)], "the config")
    if bytes(b for w in words for b in w.to_bytes(4, "little")) != record:
        raise Fail(f"read back {[hex(w) for w in words]}, not the record just written")
    log(f"layout '{args.layout}' is stored in the unit's flash and read back correctly; it takes effect after the next reset")
    log("(power-cycle or `pyocd reset`; a sync with --layout overrides it in RAM until then)")


# ─── restore ─────────────────────────────────────────────────────────────────
def describe_diff(a: bytes, b: bytes) -> str:
    """'N bytes differ, first at 0x..., last at 0x...' (or 'identical')."""
    d = [i for i in range(min(len(a), len(b))) if a[i] != b[i]]
    return "identical" if not d else f"{len(d)} bytes differ, first at 0x{d[0]:04X}, last at 0x{d[-1]:04X}"


def cmd_restore(args) -> None:
    """Put a recognised stock image back on a unit: write only its code (0x0000 to 0xEFFF, never the unit's own data page),
    read it all back and check the code now equals the image and the data page is exactly what it was. With --dry-run, only
    read and say how the unit's flash differs from the image."""
    pyocd = shutil.which("pyocd")
    if not pyocd:
        raise Fail("pyocd not found (pip install pyocd, plus the Puya pack for py32f030x8)")
    image = Path(args.image).read_bytes()
    if len(image) != FLASH_SIZE:
        raise Fail(f"{args.image} is {len(image)} bytes, not a full {FLASH_SIZE}-byte dump")
    c = lb_images.classify(image)
    for line in lb_images.describe(c):
        log(line)
    if not c.known_image:
        raise Fail("not a recognised stock image (see docs/hardware/revisions.md to register one); refusing to write it")
    code = image[:lb_catalog.DATA_PAGE]
    if args.wait:
        poll_until(lambda: with_target(args, lambda target: target.read32(FLASH_BASE), "the chip"), args.wait)
    before = read_flash(args, FLASH_SIZE)
    log(f"unit's code vs the image: {describe_diff(before[:lb_catalog.DATA_PAGE], code)}")
    log(f"unit's own data page (0x{lb_catalog.DATA_PAGE:04X}+, sha256 {hashlib.sha256(before[lb_catalog.DATA_PAGE:]).hexdigest()[:12]}...) will not be touched")
    if args.dry_run:
        log("dry run: nothing written")
        return
    if not args.yes:
        if input("Overwrite this unit's code with the stock image? [y/N] ").strip().lower() != "y":
            raise Fail("aborted")
    BUILD_DIR.mkdir(exist_ok=True)
    codef = BUILD_DIR / "restore_code.bin"
    codef.write_bytes(code)
    probe = ["-u", args.probe] if args.probe else []
    cmd = [pyocd, "flash", "-t", args.target, "-f", str(args.frequency), *probe, *NO_UNLOCK,
           "--base-address", f"0x{FLASH_BASE:08x}", str(codef)]
    log("$ " + " ".join(cmd))
    if subprocess.run(cmd).returncode:
        raise Fail("pyocd flash failed")
    # The unit restarts on stock firmware, which sleeps and then answers SWD only in short windows: poll for the read-back.
    log("flash written. Verifying by read-back: wake the unit now (slide switch or power cable)...")
    poll_until(lambda: with_target(args, lambda target: target.read32(FLASH_BASE), "the chip"), args.verify_wait)
    after = read_flash(args, FLASH_SIZE)
    if after[:lb_catalog.DATA_PAGE] != code:
        raise Fail(f"read back, the code differs from the image: {describe_diff(after[:lb_catalog.DATA_PAGE], code)}")
    if after[lb_catalog.DATA_PAGE:] != before[lb_catalog.DATA_PAGE:]:
        raise Fail("the unit's data page changed during the restore; do not reset it, stop and look")
    subprocess.run([pyocd, "reset", "-t", args.target, "-f", str(args.frequency), *probe, *NO_UNLOCK])
    log(f"restored: the code reads back identical to the image ({lb_images.masked_sha256(after)[:12]}...) and the data page is unchanged")


# ─── dump ────────────────────────────────────────────────────────────────────
def with_target(args, fn, what: str = "flash", extra_options: dict | None = None):
    """Open an attach-only session (no halt, no reset, no unlock), run fn(target), close it. Failures that
    retrying cannot fix (no probe, pyocd missing) are raised as Fatal. Note that pyocd's Puya pack still runs its
    DebugCoreStart sequence on connect: it sets DHCSR.C_DEBUGEN, RCC_APBENR1.DBGEN and writes DBGMCU_CR (DBG_STOP) and
    the freeze registers. Pass extra_options to change that (see cmd_options)."""
    import lb_sync
    ns = argparse.Namespace(probe=args.probe, frequency=args.frequency, target=args.target,
                            extra_options=extra_options)
    try:
        with lb_sync.open_session(ns) as session:
            return fn(session.board.target)
    except lb_sync.SyncError as e:       # no probe, or pyocd not installed: nothing to wait for
        raise Fatal(f"could not read {what} over SWD: {e}")
    except Fail:
        raise
    except Exception as e:
        raise Fail(f"could not read {what} over SWD: {e}")


def read_flash_passes(args, size: int, passes: int = 1) -> list[bytes]:
    """`passes` reads of the flash in ONE session. Several reads in one session matter when the link only
    exists for a short window."""
    def reads(target):
        images = []
        for _ in range(passes):
            out = bytearray()
            for off in range(0, size, DUMP_CHUNK):
                out += bytes(target.read_memory_block8(FLASH_BASE + off, min(DUMP_CHUNK, size - off)))
            images.append(bytes(out))
        return images
    return with_target(args, reads, "flash")


def read_flash(args, size: int) -> bytes:
    """One pass over the flash in its own session."""
    return read_flash_passes(args, size, 1)[0]


def poll_until(attempt, timeout: float):
    """Call attempt() until it returns, retrying on Fail (about 85 ms per attempt when each one opens a session,
    against ~1 s when a shell loop starts Python each time). Meant for a unit that only answers SWD for a short
    window after being woken. Fatal errors, the timeout and Ctrl-C stop it."""
    import logging
    pyocd_log = logging.getLogger("pyocd")
    old_level, deadline = pyocd_log.level, time.monotonic() + timeout
    log(f"polling for the chip for up to {timeout:.0f} s: wake the unit now (slide switch). Ctrl-C to stop.")
    attempts, last = 0, "no answer"
    pyocd_log.setLevel(logging.CRITICAL)      # every failed attempt would otherwise print pyocd's error
    try:
        while True:
            attempts += 1
            try:
                result = attempt()
                log(f"connected on attempt {attempts}")
                return result
            except Fatal:
                raise
            except Fail as e:
                last = str(e)
            if time.monotonic() >= deadline:
                raise Fail(f"no usable read in {timeout:.0f} s ({attempts} attempts); last error: {last}")
            time.sleep(0.01)
    except KeyboardInterrupt:
        raise Fail(f"interrupted after {attempts} attempts; last error: {last}")
    finally:
        pyocd_log.setLevel(old_level)


def poll_flash(args, size: int, passes: int, timeout: float) -> list[bytes]:
    """Poll until the chip answers, then take all `passes` flash reads in that same session."""
    return poll_until(lambda: read_flash_passes(args, size, passes), timeout)


# ─── options (read-only) ─────────────────────────────────────────────────────
# PY32F030 reference manual v1.3: 4.4 (option bytes at 0x1FFF0E80, each half-word stored with its one's
# complement), 4.8.6-8 (FLASH_OPTR/SDKR/WRPR at 0x40022020/24/2C), 28.9 (DBG block at 0x40015800).
OPTION_BASE = 0x1FFF0E80
OPTION_WORDS = {"user": 0x00, "sdk": 0x04, "word2": 0x08, "wrp": 0x0C}
FLASH_REGS = 0x4002_2000
FLASH_OPTR, FLASH_SDKR, FLASH_WRPR = FLASH_REGS + 0x20, FLASH_REGS + 0x24, FLASH_REGS + 0x2C
RCC_APBENR1 = 0x4002_103C           # bit 27 = DBGEN, the debug module clock enable (reset value 0)
DBGEN_BIT = 27
DBG_BASE = 0x4001_5800
DBG_IDCODE, DBG_CR, DBG_FZ1, DBG_FZ2 = DBG_BASE, DBG_BASE + 4, DBG_BASE + 8, DBG_BASE + 12


def read_options(target) -> dict[str, int]:
    """Every register the `options` command shows, as raw 32-bit words. Reads only; nothing is written."""
    raw = {name: target.read32(OPTION_BASE + off) for name, off in OPTION_WORDS.items()}
    raw.update(live_optr=target.read32(FLASH_OPTR), live_sdkr=target.read32(FLASH_SDKR),
               live_wrpr=target.read32(FLASH_WRPR), rcc_apbenr1=target.read32(RCC_APBENR1))
    if raw["rcc_apbenr1"] >> DBGEN_BIT & 1:      # the DBG block is only meaningful with its clock on
        raw.update(dbg_idcode=target.read32(DBG_IDCODE), dbg_cr=target.read32(DBG_CR),
                   dbg_fz1=target.read32(DBG_FZ1), dbg_fz2=target.read32(DBG_FZ2))
    return raw


def complement_ok(word: int) -> bool:
    """Option words keep the one's complement of the low half in the high half."""
    return (word >> 16) == (~word & 0xFFFF)


def decode_user_option(lo: int) -> dict:
    """The low 16 bits of the user option word / FLASH_OPTR (manual 4.8.6)."""
    return {
        "RDP": lo & 0xFF, "read_protected": (lo & 0xFF) != 0xAA,
        "BOR_EN": bool(lo >> 8 & 1), "BOR_LEV": lo >> 9 & 7,
        "IWDG": "software (starts only if the firmware starts it)" if lo >> 12 & 1 else "HARDWARE (runs from reset)",
        "WWDG": "software" if lo >> 13 & 1 else "HARDWARE (runs from reset)",
        "NRST": "GPIO (no reset pin)" if lo >> 14 & 1 else "reset input",
        "nBOOT1": lo >> 15 & 1,
    }


BOR_THRESHOLDS = ["1.8/1.7", "2.0/1.9", "2.2/2.1", "2.4/2.3", "2.6/2.5", "2.8/2.7", "3.0/2.9", "3.2/3.1"]


def format_options(raw: dict[str, int]) -> list[str]:
    out = ["option bytes (information flash at 0x%08X; low half is the setting, high half its complement):" % OPTION_BASE]
    for name, off in OPTION_WORDS.items():
        w = raw[name]
        ok = "ok" if complement_ok(w) else "COMPLEMENT MISMATCH"
        out.append(f"  0x{OPTION_BASE + off:08X} {name:5s} 0x{w:08X}  {ok if name in ('user', 'wrp') else ''}".rstrip())
    u = raw["user"]
    if not complement_ok(u):
        out.append("  user option word does not validate: the chip would load its defaults (read protection ON, "
                   "BOR off); decoding it anyway")
    d = decode_user_option(u & 0xFFFF)
    out += [f"  RDP 0x{d['RDP']:02X}: " + ("LEVEL 1, flash is read-protected" if d["read_protected"]
                                         else "level 0, no read protection"),
            f"  NRST: {d['NRST']}",
            f"  IWDG: {d['IWDG']}; WWDG: {d['WWDG']}",
            "  BOR: " + (f"on, rising/falling threshold {BOR_THRESHOLDS[d['BOR_LEV']]} V" if d["BOR_EN"] else "off"),
            f"  nBOOT1 bit: {d['nBOOT1']}",
            f"  write protect word 0x{raw['wrp']:08X}: "
            + ("none (all 16 sectors unprotected)" if (raw['wrp'] & 0xFFFF) == 0xFFFF
               else f"sector mask 0x{raw['wrp'] & 0xFFFF:04X} (0 = protected)")]
    live = {"optr": raw["live_optr"] & 0xFFFF, "from option bytes": u & 0xFFFF}
    out.append(f"live FLASH_OPTR 0x{raw['live_optr']:08X}" + ("  (matches the option bytes)" if live["optr"] == live["from option bytes"]
                                                             else "  (DIFFERS from the option bytes: a write is pending a reload)"))
    en = raw["rcc_apbenr1"]
    out.append(f"RCC_APBENR1 0x{en:08X}: DBGEN (bit 27) = {en >> DBGEN_BIT & 1}")
    if "dbg_cr" not in raw:
        out += ["  the debug clock is off, so DBGMCU was NOT read: it is not meaningful without it, and this command "
                "writes nothing (it will not switch the clock on).",
                "  (pyocd's Puya pack normally sets DBGEN and writes DBGMCU_CR = 2 itself on connect, which is why "
                "an ordinary session always reads DBG_STOP = 1.)"]
        return out
    cr, fz1 = raw["dbg_cr"], raw["dbg_fz1"]
    out += [f"DBGMCU at 0x{DBG_BASE:08X}: IDCODE 0x{raw['dbg_idcode']:08X}, CR 0x{cr:08X}, APB_FZ1 0x{fz1:08X}, "
            f"APB_FZ2 0x{raw['dbg_fz2']:08X}",
            f"  DBG_STOP (CR bit 1) = {cr >> 1 & 1}: " + ("SET: SWD should stay alive in stop mode (clocks keep running)"
                                                       if cr >> 1 & 1 else "clear: stop mode switches the debug clocks off, so SWD goes away in stop"),
            f"  DBG_IWDG_STOP (FZ1 bit 12) = {fz1 >> 12 & 1}, DBG_WWDG_STOP (bit 11) = {fz1 >> 11 & 1}",
            "  DBGMCU_CR/FZ1/FZ2 are cleared only by a power-on reset (not a system reset), so a set bit survives resets "
            "until the battery is disconnected."]
    return out


def cmd_options(args) -> None:
    # pyocd's Puya pack would otherwise run DebugCoreStart on connect, which writes DHCSR.C_DEBUGEN, DBGEN and
    # DBGMCU_CR = DBG_STOP: that would set the very bits this command is meant to report.
    quiet = {"pack.debug_sequences.disabled_sequences": "DebugCoreStart"}
    attempt = lambda: with_target(args, read_options, "the option bytes", quiet)      # noqa: E731
    raw = poll_until(attempt, args.timeout) if args.poll else attempt()
    for line in format_options(raw):
        log(line)


def cmd_dump(args) -> Path:
    size, passes = args.size, args.passes
    if passes < 1:
        raise Fail("--passes must be at least 1")
    if args.poll:
        images = poll_flash(args, size, passes, args.poll_timeout)
    else:
        images = [read_flash(args, size) for _ in range(passes)]
    first = images[0]
    if any(img != first for img in images[1:]):
        raise Fail("two reads of the flash differ: unstable SWD link (check wiring, lower --frequency); "
                   "nothing saved")
    if len(set(first)) == 1:
        raise Fail(f"flash reads as all 0x{first[0]:02X}: the chip is blank, read-protected or the read failed; "
                   "nothing saved. This is NOT a usable backup")
    digest = hashlib.sha256(first).hexdigest()
    if args.output:
        out = Path(args.output)
    else:
        DUMP_DIR.mkdir(exist_ok=True)
        out = DUMP_DIR / f"dump_{time.strftime('%Y%m%dT%H%M%S')}_{digest[:12]}{'' if passes > 1 else '_unverified'}.bin"
    if out.exists():
        raise Fail(f"{out} already exists; refusing to overwrite a backup")
    out.write_bytes(first)
    if passes > 1:
        log(f"dumped {size} bytes from 0x{FLASH_BASE:08x}, {passes} identical reads, sha256 {digest}")
    else:
        log(f"dumped {size} bytes from 0x{FLASH_BASE:08x}, ONE read only (not cross-checked), sha256 {digest}")
        log("Dump again later and compare the sha256 values before trusting this as a backup.")
    log(f"saved {out}")
    log_classification(first)
    log("Copy it somewhere durable before this machine goes away (a sandbox's files are lost when it exits).")
    return out


def log_classification(data: bytes) -> None:
    """Say which stock image / LED numbering this is. Never fails the dump: the backup is already saved."""
    try:
        for line in lb_images.describe(lb_images.classify(data)):
            log(line)
    except Exception as e:      # a classifier bug must not hide a good backup
        log(f"(could not classify the image: {e})")


def cmd_classify(args) -> None:
    """Classify existing dump files; needs no probe."""
    for name in args.files:
        p = Path(name)
        if not p.is_file():
            raise Fail(f"no such file: {p}")
        log(f"{p}:")
        log_classification(p.read_bytes())


# ─── watch ───────────────────────────────────────────────────────────────────
WATCH_GAP_FAILS = 5        # consecutive failed attempts (~6 ms) that end an "answering" window
DPIDR_CORTEX_M0P = 0x0BB11477


def raw_attempt(probe) -> int:
    """One SWD line reset + JTAG-to-SWD switch + DP IDR read. Returns the DPIDR; raises when nothing ACKs."""
    probe.swj_sequence(51, 0xFFFFFFFFFFFFFF)
    probe.swj_sequence(16, 0xE79E)
    probe.swj_sequence(51, 0xFFFFFFFFFFFFFF)
    probe.swj_sequence(8, 0x00)
    return probe.read_dp(0, now=True)


def valid_dpidr(v: int) -> bool:
    """A real DPIDR has bit 0 set; an all-ones read is a floating line, not a chip."""
    return bool(v & 1) and v != 0xFFFFFFFF


def run_watch(probe, timeout: float, clock=time.monotonic, report=log) -> list[dict]:
    """Poll the probe until `timeout` or Ctrl-C. Returns one dict per window in which the chip answered."""
    start = clock()
    windows, cur, fails, attempts, last_note = [], None, 0, 0, start

    def close(w):
        w["ms"] = (w["last"] - w["first"]) * 1000
        windows.append(w)
        report(f"  window {len(windows)}: answered from +{w['first'] - start:.3f} s for {w['ms']:.0f} ms "
               f"({w['reads']} reads), DPIDR 0x{w['dpidr']:08X}")
    try:
        while clock() - start < timeout:
            attempts += 1
            try:
                v = raw_attempt(probe)
                ok = valid_dpidr(v)
            except Exception:
                ok = False
            now = clock()
            if ok:
                fails = 0
                if cur is None:
                    cur = {"first": now, "last": now, "reads": 0, "dpidr": v}
                    report(f"  chip answered at +{now - start:.3f} s, DPIDR 0x{v:08X}")
                cur["last"], cur["reads"] = now, cur["reads"] + 1
            else:
                fails += 1
                if cur is not None and fails >= WATCH_GAP_FAILS:
                    close(cur)
                    cur = None
            if cur is None and now - last_note >= 10:
                report(f"  still no answer ({attempts} attempts, {now - start:.0f} s)")
                last_note = now
    except KeyboardInterrupt:
        report("interrupted")
    if cur is not None:
        close(cur)
    report(f"{attempts} attempts in {clock() - start:.1f} s, {len(windows)} window(s)"
           + (f", longest {max(w['ms'] for w in windows):.0f} ms" if windows else ""))
    return windows


def open_raw_probe(args):
    """The Pico (or the one named by --probe), opened for raw SWD access only: no target, no unlock."""
    try:
        from pyocd.core.helpers import ConnectHelper
        from pyocd.core.session import Session
        from pyocd.probe.debug_probe import DebugProbe
    except ImportError:
        raise Fatal("pyocd is not installed: pip install pyocd")
    probes = ConnectHelper.get_all_connected_probes(blocking=False)
    if args.probe:
        probes = [p for p in probes if p.unique_id == args.probe]
    if not probes:
        raise Fatal("no debug probe found (pyocd list shows what is connected)")
    probe = probes[0]
    Session(probe, options={"frequency": args.frequency, "target_override": args.target})   # pyocd needs one
    probe.open()
    probe.connect(DebugProbe.Protocol.SWD)
    probe.set_clock(args.frequency)
    return probe


def cmd_watch(args) -> None:
    import logging
    pyocd_log = logging.getLogger("pyocd")
    old_level = pyocd_log.level
    pyocd_log.setLevel(logging.CRITICAL)      # each failed attempt would otherwise print pyocd's error
    probe = open_raw_probe(args)
    log(f"watching the SWD port of probe {probe.unique_id} for up to {args.timeout:.0f} s at "
        f"{args.frequency // 1000} kHz: wake the unit now (slide switch or charger). Ctrl-C to stop.")
    try:
        windows = run_watch(probe, args.timeout)
    finally:
        pyocd_log.setLevel(old_level)
        try:
            probe.disconnect()
            probe.close()
        except Exception:
            pass
    if not windows:
        raise Fail("the chip never answered")
    odd = {w["dpidr"] for w in windows} - {DPIDR_CORTEX_M0P}
    if odd:
        log("note: expected DPIDR 0x%08X for a Cortex-M0+; saw %s" % (DPIDR_CORTEX_M0P, sorted(hex(x) for x in odd)))


def main() -> int:
    global SKETCH_DIR
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fqbn", default=DEFAULT_FQBN, help=f"arduino-cli board (default {DEFAULT_FQBN})")
    ap.add_argument("--sketch", default=SKETCH_DIR.name, metavar="NAME",
                    help=f"sketch under firmware/ to check, build and flash (default {SKETCH_DIR.name}; "
                         "others: lb_scan, lb_sweep, the LED-mapping probes)")
    ap.add_argument("--target", "-t", default=DEFAULT_TARGET)
    ap.add_argument("--probe", "-u", help="debug probe unique id")
    ap.add_argument("--frequency", "-f", type=int, default=DEFAULT_FREQ)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check", help="source safety check only")
    model_default = lb_catalog.MODELS[0].name
    model_help = (f"board model to build for (default {model_default}; known: "
                  f"{', '.join(m.name for m in lb_catalog.MODELS)}); sets the id the unit reports")
    bp = sub.add_parser("build", help="check, compile, check binary")
    bp.add_argument("--model", default=model_default, choices=[m.name for m in lb_catalog.MODELS], help=model_help)
    wp = sub.add_parser("watch", help="poll the SWD port and report when/for how long the chip answers")
    wp.add_argument("--timeout", type=float, default=60.0, metavar="SECONDS", help="stop after this long (default 60)")
    op = sub.add_parser("options", help="read the option bytes and DBGMCU registers (read-only)")
    op.add_argument("--poll", action="store_true", help="keep retrying until the chip answers (a sleeping unit)")
    op.add_argument("--timeout", type=float, default=120.0, metavar="SECONDS", help="with --poll: give up after this long")
    lp = sub.add_parser("set-layout", help="store the unit's LED layout in its flash config sector (see docs/hardware/revisions.md)")
    lp.add_argument("layout", metavar="LAYOUT", help="one of: " + ", ".join(lb_catalog.LAYOUT_BY_NAME))
    lp.add_argument("--yes", action="store_true", help="don't prompt")
    lp.add_argument("--wait", type=float, nargs="?", const=120.0, default=0.0, metavar="SECONDS",
                    help="poll for the chip first (a sleeping unit)")
    rp = sub.add_parser("restore", help="put a recognised stock image back (code only; the unit's own data page is kept) and verify")
    rp.add_argument("image", help="a full 65536-byte dump of a stock unit with the same image (see `classify`)")
    rp.add_argument("--dry-run", action="store_true", help="only read the unit and say how it differs from the image")
    rp.add_argument("--yes", action="store_true", help="don't prompt")
    rp.add_argument("--wait", type=float, nargs="?", const=120.0, default=0.0, metavar="SECONDS",
                    help="poll for the chip first (a sleeping unit)")
    rp.add_argument("--verify-wait", type=float, default=180.0, metavar="SECONDS",
                    help="after writing, poll this long for the unit to answer so the read-back can verify it (default 180)")
    cp = sub.add_parser("classify", help="say which stock image / LED numbering a saved dump is (no probe needed)")
    cp.add_argument("files", nargs="+", metavar="FILE")
    dp = sub.add_parser("dump", help="read the flash twice, compare, save a backup (and say which LED numbering it is)")
    dp.add_argument("--output", "-o", help="file to write (default backups/dump_<time>_<sha>.bin; never overwritten)")
    dp.add_argument("--size", type=lambda s: int(s, 0), default=FLASH_SIZE,
                    help=f"bytes to read from 0x{FLASH_BASE:08x} (default {FLASH_SIZE})")
    dp.add_argument("--passes", type=int, default=2,
                    help="reads to take and compare (default 2). 1 is for a short SWD window: the file is named "
                         "*_unverified.bin; confirm it with a second dump")
    dp.add_argument("--poll", action="store_true",
                    help="keep retrying the connection in this process (about 12 attempts/s) until the chip "
                         "answers, then read at once. For a unit that only answers SWD briefly after waking")
    dp.add_argument("--poll-timeout", "--timeout", type=float, default=120.0, metavar="SECONDS",
                    help="give up after this long with --poll (default 120)")
    fp = sub.add_parser("flash", help="check, build, flash, verify reconnect")
    fp.add_argument("--model", default=model_default, choices=[m.name for m in lb_catalog.MODELS], help=model_help)
    fp.add_argument("--canary", action="store_true", help="this unit is a canary (recoverable without opening)")
    fp.add_argument("--yes", action="store_true", help="don't prompt before flashing a sealed unit")
    fp.add_argument("--bin", help="flash an existing .bin instead of building")
    fp.add_argument("--wait", nargs="?", type=float, const=120.0, default=0.0, metavar="SECONDS",
                    help="before flashing, poll until the chip answers SWD (wake the unit now), then flash at once; "
                         "give up after SECONDS (default 120 when the flag has no value)")
    args = ap.parse_args()
    SKETCH_DIR = ROOT / "firmware" / args.sketch
    if args.sketch != Path(args.sketch).name or not (SKETCH_DIR / f"{args.sketch}.ino").is_file():
        ap.error(f"no sketch firmware/{args.sketch}/{args.sketch}.ino")
    try:
        {"check": cmd_check, "build": cmd_build, "watch": cmd_watch, "options": cmd_options, "dump": cmd_dump, "flash": cmd_flash, "classify": cmd_classify,
         "set-layout": cmd_set_layout, "restore": cmd_restore}[args.cmd](args)
    except Fail as e:
        log(f"error: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
