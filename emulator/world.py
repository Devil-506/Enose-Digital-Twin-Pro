"""Simulated physical world: breath/gas source, chamber, pumps, MQ sensors, humidity, ADC.

Same equations as firmware/host_test/sim_world.h (the C++ test world), plus switchable faults.
The device never reads this directly: it only sees ADC counts and BME280 values, like real hardware.
"""
import math
import random

from simulator import SENS

# Hypothetical breath signatures for simulated people. Sensitivities of [air/NH3, alcohol, hydrogen, acetone/VOC].
# These are modelling assumptions chosen to be plausible and overlapping, NOT measured physiology.
PROFILES = {
    "breath_healthy":       ([0.10, 0.08, 0.12, 0.10], "Healthy, recently fed: low everything"),
    "breath_ketosis":       ([0.12, 0.08, 0.12, 0.34], "Fasting or ketogenic: acetone-like response high"),
    "breath_fermentation":  ([0.12, 0.14, 0.42, 0.10], "Gut fermentation: hydrogen response high"),
    "breath_infection_like": ([0.30, 0.09, 0.14, 0.16], "Nitrogen/volatile-rich breath: air/ammonia response high"),
}
BREATH = {"breath_fed", "breath_fasted", "breath_hours"} | set(PROFILES)
# breath_hours: breath whose acetone-like response grows with hours_fasted (0-16 h)
EXTRA_GASES = {"hydrogen": [0.05, 0.10, 0.80, 0.05]}   # not in the training classes; used for danger scenarios
SOURCES = list(SENS) + list(EXTRA_GASES) + list(PROFILES) + ["breath_hours", "custom"]
ADC_LSB = 0.000125   # volts per count at ADS1115 GAIN_ONE


class World:
    def __init__(self, cfg, seed=0):
        self.cfg = cfg
        self.rng = random.Random(seed)
        self.t = 0.0                                   # seconds since power-up

        # electronics as they REALLY are (the firmware only knows config.h values)
        self.vcc = 4.97
        self.div_actual = float(cfg.DIV_FACTOR)
        self.rl_actual = [float(x) for x in cfg.RL_OHMS]
        self.rclean = [20000.0, 12000.0, 30000.0, 15000.0]

        # what is being sampled
        self.source = "clean"
        self.custom_sens = [0.2, 0.2, 0.2, 0.2]
        self.strength = 1.0
        self.rh_amb = 45.0
        self.temp_c = 26.5
        self.hours_bias = 0.0                          # person's metabolic offset (hours-equivalent)
        self.hours_fasted = 8.0                        # used by source "breath_hours"
        self.confounder = None                         # "ethanol" (mouthwash) or "acetone" traces on the breath
        self.confounder_level = 0.0                    # fraction of a full headspace bottle
        self.subject_gain = 1.0                        # person-to-person breath variation
        self.day_drift = [0.0] * 4                     # day-to-day sensor sensitivity drift

        # faults
        self.noise_mult = 1.0
        self.drift_pct_per_h = 0.0                     # baseline resistance drift
        self.stuck = [None] * 4                        # fixed resistance (ohm) for a dead sensor
        self.dose_scale = 1.0                          # weak / strong breath pump
        self.purge_scale = 1.0
        self.sens_scale = [1.0] * 4                    # ageing / poisoning: share of sensitivity left per sensor
        self.leak_level = 0.0                          # gas seeping in with pumps off (0-1 of full headspace)

        # state
        self.f = 0.0                                   # gas fraction in chamber
        self.f_rh = 0.0
        self.s = [0.0] * 4
        self.rh = self.rh_amb
        self.rs = [0.0] * 4
        self._compute_rs(0.0)

    # ---- helpers ---------------------------------------------------------------------------
    def gauss(self, sd):
        return self.rng.gauss(0.0, sd)

    @property
    def sens(self):
        if self.source == "custom":
            return self.custom_sens
        if self.source == "breath_hours":
            frac = min(max(self.hours_fasted + self.hours_bias, 0.0), 16.0) / 16.0
            fed, fasted = SENS["breath_fed"], SENS["breath_fasted"]
            return [a + (b - a) * frac for a, b in zip(fed, fasted)]
        if self.source in PROFILES:
            return PROFILES[self.source][0]
        return EXTRA_GASES.get(self.source) or SENS[self.source]

    @property
    def is_breath(self):
        return self.source in BREATH

    def _compute_rs(self, humidity_factor_dev):
        warm = 1.0 + 0.5 * math.exp(-self.t / 60.0)                      # heater warm-up transient
        drift = 1.0 + self.drift_pct_per_h / 100.0 * self.t / 3600.0
        hum = 1.0 - 0.0015 * (self.rh - 45.0)                            # humidity lowers MOX sensitivity
        for i in range(4):
            if self.stuck[i] is not None:
                self.rs[i] = float(self.stuck[i])
            else:
                noise = 1.0 + self.gauss(0.003 * self.noise_mult)
                self.rs[i] = self.rclean[i] * drift * warm * (1.0 - min(self.s[i], 0.95)) * hum * noise

    # ---- physics ---------------------------------------------------------------------------
    def step(self, dt, duty):
        """Advance dt seconds. duty = [dose pump PWM, purge pump PWM] (0-255) as set by the firmware."""
        self.t += dt
        pd = min(duty[0] * self.dose_scale, 255.0) / 255.0
        pp = min(duty[1] * self.purge_scale, 255.0) / 255.0
        if pd > 0:
            self.f += (1.0 - self.f) * (1.0 - math.exp(-dt * pd / 3.0))      # dose pump fills the chamber
        elif pp > 0:
            self.f -= self.f * (1.0 - math.exp(-dt * pp / 12.0))             # purge pump flushes it
        else:
            self.f -= self.f * (1.0 - math.exp(-dt / 90.0))                  # slow leak with pumps off
            if self.leak_level > 0:                                          # gas seeping in from outside
                self.f += (self.leak_level - self.f) * (1.0 - math.exp(-dt / 20.0))
        self.f_rh += (self.f - self.f_rh) * (1.0 - math.exp(-dt / 4.0))
        rh_src = 90.0 if self.is_breath else self.rh_amb + 3.0               # breath is humid
        self.rh = self.rh_amb + self.f_rh * (rh_src - self.rh_amb)

        gain = self.subject_gain if self.is_breath else 1.0
        for i in range(4):
            base = self.sens[i] * self.strength * gain * self.sens_scale[i]
            if self.confounder in SENS and self.is_breath:
                base += SENS[self.confounder][i] * self.confounder_level * self.sens_scale[i]   # e.g. mouthwash on the breath
            target = base * (1.0 + self.day_drift[i]) * self.f
            tau = 3.0 if target > self.s[i] else 25.0
            self.s[i] += (target - self.s[i]) * (1.0 - math.exp(-dt / tau))
        self._compute_rs(0.0)

    # ---- what the device can read ----------------------------------------------------------
    def adc_counts(self, ch):
        v_out = self.vcc * self.rl_actual[ch] / (self.rl_actual[ch] + self.rs[ch])   # MQ module AO pin
        v_adc = v_out / self.div_actual                                                # after the divider
        return int(max(0, min(32767, round(v_adc / ADC_LSB))))

    def bme(self):
        temp = self.temp_c + self.gauss(0.05)
        rh = max(0.0, min(100.0, self.rh + self.gauss(0.15)))
        return temp, rh
