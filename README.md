# J65 Graphite · 65:1 PETG robot joint

[Prototype print status](Print/STATUS.md) | [Print instructions](Print/README.md) · [Pin gauge](Print/trials/Pin-fit.stl) · [SolidCraft](variants/Graphite/J65-Graphite.sc) · [STEP](cad/J65.step) · [Finish options](variants/Graphite/README.md)

[30-second team video](media/J65-Graphite-Assembly.mp4) · [Exploded animation](media/Exploded.gif) · [SolidCraft render](media/Graphite-SolidCraft.png)

![Graphite assembly](media/Graphite-SolidCraft.png)

In SolidCraft, show the **Axial stack** exploded view and select the saved
**Assembly overview** camera. Return to assembled placement and the home
camera before playing **Joint**. The nine groups illustrate how the parts
fit together. See the print instructions for physical assembly.

The native ray-traced exterior image hides the 30 internal 625ZZ bearings
to fit the renderer's triangle budget. The model includes all 156 bodies.

**Start with the three fit trials.** The [Print folder](Print/) contains the full
matched set of 10 production meshes. Graphite has 66 steel track pins, six
axles supported at both ends and a centered eccentric bearing. Keep old
versions separate. The original printed-contact design is in commit c375209.

[Manual homing and firmware](Controller/README.md) · Graphite uses one
motor AS5600. Align the P04 and P10 triangles by hand, hold still and send
`HOME` after every reset. Joint position is an estimate. This configuration
cannot detect gearbox slip. Power remains inhibited.

Upgrading from the two-encoder baseline `7648928` requires replacing P04
and P10. Omit P05, the output board and magnet, and both M3 × 25 screws.
The historical AS5600 pack below supplies one spare.

## Iterate in SolidCraft

Use the existing Graphite tab and **Joint** study. Save before CLI review.
Keep reproducible changes in the generator and palette.

| Command from the repository root | Scope |
| --- | --- |
| `python tools/team_video.py` | Rebuild the MP4 and GIF in build/ using SolidCraft CLI and FFmpeg with libass and libx264. Set FFMPEG to the executable if needed. |
| `python check.py` | Offline generator, appearance, recorded evidence, mesh hashes and firmware checks |
| `python check.py --review` | SolidCraft timeline and 41 poses on the saved assembly, without collisions |
| `python check.py --live` | Full interference sweep plus offline checks |
| `python cad/iterate.py paint` | Stage appearance edits under build/ and verify geometry is unchanged |
| `python variants/rebuild.py` | Stage a fresh Graphite assembly and check its motion |
| `python variants/rebuild.py --release` | Regenerate STEP, interference, meshes, trials, engineering and slicing reports |
| `python tools/package_print.py` | Verify and package the matched print set under build/ |

### Compact65 experiment

[Design review](variants/Compact65/views/Compact65-review.pdf) · [P08 stress](variants/Compact65/fea/P08-stress.pdf) · [Reproduction notes](variants/Compact65/README.md)

| Command | Result |
| --- | --- |
| `python tools/review.py` | Rebuild both reports from saved evidence with pdfLaTeX |
| `python tools/review.py --solve` | Replay the fixed FieldCraft case and verify the solution before refreshing figures and reports |
| `python variants/Compact65/compare.py --release` | Build both designs under `build/` and run the geometry screen and both slice comparisons |

See [rebuild notes](docs/README.txt) for dependencies and commissioning.
The [hardware estimate](purchasing/Amazon-US-2026-12-11.csv) from December 11,
2026 was $89.14 for whole packs, above the $60 goal. Supplied motor, tools,
consumables other than PETG, taxes and freight are separate. Verify prices,
delivery and controller headroom before ordering. Continuous 5 N·m duty
and physical fit remain unverified.

## Controller selection

Run `python headroom.py` for the sensitivity comparison over the moving efficiency table.
For measured data, pass both `--v-per-a` and `--swing` followed by their positive values.
Use the largest absolute measured slope and the smallest available linear voltage swing
across both channels and polarities, allowing for measurement uncertainty and offset.
The calculation caps swing at 1.30 V and current at the firmware design guard of 4.9 A.
The actual commissioning limit remains 0.5 A with power disabled.

At 65% assumed efficiency, the moving estimate is 4.461 A. The largest modeled sensitivity
at that current is 0.291 V/A before transient margin. With a 10 mΩ shunt the
[TI device table, page 3](https://www.ti.com/lit/ds/symlink/ina181.pdf) gives these options.

| Amplifier | Gain | Sensitivity | Swing needed | Sensing ceiling |
| --- | ---: | ---: | ---: | ---: |
| INA181A2 | 50 | 0.50 V/A | 2.231 V | 2.60 A |
| INA181A1 | 20 | 0.20 V/A | 0.892 V | 6.50 A |

Prefer a verified A1 assembly at the same price if available. The schematic and example
disagree. Neither establishes what is fitted. Reject the 0.50 V/A option for this target.
Do not substitute a lower software gain for physical verification. A 0.20 V/A board
would still exceed the 4.9 A guard at 55% efficiency. The current proxy assumes compatible
phase-current and torque conventions. Check actual torque per amp, peak excursions and
thermal limits separately. Record board revision, shunt, amplifier, measured channel
slopes, offsets, polarity, phase mapping and protection checks with each test.
Use independent instrumentation for hold and stroke qualification. The old
guide's output encoder, centering and serial instructions are obsolete.
