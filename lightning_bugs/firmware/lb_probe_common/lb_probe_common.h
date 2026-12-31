/*
 * lb_probe_common.h — what the LED-mapping probe sketches (lb_scan, lb_sweep) share.
 *
 * The probes exist to find out which frame byte lights which LED, and where that LED sits. They are
 * diagnostics for the canary unit, not shows: they run forever, drive the display the same way
 * lightning_bugs.ino does, and keep its safety habits:
 *   - the 3 s boot guard (lb_sync.h) comes first, before anything else runs, so SWD is reachable and
 *     `lb_sync.py hold` can park the chip for a reflash;
 *   - no clock or pin-mode changes beyond the display pins, the slide switch and USB sense;
 *   - the battery protection of lb_base.h applies as in the show: below the threshold the display goes dark
 *     and after the wake window the unit sleeps in STOP (unreachable over SWD until the switch or USB wakes it).
 *
 * The slide switch (PA2, read as an ADC value) picks the mode, and moving it takes effect at once:
 *   LOW  (< 20 counts, PA2 shorted to GND)  dark and idle
 *   MID  (20..2000)                         mode B (see each sketch)
 *   HIGH (> 2000, PA2 at VDDA)              mode A
 * The mapping of those bands to the labelled switch positions is not yet verified (docs/hardware/mode-switch.md).
 * No button is needed: the canary may not have one fitted.
 */
#pragma once
#include <Arduino.h>
#include <string.h>
#include "../lightning_bugs/matrix_map.h"
#include "../lightning_bugs/lb_base.h"

// ─── PLS916H bit-bang SPI (PA9 = SCK, PA12 = MOSI), as in lightning_bugs.ino ──
#define SCK_H()   GPIOA->BSRR = (1u << 9)
#define SCK_L()   GPIOA->BSRR = (1u << 25)
#define MOSI_H()  GPIOA->BSRR = (1u << 12)
#define MOSI_L()  GPIOA->BSRR = (1u << 28)

static void spiByteFast(uint8_t b) {
    for (int8_t i = 7; i >= 0; i--) {
        if ((b >> i) & 1) MOSI_H(); else MOSI_L();
        SCK_H();
        SCK_L();
    }
}

static void spiByteTerminate(uint8_t b) {
    for (int8_t i = 7; i >= 0; i--) {
        if ((b >> i) & 1) MOSI_H(); else MOSI_L();
        delayMicroseconds(2);
        SCK_H();
        delayMicroseconds(2);
        SCK_L();
        delayMicroseconds(1);
    }
}

static uint8_t frame[144];

static void sendFrame() {
    static const uint8_t header[13] = {
        0x5A,0xFF,0x01,0x5A,0x24,0x21,0x3D,0x01,0x83,0x5A,0xFF,0x02,0x5B
    };
    static const uint8_t tail[4] = {0x5A,0xFF,0x04,0x5D};
    uint8_t chk = 0;
    for (int i = 0; i < 144; i++) chk += frame[i];
    for (int i = 0; i < 13;  i++) spiByteFast(header[i]);
    for (int i = 0; i < 144; i++) spiByteFast(frame[i]);
    spiByteFast(chk);
    for (int i = 0; i < 4;   i++) spiByteFast(tail[i]);
    spiByteTerminate(0x00);
}

static inline void clearFrame() { memset(frame, 0, sizeof frame); }
static inline void fillFrame(uint8_t v) { memset(frame, v, sizeof frame); }

// PA15 drives a PNP high-side switch for the LED driver: LOW = powered.
static bool ledsPowered = false;
static void ledPower(bool on) { digitalWrite(PA15, on ? LOW : HIGH); ledsPowered = on; }

static void ledsDark() {                  // blank the driver, then cut its power
    clearFrame();
    sendFrame();
    ledPower(false);
}

// Used to force a battery reading after about 15 s with no dark gap. It erases `frame`, so a sketch that holds a still
// picture must redraw it rather than just resend it.
static void probeBlank() { clearFrame(); sendFrame(); }

// ─── Slide switch ────────────────────────────────────────────────────────────
enum Band { BAND_LOW = 0, BAND_MID = 1, BAND_HIGH = 2 };

static Band bandOf(uint32_t counts) { return counts < 20 ? BAND_LOW : counts > 2000 ? BAND_HIGH : BAND_MID; }

static Band probeBand() {
    analogReadResolution(12);
    return bandOf(lbAdcAvg(PA2, 4));
}

// ─── Waiting that notices the switch and the battery ─────────────────────────
// Sleep (WFI, woken by SysTick) for ms. Returns false at once if the switch left `band` or the battery
// policy says stop, so a mode change takes effect within ~25 ms.

static bool probeWait(uint32_t ms, Band band) {
    uint32_t start = millis(), lastCheck = start;
    while ((uint32_t)(millis() - start) < ms) {
        if ((uint32_t)(millis() - lastCheck) >= 25) {
            lastCheck = millis();
            if (probeBand() != band) return false;
        }
        lbTempService(0);                                  // forces a reading if none for too long
        if (!lbPowerOk()) return false;
        __WFI();
    }
    return lbPowerOk();
}

// Power the driver and give it its lead time before the first frame (as lightning_bugs.ino does).
static void probeLedsOn() {
    if (ledsPowered) return;
    ledPower(true);
    delay(100);
    clearFrame();
    sendFrame();
}

// Dark gap: a blank frame with the driver still powered (cutting its power between steps could cost the next
// frame). No LED load, so this is where a battery reading may be taken (lb_power_policy.h counts only those).
static bool probeGap(uint32_t ms, Band band) {
    clearFrame();
    sendFrame();
    lbTempService(1000000);
    return probeWait(ms, band);
}

// Awake and dark with the driver unpowered, SWD reachable, until the switch leaves LOW or the battery is low.
static void probeIdle() {
    ledsDark();
    while (probeBand() == BAND_LOW && lbPowerOk()) {
        lbTempService(1000000);
        for (int i = 0; i < 100; i++) __WFI();
    }
}

// ─── Boot ────────────────────────────────────────────────────────────────────
// Guard indicator: the whole display flashes at 2 Hz (works whatever the mapping turns out to be);
// while the host holds the chip it glows dim and steady.
static void probeGuardIndicator(uint32_t elapsedMs) {
    fillFrame(lbBlock.hold ? 0x10 : ((elapsedMs % 500) < 100 ? 0xFF : 0x00));
    sendFrame();
}

static void probeBegin() {
    pinMode(PA9,  OUTPUT); digitalWrite(PA9,  LOW);
    pinMode(PA12, OUTPUT); digitalWrite(PA12, LOW);
    pinMode(PA15, OUTPUT); ledPower(true);
    lbPowerBegin(probeBlank, ledsDark);

    // Nothing that can disturb SWD may run before this returns.
    lbBootGuard(3000, probeGuardIndicator);
    ledsDark();
}

// ─── Helpers for drawing ─────────────────────────────────────────────────────
// A number 0..199 on the TOP digit row: partial "1" for the hundreds, then tens and ones.
// Bytes 0..15 are the top digits in both upstream's tables and the third-party sketch's, so this label
// is the one that can be trusted before the rest of the mapping is known.
static void drawSegments(int digit, int value) {
    for (int s = 0; s < 7; s++)
        if (NUMBER_TABLE[value][s]) frame[DIGIT_SEG[digit][s].byteIdx] = 0xFF;
}

static void drawTopNumber(unsigned n) {
    clearFrame();
    if (n >= 100) { frame[DIGIT_SEG[0][1].byteIdx] = 0xFF; frame[DIGIT_SEG[0][2].byteIdx] = 0xFF; }
    drawSegments(2, (n / 10) % 10);
    drawSegments(3, n % 10);
}
