#!/usr/bin/env bash
# Build and run the hardware-in-the-loop test (needs g++ and git; no ESP32 required).
#   ./run_host_test.sh [RUNS_PER_CLASS]
set -euo pipefail
cd "$(dirname "$0")"
RUNS=${1:-10}
LIBS=.libs
mkdir -p "$LIBS"
if [ ! -d "$LIBS/ArduinoJson" ]; then
  git clone -q --depth 1 --branch v6.21.5 https://github.com/bblanchon/ArduinoJson "$LIBS/ArduinoJson"
fi
g++ -std=c++17 -O2 -Wall -Wextra -Wno-unused-parameter \
    -DENOSE_HOST_TEST=1 -DARDUINOJSON_ENABLE_ARDUINO_STRING=1 -DARDUINOJSON_ENABLE_PROGMEM=0 \
    -Imock -I../include -I"$LIBS/ArduinoJson/src" \
    test_main.cpp -o host_test
./host_test hostrun.log "$RUNS" 2> hostrun.serial.log
echo "firmware log (last lines):"; tail -n 5 hostrun.serial.log
echo "runs saved to firmware/host_test/hostrun.log (import with serial_to_db.py)"
