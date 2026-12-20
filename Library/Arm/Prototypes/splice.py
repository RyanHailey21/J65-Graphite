"""ARC-04. Printed spring catches on both sides of each hollow sleeve."""

from dataclasses import dataclass
from math import sqrt

from .links import FIT, box, prism


@dataclass(frozen=True)
class Splice:
    seam: float
    overlap: float
    half: float  # outer half-width of fitted sleeve
    floor: float
    roof: float
    diagonal: float  # y + z on the sleeve chamfer
    wall: float
    skin: float
    spring: float
    height: float
    root: float
    shell: float

    @classmethod
    def link(cls, seam, profile):
        half, depth, slope = profile
        return cls(
            seam,
            20,
            half - 0.88 - FIT,
            0.84 + FIT,
            depth - 0.84 - FIT,
            half + depth - slope - sqrt(2) * (0.88 + FIT),
            0.88,
            0.84,
            1.2,
            1.96,
            4,
            0.88,
        )

    def profile(self, half, inset=False):
        a = half - self.wall * inset
        b = self.floor + self.skin * inset
        t = self.roof - self.skin * inset
        k = self.diagonal - sqrt(2) * self.wall * inset
        if a + t <= k:
            return [[-a, b], [a, b], [a, t], [-a, t]]
        return [[-a, b], [a, b], [a, k - a], [k - t, t], [t - k, t], [-a, k - a]]

    def build(self, halves, sleeve):
        # Preserve a continuous closed tube between the four independent arms.
        reach, gap, lip, end = FIT + self.shell - 0.12, 1.48, 4.2, self.overlap
        a = self.half
        spine = a - gap - self.spring
        if (
            gap < reach + 0.25
            or spine < 2 * self.wall
            or self.floor + self.height > self.diagonal - a
            or end - lip - self.root < 11
        ):
            raise ValueError("Check latch travel, arm length and tube section")
        c = prism(sleeve, "Spine", self.profile(spine), self.seam - end, 2 * end, "new")
        c += prism(
            sleeve,
            "Center key",
            self.profile(a),
            self.seam - self.root,
            2 * self.root,
            "join",
        )
        c += prism(
            sleeve,
            "Through core",
            self.profile(spine, True),
            self.seam - end - 1,
            2 * end + 2,
            "cut",
        )
        for j in (-1, 1):
            c.append(
                box(
                    sleeve,
                    f"Depth stop {j}",
                    self.seam - 1.5,
                    j * (a + reach / 2 - 0.25) - (reach + 0.5) / 2,
                    self.floor,
                    3,
                    reach + 0.5,
                    self.height,
                )
            )
        for i, body in zip((-1, 1), halves):
            for j in (-1, 1):
                tag = f"{i} {j}"
                # Flex in XY, with a square retaining shoulder and a lead-in ramp.
                shoulder = end - lip
                inner = a - self.spring
                outline = [
                    (self.root - 1, inner - 0.45),
                    (self.root + 0.1, inner - 0.45),
                    (self.root + 2, inner),
                    (end, inner),
                    (end, a - 0.15),
                    (shoulder + 1.2, a + reach),
                    (shoulder, a + reach),
                    (shoulder, a),
                    (self.root - 1, a),
                ]
                c += prism(
                    sleeve,
                    "Catch " + tag,
                    [[self.seam + i * x, j * y] for x, y in outline],
                    self.floor,
                    self.height,
                    "join",
                    False,
                )
                x0 = self.seam + i * (end - lip / 2)
                y0 = j * (a + FIT + self.shell / 2)
                c.append(
                    box(
                        body,
                        "Seat " + tag,
                        self.seam - 1.74,
                        y0 - 1.5,
                        self.floor - 0.30,
                        3.48,
                        3,
                        self.height + 0.60,
                        "cut",
                    )
                )
                c.append(
                    box(
                        body,
                        "Release window " + tag,
                        x0 - lip / 2 - 0.24,
                        y0 - 1.5,
                        self.floor - 0.30,
                        lip + 0.48,
                        3,
                        self.height + 0.60,
                        "cut",
                    )
                )
        return c
