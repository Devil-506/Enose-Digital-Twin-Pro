"""Interactive Digital Twin engine and hardware/metabolic visualization for the E-Nose platform.

Couples:
1. Physical Hardware & Fluidics Twin (ESP32 DevKit V1, ADS1115 ADC, BME280, SSD1306 OLED,
   Pumps P1/P2, sealed chamber, and 4 MOX gas sensors MQ-135/MQ-3/MQ-8/MQ-138).
2. Twin Diagnostics (compares live telemetry against expected healthy physics baselines to localize
   faults such as cut wires, poisoned/aged sensors, pump issues, leaks, drift, and excess humidity).
3. Patient Metabolic Breath Twin (exhaled VOC pathways, fasting/ketosis gauge, confounder risk).
"""
import html
import json

import alerts as al
from common import SENSORS, SENSOR_INFO

PIN_MAP = {
    "mq135": "ADS1115 A0 (10k/20k div)",
    "mq3": "ADS1115 A1 (10k/20k div)",
    "mq8": "ADS1115 A2 (10k/20k div)",
    "mq138": "ADS1115 A3 (10k/20k div)",
}

STATE_ORDER = ["WARMUP", "PURGE", "READY", "BASELINE", "PROMPT", "MEASURE"]

_COMP_SPECS = {
    "chamber": ("Sealed Sensing Chamber", "Silicone-sealed VOC chamber + BME280 + 4x MOX"),
    "p1": ("Breath Dose Pump (P1)", "GPIO 25 · MOSFET PWM · One-way valve intake"),
    "p2": ("Clean-Air Purge Pump (P2)", "GPIO 26 · MOSFET PWM · Carbon/Silica filter"),
    "bme280": ("BME280 Env Sensor", "I2C 0x76/0x77 · SDA GPIO21 / SCL GPIO22 · 3.3V"),
    "ads1115": ("ADS1115 16-bit ADC", "I2C 0x48 · GAIN_ONE (0.125 mV/LSB) · 3.3V"),
    "esp32": ("ESP32 DevKit V1", "Wi-Fi + MQTT · 5 Hz sampling · Button GPIO27"),
    "oled": ("SSD1306 OLED (128x64)", "I2C 0x3C · Live cycle & telemetry display"),
}


def _safe_div(num, den, default=0.0):
    return num / den if den else default


def _dominant_gas_color(sensors, source_hint="clean"):
    """Pick a subtle VOC plume tint based on active sensor response or source."""
    peak_s = max(sensors, key=lambda x: x["response"])
    if peak_s["response"] < 0.04:
        return "#38bdf8"  # clean cool air cyan-blue
    palette = {
        "mq138": "#f59e0b",  # acetone / ketone amber
        "mq3": "#a855f7",    # ethanol / alcohol violet
        "mq8": "#06b6d4",    # hydrogen cyan
        "mq135": "#10b981",  # ammonia / nitrogen emerald
    }
    return palette.get(peak_s["key"], "#38bdf8")


def compute_twin_diagnostics(sensors, active_alerts, state, rh, temp, vcc, duty):
    """Evaluate subsystem health scores (0-100) and localize deviations vs the healthy twin."""
    penalty = 0
    subsystems = {
        "fluidics": {"status": "nominal", "detail": "Flow & cycle timing nominal"},
        "sensors": {"status": "nominal", "detail": "All 4 MOX channels tracking baseline"},
        "environment": {"status": "nominal", "detail": f"T {temp:.1f}°C · RH {rh:.0f}% inside envelope"},
        "electronics": {"status": "nominal", "detail": f"Rail {vcc:.2f} V · ADS1115 & I2C healthy"},
    }

    alert_codes = {a.get("code") for a in active_alerts}
    for a in active_alerts:
        lvl = a.get("level", "info")
        penalty += 28 if lvl == "danger" else (14 if lvl == "warning" else 4)

    if any(c in alert_codes for c in ("sensor_dead", "sensor_flat", "saturated", "sensitivity_loss", "noisy", "drift")):
        bad = sorted({SENSOR_INFO[a["sensor"]]["chip"] for a in active_alerts if a.get("sensor") in SENSOR_INFO})
        subsystems["sensors"] = {
            "status": "danger" if "sensor_dead" in alert_codes else "warning",
            "detail": f"Anomaly on {', '.join(bad)}" if bad else "Sensor signal deviation detected",
        }
    if any(c in alert_codes for c in ("purge_timeout", "no_breath", "gas_danger", "gas_warn", "gas_spike")):
        subsystems["fluidics"] = {
            "status": "danger" if ("gas_danger" in alert_codes or "gas_spike" in alert_codes) else "warning",
            "detail": "Unexpected VOC in chamber or flow/purge issue",
        }
    if any(c in alert_codes for c in ("humid", "temp")):
        subsystems["environment"] = {
            "status": "warning",
            "detail": f"Out-of-range chamber climate (T {temp:.1f}°C, RH {rh:.0f}%)",
        }
    if abs(vcc - 5.0) > 0.25 or any(s["volts"] < 0.05 or s["volts"] > vcc - 0.05 for s in sensors):
        subsystems["electronics"] = {
            "status": "danger" if any(s["volts"] < 0.05 or s["volts"] > vcc - 0.05 for s in sensors) else "warning",
            "detail": f"Rail {vcc:.2f} V or ADC boundary saturation",
        }

    # Mean absolute drift from clean reference when idle
    avg_resp = sum(abs(s["response"]) for s in sensors) / 4.0
    if state in ("READY", "BASELINE") and avg_resp > 0.06:
        penalty += min(20, int(avg_resp * 40))

    health_score = max(0, min(100, 100 - penalty))
    return {
        "health_score": health_score,
        "residual_pct": round(min(100.0, avg_resp * 100.0), 1),
        "subsystems": subsystems,
    }


def _state_progress(state, elapsed_s, cfg):
    totals = {
        "WARMUP": float(cfg.WARMUP_S),
        "PURGE": float(cfg.PURGE_MAX_S),
        "READY": 1.0,
        "BASELINE": float(cfg.BASELINE_S),
        "PROMPT": float(cfg.PROMPT_S),
        "MEASURE": float(cfg.MEASURE_S),
    }
    if state == "READY":
        return 1.0
    tot = max(1.0, totals.get(state, 60.0))
    return max(0.0, min(1.0, elapsed_s / tot))


def build_twin_state(
    *,
    mode="virtual",
    device_id="emu01",
    fsm_state="READY",
    elapsed_s=0.0,
    uptime_s=0.0,
    rs=None,
    ref_rs=None,
    volts=None,
    temp=26.5,
    rh=45.0,
    duty=(0, 0),
    oled_lines=None,
    cfg=None,
    active_alerts=None,
    last_pred=None,
    source_hint="clean",
    chamber_gas_frac=None,
    vcc=5.0,
    hours_fasted=None,
    confounder=None,
    theme="light",
    lang="en",
    tr_fn=None,
):
    """Assemble a clean JSON-serializable snapshot driving the Digital Twin UI."""
    T = tr_fn or (lambda x: x)
    rs = list(rs or [20000.0, 12000.0, 30000.0, 15000.0])
    ref_rs = list(ref_rs or rs)
    volts = list(volts or [2.5, 2.5, 2.5, 2.5])
    active_alerts = list(active_alerts or [])
    duty = list(duty or [0, 0])

    sensors_out = []
    for i, key in enumerate(SENSORS):
        info = SENSOR_INFO[key]
        r_now = max(1.0, float(rs[i]))
        r_ref = max(1.0, float(ref_rs[i]))
        resp = max(-0.25, min(1.0, 1.0 - _safe_div(r_now, r_ref, 1.0)))
        mine = [a for a in active_alerts if a.get("sensor") == key]
        lvl = al.worst(mine) or "ok"
        reason = T(mine[0]["title"]) if mine else T("Signal nominal")
        heater = 100 if fsm_state != "WARMUP" else int(min(100, 35 + 65 * (elapsed_s / max(1.0, cfg.WARMUP_S if cfg else 300.0))))
        sensors_out.append({
            "key": key,
            "chip": info["chip"],
            "name": T(info["name"]),
            "short": T(info["short"]),
            "detects": T(info["detects"]),
            "pin": PIN_MAP[key],
            "rs_kohm": round(r_now / 1000.0, 2),
            "ref_kohm": round(r_ref / 1000.0, 2),
            "volts": round(float(volts[i]), 3),
            "response": round(max(0.0, resp), 3),
            "signed_response": round(resp, 3),
            "status": lvl,
            "reason": reason,
            "heater_pct": heater,
        })

    if chamber_gas_frac is None:
        chamber_gas_frac = max([s["response"] for s in sensors_out] + [0.0])

    diag = compute_twin_diagnostics(sensors_out, active_alerts, fsm_state, rh, temp, vcc, duty)

    metabolic = {
        "has_pred": last_pred is not None,
        "label": last_pred["label"] if last_pred else T("Awaiting run"),
        "confidence": round(float(last_pred["confidence"]) * 100, 1) if last_pred else 0.0,
        "hours_fasted": round(float(last_pred["hours_fasted"]), 1) if (last_pred and last_pred.get("hours_fasted") is not None) else None,
        "hours_band": [round(float(x), 1) for x in last_pred["hours_band"]] if (last_pred and last_pred.get("hours_band")) else None,
        "contamination": round(float(last_pred["contamination"]) * 100, 0) if (last_pred and last_pred.get("contamination") is not None) else None,
        "reliability": T(last_pred["reliability"]).upper() if last_pred else "—",
        "source_hint": source_hint,
        "true_hours": hours_fasted,
        "confounder": confounder,
        "reasons": [
            f"{T(n)} {T('is')} {T(d_)}" for n, d_, _ in (last_pred.get("reasons") or [])
        ] if last_pred else [],
    }

    if oled_lines is None:
        oled_lines = [fsm_state, f"T {temp:.1f}C  RH {rh:.0f}%", "MQTT Live Sync", "Twin Active"]

    return {
        "mode": mode,
        "device_id": device_id,
        "fsm_state": fsm_state,
        "elapsed_s": round(float(elapsed_s), 1),
        "state_progress": round(_state_progress(fsm_state, elapsed_s, cfg), 3) if cfg else 0.5,
        "uptime_s": round(float(uptime_s), 0),
        "pump_dose": int(duty[0]),
        "pump_purge": int(duty[1]),
        "chamber_gas_frac": round(max(0.0, min(1.0, float(chamber_gas_frac))), 3),
        "gas_color": _dominant_gas_color(sensors_out, source_hint),
        "temp": round(float(temp), 1),
        "rh": round(float(rh), 1),
        "vcc": round(float(vcc), 2),
        "oled_lines": list(oled_lines)[:4],
        "sensors": sensors_out,
        "alerts": [
            {"level": a["level"], "title": T(a["title"]), "detail": T(a["detail"]), "sensor": a.get("sensor")}
            for a in active_alerts[:6]
        ],
        "diag": diag,
        "metabolic": metabolic,
        "theme": theme,
        "lang": lang,
        "ui": {
            "tab_hw": T("Hardware & Fluidics Twin"),
            "tab_met": T("Metabolic Breath Twin"),
            "tab_diag": T("Diagnostics & Health"),
            "virtual_badge": T("VIRTUAL PHYSICS TWIN"),
            "mqtt_badge": T("LIVE HARDWARE TWIN (MQTT)"),
            "twin_health": T("Twin Health"),
            "inspector": T("Component Inspector"),
            "click_hint": T("Click any sensor, pump, or chip on the schematic to inspect telemetry."),
            "chamber": T("Sealed Sensing Chamber"),
            "breath_in": T("Breath / VOC Intake"),
            "purge_in": T("Filtered Air Purge"),
            "exhaust": T("Exhaust Vent"),
            "pump_p1": T("Pump P1 (Dose)"),
            "pump_p2": T("Pump P2 (Purge)"),
            "oled_cap": T("SSD1306 OLED Mirror"),
            "fasting_gauge": T("Estimated Fasting & Ketone Window"),
            "conf_risk": T("Confounder / Mouthwash Risk"),
            "pred_sample": T("Predicted Breath Profile"),
            "reliability": T("Signal Reliability"),
            "subsystems": T("Subsystem Twin Status"),
            "nominal": T("Nominal"),
            "warning": T("Check"),
            "danger": T("Fault / Alert"),
        },
    }


def render_digital_twin_html(state):
    """Return a self-contained HTML5 + SVG + Canvas Digital Twin widget for st.components.v1.html."""
    data_json = json.dumps(state, ensure_ascii=False).replace("</", "<\\/")
    theme = state.get("theme", "light")
    rtl = "rtl" if state.get("lang") == "ar" else "ltr"

    if theme == "dark":
        pal = {
            "bg": "#0b1220", "card": "#111b2e", "card2": "#16233b", "border": "#243554",
            "text": "#e2e8f0", "muted": "#94a3b8", "pipe": "#1e293b", "chamber": "#0f172a",
            "accent": "#38bdf8", "good": "#22c55e", "warn": "#f59e0b", "bad": "#ef4444",
        }
    elif theme == "beige":
        pal = {
            "bg": "#f5eedc", "card": "#fbf6ea", "card2": "#f0e6cf", "border": "#d6c7a9",
            "text": "#35291a", "muted": "#75634a", "pipe": "#dfd3b8", "chamber": "#efe5cf",
            "accent": "#0284c7", "good": "#15803d", "warn": "#d97706", "bad": "#dc2626",
        }
    else:
        pal = {
            "bg": "#f8fafc", "card": "#ffffff", "card2": "#f1f5f9", "border": "#cbd5e1",
            "text": "#0f172a", "muted": "#475569", "pipe": "#e2e8f0", "chamber": "#f1f5f9",
            "accent": "#0284c7", "good": "#16a34a", "warn": "#d97706", "bad": "#dc2626",
        }

    ui = state["ui"]
    mode_badge = ui["mqtt_badge"] if state["mode"] == "mqtt" else ui["virtual_badge"]
    health = state["diag"]["health_score"]
    health_col = pal["good"] if health >= 80 else (pal["warn"] if health >= 50 else pal["bad"])

    return f"""<!doctype html>
<html dir="{rtl}" data-theme="{theme}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
  @media (prefers-reduced-motion: reduce) {{ *, *::before, *::after {{ animation: none !important; transition: none !important; }} }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }}
  body {{ background: transparent; color: {pal['text']}; }}
  .twin-shell {{
    background: linear-gradient(160deg, {pal['bg']} 0%, {pal['card2']} 100%);
    border: 1px solid {pal['border']};
    border-radius: 18px;
    padding: 16px 18px;
    box-shadow: 0 12px 34px rgba(15, 23, 42, 0.09);
    transition: background 0.3s ease, border-color 0.3s ease;
  }}
  .topbar {{
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
    gap: 10px; padding-bottom: 12px; border-bottom: 1px solid {pal['border']};
  }}
  .brand-row {{ display: flex; align-items: center; gap: 10px; }}
  .pulse-dot {{
    width: 10px; height: 10px; border-radius: 50%;
    background: {pal['good'] if state['mode'] == 'mqtt' else pal['accent']};
    box-shadow: 0 0 0 0 rgba(56, 189, 248, 0.7);
    animation: pulse 1.8s infinite;
  }}
  @keyframes pulse {{
    0% {{ box-shadow: 0 0 0 0 rgba(56, 189, 248, 0.65); }}
    70% {{ box-shadow: 0 0 0 9px rgba(56, 189, 248, 0); }}
    100% {{ box-shadow: 0 0 0 0 rgba(56, 189, 248, 0); }}
  }}
  @keyframes fadeSlide {{
    from {{ opacity: 0; transform: translateY(6px); }}
    to {{ opacity: 1; transform: translateY(0); }}
  }}
  @keyframes flowDash {{
    to {{ stroke-dashoffset: -36; }}
  }}
  .flow-active {{
    stroke-dasharray: 8 10;
    animation: flowDash 0.75s linear infinite;
  }}
  .mode-pill {{
    font-size: 11px; font-weight: 700; letter-spacing: 0.06em;
    padding: 4px 11px; border-radius: 999px;
    background: {pal['card']}; border: 1px solid {pal['border']}; color: {pal['accent']};
    box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04);
  }}
  .dev-meta {{ font-size: 12px; color: {pal['muted']}; font-weight: 500; }}
  .fsm-strip {{ display: flex; align-items: center; gap: 4px; flex-wrap: wrap; direction: ltr; }}
  .fsm-step {{
    font-size: 10.5px; font-weight: 700; padding: 4px 9px; border-radius: 7px;
    background: {pal['card']}; color: {pal['muted']}; border: 1px solid {pal['border']};
    transition: all 0.3s cubic-bezier(0.22, 1, 0.36, 1);
  }}
  .fsm-step.active {{
    background: {pal['accent']}; color: #ffffff; border-color: {pal['accent']};
    box-shadow: 0 3px 12px rgba(2, 132, 199, 0.38);
    transform: translateY(-1px);
  }}
  .fsm-arrow {{ color: {pal['muted']}; font-size: 11px; }}
  .health-pill {{
    display: flex; align-items: center; gap: 8px; padding: 4px 12px; border-radius: 999px;
    background: {pal['card']}; border: 1px solid {pal['border']};
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
  }}
  .health-val {{ font-size: 14px; font-weight: 800; color: {health_col}; }}
  .health-lbl {{ font-size: 11px; color: {pal['muted']}; font-weight: 600; }}

   .view-tabs {{
    display: flex; gap: 6px; margin: 12px 0; flex-wrap: wrap;
    background: {pal['card2']}; padding: 4px; border-radius: 12px; border: 1px solid {pal['border']};
  }}
   .vtab {{
    flex: 1 1 160px; min-width: 0; cursor: pointer; border: 1px solid transparent; background: transparent;
    color: {pal['muted']}; padding: 6px 14px; border-radius: 9px; font-size: 12.5px; font-weight: 600;
    transition: all 0.22s ease;
  }}
  .vtab:hover {{ color: {pal['text']}; background: rgba(148,163,184,0.1); }}
  .vtab.active {{
    background: {pal['card']}; color: {pal['accent']}; border-color: {pal['border']};
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.08);
  }}

  .panel {{ display: none; }}
  .panel.active {{ display: block; animation: fadeSlide 0.28s ease-out; }}

  .hw-grid {{
    display: grid; grid-template-columns: 1.65fr 1fr; gap: 14px; align-items: stretch;
  }}
  @media (max-width: 900px) {{
    .hw-grid {{ grid-template-columns: 1fr; }}
  }}
  .schematic-box {{
    position: relative; background: {pal['card']}; border: 1px solid {pal['border']};
    border-radius: 12px; overflow: hidden; min-height: 430px; direction: ltr;
  }}
  #flowCanvas {{
    position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; z-index: 2;
  }}
  svg.twin-svg {{
    position: relative; z-index: 1; width: 100%; height: 430px; display: block;
  }}
  .clickable {{ cursor: pointer; transition: opacity 0.2s; }}
  .clickable:hover {{ opacity: 0.88; }}

  @media (max-width: 600px) {{ .twin-shell {{ padding: 10px; }} .schematic-box {{ min-height: 0; }} svg.twin-svg {{ height: auto; aspect-ratio: 760 / 430; }} .vtab {{ flex:1 1 100%; }} .sub-card {{ flex-wrap:wrap; }} .kv-grid {{ grid-template-columns:1fr; }} }}
  .inspector {{
    background: {pal['card']}; border: 1px solid {pal['border']}; border-radius: 12px;
    padding: 14px; display: flex; flex-direction: column; justify-content: space-between; gap: 10px;
  }}
  .insp-title {{ font-size: 13px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; color: {pal['muted']}; }}
  .insp-card {{
    background: {pal['card2']}; border: 1px solid {pal['border']}; border-radius: 10px; padding: 12px;
  }}
  .insp-name {{ font-size: 16px; font-weight: 800; margin-bottom: 3px; }}
  .insp-sub {{ font-size: 11.5px; color: {pal['muted']}; margin-bottom: 10px; }}
  .kv-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }}
  .kv {{ background: {pal['card']}; border: 1px solid {pal['border']}; border-radius: 8px; padding: 7px 9px; }}
  .kv-k {{ font-size: 10.5px; color: {pal['muted']}; }}
  .kv-v {{ font-size: 14px; font-weight: 700; margin-top: 2px; }}

  .sensor-bars {{ display: flex; flex-direction: column; gap: 7px; }}
  .sbar-row {{ display: flex; align-items: center; gap: 8px; font-size: 12px; cursor: pointer; padding: 3px 4px; border-radius: 6px; }}
  .sbar-row:hover {{ background: {pal['card2']}; }}
  .sbar-name {{ width: 92px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .sbar-track {{ flex: 1; height: 8px; background: {pal['pipe']}; border-radius: 999px; overflow: hidden; }}
  .sbar-fill {{ height: 100%; border-radius: 999px; transition: width 0.3s ease; }}
  .sbar-val {{ width: 46px; text-align: right; font-variant-numeric: tabular-nums; font-weight: 700; }}

  .met-grid {{ display: grid; grid-template-columns: 1fr 1.1fr 1fr; gap: 14px; }}
  @media (max-width: 900px) {{ .met-grid {{ grid-template-columns: 1fr; }} }}
  .met-card {{
    background: {pal['card']}; border: 1px solid {pal['border']}; border-radius: 12px; padding: 16px;
  }}
  .big-metric {{ font-size: 28px; font-weight: 800; margin: 6px 0; }}
  .badge {{
    display: inline-block; font-size: 11px; font-weight: 700; padding: 3px 9px; border-radius: 999px;
  }}
  .b-ok {{ background: rgba(34,197,94,0.15); color: {pal['good']}; }}
  .b-warn {{ background: rgba(245,158,11,0.16); color: {pal['warn']}; }}
  .b-bad {{ background: rgba(239,68,68,0.16); color: {pal['bad']}; }}

  .diag-grid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px; }}
  @media (max-width: 750px) {{ .diag-grid {{ grid-template-columns: 1fr; }} }}
  .sub-card {{
    background: {pal['card']}; border: 1px solid {pal['border']}; border-radius: 12px; padding: 14px;
    display: flex; justify-content: space-between; align-items: center; gap: 12px;
  }}
  .oled-screen {{
    background: #041322; border: 2px solid #1e3a5f; border-radius: 8px; padding: 8px 10px;
    font-family: "Courier New", monospace; color: #38bdf8; font-size: 11.5px; line-height: 1.35;
    box-shadow: inset 0 0 12px rgba(56, 189, 248, 0.25);
  }}
</style>
</head>
<body>
<div class="twin-shell">
  <div class="topbar">
    <div class="brand-row">
      <span class="pulse-dot"></span>
      <span class="mode-pill">{html.escape(mode_badge)}</span>
      <span class="dev-meta" id="devMeta">ID: <b>{html.escape(state['device_id'])}</b> · {state['uptime_s']:.0f}s · {state['vcc']:.2f}V</span>
    </div>
    <div class="fsm-strip" id="fsmStrip"></div>
    <div class="health-pill">
      <span class="health-lbl">{html.escape(ui['twin_health'])}</span>
      <span class="health-val" id="healthVal">{health}%</span>
    </div>
  </div>

  <div class="view-tabs">
    <button class="vtab active" onclick="switchTab('hw', this)">⚙️ {html.escape(ui['tab_hw'])}</button>
    <button class="vtab" onclick="switchTab('met', this)">🫁 {html.escape(ui['tab_met'])}</button>
    <button class="vtab" onclick="switchTab('diag', this)">🩺 {html.escape(ui['tab_diag'])}</button>
  </div>

  <!-- TAB 1: HARDWARE & FLUIDICS DIGITAL TWIN -->
  <div id="panel-hw" class="panel active">
    <div class="hw-grid">
      <div class="schematic-box">
        <canvas id="flowCanvas"></canvas>
        <svg class="twin-svg" viewBox="0 0 760 430" preserveAspectRatio="xMidYMid meet">
          <defs>
            <radialGradient id="chamberGlow" cx="50%" cy="50%" r="55%">
              <stop id="gasGlow0" offset="0%" stop-color="{state['gas_color']}" stop-opacity="{0.08 + 0.38 * state['chamber_gas_frac']:.2f}"/>
              <stop id="gasGlow1" offset="100%" stop-color="{state['gas_color']}" stop-opacity="0.02"/>
            </radialGradient>
            <radialGradient id="heaterGlow" cx="50%" cy="50%" r="50%">
              <stop offset="0%" stop-color="#fb923c" stop-opacity="0.9"/>
              <stop offset="65%" stop-color="#f97316" stop-opacity="0.35"/>
              <stop offset="100%" stop-color="#f97316" stop-opacity="0"/>
            </radialGradient>
          </defs>

          <!-- Fluidic Pipes + Animated Flow Streams -->
          <!-- Breath inlet -> Valve -> P1 -> Chamber Inlet A -->
          <path d="M 28 95 L 185 95 L 185 135 L 250 135" fill="none" stroke="{pal['pipe']}" stroke-width="14" stroke-linecap="round" stroke-linejoin="round"/>
          {f'<path id="doseFlow" class="flow-active" d="M 28 95 L 185 95 L 185 135 L 250 135" fill="none" stroke="{state["gas_color"]}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round" opacity="{0.85 if state['pump_dose'] > 0 else 0}"/>'}
          <!-- Purge filter -> P2 -> Chamber Inlet B -->
          <path d="M 28 245 L 185 245 L 185 205 L 250 205" fill="none" stroke="{pal['pipe']}" stroke-width="14" stroke-linecap="round" stroke-linejoin="round"/>
          {f'<path id="purgeFlow" class="flow-active" d="M 28 245 L 185 245 L 185 205 L 250 205" fill="none" stroke="#38bdf8" stroke-width="4" stroke-linecap="round" stroke-linejoin="round" opacity="{0.85 if state['pump_purge'] > 0 else 0}"/>'}
          <!-- Chamber Exhaust -->
          <path d="M 555 170 L 665 170" fill="none" stroke="{pal['pipe']}" stroke-width="14" stroke-linecap="round"/>
          {f'<path id="exhaustFlow" class="flow-active" d="M 555 170 L 665 170" fill="none" stroke="{"#38bdf8" if state["pump_purge"] > 0 else state["gas_color"]}" stroke-width="4" stroke-linecap="round" opacity="{0.7 if (state['pump_dose'] > 0 or state['pump_purge'] > 0) else 0}"/>'}

          <!-- Labels for pipes -->
          <text x="26" y="75" fill="{pal['muted']}" font-size="11" font-weight="700">{html.escape(ui['breath_in'])}</text>
          <text x="26" y="226" fill="{pal['muted']}" font-size="11" font-weight="700">{html.escape(ui['purge_in'])}</text>
          <text x="580" y="152" fill="{pal['muted']}" font-size="11" font-weight="700">{html.escape(ui['exhaust'])}</text>

          <!-- One-way check valve & Carbon filter -->
          <rect x="64" y="83" width="32" height="24" rx="5" fill="{pal['card2']}" stroke="{pal['border']}" stroke-width="1.5"/>
          <polygon points="75,89 87,95 75,101" fill="{pal['accent']}"/>
          <rect x="54" y="231" width="52" height="28" rx="5" fill="{pal['card2']}" stroke="{pal['border']}" stroke-width="1.5"/>
          <text x="80" y="249" text-anchor="middle" fill="{pal['muted']}" font-size="9.5" font-weight="700">FILTER</text>

          <!-- Pump P1 -->
          <g class="clickable" onclick="selectComp('p1')">
            <circle cx="145" cy="95" r="24" fill="{pal['card']}" stroke="{pal['accent'] if state['pump_dose'] > 0 else pal['border']}" stroke-width="2.5"/>
            <g id="rotorP1" transform="translate(145,95)">
              <line x1="-13" y1="0" x2="13" y2="0" stroke="{pal['accent'] if state['pump_dose'] > 0 else pal['muted']}" stroke-width="3" stroke-linecap="round"/>
              <line x1="0" y1="-13" x2="0" y2="13" stroke="{pal['accent'] if state['pump_dose'] > 0 else pal['muted']}" stroke-width="3" stroke-linecap="round"/>
            </g>
            <text id="p1Duty" x="145" y="132" text-anchor="middle" fill="{pal['text']}" font-size="10.5" font-weight="700">P1 {int(state['pump_dose']*100/255)}%</text>
          </g>

          <!-- Pump P2 -->
          <g class="clickable" onclick="selectComp('p2')">
            <circle cx="145" cy="245" r="24" fill="{pal['card']}" stroke="{pal['good'] if state['pump_purge'] > 0 else pal['border']}" stroke-width="2.5"/>
            <g id="rotorP2" transform="translate(145,245)">
              <line x1="-13" y1="0" x2="13" y2="0" stroke="{pal['good'] if state['pump_purge'] > 0 else pal['muted']}" stroke-width="3" stroke-linecap="round"/>
              <line x1="0" y1="-13" x2="0" y2="13" stroke="{pal['good'] if state['pump_purge'] > 0 else pal['muted']}" stroke-width="3" stroke-linecap="round"/>
            </g>
            <text id="p2Duty" x="145" y="282" text-anchor="middle" fill="{pal['text']}" font-size="10.5" font-weight="700">P2 {int(state['pump_purge']*100/255)}%</text>
          </g>

          <!-- Sealed Gas Sensing Chamber -->
          <g class="clickable" onclick="selectComp('chamber')">
            <rect x="245" y="60" width="315" height="220" rx="18" fill="{pal['chamber']}" stroke="{pal['border']}" stroke-width="2.5"/>
            <rect x="245" y="60" width="315" height="220" rx="18" fill="url(#chamberGlow)"/>
            <text x="260" y="82" fill="{pal['muted']}" font-size="11" font-weight="700">{html.escape(ui['chamber'])}</text>
            <text id="gasLevel" x="545" y="104" text-anchor="end" fill="{pal['accent']}" font-size="11" font-weight="700">VOC {int(state['chamber_gas_frac']*100)}%</text>
          </g>

          <!-- 4 MOX Sensor Modules inside Chamber -->
          <g id="moxNodes"></g>

          <!-- BME280 inside Chamber -->
          <g class="clickable" onclick="selectComp('bme280')">
            <rect x="468" y="226" width="76" height="40" rx="7" fill="{pal['card']}" stroke="{pal['border']}" stroke-width="1.5"/>
            <text x="506" y="242" text-anchor="middle" fill="{pal['text']}" font-size="10" font-weight="800">BME280</text>
            <text id="bmeValue" x="506" y="257" text-anchor="middle" fill="{pal['accent']}" font-size="10" font-weight="700">{state['temp']:.1f}°C · {state['rh']:.0f}%</text>
          </g>

          <!-- Signal & I2C Bus Lines -->
          <path d="M 325 280 L 325 322 M 402 280 L 402 322 M 478 280 L 478 322" stroke="{pal['border']}" stroke-width="1.5" stroke-dasharray="4 3"/>

          <!-- Electronics Layer: ADS1115, ESP32, OLED -->
          <g class="clickable" onclick="selectComp('ads1115')">
            <rect x="245" y="322" width="140" height="82" rx="10" fill="{pal['card2']}" stroke="{pal['border']}" stroke-width="1.8"/>
            <text x="315" y="344" text-anchor="middle" fill="{pal['text']}" font-size="12" font-weight="800">ADS1115 (16-bit)</text>
            <text x="315" y="362" text-anchor="middle" fill="{pal['muted']}" font-size="10">I2C 0x48 · 10k/20k Div</text>
            <text id="railValue" x="315" y="384" text-anchor="middle" fill="{pal['accent']}" font-size="10.5" font-weight="700">A0–A3 · {state['vcc']:.2f}V Rail</text>
          </g>

          <g class="clickable" onclick="selectComp('esp32')">
            <rect x="405" y="322" width="155" height="82" rx="10" fill="{pal['card2']}" stroke="{pal['accent']}" stroke-width="1.8"/>
            <text x="482" y="344" text-anchor="middle" fill="{pal['text']}" font-size="12" font-weight="800">ESP32 DevKit V1</text>
            <text x="482" y="362" text-anchor="middle" fill="{pal['muted']}" font-size="10">SDA 21 · SCL 22 · PWM 25/26</text>
            <text id="espState" x="482" y="384" text-anchor="middle" fill="{pal['good']}" font-size="10.5" font-weight="700">State: {html.escape(state['fsm_state'])} · 5 Hz</text>
          </g>

          <!-- Glowing OLED Hardware Mirror -->
          <g class="clickable" onclick="selectComp('oled')">
            <rect x="580" y="295" width="165" height="110" rx="10" fill="#041322" stroke="#1e3a5f" stroke-width="2.5"/>
            <text x="662" y="313" text-anchor="middle" fill="#64748b" font-size="9" font-weight="700">SSD1306 128x64</text>
            <text id="oled0" x="592" y="334" fill="#38bdf8" font-family="monospace" font-size="11.5" font-weight="700">{html.escape(state['oled_lines'][0] if len(state['oled_lines'])>0 else '')}</text>
            <text id="oled1" x="592" y="353" fill="#bae6fd" font-family="monospace" font-size="10">{html.escape(state['oled_lines'][1] if len(state['oled_lines'])>1 else '')}</text>
            <text id="oled2" x="592" y="372" fill="#7dd3fc" font-family="monospace" font-size="10">{html.escape(state['oled_lines'][2] if len(state['oled_lines'])>2 else '')}</text>
            <text id="oled3" x="592" y="391" fill="#34d399" font-family="monospace" font-size="10">{html.escape(state['oled_lines'][3] if len(state['oled_lines'])>3 else '')}</text>
          </g>
        </svg>
      </div>

      <!-- Right Inspector Column -->
      <div class="inspector">
        <div>
          <div class="insp-title">{html.escape(ui['inspector'])}</div>
          <p style="font-size:11px;color:{pal['muted']};margin:3px 0 9px 0;">{html.escape(ui['click_hint'])}</p>
          <div class="insp-card" id="inspectorBody"></div>
        </div>
        <div>
          <div class="insp-title" style="margin-bottom:6px;">MOX Array Live Response (1 - Rs/Rref)</div>
          <div class="sensor-bars" id="sensorBars"></div>
        </div>
      </div>
    </div>
  </div>

  <!-- TAB 2: PATIENT METABOLIC BREATH TWIN -->
  <div id="panel-met" class="panel">
    <div class="met-grid" id="metabolicContent"></div>
  </div>

  <!-- TAB 3: TWIN DIAGNOSTICS & HEALTH -->
  <div id="panel-diag" class="panel">
    <div class="diag-grid" id="diagContent"></div>
  </div>
</div>

<script>
const STATE = {data_json};
const PAL = {json.dumps(pal)};
const SPECS = {json.dumps(_COMP_SPECS)};
let selectedComp = "mq138";

function switchTab(id, btn) {{
  document.querySelectorAll(".panel").forEach(p => p.classList.remove("active"));
  document.querySelectorAll(".vtab").forEach(b => b.classList.remove("active"));
  document.getElementById("panel-" + id).classList.add("active");
  btn.classList.add("active");
}}

function renderFSM() {{
  const order = {json.dumps(STATE_ORDER)};
  const el = document.getElementById("fsmStrip");
  el.innerHTML = order.map((st, idx) => {{
    const cls = st === STATE.fsm_state ? "fsm-step active" : "fsm-step";
    const sep = idx < order.length - 1 ? '<span class="fsm-arrow">→</span>' : '';
    return `<span class="${{cls}}">${{st}}</span>${{sep}}`;
  }}).join("");
}}

function statusColor(status) {{
  if (status === "danger") return PAL.bad;
  if (status === "warning") return PAL.warn;
  return PAL.good;
}}

function renderSensorsSVG() {{
  const g = document.getElementById("moxNodes");
  const positions = [
    {{ x: 295, y: 148 }},
    {{ x: 372, y: 148 }},
    {{ x: 449, y: 148 }},
    {{ x: 520, y: 148 }},
  ];
  g.innerHTML = STATE.sensors.map((s, idx) => {{
    const pos = positions[idx];
    const col = statusColor(s.status);
    const pct = Math.max(0, Math.min(1, s.response));
    const r = 24;
    const circ = 2 * Math.PI * r;
    const dash = circ * pct;
    const ringCol = s.status === "ok" ? PAL.accent : col;
    const badge = s.status !== "ok"
      ? `<circle cx="${{pos.x + 20}}" cy="${{pos.y - 22}}" r="7" fill="${{col}}"/><text x="${{pos.x + 20}}" y="${{pos.y - 18.5}}" text-anchor="middle" fill="#fff" font-size="10" font-weight="800">!</text>`
      : "";
    return `
      <g class="clickable" onclick="selectComp('${{s.key}}')">
        <circle cx="${{pos.x}}" cy="${{pos.y}}" r="29" fill="${{PAL.card}}" stroke="${{selectedComp === s.key ? PAL.accent : PAL.border}}" stroke-width="${{selectedComp === s.key ? 2.5 : 1.5}}"/>
        <circle cx="${{pos.x}}" cy="${{pos.y}}" r="18" fill="url(#heaterGlow)" opacity="${{0.25 + 0.75 * (s.heater_pct / 100)}}"/>
        <circle cx="${{pos.x}}" cy="${{pos.y}}" r="${{r}}" fill="none" stroke="${{PAL.pipe}}" stroke-width="5"/>
        <circle cx="${{pos.x}}" cy="${{pos.y}}" r="${{r}}" fill="none" stroke="${{ringCol}}" stroke-width="5"
                stroke-dasharray="${{dash.toFixed(1)}} ${{circ.toFixed(1)}}" transform="rotate(-90 ${{pos.x}} ${{pos.y}})"/>
        <text x="${{pos.x}}" y="${{pos.y + 3}}" text-anchor="middle" fill="${{PAL.text}}" font-size="10.5" font-weight="800">${{s.chip}}</text>
        <text x="${{pos.x}}" y="${{pos.y + 44}}" text-anchor="middle" fill="${{PAL.text}}" font-size="10" font-weight="700">${{(s.response * 100).toFixed(0)}}%</text>
        <text x="${{pos.x}}" y="${{pos.y + 57}}" text-anchor="middle" fill="${{PAL.muted}}" font-size="9.5">${{s.rs_kohm}} kΩ</text>
        ${{badge}}
      </g>`;
  }}).join("");
}}

function renderSensorBars() {{
  const box = document.getElementById("sensorBars");
  box.innerHTML = STATE.sensors.map(s => {{
    const pct = Math.max(0, Math.min(100, s.response * 100));
    const col = s.status === "ok" ? PAL.accent : statusColor(s.status);
    return `
      <div class="sbar-row" onclick="selectComp('${{s.key}}')">
        <span class="sbar-name">${{s.short}} (${{s.chip}})</span>
        <div class="sbar-track"><div class="sbar-fill" style="width:${{pct.toFixed(1)}}%;background:${{col}}"></div></div>
        <span class="sbar-val">${{pct.toFixed(0)}}%</span>
      </div>`;
  }}).join("");
}}

function selectComp(key) {{
  selectedComp = key;
  renderSensorsSVG();
  const box = document.getElementById("inspectorBody");
  const s = STATE.sensors.find(x => x.key === key);
  if (s) {{
    const bCls = s.status === "ok" ? "b-ok" : (s.status === "warning" ? "b-warn" : "b-bad");
    box.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <div class="insp-name">${{s.name}} (${{s.chip}})</div>
        <span class="badge ${{bCls}}">${{s.status.toUpperCase()}}</span>
      </div>
      <div class="insp-sub">${{s.pin}} · ${{s.detects}}</div>
      <div class="kv-grid">
        <div class="kv"><div class="kv-k">Live Rs</div><div class="kv-v">${{s.rs_kohm}} kΩ</div></div>
        <div class="kv"><div class="kv-k">Clean Ref R0</div><div class="kv-v">${{s.ref_kohm}} kΩ</div></div>
        <div class="kv"><div class="kv-k">ADC Output</div><div class="kv-v">${{s.volts}} V</div></div>
        <div class="kv"><div class="kv-k">Response</div><div class="kv-v">${{(s.response * 100).toFixed(1)}}%</div></div>
      </div>
      <div style="margin-top:9px;font-size:11.5px;color:${{PAL.muted}};"><b>Twin Check:</b> ${{s.reason}}</div>
    `;
    return;
  }}
  const spec = SPECS[key] || ["Subsystem", "Hardware telemetry"];
  let extra = "";
  if (key === "p1") extra = `<div class="kv-grid"><div class="kv"><div class="kv-k">PWM Duty</div><div class="kv-v">${{STATE.pump_dose}} / 255</div></div><div class="kv"><div class="kv-k">Flow</div><div class="kv-v">${{STATE.pump_dose > 0 ? "Active Intake" : "Idle"}}</div></div></div>`;
  else if (key === "p2") extra = `<div class="kv-grid"><div class="kv"><div class="kv-k">PWM Duty</div><div class="kv-v">${{STATE.pump_purge}} / 255</div></div><div class="kv"><div class="kv-k">Flow</div><div class="kv-v">${{STATE.pump_purge > 0 ? "Flushing" : "Idle"}}</div></div></div>`;
  else if (key === "bme280") extra = `<div class="kv-grid"><div class="kv"><div class="kv-k">Temperature</div><div class="kv-v">${{STATE.temp}} °C</div></div><div class="kv"><div class="kv-k">Humidity</div><div class="kv-v">${{STATE.rh}} % RH</div></div></div>`;
  else if (key === "chamber") extra = `<div class="kv-grid"><div class="kv"><div class="kv-k">Gas Load</div><div class="kv-v">${{(STATE.chamber_gas_frac*100).toFixed(0)}}%</div></div><div class="kv"><div class="kv-k">Climate</div><div class="kv-v">${{STATE.temp}}°C / ${{STATE.rh}}%</div></div></div>`;
  else if (key === "oled") extra = `<div class="oled-screen">${{STATE.oled_lines.join("<br>")}}</div>`;
  else extra = `<div class="kv-grid"><div class="kv"><div class="kv-k">State</div><div class="kv-v">${{STATE.fsm_state}}</div></div><div class="kv"><div class="kv-k">5V Rail</div><div class="kv-v">${{STATE.vcc}} V</div></div></div>`;
  box.innerHTML = `<div class="insp-name">${{spec[0]}}</div><div class="insp-sub">${{spec[1]}}</div>${{extra}}`;
}}

function renderMetabolic() {{
  const m = STATE.metabolic;
  const h = m.hours_fasted;
  const pct = h === null ? 0 : Math.min(100, Math.max(0, (h / 16) * 100));
  const stage = h === null ? "No breath prediction yet" : (h < 4 ? "Post-prandial / Fed" : (h < 9 ? "Early Fasting Transition" : "Ketosis / Fat Oxidation Window"));
  const conf = m.contamination;
  const confBadge = conf === null ? '<span class="badge b-ok">N/A</span>' : (conf > 45 ? `<span class="badge b-bad">HIGH (${{conf}}%)</span>` : `<span class="badge b-ok">LOW (${{conf}}%)</span>`);
  const relBadge = m.reliability === "HIGH" ? "b-ok" : (m.reliability === "LOW" ? "b-bad" : "b-warn");
  const arcLen = Math.PI * 62;
  const arcFill = (pct / 100) * arcLen;
  document.getElementById("metabolicContent").innerHTML = `
    <div class="met-card">
      <div class="insp-title">${{STATE.ui.pred_sample}}</div>
      <div class="big-metric" style="color:${{PAL.accent}}">${{m.label}}</div>
      <div style="font-size:13px;color:${{PAL.muted}};margin-bottom:10px;">Confidence: <b>${{m.confidence}}%</b></div>
      <span class="badge ${{relBadge}}">${{STATE.ui.reliability}}: ${{m.reliability}}</span>
      <div style="margin-top:12px;font-size:12px;color:${{PAL.muted}};line-height:1.5;">
        ${{m.reasons.length ? "<b>Key Drivers:</b><br>• " + m.reasons.join("<br>• ") : "Complete a simulated acquisition to view the available model outputs."}}
      </div>
    </div>
    <div class="met-card" style="text-align:center;">
      <div class="insp-title">${{STATE.ui.fasting_gauge}}</div>
      <svg viewBox="0 0 160 95" style="width:185px;height:105px;margin:4px auto 0 auto;display:block;">
        <defs>
          <linearGradient id="fastGrad" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stop-color="#38bdf8"/>
            <stop offset="55%" stop-color="#10b981"/>
            <stop offset="100%" stop-color="#f59e0b"/>
          </linearGradient>
        </defs>
        <path d="M 18 82 A 62 62 0 0 1 142 82" fill="none" stroke="${{PAL.pipe}}" stroke-width="11" stroke-linecap="round"/>
        <path d="M 18 82 A 62 62 0 0 1 142 82" fill="none" stroke="url(#fastGrad)" stroke-width="11" stroke-linecap="round"
              stroke-dasharray="${{arcFill.toFixed(1)}} ${{arcLen.toFixed(1)}}"/>
        <text x="80" y="68" text-anchor="middle" fill="${{PAL.text}}" font-size="22" font-weight="800">${{h !== null ? h + " h" : "—"}}</text>
        <text x="80" y="84" text-anchor="middle" fill="${{PAL.muted}}" font-size="9.5" font-weight="600">${{stage}}</text>
      </svg>
      <div style="font-size:12px;color:${{PAL.muted}};margin-top:4px;">
        ${{m.hours_band ? `90% Interval: <b>${{m.hours_band[0]}} – ${{m.hours_band[1]}} h</b>` : "Awaiting fasting estimate"}}
      </div>
      <div style="display:flex;justify-content:space-between;font-size:10.5px;color:${{PAL.muted}};margin-top:8px;padding:0 8px;">
        <span>0h Fed</span><span>8h Transition</span><span>16h+ Ketosis</span>
      </div>
      ${{m.true_hours !== null && m.true_hours !== undefined ? `<div style="margin-top:8px;font-size:11.5px;color:${{PAL.muted}};">Simulated Ground Truth: <b>${{m.true_hours}} h</b></div>` : ""}}
    </div>
    <div class="met-card">
      <div class="insp-title">${{STATE.ui.conf_risk}}</div>
      <div style="margin:10px 0;">${{confBadge}}</div>
      <p style="font-size:12px;color:${{PAL.muted}};line-height:1.45;">
        Detects exogenous ethanol (mouthwash/sanitizer) or solvent acetone vapour that can mimic endogenous metabolic breath markers.
      </p>
      <div style="margin-top:12px;font-size:11.5px;">
        <b>Active VOC Channels:</b>
        ${{STATE.sensors.map(s => `<div style="display:flex;justify-content:space-between;margin-top:5px;"><span>${{s.short}}</span><b>${{(s.response*100).toFixed(0)}}%</b></div>`).join("")}}
      </div>
    </div>
  `;
}}

function renderDiag() {{
  const subs = STATE.diag.subsystems;
  const items = [
    ["Fluidics & Pumps (P1 / P2)", subs.fluidics],
    ["MOX Gas Sensor Array (4x)", subs.sensors],
    ["Chamber Climate (BME280)", subs.environment],
    ["ADC & Power Bus (ADS1115 / 5V)", subs.electronics],
  ];
  document.getElementById("diagContent").innerHTML = items.map(([title, info]) => {{
    const bCls = info.status === "nominal" ? "b-ok" : (info.status === "warning" ? "b-warn" : "b-bad");
    const lbl = info.status === "nominal" ? STATE.ui.nominal : (info.status === "warning" ? STATE.ui.warning : STATE.ui.danger);
    return `
      <div class="sub-card">
        <div>
          <div style="font-weight:800;font-size:14px;">${{title}}</div>
          <div style="font-size:12px;color:${{PAL.muted}};margin-top:4px;">${{info.detail}}</div>
        </div>
        <span class="badge ${{bCls}}">${{lbl}}</span>
      </div>`;
  }}).join("") + `
    <div class="sub-card" style="grid-column: 1 / -1;">
      <div>
        <div style="font-weight:800;font-size:14px;">Baseline Residual & Drift Index</div>
        <div style="font-size:12px;color:${{PAL.muted}};margin-top:4px;">Mean deviation from clean-air baseline reference across all 4 MOX sensors.</div>
      </div>
      <div style="font-size:20px;font-weight:800;color:${{PAL.accent}};">${{STATE.diag.residual_pct}}%</div>
    </div>`;
}}

// Animated Fluidic Particles & Pump Rotors (60fps canvas overlay)
const canvas = document.getElementById("flowCanvas");
const ctx = canvas.getContext("2d");
let particles = [];
for (let i = 0; i < 42; i++) {{
  particles.push({{
    x: 250 + Math.random() * 300,
    y: 70 + Math.random() * 200,
    vx: (Math.random() - 0.5) * 0.8,
    vy: (Math.random() - 0.5) * 0.8,
    lane: i % 2,
    t: Math.random(),
  }});
}}
let angle1 = 0, angle2 = 0;

function animate() {{
  const rect = canvas.parentElement.getBoundingClientRect();
  if (canvas.width !== Math.round(rect.width) || canvas.height !== Math.round(rect.height)) {{
    canvas.width = Math.round(rect.width);
    canvas.height = Math.round(rect.height);
  }}
  const sx = canvas.width / 760;
  const sy = canvas.height / 430;
  ctx.clearRect(0, 0, canvas.width, canvas.height);

  if (STATE.pump_dose > 0) angle1 = (angle1 + 0.14 * (STATE.pump_dose / 180)) % (Math.PI * 2);
  if (STATE.pump_purge > 0) angle2 = (angle2 + 0.18 * (STATE.pump_purge / 255)) % (Math.PI * 2);
  const r1 = document.getElementById("rotorP1");
  const r2 = document.getElementById("rotorP2");
  if (r1) r1.setAttribute("transform", `translate(145,95) rotate(${{(angle1 * 180 / Math.PI).toFixed(1)}})`);
  if (r2) r2.setAttribute("transform", `translate(145,245) rotate(${{(angle2 * 180 / Math.PI).toFixed(1)}})`);

  const activeDose = STATE.pump_dose > 0;
  const activePurge = STATE.pump_purge > 0;
  const gasFrac = STATE.chamber_gas_frac;

  particles.forEach((p, idx) => {{
    if (idx < 14 && (activeDose || activePurge)) {{
      p.t = (p.t + 0.014) % 1;
      let px, py;
      if (activeDose) {{
        if (p.t < 0.7) {{ px = 30 + (p.t / 0.7) * 155; py = 95; }}
        else {{ px = 185 + ((p.t - 0.7) / 0.3) * 65; py = 95 + ((p.t - 0.7) / 0.3) * 40; }}
        ctx.fillStyle = STATE.gas_color;
      }} else {{
        if (p.t < 0.7) {{ px = 30 + (p.t / 0.7) * 155; py = 245; }}
        else {{ px = 185 + ((p.t - 0.7) / 0.3) * 65; py = 245 - ((p.t - 0.7) / 0.3) * 40; }}
        ctx.fillStyle = "#38bdf8";
      }}
      ctx.beginPath();
      ctx.arc(px * sx, py * sy, 3.2, 0, Math.PI * 2);
      ctx.fill();
    }} else if (idx >= 14 && idx < 22 && (activeDose || activePurge || gasFrac > 0.1)) {{
      p.t = (p.t + 0.012) % 1;
      const px = 555 + p.t * 110;
      const py = 170 + Math.sin(p.t * 8 + idx) * 2.5;
      ctx.fillStyle = activePurge ? "#38bdf8" : STATE.gas_color;
      ctx.globalAlpha = 0.55;
      ctx.beginPath();
      ctx.arc(px * sx, py * sy, 2.7, 0, Math.PI * 2);
      ctx.fill();
      ctx.globalAlpha = 1.0;
    }} else {{
      const speed = (activeDose || activePurge) ? 1.8 : (0.35 + gasFrac * 0.9);
      p.x += p.vx * speed;
      p.y += p.vy * speed;
      if (p.x < 258 || p.x > 548) p.vx *= -1;
      if (p.y < 76 || p.y > 266) p.vy *= -1;
      p.x = Math.max(258, Math.min(548, p.x));
      p.y = Math.max(76, Math.min(266, p.y));
      ctx.fillStyle = activePurge ? "#38bdf8" : STATE.gas_color;
      ctx.globalAlpha = 0.25 + 0.65 * Math.max(0.15, gasFrac);
      ctx.beginPath();
      ctx.arc(p.x * sx, p.y * sy, 2.5 + gasFrac * 1.5, 0, Math.PI * 2);
      ctx.fill();
      ctx.globalAlpha = 1.0;
    }}
  }});
  requestAnimationFrame(animate);
}}

renderFSM();
renderSensorsSVG();
renderSensorBars();
selectComp(selectedComp);
renderMetabolic();
renderDiag();
requestAnimationFrame(animate);
</script>
</body>
</html>"""
