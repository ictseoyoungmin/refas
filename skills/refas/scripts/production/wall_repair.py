"""Local cage correction for folds introduced by a plain inward Solidify.

The search uses evaluated paired edges as a direction estimate. Only the
separate triangle audit can accept an edit. No continuous clearance claim.
"""
import heapq
import math

try:
    from .local_edit import _evaluate, _indices, _number, _precision, _shell_modifier, _static
    from .mesh_intersection import audit_intersections
except ImportError:
    from local_edit import _evaluate, _indices, _number, _precision, _shell_modifier, _static
    from mesh_intersection import audit_intersections


def _scan(obj, disabled, units, tolerance):
    import bpy
    try:
        for mod in disabled:
            mod.show_viewport = False
        bpy.context.view_layer.update()
        return audit_intersections([obj], meters_per_unit=units, tolerance_m=tolerance, max_details=1000)
    finally:
        for mod in disabled:
            mod.show_viewport = True
        if disabled:
            bpy.context.view_layer.update()


def _skin_clear(obj, units, tolerance):
    # An open surface has no volume interpretation. Only use its surface scan.
    mods = list(obj.modifiers)
    for start in range(len(mods)):
        scan = _scan(obj, mods[start:], units, tolerance)
        if not scan['surfaceComplete'] or scan['statistics']['findingCount']:
            return False
    return True


def _search(source, active, outer, edges, sample, radius, iterations):
    """Damped local least squares in wall units, backtracking on edge reversal."""
    import numpy as np

    def residual(vertices):
        # Projection of each inner edge onto its corresponding outer tangent.
        # Leave a small positive margin instead of aiming at a collapsed edge.
        skin, inside = np.split(vertices, 2)
        a, b = edges.T
        tangent = skin[a] - skin[b]
        length = np.linalg.norm(tangent, axis=1)
        if np.any(length == 0):
            raise ValueError('collapsed outer edge')
        return np.einsum('ij,ij->i', tangent, inside[a]-inside[b])/length - .08*length

    r = residual(outer)
    length = np.linalg.norm(outer[edges[:, 0]]-outer[edges[:, 1]], axis=1)
    margin = np.minimum(.015, .15*length)
    bad = np.unique(edges[r < 0])
    if not len(bad):
        return
    # Limit the solve to nearby controls. An explicit selection can only
    # narrow the editable region. Avoid a dense all-pairs distance matrix.
    from mathutils.kdtree import KDTree
    tree = KDTree(len(bad))
    for index in bad:
        tree.insert(outer[index], int(index))
    tree.balance()
    distances = sorted((tree.find(source[i])[2], i) for i in active)
    use = [i for distance, i in distances[:48] if distance <= max(1.5, distances[0][0]*1.5)]
    current = source.copy()
    for _ in range(iterations):
        near = r < margin
        if not near.any():
            return
        columns = []
        step = min(.002, radius/4)
        for i in use:
            for axis in range(3):
                probe = current.copy()
                h = -step if current[i, axis] > source[i, axis] else step
                probe[i, axis] += h
                d = probe[i]-source[i]
                probe[i] = source[i] + d*(radius/max(radius, np.linalg.norm(d)))
                columns.append((residual(sample(probe))[near]-r[near])/h)
        jac = np.array(columns).T
        offset = current[use]-source[use]
        # Penalize total displacement, not just the latest increment.
        damping = .02
        delta = np.linalg.solve(jac.T @ jac + damping*np.eye(len(columns)),
                                jac.T @ (4/3*margin[near]-r[near]) - damping*offset.ravel()).reshape(-1, 3)
        delta *= .4/max(.4, np.linalg.norm(delta, axis=1).max())
        best = np.linalg.norm(np.minimum(r-margin, 0))
        accepted = None
        for factor in (1., .5, .25, .125, .0625, .03125):
            move = offset + factor*delta
            move *= (radius/np.maximum(radius, np.linalg.norm(move, axis=1)))[:, None]
            trial = current.copy()
            trial[use] = source[use] + move
            value = residual(sample(trial))
            score = np.linalg.norm(np.minimum(value-margin, 0))
            if score < best:
                best, accepted = score, (trial, value)
        if accepted is None:
            return
        current, r = accepted
        yield current


def _open_skin(mesh):
    """Check the cage is one open sheet with no wires or isolated controls."""
    import bmesh

    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        if (not any(e.is_boundary for e in bm.edges)
                or any(not e.is_boundary and not e.is_contiguous for e in bm.edges)
                or any(not v.is_manifold for v in bm.verts)):
            raise ValueError('require an open consistently wound skin without loose geometry')
        seen = set()
        queue = [next(iter(bm.verts))]
        while queue:
            v = queue.pop()
            if v not in seen:
                seen.add(v)
                queue.extend(e.other_vert(v) for e in v.link_edges)
        if len(seen) != len(bm.verts):
            raise ValueError('edit one connected skin at a time')
    finally:
        bm.free()


def _spread(source, active, mesh, full, triangles, scan, radius):
    """Open tight returns along cage normals near actual intersection witnesses."""
    import numpy as np
    from mathutils.kdtree import KDTree

    # Map struck triangles on either side or the rim to outer vertices.
    struck = set()
    for row in scan['pairs']:
        for witness in row['witnesses']:
            for key in ('triangleA', 'triangleB'):
                if key in witness:
                    struck.update(i % (len(full)//2) for i in triangles[witness[key]])
    if not struck:
        return
    tree = KDTree(len(source))
    for i, point in enumerate(source):
        tree.insert(point, i)
    tree.balance()
    # Propagate along the cage so a nearby but unconnected fold stays fixed.
    neighbors = [[] for _ in source]
    for edge in mesh.edges:
        a, b = edge.vertices
        length = math.dist(source[a], source[b])
        neighbors[a].append((b, length))
        neighbors[b].append((a, length))
    distance = np.full(len(source), np.inf)
    queue = []
    for j in struck:
        _, i, gap = tree.find(full[j])
        if gap < distance[i]:
            distance[i] = gap
            heapq.heappush(queue, (gap, i))
    while queue:
        d, i = heapq.heappop(queue)
        if d > distance[i]:
            continue
        for j, length in neighbors[i]:
            if d+length < distance[j]:
                distance[j] = d+length
                heapq.heappush(queue, (d+length, j))

    directions = np.zeros_like(source)
    for i in active:
        directions[i] = mesh.vertices[i].normal[:]
    # Try progressively larger patches in wall units. The displacement
    # and its slope vanish at the patch boundary.
    for reach in (3., 6., 12.):
        weight = np.maximum(0., 1.-(distance/reach)**2)**2
        offset = weight[:, None]*directions
        if np.any(offset):
            for amount in (.125, .25, .375, .5, .625, .75, .875, 1.):
                yield source + amount*min(radius, 1.)*offset


def _has_crossing(obj, graph):
    # Rejection filter only. A negative answer still requires a complete audit.
    from mathutils.bvhtree import BVHTree

    mesh = obj.evaluated_get(graph).data
    faces = [tuple(t.vertices) for t in mesh.loop_triangles]
    tree = BVHTree.FromPolygons([v.co[:] for v in mesh.vertices], faces, all_triangles=True)
    return any(i < j and set(faces[i]).isdisjoint(faces[j]) for i, j in tree.overlap(tree))


def repair_inward_wall(obj, *, max_move, meters_per_unit, tolerance_m, movable=None,
                       max_iterations=12, max_turn_degrees=180.):
    """Correct local inward offset folds without changing wall settings.

    max_move bounds each cage displacement in object units at unit scale.
    movable optionally permits only the supplied control indices.
    max_turn_degrees limits evaluated exterior polygon normal changes.
    max_iterations bounds the edge solve, with up to 24 spread probes.
    Return
    clear, repaired or blocked. Unsupported inputs raise ValueError. A
    blocked search or exception restores the cage. Recheck neighboring
    parts, silhouette and wall spacing after any accepted change.
    """
    import bpy
    import numpy as np

    turn_limit = _number(max_turn_degrees, 'max_turn_degrees')
    if not 0 <= turn_limit <= 180:
        raise ValueError('max_turn_degrees must be between 0 and 180')
    budget = _number(max_move, 'max_move')
    units = _number(meters_per_unit, 'meters_per_unit')
    tol = _number(tolerance_m, 'tolerance_m')
    if (budget < 0 or units <= 0 or tol <= 0 or type(max_iterations) is not int
            or not 1 <= max_iterations <= 50):
        raise ValueError('require nonnegative motion, positive units and tolerance and 1-50 iterations')
    bpy.context.view_layer.update()
    matrix = _static(obj, 'wall')
    wall = _shell_modifier(obj)
    if (obj.is_evaluated or obj.data.users != 1 or not wall or obj.modifiers[-1] != wall or wall.offset != -1
            or wall.use_even_offset or wall.use_flip_normals
            or any(abs(math.hypot(*column[:3])-1) > 1e-6 for column in list(zip(*matrix))[:3])):
        raise ValueError('require a single-user unit-scale skin ending in plain inward Solidify')
    width = wall.thickness
    source = np.array([v.co[:] for v in obj.data.vertices], dtype=float)
    if not len(source) or not obj.data.polygons or not np.isfinite(source).all():
        raise ValueError('require a nonempty finite cage')
    active = range(len(source)) if movable is None else _indices(movable, len(source), 'movable')
    precision = _precision(source)
    if not 0 < tol < width*units or not math.isfinite(width*units) or width <= precision:
        raise ValueError('wall must be resolved by storage precision and inspection tolerance')
    _open_skin(obj.data)
    initial = _scan(obj, (), units, tol)
    count = initial['statistics']['findingCount']

    def report(status, reason, changed=(), distance=0., turn=0.):
        return dict(status=status, reason=reason, originalFindings=count,
                    changed=list(changed), maxMove=distance, maxTurnDegrees=turn)

    if not initial['surfaceComplete'] or not _skin_clear(obj, units, tol):
        return report('blocked', 'resolve incomplete scans or source skin crossings first')
    if initial['status'] == 'clear':
        return report('clear', 'already clear')
    if not count or budget <= precision:
        return report('blocked', 'no resolved local edit available')

    skin, faces, triangles = _evaluate(obj, [wall])
    full, shell_faces, shell_triangles = _evaluate(obj)
    n = len(skin)
    if (len(full) != 2*n or full[:n] != skin or shell_faces[:len(faces)] != faces
            or len(shell_faces) <= 2*len(faces)):
        raise ValueError('require an open skin with paired Solidify layers and rims')
    tri = np.array(triangles)
    edges = np.unique(np.sort(tri[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)), axis=0)
    graph = bpy.context.evaluated_depsgraph_get()
    raw = np.empty((2*n, 3), dtype=np.float32)

    def write(coords):
        obj.data.vertices.foreach_set('co', coords.astype(np.float32).ravel())
        obj.data.update()
        graph.update()

    def sample(points):
        write(points*width)
        data = obj.evaluated_get(graph).data
        if len(data.vertices) != 2*n:
            raise ValueError('cage change altered wall correspondence')
        data.vertices.foreach_get('co', raw.ravel())
        if not np.isfinite(raw).all():
            raise ValueError('nonfinite evaluated wall')
        return raw.astype(float)/width

    def exterior_normals():
        polygons = obj.evaluated_get(graph).data.polygons
        return np.array([p.normal[:] for p in polygons[:len(faces)]])

    original_normals = exterior_normals()

    def proposals():
        radius = (budget-precision)/width
        scaled = np.asarray(full)/width
        yield from _search(source/width, active, scaled, edges, sample, min(radius, max_iterations*.4), max_iterations)
        write(source)
        yield from _spread(source/width, active, obj.data, scaled, shell_triangles, initial, radius)

    committed = False
    try:
        for candidate in proposals():
            evaluated = sample(candidate)
            distance = np.linalg.norm(np.array([v.co[:] for v in obj.data.vertices])-source, axis=1)
            changed = np.flatnonzero(distance).tolist()
            if not changed or distance.max() > budget or not set(changed).issubset(active):
                continue
            lengths = np.linalg.norm(evaluated[n:]-evaluated[:n], axis=1)
            if np.max(np.abs(lengths-1)) > max(1e-5, precision/width):
                continue
            if _has_crossing(obj, graph):
                continue
            normals = exterior_normals()
            sine = np.linalg.norm(np.cross(normals, original_normals), axis=1)
            cosine = np.einsum('ij,ij->i', normals, original_normals)
            turn = float(np.degrees(np.arctan2(sine, cosine)).max())
            if not turn <= turn_limit:
                continue
            scan = _scan(obj, (), units, tol)
            if scan['status'] == 'clear' and scan['complete'] and _skin_clear(obj, units, tol):
                result = report('repaired', 'evaluated wall clear', changed, float(distance.max()), turn)
                committed = True
                return result
        return report('blocked', 'no clear local candidate within the search budget')
    finally:
        if not committed:
            write(source)
