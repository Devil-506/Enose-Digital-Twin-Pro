"""Explanations: SHAP values for the models, and plain-language readings of every result.

SHAP splits a prediction into one contribution per feature, relative to an average training run.
For the linear models used here (standardised features + logistic regression or ridge) the SHAP value
of a feature is exactly  weight x (value - average value)  and the `shap` library gives the same numbers;
we use the library when it is installed and the formula otherwise (a test checks that they agree).

The interpret_* functions turn numbers into sentences. They only state what the numbers support.
"""
import numpy as np
import pandas as pd

from common import FEATURE_NAMES, pretty_feature

try:                                    # optional dependency
    import shap as _shap
except Exception:                       # pragma: no cover
    _shap = None


def have_shap():
    return _shap is not None


# ---- SHAP values --------------------------------------------------------------------------------------
def linear_shap(model, Z_background, Z):
    """SHAP values of a linear model in standardised space.

    LogisticRegression: array (n, classes, features) in log-odds units. Ridge/other regressors: (n, 1, features).
    """
    Z = np.atleast_2d(Z)
    if _shap is not None:
        try:
            ex = _shap.LinearExplainer(model, _shap.maskers.Independent(Z_background, max_samples=len(Z_background)))
            v = np.asarray(ex.shap_values(Z))
            if v.ndim == 2:                                  # regression: (n, f)
                return np.stack([-v, v], axis=1) if hasattr(model, "classes_") and len(model.classes_) == 2 else v[:, None, :]
            if v.shape[0] == Z.shape[0]:                     # (n, f, c) in current shap versions
                return np.transpose(v, (0, 2, 1))
            return np.transpose(v, (1, 0, 2))                # (c, n, f) in older ones
        except Exception:
            pass
    mu = Z_background.mean(axis=0)
    coef = np.atleast_2d(model.coef_)
    if hasattr(model, "classes_") and coef.shape[0] == 1:    # binary: class 1 gets +coef, class 0 gets -coef
        coef = np.vstack([-coef[0], coef[0]])
    return np.stack([(Z - mu) * c for c in coef], axis=1)


def explain_class(pred_obj, run, cls=None):
    """Contributions of every feature to the score of class `cls` (default: the predicted class) for one run."""
    f = pred_obj.features_of(run)
    X = f[FEATURE_NAMES].to_numpy()
    lr = pred_obj.base.named_steps["logisticregression"]
    Z = pred_obj.base.named_steps["standardscaler"].transform(X)
    cls = cls or pred_obj.base.predict(X)[0]
    ci = list(lr.classes_).index(cls)
    sv = linear_shap(lr, pred_obj.bg, Z)[0, ci]
    df = pd.DataFrame({"feature": [pretty_feature(n) for n in FEATURE_NAMES], "key": FEATURE_NAMES,
                       "value": X[0], "z": Z[0], "shap": sv})
    return cls, df.reindex(df["shap"].abs().sort_values(ascending=False).index).reset_index(drop=True)


def explain_hours(pred_obj, run, personal=None):
    """Contributions (in hours) of the log sensor ratios to the fasting-time estimate. Returns (base_h, df)."""
    import analysis
    row = pred_obj.features_of(run)
    L = analysis._log_features(row)
    model = pred_obj.ketone
    Z = model.named_steps["standardscaler"].transform(L.to_numpy())
    reg = model.named_steps["ridge"]
    bg = pred_obj.bg_hours
    sv = linear_shap(reg, bg, Z)[0, 0]
    base = float(reg.intercept_)
    names = [_log_name(c) for c in L.columns]
    df = pd.DataFrame({"feature": names, "key": list(L.columns), "value": L.to_numpy()[0], "shap": sv})
    return base, df.reindex(df["shap"].abs().sort_values(ascending=False).index).reset_index(drop=True)


def _log_name(c):
    if c.startswith("log_"):
        return "log " + pretty_feature(c[4:].replace("_peak", "_peak").replace("_auc", "_auc"))
    return pretty_feature(c)


def global_importance(pred_obj, X_df, top=8):
    """Mean |SHAP| per class and feature over the runs in X_df (a DataFrame with FEATURE_NAMES columns)."""
    X = X_df[FEATURE_NAMES].to_numpy()
    lr = pred_obj.base.named_steps["logisticregression"]
    Z = pred_obj.base.named_steps["standardscaler"].transform(X)
    sv = np.abs(linear_shap(lr, pred_obj.bg, Z)).mean(axis=0)          # (classes, features)
    rows = []
    for ci, c in enumerate(lr.classes_):
        for i in np.argsort(-sv[ci])[:top]:
            rows.append({"class": str(c), "feature": pretty_feature(FEATURE_NAMES[i]), "mean |SHAP|": float(sv[ci][i])})
    return pd.DataFrame(rows)


# ---- plain-language readings ---------------------------------------------------------------------------
# Every sentence goes through T (the translator, identity by default) as ONE template with numbers or names
# filled in, so each can have a French / Arabic version.
def _id(x):
    return x


def narrate_class(cls, contrib, k=3, T=_id):
    """Why the model chose `cls`."""
    up = contrib[contrib["shap"] > 0.05].head(k)
    down = contrib[contrib["shap"] < -0.05].head(2)
    out = []
    if len(up):
        parts = [T(f"{r.feature} is higher than in an average training run") if r.z > 0 else
                 T(f"{r.feature} is lower than in an average training run") for r in up.itertuples()]
        out.append(T(f"The model chose {cls} mainly because") + " " + "; ".join(parts) + ".")
    else:
        out.append(T(f"No single feature stands out for {cls}: the choice rests on many small differences."))
    if len(down):
        parts = [T(f"{r.feature} (higher than average)") if r.z > 0 else T(f"{r.feature} (lower than average)")
                 for r in down.itertuples()]
        out.append(T("Pulling the other way:") + " " + "; ".join(parts) + ".")
    return " ".join(out)


def narrate_hours(h, base, contrib, k=3, T=_id):
    top = contrib.head(k)
    parts = [T(f"{r.feature} adds {abs(r.shap):.1f} h") if r.shap > 0 else T(f"{r.feature} removes {abs(r.shap):.1f} h")
             for r in top.itertuples()]
    return (T(f"The estimate is {h:.1f} h. A typical training person scores {base:.1f} h.") + " " + "; ".join(parts) + ".")


def interpret_models(results, best_name, T=_id):
    s = sorted(results, key=lambda r: -r["score"])
    gap = s[0]["score"] - s[-1]["score"]
    a = T(f"{s[0]['name']} scored best ({s[0]['score']:.0%}) and {s[-1]['name']} worst ({s[-1]['score']:.0%}).")
    b = (T("The gap is small, so the choice of algorithm matters less than the quality of the data.") if gap < 0.05
         else T("The gap is large: the algorithms disagree, so check the data and the features before trusting any of them."))
    return a + " " + b


def interpret_confusion(labels, confusion, T=_id):
    c = np.asarray(confusion)
    tot = c.sum()
    if tot == 0:
        return ""
    acc = np.trace(c) / tot
    off = c.copy()
    np.fill_diagonal(off, 0)
    if off.sum() == 0:
        return T(f"All {int(tot)} runs were assigned to the right class.")
    i, j = np.unravel_index(off.argmax(), off.shape)
    return T(f"{acc:.0%} of runs are on the diagonal (correct).") + " " + T(
        f"The most frequent mistake: {labels[i]} read as {labels[j]} ({int(off[i, j])} runs). "
        "Those two classes have similar sensor patterns.")


def interpret_stress(stress, T=_id):
    out = {}
    lk, dr, cf = stress["leakage"], stress["drift"], stress["confounder"]
    if lk["ok"]:
        gap = lk["random_split"] - lk["by_subject"]
        out["leakage"] = (T(f"Random split {lk['random_split']:.0%} versus split by subject {lk['by_subject']:.0%}.") + " "
                          + (T("The gap is small: the model does not just memorise people.") if gap < 0.05 else
                             T("The gap is large: part of the accuracy comes from recognising people, so only trust the by-subject number.")))
    if dr["ok"]:
        out["drift"] = (T(f"Trained on earlier days and tested on later ones: {dr['score']:.0%}.") + " "
                        + (T("Day-to-day drift is not hurting much.") if dr["score"] >= 0.9 else
                           T("Drift between days costs accuracy: use a clean-air reference every day and retrain regularly.")))
    if cf["ok"]:
        out["confounder"] = (T(f"With mouthwash or similar on the breath the score is {cf['score']:.0%}.") + " "
                             + (T("The model is robust to this confounder.") if cf["score"] >= 0.9 else
                                T("The confounder fools the model: record it, exclude those runs, or ask volunteers to avoid it.")))
    return out


def interpret_ketone(k, T=_id):
    quality = T("strong") if k["r2"] >= 0.8 else T("moderate") if k["r2"] >= 0.5 else T("weak")
    return (T(f"R² {k['r2']:.2f} is a {quality} fit: the model explains {k['r2']:.0%} of the differences in fasting time between runs.")
            + " " + T(f"A typical estimate is off by {k['mae_h']:.1f} h. This is cross-validated by subject, so it describes people the model never saw.")
            + " " + T("On emulated data it is optimistic because the simulator links fasting and sensors exactly."))


def interpret_calibration(cal, T=_id):
    better = cal["ece_cal"] < cal["ece_raw"]
    return (T("Calibration asks whether '90% sure' really means right 90% of the time.") + " "
            + T(f"The average gap (ECE) is {cal['ece_raw']:.3f} before and {cal['ece_cal']:.3f} after calibration.") + " "
            + (T("Calibration helped, so the model uses the calibrated probabilities.") if better
               else T("Calibration did not help here, so the original probabilities are kept.")))


def interpret_personal(t, T=_id):
    d = t["mae_generic"] - t["mae_personal"]
    a = T(f"Without a personal baseline the fasting estimate is off by {t['mae_generic']:.1f} h on average; "
          f"with each person's own baseline it is off by {t['mae_personal']:.1f} h.")
    b = (T(f"That is {d:.1f} h better: people differ in how strongly they respond, and a baseline measured after a meal removes that offset.")
         if d > 0.2 else T("The baseline barely helps here, so people respond similarly."))
    return a + " " + b


def interpret_planner(df, T=_id):
    best = df.iloc[-1]
    first_good = df[df["acc_mean"] >= 0.9]
    txt = T(f"With {int(df.iloc[0]['n_subjects'])} subjects the accuracy is {df.iloc[0]['acc_mean']:.0%} "
            f"(±{df.iloc[0]['acc_sd']:.0%} between repeats); with {int(best['n_subjects'])} it is {best['acc_mean']:.0%} (±{best['acc_sd']:.0%}).")
    if len(first_good):
        txt += " " + T(f"The score reaches 90% from {int(first_good.iloc[0]['n_subjects'])} subjects.")
    return txt + " " + T("The spread between repeats shows how much a small study can mislead you.")


def interpret_features(table, T=_id):
    base = table.iloc[0]
    best = table.sort_values("accuracy", ascending=False).iloc[0]
    if best["feature set"] == base["feature set"] or best["accuracy"] - base["accuracy"] < 0.01:
        return T("The extra features do not improve accuracy here: the 24 basic features already carry the information.")
    return (T(f"The set '{best['feature set']}' gives {best['accuracy']:.0%} versus {base['accuracy']:.0%} for the basic features.")
            + " " + T("A real improvement needs to hold on real data, not only on the emulator."))


def interpret_compare(table, T=_id):
    t = table.set_index("model").dropna(axis=1, how="all")
    best = t.idxmax()
    return (T("Best model per test:") + " " + "; ".join(f"{c}: {m}" for c, m in best.items()) + ". "
            + T("If the winner changes from test to test, no model is clearly better and the stress tests matter more than the model."))
