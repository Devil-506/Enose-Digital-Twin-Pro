"""Attach your lab notes (session log) to runs already in the database.

Fill session_log_template.csv during the sessions (one row per run, with the run_id shown on the
device log / dashboard), then:

  python attach_labels.py session_log.csv --db enose.db

Columns subject, day and label overwrite the run's values when filled in. Every other column
(hours_fasted, coffee_h_ago, mouthwash_h_ago, notes ...) is stored with the run as extra information;
`hours_fasted` feeds the ketone score and `confounder` (e.g. ethanol) feeds the confounder stress test.
"""
import argparse
import json

import pandas as pd

import db

CORE = ("subject", "day", "label")


def attach(csv_path, db_path):
    df = pd.read_csv(csv_path, dtype=str).fillna("")
    if "run_id" not in df:
        raise SystemExit("the CSV needs a run_id column")
    conn = db.connect(db_path)
    updated = missing = 0
    for _, row in df.iterrows():
        run_id = row["run_id"].strip()
        if not run_id or run_id.startswith("example"):
            continue
        cur = conn.execute("SELECT meta FROM runs WHERE run_id=?", (run_id,)).fetchone()
        if cur is None:
            missing += 1
            continue
        meta = json.loads(cur[0]) if cur[0] else {}
        for col, val in row.items():
            if col == "run_id" or col in CORE or val == "":
                continue
            try:
                meta[col] = float(val)
            except ValueError:
                meta[col] = val
        sets, args = ["meta=?"], [json.dumps(meta)]
        for col in CORE:
            if row.get(col, "") != "":
                sets.append(f"{col}=?")
                args.append(row[col])
        conn.execute(f"UPDATE runs SET {', '.join(sets)} WHERE run_id=?", args + [run_id])
        updated += 1
    conn.commit()
    return updated, missing


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--db", default="enose.db")
    args = ap.parse_args()
    updated, missing = attach(args.csv, args.db)
    print(f"updated {updated} runs; {missing} run_ids not found in {args.db}")


if __name__ == "__main__":
    main()
