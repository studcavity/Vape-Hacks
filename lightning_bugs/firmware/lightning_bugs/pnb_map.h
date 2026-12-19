/*
 * pnb_map.h — LED tables for the "pnb" layout (named for pink&blue, the unit it was measured on). Its stock image is
 * upstream's Jam image, but whether it is a repackaged Jam or a third revision is not known, so it is not called "jam".
 *
 * From lb_scan's byte lap on pink&blue (owner's observations, 2026-12-19; docs/hardware/revisions.md). Upstream's
 * matrix_map.h puts the ring at 33..45 and the centre at 46..48; on this unit 45 is an X stroke and the X has four
 * strokes. The ring bytes run COUNTERCLOCKWISE as they rise (owner's observation), so the table lists them from 44
 * down to 33 to be clockwise like the sketch layout's ring; where the circle starts has not been checked.
 */
#pragma once
#include <stdint.h>

#define LB_PNB_RING_COUNT 12
static const uint8_t LB_PNB_RING[LB_PNB_RING_COUNT] = { 44, 43, 42, 41, 40, 39, 38, 37, 36, 35, 34, 33 };

#define LB_PNB_CENTER_COUNT 4
static const uint8_t LB_PNB_CENTER[LB_PNB_CENTER_COUNT] = { 45, 46, 47, 48 };
