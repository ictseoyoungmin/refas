"""Source-bound, read-only native review orchestration.

Pillow is imported only by image operations.  This module does not approve
geometry, execute an authoring script or mutate committed model revisions.
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import math
import os
from pathlib import Path
import shutil
import struct
import sys
import tempfile
import time
import uuid
import zlib


SCHEMA = "refas.production.reference-review/v1"
DECODE_POLICY = "exif-canonical-srgb/v1"
SOURCE_FORMATS = ("PNG", "JPEG", "WEBP")
MASK_ENCODING = "0=background,128=unknown,255=foreground"
MAX_SOURCE_PIXELS = 64 * 1024 * 1024
MAX_WEBP_BYTES = 256 * 1024 * 1024
MAX_REPORT_BYTES = 2 * 1024 * 1024
MAX_SPEC_BYTES = 256 * 1024
MAX_RASTER_PIXELS = 1024 * 1024


def _project():
    from . import project
    return project


def _pillow():
    try:
        import PIL
        from PIL import Image, ImageCms, ImageOps
    except ImportError as exc:
        requirement = Path(__file__).resolve().parents[2] / "requirements-review.txt"
        raise ValueError("reference review requires Pillow in this Python environment; install with "
                         + repr(sys.executable) + " -m pip install -r " + repr(str(requirement))) from exc
    try:
        major = int(PIL.__version__.split(".")[0])
    except (ValueError, AttributeError) as exc:
        raise ValueError("cannot identify the installed Pillow version") from exc
    if not 12 <= major < 14:
        raise ValueError("reference review supports Pillow >=12,<14; installed " + PIL.__version__)
    return PIL, Image, ImageCms, ImageOps


def check_review_dependencies():
    """Probe the host image path before paying for any native render."""
    PIL, Image, ImageCms, ImageOps = _pillow()
    formats, unavailable = [], {}
    try:
        for format_name in SOURCE_FORMATS:
            try:
                payload = io.BytesIO()
                with Image.new("RGB", (3, 2), (40, 90, 160)) as example:
                    example.save(payload, format=format_name)
                payload.seek(0)
                with Image.open(payload, formats=[format_name]) as decoded:
                    decoded.load()
                    if decoded.size != (3, 2):
                        raise ValueError("image codec changed dimensions")
            except (OSError, ValueError, RuntimeError, AttributeError, KeyError, EOFError) as exc:
                if format_name != "WEBP":
                    raise
                unavailable[format_name] = str(exc)
            else:
                formats.append(format_name)
        with Image.new("RGB", (3, 2)) as example:
            example.getexif()[274] = 6
            oriented = ImageOps.exif_transpose(example)
            try:
                if oriented.size != (2, 3):
                    raise ValueError("EXIF transpose probe failed")
            finally:
                oriented.close()
            profile = ImageCms.createProfile("sRGB")
            converted = ImageCms.profileToProfile(example, profile, profile, outputMode="RGB")
            converted.close()
    except (OSError, ValueError, RuntimeError, AttributeError, KeyError, EOFError) as exc:
        raise ValueError("Pillow reference-review codec/EXIF/ICC probe failed: " + str(exc)) from exc
    result = {"status": "available", "python": sys.executable, "pillowVersion": PIL.__version__,
              "formats": formats, "exifTranspose": True, "iccToSrgb": True,
              "decodePolicy": DECODE_POLICY}
    if unavailable:
        result["unavailableFormats"] = unavailable
    return result


def check_review_dependency():
    """Public singular spelling used by the CLI doctor and project wrapper."""
    return check_review_dependencies()


def _sha(path):
    return _project().digest(path)


def _json_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                    ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def _host_pipeline_version():
    digest = hashlib.sha256()
    for name in ("reference_review.py", "reference_measure.py", "review_board.py"):
        digest.update(Path(__file__).with_name(name).read_bytes())
    return digest.hexdigest()


def _no_symlinks(path):
    path = Path(os.path.abspath(Path(path).expanduser()))
    for part in [path, *path.parents]:
        if part.is_symlink():
            raise ValueError("review paths cannot traverse symbolic links: " + str(path))
    return path


def _source_matrix(orientation, width, height):
    # Continuous pixel corners. Pixel centres obey the same affine mapping.
    return {
        1: [[1, 0, 0], [0, 1, 0], [0, 0, 1]],
        2: [[-1, 0, width], [0, 1, 0], [0, 0, 1]],
        3: [[-1, 0, width], [0, -1, height], [0, 0, 1]],
        4: [[1, 0, 0], [0, -1, height], [0, 0, 1]],
        5: [[0, 1, 0], [1, 0, 0], [0, 0, 1]],
        6: [[0, -1, height], [1, 0, 0], [0, 0, 1]],
        7: [[0, -1, height], [-1, 0, width], [0, 0, 1]],
        8: [[0, 1, 0], [-1, 0, width], [0, 0, 1]],
    }[orientation]


def _check_webp_header(path):
    # Pillow's WebP decoder reads the whole file and allocates its canvas in
    # Image.open(), before our common decoded-size check. Inspect only the
    # fixed RIFF/VP8 header first, including on supported Pillow 12 releases.
    with path.open("rb") as stream:
        header = stream.read(30)
    if header[:4] != b"RIFF" or header[8:12] != b"WEBP":
        return
    encoded_size = path.stat().st_size
    if encoded_size > MAX_WEBP_BYTES:
        raise ValueError("WebP reference exceeds the 256-MiB encoded-file budget")
    if len(header) < 25 or int.from_bytes(header[4:8], "little") + 8 != encoded_size:
        raise ValueError("cannot decode the captured reference image: invalid WebP RIFF size")
    chunk, chunk_size = header[12:16], int.from_bytes(header[16:20], "little")
    if chunk == b"VP8X" and chunk_size == 10 and len(header) == 30:
        if header[20] & 0x02:
            raise ValueError("reference review accepts still PNG/JPEG/WebP images only")
        width = int.from_bytes(header[24:27], "little") + 1
        height = int.from_bytes(header[27:30], "little") + 1
    elif chunk == b"VP8L" and chunk_size >= 5 and header[20] == 0x2f:
        bits = int.from_bytes(header[21:25], "little")
        width, height = (bits & 0x3fff) + 1, ((bits >> 14) & 0x3fff) + 1
    elif chunk == b"VP8 " and chunk_size >= 10 and len(header) == 30 and header[23:26] == b"\x9d\x01\x2a":
        width = int.from_bytes(header[26:28], "little") & 0x3fff
        height = int.from_bytes(header[28:30], "little") & 0x3fff
    else:
        raise ValueError("cannot decode the captured reference image: invalid WebP image header")
    if width < 1 or height < 1 or width * height > MAX_SOURCE_PIXELS:
        raise ValueError("reference exceeds the 64-megapixel decode budget")


def canonicalize_source(path, expected_sha256):
    """Return an owned RGBA image and its exact raw-to-display provenance."""
    PIL, Image, ImageCms, ImageOps = _pillow()
    path = _no_symlinks(path)
    if not path.is_file() or _sha(path) != expected_sha256:
        raise ValueError("reference image does not match its captured SHA-256")
    try:
        _check_webp_header(path)
        with Image.open(path, formats=list(SOURCE_FORMATS)) as source:
            width, height = source.size
            if width < 1 or height < 1 or width * height > MAX_SOURCE_PIXELS:
                raise ValueError("reference exceeds the 64-megapixel decode budget")
            if getattr(source, "n_frames", 1) != 1:
                raise ValueError("reference review accepts still PNG/JPEG/WebP images only")
            orientation = source.getexif().get(274, 1)
            if type(orientation) is not int or orientation not in range(1, 9):
                raise ValueError("invalid EXIF orientation")
            raw_mode, profile_bytes = source.mode, source.info.get("icc_profile")
            if raw_mode not in {"1", "L", "LA", "P", "RGB", "RGBA", "CMYK"}:
                raise ValueError("unsupported reference pixel mode: " + raw_mode)
            oriented = ImageOps.exif_transpose(source)
            try:
                with oriented.convert("RGBA") as rgba:
                    alpha = rgba.getchannel("A")
                try:
                    if profile_bytes:
                        profile = ImageCms.ImageCmsProfile(io.BytesIO(profile_bytes))
                        color_space = profile.profile.xcolor_space.strip()
                        input_mode = {"GRAY": "L", "RGB": "RGB", "CMYK": "CMYK"}.get(color_space)
                        if (input_mode is None or
                                color_space == "GRAY" and raw_mode not in {"1", "L", "LA"} or
                                color_space == "CMYK" and raw_mode != "CMYK" or
                                color_space == "RGB" and raw_mode == "CMYK"):
                            raise ValueError("reference pixel mode is incompatible with its ICC color space: "
                                             + raw_mode + "/" + color_space)
                        base = oriented if oriented.mode == input_mode else oriented.convert(input_mode)
                        try:
                            rgb = ImageCms.profileToProfile(base, profile, ImageCms.createProfile("sRGB"),
                                                            outputMode="RGB")
                        finally:
                            if base is not oriented:
                                base.close()
                        color = {"policy": "icc-to-srgb", "iccSha256": hashlib.sha256(profile_bytes).hexdigest()}
                    else:
                        if raw_mode == "CMYK":
                            raise ValueError("CMYK reference needs an embedded ICC profile")
                        rgb = oriented.convert("RGB")
                        color = {"policy": "unprofiled-rgb-assumed-srgb", "iccSha256": None}
                    image = rgb.convert("RGBA")
                    rgb.close()
                    image.putalpha(alpha)
                finally:
                    alpha.close()
            finally:
                oriented.close()
    except (OSError, SyntaxError, EOFError, Image.DecompressionBombError) as exc:
        raise ValueError("cannot decode the captured reference image: " + str(exc)) from exc
    except ImageCms.PyCMSError as exc:
        raise ValueError("reference ICC profile cannot be converted to sRGB: " + str(exc)) from exc
    if _sha(path) != expected_sha256:
        image.close()
        raise ValueError("reference changed while decoding")
    return image, {"sourceSha256": expected_sha256, "rawImageSize": [width, height],
                   "canonicalImageSize": list(image.size), "exifOrientation": orientation,
                   "rawToCanonical": _source_matrix(orientation, width, height),
                   "rawMode": raw_mode, "colorManagement": color,
                   "decodePolicy": DECODE_POLICY, "pillowVersion": PIL.__version__}


def _mask_path(spec_path, mask, view_name=None):
    value = mask.get("path")
    if (not isinstance(value, str) or not value or "\\" in value or Path(value).is_absolute()
            or any(part in {"", ".", ".."} for part in value.split("/"))):
        raise ValueError("mask path must be portable and relative to its review specification")
    # A committed input retains the original human-readable specification and
    # resolves external annotation files through its captured content mapping.
    manifest = Path(spec_path).parent / "review-resources.json"
    if view_name is not None and manifest.exists():
        _no_symlinks(manifest)
        records = _project().read_json(manifest, max_bytes=MAX_SPEC_BYTES)
        if not isinstance(records, list) or any(not isinstance(item, dict) for item in records):
            raise ValueError("captured review resource manifest must be a list")
        matches = [item for item in records if item.get("view") == view_name and
                   item.get("kind") == "mask" and item.get("sha256") == mask.get("sha256")]
        if len(matches) > 1:
            raise ValueError("captured review resource manifest has duplicate mask bindings")
        if matches:
            return _no_symlinks(_project().relative_file(Path(spec_path).parent, matches[0]["path"]))
    return _no_symlinks(Path(spec_path).parent / value)


def _read_mask(path, expected_sha256, size):
    _, Image, _, _ = _pillow()
    path = _no_symlinks(path)
    if not path.is_file() or _sha(path) != expected_sha256:
        raise ValueError("annotation mask changed or is missing")
    try:
        with Image.open(path, formats=["PNG"]) as source:
            if source.size != tuple(size) or source.width * source.height > MAX_SOURCE_PIXELS:
                raise ValueError("annotation mask dimensions must equal the canonical source")
            if (source.mode != "L" or getattr(source, "n_frames", 1) != 1
                    or source.getexif().get(274, 1) != 1 or source.info.get("icc_profile")):
                raise ValueError("annotation mask requires an unoriented, unprofiled 8-bit grayscale PNG")
            source.load()
            if any(count for code, count in enumerate(source.histogram()) if code not in {0, 128, 255}):
                raise ValueError("annotation mask labels must be 0, 128 or 255")
            mask = source.copy()
    except (OSError, SyntaxError) as exc:
        raise ValueError("cannot decode annotation mask: " + str(exc)) from exc
    if _sha(path) != expected_sha256:
        mask.close()
        raise ValueError("annotation mask changed while decoding")
    return mask


def _check_mask_header(path, expected_sha256, size):
    """Bind an annotation input without making Pillow a model-run dependency.

    Semantic label/EXIF/ICC checks happen when review actually decodes the PNG.
    A native revision may capture an annotation that has not yet been reviewed.
    """
    path = _no_symlinks(path)
    if not path.is_file() or path.stat().st_size > MAX_SOURCE_PIXELS + 1024*1024 or _sha(path) != expected_sha256:
        raise ValueError("annotation mask is missing, changed or exceeds the input byte budget")
    with path.open("rb") as stream:
        header = stream.read(33)
    if len(header) != 33 or header[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR":
        raise ValueError("annotation mask requires a PNG with an IHDR header")
    width, height, depth, color, compression, filtering, interlace = struct.unpack(">IIBBBBB", header[16:29])
    if (list(size) != [width, height] or not width or not height or width*height > MAX_SOURCE_PIXELS or
            (depth, color, compression, filtering) != (8, 0, 0, 0) or interlace not in {0, 1} or
            zlib.crc32(header[12:29]) != struct.unpack(">I", header[29:33])[0]):
        raise ValueError("annotation mask requires a matching 8-bit grayscale PNG header")


def snapshot_review_resources(review_spec, spec_path, inputs_dir):
    """Capture v3 mask inputs without changing the supplied specification."""
    result, seen = [], {}
    inputs_dir = _no_symlinks(inputs_dir)
    for view in review_spec.get("views", []):
        mask = view.get("silhouette", {})
        if mask.get("kind") != "mask":
            continue
        source = _mask_path(spec_path, mask, view["name"])
        _check_mask_header(source, mask["sha256"], view["source"]["canonicalImageSize"])
        relative = "review-assets/" + mask["sha256"] + ".png"
        target = _project().relative_file(inputs_dir, relative)
        target.parent.mkdir(exist_ok=True)
        if mask["sha256"] not in seen:
            if target.exists() and _sha(target) != mask["sha256"]:
                raise ValueError("captured review mask path contains different bytes")
            if not target.exists():
                shutil.copyfile(source, target)
            seen[mask["sha256"]] = target
        if _sha(target) != mask["sha256"] or _sha(source) != mask["sha256"]:
            raise ValueError("annotation mask changed while being captured")
        result.append({"view": view["name"], "kind": "mask", "sha256": mask["sha256"],
                       "path": relative, "sourcePath": str(source), "encoding": MASK_ENCODING})
    return result


def capture_feedback(root, feedback_path, inputs_dir, *, native_path, current_revision, review_spec=None):
    """Bind a small prior observation to an edit; never accept its verdict."""
    p = _project()
    root, meta = p._meta(root)
    state = p.load_project(root)
    feedback_path = _no_symlinks(feedback_path)
    feedback_sha = _sha(feedback_path)
    report = p.read_json(feedback_path, max_bytes=MAX_REPORT_BYTES)
    if report.get("schema") != SCHEMA or report.get("projectId") != state.get("projectId"):
        raise ValueError("feedback must identify this RefAs project")
    historical = p._load_revision(meta, state, report.get("candidateRevision"))
    if not historical or not current_revision:
        raise ValueError("feedback needs a committed candidate and edit input revision")
    if current_revision.get("id") != state.get("head"):
        raise ValueError("feedback edit input is no longer the current revision")
    native_sha = _sha(native_path)
    historical_native = p.relative_file(p._revision_dir(meta, historical["id"]) / "artifacts",
                                        historical["outputs"]["blend"])
    if native_sha != report.get("candidateNativeSha256") or _sha(historical_native) != native_sha:
        raise ValueError("feedback candidate does not match the actual edit input native")
    active = {item["sha256"]: item for item in state["sources"]}
    source_hashes = report.get("reviewSourceSha256")
    if not isinstance(source_hashes, list) or any(not isinstance(value, str) or value not in active for value in source_hashes):
        raise ValueError("feedback references are no longer active")
    for value in source_hashes:
        if _sha(p.relative_file(meta, active[value]["path"])) != value:
            raise ValueError("feedback reference bytes changed")
    from .review import validate_review
    specification = validate_review(report.get("specification"))
    if specification.get("schema") != "refas.production.review/v3":
        raise ValueError("feedback requires its normalized v3 review specification")
    if report.get("specificationSha256") != _json_hash(specification):
        raise ValueError("feedback specification digest is inconsistent")
    rows = report.get("views")
    if not isinstance(rows, list) or not rows or any(not isinstance(row, dict) or not isinstance(row.get("view"), str) for row in rows):
        raise ValueError("feedback must record its selected comparison views")
    selected = {row["view"] for row in rows}
    declared = {view["name"]: view for view in specification["views"]}
    if not rows or len(selected) != len(rows) or not selected <= set(declared):
        raise ValueError("feedback must record its selected comparison views")
    expected_sources = sorted({declared[name]["source"]["sourceSha256"] for name in selected
                               if declared[name]["purpose"] == "reference"})
    if source_hashes != expected_sources:
        raise ValueError("feedback source inventory differs from its selected specification views")
    resources = []
    for item in report.get("resources", []):
        if not isinstance(item, dict) or item.get("kind") != "mask":
            raise ValueError("unsupported feedback input resource")
        path = p.relative_file(root, item["path"])
        view = next((v for v in specification["views"] if v["name"] == item.get("view")), None)
        if not view or view.get("silhouette", {}).get("sha256") != item.get("sha256"):
            raise ValueError("feedback mask is not bound to the recorded specification")
        _check_mask_header(path, item["sha256"], view["source"]["canonicalImageSize"])
        relative = "review-assets/" + item["sha256"] + ".png"
        target = p.relative_file(inputs_dir, relative)
        target.parent.mkdir(exist_ok=True)
        if target.exists() and _sha(target) != item["sha256"]:
            raise ValueError("feedback mask destination contains unrelated bytes")
        if not target.exists():
            shutil.copyfile(path, target)
        if _sha(target) != item["sha256"] or _sha(path) != item["sha256"]:
            raise ValueError("feedback mask changed during capture")
        resources.append({**item, "path": relative})
    required_masks = {(v["name"], v["silhouette"]["sha256"]) for v in specification["views"]
                      if v["name"] in selected and v.get("silhouette", {}).get("kind") == "mask"}
    if required_masks != {(r["view"], r["sha256"]) for r in resources}:
        raise ValueError("feedback is missing a captured annotation mask")
    target = p.relative_file(inputs_dir, "feedback.json")
    if target.exists():
        raise ValueError("feedback input already exists")
    shutil.copyfile(feedback_path, target)
    if _sha(target) != feedback_sha or _sha(feedback_path) != feedback_sha or _sha(native_path) != native_sha:
        raise ValueError("feedback inputs changed while being copied")
    for value in source_hashes:
        if _sha(p.relative_file(meta, active[value]["path"])) != value:
            raise ValueError("feedback reference changed during capture")
    return {"feedbackCandidateRevision": historical["id"], "editInputRevision": current_revision["id"],
            "feedbackSha256": feedback_sha, "resources": resources,
            "comparisonBasisChanged": review_spec is not None and _json_hash(review_spec) != _json_hash(specification)}


def _output_path(root, out, protected):
    target = _no_symlinks(out if out is not None else root / "review" / "current")
    resource_root = _no_symlinks(root / "review" / "resources")
    skill = Path(__file__).resolve().parents[2]
    if (target == root or target.is_relative_to(root / ".refas2") or target.is_relative_to(skill)
            or resource_root.is_relative_to(target) or target.is_relative_to(resource_root)
            or any(Path(path).is_relative_to(target) for path in protected)):
        raise ValueError("review output must be separate from project state, skill and input resources")
    return target


def _existing_output(target, project_id):
    if not target.exists():
        return None
    if not target.is_dir() or {p.name for p in target.iterdir()} != {"review.json", "board.png"}:
        raise ValueError("will not replace a directory containing unrelated review output files")
    _no_symlinks(target / "review.json")
    _no_symlinks(target / "board.png")
    report = _project().read_json(target / "review.json", max_bytes=MAX_REPORT_BYTES)
    if report.get("schema") != SCHEMA or report.get("projectId") != project_id:
        raise ValueError("will not replace output owned by another project or application")
    if _sha(target / "board.png") != report.get("board", {}).get("sha256"):
        raise ValueError("existing review board does not match its report")
    return report


def _report_resources_valid(root, report):
    for resource in report.get("resources", []):
        if not isinstance(resource, dict) or resource.get("kind") != "mask":
            return False
        path = _no_symlinks(_project().relative_file(root, resource.get("path")))
        if not path.is_file() or _sha(path) != resource.get("sha256"):
            return False
    return True


@contextlib.contextmanager
def _output_lock(target):
    lock = target.parent / ("." + target.name + ".review.lock")
    descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump({"pid": os.getpid()}, stream)
        yield
    finally:
        lock.unlink(missing_ok=True)


def _publish(stage, target, project_id, before_publish):
    """Publish a consistent pair and restore the previous pair on failure."""
    backup = target.parent / ("." + target.name + ".review-backup-" + uuid.uuid4().hex)
    with _output_lock(target):
        before_publish()
        _existing_output(target, project_id)
        had_previous = target.exists()
        moved_new = False
        try:
            if had_previous:
                os.rename(target, backup)
            os.rename(stage, target)
            moved_new = True
            _existing_output(target, project_id)
            before_publish()
        except BaseException:
            if moved_new and target.exists():
                os.rename(target, stage)
            if backup.exists():
                os.rename(backup, target)
            raise
        else:
            if backup.exists():
                shutil.rmtree(backup)


def latest_review_status(root, state=None, current=None):
    """Read the derived summary without importing Pillow or changing state."""
    p = _project()
    root, meta = p._meta(root)
    state = state or p.load_project(root)
    target = root / "review" / "current"
    if not target.exists():
        return None
    try:
        _no_symlinks(target)
        report = _existing_output(target, state["projectId"])
        if not _report_resources_valid(root, report):
            raise ValueError("captured review annotation resource is missing or changed")
        current = current or p._load_revision(meta, state, state["head"])
        active = set(p._source_hashes(state["sources"]))
        if not set(report.get("reviewSourceSha256", [])) <= active:
            freshness = "stale-source"
        elif not current or _sha(p.relative_file(p._revision_dir(meta, current["id"]) / "artifacts",
                                                current["outputs"]["blend"])) != report.get("candidateNativeSha256"):
            freshness = "stale-native"
        else:
            freshness = "current"
        return {"path": str(target / "review.json"), "boardPath": str(target / "board.png"),
                "candidateRevision": report.get("candidateRevision"), "freshness": freshness,
                "specificationSha256": report.get("specificationSha256"),
                "sourceFit": "requires-visual-review"}
    except (OSError, ValueError, p.ProductionError) as exc:
        return {"path": str(target / "review.json"), "freshness": "invalid", "reason": str(exc),
                "sourceFit": "not-evaluated"}


def _capture_images(record, out_dir, frame_rect):
    _, Image, _, _ = _pillow()
    record = dict(record)
    image_path = _no_symlinks(record["path"])
    if not image_path.is_relative_to(out_dir) or _sha(image_path) != record.get("sha256"):
        raise ValueError("capture image is outside the worker output or changed")
    with Image.open(image_path, formats=["PNG"]) as opened:
        if opened.size != tuple(record.get("imageSize", [])) or opened.width * opened.height > MAX_RASTER_PIXELS:
            raise ValueError("capture dimensions are inconsistent or exceed the measurement budget")
        if opened.mode not in {"RGB", "RGBA"}:
            raise ValueError("review capture must be RGB or RGBA PNG")
        opened.load()
        color = opened.convert("RGBA")
        if record.get("maskPath"):
            mask_path = _no_symlinks(record["maskPath"])
            if not mask_path.is_relative_to(out_dir) or _sha(mask_path) != record.get("maskSha256"):
                raise ValueError("capture geometry mask is outside its output or changed")
            with Image.open(mask_path, formats=["PNG"]) as loaded:
                if loaded.mode not in {"L", "RGB", "RGBA"} or loaded.size != opened.size:
                    raise ValueError("geometry mask must be a same-size L/RGB/RGBA PNG")
                # The opaque object-ID pass has alpha for every visible object.
                # Only its red channel identifies the requested subject.
                with loaded.getchannel("L" if loaded.mode == "L" else "R") as channel:
                    geometry = channel.point(lambda value: 255 if value >= 128 else 0)
        else:
            if opened.mode != "RGBA":
                color.close()
                raise ValueError("capture needs RGBA geometry coverage or an explicit geometry mask")
            geometry = opened.getchannel("A").point(lambda value: 255 if value >= 128 else 0)
    rect = record.get("sourceRectPixels", frame_rect)
    if (not isinstance(rect, (list, tuple)) or len(rect) != 4 or
            any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in rect)
            or rect[0] >= rect[2] or rect[1] >= rect[3]):
        color.close(); geometry.close()
        raise ValueError("capture must describe its actual source-coordinate rectangle")
    return {**record, "sourceRectPixels": list(rect), "image": color, "geometry": geometry}


def _source_mask(view, source_size, resources):
    silhouette = view.get("silhouette")
    if not silhouette:
        return None
    if silhouette["kind"] == "mask":
        item = resources[view["name"]]
        return _read_mask(item["temporaryPath"], item["sha256"], source_size)
    # Preserve vector annotations until the actual capture grid is known.
    # A high-resolution detail must not enlarge an earlier coarse raster.
    return silhouette


def _rasterize_polygons(polygons, size, source_rect, *, outside=0):
    """Rasterize source-coordinate polygons at sample centres, half-open edges.

    ``polygons`` is ordered (points, label) pairs.  The scanline convention is
    deterministic at vertices and retains subpixel annotation coordinates.
    """
    _, Image, _, _ = _pillow()
    from PIL import ImageDraw
    width, height = size
    left, top, right, bottom = source_rect
    sx, sy = (right-left)/width, (bottom-top)/height
    image = Image.new("L", tuple(size), outside)
    draw = ImageDraw.Draw(image)
    for polygon, label in polygons:
        starts = {}
        for a, b in zip(polygon, polygon[1:] + polygon[:1]):
            if a[1] == b[1]:
                continue
            if a[1] > b[1]:
                a, b = b, a
            first = max(0, math.ceil((a[1]-top)/sy - .5))
            end = min(height, math.ceil((b[1]-top)/sy - .5))
            if first >= end:
                continue
            slope = (b[0]-a[0])/(b[1]-a[1])
            x = a[0] + (top + (first+.5)*sy - a[1])*slope
            starts.setdefault(first, []).append([end, x, slope*sy])
        if not starts:
            continue
        active = []
        for y in range(min(starts), height):
            active = [edge for edge in active if edge[0] > y]
            active.extend(starts.get(y, []))
            if not active and y > max(starts):
                break
            crossings = sorted(edge[1] for edge in active)
            for x0, x1 in zip(crossings[::2], crossings[1::2]):
                start = max(0, math.ceil((x0-left)/sx - .5))
                end = min(width, math.ceil((x1-left)/sx - .5))
                if start < end:
                    draw.line((start, y, end-1, y), fill=label)
            for edge in active:
                edge[1] += edge[2]
    return image


def _sample_mask(mask, capture):
    _, Image, _, _ = _pillow()
    if isinstance(mask, dict):
        polygons = [(polygon, label) for key, label in (("foreground", 255), ("holes", 0), ("unknown", 128))
                    for polygon in mask.get(key, [])]
        return _rasterize_polygons(polygons, capture["imageSize"], capture["sourceRectPixels"],
                                   outside=0 if mask.get("outside") == "background" else 128)
    # EXTENT samples labels using nearest-neighbour; no invented certainty.
    return mask.transform(tuple(capture["imageSize"]), Image.Transform.EXTENT,
                          tuple(capture["sourceRectPixels"]), resample=Image.Resampling.NEAREST,
                          fillcolor=128)


def _region_raster(rect, capture):
    left, top, right, bottom = capture["sourceRectPixels"]
    width, height = capture["imageSize"]
    return [max(0, min(width, math.floor((rect[0] - left) * width / (right - left)))),
            max(0, min(height, math.floor((rect[1] - top) * height / (bottom - top)))),
            max(0, min(width, math.ceil((rect[2] - left) * width / (right - left)))),
            max(0, min(height, math.ceil((rect[3] - top) * height / (bottom - top))))]


def _without_images(value):
    return {k: v for k, v in value.items() if k not in {"image", "geometry", "details", "path", "maskPath"}}


def _capture_options(capture, region=None):
    width, height = capture["imageSize"]
    left, top, right, bottom = capture["sourceRectPixels"]
    return {"pixel_scale": ((right-left)/width, (bottom-top)/height),
            "source_origin": (left, top),
            "region": _region_raster(region, capture) if region is not None else None}


def _geometry_bytes(capture):
    with capture["geometry"].point(lambda value: int(value >= 128)) as binary:
        return binary.tobytes()


def _same_pose(left, right):
    if not isinstance(left, dict) or not isinstance(right, dict) or left.get("frame") != right.get("frame"):
        return False
    values = [item.get("subframe") for item in (left, right)]
    return (all(not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)
                for value in values) and abs(values[0]-values[1]) <= 1e-6)


def _validate_capture_grid(record, specification, view, region=None):
    from .review import capture_plan
    plan = capture_plan(view, specification["render"], region)
    if (record.get("imageSize") != plan["imageSize"] or
            len(record.get("sourceRectPixels", [])) != 4 or
            any(abs(a-b) > 1e-6 for a, b in zip(record["sourceRectPixels"], plan["sourcePixels"]))):
        raise ValueError("capture does not use the declared canonical source-coordinate sampling grid")
    if "pose" in view and not _same_pose(record.get("pose"), view["pose"]):
        raise ValueError("capture does not use the requested frame and subframe")
    if any(record.get("camera", {}).get(key) != value for key, value in view["camera"].items()):
        raise ValueError("capture camera differs from the fixed review specification")
    if (view.get("subject") or specification["render"]["materialMode"] == "authored") and not record.get("maskPath"):
        raise ValueError("subject/authored review requires an opaque object-ID geometry capture")


def _reusable_captures(meta, revision, specification, names, destination, identity):
    """Copy compatible committed raw captures; never interpret board panels as raw."""
    if not identity or revision.get("blenderVersion") != identity.get("blenderVersion"):
        return []
    p = _project()
    from .review import validate_review, capture_plan, capture_key_inputs
    folder = p._revision_dir(meta, revision["id"])
    original = folder / "inputs" / "review.json"
    if not original.is_file():
        return []
    previous_spec = validate_review(p.read_json(original, max_bytes=MAX_SPEC_BYTES))
    if previous_spec.get("schema") != specification["schema"]:
        return []
    previous_views = {view["name"]: view for view in previous_spec["views"]}
    scene = p.read_json(p.relative_file(folder / "artifacts", revision["outputs"]["scene"]),
                        max_bytes=p.MAX_SCENE_REPORT_BYTES)
    default_pose = {"frame": scene.get("frame"), "subframe": scene.get("timing", {}).get("subframe")}
    by_name = {view["name"]: view for view in specification["views"]}
    records = []
    for name in names:
        matching = [item for item in revision.get("observations", []) if item.get("view") == name]
        if len(matching) != 1:
            continue
        record = matching[0]
        view = by_name[name]
        previous_view = previous_views.get(name)
        bindings = lambda selected: [{key: point.get(key) for key in ("id", "type", "native")}
                                     for point in selected.get("landmarks", [])]
        if (previous_view is None or
                capture_key_inputs(previous_spec, previous_view) != capture_key_inputs(specification, view) or
                bindings(previous_view) != bindings(view)):
            continue
        regions = {r["id"]: r for r in view["regions"] if r.get("detail", {}).get("mode") == "rerender"}
        previous_regions = {r["id"]: r for r in previous_view["regions"] if r.get("detail", {}).get("mode") == "rerender"}
        if len(record.get("details", [])) != len(regions) or {r.get("region") for r in record.get("details", [])} != set(regions):
            continue
        if any(name not in previous_regions or capture_key_inputs(previous_spec, previous_view, previous_regions[name]) !=
               capture_key_inputs(specification, view, region) for name, region in regions.items()):
            continue
        if (record.get("framing") != "fixed-reference-spec" or
                record.get("sourceSceneFingerprint") != scene.get("fingerprint") or not scene.get("fingerprint")):
            continue
        valid = True
        for item in [record, *record.get("details", [])]:
            region = regions.get(item.get("region"))
            plan, renderer = capture_plan(view, specification["render"], region), item.get("renderer", {})
            expected = {"engine": "CYCLES", "device": "CPU", "samples": specification["render"]["samples"],
                        "seed": specification["render"]["seed"], "size": plan["imageSize"],
                        "fullImageSize": plan["fullImageSize"], "pixelAspect": plan["pixelAspect"],
                        "border": plan["border"], "transparent": True, "viewTransform": "AgX",
                        "materialMode": specification["render"]["materialMode"],
                        "pipelineVersion": identity.get("pipelineVersion")}
            if (any(renderer.get(key) != value for key, value in expected.items()) or
                    not _same_pose(item.get("pose"), view.get("pose", default_pose)) or
                    any(item.get("camera", {}).get(key) != value for key, value in view["camera"].items())):
                valid = False
                break
            try:
                _validate_capture_grid(item, specification, view, region)
                for path_key, sha_key in (("path", "sha256"), ("maskPath", "maskSha256")):
                    if path_key in item and _sha(p.relative_file(folder / "artifacts", item[path_key])) != item.get(sha_key):
                        valid = False
            except (ValueError, OSError, p.ProductionError):
                valid = False
        if not valid:
            continue
        copied = json.loads(json.dumps(record))
        for index, item in enumerate([copied, *copied.get("details", [])]):
            for path_key in ("path", "maskPath"):
                if path_key in item:
                    source = p.relative_file(folder / "artifacts", item[path_key])
                    target = destination / (name + "-" + str(index) + "-" + path_key + ".png")
                    shutil.copyfile(source, target)
                    item[path_key] = str(target)
        copied["reusedFromRevision"] = revision["id"]
        copied["reusedSourceSpecificationSha256"] = _json_hash(previous_spec)
        copied["registration"] = view.get("source", {}).get("cameraBasis", "diagnostic")
        records.append(copied)
    return records


def _measure_view(view, candidate, baseline, mask):
    from . import reference_measure as metrics
    result = {"view": view["name"], "purpose": view["purpose"], "regions": [],
              "landmarks": [], "measurements": [], "features": []}
    projected = candidate.get("landmarks", {})
    old_projected = baseline.get("landmarks", {}) if baseline else None
    result["landmarks"] = metrics.measure_landmarks(view.get("landmarks", []), projected, old_projected)
    result["measurements"] = metrics.measure_definitions(view.get("measurements", []),
                                                       view.get("landmarks", []), projected, old_projected)
    result["features"] = metrics.measure_polylines(view.get("features", []),
                                                  view.get("landmarks", []), projected, old_projected)
    details = {row["region"]: row for row in candidate.get("details", [])}
    old_details = {row["region"]: row for row in baseline.get("details", [])} if baseline else {}
    comparable = baseline is not None and _same_pose(candidate.get("pose"), baseline.get("pose"))
    result["revisionComparison"] = {"status": "measured" if comparable else "not-comparable" if baseline else "not-requested"}
    if baseline and not comparable:
        result["revisionComparison"]["reason"] = "effective-pose-differs"
    for region in view.get("regions", []):
        row = {"id": region["id"], "role": region["role"], "rectPixels": region["rectPixels"]}
        selected = details.get(region["id"], candidate)
        before = old_details.get(region["id"], baseline)
        if before and (before["imageSize"] != selected["imageSize"] or
                       before["sourceRectPixels"] != selected["sourceRectPixels"]):
            raise ValueError("baseline and candidate capture grids differ")
        if before:
            if comparable and _same_pose(selected.get("pose"), before.get("pose")):
                prior = _geometry_bytes(before)
                row["revisionChange"] = metrics.compare_masks(bytes(255*value for value in prior), _geometry_bytes(selected),
                                                              *selected["imageSize"], **_capture_options(selected, region["rectPixels"]))
                row["revisionChange"]["scope"] = "baseline geometry to candidate geometry; not a source-fidelity verdict"
            else:
                row["revisionChange"] = {"status": "not-comparable", "reason": "effective-pose-differs"}
        if mask is None:
            row.update(status=row.get("revisionChange", {}).get("status", "not-requested"),
                       reason="source-silhouette-not-provided")
            result["regions"].append(row)
            continue
        sampled = _sample_mask(mask, selected)
        try:
            source_labels = sampled.tobytes()
            width, height = selected["imageSize"]
            l, t, r, b = selected["sourceRectPixels"]
            rect = _region_raster(region["rectPixels"], selected)
            if rect[0] >= rect[2] or rect[1] >= rect[3]:
                row.update(status="unavailable", reason="region-outside-capture")
            else:
                options = _capture_options(selected, region["rectPixels"])
                options["uncertainty_pixels"] = (view.get("silhouette", {}).get("uncertaintyPixels", 0) +
                                                 (0 if isinstance(mask, dict) else .5))
                geometry = _geometry_bytes(selected)
                comparison = metrics.compare_masks(source_labels, geometry, width, height, **options)
                row.update(status=comparison["status"], candidate=comparison)
                if before:
                    prior = _geometry_bytes(before)
                    row["baseline"] = metrics.compare_masks(source_labels, prior, width, height, **options)
                    old_iou = row["baseline"]["occupancy"]["iou"]
                    new_iou = comparison["occupancy"]["iou"]
                    row["deltaIou"] = new_iou-old_iou if comparable and new_iou is not None and old_iou is not None else None
                row["sampling"] = {"imageSize": [width, height], "sourceRectPixels": [l, t, r, b]}
        finally:
            sampled.close()
        result["regions"].append(row)
    regions = {region["id"]: region for region in view.get("regions", [])}
    for specification, row in zip(view.get("measurements", []), result["measurements"]):
        if specification["kind"] != "mask-span":
            continue
        if mask is None:
            row.update(reason="source-silhouette-not-provided", unit="source-pixels")
            continue
        region = regions[specification["region"]]
        selected = details.get(region["id"], candidate)
        before = old_details.get(region["id"], baseline)
        options = _capture_options(selected, region["rectPixels"])
        options.update(axis=specification["axis"], at=specification["at"])
        with _sample_mask(mask, selected) as sampled:
            source_spans = metrics.mask_spans(sampled.tobytes(), *selected["imageSize"], source=True, **options)
        current_spans = metrics.mask_spans(_geometry_bytes(selected), *selected["imageSize"], **options)
        old_spans = metrics.mask_spans(_geometry_bytes(before), *before["imageSize"], **options) if before else None
        row.clear()
        row.update(id=specification["id"], kind="mask-span", unit="source-pixels", source=source_spans,
                   candidate=current_spans, baseline=old_spans,
                   status="measured" if source_spans["status"] == current_spans["status"] == "measured" else "unavailable",
                   scope="all separate occupied intervals; gaps and unknown spans remain explicit")
        if row["status"] == "unavailable":
            row["reason"] = source_spans.get("reason") or current_spans.get("reason")
        if source_spans.get("unknownSpans"):
            row["measurementStatus"] = "partial"
    for specification, row in zip(view.get("features", []), result["features"]):
        if specification["kind"] != "through-gap":
            continue
        points = specification["polygon"]
        bounds = [min(p[0] for p in points), min(p[1] for p in points),
                  max(p[0] for p in points), max(p[1] for p in points)]
        candidates = [candidate, *details.values()]
        eligible = [cap for cap in candidates if all((cap["sourceRectPixels"][i] <= bounds[i] if i < 2
                    else cap["sourceRectPixels"][i] >= bounds[i]) for i in range(4))]
        selected = min(eligible, key=lambda cap: math.prod(_capture_options(cap)["pixel_scale"]))
        before = old_details.get(selected.get("region"), baseline)
        options = _capture_options(selected)
        gap = _rasterize_polygons([(points, 1)], selected["imageSize"], selected["sourceRectPixels"])
        try:
            known = None
            if mask is not None:
                with _sample_mask(mask, selected) as sampled:
                    with sampled.point(lambda value: int(value != 128)) as known_image:
                        known = known_image.tobytes()
            observed = metrics.gap_intrusion(gap.tobytes(), _geometry_bytes(selected), *selected["imageSize"],
                                            known_mask=known, **options)
            previous = metrics.gap_intrusion(gap.tobytes(), _geometry_bytes(before), *before["imageSize"],
                                            known_mask=known, **options) if before else None
        finally:
            gap.close()
        row.clear()
        row.update(id=specification["id"], kind="through-gap", status=observed["status"],
                   candidate=observed, baseline=previous,
                   scope="opaque geometry intrusion into explicitly annotated visible through-gap")
        if observed["status"] == "unavailable":
            row["reason"] = observed["reason"]
        if observed.get("unknownGapPixels"):
            row["measurementStatus"] = "partial"
    if baseline and not comparable:
        for row in [*result["landmarks"], *result["measurements"], *result["features"]]:
            if "deltaError" in row:
                row.update(deltaError=None, resolutionStatus="not-comparable", changeReason="effective-pose-differs")
    return result


def review_reference(root, *, candidate=None, baseline=None, review_spec, views=None, out=None,
                     blender="blender", timeout=180, expected_revision=None, expected_sequence=None,
                     capture=None):
    """Review saved native revisions through a caller-supplied read-only worker.

    ``capture(native_path, spec, view_names, output_dir, role, timeout)`` returns
    nativeSha256, blenderVersion and ``observations``. Paths are absolute and
    inside output_dir. Full and detail captures declare imageSize and their
    actual canonical sourceRectPixels. RGB is display data; geometry comes
    from maskPath or the opaque-clay RGBA alpha.
    """
    p = _project()
    started = time.monotonic()
    dependencies = check_review_dependencies()
    from .review import validate_review
    root, meta = p._meta(root)
    state = p.load_project(root)
    p._check_expected(state, expected_revision, expected_sequence)
    p._verify_state(meta, state)
    candidate_id = state["head"] if candidate in {None, "head"} else candidate
    if candidate_id is None:
        raise ValueError("create a native revision before reviewing it")
    revisions = {"candidate": p._load_revision(meta, state, candidate_id)}
    if baseline is not None:
        revisions["baseline"] = p._load_revision(meta, state, baseline)
    spec_path = _no_symlinks(review_spec)
    spec_sha = _sha(spec_path)
    specification = validate_review(p.read_json(spec_path, max_bytes=MAX_SPEC_BYTES))
    if specification.get("schema") != "refas.production.review/v3":
        raise ValueError("source review requires a v3 review specification")
    choices = {v["name"]: v for v in specification["views"]}
    names = list(views) if views is not None else [next((v["name"] for v in specification["views"]
                                                       if v["purpose"] == "reference"), specification["views"][0]["name"])]
    if not names or len(names) > 4 or len(set(names)) != len(names) or any(v not in choices for v in names):
        raise ValueError("review requires one to four unique declared view names")
    selected = [choices[name] for name in names]
    from .review_board import validate_board_budget
    validate_board_budget(selected, baseline is not None)
    native_paths, native_hashes = {}, {}
    watched = {spec_path: spec_sha}
    for role, revision in revisions.items():
        native = p.relative_file(p._revision_dir(meta, revision["id"]) / "artifacts", revision["outputs"]["blend"])
        native_paths[role], native_hashes[role] = native, _sha(native)
        watched[native] = native_hashes[role]
    active = {item["sha256"]: p.relative_file(meta, item["path"]) for item in state["sources"]}
    source_shas = sorted({v["source"]["sourceSha256"] for v in selected if v["purpose"] == "reference"})
    if any(sha not in active for sha in source_shas):
        raise ValueError("review references a source outside the active project reference set")
    for sha in source_shas:
        watched[active[sha]] = sha
    mask_inputs = []
    for view in selected:
        mask = view.get("silhouette", {})
        if mask.get("kind") == "mask":
            path = _mask_path(spec_path, mask, view["name"])
            mask_inputs.append((view, path))
            watched[path] = mask["sha256"]
    target = _output_path(root, out, watched)
    target.parent.mkdir(parents=True, exist_ok=True)
    old_report = _existing_output(target, state["projectId"])
    runtime_identity = getattr(capture, "identity", None)
    host_pipeline = _host_pipeline_version()
    request_key = _json_hash({"projectId": state["projectId"], "candidateRevision": candidate_id,
                             "baselineRevision": baseline, "native": native_hashes, "sources": source_shas,
                             "specification": specification, "views": names, "runtime": runtime_identity,
                             "hostPipelineVersion": host_pipeline,
                             "imagePipeline": dependencies})

    def unchanged():
        p._assert_base(root, state)
        for path, sha in watched.items():
            if not path.is_file() or _sha(path) != sha:
                raise ValueError("review input changed during observation: " + str(path))
        _output_path(root, target, watched)

    unchanged()
    if (runtime_identity is not None and old_report and old_report.get("requestKey") == request_key and
            _report_resources_valid(root, old_report)):
        return {"ok": True, "report": str(target / "review.json"), "board": str(target / "board.png"),
                "candidateRevision": candidate_id, "baselineRevision": baseline,
                "measurementStatus": old_report["measurementStatus"], "freshness": "current", "reused": True}
    if capture is None:
        raise ValueError("review requires the native observation worker")
    stages = Path(tempfile.mkdtemp(prefix="." + target.name + ".review-stage-", dir=target.parent))
    images = []
    try:
        with tempfile.TemporaryDirectory(prefix="refas-reference-review-") as temporary:
            working = Path(temporary)
            sources, source_info = {}, {}
            for sha in source_shas:
                image, info = canonicalize_source(active[sha], sha)
                try:
                    path = working / ("source-" + sha + ".png")
                    image.save(path, format="PNG")
                finally:
                    image.close()
                sources[sha], source_info[sha] = path, info
            resources, resource_rows = {}, []
            for view, original in mask_inputs:
                mask = view["silhouette"]
                path = working / ("mask-" + mask["sha256"] + ".png")
                if not path.exists():
                    shutil.copyfile(original, path)
                decoded = _read_mask(path, mask["sha256"], view["source"]["canonicalImageSize"])
                decoded.close()
                row = {"view": view["name"], "kind": "mask", "sha256": mask["sha256"],
                       "path": "review/resources/" + mask["sha256"] + ".png", "encoding": MASK_ENCODING}
                resources[view["name"]] = {**row, "temporaryPath": str(path)}
                resource_rows.append(row)
            for view in selected:
                if view["purpose"] == "reference" and source_info[view["source"]["sourceSha256"]]["canonicalImageSize"] != view["source"]["canonicalImageSize"]:
                    raise ValueError("source image dimensions differ from its review specification")
            source_seconds = time.monotonic() - started
            captures, observation_metadata = {}, {}
            for role in ("baseline", "candidate"):
                if role not in revisions:
                    continue
                destination = working / role
                destination.mkdir()
                records = _reusable_captures(meta, revisions[role], specification, names, destination, runtime_identity)
                missing = [name for name in names if name not in {r["view"] for r in records}]
                if missing:
                    observed = capture(native_paths[role], specification, missing, destination, role, timeout)
                    if observed.get("nativeSha256") != native_hashes[role]:
                        raise ValueError("review worker observed a different native source")
                    if runtime_identity and observed.get("blenderVersion") != runtime_identity.get("blenderVersion"):
                        raise ValueError("review renderer identity changed during execution")
                    records.extend(observed.get("observations", []))
                if {r.get("view") for r in records} != set(names) or len(records) != len(names):
                    raise ValueError("review worker did not return exactly the requested views")
                captures[role], observation_metadata[role] = {}, {}
                for record in records:
                    view = choices[record["view"]]
                    frame = view.get("source", {}).get("framePixels", [0, 0, *view["frame"]["imageSize"]])
                    if runtime_identity and any(item.get("renderer", {}).get("pipelineVersion") != runtime_identity.get("pipelineVersion")
                                                for item in [record, *record.get("details", [])]):
                        raise ValueError("capture pipeline differs from the requested renderer identity")
                    _validate_capture_grid(record, specification, view)
                    decoded = _capture_images(record, destination, frame)
                    images.extend([decoded["image"], decoded["geometry"]])
                    decoded["details"] = []
                    seen = set()
                    for detail in record.get("details", []):
                        if detail.get("region") in seen or detail.get("region") not in {r["id"] for r in view["regions"]}:
                            raise ValueError("review worker returned an unknown or duplicate detail region")
                        seen.add(detail["region"])
                        _validate_capture_grid(detail, specification, view,
                                               next(r for r in view["regions"] if r["id"] == detail["region"]))
                        child = _capture_images(detail, destination, frame)
                        images.extend([child["image"], child["geometry"]])
                        decoded["details"].append(child)
                    required = {r["id"] for r in view["regions"] if r.get("detail", {}).get("mode") == "rerender"}
                    if required != seen:
                        raise ValueError("review worker did not return exactly the requested detail captures")
                    captures[role][view["name"]] = decoded
                    observation_metadata[role][view["name"]] = {
                        **_without_images(decoded), "details": [_without_images(d) for d in decoded["details"]]}
            capture_seconds = time.monotonic() - started - source_seconds
            views_result, panels = [], []
            for view in selected:
                current = captures["candidate"][view["name"]]
                old = captures.get("baseline", {}).get(view["name"])
                if old and (old["imageSize"] != current["imageSize"] or old["sourceRectPixels"] != current["sourceRectPixels"]):
                    raise ValueError("baseline and candidate whole capture grids differ")
                source = view.get("source")
                mask = _source_mask(view, source["canonicalImageSize"], resources) if source else None
                if mask is not None and not isinstance(mask, dict):
                    images.append(mask)
                measured = _measure_view(view, current, old, mask)
                views_result.append(measured)
                panels.append({"specification": view, "sourcePath": str(sources[source["sourceSha256"]]) if source else None,
                               "sourceInfo": source_info[source["sourceSha256"]] if source else None,
                               "sourceMask": mask, "candidate": current, "baseline": old, "measurements": measured})
            from .review_board import render_board
            board = render_board(panels, stages / "board.png", background=specification.get("background", [.8, .8, .8]))
            observations = [row for view in views_result for kind in ("landmarks", "measurements", "features", "regions")
                            for row in view[kind] if row.get("status") != "not-requested"]
            requested = len(observations)
            def unavailable_row(row):
                statuses = [row.get("status"), row.get("candidateStatus")]
                roles = ["candidate", "revisionChange"]
                if baseline is not None:
                    statuses.append(row.get("baselineStatus"))
                    roles.append("baseline")
                statuses.extend((row.get(role) or {}).get("status") for role in roles
                                if isinstance(row.get(role), dict))
                return any(status in {"unavailable", "not-comparable"} for status in statuses)
            unavailable = sum(unavailable_row(row) for row in observations)
            partial = unavailable or any(row.get("measurementStatus") == "partial" or
                       (row.get("candidate") or {}).get("measurementStatus") == "partial" or
                       (row.get("baseline") or {}).get("measurementStatus") == "partial" or
                       (row.get("revisionChange") or {}).get("measurementStatus") == "partial" for row in observations) or any(
                       view["revisionComparison"]["status"] == "not-comparable" for view in views_result)
            report = {"schema": SCHEMA, "projectId": state["projectId"], "createdAt": p.utc_now(),
                      "candidateRevision": candidate_id, "baselineRevision": baseline,
                      "candidateNativeSha256": native_hashes["candidate"], "baselineNativeSha256": native_hashes.get("baseline"),
                      "reviewSourceSha256": source_shas, "constructionSources": {role: p._source_hashes(rev["sources"]) for role, rev in revisions.items()},
                      "sourceInfo": list(source_info.values()), "resources": resource_rows,
                      "specification": specification, "specificationSha256": _json_hash(specification), "specificationFileSha256": spec_sha,
                      "requestKey": request_key, "comparisonPipelineVersion": host_pipeline,
                      "measurementBasisKey": _json_hash({"spec": specification, "source": source_info, "pipeline": host_pipeline}),
                      "captures": observation_metadata, "coordinateSpace": "canonical-source-pixels", "views": views_result,
                      "measurementStatus": "partial" if partial else "complete",
                      "coverage": {"requested": requested, "unavailable": unavailable},
                      "assessment": {"referenceResemblance": "requires-visual-review", "assembly": "not-run", "function": "not-run"},
                      "modelReadOnly": True, "imagePipeline": dependencies,
                      "board": {"path": "board.png", "sha256": _sha(stages / "board.png"), **board},
                      "timing": {"sourceSeconds": source_seconds, "captureSeconds": capture_seconds,
                                 "measurementAndBoardSeconds": time.monotonic()-started-source_seconds-capture_seconds,
                                 "totalSeconds": time.monotonic()-started}}
            payload = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False).encode("utf-8") + b"\n"
            if len(payload) > MAX_REPORT_BYTES:
                raise ValueError("reference review report exceeds the 2-MiB budget")
            (stages / "review.json").write_bytes(payload)
            _existing_output(stages, state["projectId"])
            unchanged()
            # Retain only small annotation inputs once, outside authoritative model state.
            for item in resources.values():
                resource = p.relative_file(root, item["path"])
                _no_symlinks(resource)
                resource.parent.mkdir(parents=True, exist_ok=True)
                if resource.exists():
                    if _sha(resource) != item["sha256"]:
                        raise ValueError("review resource path contains unrelated bytes")
                else:
                    with tempfile.NamedTemporaryFile(prefix=".mask-", dir=resource.parent, delete=False) as temporary_mask:
                        pending = Path(temporary_mask.name)
                    try:
                        shutil.copyfile(item["temporaryPath"], pending)
                        if _sha(pending) != item["sha256"]:
                            raise ValueError("annotation mask changed during resource capture")
                        os.replace(pending, resource)
                    finally:
                        pending.unlink(missing_ok=True)
            _publish(stages, target, state["projectId"], unchanged)
            return {"ok": True, "report": str(target / "review.json"), "board": str(target / "board.png"),
                    "candidateRevision": candidate_id, "baselineRevision": baseline,
                    "measurementStatus": report["measurementStatus"], "freshness": "current", "reused": False}
    finally:
        for image in images:
            image.close()
        if stages.exists():
            shutil.rmtree(stages)


def _unavailable_count(value):
    if isinstance(value, dict):
        return int(value.get("status") in {"unavailable", "not-comparable"}) + sum(
            _unavailable_count(v) for k, v in value.items() if k != "status")
    if isinstance(value, list):
        return sum(_unavailable_count(item) for item in value)
    return 0
