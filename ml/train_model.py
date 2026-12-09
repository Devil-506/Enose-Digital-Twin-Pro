"""Reproducible simulation-only benchmark; never represents clinical validation."""
import argparse, json, pathlib, hashlib
import joblib, numpy as np, pandas as pd, sklearn
from sklearn.metrics import balanced_accuracy_score, confusion_matrix
from common import FEATURE_NAMES, extract_features
from emulator.campaign import run_campaign
from train import evaluate
from ml.research import research, frame
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA

CLASSES = ['clean','ethanol','acetone','ammonia','breath_fed','breath_fasted']

def dataset(seed, n):
    runs=run_campaign({label:n for label in CLASSES}, seed=seed, n_subjects=12, n_days=6, device_id=f'emu-{seed}')
    return frame(runs,str(seed))

def train(out, n=24):
    out=pathlib.Path(out); out.mkdir(parents=True, exist_ok=True)
    dev=dataset(47,n); holdout=dataset(883,max(6,n//3))
    result=evaluate(dev,5); bundle=result['bundle']; model=bundle['model']
    pred=model.predict(holdout[FEATURE_NAMES].to_numpy()); labels=result['labels']
    meta={'schema_version':1,'origin':'simulated','purpose':'research demonstration only','name':result['best']['name'], 'classes':labels,'features':FEATURE_NAMES,'training_runs':len(dev),'training_subjects':result['n_subjects'],'holdout_runs':len(holdout),'holdout_subjects':holdout.subject.nunique(),'grouped_folds':result['folds'],'grouped_cv_balanced_accuracy':result['best']['score'],'holdout_balanced_accuracy':float(balanced_accuracy_score(holdout.label,pred)),'holdout_confusion':confusion_matrix(holdout.label,pred,labels=labels).tolist(),'candidates':[{'name':r['name'],'grouped_cv_balanced_accuracy':r['score']} for r in result['results']], 'sklearn_version':sklearn.__version__,'seeds':[47,883]}
    X=dev[FEATURE_NAMES].to_numpy(); H=holdout[FEATURE_NAMES].to_numpy()
    scaler=StandardScaler().fit(X); Z=scaler.transform(X)
    pca=PCA(n_components=2).fit(Z); coords=pca.transform(scaler.transform(np.vstack([X,H])))
    meta['projection']={'method':'PCA fitted on training subjects only','variance':pca.explained_variance_ratio_.tolist(),
        'points':[{'x':float(x),'y':float(y),'label':str(l),'split':'training' if i<len(dev) else 'holdout'} for i,((x,y),l) in enumerate(zip(coords,list(dev.label)+list(holdout.label)))]}
    median=np.median(X,axis=0); scale=np.maximum(np.std(X,axis=0),1e-8)
    distances=np.max(np.abs((X-median)/scale),axis=1)
    bundle['reference']={'median':median,'scale':scale,'threshold':float(np.quantile(distances,.99))}
    meta['explainability']={'method':'Single-feature replacement with training median; signed change in predicted-class score','novelty':'Maximum absolute standardized distance; training 99th percentile threshold; heuristic only'}
    reg, studies=research(dev); bundle['fasting_model']=reg; meta['research']=studies
    joblib.dump(bundle,out/'model.joblib'); meta['sha256']=hashlib.sha256((out/'model.joblib').read_bytes()).hexdigest()
    (out/'metrics.json').write_text(json.dumps(meta,indent=2)); print(json.dumps(meta,indent=2)); return meta

if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('--out',default='artifacts'); ap.add_argument('--runs-per-class',type=int,default=24); args=ap.parse_args(); train(args.out,args.runs_per_class)
