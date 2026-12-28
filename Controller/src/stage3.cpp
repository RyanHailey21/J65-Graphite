// Stage 3 commissioning. This translation unit has no physical output driver.
#include "CurrentLoop.h"
#include "Stage3.h"

namespace stage3 {
namespace {
class CaptureDriver final : public BLDCDriver {
 public:
  bool active = false;
  bool withinRails = true;
  float spread = 0;
  int init() override {
    voltage_power_supply = 12;
    voltage_limit = 4;
    initialized = true;
    return 1;
  }
  void enable() override { active = true; }
  void disable() override { active = false; }
  void setPwm(float a, float b, float c) override {
    for (float v : {a, b, c})
      if (!isfinite(v) || v < 0 || v > voltage_power_supply) withinRails = false;
    spread = fmaxf(fabsf(a - c), fmaxf(fabsf(a - b), fabsf(b - c)));
  }
  void setPhaseState(PhaseState, PhaseState, PhaseState) override {}
};

class FixedRotor final : public Sensor {
 public:
  void init() override { Sensor::init(); }
  float getSensorAngle() override { return 0; }
};

class FixtureSense final : public CurrentSense {
 public:
  float q = 0;
  int init() override { initialized = true; return 1; }
  PhaseCurrent_s getPhaseCurrents() override {
    // Inverse Clarke at zero electrical angle. Only A and B are measured.
    return {0, q * 0.8660254f, 0};
  }
};
}  // namespace

bool testCurrentLoop() {
  static CaptureDriver driver;
  static FixedRotor rotor;
  static FixtureSense sense;
  static BLDCMotor motor(j65::POLE_PAIRS);
  driver.init();
  rotor.init();
  sense.linkDriver(&driver);
  sense.init();
  motor.linkDriver(&driver);
  motor.linkSensor(&rotor);
  motor.linkCurrentSense(&sense);
  j65::configureCurrentLoop(motor);
  motor.sensor_direction = Direction::CW;
  motor.zero_electric_angle = 0;
  if (!motor.init()) return false;

  // Exercise both command directions and negative feedback. Never call
  // physical alignment or connect the synthetic phase voltages to pins.
  auto check = [](float request, float feedback, float sign) {
    motor.PID_current_q.reset();
    motor.PID_current_d.reset();
    motor.LPF_current_q = LowPassFilter(motor.LPF_current_q.Tf);
    motor.LPF_current_d = LowPassFilter(motor.LPF_current_d.Tf);
    sense.q = feedback;
    motor.move(request);
    for (int i = 0; i < 12; ++i) {
      delay(1);
      motor.loopFOC();
    }
    return driver.active && driver.withinRails && driver.spread > 0 &&
           fabsf(motor.voltage.q) <= motor.voltage_limit &&
           fabsf(motor.voltage.d) <= motor.voltage_limit &&
           fabsf(motor.current.q - feedback) < .002f &&
           fabsf(motor.current.d) < .002f && sign * motor.voltage.q > 0 &&
           fabsf(motor.current_sp - constrain(request, -j65::IQ_MAX, j65::IQ_MAX)) < .0001f;
  };
  // An out-of-range synthetic request exercises the clamp in loopFOC().
  bool ok = check(.05f, 0, 1) && check(-.05f, 0, -1) && check(0, .05f, -1)
         && check(j65::IQ_MAX + .05f, 0, 1);
  motor.disable();
  return ok && !driver.active && driver.spread == 0;
}
}  // namespace stage3
