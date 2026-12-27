// Runs any sketch (-DSKETCH="path") with a low battery and reports whether it reaches STOP.
//   battery_driver idle|hold|busy   hold: the host holds the boot guard; busy: shows back to back, no dark gap
#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>
#include SKETCH

static void hook() {
    if (scbRegs.SCR & SCB_SCR_SLEEPDEEP_Msk) { printf("slept ms=%u lit=%d\n", (unsigned)uwTick, sim.level[PA15] == LOW); exit(0); }
    if (uwTick > 600000) { puts("never slept"); exit(1); }
}

int main(int, char **argv) {
    void* p = mmap((void*)0x1FFF0000, 0x1000, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED_NOREPLACE, -1, 0);
    if (p == MAP_FAILED) { puts("mmap failed"); return 2; }
    sim.vref = 1500;                                   // 3.28 V
    sim.onWfi = hook;
    if (!strcmp(argv[1], "hold")) lbBlock.hold = 1;
    setup();
    if (!strcmp(argv[1], "busy")) {                    // a 120 BPM grid: the next show is due before this one ends
        lbBlock.period_us = 500000;
        lbBlock.anchor_tick = uwTick;
        lbBlock.seq = 2;
    }
    for (;;) loop();
}
