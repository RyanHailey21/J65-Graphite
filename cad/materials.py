"""Independent acceptance checks for library materials in g/cm³. See docs/materials.md for assumptions and limits."""

PLA = "PLA - K1 SE"
PETG = "PETG - K2"
PLA_PARTS = {"P01", "P02", "P04", "P10"}
PETG_PARTS = {"P03", "P06", "P07", "P08", "P09", "P11", "P12"}

# SolidCraft's steel and aluminum are bulk properties, including for proxy solids.
BUILTIN = {"Steel": 7.85, "Aluminum": 2.70}
CUSTOM = {
    PLA: 1.25,
    PETG: 1.27,
    "FR4 - board proxy": 1.85,
    "Mold compound - IC proxy": 1.90,
    "NdFeB - magnet proxy": 7.50,
}
DENSITY = {**BUILTIN, **CUSTOM}


def definition_name(name):
    """Remove the occurrence path but preserve configuration suffixes such as (2)."""
    return name.rsplit(" (", 1)[0] if ":" in name else name


def material(body):
    body = body.split(" (")[0]
    part = body.split()[0]
    if part in PLA_PARTS:
        return PLA
    if part in PETG_PARTS:
        return PETG
    if body == "5010 bell":
        return "Aluminum"
    if body == "Motor PCB":
        return "FR4 - board proxy"
    if body == "Motor AS5600":
        return "Mold compound - IC proxy"
    if body == "Motor magnet":
        return "NdFeB - magnet proxy"
    if (body.startswith(("Track dowel", "Follower axle", "6005 ", "625ZZ "))
            or "screw" in body.split()
            or body in {"5010 stator", "Rotor shaft", "Rear shaft end"}):
        return "Steel"
    raise ValueError(f"Specify physical material for {body}")
