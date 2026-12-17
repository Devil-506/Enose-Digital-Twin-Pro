"""Summarize the stored simulation confusion matrix using only the standard library."""
from pathlib import Path
import json
from statistics import mean


def summarize(report):
    names = report["classes"]
    matrix = report["holdout_confusion"]
    if (len(matrix) != len(names) or any(len(r) != len(names) for r in matrix)
            or sum(map(sum, matrix)) != report["holdout_runs"]):
        raise ValueError("Invalid confusion matrix or sample count")
    rows = []
    for i, row in enumerate(matrix):
        support = sum(row)
        predicted = sum(other[i] for other in matrix)
        if not support:
            raise ValueError("Missing reference class")
        rows.append({"class": names[i], "n": support, "recall": row[i] / support,
                     "precision": row[i] / predicted if predicted else None,
                     "errors": {names[j]: n for j, n in enumerate(row) if i != j and n}})
    if abs(mean(r["recall"] for r in rows) - report["holdout_balanced_accuracy"]) > 1e-8:
        raise ValueError("Reported accuracy does not match the confusion matrix")
    return rows


if __name__ == "__main__":
    source = Path(__file__).with_name("simulation-benchmark.json")
    print(json.dumps(summarize(json.loads(source.read_text())), indent=2))
