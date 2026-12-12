J65 Graphite  /  Rev E  /  65:1

Use Print/README.md for Graphite fit trials, production and assembly.
The earlier J65-guide.pdf is retained for commissioning and controller
references only. Its mechanical drawings, print list and prices are obsolete.
Use variants/Graphite/J65-Graphite.sc and select the Joint study.
Keep the supplied 5010 360 KV motor, four 6005ZZ and one motor AS5600.

Run python check.py before and after changes. Use python check.py --review
for fast saved-file review. Python 3.10+ and SolidCraft CLI suffice.
For full regeneration use Python 3.12 with requirements.txt, SolidCraft CLI
and PrusaSlicer (analysis version 2.9.7). Run from the repository root
    python variants/rebuild.py --release
Inspect the new build directory and all reports before promoting changed files.
Run python tools/package_print.py --refresh after reviewing replacement meshes.
Run python check.py again. Never send generic analysis G-code to a printer.

Use PlatformIO in Controller (pio run). The environment name j79 is inherited.
RATIO=65 in JointReference.h. Power disabled by default.
Use Controller/README.md for homing and telemetry. Ignore the older PDF’s
second encoder, wiring and center calibration. Measure arm angle externally.
Run python tools/test-duty.py FILE.csv per
one-direction hold. tests/Test-log.csv is a blank template.
Reference links
Amazon ASIN links and observed pack prices are in purchasing/Amazon-US-2026-12-11.csv.
Makerbase V1.0 schematics, manual and examples 3, 7, 9
https://github.com/makerbase-motor/MKS-ESP32FOC/tree/MKS-ESP32-FOC-V1.0
https://www.scribd.com/document/777413072/MKS-ESP32-FOC-V1-0-Manual
Model variant cross-check
https://github.com/makerbase-motor/MKS-ESP32FOC
https://github.com/timschmidt/alumina-firmware/blob/main/docs/BOARD-MATRIX.md
Current amplifier family
https://www.ti.com/product/INA181
SimpleFOC source and license
https://github.com/simplefoc/Arduino-FOC/tree/v2.3.3
