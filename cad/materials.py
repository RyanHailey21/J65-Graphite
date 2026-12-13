"""Physical materials in g/cm³. See docs/materials.md for assumptions and limits."""

PLA = "PLA - K1 SE"
PETG = "PETG - K2"
PLA_PARTS = {"P01", "P02", "P04", "P10"}
PETG_PARTS = {"P03", "P06", "P07", "P08", "P09", "P11"}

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


def material(body):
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
    if (body.startswith(("Track dowel ", "Follower axle ", "6005 ", "625ZZ "))
            or "screw" in body.split()
            or body in {"5010 stator", "Rotor shaft", "Rear shaft end"}):
        return "Steel"
    raise ValueError(f"Specify physical material for {body}")


def commands(bodies):
    groups = {name: [] for name in DENSITY}
    for body in sorted(bodies):
        groups[material(body)].append(body)
    for name, density in CUSTOM.items():
        yield dict(command="material.create", params=dict(name=name, density_g_cm3=density))
    for name, names in groups.items():
        if names:
            yield dict(command="material.assign", params=dict(material=name, bodies=names))
