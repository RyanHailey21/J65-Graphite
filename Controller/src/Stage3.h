#pragma once

#include <stdint.h>
#include <stdio.h>
#include <math.h>
#include "Stage1.h"
#include "CurrentLoop.h"

namespace stage3 {
bool testCurrentLoop();

// No phase assignment, direction or calibrated current is inferred here.
// A reference is meaningful only with all motor terminals physically empty.
struct Report {
  const char *state;
  bool loopPassed;
  int zero39, zero36;
  int ma39, ma36;

  int json(char *buf, size_t n) const {
    char offset[32] = "null", estimate[32] = "null";
    if (zero39 && zero36) {
      snprintf(offset, sizeof offset, "[%d,%d]", zero39, zero36);
      snprintf(estimate, sizeof estimate, "[%d,%d]", ma39, ma36);
    }
    return snprintf(buf, n,
      ",\"stage\":3,\"locked\":true,\"foc_test\":%s,\"sense\":\"%s\","
      "\"offset_mv\":%s,\"nominal_ma\":%s}", loopPassed ? "true" : "false",
      state, offset, estimate);
  }
};

class Reference {
  static constexpr unsigned N = 200;
  unsigned count = 0;
  int anchor = 0;
  uint32_t last = 0, start = 0;
  struct Channel {
    int sum = 0, lo = 3300, hi = 0;
    bool add(int mv) {
      sum += mv;
      if (mv < lo) lo = mv;
      if (mv > hi) hi = mv;
      return hi - lo <= 100;
    }
    int zero() const { return (sum + int(N)/2) / int(N); }
  } a, b;
  const char *state = "WAIT";
  bool tripped = false;
  void reset(const char *reason) {
    count = 0;
    a = {};
    b = {};
    state = reason;
  }
  static int nominal(int mv) {
    return int(lroundf(mv / (j65::OHMS * j65::GAIN)));
  }

 public:
  void sample(uint32_t now, bool valid, int raw, int mv39, int mv36) {
    if (tripped) return;
    if (mv39 < 300 || mv39 > 2850 || mv36 < 300 || mv36 > 2850) {
      tripped = count == N;
      return reset(tripped ? "RAIL_FAULT" : "CHECK_RAILS");
    }
    // A single outlier after settling invalidates the test, even if the
    // encoder or timing also failed. Never auto-zero over an excursion.
    if (count == N && (abs(nominal(mv39 - a.zero())) > int(j65::IQ_MAX * 1000) ||
                       abs(nominal(mv36 - b.zero())) > int(j65::IQ_MAX * 1000))) {
      tripped = true;
      return reset("EXCURSION");
    }
    if (!valid) return reset("CHECK_ENCODER");
    if (count && now - last > 40) return reset("GAP");
    last = now;
    if (count == N) return;
    // Bench screening thresholds, not amplifier or overcurrent protection.
    if (mv39 < 1400 || mv39 > 1900 || mv36 < 1400 || mv36 > 1900)
      return reset("CHECK_BIAS");
    if (!count) { anchor = raw; start = now; }
    int distance = abs(raw - anchor);
    if (distance > 8 && distance < 4096 - 8) return reset("HOLD_STILL");
    if (!a.add(mv39) || !b.add(mv36)) return reset("NOISY");
    if (++count == N && now - start < 1990) return reset("GAP");
    state = count == N ? "REFERENCE" : "SETTLING";
  }

  Report report(bool passed, int mean39, int mean36) const {
    Report r{state, passed, 0, 0, 0, 0};
    if (count == N) {
      r.zero39 = a.zero();
      r.zero36 = b.zero();
      r.ma39 = nominal(mean39 - r.zero39);
      r.ma36 = nominal(mean36 - r.zero36);
    }
    return r;
  }
};
}  // namespace stage3
