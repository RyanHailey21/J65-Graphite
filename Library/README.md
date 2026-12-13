# SolidCraft parts library

The reviewed native parts are ready after checkout. Select this folder in
SolidCraft's Parts Library. Insert a card to link its design. Keep the
folder at a stable path for as long as other designs reference it.
For a modified part, save a separately named copy before editing.

The [inventory](../reports/Parts.csv) counts units for one joint. SolidCraft
0.63 supplies the M3 screws, dowels and 625 bearing. The 6005 bearing,
5010 motor, AS5600 module and magnet are simplified fit models extracted
from J65. Confirm supplier dimensions before relying on a fit.

Printed parts retain J65 coordinates, parameters, finishes and materials.
The same applies to the extracted hardware. Native screws seat at the
origin and extend along negative Z. Their full shanks differ from the
pilot-sized screw representations used for motion checks in J65.
Use the assembly generator to preserve its joints and split bearing races.

Run `python tools/parts.py` at the repository root to verify the parts and
generate missing designs with SolidCraft CLI. The command preserves edits.
Commit reviewed designs with `.generated.json` and the inventory. Keep
linked parts at their original paths when cleaning a workspace.
