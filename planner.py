"""Sample-size planner: how many volunteers does the study need?

Simulates studies of growing size on the emulator, repeats each size a few times, and scores
fed-vs-fasted classification and the fasting-time estimate with subject-grouped cross-validation.
The spread between repeats is the point: a small study can look good or bad by luck.
"""
import os
import tempfile

import numpy as np
import pandas as pd

import analysis
import db
from emulator import load_config, run_campaign


def _frame(runs):
    path = os.path.join(tempfile.mkdtemp(), "plan.db")
    conn = db.connect(path)
    for r in runs:
        db.save_run(conn, r)
    df = db.load_runs(conn)
    conn.close()
    return df


def sample_size_study(subject_counts=(3, 5, 8, 12, 16), reps=3, runs_per_subject=12, seed=0, cfg=None, progress=None):
    cfg = cfg or load_config()
    rows, k, total = [], 0, len(subject_counts) * reps
    for n in subject_counts:
        accs, maes = [], []
        for r in range(reps):
            runs = run_campaign({"breath_hours": n * runs_per_subject}, seed=seed + 1000 * n + r, n_subjects=n,
                                n_days=4, cfg=cfg, confounder_rate=0.2)
            df = _frame(runs)
            accs.append(analysis.stress_tests(df)["leakage"]["by_subject"])
            try:
                maes.append(analysis.ketone_model(df)["mae_h"])
            except ValueError:
                pass
            k += 1
            if progress:
                progress(k, total)
        rows.append({"n_subjects": n, "n_runs": n * runs_per_subject, "acc_mean": float(np.mean(accs)),
                     "acc_sd": float(np.std(accs)), "mae_mean": float(np.mean(maes)) if maes else np.nan,
                     "mae_sd": float(np.std(maes)) if maes else np.nan})
    return pd.DataFrame(rows)
