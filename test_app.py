"""Whole-app test: every tab, every language, every theme. Run: python -m pytest test_app.py -q
Set ENOSE_I18N_LOG=file to collect texts that have no translation."""
import os
import sys
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import db
from emulator import run_campaign
from emulator.campaign import run_timeline

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))


@pytest.fixture(scope="module")
def dbfile(tmp_path_factory):
    p = tmp_path_factory.mktemp("app") / "app.db"
    conn = db.connect(str(p))
    runs = run_timeline(8, 8, seed=1) + run_campaign(
        {"clean": 10, "ethanol": 10, "breath_fed": 16, "breath_fasted": 16}, seed=2, n_subjects=8, n_days=6,
        confounder_rate=0.3)
    for r in runs:
        db.save_run(conn, r)
    conn.close()
    return str(p)


def open_app(dbfile, lang="en", theme="light"):
    at = AppTest.from_file(str(HERE / "bench.py"), default_timeout=300)
    at.query_params["lang"], at.query_params["theme"] = lang, theme
    at.run()
    at.session_state["dbpath"] = dbfile
    at.run()
    return at


def press(at, label):
    for b in at.button:
        if b.label == label:
            b.click().run()
            return True
    return False


def clean(at):
    assert not at.exception, [e.value for e in at.exception]


@pytest.mark.parametrize("lang", ["en", "fr", "ar"])
@pytest.mark.parametrize("theme", ["light", "dark", "beige"])
def test_every_tab_renders(dbfile, lang, theme):
    at = open_app(dbfile, lang, theme)
    clean(at)
    assert len(at.tabs) == 5


@pytest.mark.parametrize("lang", ["en", "fr", "ar"])
def test_full_walkthrough(dbfile, lang):
    from i18n import tr, set_lang
    at = open_app(dbfile, lang)
    set_lang(lang)
    for label in ("Train", "Run stress tests", "Compare models", "Test extra features", "Compute pathway scores",
                  "Scan the database for problem runs", "Train a quick predictor now (about 10 s)",
                  "Run the repeatability test (about 10 s)", "Test the sensors one by one",
                  "Check drift and retraining", "Tune to the runs in this database", "Apply to the bench"):
        press(at, tr(label))
        clean(at)
    for sc in ("Healthy fed (1h)", "Fasted ketosis (14h)", "Mouthwash confounder", "Hydrogen leak", "Cut sensor wire", "Reset normal"):
        press(at, tr(sc))
        clean(at)
    assert not at.error
