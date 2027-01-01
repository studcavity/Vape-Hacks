---
type: Policy
title: "Lightning Bugs low-battery policy"
description: "When the firmware stops showing and sleeps to protect the unprotected cell: thresholds, confirmation, wake window and USB handling."
tags: [lightning-bugs, battery, sleep, policy]
generated: { by: "claude-code/claude-sonnet-5-5", at: "2026-11-19T03:24:28Z" }
sources:
  - id: header
    resource: https://github.com/studcavity/Vape-Hacks/blob/main/lightning_bugs/firmware/lightning_bugs/lb_power_policy.h
    title: lb_power_policy.h (pure C policy logic)
  - id: lb-readme
    resource: https://github.com/studcavity/Vape-Hacks/blob/main/lightning_bugs/README.md
    title: Lightning Bugs README
---

No discharge protection has been found on the cell, and the MCU's supply is the cell, so the firmware protects
it itself.[^lb-readme] The rules are plain C in `lb_power_policy.h` so they can be compiled and tested natively.[^header]

| Constant | Value | Meaning |
|---|---|---|
| `LB_LOW_MV` | 3710 mV | at or below this, confirmed, counts as low |
| `LB_LOW_CONFIRM` | 3 readings | consecutive, 10 s apart, LEDs dark |
| `LB_RECOVER_MV` | 3750 mV | a latched "low" clears at or above this |
| `LB_FLOOR_MV` | 3660 mV | latches even if USB says charging |
| `LB_WAKE_WINDOW_MS` | 60 000 | awake time after latching or any wake, SWD reachable |
| `LB_MAX_SWITCH_TOGGLES` | 4 | more edges than this in a window is treated as a chattering switch |

Every sketch gets this from `lb_base.h` (firmware 0.6.1, probes 0.1.1), and `tests/test_lb_battery.py` checks that each one
reaches STOP on a low battery. A reading is forced, by blanking the display for a moment, if a show leaves no dark gap for 5 s
past the due time, and a host `hold` is dropped once the battery is low.

Behaviour:[^lb-readme]

- A reading counts only with the LEDs off, since LED load sags the cell.
- Once latched, the unit stops showing, flashes the X logo three times, stays awake for the window, then sleeps in STOP mode (about 6 µA per the datasheet).
- It wakes on a switch move (PA2) or USB appearing (PF0 rising). Each wake opens another window; one window costs about 7 µAh.
- With USB present and supply above 3660 mV it runs normally. At or below that it sleeps regardless, which also covers a wrong guess about PF0's polarity.
- A sleeping unit sees USB only as it is plugged in. One that fell asleep on the charger (still at or below 3660 mV when
  the window ended) stays asleep as it charges: replug the cable or move the slide switch. Accepted: staying awake on USB
  would lose the floor if USB detection were wrong.
- STOP freezes `millis()`, so a unit that has slept is **unsynced** and needs a full `sync` after charging.

**Vrefint range.** The firmware comment and README used to say "±6 % (1.14 to 1.28 V)", copied from the upstream
notes. They now use the datasheet's 1.17 to 1.23 V (about ±2.5 %; [Vrefint](../references/ds-vrefint.md)), so a 3.71 V reading
means about 3.6 to 3.8 V. The thresholds were raised from 3600 and 3400 mV in firmware 0.6.1 for a larger margin
(the owner's choice; on the [stock percentage table](../firmware/battery-measurement.md) 3710 mV is about 40 % and 3660 mV about 20 %). The README's pre-flash
checks on the canary (USB input follows plugging) apply to PF0 in the [pin map](../hardware/pin-map.md).

[^header]: lb_power_policy.h (pure C policy logic)
[^lb-readme]: Lightning Bugs README
