"""Thin MQTT link to a device (the real ESP32 or `python -m emulator.mqtt_device`).

Callbacks run in paho's thread and only touch a thread-safe queue; the UI polls drain().
"""
import json
import math
import db
import queue
import time

try:
    import paho.mqtt.client as mqtt
except ImportError:
    mqtt = None


def valid_raw(payload):
    if not isinstance(payload, dict) or payload.get("state") not in ("WARMUP", "PURGE", "READY", "BASELINE", "PROMPT", "MEASURE"):
        return False
    numeric = lambda x: isinstance(x, (int, float)) and math.isfinite(x)
    for k in ("rs", "ref", "volts"):
        v = payload.get(k)
        if not isinstance(v, list) or len(v) != 4 or not all(numeric(x) for x in v):
            return False
    return all(numeric(payload.get(k)) for k in ("t", "temp", "rh")) and all(x > 0 for x in payload["ref"])


class DeviceLink:
    def __init__(self, broker="localhost", port=1883, device="enose01"):
        if mqtt is None:
            raise OSError("paho-mqtt is not installed. Run: pip install paho-mqtt")
        self.broker, self.port, self.device = broker, port, device
        self.q = queue.Queue()
        self.connected = False
        try:
            self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        except AttributeError:  # paho-mqtt 1.x
            self.client = mqtt.Client()
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message
        self.client.connect(broker, port, keepalive=30)     # raises OSError if the broker is unreachable
        self.client.loop_start()

    def _on_connect(self, client, userdata, *rest):
        self.connected = bool(rest and (rest[1] if len(rest) >= 3 else rest[0]) == 0)
        if not self.connected:
            return
        client.subscribe(f"enose/{self.device}/state")
        client.subscribe(f"enose/{self.device}/run", qos=1)
        client.subscribe(f"enose/{self.device}/raw")

    def _on_disconnect(self, client, userdata, *rest):
        self.connected = False

    def _on_message(self, client, userdata, msg):
        try:
            kind, payload = msg.topic.rsplit("/", 1)[-1], json.loads(msg.payload)
            if not isinstance(payload, dict) or (kind == "raw" and not valid_raw(payload)):
                return
            if kind == "run":
                db.validate_run(payload)
            self.q.put((kind, payload, time.time()))
        except (ValueError, TypeError, KeyError):
            pass

    def drain(self):
        """All messages received since the last call: [(kind, payload_dict, received_at)], kind = state | run | raw."""
        out = []
        while not self.q.empty():
            out.append(self.q.get())
        return out

    def send(self, cmd, **fields):
        msg = {"cmd": cmd, "day": time.strftime("%Y-%m-%d"), "ts": int(time.time())}
        msg.update({k: v for k, v in fields.items() if v})
        self.client.publish(f"enose/{self.device}/cmd", json.dumps(msg), qos=1)
        return msg

    def close(self):
        self.client.loop_stop()
        self.client.disconnect()
