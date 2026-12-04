"""Locate image landmarks through explicitly authored native cameras.

The author supplies cameras, feature correspondence and any chosen plane.
Returned coordinates are ordinary points; no objects, bindings, controls or
calibration state are added, and no existing mesh is projected or changed.
"""
from collections.abc import Mapping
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


def _image_ray(camera, pixel, image_size, scene):
    from mathutils import Vector
    x, y = _coordinates(pixel, 2, 'pixel')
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
    if not all(math.isfinite(x) for x in ray_origin):
        raise ValueError('camera ray origin must be finite')
    return ray_origin, direction, inverse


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
    origin = _vector(plane_origin, 'plane_origin')
    normal = _coordinates(plane_normal, 3, 'plane_normal')
    length = math.hypot(*normal)
    if not math.isfinite(length) or length == 0:
        raise ValueError('plane_normal must have a nonzero finite length')
    normal = Vector(tuple(x/length for x in normal))
    ray_origin, direction, inverse = _image_ray(camera, pixel, image_size, scene)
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


def _dot3(a, b):
    return math.fsum(x*y for x, y in zip(a, b))


def _cross3(a, b):
    return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])


def _solve3(matrix, rhs):
    # Three-dimensional normal equations, kept in Python double precision.
    rows = [list(row)+[value] for row, value in zip(matrix, rhs)]
    for column in range(3):
        pivot = max(range(column, 3), key=lambda i: abs(rows[i][column]))
        if abs(rows[pivot][column]) <= 1e-12:
            raise ValueError('camera rays do not constrain a numerically stable point')
        rows[column], rows[pivot] = rows[pivot], rows[column]
        for i in range(column+1, 3):
            factor = rows[i][column]/rows[column][column]
            for j in range(column, 4):
                rows[i][j] -= factor*rows[column][j]
    result = [0., 0., 0.]
    for i in range(2, -1, -1):
        result[i] = (rows[i][3]-math.fsum(rows[i][j]*result[j]
                                        for j in range(i+1, 3)))/rows[i][i]
    return result


def triangulate_landmark(observations, *, max_reprojection_error,
                         min_ray_angle_degrees=1.0):
    """Locate one corresponding feature from two or more authored camera views.

    Each observation is a mapping with ``camera``, ``pixel``, ``image_size``
    and optional ``scene``. Pixel and full-frame conventions match
    ``image_to_plane``. Differently framed crops can use separate supplied
    scenes with their own render aspects; no scene settings are changed.

    Minimize the unweighted sum of squared perpendicular WORLD distances to
    the image ray lines, not pixel reprojection error. Ray origins are recentered
    for a double-precision solve. The result is then rounded to Blender point
    precision and reprojected. ``max_reprojection_error`` is a required finite
    nonnegative Euclidean pixel bound, applied separately to every observation.
    ``min_ray_angle_degrees`` must be in (0, 90]; the strongest acute pair angle
    must meet it. Numerically singular rays and points at/behind a camera fail.

    Return ``point``, ``reprojection_errors`` and perpendicular ``ray_distances``
    in input order, their ``max_reprojection_error``, ``ray_angle_degrees`` and
    ``quantization_error`` (world distance lost when rounding the solved point).
    That last value is not an uncertainty bound: camera/input precision and
    correspondence error remain. All errors describe the returned point.

    Only observations of the SAME physical feature constrain one point.
    Different views' silhouette extrema usually are not correspondences.
    Cameras, scale and feature identity remain authored hypotheses; this does
    not calibrate views, reject outliers automatically or infer whole sections.
    The returned snapshot creates no geometry, bindings or persistent state.
    """
    limit, angle_limit = _coordinates((max_reprojection_error, min_ray_angle_degrees),
                                     2, 'error and angle bounds')
    if limit < 0 or not 0 < angle_limit <= 90:
        raise ValueError('pixel error must be nonnegative and ray angle in (0, 90]')
    try:
        views = tuple(observations)
    except TypeError as exc:
        raise ValueError('observations needs at least two camera observations') from exc
    if len(views) < 2:
        raise ValueError('observations needs at least two camera observations')
    origins, directions, pixels, frames = [], [], [], []
    required = {'camera', 'pixel', 'image_size'}
    for view in views:
        if (not isinstance(view, Mapping) or not required.issubset(view)
                or any(key not in required | {'scene'} for key in view)):
            raise ValueError('each observation needs camera, pixel, image_size and optional scene')
        pixel = _coordinates(view['pixel'], 2, 'pixel')
        frame = dict(camera=view['camera'], image_size=_image_size(view['image_size']),
                     scene=view.get('scene'))
        origin, direction, _ = _image_ray(frame['camera'], pixel, frame['image_size'], frame['scene'])
        origins.append(tuple(origin))
        length = math.hypot(*direction)
        directions.append(tuple(x/length for x in direction))
        pixels.append(pixel)
        frames.append(frame)
    angle = max(math.degrees(math.atan2(math.hypot(*_cross3(a, b)), abs(_dot3(a, b))))
                for i, a in enumerate(directions) for b in directions[i+1:])
    if angle < angle_limit:
        raise ValueError('camera rays are parallel or below min_ray_angle_degrees')
    count = len(views)
    center = tuple(math.fsum(o[i] for o in origins)/count for i in range(3))
    offsets = [tuple(x-y for x, y in zip(o, center)) for o in origins]
    along = [_dot3(d, o) for d, o in zip(directions, offsets)]
    matrix = [[math.fsum((i == j)-d[i]*d[j] for d in directions)/count
               for j in range(3)] for i in range(3)]
    rhs = [math.fsum(o[i]-d[i]*t for o, d, t in zip(offsets, directions, along))/count
           for i in range(3)]
    solved = tuple(c+x for c, x in zip(center, _solve3(matrix, rhs)))
    point = tuple(_vector(solved, 'triangulated point'))
    errors = [math.dist(pixel, project_to_image(view['camera'], point,
                                               image_size=view['image_size'], scene=view.get('scene')))
              for view, pixel in zip(frames, pixels)]
    maximum = max(errors)
    if maximum > limit:
        raise ValueError(f'triangulated point reprojection error {maximum:.9g} pixels '
                         f'exceeds max_reprojection_error {limit:.9g}')
    distances = [math.hypot(*_cross3(tuple(x-y for x, y in zip(point, origin)), direction))
                 for origin, direction in zip(origins, directions)]
    return {'point': point, 'reprojection_errors': errors, 'max_reprojection_error': maximum,
            'ray_distances': distances, 'ray_angle_degrees': angle,
            'quantization_error': math.dist(point, solved)}
