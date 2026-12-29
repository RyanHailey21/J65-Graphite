# J65 · Commissioning and manual home

[Stage 4A and offline tests](README.md)

## Stage 1 · USB encoder check

[Print the one-page wiring card](../docs/wiring/stage1.pdf)

For the [Rev Q preview](../docs/wiring/README.md), dry-fit the supplied headers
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

## Stage 2 · MKS Dual FOC V3.2 PLUS

[Install the ESP32](../docs/wiring/mks-install.pdf) · [Wiring card](../docs/wiring/stage2.pdf) · [Diagnostic firmware](src/stage2.cpp)

**Leave all six motor terminals empty. Use one power source at a time.**
On this V3.2 PLUS assembly, USB left the MKS 3V3 and 5V rails at 0 V.
External power supplied both MKS 3V3 and the ESP32. Never bridge the rails.
The `stage2` target has no motor library, PWM, homing or motion commands.
Candidate control pins are high-impedance inputs. This does not guarantee
a disabled bridge. Verify hardware inhibit, pin levels and reset behavior
with the actual driver before connecting motors.

1. Build with `pio run -d Controller -e stage2`. For an authorized flash,
   disconnect VIN, battery, motor and encoder leads. Verify the USB power
   path on the actual board. Use USB alone. A soldered ESP32 can stay in
   place on this verified assembly. Check for the Stage 2 banner at 115200 baud.
2. Close the serial monitor. From the repo root run
   `uv run Controller/wifi.py COM7 join` once for a trusted 2.4 GHz WPA2
   network. Enter its name and passphrase at the prompts. The tool resets
   the ESP32 and prints the dashboard URL. Use `status` instead of `join` to
   restart and check an existing profile. Expect `I2C_ERROR` without a
   powered sensor. Unplug USB before connecting the sensor.
3. With all power disconnected, check the [installation card](../docs/wiring/mks-install.pdf).
   Use the MKS encoder 0 header. Connect AS5600 VCC to 3V3, GND to G,
   SDA to SDA0 (GPIO19) and SCL to SCL0 (GPIO18). Keep DIR as tested,
   OUT and GPO open. Verify signal continuity and check for shorts.
4. For a separately authorized electronics test, leave USB disconnected.
   Use an isolated, current-limited 12 V supply, suitable inline fuse and
   accessible disconnect. Check polarity at the two-terminal DC input.
   Stop for sustained current limiting, abnormal heat or unstable rails.
   Confirm about 3.3 V across the sensor. Power off before changing wires.
5. Stay on the same LAN and open the printed IP or `http://J65-xxxxxx.local/`
   using the board's suffix. Allow for a DHCP address change after a reset.
   Look for **Live**, field **OK** and a steady bad-sample count. Check for
   one wrap per slow hand turn. A missing or invalid field blanks the angle.
   Loss of fresh data clears the dashboard and triggers automatic retries.

### Network and recovery

The board stores one Wi-Fi profile in nonvolatile flash. Treat that storage
as unencrypted. Anyone with network access to the controller can read its
HTTP dashboard. There are no configuration or motor endpoints. Before sharing
the board, use `uv run Controller/wifi.py COM7 forget` under USB-only conditions
to remove the saved profile. This is not a secure flash erase.

Without a profile, or after 15 s without a connection at startup or after
link loss, the controller serves its own WPA2 network until reset. Join
`J65-xxxxxx` from a phone and open [http://192.168.4.1/](http://192.168.4.1/).
This keeps the computer online. Up to two clients can join. There is no
internet forwarding. Reset to retry the saved LAN.

Serial commands use 115200 baud and a newline. `NET` shows the current
address, `?` repeats the CSV header and `AP KEY` displays only the fallback
password. Keep that response private. The fallback key persists across boots
and regenerates if its record is missing or invalid.

### Readings

The read-only `GET /telemetry` returns uptime in ms, field status, raw motor
count (0–4095), AGC, magnitude, cumulative bad samples and `mv39` / `mv36`
as [mean, minimum, maximum] in mV. Each snapshot covers ten ADC samples
at about ten snapshots per second. The appended `failed` and `attempts`
counts cover actual encoder reads in that window. Any fault blanks the angle
for the entire window. Bus failures take priority over field faults. A missing
device retries every 100 ms, with periodic I²C reinitialization. The ADC
continues at 100 Hz with explicit attenuation and Wi-Fi modem sleep off.
Invalid sensor values are `null`.
Capture both channels at rest. Compare against a meter with insulated
test leads. A stuck or rail-level reading needs investigation. The
field flag covers only the encoder. Neither input establishes phase current.

## Stage 3 · Locked current-loop test

**Keep all six motor terminals empty throughout Stage 3.** The Wi-Fi dashboard
and fallback profile carry over from Stage 2. The lock prevents firmware
drive commands. It provides no mechanical holding torque or hardware inhibit.

Build with `pio run -d Controller -e stage3`. Flash only with explicit approval
and USB alone, with VIN, battery, motor and encoder leads removed. At 115200
baud expect `J65 STAGE 3 | LOCKED`. Send `STATUS` with newline. The controller
accepts no alignment, enable or motion commands over serial or Wi-Fi.

1. **USB check.** The [SimpleFOC test](src/stage3.cpp) runs at boot against a
   fixed virtual rotor and synthetic phase currents. It checks positive and
   negative commands, opposing feedback, current limiting and shutdown using the
   [shared loop settings](src/CurrentLoop.h). Its driver writes only to RAM.
   A pass tests software only. With the MKS unpowered, expect
   `CHECK_RAILS`, no current estimates and `I2C_ERROR` for the absent sensor.
2. **Reference check.** For a separately authorized electronics-only test,
   unplug USB and follow the Stage 2 power and encoder checks. Keep the
   rotor still for at least two seconds. Confirm `OK`, zero failed reads
   and `REFERENCE`. Compare GPIO39 and GPIO36 with a meter using insulated
   probes. Capture the voltage, offset and noise before turning the bell.
3. **Interpretation.** The dashboard, serial `STATUS` and `GET /telemetry` expose `offset_mv`
   and `nominal_ma` in GPIO39, GPIO36 order. Each estimate is the change
   from its own reference divided by 0.010 Ω × 50. This provisional scale
   assumes R010 shunts and INA181A2 gain. Positive means increasing ADC
   voltage. Neither phase identity nor current direction is established.
   Never use these estimates for current limiting or torque claims.

The [reference check](src/Stage3.h) requires 200 valid samples per channel,
1.4–1.9 V initial bias, at most 100 mV spread and at most eight counts of
rotor displacement. A sampling gap over 40 ms or invalid encoder read clears
the reference. Once settled, a single out-of-range rail sample latches
`RAIL_FAULT`. A single in-range change exceeding the nominal 0.5 A ceiling
latches `EXCURSION`. Both invalidate the test even if a transient caused it.
Isolate power and investigate before resetting. These are screening thresholds.
The 100 Hz ADC sampling
does not measure switching peaks or implement physical protection.

### Before any motor connection

Disconnect power and verify zero volts. Secure the
   unloaded drive. With the 5010 isolated, subtract
   probe resistance and compare U–V, V–W and W–U. All should be similar.
   A handheld meter may not resolve low winding resistance. Check for no
   continuity from any lead to the case. Label unmarked wires U, V and W
   and record their colours. Stage U → A0, V → B0, W → C0 on M0 only.
   Check for stray strands and tug each lead. Leave A1, B1, C1 and VIN empty.

**Before the first jog** verify the screw attachment, magnet retention,
M0 pin mapping, gate behavior and protection. Replace a damaged carrier.
The existing seven pole pairs are an assumption. Before current control,
verify shunts, amplifier markings, topology, channel mapping, signs and
slopes independently. Four R010 shunts alone cannot identify amplifier gain.
Prepare the isolated current-limited 12 V supply with a suitable inline
fuse and reachable disconnect. Its positive lead goes to the two-position
DC input marked + and its return to −. Disconnect both before any USB use.
The supply limits the DC current delivered to the board. Phase current can be higher.

Makerbase's [controller example](https://github.com/makerbase-motor/MKS-DUALFOC/blob/main/Test%20Code/7_current_control_example/7_current_control_example.ino)
suggests M0 phases 32/33/25, enable 22 and sense 39/36. The
[sense example](https://github.com/makerbase-motor/MKS-DUALFOC/blob/main/Test%20Code/9_online_current_sense_test/9_online_current_sense_test.ino)
uses a different A-channel sign. The published
[schematic](https://github.com/makerbase-motor/MKS-DUALFOC/tree/main/Hardware)
is for V3.3 PLUS. Treat these as candidate connections. The separate
`j65` driver omits enable, assumes both signs negative and skips current
alignment. Resolve all three before commissioning that target.

### Optional winding characterization

Stage 4A uses no winding resistance in the voltage command. A meter that
cannot resolve low resistance is inconclusive. Investigate any repeatable
imbalance, open circuit or short to the case before proceeding.

If the meter reads nearly zero, use a four-wire measurement. Keep the
MKS disconnected from the supply and **all** motor leads. Secure the
drive, leave the output free and stay clear. DC can move the rotor.

1. Only use a supply that can regulate and report low current accurately
   at low voltage. With output off and discharged, set a **0.2 V maximum**
   and **0.1 A current limit**. Never use the 12 V setting for this check.
2. Clip the supply to one pair. Insulate the third lead. Use separate
   meter probes in DC mV mode directly on the motor side of the clips.
3. Briefly enable the output. Once stationary, record stable millivolts
   and actual amperes in constant-current mode. Switch off and confirm
   zero volts before changing connections. Repeat for the other pairs.
4. Line resistance in mΩ equals mV divided by A. If the voltage drop is
   below the instrument resolution, record the resistance as unknown.

[Keithley four-wire measurement reference](https://download.tek.com/document/2110_2Wire4WireKelvinResistanceAppNote.pdf)

## J65 controller target

Follow the [P03 mounting checks](../Print/README.md#assembly-checks-with-power-isolated).
Use this 60:1 firmware only with the 61-pin Rev I through M drive.
Fit one AS5600 facing the motor magnet in P06. The firmware reads
address 0x36 on Wire with SDA 19 and SCL 18. Leave the former output
sensor bus unused. The existing board, current sensing and phase assignments
still need independent verification. Motor power is disabled in this build.

## Establish zero after every reset

Rev M has no P10 pointer. Establish an independent mechanical datum
and joint limits for each side before commissioning. See [old P10 alignment](Bench-log.md#rev-i-through-k-only)
only for Rev I through K. Do not use the ARC
STOW pose as a firmware zero without checking offsets and direction.

1. Isolate the motor supply and support the unloaded arm. Use logic power
   only. Connect the serial terminal at 115200 baud with newline termination.
2. Using the independent datum for that joint, align the mechanism by hand
   from the same direction. Never force it against a stop.
3. Hold still for at least half a second. Send `HOME` and expect
   `HOMED MANUAL ZERO`. This records the operator's alignment. It cannot
   detect the marks or move the arm. If rejected, check the alignment,
   let the arm settle and retry.
4. With the drive still isolated, move a small distance each way. Check that
   the estimated angle returns near zero at the datum. Verify the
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
