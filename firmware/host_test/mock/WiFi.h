#pragma once
#include "Arduino.h"
#define WIFI_STA 1
#define WL_CONNECTED 3

class WiFiClient {};
class WiFiClass {
public:
  void mode(int) {}
  void begin(const char *, const char *) {}
  int status() { return WL_CONNECTED; }
  int RSSI() { return -55; }
};
inline WiFiClass WiFi;
