"""Host review transactions and image coordinates using small synthetic inputs."""
import base64
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/refas/scripts"))
from production import project, reference_review as review
from production.review import capture_plan, validate_review
from production.review_board import display_transform
from test_production_project import fake_worker

try:
    from PIL import Image, ImageCms, ImageDraw
    PILLOW = True
except ImportError:
    PILLOW = False


@unittest.skipUnless(PILLOW, "Install optional requirements-review.txt for host image review tests")
class ReferenceReviewTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.folder = Path(self.temporary.name)
        self.root = self.folder / "project"
        self.source = self.folder / "source.png"
        with Image.new("RGB", (64, 48), "white") as image:
            ImageDraw.Draw(image).rectangle((16, 8, 47, 39), fill=(40, 55, 70))
            image.save(self.source)
        project.initialize(self.root, "Synthetic reference", [self.source])
        self.script = self.folder / "build.py"
        self.script.write_text("# synthetic native input\n")
        self.revision = project.run_edit(self.root, self.script, "build", views=[],
                                         output_profile="native", executor=fake_worker)
        self.specification = {"schema": "refas.production.review/v3", "lighting": {"center": [0, 0, 0], "radius": 1},
            "views": [{"name": "source-main", "purpose": "reference", "frame": {"imageSize": [64, 48]},
                       "pose": {"frame": 1},
                       "camera": {"projection": "orthographic", "position": [0, -4, 0],
                                  "rotationQuaternionWXYZ": [1, 0, 0, 0], "orthoScale": 2},
                       "source": {"sourceSha256": project.digest(self.source), "canonicalImageSize": [64, 48],
                                  "framePixels": [0, 0, 64, 48], "cameraBasis": "source-provided"},
                       "regions": [{"id": "whole", "role": "context", "rectPixels": [0, 0, 64, 48]},
                                   {"id": "right", "role": "target", "rectPixels": [32, 8, 56, 40],
                                    "detail": {"mode": "rerender", "samplingScale": 2, "paddingPixels": 2}},
                                   {"id": "left", "role": "protected", "rectPixels": [8, 8, 28, 40]}],
                       "grid": {"divisions": [8, 6]},
                       "silhouette": {"kind": "polygons", "outside": "background",
                                      "foreground": [[[16, 8], [48, 8], [48, 40], [16, 40]]]},
                       "measurements": [{"id": "width", "kind": "mask-span", "axis": "x", "at": 24}],
                       "features": [{"id": "gap", "kind": "through-gap", "polygon": [[48, 10], [52, 10], [52, 38], [48, 38]]}]}]}
        self.spec_path = self.folder / "spec.json"
        self.write_spec()
        self.calls = []
        self.capture = self.make_capture()

    def write_spec(self):
        project.atomic_json(self.spec_path, self.specification)

    def make_capture(self, *, fail=False, object_id=False, candidate_width=36, different_pose=False):
        def capture(native, specification, names, destination, role, timeout):
            self.calls.append((role, list(names)))
            if fail:
                raise ValueError("injected capture failure")
            records = []
            for view in specification["views"]:
                if view["name"] not in names:
                    continue

                def raster(region=None):
                    plan = capture_plan(view, specification["render"], region)
                    polygon = [[16, 8], [16+(candidate_width if role == "candidate" else 32), 8],
                               [16+(candidate_width if role == "candidate" else 32), 40], [16, 40]]
                    mask = review._rasterize_polygons([(polygon, 255)], plan["imageSize"], plan["sourcePixels"])
                    stem = view["name"] + ("-"+region["id"] if region else "")
                    path = destination / (stem+".png")
                    with Image.new("RGBA", tuple(plan["imageSize"]), (100, 125, 155, 255)) as image:
                        image.putalpha(mask)
                        image.save(path)
                    result = {"path": str(path), "sha256": project.digest(path), "imageSize": plan["imageSize"],
                              "sourceRectPixels": plan["sourcePixels"], "camera": view["camera"],
                              "pose": {"frame": 2 if different_pose and role == "baseline" else 1, "subframe": 0},
                              "renderer": {"pipelineVersion": capture.identity["pipelineVersion"]}}
                    if object_id:
                        path = destination / (stem+"-mask.png")
                        with Image.new("RGBA", mask.size, (0, 0, 0, 255)) as image:
                            image.paste((255, 255, 255, 255), (0, 0, *mask.size), mask)
                            image.save(path)
                        result.update(maskPath=str(path), maskSha256=project.digest(path))
                    mask.close()
                    if region:
                        result["region"] = region["id"]
                    return result

                whole = raster()
                whole.update(view=view["name"], landmarks={}, details=[raster(region) for region in view["regions"]
                             if region.get("detail", {}).get("mode") == "rerender"])
                records.append(whole)
            return {"nativeSha256": project.digest(native), "blenderVersion": "synthetic", "observations": records}
        capture.identity = {"blenderVersion": "synthetic", "pipelineVersion": "synthetic"}
        return capture

    def run_review(self, **kwargs):
        return review.review_reference(self.root, review_spec=self.spec_path, capture=kwargs.pop("capture", self.capture), **kwargs)

    def report(self, result):
        return project.read_json(result["report"])

    def state_inventory(self):
        return {str(path.relative_to(self.root)): project.digest(path)
                for path in (self.root / ".refas2").rglob("*") if path.is_file()}

    def test_review_preserves_native_state_and_publishes_only_pair(self):
        before = self.state_inventory()
        result = self.run_review()
        self.assertEqual(before, self.state_inventory())
        self.assertEqual({"review.json", "board.png"}, {path.name for path in Path(result["report"]).parent.iterdir()})
        report = self.report(result)
        self.assertTrue(report["modelReadOnly"])
        self.assertEqual(report["assessment"]["referenceResemblance"], "requires-visual-review")
        whole = report["views"][0]["regions"][0]
        self.assertAlmostEqual(whole["candidate"]["occupancy"]["iou"], 32/36)
        self.assertEqual(report["views"][0]["measurements"][0]["source"]["spans"], [{"start": 16, "end": 48, "width": 32}])
        self.assertEqual(report["views"][0]["features"][0]["candidate"]["intrusionFraction"], 1)
        self.assertLess(Path(result["report"]).stat().st_size, review.MAX_REPORT_BYTES)

    def test_dependency_probe_reports_webp_and_missing_codec_cleanly(self):
        dependencies = review.check_review_dependencies()
        self.assertEqual(dependencies["status"], "available")
        self.assertEqual(dependencies["formats"], ["PNG", "JPEG", "WEBP"])
        with mock.patch.dict(Image.SAVE, clear=False):
            Image.SAVE.pop("WEBP")
            dependencies = review.check_review_dependencies()
            self.assertEqual(dependencies["status"], "available")
            self.assertEqual(dependencies["formats"], ["PNG", "JPEG"])
            self.assertIn("WEBP", dependencies["unavailableFormats"])
            report = self.report(self.run_review())
            self.assertEqual(report["imagePipeline"]["formats"], ["PNG", "JPEG"])
            self.assertTrue(report["modelReadOnly"])

    def test_lossless_webp_preserves_exact_pixels_alpha_and_original_digest(self):
        for mode in ("RGB", "RGBA"):
            with self.subTest(mode=mode):
                path = self.folder / (mode + ".webp")
                pixels = [(11, 37, 89, 0), (40, 90, 160, 73), (201, 99, 7, 255),
                          (4, 52, 111, 255), (131, 61, 82, 128), (255, 255, 255, 255)]
                if mode == "RGB":
                    pixels = [pixel[:3] for pixel in pixels]
                with Image.new(mode, (3, 2)) as source:
                    source.putdata(pixels)
                    source.save(path, lossless=True, exact=True)
                original_digest = project.digest(path)
                canonical, metadata = review.canonicalize_source(path, original_digest)
                with canonical:
                    expected = [pixel if mode == "RGBA" else (*pixel, 255) for pixel in pixels]
                    self.assertEqual(canonical.tobytes(), bytes(value for pixel in expected for value in pixel))
                    self.assertEqual(canonical.mode, "RGBA")
                    self.assertEqual(metadata["rawImageSize"], [3, 2])
                    self.assertEqual(metadata["canonicalImageSize"], [3, 2])
                    self.assertEqual(metadata["sourceSha256"], original_digest)
                    self.assertEqual(metadata["colorManagement"]["policy"], "unprofiled-rgb-assumed-srgb")
                self.assertEqual(project.digest(path), original_digest)

    def test_webp_exif_and_embedded_srgb_keep_canonical_pixels_and_alpha(self):
        path = self.folder / "oriented-profiled.webp"
        profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
        pixels = [(11, 37, 89, 0), (40, 90, 160, 73), (201, 99, 7, 255),
                  (4, 52, 111, 255), (131, 61, 82, 128), (255, 255, 255, 255)]
        with Image.new("RGBA", (3, 2)) as source:
            source.putdata(pixels)
            source.getexif()[274] = 6
            source.save(path, lossless=True, exact=True, exif=source.getexif(), icc_profile=profile)
        canonical, metadata = review.canonicalize_source(path, project.digest(path))
        with canonical:
            expected = [pixels[index] for index in (3, 0, 4, 1, 5, 2)]
            self.assertEqual(canonical.tobytes(), bytes(value for pixel in expected for value in pixel))
            self.assertEqual(metadata["rawImageSize"], [3, 2])
            self.assertEqual(metadata["canonicalImageSize"], [2, 3])
            self.assertEqual(metadata["exifOrientation"], 6)
            self.assertEqual(metadata["rawToCanonical"], [[0, -1, 2], [1, 0, 0], [0, 0, 1]])
            self.assertEqual(metadata["colorManagement"],
                             {"policy": "icc-to-srgb", "iccSha256": hashlib.sha256(profile).hexdigest()})

    def test_lossy_webp_and_jpeg_remain_supported(self):
        for suffix in ("webp", "jpg"):
            with self.subTest(suffix=suffix):
                path = self.folder / ("lossy." + suffix)
                with Image.new("RGB", (3, 2), (40, 90, 160)) as source:
                    source.save(path)
                canonical, metadata = review.canonicalize_source(path, project.digest(path))
                with canonical, Image.open(path) as decoded, decoded.convert("RGBA") as expected:
                    self.assertEqual(canonical.tobytes(), expected.tobytes())
                    self.assertEqual(metadata["canonicalImageSize"], [3, 2])

    def test_animated_webp_is_rejected_before_decoder_allocation(self):
        path = self.folder / "animated.webp"
        with Image.new("RGB", (3, 2), "red") as first, Image.new("RGB", (3, 2), "blue") as second:
            first.save(path, save_all=True, append_images=[second], duration=100, loop=0)
        with mock.patch.object(Image, "open", side_effect=AssertionError("must reject before decoding")):
            with self.assertRaisesRegex(ValueError, "still PNG/JPEG/WebP"):
                review.canonicalize_source(path, project.digest(path))

    def test_webp_budgets_are_enforced_before_decoder_allocation(self):
        exif = Image.Exif()
        exif[274] = 1
        for chunk, options in ((b"VP8 ", {}), (b"VP8L", {"lossless": True}),
                               (b"VP8X", {"lossless": True, "exif": exif})):
            with self.subTest(chunk=chunk):
                path = self.folder / "bounded.webp"
                with Image.new("RGB", (3, 2), (40, 90, 160)) as source:
                    source.save(path, **options)
                encoded = path.read_bytes()
                self.assertEqual(encoded[12:16], chunk)
                with mock.patch.object(Image, "open", side_effect=AssertionError("must reject before decoding")):
                    with mock.patch.object(review, "MAX_WEBP_BYTES", path.stat().st_size - 1):
                        with self.assertRaisesRegex(ValueError, "encoded-file budget"):
                            review.canonicalize_source(path, project.digest(path))
                    # A canvas one column over the real 64-Mpixel budget;
                    # the tiny payload must never reach the native decoder.
                    oversized = bytearray(encoded)
                    if chunk == b"VP8 ":
                        oversized[26:30] = (8193).to_bytes(2, "little") + (8192).to_bytes(2, "little")
                    elif chunk == b"VP8L":
                        oversized[21:25] = (8192 | (8191 << 14)).to_bytes(4, "little")
                    else:
                        oversized[24:30] = (8192).to_bytes(3, "little") + (8191).to_bytes(3, "little")
                    path.write_bytes(oversized)
                    with self.assertRaisesRegex(ValueError, "decode budget"):
                        review.canonicalize_source(path, project.digest(path))

    def test_webp_malformed_content_and_digest_mismatch_are_rejected(self):
        path = self.folder / "invalid.webp"
        with Image.new("RGB", (8, 6)) as source:
            source.putdata([(x * 23, y * 31, (x + y) * 15) for y in range(6) for x in range(8)])
            source.save(path, lossless=True)
        data = path.read_bytes()
        with mock.patch.object(Image, "open", side_effect=AssertionError("must verify source identity first")):
            with self.assertRaisesRegex(ValueError, "captured SHA-256"):
                review.canonicalize_source(path, "0" * 64)
        for malformed in (b"not an image", data[:-2], data[:25] + b"\0" * (len(data) - 25)):
            with self.subTest(content=malformed[:25]):
                path.write_bytes(malformed)
                with self.assertRaisesRegex(ValueError, "cannot decode the captured reference image"):
                    review.canonicalize_source(path, project.digest(path))

    def test_webp_original_flows_through_review_without_rebinding_source(self):
        path = self.folder / "original.webp"
        with Image.open(self.source) as source:
            source.save(path, lossless=True)
        self.root = self.folder / "webp-project"
        project.initialize(self.root, "WebP reference", [path])
        project.run_edit(self.root, self.script, "build", views=[], output_profile="native", executor=fake_worker)
        digest = project.digest(path)
        self.specification["views"][0]["source"]["sourceSha256"] = digest
        self.write_spec()
        before = self.state_inventory()
        report = self.report(self.run_review())
        self.assertEqual(self.state_inventory(), before)
        self.assertEqual(report["reviewSourceSha256"], [digest])
        self.assertEqual(report["sourceInfo"][0]["sourceSha256"], digest)
        self.assertEqual(report["sourceInfo"][0]["canonicalImageSize"], [64, 48])
        self.assertEqual(report["imagePipeline"]["formats"], ["PNG", "JPEG", "WEBP"])
        self.assertTrue(report["modelReadOnly"])

    def test_gray_icc_uses_gray_samples_and_preserves_alpha(self):
        # A small synthetic LCMS D50/gamma-2.2 grayscale profile. Its embedded
        # copyright permits free use; no system profile installation is needed.
        profile = base64.b64decode(
            "AAABXGxjbXMEQAAAbW50ckdSQVlYWVogB+oADAAGAA0ANAAGYWNzcEFQUEwAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAPbWAAEAAAAA0y1sY21zAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAEZGVzYwAAALQAAAA2Y3BydAAAAOwAAABMd3RwdAAAATgAAAAUa1RSQwAAAUwAAAAQbWx1YwAAAAAAAAABAAAADGVuVVMAAAAaAAAAHABnAHIAYQB5ACAAYgB1AGkAbAB0AC0AaQBuAABtbHVjAAAAAAAAAAEAAAAMZW5VUwAAADAAAAAcAE4AbwAgAGMAbwBwAHkAcgBpAGcAaAB0ACwAIAB1AHMAZQAgAGYAcgBlAGUAbAB5WFlaIAAAAAAAAPbWAAEAAAAA0y1wYXJhAAAAAAAAAAAAAjMz")
        for mode in ("L", "LA"):
            path = self.folder / ("gray-" + mode + ".png")
            with Image.new(mode, (3, 1)) as source:
                source.putdata([0, 128, 255] if mode == "L" else [(0, 255), (128, 73), (255, 0)])
                source.save(path, icc_profile=profile)
            image, metadata = review.canonicalize_source(path, project.digest(path))
            try:
                pixels = [image.getpixel((x, 0)) for x in range(3)]
                self.assertEqual(pixels[0], (0, 0, 0, 255))
                self.assertTrue(all(126 <= component <= 131 for component in pixels[1][:3]))
                self.assertEqual(pixels[1][3], 255 if mode == "L" else 73)
                self.assertEqual(pixels[2], (255, 255, 255, 255 if mode == "L" else 0))
                self.assertEqual(metadata["colorManagement"]["policy"], "icc-to-srgb")
            finally:
                image.close()

    def test_unavailable_requested_baseline_is_included_in_coverage(self):
        self.specification["views"][0]["landmarks"] = [{"id": "center", "type": "datum",
            "source": {"pixel": [32, 24], "observation": "constructed-center", "uncertaintyPixels": 0},
            "native": {"kind": "object-point", "object": "Body", "localPoint": [0, 0, 0]}}]
        self.write_spec()
        underlying = self.capture
        def capture(native, specification, names, destination, role, timeout):
            result = underlying(native, specification, names, destination, role, timeout)
            for row in result["observations"]:
                row["landmarks"] = {"center": ({"status": "unavailable", "reason": "object-not-found"}
                    if role == "baseline" else {"status": "resolved", "pixel": [32, 24]})}
            return result
        capture.identity = underlying.identity
        report = self.report(self.run_review(baseline=self.revision["head"], capture=capture))
        point = report["views"][0]["landmarks"][0]
        self.assertEqual(point["candidateStatus"], "measured")
        self.assertEqual(point["baselineStatus"], "unavailable")
        self.assertIsNone(point["deltaError"])
        self.assertEqual(report["measurementStatus"], "partial")
        self.assertEqual(report["coverage"]["unavailable"], 1)

    def test_same_region_has_identical_display_scale_and_source_coordinates(self):
        report = self.report(self.run_review(baseline=self.revision["head"]))
        cells = [row for row in report["board"]["layout"] if row["region"] == "right"]
        self.assertEqual(len(cells), 4)
        self.assertTrue(all(row["sourceRectPixels"] == cells[0]["sourceRectPixels"] and
                            row["sourceToPanel"] == cells[0]["sourceToPanel"] for row in cells))
        self.assertEqual(display_transform([32, 8, 56, 40], (240, 320)), [10, 0, -320, 0, 10, -80])

    def test_exact_request_reuses_valid_report_without_capture(self):
        first = self.run_review()
        count = len(self.calls)
        second = self.run_review()
        self.assertTrue(second["reused"])
        self.assertEqual(len(self.calls), count)
        self.capture.identity["pipelineVersion"] = "changed"
        self.run_review()
        self.assertEqual(len(self.calls), count+1)
        self.assertEqual(first["report"], second["report"])

    def test_failed_capture_preserves_previous_pair(self):
        first = self.run_review()
        previous = {key: Path(first[key]).read_bytes() for key in ("report", "board")}
        self.specification["views"][0]["grid"]["divisions"] = [4, 4]
        self.write_spec()
        with self.assertRaisesRegex(ValueError, "injected capture"):
            self.run_review(capture=self.make_capture(fail=True))
        for key in previous:
            self.assertEqual(Path(first[key]).read_bytes(), previous[key])

    def test_publish_rename_failure_rolls_back_whole_pair(self):
        first = self.run_review()
        previous = Path(first["report"]).read_bytes(), Path(first["board"]).read_bytes()
        self.specification["views"][0]["grid"]["divisions"] = [4, 4]
        self.write_spec()
        original = review.os.rename

        def fail_stage(source, destination):
            if ".review-stage-" in Path(source).name:
                raise OSError("injected publication failure")
            return original(source, destination)
        with mock.patch.object(review.os, "rename", side_effect=fail_stage):
            with self.assertRaisesRegex(OSError, "publication failure"):
                self.run_review()
        self.assertEqual(previous, (Path(first["report"]).read_bytes(), Path(first["board"]).read_bytes()))

    def test_refuses_state_output_and_unrelated_output_files(self):
        with self.assertRaisesRegex(ValueError, "separate"):
            self.run_review(out=self.root / ".refas2" / "review")
        output = self.folder / "unrelated"
        output.mkdir()
        (output / "notes.txt").write_text("keep")
        with self.assertRaisesRegex(ValueError, "unrelated"):
            self.run_review(out=output)
        self.assertEqual((output / "notes.txt").read_text(), "keep")

    def test_capture_grid_or_geometry_hash_change_aborts(self):
        real = self.capture
        def wrong_grid(*args):
            recorded = real(*args)
            recorded["observations"][0]["sourceRectPixels"][0] += 1
            return recorded
        with self.assertRaisesRegex(ValueError, "sampling grid"):
            self.run_review(capture=wrong_grid)
        self.assertFalse((self.root / "review/current").exists())

    def test_subject_id_uses_red_channel_not_opaque_alpha(self):
        self.specification["views"][0]["subject"] = {"objects": ["Body"]}
        self.write_spec()
        report = self.report(self.run_review(capture=self.make_capture(object_id=True)))
        self.assertEqual(report["views"][0]["regions"][0]["candidate"]["occupancy"]["candidatePixels"], 36*32)

    def test_revision_changes_observed_without_source_annotation(self):
        self.specification["views"][0].pop("silhouette")
        self.write_spec()
        report = self.report(self.run_review(baseline=self.revision["head"]))
        rows = report["views"][0]["regions"]
        self.assertEqual(rows[0]["revisionChange"]["occupancy"]["excessPixels"], 4*32)
        self.assertEqual(rows[2]["role"], "protected")
        self.assertEqual(rows[2]["revisionChange"]["occupancy"]["excessPixels"], 0)

    def test_different_saved_poses_keep_images_but_block_revision_delta(self):
        self.specification["views"][0].pop("pose")
        self.write_spec()
        report = self.report(self.run_review(baseline=self.revision["head"], capture=self.make_capture(different_pose=True)))
        row = report["views"][0]
        self.assertEqual(row["revisionComparison"]["reason"], "effective-pose-differs")
        self.assertEqual(row["regions"][0]["revisionChange"]["status"], "not-comparable")
        self.assertIsNone(row["regions"][0]["deltaIou"])

    def add_mask(self):
        path = self.folder / "mask.png"
        with Image.new("L", (64, 48), 0) as mask:
            ImageDraw.Draw(mask).rectangle((16, 8, 47, 39), fill=255)
            ImageDraw.Draw(mask).rectangle((0, 0, 7, 47), fill=128)
            mask.save(path)
        self.specification["views"][0]["silhouette"] = {"kind": "mask", "path": path.name, "sha256": project.digest(path)}
        self.write_spec()
        return path

    def test_mask_snapshots_and_feedback_are_small_recoverable_inputs(self):
        self.add_mask()
        result = self.run_review()
        report = self.report(result)
        self.assertEqual(report["measurementStatus"], "partial")
        self.assertTrue((self.root / report["resources"][0]["path"]).is_file())
        inputs = self.folder / "inputs"
        inputs.mkdir()
        current = project._load_revision(self.root / ".refas2", project.load_project(self.root), self.revision["head"])
        with mock.patch.object(review, "_pillow", side_effect=AssertionError("run must not import Pillow")):
            resources = review.snapshot_review_resources(validate_review(self.specification), self.spec_path, inputs)
            bound = review.capture_feedback(self.root, result["report"], inputs,
                      native_path=self.revision["outputs"]["blend"], current_revision=current)
        self.assertEqual(len(resources), 1)
        self.assertEqual(bound["feedbackCandidateRevision"], current["id"])
        self.assertEqual((inputs / "feedback.json").read_bytes(), Path(result["report"]).read_bytes())
        self.assertFalse(any(p.suffix == ".blend" or p.name == "board.png" for p in inputs.rglob("*")))

    def test_feedback_after_restore_accepts_same_bytes_and_records_both_ids(self):
        result = self.run_review()
        restored = project.restore(self.root, self.revision["head"])
        current = project._load_revision(self.root / ".refas2", project.load_project(self.root), restored["head"])
        inputs = self.folder / "feedback"
        inputs.mkdir()
        bound = review.capture_feedback(self.root, result["report"], inputs,
                  native_path=restored["outputs"]["blend"], current_revision=current)
        self.assertEqual(bound["feedbackCandidateRevision"], self.revision["head"])
        self.assertEqual(bound["editInputRevision"], restored["head"])
        self.assertEqual(review.latest_review_status(self.root)["freshness"], "current")

    def test_feedback_rejects_different_native_and_inactive_source(self):
        result = self.run_review()
        self.script.write_text("# different native\n")
        newer = project.run_edit(self.root, self.script, "change shape", views=[], output_profile="native", executor=fake_worker)
        current = project._load_revision(self.root / ".refas2", project.load_project(self.root), newer["head"])
        inputs = self.folder / "feedback"
        inputs.mkdir()
        with self.assertRaisesRegex(ValueError, "actual edit input native"):
            review.capture_feedback(self.root, result["report"], inputs, native_path=newer["outputs"]["blend"], current_revision=current)
        self.assertEqual(review.latest_review_status(self.root)["freshness"], "stale-native")

    def test_polygon_detail_samples_subpixels_instead_of_magnifying_whole(self):
        polygon = {"kind": "polygons", "outside": "background", "foreground": [[[.3, .3], [1.3, .3], [1.3, 1.3], [.3, 1.3]]]}
        with review._sample_mask(polygon, {"imageSize": [8, 8], "sourceRectPixels": [0, 0, 2, 2]}) as sampled:
            self.assertEqual(sum(value == 255 for value in sampled.tobytes()), 16)
            self.assertEqual(sampled.getpixel((0, 0)), 0)
            self.assertEqual(sampled.getpixel((1, 1)), 255)

    def test_exif_canonical_transform_and_profile_policy(self):
        for orientation, expected in ((1, [6, 4]), (3, [6, 4]), (6, [4, 6]), (8, [4, 6])):
            path = self.folder / ("orientation-"+str(orientation)+".png")
            with Image.new("RGB", (6, 4), "white") as image:
                image.putpixel((0, 0), (255, 0, 0))
                exif = image.getexif()
                exif[274] = orientation
                image.save(path, exif=exif)
            canonical, metadata = review.canonicalize_source(path, project.digest(path))
            try:
                self.assertEqual(metadata["canonicalImageSize"], expected)
                matrix = metadata["rawToCanonical"]
                point = [matrix[0][0]*.5 + matrix[0][1]*.5 + matrix[0][2],
                         matrix[1][0]*.5 + matrix[1][1]*.5 + matrix[1][2]]
                self.assertEqual(canonical.getpixel(tuple(int(v) for v in point)), (255, 0, 0, 255))
            finally:
                canonical.close()
        path = self.folder / "unprofiled-cmyk.jpg"
        with Image.new("CMYK", (2, 2)) as image:
            image.save(path)
        with self.assertRaisesRegex(ValueError, "embedded ICC"):
            review.canonicalize_source(path, project.digest(path))

    def test_invalid_mask_labels_rejected_before_capture(self):
        path = self.add_mask()
        with Image.new("L", (64, 48), 127) as mask:
            mask.save(path)
        self.specification["views"][0]["silhouette"]["sha256"] = project.digest(path)
        self.write_spec()
        with self.assertRaisesRegex(ValueError, "0, 128 or 255"):
            self.run_review()
        self.assertFalse(self.calls)

    def test_captured_mask_manifest_survives_original_spec_and_mask_removal(self):
        mask = self.add_mask()
        committed = project.run_edit(self.root, self.script, "capture annotation inputs", views=[],
                                     output_profile="native", executor=fake_worker, review_spec=self.spec_path)
        frozen_spec = Path(committed["inputs"]["review.json"])
        mask.unlink()
        self.spec_path.unlink()
        result = review.review_reference(self.root, review_spec=frozen_spec, capture=self.capture)
        self.assertEqual(self.report(result)["views"][0]["regions"][0]["candidate"]["occupancy"]["sourcePixels"], 32*32)
        self.assertTrue((frozen_spec.parent / "review-resources.json").is_file())
        repeated = project.run_edit(self.root, self.script, "reuse captured annotation", views=[],
                                    output_profile="native", executor=fake_worker, review_spec=frozen_spec)
        self.assertTrue(Path(repeated["inputs"]["review-resources.json"]).is_file())

    def test_selected_view_feedback_does_not_require_unobserved_masks(self):
        self.add_mask()
        unused = copy.deepcopy(self.specification["views"][0])
        unused["name"] = "not-selected"
        unused["silhouette"] = {"kind": "mask", "path": "absent-unused.png", "sha256": "a"*64}
        self.specification["views"].append(unused)
        self.write_spec()
        result = self.run_review(views=["source-main"])
        report = self.report(result)
        self.assertEqual(len(report["resources"]), 1)
        self.assertEqual(len(report["specification"]["views"]), 2)
        inputs = self.folder / "feedback-subset"
        inputs.mkdir()
        current = project._load_revision(self.root / ".refas2", project.load_project(self.root), self.revision["head"])
        bound = review.capture_feedback(self.root, result["report"], inputs,
                  native_path=self.revision["outputs"]["blend"], current_revision=current)
        self.assertEqual(len(bound["resources"]), 1)

    def test_source_inventory_cannot_be_removed_from_feedback(self):
        result = self.run_review()
        report = self.report(result)
        report["reviewSourceSha256"] = []
        altered = self.folder / "altered-feedback.json"
        project.atomic_json(altered, report)
        inputs = self.folder / "feedback-altered"
        inputs.mkdir()
        current = project._load_revision(self.root / ".refas2", project.load_project(self.root), self.revision["head"])
        with self.assertRaisesRegex(ValueError, "source inventory"):
            review.capture_feedback(self.root, altered, inputs,
                      native_path=self.revision["outputs"]["blend"], current_revision=current)

    def test_concurrent_spec_change_prevents_publication(self):
        original = self.capture
        def change_spec(*args):
            recorded = original(*args)
            self.specification["views"][0]["grid"]["divisions"] = [4, 4]
            self.write_spec()
            return recorded
        with self.assertRaisesRegex(ValueError, "input changed"):
            self.run_review(capture=change_spec)
        self.assertFalse((self.root / "review/current").exists())

    def test_board_budget_fails_before_capture_and_never_drops_target_rows(self):
        view = self.specification["views"][0]
        for index in range(3):
            view["regions"].append({"id": "extra-"+str(index), "role": "target", "rectPixels": [8, 8, 24, 24]})
        self.write_spec()
        with self.assertRaisesRegex(ValueError, "at most four detail rows"):
            self.run_review()
        self.assertFalse(self.calls)

    def test_immutable_capture_reuse_requires_spec_pose_renderer_and_raw_bytes(self):
        specification = validate_review(self.specification)
        metadata = self.folder / "cache-fixture"
        folder = metadata / "revisions" / ("f"*32)
        artifacts, inputs = folder / "artifacts", folder / "inputs"
        artifacts.mkdir(parents=True)
        inputs.mkdir()
        project.atomic_json(inputs / "review.json", specification)
        project.atomic_json(artifacts / "scene.json", {"frame": 1, "timing": {"subframe": 0}, "fingerprint": "synthetic-scene"})
        recorded = self.capture(Path(self.revision["outputs"]["blend"]), specification, ["source-main"], artifacts, "candidate", 30)
        view = specification["views"][0]
        whole = recorded["observations"][0]
        whole.update(framing="fixed-reference-spec", sourceSceneFingerprint="synthetic-scene")
        for record in [whole, *whole["details"]]:
            region = next((item for item in view["regions"] if item["id"] == record.get("region")), None)
            plan = capture_plan(view, specification["render"], region)
            record["path"] = Path(record["path"]).name
            record["renderer"].update(engine="CYCLES", device="CPU", samples=8, seed=0, size=plan["imageSize"],
                                      fullImageSize=plan["fullImageSize"], pixelAspect=plan["pixelAspect"],
                                      border=plan["border"], transparent=True, viewTransform="AgX", materialMode="clay")
        revision = {"id": "f"*32, "blenderVersion": "synthetic", "outputs": {"scene": "scene.json"}, "observations": [whole]}
        destination = self.folder / "reused"
        destination.mkdir()
        reused = review._reusable_captures(metadata, revision, specification, ["source-main"], destination, self.capture.identity)
        self.assertEqual(len(reused), 1)
        self.assertEqual(project.digest(reused[0]["path"]), whole["sha256"])
        changed = copy.deepcopy(specification)
        changed["views"][0]["grid"]["divisions"] = [4, 4]
        self.assertEqual(len(review._reusable_captures(metadata, revision, changed, ["source-main"], destination, self.capture.identity)), 1)
        changed["views"][0]["landmarks"].append({"id": "new-point", "type": "datum",
            "source": {"observation": "constructed-center", "pixel": [20, 20], "uncertaintyPixels": 0},
            "native": {"kind": "object-point", "object": "Marker", "localPoint": [0, 0, 0]}})
        self.assertEqual(review._reusable_captures(metadata, revision, changed, ["source-main"], destination, self.capture.identity), [])
        whole["pose"]["frame"] = 2
        self.assertEqual(review._reusable_captures(metadata, revision, specification, ["source-main"], destination, self.capture.identity), [])
        whole["pose"]["frame"] = 1
        (artifacts / whole["path"]).write_bytes(b"changed raw bytes")
        self.assertEqual(review._reusable_captures(metadata, revision, specification, ["source-main"], destination, self.capture.identity), [])


if __name__ == "__main__":
    unittest.main()
