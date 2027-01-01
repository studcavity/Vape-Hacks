// Runs any sketch (-DSKETCH="path") with a low battery and reports whether it reaches STOP.
//   battery_driver idle|hold|busy|moved|healthy
//     hold: the host holds the boot guard; busy: shows back to back, no dark gap; moved: the switch was moved a lot
//     before the battery ran low; healthy: a hold on a good battery, which must stay held
#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>
#include SKETCH

static bool healthy;

static void hook() {
    if (healthy && uwTick > 300000) { puts("held"); exit(0); }
    if (scbRegs.SCR & SCB_SCR_SLEEPDEEP_Msk) { printf("slept ms=%u lit=%d detached=%d\n", (unsigned)uwTick, sim.level[PA15] == LOW, sim.detached); exit(0); }
    if (uwTick > 600000) { puts("never slept"); exit(1); }
}

int main(int, char **argv) {
    void* p = mmap((void*)0x1FFF0000, 0x1000, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED_NOREPLACE, -1, 0);
    if (p == MAP_FAILED) { puts("mmap failed"); return 2; }
    healthy = !strcmp(argv[1], "healthy");
    sim.vref = healthy ? 1260 : 1500;                  // 3.9 V or 3.28 V
    sim.onWfi = hook;
    if (healthy || !strcmp(argv[1], "hold")) lbBlock.hold = 1;
    setup();
    if (healthy) { puts("hold dropped"); return 1; }
    if (!strcmp(argv[1], "moved")) for (int i = 0; i < 10; i++) onSwitchWake();
    if (!strcmp(argv[1], "busy")) {                    // a 120 BPM grid: the next show is due before this one ends
        lbBlock.period_us = 500000;
        lbBlock.anchor_tick = uwTick;
        lbBlock.seq = 2;
    }
    for (;;) loop();
}
