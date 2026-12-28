// Bench only. One M0 voltage-vector experiment. No automatic FOC alignment.
#include <Arduino.h>
#include <SimpleFOC.h>
#include <Wire.h>
#include <esp_http_server.h>
#include <esp_log.h>
#include <esp_timer.h>
#include <lwip/sockets.h>
#include <soc/gpio_struct.h>
#include "Stage2Network.h"
#include "Stage4.h"
#include "Stage4Page.h"

namespace {
using namespace stage4;
constexpr uint8_t EN = 22;
Jog jog(board, authorized);
stage2::Network network;
stage2::Command serial;
stage2::Retry retry;
struct Command { Action action; uint32_t received, transitUs, heldMs; };
struct Frame {
  uint64_t ms;
  Sample sample;
  const char *status;
  int travel, sweep, peak39, peak36;
  uint32_t elapsed, maxPairUs;
  int peakSumMa;
  const char *faultStage;
  uint32_t faultUs, limitUs;
};
QueueHandle_t latest, commands;
bool online = false, bus = false;
portMUX_TYPE mux = portMUX_INITIALIZER_UNLOCKED;
volatile bool stopRequested = false, driving = false;
volatile uint32_t watchdogGap = 0;
volatile uint32_t refreshed = 0;
volatile uint32_t lastInterrupt = 0;

void IRAM_ATTR guard() {
  portENTER_CRITICAL_ISR(&mux);
  lastInterrupt = esp_timer_get_time();
  if (driving && (stopRequested || lastInterrupt - refreshed > 2*PAIR_US)) {
    GPIO.out_w1tc = 1u << EN;
    if (!stopRequested) watchdogGap = lastInterrupt - refreshed;
    driving = false;
  }
  portEXIT_CRITICAL_ISR(&mux);
}

struct Output {
  BLDCDriver3PWM driver{32,33,25}; // EN is separate for break-before-make sequencing
  // setPhaseVoltage takes an electrical angle directly. The constructor's
  // mechanical-to-electrical multiplier is unused in this mode.
  BLDCMotor motor{1};
  bool init() {
    if (!authorized || !board.valid()) return false;
    driver.voltage_power_supply = driver.voltage_limit = board.busVolts();
    if (!driver.init()) return false;
    motor.linkDriver(&driver);
    motor.foc_modulation = FOCModulationType::SinePWM;
    motor.modulation_centered = true;
    driver.disable();
    hw_timer_t *watch = timerBegin(1000000);
    if (!watch) return false;
    timerAttachInterrupt(watch,guard);
    timerAlarm(watch,1000,true,0);
    delay(10);
    return lastInterrupt && uint32_t(esp_timer_get_time()) - lastInterrupt < SAMPLE_US;
  }
  void apply(uint32_t sampleTime, uint32_t pairTime) {
    if (stopRequested) jog.end("STOPPED");
    if (watchdogGap) jog.timing("ADC_WATCHDOG",watchdogGap,2*PAIR_US);
    if (!(jog.volts >= 0 && jog.volts <= board.ceiling() &&
          jog.radians >= 0 && jog.radians <= .5f * TWOPI_F)) jog.end("COMMAND");
    // Rotate the d-axis in an imposed reference frame, independent of the rotor.
    if (jog.state == State::running)
      motor.setPhaseVoltage(0,jog.volts,jog.radians);
    portENTER_CRITICAL(&mux);
    if (stopRequested) jog.end("STOPPED");
    const uint32_t now = esp_timer_get_time();
    if (watchdogGap) jog.timing("ADC_WATCHDOG",watchdogGap,2*PAIR_US);
    jog.checkSample(now-sampleTime);
    const uint32_t timerLimit = jog.state == State::running ? SAMPLE_US : PREP_US;
    if (jog.active() && now - lastInterrupt > timerLimit)
      jog.timing("TIMER_GAP",now-lastInterrupt,timerLimit);
    if (jog.state == State::running && now - pairTime > PAIR_US)
      jog.timing("OUTPUT_AGE",now-pairTime,PAIR_US);
    if (jog.state == State::running) {
      refreshed = pairTime;
      if (!driving) GPIO.out_w1ts = 1u << EN;
      driving = true;
    } else {
      GPIO.out_w1tc = 1u << EN;
      driving = false;
    }
    portEXIT_CRITICAL(&mux);
    if (jog.state == State::ended) {
      driver.disable(); // EN already low, park all three PWM channels
    }
  }
};
Output *out = nullptr;

// Accessed only by the HTTP server task. Never let a diagnostic delay inhibit.
const char *stopReason = "";
void inhibit(const char *reason) {
  portENTER_CRITICAL(&mux);
  stopRequested = true;
  GPIO.out_w1tc = 1u << EN;
  portEXIT_CRITICAL(&mux);
  if (*stopReason) return;
  stopReason = "UNSPECIFIED";
  for (const char *known : {"BUTTON","POINTERUP","POINTERCANCEL","LOSTPOINTERCAPTURE",
       "BLUR","PAGEHIDE","HIDDEN","TELEMETRY","STALE_VIEW","STATE_CHANGE",
       "ARM_TIMEOUT","WS_CLOSED","WS_FRAME","WS_BACKLOG","WS_STALE","WS_ERROR"})
    if (!strcmp(reason,known)) { stopReason=known; return; }
}

esp_err_t page(httpd_req_t *req) {
  httpd_resp_set_hdr(req,"Cache-Control","no-store");
  httpd_resp_set_hdr(req,"X-Frame-Options","DENY");
  httpd_resp_set_type(req,"text/html; charset=utf-8");
  return httpd_resp_sendstr(req,PAGE);
}

esp_err_t telemetry(httpd_req_t *req) {
  Frame f;
  if (!xQueuePeek(latest,&f,0) || uint64_t(esp_timer_get_time()/1000) - f.ms > 250) {
    httpd_resp_set_status(req,"503 Service Unavailable");
    return httpd_resp_sendstr(req,"Stale");
  }
  char buf[640];
  int n = snprintf(buf,sizeof buf,
    "{\"stage\":4,\"mode\":\"4A\",\"locked\":%s,\"ms\":%llu,\"state\":\"%s\",\"field\":\"%s\","
    "\"raw\":%d,\"mv39\":%d,\"mv36\":%d,\"travel\":%d,\"sweep\":%d,"
    "\"peak_delta_mv\":[%d,%d],\"bus_upper_mv\":%d,\"ceiling_uv\":%d,"
    "\"peak_sum_ma\":%d,\"max_pair_us\":%lu,"
    "\"elapsed_us\":%lu,\"fault_stage\":\"%s\",\"fault_us\":%lu,\"limit_us\":%lu,\"stop_reason\":\"%s\"}",
    authorized ? "false" : "true", (unsigned long long)f.ms, f.status,
    f.sample.valid ? "OK" : "INVALID", f.sample.valid ? f.sample.raw : -1,
    f.sample.mv39,f.sample.mv36,f.travel,f.sweep,f.peak39,f.peak36,
    board.busUpperMv,authorized ? int(lroundf(board.ceiling()*1e6f)) : 0,
    f.peakSumMa,(unsigned long)f.maxPairUs,
    (unsigned long)f.elapsed,f.faultStage,(unsigned long)f.faultUs,(unsigned long)f.limitUs,
    !strcmp(f.status,"STOPPED") ? stopReason : "");
  if (n <= 0 || size_t(n) >= sizeof buf) return ESP_FAIL;
  httpd_resp_set_hdr(req,"Cache-Control","no-store");
  httpd_resp_set_type(req,"application/json");
  return httpd_resp_send(req,buf,n);
}

// Keep HTTP as a stop-only path independent of the control connection.
esp_err_t control(httpd_req_t *req) {
  char name[8];
  if (!authorized || req->content_len ||
      httpd_req_get_hdr_value_str(req,"X-Action",name,sizeof name) != ESP_OK)
    return httpd_resp_send_err(req,HTTPD_400_BAD_REQUEST,"Expected action");
  if (strcmp(name,"STOP")) return httpd_resp_send_err(req,HTTPD_400_BAD_REQUEST,"STOP only");
  char reason[24] = {};
  httpd_req_get_hdr_value_str(req,"X-Stop",reason,sizeof reason);
  inhibit(reason);
  httpd_resp_set_status(req,"204 No Content");
  return httpd_resp_send(req,"",0);
}

// Only the HTTP server task owns these. Socket reuse cannot resume a hold.
int owner = -1;
Heartbeat heartbeat;
void socketClosed(httpd_handle_t, int fd) {
  if (fd == owner) {
    owner = -1;
    inhibit("WS_CLOSED");
  }
  close(fd);
}

esp_err_t stream(httpd_req_t *req) {
  if (!authorized) return ESP_FAIL;
  const int fd = httpd_req_to_sockfd(req);
  if (req->method == HTTP_GET) {
    char origin[96], host[80];
    if (fd<0 || httpd_req_get_hdr_value_str(req,"Origin",origin,sizeof origin)!=ESP_OK ||
        httpd_req_get_hdr_value_str(req,"Host",host,sizeof host)!=ESP_OK ||
        strncmp(origin,"http://",7) || strcasecmp(origin+7,host)) return ESP_FAIL;
    return ESP_OK;
  }
  char msg[32] = {};
  httpd_ws_frame_t f = {};
  f.payload = reinterpret_cast<uint8_t *>(msg);
  if (httpd_ws_recv_frame(req,&f,sizeof msg-1)!=ESP_OK || !f.final ||
      f.type!=HTTPD_WS_TYPE_TEXT || !f.len || f.len>=sizeof msg || strlen(msg)!=f.len) {
    if (fd==owner) inhibit("WS_FRAME");
    return ESP_FAIL;
  }
  if (!strncmp(msg,"STOP ",5)) { inhibit(msg+5); return ESP_OK; }
  if (stopRequested || fd<0 || (owner!=-1 && fd!=owner)) return ESP_FAIL;
  const uint32_t now = esp_timer_get_time();
  if (owner==-1) {
    Frame latestFrame;
    if (strcmp(msg,"ARM") || !xQueuePeek(latest,&latestFrame,0) ||
        strcmp(latestFrame.status,"READY")) return ESP_FAIL;
    owner = fd;
    Command arm{Action::arm,now,0,0};
    if (!xQueueSend(commands,&arm,0)) { inhibit("WS_ERROR"); return ESP_FAIL; }
    // Confirm acceptance only. The page also requires ARMED telemetry.
    return httpd_ws_send_frame(req,&f);
  }
  if (!heartbeat.accept(msg,now)) { inhibit("WS_STALE"); return ESP_FAIL; }
  Command hold{Action::hold,now,now-heartbeat.leaseUs,heartbeat.elapsedMs};
  // Never overwrite ARM. Coalesce subsequent holds instead of replaying a backlog.
  if (!hold.heldMs) {
    if (!xQueueSend(commands,&hold,0)) { inhibit("WS_BACKLOG"); return ESP_FAIL; }
  } else xQueueOverwrite(commands,&hold);
  return ESP_OK;
}

bool start() {
  latest = xQueueCreate(1,sizeof(Frame));
  commands = xQueueCreate(1,sizeof(Command));
  if (!latest || !commands || !network.begin(authorized)) return false;
  httpd_handle_t server = nullptr;
  httpd_config_t cfg = HTTPD_DEFAULT_CONFIG();
  if (authorized) cfg.close_fn = socketClosed;
  cfg.lru_purge_enable = true;
  cfg.recv_wait_timeout = cfg.send_wait_timeout = 1;
  if (httpd_start(&server,&cfg) != ESP_OK) return false;
  httpd_uri_t r = {};
  r.uri = "/";
  r.method = HTTP_GET;
  r.handler = page;
  auto add = [&]() {
    if (httpd_register_uri_handler(server,&r) == ESP_OK) return true;
    httpd_stop(server);
    return false;
  };
  if (!add()) return false;
  r.uri = "/telemetry";
  r.handler = telemetry;
  if (!add()) return false;
  if (!authorized) return true;
  r.uri = "/bench";
  r.method = HTTP_POST;
  r.handler = control;
  if (!add()) return false;
  r.uri = "/jog";
  r.method = HTTP_GET;
  r.is_websocket = true;
  r.handler = stream;
  return add();
}

bool encoder(uint8_t (&data)[3]) {
  const uint32_t now = millis();
  if (!retry.due(now)) return false;
  if (!bus) {
    bus = Wire.begin(stage2::SDA0,stage2::SCL0,400000);
    if (bus) Wire.setTimeOut(2);
  }
  bool received = bus && stage1::readBlock(Wire,0x0b,data);
  if (retry.resetBus(now,received) && bus) {
    Wire.end();
    bus = false;
  }
  return received && (data[0]&0x38)==0x20;
}

// Wire can block for several milliseconds. Give it a single owner on core 0.
// On core 1, the current and PWM loop never waits for a new angle under power.
struct Angle { uint32_t started; int raw; bool valid; uint32_t failures; };
QueueHandle_t angles = nullptr;
Angle readAngle() {
  uint8_t data[3] = {};
  const uint32_t started = esp_timer_get_time();
  const bool valid = encoder(data);
  return {started,((data[1]&15)<<8)|data[2],valid,0};
}
void sampleAngle(void *) {
  uint32_t failures = 0;
  for (;;) {
    Angle a = readAngle();
    if (!a.valid) ++failures;
    a.failures = failures;
    xQueueOverwrite(angles,&a);
    vTaskDelay(a.valid ? 1 : pdMS_TO_TICKS(100));
  }
}
}  // namespace

void setup() {
  for (auto pin : stage2::CONTROL) pinMode(pin,INPUT);
  if (authorized) {
    GPIO.out_w1tc = 1u << EN;
    pinMode(EN,OUTPUT);
    digitalWrite(EN,LOW);
  }
  Serial.begin(115200);
  Serial.println(authorized ? "J65 STAGE 4A | M0 VOLTAGE" : "J65 STAGE 4A | LOCKED | NO PWM");
  esp_log_level_set("i2c.master",ESP_LOG_NONE);
  online = start();
  if (!online) {
    WiFi.mode(WIFI_OFF);
    Serial.println("Dashboard unavailable | motor locked");
    return;
  }
  analogReadResolution(12);
  analogSetAttenuation(ADC_11db);
  if (authorized) {
    angles = xQueueCreate(1,sizeof(Angle));
    if (!angles || xTaskCreatePinnedToCore(sampleAngle,"AS5600",4096,nullptr,6,nullptr,0)!=pdPASS)
      jog.end("ENCODER_TASK");
  }
}

void loop() {
  if (!online) { delay(100); return; }
  // Keep mDNS, Wi-Fi reconnects and their logging outside the hold/run loop.
  if (!jog.active()) network.poll(millis());
  if (!authorized || jog.state == State::checking || jog.state == State::ended) {
    for (int i=0; i<32 && Serial.available(); ++i) {
      if (!serial.push(Serial.read())) continue;
      if (!authorized || !strcmp(serial.line,"NET"))
        network.command(serial.line);
      else if (!strcmp(serial.line,"STATUS"))
        Serial.printf("M0 INHIBITED | %s | EN_CMD=%d | DRIVING=%d | CTRL=%d\n",
          jog.status,int((GPIO.out >> EN) & 1u),int(driving),int(out != nullptr));
      memset(serial.line,0,sizeof serial.line);
      break;
    }
  }
  const uint32_t startUs = esp_timer_get_time();
  const bool wasRunning = jog.state == State::running;
  Angle angle = {};
  if (!authorized) angle = readAngle();
  else if (angles) xQueuePeek(angles,&angle,jog.state==State::checking ? pdMS_TO_TICKS(30) : 0);
  Command c{Action::none,0,0,0};
  xQueueReceive(commands,&c,0);
  // A fresh sample must never hide an intervening failed read from the motor loop.
  static uint32_t seenFailures = 0;
  Sample s{angle.valid && angle.failures==seenFailures,angle.raw,
           int(analogReadMilliVolts(stage2::SENSE0_A)),int(analogReadMilliVolts(stage2::SENSE0_B))};
  seenFailures = angle.failures;
  uint64_t now = esp_timer_get_time();
  if (stopRequested) jog.end("STOPPED");
  if (watchdogGap) jog.timing("ADC_WATCHDOG",watchdogGap,2*PAIR_US);
  jog.checkSample(uint32_t(now)-startUs);
  const uint32_t age = uint32_t(now)-angle.started;
  jog.tick(uint32_t(now),s,c.action,c.received,c.transitUs,c.heldMs,age);
  const bool starting = !wasRunning && jog.state==State::running;
  if (starting) vTaskPrioritySet(nullptr,6);
  // USB-only commissioning with the sensor disconnected stays inhibited:
  // never initialize PWM unless the encoder and both biases have settled.
  if (authorized && !out && jog.state == State::ready) {
    static Output hardware;
    if (hardware.init()) out = &hardware;
    else jog.end("DRIVER");
  }
  if (authorized && out) {
    out->apply(startUs,uint32_t(now));
    if (jog.state == State::ended) out = nullptr;
  }
  if (jog.state!=State::running && (wasRunning || starting)) vTaskPrioritySet(nullptr,1);
  static uint32_t published = 0;
  if (wasRunning && jog.state==State::running && uint32_t(now)-published < 20000) return;
  published = uint32_t(now);
  Frame f{now/1000,s,jog.status,jog.travel,jog.sweep,jog.peak39,jog.peak36,jog.elapsed,
          jog.maxPairUs,jog.peakSumMa,jog.faultStage,jog.faultUs,jog.limitUs};
  xQueueOverwrite(latest,&f);
  if (jog.state != State::running) delay(jog.active() ? 1 : 10);
}
