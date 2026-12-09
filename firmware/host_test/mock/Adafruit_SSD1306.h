#pragma once
#include "Wire.h"
#define SSD1306_WHITE 1
#define SSD1306_SWITCHCAPVCC 0x02

// Mock OLED: remembers the last frame as text so the test can read what the person would see.
class Adafruit_SSD1306 : public Print {
public:
  std::string frame;
  Adafruit_SSD1306(int, int, TwoWire *, int) {}
  bool begin(uint8_t, uint8_t) { return true; }
  void clearDisplay() { frame.clear(); }
  void display() {}
  void setTextColor(int) {}
  void setTextSize(int) {}
  void setCursor(int, int) { frame += " | "; }
  size_t write(const char *s, size_t n) override { frame.append(s, n); return n; }
};
