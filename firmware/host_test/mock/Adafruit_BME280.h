#pragma once
#include "Wire.h"
#include "../sim_world.h"

class Adafruit_BME280 {
public:
  bool begin(uint8_t a = 0x77, TwoWire * = &Wire) { return a == 0x76 || a == 0x77; }
  float readTemperature() { return (float)g_world.temp_c; }
  float readHumidity() { return (float)g_world.rh; }
};
