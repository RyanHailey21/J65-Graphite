J65 engineering workflow

Run python check.py -q before and after edits with Python 3.11+ and Git.
The check regenerates the recipe, compares saved interfaces, verifies mesh
hashes, recorded motion, print events, physical records and firmware defaults.
It writes build/rev-<revision>/manifest.json. GitHub Actions attaches that
record to the run identified by commit SHA. Text hashes use LF newlines.
Machine G-code is identified by its exact SHA-256 and stays local.

Changing the design

1. Advance REVISION and write the intended CHANGE in cad/drive.py. Keep
   existing P numbers. Edit geometry and materials in Library/. Advance only
   changed part filenames and update PRINTED. Update cad/materials.py for
   intended material changes. Keep cad/make.py limited to layout and motion.
   Refresh affected linked modules in SolidCraft. Never patch a generated file. Use python tools/rebuild.py
   to stage a numbered preview in build/. Inspect its timeline and motion.
2. Run python tools/rebuild.py --release with SolidCraft CLI, Python 3.12
   with requirements.txt and PrusaSlicer. Inspect STEP, SC, the interference
   sweep, seats, curvature, contact, trials and analysis paths before replacing
   the matched cad, Print and reports outputs. Refresh the native image and
   fit estimates separately. Never dispatch analysis G-code.
3. Run python tools/parts.py --refresh after promotion, then
   python -m tools.revision --seal after review. The same revision cannot
   be resealed with different geometry. Start a fresh Print/STATUS.md with
   the new revision, design SHA-256, table header and end marker. Reset
   tests/physical.csv to its header. Git retains prior evidence. Run the
   offline checks and python check.py --review before publishing.

Recording a build

Use the sliced and sent commands in AGENTS.md for actual jobs. Include each
P number in the filename separated by hyphens. Add operator findings to
Print/STATUS.md. Preserve retries. Only mark Finished after confirmation.
Use the revision letter and a sequential build number, such as F-01.
For a complete print record use the applicable full hashes
separated by spaces in the evidence field, one per completed plate.

For a bench observation save raw data in tests/data/ and run
    python -m tools.revision --record BUILD YYYY-MM-DD TEST RESULT "OBSERVATION" tests/data/FILE
RESULT is pass, fail or inconclusive. Use a separate test name for fit,
retention, moving load, hold, temperature or wear. Commit the evidence and
tests/physical.csv together. A print pass alone never qualifies the joint.

Commissioning

Follow Controller/README.md. Use PlatformIO in Controller (pio run).
Keep power disabled. Verify current sensing, protection and actual wiring.
Use independent angle measurement. tests/Test-log.csv is a blank template.
Run python tools/test-duty.py FILE.csv for each single-direction hold.
