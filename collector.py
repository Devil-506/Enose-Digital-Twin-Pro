"""Subscribes to enose/+/run on the MQTT broker and stores every run in SQLite.

  python collector.py --broker localhost --db enose.db
"""
import argparse
import json

import paho.mqtt.client as mqtt

import db


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--broker", default="localhost")
    ap.add_argument("--port", type=int, default=1883)
    ap.add_argument("--db", default="enose.db")
    args = ap.parse_args()

    conn = db.connect(args.db)

    def on_connect(client, userdata, *rest):
        client.subscribe("enose/+/run", qos=1)
        print("connected, waiting for runs on enose/+/run")

    def on_message(client, userdata, msg):
        try:
            payload = json.loads(msg.payload)
            db.save_run(conn, payload)
            print(f"saved {payload['run_id']} ({payload.get('label', 'unlabeled')})")
        except Exception as exc:  # keep running on a bad message
            print(f"bad message on {msg.topic}: {exc}")

    try:
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    except AttributeError:  # paho-mqtt 1.x
        client = mqtt.Client()
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(args.broker, args.port)
    client.loop_forever()


if __name__ == "__main__":
    main()
