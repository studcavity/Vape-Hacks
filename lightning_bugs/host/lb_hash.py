"""The binary codes lb_hash.ino lights, mirrored in Python (tests check the two agree), and what a decoder needs.

A pane's byte i is lit in scene s (1..7) iff bit s-1 of code(i) is set; scene 0 lights the whole pane. A photo set is
read by CODE: every spot with the same code is one byte (the mask over the LEDs can show one LED as several spots).
"""
BITS = 7
SCENES = BITS + 1
PANES = {"left": (50, 55, 0), "right": (105, 39, 10)}      # first byte, byte count, scene-number base (top digits)


def code(i: int) -> int:
    """The i-th code: even-weight 7-bit values, weight 4 first, then 2, then 6, each ascending (63 in all)."""
    out = [v for w in (4, 2, 6) for v in range(1, 1 << BITS) if bin(v).count("1") == w]
    return out[i]


def pane_codes(pane: str) -> dict:
    base, count, _ = PANES[pane]
    return {base + i: code(i) for i in range(count)}


def scene_bytes(pane: str, scene: int) -> set:
    """The pane's bytes lit in a scene."""
    codes = pane_codes(pane)
    return set(codes) if scene == 0 else {b for b, c in codes.items() if (c >> (scene - 1)) & 1}


def scene_number(pane: str, scene: int) -> int:
    """What the top digits show for a scene."""
    return PANES[pane][2] + scene


def lookup(pane: str) -> dict:
    """Pattern read from the photos (bit s-1 = lit in scene s) -> frame byte; None for a pattern that is no byte's code."""
    return {c: b for b, c in pane_codes(pane).items()}

