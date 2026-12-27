---
type: Procedure
title: "LED mapping probes: lb_scan and lb_sweep"
description: "Three canary-only firmwares that find which frame byte lights which LED and whether our approximate LED positions hold on the glass: how to build, flash, film and read them."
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
  - id: lb-hash
    resource: https://github.com/studcavity/Vape-Hacks/blob/main/lightning_bugs/firmware/lb_hash/lb_hash.ino
    title: lb_hash.ino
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
flashes at 2 Hz meanwhile and glows dim while held), no pin changes beyond the display pins, the slide switch and USB sense, and the [low-battery policy](../lightning-bugs/power-policy.md) applies as in
the show (from version 0.1.1): below 3.71 V the display goes dark and after the 60 s window the unit sleeps in STOP, unreachable over SWD until the
slide switch or USB wakes it. With a healthy battery they never sleep.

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

## `lb_hash`: map a whole pane from a handful of photos

Mapping the left (50 to 104, 55 bytes) and right (105 to 143, 39 bytes) fields byte by byte is slow, and filming it is hard. `lb_hash` (sketch id 3, firmware 0.1.0) lights **subsets** of one pane per scene and shows the scene number on the top digits, so a few photos name every byte.[^lb-hash] The full method, the decode tool and the lessons are in [Mapping LEDs from photos](../lightning-bugs/mapping-leds-from-photos.md).

- **Scenes (8 per pane):** scene 0 lights the whole pane (the reference: finds every LED and aligns the photos). Scene *s* (1 to 7) lights byte *i* of the pane iff bit *s*-1 of its 7-bit code is set. Codes are the 63 even-weight values (weight 4 first, then 2, then 6), each byte its own, so about half the pane is lit per scene and **one misread bit is detected**, not silently wrong. `host/lb_hash.py` mirrors the codes; `tests/test_lb_probes.py` checks the sketch against it.
- **Switch:** the middle position (reads HIGH) plays the **left** pane; fully on (reads MID) plays the **right** pane; the other end is dark ([mode switch](../hardware/mode-switch.md)).
- **Labels:** left run 0 to 7, right run 10 to 17, on the top digit row. Each scene is held 10 s (the frame is resent every second) with a 0.3 s dark gap, and the 8 scenes repeat. Pane bytes are lit at `0x80`, not `0xFF`, so neighbouring LEDs bloom into each other less.
- **Reading the photos: by code, never by counting spots.** The mask over the LEDs can make one LED look like several spots (the owner saw this on most bytes in the `lb_scan` byte lap, 2026-12-20). Spots that light in exactly the same scenes are one byte. Report per byte both its **shape** (all its spots, with extent) and a **centroid**.
- **What the code cannot settle:** two neighbouring bytes that bleed into one spot show the OR of their codes, which parity does not always catch. The check is the count: the number of distinct valid codes found against the expected 55 or 39. Such spots are listed as ambiguous, not guessed. Bytes never seen (dead LEDs, hidden by the mask) are listed.
- **Photos:** handheld is fine; every photo should include the digits, and the reference scene gives each coded photo something to align against. Two shots per scene guard against blur.

[^lb-hash]: lb_hash.ino
