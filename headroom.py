"""Offline moving-duty screen. No hardware access or changes to firmware."""
import argparse
import csv
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SWING = 1.30
GUARD = 4.9


def limits(sensitivity, swing):
    if not all(math.isfinite(x) and x > 0 for x in (sensitivity, swing)):
        raise ValueError("Use positive finite V/A and V")
    sense = min(SWING, swing) / sensitivity
    return sense, min(sense, GUARD)


def report(sensitivity, swing):
    sense, ceiling = limits(sensitivity, swing)
    print(f"\n{sensitivity:.4f} V/A | sensing {sense:.2f} A | with design guard {ceiling:.2f} A")
    print("Efficiency   Demand    Swing    Margin    Moving screen")
    with (ROOT / "reports/Torque.csv").open(newline="") as f:
        for row in csv.DictReader(f):
            eta = float(row["Assumed efficiency"])
            amps = float(row["Current proxy A"])
            result = "FAIL sensing" if amps > sense else "FAIL guard" if amps > GUARD else "within model"
            print(f"{eta:9.0%}   {amps:6.3f} A  {amps*sensitivity:5.3f} V  {ceiling-amps:+6.3f} A  {result}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--v-per-a", type=float, help="Worst absolute measured channel slope")
    parser.add_argument("--swing", type=float, help="Smallest verified linear swing from zero, either polarity (V)")
    args = parser.parse_args()
    if (args.v_per_a is None) != (args.swing is None):
        parser.error("Supply both measurement values together")
    print("5 Nm at 5 rpm only. Power inhibited, commissioning limit 0.5 A.")
    print("No allowance for transient peaks. No hold or continuous rating.")
    if args.v_per_a is None:
        print("Illustrative 10 milliohm shunt with gains 50 and 20")
        for gain in (50, 20):
            report(.010 * gain, SWING)
    else:
        try:
            report(args.v_per_a, args.swing)
        except ValueError as error:
            parser.error(str(error))
