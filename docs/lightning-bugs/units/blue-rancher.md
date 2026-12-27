---
type: Reference
title: "Unit log: Blue Rancher"
description: "History of Blue Rancher: not dumped, never flashed; why SWD has not connected."
tags: [lightning-bugs, units, blue-rancher]
generated: { by: "claude-code/claude-sonnet-5-5", at: "2026-12-20T00:00:00Z" }
sources:
  - id: owner
    resource: conversation with the units' owner, 2026-12-19
    title: Owner's statement of models and names
  - id: units-doc
    resource: /lightning-bugs/units.md
    title: Units (the former single listing this log was split from)
---

| | |
|---|---|
| Name | Blue Rancher |
| Short UID | not read yet |
| Model | Geek Bar Pulse X, sealed |
| State (2026-12-20) | Untouched; no dump |

## Log

- **2026-12-19, not dumped:** the USB-C port is wiggly, and the harness and the power cable share it. The one time it answered (a brief debug-link hit followed by a refused flash read, `FAULT ACK` at `0x08000000`), it had just been woken by plugging in the power cable and the harness had been swapped in quickly. Several polls of 60 to 150 s (hundreds of attempts) otherwise saw nothing, in both harness orientations. Whether it is read-protected has **not** been determined: no option bytes have been read.[^owner]

[^owner]: Owner's statement of models and names
