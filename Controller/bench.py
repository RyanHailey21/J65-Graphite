# /// script
# requires-python = ">=3.11"
# dependencies = ["pyserial>=3.5", "cryptography>=43"]
# ///
"""Stage 4A and 5 bench. Use flash/run on USB alone, ota on stationary M0. Motion is manual."""
import argparse
from datetime import datetime, timezone
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from tools.build_storage import platformio

BASE = HERE.parent / "build/controller"
WORK = BASE / "stage4a-bench-current"
KEY = Path.home() / ".j65" / "stage4a-ota.pem"
EXPECTED_MV = 760  # Independently checked against the build and live telemetry.
PROFILE = dict(duration_ms=14400, startup_ms=1900, ramp_ms=1500, step_rpm=50, target_rpm=300, cruise_mhz=35000, window_ms=1000,
               approach_ms=400, kp_mv_per_rpm=1, ki_mv_per_rpm_s=10, max_assist_mv=25,
               ff_entry_uv_per_rpm=1600, ff_knee_rpm=25, ff_run_uv_per_rpm=2000,
               control_period_us=500, watchdog_period_us=1000,
               max_rise_mv_s=480,
               lease_ms=250, pwm_settle_us=80,
               commutation="encoder_zero_velocity_voltage_pi", soft_start_us=200000, probe_deg=120, quadrature_rise_us=100000, pole_pairs=7,
               alignment_mv=175, start_mode="single_tap",
               parked_hold=True)
SERVO = dict(PROFILE, stage=5, mode="5", test="position", ratio=60,
             target_rpm=600, accel_rpm_s=480, long_deg=90, long_duration_ms=20000, settle_ms=400, tolerance_mdeg=300,
             ramp_ms=0, step_rpm=0, window_ms=0, cruise_mhz=70000, max_assist_mv=0,
             max_rise_mv_s=960, ceiling_uv=1360000, exit_mdeg=400, headroom_rpm=150,
             finish_mdeg=140, finish_ms=200, finish_rpm=12, finish_mv=175)
IDLE = b"M0 INHIBITED | WAIT_ENCODER | EN_CMD=0 | DRIVING=0 | CTRL=0"
LIVE = {"CHECKING", "WAIT_ENCODER", "WAIT_FRESH", "RECHECKING",
        "READY", "HOLDING", "RUNNING"}


def now():
    return datetime.now(timezone.utc).isoformat()


def save(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf8")
    tmp.replace(path)


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def app_digest(data):
    # ESP-IDF returns the verified digest appended to the application.
    if len(data)<256 or data[0]!=0xe9 or data[23]!=1 or hashlib.sha256(data[:-32]).digest()!=data[-32:]:
        raise ValueError("Expected ESP32 app with appended SHA-256")
    return data[-32:].hex()


def mac(log):
    match = re.search(rb"\bMAC:\s*([a-f0-9:]{17})\b", log, re.I)
    if not match:
        raise ValueError("Missing ESP32 identity")
    return match[1].lower()


def command(args, log, timeout=45, **kwargs):
    with log.open("wb") as out:
        result = subprocess.run(args, stdout=out, stderr=subprocess.STDOUT,
                                timeout=timeout, **kwargs)
    if result.returncode:
        raise RuntimeError(f"{Path(args[0]).name} failed. See {log}")
    return log.read_bytes()


def signing_key(*, create=False):
    from cryptography.hazmat.primitives import serialization as ser
    from cryptography.hazmat.primitives.asymmetric import ec
    if create and not KEY.exists():
        KEY.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        data = ec.generate_private_key(ec.SECP256R1()).private_bytes(
            ser.Encoding.PEM, ser.PrivateFormat.PKCS8, ser.NoEncryption())
        with os.fdopen(os.open(KEY, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_BINARY', 0), 0o600), "wb") as fp:
            fp.write(data)
    key = ser.load_pem_private_key(KEY.read_bytes(), password=None)
    if not isinstance(key, ec.EllipticCurvePrivateKey) or not isinstance(key.curve, ec.SECP256R1):
        raise ValueError("Expected a P-256 OTA signing key")
    return key


def public_key(key):
    from cryptography.hazmat.primitives import serialization as ser
    return key.public_key().public_bytes(ser.Encoding.DER, ser.PublicFormat.SubjectPublicKeyInfo)


def stage_header(source, approved):
    # Only reuse the three reviewed declarations from the local flashed snapshot.
    for key, default in [("POWER_STAGE", "false"), ("METER_VERIFIED", "false"),
                         ("board", "{}")]:
        prefix = "constexpr Bench board = " if key == "board" else f"constexpr bool {key}="
        locked = prefix + default + ";"
        lines = [line for line in approved.splitlines() if line.startswith(prefix)]
        if len(lines) != 1 or source.splitlines().count(locked) != 1:
            raise ValueError(f"Review Stage4.h declaration for {key}")
        source = source.replace(locked, lines[0])
    public = ",".join(map(str, public_key(signing_key(create=True))))
    return source + f"""
#define J65_BENCH_OTA 1
constexpr unsigned char OTA_PUBLIC_KEY[] = {{{public}}};
static_assert(stage4::authorized && stage4::board.busUpperMv==12300 &&
              stage4::END_US=={PROFILE['duration_ms']}000 && stage4::CRUISE_MHZ=={PROFILE['cruise_mhz']} &&
              stage4::MOTOR_RPM=={PROFILE['target_rpm']} && stage4::ASSUMED_POLE_PAIRS=={PROFILE['pole_pairs']} &&
              stage4::START_US=={PROFILE['startup_ms']}000 && stage4::APPROACH_US=={PROFILE['approach_ms']}000 &&
              stage4::RAMP_US=={PROFILE['ramp_ms']}000 && stage4::TRAVEL_COUNTS==34*4096 &&
              stage4::Bench::baseMv==360 && stage4::STEP_RPM=={PROFILE['step_rpm']} && stage4::LOOP_US==1000 &&
              stage4::LEASE_MS=={PROFILE['lease_ms']} && stage4::CLIENT_GAP_MS==150 &&
              stage4::PWM_HZ==25000 && stage4::PWM_SETTLE_US=={PROFILE['pwm_settle_us']} &&
              stage4::SOFT_START_US=={PROFILE['soft_start_us']} &&
              stage4::RotorPhase::probeDeg=={PROFILE['probe_deg']} &&
              stage4::RotorPhase::riseUs=={PROFILE['quadrature_rise_us']} &&
              stage4::VelocityLoop::kpMvPerRpm=={PROFILE['kp_mv_per_rpm']} &&
              stage4::VelocityLoop::kiMvPerRpmS=={PROFILE['ki_mv_per_rpm_s']} &&
              stage4::VelocityLoop::ffEntryUvPerRpm=={PROFILE['ff_entry_uv_per_rpm']} &&
              stage4::VelocityLoop::ffKneeRpm=={PROFILE['ff_knee_rpm']} &&
              stage4::VelocityLoop::ffRunUvPerRpm=={PROFILE['ff_run_uv_per_rpm']} &&
              stage4::VelocityLoop::maxAssistMv=={PROFILE['max_assist_mv']} &&
              stage4::ALIGNMENT_MV=={PROFILE['alignment_mv']} &&
              stage4::Bench::kneeMv=={EXPECTED_MV} &&
              stage4::board.ceiling()==(stage5::enabled ? {SERVO['ceiling_uv']//1000} : {EXPECTED_MV})/1000.f &&
              stage4::WATCHDOG_PERIOD_US==1000 &&
              stage4::VoltageControl::maxRiseMvS=={PROFILE['max_rise_mv_s']} &&
              stage4::SLEW_V_PER_S==.240f &&
              stage4::CONTROL_PERIOD_US=={PROFILE['control_period_us']},
              "Recheck the Stage 4A bench profile");
"""


def build(config, reference, receipt, *, offline=False, servo=False):
    approved = reference / "src/Stage4.h"
    if sha(approved) != receipt["source"]["Stage4.h"] or sha(reference / "firmware.bin") != receipt["image"]:
        raise ValueError("Reference does not match the approved flash receipt")
    env_name = "stage5" if servo else "stage4"
    ceiling_mv = SERVO['ceiling_uv']//1000 if servo else EXPECTED_MV
    print(f"Motor-capable {env_name} (12.30 V, direct voltage PI, {ceiling_mv} mV cap, encoder only)", flush=True)
    src = WORK / "src"
    src.mkdir(parents=True, exist_ok=True)
    files = [HERE / "platformio.ini", *(HERE / "src").glob("*.h"), HERE / "src/stage4.cpp"]
    targets = [WORK / path.relative_to(HERE) for path in files]
    if set(src.iterdir()).difference(targets):
        raise ValueError(f"Unexpected stale files in {src}")
    for path, target in zip(files, targets):
        if path.name == "Stage4.h":
            text = stage_header(path.read_text(encoding="utf8"), approved.read_text(encoding="utf8"))
            if servo:
                text += f"""
static_assert(stage5::enabled && RATIO=={SERVO['ratio']} &&
              stage5::Servo::maxRpm=={SERVO['target_rpm']} &&
              stage4::VoltageControl::servoRiseMvS=={SERVO['max_rise_mv_s']} &&
              stage5::Servo::maxRpm*stage4::ASSUMED_POLE_PAIRS*1000/60=={SERVO['cruise_mhz']} &&
              stage5::Servo::accelRpmS=={SERVO['accel_rpm_s']} &&
              stage5::Servo::longDegrees=={SERVO['long_deg']} &&
              stage5::Servo::longUs=={SERVO['long_duration_ms']}000 &&
              stage5::Servo::finishMdeg=={SERVO['finish_mdeg']} &&
              stage5::Servo::finishMs=={SERVO['finish_ms']} &&
              stage5::Servo::finishRpm=={SERVO['finish_rpm']} &&
              stage5::Servo::finishMv=={SERVO['finish_mv']} &&
              stage5::Servo::settleMs=={SERVO['settle_ms']} &&
              stage5::Servo::exitMdeg=={SERVO['exit_mdeg']} &&
              stage5::Servo::headroomRpm=={SERVO['headroom_rpm']} &&
              stage5::Servo::toleranceMdeg=={SERVO['tolerance_mdeg']}, "Check servo profile");
"""
            data = text.replace("\n", os.linesep).encode("utf8")
        else:
            data = path.read_bytes()
        if not target.is_file() or target.read_bytes() != data:
            target.write_bytes(data)
    hashes = {p.name: sha(p) for p in targets}
    cache = BASE / config.get("cache", "stage4a-bench-current/.pio")
    env = dict(os.environ, PLATFORMIO_BUILD_DIR=str(cache / "build"),
               PLATFORMIO_LIBDEPS_DIR=str(cache / "libdeps"))
    command([platformio(), "run", "-d", WORK, "-e", env_name, "-j", "8"],
            WORK / "build.log", timeout=600, env=env)
    image = cache / "build" / env_name / "firmware.bin"
    data = image.read_bytes()
    markers = ((b"J65 STAGE 5 | M0 JOINT SERVO", b"Set home here", b"POSITIONED", b"JOINT_LIMIT")
               if servo else (b"J65 STAGE 4A | M0 VOLTAGE | VELOCITY PI", b"Start test", b"SUSTAINED"))
    if not all(marker in data for marker in (*markers,
                                             b"window_counts", b"max_loop_us", b"alignment_mv", b"pwm_lead_us",
                                             b"/history.jsonl", b"encoder_zero_velocity_voltage_pi", b"zero_mrad", b"request_mv", b"Reset test", b"X-Attempt", b"can_reset",
                                             b"/firmware", b"cruise_mhz", public_key(signing_key()))):
        raise ValueError(f"Unexpected {env_name} image")
    if offline:
        print(f"Built {sha(image)[:12]} at {image}")
        return
    archive = BASE / (("stage5-" if servo else "stage4a-") + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    archive.mkdir()
    shutil.copytree(src, archive / "src")
    for path in [WORK / "platformio.ini", WORK / "build.log", image]:
        shutil.copyfile(path, archive / path.name)
    if any(sha(archive / path.relative_to(WORK)) != hashes[path.name] for path in targets):
        raise ValueError("Staged files changed during compilation")
    meta = dict(created=now(), image=sha(image), source=hashes, address="0x10000",
                reference=reference.name, equipment=receipt["equipment"], port=receipt["port"],
                ceiling_uv=ceiling_mv*1000,
                profile=SERVO if servo else PROFILE, digest=app_digest(data))
    save(archive / "build.json", meta)
    print(f"Built {meta['image'][:12]} in {archive.relative_to(HERE.parent)}", flush=True)
    return archive


def upload(archive, reference):
    meta = load(archive / "build.json")
    image = archive / "firmware.bin"
    if sha(image) != meta["image"]:
        raise ValueError("Image changed after compilation")
    expected = mac((reference / "upload.log").read_bytes())
    binary = "esptool.exe" if os.name == "nt" else "esptool"
    tool = Path.home() / ".platformio/packages/tool-esptool" / binary
    args = [tool if tool.is_file() else binary, "--chip", "esp32", "--port", meta["port"]]
    if mac(command([*args, "read-mac"], archive / "identity.log")) != expected:
        raise ValueError("Different ESP32. No write attempted")
    # OTA can select slot 1. A subsequent USB installation must follow the
    # commissioned slot, leaving the partition table, otadata and NVS alone.
    latest = BASE / "latest.json"
    if latest.exists():
        prior = load(BASE / load(latest)["archive"] / "receipt.json")
        meta["address"] = prior.get("address", "0x10000")
        if meta["address"] not in ("0x10000", "0x150000"):
            raise ValueError("Unexpected application slot")
        save(archive / "build.json", meta)
    print(f"Matched {meta['port']}. Writing application only.", flush=True)
    pending = BASE / "pending-usb.json"
    save(pending, {"archive": archive.name})
    result = command([*args, "--baud", "460800", "write-flash", meta["address"], image],
                     archive / "upload.log", timeout=120)
    if b"Hash of data verified" not in result or mac(result) != expected:
        raise ValueError("Upload unverified. Check upload.log before retrying")
    save(archive / "receipt.json", dict(meta, flashed=now(), scope="USB only, flash and idle",
                                        verification="esptool verified application hash"))
    save(latest, {"archive": archive.name})
    pending.unlink()
    print("Flash verified. Checking inhibited idle.", flush=True)


def addresses(archive):
    if (archive / "network.json").exists():
        return load(archive / "network.json")["hosts"]
    log = (archive / "idle.txt").read_bytes()
    hosts = re.findall(rb"NET CLIENT http://([\d.]+)/(?: http://([\w.-]+\.local)/)?", log)
    if not hosts:
        raise ValueError("No LAN address reported")
    return [host.decode("ascii") for host in hosts[-1] if host]


def usb_idle(port, archive):
    deadline = time.monotonic() + 20
    buf = bytearray()
    with (archive / "idle.txt").open("wb") as log:
        while time.monotonic() < deadline:
            port.write(b"STATUS\nNET\n")
            time.sleep(.4)
            chunk = port.read(port.in_waiting or 1)
            log.write(chunk)
            buf.extend(chunk)
            if re.search(rb"(?:EN_CMD|DRIVING|CTRL)=1", buf):
                raise ValueError("Unexpected active output on USB")
            if buf.splitlines().count(IDLE) >= 3 and re.search(rb"NET CLIENT http://[\d.]+/", buf):
                return
    raise TimeoutError("Flash written. USB idle or LAN address missing. See idle.txt")


def frame(conn, profile=PROFILE):
    conn.request("GET", "/telemetry", headers={"Cache-Control": "no-cache"})
    response = conn.getresponse()
    body = response.read()
    if response.status != 200:
        raise OSError(f"HTTP {response.status}")
    s = json.loads(body)
    required = dict(bus_upper_mv=12300,
                    ceiling_uv=(EXPECTED_MV if "step_rpm" in profile else 360)*1000)
    required.update(profile)
    if profile.get("stage") != 5:
        required.update(stage=4, mode="4A", test="rotation")
    if s.get("trip_ma") != required.get("trip_ma") or s.get("locked") is not False or any(
            s.get(k) != v for k, v in required.items()):
        raise ValueError("Unexpected controller or bench settings")
    return s


def verify_idle(s, profile, *, usb=False):
    states = ("WAIT_ENCODER",) if usb else ("WAIT_ENCODER", "READY")
    if (s["state"] not in states or s["inhibited"] is not True or s["attempt"] != 1
            or s["can_reset"] or s["elapsed_us"] or s["command_uv"] or s["peak_command_uv"]
            or s["request_mv"] or s["feedforward_mv"] or s["assist_mv"] or s["peak_assist_mv"]
            or s["window_counts"] != [0]*6):
        raise ValueError("M0 idle check failed")
    if s["stage"] == 5:
        if (s["homed"] is not False or s["excursion_deg"] or s["goal_deg"]
                or s["position_mdeg"] or s["reached_us"] or s["reference_mrpm"]):
            raise ValueError("Stage 5 did not start unhomed and idle")
        # The original 120 rpm image predates peak telemetry and long moves.
        if "long_deg" in profile and (s.get("cycle_ms") != profile["duration_ms"]
                or s.get("peak_reference_mrpm") != 0 or s.get("peak_measured_mrpm") != 0):
            raise ValueError("Stage 5 idle check failed for speed peaks or short cycle")


def capture(archive, seconds, *, idle=False, follow=False):
    hosts = addresses(archive)
    receipt = archive / "receipt.json"
    installed = load(receipt) if receipt.exists() else {}
    profile = installed.get("profile", {"duration_ms": 4500}) if installed else load(archive / "build.json").get("profile", PROFILE)
    if "trip_ma" in installed:  # Older images stored this setting outside the profile.
        profile = dict(profile, trip_ma=installed["trip_ma"])
    if "target_clarke_ma" not in profile and "kp_mv_per_rpm" not in profile:
        profile = dict(profile, target_sum_ma=600)  # pre-Clarke receipt
    deadline = time.monotonic() + seconds
    current = None
    complete = False
    synced = set()
    previous = stamp = None
    error = "no terminal frame"
    conn = None
    if not idle:
        print(f"Telemetry and log sync · http://{hosts[0]}/", flush=True)
    try:
        while time.monotonic() < deadline:
            try:
                if conn is None:
                    conn = http.client.HTTPConnection(hosts[0], timeout=1.5)
                s = frame(conn, profile)
            except (OSError, http.client.HTTPException, json.JSONDecodeError) as exc:
                if conn:
                    conn.close()
                conn = None
                error = str(exc)
                if previous != "offline":
                    print("Waiting for Wi-Fi…", flush=True)
                previous = "offline"
                hosts.append(hosts.pop(0))
                time.sleep(.4)
                continue
            if idle:
                save(archive / "lan-idle.json", s)
                verify_idle(s, profile, usb=True)
                if receipt.exists():
                    installed = load(receipt)
                    info = ota_info(conn)
                    if info["digest"]!=installed["digest"] or info["address"]!=int(installed["address"],16):
                        raise ValueError("Unexpected boot slot or firmware")
                print("USB and LAN idle verified. EN_CMD=0 DRIVING=0 CTRL=0", flush=True)
                conn.close()
                sync_if_idle(archive,s)
                return
            state = s["state"]
            key = s.get("boot"), s["attempt"]
            if current != key or (stamp is not None and s["ms"] < stamp):
                current, previous, stamp, complete = key, None, None, False
                path = archive / f"jog-{time.time_ns()}-{s['attempt']}.jsonl"
                print(f"Attempt {s['attempt']} · {path.name}", flush=True)
            snapshot = (s.get("boot"),s.get("attempt") if s.get("can_reset") else None)
            if snapshot not in synced and sync_if_idle(archive,s):
                synced.add(snapshot)
                synced.add((s.get("boot"),None))
            if complete:
                time.sleep(.3)
                continue
            if stamp != s["ms"]:
                stamp = s["ms"]
                error = "no terminal frame"
                with path.open("a", encoding="utf8") as log:
                    print(json.dumps(dict(s, utc=now()), separators=(",", ":")), file=log)
                if previous != state:
                    print(f"{state}  field={s['field']}  travel={s['travel']*360/4096:.2f}°", flush=True)
                previous = state
                if (state not in LIVE and state not in ("BIAS", "NOISY", "CHECK_BIAS")) or s.get("can_reset"):
                    result = (f"target {s['excursion_deg']}°, outbound {s['reached_mdeg']/1000 if s['reached_us'] else 'unreached'}, "
                              f"last estimate {s['position_mdeg']/1000}°" if s["stage"]==5 else f"windows={s['window_counts']}")
                    print(f"{s['elapsed_us']/1000:g} ms  {result}"
                          f"  {s['stop_reason'] or s['fault_stage']}\n{path}")
                    if "settle_retries" in s:
                        def settle_time(start, end):
                            return f"{(end-start)/1e6:.3f}s" if start and end else "incomplete"
                        out = settle_time(s["out_band_us"], s["reached_us"])
                        back = settle_time(s["return_band_us"], s["elapsed_us"] if state=="POSITIONED" else 0)
                        print(f"Settling from first entry: outbound {out}, return {back}, exits {s['settle_retries']}")
                    if "peak_reference_mrpm" in s:
                        print(f"Peak demand {s['peak_reference_mrpm']/1000:.1f} rpm, "
                              f"peak measured {s['peak_measured_mrpm']/1000:.1f} rpm")
                    if "lease_ms" in s:
                        print(f"Heartbeat timeout {s['lease_ms']} ms, max sender/arrival gap "
                              f"{s['client_gap_ms']}/{s['beat_gap_us']/1000:.1f} ms, "
                              f"max lag {s['beat_lag_us']/1000:.1f} ms, "
                              f"max echo send {s['max_echo_us']/1000:.1f} ms, "
                              f"{s['skipped_echoes']} redundant echoes skipped")
                    if "request_mv" in s:
                        print(f"Direction {s['phase_direction']}, PI request {s['request_mv']} mV, lead {s['lead_mrad']} mrad")
                    if "peak_assist_mv" in s:
                        print(f"Peak startup assist {s['peak_assist_mv']} mV, final feedforward {s['feedforward_mv']} mV")
                    times = s.get("high_speed_us", {})
                    if times.get("total"):
                        print("Above 50 rpm target · " + ", ".join(
                            f"{key} {times[key]/times['total']:.1%}"
                            for key in ("ceiling", "foldback", "recovery") if key in times))
                    if s.get("pwm_lead_us"):
                        print(f"Neutral PWM for {s['pwm_lead_us']} us, enable tick {s['enable_tick']}")
                    if "max_loop_us" in s:
                        print(f"Longest control gap {s['max_loop_us']} us")
                    if s.get("windows_done") and "window_ms" in s:
                        rpm = [round(n*60000/(4096*s["window_ms"]),2)
                               for n in s["window_counts"][:s["windows_done"]]]
                        if "step_rpm" in s:
                            print("Plateau targets (rpm):", [s["step_rpm"]*(i+1) for i in range(len(rpm))])
                        print(f"Motor rpm per {s['window_ms']} ms: {rpm}")
                    if "probe_counts" in s:
                        print(f"Alignment counts {s['probe_counts']}, electrical zero {s['zero_mrad']} mrad")
                    if "alignment_span_counts" in s:
                        print(f"Alignment window spans {s['alignment_span_counts']} counts")
                    if not follow:
                        return
                    complete=True
            time.sleep(.12 if state in ("HOLDING", "RUNNING") else .2)
    finally:
        if conn:
            conn.close()
    if not complete:
        raise TimeoutError(f"Telemetry timed out ({error})")


def ota_info(conn):
    conn.request("GET", "/firmware", headers={"Cache-Control":"no-store"})
    resp = conn.getresponse()
    body = resp.read()
    if resp.status != 200:
        raise ValueError(f"Update unavailable (HTTP {resp.status}). Check installed build and M0 idle")
    return json.loads(body)


def ota_packet(data, info, previous, key):
    if info["digest"] != previous["digest"] or info["address"] != int(previous["address"], 16):
        raise ValueError("Unexpected running image or slot. No upload attempted")
    if {info["address"], info["next"]} != {0x10000, 0x150000} or not len(data)<=info["size"]<=0x140000:
        raise ValueError("Unexpected slot or oversized image")
    digest = bytes.fromhex(app_digest(data))
    if public_key(key) not in data:
        raise ValueError("Invalid challenge or wrong update key")
    return signed_packet(key, info, digest, data)


def signed_packet(key, info, digest, data):
    nonce = bytes.fromhex(info["nonce"])
    if len(nonce)!=16:
        raise ValueError("Invalid challenge")
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec
    signature = key.sign(nonce + digest, ec.ECDSA(hashes.SHA256()))
    return digest + bytes([len(signature)]) + signature.ljust(72, b"\0") + data


def wireless(archive, previous):
    meta = load(archive / "build.json")
    old = load(previous / "receipt.json")
    data = (archive / "firmware.bin").read_bytes()
    if "digest" not in old:
        raise ValueError("Install the OTA-capable image once over USB first")
    if hashlib.sha256(data).hexdigest().upper()!=meta["image"] or app_digest(data)!=meta["digest"]:
        raise ValueError("Image changed after compilation")
    hosts = addresses(previous)
    for host in hosts:
        conn = http.client.HTTPConnection(host, timeout=3)
        try:
            info = ota_info(conn)
            break
        except (OSError, http.client.HTTPException):
            continue
        finally:
            conn.close()
    else:
        raise OSError("No response from commissioned ESP32")
    packet = ota_packet(data, info, old, signing_key())
    meta.update(address=hex(info["next"]), previous=previous.name)
    save(archive / "build.json", meta)
    save(archive / "network.json", {"hosts": [host]+[h for h in hosts if h!=host]})
    print(f"Matched running image. Sending signed update to {meta['address']}.", flush=True)
    conn = http.client.HTTPConnection(host, timeout=100)
    try:
        conn.request("POST", "/firmware", packet, {"Content-Type":"application/octet-stream"})
        resp = conn.getresponse()
        if resp.read()!=b"Restarting" or resp.status!=200:
            raise ValueError(f"OTA rejected (HTTP {resp.status}). No automatic retry")
    finally:
        conn.close()
    print("Image accepted. Checking reboot, active slot and idle telemetry.", flush=True)
    verify_ota(archive, previous)


def verify_ota(archive, previous):
    """Resume verification after a delayed reboot. No signing, POST or motion."""
    meta = load(archive / "build.json")
    old = load(previous / "receipt.json")
    data = (archive / "firmware.bin").read_bytes()
    hosts = addresses(archive)
    if ((archive / "receipt.json").exists() or meta["previous"] != previous.name
            or not hosts or not set(hosts).issubset(addresses(previous))
            or {int(meta["address"],16), int(old["address"],16)} != {0x10000,0x150000}
            or hashlib.sha256(data).hexdigest().upper()!=meta["image"]
            or app_digest(data)!=meta["digest"]):
        raise ValueError("Expected the pending image, previous receipt and opposite slot")
    deadline=time.monotonic()+35
    while time.monotonic()<deadline:
        time.sleep(1)
        conn = http.client.HTTPConnection(hosts[0], timeout=2)
        try:
            s = frame(conn, meta["profile"])
            if s["state"] in ("CHECKING","WAIT_FRESH","RECHECKING"):
                continue
            live = ota_info(conn)
        except (OSError, http.client.HTTPException, json.JSONDecodeError):
            hosts.append(hosts.pop(0))
            continue
        finally:
            conn.close()
        if (live["address"]!=int(meta["address"],16) or live["digest"]!=meta["digest"]
                or s["app_digest"]!=meta["digest"]):
            raise ValueError("New application or slot not confirmed. Inspect before retrying")
        save(archive / "lan-idle.json", s)
        verify_idle(s, meta["profile"])
        save(archive / "network.json", {"hosts": hosts})
        save(archive / "receipt.json", dict(meta, flashed=now(), scope="OTA and idle",
             verification="ESP-IDF running app digest, changed slot and inhibited idle"))
        save(BASE / "latest.json", {"archive": archive.name})
        print(f"Verified OTA {meta['image'][:12]} · {s['state']} · M0 inhibited, command 0")
        return
    raise TimeoutError(f"Reboot unverified. Once idle run uv run Controller/bench.py verify-ota {archive.name}")


KEEP_RESULTS = 20


def import_results(lines, verified=None):
    folder = BASE / "results"
    folder.mkdir(exist_ok=True)
    added = total = 0
    for line in lines:
        s = json.loads(line)
        boot, attempt, digest = s["boot"], s["attempt"], s["app_digest"]
        if (not re.fullmatch("[a-f0-9]{16}", boot) or not re.fullmatch("[a-f0-9]{64}", digest)
                or type(attempt) is not int or not 0 < attempt < 2**32
                or (s["stage"],s["mode"]) not in ((4,"4A"),(5,"5")) or s["archived"] is not True
                or s["inhibited"] is not True or s["command_uv"] != 0):
            raise ValueError("Invalid bench history record")
        path = folder / f"jog-{boot}-{attempt:010}.jsonl"
        total += 1
        if not line.endswith(b"\n"):
            raise ValueError("Truncated result")
        if not path.exists():
            tmp = path.with_suffix(".tmp")
            with tmp.open("wb") as out:
                out.write(line)
                out.flush()
                os.fsync(out.fileno())
            tmp.replace(path)
            added += 1
        if path.read_bytes() != line:
            raise ValueError(f"Conflicting record for {path.name}")
        if verified is not None:
            if path in verified:
                raise ValueError("Duplicate history record")
            verified[path] = (s.get("history_seq"), digest, boot, attempt, hashlib.sha256(line).digest())
    return added, total


def retirements(verified):
    """Only retire records definitively older than the latest 20."""
    if len(verified)<=KEEP_RESULTS:
        return []
    legacy = {digest for seq,digest,*_ in verified.values() if seq is None}
    flashes = {}
    if legacy:
        for path in BASE.glob("*/receipt.json"):
            record = load(path)
            digest = record.get("digest")
            if digest in legacy and record.get("flashed"):
                if digest in flashes:
                    raise ValueError("Ambiguous firmware chronology. All results kept")
                flashes[digest] = datetime.fromisoformat(record["flashed"]).timestamp()
    boots = {}
    for seq,digest,boot,_,_ in verified.values():
        if seq is None:
            boots.setdefault(digest,set()).add(boot)

    def order(path):
        seq,digest,boot,attempt,_ = verified[path]
        if seq is not None:
            if type(seq) is not int or seq<=0:
                raise ValueError("Invalid history sequence")
            return 1,seq,0
        # A boot ID is random. Keep an entire tied group at the cutoff.
        if digest not in flashes:
            raise ValueError("Missing legacy receipt. All results kept")
        return 0,flashes[digest],attempt if len(boots[digest])==1 else 0

    ordered = sorted(verified,key=order)
    cutoff = order(ordered[-KEEP_RESULTS])
    return [path for path in ordered if order(path)<cutoff]


def prune(archive, conn, verified):
    paths = retirements(verified)
    if not paths:
        return
    receipt = load(archive / "receipt.json")
    key = signing_key()
    # Verify again from disk immediately before signing. A failed batch
    # never grants permission to remove any other record.
    for i in range(0,len(paths),128):
        batch = paths[i:i+128]
        data = bytearray(b"J65-PRUNE-1\n")
        for path in batch:
            digest = hashlib.sha256(path.read_bytes()).digest()
            if digest != verified[path][-1]:
                raise ValueError(f"Local copy changed for {path.name}")
            data.extend(path.stem.removeprefix("jog-").encode("ascii")+digest)
        info = ota_info(conn)
        if info["digest"]!=receipt["digest"] or info["address"]!=int(receipt["address"],16):
            raise ValueError("Different controller image. No cleanup attempted")
        packet = signed_packet(key,info,hashlib.sha256(data).digest(),bytes(data))
        conn.request("POST","/history/prune",packet,{"Content-Type":"application/octet-stream"})
        response = conn.getresponse()
        body = response.read()
        if response.status!=200:
            raise ValueError(f"Cleanup refused (HTTP {response.status}). Local copies retained")
        result = json.loads(body)
        if result["removed"]!=len(batch) or result["history_count"]<KEEP_RESULTS:
            raise ValueError("Partial cleanup. Reconcile on the next sync")
        print(f"Removed {len(batch)} verified copies. {result['history_count']} on board, "
              f"{result['history_free']//1024} / {result['history_total']//1024} KiB free")


def sync_if_idle(archive, s):
    if ("history_count" not in s or not s.get("history_ready") or not s.get("inhibited")
            or s.get("command_uv") or not s.get("history_count")
            or not (s.get("can_reset") or (s["state"] in ("READY","WAIT_ENCODER") and not s.get("homed")))):
        return False
    try:
        history(archive)
    except (OSError, ValueError, KeyError, http.client.HTTPException) as exc:
        print(f"Log sync deferred. Run history while stopped. {exc}",file=sys.stderr)
    return True


def history(archive):
    failure = None
    for host in addresses(archive):
        conn = http.client.HTTPConnection(host, timeout=10)
        try:
            conn.request("GET", "/history.jsonl")
            response = conn.getresponse()
        except (OSError, http.client.HTTPException) as exc:
            failure = exc
            continue
        else:
            if response.status != 200:
                raise ValueError(f"History unavailable (HTTP {response.status}). Check firmware and idle state")
            verified = {}
            count = response.getheader("X-J65-Records")
            added, total = import_results(response, verified)
            print(f"Saved {added} new results from {total} on device in {BASE / 'results'}")
            # Legacy firmware is download only. Never prune a partial stream.
            if count is not None:
                if int(count)!=total:
                    raise ValueError("Incomplete history snapshot")
                prune(archive, conn, verified)
            return
        finally:
            conn.close()
    raise OSError("No response from commissioned ESP32") from failure


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["run", "build", "flash", "watch", "ota", "history", "verify-ota"],
                        help="run = USB flash + idle + watch. flash (USB) and ota (Wi-Fi) stop after idle.")
    parser.add_argument("archive", nargs="?", help="Pending OTA archive name for verify-ota only")
    parser.add_argument("--stage5", action="store_true", help="Build the manual-home joint position bench target")
    parser.add_argument("--seconds", type=int, default=240, help="watch timeout")
    parser.add_argument("--once", action="store_true", help="stop watching after the first result")
    args = parser.parse_args()
    if args.action=="verify-ota":
        if not re.fullmatch(r"stage(?:4a|5)-[0-9]{8}T[0-9]{12}Z",args.archive or ""):
            parser.error("Supply the pending OTA archive name printed during the build")
    elif args.archive:
        parser.error("An archive name is only accepted by verify-ota")
    if not (BASE / "bench.json").exists():
        parser.error("No local bench profile. See Controller/README.md before commissioning.")
    config = load(BASE / "bench.json")
    reference = BASE / config["reference"]
    receipt = load(reference / "receipt.json")
    if args.action in ("watch","ota","history","verify-ota"):
        if (BASE / "pending-usb.json").exists():
            raise ValueError("USB write unverified. Inspect pending-usb.json and recover over USB first")
        latest = BASE / "latest.json"
        archive = BASE / load(latest)["archive"] if latest.exists() else reference
        if not (archive / "receipt.json").exists():
            raise ValueError("No verified receipt for last upload")
        if args.action=="verify-ota":
            verify_ota(BASE / args.archive, archive)
            return
        if args.action=="history":
            history(archive)
            return
        if args.action=="ota":
            signing_key()  # Never generate a replacement key for an OTA update.
            target = build(config, reference, receipt, servo=args.stage5)
            wireless(target, archive)
            sync_if_idle(target,load(target / "lan-idle.json"))
            return
    else:
        if args.action != "build":
            import serial
            from serial.tools.list_ports import comports
            print(f"USB-only flash requested on {receipt['port']}. Motor and VIN must be disconnected.")
            if not any(p.device == receipt["port"] and (p.vid, p.pid) == (0x1a86, 0x7523)
                       for p in comports()):
                raise ValueError(f"Expected CH340 missing on {receipt['port']}")
        archive = build(config, reference, receipt, offline=args.action == "build", servo=args.stage5)
        if args.action == "build":
            return
        upload(archive, reference)
        with serial.Serial(receipt["port"], 115200, timeout=.1) as port:
            usb_idle(port, archive)
        capture(archive, 10, idle=True)
        if args.action == "flash":
            return
        print("Disconnect USB before reconnecting VIN. Use the dashboard for manual motion.")
    capture(archive, args.seconds, follow=not args.once)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, RuntimeError, KeyError, subprocess.TimeoutExpired) as exc:
        sys.exit(f"Bench stopped. {exc}")
