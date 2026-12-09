"""Predictor: turns one run into a richer prediction than a class label.

For each run it returns
  - label + probabilities           what the sample most likely is
  - hours fasted (ketone score)     only if the training runs had hours_fasted, with an error band
  - contamination probability       mouthwash / alcohol on the breath, only if trained with confounded runs
  - anomaly                         is this run unlike everything the model was trained on?
  - reliability                     high / medium / low, combining all of the above
  - reasons                         the features that pushed towards the predicted label, in friendly words

Research prototype: predictions describe sensor patterns, not health. Not a diagnosis.
"""
import warnings

import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import IsolationForest
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import balanced_accuracy_score, mean_absolute_error
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

import analysis
from common import FEATURE_NAMES, SENSORS, extract_features, pretty_feature

warnings.filterwarnings("ignore", category=FutureWarning)


def _breath_mask(df):
    ok = df["breath_ok"].fillna(False).astype(bool) if "breath_ok" in df else pd.Series(True, index=df.index)
    return (df["label"].astype(str).str.startswith("breath") & ok).to_numpy()


def _ece(proba, y, classes, bins=5):
    """Expected calibration error and the reliability bins (mean confidence, accuracy, count)."""
    classes = np.asarray(classes)
    conf = proba.max(axis=1)
    ok = classes[proba.argmax(axis=1)] == y
    edges = np.linspace(0.0, 1.0, bins + 1)
    rows, ece = [], 0.0
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (conf > lo) & (conf <= hi) if lo > 0 else (conf <= hi)
        if m.any():
            rows.append((float(conf[m].mean()), float(ok[m].mean()), int(m.sum())))
            ece += m.mean() * abs(conf[m].mean() - ok[m].mean())
    return float(ece), rows


class Predictor:
    def __init__(self):
        self.classes = []
        self.cv_score = None
        self.n_train = 0
        self.has_hours = self.has_conf = False

    # ---- training ------------------------------------------------------------------------------
    def fit(self, df, labels=None):
        """df: DataFrame from db.load_runs. Raises ValueError when there is not enough data."""
        df = df[df["label"] != "unlabeled"]
        if labels:
            df = df[df["label"].isin(labels)]
        if df.empty or df["label"].nunique() < 2:
            raise ValueError("need runs from at least 2 labels")
        X = df[FEATURE_NAMES].to_numpy()
        y = df["label"].to_numpy()
        self.n_train, self.classes = len(df), sorted(set(y))

        self.base = make_pipeline(StandardScaler(), LogisticRegression(max_iter=3000)).fit(X, y)   # explained by SHAP
        self.clf = self.base
        Zall = self.base.named_steps["standardscaler"].transform(X)
        self.bg = Zall[np.random.RandomState(0).permutation(len(Zall))[:200]]
        n_sub = df["subject"].nunique()
        if n_sub >= 2:
            pred = cross_val_predict(
                make_pipeline(StandardScaler(), LogisticRegression(max_iter=3000)), X, y,
                groups=df["subject"].to_numpy(), cv=GroupKFold(min(5, n_sub)))
            self.cv_score = float(balanced_accuracy_score(y, pred))

        # calibration: does "90 % sure" mean right 90 % of the time? Judged on people the model has not seen.
        self.calibration = None
        if n_sub >= 3 and pd.Series(y).value_counts().min() >= 6:
            try:
                grp, cv = df["subject"].to_numpy(), GroupKFold(min(5, n_sub))
                mk = lambda: make_pipeline(StandardScaler(), LogisticRegression(max_iter=3000))
                cal = CalibratedClassifierCV(mk(), method="sigmoid", cv=3)
                p_raw = cross_val_predict(mk(), X, y, groups=grp, cv=cv, method="predict_proba")
                p_cal = cross_val_predict(cal, X, y, groups=grp, cv=cv, method="predict_proba")
                e_raw, b_raw = _ece(p_raw, y, self.base.classes_)
                e_cal, b_cal = _ece(p_cal, y, self.base.classes_)
                use = e_cal < e_raw
                if use:
                    self.clf = CalibratedClassifierCV(mk(), method="sigmoid", cv=3).fit(X, y)
                self.calibration = {"ece_raw": e_raw, "ece_cal": e_cal, "bins_raw": b_raw, "bins_cal": b_cal,
                                    "used": bool(use), "example_conf": 0.9}
            except Exception:
                self.calibration = None

        # anomaly detector and per-feature normal ranges (on the same data)
        self.scaler = StandardScaler().fit(X)
        self.iso = IsolationForest(n_estimators=200, random_state=0).fit(self.scaler.transform(X))
        train_scores = self.iso.score_samples(self.scaler.transform(X))
        self.anom_threshold = float(np.percentile(train_scores, 1) - 0.03)

        # per-class normal ranges: is the run unlike the class it was assigned to?
        self.class_stats = {}
        for c in self.classes:
            Xc_ = X[y == c]
            if len(Xc_) >= 8:
                self.class_stats[c] = (Xc_.mean(axis=0), np.maximum(Xc_.std(axis=0), 0.15 * np.abs(Xc_.mean(axis=0)) + 1e-3))

        # ketone score: hours fasted from breath
        self.has_hours = False
        try:
            k = analysis.ketone_model(df)
            self.ketone, self.ketone_mae, self.ketone_r2 = k["model"], k["mae_h"], k["r2"]
            self.ketone_q = k["q90"]          # 90 % of out-of-subject errors are smaller than this
            self.has_hours = True
            kd = analysis._breath(df)
            kd = kd[kd["hours_fasted"].notna()]
            Lk = analysis._log_features(kd)
            self.bg_hours = self.ketone.named_steps["standardscaler"].transform(Lk.to_numpy())[:200]
        except ValueError:
            pass

        # personal baseline: subtract each person's own post-meal measurements (hours_fasted <= 3)
        self.has_personal, self.baselines = False, {}
        if self.has_hours:
            ref = (kd["hours_fasted"] <= 3).to_numpy()
            keep = np.zeros(len(kd), bool)
            Lc = Lk.copy()
            for sub in kd["subject"].unique():
                m = (kd["subject"] == sub).to_numpy()
                if (m & ref).sum() >= 2:
                    vec = Lk[m & ref].mean()
                    self.baselines[sub] = vec
                    Lc[m] = Lk[m] - vec
                    keep |= m
            if len(self.baselines) >= 3:
                yk = kd["hours_fasted"].astype(float).to_numpy()
                mk_r = lambda: make_pipeline(StandardScaler(), Ridge(alpha=1.0))
                oof = cross_val_predict(mk_r(), Lc[keep].to_numpy(), yk[keep], groups=kd["subject"].to_numpy()[keep],
                                        cv=GroupKFold(min(5, len(self.baselines))))
                nr = ~ref[keep]
                self.personal = mk_r().fit(Lc[keep].to_numpy(), yk[keep])
                self.personal_mae = float(mean_absolute_error(yk[keep][nr], oof[nr]))
                self.personal_q = float(np.quantile(np.abs(yk[keep][nr] - oof[nr]), 0.9))
                self.has_personal = True

        # contamination: confounded vs clean breath runs
        self.has_conf = False
        br = df[_breath_mask(df)]
        if "confounder" in br and br["confounder"].notna().sum() >= 6 and br["confounder"].isna().sum() >= 6:
            Xc = analysis._log_features(br).to_numpy()
            yc = br["confounder"].notna().astype(int).to_numpy()
            self.conf_clf = make_pipeline(StandardScaler(), LogisticRegression(max_iter=3000)).fit(Xc, yc)
            self.has_conf = True
        return self

    # ---- helpers -------------------------------------------------------------------------------
    @staticmethod
    def features_of(run):
        return pd.DataFrame([extract_features(run["curves"], run["temp"], run["rh_base"], run["rh_peak"])])

    @staticmethod
    def baseline_for(df_subject):
        """Personal baseline of one person: mean log features of their post-meal breath runs (needs 2+)."""
        d = analysis._breath(df_subject)
        d = d[d["hours_fasted"].notna() & (d["hours_fasted"] <= 3)]
        return analysis._log_features(d).mean() if len(d) >= 2 else None

    # ---- prediction ----------------------------------------------------------------------------
    def predict(self, run, baseline=None):
        """run: payload dict (curves, temp, rh_base, rh_peak, optional meta.breath_ok)."""
        row = self.features_of(run)
        X = row[FEATURE_NAMES].to_numpy()
        proba = self.clf.predict_proba(X)[0]
        order = np.argsort(proba)[::-1]
        label = self.clf.classes_[order[0]]
        out = {"label": str(label), "confidence": float(proba[order[0]]),
               "proba": {str(self.clf.classes_[i]): float(proba[i]) for i in order},
               "hours_fasted": None, "hours_band": None, "contamination": None}

        z = self.scaler.transform(X)[0]
        score = float(self.iso.score_samples(self.scaler.transform(X))[0])
        zref = z
        if str(label) in self.class_stats:
            mu, sd = self.class_stats[str(label)]
            zref = (X[0] - mu) / sd
        worst = np.argsort(-np.abs(zref))[:3]
        odd = [(pretty_feature(FEATURE_NAMES[i]), float(zref[i])) for i in worst if abs(zref[i]) >= 5]
        out["anomaly"] = {"is_anomaly": score < self.anom_threshold or bool(odd), "score": score,
                          "odd_features": odd}

        is_breath = str(label).startswith("breath")
        breath_ok = run.get("meta", {}).get("breath_ok", True)
        if self.has_hours and is_breath:
            h = float(self.ketone.predict(analysis._log_features(row).to_numpy())[0])
            h = float(np.clip(h, 0.0, 16.0))
            out["hours_fasted"] = h
            q = getattr(self, "ketone_q", self.ketone_mae)
            out["hours_band"] = (max(0.0, h - q), min(16.0, h + q))
        if baseline is not None and self.has_personal and is_breath:
            Lp = analysis._log_features(row) - baseline
            hp = float(np.clip(self.personal.predict(Lp.to_numpy())[0], 0.0, 16.0))
            out["hours_personal"] = hp
            q = getattr(self, "personal_q", self.personal_mae)
            out["hours_personal_band"] = (max(0.0, hp - q), min(16.0, hp + q))
        if self.has_conf and is_breath:
            out["contamination"] = float(self.conf_clf.predict_proba(analysis._log_features(row).to_numpy())[0][1])

        # why: coefficient x standardised value for the predicted class
        lr = self.base.named_steps["logisticregression"]
        zc = self.base.named_steps["standardscaler"].transform(X)[0]
        ci = list(lr.classes_).index(label)
        coefs = lr.coef_[ci] if lr.coef_.shape[0] > 1 else (lr.coef_[0] if ci == 1 else -lr.coef_[0])
        contrib = coefs * zc
        top = np.argsort(-np.abs(contrib))[:3]
        out["reasons"] = [(pretty_feature(FEATURE_NAMES[i]), "high" if zc[i] > 0 else "low", float(contrib[i]))
                          for i in top if abs(contrib[i]) > 0.05]

        # reliability: the weakest link decides
        notes, level = [], 2
        if not breath_ok and is_breath:
            level = 0
            notes.append("no breath was detected in this run")
        if out["confidence"] < 0.6:
            level = min(level, 1)
            notes.append("the model is torn between classes")
        if out["anomaly"]["is_anomaly"]:
            level = min(level, 1)
            notes.append("this run looks unlike the training data")
        if out["contamination"] is not None and out["contamination"] > 0.5:
            level = min(level, 1)
            notes.append("signs of alcohol or acetone traces on the breath")
        if out["hours_fasted"] is not None and out["hours_band"] and (out["hours_band"][1] - out["hours_band"][0]) > 8:
            level = min(level, 1)
            notes.append("the fasting estimate is imprecise")
        out["reliability"] = ["low", "medium", "high"][level]
        out["notes"] = notes
        return out

    # ---- alerts built from a prediction --------------------------------------------------------
    def alerts(self, pred, run=None):
        """Prediction-based alerts to add to analyze_run's."""
        from alerts import _alert
        a = []
        if pred["anomaly"]["is_anomaly"]:
            odd = ", ".join(f"{n} ({z:+.1f} sd)" for n, z in pred["anomaly"]["odd_features"]) or "overall pattern"
            a.append(_alert("anomaly", "warning", "Unusual run: unlike the training data",
                            f"Odd features: {odd}. Check the sensors, the sample and the settings before trusting it."))
        if pred["contamination"] is not None and pred["contamination"] > 0.5:
            a.append(_alert("contaminated", "warning", "Possible alcohol or acetone on the breath",
                            f"Contamination score {pred['contamination']:.0%} (mouthwash, sanitizer, nail polish). "
                            "Wait 30 minutes and repeat the measurement."))
        if run is not None and str(run.get("label")) in self.class_stats:
            mu, _ = self.class_stats[str(run["label"])]
            f = self.features_of(run).iloc[0]
            weak = [s for s in SENSORS if mu[FEATURE_NAMES.index(f"{s}_peak")] > 0.05
                    and f[f"{s}_peak"] < 0.5 * mu[FEATURE_NAMES.index(f"{s}_peak")]]
            if weak:
                from common import sensor_label
                a.append(_alert("sensitivity_loss", "warning", "Sensor weaker than expected",
                                f"{', '.join(sensor_label(s) for s in weak)}: response is under half of what this "
                                f"sample type normally gives. Ageing or poisoning (solvent exposure) of the sensor, "
                                "or a very weak sample.", weak[0]))
        if pred["confidence"] < 0.6:
            a.append(_alert("uncertain", "info", "The model is not sure",
                            f"Best guess '{pred['label']}' at only {pred['confidence']:.0%}."))
        return a

    def feature_importance(self, top=5):
        """Which features push towards each class (standardised logistic weights), in friendly words."""
        lr = self.base.named_steps["logisticregression"]
        rows = []
        coefs = lr.coef_ if lr.coef_.shape[0] > 1 else np.vstack([-lr.coef_[0], lr.coef_[0]])
        for ci, c in enumerate(lr.classes_):
            for i in np.argsort(-np.abs(coefs[ci]))[:top]:
                rows.append({"class": str(c), "feature": pretty_feature(FEATURE_NAMES[i]),
                             "pushes": "towards" if coefs[ci][i] > 0 else "away from", "weight": float(coefs[ci][i])})
        return pd.DataFrame(rows)

    # ---- persistence ---------------------------------------------------------------------------
    def save(self, path):
        joblib.dump(self, path)

    @staticmethod
    def load(path):
        return joblib.load(path)

    def summary(self):
        s = {"runs": self.n_train, "classes": self.classes, "cv_balanced_accuracy": self.cv_score,
             "hours_model": self.has_hours, "contamination_model": self.has_conf,
             "personal_model": getattr(self, "has_personal", False), "calibrated": bool(getattr(self, "calibration", None) and self.calibration["used"])}
        if getattr(self, "has_personal", False):
            s["personal_mae"] = self.personal_mae
        if self.has_hours:
            s.update(hours_mae=self.ketone_mae, hours_r2=self.ketone_r2)
        return s
