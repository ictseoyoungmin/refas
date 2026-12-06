# Reference analysis and primary forms

Use this page to turn original views into proportions, cross-sections and
feature boundaries. Operation recipes are in [surface construction](production-surfaces.md);
fitting already shaped parts is in [assemblies](production-assemblies.md).

- [Read the design and block out proportions](#read-the-design-and-block-out-proportions)
- [Choose the construction that expresses the shape](#choose-the-construction-that-expresses-the-shape)
- [Connect multiple views to native form controls](#connect-multiple-views-to-native-form-controls)
- [Place reference landmarks in a chosen plane](#place-reference-landmarks-in-a-chosen-plane)

## Read the design and block out proportions

Choose world units and a front/up convention. Locate the overall length,
width and height from the original views. Use a known dimension or an authored
scale datum; keep conflicting dimensions and inferred depth explicit.

Place the main masses, joint centers and negative spaces in one scene frame.
Use a few editable volumes to retain the complete asset's proportions while
developing a defining region. Keep the gaps between those masses visible:
a cockpit opening, armhole or wheel arch constrains the surrounding surfaces
as much as the outer contour.

Locate useful longitudinal stations at changes of width, height or face
direction. In corresponding original views, read profile height and width at
those stations. Author the transverse section between them: crown, shoulder,
broad face, crease and return. Give parts with different face regions their
own section layout.

Read interior lines by their geometric role. A crease starts, bends and ends
on adjoining faces; a T-junction identifies an occluding edge; a highlight
changes with the surface normal and lighting. Separate those from material
boundaries. For an opening, identify its host surface, rim, visible wall and
interior. For an overlapping shell, locate the crest, free edge and revealed
strip before choosing separate objects.

Use the outer blockout as a design envelope. Shape the eventual carrier
behind the finished shell's inner wall, leaving the required stand-off and
movement space. The shell's exterior, wall thickness, edge radius and support
offset are independent dimensions.

## Choose the construction that expresses the shape

Match the editable controls to the observed face layout. Read longitudinal and
transverse curvature separately. Position interior controls where slopes
change; the perimeter alone does not determine the shape between its edges.

| Observed form | Authoring controls | Operation recipe |
| --- | --- | --- |
| Distinct planes, curved fields and a shared crease | Native vertices and interior rails, selected support loops or crease weights | [Sparse cage](production-surfaces.md#shape-a-sparse-native-cage) |
| A section whose width, crown and return change along its length | Independently authored profiles at corresponding stations; straight or Bezier spans | [Corresponding sections](production-surfaces.md#interpolate-corresponding-sections) |
| Faces organized around a concave boundary or aperture | Shared boundary network and separately placed interior fields | [Boundary surfaces](production-surfaces.md#create-surfaces-from-outlines-and-sections) |
| A lens or screen seated inside a housing | Crown, cheeks, mouth, return and seat in one enclosing face network | [Enclosure and inset](production-surfaces.md#compose-an-enclosure-around-an-inset) |

Keep a planar field coplanar across its longitudinal stations. Use interior
controls and a deliberate curved construction for camber; three transverse
points in an unsmoothed mesh create two facets. A small bevel treats an edge
and does not supply a missing broad curved field. Place support loops for a
finite-width transition and crease weights for an actual sharp break.

For continuous skin, share the crease or opening vertices with the surrounding
faces. For a separate insert, define the host mouth and its receiving seat,
then give the insert its own shape inside that boundary. A flush hatch derives
from its housing footprint; a proud shell meets its carrier at selected
supports. Use [interface fitting](production-assemblies.md) for those relations.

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
[`surface_patch.build_sections`](production-surfaces.md#interpolate-corresponding-sections).
Use ordinary native edits
when the cage does not meet `edit_region`'s static/unparented contract. Neither
path retains a live reference binding. Changed observations require new
coordinates for the responsible controls.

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
likeness. A roundtrip of the same lifted points only confirms the coordinate
conversion.
