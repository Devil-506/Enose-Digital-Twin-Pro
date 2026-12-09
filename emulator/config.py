"""Reads the firmware's own config.h so the emulator and the real device share ONE set of numbers.

Change a timing or a pin-independent setting in firmware/include/config.h and the emulator follows.
"""
import re
from pathlib import Path
from types import SimpleNamespace

CONFIG_H = Path(__file__).resolve().parent.parent / "firmware" / "include" / "config.h"

DEFAULTS = dict(
    SAMPLE_MS=200, WARMUP_S=300, PURGE_MIN_S=60, PURGE_MAX_S=180, BASELINE_S=20, PROMPT_S=3,
    DOSE_S=8, MEASURE_S=60, PUMP_DOSE_DUTY=180, PUMP_PURGE_DUTY=255, MIN_RH_JUMP=10.0,
    VCC_SENSOR=5.0, DIV_FACTOR=1.5, RL_OHMS=[10000.0] * 4,
)


def _num(text):
    return float(text) if "." in text else int(text)


def load_config(path=CONFIG_H, **overrides):
    cfg = dict(DEFAULTS)
    try:
        text = Path(path).read_text()
        for m in re.finditer(r"#define\s+(\w+)\s+([0-9.]+)f?\b", text):
            cfg[m.group(1)] = _num(m.group(2))
        for m in re.finditer(r"static const float\s+(\w+)\s*=\s*([0-9.]+)f?\s*;", text):
            cfg[m.group(1)] = float(m.group(2))
        m = re.search(r"RL_OHMS\[4\]\s*=\s*\{([^}]*)\}", text)
        if m:
            cfg["RL_OHMS"] = [float(x.strip().rstrip("f")) for x in m.group(1).split(",") if x.strip()]
    except OSError:
        pass  # fall back to the defaults above
    cfg.update(overrides)
    cfg["N_SAMPLES"] = int(cfg["MEASURE_S"] * 1000 // cfg["SAMPLE_MS"])
    return SimpleNamespace(**cfg)
