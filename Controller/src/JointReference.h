// Single AS5600 on the motor. Positive joint motion opposes increasing raw counts.
// An idle operator confirms the physical marks. Never persist across resets.
#pragma once
#include <stdint.h>
#include <math.h>

constexpr int RATIO=60;
constexpr float TWOPI_F=6.28318530718f;

class JointReference {
  uint16_t previous=0, anchor=0;
  int32_t travel=0;
  uint32_t last=0, stillSince=0;
  bool seen=false, valid=false;

  static int delta(int value, int old) {
    int d=value-old;
    if (d>2048) d-=4096;
    if (d<-2048) d+=4096;
    return d;
  }
public:
  bool homed() const { return valid; }
  void clear() { valid=false; travel=0; seen=false; }
  int32_t motorCounts() const { return travel; }
  float jointRadians() const { return valid ? -travel*(TWOPI_F/(4096.f*RATIO)) : NAN; }

  bool sample(uint16_t raw, uint32_t now) {
    int step=delta(raw,previous);
    // A long gap or ambiguous step breaks the multi-turn reference.
    if (!seen || now-last>10000u || abs(step)>720) {
      bool lost=valid;
      clear();
      seen=true; anchor=raw; stillSince=now;
      previous=raw; last=now;
      return !lost;
    }
    previous=raw; last=now;
    if (abs(delta(raw,anchor))>8) { anchor=raw; stillSince=now; }
    if (valid) {
      travel+=step;
      if (abs(travel)>4096*RATIO/2) { clear(); return false; }
    }
    return true;
  }
  bool stationary(uint32_t now) const {
    return seen && now-last<=10000u && now-stillSince>=500000u;
  }
  bool home(uint32_t now) {
    if (!stationary(now)) return false;
    travel=0; valid=true;
    return true;
  }
};
