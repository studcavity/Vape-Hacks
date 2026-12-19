// Renders effects from the real lightning_bugs.ino frame by frame. Usage: effects_driver EFFECT NSLOTS [LAYOUT [dump]]
// Prints "step_ms=N frames=N" then, per step k and slot s, "k s lit brightest". With `dump`, each line is followed by
// "frame <k> <s> <144 two-digit hex values>" (the whole frame), which the simulator's tests compare against.
#include <stdio.h>
#include <stdlib.h>
#include "../../firmware/lightning_bugs/lightning_bugs.ino"

int main(int argc, char **argv) {
    unsigned effect = atoi(argv[1]), nslots = atoi(argv[2]), layout = argc > 3 ? atoi(argv[3]) : 0;
    ShowCtx c;
    bool touched[144] = {};
    lbS.show_cfg = effect | (0u << 8) | (nslots << 16) | (layout << 24);
    const Effect &e = currentEffect(c);
    printf("step_ms=%u frames=%u\n", e.step_ms, (unsigned)e.frames(c));
    for (unsigned s = 0; s < (nslots ? nslots : 1); s++) {
        lbS.show_cfg = effect | (s << 8) | (nslots << 16) | (layout << 24);
        const Effect &es = currentEffect(c);
        for (unsigned k = 0; k < es.frames(c); k++) {
            c.k = k;
            es.render(c);
            unsigned lit = 0, mx = 0;
            for (int i = 0; i < 144; i++) { if (frame[i]) { lit++; touched[i] = true; } if (frame[i] > mx) mx = frame[i]; }
            printf("%u %u %u %u\n", k, s, lit, mx);
            if (argc > 4) {
                printf("frame %u %u ", k, s);
                for (int i = 0; i < 144; i++) printf("%02x", frame[i]);
                printf("\n");
            }
        }
    }
    printf("bytes=");
    for (int i = 0, first = 1; i < 144; i++) if (touched[i]) { printf(first ? "%d" : ",%d", i); first = 0; }
    printf("\n");
    return 0;
}
