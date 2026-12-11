"""Construct ordinary meshes from explicit boundaries or corresponding sections.

Sample named profiles once and reuse their names in adjoining four-sided patches.
The patches share actual boundary vertex IDs; unrelated coincident coordinates
are never welded. Interior points use a Coons blend of all four boundaries.
The author chooses the reference-derived boundaries, profile handles and density.
This does not infer a shape, guarantee tangent continuity or test self-intersection.

Through-section construction samples the same profile spans at each authored
station and interpolates corresponding points. Named feature junctions remain
mesh columns, including when adjacent spans have different sample counts.

No managed controls, handlers or rebuild dependency remain in the result. Continue
with ordinary mesh edits and native modifiers. Coordinates undergo Blender's
normal float32 mesh storage; source boundary samples are otherwise unmodified.
"""
from collections.abc import Mapping
import math
from numbers import Integral, Real
import struct
import sys


def _point(value):
    try:
        value = tuple(value)
    except TypeError as exc:
        raise ValueError('a point needs three finite coordinates') from exc
    if len(value) != 3 or any(isinstance(x, bool) or not isinstance(x, Real) for x in value):
        raise ValueError('a point needs three finite coordinates')
    try:
        value = tuple(float(x) for x in value)
    except (OverflowError, ValueError) as exc:
        raise ValueError('point exceeds the supported numeric range') from exc
    if not all(math.isfinite(x) for x in value):
        raise ValueError('a point needs three finite coordinates')
    return value


def _label(value, prefix=''):
    if (not isinstance(value, str) or not value.strip()
            or any(ord(c) < 32 for c in value)
            or len((prefix + value).encode('utf-8')) > 63):
        raise ValueError('names must be nonempty, without control characters, and fit 63 UTF-8 bytes')
    return value


def _blend(a, b, t):
    return tuple(math.fsum(((1-t)*x, t*y)) for x, y in zip(a, b))


def sample_profile(segments, *, divisions=None):
    """Return immutable samples of an explicitly piecewise LINEAR/BEZIER profile.

    Each segment is ``('LINEAR', (start, end))`` or
    ``('BEZIER', (start, handle1, handle2, end))``. ``divisions`` supplies one
    positive integer interval count per segment. Omit it for a polygonal profile
    to keep only its authored corners. Curved profiles require explicit counts
    so that adjacent surfaces can share samples. Consecutive segment endpoints
    must match exactly; reuse the same authored point rather than snapping gaps.
    Every segment endpoint appears exactly once at a join. No smoothing or
    automatic resampling changes straight sections or the authored breakpoints.
    """
    try:
        segments = tuple(segments)
        explicit = divisions is not None
        divisions = tuple(divisions) if explicit else (1,) * len(segments)
    except TypeError as exc:
        raise ValueError('segments and divisions must be sequences') from exc
    if not segments or len(segments) != len(divisions):
        raise ValueError('one division count is required for every segment')
    result = []
    for segment, count in zip(segments, divisions):
        if isinstance(count, bool) or not isinstance(count, Integral) or count < 1:
            raise ValueError('profile divisions must be positive integers')
        try:
            kind, controls = segment
            controls = tuple(_point(point) for point in controls)
        except (TypeError, ValueError) as exc:
            raise ValueError('each segment needs its kind and control points') from exc
        if kind not in ('LINEAR', 'BEZIER') or len(controls) != (2 if kind == 'LINEAR' else 4):
            raise ValueError('LINEAR requires two points; BEZIER requires four')
        if kind == 'BEZIER' and not explicit:
            raise ValueError('curved profiles require explicit divisions for each segment')
        if result and result[-1] != controls[0]:
            raise ValueError('consecutive profile endpoints must match exactly')
        if not result:
            result.append(controls[0])
        for i in range(1, int(count)):
            row, t = controls, i / count
            while len(row) > 1:
                row = tuple(_blend(a, b, t) for a, b in zip(row, row[1:]))
            result.append(row[0])
        result.append(controls[-1])
    if any(a == b for a, b in zip(result, result[1:])):
        raise ValueError('profile samples must not have zero-length consecutive spans')
    return tuple(result)


def _quad_geometry(points, face):
    # Check the two fixed-diagonal triangles locally, including native float32
    # collapse. This is not a global intersection or curved-surface quality test.
    a, b, c, d = (points[i] for i in face)
    normals = []
    for p, q, r in ((a, b, c), (a, c, d)):
        x, y = tuple(v-u for u, v in zip(p, q)), tuple(v-u for u, v in zip(p, r))
        lx, ly = math.hypot(*x), math.hypot(*y)
        if lx == 0 or ly == 0:
            raise ValueError('surface contains a collapsed quad')
        x, y = tuple(v/lx for v in x), tuple(v/ly for v in y)
        n = (x[1]*y[2]-x[2]*y[1], x[2]*y[0]-x[0]*y[2], x[0]*y[1]-x[1]*y[0])
        if math.hypot(*n) <= 1e-12:
            raise ValueError('surface contains a degenerate quad triangle')
        normals.append(n)
    if math.fsum(a*b for a, b in zip(*normals)) <= 0:
        raise ValueError('surface contains a locally folded quad; revise profiles or sampling')


def _mesh_precision(points):
    try:
        stored = [struct.unpack('<3f', struct.pack('<3f', *p)) for p in points]
    except (OverflowError, struct.error) as exc:
        raise ValueError('surface coordinates exceed Blender mesh precision') from exc
    if any(not all(math.isfinite(x) for x in point) for point in stored):
        raise ValueError('surface coordinates exceed Blender mesh precision')
    return stored


def _surface(boundaries, patches):
    if not isinstance(boundaries, Mapping) or not isinstance(patches, Mapping) or not patches:
        raise ValueError('boundaries and nonempty patches must be named mappings')
    profiles = {}
    for name, values in boundaries.items():
        _label(name, 'boundary:')
        try:
            points = tuple(_point(point) for point in values)
        except TypeError as exc:
            raise ValueError(f'boundary {name!r} must contain sampled points') from exc
        if len(points) < 2 or any(a == b for a, b in zip(points, points[1:])):
            raise ValueError(f'boundary {name!r} needs at least two points and no zero-length spans')
        profiles[name] = points

    uses, used = {}, set()
    for name, values in patches.items():
        _label(name, 'patch:')
        try:
            values = tuple(values)
        except TypeError as exc:
            raise ValueError(f'patch {name!r} needs bottom, right, top and left boundaries') from exc
        if len(values) != 4:
            raise ValueError(f'patch {name!r} needs bottom, right, top and left boundaries')
        sides = []
        for value in values:
            try:
                key, reverse = value
            except (TypeError, ValueError) as exc:
                raise ValueError(f'patch {name!r}: a boundary use is (name, reverse_boolean)') from exc
            if not isinstance(key, str) or key not in profiles or type(reverse) is not bool:
                raise ValueError(f'patch {name!r}: boundary {key!r} needs an existing name and boolean direction')
            ids = tuple((key, i) for i in range(len(profiles[key])))
            sides.append(ids[::-1] if reverse else ids)
            used.add(key)
        if len({side[0][0] for side in sides}) != 4:
            raise ValueError(f'patch {name!r} must use four distinct named boundaries')
        bottom, right, top, left = sides
        if len(bottom) != len(top) or len(left) != len(right):
            counts = {side[0][0]: len(side) for side in sides}
            raise ValueError(f'patch {name!r}: opposite boundaries need equal sample counts; got {counts}')
        uses[name] = sides

    # Union only the corners explicitly connected by a patch. Equal spatial
    # coordinates elsewhere remain separate, including separate moving parts.
    parents = {(name, i): (name, i) for name, points in profiles.items() if name in used
               for i in range(len(points))}

    def root(key):
        while parents[key] != key:
            parents[key] = parents[parents[key]]
            key = parents[key]
        return key

    def position(key):
        return profiles[key[0]][key[1]]

    for name, (bottom, right, top, left) in uses.items():
        for a, b in ((bottom[0], left[0]), (bottom[-1], right[0]),
                     (top[0], left[-1]), (top[-1], right[-1])):
            if position(a) != position(b):
                raise ValueError(f'patch {name!r}: corner {a} and {b} coordinates must match exactly')
            parents[root(b)] = root(a)

    vertices, indices, boundary_groups = [], {}, {}
    for name, points in profiles.items():
        if name not in used:
            continue
        group = []
        for i, point in enumerate(points):
            key = root((name, i))
            if key not in indices:
                indices[key] = len(vertices)
                vertices.append(point)
            group.append(indices[key])
        boundary_groups[name] = group

    faces, patch_groups, patch_ids = [], {}, []
    for patch_index, (name, sides) in enumerate(uses.items()):
        bottom, right, top, left = sides
        B, R, T, L = (tuple(position(key) for key in side) for side in sides)
        bl, br, tl, tr = B[0], B[-1], T[0], T[-1]
        rows = []
        for j in range(len(left)):
            v, row = j/(len(left)-1), []
            for i in range(len(bottom)):
                key = (bottom[i] if j == 0 else top[i] if j == len(left)-1
                       else left[j] if i == 0 else right[j] if i == len(bottom)-1 else None)
                if key is not None:
                    row.append(indices[root(key)])
                    continue
                u = i/(len(bottom)-1)
                # Work relative to BL to avoid cancelling a large world origin.
                point = tuple(math.fsum((bl[k],
                    (1-v)*(B[i][k]-bl[k]), v*(T[i][k]-bl[k]),
                    (1-u)*(L[j][k]-bl[k]), u*(R[j][k]-bl[k]),
                    -u*(1-v)*(br[k]-bl[k]), -(1-u)*v*(tl[k]-bl[k]),
                    -u*v*(tr[k]-bl[k]))) for k in range(3))
                row.append(len(vertices))
                vertices.append(_point(point))
            rows.append(row)
        patch_groups[name] = sorted({i for row in rows for i in row})
        for a, b in zip(rows, rows[1:]):
            for i in range(len(bottom)-1):
                faces.append((a[i], a[i+1], b[i+1], b[i]))
                patch_ids.append(patch_index)

    stored = _mesh_precision(vertices)
    edges, seen_faces = {}, set()
    patch_names = tuple(uses)
    for face_index, (face, patch_index) in enumerate(zip(faces, patch_ids)):
        context = f'patch {patch_names[patch_index]!r}, face {face_index}'
        if len(set(face)) != 4 or frozenset(face) in seen_faces:
            raise ValueError(f'{context}: collapsed or duplicate face')
        seen_faces.add(frozenset(face))
        try:
            _quad_geometry(stored, face)
        except ValueError as exc:
            raise ValueError(f'{context}: {exc}') from exc
        for a, b in zip(face, face[1:]+face[:1]):
            key = tuple(sorted((a, b)))
            prior = edges.setdefault(key, [])
            if len(prior) == 2 or prior == [(a, b)]:
                raise ValueError(f'{context}: shared edge {key} needs at most two oppositely wound faces')
            prior.append((a, b))
    return vertices, faces, boundary_groups, patch_groups, patch_ids


def _create_mesh(name, vertices, faces, groups, patch_ids=None):
    import bpy
    mesh = obj = None
    try:
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(vertices, [], faces)
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        for key, group in groups.items():
            obj.vertex_groups.new(name=key).add(group, 1.0, 'REPLACE')
        if patch_ids is not None:
            attribute = mesh.attributes.new('refas_patch', 'INT', 'FACE')
            attribute.data.foreach_set('value', patch_ids)
        bpy.context.scene.collection.objects.link(obj)
        return obj
    except Exception:
        if obj is not None:
            bpy.data.objects.remove(obj, do_unlink=True)
        if mesh is not None:
            bpy.data.meshes.remove(mesh)
        raise


def build_surface(name, *, boundaries, patches):
    """Create and link one ordinary quad Mesh from named four-boundary patches.

    ``boundaries`` maps names to sampled 3D points. ``patches`` maps names to
    ``(bottom, right, top, left)`` uses; every use is ``(boundary_name, reverse)``.
    Bottom/top run left-to-right, while left/right run bottom-to-top, NOT in
    perimeter order. Opposite sides need equal counts and all four corners must
    match exactly. Reusing a boundary name shares its vertex IDs. Only explicit
    patch-corner connections merge endpoints; unused boundaries are not emitted.

    Groups ``boundary:<name>`` and ``patch:<name>`` retain ordinary edit selections.
    Face INT attribute ``refas_patch`` stores patch insertion-order indices.
    Geometry and quad ordering are deterministic for the supplied mapping order;
    Blender's later triangulation and modifier evaluation remain native behavior.

    Only the new mesh/object are created, linked to the current scene collection.
    Active object, selection, mode and existing data are untouched. Failed creation
    removes its new datablocks. Subsequent ordinary mesh edits need no helper or
    rebuild, and independent objects do not gain automatic deformation binding.
    This is an initial surface constructor, not a global geometry-quality test.
    """
    _label(name)
    try:
        vertices, faces, boundary_groups, patch_groups, patch_ids = _surface(boundaries, patches)
    except (OverflowError, ZeroDivisionError) as exc:
        raise ValueError('surface interpolation exceeds the supported numeric range') from exc
    groups = {prefix+key: group
              for prefix, source in (('boundary:', boundary_groups), ('patch:', patch_groups))
              for key, group in source.items()}
    return _create_mesh(name, vertices, faces, groups, patch_ids)


def _pchip_slopes(widths, profiles):
    """Shape-preserving Hermite derivatives per sampled column and coordinate."""
    secants = [tuple(_point((y-x)/dt for x, y in zip(p, q)) for p, q in zip(a, b))
               for dt, a, b in zip(widths, profiles, profiles[1:])]

    def endpoint(a, b, t):
        # One-sided quadratic derivative, limited at a change of direction.
        if not a:
            return 0.0
        m = a + t*(a-b)
        if (m > 0) != (a > 0):
            return 0.0
        return 3*a if (a > 0) != (b > 0) and abs(m) > 3*abs(a) else m

    def interior(a, b, t):
        if not a or not b or (a > 0) != (b > 0):
            return 0.0
        # Weighted harmonic mean. Scale by the smaller magnitude to avoid
        # taking the reciprocal of an extremely small secant.
        scale = min(abs(a), abs(b))
        w = (2-t)/3
        return scale / (w*(scale/a) + (1-w)*(scale/b))

    def derivative(i, j, rule):
        t = widths[i]/(widths[i]+widths[j])
        return tuple(_point(rule(a, b, t) for a, b in zip(p, q))
                     for p, q in zip(secants[i], secants[j]))

    return [derivative(0, 1, endpoint),
            *(derivative(i-1, i, interior) for i in range(1, len(secants))),
            derivative(-1, -2, endpoint)]


def _section_rows(sections, parameters, profile_divisions, section_divisions,
                  feature_names, interpolation):
    try:
        sections, parameters = tuple(sections), tuple(parameters)
        profile_divisions, section_divisions = tuple(profile_divisions), tuple(section_divisions)
        feature_names = tuple(feature_names)
    except TypeError as exc:
        raise ValueError('sections, parameters, divisions and feature names must be sequences') from exc
    if len(sections) < 2 or len(parameters) != len(sections):
        raise ValueError('at least two sections and one parameter per section are required')
    if interpolation not in ('LINEAR', 'CUBIC', 'PCHIP'):
        raise ValueError('section interpolation must be LINEAR, CUBIC or PCHIP')
    if any(isinstance(t, bool) or not isinstance(t, Real) for t in parameters):
        raise ValueError('section parameters must be finite and strictly increasing')
    try:
        parameters = tuple(float(t) for t in parameters)
    except (OverflowError, ValueError) as exc:
        raise ValueError('section parameters exceed the supported numeric range') from exc
    if (not all(math.isfinite(t) for t in parameters)
            or any(a >= b or not math.isfinite(b-a) for a, b in zip(parameters, parameters[1:]))):
        raise ValueError('section parameters must be finite and strictly increasing')
    if (len(section_divisions) != len(sections)-1
            or any(isinstance(n, bool) or not isinstance(n, Integral) or n < 1
                   for n in section_divisions)):
        raise ValueError('one positive section division count is required per section interval')
    profiles = tuple(sample_profile(section, divisions=profile_divisions) for section in sections)
    if not feature_names:
        feature_names = tuple(str(i) for i in range(len(profile_divisions)+1))
    if len(feature_names) != len(profile_divisions)+1:
        raise ValueError('feature names must name every profile junction, including both ends')
    for feature in feature_names:
        _label(feature, 'feature:')
    if len(set(feature_names)) != len(feature_names):
        raise ValueError('feature names must be unique')

    if interpolation == 'PCHIP' and len(profiles) == 2:
        interpolation = 'LINEAR'
    widths = [b-a for a, b in zip(parameters, parameters[1:])]
    slopes = []
    if interpolation == 'CUBIC':
        for i in range(len(profiles)):
            lo, hi = max(0, i-1), min(len(profiles)-1, i+1)
            dt = parameters[hi]-parameters[lo]
            if not math.isfinite(dt):
                raise ValueError('section parameter span exceeds the supported numeric range')
            slopes.append(tuple(_point(tuple((q-p)/dt for p, q in zip(a, b)))
                                for a, b in zip(profiles[lo], profiles[hi])))
    elif interpolation == 'PCHIP':
        # A common change of units cancels in the Hermite tangents. Normalize
        # before division so extreme station scales don't quantize secants.
        exponent = math.frexp(max(widths))[1]
        widths = [math.ldexp(dt, -exponent) for dt in widths]
        if min(widths) < sys.float_info.min:
            raise ValueError('section interval ratio exceeds the supported numeric range')
        slopes = _pchip_slopes(widths, profiles)

    rows, authored_rows = [profiles[0]], [0]
    for i, count in enumerate(section_divisions):
        a, b = profiles[i], profiles[i+1]
        dt = widths[i]
        for j in range(1, int(count)):
            u = j/count
            if interpolation == 'LINEAR':
                row = tuple(_point(_blend(p, q, u)) for p, q in zip(a, b))
            else:
                # Relative coordinates retain translation invariance without
                # cancelling large origins in the absolute Hermite basis.
                h = u*u*(3-2*u)
                h0, h1 = u*(u-1)*(u-1), u*u*(u-1)
                row = tuple(_point(tuple(math.fsum((p[k], h*(q[k]-p[k]),
                                  h0*dt*m0[k], h1*dt*m1[k])) for k in range(3)))
                            for p, q, m0, m1 in zip(a, b, slopes[i], slopes[i+1]))
            rows.append(row)
        rows.append(b)
        authored_rows.append(len(rows)-1)
    junctions = [0]
    for count in profile_divisions:
        junctions.append(junctions[-1]+int(count))
    return rows, authored_rows, dict(zip(feature_names, junctions))


def build_sections(name, *, sections, parameters, profile_divisions,
                   section_divisions, feature_names=(), interpolation='CUBIC'):
    """Create one ordinary quad Mesh through corresponding open profiles.

    ``sections`` is a sequence of the LINEAR/BEZIER segment sequences accepted
    by ``sample_profile``. Every section needs the same segment count and order;
    each segment junction must mean the same feature. ``profile_divisions``
    supplies shared per-segment interval counts, preserving junction columns
    even when counts differ between segments. There is no arc-length resampling.

    ``parameters`` supplies one finite strictly increasing station per section,
    independent of world axes. ``section_divisions`` gives one interval count
    between each adjacent section pair. Every authored section is retained.
    LINEAR joins corresponding samples directly. CUBIC is through-knot Hermite:
    endpoint derivatives use the adjacent secant; each internal derivative is
    (P[i+1]-P[i-1])/(t[i+1]-t[i-1]). One shared derivative gives longitudinal C1
    interpolation, not a monotone fit, exact surface continuity or a sparse cage.
    CUBIC may overshoot. PCHIP limits C1 derivatives independently in each
    input coordinate, preserving plateaus and local extrema along each rail.
    This constraint depends on the chosen axes. Two stations give straight
    rails. One division per interval retains only authored section rows.

    Groups ``section:0``, ``section:1``, ... select authored rows. Groups
    ``feature:<name>`` select full junction columns; optional ``feature_names``
    has segment-count + 1 unique names, otherwise names are 0, 1, ... . Cross-
    profile creases come from authored segment directions/handles. No smoothing,
    crease weights, Subdivision, caps, closed-seam welding or controls are added.

    Native float32 storage, local quad validation, caller-context preservation
    and failed-creation cleanup match ``build_surface``. This initial constructor
    does not replace an existing mesh or preserve layers across a rerun. The
    result needs no helper or rebuild to reopen, edit or add native modifiers.
    Reference interpretation, global intersections and tangent compatibility
    between arbitrary transverse spans remain the author's responsibility.
    """
    _label(name)
    try:
        rows, authored_rows, junctions = _section_rows(
            sections, parameters, profile_divisions, section_divisions,
            feature_names, interpolation)
        # Each pair of sampled rows is a patch with no interior row. This reuses
        # exact boundary sharing, deterministic indices and native-precision
        # validation; no second mesh writer or topology checker is needed.
        boundaries = {f'row:{i}': row for i, row in enumerate(rows)}
        patches = {}
        for i, (a, b) in enumerate(zip(rows, rows[1:])):
            boundaries[f'left:{i}'] = (a[0], b[0])
            boundaries[f'right:{i}'] = (a[-1], b[-1])
            patches[str(i)] = ((f'row:{i}', False), (f'right:{i}', False),
                               (f'row:{i+1}', False), (f'left:{i}', False))
        vertices, faces, boundary_groups, _, _ = _surface(boundaries, patches)
        groups = {f'section:{i}': boundary_groups[f'row:{row}']
                  for i, row in enumerate(authored_rows)}
        groups.update({f'feature:{key}': [boundary_groups[f'row:{i}'][column]
                                        for i in range(len(rows))]
                       for key, column in junctions.items()})
    except (OverflowError, ZeroDivisionError) as exc:
        raise ValueError('section interpolation exceeds the supported numeric range') from exc
    return _create_mesh(name, vertices, faces, groups)


def _station_values(value, count, label, *, allow_zero=False):
    values = (value,) * count if isinstance(value, Real) else tuple(value)
    if len(values) != count or any(isinstance(v, bool) or not isinstance(v, Real)
            or not math.isfinite(v) or v < 0 or (v == 0 and not allow_zero) for v in values):
        raise ValueError(f'{label} needs valid lengths at every station')
    return tuple(float(v) for v in values)


def _outward_winding(points, face, directions, width):
    signs = set()
    for j, index in enumerate(face):
        p = points[index]
        u = tuple(a-b for a, b in zip(points[face[(j+1)%4]], p))
        v = tuple(a-b for a, b in zip(points[face[j-1]], p))
        cross = (u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0])
        dot = sum(a*b for a, b in zip(cross, directions[index//width]))
        if abs(dot) <= math.hypot(*u)*math.hypot(*v)*1e-8:
            raise ValueError('shell has a collapsed span or a tangent thickness direction')
        signs.add(dot > 0)
    if len(signs) != 1:
        raise ValueError('shell rails turn through each other or reverse the outward direction')
    return signs.pop()


def _strip_faces(count, width, cyclic):
    """Index topology shared by paired-strip construction and native edits."""
    size = count*width
    faces = []
    for s in range(count if cyclic else count-1):
        next_row = ((s+1) % count)*width
        for r in range(width-1):
            i = s*width+r
            faces.append((i, i+1, next_row+r+1, next_row+r))
    faces += [tuple(i+size for i in reversed(face)) for face in faces]
    if cyclic:
        # A ring has two boundary loops. Joining them would cap its aperture.
        rims = [list(range(size-width, -1, -width)), list(range(width-1, size, width))]
    else:
        rims = [[*range(width), *range(2*width-1, size, width),
                 *range(size-2, size-width-1, -1), *range(size-2*width, 0, -width)]]
    for rim in rims:
        faces.extend((b, a, a+size, b+size) for a, b in zip(rim, rim[1:]+rim[:1]))
    return faces


def _closed_strip(rails, directions, thickness, selections, cyclic):
    """Build a closed sparse ribbon. The same cross-section belongs to both skins."""
    count, width = len(directions), len(rails)
    skin = [rail[i] for i in range(count) for rail in rails]
    vertices = skin + [tuple(x-n*t for x, n in zip(rail[i], directions[i]))
                       for i, t in enumerate(thickness) for rail in rails]
    points = _mesh_precision(vertices)
    size = len(skin)
    inside = points[size:]
    faces = _strip_faces(count, width, cyclic)
    orientation = None
    for face in faces[:(count if cyclic else count-1)*(width-1)]:
        outside_winding = _outward_winding(points, face, directions, width)
        if orientation is None:
            orientation = outside_winding
        if outside_winding != orientation or _outward_winding(inside, face, directions, width) != orientation:
            raise ValueError('shell rails or inner skin reverse the outward direction')
    if not orientation:
        faces = [face[::-1] for face in faces]
    for face in faces:
        _quad_geometry(points, face)
    groups = {f'section:{s}': [layer+s*width+r for layer in (0, size) for r in range(width)]
              for s in range(count)}
    for label, rail, inner in selections:
        groups[label] = [(size if inner else 0)+s*width+rail for s in range(count)]
    return vertices, faces, groups


def build_lapped_shells(cover_name, seat_name, *, lip, cover_rails, seat_rails,
                        outward, cover_thickness, seat_thickness, overlap, clearance, cyclic=False):
    """Build two closed editable panels from one measured free edge and its receiving land.

    Each rail has one point at each longitudinal station. For a closed lip set
    cyclic=True and provide at least three stations without repeating the first.
    Both panels then wrap continuously around the opening.
    Supply cover rails from the far edge toward the lip, and exposed seat rails
    from the lip toward the other far edge. Author extra rails only at visible
    folds or crowns. Outward is a direction or one direction per station.
    Thickness, clearance and overlap are lengths or one length per station.
    Overlap is measured along the last cover span. Clearance is measured along
    outward from the cover underside to the top of the seat at the lip.

    Returns (cover, seat) as independent native meshes with station and interface
    vertex groups. Dimensions apply at authored stations in the supplied frame;
    inspect intersections between stations and clearance through a moving pose.
    """
    _label(cover_name)
    _label(seat_name)
    if cover_name == seat_name:
        raise ValueError('give the cover and seat different names')
    if not isinstance(cyclic, bool):
        raise ValueError('cyclic must be a boolean')
    try:
        edge = tuple(_point(p) for p in lip)
        count = len(edge)
        cover, seat = (tuple(tuple(_point(p) for p in rail) for rail in part)
                       for part in (cover_rails, seat_rails))
        if count < 2 or not cover or not seat or any(len(r) != count for r in (*cover, *seat)):
            raise ValueError('each panel needs at least one rail matching two or more lip stations')
        if cyclic and (count < 3 or edge[0] == edge[-1]):
            raise ValueError('a closed lip needs at least three stations without a duplicate endpoint')
        vectors = tuple(outward)
        if len(vectors) == 3 and all(isinstance(v, Real) for v in vectors):
            vectors = (vectors,) * count
        if len(vectors) != count:
            raise ValueError('supply an outward direction for each station')
        directions = []
        for vector in vectors:
            vector = _point(vector)
            length = math.hypot(*vector)
            if not length or not math.isfinite(length):
                raise ValueError('outward direction must have finite nonzero length')
            directions.append(tuple(x/length for x in vector))
        top = _station_values(cover_thickness, count, 'cover thickness')
        bottom = _station_values(seat_thickness, count, 'seat thickness')
        laps = _station_values(overlap, count, 'overlap')
        gaps = _station_values(clearance, count, 'clearance', allow_zero=True)
        land, under_lip = [], []
        for i, (p, q) in enumerate(zip(edge, cover[-1])):
            length = math.dist(p, q)
            if not laps[i] < length:
                raise ValueError('overlap must fit inside the adjacent cover span')
            base = tuple(x-(top[i]+gaps[i])*n for x, n in zip(p, directions[i]))
            if gaps[i] > 0:
                underside = tuple(x-top[i]*n for x, n in zip(p, directions[i]))
                inner, receiving = _mesh_precision((underside, base))
                if sum((x-y)*n for x, y, n in zip(inner, receiving, directions[i])) <= 0:
                    raise ValueError('positive clearance collapses at Blender mesh precision')
            under_lip.append(base)
            land.append(tuple(b+(y-x)*(laps[i]/length) for b, x, y in zip(base, p, q)))
        a = _closed_strip((*cover, edge), directions, top,
                          [('interface:lip', len(cover), False), ('interface:underside', len(cover), True)], cyclic)
        b = _closed_strip((land, under_lip, *seat), directions, bottom,
                          [('interface:underlap', 0, False), ('interface:underlip', 1, False)], cyclic)
    except (TypeError, OverflowError) as exc:
        raise ValueError('shell sections require finite coordinates and matching station lengths') from exc
    first = _create_mesh(cover_name, *a)
    try:
        second = _create_mesh(seat_name, *b)
    except Exception:
        import bpy
        mesh = first.data
        bpy.data.objects.remove(first, do_unlink=True)
        bpy.data.meshes.remove(mesh)
        raise
    return first, second


def _difference(a, b):
    return tuple(x-y for x, y in zip(a, b))


def _dot3(a, b):
    return math.fsum(x*y for x, y in zip(a, b))


def _cross3(a, b):
    return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])


def _linear3(matrix, point):
    return tuple(_dot3(row[:3], point) for row in matrix[:3])


def _world3(matrix, point):
    return tuple(math.fsum((v, matrix[k][3])) for k, v in enumerate(_linear3(matrix, point)))


def _cycle(face):
    return min(face[i:]+face[:i] for i in range(len(face)))


def _interface_part(obj, role):
    import bpy
    if (not isinstance(obj, bpy.types.Object) or obj.type != 'MESH'
            or obj.name not in bpy.context.scene.objects or obj.mode != 'OBJECT'
            or bpy.context.mode != 'OBJECT' or not obj.is_editable or not obj.data.is_editable):
        raise ValueError('interface editing needs editable scene meshes in object mode')
    if obj.data.users != 1 or obj.data.shape_keys is not None:
        raise ValueError('interface editing needs single-user mesh data without shape keys')
    matrix = tuple(tuple(row) for row in obj.matrix_world)
    if any(not math.isfinite(v) for row in matrix for v in row) or matrix[3] != (0., 0., 0., 1.):
        raise ValueError('interface world transforms must be finite and affine')
    a, b, c = (row[:3] for row in matrix[:3])
    columns = (_cross3(b, c), _cross3(c, a), _cross3(a, b))
    determinant = _dot3(a, columns[0])
    if not math.isfinite(determinant) or determinant <= 0:
        raise ValueError('interface editing requires invertible, non-reflected world transforms')
    inverse = tuple(tuple(column[i]/determinant for column in columns) for i in range(3))
    if any(not math.isfinite(v) for row in inverse for v in row):
        raise ValueError('interface inverse exceeds the numeric range')
    original = [tuple(v.co) for v in obj.data.vertices]
    points = [_world3(matrix, p) for p in original]
    if any(not math.isfinite(v) for p in points for v in p):
        raise ValueError('interface cage coordinates must be finite')
    groups = {g.name: {v.index for v in obj.data.vertices
                      if any(w.group == g.index and w.weight > 0 for w in v.groups)}
              for g in obj.vertex_groups if g.name.startswith(('section:', 'interface:'))}
    names = {name for name in groups if name.startswith('section:')}
    count = len(names)
    if count < 2 or names != {f'section:{i}' for i in range(count)}:
        raise ValueError('interface editing needs the saved paired-strip section groups')
    width, remainder = divmod(len(original), 2*count)
    if remainder or width < (2 if role == 'cover' else 3):
        raise ValueError('paired-strip vertex layout has changed')
    size = count*width
    for s in range(count):
        expected = {layer+s*width+r for layer in (0, size) for r in range(width)}
        if groups[f'section:{s}'] != expected:
            raise ValueError('paired-strip section correspondence has changed')
    selected = ({'interface:lip': (width-1, 0), 'interface:underside': (width-1, size)}
                if role == 'cover' else {'interface:underlap': (0, 0), 'interface:underlip': (1, 0)})
    for name, (rail, layer) in selected.items():
        if groups.get(name) != {layer+s*width+rail for s in range(count)}:
            raise ValueError('paired-strip interface correspondence has changed')
    actual = {_cycle(tuple(face.vertices)) for face in obj.data.polygons}
    cyclic = None
    for closed in (False, True):
        if closed and count < 3:
            continue
        faces = _strip_faces(count, width, closed)
        if (len(actual) == len(obj.data.polygons) == len(faces)
                and actual in ({_cycle(f) for f in faces}, {_cycle(f[::-1]) for f in faces})):
            cyclic = closed
            break
    if cyclic is None:
        raise ValueError('paired-strip topology or winding has changed')
    return dict(obj=obj, matrix=matrix, inverse=inverse, original=original, points=points,
                count=count, width=width, size=size, cyclic=cyclic)


def _interface_dimensions(cover, seat, tolerance):
    directions, top, bottom, laps, gaps = [], [], [], [], []
    for s in range(cover['count']):
        ci, si = s*cover['width']+cover['width']-1, s*seat['width']+1
        p, q = cover['points'][ci], cover['points'][ci-1]
        underside = cover['points'][ci+cover['size']]
        receiving, land = seat['points'][si], seat['points'][si-1]
        vector = _difference(p, underside)
        thickness = math.hypot(*vector)
        if thickness <= 0 or not math.isfinite(thickness):
            raise ValueError('cover thickness direction is undefined')
        normal = tuple(v/thickness for v in vector)
        back = seat['points'][si+seat['size']]
        seat_thickness = _dot3(_difference(receiving, back), normal)
        gap = _dot3(_difference(underside, receiving), normal)
        span = _difference(q, p)
        span_length = math.hypot(*span)
        if span_length == 0:
            raise ValueError('cover last span is collapsed')
        along = tuple(v/span_length for v in span)
        overlap = _dot3(_difference(land, receiving), along)
        if seat_thickness <= 0 or gap < -tolerance or not 0 < overlap < span_length:
            raise ValueError('current interface has invalid thickness, clearance or overlap')
        directions.append(normal)
        top.append(thickness)
        bottom.append(seat_thickness)
        laps.append(overlap)
        gaps.append(max(0., gap))
    _check_interface(cover, seat, directions, top, bottom, laps, gaps, tolerance)
    return directions, top, bottom, laps, gaps


def _check_interface(cover, seat, directions, top, bottom, laps, gaps, tolerance):
    """Check native station relationships and local quads, not global collisions."""
    maximum = 0.
    for part, thicknesses in ((cover, top), (seat, bottom)):
        points, width, size = part['points'], part['width'], part['size']
        for s, normal in enumerate(directions):
            for r in range(width):
                index = s*width+r
                wanted = tuple(p-thicknesses[s]*n for p, n in zip(points[index], normal))
                error = math.dist(wanted, points[index+size])
                wall = _difference(points[index], points[index+size])
                maximum = max(maximum, error, abs(_dot3(wall, normal)-thicknesses[s]),
                              math.dist(wall, tuple(thicknesses[s]*n for n in normal)))
        faces = _strip_faces(part['count'], width, part['cyclic'])
        orientation = None
        for face in faces[:(part['count'] if part['cyclic'] else part['count']-1)*(width-1)]:
            outward = _outward_winding(points, face, directions, width)
            if orientation is None:
                orientation = outward
            if outward != orientation or _outward_winding(points[size:], face, directions, width) != orientation:
                raise ValueError('edited strip folds or reverses its outward direction')
        if part.get('orientation', orientation) != orientation:
            raise ValueError('interface edit would reverse the existing skin orientation')
        part['orientation'] = orientation
        for face in faces:
            _quad_geometry(points, face)
    for s, normal in enumerate(directions):
        ci, si = s*cover['width']+cover['width']-1, s*seat['width']+1
        p, q = cover['points'][ci], cover['points'][ci-1]
        span = _difference(q, p)
        length = math.hypot(*span)
        if not 0 < laps[s] < length:
            raise ValueError('overlap must fit inside the edited cover span')
        base = tuple(x-(top[s]+gaps[s])*n for x, n in zip(p, normal))
        land = tuple(x+v*laps[s]/length for x, v in zip(base, span))
        maximum = max(maximum, math.dist(base, seat['points'][si]),
                      math.dist(land, seat['points'][si-1]))
        gap_vector = _difference(cover['points'][ci+cover['size']], seat['points'][si])
        lap_vector = _difference(seat['points'][si-1], seat['points'][si])
        along = tuple(v/length for v in span)
        realized_gap = _dot3(gap_vector, normal)
        maximum = max(maximum, abs(realized_gap-gaps[s]), abs(_dot3(lap_vector, along)-laps[s]),
                      math.dist(gap_vector, tuple(gaps[s]*n for n in normal)),
                      math.dist(lap_vector, tuple(laps[s]*v for v in along)))
        if gaps[s] > 0 and realized_gap <= 0:
            raise ValueError('positive clearance collapses at native mesh precision')
    if not math.isfinite(maximum) or maximum > tolerance:
        raise ValueError('paired strips do not satisfy their station dimensions within tolerance')
    return maximum


def _refresh_interface(cover, seat):
    import bpy
    cover.data.update()
    seat.data.update()
    bpy.context.view_layer.update()


def edit_lapped_shells(cover, seat, *, lip=None, outward=None, cover_thickness=None,
                       seat_thickness=None, overlap=None, clearance=None, sections=None,
                       tolerance=1e-5):
    """Edit an ordinary saved ``build_lapped_shells`` pair in place.

    Retain its section/interface groups and sparse strip topology. No saved
    constructor parameters or controller objects are needed. ``sections`` is a
    sequence of distinct section indices; omit it for all sections. ``lip`` is
    one target WORLD position per selected section, in that order. ``outward``
    is one world direction or one per selected section. Thickness, overlap and
    clearance are world lengths, each a scalar or one per selected section.
    Omitted values are measured from the currently compatible pair.

    Move the cover lip and its underside together with the receiving underlip
    and underlap. Keep all other exterior rails exact. Changing thickness or
    outward additionally updates the selected sections' inner skin; it does
    not reshape their other exterior points. Unselected sections remain exact.
    Local native edits remain supported while the strip correspondence and
    per-section thickness/interface relations remain intact. Reject ambiguous
    or incompatible input instead of guessing or repairing correspondence.

    Operates on world-space BASIS cages. Preserve topology, object/data identity,
    UVs, materials, attributes, vertex groups, modifiers, parents and context.
    Positive-determinant nonuniform transforms and parents are supported;
    reflected/singular transforms, shared mesh data and shape keys reject.
    Modifiers are retained, not inverted or evaluated for the dimension claim.
    Dimensions and clearance hold at authored stations within ``tolerance``;
    inspect the faces between stations and the evaluated assembly for overlap.

    Validate and quantize both proposals before writing either mesh. Failed
    updates restore both original cages. No global collision, curvature, pose
    clearance or source-fidelity guarantee follows from a successful edit.
    """
    import bpy
    if cover is seat:
        raise ValueError('interface editing needs two different mesh objects')
    try:
        tolerance = _station_values(tolerance, 1, 'tolerance')[0]
    except (TypeError, OverflowError) as exc:
        raise ValueError('tolerance must be a finite positive world distance') from exc
    bpy.context.view_layer.update()
    try:
        parts = [_interface_part(cover, 'cover'), _interface_part(seat, 'seat')]
        first, second = parts
        if first['count'] != second['count'] or first['cyclic'] != second['cyclic']:
            raise ValueError('paired strips need corresponding sections and closure')
        count = first['count']
        indices = tuple(range(count)) if sections is None else tuple(sections)
        if (not indices or len(set(indices)) != len(indices)
                or any(isinstance(s, bool) or not isinstance(s, Integral) or not 0 <= s < count for s in indices)):
            raise ValueError('sections must be distinct existing section indices')
        directions, top, bottom, laps, gaps = _interface_dimensions(first, second, tolerance)
        targets = None if lip is None else tuple(_point(p) for p in lip)
        if targets is not None and len(targets) != len(indices):
            raise ValueError('lip needs one world point per selected section')
        if outward is not None:
            vectors = tuple(outward)
            if len(vectors) == 3 and all(isinstance(v, Real) for v in vectors):
                vectors = (vectors,)*len(indices)
            if len(vectors) != len(indices):
                raise ValueError('outward needs one direction per selected section')
            for s, value in zip(indices, vectors):
                vector = _point(value)
                length = math.hypot(*vector)
                if length == 0 or not math.isfinite(length):
                    raise ValueError('outward directions must be nonzero and finite')
                directions[s] = tuple(v/length for v in vector)
        for supplied, values, name, zero in ((cover_thickness, top, 'cover thickness', False),
                (seat_thickness, bottom, 'seat thickness', False), (overlap, laps, 'overlap', False),
                (clearance, gaps, 'clearance', True)):
            if supplied is not None:
                for s, value in zip(indices, _station_values(supplied, len(indices), name, allow_zero=zero)):
                    values[s] = value
        requested = [dict(), dict()]
        for j, s in enumerate(indices):
            cw, sw = first['width'], second['width']
            ci, si = s*cw+cw-1, s*sw+1
            p = targets[j] if targets is not None else first['points'][ci]
            normal = directions[s]
            cover_changed = targets is not None or outward is not None or cover_thickness is not None
            seat_changed = cover_changed or clearance is not None
            if targets is not None:
                requested[0][ci] = p
            if cover_changed:
                requested[0][ci+first['size']] = tuple(x-top[s]*n for x, n in zip(p, normal))
            if outward is not None or cover_thickness is not None:
                for r in range(cw-1):
                    index = s*cw+r
                    requested[0][index+first['size']] = tuple(x-top[s]*n for x, n in zip(first['points'][index], normal))
            base = tuple(x-(top[s]+gaps[s])*n for x, n in zip(p, normal))
            span = _difference(first['points'][ci-1], p)
            length = math.hypot(*span)
            if not 0 < laps[s] < length:
                raise ValueError('overlap must fit inside the edited cover span')
            if seat_changed:
                requested[1][si] = base
            if seat_changed or overlap is not None:
                requested[1][si-1] = tuple(x+v*laps[s]/length for x, v in zip(base, span))
            for r in range(sw):
                index = s*sw+r
                if index in requested[1] or outward is not None or seat_thickness is not None:
                    outer = requested[1].get(index, second['points'][index])
                    requested[1][index+second['size']] = tuple(x-bottom[s]*n for x, n in zip(outer, normal))
        maximum_storage_error = 0.
        for part, desired in zip(parts, requested):
            candidate = {}
            points = list(part['points'])
            for index, wanted in desired.items():
                delta = _linear3(part['inverse'], _difference(wanted, part['points'][index]))
                local = tuple(math.fsum((v, d)) for v, d in zip(part['original'][index], delta))
                stored = _mesh_precision((local,))[0]
                realized = _world3(part['matrix'], stored)
                error = math.dist(wanted, realized)
                if not math.isfinite(error) or error > tolerance:
                    raise ValueError('interface edit exceeds native coordinate precision at the requested tolerance')
                maximum_storage_error = max(maximum_storage_error, error)
                candidate[index] = stored
                points[index] = realized
            part['candidate'] = candidate
            part['points'] = points
        maximum_interface_error = _check_interface(first, second, directions, top, bottom, laps, gaps, tolerance)
    except (TypeError, OverflowError, ZeroDivisionError) as exc:
        raise ValueError('interface inputs exceed the supported numeric or correspondence range') from exc
    changed = [{i: p for i, p in part['candidate'].items() if p != part['original'][i]} for part in parts]
    try:
        for part, coordinates in zip(parts, changed):
            for index, point in coordinates.items():
                part['obj'].data.vertices[index].co = point
        if any(changed):
            _refresh_interface(cover, seat)
        for part in parts:
            if tuple(tuple(row) for row in part['obj'].matrix_world) != part['matrix']:
                raise ValueError('interface edit changed its world frame through a scene dependency')
            for v in part['obj'].data.vertices:
                if tuple(v.co) != part['candidate'].get(v.index, part['original'][v.index]):
                    raise ValueError('native update changed the proposed cage or protected coordinates')
    except BaseException:
        for part in parts:
            for index, point in enumerate(part['original']):
                part['obj'].data.vertices[index].co = point
        try:
            _refresh_interface(cover, seat)
        except Exception:
            pass
        raise
    return {'cover': cover.name, 'seat': seat.name, 'sections': list(indices),
            'changedVertices': [len(values) for values in changed],
            'maxStorageError': maximum_storage_error, 'maxInterfaceError': maximum_interface_error,
            'status': 'changed' if any(changed) else 'no-effect',
            'scope': 'world-space paired-strip basis cages; station dimensions only; no global collision guarantee'}
