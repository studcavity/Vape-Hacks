// Runs the real lb_scan.ino under the fake Arduino: boot, then one scan lap. Usage: scan_driver BAND (1 = MID/bit lap, 2 = HIGH/byte lap)
// Prints every change of the frame buffer as "t=<ms> lit=<n> val=<max> bytes=<a,b,c>" and the lap's result.
#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>
#include "../../firmware/lb_scan/lb_scan.ino"

static uint8_t prev[144];
static void hook() {
    if (memcmp(prev, frame, 144) == 0) return;
    memcpy(prev, frame, 144);
    int lit = 0, mx = 0;
    for (int i = 0; i < 144; i++) if (frame[i]) { lit++; if (frame[i] > mx) mx = frame[i]; }
    printf("t=%lu lit=%d val=%d bytes=", (unsigned long)uwTick, lit, mx);
    bool first = true;
    for (int i = 0; i < 144 && lit <= 16; i++) if (frame[i]) { printf(first ? "%d" : ",%d", i); first = false; }
    printf("\n");
}

int main(int argc, char **argv) {
    // The sketch reads the chip UID and temperature calibration from fixed flash addresses.
    void* m = mmap((void*)0x1FFF0000, 0x1000, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED_NOREPLACE, -1, 0);
    if (m == MAP_FAILED) { puts("mmap failed"); return 2; }
    *(volatile uint16_t*)LB_TSCAL1_ADDR = 1400; *(volatile uint16_t*)LB_TSCAL2_ADDR = 1700;
    Band band = (Band)atoi(argv[1]);
    sim.pa2 = band == BAND_HIGH ? 3000 : 1000;
    sim.onWfi = hook;
    setup();
    printf("boot_done t=%lu\n", (unsigned long)uwTick);
    probeLedsOn();
    bool done = scanLap(band);
    printf("lap_done=%d t=%lu\n", done, (unsigned long)uwTick);
    return 0;
}
