// Runs pieces of the real lb_sweep.ino under the fake Arduino.
//   sweep_driver render S|J      prints "len=<ms>" then, per 40 ms step, "t:byte=level,byte=level,..."
//   sweep_driver play S|J        plays the whole sequence through play(); prints result and elapsed ms
//   sweep_driver switch S|J      moves the slide switch to LOW 5 s in; prints result and elapsed ms
//   sweep_driver lowbatt S|J     the supply reads 3.28 V; prints result, elapsed ms and whether the policy latched
#include <stdio.h>
#include <string.h>
#include "../../firmware/lb_sweep/lb_sweep.ino"

static uint32_t switchAt = 0;
static void hook() { if (switchAt && uwTick >= switchAt) sim.pa2 = 5; }

int main(int argc, char **argv) {
    bool S = argv[2][0] == 'S';
    bool (*render)(uint32_t) = S ? renderSketch : renderJam;
    uint32_t len = S ? S_LEN_MS : J_LEN_MS;
    if (!strcmp(argv[1], "render")) {
        printf("len=%u\n", (unsigned)len);
        for (uint32_t t = 0; render(t); t += STEP_MS) {
            printf("%u:", (unsigned)t);
            bool first = true;
            for (int i = 0; i < 144; i++) if (frame[i]) { printf(first ? "%d=%d" : ",%d=%d", i, frame[i]); first = false; }
            printf("\n");
        }
        return 0;
    }
    sim.pa2 = 1000;                                   // MID band
    Band band = BAND_MID;
    if (!strcmp(argv[1], "switch")) { switchAt = 5000; sim.onWfi = hook; }
    if (!strcmp(argv[1], "lowbatt")) sim.vref = 1500;
    uint32_t t0 = uwTick;
    bool done = play(band, render);
    printf("done=%d elapsed=%u latched=%d\n", done, (unsigned)(uwTick - t0), lbPower.latched);
    return 0;
}
