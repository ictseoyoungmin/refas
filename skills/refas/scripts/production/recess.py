"""Create or revise blind recesses and seated insert groups in a static solid.

The retained Exact Boolean/cutter is editable native construction geometry.
Depth is measured from the host with this feature alone disabled. Floor and
wall bounds concern the documented samples, not global minimum thickness.
"""
from __future__ import annotations

import json
import math

from surface_mount import _frame, _mesh_object, _number, _surface

_SEATS = 'refas_seat_group'


def _pair(value, label):
    try:
        values = tuple(value)
    except TypeError as exc:
        raise ValueError(label + " must have two finite coordinates") from exc
    if len(values) != 2:
        raise ValueError(label + " must have two finite coordinates")
    return tuple(_number(v, label) for v in values)


def _cross(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _outline(values):
    try:
        points = [_pair(v, "outline point") for v in values]
    except TypeError as exc:
        raise ValueError("outline must contain a convex 2D polygon") from exc
    if len(points) < 3 or len(points) > 256:
        raise ValueError("outline requires 3 to 256 distinct convex vertices")
    size = max(max(p[i] for p in points) - min(p[i] for p in points) for i in range(2))
    if not math.isfinite(size) or size == 0:
        raise ValueError("outline must have finite area")
    epsilon = size * size * 1e-10
    area = sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(points, points[1:] + points[:1]))
    if not math.isfinite(area) or abs(area) <= epsilon:
        raise ValueError("outline must have finite nonzero area")
    if area < 0:
        points.reverse()
    edges = list(zip(points, points[1:] + points[:1]))
    # All other vertices must be strictly on the inner side of every edge.
    # This rejects crossed/star orderings as well as concavity and duplicates.
    for i, (a, b) in enumerate(edges):
        if any(_cross(a, b, p) <= epsilon for j, p in enumerate(points)
               if j not in (i, (i + 1) % len(points))):
            raise ValueError("outline must be simple and strictly convex, without repeated or collinear vertices")
        if _cross(a, b, (0, 0)) <= epsilon:
            raise ValueError("outline must enclose the selected frame origin")
    return points, edges, epsilon


def _closed(host):
    import bpy
    import bmesh
    evaluated = host.evaluated_get(bpy.context.evaluated_depsgraph_get())
    if not evaluated.is_evaluated:
        raise ValueError("host must be enabled in the current view layer")
    mesh = evaluated.to_mesh()
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        if (not bm.faces or any(not edge.is_manifold or not edge.is_contiguous for edge in bm.edges)
                or any(not vertex.is_manifold for vertex in bm.verts)):
            raise ValueError("recess host must be a consistently wound closed solid mesh")
    finally:
        bm.free()
        evaluated.to_mesh_clear()


def _exit_surface(host, normal):
    """First back-facing crossing, without stepping across a thin solid/void.

    Selection/numeric bounds remain owned by surface_mount. This directional
    triangle subset is needed because advancing a BVH ray past its entry hit
    by any fixed epsilon can silently skip an arbitrarily thin first shell.
    """
    import bpy
    from mathutils.bvhtree import BVHTree
    evaluated = host.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    try:
        mesh.calc_loop_triangles()
        linear = evaluated.matrix_world.to_3x3()
        vertices = [linear @ vertex.co for vertex in mesh.vertices]
        reflected = linear.determinant() < 0
        triangles = [tuple(reversed(t.vertices)) if reflected else tuple(t.vertices)
                     for t in mesh.loop_triangles]
        triangles = [t for t in triangles if
                     (vertices[t[1]] - vertices[t[0]]).cross(vertices[t[2]] - vertices[t[0]]).dot(normal) < 0]
        if not triangles:
            raise ValueError("host has no opposite-facing exit for the selected recess")
        return BVHTree.FromPolygons(vertices, triangles, all_triangles=True)
    finally:
        evaluated.to_mesh_clear()


def _feature(host, name, *, last=True):
    import bpy
    _mesh_object(host, "host")
    if (host.parent is not None or host.constraints or host.animation_data is not None
            or host.data.animation_data is not None or not host.is_editable
            or host.data.shape_keys is not None or host.rigid_body is not None):
        raise ValueError("recess host must be static and unparented, without constraints or shape keys")
    allowed = {'BOOLEAN', 'BEVEL', 'SOLIDIFY', 'SUBSURF', 'TRIANGULATE', 'WEIGHTED_NORMAL'}
    if any(m.type not in allowed or m.show_viewport != m.show_render for m in host.modifiers):
        raise ValueError("host has an unsupported or viewport/render-mismatched modifier")
    if (not isinstance(name, str) or not name.strip() or '\x00' in name
            or len(name.encode('utf-8')) > 63):
        raise ValueError("feature name must contain 1 to 63 UTF-8 bytes")
    modifier = host.modifiers.get(name)
    if modifier is None:
        if any(o.get('refas_recess_host') == host.name and o.get('refas_recess_feature') == name
               for o in bpy.data.objects):
            raise ValueError("an orphaned cutter already records this feature; restore its modifier first")
        return None, None
    cutter = getattr(modifier, 'object', None)
    if ((last and modifier != host.modifiers[-1]) or modifier.type != 'BOOLEAN'
            or modifier.operation != 'DIFFERENCE' or modifier.solver != 'EXACT'
            or modifier.operand_type != 'OBJECT' or not modifier.show_viewport
            or cutter is None or cutter.type != 'MESH'
            or cutter.get('refas_recess_version') != 1
            or cutter.get('refas_recess_host') != host.name
            or cutter.get('refas_recess_feature') != name
            or cutter.get('refas_role') != 'construction' or not cutter.hide_render):
        raise ValueError("existing feature must be this host's enabled, last managed Exact Difference Boolean")
    _mesh_object(cutter, "cutter")
    if (cutter.parent is not None or cutter.constraints or cutter.modifiers or cutter.animation_data is not None
            or cutter.data.animation_data is not None or cutter.rigid_body is not None or not cutter.is_editable
            or cutter.data.shape_keys is not None or cutter.data.users != 1):
        raise ValueError("managed cutter must be unmodified and unshared before revision")
    if last and _SEATS in cutter:
        raise ValueError('revise grouped seats together using seat_inserts')
    # Object.users excludes Boolean references. Check actual ID consumers,
    # including a second Boolean on the same host, rather than counting links.
    pending, visited = [cutter], set()
    while pending:
        source = pending.pop()
        if source in visited:
            continue
        visited.add(source)
        for user in bpy.data.user_map(subset={source})[source]:
            if isinstance(user, bpy.types.Collection):
                pending.append(user)
            elif user != bpy.context.scene and not (source == cutter and user == host):
                raise ValueError("managed cutter or its collection has another consumer")
    if any(m != modifier and m.type == 'BOOLEAN' and m.object == cutter for m in host.modifiers):
        raise ValueError("managed cutter has another consumer; duplicate the feature before revision")
    if (cutter.delta_location.length != 0 or any(cutter.delta_rotation_euler)
            or tuple(cutter.delta_rotation_quaternion) != (1., 0., 0., 0.)
            or tuple(cutter.delta_scale) != (1., 1., 1.)):
        raise ValueError("apply cutter delta transforms before revision")
    if not cutter.evaluated_get(bpy.context.evaluated_depsgraph_get()).is_evaluated:
        raise ValueError("managed cutter must remain enabled in the current view layer")
    return modifier, cutter


def cut_recess(host, name, *, ray_origin, ray_direction, tangent, outline,
               depth, min_floor, min_wall, max_distance, floor_samples=()):
    """Create/revise an actual blind recess; retain the same cutter and Boolean.

    All distances use world Blender units. ``outline`` is a simple, strictly
    convex 2D polygon enclosing (0,0), in the selected tangent/bitangent frame.
    ``depth`` is absolute from the base hit, with only this feature disabled.
    The managed Boolean must remain last; other modifiers are never reordered.

    Base floor columns sample the origin, vertex centroid, vertices and edge
    midpoints, plus 90%-radius interior copies and optional ``floor_samples``.
    Additional samples must lie strictly inside the outline. Each column must
    have enough solid in its FIRST entry-to-exit interval. Side wall thickness
    is sampled at each edge midpoint at quarter, half and three-quarter depth.
    Actual Boolean floors are checked at the interior samples and side walls
    at those three depths. These finite samples do not certify global wall
    thickness, intersections, arbitrary curved grooves or cloth pocket design.

    Invalid or infeasible input leaves the prior mesh, cutter and modifier
    intact. Static local modifiers and prior Booleans are supported; parented,
    constrained, animated or shape-key hosts/cutters are not. Host changes
    invalidate old surface bindings. Re-run with the same name to revise.
    """
    import bpy
    bpy.context.view_layer.update()
    return _cut(host, name, _feature(host, name), None, ray_origin=ray_origin,
                ray_direction=ray_direction, tangent=tangent, outline=outline,
                depth=depth, min_floor=min_floor, min_wall=min_wall,
                max_distance=max_distance, floor_samples=floor_samples)


def _cut(host, name, feature, checks, *, ray_origin, ray_direction, tangent, outline,
         depth, min_floor, min_wall, max_distance, floor_samples=()):
    import bpy
    from mathutils import Matrix, Vector
    modifier, cutter = feature
    points, edges, area_epsilon = _outline(outline)
    depth, min_floor, min_wall, distance = (_number(v, label) for v, label in
        ((depth, 'depth'), (min_floor, 'min_floor'), (min_wall, 'min_wall'), (max_distance, 'max_distance')))
    if min(depth, min_floor, min_wall, distance) <= 0:
        raise ValueError("depth, min_floor, min_wall and max_distance must be positive")
    centroid = tuple(math.fsum(p[i] for p in points) / len(points) for i in range(2))
    mids = [tuple((a[i] + b[i]) / 2 for i in range(2)) for a, b in edges]
    inner = [(0., 0.), centroid] + [tuple(.9 * p[i] + .1 * centroid[i] for i in range(2))
                                   for p in points + mids]
    try:
        supplied_samples = [_pair(point, "floor sample") for point in floor_samples]
    except TypeError as exc:
        raise ValueError("floor_samples must contain 2D interior points") from exc
    for point in supplied_samples:
        if any(_cross(a, b, point) <= area_epsilon for a, b in edges):
            raise ValueError("additional floor samples must lie strictly inside outline")
        inner.append(point)
    inner = list(dict.fromkeys(inner))
    columns = list(dict.fromkeys(inner + points + mids))
    flags = (modifier.show_viewport, modifier.show_render) if modifier else None
    try:
        if modifier:
            modifier.show_viewport = modifier.show_render = False
        bpy.context.view_layer.update()
        _closed(host)
        base = _surface(host)
        frame = _frame(base, ray_origin, ray_direction, tangent, distance)
        exit_tree = _exit_surface(host, Vector(frame['normal']))
    finally:
        if modifier:
            modifier.show_viewport, modifier.show_render = flags
        bpy.context.view_layer.update()
    tree, offset, _, precision = base
    precision = max(precision, frame['tolerance'],
                    max(2 * distance, depth, *(abs(v) for p in points for v in p)) * 2 ** -20)
    tolerance = 8 * precision
    if min(depth, min_floor, min_wall) <= 4 * tolerance:
        raise ValueError("feature dimensions are below numerical precision; use a shorter ray or recenter the host")
    anchor = Vector(frame['position']) - offset
    u, v, normal = (Vector(frame[key]) for key in ('tangent', 'bitangent', 'normal'))

    def position(point, height=0):
        return anchor + u * point[0] + v * point[1] + normal * height

    def cast(bvh, origin, direction, length):
        hit, outward, _, _ = bvh.ray_cast(origin, direction, length)
        if hit is None or outward is None:
            raise ValueError("sample has no contiguous solid support within max_distance")
        if not all(math.isfinite(x) for vector in (hit, outward) for x in vector):
            raise ValueError("surface sample exceeds Blender's numeric range")
        return hit, outward

    entry_heights, floors = [], []
    for point in columns:
        entry, outward = cast(tree, position(point, distance), -normal, 2 * distance)
        if outward.dot(normal) < .5:
            raise ValueError("recess outline does not enter a compatible front surface")
        top = (entry - position(point)).dot(normal)
        if point == (0., 0.) and abs(top) > tolerance:
            raise ValueError("recess projection selected a different surface layer")
        exit_point, exit_normal = cast(exit_tree, position(point, distance), -normal, 2 * distance)
        if exit_normal.dot(normal) > -.5:
            raise ValueError("first solid interval has no compatible exit surface")
        bottom = (exit_point - position(point)).dot(normal)
        remaining = -depth - bottom
        if top - bottom <= tolerance or top + depth <= tolerance or remaining < min_floor + tolerance:
            raise ValueError("requested depth would breach the first solid floor interval")
        entry_heights.append(top)
        floors.append(remaining)
    walls = []
    wall_probes = []
    # An almost tangent wall probe can span most of a shell. Keep the
    # selection ray short, but trace to the actual first material exit.
    reach = 2 * distance
    if checks is not None:
        evaluated = host.evaluated_get(bpy.context.evaluated_depsgraph_get())
        reach = max(reach, 2 * max((evaluated.matrix_world @ Vector(corner)
                                    - anchor - offset).length for corner in evaluated.bound_box))
    for (a, b), midpoint in zip(edges, mids):
        outward = (u * (b[1] - a[1]) - v * (b[0] - a[0])).normalized()
        for fraction in (.25, .5, .75):
            boundary = position(midpoint, -depth * fraction)
            wall_exit, wall_normal = cast(tree, boundary, outward, reach)
            remaining = (wall_exit - boundary).dot(outward)
            # A curved shell can exit at a shallow angle far beyond the land.
            # The insert operation also verifies the final solid and every
            # sampled material interval after all neighboring cuts.
            if (wall_normal.dot(outward) < (.5 if checks is None else 1e-4)
                    or remaining < min_wall + tolerance):
                raise ValueError("requested outline would breach a sampled side wall")
            walls.append(remaining)
            wall_probes.append((midpoint, fraction, outward))
    cap = max(entry_heights) + max(depth * .1, 4 * tolerance)
    count = len(points)
    vertices = [(x, y, z) for z in (-depth, cap) for x, y in points]
    faces = [tuple(reversed(range(count))), tuple(range(count, 2 * count))]
    faces += [(i, (i + 1) % count, (i + 1) % count + count, i + count) for i in range(count)]
    candidate_mesh = bpy.data.meshes.new(name + ' CutterMesh')
    old_mesh = cutter.data if cutter else None
    old_matrix = cutter.matrix_world.copy() if cutter else None
    created_modifier = created_cutter = changed_cutter = False
    try:
        candidate_mesh.from_pydata(vertices, [], faces)
        candidate_mesh.update()
        matrix = Matrix((u, v, normal)).transposed().to_4x4()
        matrix.translation = anchor + offset
        # Validate actual float realization before changing a scene object.
        for vertex, (x, y, z) in zip(candidate_mesh.vertices, vertices):
            realized = matrix @ vertex.co - offset
            error = (realized - position((x, y), z)).length
            if not all(math.isfinite(x) for x in realized) or not math.isfinite(error) or error > precision:
                raise ValueError("cutter coordinates lose precision; recenter the host or outline")
        if cutter is None:
            cutter = bpy.data.objects.new(name + ' Cutter', candidate_mesh)
            created_cutter = True
            bpy.context.collection.objects.link(cutter)
            cutter['refas_role'] = 'construction'
            cutter['refas_recess_version'] = 1
            cutter['refas_recess_host'] = host.name
            cutter['refas_recess_feature'] = name
            cutter.hide_render = True
            cutter.display_type = 'WIRE'
            modifier = host.modifiers.new(name, 'BOOLEAN')
            created_modifier = True
            modifier.operation = 'DIFFERENCE'
            modifier.solver = 'EXACT'
            modifier.operand_type = 'OBJECT'
            modifier.object = cutter
        else:
            changed_cutter = True
            cutter.data = candidate_mesh
        cutter.matrix_world = matrix
        bpy.context.view_layer.update()
        _closed(host)
        result_tree, result_offset, _, result_precision = _surface(host)
        if result_precision > precision:
            raise ValueError("Boolean output exceeds the prepared numeric precision")
        measured_depths = []
        for point in inner:
            top = position(point, cap + tolerance) + offset - result_offset
            hit, outward = cast(result_tree, top, -normal, 2 * distance)
            expected = position(point, -depth) + offset - result_offset
            if (hit - expected).length > tolerance or outward.dot(normal) < .99:
                raise ValueError("Boolean did not produce the requested sampled cavity floor")
            measured_depths.append((anchor + offset - result_offset - hit).dot(normal))
        for midpoint, fraction, outward in wall_probes:
            origin = position(centroid, -depth * fraction) + offset - result_offset
            expected = position(midpoint, -depth * fraction) + offset - result_offset
            direction = (expected - origin).normalized()
            hit, hit_normal = cast(result_tree, origin, direction, (expected - origin).length + tolerance)
            if (hit - expected).length > tolerance or hit_normal.dot(outward) > -.99:
                raise ValueError("Boolean did not produce the requested sampled cavity wall")
    except BaseException:
        if created_modifier:
            host.modifiers.remove(modifier)
        if created_cutter:
            bpy.data.objects.remove(cutter, do_unlink=True)
        elif changed_cutter:
            cutter.data = old_mesh
            cutter.matrix_world = old_matrix
        if candidate_mesh.users == 0:
            bpy.data.meshes.remove(candidate_mesh)
        bpy.context.view_layer.update()
        raise
    if checks is not None:
        def check_finished(surface):
            tree, origin, _, _ = surface
            # Cast from within the pocket to its actual walls/floor, then
            # through the material. Later cuts can shorten either interval.
            def interval(point, axis, length):
                start = point + offset - origin
                hit, n = cast(tree, start - axis * (2*tolerance), axis, 4*tolerance)
                if (hit-start).length > tolerance or n.dot(axis) > -.99:
                    raise ValueError('another cut changed the seat boundary')
                exit_point, exit_normal = cast(tree, start + axis*tolerance, axis, reach)
                remaining = (exit_point-start).dot(axis)
                if exit_normal.dot(axis) < 1e-4 or remaining < length+tolerance:
                    raise ValueError('insufficient material behind the finished seat')
                return remaining
            backing = min(interval(position(p, -depth), -normal, min_floor) for p in inner)
            sides = min(interval(position(p, -depth*f), axis, min_wall)
                        for p, f, axis in wall_probes)
            return min(backing, min(floors)), sides
        checks.append(check_finished)
    elif old_mesh is not None and old_mesh.users == 0:
        bpy.data.meshes.remove(old_mesh)
    return {"host": host.name, "feature": name, "cutter": cutter.name,
            "modifier": modifier.name, "updated": old_mesh is not None, "frame": frame,
            "depthRange": [min(measured_depths), max(measured_depths)],
            "minSampledFloor": min(floors), "minSampledWall": min(walls),
            "floorSamples": len(inner), "wallSamples": len(wall_probes), "tolerance": tolerance,
            "scope": "blind prismatic recess; explicit and deterministic samples; no global minimum-wall or collision certificate"}


def _channels(obj):
    return {k: tuple(getattr(obj, k)) for k in
            ('location', 'rotation_euler', 'rotation_quaternion', 'rotation_axis_angle', 'scale')}


def _check_bearing(part, points, placement, floor, normal, clearance, max_gap, tolerance):
    """A declared footprint must actually exist on the evaluated insert."""
    from mathutils import Vector
    tree, origin, _, _ = _surface(part)
    samples = [Vector(p) for p in points]
    samples.append(sum(samples, Vector()) / len(samples))
    gaps = []
    for point in samples:
        expected = part.matrix_world @ point
        height = (expected - floor).dot(normal)
        start = expected - origin - normal * (height + 2*tolerance)
        hit, n, _, _ = tree.ray_cast(start, normal, max_gap + 4*tolerance)
        if (hit is None or n.dot(normal) > -.99
                or (hit + origin - expected).length > tolerance):
            raise ValueError('contact sample misses the actual insert bearing face')
        gap = (hit + origin - floor).dot(normal)
        if not clearance <= gap <= max_gap:
            raise ValueError('actual bearing gap exceeds seat limits')
        gaps.append(gap)
    placement.update(minGap=min(gaps), maxGap=max(gaps))


def seat_inserts(host, *, seats, max_travel, meters_per_unit, neighbors=(), tolerance_m=1e-6):
    """Cut blind seats and refit their rigid groups in a single native edit.

    seats maps ordered feature names to cut_recess arguments plus part,
    contact_points, clearance, max_gap and optional companions. Use a static
    closed insert whose local XY bearing samples and centroid lie on its
    underside. Local +Z faces out. Distances use world units except for
    part-local points and the metric audit tolerance. max_travel bounds motion
    of each hardware cage vertex. Explicit neighbors are stationary obstacles.

    Supply either new names or the same ordered terminal stack of managed
    recesses. Repeat after changing a host cage. On failure restore the
    pre-call hardware and cuts, leaving any previous host edits intact.
    Checks cover the current evaluated pose and finite material samples only.
    """
    import bpy
    from collections.abc import Mapping
    from mathutils import Vector
    from mesh_intersection import audit_intersections
    from surface_mount import _independent_host, _part_scale, _vector, place_on_surface

    bpy.context.view_layer.update()
    travel = _number(max_travel, 'max_travel')
    if travel <= 0 or not isinstance(seats, Mapping) or not seats:
        raise ValueError('provide named seats and a positive max_travel')
    features = {name: _feature(host, name, last=False) for name in seats}
    if not host.visible_get() or host.hide_render or host.get('refas_role', 'asset') != 'asset':
        raise ValueError('seat host must be a visible asset')
    existing = [mod for mod, _ in features.values() if mod is not None]
    # Names record the complete transaction. A valid suffix alone could
    # otherwise move the last cutter into a preceding seat's protected wall.
    signature = json.dumps(list(seats), ensure_ascii=False)
    grouped = [m for m in host.modifiers if m.type == 'BOOLEAN' and m.object
               and _SEATS in m.object]
    if existing != grouped or (existing and (
            any(m.object.get(_SEATS) != signature for m in existing)
            or len(existing) != len(seats) or existing != list(host.modifiers)[-len(seats):])):
        raise ValueError('revise the complete ordered terminal seat stack or add new seats')
    members, plans = {}, []
    keys = {'part', 'companions', 'contact_points', 'clearance', 'max_gap'}
    required = {'ray_origin', 'ray_direction', 'tangent', 'outline', 'depth',
                'min_floor', 'min_wall', 'max_distance'}
    for name, spec in seats.items():
        if (not isinstance(spec, Mapping) or not (required | (keys-{'companions'})) <= spec.keys()
                or spec.keys() - required - keys - {'floor_samples'}):
            raise ValueError('supply recess dimensions, part, contact_points and axial gap bounds')
        part = spec['part']
        try:
            group = (part, *spec.get('companions', ()))
            points = [_vector(p, 'contact point') for p in spec['contact_points']]
        except TypeError as exc:
            raise ValueError('supply sequences for companions and contact_points') from exc
        for obj in group:
            if (not isinstance(obj, bpy.types.Object) or obj == host or obj in members
                    or obj.type != 'MESH' or obj.data.animation_data or not obj.is_editable
                    or obj.children or not obj.visible_get() or obj.hide_render
                    or obj.get('refas_role', 'asset') != 'asset'
                    or any(m.show_render != m.show_viewport for m in obj.modifiers)):
                raise ValueError('each group requires distinct visible static hardware meshes')
            scales = _part_scale(obj)
            if obj is part:
                bearing_scale = scales
            _independent_host(host, obj)
            members[obj] = obj.matrix_world.copy()
        cut = {k: v for k, v in spec.items() if k not in keys}
        if len(points) < 3:
            raise ValueError('at least three bearing points are required')
        # Project the exact same scaled, centered footprint used by rigid
        # placement into the seat frame. Check material under each contact.
        center = tuple(math.fsum(p[i] for p in points)/len(points) for i in range(2))
        offsets = [tuple((p[i]-center[i])*bearing_scale[i] for i in range(2)) for p in points]
        try:
            cut['floor_samples'] = (*cut.get('floor_samples', ()), *offsets)
        except TypeError as exc:
            raise ValueError('floor_samples must be a sequence of XY points') from exc
        plans.append((name, group, points, cut, spec['clearance'], spec['max_gap']))
    try:
        neighbors = tuple(neighbors)
    except TypeError as exc:
        raise ValueError('neighbors must be a sequence of obstacle meshes') from exc
    for obj in neighbors:
        if not isinstance(obj, bpy.types.Object):
            raise ValueError('neighbors must be obstacle meshes')
        _mesh_object(obj, 'neighbor')
        if obj in members or obj == host or not obj.visible_get():
            raise ValueError('neighbors must be distinct enabled obstacles')
        _independent_host(obj, host)
        for member in members:
            _independent_host(obj, member)

    saved = {obj: _channels(obj) for obj in members}
    old = {}
    for mod, cutter in features.values():
        if cutter is not None:
            if cutter.material_slots:
                raise ValueError('use unmodified construction cutters without material slots')
            saved[cutter] = _channels(cutter)
            old[cutter] = cutter.data
    created, checks, reports = [], [], {}
    previous_active = host.modifiers.active
    try:
        # Reconstruct the prefix in order, never ray-cast into stale holes.
        for mod in existing:
            mod.show_viewport = mod.show_render = False
        for name, group, points, cut, clearance, max_gap in plans:
            mod, cutter = features[name]
            if mod is not None:
                mod.show_viewport = mod.show_render = True
            result = _cut(host, name, (mod, cutter), checks, **cut)
            if mod is None:
                created.append((host.modifiers[name], host.modifiers[name].object))
                host.modifiers[name].object[_SEATS] = signature
                # Linking into the active collection can add an operand to
                # an unrelated collection Boolean. Reject shared use now.
                _feature(host, name, last=False)
            reports[name] = result
        finished = _surface(host)
        for result, check in zip(reports.values(), checks):
            result['minSampledFloor'], result['minSampledWall'] = check(finished)
        for name, group, points, cut, clearance, max_gap in plans:
            part = group[0]
            seat = reports[name]
            frame, depth = seat['frame'], cut['depth']
            normal = Vector(frame['normal'])
            floor = Vector(frame['position']) - normal * depth
            placement = place_on_surface(
                part, host, ray_origin=floor + normal*(depth*.5), ray_direction=-normal,
                tangent=frame['tangent'], contact_points=points, clearance=clearance,
                max_gap=max_gap, max_distance=depth)
            if (Vector(placement['frame']['position'])-floor).length > seat['tolerance']:
                raise ValueError('the seat floor no longer matches the requested depth')
            _check_bearing(part, points, placement, floor, normal, clearance, max_gap, seat['tolerance'])
            insertion = depth - placement['maxGap']
            if insertion <= seat['tolerance']:
                raise ValueError('the bearing must enter the seat below its original anchor')
            placement['minInsertion'] = insertion
            delta = part.matrix_world @ members[part].inverted()
            for obj in group[1:]:
                obj.matrix_world = delta @ members[obj]
            bpy.context.view_layer.update()
            for obj in group:
                target = delta @ members[obj]
                if any(abs(a-b) > 1e-5 for row, desired in zip(obj.matrix_world, target)
                       for a, b in zip(row, desired)):
                    raise ValueError('cannot preserve the rigid group transform')
                if any((obj.matrix_world @ v.co - members[obj] @ v.co).length > travel
                       for v in obj.data.vertices):
                    raise ValueError('hardware move exceeds max_travel')
            seat.update(placement=placement, companions=[o.name for o in group[1:]])
        scope = [host, *members]
        audit = audit_intersections([*scope, *neighbors], focus_objects=[obj.name for obj in scope],
                                    meters_per_unit=meters_per_unit, tolerance_m=tolerance_m)
        if audit['status'] != 'clear':
            raise ValueError('seated assembly interference check ' + audit['status']
                             + ': ' + str(audit['warnings'][:1] or
                                          [(p['objectA'], p['objectB']) for p in audit['pairs'][:3]]))
    except BaseException:
        for mod, cutter in reversed(created):
            data = cutter.data
            host.modifiers.remove(mod)
            bpy.data.objects.remove(cutter, do_unlink=True)
            if not data.users:
                bpy.data.meshes.remove(data)
        for cutter, mesh in old.items():
            data = cutter.data
            if data != mesh:
                cutter.data = mesh
                if not data.users:
                    bpy.data.meshes.remove(data)
        for mod in existing:
            mod.show_viewport = mod.show_render = True
        if previous_active is not None:
            host.modifiers.active = previous_active
        for obj, channels in saved.items():
            for key, value in channels.items():
                setattr(obj, key, value)
        bpy.context.view_layer.update()
        raise
    for cutter, mesh in old.items():
        if not mesh.users:
            previous_name = mesh.name
            bpy.data.meshes.remove(mesh)
            cutter.data.name = previous_name
    return {'seats': reports, 'intersections': audit}
