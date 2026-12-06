# print-qa-gate

Volunteers who print assistive devices get STL files of mixed quality. A bad file wastes filament or
gives a weak part, and the person who prints it is often not the person who designed it.
`printgate` checks one STL, OBJ, or 3MF file (or a folder of them) against a device profile: mesh health, size,
fit on the print bed, likely inch units, number of separate pieces, and minimum wall thickness.
It prints PASS, PASS WITH NOTES, or FAIL with plain-language text a volunteer can act on.
It never changes the input files.

> A PASS means the file passed these checks. It does not mean the device is safe or fits the user.
> This tool is not a medical device.

## Quick start

Python 3.12 or later. Standard library only, nothing to install.

```
python -m printgate demo                                   # write 10 samples to demo-out/ and check them
python -m printgate check samples/grip_ok.stl --profile utensil-grip
python -m printgate check samples --profile utensil-grip --format html -o report.html
python -m printgate profiles                               # list profiles and limits
python -m printgate generate my-samples                    # write the synthetic samples again
python -m printgate check models --profile general --recursive --all-formats   # sub-folders, OBJ, 3MF
```

Exit codes: `0` every file is PASS or PASS WITH NOTES, `1` at least one FAIL, `2` usage error,
unknown profile, or a profile file that fails validation. `demo` exits `0` even though 7 samples fail
on purpose.

## Sample output

Real output of `python -m printgate demo` (3 of 10 blocks shown):

```
demo-out\grip_notes.stl: PASS WITH NOTES
  [WALL002 warning] Some walls are close to the lower limit.
  What it means: The walls pass, but some are only a little thicker than the minimum.
  What to do: Print with solid walls and full fill. Look for cracks after printing.
  Data: min wall 2.20 mm at face 0 (note below 2.40 mm)

demo-out\grip_ok.stl: PASS

demo-out\grip_thin.stl: FAIL
  [WALL001 error] Walls are too thin.
  What it means: Some walls are thinner than this device type needs. Thin walls can break or fail to print.
  What to do: Ask the designer for thicker walls. Do not print this file as it is.
  Data: min wall 0.80 mm at face 40 (limit 2.00 mm)

10 file(s): 1 PASS, 2 PASS WITH NOTES, 7 FAIL
```

HTML report: one self-contained page with a colored badge per file and no JavaScript. CI builds it
from the demo samples and uploads it as the `print-qa-report` artifact of each
[workflow run](https://github.com/andrew-myers-collab/print-qa-gate/actions/workflows/ci.yml).

JSON report (`--format json`) has one object per file with `file`, `result`, `triangles`, `bbox`
(`[minx, miny, minz, maxx, maxy, maxz]`), `size`, `volume_mm3`, `shells`, `min_wall_mm`, and
`findings`, plus a `summary` with `pass`, `notes`, and `fail` counts.

## Input formats and folders

`check` reads a file by its extension: `.obj`, `.3mf`, or anything else as STL. A folder adds only
`*.stl` files unless you pass `--all-formats`, which adds `*.obj` and `*.3mf`. `--recursive` also
walks sub-folders. Files are sorted by their path relative to the given folder, with `/`
separators. Symbolic links and Windows junctions to folders are not followed, so a link loop cannot hang the run.

OBJ: the reader takes `v x y z` and `f` lines. A face index may be `i`, `i/t`, `i//n`, or `i/t/n`
(only `i` is used). A negative index counts back from the last vertex read so far. A polygon is
split into triangles from its first corner. Other lines are ignored. A file with no `v` or no `f`
line, or with a bad or zero index, is MESH001. Units are taken as mm.

3MF (3MF Core Specification v1.4.0, February 2025): the reader opens the zip, finds the start part
through `_rels/.rels` (relationship type ending in `/3dmodel`), and reads each `<object type="model">`
mesh. Each `<build><item>` gets its `transform` (12 numbers, 3MF row-vector rule). One level of
`<components>` is supported, with its own `transform`. A mirror transform turns the faces back
outward. Coordinates are scaled by the model `unit` (micron, millimeter, centimeter, inch, foot,
meter) to mm. Any zip, XML, or index error is MESH001. A zip entry over 200 MB uncompressed is refused
(MESH001). Objects that are not type `model` are skipped. Components in other files and components
nested deeper than one level are MESH001.
Tested only with zip files that the tests build. Files from real slicers are not tested.

## Profiles

All lengths are mm. Sizes are compared after sorting, so any print orientation is allowed.

| Profile | max_size | min_size | min_wall | warn_wall | max_shells |
|---|---|---|---|---|---|
| utensil-grip | 160, 60, 60 | 40, 15, 15 | 2.0 | 2.4 | 1 |
| key-turner | 130, 50, 30 | 40, 15, 4 | 2.0 | 2.4 | 1 |
| braille-label | 200, 60, 8 | 20, 10, 1.0 | 0.8 | 1.2 | 400 |
| wheelchair-clamp | 120, 80, 80 | 20, 15, 15 | 3.0 | 4.0 | 2 |
| general | 200, 200, 200 | 5, 5, 0.5 | 1.2 | 1.6 | 50 |

These limits are project defaults for synthetic examples, not rules from any standard.

To add a profile, copy `printgate/profiles.json`, add an entry, and pass the file with `--profiles`:

```json
{"profiles": [
  {"name": "cup-handle", "description": "Clip-on handle for a mug",
   "max_size": [120, 60, 40], "min_size": [40, 20, 10], "min_wall": 2.5, "warn_wall": 3.0,
   "max_shells": 1, "wall_samples": 2000}
]}
```

Fields: `name`, `description`, `max_size` and `min_size` (3 numbers each), `min_wall` (> 0),
`warn_wall` (>= `min_wall`), `max_shells` (integer >= 1), `wall_samples` (optional, default 2000),
`max_overhang_share` (optional, 0 to 1, turns on OVER001; no built-in profile sets it).
A bad profile file stops the run with exit code 2 and one of these IDs:
PRO001 missing field, PRO002 wrong type or range, PRO003 a min size above the max size, PRO004
`warn_wall` below `min_wall`.

## Checks

| ID | Severity | Title | What to do |
|---|---|---|---|
| MESH001 | error | The file cannot be read. | Download or export the file again. Then run the check again. |
| MESH002 | error | The surface has holes. | Ask the designer for a fixed file. You can also fix it in a free model repair tool. |
| MESH003 | error | Some surfaces meet in a bad way. | Ask the designer for a fixed file. You can also fix it in a free model repair tool. |
| MESH004 | error | Some surfaces face the wrong way. | Fix the file in a model repair tool so that all surfaces face outward. |
| MESH005 | warning | Some surfaces have no area. | Usually no action is needed. Fix the file if the print shows defects. |
| MESH006 | error | The part is inside out. | Flip the surfaces in a model repair tool, or ask the designer for a new export. |
| SIZE001 | error | The part is too large for this device type. | Make sure you picked the right profile. Ask the designer for a smaller version. |
| SIZE002 | error | The part is too small for this device type. | Make sure you picked the right profile and units. Ask the designer for the correct size. |
| SIZE003 | error | The part does not fit on the print bed. | Use a larger printer, or ask the designer for a file split into smaller parts. |
| UNIT001 | warning | The file may be in inches. | Scale the part by 25.4 in the printer software. Then check it again. |
| WALL001 | error | Walls are too thin. | Ask the designer for thicker walls. Do not print this file as it is. |
| WALL002 | warning | Some walls are close to the lower limit. | Print with solid walls and full fill. Look for cracks after printing. |
| SHELL001 | warning | The file has more separate pieces than expected. | Make sure each piece is meant to be there. Remove extra pieces before printing. |

Optional check, only when the profile sets `max_overhang_share`:

| ID | Severity | Title | What to do |
|---|---|---|---|
| OVER001 | warning | Parts of the model hang in the air. | Print with supports, or ask the designer for a version that needs fewer. |

OVER001 method: for each of the six axis directions taken as "up", the overhang area is the sum of
the areas of faces whose unit normal `n` has `n . up < -cos(45 degrees)`, leaving out faces within
0.01 mm of the lowest point in that direction. Share = overhang area / total area. The lowest share
over the six directions is used. The check fires when it is above `max_overhang_share`. JSON adds
`overhang_share` (0 to 1) only when the profile sets the field. The share counts all faces, also
faces inside overlapping solids. The check does not plan supports and does not model bridges.

Technical meaning: MESH002 = open edges (an edge used by 1 face); MESH003 = non-manifold edges
(3 or more faces); MESH004 = two faces walk one edge the same way; MESH005 = area < 1e-9 mm2 or two
welded corners equal; MESH006 = closed and consistent but signed volume < 0. The full "What it
means" text for each ID is in `printgate/messages.py`.

Result: FAIL if any error, PASS WITH NOTES if only warnings, else PASS.

## Wall thickness method and its limits

1. Corners are welded on a 1e-5 mm grid.
2. Faces are sampled with stride `ceil(n / wall_samples)`.
3. For each sampled face, a ray starts at the centroid, moved 1e-4 mm inward, and runs along the
   inward normal (taken from the winding order).
4. The nearest hit on any triangle (both sides count, Moller-Trumbore test) within
   `L = 2 * warn_wall` is the local wall thickness. A uniform grid of cell size `L` gives the
   candidate triangles.
5. No hit within `L` counts as thick enough. `min_wall_mm` is the smallest hit, or `null`.

Limits: the ray only measures straight through the part along the face normal, so a thin feature hit
at a steep angle can read thicker than it is. Sampling can miss a small thin spot on a dense mesh.
The check does not run when the surface has holes (MESH002) or bad edges (MESH003), because the
inside of the part is not defined there. On an inside-out file the rays point outward and usually
find nothing.

## Design notes

- Binary STL is detected when the file size equals `84 + 50 * count`; anything else is read as
  ASCII `vertex` lines. A truncated binary file therefore fails as MESH001.
- Edges are keyed by (lower id, higher id) and count uses and walk direction per face. A face with
  two equal welded corners is counted as degenerate and left out of the edge and piece counts.
- Pieces (shells) are a union-find over faces that share an edge.
- Size, bed, and inch checks compare sorted extents, so a part may be turned 90 degrees in any way.
- UNIT001 fires when the part times 25.4 fits `max_size` and its longest side is below `min_size[0]`.

## Samples

`samples/` holds the synthetic files that `generate` writes (tubes use 48 segments):

| File | What it is | Expected IDs (utensil-grip) |
|---|---|---|
| grip_ok.stl | tube, outer 30, inner 20, length 100 | none (PASS) |
| grip_thin.stl | wall 0.8 | WALL001 |
| grip_notes.stl | wall 2.2 | WALL002 |
| grip_open.stl | one end triangle removed | MESH002 |
| grip_inches.stl | grip_ok scaled by 1/25.4 | SIZE002, UNIT001, WALL001 |
| grip_huge.stl | length 400 | SIZE001, SIZE003 |
| grip_flipped.stl | all faces reversed | MESH006 |
| fin.stl | 20 mm cube with a two-sided fin on one edge | MESH003, MESH004, SIZE002 |
| two_parts.stl | two 20 x 20 x 60 bars, 10 mm apart | SHELL001 |
| ascii_cube.stl | ASCII 20 mm cube | SIZE002 (PASS under `general`) |

## Tests

```
python -m unittest discover -s tests -t .
```

70 tests cover the reader, mesh checks, size rules, the ray test and grid, profile validation,
report formats, the plain-text rules for messages, every sample, exit codes, and folder order,
then OBJ and 3MF input, recursive folders, and the overhang check (`tests/test_round1_*.py`).
One test is skipped on a system that cannot make symbolic links.

## Limits

- Input is STL, OBJ, or 3MF. 3MF files from real slicers are not tested. No other formats.
- No repair, slicing, or support planning. Overhang share is a simple area ratio, and only when a profile sets it.
- No strength, load, safety, or fit claims. No judgment of clinical fit.

All data in this repository is synthetic.

## License

MIT. See `LICENSE`.
