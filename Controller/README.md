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

## Stage 4A · Unloaded rotation test

**The repository default is locked. Keep the motor unplugged during USB flashing.** Build with
`pio run -d Controller -e stage4` from the repository root. Stage 1 is still
the default. Stage 4A reads the saved Wi-Fi profile and serves a read-only
dashboard and `/telemetry`. No motion commands, PWM initialization or assigned
gate levels in the locked build. Use USB alone to save the bench network
with the locked build before commissioning. Never combine USB and motor power.

[Bench history and run evidence](Bench-log.md) are specific to each image.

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
   after confirming that mapping and scale. This inline sampler is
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

### One-command bench cycle

From the repository root, with a separately authorized flash and **USB only**
(VIN, battery, motor leads and encoder disconnected), run

```sh
uv run Controller/bench.py run
```

This builds the local motor-capable Stage 4A, matches the ESP32 to the
commissioned device, writes only the application and verifies USB and LAN
idle. Wait for **USB and LAN idle verified** before disconnecting USB and
reconnecting the bench setup. The command keeps listening for four minutes
through the power change. Only the operator starts motion on the dashboard.
Ctrl+C ends monitoring and cannot stop the motor.

Use `watch` in place of `run` to resume read-only capture without touching
USB, `flash` to finish after idle verification, or `build` to compile offline.
The monitor follows resets and starts a new JSONL file per attempt.
Use `--once` for one result or `--seconds 600` for a longer watch.
The printed archive path holds the
image, sources, build log, flash receipt, idle checks and timestamped JSONL.
A failed USB write keeps the last verified receipt and leaves
`pending-usb.json`. Inspect the archive and recover via USB before using OTA or watch.

The ignored `build/controller/bench.json` selects a previously commissioned
archive by folder name in `reference`. It must contain the reviewed Stage 4A
header, image, receipt, esptool upload log and USB idle log. Optional `cache`
names a reusable PlatformIO workspace relative to `build/controller/`.
Keep the reference, latest, pending and evidence-bearing archives. Only
discard regenerated build caches such as the configured `.pio` between sessions. A fresh checkout has no bench
profile. Recommission after changing boards, wiring or operating limits.

### Wireless updates

Install the OTA-capable bench image once with `flash` on USB alone.
For a separately approved update on the isolated bench LAN, leave USB
disconnected and the supply stable. Secure the unloaded drive, save the
previous log and release the hold. Wait for READY or a stopped, resettable
attempt. Run

```sh
uv run Controller/bench.py ota
```

This command checks the running image and slot against the latest receipt.
The ESP32 checks a single-use signature and parks M0 before writing the
inactive app slot with [ESP-IDF OTA](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/system/ota.html).
It checks the image digest before selecting the new slot and rebooting.
The command verifies the new slot, digest and zero-command idle over Wi-Fi.
Reload the dashboard. Only a new hold can start motion.

Keep the private signing key in `~/.j65/stage4a-ota.pem` on this computer.
Only its public key goes into the bench image. HTTP traffic is unencrypted.
The locked repository build has no update endpoint. A transfer failure
after parking leaves M0 inhibited. Encoder reads pause during the write.
Socket timeouts retry within the 5 s header and 90 s image budgets. If verification fails, inspect the
device before retrying. USB recovery may be needed if Wi-Fi fails to return.

### Intended test after commissioning

The motor-capable build joins the saved Wi-Fi network only. It retries
connection without starting an access point. **Any device on that LAN can
command motion without pairing.** Use the isolated bench LAN. Open the
reported address on one phone and monitor `GET /telemetry` from another
device. Reading telemetry cannot start or extend a jog.

During startup, `WAIT_ENCODER` retries a missing or invalid reading every
100 ms. `WAIT_FRESH` discards a reading older than 20 ms. Either restarts
the two-second stationary check automatically. No power cycle is needed.
Once `READY` is reached, invalid readings latch. Recovery never starts the motor.

Keep the physical cutoff in reach. After two seconds stationary, press and
hold **Hold to rotate M0**. Power can start after 400 ms. Keep holding through
the 7.5 s rotation test for one attempt. Release or press **Stop**
to request shutdown. A 250 ms heartbeat timeout backs up release on this unloaded bench profile.
If anything is unexpected, cut supply power immediately.

After shutdown the controller automatically saves the terminal JSONL
record before offering Reset, even without a connected monitor. The record
includes the application digest, boot ID, attempt number and sampled traces.
Use **Save log** for one attempt, **Download controller history** for the
archive, or `uv run Controller/bench.py history` while stopped to copy
new records into `build/controller/results/`. Repeated imports skip
identical records. Live polling adds PC timestamps separately.

Storage uses LittleFS on the data partition labeled `spiffs`. Only a
fully erased partition is initialized. History is finite and never
automatically purged. If unavailable or full, the dashboard tries to save
a browser-local backup when it receives the terminal frame. Download
that backup from the same browser and address. If both stores fail, save
the log manually before reset. Power loss before writing can lose the
current attempt.

Investigate faults before retrying. **Reset test** clears the
attempt in RAM without rebooting the controller. It requires a stopped
state, zero command and M0 enable low. The board discards queued holds,
rechecks the encoder and current offsets for two seconds and waits for
a new press. Hardware initialization failures require local inspection.
Reset cannot clear a physical fault. It preserves saved results.

Reload the dashboard after updating. Wait for `READY` and **Hold to rotate M0** to become available.
The dashboard and telemetry use HTTP port 80. The phone opens a dedicated
WebSocket on port 81 at `/rotate-current`. Only that connection can
sustain the attempt. Both the phone and ESP32 must observe at least
400 ms of hold. The phone sends elapsed time and attempt ID every 25 ms and skips
queued beats. The ESP32 processes every accepted timestamp. When delayed
beats arrive in a burst it skips redundant echoes within 25 ms of the last
echo. Fresh beats always receive an echo. Delayed messages cannot accumulate
extra lease time. Release requests Stop over both
WebSocket and HTTP. Reconnection cannot resume a jog.

During a hold, a missed display poll clears readings and shows
**Telemetry delayed**. Acknowledgments keep the hold independent of
display polling. The phone requests Stop after 350 ms without a fresh
echo. The ESP32 independently stops when the last credited hold reaches
250 ms of age. A gap of 150 ms or more in the sender's timestamps still
invalidates the hold. Startup still requires a hold no older than 30 ms.
The log records maximum spacing at the sender (`client_gap_ms`),
maximum arrival spacing (`beat_gap_us`) and maximum additional delay
relative to the fastest accepted beat (`beat_lag_us`). These maxima
exclude any final heartbeat that never arrived. `lease_ms` identifies the
timeout. `skipped_echoes` counts suppressed responses. `max_echo_us`
measures time spent sending an echo on the ESP32, excluding network transit.

For `STOPPED`, check `stop_reason`. `POINTERUP` means release, `WS_CLOSED`
means the control socket closed, `WS_BACKLOG` indicates persistent queued data,
`WS_STALE` indicates invalid or late hold timing, `WS_ACK` indicates an
acknowledgment failure and `TELEMETRY` indicates loss of usable feedback.
The controller reports `LINK_LOST` separately
if the 250 ms lease expires first. Power down and investigate before retrying.

With enable low, hold qualification allows 20 ms sample gaps.
Starting requires a loop gap and encoder age both at most 4 ms, plus a
hold command at most 30 ms old. During `HOLDING`, an older valid angle
keeps the motor off until a fresh one arrives. Stop, invalid readings
and heartbeat loss still cancel the attempt. If the conditions never
coincide within one second of pressing Hold, the attempt ends with `START_TIMEOUT`.

During the 400 ms hold, M0 stays disabled with PWM parked as it was
during bias calibration. Once the hold qualifies, the controller loads
50% duty on all three channels for zero phase-to-phase command. With M0
still disabled, it requires a fresh ADC pair requested at least two
25 kHz periods after preload. All compares must match with no update
pending. A failed register check ends with `PWM_PRELOAD`.
Enable occurs in the common low interval near the timer peak. The first
powered ADC pair retains the full trip check. Terminal telemetry records
`pwm_lead_us` from preload to enable, `enable_tick` (negative on descent),
`first_pair_us` from RUNNING and `first_delta_mv` in GPIO39/36 order.

After preload, Hold uses the same PWM sampling window as rotation.
If either input deviates by more than 50 mV from its frozen reference
during Hold, M0 stays disabled until five consecutive pairs are back
within tolerance on the same hold. The original one-second deadline,
release, heartbeat and 500 mA idle trip still apply. An unresolved shift
ends in `BIAS`. See `bias_excursions` and `hold_adc.first_bias_delta_mv`.
The terminal `hold_adc` record
captures the last Hold pair in GPIO39/36 order, including elapsed µs,
millivolts, signed deviations and PWM request ticks. Compare `parked_mv`
with `mv` when `neutral_pairs` is positive. A zero count means the
attempt never sampled neutral. Neither reading changes the reference.

During motion the ADC pair limit is 1 ms. A valid angle older than 4 ms
freezes the phase command and pauses voltage increases until fresh data
arrives. Shutdown remains on schedule. An angle older than 8 ms stops the jog.
For timing trips the dashboard shows the guard, preceding state, measured
interval and limit. The JSON fields are `state`, `fault_stage`, `fault_us`
and `limit_us`.

The trial targets **470 mA filtered Clarke magnitude** with a 360 mV
command ceiling. Given signed estimates A and B in mA, regulate
`sqrt(A² + (A + 2B)²/3)`. Balanced phases with 600 mA mean absolute
sum imply 471 mA peak, rounded down. The independent 1,200 mA raw
`|A| + |B|` trip runs on each pair before filtering. These experimental settings apply only to
Stage 4A. The controller does not regulate torque,
individual phase currents or shaft speed.

The first 1.5 s cover half an electrical turn. The field starts at rest
and reaches ⅔ Hz continuously. The voltage envelope eases from zero
to the original 240 mV/s rise rate over 200 ms. After a sustained pass,
the next start uses the AS5600 position and the prior field relationship
at ramp entry (`seed_direction` ±1). A reset after a failed attempt or
a reboot discards that estimate. A cold start can still move backward.
The next 1.5 s ramp from ⅔ to 5⅚ electrical Hz. The final 4.5 s use
encoder commutation with a **50 motor rpm** reference, assuming seven
pole pairs. Total reference travel is about 4.52 motor turns with perfect
tracking. Read measured rpm per one-second interval with `watch`.

The ramp establishes direction and learns the running phase offset
over its last 0.5 s. At handoff, ramp travel must agree within ¼ electrical
turn and the offset within ⅛ turn of its mean. Otherwise `PHASE_ACQUIRE`
stops the test. The command blends over 50 ms to measured rotor angle
plus the learned offset and half the tracking error, with correction
limited to ±30 electrical degrees. A half-turn of unwrapped error stops
the drive with `PHASE_LOST`. `phase_direction` is zero before handoff
and ±1 after. `phase_error_mrad` is electrical tracking error.
This offset is specific to the run. It does not calibrate the rotor
zero or the phase-current axes for torque FOC.
Net travel of 20,480 counts (five motor turns) or a step above 24
counts stops the drive.
The controller filters the three-pair Clarke median with a 5 ms time constant
and integrates the error at 2 V/(A·s) directly into the bounded command.
Rise is limited to 240 mV/s. A raw sum of 800 mA blocks increases immediately.
At that threshold the raw-sum median also commands 960 mV/s decay.
With three samples available the decay rate increases linearly from
960 mV/s at 900 mA to 9,600 mV/s at 1,000 mA and stays there until
the median falls. This experimental response cannot reverse the command.
The first two readings use the raw estimate with normal decay.
A channel pinned exactly at its idle
offset for 50 ms at or above 50 mV stops the drive with `NO_FEEDBACK`.
The drive stops at 7.5 s without automatic retry.

Crossing 16 counts in either direction for 10 ms records onset and the
test continues. Read `run_counts` and the completed entries of
`window_counts` for displacement after startup. `windows_done` counts
completed intervals, not passes. `SUSTAINED` requires confirmed onset,
at least 16 counts in the same direction in each of six consecutive
one-second intervals and no backtrack of 16 counts or more. Other completed
runs report `INCONCLUSIVE` or `NO_MOTION_CONFIRMED`. A pass indicates
continued motor movement at this resolution. It cannot establish exact
field tracking, a full motor revolution or output rotation.

For a confirmed crossing, `onset_us`, `onset_uv`, `onset_ma`,
`onset_median_ma` and `onset_counts` record the first crossing time,
prior voltage command, raw and median current estimates, and signed
displacement. The terminal `sweep_log` appends filtered mA as a sixth
column near the start and every 50 ms. The reset-capable build also
appends signed GPIO39 and GPIO36 deviations (mV) and the preceding
electrical command angle (mrad). The two inline channels are sampled
sequentially. With nominal R010 and gain 50, multiply each deviation by
two for estimated mA. Check mapping and polarity before inferring the
third phase. Once a full observation turn is logged, `watch` reports the
closest signed voltage phase for each channel with relative RMS error.
The fit assumes predominantly resistive response. Back EMF, phase lag,
offsets and clipping can spoil it. Keep the actual trace for diagnosis.
Live fields are `feedback_ma`,
`target_clarke_ma` and `command_uv`. After shutdown feedback retains the
last filtered sample and command returns to zero.

The idle reference uses at least 200 samples over two seconds. Each channel
must stay within 1400–1750 mV with at most 50 mV spread. Noise restarts
collection. After settling, the idle cutoff latches at an estimated
500 mA sum before drive starts. Smaller deviations above 50 mV block starting for two
clean seconds against the frozen reference and cancel any pending start.
Jog peaks exclude idle readings.

An idle scheduling gap without a press also requires two quiet seconds
against the frozen offsets. Moving the shaft or losing the sensor still
latches a fault after READY.

Core 0 handles networking. On core 1 the motor task (priority 6) runs
continuously during motion. A zero `control_period_us` denotes this mode.
The 1 ms watchdog timer monitors the enable pin independently of the loop.
The 1 ms current pair deadline uses measured time. After applying PWM,
the motor task requests an AS5600 read (priority 7) once 1.5 ms
has elapsed since the last read started. No further request is issued
until that read is published. The motor loop continues during the I²C
wait. At idle the encoder task samples independently. Both ADCs use
the same 4,096-entry mV table populated by the calibration driver at boot.
For the longest sample interval, `watch` reports time before ADC acquisition,
time in PWM waits, conversion and calibration (`adc_at_max_us`), and time
from acquisition to the control timestamp (`after_adc_us`). These elapsed
times include interrupts. Compare `max_pair_us` and `max_angle_age_us`
with the previous run.
An invalid angle, a rail reading or a
current sampling gap above 1 ms stops the jog.
Both synchronized ADC1 requests use the 70–76% rising window of the 25 kHz PWM counter.
Read GPIO36 before GPIO39 during calibration and motion. The channels
remain sequential and may span several carrier periods. The counter
at request and return cannot establish the exact conversion instant.
The controller waits for the next window after a miss. `window_misses`
counts requests that waited at least one PWM period. A wait of 1 ms
stops the test with `PWM_WINDOW`. Conversion or calibration errors also
stop the test. Both raw conversions precede calibration. The terminal
frame reports the sum and maximum absolute request separation in
`sum_skew_us` and `max_skew_us`.

At the nominal 500 mV/A sensitivity, **every powered pair** trips at 600 mV
of summed absolute deviations (1.2 A estimated). The median never suppresses
a raw trip. At the highest permitted 1750 mV bias, a one-sided positive
trip would nominally read 2350 mV. That leaves 100 mV to the top of the
[ESP32 ADC effective range](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32/schematic-checklist.html#adc)
at 12 dB attenuation, before measurement error.

After shutdown, `/telemetry` includes the last eight valid powered sample
pairs in `current_trace`, oldest first. Each row gives elapsed µs, signed
GPIO39 and GPIO36 deviations in mV, prior commanded amplitude in µV and
electrical angle in mrad. The remaining columns give request separation
in µs (positive when GPIO39 was first), two raw ADC codes, two PWM counts
at request (negative for descending), two conversion durations and the
two request times since startup in µs. The last two columns contain the
signed PWM counters at driver return. These are software observations.
`near_trip` uses the same format and freezes up to four pairs either side
of the first 1,000–1,199 mA raw sum. `trigger_index` locates that pair or
is −1 when absent. No samples are taken to complete a trace after a trip.
Paired columns always list GPIO39 first. A running current trip includes
the triggering pair. Compare it with the preceding pairs before interpreting a peak.
The commands are software values. Actual winding voltage is unmeasured.

`isolated_steps` counts readings at least 100 mV away from both neighbors
when those neighbors differ by at most 40 mV. Counts are grouped by
GPIO39 first, GPIO39 second, GPIO36 first and GPIO36 second. This diagnostic
excludes the final sample, never filters the trip and cannot establish
that a current excursion was noise. `first_step39` saves the first isolated
GPIO39 reading and its two neighbors using the same columns. `watch`
reports counts per 1,000 interior pairs, excluding the two endpoints.
`adc_pairs` gives total powered pairs.

Adding magnitudes avoids cancellation from channel polarity and accounts
for possible current in the third phase. The readings are sequential and
can miss peaks. The stop is a software check, not calibrated current
regulation. A fault commands M0 enable low and parks PWM until reset.

Record the terminal frame and firmware hash. Initial movement may be
rotor alignment. Output motion, torque and calibrated current regulation
remain unverified. Investigate a trip before retrying.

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

GitHub compiles controller changes in a clean environment. With g++ installed,
run `python -m unittest tests.test_controller tests.test_bench` for strict
C++11 checks with `-Wall -Wextra -Werror` and simulated bench transfers.
The test simulates zeroing, motion, wraparound and lost readings.
With Python Playwright and Chrome installed, run `python tests/stage4_dashboard.py`
for offline hold, delay and release tests. All requests are simulated.
