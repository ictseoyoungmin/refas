---
name: refas
description: Build and revise reference-driven 3D assets with Blender, preserve editable source and useful renders, and resume local changes from saved project revisions. Use for modeling from images and improving an existing asset.
---

# RefAs — Reference Asset Foundry

Create an editable 3D asset that answers the user's visual and practical requirements. Work from the original references, build a coherent whole, inspect actual renders, and improve the largest visible defect. Keep the successful model available for further edits and its intended use.

## Turn the reference into editable form

Inspect the complete original reference before modeling. Establish the intended use and any required movement from the user's request. Use existing decisions; ask only for missing information that would materially change the asset. Separate source-visible shape from inferred depth and engineered choices. Generated views and model renders are working aids, not new observations of the original.

Read internal lines as carefully as the outline. Follow a highlight across a turn, a T-junction where one part hides another, or a revealing change of section. Decide which marks describe continuous skin, a crease, a real gap or only lighting/material. Keep ambiguous depth provisional.

Translate visible features into geometry you can actually edit: the whole outline, widest sections, opening centers and rims, major plate corners, and the lines where broad faces change direction. Establish a provisional source camera and a common scene frame. Shape connected cross-sections of the whole so adjoining faces, openings and supports agree on depth, then refine their spatial anchors with image landmarks. Put those choices into the points, profiles or cage vertices that control the form and render the combined result. The form guide maps image points onto chosen section/face planes; camera and hidden depth remain hypotheses. Correct a visible discrepancy through its responsible controls; let that need determine the technique.

A construction plane chooses depth for selected points; it does not establish that an entire panel is flat. Preserve the same 3D crease between adjoining faces, and derive a cover's seat, underside and deliberate clearance from their shared interface. Keep independent exterior shapes while coordinating the depths of mating boundaries and supports. Several unrelated planes can reproduce image outlines while leaving the assembled parts floating or intersecting.

Resolve primary volume, proportions and negative spaces before small decoration. Inspect a neutral material from source-relevant angles. A smooth envelope needs additional sections or a different cage when it cannot express a defining ridge, hollow or return; more polygons or smoothing cannot supply that missing design. Keep defining surface transitions visible in the geometry. Return to broad proportions whenever the assembled result loses the reference's shape or appeal.

Choose a construction that exposes the shape controls the part needs. Native mesh edits, sculpting, curves, lattices, subdivision, section surfaces and shared-boundary patches are available choices. Mix them when useful and change the construction when its controls cannot express the reference.

For a jointed or layered asset, establish the whole load-bearing outline. Read front widths and profile depths at the same landmarks. Carry the bends in the line from body to foot or tip, the mass on either side, and the empty spaces between links into the geometry. Use the detailed views to resolve which surface passes in front. If views disagree, keep their projections separate and state the chosen interpretation.

Construct one defining junction at the intended viewing distance before repeating it across the asset. Shape the two adjoining sections and their visible support together. Trace both ends and the direction of the free edge in the source crop. Read how much of the far contour remains visible and where it reappears. Put the lip, receiving surface and revealed strip into that cross-section. Check its neutral clay image beside the source crop, then turn or bend it to inspect depth. If the axis lines up but the assembly looks skinny or disconnected, reshape those sections together. Return to the whole asset at the same camera scale. Compare a second identity-defining region, such as the prow or a recessed opening, before repeating small fittings.

Choose each part's shape from the observed outline and cross-sections. A housing may thicken around a bore, a shield may combine broad planes with a folded edge, and a slide may retain a straight bearing strip. Identify where each face is flat, turns at a crease or curves continuously; the part's name does not decide this. Shape those characteristic sections before instancing hardware. Shared geometry suits homologous parts. Reusing one section across unlike parts needs visible support in the source.

Trace the skin edge-on before choosing a fit. A **flush hatch** follows the surrounding skin across its opening and bears on a land cut into the housing. A **proud rigid shell** has its own outline, face regions, thickness and free return. Author those from the reference and fit only its pads or flange to the carrier. A **flexible marking** can conform across its area. Inspect each end and the middle from an oblique angle to see where contact begins and daylight returns.

Give the interior the controls its faces need. Keep a broad planar field planar, place a deliberate break where its direction changes, and add handles or cage rows where the surface actually curves. Separate longitudinal and transverse shape; neither a raised perimeter nor smooth normals supplies missing interior geometry. Choose face shape, material thickness, stand-off and edge bevel separately. A dark reveal may show a return wall or clearance rather than a thick plate. Keep each shell's characteristic section while shaping its carrier to fit underneath. An early body blockout is provisional: reduce or recess it where the finished panel's inner wall needs room. Check the evaluated layers together at their ends, bends and broad interiors; a carrier crossing the outer face can look like a dark paint patch. The section example in `references/production-assemblies.md` combines broad planes, an angular break and a limited curved return, alongside a separately shaped curved part.

Build a recess from one mouth boundary, its side walls and floor or visible interior. Start its cutter outside all material entering the Boolean and extend it through the intended empty depth; a rim placed behind that skin leaves an exterior cap unless the cut reaches it. Keep later shells, supports and trim outside this aperture or give them compatible openings. Shape continuous folds with shared vertices. Spend edges at bends, silhouette breaks, UV boundaries and deformation. A flat rigid rectangle may stay one quad. Keep coating, chips and shallow markings on the surface texture. Temporarily hide repeated fittings, lights and markings to judge whether the remaining masses still identify the design. If an opening reads as a stripe or the limb as a chain of blocks, reopen the host or paired sections in the previous revision before adding detail.

Locate axes and test a rough sweep early. On a new model, set final pivots and weights after the paired forms read correctly. On an existing asset, preserve explicitly required rig compatibility and use a separate revision to try a necessary pivot or proportion change. Inspect a loaded stance and a transition pose when movement forms part of the handoff.

## Build and continue the native asset

Paths are relative to the installed skill root. Use the entry script's absolute path from another directory. Store the project outside the skill.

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
2. **Inspect real output.** Compare a neutral whole view with the original for identity and proportion. Enlarge a defining interior feature under grazing light, then inspect the seam from an oblique angle and in wireframe. Check the resulting depth, curvature, continuity, fit and visual appeal while they can still be changed. For moving parts, also inspect an intermediate pose.
3. **Make a focused correction.** State the visible problem and the parts to preserve. Change the responsible objects or parameters, then compare the new render with both the source and the prior revision.
4. **Keep or restore.** A successful command records an output revision; it does not decide whether the shape is better. Restore the earlier revision if the change damages accepted work or fails to improve the target defect.
5. **Reconsider an unproductive approach.** If repeated edits do not improve the visible difference, change the controls, camera or construction method. Fix unresolved major shape defects before polish; more reports are not a modeling correction.

```bash
python3 scripts/produce.py restore --root PROJECT --revision REVISION_ID
```

Use temporary `inspect --root PROJECT --object NAME` queries for a bounded scene question. Add topology details or motion frames only when needed. Use `verify` when checking recorded artifact integrity; hashes and topology counts do not judge resemblance or usability.

## Use an operation guide when the geometry needs it

Choose the intended geometry edit before looking up a helper. The catalogue returns exact callable signatures, prerequisites and guide sections:

```bash
python3 scripts/produce.py authoring-capabilities --query "bridge"
```

Read the matching section, not every guide. Ordinary `bpy` remains a first-class choice even when a helper exists; use the helper only for the edit it improves.

| Current need | Guide |
| --- | --- |
| Whole volume, sculpting, cuts, grooves and unions | `references/production-form.md` |
| Overlapping shells from one lip, integral folds, joint supports, corresponding sections and attachments | `references/production-assemblies.md` |
| Cloth transitions, folds and garment construction | `references/production-garments.md` |
| Fixed comparison views and source-view interpretation | `references/production-review.md` |
| Mesh defects, retopology, optimization and output compatibility | `references/production-topology.md` |
| Project/input lifecycle, scene support, preservation, recovery or execution failure | `references/production-project.md` |

## Deliver the selected result

Export for the requested handoff or a specific export investigation:

```bash
python3 scripts/produce.py deliver --root PROJECT
```

`deliver` exports the current native without rerunning its script. Use `run --outputs delivery` when a final edit and export belong together. Read the topology/project guide for explicit curve or lattice conversion, modifiers and animation limits. Keep an editable source and inspect the reopened export, affected connections and any required movement in the intended consumer.

Hand off one selected native/export pair, necessary source resources and useful review images. Keep recovery history in the working project. Report reference fit, asset condition and actual target use separately, with remaining visible defects and untested behavior. A prototype should remain described as a prototype; a relative improvement over a poor candidate does not establish source fidelity.
