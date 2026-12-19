/*
 * jam_map.h — LED tables for the "jam" layout: the units whose stock image is upstream's Jam image (pink&blue).
 *
 * From lb_scan's byte lap on pink&blue (owner's observations, 2026-12-19; docs/hardware/revisions.md). Upstream's
 * matrix_map.h puts the ring at 33..45 and the centre at 46..48; on this unit 45 is an X stroke and the X has four
 * strokes. The ring order below is the numeric order and has not been checked against the physical circle.
 */
#pragma once
#include <stdint.h>

#define LB_JAM_RING_COUNT 12
static const uint8_t LB_JAM_RING[LB_JAM_RING_COUNT] = { 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44 };

#define LB_JAM_CENTER_COUNT 4
static const uint8_t LB_JAM_CENTER[LB_JAM_CENTER_COUNT] = { 45, 46, 47, 48 };
