# J65 · Motor encoder and manual home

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
Supply limiting does not enforce the controller's 0.5 A phase-current limit.

Makerbase's [controller example](https://github.com/makerbase-motor/MKS-DUALFOC/blob/main/Test%20Code/7_current_control_example/7_current_control_example.ino)
suggests M0 phases 32/33/25, enable 22 and sense 39/36. The
[sense example](https://github.com/makerbase-motor/MKS-DUALFOC/blob/main/Test%20Code/9_online_current_sense_test/9_online_current_sense_test.ino)
uses a different A-channel sign. The published
[schematic](https://github.com/makerbase-motor/MKS-DUALFOC/tree/main/Hardware)
is for V3.3 PLUS. Treat these as candidate connections. The separate
`j65` driver omits enable, assumes both signs negative and skips current
alignment. Resolve all three before commissioning that target.

## Stage 4A · Unloaded voltage jog

**The repository default is locked. Keep the motor unplugged during flashing.** Build with
`pio run -d Controller -e stage4` from the repository root. Stage 1 is still
the default. Stage 4A reads the saved Wi-Fi profile and serves a read-only
dashboard and `/telemetry`. No motion commands, PWM initialization or assigned
gate levels in the locked build. Use USB alone to save the bench network
with the locked build before commissioning. Never combine USB and motor power.

### Bench handoff · 28 December 2026 UTC

**No spin verified.** On the secured, unloaded 5010 drive, MKS V3.2 PLUS
M0 stopped 40.327 ms into the last jog, before the sweep. The AS5600
reported a good field but the sample was 4,113 µs old against a 4,000 µs
limit. Travel and sweep both read 0°. The peak paired estimate was 306 mA
before reserve. The bench image used a 12.30 V bus bound and a 10 mV cap.

The [ten recorded attempts](../reports/Stage4A-2026-12-28.csv) use the first
observed terminal frame per attempt and the SHA-256 of the most recent
flashed image. Earlier images lacked some stop details. These bench images
enabled motion locally. The repository build remains locked.

Next, measure I²C read duration and the delay from publishing a valid
angle to consuming it separately. The age timer starts before the read,
so this log cannot distinguish bus latency from scheduling delay.
Keep the 4 ms running limit while diagnosing.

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

### Before a powered build

1. Complete [the isolation and wiring checks](#before-any-motor-connection).
   Clamp the assembled drive with the output free of links and obstructions.
   Replace any damaged carrier. Verify retention independent of gravity.
   Pole count and encoder direction can wait.
2. Verify active-high M0 enable on GPIO22 and A/B/C on GPIO32/33/25 on
   this board. Check inhibit through startup, reset, faults and loss of
   controller power with the motor absent. Leave M1 empty. Verify the fuse,
   physical supply cutoff and the two separate inline M0 channels on
   GPIO39/36 (R010 shunts, INA181A2 gain 50). Set `inlineM0Verified` only
   after confirming that mapping and scale. This asynchronous sampler is
   unsuitable for low-side shunts. No external 500 mA trip is required.
   [PWM phase current can exceed supply current](https://support.maxongroup.com/hc/en-us/articles/360016161594-Motor-controllers-Input-current-versus-Motor-current-Power-Conversion).
   The supply switch is a manual cutoff. Software sampling cannot provide
   cycle-by-cycle protection or guarantee a peak winding current.
3. Use a regulated 12 V bench supply only. Record a verified upper bound
   including measurement error and regulation in `busUpperMv` (12000–12300).
   SimpleFOC uses this bound to scale PWM. There is no live bus measurement.
   Validate PWM and shutdown with the motor disconnected. A meter alone
   cannot resolve switching transients. Record measurements, instruments,
   board ID, firmware hash and operator approval. Review the bench values
   and both locks in `src/Stage4.h` separately.
   There is no remote unlock. Flash approval and motion approval are separate.

For a separately authorized bench image, retain the locked repository
defaults. Record the reviewed configuration, source hashes and binary hash
with the local flash receipt. With USB alone and the encoder removed,
`WAIT_ENCODER` should persist with PWM uninitialized. At 115200 baud send
`STATUS` with newline. Expect `EN_CMD=0 | DRIVING=0 | CTRL=0`. These are
commanded states. Run `uv run Controller/wifi.py COM7 status` with USB
alone to reset and read the dashboard address. Disconnect USB before VIN.

### Intended test after commissioning

The motor-capable build joins the saved Wi-Fi network only. It retries
connection without starting an access point. **Any device on that LAN can
command motion without pairing.** Use the isolated bench LAN. Open the
reported address on one phone and monitor `GET /telemetry` from another
device. Reading telemetry cannot arm or extend a jog.

During startup, `WAIT_ENCODER` retries a missing or invalid reading every
100 ms. `WAIT_FRESH` discards a reading older than 20 ms. Either restarts
the two-second stationary check automatically. No power cycle is needed.
Once `READY` is reached, encoder faults latch. Recovery never arms the motor.

Keep the physical cutoff in reach. After two seconds stationary, press
**Arm M0**, then **Hold to jog** within five seconds. Hold for at least
400 ms for one attempt. Release or press **Stop**
to request shutdown. A 150 ms heartbeat timeout backs up release.
If anything is unexpected, cut supply power immediately.

Reload the dashboard after updating. Wait for `READY` and **WebSocket connected**.
The phone uses one connection to `/jog` for arming and 35 ms hold messages.
Only that connection can sustain the attempt. Both the phone and ESP32
must observe at least 400 ms of hold. Each message includes time since
press so delayed messages cannot accumulate extra lease time. Release
requests Stop over both WebSocket and HTTP. Reconnection cannot resume a jog.

For `STOPPED`, check `stop_reason`. `POINTERUP` means release, `WS_CLOSED`
means the control socket closed, `WS_BACKLOG` indicates queued data,
`WS_STALE` indicates invalid or late hold timing and `TELEMETRY` indicates
a failed dashboard read. The controller reports `LINK_LOST` separately
if the 150 ms lease expires first. Power down and investigate before retrying.

With enable low, arming and hold qualification allow 20 ms sample gaps.
Starting requires a loop gap and encoder age both at most 4 ms, plus a
hold command at most 30 ms old. During `HOLDING`, an older valid angle
keeps the motor off until a fresh one arrives. Stop, invalid readings
and heartbeat loss still cancel the attempt. If the conditions never
coincide within one second of pressing Hold, the attempt ends with `START_TIMEOUT`.
During motion the loop limit stays at 4 ms and the ADC pair limit at 1 ms.
For timing trips the dashboard shows the guard, preceding state, measured
interval and limit. The JSON fields are `state`, `fault_stage`, `fault_us`
and `limit_us`.

The 750 ms jog ramps to **10 mV commanded vector amplitude** in 150 ms,
holds a fixed angle for 50 ms, sweeps half an electrical turn in 450 ms
and fades for 100 ms. PWM resolution and bridge dead time can distort
or suppress this small command. It cannot guarantee a safe phase current.
There is no automatic retry or voltage increase.

Initial capture can move either way. Motion exceeding eight encoder counts
from the start of the final 25 ms of settling cancels the sweep. Direction
is learned after capture. The jog stops for reversal, missed timing, encoder
faults, 640 counts net travel (56.25°) or insufficient progress. The final
100 ms and 50 ms of the sweep require at least eight and four additional
counts respectively. A jam very near the endpoint can still go undetected.

The idle reference uses at least 200 samples over two seconds. Each channel
must stay within 1400–1900 mV with at most 50 mV spread. Noise restarts
collection. After settling, the combined current cutoff below latches
even before arming. Smaller deviations above 50 mV block arming for two
clean seconds against the frozen reference and cancel any pending start.
Jog peaks exclude idle readings.

The ESP32 reads the AS5600 on core 0. The motor loop on core 1 samples both
ADCs without waiting for I²C. An invalid angle or a reading over 4 ms old
inhibits motion. A rail reading or sampling gap above 1 ms stops the jog.
At the nominal 500 mV/A sensitivity, the software stops when the sum of
the two absolute deviations in the same sample pair plus
40 mV reserve per channel reaches the 500 mA threshold. This corresponds
to a measured sum of 170 mV (340 mA estimated). The reserve is a design
allowance. The dashboard reports the largest paired sum before adding it.

Adding magnitudes avoids cancellation from channel polarity and accounts
for possible current in the third phase. The readings are sequential and
can miss peaks. The stop is a software check, not calibrated current
regulation. A fault commands M0 enable low and parks PWM until reset.

Record final state, signed motor travel, signed sweep after capture, peak
ADC deviations and elapsed time. `COMPLETE` means the sequence ended with detected
motor progress. It does not verify output motion, torque or current control.
Investigate a trip before any new attempt.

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
The compile check builds `stage1`, `stage2`, `stage3`, `stage4` and `j65`. Use `pio run -d Controller -e j65`
only when retaining local artifacts for the separate controller target.

GitHub compiles controller changes in a clean environment. With a host
compiler run `g++ -std=c++11 tests/homing.cpp -o build/homing` and execute the result.
The test simulates zeroing, motion, wraparound and lost readings.
With Python Playwright and Chrome installed, run `python tests/stage4_dashboard.py`
for offline hold, delay and release tests. All requests are simulated.
