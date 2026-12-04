"""Map image landmarks to explicitly chosen world planes through a native camera.

The author supplies the camera and depth hypothesis. These operations neither
infer either one nor project onto an existing mesh. Returned coordinates are
ordinary points; no objects, bindings, controls or calibration state are added.
"""
import math
from numbers import Integral, Real


def _coordinates(value, count, label):
    try:
        values = tuple(value)
    except TypeError as exc:
        raise ValueError(f'{label} needs {count} finite coordinates') from exc
    if len(values) != count or any(isinstance(x, bool) or not isinstance(x, Real)
                                  for x in values):
        raise ValueError(f'{label} needs {count} finite coordinates')
    try:
        values = tuple(float(x) for x in values)
    except (OverflowError, ValueError) as exc:
        raise ValueError(f'{label} exceeds the supported numeric range') from exc
    if not all(math.isfinite(x) for x in values):
        raise ValueError(f'{label} needs {count} finite coordinates')
    return values


def _vector(value, label):
    from mathutils import Vector
    vector = Vector(_coordinates(value, 3, label))
    if not all(math.isfinite(x) for x in vector):
        raise ValueError(f'{label} exceeds Blender coordinate precision')
    return vector


def _image_size(value):
    try:
        size = tuple(value)
    except TypeError as exc:
        raise ValueError('image_size needs positive integer width and height') from exc
    if len(size) != 2 or any(isinstance(x, bool) or not isinstance(x, Integral)
                             or not 0 < x <= 2**31-1 for x in size):
        raise ValueError('image_size needs positive integer width and height')
    return tuple(int(x) for x in size)


def _camera(camera, image_size, scene):
    import bpy
    scene = bpy.context.scene if scene is None else scene
    if not isinstance(scene, bpy.types.Scene):
        raise ValueError('scene must be a Blender Scene')
    if (not isinstance(camera, bpy.types.Object) or camera.type != 'CAMERA'
            or scene.objects.get(camera.name) != camera):
        raise ValueError('camera must be a Camera object linked to the supplied scene')
    if camera.data.type not in {'PERSP', 'ORTHO'}:
        raise ValueError('only PERSP and ORTHO cameras are supported')
    size = _image_size(image_size)
    render = scene.render
    if render.use_border and render.use_crop_to_border:
        raise ValueError('cropped render borders are unsupported; use the full image frame')
    if render.use_multiview:
        raise ValueError('multiview/stereo rendering is unsupported; use a single camera view')
    resolution = (render.resolution_x, render.resolution_y)
    scaled = tuple(max(1, x * render.resolution_percentage // 100) for x in resolution)
    # Proportional resizes preserve the full frame. A percentage render can
    # truncate each dimension separately, so also admit that exact aspect.
    if not any(size[0] * height == size[1] * width for width, height in (resolution, scaled)):
        raise ValueError('image_size aspect must match the scene full-frame render aspect')
    aspect = (render.pixel_aspect_x, render.pixel_aspect_y)
    if any(not math.isfinite(x) or x <= 0 for x in aspect):
        raise ValueError('scene pixel aspect must be finite and positive')

    # Update dependency evaluation, not camera data, active camera or selection.
    # Read the supplied scene even when it is not the current context scene.
    layer = bpy.context.view_layer if scene == bpy.context.scene else scene.view_layers[0]
    layer.update()
    graph = layer.depsgraph
    evaluated = camera.evaluated_get(graph)
    if not evaluated.is_evaluated:
        raise ValueError('camera must be enabled in the evaluated scene view layer')
    world = evaluated.matrix_world.normalized()
    if not all(math.isfinite(x) for row in world for x in row):
        raise ValueError('camera transform must be finite')
    try:
        inverse = world.inverted()
    except ValueError as exc:
        raise ValueError('camera transform must be nonsingular') from exc
    if not all(math.isfinite(x) for row in inverse for x in row):
        raise ValueError('camera inverse transform must be finite')
    projection = evaluated.calc_matrix_camera(graph, x=size[0], y=size[1],
                                              scale_x=aspect[0], scale_y=aspect[1])
    if not all(math.isfinite(x) for row in projection for x in row):
        raise ValueError('camera projection must be finite')
    return evaluated.data.type, size, world, inverse, projection


def image_to_plane(camera, pixel, *, image_size, plane_origin, plane_normal, scene=None):
    """Return the world point where an image ray meets an authored world plane.

    ``pixel`` uses continuous top-left image coordinates: (0, 0) and (width,
    height) are frame corners; pixel centers use (column + .5, row + .5).
    ``image_size`` is (width, height). Coordinates outside the frame are allowed
    and never clamped. ``plane_origin`` and ``plane_normal`` explicitly choose
    the depth/section plane; its normal need not have unit length.

    PERSP and ORTHO use the current evaluated Blender camera, including lens,
    sensor fit, shift, transform and scene pixel aspect. The image must be an
    uncropped full frame with the scene render aspect, or a proportional resize;
    the actual resolution_percentage dimensions (integer truncation) also work.
    Crop-to-border, stereo, panorama and nonlinear image warps are unsupported.
    Parallel/near-parallel rays and intersections at or behind the camera fail.

    The returned tuple is a snapshot in Blender coordinate precision. Changing
    the camera or plane requires another call. No geometry is moved, no depth
    is inferred, and a matching projection does not establish correct 3D form.
    """
    from mathutils import Vector
    x, y = _coordinates(pixel, 2, 'pixel')
    origin = _vector(plane_origin, 'plane_origin')
    normal = _coordinates(plane_normal, 3, 'plane_normal')
    length = math.hypot(*normal)
    if not math.isfinite(length) or length == 0:
        raise ValueError('plane_normal must have a nonzero finite length')
    normal = Vector(tuple(x/length for x in normal))
    kind, (width, height), world, inverse, projection = _camera(camera, image_size, scene)
    try:
        local = projection.inverted() @ Vector((2*x/width-1, 1-2*y/height, -1, 1))
    except (ValueError, OverflowError) as exc:
        raise ValueError('camera ray exceeds supported projection coordinates') from exc
    if not all(math.isfinite(v) for v in local) or local.w == 0:
        raise ValueError('camera ray is not finite')
    local = local.xyz / local.w
    if kind == 'PERSP':
        ray_origin = world.translation
        direction = world.to_3x3() @ local
    else:
        ray_origin = world @ Vector((local.x, local.y, 0))
        direction = world.to_3x3() @ Vector((0, 0, -1))
    length = math.hypot(*direction)
    if not math.isfinite(length) or length == 0:
        raise ValueError('camera ray must have a nonzero finite direction')
    direction = Vector(tuple(x/length for x in direction))
    denominator = normal.dot(direction)
    if abs(denominator) <= 1e-7:
        raise ValueError('camera ray is parallel or nearly parallel to the chosen plane')
    distance = normal.dot(origin-ray_origin) / denominator
    if not math.isfinite(distance) or distance <= 0:
        raise ValueError('chosen plane intersects at or behind the camera')
    point = ray_origin + direction*distance
    local_point = inverse @ point
    if (not all(math.isfinite(v) for v in (*point, *local_point)) or local_point.z >= 0):
        raise ValueError('plane intersection is nonfinite or at/behind the camera')
    return tuple(point)


def project_to_image(camera, point, *, image_size, scene=None):
    """Return unclamped top-left pixel coordinates of a world point.

    Use the same full-frame camera/image contract as ``image_to_plane``. The
    point must be in front of the camera. Output can lie outside the image;
    this operation does not test clipping planes, visibility or occlusion.
    No scene data, selection or active camera is changed.
    """
    from mathutils import Vector
    point = _vector(point, 'point')
    _, (width, height), _, inverse, projection = _camera(camera, image_size, scene)
    local = inverse @ point
    if not all(math.isfinite(v) for v in local) or local.z >= 0:
        raise ValueError('point must be finite and in front of the camera')
    clip = projection @ Vector((*local, 1))
    if not all(math.isfinite(v) for v in clip) or clip.w <= 0:
        raise ValueError('point exceeds supported projection coordinates')
    return ((clip.x/clip.w+1)*width/2, (1-clip.y/clip.w)*height/2)
