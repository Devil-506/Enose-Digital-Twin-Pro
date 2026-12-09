"""HTTP-level smoke test of complete proxy/API/ML stack."""
import json, os, time, urllib.request, urllib.error, urllib.parse, http.cookiejar
BASE=os.getenv('ENOSE_WEB_URL','http://localhost:8080').rstrip('/')
opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
def get(path, body=None):
    req=urllib.request.Request(BASE+path, data=json.dumps(body).encode() if body is not None else None, headers={'Content-Type':'application/json'})
    with opener.open(req,timeout=10) as r:
        raw=r.read().decode(); return json.loads(raw) if 'application/json' in r.headers.get('Content-Type','') else raw

def wait(fn,seconds=40):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        x=fn()
        if x: return x
        time.sleep(.25)
    raise AssertionError('Timeout waiting for system state')

assert 'Electronic nose' in get('/')
assert get('/api/health')['status']=='ok'
m=get('/api/model'); assert m['origin']=='simulated' and m['holdout_runs']>0
assert 'syncTwin' in get('/api/twin?mode=virtual')
try: get('/api/twin/state?mode=hardware'); raise AssertionError('Hardware must be unavailable')
except urllib.error.HTTPError as e: assert e.code==503
wait(lambda:get('/api/state')['twin']['fsm_state']=='READY')
get('/api/command',{'action':'speed','speed':30}); get('/api/command',{'action':'start','source':'acetone'})
def finished():
    s=get('/api/state'); return s if s['runs']>=1 and not s['prediction_pending'] else None
s=wait(finished); assert s['prediction'] is not None,s['prediction_error']; assert s['prediction']['label']=='acetone',s['prediction']; assert s['last_run']['meta']['origin']=='simulated'; assert len(s['last_run']['curves']['mq135'])==300
assert abs(sum(s['prediction']['scores'].values())-1)<1e-6
assert len(s['prediction']['explanation']['drivers'])==8
assert 'flag' in s['prediction']['novelty']
assert len(m['projection']['points'])==m['training_runs']+m['holdout_runs']
print('PASS: frontend HTTP, proxy, ML metrics, twin endpoint, hardware freshness guard, full virtual acquisition, persistence and remote ML classification')
print('prediction:',s['prediction'])
a=get('/api/archive'); assert a['total']>=1 and a['items'][0]['origin']=='simulated'
r=get('/api/archive/'+urllib.parse.quote(a['items'][0]['run_id'],safe='')); assert len(r['curves']['mq135'])==300
assert get('/api/campaign')['status']=='idle'
assert get('/api/metabolic')['origin']=='simulated'
print('PASS: archive metadata, complete stored curves, simulation-only metabolic and campaign endpoints')

job=get('/api/campaign',{'preset':'timeline','seed':47}); assert job['total']==12
job=wait(lambda:(s if (s:=get('/api/campaign'))['status']!='running' else None),seconds=120)
assert job['status']=='complete' and job['done']==12,job
met=get('/api/metabolic'); assert len(met['items'])>=12
assert len({r['subject'] for r in met['items']})>=2
assert all(0<=r['hours_fasted']<=16 and r['origin']=='simulated' for r in met['items'])
print('PASS: bounded real timeline generation, persistent simulated archive, subject metadata and provenance')

m=get('/api/model'); assert m['research']['origin']=='simulated'
assert m['research']['regression']['holdout_runs']>0
subject=met['items'][0]['subject']
est=get('/api/metabolic/estimate',{'subject':subject}); assert est['origin']=='simulated' and len(est['items'])==6
assert all(x['estimate_h'] is None or 0<=x['estimate_h']<=16 for x in est['items'])
assert get('/api/fingerprint')['items']
wait(lambda:get('/api/state')['twin']['fsm_state']=='READY')
get('/api/command',{'action':'scenario','scenario':'weak_pump'})
assert get('/api/state')['scenario']=='weak_pump'
get('/api/command',{'action':'reset'})
print('PASS: trained fasting regression, synthetic-only timeline estimates, fingerprint, and virtual fault injection')

export=get('/api/archive/export'); assert export['count']>=13 and all('_session' not in r['meta'] for r in export['runs'])
other=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
with other.open(BASE+'/api/state') as res: assert json.load(res)['runs']==0
with other.open(BASE+'/api/archive') as res: assert json.load(res)['total']==0
try: other.open(BASE+'/api/archive/'+urllib.parse.quote(export['runs'][0]['run_id'],safe='')); raise AssertionError('Cross-session record exposed')
except urllib.error.HTTPError as e: assert e.code==404
print('PASS: independent browser laboratories and full scoped archive export')
