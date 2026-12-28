# /// script
# requires-python = ">=3.11"
# dependencies = ["pyserial>=3.5"]
# ///
"""USB-only Wi-Fi setup and local bench access. Keep keys off the command line."""
import argparse
from getpass import getpass
import sys
import time

import serial


def reset(port):
    port.dtr = False
    port.rts = True
    time.sleep(0.12)
    port.reset_input_buffer()
    port.rts = False


def receive(port, prefix, timeout=5):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        reply = port.readline().strip()
        if reply.startswith(prefix):
            return reply.decode("ascii", errors="replace")
    raise TimeoutError("Controller did not respond. Check the port and firmware.")


def configure(port, ssid, password):
    if not (1 <= len(ssid) <= 32 and 8 <= len(password) <= 63):
        raise ValueError("Use a 1–32 byte SSID and 8–63 byte WPA2 passphrase.")
    if any(b < 32 for b in ssid + password):
        raise ValueError("Control characters are unsupported.")
    port.write(b"NET JOIN\t" + ssid + b"\t" + password + b"\n")
    receive(port, b"NET SAVED")


def banner(port):
    return receive(port, (b"J65 STAGE 2", b"J65 STAGE 3", b"J65 STAGE 4A | "))


def wait_network(port):
    banner(port)
    return receive(port, (b"NET CLIENT ", b"NET AP ", b"NET OFF", b"Dashboard unavailable"), 22)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("port")
    parser.add_argument("action", choices=["status", "join", "forget", "ap-key"], default="status", nargs="?")
    args = parser.parse_args()
    if args.action == "ap-key" and not sys.stdout.isatty():
        parser.error("Display the AP key only in an interactive local terminal.")
    if args.action == "join":
        ssid = input("Trusted 2.4 GHz SSID: ").encode()
        password = getpass("Wi-Fi passphrase: ").encode()
    with serial.Serial(args.port, 115200, timeout=0.35) as port:
        reset(port)
        if args.action in ("join", "forget"):
            start = banner(port)
            if "M0 VOLTAGE" in start:
                parser.error("Provision the saved LAN from a locked build before commissioning.")
            if "4A" in start:
                receive(port, (b"NET CLIENT ", b"NET AP "), 22)
            else:
                receive(port, b"ms,field,raw,agc,magnitude,bad_samples,")
            if args.action == "join":
                configure(port, ssid, password)
            else:
                port.write(b"NET FORGET\n")
                receive(port, b"NET SAVED")
            reset(port)
        result = wait_network(port)
        print(result)
        if args.action == "ap-key" and result.startswith("NET AP "):
            port.write(b"AP KEY\n")
            print(receive(port, b"AP KEY "))
        elif args.action == "ap-key":
            parser.error("No active private AP.")
        if not result.startswith(("NET CLIENT ", "NET AP ")) or (
            args.action == "join" and not result.startswith("NET CLIENT ")
        ):
            raise SystemExit(1)


if __name__ == "__main__":
    main()
