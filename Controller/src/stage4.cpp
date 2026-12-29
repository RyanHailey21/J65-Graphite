// Bench only. M0 voltage drive with AS5600 commutation and velocity feedback.
#include <Arduino.h>
#include <SimpleFOC.h>
#include <Wire.h>
#include <atomic>
#include <drivers/hardware_specific/esp32/esp32_driver_mcpwm.h>
#include <hal/mcpwm_ll.h>
#include <esp_http_server.h>
#include <esp_littlefs.h>
#include <esp_log.h>
#include <esp_timer.h>
#include <lwip/sockets.h>
#include <soc/gpio_struct.h>
#include "Stage2Network.h"
#include "Stage4.h"
#include "Stage4Update.h"
#include "Stage4History.h"
#include "Stage4Page.h"

namespace {
using namespace stage4;
constexpr uint8_t EN = 22;
// Keep the encoder off the network core. During motion the motor task
// releases one read after applying PWM, then runs while Wire waits.
constexpr BaseType_t CONTROL_CORE = 1, NETWORK_CORE = 0;
constexpr UBaseType_t RUN_PRIORITY = 6, ANGLE_PRIORITY = RUN_PRIORITY+1;
static_assert(ARDUINO_RUNNING_CORE == CONTROL_CORE && configTICK_RATE_HZ == 1000,
              "Stage 4A expects the Arduino loop on core 1 and 1 ms ticks");
Jog jog(board, authorized);
FirmwareUpdate firmware;
stage2::Network network;
stage2::Command serial;
stage2::Retry retry;
struct Command { Action action; uint32_t received, transitUs, heldMs, attempt; int degrees; };
// Keep the control task's hot path in instruction RAM. This is not an ISR.
void IRAM_ATTR __attribute__((noinline)) controlTick(uint32_t now, const Sample &s,
                                                     const Command &c, uint32_t age) {
  jog.tick(now,s,c.action,c.received,c.transitUs,c.heldMs,age,c.degrees);
}
std::atomic<uint32_t> attempt{1};
std::atomic<bool> resetPending{false};
struct Frame {
  uint64_t ms;
  Sample sample;
  const char *status;
  int travel;
  uint32_t elapsed, maxLoopUs;
  int peakCommandUv, commandUv;
  const char *faultStage;
  uint32_t faultUs, limitUs;
  uint32_t maxAgeUs, readUs, pendingUs;
  SweepLog::Point onset;
  Rotation rotation;
  int phaseDirection, leadMrad, requestMv, zeroMrad, probeOut, probeBack;
  int feedforwardMv, assistMv, peakAssistMv;
  int alignmentSpan[3];
  uint32_t leadUs;
  int enableTick;
  const SweepLog *log;
  int measuredMilliRpm, availableUv;
  RegulationTimes highSpeed;
  bool canReset, archived;
  bool homed, canHome;
  int excursion, goal, positionMdeg, reachedMdeg, referenceMilliRpm;
  uint32_t reachedUs;
  int peakReferenceMrpm, peakMeasuredMrpm;
  uint32_t outBandUs, returnBandUs, settleRetries;
};
ResultStore history{"/benchfs/j65"};
char bootId[17]={}, imageId[65]={};
bool historyReady=false;
std::atomic<unsigned> historyCount{0}, historyTotal{0}, historyFree{0};
unsigned historySeq=0;
void refreshSpace() {
  size_t total=0,used=0;
  if (esp_littlefs_info("spiffs",&total,&used)!=ESP_OK || used>total) total=used=0;
  historyTotal=total;
  historyFree=total-used;
}
void mountHistory() {
  uint8_t nonce[8];
  esp_fill_random(nonce,sizeof nonce);
  for (unsigned i=0;i<sizeof nonce;++i) snprintf(bootId+2*i,3,"%02x",nonce[i]);
  uint8_t digest[32];
  const auto *app=esp_ota_get_running_partition();
  if (!app || esp_partition_get_sha256(app,digest)!=ESP_OK) return;
  for (unsigned i=0;i<sizeof digest;++i) snprintf(imageId+2*i,3,"%02x",digest[i]);
  const auto *data=esp_partition_find_first(ESP_PARTITION_TYPE_DATA,ESP_PARTITION_SUBTYPE_DATA_SPIFFS,"spiffs");
  if (!data) return;
  // Only initialize an entirely erased data partition. Never format on
  // a failed mount of an existing filesystem or touch the OTA slots.
  bool blank=true;
  uint8_t block[512];
  for (size_t pos=0;blank && pos<data->size;pos+=sizeof block) {
    if (esp_partition_read(data,pos,block,sizeof block)!=ESP_OK) return;
    for (auto v:block) if (v!=0xff) { blank=false; break; }
  }
  esp_vfs_littlefs_conf_t cfg={};
  cfg.base_path="/benchfs";
  cfg.partition_label="spiffs";
  cfg.format_if_mount_failed=blank;
  if (esp_vfs_littlefs_register(&cfg)!=ESP_OK) return;
  if (mkdir(history.root,0700)!=0 && errno!=EEXIST) return;
  unsigned count=0;
  historyReady=history.inventory(count,historySeq);
  historyCount=count;
  refreshSpace();
}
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
  if (driving && (stopRequested || lastInterrupt - refreshed > 2*LOOP_US)) {
    GPIO.out_w1tc = 1u << EN;
    if (!stopRequested) watchdogGap = lastInterrupt - refreshed;
    driving = false;
  }
  portEXIT_CRITICAL_ISR(&mux);
}

// Wake the controller on a separate hardware timer. Never write PWM here.
// The watchdog above remains independent of both the task and this timer.
TaskHandle_t controlTask = nullptr;
volatile uint32_t lastPace = 0;
void IRAM_ATTR pace() {
  lastPace=esp_timer_get_time();
  if (!driving) return;
  BaseType_t wake = pdFALSE;
  vTaskNotifyGiveFromISR(controlTask,&wake);
  if (wake) portYIELD_FROM_ISR();
}

struct Output {
  mcpwm_dev_t *pwm = nullptr;
  uint32_t peak = 0;
  bool bindPwm(const ESP32MCPWMDriverParams *p) {
    // The sole 3PWM driver owns timer 0 in its group.
    if (!p || p->group_id<0 || p->group_id>=SOC_MCPWM_GROUPS ||
        _findLastTimer(p->group_id)!=0 || p->pwm_frequency!=PWM_HZ) return false;
    pwm=MCPWM_LL_GET_HW(p->group_id);
    peak=p->mcpwm_period;
    return peak && mcpwm_ll_timer_get_peak(pwm,0,true)==peak &&
           mcpwm_ll_timer_get_count_mode(pwm,0)==MCPWM_TIMER_COUNT_MODE_UP_DOWN;
  }
  BLDCDriver3PWM driver{32,33,25}; // EN is separate for break-before-make sequencing
  // setPhaseVoltage takes an electrical angle directly. The constructor's
  // mechanical-to-electrical multiplier is unused in this mode.
  BLDCMotor motor{1};
  bool init() {
    if (!authorized || !board.valid()) return false;
    driver.voltage_power_supply = driver.voltage_limit = board.busVolts();
    driver.pwm_frequency = PWM_HZ;
    if (!driver.init() || !bindPwm(static_cast<ESP32MCPWMDriverParams*>(driver.params)))
      return false;
    motor.linkDriver(&driver);
    motor.foc_modulation = FOCModulationType::SinePWM;
    motor.modulation_centered = true;
    driver.disable();
    hw_timer_t *watch = timerBegin(1000000);
    if (!watch) return false;
    timerAttachInterrupt(watch,guard);
    timerAlarm(watch,WATCHDOG_PERIOD_US,true,0);
    controlTask=xTaskGetCurrentTaskHandle();
    hw_timer_t *clock=timerBegin(1000000);
    if (!clock) return false;
    timerAttachInterrupt(clock,pace);
    timerAlarm(clock,CONTROL_PERIOD_US,true,0);
    delay(10);
    const uint32_t watchdog=lastInterrupt, tick=lastPace, now=esp_timer_get_time();
    return watchdog && tick && now-watchdog<SAMPLE_US && now-tick<SAMPLE_US;
  }
  bool neutralLatched(uint32_t now) const {
    // The sole SimpleFOC 3PWM driver uses operators 0A, 0B and 1A.
    // Reading the compare values alone would only verify the shadow writes.
    static_assert(SIMPLEFOC_PWM_ACTIVE_HIGH,"Review neutral PWM polarity");
    mcpwm_gen_stmp_cfg_reg_t ab,c;
    ab.val=pwm->operators[0].gen_stmp_cfg.val;
    c.val=pwm->operators[1].gen_stmp_cfg.val;
    return ab.gen_a_upmethod==1 && ab.gen_b_upmethod==1 && c.gen_a_upmethod==1 &&
      jog.startup.ready(now,peak,
        mcpwm_ll_operator_get_compare_value(pwm,0,0),
        mcpwm_ll_operator_get_compare_value(pwm,0,1),
        mcpwm_ll_operator_get_compare_value(pwm,1,0),
        ab.gen_a_shdw_full || ab.gen_b_shdw_full || c.gen_a_shdw_full);
  }
  void IRAM_ATTR __attribute__((noinline)) apply(uint32_t sampleTime, uint32_t tickTime, bool starting) {
    if (stopRequested) jog.end("STOPPED");
    if (watchdogGap) jog.timing("LOOP_WATCHDOG",watchdogGap,2*LOOP_US);
    if (!(jog.volts >= 0 && jog.volts <= board.ceiling() && jog.volts <= jog.available &&
          jog.radians >= 0 && jog.radians < TWOPI_F)) jog.end("COMMAND");
    auto &startup=jog.startup;
    if (jog.state==State::holding && startup.requested && !startup.loaded) {
      // Only switch after Hold qualifies. EN remains low until the next tick.
      GPIO.out_w1tc = 1u << EN;
      motor.setPhaseVoltage(0,0,0);
      startup.record(esp_timer_get_time());
    }
    if (jog.state==State::running) {
      if (starting) {
        if (driving || (GPIO.out & (1u<<EN)) || jog.volts!=0 || !neutralLatched(tickTime))
          jog.end("PWM_PRELOAD");
      } else {
        // radians is the applied stator vector, including quadrature after
        // alignment. Passing Ud here avoids applying a second 90° shift.
        motor.setPhaseVoltage(0,jog.volts,jog.radians);
      }
    }
    for (;;) {
      portENTER_CRITICAL(&mux);
      if (stopRequested) jog.end("STOPPED");
      const uint32_t now = esp_timer_get_time();
      if (watchdogGap) jog.timing("LOOP_WATCHDOG",watchdogGap,2*LOOP_US);
      jog.checkSample(now-sampleTime);
      const uint32_t timerLimit = jog.state == State::running ? SAMPLE_US : PREP_US;
      if (jog.active() && now - lastInterrupt > timerLimit)
        jog.timing("TIMER_GAP",now-lastInterrupt,timerLimit);
      if (jog.state == State::running && now - tickTime > LOOP_US)
        jog.timing("OUTPUT_AGE",now-tickTime,LOOP_US);
      if (jog.state==State::running && starting) {
        mcpwm_timer_status_reg_t phase;
        phase.val=pwm->timer[0].timer_status.val;
        if (!PwmStartup::lowWindow(phase.timer_value,peak)) {
          // Release the lock between checks. The loop deadline
          // bounds this one-time wait even if the PWM counter stalls.
          portEXIT_CRITICAL(&mux);
          continue;
        }
        GPIO.out_w1ts = 1u << EN;
        startup.enableTick=phase.timer_direction ? -int(phase.timer_value) : int(phase.timer_value);
        startup.leadUs=now-startup.writtenUs;
        driving=true;
      }
      if (jog.state==State::running) {
        refreshed=tickTime;
      } else {
        GPIO.out_w1tc = 1u << EN;
        driving=false;
      }
      portEXIT_CRITICAL(&mux);
      break;
    }
    if (jog.state == State::ended) {
      driver.disable(); // EN already low, park all three PWM channels
    }
  }
};
Output *out = nullptr;
bool inhibited() {
  return !driving && !(GPIO.out & (1u<<EN));
}

// HTTP Stop and the control WebSocket run on different server tasks.
std::atomic<const char *> stopReason{nullptr};
std::atomic<uint32_t> maxBeatGapUs{0}, maxClientGapMs{0}, maxBeatLagUs{0};
std::atomic<uint32_t> skippedEchoes{0}, maxEchoUs{0};
void inhibit(const char *reason) {
  portENTER_CRITICAL(&mux);
  stopRequested = true;
  GPIO.out_w1tc = 1u << EN;
  portEXIT_CRITICAL(&mux);
  const char *label = "UNSPECIFIED";
  for (const char *known : {"BUTTON","POINTERUP","POINTERCANCEL","LOSTPOINTERCAPTURE",
       "BLUR","PAGEHIDE","HIDDEN","TELEMETRY","STALE_VIEW","STATE_CHANGE",
       "WS_CLOSED","WS_FRAME","WS_BACKLOG","WS_STALE","WS_ERROR","WS_ACK"})
    if (!strcmp(reason,known)) { label=known; break; }
  const char *empty=nullptr;
  stopReason.compare_exchange_strong(empty,label);
}

esp_err_t page(httpd_req_t *req) {
  httpd_resp_set_hdr(req,"Cache-Control","no-store");
  httpd_resp_set_hdr(req,"X-Frame-Options","DENY");
  httpd_resp_set_type(req,"text/html; charset=utf-8");
  return httpd_resp_sendstr(req,PAGE);
}
using ResultBuffer=char[4096+48*SweepLog::capacity];
int encode(const Frame &f,ResultBuffer &buf,unsigned sequence=0);
esp_err_t telemetry(httpd_req_t *req) {
  if (firmware.blocked()) {
    httpd_resp_set_status(req,"503 Service Unavailable");
    return httpd_resp_sendstr(req,"M0 parked");
  }
  Frame f;
  // Only this HTTP task can request reset. No reader may follow an old
  // terminal log pointer while the control loop reconstructs the attempt.
  if (resetPending.load() || !xQueuePeek(latest,&f,0) ||
      uint64_t(esp_timer_get_time()/1000) - f.ms > 250) {
    httpd_resp_set_status(req,"503 Service Unavailable");
    return httpd_resp_sendstr(req,"Stale");
  }
  static ResultBuffer buf;
  const int n=encode(f,buf);
  if (n<=0) return ESP_FAIL;
  httpd_resp_set_hdr(req,"Cache-Control","no-store");
  httpd_resp_set_type(req,"application/json");
  return httpd_resp_send(req,buf,n);
}

int encode(const Frame &f,ResultBuffer &buf,unsigned sequence) {
  const auto &onset = f.onset;
  static_assert(WINDOWS==6,"Update telemetry for changed rotation window count");
  const auto &bins = f.rotation.counts;
  const char *reason = stopReason.load();
  using stage5::Servo;
  char details[640]={};
  if (stage5::enabled) {
    const int size=snprintf(details,sizeof details,
      "\"homed\":%s,\"can_home\":%s,\"ratio\":%d,\"excursion_deg\":%d,\"goal_deg\":%d,"
      "\"position_mdeg\":%d,\"reached_mdeg\":%d,\"reached_us\":%u,"
      "\"accel_rpm_s\":%d,\"settle_ms\":%d,\"tolerance_mdeg\":%d,"
      "\"exit_mdeg\":%d,\"headroom_rpm\":%d,"
      "\"finish_mdeg\":%d,\"finish_ms\":%d,\"finish_rpm\":%d,\"finish_mv\":%d,"
      "\"out_band_us\":%u,\"return_band_us\":%u,\"settle_retries\":%u,"
      "\"long_deg\":%d,\"long_duration_ms\":%u,\"cycle_ms\":%u,"
      "\"peak_reference_mrpm\":%d,\"peak_measured_mrpm\":%d,",
      f.homed?"true":"false",f.canHome?"true":"false",RATIO,f.excursion,f.goal,
      f.positionMdeg,f.reachedMdeg,unsigned(f.reachedUs),Servo::accelRpmS,
      Servo::settleMs,Servo::toleranceMdeg,Servo::exitMdeg,Servo::headroomRpm,
      Servo::finishMdeg,Servo::finishMs,Servo::finishRpm,Servo::finishMv,
      unsigned(f.outBandUs),unsigned(f.returnBandUs),unsigned(f.settleRetries),
      Servo::longDegrees,unsigned(Servo::longUs/1000),
      unsigned(cycleUs(f.excursion)/1000),f.peakReferenceMrpm,f.peakMeasuredMrpm);
    if (size<=0 || size>=int(sizeof details)) return ESP_FAIL;
  }
  int n = snprintf(buf,sizeof buf,
    "{\"history_seq\":%u,\"stage\":%d,\"mode\":\"%s\",%s\"locked\":%s,\"ms\":%llu,\"state\":\"%s\",\"field\":\"%s\","
    "\"history_count\":%u,\"history_total\":%u,\"history_free\":%u,"
    "\"attempt\":%u,\"can_reset\":%s,\"inhibited\":%s,"
    "\"boot\":\"%s\",\"app_digest\":\"%s\",\"archived\":%s,\"history_ready\":%s,"
    "\"raw\":%d,\"travel\":%d,\"duration_ms\":%lu,"
    "\"onset_us\":%lu,\"onset_uv\":%d,\"onset_counts\":%d,"
    "\"test\":\"%s\",\"command_uv\":%d,"
    "\"control_period_us\":%u,\"watchdog_period_us\":%u,"
    "\"commutation\":\"encoder_zero_velocity_voltage_pi\",\"phase_direction\":%d,\"lead_mrad\":%d,\"request_mv\":%d,"
    "\"soft_start_us\":%u,\"zero_mrad\":%d,\"probe_counts\":[%d,%d],"
    "\"probe_deg\":%d,\"quadrature_rise_us\":%u,\"pole_pairs\":%d,"
    "\"approach_ms\":%u,\"alignment_span_counts\":[%d,%d,%d],"
    "\"start_mode\":\"single_tap\","
    "\"alignment_mv\":%d,\"kp_mv_per_rpm\":%d,\"ki_mv_per_rpm_s\":%d,"
    "\"ff_entry_uv_per_rpm\":%d,\"ff_knee_rpm\":%d,\"ff_run_uv_per_rpm\":%d,\"max_assist_mv\":%d,\"feedforward_mv\":%d,\"assist_mv\":%d,\"peak_assist_mv\":%d,"
    "\"max_rise_mv_s\":%d,\"high_speed_us\":{\"total\":%u,\"ceiling\":%u,\"recovery\":%u},"
    "\"parked_hold\":true,\"pwm_settle_us\":%u,\"pwm_lead_us\":%u,\"enable_tick\":%d,"
    "\"startup_ms\":%lu,\"ramp_ms\":%lu,\"cruise_mhz\":%d,\"target_rpm\":%d,\"window_ms\":%lu,\"run_counts\":%d,"
    "\"step_rpm\":%d,\"reference_mrpm\":%d,\"measured_mrpm\":%d,\"available_uv\":%d,"
    "\"windows_done\":%u,\"window_counts\":[%d,%d,%d,%d,%d,%d],"
    "\"bus_upper_mv\":%d,\"ceiling_uv\":%d,\"max_loop_us\":%lu,\"peak_command_uv\":%d,"
    "\"beat_gap_us\":%u,\"client_gap_ms\":%u,\"beat_lag_us\":%u,"
    "\"lease_ms\":%u,\"skipped_echoes\":%u,\"max_echo_us\":%u,"
    "\"max_angle_age_us\":%lu,\"read_at_max_us\":%lu,\"after_read_us\":%lu,\"pending_at_max_us\":%lu,"
    "\"elapsed_us\":%lu,\"fault_stage\":\"%s\",\"fault_us\":%lu,\"limit_us\":%lu,\"stop_reason\":\"%s\","
    "\"sweep_log\":[",
    sequence,stage5::enabled ? 5 : 4,stage5::enabled ? "5" : "4A",details,
    authorized ? "false" : "true", (unsigned long long)f.ms, f.status,
    f.sample.valid ? "OK" : "INVALID",historyCount.load(),historyTotal.load(),historyFree.load(),
    unsigned(attempt.load()),f.canReset ? "true" : "false",inhibited() ? "true" : "false",
    bootId,imageId,f.archived ? "true":"false",historyReady ? "true":"false",
    f.sample.valid ? f.sample.raw : -1,
    f.travel,(unsigned long)(END_US/1000),(unsigned long)onset.us,onset.uv,onset.counts,
    stage5::enabled ? "position" : "rotation",f.commandUv,unsigned(CONTROL_PERIOD_US),unsigned(WATCHDOG_PERIOD_US),
    f.phaseDirection,f.leadMrad,f.requestMv,unsigned(SOFT_START_US),
    f.zeroMrad,f.probeOut,f.probeBack,RotorPhase::probeDeg,unsigned(RotorPhase::riseUs),ASSUMED_POLE_PAIRS,
    unsigned(APPROACH_US/1000),f.alignmentSpan[0],f.alignmentSpan[1],f.alignmentSpan[2],
    authorized ? ALIGNMENT_MV : 0,VelocityLoop::kpMvPerRpm,VelocityLoop::kiMvPerRpmS,
    VelocityLoop::ffEntryUvPerRpm,VelocityLoop::ffKneeRpm,VelocityLoop::ffRunUvPerRpm,
    stage5::enabled ? 0 : VelocityLoop::maxAssistMv,f.feedforwardMv,f.assistMv,f.peakAssistMv,
    stage5::enabled ? VoltageControl::servoRiseMvS : VoltageControl::maxRiseMvS,
    unsigned(f.highSpeed.total),unsigned(f.highSpeed.ceiling),unsigned(f.highSpeed.recovery),
    unsigned(PWM_SETTLE_US),unsigned(f.leadUs),f.enableTick,
    (unsigned long)(START_US/1000),stage5::enabled ? 0UL : (unsigned long)(RAMP_US/1000),
    stage5::enabled ? Servo::maxRpm*ASSUMED_POLE_PAIRS*1000/60 : CRUISE_MHZ,
    stage5::enabled ? Servo::maxRpm : MOTOR_RPM,stage5::enabled ? 0UL : (unsigned long)(WINDOW_US/1000),
    f.rotation.started ? f.travel-f.rotation.base : 0,
    stage5::enabled ? 0 : STEP_RPM,f.referenceMilliRpm,f.measuredMilliRpm,f.availableUv,
    f.rotation.completed,bins[0],bins[1],bins[2],bins[3],bins[4],bins[5],
    board.busUpperMv,authorized ? int(lroundf(board.ceiling()*1e6f)) : 0,
    (unsigned long)f.maxLoopUs,f.peakCommandUv,
    unsigned(maxBeatGapUs.load()),unsigned(maxClientGapMs.load()),unsigned(maxBeatLagUs.load()),
    unsigned(LEASE_MS),unsigned(skippedEchoes.load()),unsigned(maxEchoUs.load()),
    (unsigned long)f.maxAgeUs,(unsigned long)f.readUs,(unsigned long)(f.maxAgeUs-f.readUs),
    (unsigned long)f.pendingUs,
    (unsigned long)f.elapsed,f.faultStage,(unsigned long)f.faultUs,(unsigned long)f.limitUs,
    !strcmp(f.status,"STOPPED") && reason ? reason : "");
  if (n <= 0 || size_t(n) >= sizeof buf) return ESP_FAIL;
  if (f.log) {
    for (unsigned i=0;i<f.log->count;++i) {
      const auto &p=f.log->points[i];
      const int k=snprintf(buf+n,sizeof buf-n,"%s[%lu,%d,%d,%u,%u,%d]",
                           i?",":"",(unsigned long)p.us,p.uv,p.counts,unsigned(p.mrad),
                           unsigned(p.requestMv),int(p.rpmTenths));
      if (k<=0 || size_t(k)>=sizeof buf-n) return ESP_FAIL;
      n+=k;
    }
  }
  if (size_t(n)+2 > sizeof buf) return ESP_FAIL;
  buf[n++]=']';
  buf[n++]='}';
  return n;
}

esp_err_t historyDownload(httpd_req_t *req) {
  if (!historyReady || firmware.blocked() || !inhibited() || resetPending.load()) {
    httpd_resp_set_status(req,"503 Service Unavailable");
    return httpd_resp_sendstr(req,"History unavailable or M0 active");
  }
  httpd_resp_set_hdr(req,"Cache-Control","no-store");
  httpd_resp_set_hdr(req,"Content-Disposition","attachment; filename=j65-results.jsonl");
  char count[16];
  snprintf(count,sizeof count,"%u",historyCount.load());
  httpd_resp_set_hdr(req,"X-J65-Records",count);
  httpd_resp_set_type(req,"application/x-ndjson");
  if (!history.stream([&](const char *chunk,size_t n) {
    return inhibited() && httpd_resp_send_chunk(req,chunk,n)==ESP_OK;
  })) return ESP_FAIL;
  return httpd_resp_send_chunk(req,nullptr,0);
}

// HTTP never starts a hold. Only the control loop can consume a reset.
esp_err_t control(httpd_req_t *req) {
  char name[8];
  if (!authorized || req->content_len ||
      httpd_req_get_hdr_value_str(req,"X-Action",name,sizeof name) != ESP_OK)
    return httpd_resp_send_err(req,HTTPD_400_BAD_REQUEST,"Expected action");
  const bool home=stage5::enabled && !strcmp(name,"HOME");
  if (home || !strcmp(name,"RESET")) {
    if (firmware.blocked()) return ESP_FAIL;
    Frame f;
    char id[12], expected[12];
    snprintf(expected,sizeof expected,"%u",unsigned(attempt.load()));
    if (resetPending.load() || !xQueuePeek(latest,&f,0) || (home ? !f.canHome : !f.canReset) ||
        !inhibited() || f.commandUv ||
        httpd_req_get_hdr_value_str(req,"X-Attempt",id,sizeof id)!=ESP_OK ||
        strcmp(id,expected)) {
      httpd_resp_set_status(req,"409 Conflict");
      return httpd_resp_sendstr(req,"Attempt or state changed");
    }
    if (home) {
      char value[8]={};
      if (httpd_req_get_hdr_value_str(req,"X-Degrees",value,sizeof value)!=ESP_OK ||
          !stage5::Servo::parse(value)) return httpd_resp_send_err(req,HTTPD_400_BAD_REQUEST,"Invalid angle");
      Command c{Action::home,uint32_t(esp_timer_get_time()),0,0,attempt.load(),stage5::Servo::parse(value)};
      if (xQueueSend(commands,&c,0)!=pdTRUE) return ESP_FAIL;
    } else resetPending.store(true);
    httpd_resp_set_status(req,"202 Accepted");
    return httpd_resp_send(req,"",0);
  }
  if (strcmp(name,"STOP")) return httpd_resp_send_err(req,HTTPD_400_BAD_REQUEST,"Unknown action");
  char reason[24] = {};
  httpd_req_get_hdr_value_str(req,"X-Stop",reason,sizeof reason);
  inhibit(reason);
  httpd_resp_set_status(req,"204 No Content");
  return httpd_resp_send(req,"",0);
}

// Only the control server owns these. Socket reuse cannot resume a hold.
int owner = -1;
uint32_t ownerAttempt = 0;
Heartbeat heartbeat;
void socketClosed(httpd_handle_t, int fd) {
  if (fd == owner) {
    owner = -1;
    if (ownerAttempt==attempt.load() && !resetPending.load()) inhibit("WS_CLOSED");
  }
  close(fd);
}

esp_err_t stream(httpd_req_t *req) {
  if (!authorized || firmware.blocked()) return ESP_FAIL;
  const int fd = httpd_req_to_sockfd(req);
  if (req->method == HTTP_GET) {
    char origin[96], host[80];
    if (fd<0 || httpd_req_get_hdr_value_str(req,"Origin",origin,sizeof origin)!=ESP_OK ||
        httpd_req_get_hdr_value_str(req,"Host",host,sizeof host)!=ESP_OK ||
        strncmp(origin,"http://",7)) return ESP_FAIL;
    char *port=strrchr(host,':');
    if (!port || strcmp(port,":81")) return ESP_FAIL;
    *port=0;
    if (strcasecmp(origin+7,host)) return ESP_FAIL;
    const int on=1;
    if (setsockopt(fd,IPPROTO_TCP,TCP_NODELAY,&on,sizeof on)) return ESP_FAIL;
    if (resetPending.load()) return ESP_FAIL;
    return ESP_OK;
  }
  if (resetPending.load()) return ESP_FAIL;
  const uint32_t id=attempt.load();
  if (ownerAttempt!=id) {
    owner=-1;
    ownerAttempt=id;
    heartbeat={};
  }
  char msg[32] = {};
  httpd_ws_frame_t f = {};
  f.payload = reinterpret_cast<uint8_t *>(msg);
  if (httpd_ws_recv_frame(req,&f,sizeof msg-1)!=ESP_OK || !f.final ||
      f.type!=HTTPD_WS_TYPE_TEXT || !f.len || f.len>=sizeof msg || strlen(msg)!=f.len) {
    if (fd==owner) inhibit("WS_FRAME");
    return ESP_FAIL;
  }
  // Allow an idle commissioning check of this socket without claiming a hold.
  if (!strcmp(msg,"STATUS") && owner==-1) {
    Frame snapshot;
    if (!xQueuePeek(latest,&snapshot,0)) return ESP_FAIL;
    httpd_ws_frame_t reply = {};
    reply.type=HTTPD_WS_TYPE_TEXT;
    reply.payload=(uint8_t *)snapshot.status;
    reply.len=strlen(snapshot.status);
    return httpd_ws_send_frame(req,&reply);
  }
  if (!strncmp(msg,"STOP ",5)) { inhibit(msg+5); return ESP_OK; }
  if (stopRequested || fd<0 || (owner!=-1 && fd!=owner)) return ESP_FAIL;
  if (!Heartbeat::stripAttempt(msg,id)) return ESP_FAIL;
  const uint32_t now = esp_timer_get_time();
  if (owner==-1) {
    Frame latestFrame;
    if (strcmp(msg,"H0") || !xQueuePeek(latest,&latestFrame,0) ||
        (stage5::enabled && !latestFrame.homed) || strcmp(latestFrame.status,"READY")) return ESP_FAIL;
    owner = fd;
  }
  const uint32_t previousMs=heartbeat.elapsedMs;
  static uint32_t lastArrival=0;
  if (!heartbeat.accept(msg,now)) { inhibit("WS_STALE"); return ESP_FAIL; }
  if (heartbeat.elapsedMs && now-lastArrival>maxBeatGapUs.load()) maxBeatGapUs=now-lastArrival;
  lastArrival=now;
  const uint32_t spacing=heartbeat.elapsedMs-previousMs;
  if (spacing>maxClientGapMs.load()) maxClientGapMs=spacing;
  if (now-heartbeat.leaseUs>maxBeatLagUs.load()) maxBeatLagUs=now-heartbeat.leaseUs;
  Command hold{Action::hold,now,now-heartbeat.leaseUs,heartbeat.elapsedMs,id,0};
  // Only H0 can begin a hold. Never replay a backlog of heartbeat frames.
  Command pending;
  if (!xQueuePeek(commands,&pending,0) || pending.heldMs)
    xQueueOverwrite(commands,&hold);
  // Receipt of a valid beat only. An echo cannot extend the lease.
  if (!heartbeat.echoDue(now)) { ++skippedEchoes; return ESP_OK; }
  httpd_ws_frame_t ack = {};
  ack.type=HTTPD_WS_TYPE_TEXT;
  ack.payload=f.payload;
  ack.len=strlen(msg);
  const uint32_t before=esp_timer_get_time();
  if (httpd_ws_send_frame(req,&ack)!=ESP_OK) { inhibit("WS_ACK"); return ESP_FAIL; }
  const uint32_t elapsed=uint32_t(esp_timer_get_time())-before;
  if (elapsed>maxEchoUs.load()) maxEchoUs=elapsed;
  return ESP_OK;
}

#ifdef J65_BENCH_OTA
// A signed receipt covers every exact file name and SHA-256, including
// the final newline. No wildcard, format, or unauthenticated delete API.
esp_err_t pruneHistory(httpd_req_t *req) {
  constexpr char tag[]="J65-PRUNE-1\n";
  constexpr size_t prefix=105, offset=prefix+sizeof(tag)-1, row=27+32;
  const size_t size=req->content_len;
  Frame f;
  if (!historyReady || firmware.blocked() || !inhibited() || resetPending.load() ||
      !xQueuePeek(latest,&f,0) || f.commandUv ||
      !(f.canReset || (!f.homed && !strcmp(f.status,"READY")) || !strcmp(f.status,"WAIT_ENCODER")) ||
      size<=offset || size>offset+128*row || (size-offset)%row ||
      historyCount.load()<ResultStore::keep+(size-offset)/row)
    return FirmwareUpdate::conflict(req);
  static uint8_t packet[offset+128*row];
  const uint32_t start=millis();
  for (size_t pos=0;pos<size;) {
    const int n=FirmwareUpdate::receiveChunk(req,reinterpret_cast<char*>(packet)+pos,size-pos,start,5000);
    if (n<=0) return ESP_FAIL;
    pos+=n;
  }
  uint8_t hash[32];
  if (memcmp(packet+prefix,tag,sizeof(tag)-1) ||
      mbedtls_sha256(packet+prefix,size-prefix,hash,0) || memcmp(hash,packet,32) ||
      !firmware.verify(packet))
    return httpd_resp_send_err(req,HTTPD_403_FORBIDDEN,"Invalid archive acknowledgement");
  // The control task must grant a fresh park. Never unlock an OTA park.
  if (!firmware.requestPark(false)) return FirmwareUpdate::conflict(req);
  unsigned retired=0;
  for (size_t pos=offset;pos<size;pos+=row) {
    char id[28]={};
    memcpy(id,packet+pos,27);
    if (!history.retire(id,historyCount.load(),[&](FILE *in) {
      mbedtls_sha256_context ctx;
      mbedtls_sha256_init(&ctx);
      uint8_t chunk[1024];
      int rc=mbedtls_sha256_starts(&ctx,0);
      while (!rc) {
        const size_t n=fread(chunk,1,sizeof chunk,in);
        if (!n) break;
        rc=mbedtls_sha256_update(&ctx,chunk,n);
      }
      if (!rc) rc=mbedtls_sha256_finish(&ctx,hash);
      mbedtls_sha256_free(&ctx);
      return !rc && !memcmp(hash,packet+pos+27,32);
    })) break;
    --historyCount;
    ++retired;
  }
  refreshSpace();
  xQueueReset(commands);
  firmware.state.store(FirmwareUpdate::idle);
  char response[128];
  snprintf(response,sizeof response,
      "{\"removed\":%u,\"history_count\":%u,\"history_free\":%u,\"history_total\":%u}",
      retired,historyCount.load(),historyFree.load(),historyTotal.load());
  httpd_resp_set_type(req,"application/json");
  return httpd_resp_sendstr(req,response);
}

esp_err_t updateRequest(httpd_req_t *req) {
  Frame f;
  const bool stopped=inhibited() && !resetPending.load() &&
      (firmware.state.load()==FirmwareUpdate::parked ||
       (xQueuePeek(latest,&f,0) && !f.commandUv &&
        (f.canReset || !strcmp(f.status,"READY") || !strcmp(f.status,"WAIT_ENCODER"))));
  return req->method==HTTP_GET ? firmware.info(req,stopped) : firmware.receive(req,stopped);
}
#endif

bool start() {
  latest = xQueueCreate(1,sizeof(Frame));
  commands = xQueueCreate(1,sizeof(Command));
  if (!latest || !commands || !network.begin(authorized)) return false;
  httpd_handle_t server = nullptr;
  httpd_config_t cfg = HTTPD_DEFAULT_CONFIG();
  cfg.core_id = NETWORK_CORE;
#ifdef J65_BENCH_OTA
  firmware.begin();
  const auto defaultStack=cfg.stack_size;
  cfg.stack_size=12288;  // mbedTLS signature and ESP-IDF image validation
#endif
  if (authorized) cfg.max_open_sockets = 4;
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
  r.uri="/history.jsonl";
  r.handler=historyDownload;
  if (!add()) return false;
  r.uri = "/bench";
  r.method = HTTP_POST;
  r.handler = control;
  if (!add()) return false;
#ifdef J65_BENCH_OTA
  r.uri="/history/prune";
  r.handler=pruneHistory;
  if (!add()) return false;
  r.uri="/firmware";
  r.handler=updateRequest;
  if (!add()) return false;
  r.method=HTTP_GET;
  if (!add()) return false;
  cfg.stack_size=defaultStack;
#endif
  // Slow dashboard requests must not block the WebSocket receiver.
  // Each ESP-IDF server needs its own internal UDP control port as well.
  httpd_handle_t dashboard=server;
  cfg.server_port=81;
  ++cfg.ctrl_port;
  ++cfg.task_priority;
  cfg.max_open_sockets=2;
  cfg.close_fn=socketClosed;
  server=nullptr;
  if (httpd_start(&server,&cfg)!=ESP_OK) { httpd_stop(dashboard); return false; }
  r.uri = stage5::enabled ? "/joint" : "/rotate-current";
  r.method = HTTP_GET;
  r.is_websocket = true;
  r.handler = stream;
  if (!add()) { httpd_stop(dashboard); return false; }
  return true;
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

// Wire has one owner. While it blocks on I2C the motor task can run.
struct Angle { uint32_t started, readUs; int raw; bool valid; uint32_t failures; };
QueueHandle_t angles = nullptr;
TaskHandle_t angleTask = nullptr;
std::atomic<bool> paced{false};
std::atomic<uint32_t> readStarted{0};
Angle readAngle() {
  uint8_t data[3] = {};
  const uint32_t started = esp_timer_get_time();
  readStarted.store(started, std::memory_order_relaxed);
  const bool valid = encoder(data);
  return {started,uint32_t(esp_timer_get_time())-started,((data[1]&15)<<8)|data[2],valid,0};
}
void sampleAngle(void *) {
  Serial.printf("AS5600 core=%d priority=%u\n",int(xPortGetCoreID()),unsigned(uxTaskPriorityGet(nullptr)));
  uint32_t failures = 0;
  for (;;) {
    if (firmware.blocked()) { delay(10); continue; }
    Angle a = readAngle();
    if (!a.valid) ++failures;
    a.failures = failures;
    xQueueOverwrite(angles,&a);
    // Coalesce notifications. Idle reads and missing-sensor retries remain
    // independent of the slower dashboard and stationary checks.
    ulTaskNotifyTake(pdTRUE, paced.load() ? portMAX_DELAY : (a.valid ? 1 : pdMS_TO_TICKS(100)));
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
  if (stage5::enabled)
    Serial.println(authorized ? "J65 STAGE 5 | M0 JOINT SERVO" : "J65 STAGE 5 | LOCKED | NO PWM");
  else Serial.println(authorized ? "J65 STAGE 4A | M0 VOLTAGE | VELOCITY PI" : "J65 STAGE 4A | LOCKED | NO PWM");
  esp_log_level_set("i2c.master",ESP_LOG_NONE);
  if (authorized) mountHistory();
  online = start();
  if (!online) {
    WiFi.mode(WIFI_OFF);
    Serial.println("Dashboard unavailable | motor locked");
    return;
  }
  if (authorized) {
    angles = xQueueCreate(1,sizeof(Angle));
    if (!angles || xTaskCreatePinnedToCore(sampleAngle,"AS5600",4096,nullptr,
                                           ANGLE_PRIORITY,&angleTask,CONTROL_CORE)!=pdPASS)
      jog.end("ENCODER_TASK");
  }
}

void loop() {
  if (!online) { delay(100); return; }
  // Never let a networking task decide from a stale idle snapshot. Once
  // parked, no reset, heartbeat, or queued command can exit this branch.
  if (firmware.blocked() && firmware.park(!resetPending.load() && inhibited() &&
      !jog.volts && (jog.resettable() || jog.state==State::ready ||
                     !strcmp(jog.status,"WAIT_ENCODER")))) {
    network.poll(millis());
    delay(10);
    return;
  }
  static uint32_t maxAgeUs = 0, readUs = 0, pendingUs = 0;
  static bool recorded=false, saved=false;
  if (resetPending.load()) {
    if (jog.reset(board,authorized,!out && inhibited())) {
      recorded=saved=false;
      xQueueReset(latest);
      xQueueReset(commands);
      ++attempt;
      portENTER_CRITICAL(&mux);
      stopRequested=false;
      watchdogGap=0;
      portEXIT_CRITICAL(&mux);
      stopReason.store(nullptr);
      maxBeatGapUs=0; maxClientGapMs=0; maxBeatLagUs=0;
      skippedEchoes=0; maxEchoUs=0;
      maxAgeUs=readUs=pendingUs=0;
    }
    resetPending.store(false);
  }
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
  // Coalesce missed ticks. A failed timer must never leave the loop blocked.
  const bool wasRunning = jog.state==State::running;
  const bool missedTick=wasRunning && !ulTaskNotifyTake(pdTRUE,pdMS_TO_TICKS(2));
  const uint32_t startUs = esp_timer_get_time();
  Angle angle = {};
  if (!authorized) angle = readAngle();
  Command c{};
  if (xQueueReceive(commands,&c,0) && c.attempt!=attempt.load()) c={};
  Sample s{};
  const uint32_t newestStart = readStarted.load(std::memory_order_relaxed);
  if (authorized && angles) xQueuePeek(angles,&angle,0);
  // A fresh sample must never hide an intervening failed read from the motor loop.
  static uint32_t seenFailures = 0;
  s.valid=angle.valid && angle.failures==seenFailures;
  s.raw=angle.raw;
  seenFailures = angle.failures;
  uint64_t now = esp_timer_get_time();
  if (stopRequested) jog.end("STOPPED");
  if (watchdogGap) jog.timing("LOOP_WATCHDOG",watchdogGap,2*LOOP_US);
  if (missedTick) jog.end("PACE_TIMEOUT");
  jog.checkSample(uint32_t(now)-startUs);
  const uint32_t age = uint32_t(now)-angle.started;
  if (wasRunning && age > maxAgeUs) {
    maxAgeUs = age;
    readUs = angle.readUs;
    // If a newer read started but did not publish, its time overlaps
    // after_read_us. Ignore an older snapshot if preempted before peek.
    const uint32_t pending = uint32_t(now)-newestStart;
    pendingUs = pending < age ? pending : 0;
  }
  controlTick(uint32_t(now),s,c,age);
  const bool starting = !wasRunning && jog.state==State::running;
  if (starting) {
    ulTaskNotifyTake(pdTRUE,0); // discard notifications from a prior attempt
    vTaskPrioritySet(nullptr,RUN_PRIORITY);
  }
  // Initialize PWM only after the encoder confirms standstill.
  if (authorized && !out && jog.state == State::ready) {
    static Output hardware;
    // PWM and both timers are allocated just once.
    static const bool initialized = hardware.init();
    if (initialized) out = &hardware;
    else jog.end("DRIVER");
  }
  if (authorized && out) {
    out->apply(startUs,uint32_t(now),starting);
    if (jog.state == State::ended) out = nullptr;
  }
  if (jog.state==State::running) {
    if (starting) paced=true;
    if (jog.encoder.due(readStarted.load(),angle.started))
      xTaskNotifyGive(angleTask);
  } else if (wasRunning || starting) {
    paced=false;
    xTaskNotifyGive(angleTask);
    vTaskPrioritySet(nullptr,1);
  }
  static uint32_t published = 0;
  if (wasRunning && jog.state==State::running && uint32_t(now)-published < 20000) return;
  published = uint32_t(now);
  Frame f{now/1000,s,jog.status,jog.travel,jog.elapsed,jog.maxLoopUs,
          jog.peakCommandUv,int(jog.volts*1e6f+.5f),
          jog.faultStage,jog.faultUs,jog.limitUs,maxAgeUs,readUs,pendingUs,
          jog.confirmed ? jog.log.onset : SweepLog::Point{},jog.rotation,
          jog.phase.direction,int(lroundf(jog.phase.lead*TWOPI_F*1000.f)),
          jog.elapsed ? int(jog.velocity.requestV*1000+.5f) : 0,
          jog.phase.locked ? int(lroundf(jog.phase.zero*TWOPI_F*1000.f)) : -1,
          int(lroundf(jog.phase.outbound)),int(lroundf(jog.phase.returning)),
          int(jog.velocity.feedforwardV*1000+.5f),int(jog.velocity.assistV*1000+.5f),
          int(jog.velocity.peakAssistV*1000+.5f),
          {jog.phase.a.span(),jog.phase.b.span(),jog.phase.c.span()},
          jog.startup.leadUs,jog.startup.enableTick,
          jog.state==State::ended ? &jog.log : nullptr,
          int(lroundf(jog.speed.rpm*1000.f)),int(lroundf(jog.available*1e6f)),
          jog.highSpeed,
          authorized && !out && inhibited() && jog.resettable(),saved,
          jog.servo.joint.homed(),stage5::enabled && authorized && jog.state==State::ready &&
          !strcmp(jog.status,"READY") && !jog.servo.excursion && jog.servo.joint.stationary(uint32_t(now)),
          jog.servo.excursion,jog.servo.goal(),int(lroundf(jog.servo.position*1000.f)),jog.servo.reachedMdeg,
          int(lroundf((stage5::enabled ? jog.servo.reference : referenceRpm(jog.elapsed))*1000.f)),
          jog.servo.reachedUs,int(lroundf(jog.servo.peakRef*1000.f)),
          int(lroundf(jog.servo.peakMeasured*1000.f)),
          jog.servo.firstBandUs[0],jog.servo.firstBandUs[1],jog.servo.settleRetries};
  // Record once, after the driver is parked and before publishing Reset.
  // No flash writes, file I/O or serialization during motion.
  if (jog.state==State::ended && !recorded && authorized && !out && inhibited() && !f.commandUv) {
    recorded=true;
    if (historyReady) {
      static ResultBuffer record;
      char id[32];
      snprintf(id,sizeof id,"%s-%010u",bootId,unsigned(attempt.load()));
      f.archived=true;
      const int n=encode(f,record,historySeq+1);
      saved=f.archived=n>0 && history.append(id,record,size_t(n));
      if (saved) { ++historySeq; ++historyCount; }
      refreshSpace();
      f.ms=esp_timer_get_time()/1000;
    }
  }
  xQueueOverwrite(latest,&f);
  if (jog.state != State::running) delay(jog.active() ? 1 : (stage5::enabled ? 3 : 10));
}
