/*
 * pnb_map.h — LED tables for the "pnb" layout (named for pink&blue, the unit it was measured on). Its stock image is
 * upstream's Jam image, but whether it is a repackaged Jam or a third revision is not known, so it is not called "jam".
 *
 * From lb_scan's byte lap on pink&blue (owner's observations, 2026-12-19; docs/hardware/revisions.md). Upstream's
 * matrix_map.h puts the ring at 33..45 and the centre at 46..48; on this unit 45 is an X stroke and the X has four
 * strokes. The ring order below is the numeric order and has not been checked against the physical circle.
 */
#pragma once
#include <stdint.h>

#define LB_PNB_RING_COUNT 12
static const uint8_t LB_PNB_RING[LB_PNB_RING_COUNT] = { 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44 };

#define LB_PNB_CENTER_COUNT 4
static const uint8_t LB_PNB_CENTER[LB_PNB_CENTER_COUNT] = { 45, 46, 47, 48 };
