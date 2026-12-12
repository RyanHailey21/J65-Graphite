# Compact65 structural analysis

Use [FieldCraft 0.10.1](https://github.com/tangency-labs/fieldcraft/releases/tag/v0.10.1)
for structural analysis and [TopOpt 0.13.0](https://github.com/0ndrec/solidcraft-topopt/releases/tag/v0.13.0)
inside SolidCraft 0.62.0 for topology studies. Release archives were checked
against the publishers' SHA-256 digests. The [old solver results](historical.md)
remain for comparison. No project-specific solver is needed.

## P08 at 5 N·m

[FieldCraft input deck](P08-5Nm.zip) · [Solve summary and reactions](results/fieldcraft.json)

The fixed mesh contains 33,492 nodes and 137,586 linear tetrahedra for this
revision only. Two CLI solves gave identical VTU files. FieldCraft reports
a maximum nodal von Mises stress of 2.203 MPa at node 22721, on the 20 mm
radius of the shoulder at local z = 6 mm. The integrated half-work from the
displacements was 4.13757 N mm, matching the previous fine-grid solve.
The previous element maximum and this nodal maximum use different stress
recovery. Do not infer a new physical hotspot from the difference.

The load is a single pose with a 131.58 N tangential follower force at
38 mm, opposing track forces and a distributed 199.39 N radial bearing
reaction. Forces and moments balance before constraints. A 3-2-1 datum at
nodes 1, 326 and 163 removes rigid modes. FieldCraft warns about relative
force balance because the net force is nearly zero. The absolute mismatch
is about 3e-11 N. Displacements are relative to those datums.

Solid isotropic PETG, E = 1600 MPa and Poisson ratio 0.38, is an assumption.
The [original mesh and load assumptions](historical.md) still apply.
The comparison checks the solver on the same inputs. It does not validate
contact patches, infill, layer adhesion, creep, axial retention or continuous
load capacity. No axial bearing load was specified.

## Repeat the fixed case

Run `python tools/review.py --solve` from the repo root. The tool finds
FieldCraft 0.10.1 on PATH or in the local Windows installation. Set
`FIELDCRAFT_CLI` to override. It verifies the archive and the resulting
VTU against the saved SHA-256 hashes before replacing the figures and PDFs.
The mesh and explicit loads are fixed. The plotting commands live in
[plots.json](plots.json). See the [stress report](P08-stress.pdf).

For geometry changes, export a fresh STEP from SolidCraft, remesh, redefine
the bearing and contact loads and check mesh convergence. FieldCraft 0.10.1
reads SolidCraft format through 81. The current assembly is format 89.
STEP import was checked against all 144 bodies including P08. The fixed case
uses the prior fine mesh, independent of this STEP import.

## TopOpt in SolidCraft

Open a working copy, select P08 Cycloid as the design body and select PETG.
The local prepared copy in build/maintained/P08-TopOpt.sc already has this
selection. TopOpt was tested through its design-body command. No optimization
or geometry replacement has run. Restart SolidCraft if the panel is missing.
Before optimizing, preserve the lobe profile, bearing seat and shoulder,
follower bores, bridge clearance and mating faces. Define multiple load
positions and supports explicitly. Recheck proposed changes in FieldCraft
and through the full CAD release process before promotion.
