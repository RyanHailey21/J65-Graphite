#pragma once

// Candidate hardware values. None of these constants establishes a calibration.
namespace j65 {
constexpr float OHMS = 0.010f; // R010
constexpr float GAIN = 50.0f; // assumed INA181A2
constexpr float IQ_MAX = 0.5f;
constexpr int POLE_PAIRS = 7; // confirm on the actual rotor
}

#ifdef ARDUINO
#include <SimpleFOC.h>
namespace j65 {
// Same SimpleFOC setup for the locked fixture and the separate joint controller.
inline void configureCurrentLoop(BLDCMotor &motor) {
  motor.controller = MotionControlType::torque;
  motor.torque_controller = TorqueControlType::foc_current;
  motor.voltage_sensor_align = .25f;
  motor.voltage_limit = 4;
  motor.current_limit = IQ_MAX;
  motor.PID_current_q.P = motor.PID_current_d.P = .12f;
  motor.PID_current_q.I = motor.PID_current_d.I = 20.f;
  motor.LPF_current_q.Tf = motor.LPF_current_d.Tf = .0005f;
}
}
#endif
