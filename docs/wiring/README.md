# Stage 1 · ESP32 and AS5600

[Print the card](stage1.pdf) · [Run the USB test](../../Controller/README.md)

![Board orientation, jumper wiring and DIR check](stage1.png)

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
The middle diagram comes from WireViz.
