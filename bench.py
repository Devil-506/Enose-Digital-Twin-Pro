"""E-Nose Digital Twin & Breath Analysis Platform.

  streamlit run bench.py

Integrates:
- Real-time Hardware & Fluidics Digital Twin (synchronized 1:1 with firmware/src/main.cpp or live ESP32 MQTT)
- Patient Metabolic Breath Twin (ketone fasting estimation, confounder detection, SHAP explanations)
- Streamlined 5-workspace clinical & research interface
"""
import json
import sys
import time
from collections import deque
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import altair as alt
import joblib
import numpy as np
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

import alerts as al
import analysis
import db
import digital_twin as dt_mod
import explain
import features_plus
import i18n
import planner
import report as rpt
import schedule as sched_mod
import session as sess_mod
import study_tools
from common import SENSOR_INFO, SENSORS, extract_features, pretty_feature, sensor_label
from devicelink import DeviceLink
from emulator import SOURCES, STAGE_A, STAGE_B, Device, World, load_config, run_campaign, run_timeline
from emulator import selftest
from emulator.campaign import PROFILE_STUDY
from i18n import tr
from predictor import Predictor
from train import evaluate

STRETCH = ({"width": "stretch"} if tuple(int(x) for x in st.__version__.split(".")[:2]) >= (1, 50)
           else {"use_container_width": True})
_HAS_FRAGMENT = hasattr(st, "fragment") or hasattr(st, "experimental_fragment")
_fragment = getattr(st, "fragment", None) or getattr(st, "experimental_fragment", None) or (lambda **kw: (lambda fn: fn))

st.set_page_config(page_title="E-Nose Digital Twin", page_icon="🫁", layout="wide")
ss = st.session_state
i18n.install(st)
if "pending_settings" in ss:
    for _k, _v in ss.pop("pending_settings").items():
        ss[_k] = _v
for _k, _opts in (("lang", i18n.LANGS), ("theme", i18n.THEMES)):
    if _k not in ss:
        ss[_k] = st.query_params.get(_k) if st.query_params.get(_k) in _opts else next(iter(_opts))
i18n.set_lang(ss.lang)
_top = st.sidebar.columns(2)
_top[0].selectbox("Language / Langue", list(i18n.LANGS), format_func=i18n.LANGS.get, key="lang")
_top[1].selectbox("Theme", list(i18n.THEMES), format_func=lambda k: i18n.THEMES[k], key="theme")
st.query_params["lang"], st.query_params["theme"] = ss.lang, ss.theme
i18n.set_lang(ss.lang)
st.markdown(i18n.theme_css(ss.theme), unsafe_allow_html=True)
if ss.lang in i18n.RTL:
    st.markdown(i18n.rtl_css(), unsafe_allow_html=True)

_CUSTOM_CSS = """<style>
.block-container {
    padding-top: 1.25rem;
    padding-bottom: 2.5rem;
    max-width: 1380px;
}
/* Segmented pill tab bar */
[data-testid="stTabs"] [role="tablist"] {
    gap: 6px;
    background: rgba(148, 163, 184, 0.10);
    padding: 6px;
    border-radius: 14px;
    border: 1px solid rgba(148, 163, 184, 0.22);
    margin-bottom: 12px;
}
[data-testid="stTabs"] [role="tab"] {
    border-radius: 10px;
    padding: 8px 16px;
    font-weight: 600;
    transition: all 0.22s ease;
    border: none !important;
}
[data-testid="stTabs"] [role="tab"]:hover {
    background: rgba(2, 132, 199, 0.10);
}
[data-testid="stTabs"] [aria-selected="true"] {
    background: #0284c7 !important;
    color: #ffffff !important;
    box-shadow: 0 4px 12px rgba(2, 132, 199, 0.28);
}
[data-testid="stTabs"] [data-baseweb="tab-highlight"] {
    display: none;
}
[data-testid="stTabs"] [role="tabpanel"] {
    animation: tabFade 0.28s ease-out;
}
@keyframes tabFade {
    from { opacity: 0; transform: translateY(6px); }
    to { opacity: 1; transform: translateY(0); }
}

/* Smooth buttons & interactive cards */
.stButton > button, .stDownloadButton > button {
    border-radius: 10px !important;
    font-weight: 600 !important;
    transition: transform 0.18s ease, box-shadow 0.18s ease, border-color 0.18s ease !important;
}
.stButton > button:hover, .stDownloadButton > button:hover {
    transform: translateY(-1px);
    box-shadow: 0 4px 12px rgba(15, 23, 42, 0.10);
}
div[data-testid="stMetric"] {
    background: linear-gradient(145deg, rgba(148, 163, 184, 0.08), rgba(2, 132, 199, 0.04));
    border: 1px solid rgba(148, 163, 184, 0.24);
    border-radius: 13px;
    padding: 12px 15px;
    transition: border-color 0.2s ease;
}
div[data-testid="stMetric"]:hover {
    border-color: rgba(2, 132, 199, 0.45);
}
[data-testid="stExpander"] {
    border-radius: 13px !important;
    border-color: rgba(148, 163, 184, 0.25) !important;
}
[data-testid="stVerticalBlockBorderWrapper"] {
    border-radius: 14px !important;
    border-color: rgba(148, 163, 184, 0.24) !important;
}
.hero-banner {
    background: linear-gradient(125deg, rgba(2,132,199,0.13) 0%, rgba(16,185,129,0.09) 60%, rgba(56,189,248,0.10) 100%);
    border: 1px solid rgba(2,132,199,0.28);
    border-radius: 16px;
    padding: 16px 20px;
    margin-bottom: 14px;
    box-shadow: 0 6px 20px rgba(2, 132, 199, 0.06);
}
.guide-strip {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    margin-top: 10px;
}
.guide-pill {
    font-size: 12px;
    font-weight: 600;
    padding: 5px 12px;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.55);
    border: 1px solid rgba(2, 132, 199, 0.22);
}
</style>"""
st.markdown(_CUSTOM_CSS, unsafe_allow_html=True)

NICE = {s: tr(sensor_label(s)) for s in SENSORS}
MODEL_PATH = Path("models/emulator.joblib")
PRED_PATH = Path("models/predictor.joblib")
ICON = {"danger": "🚨", "warning": "⚠️", "info": "ℹ️"}


def render_alerts(active, empty="All clear: no anomaly or danger detected."):
    if not active:
        st.success(empty, icon="✅")
    for a in active:
        text = f"**{tr(a['title'])}**  \n{tr(a['detail'])}"
        {"danger": st.error, "warning": st.warning}.get(a["level"], st.info)(text, icon=ICON[a["level"]])


def get_predictor():
    if "predictor" not in ss:
        ss.predictor = None  # train locally; never deserialize bundled/untrusted models
    return ss.predictor


def get_baseline(subject):
    if not ss.get("use_baseline", True) or not subject:
        return None
    try:
        df = db.load_runs(db.connect(ss.dbpath))
        return Predictor.baseline_for(df[df["subject"] == subject])
    except Exception:
        return None


def assess_run(run, *, hardware=False):
    pred = None
    P = get_predictor()
    origin = db.origin_for(run.get("device"), run.get("meta", {}))
    if P is not None and ss.get("predictor_data_origin") != origin:
        P = None
    if hardware and (ss.get("predictor_origin") != str(Path(ss.get("lk_db", "enose.db")).resolve()) or ss.get("predictor_data_origin") != db.origin_for(run.get("device"), run.get("meta", {}))):
        P = None
    if P is None and not hardware and origin == "simulated" and get_predictor() is None:
        try:
            demo_prepare()
            P = get_predictor()
        except Exception:
            P = None
    if P is not None:
        try:
            pred = P.predict(run, get_baseline(run.get("subject")) if not hardware else None)
        except Exception:
            pred = None
    found = al.analyze_run(run, {"min_rh_jump": cfg.MIN_RH_JUMP})
    if pred is not None:
        found = al.sorted_alerts(found + P.alerts(pred, run))
    return pred, found


def payload_for(conn, rid, label):
    raw = conn.execute("SELECT curves, meta FROM runs WHERE run_id=?", (rid,)).fetchone()
    m = json.loads(raw[1]) if raw[1] else {}
    return {"run_id": rid, "label": label, "curves": json.loads(raw[0]), "temp": m.get("temp", 0.0),
            "rh_base": m.get("rh_base", 0.0), "rh_peak": m.get("rh_peak", 0.0), "meta": m}


def demo_prepare():
    runs = run_campaign({"breath_hours": 100, "clean": 8, "ethanol": 8}, seed=11, n_subjects=8, n_days=5,
                        cfg=cfg, confounder_rate=0.4)
    conn = db.connect(":memory:")
    for r in runs:
        db.save_run(conn, r)
    P = Predictor().fit(db.load_runs(conn))
    conn.close()
    ss.predictor = P
    ss.predictor_origin = "synthetic demo"
    ss.predictor_data_origin = "simulated"


def md_table(df):
    cols = list(df.columns)
    return "\n".join(["| " + " | ".join(map(str, cols)) + " |", "| " + " | ".join("---" for _ in cols) + " |"]
                     + ["| " + " | ".join(str(v) for v in r) + " |" for r in df.itertuples(index=False)])


HOW_SHAP = ("How to read this: each bar is one measurement feature. Red bars push the model towards this answer, blue bars push "
            "away from it, and the length is how strongly. The bars add up to the difference between this run and an "
            "average training run. SHAP explains what the model does, not why a body behaves this way.")


def shap_bar(df, unit):
    d = df.head(8).copy()
    d["feature"] = d["feature"].map(tr)
    d["direction"] = np.where(d["shap"] > 0, "up", "down")
    return (alt.Chart(d).mark_bar().encode(
        x=alt.X("shap:Q", title=unit), y=alt.Y("feature:N", sort=None, title=None),
        color=alt.Color("direction:N", scale=alt.Scale(domain=["up", "down"], range=["#d9534f", "#337ab7"]), legend=None),
        tooltip=["feature", alt.Tooltip("shap:Q", format="+.2f")]).properties(height=240))


def show_prediction(pred, found=None, where="x", run=None, allow_expander=True):
    if pred is None:
        st.info("No predictor trained yet. Collect data in Cohort & Data, then train in AI Validation, or train a quick demo model now:")
        if st.button("Train a quick predictor now (about 10 s)", key=f"quickpred_{where}", type="primary"):
            with st.spinner("Collecting training data and training..."):
                demo_prepare()
            st.rerun()
    else:
        st.caption(tr("Model training source") + ": " + str(ss.get("predictor_data_origin", "unknown")))
        a, b, c, d = st.columns(4)
        a.metric("Predicted sample", pred["label"], f"{pred['confidence']:.0%} sure", delta_color="off")
        if pred["hours_fasted"] is not None:
            lo, hi = pred["hours_band"]
            b.metric("Hours since last meal", f"{pred['hours_fasted']:.1f} h", f"likely {lo:.0f} to {hi:.0f} h",
                     delta_color="off")
        else:
            b.metric("Hours since last meal", "n/a", "needs breath runs with known fasting time", delta_color="off")
        if pred["contamination"] is not None:
            c.metric("Alcohol/acetone on breath", f"{pred['contamination']:.0%}", "chance of contamination",
                     delta_color="off")
        else:
            c.metric("Alcohol/acetone on breath", "n/a", "needs breath runs with and without mouthwash",
                     delta_color="off")
        d.metric("Reliability", tr(pred["reliability"]).upper(), "; ".join(tr(n) for n in pred["notes"]) or "no concerns",
                 delta_color="off")
        if "hours_personal" in pred:
            lo, hi = pred["hours_personal_band"]
            st.write("**" + tr("With this person's own baseline:") + "** "
                     + tr(f"{pred['hours_personal']:.1f} h since the last meal (likely {lo:.0f} to {hi:.0f} h)"))
        st.bar_chart(pd.Series(pred["proba"]), height=160)
        if pred["reasons"]:
            st.write("**" + tr("Why this answer:") + "** " + "; ".join(
                f"{tr(n)} " + tr("is") + f" {tr(d_)}" for n, d_, _ in pred["reasons"]))
        P = get_predictor()
        if run is not None and P is not None:
            ctx = st.expander("Explain this prediction (SHAP)") if allow_expander else st.container()
            show_shap = allow_expander or st.checkbox("Explain this prediction (SHAP)", key=f"shap_chk_{where}")
            if show_shap:
                with ctx:
                    try:
                        cls, con = explain.explain_class(P, run, pred["label"])
                        st.markdown("**" + tr("Why") + f" {pred['label']}?**")
                        st.altair_chart(shap_bar(con, tr("push on the score (log-odds)")), **STRETCH)
                        st.write(explain.narrate_class(cls, con, T=tr))
                        if pred["hours_fasted"] is not None and P.has_hours:
                            base, ch = explain.explain_hours(P, run)
                            st.markdown("**" + tr("Why this fasting estimate?") + "**")
                            st.altair_chart(shap_bar(ch, tr("hours added or removed")), **STRETCH)
                            st.write(explain.narrate_hours(pred["hours_fasted"], base, ch, T=tr))
                        st.caption(HOW_SHAP)
                    except Exception as exc:
                        st.caption(f"{exc}")
        st.caption("Sensor patterns only, not health information. A research prototype, not a diagnosis.")
    if found:
        st.subheader("Alerts for this run")
        render_alerts(found)


def sensor_table(monitor, rs, ref):
    rows = []
    for i, s_ in enumerate(SENSORS):
        mine = [a for a in monitor.active.values() if a["sensor"] == s_]
        lvl = al.worst(mine)
        rows.append({tr("Sensor"): NICE[s_], tr("Chip"): SENSOR_INFO[s_]["chip"],
                     tr("Status"): {"danger": "🚨 " + tr("danger"), "warning": "⚠️ " + tr("check"), None: "✅ ok",
                                    "info": "ℹ️ " + tr("note")}[lvl],
                     tr("Gas reading"): float(max(0.0, min(1.0, 1.0 - rs[i] / ref[i]))),
                     "Detects": tr(SENSOR_INFO[s_]["detects"])})
    st.dataframe(pd.DataFrame(rows), hide_index=True, **STRETCH,
                 column_config={tr("Gas reading"): st.column_config.ProgressColumn(
                     tr("Gas reading"), help="relative response 1 - Rs/R0, not ppm", min_value=0.0, max_value=1.0,
                     format="%.2f")})


# ---- session setup ------------------------------------------------------------------------------
def MONITOR_CFG(cfg):
    return {"vcc": float(cfg.VCC_SENSOR), "purge_max_s": float(cfg.PURGE_MAX_S), "min_rh_jump": float(cfg.MIN_RH_JUMP)}


def new_bench(seed=1):
    cfg = load_config()
    world = World(cfg, seed=seed)
    dev = Device(world, cfg, "emu01")
    dev.skip_warmup()
    ss.update(cfg=cfg, world=world, dev=dev, hist=deque(maxlen=3000), last_run=None, n_new=0,
              runs_session=0, monitor=al.LiveMonitor(MONITOR_CFG(cfg)), sec_ticks=0, last_pred=None,
              last_found=[], run_alert_log=[], toast_i=0)


if "dev" not in ss:
    new_bench()
    ss.setdefault("live", False)
cfg, world, dev = ss.cfg, ss.world, ss.dev

# ---- streamlined sidebar ------------------------------------------------------------------------
sb = st.sidebar
DEFAULTS = dict(src="breath_hours", strength=1.0, leak=0.0, rh_amb=45, temp_c=26, noise=1.0, drift=0.0,
                stuck_sel="none", stuck_kohm=10.0, hours=10.0, conf="none", conf_level=0.4, gain=1.0,
                aged_pct=100, weak_sel="none", weak_pct=100, note="", use_baseline=True,
                dose_scale=1.0, purge_scale=1.0, vcc=4.97, subject="S1", label_mode="same as source",
                label_text="unlabeled", dbpath="emulator.db", autosave=True)
for _k, _v in DEFAULTS.items():
    ss.setdefault(_k, _v)
for _i in range(4):
    ss.setdefault(f"rl{_i}", float(cfg.RL_OHMS[_i]) / 1000)
    ss.setdefault(f"cs{_i}", 0.2)

SCENARIOS = {
    "Healthy fed (1h)": (dict(src="breath_hours", hours=1.0, conf="none", leak=0.0, stuck_sel="none", noise=1.0, drift=0.0, rh_amb=45, aged_pct=100, weak_sel="none"), "run"),
    "Fasted ketosis (14h)": (dict(src="breath_hours", hours=14.0, conf="none", leak=0.0, stuck_sel="none", noise=1.0, drift=0.0, rh_amb=45, aged_pct=100, weak_sel="none"), "run"),
    "Mouthwash confounder": (dict(src="breath_hours", hours=14.0, conf="ethanol", conf_level=0.6, leak=0.0, stuck_sel="none"), "run"),
    "Hydrogen leak": (dict(src="hydrogen", leak=0.9, strength=1.0, stuck_sel="none"), "wait"),
    "Cut sensor wire": (dict(src="clean", leak=0.0, stuck_sel="mq3", stuck_kohm=100000.0), "wait"),
    "Reset normal": (dict(src="clean", leak=0.0, stuck_sel="none", noise=1.0, drift=0.0, rh_amb=45, aged_pct=100, weak_sel="none", strength=1.0, conf="none"), "reset"),
}

if "pending_scenario" in ss:
    _sc_name = ss.pop("pending_scenario")
    _patch, _sc_action = SCENARIOS[_sc_name]
    for _k, _v in _patch.items():
        ss[_k] = _v
    ss.scenario_action = _sc_action

sb.markdown("### 🫁 " + tr("E-Nose Digital Twin"))
sb.caption("Hardware twin & metabolic breath analyzer")

sb.header("Patient & sample input")
sb.selectbox("Sample source", SOURCES, key="src",
             help="clean = room air; ethanol/acetone/ammonia = bottle headspace; breath_* = a person")
if ss.src == "breath_hours":
    sb.slider("Hours since last meal", 0.0, 16.0, step=0.5, key="hours",
              help="the acetone-like response of the breath grows with fasting time")
if ss.src == "custom":
    for i, s in enumerate(SENSORS):
        sb.slider(f"Response of {NICE[s]} at full chamber", 0.0, 1.0, step=0.01, key=f"cs{i}")
sb.selectbox("Breath confounder", ["none", "ethanol", "acetone"], key="conf",
             help="ethanol = mouthwash or sanitizer on the breath; acetone = nail-polish fumes")
if ss.conf != "none":
    sb.slider("Confounder level", 0.1, 1.0, step=0.05, key="conf_level")
sb.text_input("Subject code", key="subject")
sb.toggle("Use the subject's personal baseline", key="use_baseline",
          help="measure a person after a meal a few times, then predictions are made relative to their own normal")

with sb.expander("Environment & labels", expanded=False):
    st.slider("Concentration / strength", 0.2, 3.0, step=0.05, key="strength")
    st.slider("Person's breath gain", 0.5, 1.5, step=0.05, key="gain")
    st.slider("Gas leaking into the chamber", 0.0, 1.0, step=0.05, key="leak")
    st.slider("Room humidity (%)", 20, 95, key="rh_amb")
    st.slider("Room temperature (C)", 15, 40, key="temp_c")
    st.date_input("Day", date.today(), key="day")
    st.radio("Label", ["same as source", "custom"], key="label_mode", horizontal=True)
    if ss.label_mode == "custom":
        st.text_input("Custom label", key="label_text")
    st.text_input("Note for the next runs", key="note", help="saved with every run you start (for example: window open, coffee)")

with sb.expander("Fault injection (stress twin)", expanded=False):
    st.slider("Sensor noise x", 1.0, 20.0, step=0.5, key="noise")
    st.slider("Baseline drift (% per hour)", -10.0, 10.0, step=0.5, key="drift")
    st.selectbox("Dead (stuck) sensor", ["none"] + SENSORS, key="stuck_sel",
                 format_func=lambda k: "none" if k == "none" else NICE[k])
    st.number_input("Stuck resistance (kOhm)", 0.5, 100000.0, key="stuck_kohm")
    st.slider("Breath pump strength", 0.2, 1.5, step=0.05, key="dose_scale")
    st.slider("Purge pump strength", 0.2, 1.5, step=0.05, key="purge_scale")
    st.slider("Sensor sensitivity left (%)", 10, 100, step=5, key="aged_pct")
    st.selectbox("Poisoned (weakened) sensor", ["none"] + SENSORS, key="weak_sel",
                 format_func=lambda k: "none" if k == "none" else NICE[k])
    st.slider("Its sensitivity left (%)", 5, 100, step=5, key="weak_pct")
    st.slider("Real 5 V rail (V)", 4.4, 5.2, step=0.01, key="vcc")
    for i, s in enumerate(SENSORS):
        st.number_input(f"RL {NICE[s]} (kOhm)", 0.5, 100.0, key=f"rl{i}")

with sb.expander("Storage & session", expanded=False):
    st.text_input("Database file", key="dbpath")
    active_db = str(Path(ss.dbpath).resolve())
    if ss.get("active_db") != active_db:
        for key in ("train_out", "stress", "ketone", "pers", "cmp_models", "feat_test", "ablation", "drift_rep", "tuning", "scan", "predictor", "predictor_origin", "predictor_data_origin", "last_pred", "explore_classes", "inspect_run", "cmp_a", "cmp_b", "subj_pick"):
            ss.pop(key, None)
        ss.last_pred = None
        ss.active_db = active_db
    st.checkbox("Save every run to the database", key="autosave")
    st.download_button("Save the whole session (.zip)", sess_mod.save_session(ss.dbpath, dict(ss), ss.monitor.events_csv()),
                       "enose_session.zip", "application/zip")
    _up = st.file_uploader("Load a session", type="zip", key="sess_up")
    if _up is not None and st.button("Load this session"):
        try:
            ss.pending_settings = sess_mod.load_session(_up.getvalue())
            ss.pop("predictor", None)
            st.rerun()
        except Exception as exc:
            st.error(str(exc))
    if st.button("Reset the virtual device"):
        new_bench(seed=int(time.time()) % 10000)
        st.rerun()


def label_now():
    if ss.label_mode != "same as source":
        return ss.label_text
    if ss.src == "breath_hours":
        return "breath_fasted" if ss.hours >= 8 else "breath_fed"
    return ss.src


def apply_settings():
    w = ss.world
    w.source, w.strength = ss.src, ss.strength
    if ss.src == "custom":
        w.custom_sens = [ss[f"cs{i}"] for i in range(4)]
    w.hours_fasted = float(ss.get("hours", 8.0))
    w.confounder = None if ss.conf == "none" else ss.conf
    w.confounder_level = float(ss.get("conf_level", 0.0)) if ss.conf != "none" else 0.0
    w.subject_gain = ss.gain
    w.rh_amb, w.temp_c = float(ss.rh_amb), float(ss.temp_c)
    w.noise_mult, w.drift_pct_per_h = ss.noise, ss.drift
    w.stuck = [None] * 4
    if ss.stuck_sel != "none":
        w.stuck[SENSORS.index(ss.stuck_sel)] = ss.stuck_kohm * 1000
    w.dose_scale, w.purge_scale, w.vcc = ss.dose_scale, ss.purge_scale, ss.vcc
    w.rl_actual = [ss[f"rl{i}"] * 1000 for i in range(4)]
    w.leak_level = float(ss.leak)
    tuned = ss.get("tuned_scale") or [1.0] * 4
    w.sens_scale = [tuned[i] * ss.aged_pct / 100 * (ss.weak_pct / 100 if ss.weak_sel == s_ else 1.0)
                    for i, s_ in enumerate(SENSORS)]


apply_settings()


def store(run):
    if ss.autosave:
        try:
            with db.connect(ss.dbpath) as conn:
                db.save_run(conn, run)
        except ValueError as exc:
            st.warning(str(exc))


def advance(seconds):
    n = int(round(seconds * 1000 / cfg.SAMPLE_MS))
    for _ in range(n):
        dev.tick()
        ss.sec_ticks += 1
        if ss.sec_ticks * cfg.SAMPLE_MS >= 1000:
            ss.sec_ticks = 0
            ss.monitor.update(world.t, dev.state, dev.rs, dev.ref_rs, dev.volts, dev.rh, dev.temp, dev.duty)
        ss.hist.append({"t": world.t, "state": dev.state, "rh": dev.rh,
                        **{s: dev.rs[i] for i, s in enumerate(SENSORS)}})
        for run in dev.pop_runs():
            if world.source == "breath_hours":
                run["meta"]["hours_fasted"] = world.hours_fasted
            if world.is_breath and world.confounder:
                run["meta"]["confounder"] = world.confounder
            if str(ss.note).strip():
                run["meta"]["note"] = str(ss.note).strip()
            ss.last_run = run
            ss.last_pred, ss.last_found = assess_run(run)
            for a in ss.last_found:
                ss.run_alert_log.insert(0, {"run": run["run_id"], **{k: a[k] for k in ("level", "title", "detail")}})
            ss.runs_session += 1
            ss.n_new += 1
            store(run)


def send(cmd):
    dev.handle({"cmd": cmd, "subject": ss.subject, "label": label_now(), "day": str(ss.day),
                "ts": int(time.time())})


def full_run_now():
    if get_predictor() is None:
        with st.spinner("Preparing predictor for first run (about 5 s)..."):
            demo_prepare()
    before = ss.runs_session
    for _ in range(3000):
        if dev.state == "READY":
            break
        advance(1.0)
    if dev.state != "READY":
        st.warning("The device did not become READY (check pump strength and dryness).")
        return
    send("start")
    for _ in range(300):
        advance(1.0)
        if ss.runs_session > before:
            return
    st.warning("The run did not complete; check device state and try again.")


def queue_scenario(name):
    ss.pending_scenario = name


def queue_action(action):
    ss.pending_action = action


def run_queued_action():
    act = ss.pop("pending_action", None)
    if act == "full_run":
        full_run_now()
        ss.n_new = 0
    elif act == "start":
        send("start")
    elif act == "purge":
        send("purge")
    elif isinstance(act, int):
        advance(act)
        ss.n_new = 0


def run_queued_scenario():
    action = ss.pop("scenario_action", None)
    if action == "reset":
        ss.monitor.reset()
        send("purge")
        advance(90)
    elif action == "wait":
        advance(60)
    elif action == "run":
        if get_predictor() is None:
            demo_prepare()
        full_run_now()
    if action is not None:
        ss.n_new = 0


# ---- 5 streamlined tabs -------------------------------------------------------------------------
tab_twin, tab_data, tab_subj, tab_ai, tab_hw = st.tabs([
    "Digital Twin", "Cohort & Data", "Metabolic Twin", "AI Validation", "Hardware Link"
])

# ================================================================================================
# TAB 1: DIGITAL TWIN & LIVE MONITOR
# ================================================================================================
with tab_twin:
    _hero_html = (
        f"<div class='hero-banner'><h2 style='margin:0;'>🫁 {tr('E-Nose Digital Twin & Breath Analyzer')}</h2>"
        f"<p style='margin:4px 0 0 0;opacity:0.85;'>{tr('Synchronized virtual replica of the ESP32 chamber, pumps, 4 MOX sensors, and patient breath metabolism. Research prototype, not a diagnosis.')}</p>"
        f"<div class='guide-strip'>"
        f"<span class='guide-pill'>1️⃣ {tr('Select sample or scenario')}</span>"
        f"<span class='guide-pill'>2️⃣ {tr('Run Twin & watch live flow')}</span>"
        f"<span class='guide-pill'>3️⃣ {tr('Inspect prediction & diagnostics')}</span>"
        f"</div></div>"
    )
    st.markdown(_hero_html, unsafe_allow_html=True)

    run_queued_scenario()
    run_queued_action()
    with st.container(border=True):
        st.caption("Quick presentation scenarios (1-click simulation & twin response):")
        sc_cols = st.columns(len(SCENARIOS))
        for col, sc_name in zip(sc_cols, SCENARIOS):
            col.button(sc_name, key=f"qsc_{sc_name}", on_click=queue_scenario, args=(sc_name,), **STRETCH)

    @_fragment(run_every=1.0 if ss.get("live", False) or ss.get("link") else None)
    def live_twin_panel():
        if ss.get("pending_action") is not None:
            run_queued_action()
            st.rerun()
        link = ss.get("link")
        mqtt_ready = bool(link is not None and link.connected and ss.get("link_raw") is not None
                          and time.time() - ss.get("link_raw_seen", 0) < 5)
        twin_mode = "virtual"
        if link is not None:
            src_choice = st.radio("Twin telemetry source", ["Virtual Physics Twin", "Live Hardware Sync (MQTT)"],
                                  horizontal=True, key="twin_src_mode")
            if src_choice == "Live Hardware Sync (MQTT)" and mqtt_ready:
                twin_mode = "mqtt"
            elif src_choice == "Live Hardware Sync (MQTT)" and not mqtt_ready:
                st.info("MQTT telemetry unavailable or stale; showing the virtual twin instead.")

        if twin_mode == "mqtt":
            raw = ss.link_raw
            mon = ss.get("link_monitor") or ss.monitor
            active = al.sorted_alerts(mon.active.values())
            last_p = ss.link_last[1] if ss.get("link_last") else None
            fsm = raw.get("state", "READY")
            mqtt_origin = raw.get("origin", "unknown")
            st.caption(tr("Data origin") + ": " + mqtt_origin)
            duty_map = {"WARMUP": (0, cfg.PUMP_PURGE_DUTY), "PURGE": (0, cfg.PUMP_PURGE_DUTY),
                        "MEASURE": (cfg.PUMP_DOSE_DUTY, 0)}
            twin_state = dt_mod.build_twin_state(
                mode="mqtt", device_id=ss.get("lk_dev", "enose01"), fsm_state=fsm,
                elapsed_s=raw.get("elapsed_s", 0.0), uptime_s=raw.get("t", 0.0), rs=raw.get("rs"), ref_rs=raw.get("ref"),
                volts=raw.get("volts"), temp=raw.get("temp", 25.0), rh=raw.get("rh", 45.0),
                duty=raw.get("duty", duty_map.get(fsm, (0, 0))), cfg=cfg, active_alerts=active, last_pred=last_p,
                theme=ss.theme, lang=ss.lang, tr_fn=tr,
            )
        else:
            if ss.get("live", False):
                advance(int(str(ss.get("speed", "20x")).rstrip("x")))
            active = ss.monitor.visible()
            for ev in ss.monitor.events[ss.toast_i:]:
                if ev["event"] == "raised" and ev["level"] == "danger":
                    st.toast(ev["title"], icon="🚨")
            ss.toast_i = len(ss.monitor.events)
            twin_state = dt_mod.build_twin_state(
                mode="virtual", device_id=dev.id, fsm_state=dev.state,
                elapsed_s=world.t - dev.state_start, uptime_s=world.t,
                rs=dev.rs, ref_rs=dev.ref_rs, volts=dev.volts, temp=dev.temp, rh=dev.rh,
                duty=dev.duty, oled_lines=dev.oled_lines(), cfg=cfg, active_alerts=active,
                last_pred=ss.get("last_pred"), source_hint=world.source, chamber_gas_frac=world.f,
                vcc=world.vcc, hours_fasted=world.hours_fasted if world.source == "breath_hours" else None,
                confounder=world.confounder, theme=ss.theme, lang=ss.lang, tr_fn=tr,
            )

        components.html(dt_mod.render_digital_twin_html(twin_state), height=600, scrolling=False)

        if active:
            render_alerts(active[:3])
            if len(active) > 3:
                st.caption(f"{len(active) - 3} more alerts: open Safety & Alert Diagnostics below.")

        if twin_mode == "mqtt":
            st.info("Live telemetry is active. Hardware commands are in Hardware Link; virtual controls are disabled.")
            st.dataframe(pd.DataFrame(twin_state["sensors"]), hide_index=True, **STRETCH)
            if ss.get("link_last"):
                run, pred, found = ss.link_last
                if pred is not None:
                    show_prediction(pred, found, "hardware", run)
                else:
                    st.caption("No model trained on the selected hardware dataset. Predictions are disabled.")
            return

        with st.container(border=True):
            c1, c2, c3, c4, c5, c6, c7 = st.columns([1.1, 1.3, 1.1, 0.9, 0.9, 0.8, 0.8])
            if c1.toggle("Live", key="live", help="advance the clock automatically") != ss.get("live_refresh", False):
                ss.live_refresh = ss.live
                st.rerun()
            c2.selectbox("Speed", ["1x", "5x", "20x", "60x"], index=2, key="speed")
            c3.button("Full run now", type="primary", on_click=queue_action, args=("full_run",), **STRETCH)
            c4.button("Start run", on_click=queue_action, args=("start",), **STRETCH)
            c5.button("Purge", on_click=queue_action, args=("purge",), **STRETCH)
            c6.button("+10 s", on_click=queue_action, args=(10,), **STRETCH)
            c7.button("+60 s", on_click=queue_action, args=(60,), **STRETCH)

        col_chart, col_pred = st.columns([1.15, 1.0])
        with col_chart:
            with st.container(border=True):
                st.subheader("Live chamber telemetry")
                window = st.slider("Chart window (s)", 30, 600, 120, key="window")
                h = [p for p in ss.hist if p["t"] >= world.t - window]
                if h:
                    df = pd.DataFrame(h).set_index("t")
                    rel = df[SENSORS].div(pd.Series(dev.ref_rs, index=SENSORS))
                    st.line_chart(rel.rename(columns=NICE), height=220)
                    st.caption("Rs/Rref ratio (below 1 = gas detected).")
                    st.line_chart(df[["rh"]].rename(columns={"rh": "Humidity %"}), height=110)
                else:
                    st.info("Click a scenario above, Full run now, or +10 s to stream telemetry.")
                with st.expander("Firmware serial log & sensor table"):
                    sensor_table(ss.monitor, dev.rs, dev.ref_rs)
                    st.code("\n".join(list(dev.log)[-20:]), language=None)

        with col_pred:
            with st.container(border=True):
                st.subheader("Metabolic breath prediction")
                if ss.last_run:
                    run = ss.last_run
                    ok = run["meta"]["breath_ok"]
                    st.caption(f"Run `{run['run_id']}` · Label `{run['label']}` · "
                               + ("Breath confirmed" if ok else "No breath humidity jump"))
                    show_prediction(ss.last_pred, ss.last_found, "bench", run)
                    with st.expander("Last run response curves & 24 features"):
                        curves = pd.DataFrame({NICE[s]: 1 - np.array(run["curves"][s]) for s in SENSORS})
                        curves.index = curves.index * cfg.SAMPLE_MS / 1000
                        st.line_chart(curves, height=180)
                        feats = extract_features(run["curves"], run["temp"], run["rh_base"], run["rh_peak"])
                        st.dataframe(pd.Series({pretty_feature(k): v for k, v in feats.items()}, name="value").to_frame())
                else:
                    st.info("Run a breath sample to view AI classification, fasting hours estimate, and SHAP explanation.")
                    if get_predictor() is None and st.button("Train a quick predictor now (about 10 s)", key="quickpred_empty", type="primary"):
                        with st.spinner("Collecting training data and training..."):
                            demo_prepare()
                        st.rerun()

        if ss.n_new:
            ss.n_new = 0
            st.rerun(scope="app") if _HAS_FRAGMENT else st.rerun()

    live_twin_panel()

    if not _HAS_FRAGMENT and ss.get("live", False):
        time.sleep(0.5)
        st.rerun()

    with st.expander("Safety & alert diagnostics (event log, thresholds & self-test)", expanded=False):
        active_all = al.sorted_alerts(ss.monitor.active.values())
        a1, a2, a3 = st.columns(3)
        a1.metric("Active now", len(active_all))
        a2.metric("Dangers raised (this session)", sum(e["event"] == "raised" and e["level"] == "danger" for e in ss.monitor.events))
        a3.metric("Warnings raised (this session)", sum(e["event"] == "raised" and e["level"] == "warning" for e in ss.monitor.events))
        if active_all:
            shown = ss.monitor.visible()
            m1, m2 = st.columns([3, 1])
            pick = m1.multiselect("Acknowledge and mute", [a["key"] for a in shown],
                                  format_func=lambda k: ss.monitor.active[k]["title"] if k in ss.monitor.active else k,
                                  key="mute_pick")
            if m2.button("Mute selected") and pick:
                ss.monitor.mute(pick)
        if ss.monitor.muted and st.button(f"Unmute all ({len(ss.monitor.muted)})"):
            ss.monitor.unmute_all()
        ev = pd.DataFrame(ss.monitor.events[::-1])
        if not ev.empty:
            ev["time (s)"] = ev["t"].round(0).astype(int)
            ev["level"] = ev["level"].map(lambda l: f"{ICON[l]} {tr(l)}")
            ev["event"] = ev["event"].map(tr)
            ev["title"], ev["detail"] = ev["title"].map(tr), ev["detail"].map(tr)
            ev = ev[["time (s)", "event", "level", "title", "detail"]].head(100)
            ev.columns = [tr(c) for c in ev.columns]
            st.dataframe(ev, hide_index=True, **STRETCH)
            st.download_button("Download the event log (CSV)", ss.monitor.events_csv(), "alert_log.csv", "text/csv")

        st.subheader("Thresholds (what counts as a problem)")
        th = ss.monitor.th
        t1, t2, t3 = st.columns(3)
        th["gas_warn"] = t1.slider("Gas warning at response", 0.05, 0.5, float(th["gas_warn"]), 0.01)
        th["gas_danger"] = t2.slider("Gas danger at response", 0.1, 0.9, float(th["gas_danger"]), 0.01)
        th["noise_rel"] = t3.slider("Noise limit (relative)", 0.002, 0.05, float(th["noise_rel"]), 0.001, format="%.3f")
        th["drift_pct_h"] = t1.slider("Drift limit (% per hour)", 0.5, 10.0, float(th["drift_pct_h"]), 0.5)
        th["rh_high"] = t2.slider("Humidity limit (%)", 60, 99, int(th["rh_high"]))
        th["rise_10s"] = t3.slider("Sudden rise within 10 s", 0.02, 0.4, float(th["rise_10s"]), 0.01)

        sc1, sc2 = st.columns(2)
        if sc1.button("Run the alert performance test (about 20 s)"):
            with st.spinner("Simulating hours of clean air and every scenario..."):
                ss.perf = {"false": selftest.false_alarm_test(hours=4, seeds=(1, 2, 3)),
                           "detect": selftest.detection_test(seeds=(1, 2, 3))}
        if sc2.button("Scan the database for problem runs"):
            conn = db.connect(ss.dbpath)
            rows = conn.execute("SELECT run_id, subject, day, label, meta, curves FROM runs ORDER BY ts DESC LIMIT 1000").fetchall()
            P = get_predictor()
            found_rows = []
            for rid, subj, day, lab, meta, curves in rows:
                m = json.loads(meta) if meta else {}
                run = {"run_id": rid, "label": lab, "curves": json.loads(curves), "temp": m.get("temp", 0.0),
                       "rh_base": m.get("rh_base", 0.0), "rh_peak": m.get("rh_peak", 0.0), "meta": m}
                f = al.analyze_run(run, {"min_rh_jump": cfg.MIN_RH_JUMP})
                if P is not None:
                    try:
                        f = al.sorted_alerts(f + P.alerts(P.predict(run)))
                    except Exception:
                        pass
                if f:
                    found_rows.append({"run": rid, "subject": subj, "day": day, "label": lab,
                                       "worst": al.worst(f), "alerts": al.summarize(f)})
            ss.scan = (len(rows), found_rows)
        if ss.get("perf"):
            fa = ss.perf["false"]
            st.metric("False alarms in clean air", f"{fa['alerts']} in {fa['hours']} simulated hours")
            st.dataframe(pd.DataFrame(ss.perf["detect"]), hide_index=True, **STRETCH)
        if ss.get("scan"):
            n, fr = ss.scan
            st.write(f"Scanned {n} runs, **{len(fr)}** with alerts.")
            if fr:
                st.dataframe(pd.DataFrame(fr), hide_index=True, **STRETCH)

# ================================================================================================
# TAB 2: COHORT & DATA EXPLORER
# ================================================================================================
with tab_data:
    st.header("Cohort simulation & sensor data explorer")
    runs = db.load_runs(db.connect(ss.dbpath))
    synthetic_allowed = runs.empty or set(runs["origin"]) == {"simulated"}
    with st.expander("Generate synthetic dataset (Campaign & multi-day timelines)", expanded=runs.empty):
        presets = {
            "Stage A: gases": STAGE_A,
            "Stage B: breath": STAGE_B,
            "Patient profiles": PROFILE_STUDY,
            "Pathway study: breath at 0-16 h fasting": {"breath_hours": 100},
            "Confounder study: breath with mouthwash": {"breath_fed": 40, "breath_fasted": 40},
        }
        preset = st.radio("Preset", list(presets), horizontal=True)
        plan = {}
        cols = st.columns(3)
        for i, (lab, n) in enumerate(presets[preset].items()):
            plan[lab] = cols[i % 3].number_input(f"{lab}: runs", 0, 500, n, key=f"plan_{preset}_{lab}")
        c1, c2, c3, c4 = st.columns(4)
        n_sub = c1.number_input("Subjects", 2, 30, 8)
        n_day = c2.number_input("Days", 1, 30, 6)
        seed = c3.number_input("Random seed", 0, 9999, 1)
        default_share = 40 if preset.startswith("Confounder") else 0
        share = c4.slider("Share of breath runs with a confounder (%)", 0, 100, default_share, key=f"share_{preset}")
        b_col1, b_col2 = st.columns(2)
        if b_col1.button("Run the campaign", type="primary", disabled=not synthetic_allowed):
            bar = st.progress(0.0)
            payloads = run_campaign({k: v for k, v in plan.items() if v}, seed=int(seed),
                                    n_subjects=int(n_sub), n_days=int(n_day), cfg=cfg,
                                    progress=lambda i, n: bar.progress(i / n),
                                    confounder_rate=share / 100, confounder="ethanol")
            conn = db.connect(ss.dbpath)
            for p in payloads:
                db.save_run(conn, p)
            st.success(f"{len(payloads)} runs saved to {ss.dbpath}.")
            db.backup(ss.dbpath)
        if b_col2.button("Run the timeline study", disabled=not synthetic_allowed):
            bar2 = st.progress(0.0)
            tl = run_timeline(4, 7, seed=int(seed), cfg=cfg, progress=lambda i, n: bar2.progress(i / n))
            conn = db.connect(ss.dbpath)
            for p_ in tl:
                db.save_run(conn, p_)
            st.success(f"{len(tl)} runs saved to {ss.dbpath}.")
            db.backup(ss.dbpath)

    runs = db.load_runs(db.connect(ss.dbpath))
    if runs.empty:
        st.info("No runs yet. Use Generate synthetic dataset above, or Full run now on the Digital Twin tab.")
    else:
        m1, m2, m3, m4 = st.columns(4)
        st.caption(tr("Data origin") + ": " + ", ".join(sorted(set(runs["origin"]))))
        m1.metric("Runs", len(runs))
        m2.metric("Subjects", runs["subject"].nunique())
        m3.metric("Days", runs["day"].nunique())
        breath_rows = runs[runs["label"].str.startswith("breath")]
        quality = pd.to_numeric(breath_rows["breath_ok"], errors="coerce").dropna()
        pass_rate = f"{quality.mean():.0%}" if len(quality) else "n/a"
        m4.metric("Breath quality pass", pass_rate)

        shown = st.multiselect("Classes to show", sorted(runs["label"].unique()),
                               default=sorted(runs["label"].unique()), key="explore_classes")
        sub = runs[runs["label"].isin(shown)]
        if len(sub) >= 3:
            c_left, c_right = st.columns(2)
            with c_left:
                st.subheader("Smell signature heatmap")
                fp = analysis.fingerprint(sub).rename(columns=NICE)
                long = fp.reset_index().melt(id_vars="label", var_name="sensor", value_name="response")
                base = alt.Chart(long).encode(x=alt.X("sensor:N", sort=list(NICE.values()), title=None),
                                              y=alt.Y("label:N", title=None))
                top = float(long["response"].max()) or 1.0
                heat = base.mark_rect().encode(color=alt.Color("response:Q", scale=alt.Scale(scheme="blues"), title="mean peak"))
                txt = base.mark_text().encode(text=alt.Text("response:Q", format=".2f"),
                                              color=alt.condition(alt.datum.response > top * 0.6, alt.value("white"), alt.value("black")))
                st.altair_chart((heat + txt).properties(height=280), **STRETCH)
            with c_right:
                st.subheader("PCA feature projection")
                pc, ev = analysis.pca_projection(sub)
                by = st.radio("Colour the points by", ["label", "subject", "day", "confounder"], horizontal=True)
                st.scatter_chart(pc, x="PC1", y="PC2", color=by, height=280)
                st.caption(f"PC1 {ev[0]:.0%}, PC2 {ev[1]:.0%} variance.")

        with st.expander("Inspect or compare runs & export CSV"):
            st.dataframe(runs[["run_id", "subject", "day", "label", "rh_jump", "hours_fasted", "confounder"]]
                         .iloc[::-1].head(100).fillna("").astype(str), **STRETCH)
            st.download_button("Download features as CSV", runs.drop(columns=["ts"]).to_csv(index=False),
                               file_name="runs.csv", mime="text/csv")
            pick = st.selectbox("Run", runs["run_id"].iloc[::-1].tolist(), key="inspect_run")
            if pick:
                conn = db.connect(ss.dbpath)
                row = runs[runs["run_id"] == pick].iloc[0]
                raw = db.load_curves(conn, pick)
                m = json.loads(conn.execute("SELECT meta FROM runs WHERE run_id=?", (pick,)).fetchone()[0] or "{}")
                run = {"run_id": pick, "label": row["label"], "curves": raw, "temp": row["temp"],
                       "rh_base": row["rh_base"], "rh_peak": row["rh_peak"], "meta": m}
                cdf = pd.DataFrame({NICE[s_]: 1 - np.array(raw[s_]) for s_ in SENSORS})
                cdf.index = cdf.index / 5.0
                st.line_chart(cdf, height=200)
                pred, found = assess_run(run)
                show_prediction(pred, found, "inspect", run, allow_expander=False)
            ids = runs["run_id"].iloc[::-1].tolist()
            if len(ids) >= 2:
                ca, cb = st.columns(2)
                ra = ca.selectbox("Run A", ids, key="cmp_a")
                rb = cb.selectbox("Run B", ids, index=1, key="cmp_b")
                if ra and rb:
                    conn = db.connect(ss.dbpath)
                    A, B = db.load_curves(conn, ra), db.load_curves(conn, rb)
                    n = min(len(A[SENSORS[0]]), len(B[SENSORS[0]]))
                    ov = pd.DataFrame({**{f"{NICE[s_]} (A)": 1 - np.array(A[s_][:n]) for s_ in SENSORS},
                                       **{f"{NICE[s_]} (B)": 1 - np.array(B[s_][:n]) for s_ in SENSORS}})
                    ov.index = ov.index / 5.0
                    st.line_chart(ov, height=200)
            if st.checkbox("I want to delete every run in this database") and st.button("Delete all runs"):
                conn = db.connect(ss.dbpath)
                conn.execute("DELETE FROM runs")
                conn.commit()
                ss.pop("active_db", None)
                st.rerun()

# ================================================================================================
# TAB 3: PATIENT METABOLIC TWIN (SUBJECTS + PATHWAYS)
# ================================================================================================
with tab_subj:
    st.header("Patient metabolic breath twin")
    st.caption("Longitudinal fasting/ketone monitoring per subject and population metabolic regression.")
    all_runs = db.load_runs(db.connect(ss.dbpath))
    br = all_runs[all_runs["label"].str.startswith("breath")] if not all_runs.empty else all_runs
    if br.empty:
        st.info("No breath runs yet. Generate a timeline study in Cohort & Data.")
    elif get_predictor() is None:
        st.info("Train the models first (AI Validation tab) to populate subject predictions.")
    else:
        who = st.selectbox("Subject", sorted(br["subject"].unique()), key="subj_pick")
        d = br[br["subject"] == who].sort_values("ts").copy()
        if d["clock"].notna().any():
            d = d[d["clock"].notna()]
        conn, P = db.connect(ss.dbpath), get_predictor()
        base_s = Predictor.baseline_for(br[br["subject"] == who]) if ss.get("use_baseline", True) else None
        rows = []
        for _, r in d.iterrows():
            run = payload_for(conn, r["run_id"], r["label"])
            pr = P.predict(run, base_s)
            found = al.analyze_run(run, {"min_rh_jump": cfg.MIN_RH_JUMP}) + P.alerts(pr)
            clock = r["clock"] if isinstance(r.get("clock"), str) else ""
            rows.append({"when": f"{r['day']} {clock}".strip(), "day": r["day"], "clock": clock,
                         "true hours": r["hours_fasted"], "predicted hours": pr["hours_fasted"],
                         "personal estimate": pr.get("hours_personal"), "note": r["note"] if isinstance(r.get("note"), str) else "",
                         "predicted type": pr["label"], "contamination": pr["contamination"],
                         "reliability": pr["reliability"], "alerts": al.summarize(found) if found else "ok"})
        t = pd.DataFrame(rows)
        a, b, c, e = st.columns(4)
        a.metric("Measurements", len(t))
        if t["predicted hours"].notna().any():
            b.metric("Average predicted fast", f"{t['predicted hours'].mean():.1f} h")
            known = t.dropna(subset=["true hours", "predicted hours"])
            if len(known):
                c.metric("Average error", f"{(known['true hours'].astype(float) - known['predicted hours']).abs().mean():.1f} h")
        e.metric("Runs with alerts", int((t["alerts"] != "ok").sum()))
        if t["predicted hours"].notna().any():
            st.subheader("Hours since last meal: true vs predicted")
            cols_ = ["true hours", "predicted hours"] + (["personal estimate"] if t["personal estimate"].notna().any() else [])
            st.line_chart(t.set_index("when")[cols_].astype(float), height=250)
            known2 = t.dropna(subset=["true hours", "personal estimate"])
            if len(known2):
                eg = (known2["true hours"].astype(float) - known2["predicted hours"]).abs().mean()
                ep = (known2["true hours"].astype(float) - known2["personal estimate"].astype(float)).abs().mean()
                st.info(tr(f"For this person the generic model is off by {eg:.1f} h on average and the model with their "
                           f"personal baseline by {ep:.1f} h."))
        md = (f"# Subject summary: {who}\n\n{len(t)} measurements.\n\n"
              + "| when | true hours | predicted hours | predicted type | alerts |\n| --- | --- | --- | --- | --- |\n"
              + "\n".join(f"| {r['when']} | {r['true hours']} | "
                          f"{'' if pd.isna(r['predicted hours']) else round(r['predicted hours'], 1)} | "
                          f"{r['predicted type']} | {r['alerts']} |" for r in rows))
        st.download_button("Download printable summary (HTML)", rpt.to_html(md), f"subject_{who}.html", "text/html")

    st.subheader("Population ketone pathway & personal baseline")
    if not all_runs.empty and st.button("Compute pathway scores", type="primary"):
        try:
            ss.ketone = analysis.ketone_model(all_runs)
            ss.pers = analysis.personal_baseline_test(all_runs)
        except ValueError as exc:
            ss.ketone, ss.pers = None, None
            st.info(str(exc))
    k = ss.get("ketone")
    if k:
        a, b, c = st.columns(3)
        a.metric("R2 (by subject)", f"{k['r2']:.2f}")
        b.metric("Mean error", f"{k['mae_h']:.1f} h")
        c.metric("Runs", k["n"])
        st.scatter_chart(pd.DataFrame({"true hours fasted": k["y_true"], "predicted": k["y_pred"]}),
                         x="true hours fasted", y="predicted", height=260)
        st.info(explain.interpret_ketone(k, T=tr))
    pt = ss.get("pers")
    if pt:
        c1, c2 = st.columns(2)
        c1.metric("Error without baseline", f"{pt['mae_generic']:.2f} h")
        c2.metric("Error with baseline", f"{pt['mae_personal']:.2f} h",
                  delta=f"{pt['mae_personal'] - pt['mae_generic']:+.2f} h", delta_color="inverse")

# ================================================================================================
# TAB 4: AI VALIDATION & REPORTS
# ================================================================================================
with tab_ai:
    st.header("AI model validation & scientific reports")
    runs = db.load_runs(db.connect(ss.dbpath))
    runs = runs[runs["label"] != "unlabeled"] if not runs.empty else runs
    if runs.empty:
        st.info("Collect data first in Cohort & Data.")
    else:
        labels = sorted(runs["label"].unique())
        chosen = st.multiselect("Classes to separate", labels, default=labels)
        folds = st.slider("Cross-validation folds", 2, 10, 5)
        if st.button("Train", type="primary", disabled=len(chosen) < 2):
            try:
                out = evaluate(runs[runs["label"].isin(chosen)], folds)
            except ValueError as exc:
                st.error(str(exc))
            else:
                ss.train_out = out
                MODEL_PATH.parent.mkdir(exist_ok=True)
                joblib.dump(out["bundle"], MODEL_PATH)
                try:
                    P = Predictor().fit(runs[runs["label"].isin(chosen)])
                    P.save(PRED_PATH)
                    ss.predictor = P
                    ss.predictor_origin = str(Path(ss.dbpath).resolve())
                    ss.predictor_data_origin = ", ".join(sorted(set(runs["origin"])))
                except ValueError as exc:
                    st.warning(f"Predictor not trained: {exc}")
        out = ss.get("train_out")
        if out:
            st.write(f"{out['n_runs']} runs, {out['n_subjects']} subjects, {out['folds']}-fold cross-validation grouped by subject.")
            c_m1, c_m2 = st.columns(2)
            with c_m1:
                st.dataframe(pd.DataFrame([{"model": r["name"], "balanced accuracy": round(r["score"], 3)}
                                           for r in out["results"]]).set_index("model"), **STRETCH)
            with c_m2:
                st.dataframe(pd.DataFrame(out["best"]["confusion"], index=out["labels"], columns=out["labels"]), **STRETCH)
            st.info(explain.interpret_models(out["results"], out["best"]["name"], T=tr) + " "
                    + explain.interpret_confusion(out["labels"], out["best"]["confusion"], T=tr))

        st.subheader("Examiner stress tests & criteria scorecard")
        if st.button("Run stress tests", disabled=len(chosen) < 2):
            try:
                ss.stress = analysis.stress_tests(runs[runs["label"].isin(chosen)])
            except (ValueError, IndexError, KeyError) as exc:
                ss.stress = None
                st.warning(str(exc))
        stress = ss.get("stress")
        if stress:
            lk, dr, cf = stress["leakage"], stress["drift"], stress["confounder"]
            a, b, c = st.columns(3)
            with a:
                st.markdown("**New people**")
                if lk["ok"]:
                    st.metric("Split by subject", f"{lk['by_subject']:.2f}",
                              delta=f"{lk['by_subject'] - lk['random_split']:+.2f} vs random split")
                else:
                    st.info(lk["why"])
            with b:
                st.markdown("**New days**")
                if dr["ok"]:
                    st.metric("Trained on early days, tested on later", f"{dr['score']:.2f}")
                else:
                    st.info(dr["why"])
            with c:
                st.markdown("**Confounders**")
                if cf["ok"]:
                    st.metric(f"On {cf['n_test']} runs with {', '.join(cf['kinds'])}", f"{cf['score']:.2f}")
                else:
                    st.info(cf["why"])

        sub_df = runs[runs["label"].isin(chosen)]
        P = get_predictor()
        if P is not None and not sub_df.empty:
            with st.expander("Global SHAP feature drivers & confidence calibration"):
                gi = explain.global_importance(P, sub_df, top=5)
                gi["feature"] = gi["feature"].map(tr)
                st.altair_chart(alt.Chart(gi).mark_bar().encode(
                    x=alt.X("mean |SHAP|:Q", title=tr("average contribution")), y=alt.Y("feature:N", sort="-x", title=None),
                    color=alt.Color("class:N", legend=None), row=alt.Row("class:N", title=None)).properties(height=100), **STRETCH)
                if P.calibration:
                    st.info(explain.interpret_calibration(P.calibration, T=tr))

        with st.expander("Advanced engineering & study tools (ablation, tuning, planner, schedule)"):
            st.subheader("Success criteria")
            if st.button("Run the repeatability test (about 10 s)", disabled=set(runs["origin"]) != {"simulated"}):
                ss.repeat = study_tools.repeatability_study(12, seed=3)
            sc = study_tools.criteria_scorecard(runs, ss.get("repeat") if set(runs["origin"]) == {"simulated"} else None)
            st.dataframe(sc, hide_index=True, **STRETCH)
            c_adv1, c_adv2, c_adv3, c_adv4 = st.columns(4)
            if c_adv1.button("Compare models", disabled=len(chosen) < 2):
                try:
                    ss.cmp_models = analysis.compare_models_stress(sub_df)
                except (ValueError, IndexError, KeyError) as exc:
                    st.warning(str(exc))
            if c_adv2.button("Test extra features", disabled=len(chosen) < 2):
                try:
                    ss.feat_test = analysis.feature_value_test(features_plus.add_extra(db.connect(ss.dbpath), sub_df))
                except ValueError as exc:
                    st.info(str(exc))
            if c_adv3.button("Test the sensors one by one"):
                try:
                    ss.ablation = study_tools.sensor_ablation(runs)
                except ValueError as exc:
                    st.info(tr(str(exc)))
            if c_adv4.button("Check drift and retraining"):
                try:
                    ss.drift_rep = study_tools.drift_report(runs)
                except ValueError as exc:
                    st.info(tr(str(exc)))
            if ss.get("cmp_models") is not None:
                st.dataframe(ss.cmp_models.set_index("model").round(3), **STRETCH)
            if ss.get("feat_test") is not None:
                st.dataframe(ss.feat_test.round(3), hide_index=True, **STRETCH)
            if ss.get("ablation") is not None:
                st.dataframe(ss.ablation.round(3), hide_index=True, **STRETCH)
            if ss.get("drift_rep") is not None:
                st.dataframe(ss.drift_rep.round(2), hide_index=True, **STRETCH)
            t1, t2 = st.columns(2)
            if t1.button("Tune to the runs in this database"):
                try:
                    ss.tuning = study_tools.tune_emulator(runs)
                except ValueError as exc:
                    st.info(tr(str(exc)))
            if t2.button("Run the planner"):
                ss.planner = planner.sample_size_study((3, 5, 8, 12), reps=2, seed=5, cfg=cfg)
            if ss.get("tuning"):
                st.dataframe(pd.DataFrame({tr("sensor"): [NICE[x] for x in SENSORS], tr("sensitivity scale"): ss.tuning["scales"]}).round(2), hide_index=True)
                st.button("Apply to the bench", on_click=lambda: ss.update(tuned_scale=ss.tuning["scales"]))
            if ss.get("planner") is not None:
                st.dataframe(ss.planner.round(3), hide_index=True, **STRETCH)
            sched = sched_mod.make_schedule(6, 6, "2026-12-07", max_per_slot=2, seed=1)
            st.download_button("Download the schedule (CSV)", sched.to_csv(index=False), "session_schedule.csv", "text/csv")

        perf = ss.get("perf") or {}
        is_simulated = not sub_df.empty and set(sub_df["origin"]) == {"simulated"}
        if sub_df.empty:
            sub_df = runs.iloc[0:0]
        md = rpt.build_full_report(sub_df, ss.get("train_out"), ss.get("stress"), ss.get("ketone"), P, ss.monitor.events,
                                   perf.get("detect"), perf.get("false"), ss.dbpath, emulated=is_simulated)
        poster = rpt.poster_html(sub_df, ss.get("train_out"), ss.get("ketone"), P, perf.get("detect"), perf.get("false"), emulated=is_simulated)
        d1, d2, d3 = st.columns(3)
        d1.download_button("Download full report (printable HTML)", rpt.to_html(md), "enose_report.html", "text/html")
        d2.download_button("Download full report (Markdown)", md, "enose_report.md", "text/markdown")
        d3.download_button("Download one-page poster (print to PDF)", poster, "enose_poster.html", "text/html")

# ================================================================================================
# TAB 5: HARDWARE LINK & ARCHITECTURE
# ================================================================================================
with tab_hw:
    st.header("Hardware MQTT bridge & system architecture")
    st.write("Connect to the real ESP32 (or virtual MQTT device) to mirror live physical readings onto the Digital Twin.")
    l1, l2, l3, l4 = st.columns(4)
    l1.text_input("Broker host", "localhost", key="lk_host")
    l2.number_input("Port", 1, 65535, 1883, key="lk_port")
    l3.text_input("Device id", "enose01", key="lk_dev")
    l4.text_input("Save incoming runs to", "enose.db", key="lk_db")
    bc, bd = st.columns(2)
    if bc.button("Connect"):
        try:
            if ss.get("link"):
                ss.link.close()
            ss.link = DeviceLink(ss.lk_host, int(ss.lk_port), ss.lk_dev)
            ss.link_runs, ss.link_state = [], None
            ss.link_monitor = al.LiveMonitor(MONITOR_CFG(cfg))
            ss.link_raw = None
            ss.link_last = None
            ss.link_raw_seen = 0
        except (OSError, ValueError) as exc:
            ss.link = None
            st.error(f"Could not reach the broker at {ss.lk_host}:{ss.lk_port} ({exc}). Is Mosquitto running?")
    if bd.button("Disconnect") and ss.get("link"):
        ss.link.close()
        ss.link = None

    @_fragment(run_every=1.0)
    def link_panel():
        link = ss.get("link")
        if link is None:
            st.info("Not connected. The Digital Twin tab is currently driven by the internal physics twin.")
        else:
            for kind, payload, ts in link.drain():
                if kind == "state":
                    ss.link_state = payload
                    ss.link_seen = ts
                elif kind == "raw":
                    ss.link_raw = payload
                    ss.link_raw_seen = ts
                    ss.link_monitor.update(payload["t"], payload["state"], payload["rs"], payload["ref"],
                                           payload.get("volts"), payload.get("rh"), payload.get("temp"), payload.get("duty", (0, 0)))
                else:
                    try:
                        with db.connect(ss.lk_db) as conn:
                            db.save_run(conn, payload)
                        pred, found = assess_run(payload, hardware=True)
                    except (ValueError, KeyError, TypeError) as exc:
                        st.warning(str(exc))
                        continue
                    ss.link_last = (payload, pred, found)
                    ss.link_runs.insert(0, {"run_id": payload.get("run_id"), "label": payload.get("label"),
                                            "subject": payload.get("subject"), "alerts": al.summarize(found)})
            st_ = ss.get("link_state") or {}
            m1, m2, m3 = st.columns(3)
            m1.metric("Broker", "connected" if link.connected else "waiting")
            m2.metric("Device state", st_.get("state", "no message yet"))
            m3.metric("Runs received", len(ss.link_runs))
            b = st.columns(3)
            fields = {"subject": ss.subject, "label": label_now()}
            if b[0].button("Start run on the device", type="primary", key="lk_start", disabled=not link.connected):
                st.write("sent", link.send("start", **fields))
            if b[1].button("Abort", key="lk_abort", disabled=not link.connected):
                link.send("abort")
            if b[2].button("Purge", key="lk_purge", disabled=not link.connected):
                link.send("purge")
            if ss.link_runs:
                st.dataframe(pd.DataFrame(ss.link_runs).head(20))

    link_panel()

    st.subheader("What each sensor measures")
    st.dataframe(pd.DataFrame([{"Name in the app": v["name"], "Chip": v["chip"], "Reacts to": v["detects"]}
                               for v in SENSOR_INFO.values()]), hide_index=True, **STRETCH)
    st.markdown(i18n.block("help"))
