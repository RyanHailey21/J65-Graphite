# J65 Rev M · Print log

Design SHA-256 `c3407c1c4568fbb5983284694b37daab39ed80c7e1694d1547d6bd540f4c0ef4`

The operator confirmed the Rev K P01 finished on K1 SE and has one
Prusa W2plus set with 12 spacers. Reuse P02, P03, P06, P07, P08, P11
and the spacers for the first drive. Both drives need Rev K covers,
Rev L carriers and Rev M frames with six A03 sleeves each. PLA is for fit only.

| Local time | File | SHA-256 | Event | Printer | Estimate | Filament | Last observed |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-17 22:12 -0600 | `J65-M-K1SE-PLA-PEO-A01-A03-x6-P04-P09.gcode` | 4d70c9d70fd22e7378c389b090f537c63d0bb7e5a13c007cba72f6728b08c636 | Sliced | - | 4h 43m 9s | 136.15 g | - |
| 2026-12-17 22:13 -0600 | `J65-M-K1SE-PLA-PEO-A01-A03-x6-P04-P09.gcode` | 4d70c9d70fd22e7378c389b090f537c63d0bb7e5a13c007cba72f6728b08c636 | Sent | K1 SE | 4h 43m 9s | 136.15 g | Starting 0% at 2026-12-17 22:13 -0600 |
| 2026-12-17 22:13 -0600 | `J65-M-K1SE-PLA-PEO-A02-A03-x6-P04-P09.gcode` | 23926a9a770b1ec3814f345de3a1461fc07ad1385a6b5c1eaab023b1a28dbd21 | Sliced | - | 4h 41m 43s | 134.62 g | - |
| 2026-12-17 22:14 -0600 | `J65-M-K1SE-PLA-PEO-C-P01.gcode` | ee1767b97ce5fef1f2a5e3724700173602a47e8a62843d99e829c7d5b6cbd190 | Sliced | - | 1h 49m 5s | 52.72 g | - |
| 2026-12-17 22:15 -0600 | `J65-M-K1SE-PLA-PEO-D-P02-P03-P06-P07-P08-P11-P12-x12.gcode` | 8ac1a4f08f728b9593996d9e3813c62c5dc02f6929ff180f28db276ff5adf4c5 | Sliced | - | 2h 44m 47s | 85.90 g | - |
| 2026-12-19 11:44 -0600 | `J65-M-P02-P03-P06-P07-P08-P09-P11-P12-x12-A03-x6-PLA-Kate.gcode` | f5f731e2e0f902858c9fee3862901036274675e0c78292ca6cc3ccc1afda2eb7 | Sliced | - | 8h 40m 15s | 94.80 g | - |
| 2026-12-19 11:50 -0600 | `J65-M-P02-P03-P06-P07-P08-P09-P11-P12-x12-A03-x6-PLA-Kate-B0.gcode` | af49102aebaae85f61b4f0f959ca17dd5a24688d697317043e7117ccbced3532 | Sliced | - | 8h 21m 55s | 91.99 g | - |
| 2026-12-19 11:51 -0600 | `J65-M-P02-P03-P06-P07-P08-P09-P11-P12-x12-A03-x6-PLA-Kate-B0.gcode` | af49102aebaae85f61b4f0f959ca17dd5a24688d697317043e7117ccbced3532 | Sent | Kate | 8h 21m 55s | 91.99 g | Printing at 2026-12-19 11:51 -0600 |
<!-- end print events -->

## Inspection log

## Temporary bench prints

- 2026-12-18 20:31 -0600 · Sliced `J65-M-Bench-6806-Single-Inner-Outer-PLA-Saed.gcode` for one 6806ZZ. Inner and outer adapters only, PLA, 1h 32m 51s, 15.17 g.
  SHA-256 `23cdcdb521b89f5a45937c143d4c3e65a4db90e4b87a236d608ff52dad46f6b8`.
- 2026-12-18 20:31 -0600 · Sent to Saed. OctoPrint confirmed the active file. Outside the Rev M production count.
- Operator fit report for the Saed PLA pair above. Inner-9 fits. Outer-10p2 reportedly seats snugly outside P04. Installed, its shoulder leaves a gap at the bearing face and the output is off-center. Gap size unmeasured.
- The package says 30 × 42 × 7 mm. The operator measured approximately 25 mm bore, 37.2 mm OD and 7 mm width and confirmed a bare bearing slides onto P09. These dimensions suggest a 6805. Do not use Inner-9 or either 42.1 mm pocket with this bearing.
- The 6805 PLA spacer and sleeve transfers are listed under standalone fit jobs below. OctoPrint confirmed both starts.

## ARC-01 · Unloaded fit plate

- 2026-12-19 11:02 -0600 · Sliced `ARC-01-Hubs-Arm-22-PETG-Steve.gcode` in PETG, 20h 59m 30s, 170.55 g. [22 placements](../tools/arm_plate.py), separate from Rev M production.
  SHA-256 `a3e47d955d5b70034ece21e9132439ba9197ef5e15f57b64cdef3e705ec1e5d3`.
- 2026-12-19 11:03 -0600 · Sent to Steve. OctoPrint confirmed printing.
- 2026-12-19 11:08 -0600 · Canceled on Steve after the operator reported a first-layer scraping sound. OctoPrint confirmed idle with both heater targets off. Nozzle contact and bed damage unverified.
- Operator reported thin or ridged first-layer plastic and smoothing along the nozzle path. Possible sheet contact. Steve reported leveling on, 10 mm fade, a 0.234 mm mesh range and a −2.00 mm Z probe offset. Calibration unchanged.
- 2026-12-19 11:12 -0600 · Lighter ARC-01 slice (see standalone fit jobs below). Two walls, 10% gyroid, 0.24 mm first layer and 0.4 mm lift on first-layer retractions. Both previews checked. Held pending clearance checks.
- 2026-12-19 11:20 -0600 · Steve completed 16-point leveling at a 75 °C bed target via OctoPrint. Firmware reported settings stored and leveling on. New mesh −0.051 to +0.149 mm. Pointwise change +0.088 to +0.241 mm from the previous mesh. Probe offset remains −2.00 mm pending a physical nozzle gap check. Parked at Z15, heaters off. No restart.
- 2026-12-19 11:21 -0600 · OctoPrint confirmed the lighter PETG plate on Steve during warm-up. Verified SHA-256 and active 16-point mesh. Z-offset unchanged. Operator supervising first layer.

## Standalone fit jobs

Local time | File | SHA-256 | Event | Printer | Estimate | Filament | Last observed
--- | --- | --- | --- | --- | --- | --- | ---
2026-12-19 10:36 -0600 | `J65-M-Bench-6805-Axial-spacer-25-PLA-Kate.gcode` | 18187150fde19fdc9179a606136d6218ff775f8785e9b4559857767cdeec3f6e | Sliced | - | 10m 28s | 1.84 g | - |
2026-12-19 10:36 -0600 | `J65-M-Bench-6805-Axial-spacer-25-PLA-Kate.gcode` | 18187150fde19fdc9179a606136d6218ff775f8785e9b4559857767cdeec3f6e | Sent | Kate | 10m 28s | 1.84 g | Idle, verify outcome 100% at 2026-12-19 11:35 -0600 |
2026-12-19 10:36 -0600 | `J65-M-Bench-6805-Cover-sleeve-37-PLA-Saed.gcode` | 5fd077a5f236d8c521a2102e13d06af0a27c58aa9c91de14e3c1e967821c0783 | Sliced | - | 1h 40m 22s | 15.52 g | - |
2026-12-19 10:36 -0600 | `J65-M-Bench-6805-Cover-sleeve-37-PLA-Saed.gcode` | 5fd077a5f236d8c521a2102e13d06af0a27c58aa9c91de14e3c1e967821c0783 | Sent | Saed | 1h 40m 22s | 15.52 g | Printing 56% at 2026-12-19 11:35 -0600 |
2026-12-19 11:12 -0600 | `ARC-01-Hubs-Arm-22-PETG-Steve-W2-I10-L1.gcode` | 022869b4185f9525016b13eda0783f0d4556adecc298444ee6722347bdf3834e | Sliced | - | 16h 55m 29s | 133.24 g | - |
2026-12-19 11:21 -0600 | `ARC-01-Hubs-Arm-22-PETG-Steve-W2-I10-L1.gcode` | 022869b4185f9525016b13eda0783f0d4556adecc298444ee6722347bdf3834e | Sent | Steve | 16h 55m 29s | 133.24 g | Printing 0% at 2026-12-19 11:34 -0600 |
2026-12-20 14:17 -0600 | `ARC-07-Base-Locks-PETG-Steve.gcode` | 59ce45746b26b90c7bda212505a7b26db129b5e50dc2149724095f729ed9bae9 | Sliced | - | 4h 13m 58s | 55.96 g | - |
2026-12-20 14:17 -0600 | `ARC-07-Base-Locks-PETG-Steve.gcode` | 59ce45746b26b90c7bda212505a7b26db129b5e50dc2149724095f729ed9bae9 | Sent | Steve | 4h 13m 58s | 55.96 g | Printing at 2026-12-20 14:17 -0600 |
2026-12-20 14:17 -0600 | `ARC-07-Upper-Keyed-Ties-PLA-Kate.gcode` | f9f5ff95b8dded994aab0fb63623e8015c496b7374dcd6873d7387121ec34326 | Sliced | - | 3h 31m 8s | 46.36 g | - |
2026-12-20 14:17 -0600 | `ARC-07-Upper-Keyed-Ties-PLA-Kate.gcode` | f9f5ff95b8dded994aab0fb63623e8015c496b7374dcd6873d7387121ec34326 | Sent | Kate | 3h 31m 8s | 46.36 g | Printing at 2026-12-20 14:17 -0600 |
2026-12-20 14:17 -0600 | `ARC-07-Drive-Level-Rods-PLA-Saed.gcode` | 523967e6a7734344c21a1bfe857162ac06bb2d213193c116def2ed31f0875d80 | Sliced | - | 3h 21m 29s | 42.90 g | - |
2026-12-20 14:17 -0600 | `ARC-07-Drive-Level-Rods-PLA-Saed.gcode` | 523967e6a7734344c21a1bfe857162ac06bb2d213193c116def2ed31f0875d80 | Sent | Saed | 3h 21m 29s | 42.90 g | Printing at 2026-12-20 14:17 -0600 |
2026-12-25 10:16 -0600 | `ARC-07-Forearm-1-no-sleeve-PLA-Kate.gcode` | 95d108f8c49f1c5d5c800e037235aeebfc2cd3c98b435ebdac933092be8deb5f | Sliced | - | 2h 36m 1s | 28.14 g | - |
2026-12-25 10:16 -0600 | `ARC-07-Forearm-2-PLA-Saed.gcode` | 8fff7e29790301aac725a8e8f3f2d3040614458b7825a933f4acbc5671801b55 | Sliced | - | 2h 31m 25s | 29.62 g | - |
2026-12-25 10:16 -0600 | `ARC-07-Forearm-1-no-sleeve-PLA-Kate.gcode` | 95d108f8c49f1c5d5c800e037235aeebfc2cd3c98b435ebdac933092be8deb5f | Sent | Kate | 2h 36m 1s | 28.14 g | Printing at 2026-12-25 10:16 -0600 |
2026-12-25 10:16 -0600 | `ARC-07-Forearm-2-PLA-Saed.gcode` | 8fff7e29790301aac725a8e8f3f2d3040614458b7825a933f4acbc5671801b55 | Sent | Saed | 2h 31m 25s | 29.62 g | Printing at 2026-12-25 10:16 -0600 |
2026-12-25 10:20 -0600 | `ARC-07-Forks-Palm-PETG-Steve.gcode` | 2e494df0215611f08619ba2dfc8c6e6833948b72b8682d3b2fb421076de751a8 | Sliced | - | 3h 37m 52s | 43.56 g | - |
2026-12-25 10:20 -0600 | `ARC-07-Cradle-Jaws-PETG-Steve.gcode` | b6a75ea3091657ec0feb4df8b232676d4fb22dfa58d0fcd4387b74d1e0b7e34f | Sliced | - | 4h 11m 41s | 48.02 g | - |
2026-12-25 10:21 -0600 | `ARC-07-Forks-Palm-PETG-Steve.gcode` | 2e494df0215611f08619ba2dfc8c6e6833948b72b8682d3b2fb421076de751a8 | Sent | Steve | 3h 37m 52s | 43.56 g | Printing at 2026-12-25 10:21 -0600 |
2026-12-25 10:24 -0600 | `ARC-07-Forearm-2-PLA-Saed.gcode` | 8fff7e29790301aac725a8e8f3f2d3040614458b7825a933f4acbc5671801b55 | Sent | Saed | 2h 31m 25s | 29.62 g | Printing at 2026-12-25 10:24 -0600 |
2026-12-26 09:30 -0600 | `ARC-07-Forearm-1-no-sleeve-PLA-Kate.gcode` | 95d108f8c49f1c5d5c800e037235aeebfc2cd3c98b435ebdac933092be8deb5f | Sent | Kate | 2h 36m 1s | 28.14 g | Printing at 2026-12-26 09:30 -0600 |
2026-12-26 13:34 -0600 | `ARC-07-Accessories-81-PETG-Steve.gcode` | c460d8c1682b12459d0534be384f8f1c05d7f6ae8534f02eba047ce0e4063cad | Sliced | - | 5h 20m 9s | 54.90 g | - |
2026-12-26 13:35 -0600 | `ARC-07-Accessories-81-PETG-Steve.gcode` | c460d8c1682b12459d0534be384f8f1c05d7f6ae8534f02eba047ce0e4063cad | Sent | Steve | 5h 20m 9s | 54.90 g | Printing at 2026-12-26 13:35 -0600 |
2026-12-27 12:33 -0600 | `J65-RevO-P03-RevP-P06-Sleeve-PLA-Kate.gcode` | 7cac0354f56c58b8817cffa3c8b6a1f250c1832c3a4b46d43d48f20e67bc6f35 | Sliced | - | 27m 40s | 3.38 g | - |
2026-12-27 12:33 -0600 | `J65-RevO-P03-RevP-P06-Sleeve-PLA-Kate.gcode` | 7cac0354f56c58b8817cffa3c8b6a1f250c1832c3a4b46d43d48f20e67bc6f35 | Sent | Kate | 27m 40s | 3.38 g | Printing at 2026-12-27 12:33 -0600 |
2026-12-27 15:25 -0600 | `J65-RevP-P06-Carrier-Keeper-PLA-Kate.gcode` | 0bb7384e3ad0e1f2546999a27477f77db0d6dd90ab7661f821f04237ba2c9243 | Sliced | - | 16m 0s | 0.86 g | - |
2026-12-27 15:25 -0600 | `J65-RevP-P06-Carrier-Keeper-PLA-Kate.gcode` | 0bb7384e3ad0e1f2546999a27477f77db0d6dd90ab7661f821f04237ba2c9243 | Sent | Kate | 16m 0s | 0.86 g | Carrier detached from bed (reported by operator) |
2026-12-27 16:03 -0600 | `J65-RevP-P06-Carrier-Retry-Brim4-PLA-Kate.gcode` | a4c68963933fe0fbe2933206edcfea965c60d9dc4a7f8b613eb9ff4b29644cd1 | Sliced | - | 8m 2s | 0.31 g | - |
2026-12-27 16:03 -0600 | `J65-RevP-P06-Carrier-Retry-Brim4-PLA-Kate.gcode` | a4c68963933fe0fbe2933206edcfea965c60d9dc4a7f8b613eb9ff4b29644cd1 | Sent | Kate | 8m 2s | 0.31 g | Printing at 2026-12-27 16:03 -0600 |
2026-12-27 17:31 -0600 | `J65-RevQ-P06-Carrier-PLA-Kate.gcode` | de9e66a96129297680cd9b46b1d3c6f53864f8225841ad6ec9f9716b996aeb60 | Sliced | - | 6m 40s | 0.27 g | - |
2026-12-27 17:31 -0600 | `J65-RevQ-P06-Carrier-PLA-Kate.gcode` | de9e66a96129297680cd9b46b1d3c6f53864f8225841ad6ec9f9716b996aeb60 | Sent | Kate | 6m 40s | 0.27 g | Printing at 2026-12-27 17:31 -0600 |
2026-12-28 15:24 -0600 | `ARC-07-Servo-Shafts-PETG-Steve.gcode` | 06752d0d8ad5b7c1646d1adff3b7aca62b3ab2f21bdc92d49385a4c5c4356e11 | Sliced | Steve | 4h 11m 25s | 42.07 g | - |
2026-12-28 15:24 -0600 | `ARC-07-Servo-Left-PLA-Kate.gcode` | 7ab81a4f152571cb2ec80b9dca30c43eef4b17d4c4863a7f00c1b5e2ebb66c6d | Sliced | Kate | 5h 16m 19s | 77.57 g | - |
2026-12-28 15:24 -0600 | `ARC-07-Servo-Right-PLA-Saed.gcode` | 39d25882bec93696c4622b776610127c83eb8638ea53bf92d82a4328e3508e24 | Sliced | Saed | 5h 1m 59s | 75.94 g | - |
2026-12-28 15:25 -0600 | `ARC-07-Servo-Shafts-PETG-Steve.gcode` | 06752d0d8ad5b7c1646d1adff3b7aca62b3ab2f21bdc92d49385a4c5c4356e11 | Sent | Steve | 4h 11m 25s | 42.07 g | Printing at 2026-12-28 15:25 -0600 |
2026-12-28 15:25 -0600 | `ARC-07-Servo-Left-PLA-Kate.gcode` | 7ab81a4f152571cb2ec80b9dca30c43eef4b17d4c4863a7f00c1b5e2ebb66c6d | Sent | Kate | 5h 16m 19s | 77.57 g | Printing at 2026-12-28 15:25 -0600 |
2026-12-28 15:25 -0600 | `ARC-07-Servo-Right-PLA-Saed.gcode` | 39d25882bec93696c4622b776610127c83eb8638ea53bf92d82a4328e3508e24 | Sent | Saed | 5h 1m 59s | 75.94 g | Printing at 2026-12-28 15:25 -0600 |
2026-12-29 09:07 -0600 | `ARC-07-Planetary-Journals-Sockets-Saddles-PETG-Steve.gcode` | 87952a3661971276d4f56ebe7b54bec7109b4aae28c525b8cbb2dbf36e107b0d | Sliced | Steve | 4h 45m 14s | 49.40 g | - |
2026-12-29 09:07 -0600 | `ARC-07-Planetary-Journals-Sockets-Saddles-PETG-Steve.gcode` | 87952a3661971276d4f56ebe7b54bec7109b4aae28c525b8cbb2dbf36e107b0d | Sent | Steve | 4h 45m 14s | 49.40 g | Printing at 2026-12-29 09:07 -0600 |
2026-12-29 09:07 -0600 | `ARC-07-Planetary-Lift-PLA-Kate.gcode` | e41c31fe2b5581942f2c768491c447d0a61955de3db8c2421fbbf7ff35ac0185 | Sliced | Kate | 2h 44m 38s | 31.12 g | - |
2026-12-29 09:07 -0600 | `ARC-07-Planetary-Lift-PLA-Kate.gcode` | e41c31fe2b5581942f2c768491c447d0a61955de3db8c2421fbbf7ff35ac0185 | Sent | Kate | 2h 44m 38s | 31.12 g | Printing at 2026-12-29 09:07 -0600 |
2026-12-29 09:07 -0600 | `ARC-07-Planetary-Reach-PLA-Saed.gcode` | 527aa2f88db035a243c618ded736dac398c5e6674eda19c76ca20bd24213ac1e | Sliced | Saed | 2h 1m 32s | 26.81 g | - |
2026-12-29 09:07 -0600 | `ARC-07-Planetary-Reach-PLA-Saed.gcode` | 527aa2f88db035a243c618ded736dac398c5e6674eda19c76ca20bd24213ac1e | Sent | Saed | 2h 1m 32s | 26.81 g | Printing at 2026-12-29 09:07 -0600 |
2026-12-29 11:12 -0600 | `ARC-07-Planetary-Lift-Retry-PLA-Kate.gcode` | ed3cc531d50d0572d391540fedcffa77a853564b22d29a42b037e38dc03f4a56 | Sliced | Kate | 3h 6m 59s | 31.12 g | - |
2026-12-29 11:12 -0600 | `ARC-07-Planetary-Lift-Retry-PLA-Kate.gcode` | ed3cc531d50d0572d391540fedcffa77a853564b22d29a42b037e38dc03f4a56 | Sent | Kate | 3h 6m 59s | 31.12 g | Printing at 2026-12-29 11:12 -0600 |
2026-12-29 11:25 -0600 | `ARC-07-Planetary-Reducers-x2-PLA-Saed.gcode` | 3a3d365eb14f114192c36ca3606761d5deaf24364902c9f90299a22c2ba7b7ac | Sliced | Saed | 11h 55m 57s | 79.97 g | - |
2026-12-29 11:26 -0600 | `ARC-07-Planetary-Reducers-x2-PLA-Saed.gcode` | 3a3d365eb14f114192c36ca3606761d5deaf24364902c9f90299a22c2ba7b7ac | Sent | Saed | 11h 55m 57s | 79.97 g | Printing at 2026-12-29 11:26 -0600 |
2026-12-29 11:40 -0600 | `J65-RevS-P01-P07-PLA-Kate.gcode` | d941e142e4d4b5d4ef1f341d743287a5a0ade9bc2106b55b587530d38ac6f2ea | Sliced | Kate | 2h 55m 41s | 36.38 g | - |
2026-12-29 11:40 -0600 | `J65-RevS-P02-P03-P04-P06A-P06B-PLA-Saed.gcode` | d0d94373d8c38c37645b532aa94c89c7079ea9516aa2b2a0c0874da21c10cd79 | Sliced | Saed | 2h 46m 40s | 25.64 g | - |
2026-12-29 11:40 -0600 | `J65-RevS-P08-P09-P11-PETG-Steve.gcode` | 03bea5f24682d4b58ab63bddc06994e418b4b5b1031c9bf26fbb7784f3f791e5 | Sliced | Steve | 2h 47m 56s | 32.32 g | - |
2026-12-29 14:08 -0600 | `J65-RevS-K1SE-PLA-PEO-3W10.gcode` | d55c5dd1140a1ce79b059bab01e6c70d80aa4c21b717ed48b8bb8bcf3c70703b | Sliced | K1 SE | 5h 36m 45s | 133.31 g | - |
2026-12-29 14:09 -0600 | `J65-RevS-K1SE-PLA-PEO-3W10.gcode` | d55c5dd1140a1ce79b059bab01e6c70d80aa4c21b717ed48b8bb8bcf3c70703b | Sent | K1 SE | 5h 36m 45s | 133.31 g | - |
2026-12-29 18:48 -0600 | `J65-RevS-Full-3W10-PLA-Kate.gcode` | 0fa3e53e12e8fd92293afc4d7b79335e026bbc924291bd5347e3dff28a4fe5c6 | Sliced | Kate | 14h 16m 42s | 134.65 g | - |
2026-12-29 18:49 -0600 | `J65-RevS-Full-3W10-PLA-Kate.gcode` | 0fa3e53e12e8fd92293afc4d7b79335e026bbc924291bd5347e3dff28a4fe5c6 | Sent | Kate | 14h 16m 42s | 134.65 g | Printing at 2026-12-29 18:49 -0600 |
2026-12-30 15:18 -0600 | `ARC-07-Planetary-Slotted-Servo-Covers-x2-PETG-Steve.gcode` | a6cc502d43d65ff9fa4a4e588c6401c530ed6fc905433243de372e9c79a5b9f4 | Sliced | - | 3h 16m 36s | 33.46 g | - |
2026-12-30 15:18 -0600 | `ARC-07-Planetary-Slotted-Servo-Covers-x2-PETG-Steve.gcode` | a6cc502d43d65ff9fa4a4e588c6401c530ed6fc905433243de372e9c79a5b9f4 | Sent | Steve | 3h 16m 36s | 33.46 g | Printing at 2026-12-30 15:18 -0600 |
2027-01-01 16:25 -0600 | `ARC-07-Planetary-J1-Lift-Journal-PLA-Kate.gcode` | c1090c063eb8ccf09fe8c00a5fb0670b729d2ac8c50e06dbd535d8a74b0b886d | Sliced | Kate | 58m 38s | 5.81 g | - |
2027-01-01 16:25 -0600 | `ARC-07-Planetary-J1-Lift-Journal-PLA-Kate.gcode` | c1090c063eb8ccf09fe8c00a5fb0670b729d2ac8c50e06dbd535d8a74b0b886d | Sent | Kate | 58m 38s | 5.81 g | Printing at 2027-01-01 16:25 -0600 |
2027-01-01 16:25 -0600 | `ARC-07-Planetary-J2-Reach-Journal-PLA-Saed.gcode` | 73a463f878b98d03640f9686f73659cffc0c8e41ed19a62d745d0077c7ac4077 | Sliced | Saed | 58m 40s | 5.58 g | - |
2027-01-01 16:26 -0600 | `ARC-07-Planetary-J2-Reach-Journal-PLA-Saed.gcode` | 73a463f878b98d03640f9686f73659cffc0c8e41ed19a62d745d0077c7ac4077 | Sent | Saed | 58m 40s | 5.58 g | Printing at 2027-01-01 16:26 -0600 |
2027-01-01 17:37 -0600 | `ARC-07-Gripper-Right-Light-PLA-Saed.gcode` | e03f94561467b4292ffd8cdfdb9f0ddc9405c41825274a641a18947abd8a9ca8 | Sliced | Saed | 2h 56m 37s | 30.03 g | - |
2027-01-01 17:38 -0600 | `ARC-07-Gripper-Right-Light-PLA-Saed.gcode` | e03f94561467b4292ffd8cdfdb9f0ddc9405c41825274a641a18947abd8a9ca8 | Sent | Saed | 2h 56m 37s | 30.03 g | Printing at 2027-01-01 17:38 -0600 |
2027-01-01 17:38 -0600 | `ARC-07-Gripper-Palm-Jaw-L-PLA-Kate.gcode` | 8d0a5a19f33f095451a91d1bb693e72c542ca84bfad6400435e05b293c3fbbde | Sliced | Kate | 2h 57m 24s | 36.67 g | - |
2027-01-01 17:38 -0600 | `ARC-07-Gripper-Palm-Jaw-L-PLA-Kate.gcode` | 8d0a5a19f33f095451a91d1bb693e72c542ca84bfad6400435e05b293c3fbbde | Sent | Kate | 2h 57m 24s | 36.67 g | Printing at 2027-01-01 17:38 -0600 |
2027-01-01 17:38 -0600 | `ARC-07-Gripper-Drive-L-Adapter-Idlers-PETG-Steve.gcode` | 15129ddf77472ebc08c7fb9c92f4f6c5ca18b82ce2c26082ce69e479cadf787b | Sliced | Steve | 2h 42m 0s | 25.49 g | - |
2027-01-01 17:38 -0600 | `ARC-07-Gripper-Drive-L-Adapter-Idlers-PETG-Steve.gcode` | 15129ddf77472ebc08c7fb9c92f4f6c5ca18b82ce2c26082ce69e479cadf787b | Sent | Steve | 2h 42m 0s | 25.49 g | Printing at 2027-01-01 17:38 -0600 |
2027-01-01 20:59 -0600 | `ARC-Simple-3-Upper-Halves-PLA-Saed.gcode` | 3f1a3937e4f5f99b4217149a860a5ce475152d1b3f37524adb48be75db862276 | Sliced | Saed | 9h 49m 15s | 129.62 g | - |
2027-01-01 21:00 -0600 | `ARC-Simple-3-Upper-Halves-PLA-Saed.gcode` | 3f1a3937e4f5f99b4217149a860a5ce475152d1b3f37524adb48be75db862276 | Sent | Saed | 9h 49m 15s | 129.62 g | Printing at 2027-01-01 21:00 -0600 |
2027-01-01 21:00 -0600 | `ARC-Simple-1-Base-Wrist-PETG-Steve.gcode` | 9014190171f93e33b34c36c840d2f4bb19024eca1938e77f9e284e4ab1ff9756 | Sliced | Steve | 10h 28m 9s | 135.81 g | - |
2027-01-01 21:00 -0600 | `ARC-Simple-1-Base-Wrist-PETG-Steve.gcode` | 9014190171f93e33b34c36c840d2f4bb19024eca1938e77f9e284e4ab1ff9756 | Sent | Steve | 10h 28m 9s | 135.81 g | Printing at 2027-01-01 21:00 -0600 |
2027-01-01 21:01 -0600 | `ARC-Simple-2-Forearm-Palm-Jaw-Centered-PLA-Kate.gcode` | d93ae73790a87e5c3f3e3c2dd0aa26a119b0abccead3688b0b9aa3a169743ef0 | Sliced | Kate | 12h 4m 28s | 157.68 g | - |
2027-01-01 21:01 -0600 | `ARC-Simple-2-Forearm-Palm-Jaw-Centered-PLA-Kate.gcode` | d93ae73790a87e5c3f3e3c2dd0aa26a119b0abccead3688b0b9aa3a169743ef0 | Sent | Kate | 12h 4m 28s | 157.68 g | Printing at 2027-01-01 21:01 -0600 |
<!-- end standalone fit jobs -->
