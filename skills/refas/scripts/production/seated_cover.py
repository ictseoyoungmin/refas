"""Cut a blind cover pocket into a native cage and retain its original patch as a lid."""
import math
from numbers import Integral

from surface_mount import _mesh_object, _number, _unit


def _patch(bm, indices, axis):
    bm.faces.ensure_lookup_table()
    if not indices or any(isinstance(i, bool) or not isinstance(i, Integral) or
                          not 0 <= i < len(bm.faces) for i in indices) or len(indices) != len(set(indices)):
        raise ValueError('faces must identify distinct existing cage faces')
    faces = [bm.faces[i] for i in indices]
    selected = set(faces)
    edges = {e for f in faces for e in f.edges}
    if any(not e.is_manifold or not e.is_contiguous for e in edges):
        raise ValueError('cut the footprint inside consistently wound receiving faces')
    boundary = {e for e in edges if sum(f in selected for f in e.link_faces) == 1}
    neighbors = {f for e in boundary for f in e.link_faces if f not in selected}
    if any(f.normal.dot(axis) <= 1e-4 for f in selected | neighbors):
        raise ValueError('the footprint and its surrounding skin must face the opening axis')
    vertices = {v for f in faces for v in f.verts}
    if (len(vertices) - len(edges) + len(faces) != 1 or not boundary or
            any(sum(e in boundary for e in v.link_edges) != 2 for v in {v for e in boundary for v in e.verts})):
        raise ValueError('the selected footprint needs one simple perimeter')
    visited, pending = {faces[0]}, [faces[0]]
    while pending:
        for e in pending.pop().edges:
            for f in e.link_faces:
                if f in selected and f not in visited:
                    pending.append(f)
                    visited.add(f)
    if len(visited) != len(faces):
        raise ValueError('select one connected footprint')
    return faces


def _simple_rim(faces, axis, tolerance):
    # Interior edges can meet at creases. Only unrelated perimeter segments
    # must stay apart in the opening plane, including at a narrow concavity.
    selected = set(faces)
    edges = {e for f in faces for e in f.edges if sum(x in selected for x in e.link_faces) == 1}
    u = axis.orthogonal().normalized()
    v = axis.cross(u)
    projected = {p: (p.co.dot(u), p.co.dot(v)) for e in edges for p in e.verts}
    segments = []
    for e in edges:
        a, b = (projected[p] for p in e.verts)
        segments.append((e, a, b, math.dist(a, b)))

    def side(a, b, c, length):
        determinant = (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])
        return 0 if abs(determinant) <= tolerance*length else (1 if determinant > 0 else -1)

    for i, (edge, a, b, length) in enumerate(segments):
        if length <= tolerance:
            raise ValueError('perimeter collapses in the opening direction')
        for other, c, d, length2 in segments[i+1:]:
            if any(p in other.verts for p in edge.verts):
                continue
            if any(max(a[k], b[k])+tolerance < min(c[k], d[k]) or
                   max(c[k], d[k])+tolerance < min(a[k], b[k]) for k in (0, 1)):
                continue
            if (side(a, b, c, length)*side(a, b, d, length) <= 0 and
                    side(c, d, a, length2)*side(c, d, b, length2) <= 0):
                raise ValueError('the cover perimeter crosses itself in the opening direction')


def _inset(bm, faces, distance, axis, tolerance):
    import bmesh
    ring = bmesh.ops.inset_region(bm, faces=faces, use_boundary=True, use_even_offset=True,
                                  use_interpolate=True, thickness=distance, depth=0)['faces']
    bm.normal_update()
    if not ring or any(f.normal.dot(axis) <= 1e-4 or f.calc_area() <= tolerance*tolerance
                       for f in [*faces, *ring]):
        raise ValueError('the inset folds or collapses the footprint; reduce its width')
    _simple_rim(faces, axis, tolerance)
    # Check every tessellated fold on the reduced patch and the bearing land.
    marked = set(faces) | set(ring)
    for a, b, c in bm.calc_loop_triangles():
        if a.face in marked and (b.vert.co-a.vert.co).cross(c.vert.co-a.vert.co).dot(axis) <= tolerance*tolerance:
            raise ValueError('inset edges cross or collapse in the opening direction')
    return ring


def _lower(bm, faces, displacement, keep_front=False):
    import bmesh
    edges = {e for f in faces for e in f.edges}
    new = bmesh.ops.extrude_face_region(bm, geom=[*faces, *edges], use_keep_orig=keep_front)['geom']
    verts = [v for v in new if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=verts, vec=displacement)
    return [f for f in new if isinstance(f, bmesh.types.BMFace)]


def _patch_copy(bm, faces):
    import bmesh
    bm.faces.index_update()
    copy = bm.copy()
    copy.faces.ensure_lookup_table()
    keep = {copy.faces[f.index] for f in faces}
    bmesh.ops.delete(copy, geom=[f for f in copy.faces if f not in keep], context='FACES')
    bmesh.ops.delete(copy, geom=[v for v in copy.verts if not v.link_faces], context='VERTS')
    return copy


def _planar(faces, tolerance):
    ref = faces[0]
    origin, normal = ref.verts[0].co, ref.normal
    return all(abs((v.co-origin).dot(normal)) <= tolerance for f in faces for v in f.verts)


def _matching_underface(hole, floor, lid, cap, land, axis, thickness, clearance, tolerance):
    """Copy the actual bearing triangles before dropping the central well floor."""
    import bmesh
    import bpy
    # Both rims are still on the same ledge, in exactly the same local coordinates.
    rim = {tuple(v.co): v for e in lid.edges if e.is_boundary for v in e.verts}
    _lower(lid, cap, axis*thickness, keep_front=True)
    bmesh.ops.delete(lid, geom=cap, context='FACES')
    bearing = _inset(hole, floor, land, axis, tolerance)
    # Opposite winding can select a different diagonal in a warped polygon.
    # Freeze those facets once for both mating sides and for the well floor.
    for patch in (bearing, floor):
        warped = [f for f in patch if len(f.verts) > 3 and not _planar([f], tolerance)]
        if warped:
            flat = [f for f in patch if f not in warped]
            patch[:] = flat + bmesh.ops.triangulate(hole, faces=warped)['faces']
    underside = set(floor) | set(bearing)
    # Blender's Python BMesh bridge cannot duplicate faces into a second
    # BMesh. A transient native mesh transfers UV corners and deform weights.
    back = _patch_copy(hole, underside)
    transfer = bpy.data.meshes.new('Cover bearing transfer')
    try:
        boundary = {tuple(v.co) for e in back.edges if e.is_boundary for v in e.verts}
        if boundary != rim.keys():
            raise ValueError('the bearing and lid lost their common perimeter')
        existing = set(lid.verts)
        back.to_mesh(transfer)
        lid.from_mesh(transfer)
        imported = {tuple(v.co): v for v in lid.verts if v not in existing}
        bmesh.ops.weld_verts(lid, targetmap={imported[p]: rim[p] for p in boundary})
    finally:
        back.free()
        bpy.data.meshes.remove(transfer)
    if clearance:
        bmesh.ops.translate(lid, verts=list(lid.verts), vec=axis*clearance)


def _check_depth(bm, faces, axis, depth, tolerance):
    from mathutils.bvhtree import BVHTree
    selected = set(faces)
    bm.verts.index_update()
    rest = [tuple(v.index for v in f.verts) for f in bm.faces if f not in selected]
    tree = BVHTree.FromPolygons([v.co for v in bm.verts], rest)
    for tri in bm.calc_loop_triangles():
        if tri[0].face not in selected:
            continue
        points = [l.vert.co for l in tri]
        center = sum(points[1:], points[0].copy()) / 3
        for p in (center, *(v.lerp(center, .001) for v in points)):
            if tree.ray_cast(p, -axis, depth+tolerance)[0] is not None:
                raise ValueError('the requested blind pocket reaches another cage surface')


def cut_seated_cover(host, name, *, faces, axis, seam, thickness, land, pocket_depth, clearance=0):
    """Cut a recessed ledge into host and return a separate closed, flush lid.

    Select a connected disk of front-facing cage faces surrounded by retained
    skin. Its perimeter is the pocket mouth. Inset the lid by ``seam`` in the
    skin, then form a bearing strip of ``land`` inside that rim. The ledge is
    ``thickness + clearance`` below the skin along the mesh-local opening axis.
    ``pocket_depth`` is the total depth to the well floor, beyond that ledge.
    Folded seats and lid undersides share their actual bearing facets.
    Positive lengths are mesh-local. The opening follows a pre-cut footprint.
    Use direct open topology for a through-vent. Folded, textured surfaces keep
    their original top faces; map newly exposed wall UVs for their finish.
    Checks cover the cage and sampled depth, not final modifiers or swept fit.
    """
    import bpy
    import bmesh
    _mesh_object(host, 'host')
    data = host.data
    if (not host.is_editable or data.shape_keys or data.has_custom_normals or data.animation_data or
            any(m.type not in {'ARMATURE', 'BEVEL', 'WEIGHTED_NORMAL'} for m in host.modifiers)):
        raise ValueError('use an editable cage before shape keys, custom normals or index-dependent modifiers')
    if (not isinstance(name, str) or not name.strip() or len(name.encode('utf-8')) > 63 or
            name in bpy.data.objects):
        raise ValueError('the cover needs a new native object name of at most 63 UTF-8 bytes')
    direction = _unit(axis, 'mesh-local opening axis')
    seam, thickness, land, depth, clearance = [_number(v, s) for v, s in (
        (seam, 'seam'), (thickness, 'thickness'), (land, 'land'),
        (pocket_depth, 'pocket depth'), (clearance, 'clearance'))]
    hole = bmesh.new()
    lid = None
    candidate = panel = obj = None
    try:
        hole.from_mesh(data)
        hole.normal_update()
        indices = tuple(faces)
        footprint = _patch(hole, indices, direction)
        magnitude = max(abs(c) for f in footprint for v in f.verts for c in v.co)
        tolerance = max(1e-12, max(magnitude, depth) * 2**-21)
        if (min(seam, thickness, land, depth-thickness-clearance) <= tolerance or
                clearance < 0 or 0 < clearance <= tolerance):
            raise ValueError('the seam, land, wall, well and positive clearance must survive cage precision')
        _simple_rim(footprint, direction, tolerance)
        _check_depth(hole, footprint, direction, depth, tolerance)
        gap = thickness+clearance
        if _planar(footprint, tolerance):
            lid = _patch_copy(hole, footprint)
            cap = list(lid.faces)
            rim = _inset(lid, cap, seam, direction, tolerance)
            bmesh.ops.delete(lid, geom=rim, context='FACES')
            _lower(lid, cap, -direction*thickness, keep_front=True)
            floor = _lower(hole, footprint, -direction*gap)
            _inset(hole, floor, seam+land, direction, tolerance)
        else:
            floor = _lower(hole, footprint, -direction*gap)
            _inset(hole, floor, seam, direction, tolerance)
            lid = _patch_copy(hole, floor)
            _matching_underface(hole, floor, lid, list(lid.faces), land, direction, thickness, clearance, tolerance)
        bmesh.ops.recalc_face_normals(lid, faces=list(lid.faces))
        if any(not e.is_manifold or not e.is_contiguous for e in lid.edges) or lid.calc_volume(signed=True) <= 0:
            raise ValueError('the requested cover is not a consistent closed volume')
        _lower(hole, floor, -direction*(depth-gap))
        hole.normal_update()
        # Material slots, UV layers and named deform groups belong to the
        # copied native data/object. Link only after both cages are complete.
        candidate = data.copy()
        panel = data.copy()
        hole.to_mesh(candidate)
        lid.to_mesh(panel)
        candidate.update()
        panel.update()
        obj = host.copy()
        obj.name = name
        panel.name = name
        obj.data = panel
        for collection in host.users_collection:
            collection.objects.link(obj)
        host.data = candidate
    except Exception:
        if obj is not None:
            bpy.data.objects.remove(obj, do_unlink=True)
        for mesh in (panel, candidate):
            if mesh is not None and not mesh.users:
                bpy.data.meshes.remove(mesh)
        raise
    finally:
        if lid is not None:
            lid.free()
        hole.free()
    if not data.users:
        old_name = data.name
        bpy.data.meshes.remove(data)
        candidate.name = old_name
    return obj
