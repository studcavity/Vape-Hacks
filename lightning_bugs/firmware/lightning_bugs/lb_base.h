/*
 * lb_base.h — what EVERY firmware image is built on (CLAUDE.md, "Battery protection").
 *
 * The cell has no protection circuit that we have found, so no build, test and probe builds included, may be able
 * to run it flat. A sketch gets the protection by including this file and doing three things:
 *   1. lbPowerBegin(blank, off, announce) in setup(), before lbBootGuard();
 *   2. `if (lbPowerGate()) return;` at the top of loop();
 *   3. leaving whatever it is doing as soon as lbPowerOk() is false, and calling lbTempService() while it does it.
 * tests/test_lb_battery.py runs every sketch under firmware/ with a low battery and fails unless it reaches STOP.
 */
#pragma once
#include <Arduino.h>
#include "lb_sync.h"

static void (*lbLedsOff)() = nullptr;      // blank the display and cut the driver's power
static void (*lbAnnounce)() = nullptr;     // optional "low battery" signal

// Wake sources: PF0 rising (USB power appears) and PA2 any edge (slide switch).
// The ISRs only set flags; they stay attached so the toggle count can spot a chattering
// switch (PA2 is analog-biased on this board, and mid-rail may sit on the digital threshold).
static volatile bool    wakeFlag = false;
static volatile uint8_t switchToggles = 0;
static void onUsbWake()    { wakeFlag = true; }
static void onSwitchWake() { wakeFlag = true; if (switchToggles < 255) switchToggles++; }

static void attachSwitchWake() { attachInterrupt(digitalPinToInterrupt(PA2), onSwitchWake, CHANGE); }

// blank: send an all-dark frame, driver left powered (so a reading can be taken mid-show).
static void lbPowerBegin(void (*blank)(), void (*off)(), void (*announce)() = nullptr) {
    lbBlankHook = blank; lbLedsOff = off; lbAnnounce = announce;
    pinMode(PF0, INPUT_PULLUP);                          // USB sense (as the stock firmware)
    pinMode(PA2, INPUT);                                 // slide switch
    attachInterrupt(digitalPinToInterrupt(PF0), onUsbWake, RISING);
    attachSwitchWake();
}

static bool lbPowerOk() { return lbPowerAction(&lbPower, millis()) == LB_PWR_RUN; }

// The ONLY place the firmware enters STOP. Returns after a wake. STOP stops the
// HSI and SysTick; on exit the core runs from HSI again (reference manual 6.3.2).
// If this misbehaves the unit cannot be reached over SWD until it wakes: this is
// canary-first code (see assessments/swd-recovery.md).
static void enterStopUntilWake() {
    wakeFlag = false;
    while (!wakeFlag) {
        __disable_irq();
        if (!wakeFlag) {
            PWR->CR1 |= PWR_CR1_LPR;                              // lb-allow-swd-risk: low-power regulator in STOP
            SCB->SCR |= SCB_SCR_SLEEPDEEP_Msk;                    // lb-allow-swd-risk: deep sleep
            __WFI();
            SCB->SCR &= ~SCB_SCR_SLEEPDEEP_Msk;                   // lb-allow-swd-risk: back to normal sleep
        }
        __enable_irq();                                           // a pending wake ISR runs here
    }
}

static void sleepLowBattery() {
    lbLedsOff();
    bool chatter = switchToggles >= LB_MAX_SWITCH_TOGGLES;
    if (chatter) detachInterrupt(digitalPinToInterrupt(PA2));     // USB only until the next USB wake
    else attachSwitchWake();                                      // an analogRead(PA2) leaves the pin analog
    switchToggles = 0;
    enterStopUntilWake();
    if (chatter) attachSwitchWake();
    lbBlock.wake_count++;
    lbBlock.ack_seq = 0;                                          // millis() stood still: the old sync is void
    lbS.synced = false;
    lbPowerWoke(&lbPower, millis());
}

// Stay awake, dark, with SWD reachable, until the window ends, USB appears, or the
// battery recovers. Readings continue (lbTempService) so a charge ends it early.
static void holdWindow() {
    switchToggles = 0;                  // chatter means edges within this window, not every move since boot
    lbLedsOff();
    if (lbAnnounce) lbAnnounce();
    while (lbPowerAction(&lbPower, millis()) == LB_PWR_WINDOW) {
        lbTempService(1000000);
        __WFI();
    }
}

// True if the power policy took over this pass (the caller should re-evaluate).
static bool lbPowerGate() {
    switch (lbPowerAction(&lbPower, millis())) {
        case LB_PWR_WINDOW: holdWindow();       return true;
        case LB_PWR_SLEEP:  sleepLowBattery();  return true;
        default:                                return false;
    }
}
