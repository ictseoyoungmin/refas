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
            return None
        return np.einsum('ij,ij->i', tangent, inside[a]-inside[b])/length - .08*length

    r = residual(outer)
    if r is None:
        raise ValueError('collapsed outer edge')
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
                # A temporary probe can land on a neighbor of a valid
                # narrow edge. Try a shorter step before dropping this axis.
                direction = -step if current[i, axis] > source[i, axis] else step
                for h in (direction, direction*.5):
                    probe = current.copy()
                    probe[i, axis] += h
                    d = probe[i]-source[i]
                    probe[i] = source[i] + d*(radius/max(radius, np.linalg.norm(d)))
                    value = residual(sample(probe))
                    if value is not None:
                        columns.append((value[near]-r[near])/h)
                        break
                else:
                    columns.append(np.zeros_like(r[near]))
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
            if value is None:
                continue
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


def _patch_distances(source, mesh, full, triangles, scan):
    """Measure distances along the cage from the actual intersection witnesses."""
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
        return np.full(len(source), np.inf)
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

    return distance


def _spread(source, active, mesh, distance, radius):
    import numpy as np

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


def _unfold(source, active, outer, edges, tri, sample, radius, initial, iterations=6, *, finish=False):
    """Polish a nearly resolved offset without reversing the exterior."""
    import numpy as np
    from mathutils.kdtree import KDTree

    n = len(outer)//2
    # Bound optional polish and its dense Jacobian on large meshes.
    if initial is None or len(tri) > 10000:
        return
    i, j = edges.T

    def dot(a, b):
        return (a*b).sum(axis=1)

    def norm(a):
        return np.linalg.norm(a, axis=-1)

    def projected(x):
        d = x[i]-x[j]
        return dot(d, x[i+n]-x[j+n])/np.maximum(dot(d, d), 1e-30)

    if finish:
        # A sliver can flip its area while all three edge dots stay positive.
        bad_area = dot(_area_vectors(outer, tri), _area_vectors(outer[n:], tri)) <= 0
        bad_edge = projected(outer) <= 0
        bad = np.union1d(tri[bad_area], edges[bad_edge])
    else:
        bad = np.unique(edges[projected(outer) < .08])
    if not len(bad):
        return
    local = np.isin(tri, bad).any(axis=1)
    tree = KDTree(len(bad))
    for index in bad:
        tree.insert(outer[index], int(index))
    tree.balance()
    distances = sorted((tree.find(source[k])[2], k) for k in active)
    reach = max(4., distances[0][0]*1.5) if finish else 3.5
    use = sorted(k for d, k in distances[:16] if d < reach)
    if not use:
        return
    t = _triangle_normals(outer, tri)
    if t is None:
        return

    def data(q):
        x = sample(q)
        a = _area_vectors(x, tri)
        b = _area_vectors(x[n:], tri)
        s = a/np.maximum(norm(a), 1e-15)[:, None]
        ratio = dot(a, b)/np.maximum(dot(a, a), 1e-30)
        if finish:
            # Fit only offending projections. Resist changes to exterior
            # position and normals. The full split check remains independent.
            aspect = norm(b[bad_area])/np.maximum(norm(a[bad_area]), 1e-15)
            slack = np.r_[ratio[bad_area]-.09, ratio[bad_area]-.75*aspect,
                          projected(x)[bad_edge]-.1]
            shape = np.r_[.03*(s-t).ravel(), .1*(x[:n]-outer[:n]).ravel(),
                          .003*(q[use]-initial[use]).ravel()]
            return slack, shape
        # Soft targets for directed edge length, local projected area and
        # exterior cosine. Preserve the rest of the surface in wall units.
        slack = np.r_[projected(x)-.12, ratio[local]-.08, dot(t, s)-.04]
        shape = np.r_[.006*(s-t).ravel(), .2*(x[:n]-outer[:n]).ravel(),
                      .02*(q[use]-source[use]).ravel()]
        return slack, shape

    def score(y, z):
        return norm(np.minimum(y, 0))**2+norm(z)**2

    # Damped Gauss-Newton, activating only constraints near their limits.
    q = initial
    y, z = data(q)
    best = score(y, z)
    for _ in range(iterations):
        near = y < .03
        columns = []
        for k in use:
            for axis in range(3):
                probe = q.copy()
                h = min(.001, radius/4)
                probe[k, axis] += h
                move = probe[k]-source[k]
                if norm(move) > radius:
                    probe[k] = source[k]+move*(radius/norm(move))
                u, w = data(probe)
                columns.append(np.r_[(u-y)[near], w-z]/h)
        J = np.array(columns).T
        L = np.r_[y[near]-.006, z]
        delta = -np.linalg.solve(J.T@J+.003*np.eye(len(columns)), J.T@L).reshape(-1, 3)
        delta *= .25/max(.25, norm(delta).max())
        accepted = None
        for factor in (1., .5, .25, .125, .0625, .03125, .015625):
            move = q[use]-source[use]+factor*delta
            trial = q.copy()
            trial[use] = source[use]+move*(radius/np.maximum(radius, norm(move)))[:, None]
            u, w = data(trial)
            value = score(u, w)
            if value < best:
                accepted, best = (trial, u, w), value
        if accepted is None:
            return
        q, y, z = accepted
        yield q


def _has_crossing(mesh, triangles):
    # Rejection filter only. A negative answer still requires a complete audit.
    from mathutils.bvhtree import BVHTree

    faces = triangles.tolist()
    tree = BVHTree.FromPolygons([v.co[:] for v in mesh.vertices], faces, all_triangles=True)
    return any(i < j and set(faces[i]).isdisjoint(faces[j]) for i, j in tree.overlap(tree))


def _turns(a, b):
    import numpy as np
    sine = np.linalg.norm(np.cross(a, b), axis=1)
    cosine = np.einsum('ij,ij->i', a, b)
    return np.arctan2(sine, cosine)


def _triangle_normals(vertices, triangles):
    import numpy as np
    normal = _area_vectors(vertices, triangles)
    length = np.linalg.norm(normal, axis=1)
    if np.any(length == 0):
        return None
    return normal/length[:, None]


def _layer_triangles(triangles, n):
    # Ignore mixed rim faces. Compare the same corners in the same order
    # even when inner faces have opposite winding or switch diagonals.
    return triangles[(triangles < n).all(axis=1) | (triangles >= n).all(axis=1)] % n


def _edges(tri):
    import numpy as np
    pairs = tri[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)
    return np.unique(np.sort(pairs, axis=1), axis=0)


def _area_vectors(vertices, tri):
    import numpy as np
    a, b, c = vertices[tri.T]
    return np.cross(b-a, c-a)


def _projected(outer, inner):
    import numpy as np
    return np.einsum('ij,ij->i', outer, inner)


def _offset_margin(vertices, triangles, original):
    """Keep the local offset oriented on both side triangulations."""
    import numpy as np
    skin, inner = np.split(vertices, 2)
    n = len(skin)
    ids = _layer_triangles(triangles, n)
    moved = np.any(vertices != original, axis=1)
    ids = ids[(moved[:n] | moved[n:])[ids].any(axis=1)]
    if not len(ids) or np.any(_projected(_area_vectors(skin, ids), _area_vectors(inner, ids)) <= 0):
        return False
    # A half turn can reverse both directions while preserving winding.
    i, j, k = ids.T
    return all(np.all(_projected(skin[a]-skin[b], inner[a]-inner[b]) > 0)
               for a, b in ((i, j), (j, k), (k, i)))


def _orientation(vertices, tri, edges):
    """Count unique nonpositive projections, retaining bounded witnesses."""
    import numpy as np
    skin, inside = np.split(vertices, 2)
    a, b = edges.T
    bad_edges = edges[_projected(skin[a]-skin[b], inside[a]-inside[b]) <= 0]
    bad_faces = tri[_projected(_area_vectors(skin, tri), _area_vectors(inside, tri)) <= 0]
    return dict(nonpositiveEdges=len(bad_edges), nonpositiveTriangles=len(bad_faces),
                firstEdge=bad_edges[0].tolist() if len(bad_edges) else None,
                firstTriangle=bad_faces[0].tolist() if len(bad_faces) else None)


def _oriented(stats):
    return not (stats['nonpositiveEdges'] or stats['nonpositiveTriangles'])


def _hinges(faces):
    """Indices of neighboring exterior faces and their directed shared edge."""
    import numpy as np
    seen = {}
    pairs = []
    for k, face in enumerate(faces):
        for i, j in zip(face, face[1:]+face[:1]):
            other = seen.pop((j, i), None)
            if other is None:
                seen[i, j] = k
            else:
                pairs.append((other, k, i, j))
    return np.array(pairs, dtype=int).reshape(-1, 4).T


def _bends(vertices, normals, hinges):
    import numpy as np

    a, b, i, j = hinges
    edge = vertices[i]-vertices[j]
    lengths = np.linalg.norm(edge, axis=1)
    if np.any(lengths == 0):
        return np.full(len(edge), np.nan)
    edge /= lengths[:, None]
    sine = np.einsum('ij,ij->i', edge, np.cross(normals[a], normals[b]))
    return np.arctan2(sine, np.einsum('ij,ij->i', normals[a], normals[b]))


def _rms(values):
    import numpy as np
    return float(np.sqrt(np.mean(values**2))) if values.size else 0.


def _exterior_comparison(exterior, original_normals, faces, tri, width):
    """Bind evaluated correspondence before any temporary cage edits."""
    import numpy as np

    hinges = _hinges(faces)
    original_bends = _bends(exterior, original_normals, hinges)
    original_triangles = _triangle_normals(exterior, tri)
    if (original_triangles is None or not np.isfinite(original_bends).all()
            or not np.isfinite(original_normals).all() or np.any(np.linalg.norm(original_normals, axis=1) < .5)):
        return None

    def compare(vertices, normals, split):
        if np.any(np.linalg.norm(normals, axis=1) < .5):
            return None
        turns = _turns(normals, original_normals)
        # A twisted quad can retain its polygon normal. Compare the same
        # corners on both surfaces, checking both splits if a diagonal flips.
        if not np.array_equal(split, tri):
            split = np.vstack((tri, split))
            before = _triangle_normals(exterior, split)
        else:
            before = original_triangles
        after = _triangle_normals(vertices, split)
        if before is None or after is None:
            return None
        triangle_turns = _turns(before, after)
        peak = max(turns.max(), triangle_turns.max())
        delta = _bends(vertices, normals, hinges)-original_bends
        bends = np.arctan2(np.sin(delta), np.cos(delta))
        # Compare Blender's stored positions directly for the hard limit.
        drift = np.linalg.norm(vertices-exterior, axis=1)
        # Measure the actual surface in wall widths and radians. Include
        # peaks so a single folded highlight cannot hide in a large mesh.
        # Weight distributed motion to avoid trading a small crease for a
        # much wider change. This preference never overrides a hard limit.
        score = 2*(drift.max()+4*_rms(drift))/width+peak+_rms(turns)+_rms(bends)
        if not math.isfinite(score):
            return None
        return dict(score=float(score), maxTurnDegrees=math.degrees(turns.max()),
                    rmsTurnDegrees=math.degrees(_rms(turns)), rmsBendDegrees=math.degrees(_rms(bends)),
                    maxExteriorMove=float(drift.max()), rmsExteriorMove=_rms(drift),
                    peakVertex=int(drift.argmax()), peakFace=int(turns.argmax()),
                    maxTriangleTurnDegrees=math.degrees(triangle_turns.max()),
                    peakTriangle=split[triangle_turns.argmax()].tolist())

    return compare


def _peak_turn(item):
    return max(item['maxTurnDegrees'], item['maxTriangleTurnDegrees'])


def _ranked_edits(proposals, fallback, base, measure, turn_limit, exterior_limit):
    """Refine close candidates. The caller still owns the complete audit."""

    def eligible(item):
        return _peak_turn(item) <= turn_limit and item['maxExteriorMove'] <= exterior_limit

    def rank(item):
        return (not eligible(item), item['score'])

    def refine(item):
        # Approach the original from the collision-free side. This samples
        # one interval only. Every retained point is checked independently.
        indices = item['indices']
        step = item['points']-base[indices]
        lo, hi = 0., 1.
        for _ in range(6):
            mid = (lo+hi)*.5
            trial = base.copy()
            trial[indices] += mid*step
            result = measure(trial)
            if result is None:
                lo = mid
            else:
                hi = mid
                if rank(result) < rank(item):
                    item = result
        return item

    pool = []
    for trial in proposals:
        result = measure(trial)
        if result:
            pool.append(result)
    for item in sorted(pool, key=rank)[:3]:
        small = refine(item)
        if small is not item:
            pool.append(small)
    # Defer the more expensive solve if a modest edit looks
    # viable. A failed full audit still resumes this generator.
    ready = sorted(filter(eligible, pool), key=rank)
    if ready and _peak_turn(ready[0]) <= 30:
        yield from ready
        pool.clear()
    # Prefer the most converged feasible iterate. Its objective includes
    # inner margins, which cannot be recovered from exterior travel alone.
    polished = []
    for trial in fallback:
        result = measure(trial)
        if result and eligible(result):
            polished.append(result)
    if polished:
        pool.append(polished.pop())
    yield from sorted(filter(eligible, pool), key=rank)
    yield from reversed(polished)


def repair_inward_wall(obj, *, max_move, meters_per_unit, tolerance_m, movable=None,
                       max_iterations=12, max_turn_degrees=180., max_exterior_move=None,
                       require_oriented=False):
    """Correct local inward offset folds without changing wall settings.

    max_move bounds each cage displacement in object units at unit scale.
    movable optionally permits only the supplied control indices.
    max_turn_degrees limits exterior polygon and triangle normal changes.
    max_exterior_move optionally bounds evaluated outer vertex drift
    in object units. max_iterations bounds the initial edge solve.
    require_oriented checks both entire paired layers, even on clear walls.
    With a zero budget this gives a read-only check. Inspect initialOrientation
    for nonpositive projections and example evaluated vertex indices.
    Rank edits by exterior displacement, face turns and bend changes.
    Return clear, repaired or blocked. Unsupported inputs raise ValueError. A
    blocked search or exception restores the cage. Recheck neighboring
    parts, silhouette and wall spacing after any accepted change.
    """
    import bpy
    import numpy as np

    if type(require_oriented) is not bool:
        raise ValueError('require_oriented must be a boolean')
    turn_limit = _number(max_turn_degrees, 'max_turn_degrees')
    if not 0 <= turn_limit <= 180:
        raise ValueError('max_turn_degrees must be between 0 and 180')
    exterior_limit = math.inf if max_exterior_move is None else _number(max_exterior_move, 'max_exterior_move')
    if exterior_limit < 0:
        raise ValueError('max_exterior_move must be nonnegative')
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
    orientation = None

    def report(status, reason):
        result = dict(status=status, reason=reason, originalFindings=count,
                      changed=[], maxMove=0., maxTurnDegrees=0., rmsTurnDegrees=0., rmsBendDegrees=0.,
                      maxExteriorMove=0., rmsExteriorMove=0., peakVertex=None, peakFace=None,
                      maxTriangleTurnDegrees=0., peakTriangle=None)
        if require_oriented:
            result['initialOrientation'] = orientation
        return result

    if not initial['surfaceComplete'] or not _skin_clear(obj, units, tol):
        return report('blocked', 'resolve incomplete scans or source skin crossings first')
    clear = initial['status'] == 'clear' and initial['complete']
    if clear and not require_oriented:
        return report('clear', 'already clear')
    if not clear and not count:
        return report('blocked', 'incomplete wall scan')
    if not require_oriented and budget <= precision:
        return report('blocked', 'no resolved local edit available')

    skin, faces, triangles = _evaluate(obj, [wall])
    full, shell_faces, shell_triangles = _evaluate(obj)
    n = len(skin)
    if (len(full) != 2*n or full[:n] != skin or shell_faces[:len(faces)] != faces
            or len(shell_faces) <= 2*len(faces)):
        raise ValueError('require an open skin with paired Solidify layers and rims')
    if require_oriented:
        original_ids = _layer_triangles(np.asarray(shell_triangles), n)
        ids = np.unique(np.sort(original_ids, axis=1), axis=0)
        orientation = _orientation(np.asarray(full), ids, _edges(ids))
        if clear and _oriented(orientation):
            return report('clear', 'wall clear with positive paired projections')
        if budget <= precision:
            return report('blocked', 'inspection only or insufficient movement budget')
    tri = np.array(triangles)
    edges = _edges(tri)
    graph = bpy.context.evaluated_depsgraph_get()
    raw = np.empty((2*n, 3), dtype=np.float32)

    def write(coords):
        obj.data.vertices.foreach_set('co', coords.astype(np.float32).ravel())
        obj.data.update()
        graph.update()

    def sample(points):
        write(points*width)
        data = obj.evaluated_get(graph).data
        if len(data.vertices) != 2*n or len(data.polygons) != len(shell_faces):
            raise ValueError('cage change altered wall correspondence')
        data.vertices.foreach_get('co', raw.ravel())
        if not np.isfinite(raw).all():
            raise ValueError('nonfinite evaluated wall')
        return raw.astype(float)/width

    def exterior_normals():
        polygons = obj.evaluated_get(graph).data.polygons
        return np.array([p.normal[:] for p in polygons[:len(faces)]])

    base = source/width
    scaled = np.asarray(full)/width
    radius = (budget-precision)/width
    compare = _exterior_comparison(np.asarray(skin), exterior_normals(), faces, tri, width)
    if compare is None:
        return report('blocked', 'undefined exterior direction')
    allowed = set(active)

    def current_split():
        mesh = obj.evaluated_get(graph).data
        current = np.empty((len(mesh.loop_triangles), 3), dtype=np.int32)
        mesh.loop_triangles.foreach_get('vertices', current.ravel())
        return current

    def combined_split(current):
        ids = np.vstack((original_ids, _layer_triangles(current, n)))
        return np.unique(np.sort(ids, axis=1), axis=0)

    def measure(candidate, *, whole=False):
        evaluated = sample(candidate)
        mesh = obj.evaluated_get(graph).data
        current = current_split()
        if whole:
            ids = combined_split(current)
            if not _oriented(_orientation(raw.astype(float), ids, _edges(ids))):
                return None
        elif not _offset_margin(evaluated, current, scaled):
            return None
        if _has_crossing(mesh, current):
            return None
        distance = np.linalg.norm(np.array([v.co[:] for v in obj.data.vertices])-source, axis=1)
        changed = np.flatnonzero(distance)
        if not len(changed) or distance.max() > budget or not allowed.issuperset(changed):
            return None
        lengths = np.linalg.norm(evaluated[n:]-evaluated[:n], axis=1)
        if np.max(np.abs(lengths-1)) > max(1e-5, precision/width):
            return None
        shape = compare(raw[:n].astype(float), exterior_normals(), current[(current < n).all(axis=1)])
        if shape is None:
            return None
        return dict(indices=changed, points=candidate[changed], maxMove=float(distance.max()), **shape)

    def coordinates(item):
        candidate = base.copy()
        candidate[item['indices']] = item['points']
        return candidate

    seeds = []

    def proposals():
        patch = _patch_distances(base, obj.data, scaled, shell_triangles, initial)
        for trial in _search(base, active, scaled, edges, sample, min(radius, max_iterations*.4), max_iterations):
            seeds[:] = seeds[-1:]+[trial]
            yield trial
        write(source)
        yield from _spread(base, active, obj.data, patch, radius)

    def fallback():
        # Start one step before the edge-only solve locks in a sharp turn.
        yield from _unfold(base, active, scaled, edges, tri, sample, radius, seeds[0] if seeds else None)

    def candidates():
        ranked = _ranked_edits(proposals(), fallback(), base, measure, turn_limit, exterior_limit)
        starts = [base] if clear else (coordinates(item) for item in ranked)
        # Bound the extra work even when many similar edits pass the local
        # filter. Keep checking candidates that need no additional fitting.
        remaining = 3
        for candidate in starts:
            if not require_oriented:
                yield candidate
                continue
            evaluated = sample(candidate)
            ids = combined_split(current_split())
            pairs = _edges(ids)
            if _oriented(_orientation(raw.astype(float), ids, pairs)):
                yield candidate
            elif remaining:
                remaining -= 1
                # Keep the original cage as the center of every budget.
                # Try converged fits first, then earlier iterates under tight caps.
                trials = list(_unfold(base, active, evaluated, pairs, ids, sample, radius,
                                      candidate, min(max_iterations, 9), finish=True))
                yield from reversed(trials)

    # BVH is only a prefilter. Re-evaluate the exact stored edit and
    # require both independent full scans before committing it.
    committed = False
    try:
        for trial in candidates():
            final = measure(trial, whole=require_oriented)
            if not final or _peak_turn(final) > turn_limit or final['maxExteriorMove'] > exterior_limit:
                continue
            scan = _scan(obj, (), units, tol)
            if scan['status'] == 'clear' and scan['complete'] and _skin_clear(obj, units, tol):
                result = report('repaired', 'evaluated wall clear')
                result.update({k: final[k] for k in result if k in final})
                result['changed'] = final['indices'].tolist()
                committed = True
                return result
        return report('blocked', 'no clear local candidate within the search budget')
    finally:
        if not committed:
            write(source)
