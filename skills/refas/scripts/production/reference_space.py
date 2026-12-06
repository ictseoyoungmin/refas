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


def mesh_topology_sha256(mesh):
    """Hash ordered mesh connectivity, excluding all vertex coordinates.

    This is a binding fingerprint, not a geometry or identity certificate.
    Callers must separately check the named group's unique vertex and permit
    only evaluation paths whose vertex correspondence is known.  Reordering,
    adding or deleting connectivity changes the fingerprint.  No ``bpy``
    import is needed, which also allows independent small test meshes.
    """
    import hashlib
    import json
    count = len(mesh.vertices)
    if count < 0:
        raise ValueError('invalid mesh vertex count')
    def indices(elements, minimum, maximum=None):
        result = []
        for element in elements:
            row = list(element.vertices)
            if (len(row) < minimum or (maximum is not None and len(row) > maximum)
                    or any(type(index) is not int or not 0 <= index < count for index in row)):
                raise ValueError('mesh connectivity contains invalid vertex indices')
            result.append(row)
        return result
    payload = {'vertexCount': count, 'edges': indices(mesh.edges, 2, 2),
               'polygons': indices(mesh.polygons, 3)}
    digest = hashlib.sha256()
    encoder = json.JSONEncoder(sort_keys=True, separators=(',', ':'), allow_nan=False)
    for chunk in encoder.iterencode(payload):
        digest.update(chunk.encode('utf-8'))
    return digest.hexdigest()


def setup_review_camera(camera, view, plan, scene):
    """Configure a caller-created diagnostic camera from a validated v3 view.

    ``plan`` is produced by ``production.review.capture_plan``.  Its
    ``fullImageSize`` always owns the full raster; ``border`` only selects
    output pixels and does not fit or move the camera.  To evaluate points in
    the canonical full frame, pass its image size, pixelAspect=[1,1] and
    border=None.  This function changes only the explicitly supplied review
    scene and camera; never call it on a user's authored camera for inspection.

    V3 orthographic scale is the vertical world span.  Sensor-fit VERTICAL
    preserves that meaning for rectangular frames.  Authored perspective
    roll, sensor fit and shift are retained.
    """
    import bpy
    from mathutils import Quaternion, Vector
    if not isinstance(scene, bpy.types.Scene):
        raise ValueError('review scene must be a Blender Scene')
    if (not isinstance(camera, bpy.types.Object) or camera.type != 'CAMERA'
            or scene.objects.get(camera.name) != camera):
        raise ValueError('review camera must be linked to the supplied scene')
    if camera.parent is not None or camera.constraints or camera.animation_data is not None:
        raise ValueError('review camera must be an unparented diagnostic object without animation or constraints')
    specification = view['camera']
    projection = specification.get('projection')
    if projection not in {'perspective', 'orthographic'}:
        raise ValueError('review camera supports only perspective or orthographic projection')
    dimensions = _image_size(plan['fullImageSize'])
    if any(not 4 <= value <= 65536 for value in dimensions):
        raise ValueError('review raster dimensions exceed Blender resolution limits')
    aspect = _coordinates(plan['pixelAspect'], 2, 'pixelAspect')
    if any(not 1 <= value <= 200 for value in aspect):
        raise ValueError('pixelAspect must fit Blender values 1..200')
    position = _vector(specification['position'], 'camera.position')
    quaternion = _coordinates(specification['rotationQuaternionWXYZ'], 4, 'camera.rotationQuaternionWXYZ')
    if math.hypot(*quaternion) < 1e-12:
        raise ValueError('camera rotation quaternion must be nonzero')
    shift = _coordinates(specification['shift'], 2, 'camera.shift')
    clip = _coordinates(specification['clip'], 2, 'camera.clip')
    # Inspect RNA hard bounds before mutating the diagnostic scene: Blender
    # otherwise silently clamps some optical values to its supported interval.
    optical = {'shift_x': shift[0], 'shift_y': shift[1], 'clip_start': clip[0], 'clip_end': clip[1]}
    if projection == 'perspective':
        optical.update(lens=specification['lensMm'], sensor_width=specification['sensorWidthMm'],
                       sensor_height=specification['sensorHeightMm'])
        fit = specification['sensorFit']
        if fit not in {'HORIZONTAL', 'VERTICAL'}:
            raise ValueError('review perspective sensorFit must be explicit')
    else:
        optical['ortho_scale'] = specification['orthoScale']
        fit = 'VERTICAL'
    for key, value in optical.items():
        prop = camera.data.bl_rna.properties[key]
        if (isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value)
                or not prop.hard_min <= value <= prop.hard_max):
            raise ValueError('camera.' + key + ' exceeds the current Blender supported range')
    if not 0 < clip[0] < clip[1]:
        raise ValueError('camera clipping range is invalid')
    border = plan.get('border')
    if border is not None:
        border = _coordinates(border, 4, 'render border')
        if not 0 <= border[0] < border[2] <= 1 or not 0 <= border[1] < border[3] <= 1:
            raise ValueError('review render border is invalid')
    camera.location = position
    camera.rotation_mode = 'QUATERNION'
    camera.rotation_quaternion = Quaternion(quaternion).normalized()
    camera.scale = Vector((1, 1, 1))
    camera.data.type = 'PERSP' if projection == 'perspective' else 'ORTHO'
    camera.data.sensor_fit = fit
    for key, value in optical.items():
        setattr(camera.data, key, value)
    scene.camera = camera
    render = scene.render
    render.resolution_x, render.resolution_y = dimensions
    render.resolution_percentage = 100
    render.pixel_aspect_x, render.pixel_aspect_y = aspect
    render.use_multiview = False
    render.use_border = border is not None
    render.use_crop_to_border = border is not None
    if border is not None:
        render.border_min_x, render.border_min_y, render.border_max_x, render.border_max_y = border
    scene.view_layers[0].update()
    # The caller uses the actual projection and world transform as capture
    # metadata, checking raster/canonical equivalence before any rendering.
    graph = scene.view_layers[0].depsgraph
    evaluated = camera.evaluated_get(graph)
    matrix = evaluated.calc_matrix_camera(graph, x=dimensions[0], y=dimensions[1],
                                         scale_x=render.pixel_aspect_x, scale_y=render.pixel_aspect_y)
    return {'matrixWorld': [list(row) for row in evaluated.matrix_world],
            'projectionMatrix': [list(row) for row in matrix],
            'imageSize': list(dimensions),
            'pixelAspect': [render.pixel_aspect_x, render.pixel_aspect_y],
            'border': [render.border_min_x, render.border_min_y, render.border_max_x, render.border_max_y]
                      if border is not None else None}


def snapshot_review_camera(camera, *, image_size, scene=None):
    """Read an authored camera into a v3 camera snapshot without changing it.

    Supply a square-pixel canonical full frame.  A camera interpreted from a
    source remains an authored estimate; this operation does not calibrate it.
    Automatic sensor fit is resolved for this frame.  An orthographic camera
    is converted to vertical-span/vertical-fit semantics with its shift
    adjusted so the projected image remains the same.
    """
    import bpy
    scene = bpy.context.scene if scene is None else scene
    kind, size, world, _, _ = _camera(camera, image_size, scene)
    if not math.isclose(scene.render.pixel_aspect_x, scene.render.pixel_aspect_y, rel_tol=1e-7):
        raise ValueError('snapshot a square-pixel canonical frame, not a reduced sampling raster')
    rotation = world.to_quaternion().normalized()
    if (world.to_3x3().determinant() <= 0 or
            max(abs(world[i][j] - rotation.to_matrix()[i][j]) for i in range(3) for j in range(3)) > 1e-5):
        raise ValueError('a sheared or reflected camera cannot be represented by a v3 rigid camera snapshot')
    graph = (bpy.context.view_layer if scene == bpy.context.scene else scene.view_layers[0]).depsgraph
    data = camera.evaluated_get(graph).data
    fit = data.sensor_fit
    automatic_fit = fit == 'AUTO'
    if fit == 'AUTO':
        fit = 'HORIZONTAL' if size[0] >= size[1] else 'VERTICAL'
    result = {'projection': 'perspective' if kind == 'PERSP' else 'orthographic',
              'position': list(world.translation), 'rotationQuaternionWXYZ': list(rotation),
              'shift': [data.shift_x, data.shift_y], 'clip': [data.clip_start, data.clip_end]}
    if kind == 'PERSP':
        # Blender's AUTO uses sensor_width for its physical sensor size even
        # when the raster resolves the fit direction to VERTICAL.  Making the
        # fit explicit must carry that effective size into sensor_height.
        result.update(lensMm=data.lens, sensorWidthMm=data.sensor_width,
                      sensorHeightMm=data.sensor_width if automatic_fit and fit == 'VERTICAL' else data.sensor_height,
                      sensorFit=fit)
    else:
        factor = size[0] / size[1] if fit == 'HORIZONTAL' else 1.0
        result['orthoScale'] = data.ortho_scale / factor
        result['shift'] = [value * factor for value in result['shift']]
    return result
