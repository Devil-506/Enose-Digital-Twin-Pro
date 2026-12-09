# Demonstration release — v9 hardening

## Scope
This release preserves the original five-workspace Streamlit app, ESP32 firmware, simulator, model pipeline, translations and study tools. It focuses on reliable operation and defensible demonstration results rather than replacing the existing architecture.

### Changes
- Fixed queued virtual controls inside Streamlit fragment reruns and stopped unconditional one-second rendering when idle.
- Added actual commanded pump PWM and elapsed-state fields to MQTT telemetry, stale-data detection, malformed-message checks, and separate virtual and hardware controls.
- Separated simulated, hardware and unknown-origin measurements in SQLite. A simulation running real firmware against a mock chamber is still tagged as simulated.
- Disabled silent application of a synthetic demo model to hardware telemetry; show model training origin. Models train from the current dataset rather than deserializing bundled pickle files. Fixed the binary classifier SHAP output shape.
- Session import validates the archive/database, restores to a new file, and ignores untrusted model files. Existing databases are not overwritten by import.
- Added one-click Windows and Unix launchers with dependency/setup checks, dependency ranges, clean Git ignore rules and GitHub Actions for Python tests, desktop firmware simulation and actual PlatformIO build.
- Kept original user interfaces in English, French and Arabic; added translations for new static labels.

### Verification and limitations
- Python source syntax checked; generated digital-twin JavaScript passed `node --check`.
- Updated C++ firmware compiled against mock Arduino libraries and completed 12/12 test runs, with 0 breath-quality flag mismatches. All 12 runs imported into SQLite as simulated data.
- Streamlit and Paho MQTT are unavailable in the build environment; package installation could not retrieve them. Full browser/AppTest, live MQTT integration, Windows launch and physical ESP32 operation require local or CI validation. PlatformIO was unavailable; the actual ESP32 cross-build is included in CI but has not been executed here.
- Model estimates, sensor responses, hazard demonstrations and performance results are experimental. The host tests do not validate real sensors, physiology, clinical outcomes or electrical safety.
- Local deployment only by default. Authentication, per-user data isolation and broker TLS/authentication are not implemented by this release. Do not publish the app directly to the open internet or process identifiable patient data.
