"""Python twin of firmware/src/main.cpp: same state machine, same maths, same message format.

   WARMUP -> PURGE -> READY -> BASELINE -> PROMPT -> MEASURE (dose first DOSE_S seconds) -> PURGE -> READY

If you change the C++ firmware logic, change it here too (and re-run test_emulator.py).
"""
import time
from collections import deque

STATES = ["WARMUP", "PURGE", "READY", "BASELINE", "PROMPT", "MEASURE"]
RING_N = 50
SENSOR_NAMES = ["mq135", "mq3", "mq8", "mq138"]
ADC_LSB = 0.000125


class Device:
    def __init__(self, world, cfg, device_id="enose01"):
        self.w, self.cfg, self.id = world, cfg, device_id
        self.duty = [0, 0]
        self.start_requested = False
        self.abort_requested = False
        self.subject, self.label, self.day, self.epoch = "unknown", "unlabeled", "unknown", 0
        self.run_counter = 0
        self.r0 = [1.0] * 4
        self.rs = [1.0] * 4
        self.volts = [0.0] * 4
        self.temp = world.temp_c
        self.rh = world.rh
        self.ring = deque(maxlen=RING_N)
        self.sums = [0.0] * 4
        self.temp_sum = self.rh_sum = 0.0
        self.base_n = 0
        self.rh_base = self.rh_peak = self.temp_base = 0.0
        self.curves = [[0.0] * cfg.N_SAMPLES for _ in range(4)]
        self.idx = 0
        self.dose_off = False
        self.log = deque(maxlen=300)
        self.outbox = []                  # finished run payloads, to be published by the caller
        self._read()
        self.ref_rs = list(self.rs)
        self.state = "WARMUP"
        self.state_start = 0.0
        self.set_state("WARMUP")

    # ---- hardware access (mirrors sensors.h) ------------------------------------------------
    def _read(self):
        c = self.cfg
        for i in range(4):
            v = self.w.adc_counts(i) * ADC_LSB * c.DIV_FACTOR
            self.volts[i] = v
            v = min(max(v, 0.02), c.VCC_SENSOR - 0.02)
            self.rs[i] = c.RL_OHMS[i] * (c.VCC_SENSOR - v) / v
        self.temp, self.rh = self.w.bme()

    # ---- state machine ---------------------------------------------------------------------
    def _pumps_off(self):
        self.duty = [0, 0]

    def set_state(self, s):
        self.state = s
        self.state_start = self.w.t
        c = self.cfg
        if s in ("WARMUP", "PURGE"):
            self.duty = [0, c.PUMP_PURGE_DUTY]
        elif s == "READY":
            self._pumps_off()
            self.ref_rs = list(self.rs)
        elif s == "BASELINE":
            self._pumps_off()
            self.sums = [0.0] * 4
            self.temp_sum = self.rh_sum = 0.0
            self.base_n = 0
        elif s == "PROMPT":
            self._pumps_off()
        elif s == "MEASURE":
            self.idx = 0
            self.dose_off = False
            self.rh_peak = self.rh_base
            self.duty = [c.PUMP_DOSE_DUTY, 0]
        self.log.append(f"state -> {s}")

    def skip_warmup(self):
        """Pretend the device has been powered for a while (the heater transient is over)."""
        self.w.t = max(self.w.t, 600.0)
        self._read()
        self.set_state("PURGE")

    def handle(self, msg):
        """Same semantics as onMessage() in main.cpp."""
        for k, attr in (("subject", "subject"), ("label", "label"), ("day", "day")):
            if k in msg:
                setattr(self, attr, str(msg[k]))
        if "ts" in msg:
            self.epoch = float(msg["ts"])
        cmd = msg.get("cmd", "")
        if cmd == "start":
            self.start_requested = True
        elif cmd == "abort":
            self.abort_requested = True
        elif cmd == "purge":
            self.start_requested = False
            self.set_state("PURGE")

    def _stable(self):
        if len(self.ring) < RING_N:
            return False
        newest, oldest = self.ring[-1], self.ring[0]
        return all(abs(newest[i] - oldest[i]) / newest[i] <= 0.01 for i in range(4))

    def tick(self):
        """One 5 Hz sampling tick (SAMPLE_MS): advance the world, read sensors, run the state machine."""
        c = self.cfg
        self.w.step(c.SAMPLE_MS / 1000.0, self.duty)
        self._read()
        self.ring.append(list(self.rs))
        el = int(self.w.t - self.state_start)       # whole seconds, as in the firmware

        if self.abort_requested:
            self.abort_requested = self.start_requested = False
            self.set_state("PURGE")
            return

        s = self.state
        if s == "WARMUP":
            if el >= c.WARMUP_S:
                self.set_state("PURGE")
        elif s == "PURGE":
            if (el >= c.PURGE_MIN_S and self._stable()) or el >= c.PURGE_MAX_S:
                self.set_state("READY")
        elif s == "READY":
            if self.start_requested:
                self.start_requested = False
                self.set_state("BASELINE")
        elif s == "BASELINE":
            for i in range(4):
                self.sums[i] += self.rs[i]
            self.temp_sum += self.temp
            self.rh_sum += self.rh
            self.base_n += 1
            if el >= c.BASELINE_S and self.base_n > 0:
                self.r0 = [x / self.base_n for x in self.sums]
                self.temp_base = self.temp_sum / self.base_n
                self.rh_base = self.rh_sum / self.base_n
                self.set_state("PROMPT")
        elif s == "PROMPT":
            if el >= c.PROMPT_S:
                self.set_state("MEASURE")
        elif s == "MEASURE":
            if self.idx < c.N_SAMPLES:
                for i in range(4):
                    self.curves[i][self.idx] = self.rs[i] / self.r0[i]
                self.idx += 1
            self.rh_peak = max(self.rh_peak, self.rh)
            if not self.dose_off and el >= c.DOSE_S:
                self.dose_off = True
                self._pumps_off()
            if self.idx >= c.N_SAMPLES:
                self._publish_run()
                self.set_state("PURGE")

    def _publish_run(self):
        c = self.cfg
        self.run_counter += 1
        stamp = int(self.epoch) if self.epoch > 0 else int(self.w.t)
        run_id = f"{self.id}-{stamp}-{self.run_counter}"
        breath_ok = (self.rh_peak - self.rh_base) >= c.MIN_RH_JUMP
        payload = {
            "run_id": run_id,
            "device": self.id,
            "subject": self.subject,
            "day": self.day,
            "label": self.label,
            "temp": round(self.temp_base, 2),
            "rh_base": round(self.rh_base, 2),
            "rh_peak": round(self.rh_peak, 2),
            "meta": {"breath_ok": breath_ok, "origin": "simulated"},
            "curves": {n: [round(v, 4) for v in self.curves[i]] for i, n in enumerate(SENSOR_NAMES)},
        }
        if self.epoch > 0:
            payload["ts"] = int(self.epoch)
        self.outbox.append(payload)
        self.log.append(f"published run {run_id} (breath_ok={int(breath_ok)})")
        self.epoch = 0

    # ---- what the OLED would show (mirrors drawOled) ---------------------------------------
    def oled_lines(self):
        c = self.cfg
        el = int(self.w.t - self.state_start)
        left = lambda total: max(total - el, 0)
        text = {
            "WARMUP": f"Heating: {left(c.WARMUP_S)}s left",
            "PURGE": f"Flushing chamber {el}s",
            "READY": "Press button to start",
            "BASELINE": f"Clean-air ref {left(c.BASELINE_S)}s",
            "PROMPT": "Get ready to exhale",
            "MEASURE": "EXHALE steadily now" if el < c.DOSE_S else f"Measuring {left(c.MEASURE_S)}s left",
        }[self.state]
        return [self.state, text, f"T {self.temp:.1f}C  RH {self.rh:.0f}%", "MQTT ok"]

    def raw_payload(self):
        """Same JSON as publishRaw() in main.cpp (topic enose/<id>/raw, once per second)."""
        return {"t": int(self.w.t), "state": self.state, "rs": [round(x, 1) for x in self.rs],
                "ref": [round(x, 1) for x in self.ref_rs], "volts": [round(x, 3) for x in self.volts],
                "temp": round(self.temp, 2), "rh": round(self.rh, 2),
                "duty": list(self.duty), "elapsed_s": round(self.w.t - self.state_start, 1), "origin": "simulated"}

    def pop_runs(self):
        runs, self.outbox = self.outbox, []
        return runs
