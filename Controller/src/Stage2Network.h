#pragma once

#include <Arduino.h>
#include <ESPmDNS.h>
#include <Preferences.h>
#include <WiFi.h>
#include <bootloader_random.h>
#include <esp_random.h>
#include "Stage2.h"

namespace stage2 {
// One interface at a time. Never bridge traffic or serve a setup endpoint.
class Network {
  enum class Mode { off, joining, client, fallback };
  Mode mode = Mode::off;
  uint32_t joiningSince = 0;
  char name[16] = {}, key[17] = {};
  bool mdns = false, lanOnly = false;

  // Run once during boot, before any Wi-Fi or ADC calls. Keep the existing
  // key across firmware updates unless the stored record is damaged.
  bool loadKey(Preferences &prefs) {
    if (prefs.getString("key", key, sizeof key) && validKey(key)) return true;
    uint8_t bytes[16];
    bootloader_random_enable();
    esp_fill_random(bytes, sizeof bytes);
    bootloader_random_disable();
    for (size_t i = 0; i < sizeof bytes; ++i) key[i] = ALPHABET[bytes[i] & 31];
    key[16] = 0;
    if (prefs.isKey("key") && !prefs.remove("key")) return false;
    return prefs.putString("key", key) == 16;
  }

  bool fallback() {
    if (mdns) MDNS.end();
    mdns = false;
    mode = Mode::off;
    WiFi.setAutoReconnect(false);
    if (!WiFi.mode(WIFI_AP) ||
        !WiFi.softAP(name, key, 1, 0, 2, false, WIFI_AUTH_WPA2_PSK, WIFI_CIPHER_TYPE_CCMP)) {
      WiFi.mode(WIFI_OFF);
      Serial.println("NET OFF | protected AP unavailable");
      return false;
    }
    mode = Mode::fallback;
    status();
    return true;
  }

 public:
  bool begin(bool stationOnly = false) {
    lanOnly = stationOnly;
    Preferences prefs;
    if (!prefs.begin("j65-stage2", false) || (!lanOnly && !loadKey(prefs))) return false;
    snprintf(name, sizeof name, "J65-%06X", unsigned(ESP.getEfuseMac() >> 24) & 0xffffff);
    WiFi.persistent(false);
    WiFi.setHostname(name);
    Profile profile = {};
    if (prefs.getBytesLength("lan") != sizeof profile ||
        prefs.getBytes("lan", &profile, sizeof profile) != sizeof profile ||
        !profile.valid() || !WiFi.mode(WIFI_STA)) return !lanOnly && fallback();

    WiFi.setSleep(false);
    WiFi.setMinSecurity(WIFI_AUTH_WPA2_PSK);
    WiFi.setAutoReconnect(true);
    WiFi.begin(profile.ssid, profile.pass);
    joiningSince = millis();
    mode = Mode::joining;
    status();
    return true;
  }

  void poll(uint32_t now) {
    if (mode != Mode::joining && mode != Mode::client) return;
    if (WiFi.isConnected() && uint32_t(WiFi.localIP())) {
      if (mode != Mode::client) {
        mode = Mode::client;
        mdns = MDNS.begin(name);
        status();
      }
    } else if (mode == Mode::client) {
      if (mdns) MDNS.end();
      mdns = false;
      mode = Mode::joining;
      joiningSince = now;
      status();
    } else if (now - joiningSince >= 15000) {
      if (!lanOnly) { fallback(); return; }
      joiningSince = now;
      WiFi.reconnect();
    }
  }

  void status() const {
    if (mode == Mode::client) {
      Serial.printf("NET CLIENT http://%s/", WiFi.localIP().toString().c_str());
      if (mdns) Serial.printf(" http://%s.local/", name);
      Serial.println();
    } else if (mode == Mode::fallback) {
      Serial.printf("NET AP %s http://%s/\n", name, WiFi.softAPIP().toString().c_str());
    } else Serial.println(mode == Mode::joining ? "NET JOINING" : "NET OFF");
  }

  // USB only. No command echoes the client key. Reset after saving so that
  // provisioning cannot switch interfaces in the middle of a measurement.
  void command(const char *line) const {
    if (!strcmp(line, "NET")) return status();
    if (!strcmp(line, "AP KEY")) {
      if (mode == Mode::off || lanOnly) Serial.println("NET OFF");
      else Serial.printf("AP KEY %s %s\n", name, key);
      return;
    }
    bool forget = !strcmp(line, "NET FORGET");
    Profile profile = {};
    if (!forget && (strncmp(line, "NET JOIN\t", 9) || !profile.parse(line+9))) {
      Serial.println("Use ?, NET, AP KEY or NET FORGET");
      return;
    }
    Preferences prefs;
    bool ok = prefs.begin("j65-stage2", false);
    if (ok && forget) ok = !prefs.isKey("lan") || prefs.remove("lan");
    else if (ok) ok = prefs.putBytes("lan", &profile, sizeof profile) == sizeof profile;
    Serial.println(ok ? "NET SAVED | reset to apply" : "NET SAVE FAILED");
  }
};
}  // namespace stage2
