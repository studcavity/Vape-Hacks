# Instructions for coding agents

## Pull requests: sandbox fork only

This repository (`studcavity/Vape-Hacks`) is a sandbox fork of the original project at `SwiggityCricket/Vape-Hacks`.

- **Never open a pull request, issue, or comment against `SwiggityCricket/Vape-Hacks`** (the upstream/original repository). This applies to all work, including the `lightning_bugs` project.
- PRs may only target `studcavity/Vape-Hacks`. With `gh`, always pass `--repo studcavity/Vape-Hacks` explicitly; `gh pr create` on a fork can otherwise default to the upstream parent.
- Never push to, or add as a push remote, any upstream repository.

## Original project folder (`PY*`): never modify

The directory whose name starts with `PY` (`PY32F030EK28 - Geek Bar Pulse X Jam/`) is the original
upstream project's material, and this repository is a fork.

- **Never modify, delete, move, rename or reformat anything under it.** That covers its README, the
  `project_*.md` notes, the firmware sources, the PDFs, the flash dumps and the disassembly.
- Reading it is encouraged. Pull technical details out of it, but write them into our own
  documentation (`docs/`) with a source reference back to the file, not into the `PY*` folder.
- The two large PDFs there (the PY32F030 datasheet and reference manual) are too big to read at once.
  Whenever we learn a detail from one, write a small OKF concept under `docs/` that records what we
  learned, with a source reference (document, version, section and page) so the detail can be
  re-checked.

## Compiled binaries: don't commit them by default

Build outputs (`.elf`, `.hex`, `.map`, `.bin`, `.o`, `build/`) are generated and are not tracked (`*.bin` is git-ignored). Do not `git add` them.

Only commit a compiled binary if one of these is true:

- The user has explicitly told you to.
- It is the **only copy of code that cannot be regenerated**, such as a flash dump read from a device whose source we don't have (e.g. `backup_flash.bin`). Even then, **ask the user before committing it**.

If a build produces binaries inside the tree, add them to `.gitignore` instead of committing them.

## Debug probe

The one supported probe is a **Raspberry Pi Pico running debug-probe (CMSIS-DAP) firmware** (USB `2e8a:000c`),
driven by pyocd's built-in drivers. (An FTDI FT232R bit-bang plugin existed and was removed; it is in git history.)
Keep `lb_flash.py` and `lb_sync.py` probe-agnostic: they talk only to pyocd, and the probe is chosen with `--probe`.
`pyocd` is pinned exactly in `lightning_bugs/constraints.txt` (used by `setup.sh` and `requirements-dev.txt`);
bump it there, once, and run the whole suite.

**If a unit stops answering SWD ("No ACK", "Target not detected") after the harness was moved, tell the user to reverse the
USB-C harness first.** The connector is reversible and the harness fits either way round, but only one orientation connects.
Suggest that before wires, sleep, battery or clock speed, and write nothing to the unit meanwhile. Details and symptoms:
`docs/tooling/swd-wiring.md`.

**When a unit is first plugged in (or the harness is moved), prove the connection with a quick read-only check before any long
operation** (a sync, a flash, a dump): `lb_flash.py options --poll --timeout 20` (a unit that sleeps needs the slide switch
moved during it) or `lb_sync.py info` for a unit already running our firmware. Both take seconds and write nothing. If it fails,
reverse the harness (above) and repeat the check. Only when the quick check passes start the 10-minute sync, the flash or the dump.

## Tests

Tests live in the repo and run in CI (`.github/workflows/ci.yml`). Use a venv:

    python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
    .venv/bin/python -m pytest                 # everything
    .venv/bin/python -m pyflakes $(git ls-files '*.py') && shellcheck lightning_bugs/tools/setup.sh

- `lightning_bugs/host/test_lb_sync.py`: simulated-device sync tests (no hardware).
- `lightning_bugs/tests/`: unit tests for `lb_flash.py` safety rules and `lb_sync.py` helpers.
- `lightning_bugs/tests/test_lb_flash_integration.py`: drives `lb_flash.py` against fake `arduino-cli`/`pyocd`.
- `tests/`: repo hygiene (`.gitignore`, `claude_sandbox_deps.yaml`, `claude_sandbox_host.yaml`, `setup.sh` guard).
- Nothing here touches real hardware; flashing a device is still a manual, canary-first step.
