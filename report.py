"""One-click project report: Markdown (for editing) and a self-contained printable HTML page.

Pure functions. Every number comes from the arguments, so the report can only say what was measured.
"""
import html
import re
from datetime import date

import pandas as pd

import analysis
from common import SENSORS, sensor_label


def build_full_report(df, train_out=None, stress=None, ketone=None, predictor=None, alert_events=None,
                      detection=None, false_alarms=None, db_name="database", emulated=True, extra_sections=None):
    L = ["# Electronic nose breath analyzer: results report", "",
         f"Generated {date.today().isoformat()} from `{db_name}`. "
         + ("**All data in this report comes from the emulator**, so the numbers describe the software pipeline, "
            "not real sensors." if emulated else "Dataset is not certified as simulated-only; verify acquisition provenance. No clinical validation is implied."), "",
         "## 1. Dataset", "",
         f"{len(df)} runs, {df['subject'].nunique()} subjects, {df['day'].nunique()} days.", "",
         "| class | runs |", "| --- | --- |"]
    L += [f"| {k} | {v} |" for k, v in df["label"].value_counts().items()]

    fp = analysis.fingerprint(df)
    L += ["", "## 2. Smell signature of each class", "",
          "Mean peak response (1 - Rs/R0) of each sensor.", "",
          "| class | " + " | ".join(sensor_label(s) for s in SENSORS) + " |", "| --- |" + " --- |" * len(SENSORS)]
    for lab, row in fp.iterrows():
        L.append(f"| {lab} | " + " | ".join(f"{row[s]:.2f}" for s in SENSORS) + " |")

    if train_out:
        L += ["", "## 3. Classification (cross-validated, split by subject)", "",
              "| model | balanced accuracy |", "| --- | --- |"]
        L += [f"| {r['name']} | {r['score']:.3f} |" for r in train_out["results"]]
        labels = train_out["labels"]
        L += ["", f"Best: **{train_out['best']['name']}**. Confusion matrix (rows true, columns predicted):", "",
              "| | " + " | ".join(labels) + " |", "| --- |" + " --- |" * len(labels)]
        for lab, row in zip(labels, train_out["best"]["confusion"]):
            L.append(f"| {lab} | " + " | ".join(str(int(v)) for v in row) + " |")
    if stress:
        lk, dr, cf = stress["leakage"], stress["drift"], stress["confounder"]
        L += ["", "## 4. Stress tests", ""]
        L.append(f"- New people: random split {lk['random_split']:.3f} vs split by subject {lk['by_subject']:.3f}."
                 if lk["ok"] else f"- New people: not run ({lk['why']}).")
        L.append(f"- New days: trained on {', '.join(dr['train_days'])}, tested on {', '.join(dr['test_days'])}: "
                 f"{dr['score']:.3f}." if dr["ok"] else f"- New days: not run ({dr['why']}).")
        L.append(f"- Mouthwash or acetone on the breath ({cf['n_test']} runs): {cf['score']:.3f}."
                 if cf["ok"] else f"- Confounders: not run ({cf['why']}).")
    if ketone:
        L += ["", "## 5. Ketone score (hours since last meal)", "",
              f"Cross-validated by subject on {ketone['n']} breath runs: R² = {ketone['r2']:.2f}, "
              f"mean absolute error = {ketone['mae_h']:.1f} h."]
    if predictor is not None:
        sm = predictor.summary()
        L += ["", "## 6. Predictor", "",
              f"Trained on {sm['runs']} runs ({', '.join(sm['classes'])}). Cross-validated balanced accuracy: "
              + (f"{sm['cv_balanced_accuracy']:.3f}." if sm["cv_balanced_accuracy"] is not None else "n/a."),
              f"Hours-since-meal model: {'yes' if sm['hours_model'] else 'no'}. "
              f"Contamination model: {'yes' if sm['contamination_model'] else 'no'}."]
        imp = predictor.feature_importance(3)
        L += ["", "Strongest features per class:", "", "| class | feature | effect |", "| --- | --- | --- |"]
        L += [f"| {r['class']} | {r['feature']} | {r['pushes']} |" for _, r in imp.iterrows()]
    if detection or false_alarms or alert_events:
        L += ["", "## 7. Alerts", ""]
        if false_alarms:
            L.append(f"False alarms in clean air: {false_alarms['alerts']} in {false_alarms['hours']} simulated hours.")
        if detection:
            L += ["", "| scenario | detected | median delay (s) |", "| --- | --- | --- |"]
            L += [f"| {r['scenario']} | {r['detected']} | {r['median delay (s)']} |" for r in detection]
        if alert_events:
            raised = [e for e in alert_events if e["event"] == "raised"]
            L += ["", f"This session: {len(raised)} alerts raised "
                  f"({sum(e['level'] == 'danger' for e in raised)} danger, "
                  f"{sum(e['level'] == 'warning' for e in raised)} warning)."]
    n = 8
    for title, md in (extra_sections or []):
        L += ["", f"## {n}. {title}", "", md]
        n += 1
    if "note" in df and df["note"].notna().any():
        L += ["", f"## {n}. Notes taken during the runs", "", "| run | note |", "| --- | --- |"]
        L += [f"| {r.run_id} | {str(r.note).replace('|', '/')} |" for r in df[df["note"].notna()].head(50).itertuples()]
    L += ["", "## Limitations", "",
          "- Research prototype. It does not diagnose anything and makes no health claims.",
          "- The emulator is a plausible model, not real chemistry: emulated accuracy is not a project result.",
          "- MQ sensors are uncalibrated and cross-sensitive. Gas levels are relative responses, not ppm.",
          "- Fermentation and nitrogen indices have no ground truth and are hypotheses only.",
          "- Alerts are advisory and are not a gas-safety device."]
    return "\n".join(L)


def _inline(t):
    t = html.escape(t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    return re.sub(r"`(.+?)`", r"<code>\1</code>", t)


def to_html(md, title="E-nose report"):
    """Tiny Markdown to HTML converter for what build_full_report emits (headings, tables, bullets, text)."""
    out, table, listing = [], [], False

    def flush():
        nonlocal table, listing
        if table:
            rows = [r for r in table if not re.match(r"^\|[\s\-|]+\|$", r)]
            cells = [[_inline(c.strip()) for c in r.strip("|").split("|")] for r in rows]
            out.append("<table>" + "".join(
                "<tr>" + "".join(f"<{'th' if i == 0 else 'td'}>{c}</{'th' if i == 0 else 'td'}>" for c in row) + "</tr>"
                for i, row in enumerate(cells)) + "</table>")
            table = []
        if listing:
            out.append("</ul>")
            listing = False

    for line in md.split("\n"):
        if line.startswith("|"):
            table.append(line)
            continue
        flush()
        if line.startswith("# "):
            out.append(f"<h1>{_inline(line[2:])}</h1>")
        elif line.startswith("## "):
            out.append(f"<h2>{_inline(line[3:])}</h2>")
        elif line.startswith("- "):
            out.append("<ul>" if not listing else "")
            listing = True
            out.append(f"<li>{_inline(line[2:])}</li>")
        elif line.strip():
            out.append(f"<p>{_inline(line)}</p>")
    flush()
    css = ("body{font-family:system-ui,sans-serif;max-width:860px;margin:2rem auto;padding:0 1rem;color:#1a1a1a;line-height:1.5}"
           "table{border-collapse:collapse;margin:.6rem 0}td,th{border:1px solid #ccc;padding:.3rem .6rem;text-align:left}"
           "th{background:#f2f2f2}code{background:#f2f2f2;padding:0 .25rem}@media print{body{margin:0}}")
    return (f"<!doctype html><html><head><meta charset='utf-8'><title>{html.escape(title)}</title>"
            f"<style>{css}</style></head><body>{''.join(out)}</body></html>")


def poster_html(df, train_out=None, ketone=None, predictor=None, detection=None, false_alarms=None, emulated=True):
    """A one-page A4 poster (HTML, print it to PDF). Numbers come only from the arguments."""
    n_alert = f"{len(detection)} hazards tested" if detection else ""
    caught = sum(r["detected"].split("/")[0] == r["detected"].split("/")[1] for r in detection) if detection else 0
    stats = [(f"{len(df)}", "measurements"), (f"{df['subject'].nunique()}", "subjects"), ("4", "gas sensors")]
    if train_out:
        stats.append((f"{train_out['best']['score']:.0%}", "accuracy, by subject"))
    if ketone:
        stats.append((f"{ketone['mae_h']:.1f} h", "fasting-time error"))
    if detection:
        stats.append((f"{caught}/{len(detection)}", "hazards caught"))
    cards = "".join(f"<div class=s><b>{html.escape(a)}</b><span>{html.escape(b)}</span></div>" for a, b in stats)
    css = ("@page{size:A4;margin:12mm}body{font-family:system-ui,sans-serif;color:#1a1a1a;margin:0;line-height:1.4}"
           "h1{font-size:28px;margin:0 0 4px}.sub{color:#555;margin-bottom:14px}.row{display:flex;gap:10px;margin:10px 0}"
           ".s{flex:1;border:1px solid #ccc;border-radius:8px;padding:8px;text-align:center}.s b{display:block;font-size:22px}"
           ".s span{font-size:12px;color:#555}.flow{display:flex;gap:6px;align-items:center;margin:8px 0}"
           ".box{flex:1;background:#eef3f8;border-radius:8px;padding:8px;text-align:center;font-size:13px}"
           ".arrow{font-size:20px;color:#888}h2{font-size:16px;margin:14px 0 4px}ul{margin:4px 0 0 18px;padding:0;font-size:13px}"
           ".note{border-left:4px solid #c33;background:#fbeeee;padding:6px 10px;font-size:12px;margin-top:12px}")
    boxes = ["Breath", "4 gas sensors<br>+ humidity", "ESP32<br>pumps, purge", "Wi-Fi / MQTT", "Machine learning", "Predictions<br>+ alerts"]
    flow = '<span class=arrow>&rarr;</span>'.join(f"<div class=box>{b}</div>" for b in boxes)
    items = ["Sample type, plus hours since the last meal with an error band",
             "Chance of alcohol or acetone traces on the breath (mouthwash)",
             "A reliability rating and the features behind each answer (SHAP)",
             "Live alerts: gas leaks, dead or drifting sensors, bad runs"]
    li = "".join(f"<li>{html.escape(i)}</li>" for i in items)
    body = (f"<h1>Electronic nose breath analyzer</h1><div class=sub>Low-cost IoT breath sensing with machine learning. "
            f"Research prototype; component costs depend on the final build.</div><div class=row>{cards}</div>"
            f"<h2>How it works</h2><div class=flow>{flow}</div><h2>What the platform tells you</h2><ul>{li}</ul>"
            f"<h2>Tested how?</h2><ul><li>Cross-validation always splits by person, never mixes one person into training and test.</li>"
            f"<li>Stress tests: new people, new days, mouthwash on the breath, sensor ageing.</li>"
            f"<li>The firmware logic was compiled and run against a simulated device.</li></ul>"
            f"<div class=note>{'All numbers come from an emulator and describe the software, not real sensors. ' if emulated else ''}"
            "Not a medical device: no diagnosis. MQ sensors are uncalibrated and cross-sensitive.</div>")
    return f"<!doctype html><html><head><meta charset='utf-8'><title>E-nose poster</title><style>{css}</style></head><body>{body}</body></html>"
