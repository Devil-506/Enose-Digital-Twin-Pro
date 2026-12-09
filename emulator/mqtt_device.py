"""A virtual e-nose that talks MQTT exactly like the real ESP32 (same topics, same JSON).

Use it to test collector.py, send_cmd.py and the dashboard before the hardware exists:

  python collector.py --broker localhost --db enose.db           # terminal 1
  python -m emulator.mqtt_device --broker localhost --speed 30   # terminal 2
  python send_cmd.py start --subject S1 --label ethanol          # terminal 3

The label of a `start` command picks what the virtual device "sniffs": clean, ethanol, acetone,
ammonia, breath_fed or breath_fasted. Other labels keep the --source default.
"""
import argparse
import json
import queue
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import paho.mqtt.client as mqtt

from emulator.config import load_config
from emulator.device import Device
from emulator.world import World
from simulator import SENS


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--broker", default="localhost")
    ap.add_argument("--port", type=int, default=1883)
    ap.add_argument("--device", default="enose01")
    ap.add_argument("--speed", type=float, default=20.0, help="simulated seconds per real second")
    ap.add_argument("--skip-warmup", action="store_true", help="start already warmed up")
    ap.add_argument("--source", default="clean", help="what it sniffs when the label is not a known class")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--leak", type=float, default=0.0, help="fault: gas seeping in (0-1), uses the --source gas")
    ap.add_argument("--dead-sensor", type=int, default=None, help="fault: sensor index 0-3 disconnected")
    ap.add_argument("--noise", type=float, default=1.0, help="fault: noise multiplier")
    ap.add_argument("--drift", type=float, default=0.0, help="fault: baseline drift in %% per hour")
    args = ap.parse_args()

    cfg = load_config()
    world = World(cfg, seed=args.seed)
    dev = Device(world, cfg, args.device)
    world.source = args.source
    world.leak_level, world.noise_mult, world.drift_pct_per_h = args.leak, args.noise, args.drift
    if args.dead_sensor is not None:
        world.stuck[args.dead_sensor] = 1e8
    if args.skip_warmup:
        dev.skip_warmup()

    cmds = queue.Queue()
    topic_cmd = f"enose/{args.device}/cmd"
    topic_run = f"enose/{args.device}/run"
    topic_state = f"enose/{args.device}/state"
    topic_raw = f"enose/{args.device}/raw"

    try:
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    except AttributeError:  # paho-mqtt 1.x
        client = mqtt.Client()

    def on_connect(c, userdata, *rest):
        c.subscribe(topic_cmd, qos=1)
        print(f"virtual {args.device} connected, listening on {topic_cmd} (speed x{args.speed:g})", flush=True)

    def on_message(c, userdata, msg):
        try:
            cmds.put(json.loads(msg.payload))
        except json.JSONDecodeError:
            print("ignored a damaged command", flush=True)

    client.on_connect, client.on_message = on_connect, on_message
    client.connect(args.broker, args.port)
    client.loop_start()

    dt = cfg.SAMPLE_MS / 1000.0
    accum, last_real, last_state_pub, last_raw_pub = 0.0, time.monotonic(), -10.0, -10.0
    try:
        while True:
            now = time.monotonic()
            accum += (now - last_real) * args.speed
            last_real = now
            while not cmds.empty():
                msg = cmds.get()
                if msg.get("cmd") == "start":
                    label = str(msg.get("label", ""))
                    world.source = label if label in SENS else args.source
                    world.strength = world.rng.lognormvariate(0, 0.25)
                dev.handle(msg)
            while accum >= dt:
                dev.tick()
                accum -= dt
                for run in dev.pop_runs():
                    client.publish(topic_run, json.dumps(run), qos=1)
                    print(f"published {run['run_id']} ({run['label']})", flush=True)
                if world.t - last_raw_pub >= 1.0:
                    last_raw_pub = world.t
                    client.publish(topic_raw, json.dumps(dev.raw_payload()))
                if world.t - last_state_pub >= 5.0:
                    last_state_pub = world.t
                    client.publish(topic_state, json.dumps(
                        {"state": dev.state, "uptime_s": int(world.t), "rssi": -55}))
            time.sleep(0.02)
    except KeyboardInterrupt:
        client.loop_stop()


if __name__ == "__main__":
    main()
