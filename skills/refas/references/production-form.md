# Whole form, sculpt and mesh operations

Use this guide when the reference is best approached as a complete volume, or
when cutting, engraving or combining forms helps an existing model. Read the
original image first. Choose a few primary proportions, silhouette landmarks,
negative spaces and characteristic transitions. Check the combined shape from
the source view and a useful side or rear view before investing in decoration.

## Choose the construction that expresses the shape

Start with a blockout whose controls allow the intended shape and next edit.
A mesh cage with deliberate edge flow, native Subdivision, sculpting, curves,
lattices and authored section or boundary surfaces suit different needs.
Choose by the required silhouette, interior curvature and transitions. Preserve
required boundaries and sharp features while evaluating the resulting surface.

`surface_patch.build_sections` connects corresponding cross-sections;
`sample_profile` and `build_surface` connect explicit shared boundaries.
See `production-assemblies.md` for executable examples. If the surface folds,
distorts a feature or gives uneven reflections, revise its controls or change
construction. Increasing density alone does not change the intended shape.
For a concave panel or an opening, the [shared-boundary example](production-assemblies.md#create-surfaces-from-outlines-and-sections)
constructs the surrounding faces, fold and returned wall together, then seats a
rigid foot on the resulting host. Place the opening corners and face junctions
before choosing the patch layout.

Read the primary load path or main volume, the secondary planes that turn or cut it, and the tertiary edge treatment in that order. Locate a crease by its start, bend and termination on the surrounding faces. Check the direction of their normals under oblique light. Use a faceted transition where a panel is pressed, a fuller blend where a casting thickens into a mounting boss, or a flat land and cutter radius where a pocket is machined, when the visible evidence supports that interpretation. A line that changes with the light may be a reflection. A painted boundary can use a material assignment on continuous geometry.

Shape both the feature and the surrounding face. Keep the extent and orientation
of a broad planar field, the location of its next break and the section of a
curved region independently editable. In `build_sections`, use `LINEAR` spans
for straight sections and `BEZIER` handles for the curves actually observed.
Straight transverse spans can still form a twisted field if successive sections
do not share a plane. Check the resulting faces, not just the segment labels.
The assembly example combines broad planes, an angular break and a curved return.

Read longitudinal and transverse shape separately. Place interior controls at
changes of slope and where a curved field needs them. A perimeter inset joined
to one broad n-gon can describe a flat field but cannot shape a curved interior.
Three transverse points create two facets unless a deliberate construction
curves them. Keep those facets when they describe the source. Define a different
profile layout for another part when its outline or face regions differ.

Separate outer-face shape, material thickness, mounting offset and edge bevel.
Design the outer face and return, then set wall thickness inward where the
outside silhouette must stay fixed. A thick-looking edge may be a folded return
around a thin wall. Size the bevel to that edge, not to the panel's overall
width. Inspect the two ends and an interior section under grazing light. Fit a
rigid shell through its selected supports while retaining its own face shape; a
single carrier envelope plus offsets cannot express independent part sections.
Use the [inward-wall example](production-assemblies.md#give-an-authored-skin-an-inward-wall)
for native Solidify, an actual aperture and a saved width edit with receiving
supports. Normal wall spacing differs from shrinking an independent inner outline.

Construct the carrier and skin in compatible sections. A whole-body blockout
may locate the outer design envelope; it is not automatically a finished inner
chassis. Keep its surface behind the panel's evaluated inner wall, including
the inward Solidify thickness and the intended gap. Reduce, reshape or recess
the carrier locally when necessary. At a shared station, compare the actual
carrier, underside and outside face in the same frame, then check between
stations. An unsigned nearest-surface distance cannot distinguish an outside
gap from a point buried inside the carrier. Unexpected dark islands in a light
panel require an occlusion/intersection check before a material adjustment.

Inspect a neutral material to judge the whole volume. If proportions are wrong,
change that volume even when small parts have already been made. Build separate
parts when a real seam, removable component, joint or different material makes
them useful. Inspect their assembly early and after changes. Neither one-piece
construction nor part-first assembly is compulsory.

| Need | Useful operation | Inspect next |
| --- | --- | --- |
| Whole silhouette or broad proportion | Cage edit, `sculpt_brush` GRAB, native lattice | Combined silhouette and depth |
| Rounded transition, raised mass or flattened area | SMOOTH, DRAW, INFLATE, FLATTEN | Evaluated curvature and nearby surfaces |
| Corresponding sections and moving ridges/channels | `build_sections`, then native feature-group edits | Section shape, rail curvature and overshoot |
| Plate faces, angular breaks or curved returns | Authored cage faces or `build_sections` with deliberate straight/curved spans | Face extent and direction, longitudinal shape, thickness and stand-off separately |
| Integral fold, rib or recess across a bent skin | Cut the host cage along the boundary and edit the connected faces as a region (assembly guide) | Shared rim, interior return, side section |
| Explicit outline or shared boundary network | Shared cage vertices or `build_surface` boundaries | Continuity, corners and thickness |
| Through-opening or arbitrary prepared cut | `boolean_form` DIFFERENCE | Actual walls, openings and manifoldness |
| Union of intersecting volumes | `boolean_form` UNION | Combined volume, seams and remeshing needs |
| Incised line or pattern | `engrave_path` | Groove depth, intersection and remaining wall |
| Blind pocket with sampled floor/wall bounds | `cut_recess` | The declared samples and visible cavity |

Use a production revision before a destructive remesh, applied Boolean or
topology replacement. A dense mesh alone cannot supply the missing shape.
Refine or remesh when the current cage cannot support the intended feature;
UVs, weights and shape keys need explicit transfer if topology changes.

## Shape a sparse native cage

Use a native cage when a small network of vertices can describe the observed
outline, broad fields and their turns. Place the perimeter and interior rails
in three dimensions before adding Subdivision. A projected outline joined to
one flat face has no interior curvature controls. Share vertices across an
integral crease; keep a separate boundary where the source shows a gap.

The example below is one synthetic folded panel, not a profile to repeat across
different parts. Its negative-Y field is planar, its positive-Y field has
independently authored width and height changes, and a separately placed shared
rail is a deliberate break. Its six positions do not follow a fixed fraction
of the outside width. One omitted quad forms a real opening. The selected crease
weights retain that break, and vertex creases retain the opening's corners;
the curved outside rail is
left free to round. Shape a rounded opening with appropriate perimeter controls
instead of applying these corner choices to every rim.

```python
import bpy

rows = [
    [(0.00,-.60,0), (0.00,-.42,0), (0.00,-.18,0), (0.00,0,0),
     (0.00,.16,.08), (0.00,.39,.13), (0.00,.60,.06)],
    [(.22,-.63,0), (.22,-.42,0), (.22,-.18,0), (.22,.03,0),
     (.22,.19,.13), (.22,.44,.22), (.22,.66,.10)],
    [(.58,-.65,0), (.58,-.42,0), (.58,-.18,0), (.58,.07,0),
     (.58,.21,.16), (.58,.48,.29), (.58,.70,.14)],
    [(.96,-.62,0), (.96,-.42,0), (.96,-.18,0), (.96,.04,0),
     (.96,.19,.14), (.96,.43,.25), (.96,.65,.12)],
    [(1.30,-.55,0), (1.30,-.39,0), (1.30,-.16,0), (1.30,.02,0),
     (1.30,.15,.09), (1.30,.35,.16), (1.30,.54,.07)],
    [(1.55,-.48,0), (1.55,-.34,0), (1.55,-.14,0), (1.55,0,0),
     (1.55,.12,.04), (1.55,.27,.07), (1.55,.44,.02)],
]
columns = len(rows[0])
def vertex(row, column):
    return row * columns + column

faces = []
for row in range(len(rows) - 1):
    for column in range(columns - 1):
        if (row, column) == (2, 1):
            continue  # No face spans the opening.
        faces.append((vertex(row,column), vertex(row+1,column),
                      vertex(row+1,column+1), vertex(row,column+1)))
mesh = bpy.data.meshes.new('Folded cage')
mesh.from_pydata([point for row in rows for point in row], [], faces)
mesh.update()
panel = bpy.data.objects.new('Folded panel', mesh)
bpy.context.collection.objects.link(panel)

ridge = {vertex(row, 3) for row in range(len(rows))}
flat_leaf = {vertex(row, column) for row in range(len(rows)) for column in range(4)}
rim = {vertex(2,1), vertex(3,1), vertex(3,2), vertex(2,2)}
edge_faces = {edge.key: 0 for edge in mesh.edges}
for polygon in mesh.polygons:
    polygon.use_smooth = True
    for key in polygon.edge_keys:
        edge_faces[key] += 1
creases = mesh.attributes.new('crease_edge', 'FLOAT', 'EDGE')
for edge in mesh.edges:
    ids = set(edge.vertices)
    angular_rim = ids <= rim
    angular_border = edge_faces[edge.key] == 1 and ids <= flat_leaf
    if ids <= ridge or angular_rim or angular_border:
        creases.data[edge.index].value = 1.0
        edge.use_edge_sharp = True
corners = mesh.attributes.new('crease_vert', 'FLOAT', 'POINT')
for index in rim:
    corners.data[index].value = 1.0

smooth = panel.modifiers.new('Curved field', 'SUBSURF')
smooth.subdivision_type = 'CATMULL_CLARK'
smooth.levels = smooth.render_levels = 2
wall = panel.modifiers.new('Inward wall', 'SOLIDIFY')
wall.thickness = .018
wall.offset = -1.0
wall.use_even_offset = True
controls = panel.vertex_groups.new(name='Curved field controls')
controls.add([vertex(row,column) for row in (2,3) for column in (4,5)],
             1.0, 'REPLACE')
panel.vertex_groups.new(name='Break rail').add(sorted(ridge), 1.0, 'REPLACE')
```

After assigning vertex-group data, retrieve crease attributes again by name
before later writes. A held Blender attribute reference can resolve to another
data layer after custom-data changes. This example finishes its crease writes
before assigning the group and does not reuse those references afterward.

Inspect the evaluated shape: the wide flat leaf, the abrupt shared rail and
the curved field should remain distinct, and a ray through the opening should
reach the other side. Subdivision can shrink or round the cage outline;
support-loop spacing or selected crease weights determine where that happens.
Edge creases alone can still move an opening's corner vertices; the four vertex
creases above keep those explicitly angular corners in place.
Use supporting rows to control a finite-width transition, rather than assigning
a hard crease to a surface that should turn continuously. A bevel changes an
edge treatment; it does not supply a missing broad curved field. Do not sharpen
all edges to compensate for an incorrect cage.

The stack smooths the outer cage before adding its inward wall. Check the rim,
inner wall and nearby parts together; inward offset alone does not guarantee
clearance. A blind recess needs its own walls and floor instead of an omitted
face. Other shells and decoration must leave a through-opening unobstructed.

After saving and reopening the native, continue with ordinary vertex edits;
there is no shape generator to rerun. Move the interior break to new observed
positions independently of the outside and opening, then adjust the curved
field. The rail's end points stay fixed; its adjoining faces share the edit:

```python
import bpy

panel = bpy.data.objects['Folded panel']
rail = panel.vertex_groups['Break rail'].index
points = sorted((point for point in panel.data.vertices
                 if any(weight.group == rail for weight in point.groups)),
                key=lambda point: point.co.x)
for point, y in zip(points, (0, .05, .115, .075, .03, 0), strict=True):
    point.co.y = y
group = panel.vertex_groups['Curved field controls'].index
for point in panel.data.vertices:
    if any(weight.group == group for weight in point.groups):
        point.co.z += .035
panel.data.update()
```

When several controls need different displacements and the intervening vertices
should move with them, use the [joint local edit](production-assemblies.md#edit-several-local-targets-with-a-fixed-surrounding-cage)
on the saved cage. It retains this Subdivision/Solidify stack and selected
creases; choose a region that leaves the intended crease, rim and attachments
outside it. Targets address basis vertices, not points on the evaluated skin.
Subdivision can move that skin beyond the edited region, so inspect the broad
field and its neighbouring boundaries after the edit.

Choose a different cage layout when the next part has different face regions,
returns or openings. Section surfaces, boundary patches, sculpting and ordinary
unsmoothed faces remain useful alternatives; this example adds no fixed method
priority or automatic reference interpretation.

## Compose an enclosure around an inset

Use this construction when a lens, display or glazing belongs inside a shaped
housing. Resolve the enclosing crown, shoulders, side depth and lower return
together; a colored plate on a low wedge does not supply those surfaces. Read
which surrounding face covers each insert edge in the reference. An exposed
upper edge can stay free while the lower and side edges seat inside a rising
surround; separate objects do not imply a gap around the entire insert. Keep the
receiving opening in that face network, then place the separate insert behind
its lip. A lamp needs its socket volume and the visible extent of its optical
face. Retain the source's lens or emitting-area outline; reducing it to a bright
line does not recover an eye-shaped face. Inspect that face through the complete
mouth from the intended views: a clear axis alone can miss obstruction by a
lip, trim or support.

This synthetic sensor enclosure has independent three-dimensional body rails,
a recessed front optic and a sloping roof window. It is a construction example,
not a profile for another object. The roof has two deliberate planes meeting at
a crown; use more authored controls where the source instead curves. The front
cheeks, optical mouth, bearing ledge and deep floor share actual cage edges. The
roof's omitted faces continue into a return and a seat. The two inserts remain
separate objects with fitted boundaries. Dimensions below are chosen in metres.
The optic's 4 mm rim adjustment moves each corner along its declared inward
direction; it does not specify a uniform 4 mm clearance from every mouth edge.

```python
import bpy, bmesh, math

# +Y is forward. These four enclosing sections have independently placed rails.
sections = [
    [(0,-.44,.48),(.17,-.44,.45),(.28,-.42,.33),(.26,-.40,.12),(.13,-.39,.04),
     (0,-.39,.025),(-.13,-.39,.04),(-.26,-.40,.12),(-.28,-.42,.33),(-.17,-.44,.45)],
    [(0,-.20,.57),(.23,-.20,.52),(.35,-.18,.34),(.32,-.17,.10),(.16,-.16,.015),
     (0,-.16,0),(-.16,-.16,.015),(-.32,-.17,.10),(-.35,-.18,.34),(-.23,-.20,.52)],
    [(0,.20,.45),(.23,.20,.40),(.40,.23,.28),(.34,.25,.075),(.17,.26,.005),
     (0,.26,-.01),(-.17,.26,.005),(-.34,.25,.075),(-.40,.23,.28),(-.23,.20,.40)],
    [(0,.46,.38),(.21,.48,.36),(.32,.50,.29),(.29,.52,.10),(.15,.53,.035),
     (0,.53,.02),(-.15,.53,.035),(-.29,.52,.10),(-.32,.50,.29),(-.21,.48,.36)],
]
vertices, faces = [], []
def ring(points):
    ids = list(range(len(vertices), len(vertices)+len(points)))
    vertices.extend(tuple(p) for p in points)
    return ids
def bridge(a, b):
    faces.extend((a[i],a[(i+1)%len(a)],b[(i+1)%len(b)],b[i]) for i in range(len(a)))
def make(name, points, polygons):
    data = bpy.data.meshes.new(name)
    data.from_pydata(points, [], polygons)
    bm = bmesh.new()
    bm.from_mesh(data)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(data)
    bm.free()
    data.update()
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    return obj

body = [ring(row) for row in sections]
for station in range(3):
    for side in range(10):
        if station == 1 and side in (0, 9):
            continue  # No old roof faces span the glazing aperture.
        a, b = body[station], body[station+1]
        faces.append((a[side],a[(side+1)%10],b[(side+1)%10],b[side]))
faces.append(tuple(reversed(body[0])))

# Front cheek -> optical mouth -> wall -> bearing ledge -> deeper floor.
mouth = [(0,.52,.32),(.17,.52,.31),(.23,.52,.27),(.21,.52,.14),(.12,.52,.11),
         (0,.52,.10),(-.12,.52,.11),(-.21,.52,.14),(-.23,.52,.27),(-.17,.52,.31)]
# Declared corner directions fit this convex footprint; no scaled outline.
inward = [(0,-1),(-.6,-.8),(-1,0),(-.8,.6),(-.6,.8),
          (0,1),(.6,.8),(.8,.6),(1,0),(.6,-.8)]
def inset(points, amount, y):
    return [(x+amount*dx,y,z+amount*dz) for (x,_,z),(dx,dz) in zip(points,inward)]
rim = ring(mouth)
seat_outer = ring([(x,.485,z) for x,y,z in mouth])
seat_inner = ring(inset(mouth,.014,.485))
floor = ring(inset(mouth,.014,.44))
bridge(body[-1],rim)
bridge(rim,seat_outer)
bridge(seat_outer,seat_inner)
bridge(seat_inner,floor)
faces.append(tuple(floor))

# Roof crown: two intentional planes, continuing the enclosing side shoulders.
roof = [body[1][9],body[1][0],body[1][1],body[2][1],body[2][0],body[2][9]]
roof_points = [vertices[i] for i in roof]
roof_directions = [(1,1),(0,1),(-1,1),(-1,-1),(0,-1),(1,-1)]
slope = .05/.23
pane_drop, pane_wall = .006, .004
# Both pane planes have the same normal Z component, so this gives true thickness.
vertical_wall = pane_wall*math.sqrt(1+slope*slope+.3*.3)
def roof_rail(inset_distance, drop):
    points = []
    for (x,y,z),(dx,dy) in zip(roof_points,roof_directions):
        x, y = x+inset_distance*dx, y+inset_distance*dy
        points.append((x,y,.51-.3*y-slope*abs(x)-drop))
    return points
roof_seat = ring(roof_rail(0,pane_drop+vertical_wall))
roof_inner = ring(roof_rail(.014,pane_drop+vertical_wall))
bridge(roof,roof_seat)
bridge(roof_seat,roof_inner)
housing = make('Sensor enclosure',vertices,faces)
housing.vertex_groups.new(name='Front cheeks').add([body[3][2],body[3][8]],1,'REPLACE')
housing.vertex_groups.new(name='Pocket floor').add(floor,1,'REPLACE')
housing.vertex_groups.new(name='Optical pocket').add(rim+seat_outer+seat_inner+floor,1,'REPLACE')
wall = housing.modifiers.new('Inward material wall','SOLIDIFY')
wall.thickness, wall.offset, wall.use_even_offset = .006,-1,True

# The front optic's rim is 4 mm inside its actual mouth and rests on the ledge.
front = inset(mouth,.004,.496)
back = inset(mouth,.004,.485)
optic_vertices = front+back+[(0,.510,.215)]
optic_faces = [(i,(i+1)%10,20) for i in range(10)]
optic_faces += [(i,i+10,(i+1)%10+10,(i+1)%10) for i in range(10)]
optic_faces.append(tuple(reversed(range(10,20))))
optic = make('Seated front optic',optic_vertices,optic_faces)
top, bottom = roof_rail(.003,pane_drop),roof_rail(.003,pane_drop+vertical_wall)
pane_faces = [(0,1,4,5),(1,2,3,4),(11,10,7,6),(10,9,8,7)]
pane_faces += [(i,(i+1)%6,(i+1)%6+6,i+6) for i in range(6)]
pane = make('Seated roof glazing',top+bottom,pane_faces)
for obj in (optic,pane):
    obj.parent = housing
```

Inspect the whole without materials first. The side shoulders must connect the
upper surround to the front cheeks and chin, rather than end as separate strips.
Hide the two inserts temporarily: the roof exposes the interior, while the
front pocket shows a wall, shelf and floor. There is no old host face across
either mouth. Look from the front, side and above to see the lip obscure the
insert edge and the intended reveal remain. The upper pane's two faces have
4 mm normal thickness; their seating planes share its actual underside. The
front optic has a deliberately crowned face and a flat rear mounting plane.
These are explicit authored relationships, not a general offset or fit solver.

After saving and reopening, change the cheek positions and pocket depth
independently. This edit leaves both mouths, bearing seats and inserts fixed;
the shared surrounding faces follow the cheeks and the inner walls follow the
floor. Changing a mouth instead also requires revising its return, seat and
insert boundary from that new design, not moving a detached overlay.

```python
import bpy

housing = bpy.data.objects['Sensor enclosure']
cheeks = housing.vertex_groups['Front cheeks'].index
floor = housing.vertex_groups['Pocket floor'].index
for point in housing.data.vertices:
    groups = {weight.group for weight in point.groups}
    if cheeks in groups:
        point.co.x += .025 if point.co.x > 0 else -.025
        point.co.z += .012
    if floor in groups:
        point.co.y -= .020
housing.data.update()
```

To reposition the complete optical feature after that edit, move its shared
mouth, receiving walls, ledge and floor together with the optic. This changes
where the front faces meet the pocket while the enclosing perimeter and roof
stay fixed. A differently shaped mouth requires editing its corresponding
insert outline as well.

```python
import bpy

housing = bpy.data.objects['Sensor enclosure']
pocket = housing.vertex_groups['Optical pocket'].index
for point in housing.data.vertices:
    if any(weight.group == pocket for weight in point.groups):
        point.co.z += .008
housing.data.update()
bpy.data.objects['Seated front optic'].location.z += .008
```

Compare the same whole and open-pocket views before and after. Preserve the
intended broad planes and inspect any twisted quads, inner offsets and adjacent
parts; an inward Solidify does not guarantee local wall clearance. Add a small
edge finish only after the face placement is accepted. For an articulated
assembly, fit this enclosing volume around the actual moving envelope and
repeat the neutral source comparison after the clearance edit. A supported
pivot or collision-free sample does not establish the exterior's likeness.

## Connect multiple views to native form controls

Keep the views in one world frame. Use identifiable common anchors to choose
each camera's pose, scale and framing; a rendered model is not another original
view. Use a separate caller-created scene for each differently shaped image
frame. Set that scene's render aspect to its image and pass it with the camera;
the coordinate helpers do not change the active scene or its resolution.

Choose the observation that actually constrains the form:

| Observation | Coordinate operation | Geometry consumer |
| --- | --- | --- |
| The same physical corner or junction is identifiable in multiple views | `triangulate_landmark` with explicit camera interpretations and pixel tolerance | Existing cage vertex, shared boundary or section control |
| Width or height at a chosen station; matching surface point is unknown | `image_to_plane` on a suitable view-facing plane, then read the constrained coordinate | Separate left/right, upper/lower section controls |
| The feature is hidden or views disagree | Retain an explicit depth/shape hypothesis and inspect another view | Author the unresolved section; do not label it measured |

Silhouette extrema in different views are generally different surface points.
Do not triangulate them as a pair. For a tapered seat or housing, locate the same
longitudinal stations, read width in the top view and profile height in the side
view, then design the transverse face between those constraints. A width and a
height do not determine its crown, crease or wall thickness. Keep narrow and
wide regions at their observed stations instead of uniformly scaling one
generic profile. Use the original material/crease boundaries to separate broad
faces and recesses; a modeled cap or marking is not evidence for a source point.

For axis-aligned side/top views, a side plane such as `Y=0` yields profile
heights and a top plane such as `Z=constant` yields widths. Combine those
independent coordinates at explicitly associated longitudinal stations. A
transverse `X=constant` section plane is parallel to those orthographic rays and
cannot locate their image points by ray-plane intersection. The chosen planes
and station associations remain modeling assumptions, not recovered depth.

`reference_space.triangulate_landmark` accepts observations containing `camera`,
`pixel`, `image_size` and optional `scene`. It returns a plain `point`, per-view
`reprojection_errors` in input order, their `max_reprojection_error`, world
`ray_distances`, the strongest acute `ray_angle_degrees`, and
`quantization_error` from storing the solved point in Blender precision. It
minimizes unweighted squared perpendicular world distances to the camera rays,
not pixel reprojection error. The reported residuals are measured from the
returned point. Excess pixel error, insufficient angular separation or a point
behind a camera raises `ValueError` without changing scene data.

Choose the pixel tolerance from observation uncertainty at the supplied image
size. Do not raise it simply to admit incompatible views. Small residuals only
show agreement with those cameras and correspondences; they do not validate
camera calibration or hidden shape. Recompute the points after changing either.

This executable synthetic example moves a shared crease in an ordinary cage.
Its two source frames have different aspects. The pixel pairs describe the same
two crease endpoints; they are not a default profile or source-camera solution:

```python
import bpy
from mathutils import Vector
from reference_space import triangulate_landmark
from local_edit import edit_region

def source_frame(name, size, location):
    scene = bpy.data.scenes.new(name)
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    camera = bpy.data.objects.new(name, bpy.data.cameras.new(name))
    scene.collection.objects.link(camera)
    camera.location = location
    camera.rotation_euler = (-Vector(location)).to_track_quat('-Z', 'Y').to_euler()
    camera.data.type, camera.data.sensor_fit = 'ORTHO', 'HORIZONTAL'
    camera.data.ortho_scale = 4.0
    return dict(camera=camera, image_size=size, scene=scene)

side = source_frame('Source side', (800, 600), (0, -6, 0))
front = source_frame('Source front', (600, 600), (6, 0, 0))
observed = [((400, 240), (360, 255)), ((400, 360), (360, 345))]
solved = [triangulate_landmark(
    [dict(side, pixel=a), dict(front, pixel=b)], max_reprojection_error=.01)
    for a, b in observed]

data = bpy.data.meshes.new('Crease cage')
data.from_pydata([(-.5, 0, -.3), (-.5, 0, .3), (0, 0, .3),
                  (0, 0, -.3), (.5, 0, .3), (.5, 0, -.3)], [],
                 [(0, 3, 2, 1), (3, 5, 4, 2)])
data.update()
cage = bpy.data.objects.new('Crease cage', data)
bpy.context.scene.collection.objects.link(cage)
edit_region(cage, region=[2, 3],
            handles={2: solved[0]['point'], 3: solved[1]['point']},
            max_displacement=.5)
```

The other four cage vertices remain fixed. Both faces use the same moved
crease vertices. These coordinates can also populate authored profiles for
`surface_patch.build_sections` in the assembly guide. Use ordinary native edits
when the cage does not meet `edit_region`'s static/unparented contract. Neither
path retains a live reference binding. Save a revision, inspect the combined
form in the original views and a depth-revealing view, and revise the responsible
sections before adding small fittings.

## Place reference landmarks in a chosen plane

Establish the whole outline, widest sections and opening rims in a common
spatial layout before refining individual plate corners. Put adjoining faces
and their support into compatible sections. Image rays constrain projection;
they do not determine depth, planarity or contact. A construction plane can
locate a section through several surfaces rather than flatten a complete part.
With several original views, the same 3D feature must answer their projections
together; each camera and hidden depth remains a provisional interpretation.

`reference_space.image_to_plane` intersects an image ray with an explicitly
chosen world plane. Use an existing Blender perspective or orthographic camera
representing the source view, the full image dimensions and a plane anchored
to the intended section or interface. It does not find the camera or infer the
plane. This synthetic fold places one broad face in `z=0`, then constrains the
adjoining face to pass through the same spatial crease:

```python
import bpy
from mathutils import Vector
from reference_space import image_to_plane, project_to_image

# source_camera represents a provisional source view. These synthetic pixels
# and face directions illustrate the construction, not a default part shape.
image_size = (1000, 750)
bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = image_size
face_plane = dict(plane_origin=(0, 0, 0), plane_normal=(0, 0, 1))
crease = [Vector(image_to_plane(source_camera, p, image_size=image_size, **face_plane))
          for p in [(440, 300), (440, 500)]]
along = (crease[1] - crease[0]).normalized()
across = Vector((.6, 0, -.8))  # Authored direction into the adjoining face.
side_plane = dict(plane_origin=crease[0], plane_normal=along.cross(across))
left = [image_to_plane(source_camera, p, image_size=image_size, **face_plane)
        for p in [(340, 300), (340, 500)]]
right = [image_to_plane(source_camera, p, image_size=image_size, **side_plane)
         for p in [(540, 300), (540, 500)]]

mesh = bpy.data.meshes.new('Shared crease cage')
mesh.from_pydata([left[0], crease[0], crease[1], left[1], right[0], right[1]],
                 [], [(0, 3, 2, 1), (1, 2, 5, 4)])
mesh.update()
fold = bpy.data.objects.new('Folded face', mesh)
bpy.context.scene.collection.objects.link(fold)
wall = fold.modifiers.new('Inward wall', 'SOLIDIFY')
wall.thickness, wall.offset = .025, -1
projected = [project_to_image(source_camera, p, image_size=image_size) for p in crease]
```

Both faces reuse the crease vertices. Choose another section or face direction
where the reference bends; a whole panel can contain several planar and curved
regions. For separate components, keep independent vertices and derive the
seam, lap or bearing from the shared interface. A flush cover comes from its
receiving footprint; a proud cover retains its own exterior and connects at
selected supports. Neither needs an unrelated plane for each mating surface.

Pixels use top-left image-edge coordinates; add `.5` yourself when starting
from integer pixel-center indices. Use the full uncropped camera image with
matching aspect, including pixel aspect; proportional resizing is supported.
Keep the independently authored exterior while fitting its selected contacts;
do not derive every panel by offsetting one carrier envelope. Forward projection
reports coordinates, including points outside the image, without judging
likeness. Compare the combined masses and openings under the chosen camera;
a roundtrip of the same lifted points only confirms the coordinate conversion.

## Reshape the whole or a masked region

`from sculpt import sculpt_brush` edits an existing single-user mesh in Object
Mode. `center`, `radius`, GRAB `delta` and DRAW/FLATTEN `direction` use world
coordinates. Lengths use the scene's world coordinate unit. Radius is positive.
The brush has a smooth radial falloff and touches only the selected support.

| Operation | Inputs | Effect |
| --- | --- | --- |
| `GRAB` | `delta=(x,y,z)` | Moves the supported cage by a weighted world displacement |
| `DRAW` | `direction`, signed `strength` | Moves along a chosen world direction |
| `INFLATE` | signed `strength` | Moves along the cage's world-space vertex normals |
| `SMOOTH` | `strength` in 0..1, optional `iterations` | Relaxes neighboring cage positions |
| `FLATTEN` | `direction`, `strength` in 0..1 | Moves toward the plane through `center` |

`mask` can be existing vertex indices or a weighted vertex-group name. Omit it
for the whole cage. `pin_boundary=True` freezes open boundary vertices. Optional
`symmetry=('X',)` reflects the brush about world planes through
`symmetry_origin`; overlapping reflected brushes do not add their strengths.
Do not impose symmetry when the source is asymmetric.

```python
from sculpt import sculpt_brush

# body is an existing scene mesh. Read the whole form before choosing these
# world-space measurements; the numbers illustrate the call, not a reference.
result = sculpt_brush(body, operation='GRAB', center=(1.2, 0, 0.3),
                      radius=0.9, delta=(0.1, 0, 0.08))
sculpt_brush(body, operation='SMOOTH', center=(1.2, 0, 0.3),
             radius=0.5, strength=0.2, iterations=2)
```

The result reports affected/changed vertex counts, maximum displacement and
storage error. A brush outside the mesh can return `no-effect`; it is not a
shape improvement. Inspect the render after a meaningful edit.

The object, parent, materials, UVs, groups and modifiers remain ordinary Blender
data. Existing shape keys receive the same local displacement, retaining their
relative offsets. The brush edits the **base cage**, before modifiers, posing
and active shape-key deformation. Its center is not a hit on the evaluated
surface. Inspect both the base and evaluated form, especially with armatures,
Boolean operands or large deformations. The helper does not add vertices,
guarantee thickness or prevent intersections. Invalid or unrepresentable edits
restore the stored coordinates. Use `edit_region` for supported explicit handle
targets and sampled distance bounds instead of treating this brush as a solver.

## Cut or combine prepared forms

`from mesh_form import boolean_form` takes a scene-linked target and prepared
mesh operand. Both must evaluate to closed, consistently wound solids at the
chosen stack position; the operand must be one connected solid. Use `DIFFERENCE` for an opening, `UNION` for a combined volume,
or `INTERSECT` to retain their overlap. Blender's native Exact Boolean stays
editable. The target cage, object identity, parent and existing layers survive;
the evaluated topology can change.

Construct an opening's empty volume from outside the outermost material at
the Boolean's insertion point through the intended tunnel or cavity depth.
Derive the host mouth, rim and tunnel from one aperture boundary. A cutter
starting at an independently placed rim can leave a solid cap ahead of it;
include the evaluated modifier prefix's outer extent along the cut direction.
Later bevels can shrink those bounds, so measuring the final stack can miss
material that the Boolean actually receives. Give every
later shell, support or trim crossing that empty volume a compatible opening,
or shape it outside the aperture.

```python
import bpy
from mathutils import Vector
from mesh_form import boolean_form

# New through-opening along world Y; X/Z place its authored mouth.
# A blind pocket instead ends at its deliberately chosen interior floor.
if body.modifiers.get('Opening') is not None:
    raise ValueError('Use an unused feature name; re-edit the existing cutter at its saved slot.')
modifiers = list(body.modifiers)
index = len(modifiers)
while index and modifiers[index - 1].type in {'BEVEL', 'WEIGHTED_NORMAL', 'TRIANGULATE'}:
    index -= 1
before = modifiers[index].name if index < len(modifiers) else None
visibility = [(m, m.show_viewport, m.show_render) for m in modifiers[index:]]
try:
    for modifier, _, _ in visibility:
        modifier.show_viewport = modifier.show_render = False
    bpy.context.view_layer.update()
    evaluated = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    ys = [(evaluated.matrix_world @ Vector(corner)).y for corner in evaluated.bound_box]
finally:
    for modifier, viewport, render in visibility:
        modifier.show_viewport, modifier.show_render = viewport, render
    bpy.context.view_layer.update()
front, back = min(ys), max(ys)
margin = .02  # World units; extend beyond both faces of the measured prefix.
bpy.ops.mesh.primitive_cube_add(size=1, location=(1.15, (front + back) / 2, .15))
cutter = bpy.context.object
cutter.name = 'OpeningCutter'
cutter.scale = (.45, back - front + 2 * margin, .35)
boolean_form(body, 'Opening', operand=cutter, operation='DIFFERENCE', before=before)
```

This new-feature example measures the prefix before the trailing finish and
passes that same insertion boundary explicitly; without a finish it appends.
For a re-edit, keep the existing feature's owned cutter and saved slot. Measure
the prefix before that Boolean, excluding it and every later modifier, then
revise the retained cutter instead of rerunning this creation snippet.

The operand becomes an enabled construction mesh with `hide_render=True`.
It remains in the native scene and drives the Boolean; production framing and
GLB omit its own surface. Do not disable or unlink it. A prepared part is still
an ordinary asset until you explicitly use it as this operation's operand.
To reuse a cutter for a different feature, create a new object from a copied
mesh datablock and set its intended transform. A whole-object copy also copies
the existing feature ownership and is rejected; it is not an independent cutter.

By default, a new operation is placed before trailing Bevel/Weighted Normal/
Triangulate finishes; an existing operation keeps its position. Use
`before='ExistingModifierName'` to specify the intended position.
For an open shell, cut after Solidify has produced a closed solid. Cutting
before Solidify is supported only if that earlier stage is already solid.
Reusing the operation name edits that native
operation instead of stacking duplicates. Edit the retained cutter with
ordinary Blender tools for later corrections.

Use closed, consistently wound solids for predictable solid operations. Nearly
tangent surfaces, coplanar overlaps and self-intersections need inspection.
The helper rejects empty or unmeasurably changed results and disconnected unions;
UNION needs both a real overlap and added volume. Its current-frame solid/volume
observations do not establish freedom from self-intersections, good edge flow
or visual quality. Inspect new face materials/UVs, the interior and the reopened export;
prepare a suitable deformation mesh if the result must bend.

## Engrave a path on the form

`from mesh_form import engrave_path` builds a round-section cutter from
world-space `points` and a positive `radius`, then retains a DIFFERENCE Boolean.
Choose the path from the actual surface. Position its center so its cross-section
intersects the solid to the intended depth; it does not automatically project
the path onto the host. Use `cyclic=True` for a closed outline.

```python
from mesh_form import engrave_path

# Example on a locally flat top at z=0.55: the tube intersects the surface.
engrave_path(body, 'PanelGroove',
             points=[(-0.8, -0.3, 0.54), (0.3, -0.3, 0.54),
                     (0.55, -0.1, 0.54)], radius=0.035)
```

For a curved host, sample or deliberately author points on that surface, with
consistent inward depth. A separate raised ornament can instead use a prepared
solid with UNION. Keep a removable ornament separate and use the mounting
guide when it must follow later host edits.

Reusing the path operation name updates its retained cutter. Its source mesh
stays editable and follows the target transform. Inspect groove corners,
remaining thickness and nearby openings. The helper neither recognizes a
pattern from an image nor certifies minimum wall thickness. Use a different
native technique when a round cutter does not express the desired section.

## Continue from the whole to detail and back

Preserve a useful native revision before each meaningful change. Compare the
new render with the original and previous revision at fixed framing. Check
large volume, openings and part relationships before judging small decoration.
If the detail weakens the form, revise or remove it; if the whole shape needs a
broader correction, return to the cage and revisit affected cutters/mounts.

Keep the editable native model for continued authoring. Delivery evaluates
supported static modifiers and excludes construction surfaces. Shape-key or
skinned meshes with unapplied non-armature modifiers need an explicit delivery
decision; static Boolean evaluation does not bake deformation or motion. Read
`production-topology.md` for evaluated checks and `production-review.md` for
fixed views. Passing a command or a topology check does not approve resemblance
or visual quality.

## Paint a surface finish on the host

A chip that exposes primer can change color and roughness while leaving the
plate's edge and depth continuous. Use the host's existing UVs and a packed
image for marks of this kind. Trace specific chips in the reference when
visible. Keep deep damage, openings and part returns on the cage. Compare
the coated and neutral material at the intended screen size before repeating
detail across every link. An image already carrying the finish may suffice.

For example, paint the exposed primer into a chosen region of a color atlas
already linked to the model. The same outline can write roughness or metallic
values into an appropriate data map. Coordinates are normalized Blender UVs,
with the origin at bottom left. RGBA brush colors use the image's working
space. The brush alpha controls coverage and the existing image alpha stays
intact. Pack the finished image before native save and GLB export.

```python
from surface_finish import paint_uv_polygons

atlas = bpy.data.images["Coating"]
edge = [(.22,.41), (.34,.42), (.30,.435), (.27,.432), (.24,.448)]
paint_uv_polygons(atlas, [(edge, (.28,.14,.045,1.0))])
atlas.pack()
```

Stacked, tiled, or mirrored UVs share every painted mark. A unique scratch
needs a separate island or atlas region; an overlapping shared trim can
carry a repeating finish. For marks crossing an island seam, paint the
corresponding outlines on both islands. Leave padding for texture filtering.
