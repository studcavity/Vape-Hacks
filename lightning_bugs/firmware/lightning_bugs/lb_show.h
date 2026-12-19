// Types for the effect table in lightning_bugs.ino. They live in a header because the Arduino
// build puts generated function prototypes above the sketch's own types, so a function that takes
// one of them must see the type from an #include.
#pragma once
#include <stdint.h>

struct ShowCtx { uint32_t k; uint8_t slot, nslots, layout; };            // layout: index into LAYOUTS (which LED numbering)
// One LED numbering (see LAYOUTS in lightning_bugs.ino): the halo ring in clockwise order, the centre cluster, and
// whether LED positions are known (sketch_pos.h).
struct Layout { const uint8_t *ring; uint8_t nring; const uint8_t *center; uint8_t ncenter; bool positions; };
struct Effect {
    uint16_t step_ms;
    uint32_t (*frames)(const ShowCtx &);                   // show length in steps
    void     (*render)(const ShowCtx &);                   // fill `frame` for step c.k
};
