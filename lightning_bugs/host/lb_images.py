"""Classify a flash dump of a stock unit: which LED numbering (layout) does its firmware use, and is it an image we know?

Pure functions, no hardware. Used by `lb_flash.py dump` (right after the dump is verified) and `lb_flash.py classify FILE`.
The registry (layouts, signatures, known images) is in lb_catalog.py; the background is docs/hardware/revisions.md.

Two independent signals:
  * layout signature: a table byte-run that images with a given numbering contain (e.g. the halo ring), found anywhere
    in the dump. One match names the layout; none means "unknown image"; several means "ambiguous".
  * known image: sha256 of the dump with the per-unit data page (0xF000 and up, a counter the stock firmware writes)
    blanked, looked up in KNOWN_IMAGES. This recognises "the same stock image as unit X" even when counters differ.
A signature match alone is a strong hint, not proof: `lb_scan`/`lb_sweep` on the unit confirms it after the flash.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

from lb_catalog import DATA_PAGE, KNOWN_IMAGES, LAYOUT_IDS, LAYOUTS

FLASH_SIZE = 65536          # PY32F030x8 main flash; a full dump is exactly this long


def masked_sha256(data: bytes) -> str:
    """sha256 of the image with everything from the data page on blanked to 0xFF."""
    return hashlib.sha256(data[:DATA_PAGE] + b"\xff" * max(0, len(data) - DATA_PAGE)).hexdigest()


@dataclass
class Classification:
    size: int
    masked_sha: str
    layouts: list[str] = field(default_factory=list)       # names of layouts whose signature was found
    signature_offsets: dict[str, list[int]] = field(default_factory=dict)
    known_image: str | None = None                         # description, if the masked sha is registered
    known_layout: str | None = None
    notes: list[str] = field(default_factory=list)

    @property
    def layout(self) -> str | None:
        """The layout name when the evidence agrees on exactly one, else None."""
        found = set(self.layouts)
        if self.known_layout:
            found.add(self.known_layout)
        return next(iter(found)) if len(found) == 1 else None


def _offsets(data: bytes, needle: bytes) -> list[int]:
    out, i = [], data.find(needle)
    while i != -1:
        out.append(i)
        i = data.find(needle, i + 1)
    return out


def classify(data: bytes) -> Classification:
    c = Classification(size=len(data), masked_sha=masked_sha256(data))
    if len(data) != FLASH_SIZE:
        c.notes.append(f"dump is {len(data)} bytes, not the full {FLASH_SIZE}: classification is less reliable")
    for lay in LAYOUTS:
        offs = _offsets(data, lay.signature)
        if offs:
            c.layouts.append(lay.name)
            c.signature_offsets[lay.name] = offs
    hit = KNOWN_IMAGES.get(c.masked_sha)
    if hit:
        c.known_layout, c.known_image = LAYOUT_IDS[hit[0]], hit[1]
        if c.layouts and c.layouts != [c.known_layout]:
            c.notes.append(f"known image says layout {c.known_layout} but the table signatures say {', '.join(c.layouts)}")
    return c


def describe(c: Classification) -> list[str]:
    """Human-readable lines for the CLI."""
    lines = []
    if c.layout:
        how = []
        if c.known_image:
            how.append(f"known image: {c.known_image}")
        if c.layouts:
            how.append("table signature at " + ", ".join(f"0x{o:04X}" for o in c.signature_offsets[c.layouts[0]]))
        lines.append(f"stock image: LED layout '{c.layout}' ({'; '.join(how)})")
        lines.append(f"  use `lb_sync.py ... --layout {c.layout}`; confirm on the unit with lb_scan/lb_sweep after the first flash")
    elif len(c.layouts) > 1:
        lines.append(f"stock image: AMBIGUOUS, contains the table signatures of layouts {', '.join(c.layouts)}")
    else:
        lines.append("stock image: UNKNOWN (no known LED table found, not a registered image)")
        lines.append("  a new hardware revision, or a damaged dump. Keep the dump; run lb_scan/lb_sweep after flashing to find its layout,")
        lines.append("  then register it (docs/hardware/revisions.md, KNOWN_IMAGES and LAYOUTS in host/lb_catalog.py)")
    lines.append(f"  image sha256 with the data page (0x{DATA_PAGE:04X}+) blanked: {c.masked_sha}")
    lines.extend(f"  note: {n}" for n in c.notes)
    return lines
