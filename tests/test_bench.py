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
        self.stdout = self.enterContext(redirect_stdout(StringIO()))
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
        data = dict(bench.SERVO, locked=False, bus_upper_mv=12300, ceiling_uv=1360000,
                    boot="b"*16, attempt=2, archived=True, inhibited=True,
                    command_uv=0, app_digest="c"*64, state="POSITIONED")
        conn = Mock()
        line = (json.dumps(data)+"\n").encode()
        conn.getresponse.return_value = Mock(status=200, read=Mock(return_value=line))
        self.assertEqual(bench.frame(conn, bench.SERVO), data)
        with self.assertRaises(ValueError):
            bench.frame(conn)
        self.assertEqual(bench.import_results([line]), (1, 1))
        prior = dict(data, headroom_rpm=75)
        conn.getresponse.return_value.read.return_value = json.dumps(prior)
        with self.assertRaises(ValueError):
            bench.frame(conn, bench.SERVO)
        self.assertEqual(bench.frame(conn, dict(bench.SERVO, headroom_rpm=75)), prior)
        old = dict(bench.SERVO, target_rpm=300, accel_rpm_s=120, cruise_mhz=35000, max_rise_mv_s=240)
        for name in ("exit_mdeg", "headroom_rpm", "finish_mdeg", "finish_ms", "finish_rpm", "finish_mv"):
            stale = dict(data)
            stale.pop(name)
            conn.getresponse.return_value.read.return_value = json.dumps(stale)
            with self.assertRaises(ValueError):
                bench.frame(conn, bench.SERVO)
            old.pop(name)
        old.pop("ceiling_uv")
        prior = dict(data, **old, ceiling_uv=760000)
        conn.getresponse.return_value.read.return_value = json.dumps(prior)
        self.assertEqual(bench.frame(conn, old), prior)
        with self.assertRaises(ValueError):
            bench.frame(conn, bench.SERVO)
        conn.getresponse.return_value.read.return_value = json.dumps(dict(data, ceiling_uv=760000))
        with self.assertRaises(ValueError):
            bench.frame(conn, bench.SERVO)

    def test_stage5_ota_receipt_requires_unhomed_idle(self):
        # Simulate the transition from Stage 4A. No key or board access.
        old = self.base / "old"
        old.mkdir()
        bench.save(old / "receipt.json", {"digest":"old", "profile":bench.PROFILE, "address":"0x10000"})
        bench.save(old / "network.json", {"hosts":["192.0.2.1", "test.local"]})
        bench.save(self.archive / "build.json", dict(image=bench.sha(self.archive / "firmware.bin"),
                                                   digest="new", profile=bench.SERVO))
        idle = dict(bench.SERVO, locked=False, bus_upper_mv=12300, ceiling_uv=1360000,
                    state="READY", attempt=1, inhibited=True, app_digest="new", command_uv=0, peak_command_uv=0,
                    elapsed_us=0, can_reset=False, request_mv=0, feedforward_mv=0,
                    assist_mv=0, peak_assist_mv=0, window_counts=[0]*6, homed=False,
                    excursion_deg=0, goal_deg=0, position_mdeg=0, reached_us=0, reference_mrpm=0,
                    peak_reference_mrpm=0, peak_measured_mrpm=0, cycle_ms=14400)
        for usb in (False, True):
            snapshot = dict(idle, state="WAIT_ENCODER" if usb else "READY")
            bench.verify_idle(snapshot, bench.SERVO, usb=usb)
            for field, bad in (("peak_reference_mrpm",1),("peak_measured_mrpm",1),("cycle_ms",20000),
                               ("homed",True),("inhibited",False)):
                with self.subTest(field=field,usb=usb), self.assertRaises(ValueError):
                    bench.verify_idle(dict(snapshot,**{field:bad}), bench.SERVO, usb=usb)
            with self.assertRaises(ValueError):
                bench.verify_idle({k:v for k,v in snapshot.items() if k!="peak_measured_mrpm"},
                                  bench.SERVO, usb=usb)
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
            OSError("old IP"), Mock(status=200, read=Mock(return_value=b'{')), OSError("old IP"),
            Mock(status=200, read=Mock(return_value=json.dumps(idle))),
            Mock(status=200, read=Mock(return_value=b'{"address":1376256,"digest":"new"}'))]
        bench.verify_ota(self.archive, old)
        self.assertEqual(bench.addresses(self.archive), ["test.local", "192.0.2.1"])
        self.assertTrue(all(c.args[0]=="GET" for c in http.return_value.request.call_args_list))
        self.assertEqual(bench.load(self.archive / "receipt.json")["profile"], bench.SERVO)
        self.assertEqual(bench.load(self.base / "latest.json")["archive"], self.archive.name)

    def test_stage5_peak_report(self):
        bench.save(self.archive / "build.json", dict(profile=bench.SERVO))
        result = dict(bench.SERVO, state="POSITIONED", field="OK", travel=63, ms=15000, attempt=1,
                      bus_upper_mv=12300, ceiling_uv=1360000, locked=False, excursion_deg=90,
                      out_band_us=7000000, return_band_us=13816100, settle_retries=1,
                      reached_us=7800000, reached_mdeg=89800, position_mdeg=140, elapsed_us=14416100,
                      peak_reference_mrpm=600000, peak_measured_mrpm=594895, stop_reason="", fault_stage="",
                      client_gap_ms=25, beat_gap_us=30000, beat_lag_us=5000, max_echo_us=50, skipped_echoes=0)
        with patch.object(bench.http.client, "HTTPConnection") as http:
            http.return_value.getresponse.return_value = Mock(status=200,read=Mock(return_value=json.dumps(result)))
            bench.capture(self.archive, 2)
        self.assertIn("outbound 0.800s, return 0.600s, exits 1", self.stdout.getvalue())
        self.assertIn("Peak demand 600.0 rpm, peak measured 594.9 rpm", self.stdout.getvalue())

    def test_sync_only_retires_verified_older_records(self):
        import hashlib
        lines = [(json.dumps(dict(boot="f"*16 if i==1 else "a"*16, attempt=i, stage=5,
                  mode="5", app_digest="a"*64, history_seq=i, archived=True, inhibited=True,
                  command_uv=0))+"\n").encode() for i in range(1,23)]
        bench.save(self.archive/"receipt.json", dict(digest="new",address="0x10000"))
        verified = {}
        bench.import_results(reversed(lines),verified)
        oldest = bench.retirements(verified)
        self.assertEqual([p.read_bytes() for p in oldest],lines[:2])
        conn=Mock()
        conn.getresponse.return_value=Mock(status=200,read=Mock(return_value=json.dumps(
            dict(removed=2,history_count=20,history_free=1024000,history_total=1441792))))
        info=dict(digest="new",address=0x10000)
        with patch.object(bench,"ota_info",return_value=info), patch.object(bench,"signing_key"), \
                patch.object(bench,"signed_packet",return_value=b"signed") as sign:
            bench.prune(self.archive,conn,verified)
            packet=sign.call_args.args[3]
            expected=b"J65-PRUNE-1\n"+b"".join(p.stem[4:].encode()+hashlib.sha256(p.read_bytes()).digest()
                                             for p in oldest)
            self.assertEqual(packet,expected)
            self.assertEqual(sign.call_args.args[2],hashlib.sha256(expected).digest())
            self.assertEqual(conn.request.call_args.args[:3],("POST","/history/prune",b"signed"))
            info["digest"]="wrong"
            with self.assertRaisesRegex(ValueError,"Different controller"):
                bench.prune(self.archive,conn,verified)
            oldest[0].write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError,"Local copy changed"):
                bench.prune(self.archive,conn,verified)
            self.assertEqual(sign.call_count,1)
        with self.assertRaisesRegex(ValueError,"Conflicting"):
            bench.import_results(lines)
        with self.assertRaisesRegex(ValueError,"Truncated"):
            bench.import_results([lines[1].rstrip()])

    def test_legacy_receipt_order_and_incomplete_sync(self):
        verified={}
        for i in range(2):
            digest=str(i)*64
            boot=("f" if i==0 else "0")*16
            for n in range(1,12):
                verified[f"{boot}-{n}"]=(None,digest,boot,n,b"")
            folder=self.base/str(i)
            folder.mkdir()
            if i==1:
                with self.assertRaisesRegex(ValueError,"Missing legacy"):
                    bench.retirements(verified)
            bench.save(folder/"receipt.json",dict(digest=digest,flashed=f"2026-12-0{i+1}T12:00:00+00:00"))
        self.assertEqual(bench.retirements(verified),["f"*16+"-1","f"*16+"-2"])
        with patch.object(bench.http.client,"HTTPConnection") as http, patch.object(bench,"prune") as prune:
            response=Mock(status=200,getheader=Mock(return_value="22"))
            response.__iter__=Mock(return_value=iter([]))
            http.return_value.getresponse.return_value=response
            with self.assertRaisesRegex(ValueError,"Incomplete"):
                bench.history(self.archive)
            prune.assert_not_called()

    def test_sync_only_while_idle(self):
        with patch.object(bench,"history") as sync:
            s=dict(history_count=21,history_ready=True,command_uv=0,inhibited=True,state="HOLDING")
            for change in ({},{"state":"RUNNING"},{"state":"READY","homed":True},
                           {"state":"READY","inhibited":False},{"state":"READY","command_uv":15}):
                self.assertFalse(bench.sync_if_idle(self.archive,dict(s,**change)))
            sync.assert_not_called()
            self.assertTrue(bench.sync_if_idle(self.archive,dict(s,state="READY")))
            self.assertTrue(bench.sync_if_idle(self.archive,dict(s,state="POSITIONED",can_reset=True)))
            self.assertEqual(sync.call_count,2)

    def test_history_falls_back_on_connection_failure(self):
        with patch.object(bench.http.client, "HTTPConnection") as http:
            response=Mock(status=200,getheader=Mock(return_value=None))
            response.__iter__=Mock(return_value=iter([]))
            http.return_value.getresponse.side_effect=[OSError("offline"), response]
            bench.history(self.archive)
            self.assertEqual([c.args[0] for c in http.call_args_list], ["192.0.2.1","test.local"])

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
                        inhibited=True, feedforward_mv=0, assist_mv=0, peak_assist_mv=0,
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
