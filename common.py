"""Shared constants and feature extraction for the e-nose project.

The same feature definitions must be reproduced in the ESP32 firmware later
if you want on-device inference (stage 7 of the roadmap).
"""
import numpy as np

SENSORS = ["mq135", "mq3", "mq8", "mq138"]
FS = 5.0            # samples per second, per sensor
DOSE_S = 8.0        # breath pump run time (s)
MEASURE_S = 60.0    # measurement window, starts when the dose starts (s)

PER_SENSOR = ("peak", "auc", "slope5", "t_peak", "recovery")
CONTEXT = ("temp", "rh_base", "rh_peak", "rh_jump")
FEATURE_NAMES = [f"{s}_{f}" for s in SENSORS for f in PER_SENSOR] + list(CONTEXT)

_trapz = getattr(np, "trapezoid", None) or np.trapz


def extract_features(curves, temp, rh_base, rh_peak, fs=FS):
    """curves: {sensor: list of Rs/R0 values} sampled at fs from dose start.

    Reducing gases lower Rs, so the response is delta = 1 - Rs/R0.
    Returns a dict with one value per name in FEATURE_NAMES.
    """
    feats = {}
    for s in SENSORS:
        delta = 1.0 - np.asarray(curves[s], dtype=float)
        n = len(delta)
        t = np.arange(n) / fs
        peak_i = int(np.argmax(delta))
        peak = float(delta[peak_i])
        idx5 = min(int(5 * fs), n - 1)
        slope5 = float((delta[idx5] - delta[0]) / (idx5 / fs)) if idx5 > 0 else 0.0
        if peak > 0.02:
            below = np.where(delta[peak_i:] <= 0.1 * peak)[0]
            recovery = float(below[0] / fs) if len(below) else float((n - peak_i) / fs)
        else:
            recovery = 0.0
        feats[f"{s}_peak"] = peak
        feats[f"{s}_auc"] = float(_trapz(delta, t))
        feats[f"{s}_slope5"] = slope5
        feats[f"{s}_t_peak"] = float(peak_i / fs)
        feats[f"{s}_recovery"] = recovery
    feats["temp"] = float(temp)
    feats["rh_base"] = float(rh_base)
    feats["rh_peak"] = float(rh_peak)
    feats["rh_jump"] = float(rh_peak - rh_base)
    return feats


# ---- friendly names: what each sensor actually measures -------------------------------------------
SENSOR_INFO = {
    "mq135": {"name": "Air quality / ammonia", "short": "Air/NH3", "chip": "MQ-135",
              "detects": "ammonia, CO2-like gases, benzene vapours (broad, not specific)"},
    "mq3":   {"name": "Alcohol", "short": "Alcohol", "chip": "MQ-3",
              "detects": "ethanol vapour (also reacts a little to other organics)"},
    "mq8":   {"name": "Hydrogen", "short": "Hydrogen", "chip": "MQ-8",
              "detects": "hydrogen gas (gut fermentation marker; reacts to alcohol too)"},
    "mq138": {"name": "Acetone / VOC", "short": "Acetone/VOC", "chip": "MQ-138",
              "detects": "acetone, aldehydes and other volatile organics (ketone marker)"},
}


def sensor_label(key, chip=False, short=False):
    """Friendly sensor name. chip=True appends the chip, e.g. 'Alcohol (MQ-3)'."""
    info = SENSOR_INFO[key]
    base = info["short"] if short else info["name"]
    return f"{base} ({info['chip']})" if chip else base


_FEAT_WORDS = {"peak": "peak response", "auc": "total response", "slope5": "rise speed (first 5 s)",
               "t_peak": "time to peak", "recovery": "recovery time", "temp": "temperature",
               "rh_base": "baseline humidity", "rh_peak": "peak humidity", "rh_jump": "humidity rise"}


def pretty_feature(name):
    """'mq3_peak' -> 'Alcohol: peak response'; 'rh_jump' -> 'Humidity rise'."""
    for s in SENSORS:
        if name.startswith(s + "_"):
            return f"{SENSOR_INFO[s]['name']}: {_FEAT_WORDS[name[len(s) + 1:]]}"
    t = _FEAT_WORDS.get(name, name)
    return t[0].upper() + t[1:]
