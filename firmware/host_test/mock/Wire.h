#pragma once
#include "Arduino.h"

class TwoWire {
  uint8_t addr = 0;
public:
  void begin() {}
  void beginTransmission(uint8_t a) { addr = a; }
  uint8_t endTransmission() { return (addr == 0x48 || addr == 0x76 || addr == 0x3C) ? 0 : 2; }
};
inline TwoWire Wire;
