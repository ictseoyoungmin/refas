"""Bounded review specifications and source-frame sampling plans.

The v2 contract remains the fixed orthographic diagnostic view contract.  V3
adds explicitly authored source cameras and annotations; validation does not
calibrate cameras, resolve native landmarks or approve reference likeness.
This module imports neither Blender nor an image decoder.
"""
import hashlib
import json
import math
import re


SCHEMA = "refas.production.review/v2"
SCHEMA_V3 = "refas.production.review/v3"
MAX_REVIEW_BYTES = 262144
MAX_SOURCE_PIXELS = 64000000
MAX_RASTER_PIXELS = 1048576
MAX_VIRTUAL_SIDE = 4096
MAX_VIRTUAL_PIXELS = 16777216
MASK_ENCODING = "0=background,128=unknown,255=foreground"


def _number(value, label, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(label + " must be a finite number")
    if not low <= value <= high:
        raise ValueError(label + " is outside its supported range")
    return float(value)


def _vector(value, label, low=-1e6, high=1e6):
    if not isinstance(value, list) or len(value) != 3:
        raise ValueError(label + " must contain three numbers")
    return [_number(x, label, low, high) for x in value]


def validate_review(value):
    if isinstance(value, dict) and value.get("schema") == SCHEMA_V3:
        return validate_review_v3(value)
    if not isinstance(value, dict) or value.get("schema") != SCHEMA:
        raise ValueError("invalid production review schema")
    if set(value) - {"schema", "views", "lighting", "background", "transparent"}:
        raise ValueError("unknown production review field")
    views = value.get("views")
    if not isinstance(views, list) or not 1 <= len(views) <= 12:
        raise ValueError("review must define between one and twelve views")
    result = {"schema": SCHEMA, "views": []}
    names = set()
    for view in views:
        if not isinstance(view, dict) or set(view) - {"name", "position", "target", "orthoScale", "reference"}:
            raise ValueError("invalid review view fields")
        name = view.get("name")
        if not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9-]{0,47}", name) or name in names:
            raise ValueError("review names must be unique portable names")
        names.add(name)
        position = _vector(view.get("position"), "camera.position")
        target = _vector(view.get("target"), "camera.target")
        if sum((a-b)**2 for a, b in zip(position, target)) < 1e-12:
            raise ValueError("camera position and target must differ")
        record = {"name": name, "position": position, "target": target,
                  "orthoScale": _number(view.get("orthoScale"), "camera.orthoScale", 1e-6, 1e6)}
        if "reference" in view:
            ref = view["reference"]
            if not isinstance(ref, dict) or set(ref) != {"sourceSha256", "regionPixels"}:
                raise ValueError("reference must identify sourceSha256 and regionPixels")
            if not isinstance(ref["sourceSha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", ref["sourceSha256"]):
                raise ValueError("invalid reference source digest")
            region = ref["regionPixels"]
            if (not isinstance(region, list) or len(region) != 4 or
                    any(type(n) is not int or n < 0 for n in region) or region[0] >= region[2] or region[1] >= region[3]):
                raise ValueError("reference region must be positive pixel extents")
            record["reference"] = {"sourceSha256": ref["sourceSha256"], "regionPixels": list(region)}
        result["views"].append(record)
    light = value.get("lighting")
    if not isinstance(light, dict) or set(light) != {"center", "radius"}:
        raise ValueError("review must fix lighting center and radius")
    result["lighting"] = {"center": _vector(light["center"], "lighting.center"),
                          "radius": _number(light["radius"], "lighting.radius", 1e-6, 1e6)}
    result["background"] = _vector(value.get("background", [0.065, 0.08, 0.115]), "background", 0, 1)
    if type(value.get("transparent", False)) is not bool:
        raise ValueError("transparent must be boolean")
    result["transparent"] = value.get("transparent", False)
    return result


def _fields(value, allowed, required, label):
    if not isinstance(value, dict) or set(value) - set(allowed) or not set(required) <= set(value):
        raise ValueError(label + " has missing or unknown fields")
    return value


def _integer(value, label, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{label} must be an integer in {low}..{high}")
    return value


def _sequence(value, count, label, low=-1e6, high=1e6):
    if not isinstance(value, list) or len(value) != count:
        raise ValueError(f"{label} must contain {count} numbers")
    return [_number(v, label, low, high) for v in value]


def _text(value, label, maximum=256):
    if (not isinstance(value, str) or not value or value != value.strip()
            or len(value) > maximum or any(ord(c) < 32 for c in value)):
        raise ValueError(label + " must be a bounded nonempty text value")
    return value


def _id(value, label):
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}", value):
        raise ValueError(label + " must be a portable identifier")
    return value


def _sha(value, label):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ValueError(label + " must be a lowercase SHA-256 digest")
    return value


def _choice(value, choices, label):
    if not isinstance(value, str) or value not in choices:
        raise ValueError(label + " must be one of " + ", ".join(sorted(choices)))
    return value


def _size(value, label, minimum=1):
    if not isinstance(value, list) or len(value) != 2:
        raise ValueError(label + " requires width and height")
    result = [_integer(v, label, minimum, 65536) for v in value]
    if result[0] * result[1] > MAX_SOURCE_PIXELS:
        raise ValueError(label + " exceeds the 64 megapixel source limit")
    return result


def _rect(value, bounds, label):
    if (not isinstance(value, list) or len(value) != 4
            or any(type(v) is not int for v in value)):
        raise ValueError(label + " requires four integer pixel extents")
    l, t, r, b = value
    if not bounds[0] <= l < r <= bounds[2] or not bounds[1] <= t < b <= bounds[3]:
        raise ValueError(label + " must have positive area inside its frame")
    return list(value)


def _point(value, bounds, label):
    point = _sequence(value, 2, label, 0, 65536)
    if not bounds[0] <= point[0] <= bounds[2] or not bounds[1] <= point[1] <= bounds[3]:
        raise ValueError(label + " is outside the selected source frame")
    return point


def _items(value, label, limit):
    if not isinstance(value, list) or len(value) > limit:
        raise ValueError(f"{label} requires a list with at most {limit} entries")
    return value


def _unique(rows, label):
    ids = [row["id"] for row in rows]
    if len(ids) != len(set(ids)):
        raise ValueError(label + " identifiers must be unique")


def _camera_v3(value):
    common = {"projection", "position", "rotationQuaternionWXYZ", "shift", "clip"}
    specific = {"perspective": {"lensMm", "sensorWidthMm", "sensorHeightMm", "sensorFit"},
                "orthographic": {"orthoScale"}}
    if not isinstance(value, dict):
        raise ValueError("camera must be an object")
    projection = _choice(value.get("projection"), specific, "camera.projection")
    _fields(value, common | specific[projection],
            {"projection", "position", "rotationQuaternionWXYZ"} | specific[projection], "camera")
    quaternion = _sequence(value["rotationQuaternionWXYZ"], 4, "camera.rotationQuaternionWXYZ")
    length = math.hypot(*quaternion)
    if length < 1e-12:
        raise ValueError("camera rotation quaternion must be nonzero")
    # Preserve an already normalized value exactly across repeated validation.
    if not math.isclose(length, 1.0, rel_tol=0, abs_tol=8 * math.ulp(1.0)):
        quaternion = [v / length for v in quaternion]
    if next((v for v in quaternion if v), 1) < 0:
        quaternion = [-v for v in quaternion]
    quaternion = [0.0 if v == 0 else v for v in quaternion]
    clip = _sequence(value.get("clip", [0.01, 1000]), 2, "camera.clip", 1e-6, 1e6)
    if clip[0] >= clip[1]:
        raise ValueError("camera near clip must precede far clip")
    result = {"projection": projection, "position": _vector(value["position"], "camera.position"),
              "rotationQuaternionWXYZ": quaternion,
              "shift": _sequence(value.get("shift", [0, 0]), 2, "camera.shift", -10, 10),
              "clip": clip}
    if projection == "perspective":
        result.update(lensMm=_number(value["lensMm"], "camera.lensMm", 0.1, 5000),
                      sensorWidthMm=_number(value["sensorWidthMm"], "camera.sensorWidthMm", 0.1, 1000),
                      sensorHeightMm=_number(value["sensorHeightMm"], "camera.sensorHeightMm", 0.1, 1000),
                      sensorFit=_choice(value["sensorFit"], {"HORIZONTAL", "VERTICAL"}, "camera.sensorFit"))
    else:
        result["orthoScale"] = _number(value["orthoScale"], "camera.orthoScale", 1e-6, 1e6)
    return result


def _native_binding(value, kind):
    if not isinstance(value, dict):
        raise ValueError("landmark.native must be an object")
    binding = _choice(value.get("kind"), {"object-point", "vertex-group"}, "landmark.native.kind")
    common = {"kind", "object"}
    if binding == "object-point":
        _fields(value, common | {"localPoint"}, common, "landmark.native")
        if kind == "surface":
            raise ValueError("surface landmarks require a vertex-group binding")
        return {"kind": binding, "object": _text(value["object"], "landmark.native.object"),
                "localPoint": _vector(value.get("localPoint", [0, 0, 0]), "landmark.native.localPoint")}
    _fields(value, common | {"group", "basisTopologySha256"}, common | {"group"}, "landmark.native")
    if kind == "datum":
        raise ValueError("datum landmarks require an object-point binding")
    result = {"kind": binding, "object": _text(value["object"], "landmark.native.object"),
              "group": _text(value["group"], "landmark.native.group")}
    if "basisTopologySha256" in value:
        result["basisTopologySha256"] = _sha(value["basisTopologySha256"], "basisTopologySha256")
    elif kind == "surface":
        raise ValueError("surface landmarks require basisTopologySha256")
    return result


def _landmarks(values, bounds):
    result = []
    for value in _items(values, "landmarks", 128):
        _fields(value, {"id", "type", "source", "native"}, {"id", "type", "source"}, "landmark")
        kind = _choice(value["type"], {"datum", "control", "surface"}, "landmark.type")
        source = _fields(value["source"], {"pixel", "observation", "uncertaintyPixels"},
                         {"observation"}, "landmark.source")
        observation = _choice(source["observation"], {"visible", "constructed-center", "occluded", "uncertain"},
                              "landmark.source.observation")
        observed = {"observation": observation,
                    "uncertaintyPixels": _number(source.get("uncertaintyPixels", 0), "uncertaintyPixels", 0, 65536)}
        if "pixel" in source:
            if observation == "occluded":
                raise ValueError("an occluded source landmark cannot declare a measured pixel")
            observed["pixel"] = _point(source["pixel"], bounds, "landmark.source.pixel")
        elif observation in {"visible", "constructed-center"}:
            raise ValueError("visible and constructed-center landmarks require a source pixel")
        if observation == "constructed-center" and kind == "surface":
            raise ValueError("a constructed center is a datum, not an observed surface point")
        row = {"id": _id(value["id"], "landmark.id"), "type": kind, "source": observed}
        if "native" in value:
            row["native"] = _native_binding(value["native"], kind)
        result.append(row)
    _unique(result, "landmark")
    return result


def _point_ids(value, known, label):
    if not isinstance(value, list) or len(value) != 2 or any(v not in known for v in value if isinstance(v, str)):
        raise ValueError(label + " requires two known landmark identifiers")
    if any(not isinstance(v, str) or v not in known for v in value) or value[0] == value[1]:
        raise ValueError(label + " requires two distinct known landmark identifiers")
    return list(value)


def _measurements(values, landmarks, regions, bounds):
    result, known, areas = [], {r["id"] for r in landmarks}, {r["id"]: r for r in regions}
    for value in _items(values, "measurements", 128):
        if not isinstance(value, dict):
            raise ValueError("measurement must be an object")
        kind = _choice(value.get("kind"), {"distance2d", "ratio2d", "angle2d", "mask-span"}, "measurement.kind")
        fields = {"distance2d": {"points"}, "ratio2d": {"numerator", "denominator"},
                  "angle2d": {"directions"}, "mask-span": {"axis", "at", "region"}}[kind]
        required = fields - {"region"} if kind == "mask-span" else fields
        _fields(value, {"id", "kind"} | fields, {"id", "kind"} | required, "measurement")
        row = {"id": _id(value["id"], "measurement.id"), "kind": kind}
        if kind in {"distance2d", "ratio2d"}:
            for key in fields:
                row[key] = _point_ids(value[key], known, "measurement." + key)
        elif kind == "angle2d":
            directions = value["directions"]
            if not isinstance(directions, list) or len(directions) != 2:
                raise ValueError("angle2d requires two directions")
            row["directions"] = [_point_ids(pair, known, "measurement.direction") for pair in directions]
        else:
            row["axis"] = _choice(value["axis"], {"x", "y"}, "mask-span.axis")
            row["region"] = value.get("region", "whole")
            if not isinstance(row["region"], str) or row["region"] not in areas:
                raise ValueError("mask-span requires a known region")
            box = areas[row["region"]]["rectPixels"]
            coordinate = 1 if row["axis"] == "x" else 0
            row["at"] = _number(value["at"], "mask-span.at", box[coordinate], box[coordinate + 2])
        result.append(row)
    _unique(result, "measurement")
    return result


def _polygon(value, bounds, label, minimum=3):
    points = _items(value, label, 2048)
    if len(points) < minimum:
        raise ValueError(f"{label} requires at least {minimum} points")
    result = [_point(point, bounds, label) for point in points]
    if len({tuple(point) for point in result}) < minimum:
        raise ValueError(label + " has too few distinct points")
    if minimum == 3:
        twice_area = math.fsum(a[0] * b[1] - b[0] * a[1] for a, b in zip(result, result[1:] + result[:1]))
        if abs(twice_area) < 1e-9:
            raise ValueError(label + " must enclose nonzero area")
    return result


def _silhouette(value, source_bounds):
    if not isinstance(value, dict):
        raise ValueError("silhouette must be an object")
    kind = _choice(value.get("kind"), {"mask", "polygons"}, "silhouette.kind")
    if kind == "mask":
        _fields(value, {"kind", "path", "sha256", "encoding", "provenance", "uncertaintyPixels"},
                {"kind", "path", "sha256"}, "silhouette")
        path = _text(value["path"], "silhouette.path", 1024)
        if (path.startswith("/") or "\\" in path or ":" in path
                or any(part in {"", ".", ".."} for part in path.split("/"))):
            raise ValueError("silhouette.path must be a portable spec-relative path without traversal")
        if value.get("encoding", MASK_ENCODING) != MASK_ENCODING:
            raise ValueError("silhouette mask requires the tri-state label encoding")
        result = {"kind": kind, "path": path, "sha256": _sha(value["sha256"], "silhouette.sha256"),
                  "encoding": MASK_ENCODING}
    else:
        _fields(value, {"kind", "foreground", "holes", "unknown", "outside", "provenance", "uncertaintyPixels"},
                {"kind", "foreground", "outside"}, "silhouette")
        result = {"kind": kind, "outside": _choice(value["outside"], {"background", "unknown"}, "silhouette.outside")}
        count = 0
        for key in ("foreground", "holes", "unknown"):
            rows = _items(value.get(key, []), "silhouette." + key, 64)
            result[key] = [_polygon(p, source_bounds, "silhouette." + key) for p in rows]
            count += sum(len(p) for p in result[key])
        if count > 16384:
            raise ValueError("silhouette exceeds the total polygon-point limit")
    if "provenance" in value:
        result["provenance"] = _text(value["provenance"], "silhouette.provenance", 2048)
    result["uncertaintyPixels"] = _number(value.get("uncertaintyPixels", 0), "silhouette.uncertaintyPixels", 0, 65536)
    return result


def _features(values, bounds, landmarks):
    result, known = [], {row["id"] for row in landmarks}
    for value in _items(values, "features", 64):
        if not isinstance(value, dict):
            raise ValueError("feature must be an object")
        kind = _choice(value.get("kind"), {"through-gap", "ridge", "opening", "crease"}, "feature.kind")
        geometry = "polygon" if kind == "through-gap" else "polyline"
        allowed = {"id", "kind", geometry, "editHint"} | ({"landmarks"} if geometry == "polyline" else set())
        _fields(value, allowed, {"id", "kind", geometry}, "feature")
        row = {"id": _id(value["id"], "feature.id"), "kind": kind,
               geometry: _polygon(value[geometry], bounds, "feature." + geometry, 3 if geometry == "polygon" else 2)}
        if "landmarks" in value:
            names = value["landmarks"]
            if (not isinstance(names, list) or len(names) != len(row[geometry])
                    or any(not isinstance(name, str) or name not in known for name in names)):
                raise ValueError("feature landmarks must identify every corresponding polyline point")
            row["landmarks"] = list(names)
        if "editHint" in value:
            row["editHint"] = _text(value["editHint"], "feature.editHint", 1024)
        result.append(row)
    _unique(result, "feature")
    return result


def validate_review_v3(value):
    """Validate/copy a v3 spec; no source decoding, file reads or native edits.

    Annotation coordinates remain absolute canonical-source pixels.  Source
    frames may select one panel of a sheet; diagnostic coordinates start at
    zero.  Actual input dimensions/digests and native binding availability are
    checked by the read-only observer, not asserted by this schema.
    """
    _fields(value, {"schema", "views", "lighting", "background", "render", "transparent"},
            {"schema", "views", "lighting"}, "review/v3")
    if value["schema"] != SCHEMA_V3:
        raise ValueError("invalid production review/v3 schema")
    if value.get("transparent", True) is not True:
        raise ValueError("review/v3 geometry captures require transparent film")
    light = _fields(value["lighting"], {"center", "radius"}, {"center", "radius"}, "lighting")
    render = _fields(value.get("render", {}), {"samples", "seed", "materialMode", "maxLongEdge", "maxPixels"}, (), "render")
    result = {"schema": SCHEMA_V3, "lighting": {"center": _vector(light["center"], "lighting.center"),
              "radius": _number(light["radius"], "lighting.radius", 1e-6, 1e6)},
              "background": _vector(value.get("background", [0.8, 0.8, 0.8]), "background", 0, 1),
              "transparent": True,
              "render": {"samples": _integer(render.get("samples", 8), "render.samples", 1, 256),
                         "seed": _integer(render.get("seed", 0), "render.seed", 0, 2147483647),
                         "materialMode": _choice(render.get("materialMode", "clay"), {"clay", "authored"}, "render.materialMode"),
                         "maxLongEdge": _integer(render.get("maxLongEdge", 1024), "render.maxLongEdge", 4, 2048),
                         "maxPixels": _integer(render.get("maxPixels", MAX_RASTER_PIXELS), "render.maxPixels", 16, MAX_RASTER_PIXELS)},
              "views": []}
    rows = _items(value["views"], "views", 12)
    if not rows:
        raise ValueError("review must define at least one view")
    names = set()
    for view in rows:
        _fields(view, {"name", "purpose", "frame", "subject", "pose", "camera", "source", "regions", "grid",
                       "landmarks", "measurements", "silhouette", "features"},
                {"name", "purpose", "frame", "camera"}, "view")
        name = view["name"]
        if not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9-]{0,47}", name) or name in names:
            raise ValueError("review names must be unique portable names")
        names.add(name)
        purpose = _choice(view["purpose"], {"reference", "diagnostic"}, "view.purpose")
        frame = _fields(view["frame"], {"imageSize"}, {"imageSize"}, "view.frame")
        size = _size(frame["imageSize"], "frame.imageSize", 4)
        row = {"name": name, "purpose": purpose, "frame": {"imageSize": size}, "camera": _camera_v3(view["camera"])}
        bounds = source_bounds = [0, 0, *size]
        if purpose == "reference":
            source = _fields(view.get("source"), {"sourceSha256", "canonicalImageSize", "framePixels", "cameraBasis", "cameraEvidence"},
                             {"sourceSha256", "canonicalImageSize", "framePixels", "cameraBasis"}, "view.source")
            source_size = _size(source["canonicalImageSize"], "source.canonicalImageSize")
            source_bounds = [0, 0, *source_size]
            bounds = _rect(source["framePixels"], source_bounds, "source.framePixels")
            if size != [bounds[2] - bounds[0], bounds[3] - bounds[1]]:
                raise ValueError("frame.imageSize must equal the selected source frame size")
            row["source"] = {"sourceSha256": _sha(source["sourceSha256"], "source.sourceSha256"),
                             "canonicalImageSize": source_size, "framePixels": bounds,
                             "cameraBasis": _choice(source["cameraBasis"], {"authored-estimate", "source-provided", "calibrated"}, "source.cameraBasis")}
            if "cameraEvidence" in source:
                row["source"]["cameraEvidence"] = _text(source["cameraEvidence"], "source.cameraEvidence", 2048)
        elif any(key in view for key in ("source", "landmarks", "measurements", "silhouette", "features")):
            raise ValueError("diagnostic views cannot declare source observations")
        if "pose" in view:
            pose = _fields(view["pose"], {"frame", "subframe"}, {"frame"}, "pose")
            row["pose"] = {"frame": _integer(pose["frame"], "pose.frame", -1048574, 1048574),
                           "subframe": _number(pose.get("subframe", 0), "pose.subframe", 0, 1)}
            if row["pose"]["subframe"] == 1:
                raise ValueError("pose.subframe must be less than one")
        if "subject" in view:
            subject = _fields(view["subject"], {"objects", "collection"}, (), "subject")
            if set(subject) not in ({"objects"}, {"collection"}):
                raise ValueError("subject must specify exactly objects or collection")
            if "objects" in subject:
                objects = [_text(obj, "subject.objects") for obj in _items(subject["objects"], "subject.objects", 256)]
                if not objects or len(objects) != len(set(objects)):
                    raise ValueError("subject.objects must be nonempty and unique")
                row["subject"] = {"objects": objects}
            else:
                row["subject"] = {"collection": _text(subject["collection"], "subject.collection")}
        regions = []
        for region in _items(view.get("regions", []), "regions", 16):
            _fields(region, {"id", "role", "rectPixels", "detail"}, {"id", "role", "rectPixels"}, "region")
            record = {"id": _id(region["id"], "region.id"),
                      "role": _choice(region["role"], {"context", "target", "protected"}, "region.role"),
                      "rectPixels": _rect(region["rectPixels"], bounds, "region.rectPixels")}
            if "detail" in region:
                detail = _fields(region["detail"], {"mode", "samplingScale", "paddingPixels"}, {"mode"}, "region.detail")
                mode = _choice(detail["mode"], {"magnify", "rerender"}, "detail.mode")
                scale = _integer(detail.get("samplingScale", 1), "detail.samplingScale", 1, 4)
                if scale not in (1, 2, 4) or (mode == "magnify" and scale != 1):
                    raise ValueError("samplingScale must be 1, 2 or 4; magnify uses existing sampling")
                record["detail"] = {"mode": mode, "samplingScale": scale,
                                    "paddingPixels": _integer(detail.get("paddingPixels", 16 if mode == "rerender" else 0), "detail.paddingPixels", 0, 256)}
            regions.append(record)
        _unique(regions, "region")
        whole = next((region for region in regions if region["id"] == "whole"), None)
        if whole is None:
            whole = {"id": "whole", "role": "context", "rectPixels": list(bounds)}
            regions.insert(0, whole)
        if whole["rectPixels"] != bounds or whole["role"] != "context" or "detail" in whole:
            raise ValueError("a context region named whole must cover the full frame without a detail override")
        if len(regions) > 16:
            raise ValueError("a view supports at most sixteen regions including whole")
        if sum("detail" in region for region in regions) > 4:
            raise ValueError("a view supports at most four requested detail regions")
        row["regions"] = regions
        if "grid" in view:
            grid = _fields(view["grid"], {"divisions", "showSourcePixels", "enabled"}, (), "grid")
            divisions = grid.get("divisions", [10, 10])
            if not isinstance(divisions, list) or len(divisions) != 2:
                raise ValueError("grid.divisions requires two integers")
            divisions = [_integer(v, "grid.divisions", 1, 100) for v in divisions]
            if any(type(grid.get(key, True)) is not bool for key in ("showSourcePixels", "enabled")):
                raise ValueError("grid display options must be booleans")
            row["grid"] = {"divisions": divisions, "showSourcePixels": grid.get("showSourcePixels", True), "enabled": grid.get("enabled", True)}
        if purpose == "reference":
            row["landmarks"] = _landmarks(view.get("landmarks", []), bounds)
            row["measurements"] = _measurements(view.get("measurements", []), row["landmarks"], regions, bounds)
            row["features"] = _features(view.get("features", []), bounds, row["landmarks"])
            if "silhouette" in view:
                row["silhouette"] = _silhouette(view["silhouette"], source_bounds)
        capture_plan(row, result["render"])
        for region in regions:
            if "detail" in region:
                capture_plan(row, result["render"], region)
        result["views"].append(row)
    if len(json.dumps(result, ensure_ascii=False, allow_nan=False).encode("utf-8")) > MAX_REVIEW_BYTES:
        raise ValueError("normalized review exceeds the 256 KiB specification limit")
    return result


def capture_plan(view, render, region=None):
    """Plan bounded sampling without changing the authored film aspect.

    Pixel/source transforms address the *cropped output*, using continuous
    top-left coordinates.  ``renderPixels`` are exclusive integer bounds in
    ``fullImageSize``. ``border`` uses Blender's bottom-left convention.  Its
    fractions fall one quarter pixel inside the desired integer bin so float32
    storage cannot round a pixel boundary into the preceding pixel.
    """
    width, height = view["frame"]["imageSize"]
    frame = list(view.get("source", {}).get("framePixels", [0, 0, width, height]))
    long_edge, budget = render["maxLongEdge"], render["maxPixels"]
    factor = min(1.0, long_edge / max(width, height), math.sqrt(budget / (width * height)))
    rw, rh = max(4, int(round(width * factor))), max(4, int(round(height * factor)))
    if rw * rh > budget:
        if rw >= rh:
            rw = max(4, budget // rh)
        else:
            rh = max(4, budget // rw)
    detail = region.get("detail", {}) if region else {}
    scale = detail.get("samplingScale", 1) if detail.get("mode") == "rerender" else 1
    rw, rh = rw * scale, rh * scale
    if max(rw, rh) > MAX_VIRTUAL_SIDE or rw * rh > MAX_VIRTUAL_PIXELS:
        raise ValueError("detail exceeds the virtual full-frame render budget; reduce its sampling scale")
    requested = list(region["rectPixels"] if region else frame)
    padding = detail.get("paddingPixels", 0)
    padded = [max(frame[0], requested[0] - padding), max(frame[1], requested[1] - padding),
              min(frame[2], requested[2] + padding), min(frame[3], requested[3] + padding)]
    # Integer arithmetic avoids losing a pixel through float floor/ceil at an
    # exact source-frame boundary.
    left = ((padded[0] - frame[0]) * rw) // width
    top = ((padded[1] - frame[1]) * rh) // height
    right = ((padded[2] - frame[0]) * rw + width - 1) // width
    bottom = ((padded[3] - frame[1]) * rh + height - 1) // height
    cw, ch = right - left, bottom - top
    if cw * ch > MAX_RASTER_PIXELS:
        raise ValueError("capture exceeds the one megapixel output budget including detail padding")
    sx, sy = width / rw, height / rh
    ratio = sx / sy
    aspect = [ratio, 1.0] if ratio >= 1 else [1.0, 1.0 / ratio]
    if max(aspect) > 200:
        raise ValueError("frame aspect cannot be represented within Blender pixel-aspect limits at this raster size")
    ox, oy = frame[0] + left * sx, frame[1] + top * sy
    def fraction(pixel, total):
        return 0.0 if pixel == 0 else 1.0 if pixel == total else (pixel + 0.25) / total
    cropped = [left, top, right, bottom] != [0, 0, rw, rh]
    return {"fullImageSize": [rw, rh], "imageSize": [cw, ch], "framePixels": frame,
            "renderPixels": [left, top, right, bottom], "requestedSourcePixels": requested,
            "sourcePixels": [ox, oy, frame[0] + right * sx, frame[1] + bottom * sy],
            "pixelAspect": aspect, "pixelToSource": [sx, 0.0, ox, 0.0, sy, oy],
            "sourceToPixel": [1.0 / sx, 0.0, -ox / sx, 0.0, 1.0 / sy, -oy / sy],
            "border": [fraction(left, rw), fraction(rh - bottom, rh), fraction(right, rw), fraction(rh - top, rh)] if cropped else None,
            "samplingScale": scale, "paddingPixels": padding}


def raster_to_source(point, plan):
    """Map a cropped raster coordinate to canonical source pixels, unclamped."""
    x, y = _sequence(list(point), 2, "raster point", -1e12, 1e12)
    a, b, c, d, e, f = plan["pixelToSource"]
    return [a * x + b * y + c, d * x + e * y + f]


def source_to_raster(point, plan):
    """Map canonical source pixels into a cropped raster, unclamped."""
    x, y = _sequence(list(point), 2, "source point", -1e12, 1e12)
    a, b, c, d, e, f = plan["sourceToPixel"]
    return [a * x + b * y + c, d * x + e * y + f]


def capture_key_inputs(specification, view, region=None):
    """Image conditions only; caller adds native digest and runtime versions.

    Landmark definitions/measurements are deliberately absent.  Reusing an
    image does not authorize reusing native point observations after bindings
    change.  An omitted pose must be supplemented by the actual saved pose.
    """
    return {"pipeline": "refas-reference-capture/v1", "camera": view["camera"], "frame": view["frame"],
            "pose": view.get("pose"), "subject": view.get("subject"), "render": specification["render"],
            "lighting": specification["lighting"], "background": specification["background"],
            "plan": capture_plan(view, specification["render"], region)}


def capture_spec_sha256(specification, view, region=None):
    return hashlib.sha256(json.dumps(capture_key_inputs(specification, view, region), sort_keys=True,
                                    separators=(",", ":"), allow_nan=False).encode()).hexdigest()
