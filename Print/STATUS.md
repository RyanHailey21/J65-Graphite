# Graphite prototype 01

Started December 11, 2026. This run skips fit trials. The smooth P01 replaces
the fluted housing. All other meshes come from [Graphite](README.md).
This mixed-material prototype has no verified load rating.

## PLA at ERB 335

| Printer | Parts | Slicer time | PLA | Last observed | Checked (local UTC offset) |
| --- | --- | ---: | ---: | --- | --- |
| Kate | [P01 smooth housing](../variants/Smooth/P01.stl) | 15h 01m | 167.72 g | Printing 0% | 2026-12-11 23:00 -0600 |
| Steve | [P04 cover](P04.stl) | 7h 13m | 92.94 g | Printing 0% | 2026-12-11 23:00 -0600 |
| Saed | [P03 sensor mount](P03.stl) + [P10 arm](P10.stl) | 2h 14m | 26.93 g | Printing 4% | 2026-12-11 23:00 -0600 |

Ender-3 S1 Pro, 0.4 mm nozzle, 0.28 mm layers, four walls and 15% gyroid.
The three plates total 287.59 g of PLA by slicer estimate.

Run `python tools/print_status.py` from the repo root on the lab network
with the printer CLI installed. This refreshes matching jobs only. Readings
are snapshots. A rounded 100% reading or idle printer does not confirm success.
Record collection, defects and reprints below.

## PETG at home

- [ ] [P02 motor cradle](P02.stl)
- [ ] [P06 magnet boss](P06.stl)
- [ ] [P07 eccentric](P07.stl)
- [ ] [P08 cycloidal disc](P08.stl)
- [ ] [P09 output carrier](P09.stl)
- [ ] [P11 bridge](P11.stl)

## Print events

The project workflow records successful production slices and transfers here.
For other tools, call these hooks from the repo root after each successful step.
Use a shareable filename and printer nickname. Only the basename is recorded.

```sh
python tools/print_status.py sliced P08.gcode
python tools/print_status.py sent P08.gcode --printer Home
```

These commands update this file locally. Sent means the transfer succeeded.
The printer readings above are separate, on-demand snapshots.

| Local time | File | Revision | Event | Printer | Estimate | Filament |
| --- | --- | --- | --- | --- | --- | --- |
<!-- end print events -->

## Inspection log

No parts collected or inspected yet.
