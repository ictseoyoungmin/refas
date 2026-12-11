"""Construct axial passages, inspect radial and end gaps and bind rigid motion.

The author supplies the receiving bodies, supports and moving side. These
operations do not find missing supports or certify continuous clearance. Native
cutters, parents and animation channels remain usable after saving without this
module, a scene handler or a reconstruction pass.
"""
from __future__ import annotations

import math
from numbers import Integral

import mesh_form
from surface_mount import _number, _surface, _unit, _vector


_PASSAGE = 'refas_axial_passage'
_SEGMENTS = 'refas_axial_segments'
_KIND = 'refas_joint_kind'


def _objects(values, label):
    import bpy
    try:
        result = tuple(values)
    except TypeError as exc:
        raise ValueError(label + ' must contain explicitly selected objects') from exc
    if not result or any(not isinstance(obj, bpy.types.Object) for obj in result):
        raise ValueError(label + ' must contain at least one actual object')
    if len(set(result)) != len(result):
        raise ValueError(label + ' contains a repeated object')
    for obj in result:
        if (obj.name not in bpy.context.scene.objects or obj.name not in bpy.context.view_layer.objects
                or not obj.is_editable or obj.mode != 'OBJECT'
                or not obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).is_evaluated):
            raise ValueError(label + ' must be editable and enabled in this scene in Object Mode')
        if any(not math.isfinite(x) for row in obj.matrix_world for x in row):
            raise ValueError(label + ' has a nonfinite world frame')
    return result


def _frame(origin, axis):
    from mathutils import Matrix, Vector
    origin, axis = _vector(origin, 'origin'), _unit(axis, 'axis')
    # Choose a stable perpendicular; the axis is the only authored orientation.
    reference = Vector((1, 0, 0)) if abs(axis.x) < .8 else Vector((0, 1, 0))
    x = (reference - axis * reference.dot(axis)).normalized()
    y = axis.cross(x).normalized()
    matrix = Matrix((x, y, axis)).transposed().to_4x4()
    matrix.translation = origin
    return matrix


def _passage_samples(obj, frame, radius, span, material):
    """Check full projected extent and finite rays, not a global wall bound."""
    import bpy
    from mathutils import Vector
    origin, axis = frame.translation, frame.to_3x3().col[2]
    tree, offset, _, precision = _surface(obj)
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    try:
        stations = [(evaluated.matrix_world @ v.co - origin).dot(axis) for v in mesh.vertices]
    finally:
        evaluated.to_mesh_clear()
    if not stations or any(not math.isfinite(x) for x in stations):
        raise ValueError(obj.name + ' has no finite receiving extent')
    tolerance = max(precision * 4, max(abs(span[0]), abs(span[1]), radius) * 2**-20)
    if radius <= tolerance * 4:
        raise ValueError('bore radius is below native precision; recenter or enlarge the construction')
    if span[0] >= min(stations) - tolerance or span[1] <= max(stations) + tolerance:
        raise ValueError('span must extend beyond the complete receiving body: ' + obj.name)
    x, y = frame.to_3x3().col[0], frame.to_3x3().col[1]
    samples = [Vector((0, 0, 0))]
    samples += [radius * .9 * (x * math.cos(i * math.tau / 8) + y * math.sin(i * math.tau / 8))
                for i in range(8)]
    for sample in samples:
        hit, _, _, _ = tree.ray_cast(origin + sample + axis * span[0] - offset,
                                     axis, span[1] - span[0])
        if material and hit is None:
            raise ValueError('the declared bore samples miss receiving material: ' + obj.name)
        if not material and hit is not None:
            raise ValueError('finished geometry still blocks the axial passage: ' + obj.name)


def cut_axial_passage(name, *, receivers, origin, axis, radius, span, segments=64, before=None):
    """Cut every named closed solid along one explicit world-space axis.

    ``span=(near, far)`` is measured from ``origin`` along normalized ``axis``.
    Extend it beyond each receiver's complete evaluated axial extent. ``radius``
    is the polygonal bore's minimum inscribed radius in world Blender units;
    supply shaft radius plus the desired radial allowance. Every receiver gets
    its own co-moving construction cutter, inserted with ``boolean_form`` before
    trailing finishes, or before the supplied modifier name on every receiver.

    Return cutters in receiver order. Reusing the feature name revises these
    same owned cutters and modifiers, with unchanged segment count. Receiver
    cages/data stay intact; parameter revision replaces cutter coordinates only.
    Use rigid, undeformed receiver bodies at the intended authoring pose. Native
    parented motion is supported; direct receiver animation, constraints,
    shape keys and deformation modifiers are outside this operation.

    Closed-solid checks and nine axial rays per body observe this frame's
    finished passage. They do not certify every interior point, remaining wall
    thickness, bearing fit, support/load capacity or continuous motion. Failures
    restore every touched cutter/modifier, including earlier successful bodies.
    """
    import bpy
    from mathutils import Matrix
    bpy.context.view_layer.update()
    mesh_form._name(name)
    receivers = _objects(receivers, 'receivers')
    frame = _frame(origin, axis)
    radius = _number(radius, 'radius')
    try:
        span = tuple(_number(x, 'span') for x in span)
    except TypeError as exc:
        raise ValueError('span must contain ordered near/far distances') from exc
    if len(span) != 2 or span[0] >= span[1] or radius <= 0:
        raise ValueError('use a positive radius and two increasing span distances')
    if isinstance(segments, bool) or not isinstance(segments, Integral) or not 12 <= segments <= 256:
        raise ValueError('segments must be an integer from 12 to 256')
    if before is not None:
        mesh_form._name(before)
    segments = int(segments)
    circumradius, half = radius / math.cos(math.pi / segments), (span[1] - span[0]) / 2
    vertices = [(circumradius * math.cos(i * math.tau / segments),
                 circumradius * math.sin(i * math.tau / segments), z)
                for z in (-half, half) for i in range(segments)]
    faces = [tuple(reversed(range(segments))), tuple(range(segments, segments * 2))]
    faces += [(i, (i + 1) % segments, (i + 1) % segments + segments, i + segments)
              for i in range(segments)]
    cutter_frame = frame.copy()
    cutter_frame.translation += frame.to_3x3().col[2] * ((span[0] + span[1]) / 2)
    fields = ('operation', 'solver', 'operand_type', 'object', 'material_mode',
              'show_viewport', 'show_render')
    states = []
    allowed = {'BOOLEAN', 'BEVEL', 'SOLIDIFY', 'SUBSURF', 'TRIANGULATE', 'WEIGHTED_NORMAL'}
    for i, obj in enumerate(receivers):
        mesh_form._object(obj, 'receiver')
        if (obj.get('refas_role', 'asset') != 'asset' or obj.hide_render or obj.constraints
                or obj.animation_data is not None or obj.data.animation_data is not None
                or obj.data.shape_keys is not None or obj.rigid_body is not None
                or any(m.type not in allowed for m in obj.modifiers)):
            raise ValueError('use visible rigid receivers before deformation, constraints or direct animation')
        modifier = obj.modifiers.get(name)
        cutter = getattr(modifier, 'object', None)
        if modifier is not None:
            if (modifier.type != 'BOOLEAN' or modifier.operation != 'DIFFERENCE'
                    or modifier.solver != 'EXACT' or modifier.operand_type != 'OBJECT'
                    or not modifier.show_viewport or not modifier.show_render
                    or cutter is None or cutter.type != 'MESH'
                    or cutter.get(_PASSAGE) != 1 or cutter.get(_SEGMENTS) != segments
                    or cutter.get(mesh_form._OWNER) != obj or cutter.get(mesh_form._FEATURE) != name
                    or cutter.parent != obj or cutter.parent_type != 'OBJECT'
                    or cutter.data.users != 1 or not cutter.data.is_editable or cutter.data.library
                    or cutter.modifiers or cutter.constraints or cutter.animation_data is not None
                    or cutter.data.animation_data is not None or cutter.data.shape_keys is not None
                    or cutter.rigid_body is not None or cutter.matrix_basis != Matrix.Identity(4)
                    or len(cutter.data.vertices) != len(vertices)
                    or tuple(tuple(p.vertices) for p in cutter.data.polygons) != tuple(faces)):
                raise ValueError('existing passage requires its intact owned cutter and unchanged segments')
            mesh_form._object(cutter, 'cutter')
            mesh_form._exclusive_operand(obj, cutter, modifier)
        else:
            cutter_name = name + ' cutter ' + str(i + 1)
            mesh_form._name(cutter_name)
            if cutter_name in bpy.data.objects or cutter_name in bpy.data.meshes:
                raise ValueError('a passage cutter name already exists: ' + cutter_name)
        if before is not None and (before == name or before not in obj.modifiers):
            raise ValueError('before must name another existing modifier on every receiver')
        states.append(dict(obj=obj, modifier=modifier, cutter=cutter,
                           order=tuple(obj.modifiers), active=next((m for m in obj.modifiers if m.is_active), None),
                           fields={key: getattr(modifier, key) for key in fields} if modifier else None,
                           coordinates=[v.co.copy() for v in cutter.data.vertices] if cutter else None,
                           inverse=cutter.matrix_parent_inverse.copy() if cutter else None,
                           presentation=(cutter.hide_render, cutter.display_type,
                                         'refas_role' in cutter, cutter.get('refas_role')) if cutter else None,
                           world=obj.matrix_world.copy(), data=obj.data,
                           cage=tuple(tuple(v.co) for v in obj.data.vertices)))
    # Inspect all uncut bodies before allocating or changing any cutter.
    for state in states:
        obj, modifier = state['obj'], state['modifier']
        try:
            if modifier:
                modifier.show_viewport = modifier.show_render = False
                bpy.context.view_layer.update()
            state['components'] = mesh_form._solid(obj)['components']
            _passage_samples(obj, frame, radius, span, True)
        finally:
            if modifier:
                modifier.show_viewport = state['fields']['show_viewport']
                modifier.show_render = state['fields']['show_render']
                bpy.context.view_layer.update()
    created_objects, created_meshes, cutters = [], [], []
    try:
        for i, state in enumerate(states):
            obj, cutter = state['obj'], state['cutter']
            if cutter is None:
                data = bpy.data.meshes.new(name + ' cutter ' + str(i + 1))
                created_meshes.append(data)
                data.from_pydata(vertices, [], faces)
                data.update()
                cutter = bpy.data.objects.new(data.name, data)
                created_objects.append(cutter)
                bpy.context.scene.collection.objects.link(cutter)
                cutter.parent = obj
                cutter[_PASSAGE], cutter[_SEGMENTS] = 1, segments
            else:
                for vertex, point in zip(cutter.data.vertices, vertices):
                    vertex.co = point
                cutter.data.update()
            cutter.matrix_parent_inverse = obj.matrix_world.inverted() @ cutter_frame
            cutters.append(cutter)
            bpy.context.view_layer.update()
            mesh_form.boolean_form(obj, name, operand=cutter, before=before)
        bpy.context.view_layer.update()
        for state in states:
            obj = state['obj']
            if (obj.data != state['data'] or obj.matrix_world != state['world']
                    or tuple(tuple(v.co) for v in obj.data.vertices) != state['cage']):
                raise ValueError('native evaluation changed a receiving cage or frame')
            if mesh_form._solid(obj)['components'] != state['components']:
                raise ValueError('the bore splits or removes a receiving solid component: ' + obj.name)
            _passage_samples(obj, frame, radius, span, False)
    except BaseException:
        for state in states:
            obj, previous, cutter = state['obj'], state['modifier'], state['cutter']
            current = obj.modifiers.get(name)
            if previous is None:
                if current is not None and current not in state['order']:
                    obj.modifiers.remove(current)
            else:
                for key, value in state['fields'].items():
                    setattr(previous, key, value)
                for vertex, point in zip(cutter.data.vertices, state['coordinates']):
                    vertex.co = point
                cutter.data.update()
                cutter.matrix_parent_inverse = state['inverse']
                hidden, display, has_role, role = state['presentation']
                cutter.hide_render, cutter.display_type = hidden, display
                if has_role:
                    cutter['refas_role'] = role
                elif 'refas_role' in cutter:
                    del cutter['refas_role']
            for index, modifier in enumerate(state['order']):
                mesh_form._move(obj, modifier, index)
            if state['active'] is not None:
                state['active'].is_active = True
        for obj in reversed(created_objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        for data in reversed(created_meshes):
            if data.users == 0:
                bpy.data.meshes.remove(data)
        bpy.context.view_layer.update()
        raise
    return tuple(cutters)


def _fit_pair(first, second, label, clearance, samples):
    import bpy
    try:
        bounds = tuple(_number(v, 'clearance') for v in clearance)
    except TypeError as exc:
        raise ValueError('supply a clearance pair') from exc
    if len(bounds) != 2 or not 0 <= bounds[0] < bounds[1]:
        raise ValueError('clearance must contain increasing nonnegative bounds')
    if isinstance(samples, bool) or not isinstance(samples, Integral) or not 8 <= samples <= 256:
        raise ValueError('samples must be an integer from 8 to 256 per circle')
    bpy.context.view_layer.update()
    for obj in _objects((first, second), label):
        mesh_form._object(obj, obj.name)
        if obj.get('refas_role', 'asset') != 'asset' or obj.hide_render or not obj.visible_get():
            raise ValueError(obj.name + ' must be a visible asset mesh')
        if mesh_form._solid(obj)['components'] != 1:
            raise ValueError(obj.name + ' must be one connected solid')
    return bounds, int(samples)


def check_axial_fit(shaft, receiver, *, origin, axis, stations, clearance, samples=61):
    """Measure radial gaps between two evaluated solids in the current pose.

    Supply the common world axis and at least two distinct distances along its
    normalized direction, inside the required engagement. At every station,
    sample a full turn (61 directions to avoid locking to common facet counts).
    Each ray must reach an inward-facing receiver wall
    and return to the outer shaft wall before the axis. A hollow shaft works
    if its material forms a closed solid. The positive radial gap must be
    resolvable inside clearance=(minimum, maximum), in world Blender units.

    Return sampled min_clearance, max_clearance and sample_count. Check each
    receiver separately. These samples do not establish a continuous passage,
    axial retention, shoulder support or absence of collisions elsewhere.
    """
    frame = _frame(origin, axis)
    try:
        levels = sorted(_number(v, 'station') for v in stations)
    except TypeError as exc:
        raise ValueError('supply finite axial stations') from exc
    if len(levels) < 2:
        raise ValueError('select at least two axial stations inside the engagement')
    bounds, samples = _fit_pair(shaft, receiver, 'shaft and receiver', clearance, samples)

    bore, bore_offset, _, bore_error = _surface(receiver)
    pin, pin_offset, _, pin_error = _surface(shaft)
    x, y, direction = frame.to_3x3().col
    start = frame.translation - bore_offset
    precision = max(bore_error, pin_error, max(abs(levels[0]), abs(levels[-1])) * 2**-21)
    if any(b - a <= 2 * precision for a, b in zip(levels, levels[1:])):
        raise ValueError('use distinct stations separated beyond native precision')
    smallest, largest = math.inf, 0.0
    for level in levels:
        center = start + level * direction
        for i in range(samples):
            angle = math.tau * i / samples
            radial = (math.cos(angle) * x + math.sin(angle) * y).normalized()
            where = f'{shaft.name} in {receiver.name}, station {level:g}, angle {360*i/samples:g}°: '
            wall, normal, _, radius = bore.ray_cast(center, radial)
            if wall is None or not math.isfinite(radius) or normal.dot(radial) >= -1e-5:
                raise ValueError(where + 'missing inward receiver wall or blocked bore')
            # Return from the first bore wall, never from beyond a nearby
            # shoulder. Stop at the axis to exclude the opposite shaft face.
            hit, outward, _, gap = pin.ray_cast(wall + (bore_offset - pin_offset), -radial, radius)
            if hit is None or not math.isfinite(gap) or outward.dot(radial) <= 1e-5:
                raise ValueError(where + 'missing outer shaft wall or interference')
            error = precision / -normal.dot(radial) + precision / outward.dot(radial)
            if radius - gap <= error or not bounds[0] + error < gap < bounds[1] - error:
                raise ValueError(where + f'radial clearance {gap:g} outside or unresolved within {bounds}')
            smallest, largest = min(smallest, gap), max(largest, gap)
    return dict(min_clearance=smallest, max_clearance=largest, sample_count=len(levels) * samples)


def check_axial_stop(hub, stop, *, origin, axis, radii, clearance, samples=61):
    """Measure one axial end gap at circular tracks in the current pose.

    Place origin on the world axis in a section through the hub. At each
    positive radius the starting circle must be inside hub material. Point
    axis toward one stop. Check the other side separately with the axis
    reversed. Supply clearance=(minimum, maximum) in Blender world units.

    Return min_clearance, max_clearance and sample_count for the tested rays.
    Reject missing faces and gaps unresolved within the bounds. The samples
    do not prove continuous coverage, attachment, retention or load capacity.
    """
    frame = _frame(origin, axis)
    try:
        tracks = sorted(_number(v, 'radius') for v in radii)
    except TypeError as exc:
        raise ValueError('supply positive track radii') from exc
    if not tracks or tracks[0] <= 0:
        raise ValueError('select at least one positive track radius')
    bounds, samples = _fit_pair(hub, stop, 'hub and stop', clearance, samples)
    body, body_offset, _, body_error = _surface(hub)
    limit, limit_offset, _, limit_error = _surface(stop)
    x, y, direction = frame.to_3x3().col
    precision = max(body_error, limit_error, tracks[-1] * 2**-21)
    if tracks[0] <= 2 * precision or any(b - a <= 2 * precision for a, b in zip(tracks, tracks[1:])):
        raise ValueError('use distinct positive track radii beyond native precision')
    center = frame.translation - body_offset
    shift = body_offset - limit_offset
    smallest, largest = math.inf, 0.0
    for radius in tracks:
        for i in range(samples):
            angle = math.tau * i / samples
            where = f'{hub.name} toward {stop.name}, radius {radius:g}, angle {360*i/samples:g}°: '
            start = center + radius * (math.cos(angle) * x + math.sin(angle) * y)
            # Both distances start at the same axial section. Starting at
            # the hub face instead would skip a stop buried inside the hub.
            face, outward, _, depth = body.ray_cast(start, direction)
            if (face is None or not math.isfinite(depth) or outward.dot(direction) <= 1e-5
                    or depth * outward.dot(direction) <= precision):
                raise ValueError(where + 'missing outer hub face or track outside hub material')
            wall, inward, _, distance = limit.ray_cast(start + shift, direction)
            if wall is None or not math.isfinite(distance) or inward.dot(direction) >= -1e-5:
                raise ValueError(where + 'missing opposing stop face or interference')
            gap = distance - depth
            error = precision / outward.dot(direction) + precision / -inward.dot(direction)
            if not bounds[0] + error < gap < bounds[1] - error:
                raise ValueError(where + f'axial clearance {gap:g} outside or unresolved within {bounds}')
            # A returning flange can obstruct the apparent gap to the first exit.
            hit, _, _, back = body.ray_cast(wall - shift, -direction, distance)
            if hit is None or not math.isfinite(back) or abs(back - gap) > error:
                raise ValueError(where + 'obstructed or unresolved axial gap')
            smallest, largest = min(smallest, gap), max(largest, gap)
    return dict(min_clearance=smallest, max_clearance=largest, sample_count=len(tracks) * samples)


def bind_joint(name, *, moving, fixed, origin, axis, kind='REVOLUTE', parent=None, limits=None):
    """Create a rest frame and a native local-Z motion control; return control.

    Provide distinct moving roots and actual fixed receiver/support mesh objects.
    The latter establish side membership, not contact or support adequacy. A
    downstream joint frame can be one moving root; do not also list its children.
    Directly reparented roots must be unanimated and unconstrained. Their basis
    channels, data and neutral world placements stay unchanged. Descendant
    native controls and their existing keyframes are retained.

    ``parent`` is the upstream assembly/control. Keep its ancestry rigid (unit
    scale, proper rotation/translation). Move only the returned control's
    ``rotation_euler.z`` in radians for REVOLUTE or ``location.z`` in world length
    units for SLIDER. The separate rest frame makes an oblique slider's local Z
    follow the authored axis. Unused channels are locked in the native UI.

    Optional ``limits=(min, max)`` must include neutral zero; rotation limits
    lie within [-pi, pi]. Native LOCAL limits clamp evaluated motion. Omit them
    for wheel spin. Save/reopen and resolve the control by name to edit/keyframe;
    calling this constructor on an existing name is deliberately rejected.
    No cut, support inference, collision solving or animation baking is implied.
    """
    import bpy
    from mathutils import Matrix
    bpy.context.view_layer.update()
    mesh_form._name(name)
    frame_name = name + ' frame'
    mesh_form._name(frame_name)
    if name in bpy.data.objects or frame_name in bpy.data.objects:
        raise ValueError('joint name already exists; resolve the saved native control instead of rebuilding it')
    if kind not in {'REVOLUTE', 'SLIDER'}:
        raise ValueError('kind must be REVOLUTE or SLIDER')
    frame_world = _frame(origin, axis)
    moving, fixed = _objects(moving, 'moving'), _objects(fixed, 'fixed')
    if limits is not None:
        try:
            limits = tuple(_number(value, 'limit') for value in limits)
        except TypeError as exc:
            raise ValueError('limits must contain two finite values') from exc
        if (len(limits) != 2 or limits[0] >= limits[1] or not limits[0] <= 0 <= limits[1]
                or (kind == 'REVOLUTE' and (limits[0] < -math.pi or limits[1] > math.pi))):
            raise ValueError('limits must increase and include zero; rotation limits stay within [-pi, pi]')
    if parent is not None:
        _objects((parent,), 'parent')
        if parent.type != 'EMPTY':
            raise ValueError('parent must be an upstream assembly or joint Empty')
    ancestor = parent
    parent_ancestors = set()
    while ancestor is not None:
        parent_ancestors.add(ancestor)
        linear = ancestor.matrix_world.to_3x3()
        gram = linear.transposed() @ linear
        if (abs(linear.determinant() - 1) > 2e-5
                or max(abs(gram[i][j] - (1 if i == j else 0)) for i in range(3) for j in range(3)) > 2e-5):
            raise ValueError('joint control ancestry must keep proper unit-scale rigid frames')
        ancestor = ancestor.parent
    moving_tree = set()
    snapshots = []
    for obj in moving:
        if (obj.type not in {'MESH', 'EMPTY'} or obj.constraints or obj.animation_data is not None
                or obj.rigid_body is not None or obj.parent_type != 'OBJECT'
                or not math.isfinite(obj.matrix_basis.determinant()) or obj.matrix_basis.determinant() == 0):
            raise ValueError('moving roots must be unanimated, unconstrained rigid meshes or group Empties')
        descendants = set(obj.children_recursive)
        if descendants.intersection(moving) or (descendants | {obj}).intersection(fixed):
            raise ValueError('moving roots cannot contain another selected root or the fixed side')
        if parent in descendants or parent == obj:
            raise ValueError('a joint cannot parent itself through its moving side')
        members = descendants | {obj}
        if not any(part.type == 'MESH' and part.get('refas_role', 'asset') == 'asset'
                   and not part.hide_render and len(part.data.polygons) > 0 for part in members):
            raise ValueError('each moving root must contain real visible asset mesh geometry')
        ancestor = obj.parent
        while ancestor is not None:
            if (ancestor.animation_data is not None or ancestor.constraints) and ancestor not in parent_ancestors:
                raise ValueError('binding would discard an animated or constrained ancestor; retain it as parent')
            ancestor = ancestor.parent
        moving_tree.update(members)
        snapshots.append((obj, obj.parent, obj.matrix_parent_inverse.copy(), obj.matrix_basis.copy()))
    for obj in fixed:
        mesh_form._object(obj, 'fixed support')
        if obj.get('refas_role', 'asset') != 'asset' or obj.hide_render:
            raise ValueError('fixed must name visible authored receiver/support geometry')
        mesh_form._solid(obj)
    worlds = {obj: obj.matrix_world.copy() for obj in moving_tree | set(fixed)}
    created = []
    try:
        frame = bpy.data.objects.new(frame_name, None)
        created.append(frame)
        bpy.context.scene.collection.objects.link(frame)
        frame.parent = parent
        frame.matrix_parent_inverse = Matrix.Identity(4)
        frame.matrix_basis = parent.matrix_world.inverted() @ frame_world if parent else frame_world
        frame.empty_display_type, frame.empty_display_size = 'ARROWS', .1
        control = bpy.data.objects.new(name, None)
        created.append(control)
        bpy.context.scene.collection.objects.link(control)
        control.parent = frame
        control.rotation_mode = 'XYZ'
        control[_KIND] = kind
        control.empty_display_type, control.empty_display_size = 'CIRCLE', .08
        control.lock_location = (True, True, kind == 'REVOLUTE')
        control.lock_rotation = (True, True, kind == 'SLIDER')
        control.lock_scale = (True, True, True)
        if limits is not None:
            constraint = control.constraints.new('LIMIT_ROTATION' if kind == 'REVOLUTE' else 'LIMIT_LOCATION')
            constraint.name = 'Joint limits'
            constraint.owner_space, constraint.use_transform_limit = 'LOCAL', True
            if kind == 'REVOLUTE':
                constraint.use_limit_x = constraint.use_limit_y = constraint.use_limit_z = True
            else:
                constraint.use_min_x = constraint.use_max_x = True
                constraint.use_min_y = constraint.use_max_y = True
                constraint.use_min_z = constraint.use_max_z = True
            constraint.min_z, constraint.max_z = limits
        bpy.context.view_layer.update()
        for obj, _, _, basis in snapshots:
            inverse = control.matrix_world.inverted() @ worlds[obj] @ basis.inverted()
            obj.parent = control
            obj.matrix_parent_inverse = inverse
        bpy.context.view_layer.update()
        for obj, expected in worlds.items():
            tolerance = max(2e-6, max(abs(x) for row in expected for x in row) * 2**-20)
            if max(abs(obj.matrix_world[i][j] - expected[i][j]) for i in range(4) for j in range(4)) > tolerance:
                raise ValueError('joint binding changed the neutral world placement of ' + obj.name)
        if any(obj.matrix_basis != basis for obj, _, _, basis in snapshots):
            raise ValueError('joint binding changed authored basis channels')
    except BaseException:
        for obj, old_parent, inverse, _ in snapshots:
            obj.parent = old_parent
            obj.matrix_parent_inverse = inverse
        for obj in reversed(created):
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.context.view_layer.update()
        raise
    return control
