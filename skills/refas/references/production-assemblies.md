# Articulated hard-surface assemblies

Use this guide for segmented mechanisms, armor and manufactured parts with
visible joints. Begin with the reference's complete assembly and proportions.

Sections: function and form; supported native joints; mating parts from one datum; scale and hierarchy; inward material walls; seated access covers; paired overlapping shells; saved interface editing; initial surfaces from boundaries; connected boundary transitions; rigid surface mounting; flexible surface projection; joint local edits; editable cutters; editable cables and trim; lattice deformation;
motion hierarchy; surface attachments; useful poses; delivered animation;
local component revisions.

## Design the function with the form

Read the reference for working relationships as well as silhouettes. Identify
what stays fixed, what moves, its axis or guide, and the surfaces that receive
and support it. Include the object's basic functions and visible additional
mechanisms. Keep the chosen hidden layout and travel limits as engineering
decisions; a reference image does not supply unseen bearings or certified
dimensions. A simple mechanism can use ordinary rigid transforms without a
physics solver.

For a motorcycle, distinguish these memberships before constructing detail:

| Motion | Members that follow | Support or neighboring parts that stay on the other side |
| --- | --- | --- |
| Steering | Stem, yokes, handlebars, fork assembly and downstream front-wheel joint | Frame-supported headstock, tank and any frame-mounted fairing/screen |
| Front wheel rotation | Tire, rim, hub, brake rotor and wheel trim | Axle, fork ends, calipers and fender |
| Rear wheel rotation | Tire, rim, hub, rotor and any wheel-mounted drive element | Axle, swingarm and caliper carrier |
| Telescopic front travel, when visible | Coupled lower wheel carriers, axle, calipers, fender and front-wheel joint | Upper fork members under the steering joint |
| Rear swingarm travel, when visible | Swingarm, rear axle, caliper carrier and rear-wheel joint | Frame pivot receiver and upper shock mount; shock endpoints determine its extension |
| Levers, grips and lamps | The separate pivoting lever or sleeve; lamp state on its host | Perch, handlebar core and housing; emission changes need their own delivery support |

Construct the support path into the body. A headstock needs a frame bridge and
receiving bore; every body crossed by an axle needs the intended passage;
a caliper body needs a rotor slot; a visible fastener needs material behind
its mounting face. Make bearing/contact faces and free clearances explicit.
Intentional seated contact differs from a solid housing passing through the
moving part. Do not exclude a whole mechanism from interference inspection.
After adding neighboring castings, adjusters or trim, trace the passage through
the evaluated assembly with only its intended pin/shaft omitted from the view
or ray query. Add any newly crossed body to the receiving edit. Check bearing
collar shoulders against the hub's actual receiving recess as well as the bore.

Test independent controls and useful combinations while the primary forms
are still sparse. Steering plus fork compression and wheel rotation reveals
different defects from any one motion alone. Check the intermediate sweep,
the visible endpoints, rotor/caliper separation, shell clearance and spanning
shock or cable attachments. Correct the receiving geometry, membership or
surrounding form that fails before repeating fasteners and trim. Finite pose
checks describe the inspected pairs and range; they do not certify every
intermediate contact or physical load.

## Construct a supported native joint

Use `joint.cut_axial_passage` on the complete explicitly named receiving stack,
then `joint.bind_joint` on its moving roots. The helper cuts no unlisted body
and creates no missing support. This compact synthetic example authors a base,
two cheeks, an independent blade/hub and an additional outboard casing. The
casing has a fitted bridge into the base; omitting it from the bore call would
leave the pin path blocked. These dimensions are illustrative scene units.
Run the block in an empty production scene:

```python
import bpy
import math
from joint import cut_axial_passage, bind_joint
from support_fit import seat_support_faces

def mesh(name, vertices, faces):
    data = bpy.data.meshes.new(name + " mesh")
    data.from_pydata(vertices, [], faces)
    data.update()
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    return obj

def block(name, lo, hi):
    x, y, z = lo
    X, Y, Z = hi
    vertices = [(x,y,z),(X,y,z),(X,Y,z),(x,Y,z),
                (x,y,Z),(X,y,Z),(X,Y,Z),(x,Y,Z)]
    return mesh(name, vertices,
        [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),
         (2,3,7,6),(3,0,4,7)])

base = block("Joint base", (-.45,-.65,-.66), (.40,.95,-.56))
left = block("Near cheek", (-.25,-.55,-.56), (.25,-.36,.28))
right = block("Far cheek", (-.25,.36,-.56), (.25,.55,.28))
casing = block("Crossing casing", (-.24,.65,-.22), (.24,.85,.25))
bridge = block("Casing bridge", (-.16,.68,-.56), (.16,.82,-.30))
# Cap 1 faces +Z, casing land 0 faces -Z. The bridge base stays fixed.
seat_support_faces(bridge, casing, face_pairs=[(1, 0)],
                   direction=(0,0,1), max_travel=.10)

# A separately authored exterior; the bore does not replace its cage.
profile = [(-.20,-.18),(.85,-.10),(1.05,.02),(.86,.16),(-.20,.22)]
n = len(profile)
blade = mesh("Moving blade", [(x,y,z) for y in (-.20,.20) for x,z in profile],
    [tuple(range(n)), tuple(reversed(range(n,2*n)))] +
    [(i,i+n,(i+1)%n+n,(i+1)%n) for i in range(n)])
def pin_part(name, radius, length, y):
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=radius,
        depth=length, location=(0,y,0), rotation=(math.pi/2,0,0))
    obj = bpy.context.object
    obj.name = name
    return obj

shaft = pin_part("Fixed pin", .080, 1.50, .20)
head = pin_part("Pin head", .12, .04, -.57)
collar = pin_part("Retaining collar", .12, .06, .88)
cutters = cut_axial_passage("Hinge passage",
    receivers=[left, blade, right, casing, collar],
    origin=(0,0,0), axis=(0,1,0),
    radius=.085, span=(-.68,.99))  # .080 shaft + .005 radial allowance
control = bind_joint("Blade rotation", moving=[blade],
    fixed=[left, right, casing, collar], origin=(0,0,0), axis=(0,1,0),
    limits=(-math.radians(25), math.radians(25)))

for obj in (base, left, right, casing, bridge, blade):
    bevel = obj.modifiers.new("Edge finish", "BEVEL")
    bevel.width, bevel.segments = .004, 2

# Ordinary native channels survive saving; no handler or import is needed to pose.
for frame, degrees in ((1,0),(17,25),(33,-25),(49,0)):
    control.rotation_euler.z = math.radians(degrees)
    control.keyframe_insert(data_path="rotation_euler", index=2, frame=frame)
bpy.context.scene.frame_start, bpy.context.scene.frame_end = 1, 49
bpy.context.scene.frame_set(1)
```

`radius` is the minimum inscribed bore radius, with the shaft clearance chosen
by the author. `span=(near, far)` is measured along the normalized world axis
from `origin`; it must extend beyond all named receiving material. Every receiver
gets its own retained cutter and Boolean. Its cutter follows the receiver, so
a rotating hub retains a rigid local hole. The original cage and independent
exterior remain editable. A failed multi-receiver call rolls back its changes.
Repeat the same passage name and receiver identities to revise its owned
cutters in place, retaining the segment count. Coordinate the support and pin
ends with a changed axis or span. An unrelated pre-existing hole needs its
own deliberate native edit; do not stack a fresh passage to disguise a no-op.

Binding returns a motion Empty under an oriented rest-frame Empty. Revolute
motion uses `control.rotation_euler.z` in radians; `kind='SLIDER'` uses
`control.location.z` along that frame's axis. Optional `limits=(min,max)` must
include neutral zero. An oblique slider needs this parent frame because an
object's location channels are expressed in its parent's coordinates. Bind
before adding motion keys or transform dependencies. Select disjoint moving
roots and actual fixed receiver meshes. For nesting, include the downstream
joint's **frame** once among the upstream moving roots, with its descendants
left attached. Do not also bind those descendants a second time.
For ordinary rigid attachments and actuator endpoint Empties, use the
[keep-world parenting example](#keep-the-neutral-world-pose-when-parenting).
Refresh the dependency graph before reading a newly positioned child or
parent's world matrix; a correctly aimed tracking frame cannot repair a mesh
that was attached at the wrong local position.

After reopening, retrieve `bpy.data.objects['Blade rotation']` and edit or
keyframe that native channel. Change an existing action's keys if the action
already owns the channel. Inspect the pin's complete passage, bearing lands,
retention reach and surrounding sweep on the evaluated geometry; names and
parenting do not establish those relationships. For a saved change of axis or
receiving span, coordinate the pin ends and supports as in the following
[shared-datum continuation](#construct-mating-parts-from-one-datum).

## Construct mating parts from one datum

Identify the contacting faces, every body along the receiving path and the
common axis before adding hardware. Design their exterior silhouettes
independently; derive the bores, seats and supports from that shared datum.
This synthetic hinge has a U-shaped fork, a separately shaped hub, an outboard
receiver with a fixed-base support and an unthreaded headed pin. The same pin
passes through the fork arms, hub and receiver. Cutting only the fork and hub
would leave the receiver blocking the path even with perfectly aligned axes.

Run this complete construction block in an empty production scene. The fork's
inner cheeks are at `±(hub_width / 2 + clearance)`; the hub's side faces are at
`±hub_width / 2`, measured in one native `Joint datum` frame. The receiver starts
at the positive outer cheek and has its own X/Z outline. Its support's upper
land lies inside its lower face; the wider base stays fixed during the later
span edit. The pin head bears on the negative outer cheek and its far end
extends beyond the receiver. The frame can be placed obliquely in the assembly.

```python
import bpy
import math
from mathutils import Matrix, Vector

hub_width, clearance = .46, .024
outer, receiver_width = .55, .18
support_inset = .025
axis = Vector((0, 0, 0))  # Datum-local X/Z position; direction remains datum Y.
mouth = hub_width / 2 + clearance

def mesh(name, vertices, faces):
    data = bpy.data.meshes.new(name + " mesh")
    data.from_pydata(vertices, [], faces)
    data.update()
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    return obj

def group(obj, name, indices):
    obj.vertex_groups.new(name=name).add(list(indices), 1, 'REPLACE')

# A single closed U-shaped cage, including the bridge behind the open mouth.
outline = [(-.8, -outer), (.42, -outer), (.42, -mouth),
           (-.44, -mouth), (-.44, mouth), (.42, mouth),
           (.42, outer), (-.8, outer)]
n = len(outline)
vertices = [(x, y, z) for z in (-.32, .32) for x, y in outline]
faces = [tuple(reversed(range(n))), tuple(range(n, 2*n))]
faces += [(i, (i+1) % n, (i+1) % n+n, i+n) for i in range(n)]
fork = mesh("Datum fork", vertices, faces)
for name, plane in (("mating:cheeks", mouth), ("mating:outside", outer)):
    group(fork, name, [i for i, (_, y, _) in enumerate(vertices)
                       if abs(abs(y)-plane) < 1e-6])

# This independent outline can be reshaped without changing the mating planes.
profile = [(-.27, -.18), (-.20, -.26), (.16, -.26), (.34, -.15),
           (1.15, -.11), (1.25, .07), (1.12, .23), (.22, .24),
           (-.17, .27), (-.27, .16)]
n = len(profile)
vertices = [(x, y, z) for y in (-hub_width/2, hub_width/2)
            for x, z in profile]
faces = [tuple(range(n)), tuple(reversed(range(n, 2*n)))]
faces += [(i, i+n, (i+1) % n+n, (i+1) % n) for i in range(n)]
hub = mesh("Datum hub", vertices, faces)
group(hub, "mating:sides", range(2*n))
hub.data.transform(Matrix.Translation(-axis))
hub.location = axis  # Native rotation origin coincides with the bores.

# A third receiving body has a real bore and a load path into a separate base.
profile = [(-.28, -.27), (.30, -.27), (.33, -.10),
           (.24, .24), (-.10, .28), (-.29, .11)]
n = len(profile)
vertices = [(x, y, z) for y in (outer, outer+receiver_width) for x, z in profile]
faces = [tuple(range(n)), tuple(reversed(range(n, 2*n)))]
faces += [(i, i+n, (i+1) % n+n, (i+1) % n) for i in range(n)]
receiver = mesh("Datum receiver", vertices, faces)
group(receiver, "span:near", range(n))
group(receiver, "span:far", range(n, 2*n))

vertices = [(-.34,.47,-.90), (.34,.47,-.90), (.34,.81,-.90), (-.34,.81,-.90),
            (-.18,outer+support_inset,-.27), (.18,outer+support_inset,-.27),
            (.18,outer+receiver_width-support_inset,-.27),
            (-.18,outer+receiver_width-support_inset,-.27)]
faces = [(0,3,2,1), (4,5,6,7), (0,1,5,4), (1,2,6,5), (2,3,7,6), (3,0,4,7)]
support = mesh("Datum support", vertices, faces)
group(support, "support:base", range(4))
group(support, "span:near", [4, 5])
group(support, "span:far", [6, 7])

# The cutter covers the complete asymmetric stack, with margin at both ends.
bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=.10,
    depth=2*outer+receiver_width+.2,
    location=axis+Vector((0,receiver_width/2,0)), rotation=(math.pi/2,0,0))
bore = bpy.context.object
bore.name = "Datum bore"
bore["refas_role"] = "construction"
bore.hide_render = True
bore.display_type = 'WIRE'
bore.hide_set(True)
for obj in (fork, hub, receiver):
    cut = obj.modifiers.new("Shared through bore", 'BOOLEAN')
    cut.operation, cut.solver, cut.object = 'DIFFERENCE', 'EXACT', bore
for obj in (fork, hub, receiver, support):
    bevel = obj.modifiers.new("Edge finish", 'BEVEL')
    bevel.width, bevel.segments = .012, 3

# One closed stepped pin: retain its radial shape while later revising each ring.
n = 48
rings = [(-outer-.055,.15), (-outer,.15),
         (-outer,.083), (outer+receiver_width+.035,.083)]
vertices = [(r*math.cos(2*math.pi*i/n), y, r*math.sin(2*math.pi*i/n))
            for y, r in rings for i in range(n)]
faces = [tuple(range(n)), tuple(reversed(range(3*n, 4*n)))]
faces += [(k*n+i, (k+1)*n+i, (k+1)*n+(i+1) % n, k*n+(i+1) % n)
          for k in range(3) for i in range(n)]
pin = mesh("Datum pin", vertices, faces)
for k, name in enumerate(("head-back", "head-seat", "shaft-seat", "tip")):
    group(pin, "span:"+name, range(k*n, (k+1)*n))
pin.location = axis
datum = bpy.data.objects.new("Joint datum", None)
bpy.context.collection.objects.link(datum)
for obj in (fork, hub, receiver, support, bore, pin):
    obj.parent = datum
    obj.matrix_parent_inverse = Matrix.Identity(4)
datum.location = (.3, -.2, .4)
datum.rotation_euler = (.24, -.31, .18)
bpy.context.view_layer.update()
```

Save this run as a native revision. In a **separate run opening that revision**,
resolve every object by name. This edit widens the hub and outer fork span,
revises the receiver and support top, extends the cutter and both pin ends,
and shifts the common bore/pin axis. Its named selections preserve independent
X/Z exterior edits and the support's fixed base. The full receiving path stays
open; changing the cutter alone would leave the pin short or its head floating.
Reuse the saved meshes, groups and modifiers. Use the neutral child transforms
above; restore a posed hub first. The datum may have another rigid rotation and
translation, with unit scale and the same identity parent inverses.

```python
import bpy
from mathutils import Matrix, Vector

fork, hub, receiver, support, bore, pin = [bpy.data.objects["Datum "+name]
    for name in ("fork", "hub", "receiver", "support", "bore", "pin")]
datum = bpy.data.objects["Joint datum"]
hub_width, clearance = .50, .020
outer, receiver_width = .63, .22
support_inset = .025
axis = Vector((.025, 0, .012))
bpy.context.view_layer.update()

def set_y(obj, group_name, value, signed=False):
    group = obj.vertex_groups[group_name].index
    to_datum = datum.matrix_world.inverted() @ obj.matrix_world
    inverse = to_datum.inverted()
    for vertex in obj.data.vertices:
        if any(g.group == group and g.weight > 0 for g in vertex.groups):
            point = to_datum @ vertex.co
            point.y = -value if signed and point.y < 0 else value
            vertex.co = inverse @ point
    obj.data.update()

set_y(hub, "mating:sides", hub_width/2, signed=True)
set_y(fork, "mating:cheeks", hub_width/2+clearance, signed=True)
set_y(fork, "mating:outside", outer, signed=True)
for obj, inset in ((receiver, 0), (support, support_inset)):
    set_y(obj, "span:near", outer+inset)
    set_y(obj, "span:far", outer+receiver_width-inset)
for name, y in (("head-back", -outer-.055), ("head-seat", -outer),
                ("shaft-seat", -outer), ("tip", outer+receiver_width+.035)):
    set_y(pin, "span:"+name, y)

# Move the pivot without moving the independently edited hub exterior.
shift = axis-hub.location
hub.data.transform(Matrix.Translation(-shift))
hub.location = axis
bore.location = axis+Vector((0,receiver_width/2,0))
half_depth = (2*outer+receiver_width+.2)/2
for vertex in bore.data.vertices:
    vertex.co.z = half_depth if vertex.co.z > 0 else -half_depth
bore.data.update()
pin.location = axis
bpy.context.view_layer.update()
```

Change one input at a time to inspect the mouth, gap, span and axis separately.
Hide the pin temporarily and look through **every** receiving body, including
any adjacent casting. Check the head's seat, far-end reach and support's upper
contact while its base stays fixed. Rotate the hub about local Y through a
small useful pose and restore neutral rotation. Compare fixed whole and close
views before and after each retained edit. Actual receiving walls, clearances
and support contact matter; parenting, a body name or an aligned cylinder does
not establish them. Surface mounting can place prepared hardware, but does not
construct a missing receiver, housing wall or support.

This recipe covers parallel planar seats, straight bores and small axis/span
changes inside the available material. The support base is fixed in the datum
frame; the upper support changes shape with the receiving span. It does not
infer participating bodies, add a controller or automatically refit after other
edits. The pin's far-end retention remains undesigned. There are no bearing
inserts, threads, load or manufacturing claims. This local construction does
not establish general reconstruction quality or reference fidelity. For a
folded skin overlap, use the paired shell constructor below; for independent
support caps on sloping lands, use
[support fitting](#seat-the-pads-of-an-independently-shaped-shell).

## Shape both sides of an overlap

Choose a source crop where a part ends in front of another. At corresponding
stations along that edge, read the outer crest, the end of the overhang and
the first visible line on the receiving part. Use a second view to supply
depth and the width of the support between the two covers. Preserve an open
window around an exposed pivot. Mark hidden depth as inferred. A highlight
running through a bend usually calls for a continuous cage. A clear
T-junction with a revealed strip can justify two separate shells.

For a lap, author the rails of both faces together in one coordinate frame.
The optional constructor builds the return of the near cover and the part
of the far panel behind it. Both have closed volume, including the ends.
This folded enclosure example uses just three stations and a single crest:

```python
from surface_patch import build_lapped_shells

lip = [(0, 0, 0), (.5, .08, .10), (1, .02, .04)]
far = [(0, -.60, .06), (.5, -.58, .19), (1, -.51, .10)]
crest = [(0, -.20, .11), (.5, -.15, .23), (1, -.18, .12)]
reveal = [(0, .32, -.12), (.5, .39, -.01), (1, .32, -.07)]
cover, seat = build_lapped_shells(
    "Folded cover", "Receiving panel", lip=lip,
    cover_rails=[far, crest], seat_rails=[reveal], outward=(0, 0, 1),
    cover_thickness=.04, seat_thickness=.035,
    overlap=(.07, .11, .08), clearance=(.012, .018, .012),
)
```

Order rails across the width from the cover toward the seat. Choose the number
of stations from changes in the visible edge. Each seat underlap follows the
adjacent cover span, and its upper land sits below the cover underside by the
given directional clearance. Thickness and clearance here are distances along
the authored station directions, not surface-normal wall measurements. For a closed bezel, set `cyclic=True` and trace
the perimeter once, omitting the duplicate endpoint. Place the exposed seat
rails down the return wall toward the aperture. Leave room behind the mouth
for the separately shaped inset face. Compare the visible rim width and
center depth in clay before tuning emission or coating. Thickness, overlap, clearance and outward can
vary by station. The native meshes are independent after creation. Select
`interface:lip` on the cover and `interface:underlip` or `interface:underlap`
on the seat to revise the interface. Keep the supporting member and any
moving pivot on their own rigid links. Inspect the whole limb and an oblique
close-up in motion before carrying the design to a repeated part.

## Edit a saved paired interface

When an existing cover edge needs to move, revise its receiving land and wall
dimensions together. `edit_lapped_shells` reads the live meshes and saved
`section:n` / `interface:*` groups of a compatible `build_lapped_shells` pair.
It works after saving and reopening; there is no controller or rebuild step.
For the three-station pair above, move only the middle station and revise its
wall thicknesses, overlap and clearance:

```python
import bpy
from surface_patch import edit_lapped_shells

cover = bpy.data.objects["Folded cover"]
seat = bpy.data.objects["Receiving panel"]
report = edit_lapped_shells(
    cover, seat, sections=[1], lip=[(.5, .10, .11)],
    cover_thickness=.03, seat_thickness=.03,
    overlap=.09, clearance=.012,
)
```

Supply lip positions and optional outward directions in world coordinates;
all dimensions and `tolerance` are world distances. A dimension may be scalar
or one value per selected station. Omitted values come from the current pair.
The cover lip, its underside and the receiving underlip/underlap move together.
Changing thickness or outward also adjusts that station's inner skin. Other
exterior rails and unselected stations stay exact. Topology, mesh identity,
materials, UVs, groups, parents and modifiers remain in place.

This operation needs the original sparse strip correspondence and compatible
station relationships. Native edits may reshape the exterior while preserving
those relations. It does not pair arbitrary imported meshes or repair an
inconsistent interface. Reflected/singular transforms, shared mesh data and
shape keys are unsupported; ordinary parents and nonuniform positive transforms
are supported. Invalid proposals leave both cages unchanged.

Inspect the changed junction in the complete assembly and an oblique close-up.
Dimensions apply to the basis cage at authored stations, before retained
modifiers. The faces between stations and the finished surfaces still need
inspection for clearance; a successful call does not prove global collision
freedom or resemblance to the reference.

## Cut a seated cover from the housing

Read the original plate edge against the casing in the front and three-quarter views. A fold in a continuous outer wall carries the highlight around the corner. Give that turn to the housing cage. A cut line around a removable hatch belongs to a pocket or opening in that housing. Trace the boundary through changes of slope before choosing its width. Reserve stand-offs for the supported gaps visible in the source. Use an actual opening and shaped louvres where the source reveals a vent.

For a flush hatch over a blind service well, cut its outline into the receiving cage. Select the connected faces inside the outline, surrounded by retained exterior faces. `cut_seated_cover` replaces the original skin there with an integral jamb, bearing land and deeper floor. The new independent lid inherits the original folded face patch, materials, top UVs, deform groups and object transform. On a twisted field, the bearing and lid underside share their facets so the two sides keep the same diagonal after export. When authoring directly, carry that triangulation through the whole bearing strip, including its inner edge. Check the floor and the rim separately on the delivered mesh. Straight panel fields can stay sparse. The example uses mesh-local lengths and an authored opening direction.

```python
from seated_cover import cut_seated_cover

lid = cut_seated_cover(housing, 'Service lid', faces=footprint_faces,
    axis=(0, 0, 1), seam=.002, thickness=.008, land=.012,
    pocket_depth=.040, clearance=.0005)
```

`seam` insets the lid along the skin. `land` is the receiving width beneath its rim. `thickness` and `clearance` locate the bearing along `axis`, and `pocket_depth` extends past it to the floor. Use a single disk facing the opening direction with room inside the body. This operation works on the original cage before custom split normals or shape keys. Inspect new return-wall UVs, inside clearance and bevel widths after finishing. For a real open cavity or a cover supported only on bosses, directly model that section into the host.

Compare the whole casing and the same grazing crop in solid color and geometric normals. At both ends and a middle station, inspect which face is nearest and follow the mounting face of each visible fastener. Retain a narrow reveal where a lid separates. A contrasting background should appear only along intentional apertures or stand-offs. Sample a moving pose when the housing is rigged.

## Seat the pads of an independently shaped shell

Trace the defining cross-sections of a raised shroud and the line of its free edge in the reference. Shape its outer faces and their transitions first, using the section example below or another construction that gives the needed controls. Shape the returned wall separately from the broad face. Place short stand-offs on its inner surface where support is visible or needed for the intended motion. An apparent dark line can be the wall turning away, a shadow gap that reappears after a pad, or the mouth of an actual opening. An edge-on view and a section through the support resolve different questions.

To seat existing stand-offs, select each terminal cap on the shell and its corresponding planar land on the carrier. In this example the cage has two independently placed pads facing local down. Polygon numbers come from the author's cages. Rotate the approach vector into world coordinates when the object is rotated.

```python
from mathutils import Vector
from support_fit import seat_support_faces

# Each pair is (pad cap on the shell, receiving land on the carrier).
seat_support_faces(shroud, carrier, face_pairs=[(cap_front, land_front),
                                                (cap_rear, land_rear)],
                   direction=shroud.matrix_world.to_3x3() @ Vector((0, 0, -1)),
                   max_travel=0.15)
```

The operation extends or trims the existing wall ends to place the complete convex cap inside its chosen convex planar land. Each cap can meet a different slope. Its shoulder must stay upstream throughout the adjustment. The other vertices, painted UVs and indices stay in place. Supply an editable single-user base cage before deformation or finishing modifiers. A support crossing a fold needs an authored split or a different seat. After changing the carrier, run the fit again within the new bound. Inspect surrounding clearance, the free edge and a moving pose on the finished assembly.

## Establish scale and hierarchy before detail

Choose world units and a repeatable front/up convention. Resolve overall
length and major segment lengths together, distinguishing a connector's
diameter from a segment's length. Record conflicting dimensions and inferred
depth. Perspective and differently posed views may not share a projection.

Separate the load-bearing skeleton, moving joint housings, removable panels
and decorative hardware. Build readable primary masses, spaces between parts
and joint centers before screws, cables or labels. Use a few purposeful panel
profiles with thickness and bevels rather than a stack of boxes that only
matches one silhouette. Follow the reference's asymmetry where visible.

For a rotating joint, lay out the pivot axis in both adjoining links. Give the fixed link a seat or fork and the moving link a mating hub. Shape the outer cover around that assembly and its sweep. Distinguish a cover's removal direction and flange from a continuous rib that stiffens the housing. For a slider, the corresponding relation is a rail, carriage and travel envelope. Test the neutral pose, an intermediate pose and the requested limit with both sides visible. Keep unseen bearings or fasteners as inferences and model them only when the visible form or intended motion needs them.

Vary a shell's section width, depth, center and tilt along its length. Shape
the broad face, returning side wall and free edge together, then inspect the
gap to the next layer from a side or grazing view. A seam line on a broad flat
plate does not demonstrate overlapping armor. Keep exposed mechanisms visible
while giving each outer plate enough volume to read under the fixed lights.

Treat shell thickness as a design constraint. Where it is fixed, revise
curvature, panel spacing or local shape to resolve interference. Where it may
vary, `grade_thickness` from `thickness_field.py` grades explicit vertex values
along supplied edges while retaining minimums and protected values. All lengths
must share one unit; `max_gradient` is thickness change per edge length. This
helper returns a numeric field without constructing or measuring a geometric
wall or checking collisions. Use the [inward-wall recipe](#give-an-authored-skin-an-inward-wall)
when the task is to make the material wall itself.
Requested and minimum thicknesses may be scalars or per-vertex values; optional
`caps` maps vertex indices to upper thickness bounds. Protected indices retain
their requested values. Conflicting bounds return `FAIL` without a field.

For a reviewed mesh, apply non-rigid object/parent transforms first. This
example converts source coordinates and thickness to metres, then maps an
accepted field to a dedicated group on the intended ordinary Solidify modifier.
Use no even-thickness correction, clamping or inverted group influence:

```python
from thickness_field import grade_thickness

scale = bpy.context.scene.unit_settings.scale_length
result = grade_thickness(
    [tuple(c * scale for c in vertex.co) for vertex in obj.data.vertices],
    [tuple(edge.vertices) for edge in obj.data.edges], requested_m,
    minimum=minimum_m, max_gradient=maximum_taper, protected=protected_ids,
)
if result['status'] != 'PASS':
    raise ValueError('No thickness field satisfies the declared bounds')
field = result['vertexThickness']
nominal = max(field)
group = obj.vertex_groups.get('ShellThickness') or obj.vertex_groups.new(name='ShellThickness')
for index, thickness in enumerate(field):
    group.add([index], thickness / nominal, 'REPLACE')
solidify.thickness = nominal / scale
solidify.vertex_group = group.name
solidify.thickness_vertex_group = 0.0
solidify.solidify_mode = 'EXTRUDE'
solidify.use_even_offset = False
solidify.thickness_clamp = 0.0
solidify.invert_vertex_group = False
```

For outward normals and an exterior to preserve, use `solidify.offset = -1`.
Reuse the intended modifier and inspect its actual evaluated interior, rims,
openings and neighboring parts. Subdivision or deformation can change the field
between source vertices; verify the resulting shell in required poses.

## Give an authored skin an inward wall

Shape one exterior skin with the planar fields, angular breaks and curved
returns the part needs. Add its material wall inward from that skin; separately
shrinking or scaling another outline does not maintain normal wall spacing at
curved corners. Keep exterior shape, material thickness, mounting clearance and
edge finish independently editable.

For an open skin, orient normals outward and establish units and rigid
object/parent transforms before adding native Simple/EXTRUDE Solidify.
`offset=-1` retains the authored outer skin; the later small bevel intentionally
finishes its edges. Even offset can improve spacing at bends, but neither it nor
the thickness property guarantees exact normal spacing or a global minimum on
a faceted cage. Inspect the actual inner wall at planes, bends and curved
corners. If offsets cross or an inner radius collapses, revise the cage,
thickness or local construction. Clamping can reduce thickness. An existing
closed wall needs no second Solidify; author explicit inner geometry when its
shape has a separate design requirement.

Run this synthetic construction in an empty scene. Coordinates are metres,
with unit object and parent scale. One exterior has a broad plane, a shared
angular crease, a rolled shoulder, rounded corners and a free rim. Four lands
rise from one closed carrier cage to meet its planar underside. Solidify makes
a closed material wall, a retained Boolean cuts through it, then Bevel finishes
the edges. The hole is through the shell; the carrier below remains a separate
part. Cut every intervening part if an assembly passage is required.

```python
import bpy
import bmesh
import math
from mathutils import Matrix

bpy.context.scene.unit_settings.scale_length = 1.0

# One authored exterior: flat field, rolled shoulder, rounded corner and rim.
width, height, corner, roll, rise = .110, .060, .012, .008, .010
thickness = .002

def ring(w, h, radius, z):
    points = []
    for x, y, start in ((w/2-radius,h/2-radius,0),
                        (-w/2+radius,h/2-radius,90),
                        (-w/2+radius,-h/2+radius,180),
                        (w/2-radius,-h/2+radius,270)):
        for step in range(9):
            angle = math.radians(start + step*90/8)
            points.append((x+radius*math.cos(angle), y+radius*math.sin(angle), z))
    return points

rows = []
for step in range(17):
    angle = math.pi*step/32
    spread = roll*math.sin(angle)
    rows.append(ring(width+2*spread, height+2*spread,
                     corner+spread, rise+roll*math.cos(angle)))
rows.append(ring(width+2*roll, height+2*roll, corner+roll, 0))
n = len(rows[0])
vertices = sum(rows, [])
faces = [tuple(range(n))]
faces += [(k*n+i, (k+1)*n+i, (k+1)*n+(i+1)%n, k*n+(i+1)%n)
          for k in range(len(rows)-1) for i in range(n)]
mesh = bpy.data.meshes.new('Independent outer skin')
mesh.from_pydata(vertices, [], faces)
bm = bmesh.new()
bm.from_mesh(mesh)
# Split first, then move one side: a real shared angular crease in the cage.
bmesh.ops.bisect_plane(bm, geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
    plane_co=(-.035,0,0), plane_no=(1,0,0), dist=1e-8)
for vertex in bm.verts:
    vertex.co.z += max(0, -.035-vertex.co.x)*.20
bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.to_mesh(mesh)
bm.free()
mesh.update()
shell = bpy.data.objects.new('Independent shell', mesh)
bpy.context.collection.objects.link(shell)
wall = shell.modifiers.new('Inward material wall', 'SOLIDIFY')
wall.solidify_mode = 'EXTRUDE'
wall.thickness, wall.offset = thickness, -1
wall.use_even_offset = True
wall.use_quality_normals = True
wall.thickness_clamp = 0

# Cut the closed material wall. The source skin and native cutter stay editable.
bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=.009, depth=.060,
                                   location=(.015,0,.010))
cutter = bpy.context.object
cutter.name = 'Shell aperture'
cutter['refas_role'] = 'construction'
cutter.hide_render = True
cutter.display_type = 'WIRE'
cutter.hide_set(True)
cut = shell.modifiers.new('Actual through opening', 'BOOLEAN')
cut.operation, cut.solver, cut.object = 'DIFFERENCE', 'EXACT', cutter
finish = shell.modifiers.new('Small edge finish', 'BEVEL')
finish.width, finish.segments = .0003, 2
finish.limit_method = 'ANGLE'

# Four flat receiving lands rise out of one closed carrier cage.
# Contacts lie beneath the broad plane; the surrounding carrier stays lower.
xs = [-.050,-.030,-.022,0,.022,.030,.050]
ys = [-.030,-.020,-.012,0,.012,.020,.030]
points = [(x,y, rise+roll-thickness if i in (1,2,4,5) and j in (1,2,4,5)
           else -.006) for j,y in enumerate(ys) for i,x in enumerate(xs)]
points += [(x,y,-.010) for y in ys for x in xs]
faces = []
for j in range(6):
    for i in range(6):
        a = j*7+i
        faces += [(a,a+1,a+8,a+7), (a+49,a+56,a+57,a+50)]
boundary = list(range(7)) + [j*7+6 for j in range(1,7)]
boundary += list(range(47,41,-1)) + [j*7 for j in range(5,0,-1)]
faces += [(a,a+49,b+49,b) for a,b in zip(boundary,boundary[1:]+boundary[:1])]
data = bpy.data.meshes.new('Receiving carrier cage')
data.from_pydata(points, [], faces)
data.update()
carrier = bpy.data.objects.new('Receiving carrier', data)
bpy.context.collection.objects.link(carrier)
carrier.vertex_groups.new(name='mating:lands').add(
    [j*7+i for j in (1,2,4,5) for i in (1,2,4,5)], 1, 'REPLACE')
datum = bpy.data.objects.new('Shell datum', None)
bpy.context.collection.objects.link(datum)
for obj in (shell, cutter, carrier):
    obj.parent = datum
    obj.matrix_parent_inverse = Matrix.Identity(4)
datum.location = (.12,-.04,.08)
datum.rotation_euler = (.18,-.24,.14)
bpy.context.view_layer.update()
```

Save a native revision, then run the following block after reopening it. This
selected width edit retains the corner/return profiles and wall modifier,
while moving the receiving lands with the shell. The carrier's boundary and
base stay fixed; its connected support slopes adapt. Keep the lands within
usable support and inspect clearance around the finished shell. These contacts
sit under the unchanged plane. A changing curved underside needs a refit to its
actual surface; nominal thickness or a common parent cannot determine contact.

```python
import bpy

shell = bpy.data.objects['Independent shell']
carrier = bpy.data.objects['Receiving carrier']
increase = .010  # The shell gains 10 mm in width; its return radius stays fixed.
for vertex in shell.data.vertices:
    if abs(vertex.co.x) > 1e-7:
        vertex.co.x += increase/2 if vertex.co.x > 0 else -increase/2
shell.data.update()

# Move the receiving lands with the same width edit. Their support slopes adapt;
# the carrier's outer wall and base remain at their original coordinates.
lands = carrier.vertex_groups['mating:lands'].index
for vertex in carrier.data.vertices:
    if any(g.group == lands and g.weight > 0 for g in vertex.groups):
        vertex.co.x += increase/2 if vertex.co.x > 0 else -increase/2
carrier.data.update()
bpy.context.view_layer.update()
```

Inspect the full modifier result, including the aperture wall and free rim.
This example's sampled normal distances are about 2.000 mm on its planar and
angled faces and 2.015–2.043 mm at three curved-corner samples, before and after
the edit. Finite faceting explains the difference from its nominal 2 mm; these
observations do not certify every point or a manufacturing tolerance.

`grade_thickness` in the [field example](#establish-scale-and-hierarchy-before-detail)
returns numeric vertex values; it does not build or measure this wall.
The [paired-lap example](#shape-both-sides-of-an-overlap) uses thickness and
clearance along authored station directions, rather than normal wall distances.

## Interpolate corresponding sections

Use `surface_patch.build_sections` when successive cross-sections and
corresponding features such as a crest, a hollow or an edge describe the form.
A native cage, curves or sculpting can supply those controls as well; choose
by the shape and the next edit. Locate the major outline corners and the
boundaries of broad faces before sampling. Each part needs its own section
layout: a flat field, angular side and rolled edge differ from a continuously
curved band. A carrier surface can locate contacts without determining those
exterior faces. Use the form guide's image-to-plane mapping when explicit
source-view landmarks help place the initial sections.

Author each section with `LINEAR` (two points) or `BEZIER` (four
points) segments. Every section must have the same segment count and order;
put the same feature at the same segment junction even when its position moves.
This correspondence applies within one surface; a different part can need a
different segment layout. Preserve both broad face regions and the line where
their directions change.

`parameters` gives one strictly increasing station value per section; it need
not be a coordinate axis. `profile_divisions` gives one positive interval count
per segment, shared by all sections. `section_divisions` gives one count per
adjacent station pair. This retains every authored section and segment junction
without arc-length resampling or a separate grid/indexing implementation.

```python
from surface_patch import build_sections

# Synthetic cover: broad plane, sloping side, small rolled turn, straight return.
# Author the coordinates from the reference for a real part.
sections = [
    [('LINEAR', ((-.42, 0, .32), (.20, 0, .32))),
     ('LINEAR', ((.20, 0, .32), (.42, 0, .18))),
     ('BEZIER', ((.42, 0, .18), (.45, 0, .159), (.47, 0, .13), (.47, 0, .10))),
     ('LINEAR', ((.47, 0, .10), (.47, 0, .02)))],
    [('LINEAR', ((-.56, .45, .32), (.30, .45, .32))),
     ('LINEAR', ((.30, .45, .32), (.56, .45, .12))),
     ('BEZIER', ((.56, .45, .12), (.60, .45, .089), (.64, .45, .08), (.64, .45, .045))),
     ('LINEAR', ((.64, .45, .045), (.64, .45, -.035)))],
    [('LINEAR', ((-.46, 1, .32), (.32, 1, .32))),
     ('LINEAR', ((.32, 1, .32), (.44, 1, .235))),
     ('BEZIER', ((.44, 1, .235), (.47, 1, .214), (.49, 1, .195), (.49, 1, .17))),
     ('LINEAR', ((.49, 1, .17), (.49, 1, .025)))],
]
profile_divisions = [1, 1, 5, 1]
panel = build_sections('Faceted cover', sections=sections,
    parameters=[0, .45, 1], profile_divisions=profile_divisions,
    section_divisions=[2, 2], interpolation='LINEAR',
    feature_names=['inner', 'break', 'roll-start', 'roll-end', 'edge'])

# Smooth only the rolled faces. Retain the deliberate break as an ordinary
# sharp edge selection; broad planes and straight returns keep flat shading.
for face in panel.data.polygons:
    # Face columns follow the declared profile intervals, even as height varies.
    column = face.index % sum(profile_divisions)
    face.use_smooth = sum(profile_divisions[:2]) <= column < sum(profile_divisions[:3])
crease = panel.vertex_groups['feature:break'].index
crease_ids = {v.index for v in panel.data.vertices
              if any(g.group == crease for g in v.groups)}
for edge in panel.data.edges:
    if all(i in crease_ids for i in edge.vertices):
        edge.use_edge_sharp = True

# Deepen only the free return. The broad face and its break stay in place.
edge = panel.vertex_groups['feature:edge'].index
for vertex in panel.data.vertices:
    if any(g.group == edge for g in vertex.groups):
        vertex.co.z -= .015
panel.data.update()
wall = panel.modifiers.new('Inward wall', 'SOLIDIFY')
wall.thickness, wall.offset = .012, -1
wall.use_even_offset = False

# A different part has its own curved section, not another copy of the cover.
band = build_sections('Curved band', sections=[
    [('BEZIER', ((-1, 0, .05), (-1, 0, .24), (-.72, 0, .24), (-.72, 0, .05)))],
    [('BEZIER', ((-1.05, .65, .07), (-1.05, .65, .29), (-.74, .65, .29), (-.74, .65, .07)))],
], parameters=[0, .65], profile_divisions=[8], section_divisions=[2],
   interpolation='LINEAR', feature_names=['left', 'right'])
for face in band.data.polygons:
    face.use_smooth = True
band_wall = band.modifiers.new('Band wall', 'SOLIDIFY')
band_wall.thickness, band_wall.offset = .01, -1
band_wall.use_even_offset = False
```

The cover's broad field remains in one plane while its outline changes at the
middle station. The break's position, side slope, roll and return depth vary
independently at each station. The sloping face turns at `break`; only the roll uses
curved handles. Linear longitudinal interpolation retains the authored change
of direction. The band uses a different profile and real transverse curvature.
These are synthetic choices, not a default armor template. Select smooth/sharp
shading from the authored regions after the geometry reads correctly. Size any
later bevel to the edge; it should not consume the broad face or move its break.

Save and reopen the native before the next block. These new break positions
reshape both adjoining fields while retaining the outside rails, end profiles,
roll and return. Edit the full sampled rail, including the intermediate rows;
the vertex group is a selection, not a live section generator.

```python
import bpy

panel = bpy.data.objects['Faceted cover']
group = panel.vertex_groups['feature:break'].index
rail = sorted((point for point in panel.data.vertices
               if any(weight.group == group for weight in point.groups)),
              key=lambda point: point.co.y)
for point, x in zip(rail, (.20, .295, .39, .355, .32), strict=True):
    point.co.x = x
panel.data.update()
```

The wall extends inward from this independently authored exterior. Its inward offset
does not change the broad face or the return's depth. The modifier value is not
an exact surface-normal thickness at every bend; see the
[inward-wall recipe](#give-an-authored-skin-an-inward-wall) for that distinction. Inspect the rim and
the underside at both ends and the middle before placing it on a carrier.
Fit the intended pads or flange, then inspect the free gap; area-wide projection
would replace this exterior with the carrier's shape. Where a panel crosses
an aperture or joint, shape or trim that panel's own boundary to preserve the
opening. Cutting only the underlying body leaves later panels across the bore.

Build the receiving body to fit behind these finished sections. For a top panel,
compare the carrier's upper surface with the panel's inner face at the same
positions; for a side panel, use its local outward direction. Include both the
wall and the intended free clearance. Check broad interior points as well as
the perimeter, and sample between authored rows where either surface bends.
If the provisional carrier crosses the panel, reshape or recess that carrier
while retaining the required visible skin. Use `inspect --intersections` to
check the changed carrier against its scene neighbors and later the whole
assembly, including its declared motion states. A deliberately mating pad needs
an actual receiving face; acknowledge only its bounded contact region when
necessary. Native ray casts or a temporary Boolean can answer a supplementary
local question. See [native intersection inspection](production-topology.md#inspect-intersections-and-motion).
A distant clean silhouette and valid individual meshes do not establish this
assembled fit.

The default `CUBIC` uses cubic Hermite interpolation with one shared derivative
per station along each sampled rail: centered spanning secants inside, one-sided
secants at the ends. It interpolates already sampled profile columns between
stations; transverse curvature still comes from the authored endpoints and
handles. The mathematical rails have continuous first derivatives;
the output is their sampled mesh, not an exact continuous CAD surface. CUBIC
can overshoot and does not guarantee smoothness across profile junctions or
prevent intersections. Use `interpolation='LINEAR'` for deliberate straight
longitudinal spans. Inspect ridges, hollows and end transitions in the render.

The result has `section:0`, `section:1`, … groups for the authored rows and
`feature:<name>` groups along segment junctions. Omitted feature names default
to `0`, `1`, … . Groups are ordinary selections, not live profile controls.
Choose enough samples for the needed curvature while keeping later edits
manageable. A division count of one creates a coarse cage; native Subdivision
can then change its shape and move it away from the authored sections. Add
thickness, crease weights, shading or shape keys deliberately. No caps, seam
weld, modifiers, control objects or handler are added. For branching boundary
networks or explicit end-boundary control, use the patch operation below.

## Create surfaces from outlines and sections

Use `surface_patch.py` when a network of outlines and cross-sections describes
the intended shape. Add interior boundaries at a crown, shoulder or crease;
four perimeter curves alone may not control the face between them. Use section
profiles or another native construction when those controls better express the
interior. `sample_profile` samples explicit `LINEAR`
segments (two control points) or cubic `BEZIER` segments (four control points).
For straight spans, omitting `divisions` retains only the authored corners. Supply one positive count per segment for curved profiles or for an exact match to a neighbouring boundary. Choose the controls from the reference before sampling: smooth
interpolation cannot supply a missing fold, panel break or proportion.

`build_surface` creates ordinary mesh patches from named boundaries. Each
patch lists **bottom, right, top, left**; bottom/top run left-to-right and
left/right run bottom-to-top, not around the perimeter. Each use is
`(boundary_name, reverse)`; opposite sides need equal sample counts. Reusing
the same name shares actual vertex IDs. Equal coordinates under different
names do not request a global weld. Corners must meet consistently.
Samples correspond by index, not arc length: align feature junctions on opposite
profiles, or split the patch at a shoulder, fold or opening corner. Equal counts
alone do not align those features.

For a concave outline or an opening, place the corner junctions and split the
surrounding face into four-sided regions. Choose each connector in three
dimensions; shrinking the whole outline toward its average point can make
those regions cross. The following complete example authors one asymmetric
window surround. Its left face is flat, its right face rises across a shared
fold to an explicitly bowed outer rail, and its six-sided mouth continues into
a returned wall. An interior shoulder separates the broad face from the slope
down to the mouth. All four rails are independently specified; the shoulder is
not interpolated at a fixed fraction of the outer-to-mouth distance.

```python
import bpy
from surface_patch import sample_profile, build_surface
from surface_mount import place_on_surface

def line(a, b):
    return sample_profile([('LINEAR', (a, b))])

outer = [(-.58,-.38,0), (0,-.42,0), (.62,-.36,.248),
         (.60,.40,.24), (0,.44,0), (-.62,.36,0)]
shoulder = [(-.44,-.28,0), (0,-.30,0), (.42,-.25,.215),
            (.40,.29,.20), (0,.33,0), (-.46,.27,0)]
mouth = [(-.28,-.16,0), (0,-.18,0), (.25,-.12,.10),
         (.24,.18,.096), (0,.22,0), (-.30,.16,0)]
throat = [(-.28,-.16,-.06), (0,-.18,-.06), (.25,-.12,.04),
          (.24,.18,.036), (0,.22,-.06), (-.30,.16,-.06)]
edges, patches = {}, {}
for i in range(6):
    j = (i + 1) % 6
    edges[f'outer:{i}'] = line(outer[i], outer[j])
    edges[f'shoulder:{i}'] = line(shoulder[i], shoulder[j])
    edges[f'mouth:{i}'] = line(mouth[i], mouth[j])
    edges[f'throat:{i}'] = line(throat[i], throat[j])
    edges[f'face:{i}'] = line(outer[i], shoulder[i])
    edges[f'inset:{i}'] = line(shoulder[i], mouth[i])
    edges[f'depth:{i}'] = line(mouth[i], throat[i])
# Only this outside span curves; the matching mouth and throat stay straight.
edges['outer:2'] = sample_profile([('BEZIER',
    (outer[2], (.72,-.12,.33), (.72,.18,.35), outer[3]))], divisions=[4])
for rail, points in (('shoulder', shoulder), ('mouth', mouth), ('throat', throat)):
    edges[f'{rail}:2'] = sample_profile([
        ('LINEAR', (points[2], points[3]))], divisions=[4])
for i in range(6):
    j = (i + 1) % 6
    patches[f'face:{i}'] = ((f'outer:{i}', False), (f'face:{j}', False),
                           (f'shoulder:{i}', False), (f'face:{i}', False))
    patches[f'inset:{i}'] = ((f'shoulder:{i}', False), (f'inset:{j}', False),
                            (f'mouth:{i}', False), (f'inset:{i}', False))
    patches[f'return:{i}'] = ((f'mouth:{i}', False), (f'depth:{j}', False),
                             (f'throat:{i}', False), (f'depth:{i}', False))
surround = build_surface('Folded window surround', boundaries=edges, patches=patches)
wall = surround.modifiers.new('Material thickness', 'SOLIDIFY')
wall.thickness, wall.offset = .008, -1
wall.use_even_offset = False
bevel = surround.modifiers.new('Small edge radius', 'BEVEL')
bevel.width, bevel.segments = .0015, 2

# A rigid foot has its own shape and one explicit contact plane.
footprint = [(-.025,-.018,0), (.025,-.018,0),
             (.025,.018,0), (-.025,.018,0)]
vertices = footprint + [(x,y,.025) for x,y,z in footprint]
faces = [(0,3,2,1), (4,5,6,7), (0,1,5,4),
         (1,2,6,5), (2,3,7,6), (3,0,4,7)]
mesh = bpy.data.meshes.new('Mounting foot')
mesh.from_pydata(vertices, [], faces)
mesh.update()
foot = bpy.data.objects.new('Mounting foot', mesh)
bpy.context.collection.objects.link(foot)
place_on_surface(foot, surround,
    ray_origin=(-.44,-.27,.25), ray_direction=(0,0,-1), tangent=(1,0,0),
    contact_points=footprint, clearance=.0005, max_distance=.30, max_gap=.0008)
```

Each `shoulder` edge belongs to the outside face and the inset face; each
`mouth` edge belongs to an inset face and a return wall. No face spans the
aperture. The fold uses shared `face:1`, `face:4` and adjoining `inset` edges. The return depth and
material thickness are separate choices. Four quads express the bowed outside
span while its mouth remains straight; the other planar fields stay sparse.
The fold and this selected curvature need no Subdivision. Add samples or curved
profiles where the observed surface turns continuously, retaining the same
boundary samples on adjoining patches.

After saving and reopening, move only the right shoulder. Both incident face
fields follow the same vertices; the authored outer, mouth and return-wall
vertices stay fixed. Solidify and Bevel may change the evaluated inner wall
as adjacent faces turn; inspect its thickness and clearance after the edit.
The mounting foot sits on the unchanged left field.

```python
import bpy

surround = bpy.data.objects['Folded window surround']
group = surround.vertex_groups['boundary:shoulder:2'].index
for point in surround.data.vertices:
    if any(weight.group == group for weight in point.groups):
        point.co.x += .025
        point.co.z += .035
surround.data.update()
```

The four boundaries determine the interior with Coons interpolation; their
samples are not resampled, apart from Blender's native float32 mesh storage.
The joined patches have one cage boundary at each reused name, not two
separately generated edges. Boundary and patch vertex groups
support later ordinary mesh edits. Native Solidify, Bevel, Subdivision or Shape
Keys can be added deliberately; no control objects, handler or rebuild are
required to edit the saved mesh. Use a modest cage density and inspect the
evaluated form. The operation does not guarantee tangent continuity, prevent
all interior intersections or judge reference resemblance. Inspect a neutral or
reflective material for unintended folds and reflection breaks, distinguishing
intentional creases. If the generated interior is unsuitable, change the patch
layout, section controls or construction; retain required shared boundaries and
clearances. More samples do not fix incorrect curvature. Inspect the mouth from
an oblique view: the visible depth should come from its returned wall, and
background should appear through the intended aperture. The foot is fitted
rigidly to one named host rather than moving its vertices onto whichever panel
is nearest. After a host edit, fit it again or use the native binding below when
the target topology remains compatible.

For a window surround, define the opening and the surrounding frame's width,
depth and inward return together. A pillar has a section between different
glass boundaries; collapsing both glass edges onto one line removes that
section. Derive removable panels or moving glazing from the same design
curves with deliberate inset/clearance, while retaining separate objects for
their motion. Use linear boundaries for planar features instead of smoothing
every edge. Add hardware in its local mounting frame and use the evaluated
host with `place_on_surface` below at initial placement, or `bind_on_surface`
when the rigid detail must follow later host edits.

## Shape a feature in the host faces

| Observed relationship | Native construction | Check during shaping |
| --- | --- | --- |
| Continuous skin, crease or pressed rib | Split the host along the feature rails. Move the shared crest or valley vertices and design both side slopes. | A section through the fold shows the intended turn. Every interior rim edge has two incident faces. |
| Integral raised land or recessed pocket | Select the host faces across the fold and inset the region together. Shape the return and floor inside that perimeter. | Inspect depth, wall angle and remaining material. The old spanning face would close the cavity and must be absent. |
| Removable cover on a bent seat | Cut the receiving skin and derive the cover and its bearing from that footprint. See the seated cover section above. | Compare the seam, backed land and return at both ends and midspan. |
| Moving link, cover or hinge | Keep the joint axis, pivot hierarchy and moving shell independent of the seat. | Inspect the gap and occlusion through the requested motion. |
| Applied graphic or contacting hardware | Use a material/decal, or mount the separate foot to the actual seat. | Look behind the foot and along the surface from an oblique view. |

The following native edit operates on an ordinary, single-user hard-surface cage in Object Mode before rigging or custom normals. First cut the footprint into the host, including the edge where the receiving surface changes direction. Supply the connected face indices inside that footprint, surrounded by retained host faces. Set `land_width` and signed `relief_depth` in mesh-local units. Use a positive width, negative depth for a depression, and a width and depth that fit the local section and remaining wall.

```python
import bmesh

bm = bmesh.new()
try:
    bm.from_mesh(host.data)
    bm.faces.ensure_lookup_table()
    footprint = [bm.faces[i] for i in face_indices]
    bm.normal_update()
    bmesh.ops.inset_region(
        bm, faces=footprint, use_boundary=True, use_even_offset=True,
        use_interpolate=True, thickness=land_width, depth=relief_depth,
    )
    bm.normal_update()
    bm.to_mesh(host.data)
    host.data.update()
finally:
    bm.free()
```

This edits one region across its internal edges. Follow the rim around the bend in wireframe and inspect the floor and outside skin in section. If a varying slope or asymmetric return defines the design, position the inner rail and floor vertices directly. For a sharp continuous fold, moving the existing rail can already supply the required shape. Joining objects, welding nearby vertices or projecting an overlay cannot remove the buried faces of a stacked construction. Preserve UV splits and material assignments at the perimeter, and inspect new rim UVs if they will carry a texture.

## Join existing cage boundaries

Use `bridge_boundaries` from `boundary_bridge.py` to connect two existing open
edge chains or two closed loops in one ordinary mesh. Choose equal-length ordered vertex indices
with explicit `boundary_a[i]` to `boundary_b[i]` correspondence. Each selected
edge must have exactly one adjacent face; the boundaries must be disjoint.
Boundary positions set the transition span. Place them where the source's
fold or panel transition begins and ends before joining.

```python
from boundary_bridge import bridge_boundaries

joined = bridge_boundaries(
    cage, boundary_a, boundary_b,
    cuts=6, interpolation="SURFACE", smoothness=1.0,
    max_bulge=allowed_world_bulge, material_index=patch_material_slot,
)
patch_group = cage.vertex_groups.new(name="TransitionInterior")
patch_group.add(joined["newVertices"], 1.0, "REPLACE")
```

For a complete armhole, collar or other loop, also pass `closed=True`. List at
least three distinct vertices per loop without repeating the first at the end;
the helper includes each last-to-first edge. The chosen starting vertices and
order define the cyclic correspondence, without a nearest-point or twist
guess. Prepare compatible source-face winding before joining; the helper will
not flip existing faces to make an incompatible request pass.

`cuts` sets the number of interior rows. `SURFACE` uses Blender's native
interpolation from adjacent faces in cage-local coordinates. `smoothness`
controls that native blend; it is not a physical radius or prescribed tangent.
Use `LINEAR` for an intentional straight connection. Adjacent faces can make
SURFACE overshoot or fold; revise the source transition or deliberately choose
LINEAR instead of assuming the smoother option is better. `max_bulge`, when given,
limits each new vertex's world distance from its corresponding boundary-to-
boundary segment. It does not certify the entire patch or surrounding scene.

The helper stages the operation on a copy, verifies actual correspondence and
shared-edge winding, rejects degenerate/folded patches and preserves original
cage elements and supported layers. It returns the inserted vertex/face indices,
ordered rows, span range and observed vertex bulge without writing a file.
The original object survives; its mesh datablock is replaced. Keep its previous
native revision for recovery. A failed call retains the original mesh and the
caller's selection/context.

Open chains use the native bridge operator. Closed loops first create the
declared cyclic faces, then use native edge-ring subdivision for interior rows.
Both paths retain the same geometry and preservation checks.

The result is an ordinary connected cage: reopen it and edit its new rows using
native Blender tools. This is a one-time topology edit, with no live rebuild
handler. Supported original UV/color/weight/material/crease data stay intact;
inspect and author the new patch's UVs as required. Use a visible, unparented,
static, unshared mesh with supported local modifiers. Shape keys, animation,
custom normals, construction roles and managed fixed-topology sweep outputs
are refused. Explicitly prepare a separate ordinary cage when baking a source
whose topology contract must remain intact.

Changing connectivity can affect existing Solidify/Subdivision normals and the
evaluated neighborhood even when source vertices are unchanged. Inspect actual
thickness, nearby clearance and both sides of the connection. Native blending
does not promise exact G1/G2 continuity or global intersection freedom. Very
distant coordinates or extreme feature-scale differences can fail float checks;
recenter or revise the representation when needed.

## Mount rigid details on the actual surface

Use `place_on_surface` from `surface_mount.py` for a rigid badge, buckle,
bracket or mirror base. Choose the host and a bounded world-space ray from its
intended outside. Supply a world tangent for the part's forward direction.
Keep the host enabled in the active view layer. The first ray hit must face
the approaching ray; the helper does not skip a backface to find another layer.
Use a short search range near the intended feature so a long ray does not
consume the precision needed for a small gap. The helper samples the evaluated
host, aligns the part and applies a rigid transform only when the declared
contact samples meet the gap bounds.

Construct the receiving wall, seat or fastener backing first; placement and
binding do not create them. Use the [shared-datum example](#construct-mating-parts-from-one-datum)
when the host still needs a receiving volume or a passage through several parts.

Author the part with local +Z away from its mounting surface and local +X
forward. Select at least three noncollinear contact points in one local XY
plane (constant Z). Include edge and interior samples where the support varies;
the centroid is sampled too. Their centroid maps to the selected host point.
All ray positions and distance parameters use Blender world length units;
convert metres with `metres / scene.unit_settings.scale_length` when needed.

```python
from surface_mount import place_on_surface

# These are task-selected inputs, not camera coordinates or inferred defaults.
placement = place_on_surface(
    badge, shoulder_panel,
    ray_origin=outside_point, ray_direction=toward_shoulder,
    tangent=along_sleeve,
    contact_points=badge_contact_points,
    clearance=minimum_gap, max_distance=search_distance,
    max_gap=largest_acceptable_gap,
)
```

`max_gap` includes the clearance. Gaps are measured along the selected anchor
normal, not as shortest distances to the whole host. The result gives the chosen frame, sample
count, minimum/maximum gap and numeric tolerance. Too much host curvature for
the rigid footprint, no surface hit, reversed support or invalid inputs raises
`ValueError` before moving the part. Change the mount location or construct a
fitting base when needed; do not enlarge the acceptable gap to conceal a visibly
floating attachment. A flexible sewn patch needs a shape that conforms to the
cloth; rotating a flat patch cannot provide that fit. Re-run the same operation after editing the host or mount
parameters. It reads a fresh host each time and does not create a report file.

The part must be an unparented static mesh with positive orientation and no
shear, delta transforms, shape keys, constraints or rigid-body motion. Local
Bevel, Subdivision, Solidify, Triangulate and Weighted Normal modifiers are
supported; position-dependent modifiers are not. Keep the host independent of
the moved part. Mesh coordinates and scale are retained. The samples describe
the chosen support plane, not every point on the part: inspect its side and
contact area for overhang or nearby collisions. This operation does not bind
future animation; use the surface-binding recipe below for deforming trim.

`surface_frame` accepts the same host/ray/tangent selection arguments without
moving anything. Its returned frame is a snapshot; recompute after host edits.

### Keep rigid hardware attached during later edits

Use `bind_on_surface` with the same arguments when the host will change. It
first fits the contact footprint, then creates a three-vertex construction
mesh with native Surface Deform and vertex-parents the part to that frame.
For an open buckle or ring, sample an actual solid mounting bar or foot and
keep the sample centroid on that support; the empty aperture is not a contact.
The frame follows the evaluated host, including Subdivision followed by
Solidify; the part retains its own rigid shape. The frame is object-parented
to the host so ordinary host translation and rotation follow as well. There
is no Python scene handler, external cache or rebuild step after reopening.

```python
from surface_mount import bind_on_surface, check_surface_mount

mount = bind_on_surface(
    button, collar, ray_origin=outside_point, ray_direction=toward_collar,
    tangent=along_collar, contact_points=button_contact_points,
    clearance=minimum_gap, max_distance=search_distance, max_gap=maximum_gap,
)
# Later: edit the collar cage or its thickness using ordinary bpy.
check_surface_mount(button)
```

Production checks the saved relationship and footprint before saving/output.
An infeasible gap or changed evaluated polygon topology fails; it never picks
a new nearest layer or silently rebinds. Keep the carrier enabled, with its
construction role and `hide_render=True`; do not repurpose or edit its triangle.
This explicit mount is the supported construction-parent exception. Static
delivery captures the evaluated part transform and omits the carrier. Native
source keeps the relationship. Apply intended object scale before binding:
subsequent host scale changes or shear that stretch the rigid part are refused.
Changing subdivision levels, connectivity or topology-producing settings needs
a deliberate new mount. Detach the part with its evaluated world transform,
remove that part's obsolete carrier, and call `bind_on_surface` again.

Surface Deform has native target restrictions, so a failed bind restores the
part and removes the failed carrier. Its target must be independent of the
part; node-tree dependencies are not supported here. A large rigid footprint
still cannot follow arbitrary cloth curvature. Reinspect support after major
edits and provide a fitting base when needed. These are finite contact samples,
not a guarantee of full-part collision clearance. Animated target deformation
requires deliberate baking and playback checks for delivery; this operation
does not bake it. Flexible piping needs deformation of its own sections or
mesh, rather than one rigid parent frame for an entire long trim.

## Fit prepared flexible surface layers

Use `project_region` from `surface_project.py` for a thin surface cage whose
existing mask identifies complete connected components. Prepare its outline,
sampling density and layer relief first. A cloth badge backing, raised border
and emblem can use separate disjoint masks and offsets, with Solidify after
projection. Preserve the intended thickness and visible design while preparing
these layers; the helper changes only the native projection modifier.
For a complete starting script, see the [static panel decal example](#example-static-panel-decal).

```python
from surface_project import project_region

fitted = project_region(
    patch, sleeve,
    name="Backing fit", group="Backing",
    axis="Z", direction=-1,
    offset=surface_clearance, max_distance=search_distance,
    max_displacement=allowed_movement, tolerance=fit_tolerance,
)
```

Choose one local axis and direction (`-1` or `1`). Distance inputs use world
units. The source needs a positive, unsheared transform with unit world length
along that axis. The static target needs a rigid transform (rotation and
translation, with unit scale). Use an existing binary mask: zero-weight
vertices stay outside the edit, and a face cannot straddle the
selected and fixed regions. The supported source stack is compatible native
Project modifiers on disjoint masks followed by the supported Solidify/Bevel
suffix. The function refuses unsupported dependencies, transforms and stacks
instead of applying transforms or rebuilding the cage. Requested distances
and tolerances must remain representable at the source and world coordinates.

Each selected input ray must reach its first geometric intersection within
`max_distance`, and that face must face the ray. A nearer backface cannot be
skipped for a farther front surface. The actual evaluated projection is checked
against the expected offset, including transverse drift. `max_displacement`
bounds movement from the cage entering that modifier; later edit-to-edit
movement is a separate observation. Native Project can silently leave a missed
vertex in place, so a successful modifier creation alone is insufficient.

The result reports vertex and triangle-interior observations with sample
coverage. `tolerance` is the requested residual bound. Coarse faces that bridge
too far from the target fail; refine the source deliberately when needed.
Finite samples do not certify every surface point or global collision freedom.
Projection-axis clearance differs from shortest or normal distance on a
sloping target. Check the final layered shell and its visible support too.

The existing source mesh, masks and other layers remain available. A matching
named modifier is revised in place and must keep its target, mask, axis and
direction. A failed call restores its prior settings, order and active modifier,
or removes only a newly created failed modifier. Ordinary native offset/mask/cage
edits remain possible after reopening. Recheck after such edits
or target changes. This fits static surface layers; the separate surface-binding
recipe handles authored sections following a deforming triangle.

### Example: static panel decal

Run this complete script in a new empty production project with `--outputs native --views ''`.
It prepares a curved panel, a thin surface layer and its whole-component mask.
World units are metres; the projection offset changes from 5 to 6 mm along Z,
before thickness. The same native modifier and source cage remain available.

```python
import bpy
from surface_project import project_region

bpy.context.scene.unit_settings.scale_length = 1.0

def grid(name, n, extent, height):
    vertices = [
        (extent * (2*i/n - 1), extent * (2*j/n - 1),
         height(extent * (2*i/n - 1)))
        for j in range(n + 1) for i in range(n + 1)
    ]
    faces = [
        (j*(n+1)+i, j*(n+1)+i+1, (j+1)*(n+1)+i+1, (j+1)*(n+1)+i)
        for j in range(n) for i in range(n)
    ]
    data = bpy.data.meshes.new(name + "Mesh")
    data.from_pydata(vertices, [], faces)
    data.update()
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    return obj

panel = grid("ExamplePanel", 48, 0.6, lambda x: 0.2 - 0.5*x*x)
decal = grid("ExampleDecal", 16, 0.4, lambda x: 0.4)
source_mesh = decal.data
mask = decal.vertex_groups.new(name="Decal")
mask.add(list(range(len(source_mesh.vertices))), 1.0, "REPLACE")
decal.modifiers.new("Thickness", "SOLIDIFY").thickness = 0.001
decal.modifiers.new("Edges", "BEVEL").width = 0.0001
options = dict(name="Decal fit", group="Decal", axis="Z", direction=-1,
               offset=0.005, max_distance=0.5,
               max_displacement=0.4, tolerance=0.001)
first = project_region(decal, panel, **options)
projection = decal.modifiers["Decal fit"]
revised = project_region(decal, panel, **{**options, "offset": 0.006})
```

Choose the outline, density and bounds for the actual feature. This static example
does not accept parented or animated panels; retain the supported projection stack
and recheck after later host or layer edits.

## Edit several local targets with a fixed surrounding cage

Use `edit_region` from `local_edit.py` when several different target positions
must shape one local region together. Supply existing vertex indices or a binary
vertex group, and absolute world-space target positions for the handle vertices.
Keep attachment rows, intended crease lines and protected outline vertices out
of the region. Every outside coordinate stays unchanged; this does not freeze
the evaluated shell normals or margins at its boundary.

This complete metre-scale example creates a small panel and edits two handles
without applying or removing its native finish modifiers. Run it as an ordinary
production authoring script, then choose the region and targets from your own
feature rather than copying this synthetic shape.

```python
import bpy
from mathutils import Vector
from local_edit import edit_region

data = bpy.data.meshes.new("Panel cage")
data.from_pydata(
    [((x-2)*0.1, (y-2)*0.1, 0.0) for y in range(5) for x in range(5)], [],
    [(y*5+x, y*5+x+1, (y+1)*5+x+1, (y+1)*5+x)
     for y in range(4) for x in range(4)],
)
panel = bpy.data.objects.new("Panel", data)
bpy.context.scene.collection.objects.link(panel)
shell = panel.modifiers.new("Thickness", "SOLIDIFY")
shell.thickness, shell.offset = 0.003, -1.0
bevel = panel.modifiers.new("Edge finish", "BEVEL")
bevel.width, bevel.segments = 0.001, 2
panel.modifiers.new("Shading", "WEIGHTED_NORMAL")
region = [y*5+x for y in range(1, 4) for x in range(1, 4)]
targets = {i: panel.matrix_world @ data.vertices[i].co + Vector((0, 0, dz))
           for i, dz in ((12, 0.008), (17, 0.004))}
result = edit_region(
    panel, region=region, handles=targets,
    max_displacement=0.012, tolerance=0.00005,
    shell_pairs=[{"name": "panel_shell", "vertex": 12,
                  "min": 0.0025, "max": 0.0035}],
)
```

For a second edit, pass new **absolute world targets** to the same ordinary
panel and region. Optional `distances` entries use
`{"name": "width", "vertices": (a, b), "min": low, "max": high}`.
Optional `obstacles` entries use `{"name": "backing", "object": backing,
"vertices": sample_indices, "direction": inward, "min": low, "max": high}`.
Choose sample indices, directions and bounds from the actual feature; omit
bounds that do not express a requirement. The returned record identifies what
was observed. A directional ray must hit the first front-facing surface within its
declared range; a miss or back-facing first hit is a conflict, not a skipped
sample. Ray distance is not shortest clearance, and these cage-origin samples
do not measure the entire final shell against the obstacle.

The helper fairs the **displacement**, keeping a zero-move rest pose unchanged,
and applies all handles as hard targets. It has no per-handle falloff radius or
persistent control objects. It checks both hard targets and the realized free
displacement after native float storage. An unresolved coordinate precision or
near-grazing ray is rejected instead of reporting a precise fit.
Size bounds measure declared cage vertex pairs. Shell-pair bounds measure the
distance between verified corresponding sides of one supported simple Solidify
at the selected source vertices. They measure the **Solidify prefix**, before
Bevel and Weighted Normal; they are not final finish thickness, normal thickness
or a global minimum wall guarantee. The source may have optional Subdivision,
supported plain Solidify, Bevel, then Weighted Normal, each at most once and in
that order. Modifiers retain their identities, settings and matching
viewport/render visibility. Subdivision must be enabled Catmull-Clark with
equal positive viewport/render levels; Solidify must remain enabled.
Shape keys, shared mesh data, animation, parent/constraint dependencies and
other modifier stacks are outside this operation.

For the saved `Folded panel` from the [native cage example](production-form.md#shape-a-sparse-native-cage),
this edit gives two interior controls different targets and solves the six
remaining region vertices together, leaving the rim and crease cage fixed:

```python
import bpy
from mathutils import Vector
from local_edit import edit_region

panel = bpy.data.objects['Folded panel']
region = [row * 7 + column for row in (1, 2, 3, 4) for column in (4, 5)]
targets = {i: panel.matrix_world @ panel.data.vertices[i].co + Vector(delta)
           for i, delta in ((18, (0, 0, .03)), (26, (0, .012, .015)))}
result = edit_region(panel, region=region, handles=targets,
                     max_displacement=.05, tolerance=.00005)
```

With Subdivision, indices, targets, distance pairs and ray origins still refer
to the **basis cage**. The evaluated skin need not pass through a target and
can move outside the cage region. Inspect its actual form, opening and adjacent
parts; a projected surface landmark is not automatically a cage-handle target.
Nonempty `shell_pairs` are rejected with Subdivision because original-vertex
pairing no longer describes the subdivided shell. Without Subdivision, the
verified Solidify-prefix observations above remain available: they temporarily
exclude later finishes and restore their visibility even on failure.

If a bound, target, numerical solve or supported-state check fails, the call
raises `ValueError` and retains its input coordinates and native data. A conflict
means this proposed displacement failed; it does not prove no other shape can
satisfy the requirements. The operation does not trade away a handle target to
make another bound pass. Change the target, region or construction deliberately
and try again from the retained source.

On success, the same ordinary mesh, finish modifiers and per-element data remain. Reopen the
native and call with new absolute targets, or use ordinary mesh editing without
this module. Later edits need fresh observations. Inspect garment layers from
the side and the hard-surface crease in context: smoother displacement is not
automatically better source geometry. Use native proportional editing or a
lattice directly when those controls suit the correction. Large rotations,
rigid-detail preservation and continuous collision avoidance are not promised.

## Keep openings editable with construction meshes

### Cut a blind recess from a surface outline

Use `cut_recess` from `recess.py` for a static solid with a convex pocket or
socket. It constructs and aligns the cutter, keeps an Exact Difference Boolean
and checks actual evaluated floor/wall geometry. The outline is an ordered,
strictly convex polygon in the selected tangent/bitangent plane; it closes
implicitly and must enclose the selected origin `(0, 0)`. Supply its coordinates
and all distances in Blender world units.
The floor is at `-depth` from the selected tangent plane, not at a constant
distance below every point of a curved exterior.

```python
from recess import cut_recess

recess = cut_recess(
    housing, "IntakeRecess",
    ray_origin=outside_point, ray_direction=toward_housing,
    tangent=along_intake,
    outline=opening_outline, depth=recess_depth,
    min_floor=remaining_floor, min_wall=remaining_side_wall,
    max_distance=search_distance,
)
```

Use the same host/name with revised outline or depth to edit that feature.
Selection excludes only its own previous Boolean, so repeated edits measure
from the original opening surface and do not accumulate depth. Keep the managed
Boolean last in the supported modifier stack. The ordinary cutter remains in
the native scene; its mesh outline and the Boolean stay editable. The helper
rebuilds its mesh from the explicit arguments, so reapply cutter-specific face
materials or manual edge edits afterward. It has no radius/bevel parameter and
does not infer changed parameters from arbitrary manual cutter edits.

The host must be an enabled static closed mesh with consistent winding. The
operation rejects invalid outlines, an unsupported scene state, a missed
surface, or insufficient sampled floor/wall material. A failed operation keeps
the accepted cutter and host state. The remaining-material limits describe the
declared axial and side probes; they do not certify a global minimum thickness
between samples. The origin, centroid and rim-derived samples are automatic;
`floor_samples` can add important interior UV points. Inspect the actual opening, side wall and floor from an
oblique or section view. Thin cloth pockets and folded openings need their
own shell construction rather than this solid subtraction.

### Use a native cutter for other Boolean constructions

Use Blender's Boolean modifier for a real socket, service recess or through-hole
when moving the cutter will make subsequent revisions easier. Keep a clear
wall thickness and inspect the opening from an oblique view; a dark mark on a
solid plate does not form a cavity. Use suitable closed cutter geometry and
inspect the resulting edges before adding bevels or optimizing the shell.

For an existing host and cutter, declare the cutter's purpose explicitly:

```python
housing = bpy.data.objects["Housing"]
cutter = bpy.data.objects["SocketCutter"]
cutter["refas_role"] = "construction"
cutter.hide_render = True
cutter.display_type = "WIRE"
socket = housing.modifiers.new("Socket", "BOOLEAN")
socket.operation = "DIFFERENCE"
socket.solver = "EXACT"
socket.object = cutter
```

Reuse the saved modifier and edit its cutter on subsequent runs. Keep sources
linked to the current scene and enabled in its active view layer; do not disable
or exclude their collection. Each source needs its own `hide_render` flag, even
inside a hidden collection, so diagnostic views preserve the same separation.
Only meshes can carry the construction role. Unmarked hidden asset geometry
still fails rather than disappearing from delivery. A construction mesh may
parent a deliverable only through the explicit native surface mount above.

Protect neighboring components and unchanged sources by exact name. A host's
evaluated shape changes when its cutter changes, so do not protect the intended
host against that edit. Native `.blend` revisions keep source meshes and their
dependencies; `inspect --object SocketCutter` can still observe the source.
Asset surface counts and automatic framing exclude construction surfaces.

For a static delivery, the existing exporter evaluates all final meshes before
changing its temporary export state, then omits construction meshes from GLB.
The saved `.blend` remains editable. Animated source-driven deformation needs
deliberate baking or rebuilding and consumer playback verification; exporting
one evaluated frame does not bake that motion. Use fixed front/oblique views
to compare the opening and its surrounding wall before and after the edit.

## Shape cables and trim with native curves

Use classic Blender `CURVE` objects when a routed centerline and cross-section
make the next edit simpler. Keep Bezier handles or POLY/NURBS controls, point
radius and tilt editable in native revisions. Adjust only the responsible span;
preserve connection endpoints and inspect the evaluated surface at bends and
near neighboring parts. More spline samples do not correct a poorly routed path.

Use native `run`, exact-name `--protect-object` guards and temporary `inspect`
queries as for meshes. Set `render_resolution_u` to `0` to reuse viewport
resolution, or match every non-POLY spline's `resolution_u`. Inspect intermediate poses when controls or shape keys animate;
native preservation does not establish that the motion will survive conversion.
Follow the [topology guide](production-topology.md#keep-curve-controls-until-mesh-delivery)
for explicit mesh conversion and the required motion checks before GLB delivery.

## Shape a region with an editable lattice

Use Blender's native `LATTICE` and Lattice modifier when a small control cage
expresses a broad local shape change. This is useful for adjusting a housing,
belt or collar volume while retaining the host's base mesh. Place and size the
cage around the intended region; use the host modifier's vertex group when the
affected region needs an explicit boundary. Inspect the transition into the
unchanged surface, not only the most displaced controls.

Create and edit the cage through ordinary `bpy`. For an existing cage and host:

```python
host = bpy.data.objects["Housing"]
cage = bpy.data.objects["HousingCage"]
modifier = host.modifiers.new("Local shape", "LATTICE")
modifier.object = cage
```

Reuse that modifier on subsequent edits instead of stacking a fresh deformation.
Link the cage into the current scene and keep it enabled and visible in the
active view layer. Its `hide_render` flag may be set; the cage is a control
object, not rendered geometry. Off-scene lattice dependencies are unsupported
for native submission. Mesh cutters use the separate explicit construction
role described above; that role does not change lattice delivery rules.

Native save/reopen and exact-name object protection record the cage's grid,
interpolation, control positions, group weights, shape keys and animation.
Protect unchanged cages and neighboring objects when revising a host. A cage
edit can intentionally change the host's evaluated surface, so choose protection
names accordingly. `inspect` provides a compact cage summary; select the host
to observe its evaluated geometry or topology. Cage controls do not contribute
surface triangles or the rendered asset bounds. Check useful intermediate poses
when the cage animates; native preservation does not establish collision-free
motion, fitting quality or export readiness.

Every scene lattice must be resolved before delivery. For a static result,
apply the intended deformation at the selected frame through ordinary `bpy`,
remove the cage, and inspect the resulting mesh in a recoverable edit before
exporting. Earlier native revisions retain the editable controls. Required
animated deformation needs deliberate baking or rebuilding into the delivered
mesh/rig; applying a modifier at one frame does not bake that motion.

## Make the motion hierarchy explicit

Place a named pivot at each intended joint center, with its local axis aligned
to the intended motion. Parent the moving segment and its attachments under
that pivot; downstream joints follow their upstream segment. Keep the neutral
world-space placement when assigning parents and verify it afterward. A name
such as `elbow` does not create a joint or establish its axis.

### Keep the neutral world pose when parenting

After creating and placing a pivot and its ancestors, refresh the dependency
graph before reading their world matrices. Use rotation/translation transforms
with unit scale and no transform constraints. This initial parenting example
uses an unanimated part, the authored neutral frame (frame 1 here), and the actual
part/pivot names:

```python
import bpy

part = bpy.data.objects["MovingPanel"]
pivot = bpy.data.objects["HingePivot"]
bpy.context.scene.frame_set(1)
bpy.context.view_layer.update()
neutral_world = part.matrix_world.copy()
part.parent = pivot
part.matrix_parent_inverse = pivot.matrix_world.inverted()
part.matrix_world = neutral_world
bpy.context.view_layer.update()
world_error = max(abs(part.matrix_world[r][c] - neutral_world[r][c])
                  for r in range(4) for c in range(4))
if world_error > 1e-6:
    raise ValueError("Parenting changed the neutral world pose")
```

The initial refresh matters for newly placed nested pivots whose cached matrices
may not yet include the authored transforms. After parenting, rotate the pivot
through useful intermediate poses and inspect the part and its attachments.

Rigid plates normally follow one segment. A bridge, actuator or cable spanning
two segments needs a separate choice: telescoping parts, an explicit linkage,
deformation, or a clearly declared static approximation. Do not parent both
ends rigidly to one side and claim the mechanism works because the pose changed.

For a hand, distinguish the palm, thumb base and separate finger segments.
Place flexion centers along each digit and keep joint gaps intentional.
Use readable proportions and segment ordering before repeated knuckle detail.
Whether the reference shows a front or palm side must be resolved before
mirroring or assigning a hand's side.

Compare total palm thickness, including both the dorsal shell and grip pads.
Keep the central bed and local thumb-side/outer pads distinct where the source
shows them. Increasing every surface's bulge can close articulation spaces
and produce a swollen hand; inspect the palm and side as well as the back.

## Follow a deforming surface with an attached section

Use Blender parenting or constraints when an existing rigid relationship is
sufficient. For a small badge or a trim cross-section on deforming cloth, use
`scripts/production/surface_binding.py` from a normal production edit script.
Choose the supporting **outer** triangle and barycentric weights explicitly.
Keep that oriented triangle fixed; a nearest-face search at every pose can jump
to a lining, rim or neighboring part.

```python
from surface_binding import (
    surface_sample, bind_surface_points, transport_surface_points,
)

# Coordinates from evaluated geometry, all in the same coordinate space.
# outer_triangle_index and anchor_weights come from the selected attachment.
rest = surface_sample(rest_vertices, triangles)
binding = bind_surface_points(
    rest, outer_triangle_index, section_points, barycentric=anchor_weights,
)
posed = surface_sample(posed_vertices, posed_triangles)
new_section_points = transport_surface_points(binding, posed)
```

Create one sample per host mesh and pose and reuse it for all section bindings.
The sample copies positions and oriented topology; the binding captures the
authored anchor and section offsets. Transport follows the anchor and a proper
orthonormal tangent/normal frame. It preserves distances within that section
instead of stretching it with the host. Applying the same nonlinear displacement
independently to host and ornament does not preserve this relationship.

Supply evaluated host coordinates and attachment points in a shared space.
World space includes parent and object transforms; convert the returned points
back into the edited object's local space before writing mesh or shape-key
coordinates. With existing skinning, solve in the intended pre-skin space or
use the existing inverse/bake procedure; writing already posed world points
directly into a skinned key applies the deformation twice. The helper does not
read Blender objects, write data, set keyframes or install scene handlers.

Freeze the intended triangles before binding, and retain vertex identity across
poses. Nonfinite coordinates, a degenerate selected triangle, invalid weights
and changed topology are rejected. A same-count semantic vertex relabel that
retains the same index arrays cannot be inferred from coordinates. Nonuniform scale changes the host
but does not scale the attached section; reflections follow the supplied
winding. Supply consistent winding and inspect the intended outside.

Write the returned coordinates or derived rigid transform through ordinary
`bpy` operations and save with `run`. Keep only the useful native revision and
views. This is a local attachment construction aid: separate section frames
can still kink or intersect, and a large rigid badge can intersect a curved
host away from its anchor. Check the actual seams, support depth and neighboring
surfaces at useful intermediate poses before delivery.

## Exercise a limited, useful pose

Save the neutral state, then rotate one relevant joint through a declared test
angle. Check the pivot location, which pieces followed, which stayed fixed,
and clearance at nearby panels. Inspect intermediate positions when overlap
could occur between the endpoints. Restore the neutral transform exactly.

Repeat the requested edit in the exported/reopened asset when its hierarchy
or motion is a delivery requirement. A static mesh export can retain shape
while losing the intended editable relationship. Keyframes, parenting and a
visible pose are different claims; report which was actually exercised.
Pose samples are limited observations, not exhaustive collision clearance,
kinematic correctness, load capacity or a physical safety certification.

## Deliver useful animation

For an arm intended for games or 3D animation, define a useful motion range
and a repeatable action such as reach, grip and return. Exercise the assembly
at intermediate frames. Inspect joint housings, fingers, layered armor and
attachments for intersections, detachment or inverted surfaces. An attached
object can still float away from its intended support; measure the actual
named attachment points against the appropriate surfaces.

For an actuator spanning moving segments, define both anchors and update its
axis, extension and overlap throughout the action. Check that its rod remains
inside its housing and that both endpoints stay connected. A cable needs
enough routed length or deformation. Preserve these evaluated motions in the
export, baking them when the consumer cannot reproduce the DCC constraints.
Keyframe a meaningful synchronized action and verify its imported playback;
separate unsynchronized object actions do not prove one working assembly.
Use `deliver --animation-mode scene` to sample evaluated dependent transforms
over the authored playback range into one portable clip. Keep native independent
controls as well as that demonstration. Scene sampling does not bake changing
Boolean topology or material/light state; see the
[delivery contract](production-project.md#review-and-deliver). Retain
intermediate wheel rotations and inspect actual playback in seconds.

Choose a delivery budget and simplify according to part function. Retain joint
centers, moving-part separation, service access and local edit targets. Parts
with the same rigid motion and material can share a delivery mesh when their
source-to-delivery mapping remains clear. Do not merge across moving joints.
Read `references/production-topology.md` for measured topology/optimization
checks. State the tested engine and range without inferring physical load or
manufacturability from a game animation.

## Revise a component without disturbing the assembly

Use meaningful part names and local coordinates. Before moving a panel or
opening a service cover, identify its pivot, attached hardware and protected
neighbors. Include its receiving edge, return walls and dependent mounts in the
edit when the shared interface changes. Protect independent parts and explicit
user requirements; freezing a support at its old location does not preserve its
fit to a reshaped panel. Reuse the authored interface for continuous faces or
deliberate mating clearances, then refit the affected attachments to their named
supports. Compare their geometry, transforms and materials after the edit;
counts alone will not reveal accidental motion. Keep before/after cameras and
lighting fixed, then retain or restore the change based on actual output.

When refitting a raised marking, move its contact layer while retaining the
front-to-back offsets or fit the whole rigid part. Projecting both sides to one
host height collapses its thickness and can leave overlapping opposite faces.
Inspect the fitted ends and section, including the neighbouring part at a seam;
a closed host can still intersect that neighbour.

Separate ceramic or painted shells, exposed metal and rubber-like grips with
plausible roughness and metal settings. Convert sRGB swatches before assigning
linear shader inputs. Resolve broad material appearance before luminous strips
and tiny hardware. Concept-sheet claims about power, weight or neural control
describe the fiction unless independently supported by the requested work.
