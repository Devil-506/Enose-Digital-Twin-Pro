#pragma once
// Mock ADS1115: converts the simulated sensor resistance into the voltage the real
// divider chain (MQ module RL, then 10k/20k divider) would present at the ADS input.
#include "Wire.h"
#include "../sim_world.h"

typedef enum { GAIN_TWOTHIRDS = 0, GAIN_ONE = 1, GAIN_TWO = 2 } adsGain_t;
#define RATE_ADS1115_128SPS (0x0080)

class Adafruit_ADS1115 {
public:
  bool begin(uint8_t = 0x48, TwoWire * = &Wire) { return true; }
  void setGain(adsGain_t) {}
  void setDataRate(uint16_t) {}
  int16_t readADC_SingleEnded(uint8_t ch) {
    double v_out = g_world.vcc * RL_OHMS[ch] / (RL_OHMS[ch] + g_world.rs[ch]);   // MQ AO pin
    double v_adc = v_out / DIV_FACTOR;                                             // after divider
    long raw = std::lround(v_adc / 0.000125);                                      // 125 uV per count at GAIN_ONE
    return (int16_t)std::max(0L, std::min(raw, 32767L));
  }
  float computeVolts(int16_t counts) { return counts * 0.000125f; }
};
