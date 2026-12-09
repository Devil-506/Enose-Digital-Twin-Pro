"""Start a run on the device with labels, from the laptop.

  python send_cmd.py start --subject S1 --label breath_fasted
  python send_cmd.py purge
  python send_cmd.py abort

Labels used so far: clean ethanol acetone ammonia breath_fed breath_fasted unlabeled
"""
import argparse
import json
import time

import paho.mqtt.client as mqtt

ap = argparse.ArgumentParser()
ap.add_argument("cmd", choices=["start", "abort", "purge", "set_meta"])
ap.add_argument("--broker", default="localhost")
ap.add_argument("--device", default="enose01")
ap.add_argument("--subject", default=None)
ap.add_argument("--label", default=None)
args = ap.parse_args()

msg = {"cmd": args.cmd, "day": time.strftime("%Y-%m-%d"), "ts": int(time.time())}
if args.subject:
    msg["subject"] = args.subject
if args.label:
    msg["label"] = args.label

try:
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
except AttributeError:  # paho-mqtt 1.x
    client = mqtt.Client()
client.connect(args.broker, 1883)
client.loop_start()
info = client.publish(f"enose/{args.device}/cmd", json.dumps(msg), qos=1)
info.wait_for_publish()
client.loop_stop()
print("sent", msg)
