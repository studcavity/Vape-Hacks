/*
 * lb_scan — which LED does frame byte N (and bit B of it) light?
 *
 * Canary-only diagnostic. It settles the addressing question recorded in docs/display/pulsex-sketch-layout.md:
 * upstream's tables and a third-party sketch disagree about which frame byte drives which LED, and the
 * third-party code addresses single bits. Film the display while this runs and note, per byte, what lights.
 *
 * Switch (see lb_probe_common.h):
 *   HIGH band  BYTE lap: for every byte n = 0..143, one at a time, value 0xFF.
 *   MID band   BIT lap : for every byte n, values 0x01, 0x02, 0x04 ... 0x80 in turn (one bit each).
 *   LOW band   dark, idle.
 *
 * One lap, per byte n:
 *   1. LABEL  (700 ms)  n in decimal on the top digit row (bytes 0..15 are the top digits in every source).
 *   2. dark   (150 ms)
 *   3. TEST   BYTE lap: byte n alone at 0xFF for 900 ms.
 *             BIT lap : byte n alone, bit 0 .. bit 7 in turn, 400 ms each, 150 ms dark between.
 *   4. dark   (150 ms)
 * A lap starts with three flashes of the WHOLE display (all 144 bytes at 0xFF) and 600 ms of dark, so a
 * recording can be lined up even if the label LEDs turn out to be mis-mapped: byte n is at
 *   BYTE lap  t = 1.5 s + n * 1.9 s + 0.85 s  (start of its test frame)
 *   BIT lap   t = 1.5 s + n * 5.4 s + 0.85 s (start of bit 0; 8 x 0.55 s per byte)
 * What to look for: in the BYTE lap, how many LEDs light (one, several, none), and where. In the BIT lap,
 * whether the 8 values light 8 different LEDs (bit-addressed), the same LED at 8 brightnesses (grayscale),
 * or nothing until the high bits (e.g. only 0x08 and above show).
 *
 * Safety: boot guard first, no pin-mode changes beyond the display pins, battery protection applies (STOP when low)
 * (lb_probe_common.h). This is the same code path as lightning_bugs.ino for driving the display.
 */
#define LB_SKETCH_ID 1          // host/lb_catalog.py SKETCHES, docs/lightning-bugs/sketch-ids.md
#define LB_FW_MAJOR 0           // this sketch's own version, not the light show's
#define LB_FW_MINOR 1
#define LB_FW_PATCH 1
#include "../lb_probe_common/lb_probe_common.h"

#define MARK_FLASHES 3
#define MARK_ON_MS   150
#define MARK_OFF_MS  150
#define MARK_END_MS  600
#define LABEL_MS     700
#define GAP_MS       150
#define BYTE_TEST_MS 900
#define BIT_TEST_MS  400

// Frame with only byte n lit at value v.
static void scanTestFrame(unsigned n, uint8_t v) {
    clearFrame();
    if (n < 144) frame[n] = v;
}

static bool scanLap(Band band) {
    for (int i = 0; i < MARK_FLASHES; i++) {
        fillFrame(0xFF); sendFrame();
        if (!probeWait(MARK_ON_MS, band)) return false;
        if (!probeGap(MARK_OFF_MS, band)) return false;
    }
    if (!probeGap(MARK_END_MS, band)) return false;

    for (unsigned n = 0; n < 144; n++) {
        drawTopNumber(n); sendFrame();
        if (!probeWait(LABEL_MS, band)) return false;
        if (!probeGap(GAP_MS, band)) return false;
        if (band == BAND_HIGH) {
            scanTestFrame(n, 0xFF); sendFrame();
            if (!probeWait(BYTE_TEST_MS, band)) return false;
        } else {
            for (int bit = 0; bit < 8; bit++) {
                scanTestFrame(n, (uint8_t)(1u << bit)); sendFrame();
                if (!probeWait(BIT_TEST_MS, band)) return false;
                if (!probeGap(GAP_MS, band)) return false;
            }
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
    scanLap(band);                       // false = the switch moved or the battery is low; re-read both
}
