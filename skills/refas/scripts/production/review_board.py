"""Bounded source-coordinate comparison boards; no fitting or acceptance score.

All columns in a row share one source rectangle and one display transform.
Images are disposable display inputs; the JSON report owns the observations.
"""
from __future__ import annotations

import math
from pathlib import Path


MAX_BOARD_PIXELS = 16 * 1024 * 1024
CELL_WIDTH = 640
MAX_IMAGE_HEIGHT = 520
MARGIN = 16
SOURCE_COLOR = (219, 65, 74)
CANDIDATE_COLOR = (0, 147, 179)
BASELINE_COLOR = (102, 109, 122)
FEATURE_COLOR = (168, 104, 0)


def _pillow():
    from .reference_review import _pillow as dependency
    _, Image, _, _ = dependency()
    from PIL import ImageDraw, ImageFont
    return Image, ImageDraw, ImageFont


def _text(draw, position, text, *, font, fill=(39, 49, 66), width=None):
    text = str(text).encode("ascii", "replace").decode("ascii")
    if width:
        while text and draw.textlength(text, font=font) > width:
            text = text[:-4] + "..." if len(text) > 4 else ""
    draw.text(position, text, font=font, fill=fill)


def display_transform(source_rect, size):
    """Six-coefficient source-pixel to panel-pixel affine transform."""
    l, t, r, b = source_rect
    sx, sy = size[0]/(r-l), size[1]/(b-t)
    return [sx, 0.0, -l*sx, 0.0, sy, -t*sy]


def _point(point, matrix):
    return (point[0]*matrix[0] + matrix[2], point[1]*matrix[4] + matrix[5])


def _crop(image, image_rect, source_rect, size, background, *, labels=False):
    Image, _, _ = _pillow()
    l, t, r, b = image_rect
    w, h = image.size
    box = ((source_rect[0]-l)*w/(r-l), (source_rect[1]-t)*h/(b-t),
           (source_rect[2]-l)*w/(r-l), (source_rect[3]-t)*h/(b-t))
    sampled = image.transform(size, Image.Transform.EXTENT, box,
                              resample=Image.Resampling.NEAREST if labels else Image.Resampling.BICUBIC,
                              fillcolor=0 if labels else (0, 0, 0, 0))
    if labels:
        return sampled
    base = Image.new("RGBA", size, (*background, 255))
    base.alpha_composite(sampled)
    sampled.close()
    rgb = base.convert("RGB")
    base.close()
    return rgb


def _grid(image, specification, source_rect, font):
    Image, ImageDraw, _ = _pillow()
    grid = specification.get("grid", {})
    if not grid.get("enabled", False):
        return
    frame = specification.get("source", {}).get("framePixels", [0, 0, *specification["frame"]["imageSize"]])
    transform = display_transform(source_rect, image.size)
    overlay = Image.new("RGBA", image.size)
    draw = ImageDraw.Draw(overlay)
    labels = []
    nx, ny = grid.get("divisions", [10, 10])
    for axis, count in ((0, nx), (1, ny)):
        for index in range(count+1):
            value = frame[axis] + (frame[axis+2]-frame[axis])*index/count
            if not source_rect[axis] <= value <= source_rect[axis+2]:
                continue
            position = (value-source_rect[axis])*transform[0 if axis == 0 else 4]
            if axis == 0:
                draw.line((position, 0, position, image.height), fill=(34, 57, 79, 58))
            else:
                draw.line((0, position, image.width, position), fill=(34, 57, 79, 58))
            if grid.get("showSourcePixels", True) and count <= 20 and index not in {0, count}:
                if 15 <= position < (image.width if axis == 0 else image.height)-28:
                    labels.append(((position+3, 3) if axis == 0 else (3, position+3), f"{value:g}"))
    for axis in (0, 1):
        value = (frame[axis]+frame[axis+2])/2
        if source_rect[axis] <= value <= source_rect[axis+2]:
            position = (value-source_rect[axis])*transform[0 if axis == 0 else 4]
            draw.line((position, 0, position, image.height) if axis == 0 else (0, position, image.width, position),
                      fill=(34, 57, 79, 105), width=1)
    previous_boxes = []
    for (x, y), text in labels:
        bounds = draw.textbbox((x, y), text, font=font)
        box = (bounds[0]-2, bounds[1]-1, bounds[2]+2, bounds[3]+1)
        if any(box[0] < old[2]+3 and box[2]+3 > old[0] and box[1] < old[3]+3 and box[3]+3 > old[1]
               for old in previous_boxes):
            continue
        draw.rectangle(box, fill=(248, 250, 252, 255))
        _text(draw, (x, y), text, font=font, fill=(36, 50, 67, 255))
        previous_boxes.append(box)
    image.paste(overlay, (0, 0), overlay)
    overlay.close()


def _arrow(draw, a, b, color):
    draw.line((*a, *b), fill=color, width=2)
    dx, dy = b[0]-a[0], b[1]-a[1]
    length = math.hypot(dx, dy)
    if length < 5:
        return
    ux, uy = dx/length, dy/length
    draw.polygon([b, (b[0]-6*ux+3*uy, b[1]-6*uy-3*ux),
                  (b[0]-6*ux-3*uy, b[1]-6*uy+3*ux)], fill=color)


def _annotations(image, panel, source_rect, column, font, *, whole):
    _, ImageDraw, _ = _pillow()
    draw = ImageDraw.Draw(image)
    specification = panel["specification"]
    transform = display_transform(source_rect, image.size)
    color = SOURCE_COLOR if column == "source" else BASELINE_COLOR if column == "baseline" else CANDIDATE_COLOR
    if whole:
        for region in specification["regions"]:
            if region["id"] == "whole":
                continue
            l, t = _point(region["rectPixels"][:2], transform)
            r, b = _point(region["rectPixels"][2:], transform)
            edge = (55, 131, 92) if region["role"] == "protected" else FEATURE_COLOR
            draw.rectangle((l, t, r, b), outline=edge, width=1)
            _text(draw, (l+3, t+3), region["id"], font=font, fill=edge, width=max(0, r-l-4))
    for item in panel["measurements"]["landmarks"]:
        key = "sourcePixel" if column == "source" else column+"Pixel"
        point = item.get(key)
        if column == "overlay":
            point = item.get("sourcePixel")
        if point is None or not (source_rect[0] <= point[0] <= source_rect[2] and source_rect[1] <= point[1] <= source_rect[3]):
            continue
        x, y = _point(point, transform)
        draw.ellipse((x-3, y-3, x+3, y+3), outline=color, width=2)
        _text(draw, (x+5, y+3), item["id"], font=font, fill=color, width=image.width-x-5)
        if column == "overlay" and item.get("candidatePixel") is not None:
            end = _point(item["candidatePixel"], transform)
            _arrow(draw, (x, y), end, CANDIDATE_COLOR)
    by_feature = {item["id"]: item for item in panel["measurements"]["features"]}
    for feature in specification.get("features", []):
        points = feature.get("polyline", feature.get("polygon"))
        feature_color = FEATURE_COLOR
        if column in {"baseline", "candidate"}:
            native = by_feature[feature["id"]].get(column+"Shape", {}).get("polyline")
            if native:
                points = native
                feature_color = color
        mapped = [_point(point, transform) for point in points]
        if feature["kind"] == "through-gap":
            mapped.append(mapped[0])
        draw.line(mapped, fill=feature_color, width=2)
    landmarks = {row["id"]: row for row in panel["measurements"]["landmarks"]}
    for definition in specification.get("measurements", [])[:4]:
        if definition["kind"] != "distance2d" or column == "overlay":
            continue
        key = "sourcePixel" if column == "source" else column+"Pixel"
        points = [landmarks[name].get(key) for name in definition["points"]]
        if any(point is None for point in points):
            continue
        a, b = [_point(point, transform) for point in points]
        draw.line((*a, *b), fill=color, width=1)
        for x, y in (a, b):
            draw.line((x-3, y-3, x+3, y+3), fill=color)
        distance = math.dist(*points)
        _text(draw, ((a[0]+b[0])/2+3, (a[1]+b[1])/2+3), f"{distance:.1f}px", font=font, fill=color)
    measured = {row["id"]: row for row in panel["measurements"]["measurements"]}
    for definition in specification.get("measurements", [])[:4]:
        if definition["kind"] != "mask-span" or column == "overlay":
            continue
        spans = measured[definition["id"]].get(column)
        if not spans or spans.get("status") != "measured":
            continue
        at = spans["sampledAt"]
        axis = definition["axis"]
        for span in spans["spans"]:
            points = ([[span["start"], at], [span["end"], at]] if axis == "x" else
                      [[at, span["start"]], [at, span["end"]]])
            a, b = [_point(point, transform) for point in points]
            draw.line((*a, *b), fill=color, width=2)
            for x, y in (a, b):
                draw.line((x, y-4, x, y+4) if axis == "x" else (x-4, y, x+4, y), fill=color, width=2)
            if all(source_rect[0] <= point[0] <= source_rect[2] and source_rect[1] <= point[1] <= source_rect[3] for point in points):
                _text(draw, ((a[0]+b[0])/2+4, (a[1]+b[1])/2+4), f"{definition['id']}: {span['width']:.1f}px", font=font, fill=color)


def _contours(panel, capture, source_rect, size, background):
    from .reference_review import _sample_mask, _geometry_bytes
    from .reference_measure import boundary_mask
    Image, _, _ = _pillow()
    result = _crop(capture["image"], capture["sourceRectPixels"], source_rect, size, background)
    with Image.new("RGB", size, (245, 247, 249)) as neutral:
        faded = Image.blend(result, neutral, .75)
    result.close()
    result = faded
    source = panel.get("sourceMask")
    if source is None:
        return result
    with _sample_mask(source, capture) as sampled:
        labels = sampled.tobytes()
    known = bytes(value != 128 for value in labels)
    original = bytes(value == 255 for value in labels)
    current = _geometry_bytes(capture)
    for values, color in ((original, SOURCE_COLOR), (current, CANDIDATE_COLOR)):
        edges = boundary_mask(values, *capture["imageSize"], known=known)
        raw = Image.frombytes("L", tuple(capture["imageSize"]), bytes(255*value for value in edges))
        try:
            selected = _crop(raw, capture["sourceRectPixels"], source_rect, size, background, labels=True)
            try:
                result.paste(color, (0, 0, size[0], size[1]), selected)
            finally:
                selected.close()
        finally:
            raw.close()
    unknown = Image.frombytes("L", tuple(capture["imageSize"]), bytes(90 if value == 128 else 0 for value in labels))
    try:
        selected = _crop(unknown, capture["sourceRectPixels"], source_rect, size, background, labels=True)
        try:
            result.paste((153, 137, 171), (0, 0, size[0], size[1]), selected)
        finally:
            selected.close()
    finally:
        unknown.close()
    return result


def _rows(panel):
    regions = panel["specification"]["regions"]
    whole = next(region for region in regions if region["id"] == "whole")
    details = [region for region in regions if region["id"] != "whole" and
               ("detail" in region or region["role"] in {"target", "protected"})]
    if len(details) > 4:
        raise ValueError("a review board supports at most four detail rows per view")
    return [whole, *details]


def _summary(panel, region):
    row = next(row for row in panel["measurements"]["regions"] if row["id"] == region["id"])
    measured = row.get("candidate", {})
    if not measured:
        return "Source silhouette: " + row.get("reason", "not annotated")
    occupancy = measured.get("occupancy", {})
    iou = occupancy.get("iou")
    contour = measured.get("contour", {}).get("sourceToCandidate", {})
    p95 = contour.get("p95Pixels")
    parts = ["IoU " + (f"{iou:.4f}" if iou is not None else "unavailable"),
             "source->candidate p95 " + (f"{p95:.2f}px" if p95 is not None else "unavailable"),
             f"unknown {occupancy.get('unknownPixels', 0)} samples"]
    if row.get("deltaIou") is not None:
        parts.append(f"delta IoU {row['deltaIou']:+.4f}")
    return " | ".join(parts)


def _measurement_summary(panel):
    values = []
    for row in panel["measurements"]["measurements"][:4]:
        if row["kind"] == "mask-span":
            source = ",".join(f"{span['width']:.2f}" for span in row.get("source", {}).get("spans", [])) or "unavailable"
            current = ",".join(f"{span['width']:.2f}" for span in row.get("candidate", {}).get("spans", [])) or "unavailable"
        else:
            source = f"{row['sourceValue']:.3g}" if row.get("sourceValue") is not None else "unavailable"
            current = f"{row['candidateValue']:.3g}" if row.get("candidateValue") is not None else "unavailable"
        values.append(f"{row['id']}: source {source}, candidate {current} ({row.get('unit', 'projected')})")
    return " | ".join(values)


def validate_board_budget(specifications, baseline=False):
    """Reject excess selected detail/pixel work before a native render starts."""
    maximum_columns, height = 0, 106
    for specification in specifications:
        maximum_columns = max(maximum_columns, 1 + int(baseline) + 2*int(specification["purpose"] == "reference"))
        for region in _rows({"specification": specification}):
            l, t, r, b = region["rectPixels"]
            scale = min(CELL_WIDTH/(r-l), MAX_IMAGE_HEIGHT/(b-t))
            height += max(1, round((b-t)*scale)) + 100
        height += 62
    width = maximum_columns*CELL_WIDTH + (maximum_columns+1)*MARGIN
    if width*height > MAX_BOARD_PIXELS:
        raise ValueError("review board exceeds 16,777,216 pixels; select fewer views or detail regions")
    return [width, height]


def render_board(panels, output_path, *, background=(.8, .8, .8)):
    """Write one deterministic PNG; return compact layout/scale provenance."""
    Image, ImageDraw, ImageFont = _pillow()
    if not panels or len(panels) > 4:
        raise ValueError("a board requires one to four selected views")
    regular, small, heading = (ImageFont.load_default(size=size) for size in (16, 12, 21))
    background = tuple(round(255*value) for value in background)
    sections = []
    maximum_columns = 0
    total_height = 70
    for panel in panels:
        columns = (["source"] if panel["sourcePath"] else []) + (["baseline"] if panel["baseline"] else []) + ["candidate"]
        if panel["sourcePath"]:
            columns.append("overlay")
        maximum_columns = max(maximum_columns, len(columns))
        rows = []
        for region in _rows(panel):
            l, t, r, b = region["rectPixels"]
            scale = min(CELL_WIDTH/(r-l), MAX_IMAGE_HEIGHT/(b-t))
            size = (max(1, round((r-l)*scale)), max(1, round((b-t)*scale)))
            height = size[1] + 100
            rows.append((region, size, height))
            total_height += height
        sections.append((panel, columns, rows))
        total_height += 62
    width = maximum_columns*CELL_WIDTH + (maximum_columns+1)*MARGIN
    total_height += 36
    if width*total_height > MAX_BOARD_PIXELS:
        raise ValueError("review board exceeds 16,777,216 pixels; select fewer views or detail regions")
    canvas = Image.new("RGB", (width, total_height), (245, 247, 250))
    layout, y = [], 70
    try:
        draw = ImageDraw.Draw(canvas)
        draw.rectangle((0, 0, width, 57), fill=(31, 44, 62))
        _text(draw, (MARGIN, 11), "SOURCE REFERENCE REVIEW", font=heading, fill=(255, 255, 255))
        _text(draw, (MARGIN, 35), "Red: source  |  Cyan: candidate  |  Amber: source feature guides  |  Purple: unknown  |  Inspect whole shape, then details", font=small,
              fill=(209, 220, 234), width=width-2*MARGIN)
        for panel, columns, rows in sections:
            specification = panel["specification"]
            _text(draw, (MARGIN, y), specification["name"] + "  /  " + specification["purpose"], font=heading)
            basis = specification.get("source", {}).get("cameraBasis", "diagnostic; no source fit measured")
            _text(draw, (MARGIN, y+25), "Camera basis: " + basis + " | All columns share source coordinates; values are projected pixels.", font=small)
            y += 52
            source_image = Image.open(panel["sourcePath"]) if panel["sourcePath"] else None
            try:
                for region, size, row_height in rows:
                    rect = region["rectPixels"]
                    title = f"{region['id']}  [{region['role']}]  source rect " + ", ".join(f"{v:g}" for v in rect)
                    _text(draw, (MARGIN, y), title, font=regular)
                    captures = {}
                    for role in ("candidate", "baseline"):
                        capture = panel.get(role)
                        if capture:
                            captures[role] = next((item for item in capture.get("details", []) if item["region"] == region["id"]), capture)
                    for index, column in enumerate(columns):
                        x = MARGIN + index*(CELL_WIDTH+MARGIN)
                        image_x = x + (CELL_WIDTH-size[0])//2
                        image_y = y+39
                        _text(draw, (x, y+21), {"source": "SOURCE", "baseline": "BASELINE", "candidate": "CANDIDATE",
                                              "overlay": "CONTOURS + DISPLACEMENT"}[column], font=small)
                        if column == "source":
                            image_rect = [0, 0, *source_image.size]
                            picture = _crop(source_image, image_rect, rect, size, background)
                        elif column == "overlay":
                            picture = _contours(panel, captures["candidate"], rect, size, background)
                        else:
                            captured = captures[column]
                            picture = _crop(captured["image"], captured["sourceRectPixels"], rect, size, background)
                        try:
                            _grid(picture, specification, rect, small)
                            _annotations(picture, panel, rect, column, small, whole=region["id"] == "whole")
                            canvas.paste(picture, (image_x, image_y))
                            draw.rectangle((image_x, image_y, image_x+size[0]-1, image_y+size[1]-1), outline=(190, 200, 211))
                        finally:
                            picture.close()
                        if column == "source":
                            note = f"Original {source_image.width}x{source_image.height}; canonical orientation"
                        else:
                            captured = captures.get(column, captures["candidate"])
                            mode = "rerender" if "region" in captured else "whole sampling" if region["id"] == "whole" else "magnify only"
                            a, b, c, d = captured["sourceRectPixels"]
                            density = captured["imageSize"][0]/(c-a)
                            note = f"{mode}; {density:.3g} render px/source px"
                        _text(draw, (x, image_y+size[1]+5), note, font=small, width=CELL_WIDTH)
                        layout.append({"view": specification["name"], "region": region["id"], "column": column,
                                       "sourceRectPixels": rect, "boardRectPixels": [image_x, image_y, image_x+size[0], image_y+size[1]],
                                       "sourceToPanel": display_transform(rect, size)})
                    _text(draw, (MARGIN, y+size[1]+62), _summary(panel, region), font=small, width=width-2*MARGIN)
                    if region["id"] == "whole":
                        _text(draw, (MARGIN, y+size[1]+79), _measurement_summary(panel), font=small, width=width-2*MARGIN)
                    y += row_height
            finally:
                if source_image:
                    source_image.close()
            y += 10
        _text(draw, (MARGIN, total_height-25), "Observations support visual review. No likeness, assembly or functional acceptance is inferred.", font=small)
        canvas.save(output_path, format="PNG", optimize=False)
    finally:
        canvas.close()
    return {"imageSize": [width, total_height], "bytes": Path(output_path).stat().st_size,
            "layout": layout, "coordinateSpace": "canonical-source-pixels", "maxPixels": MAX_BOARD_PIXELS}
