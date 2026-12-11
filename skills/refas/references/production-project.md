# Native project, input and delivery

Use this guide for scene adoption, reference provenance, object protection,
revision recovery and export settings. `SKILL.md` owns the production sequence.

- [New project and native run](#start-a-new-project)
- [Existing asset adoption](#start-from-an-existing-asset)
- [Starting scene selection](#choose-the-starting-scene)
- [Imported data and manual edits](#preserve-what-the-source-contains)
- [RefAs 1.x adoption](#adopt-an-asset-from-a-saved-1x-project)
- [Reference replacement](#adopt-changed-references)
- [Object protection and concurrency](#protect-an-existing-edit)
- [Read-only observations](#native-observations)
- [Supported scene and output scope](#supported-native-scenes-and-output)
- [Recovery and storage](#keep-source-review-and-recovery-connected)
- [Delivery and animation export](#review-and-deliver)

## Start a new project

Paths are relative to the installed skill root. Use the entry script's absolute
path from another directory and keep the production project outside the skill.

```bash
python3 scripts/produce.py doctor
python3 scripts/produce.py init --root PROJECT --name asset-name --reference ORIGINAL_IMAGE
python3 scripts/produce.py status --root PROJECT
```

Repeat `--reference` for multiple original files; omit it for a text-only brief.
For existing work, use `status` to identify the current native, renders and
retained intent before editing.

The first `run` without an explicit input starts from an empty scene, including
no World datablock. Create the required scene resources. Subsequent runs without
input flags open the saved native before executing the script. The worker
provides `bpy`, importable helper modules and the absolute `REFAS_OUTPUT_DIR`.
Use named objects and controls that subsequent scripts can address.

```bash
python3 scripts/produce.py run --root PROJECT --script BUILD_SCRIPT \
  --intent "build the complete primary form" --review-spec REVIEW_JSON
```

A review specification is optional. Built-in `--views front,side` reframe to
current bounds; they are neither fixed comparison cameras nor source
registration. Use the [review camera specification](production-review.md) for
matched captures. Pass review/view settings on each run. Native output is the
default; `--views ''` skips images.

## Start from an existing asset

Use an existing GLB or separately saved Blender scene as the starting point for
an ordinary production edit. Initialize a project if needed, keeping it outside
the installed skill; include original references when available.

```bash
python3 scripts/produce.py init --root PROJECT --name revised-asset
python3 scripts/produce.py run --root PROJECT --input-glb EXISTING.glb \
  --script EDIT_SCRIPT --intent "refine the requested part while preserving the assembly" \
  --views hero
python3 scripts/produce.py status --root PROJECT
```

Write the edit script with `bpy` operations on the imported scene. Select exact
object names for [protection](#protect-an-existing-edit) before running it.

## Choose the starting scene

| Input choice for `run` | Starting scene |
| --- | --- |
| Neither input flag | Current saved native, or an empty scene before the first revision |
| `--input-glb EXISTING.glb` | Blender scene reconstructed from that self-contained GLB |
| `--input-blend MANUAL.blend` | The separately saved native scene |

Choose at most one explicit input. An explicit asset supplies the complete
starting scene for this run; it is not appended to the current model. Earlier
project revisions remain available for recovery. Omit both flags on subsequent
edits to continue the new native instead of importing the original asset again.

The GLB must embed its buffers and images; external files and URLs are not
captured. The successful revision retains the exact GLB bytes as
`inputs/base.glb`, alongside the edit script and new native. No intermediate
manual `.blend` conversion is required. Use the normal `verify` and `restore`
commands for project integrity and recovery.

`run` keeps the native-output default and only the requested views. Use
`deliver` when the current native is ready for export, or `run --outputs delivery`
when the final edit and export belong together. Read the topology guide for
curve conversion, modifiers and other delivery limits.

## Preserve what the source contains

GLB carries supported glTF scene data; it cannot recover original modifiers,
construction scripts, sculpt history or other authoring data absent from the
file. Inventory the imported geometry, materials, UVs, skin weights, shape keys
and animation required by the edit. Verify those data after export/import;
a native save/reopen checks only the supported production scene.

For a separately edited `.blend`, use Blender's Save As and pass that separate
file to `--input-blend`. Keep stored project revision files immutable. Both
input routes use the production worker's supported scene and output scope.

## Adopt an asset from a saved 1.x project

Use `import-v1` when continuing an asset recorded in a saved RefAs 1.x project.
Choose the intended checkpoint and asset from `.refas/project.json` and its
`.refas/checkpoints/CHECKPOINT_ID.json`. The current old head may contain review
records rather than a model. Select the recorded artifact path for the intended
native scene or GLB.

```bash
python3 scripts/produce.py import-v1 --root NEW_PROJECT \
  --source-project OLD_PROJECT --checkpoint CHECKPOINT_ID \
  --artifact assets/selected.glb --name imported-asset --views front,side
```

The destination must be new and separate from the old project and installed
skill. Select a recorded uncompressed `.blend` with packed textures and no
linked libraries, or a self-contained supported `.glb`. The command
reads the chosen content-addressed checkpoint bytes, checks their size/hash,
captures the source reference and provenance, then creates a new production
revision with real native, GLB and requested render output. Normal Blender,
view, review, size, samples and timeout options apply.

The old project's live asset path may have uncommitted changes. Those changes
are not the selected checkpoint. The importer uses its archived bytes and
preserves the original project. It refuses missing, ambiguous, corrupt or unsafe
selections. Read the retained import report and inspect actual output before
continuing with ordinary `run` edits.

| Selected input | Retained or recreated | Scope to report |
| --- | --- | --- |
| Recorded native `.blend` | Exact input bytes; supported scene reopened and saved through the production worker | Check the worker's supported geometry/material scope; do not infer untested rig, driver, animation or simulation fidelity |
| Recorded GLB | Exact GLB input; a new editable Blender scene from supported glTF data | Original modifiers, construction scripts, sculpt history and other absent authoring data cannot be recovered |
| Source reference | Verified original source bytes and provenance | Generated or inferred sources retain that limitation; no source-camera calibration is established |
| Legacy manifests | Captured provenance and chosen checkpoint/artifact identity | Capturing metadata does not revalidate the old certification system |
| Old project history and approvals | Kept in the unchanged old project | Other checkpoints, review images, journals, gate decisions and certificates are not transferred as new production approval |

The new revision's visual and target-readiness assessments start unevaluated.
Restore preserves its imported artifact and provenance bytes like any other
production revision.

## Adopt changed references

To adopt changed references, pass the complete desired set and the `sequence` returned by `status`:

```bash
python3 scripts/produce.py references --root PROJECT --reference ORIGINAL_IMAGE --reference UPDATED_BRIEF --expected-sequence SEQUENCE
```

The command preserves the model and history. Use `--clear` instead of reference
flags to remove all active references. Identical file contents are a no-op
regardless of paths or order. `status` and `verify` report
`evidenceFreshness.status`: `current`, `stale`, or `no-revision`. `stale` means
the bundle used a different reference content set; its files can retain valid
integrity. Capture a new edit/review against the active sources before accepting
their correspondence.

## Protect an existing edit

Use repeated `--protect-object NAME` flags to reject changes to named objects'
recorded native state and materials. The baseline is the starting scene at its
saved frame, after any explicit asset import and before the edit script. The
check does not exhaust driver or node-group internals, sample other frames, or
measure appearance.

Keep editable Hook modifiers and Child Of constraints when continuing an
assembly. The protected object's record includes its inverse matrices, even
at zero influence. Protect the target separately if its state must stay fixed.
After a pivot edit, reopen and check the driven part at the working pose.

Use `--expected-revision REVISION_ID --expected-sequence SEQUENCE` to require
the revision and active reference state observed before the edit.

For a native Fast/Float Boolean, Blender can enumerate evaluated mesh elements differently each time it evaluates the same edit. The worker keeps the raw indexed observations. When evaluated vertex positions give an exact one-to-one match, the fingerprint uses oriented faces and triangles, edges, material assignments and UV/color values attached to their original vertices or corners. Coincident positions retain the stricter indexed check. Bind features that require persistent vertex or face indices to a stable cage or an explicitly baked mesh. Authored cages and the order and settings of modifiers keep their normal protection. A failed round trip names the affected object and record. Existing saved revisions keep their original fingerprints.

## Native observations

Use a temporary native observation to answer a specific geometry question without making another revision or render:

```bash
python3 scripts/produce.py inspect --root PROJECT --object SleeveLeft --frame 1 --frame 24 --topology
```

To inspect a standalone native before adopting it into a project, replace
`--root PROJECT` with `--input-blend EXISTING.blend`. The same read-only query
uses the original file directly and verifies its unchanged hash; it does not
create a project or copy the model. Its result has `revision: null` and no
project reference-freshness claim. Revision/sequence guards require `--root`.

Omit object selection for a scene overview and frames for the saved frame.
`--topology` adds complete condition counts, including evaluated classic-curve
tessellation; `--topology-details` adds bounded locations. Neither creates a
revision or permanent diagnostic files. See [mesh observations](production-topology.md#inspect-before-choosing-an-operation)
for count, sample and uncertainty semantics.

Add `--intersections` for surface crossings, containment and self-intersection.
An unfiltered query scans the scene; selected objects are checked against the
rest of it. `--intersection-spec` supplies named motion samples and bounded
contact acknowledgements. See [intersection inspection](production-topology.md#inspect-intersections-and-motion)
for geometry coverage and delivery status.

## Supported native scenes and output

Each `run` captures its starting asset, script and supplied render/review options and records fresh outputs together. Pass the desired render, review and export options on each run; prior output options are not implicit defaults. The captured intersection specification is retained across native edits and delivery until explicitly replaced, so editing a part does not silently discard its motion samples or contact regions. Ordinary native edits retain that specification without scanning; supplying a new `--intersection-spec` or requesting delivery runs the inspection. External originals can change without altering their captured historical copies.

Native `run` submissions accept portable scenes with visible meshes and classic `CURVE` objects, explicitly marked construction meshes, editable `LATTICE` control cages and packed still-image textures. Link cages to the scene and keep them enabled and visible in the active view layer; a cage may have `hide_render` set because it is not a renderable surface. Unmarked hidden mesh/curve geometry, disabled or excluded construction sources, text (`FONT`), `SURFACE`, modern hair `CURVES` and object instances remain unsupported; convert or realize them explicitly before submission. Temporary `inspect` queries can describe other object types without approving them for submission.

Delivery is mesh-only and refuses unconverted curves. Use the
[curve conversion recipe](production-topology.md#keep-curve-controls-until-mesh-delivery)
in a recoverable `run --outputs delivery`. A current-frame conversion does not
preserve curve shape keys or geometry animation; bake or rebuild required motion
in a supported mesh representation.

Delivery also rejects every remaining scene `LATTICE`. For a static result, apply the intended deformation at the selected frame and remove the cage in a recoverable edit before delivery. Keep the editable cage in the earlier native revision. This does not automatically bake cage or shape-key animation; resolve required motion deliberately before removing its controls.

Other supported static mesh modifiers stay editable in the native scene and are evaluated for GLB export. Match each modifier's viewport/render visibility and enabled subdivision levels, or apply the intended geometry: inventory and export use the viewport dependency graph, while Cycles uses render settings. For curves, set `render_resolution_u` to `0` (reuse viewport resolution) or match every non-POLY spline's `resolution_u`. Delivery additionally rejects unapplied non-armature modifiers on skinned or shape-key meshes; resolve those before export. Dirty packed textures are refreshed before the native save.

Construction meshes remain in the delivered `.blend`; the GLB contains the evaluated asset without those source surfaces. Static modifier evaluation uses the selected frame and does not bake source-driven animation. A deliverable may have a construction parent only through the explicit `bind_on_surface` relationship; static delivery realizes its evaluated rigid transform. Select construction sources explicitly with `inspect --object` or `--protect-object` when inspecting or preserving them; protecting a host also protects its recorded evaluated shape and modifier target identity.

## Keep source, review, and recovery connected

Each successful production revision retains the editable `.blend`, actual requested renders, script and machine-recorded metadata; approved strict deliveries also retain GLB. If `--require-clear-intersections` finds unresolved or incomplete observations, the command returns exit code 2 with `deliveryBlocked: true` and publishes a complete native-only revision as the current editable checkpoint. Correct that revision and deliver again. This is a retained correction checkpoint, not a failed execution that loses the edit. Other failed or stale runs cannot silently replace the current revision. Blender scripts execute as trusted local code; the runner is not a security sandbox.

Worker scene reports have a 32 MiB read limit at publication and retained-view comparison; control/result JSON and external GLB JSON keep their 8 MiB limit. An oversized scene report rejects publication even if Blender already saved the model. The prior revision and failed-run evidence remain available for recovery.

```bash
python3 scripts/produce.py verify --root PROJECT
python3 scripts/produce.py restore --root PROJECT --revision REVISION_ID
```

`verify` checks recorded artifacts. Resolve missing or changed files before the
next edit. `restore` publishes a prior bundle as a new revision, retaining history
and active references; it can therefore produce a `stale` bundle. Add
`--expected-revision` and `--expected-sequence` to guard against concurrent
changes, then inspect `status`. Hashes establish saved bytes only.

A backend or script failure retains the prior revision. Diagnose and repair the
failed execution; a generated substitute preview is not a production result.

Successful runs retain compact execution metadata. Add `--keep-diagnostics` to a run or delivery only when its raw job and Blender log are needed for debugging. Failed runs retain their log and run-local `blender-tmp/` directory, including native crash files when Blender writes them. Render log markers distinguish entering and returning from rendering and scene switches; a missing completion marker narrows the last operation but does not establish its failure cause. Temporary `inspect` observations do not retain these files.

Inspect storage and preview redundant payload removal:

```bash
python3 scripts/produce.py storage --root PROJECT
python3 scripts/produce.py compact --root PROJECT
python3 scripts/produce.py compact --root PROJECT --apply
```

`compact --apply` removes only committed-run payload copies that exactly match
retained revisions. It preserves checkpoints, source files and failed runs.
New successful runs move their payload into revision storage.

## Review and deliver

Export when the selected native is ready for a handoff or when a specific export question needs testing:

```bash
python3 scripts/produce.py doctor --check-export
python3 scripts/produce.py deliver --root PROJECT --require-clear-intersections
```

`deliver` exports the current native without rerunning its edit script.
`run --outputs delivery` combines a new edit with export. Every delivery records
whole-scene intersections; `--require-clear-intersections` withholds unresolved
or incomplete GLB output. Advisory exports retain `review-required` or
`incomplete` status. Delivery defaults to `hero,side`; `--views` or a review
specification selects renders. `doctor --check-export` checks exporter
capabilities and its guarded skin-weight path.

`--animation-mode actions` is the existing default: export the authored actions
and NLA organization. For dependent rigid transforms or a synchronized scene
performance, use:

```bash
python3 scripts/produce.py deliver --root PROJECT --animation-mode scene --require-clear-intersections
```

Scene mode samples the evaluated scene at every frame of its authored playback
range into one clip. It retains the native controls and uses Blender's scene
animation exporter with object splitting disabled. Choose the mode on each
`run` or `deliver`; it is recorded with that execution, not retained as the next
command's default. This preserves driver/constraint-derived object transforms,
not arbitrary animated Boolean topology, curves, physics or material/light
properties. A receiver-owned cutter can move rigidly with its host; a cutter
that changes the host's shape still needs a supported deformation representation.

Inspect the actual imported duration and intermediate poses. The bounded
Blender 4.3.2 regressions use an integral frame rate (`fps_base=1`); a fractional
rate needs an independent seconds-based check because exporter and importer
timing errors can cancel in a same-tool round trip. Give a wheel intermediate
rotation keys/samples; identical 0° and 360° orientations alone do not preserve
a turn. Portable clip playback does not supply independent runtime input
controls, and the ordinary geometry round-trip check does not verify playback.

For mesh, UV, deformation and target-consumer checks, use
[delivery validation](production-topology.md#reopen-and-exercise-the-deliverable).
The production handoff record is defined in `SKILL.md`.
