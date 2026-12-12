import csv
import math
from pathlib import Path


def screen(output):
    with output.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "Ratio",
                "Eccentricity mm",
                "Track radius mm",
                "Min shoulder radius mm",
                "Outer web mm",
                "Current proxy A at 65%",
                "Eccentric force proxy N at 65%",
                "Geometry screen",
            ]
        )
        for ratio in [50, 55, 60, 65]:
            n = ratio + 1
            for e in [0.5, 0.55, 0.6]:
                for r in [52, 53, 54, 55, 56, 57, 58, 58.5]:
                    k = n * e / r
                    c = (3 * (1 + n * k * k) - (n + 1) * (1 + k * k)) / ((n + 1) * k)
                    c = max(
                        -1, min(1, c)
                    )  # stationary point or endpoint of the cosine domain
                    shoulder = (
                        r
                        * (1 + k * k - 2 * k * c) ** 1.5
                        / (1 + n * k * k - (n + 1) * k * c)
                        - 1.68
                    )
                    web = r - e - 1.68 - 38 - (8 + e + 0.2)
                    motor = 5 / (0.65 * ratio)
                    w.writerow(
                        [
                            ratio,
                            e,
                            r,
                            round(shoulder, 3),
                            round(web, 2),
                            round(motor * math.tau * 360 / 60, 3),
                            round(1000 * motor / e, 1),
                            "pass" if shoulder > 1.5 and web >= 5 else "reject",
                        ]
                    )


if __name__ == "__main__":
    screen(Path(__file__).parent / "reports/Screen.csv")
