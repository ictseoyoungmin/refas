---
name: refas
description: Model and revise reference-driven 3D assets in Blender using blockout, primary and secondary forms, editable surface construction, assembly fit, and matched whole/detail comparison. Use for modeling from images, correcting proportions or surfaces, and preparing native assets for delivery.
---

# RefAs — Reference Asset Foundry

Build the requested asset in an editable Blender scene. Use this workflow to choose the next modeling operation; read the linked operation guide for its inputs, executable examples and limits. Paths are relative to this installed skill. Keep project files outside it.

## Authoring workflow

```mermaid
flowchart TD
    Reference["Reference breakdown"] --> Blockout["Blockout"]
    Blockout --> Form["Primary and secondary forms"]
    Form --> Review["Matched whole and detail comparison"]
    Review -->|"Camera or correspondence conflict"| Reference
    Review -->|"Shape difference"| Method{"Existing controls sufficient?"}
    Method -->|"Yes"| Edit["Edit cage, sections or transforms"]
    Method -->|"No"| Rebuild["Reconstruct cage or shared boundary"]
    Edit --> Form
    Rebuild --> Form
    Review -->|"Required form established"| Fit["Interface fit and kinematics"]
    Fit -->|"Form changed"| Review
    Fit -->|"Fit and motion resolved"| Finish["Retopology, UV and look development"]
    Finish --> Delivery["Native and target delivery"]
```

For a static asset, omit motion work. Defining apertures, seams and joints belong in the form pass when they determine the design. Establish provisional pivots and motion envelopes during blockout; build their receiving surfaces and supports as the adjoining forms take shape. Return to comparison after any later edit that changes the visible form.

### 1. Reference breakdown and blockout

Read the original images and the requested use. Identify the major masses, silhouette breaks, negative spaces, openings, section changes and material boundaries. Distinguish a continuous skin, a crease, a parting line and an overlap before splitting objects. Separate observed features from inferred depth and engineered mechanisms; generated views do not add source observations.

Set scene units, axes and a provisional source camera. Place landmarks and major section stations, then block out the complete asset with replaceable geometry. Adjust mass dimensions, spacing, orientation and negative space together. For moving parts, place pivot axes and test their rough swept space with proxy bodies. Use the [reference and form guide](references/production-form.md) for image-to-scene coordinates and independent section profiles.

### 2. Primary and secondary forms

Replace blockout geometry with controls that express each part's observed cross-sections and surface transitions. Move section widths/depths, cage vertices and feature lines to establish volume, taper, planar fields, camber and creases. Add interior controls where curvature changes between the outline and an opening. Reuse a section layout only where the parts have corresponding shapes.

Construct an opening in its host: connect the rim to its returning walls, seat and visible interior. For continuous skin, connect the boundary vertices; for separate parts, retain independent meshes and coordinate their mating boundaries and clearance. Use the [surface construction guide](references/production-surfaces.md) for cage, section, patch, sculpt, Boolean, curve and lattice operations. Use the [garment guide](references/production-garments.md) for panel, seam and fold construction.

### 3. Compare, diagnose and correct

Open the actual [source comparison board](references/production-review.md#compare-the-original-with-saved-native-geometry). Compare the whole silhouette and mass relationships, then matched enlarged regions with enough surrounding context to identify the same feature. Use the common grid, landmark spacing and ratios to locate proportion errors. Inspect an oblique view for depth and a neutral or grazing-light render for surface transitions.

Before editing, identify the defect, the accepted shape beside it and the view or section that can reveal damage to either. For example, a rolled lip may intersect inside while the outer highlight and rim opening are already right. Preserve those contours and the contact edge. Choose bounds from the drawing, measured clearance or approved revision. Keep inferred limits explicit.

| Observed defect | Native operation |
| --- | --- |
| Correct section/face connectivity; wrong position, width, depth or spacing | Move transforms, section controls or cage vertices. Preserve accepted neighboring boundaries. |
| Correct cage layout but evaluated profile or depth misses measured stations | [Fit selected controls to surface samples](references/production-surfaces.md#fit-the-evaluated-surface-to-measured-samples) and protect adjacent stations. |
| Missing shoulder, crease, recess or curvature control | Add the required edge/section structure, or replace the cage when the existing layout cannot express it. |
| Continuous skin split into overlapping plates, or disconnected aperture and host | Reconstruct the host and shared boundary; refit separate inserts to that boundary. |
| An inward wall crosses itself or a highlight pinches inside a bend | [Check both wall layers](references/production-surfaces.md#repair-local-folds-in-an-inward-wall) with `require_oriented=True` even after a clear intersection scan. Locate the fold with zero movement first. Protect fitted controls, bound exterior travel and turns, then inspect both sides. |
| Trim sinks into a revised panel or markings float | [Bind live mesh skins and curved trim](references/production-assemblies.md#keep-trim-on-an-edited-panel) and verify their gaps after changing the host. |
| A rod or tube disappears into a wall, or only the rim appears supported | [Inspect the socket and its backing](references/production-assemblies.md#construct-a-supported-native-joint) in section. Align the terminal, form the receiving walls, then check radial fit at both ends of each engagement with `joint.check_axial_fit`. |
| A moving hub can slide off its shaft or bind between shoulders | Identify the features that restrain each direction. [Check both thrust faces](references/production-assemblies.md#construct-a-supported-native-joint) with `joint.check_axial_stop` at intermediate and extreme poses. Verify that the stops themselves are secured. |
| Changed mating boundary or pivot invalidates a seat, support or passage | [Refit rigid groups and their blind seats](references/production-assemblies.md#refit-inserts-and-their-blind-seats) or edit the other mating surfaces together, then resample the affected motion. |
| Source views disagree under the chosen camera or correspondence | Revisit camera, feature correspondence or inferred depth; recapture compared revisions under the revised specification. |

A correction such as “raise the front shoulder control, widen the next section and retain the mouth boundary” specifies an edit; “improve coherence” does not. Do not freeze an unaccepted exterior because its rig works. Preserve user-required rig/data compatibility while replacing the failed form.

Attach the current review through `run --feedback`, make the edit, and compare source, baseline and candidate under the same specification. When several edits solve the defect, compare them against the same baseline. Inspect the greatest local change even when the whole view barely changes. Check the silhouette, highlight flow across the transition and nearby gaps at the same scale. A new kink, flattened fold or shifted seam calls for restoring the prior revision and changing the controls or construction. The [project guide](references/production-project.md) owns revision selection and recovery.

### 4. Interface fit and kinematics

Build contact faces, seats, wall returns, supports and passages around the established form. Distinguish intended contact, clearance and interference. A shaft passes through every crossed receiver; a fastener bears on a receiving seat; an insert fits its host opening. Fit rigid parts at their mounting features while retaining their exterior shape.

Define fixed and moving members, local pivot frames and permitted travel. Inspect neutral, intermediate, extreme and relevant combined states, including the surrounding shell. Resolve interference by adjusting the contacting faces, receiving structure or mechanism layout, then recheck the neutral exterior. Read [assembly construction](references/production-assemblies.md) and [intersection inspection](references/production-topology.md#inspect-intersections-and-motion).

### 5. Finish and deliver

Retopologize when deformation, subdivision or the target requires different connectivity. Resolve mesh defects; establish UV seams, texel density and padding; bake and develop materials where the requested asset needs them. Place geometric detail where it changes silhouette, depth or articulation; use textures for shallow surface marks. The [topology and delivery guide](references/production-topology.md) owns mesh/export conditions; [surface finishing](references/production-surfaces.md#paint-a-surface-finish-on-the-host) owns the packed-image recipe.

Use `deliver --require-clear-intersections` for the final asset, with an intersection specification for its intended motion states and justified contacts. Resolve blocked export findings before handoff. An advisory prototype export retains its `review-required` or `incomplete` status and is not a completed assembly.

Reopen the selected native, operate its controls and inspect the target export's geometry and intermediate playback. Hand off one selected native/export pair and necessary resources. State unresolved source differences and untested target behavior. Successful export, measurement or topology checks do not establish reference likeness.

## Operation lookup and project commands

Start or resume through [project lifecycle](references/production-project.md). It owns environment checks, original inputs, scene resources, preservation and saved-native continuation. The [review guide](references/production-review.md) owns camera specifications, grids, ROI crops, feedback commands and measurement limits. Read only the section needed for the current operation.

When a helper would serve the chosen edit, query its installed signature and example:

```bash
python3 scripts/produce.py authoring-capabilities --query "section"
```

Search matches all supplied terms; shorten a failed query or omit `--query` to list routes. Locate a recipe in the long surface guide with `rg -n '^## ' references/production-surfaces.md` and read that section. Use the script's absolute path when working outside the skill root. Ordinary `bpy` is available alongside these optional helpers; the catalogue does not select the asset's geometry for you.
