#pragma once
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
  // Initial command only. No inferred winding resistance or automatic escalation.
  constexpr float ceiling() const { return valid() ? .010f : 0.f; }
};
constexpr Bench board = {};
constexpr bool authorized = POWER_STAGE && METER_VERIFIED && board.valid();
static_assert(!POWER_STAGE || authorized, "M0 requires reviewed supply, driver and inline sensing");
constexpr int SENSE_MV_PER_AMP = int(j65::OHMS * j65::GAIN * 1000 + .5f);
constexpr int LIMIT_MA = int(j65::IQ_MAX * 1000);
constexpr int RESERVE_MV = 40; // per channel, engineering allowance, not a calibration
static_assert(SENSE_MV_PER_AMP == 500 && LIMIT_MA > 0 && LIMIT_MA <= 500,
              "Review M0 scale and trip before changing the bench profile");
constexpr uint32_t PAIR_US = 1000;
constexpr uint32_t LEASE_MS = 150;
constexpr uint32_t SAMPLE_US = 4000;
constexpr uint32_t PREP_US = 20000; // EN low during arming and hold qualification
constexpr uint32_t RAMP_US = 150000, SWEEP_US = 200000, FADE_US = 650000, END_US = 750000;

enum class Action { none, arm, hold, stop };
enum class State { checking, ready, armed, holding, running, ended };

// One ordered WebSocket stream per attempt. H<n> carries milliseconds since
// pointer-down. Bound its lease by the earliest observed transport delay so
// buffered frames cannot buy extra time when a stalled link catches up.
struct Heartbeat {
  bool started = false;
  uint32_t elapsedMs = 0, leaseUs = 0;
  bool accept(const char *text, uint32_t now) {
    if (*text++ != 'H' || !*text) return false;
    uint32_t ms = 0;
    for (; *text; ++text) {
      if (*text<'0' || *text>'9') return false;
      ms = ms*10 + (*text-'0');
      if (ms > 2000) return false;
    }
    if (!started) {
      if (ms) return false;
      started = true;
      leaseUs = now;
    } else {
      if (ms<=elapsedMs || ms-elapsedMs>=LEASE_MS || now-leaseUs>=LEASE_MS*1000)
        return false;
      leaseUs += (now-leaseUs < (ms-elapsedMs)*1000) ? now-leaseUs : (ms-elapsedMs)*1000;
    }
    elapsedMs = ms;
    return true;
  }
};
struct Sample {
  bool valid;
  int raw, mv39, mv36;
};

// One boot, one attempt. Times are unsigned elapsed intervals.
class Jog {
  const float ceiling;
  uint32_t last = 0, since = 0, lease = 0;
  int anchor = 0, previous = 0, sweepStart = 0, furthest = 0;
  int checkpoint = 0, tailStart = 0, tailMid = 0, settleAnchor = 0;
  bool settling = false, frozen = false, idleRecovery = false, heldLongEnough = false;
  uint32_t advanced = 0;
  stage2::Window ref39, ref36;
  uint32_t lastPair = 0;
  static int delta(int raw, int old) {
    return ((raw - old + 6144) % 4096) - 2048;
  }
  void restartReference(const char *reason) {
    ref39 = {};
    ref36 = {};
    status = reason;
  }
  void checkLimit(int a, int b) {
    if ((a+b+2*RESERVE_MV)*1000 >= LIMIT_MA*SENSE_MV_PER_AMP)
      end("CURRENT_LIMIT");
  }
 public:
  State state = State::checking;
  const char *status = "CHECKING";
  int travel = 0, sweep = 0, peak39 = 0, peak36 = 0, peakSumMa = 0;
  uint32_t maxPairUs = 0;
  uint32_t faultUs = 0, limitUs = 0;
  const char *faultStage = "";
  uint32_t elapsed = 0;
  float volts = 0, radians = 0;

  Jog(Bench b, bool permission) : ceiling(permission ? b.ceiling() : 0.f) {}
  bool active() const {
    return state == State::armed || state == State::holding || state == State::running;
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
  void monitor(uint32_t now, int mv39, int mv36) {
    if (state != State::running) return;
    elapsed = now - since;
    const uint32_t gap = now - lastPair;
    lastPair = now;
    if (gap > maxPairUs) maxPairUs = gap;
    if (gap > PAIR_US) return timing("SENSE_GAP",gap,PAIR_US);
    if (mv39 < 300 || mv39 > 2850 || mv36 < 300 || mv36 > 2850) return end("RAIL");
    const int a = abs(mv39 - int(ref39.mean())), b = abs(mv36 - int(ref36.mean()));
    if (a > peak39) peak39 = a;
    if (b > peak36) peak36 = b;
    const int sumMa = ((a+b)*1000 + SENSE_MV_PER_AMP-1) / SENSE_MV_PER_AMP;
    if (sumMa > peakSumMa) peakSumMa = sumMa;
    checkLimit(a,b);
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
    const uint32_t ageLimit = state==State::running ? SAMPLE_US : PREP_US;
    // In HOLDING, age gates the start below. Keep processing Stop, the
    // heartbeat and sensor faults on every tick while waiting for fresh data.
    if (state!=State::holding && !missing && angleAgeUs > ageLimit)
      return timing("ENCODER_AGE",angleAgeUs,ageLimit);
    if (state == State::running && gap > SAMPLE_US) return timing("RUN_GAP",gap,SAMPLE_US);
    if (active() && gap > PREP_US) return timing("PREP_GAP",gap,PREP_US);
    if (state == State::ready && gap > 40000) return timing("READY_GAP",gap,40000);
    monitor(now,s.mv39,s.mv36);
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
        if (s.mv39 < 1400 || s.mv39 > 1900 || s.mv36 < 1400 || s.mv36 > 1900)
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
        // Ignore arm requests during recovery. Never re-zero a shifted input.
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
      if (a > 50 || b > 50) return end("BIAS");
    }
    if (input != Action::none && now - received > 30000)
      return timing("STALE_COMMAND",now-received,30000);
    if (state == State::ready) {
      if (input == Action::arm) {
        state = State::armed;
        status = "ARMED";
        since = now;
      }
      return;
    }
    if (state == State::armed) {
      if (now - since >= 5000000) return timing("ARM_EXPIRED",now-since,5000000);
      if (input != Action::hold) return;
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
      state = State::running;
      status = "RUNNING";
      peak39 = peak36 = peakSumMa = 0;
      lastPair = now;
      previous = s.raw;
      since = now;
    }
    const int step = delta(s.raw, previous);
    previous = s.raw;
    travel += step;
    if (abs(step) > 24) return end("STEP");
    if (abs(travel) >= 640) return end("TRAVEL");
    elapsed = now - since;
    // Allow 50 ms at fixed angle. Require a quiet final 25 ms before
    // attributing encoder displacement to the rotating vector.
    if (elapsed >= SWEEP_US-25000 && !frozen) {
      if (!settling) { settleAnchor = travel; settling = true; }
      if (abs(travel-settleAnchor) > 8) return end("UNSETTLED");
    }
    if (!frozen) {
      sweepStart = travel;
      frozen = elapsed >= SWEEP_US;
    }
    sweep = travel - sweepStart;
    // Learn the sign from motion after capture. Reject a reversal in either direction.
    if (!furthest && abs(sweep) >= 16) furthest = sweep;
    const int progress = furthest < 0 ? -sweep : furthest > 0 ? sweep : 0;
    if (abs(furthest) - progress >= 32) return end("REVERSAL");
    if (progress > abs(furthest)) furthest = sweep;
    if (elapsed >= 450000 && progress < 16) return end("NO_PROGRESS");
    if (elapsed < FADE_US && progress >= checkpoint+16) {
      checkpoint = progress;
      advanced = elapsed;
    }
    // A rotor that stopped near the end must not pass on earlier progress
    // or restart during fade. Check the last 100 ms of commanded sweep.
    if (elapsed < FADE_US-100000) tailStart = progress;
    if (elapsed < FADE_US-50000) tailMid = progress;
    if (elapsed < FADE_US && advanced && elapsed-advanced >= 200000) return end("STALLED");
    if (elapsed >= FADE_US && (progress-tailStart < 8 || progress-tailMid < 4))
      return end("STALLED");
    if (elapsed >= FADE_US && progress < 64) return end("SHORT_TRAVEL");
    if (elapsed >= END_US) return end("COMPLETE");

    volts = ceiling * fminf(1.f, fminf(float(elapsed) / RAMP_US, float(END_US-elapsed) / (END_US-FADE_US)));
    radians = .5f * TWOPI_F * fminf(1.f, fmaxf(0.f, (float(elapsed)-SWEEP_US)/(FADE_US-SWEEP_US)));
  }
};
}  // namespace stage4
