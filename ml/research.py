"""Additional synthetic-only research benchmarks. No patient measurements or clinical estimates."""
import math
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.metrics import mean_absolute_error, r2_score
from common import SENSORS, extract_features
from emulator.campaign import run_timeline, run_campaign
from analysis import stress_tests, personal_baseline_test
from study_tools import repeatability_study, sensor_ablation, interval_coverage

def clean_json(x):
    if isinstance(x, pd.DataFrame): return clean_json(x.to_dict(orient='records'))
    if isinstance(x, dict): return {str(k):clean_json(v) for k,v in x.items()}
    if isinstance(x,(list,tuple,np.ndarray)): return [clean_json(v) for v in x]
    if isinstance(x,np.generic): return clean_json(x.item())
    if isinstance(x,float) and not math.isfinite(x): return None
    return x

def frame(runs,prefix):
    return pd.DataFrame([{**extract_features(r['curves'],r['temp'],r['rh_base'],r['rh_peak']),
        'label':r['label'],'subject':prefix+'-'+r['subject'],'day':r['day'],
        'breath_ok':r['meta'].get('breath_ok',False),'hours_fasted':r['meta'].get('hours_fasted'),
        'confounder':r['meta'].get('confounder'),'origin':'simulated'} for r in runs])

def inputs(features):
    return [math.log(max(float(features[s+'_'+k]),.001)) for s in SENSORS for k in ('peak','auc')]+[float(features['rh_jump']),float(features['temp'])]

def valid_breath(d):
    return d[d['breath_ok'].astype(bool)&d['hours_fasted'].notna()].copy()

def research(dev):
    training=frame(run_timeline(n_subjects=6,n_days=3,seed=157,device_id='emu-reg-train'),'train')
    held=frame(run_timeline(n_subjects=4,n_days=2,seed=951,device_id='emu-reg-holdout'),'holdout')
    a,b=valid_breath(training),valid_breath(held)
    if len(a)<20 or len(b)<5 or a.subject.nunique()<3: raise RuntimeError('Insufficient valid synthetic breath measurements')
    x=np.array([inputs(r) for r in a.to_dict('records')]); y=a.hours_fasted.to_numpy(float)
    xt=np.array([inputs(r) for r in b.to_dict('records')]); yt=b.hours_fasted.to_numpy(float)
    model=make_pipeline(StandardScaler(),Ridge(alpha=1))
    cv=np.clip(cross_val_predict(model,x,y,groups=a.subject,cv=GroupKFold(min(5,a.subject.nunique()))),0,16)
    model.fit(x,y); pred=np.clip(model.predict(xt),0,16)
    regression={'method':'Ridge on log peaks/AUC + climate','training_runs':len(a),'training_subjects':a.subject.nunique(),
        'holdout_runs':len(b),'holdout_subjects':b.subject.nunique(),'grouped_cv_mae_h':mean_absolute_error(y,cv),
        'holdout_mae_h':mean_absolute_error(yt,pred),'holdout_r2':r2_score(yt,pred),
        'holdout_pairs':[{'known_h':float(k),'estimate_h':float(v)} for k,v in zip(yt,pred)]}
    def attempt(fn):
        try: return {'status':'complete','result':clean_json(fn())}
        except ValueError as exc: return {'status':'insufficient_data','reason':str(exc)}
    # A separate confounded synthetic cohort is explicitly labelled; this is not a clinical stress test.
    stress_data=pd.concat([dev,frame(run_campaign({'breath_fed':12,'breath_fasted':12},seed=717,n_subjects=6,confounder_rate=.65),'stress')],ignore_index=True)
    result={'origin':'simulated','regression':regression,
        'stress':attempt(lambda:stress_tests(stress_data)),
        'ablation':attempt(lambda:sensor_ablation(dev)),
        'repeatability':attempt(lambda:repeatability_study(n_repeats=8,seed=901)),
        'personal_baseline':attempt(lambda:personal_baseline_test(training)),
        'interval_coverage':attempt(lambda:interval_coverage(training))}
    return model,clean_json(result)
