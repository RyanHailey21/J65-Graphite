// Build on a host with g++ -std=c++11 tests/homing.cpp -o build/homing
#include "../Controller/src/JointReference.h"
#include <cassert>
#include <cstdio>
#include <initializer_list>

int main() {
  JointReference joint;
  uint32_t now=0xffff0000u; // cross micros() rollover during dwell
  int raw=4094;
  auto tick=[&](int delta) {
    raw=(raw+delta+4096)%4096;
    now+=1000;
    return joint.sample(raw,now);
  };
  auto settle=[&]() {
    for(int i=0;i<=500;++i) assert(tick(0));
    assert(joint.home(now) && joint.homed() && joint.jointRadians()==0);
  };
  assert(!joint.homed() && isnan(joint.jointRadians()) && !joint.home(now));
  for(int i=0;i<600;++i) assert(tick(11));
  assert(!joint.home(now));
  settle();
  // Walk a quarter output turn in both directions across the raw seam.
  constexpr int quarterTurnSteps = RATIO * 4096 / (4 * 64);
  for(int sign : {-1,1}) {
    for(int i=0;i<quarterTurnSteps;++i) assert(tick(sign*64));
    assert(fabsf(joint.jointRadians()+sign*TWOPI_F/4)<1e-6f);
    for(int i=0;i<quarterTurnSteps;++i) assert(tick(-sign*64));
    assert(joint.jointRadians()==0);
  }
  now+=11000;
  assert(!tick(0) && !joint.homed());
  settle();
  assert(!tick(2048) && !joint.homed());
  settle();
  joint.clear();
  assert(!joint.homed() && isnan(joint.jointRadians()) && !joint.home(now));
  puts("PASS home, dwell, direction, ratio, wraps, stale and ambiguous samples, reset");
}
