// The unit's flash config record (lb_config.h) and what the sketch does with it at boot. Usage: config_driver W0 W1 W2 W3
// (the four config words, hex). Prints the layout the sketch ends up with and what the boot spinner draws.
#include <stdio.h>
#include <stdlib.h>
#include "../../firmware/lightning_bugs/lightning_bugs.ino"

int main(int argc, char **argv) {
    for (int i = 0; i < 4 && i + 1 < argc; i++) sim.config[i] = (uint32_t)strtoul(argv[i + 1], nullptr, 16);
    applyConfiguredLayout();
    printf("cfg_layout=%u block_layout=%u state_layout=%u\n", (unsigned)lbConfigLayout(),
           (unsigned)(lbBlock.show_cfg >> 24), (unsigned)(lbS.show_cfg >> 24));
    const Layout &L = layoutNow();
    printf("nring=%u ncenter=%u\n", (unsigned)L.nring, (unsigned)L.ncenter);
    guardSpinner(0);                                   // the boot indicator, first step
    printf("spinner=");
    for (int i = 0, first = 1; i < 144; i++) if (frame[i]) { printf(first ? "%d" : ",%d", i); first = 0; }
    printf("\n");
    clearFrame();
    { const Layout &M = layoutNow(); for (int i = 0; i < M.ncenter; i++) frame[M.center[i]] = 0xFF; }     // what unsyncedBlink lights
    printf("blink=");
    for (int i = 0, first = 1; i < 144; i++) if (frame[i]) { printf(first ? "%d" : ",%d", i); first = 0; }
    printf("\n");
    return 0;
}
