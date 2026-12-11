# Mesh condition, retopology and optimization

Use this guide to locate mesh defects, rebuild deformation topology, transfer
surface data, reduce delivery geometry and validate the exported asset.

- [Mesh observations and repair](#inspect-before-choosing-an-operation)
- [Intersections and motion samples](#inspect-intersections-and-motion)
- [Curve-to-mesh delivery](#keep-curve-controls-until-mesh-delivery)
- [Retopology and data transfer](#retopologize-for-function)
- [Edge placement and local simplification](#spend-edges-where-the-surface-changes)
- [Geometry budgets](#optimize-against-a-declared-budget)
- [Export validation](#reopen-and-exercise-the-deliverable)

## Inspect before choosing an operation

Evaluate the modifiers at the target pose, locate the finding, then repair its
cage region. Classify intentional garment openings, access holes, separate
chain links and inner shell surfaces before changing connectivity.

| Finding | Local repair | Recheck |
| --- | --- | --- |
| Accidental boundary or tear | Bridge corresponding borders or reconstruct the missing patch | Boundary count, winding and continuity across the repaired seam |
| Nonmanifold junction or collapsed face | Rebuild the affected face fan; separate surfaces that should be distinct shells | Edge/vertex incidence and nonzero face area |
| Loose vertices or edges | Remove unused elements after checking construction and attachment roles | Connected components and required controls |
| Inconsistent winding or inward closed component | Correct face orientation per component | Outer/inner shell convention and evaluated normals |

For folds introduced by an inward wall on a clear skin, see
[local wall repair](production-surfaces.md#repair-local-folds-in-an-inward-wall).
Check both sides of the affected section. On a twisted quad, inspect the
two triangles even if the average polygon normal barely changed.
Trace the inner profile through the bend. A reversal can pinch the
highlight even when the intersection count reaches zero. Use the wall
helper with `require_oriented=True` and `max_move=0` to locate a suspect
edge or triangle across the paired layers before selecting cage controls.

Inspect self-intersections and contact separately. Whole-object signed volume
can hide an inverted component inside an outward one; interpret negative object
scale and inner shells explicitly. Verify attachments against their evaluated
receiving surfaces, using the [interface guide](production-assemblies.md).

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
The helpers do not infer intended openings or scan all scene collisions.
Write a bounded finding to `REFAS_OUTPUT_DIR` when it must accompany the edited
candidate; use temporary `inspect` queries for other observations.

## Inspect intersections and motion

Use the intersection scan for surface crossings, coplanar overlap, containment
and self-intersection. Manifold topology and unsigned anchor distance do not
measure these conditions.

```bash
python3 scripts/produce.py inspect --root PROJECT --intersections
python3 scripts/produce.py inspect --root PROJECT --object Housing --intersections
```

The first query covers the whole supported visible scene. The second compares
the named part against the scene's neighboring surfaces as well as inspecting
its own surface; it does not silently restrict pairs to two selected objects.
The result records that local scope. A standalone `.blend` uses `--input-blend`
in place of `--root`. Explicit construction operands are excluded from finished
material and reported; unsupported or unresolved geometry remains a coverage
limit.

The scan uses evaluated surfaces after modifiers. Spatial bounds only choose
candidates; triangle geometry determines crossings and coplanar area overlap.
Closed surfaces also need containment checks because one solid may sit entirely
inside another without crossing its boundary. Self-intersection is inspected
separately from ordinary adjacent-face contact. Open or invalid surfaces can
still have observed surface crossings, but may not support a volume decision.
Incomplete and ambiguous observations remain unresolved. Detail limits shorten
witnesses; exhausted computation budgets do not mean clear.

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

Every delivery retains a whole-scene scan. `--require-clear-intersections`
withholds GLB for unresolved or incomplete observations and preserves the
native revision for repair. Advisory exports retain `review-required` or
`incomplete` assembly status. `clear-at-samples` covers only the inspected surfaces and
states; support load, minimum wall thickness, source correspondence and engine
behavior require separate observations.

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

Rebuild the cage when existing edges cannot support the required deformation or
density. Place connected loops around armholes, shoulders and elbows, with rows
through torso bends. For rigid panels, locate edges at section changes, rims and
bevel supports; keep independently moving parts separate. Preserve required
asymmetry and named edit regions.

Project the new cage onto the source and inspect the fitted surface from front,
side and oblique views. A local patch rebuild is sufficient when its preserved
border can join the surrounding topology. Voxel remeshing and triangulated
decimation change connectivity; they do not design deformation edge flow.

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
source geometry and modifier target identity remain recorded. Construction
classification does not create correspondence or retopology.

Inspect the working mesh for delivery counts; select the source explicitly
when checking its topology. Static delivery retains the editable source in
`.blend` and exports the evaluated working surface without the source mesh.
For skinned or shape-key output, resolve unsupported live modifiers deliberately
and verify required transfers and motion before exporting.

### Transfer UVs and deformation data

Topology replacement requires an explicit transfer or rebuild for each used
channel. Keep untouched regions' data and record replaced data as replaced.

| Channel | Operation | Verification |
| --- | --- | --- |
| UVs | Transfer existing charts where correspondence is valid; unwrap replaced patches with declared seams | Stretching, unintended overlaps, seam alignment, texel density and padding at the target texture resolution |
| Materials | Preserve or reassign face material indices along the intended boundaries | No material bleed across rebuilt seams or extra export primitives |
| Skin weights | Transfer or author weights, then normalize and remove unintended influences | Shoulder/elbow/torso poses, influence limits and attachment behavior |
| Shape keys | Rebuild required deltas on the new topology | Key names, driven combinations and intermediate blends |
| Surface attachments | Rebind to the replacement surface with explicit correspondence | Mounted part position, tangent frame and motion |

A UV unwrap creates new charts; it does not preserve the original layout. Treat
mirrored or stacked charts as intentional only when the material workflow allows
them. Inspect wireframe and the evaluated deformed surface after data transfer.

## Spend edges where the surface changes

Start an uninterrupted rigid rectangular field with four corners and one quad
(two delivery triangles). Add edges at section changes, creases, rims and
modifier supports, carrying shared boundaries into adjoining patches. Holes,
nonconvex borders, UV/material seams, varying vertex data and bending weights
require additional edges. Place bevel segments across the turn; a straight rail
usually needs few longitudinal segments.

For a dense flat field, preserve its border, normals, UVs, material slots and
deformation data. Dissolve redundant interior edges locally or rebuild the
patch on that border. Inspect the evaluated modifiers and exported triangles
at the target viewing distance; global decimation can alter adjacent openings
or motion silhouettes.

## Optimize against a declared budget

Choose the target consumer, intended viewing distance and task-specific limits
before selecting the delivery candidate. Record base, evaluated and exported
vertices/triangles, material primitives, skin influences, file bytes and any
LOD choices. Primitive count is an indicator, not a measured frame-time or
draw-call guarantee. There is no universal polygon budget for every game or film.

Reduce geometry where it has little effect: excessive subdivision or bevel
segments, invisible repeated internal detail and over-tessellated small parts.
Preserve silhouette, openings, panel layers and joint clearances. Consolidate
rigid parts only when they share motion/material requirements, and retain their
mapping to the editable source.

Compare the candidate against the source with fixed cameras and identical
poses. Measure surface deviation in both directions with stated sampling and
units; a few sampled vertices are not an exhaustive maximum-error bound.
Inspect silhouette, shading, UV seams, material boundaries, thin features and
the worst measured regions. Reject reductions that exceed the declared limits
and revise the affected part.

## Reopen and exercise the deliverable

Reopen the export and compare it with the selected native at matched poses.
Check material assignments, UVs, normals, skin influences, shape keys and clip
names/timestamps. Repeat topology and attachment observations where conversion
or modifier evaluation changed the geometry.

In the declared consumer, play the actual skin or rigid animation across its
required range and inspect intermediate poses. Measure performance under the
target scene and viewing conditions when a runtime budget is specified. Record
the consumer/version, clip or control range, geometry/material counts and any
untested conditions. Import success and animated node counts do not test
clearance, deformation or frame time.

Further reference: [Blender retopology](https://docs.blender.org/manual/en/latest/modeling/meshes/retopology.html)
and [glTF export](https://docs.blender.org/manual/en/latest/addons/scene_gltf2.html).
Verify exporter options against the installed Blender version.
