# Interface fitting and kinematics

Use this page for contacting surfaces, supports, attached parts and motion.
For the enclosing surface itself, use [surface construction](production-surfaces.md).

- [Plan and construct functional interfaces](#design-the-function-with-the-form)
- [Supported joint](#construct-a-supported-native-joint) and [shared datum](#construct-mating-parts-from-one-datum)
- [Overlapping shells](#shape-both-sides-of-an-overlap) and [saved interface edits](#edit-a-saved-paired-interface)
- [Seated cover](#cut-a-seated-cover-from-the-housing) and [support pads](#seat-the-pads-of-an-independently-shaped-shell)
- [Blind seats and rigid insert groups](#refit-inserts-and-their-blind-seats)
- [Live trim and markings on edited panels](#keep-trim-on-an-edited-panel)
- [Rigid mounting](#mount-rigid-details-on-the-actual-surface) and [flexible layers](#fit-prepared-flexible-surface-layers)
- [Motion hierarchy](#make-the-motion-hierarchy-explicit) and [deforming attachments](#follow-a-deforming-surface-with-an-attached-section)
- [Pose checks](#exercise-a-limited-useful-pose), [animation](#deliver-useful-animation) and [component revisions](#revise-a-component-without-disturbing-the-assembly)

## Design the function with the form

During layout, identify the fixed body, moving members, pivot or sliding axis,
neutral pose and intended travel. Place datum frames and a coarse swept envelope
to reserve space in the surrounding primary form. Record hidden mechanism
layout and travel limits as authored engineering choices.

For a motorcycle, assign these memberships:

| Motion | Members that follow | Support or neighboring parts that stay on the other side |
| --- | --- | --- |
| Steering | Stem, yokes, handlebars, fork assembly and downstream front-wheel joint | Frame-supported headstock, tank and any frame-mounted fairing/screen |
| Front wheel rotation | Tire, rim, hub, brake rotor and wheel trim | Axle, fork ends, calipers and fender |
| Rear wheel rotation | Tire, rim, hub, rotor and any wheel-mounted drive element | Axle, swingarm and caliper carrier |
| Telescopic front travel, when visible | Coupled lower wheel carriers, axle, calipers, fender and front-wheel joint | Upper fork members under the steering joint |
| Rear swingarm travel, when visible | Swingarm, rear axle, caliper carrier and rear-wheel joint | Frame pivot receiver and upper shock mount; shock endpoints determine its extension |
| Levers, grips and lamps | The separate pivoting lever or sleeve; lamp state on its host | Perch, handlebar core and housing; emission changes need their own delivery support |

Once the adjoining surfaces are shaped, construct the receiving interface:
bearing land or fork, mating hub, retention and support into each body. A
headstock needs a frame bridge and receiving bore; every body crossed by an
axle needs its passage; a caliper needs a rotor slot. Keep the outer faces
independent of those interface dimensions.

Use the supported-joint recipe to cut the complete receiver stack and bind
the moving roots. After adding neighboring castings, adjusters or trim, trace
the passage through the evaluated assembly with its intended pin or shaft
omitted. Add any newly crossed body to the receiving edit. Check collar
shoulders against the actual recess as well as the bore.

Exercise independent controls and the combinations that share clearance,
including intermediate positions. Check rotor/caliper separation, shell
clearance and spanning shock or cable attachments. Pose samples describe the
inspected range; they do not bound clearance at every intermediate position.

## Construct a supported native joint

Trace each end from the shaft or tube into the receiving body. In an
axial section, identify the entry shoulder, supported length, bottom or
exit, and any layer behind a visible collar. If the end runs across a
rim, move the seat inward or extend its support. Turn a hose before its
final straight length so it enters on axis. Form a real opening with
returning walls and a bearing face. For a blind pocket, also check the
end gap and remaining floor. View the result from the far side.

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
from joint import cut_axial_passage, bind_joint, check_axial_fit, check_axial_stop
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
left = block("Near cheek", (-.25,-.55,-.56), (.25,-.205,.28))
right = block("Far cheek", (-.25,.205,-.56), (.25,.55,.28))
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

# Sample inside the finished lands, clear of entry chamfers.
for receiver, levels in ((left, (-.53,-.38)), (blade, (-.18,0,.18)),
                         (right, (.38,.53)), (casing, (.67,.75,.83)),
                         (collar, (.86,.90))):
    fit = check_axial_fit(shaft, receiver, origin=(0,0,0), axis=(0,1,0),
                          stations=levels, clearance=(.0048,.0055))
    print(receiver.name, fit["min_clearance"], fit["max_clearance"])

# Cheeks end at ±.205 and the hub ends at ±.20. Measure each side separately.
scene = bpy.context.scene
saved = scene.frame_current, scene.frame_subframe
try:
    for frame in (1, 9, 17, 25, 33, 41, 49):
        scene.frame_set(frame)
        for stop, sign in ((left, -1), (right, 1)):
            gap = check_axial_stop(blade, stop, origin=(0,0,0), axis=(0,sign,0),
                                    radii=(.105,.14), clearance=(.0048,.0052))
            print(frame, stop.name, gap["min_clearance"], gap["max_clearance"])
finally:
    scene.frame_set(saved[0], subframe=saved[1])
```

For an existing assembly, call `check_axial_fit` directly on each visible,
closed mesh pair in Object Mode after reopening. Check that viewport
and render modifiers agree. Each mesh should form a single solid, which
can be hollow.
Give two or more distances along the normalized world axis, spanning the
required engagement. Choose the radial gap bounds from the intended fit
in world units. The example allows for polygon facets. At each section
the check traces from the axis to the inner wall and back to the shaft
at 61 angles by default. A missing surface, interference or unresolved
gap raises `ValueError`. Inspect the reported section and direction.
Repeat for the backing, every crossed layer and relevant poses. Sampling
can miss defects between rays, especially if the ray count matches the
facet count. Repeat with a different count such as `samples=64` near the
clearance limit. Check intersections, support at the shoulder
and axial restraint separately.

For a hub between two stops, trace what limits travel in each direction
and how each stop is attached. A loose washer can have the right gap.
Use `check_axial_stop` for a positive running clearance. Place the origin
on the axis at a section through the hub. Choose complete rings of hub
material between the bore bevel and outer edge. Point the world axis
toward the named stop, then reverse it for the other side. The function
checks the first facing surfaces along the sampled rays in the current pose.
The example uses a fixed axis. Recompute the datum at each pose for a
moving spindle. Inspect intentional zero-gap contact separately.

Sample the approach to each limit and any pose where the nearest feature
changes. Check the surrounding assembly for interference. Sparse rays and
frames can miss a notch or a brief collision. These measurements give no
load rating or proof that a stop stays attached.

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

Trace the defining cross-sections of a raised shroud and the line of its free edge in the reference. Shape its outer faces and their transitions using [corresponding sections](production-surfaces.md#interpolate-corresponding-sections) or another construction that gives the needed controls. Shape the returned wall separately from the broad face. Place short stand-offs on its inner surface where support is visible or needed for the intended motion. An apparent dark line can be the wall turning away, a shadow gap that reappears after a pad, or the mouth of an actual opening. An edge-on view and a section through the support resolve different questions.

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

## Refit inserts and their blind seats

Use `recess.seat_inserts` for an existing closed insert and rigid companions
that need a matching pocket in a static solid. Choose the outside anchor,
the actual bearing area on the underside and how much of the insert remains
exposed. The pocket depth includes the axial gap. Leave lateral space in
the convex outline for the complete finished insert. For an open passage
use the [supported joint](#construct-a-supported-native-joint).

Example in metres for a rectangular insert extending 4 mm below its local
origin, with a second mesh already aligned to it. Its local +Z points out
and +X follows the projected tangent. The sample centroid lands at the
pocket centre. Each sample and the centroid must lie on the actual flat
underside. A ring with an empty centre needs a different support design.

```python
from recess import seat_inserts

seats = {'Locating pocket': dict(
    part=insert, companions=(cap,),
    ray_origin=(0, 0, .025), ray_direction=(0, 0, -1), tangent=(1, 0, 0),
    outline=[(-.006, -.005), (.006, -.005), (.006, .005), (-.006, .005)],
    depth=.00405, min_floor=.002, min_wall=.001, max_distance=.04,
    contact_points=[(x, y, -.004) for x in (-.003, .003) for y in (-.002, .002)],
    clearance=.000045, max_gap=.00007)}
report = seat_inserts(panel, seats=seats, neighbors=(bracket,),
                      max_travel=.01, meters_per_unit=1)
```

Add one entry per seat in construction order. Use distinct visible,
unparented static meshes. Prepare the hardware assembly with its internal
fits already resolved. Keep face diagonals stable on curved panels before
cutting. Reopen, edit the panel, then rerun the same ordered terminal set of
names with revised dimensions or anchors. Keep one seat group per host.
The cutters record their ordered names to prevent incomplete revisions.
Use a gap that keeps the actual bearing below the original surface anchor.
The objects, cutters and native Boolean modifiers stay editable. Changed
topology invalidates bindings.
The call restores its own cuts and hardware transforms on failure. A prior
panel edit remains in place, so keep a native revision before editing.

Lengths use world units except for part-local samples and the intersection
tolerance in metres. The travel bound applies to hardware cage vertices.
Check the reported gaps and sampled material, then inspect sections at
thin areas. The evaluated interference check covers the host and hardware
against each other and explicit neighbors at the current pose. An incomplete
audit blocks the edit. Remaining wall and floor checks are finite samples.
Inspect the whole assembly separately and recheck motion after refitting.

Compare a matched highlight across the uncut and cut panel. A small pocket
can leave a faceted reflection on a smooth curved skin. For finishing,
copy the evaluated cut mesh as a hidden, non-rendering construction mesh.
On this copy, interpolate the pre-cut normals only at coincident outer
skin corners. Preserve the cut walls and floor, even where they share
rim vertices. After the seats, use Data Transfer for custom corner normals
by matching topology. Direct nearest-face transfer onto the whole object
can bend the wall normals. Check both sides of the rim and unchanged
evaluated geometry. Keep the pre-finish revision with the seats last.
Rebuild the normals after refitting and recheck trim and markings.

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

## Keep trim on an edited panel

Use `surface_project.bind_surface_details` when a stripe, thin panel or
round Bezier trim must follow a panel reshaped along an authored axis.
Choose it for a single visible surface along that direction. For a masked
static patch use [project_region](#fit-prepared-flexible-surface-layers).
For rigid hardware use [a mount](#mount-rigid-details-on-the-actual-surface)
or [a receiving seat](#refit-inserts-and-their-blind-seats).

Bind once before changing the panel. Here the outside is local +Z on
each detail. The stripe's top lies 0.4 mm above the surface and the trim
knots sit on it. The example uses metres.

```python
from surface_project import bind_surface_details, check_surface_details

options = dict(details={stripe: .0004, trim: 0.0},
               axis='Z', direction=-1, max_travel=.003, tolerance=.00001)
initial = bind_surface_details(panel, **options)
# After changing the cage and completing any rigid seat refit
observed = check_surface_details(panel, **options)
```

Map each object to its nonnegative offset opposite the local ray. Choose
X, Y or Z and direction 1 or -1. Travel is measured from each original
control in world units. Keep the transforms fixed and the scale applied.
Use visible, unparented static objects. Each mesh detail needs its own
skin, optionally with a final Solidify. Use 3D Bezier curves with AUTO
handles and round profiles. The host may have subdivision, shell, bevel,
triangulation, weighted normals, corner-normal transfers and static
Boolean cuts with plain mesh operands. Keep the intended
side clear throughout the travel range.

The saved Hook, Project Shrinkwrap and return Hook start the rays outside
the edit range, then remove the extra distance. They run on the original
points before thickness or curve bevel. They follow cage edits in Blender
without a handler, even after reopening. Keep the three modifiers together.
On a failed installation the entire batch is removed. Remove all three
from each detail before changing the binding parameters.

Rebuild the options with the reopened objects and call
`check_surface_details` after each shape change. It checks the live stack,
first visible hit, travel and actual axial fit at every vertex or knot.
A native miss may leave a control at rest. A failed check leaves the edit
in place for correction. A different layer entering the ray can become its
first hit. Inspect the line between knots, the finished underside, openings
and nearby parts separately. This does not follow tangential sliding.
Keep the native file before converting final curves for mesh delivery.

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

When a panel or cover changes, update its receiving edge, return walls and
dependent mounts with the shared interface. Reuse the authored interface for
continuous faces or deliberate mating clearances. Refit the affected
attachments to their named supports and inspect their positions against the
revised faces.

When refitting a raised marking, move its contact layer while retaining the
front-to-back offsets or fit the whole rigid part. Projecting both sides to one
host height collapses its thickness and can leave overlapping opposite faces.
Inspect the fitted ends and section, including the neighbouring part at a seam;
a closed host can still intersect that neighbour.
