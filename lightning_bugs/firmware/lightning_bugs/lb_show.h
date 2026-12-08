// Types for the effect table in lightning_bugs.ino. They live in a header because the Arduino
// build puts generated function prototypes above the sketch's own types, so a function that takes
// one of them must see the type from an #include.
#pragma once
#include <stdint.h>

struct ShowCtx { uint32_t k; uint8_t slot, nslots; };
struct Effect {
    uint16_t step_ms;
    uint32_t (*frames)(const ShowCtx &);                   // show length in steps
    void     (*render)(const ShowCtx &);                   // fill `frame` for step c.k
};
