"""How good are the alerts? Two measurable questions, answered on the emulator.

  false_alarm_test   clean air for many simulated hours: how many alerts fire? (should be zero)
  detection_test     each hazard / fault: is it caught, and how many seconds after it starts?
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import alerts as al
from .config import load_config
from .device import Device
from .world import World

# scenario -> (setup on the world, alert codes that count as a correct detection)
SCENARIOS = {
    "Alcohol spill": (lambda w: _set(w, source="ethanol", strength=1.5, leak_level=0.9), {"gas_danger", "gas_warn", "gas_rising"}),
    "Hydrogen leak": (lambda w: _set(w, source="hydrogen", leak_level=0.9), {"gas_danger", "gas_warn", "gas_rising"}),
    "Ammonia in the room": (lambda w: _set(w, source="ammonia", leak_level=0.35), {"gas_danger", "gas_warn", "gas_rising"}),
    "Sensor wire cut": (lambda w: w.stuck.__setitem__(1, 1e8), {"sensor_dead"}),
    "Frozen sensor": (lambda w: w.stuck.__setitem__(2, 30000.0), {"sensor_flat"}),
    "Noisy power supply": (lambda w: _set(w, noise_mult=8.0), {"noisy"}),
    "Drifting sensors": (lambda w: _set(w, drift_pct_per_h=6.0), {"drift", "ref_shift"}),
    "Wet chamber": (lambda w: _set(w, rh_amb=92.0), {"humid"}),
}


def _set(w, **kw):
    for k, v in kw.items():
        setattr(w, k, v)


def _watch(setup, seconds, seed):
    cfg = load_config()
    w = World(cfg, seed=seed)
    d = Device(w, cfg, "selftest")
    d.skip_warmup()
    for _ in range(int(120 * 1000 / cfg.SAMPLE_MS)):          # reach READY first
        d.tick()
    m = al.LiveMonitor({"vcc": cfg.VCC_SENSOR, "purge_max_s": cfg.PURGE_MAX_S})
    t0 = w.t
    if setup:
        setup(w)
    for _ in range(int(seconds)):
        for _ in range(int(1000 / cfg.SAMPLE_MS)):
            d.tick()
        m.update(w.t, d.state, d.rs, d.ref_rs, d.volts, d.rh, d.temp, d.duty)
    return m, t0


def false_alarm_test(hours=4, seeds=(1, 2, 3)):
    """Returns {"hours": total simulated hours, "alerts": n raised, "per_hour": rate, "titles": [...]}."""
    n, titles = 0, []
    for sd in seeds:
        m, _ = _watch(None, hours * 3600, sd)
        raised = [e for e in m.events if e["event"] == "raised" and e["code"] != "warmup"]
        n += len(raised)
        titles += [e["title"] for e in raised]
    total = hours * len(seeds)
    return {"hours": total, "alerts": n, "per_hour": n / total, "titles": titles}


def detection_test(seeds=(1, 2, 3), seconds=1500):
    """One row per scenario: detected in how many of the seeds and the median delay in seconds."""
    rows = []
    for name, (setup, codes) in SCENARIOS.items():
        delays = []
        for sd in seeds:
            m, t0 = _watch(setup, seconds, sd)
            hit = [e["t"] - t0 for e in m.events if e["event"] == "raised" and e["code"] in codes]
            if hit:
                delays.append(min(hit))
        delays.sort()
        rows.append({"scenario": name, "detected": f"{len(delays)}/{len(seeds)}",
                     "median delay (s)": round(delays[len(delays) // 2]) if delays else None})
    return rows
