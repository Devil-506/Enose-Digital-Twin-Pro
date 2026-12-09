#pragma once
// Minimal Arduino core for host builds. Time and pumps come from the simulated world.
#include <algorithm>
#include <cmath>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include "WString.h"
#include "../sim_world.h"

typedef uint8_t byte;
#define INPUT_PULLUP 2
#define LOW 0
#define HIGH 1

inline uint32_t millis() { return g_world.ms; }
inline void delay(uint32_t ms) { g_world.ms += ms; }
inline void pinMode(uint8_t, uint8_t) {}
inline int digitalRead(uint8_t) { return HIGH; }                       // button never pressed
inline uint32_t ledcSetup(uint8_t, uint32_t f, uint8_t) { return f; }
inline void ledcAttachPin(uint8_t, uint8_t) {}
inline void ledcWrite(uint8_t ch, uint32_t duty) { if (ch < 2) g_world.duty[ch] = (int)duty; }

class Print {
public:
  virtual ~Print() {}
  virtual size_t write(const char *s, size_t n) = 0;
  size_t print(const char *s) { return write(s, strlen(s)); }
  size_t print(const String &s) { return write(s.c_str(), s.length()); }
  size_t println(const char *s) { print(s); return write("\n", 1) + strlen(s); }
  size_t println(const String &s) { print(s); return write("\n", 1) + s.length(); }
  size_t printf(const char *fmt, ...) __attribute__((format(printf, 2, 3))) {
    char buf[512];
    va_list a; va_start(a, fmt);
    int n = vsnprintf(buf, sizeof buf, fmt, a);
    va_end(a);
    return write(buf, n < 0 ? 0 : (size_t)std::min<int>(n, sizeof buf - 1));
  }
};

class HardwareSerial : public Print {
public:
  void begin(unsigned long) {}
  size_t write(const char *s, size_t n) override { return fwrite(s, 1, n, stderr); }
};
inline HardwareSerial Serial;
