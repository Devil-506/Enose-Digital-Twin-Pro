#pragma once
// Minimal Arduino String for host builds.
#include <cstdio>
#include <string>
#include <type_traits>

class String {
  std::string s;
public:
  String() {}
  String(const char *c) : s(c ? c : "") {}
  String(const String &) = default;
  String &operator=(const String &) = default;
  template <class T, typename std::enable_if<std::is_integral<T>::value, int>::type = 0>
  String(T v) : s(std::to_string(v)) {}
  String(double v, int decimals) { char b[64]; snprintf(b, sizeof b, "%.*f", decimals, v); s = b; }

  const char *c_str() const { return s.c_str(); }
  unsigned int length() const { return (unsigned int)s.size(); }
  bool reserve(unsigned int n) { s.reserve(n); return true; }

  bool concat(char c) { s += c; return true; }
  bool concat(const char *c) { s += c; return true; }
  bool concat(const char *c, unsigned int n) { s.append(c, n); return true; }
  bool concat(const String &o) { s += o.s; return true; }
  String &operator+=(const char *c) { s += c; return *this; }
  String &operator+=(const String &o) { s += o.s; return *this; }
  String &operator+=(char c) { s += c; return *this; }

  bool operator==(const String &o) const { return s == o.s; }
  bool operator==(const char *c) const { return s == c; }
  bool operator!=(const String &o) const { return s != o.s; }

  friend String operator+(const String &a, const String &b) { String r(a); r.s += b.s; return r; }
  friend String operator+(const String &a, const char *b) { String r(a); r.s += b; return r; }
  friend String operator+(const char *a, const String &b) { String r(a); r.s += b.s; return r; }
};
