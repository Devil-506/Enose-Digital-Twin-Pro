import os, json, hashlib
from pathlib import Path
from contextlib import asynccontextmanager
import joblib, numpy as np, sklearn
from fastapi import FastAPI, HTTPException
from common import FEATURE_NAMES, extract_features
from db import validate_run, origin_for

@asynccontextmanager
async def lifespan(app):
    folder=Path(os.getenv('MODEL_DIR','artifacts'))
    meta=json.loads((folder/'metrics.json').read_text())
    path=folder/'model.joblib'
    if meta['origin']!='simulated' or meta['sklearn_version']!=sklearn.__version__ or hashlib.sha256(path.read_bytes()).hexdigest()!=meta['sha256']:
        raise RuntimeError('Incompatible model artifact; rebuild from trusted training source')
    bundle=joblib.load(path) # local trusted build artifact only
    if bundle['features']!=FEATURE_NAMES: raise RuntimeError('Feature schema mismatch')
    app.state.bundle=bundle; app.state.meta=meta
    yield

app=FastAPI(title='E-Nose ML • simulation benchmark',version='10.0',lifespan=lifespan)
@app.get('/health')
def health(): return {'status':'ok','origin':'simulated'}
@app.get('/metrics')
def metrics(): return app.state.meta
@app.post('/predict')
def predict(run:dict):
    try: validate_run(run)
    except (ValueError,TypeError,KeyError) as exc: raise HTTPException(422,str(exc))
    if origin_for(run.get('device'),run.get('meta',{}))!='simulated': raise HTTPException(422,'Simulation-trained model cannot classify hardware measurements')
    if any(len(c)!=300 for c in run['curves'].values()): raise HTTPException(422,'Expected 300 samples per channel at 5 Hz')
    feats=extract_features(run['curves'],run['temp'],run['rh_base'],run['rh_peak']); model=app.state.bundle['model']
    x=np.array([[feats[k] for k in FEATURE_NAMES]])
    p=model.predict_proba(x)[0]; order=np.argsort(p)[::-1]; classes=model.classes_
    # Model score is not a clinically calibrated probability.
    return {'label':str(classes[order[0]]),'confidence':float(p[order[0]]),'scores':{str(k):float(v) for k,v in zip(classes,p)},'origin':'simulated','reliability':'simulation only','model':app.state.meta['name'],'notice':'Research simulation; not a diagnosis or clinical probability.'}
