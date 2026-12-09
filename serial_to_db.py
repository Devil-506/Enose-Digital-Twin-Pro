"""Import runs from a serial log when Wi-Fi/MQTT was not available.

When the device cannot publish over MQTT it prints the run as one line starting with `RUN:`.

  pio device monitor | tee session.log
  python serial_to_db.py session.log --db enose.db --subject S1 --label breath_fasted

--subject / --label fill in values only when the run has none (the device does not
know them without a laptop command), so log one subject and label per file.
"""
import argparse
import json

import db


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("log")
    ap.add_argument("--db", default="enose.db")
    ap.add_argument("--subject")
    ap.add_argument("--label")
    ap.add_argument("--day")
    args = ap.parse_args()

    conn = db.connect(args.db)
    n = 0
    with open(args.log, errors="ignore") as f:
        for line in f:
            idx = line.find("RUN:{")
            if idx < 0:
                continue
            try:
                payload = json.loads(line[idx + 4:])
            except json.JSONDecodeError:
                print("skipped a damaged RUN line")
                continue
            if args.subject and payload.get("subject") in (None, "unknown"):
                payload["subject"] = args.subject
            if args.label and payload.get("label") in (None, "unlabeled"):
                payload["label"] = args.label
            if args.day and payload.get("day") in (None, "unknown"):
                payload["day"] = args.day
            db.save_run(conn, payload)
            n += 1
    print(f"imported {n} runs into {args.db}")


if __name__ == "__main__":
    main()
