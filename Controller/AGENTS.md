# Commissioning

Read Controller/README.md. Keep USB isolated from motor power.
For an authorized USB-only Stage 4A flash use `uv run Controller/bench.py flash`
or `run` to continue monitoring. `watch`, `history` and successful installs
sync logs while stopped. Preserve `build/controller/results/` and the latest
20 onboard runs. Use only signed, verified cleanup through the bench tool.
Use GET /telemetry for a strictly read-only check. For a separately authorized wireless update of a stationary
OTA-capable bench, use `uv run Controller/bench.py ota` for Stage 4A or
`uv run Controller/bench.py ota --stage5` for joint positioning with M0 inhibited.
After a Stage 5 update confirm home is unset. Only the operator sets home
or starts a move.
Do not repeat the build, flash or idle checks separately.

## Code Review Rules

- Keep POWER_STAGE and METER_VERIFIED false and `constexpr Bench board = {};` in Git.
  Use the reviewed local profile only for the authorized device.
- Stages 4A and 5 use encoder feedback only. Preserve the 500 µs control timer,
  independent gate watchdog, voltage envelope and neutral PWM preload.
  Verify Stop, link loss, reset and receipt handling in affected tests.
  Neither has phase-current protection. Check the external protection separately.
- `python -m unittest tests.test_controller tests.test_bench` runs strict C++11
  host checks with g++ and bench tests. Run `python tests/stage4_dashboard.py`
  after dashboard edits. A successful idle check supplies no motion evidence.
