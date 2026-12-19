/*
 * Lightning Bugs — synchronized light show for the Geek Bar Pulse X
 * (the LED numbering is the Pulse X's, verified on the canary; a Pulse X Jam may number its LEDs differently)
 * (PY32F030EK28 + PLS916H LED driver).
 *
 * Every device synced with host/lb_sync.py runs the same show at the same
 * moments: one show starts on every beat of the shared grid (epoch + n * period,
 * Unix time), runs for the effect's length, then the LEDs go dark and the LED driver's power
 * is cut until the next one. Set the cadence with e.g.  lb_sync.py sync --every 3600
 * for a show on every UTC hour.
 *
 * The show is the "comet chase" from the stock firmware (haloCometChase in
 * ../../../PY32F030EK28 - Geek Bar Pulse X Jam/PY32F030EK28/PY32F030EK28.ino):
 * a bright dot with a two-step fading tail circles the 14-LED halo, and the
 * X logo in the middle breathes once per lap. Here every frame is a pure function of
 * (master time - show start), so a device that is a few ms late, or that is
 * resynced mid-show, simply draws the frame it should be on.
 *
 * Unsynced devices flash the X logo briefly every 2 s, so it is obvious
 * which units still need a sync. While idle the firmware also samples the die
 * temperature and keeps the chip UID in the sync block (see lb_sync.h).
 *
 * Battery protection (lb_power_policy.h): the cell has no protection circuit, so
 * once the supply stays at or below 3.60 V the unit stops showing, gives you a
 * 60 s awake window (SWD reachable), then sleeps in STOP mode until the slide
 * switch moves or USB power appears. Every wake opens another 60 s window and
 * then, if the battery is still low, sleeps again, so accidental wakes cost
 * about 7 uAh each. STOP freezes millis(), so a woken unit is unsynced and
 * needs a new `lb_sync.py sync`. With USB power present the unit runs normally.
 *
 * LED driver code is a trimmed copy of the stock firmware. Board: Generic
 * PY32F030 (py32duino). Flash with tools/lb_flash.py.
 */
#include <Arduino.h>
#include <string.h>
#include "matrix_map.h"
#include "pulsex_map.h"
#include "pnb_map.h"
#include "lb_config.h"
#include "sketch_pos.h"
#include "lb_sync.h"
#include "lb_show.h"

// ─── Show timing ─────────────────────────────────────────────────────────────
#define COMET_STEP_MS  50                                  // one halo LED per step, as in the stock chase
#define COMET_LAPS     9
#define CHASER_STEP_MS 25
#define CHASER_DWELL   2                                   // steps each unit stays lit: 50 ms
#define WIPE_STEP_MS   20
#define WIPE_SPEED     10                                  // head moves this far per step: 1 mm = 50 mm/s
#define WIPE_PITCH     520                                 // slot N's display centre is N * this to the right of slot 0's (52 mm)
#define WIPE_LEAD      6                                   // full-brightness leading edge ahead of the head
#define WIPE_TAIL      70                                  // fade length behind the head (all in tenths of a millimetre across the curved front, SKP_X)
#define LED_WAKE_LEAD_MS 100                               // power the LED driver this long before a show

// ─── PLS916H bit-bang SPI (PA9 = SCK, PA12 = MOSI) ───────────────────────────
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

// PA15 drives a PNP high-side switch for the LED driver: LOW = powered.
static void ledPower(bool on) { digitalWrite(PA15, on ? LOW : HIGH); }

// Set when a show was cut short (a resync moved the grid) and the driver was left powered, showing its last frame.
static bool ledsLeftLit = false;

static void ledsDark() {                  // blank the driver, then cut its power
    clearFrame();
    sendFrame();
    ledPower(false);
    ledsLeftLit = false;
}

// ─── Low-battery sleep ───────────────────────────────────────────────────────
// Wake sources: PF0 rising (USB power appears) and PA2 any edge (slide switch).
// The ISRs only set flags; they stay attached all the time so the toggle count
// can spot a chattering switch (PA2 is analog-biased on this board, and mid-rail
// may sit on the digital threshold).
static volatile bool    wakeFlag = false;
static volatile uint8_t switchToggles = 0;
static void onUsbWake()    { wakeFlag = true; }
static void onSwitchWake() { wakeFlag = true; if (switchToggles < 255) switchToggles++; }

static void attachSwitchWake() { attachInterrupt(digitalPinToInterrupt(PA2), onSwitchWake, CHANGE); }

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
    ledsDark();                                                   // driver blank and unpowered (PA15 high)
    bool chatter = switchToggles >= LB_MAX_SWITCH_TOGGLES;
    if (chatter) detachInterrupt(digitalPinToInterrupt(PA2));     // USB only until the next USB wake
    switchToggles = 0;
    enterStopUntilWake();
    if (chatter) attachSwitchWake();
    lbBlock.wake_count++;
    lbBlock.ack_seq = 0;                                          // millis() stood still: the old sync is void
    lbS.synced = false;
    lbPowerWoke(&lbPower, millis());
}

// ─── LED layouts ─────────────────────────────────────────────────────────────
// Stock firmware images number the LEDs differently (docs/hardware/revisions.md). A layout names the numbering a
// unit has: its halo ring, its centre cluster, and whether we know where each LED is (sketch_pos.h, needed by the
// wipe). The host writes the layout id into show_cfg bits 24..31 (lb_sync.py --layout); an unknown id means 0.
//   0 sketch  the third-party Pulse X sketch's numbering, verified on the canary (pulsex_map.h): 14-LED ring, X logo
//   1 pnb     pink&blue's numbering (pnb_map.h; its stock image is upstream's Jam image): 12-LED ring, 4-stroke X; no positions yet
// (struct Layout is in lb_show.h: the Arduino prototype generator needs the type before the functions that use it.)
#define LB_LAYOUT_COUNT 2
static const Layout LAYOUTS[LB_LAYOUT_COUNT] = {
    { LB_RING,  LB_RING_COUNT,   LB_CENTER,                  LB_CENTER_COUNT,   true  },   // 0 sketch
    { LB_PNB_RING, LB_PNB_RING_COUNT, LB_PNB_CENTER,         LB_PNB_CENTER_COUNT, false },  // 1 pnb
};
static uint8_t layoutIdOf(uint32_t cfg) { uint8_t id = (uint8_t)(cfg >> 24); return id < LB_LAYOUT_COUNT ? id : 0; }
static const Layout &layoutNow() { return LAYOUTS[layoutIdOf(lbS.show_cfg)]; }

// Three short centre-cluster flashes: "low battery, going back to sleep".
static void lowBatteryBlink() {
    ledPower(true);
    const Layout &L = layoutNow();
    for (int i = 0; i < 3; i++) {
        clearFrame();
        for (int c = 0; c < L.ncenter; c++) frame[L.center[c]] = 0xFF;
        sendFrame();
        delay(100);
        clearFrame();
        sendFrame();
        delay(150);
    }
    ledsDark();
}

// Stay awake, dark, with SWD reachable, until the window ends, USB appears, or the
// battery recovers. Readings continue (lbTempService) so a charge ends it early.
static void holdWindow() {
    static bool announced = false;
    if (!announced) { announced = true; lowBatteryBlink(); }
    while (lbPowerAction(&lbPower, millis()) == LB_PWR_WINDOW) {
        lbTempService(1000000);
        __WFI();
    }
    announced = false;
}

// True if the power policy took over this pass (the caller should re-evaluate).
static bool powerGate() {
    switch (lbPowerAction(&lbPower, millis())) {
        case LB_PWR_WINDOW: holdWindow();       return true;
        case LB_PWR_SLEEP:  sleepLowBattery();  return true;
        default:                                return false;
    }
}

static bool powerOk() { return lbPowerAction(&lbPower, millis()) == LB_PWR_RUN; }

// ─── Boot guard indicator: single halo LED spinning ──────────────────────────
static void guardSpinner(uint32_t elapsedMs) {
    const Layout &L = layoutNow();
    clearFrame();
    frame[L.ring[(elapsedMs / 80) % L.nring]] = 0xFF;
    if (lbBlock.hold) for (int i = 0; i < L.ncenter; i++) frame[L.center[i]] = 0xFF;
    sendFrame();
}

// ─── Effects ─────────────────────────────────────────────────────────────────
// A show is one Effect played with one ShowCtx. Every frame is a pure function of
// (step k since the show started, this unit's slot, how many units there are), so
// a late or resynced unit draws the frame it should be on, and units differ only
// by `slot`. To add an effect: write frames()/render(), add it to EFFECTS and to
// EFFECT_NAMES in host/lb_sync.py. The host writes effect/slot/nslots/layout with the sync
// (lbBlock.show_cfg); 0 means the comet, as before slots existed.
// Comet chase: head on ring LED (k mod 13), tails on the two LEDs behind it, centre
// cluster following the breathe table over one lap. Ignores slot.
static uint32_t cometFrames(const ShowCtx &c) { return (uint32_t)LAYOUTS[c.layout].nring * COMET_LAPS; }   // sketch: 126 steps, 6.3 s
static void cometRender(const ShowCtx &c) {
    const Layout &L = LAYOUTS[c.layout];
    uint32_t n = L.nring, i = c.k % n;
    clearFrame();
    uint8_t cb = BREATHE_TABLE[(uint8_t)(i * 256 / n)];
    for (int j = 0; j < L.ncenter; j++) frame[L.center[j]] = cb;
    frame[L.ring[i]]               = 0xFF;
    frame[L.ring[(i + n - 1) % n]] = 0x50;
    frame[L.ring[(i + n - 2) % n]] = 0x18;
}

// Chaser: the whole halo flashes briefly, one unit after another in slot order.
static uint32_t chaserFrames(const ShowCtx &c) { return (uint32_t)(c.nslots ? c.nslots : 1) * CHASER_DWELL; }
static void chaserRender(const ShowCtx &c) {
    static const uint8_t LEVEL[CHASER_DWELL] = { 0xFF, 0x30 };       // flash, then a short fade
    uint32_t mine = (uint32_t)c.slot * CHASER_DWELL;
    uint8_t v = (c.k >= mine && c.k < mine + CHASER_DWELL) ? LEVEL[c.k - mine] : 0;
    clearFrame();
    if (v) {
        const Layout &L = LAYOUTS[c.layout];
        for (int j = 0; j < L.nring; j++)   frame[L.ring[j]]     = v;
        for (int j = 0; j < L.ncenter; j++) frame[L.center[j]]   = v;
    }
}

// Wipe: a bright bar with a fading tail sweeps left to right across the whole row, over every LED of every
// unit, as if the row were one display. Slot N sits N * WIPE_PITCH to the right of slot 0 (arrange the units left
// to right in slot order, about that far apart centre to centre); LED positions are in sketch_pos.h. The bar
// starts just left of slot 0 and ends when its tail has cleared the last unit. It needs LED positions, so a
// layout without them (pnb) plays the comet instead (see currentEffect).
static int16_t wipeXMin() { int16_t m = SKP_X[0]; for (int i = 1; i < 144; i++) if (SKP_X[i] < m) m = SKP_X[i]; return m; }
static int16_t wipeXMax() { int16_t m = SKP_X[0]; for (int i = 1; i < 144; i++) if (SKP_X[i] > m) m = SKP_X[i]; return m; }
static uint32_t wipeFrames(const ShowCtx &c) {
    int32_t n = c.nslots ? c.nslots : 1;
    int32_t span = (n - 1) * WIPE_PITCH + wipeXMax() - wipeXMin() + WIPE_LEAD + WIPE_TAIL;
    return (uint32_t)(span / WIPE_SPEED + 1);
}
static void wipeRender(const ShowCtx &c) {
    int32_t head = wipeXMin() - WIPE_LEAD + (int32_t)c.k * WIPE_SPEED;
    int32_t off  = (int32_t)c.slot * WIPE_PITCH;
    for (int i = 0; i < 144; i++) {
        int32_t d = head - (SKP_X[i] + off);                       // > 0: the head has passed this LED
        frame[i] = d < -WIPE_LEAD ? 0 : d <= 0 ? 0xFF : d < WIPE_TAIL ? (uint8_t)(255 * (WIPE_TAIL - d) / WIPE_TAIL) : 0;
    }
}

#define EFFECT_COMET 0
#define EFFECT_WIPE  2
static const Effect EFFECTS[] = {
    { COMET_STEP_MS,  cometFrames,  cometRender  },        // 0
    { CHASER_STEP_MS, chaserFrames, chaserRender },        // 1
    { WIPE_STEP_MS,   wipeFrames,   wipeRender   },        // 2
};

// The effect and context the host configured (adopted with the last sync).
static const Effect &currentEffect(ShowCtx &c) {
    uint32_t cfg = lbS.show_cfg;
    c.k = 0; c.slot = (uint8_t)(cfg >> 8); c.nslots = (uint8_t)(cfg >> 16); c.layout = layoutIdOf(cfg);
    uint8_t id = (uint8_t)cfg;
    if (id == EFFECT_WIPE && !LAYOUTS[c.layout].positions) id = EFFECT_COMET;
    return EFFECTS[id < sizeof(EFFECTS) / sizeof(EFFECTS[0]) ? id : EFFECT_COMET];
}

// Play the show that started at master time startUs. Returns false, without
// blanking, if the host writes a new sync mid-show (the loop then re-reads the grid).
static uint32_t seqAtStart;
static bool sameSync() { return lbS.seq == seqAtStart && powerOk(); }

static bool playShow(int64_t startUs) {
    seqAtStart = lbS.seq;
    ShowCtx c;
    const Effect &e = currentEffect(c);
    uint32_t frames = e.frames(c);
    int64_t stepUs = (int64_t)e.step_ms * 1000;
    int64_t elapsed = lbMasterUs() - startUs;
    uint32_t k = elapsed > 0 ? (uint32_t)(elapsed / stepUs) : 0;      // join mid-show in step
    for (; k < frames; k++) {
        if (!lbWaitUntil(startUs + (int64_t)k * stepUs, sameSync)) return false;
        // If we are already past the next frame (slow SPI, or a time jump), skip to it.
        int64_t late = lbMasterUs() - (startUs + (int64_t)k * stepUs);
        if (late > stepUs) { k += (uint32_t)(late / stepUs); if (k >= frames) break; }
        c.k = k;
        e.render(c);
        sendFrame();
    }
    return true;
}

// ─── Unsynced indicator ──────────────────────────────────────────────────────
static void unsyncedBlink() {
    ledPower(true);
    clearFrame();
    { const Layout &L = layoutNow(); for (int i = 0; i < L.ncenter; i++) frame[L.center[i]] = 0xFF; }
    sendFrame();
    delay(100);
    ledsDark();
    uint32_t until = millis() + 1900;
    while ((int32_t)(millis() - until) < 0 && !lbSynced() && powerOk()) {
        lbTempService(1000000);
        __WFI();
    }
}

// ─── Setup / loop ────────────────────────────────────────────────────────────
// The unit's layout is hardware (lb_config.h), so it is in force from the first instant: the boot spinner and the
// unsynced blink then light the right LEDs. A sync that names --layout overrides it in RAM until the next reset.
static void applyConfiguredLayout() {
    uint32_t cfg = (uint32_t)lbConfigLayout() << 24;
    lbBlock.show_cfg = cfg;
    lbS.show_cfg = cfg;
}

void setup() {
    applyConfiguredLayout();
    pinMode(PA9,  OUTPUT); digitalWrite(PA9,  LOW);
    pinMode(PA12, OUTPUT); digitalWrite(PA12, LOW);
    pinMode(PA15, OUTPUT); ledPower(true);               // LED driver power on for the guard indicator
    pinMode(PF0, INPUT_PULLUP);                          // USB sense (as the stock firmware)
    pinMode(PA2, INPUT);                                 // slide switch, used here only as a wake edge
    attachInterrupt(digitalPinToInterrupt(PF0), onUsbWake, RISING);
    attachSwitchWake();

    // Nothing that can disturb SWD (PA13/PA14 remap, STOP mode, clock
    // changes) may run before this returns.
    lbBootGuard(3000, guardSpinner);

    ledsDark();
}

static uint32_t waitSeq;
static bool sameGridWait() { return lbS.seq == waitSeq && powerOk(); }

void loop() {
    if (powerGate()) return;                             // low battery: window, or sleep until woken
    if (!lbSynced()) { unsyncedBlink(); return; }

    int64_t now    = lbMasterUs();
    int64_t n      = lbBeatIndex(now);                   // most recent show start
    int64_t start  = lbBeatTime(n);
    ShowCtx c;
    const Effect &e = currentEffect(c);
    int64_t showUs = (int64_t)e.frames(c) * e.step_ms * 1000;

    if (now - start >= showUs) {                         // between shows: wait for the next one
        if (ledsLeftLit) ledsDark();                     // a resync cut the last show short: do not wait lit for up to a period
        start = lbBeatTime(n + 1);
        waitSeq = lbS.seq;
        // Wake the LED driver shortly before the show. A resync that moves the
        // grid aborts the wait, and the next pass recomputes it.
        if (!lbWaitUntil(start - (int64_t)LED_WAKE_LEAD_MS * 1000, sameGridWait)) return;
        ledPower(true);
        clearFrame();
        sendFrame();
    } else {
        ledPower(true);                                  // joined mid-show
    }
    if (playShow(start)) ledsDark();                     // not after a resync: keep going on the new grid
    else ledsLeftLit = true;                             // ... unless the new grid has no show now (see above)
}
