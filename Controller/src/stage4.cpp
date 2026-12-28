// Bench only. M0 current feedback, ramp acquisition and encoder commutation.
#include <Arduino.h>
#include <SimpleFOC.h>
#include <Wire.h>
#include <atomic>
#include <drivers/hardware_specific/esp32/esp32_driver_mcpwm.h>
#include <esp_adc/adc_oneshot.h>
#include <esp_adc/adc_cali_scheme.h>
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
struct Command { Action action; uint32_t received, transitUs, heldMs, attempt; };
std::atomic<uint32_t> attempt{1};
std::atomic<bool> resetPending{false};
struct Frame {
  uint64_t ms;
  Sample sample;
  const char *status;
  int travel, peak39, peak36;
  uint32_t elapsed, maxPairUs, adcAtMaxUs, afterAdcUs;
  int peakSumMa, peakMedianMa, peakCommandUv;
  int feedbackMa, commandUv;
  const char *faultStage;
  uint32_t faultUs, limitUs;
  uint32_t maxAgeUs, readUs, pendingUs;
  uint32_t windowMisses;
  SweepLog::Point onset;
  Rotation rotation;
  int phaseDirection, phaseErrorMrad, seedDirection;
  unsigned biasExcursions;
  const CurrentTrace *trace;
  const SweepLog *log;
  bool canReset, archived;
};
ResultStore history{"/benchfs/j65"};
char bootId[17]={}, imageId[65]={};
bool historyReady=false;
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
  historyReady=mkdir(history.root,0700)==0 || errno==EEXIST;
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
  if (driving && (stopRequested || lastInterrupt - refreshed > 2*PAIR_US)) {
    GPIO.out_w1tc = 1u << EN;
    if (!stopRequested) watchdogGap = lastInterrupt - refreshed;
    driving = false;
  }
  portEXIT_CRITICAL_ISR(&mux);
}

// ADC1 only. Keep the same mux order and IDF calibration during bias
// acquisition and motion. Both raw readings always reach the pair check.
struct CurrentADC {
  adc_oneshot_unit_handle_t unit = nullptr;
  // Both channels share a 12-bit calibration. Cache the driver's exact mV
  // for each code once so the real-time path only performs two lookups.
  int16_t millivolts[4096];
  bool calibrated = false;
  adc_channel_t a, b;
  mcpwm_dev_t *pwm = nullptr;
  uint32_t peak = 0;
  uint32_t windowMisses = 0;
  bool begin() {
    adc_unit_t ua, ub;
    if (adc_oneshot_io_to_channel(stage2::SENSE0_A,&ua,&a)!=ESP_OK ||
        adc_oneshot_io_to_channel(stage2::SENSE0_B,&ub,&b)!=ESP_OK ||
        ua!=ADC_UNIT_1 || ub!=ua || a==b) return false;
    adc_oneshot_unit_init_cfg_t init = {};
    init.unit_id = ua;
    adc_oneshot_chan_cfg_t channel = {};
    channel.bitwidth = ADC_BITWIDTH_12;
    channel.atten = ADC_ATTEN_DB_12;
    adc_cali_line_fitting_config_t cfg = {};
    cfg.unit_id=ua;
    cfg.atten=channel.atten;
    cfg.bitwidth=channel.bitwidth;
    adc_cali_handle_t cal=nullptr;
    if (adc_oneshot_new_unit(&init,&unit)!=ESP_OK ||
        adc_oneshot_config_channel(unit,a,&channel)!=ESP_OK ||
        adc_oneshot_config_channel(unit,b,&channel)!=ESP_OK ||
        adc_cali_create_scheme_line_fitting(&cfg,&cal)!=ESP_OK) return false;
    int code=0;
    for (auto &entry:millivolts) {
      int mv;
      if (adc_cali_raw_to_voltage(cal,code++,&mv)!=ESP_OK || mv<INT16_MIN || mv>INT16_MAX) {
        adc_cali_delete_scheme_line_fitting(cal);
        return false;
      }
      entry=int16_t(mv);
    }
    adc_cali_delete_scheme_line_fitting(cal);
    calibrated=true;
    return true;
  }
  bool sync(const ESP32MCPWMDriverParams *p) {
    // The sole 3PWM driver owns timer 0 in its group.
    if (!p || p->group_id<0 || p->group_id>=SOC_MCPWM_GROUPS ||
        _findLastTimer(p->group_id)!=0 || p->pwm_frequency!=PWM_HZ) return false;
    pwm=MCPWM_LL_GET_HW(p->group_id);
    peak=p->mcpwm_period;
    return peak && mcpwm_ll_timer_get_peak(pwm,0,true)==peak &&
           mcpwm_ll_timer_get_count_mode(pwm,0)==MCPWM_TIMER_COUNT_MODE_UP_DOWN;
  }
  bool convert(adc_channel_t ch, bool syncPwm, Conversion &v, uint32_t &requested) {
    if (!calibrated) { jog.end("ADC_INIT"); return false; }
    if (syncPwm) {
      if (!pwm) { jog.end("PWM_SYNC"); return false; }
      const uint32_t start=esp_timer_get_time();
      for (;;) {
        requested=esp_timer_get_time();
        if (requested-start>=PAIR_US) {
          jog.timing("PWM_WINDOW",requested-start,PAIR_US);
          return false;
        }
        mcpwm_timer_status_reg_t phase;
        phase.val=pwm->timer[0].timer_status.val;
        if (!sampleWindow(phase.timer_value,phase.timer_direction,peak)) continue;
        v.phase=phase.timer_direction ? -int(phase.timer_value) : int(phase.timer_value);
        break;
      }
      if (requested-start>=40) ++windowMisses;
    } else {
      requested=esp_timer_get_time();
    }
    if (adc_oneshot_read(unit,ch,&v.raw)!=ESP_OK) { jog.end("ADC_CONVERT"); return false; }
    if (syncPwm) {
      mcpwm_timer_status_reg_t phase;
      phase.val=pwm->timer[0].timer_status.val;
      v.returned=phase.timer_direction ? -int(phase.timer_value) : int(phase.timer_value);
    }
    v.duration=uint32_t(esp_timer_get_time())-requested;
    return true;
  }
  void pair(Sample &s, bool syncPwm) {
    // GPIO39 had fewer isolated steps as the second conversion. No dummy
    // reads, retries or averaging. Preserve A/B identity for the Clarke loop.
    static_assert(stage2::SENSE0_B==36 && stage2::SENSE0_A==39,"Review ADC order");
    uint32_t ta, tb;
    if (!convert(b,syncPwm,s.adc.b,tb) || !convert(a,syncPwm,s.adc.a,ta)) return;
    s.adc.skew=-int(ta-tb);
    s.adc.requested39=ta;
    if (unsigned(s.adc.a.raw)>=4096 || unsigned(s.adc.b.raw)>=4096) {
      jog.end("ADC_CAL");
      return;
    }
    s.mv39=millivolts[s.adc.a.raw];
    s.mv36=millivolts[s.adc.b.raw];
  }
} currentADC;

struct Output {
  BLDCDriver3PWM driver{32,33,25}; // EN is separate for break-before-make sequencing
  // setPhaseVoltage takes an electrical angle directly. The constructor's
  // mechanical-to-electrical multiplier is unused in this mode.
  BLDCMotor motor{1};
  bool init() {
    if (!authorized || !board.valid()) return false;
    driver.voltage_power_supply = driver.voltage_limit = board.busVolts();
    driver.pwm_frequency = PWM_HZ;
    if (!driver.init() || !currentADC.sync(static_cast<ESP32MCPWMDriverParams*>(driver.params)))
      return false;
    motor.linkDriver(&driver);
    motor.foc_modulation = FOCModulationType::SinePWM;
    motor.modulation_centered = true;
    driver.disable();
    hw_timer_t *watch = timerBegin(1000000);
    if (!watch) return false;
    timerAttachInterrupt(watch,guard);
    timerAlarm(watch,WATCHDOG_PERIOD_US,true,0);
    delay(10);
    return lastInterrupt && uint32_t(esp_timer_get_time()) - lastInterrupt < SAMPLE_US;
  }
  bool neutralLatched(uint32_t now) const {
    // The sole SimpleFOC 3PWM driver uses operators 0A, 0B and 1A.
    // Reading the compare values alone would only verify the shadow writes.
    static_assert(SIMPLEFOC_PWM_ACTIVE_HIGH,"Review neutral PWM polarity");
    auto *pwm=currentADC.pwm;
    mcpwm_gen_stmp_cfg_reg_t ab,c;
    ab.val=pwm->operators[0].gen_stmp_cfg.val;
    c.val=pwm->operators[1].gen_stmp_cfg.val;
    return ab.gen_a_upmethod==1 && ab.gen_b_upmethod==1 && c.gen_a_upmethod==1 &&
      jog.trace.startup.ready(now,currentADC.peak,
        mcpwm_ll_operator_get_compare_value(pwm,0,0),
        mcpwm_ll_operator_get_compare_value(pwm,0,1),
        mcpwm_ll_operator_get_compare_value(pwm,1,0),
        ab.gen_a_shdw_full || ab.gen_b_shdw_full || c.gen_a_shdw_full);
  }
  void apply(uint32_t sampleTime, uint32_t pairTime, bool starting) {
    if (stopRequested) jog.end("STOPPED");
    if (watchdogGap) jog.timing("ADC_WATCHDOG",watchdogGap,2*PAIR_US);
    if (!(jog.volts >= 0 && jog.volts <= board.ceiling() &&
          jog.radians >= 0 && jog.radians < TWOPI_F)) jog.end("COMMAND");
    auto &startup=jog.trace.startup;
    if (jog.state==State::holding && startup.requested && !startup.loaded) {
      // Only switch after Hold qualifies. EN remains low across the next pair.
      GPIO.out_w1tc = 1u << EN;
      motor.setPhaseVoltage(0,0,0);
      startup.record(esp_timer_get_time());
    }
    if (jog.state==State::running) {
      if (starting) {
        if (driving || (GPIO.out & (1u<<EN)) || jog.volts!=0 || !neutralLatched(pairTime))
          jog.end("PWM_PRELOAD");
      } else {
        motor.setPhaseVoltage(0,jog.volts,jog.radians);
      }
    }
    for (;;) {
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
      if (jog.state==State::running && starting) {
        mcpwm_timer_status_reg_t phase;
        phase.val=currentADC.pwm->timer[0].timer_status.val;
        if (!PwmStartup::lowWindow(phase.timer_value,currentADC.peak)) {
          // Release the lock between checks. The original pair deadline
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
        refreshed=pairTime;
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

using ResultBuffer=char[6144+72*SweepLog::capacity];
int encode(const Frame &f,ResultBuffer &buf);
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

int encode(const Frame &f,ResultBuffer &buf) {
  const auto &onset = f.onset;
  static_assert(WINDOWS==6,"Update telemetry for changed rotation window count");
  const auto &bins = f.rotation.counts;
  const char *reason = stopReason.load();
  int n = snprintf(buf,sizeof buf,
    "{\"stage\":4,\"mode\":\"4A\",\"locked\":%s,\"ms\":%llu,\"state\":\"%s\",\"field\":\"%s\","
    "\"attempt\":%u,\"can_reset\":%s,\"inhibited\":%s,"
    "\"boot\":\"%s\",\"app_digest\":\"%s\",\"archived\":%s,\"history_ready\":%s,"
    "\"raw\":%d,\"mv39\":%d,\"mv36\":%d,\"travel\":%d,"
    "\"window_misses\":%lu,\"duration_ms\":%lu,\"onset_us\":%lu,\"onset_uv\":%d,"
    "\"onset_ma\":%d,\"onset_median_ma\":%d,\"onset_counts\":%d,"
    "\"test\":\"rotation\",\"target_clarke_ma\":%d,\"feedback_ma\":%d,\"command_uv\":%d,"
    "\"control_period_us\":0,\"watchdog_period_us\":%u,\"raw_backoff_ma\":%d,"
    "\"commutation\":\"encoder_cruise\",\"phase_direction\":%d,\"phase_error_mrad\":%d,"
    "\"soft_start_us\":%u,\"seed_direction\":%d,"
    "\"bias_excursions\":%u,"
    "\"hold_pwm_sync\":true,\"parked_hold\":true,\"pwm_settle_us\":%u,\"pwm_lead_us\":%u,\"enable_tick\":%d,"
    "\"first_pair_us\":%u,\"first_delta_mv\":[%d,%d],"
    "\"fast_start_ma\":%d,\"fast_full_ma\":%d,\"max_decay_mv_s\":%d,"
    "\"adc_first_gpio\":%u,\"adc_rise_pct\":[%u,%u],\"max_skew_us\":%u,\"sum_skew_us\":%u,"
    "\"startup_ms\":%lu,\"ramp_ms\":%lu,\"cruise_mhz\":%d,\"target_rpm\":%d,\"window_ms\":%lu,\"run_counts\":%d,"
    "\"windows_done\":%u,\"window_counts\":[%d,%d,%d,%d,%d,%d],"
    "\"peak_delta_mv\":[%d,%d],\"bus_upper_mv\":%d,\"ceiling_uv\":%d,"
    "\"peak_sum_ma\":%d,\"max_pair_us\":%lu,\"adc_at_max_us\":%lu,\"after_adc_us\":%lu,"
    "\"peak_median_ma\":%d,\"peak_command_uv\":%d,\"trip_ma\":%d,"
    "\"beat_gap_us\":%u,\"client_gap_ms\":%u,\"beat_lag_us\":%u,"
    "\"lease_ms\":%u,\"skipped_echoes\":%u,\"max_echo_us\":%u,"
    "\"max_angle_age_us\":%lu,\"read_at_max_us\":%lu,\"after_read_us\":%lu,\"pending_at_max_us\":%lu,"
    "\"elapsed_us\":%lu,\"fault_stage\":\"%s\",\"fault_us\":%lu,\"limit_us\":%lu,\"stop_reason\":\"%s\","
    "\"adc_pairs\":%u,\"isolated_steps\":[%u,%u,%u,%u],\"current_trace\":[",
    authorized ? "false" : "true", (unsigned long long)f.ms, f.status,
    f.sample.valid ? "OK" : "INVALID",
    unsigned(attempt.load()),f.canReset ? "true" : "false",inhibited() ? "true" : "false",
    bootId,imageId,f.archived ? "true":"false",historyReady ? "true":"false",
    f.sample.valid ? f.sample.raw : -1,
    f.sample.mv39,f.sample.mv36,f.travel,
    (unsigned long)f.windowMisses,(unsigned long)(END_US/1000),(unsigned long)onset.us,
    onset.uv,onset.rawMa,onset.medianMa,onset.counts,
    authorized ? TARGET_MA : 0,f.feedbackMa,f.commandUv,
    unsigned(WATCHDOG_PERIOD_US),BACKOFF_MA,
    f.phaseDirection,f.phaseErrorMrad,unsigned(SOFT_START_US),f.seedDirection,f.biasExcursions,
    unsigned(PWM_SETTLE_US), f.trace ? unsigned(f.trace->startup.leadUs) : 0u,
    f.trace ? f.trace->startup.enableTick : 0,
    f.trace ? unsigned(f.trace->first.us) : 0u,
    f.trace ? int(f.trace->first.a) : 0, f.trace ? int(f.trace->first.b) : 0,
    FAST_START_MA,FAST_FULL_MA,MAX_DECAY_MV_S,
    unsigned(stage2::SENSE0_B),unsigned(ADC_RISE_MIN),unsigned(ADC_RISE_MAX),
    f.trace ? unsigned(f.trace->maxSkewUs) : 0, f.trace ? unsigned(f.trace->sumSkewUs) : 0,
    (unsigned long)(START_US/1000),(unsigned long)(RAMP_US/1000),CRUISE_MHZ,MOTOR_RPM,(unsigned long)(WINDOW_US/1000),
    f.rotation.started ? f.travel-f.rotation.base : 0,
    f.rotation.completed,bins[0],bins[1],bins[2],bins[3],bins[4],bins[5],
    f.peak39,f.peak36,
    board.busUpperMv,authorized ? int(lroundf(board.ceiling()*1e6f)) : 0,
    f.peakSumMa,(unsigned long)f.maxPairUs,
    (unsigned long)f.adcAtMaxUs,(unsigned long)f.afterAdcUs,
    f.peakMedianMa,f.peakCommandUv,LIMIT_MA,
    unsigned(maxBeatGapUs.load()),unsigned(maxClientGapMs.load()),unsigned(maxBeatLagUs.load()),
    unsigned(LEASE_MS),unsigned(skippedEchoes.load()),unsigned(maxEchoUs.load()),
    (unsigned long)f.maxAgeUs,(unsigned long)f.readUs,(unsigned long)(f.maxAgeUs-f.readUs),
    (unsigned long)f.pendingUs,
    (unsigned long)f.elapsed,f.faultStage,(unsigned long)f.faultUs,(unsigned long)f.limitUs,
    !strcmp(f.status,"STOPPED") && reason ? reason : "",
    f.trace ? unsigned(f.trace->pairs) : 0,
    f.trace ? unsigned(f.trace->isolated[0]) : 0, f.trace ? unsigned(f.trace->isolated[1]) : 0,
    f.trace ? unsigned(f.trace->isolated[2]) : 0, f.trace ? unsigned(f.trace->isolated[3]) : 0);
  if (n <= 0 || size_t(n) >= sizeof buf) return ESP_FAIL;
  for (unsigned pass=0;pass<3;++pass) {
    if (pass) {
      const int k=pass==1 ?
          snprintf(buf+n,sizeof buf-n,"],\"trigger_index\":%d,\"near_trip\":[",
                   f.trace && f.trace->eventCount ? int(f.trace->trigger) : -1) :
          snprintf(buf+n,sizeof buf-n,"],\"first_step39\":[");
      if (k<=0 || size_t(k)>=sizeof buf-n) return ESP_FAIL;
      n+=k;
    }
    if (!f.trace) continue;
    const unsigned count=pass==0 ? f.trace->count : pass==1 ? f.trace->eventCount :
                         (f.trace->hasFirst39 ? 3 : 0);
    for (unsigned i=0;i<count;++i) {
      const auto &p = pass==0 ? f.trace->oldest(i) : pass==1 ? f.trace->event[i] : f.trace->first39[i];
      const auto &adc=p.adc;
      const int k = snprintf(buf+n,sizeof buf-n,"%s[%lu,%d,%d,%u,%u,%d,%d,%d,%d,%d,%u,%u,%u,%u,%d,%d]",
                             i?",":"",(unsigned long)p.us,p.a,p.b,unsigned(p.uv),unsigned(p.mrad),
                             adc.skew,adc.a.raw,adc.b.raw,adc.a.phase,adc.b.phase,
                             unsigned(adc.a.duration),unsigned(adc.b.duration),
                             unsigned(adc.requested39),unsigned(adc.requested39+adc.skew),
                             adc.a.returned,adc.b.returned);
      if (k<=0 || size_t(k)>=sizeof buf-n) return ESP_FAIL;
      n += k;
    }
  }
  const int header=snprintf(buf+n,sizeof buf-n,"],\"sweep_log\":[");
  if (header<=0 || size_t(header)>=sizeof buf-n) return ESP_FAIL;
  n+=header;
  if (f.log) {
    for (unsigned i=0;i<f.log->count;++i) {
      const auto &p=f.log->points[i];
      const int k=snprintf(buf+n,sizeof buf-n,"%s[%lu,%d,%d,%d,%d,%d,%d,%d,%u]",
                           i?",":"",(unsigned long)p.us,p.uv,p.rawMa,p.medianMa,p.counts,
                           p.feedbackMa,int(p.delta39),int(p.delta36),unsigned(p.mrad));
      if (k<=0 || size_t(k)>=sizeof buf-n) return ESP_FAIL;
      n+=k;
    }
  }
  if (size_t(n)+2 > sizeof buf) return ESP_FAIL;
  buf[n++]=']';
  if (f.trace && f.trace->hold.us) {
    const auto &h=f.trace->hold;
    const int k=snprintf(buf+n,sizeof buf-n,
      ",\"hold_adc\":{\"us\":%u,\"mv\":[%d,%d],\"delta_mv\":[%d,%d],\"ticks\":[%d,%d],"
      "\"parked_mv\":[%d,%d],\"neutral_pairs\":%u,\"first_bias_delta_mv\":[%d,%d],"
      "\"last_bias_us\":%u,\"last_bias_delta_mv\":[%d,%d]}",
      unsigned(h.us),h.mv39,h.mv36,h.delta39,h.delta36,h.phase39,h.phase36,
      f.trace->parked.mv39,f.trace->parked.mv36,f.trace->neutralPairs,
      f.trace->firstBias.delta39,f.trace->firstBias.delta36,
      unsigned(f.trace->lastBias.us),f.trace->lastBias.delta39,f.trace->lastBias.delta36);
    if (k<=0 || size_t(k)>=sizeof buf-n) return ESP_FAIL;
    n+=k;
  }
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
  if (!strcmp(name,"RESET")) {
    if (firmware.blocked()) return ESP_FAIL;
    Frame f;
    char id[12], expected[12];
    snprintf(expected,sizeof expected,"%u",unsigned(attempt.load()));
    if (resetPending.load() || !xQueuePeek(latest,&f,0) || !f.canReset ||
        !inhibited() || f.commandUv ||
        httpd_req_get_hdr_value_str(req,"X-Attempt",id,sizeof id)!=ESP_OK ||
        strcmp(id,expected)) {
      httpd_resp_set_status(req,"409 Conflict");
      return httpd_resp_sendstr(req,"No stopped attempt to reset");
    }
    resetPending.store(true);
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
        strcmp(latestFrame.status,"READY")) return ESP_FAIL;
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
  Command hold{Action::hold,now,now-heartbeat.leaseUs,heartbeat.elapsedMs,id};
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
  r.uri = "/rotate-current";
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
  Serial.println(authorized ? "J65 STAGE 4A | M0 VOLTAGE | CURRENT FEEDBACK" : "J65 STAGE 4A | LOCKED | NO PWM");
  esp_log_level_set("i2c.master",ESP_LOG_NONE);
  if (authorized) mountHistory();
  online = start();
  if (!online) {
    WiFi.mode(WIFI_OFF);
    Serial.println("Dashboard unavailable | motor locked");
    return;
  }
  if (!currentADC.begin()) jog.end("ADC_INIT");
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
  static uint32_t adcAtMaxUs = 0, afterAdcUs = 0;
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
      maxAgeUs=readUs=pendingUs=currentADC.windowMisses=0;
      adcAtMaxUs=afterAdcUs=0;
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
  const uint32_t startUs = esp_timer_get_time();
  const bool wasRunning = jog.state == State::running;
  Angle angle = {};
  if (!authorized) angle = readAngle();
  Command c{};
  if (xQueueReceive(commands,&c,0) && c.attempt!=attempt.load()) c={};
  Sample s{};
  const uint32_t adcStart = esp_timer_get_time();
  // Synchronize as soon as neutral PWM starts, before raising EN.
  currentADC.pair(s,jog.syncAdcToPwm());
  const uint32_t adcDone = esp_timer_get_time();
  // Consume the newest angle even if it arrived during ADC conversion.
  const uint32_t newestStart = readStarted.load(std::memory_order_relaxed);
  if (authorized && angles) xQueuePeek(angles,&angle,0);
  // A fresh sample must never hide an intervening failed read from the motor loop.
  static uint32_t seenFailures = 0;
  s.valid=angle.valid && angle.failures==seenFailures;
  s.raw=angle.raw;
  seenFailures = angle.failures;
  uint64_t now = esp_timer_get_time();
  if (stopRequested) jog.end("STOPPED");
  if (watchdogGap) jog.timing("ADC_WATCHDOG",watchdogGap,2*PAIR_US);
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
  const uint32_t priorMax = jog.maxPairUs;
  jog.tick(uint32_t(now),s,c.action,c.received,c.transitUs,c.heldMs,age);
  // Include the triggering interval even when monitor() rejects a late pair.
  if (jog.maxPairUs>priorMax) {
    adcAtMaxUs=adcDone-adcStart;
    afterAdcUs=uint32_t(now)-adcDone;
  }
  const bool starting = !wasRunning && jog.state==State::running;
  if (starting) vTaskPrioritySet(nullptr,RUN_PRIORITY);
  // USB-only commissioning with the sensor disconnected stays inhibited:
  // never initialize PWM unless the encoder and both biases have settled.
  if (authorized && !out && jog.state == State::ready) {
    static Output hardware;
    // PWM, ADC sync and the independent timer are allocated just once.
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
    if (requestAngle(uint32_t(esp_timer_get_time()),readStarted.load(),angle.started))
      xTaskNotifyGive(angleTask);
  } else if (wasRunning || starting) {
    paced=false;
    xTaskNotifyGive(angleTask);
    vTaskPrioritySet(nullptr,1);
  }
  static uint32_t published = 0;
  if (wasRunning && jog.state==State::running && uint32_t(now)-published < 20000) return;
  published = uint32_t(now);
  Frame f{now/1000,s,jog.status,jog.travel,jog.peak39,jog.peak36,jog.elapsed,
          jog.maxPairUs,adcAtMaxUs,afterAdcUs,jog.peakSumMa,jog.peakMedianMa,jog.peakCommandUv,
          int(jog.regulator.filteredMa+.5f),int(jog.volts*1e6f+.5f),
          jog.faultStage,jog.faultUs,jog.limitUs,maxAgeUs,readUs,pendingUs,
          currentADC.windowMisses,jog.confirmed ? jog.log.onset : SweepLog::Point{},jog.rotation,
          jog.phase.locked ? jog.phase.direction : 0,int(jog.phase.error*TWOPI_F*1000.f),
          jog.seedDirection,jog.trace.biasExcursions,
          // Terminal data is immutable until reset.
          jog.state==State::ended ? &jog.trace : nullptr,
          jog.state==State::ended ? &jog.log : nullptr,
          authorized && !out && inhibited() && jog.resettable(),saved};
  // Record once, after the driver is parked and before publishing Reset.
  // No flash writes, file I/O or serialization during motion.
  if (jog.state==State::ended && !recorded && authorized && !out && inhibited() && !f.commandUv) {
    recorded=true;
    if (historyReady) {
      static ResultBuffer record;
      char id[32];
      snprintf(id,sizeof id,"%s-%010u",bootId,unsigned(attempt.load()));
      f.archived=true;
      const int n=encode(f,record);
      saved=f.archived=n>0 && history.append(id,record,size_t(n));
      f.ms=esp_timer_get_time()/1000;
    }
  }
  xQueueOverwrite(latest,&f);
  if (jog.state != State::running) delay(jog.active() ? 1 : 10);
}
