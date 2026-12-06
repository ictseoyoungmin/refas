"""Independent small-scene oracles for source-coordinate observations."""
from array import array
import json
import math
from pathlib import Path
import random
import sys
import unittest


sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/refas/scripts"))
from production import reference_measure as measure


def binary(width, height, points):
    return bytearray((x, y) in points for y in range(height) for x in range(width))


def source(width, height, points, unknown=()):
    return bytearray(128 if (x, y) in unknown else 255 if (x, y) in points else 0
                     for y in range(height) for x in range(width))


def rectangle(left, top, right, bottom):
    return {(x, y) for y in range(top, bottom) for x in range(left, right)}


def landmark(name, pixel, uncertainty=0, kind="datum", observation="visible"):
    return {"id": name, "type": kind,
            "source": {"pixel": pixel, "uncertaintyPixels": uncertainty, "observation": observation}}


def capture(**points):
    return {name: {"status": "resolved", "pixel": point, "visibility": "not-applicable"}
            for name, point in points.items()}


class DistanceTransformTests(unittest.TestCase):
    def assert_oracle(self, points, width, height, spacing):
        mask = binary(width, height, points)
        distance, witness = measure.edt_squared(mask, width, height, pixel_scale=spacing)
        self.assertIsInstance(distance, array)
        self.assertEqual(len(witness), width * height)
        for y in range(height):
            for x in range(width):
                i = y * width + x
                if not points:
                    self.assertTrue(math.isinf(distance[i]))
                    self.assertEqual(witness[i], -1)
                    continue
                possibilities = [((spacing[0] * (x - tx)) ** 2 + (spacing[1] * (y - ty)) ** 2,
                                  ty * width + tx) for tx, ty in points]
                expected_distance, expected_site = min(possibilities)
                self.assertAlmostEqual(distance[i] / max(1, expected_distance), expected_distance / max(1, expected_distance), places=12)
                self.assertIn((witness[i] % width, witness[i] // width), points)
                wx, wy = witness[i] % width, witness[i] // width
                actual_distance = (spacing[0] * (x - wx)) ** 2 + (spacing[1] * (y - wy)) ** 2
                self.assertAlmostEqual(actual_distance / max(1, expected_distance), expected_distance / max(1, expected_distance), places=12)
                if spacing == (1, 1):
                    self.assertEqual(witness[i], expected_site)

    def test_exact_separable_transform_against_brute_force(self):
        rng = random.Random(20261206)
        for width, height in ((1, 1), (1, 7), (8, 1), (5, 7), (8, 6)):
            for spacing in ((1, 1), (2, .5), (.125, 3.5), (1e-6, 1e4)):
                for _ in range(10):
                    points = {(x, y) for y in range(height) for x in range(width) if rng.random() < .2}
                    self.assert_oracle(points, width, height, spacing)

    def test_empty_full_targets_and_ties(self):
        self.assert_oracle(set(), 6, 4, (1, 1))
        self.assert_oracle(rectangle(0, 0, 6, 4), 6, 4, (1, 1))
        self.assert_oracle({(0, 2), (4, 2), (2, 0), (2, 4)}, 5, 5, (1, 1))

    def test_input_budget_and_nonfinite_spacing_rejected(self):
        for args in (([], 0, 1), ([0] * 3, 2, 2), ([2], 1, 1), ([.0], 1, 1),
                     ([0], True, 1), ([], 1025, 1024), ([], 4097, 1)):
            with self.subTest(args=args[:1]), self.assertRaises(ValueError):
                measure.edt_squared(*args)
        for scale in ((0, 1), (-1, 1), (math.inf, 1), (math.nan, 1), (True, 1)):
            with self.subTest(scale=scale), self.assertRaises(ValueError):
                measure.edt_squared([1], 1, 1, pixel_scale=scale)


class MaskObservationTests(unittest.TestCase):
    def test_occupancy_matches_coordinate_set_oracle_and_keeps_translation(self):
        before, after = rectangle(1, 2, 5, 7), rectangle(3, 3, 7, 8)
        a, b = source(10, 10, before), binary(10, 10, after)
        snapshot = (bytes(a), bytes(b))
        result = measure.compare_masks(a, b, 10, 10, pixel_scale=(2, 3), source_origin=(100, 200))
        occupancy = result["occupancy"]
        self.assertEqual(occupancy["sourcePixels"], len(before))
        self.assertEqual(occupancy["candidatePixels"], len(after))
        self.assertEqual(occupancy["missingPixels"], len(before - after))
        self.assertEqual(occupancy["excessPixels"], len(after - before))
        self.assertEqual(occupancy["iou"], len(before & after) / len(before | after))
        self.assertEqual(occupancy["missingAreaSourcePixels"], len(before - after) * 6)
        self.assertEqual((bytes(a), bytes(b)), snapshot)
        for direction in result["contour"]["sourceToCandidate"], result["contour"]["candidateToSource"]:
            self.assertGreater(direction["meanPixels"], 0)
            self.assertLessEqual(len(direction["witnesses"]), 16)
            for witness in direction["witnesses"]:
                self.assertAlmostEqual(math.hypot(*witness["delta"]), witness["distancePixels"])
                self.assertGreaterEqual(witness["from"][0], 100)
                self.assertGreaterEqual(witness["to"][1], 200)
        self.assertEqual(result["assessment"]["referenceResemblance"], "requires-visual-review")
        json.dumps(result, allow_nan=False)

    def test_contour_distances_are_independently_oracled(self):
        # A single occupied cell is a known cell-centre boundary, so distance
        # is exactly sqrt((3*2)^2 + (4*.5)^2), independent of extraction code.
        result = measure.compare_masks(source(9, 9, {(2, 2)}), binary(9, 9, {(5, 6)}), 9, 9,
                                       pixel_scale=(2, .5), source_origin=(30, 40))
        expected = math.sqrt(40)
        for direction in result["contour"]["sourceToCandidate"], result["contour"]["candidateToSource"]:
            self.assertEqual(direction["count"], 1)
            for key in ("meanPixels", "p95Pixels", "maxPixels"):
                self.assertAlmostEqual(direction[key], expected)
        self.assertEqual(result["contour"]["sourceToCandidate"]["witnesses"][0]["from"], [35, 41.25])
        self.assertEqual(result["contour"]["sourceToCandidate"]["witnesses"][0]["to"], [41, 43.25])

    def test_bidirectional_summary_percentiles_and_witnesses_against_sets(self):
        rng = random.Random(1847)
        cells = [(x, y) for x in range(2, 29, 2) for y in range(2, 29, 2)]
        a, b = set(rng.sample(cells, 31)), set(rng.sample(cells, 47))
        result = measure.compare_masks(source(31, 31, a), binary(31, 31, b), 31, 31,
                                       pixel_scale=(1.5, .75), max_witnesses=3)
        for name, queries, targets in (("sourceToCandidate", a, b), ("candidateToSource", b, a)):
            oracle = sorted(min(math.hypot((x - tx) * 1.5, (y - ty) * .75) for tx, ty in targets)
                            for x, y in queries)
            measured = result["contour"][name]
            self.assertAlmostEqual(measured["meanPixels"], math.fsum(oracle) / len(oracle))
            self.assertAlmostEqual(measured["p95Pixels"], oracle[math.ceil(.95 * len(oracle)) - 1])
            self.assertAlmostEqual(measured["maxPixels"], oracle[-1])
            self.assertEqual(len(measured["witnesses"]), 3)
            self.assertAlmostEqual(measured["witnesses"][0]["distancePixels"], oracle[-1])

    def test_unknown_neighbours_and_capture_edges_never_create_contours(self):
        unknown = {(4, 3)}
        result = measure.compare_masks(source(8, 8, {(3, 3)}, unknown), binary(8, 8, {(3, 3)}), 8, 8)
        self.assertEqual(result["occupancy"]["iou"], 1)
        self.assertEqual(result["occupancy"]["unknownPixels"], 1)
        self.assertEqual(result["measurementStatus"], "partial")
        self.assertEqual(result["contour"]["sourceToCandidate"]["status"], "unavailable")
        self.assertEqual(result["contour"]["candidateToSource"]["status"], "unavailable")
        self.assertFalse(any(measure.boundary_mask([1] * 64, 8, 8)))
        # Capture border samples are omitted even if their next pixel is BG.
        border = binary(8, 8, {(0, 3), (7, 4), (3, 0), (4, 7)})
        self.assertFalse(any(measure.boundary_mask(border, 8, 8)))

    def test_region_queries_use_full_capture_targets_without_new_crop_contour(self):
        result = measure.compare_masks(source(12, 9, {(4, 4)}), binary(12, 9, {(8, 4)}), 12, 9,
                                       region=(3, 3, 6, 6))
        self.assertEqual(result["occupancy"]["iou"], 0)
        self.assertIn("candidate-empty", result["reasons"])
        self.assertEqual(result["contour"]["sourceToCandidate"]["maxPixels"], 4)
        self.assertEqual(result["contour"]["candidateToSource"]["reason"], "query-boundary-empty")
        filled = rectangle(1, 1, 11, 8)
        result = measure.compare_masks(source(12, 9, filled), binary(12, 9, filled), 12, 9,
                                       region=(4, 3, 8, 6))
        self.assertEqual(result["contour"]["sourceToCandidate"]["count"], 0)

    def test_small_closed_hole_cannot_hide_in_global_iou(self):
        body = rectangle(1, 1, 63, 63)
        hole = rectangle(30, 30, 33, 33)
        a, b = source(64, 64, body - hole), binary(64, 64, body)
        whole = measure.compare_masks(a, b, 64, 64)
        detail = measure.compare_masks(a, b, 64, 64, region=(29, 29, 34, 34))
        self.assertGreater(whole["occupancy"]["iou"], .99)
        self.assertEqual(detail["occupancy"]["excessPixels"], 9)
        self.assertEqual(detail["occupancy"]["iou"], 16 / 25)
        gap = measure.gap_intrusion(binary(64, 64, hole), b, 64, 64)
        self.assertEqual(gap["intrusionFraction"], 1)
        self.assertEqual(gap["intrusionBounds"], [30, 30, 33, 33])

    def test_empty_and_unobservable_are_not_perfect(self):
        empty = binary(6, 6, set())
        both = measure.compare_masks(empty, empty, 6, 6)
        self.assertIsNone(both["occupancy"]["iou"])
        self.assertEqual(both["status"], "unavailable")
        disappeared = measure.compare_masks(source(6, 6, {(2, 2)}), empty, 6, 6)
        self.assertEqual(disappeared["occupancy"]["iou"], 0)
        self.assertEqual(disappeared["contour"]["sourceToCandidate"]["reason"], "target-boundary-empty")
        unknown = measure.compare_masks([128] * 36, binary(6, 6, {(2, 2)}), 6, 6)
        self.assertIsNone(unknown["occupancy"]["iou"])
        self.assertEqual(unknown["occupancy"]["knownFraction"], 0)
        for value in (both, disappeared, unknown):
            json.dumps(value, allow_nan=False)

    def test_scanlines_preserve_disconnected_spans_and_unknown(self):
        occupied = {(1, 2), (2, 2), (5, 2), (6, 2)}
        values = source(9, 5, occupied, {(3, 2)})
        result = measure.mask_spans(values, 9, 5, axis="x", at=25, source=True,
                                    pixel_scale=(2, 3), source_origin=(10, 18))
        self.assertEqual(result["spans"], [{"start": 12, "end": 16, "width": 4},
                                          {"start": 20, "end": 24, "width": 4}])
        self.assertEqual(result["unknownSpans"], [{"start": 16, "end": 18, "width": 2}])
        self.assertEqual(result["sampledAt"], 25.5)
        vertical = measure.mask_spans(binary(5, 9, {(2, 1), (2, 2), (2, 5)}), 5, 9,
                                      axis="y", at=2.5)
        self.assertEqual(vertical["spans"], [{"start": 1, "end": 3, "width": 2},
                                            {"start": 5, "end": 6, "width": 1}])
        self.assertEqual(measure.mask_spans(values, 9, 5, axis="x", at=500, source=True)["reason"],
                         "scanline-outside-region")
        unknown = measure.mask_spans([128] * 25, 5, 5, axis="x", at=2.5, source=True)
        self.assertEqual(unknown["reason"], "no-known-scanline-samples")
        self.assertEqual(unknown["knownSampleFraction"], 0)

    def test_gap_unknown_exclusion_and_budget_rejection(self):
        gap = binary(5, 5, {(2, 2), (3, 2)})
        known = binary(5, 5, rectangle(0, 0, 5, 5) - {(3, 2)})
        result = measure.gap_intrusion(gap, gap, 5, 5, known_mask=known, pixel_scale=(2, 3))
        self.assertEqual(result["gapPixels"], 1)
        self.assertEqual(result["unknownGapPixels"], 1)
        self.assertEqual(result["intrusionAreaSourcePixels"], 6)
        for call in (lambda: measure.compare_masks([127], [0], 1, 1),
                     lambda: measure.compare_masks([0], [0], 1, 1, region=[0, 0, 2, 1]),
                     lambda: measure.compare_masks([0], [0], 1, 1, max_witnesses=65),
                     lambda: measure.mask_spans([0], 1, 1, axis="z", at=0)):
            with self.assertRaises(ValueError):
                call()


class PointObservationTests(unittest.TestCase):
    def test_displacement_source_units_and_resolution(self):
        specs = [landmark("anchor", [100, 200], uncertainty=2)]
        result = measure.measure_landmarks(specs, capture(anchor=[103, 204]), capture(anchor=[106, 208]))[0]
        self.assertEqual(result["candidateDisplacement"], [3, 4])
        self.assertEqual(result["candidateError"], 5)
        self.assertEqual(result["baselineError"], 10)
        self.assertEqual(result["deltaError"], -5)
        self.assertEqual(result["resolutionStatus"], "resolved-change")
        result = measure.measure_landmarks(specs, capture(anchor=[103, 204]), capture(anchor=[103, 205]))[0]
        self.assertEqual(result["resolutionStatus"], "indistinguishable-at-resolution")

    def test_surface_visibility_mismatch_retains_projection_but_not_match(self):
        specs = [landmark("lip", [10, 10], kind="surface")]
        native = {"lip": {"status": "resolved", "pixel": [13, 14], "visibility": "occluded"}}
        result = measure.measure_landmarks(specs, native)[0]
        self.assertEqual(result["status"], "unavailable")
        self.assertEqual(result["reason"], "visibility-mismatch")
        self.assertEqual(result["candidateProjectedError"], 5)
        self.assertIsNone(result["candidateError"])
        native["lip"]["visibility"] = "visible"
        self.assertEqual(measure.measure_landmarks(specs, native)[0]["candidateError"], 5)

    def test_uncertain_source_and_missing_binding_stay_explicit(self):
        specs = [landmark("hidden", [1, 1], observation="occluded"), landmark("lost", [5, 5])]
        result = measure.measure_landmarks(specs, capture(hidden=[1, 1]))
        self.assertEqual(result[0]["reason"], "source-occluded")
        self.assertIsNone(result[0]["candidateError"])
        self.assertEqual(result[1]["reason"], "binding-not-resolved")
        self.assertEqual(result[0]["baselineStatus"], "not-requested")
        json.dumps(result, allow_nan=False)

    def test_distance_ratio_and_projected_angle_known_answers(self):
        specs = [landmark("a", [0, 0]), landmark("b", [3, 4]),
                 landmark("c", [0, 0]), landmark("d", [-4, 3])]
        definitions = [{"id": "length", "kind": "distance2d", "points": ["a", "b"]},
                       {"id": "ratio", "kind": "ratio2d", "numerator": ["a", "b"], "denominator": ["c", "d"]},
                       {"id": "angle", "kind": "angle2d", "directions": [["a", "b"], ["c", "d"]]}]
        current = capture(a=[0, 0], b=[6, 8], c=[0, 0], d=[-4, 3])
        previous = capture(a=[0, 0], b=[9, 12], c=[0, 0], d=[-4, 3])
        rows = measure.measure_definitions(definitions, specs, current, previous)
        self.assertEqual(rows[0]["sourceValue"], 5)
        self.assertEqual(rows[0]["candidateValue"], 10)
        self.assertEqual(rows[0]["deltaError"], -5)
        self.assertEqual(rows[1]["sourceValue"], 1)
        self.assertEqual(rows[1]["candidateValue"], 2)
        self.assertEqual(rows[1]["deltaError"], -1)
        self.assertAlmostEqual(rows[2]["sourceValue"], 90)
        self.assertAlmostEqual(rows[2]["candidateValue"], 90)
        self.assertEqual(rows[2]["unit"], "projected-degrees")
        json.dumps(rows, allow_nan=False)

    def test_denominator_and_direction_uncertainty_do_not_claim_precision(self):
        specs = [landmark("a", [0, 0], 1), landmark("b", [1, 0], 1),
                 landmark("c", [0, 0]), landmark("d", [3, 4])]
        current = capture(a=[0, 0], b=[1, 0], c=[0, 0], d=[3, 4])
        definitions = [{"id": "r", "kind": "ratio2d", "numerator": ["c", "d"], "denominator": ["a", "b"]},
                       {"id": "a", "kind": "angle2d", "directions": [["a", "b"], ["c", "d"]]}]
        rows = measure.measure_definitions(definitions, specs, current)
        self.assertEqual(rows[0]["reason"], "denominator-unresolved-at-uncertainty")
        self.assertEqual(rows[1]["reason"], "direction-unresolved-at-uncertainty")
        self.assertIsNone(rows[0]["candidateError"])

    def test_undefined_native_and_invalid_named_measurements(self):
        specs = [landmark("a", [0, 0]), landmark("b", [3, 4])]
        definition = {"id": "d", "kind": "distance2d", "points": ["a", "b"]}
        rows = measure.measure_definitions([definition], specs, capture(a=[0, 0]))
        self.assertEqual(rows[0]["reason"], "binding-not-resolved")
        self.assertEqual(rows[0]["sourceValue"], 5)
        with self.assertRaises(ValueError):
            measure.measure_definitions([{**definition, "points": ["a", "missing"]}], specs, {})
        with self.assertRaises(ValueError):
            measure.measure_landmarks([landmark("a", [math.nan, 0])], {})

    def test_ratio_overflow_becomes_unavailable_not_nonfinite_json(self):
        specs = [landmark("a", [0, 0]), landmark("b", [1e12, 0]),
                 landmark("c", [0, 0]), landmark("d", [1e-320, 0])]
        definition = {"id": "ratio", "kind": "ratio2d", "numerator": ["a", "b"], "denominator": ["c", "d"]}
        row = measure.measure_definitions([definition], specs, capture(a=[0, 0], b=[1e12, 0], c=[0, 0], d=[1e-320, 0]))[0]
        self.assertEqual(row["reason"], "measurement-out-of-range")
        self.assertIsNone(row["candidateError"])
        json.dumps(row, allow_nan=False)


class FeatureObservationTests(unittest.TestCase):
    def setUp(self):
        self.specs = [landmark("a", [0, 0]), landmark("b", [4, 0]), landmark("c", [4, 3])]
        self.feature = {"id": "shoulder", "kind": "crease", "polyline": [[0, 0], [4, 0], [4, 3]],
                        "landmarks": ["a", "b", "c"]}

    def test_paired_positions_lengths_and_directions_remain_distinct(self):
        row = measure.measure_polylines([self.feature], self.specs,
                                        capture(a=[1, 0], b=[5, 0], c=[5, 3]),
                                        capture(a=[2, 0], b=[6, 0], c=[6, 3]))[0]
        self.assertEqual(row["status"], "measured")
        self.assertEqual(row["sourceLengthPixels"], 7)
        self.assertEqual(row["candidateShape"]["lengthPixels"], 7)
        self.assertEqual(row["candidateShape"]["segmentAngleErrorsDegrees"], [0, 0])
        self.assertEqual(row["candidateError"], 1)
        self.assertEqual(row["deltaError"], -1)
        self.assertIn("intervening surface curvature is not measured", row["scope"])
        json.dumps(row, allow_nan=False)

    def test_unbound_and_mismatched_source_features_are_not_scored(self):
        unbound = {key: value for key, value in self.feature.items() if key != "landmarks"}
        row = measure.measure_polylines([unbound], self.specs, {})[0]
        self.assertEqual(row["reason"], "native-feature-correspondence-not-provided")
        wrong = {**self.feature, "polyline": [[0, 0], [4, 0], [7, 9]]}
        row = measure.measure_polylines([wrong], self.specs, {})[0]
        self.assertEqual(row["reason"], "source-feature-correspondence-mismatch")

    def test_missing_feature_point_and_degenerate_segment_are_explicit(self):
        row = measure.measure_polylines([self.feature], self.specs, capture(a=[0, 0], b=[4, 0]))[0]
        self.assertEqual(row["candidateUnavailableLandmarks"], [{"id": "c", "reason": "binding-not-resolved"}])
        row = measure.measure_polylines([self.feature], self.specs,
                                        capture(a=[0, 0], b=[4, 0], c=[4, 0]))[0]
        self.assertEqual(row["baselineStatus"], "not-requested")
        self.assertEqual(row["candidateShape"]["segmentAngleErrorsDegrees"], [0, None])
        self.assertEqual(row["candidateShape"]["maxPointErrorPixels"], 3)


if __name__ == "__main__":
    unittest.main()
