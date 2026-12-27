# Rev N · Slotted encoder mount

[Stage 1 wiring card](stage1.pdf) · [USB test](../../Controller/README.md) · [Native P03](../../Library/J65-RevN-P03-encoder-mount.sc)

Use one V371 with the supplied 3- and 4-pin strips for both testing and
installation. The collars sit against the PCB back inside the slots. Solder
the short tails on the chip side and plug in individual female jumpers from
the rear. The solid Rev M mount has no header clearance.

![Header installation, rear jumper access and USB wiring](stage1.png)

## Fit checks before soldering

- Dry-fit both strips, the board and sockets together. Confirm the board
  seats flat, each socket engages fully and all four screws clear the pads.
  Verify the chip faces the magnet and the nominal 1.5 mm gap through a
  full hand turn. The 17 mm square is the screw pattern.
- The photo estimate uses 13.2 mm between rows. Each 4.6 × 12.3 mm slot
  clears a nominal 2.54 mm strip, with about 1 mm per side for offset.
  The closest wall to a Ø2.55 pilot is 1.075 mm. Check it for splitting.
  Adjust `headerPitch` in P03 if the actual spacing differs.
- Wire one sensor for Stage 1. Check DIR separately as shown on the card.
  A required local DIR ground link is additional to the four long leads.

## Both shoulder drives

![Native SolidCraft view of both encoder routes and the teal controller reservation](routes.png)

Use **four 500 mm female-to-female jumpers per drive**. Allow 30 mm of
free wire beyond each modeled path for service. Check usable wire between
the plastic sockets. Secure slack to the stationary frame away from moving
parts. The routes assume fixed support and 10 mm bends.

| Rounded path in mm | VCC | GND | SDA | SCL |
| --- | ---: | ---: | ---: | ---: |
| J1 | 378.5 | 406.4 | 385.6 | 372.9 |
| J2 | 406.4 | 378.5 | 372.9 | 385.6 |

The eight routes run from the backs of assumed 14 mm socket housings to
a provisional 50 × 40 × 18 mm controller envelope centered at
(−160, 0, 145) mm on the fixed base. Final pin locations, support clips,
solder joints and signal quality remain unverified. Both sensors use
address `0x36`. Keep them on separate buses or a multiplexer for simultaneous
use. Stage 1 tests one sensor only. Motor leads are outside this estimate.

## Reproduce the preview

Run `python tools/printed_arm.py --cad-only` if the ARC-07 stage is missing
or its source geometry changed. Run `python tools/rebuild.py --encoder`.
Open `cad/ARC-07-RevN.sc` under the printed preview path. Keep its linked
folders together. Check `jumpers.csv` and `P03-encoder-mount.stl` there.
Rev M remains the sealed baseline. The STL under Print is the solid mount.

SolidCraft 0.75.0 checked the 41 actuator poses and the two mounts,
connector envelopes and routes against the arm at 14 poses. No overlaps
were found in that selection. The separate full-arm STOW check timed out
with overlap reports inside imported servo models. This is a fit prototype.

At the Rev M P03 settings (PrusaSlicer 2.9.7, fit-shell, 0.28 mm, 4 walls,
5% PETG), the extra slot perimeters raised the estimate from 4.89 to 4.94 g
per mount. Time fell from 31:57 to 31:15. No new fastener sizes.

## Rebuild the card

Edit the [WireViz leads](stage1.yaml) and [LaTeX board views](stage1.tex).
Use [WireViz](https://github.com/wireviz/WireViz), Graphviz with PDF output,
pdfLaTeX with TikZ and Poppler. Put standalone Graphviz ahead of bundled CAD
copies on PATH. Run from the repository root.

```sh
uvx wireviz -f g -o build/wiring docs/wiring/stage1.yaml
dot -Tpdf build/wiring/stage1.gv -o build/wiring/leads.pdf
cd docs
pdflatex -halt-on-error "--output-directory=../build/wiring" wiring/stage1.tex
pdftoppm -scale-to 1650 -png -singlefile ../build/wiring/stage1.pdf ../build/wiring/stage1
```

Compare the pin labels to the physical boards and `Wire.begin` in
[the firmware](../../Controller/src/stage1.cpp). Check the single-page layout,
then replace the PDF and PNG in this directory. The board views are manual.
WireViz supplies the four-lead diagram in step 3.
