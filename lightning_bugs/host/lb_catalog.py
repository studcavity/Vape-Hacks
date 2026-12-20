"""
lb_catalog.py — the project's actual compatibility data, expressed with lb_compat.

To record a change, add to this file only:

  * a new wire-format minor that appends words      -> a FormatSpec in FORMATS (+ the struct in lb_sync.h)
  * a field whose meaning changed in firmware X.Y.Z -> a new, newer Variant on the feature that reads it
    (keep the old variant: units still running older firmware need it)
  * a new hardware model                            -> a Model in MODELS built from Traits; a marker
                                                       Trait + a Variant requiring HasTrait(...) only
                                                       where it computes something differently
  * a new way of reaching units                     -> a Transport in TRANSPORTS (and the traits of
                                                       the models reachable over it)
  * a command that needs something new              -> its entry in COMMANDS

Nothing is released yet (no unit has been flashed), so format 4.0 may still be amended; once a
unit has been flashed with a format, change it only by adding a minor.

Decoders take a Block (see lb_sync.py) and return plain data; they must not touch hardware, so
the same decoding works on a block that arrived by any transport.
"""
from __future__ import annotations

from dataclasses import dataclass

from lb_compat import (Access, Catalog, CommandNeeds, Feature, Fields, Firmware, FormatSpec, Formats, Model,
                       Trait, Transport, Variant)

U32 = 1 << 32


# ─── Sketches ────────────────────────────────────────────────────────────────
# Every firmware under firmware/ that includes lb_sync.h reports which sketch it is in bits 8..15 of the
# header word fw_flags (LB_SKETCH_ID), and its own version in fw_version. An id is never reused. Sketch 0 is
# what every unit reports that was built before the field existed, so it must stay the light show.
# docs/lightning-bugs/sketch-ids.md lists the same table; tests/test_lb_sketches.py checks the two, the
# firmware directories and each sketch's #define LB_SKETCH_ID against this list.
@dataclass(frozen=True)
class Sketch:
    id: int
    name: str            # the directory under firmware/ (and the sketch's .ino name)
    what: str


SKETCHES = [
    Sketch(0, "lightning_bugs", "the synchronized light show (default; also what pre-field builds report)"),
    Sketch(1, "lb_scan", "LED probe: which LED does frame byte N (and bit B) light"),
    Sketch(2, "lb_sweep", "LED probe: spatial sweeps under two byte-mapping hypotheses"),
    Sketch(3, "lb_hash", "LED probe: binary-coded subsets of one pane, photographed to map many LEDs at once"),
]
SKETCH_NAMES = {s.id: s.name for s in SKETCHES}


# ─── LED layouts (hardware / stock-firmware revisions) ───────────────────────
# Stock images number the LEDs differently (docs/hardware/revisions.md). A layout is one such numbering; the host writes
# its id into show_cfg bits 24..31 (--layout) and the firmware picks its LED tables from LAYOUTS in lightning_bugs.ino.
# `signature` is a byte run that images with this numbering contain as a table, which is how a flash dump is classified
# (lb_images.py). tests/test_lb_layouts.py checks ids, names and signatures against the firmware and the docs.
# To add one: firmware table, a row here, the docs page, `lb_scan`/`lb_sweep` on a unit to confirm it.
@dataclass(frozen=True)
class Layout:
    id: int
    name: str
    what: str
    signature: bytes          # a table that images with this numbering contain


LAYOUTS = [
    Layout(0, "sketch", "the third-party Pulse X sketch's numbering (canary; 14-LED ring, X logo, positions known)",
           bytes([30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 56, 57, 58, 59])),
    Layout(1, "pnb", "pink&blue's numbering (pnb_map.h; stock image is upstream's Jam image; 12-LED ring, 4-stroke X, no positions yet)",
           bytes([33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 48, 47, 46])),
]
LAYOUT_IDS = {l.id: l.name for l in LAYOUTS}
LAYOUT_BY_NAME = {l.name: l.id for l in LAYOUTS}

# Stock images we have seen. Key: sha256 of the dump with the per-unit data page (0xF000 and up) blanked to 0xFF
# (lb_images.masked_sha256). Value: (layout id, where it was seen).
DATA_PAGE = 0xF000

# The per-unit config record (lb_config.h): where it lives in flash and what it looks like. The firmware image must end
# below CONFIG_ADDR (lb_flash.py checks).
CONFIG_ADDR = 0x0800_E000
CONFIG_MAGIC = 0x594C424C          # bytes 4C 42 4C 59, "LBLY"


def config_record(layout_id: int) -> bytes:
    """The 16 bytes `lb_flash.py set-layout` writes at CONFIG_ADDR."""
    import struct
    return struct.pack("<IIII", CONFIG_MAGIC, layout_id, ~layout_id & 0xFFFFFFFF, 0)
KNOWN_IMAGES = {
    "c71b0e3dbe9738a7957daed0dfbe5e94abeb299a8b33b1c1df097dd23ba2acaf":
        (1, "upstream's Jam image (the upstream backup_flash.bin; pink&blue)"),
    "aff8d5a694cab3ac0e764f176485a4e6ad177315cccf93149489569cb09d1900":
        (0, "stock image B (Blackberry Blueberry, Strawberry B-Burst)"),
}
NO_TEMP = -(1 << 31)                     # LB_NO_TEMP in lb_sync.h


def s32(v: int) -> int:
    v &= 0xFFFFFFFF
    return v - U32 if v & 0x80000000 else v


# ─── Wire formats ever released ──────────────────────────────────────────────
HEADER_FIELDS = ("magic0", "magic1", "format", "block_words", "fw_version", "fw_build", "fw_flags", "tick_addr")

FORMATS = Formats([
    # Formats 1-3 predate the fixed header: recognised so `info` can name them, never read.
    FormatSpec(1, 0, legacy=True, note="before version reporting"),
    FormatSpec(2, 0, legacy=True, note="before version reporting"),
    FormatSpec(3, 0, legacy=True, note="before version reporting"),
    FormatSpec(4, 0, note="fixed 8-word header, sync, identity, temperature, battery, model id", adds=HEADER_FIELDS + (
        "seq", "ack_seq", "hold",
        "anchor_tick", "anchor_us_lo", "anchor_us_hi", "corr_ppb",
        "epoch_us_lo", "epoch_us_hi", "period_us",
        "uid0", "uid1", "uid2", "uid3",
        "temp_cdeg", "temp_min_cdeg", "temp_max_cdeg", "temp_sum_cdeg", "temp_n",
        "temp_raw", "vref_raw", "stats_tick",
        "batt_mv", "power_state", "wake_count",
        "model_id", "show_cfg",
    )),
    # Next minor goes here, e.g.:  FormatSpec(4, 1, adds=("model_id",), note="board model word"),
])


# ─── Decoders ────────────────────────────────────────────────────────────────
def decode_temperature_v1(blk) -> dict | None:
    """Die temperature stats in degC, from the factory two-point calibration (firmware 0.4.0+)."""
    t = s32(blk.temp_cdeg)
    if t == NO_TEMP:
        return None
    n = blk.temp_n
    out = {"now_c": t / 100, "n": n, "raw": blk.temp_raw, "vref_raw": blk.vref_raw}
    if n:
        out.update(min_c=s32(blk.temp_min_cdeg) / 100, max_c=s32(blk.temp_max_cdeg) / 100,
                   mean_c=s32(blk.temp_sum_cdeg) / n / 100)
    return out


def decode_power_v1(blk) -> dict:
    return {"mv": blk.batt_mv or None, "low": bool(blk.power_state & 1),
            "usb": bool(blk.power_state & 2), "wakes": blk.wake_count}


EFFECT_NAMES = {"comet": 0, "chaser": 1, "wipe": 2}          # index into EFFECTS[] in lightning_bugs.ino


def decode_show_v1(blk) -> dict:
    """What the unit plays: effect id (and name), this unit's slot, and how many units share the show."""
    w = blk.show_cfg
    effect = w & 0xFF
    name = next((n for n, i in EFFECT_NAMES.items() if i == effect), None)
    return {"effect": effect, "name": name, "slot": (w >> 8) & 0xFF, "nslots": (w >> 16) & 0xFF}


def decode_layout_v1(blk) -> dict:
    """Which LED numbering the firmware uses for this unit (show_cfg bits 24..31; firmware 0.6.0+)."""
    i = (blk.show_cfg >> 24) & 0xFF
    return {"id": i, "name": LAYOUT_IDS.get(i)}


def encode_show(effect: int, slot: int, nslots: int, layout: int = 0) -> int:
    return effect | (slot << 8) | (nslots << 16) | (layout << 24)


def decode_identity_v1(blk) -> bytes:
    return b"".join(getattr(blk, f"uid{i}").to_bytes(4, "little") for i in range(4))


# ─── Features ────────────────────────────────────────────────────────────────
FIRST_FW = (0, 4, 0)       # the firmware that introduced format 4.0

FEATURES = [
    Feature("clock_sync", doc="read/write the anchor, rate correction and beat grid", variants=(
        Variant("v1", Fields("tick_addr", "seq", "ack_seq", "anchor_tick", "anchor_us_lo", "anchor_us_hi",
                             "corr_ppb", "epoch_us_lo", "epoch_us_hi", "period_us")),)),
    Feature("hold", doc="keep the unit in its boot guard", variants=(Variant("v1", Fields("hold")),)),
    Feature("identity", doc="chip UID", variants=(
        Variant("v1", Fields("uid0", "uid1", "uid2", "uid3"), decode_identity_v1),)),
    Feature("show", doc="which effect the unit plays and its slot in a row of units", variants=(
        Variant("v1", Fields("show_cfg"), decode_show_v1),)),
    Feature("layout", doc="which LED numbering the unit uses", variants=(
        Variant("v1", Fields("show_cfg") & Firmware(min=(0, 6, 0)), decode_layout_v1),)),
    # A recomputed temperature would be added in FRONT as, say,
    #   Variant("v2", Fields(...) & Firmware(min=(0, 6, 0)), decode_temperature_v2),
    # and a board with a different sensor gets a marker Trait plus a variant requiring HasTrait(...).
    # A board with no sensor needs nothing here: its Model simply lacks the "die-temp" trait.
    Feature("temperature", doc="die temperature since the last adopted sync", variants=(
        Variant("v1", Fields("temp_cdeg", "temp_min_cdeg", "temp_max_cdeg", "temp_sum_cdeg", "temp_n",
                             "temp_raw", "vref_raw") & Firmware(min=FIRST_FW), decode_temperature_v1),)),
    Feature("power", doc="battery voltage, low-battery latch, USB, wake count", variants=(
        Variant("v1", Fields("batt_mv", "power_state", "wake_count") & Firmware(min=FIRST_FW),
                decode_power_v1),)),
]

FEATURES.append(Feature("writable", doc="the connection can write to the unit (SWD can; a read-only link cannot)",
                        variants=(Variant("v1", Access("write")),), hardware=False))

# ─── Commands ────────────────────────────────────────────────────────────────
# `Access` is about the connection (can we write?), the rest about the unit. `optional` features
# degrade: the command runs and says what it could not record.
COMMANDS = {
    "info":    CommandNeeds(),
    "status":  CommandNeeds(required=("clock_sync",), optional=("identity", "temperature", "power", "show", "layout")),
    "sync":    CommandNeeds(required=("clock_sync", "writable"), optional=("identity", "temperature", "power", "show", "layout")),
    "resync":  CommandNeeds(required=("clock_sync", "writable"), optional=("identity", "temperature", "power", "show", "layout")),
    "hold":    CommandNeeds(required=("hold", "writable")),
    "release": CommandNeeds(required=("hold", "writable")),
}


# ─── Transports ──────────────────────────────────────────────────────────────
# Add one per way of reaching a unit; `access` is what it allows. A model lists the transports it
# can be reached over (via traits), so a board without, say, a radio is refused a radio link.
TRANSPORTS = [
    Transport("swd", access=("read", "write")),
]

# ─── Models ──────────────────────────────────────────────────────────────────
# A model is an id (what the firmware reports in `model_id`, set with -DLB_MODEL_ID) plus traits.
# A trait is what the hardware can provide (feature names) and the transports that reach it.
# The chip: RAM size, and the most stack the firmware may use on it. 768 B is the stack the linker
# reserves in every build (_Min_Stack_Size in the core's ldscript), so it cannot be crowded out by
# statics; tools/lb_stack.py checks the firmware's worst-case chain against it, and its tests check
# this number against the linker's. A model with less RAM gets its own chip trait.
PY32F030X8 = Trait("py32f030x8", ram_bytes=8 * 1024, max_stack_bytes=768)
CORE = Trait("core", capabilities=("clock_sync", "hold", "identity", "show", "layout"), transports=("swd",))
DIE_TEMP = Trait("die-temp", capabilities=("temperature",))
BATTERY_SENSE = Trait("battery-sense", capabilities=("power",))

PULSEX = Model(0, "pulsex", (PY32F030X8, CORE, DIE_TEMP, BATTERY_SENSE))
MODELS = [
    PULSEX,                       # the first model is lb_flash.py build/flash --model's default
    # A new board is one line, composed from what it shares with the others, e.g.
    #   PULSEX.derive(1, "pulsex-lite", drop=("die-temp",)),                 # same, but no temperature
    #   PULSEX.derive(2, "pulsex-radio", add=(Trait("radio", transports=("radio",)),)),   # + a radio link
    # A board that converts a reading differently gets a marker trait (Trait("temp-cal-b")) and the
    # feature gets a Variant requiring HasTrait("temp-cal-b") with its own decoder.
]
DEFAULT_MODEL = MODELS[0].id       # what a format without a model word means (and lb_flash's default --model)

CATALOG = Catalog(FORMATS, FEATURES, COMMANDS, MODELS, TRANSPORTS, default_model=DEFAULT_MODEL)
