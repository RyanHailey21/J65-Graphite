# Smooth Graphite housing

Substitute this P01.stl for Graphite P01. All other parts come from Print/.
J65-Smooth.sc is the matching assembly. The outside diameter remains 132 mm.
Both edge chamfers and all 66 pin seats remain. Only the 48 decorative flutes are removed.

To reproduce from 41d7a60, use a separate checkout with the project dependencies.
Run the following from its root with this folder present.

    git apply variants/Smooth/smooth.patch
    python variants/rebuild.py --release

Use the staged outputs under build/. The standard baseline reports and media describe the fluted version.

The prototype on Kate uses PLA, 0.28 mm layers, four walls, 15% gyroid and automatic supports.
The 15 h 1 min and 167.72 g estimates apply to this Ender-3 S1 Pro slice.
The PLA prototype is for checking fit. Load capacity and thermal performance are unverified.
