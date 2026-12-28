// Electronics only. Keep motors unplugged. Never use USB and VIN together.
#include <Arduino.h>
#include <Wire.h>
#include <esp_http_server.h>
#include <esp_log.h>
#include <esp_timer.h>
#include "Stage2Network.h"
#include "Stage2Page.h"
#ifdef J65_STAGE3
#include "Stage3.h"
#endif

namespace {
struct Frame {
  stage2::Snapshot sample;
#ifdef J65_STAGE3
  stage3::Report bench;
#endif
};
#ifdef J65_STAGE3
stage3::Reference reference;
Frame lastFrame{};
bool loopPassed = false;
#endif
stage2::Network network;
stage2::EncoderWindow sensor;
stage2::Retry retry;
stage2::Command command;
constexpr char HEADER[] =
  "ms,field,raw,agc,magnitude,bad_samples,mV39,min39,max39,mV36,min36,max36,failed,attempts";
stage2::Window vp, vn;
bool busReady = false;
uint32_t badSamples = 0;
uint32_t lastRead = 0;
QueueHandle_t latest = nullptr;
bool online = false;

uint64_t uptimeMs() { return esp_timer_get_time() / 1000; }

// The IDF HTTP task can block on a slow client without waiting in loop().
esp_err_t dashboard(httpd_req_t *req) {
  httpd_resp_set_hdr(req, "Cache-Control", "no-store");
  httpd_resp_set_hdr(req, "X-Frame-Options", "DENY");
  httpd_resp_set_type(req, "text/html; charset=utf-8");
  return httpd_resp_send(req, stage2::PAGE, sizeof(stage2::PAGE) - 1);
}

esp_err_t telemetry(httpd_req_t *req) {
  Frame frame;
  httpd_resp_set_hdr(req, "Cache-Control", "no-store");
  if (!xQueuePeek(latest, &frame, 0) || !frame.sample.fresh(uptimeMs())) {
    httpd_resp_set_status(req, "503 Service Unavailable");
    return httpd_resp_sendstr(req, "No fresh sample");
  }
  char body[480];
  int n = frame.sample.json(body, sizeof body);
  if (n < 0 || size_t(n) >= sizeof body) return ESP_FAIL;
#ifdef J65_STAGE3
  if (!n || body[n-1] != '}') return ESP_FAIL;
  --n;
  int extra = frame.bench.json(body+n, sizeof body-n);
  if (extra <= 0 || size_t(extra) >= sizeof body-n) return ESP_FAIL;
  n += extra;
#endif
  httpd_resp_set_type(req, "application/json");
  return httpd_resp_send(req, body, n);
}

bool startDashboard() {
  latest = xQueueCreate(1, sizeof(Frame));
  if (!latest || !network.begin()) return false;

  httpd_handle_t server = nullptr;
  httpd_config_t config = HTTPD_DEFAULT_CONFIG();
  config.lru_purge_enable = true;
  config.recv_wait_timeout = 2;
  config.send_wait_timeout = 2;
  if (httpd_start(&server, &config) != ESP_OK) return false;
  httpd_uri_t route = {};
  route.uri = "/";
  route.method = HTTP_GET;
  route.handler = dashboard;
  if (httpd_register_uri_handler(server, &route) == ESP_OK) {
    route.uri = "/telemetry";
    route.handler = telemetry;
    if (httpd_register_uri_handler(server, &route) == ESP_OK) return true;
  }
  httpd_stop(server);
  return false;
}

void printChannel(const stage2::Window &w) {
  Serial.print(',');
  Serial.print(w.mean());
  Serial.print(',');
  Serial.print(w.low);
  Serial.print(',');
  Serial.print(w.high);
}

void report() {
  const stage2::Snapshot sample{uptimeMs(), sensor, badSamples, vn, vp};
  Frame frame{};
  frame.sample = sample;
#ifdef J65_STAGE3
  frame.bench = reference.report(loopPassed, vn.mean(), vp.mean());
  lastFrame = frame;
#endif
  if (online) xQueueOverwrite(latest, &frame);
  if (Serial.availableForWrite() < 112) return;
  Serial.print(sample.ms);
  Serial.print(',');
  Serial.print(sample.field());
  Serial.print(',');
  if (sample.valid()) Serial.print(sensor.reading.raw);
  Serial.print(',');
  if (sensor.connected()) Serial.print(sensor.reading.agc);
  Serial.print(',');
  if (sensor.connected()) Serial.print(sensor.reading.magnitude);
  Serial.print(',');
  Serial.print(badSamples);
  printChannel(vn);  // GPIO39
  printChannel(vp);  // GPIO36
  Serial.print(',');
  Serial.print(sensor.failed);
  Serial.print(',');
  Serial.println(sensor.attempts);
}

void serialInput() {
  for (int i = 0; i < 32 && Serial.available(); ++i) {
    if (!command.push(Serial.read())) continue;
    if (!strcmp(command.line, "?")) Serial.println(HEADER);
#ifdef J65_STAGE3
    else if (!strcmp(command.line, "STATUS")) {
      bool fresh = lastFrame.sample.ms && lastFrame.sample.fresh(uptimeMs());
      const auto &r = lastFrame.bench;
      Serial.printf("STAGE 3 LOCKED | FOC TEST %s | %s", loopPassed ? "PASS" : "FAIL",
                    fresh ? r.state : "WAIT");
      if (fresh && r.zero39 && r.zero36)
        Serial.printf(" | offset_mv=%d,%d nominal_ma=%d,%d", r.zero39, r.zero36, r.ma39, r.ma36);
      Serial.println();
    } else if (strcmp(command.line, "AP KEY") && strncmp(command.line, "NET", 3))
      Serial.println("STAGE 3 LOCKED | NO MOTOR COMMANDS");
#endif
    else network.command(command.line);
    memset(command.line, 0, sizeof command.line);
    break;
  }
}

void readEncoder(uint32_t now) {
  if (!retry.due(now)) return;
  if (!busReady) {
    busReady = Wire.begin(stage2::SDA0, stage2::SCL0, 400000);
    if (busReady) Wire.setTimeOut(3);
  }
  stage1::Reading reading = {};
  const bool connected = busReady && stage1::readSensor(Wire, reading);
  if (sensor.record(connected, reading)) ++badSamples;
  if (retry.resetBus(now, connected) && busReady) {
    Wire.end();
    busReady = false;
  }
}
}  // namespace

void setup() {
  // No assigned control levels. Hardware inhibit and reset behavior have
  // not been verified. Disconnect all motor phases before applying power.
  for (auto pin : stage2::CONTROL) pinMode(pin, INPUT);
  Serial.begin(115200);
#ifdef J65_STAGE3
  Serial.println("J65 STAGE 3 | LOCKED | MOTORS DISCONNECTED | USB OR VIN ONLY | NO PWM");
  loopPassed = stage3::testCurrentLoop();
  Serial.printf("FOC TEST %s | simulated feedback and output\n", loopPassed ? "PASS" : "FAIL");
#else
  Serial.println("J65 STAGE 2 | MOTORS DISCONNECTED | USB OR VIN ONLY | NO PWM");
#endif
  esp_log_level_set("i2c.master", ESP_LOG_NONE);
  esp_log_level_set("httpd_uri", ESP_LOG_ERROR);
  esp_log_level_set("httpd_txrx", ESP_LOG_ERROR);
  online = startDashboard();
  if (!online) {
    WiFi.mode(WIFI_OFF);
    Serial.println("Dashboard unavailable | serial diagnostics only");
  }
  Serial.println(HEADER);
  analogReadResolution(12);
  analogSetAttenuation(ADC_11db);
}

void loop() {
  serialInput();
  const uint32_t now = millis();
  if (now - lastRead < 10) {
    delay(1);
    return;
  }
  lastRead = now;
  readEncoder(now);
  uint32_t mv39 = analogReadMilliVolts(stage2::SENSE0_A);
  uint32_t mv36 = analogReadMilliVolts(stage2::SENSE0_B);
  vn.add(mv39);
  vp.add(mv36);
#ifdef J65_STAGE3
  reference.sample(now, sensor.connected() && !sensor.failed, sensor.reading.raw, mv39, mv36);
#endif
  if (vn.count == 10) {
    report();
    vn = {};
    vp = {};
    sensor = {};
    if (online) network.poll(now);
  }
}
