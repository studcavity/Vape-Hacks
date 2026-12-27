---
type: Procedure
title: "Mapping LEDs from photos with lb_hash"
description: "How to find which frame byte is which LED in a pane using binary-coded photo scenes: firmware, shooting protocol, the decode tool, quality checks, lessons learned, and how to repeat it on another unit or layout."
tags: [lightning-bugs, leds, mapping, photos, lb-hash, procedure]
generated: { by: "claude-code/claude-sonnet-5-5", at: "2026-12-27T00:00:00Z" }
sources:
  - id: lb-hash-ino
    resource: https://github.com/studcavity/Vape-Hacks/blob/main/lightning_bugs/firmware/lb_hash/lb_hash.ino
    title: lb_hash.ino (the probe firmware)
  - id: lb-hash-py
    resource: https://github.com/studcavity/Vape-Hacks/blob/main/lightning_bugs/host/lb_hash.py
    title: lb_hash.py (the codes, mirrored in Python)
  - id: decode-tool
    resource: https://github.com/studcavity/Vape-Hacks/blob/main/lightning_bugs/tools/lb_hash_decode.py
    title: lb_hash_decode.py (the photo decoder)
  - id: owner
    resource: conversation with the units' owner, 2026-12-20 to 2026-12-27
    title: Owner's photo runs, scene readings and observations on Peach Jam
---

**What this is for.** Frame bytes 50 to 143 are the left and right "fields" of the display: about 94 LEDs behind a mask that makes fine comets and constellations. Walking them one byte at a time (`lb_scan`) is slow, and filming it is hard. `lb_hash` lights a *different half of a pane in each of 8 scenes*, so 8 photos per pane name every byte. The result is, per byte, where its LED shows (a pixel position and the spots' shape) in a photo of the unit. First used on [Peach Jam](units/peach-jam.md) on 2026-12-20.[^owner]

## How it works

- **Codes.** Byte *i* of a pane has a 7-bit code. Scene 0 lights the whole pane (the **reference**). Scene *s* (1 to 7) lights byte *i* iff bit *s*-1 of its code is set. Codes are the 63 even-weight 7-bit values (weight 4, then 2, then 6, each ascending), nonzero and all different, so a lit/unlit pattern read from the photos names the byte, and **one misread bit is detected** (an odd-weight pattern is no code). `host/lb_hash.py` mirrors the firmware's `hashCode()`; a test keeps them equal.[^lb-hash-py] Capacity is 2^K - 1 codes for K scenes (63 for 6 bits... here 7 bits of which half have even weight, so 63 even codes: enough for the 55-byte left pane).
- **Panes and switch.** `lb_hash` (sketch id 3) plays the left pane (bytes 50 to 104, 55 bytes) with the slide switch in the **middle** position (pin reads HIGH) and the right pane (105 to 143, 39 bytes) with the switch **fully on** (pin reads MID). The other end is dark. See [mode switch](../hardware/mode-switch.md).[^lb-hash-ino]
- **Scene number on the digits.** The top digit row (bytes 0 to 15) shows the scene: left run 0 to 7, right run 10 to 17. Each scene holds 10 s (frame resent every second) with a 0.3 s dark gap, so one scene starts every ~10.3 s; the 8 scenes loop. Pane LEDs are lit at `0x80`, not `0xFF`, to reduce bloom.
- **Decode by CODE, never by counting spots.** The mask over the LEDs can show one LED as several spots (most bytes did on Peach Jam, owner's observation). Spots that light in exactly the same scenes are one byte; the tool reports each byte as a **shape** (all its spots, bounding box, convex hull) and a **centroid** (area-weighted).
- **Registration.** Handheld photos move, so each is registered to the reference: ORB features on the unit's body give an initial homography, then ECC on blurred spot maps refines it (falls back to "no move" if the ORB guess is degenerate). A coded photo shows a subset of the reference's spots, which is why the all-lit reference is the anchor.
- **Reading presence.** For each reference spot, its brightness in a scene photo (maximum in a 19 px window, absorbing registration error) divided by its brightness in the reference; above 0.5 means lit. Photos of the same scene are averaged. The 7 values give the spot's pattern, looked up in the pane's code table.

## Procedure for a new session

Everything below was done on a sealed Pulse X in a throwaway sandbox with a Pico debug probe; the units doc has the canary rules.

1. **Back up first.** `lb_flash.py dump --poll -o backups/NAME.bin` (see [revisions](../hardware/revisions.md)). Keep the dump outside the sandbox.
2. **Flash the probe.** `python3 lightning_bugs/tools/lb_flash.py --sketch lb_hash flash --canary --yes --wait 30`. `--canary` is the owner's declaration that the unit is recoverable (a sealed unit is otherwise only flashed with a build already canary-tested); do it only with the owner's say-so. The probe never sleeps, so keep the unit on charge. The stored layout record at `0x0800E000` is not touched (the probe is only 16 KB).
3. **Shoot.** Per pane, one photo of every scene 0 to 7 (more is better: two per scene guards against blur), plus the reference. What worked and what to improve:
   - Fill the frame with the glass of the pane being mapped, **braced** (a stack of books beats a hand), the **same distance and angle** for the whole set, dim room, exposure and focus locked if the phone allows. The Peach Jam set was handheld at varied distances and angles: right-pane photos were 4000x3000 with the glass about 1000x2000 px, and the right pane decoded noticeably worse than the left.
   - The scene digits are **not legible** in oblique photos (a blown-out blue cluster at the glass edge). **Read the scene number off the display while shooting and write it down per photo**; do not rely on the photo. The shutter timestamps help: a new scene starts about every 10.3 s.
   - The two panes need two different views (the display wraps around the body): switch position decides which pane plays.
4. **Get the photos into the sandbox.** The sandbox cannot see the host. Options: `incus file push -r ./photos sharp-pascal/tmp/` on the host (the container name is in the sandbox's CLAUDE.md), or a download link fetched with `curl`. Photos stay **outside the repo** (they are 2 MB each); the owner keeps the originals. The photos are EXIF-rotated; the tool applies the rotation.
5. **Write the scene map**: a JSON file of `{"photo file name": scene 0..7}` per pane. An unsure photo should be left out (the tool checks same-scene agreement and warns).
6. **Choose the ROI**: the glass, `x0,y0,x1,y1` in the upright photo, wide enough for the glass in every photo but excluding background (monitors and the like produce bright spots) and the digits where possible. Peach Jam: left `950,1550,1900,3200`, right `700,1900,1900,3600` (4000x3000 photos taken in portrait, 3000 wide after rotation).
7. **Run the decoder**:

   ```sh
   source lightning_bugs/.venv/bin/activate      # numpy, opencv-python-headless, pillow come from requirements-dev.txt
   python3 lightning_bugs/tools/lb_hash_decode.py left scenes_left.json /tmp/photos --roi 950,1550,1900,3200 --out /tmp/decode_left
   ```

   It takes minutes (ECC on 12 MP photos, run it in the background). It writes `decoded_<pane>.json` and `overlay_<pane>.jpg` (the reference photo with each decoded byte circled and numbered) and prints a summary.[^decode-tool]
8. **Put the show back.** Flash the canary-tested light show build from a detached checkout at its commit, because the sealed-unit gate wants the exact binary and the binary embeds the commit it was built from (see [units](../lightning-bugs/units.md)); then `lb_flash.py set-layout NAME` if the unit's layout record is gone.

## Reading the output

`decoded_<pane>.json`: `bytes` (per byte: `centroid`, `spots` with `x`, `y`, `area`, `bbox`, `hull`), `unresolved_spots` (spots whose pattern is no code: with the pattern and the bytes one bit away), `missing_bytes` (never seen), `photos` (per photo: scene, ECC correlation, ORB inliers), `summary`, `warnings`. Coordinates are pixels of the reference photo after rotation, full frame.

Quality checks to look at, with the Peach Jam values:

| Check | Meaning | Left | Right |
|---|---|---|---|
| `valid_fraction` vs `chance_fraction` | share of bright spots whose pattern is a valid code, against the chance a random pattern is | 71% (100 of 140) vs 43% | 47% (81 of 174) vs 31% |
| `bytes_found` of `bytes_expected` | bytes with at least one decoded spot | 31 of 55 | 19 of 39 |
| `same_scene_agreement` | repeat photos of one scene agree on this share of spots (should be above ~90%) | 92 to 100% | no repeats |
| `neighbour_distance_ratio` | mean distance between bytes b and b+1 divided by mean distance between random byte pairs; far below 1 means byte numbers run in a spatial order | 0.58 | 0.55 |
| `ambiguous_presence` | share of presence ratios between 0.3 and 0.7 (should be small) | 3% | 8% |

The `neighbour_distance_ratio` is also the **independent check on your scene readings**: with the owner's order it was 0.55 on the left and 0.57 on the right in the exploratory analysis that preceded the tool (median over all 5040 scene orders 0.86 and 0.88; the owner's order ranked 2nd and 129th), and 0.58 and 0.55 in the tool's final run (reference photo choice moves it a little); a wrong scene order scatters the bytes. A byte seen only from `unresolved_spots` or not at all can be inferred from its neighbours' positions, but mark it as inferred.

## Lessons (what did not work, so you do not repeat it)

- **Reading digits from the photo:** not possible at an oblique angle; write the scene down while shooting.
- **"How many of the 5040 scene orders give as many valid codes?" is not a check.** Reordering bits keeps code weights, so many orders tie (2160 of 5040 on the left, 960 on the right) and it proves nothing about the order. Use the spatial coherence ratio.
- **A plain "is there a spot within r px" test** gave 54% valid on the right pane; comparing brightness to the reference spot (soft presence) is the better reading, and averaging repeat shots helps further.
- **ECC alone from "no move" failed for photos taken from a shifted position (about 200 px);** the ORB body-feature start fixed it. The tool tries ORB first and falls back to no move.
- **One-bit corrections** (an odd-weight pattern one bit from a single code) almost never point to one byte: with 39 or 55 of 127 patterns used, an odd pattern is typically one bit from several codes. Not worth building on.
- **Photo of a scene that is not what you think** (the owner was unsure whether one left photo was scene 0): the repeat-agreement check caught it (74% agreement with the real scene-0 shots). Leave unsure photos out.
- **Colour assumptions in the tool:** the orange body and blue digits are excluded by hue in `spot_mask()`/`lum_image()`. A unit with another body colour or other digit colour needs those hue ranges changed (a body colour that looks like a spot adds bogus spots).

## Peach Jam results (2026-12-20 photos)

Left pane: 143 reference spots (reference photo `IMG_20261220_182336_183.jpg`), 31 of 55 bytes found. Right pane: 174 spots (reference `IMG_20261220_182136_695.jpg`), 19 of 39 bytes found. The tool's `warnings` were empty for both. The decoded files, overlays and scene maps are in [`units/peach-jam-decode/`](units/peach-jam-decode/decoded_left.json) (JSON and JPEG assets next to the other unit files, with the scene maps `scenes_left.json` and `scenes_right.json` that reproduce them from the photos); the photos themselves are not in the repo. The scene-by-photo table is in the [Peach Jam log](units/peach-jam.md). On the left pane the byte numbers rise from the bottom right of the glass (50, 53, 55, 57) toward the top (94 to 104) in the photo. Detail and open items are in the Peach Jam log; the right pane should be retaken braced, and about half the bytes of each pane have no spot yet.

## Repeating this on the same unit or another layout

- **Same unit, more photos:** shoot again with the improvements above; give the decoder every usable photo per scene (it averages them).
- **A different pane or layout:** the panes are `PANES` in `host/lb_hash.py` (first byte, count, label base) and `PANE_LEFT`/`PANE_RIGHT` in `firmware/lb_hash/lb_hash.ino`; `tests/test_lb_probes.py` fails if the two disagree. The left and right fields above are bytes 50 to 143 on the **`pnb` layout** (Peach Jam, pink&blue). The `sketch` layout numbers its fields differently (see [revisions](../hardware/revisions.md) and `docs/display/pulsex-sketch-coords.csv`): do not reuse these ranges there without checking them with `lb_scan`. The label draws on bytes 0 to 15, which are the top digits in every source.
- **More bytes at once:** K bits give 2^K - 1 nonzero codes (127 for 7), and requiring even weight roughly halves that; mapping all 144 bytes (the ring, X, outer ring, bars, columns too) needs 8 bits (`HASH_BITS`, the code table in both languages, the scene count and the tests). A scene per bit plus the reference means 9 photos.
- **Another mask:** the board and byte numbering are shared between units with the same stock image, but the mask differs per unit, so the spots' shapes and positions must be decoded per unit. A cheap cross-check on another unit is the reference plus two coded scenes per pane, compared with a full decode.
- **Unit with SWD trouble:** see [SWD wiring](../tooling/swd-wiring.md); a stock unit only answers SWD in short windows after waking it.

## Open items

- Retake the right pane braced; both panes have bytes never seen (left: 51, 52, 56, 59, 60, 70, 71, 73, 74, 76, 77, 78, 81 to 85, 92, 93, 97 to 99, 101, 102; right: 106 to 110, 113, 114, 117 to 119, 126, 130 to 132, 134, 137, 138, 140 to 142).
- Positions are in a photo's pixel frame from one oblique view, not body coordinates; turning them into the wipe's LED positions needs the curved-body mapping ([plan](plan-curved-geometry.md)). `pnb` still has no position table.
- CI installs numpy, opencv-python-headless and pillow from `requirements-dev.txt` on Python 3.10 and 3.14; the decoder tests were run only on 3.14 here.

[^lb-hash-ino]: lb_hash.ino (the probe firmware)
[^lb-hash-py]: lb_hash.py (the codes, mirrored in Python)
[^decode-tool]: lb_hash_decode.py (the photo decoder)
[^owner]: Owner's photo runs, scene readings and observations on Peach Jam
