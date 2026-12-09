#pragma once
// Sensor helpers shared by sensor_test.cpp and main.cpp (include from ONE .cpp per build).
#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_ADS1X15.h>
#include <Adafruit_BME280.h>
#include "config.h"

static Adafruit_ADS1115 ads;
static Adafruit_BME280 bme;
static bool adsOk = false, bmeOk = false;

[[maybe_unused]] static void i2cScan() {
  Serial.println("I2C scan:");
  for (uint8_t a = 1; a < 127; a++) {
    Wire.beginTransmission(a);
    if (Wire.endTransmission() == 0) Serial.printf("  found 0x%02X\n", a);
  }
}

static bool initSensors() {
  Wire.begin();
  adsOk = ads.begin(ADS_ADDR);
  if (adsOk) {
    ads.setGain(GAIN_ONE);                      // +/-4.096 V range, inputs stay below 3.3 V
    ads.setDataRate(RATE_ADS1115_128SPS);
  }
  bmeOk = bme.begin(BME_ADDR_1) || bme.begin(BME_ADDR_2);
  return adsOk && bmeOk;
}

// Voltage at the MQ analog output (undoing the divider).
static float mqVolts(uint8_t ch) {
  int16_t raw = ads.readADC_SingleEnded(ch);
  return ads.computeVolts(raw) * DIV_FACTOR;
}

// Sensor resistance from the voltage divider formed with the module's load resistor.
static float rsFromVolts(uint8_t i, float v) {
  if (v < 0.02f) v = 0.02f;
  if (v > VCC_SENSOR - 0.02f) v = VCC_SENSOR - 0.02f;
  return RL_OHMS[i] * (VCC_SENSOR - v) / v;
}

static void readRs(float rs[4], float volts[4] = nullptr) {
  for (uint8_t i = 0; i < 4; i++) {
    float v = mqVolts(i);
    if (volts) volts[i] = v;
    rs[i] = rsFromVolts(i, v);
  }
}
