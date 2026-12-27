# J65 · Motor encoder and manual home

Follow the [P03 mounting checks](../Print/README.md#assembly-checks-with-power-isolated).
Use this 60:1 firmware only with the 61-pin Rev I through M drive.
Fit one AS5600 facing the motor magnet in P06. The firmware reads
address 0x36 on Wire with SDA 19 and SCL 18. Leave the former output
sensor bus unused. The existing board, current sensing and phase assignments
still need independent verification. Motor power is disabled in this build.

## Establish zero after every reset

Rev M has no P10 pointer. Establish an independent mechanical datum
and joint limits for each side before commissioning. The former link
procedure below applies only to Rev I through K. Do not use the ARC
STOW pose as a firmware zero without checking offsets and direction.

1. Isolate the motor supply and support the unloaded arm. Use logic power
   only. Connect the serial terminal at 115200 baud with newline termination.
2. Look straight down the shaft. Turn the mechanism gently by hand until the
   triangle on the short end of P10 points directly at the triangle on the
   P04 bearing tower. The long arm extends away from the pair. Approach
   from the same direction each time to reduce backlash error. Never force
   the arm against a stop.
3. Hold still for at least half a second. Send `HOME` and expect
   `HOMED MANUAL ZERO`. This records the operator's alignment. It cannot
   detect the marks or move the arm. If rejected, check the alignment,
   let the arm settle and retry.
4. With the drive still isolated, move a small distance each way. Check that
   the estimated angle returns near zero when the marks line up. Verify the
   direction and scale against an independent output reference. Send `S`
   to clear home. Repeat after a fault, reset, lost samples or any slip.

Do not use `ALIGN` for homing. That command is for electrical calibration
and can move the motor in a separately commissioned powered build. It
requires a stationary home near zero. A home request while driving faults.
The distributed settings inhibit power and retain the 0.5 A ceiling.

## What the readings mean

Telemetry fields in order are mode, rotor radians within a turn, estimated
joint degrees or `UNHOMED`, estimated joint rpm, requested ramped current
in the joint sign convention and measured motor q current in motor convention.
Positive joint motion corresponds to decreasing raw motor counts. One rotor
turn changes the estimate by 360/60 degrees. Position is relative to the last
manual zero. It is never recovered from a single reading after power loss.

The firmware accumulates successive 12-bit samples, including wraparound.
A gap above 10 ms or jump above 720 counts invalidates a homed estimate.
Use an independent physical travel limit. Gearbox play, flex, slip and missed
whole turns are invisible to this encoder. The former output disagreement
check is unavailable. For qualification, log independently measured arm
angle in tests/Test-log.csv. Never use the estimate as evidence of hold drift.

## Offline tests

Run `python check.py --controller` from the repository root with PlatformIO
Core installed. This compiles without flashing, reuses installed toolchains
and keeps only the latest completed log in `build/controller.log`.
Use `python check.py --controller-isolated` to test dependencies from scratch.
That also discards its downloaded toolchain. Both clean up on success,
failure or Ctrl+C and leave existing `Controller/.pio` files alone.
A forced process kill or power loss can leave a `build/pio-*` directory.

PlatformIO tracks Espressif32 8.x (Arduino-ESP32 3.x) and SimpleFOC 2.4 or
newer. Espressif32 9 switched to Arduino-ESP32 4, where SimpleFOC 2.4.0
fails to compile its MCPWM driver. Widen the platform range after a clean
build with an updated driver. Recheck current sensing and timing after updates.

Use `pio pkg update -d Controller` to refresh installed dependencies
and `pio run -d Controller` only when retaining local firmware artifacts.

GitHub compiles controller changes in a clean environment. With a host
compiler run `g++ -std=c++11 tests/homing.cpp -o build/homing` and execute the result.
The test simulates zeroing, motion, wraparound and lost readings.
