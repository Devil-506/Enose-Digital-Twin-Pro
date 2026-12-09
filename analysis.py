"""Analysis helpers for the platform (pure functions, usable from notebooks and from bench.py).

- pca_projection / fingerprint : look at the data before trusting any model
- stress_tests                 : does the accuracy survive new people, new days, mouthwash on the breath?
- ketone_model / indices       : pathway-level scores from the specification (section 6)
- build_report                 : a Markdown summary you can paste into your report
"""
import warnings

import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import balanced_accuracy_score, confusion_matrix, mean_absolute_error, r2_score
from sklearn.model_selection import GroupKFold, StratifiedKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from common import FEATURE_NAMES, SENSORS

warnings.filterwarnings("ignore", message="y_pred contains classes not in y_true")


def _clf():
    return make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000))


# ---- exploring --------------------------------------------------------------------------------------
def pca_projection(df):
    """2-D PCA of the 24 features. Returns (DataFrame with PC1, PC2 + metadata, explained variance)."""
    X = StandardScaler().fit_transform(df[FEATURE_NAMES].to_numpy())
    pca = PCA(n_components=2).fit(X)
    xy = pca.transform(X)
    out = df[["run_id", "label", "subject", "day"]].copy()
    out["confounder"] = df["confounder"].fillna("none") if "confounder" in df else "none"
    out["PC1"], out["PC2"] = xy[:, 0], xy[:, 1]
    return out, pca.explained_variance_ratio_


def fingerprint(df):
    """Mean peak response of each sensor per label: the 'smell signature' of each class."""
    cols = [f"{s}_peak" for s in SENSORS]
    fp = df.groupby("label")[cols].mean()
    fp.columns = SENSORS
    return fp


# ---- stress tests -----------------------------------------------------------------------------------
def _score(y, pred):
    return float(balanced_accuracy_score(y, pred))


def stress_tests(df):
    """Three questions a sceptical examiner would ask. Each entry has `ok` and either numbers or `why`."""
    X = df[FEATURE_NAMES].to_numpy()
    y = df["label"].to_numpy()
    groups = df["subject"].to_numpy()
    out = {}

    # 1. leakage: a random split puts the same person in train and test
    min_count = pd.Series(y).value_counts().min()
    n_groups = len(set(groups))
    if min_count >= 2 and n_groups >= 2:
        rnd = cross_val_predict(_clf(), X, y, cv=StratifiedKFold(min(5, min_count), shuffle=True, random_state=0))
        grp = cross_val_predict(_clf(), X, y, groups=groups, cv=GroupKFold(min(5, n_groups)))
        out["leakage"] = {"ok": True, "random_split": _score(y, rnd), "by_subject": _score(y, grp)}
    else:
        out["leakage"] = {"ok": False, "why": "need at least 2 runs per class and 2 subjects"}

    # 2. drift: train on the early days, test on the later days
    days = sorted(df["day"].unique())
    if len(days) >= 2:
        early = set(days[: len(days) // 2 or 1])
        tr = df["day"].isin(early).to_numpy()
        te = ~tr
        if set(y[te]) <= set(y[tr]) and len(set(y[tr])) >= 2:
            model = _clf().fit(X[tr], y[tr])
            pred = model.predict(X[te])
            out["drift"] = {"ok": True, "train_days": sorted(early), "test_days": [d for d in days if d not in early],
                            "score": _score(y[te], pred), "n_train": int(tr.sum()), "n_test": int(te.sum())}
        else:
            out["drift"] = {"ok": False, "why": "the later days contain classes not seen in the early days"}
    else:
        out["drift"] = {"ok": False, "why": "need runs from at least 2 different days"}

    # 3. confounders: train on clean runs, test on runs with mouthwash or similar on the breath.
    #    Only the classes that actually have confounded runs take part (e.g. the two breath classes).
    conf = df["confounder"].notna().to_numpy() if "confounder" in df else np.zeros(len(df), bool)
    if conf.any():
        tr = (~conf) & np.isin(y, list(set(y[conf])))
        te = conf
        if tr.sum() >= 4 and set(y[te]) <= set(y[tr]) and len(set(y[tr])) >= 2:
            model = _clf().fit(X[tr], y[tr])
            pred = model.predict(X[te])
            labels = sorted(set(y[tr]))
            out["confounder"] = {"ok": True, "score": _score(y[te], pred), "n_test": int(te.sum()),
                                 "kinds": sorted(set(df.loc[conf, "confounder"])), "labels": labels,
                                 "confusion": confusion_matrix(y[te], pred, labels=labels)}
        else:
            out["confounder"] = {"ok": False, "why": "too few clean runs of the confounded classes to train on"}
    else:
        out["confounder"] = {"ok": False, "why": "no runs marked with a confounder (set a share in the Campaign tab)"}
    return out


# ---- pathway scores ---------------------------------------------------------------------------------
def _breath(df):
    ok = df["breath_ok"].fillna(False).astype(bool) if "breath_ok" in df else pd.Series(True, index=df.index)
    return df[df["label"].str.startswith("breath") & ok]


def _log_features(d):
    cols = {}
    for s in SENSORS:
        cols[f"log_{s}_peak"] = np.log(d[f"{s}_peak"].clip(lower=1e-3))
        cols[f"log_{s}_auc"] = np.log(d[f"{s}_auc"].clip(lower=1e-3))
    cols["rh_jump"] = d["rh_jump"]
    cols["temp"] = d["temp"]
    return pd.DataFrame(cols, index=d.index)


def ketone_model(df, folds=5):
    """Ketone score: hours fasted predicted from the breath features (acetone / ketone-body pathway).

    Log-peaks are used so that sensor ratios, which cancel how hard the person exhaled, drive the score.
    Cross-validated by subject. Needs runs whose meta contains hours_fasted.
    """
    d = _breath(df)
    d = d[d["hours_fasted"].notna()]
    if len(d) < 20 or d["subject"].nunique() < 2:
        raise ValueError("need at least 20 breath runs with hours_fasted from 2+ subjects "
                         "(Campaign tab: pathway study preset)")
    X = _log_features(d).to_numpy()
    y = d["hours_fasted"].astype(float).to_numpy()
    groups = d["subject"].to_numpy()
    model = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
    pred = cross_val_predict(model, X, y, groups=groups, cv=GroupKFold(min(folds, d["subject"].nunique())))
    model.fit(X, y)
    return {"r2": float(r2_score(y, pred)), "mae_h": float(mean_absolute_error(y, pred)), "n": len(d),
            "q90": float(np.quantile(np.abs(y - pred), 0.9)),
            "n_subjects": int(d["subject"].nunique()), "y_true": y, "y_pred": pred, "model": model}


def indices(df):
    """Unvalidated pathway indices (z-scores of log sensor responses on breath runs).

    fermentation: MQ-8 (hydrogen) and MQ-3 (ethanol). nitrogen: MQ-135 (ammonia, partly).
    There is no ground truth for these in the project (it would need e.g. a breath hydrogen test),
    so they are hypotheses to look at, never results.
    """
    d = _breath(df)
    if d.empty:
        raise ValueError("no breath runs")
    z = lambda c: (np.log(d[c].clip(lower=1e-3)) - np.log(d[c].clip(lower=1e-3)).mean()) / (
        np.log(d[c].clip(lower=1e-3)).std() + 1e-9)
    out = d[["run_id", "label", "subject"]].copy()
    out["fermentation_index"] = (z("mq8_peak") + z("mq3_peak")) / 2
    out["nitrogen_index"] = z("mq135_peak")
    return out


# ---- model comparison, personal baseline, richer features ---------------------------------------------
def compare_models_stress(df, labels=None):
    """Every model on every stress test. Returns a DataFrame: one row per model, one column per test."""
    from train import build_models
    d = df[df["label"].isin(labels)] if labels else df
    X, y, groups = d[FEATURE_NAMES].to_numpy(), d["label"].to_numpy(), d["subject"].to_numpy()
    n_sub = len(set(groups))
    conf = d["confounder"].notna().to_numpy() if "confounder" in d else np.zeros(len(d), bool)
    days = sorted(d["day"].unique())
    early = d["day"].isin(set(days[: max(1, len(days) // 2)])).to_numpy()
    rows = []
    for name, model in build_models().items():
        row = {"model": name}
        if n_sub >= 2:
            row["new people"] = _score(y, cross_val_predict(model, X, y, groups=groups, cv=GroupKFold(min(5, n_sub))))
        tr, te = early, ~early
        row["new days"] = (_score(y[te], model.fit(X[tr], y[tr]).predict(X[te]))
                           if len(days) >= 2 and set(y[te]) <= set(y[tr]) and len(set(y[tr])) >= 2 else np.nan)
        tr = (~conf) & np.isin(y, list(set(y[conf]))) if conf.any() else None
        row["mouthwash"] = (_score(y[conf], model.fit(X[tr], y[tr]).predict(X[conf]))
                            if tr is not None and tr.sum() >= 4 and set(y[conf]) <= set(y[tr]) and len(set(y[tr])) >= 2
                            else np.nan)
        rows.append(row)
    return pd.DataFrame(rows)


def personal_baseline_test(df, folds=5):
    """Does subtracting each person's own post-meal baseline improve the fasting-time estimate?
    Both models are scored on the same runs: the person's runs that are NOT their baseline runs."""
    d = _breath(df)
    d = d[d["hours_fasted"].notna()]
    L = _log_features(d)
    y = d["hours_fasted"].astype(float).to_numpy()
    ref = (d["hours_fasted"] <= 3).to_numpy()
    subs, keep, Lc = d["subject"].to_numpy(), np.zeros(len(d), bool), L.copy()
    for s_ in set(subs):
        m = subs == s_
        if (m & ref).sum() >= 2:
            Lc[m] = L[m] - L[m & ref].mean()
            keep |= m
    if len(set(subs[keep])) < 3 or (keep & ~ref).sum() < 10:
        raise ValueError("need 3+ subjects with 2+ post-meal runs each (Campaign: multi-day timelines)")
    mk = lambda: make_pipeline(StandardScaler(), Ridge(alpha=1.0))
    cv = GroupKFold(min(folds, len(set(subs[keep]))))
    ev = keep & ~ref
    g = cross_val_predict(mk(), L[keep].to_numpy(), y[keep], groups=subs[keep], cv=cv)
    p = cross_val_predict(mk(), Lc[keep].to_numpy(), y[keep], groups=subs[keep], cv=cv)
    sel = ev[keep]
    return {"mae_generic": float(mean_absolute_error(y[keep][sel], g[sel])),
            "mae_personal": float(mean_absolute_error(y[keep][sel], p[sel])),
            "n_subjects": int(len(set(subs[keep]))), "n_runs": int(sel.sum()),
            "y_true": y[keep][sel], "generic": g[sel], "personal": p[sel]}


def feature_value_test(df_extra, labels=None):
    """Basic 24 features versus basic + each group of extra features (classification, by subject)."""
    from features_plus import GROUPS
    d = df_extra[df_extra["label"].isin(labels)] if labels else df_extra
    y, groups = d["label"].to_numpy(), d["subject"].to_numpy()
    n_sub = len(set(groups))
    if n_sub < 2 or len(set(y)) < 2:
        raise ValueError("need 2+ subjects and 2+ classes")
    sets = {"basic 24": list(FEATURE_NAMES)}
    for k, cols in GROUPS.items():
        sets[f"basic + {k}"] = list(FEATURE_NAMES) + cols
    sets["basic + all extras"] = list(FEATURE_NAMES) + [c for cols in GROUPS.values() for c in cols]
    rows = []
    for name, cols in sets.items():
        pred = cross_val_predict(_clf(), d[cols].to_numpy(), y, groups=groups, cv=GroupKFold(min(5, n_sub)))
        rows.append({"feature set": name, "n features": len(cols), "accuracy": _score(y, pred)})
    return pd.DataFrame(rows)


# ---- report -----------------------------------------------------------------------------------------
def build_report(df, train_out=None, stress=None, ketone=None, db_name="database"):
    L = ["# E-nose results summary", "",
         f"Source: `{db_name}`. {len(df)} runs, {df['subject'].nunique()} subjects, {df['day'].nunique()} days.", "",
         "## Runs per class", "", "| class | runs |", "| --- | --- |"]
    L += [f"| {k} | {v} |" for k, v in df["label"].value_counts().items()]
    if train_out:
        L += ["", "## Model comparison (cross-validated by subject)", "",
              "| model | balanced accuracy |", "| --- | --- |"]
        L += [f"| {r['name']} | {r['score']:.3f} |" for r in train_out["results"]]
        labels = train_out["labels"]
        L += ["", f"Best: **{train_out['best']['name']}**. Confusion matrix (rows = true, columns = predicted):", "",
              "| | " + " | ".join(labels) + " |", "| --- |" + " --- |" * len(labels)]
        for lab, row in zip(labels, train_out["best"]["confusion"]):
            L.append(f"| {lab} | " + " | ".join(str(int(v)) for v in row) + " |")
    if stress:
        L += ["", "## Stress tests", ""]
        lk, dr, cf = stress["leakage"], stress["drift"], stress["confounder"]
        L.append(f"- Random split vs. split by subject: {lk['random_split']:.3f} vs. {lk['by_subject']:.3f}"
                 if lk["ok"] else f"- Leakage test not run: {lk['why']}")
        L.append(f"- Train on days {dr['train_days']}, test on days {dr['test_days']}: {dr['score']:.3f}"
                 if dr["ok"] else f"- Drift test not run: {dr['why']}")
        L.append(f"- Train without confounders, test on {cf['n_test']} runs with {', '.join(cf['kinds'])}: "
                 f"{cf['score']:.3f}" if cf["ok"] else f"- Confounder test not run: {cf['why']}")
    if ketone:
        L += ["", "## Ketone score (hours fasted from breath)", "",
              f"Cross-validated by subject on {ketone['n']} runs: R² = {ketone['r2']:.2f}, "
              f"mean absolute error = {ketone['mae_h']:.1f} h."]
    L += ["", "> Research prototype, not a medical device. If the data came from the emulator, these numbers "
          "describe the code, not real sensors. Report only cross-validated results from real measurements."]
    return "\n".join(L)
