// USB bench test only. No driver library, PWM, alignment or motor commands.
#include <Arduino.h>
#include <Wire.h>
#include <string.h>
#include "Stage1.h"

namespace {
stage1::Monitor sensor;
bool busReady = false;

void header() {
  Serial.println("ms,field,raw,rotor_deg,agc,magnitude,joint_deg,bad_samples,lost_home");
}

void report() {
  const auto &r = sensor.reading;
  Serial.print(millis());
  Serial.print(',');
  if (sensor.connected) {
    Serial.print(r.field());
    Serial.print(',');
    if (r.valid()) Serial.print(r.raw);
    Serial.print(',');
    if (r.valid()) Serial.print(r.raw * (360.0f / 4096), 2);
    Serial.print(',');
    Serial.print(r.agc);
    Serial.print(',');
    Serial.print(r.magnitude);
  } else {
    Serial.print("I2C_ERROR,,,,");
  }
  Serial.print(',');
  if (sensor.joint.homed()) Serial.print(sensor.joint.jointRadians() * 360 / TWOPI_F, 3);
  else Serial.print("UNHOMED");
  Serial.print(',');
  Serial.print(sensor.errors);
  Serial.print(',');
  Serial.println(sensor.lostHome);
}

void serialInput() {
  static char line[5];
  static size_t used = 0;
  static bool discard = false;
  for (int i = 0; i < 16 && Serial.available(); ++i) {
    const int c = Serial.read();
    if (c == '\r' || c == '\n') {
      line[used] = 0;
      if (discard) Serial.println("Use HOME, S or ?");
      else if (!strcmp(line, "HOME")) {
        if (sensor.joint.home(micros())) Serial.println("HOMED MANUAL ZERO");
        else {
          sensor.joint.clear();
          Serial.println("HOME REJECTED: require OK and still for 0.5 s");
        }
      } else if (!strcmp(line, "S")) {
        sensor.joint.clear();
        Serial.println("UNHOMED");
      } else if (!strcmp(line, "?")) header();
      else if (used) Serial.println("Use HOME, S or ?");
      used = 0;
      discard = false;
      return;
    }
    if (c <= 0 || used >= sizeof(line) - 1) discard = true;
    else line[used++] = char(c);
  }
}
}  // namespace

void setup() {
  Serial.begin(115200);
  Serial.println("J65 STAGE 1 | AS5600 0x36 | SDA 19 SCL 18 | USB ONLY");
  header();
}

void loop() {
  if (!busReady) {
    busReady = Wire.begin(19, 18, 400000);
    if (busReady) Wire.setTimeOut(3);
  }
  const bool received = busReady && stage1::readSensor(Wire, sensor.reading);
  sensor.update(received, micros());
  serialInput();
  static uint32_t lastPrint = 0;
  if (millis() - lastPrint >= 100 && Serial.availableForWrite() >= 96) {
    lastPrint = millis();
    report();
  }
  delay(received ? 2 : 100);
}
