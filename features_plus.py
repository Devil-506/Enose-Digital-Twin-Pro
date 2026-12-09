"""Extra features beyond the 24 basic ones, used to test whether richer features help.

The firmware and the basic pipeline keep the 24 features. These are computed on the laptop from the same curves.
"""
import json

import numpy as np
import pandas as pd

from common import FEATURE_NAMES, SENSORS, FS

RATIOS = [("mq138", "mq135"), ("mq8", "mq3"), ("mq3", "mq135"), ("mq138", "mq8")]
GROUPS = {
    "ratios": [f"logratio_{a}_{b}" for a, b in RATIOS],
    "shape": [f"{s}_{k}" for s in SENSORS for k in ("end_frac", "width")],
    "humidity corrected": [f"{s}_peak_hc" for s in SENSORS],
}
EXTRA_NAMES = [n for g in GROUPS.values() for n in g]


def extra_features(curves, base):
    """curves: {sensor: Rs/R0 list}; base: dict of the 24 basic features of the same run."""
    out = {}
    hum = 1.0 - 0.0015 * (base["rh_peak"] - 45.0)
    for s in SENSORS:
        d = 1.0 - np.asarray(curves[s], float)
        pk = max(float(d.max()), 1e-3)
        out[f"{s}_end_frac"] = float(d[-1] / pk)
        out[f"{s}_width"] = float((d >= 0.5 * pk).sum() / FS)
        out[f"{s}_peak_hc"] = float(base[f"{s}_peak"] / max(hum, 0.5))
    for a, b in RATIOS:
        out[f"logratio_{a}_{b}"] = float(np.log(max(base[f"{a}_peak"], 1e-3)) - np.log(max(base[f"{b}_peak"], 1e-3)))
    return out


def add_extra(conn, df):
    """Returns df plus the extra columns, loading each run's curves from the database."""
    rows = []
    for _, r in df.iterrows():
        raw = conn.execute("SELECT curves FROM runs WHERE run_id=?", (r["run_id"],)).fetchone()[0]
        rows.append(extra_features(json.loads(raw), r))
    return pd.concat([df.reset_index(drop=True), pd.DataFrame(rows)], axis=1)
