# Controller bench history

[Rotation](README.md#stage-4a--unloaded-rotation-test) · [Joint positioning](README.md#stage-5--joint-positioning)

### Stage 5 · 150 rpm headroom before endpoint tuning · A750A2B56A3F · 29 December 2026 UTC

All three cycles on boot `c7eb9d35f9b4454f` finished POSITIONED with M0
inhibited. Both long moves reached the 1.36 V ceiling. Angles are motor
encoder estimates at 60:1.

| Attempt | Target (°) | Outbound estimate (°) | Return estimate (°) | Cycle (s) | Peak motor rpm |
|---:|---:|---:|---:|---:|---:|
| 1 | +90 | +89.619 | +0.141 | 12.946 | 550.4 |
| 2 | +30 | +29.646 | +0.123 | 11.286 | 357.1 |
| 3 | +90 | +89.871 | +0.265 | 10.825 | 548.3 |

In attempt 2 the first sampled error within 0.30° occurred at 4.40 s.
The estimate then drifted back to about 0.42° error twice. The outbound
leg was accepted at 7.72 s. First entry is approximate at 100 ms log spacing.

Firmware SHA-256 `A750A2B56A3F3090C76620730ED5F880D2FDF16D783E4192B14888ED1DF64DE9`.

### Stage 5 · 600 rpm with 75 rpm headroom · 930D14C5D474 · 29 December 2026 UTC

All three cycles on boot `4317474be1411d5b` finished POSITIONED with M0
inhibited. Settling began within 0.30° and continued below 0.40°. The
600 rpm target was not reached. Angles are motor encoder estimates at 60:1.

| Attempt | Target (°) | Outbound estimate (°) | Return estimate (°) | Cycle (s) | Peak motor rpm |
|---:|---:|---:|---:|---:|---:|
| 1 | +90 | +89.612 | +0.023 | 12.274 | 482.7 |
| 2 | +90 | +89.660 | +0.145 | 11.812 | 485.7 |
| 3 | −90 | −89.748 | −0.151 | 10.741 | 485.9 |

Firmware SHA-256 `930D14C5D47416DBC36E3DD3269ADDC1C743431360008458AB581DDFE8999240`.

### Stage 5 · 600 rpm before hysteresis · 18C07ADEAB52 · 29 December 2026 UTC

All three 90° attempts on boot `a7430236cc1cb017` timed out at 20 s. The
controller inhibited M0 after every attempt. Attempt 1 stopped before motion.

| Attempt | Target (°) | Accepted outbound (°) | Last estimate (°) | Peak motor rpm | Result |
|---:|---:|---:|---:|---:|---|
| 2 | +90 | — | +89.656 | 333.8 | Timeout outbound |
| 3 | +5 | +4.733 | +0.299 | 125.4 | Positioned |
| 4 | −90 | −89.981 | −0.300 | 318.1 | Timeout returning |
| 5 | −90 | — | −89.701 | 263.0 | Timeout outbound |

On return in attempt 4 the error alternated between 204 and 205 motor
counts around the 204.8-count threshold. The requested voltage repeatedly
switched between zero and about 162 mV. Attempt 5 peaked at 690 mV against
the 1,360 mV absolute ceiling. These are motor encoder estimates at 60:1.

Firmware SHA-256 `18C07ADEAB52F71B3150A46386AEA7D6C0054EAC465A3BB61CF636269ACB0FD4`.

### Stage 5 · 300 rpm command · B3046BBB5432 · 29 December 2026 UTC

All five moves on boot `77db5b0b3be918ba` finished POSITIONED with M0
inhibited. Attempt 1 ended NOT_STILL before motion. The motor encoder
estimates below use the nominal 60:1 ratio.

| Attempt | Target (°) | Outbound estimate (°) | Return estimate (°) | Cycle (s) | Peak motor rpm |
|---:|---:|---:|---:|---:|---:|
| 2 | +5 | +4.705 | +0.125 | 5.638 | 86.4 |
| 3 | +15 | +14.896 | +0.212 | 7.633 | 135.5 |
| 4 | +30 | +29.842 | +0.141 | 9.481 | 195.7 |
| 5 | +90 | +89.952 | +0.198 | 14.500 | 313.7 |
| 6 | +90 | +89.867 | −0.004 | 14.836 | 289.8 |

Across the four 90° legs, the fastest 0.50 ± 0.01 s intervals averaged
234.7–291.2 motor rpm from unwrapped counts and elapsed time. Peak commands
were 727 and 700 mV. Output speed and angle were not measured directly.

Firmware SHA-256 `B3046BBB5432C66B4F19050CD2FB483182A3ACF2E2D53FE9DDB6B4872C0749DE`.

### Stage 5 · 300 rpm command · 505E3401C042 · 29 December 2026 UTC

All four unloaded cycles on boot `f70648f0851df05e` finished POSITIONED
and inhibited M0. Acceleration was 120 motor rpm/s. The ±90° cycle used
a 20 s deadline. Shorter moves retained 14.4 s.

| Attempt | Target (°) | Outbound estimate (°) | Return estimate (°) | Cycle (s) | Peak motor rpm |
|---:|---:|---:|---:|---:|---:|
| 1 | +90 | +89.804 | +0.141 | 14.416 | 313.9 |
| 2 | +90 | +89.870 | +0.240 | 14.416 | 312.4 |
| 3 | -30 | -29.881 | -0.167 | 9.607 | 200.9 |
| 4 | -90 | -89.829 | -0.195 | 14.563 | 290.4 |

The three 90° cycles requested 300 rpm. Across their six legs, the fastest
0.50 ± 0.01 s intervals averaged 268.1–286.2 motor rpm, calculated from
change in unwrapped counts and actual elapsed time. Peaks alone do not
establish sustained 5 rpm output. Angles are AS5600 estimates at 60:1.
Backlash, external output accuracy, load capacity and heat remain unmeasured.

Firmware SHA-256 `505E3401C042902030B1238E5A9ED9622006A46E07F23355BEB22C092E67AA39`.
Signed OTA verified the active slot, application digest and unhomed idle.
Espressif32 8.0.0, Arduino-ESP32 3.3.12, SimpleFOC 2.4.0.

### Stage 5 positioning · DAD6C0475F11 · 29 December 2026 UTC

All four unloaded attempts on boot `ff0ed231be022d2a` finished POSITIONED
with M0 inhibited. Command ceiling 120 motor rpm, acceleration 120 rpm/s.
The controller required 400 ms settled within 0.30° at each endpoint.

| Attempt | Target (°) | Outbound estimate (°) | Return estimate (°) | Cycle (s) |
|---:|---:|---:|---:|---:|
| 1 | +5 | +4.708 | +0.149 | 5.575 |
| 2 | +30 | +29.867 | +0.231 | 10.237 |
| 3 | -5 | -4.702 | -0.179 | 5.575 |
| 4 | -30 | -29.826 | -0.185 | 10.216 |

The motor encoder estimates motion through the 60:1 reduction. The largest
absolute target error was 0.298° and the largest return error was 0.231°.
Actual output error, backlash and performance under load remain unmeasured.
The 120 rpm reference was not a measured speed limit. Peak sampled motor
speed reached 136.7 rpm.

### Stage 5 idle · DAD6C0475F11 · 29 December 2026 UTC

The ESP32 accepted the signed OTA but did not rejoin within the verification
window. After one manual power cycle, read-only verification matched slot
`0x10000` and the application digest. Boot `ff0ed231be022d2a` reported READY,
M0 inhibited, zero command, AS5600 field OK, home unset and storage ready.
No physical positioning test was run during commissioning. The 36 simulated
round trips do not establish output accuracy or load capacity.

Built with Espressif32 8.0.0, Arduino-ESP32 3.3.12 and SimpleFOC 2.4.0.

### Stage 4A encoder only · 50AB680126DD · 29 December 2026 UTC

Boot `4f3466ebbbb43143`, attempt 1, completed 14.400 s with SUSTAINED.
The six motor plateaus averaged 46.9, 99.6, 147.2, 195.2, 240.4 and 280.2 rpm.
Peak command was 732 mV and the longest control interval was 566 µs.
The motor encoder cannot verify gearbox output motion or phase current.

### Current telemetry only · 17395144F47B · 28 December 2026 UTC

Boot `3d27319b9ca71089` recorded four starts. Attempts 1 and 3 stopped
on `RAIL` at 13.929 and 13.511 s. GPIO39 reached 2369 and 2408 mV.
The final four accepted GPIO39 deviations were +598/+570/+560/+560 mV
and +582/+554/+532/+538 mV. The recorded data cannot distinguish
winding current from a sensing transient. Attempts 2 and 4 completed
in 14.4 s. Their first plateaus averaged 44.7 and 43.4 rpm, below the
45 rpm acceptance boundary. Their last plateaus averaged 275.9 and
278.8 rpm. Neither completed all six plateaus within tolerance.

### Low-speed recovery and two-slope feedforward · F9DF7CE7F146 · 28 December 2026 UTC

Signed OTA confirmed the active slot and digest. READY with M0 inhibited
and zero command. Feedforward rises 1.6 mV/rpm to 25 rpm, then 2.0 mV/rpm.
Faster recovery now spans the first plateau and fades by 100 rpm.
The running trip remains 2,000 mA. A first-order simulation did not
reproduce the prior low-speed deficit. Hardware checks covered idle only.
Built with Espressif 32 8.0.0, Arduino-ESP32 3.3.12 and SimpleFOC 2.4.0.

Subsequent boot `dbfc8d5db65cbbca` recorded four attempts. Attempts 1 and 3
ended in `CURRENT_LIMIT` at 13.922 s and 12.206 s. GPIO39/36 deviations were
+493/−533 mV and +504/−531 mV, sampled 240 and 280 µs apart. The absolute
sums were 2,052 and 2,070 mA at nominal scale. Attempt 2 ended `OFF_SPEED`
and attempt 4 ended `SUSTAINED`. These results apply to this image only.

### Velocity feedforward and startup recovery · 541C5872C7F2 · 28 December 2026 UTC

Signed OTA confirmed the running digest and changed slot. READY with M0
inhibited, zero command, 1.6 mV/rpm feedforward above entry and up to
25 mV startup assist. Disabled neutral requests moved to 90–96% rising.
Powered sampling remains 70–76%. Idle and running trips remain 500 and
2,000 mA. Host replay retained all three preceding prestart trips.
Hardware verification covered idle only.
Built with Espressif 32 8.0.0, Arduino-ESP32 3.3.12 and SimpleFOC 2.4.0.

Boot `c91dc3d2caa6929a` reached the first plateau five times, averaging
44.29 rpm. Four sweeps finished, averaging 283.74 rpm at the final target.
Attempts 3 and 6 passed all six tolerances. Attempt 1 failed the stationary
check and attempt 4 tripped at a raw sum of 2,008 mA.

Across 28 completed one-second windows, the median pairwise slope of
mean logged command versus window speed was 2.12 mV/rpm for pairs
separated by more than 40 rpm. This unloaded fit informed the next
feedforward slope. It does not establish a motor constant.

### 2 A raw sum trip · 5269F03C16FE · 28 December 2026 UTC

Signed OTA verified the active slot and digest at READY with M0
inhibited and zero command. Telemetry reported 2,000 mA and ADC limits
of 300–2,350 mV. Host tests passed 1,998 mA and stopped at 2,000 mA
for all sign combinations. Hardware verification covered idle only.
Built with Espressif 32 8.0.0, Arduino-ESP32 3.3.12 and SimpleFOC 2.4.0.

On boot `ab6d467b74d6dbb8` only attempt 1 completed. Its six plateau
means were 41.06, 93.28, 142.54, 189.59, 236.00 and 270.83 motor rpm.
Five stalls occurred at 2.21–2.51 s. Attempts 4, 9 and 10 tripped before
enable at 570, 516 and 564 mA under neutral PWM. One alignment and one
heartbeat failed. No powered 2 A trip occurred.

### Voltage alignment and raw current trip · 42F0999F5221 · 28 December 2026 UTC

Signed OTA verified READY, a changed slot, correct digest, zero command
and M0 inhibited. Alignment ramps to 175 mV. The same velocity PI
controls voltage after alignment. Clarke current is diagnostic only.
Host replay gave identical commands at 80 and 1,298 mA raw sums and
stopped at 1,300 mA. Hardware verification covered idle only.
Built with Espressif 32 8.0.0, Arduino-ESP32 3.3.12 and SimpleFOC 2.4.0.

On boot `f5178fc38a839eec`, attempts 1, 2 and 5 stopped at raw sums
of 1,312, 1,346 and 1,366 mA.
Attempts 3 and 4 stalled at 2.74 and 2.22 s. No attempt completed.

### Direct voltage velocity PI · 857853F4DF5D · 28 December 2026 UTC

Signed OTA verified the running image, changed slot and READY with M0
inhibited, zero request and zero command. After 470 mA alignment the
velocity PI uses 1 mV/rpm and 10 mV/(rpm·s). The 630 mA foldback,
1,300 mA raw shutdown and 360–760 mV envelope remain in effect.
Host simulation recovered 100 rpm at 350 and 400 mV before and after
a load step. Hardware verification covered idle only.
Built with Espressif 32 8.0.0, Arduino-ESP32 3.3.12 and SimpleFOC 2.4.0.

Boot `455ef1f77daa38af`, attempts 1 and 2, finished all 14.4 s at
172.69 and 187.66 motor rpm on the 300 rpm plateau. Both reported
`OFF_SPEED`. Peak raw sums were 1,194 and 1,264 mA. Above the first
speed reference, forced decay occupied 5.18% and 4.70% of run time.
The final plateau samples averaged 64 and 65 mV below the PI request.
Alignment handed off at 173.1 and 172.7 mV in the saved traces.

### Clarke foldback and 600 mA run cap · EAC48F4E26CC · 28 December 2026 UTC

Signed OTA verified the active image and slot at READY, M0 inhibited,
zero demand and zero command. Alignment remains at 470 mA with 500 mA
assist. Clarke foldback starts at 630 mA and accelerates from 650 to
700 mA. The independent 1,300 mA raw shutdown is unchanged.
Synthetic 140 rpm feedback averaged 599.7 mA. No motion test at install.

Boot `f75ad8033b32c2f1` recorded seven attempts. Attempts 1 and 4
completed all plateaus at 149.28 and 196.66 rpm on the final 300 rpm
reference. Attempts 2, 5 and 7 tripped at 1,438, 1,338 and 1,398 mA.
The last GPIO36 deviation changed by −166, −220 and −235 mV respectively.
The cause remains unresolved. Attempt 3 failed alignment and 6 lost the link.
Built with Espressif 32 8.0.0, Arduino-ESP32 3.3.12 and SimpleFOC 2.4.0.

### Matched alignment approach and 550 mA run cap · E67612651FCD · 28 December 2026 UTC

OTA verified at idle with M0 inhibited and zero command. The controller
reported 1.9 s calibration, 470 mA alignment, 500 mA assist cap, 550 mA
run cap and 1,300 mA raw trip. No motor motion requested at installation.
In the synthetic 140 rpm test, mean current rose from 473.1 to 497.7 mA.

Boot `ec0d4e3cf01cb3df`, attempts 1–3, completed alignment and all
14.4 s. All ended `OFF_SPEED` at 168.28, 106.52 and 132.79 motor rpm
respectively on the 300 rpm plateau. Peak raw sum was 1,086 mA.
From 7.4 to 14.4 s the 210 saved samples averaged 549.3 mA requested
and 467.6 mA filtered feedback. At 21 points the raw median reached
800 mA while the latest signed pair implied 460–617 mA Clarke.
Those points cannot reconstruct the three-pair Clarke median.

### High-speed voltage recovery · 0911E7331B2F · 28 December 2026 UTC

Attempts 4 and 7 completed all six plateaus below the final target.
Neither reached the voltage ceiling above the 50 rpm reference.
Attempt 3 stopped on unstable alignment, and 2 and 6 lost WebSocket
acknowledgments. Attempts 1 and 5 began at encoder counts 3363 and 3364
and both recorded −123 and −235 counts on the two opposing probe legs.
These traces do not identify the mechanical cause.

| Attempt | Motor rpm at the six plateaus | Recovery | Foldback |
|---|---|---:|---:|
| 4 | 52.6, 102.0, 137.9, 152.3, 153.7, 140.1 | 46.6% | 6.4% |
| 7 | 48.3, 86.0, 106.6, 102.4, 102.5, 113.2 | 48.3% | 5.6% |

Boot `7b44bc19368378f1` records in `build/controller/results/` matched
the application digest. Commissioned SHA-256
`0911E7331B2FA554FB65B1BB81978423D521BB28409D6905B6698D77B7D2F918`.

### Single tap and low-speed assist · 7B278C8533FE · 28 December 2026 UTC

Three of four attempts completed 14 s. Attempt 1 stopped on
`ALIGN_UNSTABLE`. The others ended `OFF_SPEED`. Low-speed assist never
activated. The longest sample gap was 650 µs.

| Attempt | Motor rpm at the six plateaus | Final request / feedback (mA) | Final command / ceiling (mV) |
|---|---|---:|---:|
| 2 | 51.9, 101.6, 136.3, 144.4, 148.2, 136.5 | 500 / 446 | 411 / 501 |
| 3 | 53.5, 92.5, 120.0, 125.5, 123.0, 138.2 | 500 / 443 | 410 / 498 |
| 4 | 52.9, 92.9, 91.3, 89.1, 95.9, 99.8 | 497 / 439 | 335 / 440 |

Final values average ten trace points per 300 rpm step. Ceiling estimates
use recorded motor speed. Across all three runs from 7 to 14 s, 22 of 210
points met the 800 mA median foldback threshold. These samples cannot
establish time spent at the ceiling or in foldback between points.
Boot `e76b9d1264031256` records in `build/controller/results/` matched
the application digest. Commissioned SHA-256
`7B278C8533FECFDBFAF135B34D551C37A4F3A0AEAF2EBE0C03B4E90F83562A27`.

### Electrical zero and encoder startup · 12C472796F51 · 28 December 2026 UTC

Two of five attempts completed all 14 s. Neither reached 300 motor rpm
on the final plateau. The longest ADC gap was 885 µs.

| Attempt | Result | Probe counts | Peak raw sum (mA) | Motor rpm at the six plateaus |
|---|---|---|---:|---|
| 1 | ALIGN_TRAVEL | −90, −214 | 1030 | — |
| 2 | STALL | +216, −207 | 1080 | — |
| 3 | ALIGN_TRAVEL | −83, −218 | 982 | — |
| 4 | OFF_SPEED | +209, −170 | 1252 | 45.7, 77.3, 87.6, 82.9, 83.7, 86.1 |
| 5 | OFF_SPEED | +153, −154 | 1052 | 51.4, 100.4, 121.8, 106.7, 109.5, 111.8 |

Boot `e67e31b4f3af4d1d` records in `build/controller/results/` matched
the application digest. Commissioned SHA-256
`12C472796F515E4E001F73004215E4E8581CED3E4CB8EF0B293101F3AC573675`.

### Progressive startup slowdown · 68CB4CE888CF · 28 December 2026 UTC

Boot `6d61b770b8f997a8` attempts 1, 2 and 4 reversed after 2.262, 2.274
and 2.271 s. Peak recorded ramp travel was 237, 233 and 233 counts.
Attempt 3 tripped during Hold with GPIO39/36 deviations of +10/+316 mV
before drive enable. No attempt reached velocity control. The four
records in `build/controller/results/` matched the application digest.
Commissioned SHA-256
`68CB4CE888CFCA02D08B92BF017F5A3F4412C07745B99C1A882948B6A42765BA`.

OTA verified at idle with M0 inhibited and zero command. Host replay
interpolated ten complete ramps from the two preceding images at 1 ms.
The field advanced throughout the three stalled traces. All three previous
handoffs qualified and all seven failed starts were rejected. The recorded
rotor trajectories cannot establish how the motor responds to this change.

### Encoder-assisted ramp · 65CDAA9A6D4A · 28 December 2026 UTC

All three attempts on boot `56790457b5118647` stopped at the 3 s
`PHASE_ACQUIRE` check. Ramp travel stalled at 227, 229 and 228 encoder
counts as field lead reached 45 electrical degrees. Peak raw sums were
944, 882 and 940 mA. The longest sample gap was 761 µs. The records in
`build/controller/results/` matched the installed application digest.
Commissioned SHA-256
`65CDAA9A6D4ABF1E04D3C1F9A690201FCDCAA69333ED631BB3C9203F6943EACC`.

Before installation, host replay of the seven complete ramp traces below
used linear interpolation from 50 ms to 1 ms. All three previous handoffs
still qualified. The field slowed before reversal in all four failed
starts, which then stopped on reversal. Replay fixes the recorded shaft
path and cannot show whether the revised field prevents slip on hardware.

### Linear ramp and instruction RAM · 31E1388BBF63 · 28 December 2026 UTC

No sampling deadline misses in eight attempts across two boots.
The 160,682 current pairs averaged 257 µs apart over 41.33 s of drive time.
The longest gap was 670 µs against 1,000 µs. The previous batch averaged
543 µs and all six attempts stopped on sampling gaps. The ramp and code
placement changed together, so their individual effects remain unknown.

| Boot | Attempt | Result | Time (s) | Longest gap (µs) | Peak raw sum (mA) |
|---|---:|---|---:|---:|---:|
| A | 1 | OFF_SPEED | 14.000 | 640 | 1222 |
| A | 2 | PHASE_ACQUIRE | 3.000 | 601 | 990 |
| A | 3 | CURRENT_LIMIT | 10.006 | 647 | 1312 |
| A | 4 | CURRENT_LIMIT | 5.182 | 670 | 1316 |
| A | 5 | PHASE_ACQUIRE | 3.000 | 607 | 1096 |
| B | 1 | STOPPED (WS_ACK) | 0.146 | 523 | 240 |
| B | 2 | PHASE_ACQUIRE | 3.000 | 604 | 972 |
| B | 3 | PHASE_ACQUIRE | 3.000 | 641 | 936 |

A1 averaged 48.33, 97.19, 111.18, 116.34, 138.98 and 176.73 motor rpm
on the six steps. Only A2 used a phase seed. All four acquisition stops
fell short of the expected 4.875 electrical turns during the ramp. GPIO36
dropped 297 and 288 mV at the current trips. The cause remains unresolved.

Controller records under `build/controller/results/` for boots A
`575399d2e0561858` and B `7a4fc155457a4e58` matched the OTA application
digest. Commissioned SHA-256
`31E1388BBF6300FA9AE2FCDE48FE0915929B495C10E19873AA1273A20FF4581B`.

### Eased acquisition · 076FE8B2E2F2 · 28 December 2026 UTC

All six attempts stopped on `SENSE_GAP` before the 3 s velocity handoff.
Five gaps were 1,001 µs and attempt 4 reached 1,003 µs against 1,000 µs.
Attempt 3 stopped at 1.761 ms with zero peak command. No run used a
phase seed or exceeded a 470 mA request. The peak raw sum was 1,002 mA
against the 1,300 mA trip. The 500 mA running cap remains untested.

Accepted current pairs averaged 543 µs apart across these attempts,
compared with 371 µs in the two startup-only runs of 858EB285CA24.
At the failing intervals, 597–715 µs elapsed before ADC acquisition,
284–401 µs during it and 2–3 µs afterward. The records cannot separate
control work from preemption during those intervals.

Controller records under `build/controller/results/` for boot
`401905870be23bc9` matched the OTA receipt by application digest.
Commissioned SHA-256
`076FE8B2E2F2D479D9EBEBF33FD9076D8A8C5CDFAE272FDFAAEB59CA05E190A4`.

### Velocity PI at 1,300 mA trip · 858EB285CA24 · 28 December 2026 UTC

Four of six attempts completed 14 s. All four finished off speed.
No current trip occurred, down from three in four attempts at 1,200 mA.
Only attempt 5 exceeded the old threshold. The table gives motor rpm
from each full one-second AS5600 interval and the peak raw current sum.

| Attempt | Result | 50 | 100 | 150 | 200 | 250 | 300 | Peak (mA) |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | OFF_SPEED | 51.37 | 97.15 | 126.75 | 137.12 | 136.48 | 169.06 | 1184 |
| 2 | OFF_SPEED | 39.67 | 92.17 | 94.01 | 98.36 | 101.02 | 121.17 | 1082 |
| 3 | PHASE_ACQUIRE | — | — | — | — | — | — | 1002 |
| 4 | PHASE_ACQUIRE | — | — | — | — | — | — | 1002 |
| 5 | OFF_SPEED | 53.51 | 104.79 | 147.47 | 153.40 | 135.70 | 112.53 | 1272 |
| 6 | OFF_SPEED | 53.83 | 94.50 | 93.34 | 95.27 | 106.25 | 123.02 | 1096 |

The 300 rpm step averaged 131.44 motor rpm across the four completions.
All 44 logged samples at that step requested 470 mA. Filtered Clarke
magnitude averaged 408 mA across those samples. Output speed was unmeasured.
Attempts 3 and 4 stopped at the 3 s handoff. The controller counted 132
isolated GPIO36 steps and 15 on GPIO39 across 164,849 interior pairs.
The cause remains unresolved.

Controller records under `build/controller/results/` for boot
`e90cc8320cca10f2` matched the OTA receipt by application digest.
Espressif32 8.0.0, Arduino-ESP32 3.3.12 and SimpleFOC 2.4.0.
Commissioned SHA-256
`858EB285CA24964D0EAC441DBC071BD7454071630CA66067E6711FD6690CFE69`.

### Velocity PI · 3C93EE2E4AA3 · 28 December 2026 UTC

Attempt 4 averaged 98.21 motor rpm over the first 0.4995 s of the
100 rpm plateau. No attempt completed that plateau. The 470 mA demand
cap and 1,200 mA raw trip applied to all four attempts.

| Attempt | Stop | Time (s) | 50 rpm step | Peak raw sum (mA) |
|---:|---|---:|---:|---:|
| 1 | PHASE_ACQUIRE | 3.000 | — | 960 |
| 2 | CURRENT_LIMIT | 4.725 | 53.04 | 1214 |
| 3 | CURRENT_LIMIT | 2.745 | — | 1374 |
| 4 | CURRENT_LIMIT | 5.500 | 51.88 | 1272 |

GPIO36 dropped 276, 287 and 297 mV on the three trip pairs while GPIO39
changed by at most 8 mV. The two ADC requests were 240–286 µs apart.
These traces cannot distinguish real peaks from sampling interference.
Replaying the terminal pairs at 1,300 mA still trips attempt 3. This
does not predict subsequent motor motion. Idle references were 1628–1635 mV.

Controller records under `build/controller/results/` for boot
`2279eac8d9209dff` matched the OTA receipt by application digest.
Espressif32 8.0.0, Arduino-ESP32 3.3.12 and SimpleFOC 2.4.0.
Commissioned SHA-256
`3C93EE2E4AA391162A7FA087867B61E0CB4A91BF4734AEC32D811D51348ABAC4`.

### Stepped rotation · F5D5CDF0FDC3 · 28 December 2026 UTC

Attempt 6 averaged 100.62 motor rpm for one second. None completed
the 14 s test or reached the 150 rpm plateau. Values below use complete
one-second AS5600 windows. Output rotation was not measured.

| Attempt | Stop | Time (s) | 50 rpm step | 100 rpm step | Peak raw sum (mA) |
|---:|---|---:|---:|---:|---:|
| 1 | PHASE_LOST | 5.061 | 49.91 | — | 1052 |
| 2 | STOPPED (POINTERUP) | 3.801 | — | — | 962 |
| 3 | CURRENT_LIMIT | 2.256 | — | — | 1420 |
| 4 | PHASE_LOST | 5.855 | 50.29 | — | 1178 |
| 5 | PHASE_LOST | 4.989 | 51.12 | — | 1064 |
| 6 | PHASE_LOST | 6.175 | 51.04 | 100.62 | 1110 |

All four phase stops crossed +180 electrical degrees of accumulated
trajectory error. The last speed estimates were 78.2–85.2 rpm against
99.4–108.8 rpm references. The final commands were 299–317 mV against
405–416 mV available. These records establish tracking lag. They cannot
distinguish mechanical drag from control response. Attempt 3 tripped as
GPIO36 changed from −104 to −471 mV relative to idle in 202 µs. The
origin of that excursion remains unresolved. No timing or link fault occurred.

Six controller records under `build/controller/results/` for boot
`7016aab2b554356c` matched the OTA receipt by application digest.
Espressif32 8.0.0, Arduino-ESP32 3.3.12 and SimpleFOC 2.4.0.
Commissioned SHA-256
`F5D5CDF0FDC309E39FFEFC5B1164860E2DEBB59F3CC775C2C07D8C2FBF1D5568`.

### Soft start and automatic history · 4B2333E774F1 · 28 December 2026 UTC

The controller saved all six unloaded attempts. Downloaded terminal
records matched the live captures. Three reached sustained rotation.
The 50 ms samples show 2.02° of backward startup travel in attempt 2
and none in attempts 3–6. Only 4 and 6 used the prior run's phase seed.
No bias or heartbeat fault occurred.

| Attempt | Result | Time (s) | Cruise (motor rpm) | Peak raw sum (mA) |
|---:|---|---:|---:|---:|
| 1 | SENSE_GAP | 0.002 | — | 58 |
| 2 | CURRENT_LIMIT | 6.697 | — | 1320 |
| 3 | SUSTAINED | 7.500 | 49.86 | 1190 |
| 4 | CURRENT_LIMIT | 1.954 | — | 1468 |
| 5 | SUSTAINED | 7.500 | 49.99 | 1196 |
| 6 | SUSTAINED | 7.500 | 50.09 | 1166 |

The first gap was 1044 µs. Both current trips coincided with sudden
GPIO36 changes. These observations cannot distinguish measurement
interference from real current. Output speed and load capacity are unverified.
Local records are under `build/controller/results/` for boot `33b46698ed13b810`.
Espressif32 8.0.0, Arduino-ESP32 3.3.12 and SimpleFOC 2.4.0.
Commissioned SHA-256
`4B2333E774F15A541CD07CFD72B0BF38019BCB716F7C281C36A687B6BBDFBD6B`.

### Encoder cruise baseline · 2FC43C3B613A · 28 December 2026 UTC

Attempt 6 completed 7.500129 s unloaded. The AS5600 recorded 18,174
net counts and 50.01 motor rpm over the 4.5 s cruise. Startup dipped
to −43 counts (−3.78°) at 0.55 s. The last four complete seconds
measured 50.36, 49.54, 50.54 and 49.51 rpm. No Hold bias excursions
occurred. The peak raw sum estimate was 1090 mA with a 1200 mA trip.
Only attempt 6 was retained. Repeatability, torque and output motion
remain unverified.

Local record `jog-1798478414120.jsonl`. Espressif32 8.0.0, Arduino-ESP32
3.3.12 and SimpleFOC 2.4.0. The commissioned image SHA-256 was
`2FC43C3B613A4FAA692FA634777DF3DED25BB0A052B85CF28514B16C4B516A2F`.
Tracked sources remain locked.

### Parked hold · C8AFCA38F62C · 28 December 2026 UTC

No sustained passes in seven attempts. Attempts 1, 5, 6 and 7 tripped
at raw sums of 1284, 1362, 1260 and 1282 mA. GPIO39 request ticks were
2687, 2823, 2795 and 2637 of 3200. Attempt 3 failed bias at tick 2879
with −78 mV on GPIO39. These observations motivate trying ticks
2240–2432. They cannot rule out real current spikes.

Attempt 2 stopped on `WS_ACK`. Attempt 4 completed 7.5 s but recorded
only +35, +16 and −20 counts over its last three one-second intervals.
The encoder handoff algorithm acquired direction on 12 prior ramp traces
and detected loss at 4.5 s in this fourth attempt (`jog-1798477733153.jsonl`).
This replay used the old 50 ms logs. It cannot predict the motor's
response to closed-loop commands.

### Synchronized neutral hold · 0FB1B84EB8AC · 28 December 2026 UTC

Attempts 2 and 3 ended in `BIAS` with M0 inhibited and zero powered
pairs. Both ADC requests were in the intended 2240–2880 rising window.
The terminal samples show excursions on GPIO39. They do not establish
a persistent offset or justify subtracting one from the current estimate.

| Local log | Hold (ms) | GPIO39 / 36 (mV) | Deviation (mV) | Request ticks |
|---|---:|---:|---:|---:|
| `jog-1798477360803.jsonl` | 43.953 | 1567 / 1636 | −65 / +8 | 2523 / 2263 |
| `jog-1798477366823.jsonl` | 3.991 | 1562 / 1628 | −70 / +2 | 2249 / 2311 |

### Neutral PWM preload · 012147168B36 · 28 December 2026 UTC

Attempts 3 and 4 ended with `BIAS` during Hold. M0 remained inhibited
and both logs show zero powered pairs and 0 µs of rotation. ADC requests
were unsynchronized during preload. The live readings changed after the
fault, so these logs cannot identify the triggering channel or amplitude.
Attempts 1 and 2 were outside the capture.

### Before neutral PWM preload · CDA541024075 · 28 December 2026 UTC

Attempts 2–4 tripped on the first powered ADC pair at zero commanded
voltage. GPIO39/36 deviations were +577/−459, +585/−465 and +707/−419 mV
at 370, 374 and 371 µs from RUNNING, respectively. The earlier firmware
could enable before all PWM updates took effect. These readings alone
cannot establish the cause. Attempts 5–7 completed the 7.5 s profile,
averaging 49.94, 50.06 and 50.00 motor rpm over the last four seconds.

### Working baseline · 50 motor rpm · 28 December 2026 UTC

The second attempt completed the 7.5 s profile with 18,495 motor encoder
counts (4.515 turns). The last four one-second intervals averaged 49.93 rpm.
The first attempt lost the heartbeat after 0.401 s.

| Local log | Result | Duration (s) | Peak raw sum (mA) | ADC pairs |
|---|---|---:|---:|---:|
| `jog-1798475787747.jsonl` | LINK_LOST | 0.400515 | 244 | 896 |
| `jog-1798475795491.jsonl` | SUSTAINED | 7.500311 | 1,156 | 15,031 |

The six post-startup intervals recorded 1,398, 3,150, 3,417, 3,401,
3,412 and 3,405 counts. The complete run had 15 isolated GPIO39 steps and
three on GPIO36. The drive was unloaded. This establishes motor motion only.

Four immediate repeats on this image stopped early. Attempts 3, 5 and 6
lost the heartbeat after 3.644, 1.294 and 3.081 s. Attempt 4 reached the
raw current trip at 1.280 s (1,312 mA). Repeatability remains unverified.

The commissioned image used GPIO36 first, rising PWM requests, a 470 mA
Clarke target, 1,200 mA raw trip and 360 mV command ceiling. Built with
Espressif32 8.0.0, Arduino-ESP32 3.3.12 and SimpleFOC 2.4.0.
Its SHA-256 was `7EC998559636B1904267D333C7AEC682A1F0501CC0B854070BD724039F87D37E`.
The committed source defaults to locked. Keep commissioning settings,
signing material, binaries and original logs local.

### Fixed read order trial baseline

Image `90B7E89F25AF` logged 24,396 powered pairs in attempts 1–4.
The first attempt lost the heartbeat. Attempts 2–4 stopped at raw sums
of 1,222, 1,228 and 1,212 mA. The fourth run reached 50.05 motor rpm
in its one complete cruise window. No attempt finished.

With alternating order, GPIO39 had 179 isolated excursions when read
first and 53 when read second. GPIO36 had 11 and 7. Across both orders
that is 9.51 and 0.74 per 1,000 interior pairs respectively. All three
trips had both requests on the descending counter. Earlier images also
tripped with mixed directions. The next trial changes order and request
window together, so it cannot separate their effects. Keep the same
current limits and compare rates, motor travel and trip traces.

### 50 rpm with Clarke feedback and continuous sampling

Image `250198EBFBA7`, attempt 1, `jog-1798475233891.jsonl` reached
50.09 rpm averaged over three complete cruise windows. It stopped at
6.534180 s on a 1,250 mA raw sum. The preceding seven pairs were at
1,044–1,124 mA. The command fell from 246.236 to 244.165 mV over
2.037 ms. The final zero in that trace was recorded after shutdown.
GPIO36 changed from −253 to −338 mV at the trip. The cause is unresolved.

The next trial increases voltage decay for repeated high readings.
Replaying the fixed samples with the revised controller still trips at
1,250 mA. Only a bench run can show how current responds to the lower command.

### 50 rpm before Clarke feedback

Image `ACD40FF14DC1`, attempt 2, `jog-1798473904218.jsonl` stopped at
5.326581 s on a raw sum of 1,302 mA. The last pair was +325 and -326 mV
relative to idle. The preceding pair was +226 and -252 mV. There is no
sample after shutdown to distinguish a switching transient from real current.
The same terminal pair gives a nominal 752 mA Clarke magnitude.

On three archived runs the 50 ms records after ramp gave relative phase
separations of 118–124 degrees. This supports the assumed polarity for
balanced phases. It does not calibrate gain or prove simultaneous sampling.

### Earlier rotation trials

The first 3 Hz test (image `F19D73408BA1`, log `jog-1798473031833.jsonl`)
stopped 389 ms into startup. The last valid sample was 8,366 µs old.
Its read took 446 µs and the next read began 7,796 µs after the first
started. The trace does not identify what delayed that read.

The onset sweep (image `6F07F2D2`) crossed 16 motor encoder counts at
1.040 s, 41.468 mV commanded and 106 mA estimated sum (94 mA median).
The 50 mV test (image `EFD4270E`, log `jog-1798467997636.jsonl`) completed
4.5 s with a peak estimated sum of 402 mA. The motor moved 16 counts
during startup and zero net counts over the next 3 s. The six intervals
measured −3, −3, +6, −3, −3, +6 counts. The 55 mV image was verified idle only.

The 150 mA trial (image `75E63079`, log `jog-1798468681804.jsonl`) reached
87.24 mV and a 454 mA peak sum. It completed the 4.5 s sweep with only
five net encoder counts after startup and no confirmed motion.

The 300 mA trial (image `CDB8657D`, log `jog-1798470219047.jsonl`) averaged
295 mA filtered after startup. It peaked at 632 mA raw and 141.39 mV
commanded. The last electrical cycle ended at the same encoder count at
which it started.

The 600 mA trial (image `FA89C3C0`, log `jog-1798471354294.jsonl`) stopped
at 915.855 ms on a 1,136 mA estimated sum. GPIO39 changed from −76 to
−289 mV while GPIO36 changed from +266 to +279 mV. An earlier GPIO39
excursion returned toward baseline on the next sample. The final reading
has no following sample to distinguish a transient from sustained current.

The 2 Hz trial (image `879C3C5E3C5B`, log `jog-1798472796968.jsonl`)
advanced 5,185 motor counts in 6.392 s before a 1,014 µs sample gap.
Peak raw sum was 1,078 mA. The log did not isolate the source of the delay.

The paced 3 Hz test (image `607283DB1444`, log `jog-1798473624076.jsonl`)
completed 7.5 s with 25.69 motor rpm measured at cruise. The oldest angle
was 1,848 µs and the longest current sampling interval was 818 µs.

### Bench handoff · 28 December 2026 UTC

**Sustained motor movement observed.** Image `5251F3CF0065` completed
4.500 s on the unloaded drive (`jog-1798471762630.jsonl`). The encoder
advanced 1,264 counts in total, including 1,138 counts (100.02°) across
six forward intervals after startup. The raw sum peaked at 1,070 mA.
The longer test below has separate evidence.

In the original ten-attempt series on the secured 5010 drive, MKS V3.2 PLUS
M0 stopped 40.327 ms into the last jog, before the sweep. The AS5600
reported a good field but the sample was 4,113 µs old against a 4,000 µs
limit. Travel and sweep both read 0°. The peak paired estimate was 306 mA
before reserve. The bench image used a 12.30 V bus bound and a 10 mV cap.

The [ten recorded attempts](../reports/Stage4A-2026-12-28.csv) use the first
observed terminal frame per attempt and the SHA-256 of the most recent
flashed image. Earlier images lacked some stop details. These bench images
enabled motion locally. The repository build remains locked.

The original log cannot separate bus latency from task scheduling.
The revised firmware reports the oldest running sample in `max_angle_age_us`,
the time spent in the encoder read in `read_at_max_us` and the remaining
delay in `after_read_us`. The read itself can include task preemption.
At that same peak, `pending_at_max_us` reports the age of a newer read
started but not yet published, or zero if none was observed. This time
is included in `after_read_us`. The earlier 8,195 µs trip did not record
this distinction, so the 6,851 µs after the read has no confirmed cause.


## Rev I through K only

With power isolated, the legacy P10 datum was used as follows.

Look straight down the shaft. Turn the mechanism gently by hand until the
   triangle on the short end of P10 points directly at the triangle on the
   P04 bearing tower. The long arm extends away from the pair. Approach
   from the same direction each time to reduce backlash error. Never force
   the arm against a stop.
