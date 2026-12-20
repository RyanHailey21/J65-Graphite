"""One print plan for the SolidCraft exports and PrusaSlicer projects."""

from .links import DECK

REV = "ARC-07"
FORKS = "Forks-Palm"
CRADLE = "Cradle-Jaws"
FOREARM = ("Forearm-1", "Forearm-2")
UPPER, RODS = "Upper", "Rods"
WRIST = (FORKS, CRADLE)
PLATES = (*FOREARM, UPPER, RODS, DECK, *WRIST)


def plate_name(plate):
    if plate not in PLATES:
        raise ValueError(f"Unregistered arm plate: {plate}")
    return f"{REV}-{plate}"


def support_mode(plate):
    plate_name(plate)
    # These parts have specific bed faces and short self-bridging roofs.
    return "off" if plate == FORKS else "organic"
