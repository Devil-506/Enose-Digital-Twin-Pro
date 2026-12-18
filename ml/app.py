import os, json, hashlib
from pathlib import Path
from contextlib import asynccontextmanager
import joblib, numpy as np, sklearn
from fastapi import FastAPI, HTTPException
from common import FEATURE_NAMES, extract_features
from db import validate_run, origin_for
from ml.research import inputs

@asynccontextmanager
async def lifespan(app):
    folder=Path(os.getenv('MODEL_DIR','artifacts'))
    meta=json.loads((folder/'metrics.json').read_text())
    path=folder/'model.joblib'
    if meta['origin']!='simulated' or meta['sklearn_version']!=sklearn.__version__ or hashlib.sha256(path.read_bytes()).hexdigest()!=meta['sha256']:
        raise RuntimeError('Incompatible model artifact; rebuild from trusted training source')
    bundle=joblib.load(path) # local trusted build artifact only
    if bundle['features']!=FEATURE_NAMES or 'fasting_model' not in bundle or 'reference' not in bundle: raise RuntimeError('Feature schema mismatch')
    app.state.bundle=bundle; app.state.meta=meta
    yield

app=FastAPI(title='E-Nose ML • simulation benchmark',version='10.0',lifespan=lifespan)
@app.get('/health')
def health(): return {'status':'ok','origin':'simulated'}
@app.get('/metrics')
def metrics(): return app.state.meta
def checked_features(run):
    try: validate_run(run)
    except (ValueError,TypeError,KeyError) as exc: raise HTTPException(422,str(exc))
    if origin_for(run.get('device'),run.get('meta',{}))!='simulated': raise HTTPException(422,'Simulation-trained model cannot classify hardware measurements')
    if any(len(c)!=300 for c in run['curves'].values()): raise HTTPException(422,'Expected 300 samples per channel at 5 Hz')
    try:
        with np.errstate(over='raise', invalid='raise', divide='raise'):
            features=extract_features(run['curves'],run['temp'],run['rh_base'],run['rh_peak'])
        if not np.isfinite([features[k] for k in FEATURE_NAMES]).all():
            raise ValueError('Non-finite derived features')
    except (FloatingPointError, OverflowError, ValueError) as exc:
        raise HTTPException(422,'Invalid derived sensor features') from exc
    return features

def fasting_estimate(run,feats):
    if not str(run.get('label','')).startswith('breath') or not run.get('meta',{}).get('breath_ok') or run.get('meta',{}).get('scenario','normal')!='normal': return None
    return round(float(np.clip(app.state.bundle['fasting_model'].predict([inputs(feats)])[0],0,16)),2)

@app.post('/fasting/batch')
def fasting_batch(runs:list[dict]):
    if not 1<=len(runs)<=24: raise HTTPException(422,'Expected 1–24 synthetic runs')
    return {'origin':'simulated','items':[{'run_id':r['run_id'],'estimate_h':fasting_estimate(r,checked_features(r))} for r in runs]}

@app.post('/predict')
def predict(run:dict):
    feats=checked_features(run); model=app.state.bundle['model']
    x=np.array([[feats[k] for k in FEATURE_NAMES]])
    p=model.predict_proba(x)[0]; order=np.argsort(p)[::-1]; classes=model.classes_
    ref=app.state.bundle['reference']; median=ref['median']; scale=ref['scale']
    distance=float(np.max(np.abs((x[0]-median)/scale))); threshold=ref['threshold']
    variants=np.repeat(x,len(FEATURE_NAMES),axis=0)
    idx=np.arange(len(FEATURE_NAMES)); variants[idx,idx]=median
    effects=p[order[0]]-model.predict_proba(variants)[:,order[0]]
    drivers=[{'feature':FEATURE_NAMES[i],'effect':float(effects[i]),'value':float(x[0,i]),'reference':float(median[i])}
        for i in np.argsort(np.abs(effects))[::-1][:8]]
    # Model score is not a clinically calibrated probability.
    return {'label':str(classes[order[0]]),'confidence':float(p[order[0]]),'scores':{str(k):float(v) for k,v in zip(classes,p)},'explanation':{'method':'median replacement','drivers':drivers},'novelty':{'distance':distance,'threshold':threshold,'flag':bool(distance>threshold),'low_score':bool(p[order[0]]<.6)},'hours_fasted':fasting_estimate(run,feats),'origin':'simulated','reliability':'simulation only','model':app.state.meta['name'],'notice':'Research simulation; not a diagnosis or clinical probability.'}
