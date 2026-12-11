# RefAs 2 skill relationships

This map explains what the installed skill contains, who uses each element,
and what a change or removal affects. It is a repository maintenance document;
agents making assets start with the installed `SKILL.md`, not this map.

The [distribution allowlist](../../tools/verify-production-distribution.mjs)
declares the exact installed file set: Python entry/modules, seven guides, the
skill entry, discovery metadata and one icon. Two `.npmignore` files also live
in the source folder but are excluded from the package. The complete npm
package adds the root README, LICENSE, package metadata and
[Node launcher](../../bin/refas.mjs). The launcher delegates to Python; the
copied Python skill can run without Node. The 2.5.0 source contains **40 installed skill files / 44 package files**: the 2.4.1 set plus three original-reference review modules, the optional host Pillow requirements file and the separated surface-construction guide. The added guide changes instruction routing; fixed source-camera observation and edit feedback preserve saved-project compatibility.
Source-bound copied execution and publication status are recorded in
[work status](../WORK_STATUS.md).

The repository-only [minimal authoring entry](experiments/minimal-authoring-entry.md)
preserves the exact 423-word startup input used in the guide/feedback experiment.
It is not installed or substituted for the production `SKILL.md`. Its consumers
are experiment preparation and reproduction; removing it loses that comparison
input without affecting native runtime calls or package membership.

## Instruction ownership

[SKILL.md](../../skills/refas/SKILL.md#authoring-workflow) owns the authoring
sequence, the comparison-to-correction loop and the choice between editing
controls and reconstructing a cage or boundary. It links all seven operation
guides directly. Each guide owns its task inputs, native operations, executable
examples and API limits; it does not restate the complete production sequence.
The guide table below records those boundaries and their consumers.

The host agent selects the modeling operation before using the catalogue.
Catalogue destinations are discovery links into the same operation sections,
not an alternative workflow or a mandatory startup checklist. No runtime
state machine, project format or geometry API is added by this reorganization.

## Relationship map

Original-reference review adds this bounded path. `review.py` owns v2/v3
validation and canonical raster plans; `reference_space.py` applies/snapshots
native cameras and fingerprints topology for explicit surface bindings.

```mermaid
flowchart TD
    CLI["review / run --feedback"] --> Project["project.py"]
    Project --> Host["reference_review.py"]
    Host --> Spec["review.py"]
    Project --> Worker["blender_worker.py"]
    Worker --> Space["reference_space.py"]
    Worker --> Host
    Host --> Measure["reference_measure.py"]
    Host --> Board["review_board.py + optional Pillow"]
    Host --> Current["Current report and board"]
    Current --> Feedback["Captured edit provenance"]
    Feedback --> Project
```

`reference_review.py` resolves original PNG/JPEG/still-WebP source identity,
normalizes EXIF/ICC, captures immutable annotation resources, orchestrates
read-only native renders, verifies compatible sampling and publishes the
current report/board as a pair.
Its WebP header check rejects animation and enforces encoded-file and canvas
budgets before Pillow allocates the decoder; all three formats share alpha,
canonical-coordinate and original-digest handling. Removing this check weakens
WebP's predecode budget; host image tests cover lossy/lossless/extended inputs,
EXIF/ICC, alpha, animation, corrupt sources and source-bound review.
Its feedback and derived-status paths stay usable without Pillow. Removing it
breaks the new public command, feedback capture and latest-review summaries;
update `project.py`, `produce.py`, the review guide, catalogue, package allowlist
and host/native lifecycle tests together.

`reference_measure.py` contains independent stdlib numeric observations:
tri-state occupancy, weighted exact raster distance transforms, explicit point
and line measurements, separate scanline intervals and through-gap intrusion.
The host and board consume it; tests compare it with brute-force geometry.
Removing or changing it affects measurement schemas, uncertainty semantics,
contour overlays and independent oracle tests, without changing native meshes.

`review_board.py` renders the shared source-coordinate whole and ROI panels,
grids, original/candidate contours, landmark/ruler overlays and limitations.
Only the host invokes it. `requirements-review.txt` describes the host-only
Pillow dependency; the doctor probes PNG/JPEG/WebP codecs, EXIF and ICC. Neither
becomes a Blender dependency. Removal affects review output and installed
dependency guidance; older native production and v2 comparison remain separate.

The worker's new read-only operation renders fixed v3 camera films, opaque
geometry and optional object-ID masks, resolves explicit native point bindings
and rerenders requested borders without saving or exporting. Removing that
operation invalidates v3 captures, both standalone and retained in a native
revision. Keep source and raster transforms, actual camera metadata, sample
identity and reusable-capture criteria aligned with the host. Source PRs retain
small synthetic tests; real models, boards and recovery history stay external.

Solid arrows mean an import, command or process invocation. Dotted arrows mean
discovery or guidance read by the host agent. `production/` abbreviates
`scripts/production/`. The project-specific authoring script is outside the
installed skill.

```mermaid
flowchart TD
    Discovery["openai.yaml and icon.svg"] -. "discovery" .-> Agent["Host agent"]
    Agent -. "reads" .-> Skill["SKILL.md"]
    Skill -. "routes as needed" .-> Guides["Seven operation guides"]
    Agent -- "public command" --> CLI["scripts/produce.py"]
    Guides -. "command options" .-> CLI

    CLI -- "version" --> Identity["production/__init__.py"]
    CLI -- "authoring-capabilities" --> Catalogue["production/capabilities.py"]
    Catalogue -. "AST signatures and guide paths" .-> Helpers["Installed authoring helpers and guides"]
    CLI -- "commands" --> Project["production/project.py"]
    CLI -- "import-v1 only" --> Import["production/asset_import.py"]
    Project -- "GLB format check, lazy import" --> Import
    Import -- "saved-project adoption" --> Project

    Project -- "validate view specification" --> Review["production/review.py"]
    Project -- "Blender process with run-local temp" --> Worker["production/blender_worker.py"]
    Worker --> Review
    Project -- "region validation" --> Comparison["production/image_compare.py"]
    Worker -- "compare only" --> Comparison
    Worker -- "curve instance checks and topology" --> Audit["production/mesh_audit.py"]
    Project -- "validate and capture states" --> InterSpec["production/intersection_spec.py"]
    Worker --> InterSpec
    Worker -- "native intersection observations" --> Intersection["production/mesh_intersection.py"]
    Intersection -- "evaluated surface extraction" --> Audit
    Worker -- "runpy inside Blender" --> Script["Project bpy authoring script"]
    Guides -. "authoring guidance" .-> Script
    Script -- "optional import" --> Audit
    Script -- "optional import" --> Intersection
    Script -- "cut a removable cover in a receiving cage" --> Seat["production/seated_cover.py"]
    Script -- "explicit camera and image points" --> Space["production/reference_space.py"]
    Space -- "chosen plane or explicit multiview correspondence" --> Controls["Authored world coordinates and residuals"]
    Controls -- "author uses in cage, sections or local-edit handles" --> Geometry
    Script -- "optional sections, boundaries and paired interface edits" --> Patch["production/surface_patch.py"]
    Patch -- "shared boundaries and native Mesh" --> Geometry["Blender geometry"]
    Script -- "UV finish on packed image" --> Finish["production/surface_finish.py"]
```

Optional native authoring imports and their dependencies:

```mermaid
flowchart TD
    Script["Project authoring script"] --> Mount["surface_mount.py"]
    Script --> Recess["recess.py"]
    Script --> Bridge["boundary_bridge.py"]
    Script --> Projection["surface_project.py"]
    Projection -->|live detail geometry and dependencies| Mount["surface_mount.py"]
    Script --> Local["local_edit.py"]
    Script --> Wall["wall_repair.py"]
    Wall -->|static cage and stack checks| Local
    Wall -->|rank evaluated changes| Blender
    Wall -->|accept evaluated surface| Interference["mesh_intersection.py"]
    Script --> Pads["support_fit.py"]
    Pads -- "shared input checks" --> Mount
    Recess -- "evaluated BVH, frame and rigid fit" --> Mount
    Recess -- "finished insert groups" --> Interference["mesh_intersection.py"]
    Mount --> Blender["Blender bpy and mathutils"]
    Recess --> Blender
    Bridge -- "staged bridge or cyclic faces and native subdivision" --> Blender
    Projection -- "native Project and bounded observations" --> Blender
    Local -- "joint cage edit; retain Subdivision and finishes" --> Blender
```

The independent numeric surface-binding and thickness-field imports are
described in the table below; they do not call these native construction tools.

Native assembly inspection has a separate geometric responsibility from
single-object topology. The CLI routes whole-scene or selected-part queries
through the worker; the worker samples saved and explicitly declared states,
restores native controls and calls the same installed kernel used by optional
author scripts. Delivery always records a whole-scene result. Strict delivery
withholds an unresolved GLB while preserving a recoverable native revision.
Acknowledged contact remains visible and computation limits remain incomplete;
neither is converted into a visual or physical certification.

```mermaid
flowchart TD
    CLI["inspect or deliver"] --> Project["project.py"]
    Project --> Spec["intersection_spec.py"]
    Project --> Worker["blender_worker.py"]
    Worker --> Spec
    Worker --> Kernel["mesh_intersection.py"]
    Kernel -- "evaluated surface extraction" --> Surface["mesh_audit.py"]
    Kernel --> Finding["Scoped geometric observations"]
    Finding --> Delivery["Assembly status and strict export decision"]
    Worker --> Native["Recoverable native revision"]
```

Removing the kernel breaks intersection queries and delivery observations;
removing the specification validator breaks host/worker agreement on states,
budgets and contact regions. Update command arguments, revision capture,
discovery, guide anchors, package membership and native integration tests
together. The kernel reuses the topology module's evaluated surface extraction,
so changes to that internal surface contract need both topology and intersection
regressions. The topology and anchor-gap APIs retain their original narrower
contracts; old model geometry does not become accepted merely by reopening.

The form operations use the same authoring script and ordinary native data.
This diagram describes their relationships; authors choose the operations and
sequence for the current shape:

```mermaid
flowchart TD
    Script["Project authoring script"] --> Sculpt["sculpt.py"]
    Script --> Form["mesh_form.py"]
    Sculpt -- "world-space brush" --> Cage["Basis cage"]
    Form -- "shared input checks" --> Mount["surface_mount.py"]
    Form -- "create or revise" --> Cutter["Construction operand"]
    Form -- "create or revise" --> Boolean["Native Boolean"]
    Cage --> Boolean
    Cutter --> Boolean
    Boolean --> Surface["Evaluated surface"]
    Surface -. "visual correction" .-> Script
```

The guides influence the agent's commands and scripts; Python does not execute
Markdown. The worker adds its module directory to the import path before
running the author's ordinary `bpy` script. This makes documented helper
imports available without requiring repository-only code.

The integrated-enclosure route connects task language to the surface guide's
ordinary native composition: curved cheek fields with independent longitudinal
and transverse controls, deliberate planar fields and geometric breaks, shared
returning walls, receiving seat and a fitted insert. Selected native creases retain the authored receiving boundaries while
uncreased field interiors have actual camber. Complex Solidify forms the
material cage before Subdivision; the inserts fit its evaluated seating planes
rather than assuming nominal cage coordinates remain exact. Its saved-mesh edits change camber, a break and pocket depth, then move
the mouth, walls, seat, floor and insert together while retaining the outside
cage and upper glazing. The exact-block native regression observes evaluated
curvature, planes, seats and native continuation; these are construction claims,
not a reference-likeness result.
The entry routes source interpretation to form analysis and native construction to the surface guide. Its correction decision selects a control edit or reconstruction from the observed defect. Removing this guidance
requires updating the SKILL/README links, catalogue anchor, copied-guide proof
and discovery tests, including `tests/test_production_enclosure.py`; existing
saved assets and helper APIs remain independent.
The direct-cage, host-face-relief and planar-cage catalogue entries lead to ordinary Blender recipes. The surface guide's direct-cage example authors a real aperture and selected edge/vertex creases on a sparse mesh with native Subdivision followed by inward Solidify; its ordinary saved-cage edit needs no generator. The folded-host recipe operates on the authored cage through BMesh. The surface and topology guides own its construction and density decisions. Copied-guide tests exercise the actual rim, planar leaf, curved field and moving neighbour.

The catalogue reads installed helper signatures without importing Blender or
running a project; it reports the bare imports used by native author scripts.

The SKILL interface-fit stage routes mating-part and motion construction to
`joint.py` through the assembly guide; catalogue queries locate its exact recipe. The supported
joint example authors support geometry, seats its cap with `support_fit`,
cuts every named receiver including an additional casing, then binds and
keys the moving member. `check_axial_fit` reads evaluated closed mesh pairs
via `mesh_form` and `surface_mount` to bound sampled radial gaps.
`check_axial_stop` uses the same evaluated surfaces for axial gaps between
a hub and one stop. The guide measures both sides at selected poses.
Removing either check breaks the installed
joint example and catalogue route, with coverage in `test_production_joint.py`,
`test_production_functional_example.py` and `test_production_capabilities.py`.
`cut_axial_passage` composes the existing
`mesh_form.boolean_form` with one receiver-owned cutter per body;
`bind_joint` creates an oriented rest frame and local motion controller.
The author still supplies receiving/support bodies and meaningful membership.
Saved native controls do not depend on a Python handler or on this import.

The earlier shared-datum recipe remains available for explicitly coordinated
axis/span revisions: its fixed-base support, receiving faces and pin endpoints
change together while independently edited exteriors remain. Removing either
example affects its guide links and copied-guide execution tests. Removing
`joint.py` additionally breaks new author imports, callable discovery and
package membership, but saved native meshes, modifiers and controls remain
ordinary Blender data.

```mermaid
flowchart TD
    Intent["SKILL and capability queries"] -. "functions and example" .-> Author["Authoring script"]
    Author --> Joint["joint.py"]
    Joint --> Cut["mesh_form.boolean_form"]
    Cut --> Bore["Receiver-owned cutter and Boolean"]
    Joint --> Control["Rest frame and motion Empty"]
    Native --> Fit["check_axial_fit"]
    Native --> Stop["check_axial_stop"]
    Stop --> Endplay["End clearance on thrust tracks"]
    Fit --> Samples["Radial gaps at selected stations"]
    Bore --> Native["Saved editable assembly"]
    Control --> Native
    Native --> Worker["Worker scene animation export"]
    Worker --> Clip["Sampled GLB clip"]
```

The optional `animation_mode` argument flows through `produce.py` and
`project.py` to `blender_worker.export_scene`. `actions` retains prior
exporter options; `scene` samples supported evaluated transforms over the
authored playback range into one clip. The choice is recorded per execution.
Removing scene mode affects CLI/API callers, run metadata, the delivery
guides and native/imported playback regressions. It does not alter joint
construction, supply interactive engine controls or bake changing Boolean
topology, light/material states or arbitrary physics.

Feature-path and shoulder queries route to the existing native-cage,
corresponding-section and connected-opening examples. Their interior feature
controls are authored independently of the outside outline and aperture;
continuations edit the saved shared vertices rather than reconstructing from
fixed perimeter ratios. The surface guide owns those native construction examples, while
`surface_patch.py` still only performs the existing interpolation and boundary
joining. Removing the examples affects discovery anchors and the copied-guide
cage/surface tests, not any runtime API or installed-file count.

```mermaid
flowchart TD
    Intent["SKILL operation lookup"] -. "short queries" .-> Catalogue["capabilities.py"]
    Catalogue -. "feature path" .-> Cage["Native cage example"]
    Catalogue -. "shoulder rail / opening shoulder" .-> Fields["Section and shared-boundary examples"]
    Catalogue -. "receiving path / pin length" .-> Joint["Complete joint example"]
    Cage --> Saved["Saved native mesh and controls"]
    Fields --> Saved
    Joint --> Saved
    Saved --> Edit["Reopen and edit selected controls"]
    Edit --> Review["Geometry observations and actual renders"]
```

Rigid mounting consumes already constructed contact geometry. Its catalogue
limit and assembly-guide link now point authors to receiving-wall, seat and
fastener-backing construction when those surfaces do not exist.

Material-wall intents take the same discovery path through `native-shell` to
an ordinary Solidify → Boolean → Bevel example. Its authored exterior, wall
modifier and planar receiving lands have separate controls; a saved width edit
moves the selected mating lands without rebuilding either mesh. This is a
native recipe, not a new runtime helper. Removing it affects the SKILL/surface
links, English/Korean wall queries and the copied-guide regression; numeric
`grade_thickness` and directed paired-lap dimensions retain their own contracts.

The two arrows between project and asset import serve distinct paths: ordinary
GLB editing loads the shared format check when needed, while saved-project
adoption calls the project runner. The lazy check avoids a startup import cycle.

Normal native iterations open the saved `.blend` through `bpy`, run the author's
`bpy` script and save/reopen the native. The GLB format check belongs to explicit
GLB intake; it does not perform modeling or inspect `.blend` geometry. Lattice
editing uses the same worker/script path and Blender's existing deformation
tools. The worker retains the cage's control data while observing the evaluated
host surface. Native control cages are distinct from the delivered mesh scope.

Explicit construction meshes use the same path: the author sets
`refas_role = "construction"` through ordinary `bpy`, and the worker retains
their source geometry and modifier relationships in the native scene. Render
evaluation keeps those dependencies while object-level `hide_render` excludes
the source surfaces. Inventory bounds/counts and GLB select the asset surfaces;
an explicit query can still inspect construction geometry. This separation
enables editable Boolean and Shrinkwrap work without a new modeling API.

## Runtime files

Paths in the first column are relative to `skills/refas/`.

| File | Purpose and actual consumers | Change or removal impact |
|---|---|---|
| [scripts/produce.py](../../skills/refas/scripts/produce.py) | Public arguments, JSON output and command dispatch. Used directly by the agent or through the npm launcher. | Keep CLI help, SKILL examples, the launcher and copied-installation checks consistent. Removing a route also requires addressing its documented workflow. |
| [scripts/production/__init__.py](../../skills/refas/scripts/production/__init__.py) | Supplies `VERSION` to the CLI. Distribution checks compare it with package/plugin identity. | Coordinate version changes with `package.json` and plugin metadata. This small file is part of the import and identity contract. |
| [scripts/production/project.py](../../skills/refas/scripts/production/project.py) | Owns references, snapshots, revisions, integrity, recovery, temporary queries and storage cleanup. CLI and saved-project importer call it; it captures explicit native/GLB inputs, shares the asset format check and starts the Blender worker with a run-local temporary directory. Explicit publication/comparison scene readers use a finite 32 MiB allowance while control/result/import JSON retains 8 MiB; actual reads are bounded. | Changes can affect publication or recovery even when geometry code is untouched. Follow input selection/capture, job/result contracts, report-specific read limits, failed-run evidence retention, successful diagnostics cleanup and source/revision integrity tests. Removing the scene allowance would reject valid retained reports over 8 MiB; changing the default also affects control/import readers. |
| [scripts/production/blender_worker.py](../../skills/refas/scripts/production/blender_worker.py) | Loads the selected native or imports GLB, runs the `bpy` authoring script, saves/reopens, protects objects, observes, renders and explicitly exports. It records editable RNA matrices by row for native reopen and object protection. It keeps indexed observations and uses an exact oriented-surface fingerprint for uniquely identifiable Fast Boolean evaluated meshes. It retains native control/construction data, logs diagnostic setup/view boundaries and renders in a scoped scene/view-layer context without switching the active window scene. | Follow its job/result contract with `project.py`, source roles and modifier dependencies, control-data/protected-object state, compact queries, surface scope, delivery boundaries and actual Blender tests. Check context restoration after Python render failure; this does not establish the C-level cause of intermittent crashes. |
| [scripts/production/review.py](../../skills/refas/scripts/production/review.py) | Validates fixed camera/light specifications in both the host project code and Blender worker. | Both callers and the review guide must agree. Preserve captured settings through save/restore and test actual views where relevant. |
| [scripts/production/image_compare.py](../../skills/refas/scripts/production/image_compare.py) | Optional alpha coverage comparison. Project validates regions; the temporary Blender worker decodes captured PNGs. | Removal requires retiring `compare`, both callers, review guidance, package allowlist and comparison tests. It does not own edits or baseline approval. |
| [scripts/production/mesh_audit.py](../../skills/refas/scripts/production/mesh_audit.py) | Observes evaluated topology and anchor gaps. The worker imports its curve-tessellation discriminator at startup and calls `audit_mesh` for topology queries. The intersection kernel reuses its evaluated surface extraction. Authoring scripts can also import it. | It is not optional as a whole: deleting it also breaks normal worker startup, curve instance checks and intersection geometry extraction. Follow worker/kernel imports, both observation contracts, topology guidance and author scripts. |
| [scripts/production/mesh_intersection.py](../../skills/refas/scripts/production/mesh_intersection.py) | Evaluated triangle crossings, coplanar overlap, containment and self-intersection using `mesh_audit` surface extraction. The worker calls it for intersection queries and delivery; author scripts may import it. Records bounded witnesses, supported contact proofs, acknowledged regions and incomplete coverage. | Follow worker calls, shared surface-extraction contract, installed callable discovery, topology guidance, budgets, coordinate units, package membership and geometric/native regressions. Removing it requires replacing mandatory delivery observations, not only deleting an optional import. |
| [scripts/production/intersection_spec.py](../../skills/refas/scripts/production/intersection_spec.py) | Shared host/worker validation for named states, numeric controls, contact regions and budgets. The project captures supplied specifications with revisions. | Keep CLI arguments, worker application/restoration, captured input integrity, continuation semantics, guide examples and validation tests aligned. |
| [scripts/production/surface_mount.py](../../skills/refas/scripts/production/surface_mount.py) | Select an evaluated surface frame and rigidly place or bind a detail with explicit contact samples. Optional binding retains native Surface Deform on a three-vertex construction carrier and triangle parenting. Recess construction reuses evaluated BVH/frame functions; `mesh_form.py` reuses its mesh/numeric input checks. The worker validates saved mount relationships when present. | Keep discovery, guide, package membership, native mounting and static-delivery tests aligned. Removal breaks recess/form imports, author scripts and continuation of native projects containing checked mounts; saved Blender relationships themselves still evaluate without Python. Static export captures the rigid evaluated transform before excluding the carrier. This does not bind arbitrary flexible layers or bake animation. |
| [scripts/production/reference_space.py](../../skills/refas/scripts/production/reference_space.py) | Source-camera framing/projection and explicit image-plane/multiview coordinates. The review worker calls camera setup, point projection and mesh-topology fingerprints; the project includes its source digest in reusable-capture identity. Author scripts optionally map landmarks to chosen planes or triangulate explicit physical correspondences; form guidance and catalogue expose these helpers. | Preserve canonical pixels, PERSP/ORTHO framing, supplied scene aspects and caller-owned camera/depth interpretation. Triangulation reports residuals and rejects degenerate or incompatible observations; silhouette extrema are not automatically same-point matches. Removal breaks v3 native capture/reuse as well as author imports, guide examples, discovery and projection tests; update both core callers and optional consumers. |
| [scripts/production/surface_patch.py](../../skills/refas/scripts/production/surface_patch.py) | Optional construction from straight/Bezier profiles, shared-boundary Coons patches or corresponding sections. `build_sections` handles LINEAR, default CUBIC or coordinate-wise PCHIP interpolation and feature-column indexing; `build_lapped_shells` derives a cover underside and receiving land with ordinary station/interface groups. The assembly guide and catalogue also expose `edit_lapped_shells`: read a saved compatible pair and change selected world-space lip, wall and clearance controls in place, retaining other exterior rails. Author scripts import these helpers; the core worker does not call them automatically. | Removal affects author imports, source-derived discovery, construction/edit examples, package membership and numeric/copied-Blender tests. Saved meshes remain directly editable without this helper or a controller. Interface editing requires intact paired-strip topology and station relations; dimensions apply to basis cages at stations. It does not infer arbitrary correspondence, replace source interpretation or certify global clearance or fidelity. |
| [scripts/production/seated_cover.py](../../skills/refas/scripts/production/seated_cover.py) | Cut a flush native lid and integral pocket from a housing patch. Folded bearings and lid undersides share tessellation through native and game export. The assembly guide, capability discovery and author scripts select the operation. It reuses numeric and mesh checks from `surface_mount.py`. | Removing it affects the author import, route and example, distribution allowlist and [native round-trip regression](../../tests/test_production_seated_cover.py). Saved native lid, seat and rig data remain editable. |
| [scripts/production/support_fit.py](../../skills/refas/scripts/production/support_fit.py) | Fits the end faces of authored stand-offs to explicit planar lands while preserving the shell exterior. Reuses surface_mount numeric/mesh input checks; after native evaluation it verifies both mesh identities, world frames, face correspondence, the receiving cage and the source proposal. The assembly guide and discovery route expose this ordinary cage edit. | Retain valid transformed parents, safe object parenting and disabled modifiers. Restore source coordinates and reevaluate if a driver or dependency invalidates the observed fit. Dependency-kind bans do not substitute for checking the realized receiving geometry. Removal affects the optional import, guide, catalogue, package allowlist and native support-pad regression. Existing native mesh data is self-contained. |
| [scripts/production/surface_finish.py](../../skills/refas/scripts/production/surface_finish.py) | Paints ordered UV polygons into RGB channels on an existing Blender image. | Surface guide, capability catalogue and author scripts use this import. Saved textures and geometry stand alone. See the [packed image and GLB regression](../../tests/test_production_surface_finish.py). |
| [scripts/production/sculpt.py](../../skills/refas/scripts/production/sculpt.py) | Optional `sculpt_brush`: edits an ordinary basis cage in world space with GRAB/DRAW/INFLATE/SMOOTH/FLATTEN, selected influence and symmetry. Author scripts choose brush intent and inputs; it does not sample an inverse posed/evaluated surface or enter an interactive sculpt-mode session. | Keep operation signatures, mask/symmetry semantics, native data and outside-region preservation, failure recovery, surface-guide/discovery routes and package membership aligned. Removal breaks author imports; saved cage edits remain ordinary Blender geometry. Copied/native tests and fresh saved-native edits cover the admitted scope. |
| [scripts/production/mesh_form.py](../../skills/refas/scripts/production/mesh_form.py) | Optional `boolean_form` and `engrave_path`: create/revise a named native Boolean and explicit construction operand while retaining the target cage. Shares mesh/numeric input checks with `surface_mount.py`; worker construction handling retains controls and exports the evaluated asset. | Keep operand ownership, same-feature re-edit, modifier order, failure cleanup, native continuation, final-output exclusion, surface-guide/discovery and package checks aligned. Removing `surface_mount.py` also breaks this import. Saved native modifiers remain editable, but new-face UVs/deformation topology and global thickness are not guaranteed. |
| [scripts/production/joint.py](../../skills/refas/scripts/production/joint.py) | Optional `cut_axial_passage`, `bind_joint` and read-only `check_axial_fit` and `check_axial_stop` authoring imports. Compose owned native Boolean passages across explicit receivers and rigid rest-frame/motion controls for disjoint moving roots; retain cage data and neutral world placement with operation-level rollback. Catalogue and assembly example consume all four functions. | Keep finite passage checks, minimum radius semantics, cutter rigidity, receiver/moving membership, nested frames, slider direction, limits, saved continuation and rollback aligned with focused native tests. Removal affects author scripts, catalogue AST reads, the installed complete example and distribution allowlist. Saved native Booleans, parents, constraints and keyframes evaluate without the helper. It does not infer supports or certify collisions/loads. |
| [scripts/production/recess.py](../../skills/refas/scripts/production/recess.py) | Optional Blender authoring: construct/revise one named convex blind recess with an editable construction cutter and Boolean. Uses shared surface selection and verifies sampled floor/wall geometry. The optional [seat_inserts](../../skills/refas/references/production-assemblies.md#refit-inserts-and-their-blind-seats) path revises terminal pockets and rigid groups together, using surface mounting, final material probes and the focused solid audit. | Removal affects catalogue and assembly/surface guide imports, the package allowlist and copied native seat/recess and rollback tests; existing ordinary cutter/Boolean scenes remain editable. Keep static solid and sampled-thickness limits separate from cloth openings and global wall certification. |
| [scripts/production/boundary_bridge.py](../../skills/refas/scripts/production/boundary_bridge.py) | Optional native topology edit between explicit existing open chains or closed loops. Stages Blender's bridge or explicit cyclic faces with native LINEAR/SURFACE edge-ring subdivision; verifies correspondence, shared edges and source-data preservation. | Keep catalogue, surface/garment usage, package entry and actual Blender tests aligned. Removing it breaks author-script imports, including the closed-loop keyword; accepted results remain ordinary editable cages. Object identity survives, mesh datablock replacement is explicit, and evaluated margins can change through retained modifiers. |
| [scripts/production/surface_project.py](../../skills/refas/scripts/production/surface_project.py) | Optional masked Project fit and live surface details. The live group uses native Hook and Shrinkwrap before the finish, reads evaluated target geometry and checks dependencies through surface_mount, and checks actual control residuals after edits. Author scripts discover it through the catalogue and assembly guide. | Keep discovery, native layer examples, package allowlist and actual Blender tests aligned. Removal breaks author-script installation and rechecks. Saved native modifiers remain editable and continue evaluating. It does not prepare geometry or replace a general constrained deformer. |
| [scripts/production/local_edit.py](../../skills/refas/scripts/production/local_edit.py) | Optional joint displacement edit with explicit region/absolute targets and frozen outside basis cage. Preserves optional enabled Catmull-Clark Subdivision → plain Solidify → Bevel → Weighted Normal. Shell pairs require no Subdivision and observe the verified Solidify prefix with exception-safe finish visibility restoration. Author scripts choose finite cage-pair/ray bounds; conflicts restore coordinates. | Keep discovery, surface examples, the form-guide coordinate example, package allowlist and copied-skill/native tests aligned. Removing it breaks author-script imports but leaves saved meshes and modifiers editable. Preserve crease/UV/group data and modifier state; evaluated skin need not pass through handles or stay fixed outside the region. The optional `fit_surface` path measures evaluated rays and orthographic profiles, solves bounded axis displacements and reuses `edit_region` for the final cage. It protects only declared sample distances. Removing it also breaks the surface-fit route, [guide](../../skills/refas/references/production-surfaces.md#fit-the-evaluated-surface-to-measured-samples) and [fit regressions](../../tests/test_production_surface_fit.py). |
| [scripts/production/surface_binding.py](../../skills/refas/scripts/production/surface_binding.py) | Optional numeric authoring API for binding and transporting a section on an explicitly chosen host triangle. No core module automatically calls it. | Search documented and retained author-script imports, not only core imports. Removing it retires the supported surface-attachment recipe and its tests. |
| [scripts/production/wall_repair.py](../../skills/refas/scripts/production/wall_repair.py) | Optional Blender authoring import for local inward offset folds. Uses local_edit validation, Blender NumPy to rank bounded exterior travel, face and triangle turns and bends, local and opt-in whole-layer orientation checks with read-only witnesses and a bounded finishing fit, and mesh_intersection for independent acceptance. Reports evaluated peak indices for the matched review in SKILL.md. | Removing it retires the repair call, its discovery route, skill guidance, surface and topology links, package allowlist entry and copied-skill tests. Saved native meshes remain editable. The worker never invokes this automatically. |
| [scripts/production/thickness_field.py](../../skills/refas/scripts/production/thickness_field.py) | Optional stdlib graph operation approximating the greatest permitted thickness field under explicit upper, lower, pin and edge-gradient bounds. Author scripts choose whether and how to apply it. | Keep the surface recipe, catalogue, package allowlist and numeric/native tests consistent. A field PASS does not certify evaluated shell clearance or wearing. Removing it affects retained author-script imports, not normal worker startup. |
| [scripts/production/capabilities.py](../../skills/refas/scripts/production/capabilities.py) | Read-only `authoring-capabilities` catalogue; CLI calls it, AST reads helper signatures, and task keywords route to guide paths/anchors, prerequisites and native author imports. Mating/fastener/joint queries expose passage and joint callables; steering, wheel-spin and suspension queries expose native motion binding. Wall-thickness and attachment intents retain their separate geometry/mount routes. Unmatched queries retain an empty result with next-step guidance. | Keep route names, callables, input summaries and actual guide headings aligned with catalogue/copied-CLI checks. Distinguish ordinary bpy recipes from callable APIs. Preserve guide filesystem paths. Removal also retires the CLI route and SKILL discovery instruction; ordinary modeling does not depend on it. |
| [scripts/production/asset_import.py](../../skills/refas/scripts/production/asset_import.py) | Shares the GLB container/resource check with `run --input-glb` through a lazy project import. The `import-v1` command also uses it to capture archived bytes and call the current project path. | Both ordinary GLB editing and saved-project adoption depend on this file. Coordinate their commands, input capture, guide and tests; keep stored migration formats compatible. It is not removable solely because no 1.x migration is planned. |

## Guidance and discovery

| File | Why it exists and what it connects | Change or removal impact |
|---|---|---|
| [SKILL.md](../../skills/refas/SKILL.md) | Sole owner of the production sequence and comparison-driven choice of native edit, cage/boundary reconstruction or camera revision. Routes directly to seven operation guides. | Follow stage/operation decisions and guide anchors; keep executable recipes, command contracts and development evidence in their owning documents. |
| [references/production-form.md](../../skills/refas/references/production-form.md) | Reference breakdown, scene scale, blockout and independent section controls; observed versus inferred geometry, explicit image-plane coordinates and multiview correspondence. The host agent and reference-space catalogue route consume it. | Keep camera/coordinate limits and reference-space examples aligned with the API. Native construction recipes live in surfaces; global edit/rebuild decisions live in SKILL. |
| [references/production-surfaces.md](../../skills/refas/references/production-surfaces.md) | Sparse cage/Subdivision, enclosure, inward wall, section/patch/bridge, local edit, sculpt, Boolean/recess, curves/lattices and surface-finish recipes. SKILL, form/garment/assembly links, 17 catalogue routes and copied-code native tests consume it. | Moved recipe headings retain anchors; numeric thickness gets its own section. Update guide destinations, linked examples, copied-code test paths and distribution membership together. Removing the guide loses operation instructions but does not remove helper APIs or change saved meshes. |
| [references/production-assemblies.md](../../skills/refas/references/production-assemblies.md) | Contact/clearance, receivers, support pads, paired interfaces, surface attachment and kinematics. The host agent, catalogue and copied joint/lap/motion tests consume these sections. | Keep moving/fixed membership, shared datums, fit limits and supported export behavior aligned with helpers. Surface recipes use a separate guide; changes to receiving interfaces still include dependent supports and inserts. |
| [references/production-garments.md](../../skills/refas/references/production-garments.md) | Garment panels, seams, folds, sleeves/collars and wearing/deformation. Routes construction to surfaces, attachment to assemblies and mesh/skin delivery to topology. | Preserve task-specific construction and deformation constraints; update cross-guide anchors when an operation moves. |
| [references/production-topology.md](../../skills/refas/references/production-topology.md) | Mesh diagnosis and repair, retopology, UV/data transfer, intersection states and final mesh/export conditions. CLI/catalogue, entry and other operation guides route here. | Follow query contracts, sampled-state and coverage limits, helper-source/output scope and conversion/animation restrictions. |
| [references/production-review.md](../../skills/refas/references/production-review.md) | Fixed source cameras, canonical coordinates, whole/detail crops, grids, uncertainty and feedback provenance; retains v2 fixed-view/coverage commands. | Match review/reference-review modules, CLI, raster and sampling contracts. It reports observations to the SKILL correction decision and does not own a second workflow. |
| [references/production-project.md](../../skills/refas/references/production-project.md) | Environment checks, new/existing input selection, source identity, scene resources, native continuation, preservation and recovery. Owns lifecycle command recipes. | Match CLI defaults, native/GLB intake, imported-object protection, failed-run recovery and retained scene compatibility. |
| [agents/openai.yaml](../../skills/refas/agents/openai.yaml) | Host discovery, displayed name, default prompt, invocation policy and the icon references. | Changes affect discovery/UX rather than Python geometry. Check the referenced icon and plugin identity. |
| [assets/icon.svg](../../skills/refas/assets/icon.svg) | Shared visual identity referenced by `openai.yaml` and repository plugin metadata. | Update both references if moved or replaced; the plugin distribution check requires the canonical icon. |
| [.npmignore](../../skills/refas/.npmignore), [scripts/.npmignore](../../skills/refas/scripts/.npmignore) | Source-only exclusions for generated Python bytecode. | Keep the source-folder allowlist and actual tarball cache-exclusion checks aligned. They are not two extra installed skill files. |

## Changes in context

This table records the affected relationships and their purpose, not a running
ledger of test totals or asset approval.

| Feature or maintenance change | Related elements | Why the relationship is needed | What to revisit if replaced or removed |
|---|---|---|---|
| Whole-form brushes and editable cuts | Catalogue/surface guide → author script → `sculpt.py` / `mesh_form.py` → ordinary cage and native Boolean controls; existing worker construction/delivery path | Let the author adjust the main volume and then cut, engrave or combine needed features within flexible native modeling. | Actual brush influence/data preservation, operand ownership, feature re-edit and modifier order, native reopen/delivery/failure recovery, package membership and fresh whole-form visual evidence. The admitted #465 authoring contract does not clear #456 source fidelity. |
| Local edits with native finishes | Catalogue, form coordinate example and surface guide → author script → `local_edit.py` → native cage and retained finish stack | Let a static panel receive bounded multi-handle edits while retaining Subdivision and finishes. For non-subdivided cages, temporary prefix evaluation retains verified Solidify pairing. | Validate modifier identity, settings, flags and order, crease/UV/group preservation, failure restoration and a second edit after native reopen. Reject shell-pair requests with Subdivision; final evaluated geometry and source fidelity require separate observation. Removal leaves ordinary native edits available and retires this optional joint editor's calls, guide continuation and tests. |
| Persistent rigid surface attachment | Author script → existing contact placement → native Surface Deform carrier → triangle-parented part; worker → relationship/contact validation and static delivery realization | Keep buttons, badges and brackets attached during same-topology host edits without a handler or repeated guessed coordinates. The carrier is explicit construction geometry in native source and is excluded from GLB. | Recheck evaluated host topology, rigid scale, sampled contact, failed-bind cleanup, save/reopen, host transforms and source-driven animation rejection. Preserve existing one-shot mounting and exclude unsupported construction ancestors. Removal loses automatic continuation checks and supported export for mounted projects. |
| Initial surface construction | Author script → explicit profiles/shared boundaries → `surface_patch.py` → ordinary Mesh; existing mount places hardware on its evaluated host | Replace repeated interior-coordinate generation and independently copied adjoining boundaries during initial modeling. Keep source-specific profiles outside the installed helper. | Preserve straight/curved intent, exact boundary samples, shared indices/winding, native editability, failed-call cleanup, installed discovery and fresh initial-construction evidence. No workflow gate or live rebuild engine is introduced. |
| Saved paired interface editing | Author script → two compatible native strips and selected stations → `edit_lapped_shells` → same two meshes | Change a shared lip, both walls and receiving clearance without reconstructing unrelated exterior rails. The assembly guide and catalogue are optional entry points. | Preserve topology, data identity, protected coordinates and native attributes; validate both proposals before mutation and restore both on update failure. Removal retires this callable, discovery route, guide example and focused tests; saved assets remain ordinary meshes. |
| Corresponding section surfaces | Form selection/catalogue → surface guide → authored LINEAR/BEZIER sections → `build_sections` → native Mesh with section/feature groups | Replace duplicated through-station interpolation and grid indexing while retaining explicit moving ridge/channel junctions. One-shot generation leaves ordinary native editing available. | Nonuniform station values, unequal span/interval sampling, authored-row/junction retention, C1 rail interpolation limits, PCHIP coordinate bounds and axis dependence, float32 safety, copied-skill edit/reopen/delivery, discovery and actual original-reference form. No shape inference, controller lifetime or guaranteed reference fidelity is introduced. |
| Source-controlled faces and landmarks | Form guide → explicit image/camera/plane coordinates and shared spatial crease; surface guide → distinct LINEAR/BEZIER sections → existing `build_sections` | Preserve broad planes, deliberate angular breaks and local curved returns without prescribing one crowned profile across unlike parts. Camera-plane controls reduce repeated inverse-projection math while leaving depth and shape authored; adjoining faces and supports still share their spatial interface. | Execute the installed examples and native continuation; check independent projection, shared crease, actual face planarity/angles/curvature, thickness invariance and package discovery. Synthetic correctness and whole-reference fidelity remain separate. |
| Multiview native form controls | Form guide/catalogue → explicit cameras and same-feature observations → `triangulate_landmark` → ordinary cage coordinates, `local_edit` handles or section inputs | Reconcile a physical landmark once in the shared world frame; retain chosen-plane placement for separate apparent contours. The helper does not call or own any mesh editor. | Check independent ray geometry and actual returned-point pixel residuals, conditioning, float32 realization, scene preservation and native consumption. R-07 contour edits use separate side-height/top-width section observations because those extrema are not verified correspondences. Removal retires the added callable, guide example, discovery and focused tests; saved cages remain editable. |
| Native crease and aperture cage | Existing direct-cage route → surface-guide ordinary `bpy` example → authored mesh, `crease_edge` and `crease_vert` → native Subdivision/Solidify → saved-cage continuation | Make the existing native construction path executable alongside section/patch examples, with real interior controls, a shared geometric break and omitted faces for an opening. Different parts still need their own spatial cage. | Execute the exact guide, observe evaluated curvature/crease and through-opening, reopen/edit/export without regeneration; preserve discovery alternatives. Removing the example retires its anchor and execution tests, not a runtime API or saved-model format. Whole-reference effectiveness is judged independently from actual fresh authoring results. |
| Per-run native failure evidence and render context | Project executor → isolated temp environment → Blender; worker → existing flushed log and scoped diagnostic scene/view layer; SKILL diagnostics guidance | Preserve attributable crash output and reached render boundaries while keeping the author's active scene unchanged through diagnostic success or Python failure. | Preserve failed-run recovery/evidence, success cleanup/keep-diagnostics behavior, temporary-query lifetime, revision artifacts and actual context/pixel checks. Neither logs nor the narrower context-leak fix diagnose all intermittent C crashes. |
| Verified release package | Package/plugin identities and `production/__init__.py`; repository publication workflow → `tools/release-package.mjs` → actual archive installation and GitHub Release assets | Publish the reviewed production-only bytes with a checksum, while keeping version preparation separate from public availability. | Coordinate versions, README installation examples, release audit, package allowlist, exact-main/manual authorization and immutable asset checks. Removing the publication helper affects release delivery, not native authoring. No new installed skill file or project schema is added. |
| External animation observations | Repository-only `examples/engine-playback/run.py` → `verify_godot.gd` → Godot GLTFDocument/AnimationPlayer; engine playback tests and synthetic GLB fixtures | Compare named live nodes, skin/morph vertices and static attachments with independent native samples; retain process-timeout evidence. | Original-to-imported name association, explicit paths, SceneTree attachment updates, raw skin arithmetic, declared tolerances, runner options and README. No installed skill file or production command depends on this optional observer. |
| Native material wall and receiving supports | SKILL/catalogue → surface-guide ordinary bpy → authored skin, inward Solidify, actual aperture and finish → saved width edit | Make geometric wall construction discoverable without conflating it with numeric thickness fields or station-directed lap dimensions. Keep planar/angular/curved exterior controls and carrier supports independent. | Execute the copied guide in separate native runs; observe sampled normal walls, aperture and planar contact while retaining native identity, UV/group/attribute data, modifiers and unrelated carrier coordinates. Removing the recipe retires its links, route and regression; no helper API or installed file is added. |
| Selective authoring support | CLI → catalogue → source signatures; author script → optional thickness field → ordinary Solidify; SKILL and garment/surface guides | Make existing tools discoverable and permit bounded local thickness changes across garment and panel surfaces while prioritizing whole form. | Native script import paths, graph constraints and impossible-bound rejection, evaluated surface preservation, copied install/restore, guide routes and package membership. No stage lock, new project schema or collision-repair claim is introduced. |
| Native construction meshes | Existing project/worker → ordinary `bpy`; SKILL, surfaces and topology guides | Keep Boolean cutters and projection sources editable in the native while final surface counts, framing and GLB omit the source surfaces. Retain dependencies for render/export evaluation and protection. | Explicit role and modifier target fingerprints, scene/view-layer scope, helper ancestry, selected-source queries, native restore, final-geometry counts and installed static export. Removing the role requires resolving saved helper-dependent projects and both authoring recipes; hiding arbitrary meshes is not an equivalent replacement. |
| Editable native lattices | Existing CLI/project → worker → ordinary `bpy` script; SKILL and surface guide | Retain a Blender deformation cage and modifier for continued local shape edits. Record its control data while rendering and inspecting the evaluated host geometry; no new command, module or deformation algorithm. | Grid/interpolation/controls/group weights/shape keys/animation fingerprints, protected state, in-scene and active-view-layer dependencies, compact queries and exact restore. Delivery rejects every remaining scene lattice and does not auto-bake animation. Removing support would retire continued native cage editing and its installed-use tests. |
| Direct GLB authoring input | CLI → project → worker; project → `asset_import` format check; SKILL and import guide | Start a useful `bpy` edit from an ordinary self-contained GLB without a manual native conversion or saved-project format. The original input is captured and subsequent edits continue the native revision. | Mutually exclusive complete-scene inputs, captured GLB identity, embedded-resource requirements, imported-object protection, native/delivery defaults, restore and existing Python positional calls. Reuses the existing modules and adds no report format. |
| Editable native curves | Worker inventory/protection/rendering; worker → `mesh_audit`; SKILL, surfaces and topology guides | Keep curve controls editable while observing their evaluated surface. Blender's implicit curve surface must be distinguished from genuine instances. | Curve state preservation, evaluated bounds, instance rejection, explicit mesh delivery and guidance. No additional installed module was introduced. |
| Topology summaries and requested details | CLI → project → worker → `mesh_audit`; SKILL and topology guide | `inspect --topology` gives summary facts. `--topology-details` requests the bounded location/component records when needed and implies topology. This reduces routine response size without changing the underlying defect observations. | CLI defaults, explicit detail selection, Python API compatibility, worker response shape and source-integrity/cleanup guarantees. Existing Python callers retain their detailed default unless they explicitly request summary output. |
| CI and relationship reporting | Repository workflows, tests, distribution checks and this map | Normal CI uses Node 22/24; retained legacy JIT/deep suites have separate execution conditions. The map makes dependencies and removal impact inspectable. | Workflow triggers/conditions and their required gates. These changes do not add a Blender runtime dependency or an installed skill file. |

Both managed-project and standalone queries follow the same worker route.
Their temporary files, input hash checks and `persisted: false` result belong
to the project/query contract. Choosing more or fewer details is not permission
to save a new revision, convert the source or relax an observation.

## Existing checks to follow

Validation lives outside the installed skill. Use the checks that exercise
the changed relationship; a documentation edit does not require another asset
or render merely to update this map.

| Relationship | Existing verification |
|---|---|
| Installed file set and allowed internal links | [Distribution allowlist](../../tools/verify-production-distribution.mjs), [distribution tests](../../tests/production-distribution.test.mjs) |
| Exact release archive and immutable public assets | [Release package helper](../../tools/release-package.mjs), [publication tests](../../tests/release-package.test.mjs), [manual publisher](../../.github/workflows/publish-release.yml); existing archive-install check below |
| npm launcher and independent Python copy | [Packed-install check](../../tools/verify-packed-install.mjs), distribution tests above |
| Discovery, icons and plugin identity | [Plugin checker](../../tools/verify-plugin-distribution.mjs), [plugin tests](../../tests/plugin-distribution.test.mjs) |
| CLI/project, queries, integrity and recovery | [Project tests](../../tests/test_production_project.py), [resource tests](../../tests/test_production_resources.py), [native tests](../../tests/test_production_native.py) |
| Worker behavior, scoped render context and curves | [Blender tests](../../tests/test_production_blender.py), [curve tests](../../tests/test_production_curves.py), copied-skill native render comparison identified in [work status](../WORK_STATUS.md) |
| Native lattice controls, evaluated host and delivery boundary | [Lattice tests](../../tests/test_production_lattices.py), existing project recovery and distribution checks above |
| Native construction sources, Boolean/Shrinkwrap evaluation and final output scope | [Construction tests](../../tests/test_production_construction.py), installed editing/delivery/protection/restore and actual matched views |
| Fixed review specification | Project capture/restore and validation tests; actual fixed-view Blender tests above |
| Animation and consumer execution | [Animation tests](../../tests/test_production_animation.py), [engine playback tests](../../tests/test_production_engine_playback.py) |
| Mesh observations | [Mesh-audit tests](../../tests/test_production_mesh_audit.py), native and curve query tests above |
| Native assembly intersections | [Geometry regressions](../../tests/test_production_mesh_intersection.py), [public CLI/state/delivery regressions](../../tests/test_production_intersection_integration.py), catalogue and package installation checks; selected exhaust repair and matched native observations remain outside Git |
| Rigid mounting and native surface attachment | [Blender mounting tests](../../tests/test_production_surface_mount.py), [copied-skill native/static-delivery tests](../../tests/test_production_surface_mount_delivery.py), actual corrected garment and host-edit observations outside Git |
| Initial shared-boundary and corresponding-section surfaces | [Profile/interpolation and actual copied native construction tests](../../tests/test_production_surface_patch.py), helper-free native edit/reopen and fresh source-based construction outside Git; exact section guide example independently executed |
| Saved paired interface edits | [Actual Blender edit tests](../../tests/test_production_interface_edit.py): selected stations, preserved coordinates/attributes, independent nonuniform parents, save/reopen, cyclic strips, invalid inputs and atomic rollback. Source-bound motorcycle junction observations remain outside Git; these do not establish whole-asset fidelity. |
| Spatial brushes and editable mesh/path operations | [Copied-skill sculpt tests](../../tests/test_production_sculpt.py), [native mesh/path tests](../../tests/test_production_mesh_form.py), actual reopen/re-edit/failure/delivery and fresh whole-form evidence identified in [work status](../WORK_STATUS.md) |
| Optional blind recess construction | [Blender and installed-native tests](../../tests/test_production_recess.py), source-bound car intake study outside Git |
| Native connected boundary transitions | [Copied-skill Blender tests](../../tests/test_production_boundary_bridge.py), source-bound collar/lapel and fender/body comparisons plus whole-coat closed armholes outside Git |
| Bounded native surface projection and live mesh/Bezier followers | [Copied-skill Blender tests](../../tests/test_production_surface_project.py), actual prepared sleeve-layer fitting and failed-projection recovery outside Git |
| Joint local displacement with hard handles and bounded observations | [Copied-skill Blender tests](../../tests/test_production_local_edit.py), retained Subdivision/crease data and basis-only observations, garment/car local edits, failed-bound recovery and native continuation outside Git |
| Optional surface-binding API | [Numeric tests](../../tests/test_production_surface_binding.py), [installed Blender tests](../../tests/test_production_surface_blender.py) |
| Inward wall repair with exterior limits at fixed nominal thickness | [Copied-skill ranking, warped quad, offset reversal, crossing-free orientation checks, reopen, motion bounds, cleanup and scale tests](../../tests/test_production_wall_repair.py) and independently authored evaluation scenes outside Git |
| Optional thickness field and native application | [Independent graph-oracle tests](../../tests/test_production_thickness_field.py), [copied-skill Blender/restore test](../../tests/test_production_thickness_blender.py) |
| Mating-part construction and saved continuation | [Copied-guide native execution](../../tests/test_production_mating_parts.py); shared datum, actual receiving geometry, dependent bore/pin and ordinary reopened edits. This tests the bounded recipe, not general source likeness. |
| Support fitting and dependency feedback | [Actual Blender support-pad tests](../../tests/test_production_support_fit.py); independent transforms, safe parenting/disabled modifiers, vertex-parented lands, Mesh-ID-driven receiving geometry and driven source-frame/cage rollback. |
| Native material-wall construction and saved support edit | [Copied-guide native wall regression](../../tests/test_production_native_shell.py); geometric normal-wall samples, real through-shell aperture, connected receiving lands and retained native data after width editing. Finite samples do not certify a global wall or source resemblance. |
| Installed authoring discovery | [AST and copied-CLI tests](../../tests/test_production_capabilities.py), installed task-language query through its exact guide anchor and executable code, packed-install check above |
| Direct GLB input selection, capture and continued editing | [Resource tests](../../tests/test_production_resources.py), actual Blender/installed-input checks above |
| 1.x asset adoption | [Import tests](../../tests/test_production_import.py), Blender import tests above |
| Repository CI execution | [Normal CI](../../.github/workflows/ci.yml), [production CI](../../.github/workflows/production.yml), [Deep QA](../../.github/workflows/ci-deep.yml) |

The retained [`legacy/v1/`](../../legacy/v1/) code supports historical comparison
and regression checks. It is outside the production package and is not a
dependency of the current importer. Likewise, repository CI validates the
distribution but is not part of the installed modeling workflow.

## Keeping the map useful

When a feature changes an import, public command, authoring helper, guide route
or installed file, update the corresponding arrow and table row in the same
change. Reports should show the relevant relationship, the reason for the
change and its effect on callers, rather than repeat the entire file inventory.

Before removing an element, identify its callers, documented commands/recipes,
retained author-script imports, packaging entries and tests. An absent core
import does not establish that an optional authoring API is unused. Remove or
replace those references together only when the supported use is intentionally
retired. Keep user project history and prior assets separate from source cleanup.
