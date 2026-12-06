"""Bounded, dependency-free observations in canonical source-pixel coordinates.

These functions measure supplied annotations and geometry captures; they do not
register images, infer source semantics, approve likeness, or edit scene data.
Source masks use 0=background, 128=unknown, 255=foreground. Geometry masks are
binary. Raster contour samples are centres of foreground boundary cells, not
exact points on a continuous surface. Unknown neighbours and capture borders
never create contour samples. A region restricts queries, not target contours.
"""
from array import array
import math


MAX_PIXELS = 1048576
MAX_SIDE = 4096
MAX_POINTS = 256
UNKNOWN = 128


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _number(value, name, minimum=None, maximum=None):
    _require(type(value) in (int, float) and math.isfinite(value), name + " must be finite")
    _require(minimum is None or value >= minimum, name + " is below its supported range")
    _require(maximum is None or value <= maximum, name + " is above its supported range")
    return float(value)


def _point(value, name="point"):
    _require(isinstance(value, (list, tuple)) and len(value) == 2, name + " requires two numbers")
    return tuple(_number(v, name, -1e12, 1e12) for v in value)


def _size(width, height):
    _require(type(width) is int and type(height) is int
             and 1 <= width <= MAX_SIDE and 1 <= height <= MAX_SIDE
             and width * height <= MAX_PIXELS,
             "raster must have sides 1..4096 and at most 1048576 pixels")


def _scale(value):
    _require(isinstance(value, (list, tuple)) and len(value) == 2,
             "pixel_scale requires two numbers")
    return tuple(_number(v, "pixel_scale", 1e-9, 1e6) for v in value)


def _rect(value, width, height):
    if value is None:
        return (0, 0, width, height)
    _require(isinstance(value, (list, tuple)) and len(value) == 4
             and all(type(v) is int for v in value), "region requires four integers")
    l, t, r, b = value
    _require(0 <= l < r <= width and 0 <= t < b <= height, "region must lie inside capture")
    return (l, t, r, b)


def _mask(value, count, source=False):
    try:
        _require(len(value) == count, "mask length differs from raster size")
        allowed = (0, UNKNOWN, 255) if source else (0, 1)
        _require(all(type(v) in (bool, int) and v in allowed for v in value),
                 "source labels require 0/128/255" if source else "geometry mask requires 0/1")
        return bytearray(value)
    except TypeError as exc:
        raise ValueError("mask must be a flat label sequence") from exc


def _edt_line(values, weight):
    """Lower envelope of weighted parabolas, independently implemented.

    The target at q contributes values[q] + weight * (x-q)**2. Infinite sites
    are absent. At a tie, prefer the earlier site. Storage and work are O(n).
    """
    n = len(values)
    sites, breaks = [], []
    for q, value in enumerate(values):
        if not math.isfinite(value):
            continue
        crossing = -math.inf
        while sites:
            p = sites[-1]
            crossing = ((value - values[p]) / weight / (q - p) + q + p) / 2
            if crossing > breaks[-1]:
                break
            sites.pop()
            breaks.pop()
        if not sites:
            crossing = -math.inf
        sites.append(q)
        breaks.append(crossing)
    distances = array("d", [math.inf]) * n
    nearest = array("i", [-1]) * n
    if not sites:
        return distances, nearest
    k = 0
    for x in range(n):
        while k + 1 < len(sites) and breaks[k + 1] < x:
            k += 1
        q = sites[k]
        distances[x] = values[q] + weight * (x - q) ** 2
        nearest[x] = q
    return distances, nearest


def edt_squared(features, width, height, *, pixel_scale=(1.0, 1.0)):
    """Exact squared distance on this raster; return distance and witness arrays.

    Witnesses are flat row-major target indices, -1 where no target exists.
    Distances there are infinity. Callers must use null, not infinity, in JSON.
    x/y spacing is in source pixels and may differ. No resolution is changed.
    """
    _size(width, height)
    sx, sy = _scale(pixel_scale)
    targets = _mask(features, width * height)
    horizontal = array("d", [math.inf]) * len(targets)
    horizontal_site = array("i", [-1]) * len(targets)
    for y in range(height):
        start = y * width
        row = [0.0 if targets[start + x] else math.inf for x in range(width)]
        distances, nearest = _edt_line(row, sx * sx)
        horizontal[start:start + width] = distances
        horizontal_site[start:start + width] = nearest
    result = array("d", [math.inf]) * len(targets)
    witnesses = array("i", [-1]) * len(targets)
    for x in range(width):
        distances, nearest = _edt_line([horizontal[y * width + x] for y in range(height)], sy * sy)
        for y, target_y in enumerate(nearest):
            if target_y >= 0:
                index = y * width + x
                result[index] = distances[y]
                witnesses[index] = target_y * width + horizontal_site[target_y * width + x]
    return result, witnesses


def boundary_mask(mask, width, height, *, known=None):
    """Foreground cell-centre samples adjacent to known background (4-neighbour).

    Every immediate neighbour must be known and within the supplied capture.
    This deliberately excludes unknown boundaries and apparent crop edges.
    """
    _size(width, height)
    values = _mask(mask, width * height)
    known = bytearray([1]) * len(values) if known is None else _mask(known, len(values))
    boundary = bytearray(len(values))
    for y in range(1, height - 1):
        for x in range(1, width - 1):
            i = y * width + x
            if (values[i] and known[i] and known[i - 1] and known[i + 1]
                    and known[i - width] and known[i + width]
                    and not (values[i - 1] and values[i + 1] and values[i - width] and values[i + width])):
                boundary[i] = 1
    return boundary


def _source_point(index, width, scale, origin):
    return [origin[0] + (index % width + .5) * scale[0],
            origin[1] + (index // width + .5) * scale[1]]


def _bounds(indices, width, scale, origin):
    if not indices:
        return None
    left, top, right, bottom = width, MAX_SIDE, -1, -1
    for index in indices:
        x, y = index % width, index // width
        left, top, right, bottom = min(left, x), min(top, y), max(right, x), max(bottom, y)
    return [origin[0] + left * scale[0], origin[1] + top * scale[1],
            origin[0] + (right + 1) * scale[0], origin[1] + (bottom + 1) * scale[1]]


def _direction(queries, targets, width, height, rect, scale, origin, max_witnesses):
    l, t, r, b = rect
    indices = [y * width + x for y in range(t, b) for x in range(l, r) if queries[y * width + x]]
    empty = {"status": "unavailable", "count": len(indices), "meanPixels": None,
             "p95Pixels": None, "maxPixels": None, "witnesses": []}
    if not indices:
        return {**empty, "reason": "query-boundary-empty"}
    if not any(targets):
        return {**empty, "reason": "target-boundary-empty"}
    distances, nearest = edt_squared(targets, width, height, pixel_scale=scale)
    samples = [math.sqrt(max(0.0, distances[i])) for i in indices]
    ordered = sorted(samples)
    witnesses = []
    # Bounded largest displacements; deterministic pixel-index tie break.
    import heapq
    worst = heapq.nlargest(max_witnesses, zip(samples, indices), key=lambda pair: (pair[0], -pair[1]))
    for distance, index in worst:
        a = _source_point(index, width, scale, origin)
        bpoint = _source_point(nearest[index], width, scale, origin)
        witnesses.append({"from": a, "to": bpoint, "delta": [bpoint[0] - a[0], bpoint[1] - a[1]],
                          "distancePixels": distance})
    return {"status": "measured", "count": len(indices),
            "meanPixels": math.fsum(samples) / len(samples),
            "p95Pixels": ordered[max(0, math.ceil(.95 * len(ordered)) - 1)],
            "maxPixels": ordered[-1], "witnesses": witnesses}


def compare_masks(source_mask, candidate_mask, width, height, *, pixel_scale=(1.0, 1.0),
                  source_origin=(0.0, 0.0), region=None, uncertainty_pixels=0.0, max_witnesses=16):
    """Measure occupancy and bidirectional contour distances in a fixed frame.

    Region is a raster rectangle. Target contours use the whole supplied
    capture, including any context padding. Nearest witnesses are geometric,
    not semantic correspondence. All distances/bounds use source pixels.
    """
    _size(width, height)
    scale, origin = _scale(pixel_scale), _point(source_origin, "source_origin")
    rect = _rect(region, width, height)
    uncertainty = _number(uncertainty_pixels, "uncertainty_pixels", 0, 1e12)
    _require(type(max_witnesses) is int and 0 <= max_witnesses <= 64, "max_witnesses must be 0..64")
    source = _mask(source_mask, width * height, source=True)
    candidate = _mask(candidate_mask, width * height)
    known = bytearray(v != UNKNOWN for v in source)
    source_binary = bytearray(v == 255 for v in source)
    l, t, r, b = rect
    source_count = candidate_count = intersection = known_count = 0
    changed = []
    for y in range(t, b):
        for x in range(l, r):
            i = y * width + x
            if not known[i]:
                continue
            old, new = source_binary[i], candidate[i]
            known_count += 1
            source_count += old
            candidate_count += new
            intersection += old & new
            if old != new:
                changed.append(i)
    missing, excess = source_count - intersection, candidate_count - intersection
    union, area = source_count + candidate_count - intersection, (r - l) * (b - t)
    reasons = []
    if known_count < area:
        reasons.append("unknown-source-pixels-excluded")
    if not known_count:
        reasons.append("no-known-source-pixels")
    elif not source_count and not candidate_count:
        reasons.append("both-empty")
    elif source_count and not candidate_count:
        reasons.append("candidate-empty")
    elif candidate_count and not source_count:
        reasons.append("source-empty")
    occupancy = {"status": "measured" if union else "unavailable",
                 "sourcePixels": source_count, "candidatePixels": candidate_count,
                 "intersectionPixels": intersection, "unionPixels": union,
                 "missingPixels": missing, "excessPixels": excess,
                 "iou": intersection / union if union else None,
                 "knownPixels": known_count, "unknownPixels": area - known_count,
                 "knownFraction": known_count / area,
                 "sourcePixelAreaPerSample": scale[0] * scale[1],
                 "missingAreaSourcePixels": missing * scale[0] * scale[1],
                 "excessAreaSourcePixels": excess * scale[0] * scale[1],
                 "changedBounds": _bounds(changed, width, scale, origin)}
    if not union:
        occupancy["reason"] = "both-empty" if known_count else "no-known-source-pixels"
    source_boundary = boundary_mask(source_binary, width, height, known=known)
    candidate_boundary = boundary_mask(candidate, width, height, known=known)
    forward = _direction(source_boundary, candidate_boundary, width, height, rect, scale, origin, max_witnesses)
    reverse = _direction(candidate_boundary, source_boundary, width, height, rect, scale, origin, max_witnesses)
    resolution = uncertainty + math.hypot(*scale)
    for direction in (forward, reverse):
        direction["uncertaintyPixels"] = resolution
        direction["resolutionStatus"] = (_resolution(direction["maxPixels"], resolution)
                                         if direction["maxPixels"] is not None else "unavailable")
    complete = union and known_count == area and forward["status"] == reverse["status"] == "measured"
    return {"status": occupancy["status"], "measurementStatus": "complete" if complete else "partial",
            "coordinateSpace": "canonical-source-pixels", "imageSize": [width, height],
            "pixelScale": list(scale), "sourceOrigin": list(origin), "region": list(rect),
            "reasons": reasons, "occupancy": occupancy,
            "contour": {"sourceToCandidate": forward, "candidateToSource": reverse,
                        "samplingUncertaintyPixels": math.hypot(*scale),
                        "sourceUncertaintyPixels": uncertainty,
                        "basis": "foreground raster cell centres; known 4-neighbour boundaries",
                        "scope": "geometric nearest boundary; semantic correspondence is not inferred"},
            "assessment": {"referenceResemblance": "requires-visual-review"}}


def gap_intrusion(gap_mask, candidate_mask, width, height, *, known_mask=None,
                  pixel_scale=(1.0, 1.0), source_origin=(0.0, 0.0), region=None):
    """Occupancy inside an explicitly annotated through-gap, not a dark recess."""
    _size(width, height)
    scale, origin = _scale(pixel_scale), _point(source_origin, "source_origin")
    l, t, r, b = _rect(region, width, height)
    gap, candidate = _mask(gap_mask, width * height), _mask(candidate_mask, width * height)
    known = bytearray([1]) * len(gap) if known_mask is None else _mask(known_mask, len(gap))
    eligible, intrusions, unknown = 0, [], 0
    for y in range(t, b):
        for x in range(l, r):
            i = y * width + x
            if gap[i]:
                if not known[i]:
                    unknown += 1
                else:
                    eligible += 1
                    if candidate[i]:
                        intrusions.append(i)
    return {"status": "measured" if eligible else "unavailable",
            **({} if eligible else {"reason": "no-known-gap-pixels"}),
            "gapPixels": eligible, "unknownGapPixels": unknown, "intrusionPixels": len(intrusions),
            "intrusionFraction": len(intrusions) / eligible if eligible else None,
            "intrusionAreaSourcePixels": len(intrusions) * scale[0] * scale[1],
            "intrusionBounds": _bounds(intrusions, width, scale, origin)}


def mask_spans(mask, width, height, *, axis, at, source=False, pixel_scale=(1.0, 1.0),
               source_origin=(0.0, 0.0), region=None):
    """Intersect a raster with a source-coordinate horizontal/vertical scanline.

    axis='x' measures x spans at a specified y; axis='y' measures y at x.
    Return every occupied and unknown interval separately. Pixel-cell spans
    are half-open, and requestedAt/sampledAt expose scanline quantization.
    """
    _size(width, height)
    _require(axis in ("x", "y"), "axis must be x or y")
    at = _number(at, "at", -1e12, 1e12)
    scale, origin = _scale(pixel_scale), _point(source_origin, "source_origin")
    rect = _rect(region, width, height)
    values = _mask(mask, width * height, source=source)
    moving, fixed = (0, 1) if axis == "x" else (1, 0)
    cell = math.floor((at - origin[fixed]) / scale[fixed])
    if not rect[fixed] <= cell < rect[fixed + 2]:
        return {"status": "unavailable", "reason": "scanline-outside-region", "axis": axis,
                "requestedAt": at, "sampledAt": None, "spans": [], "unknownSpans": []}
    start, end = rect[moving], rect[moving + 2]
    runs = {"foreground": [], "unknown": []}
    active, run_start, unknown_count = None, start, 0
    for coordinate in range(start, end + 1):
        kind = None
        if coordinate < end:
            index = cell * width + coordinate if axis == "x" else coordinate * width + cell
            value = values[index]
            if value == (255 if source else 1):
                kind = "foreground"
            elif source and value == UNKNOWN:
                kind = "unknown"
                unknown_count += 1
        if kind != active:
            if active is not None:
                a, b = origin[moving] + run_start * scale[moving], origin[moving] + coordinate * scale[moving]
                runs[active].append({"start": a, "end": b, "width": b - a})
            active, run_start = kind, coordinate
    known = end - start - unknown_count
    return {"status": "measured" if known else "unavailable",
            **({} if known else {"reason": "no-known-scanline-samples"}),
            "measurementStatus": "partial" if unknown_count else "complete",
            "axis": axis, "requestedAt": at, "knownSampleFraction": known / (end - start),
            "sampledAt": origin[fixed] + (cell + .5) * scale[fixed],
            "spans": runs["foreground"], "unknownSpans": runs["unknown"],
            "samplingUncertaintyPixels": scale[moving], "unit": "source-pixels",
            "scope": "raster cell intersections within region; edge-touching spans may continue outside"}


def _specifications(specifications):
    _require(isinstance(specifications, list) and len(specifications) <= MAX_POINTS,
             "landmarks must be a list of at most 256 entries")
    result = {}
    for spec in specifications:
        _require(isinstance(spec, dict) and isinstance(spec.get("id"), str) and spec["id"]
                 and spec["id"] not in result, "landmark ids must be unique strings")
        _require(isinstance(spec.get("source"), dict), "landmark source is required")
        result[spec["id"]] = spec
    return result


def _source_landmark(spec):
    source = spec["source"]
    observation = source.get("observation", "visible")
    uncertainty = _number(source.get("uncertaintyPixels", 0), "uncertaintyPixels", 0, 1e12)
    pixel = _point(source["pixel"]) if source.get("pixel") is not None else None
    if observation in ("occluded", "uncertain"):
        return {"status": "unavailable", "reason": "source-" + observation,
                "pixel": pixel, "uncertainty": uncertainty}
    _require(observation in ("visible", "constructed-center"), "unknown source observation")
    if pixel is None:
        return {"status": "unavailable", "reason": "source-point-missing", "pixel": None,
                "uncertainty": uncertainty}
    return {"status": "measured", "pixel": pixel, "uncertainty": uncertainty}


def _native_landmark(spec, captures, uncertainty=0.0):
    if captures is None:
        return {"status": "unavailable", "reason": "capture-not-provided", "pixel": None,
                "uncertainty": uncertainty}
    _require(isinstance(captures, dict), "native landmarks require a map keyed by id")
    value = captures.get(spec["id"])
    if value is None:
        return {"status": "unavailable", "reason": "binding-not-resolved", "pixel": None,
                "uncertainty": uncertainty}
    _require(isinstance(value, dict), "native landmark record must be an object")
    pixel = _point(value["pixel"]) if value.get("pixel") is not None else None
    visibility = value.get("visibility", "unknown")
    record = {"pixel": pixel, "uncertainty": uncertainty, "visibility": visibility}
    if spec.get("type") == "surface" and visibility != "visible":
        reason = "visibility-mismatch" if visibility == "occluded" else value.get("reason", "visibility-unknown")
        return {**record, "status": "unavailable", "reason": reason}
    if value.get("status") not in ("resolved", "measured") or pixel is None:
        return {**record, "status": "unavailable", "reason": value.get("reason", "binding-not-resolved")}
    return {**record, "status": "measured"}


def _resolution(delta, uncertainty):
    if delta is None:
        return "unavailable"
    if abs(delta) <= uncertainty:
        return "indistinguishable-at-resolution"
    return "resolved-change"


def measure_landmarks(landmark_specs, candidate, baseline=None, *, sampling_uncertainty_pixels=0.0):
    """Projected landmark residuals, with datum/control/surface scope retained."""
    specs = _specifications(landmark_specs)
    sampling = _number(sampling_uncertainty_pixels, "sampling_uncertainty_pixels", 0, 1e12)
    result = []
    for name, spec in specs.items():
        source = _source_landmark(spec)
        after, before = (_native_landmark(spec, capture, sampling) for capture in (candidate, baseline))
        row = {"id": name, "kind": "landmark", "type": spec.get("type", "datum"),
               "unit": "source-pixels", "sourcePixel": source["pixel"],
               "sourceUncertaintyPixels": source["uncertainty"], "samplingUncertaintyPixels": sampling}
        for label, observed in (("candidate", after), ("baseline", before)):
            usable = source["status"] == observed["status"] == "measured"
            requested = label != "baseline" or baseline is not None
            displacement = ([observed["pixel"][i] - source["pixel"][i] for i in (0, 1)]
                            if observed["pixel"] is not None and source["pixel"] is not None else None)
            row.update({label + "Pixel": observed["pixel"], label + "Status": "not-requested" if not requested else "measured" if usable else "unavailable",
                        label + "Visibility": observed.get("visibility"), label + "Displacement": displacement,
                        label + "ProjectedError": math.hypot(*displacement) if displacement is not None else None,
                        label + "Error": math.hypot(*displacement) if usable else None})
            if not usable and requested:
                row[label + "Reason"] = source.get("reason") or observed.get("reason")
        row["status"] = row["candidateStatus"]
        if row["status"] == "unavailable":
            row["reason"] = row["candidateReason"]
        delta = row["candidateError"] - row["baselineError"] if row["candidateError"] is not None and row["baselineError"] is not None else None
        uncertainty = 2 * (source["uncertainty"] + sampling)
        row.update({"deltaError": delta, "changeUncertaintyPixels": uncertainty,
                    "resolutionStatus": _resolution(delta, uncertainty)})
        result.append(row)
    return result


def _distance(a, b):
    return math.hypot(b[0] - a[0], b[1] - a[1])


def _value(definition, points):
    kind = definition.get("kind")
    if kind == "distance2d":
        a, b = (points[name] for name in definition["points"])
        value, uncertainty = _distance(a["pixel"], b["pixel"]), a["uncertainty"] + b["uncertainty"]
        return value, [max(0.0, value - uncertainty), value + uncertainty]
    if kind == "ratio2d":
        numerator, nrange = _value({"kind": "distance2d", "points": definition["numerator"]}, points)
        denominator, drange = _value({"kind": "distance2d", "points": definition["denominator"]}, points)
        if drange[0] <= 0:
            raise ValueError("denominator-unresolved-at-uncertainty")
        return numerator / denominator, [nrange[0] / drange[1], nrange[1] / drange[0]]
    if kind == "angle2d":
        vectors, uncertainty = [], 0.0
        for names in definition["directions"]:
            a, b = (points[name] for name in names)
            vector = (b["pixel"][0] - a["pixel"][0], b["pixel"][1] - a["pixel"][1])
            length, radius = math.hypot(*vector), a["uncertainty"] + b["uncertainty"]
            if length <= radius:
                raise ValueError("direction-unresolved-at-uncertainty")
            uncertainty += math.degrees(math.asin(min(1.0, radius / length)))
            vectors.append(vector)
        a, b = vectors
        value = math.degrees(math.atan2(abs(a[0] * b[1] - a[1] * b[0]), a[0] * b[0] + a[1] * b[1]))
        return value, [max(0.0, value - uncertainty), min(180.0, value + uncertainty)]
    raise ValueError("unsupported point measurement")


def _definition_names(definition):
    kind = definition.get("kind")
    if kind == "distance2d":
        pairs = [definition.get("points")]
    elif kind == "ratio2d":
        pairs = [definition.get("numerator"), definition.get("denominator")]
    elif kind == "angle2d":
        pairs = definition.get("directions")
        _require(isinstance(pairs, list) and len(pairs) == 2, "angle2d requires two directions")
    else:
        return []
    _require(all(isinstance(p, list) and len(p) == 2 and all(isinstance(n, str) for n in p) for p in pairs),
             "measurement directions require landmark-id pairs")
    return list(dict.fromkeys(name for pair in pairs for name in pair))


def measure_definitions(definitions, landmark_specs, candidate, baseline=None, *, sampling_uncertainty_pixels=0.0):
    """Distance, ratio and unsigned projected angle observations from named points.

    mask-span requires mask_spans() and is returned unavailable here if supplied.
    No physical dimensions or 3D joint angles are inferred.
    """
    specs = _specifications(landmark_specs)
    sampling = _number(sampling_uncertainty_pixels, "sampling_uncertainty_pixels", 0, 1e12)
    _require(isinstance(definitions, list) and len(definitions) <= MAX_POINTS,
             "measurements must be a list of at most 256 entries")
    result, seen = [], set()
    units = {"distance2d": "source-pixels", "ratio2d": "projected-ratio", "angle2d": "projected-degrees"}
    for definition in definitions:
        _require(isinstance(definition, dict) and isinstance(definition.get("id"), str)
                 and definition["id"] not in seen, "measurement ids must be unique strings")
        name, kind = definition["id"], definition.get("kind")
        seen.add(name)
        names = _definition_names(definition)
        _require(all(n in specs for n in names), "measurement refers to an unknown landmark")
        row = {"id": name, "kind": kind, "unit": units.get(kind), "status": "unavailable"}
        if kind not in units:
            row["reason"] = "mask-input-required" if kind == "mask-span" else "unsupported-measurement"
            result.append(row)
            continue
        for label, capture in (("source", None), ("candidate", candidate), ("baseline", baseline)):
            if label == "baseline" and baseline is None:
                row.update({"baselineValue": None, "baselineInterval": None, "baselineStatus": "not-requested"})
                continue
            points = {n: (_source_landmark(specs[n]) if label == "source" else _native_landmark(specs[n], capture, sampling)) for n in names}
            unavailable = next((p for p in points.values() if p["status"] != "measured"), None)
            value = interval = None
            reason = unavailable.get("reason") if unavailable else None
            if not unavailable:
                try:
                    value, interval = _value(definition, points)
                    if not all(math.isfinite(v) for v in (value, *interval)):
                        value = interval = None
                        reason = "measurement-out-of-range"
                except ValueError as exc:
                    reason = str(exc)
            row.update({label + "Value": value, label + "Interval": interval,
                        label + "Status": "measured" if value is not None else "unavailable"})
            if reason:
                row[label + "Reason"] = reason
        for label in ("candidate", "baseline"):
            row[label + "Error"] = (abs(row[label + "Value"] - row["sourceValue"])
                                     if row[label + "Value"] is not None and row["sourceValue"] is not None else None)
        if row["candidateError"] is not None:
            row["status"] = "measured"
        else:
            row["reason"] = row.get("sourceReason") or row.get("candidateReason")
        delta = row["candidateError"] - row["baselineError"] if row["candidateError"] is not None and row["baselineError"] is not None else None
        uncertainty = None
        if delta is not None:
            widths = {label: max(abs(v - row[label + "Value"]) for v in row[label + "Interval"])
                      for label in ("source", "candidate", "baseline")}
            uncertainty = 2 * widths["source"] + widths["candidate"] + widths["baseline"]
        row.update({"deltaError": delta, "changeUncertainty": uncertainty,
                    "resolutionStatus": _resolution(delta, uncertainty) if uncertainty is not None else "unavailable"})
        result.append(row)
    return result


def measure_polylines(features, landmark_specs, candidate, baseline=None, *, sampling_uncertainty_pixels=0.0):
    """Compare explicit corresponding feature anchors, without edge discovery.

    Length/direction refer to the sampled polyline, not an inferred continuous
    surface crease. An unbound source line stays an overlay for visual review.
    through-gap features require gap_intrusion() and an explicit raster mask.
    """
    specs = _specifications(landmark_specs)
    sampling = _number(sampling_uncertainty_pixels, "sampling_uncertainty_pixels", 0, 1e12)
    _require(isinstance(features, list) and len(features) <= MAX_POINTS,
             "features must be a list of at most 256 entries")
    result, seen = [], set()
    for feature in features:
        _require(isinstance(feature, dict) and isinstance(feature.get("id"), str)
                 and feature["id"] not in seen, "feature ids must be unique strings")
        name, kind = feature["id"], feature.get("kind")
        seen.add(name)
        row = {"id": name, "kind": kind, "unit": "source-pixels", "status": "unavailable",
               "scope": "explicit corresponding feature anchors; intervening surface curvature is not measured"}
        if kind == "through-gap":
            result.append({**row, "reason": "mask-input-required"})
            continue
        _require(kind in ("ridge", "opening", "crease"), "unsupported polyline feature kind")
        line = feature.get("polyline")
        _require(isinstance(line, list) and 2 <= len(line) <= MAX_POINTS,
                 "feature polyline requires 2..256 points")
        line = [_point(p, "feature point") for p in line]
        row.update({"sourcePolyline": line,
                    "sourceLengthPixels": math.fsum(_distance(a, b) for a, b in zip(line, line[1:])),
                    "sourceValue": 0.0})
        names = feature.get("landmarks")
        if names is None:
            result.append({**row, "reason": "native-feature-correspondence-not-provided"})
            continue
        _require(isinstance(names, list) and len(names) == len(line)
                 and all(isinstance(n, str) and n in specs for n in names),
                 "feature landmarks require one known id per polyline point")
        originals = [_source_landmark(specs[n]) for n in names]
        unavailable_source = next((p for p in originals if p["status"] != "measured"), None)
        inconsistent = any(p["pixel"] is not None and _distance(point, p["pixel"]) > p["uncertainty"] + 1e-6
                           for point, p in zip(line, originals))
        if unavailable_source or inconsistent:
            reason = unavailable_source["reason"] if unavailable_source else "source-feature-correspondence-mismatch"
            result.append({**row, "reason": reason})
            continue
        for label, capture in (("candidate", candidate), ("baseline", baseline)):
            if label == "baseline" and baseline is None:
                row.update({"baselineError": None, "baselineValue": None, "baselineStatus": "not-requested"})
                continue
            bindings = [_native_landmark(specs[n], capture, sampling) for n in names]
            failed = [(n, binding) for n, binding in zip(names, bindings) if binding["status"] != "measured"]
            row.update({label + "Error": None, label + "Value": None, label + "Status": "unavailable"})
            if failed:
                row[label + "Reason"] = failed[0][1]["reason"]
                row[label + "UnavailableLandmarks"] = [{"id": n, "reason": binding["reason"]} for n, binding in failed]
                continue
            points = [binding["pixel"] for binding in bindings]
            errors = [_distance(a, b) for a, b in zip(line, points)]
            segment_angles = []
            for sa, sb, ca, cb in zip(line, line[1:], points, points[1:]):
                a, b = (sb[0] - sa[0], sb[1] - sa[1]), (cb[0] - ca[0], cb[1] - ca[1])
                angle = (math.degrees(math.atan2(abs(a[0] * b[1] - a[1] * b[0]), a[0] * b[0] + a[1] * b[1]))
                         if math.hypot(*a) and math.hypot(*b) else None)
                segment_angles.append(angle)
            mean = math.fsum(errors) / len(errors)
            row.update({label + "Status": "measured", label + "Value": mean, label + "Error": mean,
                        label + "Shape": {"polyline": points,
                            "lengthPixels": math.fsum(_distance(a, b) for a, b in zip(points, points[1:])),
                            "pointErrorsPixels": errors, "maxPointErrorPixels": max(errors),
                            "segmentAngleErrorsDegrees": segment_angles,
                            "endpointDisplacements": [[points[i][0] - line[i][0], points[i][1] - line[i][1]] for i in (0, -1)]}})
        row["status"] = row["candidateStatus"]
        if row["status"] != "measured":
            row["reason"] = row["candidateReason"]
        delta = row["candidateError"] - row["baselineError"] if row["candidateError"] is not None and row["baselineError"] is not None else None
        uncertainty = 2 * (max(p["uncertainty"] for p in originals) + sampling)
        row.update({"deltaError": delta, "changeUncertaintyPixels": uncertainty,
                    "resolutionStatus": _resolution(delta, uncertainty)})
        result.append(row)
    return result
