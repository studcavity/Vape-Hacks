/*
 * lb_config.h — per-unit hardware configuration kept in flash.
 *
 * A unit's LED layout (docs/hardware/revisions.md) is a property of its hardware, not of the show, so it must be known
 * before the first sync: the boot spinner and the "not synced" blink already draw LEDs. `lb_flash.py set-layout NAME`
 * writes a 16-byte record to its own flash sector, well above the firmware (the tool refuses a firmware image that would
 * reach it); this file reads it. No record, or a damaged one, means layout 0 (sketch), the behaviour before layouts.
 *
 *   word 0  LB_CONFIG_MAGIC ("LBLY")      word 2  ~layout id (a cheap check against a torn write)
 *   word 1  layout id                     word 3  reserved, 0
 *
 * The firmware only ever READS this address; it never erases or writes flash.
 */
#pragma once
#include <stdint.h>

#ifndef LB_CONFIG_PTR                       // tests point this at a RAM array (tests/fake_arduino/Arduino.h)
#define LB_CONFIG_PTR ((const volatile uint32_t *)0x0800E000u)     // = CONFIG_ADDR in host/lb_catalog.py
#endif
#define LB_CONFIG_MAGIC 0x594C424Cu                                // bytes 4C 42 4C 59

static inline uint8_t lbConfigLayout(void) {
    const volatile uint32_t *w = LB_CONFIG_PTR;
    uint32_t magic = w[0], id = w[1], inv = w[2];
    if (magic != LB_CONFIG_MAGIC || id > 0xFFu || inv != ~id) return 0;
    return (uint8_t)id;
}
