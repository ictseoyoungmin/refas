"""Fit authored terminal support pads to identified planar lands on a native cage."""
from math import isfinite
from numbers import Integral

from surface_mount import _mesh_object, _number, _unit


def _face(mesh, index):
    if isinstance(index, bool) or not isinstance(index, Integral) or not 0 <= index < len(mesh.polygons):
        raise ValueError('select existing polygon indices on the two base cages')
    return mesh.polygons[index]


def _convex(points, normal, epsilon):
    """Return inward edge half-spaces of a convex planar polygon in world units."""
    from mathutils import Vector
    center = sum(points, Vector()) / len(points)
    if any(abs((p - center).dot(normal)) > epsilon for p in points):
        raise ValueError('split a nonplanar land or pad into separately authored planar faces')
    bounds = []
    for start, end in zip(points, points[1:] + points[:1]):
        inward = normal.cross(end - start)
        if inward.length <= epsilon:
            raise ValueError('a face edge is too small to resolve')
        inward.normalize()
        if (center - start).dot(inward) < 0:
            inward.negate()
        if ((center - start).dot(inward) <= epsilon or
                any((p - start).dot(inward) < -epsilon for p in points)):
            raise ValueError('use a convex planar footprint with a resolvable interior')
        bounds.append((start, inward))
    return bounds


def seat_support_faces(shell, host, *, face_pairs, direction, max_travel):
    """Extend or trim only named terminal caps along a world-space direction.

    Each (shell face, host face) pair names a modeled pad end and its convex
    planar land. The outward pad direction and host outward normal must oppose
    one another. The complete projected cap must fit inside the selected land.
    Neighbouring shoulder vertices, exterior cage, UVs and topology stay fixed.
    Use on base cages before modifiers or rig deformation, then inspect the
    finished assembly. Unselected scene geometry and motion are outside this fit.
    """
    import bpy
    from collections import defaultdict

    bpy.context.view_layer.update()
    for obj in (shell, host):
        _mesh_object(obj, 'cage')
        if obj.data.shape_keys or any(m.show_viewport or m.show_render for m in obj.modifiers):
            raise ValueError('fit undeformed base cages before adding finishing or rig modifiers')
    if (shell == host or shell.data.users != 1 or shell.data.library or
            not shell.data.is_editable):
        raise ValueError('use a distinct editable single-user shell cage')
    axis = _unit(direction, 'direction')
    travel = _number(max_travel, 'max_travel')
    if travel <= 0:
        raise ValueError('max_travel must be positive')
    pairs = list(face_pairs)
    if not pairs:
        raise ValueError('select at least one pad and land')

    part, target = shell.data, host.data
    sh = shell.matrix_world.to_3x3()
    land = host.matrix_world.to_3x3()
    if any(not isfinite(t.determinant()) or t.determinant() == 0 for t in (sh, land)):
        raise ValueError('cage transforms must be nonsingular')
    inverse = sh.inverted()
    host_normals = land.inverted().transposed()
    shell_normals = inverse.transposed()
    delta_origin = shell.matrix_world.translation - host.matrix_world.translation
    coords = [sh @ p.co + delta_origin for p in part.vertices]
    # Work relative to the host and allow for the accuracy of the stored
    # transforms and coordinates when the cages are far from the origin.
    size = max(1e-3, max(abs(c) for obj in (shell, host) for c in obj.matrix_world.translation),
               max((abs(c) for p in coords for c in p), default=0.0))
    epsilon = max(1e-8, size * 2**-21)
    if travel <= epsilon:
        raise ValueError('the travel bound is below cage precision')

    edges = defaultdict(list)
    neighbors = defaultdict(set)
    for face in part.polygons:
        ring = list(face.vertices)
        for a, b in zip(ring, ring[1:] + ring[:1]):
            edges[min(a, b), max(a, b)].append((a, b))
            neighbors[a].add(b)
            neighbors[b].add(a)

    result = {}
    shoulders = set()
    for source, receiving in pairs:
        cap, bed = _face(part, source), _face(target, receiving)
        ring = list(cap.vertices)
        cap_ids = set(ring)
        if result.keys() & cap_ids:
            raise ValueError('each terminal pad needs a distinct perimeter')
        exterior = (shell_normals @ cap.normal).normalized()
        normal = (host_normals @ bed.normal).normalized()
        cosine = normal.dot(axis)
        if exterior.dot(axis) <= 1e-3 or cosine >= -1e-3:
            raise ValueError('direction must point out of the cap and into the receiving land')
        old = [coords[i] for i in ring]
        bed_points = [land @ target.vertices[i].co for i in bed.vertices]
        tol = max(epsilon, max(abs(c) for p in bed_points for c in p) * 2**-21)
        _convex(old, exterior, tol)
        bounds = _convex(bed_points, normal, tol)
        for a, b in zip(ring, ring[1:] + ring[:1]):
            if sorted(edges[min(a, b), max(a, b)]) != sorted(((a, b), (b, a))):
                raise ValueError('a terminal cap must share a wound edge with each side wall')
        for i in ring:
            depth = (bed_points[0] - coords[i]).dot(normal) / cosine
            if not isfinite(depth) or abs(depth) > travel:
                raise ValueError('the selected land exceeds max_travel')
            new = coords[i] + axis * depth
            if any((new - start).dot(inward) < -tol for start, inward in bounds):
                raise ValueError('the projected pad leaves its selected receiving face')
            adjacent = neighbors[i] - cap_ids
            if not adjacent or any(min((p - coords[j]).dot(axis) for p in (coords[i], new)) <= tol
                                   for j in adjacent):
                raise ValueError('the fitted cap would cross a shoulder or has no stand-off')
            shoulders.update(adjacent)
            # A local displacement preserves the original transverse cage
            # coordinates, including when the two objects have different TRS.
            candidate = part.vertices[i].co + inverse @ (axis * depth)
            realized = sh @ candidate + delta_origin
            if (any(not isfinite(c) for c in candidate) or (realized - new).length > tol or
                    abs((realized - bed_points[0]).dot(normal)) > tol):
                raise ValueError('the selected fit exceeds native coordinate precision')
            result[i] = candidate
    if shoulders & result.keys():
        raise ValueError('a selected cap cannot also serve as another pad shoulder')

    saved = {i: part.vertices[i].co.copy() for i in result}
    try:
        for i, value in result.items():
            part.vertices[i].co = value
        part.update()
    except Exception:
        for i, value in saved.items():
            part.vertices[i].co = value
        part.update()
        raise
    return tuple(sorted(result))
