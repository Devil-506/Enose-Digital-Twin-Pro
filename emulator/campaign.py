"""Automated data-collection campaigns on the virtual device (like many lab sessions, in seconds).

Every run goes through the real state machine (purge, baseline, dose, measure), with subject-to-subject
variation, day-to-day sensor drift and changing room humidity.
"""
import datetime as _dt
import random
import time
import uuid

from .config import load_config
from .device import Device
from .world import World

STAGE_A = {"clean": 20, "ethanol": 20, "acetone": 20, "ammonia": 20}
STAGE_B = {"breath_fed": 24, "breath_fasted": 24}
PROFILE_STUDY = {"breath_healthy": 25, "breath_ketosis": 25, "breath_fermentation": 25, "breath_infection_like": 25}


def wait_until(device, cond, max_sim_s=900):
    n = int(max_sim_s * 1000 / device.cfg.SAMPLE_MS)
    for _ in range(n):
        if cond():
            return True
        device.tick()
    return cond()


def run_campaign(plan, seed=0, n_subjects=6, n_days=5, cfg=None, progress=None, device_id=None,
                 confounder_rate=0.0, confounder="ethanol", world_setup=None):
    """plan: {label: runs}. Returns the list of run payloads (same format the real device publishes).

    Special label "breath_hours": breath with a random 0-16 h fasting time; the run is labelled
    breath_fasted (8 h or more) or breath_fed, and meta.hours_fasted keeps the number.
    confounder_rate: share of breath runs with traces of `confounder` on the breath (meta.confounder).
    """
    cfg = cfg or load_config()
    device_id = device_id or f"emu{uuid.uuid4().hex[:4]}"   # unique per campaign: run ids never collide
    rng = random.Random(seed)
    world = World(cfg, seed=seed)
    if world_setup:
        world_setup(world)                                  # e.g. set sens_scale to mimic a real sensor set
    dev = Device(world, cfg, device_id)
    dev.skip_warmup()

    subject_gain = {f"S{i + 1}": rng.lognormvariate(0, 0.2) for i in range(n_subjects)}
    day_drift = {f"D{d + 1}": [rng.gauss(0, 0.06) for _ in range(4)] for d in range(n_days)}
    order = [lab for lab, n in plan.items() for _ in range(int(n))]
    rng.shuffle(order)

    payloads = []
    for k, label in enumerate(order):
        if not wait_until(dev, lambda: dev.state == "READY"):
            raise RuntimeError("virtual device never became READY")
        subj = f"S{rng.randrange(n_subjects) + 1}"
        day = f"D{rng.randrange(n_days) + 1}"
        run_label, hours = label, None
        world.source = label
        if label == "breath_hours":
            hours = round(rng.uniform(0, 16), 1)
            world.hours_fasted = hours
            run_label = "breath_fasted" if hours >= 8 else "breath_fed"
        used_confounder = None
        world.confounder, world.confounder_level = None, 0.0
        if label.startswith("breath") and rng.random() < confounder_rate:
            used_confounder = confounder
            world.confounder, world.confounder_level = confounder, rng.uniform(0.2, 0.8)
        world.strength = rng.lognormvariate(0, 0.25)
        world.rh_amb = rng.uniform(38, 58)
        world.temp_c = rng.gauss(26.5, 1.2)
        world.subject_gain = subject_gain[subj]
        world.day_drift = day_drift[day]
        dev.handle({"cmd": "start", "subject": subj, "label": run_label, "day": day,
                    "ts": 1766000000 + k * 600})
        if not wait_until(dev, lambda: bool(dev.outbox)):
            raise RuntimeError("virtual device never finished the run")
        for run in dev.pop_runs():
            if hours is not None:
                run["meta"]["hours_fasted"] = hours
            if used_confounder:
                run["meta"]["confounder"] = used_confounder
            payloads.append(run)
        if progress:
            progress(k + 1, len(order))
    return payloads


# ---- multi-day timelines ----------------------------------------------------------------------------
CLOCKS = ["08:00", "10:00", "15:00"]


def run_timeline(n_subjects=4, n_days=7, seed=0, cfg=None, progress=None, device_id=None, start="2026-11-02",
                 mouthwash_rate=0.12, coffee_rate=0.4):
    """Each subject is measured three times a day (08:00 before breakfast, 10:00 after it, 15:00 after lunch) for n_days.

    Meals follow a daily routine (dinner 19-22 h, breakfast 8:30, lunch around 13:00); some days breakfast is skipped (long fast). Hours since the last meal is
    computed from the schedule and stored as meta.hours_fasted. Each subject has a metabolic offset
    (`hours_bias`, hours-equivalent) so some people always read higher than others. Events (coffee, mouthwash)
    are stored in meta.events; mouthwash puts ethanol on the breath (meta.confounder).
    """
    cfg = cfg or load_config()
    device_id = device_id or f"emu{uuid.uuid4().hex[:4]}"
    rng = random.Random(seed)
    world = World(cfg, seed=seed)
    dev = Device(world, cfg, device_id)
    dev.skip_warmup()
    d0 = _dt.date.fromisoformat(start)
    people = {f"S{i + 1}": {"gain": rng.lognormvariate(0, 0.15), "bias": rng.choice([-2.0, 0.0, 0.0, 3.0]),
                            "skip_breakfast": rng.uniform(0.1, 0.5)} for i in range(n_subjects)}
    day_drift = {d: [rng.gauss(0, 0.04) for _ in range(4)] for d in range(n_days)}
    jobs = [(s_, d) for d in range(n_days) for s_ in people]
    total = len(jobs) * len(CLOCKS)
    payloads, k = [], 0
    for subj, d in jobs:
        person = people[subj]
        skip = rng.random() < person["skip_breakfast"]
        dinner_prev = rng.uniform(19.0, 22.0) - 24.0                 # last night's dinner
        meals = [dinner_prev] + ([] if skip else [8.5]) + ([] if rng.random() < 0.1 else [rng.uniform(12.5, 13.5)])
        for ci, clock in enumerate(CLOCKS):
            hh, mm = map(int, clock.split(":"))
            t_now = hh + mm / 60
            hours = round(min(16.0, t_now - max(m for m in meals if m <= t_now - 0.25)), 1)
            events = []
            if rng.random() < coffee_rate:
                events.append("coffee")
            mouthwash = rng.random() < mouthwash_rate
            if mouthwash:
                events.append("mouthwash")
            if not wait_until(dev, lambda: dev.state == "READY"):
                raise RuntimeError("virtual device never became READY")
            day_s = (d0 + _dt.timedelta(days=d)).isoformat()
            world.source, world.hours_fasted, world.hours_bias = "breath_hours", hours, person["bias"]
            world.confounder, world.confounder_level = (("ethanol", rng.uniform(0.2, 0.7)) if mouthwash else (None, 0.0))
            world.strength = rng.lognormvariate(0, 0.15)
            world.subject_gain, world.day_drift = person["gain"], day_drift[d]
            world.rh_amb, world.temp_c = rng.uniform(40, 55), rng.gauss(26.0, 1.0)
            epoch = int(_dt.datetime.combine(d0 + _dt.timedelta(days=d), _dt.time(hh, mm),
                                             tzinfo=_dt.timezone.utc).timestamp())
            dev.handle({"cmd": "start", "subject": subj, "day": day_s, "ts": epoch,
                        "label": "breath_fasted" if hours >= 8 else "breath_fed"})
            if not wait_until(dev, lambda: bool(dev.outbox)):
                raise RuntimeError("virtual device never finished the run")
            for run in dev.pop_runs():
                run["meta"].update(hours_fasted=hours, clock=clock, events=",".join(events) or "none",
                                   skipped_breakfast=bool(skip))
                if mouthwash:
                    run["meta"]["confounder"] = "ethanol"
                payloads.append(run)
            k += 1
            if progress:
                progress(k, total)
    return payloads
