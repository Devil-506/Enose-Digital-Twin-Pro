#pragma once
// Mock MQTT client: published messages go into the simulated world; the test injects commands
// by calling g_mqtt_callback like the broker would.
#include <functional>
#include "WiFi.h"

inline std::function<void(char *, uint8_t *, unsigned int)> g_mqtt_callback;

class PubSubClient {
  bool conn = false;
  unsigned int bufsize = 256;   // real default: messages larger than this are rejected
public:
  PubSubClient(WiFiClient &) {}
  PubSubClient &setServer(const char *, uint16_t) { return *this; }
  bool setBufferSize(uint16_t n) { bufsize = n; return true; }
  PubSubClient &setCallback(std::function<void(char *, uint8_t *, unsigned int)> cb) { g_mqtt_callback = cb; return *this; }
  bool connect(const char *) { conn = true; return true; }
  bool connected() { return conn; }
  bool subscribe(const char *, uint8_t = 0) { return true; }
  bool publish(const char *topic, const char *payload) {
    if (strlen(payload) + strlen(topic) + 5 > bufsize) return false;   // same limit as the real library
    g_world.published.emplace_back(topic, payload);
    return true;
  }
  bool loop() { return conn; }
};
