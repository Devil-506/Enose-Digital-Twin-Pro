"""Checks that this computer can run the platform. Prints OK / PROBLEM with a fix for each item.

    python check_setup.py
"""
import importlib
import os
import socket
import sys
import tempfile

PKGS = [("numpy", None), ("pandas", None), ("sklearn", "scikit-learn"), ("joblib", None), ("paho.mqtt", "paho-mqtt"),
        ("streamlit", None), ("altair", None), ("matplotlib", None), ("shap", "shap (optional: SHAP charts use a built-in formula without it)")]
problems = 0


def report(ok, what, fix=""):
    global problems
    print(("  OK       " if ok else "  PROBLEM  ") + what + ("" if ok else f"\n           fix: {fix}"))
    problems += 0 if ok else 1


def main():
    global problems
    problems = 0
    here = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, here)
    print("E-nose platform setup check\n")
    report(sys.version_info >= (3, 10), f"Python {sys.version.split()[0]} (3.10 or newer needed)", "install a newer Python")
    for mod, pip in PKGS:
        try:
            m = importlib.import_module(mod)
            report(True, f"{mod} {getattr(m, '__version__', '')}".strip())
        except Exception:
            if mod == "shap":
                print("  note     shap not installed (optional): `pip install shap`")
            else:
                report(False, f"{mod} is missing", f"pip install {pip or mod}")
    try:
        import streamlit
        v = tuple(int(x) for x in streamlit.__version__.split(".")[:2])
        report(v >= (1, 50), f"Streamlit version {streamlit.__version__} (1.50+ needed)", "pip install -U streamlit")
    except Exception:
        pass
    try:
        with tempfile.TemporaryDirectory() as d:
            open(os.path.join(d, "t"), "w").write("x")
        os.makedirs(os.path.join(here, "models"), exist_ok=True)
        report(os.access(os.path.join(here, "models"), os.W_OK), "can write to the models/ folder",
               "move the folder somewhere you can write (not Program Files)")
    except Exception as e:
        report(False, f"cannot write files ({e})", "check folder permissions")
    s = socket.socket()
    free = s.connect_ex(("127.0.0.1", 8501)) != 0
    s.close()
    report(True, "port 8501 is free" if free else "port 8501 is in use (another platform window is open: fine, it will use the next port)")
    try:
        from emulator import Device, World, load_config
        cfg = load_config()
        w = World(cfg, seed=1)
        d = Device(w, cfg, "check")
        d.skip_warmup()
        for _ in range(50):
            d.tick()
        report(True, "virtual device runs")
    except Exception as e:
        report(False, f"virtual device failed: {e}", "run: python test_emulator.py and read the first error")
    try:
        import db
        with tempfile.TemporaryDirectory() as d:
            c = db.connect(os.path.join(d, "t.db"))
            c.close()
        report(True, "database works")
    except Exception as e:
        report(False, f"database failed: {e}", "reinstall Python with SQLite support")
    print("\nAll good." if not problems else f"\n{problems} problem(s) found. Fix them, then run this check again.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
