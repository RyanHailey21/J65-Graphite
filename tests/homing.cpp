// Build on a host with g++ -std=c++11 tests/homing.cpp -o build/homing
#include "../Controller/src/Stage1.h"
#include <cassert>
#include <cstdio>
#include <cstring>
#include <initializer_list>

struct FakeWire {
  uint8_t reg = 0;
  int index = 0;
  bool shortRead = false;
  void beginTransmission(uint8_t address) { assert(address == 0x36); }
  size_t write(uint8_t value) {
    assert(value == 0x0b || value == 0x1a);
    reg = value;
    return 1;
  }
  int endTransmission(bool stop) { assert(!stop); return 0; }
  size_t requestFrom(uint8_t address, size_t size, bool stop) {
    assert(address == 0x36 && size == 3 && stop);
    index = 0;
    return shortRead && reg == 0x1a ? 2 : 3;
  }
  int read() {
    const uint8_t angle[] = {0x20, 0xff, 0xfe};
    const uint8_t field[] = {63, 0xfa, 0xbc};
    assert(index < 3);
    return (reg == 0x0b ? angle : field)[index++];
  }
};

void testStage1() {
  stage1::Monitor m;
  FakeWire bus;
  auto &r = m.reading;
  assert(stage1::readSensor(bus, r));
  assert(r.valid() && r.raw == 4094 && r.agc == 63 && r.magnitude == 0xabc);
  uint32_t now = 0;
  auto home = [&]() {
    for (int i = 0; i <= 250; ++i) m.update(true, now += 2000);
    assert(m.joint.home(now));
  };
  home();
  for (int i = 0; i < 64; ++i) {
    r.raw = (r.raw + 64) % 4096;
    m.update(true, now += 2000);
  }
  assert(fabsf(m.joint.jointRadians() * 360 / TWOPI_F + 6) < 1e-5f);
  bus.shortRead = true;
  assert(!stage1::readSensor(bus, r));
  m.update(false, now += 2000);
  assert(m.lostHome == 1 && !m.joint.home(now));
  for (auto status : {0, 0x10, 0x30, 0x28, 0x18}) {
    home();
    r.status = status;
    assert(!r.valid() && strcmp(r.field(), "OK") != 0);
    m.update(true, now += 2000);
    assert(!m.joint.homed() && !m.joint.home(now));
    r.status = 0x20;
    m.update(true, now += 2000);
    assert(!m.joint.home(now));
  }
  assert(m.errors == 6 && m.lostHome == 6);
  home();
  m.update(true, now += 11000);
  assert(!m.joint.homed() && m.lostHome == 7);
  puts("PASS Stage 1 registers, field faults, short reads, lost home and 6 degrees per turn");
}

int main() {
  testStage1();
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
