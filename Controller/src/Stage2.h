#pragma once

#include <stdint.h>
#include <stdio.h>
#include <inttypes.h>
#include <string.h>
#include "Stage1.h"

namespace stage2 {
// Candidate nets only. A high-impedance input does not disable a gate driver.
constexpr uint8_t SDA0 = 19, SCL0 = 18;
constexpr uint8_t SENSE0_A = 39, SENSE0_B = 36;
constexpr uint8_t CONTROL[] = {32, 33, 25, 22, 26, 27, 14, 12};

// Failed reads back off independently of the continuous ADC windows.
struct Retry {
  uint32_t last = 0;
  uint8_t failures = 0;
  bool due(uint32_t now) const { return !failures || now - last >= 100; }
  bool resetBus(uint32_t now, bool received) {
    last = now;
    if (received) failures = 0;
    else if (++failures == 10) {
      failures = 1;
      return true;
    }
    return false;
  }
};

struct EncoderWindow {
  stage1::Reading reading;
  uint8_t attempts = 0, failed = 0;
  bool lost = false;

  // A bus fault takes priority over a field fault. Never replace a fault
  // with a later good sample in the same window.
  bool record(bool connected, const stage1::Reading &value) {
    ++attempts;
    const bool bad = !connected || !value.valid();
    if (!connected) lost = true;
    if (!failed || bad) reading = value;
    if (bad) ++failed;
    return bad;
  }
  bool connected() const { return attempts && !lost; }
};

// One 100 ms observation window. Never interpret a quiet or floating ADC as
// proof of zero current, correct phase wiring or a working amplifier.
struct Window {
  uint32_t sum = 0;
  uint32_t low = UINT32_MAX, high = 0;
  uint16_t count = 0;

  void add(uint32_t mv) {
    if (mv < low) low = mv;
    if (mv > high) high = mv;
    sum += mv;
    ++count;
  }
  uint32_t mean() const { return count ? (sum + count / 2) / count : 0; }
};

// Only the sampling loop touches Wire and the ADC. Publish a value copy
// after each ten-sample window, including disconnects and invalid fields.
struct Snapshot {
  uint64_t ms;
  EncoderWindow sensor;
  uint32_t badSamples;
  Window vn, vp;

  const char *field() const { return sensor.connected() ? sensor.reading.field() : "I2C_ERROR"; }
  bool valid() const { return sensor.connected() && !sensor.failed && sensor.reading.valid(); }
  bool fresh(uint64_t now) const { return now >= ms && now - ms < 1000; }

  int json(char *buf, size_t size) const {
    char raw[6] = "null", agc[6] = "null", magnitude[6] = "null";
    const auto &encoder = sensor.reading;
    if (valid()) snprintf(raw, sizeof raw, "%u", unsigned(encoder.raw));
    if (sensor.connected()) {
      snprintf(agc, sizeof agc, "%u", unsigned(encoder.agc));
      snprintf(magnitude, sizeof magnitude, "%u", unsigned(encoder.magnitude));
    }
    return snprintf(buf, size,
      "{\"ms\":%" PRIu64 ",\"field\":\"%s\",\"raw\":%s,\"agc\":%s,\"magnitude\":%s,"
      "\"bad_samples\":%" PRIu32 ",\"failed\":%u,\"attempts\":%u,\"mv39\":[%" PRIu32 ",%" PRIu32 ",%" PRIu32
      "],\"mv36\":[%" PRIu32 ",%" PRIu32 ",%" PRIu32 "]}",
      ms, field(), raw, agc, magnitude, badSamples,
      unsigned(sensor.failed), unsigned(sensor.attempts),
      vn.mean(), vn.low, vn.high, vp.mean(), vp.low, vp.high);
  }
};

constexpr char ALPHABET[] = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
inline bool validKey(const char *key) {
  return strlen(key) == 16 && strspn(key, ALPHABET) == 16;
}

// One atomic NVS entry. Reject incomplete or malformed profiles.
struct Profile {
  char ssid[33], pass[64];
  bool valid() const {
    return ssid[0] && !ssid[32] && !pass[63] && strlen(pass) >= 8;
  }
  bool parse(const char *text) {
    const char *tab = strchr(text, '\t');
    if (!tab || tab == text || size_t(tab-text) > 32 || strlen(tab+1) < 8 || strlen(tab+1) > 63 ||
        strchr(tab+1, '\t')) return false;
    memset(this, 0, sizeof *this);
    memcpy(ssid, text, tab-text);
    strcpy(pass, tab+1);
    return valid();
  }
};

struct Command {
  char line[112] = {};
  size_t used = 0;
  bool discard = false;
  bool push(int c) {
    if (c == '\r' || c == '\n') {
      bool ready = used && !discard;
      line[used] = 0;
      used = 0;
      discard = false;
      if (!ready) memset(line, 0, sizeof line);
      return ready;
    }
    if ((c < 32 && c != '\t') || used >= sizeof line - 1) discard = true;
    else line[used++] = char(c);
    return false;
  }
};
}  // namespace stage2
