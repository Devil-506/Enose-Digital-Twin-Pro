from pathlib import Path
from fastapi.testclient import TestClient
from emulator.campaign import run_campaign
from ml.app import app
import pytest

@pytest.fixture(scope='module')
def run(): return run_campaign({'acetone':1},seed=982)[0]

def test_model_contract(run):
    with TestClient(app) as client:
        assert client.get('/health').status_code==200
        m=client.get('/metrics').json(); assert m['origin']=='simulated' and m['holdout_runs']>0
        assert 0<=m['holdout_balanced_accuracy']<=1
        assert m['research']['origin']=='simulated' and m['research']['regression']['holdout_runs']>0
        assert len(m['projection']['points'])==m['training_runs']+m['holdout_runs']
        res=client.post('/predict',json=run); assert res.status_code==200,res.text
        p=res.json(); assert p['label'] in m['classes']; assert abs(sum(p['scores'].values())-1)<1e-6
        hardware={**run,'meta':{'origin':'hardware'}}; assert client.post('/predict',json=hardware).status_code==422
        assert client.post('/fasting/batch',json=[hardware]).status_code==422
        malformed={**run,'curves':{}}; assert client.post('/predict',json=malformed).status_code==422

def test_invalid_sensor_features(run):
    from copy import deepcopy
    with TestClient(app) as client:
        malformed=deepcopy(run)
        first=next(iter(malformed['curves']))
        malformed['curves'][first][0]=True
        assert client.post('/predict',json=malformed).status_code==422
        malformed=deepcopy(run)
        malformed['rh_base']=False
        assert client.post('/predict',json=malformed).status_code==422
        malformed=deepcopy(run)
        malformed['curves'][first]=[1e308]*300
        assert client.post('/predict',json=malformed).status_code==422

def test_virtual_and_storage(tmp_path,run,monkeypatch):
    import backend.app as b
    monkeypatch.setattr(b,'DATA',tmp_path); monkeypatch.delenv('MQTT_HOST',raising=False)
    with TestClient(b.app) as client:
        assert client.get('/api/health').json()['status']=='ok'
        assert client.get('/api/twin/state?mode=hardware').status_code==503
        s=client.get('/api/state').json(); assert s['twin']['mode']=='virtual'
        assert client.post('/api/command',json={'action':'speed','speed':99}).status_code==422
        assert client.post('/api/command',json={'action':'invalid'}).status_code==422
        assert 'syncTwin' in client.get('/api/twin').text
        b.store(run,'simulated',client.cookies.get(b.SESSION_COOKIE)); assert (tmp_path/'simulated.db').exists()
        assert client.get('/api/archive').json()['total']==1
        assert client.get('/api/archive/export').json()['count']==1
        client.cookies.clear(); assert client.get('/api/archive').json()['total']==0
        assert client.get('/api/archive/'+run['run_id']).status_code==404
        b.store({**run,'meta':{'origin':'hardware'}},'hardware'); assert (tmp_path/'hardware.db').exists()
