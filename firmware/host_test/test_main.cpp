// Hardware-in-the-loop test on the host: compiles the REAL firmware/src/main.cpp against mock
// hardware and a simulated chamber, then drives it like the laptop would (MQTT `start` commands).
//
//   ./host_test OUT_FILE RUNS_PER_CLASS [SEED]
//
// Every run the firmware publishes is written to OUT_FILE as a `RUN:{...}` line, which
// serial_to_db.py can import, so the same data goes through the real Python pipeline.
#include <algorithm>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <numeric>
#include "sim_world.h"
#include "../src/main.cpp"

static const char *CLASS_NAMES[6] = {"clean", "ethanol", "acetone", "ammonia", "breath_fed", "breath_fasted"};

static void tick() {          // 10 ms of simulated time
  g_world.step(0.010);
  loop();
}

static void inject(const std::string &json) {
  std::string t = std::string("enose/") + DEVICE_ID + "/cmd";
  g_mqtt_callback((char *)t.c_str(), (uint8_t *)json.data(), (unsigned)json.size());
}

int main(int argc, char **argv) {
  if (argc < 3) { std::cerr << "usage: host_test OUT_FILE RUNS_PER_CLASS [SEED]\n"; return 2; }
  const char *outPath = argv[1];
  int perClass = atoi(argv[2]);
  g_world.rng.seed(argc > 3 ? atoi(argv[3]) : 1);

  setup();

  std::vector<int> order;
  for (int c = 0; c < 6; c++) for (int k = 0; k < perClass; k++) order.push_back(c);
  std::shuffle(order.begin(), order.end(), g_world.rng);

  std::ofstream out(outPath);
  size_t seen = 0;
  int ok = 0, failed = 0, breathOkMismatch = 0;
  std::string lastFrame;

  for (size_t n = 0; n < order.size(); n++) {
    int cls = order[n];
    // wait until the device is READY (warm-up, purge or recovery take a while)
    uint32_t guard = 0;
    while (state != ST_READY && guard++ < 100000) tick();
    if (state != ST_READY) { std::cerr << "device never became READY\n"; return 1; }

    // the "bottle / person" for this run
    g_world.cls = cls;
    g_world.strength = std::exp(g_world.gauss(0.25));
    g_world.rh_amb = 40.0 + (n % 5) * 3.0;
    char cmd[256];
    snprintf(cmd, sizeof cmd,
             "{\"cmd\":\"start\",\"subject\":\"S%d\",\"label\":\"%s\",\"day\":\"D%d\",\"ts\":%d}",
             (int)(n % 6) + 1, CLASS_NAMES[cls], (int)(n % 5) + 1, 1766000000 + (int)n * 600);
    inject(cmd);

    // run until the firmware publishes this run
    guard = 0;
    bool got = false;
    while (guard++ < 200000 && !got) {
      tick();
      if (state == ST_MEASURE) lastFrame = "(measuring)";
      for (; seen < g_world.published.size(); seen++) {
        auto &m = g_world.published[seen];
        if (m.first.size() >= 4 && m.first.compare(m.first.size() - 4, 4, "/run") == 0) {
          out << "RUN:" << m.second << "\n";
          got = true;
          bool breathFlag = m.second.find("\"breath_ok\":true") != std::string::npos;
          if (breathFlag != (cls >= 4)) breathOkMismatch++;
        }
      }
    }
    if (got) ok++; else { failed++; std::cerr << "run " << n << " never published\n"; }
  }
  std::cout << "runs requested " << order.size() << ", published " << ok << ", failed " << failed
            << ", breath_ok flag disagreed with truth in " << breathOkMismatch << " runs\n";
  std::cout << "simulated time " << g_world.ms / 1000 << " s, last OLED frame: " << oled.frame << "\n";
  return failed ? 1 : 0;
}
