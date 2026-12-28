# /// script
# requires-python = ">=3.11"
# dependencies = ["pyserial>=3.5", "cryptography>=43"]
# ///
"""Stage 4A bench. Use flash/run on USB alone, ota on stationary M0. Motion is manual."""
import argparse
from datetime import datetime, timezone
import hashlib
import http.client
import json
import math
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
EXPECTED_MV = 360  # Independently checked against the build and live telemetry.
TARGET_MA = 470
TRIP_MA = 1200
PROFILE = dict(duration_ms=7500, startup_ms=1500, ramp_ms=1500, target_rpm=50, cruise_mhz=5833, window_ms=1000,
               target_clarke_ma=TARGET_MA, control_period_us=0, watchdog_period_us=1000, raw_backoff_ma=800,
               fast_start_ma=900, fast_full_ma=1000, max_decay_mv_s=9600,
               adc_first_gpio=36, adc_rise_pct=[70, 76], lease_ms=250, pwm_settle_us=80,
               commutation="encoder_cruise", soft_start_us=200000,
               hold_pwm_sync=True, parked_hold=True)
IDLE = b"M0 INHIBITED | WAIT_ENCODER | EN_CMD=0 | DRIVING=0 | CTRL=0"
LIVE = {"CHECKING", "WAIT_ENCODER", "WAIT_FRESH", "BIAS", "NOISY", "CHECK_BIAS",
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
              stage4::MOTOR_RPM=={PROFILE['target_rpm']} && stage4::ASSUMED_POLE_PAIRS==7 &&
              stage4::RAMP_US==1500000 && stage4::TRAVEL_COUNTS==20480 && stage4::PAIR_US==1000 &&
              stage4::LEASE_MS=={PROFILE['lease_ms']} && stage4::CLIENT_GAP_MS==150 &&
              stage4::PWM_HZ==25000 && stage4::PWM_SETTLE_US=={PROFILE['pwm_settle_us']} &&
              stage4::SOFT_START_US=={PROFILE['soft_start_us']} &&
              stage4::board.ceiling()=={EXPECTED_MV}/1000.f && stage4::LIMIT_MA=={TRIP_MA} &&
              stage4::WATCHDOG_PERIOD_US==1000 && stage4::TARGET_MA=={TARGET_MA} && stage4::BACKOFF_MA==800 &&
              stage4::FAST_START_MA=={PROFILE['fast_start_ma']} && stage4::FAST_FULL_MA=={PROFILE['fast_full_ma']} &&
              stage4::MAX_DECAY_MV_S=={PROFILE['max_decay_mv_s']} &&
              stage4::ADC_RISE_MIN=={PROFILE['adc_rise_pct'][0]} && stage4::ADC_RISE_MAX=={PROFILE['adc_rise_pct'][1]} &&
              stage4::SLEW_V_PER_S==.240f && stage4::IDLE_LIMIT_MA==500 &&
              stage4::MAX_BIAS_MV==1750,
              "Recheck the Stage 4A bench profile");
"""


def build(config, reference, receipt, *, offline=False):
    approved = reference / "src/Stage4.h"
    if sha(approved) != receipt["source"]["Stage4.h"] or sha(reference / "firmware.bin") != receipt["image"]:
        raise ValueError("Reference does not match the approved flash receipt")
    print(f"Motor-capable Stage 4A (12.30 V, {TARGET_MA} mA Clarke target, {EXPECTED_MV} mV cap, {TRIP_MA} mA trip)", flush=True)
    src = WORK / "src"
    src.mkdir(parents=True, exist_ok=True)
    files = [HERE / "platformio.ini", *(HERE / "src").glob("*.h"), HERE / "src/stage4.cpp"]
    targets = [WORK / path.relative_to(HERE) for path in files]
    if set(src.iterdir()).difference(targets):
        raise ValueError(f"Unexpected stale files in {src}")
    for path, target in zip(files, targets):
        if path.name == "Stage4.h":
            text = stage_header(path.read_text(encoding="utf8"), approved.read_text(encoding="utf8"))
            data = text.replace("\n", os.linesep).encode("utf8")
        else:
            data = path.read_bytes()
        if not target.is_file() or target.read_bytes() != data:
            target.write_bytes(data)
    hashes = {p.name: sha(p) for p in targets}
    cache = BASE / config.get("cache", "stage4a-bench-current/.pio")
    env = dict(os.environ, PLATFORMIO_BUILD_DIR=str(cache / "build"),
               PLATFORMIO_LIBDEPS_DIR=str(cache / "libdeps"))
    command([platformio(), "run", "-d", WORK, "-e", "stage4", "-j", "8"],
            WORK / "build.log", timeout=600, env=env)
    image = cache / "build/stage4/firmware.bin"
    data = image.read_bytes()
    if not all(marker in data for marker in (b"J65 STAGE 4A | M0 VOLTAGE | CURRENT FEEDBACK", b"Hold to rotate M0",
                                             b"window_counts", b"current_trace", b"near_trip", b"target_clarke_ma", b"SUSTAINED", b"pwm_lead_us",
                                             b"/history.jsonl", b"encoder_cruise", b"hold_adc", b"Reset test", b"X-Attempt", b"can_reset", b"isolated_steps", b"first_step39",
                                             b"/firmware", b"cruise_mhz", public_key(signing_key()))):
        raise ValueError("Unexpected Stage 4A image")
    if offline:
        print(f"Built {sha(image)[:12]} at {image}")
        return
    archive = BASE / ("stage4a-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    archive.mkdir()
    shutil.copytree(src, archive / "src")
    for path in [WORK / "platformio.ini", WORK / "build.log", image]:
        shutil.copyfile(path, archive / path.name)
    if any(sha(archive / path.relative_to(WORK)) != hashes[path.name] for path in targets):
        raise ValueError("Staged files changed during compilation")
    meta = dict(created=now(), image=sha(image), source=hashes, address="0x10000",
                reference=reference.name, equipment=receipt["equipment"], port=receipt["port"],
                target_clarke_ma=TARGET_MA, trip_ma=TRIP_MA, ceiling_uv=EXPECTED_MV*1000,
                profile=PROFILE, digest=app_digest(data))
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
    required = dict(stage=4, mode="4A", test="rotation", bus_upper_mv=12300,
                    ceiling_uv=EXPECTED_MV*1000, trip_ma=TRIP_MA, **profile)
    if s.get("locked") is not False or any(s.get(k) != v for k, v in required.items()):
        raise ValueError("Unexpected controller or bench settings")
    return s


def phase_summary(s):
    """Fit each signed sensor against the three commanded phase voltages."""
    samples = [r for r in s.get("sweep_log", []) if len(r) == 9 and
               r[0] >= s["startup_ms"]*1000 and r[1] > 0]
    # Require one full observation turn. A short arc cannot separate phases.
    if len(samples) < 30 or samples[-1][0]-samples[0][0] < 1450000:
        return ""
    lines = []
    for pin, index in ((39, 6), (36, 7)):
        y = [r[index] for r in samples]
        power = sum(v*v for v in y)
        if not power:
            lines.append(f"GPIO{pin} has no signed response")
            continue
        fits = []
        for i, name in enumerate("ABC"):
            x = [r[1]*math.cos(r[8]/1000-i*math.tau/3) for r in samples]
            scale = sum(a*b for a,b in zip(x,y)) / sum(a*a for a in x)
            error = math.sqrt(sum((a*scale-b)**2 for a,b in zip(x,y))/power)
            fits.append((error, ("+" if scale>=0 else "-")+name))
        error, phase = min(fits)
        lines.append(f"GPIO{pin} closest to {phase} ({error:.0%} relative RMS error)")
    return "Signed phase fit, commanded angle: " + ", ".join(lines)


def capture(archive, seconds, *, idle=False, follow=False):
    hosts = addresses(archive)
    receipt = archive / "receipt.json"
    profile = load(receipt).get("profile", {"duration_ms": 4500}) if receipt.exists() else PROFILE
    if "target_clarke_ma" not in profile:
        profile = dict(profile, target_sum_ma=600)  # pre-Clarke receipt
    deadline = time.monotonic() + seconds
    current = None
    complete = False
    previous = stamp = None
    error = "no terminal frame"
    conn = None
    if not idle:
        print(f"Read-only monitor · http://{hosts[0]}/", flush=True)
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
                if (s["state"] != "WAIT_ENCODER" or s["elapsed_us"] or s["peak_command_uv"]
                        or s["command_uv"] or s["feedback_ma"] or s["can_reset"] or s["attempt"]!=1
                        or s["window_counts"] != [0] * 6):
                    raise ValueError("LAN idle check failed")
                if receipt.exists():
                    installed = load(receipt)
                    info = ota_info(conn)
                    if (s.get("inhibited") is not True or info["digest"]!=installed["digest"] or
                            info["address"]!=int(installed["address"],16)):
                        raise ValueError("Unexpected boot slot, firmware or M0 enable")
                print("USB and LAN idle verified. EN_CMD=0 DRIVING=0 CTRL=0", flush=True)
                return
            state = s["state"]
            key = s.get("boot"), s["attempt"]
            if current != key or (stamp is not None and s["ms"] < stamp):
                current, previous, stamp, complete = key, None, None, False
                path = archive / f"jog-{time.time_ns()}-{s['attempt']}.jsonl"
                print(f"Attempt {s['attempt']} · {path.name}", flush=True)
            if complete:
                time.sleep(.3)
                continue
            if stamp != s["ms"]:
                stamp = s["ms"]
                error = "no terminal frame"
                with path.open("a", encoding="utf8") as log:
                    print(json.dumps(dict(s, utc=now()), separators=(",", ":")), file=log)
                if previous != state:
                    print(f"{state}  field={s['field']}  travel={s['travel']*360/4096:.2f}°"
                          f"  peak={s['peak_sum_ma']} mA", flush=True)
                previous = state
                if state not in LIVE or s.get("can_reset"):
                    print(f"{s['elapsed_us']/1000:g} ms  windows={s['window_counts']}"
                          f"  {s['stop_reason'] or s['fault_stage']}\n{path}")
                    if "lease_ms" in s:
                        print(f"Heartbeat timeout {s['lease_ms']} ms, max sender/arrival gap "
                              f"{s['client_gap_ms']}/{s['beat_gap_us']/1000:.1f} ms, "
                              f"max lag {s['beat_lag_us']/1000:.1f} ms, "
                              f"max echo send {s['max_echo_us']/1000:.1f} ms, "
                              f"{s['skipped_echoes']} redundant echoes skipped")
                    if "phase_direction" in s:
                        print(f"Hold deviations {s['bias_excursions']}, encoder direction {s['phase_direction']}, "
                              f"tracking error {s['phase_error_mrad']} mrad")
                    if h := s.get("hold_adc"):
                        if "parked_mv" in h:
                            print(f"Parked GPIO39/36 {h['parked_mv']} mV, neutral pairs {h['neutral_pairs']}")
                        print(f"Last hold pair at {h['us']} us, GPIO39/36 {h['mv']} mV, "
                              f"offsets {h['delta_mv']} mV, request ticks {h['ticks']}")
                    if s.get("pwm_lead_us"):
                        print(f"Neutral PWM for {s['pwm_lead_us']} us, enable tick {s['enable_tick']}, "
                              f"first pair at {s['first_pair_us']} us, GPIO39/36 {s['first_delta_mv']} mV")
                    if s.get("windows_done") and "window_ms" in s:
                        rpm = [round(n*60000/(4096*s["window_ms"]),2)
                               for n in s["window_counts"][:s["windows_done"]]]
                        print(f"Motor rpm per {s['window_ms']} ms: {rpm}")
                    summary = phase_summary(s)
                    if summary:
                        print(summary)
                    if s.get("adc_pairs"):
                        if "adc_at_max_us" in s:
                            adc, after = s["adc_at_max_us"], s["after_adc_us"]
                            before = s["max_pair_us"] - adc - after
                            print(f"Longest pair gap {s['max_pair_us']} us: before ADC {before}, ADC {adc}, after ADC {after}")
                        a1,a2,b1,b2 = s["isolated_steps"]
                        print(f"{s['adc_pairs']} pairs, isolated steps first/second: "
                              f"GPIO39 {a1}/{a2}, GPIO36 {b1}/{b2}")
                        if "sum_skew_us" in s:
                            print(f"Request separation mean/max {s['sum_skew_us']/s['adc_pairs']:.1f}/"
                                  f"{s['max_skew_us']} us")
                            if s['adc_pairs']>2:
                                scale = 1000/(s['adc_pairs']-2)
                                print(f"Isolated steps per 1000 interior pairs: "
                                      f"GPIO39 {(a1+a2)*scale:.2f}, GPIO36 {(b1+b2)*scale:.2f}")
                        if s.get("near_trip"):
                            rows = s["near_trip"]
                            raw = [2*(abs(row[1])+abs(row[2])) for row in rows]
                            print(f"Near-trip raw sum (mA), trigger index {s['trigger_index']}: {raw}")
                        t = s["current_trace"][-1]
                        print(f"Last pair: GPIO{39 if t[5]>0 else 36} first, "
                              f"{abs(t[5])} us apart, ADC durations {t[10]}/{t[11]} us")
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
    nonce = bytes.fromhex(info["nonce"])
    if len(nonce)!=16 or public_key(key) not in data:
        raise ValueError("Invalid challenge or wrong update key")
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
    deadline=time.monotonic()+35
    while time.monotonic()<deadline:
        time.sleep(1)
        conn = http.client.HTTPConnection(host, timeout=2)
        try:
            s = frame(conn)
            if s["state"] in ("CHECKING","WAIT_FRESH","BIAS","NOISY"):
                continue
            live = ota_info(conn)
        except (OSError, http.client.HTTPException):
            continue
        finally:
            conn.close()
        if live["address"]!=info["next"] or live["digest"]!=meta["digest"]:
            raise ValueError("New application or slot not confirmed. Inspect before retrying")
        save(archive / "lan-idle.json", s)
        if (s["state"] not in ("WAIT_ENCODER","READY") or s["inhibited"] is not True or
                s["attempt"]!=1 or s["can_reset"] or s["elapsed_us"] or s["command_uv"] or
                s["peak_command_uv"] or s["feedback_ma"] or s["window_counts"]!=[0]*6):
            raise ValueError("New image booted but M0 idle not confirmed")
        save(archive / "receipt.json", dict(meta, flashed=now(), scope="OTA and idle",
             verification="ESP-IDF running app digest, changed slot and inhibited idle"))
        save(BASE / "latest.json", {"archive": archive.name})
        print(f"Verified OTA {meta['image'][:12]} · {s['state']} · M0 inhibited, command 0")
        return
    raise TimeoutError("OTA sent once. Reboot not verified. Inspect before retrying")


def import_results(lines):
    folder = BASE / "results"
    folder.mkdir(exist_ok=True)
    added = total = 0
    for line in lines:
        s = json.loads(line)
        boot, attempt, digest = s["boot"], s["attempt"], s["app_digest"]
        if (not re.fullmatch("[a-f0-9]{16}", boot) or not re.fullmatch("[a-f0-9]{64}", digest)
                or type(attempt) is not int or not 0 < attempt < 2**32
                or s["stage"] != 4 or s["mode"] != "4A" or s["archived"] is not True
                or s["inhibited"] is not True or s["command_uv"] != 0):
            raise ValueError("Invalid Stage 4A history record")
        path = folder / f"jog-{boot}-{attempt:010}.jsonl"
        total += 1
        if path.exists():
            if load(path) != s:
                raise ValueError(f"Conflicting record for {path.name}")
            continue
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(line)
        tmp.replace(path)
        added += 1
    return added, total


def history(archive):
    conn = http.client.HTTPConnection(addresses(archive)[0], timeout=10)
    try:
        conn.request("GET", "/history.jsonl")
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError(f"History unavailable (HTTP {response.status}). Check firmware and idle state")
        added, total = import_results(response)
        print(f"Saved {added} new results from {total} on device in {BASE / 'results'}")
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["run", "build", "flash", "watch", "ota", "history"],
                        help="run = USB flash + idle + watch. flash (USB) and ota (Wi-Fi) stop after idle.")
    parser.add_argument("--seconds", type=int, default=240, help="watch timeout")
    parser.add_argument("--once", action="store_true", help="stop watching after the first result")
    args = parser.parse_args()
    if not (BASE / "bench.json").exists():
        parser.error("No local bench profile. See Controller/README.md before commissioning.")
    config = load(BASE / "bench.json")
    reference = BASE / config["reference"]
    receipt = load(reference / "receipt.json")
    if args.action in ("watch","ota","history"):
        if (BASE / "pending-usb.json").exists():
            raise ValueError("USB write unverified. Inspect pending-usb.json and recover over USB first")
        latest = BASE / "latest.json"
        archive = BASE / load(latest)["archive"] if latest.exists() else reference
        if not (archive / "receipt.json").exists():
            raise ValueError("No verified receipt for last upload")
        if args.action=="history":
            history(archive)
            return
        if args.action=="ota":
            signing_key()  # Never generate a replacement key for an OTA update.
            wireless(build(config, reference, receipt), archive)
            return
    else:
        if args.action != "build":
            import serial
            from serial.tools.list_ports import comports
            print(f"USB-only flash requested on {receipt['port']}. Motor and VIN must be disconnected.")
            if not any(p.device == receipt["port"] and (p.vid, p.pid) == (0x1a86, 0x7523)
                       for p in comports()):
                raise ValueError(f"Expected CH340 missing on {receipt['port']}")
        archive = build(config, reference, receipt, offline=args.action == "build")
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
