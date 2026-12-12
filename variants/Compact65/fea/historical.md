# Historical Compact65 check with the retired custom solver

**Decision.** Keep the 2 mm shoulder for fit evaluation. This calculation does
not establish a minimum safe thickness, an axial retention rating or a continuous
5 N·m rating. Test bearing fit and retention before further thinning.

## Results at 5 N·m output

SolidCraft 0.62.0 ran the project-local WebAssembly component via plugin.run.
This solver is retired. See [the maintained workflow](README.md). SolidCraft supplies a read-only P08 volume check and
the execution host. Python generates the mesh and loads from the design
equations before compilation. Rust assembles and solves the 3D elasticity
system and evaluates von Mises stress inside the host. No global plugin was
installed. The existing visual review predates these results.

| Case | Tetrahedra | Disc max MPa | Shoulder max MPa | Shoulder p95 MPa | Root p95 MPa | Energy N mm |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [0 coarse](results/result0.json) | 26,598 | 2.155 | 1.926 | 1.348 | 1.198 | 3.592 |
| [1 medium](results/result1.json) | 66,336 | 2.205 | 2.144 | 1.426 | 1.266 | 3.910 |
| [2 fine](results/result2.json) | 137,586 | 2.311 | 2.284 | 1.496 | 1.304 | 4.138 |
| [3 half-width loads](results/result3.json) | 137,586 | 3.646 | 2.287 | 1.499 | 1.305 | 4.365 |

The maximum occurs near the loaded follower opening in both fine cases.
Halving the patch widths raises the disc peak by 58%. Exact contact stresses
cannot be inferred from these smoothed forces. The separate Hertz proxy
in the design audit describes a different, much more localized mechanism.
The medium-to-fine shoulder peak increases 6.5%. Even the fine grid has
only four elements through the lip. Peak stresses are still mesh sensitive.
No safety factor is assigned.

## Model and load path

- Isotropic solid material using the existing project assumptions E = 1,600 MPa,
  Poisson ratio 0.38. No explicit printed roads, infill, creep, thermal
  softening, anisotropy or fatigue. This is not the 15% infill print.
- Origin at the bearing center, CAD coordinates (0.5, 0, 27.5) mm. Disc faces
  at local z = ±8 mm. The 47 mm bearing seat ends at z = 6. The shoulder
  spans radii 20 to 23.5 mm at z = 6 to 8. Root statistics include element
  centroids within 2 mm of the seat corner. Percentiles are volume weighted.
- One static pose. A single follower at y = 38 mm applies 131.58 N along
  negative X over a centered 12 mm band. This gives +5,000 N mm about Z.
  Track forces use inward generating normals, with relative weights from
  positive closure at an assumed rotation of 0.0062 rad and 0.18 mm relief,
  scaled to exactly -5,000 N mm. Gaussian surface weights use nominal
  widths of 1.65 mm at the window and 1 mm at the pins. These are prescribed
  distributed loads, not a nonlinear contact solution.
- The bearing balances the two force systems through radial cosine pressure
  over half the bore, z = -6 to +6. The resulting 199.39 N depends on the
  assumed load sharing. The 237 N drive estimate elsewhere assumes 65%
  efficiency and is not imposed here. No axial thrust, press fit, bearing
  tilt or preload was specified. The shoulder sees deformation induced by
  radial load only. A retention check requires a separate axial load case.
- Four-node linear tetrahedra, free self-equilibrated solid, no artificial
  clamp. The rigid displacement datum is arbitrary. Only strain and stress
  are interpreted. Mesh preparation checks residual force and moment below
  1e-7 N and 1e-6 N mm. Relative linear residuals were below 1e-6.
- Fine volume 73,310.90 mm³ versus native CAD 73,143.62 mm³ (+0.23%).
  Radial differences at the 650 outer nodes against the sampled STEP contour
  were below 0.00016 mm. This checks nodes only, not straight chords.
  [Case 4](results/result4.json) applied a uniform 1 MPa uniaxial stress
  field via equivalent boundary tractions. Peak stress was 1.000007 MPa.
  Half the force-displacement work agrees with integrated strain energy.
  This checks the implementation, not the physical assumptions.
