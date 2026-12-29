"""Shared design inputs. Lengths are millimeters."""
from dataclasses import dataclass
from math import cos, radians, sin
from pathlib import Path
from zipfile import ZipFile
import json

LIBRARY = Path(__file__).resolve().parents[1]/"Library"


def circle(diameter, count, offset=0):
    for i in range(count):
        t = radians(offset + i*360/count)
        yield diameter/2*cos(t), diameter/2*sin(t)


@dataclass(frozen=True)
class Drive:
    pitch_radius: float
    eccentricity: float
    disc_width: float
    spacer_length: float
    roller_width: float
    case_diameter: float
    lands: int
    track_radius: float
    relief: float
    follower_pitch: float
    follower_diameter: float
    follower_clearance: float
    axle_length: int = 25
    track_length: int = 25
    disc_base: float = 19.5
    bearing_width: int = 12

    @property
    def ratio(self):
        return self.lands - 1

    @property
    def midplane(self):
        return self.disc_base + self.disc_width / 2

    @property
    def roller_base(self):
        return self.midplane - self.roller_width / 2

    @property
    def stack_width(self):
        return self.roller_width + 2 * self.spacer_length

    @property
    def body_count(self):
        # Before encoder extras. Direct pins omit six roller stacks and one split bearing.
        return 59 + self.lands + (6 * 3 if self.roller_width else -2)

    @property
    def tool_radius(self):
        return self.track_radius + self.relief

    @property
    def window_radius(self):
        return self.follower_diameter / 2 + self.eccentricity + self.follower_clearance


REVISION = "M"
CHANGE = "Split each ARC frame into self-supporting screw seats and six removable 15 mm sleeves."
# Rev Q supplies the encoder stack. Rev S is the standalone prototype.
ENCODER_REVISION = "Q"
ENCODER_CHANGE = "Side-load the 4 x 2 mm magnet in a flat-based P06 and fit the V371 header pins."
COMPACT_REVISION = "S"
COMPACT_CHANGE = "Use one output 6805ZZ and shorten P04 and P09 by one bearing width."
COMPACT = Drive(pitch_radius=35, eccentricity=0.8, disc_width=10, spacer_length=0,
                roller_width=0, case_diameter=82, lands=33, track_radius=1.5,
                relief=0.18, follower_pitch=51, follower_diameter=5,
                follower_clearance=0.20, disc_base=17.1, bearing_width=7)
SLOTTED_P03 = "J65-RevO-P03-encoder-mount"
P06_CARRIER = "J65-RevQ-P06-magnet-carrier"
P06_KEEPER = "J65-RevP-P06-keeper"
V371 = "Encoder-AS5600-V371"
ENCODER_EXTRA_BODIES = 1 + 2 + 7  # Keeper, two collars and seven pin contacts
ARC_PARTS = {"A01": "Shoulder-L", "A02": "Shoulder-R", "A03": "Sleeve"}
ARC_SLEEVE_LENGTH = 15
ARC_COVER_FACE = 53
PARTS = {
    "P01": "pin-housing", "P02": "motor-cradle", "P03": "encoder-mount",
    "P04": "front-cover", "P06": "magnet-boss", "P07": "eccentric",
    "P08": "cycloidal-disc", "P09": "output-carrier",
    "P11": "axle-bridge", "P12": "roller-spacer",
}


# The compact drive keeps the Rev R sources except for the shortened output.
COMPACT_PRINTED = {
    key: f"J65-Rev{revision}-{key}-{PARTS[key]}"
    for key, revision in {"P01": "R", "P04": "S", "P07": "R", "P08": "R",
                          "P09": "S", "P11": "R"}.items()
}


def mesh_name(part):
    return f"{part}-{PARTS[part]}.stl"

# Individual part revisions advance only when that design changes.
PRINTED = {key: f"J65-RevG-{key}-{name}" for key, name in PARTS.items()}


PRINTED["P09"] = "J65-RevL-P09-output-carrier"
PRINTED["P12"] = "J65-RevJ-P12-roller-spacer"
PRINTED["P03"] = "J65-RevH-P03-encoder-mount"

for key in ("P07", "P08"):
    PRINTED[key] = f"J65-RevI-{key}-{PARTS[key]}"


for key in ("P01", "P04"):
    PRINTED[key] = f"J65-RevK-{key}-{PARTS[key]}"


def parameters(part):
    name = SLOTTED_P03 if part == SLOTTED_P03 else PRINTED[part]
    with ZipFile(LIBRARY / (name + ".sc")) as archive:
        return json.loads(archive.read("document.json"))["params"]


def interface():
    # P08 owns the track and follower interface. P01 owns the case diameter.
    values = {p["name"]: p["expr"] for p in parameters("P08")}
    def mm(name):
        return float(values[name].removesuffix(" mm"))
    case = next(p["expr"] for p in parameters("P01") if p["name"] == "caseDia")
    spacer = next(p["expr"] for p in parameters("P12") if p["name"] == "spacerLength")
    length = float(spacer.removesuffix(" mm"))
    if abs(2*length + 5 - (mm("discThick") - 1)) > 1e-6:
        raise ValueError("One 625ZZ and two spacers must leave 0.5 mm per disc face")
    return Drive(pitch_radius=mm("pitchRad"), eccentricity=mm("ecc"),
                 disc_width=mm("discThick"), spacer_length=length, roller_width=5,
                 case_diameter=float(case.removesuffix(" mm")),
                 lands=int(values["ringCount"]), track_radius=mm("trackRad"),
                 relief=mm("relief"), follower_pitch=mm("outPitch"),
                 follower_diameter=mm("pinDia"), follower_clearance=mm("pinGap"))


ACTIVE = interface()
