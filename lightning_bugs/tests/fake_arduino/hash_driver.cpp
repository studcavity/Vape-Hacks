// Runs the real lb_hash.ino under the fake Arduino: boot, then one run of 8 scenes. Usage: hash_driver BAND (2 = HIGH/left pane, 1 = MID/right pane)
// Prints every change of the frame buffer as "t=<ms> bytes=<byte>:<value>,..." and the run's result.
#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>
#include "../../firmware/lb_hash/lb_hash.ino"

static uint8_t prev[144];
static void hook() {
    if (memcmp(prev, frame, 144) == 0) return;
    memcpy(prev, frame, 144);
    printf("t=%lu bytes=", (unsigned long)uwTick);
    bool first = true;
    for (int i = 0; i < 144; i++) if (frame[i]) { printf(first ? "%d:%d" : ",%d:%d", i, frame[i]); first = false; }
    printf("\n");
}

int main(int argc, char **argv) {
    void* m = mmap((void*)0x1FFF0000, 0x1000, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED_NOREPLACE, -1, 0);
    if (m == MAP_FAILED) { puts("mmap failed"); return 2; }
    *(volatile uint16_t*)LB_TSCAL1_ADDR = 1400; *(volatile uint16_t*)LB_TSCAL2_ADDR = 1700;
    Band band = (Band)atoi(argv[1]);
    sim.pa2 = band == BAND_HIGH ? 3000 : 1000;
    sim.onWfi = hook;
    setup();
    printf("boot_done t=%lu\n", (unsigned long)uwTick);
    probeLedsOn();
    bool done = hashRun(band == BAND_HIGH ? PANE_LEFT : PANE_RIGHT, band);
    printf("run_done=%d t=%lu\n", done, (unsigned long)uwTick);
    return 0;
}
