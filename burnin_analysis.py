"""Analyse a sensor_test log (burn-in or any long recording).

  pio device monitor | tee burnin.csv        # on the laptop, during the 24 h burn-in
  python burnin_analysis.py burnin.csv --png burnin.png

Reports, per sensor: start and end resistance, drift per hour over the last
6 hours, noise, and whether the sensor looks settled. Lines that are not CSV
data (boot messages, I2C scan) are ignored.
"""
import argparse
import io

import numpy as np
import pandas as pd

COLS = ["ms", "v_mq135", "v_mq3", "v_mq8", "v_mq138",
        "rs_mq135", "rs_mq3", "rs_mq8", "rs_mq138", "temp_c", "rh_pct"]
SENSORS = ["mq135", "mq3", "mq8", "mq138"]


def load(path):
    rows = []
    with open(path, errors="ignore") as f:
        for line in f:
            parts = line.strip().split(",")
            if len(parts) == len(COLS):
                try:
                    rows.append([float(p) for p in parts])
                except ValueError:
                    continue  # header or garbage line
    if not rows:
        raise SystemExit("no data lines found (expected the sensor_test CSV format)")
    df = pd.DataFrame(rows, columns=COLS)
    df["hours"] = (df["ms"] - df["ms"].iloc[0]) / 3.6e6
    return df


def analyse(df, settle_pct_per_h=1.0, last_hours=6.0):
    total_h = df["hours"].iloc[-1]
    out = []
    for s in SENSORS:
        rs = df[f"rs_{s}"]
        first = rs[df["hours"] <= 0.17].median()              # first ~10 min
        last = rs[df["hours"] >= total_h - 0.17].median()     # last ~10 min
        tail = df[df["hours"] >= total_h - last_hours]
        if total_h >= 1 and len(tail) > 100:
            slope = np.polyfit(tail["hours"], tail[f"rs_{s}"], 1)[0]   # ohm per hour
            drift = 100 * slope / tail[f"rs_{s}"].median()
        else:
            drift = np.nan
        minute = (df["hours"] * 60).astype(int)
        noise = (df.groupby(minute)[f"rs_{s}"].std() / df.groupby(minute)[f"rs_{s}"].mean()).median() * 100
        settled = (not np.isnan(drift)) and abs(drift) < settle_pct_per_h and total_h >= 20
        out.append({"sensor": s, "rs_start_ohm": first, "rs_end_ohm": last,
                    "change_%": 100 * (last - first) / first,
                    f"drift_%/h (last {last_hours:g} h)": drift,
                    "noise_%(1min)": noise,
                    "settled": "yes" if settled else ("need 20+ h" if total_h < 20 else "no")})
    return total_h, pd.DataFrame(out)


def plot(df, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(2, 1, figsize=(9, 7), sharex=True)
    for s in SENSORS:
        axes[0].plot(df["hours"], df[f"rs_{s}"] / 1000, label=s, lw=1)
    axes[0].set_ylabel("Rs (kOhm)")
    axes[0].set_yscale("log")
    axes[0].legend(ncol=4)
    axes[0].set_title("Burn-in: sensor resistance")
    axes[1].plot(df["hours"], df["rh_pct"], label="RH %", color="tab:blue")
    ax2 = axes[1].twinx()
    ax2.plot(df["hours"], df["temp_c"], label="Temp C", color="tab:red")
    axes[1].set_ylabel("RH (%)")
    ax2.set_ylabel("Temp (C)")
    axes[1].set_xlabel("hours")
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    print(f"plot saved to {path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("log")
    ap.add_argument("--png")
    args = ap.parse_args()
    df = load(args.log)
    total_h, table = analyse(df)
    print(f"{len(df)} samples over {total_h:.1f} h\n")
    print(table.round(2).to_string(index=False))
    print("\nA sensor is 'settled' when its drift is under 1 %/h after at least 20 h.")
    print("Sensors that are not settled: keep burning in, or check wiring and the load resistor.")
    if args.png:
        plot(df, args.png)


if __name__ == "__main__":
    main()
