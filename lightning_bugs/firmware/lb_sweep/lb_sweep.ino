/*
 * lb_sweep — do the LED positions we think we know hold up on the glass?
 *
 * Canary-only diagnostic. Two hypotheses about the frame-byte -> LED mapping are on the table
 * (docs/display/pulsex-sketch-layout.md); this plays spatial patterns under each, and the one that is
 * right looks coherent on the real display while the other looks like scattered noise.
 *
 * Switch (see lb_probe_common.h):
 *   HIGH band  "S": byte = the third-party sketch's LED number, with OUR approximate positions for it
 *                   (sketch_pos.h, generated from docs/display/pulsex-sketch-coords.csv).
 *   MID band   "J": byte = upstream's Jam tables (matrix_map.h: digits, halo, outer ring, bars, columns).
 *   LOW band   dark, idle.
 * Each sequence repeats forever. It begins with three flashes of the WHOLE display (all 144 bytes), so a
 * recording can be lined up with the schedule below whatever the mapping turns out to be.
 *
 *  S sequence (25.5 s)             t from the end of the 1.5 s marker
 *    8 region walks, 1.8 s each     digits (top row), digits (bottom row), X logo, bolt, halo ring,
 *                                   droplet, left field, right field: one region lit, 1.5 s on, 0.3 s off
 *    bar sweep left -> right  3 s   LEDs within ~0.12 of a vertical line at x = u0, u0 moving right
 *    bar sweep top -> bottom  3 s   the same for a horizontal line
 *    ring expanding           3 s   LEDs at distance r from the halo centre, r growing
 *  If S is right: each region is one tidy patch and each sweep is a clean line crossing the glass. LEDs that
 *  jump out of line are positions I misread (confidence B or C in the CSV); a region that lights somewhere
 *  else entirely means the numbering is not the byte index on this unit.
 *
 *  J sequence (44 s)
 *    10 group walks, 1.8 s each     bytes 0..15, bytes 16..31, halo ring (13), halo centre (3), icons (32, 49),
 *                                   outer ring (50), bar groups (all), left column, right column, EXTRA_LEDS
 *    outer-ring comet, 2 laps  8 s  OUTER_SWEEP order, 80 ms per LED: should travel smoothly round the glass
 *    halo comet, 2 laps      3.9 s  HALO_MAP ring order, 150 ms per LED
 *    bar levels fill          6 s   level 0..9 cumulative, 0.6 s per level
 *    left column down         3 s   LEFT_COL top to bottom, 150 ms per LED
 *    right column down        3 s   RIGHT_COL top to bottom
 *  If J is right: the halo comet circles the X, the outer comet loops the whole display, the columns run
 *  straight down their sides and the two columns are different LEDs (upstream's two column tables share
 *  nine entries, so at least one is probably wrong).
 *
 * Safety: boot guard first, no pin-mode changes beyond the display pins, battery protection applies (STOP when low)
 * (lb_probe_common.h).
 */
#define LB_SKETCH_ID 2          // host/lb_catalog.py SKETCHES, docs/lightning-bugs/sketch-ids.md
#define LB_FW_MAJOR 0           // this sketch's own version, not the light show's
#define LB_FW_MINOR 1
#define LB_FW_PATCH 1
#include "../lb_probe_common/lb_probe_common.h"
#include "../lightning_bugs/sketch_pos.h"

#define STEP_MS      40
#define MARK_MS      1500       // 3 x (150 on, 150 off), then dark to 1500
#define SLOT_MS      1800       // one region / group: 1500 lit, 300 dark
#define SLOT_ON_MS   1500
#define SWEEP_MS     3000
#define END_MS       600

// ─── helpers ─────────────────────────────────────────────────────────────────
static void drawMarker(uint32_t t) {
    clearFrame();
    if (t < 900 && (t % 300) < 150) fillFrame(0xFF);
}

static uint32_t isqrt32(uint32_t x) {
    uint32_t r = 0, bit = 1u << 30;
    while (bit > x) bit >>= 2;
    while (bit) {
        if (x >= r + bit) { x -= r + bit; r = (r >> 1) + bit; }
        else r >>= 1;
        bit >>= 2;
    }
    return r;
}

// Brightness of a LED whose distance from the sweep line is d (hundredths); 0 outside the half-width.
#define SWEEP_HALF 12
static uint8_t sweepLevel(int32_t d) {
    if (d < 0) d = -d;
    if (d >= SWEEP_HALF) return 0;
    return (uint8_t)(255 - (d * 200) / SWEEP_HALF);
}

static void drawComet(const uint8_t *order, int count, int head) {
    frame[order[head % count]]               = 0xFF;
    frame[order[(head + count - 1) % count]] = 0x40;
    frame[order[(head + count - 2) % count]] = 0x10;
}

// ─── S: third-party numbering, our positions ─────────────────────────────────
static const uint32_t S_WALK_MS = (uint32_t)SKP_REGION_COUNT * SLOT_MS;
static const uint32_t S_LEN_MS  = MARK_MS + S_WALK_MS + 3 * SWEEP_MS + END_MS;

static void sketchRange(const int16_t *a, int32_t &lo, int32_t &hi) {
    lo = hi = a[0];
    for (int i = 1; i < 144; i++) { if (a[i] < lo) lo = a[i]; if (a[i] > hi) hi = a[i]; }
}

// Fills `frame` for time t (ms since the sequence began). Returns false once t is past the end.
static bool renderSketch(uint32_t t) {
    if (t >= S_LEN_MS) return false;
    if (t < MARK_MS) { drawMarker(t); return true; }
    t -= MARK_MS;
    clearFrame();
    if (t < S_WALK_MS) {
        uint32_t slot = t / SLOT_MS;
        if ((t % SLOT_MS) < SLOT_ON_MS)
            for (int i = 0; i < 144; i++) if (SKP_REGION[i] == slot) frame[i] = 0xFF;
        return true;
    }
    t -= S_WALK_MS;
    if (t >= 3 * SWEEP_MS) return true;                       // closing dark
    uint32_t phase = t / SWEEP_MS, in = t % SWEEP_MS;
    int32_t lo, hi, p;
    if (phase < 2) {
        const int16_t *axis = phase == 0 ? SKP_U : SKP_V;      // 0: left -> right, 1: top -> bottom
        sketchRange(axis, lo, hi);
        lo -= 25; hi += 25;
        p = lo + (int32_t)(((int64_t)(hi - lo) * in) / SWEEP_MS);
        for (int i = 0; i < 144; i++) frame[i] = sweepLevel(axis[i] - p);
    } else {                                                   // ring growing from the halo centre
        int32_t rmax = 0;
        static uint16_t rad[144];
        for (int i = 0; i < 144; i++) {
            rad[i] = (uint16_t)isqrt32((uint32_t)((int32_t)SKP_U[i] * SKP_U[i] + (int32_t)SKP_V[i] * SKP_V[i]));
            if (rad[i] > rmax) rmax = rad[i];
        }
        p = -SWEEP_HALF + (int32_t)(((int64_t)(rmax + 2 * SWEEP_HALF) * in) / SWEEP_MS);
        for (int i = 0; i < 144; i++) frame[i] = sweepLevel((int32_t)rad[i] - p);
    }
    return true;
}

// ─── J: upstream's Jam tables ────────────────────────────────────────────────
#define J_GROUPS 10
static const uint32_t J_WALK_MS    = (uint32_t)J_GROUPS * SLOT_MS;
#define J_OUTER_STEP 80
#define J_OUTER_MS   (2u * OUTER_SWEEP_COUNT * J_OUTER_STEP)
#define J_HALO_STEP  150
#define J_HALO_MS    (2u * HALO_RING_COUNT * J_HALO_STEP)
#define J_BAR_STEP   600
#define J_BAR_MS     (10u * J_BAR_STEP)
#define J_COL_STEP   150
#define J_COL_MS     (20u * J_COL_STEP)
static const uint32_t J_LEN_MS = MARK_MS + J_WALK_MS + J_OUTER_MS + J_HALO_MS + J_BAR_MS + 2 * J_COL_MS + END_MS;

static void lightBarLevel(int level) {
    for (int j = 0; j < 16 && BAR_LEVELS[level][j] != 0xFF; j++) frame[BAR_LEVELS[level][j]] = 0xFF;
}

static void jamGroup(unsigned g) {
    switch (g) {
        case 0: for (int i = 0; i < 16; i++) frame[i] = 0xFF; break;                 // top digits (and partial 1s)
        case 1: for (int i = 16; i < 32; i++) frame[i] = 0xFF; break;                // bottom digits
        case 2: for (int i = 0; i < HALO_RING_COUNT; i++) frame[HALO_MAP[i]] = 0xFF; break;
        case 3: for (int i = 0; i < HALO_CENTER_COUNT; i++) frame[HALO_MAP[HALO_RING_COUNT + i]] = 0xFF; break;
        case 4: frame[32] = 0xFF; frame[49] = 0xFF; break;                           // bolt and droplet icons
        case 5: for (int i = 0; i < OUTER_SWEEP_COUNT; i++) frame[OUTER_SWEEP[i]] = 0xFF; break;
        case 6: for (int l = 0; l < 10; l++) lightBarLevel(l); break;
        case 7: for (int i = 0; i < 20; i++) frame[LEFT_COL[i]] = 0xFF; break;
        case 8: for (int i = 0; i < 20; i++) frame[RIGHT_COL[i]] = 0xFF; break;
        case 9: for (int i = 0; i < EXTRA_COUNT; i++) frame[EXTRA_LEDS[i]] = 0xFF; break;
    }
}

static bool renderJam(uint32_t t) {
    if (t >= J_LEN_MS) return false;
    if (t < MARK_MS) { drawMarker(t); return true; }
    t -= MARK_MS;
    clearFrame();
    if (t < J_WALK_MS) {
        if ((t % SLOT_MS) < SLOT_ON_MS) jamGroup(t / SLOT_MS);
        return true;
    }
    t -= J_WALK_MS;
    if (t < J_OUTER_MS) { drawComet(OUTER_SWEEP, OUTER_SWEEP_COUNT, (int)(t / J_OUTER_STEP)); return true; }
    t -= J_OUTER_MS;
    if (t < J_HALO_MS)  { drawComet(HALO_MAP, HALO_RING_COUNT, (int)(t / J_HALO_STEP)); return true; }
    t -= J_HALO_MS;
    if (t < J_BAR_MS)   { for (unsigned l = 0; l <= t / J_BAR_STEP; l++) lightBarLevel((int)l); return true; }
    t -= J_BAR_MS;
    if (t < J_COL_MS)   { frame[LEFT_COL[t / J_COL_STEP]] = 0xFF; return true; }
    t -= J_COL_MS;
    if (t < J_COL_MS)   { frame[RIGHT_COL[t / J_COL_STEP]] = 0xFF; return true; }
    return true;                                                                     // closing dark
}

// ─── run ─────────────────────────────────────────────────────────────────────
static bool frameIsDark() {
    for (int i = 0; i < 144; i++) if (frame[i]) return false;
    return true;
}

// Play one sequence on a fixed 40 ms grid (absolute times, so sending a frame does not stretch the schedule).
// false = the switch moved or the battery is low.
static bool play(Band band, bool (*render)(uint32_t)) {
    uint32_t t0 = millis();
    for (uint32_t k = 0; ; k++) {
        if (!render(k * STEP_MS)) return true;
        sendFrame();
        if (frameIsDark()) lbTempService(1000000);             // battery readings only with the LEDs off
        int32_t rem = (int32_t)(t0 + (k + 1) * STEP_MS - millis());
        if (rem > 0 ? !probeWait((uint32_t)rem, band) : (probeBand() != band || !lbPowerOk())) return false;
    }
}

void setup() {
    probeBegin();
}

void loop() {
    if (lbPowerGate()) return;           // low battery: window, or sleep until woken
    Band band = probeBand();
    if (band == BAND_LOW) { probeIdle(); return; }
    probeLedsOn();
    play(band, band == BAND_HIGH ? renderSketch : renderJam);
}
