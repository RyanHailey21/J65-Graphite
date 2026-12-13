"""Shared design inputs. Lengths are millimeters."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Drive:
    pitch_radius: float
    eccentricity: float
    rollers_per_axle: int
    case_diameter: float
    axle_length: int = 25
    track_length: int = 30
    disc_base: float = 19.5
    vent_angle: int = 23
    carrier_vent_angle: int = 22
    cover_vent_angle: int = 24
    link_hole_spacing: int = 16
    lands: int = 66
    track_radius: float = 1.5
    relief: float = 0.18
    follower_pitch: int = 76
    follower_diameter: int = 16
    follower_clearance: float = 0.20
    bearing_width: int = 12

    @property
    def ratio(self):
        return self.lands - 1

    @property
    def disc_width(self):
        # 625ZZ bearings are 5 mm wide. Leave 0.5 mm per face.
        return 5 * self.rollers_per_axle + 1

    @property
    def body_count(self):
        # Fixed hardware and printed parts, plus the track and six roller stacks.
        return 60 + self.lands + 6 * self.rollers_per_axle

    @property
    def tool_radius(self):
        return self.track_radius + self.relief

    @property
    def window_radius(self):
        return self.follower_diameter / 2 + self.eccentricity + self.follower_clearance


REVISION = "G"
CHANGE = "Assign physical materials using the F-01 print configuration and documented hardware assumptions. Geometry unchanged."
ACTIVE = Drive(pitch_radius=54, eccentricity=0.50, rollers_per_axle=3, case_diameter=116.8)
PARTS = {
    "P01": "pin-housing", "P02": "motor-cradle", "P03": "encoder-mount",
    "P04": "front-cover", "P06": "magnet-boss", "P07": "eccentric",
    "P08": "cycloidal-disc", "P09": "output-carrier", "P10": "output-link",
    "P11": "axle-bridge",
}


def mesh_name(part):
    return f"{part}-{PARTS[part]}.stl"
