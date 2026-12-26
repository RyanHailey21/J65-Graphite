# Prusa release sets

Open [Actions → Prusa release sets](https://github.com/RyanHailey21/J65-Graphite/actions/workflows/prusa-release.yml) and select **Run workflow** on `main`.

1. Enter the registered revision exactly, for example `ARC-07`. GitHub's revision field accepts text so new configurations work without changing a dropdown.
2. Check any combination of CORE One, MK4, MK4S and single-tool XL. Choose PETG, PLA or both, then 4%, 10% or both. All four printers and both options are selected by default.
3. Leave **Append approved sets** off for review. The summary shows estimated time and mass. Download the run artifact within 14 days. Each ZIP contains a checklist, checksums, G-code, editable projects and previews for one selection.
4. After approval, rerun on `main` with **Append approved sets** checked. Only missing, approved ZIPs are attached to the registered draft or prerelease. Existing files must match. A full 16-set run also attaches the release-wide checksum file. Partial selections keep their own checksum file in the review artifact.

This workflow packages already sliced plates. It leaves the release title, notes, visibility and Latest designation alone. It never sends files to printers. Review artifacts inherit repository access even when the release is a draft. Only stage inputs suitable for that audience.

## Register another revision

Follow [the ARC-07 example](ARC-07/prusa.json). Register a revision through a reviewed data change under `Print/<revision>/`. No edits to Actions YAML or Python are needed for the same print conventions.

1. Create a draft or prerelease with a unique tag. If the tag already exists, it must be a lightweight tag pointing to the source commit. For a draft awaiting tag creation, set its target to the full source commit SHA. Record the numeric GitHub release ID, tag and commit in `prusa.json`.
2. List groups and plate names in print order. Use `default` for the group without a filename label. Give each plate a unique name. Update the piece count, safety and assembly notes and guide path for the revision.
3. Attach reviewed group ZIPs to the registered release. List the paths to their SHA-256 manifests in `sources`. Include one line per group ZIP and one per G-code file, with the lowercase digest, two spaces and the filename. The ZIP digest covers projects and previews. Commit the manifests and configuration through review.
4. Run review with all intended combinations. Inspect the packages and copy the reviewed artifact's `Complete-SHA256SUMS.txt` to `Print/<revision>/Complete/Complete-SHA256SUMS.txt` through a PR. For incremental approvals, merge entries by filename and sort them. Use LF line endings. Only then enable append. A changed digest requires renewed review.

### Input naming

A revision such as `ARC-08` uses the filename prefix `ARC08`. These examples illustrate the naming convention for one MK4S selection.

- Group ZIPs use `ARC08-Base-MK4S-PETG-I4.zip` or `ARC08-MK4S-PETG-I4.zip` for the default group.
- Inside the ZIP, use `ARC08-MK4S-HF04-PETG-I4-Ribbed-deck` with each of the extensions `.gcode`, `.3mf` and `.png` at the archive root.
- The result is `ARC08-Complete-MK4S-PETG-I4.zip`. Only selected combinations need source files.

Use `COREONE` and `MK4S` with `HF04`, or `MK4IS` and `XLIS` with `04`. Keep PrusaSlicer ASCII G-code with printer and nozzle checks, two walls, gyroid, normal-mode time and filament mass. The [original ARC-07 workflows](https://github.com/RyanHailey21/J65-Graphite/tree/49382d53f885c2c674046a0a4455baafe4af7a0d/.github/workflows)
and [slice scripts](https://github.com/RyanHailey21/J65-Graphite/tree/49382d53f885c2c674046a0a4455baafe4af7a0d/tools)
remain in Git history with the [plate archive](https://github.com/RyanHailey21/J65-Graphite/tree/49382d53f885c2c674046a0a4455baafe4af7a0d/Print/ARC-07)
and [mesh fixtures](https://github.com/RyanHailey21/J65-Graphite/tree/49382d53f885c2c674046a0a4455baafe4af7a0d/tools/fixtures/arc07)
for reproduction. The current workflow assembles
reviewed group archives. It does not generate new group slices.
