# Rev Q · Encoder fit prototype

[Stage 1 wiring card](stage1.pdf) · [USB test](../../Controller/Commissioning.md) · [Native P03](../../Library/J65-RevO-P03-encoder-mount.sc)

[Install the ESP32](mks-install.pdf) · [Stage 2 wiring card](stage2.pdf) · [MKS and motor checks](../../Controller/Commissioning.md#stage-2--mks-dual-foc-v32-plus)

**Stage 1 uses one ESP32 and one V371 on USB.** Leave the MKS, motor,
battery and motor supply disconnected. Keep the same headers for installation.
Rev M remains the sealed baseline. Its solid P03 cannot accept these headers.

![Header installation, rear jumper access and USB wiring](stage1.png)

## P06 dry assembly

Print the [Rev Q carrier](../../Library/J65-RevQ-P06-magnet-carrier.sc) in PETG,
flat face down, hex up. Reuse Rev O P03, the [Rev P keeper](../../Library/J65-RevP-P06-keeper.sc)
and the installed motor screw. The magnet slides in from the side after printing.

![Magnet slot and two-step hex key](P06-carrier.png)

![Section through the rotating screw, carrier, magnet and two stationary stops](P06-section.png)

The orange carrier turns with the screw above it. The pink magnet faces the
chip below. The teal keeper spans the black PCB screw heads. Its shoulder
catches the carrier if it lifts off the screw when the motor points down.

1. With the motor disconnected, inspect the short bridge over the opening.
   Slide the Ø4 × 2 mm magnet past the narrow entrance into the round seat.
   Stop if the roof sags, the magnet needs force, or it rocks or spins.
2. Fit the printed hex gently into the rotating button screw. A 1.5 mm Allen
   key fits. The printed key steps from 1.28 to 1.44 mm across flats. Reject
   rocking, bottoming or lost motion when reversing. Leave the screw tight.
3. Slip the keeper over the magnet end. Its pilot enters P02. Align the
   four diagonal pads with the four M3 × 6 PCB screw heads on the P03 assembly.
   Fit P03 without forcing it. The screw heads limit lift. The keeper stays
   stationary while the carrier turns.
4. Turn the bell slowly by hand in both directions. Stop for contact, slip
   or binding. On USB only, check for steady `OK` and one smooth AS5600
   revolution per bell turn, including at reversals. Verify diametric
   magnetization and field strength before considering motor power.

The screw crown is assumed 2.4 mm below P02's rear face with a 1.0 mm deep
socket. At those dimensions the magnet starts 1.5 mm from the chip.
The nominal 0.38 mm travel leaves 0.46 mm of key engagement. Check these
on the actual assembly. Magnetic attraction alone cannot establish retention.
This is an unpowered fit trial only.

PrusaSlicer 2.9.7 estimates 0.31 g and 5m32s for Rev Q versus 0.31 g and
6m01s for Rev P at 0.12 mm layers, two walls, 6% gyroid PETG and a 2 mm brim.
No new hardware. The [Rev P PLA trial](../../Library/J65-RevP-P06-magnet-carrier.sc)
on Kate had brim obstruction, possible finger damage and unreliable seating
without the keeper. Do not use a cracked part for motion testing.

## Dry-fit before soldering

![Three- and four-pin headers on the back of the AS5600 board](V371-headers.png)

The [V371 fit model](../../Library/Encoder-AS5600-V371.sc) assumes 0.64 mm
square pins with 6 mm exposed mating length, 3 mm solder tails and 2.54 mm
collars. Confirm with the supplied strips. Solder fillets are omitted.

1. Put the plastic collars of the supplied 3- and 4-pin strips against the
   PCB back. Seat both strips through P03. Fit every adjacent socket together.
   Check the PCB lies flat and all four M3 × 6 heads clear pads and solder.
2. Check the 17 mm mounting square and measure the header row spacing.
   The photo estimate is 13.2 mm. Match `headerPitch` on the board and P03.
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
static fit and five meshes. It omits arm motion and wire measurements.

Run `python tools/rebuild.py --encoder` for the complete preview.
The command rebuilds ARC-07 from source and records the CLI version.
Keep `cad/ARC-07-RevQ.sc` beside the staged library in the reported folder.
Use the **Encoder jumpers** and **Controller** views. The stage includes
`jumpers.csv`, `P03-encoder-mount.stl`, `P06-magnet-carrier.stl`,
`P06-keeper.stl`, `Controller-rail.stl` and
`Harness-eye.stl`. These are prototype exports.

## Rev O reference results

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

For the [installation](mks-install.tex) and [Stage 2](stage2.tex) cards, run
the same two PDF commands from `docs` with `mks-install` and `stage2` in place
of `stage1`. Keep USB at left in both views. Check against the
[V3.2 PLUS reference photos](https://manuals.plus/ae/1005005062262750),
[meter guidance](https://www.fluke.com/en-sg/learn/blog/electrical/what-is-continuity)
and [firmware pins](../../Controller/src/Stage2.h). Replace the reviewed PDF
and PNG pairs in this directory. The assembly guide embeds the PDFs.
