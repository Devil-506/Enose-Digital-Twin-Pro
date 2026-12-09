"""Trains and compares classifiers with grouped cross-validation.

Runs from the same subject never appear in both train and test folds.

  python train.py --db enose.db --classes clean ethanol acetone ammonia
  python train.py --db enose.db --classes breath_fed breath_fasted
"""
import argparse
import os
import warnings

import joblib
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import balanced_accuracy_score, confusion_matrix
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

warnings.filterwarnings("ignore", category=FutureWarning)

import db
from common import FEATURE_NAMES


def build_models():
    return {
        "logreg": make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000)),
        "svm_rbf": make_pipeline(StandardScaler(), SVC(kernel="rbf", C=3, probability=True)),
        "random_forest": RandomForestClassifier(n_estimators=300, random_state=0),
    }


def evaluate(df, folds=5):
    """df: DataFrame from db.load_runs, already filtered to the labels you want.

    Returns a dict with per-model cross-validated scores, the best model refitted on all data,
    and the bundle that is saved to disk. Raises ValueError if the data cannot be validated honestly.
    """
    if df.empty:
        raise ValueError("no labeled runs found")
    if "origin" in df and df["origin"].nunique() > 1:
        raise ValueError("mixed data origins: use separate simulation and hardware datasets")
    X = df[FEATURE_NAMES].to_numpy()
    y = df["label"].to_numpy()
    groups = df["subject"].to_numpy()
    labels = sorted(set(y))
    n_groups = len(set(groups))
    if len(labels) < 2:
        raise ValueError("need at least 2 different labels")
    folds = min(folds, n_groups)
    if folds < 2:
        raise ValueError("need at least 2 different subjects for grouped cross-validation")

    models = build_models()
    results = []
    for name, model in models.items():
        pred = cross_val_predict(model, X, y, groups=groups, cv=GroupKFold(n_splits=folds))
        results.append({
            "name": name,
            "score": float(balanced_accuracy_score(y, pred)),
            "confusion": confusion_matrix(y, pred, labels=labels),
        })
    best = max(results, key=lambda r: r["score"])
    final = models[best["name"]].fit(X, y)
    bundle = {"model": final, "features": FEATURE_NAMES, "classes": labels, "name": best["name"],
              "cv_balanced_accuracy": best["score"]}
    return {"results": results, "best": best, "bundle": bundle, "labels": labels,
            "n_runs": len(df), "n_subjects": n_groups, "folds": folds}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="enose.db")
    ap.add_argument("--classes", nargs="+", help="labels to keep (default: all but unlabeled)")
    ap.add_argument("--out", default="models/model.joblib")
    ap.add_argument("--folds", type=int, default=5)
    args = ap.parse_args()

    df = db.load_runs(db.connect(args.db))
    df = df[df["label"] != "unlabeled"]
    if args.classes:
        df = df[df["label"].isin(args.classes)]
    try:
        out = evaluate(df, args.folds)
    except ValueError as exc:
        raise SystemExit(str(exc))

    print(f"{out['n_runs']} runs, {out['n_subjects']} subjects, classes: {out['labels']}\n")
    for r in out["results"]:
        print(f"== {r['name']}: balanced accuracy {r['score']:.3f}")
        print("   rows = true, cols = predicted, order:", out["labels"])
        print(r["confusion"], "\n")
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    joblib.dump(out["bundle"], args.out)
    print(f"best: {out['best']['name']} ({out['best']['score']:.3f}) saved to {args.out}")
    print("Note: always report the cross-validated score, not accuracy on training data.")


if __name__ == "__main__":
    main()
