# J65 · Motor encoder and manual home

## Stage 1 · USB encoder check

[Print the one-page wiring card](../docs/wiring/stage1.pdf)

For the [Rev O preview](../docs/wiring/README.md), dry-fit the supplied headers
through the slotted P03 and reuse the same four female-to-female leads.
Test one AS5600 at a time. The original Rev M P03 has no header slots.

![ESP32 and V371 headers, slotted P03, pin locations and DIR check](../docs/wiring/stage1.png)

The default PlatformIO target `stage1` builds only `src/stage1.cpp` for a
classic ESP32 with the LOLIN32 Lite profile. Confirm the actual ESP32 board
and flash size before uploading. No motor code or SimpleFOC is linked.
Keep the ESP32 off the MKS shield. Disconnect the motor leads, battery
and motor supply. Wire with USB unplugged, then power from USB alone.

| V371 AS5600 | ESP32 header |
| --- | --- |
| VCC | 3V (3.3 V) |
| GND | G |
| SDA | 19 |
| SCL | 18 |
| DIR | Ground for increasing clockwise counts viewed from the chip face |
| OUT, GPO | Leave open |

Match the printed labels on your boards. If DIR is floating, link it to GND.
Skip the link if already grounded. If tied high or unknown, stop and verify
before wiring DIR. The I²C pull-ups must go to 3.3 V.
See the [AS5600 datasheet](https://www.mouser.com/pdfdocs/AMS_AS5600_Datasheet_EN.PDF).

1. Build without uploading with `pio run -d Controller -e stage1`. After
   a separately authorized flash, open serial at 115200 baud with newline.
   The banner identifies Stage 1 and address `0x36`. Send `?` for the CSV header.
2. With the drive secured and unloaded, look for `OK`. Turn the motor bell
   slowly by hand if accessible. Never force the output. Verify a smooth
   0–4095 count sweep with one wrap per turn. Watch the gain (AGC) and
   magnitude through the turn for abrupt changes. They are diagnostic
   readings, not calibrated field strength.
3. Mark the output against the housing. Hold still with `OK` for at least
   0.5 s and send `HOME`. Expect `HOMED MANUAL ZERO`. One motor turn in
   the increasing-count direction gives about −6° estimated joint travel.
   Compare against the mark, then reverse to zero. Send `S` to clear it.

`I2C_ERROR` means a failed bus read. Check power, ground and SDA/SCL.
For `NO_MAGNET`, `WEAK`, `STRONG` or `INVALID_FIELD`, check magnet
alignment, polarity type and gap with power disconnected. Bad samples
blank the angle fields and clear home. `bad_samples` counts invalid reads
or fields. `lost_home` counts times an established zero was lost, including
timing gaps and implausible jumps. After a fault or reset, establish the
physical reference again. No zero is written to the sensor.

## J65 controller target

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

Use `pio pkg update -d Controller` to refresh installed dependencies.
The project compile check builds both targets. Use `pio run -d Controller -e j65`
only when retaining local artifacts for the separate controller target.

GitHub compiles controller changes in a clean environment. With a host
compiler run `g++ -std=c++11 tests/homing.cpp -o build/homing` and execute the result.
The test simulates zeroing, motion, wraparound and lost readings.
