# Stage 1 · ESP32 and AS5600

[Print the card](stage1.pdf) · [Run the USB test](../../Controller/README.md)

**Use the same wired encoder for the USB check and P03.** Fit straight male
headers to the ESP32 only. Use four flexible leads with individual female
sockets at the controller end. If using jumper wires, check reach before
cutting off the encoder ends.

![ESP32 headers, permanent AS5600 leads, flush P03 mount, wiring and DIR check](stage1.png)

P03 and the PCB share a mounting face in CAD. The model omits the leads and
solder. Dry-fit first, with the two pad rows facing the open sides between
the posts. Check screw access and clearance to the rotating magnet. Keep
solder off the back and inspect for bridges. If DIR needs a ground link,
join it to the ground lead with an insulated branch away from the magnet.

With power disconnected, secure the wires to the stationary frame so a
tug cannot pull on the pads. Leave the encoder on P03 during the USB test
if already mounted. The MKS shield connection is outside Stage 1.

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
