/*
 * lb_hash — which frame byte is which LED in a pane? Binary-coded photo scenes.
 *
 * Canary-only diagnostic (same safety habits as lb_scan, see lb_probe_common.h). Instead of lighting one byte
 * at a time, each SCENE lights a subset of one pane's bytes, so a handful of photos identifies every byte:
 *   scene 0       reference: every byte of the pane lit (finds every LED, aligns the photos, exposes dead LEDs)
 *   scenes 1..7   byte i of the pane is lit in scene s iff bit (s-1) of hashCode(i) is set
 * Each byte has its own 7-bit code: nonzero and even weight (distinct codes, so a lit/unlit pattern read from
 * the photos names the byte; even weight means one misread bit is detected, not silently wrong). The codes
 * are the 63 even-weight values ordered weight 4, then 2, then 6, so about half of the pane is lit per scene.
 * host/lb_hash.py mirrors hashCode(); tests/test_lb_probes.py checks the two agree.
 *
 * Because of the mask over the LEDs, one byte can look like several spots: decode by CODE (same code = same
 * byte), never by counting spots.
 *
 * Switch (docs/hardware/mode-switch.md: the middle position reads HIGH, fully on reads MID):
 *   HIGH band  LEFT  pane, bytes  50..104 (55 bytes)
 *   MID band   RIGHT pane, bytes 105..143 (39 bytes)
 *   LOW band   dark, idle.
 *
 * The scene number is on the TOP digit row (bytes 0..15): left run 0..7, right run 10..17. Each scene is held
 * for HOLD_MS (the frame is resent every second), with a short dark gap between, and the 8 scenes repeat.
 * Pane bytes are lit at LIT_VALUE, not 0xFF, so neighbouring LEDs bloom into each other less.
 */
#define LB_SKETCH_ID 3          // host/lb_catalog.py SKETCHES, docs/lightning-bugs/sketch-ids.md
#define LB_FW_MAJOR 0           // this sketch's own version, not the light show's
#define LB_FW_MINOR 1
#define LB_FW_PATCH 1
#include "../lb_probe_common/lb_probe_common.h"

#define HASH_BITS    7
#define HASH_SCENES  (HASH_BITS + 1)     // scene 0 (reference) + one per code bit
#define HOLD_MS      10000
#define REFRESH_MS   1000
#define GAP_MS       300
#define LIT_VALUE    0x80

struct HashPane { uint8_t base; uint8_t count; uint8_t idBase; };
static const HashPane PANE_LEFT  = { 50,  55, 0  };
static const HashPane PANE_RIGHT = { 105, 39, 10 };

// The i-th code: even-weight 7-bit values, weight 4 first, then 2, then 6, each ascending. 35 + 21 + 7 = 63.
static uint8_t hashCode(unsigned i) {
    static const uint8_t order[3] = {4, 2, 6};
    for (int w = 0; w < 3; w++)
        for (unsigned v = 1; v < 128; v++)
            if ((unsigned)__builtin_popcount(v) == order[w]) {
                if (i == 0) return (uint8_t)v;
                i--;
            }
    return 0;
}

static void hashScene(const HashPane &p, unsigned scene) {
    drawTopNumber(p.idBase + scene);
    for (unsigned i = 0; i < p.count; i++)
        if (scene == 0 || (hashCode(i) >> (scene - 1)) & 1) frame[p.base + i] = LIT_VALUE;
}

static bool hashRun(const HashPane &p, Band band) {
    for (unsigned scene = 0; scene < HASH_SCENES; scene++) {
        hashScene(p, scene);
        for (uint32_t t = 0; t < HOLD_MS; t += REFRESH_MS) {
            sendFrame();
            if (!probeWait(REFRESH_MS, band)) return false;
        }
        if (!probeGap(GAP_MS, band)) return false;
    }
    return true;
}

void setup() {
    probeBegin();
}

void loop() {
    if (lbPowerGate()) return;           // low battery: window, or sleep until woken
    Band band = probeBand();
    if (band == BAND_LOW) { probeIdle(); return; }
    probeLedsOn();
    hashRun(band == BAND_HIGH ? PANE_LEFT : PANE_RIGHT, band);   // false = the switch moved or the battery is low; re-read both
}
