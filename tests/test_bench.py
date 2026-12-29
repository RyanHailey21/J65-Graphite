"""Exercise the Stage 4A handoff without a serial device or network."""
from contextlib import redirect_stdout
from io import StringIO
import json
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

    def test_stage5_frame_and_history(self):
        data = dict(bench.SERVO, locked=False, bus_upper_mv=12300, ceiling_uv=760000,
                    boot="b"*16, attempt=2, archived=True, inhibited=True,
                    command_uv=0, app_digest="c"*64, state="POSITIONED")
        conn = Mock()
        line = (json.dumps(data)+"\n").encode()
        conn.getresponse.return_value = Mock(status=200, read=Mock(return_value=line))
        self.assertEqual(bench.frame(conn, bench.SERVO), data)
        with self.assertRaises(ValueError):
            bench.frame(conn)
        self.assertEqual(bench.import_results([line]), (1, 1))

    def test_stage5_ota_receipt_requires_unhomed_idle(self):
        # Simulate the transition from Stage 4A. No key or board access.
        old = self.base / "old"
        old.mkdir()
        bench.save(old / "receipt.json", {"digest":"old", "profile":bench.PROFILE, "address":"0x10000"})
        bench.save(old / "network.json", {"hosts":["192.0.2.1"]})
        bench.save(self.archive / "build.json", dict(image=bench.sha(self.archive / "firmware.bin"),
                                                   digest="new", profile=bench.SERVO))
        idle = dict(bench.SERVO, locked=False, bus_upper_mv=12300, ceiling_uv=760000,
                    state="READY", attempt=1, inhibited=True, app_digest="new", command_uv=0, peak_command_uv=0,
                    elapsed_us=0, can_reset=False, request_mv=0, feedforward_mv=0,
                    assist_mv=0, peak_assist_mv=0, window_counts=[0]*6, homed=False,
                    excursion_deg=0, goal_deg=0, position_mdeg=0, reached_us=0, reference_mrpm=0)
        self.enterContext(patch.object(bench, "app_digest", return_value="new"))
        self.enterContext(patch.object(bench, "signing_key"))
        self.enterContext(patch.object(bench, "ota_packet", return_value=b"test"))
        http = self.enterContext(patch.object(bench.http.client, "HTTPConnection"))
        def run(homed):
            http.return_value.getresponse.side_effect = [
                Mock(status=200, read=Mock(return_value=b'{"next":1376256}')),
                Mock(status=200, read=Mock(return_value=b"Restarting")),
                Mock(status=200, read=Mock(return_value=json.dumps(dict(idle,homed=homed)))),
                Mock(status=200, read=Mock(return_value=b'{"address":1376256,"digest":"new"}'))]
            bench.wireless(self.archive, old)
        with self.assertRaisesRegex(ValueError, "unhomed"):
            run(True)
        self.assertFalse((self.base / "latest.json").exists())
        self.assertFalse((self.archive / "receipt.json").exists())
        http.return_value.reset_mock()
        http.return_value.getresponse.side_effect = [
            Mock(status=200, read=Mock(return_value=json.dumps(idle))),
            Mock(status=200, read=Mock(return_value=b'{"address":1376256,"digest":"new"}'))]
        bench.verify_ota(self.archive, old)
        self.assertTrue(all(c.args[0]=="GET" for c in http.return_value.request.call_args_list))
        self.assertEqual(bench.load(self.archive / "receipt.json")["profile"], bench.SERVO)
        self.assertEqual(bench.load(self.base / "latest.json")["archive"], self.archive.name)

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

    def test_read_only_reconnect_and_capture(self):
        def reply(ms, state, attempt=1):
            data = dict(ms=ms, stage=4, mode="4A", test="rotation", locked=False,
                        bus_upper_mv=12300, ceiling_uv=760000, duration_ms=14400, step_rpm=50, target_rpm=300, cruise_mhz=35000, ramp_ms=1500, startup_ms=1900, window_ms=1000,
                        alignment_mv=175, kp_mv_per_rpm=1, ki_mv_per_rpm_s=10, max_assist_mv=25,
                        ff_entry_uv_per_rpm=1600, ff_knee_rpm=25, ff_run_uv_per_rpm=2000,
                        approach_ms=400,
                        start_mode="single_tap",
                        control_period_us=500, watchdog_period_us=1000, command_uv=0, attempt=attempt, can_reset=False,
                        max_rise_mv_s=480,
                        high_speed_us=dict(total=1000, ceiling=50, recovery=300),
                        lease_ms=250, pwm_settle_us=80,
                        commutation="encoder_zero_velocity_voltage_pi", soft_start_us=200000, probe_deg=120, quadrature_rise_us=100000, pole_pairs=7,
                        phase_direction=0, request_mv=0, lead_mrad=0, max_loop_us=561,
                        parked_hold=True,
                        max_echo_us=155, skipped_echoes=2, beat_gap_us=193000, client_gap_ms=26, beat_lag_us=90000,
                        state=state, field="OK", travel=0, elapsed_us=0,
                        peak_command_uv=0, window_counts=[0]*6, stop_reason="", fault_stage="")
            return Mock(status=200, read=Mock(return_value=json.dumps(data)))

        with patch.object(bench.http.client, "HTTPConnection") as http:
            conn = http.return_value
            prior = json.loads(reply(1, "READY").read())
            prior["trip_ma"] = 1300
            prior.update(control_period_us=0, current_monitor="telemetry_only")
            conn.getresponse.return_value = Mock(status=200, read=Mock(return_value=json.dumps(prior)))
            with self.assertRaisesRegex(ValueError, "bench settings"):
                bench.frame(conn)
            legacy = dict(bench.PROFILE, trip_ma=1300, control_period_us=0, current_monitor="telemetry_only")
            self.assertEqual(bench.frame(conn, legacy)["state"], "READY")
            conn.getresponse.side_effect = [reply(5000, "WAIT_ENCODER"), OSError("power cycle"),
                                            reply(20, "READY"), reply(20, "READY"),
                                            reply(47, "RUNNING"), reply(5020, "INCONCLUSIVE")]
            bench.capture(self.archive, 2, idle=True)
            bench.capture(self.archive, 2)
            self.assertTrue(all(c.args == ("GET", "/telemetry") for c in conn.request.call_args_list))
            log, = self.archive.glob("*.jsonl")
            self.assertEqual([json.loads(row)["state"] for row in log.read_text().splitlines()],
                             ["READY", "RUNNING", "INCONCLUSIVE"])
            conn.getresponse.side_effect = [reply(100, "STALL"), reply(200, "STALL"),
                                            reply(300, "READY", 2), reply(400,"SUSTAINED", 2)]
            with patch.object(bench.time, "monotonic", side_effect=[0,0,.1,.2,.3,3]):
                bench.capture(self.archive, 2, follow=True)
            captures = [p for p in self.archive.glob("*.jsonl") if p!=log]
            self.assertCountEqual([[json.loads(line)["state"] for line in p.read_text().splitlines()]
                                   for p in captures], [["STALL"], ["READY","SUSTAINED"]])
            conn.getresponse.side_effect = [reply(5000, "RUNNING")]
            with self.assertRaisesRegex(ValueError, "idle check"):
                bench.capture(self.archive, 2, idle=True)
