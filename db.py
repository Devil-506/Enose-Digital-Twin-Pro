"""SQLite storage: one row per measurement run (raw curves + features + labels)."""
import json
import math
import sqlite3
import time

import pandas as pd

from common import SENSORS, extract_features

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT UNIQUE,
    ts REAL,
    device TEXT,
    subject TEXT,
    day TEXT,
    label TEXT,
    meta TEXT,
    curves TEXT,
    features TEXT
)
"""


def connect(path="enose.db"):
    conn = sqlite3.connect(path)
    conn.execute(SCHEMA)
    return conn


def _free_run_id(conn, run_id, curves_json):
    """Same id + same curves = the same run sent twice (safe to replace).
    Same id + different curves = a different run that collided: keep both, never overwrite data."""
    n, cand = 1, run_id
    while True:
        row = conn.execute("SELECT curves FROM runs WHERE run_id=?", (cand,)).fetchone()
        if row is None or row[0] == curves_json:
            return cand
        n += 1
        cand = f"{run_id}-dup{n}"


def origin_for(device, meta):
    origin = meta.get("origin")
    if origin in ("simulated", "hardware"):
        return origin
    return "simulated" if str(device).startswith(("emu", "sim")) else "unknown"


def _finite_numeric(value):
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(value)
    except (OverflowError, ValueError):
        return False


def validate_run(payload):
    if not isinstance(payload, dict) or not isinstance(payload.get("run_id"), str) or not payload["run_id"].strip():
        raise ValueError("invalid run ID")
    curves = payload.get("curves")
    if not isinstance(curves, dict) or set(curves) != set(SENSORS):
        raise ValueError("run must contain all four sensor curves")
    for curve in curves.values():
        if not isinstance(curve, list) or not 1 <= len(curve) <= 10000 or not all(type(v) in (int, float) and _finite_numeric(v) for v in curve):
            raise ValueError("sensor curves must contain finite numeric samples")
    if len({len(c) for c in curves.values()}) != 1:
        raise ValueError("sensor curves must have equal length")
    for key in ("temp", "rh_base", "rh_peak"):
        if not _finite_numeric(payload.get(key)):
            raise ValueError(f"invalid {key}")
    if not isinstance(payload.get("meta", {}), dict):
        raise ValueError("invalid run metadata")


def save_run(conn, payload):
    """payload: dict published on enose/<id>/run (see README for the format)."""
    validate_run(payload)
    curves_json = json.dumps(payload["curves"])
    run_id = _free_run_id(conn, payload["run_id"], curves_json)
    feats = extract_features(
        payload["curves"], payload["temp"], payload["rh_base"], payload["rh_peak"]
    )
    meta = {k: payload[k] for k in ("temp", "rh_base", "rh_peak") if k in payload}
    meta.update(payload.get("meta", {}))
    origin = origin_for(payload.get("device", "unknown"), meta)
    meta["origin"] = origin
    # Never silently add known simulation runs to a real/unknown dataset, or vice versa.
    existing = {origin_for(d, json.loads(m or "{}")) for d, m in conn.execute("SELECT DISTINCT device, meta FROM runs")}
    if existing and existing != {origin}:
        raise ValueError(f"Data origin mismatch: {origin} run, database contains {', '.join(sorted(existing))}. Use a separate database.")
    conn.execute(
        "INSERT OR REPLACE INTO runs (run_id, ts, device, subject, day, label, meta, curves, features)"
        " VALUES (?,?,?,?,?,?,?,?,?)",
        (
            run_id,
            payload.get("ts", time.time()),
            payload.get("device", "unknown"),
            payload.get("subject", "unknown"),
            payload["day"] if payload.get("day") not in (None, "", "unknown") else time.strftime("%Y-%m-%d"),
            payload.get("label", "unlabeled"),
            json.dumps(meta),
            curves_json,
            json.dumps(feats),
        ),
    )
    conn.commit()


def load_runs(conn):
    """Returns a DataFrame: metadata columns + one column per feature."""
    df = pd.read_sql_query(
        "SELECT run_id, ts, device, subject, day, label, meta, features FROM runs ORDER BY ts", conn
    )
    if df.empty:
        return df
    feats = pd.DataFrame([json.loads(f) for f in df["features"]])
    meta = pd.DataFrame([json.loads(m) if m else {} for m in df["meta"]])
    df["origin"] = [origin_for(d, json.loads(m or "{}")) for d, m in zip(df["device"], df["meta"])]
    for col in ("breath_ok", "confounder", "hours_fasted", "clock", "events", "note"):     # optional run information
        df[col] = meta[col] if col in meta else None
    return pd.concat([df.drop(columns=["features", "meta"]), feats], axis=1)


def load_curves(conn, run_id):
    row = conn.execute("SELECT curves FROM runs WHERE run_id=?", (run_id,)).fetchone()
    return json.loads(row[0]) if row else None


def backup(path, keep=5):
    """Copy the database next to itself in backups/ (timestamped). Keeps the newest `keep` copies. Returns the path."""
    import os
    import shutil
    import time
    if not os.path.exists(path):
        return None
    folder = os.path.join(os.path.dirname(os.path.abspath(path)), "backups")
    os.makedirs(folder, exist_ok=True)
    stem = os.path.splitext(os.path.basename(path))[0]
    dest = os.path.join(folder, f"{stem}-{time.strftime('%Y%m%d-%H%M%S')}.db")
    n = 1
    while os.path.exists(dest):                         # two backups within one second
        dest = os.path.join(folder, f"{stem}-{time.strftime('%Y%m%d-%H%M%S')}-{n}.db")
        n += 1
    shutil.copy2(path, dest)
    old = sorted(f for f in os.listdir(folder) if f.startswith(stem + "-"))
    for f in old[:-keep]:
        os.remove(os.path.join(folder, f))
    return dest
