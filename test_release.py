"""Release regression tests (no broker, browser or physical ESP32 required)."""
import io
import json
import zipfile
from pathlib import Path

import numpy as np
import pytest

import db
import session
from devicelink import valid_raw
from emulator import Device, World, load_config, run_campaign
from explain import linear_shap


def test_origin_isolation_and_invalid_curves():
    run = run_campaign({'ethanol': 1}, seed=1)[0]
    conn = db.connect(':memory:')
    db.save_run(conn, run)
    assert db.load_runs(conn).origin.tolist() == ['simulated']
    with pytest.raises(ValueError, match='Data origin mismatch'):
        db.save_run(conn, {**run, 'run_id': 'physical-1', 'meta': {'origin': 'hardware'}})
    with pytest.raises(ValueError, match='finite numeric'):
        db.save_run(conn, {**run, 'curves': {**run['curves'], 'mq3': [float('nan')]}})
    assert len(db.load_runs(conn)) == 1
    conn.close()


def test_session_restore_does_not_overwrite_or_import_model(tmp_path):
    original = tmp_path / 'sample.db'
    conn = db.connect(str(original)); conn.close()
    target = tmp_path / 'models'; target.mkdir()
    (target / 'predictor.joblib').write_bytes(b'original')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as z:
        z.writestr('session.json', json.dumps({'format': 1, 'settings': {'lang': 'fr', 'dbpath': 'bad'}}))
        z.write(original, 'data/sample.db')
        z.writestr('models/predictor.joblib', b'not a trusted model')
    settings = session.load_session(buf.getvalue(), str(tmp_path), str(target))
    assert settings['lang'] == 'fr' and Path(settings['dbpath']) != original
    assert (target / 'predictor.joblib').read_bytes() == b'original'
    assert original.exists()


def test_mqtt_telemetry_validation_and_pwm():
    cfg = load_config(); world = World(cfg, seed=1); device = Device(world, cfg, 'test')
    device.skip_warmup(); device.tick()
    raw = device.raw_payload()
    assert valid_raw(raw)
    assert raw['origin'] == 'simulated' and raw['duty'] == device.duty
    assert not valid_raw({**raw, 'rs': [0]})
    assert not valid_raw({**raw, 'ref': [0, 1, 1, 1]})
    assert not valid_raw({**raw, 'rh': float('nan')})


def test_binary_shap_shape():
    from sklearn.linear_model import LogisticRegression
    X = np.array([[0,0],[1,0],[2,1],[3,1]], dtype=float)
    model = LogisticRegression().fit(X, [0,0,1,1])
    values = linear_shap(model, X, X)
    assert values.shape == (4, 2, 2)
    np.testing.assert_allclose(values[:,0,:], -values[:,1,:])
