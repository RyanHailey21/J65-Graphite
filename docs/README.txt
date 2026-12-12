J65  /  Rev E  /  Pure cycloidal actuator
Read J65-guide.pdf pages 5 and 6 first. Print the two trial files flat, using
your own calibrated PETG settings. Do not scale. Use the complete J65 set.
P01, P04, P07, P08 and the controller ratio changed from J119.
5 N·m continuous remains a target. No physical measurements or purchases made.
Do not order the controller on the strength of price alone. Verify sensing
range, board pinout and thermal limits. The 10 mΩ gain 50 setup fails the screen.
The Amazon sheet carries earlier prices. Verify stock and shipping at checkout.

Open J65.sc in SolidCraft, study Joint. P01 through P10 are print files in mm.
The STEP includes reference solids for purchased parts. Keep wiring and guards
clear of the arm. Verify motor and magnets against the assembly guide.
The output has limited travel. The trial is a fit screen only.

Run from the project root in a separate working copy. Use UTF-8 on Windows.
python cad/make.py
solidcraft-cli run cad/J65.json --save J65.sc --out cad/J65.step --json-out reports/measure.json
solidcraft-cli run tests/J65-test.json --in J65.sc --results --json-out reports/Motion.json
python tools/curvature.py
python tools/quick.py
python tools/print.py
python tools/verify.py
python tools/coupon.py
python tools/validate.py
bash tools/slice.sh
python tools/paths.py
python check.py --live
Refresh reports/Curvature.txt and reports/Results.txt from curvature and validate output.
The recorded STEP and mesh analyses predate the appearance update.
Change topology, numeric profile and motion links together. Use PrusaSlicer
2.8.1 on PATH and the default 200 mm bed. The profile is for geometric
analysis ONLY. Never send analysis G-code to a printer. Select the correct
machine, PETG temperatures and printer profile in your own slicer.
Use PlatformIO in Controller (pio run). The environment name j79 is inherited.
RATIO=65 in main.cpp. Both compile checks passed. Power disabled by default.
Read pages 3 and 4 before wiring. Run python tools/test-duty.py FILE.csv per
one-direction hold. tests/Test-log.csv is a blank template.
Reference links
Amazon ASIN links and observed pack prices are in the workbook and CSV.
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
