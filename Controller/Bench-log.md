# Stage 4A bench history

[Current commissioning procedure](README.md#stage-4a--unloaded-rotation-test)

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
