#pragma once

#include "JointReference.h"

// Read-only AS5600 diagnostics. The only bytes sent select the start register.
namespace stage1 {
constexpr uint8_t ADDRESS = 0x36;

struct Reading {
  uint8_t status = 0;
  uint16_t raw = 0;
  uint8_t agc = 0;
  uint16_t magnitude = 0;

  bool valid() const { return (status & 0x38) == 0x20; }
  const char *field() const {
    if ((status & 0x18) == 0x18) return "INVALID_FIELD";
    if (status & 0x10) return "WEAK";
    if (status & 0x08) return "STRONG";
    return valid() ? "OK" : "NO_MAGNET";
  }
};

template<class Bus>
bool readBlock(Bus &bus, uint8_t reg, uint8_t (&data)[3]) {
  bus.beginTransmission(ADDRESS);
  if (bus.write(reg) != 1) {
    bus.endTransmission(true);
    return false;
  }
  if (bus.endTransmission(false) != 0) return false;
  if (bus.requestFrom(ADDRESS, sizeof(data), true) != sizeof(data)) return false;
  for (auto &b : data) {
    int value = bus.read();
    if (value < 0) return false;
    b = uint8_t(value);
  }
  return true;
}

template<class Bus>
bool readSensor(Bus &bus, Reading &out) {
  uint8_t angle[3], gain[3];
  if (!readBlock(bus, 0x0b, angle) || !readBlock(bus, 0x1a, gain)) return false;
  out.status = angle[0];
  out.raw = ((angle[1] & 15) << 8) | angle[2];
  out.agc = gain[0];
  out.magnitude = ((gain[1] & 15) << 8) | gain[2];
  return true;
}

struct Monitor {
  JointReference joint;
  Reading reading;
  bool connected = false;
  uint32_t errors = 0;
  uint32_t lostHome = 0;

  void update(bool received, uint32_t now) {
    connected = received;
    const bool homed = joint.homed();
    if (!received || !reading.valid()) {
      ++errors;
      joint.clear();
    } else {
      joint.sample(reading.raw, now);
    }
    if (homed && !joint.homed()) ++lostHome;
  }
};
}  // namespace stage1
