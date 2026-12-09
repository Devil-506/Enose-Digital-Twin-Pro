#pragma once
// Simulated physical world for the host-side test: chamber gas, pumps, MQ sensors, humidity.
// The firmware never sees this directly; it only talks to the mock ADS1115 / BME280 / pumps.
#include <cmath>
#include <cstdint>
#include <random>
#include <string>
#include <utility>
#include <vector>
#include "config.h"

struct World {
  // classes: 0 clean, 1 ethanol, 2 acetone, 3 ammonia, 4 breath_fed, 5 breath_fasted
  static constexpr double SENS[6][4] = {
      {0.02, 0.02, 0.02, 0.02}, {0.25, 0.70, 0.20, 0.35}, {0.15, 0.20, 0.10, 0.60},
      {0.60, 0.10, 0.05, 0.15}, {0.10, 0.08, 0.12, 0.10}, {0.12, 0.08, 0.12, 0.22}};

  uint32_t ms = 0;
  int duty[2] = {0, 0};              // PWM written by the firmware: [0] dose pump, [1] purge pump
  int cls = 0;                       // what the "person / bottle" currently contains
  double strength = 1.0;             // concentration of that source
  double rh_amb = 45.0, temp_c = 26.5;
  double vcc = 4.97;                 // real 5 V rail (firmware assumes VCC_SENSOR = 5.0)
  double rclean[4] = {20000, 12000, 30000, 15000};

  double f = 0, f_rh = 0;            // gas fraction in chamber, lagged fraction for humidity
  double s[4] = {0, 0, 0, 0};        // sensor responses (1 - Rs/R0 at constant humidity)
  double rh = 45.0;
  double rs[4] = {20000, 12000, 30000, 15000};

  std::mt19937 rng{42};
  std::vector<std::pair<std::string, std::string>> published;   // (topic, payload)

  double gauss(double sd) { return std::normal_distribution<double>(0.0, sd)(rng); }

  void step(double dt) {
    ms += (uint32_t)(dt * 1000.0 + 0.5);
    double t = ms / 1000.0;
    double pd = duty[0] / 255.0, pp = duty[1] / 255.0;
    if (pd > 0)       f += (1.0 - f) * (1.0 - std::exp(-dt * pd / 3.0));    // dose pump fills chamber
    else if (pp > 0)  f -= f * (1.0 - std::exp(-dt * pp / 12.0));           // purge pump flushes it
    else              f -= f * (1.0 - std::exp(-dt / 90.0));                // slow leak when closed
    f_rh += (f - f_rh) * (1.0 - std::exp(-dt / 4.0));
    double rh_src = (cls >= 4) ? 90.0 : rh_amb + 3.0;                       // breath is humid
    rh = rh_amb + f_rh * (rh_src - rh_amb);
    double hum = 1.0 - 0.0015 * (rh - 45.0);                                // humidity confounder
    for (int i = 0; i < 4; i++) {
      double target = SENS[cls][i] * strength * f;
      double tau = target > s[i] ? 3.0 : 25.0;
      s[i] += (target - s[i]) * (1.0 - std::exp(-dt / tau));
      double warm = 1.0 + 0.5 * std::exp(-t / 60.0);                        // heater warm-up transient
      rs[i] = rclean[i] * warm * (1.0 - std::min(s[i], 0.95)) * hum * (1.0 + gauss(0.003));
    }
  }
};

constexpr double World::SENS[6][4];
inline World g_world;
