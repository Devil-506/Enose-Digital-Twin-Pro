# E-Nose Digital Twin

[← Portfolio biomédical / Biomedical engineering portfolio](https://github.com/Devil-506/ai_chatbot_frontend/blob/main/PORTFOLIO.md)

A virtual electronic nose for studying how a sensor chamber responds to different samples. The browser console follows a run from simulated ESP32 telemetry through feature extraction and classification. No physical device is required.

[Simulation results](docs/simulation-benchmark.json) · [Firmware](firmware/) · [Emulator](emulator/) · [Training pipeline](ml/train_model.py) · [Service tests](tests/test_services.py)

## Where did the model make mistakes?

[Explore the six simulated classes](https://ai-chatbot-frontend-bay.vercel.app/labs/capteurs.html) or run `python docs/inspect_errors.py` to verify the reported balanced accuracy and obtain precision and recall per class. Two of eight simulated fasted samples were classified as fed. That reduces recall for the fasted class to 75%, even though the overall balanced accuracy exceeds 95%.

## What the experiment shows

A logistic regression model trained on **144 simulated runs** from 12 synthetic subjects. Model selection used five-fold cross-validation grouped by subject. On 48 additional runs from 12 different synthetic subjects, balanced accuracy was **95.8%** across six sample classes.

Both groups come from the same simulator. The experiment tests whether the model distinguishes simulated patterns under those assumptions. It provides no evidence of diagnostic accuracy, gas safety or real sensor performance. The inference service rejects hardware measurements.

## Try a virtual run

Start Docker with Compose and run the following from the repository root.

```sh
docker compose up --build -d
```

1. Open [the local console](http://localhost:8080) after the services finish starting.
2. In **Acquisition**, select acetone. When the instrument is ready, start a run.
3. Watch the chamber in **Digital Twin**. Compare the sensor curves and inspect the prediction in **AI Validation**.

Run `docker compose logs -f` for startup diagnostics. Stop with `docker compose down` to keep the local data volume.

## How the system works

```mermaid
flowchart LR
    UI[Browser and Nginx] --> API[FastAPI]
    API --> Twin[Virtual chamber and firmware]
    API --> DB[(SQLite)]
    API -->|Simulated runs| ML[ML service]
    Hardware[Optional MQTT telemetry] -->|Read only| API
```

The [backend](backend/app.py) scopes the virtual device, campaigns and archives to an anonymous browser session. Up to 16 labs can be active. Idle runtime expires after 15 minutes. Archives are limited to 240 records per session and 6,000 per instance. Session isolation is separate from authentication. Keep the demo local and use synthetic data.

## Reproduce the model check

Use Python 3.12 in a fresh virtual environment. The training command writes local artifacts that the service tests load.

```sh
python -m pip install -r ml/requirements.txt pytest httpx
python -m ml.train_model --out artifacts
python -m pytest tests/test_services.py -q
```

See the [web stack and version history](docs/V10.md), [standalone Streamlit workbench](docs/WORKBENCH.md) and [browser integration checks](tests/smoke_web.py) for more detail.
