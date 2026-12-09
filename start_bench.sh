#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then python3 -m venv .venv; fi
PY=.venv/bin/python
if [ ! -f .venv/.enose-ready-v9 ]; then
  "$PY" -m pip install --disable-pip-version-check -r requirements.txt
  touch .venv/.enose-ready-v9
fi
"$PY" check_setup.py || { rm -f .venv/.enose-ready-v9; exit 1; }
exec "$PY" -m streamlit run bench.py --server.address 127.0.0.1 "$@"
