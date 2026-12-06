# Original comparison and production review

Use v3 `review` to register source frames, capture matched regions, measure
correspondence and attach observations to an edit. Use v2 fixed views and
`compare` for retained coverage checks in existing projects.

- [Original-to-native review](#compare-the-original-with-saved-native-geometry)
- [Coordinates and cameras](#keep-one-source-frame)
- [Measurements and uncertainty](#measure-only-supported-correspondence)
- [Feedback provenance and recapture](#correct-form-from-the-observations)
- [Existing v2 diagnostics](#fixed-production-review-views)
- [Revision coverage preservation](#optional-coverage-preservation-check)
- [Diagnostic capture selection](#compare-design-defects-and-use)

## Compare the original with saved native geometry

`review` opens a saved native revision, renders fixed source views, and writes
`review/current/board.png` and `review/current/review.json`. It does not change
the native, HEAD, revision sequence or GLB. Supply a baseline explicitly when
comparing two native revisions.

```bash
python3 -m pip install -r requirements-review.txt
python3 scripts/produce.py doctor --check-review
python3 scripts/produce.py review --root PROJECT --review-spec PROJECT/review-spec.json
python3 scripts/produce.py review --root PROJECT --baseline BEFORE_ID \
  --candidate AFTER_ID --review-spec PROJECT/review-spec.json --views source-main,side
```

Pillow is an optional host-Python dependency for this command. Blender evaluates
native geometry and camera projection. Existing run, compare, inspect and status
commands do not need Pillow. The doctor lists available codecs; a Pillow build
without WebP still supports PNG/JPEG review and reports WebP as unavailable.
`--candidate` defaults to the starting HEAD;
`--baseline` never silently selects an earlier model. The default view is the
first reference view; explicitly select at most four views. `--out` selects an
external working directory owned by this review, not an immutable revision or
an unrelated directory. The default current pair is replaced only after a
complete capture, measurement and board succeeds. Input masks are retained
once by content digest in `review/resources/` so feedback survives replacement.

Define the source camera, one context region, and the target/protected regions
needed for the edit. Replace the example's digest, dimensions, world-space
camera and region coordinates with project values. `status` supplies the
captured source SHA-256.

```json
{
  "schema": "refas.production.review/v3",
  "lighting": {"center": [0, 0, 0], "radius": 3},
  "render": {"samples": 8, "maxLongEdge": 1024, "materialMode": "clay"},
  "views": [{
    "name": "source-main", "purpose": "reference",
    "frame": {"imageSize": [1600, 1000]},
    "pose": {"frame": 1, "subframe": 0},
    "camera": {
      "projection": "orthographic", "position": [0, -6, 0],
      "rotationQuaternionWXYZ": [0.7071067811865476, 0.7071067811865476, 0, 0],
      "orthoScale": 4, "shift": [0, 0], "clip": [0.01, 100]
    },
    "source": {
      "sourceSha256": "<captured source SHA-256>",
      "canonicalImageSize": [1600, 1000], "framePixels": [0, 0, 1600, 1000],
      "cameraBasis": "authored-estimate",
      "cameraEvidence": "Explain the visible axes, landmarks and remaining ambiguity."
    },
    "grid": {"divisions": [10, 10], "showSourcePixels": true},
    "regions": [
      {"id": "whole", "role": "context", "rectPixels": [0, 0, 1600, 1000]},
      {"id": "opening", "role": "target", "rectPixels": [900, 180, 1490, 800],
       "detail": {"mode": "rerender", "samplingScale": 2}},
      {"id": "rear", "role": "protected", "rectPixels": [100, 450, 700, 970]}
    ]
  }]
}
```

The board retains the whole image with region locators. Matching source,
baseline and candidate crops share the same source extent and display scale;
grids, contour overlays and optional rulers refer to that original coordinate
system. `magnify` enlarges an existing raster; `rerender` samples the same
camera film at 1×, 2× or 4× before cropping. The report records the actual
integer border and source mapping. Include the target's supporting surface or
mating boundary in its region. Cropping retains the camera and common film;
it cannot fit each object independently.

## Keep one source frame

Still PNG, JPEG and WebP originals are decoded once, rotated upright by EXIF
and converted from an embedded ICC profile to sRGB, preserving alpha. The
original file digest remains its identity. Animated sources are rejected;
originals have a 64-megapixel decode budget and WebP files also have a 256-MiB
encoded-file budget. Measure on that canonical upright image: origin at its
top-left, pixel centers at `(x + 0.5, y + 0.5)`, and right/bottom rectangle boundaries
exclusive. A multiview sheet uses `source.framePixels` to select one view; all
regions and points remain absolute coordinates in the original sheet. A frame
crop changes the image origin, not the native model.

`frame.imageSize` owns the complete camera film. Its aspect must match the
selected source frame. `render` owns v3 samples and sizing; omit legacy `--size`
and `--samples` when passing v3 to run or deliver. The renderer preserves the
canonical film aspect even when a reduced raster rounds its two dimensions
differently. Do not use independent X/Y-normalized coordinates for lengths.

Use a fixed `position` and `rotationQuaternionWXYZ`, including roll. For a
perspective camera use `projection: perspective`, `lensMm`, `sensorWidthMm`,
`sensorHeightMm`, `sensorFit: HORIZONTAL` or `VERTICAL`, `shift` and `clip`.
For orthographic cameras `orthoScale` is the vertical world span. The
`reference_space.snapshot_review_camera` helper reads an authored Blender
camera snapshot; it does not calibrate the reference. Use `cameraBasis` and
`cameraEvidence` to distinguish an authored estimate, a source-provided camera
or calibration. Perspective cannot be inferred uniquely from one stylized
view. Preserve plausible uncertainty; do not invent hidden depth.

Use `purpose: diagnostic` without a source for a side, oblique or motion view.
Set its camera and full-frame dimensions explicitly. Declare a pose to compare
the same frame/subframe; omitted pose uses the saved native frame and the
report records it. A changed camera or pose requires recapturing both models
before interpreting a numerical delta.

## Measure only supported correspondence

Annotations are optional; choose them by the quantity to measure. Regions may
overlap and use
`context`, `target` or `protected` roles. A protected region reports changes;
it does not automatically accept the candidate.

| Observation | Input and meaning | Limit |
| --- | --- | --- |
| Silhouette | `silhouette` polygons or a tri-state mask; intersection, missing/excess and known fraction | A matching outline can hide incorrect internal form or depth. |
| Contour displacement | Symmetric mean, p95, maximum and bounded witness arrows in source pixels | Nearest contours are geometric neighbors, not guaranteed matching features. |
| Landmark | Named source point and explicit native datum, control or surface binding | A cage point is not the evaluated skin. |
| Projected length/ratio/angle | `distance2d`, `ratio2d`, `angle2d` from declared landmarks | Single-view length is a projection, not physical size without scale/depth evidence. |
| Scanline spans | Fixed source scanline and separate crossing intervals | Multiple spans remain separate rather than hiding gaps inside one outer width. |
| Through-gap | Explicit visible empty-space region and geometry intrusion | A dark lens, material stripe or blind recess is not a through-hole. |
| Interior feature | Authored source polyline and optional native correspondence | Image lines alone do not certify a crease or a mating surface. |

Polygon masks use `kind: polygons`, `foreground`, `holes`, `unknown` and
`outside: background` or `unknown`. Each polygon is an ordered list of source
pixel pairs. Use unknown for occluded or ambiguous boundaries. A file mask uses
`kind: mask`, a path relative to the specification, its `sha256`, and encoding
`0=background,128=unknown,255=foreground`. It must be a canonical-size grayscale
PNG containing only those exact values; orientation/profile transformations
do not apply to label masks. The captured resource mapping preserves it for
later review and feedback. Either silhouette form accepts `uncertaintyPixels`
to record the uncertainty of an authored boundary; it is added to raster
resolution uncertainty when describing whether a displacement is resolved.

Select at most four target/protected/detail rows per view. The command checks
the 16-megapixel board budget before rendering; it does not silently omit
requested regions. Native captures are limited to one megapixel each, with a
virtual full film of at most 4096 pixels per side and 16 megapixels for a
cropped rerender. Original images may contain up to 64 megapixels. These are
processing limits; they do not constrain native polygon counts.

Native masks use opaque evaluated geometry regardless of authored transparency
or emission. `subject: {objects: ["ExactName"]}` or an exact `collection` selects
the measured object set; surrounding context still occludes it. Without a
subject, visible supported geometry participates, including any modeled floor.
Separate authored appearance capture from the geometry mask when needed.

Use a landmark's `type: datum` with `native: {kind: object-point, object:
"AxleFrame", localPoint: [0,0,0]}` for an axle center. A source point carries
`pixel`, `observation: visible` or `constructed-center` and an honest
`uncertaintyPixels`. Use `control` for cage authoring controls. A `surface`
binding identifies exactly one vertex with a named vertex group and a
`basisTopologySha256` obtained from `reference_space.mesh_topology_sha256`.
Only verified topology-preserving deformation maintains that correspondence.
Subdivision, Boolean or remeshing requires a new binding; the evaluated
silhouette and image comparisons remain available. A camera-ray hit at a
source pixel is not an independently identified correspondence.

An empty candidate against known source foreground has IoU zero. Both empty,
unsupported bindings and undefined contour distances remain unavailable with
reasons. Unknown-mask borders and crop edges are not invented object contours.
Occluded expected landmarks remain visibility mismatches. Changes below source
annotation and raster uncertainty are indistinguishable at that resolution.
`measurementStatus: complete` means requested observations were computed;
reference resemblance still requires visual review. Assembly and function
remain separate observations.

## Correct form from the observations

The production correction sequence and reconstruction decision live in
`SKILL.md`. This section binds an observed difference to its native edit:

1. Record the report's candidate revision as `BEFORE_ID`. Identify the source
   view, ROI and observation: for example, a section is wider by a stated source
   pixel span or a landmark ratio differs beyond its annotation uncertainty.
2. Run the correction script with the report as feedback and an `--intent`
   naming the affected native controls and relationships to preserve.
3. Capture the new native with `review --baseline BEFORE_ID` and the same spec.
   Target and protected deltas then share source coordinates, camera and pose.

```bash
python3 scripts/produce.py run --root PROJECT --script CORRECTION_SCRIPT \
  --feedback PROJECT/review/current/review.json \
  --intent "correct the observed form difference; preserve the accepted junction" --views ''
python3 scripts/produce.py review --root PROJECT --baseline BEFORE_ID \
  --review-spec REVIEW_V3_JSON
```

Feedback captures the small report and required annotation resources, without
board or render duplicates. Its project, source and native bytes must match the
edit input. Restoring identical native bytes is allowed and records both
revision IDs; a different input needs a new review. Changing the source frame,
camera, pose or annotations creates a new comparison basis: recapture both
models, and retain historical measurements under their original spec. Review
output does not change an approval state.

## Fixed production review views

Use a review specification when a geometry change could move the automatically
framed camera or lights. Keep the same file for the compared revisions. Define
positions and targets in the asset's world coordinates and units.

```json
{
  "schema": "refas.production.review/v2",
  "views": [
    {"name": "front", "position": [0, -2, 0.15],
     "target": [0, 0, 0.15], "orthoScale": 0.84}
  ],
  "lighting": {"center": [0, 0, 0.18], "radius": 0.48},
  "background": [0.8, 0.83, 0.88],
  "transparent": true
}
```

```bash
python3 scripts/produce.py run --root PROJECT --script EDIT_SCRIPT \
  --intent "correct the visible defect" --review-spec REVIEW_JSON
```

The specification supports 1–12 uniquely named orthographic views. Names contain
lowercase letters, digits and hyphens, starting with a letter. `orthoScale` is
the vertical span in world units. The square image size and sample count remain
the CLI's `--size` and `--samples`; hold them constant too. `lighting.center`
and `lighting.radius` fix the three-area-light rig's location, scale and energy.
`background` is a linear RGB world colour; `transparent` controls film alpha.

A native iteration defaults to one hero view; delivery defaults to hero and
side. A review file requests all its views unless `--views` selects a subset.

Optionally associate a view with a captured source region:

```json
"reference": {
  "sourceSha256": "<the captured source file's 64-character SHA-256>",
  "regionPixels": [6, 47, 380, 399]
}
```

Pixel extents are `[left, top, right, bottom]` in the unchanged source image.
Use actual extents inside that image. The CLI checks source identity but does
not decode the image or calibrate its camera. This association is provenance,
not registration or a likeness score. The render records remain `unregistered`.

The runner copies the exact specification into the revision's inputs, checks
that the worker did not change it, and restores it with that revision. The JSON
must be at most 64 KiB. Unknown fields and non-finite camera values are rejected.
Use `--views front,detail` to select named views or `--views ''` to skip renders.

After `references` adopts a different content set, the previous bundle reports
`stale` without changing its captured views. A new run accepts source-region
bindings only to the active references and captures its own review and outputs.
Restore keeps the current reference set, so restored views can also be stale.
Pass review, view and render flags on each run; settings are not inherited.

Without a specification, the built-in views use Z up, front looking from -Y,
back from +Y, side from +X, top from +Z, and an oblique hero view. These are
diagnostic conventions; align the asset's axes before using them.

Keep geometry evaluation consistent too. Realize Geometry Nodes instances
before review, and match viewport/render modifier visibility and enabled
subdivision levels. The runner rejects these mismatches before export or
observation; fixed cameras cannot compensate for comparing different meshes.

## Optional coverage preservation check

Compare two committed revisions captured with the same transparent review:

```bash
python3 scripts/produce.py compare --root PROJECT --baseline BEFORE_ID \
  --candidate AFTER_ID --view front --regions REGIONS_JSON
```

Declare nonoverlapping top-left pixel rectangles before comparing. Right/bottom
bounds are exclusive. Example for a 512-pixel view:

```json
{"regions":[
  {"name":"edit","role":"target","rectPixels":[0,0,256,512]},
  {"name":"keep","role":"protected","rectPixels":[256,0,512,512],
   "maxChangedPixels":4}
]}
```

Choose tolerances for the task and capture noise; four pixels is not a default.
At least one protected region is required. Alpha >=0.5 defines coverage,
including material transparency. RGB, surface detail, contour displacement and
hidden geometry are unmeasured. The image limit is 1,048,576 pixels.

JSON reports IoU, added/removed pixels and changed bounds.
`decision` uses only protected changed-pixel limits: `protected-regression` or
`within-protected-limits`; an empty whole image is `inconclusive` unless a
protected violation exists. Exit zero means measurement completed. Capture or
source mismatches are errors. No revision, render, baseline promotion or report
file is created. Target improvement, uncovered pixels and whole-asset quality
remain unapproved; inspect the images and native target requirement separately.

## Compare design, defects and use

Select a capture by the unresolved observation. A source-bound view measures
source correspondence; an additional diagnostic camera exposes geometry that
the source camera occludes.

| Question | Capture or query | Observation |
| --- | --- | --- |
| Does a shoulder, recess or rolled edge turn through depth? | Fixed neutral material/light, enlarged ROI and grazing or oblique view | Highlight width and termination, recess return, and occlusion order between surfaces |
| Is an opening intentional or a mesh defect? | Inside/back view, wireframe and `inspect --topology-details` | Boundary edges, winding, loose elements and the corresponding cage location |
| Do connected parts intersect during motion? | Declared poses and `inspect --intersections` with motion samples | Crossings, containment, supported contact and sampled coverage; see [intersection inspection](production-topology.md#inspect-intersections-and-motion) |
| Does a garment fit its target? | Actual target character in rest and deformation poses | Body penetration, armhole collapse and trim attachment; see [garment fitting](production-garments.md#make-the-garment-wearable) |
| Did reduction or export change the asset? | Matched cameras and poses of source, candidate and reopened export | Silhouette, shading, UV/material boundaries and exported motion; see [delivery validation](production-topology.md#reopen-and-exercise-the-deliverable) |

Record each finding with its view or query, object/region, observed defect and
coverage limit. Use `inspect` when an object/frame query answers the question
without a render. Keep source correspondence, geometric condition, sampled
motion and consumer performance as separate observations.
