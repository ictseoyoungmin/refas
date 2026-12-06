"""Bounded, declarative native intersection observations; no executable paths."""
from __future__ import annotations

import copy
import math


SCHEMA = "refas.intersection-spec/v1"


def _finite(value, field):
    try:
        finite = type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        finite = False
    if not finite:
        raise ValueError(field + " must be a finite number, not a boolean")
    return value


def validate_intersection_spec(value):
    """Validate portable JSON before any Blender property can be modified."""
    fields = {"schema", "states", "toleranceM", "maxTests", "maxDetails", "allowedContacts"}
    if not isinstance(value, dict) or set(value) - fields or value.get("schema") != SCHEMA:
        raise ValueError("intersection specification must use " + SCHEMA + " and known fields")
    result = copy.deepcopy(value)
    tolerance = _finite(result.get("toleranceM", 1e-6), "toleranceM")
    if not 0 < tolerance <= 0.01:
        raise ValueError("toleranceM must be positive and at most 0.01 metres")
    result["toleranceM"] = tolerance
    for key, default, limit in (("maxTests", 2000000, 100000000), ("maxDetails", 16, 128)):
        number = result.get(key, default)
        if type(number) is not int or not 1 <= number <= limit:
            raise ValueError(key + " must be a positive integer at most " + str(limit))
        result[key] = number
    states = result.setdefault("states", [])
    if not isinstance(states, list) or len(states) > 256:
        raise ValueError("states must be a list with at most 256 named samples")
    names = set()
    for state in states:
        if not isinstance(state, dict) or set(state) - {"name", "frame", "properties"}:
            raise ValueError("each intersection state requires known name/frame/properties fields")
        name = state.get("name")
        if (not isinstance(name, str) or not name.strip() or len(name) > 128 or name in names
                or name == "saved-state" or name.startswith("frame-")):
            raise ValueError("intersection state names must be unique nonempty strings under 129 characters")
        names.add(name)
        if "frame" in state and (type(state["frame"]) is not int or not -1048574 <= state["frame"] <= 1048574):
            raise ValueError("intersection state frame must be an integer in Blender's supported range")
        properties = state.setdefault("properties", [])
        if not isinstance(properties, list) or len(properties) > 256:
            raise ValueError("state properties must be a list with at most 256 scalar controls")
        seen = set()
        for item in properties:
            if not isinstance(item, dict) or set(item) != {"object", "property", "value"}:
                raise ValueError("state properties require exact object, property and value fields")
            key = (item["object"], item["property"])
            if any(not isinstance(x, str) or not x.strip() or len(x) > 256 for x in key):
                raise ValueError("state object and property must be exact nonempty names")
            if key in seen:
                raise ValueError("a state cannot assign the same property twice")
            seen.add(key)
            _finite(item["value"], "state property value")
    contacts = result.setdefault("allowedContacts", [])
    if not isinstance(contacts, list) or len(contacts) > 512:
        raise ValueError("allowedContacts must be a list with at most 512 bounded regions")
    allowed_kinds = {"crossing", "coplanar-overlap", "containment", "self-intersection"}
    for contact in contacts:
        if not isinstance(contact, dict) or set(contact) != {"objects", "kinds", "boundsM", "reason"}:
            raise ValueError("each allowed contact requires objects, kinds, boundsM and reason")
        pair, kinds, bounds, reason = (contact[k] for k in ("objects", "kinds", "boundsM", "reason"))
        if not isinstance(pair, list) or len(pair) != 2 or any(not isinstance(x, str) or not x.strip() for x in pair):
            raise ValueError("allowed contact objects must contain two exact names")
        if (not isinstance(kinds, list) or not kinds or any(not isinstance(k, str) for k in kinds)
                or len(set(kinds)) != len(kinds) or set(kinds) - allowed_kinds):
            raise ValueError("allowed contact kinds must name unique supported intersection kinds")
        if not isinstance(reason, str) or not reason.strip() or len(reason) > 2000:
            raise ValueError("allowed contact needs a concrete reason under 2001 characters")
        if not isinstance(bounds, dict) or set(bounds) != {"min", "max"}:
            raise ValueError("allowed contact boundsM requires min and max")
        for edge in ("min", "max"):
            if not isinstance(bounds[edge], list) or len(bounds[edge]) != 3:
                raise ValueError("contact boundsM coordinates require three numbers")
            for coordinate in bounds[edge]:
                _finite(coordinate, "contact boundsM")
        if any(a >= b for a, b in zip(bounds["min"], bounds["max"])):
            raise ValueError("contact boundsM must enclose a finite, positive-size region")
        if (not math.isfinite(sum(float(x) * float(x) for edge in bounds.values() for x in edge))
                or not math.isfinite(sum((float(b) - float(a)) * (float(b) - float(a))
                                        for a, b in zip(bounds["min"], bounds["max"])))):
            raise ValueError("contact boundsM exceeds finite coordinate calculation range")
    return result


def default_intersection_spec():
    return validate_intersection_spec({"schema": SCHEMA})
