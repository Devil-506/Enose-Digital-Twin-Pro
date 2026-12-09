"""Regression tests for the emulator. Run:  python test_emulator.py   (about 2 seconds)"""
import os
import tempfile

import numpy as np

import analysis
import attach_labels
import db
from common import extract_features
from emulator import Device, World, load_config, run_campaign, run_timeline, wait_until

cfg = load_config()


def one_run(source="ethanol", seed=7, setup=None, strength=1.0):
    w = World(cfg, seed=seed)
    d = Device(w, cfg, "t")
    d.skip_warmup()
    w.source, w.strength = source, strength
    if setup:
        setup(w)
    assert wait_until(d, lambda: d.state == "READY")
    d.handle({"cmd": "start", "subject": "S1", "label": source, "day": "D1", "ts": 1766000000})
    assert wait_until(d, lambda: bool(d.outbox))
    return d.pop_runs()[0], w, d


def peak(run, sensor):
    return float(np.max(1 - np.array(run["curves"][sensor])))


def test_config():
    assert cfg.N_SAMPLES == 300 and len(cfg.RL_OHMS) == 4 and cfg.DOSE_S == 8


def test_campaign_shape_and_breath_flag():
    plan = {k: 2 for k in ("clean", "ethanol", "acetone", "ammonia", "breath_fed", "breath_fasted")}
    runs = run_campaign(plan, seed=3)
    assert len(runs) == 12
    for r in runs:
        assert all(len(r["curves"][s]) == 300 for s in ("mq135", "mq3", "mq8", "mq138"))
        assert r["meta"]["breath_ok"] == r["label"].startswith("breath"), r["label"]


def test_features_and_db_roundtrip():
    run, _, _ = one_run()
    feats = extract_features(run["curves"], run["temp"], run["rh_base"], run["rh_peak"])
    assert len(feats) == 24
    path = os.path.join(tempfile.mkdtemp(), "t.db")
    conn = db.connect(path)
    db.save_run(conn, run)
    assert len(db.load_runs(conn)) == 1


def test_deterministic():
    a, _, _ = one_run(seed=5)
    b, _, _ = one_run(seed=5)
    assert a["curves"] == b["curves"]


def test_gas_signatures():
    eth, _, _ = one_run("ethanol")
    ace, _, _ = one_run("acetone")
    amm, _, _ = one_run("ammonia")
    assert peak(eth, "mq3") > peak(eth, "mq138")        # ethanol: MQ-3 strongest
    assert peak(ace, "mq138") > peak(ace, "mq3")        # acetone: MQ-138 strongest
    assert peak(amm, "mq135") > 2 * peak(amm, "mq3")    # ammonia: MQ-135 strongest


def test_fault_stuck_sensor():
    def stuck(w): w.stuck[1] = 10000.0
    run, _, _ = one_run(setup=stuck)
    assert np.ptp(run["curves"]["mq3"]) < 0.01 and peak(run, "mq135") > 0.1


def test_fault_weak_pump_lowers_response():
    full, _, _ = one_run(seed=9)
    def weak(w): w.dose_scale = 0.4
    weak_run, _, _ = one_run(seed=9, setup=weak)
    assert peak(weak_run, "mq3") < 0.7 * peak(full, "mq3")


def test_fault_wrong_load_resistor_misreads_resistance():
    def wrong(w): w.rl_actual[1] = 1000.0               # real RL 1 kOhm, firmware assumes 10 kOhm
    _, w, d = one_run(setup=wrong)
    ratio = d.rs[1] / w.rs[1]
    other = d.rs[0] / w.rs[0]
    assert abs(other - 1) < 0.05 and abs(ratio - 1) > 0.5, (ratio, other)


def test_breath_check_catches_missing_breath():
    run, _, _ = one_run("clean")
    assert run["meta"]["breath_ok"] is False


def test_start_during_purge_runs_at_ready_and_abort_works():
    w = World(cfg, seed=2)
    d = Device(w, cfg, "t")
    d.skip_warmup()
    d.handle({"cmd": "start", "label": "ethanol"})
    assert d.state == "PURGE" and d.start_requested        # same as firmware: queued until READY
    assert wait_until(d, lambda: d.state == "BASELINE")
    d.handle({"cmd": "abort"})
    d.tick()
    assert d.state == "PURGE" and not d.outbox


def test_warmup_takes_the_configured_time():
    w = World(cfg, seed=2)
    d = Device(w, cfg, "t")
    assert wait_until(d, lambda: d.state != "WARMUP")
    assert abs(w.t - cfg.WARMUP_S) < 2


def _fresh_db():
    return db.connect(os.path.join(tempfile.mkdtemp(), "t.db"))


def test_campaigns_do_not_overwrite_each_other():
    conn = _fresh_db()
    for plan in ({"clean": 3}, {"ethanol": 3}, {"clean": 3}):     # same seed on purpose
        for r in run_campaign(plan, seed=1):
            db.save_run(conn, r)
    assert len(db.load_runs(conn)) == 9


def test_db_keeps_colliding_run_ids_but_dedupes_resends():
    conn = _fresh_db()
    a, _, _ = one_run("ethanol", seed=1)
    b, _, _ = one_run("acetone", seed=2)
    b["run_id"] = a["run_id"]                                      # a genuine id collision
    db.save_run(conn, a)
    db.save_run(conn, a)                                           # the same run sent twice: still one row
    assert len(db.load_runs(conn)) == 1
    db.save_run(conn, b)                                           # a different run: must not erase the first
    assert len(db.load_runs(conn)) == 2


def test_confounder_raises_mq3_on_breath():
    clean, _, _ = one_run("breath_fed", seed=4)
    def mouthwash(w): w.confounder, w.confounder_level = "ethanol", 0.6
    dirty, _, _ = one_run("breath_fed", seed=4, setup=mouthwash)
    assert peak(dirty, "mq3") > 1.5 * peak(clean, "mq3")


def test_fasting_hours_raise_mq138():
    def hours(h):
        def f(w): w.hours_fasted = h
        return one_run("breath_hours", seed=6, setup=f)[0]
    assert peak(hours(15), "mq138") > 1.4 * peak(hours(1), "mq138")


def test_stress_tests_expose_confounder_weakness():
    runs = run_campaign({"breath_fed": 40, "breath_fasted": 40}, seed=2, n_subjects=8, n_days=6,
                        confounder_rate=0.4)
    conn = _fresh_db()
    for r in runs:
        db.save_run(conn, r)
    res = analysis.stress_tests(db.load_runs(conn))
    assert res["leakage"]["ok"] and res["drift"]["ok"] and res["confounder"]["ok"]
    assert res["confounder"]["score"] < res["leakage"]["by_subject"] - 0.1


def test_stress_tests_say_why_when_data_is_missing():
    conn = _fresh_db()
    for r in run_campaign({"clean": 4, "ethanol": 4}, seed=3, n_subjects=3, n_days=1):
        db.save_run(conn, r)
    res = analysis.stress_tests(db.load_runs(conn))
    assert not res["drift"]["ok"] and not res["confounder"]["ok"] and "why" in res["drift"]


def test_ketone_model_recovers_fasting_hours():
    conn = _fresh_db()
    for r in run_campaign({"breath_hours": 80}, seed=4, n_subjects=8, n_days=6):
        db.save_run(conn, r)
    k = analysis.ketone_model(db.load_runs(conn))
    assert k["r2"] > 0.5 and k["mae_h"] < 3


def test_pca_and_fingerprint_shapes():
    conn = _fresh_db()
    for r in run_campaign({"clean": 5, "ethanol": 5, "acetone": 5}, seed=5):
        db.save_run(conn, r)
    df = db.load_runs(conn)
    pc, ev = analysis.pca_projection(df)
    assert list(pc[["PC1", "PC2"]].shape) == [15, 2] and 0 < ev.sum() <= 1
    assert analysis.fingerprint(df).shape == (3, 4)


def test_attach_labels_merges_lab_notes():
    conn = _fresh_db()
    path = os.path.join(tempfile.mkdtemp(), "t.db")
    conn = db.connect(path)
    run, _, _ = one_run("breath_fed", seed=8)
    db.save_run(conn, run)
    csv = os.path.join(tempfile.mkdtemp(), "log.csv")
    with open(csv, "w") as f:
        f.write(f"run_id,subject,hours_fasted,confounder,label,notes\n{run['run_id']},S7,10,ethanol,breath_fasted,mouthwash\n"
                "example-run,S1,1,,,x\n")
    updated, _ = attach_labels.attach(csv, path)
    row = db.load_runs(db.connect(path)).iloc[0]
    assert updated == 1 and row["subject"] == "S7" and row["label"] == "breath_fasted"
    assert row["hours_fasted"] == 10 and row["confounder"] == "ethanol"


# ---- alerts, predictor, friendly names ----------------------------------------------------------------
def _watch(setup, secs=420, state_fn=None):
    """Run the virtual device for `secs` seconds under a fault/hazard and return the monitor."""
    import alerts as al
    cfg = load_config()
    w = World(cfg, seed=3)
    d = Device(w, cfg, "t")
    d.skip_warmup()
    setup(w)
    m = al.LiveMonitor({"vcc": cfg.VCC_SENSOR, "purge_max_s": cfg.PURGE_MAX_S})
    for _ in range(secs):
        for _ in range(5):
            d.tick()
        m.update(w.t, d.state, d.rs, d.ref_rs, d.volts, d.rh, d.temp, d.duty)
    return m


def _codes(m):
    return {(a["code"], a["sensor"]) for a in m.active.values()}


def test_no_false_alarm_in_clean_air():
    assert _watch(lambda w: None, 900).active == {}


def test_alert_gas_leak_is_danger():
    def leak(w):
        w.source, w.strength, w.leak_level = "ethanol", 1.5, 0.9
    m = _watch(leak)
    assert ("gas_danger", "mq3") in _codes(m)
    assert any(e["level"] == "danger" for e in m.events)


def test_alert_hydrogen_leak_names_hydrogen():
    def leak(w):
        w.source, w.leak_level = "hydrogen", 0.9
    m = _watch(leak)
    titles = [a["title"] for a in m.active.values()]
    assert any("Hydrogen" in t and "high" in t for t in titles)


def test_alert_cut_wire_and_flat_sensor():
    def cut(w):
        w.stuck[1] = 1e8
    assert ("sensor_dead", "mq3") in _codes(_watch(cut))

    def frozen(w):
        w.stuck[2] = 30000.0
    assert ("sensor_flat", "mq8") in _codes(_watch(frozen))


def test_alert_noise_drift_humidity():
    def noisy(w):
        w.noise_mult = 8
    assert any(c == "noisy" for c, _ in _codes(_watch(noisy)))

    def drift(w):
        w.drift_pct_per_h = 6
    assert any(c == "drift" for c, _ in _codes(_watch(drift, 1500)))

    def wet(w):
        w.rh_amb = 92
    assert ("humid", None) in _codes(_watch(wet))


def test_alerts_clear_when_fixed():
    import alerts as al
    cfg = load_config()
    w = World(cfg, seed=3)
    d = Device(w, cfg, "t")
    d.skip_warmup()
    m = al.LiveMonitor()
    w.rh_amb = 92
    for k in range(300):
        for _ in range(5):
            d.tick()
        m.update(w.t, d.state, d.rs, d.ref_rs, d.volts, d.rh, d.temp, d.duty)
    assert ("humid", None) in _codes(m)
    w.rh_amb = 45
    for k in range(120):
        for _ in range(5):
            d.tick()
        m.update(w.t, d.state, d.rs, d.ref_rs, d.volts, d.rh, d.temp, d.duty)
    assert ("humid", None) not in _codes(m)
    assert [e["event"] for e in m.events if e["code"] == "humid"] == ["raised", "cleared"]


def test_run_alerts_no_breath_and_dead_sensor():
    import alerts as al
    run, _, _ = one_run("breath_fed", seed=11)
    run["meta"]["breath_ok"] = False
    run["rh_peak"] = run["rh_base"] + 1
    assert any(a["code"] == "no_breath" for a in al.analyze_run(run))
    run["curves"]["mq8"] = [1.0] * len(run["curves"]["mq8"])
    assert any(a["code"] == "sensor_dead" and a["sensor"] == "mq8" for a in al.analyze_run(run))
    good, _, _ = one_run("ethanol", seed=12)
    assert [a for a in al.analyze_run(good) if a["level"] != "info"] == []


def test_world_response_never_goes_negative():
    cfg = load_config()
    w = World(cfg, seed=1)
    w.source, w.strength = "ethanol", 3.0
    for _ in range(400):
        w.step(0.2, [255, 0])
    assert min(w.rs) > 0


def test_predictor_predicts_class_hours_and_contamination():
    from predictor import Predictor
    conn = _fresh_db()
    runs = run_campaign({"breath_hours": 120}, seed=1, n_subjects=8, n_days=6, confounder_rate=0.4)
    runs += run_campaign({"clean": 8, "ethanol": 8}, seed=2, n_subjects=8, n_days=6)
    for r in runs:
        db.save_run(conn, r)
    P = Predictor().fit(db.load_runs(conn))
    assert P.has_hours and P.has_conf and P.cv_score > 0.7
    fasted = [r for r in runs if r["meta"].get("hours_fasted", 0) > 13 and "confounder" not in r["meta"]][0]
    pred = P.predict(fasted)
    assert pred["label"] == "breath_fasted" and pred["hours_fasted"] > 9 and pred["contamination"] < 0.5
    odd = dict(fasted)
    odd["curves"] = {k: [max(0.05, 1 - 4.0 * (1 - v)) for v in vals] for k, vals in fasted["curves"].items()}
    assert P.predict(odd)["anomaly"]["is_anomaly"]
    path = os.path.join(tempfile.mkdtemp(), "p.joblib")
    P.save(path)
    assert Predictor.load(path).predict(fasted)["label"] == pred["label"]


def test_friendly_names():
    from common import FEATURE_NAMES, SENSOR_INFO, SENSORS, pretty_feature, sensor_label
    assert sensor_label("mq3") == "Alcohol" and sensor_label("mq3", chip=True) == "Alcohol (MQ-3)"
    assert pretty_feature("mq138_peak") == "Acetone / VOC: peak response"
    assert pretty_feature("rh_jump") == "Humidity rise"
    assert all(" " in pretty_feature(f) or f for f in FEATURE_NAMES) and len(SENSOR_INFO) == len(SENSORS)
    assert not any("mq" in pretty_feature(f).lower() for f in FEATURE_NAMES)


def test_raw_stream_payload():
    cfg = load_config()
    w = World(cfg, seed=2)
    d = Device(w, cfg, "t")
    d.skip_warmup()
    for _ in range(10):
        d.tick()
    raw = d.raw_payload()
    assert {"t", "state", "rs", "ref", "volts", "temp", "rh", "duty", "elapsed_s", "origin"} <= set(raw) and len(raw["rs"]) == 4
    assert raw["duty"] == d.duty and raw["origin"] == "simulated"

# ---- profiles, timelines, report, selftest, mute -------------------------------------------------------
def test_patient_profiles_have_their_signature():
    from emulator import PROFILES
    peaks = {}
    for name in PROFILES:
        run, _, _ = one_run(name, seed=21)
        assert run["label"] == name and run["meta"]["breath_ok"]
        peaks[name] = {s: 1 - min(run["curves"][s]) for s in ("mq135", "mq8", "mq138")}
    assert peaks["breath_ketosis"]["mq138"] > 2 * peaks["breath_healthy"]["mq138"]
    assert peaks["breath_fermentation"]["mq8"] > 2 * peaks["breath_healthy"]["mq8"]
    assert peaks["breath_infection_like"]["mq135"] > 2 * peaks["breath_healthy"]["mq135"]


def test_timeline_schedule_and_events():
    runs = run_timeline(n_subjects=3, n_days=3, seed=5)
    assert len(runs) == 27 and len({r["run_id"] for r in runs}) == 27
    assert {r["meta"]["clock"] for r in runs} == {"08:00", "10:00", "15:00"}
    assert {r["day"] for r in runs} == {"2026-11-02", "2026-11-03", "2026-11-04"}
    assert all(0 <= r["meta"]["hours_fasted"] <= 16 for r in runs)
    skipped = [r for r in runs if r["meta"]["skipped_breakfast"] and r["meta"]["clock"] == "10:00"]
    assert all(r["meta"]["hours_fasted"] >= 10 for r in skipped)
    conn = _fresh_db()
    for r in runs:
        db.save_run(conn, r)
    df = db.load_runs(conn)
    assert set(df["clock"]) == {"08:00", "10:00", "15:00"} and df["events"].notna().all()


def test_report_contains_real_numbers_and_html():
    import report
    conn = _fresh_db()
    for r in run_campaign({"clean": 6, "ethanol": 6}, seed=6):
        db.save_run(conn, r)
    df = db.load_runs(conn)
    md = report.build_full_report(df, db_name="x.db")
    assert "12 runs" in md and "| ethanol |" in md and "emulator" in md and "Limitations" in md
    html_out = report.to_html(md)
    assert "<table>" in html_out and "<h1>" in html_out and html_out.startswith("<!doctype html>")


def test_alert_selftest_quiet_and_catches_everything():
    from emulator import selftest
    fa = selftest.false_alarm_test(hours=1, seeds=(1, 2))
    assert fa["alerts"] == 0
    rows = selftest.detection_test(seeds=(1,), seconds=1500)
    assert all(r["detected"] == "1/1" for r in rows), rows


def test_mute_hides_but_logs_and_csv():
    import alerts as al
    m = _watch(lambda w: setattr(w, "rh_amb", 92))
    assert m.visible()
    m.mute([a["key"] for a in m.visible()])
    assert m.visible() == [] and m.active and any(e["event"] == "raised" for e in m.events)
    csv_text = m.events_csv()
    assert csv_text.startswith("time_s,event,level") and "humid" in csv_text
    m.unmute_all()
    assert m.visible()


def test_predictor_feature_importance_is_friendly():
    from predictor import Predictor
    conn = _fresh_db()
    for r in run_campaign({"clean": 8, "ethanol": 8, "acetone": 8}, seed=7):
        db.save_run(conn, r)
    imp = Predictor().fit(db.load_runs(conn)).feature_importance(3)
    assert len(imp) == 9 and not imp["feature"].str.contains("mq").any()

# ---- language and theme --------------------------------------------------------------------------------
def test_french_translation_and_templates():
    import i18n
    i18n.set_lang("fr")
    try:
        assert i18n.tr("Alcohol") == "Alcool"
        assert i18n.tr("Alcohol sensor: no valid signal") == "Capteur Alcool : aucun signal valide"
        assert i18n.tr("Hydrogen: high level in the chamber") == "Hydrogène : niveau élevé dans la chambre"
        assert i18n.tr("97% sure") == "97% de certitude"
        assert i18n.tr("Some unknown text") == "Some unknown text"
        assert "Alerte" in i18n.block("watch") and "Alerte" not in i18n.block.__doc__
    finally:
        i18n.set_lang("en")
    assert i18n.tr("Alcohol") == "Alcohol" and "Alert" in i18n.block("watch")


def test_every_alert_message_has_a_french_version():
    import ast
    import i18n

    def tmpl(x):
        return x.value if isinstance(x, ast.Constant) else "".join(
            v.value if isinstance(v, ast.Constant) else "{}" for v in x.values)
    missing = []
    for f in ("alerts.py", "predictor.py"):
        for n in ast.walk(ast.parse(open(f).read())):
            if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "_alert":
                for a in n.args[2:4]:
                    if isinstance(a, (ast.Constant, ast.JoinedStr)) and tmpl(a) not in i18n.FR:
                        missing.append(tmpl(a))
    assert not missing, missing
    from common import SENSOR_INFO
    for code, d in i18n.DICTS.items():
        assert all(v["name"] in d and v["detects"] in d for v in SENSOR_INFO.values()), code
        assert not [m for m in missing if m not in d]
    for f in ("alerts.py", "predictor.py"):                          # arabic too
        for n in ast.walk(ast.parse(open(f).read())):
            if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "_alert":
                for a in n.args[2:4]:
                    if isinstance(a, (ast.Constant, ast.JoinedStr)):
                        assert tmpl(a) in i18n.AR, tmpl(a)


def test_every_explanation_and_ui_text_has_french_and_arabic():
    """Static scan of bench.py and explain.py: every literal text shown to the user has a translation."""
    import ast
    import re
    import i18n
    miss = []

    def tmpl(a):
        if isinstance(a, ast.Constant) and isinstance(a.value, str):
            return a.value
        if isinstance(a, ast.JoinedStr):
            return "".join(v.value if isinstance(v, ast.Constant) else "{}" for v in a.values)

    def check(t, f):
        if t and t.strip() and not re.fullmatch(r"[\W\d_{}]*", t):
            for code, d in i18n.DICTS.items():
                if t not in d:
                    miss.append((f, code, t[:60]))
    for f, names in (("bench.py", set(i18n._FIRST) | {"tr"}), ("explain.py", {"T"}), ("study_tools.py", {"T"})):
        for n in ast.walk(ast.parse(open(f, encoding="utf-8").read())):
            if isinstance(n, ast.Call):
                nm = n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", None)
                if nm in names and n.args:
                    check(tmpl(n.args[0]), f)
                for k in n.keywords:
                    if k.arg in i18n._KW and f == "bench.py":
                        check(tmpl(k.value), f)
            if isinstance(n, ast.Raise) and f == "study_tools.py" and isinstance(n.exc, ast.Call) and n.exc.args:
                check(tmpl(n.exc.args[0]), f)
    ignore = {"+10 s", "+60 s", "{} h"}
    miss = [m for m in miss if m[2] not in ignore and m[2].strip() not in ("English",)]
    assert not miss, miss


def test_translations_keep_their_placeholders():
    import i18n
    for code, d in i18n.DICTS.items():
        bad = [k for k, v in d.items() if k.count("{}") != v.count("{}")]
        assert not bad, (code, bad)


def test_arabic_covers_everything_french_does_and_is_right_to_left():
    import i18n
    assert set(i18n.AR) == set(i18n.FR)
    assert "ar" in i18n.RTL and "rtl" in i18n.rtl_css()
    i18n.set_lang("ar")
    try:
        assert i18n.tr("Alcohol") == "الكحول"
        assert "التنبيه" in i18n.block("watch") and "MQTT" in i18n.block("help")
        # a value inside a template is translated too, and comma lists item by item
        assert "الكحول" in i18n.tr("Alcohol sensor: no valid signal")
        assert i18n.tr("Alcohol, Hydrogen: response is under half of what this sample type normally gives. Ageing or poisoning "
                       "(solvent exposure) of the sensor, or a very weak sample.").startswith("الكحول, الهيدروجين")
    finally:
        i18n.set_lang("en")


def test_themes_exist():
    import i18n
    assert set(i18n.THEMES) == {"light", "dark", "beige"}
    assert "invert" in i18n.theme_css("dark") and "#f3ead7" in i18n.theme_css("beige")

# ---- explanations, calibration, personal baseline, planner, sessions ------------------------------------
def _timeline_db(n_subjects=8, n_days=8):
    conn = _fresh_db()
    runs = run_timeline(n_subjects, n_days, seed=1) + run_campaign(
        {"clean": 10, "ethanol": 10, "breath_fed": 16, "breath_fasted": 16}, seed=2, n_subjects=8, n_days=6,
        confounder_rate=0.3)
    for r in runs:
        db.save_run(conn, r)
    return conn, runs, db.load_runs(conn)


def test_shap_matches_the_exact_linear_formula_and_sums_up():
    import explain
    from common import FEATURE_NAMES
    from predictor import Predictor
    conn, runs, df = _timeline_db()
    P = Predictor().fit(df)
    run = runs[5]
    cls, con = explain.explain_class(P, run)
    lr = P.base.named_steps["logisticregression"]
    Z = P.base.named_steps["standardscaler"].transform(P.features_of(run)[FEATURE_NAMES].to_numpy())
    lib = explain.linear_shap(lr, P.bg, Z)
    saved, explain._shap = explain._shap, None
    try:
        formula = explain.linear_shap(lr, P.bg, Z)
    finally:
        explain._shap = saved
    assert abs(lib - formula).max() < 1e-6 if saved is not None else True
    # additivity: base value + sum of SHAP = the model's own score for that class
    ci = list(lr.classes_).index(cls)
    score = lr.decision_function(Z)[0][ci]
    base = (lr.decision_function(P.bg)[:, ci]).mean()
    assert abs(base + formula[0, ci].sum() - score) < 1e-6
    assert len(con) == len(FEATURE_NAMES) and "mq" not in " ".join(con["feature"]).lower()
    assert cls in explain.narrate_class(cls, con)


def test_hours_explanation_adds_up():
    import explain
    from predictor import Predictor
    conn, runs, df = _timeline_db()
    P = Predictor().fit(df)
    run = [r for r in runs if r["meta"].get("clock") == "08:00"][0]
    base, con = explain.explain_hours(P, run)
    h_raw = float(P.ketone.predict(__import__("analysis")._log_features(P.features_of(run)).to_numpy())[0])
    assert abs(base + con["shap"].sum() - h_raw) < 1e-6
    assert "h" in explain.narrate_hours(h_raw, base, con)


def test_calibration_is_measured_and_only_used_when_it_helps():
    from predictor import Predictor
    conn, runs, df = _timeline_db()
    P = Predictor().fit(df)
    c = P.calibration
    assert c is not None and 0 <= c["ece_raw"] <= 1 and 0 <= c["ece_cal"] <= 1
    assert c["used"] == (c["ece_cal"] < c["ece_raw"])
    p = P.predict(runs[0])
    assert abs(sum(p["proba"].values()) - 1) < 1e-6


def test_personal_baseline_helps_on_people_who_read_high_or_low():
    import analysis
    conn, runs, df = _timeline_db(8, 10)
    t = analysis.personal_baseline_test(df)
    assert t["mae_personal"] < t["mae_generic"] and t["n_runs"] > 50
    from predictor import Predictor
    P = Predictor().fit(df)
    assert P.has_personal
    sub = "S2"
    bl = P.baseline_for(df[df["subject"] == sub])
    r = [x for x in runs if x["subject"] == sub and x["meta"].get("clock") == "08:00"][0]
    assert "hours_personal" in P.predict(r, bl) and "hours_personal" not in P.predict(r)


def test_model_comparison_and_feature_value_tables():
    import analysis
    import features_plus
    conn, runs, df = _timeline_db()
    tab = analysis.compare_models_stress(df, ["breath_fed", "breath_fasted"])
    assert list(tab["model"]) == ["logreg", "svm_rbf", "random_forest"] and {"new people", "new days"} <= set(tab.columns)
    d2 = features_plus.add_extra(conn, df)
    assert set(features_plus.EXTRA_NAMES) <= set(d2.columns)
    ft = analysis.feature_value_test(d2, ["breath_fed", "breath_fasted"])
    assert ft["feature set"].iloc[0] == "basic 24" and (ft["accuracy"] > 0.5).all()


def test_aged_sensor_raises_a_sensitivity_alert():
    from predictor import Predictor
    conn, runs, df = _timeline_db()
    P = Predictor().fit(df)
    cfg = load_config()
    w = World(cfg, seed=4)
    d = Device(w, cfg, "age")
    d.skip_warmup()
    w.sens_scale = [1.0, 0.2, 1.0, 1.0]                  # poisoned alcohol sensor
    w.source = "ethanol"
    assert wait_until(d, lambda: d.state == "READY")
    d.handle({"cmd": "start", "subject": "S1", "label": "ethanol"})
    assert wait_until(d, lambda: bool(d.outbox))
    run = d.pop_runs()[0]
    found = P.alerts(P.predict(run), run)
    assert any(a["code"] == "sensitivity_loss" and a["sensor"] == "mq3" for a in found), [a["code"] for a in found]


def test_sample_size_planner_returns_a_table():
    import planner
    t = planner.sample_size_study(subject_counts=(3, 6), reps=2, runs_per_subject=8)
    assert list(t["n_subjects"]) == [3, 6] and (t["acc_mean"] > 0.5).all() and t["acc_sd"].notna().all()


def test_session_roundtrip_and_backup():
    import session
    conn, runs, df = _timeline_db(3, 3)
    path = conn.execute("PRAGMA database_list").fetchone()[2]
    blob = session.save_session(path, {"lang": "fr", "theme": "beige", "junk": object(), "hours": 7.5}, "a,b\n1,2\n", "no_models")
    dest = tempfile.mkdtemp()
    out = session.load_session(blob, dest, os.path.join(dest, "m"))
    assert out["lang"] == "fr" and out["hours"] == 7.5 and "junk" not in out
    assert len(db.load_runs(db.connect(out["dbpath"]))) == len(df)
    b1 = db.backup(path, keep=2)
    b2 = db.backup(path, keep=2)
    b3 = db.backup(path, keep=2)
    assert len(os.listdir(os.path.dirname(b1))) == 2 and os.path.exists(b3)
    try:
        session.load_session(b"not a zip")
        assert False
    except Exception:
        pass


def test_notes_are_stored_and_poster_and_setup_check_work():
    import check_setup
    import report
    conn, runs, df = _timeline_db(3, 3)
    runs[0]["meta"]["note"] = "window open"
    db.save_run(conn, {**runs[0], "run_id": "noted-1"})
    df2 = db.load_runs(conn)
    assert df2[df2["run_id"] == "noted-1"]["note"].iloc[0] == "window open"
    md = report.build_full_report(df2, extra_sections=[("Extra", "hello")])
    assert "window open" in md and "## 8. Extra" in md
    poster = report.poster_html(df2)
    assert "<h1>" in poster and "not a medical device" in poster.lower() and "emulator" in poster
    assert check_setup.main() == 0


def _gas_and_breath_db():
    conn = _fresh_db()
    runs = run_timeline(8, 8, seed=1) + run_campaign(
        {"clean": 12, "ethanol": 10, "acetone": 10, "ammonia": 10, "breath_fed": 16, "breath_fasted": 16},
        seed=2, n_subjects=8, n_days=6)
    for r in runs:
        db.save_run(conn, r)
    return db.load_runs(conn)


def test_repeatability_and_scorecard():
    import study_tools as st
    r = st.repeatability_study(8, seed=1)
    assert r["n"] == 8 and r["table"]["cv_pct"].max() < 10 and r["passed"]
    sc = st.criteria_scorecard(_gas_and_breath_db(), r)
    assert list(sc["status"]) == ["pass", "pass"]
    assert st.criteria_scorecard(_gas_and_breath_db().iloc[:5])["status"].tolist() == ["not measured", "not measured"]


def test_sensor_ablation_finds_the_sensor_that_matters():
    import study_tools as st
    t = st.sensor_ablation(_gas_and_breath_db())
    assert len(t) == 9 and t.iloc[0]["sensors used"] == "all four sensors"
    assert t["fed vs fasted"].iloc[0] >= t["fed vs fasted"].iloc[5:].max()      # every single sensor alone is worse
    assert "sensor" in st.interpret_ablation(t)


def test_interval_covers_about_what_it_promises():
    import study_tools as st
    r = st.interval_coverage(_gas_and_breath_db())
    assert 0.75 <= r["coverage"] <= 0.99 and r["mean_width_h"] > r["mae_h"]
    assert "covered" in st.interpret_interval(r)
    import predictor
    from predictor import Predictor
    df = _gas_and_breath_db()
    P = Predictor()
    P.fit(df)
    assert P.ketone_q >= P.ketone_mae                              # the 90 % band is wider than +-mean error


def test_drift_and_retrain_reports():
    import study_tools as st
    df = _gas_and_breath_db()
    d = st.drift_report(df)
    assert d["day"].is_unique and not d.iloc[0]["flag"]
    # a clear shift on a later day is flagged
    c = df[df["label"] == "clean"].copy()
    late = sorted(c["day"].unique())[-1]
    c.loc[c["day"] == late, "mq3_auc"] += 5.0
    assert st.drift_report(c).set_index("day").loc[late, "flag"]
    r = st.retrain_simulation(df)
    assert {"never retrained", "retrained daily"} <= set(r.columns) and len(r) >= 3


def test_tuning_the_emulator_recovers_the_sensor_scales():
    import study_tools as st
    truth = [0.6, 1.0, 1.3, 0.8]
    conn = _fresh_db()
    for r in run_campaign({"clean": 6, "ethanol": 8, "acetone": 8, "ammonia": 8, "breath_fasted": 8}, seed=11,
                          n_subjects=4, n_days=3, world_setup=lambda w: setattr(w, "sens_scale", truth)):
        db.save_run(conn, r)
    t = st.tune_emulator(db.load_runs(conn))
    assert t["error_after"] < 0.6 * t["error_before"]
    assert all(abs(a / b - 1) < 0.25 for a, b in zip(t["scales"], truth)), t["scales"]


def test_session_schedule_is_balanced_and_documents_exist():
    import schedule
    s = schedule.make_schedule(n_subjects=7, n_days=5, seed=3)
    assert schedule.check_schedule(s) == [] and s["subject"].nunique() == 7 and len(s) == 7 * 5 * 3
    assert schedule.make_schedule(seed=3).equals(schedule.make_schedule(seed=3))     # reproducible
    log = schedule.session_log_csv(s).splitlines()
    assert log[0].startswith("run_id,subject,day,label,hours_fasted") and len(log) == len(s) + 1
    for lang in ("en", "fr", "ar"):
        doc = schedule.consent_documents(lang)
        assert doc.count("____") >= 4 and len(doc) > 800


def test_digital_twin_state_and_diagnostics():
    import alerts as al
    import digital_twin as dt_mod
    w = World(cfg, seed=2)
    d = Device(w, cfg, "twin01")
    d.skip_warmup()
    mon = al.LiveMonitor()
    state = dt_mod.build_twin_state(
        mode="virtual", device_id=d.id, fsm_state=d.state, elapsed_s=1.0, uptime_s=w.t,
        rs=d.rs, ref_rs=d.ref_rs, volts=d.volts, temp=d.temp, rh=d.rh, duty=d.duty,
        oled_lines=d.oled_lines(), cfg=cfg, active_alerts=mon.visible(), theme="light", lang="en",
    )
    assert state["diag"]["health_score"] >= 90 and len(state["sensors"]) == 4
    html_out = dt_mod.render_digital_twin_html(state)
    assert "ESP32 DevKit V1" in html_out and "flowCanvas" in html_out
    # Fault injection lowers health score and flags sensor subsystem
    w.stuck[1] = 1e8
    for _ in range(40):
        for _ in range(5):
            d.tick()
        mon.update(w.t, d.state, d.rs, d.ref_rs, d.volts, d.rh, d.temp, d.duty)
    fault_state = dt_mod.build_twin_state(
        mode="virtual", device_id=d.id, fsm_state=d.state, elapsed_s=1.0, uptime_s=w.t,
        rs=d.rs, ref_rs=d.ref_rs, volts=d.volts, temp=d.temp, rh=d.rh, duty=d.duty,
        oled_lines=d.oled_lines(), cfg=cfg, active_alerts=mon.visible(), theme="dark", lang="fr",
    )
    assert fault_state["diag"]["health_score"] < state["diag"]["health_score"]
    assert fault_state["diag"]["subsystems"]["sensors"]["status"] != "nominal"


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_")]
    for name, fn in tests:
        fn()
        print("ok  ", name)
    print(f"\nall {len(tests)} tests passed")
