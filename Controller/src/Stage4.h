#pragma once
#include <new>
#include "Stage2.h"
#include "CurrentLoop.h"
#include "Stage5.h"

namespace stage4 {
// Change only after a separate commissioning review. No NVS or network overrides.
constexpr bool POWER_STAGE=false;
constexpr bool METER_VERIFIED=false;
struct Bench {
  bool activeHighM0Verified, driveSecured;
  // Upper bound for the regulated 12 V bench rail, including meter uncertainty.
  int busUpperMv;
  // Retained for aggregate initialization from prior commissioning receipts.
  bool inlineM0Verified;
  constexpr bool valid() const {
    return activeHighM0Verified && driveSecured &&
        busUpperMv >= 12000 && busUpperMv <= 12300;
  }
  constexpr float busVolts() const { return busUpperMv / 1000.f; }
  // Outer bound on regulator output, not a voltage setpoint.
  static constexpr int baseMv = 360, kneeMv = 760;
  static constexpr int commandMv = stage5::enabled ? 1360 : kneeMv;
  constexpr float ceiling() const { return valid() ? commandMv / 1000.f : 0.f; }
};
constexpr Bench board = {};
constexpr bool authorized = POWER_STAGE && METER_VERIFIED && board.valid();
static_assert(!POWER_STAGE || authorized, "M0 requires reviewed supply, driver and fixture");
constexpr uint32_t CONTROL_PERIOD_US = 500;
constexpr uint32_t LOOP_US = 1000;
constexpr uint32_t WATCHDOG_PERIOD_US = 1000;
static_assert(CONTROL_PERIOD_US < LOOP_US && LOOP_US == WATCHDOG_PERIOD_US,
              "Allow control task to run between independent watchdog ticks");
constexpr uint32_t PWM_HZ = 25000;
constexpr uint32_t PWM_SETTLE_US = 2*(1000000/PWM_HZ);
// One timer-zero transfers the last shadow write. Allow a second period
// for both compare edges before permitting EN.
struct PwmStartup {
  bool requested = false, loaded = false;
  uint32_t writtenUs = 0, leadUs = 0;
  int enableTick = 0;
  void record(uint32_t now) { writtenUs=now; loaded=true; }
  bool settled(uint32_t now) const {
    return loaded && now-writtenUs>=PWM_SETTLE_US;
  }
  bool ready(uint32_t now, uint32_t peak, uint32_t a, uint32_t b, uint32_t c,
             bool pending) const {
    return settled(now) && peak && !(peak&1u) &&
           !pending && a==peak/2 && b==a && c==a;
  }
  // With active-high, center-aligned PWM at 50%, all three outputs are
  // low near the peak. Keep clear of both compare edges.
  static constexpr bool lowWindow(uint32_t count, uint32_t peak) {
    return peak && count<=peak && count*4>=peak*3;
  }
};
// Unloaded Stage 4A only. Tolerate TCP delivery stalls, not a paused sender.
constexpr uint32_t LEASE_MS = 250;
constexpr uint32_t CLIENT_GAP_MS = 150;
constexpr uint32_t SAMPLE_US = 4000;
// Tolerate one missed encoder interval, never an invalid
// read. The independent gate watchdog keeps running.
constexpr uint32_t ENCODER_US = 2*SAMPLE_US;
// Issue a read between PWM updates. A late transfer never creates a backlog.
constexpr uint32_t ANGLE_PERIOD_US = 1500;
static_assert(ANGLE_PERIOD_US+LOOP_US < SAMPLE_US, "Allow for I2C completion");
static_assert(ANGLE_PERIOD_US % CONTROL_PERIOD_US == 0, "Schedule reads on whole control ticks");
struct AngleSchedule {
  unsigned remaining=0;
  bool due(uint32_t started, uint32_t published) {
    if (remaining) --remaining;
    if (remaining || started!=published) return false;
    remaining=ANGLE_PERIOD_US/CONTROL_PERIOD_US;
    return true;
  }
};
constexpr uint32_t PREP_US = 20000; // EN low during hold qualification
constexpr uint32_t APPROACH_US=400000;
constexpr uint32_t START_US = 1500000+APPROACH_US, CONFIRM_US = 10000;
constexpr uint32_t WINDOW_US = 1000000, WINDOWS = 6;
constexpr uint32_t RAMP_US = 1500000;
constexpr uint32_t HANDOFF_US=START_US+RAMP_US;
constexpr uint32_t END_US=HANDOFF_US+(2*WINDOWS-1)*WINDOW_US;
constexpr int STEP_RPM = 50, MOTOR_RPM = STEP_RPM*WINDOWS, ASSUMED_POLE_PAIRS = j65::POLE_PAIRS;
constexpr float ENTRY_HZ = 2.f/3.f, STEP_HZ = STEP_RPM*ASSUMED_POLE_PAIRS/60.f;
constexpr float CRUISE_HZ = MOTOR_RPM*ASSUMED_POLE_PAIRS/60.f;
constexpr int CRUISE_MHZ = int(CRUISE_HZ*1000.f+.5f);
static_assert(WINDOW_US==1000000 && WINDOWS==6,"Review step timing, travel and telemetry");
// Each pair of seconds is a plateau and a linear ramp to the next one.
inline float referenceRpm(uint32_t us) {
  if (us<START_US) return 0.f; // stationary alignment and direction probe
  if (us<HANDOFF_US)
    return (ENTRY_HZ+(STEP_HZ-ENTRY_HZ)*float(us-START_US)/RAMP_US)*60.f/ASSUMED_POLE_PAIRS;
  if (us>=END_US) return MOTOR_RPM;
  const uint32_t x=us-HANDOFF_US;
  return STEP_RPM*(1.f+x/(2*WINDOW_US)+fmaxf(0.f,(x%(2*WINDOW_US))*1e-6f-1.f));
}
// Keep the voltage envelope independent of calibration dwell time.
constexpr float SLEW_V_PER_S = .240f;
constexpr uint32_t SOFT_START_US = 200000;
inline float startupCeiling(uint32_t us) {
  // Integrate a linear increase from zero to the original maximum slew.
  const float equivalent = us<SOFT_START_US ? .5f*us*float(us)/SOFT_START_US
                                            : us-.5f*SOFT_START_US;
  return SLEW_V_PER_S*equivalent*1e-6f;
}
constexpr int TRAVEL_COUNTS = 34*4096; // 32.78 nominal motor turns, 204° output limit
// Stage 5 can still be coasting when its reference drops to zero. Bound
// plausible travel using the speed measured *before* the new encoder step.
// Stage 4A retains its original 4 ms envelope.
inline int stepLimit(float reference,uint32_t dt,float measured=0.f) {
  if (!stage5::enabled && reference<=STEP_RPM) return 24;
  const float rpm=stage5::enabled
      ? fminf(stage5::Servo::overspeedRpm,fmaxf(reference,fabsf(measured))) : reference;
  const uint32_t limit=stage5::enabled ? ENCODER_US : SAMPLE_US;
  const float expected=rpm*4096.f/60000000.f*(dt>limit ? limit : dt);
  return int(fmaxf(24.f,expected+12.f));
}
struct Speed {
  uint32_t start=0;
  int base=0;
  float rpm=0;
  uint32_t record(uint32_t stamp,int travel) {
    const uint32_t dt=stamp-start;
    if (dt<20000) return 0;
    rpm=(travel-base)*(60000000.f/4096.f)/dt;
    start=stamp;
    base=travel;
    return dt;
  }
  float ceiling(float reference,int direction) const {
    // A bounded lead breaks the speed/voltage deadlock under drag.
    // No lead at rest, in reverse or when demand is below measured speed.
    const float measured=direction*rpm;
    const float lead=stage5::enabled ?
        fminf(stage5::Servo::headroomRpm,fmaxf(0.f,measured-STEP_RPM)) : 0.f;
    const float forward=fminf(reference,measured+lead);
    const float fraction=fmaxf(0.f,fminf(1.f,(forward-STEP_RPM)/(MOTOR_RPM-STEP_RPM)));
    if (stage5::enabled && forward>MOTOR_RPM) {
      const float high=fminf(1.f,(forward-MOTOR_RPM)/(stage5::Servo::maxRpm-MOTOR_RPM));
      return (Bench::kneeMv+(Bench::commandMv-Bench::kneeMv)*high)/1000.f;
    }
    return (Bench::baseMv+(Bench::kneeMv-Bench::baseMv)*fraction)/1000.f;
  }
};
constexpr int MOTION_COUNTS = 16;
// Both 857853F4DF5D traces handed off close to 173 mV.
constexpr int ALIGNMENT_MV = 175;
static_assert(ALIGNMENT_MV>0 && ALIGNMENT_MV<=Bench::baseMv,"Alignment voltage envelope");
constexpr uint32_t MAX_CYCLE_US = stage5::enabled ? stage5::Servo::longUs : END_US;
constexpr uint32_t MAX_HOLD_MS = 1000 + MAX_CYCLE_US/1000 + LEASE_MS;
constexpr uint32_t cycleUs(int excursion) {
  return stage5::enabled && stage5::Servo::longMove(excursion) ? MAX_CYCLE_US : END_US;
}

// One-way velocity PI in volts. Seed from the last alignment command.
struct VelocityLoop {
  static constexpr int kpMvPerRpm=1, kiMvPerRpmS=10;
  static constexpr int ffEntryUvPerRpm=1600, ffKneeRpm=25, ffRunUvPerRpm=2000;
  static constexpr int maxAssistMv=25;
  // 541C5872C7F2: robust command slope ~2.12 mV/rpm over 28 plateaus.
  // Keep the launch slope through 25 rpm and join the segments continuously.
  static float feedforward(float reference) {
    const float entry=ENTRY_HZ*60.f/ASSUMED_POLE_PAIRS;
    const float low=fmaxf(0.f,fminf(reference,ffKneeRpm)-entry);
    const float high=fmaxf(0.f,reference-ffKneeRpm);
    return (ffEntryUvPerRpm*low+ffRunUvPerRpm*high)*1e-6f;
  }
  float feedforwardV=0, assistV=0, peakAssistV=0;
  float integralV=0, requestV=0, recovery=0;
  uint32_t slowUs=0;
  void begin(float applied) { integralV=requestV=applied; }
  const char *update(float reference,float forward,uint32_t dt,float applied,float ceiling,
                     bool checkStall=true) {
    if (forward > (stage5::enabled ? stage5::Servo::overspeedRpm : MOTOR_RPM*1.2f)) return "OVERSPEED";
    slowUs=checkStall && forward<3.f ? slowUs+dt : 0;
    if (slowUs>=80000) return "STALL";
    const float error=reference-forward;
    feedforwardV=feedforward(reference);
    // Low-speed recovery follows fresh, forward, underspeed samples.
    // Fade out by 12 rpm or the first plateau. No extra stall time.
    const float lag=fminf(1.f,fmaxf(0.f,error/10.f));
    const float launch=checkStall && forward>=0 && reference<STEP_RPM ?
        lag*fmaxf(0.f,1.f-forward/12.f)*fminf(1.f,(STEP_RPM-reference)/10.f) : 0.f;
    assistV=maxAssistMv*.001f*launch;
    peakAssistV=fmaxf(peakAssistV,assistV);
    const float base=feedforwardV+assistV+kpMvPerRpm*.001f*error;
    // Integrate only into usable voltage headroom. Permit downward
    // correction even when the feedforward alone exceeds the ceiling.
    integralV=fminf(integralV,ceiling);
    const float room=ceiling-base;
    if (error>0 && requestV<=applied && integralV<room)
      integralV=fminf(room,integralV+kiMvPerRpmS*error*dt*1e-9f);
    else if (error<0 && integralV+base>0)
      integralV=fmaxf(-feedforwardV,integralV+kiMvPerRpmS*error*dt*1e-9f);
    requestV=fmaxf(0.f,fminf(ceiling,integralV+base));
    const float blend=fmaxf(0.f,fminf(1.f,(fminf(reference,forward)-STEP_RPM)/STEP_RPM));
    const float cruise=blend*fmaxf(0.f,fminf(1.f,error/STEP_RPM));
    // Maintain recovery through the first plateau. Fade it out by 100 rpm
    // as the normal cruise response takes over. Assist still ends at 50.
    const float low=fminf(1.f,fmaxf(0.f,2.f-reference/STEP_RPM));
    recovery=checkStall && forward>=0 ? fmaxf(low*lag,cruise) : 0.f;
    return nullptr;
  }
};


// Measure three settled encoder positions with the existing nonblocking
// sample stream. Travel is unwrapped, including across the AS5600 seam.
struct AlignmentWindow {
  int low=0, high=0, sum=0;
  unsigned n=0;
  uint32_t first=0, last=0;
  void add(uint32_t stamp,int travel) {
    if (!n) { low=high=travel; first=stamp; }
    if (travel<low) low=travel;
    if (travel>high) high=travel;
    last=stamp;
    sum+=travel;
    ++n;
  }
  int span() const { return high-low; }
  bool settled() const { return n>=6 && last-first>=30000 && span()<=12; }
  float mean() const { return float(sum)/n; }
};

struct RotorPhase {
  static constexpr float turnsPerCount=ASSUMED_POLE_PAIRS/4096.f;
  static constexpr int probeDeg=120;
  static constexpr float probe=probeDeg/360.f;
  static constexpr uint32_t approachUs=800000, firstUs=approachUs+APPROACH_US;
  static constexpr uint32_t secondUs=firstUs+350000, moveUs=180000;
  static constexpr uint32_t riseUs=100000, sampleUs=60000;
  static_assert(approachUs+moveUs+sampleUs<firstUs && secondUs+moveUs+sampleUs<START_US &&
                firstUs+moveUs+sampleUs<secondUs,
                "Allow the rotor to settle before sampling");
  AlignmentWindow a,b,c;
  bool locked=false;
  int direction=0;
  float zero=0, initialLead=0, lead=0, outbound=0, returning=0;
  static float wrap(float turns) { return turns-floorf(turns); }
  static float ease(uint32_t dt,uint32_t duration) {
    const float x=fminf(1.f,float(dt)/duration);
    return x*x*(3.f-2.f*x);
  }
  // Approach A and C from the same field direction to reduce bias from
  // breakaway friction. Only the subsequent A-B-C probe calibrates zero.
  static float alignField(uint32_t us) {
    if (us<approachUs) return 2.f*probe;
    if (us<firstUs) return probe*(2.f-ease(us-approachUs,moveUs));
    if (us<secondUs) return probe*(1.f+ease(us-firstUs,moveUs));
    return probe*(2.f-ease(us-secondUs,moveUs));
  }
  void observe(uint32_t stamp,int travel) {
    if (stamp>=firstUs-sampleUs && stamp<firstUs) a.add(stamp,travel);
    if (stamp>=secondUs-sampleUs && stamp<secondUs) b.add(stamp,travel);
    if (stamp>=START_US-sampleUs && stamp<START_US) c.add(stamp,travel);
  }
  const char *calibrate(int raw,int travel) {
    if (!a.settled() || !b.settled() || !c.settled() || fabsf(travel-c.mean())>12)
      return "ALIGN_UNSTABLE";
    outbound=b.mean()-a.mean();
    returning=c.mean()-b.mean();
    // Both signed legs must match the commanded arc within 45 electrical
    // degrees. A stationary, reversed-on-one-leg or slipped probe fails.
    const int sign=outbound<0 ? -1 : 1;
    if (fabsf(sign*outbound*turnsPerCount-probe)>.125f ||
        fabsf(sign*returning*turnsPerCount+probe)>.125f)
      return "ALIGN_TRAVEL";
    if (fabsf((outbound+returning)*turnsPerCount)>1.f/12.f)
      return "ALIGN_RETURN";
    direction=sign;
    // Average opposite approaches to reduce static friction bias. Convert
    // the unwrapped midpoint to an absolute electrical zero, modulo one turn.
    const float mid=raw-travel+.5f*(b.mean()+c.mean());
    zero=wrap(sign*mid*turnsPerCount-1.5f*probe);
    initialLead=wrap(probe-rotor(raw)+.5f)-.5f;
    locked=true;
    return nullptr;
  }
  float rotor(int raw) const { return direction*raw*turnsPerCount-zero; }
  float field(uint32_t us,int raw,float advance,int torqueSign=1) {
    if (!locked) return alignField(us);
    // Blend from the last alignment vector to the requested quadrature. Every
    // propulsion command follows the encoder, even before the first plateau.
    lead=initialLead+(.25f*torqueSign-initialLead)*ease(us-START_US,riseUs);
    return wrap(rotor(raw)+lead+advance);
  }
};

// Accumulate control intervals only above the first speed reference.
struct RegulationTimes {
  uint32_t total=0, ceiling=0, recovery=0;
};

// Inline into controlTick so Xtensa places code and literals together.
#ifdef ARDUINO_ARCH_ESP32
#define J65_CONTROL_CODE __attribute__((always_inline))
#else
#define J65_CONTROL_CODE
#endif
struct VoltageControl {
  static constexpr int maxRiseMvS=480;
  // Match the running feedforward slope to the servo acceleration.
  static constexpr int servoRiseMvS=stage5::Servo::accelRpmS*VelocityLoop::ffRunUvPerRpm/1000;
  static float J65_CONTROL_CODE update(float volts, float ceiling, uint32_t dtUs,
      bool freshAngle, const VelocityLoop *pi=nullptr, RegulationTimes *times=nullptr,
      bool servoMoving=false) {
    const float dt=dtUs*1e-6f;
    const float request=pi ? pi->requestV : ALIGNMENT_MV*.001f;
    const float extra=pi ? (maxRiseMvS*.001f-SLEW_V_PER_S)*pi->recovery : 0.f;
    const float slew=stage5::enabled && servoMoving ? servoRiseMvS*.001f : SLEW_V_PER_S+extra;
    const float rise=freshAngle ? slew : 0.f;
    const float next=fmaxf(volts-dt*4*SLEW_V_PER_S,fminf(request,volts+dt*rise));
    if (times) {
      times->total+=dtUs;
      if (fminf(next,ceiling)>volts+dt*SLEW_V_PER_S) times->recovery+=dtUs;
    }
    if (times && next>=ceiling) times->ceiling+=dtUs;
    return fmaxf(0.f,fminf(ceiling,next));
  }
};

enum class Action { none, hold, stop, home };
enum class State { checking, ready, holding, running, ended };

// One ordered WebSocket stream per attempt. H<n> carries milliseconds since
// the Start click. Bound its lease by the earliest observed transport delay so
// buffered frames cannot buy extra time when a stalled link catches up.
struct Heartbeat {
  bool started = false;
  uint32_t elapsedMs = 0, leaseUs = 0;
  uint32_t lastEchoUs = 0;
  // Process every beat. During catch-up, skip redundant echoes of delayed
  // frames, but always echo the first beat and the return to fresh timing.
  bool echoDue(uint32_t now) {
    if (elapsedMs && now-leaseUs>=25000 && now-lastEchoUs<25000) return false;
    lastEchoUs=now;
    return true;
  }
  static bool stripAttempt(char *msg, uint32_t id) {
    char *tag=strchr(msg,'@');
    if (!tag || *msg!='H') return false;
    char expected[12];
    snprintf(expected,sizeof expected,"%u",unsigned(id));
    if (strcmp(tag+1,expected)) return false;
    *tag=0;
    return true;
  }
  bool accept(const char *text, uint32_t now) {
    if (*text++ != 'H' || !*text) return false;
    uint32_t ms = 0;
    for (; *text; ++text) {
      if (*text<'0' || *text>'9') return false;
      ms = ms*10 + (*text-'0');
      if (ms > MAX_HOLD_MS) return false;
    }
    if (!started) {
      if (ms) return false;
      started = true;
      leaseUs = now;
    } else {
      if (ms<=elapsedMs || ms-elapsedMs>=CLIENT_GAP_MS || now-leaseUs>=LEASE_MS*1000)
        return false;
      leaseUs += (now-leaseUs < (ms-elapsedMs)*1000) ? now-leaseUs : (ms-elapsedMs)*1000;
    }
    elapsedMs = ms;
    return true;
  }
};
struct Sample {
  bool valid;
  int raw;
};

// A sparse log survives Wi-Fi polling gaps. Export only after shutdown.
struct SweepLog {
  struct Point {
    uint32_t us;
    int uv, counts;
    uint16_t mrad;
    uint16_t requestMv;
    int16_t rpmTenths;
  };
  static constexpr uint32_t period = 50000;
  static constexpr unsigned initial = HANDOFF_US/period;
  static constexpr unsigned capacity = initial+(MAX_CYCLE_US-HANDOFF_US)/(2*period)+2;
  Point points[capacity] = {}, onset = {};
  unsigned count = 0;
  void record(Point p) {
    const unsigned due=count<initial ? count*period : HANDOFF_US+(count-initial)*2*period;
    if (count < capacity && p.us >= due) points[count++] = p;
  }
};

// Ignore startup alignment. Use signed motor encoder counts only. The
// classification neither assumes pole count nor controls the drive.
struct Rotation {
  int base = 0, last = 0, low = 0, high = 0;
  int counts[WINDOWS] = {};
  unsigned completed = 0;
  bool started = false, measuring = false, forward = true, reverse = true;
  void record(uint32_t us, int travel) {
    if (us<START_US) return;
    if (!started) {
      base=last=low=high=travel;
      started=true;
    }
    if (travel>high) high=travel;
    if (travel<low) low=travel;
    if (high-travel>=MOTION_COUNTS) forward=false;
    if (travel-low>=MOTION_COUNTS) reverse=false;
    // Measure only plateaus. Reversal checks above cover ramps as well.
    const uint32_t open=HANDOFF_US+2*completed*WINDOW_US;
    if (completed>=WINDOWS || us<open) return;
    if (!measuring) { last=travel; measuring=true; }
    if (us-open>=WINDOW_US) {
      const int change=travel-last;
      counts[completed++]=change;
      measuring=false;
      if (change<MOTION_COUNTS) forward=false;
      if (change>-MOTION_COUNTS) reverse=false;
    }
  }
  bool sustained() const { return completed==WINDOWS && (forward || reverse); }
  bool onSpeed(unsigned through=WINDOWS) const {
    if (!sustained()) return false;
    for (unsigned i=0;i<through;++i) {
      const float target=STEP_RPM*(i+1);
      if (fabsf(abs(counts[i])*60.f/4096-target)>.1f*target) return false;
    }
    return true;
  }
};

// One fresh hold per attempt. Times are unsigned elapsed intervals.
class Jog {
  float ceiling;
  uint32_t last = 0, since = 0, lease = 0, priorStamp = 0;
  uint32_t stepStamp = 0;
  int anchor = 0, previous = 0;
  bool idleRecovery = false, heldLongEnough = false;
  uint16_t stillSamples = 0;
  static int delta(int raw, int old) {
    return ((raw - old + 6144) % 4096) - 2048;
  }
  void restartReference(const char *reason) {
    stillSamples = 0;
    status = reason;
  }
 public:
  State state = State::checking;
  const char *status = "CHECKING";
  int travel = 0;
  uint32_t maxLoopUs = 0;
  uint32_t faultUs = 0, limitUs = 0;
  const char *faultStage = "";
  uint32_t elapsed = 0;
  float volts = 0, radians = 0;
  PwmStartup startup;
  AngleSchedule encoder;
  SweepLog log;
  Rotation rotation;
  RotorPhase phase;
  Speed speed;
  VelocityLoop velocity;
  stage5::Servo servo;
  float available=0;
  bool confirmed = false;
  RegulationTimes highSpeed;
  int peakCommandUv = 0;

  Jog(Bench b, bool permission) : ceiling(permission ? b.ceiling() : 0.f) {}
  bool resettable() const {
    return ceiling && state==State::ended && !volts && strcmp(status,"DRIVER") &&
           strcmp(status,"ENCODER_TASK");
  }
  bool reset(Bench b, bool permitted, bool inhibited) {
    if (!resettable() || !inhibited || !permitted || !b.valid()) return false;
    // Reconstruct in place. The log is too large for a temporary on the loop stack.
    this->~Jog();
    new (this) Jog(b,permitted);
    return true;
  }
  bool active() const {
    return state == State::holding || state == State::running;
  }
  void end(const char *why) {
    if (state == State::ended) return;
    volts = 0;
    state = State::ended;
    status = why;
  }
  void timing(const char *why, uint32_t measured, uint32_t limit) {
    if (state == State::ended) return;
    faultStage = status;
    faultUs = measured;
    limitUs = limit;
    end(why);
  }
  void checkSample(uint32_t duration) {
    const bool running = state == State::running;
    const uint32_t limit = running ? SAMPLE_US : PREP_US;
    if (active() && duration > limit)
      timing(running ? "RUN_SAMPLE" : "PREP_SAMPLE",duration,limit);
  }
  void J65_CONTROL_CODE tick(uint32_t now, const Sample &s, Action input, uint32_t received,
            uint32_t transitUs=0, uint32_t heldMs=0, uint32_t angleAgeUs=0, int degrees=0) {
    if (state == State::ended) return;
    if (state == State::running) elapsed = now - since;
    if (input == Action::stop) return end("STOPPED");
    const uint32_t gap = now - last;
    last = now;
    if (!ceiling) { status = "LOCKED"; return; }
    const bool missing = !s.valid || s.raw < 0 || s.raw > 4095;
    const uint32_t stamp=now-angleAgeUs;
    if (stage5::enabled) {
      if (missing) servo.joint.clear();
      else if (!servo.joint.sample(s.raw,stamp)) return end("HOME_LOST");
      if (servo.joint.homed()) servo.position=servo.joint.jointRadians()*(360.f/TWOPI_F);
    }
    if (state==State::checking) {
      // No PWM or accepted commands yet. Require a whole fresh reference window.
      if (missing) return restartReference("WAIT_ENCODER");
      if (angleAgeUs > PREP_US) return restartReference("WAIT_FRESH");
    }
    // A scheduling miss while idle requires a new quiet interval against
    // the frozen reference. Never forgive a sensor error, hold or motion.
    if (state==State::ready && input==Action::none && !missing &&
        (gap>40000 || angleAgeUs>PREP_US)) {
      if (abs(delta(s.raw,anchor))>8) return end("NOT_STILL");
      idleRecovery=true;
      since=now;
      status="RECHECKING";
      return;
    }
    const uint32_t ageLimit = state==State::running ? ENCODER_US : PREP_US;
    // In HOLDING, age gates the start below. Keep processing Stop, the
    // heartbeat and sensor faults on every tick while waiting for fresh data.
    if (state!=State::holding && !missing && angleAgeUs > ageLimit)
      return timing("ENCODER_AGE",angleAgeUs,ageLimit);
    if (state==State::running) {
      if (gap > maxLoopUs) maxLoopUs = gap;
      if (gap > LOOP_US) return timing("LOOP_GAP",gap,LOOP_US);
    }
    if (state == State::holding && gap > PREP_US) return timing("PREP_GAP",gap,PREP_US);
    if (state == State::ready && gap > 40000) return timing("READY_GAP",gap,40000);
    if (missing) return end("ENCODER");
    if (state != State::running) {
      if (!stillSamples || gap > 40000 || abs(delta(s.raw,anchor)) > 8) {
        // Freeze the reference once ready, even if the rotor is bumped.
        if (state != State::checking) return end("NOT_STILL");
        restartReference("CHECKING");
        anchor = s.raw;
        since = now;
      }
      if (state == State::checking) {
        if (stillSamples < 200) ++stillSamples;
        if (stillSamples >= 200 && now - since >= 2000000) {
          state = State::ready;
          status = "READY";
        }
        return;
      }
      // Ignore starts until the stationary interval is complete again.
      if (idleRecovery) {
        if (now - since >= 2000000) { idleRecovery = false; status = "READY"; }
        return;
      }
    }
    if (input != Action::none && now - received > 30000)
      return timing("STALE_COMMAND",now-received,30000);
    if (state == State::ready) {
      if (stage5::enabled) {
        if (input==Action::home) {
          servo.home(degrees,stamp);
          return;
        }
        if (!servo.joint.homed()) return;
      }
      if (input != Action::hold || heldMs != 0) return;
      state = State::holding;
      status = "HOLDING";
      since = now;
      lease = received - transitUs;
    }
    if (now - lease >= LEASE_MS * 1000) return timing("LINK_LOST",now-lease,LEASE_MS*1000);
    if (input == Action::hold) {
      lease = received - transitUs;
      heldLongEnough = heldMs >= 400;
    }
    if (state == State::holding) {
      if (now - since < 400000) return;
      // Do not cross into powered control on a late or stale hold sample.
      if (now - since >= 1000000) return timing("START_TIMEOUT",now-since,1000000);
      if (!heldLongEnough || gap > SAMPLE_US || angleAgeUs > SAMPLE_US || now - lease > 30000) return;
      // Keep EN low for at least two carrier periods after neutral preload.
      if (!startup.requested) {
        startup.requested=true;
        return;
      }
      if (!startup.settled(now)) return;
      state = State::running;
      status = "RUNNING";
      previous = s.raw;
      if (stage5::enabled) travel=speed.base=servo.joint.motorCounts();
      stepStamp=priorStamp=speed.start=stamp;
      since = now;
    }
    const int step = delta(s.raw, previous);
    previous = s.raw;
    travel += step;
    elapsed = now - since;
    if (stage5::enabled && (!servo.joint.homed() || travel!=servo.joint.motorCounts()))
      return end("HOME_LOST");
    if (stage5::enabled && !servo.inRange()) return end("JOINT_LIMIT");
    const float reference=stage5::enabled ? fabsf(servo.reference) : referenceRpm(elapsed);
    // Position consumes each sample even when too old for a new PI update.
    const uint32_t stepDt=stamp-(stage5::enabled ? stepStamp : priorStamp);
    if (abs(step)>stepLimit(reference,stepDt,speed.rpm)) return end("STEP");
    stepStamp=stamp;
    if (abs(travel) >= TRAVEL_COUNTS) return end("TRAVEL");
    uint32_t speedDt=0;
    if (int32_t(stamp-priorStamp)>0 && angleAgeUs<=SAMPLE_US) {
      if (!phase.locked && elapsed>=angleAgeUs)
        phase.observe(elapsed-angleAgeUs,travel);
      speedDt=speed.record(stamp,travel);
      priorStamp=stamp;
    }
    if (!phase.locked && elapsed>=START_US && angleAgeUs<=SAMPLE_US) {
      if (const char *fault=phase.calibrate(s.raw,travel)) return end(fault);
      velocity.begin(volts);
      if (stage5::enabled) {
        servo.polarity=servo.goal()>servo.position ? -1 : 1;
        servo.tracking=true;
      }
      speed=Speed{};
      speed.start=stamp;
      speed.base=travel;
      speedDt=0;
    }
    const int direction=phase.direction;
    const int forward=stage5::enabled ? servo.polarity : direction;
    available=fminf(ceiling,speed.ceiling(reference,forward));
    if (stage5::enabled && direction) {
      if (speedDt) {
        if (const char *fault=servo.update(speed.rpm,speedDt,elapsed,volts,available,velocity))
          return end(fault);
      }
    } else if (direction) {
      if (rotation.started && (direction>0 ? rotation.high-travel : travel-rotation.low)>=MOTION_COUNTS)
        return end("REVERSED");
      if (speedDt) {
        if (const char *fault=velocity.update(reference,direction*speed.rpm,speedDt,volts,available,
                                              elapsed>=START_US+RotorPhase::riseUs))
          return end(fault);
      }
    }
    // Correlate displacement with the previous command, before advancing it.
    const float rampLimit=stage5::enabled && phase.locked ? available : fminf(available,startupCeiling(elapsed));
    const float next = VoltageControl::update(volts,rampLimit,
                                        elapsed ? gap : 0,angleAgeUs<=SAMPLE_US,direction ? &velocity : nullptr,
                                        reference>STEP_RPM ? &highSpeed : nullptr,
                                        stage5::enabled && reference>STEP_RPM && forward*speed.rpm>STEP_RPM);
    const SweepLog::Point point{elapsed,int(volts*1e6f+.5f),travel,
                                uint16_t(radians*1000+.5f),uint16_t(velocity.requestV*1000+.5f),
                                int16_t(speed.rpm*10.f)};
    if (elapsed) log.record(point);
    if (!confirmed) {
      if (abs(travel)<MOTION_COUNTS) log.onset = {};
      else if (angleAgeUs<=SAMPLE_US) {
        if (!log.onset.us || (log.onset.counts<0)!=(travel<0)) log.onset=point;
        else if (elapsed-log.onset.us>=CONFIRM_US) confirmed=true;
      }
    }
    if (!stage5::enabled && phase.locked) rotation.record(elapsed,travel);
    if (elapsed>=cycleUs(servo.excursion)) {
      if (stage5::enabled) return end("POSITION_TIMEOUT");
      if (phase.locked && rotation.sustained() && confirmed)
        return end(rotation.onSpeed() ? "SUSTAINED" : "OFF_SPEED");
      return end(confirmed ? "INCONCLUSIVE" : "NO_MOTION_CONFIRMED");
    }

    // Regulate amplitude throughout startup, acceleration and cruise.
    volts = next;
    const int uv = int(volts*1e6f+.5f);
    if (uv>peakCommandUv) peakCommandUv=uv;
    if (angleAgeUs<=SAMPLE_US) {
      // Preserve the existing high-speed encoder age compensation.
      const int torqueSign=stage5::enabled ? direction*servo.polarity : 1;
      const float extra=fmaxf(0.f,fminf(reference,forward*speed.rpm)-STEP_RPM);
      const float advance=torqueSign*extra*(ASSUMED_POLE_PAIRS/60000000.f)*angleAgeUs;
      radians=TWOPI_F*phase.field(elapsed,s.raw,advance,torqueSign);
      if (radians>=TWOPI_F) radians=0;
    }
  }
};
#undef J65_CONTROL_CODE
}  // namespace stage4
