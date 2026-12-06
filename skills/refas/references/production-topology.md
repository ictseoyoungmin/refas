# Mesh condition, retopology and optimization

Use this guide when a mesh must deform, move as an assembly, or fit a delivery
budget. Keep the detailed editable source and create a recoverable candidate.

## Inspect before choosing an operation

Inspect actual evaluated geometry, including modifiers and the declared pose.
Locate unexpected boundary edges, nonmanifold junctions, loose elements,
degenerate faces, inconsistent winding and inward closed components. Inspect
self-intersections and contact near the affected parts. A signed volume for
the entire object can hide one inverted component inside another outward one.
Negative object scale and inner/outer shell surfaces need explicit interpretation.

Classify the surface before repairing it. A garment has intended neck, front,
hem and cuff openings; armor may contain access holes; chains have separate
links. Blindly filling every boundary or joining all components destroys these
designs. Check attachment points against the actual receiving surface and pose.
Parenting and object names alone do not establish support or connection.

For a bounded read of an existing native scene, start with:

```bash
python3 scripts/produce.py inspect --root PROJECT --object garment --frame 1 --topology
```

This returns complete counts without location samples, another revision, image
or permanent report. Each detail category keeps its full `count`, empty `items`
and `truncated: true` when observations exist; empty samples do not mean no
findings. `detailsIncluded` identifies the selected output mode.

When a count needs investigation, use `--topology-details` in place of
`--topology`. It includes topology and at most eight items per detail category
and nested sample. Request only the objects and frames needed to locate the
problem. Both modes compute the same topology; summary mode reduces returned
JSON rather than promising faster geometry analysis.

An ordinary production Blender script can also use the installed observation
helper when observations need to accompany an actual edit:

```python
import json
from pathlib import Path
from mesh_audit import audit_mesh, anchor_gap

scale = bpy.context.scene.unit_settings.scale_length
observed = audit_mesh(bpy.data.objects["garment"], meters_per_unit=scale)
Path(REFAS_OUTPUT_DIR, "mesh-observations.json").write_text(
    json.dumps(observed, indent=2, allow_nan=False) + "\n", encoding="utf-8")
```

The worker makes its bundled modules importable. `audit_mesh` examines one
evaluated object at the current frame and reports bounded details, tolerances
and observation scope. Surface components joined only at a vertex are examined
separately; check nonmanifold vertices as well as edges. `anchor_gap` checks a
fixed object-local attachment point against a named evaluated target surface
and an explicit maximum distance. That point follows its object transform,
not a skin, shape key or modifier; measure an actual evaluated point for a
deforming garment. A distance overlapping numerical uncertainty returns an
explicit indeterminate result, which must not be treated as within the limit.
These helpers
do not assign visual or game-readiness approval, infer intended openings, or
perform an exhaustive scene collision scan. Save a small finding into
`REFAS_OUTPUT_DIR` only when it must remain with an edited candidate. Keep
full arrays and exhaustive diagnostics for an identified debugging need.
Inspect suspicious locations in actual geometry and renders.

## Inspect intersections and motion

Use the separate intersection scan for relationships between surfaces. A pair
of closed manifold parts can still pass through each other; topology counts and
an unsigned anchor distance do not answer this question.

```bash
python3 scripts/produce.py inspect --root PROJECT --intersections
python3 scripts/produce.py inspect --root PROJECT --object Housing --intersections
```

The first query covers the whole supported visible scene. The second compares
the named part against the scene's neighboring surfaces as well as inspecting
its own surface; it does not silently restrict pairs to two selected objects.
Read the returned scope. A local query cannot clear the whole asset. A
standalone `.blend` can be used with `--input-blend` in place of `--root`.
Explicit construction operands are not finished material, and exclusions are
reported. Unsupported or unresolved geometry must remain visible as a coverage
limit.

The scan uses evaluated surfaces after modifiers. Spatial bounds only choose
candidates; triangle geometry determines crossings and coplanar area overlap.
Closed surfaces also need containment checks because one solid may sit entirely
inside another without crossing its boundary. Self-intersection is inspected
separately from ordinary adjacent-face contact. Open or invalid surfaces can
still have observed surface crossings, but may not support a volume decision.
Read incomplete and ambiguous observations before claiming clearance. Detail
limits shorten witnesses; exhausted computation budgets do not mean clear.

For an articulated asset, write an intersection specification using its actual
control names and units. For example, the following assumes a numeric custom
property `steering` on `Controls`, authored in radians:

```json
{
  "schema": "refas.intersection-spec/v1",
  "states": [
    {"name": "left", "frame": 1, "properties": [
      {"object": "Controls", "property": "steering", "value": -0.4}
    ]},
    {"name": "left-middle", "frame": 1, "properties": [
      {"object": "Controls", "property": "steering", "value": -0.2}
    ]},
    {"name": "right", "frame": 1, "properties": [
      {"object": "Controls", "property": "steering", "value": 0.4}
    ]}
  ]
}
```

```bash
python3 scripts/produce.py inspect --root PROJECT --intersections --intersection-spec motion.json
python3 scripts/produce.py deliver --root PROJECT --intersection-spec motion.json --require-clear-intersections
```

The saved state is always included; each named state starts from the saved
controls instead of inheriting the previous state's values. Repeated `--frame`
queries sample authored animation. Add relevant combined states, such as
steering with suspension compression, and intermediate wheel positions when
clearance changes with rotation. These are named samples, not a proof of a
continuous trajectory. Inspection restores the original controls and frame.

A justified contact acknowledgement requires exact object names, the observed
kind, finite world-metre bounds and a concrete reason. For example, two authored
mounting lands may intentionally share a coplanar face inside a small known
seat region. The complete intersection primitive must fit that region; a
single witness point inside it is insufficient. Keep acknowledged findings
visible in the report. Do not exclude entire parents, assemblies or objects
because their names imply a joint. After changing an interface, reevaluate its
geometry and relevant states.

Every delivery runs the whole-scene scan and retains its status with the
native output. Use `--require-clear-intersections` for an accepted assembly
handoff: unresolved or incomplete observations withhold GLB and preserve a
native revision for repair. Non-strict export retains compatibility for a
prototype, with explicit `review-required` or `incomplete` assembly status.
Neither status may be presented as a completed assembly. A clear result is
limited to the inspected surfaces and states; it does not certify a support
load, minimum wall thickness, source resemblance or engine behavior.

## Keep curve controls until mesh delivery

Use classic Blender `CURVE` objects for editable Bezier, POLY or NURBS profiles
during native iterations. Inspect their evaluated tessellation with
`inspect --topology`; control points and handles are authoring data, not mesh vertices.
Match curve viewport/render resolution (`render_resolution_u = 0` reuses
each spline's `resolution_u`) so the observed and rendered surfaces agree.

Delivery refuses curves rather than converting them implicitly. Select only the
intended final objects in a normal Blender script, then use
`run --outputs delivery` for the conversion and export. For example, a **static** cable:

```python
bpy.ops.object.select_all(action="DESELECT")
cable = bpy.data.objects["Cable"]
cable.select_set(True)
bpy.context.view_layer.objects.active = cable
bpy.ops.object.convert(target="MESH")
```

Keep the prior native revision as the editable source. A current-frame conversion
does not preserve curve shape keys or animated control geometry. Bake or rebuild
required motion deliberately, then verify the resulting mesh, materials and
exported animation in the target consumer. Inspect tessellation density and
surface continuity after conversion; conversion alone is not retopology.

## Retopologize for function

Choose topology that follows the form and deformation. For clothing, place
connected loops around armholes, shoulders and elbows and enough controlled
loops through torso bends. For rigid armor, use purposeful panel sections,
thickness and edge support while keeping moving parts separate. Preserve
source-visible asymmetry and named edit regions.

Rebuild a mesh over the source surface when its existing edges cannot express
the required deformation or density. Project the new surface carefully and
inspect it from several views. Generic voxel remeshing or triangulated
decimation may be useful intermediate operations; neither alone demonstrates
deformation-friendly edge flow. Retopology can also be a deliberate local
rebuild, provided its affected region and benefit are shown.

Keep a detailed source as an explicit construction mesh when the new topology
needs a live projection target. This lets the source and working mesh coexist
in one recoverable native project without double surfaces in renders or GLB:

```python
source = bpy.data.objects["DetailedSource"]
source["refas_role"] = "construction"
source.hide_render = True
source.display_type = "WIRE"
working = bpy.data.objects["Retopology"]
fit = working.modifiers.new("Surface fit", "SHRINKWRAP")
fit.target = source
fit.wrap_method = "NEAREST_SURFACEPOINT"
```

Reuse the saved modifier on later edits. Keep the source enabled in the current
scene and active view layer, with matching viewport/render modifier settings.
Use an explicit vertex group, projection direction and offset when the intended
surface requires them. Nearest projection can land on a lining or the wrong
side of a thin shell; inspect the actual fitted surface and clearances. The
source's geometry and modifier target identity remain recorded; a helper role
is not evidence of correct correspondence or automatic retopology.

Inspect the working mesh for delivery counts; select the source explicitly
when checking its topology. Static delivery retains the editable source in
`.blend` and exports the evaluated working surface without the source mesh.
For skinned or shape-key output, resolve unsupported live modifiers deliberately
and verify required transfers and motion before exporting.

Transfer and verify UVs, material boundaries, weights, shape keys and semantic
attachments required by the task. Preserve untouched data. Record deliberate
loss or replacement and test the resulting use; do not describe newly generated
UVs as preservation. Inspect wireframe and the actual deformed surface before
calling the topology suitable.

## Spend edges where the surface changes

Start a rigid uninterrupted rectangular field with four corners and one quad (two delivery triangles). Put the next edge at a change of section, a crease, a rim or a support needed by the evaluated surface. Carry each shared boundary into its neighbour. A flat region with a hole, nonconvex border, UV/material seam, changing vertex data or bending weights can require additional edges. A bevel needs segments across its turn, usually few along a straight rail.

When revising a dense flat field, isolate it in the editable cage. Compare its boundary, normals, UVs, material slots and deformation before simplifying its interior. Rebuild the patch on the preserved border or dissolve redundant interior edges locally. Recheck the evaluated modifier result and the exported triangles at the actual viewing distance. A global decimation ratio can damage an adjacent opening or change a motion silhouette.

## Optimize against a declared budget

Choose the target consumer, intended viewing distance and task-specific limits
before selecting the delivery candidate. Record base, evaluated and exported
vertices/triangles, material primitives, skin influences, file bytes and any
LOD choices. Primitive count is an indicator, not a measured frame-time or
draw-call guarantee. There is no universal polygon budget for every game or film.

Reduce geometry where it has little effect: excessive subdivision or bevel
segments, invisible repeated internal detail and over-tessellated small parts.
Keep silhouette, openings, armor layers and joint clearances. Consolidate
rigid parts only when they share motion/material needs and retain a mapping to
the editable source. Do not remove defining features just to meet a count.

Compare the candidate against the source with fixed cameras and identical
poses. Measure surface deviation in both directions with stated sampling and
units; a few sampled vertices are not an exhaustive maximum-error bound.
Inspect silhouette, shading, UV seams, material boundaries, thin features and
the worst measured regions. Keep an over-aggressive failed reduction as a
rejected candidate and revise the responsible part.

## Reopen and exercise the deliverable

Repeat the relevant topology, attachment and pose checks after export/import.
Play skinning or rigid animation in the declared consumer and inspect its
actual result. An animated node count does not prove an actuator stays joined,
and an engine import does not prove an acceptable frame budget. Keep engine
playback, deformation/clearance, visual likeness and measured performance
claims separate. Deliver the source, selected optimized asset, reproducible
operations and the exact tested range or remaining limitations.

Further reference: [Blender retopology](https://docs.blender.org/manual/en/latest/modeling/meshes/retopology.html)
and [glTF export](https://docs.blender.org/manual/en/latest/addons/scene_gltf2.html).
Verify exporter options against the installed Blender version.
