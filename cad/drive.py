"""Shared design inputs. Lengths are millimeters."""
from dataclasses import dataclass
from pathlib import Path
from zipfile import ZipFile
import json

LIBRARY = Path(__file__).resolve().parents[1]/"Library"



@dataclass(frozen=True)
class Drive:
    pitch_radius: float
    eccentricity: float
    rollers_per_axle: int
    case_diameter: float
    lands: int
    track_radius: float
    relief: float
    follower_pitch: float
    follower_diameter: float
    follower_clearance: float
    axle_length: int = 25
    track_length: int = 30
    disc_base: float = 19.5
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
        return 64 + self.lands + 6 * self.rollers_per_axle

    @property
    def tool_radius(self):
        return self.track_radius + self.relief

    @property
    def window_radius(self):
        return self.follower_diameter / 2 + self.eccentricity + self.follower_clearance


REVISION = "H"
CHANGE = "Link the assembly to reusable SolidCraft library parts. Add four provisional M3 pilots to P03 for the 17 mm encoder pattern."
PARTS = {
    "P01": "pin-housing", "P02": "motor-cradle", "P03": "encoder-mount",
    "P04": "front-cover", "P06": "magnet-boss", "P07": "eccentric",
    "P08": "cycloidal-disc", "P09": "output-carrier", "P10": "output-link",
    "P11": "axle-bridge",
}


def mesh_name(part):
    return f"{part}-{PARTS[part]}.stl"

# Individual part revisions advance only when that design changes.
PRINTED = {key: f"J65-RevG-{key}-{name}" for key, name in PARTS.items()}


PRINTED["P03"] = "J65-RevH-P03-encoder-mount"

def parameters(part):
    with ZipFile(LIBRARY / (PRINTED[part] + ".sc")) as archive:
        return json.loads(archive.read("document.json"))["params"]


def interface():
    # P08 owns the track and follower interface. P01 owns the case diameter.
    values = {p["name"]: p["expr"] for p in parameters("P08")}
    def mm(name):
        return float(values[name].removesuffix(" mm"))
    case = next(p["expr"] for p in parameters("P01") if p["name"] == "caseDia")
    rollers = (mm("discThick") - 1) / 5
    if not rollers.is_integer() or rollers < 1:
        raise ValueError("Disc thickness does not fit a whole 625 stack")
    return Drive(pitch_radius=mm("pitchRad"), eccentricity=mm("ecc"),
                 rollers_per_axle=int(rollers), case_diameter=float(case.removesuffix(" mm")),
                 lands=int(values["ringCount"]), track_radius=mm("trackRad"),
                 relief=mm("relief"), follower_pitch=mm("outPitch"),
                 follower_diameter=mm("pinDia"), follower_clearance=mm("pinGap"))


ACTIVE = interface()
