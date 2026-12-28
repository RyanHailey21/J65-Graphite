# Commissioning

Read Controller/README.md. Keep USB isolated from motor power.
For an authorized USB-only Stage 4A flash use `uv run Controller/bench.py flash`
or `run` to continue into read-only monitoring. Use `watch` for read-only
telemetry. For a separately authorized wireless update of a stationary
OTA-capable Stage 4A, use `uv run Controller/bench.py ota` with M0 inhibited.
Do not repeat the build, flash or idle checks separately.

## Code Review Rules

- Keep POWER_STAGE and METER_VERIFIED false and `constexpr Bench board = {};` in Git.
  Use the reviewed local profile only for the authorized device.
- Keep raw current shutdown independent of feedback, filtering and the network.
  Confirm shutdown, fresh holds, reset and receipt handling in affected tests.
- `python -m unittest tests.test_controller tests.test_bench` runs strict C++11
  host checks with g++ and bench tests. Run `python tests/stage4_dashboard.py`
  after dashboard edits. A successful idle check supplies no motion evidence.
