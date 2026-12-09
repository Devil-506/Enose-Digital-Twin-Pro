"""Single-process API with bounded anonymous browser laboratories and isolated synthetic records."""
import os, time, threading, json, sqlite3, logging, math, uuid, re, secrets
from pathlib import Path
from contextlib import asynccontextmanager, closing
from collections import deque
from urllib.request import Request, urlopen
from fastapi import FastAPI, HTTPException, Response, Request as HTTPRequest
from typing import Literal
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field
import db, alerts
from common import SENSORS
from digital_twin import build_twin_state, render_digital_twin_html
from emulator.config import load_config
from emulator.device import Device
from emulator.world import World, SOURCES
from emulator.campaign import run_campaign, run_timeline
from devicelink import valid_raw

log=logging.getLogger('enose'); cfg=load_config(); DATA=Path(os.getenv('DATA_DIR','data')); ML=os.getenv('ML_URL', 'http://'+os.getenv('ML_HOSTPORT','localhost:8001')).rstrip('/')
lock=threading.RLock(); stop=threading.Event(); sessions={}; hardware={}; hardware_monitor=alerts.LiveMonitor(); mqtt_client=None; mqtt_connected=False
study_lock=threading.Lock(); campaign_slot=threading.BoundedSemaphore(1); write_lock=threading.Lock()
SESSION_TTL=900; MAX_SESSIONS=16; MAX_RECORDS=240; MAX_TOTAL_RECORDS=6000
SESSION_COOKIE='enose_lab'
SCOPE="json_extract(meta,'$.origin')='simulated' AND json_extract(meta,'$._session')=?"

def store(run, origin, sid=None):
    DATA.mkdir(parents=True,exist_ok=True)
    run={**run,'meta':{**run.get('meta',{}),'origin':origin}}; run.setdefault('day','unknown')
    if sid and origin=='simulated': run['meta']['_session']=sid
    with write_lock, closing(db.connect(str(DATA/f'{origin}.db'))) as conn:
        if sid and origin=='simulated':
            n=conn.execute('SELECT COUNT(*) FROM runs WHERE '+SCOPE,(sid,)).fetchone()[0]
            total=conn.execute('SELECT COUNT(*) FROM runs').fetchone()[0]
            if n>=MAX_RECORDS or total>=MAX_TOTAL_RECORDS: raise ValueError('Synthetic archive capacity reached')
        db.save_run(conn,run)


def ml_call(path, body=None):
    req=Request(ML+path,data=json.dumps(body).encode() if body is not None else None,headers={'Content-Type':'application/json'})
    with urlopen(req,timeout=float(os.getenv('ML_TIMEOUT','5'))) as r: return json.load(r)

class Virtual:
    def __init__(self):
        self.world=World(cfg,seed=47); self.device=Device(self.world,cfg,'emu-web-'+uuid.uuid4().hex[:8]); self.device.skip_warmup()
        self.monitor=alerts.LiveMonitor(); self.history=deque(maxlen=180); self.last_run=None; self.pred=None; self.pred_error=None; self.speed=20; self.count=0; self.pending=False; self.last_alert_t=0; self.scenario='normal'
        for _ in range(1000):
            if self.device.state=='READY': break
            self.device.tick()
    def step(self):
        for _ in range(self.speed): self.device.tick()
        raw=self.device.raw_payload(); self.history.append({'t':raw['t'],'values':[round(1-r/ref,4) for r,ref in zip(raw['rs'],raw['ref'])]})
        if self.world.t-self.last_alert_t>=1:
            self.monitor.update(self.world.t,raw['state'],raw['rs'],raw['ref'],raw['volts'],raw['rh'],raw['temp'],raw['duty']); self.last_alert_t=self.world.t
        runs=self.device.pop_runs()
        if runs:
            for run in runs: run['meta']['scenario']=self.scenario
            self.last_run=runs[-1]; self.count+=len(runs); self.pred=None; self.pred_error=None; self.pending=True
        return runs
    def twin(self):
        d=self.device; w=self.world
        return build_twin_state(mode='virtual',device_id=d.id,fsm_state=d.state,elapsed_s=w.t-d.state_start,uptime_s=w.t,rs=d.rs,ref_rs=d.ref_rs,volts=d.volts,temp=d.temp,rh=d.rh,duty=d.duty,oled_lines=d.oled_lines(),cfg=cfg,active_alerts=self.monitor.visible(),last_pred=self.pred,source_hint=w.source,chamber_gas_frac=w.f,vcc=w.vcc,theme='dark')

def process_run(sid,v,run):
    try:
        store(run,'simulated',sid)
        eligible=run['label'] in ('clean','ethanol','acetone','ammonia','breath_fed','breath_fasted') and run['meta'].get('scenario')=='normal'
        pred=ml_call('/predict',run) if eligible else None
        with lock:
            if sessions.get(sid) and sessions[sid].virtual is v and v.last_run is run:
                v.pred=pred; v.pending=False; v.pred_error=None if pred else 'Model not applied: fault or sample outside validated synthetic classes'
    except Exception as exc:
        log.warning('Run processing: %s',type(exc).__name__)
        with lock:
            if sessions.get(sid) and sessions[sid].virtual is v: v.pred_error='Model or storage unavailable or archive limit reached'; v.pending=False

class Laboratory:
    def __init__(self):
        self.virtual=Virtual(); self.touched=time.monotonic()
        self.study={'status':'idle','done':0,'total':0,'message':'No campaign started','finished_at':0.0}

def prune_sessions():
    now=time.monotonic()
    for sid,lab in list(sessions.items()):
        if now-lab.touched>SESSION_TTL and not lab.virtual.pending and lab.study['status']!='running':
            del sessions[sid]

def lab_for(request):
    sid=request.state.lab_id
    with lock:
        prune_sessions()
        if sid not in sessions:
            if len(sessions)>=MAX_SESSIONS: raise HTTPException(503,'Laboratory capacity reached; retry after idle sessions expire')
            sessions[sid]=Laboratory()
        lab=sessions[sid]; lab.touched=time.monotonic()
        return lab

def loop():
    while not stop.wait(.2):
        try:
            with lock:
                prune_sessions()
                finished=[]
                for sid,lab in list(sessions.items()):
                    v=lab.virtual
                    if time.monotonic()-lab.touched>30 and v.device.state=='READY' and not v.device.start_requested: continue
                    finished.extend((sid,v,run) for run in v.step())
            for sid,v,run in finished:
                threading.Thread(target=process_run,args=(sid,v,run),daemon=True).start()
        except Exception: log.exception('Simulation tick failed')

def mqtt_start():
    global mqtt_client
    host=os.getenv('MQTT_HOST'); device=os.getenv('MQTT_DEVICE','enose01')
    if not host: return
    import paho.mqtt.client as mqtt
    client=mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    user=os.getenv('MQTT_USERNAME'); password=os.getenv('MQTT_PASSWORD')
    if user: client.username_pw_set(user,password)
    tls=os.getenv('MQTT_TLS','1')=='1'
    if tls: client.tls_set()
    def connected(c,u,flags,rc,props):
        global mqtt_connected
        mqtt_connected=not rc.is_failure
        if mqtt_connected: c.subscribe(f'enose/{device}/raw'); c.subscribe(f'enose/{device}/run',qos=1)
    def disconnected(c,u,flags,rc,props):
        global mqtt_connected
        mqtt_connected=False
    def received(c,u,msg):
        try:
            if len(msg.payload)>500_000: return
            payload=json.loads(msg.payload); kind=msg.topic.rsplit('/',1)[-1]
            if kind=='raw' and valid_raw(payload):
                if payload.get('origin')!='hardware': return
                duty=payload.get('duty')
                if not isinstance(duty,list) or len(duty)!=2 or not all(type(x) is int and 0<=x<=255 for x in duty): return
                elapsed=payload.get('elapsed_s')
                if not isinstance(elapsed,(int,float)) or not math.isfinite(elapsed) or elapsed<0: return
                with lock:
                    hardware_monitor.update(time.monotonic(),payload['state'],payload['rs'],payload['ref'],payload['volts'],payload['rh'],payload['temp'],payload['duty']); hardware.update(raw=payload, received=time.monotonic())
            elif kind=='run':
                db.validate_run(payload)
                if payload.get('meta',{}).get('origin')=='hardware': store(payload,'hardware')
        except Exception: log.warning('Rejected MQTT packet')
    client.on_connect=connected; client.on_disconnect=disconnected; client.on_message=received
    client.connect_async(host,int(os.getenv('MQTT_PORT','8883' if tls else '1883')),30); client.loop_start(); mqtt_client=client

@asynccontextmanager
async def lifespan(app):
    stop.clear(); sessions.clear(); thread=threading.Thread(target=loop,daemon=True); thread.start(); mqtt_start()
    try: yield
    finally:
        stop.set(); thread.join(timeout=7)
        if mqtt_client: mqtt_client.disconnect(); mqtt_client.loop_stop()

app=FastAPI(title='E-Nose Digital Twin API',version='12.0',lifespan=lifespan,docs_url='/api/docs',openapi_url='/api/openapi.json',redoc_url=None)
@app.middleware('http')
async def session_cookie(request:HTTPRequest,call_next):
    scoped=request.url.path.startswith(('/api/state','/api/command','/api/twin','/api/archive','/api/metabolic','/api/fingerprint','/api/campaign'))
    if not scoped: return await call_next(request)
    raw=request.cookies.get(SESSION_COOKIE,'')
    valid=bool(re.fullmatch(r'[0-9a-f]{48}',raw))
    request.state.lab_id=raw if valid else secrets.token_hex(24)
    if request.method in ('POST','PUT','DELETE','PATCH') and request.headers.get('sec-fetch-site')=='cross-site':
        return JSONResponse({'detail':'Cross-site writes are disabled'},status_code=403)
    response=await call_next(request)
    if not valid:
        secure=os.getenv('RENDER','').lower()=='true' or request.url.scheme=='https' or request.headers.get('x-forwarded-proto')=='https'
        response.set_cookie(SESSION_COOKIE,request.state.lab_id,httponly=True,secure=secure,samesite='strict',max_age=86400,path='/')
    response.headers['Cache-Control']='no-store'
    return response

def hardware_public():
    return os.getenv('PUBLIC_HARDWARE_TELEMETRY','0')=='1'

@app.get('/api/health')
def health(): return {'status':'ok','version':'12.0','mqtt_connected':mqtt_connected,'hardware_configured':bool(os.getenv('MQTT_HOST'))}
@app.get('/api/model')
def model():
    try: return ml_call('/metrics')
    except Exception: raise HTTPException(503,'ML service unavailable')
@app.get('/api/state')
def state(request:HTTPRequest):
    with lock:
        v=lab_for(request).virtual; t=v.twin(); r=v.last_run
        return {'twin':t,'source':v.world.source,'scenario':v.scenario,'speed':v.speed,'history':list(v.history),'runs':v.count,'prediction':v.pred,'prediction_pending':v.pending,'prediction_error':v.pred_error,'last_run':r if r else None,'hardware':{'configured':bool(os.getenv('MQTT_HOST')) and hardware_public(),'connected':mqtt_connected and hardware_public(),'fresh':bool(hardware_public() and mqtt_connected and hardware.get('received') and time.monotonic()-hardware['received']<5)}}
class Command(BaseModel):
    action:str; source:str='clean'; speed:int=Field(20,ge=1,le=30)
    scenario:Literal['normal','weak_pump','sensor_fault','high_noise','chamber_leak']='normal'
@app.post('/api/command')
def command(cmd:Command,request:HTTPRequest):
    with lock:
        lab=lab_for(request); v=lab.virtual
        if cmd.action=='reset':
            if v.pending: raise HTTPException(409,'Wait for the current run to finish processing')
            lab.virtual=Virtual()
        elif cmd.action=='scenario':
            if v.pending or v.device.start_requested or v.device.state!='READY': raise HTTPException(409,'Change scenario only when READY')
            w=v.world; w.dose_scale=1.0; w.stuck=[None]*4; w.noise_mult=1.0; w.leak_level=0.0
            if cmd.scenario=='weak_pump': w.dose_scale=.25
            elif cmd.scenario=='sensor_fault': w.stuck[3]=100.0
            elif cmd.scenario=='high_noise': w.noise_mult=15.0
            elif cmd.scenario=='chamber_leak': w.leak_level=.25
            v.scenario=cmd.scenario; v.device.handle({'cmd':'purge'})
        elif cmd.action=='speed': v.speed=cmd.speed
        elif cmd.action=='start':
            if v.device.state!='READY' or v.pending or v.device.start_requested: raise HTTPException(409,'Wait until READY and previous prediction completed')
            if cmd.source not in SOURCES or cmd.source=='custom': raise HTTPException(422,'Unsupported source')
            v.world.source=cmd.source; v.device.handle({'cmd':'start','label':cmd.source,'subject':'virtual-demo','ts':int(time.time()),'day':time.strftime('%Y-%m-%d')})
        elif cmd.action in ('abort','purge'): v.device.handle({'cmd':cmd.action})
        else: raise HTTPException(422,'Unknown command')
    return {'ok':True}

# Only the simulation database is exposed by the public demo.
def archive_connection():
    DATA.mkdir(parents=True,exist_ok=True)
    conn=db.connect(str(DATA/'simulated.db')); conn.row_factory=sqlite3.Row
    return conn

def record_row(row, full=False):
    data=dict(row); meta=json.loads(data.pop('meta') or '{}'); meta.pop('_session',None)
    if db.origin_for(data.get('device'),meta)!='simulated':
        raise HTTPException(404,'Simulation record not found')
    feats=json.loads(data.pop('features','{}') or '{}')
    data.update(origin='simulated',hours_fasted=meta.get('hours_fasted'),clock=meta.get('clock'),events=meta.get('events'),confounder=meta.get('confounder'),study=meta.get('study'),mq138_peak=feats.get('mq138_peak'))
    if full:
        data.update(meta=meta,features=feats,curves=json.loads(data['curves']),temp=meta.get('temp'),rh_base=meta.get('rh_base'),rh_peak=meta.get('rh_peak'))
    return data

@app.get('/api/archive')
def archive(request:HTTPRequest,label:str='', offset:int=0, limit:int=25):
    offset=max(0,min(offset,100000)); limit=max(1,min(limit,100))
    where=' WHERE '+SCOPE
    params=[request.state.lab_id]
    if label: where+=' AND label=?'; params.append(label)
    with closing(archive_connection()) as conn:
        count=conn.execute('SELECT COUNT(*) FROM runs'+where,params).fetchone()[0]
        rows=conn.execute('SELECT run_id,ts,device,subject,day,label,meta,features FROM runs'+where+' ORDER BY id DESC LIMIT ? OFFSET ?',params+[limit,offset]).fetchall()
        totals=conn.execute('SELECT COUNT(*),COUNT(DISTINCT subject) FROM runs WHERE '+SCOPE,(request.state.lab_id,)).fetchone()
        classes=conn.execute('SELECT label,COUNT(*) FROM runs WHERE '+SCOPE+' GROUP BY label ORDER BY label',(request.state.lab_id,)).fetchall()
    return {'items':[record_row(r) for r in rows],'count':count,'offset':offset,'limit':limit,'total':totals[0],'subjects':totals[1],'classes':dict((r[0],r[1]) for r in classes)}

@app.get('/api/archive/export')
def export_archive(request:HTTPRequest):
    with closing(archive_connection()) as conn:
        rows=conn.execute('SELECT run_id,ts,device,subject,day,label,meta,features,curves FROM runs WHERE '+SCOPE+' ORDER BY id',(request.state.lab_id,)).fetchall()
    return {'schema_version':1,'origin':'simulated','count':len(rows),'runs':[record_row(r,True) for r in rows]}

@app.get('/api/archive/{run_id}')
def archive_detail(run_id:str,request:HTTPRequest):
    with closing(archive_connection()) as conn:
        row=conn.execute('SELECT run_id,ts,device,subject,day,label,meta,features,curves FROM runs WHERE run_id=? AND '+SCOPE,(run_id,request.state.lab_id)).fetchone()
    if row is None: raise HTTPException(404,'Simulation record not found')
    return record_row(row,True)

@app.get('/api/metabolic')
def metabolic(request:HTTPRequest):
    with closing(archive_connection()) as conn:
        rows=conn.execute('SELECT run_id,ts,device,subject,day,label,meta,features FROM runs WHERE '+SCOPE+" AND json_extract(meta,'$.clock') IS NOT NULL AND json_extract(meta,'$.hours_fasted') IS NOT NULL ORDER BY id DESC LIMIT 240",(request.state.lab_id,)).fetchall()
    items=sorted([record_row(r) for r in rows],key=lambda r:(r['subject'],r['ts']))
    return {'items':items,'origin':'simulated','limit':240}

class CampaignRequest(BaseModel):
    preset:Literal['gases','breath','profiles','timeline']
    seed:int=Field(47,ge=0,le=9999)

def study_worker(preset,seed,study_id,sid,study):
    def progress(done,total):
        with study_lock: study.update(done=done,total=total)
    try:
        plans={'gases':{'clean':2,'ethanol':2,'acetone':2,'ammonia':2},'breath':{'breath_fed':4,'breath_fasted':4},'profiles':{'breath_healthy':2,'breath_ketosis':2,'breath_fermentation':2,'breath_infection_like':2}}
        if preset=='timeline': runs=run_timeline(n_subjects=2,n_days=2,seed=seed,cfg=cfg,progress=progress,device_id='emu-'+study_id)
        else: runs=run_campaign(plans[preset],seed=seed,n_subjects=4,n_days=2,cfg=cfg,progress=progress,device_id='emu-'+study_id)
        for r in runs:
            r['subject']=study_id+'-'+r['subject']; r['meta']={**r.get('meta',{}),'study':study_id,'preset':preset}; store(r,'simulated',sid)
        with study_lock: study.update(status='complete',done=len(runs),total=len(runs),message=f'{len(runs)} synthetic measurements saved',finished_at=time.monotonic())
    except Exception:
        log.exception('Campaign failed')
        with study_lock: study.update(status='failed',message='Campaign failed or archive capacity reached',finished_at=time.monotonic())
    finally: campaign_slot.release()

class EstimateRequest(BaseModel):
    subject:str=Field(min_length=1,max_length=80)

@app.post('/api/metabolic/estimate')
def metabolic_estimate(req:EstimateRequest,request:HTTPRequest):
    with closing(archive_connection()) as conn:
        rows=conn.execute('SELECT run_id,ts,device,subject,day,label,meta,features,curves FROM runs WHERE subject=? AND '+SCOPE+" AND json_extract(meta,'$.hours_fasted') IS NOT NULL AND json_extract(meta,'$.clock') IS NOT NULL ORDER BY ts LIMIT 24",(req.subject,request.state.lab_id)).fetchall()
    if not rows: raise HTTPException(404,'No synthetic timeline for that subject')
    try: return ml_call('/fasting/batch',[record_row(r,True) for r in rows])
    except Exception: raise HTTPException(503,'Fasting model unavailable; retry later')

@app.get('/api/fingerprint')
def fingerprint(request:HTTPRequest):
    with closing(archive_connection()) as conn:
        fields=','.join("AVG(json_extract(features,'$."+s+"_peak'))" for s in SENSORS)
        rows=conn.execute('SELECT label,COUNT(*),'+fields+' FROM runs WHERE '+SCOPE+' GROUP BY label ORDER BY label',(request.state.lab_id,)).fetchall()
    return {'origin':'simulated','items':[{'label':r[0],'count':r[1],'peaks':dict(zip(SENSORS,list(r)[2:]))} for r in rows]}

@app.get('/api/campaign')
def campaign_status(request:HTTPRequest):
    study=lab_for(request).study
    with study_lock: return {k:v for k,v in study.items() if k!='finished_at'}

@app.post('/api/campaign',status_code=202)
def campaign_start(req:CampaignRequest,request:HTTPRequest):
    study=lab_for(request).study
    with study_lock:
        if study['status']=='running': raise HTTPException(409,'A campaign is already running')
        if study['finished_at'] and time.monotonic()-study['finished_at']<15: raise HTTPException(429,'Wait 15 seconds between campaigns')
        if not campaign_slot.acquire(blocking=False): raise HTTPException(429,'Another synthetic campaign is running; retry shortly')
        sid=uuid.uuid4().hex[:8]; study.update(status='running',done=0,total=12 if req.preset=='timeline' else 8,message='Generating synthetic measurements',study_id=sid)
        snapshot={k:v for k,v in study.items() if k!='finished_at'}
    threading.Thread(target=study_worker,args=(req.preset,req.seed,sid,request.state.lab_id,study),daemon=True).start()
    return snapshot

@app.get('/api/twin/state')
def twin_state(request:HTTPRequest,mode:str='virtual', theme:Literal['light','dark']='dark'):
    with lock:
        if mode=='virtual': return {**lab_for(request).virtual.twin(), 'theme':theme}
        if mode!='hardware': raise HTTPException(422,'Unknown mode')
        if not hardware_public() or not mqtt_connected or not hardware.get('received') or time.monotonic()-hardware['received']>=5: raise HTTPException(503,'Hardware telemetry unavailable or stale')
        r=hardware['raw']; return build_twin_state(mode='mqtt',device_id='physical-device',fsm_state=r['state'],elapsed_s=r['elapsed_s'],uptime_s=r['t'],rs=r['rs'],ref_rs=r['ref'],volts=r['volts'],temp=r['temp'],rh=r['rh'],duty=r['duty'],cfg=cfg,active_alerts=hardware_monitor.visible(),theme=theme)
@app.get('/api/twin',response_class=HTMLResponse)
def twin(request:HTTPRequest,mode:str='virtual', theme:Literal['light','dark']='dark'):
    markup=render_digital_twin_html(twin_state(request,mode,theme)); mode='hardware' if mode=='hardware' else 'virtual'
    refresh='''<script>let busy=false; async function syncTwin(){if(busy)return;busy=true;try{const r=await fetch('/api/twin/state?mode=MODE&theme=THEME',{cache:'no-store'});if(!r.ok)throw Error();Object.assign(STATE,await r.json());renderFSM();renderSensorBars();selectComp(selectedComp);renderMetabolic();renderDiag();const put=(id,v)=>{const e=document.getElementById(id);if(e)e.textContent=v};const attr=(id,k,v)=>{const e=document.getElementById(id);if(e)e.setAttribute(k,v)};put('devMeta','ID: '+STATE.device_id+' · '+STATE.uptime_s+'s · nominal '+STATE.vcc+'V');put('healthVal',STATE.diag.health_score+'%');put('p1Duty','P1 '+Math.round(STATE.pump_dose*100/255)+'%');put('p2Duty','P2 '+Math.round(STATE.pump_purge*100/255)+'%');put('gasLevel','VOC '+Math.round(STATE.chamber_gas_frac*100)+'%');put('bmeValue',STATE.temp+'°C · '+STATE.rh+'%');put('espState','State: '+STATE.fsm_state+' · 5 Hz');put('railValue','A0–A3 · nominal '+STATE.vcc+'V');for(let i=0;i<4;i++)put('oled'+i,STATE.oled_lines[i]||'');attr('gasGlow0','stop-color',STATE.gas_color);attr('gasGlow0','stop-opacity',0.08+0.38*STATE.chamber_gas_frac);attr('gasGlow1','stop-color',STATE.gas_color);attr('doseFlow','opacity',STATE.pump_dose?0.85:0);attr('doseFlow','stroke',STATE.gas_color);attr('purgeFlow','opacity',STATE.pump_purge?0.85:0);attr('exhaustFlow','opacity',STATE.pump_dose||STATE.pump_purge?0.7:0);attr('exhaustFlow','stroke',STATE.pump_purge?'#38bdf8':STATE.gas_color);document.getElementById('syncStatus').textContent='Live synchronized · '+STATE.fsm_state;}catch(e){document.getElementById('syncStatus').textContent='Telemetry unavailable — last snapshot';}finally{busy=false;}}setInterval(syncTwin,1000);</script>'''.replace('MODE',mode).replace('THEME',theme)
    sync_bg,sync_fg=('#ffffff','#132940') if theme=='light' else ('#111b2e','#e2e8f0')
    return HTMLResponse(markup.replace('</body>',f'<div id="syncStatus" role="status" style="position:relative;text-align:right;margin-top:8px;background:{sync_bg};color:{sync_fg};padding:5px 12px;font:12px sans-serif">Synchronizing…</div>'+refresh+'</body>'),headers={'Cache-Control':'no-store'})
