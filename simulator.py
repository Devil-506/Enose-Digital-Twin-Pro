"""Fake e-nose: generates realistic-looking runs so you can build and test the
whole laptop pipeline before the hardware arrives.

Examples:
  python simulator.py --db enose.db --runs-per-class 30        # write straight to SQLite
  python simulator.py --mqtt localhost --runs-per-class 5      # publish like the real device
"""
import argparse
import json
import time

import numpy as np

from common import DOSE_S, FS, MEASURE_S, SENSORS

# Sensitivity of [mq135, mq3, mq8, mq138] to each class (response = 1 - Rs/R0).
# Deliberately overlapping, like real MOX sensors.
SENS = {
    "clean":         [0.02, 0.02, 0.02, 0.02],
    "ethanol":       [0.25, 0.70, 0.20, 0.35],
    "acetone":       [0.15, 0.20, 0.10, 0.60],
    "ammonia":       [0.60, 0.10, 0.05, 0.15],
    "breath_fed":    [0.10, 0.08, 0.12, 0.10],
    "breath_fasted": [0.12, 0.08, 0.12, 0.22],
}
BREATH = {"breath_fed", "breath_fasted"}


def make_run(rng, label, subject, day, subject_gain, day_drift, run_no):
    n = int(MEASURE_S * FS)
    t = np.arange(n) / FS
    is_breath = label in BREATH
    temp = rng.normal(27, 1.5)
    rh_base = rng.normal(45, 6)
    rh_peak = rh_base + (rng.normal(35, 5) if is_breath else rng.normal(3, 1))
    # humidity lowers MOX sensitivity
    rh_factor = 1.0 - 0.004 * (rh_peak - 60)
    conc = rng.lognormal(0, 0.25)
    gain = subject_gain if is_breath else 1.0
    curves = {}
    for i, s in enumerate(SENSORS):
        amp = SENS[label][i] * conc * gain * rh_factor * (1 + day_drift[i])
        tau_r = max(1.0, rng.normal(3, 0.3))
        tau_d = max(5.0, rng.normal(25, 3))
        rise = 1 - np.exp(-t / tau_r)
        d = np.where(
            t <= DOSE_S,
            amp * rise,
            amp * (1 - np.exp(-DOSE_S / tau_r)) * np.exp(-(t - DOSE_S) / tau_d),
        )
        d = d + rng.normal(0, 0.008, n) + np.cumsum(rng.normal(0, 0.0005, n))
        curves[s] = np.round(1 - d, 4).tolist()
    return {
        "run_id": f"{subject}-{day}-{label}-{run_no}",
        "ts": time.time(),
        "device": "sim",
        "meta": {"origin": "simulated"},
        "subject": subject,
        "day": day,
        "label": label,
        "temp": round(float(temp), 2),
        "rh_base": round(float(rh_base), 2),
        "rh_peak": round(float(rh_peak), 2),
        "curves": curves,
    }


def generate(runs_per_class, subjects=6, days=5, seed=0):
    rng = np.random.default_rng(seed)
    subject_gain = {f"S{i+1}": rng.lognormal(0, 0.2) for i in range(subjects)}
    day_drift = {f"D{d+1}": rng.normal(0, 0.06, len(SENSORS)) for d in range(days)}
    run_no = 0
    for label in SENS:
        for _ in range(runs_per_class):
            subj = f"S{rng.integers(1, subjects + 1)}"
            day = f"D{rng.integers(1, days + 1)}"
            run_no += 1
            yield make_run(rng, label, subj, day, subject_gain[subj], day_drift[day], run_no)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs-per-class", type=int, default=30)
    ap.add_argument("--db", help="write runs directly to this SQLite file")
    ap.add_argument("--mqtt", help="MQTT broker host to publish to (topic enose/sim/run)")
    ap.add_argument("--delay", type=float, default=0.0, help="seconds between runs")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    if not args.db and not args.mqtt:
        ap.error("give --db and/or --mqtt")

    conn = client = None
    if args.db:
        import db
        conn = db.connect(args.db)
    if args.mqtt:
        import paho.mqtt.client as mqtt
        try:
            client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        except AttributeError:  # paho-mqtt 1.x
            client = mqtt.Client()
        client.connect(args.mqtt, 1883)
        client.loop_start()

    count = 0
    for payload in generate(args.runs_per_class, seed=args.seed):
        if conn is not None:
            db.save_run(conn, payload)
        if client is not None:
            client.publish("enose/sim/run", json.dumps(payload), qos=1)
        count += 1
        if args.delay:
            time.sleep(args.delay)
    print(f"generated {count} runs")
    if client is not None:
        time.sleep(0.5)
        client.loop_stop()


if __name__ == "__main__":
    main()
