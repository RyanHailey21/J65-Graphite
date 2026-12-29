# J65 controller

The default build tests the encoder with the power stage locked.
Follow [commissioning](Commissioning.md) in order before using the bench image.

| Target | Procedure |
|---|---|
| `stage1` | [USB and AS5600](Commissioning.md#stage-1--usb-encoder-check) |
| `stage2` | [MKS board and Wi-Fi](Commissioning.md#stage-2--mks-dual-foc-v32-plus) |
| `stage3` | [Locked current-loop test](Commissioning.md#stage-3--locked-current-loop-test) |
| `stage4` | [Unloaded rotation](#stage-4a--unloaded-rotation-test) |
| `stage5` | [Unloaded joint positioning](#stage-5--joint-positioning) |
| `j65` | [Separate joint controller and manual home](Commissioning.md#j65-controller-target) |

## Stage 4A · Unloaded rotation test

**Stage 4A has no current sensing or overcurrent protection.** It cannot detect
an out-of-range shunt signal, abnormal bridge bias or missing phase feedback.
The voltage envelope and motion watchdogs cannot detect a short circuit.
[PWM phase current can exceed supply current](https://support.maxongroup.com/hc/en-us/articles/360016161594-Motor-controllers-Input-current-versus-Motor-current-Power-Conversion).
Use independent protection, a fused regulated 12 V supply and an accessible cutoff.
The previous GPIO39 faults remain unexplained. [Bench evidence](Bench-log.md)
applies only to the recorded firmware.

### Before a powered build

1. Follow the [wiring and isolation checks](Commissioning.md#before-any-motor-connection).
   Secure the unloaded drive, verify the magnet stays attached in every
   orientation and keep the output clear. Leave M1 empty.
2. Verify M0 enable on GPIO22, active high, and A0/B0/C0 on GPIO32/33/25.
   Test inhibit through startup, reset, faults and loss of controller power
   with the motor disconnected. Verify protective hardware independently.
3. Record the board ID, measurements, firmware hash and approval. Include
   meter error and regulation in `busUpperMv` (12000–12300). There is no
   live bus measurement. Verify PWM and shutdown before connecting the motor.
4. Leave `POWER_STAGE`, `METER_VERIFIED` and `Bench board` locked in Git.
   The older fourth bench initializer is accepted for receipt compatibility.
   It cannot enable sensor checks. Motor profiles stay local.

Use `pio run -d Controller -e stage4` for the locked image. It uses the saved
network, serves a read-only dashboard and leaves PWM uninitialized.
Use USB alone for `uv run Controller/wifi.py COM7 status`. Disconnect USB
before VIN. Flash approval and motion approval are separate.

### One-command bench cycle

Run `uv run Controller/bench.py ACTION` from the repository root.

| Action | Effect |
|---|---|
| `build` | Offline motor-capable build from the local approved profile |
| `flash` | Authorized USB install, device match and USB/LAN idle verification |
| `run` | Same install followed by four minutes of monitoring and idle log sync |
| `watch` | Record one JSONL per attempt across resets. Options include `--once` and `--seconds 600` |
| `history` | Verify local copies and retain the latest 20 on the stopped controller |
| `ota` | Separately authorized wireless update and idle check |

For `flash` and `run`, use **USB only** with VIN, battery, motor leads and
encoder physically disconnected. Wait for USB and LAN idle verification,
then unplug USB before reconnecting VIN. Only the operator starts motion.
Ctrl+C stops monitoring only. Recover a failed write over USB after
inspecting `pending-usb.json` and the archive. Keep all receipts and logs.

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
previous log and stop the test. Wait for READY or a stopped, resettable
attempt. Run

```sh
uv run Controller/bench.py ota
```

This command checks the running image and slot against the latest receipt.
The ESP32 checks a single-use signature and parks M0 before writing the
inactive app slot with [ESP-IDF OTA](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/system/ota.html).
It checks the image digest before selecting the new slot and rebooting.
The command verifies the new slot, digest and zero-command idle over Wi-Fi.
Reload the dashboard. Only a new Start tap can start motion.

Keep the private signing key in `~/.j65/stage4a-ota.pem` on this computer.
Only its public key goes into the bench image. HTTP traffic is unencrypted.
The locked repository build has no update endpoint. A transfer failure
after parking leaves M0 inhibited. Encoder reads pause during the write.
Socket timeouts retry within the 5 s header and 90 s image budgets. If the
image was accepted but reboot verification timed out, inspect the drive.
Once it is back on Wi-Fi and still idle, use
`uv run Controller/bench.py verify-ota ARCHIVE` with the printed folder name.
This checks the pending image, previous receipt, active slot and idle frame
using GET only. It never resends firmware. USB recovery may be needed if
Wi-Fi fails to return.

### Intended test after commissioning

The motor build joins the saved isolated LAN. **Any device on that LAN
can command motion without pairing.** Reading `/telemetry` cannot start it.
`WAIT_ENCODER` and `WAIT_FRESH` restart standstill qualification.
Invalid encoder reads after `READY` latch a fault.

Keep the unloaded output clear through a full revolution and the physical
cutoff in reach. After two seconds stationary, tap **Start test** once.
The page maintains the heartbeat automatically. Power can start after
400 ms. Expect a short alignment movement in both directions before
acceleration. The test runs once for up to 14.4 s. Lifting your finger
does not stop it. Tap **Stop** to end early. Keep the page in front.
A 250 ms heartbeat timeout covers loss of the connection.
At 300 motor rpm this interval corresponds to 7.5° of output travel before coast.
If anything is unexpected, cut supply power immediately.

After shutdown the controller automatically saves the terminal JSONL
record before offering Reset, even without a connected monitor. The record
includes the application digest, boot ID, attempt number and sampled traces.
Use **Save log** for one attempt, **Download controller history** for the
archive, or `uv run Controller/bench.py history` while stopped to copy
new records into `build/controller/results/`. Repeated imports skip
identical records. Live polling adds PC timestamps separately.

The dashboard reports the saved run count and free LittleFS space. Below
10% free, sync while stopped. `watch` syncs when idle and after a result.
Successful `flash`, `run` and `ota` commands sync after idle verification.
The browser's download link only copies files. No scheduled job is needed.

Keep `build/controller/results/` backed up. The bench tool verifies the
download against local bytes and signs the older file IDs and hashes.
With M0 parked, the ESP32 checks each hash before deleting that copy.
The latest 20 stay on board. New records carry a sequence across boots.
Legacy records use flash receipts and attempt numbers. Ambiguous ties
stay on board. Incomplete downloads and local conflicts block cleanup.

When offline, unsynced runs accumulate. If storage fills or a write fails,
the dashboard tries a browser backup on receipt of the terminal frame.
Download it from the same browser and address or use **Save log** before
reset. If sync was deferred, retry `uv run Controller/bench.py history`
while stopped. Never reflash to retry a log transfer.

Investigate faults before retrying. **Reset test** clears the
attempt in RAM without rebooting the controller. It requires a stopped
state, zero command and M0 enable low. The board discards queued holds,
rechecks encoder standstill for two seconds and waits for
a new Start tap. Reset preserves saved results and cannot clear physical faults.

### Control and fault diagnosis

Reload the page after an update. Only the initiating WebSocket on port 81
maintains the attempt. The dashboard sends a heartbeat every 25 ms and
requests Stop on loss of acknowledgments. The ESP32 enforces a 250 ms lease.
Check `stop_reason` for user or connection stops. Timing faults record
`fault_stage`, `fault_us` and `limit_us`.

- Standstill requires at least 200 encoder samples over two seconds within
  eight counts. An idle timing lapse requires another two quiet seconds.
- Start requires a fresh angle and loop interval within 4 ms and a heartbeat
  within 30 ms. Hold qualification expires after one second. Before enable,
  neutral PWM must settle for two 25 kHz periods, latch all three compares
  and reach the common low interval.
- A hardware timer wakes the motor task every 500 µs. It requests an AS5600
  read every third tick when the last read has finished. A control gap over
  1 ms stops the test. An independent 1 kHz watchdog drops enable when
  refresh age exceeds 2 ms. Angles older than 4 ms block increases and
  those older than 8 ms stop motion.
- Alignment uses 175 mV over 1.9 s to estimate electrical zero and direction.
  Inspect `probe_counts` and `alignment_span_counts` for unstable, short or
  inconsistent movement. This does not establish mechanical home.
- The velocity PI commands voltage with a 360 mV ceiling through 50 rpm.
  The ceiling rises linearly to 760 mV at 300 rpm using the lower of
  reference and measured forward speed. See [the control law](src/Stage4.h).

The speed reference rises from 5.71 to 50 motor rpm in 1.5 s. One-second
plateaus at **50, 100, 150, 200, 250 and 300 rpm** alternate with one-second
ramps. Perfect tracking after alignment gives 32.78 motor turns or about
197° of output travel at 60:1. Only motor speed is measured.

`SUSTAINED` requires confirmed motion without reversal and every one-second
plateau within 10% of its target. `OFF_SPEED` can reflect any missed step.
For completed plateaus convert `window_counts` to rpm with `counts × 60 / 4096`.
The controller measures motor motion. Joint torque and speed remain unverified.

The encoder-only `sweep_log` row contains elapsed µs, prior command µV,
travel counts, electrical angle mrad, request mV and signed speed in tenths
of rpm. Identify this format by `control_period_us=500` and `max_loop_us`.
Earlier results retain their original schema and firmware digest.

## Stage 5 · Joint positioning

**Unloaded bench only.** Use the [same fixture, external protection and
power isolation](#before-a-powered-build) as Stage 4A. Neither profile has
phase current protection. Leave the arm and payload disconnected. Stage 5
does not hold a load when the cycle ends.

Use `pio run -d Controller -e stage5` for the locked build. For an authorized
wireless install use `uv run Controller/bench.py ota --stage5` following the
[OTA procedure](#wireless-updates). Omitting `--stage5` builds Stage 4A.
The existing `watch` and `history` commands read both versions.

1. Reload the dashboard. With M0 inhibited and the output clear, identify
   a visible reference on the output and a matching mark on the housing.
2. At READY select +5° and tap **Set home here**. This stores the current
   encoder reading as zero and latches the chosen excursion without enabling M0.
3. Check the displayed target, keep clear with the cutoff accessible and
   tap **Start** once. Stay on the page. The rotor first moves for electrical
   alignment. The joint then moves to the selected angle and returns to zero.
   Stop requests immediate shutdown. The heartbeat lease is 250 ms.
4. At POSITIONED check the physical marks. **Reset test** clears home and
   restores the +5° selection. Set home again before starting another move.
   Repeat with −5° before trying ±15° or ±30°. For a speed test, clear the
   entire arc in both directions before selecting +90° or −90°. A fault
   ends the test without a powered return. Re-establish a known zero
   before the next attempt.

[Stage5.h](src/Stage5.h) converts unwrapped motor counts to estimated joint
degrees using −360/(4096 × 60). Alignment travel is included. Backlash and
slip are invisible to the motor encoder. A position loop sets signed motor
speed for the existing velocity PI. Stage 5 requests up to 600 motor rpm
at 480 rpm/s (60°/s and 48°/s² at the joint). The ideal acceleration and
braking distance is 75°. The profile starts braking earlier to allow
90 ms of estimated delay and coasting. Actual speed depends on drag.

The voltage ceiling stays at 360 mV through 50 motor rpm. During acceleration
the controller can use up to 150 rpm of headroom above measured forward
speed, bounded by the requested speed. Headroom rises from zero at 50 rpm
to 150 rpm at 200 rpm. The voltage curve reaches 760 mV at 300 rpm and
1,360 mV at 600 rpm. At 263 rpm with a 600 rpm request this allows 986 mV.
Alignment retains its original ramp. Above 50 rpm in both demand and
forward motion, voltage may rise by 960 mV/s.

The ±90° test allows 20 s including alignment and return. Short moves retain
14.4 s. The controller stops if the estimate goes more than 2° outside
the commanded interval. Allow clearance beyond the nominal endpoints.

The encoder step check uses the larger of commanded and last measured
speed, capped at 720 rpm, over the actual sample interval up to 8 ms.
This allows for coasting during deceleration. USB and OTA idle checks
require both speed peaks to be zero and the short cycle to be selected.

The dashboard and logs show separate peak absolute speed demand
(`peak_reference_mrpm`) and motor speed (`peak_measured_mrpm`) after
alignment. Both use thousandths of an rpm. Check the time series for
sustained tracking. [Earlier results](Bench-log.md) apply only to the
recorded firmware. A 600 rpm command does not establish 10 rpm at the output.

Within 0.30° of either endpoint, a slow approach already moving toward the
goal above 3 and up to 12 motor rpm can continue toward 0.14° error.
The finish requests at most 12 rpm and 175 mV for up to 200 ms, checked
on velocity updates. Loss of approach speed, reversal or reaching the
inner target ends this step. Once released, drive stays neutral until
the error reaches 0.40° or the next leg begins. Completion requires
400 continuous ms in the settling state at ≤3 motor rpm and zero voltage
command. A final estimate can therefore differ by more than 0.30°.
The outbound estimate and time are `reached_mdeg` and `reached_us`
(zero time means unreached). `position_mdeg` is the last estimate at shutdown.
`watch` reports settling from first band entry to acceptance on each leg
using `out_band_us` and `return_band_us`. `settle_retries` counts exits
across the round trip. POSITIONED describes the encoder result only. Check actual output travel
and return error independently.

## Offline tests

Run `python check.py --controller` from the repository root with PlatformIO
Core installed. This compiles without flashing, reuses installed toolchains
and keeps only the latest completed log in `build/controller.log`.
Use `python check.py --controller-isolated` to test dependencies from scratch.
That also discards its downloaded toolchain. Both clean up on success,
failure or Ctrl+C and leave existing `Controller/.pio` files alone.
A forced process kill or power loss can leave a `build/pio-*` directory.

Keep Espressif32 8.x and SimpleFOC 2.4+ until the MCPWM driver builds
on Arduino-ESP32 4. Recheck sensing and timing after dependency updates.

Use `pio pkg update -d Controller` to refresh installed dependencies.
The compile check builds `stage1`, `stage2`, `stage3`, `stage4`, `stage5` and `j65`. Use `pio run -d Controller -e j65`
only when retaining local artifacts for the separate controller target.

GitHub compiles controller changes in a clean environment. With g++ installed,
run `python -m unittest tests.test_controller tests.test_bench` for strict
C++11 checks with `-Wall -Wextra -Werror` and simulated bench transfers.
The test simulates zeroing, motion, wraparound and lost readings.
With Python Playwright and Chrome installed, run `python tests/stage4_dashboard.py`
for offline Start, delay and Stop tests. All requests are simulated.
