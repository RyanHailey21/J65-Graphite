# Graphite prototype 01

Started December 11, 2026. This run skips fit trials. The smooth P01 replaces
the fluted housing. All other meshes come from [Graphite](README.md).
This mixed-material prototype has no verified load rating.

## PLA at ERB 335

| Printer | Parts | Slicer time | PLA | Last observed | Checked (local UTC offset) |
| --- | --- | ---: | ---: | --- | --- |
| Kate | [P01 smooth housing](../variants/Smooth/P01.stl) <!-- job: J65-Graphite-P01-Smooth-PLA-Kate.gcode --> | 15h 01m | 167.72 g | Idle, verify outcome 100% | 2026-12-12 14:38 -0600 |
| Steve | [P04 cover](P04.stl) | 7h 13m | 92.94 g | Finished (operator report) | 2026-12-12 11:08 -0600 |
| Saed | [P03 sensor mount](P03.stl) + [P10 arm](P10.stl) | 2h 14m | 26.93 g | Finished (operator report) | 2026-12-12 11:08 -0600 |

Ender-3 S1 Pro, 0.4 mm nozzle, 0.28 mm layers, four walls and 15% gyroid.
The three plates total 287.59 g of PLA by slicer estimate.

Run `python tools/print_status.py` from the repo root on the lab network
with the printer CLI installed. This checks the latest sent filename per printer and the original Kate plate. Readings
are snapshots. A rounded 100% reading or idle printer does not confirm success.
Record collection, defects and reprints below.

## PETG on Steve

P02, P06 and P07 started together on December 12. Estimated 38.18 g and 3h 28m.
Prototype settings use 0.28 mm layers, three walls and 15% gyroid.

- [ ] [P02 motor cradle](P02.stl)
- [ ] [P06 magnet boss](P06.stl)
- [ ] [P07 eccentric](P07.stl)

## PLA bridge on Saed

- [ ] [P11 bridge](P11.stl) started December 12 at 12:17 PM Central for fit testing.

## Final PETG plate on Steve

P08 and P09 started together on December 12. Estimated 140.54 g and 11h 41m.
This plate supersedes the home slices. Use the Graphite parts for this prototype.

- [ ] [P08 cycloidal disc](P08.stl)
- [ ] [P09 output carrier](P09.stl)


## Print events

The project workflow records successful production slices and transfers here.
For other tools, call these hooks from the repo root after each successful step.
Use a shareable filename and printer nickname. Only the basename is recorded.

```sh
python tools/print_status.py sliced P08.gcode
python tools/print_status.py sent P08.gcode --printer Home
```

Events and refreshes automatically commit and push this file alone on
synchronized main with a GitHub no-reply email. Existing edits to this file
stay local. Use `--local` before the subcommand to skip Git. If a push fails,
retry through Git without resending the job. Sent means the transfer succeeded.
The printer readings above are separate, on-demand snapshots.

| Local time | File | Revision | Event | Printer | Estimate | Filament | Last observed |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-12 11:10 -0600 | `J65-Graphite-P02-P06-P07-PETG-Steve.gcode` | f6810d3ceeb7 | Sliced | - | 3h 28m 14s | 38.18 g | - |
| 2026-12-12 11:11 -0600 | `J65-Graphite-P02-P06-P07-PETG-Steve.gcode` | f6810d3ceeb7 | Sent | Steve | 3h 28m 14s | 38.18 g | - |
| 2026-12-12 11:17 -0600 | `K1SE-P08-PETG.gcode` | ccb9478c7c51 | Sliced | K1 SE | 2h 20m 58s | 88.05 g | - |
| 2026-12-12 11:17 -0600 | `K2-P09-P11-PETG.gcode` | f5119a61d0d9 | Sliced | K2 | 2h 43m 14s | 86.62 g | - |
| 2026-12-12 12:17 -0600 | `J65-Graphite-P11-PLA-Saed.gcode` | b1bbdc0855ce | Sliced | Saed | 2h 49m 14s | 33.35 g | - |
| 2026-12-12 12:17 -0600 | `J65-Graphite-P11-PLA-Saed.gcode` | b1bbdc0855ce | Sent | Saed | 2h 49m 14s | 33.35 g | Printing 79% at 2026-12-12 14:38 -0600 |
| 2026-12-12 12:17 -0600 | `K2-P09-PETG.gcode` | 187e8ded7a8b | Sliced | K2 | 1h 52m 11s | 53.16 g | - |
| 2026-12-12 14:33 -0600 | `J65-Graphite-P08-P09-PETG-Steve.gcode` | 809f31738120 | Sliced | - | 11h 40m 35s | 140.54 g | - |
| 2026-12-12 14:34 -0600 | `J65-Graphite-P08-P09-PETG-Steve.gcode` | 809f31738120 | Sent | Steve | 11h 40m 35s | 140.54 g | Printing 0% at 2026-12-12 14:38 -0600 |
| 2026-12-12 19:14 -0600 | `Feather-K2-1-PETG-P06-P07-P08.gcode` | d642a7f7002b | Sliced | - | 1h 30m 0s | 38.69 g | - |
| 2026-12-12 19:14 -0600 | `Feather-K2-2-PETG-P03-P09-P11.gcode` | 3618bf921404 | Sliced | - | 1h 54m 56s | 38.68 g | - |
| 2026-12-12 19:14 -0600 | `Feather-K1SE-1-PLA-P01-P10.gcode` | 8dd17f588fa8 | Sliced | - | 1h 45m 0s | 49.49 g | - |
| 2026-12-12 19:14 -0600 | `Feather-K1SE-2-PLA-P02-P04.gcode` | 8e5acfb8a591 | Sliced | - | 1h 45m 3s | 42.28 g | - |
| 2026-12-12 19:16 -0600 | `Feather-K2-1-PETG-P06-P07-P08.gcode` | d642a7f7002b | Sent | K2 | 1h 30m 0s | 38.69 g | Finished, bed cleared (operator report) |
| 2026-12-12 19:16 -0600 | `Feather-K1SE-1-PLA-P01-P10.gcode` | 8dd17f588fa8 | Sent | K1 SE | 1h 45m 0s | 49.49 g | Stopped at 1% (operator report and printer reading) |
| 2026-12-12 19:32 -0600 | `Feather-K1SE-1-PLA-PEO-P01-P10.gcode` | f425c5394ce8 | Sliced | - | 1h 56m 9s | 50.10 g | - |
| 2026-12-12 19:32 -0600 | `Feather-K1SE-2-PLA-PEO-P02-P04.gcode` | aa839495bd51 | Sliced | - | 1h 55m 20s | 42.51 g | - |
| 2026-12-12 19:33 -0600 | `Feather-K1SE-1-PLA-PEO-P01-P10.gcode` | f425c5394ce8 | Sent | K1 SE | 1h 56m 9s | 50.10 g | Stopped after 81 s |
| 2026-12-12 19:48 -06:00 | `Feather-K1SE-1-PLA-PEO-P01-P10.gcode` | f425c5394ce8 | Restarted | K1 SE | 1h 56m 9s | 50.10 g | Finished 100%, bed cleared (operator report) |
| 2026-12-12 21:00 -0600 | `Feather-K2-2-PETG-P03-P09-P11.gcode` | 3618bf921404 | Sent | K2 | 1h 54m 56s | 38.68 g | Finished (operator report, Dec 13) |
| 2026-12-12 22:05 -0600 | `Feather-K1SE-2-PLA-PEO-P02-P04.gcode` | aa839495bd51 | Sent | K1 SE | 1h 55m 20s | 42.51 g | Finished (operator report, Dec 13) |
<!-- end print events -->

## Inspection log

- Dec 13, Ultra65 Feather. Operator confirmed all four home plates finished successfully. All ten parts printed. Assembly and load testing remain unverified.

- Dec 12, Ultra65 Feather. The first K1 SE attempt showed patchy adhesion and separated lines. The PEO retry stopped with little extrusion. The operator found broken PLA in the PTFE tube. When the break occurred is unknown.

- Dec 12, morning. Operator confirmed P04, P03 and P10 finished. Fit and inspection pending.
- P01 showed wavy lines near the bottom during printing. Check base flatness, wall alignment and pin seats after cooling.
