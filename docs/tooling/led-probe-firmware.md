---
type: Procedure
title: "LED mapping probes: lb_scan and lb_sweep"
description: "Two canary-only firmwares that find which frame byte lights which LED and whether our approximate LED positions hold on the glass: how to build, flash, film and read them."
tags: [tooling, firmware, leds, layout, canary]
generated: { by: "claude-code/claude-sonnet-5-5", at: "2026-12-19T00:00:00Z" }
status: draft
sources:
  - id: lb-scan
    resource: https://github.com/studcavity/Vape-Hacks/blob/main/lightning_bugs/firmware/lb_scan/lb_scan.ino
    title: lb_scan.ino
  - id: lb-sweep
    resource: https://github.com/studcavity/Vape-Hacks/blob/main/lightning_bugs/firmware/lb_sweep/lb_sweep.ino
    title: lb_sweep.ino
  - id: probe-common
    resource: https://github.com/studcavity/Vape-Hacks/blob/main/lightning_bugs/firmware/lb_probe_common/lb_probe_common.h
    title: lb_probe_common.h
---

`status: draft`. Both firmwares compile, pass the `lb_flash.py` source and binary safety checks, and are tested natively
under a simulated clock (`lightning_bugs/tests/test_lb_probes.py`). **`lb_scan` has run on the canary** (2026-12-19): the byte lap
lights one LED per byte and the bit lap shows one LED at rising brightness, so a byte is one LED and its value is its brightness.
`lb_sweep` has run too: its HIGH band (S, the third-party numbering) was coherent for every region and sweep, and the MID band (J, upstream's tables) is
the contrast. So the numbering on this unit is the third-party one; see [Pulse X display sketch](../display/pulsex-sketch-layout.md).

They settle the open question in [Pulse X display sketch](../display/pulsex-sketch-layout.md): upstream's byte map and a
third-party sketch's byte/bit map disagree, and our positions are only tied to the second.

| | `lb_scan` | `lb_sweep` |
|---|---|---|
| Question | Which LED does byte N (and bit B of it) light? | Do the positions and orders we think we know hold up? |
| HIGH band | Byte lap: each byte alone at `0xFF` | **S**: byte = sketch number, with our positions: region walk, bar sweeps, expanding ring |
| MID band | Bit lap: each byte alone, `0x01, 0x02 ... 0x80` | **J**: byte = upstream's tables (written for the Pulse X **Jam**; run this on a Jam to see whether they hold there): group walk, comets round the rings, bar fill, columns |
| LOW band | dark, idle | dark, idle |
| Sketch id, own version | 1, firmware 0.1.0 | 2, firmware 0.1.0 |

`lb_sync.py info` names the sketch (`firmware 0.1.0 (sketch lb_scan, build …)`); the ids and the versioning rule are in [sketch ids](../lightning-bugs/sketch-ids.md).

Which switch position gives which band (owner, 2026-12-20, every unit tested so far): the **middle** position reads HIGH, and **fully on** reads MID ([mode switch](../hardware/mode-switch.md)). Which end gives LOW was not reported.
No button is needed. The mode changes within about 25 ms of moving the switch, and every lap or sequence starts again from its beginning.

**Build and flash** (canary only; the unit must already be backed up with `dump`):[^probe-common]

```sh
python3 tools/lb_flash.py --sketch lb_scan  build          # safety scan of the sketch and its shared headers, compile, binary check
python3 tools/lb_flash.py --sketch lb_scan  flash --canary
python3 tools/lb_flash.py --sketch lb_sweep flash --canary
python3 tools/lb_flash.py flash --canary                    # put the light show back
```

Safety is the same as the light show: the 3 s boot guard runs first (`lb_sync.py hold` parks the chip for a reflash; the display
flashes at 2 Hz meanwhile and glows dim while held), no STOP or STANDBY, no pin changes beyond the display pins, and the low-battery policy still applies (below 3.60 V the
display goes dark and the unit idles awake until it is charged, so SWD stays reachable). While they run, the unit never sleeps, so leave it
on charge or finish within a few hours.

**Filming.** Every lap or sequence begins with three flashes of the whole display (all 144 bytes), so a recording can be lined up
with the schedule whatever the mapping turns out to be. Use a fixed phone on a stand, the room dim, the display filling the frame, and
keep the unit still between laps.

**`lb_scan` schedule** (times from the first flash; each frame send adds about 1.5 ms, so expect up to a second of drift by the end of the byte lap):[^lb-scan]

- Marker: three 150 ms flashes, then dark to 1.5 s.
- Per byte *n*: its number on the top digit row for 700 ms (bytes 0 to 15 are the top digits in every source, so this label can be trusted), 150 ms dark, the test, 150 ms dark.
- Byte lap: the test is byte *n* alone for 900 ms. Byte *n*'s test starts at `1.5 s + n * 1.9 s + 0.85 s`. A lap is 275 s.
- Bit lap: the test is eight 400 ms frames with 150 ms between, bit 0 to bit 7. Byte *n* starts at `1.5 s + n * 5.4 s + 0.85 s`. A lap is 13 minutes.

**What to record, per byte:** how many LEDs lit (none, one, several) and where, with a rough position. In the bit lap: whether the eight values
light eight different LEDs (bit-addressed, as the third-party sketch assumes), one LED at rising brightness (grayscale, as upstream assumes), or
nothing until the higher bits. A table of *our byte index to what lit* is the result; it replaces the guesses in
[LED frame layout](../display/led-frame-layout.md).

**`lb_sweep` schedule** (S 25.5 s, J 44 s, repeating; after the 1.5 s marker):[^lb-sweep]

- S: eight regions, 1.8 s each (1.5 s lit): top digits, bottom digits, X logo, bolt, halo ring, droplet, left field, right field; then a vertical bar left to right, a horizontal bar top to bottom, and a ring growing from the halo centre, 3 s each.
- J: ten groups, 1.8 s each: bytes 0 to 15, bytes 16 to 31, halo ring, halo centre, icons (32, 49), outer ring, bar groups, left column, right column, extra LEDs; then comets (outer ring 2 laps in 8 s, halo ring 2 laps in 3.9 s), the ten bar levels filling (6 s), and each column top to bottom (3 s each).

**How to read it.** The right hypothesis looks coherent: one tidy patch per region and clean lines for the sweeps (S), or a comet that
circles the X and a column that runs straight down its side (J). The wrong one looks like scatter. Under S, a few LEDs jumping out of an
otherwise straight bar are positions I misread (confidence B or C in the CSV); fix those rows. If neither is coherent, run `lb_scan` first and
build the byte table from it; `lb_sweep` is then for checking positions, not the mapping.

**Restoring.** `flash --canary` with no `--sketch` puts the light show back. If a flash goes wrong, the unit's earlier `dump` and the
boot-pin route in [SWD recovery plan](swd-recovery-plan.md) apply as for any build.

[^probe-common]: lb_probe_common.h
[^lb-scan]: lb_scan.ino
[^lb-sweep]: lb_sweep.ino
