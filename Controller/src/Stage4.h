#pragma once
#include <new>
#include "Stage2.h"
#include "CurrentLoop.h"

namespace stage4 {
// Change only after a separate commissioning review. No NVS or network overrides.
constexpr bool POWER_STAGE=false;
constexpr bool METER_VERIFIED=false;
struct Bench {
  bool activeHighM0Verified, driveSecured;
  // Upper bound for the regulated 12 V bench rail, including meter uncertainty.
  int busUpperMv;
  // Two distinct inline M0 phases on GPIO39/36, with R010 and A2 gain.
  bool inlineM0Verified;
  constexpr bool valid() const {
    return activeHighM0Verified && driveSecured && inlineM0Verified &&
        busUpperMv >= 12000 && busUpperMv <= 12300;
  }
  constexpr float busVolts() const { return busUpperMv / 1000.f; }
  // Outer bound on regulator output, not a voltage setpoint.
  static constexpr int commandMv = 360;
  constexpr float ceiling() const { return valid() ? commandMv / 1000.f : 0.f; }
};
constexpr Bench board = {};
constexpr bool authorized = POWER_STAGE && METER_VERIFIED && board.valid();
static_assert(!POWER_STAGE || authorized, "M0 requires reviewed supply, driver and inline sensing");
constexpr int SENSE_MV_PER_AMP = int(j65::OHMS * j65::GAIN * 1000 + .5f);
// Only the powered Stage 4A trial uses the higher sum trip. The idle
// bias check and the joint controller retain their commissioning limits.
constexpr int IDLE_LIMIT_MA = int(j65::IQ_MAX * 1000);
constexpr int LIMIT_MA = 1200;
constexpr int MAX_BIAS_MV = 1750;
constexpr int MIN_BIAS_MV = 1400;
// Reserve the whole trip excursion on either ADC, even at maximum bias.
static_assert(SENSE_MV_PER_AMP == 500 && IDLE_LIMIT_MA == 500 && LIMIT_MA <= 1200 &&
              MAX_BIAS_MV*1000 + LIMIT_MA*SENSE_MV_PER_AMP <= (2450-100)*1000 &&
              MIN_BIAS_MV*1000 - LIMIT_MA*SENSE_MV_PER_AMP >= (150+100)*1000,
              "Review M0 scale and trip before changing the bench profile");
constexpr uint32_t PAIR_US = 1000;
constexpr uint32_t PWM_HZ = 25000;
constexpr uint32_t PWM_SETTLE_US = 2*(1000000/PWM_HZ);
// One timer-zero transfers the last shadow write. Allow a second period
// for both compare edges before permitting EN. Never blank ADC samples.
struct PwmStartup {
  bool requested = false, loaded = false;
  uint32_t writtenUs = 0, leadUs = 0;
  int enableTick = 0;
  void record(uint32_t now) { writtenUs=now; loaded=true; }
  bool sampledAfterSettle(uint32_t now, uint32_t firstRequest) const {
    const uint32_t age=firstRequest-writtenUs;
    return loaded && age>=PWM_SETTLE_US && age<=now-writtenUs;
  }
  bool ready(uint32_t now, uint32_t peak, uint32_t a, uint32_t b, uint32_t c,
             bool pending) const {
    return loaded && now-writtenUs>=PWM_SETTLE_US && peak && !(peak&1u) &&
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
// Open-loop angle only. Tolerate one missed encoder interval, never an invalid
// read. The independent current sampler and gate watchdog keep running.
constexpr uint32_t ENCODER_US = 2*SAMPLE_US;
// Issue a read between PWM updates. A late transfer never creates a backlog.
constexpr uint32_t ANGLE_PERIOD_US = 1500;
static_assert(ANGLE_PERIOD_US+PAIR_US < SAMPLE_US, "Allow for I2C completion");
constexpr bool requestAngle(uint32_t now, uint32_t started, uint32_t published) {
  return started==published && now-started>=ANGLE_PERIOD_US;
}
constexpr uint32_t PREP_US = 20000; // EN low during hold qualification
constexpr uint32_t START_US = 1500000, CONFIRM_US = 10000;
constexpr uint32_t WINDOW_US = 1000000, WINDOWS = 6;
constexpr uint32_t RUN_US = WINDOW_US*WINDOWS, END_US = START_US+RUN_US;
constexpr uint32_t RAMP_US = 1500000;
constexpr int MOTOR_RPM = 50, ASSUMED_POLE_PAIRS = j65::POLE_PAIRS;
constexpr float ENTRY_HZ = 2.f/3.f, CRUISE_HZ = MOTOR_RPM*ASSUMED_POLE_PAIRS/60.f;
constexpr int CRUISE_MHZ = int(CRUISE_HZ*1000.f+.5f);
static_assert(RAMP_US < RUN_US, "Leave time to observe steady rotation");
// Unwrapped trajectory reference. After ramp this is the tracking target.
inline float electricalTurns(uint32_t us) {
  if (us<START_US) {
    // Integral of smoothstep. Start at rest, match ENTRY_HZ at the ramp.
    const float t=float(us)/START_US;
    return t*t*t*(1.f-.5f*t);
  }
  const uint32_t run=us-START_US;
  const float ramp=(run<RAMP_US ? run : RAMP_US)*1e-6f;
  return .5f + ramp*(ENTRY_HZ + .5f*(CRUISE_HZ-ENTRY_HZ)*ramp/(RAMP_US*1e-6f))
         + (run>RAMP_US ? (run-RAMP_US)*1e-6f*CRUISE_HZ : 0.f);
}
constexpr float SLEW_V_PER_S = Bench::commandMv*1000.f/START_US;
constexpr uint32_t SOFT_START_US = 200000;
inline float startupCeiling(uint32_t us) {
  // Integrate a linear increase from zero to the original maximum slew.
  const float equivalent = us<SOFT_START_US ? .5f*us*float(us)/SOFT_START_US
                                            : us-.5f*SOFT_START_US;
  return SLEW_V_PER_S*equivalent*1e-6f;
}
constexpr int TRAVEL_COUNTS = 5*4096; // 31.625 electrical turns, ~4.52 motor turns at 7 pairs
constexpr int MOTION_COUNTS = 16;
constexpr int BACKOFF_MA = 800;
constexpr int FAST_START_MA = 900, FAST_FULL_MA = 1000;
constexpr int MAX_DECAY_MV_S = 9600;
static_assert(BACKOFF_MA < FAST_START_MA && FAST_START_MA < FAST_FULL_MA &&
              FAST_FULL_MA < LIMIT_MA, "Fold back before the independent trip");
// For balanced sinusoids mean(|A|+|B|) = 4/pi * phase peak.
// Round the previous 600 mA mean-sum equivalent down to 470 mA.
constexpr int TARGET_MA = 470;
constexpr int CAPTURE_MA = 1000;
constexpr uint32_t WATCHDOG_PERIOD_US = 1000;
static_assert(WATCHDOG_PERIOD_US==PAIR_US && CAPTURE_MA<LIMIT_MA,"Check sampling and trace thresholds");
// Amplitude-invariant two-shunt Clarke transform, same relative polarity.
// A common sign flip or swapping A and B leaves the norm unchanged.
inline int clarkeMa(int daMv, int dbMv) {
  const float alpha=daMv;
  const float beta=(daMv+2*dbMv)*.57735026919f;
  return int(sqrtf(alpha*alpha+beta*beta)*(1000.f/SENSE_MV_PER_AMP)+.5f);
}
static_assert(0 < TARGET_MA && TARGET_MA < BACKOFF_MA && BACKOFF_MA < LIMIT_MA,
              "Regulate below foldback and the independent raw trip");
constexpr uint32_t MAX_HOLD_MS = 1000 + END_US/1000 + LEASE_MS;

// Gate both requests on the same rising edge of the center-aligned carrier.
// They can be several PWM cycles apart. The ADC aperture is not measured.
constexpr uint32_t ADC_RISE_MIN = 70, ADC_RISE_MAX = 76;
constexpr bool sampleWindow(uint32_t count, bool down, uint32_t peak) {
  return !down && peak && count<=peak && count*100>=ADC_RISE_MIN*peak &&
         count*100<=ADC_RISE_MAX*peak;
}

// Learn the loaded field-to-rotor phase during each ramp. Mechanical travel
// is unwrapped across AS5600 rollover. No saved electrical zero is assumed.
struct RotorPhase {
  static constexpr uint32_t handoff = START_US + RAMP_US;
  static constexpr float turnsPerCount = ASSUMED_POLE_PAIRS/4096.f;
  int direction = 0;
  unsigned samples = 0;
  float offset = 0, error = 0;
  float origin = 0;
  bool locked = false;
  const char *update(uint32_t us, int countsFromRamp, float &angle) {
    const float ref = electricalTurns(us);
    float command=ref;
    if (us>=handoff-500000) {
      if (!direction) direction=countsFromRamp<0 ? -1 : 1;
      const float rotor=direction*countsFromRamp*turnsPerCount;
      const float difference=ref-rotor;
      if (us<handoff) {
        offset+=(difference-offset)/float(++samples);
      } else {
        error=difference-offset;
        // At ramp end, verify travel within 1/4 electrical turn of the
        // reference and require agreement with the measured running phase.
        if (!locked && (!samples || fabsf(difference-.5f)>.25f || fabsf(error)>.125f))
          return "PHASE_ACQUIRE";
        locked=true;
        // Never wrap away a missed pole or revert to a free-running field.
        if (fabsf(error)>=.5f) return "PHASE_LOST";
        const float correction=fmaxf(-1.f/12,fminf(1.f/12,.5f*error));
        const float follow=rotor+offset+correction;
        const float t=fminf(1.f,(us-handoff)/50000.f);
        const float blend=t*t*(3.f-2.f*t);
        command=ref+blend*(follow-ref);
      }
    }
    command+=origin;
    angle=TWOPI_F*(command-floorf(command));
    if (angle>=TWOPI_F) angle=0;
    return nullptr;
  }
};

struct CurrentTrend {
  int older = 0, previous = 0, raw = 0, median = 0;
  unsigned count = 0;
  void add(int ma) {
    older = previous;
    previous = raw;
    raw = ma;
    if (count<3) ++count;
    const int lo = older<previous ? older : previous;
    const int hi = older>previous ? older : previous;
    median = count<3 ? raw : raw<lo ? lo : raw>hi ? hi : raw;
  }
};

// A high raw pair blocks growth immediately. Only a confirmed high median
// accelerates decay. Keep the normal slope through the usual phase peaks.
inline float decayRate(const CurrentTrend &sense) {
  const float normal=4*SLEW_V_PER_S;
  if (sense.count<3 || sense.median<=FAST_START_MA) return normal;
  const float maximum=MAX_DECAY_MV_S*.001f;
  if (sense.median>=FAST_FULL_MA) return maximum;
  return normal+(maximum-normal)*(sense.median-FAST_START_MA)/(FAST_FULL_MA-FAST_START_MA);
}

// Integrate current error directly into the bounded voltage command. There
// is no hidden integral to unwind at either rail. Use actual sample spacing.
struct CurrentRegulator {
  CurrentTrend magnitude;
  float filteredMa = 0;
  float update(float volts, float ceiling, const CurrentTrend &sense,
               uint32_t dtUs, bool freshAngle) {
    const float dt = dtUs * 1e-6f;
    filteredMa += (magnitude.median-filteredMa) * (dt/(.005f+dt));
    const float errorA = (TARGET_MA-filteredMa)*.001f;
    // 2 V/(A s) in normal operation. Stronger foldback can only reduce voltage.
    float rate = fminf(SLEW_V_PER_S, fmaxf(-4*SLEW_V_PER_S, 2.f*errorA));
    if (sense.median >= BACKOFF_MA) rate = -decayRate(sense);
    if (!freshAngle || sense.raw >= BACKOFF_MA) rate = fminf(rate,0.f);
    return fmaxf(0.f,fminf(ceiling,volts+dt*rate));
  }
};

enum class Action { none, hold, stop };
enum class State { checking, ready, holding, running, ended };

// One ordered WebSocket stream per attempt. H<n> carries milliseconds since
// pointer-down. Bound its lease by the earliest observed transport delay so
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
struct Conversion {
  int raw;
  int phase; // signed PWM timer ticks at request, negative on down-count
  uint32_t duration;
  int returned; // PWM counter when the driver returns, not the sample instant
};
struct Acquisition {
  Conversion a,b;
  int skew; // GPIO36 request time minus GPIO39 request time in microseconds
  uint32_t requested39; // micros clock, converted to attempt time before storage
};
struct Sample {
  bool valid;
  int raw, mv39, mv36;
  Acquisition adc;
};

// Record the command in effect BEFORE each pair, including the trip pair.
// Keep formatting and network traffic out of the current sampling loop.
struct CurrentTrace {
  struct Pair { uint32_t us; int16_t a, b; uint32_t uv; uint16_t mrad; Acquisition adc; };
  static constexpr unsigned size = 8;
  Pair data[size] = {}, event[size+1] = {}, first = {};
  PwmStartup startup;
  // Live ADC values keep updating after shutdown. Preserve the last disabled
  // hold pair separately from the powered current history.
  struct HoldReading {
    uint32_t us;
    int mv39, mv36, delta39, delta36, phase39, phase36;
  } hold = {}, parked = {};
  unsigned neutralPairs = 0;
  HoldReading firstBias = {}, lastBias = {};
  unsigned biasExcursions = 0, quietPairs = 0;
  unsigned eventCount = 0, trigger = 0;
  unsigned next = 0, count = 0;
  // Diagnostic only. Count isolated reversals by pin and read order.
  // The last sample has no following neighbor and cannot be classified.
  uint32_t pairs = 0, isolated[4] = {};
  uint32_t maxSkewUs = 0, sumSkewUs = 0;
  Pair first39[3] = {};
  bool hasFirst39 = false;
  static bool excursion(int left, int center, int right) {
    return abs(left-right)<=40 && abs(center-left)>=100 && abs(center-right)>=100;
  }
  void add(uint32_t us, int a, int b, float volts, float angle, const Acquisition &adc,
           bool capture=false, uint32_t origin=0) {
    const unsigned skew=unsigned(abs(adc.skew));
    sumSkewUs+=skew;
    if (skew>maxSkewUs) maxSkewUs=skew;
    bool capture39=false;
    if (count>=2) {
      const Pair &l=oldest(count-2), &m=oldest(count-1);
      if (excursion(l.a,m.a,a)) {
        ++isolated[m.adc.skew>0 ? 0 : 1];
        capture39=!hasFirst39;
      }
      if (excursion(l.b,m.b,b)) ++isolated[m.adc.skew<0 ? 2 : 3];
    }
    ++pairs;
    data[next] = {us,int16_t(a),int16_t(b),uint32_t(volts*1e6f+.5f),uint16_t(angle*1000+.5f),adc};
    data[next].adc.requested39-=origin;
    if (pairs==1) first=data[next];
    if (capture39) {
      first39[0]=oldest(count-2);
      first39[1]=oldest(count-1);
      first39[2]=data[next];
      hasFirst39=true;
    }
    // Freeze four samples on each side of the first near-trip. The normal
    // tail still ends on the actual trip, even during a partial capture.
    if (!eventCount && capture) {
      trigger=count<4 ? count : 4;
      for (unsigned i=count-trigger;i<count;++i) event[eventCount++]=oldest(i);
    }
    if ((eventCount || capture) && eventCount<trigger+5) event[eventCount++]=data[next];
    next = (next+1)%size;
    if (count<size) ++count;
  }
  const Pair &oldest(unsigned i) const { return data[(next+size-count+i)%size]; }
};

// A sparse log survives Wi-Fi polling gaps. Export only after shutdown.
struct SweepLog {
  struct Point {
    uint32_t us;
    int uv, rawMa, medianMa, counts, feedbackMa;
    int16_t delta39, delta36;
    uint16_t mrad;
  };
  static constexpr uint32_t period = 50000;
  static constexpr unsigned capacity = END_US/period+2;
  Point points[capacity] = {}, onset = {};
  unsigned count = 0;
  void record(Point p) {
    if (count < capacity && p.us >= count*period) points[count++] = p;
  }
};

// Ignore startup alignment. Use signed motor encoder counts only. The
// classification neither assumes pole count nor controls the drive.
struct Rotation {
  int base = 0, last = 0, low = 0, high = 0;
  int counts[WINDOWS] = {};
  unsigned completed = 0;
  bool started = false, forward = true, reverse = true;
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
    if (completed<WINDOWS && us-START_US >= (completed+1)*WINDOW_US) {
      const int change=travel-last;
      counts[completed++]=change;
      last=travel;
      if (change<MOTION_COUNTS) forward=false;
      if (change>-MOTION_COUNTS) reverse=false;
    }
  }
  bool sustained() const { return completed==WINDOWS && (forward || reverse); }
};

// One fresh hold per attempt. Times are unsigned elapsed intervals.
class Jog {
  float ceiling;
  uint32_t last = 0, since = 0, lease = 0;
  int anchor = 0, previous = 0;
  bool idleRecovery = false, heldLongEnough = false;
  stage2::Window ref39, ref36;
  uint32_t lastPair = 0;
  uint32_t seen39 = 0, seen36 = 0;
  static int delta(int raw, int old) {
    return ((raw - old + 6144) % 4096) - 2048;
  }
  void restartReference(const char *reason) {
    ref39 = {};
    ref36 = {};
    status = reason;
  }
  void checkLimit(int a, int b) {
    const int limit = state==State::running ? LIMIT_MA : IDLE_LIMIT_MA;
    if ((a+b)*1000 >= limit*SENSE_MV_PER_AMP)
      end("CURRENT_LIMIT");
  }
 public:
  State state = State::checking;
  const char *status = "CHECKING";
  int travel = 0, peak39 = 0, peak36 = 0, peakSumMa = 0;
  uint32_t maxPairUs = 0;
  uint32_t faultUs = 0, limitUs = 0;
  const char *faultStage = "";
  uint32_t elapsed = 0;
  float volts = 0, radians = 0;
  CurrentTrace trace;
  SweepLog log;
  Rotation rotation;
  RotorPhase phase;
  // One successful run can seed the next start on this powered assembly.
  // This is a loaded field estimate, never a saved electrical calibration.
  int seedDirection=0, rampRaw=0;
  float seedOffset=0;
  bool confirmed = false;
  CurrentTrend trend;
  CurrentRegulator regulator;
  int peakMedianMa = 0, peakCommandUv = 0;

  Jog(Bench b, bool permission) : ceiling(permission ? b.ceiling() : 0.f) {}
  bool resettable() const {
    return ceiling && state==State::ended && !volts && strcmp(status,"DRIVER") &&
           strcmp(status,"ADC_INIT") && strcmp(status,"ENCODER_TASK");
  }
  bool reset(Bench b, bool permitted, bool inhibited) {
    if (!resettable() || !inhibited || !permitted || !b.valid()) return false;
    const int direction=phase.locked && !strcmp(status,"SUSTAINED") ? phase.direction : 0;
    const float offset=phase.origin+.5f-direction*rampRaw*RotorPhase::turnsPerCount;
    // Reconstruct in place. The log is too large for a temporary on the loop stack.
    this->~Jog();
    new (this) Jog(b,permitted);
    seedDirection=direction;
    seedOffset=direction ? offset : 0;
    return true;
  }
  bool active() const {
    return state == State::holding || state == State::running;
  }
  bool syncAdcToPwm() const {
    return state==State::running || (state==State::holding && trace.startup.loaded);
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
  // Check each current pair before updating PWM. Use magnitudes so a
  // polarity mismatch cannot cancel a large reading on the other shunt.
  // The pair is sequential. It cannot bound unsampled switching peaks.
  void monitor(uint32_t now, int mv39, int mv36, const Acquisition &adc={}) {
    if (state != State::running) return;
    elapsed = now - since;
    const uint32_t gap = now - lastPair;
    lastPair = now;
    if (gap > maxPairUs) maxPairUs = gap;
    if (gap > PAIR_US) return timing("SENSE_GAP",gap,PAIR_US);
    if (mv39 < 300 || mv39 > 2850 || mv36 < 300 || mv36 > 2850) return end("RAIL");
    const int da = mv39 - int(ref39.mean()), db = mv36 - int(ref36.mean());
    const int a = abs(da), b = abs(db);
    if (a > peak39) peak39 = a;
    if (b > peak36) peak36 = b;
    const int sumMa = ((a+b)*1000 + SENSE_MV_PER_AMP-1) / SENSE_MV_PER_AMP;
    if (sumMa > peakSumMa) peakSumMa = sumMa;
    const float priorVolts=volts; // checkLimit clears the command on the trip pair.
    checkLimit(a,b);
    trace.add(elapsed,da,db,priorVolts,radians,adc,sumMa>=CAPTURE_MA && sumMa<LIMIT_MA,since);
    if (state==State::ended) return;
    trend.add(sumMa);
    regulator.magnitude.add(clarkeMa(da,db));
    if (trend.count==3 && trend.median>peakMedianMa) peakMedianMa=trend.median;
    // A channel pinned exactly at its idle offset must not demand more
    // voltage. Check once the previous 50 mV test amplitude is reached.
    if (a || volts<.050f) seen39=elapsed;
    if (b || volts<.050f) seen36=elapsed;
    if (elapsed-seen39>=50000 || elapsed-seen36>=50000) end("NO_FEEDBACK");
  }
  void tick(uint32_t now, const Sample &s, Action input, uint32_t received,
            uint32_t transitUs=0, uint32_t heldMs=0, uint32_t angleAgeUs=0) {
    if (state == State::ended) return;
    if (state == State::running) elapsed = now - since;
    if (input == Action::stop) return end("STOPPED");
    const uint32_t gap = now - last;
    last = now;
    if (!ceiling) { status = "LOCKED"; return; }
    const bool missing = !s.valid || s.raw < 0 || s.raw > 4095;
    if (state==State::checking) {
      // No PWM or accepted commands yet. Require a whole fresh reference window.
      if (missing) return restartReference("WAIT_ENCODER");
      if (angleAgeUs > PREP_US) return restartReference("WAIT_FRESH");
    }
    // A scheduling miss while idle requires a new quiet interval against
    // the frozen reference. Never forgive a sensor error, hold or motion.
    if (state==State::ready && input==Action::none && !missing &&
        (gap>40000 || angleAgeUs>PREP_US)) {
      if (s.mv39<300 || s.mv39>2850 || s.mv36<300 || s.mv36>2850) return end("RAIL");
      checkLimit(abs(s.mv39-int(ref39.mean())),abs(s.mv36-int(ref36.mean())));
      if (state==State::ended) return;
      if (abs(delta(s.raw,anchor))>8) return end("NOT_STILL");
      idleRecovery=true;
      since=now;
      status="CHECK_BIAS";
      return;
    }
    const uint32_t ageLimit = state==State::running ? ENCODER_US : PREP_US;
    // In HOLDING, age gates the start below. Keep processing Stop, the
    // heartbeat and sensor faults on every tick while waiting for fresh data.
    if (state!=State::holding && !missing && angleAgeUs > ageLimit)
      return timing("ENCODER_AGE",angleAgeUs,ageLimit);
    // monitor() enforces the tighter 1 ms gap on every running tick.
    if (state == State::holding && gap > PREP_US) return timing("PREP_GAP",gap,PREP_US);
    if (state == State::ready && gap > 40000) return timing("READY_GAP",gap,40000);
    if (state == State::holding) {
      trace.hold = {now-since,s.mv39,s.mv36,s.mv39-int(ref39.mean()),s.mv36-int(ref36.mean()),
                    s.adc.a.phase,s.adc.b.phase};
      if (trace.startup.loaded) ++trace.neutralPairs;
      else trace.parked=trace.hold;
    }
    monitor(now,s.mv39,s.mv36,s.adc);
    if (state == State::ended) return;
    if (missing) return end("ENCODER");
    if (s.mv39 < 300 || s.mv39 > 2850 || s.mv36 < 300 || s.mv36 > 2850)
      return end("RAIL");
    if (state != State::running) {
      if (!ref39.count || gap > 40000 || abs(delta(s.raw,anchor)) > 8) {
        // Freeze the reference once ready, even if the rotor is bumped.
        if (state != State::checking) return end("NOT_STILL");
        restartReference("CHECKING");
        anchor = s.raw;
        since = now;
      }
      if (state == State::checking) {
        if (s.mv39 < MIN_BIAS_MV || s.mv39 > MAX_BIAS_MV || s.mv36 < MIN_BIAS_MV || s.mv36 > MAX_BIAS_MV)
          return restartReference("BIAS");
        ref39.add(s.mv39);
        ref36.add(s.mv36);
        if (ref39.high-ref39.low > 50 || ref36.high-ref36.low > 50)
          return restartReference("NOISY");
        if (ref39.count >= 200 && now - since >= 2000000) {
          state = State::ready;
          status = "READY";
        }
        return;
      }
      const int a = abs(s.mv39 - int(ref39.mean())), b = abs(s.mv36 - int(ref36.mean()));
      checkLimit(a,b);
      if (state == State::ended) return;
      if (state == State::ready) {
        // Ignore presses during recovery. Never re-zero a shifted input.
        if (a > 50 || b > 50) {
          idleRecovery = true;
          since = now;
          status = "CHECK_BIAS";
          return;
        }
        if (idleRecovery) {
          if (now - since >= 2000000) { idleRecovery = false; status = "READY"; }
          return;
        }
      }
      // A disabled transient can delay the same continuous hold. Never
      // re-zero, retry a raw trip or extend the original start deadline.
      if (state==State::holding) {
        if (a>50 || b>50) {
          if (!trace.biasExcursions) trace.firstBias=trace.hold;
          trace.lastBias=trace.hold;
          ++trace.biasExcursions;
          trace.quietPairs=0;
        } else if (trace.biasExcursions && trace.quietPairs<5) {
          ++trace.quietPairs;
        }
      }
    }
    if (input != Action::none && now - received > 30000)
      return timing("STALE_COMMAND",now-received,30000);
    if (state == State::ready) {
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
      const bool recovering=trace.biasExcursions && trace.quietPairs<5;
      if (now - since >= 1000000) {
        if (recovering) return end("BIAS");
        return timing("START_TIMEOUT",now-since,1000000);
      }
      if (recovering) return;
      if (!heldLongEnough || gap > SAMPLE_US || angleAgeUs > SAMPLE_US || now - lease > 30000) return;
      // Qualify Hold under the same parked PWM as the frozen references.
      // Then check an independent, synchronized pair with neutral PWM and
      // EN low. All pairs above still pass the original bias and raw trips.
      auto &startup=trace.startup;
      if (!startup.requested) {
        startup.requested=true;
        return;
      }
      if (!startup.sampledAfterSettle(now,s.adc.requested39+s.adc.skew)) return;
      state = State::running;
      status = "RUNNING";
      peak39 = peak36 = peakSumMa = 0;
      lastPair = now;
      previous = s.raw;
      if (seedDirection) {
        const float field=seedOffset+seedDirection*s.raw*RotorPhase::turnsPerCount;
        phase.origin=field-floorf(field);
      }
      since = now;
    }
    const int step = delta(s.raw, previous);
    previous = s.raw;
    travel += step;
    if (abs(step) > 24) return end("STEP");
    if (abs(travel) >= TRAVEL_COUNTS) return end("TRAVEL");
    elapsed = now - since;
    // Correlate displacement with the previous command, before advancing it.
    const float next = regulator.update(volts,fminf(ceiling,startupCeiling(elapsed)),trend,
                                        elapsed ? gap : 0,angleAgeUs<=SAMPLE_US);
    const SweepLog::Point point{elapsed,int(volts*1e6f+.5f),trend.raw,trend.median,travel,
                                int(regulator.filteredMa+.5f),
                                int16_t(s.mv39-int(ref39.mean())),int16_t(s.mv36-int(ref36.mean())),
                                uint16_t(radians*1000+.5f)};
    if (elapsed) log.record(point);
    if (!confirmed) {
      if (abs(travel)<MOTION_COUNTS) log.onset = {};
      else if (angleAgeUs<=SAMPLE_US) {
        if (!log.onset.us || (log.onset.counts<0)!=(travel<0)) log.onset=point;
        else if (elapsed-log.onset.us>=CONFIRM_US) confirmed=true;
      }
    }
    if (!rotation.started && elapsed>=START_US) rampRaw=s.raw;
    rotation.record(elapsed,travel);
    if (elapsed>=END_US) {
      if (phase.locked && rotation.sustained() && confirmed) return end("SUSTAINED");
      return end(confirmed ? "INCONCLUSIVE" : "NO_MOTION_CONFIRMED");
    }

    // Regulate amplitude throughout startup, acceleration and cruise.
    volts = next;
    const int uv = int(volts*1e6f+.5f);
    if (uv>peakCommandUv) peakCommandUv=uv;
    if (angleAgeUs<=SAMPLE_US) {
      if (const char *fault=phase.update(elapsed,travel-rotation.base,radians)) end(fault);
    }
  }
};
}  // namespace stage4
