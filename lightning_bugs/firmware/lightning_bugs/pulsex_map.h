/*
 * pulsex_map.h — LED tables the light show uses, verified on the Pulse X canary.
 *
 * Upstream's matrix_map.h (still here, still used by the lb_sweep "J" probe) was written for the Pulse X Jam and does not match a
 * Pulse X below byte 16. These come from the third-party sketch's numbering, which the lb_scan spot checks (bytes 16, 28,
 * 40) and the lb_sweep "S" sequence (every region and sweep coherent) confirmed on the canary.
 * See docs/display/pulsex-sketch-layout.md and pulsex-sketch-coords.csv.
 *
 * One byte is one LED and its value is its brightness (docs/display/pulsex-sketch-layout.md).
 */
#pragma once
#include <stdint.h>

// The halo: 14 LEDs round the X logo, clockwise from the top.
#define LB_RING_COUNT 14
static const uint8_t LB_RING[LB_RING_COUNT] = { 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 56, 57, 58, 59 };

// The X logo in the middle of the halo: 12 strokes.
#define LB_CENTER_COUNT 12
static const uint8_t LB_CENTER[LB_CENTER_COUNT] = { 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27 };
