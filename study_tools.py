"""Study tools: does the platform meet the specification's success criteria, and what would real data change?

- repeatability_study : same sample measured many times -> spread in % (specification: under 10 %)
- criteria_scorecard  : pass / fail against the specification targets
- sensor_ablation     : what does each MQ sensor add? (budget question)
- interval_coverage   : does the "90 % interval" for the fasting time really cover 90 % of new people?
- drift_report / retrain_simulation : is today's clean air unlike earlier days, and how often to retrain?
- tune_emulator       : adjust the simulator's sensor sensitivities to match a few real runs
All of it runs on emulated data until real runs are in the database; the numbers then become real.
"""
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import balanced_accuracy_score
from sklearn.model_selection import GroupKFold, StratifiedKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

import analysis
from common import CONTEXT, FEATURE_NAMES, SENSORS, extract_features
from emulator.campaign import run_campaign, wait_until
from emulator.config import load_config
from emulator.device import Device
from emulator.world import World

TARGET_CV_PCT = 10.0
TARGET_BALANCED_ACC = 0.75
GAS_LABELS = ("clean", "ethanol", "acetone", "ammonia")


def _clf():
    return make_pipeline(StandardScaler(), LogisticRegression(max_iter=3000))


def _cv_balanced(X, y, groups, folds=5):
    """Balanced accuracy, validated by subject when there are 3+ subjects, else stratified."""
    y = np.asarray(y)
    if len(set(groups)) >= 3:
        cv, kw = GroupKFold(min(folds, len(set(groups)))), {"groups": groups}
    else:
        cv, kw = StratifiedKFold(min(folds, int(pd.Series(y).value_counts().min()))), {}
    pred = cross_val_predict(_clf(), X, y, cv=cv, **kw)
    return float(balanced_accuracy_score(y, pred))


# ---- repeatability -------------------------------------------------------------------------------------


def repeatability_study(n_repeats=15, source="breath_fasted", seed=0, cfg=None, progress=None):
    """One fixed sample (same strength, humidity, person, day), measured n_repeats times on the virtual device.
    Only the electronic noise and the pump/timing changes are left, so this is the best case for repeatability."""
    cfg = cfg or load_config()
    world = World(cfg, seed=seed)
    dev = Device(world, cfg, "repeat")
    dev.skip_warmup()
    world.source, world.strength, world.rh_amb, world.temp_c = source, 1.0, 45.0, 26.5
    world.subject_gain, world.day_drift = 1.0, [0.0] * 4
    if source == "breath_hours":
        world.hours_fasted = 10.0
    rows = []
    for k in range(int(n_repeats)):
        if not wait_until(dev, lambda: dev.state == "READY"):
            raise RuntimeError("virtual device never became READY")
        dev.handle({"cmd": "start", "subject": "R1", "label": source, "day": "D1", "ts": 1766000000 + k * 600})
        if not wait_until(dev, lambda: bool(dev.outbox)):
            raise RuntimeError("virtual device never finished the run")
        for run in dev.pop_runs():
            rows.append(extract_features(run["curves"], run["temp"], run["rh_base"], run["rh_peak"]))
        if progress:
            progress(k + 1, n_repeats)
    df = pd.DataFrame(rows)
    table = []
    for s_ in SENSORS:
        for feat in ("peak", "auc"):
            v = df[f"{s_}_{feat}"].to_numpy(float)
            m = float(v.mean())
            table.append({"sensor": s_, "feature": feat, "mean": m, "sd": float(v.std(ddof=1)),
                          "cv_pct": float(100 * v.std(ddof=1) / m) if m > 0.02 else float("nan")})
    t = pd.DataFrame(table)
    worst = float(t["cv_pct"].max()) if t["cv_pct"].notna().any() else float("nan")
    return {"table": t, "n": int(n_repeats), "worst_cv_pct": worst, "source": source,
            "passed": bool(worst < TARGET_CV_PCT)}


# ---- scorecard -----------------------------------------------------------------------------------------


def fed_fasted_accuracy(df):
    """Balanced accuracy of fed vs fasted breath on people the model has not seen (runs with a confounder left out)."""
    d = df[df["label"].isin(["breath_fed", "breath_fasted"])]
    if "confounder" in d:
        d = d[d["confounder"].isna() | (d["confounder"] == "")]
    if len(d) < 16 or d["label"].nunique() < 2 or d["subject"].nunique() < 3:
        return None
    return {"acc": _cv_balanced(d[FEATURE_NAMES].to_numpy(), d["label"].to_numpy(), d["subject"].to_numpy()),
            "n": len(d), "n_subjects": int(d["subject"].nunique())}


def criteria_scorecard(df, repeat=None, emulated=True):
    """Rows: criterion, target, measured, status ('pass' / 'fail' / 'not measured'), note."""
    rows = []
    if repeat is None:
        rows.append(("Repeatability", f"under {TARGET_CV_PCT:.0f} %", "", "not measured",
                     "Run the repeatability test below (needs the same sample many times)."))
    else:
        rows.append(("Repeatability", f"under {TARGET_CV_PCT:.0f} %", f"{repeat['worst_cv_pct']:.1f} % (worst sensor)",
                     "pass" if repeat["passed"] else "fail", f"{repeat['n']} repeats of {repeat['source']}."))
    ff = fed_fasted_accuracy(df)
    if ff is None:
        rows.append(("Fed vs fasted breath, balanced accuracy", f"at least {TARGET_BALANCED_ACC:.0%}", "", "not measured",
                     "Needs 16+ breath_fed / breath_fasted runs from 3+ people."))
    else:
        rows.append(("Fed vs fasted breath, balanced accuracy", f"at least {TARGET_BALANCED_ACC:.0%}", f"{ff['acc']:.0%}",
                     "pass" if ff["acc"] >= TARGET_BALANCED_ACC else "fail",
                     f"{ff['n']} runs, {ff['n_subjects']} people, validated by subject, runs with mouthwash left out."))
    out = pd.DataFrame(rows, columns=["criterion", "target", "measured", "status", "note"])
    out.attrs["emulated"] = bool(emulated)
    return out


# ---- sensor ablation -----------------------------------------------------------------------------------


def sensor_ablation(df):
    """Gas identification and fed-vs-fasted accuracy with each sensor removed, and with each sensor alone."""
    gas = df[df["label"].isin(GAS_LABELS)]
    gas = gas[gas["label"].map(gas["label"].value_counts()) >= 4]
    breath = df[df["label"].isin(["breath_fed", "breath_fasted"])]
    if "confounder" in breath:
        breath = breath[breath["confounder"].isna() | (breath["confounder"] == "")]
    do_gas = gas["label"].nunique() >= 2
    do_breath = len(breath) >= 16 and breath["label"].nunique() == 2
    if not (do_gas or do_breath):
        raise ValueError("need gas runs (Campaign, stage A) or breath_fed / breath_fasted runs (stage B)")
    subsets = [("all four sensors", list(SENSORS))]
    subsets += [(f"without {s_}", [x for x in SENSORS if x != s_]) for s_ in SENSORS]
    subsets += [(f"{s_} only", [s_]) for s_ in SENSORS]
    rows = []
    for name, keep in subsets:
        cols = [f for f in FEATURE_NAMES if f.split("_")[0] in keep or f in CONTEXT]
        row = {"sensors used": name, "kept": ", ".join(keep), "n_features": len(cols)}
        row["gas identification"] = _cv_balanced(gas[cols].to_numpy(), gas["label"].to_numpy(),
                                                 gas["subject"].to_numpy()) if do_gas else np.nan
        row["fed vs fasted"] = _cv_balanced(breath[cols].to_numpy(), breath["label"].to_numpy(),
                                            breath["subject"].to_numpy()) if do_breath else np.nan
        rows.append(row)
    return pd.DataFrame(rows)


# ---- interval coverage ---------------------------------------------------------------------------------


def interval_coverage(df, coverage=0.9, folds=5):
    """Split-conformal check of the fasting-time interval: in each outer fold the interval half-width q is the
    `coverage` quantile of out-of-subject errors on the training people; it is then tried on new people."""
    d = analysis._breath(df)
    d = d[d["hours_fasted"].notna()]
    if len(d) < 30 or d["subject"].nunique() < 4:
        raise ValueError("need 30+ breath runs with hours_fasted from 4+ people (Campaign: multi-day timelines)")
    X = analysis._log_features(d).to_numpy()
    y = d["hours_fasted"].astype(float).to_numpy()
    g = d["subject"].to_numpy()
    mk = lambda: make_pipeline(StandardScaler(), Ridge(alpha=1.0))
    covered, widths, errs = [], [], []
    for tr_i, te_i in GroupKFold(min(folds, len(set(g)))).split(X, y, g):
        inner = cross_val_predict(mk(), X[tr_i], y[tr_i], groups=g[tr_i], cv=GroupKFold(min(5, len(set(g[tr_i])))))
        q = float(np.quantile(np.abs(y[tr_i] - inner), coverage))
        p = np.clip(mk().fit(X[tr_i], y[tr_i]).predict(X[te_i]), 0, 16)
        e = np.abs(y[te_i] - p)
        covered += list(e <= q)
        errs += list(e)
        widths.append(2 * q)
    return {"coverage": float(np.mean(covered)), "target": coverage, "mean_width_h": float(np.mean(widths)),
            "mae_h": float(np.mean(errs)), "n": len(covered), "n_subjects": int(len(set(g)))}


# ---- drift ---------------------------------------------------------------------------------------------


def drift_report(df, z_alarm=2.5):
    """Per day, how far the clean-air runs are from the first day (in standard deviations of the first day's
    spread; a floor avoids false alarms from tiny spreads). Flags days that deserve a re-baseline / retrain."""
    c = df[df["label"] == "clean"].copy()
    if c["day"].nunique() < 2:
        raise ValueError("need clean-air runs from 2+ days (Campaign, stage A)")
    days = sorted(c["day"].unique())
    cols = [f"{s_}_{f}" for s_ in SENSORS for f in ("peak", "auc")] + ["rh_base"]
    ref = c[c["day"] == days[0]][cols]
    mu, sd = ref.mean(), np.maximum(ref.std(ddof=0), 0.5 * ref.abs().mean() + 0.01)
    rows = []
    for d_ in days:
        sub = c[c["day"] == d_][cols]
        z = ((sub.mean() - mu) / sd)
        row = {"day": d_, "runs": len(sub)}
        row.update({k: float(z[k]) for k in cols})
        row["worst z"] = float(z.abs().max())
        row["flag"] = bool(row["worst z"] > z_alarm and d_ != days[0])
        rows.append(row)
    return pd.DataFrame(rows)


def retrain_simulation(df, labels=("breath_fed", "breath_fasted"), warmup_days=2):
    """Accuracy on each later day: a model trained only on the first days vs one retrained on everything before."""
    d = df[df["label"].isin(labels)]
    days = sorted(d["day"].unique())
    if len(days) <= warmup_days:
        raise ValueError("need runs from more days than the warm-up period")
    rows = []
    for k in range(warmup_days, len(days)):
        te = d[d["day"] == days[k]]
        base, late = d[d["day"].isin(days[:warmup_days])], d[d["day"].isin(days[:k])]
        if len(te) < 3 or base["label"].nunique() < 2 or late["label"].nunique() < 2:
            continue
        accs = []
        for train in (base, late):
            m = _clf().fit(train[FEATURE_NAMES].to_numpy(), train["label"].to_numpy())
            accs.append(float((m.predict(te[FEATURE_NAMES].to_numpy()) == te["label"].to_numpy()).mean()))
        rows.append({"day": days[k], "runs": len(te), "never retrained": accs[0], "retrained daily": accs[1]})
    if not rows:
        raise ValueError("not enough runs per day to test")
    return pd.DataFrame(rows)


# ---- tuning the emulator to real runs ------------------------------------------------------------------


def _mean_peaks(payloads):
    acc = {}
    for p in payloads:
        f = extract_features(p["curves"], p["temp"], p["rh_base"], p["rh_peak"])
        acc.setdefault(p["label"], []).append([f[f"{s_}_peak"] for s_ in SENSORS])
    return {k: np.mean(v, axis=0) for k, v in acc.items()}


def tune_emulator(real_df, labels=None, iters=6, runs_per=4, seed=0, cfg=None, progress=None):
    """Find per-sensor sensitivity scales so that the simulated mean peak response matches the real runs.
    Only sensitivity is tuned (not noise, time constants or drift): compare the curves by eye afterwards."""
    cfg = cfg or load_config()
    d = real_df[real_df["label"] != "unlabeled"]
    avail = d["label"].value_counts()
    labels = [lab for lab in (labels or avail.index) if avail.get(lab, 0) >= 3]
    if not labels:
        raise ValueError("need 3+ real runs of at least one label")
    real = {lab: np.array([d[d["label"] == lab][f"{s_}_peak"].mean() for s_ in SENSORS]) for lab in labels}
    scales = np.ones(4)

    def simulate(sc):
        pay = run_campaign({lab: runs_per for lab in labels}, seed=seed, n_subjects=3, n_days=2, cfg=cfg,
                           world_setup=lambda w: setattr(w, "sens_scale", [float(x) for x in sc]))
        return _mean_peaks(pay)

    def mismatch(sim):
        e = [abs(np.log(real[lab][i] / sim[lab][i])) for lab in labels for i in range(4)
             if 0.03 < real[lab][i] < 0.9 and sim[lab][i] > 0.01]
        return float(np.mean(e)) if e else float("nan")

    before = simulate(scales)
    err_before, sim = mismatch(before), before
    for it in range(int(iters)):
        step = []
        for i in range(4):
            r = [np.log(real[lab][i] / sim[lab][i]) for lab in labels
                 if 0.03 < real[lab][i] < 0.9 and sim[lab][i] > 0.01]
            step.append(np.exp(np.clip(np.mean(r), -1.5, 1.5)) if r else 1.0)
        scales = np.clip(scales * np.array(step), 0.05, 3.0)
        sim = simulate(scales)
        if progress:
            progress(it + 1, iters)
    rows = [{"label": lab, "sensor": s_, "real peak": float(real[lab][i]), "emulator before": float(before[lab][i]),
             "emulator after": float(sim[lab][i])} for lab in labels for i, s_ in enumerate(SENSORS)]
    return {"scales": [float(x) for x in scales], "error_before": err_before, "error_after": mismatch(sim),
            "table": pd.DataFrame(rows), "labels": labels}


# ---- plain-language readings ---------------------------------------------------------------------------


def _id(t):
    return t


def interpret_repeat(r, T=_id):
    s = T(f"Worst spread over {r['n']} repeats: {r['worst_cv_pct']:.1f}% (target under {TARGET_CV_PCT:.0f}%).")
    s += " " + (T("The target is met.") if r["passed"] else T("The target is not met: check the pump timing, the tubing and the sensor warm-up."))
    return s + " " + T("The emulator has only electronic noise, so real sensors will be worse: this is the best case.")


def interpret_ablation(t, T=_id):
    full = t.iloc[0]
    out = []
    for col, name in (("gas identification", "gas identification"), ("fed vs fasted", "fed vs fasted")):
        if t[col].isna().all():
            continue
        drops = t.iloc[1:5].assign(loss=lambda x: full[col] - x[col]).sort_values("loss")
        weakest, strongest = drops.iloc[0], drops.iloc[-1]
        if weakest["loss"] <= 0.02:
            out.append(T(f"For {name}, {weakest['sensors used']} costs {max(weakest['loss'], 0):.0%}: that sensor adds almost nothing here."))
        out.append(T(f"For {name}, {strongest['sensors used']} costs {strongest['loss']:.0%}: the most useful sensor."))
    out.append(T("This is on emulated data: the emulator decides which sensors matter, so repeat it on real data before dropping any part."))
    return " ".join(out)


def interpret_interval(r, T=_id):
    ok = abs(r["coverage"] - r["target"]) <= 0.07
    s = T(f"The interval was built to cover {r['target']:.0%} of cases; on new people it covered {r['coverage']:.0%} (mean width {r['mean_width_h']:.1f} h).")
    return s + " " + (T("That is honest: you can read the band as 'about 9 times in 10'.") if ok else
                      (T("It covers fewer than promised: read the band as optimistic.") if r["coverage"] < r["target"] else
                       T("It covers more than promised: the band is wider than it needs to be.")))


def interpret_drift(d, T=_id):
    n = int(d["flag"].sum())
    if n == 0:
        return T("No day looks different from the first day in the clean-air runs.")
    days = ", ".join(d[d["flag"]]["day"].astype(str))
    return T(f"{n} day(s) look different from the first day ({days}): measure clean air first on those days and consider retraining.")


def interpret_retrain(r, T=_id):
    a, b = r["never retrained"].mean(), r["retrained daily"].mean()
    s = T(f"Never retrained: {a:.0%} on later days; retrained daily: {b:.0%}.")
    return s + " " + (T("Retraining pays off: schedule it.") if b - a > 0.03 else T("Retraining changes little here, so drift is not a problem in this data."))


def interpret_tuning(t, T=_id):
    s = T(f"The average mismatch between real and simulated peaks went from {t['error_before']:.0%} to {t['error_after']:.0%} (in log terms).")
    return s + " " + T("Use the scales in the sidebar sliders; noise, timing and drift are not tuned, so compare the curves by eye as well.")
