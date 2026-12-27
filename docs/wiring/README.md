# Rev O · Encoder mount and harness

[Stage 1 wiring card](stage1.pdf) · [USB test](../../Controller/README.md) · [Native P03](../../Library/J65-RevO-P03-encoder-mount.sc)

**Stage 1 uses one ESP32 and one V371 on USB.** Leave the MKS, motor,
battery and motor supply disconnected. Keep the same headers for installation.
Rev M remains the sealed baseline. Its solid P03 cannot accept these headers.

![Header installation, rear jumper access and USB wiring](stage1.png)

## Dry-fit before soldering

1. Put the plastic collars of the supplied 3- and 4-pin strips against the
   PCB back. Seat both strips through P03. Fit every adjacent socket together.
   Check the PCB lies flat and all four M3 × 6 heads clear pads and solder.
2. Check the 17 mm mounting square and measure the header row spacing.
   The photo estimate is 13.2 mm. Adjust `headerPitch` and rebuild if needed.
   The 4.2 × 11.4 mm slots have 0.85 mm corner radii. The minimum nominal
   ligament at an M3 thread increased from 0.85 to 1.30 mm. Check the tapped
   PETG for splitting. Verify the chip faces the magnet and the nominal
   1.5 mm gap through one hand turn.
3. Use 2.54 mm pitch sockets. The slot allows a single 2.65 mm housing,
   but two adjacent bodies wider than pitch may prevent seating. The model
   includes 1.46 mm of socket entry into the plate.
4. Follow the card for DIR. The purple pigtail models the optional return
   to a local insulated GND splice. Leave it out if DIR is already grounded.
   Verify any high or uncertain strap before linking.

## Fixed-base fit study

![Both shoulder encoder routes in SolidCraft](routes.png)

**The controller picture is for fit only.** The
[published V3.2 outline](https://manuals.plus/m/ba1046b387fefa396c4a5dca8aa6f9754089695d0eadaed8ab048f37a4a23849)
is 56.3 × 39.7 × 1.6 mm with four Ø3 holes. The PLUS hole centres, ESP32,
component heights and 2 × 9 bank positions are estimates from the photos.
Check the real board, solder tails, connector access and pin assignments
before fitting. Never wire from the 3D colours. Both sensors use `0x36`.
Simultaneous use requires separate I²C buses or a multiplexer.

![Controller fit, jumper exits, raised rails and cable eyes](controller.png)

Print two identical PETG rails and two eyes. Mirror the rail positions by
turning one 180° about Z. The feet face out across the deck opening.
The preview uses 0.5 mm insulating mounting tape on the four 8 × 4 mm feet,
two 54 × 5 mm seats and two 9 × 6 mm eye bases. Check for flat landings free
of leads and solder joints. Adhesion and retention under load are untested.

Thread the jumpers individually through the eyes before connecting them.
The eight paths below run **between socket backs**. Each includes a 30 mm
service bow and 10 mm bend radii. The optional DIR leg uses a 5 mm radius.

| Free path (mm) | VCC | GND | SDA | SCL | Optional DIR |
| --- | ---: | ---: | ---: | ---: | ---: |
| J1 | 410.2 | 449.5 | 399.4 | 394.3 | 25.3 |
| J2 | 431.2 | 391.3 | 414.9 | 420.2 | 25.3 |

A 500 mm end-to-end jumper with two 14 mm sockets has 472 mm free.
Measure the flexible span. The longest path leaves just 22.5 mm spare.
Shorter runs leave up to 80.7 mm. Secure excess on the fixed side and check
the sweep by hand. Loose stock tails, splice insulation, sag, motor wiring
and signal quality are outside the check. Allow extra length to terminate a
DIR splice.

## Rebuild and checks

Use SolidCraft ≥0.75.0 and uv. For iteration, run
`python tools/rebuild.py --encoder-fit`. The `fit-*` stage includes the
fixed base, drives at their default angles, mount and harness. It checks
static fit and the three meshes. It omits arm motion and wire measurements.

Run `python tools/rebuild.py --encoder` for the complete preview.
The command rebuilds ARC-07 from source and records the CLI version.
Keep `cad/ARC-07-RevO.sc` beside the staged library in the reported folder.
Use the **Encoder jumpers** and **Controller** views. The stage includes
`jumpers.csv`, `P03-encoder-mount.stl`, `Controller-rail.stl` and
`Harness-eye.stl`. These are prototype exports.

SolidCraft 0.75.0 checked the standalone drive at 41 poses. The arm check
compares all 616 solids after reopening and tests 58 arm bodies, both P03s
and the 80 additions against the assembly at 14 poses. It checks deck
contact separately. Imported servo internals remain outside that selection.
Trimesh 5.2.6 checked the three exports for closure, bounds and volume.

At the same PrusaSlicer 2.9.7 fit-shell settings (0.28 mm, four walls,
5% PETG), the extra wall material takes P03 from 4.94 g and 31m15s in Rev N
to 4.96 g and 32m18s. The shared rails and eyes add 9.76 g per arm.
The drive fasteners are unchanged. Allow eight long jumpers, up to two
local pigtails and eight pads cut from one tape specification. No new
fastener sizes or verified pack prices.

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
