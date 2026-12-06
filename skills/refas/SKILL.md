---
name: refas
description: Build and revise reference-driven 3D assets with Blender, compare original images and native geometry with matched cameras, grids and detail views, and improve editable form through recoverable revisions. Use for modeling from images and correcting an existing asset.
---

# RefAs — Reference Asset Foundry

Create an editable 3D asset that answers the user's visual and practical requirements. Work from the original references, build a coherent whole, inspect actual renders, and improve the largest visible defect. Keep the successful model available for further edits and its intended use.

## Turn the reference into editable form

Inspect the complete original reference before modeling. Establish the intended use and basic functions from the user's request and the visible mechanism: a motorcycle needs steering and independently rotating wheels; visible telescoping legs, swingarms, levers or actuators need a deliberate movement decision. Identify fixed bodies, moving members, receiving/support geometry and useful travel before repeated detail. Separate source-visible shape from inferred depth and engineered choices, including hidden mechanism layout and chosen limits. Use existing decisions; ask only for missing information that would materially change the asset. Generated views and model renders are working aids, not new observations of the original.

Read internal lines as carefully as the outline: highlights through turns, T-junctions, widest sections, openings and broad-face breaks. Distinguish continuous skin, creases, gaps and material marks. Before splitting objects, identify which body contains each opening and which insert edges are free, seated or hidden by that body. Give the surrounding skin and seated insert the same spatial boundary; their remaining shapes stay independent. Establish a provisional source camera and common scene frame, then put these observations into editable cage vertices, profiles or section controls. A construction plane chooses depth for selected points; it does not make an entire panel flat. Keep adjoining faces on the same spatial crease. With several views, compare widths and profile depths at corresponding landmarks; retain conflicting projections and hidden depth as explicit interpretations.

## Choose useful authoring support

Before the first construction script, choose controls for the main form and any defining junction. These catalogue queries locate executable examples and exact helper signatures, prerequisites and limits. Use them when choosing or changing a construction; read only the matching section. Ordinary `bpy` remains a first-class choice.

Paths are relative to the installed skill root. Use the entry script's absolute path from another directory. Store the project outside the skill.

```bash
python3 scripts/produce.py authoring-capabilities --query "mating parts"
```

| Intended edit | Short query | Guide section |
| --- | --- | --- |
| Shape the primary volume and independently placed face transitions | `feature path` or `shoulder rail` | [Native cage](references/production-form.md#shape-a-sparse-native-cage) or [corresponding sections](references/production-assemblies.md#interpolate-corresponding-sections) |
| Shape curved and angular fields around a seated lens or screen | `curved enclosure` or `스크린 둘레` | [Enclosing form and inset](references/production-form.md#compose-an-enclosure-around-an-inset) |
| Move a shoulder without changing the outside outline or aperture | `opening shoulder` or `개구부 어깨` | [Connected surface fields](references/production-assemblies.md#create-surfaces-from-outlines-and-sections) |
| Give an independently shaped skin a material wall | `wall thickness` or `곡면 두께` | [Inward native wall](references/production-assemblies.md#give-an-authored-skin-an-inward-wall) |
| Construct supported joints and real passages through every named receiver | `mating parts` or `관통 경로` | [Supported native joint](references/production-assemblies.md#construct-a-supported-native-joint) |
| Give nested parts independent rotation or sliding motion | `steering`, `wheel spin` or `서스펜션` | [Functional assembly](references/production-assemblies.md#design-the-function-with-the-form) |
| Revise a saved cover and its receiving edge together | `edit paired interface` | [Saved paired interface](references/production-assemblies.md#edit-a-saved-paired-interface) |
| Place or retain rigid hardware on a host surface | `attachment` | [Rigid surface mounting](references/production-assemblies.md#mount-rigid-details-on-the-actual-surface) |
| Find parts crossing each other, enclosed solids or self-intersections | `mesh intersection` or `메시 겹침` | [Native intersection and motion inspection](references/production-topology.md#inspect-intersections-and-motion) |
| Compare the original silhouette, proportions, openings and local changes | `reference review` or `원본 비교` | [Original-to-native review](references/production-review.md#compare-the-original-with-saved-native-geometry) |

Use `image landmark` for source-camera coordinates, `bridge` for existing cage boundaries, and `hinge` for both mating construction and motion hierarchy. Search uses all supplied terms; shorten a failed query or omit `--query` to list the installed routes. Helpers serve the chosen geometry edit; they do not interpret the reference for you.

## Shape the whole and its defining junctions

End the first construction run with the complete primary bodies, defining openings and rough moving members. Save and render that form before writing repeated fasteners, light strips or surface markings. Correct the enclosing volumes and their relationships against the source in another native edit while those details are still absent. For linked parts, carry the bends, masses and empty spaces from body to tip into the whole outline. Choose native mesh edits, sculpting, curves, lattices, subdivision, section surfaces or shared-boundary patches for the controls the shape needs. Change construction when it cannot express a defining ridge, hollow or return; more polygons or smoothing cannot supply that design. Give each part its own observed planar, angular or curved sections. Reuse geometry for homologous parts, with visible support for any broader reuse.

Construct both sides of a junction from a shared contact frame, boundary or axis. Identify the receiving face, the contacting face, their support into each part and the intended clearance or contact. Keep the parts' exterior shapes independent while coordinating those mating features. A **flush hatch** shares its housing's skin and bears on a cut land; a **proud rigid shell** keeps its own faces and free return while its pads or flange fit the carrier; a **flexible marking** may conform across its area. When the interface changes, revise the affected receiving faces and supports with it. Parenting or aligned axes alone do not construct those surfaces.

Build one defining junction at the intended viewing distance before repeating fittings. Shape both adjoining sections and their visible support together. Trace the near lip and where the far contour disappears and returns; include the receiving surface and revealed strip in the section. Compare neutral clay with the source crop, then turn or bend the assembly to inspect depth. If it looks skinny or disconnected despite an aligned axis, reshape the sections together. Return to the whole at the same camera scale and compare a second defining region, such as the prow or a recessed opening.

Keep broad planar fields planar and add interior controls where the surface changes direction or curves. Separate longitudinal shape, transverse shape, wall thickness, stand-off and bevel. A dark edge may be a return or clearance. Shape the carrier behind the finished shell's inner wall, recessing a provisional blockout where needed. Inspect ends, bends and broad interiors together; a carrier crossing an outer face can resemble a paint patch. The [section example](references/production-assemblies.md#interpolate-corresponding-sections) retains distinct planar, angular and curved regions.

Build an inset as part of the enclosing form: carry the surrounding shoulder, brow and returning side into the same mouth boundary, then make its walls, receiving seat and visible interior. A separate lens or screen fits that boundary; a thickened plate on an uncut host is not a housing. The [enclosure example](references/production-form.md#compose-an-enclosure-around-an-inset) gives curved fields interior controls while retaining deliberate planes, breaks and receiving seats. Begin a Boolean cutter outside all entering material and extend it through the intended empty depth; later shells, supports and trim need compatible openings. Use shared vertices for continuous folds. Spend edges at bends, silhouette breaks, UV boundaries and deformation; a flat rigid rectangle may remain one quad. Keep chips and shallow markings in the surface texture. Hide repeated fittings and markings temporarily: if the masses lose the design or an opening reads as a stripe, correct the host or paired sections before adding detail.

Build a supported moving junction and test its rough sweep with the primary forms. A shaft needs space through every crossed receiver and adjacent casing; a fastener needs a backing seat; a moving rotor needs a slot in its fixed caliper. Bind explicit moving members only after those surfaces exist. Exercise independent and combined motions at intermediate positions while shaping the surrounding shell. Preserve required rig compatibility, but do not freeze a failed exterior merely because its controls work. Resolve movement space through the shell's shaped interior and mechanism layout together; inspect the neutral exterior again after clearance edits. Try necessary pivot or proportion changes in a separate revision.

Use `inspect --intersections` on changed parts and their scene neighbors while fitting them, then on the whole asset before handoff. Include declared neutral, intermediate, extreme and relevant combined motion states. Resolve actual crossings and enclosed material; retain only explicitly justified contact regions. Recheck preserved parts too: unchanged geometry can preserve an old defect. A hollow part needs actual inner walls and an open passage where its function requires one. Read the intersection guide for scoped results, motion inputs and strict delivery; a clean topology count or aligned control does not replace these checks.

## Build and continue the native asset

```bash
python3 scripts/produce.py doctor
python3 scripts/produce.py init --root PROJECT --name asset-name --reference ORIGINAL_IMAGE
python3 scripts/produce.py status --root PROJECT
```

Repeat `--reference` for multiple original files; a text-only brief can omit it. For existing work, inspect the current native, renders and retained intent from `status` before editing.

Write ordinary Blender Python using `bpy`, meaningful object names and a scene organization that makes the next edit clear. Without an explicit input asset, the first run starts from an empty scene, including no World datablock; create needed scene resources. Later runs without an explicit input open the current saved native before executing the edit script. Batch related corrections into one useful edit. The worker provides `bpy`, importable helper modules and `REFAS_OUTPUT_DIR`.

Choose views that expose the current source-shape question. For repeatable framing, define a small fixed view specification with `references/production-review.md` and reuse it on compared runs:

```bash
python3 scripts/produce.py run --root PROJECT --script BUILD_SCRIPT \
  --intent "build the complete primary form" --review-spec REVIEW_JSON
```

A view specification is optional; `--views front,side` selects built-in views when useful. Those views reframe to current bounds, so do not treat them as a fixed comparison or source-camera registration. Pass the desired review/view settings each run. Native output is the default; use `--views ''` when no image is needed.

To start from an existing asset, use `--input-blend EXISTING.blend` or `--input-glb EXISTING.glb` once, then omit it to continue the saved native. Read `references/production-project.md` for input selection, supported scene data, changed references, exact object protection and recovery. Preserve required UVs, materials, rigs, weights, shape keys and object identity during local edits. Use a separate Save As file for manual edits; recorded revisions remain immutable.

## Revise from visible differences

1. **Construct the whole.** Resolve silhouette, proportions, thickness, negative space, and component relationships. For a character, establish face and body identity before clothing detail or accessories.
2. **Inspect real output.** Use `review` with a fixed v3 source camera. Open the actual board: inspect the original and neutral whole first, then corresponding detail crops with their surrounding context. Use the grid, landmarks and ratios to locate proportion errors; inspect a defining interior feature under grazing light and its seam from an oblique angle. If the camera itself is wrong, correct that hypothesis and recapture both revisions. Preserve the source frame and camera scale while comparing geometry. Check depth, curvature, continuity and fit while they can still be changed; for moving parts, inspect an intermediate pose.
3. **Make a focused correction.** Choose the largest one to three visible differences and distinguish camera, form, appearance and uncertain evidence. Name the responsible objects or section controls, the intended correction and accepted relationships to preserve. If the defect spans an enclosure and its inserts, revise that assembly's primary form together. Pass the current report with `run --feedback`, then compare the source, baseline and candidate under the same spec. Recheck the whole, target and protected regions; a local improvement can damage the silhouette elsewhere.
4. **Keep or restore.** A successful command records an output revision; it does not decide whether the shape is better. Restore the earlier revision if the change damages accepted work or fails to improve the target defect.
5. **Reconsider an unproductive approach.** If repeated edits do not improve the visible difference, change the controls, camera or construction method. Fix unresolved major shape defects before polish; more reports are not a modeling correction.

```bash
python3 scripts/produce.py review --root PROJECT --review-spec REVIEW_V3_JSON
python3 scripts/produce.py run --root PROJECT --script CORRECTION_SCRIPT \
  --feedback PROJECT/review/current/review.json \
  --intent "correct the observed form difference; preserve the accepted junction" --views ''
python3 scripts/produce.py review --root PROJECT --baseline BEFORE_ID \
  --review-spec REVIEW_V3_JSON
python3 scripts/produce.py restore --root PROJECT --revision REVISION_ID
```

Read the [review guide](references/production-review.md) for source-camera setup, canonical pixel coordinates and optional annotations. Begin with the whole and a few defining regions; add measurements to answer an actual uncertainty. A grid measures projected proportions, not hidden depth or physical dimensions from one image. Contour proximity does not prove that two features correspond. A completed report is an observation, not acceptance of visual quality. Keep unresolved major differences visible and change the construction when a correction loop stalls.

Use temporary `inspect --root PROJECT --object NAME` queries for a bounded scene question. Add topology details or motion frames only when needed. Use `verify` when checking recorded artifact integrity; hashes and topology counts do not judge resemblance or usability.

## Other operation guides

| Current need | Guide |
| --- | --- |
| Cloth transitions, folds and garment construction | `references/production-garments.md` |
| Fixed comparison views and source-view interpretation | `references/production-review.md` |
| Mesh defects, retopology, optimization and output compatibility | `references/production-topology.md` |
| Project/input lifecycle, scene support, preservation, recovery or execution failure | `references/production-project.md` |

## Deliver the selected result

Export for the requested handoff or a specific export investigation:

```bash
python3 scripts/produce.py deliver --root PROJECT --require-clear-intersections
```

`deliver` exports the current native without rerunning its script. Use `run --outputs delivery` when a final edit and export belong together. Use `--animation-mode scene` for a synchronized sample of the authored scene range when dependent transforms need it; the default `actions` retains action/NLA delivery. Read the topology/project guide for conversion and animation limits. Reopen the native, operate its independent controls and inspect the export's intermediate playback and affected connections. Native controls, portable clips and interactive engine behavior are separate handoff capabilities.

Delivery always records whole-scene intersection observations. The strict option withholds GLB when unresolved findings or incomplete coverage remain, while retaining the edited native for correction. Supply an `--intersection-spec` for the intended motion states and justified contacts. A non-strict prototype export must retain its `review-required` or `incomplete` assembly status; successful file creation is not assembly acceptance.

Hand off one selected native/export pair, necessary source resources and useful review images. Keep recovery history in the working project. Report reference fit, asset condition and actual target use separately, with remaining visible defects and untested behavior. A prototype should remain described as a prototype; a relative improvement over a poor candidate does not establish source fidelity.
