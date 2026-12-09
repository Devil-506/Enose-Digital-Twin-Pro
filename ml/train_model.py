"""Reproducible simulation-only benchmark; never represents clinical validation."""
import argparse, json, pathlib, hashlib
import joblib, numpy as np, pandas as pd, sklearn
from sklearn.metrics import balanced_accuracy_score, confusion_matrix
from common import FEATURE_NAMES, extract_features
from emulator.campaign import run_campaign
from train import evaluate

CLASSES = ['clean','ethanol','acetone','ammonia','breath_fed','breath_fasted']

def dataset(seed, n):
    runs=run_campaign({label:n for label in CLASSES}, seed=seed, n_subjects=12, n_days=6, device_id=f'emu-{seed}')
    return pd.DataFrame([{**extract_features(r['curves'],r['temp'],r['rh_base'],r['rh_peak']), 'label':r['label'], 'subject':f'{seed}-{r["subject"]}', 'origin':'simulated'} for r in runs])

def train(out, n=24):
    out=pathlib.Path(out); out.mkdir(parents=True, exist_ok=True)
    dev=dataset(47,n); holdout=dataset(883,max(6,n//3))
    result=evaluate(dev,5); bundle=result['bundle']; model=bundle['model']
    pred=model.predict(holdout[FEATURE_NAMES].to_numpy()); labels=result['labels']
    meta={'schema_version':1,'origin':'simulated','purpose':'research demonstration only','name':result['best']['name'], 'classes':labels,'features':FEATURE_NAMES,'training_runs':len(dev),'training_subjects':result['n_subjects'],'holdout_runs':len(holdout),'holdout_subjects':holdout.subject.nunique(),'grouped_folds':result['folds'],'grouped_cv_balanced_accuracy':result['best']['score'],'holdout_balanced_accuracy':float(balanced_accuracy_score(holdout.label,pred)),'holdout_confusion':confusion_matrix(holdout.label,pred,labels=labels).tolist(),'candidates':[{'name':r['name'],'grouped_cv_balanced_accuracy':r['score']} for r in result['results']], 'sklearn_version':sklearn.__version__,'seeds':[47,883]}
    joblib.dump(bundle,out/'model.joblib'); meta['sha256']=hashlib.sha256((out/'model.joblib').read_bytes()).hexdigest()
    (out/'metrics.json').write_text(json.dumps(meta,indent=2)); print(json.dumps(meta,indent=2)); return meta

if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('--out',default='artifacts'); ap.add_argument('--runs-per-class',type=int,default=24); args=ap.parse_args(); train(args.out,args.runs_per_class)
