"""Exercise the Stage 4A handoff without a serial device or network."""
from contextlib import redirect_stdout
from io import StringIO
import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from Controller import bench


class BenchTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.archive = self.base / "attempt"
        self.archive.mkdir()
        self.enterContext(patch.object(bench, "BASE", self.base))
        self.enterContext(patch.object(bench.time, "sleep"))
        self.enterContext(redirect_stdout(StringIO()))
        self.mac = b"MAC: 02:00:00:00:00:01"
        (self.base / "upload.log").write_bytes(self.mac)
        image = self.archive / "firmware.bin"
        image.write_bytes(b"fixture")
        bench.save(self.archive / "build.json",
                   dict(port="test", image=bench.sha(image), address="0x10000"))
        self.idle = bench.IDLE + b"\r\nNET CLIENT http://192.0.2.1/ http://test.local/\r\n"
        (self.archive / "idle.txt").write_bytes(self.idle)

    def test_history_preserves_reboot_and_attempt_boundaries(self):
        def row(boot, attempt, state):
            return (json.dumps(dict(boot=boot*16, attempt=attempt, state=state,
                   stage=4, mode="4A", archived=True, inhibited=True, command_uv=0,
                   app_digest="a"*64))+"\n").encode()
        lines = [row("a", 1, "SUSTAINED"), row("a", 2, "BIAS"), row("b", 1, "STOPPED")]
        self.assertEqual(bench.import_results(lines), (3, 3))
        self.assertEqual(bench.import_results(lines), (0, 3))
        with self.assertRaises(ValueError):
            bench.import_results([row("a", 1, "CURRENT_LIMIT")])
        with self.assertRaises(ValueError):
            bench.import_results([row("/", 4, "STOPPED")])
        self.assertCountEqual([p.read_bytes() for p in (self.base/"results").glob("*.jsonl")], lines)

    def test_wrong_device_or_changed_image_never_written(self):
        with patch.object(bench, "command", return_value=self.mac[:-1] + b"2") as cmd:
            with self.assertRaisesRegex(ValueError, "Different ESP32"):
                bench.upload(self.archive, self.base)
            (self.archive / "firmware.bin").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "Image changed"):
                bench.upload(self.archive, self.base)
            self.assertEqual(cmd.call_count, 1)
            self.assertEqual(cmd.call_args.args[0][-1], "read-mac")

    def test_unverified_write_has_no_receipt_or_retry(self):
        with patch.object(bench, "command", return_value=self.mac) as cmd:
            with self.assertRaisesRegex(ValueError, "unverified"):
                bench.upload(self.archive, self.base)
            self.assertEqual(cmd.call_count, 2)
            self.assertEqual(cmd.call_args.args[0][-3:-1], ["write-flash", "0x10000"])
            self.assertFalse((self.archive / "receipt.json").exists())

        self.assertFalse((self.base / "latest.json").exists())
        self.assertTrue((self.base / "pending-usb.json").exists())

    def test_failed_usb_preserves_last_verified_slot_then_recovers(self):
        old = self.base / "previous"
        old.mkdir()
        latest = self.base / "latest.json"
        bench.save(latest, {"archive": old.name})
        bench.save(old / "receipt.json", {"address": "0x150000"})
        with patch.object(bench, "command", side_effect=[self.mac, TimeoutError()]):
            with self.assertRaises(TimeoutError):
                bench.upload(self.archive, self.base)
        self.assertEqual(bench.load(latest)["archive"], old.name)
        with patch.object(bench, "command", return_value=self.mac+b"\nHash of data verified") as cmd:
            bench.upload(self.archive, self.base)
        self.assertEqual(cmd.call_args.args[0][-2], "0x150000")
        self.assertFalse((self.base / "pending-usb.json").exists())
        self.assertEqual(bench.load(latest)["archive"], self.archive.name)

    def test_idle_commands_only(self):
        port = Mock(in_waiting=100)
        port.read.return_value = self.idle
        bench.usb_idle(port, self.archive)
        self.assertEqual(port.write.call_count, 3)
        self.assertTrue(all(c.args == (b"STATUS\nNET\n",) for c in port.write.call_args_list))
        port.read.return_value = self.idle * 3 + b"DRIVING=1"
        with self.assertRaisesRegex(ValueError, "active output"):
            bench.usb_idle(port, self.archive)

    def test_wireless_checks_before_sending(self):
        old = dict(digest="11"*32, address="0x10000")
        info = dict(digest=old["digest"], nonce="00"*16, address=65536, next=0x150000, size=0x140000)
        for changes, error in [({"address":0x150000}, "running"), ({"digest":"wrong"}, "running"),
                               ({"next":65536}, "slot"), ({"size":1}, "oversized"), ({}, "SHA-256")]:
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError,error):
                bench.ota_packet(b"invalid image",dict(info,**changes),old,None)

    def test_phase_summary_uses_measured_sign_and_skips_partial_arcs(self):
        s = dict(startup_ms=1500, sweep_log=[])
        for n in range(31):
            angle = n*math.tau/30
            s["sweep_log"].append([1500000+n*50000,100000,0,0,0,0,
                                   round(100*math.cos(angle)),
                                   round(-80*math.cos(angle-math.tau/3)),round(angle*1000)])
        self.assertIn("GPIO39 closest to +A", bench.phase_summary(s))
        self.assertIn("GPIO36 closest to -B", bench.phase_summary(s))
        s["sweep_log"] = s["sweep_log"][:15]
        self.assertEqual(bench.phase_summary(s), "")

    def test_read_only_reconnect_and_capture(self):
        def reply(ms, state, attempt=1):
            data = dict(ms=ms, stage=4, mode="4A", test="rotation", locked=False,
                        bus_upper_mv=12300, ceiling_uv=360000, trip_ma=1200, duration_ms=7500, target_rpm=50, cruise_mhz=5833, ramp_ms=1500, startup_ms=1500, window_ms=1000,
                        target_clarke_ma=470, control_period_us=0, watchdog_period_us=1000, raw_backoff_ma=800, feedback_ma=0, command_uv=0, attempt=attempt, can_reset=False,
                        fast_start_ma=900, fast_full_ma=1000, max_decay_mv_s=9600,
                        adc_first_gpio=36, adc_rise_pct=[70, 76], lease_ms=250, pwm_settle_us=80,
                        commutation="encoder_cruise", soft_start_us=200000, phase_direction=0, phase_error_mrad=0, bias_excursions=0,
                        hold_pwm_sync=True, parked_hold=True,
                        max_echo_us=155, skipped_echoes=2, beat_gap_us=193000, client_gap_ms=26, beat_lag_us=90000,
                        state=state, field="OK", travel=0, peak_sum_ma=0, elapsed_us=0,
                        peak_command_uv=0, window_counts=[0]*6, stop_reason="", fault_stage="")
            return Mock(status=200, read=Mock(return_value=json.dumps(data)))

        with patch.object(bench.http.client, "HTTPConnection") as http:
            conn = http.return_value
            conn.getresponse.side_effect = [reply(5000, "WAIT_ENCODER"), OSError("power cycle"),
                                            reply(20, "READY"), reply(20, "READY"),
                                            reply(47, "RUNNING"), reply(5020, "INCONCLUSIVE")]
            bench.capture(self.archive, 2, idle=True)
            bench.capture(self.archive, 2)
            self.assertTrue(all(c.args == ("GET", "/telemetry") for c in conn.request.call_args_list))
            log, = self.archive.glob("*.jsonl")
            self.assertEqual([json.loads(row)["state"] for row in log.read_text().splitlines()],
                             ["READY", "RUNNING", "INCONCLUSIVE"])
            conn.getresponse.side_effect = [reply(100, "CURRENT_LIMIT"), reply(200, "CURRENT_LIMIT"),
                                            reply(300, "READY", 2), reply(400,"SUSTAINED", 2)]
            with patch.object(bench.time, "monotonic", side_effect=[0,0,.1,.2,.3,3]):
                bench.capture(self.archive, 2, follow=True)
            captures = [p for p in self.archive.glob("*.jsonl") if p!=log]
            self.assertCountEqual([[json.loads(line)["state"] for line in p.read_text().splitlines()]
                                   for p in captures], [["CURRENT_LIMIT"], ["READY","SUSTAINED"]])
            conn.getresponse.side_effect = [reply(5000, "RUNNING")]
            with self.assertRaisesRegex(ValueError, "idle check"):
                bench.capture(self.archive, 2, idle=True)
