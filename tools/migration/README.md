# Reproduce the printed ARC import

The [source at da6bff2](https://github.com/RyanHailey21/arc-engineer-arm/tree/da6bff2)
builds parts procedurally. It has no saved feature tree to import. This adapter
targets that printed configuration and the Rev M mounts. No legacy CAD software
is needed to work on the converted arm.

For a one-time replay, use Python with CadQuery 2.7.0, the source project's
FreeCAD 1.1 launcher and SolidCraft CLI 0.67.1. With a clean source checkout and
no existing `build/arm-import` folder, run from the repository root

```
python tools/migration/migrate.py ../arc-engineer-arm
```

The exporter records group frames, interfaces, task poses and part-local solids.
Matching parts share a definition. The translator recovers sections as SolidCraft
sketches and extrusions. For varying sections it traces source operations in
memory and replays cuts, joins, rounds and chamfers. The left gusset needs a
specific fillet order. The two JSON recipes apply the Rev M mounting features.

Each custom design must pass a two-way Boolean difference check against its
source within 0.001 mm³. The purchased parts retain their source envelopes.
Results stay in `build/arm-import/translated`. They never replace the active
library, the sealed hardware or the original ARC checkout.
