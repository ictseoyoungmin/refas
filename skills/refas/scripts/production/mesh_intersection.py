"""Read-only, bounded intersection observations on evaluated native surfaces.

The broad phase only selects candidates. Float64 triangle predicates distinguish
positive-length crossings and positive-area coplanar overlaps from point/edge
contact. Closed, consistently wound surfaces additionally support oriented-volume
containment (including oppositely wound cavity shells). Results describe the
supplied objects at one evaluated pose, never continuous motion or design intent.
"""
from __future__ import annotations

from collections import defaultdict
import math

try:
    from . import mesh_audit as _audit
except ImportError:
    import mesh_audit as _audit


_SUBTYPES = {"crossing", "coplanar-overlap", "containment", "self-intersection"}


def _sub(a, b):
    return (a[0]-b[0], a[1]-b[1], a[2]-b[2])


def _add(a, b):
    return (a[0]+b[0], a[1]+b[1], a[2]+b[2])


def _mul(a, s):
    return (a[0]*s, a[1]*s, a[2]*s)


def _dot(a, b):
    return math.fsum(a[i]*b[i] for i in range(3))


def _cross(a, b):
    return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])


def _length(a):
    return math.sqrt(max(0.0, _dot(a, a)))


def _bounds(points):
    return (tuple(min(p[i] for p in points) for i in range(3)),
            tuple(max(p[i] for p in points) for i in range(3)))


def _shift_bounds(bounds, shift):
    return _add(bounds[0], shift), _add(bounds[1], shift)


def _overlap(a, b, epsilon):
    return all(a[0][i] <= b[1][i]+epsilon and b[0][i] <= a[1][i]+epsilon for i in range(3))


def _inside_bounds(point, bounds, epsilon=0.0):
    return all(bounds[0][i]-epsilon <= point[i] <= bounds[1][i]+epsilon for i in range(3))


class _Limit(Exception):
    pass


class _Budget:
    def __init__(self, maximum):
        self.maximum, self.used = maximum, 0

    def tick(self):
        if self.used >= self.maximum:
            raise _Limit()
        self.used += 1


def _tree(bounds, indices=None):
    indices = list(range(len(bounds))) if indices is None else indices
    if not indices:
        return None
    box = (tuple(min(bounds[j][0][i] for j in indices) for i in range(3)),
           tuple(max(bounds[j][1][i] for j in indices) for i in range(3)))
    if len(indices) <= 8:
        return box, indices, None, None
    axis = max(range(3), key=lambda i: box[1][i]-box[0][i])
    indices.sort(key=lambda j: bounds[j][0][axis]+bounds[j][1][axis])
    mid = len(indices)//2
    return box, None, _tree(bounds, indices[:mid]), _tree(bounds, indices[mid:])


def _candidate_triangles(a, b, shift, epsilon, same=False):
    """Traverse double-precision AABB trees, yielding each unordered self pair once."""
    pending = [(a, b)]
    while pending:
        x, y = pending.pop()
        if x is None or y is None or not _overlap(x[0], _shift_bounds(y[0], shift), epsilon):
            continue
        if same and x is y:
            if x[1] is not None:
                for n, i in enumerate(x[1]):
                    for j in x[1][n+1:]:
                        yield i, j
            else:
                pending.extend(((x[2], x[2]), (x[2], x[3]), (x[3], x[3])))
        elif x[1] is not None and y[1] is not None:
            for i in x[1]:
                for j in y[1]:
                    yield i, j
        elif y[1] is not None or (x[1] is None and _box_size(x[0]) >= _box_size(y[0])):
            pending.extend(((x[2], y), (x[3], y)))
        else:
            pending.extend(((x, y[2]), (x, y[3])))


def _box_size(box):
    return sum(box[1][i]-box[0][i] for i in range(3))


def _plane_cut(triangle, distances, epsilon):
    out = []
    for i, point in enumerate(triangle):
        if abs(distances[i]) <= epsilon:
            out.append(point)
        j = (i+1) % 3
        if distances[i]*distances[j] < 0 and abs(distances[i]) > epsilon and abs(distances[j]) > epsilon:
            fraction = distances[i]/(distances[i]-distances[j])
            out.append(_add(point, _mul(_sub(triangle[j], point), fraction)))
    unique = []
    for point in out:
        if not any(_length(_sub(point, other)) <= epsilon for other in unique):
            unique.append(point)
    return unique


def _edge_margin(point, triangle, normal):
    return min(_dot(_cross(_sub(triangle[(i+1)%3], triangle[i]), _sub(point, triangle[i])), normal)
               / max(_length(_sub(triangle[(i+1)%3], triangle[i])), 1e-300) for i in range(3))


def _coplanar_polygon(a, b, normal, epsilon):
    axis = max(range(3), key=lambda i: abs(normal[i]))
    axes = [i for i in range(3) if i != axis]

    def turn(p, q, r):
        return ((q[axes[0]]-p[axes[0]])*(r[axes[1]]-p[axes[1]])
                -(q[axes[1]]-p[axes[1]])*(r[axes[0]]-p[axes[0]]))

    orientation = 1 if turn(*b) >= 0 else -1
    polygon = list(a)
    for n, p in enumerate(b):
        q, clipped = b[(n+1)%3], []
        if not polygon:
            break
        for i, start in enumerate(polygon):
            end = polygon[(i+1)%len(polygon)]
            ds, de = orientation*turn(p, q, start), orientation*turn(p, q, end)
            inside_s, inside_e = ds >= -epsilon**2, de >= -epsilon**2
            if inside_s:
                clipped.append(start)
            if inside_s != inside_e and ds != de:
                clipped.append(_add(start, _mul(_sub(end, start), ds/(ds-de))))
        polygon = clipped
    if len(polygon) < 3:
        return [], 0.0
    area_vector = (0.0, 0.0, 0.0)
    for i in range(1, len(polygon)-1):
        area_vector = _add(area_vector, _cross(_sub(polygon[i], polygon[0]), _sub(polygon[i+1], polygon[0])))
    return polygon, _length(area_vector)/2


def _triangle_intersection(a, b, tolerance, error, normal_a=None, normal_b=None, epsilon=None):
    if normal_a is None or normal_b is None:
        na, nb = _cross(_sub(a[1], a[0]), _sub(a[2], a[0])), _cross(_sub(b[1], b[0]), _sub(b[2], b[0]))
        la, lb = _length(na), _length(nb)
        if min(la, lb) <= tolerance*tolerance*2:
            return None
        na, nb = _mul(na, 1/la), _mul(nb, 1/lb)
    else:
        na, nb = normal_a, normal_b
    da = [_dot(_sub(p, b[0]), nb) for p in a]
    db = [_dot(_sub(p, a[0]), na) for p in b]
    if epsilon is None:
        epsilon = max(tolerance, error, 1e-14*max(_length(_sub(p, a[0])) for p in (*a, *b)))
    if min(da) > epsilon or max(da) < -epsilon or min(db) > epsilon or max(db) < -epsilon:
        return None
    if max(abs(d) for d in (*da, *db)) <= epsilon:
        polygon, area = _coplanar_polygon(a, b, na, epsilon)
        perimeter = sum(_length(_sub(polygon[i], polygon[(i+1)%len(polygon)])) for i in range(len(polygon)))
        if area > max(tolerance*tolerance, tolerance*perimeter/4):
            return {"kind": "coplanar-overlap", "polygon": polygon, "areaM2": area,
                    "opposedNormals": _dot(na, nb) < 0}
        return {"kind": "contact"}
    direction = _cross(na, nb)
    length = _length(direction)
    if length <= 1e-14:
        return {"kind": "indeterminate"}
    direction = _mul(direction, 1/length)
    ca, cb = _plane_cut(a, da, epsilon), _plane_cut(b, db, epsilon)
    if not ca or not cb:
        return None
    origin = ca[0]
    aa, bb = [_dot(_sub(p, origin), direction) for p in ca], [_dot(_sub(p, origin), direction) for p in cb]
    low, high = max(min(aa), min(bb)), min(max(aa), max(bb))
    if high < low-epsilon:
        return None
    if high-low <= tolerance:
        return {"kind": "contact"}
    segment = [_add(origin, _mul(direction, value)) for value in (low, high)]
    midpoint = _mul(_add(*segment), .5)
    # A shared topological edge is harmless. Crossing a triangle interior remains
    # a finding even when its partner's edge participates in the intersection.
    margin_a, margin_b = _edge_margin(midpoint, a, na), _edge_margin(midpoint, b, nb)
    return {"kind": "crossing", "segment": segment, "lengthM": high-low,
            "boundaryA": margin_a <= tolerance, "boundaryB": margin_b <= tolerance,
            "midpoint": midpoint}


def _shared_boundary_only(data, i, j, tolerance):
    """Prove adjacent triangles meet only on their shared edge.

    Noncoplanar triangles sharing a complete edge cannot intersect elsewhere.
    Coplanar triangles on opposite sides of that edge are also harmless. Retain
    same-side folds and duplicate faces for the ordinary area predicate. A
    shared-vertex pair is skipped only after a separating plane/edge proof.
    """
    first, second = data["triangles"][i][0], data["triangles"][j][0]
    common = set(first).intersection(second)
    if len(common) == 1:
        origin = data["vertices"][next(iter(common))]
        na,nb = data["triangleNormals"][i],data["triangleNormals"][j]
        if na is None or nb is None:
            return False
        da = [_dot(_sub(data["vertices"][v],origin),na) for v in second if v not in common]
        db = [_dot(_sub(data["vertices"][v],origin),nb) for v in first if v not in common]
        if any(min(values)>tolerance or max(values)<-tolerance for values in (da,db)):
            return True
        if max(abs(value) for value in da+db) <= tolerance:
            axis=max(range(3),key=lambda k:abs(na[k]));axes=[k for k in range(3) if k!=axis]
            def turn(p,q,r):
                return ((q[axes[0]]-p[axes[0]])*(r[axes[1]]-p[axes[1]])
                        -(q[axes[1]]-p[axes[1]])*(r[axes[0]]-p[axes[0]]))
            for one,two in ((first,second),(second,first)):
                triangle=[data["vertices"][v] for v in one]
                other=[data["vertices"][v] for v in two]
                sign=1 if turn(*triangle)>=0 else -1
                for n,p in enumerate(triangle):
                    q=triangle[(n+1)%3]
                    if max(sign*turn(p,q,r) for r in other) <= tolerance*_length(_sub(q,p)):
                        return True
        return False
    if len(common) != 2:
        return False
    e0, e1 = [data["vertices"][v] for v in sorted(common)]
    a = data["vertices"][next(v for v in first if v not in common)]
    b = data["vertices"][next(v for v in second if v not in common)]
    edge, da, db = _sub(e1,e0), _sub(a,e0), _sub(b,e0)
    ca, cb = _cross(edge,da), _cross(edge,db)
    if _dot(ca,cb) <= 0:
        return True
    products = [da[k]*cb[k] for k in range(3)]
    determinant = math.fsum(products)
    error = math.fsum(abs(v) for v in products)*2**-45
    return abs(determinant) > error


def _components(data, tolerance):
    triangles, vertices = data["triangles"], data["vertices"]
    parent = list(range(len(triangles)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    edges = defaultdict(list)
    for i, (indices, _) in enumerate(triangles):
        for a, b in zip(indices, indices[1:]+indices[:1]):
            edges[tuple(sorted((a,b)))].append((i, 1 if a < b else -1))
    data["edgeTriangles"] = {edge: [i for i,_ in uses] for edge,uses in edges.items()}
    for uses in edges.values():
        for i, _ in uses[1:]:
            x, y = root(uses[0][0]), root(i)
            parent[y] = x
    groups = defaultdict(list)
    for i in range(len(triangles)):
        groups[root(i)].append(i)
    components, lookup = [], {}
    for indices in sorted(groups.values(), key=lambda group: group[0]):
        index = len(components)
        for i in indices:
            lookup[i] = index
        used = sorted({v for i in indices for v in triangles[i][0]})
        box = _bounds([vertices[v] for v in used])
        components.append({"triangles": indices, "bounds": box, "closed": True, "winding": True,
                           "degenerate": False, "volume": 0.0})
    for uses in edges.values():
        component = components[lookup[uses[0][0]]]
        component["closed"] &= len(uses) == 2
        component["winding"] &= len(uses) == 2 and sum(u[1] for u in uses) == 0
    for i, (indices, _) in enumerate(triangles):
        a,b,c = [vertices[j] for j in indices]
        component = components[lookup[i]]
        component["degenerate"] |= _length(_cross(_sub(b,a), _sub(c,a))) <= tolerance*tolerance*2
        center = _mul(_add(*component["bounds"]), .5)
        component["volume"] += _dot(_sub(a,center), _cross(_sub(b,center), _sub(c,center)))/6
    return components, lookup


def _incident_straddles(data, triangle_index, point, plane_point, normal, shift, tolerance):
    """Resolve edge-on-face contact using the incident surface, not one triangle.

    A cap rim resting on a receiver has incident vertices on one side only.
    A triangulation diagonal crossed by another surface has incident vertices on
    both sides, so it remains a crossing even though each triangle ends there.
    """
    indices = data["triangles"][triangle_index][0]
    found = False
    for a,b in zip(indices,indices[1:]+indices[:1]):
        start,end = _add(data["vertices"][a],shift),_add(data["vertices"][b],shift)
        edge = _sub(end,start); length = _length(edge)
        if length <= tolerance:
            continue
        fraction = _dot(_sub(point,start),edge)/(length*length)
        distance = _length(_cross(edge,_sub(point,start)))/length
        if distance > tolerance*2 or not -tolerance/length <= fraction <= 1+tolerance/length:
            continue
        found = True
        distances = []
        for adjacent in data["edgeTriangles"].get(tuple(sorted((a,b))),()):
            for vertex in data["triangles"][adjacent][0]:
                if vertex not in (a,b):
                    position=_add(data["vertices"][vertex],shift)
                    distances.append(_dot(_sub(position,plane_point),normal))
        if distances and min(distances)<-tolerance and max(distances)>tolerance:
            return True
    return False if found else None


def _separating_support_plane(a, b, ia, ib, point, shift, tolerance, error, budget, checked, statistics):
    """Prove whole evaluated solids lie on opposite sides of a support plane.

    Two capped tubes can meet at a common rim while their incident faces each
    straddle the other's *infinite* plane. That is insufficient for penetration.
    Only an actual separating plane tested against every vertex can clear this
    ambiguous edge case. No material region or object pair is excluded by name.
    """
    if not a["volumeUsable"] or not b["volumeUsable"] or error >= tolerance/2:
        return None
    candidates=[]
    for data,index,offset in ((a,ia,(0,0,0)),(b,ib,shift)):
        indices=data["triangles"][index][0]
        adjacent={index}
        for u,v in zip(indices,indices[1:]+indices[:1]):
            start,end=_add(data["vertices"][u],offset),_add(data["vertices"][v],offset)
            edge=_sub(end,start);length=_length(edge)
            if length>tolerance and _length(_cross(edge,_sub(point,start)))/length <= tolerance*2:
                adjacent.update(data["edgeTriangles"].get(tuple(sorted((u,v))),()))
        for face in sorted(adjacent):
            key=(data["name"],face)
            normal=data["triangleNormals"][face]
            if key not in checked and normal is not None:
                checked.add(key)
                candidates.append((normal,_add(data["trianglePoints"][face][0],offset)))
    for normal,origin in candidates:
        statistics["supportPlaneTests"]+=1
        intervals=[];projection_error=0.0
        for data,offset in ((a,(0,0,0)),(b,shift)):
            low,high=math.inf,-math.inf
            for vertex in data["vertices"]:
                budget.tick()
                delta=_sub(_add(vertex,offset),origin)
                distance=_dot(delta,normal)
                projection_error=max(projection_error,math.fsum(abs(delta[k]*normal[k]) for k in range(3))*2**-46)
                low=min(low,distance);high=max(high,distance)
                # This solid already occupies both half-spaces: the plane cannot
                # separate the entire pair, so later vertices cannot rescue it.
                if low < -tolerance and high > tolerance:
                    break
            intervals.append((low,high))
            if low < -tolerance and high > tolerance:
                break
        if len(intervals)!=2:
            continue
        band=tolerance-error-projection_error
        if band<=0:
            continue
        (alo,ahi),(blo,bhi)=intervals
        opposite=((alo>=-band and bhi<=band and ahi>band and blo<-band)
                  or (blo>=-band and ahi<=band and bhi>band and alo<-band))
        # Each half-space has a tolerance band. Their combined overlap must
        # still fit ONE declared tolerance, never two independently added bands.
        interval_overlap=min(ahi,bhi)-max(alo,blo)
        if opposite and interval_overlap<=band:
            return {"normal":normal,"origin":origin,"intervalA":intervals[0],"intervalB":intervals[1]}
    return None


def _prepare(obj, depsgraph, meters_per_unit, tolerance):
    data = _audit._surface(obj, depsgraph, meters_per_unit)
    if data["calculationErrorBoundM"] > tolerance/4:
        raise ValueError("requested tolerance is below calculation precision")
    data["name"] = obj.name
    data["selfValidated"] = False
    data["trianglePoints"] = [tuple(data["vertices"][j] for j in indices) for indices,_ in data["triangles"]]
    data["triangleBounds"] = [_bounds(triangle) for triangle in data["trianglePoints"]]
    data["triangleNormals"] = []
    for triangle in data["trianglePoints"]:
        normal = _cross(_sub(triangle[1],triangle[0]),_sub(triangle[2],triangle[0]))
        length = _length(normal)
        if not math.isfinite(length):
            raise ValueError("evaluated triangle exceeds supported calculation scale")
        data["triangleNormals"].append(_mul(normal,1/length) if length>tolerance*tolerance*2 else None)
    data["tree"] = _tree(data["triangleBounds"])
    data["bounds"] = _bounds(data["vertices"]) if data["vertices"] else None
    data["components"], data["triangleComponents"] = _components(data, tolerance)
    largest = max(data["components"], key=lambda c: abs(c["volume"]), default={"volume": 0.0})
    data["orientationSign"] = 1 if largest["volume"] >= 0 else -1
    data["volumeUsable"] = bool(data["components"]) and all(c["closed"] and c["winding"] and not c["degenerate"]
                               for c in data["components"]) and abs(data["determinant"]) > 1e-30
    return data


def _relative_origin(a, b, meters_per_unit):
    # Subtract matrix translations before adding small cage-center offsets.
    return tuple(math.fsum([b["matrix"][i][3]-a["matrix"][i][3],
                           _dot(b["matrix"][i][:3], b["localOrigin"]),
                           -_dot(a["matrix"][i][:3], a["localOrigin"])])*meters_per_unit for i in range(3))


def _relative_error(a, b, meters_per_unit):
    return max(math.fsum([abs(b["matrix"][i][3]-a["matrix"][i][3]),
                         *[abs(b["matrix"][i][j]*b["localOrigin"][j]) for j in range(3)],
                         *[abs(a["matrix"][i][j]*a["localOrigin"][j]) for j in range(3)]])
               *meters_per_unit*2**-48 for i in range(3))


def _conservative_bounds(bounds, shift, error):
    # Global broad-phase coordinates may be far from this object. Enclose the
    # rounding/rebase uncertainty so distant objects cannot drop nearby pairs.
    return (tuple(math.nextafter(math.fsum((bounds[0][i],shift[i],-error)),-math.inf) for i in range(3)),
            tuple(math.nextafter(math.fsum((bounds[1][i],shift[i],error)),math.inf) for i in range(3)))


def _volume_point(point, target, budget, tolerance, indices=None):
    indices = range(len(target["trianglePoints"])) if indices is None else indices
    angles = []
    for index in indices:
        budget.tick()
        triangle = target["trianglePoints"][index]
        box = target["triangleBounds"][index]
        if _inside_bounds(point, box, tolerance):
            normal = _cross(_sub(triangle[1],triangle[0]), _sub(triangle[2],triangle[0]))
            nearest = _audit._closest_triangle(point, *triangle, normal)
            if _length(_sub(nearest,point)) <= tolerance:
                return None
        a,b,c = [_sub(p,point) for p in triangle]
        la,lb,lc = _length(a),_length(b),_length(c)
        numerator = _dot(a,_cross(b,c))
        denominator = la*lb*lc + _dot(a,b)*lc + _dot(b,c)*la + _dot(c,a)*lb
        angles.append(2*math.atan2(numerator, denominator))
    winding = math.fsum(angles)/(4*math.pi)
    nearest_integer = round(winding)
    if abs(winding-nearest_integer) > 1e-5:
        return None
    return nearest_integer != 0


def _allowances(values, names):
    if not isinstance(values, (tuple,list)):
        raise ValueError("allowed_contacts must be a list")
    result = []
    for value in values:
        if not isinstance(value,dict) or set(value) != {"objects","kinds","boundsM","reason"}:
            raise ValueError("each allowed contact requires only objects, kinds, boundsM and reason")
        objects, kinds, bounds, reason = (value[k] for k in ("objects","kinds","boundsM","reason"))
        if not isinstance(objects,(tuple,list)) or len(objects)!=2 or any(not isinstance(o,str) or o not in names for o in objects):
            raise ValueError("allowed contact objects must name two supplied objects")
        if not isinstance(kinds,(tuple,list)) or not kinds or any(k not in _SUBTYPES for k in kinds):
            raise ValueError("allowed contact kinds must explicitly name supported findings")
        if not isinstance(reason,str) or not reason.strip() or len(reason)>2000:
            raise ValueError("allowed contact needs a nonempty bounded reason")
        if not isinstance(bounds,dict) or set(bounds)!={"min","max"}:
            raise ValueError("allowed contact needs finite world-metre boundsM")
        if any(not isinstance(bounds[k],(tuple,list)) or len(bounds[k])!=3 for k in ("min","max")):
            raise ValueError("allowed contact boundsM must have three coordinates")
        low,high = [tuple(_audit._finite(x,"allowed contact coordinate") for x in bounds[k]) for k in ("min","max")]
        if any(low[i]>=high[i] for i in range(3)):
            raise ValueError("allowed contact boundsM must have positive extent on every axis")
        if not math.isfinite(sum((high[i]-low[i])*(high[i]-low[i]) for i in range(3))):
            raise ValueError("allowed contact boundsM exceed supported calculation scale")
        result.append({"objects":tuple(sorted(objects)),"kinds":set(kinds),"bounds":(low,high),"reason":reason})
    return result


def audit_intersections(objects, *, meters_per_unit, depsgraph=None, tolerance_m=1e-6,
                        max_details=16, max_tests=2000000, include_self=True,
                        allowed_contacts=(), focus_objects=None):
    """Observe all supplied object pairs, or focus objects against all neighbors.

    ``tolerance_m`` bounds resolvable intersection length/area and surface proximity,
    not mechanical tolerance. World AABB allowances acknowledge only complete
    intersection segments/polygons or the complete contained component, for an
    exact pair, kind and written reason. They never remove raw findings. Details
    are bounded per pair; counts remain complete unless the calculation budget
    ends. Open/invalid solids retain ``surfaceComplete`` but cannot return an
    overall clear/complete result without a valid solid interpretation.
    """
    meters_per_unit = _audit._finite(meters_per_unit,"meters_per_unit",positive=True)
    tolerance = _audit._finite(tolerance_m,"tolerance_m",positive=True)
    if not math.isfinite(tolerance*tolerance):
        raise ValueError("tolerance_m exceeds supported calculation scale")
    for value,name,maximum in ((max_details,"max_details",1000),(max_tests,"max_tests",100000000)):
        if isinstance(value,bool) or not isinstance(value,int) or not 1<=value<=maximum:
            raise ValueError(name+" is outside its supported integer range")
    if type(include_self) is not bool:
        raise ValueError("include_self must be boolean")
    objects = list(objects)
    names = [getattr(o,"name",None) for o in objects]
    if any(not isinstance(n,str) for n in names) or len(set(names))!=len(names):
        raise ValueError("objects must have distinct Blender object names")
    if focus_objects is not None and (not isinstance(focus_objects,(tuple,list,set)) or any(not isinstance(n,str) or n not in names for n in focus_objects)):
        raise ValueError("focus_objects must contain exact supplied object names")
    focus = set(names if focus_objects is None else focus_objects)
    if focus_objects is not None and not focus:
        raise ValueError("focus_objects must not be empty")
    allowances = _allowances(allowed_contacts,set(names))
    depsgraph = _audit._graph(depsgraph)
    meshes, unavailable, warnings = [], [], []
    volume_problems, surface_problems = [], []
    participating = set(focus)
    warning_count, unavailable_count = 0, 0
    unavailable_keys = set()
    complete = True

    def warn(value):
        nonlocal warning_count, complete
        warning_count += 1
        complete = False
        if len(warnings) < max_details:
            warnings.append(value)

    def no_volume(value):
        nonlocal unavailable_count
        key = (value.get("object"), value.get("against"), value["reason"])
        if key not in unavailable_keys:
            unavailable_keys.add(key)
            unavailable_count += 1
            if len(unavailable) < max_details:
                unavailable.append(value)
    for obj in sorted(objects,key=lambda o:o.name):
        try:
            data = _prepare(obj,depsgraph,meters_per_unit,tolerance)
            if data["calculationErrorBoundM"] > tolerance/4:
                raise ValueError("requested tolerance is below calculation precision")
            meshes.append(data)
            if not data["volumeUsable"]:
                volume_problems.append({"object":obj.name,"reason":"open, degenerate, empty, singular or inconsistently wound surface; solid containment unavailable"})
            if any(c["degenerate"] for c in data["components"]):
                surface_problems.append({"object":obj.name,"reason":"degenerate triangles excluded from surface predicates"})
        except (TypeError,ValueError) as error:
            complete=False
            warn({"object":obj.name,"reason":str(error)})
    pairs = {}
    contact_proofs=[]
    budget = _Budget(max_tests)
    budget_exhausted = False
    stats = {"objects":len(objects),"evaluatedObjects":len(meshes),"triangles":sum(len(d["triangles"]) for d in meshes),
             "candidateObjectPairs":0,"triangleTests":0,"containmentPointTests":0,"contactTrianglePairs":0,
             "findingCount":0,"allowedCount":0,"unallowedCount":0,
             "interObjectPairs":0,"selfObjects":0,"interTriangleTests":0,"selfTriangleTests":0,
             "supportPlaneTests":0,"supportPlaneContactPairs":0}

    def record(a,b,kind,witness,primitive):
        if kind == "self-intersection":
            a["volumeUsable"] = False
            no_volume({"object":a["name"],"reason":"self-intersecting surface; solid containment unavailable"})
            if a["name"] not in focus:
                return
        key=(a["name"],b["name"],kind)
        row=pairs.setdefault(key,{"objectA":key[0],"objectB":key[1],"kind":kind,"count":0,"allowedCount":0,"unallowedCount":0,"witnesses":[]})
        # Reporting world coordinates may round small geometry at large world
        # translations. Evaluate the complete primitive against rebased bounds;
        # do not feed those rounded reporting values back into acceptance.
        reasons=[]
        for allowance in allowances:
            if allowance["objects"] != tuple(sorted(key[:2])) or kind not in allowance["kinds"]:
                continue
            relative=[]
            bound_error=a["calculationErrorBoundM"]
            for bound in allowance["bounds"]:
                bound_row=[]
                for axis in range(3):
                    translation=a["matrix"][axis][3]*meters_per_unit
                    offset=_dot(a["matrix"][axis][:3],a["localOrigin"])*meters_per_unit
                    bound_row.append(math.fsum((bound[axis]-translation,-offset)))
                    if math.frexp(meters_per_unit)[0] != .5:
                        bound_error=max(bound_error,math.ulp(translation))
                    bound_error=max(bound_error,math.ulp(offset))
                relative.append(tuple(bound_row))
            if primitive and all(_inside_bounds(point,relative,-bound_error) for point in primitive):
                reasons.append(allowance["reason"])
        witness["allowed"]=bool(reasons)
        if reasons:
            witness["reasons"]=reasons
        row["count"]+=1
        row["allowedCount" if reasons else "unallowedCount"]+=1
        if len(row["witnesses"])<max_details:
            row["witnesses"].append(witness)
        stats["findingCount"]+=1
        stats["allowedCount" if reasons else "unallowedCount"]+=1

    def world(points,data):
        return [[math.fsum((p[i],data["originM"][i])) for i in range(3)] for p in points]

    def compare(a,b,same=False):
        if same and a["selfValidated"]:
            return
        shift=(0.0,0.0,0.0) if same else _relative_origin(a,b,meters_per_unit)
        if a["bounds"] is None or b["bounds"] is None or not _overlap(a["bounds"],_shift_bounds(b["bounds"],shift),tolerance):
            return
        participating.update((a["name"],b["name"]))
        stats["candidateObjectPairs"]+=1
        stats["selfObjects" if same else "interObjectPairs"]+=1
        intersected_a,intersected_b=set(),set()
        support_planes_checked=set()
        support_separated=False
        error=a["calculationErrorBoundM"]+b["calculationErrorBoundM"]+_relative_error(a,b,meters_per_unit)
        epsilon=max(tolerance,error,(_box_size(a["bounds"])+_box_size(b["bounds"])+_length(shift))*1e-14)
        for i,j in _candidate_triangles(a["tree"],b["tree"],shift,tolerance,same):
            if not _overlap(a["triangleBounds"][i],_shift_bounds(b["triangleBounds"][j],shift),tolerance):
                continue
            if same and _shared_boundary_only(a,i,j,tolerance):
                stats["contactTrianglePairs"] += 1
                continue
            budget.tick()
            stats["triangleTests"]+=1
            stats["selfTriangleTests" if same else "interTriangleTests"]+=1
            first,second=a["trianglePoints"][i],tuple(_add(p,shift) for p in b["trianglePoints"][j])
            result=_triangle_intersection(first,second,tolerance,error,a["triangleNormals"][i],b["triangleNormals"][j],epsilon)
            if result is None:
                continue
            kind=result["kind"]
            if kind=="indeterminate":
                warn({"objects":[a["name"],b["name"]],"reason":"near-parallel ambiguous triangle predicate","triangles":[i,j]})
                continue
            if kind=="contact":
                stats["contactTrianglePairs"]+=1
                continue
            if kind == "crossing" and not same and result["boundaryA"] and result["boundaryB"]:
                if not support_separated:
                    proof=_separating_support_plane(a,b,i,j,result["midpoint"],shift,tolerance,error,
                                                   budget,support_planes_checked,stats)
                    if proof is not None:
                        support_separated=True
                        stats["supportPlaneContactPairs"]+=1
                        if len(contact_proofs)<max_details:
                            contact_proofs.append({"objectA":a["name"],"objectB":b["name"],
                                "planeNormal":list(proof["normal"]),"planePointM":world([proof["origin"]],a)[0],
                                "signedIntervalAM":list(proof["intervalA"]),"signedIntervalBM":list(proof["intervalB"]),
                                "scope":"all evaluated vertices on opposite sides within the declared tolerance"})
                if support_separated:
                    stats["contactTrianglePairs"]+=1
                    continue
            if kind == "crossing" and (result["boundaryA"] or result["boundaryB"]):
                states = []
                if result["boundaryA"]:
                    states.append(_incident_straddles(a,i,result["midpoint"],second[0],b["triangleNormals"][j],(0,0,0),tolerance))
                if result["boundaryB"]:
                    states.append(_incident_straddles(b,j,result["midpoint"],first[0],a["triangleNormals"][i],shift,tolerance))
                if False in states:
                    stats["contactTrianglePairs"]+=1
                    continue
                if None in states:
                    warn({"objects":[a["name"],b["name"]],"reason":"edge contact location is numerically indeterminate","triangles":[i,j]})
                    continue
            # Properly oriented solid faces with opposite normals are receiving
            # contact, not duplicate material. Crossing elsewhere is still found.
            if (not same and kind=="coplanar-overlap" and (result["opposedNormals"] == (a["orientationSign"] == b["orientationSign"])) and a["volumeUsable"] and b["volumeUsable"]):
                stats["contactTrianglePairs"]+=1
                continue
            intersected_a.add(a["triangleComponents"][i]);intersected_b.add(b["triangleComponents"][j])
            primitive=result.get("segment",result.get("polygon"))
            witness={"triangleA":i,"triangleB":j,"surfaceKind":kind}
            if kind=="crossing":
                witness.update(segmentM=world(primitive,a),lengthM=result["lengthM"])
            else:
                witness.update(polygonM=world(primitive,a),areaM2=result["areaM2"])
            record(a,b,"self-intersection" if same else kind,witness,primitive)
        if same and (intersected_a or intersected_b):
            a["volumeUsable"] = False
            no_volume({"object": a["name"], "reason": "self-intersecting surface; solid containment unavailable"})
        if same:
            # Nested closed components with opposing winding can define a cavity;
            # same-wound nested components duplicate material inside this object.
            for ia,ca in enumerate(a["components"]):
                if ia in intersected_a or ia in intersected_b or not ca["closed"] or not ca["winding"] or ca["degenerate"]:
                    continue
                for ib,cb in enumerate(a["components"]):
                    if ia==ib or not cb["closed"] or not cb["winding"] or cb["degenerate"] or ca["volume"]*cb["volume"]<=0:
                        continue
                    if not _inside_bounds(ca["bounds"][0],cb["bounds"],tolerance) or not _inside_bounds(ca["bounds"][1],cb["bounds"],tolerance):
                        continue
                    containment(a,a,ia,(0,0,0),"self-intersection",cb["triangles"],ib)
            a["selfValidated"] = True
        else:
            for source,target,offset,crossed in ((a,b,_mul(shift,-1),intersected_a),(b,a,shift,intersected_b)):
                if target["volumeUsable"]:
                    for index in range(len(source["components"])):
                        if index not in crossed:
                            containment(source,target,index,offset,"containment")

    def containment(source,target,index,offset,kind,target_triangles=None,target_component=None):
        component=source["components"][index]
        target_bounds=target["bounds"] if target_component is None else target["components"][target_component]["bounds"]
        shifted=_shift_bounds(component["bounds"],offset)
        if not _overlap(shifted,target_bounds,tolerance):
            return
        # No proper surface intersection occurred for this connected component.
        # Its non-boundary centroid therefore locates the entire component.
        indices=component["triangles"]
        order=list(dict.fromkeys([indices[0],indices[len(indices)//2],indices[-1]]+indices))
        state=None;point=None
        for triangle_index in order:
            triangle=source["trianglePoints"][triangle_index]
            point=_mul(_add(_add(triangle[0],triangle[1]),triangle[2]),1/3)
            target_point=_add(point,offset)
            if not _inside_bounds(target_point,target_bounds,tolerance):
                state=False;break
            if target_triangles is None:
                if not include_self:
                    no_volume({"object":target["name"],"reason":"self inspection disabled; solid containment validity not established"})
                    return
                if not target["selfValidated"]:
                    compare(target,target,True)
                if not target["volumeUsable"]:
                    return
            stats["containmentPointTests"]+=1
            state=_volume_point(target_point,target,budget,tolerance,target_triangles)
            if state is not None:
                break
        if state is True:
            low,high=component["bounds"]
            corners=[(x,y,z) for x in (low[0],high[0]) for y in (low[1],high[1]) for z in (low[2],high[2])]
            witness={"containedObject":source["name"],"containerObject":target["name"],"component":index,
                     "pointM":world([point],source)[0],"boundsM":{"min":world([low],source)[0],"max":world([high],source)[0]}}
            if target_component is not None:
                witness["containerComponent"]=target_component
            record(source,target,kind,witness,corners)
        elif state is None:
            # Coincident boundaries are reported by the coplanar surface scan;
            # no volume-clear conclusion is made for an all-boundary component.
            no_volume({"object":source["name"],"against":target["name"],"reason":"all tested component points lie within surface tolerance; containment indeterminate"})

    try:
        # Object sweep only selects candidate pairs; each narrow phase uses its
        # own nearby coordinate frame, preserving tiny geometry far from origin.
        if meshes:
            anchor=meshes[0]
            positioned=[]
            for a in meshes:
                if a["bounds"] is not None:
                    bounds=_conservative_bounds(a["bounds"],_relative_origin(anchor,a,meters_per_unit),_relative_error(anchor,a,meters_per_unit))
                    positioned.append((bounds[0][0],bounds,a))
            positioned.sort(key=lambda row:(row[0],row[2]["name"]))
            for index,(_,box,a) in enumerate(positioned):
                for low,other_box,b in positioned[index+1:]:
                    if low>box[1][0]+tolerance:
                        break
                    if (a["name"] in focus or b["name"] in focus) and _overlap(box,other_box,tolerance):
                        compare(a,b)
        if include_self:
            for a in meshes:
                if a["name"] in focus:
                    compare(a,a,True)
    except _Limit:
        budget_exhausted=True
        complete=False
        warn({"reason":"calculation budget exhausted","maximumTests":max_tests})
    for problem in volume_problems:
        if problem["object"] in participating:
            no_volume(problem)
    for problem in surface_problems:
        if problem["object"] in participating:
            warn(problem)
    if warning_count:
        complete=False
    if not include_self:
        for name in sorted(focus):
            no_volume({"object":name,"reason":"self inspection disabled; solid validity not established"})
    surface_complete=complete
    complete=surface_complete and unavailable_count==0
    rows=sorted(pairs.values(),key=lambda row:(row["objectA"],row["objectB"],row["kind"]))
    for row in rows:
        row["witnessesTruncated"]=row["count"]>len(row["witnesses"])
    stats["testsUsed"]=budget.used
    stats["findingPairs"]=len(rows)
    stats["participatingObjects"]=len(participating)
    return {"schema":"refas.mesh-intersections/v1","status":"incomplete" if not complete else "findings" if stats["unallowedCount"] else "clear",
            "complete":complete,"surfaceComplete":surface_complete,"budgetExhausted":budget_exhausted,"scope":{"objects":names,"focusObjects":sorted(focus),"includeSelf":include_self,
            "pose":"current evaluated pose","surfacePredicates":"positive-length triangle intersection and positive-area coplanar overlap",
            "containment":"oriented closed-surface winding; unavailable for invalid solids"},
            "metersPerUnit":meters_per_unit,"toleranceM":tolerance,"maxTests":max_tests,"statistics":stats,"pairs":rows,
            "supportPlaneContacts":contact_proofs,"supportPlaneContactsTruncated":stats["supportPlaneContactPairs"]>len(contact_proofs),
            "containmentUnavailable":unavailable,"containmentUnavailableCount":unavailable_count,
            "containmentUnavailableTruncated":unavailable_count>len(unavailable),
            "volumeClearance":"not-established" if unavailable_count or not complete else "findings" if stats["unallowedCount"] else "clear",
            "warnings":warnings,"warningCount":warning_count,"warningsTruncated":warning_count>len(warnings),"limitations":["Point, edge and opposing solid-face contact within the declared tolerance are not penetration findings.",
            "Allowances acknowledge only explicitly bounded findings; raw counts and witnesses are retained.",
            "Open, inconsistent and self-intersecting surfaces have no solid containment interpretation; participating neighbors receive supporting self checks before containment.",
            "A clear evaluated pose does not establish continuous motion clearance, support, load capacity or reference fidelity."]}
