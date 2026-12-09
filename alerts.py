"""Alerts: anomalies and dangers seen by the sensors.

Two parts, both pure Python (no Streamlit), so they work on the emulator, on the real ESP32 over MQTT,
and on stored runs:

  LiveMonitor   watches the live readings once per second (dead / flat / noisy sensors, drift, gas in the
                chamber, saturation, humidity, temperature, purge problems).
  analyze_run   checks one finished run (no breath, weak response, saturation, bad baseline, slow recovery).

IMPORTANT: MQ sensors are uncalibrated and cross-sensitive. The gas levels here are RELATIVE responses
(1 - Rs/R0), not ppm. These alerts are advisory for a lab prototype. They are NOT a gas-safety device.
"""
from collections import deque

import numpy as np

from common import SENSORS, sensor_label

LEVELS = {"danger": 3, "warning": 2, "info": 1}

THRESHOLDS = {
    "gas_warn": 0.15,        # response (1 - Rs/R0) that means "gas present" while the chamber should be idle
    "gas_danger": 0.40,      # strong gas while idle
    "saturation": 0.93,      # sensor near its limit: reading no longer proportional
    "rise_10s": 0.10,        # response increase within 10 s while idle = sudden gas release
    "noise_rel": 0.008,      # relative noise (std of 1 s steps / sqrt 2) in clean air; normal is about 0.003
    "drift_pct_h": 2.0,      # baseline drift per hour between clean-air references
    "ref_shift": 0.15,       # clean-air reference differs by this much from the first one
    "rh_high": 85.0,         # percent relative humidity in the idle chamber
    "temp_low": 5.0,
    "temp_high": 45.0,
    "flat_s": 45,            # seconds of a perfectly constant reading = flat line
    "volt_margin": 0.05,     # volts from 0 or from the rail = ADC at its limit (cable off or short)
    "vcc": 5.0,
    "purge_max_s": 180,
    "slow_recovery_s": 50.0,
    "min_rh_jump": 8.0,
}

# what to tell the person for each sensor when its gas is high
HAZARD = {
    "mq135": ("Ammonia / air-quality gases", "irritating at high levels. Ventilate the room."),
    "mq3":   ("Alcohol vapour", "flammable. Keep flames and sparks away and ventilate."),
    "mq8":   ("Hydrogen", "flammable gas. No flames or sparks, ventilate, find the source."),
    "mq138": ("Acetone / solvent vapour", "flammable and irritating. Ventilate and check for open solvents."),
}
IDLE_STATES = ("READY", "BASELINE")


def _alert(code, level, title, detail, sensor=None, t=0.0):
    return {"code": code, "sensor": sensor, "level": level, "title": title, "detail": detail,
            "key": f"{code}:{sensor or ''}", "t": float(t)}


def worst(alerts):
    """Highest level among the alerts, or None."""
    return max((a["level"] for a in alerts), key=LEVELS.get, default=None)


def sorted_alerts(alerts):
    return sorted(alerts, key=lambda a: (-LEVELS[a["level"]], a["title"]))


# ===================================================================================================
class LiveMonitor:
    """Call update() once per (simulated or real) second with the device readings.

    update() returns the list of alerts that are active now. `events` is the history (raised / cleared).
    An alert clears only after its condition has been absent for `clear_after` updates (no flicker).
    """

    def __init__(self, thresholds=None, clear_after=3, history_s=600):
        self.th = dict(THRESHOLDS)
        if thresholds:
            self.th.update(thresholds)
        self.clear_after = clear_after
        self.buf = deque(maxlen=history_s)            # (t, [rs x4])
        self.active = {}                              # key -> alert
        self._absent = {}
        self.events = []                              # {"t", "event": raised|cleared, **alert}
        self.baselines = []                           # (t, [ref x4]) at each READY
        self.muted = set()                            # alert keys the person acknowledged and silenced
        self._prev_state = None
        self._purge_start = None
        self._purge_timeout_t = None

    def visible(self):
        """Active alerts that are not muted, most severe first. Muted ones are still logged."""
        return sorted_alerts(a for k, a in self.active.items() if k not in self.muted)

    def mute(self, keys):
        self.muted |= set(keys)

    def unmute_all(self):
        self.muted.clear()

    def events_csv(self):
        import csv
        import io
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["time_s", "event", "level", "code", "sensor", "title", "detail"])
        for e in self.events:
            w.writerow([round(e["t"]), e["event"], e["level"], e["code"], e["sensor"] or "", e["title"], e["detail"]])
        return buf.getvalue()

    # ---- bookkeeping ---------------------------------------------------------------------------
    def reset(self):
        keep = set(self.muted)
        self.__init__(self.th, self.clear_after, self.buf.maxlen)
        self.muted = keep

    def _commit(self, t, conditions):
        keys = set()
        for a in conditions:
            keys.add(a["key"])
            self._absent[a["key"]] = 0
            if a["key"] not in self.active:
                a["t"] = t
                self.active[a["key"]] = a
                self.events.append({"event": "raised", **a})
            else:                                         # keep first-seen time, refresh text and level
                a["t"] = self.active[a["key"]]["t"]
                self.active[a["key"]] = a
        for k in list(self.active):
            if k not in keys:
                self._absent[k] = self._absent.get(k, 0) + 1
                if self._absent[k] >= self.clear_after:
                    self.events.append({"event": "cleared", **{**self.active.pop(k), "t": t}})
                    self._absent.pop(k, None)
        return sorted_alerts(self.active.values())

    # ---- the rules -----------------------------------------------------------------------------
    def update(self, t, state, rs, ref, volts=None, rh=None, temp=None, duty=(0, 0)):
        th, c = self.th, []
        rs = np.asarray(rs, float)
        ref = np.asarray(ref, float)
        self.buf.append((t, rs.copy()))
        idle = state in IDLE_STATES
        resp = 1.0 - rs / ref
        name = lambda s: sensor_label(s)

        if state == "READY" and self._prev_state != "READY":
            self.baselines.append((t, ref.tolist()))
        if state == "READY" and self.baselines and resp.max() < 0.05 and t - self.baselines[-1][0] >= 300:
            self.baselines.append((t, rs.tolist()))      # quiet idle chamber: extra drift sample
        if state == "PURGE" and self._prev_state != "PURGE":
            self._purge_start = t
        if state == "READY" and self._prev_state == "PURGE" and self._purge_start is not None \
                and t - self._purge_start >= th["purge_max_s"] - 2:
            self._purge_timeout_t = t
        if state != "READY":
            self._purge_timeout_t = None if state not in ("PURGE",) else self._purge_timeout_t
        self._prev_state = state

        if state == "WARMUP":
            c.append(_alert("warmup", "info", "Sensors are warming up",
                            "Readings are not reliable until the heaters have settled (about 5 minutes on real hardware)."))

        # sensor electrical faults
        for i, s in enumerate(SENSORS):
            if volts is not None:
                v = volts[i]
                if v <= th["volt_margin"] or v >= th["vcc"] - th["volt_margin"]:
                    c.append(_alert("sensor_dead", "danger", f"{name(s)} sensor: no valid signal",
                                    f"Its voltage is {v:.2f} V, at the limit of the converter. Check the wire, "
                                    "the load resistor and the divider, or the sensor may be dead.", s))
        n = int(th["flat_s"])
        if len(self.buf) >= n:
            last = np.array([r for _, r in list(self.buf)[-n:]])
            rel_std = last.std(axis=0) / last.mean(axis=0)
            moving = (rel_std > 1e-4).sum()
            for i, s in enumerate(SENSORS):
                if rel_std[i] < 1e-7 and moving >= 1 and ("sensor_dead:" + s) not in {a["key"] for a in c}:
                    c.append(_alert("sensor_flat", "warning", f"{name(s)} sensor: flat line",
                                    f"The reading has not changed for {n} s while other sensors move. "
                                    "It may be stuck or disconnected.", s))

        # noise in clean air
        if idle and len(self.buf) >= 30:
            last = np.array([r for _, r in list(self.buf)[-30:]])
            noise = np.diff(last, axis=0).std(axis=0) / np.sqrt(2) / last.mean(axis=0)
            for i, s in enumerate(SENSORS):
                if noise[i] > th["noise_rel"] and noise[i] > 0:
                    c.append(_alert("noisy", "warning", f"{name(s)} sensor: noisy signal",
                                    f"Noise is {noise[i]:.1%} (normal is about 0.3%). Check the wiring, the power "
                                    "supply and nearby motors.", s))

        # gas in the chamber while it should be idle
        if idle:
            for i, s in enumerate(SENSORS):
                gname, advice = HAZARD[s]
                if resp[i] >= th["gas_danger"]:
                    c.append(_alert("gas_danger", "danger", f"{gname}: high level in the chamber",
                                    f"Relative response {resp[i]:.2f} while idle (leak or contaminated air). {advice}",
                                    s))
                elif resp[i] >= th["gas_warn"]:
                    c.append(_alert("gas_warn", "warning", f"{gname}: detected while idle",
                                    f"Relative response {resp[i]:.2f}. The chamber should be in clean air: "
                                    "look for a leak, solvent or contaminated air.", s))
            if len(self.buf) >= 10:
                old = self.buf[-10][1]
                rise = (1.0 - rs / ref) - (1.0 - old / ref)
                for i, s in enumerate(SENSORS):
                    if rise[i] >= th["rise_10s"]:
                        c.append(_alert("gas_rising", "danger", f"{HAZARD[s][0]}: rising fast",
                                        f"Response up by {rise[i]:.2f} in 10 s. Sudden release near the device. "
                                        f"{HAZARD[s][1]}", s))
        # saturation in any state
        for i, s in enumerate(SENSORS):
            if resp[i] >= th["saturation"]:
                c.append(_alert("saturated", "warning", f"{name(s)} sensor: saturated",
                                "The reading is at its limit, so it is no longer proportional to the gas. "
                                "Use a weaker sample.", s))

        # baseline: drift and shifts between clean-air references
        if len(self.baselines) >= 2:
            (t0, r0), (t1, r1) = self.baselines[0], self.baselines[-1]
            r0, r1 = np.array(r0), np.array(r1)
            shift = r1 / r0 - 1.0
            hours = (t1 - t0) / 3600.0
            for i, s in enumerate(SENSORS):
                if abs(shift[i]) >= th["ref_shift"]:
                    c.append(_alert("ref_shift", "warning", f"{name(s)}: clean-air reference moved {shift[i]:+.0%}",
                                    "Compared with the first reference. Contaminated room air, a wet sensor or "
                                    "strong drift. Re-run the purge in clean air.", s))
                elif t1 - t0 >= 600 and abs(shift[i]) >= 0.015 and abs(shift[i] / hours * 100) >= th["drift_pct_h"]:
                    c.append(_alert("drift", "warning", f"{name(s)} sensor: baseline drifting",
                                    f"About {shift[i] / hours * 100:+.1f} % per hour. Models trained on earlier days "
                                    "will degrade. Use a daily clean-air reference.", s))

        # environment
        if rh is not None and idle and rh >= th["rh_high"]:
            c.append(_alert("humid", "warning", "Chamber is very humid",
                            f"{rh:.0f} % relative humidity while idle. Condensation lowers sensor sensitivity. "
                            "Purge longer or dry the tubing."))
        if temp is not None and (temp < th["temp_low"] or temp > th["temp_high"]):
            c.append(_alert("temperature", "warning", "Temperature out of range",
                            f"{temp:.1f} C. MQ sensors are specified for roughly -10 to 50 C and their response "
                            "shifts with temperature."))
        if self._purge_timeout_t is not None:
            c.append(_alert("purge_timeout", "warning", "Chamber did not settle after purging",
                            "The purge ran to its time limit. Check the purge pump, tubing, a leak, or a drifting sensor."))
        return self._commit(t, c)


# ===================================================================================================
def analyze_run(run, thresholds=None):
    """Alerts for one finished run (payload dict as published on enose/<id>/run or a DB row rebuilt from it)."""
    th = dict(THRESHOLDS)
    if thresholds:
        th.update(thresholds)
    out = []
    label = str(run.get("label", ""))
    curves = {s: np.asarray(run["curves"][s], float) for s in SENSORS}
    delta = {s: 1.0 - curves[s] for s in SENSORS}
    peaks = {s: float(delta[s].max()) for s in SENSORS}
    rh_jump = float(run.get("rh_peak", 0.0)) - float(run.get("rh_base", 0.0))
    is_breath = label.startswith("breath")

    ok = run.get("meta", {}).get("breath_ok") if "meta" in run else run.get("breath_ok")
    if is_breath and (ok is False or (ok is None and rh_jump < th["min_rh_jump"])):
        out.append(_alert("no_breath", "warning", "No breath detected in this run",
                          f"Humidity rose only {rh_jump:.1f} % (breath normally gives 8 % or more). "
                          "The person may not have exhaled into the tube, or the pump or tube is blocked. "
                          "Do not use this run for training."))
    for s in SENSORS:
        if np.ptp(curves[s]) < 1e-4:
            out.append(_alert("sensor_dead", "danger", f"{sensor_label(s)} sensor: flat during the run",
                              "The curve never moved. Dead, stuck or disconnected sensor.", s))
        elif peaks[s] >= th["saturation"]:
            out.append(_alert("saturated", "warning", f"{sensor_label(s)} sensor: saturated",
                              f"Peak response {peaks[s]:.2f}. Use a weaker sample or a shorter dose.", s))
        if abs(1.0 - curves[s][0]) > 0.06:
            out.append(_alert("bad_baseline", "warning", f"{sensor_label(s)}: baseline moved before the dose",
                              f"First sample is {curves[s][0]:.2f} of the clean-air value (expected 1.00). "
                              "Gas or drift between the reference and the dose.", s))
    if label not in ("clean", "unlabeled") and max(peaks.values()) < 0.02 and not any(
            a["code"] == "sensor_dead" for a in out):
        out.append(_alert("no_response", "warning", "No sensor reacted at all",
                          "Blocked tube, empty bottle, weak pump or all sensors unplugged."))
    if label == "clean" and max(peaks.values()) >= th["gas_warn"]:
        s = max(peaks, key=peaks.get)
        out.append(_alert("dirty_air", "warning", "The 'clean' reference reacted",
                          f"{sensor_label(s)} peaked at {peaks[s]:.2f}. The room air or chamber is contaminated, "
                          "so this reference is not clean."))
    for s in SENSORS:
        d = delta[s]
        if peaks[s] > 0.05:
            pk = int(d.argmax())
            tail = d[pk:]
            below = np.where(tail <= 0.1 * peaks[s])[0]
            if not len(below) and (len(tail) / 5.0) >= th["slow_recovery_s"]:
                out.append(_alert("slow_recovery", "info", f"{sensor_label(s)}: slow recovery",
                                  "The sensor had not returned to baseline by the end of the run. "
                                  "Increase the purge time between runs.", s))
    if float(run.get("rh_base", 0.0)) >= th["rh_high"] - 10:
        out.append(_alert("humid", "warning", "Humid baseline",
                          f"Baseline humidity was {run['rh_base']:.0f} %. The response will be reduced."))
    return sorted_alerts(out)


def summarize(alerts):
    """One line for tables."""
    if not alerts:
        return "ok"
    return "; ".join(f"{a['level']}: {a['title']}" for a in alerts[:3])
