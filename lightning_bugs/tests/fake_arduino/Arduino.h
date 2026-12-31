// A just-enough Arduino/CMSIS stand-in to compile firmware/lightning_bugs/lightning_bugs.ino natively
// (g++, host CPU) and drive setup()/loop() under a simulated clock. Used only by tests/test_lightning_bugs_sketch.py.
// Time stands still except where the sketch sleeps: __WFI() and delay() advance uwTick (the HAL millisecond tick).
#pragma once
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

extern "C" { inline volatile uint32_t uwTick = 0; }

#define INPUT 0
#define OUTPUT 1
#define INPUT_PULLUP 2
#define LOW 0
#define HIGH 1
#define CHANGE 1
#define RISING 2
#define FALLING 3
#define PA2 2
#define PA9 9
#define PA12 12
#define PA15 15
#define PF0 32
#define AVREF 100
#define ATEMP 101

struct GpioRegs { volatile uint32_t BSRR; };
struct PwrRegs { volatile uint32_t CR1; };
struct ScbRegs { volatile uint32_t SCR; };
inline GpioRegs gpioaRegs; inline PwrRegs pwrRegs; inline ScbRegs scbRegs;
#define GPIOA (&gpioaRegs)
#define PWR (&pwrRegs)
#define SCB (&scbRegs)
#define PWR_CR1_LPR (1u << 0)
#define SCB_SCR_SLEEPDEEP_Msk (1u << 2)

struct Sim {
    int level[64] = {};
    void (*onWfi)() = nullptr;              // called after every simulated 1 ms tick
    unsigned long wfiCalls = 0;
    bool detached = false;                  // detachInterrupt() was called
    uint32_t vref = 1260;                   // VREFINT counts: 1260 -> supply 3.9 V; 1500 -> 3.28 V (battery low)
    uint32_t pa2 = 1500;                    // slide switch ADC counts (mid band by default)
    volatile uint32_t config[4] = {};       // the unit's flash config record (lb_config.h)
};
inline Sim sim;
#define LB_CONFIG_PTR (sim.config)

inline void tick() { uwTick = uwTick + 1; if (sim.onWfi) sim.onWfi(); }
inline void __WFI() { tick(); }
inline void __disable_irq() {}
inline void __enable_irq() {}
inline uint32_t millis() { return uwTick; }
inline void delay(uint32_t ms) { while (ms--) tick(); }
inline void delayMicroseconds(uint32_t) {}
inline void pinMode(int, int) {}
inline void digitalWrite(int pin, int v) { sim.level[pin] = v; }
inline int digitalRead(int pin) { return sim.level[pin]; }
inline int digitalPinToInterrupt(int pin) { return pin; }
inline void attachInterrupt(int, void (*)(), int) {}
inline void detachInterrupt(int) { sim.detached = true; }
inline void analogReadResolution(int) {}
inline uint32_t analogRead(uint32_t ch) { return ch == AVREF ? sim.vref : ch == PA2 ? sim.pa2 : 1500; }   // VREFINT 1.2 V -> supply 3.9 V
