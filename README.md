# E-Nose Digital Twin v10

**Three-service engineering edition:** responsive web frontend, FastAPI backend, dedicated ML Docker service, firmware-matched digital twin.

**Start:** `docker compose up --build -d` → http://localhost:8080

[Deployment, architecture, validation and GitHub Actions guide](docs/V10.md) · [Simulation benchmark](docs/simulation-benchmark.json)

> Simulation-only research model. No clinical claims. Shared virtual bench; hardware read-only.

---

## Original v9 workbench documentation (preserved)

# E-Nose | Digital Twin — demonstration release

Electronic-nose research platform: ESP32 + MQ-135/MQ-3/MQ-8/MQ-138, BME280, ADS1115, MQTT, SQLite, machine learning and a five-workspace Streamlit digital twin. **Research use only. No diagnosis, no validated gas-safety or clinical measurements.**

## Start tomorrow's demonstration

1. Extract the ZIP; open the folder containing `bench.py`. Use Python 3.11 or 3.12 (recommended).
2. Windows: double-click `start_bench.bat`. Linux/macOS: `bash start_bench.sh`. First start requires Internet to install dependencies. The local app opens on `http://localhost:8501` (or the next free port).
3. Leave `emulator.db` selected. Open **Digital Twin**, choose **Healthy fed (1h)** then **Fasted ketosis (14h)**. The first prediction trains a synthetic demo model in memory; no hardware or broker is needed.
4. Choose **Mouthwash confounder**, **Hydrogen leak**, **Cut sensor wire**, then **Reset normal**. Present these as simulations, not real exposure or clinical results.
5. **Cohort & Data** → **Run the timeline study**. **AI Validation** → **Train**, then review subject-grouped scores, the confusion matrix, and the report. The first install and training can take time: launch and verify before the presentation.

Manual Windows setup (PowerShell or CMD):

```bat
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe check_setup.py
.venv\Scripts\python.exe -m streamlit run bench.py --server.address 127.0.0.1
```

## Data integrity and model safety

- New measurements carry `origin=simulated` or `origin=hardware`. Legacy runs without a reliable source are marked unknown. Use separate databases; the write path rejects mixing sources. A host-compiled firmware simulation is still simulated data.
- Hardware Link reports actual commanded PWM and elapsed state time from the updated firmware, and flags stale MQTT packets. Physical pump speed is not independently measured. Older firmware without these fields uses a state-derived approximation.
- Train on the selected hardware database before showing hardware model predictions. The synthetic demo model is not silently applied to physical telemetry. All probability estimates remain experimental.
- Session archives restore data into a new SQLite file; uploaded joblib/pickle model files are deliberately ignored. Retrain after import. Do not load arbitrary model files.
- The app is intended for local/trusted use. Do not expose it directly to the Internet: it has no user authentication, and local data paths and MQTT settings are configurable. Use a trusted broker, configure its authentication/TLS before any non-local use, and use anonymous subject codes.

## GitHub-ready layout

Upload the contents of this folder (including `.github` and `.gitignore`), not the surrounding directory. The CI workflow checks the Python suite, host firmware and PlatformIO compilation. Generated databases, cached Python files, binaries and joblib model files are excluded. The optional `shap` library can be installed separately; exact linear explanations have a built-in fallback.

```bash
python -m pip install -r requirements-dev.txt
python -m pytest test_emulator.py test_release.py test_app.py -q
bash firmware/host_test/run_host_test.sh 2
```

See `RELEASE_NOTES.md` for the verification scope. The original project history follows below; its older claims, test counts and deployment instructions are historical, not current verification.

---

# E-nose laptop side (works before the hardware arrives)

Research prototype. Not a medical device, no diagnosis.

## Setup
    pip install -r requirements.txt
    # for the real device later: install Mosquitto (https://mosquitto.org) and start it

## Try it with simulated data (no hardware, no broker)
    python simulator.py --db enose.db --runs-per-class 40
    python train.py --db enose.db --classes clean ethanol acetone ammonia
    python train.py --db enose.db --classes breath_fed breath_fasted
    streamlit run dashboard.py -- --db enose.db

The simulated scores are optimistic by design: the fake data is cleaner than real MOX sensors.
Real accuracy will be lower. Only report numbers from real, grouped cross-validated data.

## With MQTT (same path the real ESP32 will use)
    python collector.py --broker localhost --db enose.db      # terminal 1
    python simulator.py --mqtt localhost --runs-per-class 5   # terminal 2

## Run message format (topic `enose/<device_id>/run`, JSON)
    {
      "run_id": "S1-2026-11-20-fasted-3",   unique per run
      "ts": 1766000000.0,                   unix time
      "device": "enose01",
      "subject": "S1",                      anonymous code only
      "day": "2026-11-20",
      "label": "breath_fasted",             or "unlabeled"
      "temp": 27.1, "rh_base": 45.0, "rh_peak": 82.0,
      "curves": {"mq135": [Rs/R0 ...], "mq3": [...], "mq8": [...], "mq138": [...]}
    }
Curves start when the breath pump starts and run 60 s at 5 samples/s (300 values each).

Note: features are computed on the laptop (common.py) from the raw curves.
The firmware only needs to send curves, so no feature code is needed on the ESP32 yet.

## Files
- common.py    sensor list, constants, feature extraction (24 features)
- db.py        SQLite storage
- simulator.py fake sensor runs (6 classes, subject and day variation, drift)
- collector.py MQTT subscriber that stores runs
- train.py     grouped cross-validation, saves best model
- dashboard.py Streamlit view of runs, curves and predictions

## Firmware (firmware/ folder, PlatformIO)
Wiring: firmware/WIRING.md. Edit firmware/include/config.h (Wi-Fi, laptop IP, RL values) first.

    cd firmware
    pio run -e sensor_test -t upload && pio device monitor   # step 1: check sensors, 24 h burn-in
    pio run -e enose -t upload                               # step 2: full cycle + MQTT

Start a labelled run from the laptop (or press the button on the device):

    python send_cmd.py start --subject S1 --label breath_fasted

Status: the firmware was written to match the spec but has NOT been compiled or run on hardware yet.
Expect small fixes on first build (library versions, pin numbers, load resistor values).

## Extra tools
- burnin_analysis.py   drift and noise report (+ plot) from a sensor_test log: `python burnin_analysis.py burnin.csv --png burnin.png`
- serial_to_db.py      import `RUN:` lines from a serial log when MQTT was unavailable
- send_cmd.py          start/abort/purge the device with labels over MQTT
- session_log_template.csv   one row per run: fasting time, meals, coffee, etc.

The lab procedure (stage A gases, stage B volunteers) is section 9 of the specification document.

## Hardware-in-the-loop test (no ESP32 needed)
`firmware/host_test/` compiles the real `firmware/src/main.cpp` on your PC against mock Arduino
libraries and a simulated chamber, pumps, MQ sensors and humidity, then drives it with MQTT-style
`start` commands exactly like `send_cmd.py` does.

    cd firmware/host_test && ./run_host_test.sh 14          # needs g++ and git; ~20 s
    cd ../.. && python serial_to_db.py firmware/host_test/hostrun.log --db hw.db
    python train.py --db hw.db --classes clean ethanol acetone ammonia

What it proved (84 runs): every run completes and publishes, an 8.6 KB message fits the 16 KB MQTT
buffer (the library default of 256 bytes would drop every run), `breath_ok` matched the truth in all
runs, and the real Python pipeline (import, features, training, dashboard) works on the firmware's output.
What it cannot prove: that your real sensors, wiring, library versions and pumps behave like the model.

Notes from the test:
- Stage A headspace runs get `breath_ok=false` (little humidity rise). That is expected: do not filter on it in stage A.
- With the default dose (8 s, PWM 180) the chamber only reaches ~84% and the sensors are still rising when the pump stops.
  Peak features therefore depend on the dose: tune `PUMP_DOSE_DUTY`/`DOSE_S` once, then never change them mid-study.
- A real 5 V rail of 4.97 V (firmware assumes 5.0) made no visible difference, because everything uses Rs/R0 ratios.

## Virtual lab bench (a working platform with no hardware)
    streamlit run bench.py

A web app where the firmware logic runs against a simulated device. Tabs:
- **Bench**: choose what the device sniffs (clean air, ethanol, acetone, ammonia, fed/fasted breath, or a custom gas),
  set concentration, room humidity and temperature, then press Start run (or Full run now). Live charts, OLED text,
  pump status, serial log, the 24 features of the last run and a model prediction.
- **Break things** (sidebar): dead sensor, wrong load resistor, wrong 5 V rail, weak pump, noise, drift. These are the
  faults you will meet on the real device.
- **Campaign**: collects whole datasets (Stage A gases, Stage B breath) in seconds, with different subjects, days,
  humidity and drift.
- **Data / Train and predict**: browse runs, download CSV, train the three models with subject-grouped
  cross-validation, see the confusion matrix.

Data goes to `emulator.db` (separate from your real `enose.db`).

Virtual device on MQTT (acts like the ESP32 for collector.py, send_cmd.py and the dashboard):

    python collector.py --broker localhost --db enose.db
    python -m emulator.mqtt_device --broker localhost --skip-warmup --speed 30
    python send_cmd.py start --subject S1 --label ethanol

Tests: `python test_emulator.py` (31 checks).

How far to trust it: `emulator/device.py` is a line-by-line Python twin of `firmware/src/main.cpp` and reads the same
`config.h`. Against the compiled C++ firmware (360 runs) the class averages of the sensor responses agreed within 7%.
The simulated chemistry is a plausible model, not real sensors: emulated accuracy is not a project result.
If you change the firmware logic, change `emulator/device.py` too and re-run the tests.

## Platform upgrade (v2)
**One-click start:** double-click `start_bench.bat` (Windows) or run `./start_bench.sh` (Linux/macOS). The first start
creates a private Python environment and installs everything; later starts take seconds. (The Linux script was tested
from a clean copy; the Windows one could not be tested here.)

New in the bench (`streamlit run bench.py`), tabs: Bench, Campaign, Data and explore, Models, Pathways, Device link, Help.
- **Confounders:** mouthwash (ethanol) or acetone traces on the breath, in the sidebar and as a share of runs in a campaign.
- **Fasting hours:** source `breath_hours` makes the breath's acetone-like response grow with hours since the last meal.
- **Explore:** class fingerprint heatmap and a PCA scatter you can colour by label, subject, day or confounder.
- **Stress tests (Models tab):** (1) split by subject vs random split, (2) train on early days / test on later days,
  (3) train without confounders / test with mouthwash. Plain-language explanation of each result.
- **Pathways:** ketone score = hours fasted predicted from log sensor ratios (cross-validated by subject), plus
  clearly marked unvalidated fermentation and nitrogen indices (specification section 6).
- **Device link:** connect to the real ESP32 (or the virtual MQTT device), start labelled runs, save incoming runs.
  Set the sidebar database to `enose.db` and every tab then works on your real data.
- **Results summary:** one-click Markdown download of dataset counts, model scores, confusion matrix and stress tests.
- `attach_labels.py session_log.csv --db enose.db` copies your lab notes (hours_fasted, confounder, coffee, ...) onto runs.
- **Safety fix:** run ids can no longer overwrite each other. Identical re-sent runs are de-duplicated; a different run that
  collides on id is kept as `<id>-dup2`. (Before this, two campaigns could silently overwrite each other's runs.)
- `python test_emulator.py` now runs 20 checks.

## Platform upgrade (v3): alerts, predictions, friendly names
- **Friendly sensor names everywhere:** Air quality / ammonia (MQ-135), Alcohol (MQ-3), Hydrogen (MQ-8), Acetone / VOC (MQ-138),
  and the 24 features read like "Alcohol: peak response". Defined once in `common.py` (`SENSOR_INFO`, `sensor_label`, `pretty_feature`).
- **Alerts** (`alerts.py`, shown as a banner on the Bench tab, toasts for dangers, and a new **Alerts** tab with event log,
  editable thresholds and a catalog):
  - *Live* (once per second): sensor with no valid signal (cut wire/short), flat line, noise, drift, saturation, gas high or rising fast
    while the chamber should be idle (leak, solvent, hydrogen), clean-air reference moved, humidity, temperature, purge not settling.
  - *Per run*: no breath detected, no sensor reacted, dead/saturated sensor, baseline moved, slow recovery, "clean" run that reacted.
  - *From the model*: unusual run, possible mouthwash/acetone on the breath, model unsure.
  - Sidebar **Danger scenarios**: alcohol spill, hydrogen leak, ammonia, cut wire, frozen sensor, noisy power, drift, wet chamber.
  - **Scan the database** (Alerts tab) lists runs that should be excluded before training.
  - Advisory only: MQ sensors are uncalibrated, levels are relative responses, not ppm. Not a gas-safety device.
- **Predictions** (`predictor.py`, trained by the Train button, saved to `models/predictor.joblib`): sample type with probabilities,
  hours since last meal with an error band (needs runs with hours_fasted), chance of alcohol/acetone contamination (needs runs with and
  without a confounder), anomaly check against the predicted class, a high/medium/low reliability rating and the features behind the answer.
  Also in Data and explore ("Inspect one run") and in the Device link tab for every incoming run.
- **Live stream from the device:** firmware publishes `enose/<id>/raw` once per second (resistances, clean-air reference, voltages,
  temperature, humidity). The Device link tab runs the same alert monitor on it. The virtual device
  (`python -m emulator.mqtt_device`) sends it too and accepts fault flags: `--leak 0.9 --source hydrogen`, `--dead-sensor 1`, `--noise 8`, `--drift 6`.
- Physics fix: a very strong sample could drive the simulated resistance negative; response is now capped at 0.95 (also in the C++ test world).
- Tests: `python test_emulator.py` now runs 41 checks (each alert, clearing, predictor, names, raw payload).
- Not yet compiled for the real ESP32: the new `publishRaw()` in `main.cpp` passes the host-side build only.

## Platform upgrade (v4): demo, profiles, timelines, report
- **Demo tab (first tab):** a guided six-step story: fed breath, 14 h fast, mouthwash fools the sample, hydrogen leak, cut wire, back to normal.
  "Prepare the demo model" trains a small predictor in about 10 s the first time.
- **Patient profiles** (Campaign preset "Patient profiles"): `breath_healthy`, `breath_ketosis`, `breath_fermentation`, `breath_infection_like`.
  Hypothetical signatures that overlap on purpose. They are modelling assumptions, not physiology.
- **Multi-day timelines** (Campaign, "Multi-day timelines"): each subject measured 08:00, 10:00 and 15:00 for several days, with meals, skipped
  breakfasts, coffee, mouthwash and a personal metabolic offset. Hours since the last meal is computed from the schedule.
- **Subjects tab:** one person over time: true vs predicted hours, morning score by day, indices, alerts per run, printable summary.
- **Alerts:** acknowledge/mute, CSV export of the event log, and an **alert performance test** (false alarms in simulated clean hours and
  detection delay for every scenario; `emulator/selftest.py`). Last result: 0 false alarms in 12 hours, all 8 scenarios detected.
- **One-click report** (Models tab): printable HTML or Markdown with dataset, smell signatures, model scores, stress tests, ketone score,
  predictor, alert performance and limitations (`report.py`). Models tab also shows which features drive each class.
- Tests: 37 checks. Not done: French interface, save/load of whole sessions, calibrated probabilities, Windows launcher test.

## Language and colours (v5)
- Top of the sidebar: **Language / Langue** (English, Français) and **Theme** (Light, Dark, Beige). The choice is kept in the page address
  (`?lang=fr&theme=beige`), so a reload or a bookmark keeps it.
- French covers all screens, alerts, predictions, the demo, the help and the generated alert texts. Technical identifiers (source names such as
  `breath_fasted`, file names, the OLED text of the virtual device) stay in English. The downloadable report stays in English.
- To add a language, add a dictionary like `i18n_fr.py` (key = English text, `{}` = a value). Set `ENOSE_I18N_LOG=gaps.txt` before
  `streamlit run bench.py` to log every text that has no translation yet. Arabic would also need right-to-left layout.
- The Dark and Beige themes are applied with CSS on top of Streamlit's light theme (`.streamlit/config.toml`), so charts follow too.
- Tests: 41 checks (includes: every alert message has a French version, placeholders match).

## Platform upgrade (v6): explanations, Arabic, and research tools
**Explanations (every result now says what it means in plain words)**
- **SHAP.** The Bench tab has an "Explain this prediction (SHAP)" panel under every prediction: a bar chart of how much each of the 24 measurement features pushed the
  model towards its answer (red) or away from it (blue), a plain sentence ("The model chose breath_fed mainly because ..."), and the same for the
  fasting-hours estimate (hours added or removed). Both models are linear, so the SHAP values are exact (`shap.LinearExplainer` when the package is installed, the
  closed-form formula otherwise; a test checks that both agree and that the contributions add up to the model's own score).
  SHAP explains **what the model does**, not why a body behaves that way.
- **Models tab:** a blue reading under the model scores, confusion matrix, each stress test, the ketone fit and the calibration chart; a global SHAP chart
  (which features each class relies on).
- **Calibration:** is "90% sure" right 90% of the time? Out-of-fold, grouped by subject (ECE before/after). The calibrated probabilities are used only if they help.

**New research tools**
- **Personal baseline:** a person's own post-meal runs are subtracted, so each prediction is relative to their own normal (sidebar switch; Pathways tab shows the test, Subjects tab
  shows generic vs personal error). On the emulated timelines the error went from about 2.4 h to 1.4 h.
- **Compare all models on every stress test**, **Do richer features help?** (basic 24 vs extra shape/ratio/humidity-corrected features, table + reading),
  **Sample-size planner** (accuracy and its spread against number of subjects, with bands; takes a few minutes).
- **Sensor ageing and poisoning** scenarios and sliders, with a new alert "Sensor weaker than expected".
- **Compare two runs** (Data tab): overlaid curves, difference, side-by-side predictions, features that differ most.
- **Notes** on the Bench are saved with each run and appear in the report; **auto-backup** of the database after each campaign (`backups/`, the last 5 are kept).
- **Save / load a whole session** (sidebar): data, trained models, settings and alert log in one .zip.
- **Auto-play demo** (Demo tab) runs the six steps by itself, about one minute. **One-page poster** (Models tab) as printable HTML.
- **Windows/Linux launcher self-check** (`check_setup.py`, called by `start_bench.*`): Python version, packages, write access, free port.

**Languages:** English, Français and العربية (right-to-left layout). `i18n_fr.py`, `i18n_ar.py` (key = English text); the sentence templates of the explanations are in
`i18n_new.py`. The downloadable report and poster stay in English.

**Tests:** `python -m pytest test_emulator.py test_app.py`. `test_app.py` opens the whole app in every language and theme and clicks through the tabs. Texts shown to the user
are scanned statically so a missing French or Arabic translation fails a test.

**Honest limits.** All numbers still come from the emulator. SHAP, calibration and the planner describe the software, not real sensors; MQ sensors stay uncalibrated and
cross-sensitive; alerts are advisory; nothing here is a diagnosis. The progress report was not updated (left for later).

## Platform upgrade (v7): study tools
New tab **Study tools** (`study_tools.py`, `schedule.py`; English, French, Arabic):
- **Success criteria scorecard:** repeatability under 10 % (same sample measured many times; on the emulator only electronic noise is left, so this is the best case) and at least 75 % balanced
  accuracy for fed vs fasted breath, validated by subject. Pass / fail / not measured. On real runs the same table is the project result.
- **Sensor ablation:** accuracy with each sensor removed and each sensor alone (gas identification and fed vs fasted). On the emulated data the MQ-138 matters most (fed vs fasted 0.96 to 0.84 without it).
- **Hours band you can trust:** the fasting-hours band is now a 90 % interval (90th percentile of out-of-subject errors, not the mean error). The tab checks on new people that it covers about what it promises
  (about 86 % in simulation).
- **Drift monitor and retraining test:** clean-air runs of each day compared with the first day (flag when far off); never-retrained vs daily-retrained accuracy on later days.
- **Tune the simulator to real runs:** adjusts the simulated sensitivity of each sensor until simulated peaks match the real runs in the database, then "Apply to the bench". Only sensitivity is tuned
  (not noise, timing or drift), so compare curves by eye. A test recovers known scales within 25 %.
- **Volunteer sessions:** randomised balanced schedule (equal normal and skipped-breakfast days per person, limited people in the room), printable session log (columns match `attach_labels.py`), and a
  **DRAFT** information sheet and consent form in English, French and Arabic. The drafts must be approved by the supervisor and the ethics committee before any volunteer is asked to sign.
- Results of these tools are added to the downloadable report.
- Tests: 70 (`python -m pytest test_emulator.py test_app.py`).
- Sharing the bench with your supervisor without installing anything: push the folder to a GitHub repository and deploy it on Streamlit Community Cloud (main file `bench.py`); the data are emulated, so nothing private is shared.
  Not done from here (no network access from the build environment).

## Platform upgrade (v8): Integrated Digital Twin & streamlined UX
- **Interactive Digital Twin (`digital_twin.py`):** real-time animated hardware & fluidics replica of the ESP32 unit (mouthpiece intake, one-way valve, PWM pumps P1/P2 with spinning impellers and animated VOC particle flow, sealed sensing chamber, 4 MOX sensor nodes with live heater glow/resistance/response rings, BME280 climate sensor, ADS1115 ADC, ESP32 DevKit V1, and glowing SSD1306 OLED mirror). Includes clickable component inspection, a **Metabolic Breath Twin** view (fasting/ketosis gauge + confounder risk), and a **Diagnostics & Health** subsystem residual view.
- **Dual-Mode Twin Synchronization:** drives from the virtual physics engine (`emulator/world.py` + `emulator/device.py`) or mirrors live hardware telemetry when connected via MQTT (`Hardware Link` tab).
- **Streamlined 5-tab layout (`bench.py`):** consolidated 11 scattered tabs and ~28 exposed sidebar controls into 5 focused workspaces (**Digital Twin**, **Cohort & Data**, **Metabolic Twin**, **AI Validation**, **Hardware Link**) with 1-click presentation scenarios and collapsible advanced engineering tools.
