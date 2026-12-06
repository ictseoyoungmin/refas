"""Source-frame schema/sampling tests with independent coordinate oracles."""
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'skills/refas/scripts'))
from production.review import (SCHEMA, SCHEMA_V3, MASK_ENCODING, capture_plan,
                               capture_spec_sha256, raster_to_source,
                               source_to_raster, validate_review)
from production.reference_space import mesh_topology_sha256


def specification(size=(1601, 1003), offset=(37, 51), projection='perspective'):
    width, height = size
    left, top = offset
    frame = [left, top, left + width, top + height]
    camera = {'projection': projection, 'position': [0, -6, 1],
              'rotationQuaternionWXYZ': [2, 2, 0, 0], 'shift': [.07, -.11], 'clip': [.01, 100]}
    if projection == 'perspective':
        camera.update(lensMm=50, sensorWidthMm=36, sensorHeightMm=24, sensorFit='HORIZONTAL')
    else:
        camera['orthoScale'] = 4
    return {'schema': SCHEMA_V3, 'lighting': {'center': [0, 0, .5], 'radius': 1.5},
            'views': [{'name': 'source', 'purpose': 'reference', 'frame': {'imageSize': [width, height]},
                       'camera': camera,
                       'source': {'sourceSha256': 'a' * 64, 'canonicalImageSize': [left + width + 17, top + height + 19],
                                  'framePixels': frame, 'cameraBasis': 'authored-estimate'},
                       'regions': [{'id': 'whole', 'role': 'context', 'rectPixels': frame}]}]}


def landmark(name, point, kind='datum'):
    native = ({'kind': 'vertex-group', 'object': 'Housing', 'group': name, 'basisTopologySha256': 'f' * 64}
              if kind == 'surface' else {'kind': 'object-point', 'object': name, 'localPoint': [0, 0, 0]})
    return {'id': name, 'type': kind, 'source': {'pixel': point, 'observation': 'visible', 'uncertaintyPixels': 2},
            'native': native}


class ReferenceSpecificationTests(unittest.TestCase):
    def test_v2_contract_and_unknown_fields_remain_unchanged(self):
        old = {'schema': SCHEMA, 'views': [{'name': 'front', 'position': [0, -2, 0],
                                          'target': [0, 0, 0], 'orthoScale': 4}],
               'lighting': {'center': [0, 0, 0], 'radius': 2}}
        normalized = validate_review(old)
        self.assertEqual(normalized, dict(old, background=[.065, .08, .115], transparent=False))
        self.assertEqual(validate_review(normalized), normalized)
        old['render'] = {'samples': 8}
        with self.assertRaisesRegex(ValueError, 'unknown'):
            validate_review(old)

    def test_v3_is_copied_idempotent_and_does_not_import_renderers(self):
        original = specification()
        previous = copy.deepcopy(original)
        normalized = validate_review(original)
        self.assertEqual(original, previous)
        self.assertTrue(normalized['transparent'])
        self.assertEqual(normalized['render']['samples'], 8)
        self.assertAlmostEqual(math.hypot(*normalized['views'][0]['camera']['rotationQuaternionWXYZ']), 1)
        self.assertEqual(validate_review(normalized), normalized)
        expression = ('import sys; sys.path.insert(0, ' + repr(str(ROOT / 'skills/refas/scripts')) + '); '
                      'from production.review import validate_review; '
                      'from production.reference_space import mesh_topology_sha256; '
                      'assert "bpy" not in sys.modules and "PIL" not in sys.modules')
        completed = subprocess.run([sys.executable, '-B', '-c', expression], capture_output=True, text=True)
        self.assertEqual(completed.returncode, 0, completed.stderr)

    def test_orthographic_vertical_span_has_no_perspective_fields(self):
        spec = specification(projection='orthographic')
        row = validate_review(spec)['views'][0]
        self.assertEqual(row['camera']['orthoScale'], 4)
        spec['views'][0]['camera']['sensorFit'] = 'AUTO'
        with self.assertRaisesRegex(ValueError, 'camera'):
            validate_review(spec)

    def test_overlapping_regions_preserve_source_sheet_origin(self):
        spec = specification()
        view = spec['views'][0]
        view['regions'] += [
            {'id': 'front', 'role': 'target', 'rectPixels': [900, 200, 1400, 700]},
            {'id': 'joint', 'role': 'protected', 'rectPixels': [1000, 300, 1200, 500]}]
        view['grid'] = {'divisions': [10, 8], 'showSourcePixels': True}
        normalized = validate_review(spec)['views'][0]
        self.assertEqual(normalized['regions'][0]['rectPixels'], [37, 51, 1638, 1054])
        self.assertEqual(len(normalized['regions']), 3)
        self.assertEqual(normalized['grid']['divisions'], [10, 8])

    def test_whole_frame_bounds_and_coordinate_claims(self):
        for mutate in (
            lambda s: s['views'][0]['frame'].update(imageSize=[1600, 1003]),
            lambda s: s['views'][0]['regions'][0].update(rectPixels=[0, 0, 1601, 1003]),
            lambda s: s['views'][0]['source'].update(framePixels=[37, 51, 99999, 1054]),
            lambda s: s['views'][0]['regions'][0].update(role='target'),
            lambda s: s['views'][0].update(referenceResemblance='pass'),
            lambda s: s['views'][0]['source'].update(canonicalImageSize=[8001, 8000]),
        ):
            spec = specification()
            mutate(spec)
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                validate_review(spec)

    def test_nonfinite_optical_inputs_and_conflicting_fields(self):
        mutations = (
            lambda c: c.update(position=[0, float('inf'), 1]),
            lambda c: c.update(rotationQuaternionWXYZ=[0, 0, 0, 0]),
            lambda c: c.update(lensMm=float('nan')),
            lambda c: c.update(sensorFit='AUTO'),
            lambda c: c.update(clip=[1, 1]),
            lambda c: c.update(shift=[True, 0]),
            lambda c: c.update(orthoScale=1),
        )
        for mutate in mutations:
            spec = specification()
            mutate(spec['views'][0]['camera'])
            with self.subTest(camera=spec['views'][0]['camera']), self.assertRaises(ValueError):
                validate_review(spec)

    def test_subject_pose_and_diagnostic_view(self):
        spec = specification()
        view = spec['views'][0]
        view['subject'] = {'objects': ['Housing', 'Lens']}
        view['pose'] = {'frame': 12, 'subframe': .25}
        normalized = validate_review(spec)
        self.assertEqual(normalized['views'][0]['subject']['objects'], ['Housing', 'Lens'])
        view['subject']['collection'] = 'All'
        with self.assertRaises(ValueError):
            validate_review(spec)
        diagnostic = specification(size=(800, 600), offset=(0, 0))
        view = diagnostic['views'][0]
        view['purpose'] = 'diagnostic'
        del view['source']
        self.assertNotIn('source', validate_review(diagnostic)['views'][0])
        view['landmarks'] = []
        with self.assertRaises(ValueError):
            validate_review(diagnostic)

    def test_optional_bindings_and_measurement_identity(self):
        spec = specification()
        view = spec['views'][0]
        view['landmarks'] = [landmark('a', [200, 200]), landmark('b', [400, 200]),
                             landmark('c', [200, 400], 'surface')]
        view['measurements'] = [
            {'id': 'length', 'kind': 'distance2d', 'points': ['a', 'b']},
            {'id': 'ratio', 'kind': 'ratio2d', 'numerator': ['a', 'b'], 'denominator': ['a', 'c']},
            {'id': 'angle', 'kind': 'angle2d', 'directions': [['a', 'b'], ['a', 'c']]},
            {'id': 'station', 'kind': 'mask-span', 'axis': 'x', 'at': 300}]
        normalized = validate_review(spec)['views'][0]
        self.assertEqual(normalized['measurements'][-1]['region'], 'whole')
        for invalid in (['a', 'missing'], ['a', 'a'], ['a', {}]):
            view['measurements'][0]['points'] = invalid
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                validate_review(spec)

    def test_surface_binding_does_not_accept_a_datum_or_unbound_index(self):
        for native in ({'kind': 'object-point', 'object': 'Marker'},
                       {'kind': 'vertex-group', 'object': 'Housing', 'group': 'corner'},
                       {'kind': 'vertex-index', 'object': 'Housing', 'index': 8}):
            spec = specification()
            item = landmark('corner', [200, 200], 'surface')
            item['native'] = native
            spec['views'][0]['landmarks'] = [item]
            with self.subTest(native=native), self.assertRaises(ValueError):
                validate_review(spec)

    def test_source_occlusion_cannot_carry_fabricated_measured_coordinates(self):
        spec = specification()
        item = landmark('hidden', [200, 200])
        item['source']['observation'] = 'occluded'
        spec['views'][0]['landmarks'] = [item]
        with self.assertRaisesRegex(ValueError, 'occluded'):
            validate_review(spec)
        del item['source']['pixel']
        self.assertEqual(validate_review(spec)['views'][0]['landmarks'][0]['source']['observation'], 'occluded')

    def test_mask_path_and_label_contract(self):
        spec = specification()
        view = spec['views'][0]
        view['silhouette'] = {'kind': 'mask', 'path': 'annotations/source.png', 'sha256': 'c' * 64}
        self.assertEqual(validate_review(spec)['views'][0]['silhouette']['encoding'], MASK_ENCODING)
        for invalid in ('../source.png', '/tmp/source.png', 'C:/source.png', 'a\\source.png', 'a//source.png'):
            view['silhouette']['path'] = invalid
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                validate_review(spec)
        view['silhouette']['path'] = 'source.png'
        view['silhouette']['encoding'] = 'automatic'
        with self.assertRaises(ValueError):
            validate_review(spec)

    def test_polygon_holes_unknown_and_feature_overlays(self):
        spec = specification()
        view = spec['views'][0]
        outer = [[100, 100], [600, 100], [600, 600], [100, 600]]
        hole = [[200, 200], [300, 200], [300, 300], [200, 300]]
        view['silhouette'] = {'kind': 'polygons', 'foreground': [outer], 'holes': [hole],
                              'unknown': [], 'outside': 'unknown'}
        view['features'] = [{'id': 'gap', 'kind': 'through-gap', 'polygon': hole},
                            {'id': 'crease', 'kind': 'crease', 'polyline': [[100, 100], [600, 600]],
                             'editHint': 'Revise the shared shoulder controls.'}]
        normalized = validate_review(spec)['views'][0]
        self.assertEqual(normalized['silhouette']['holes'], [hole])
        self.assertEqual(len(normalized['features']), 2)
        view['features'][0]['polygon'] = [[100, 100], [200, 200], [300, 300]]
        with self.assertRaises(ValueError):
            validate_review(spec)

    def test_annotation_does_not_change_raw_capture_key(self):
        spec = validate_review(specification())
        view = spec['views'][0]
        before = capture_spec_sha256(spec, view)
        view['landmarks'] = [landmark('axle', [300, 500])]
        view['source']['cameraEvidence'] = 'Manual interpretation updated.'
        self.assertEqual(before, capture_spec_sha256(spec, view))
        view['camera']['shift'][0] += .1
        self.assertNotEqual(before, capture_spec_sha256(spec, view))

    def test_material_and_render_limits_are_explicit(self):
        for render in ({'samples': True}, {'samples': 0}, {'maxPixels': 1048577},
                       {'maxLongEdge': 4096}, {'seed': -1}, {'materialMode': 'automatic'}):
            spec = specification()
            spec['render'] = render
            with self.subTest(render=render), self.assertRaises(ValueError):
                validate_review(spec)
        spec = specification()
        spec['transparent'] = False
        with self.assertRaisesRegex(ValueError, 'transparent'):
            validate_review(spec)


class CaptureSamplingTests(unittest.TestCase):
    def normalized(self, size=(1601, 1003), offset=(37, 51)):
        spec = validate_review(specification(size, offset))
        return spec['views'][0], spec['render']

    def test_noninteger_downsampling_keeps_film_aspect_and_full_source_origin(self):
        view, settings = self.normalized()
        plan = capture_plan(view, settings)
        width, height = plan['fullImageSize']
        ax, ay = plan['pixelAspect']
        self.assertAlmostEqual(width * ax / (height * ay), 1601 / 1003, places=14)
        self.assertLessEqual(width * height, 1048576)
        self.assertEqual(plan['sourcePixels'], [37, 51, 1638, 1054])
        self.assertEqual(raster_to_source([0, 0], plan), [37, 51])
        self.assertEqual(raster_to_source([width, height], plan), [1638, 1054])
        for point in ([37, 51], [100.5, 300.5], [1638, 1054], [0, 0]):
            observed = raster_to_source(source_to_raster(point, plan), plan)
            for a, b in zip(observed, point):
                self.assertAlmostEqual(a, b, places=11)

    def test_roi_integer_rounding_padding_and_crop_coordinate_mapping(self):
        view, settings = self.normalized()
        region = {'id': 'detail', 'rectPixels': [501, 207, 700, 408],
                  'detail': {'mode': 'rerender', 'samplingScale': 2, 'paddingPixels': 16}}
        plan = capture_plan(view, settings, region)
        width, height = plan['fullImageSize']
        expected = [math.floor((485 - 37) * width / 1601), math.floor((191 - 51) * height / 1003),
                    math.ceil((716 - 37) * width / 1601), math.ceil((424 - 51) * height / 1003)]
        self.assertEqual(plan['renderPixels'], expected)
        l, t, r, b = expected
        self.assertEqual(plan['imageSize'], [r - l, b - t])
        self.assertEqual(plan['samplingScale'], 2)
        actual_min = raster_to_source([0, 0], plan)
        self.assertLessEqual(actual_min[0], 485)
        self.assertLessEqual(actual_min[1], 191)
        self.assertEqual(plan['requestedSourcePixels'], region['rectPixels'])
        # Independent emulation of Blender RNA float32 storage.  Both integer
        # truncation and nearest rounding retain the requested crop boundary.
        border = [struct.unpack('<f', struct.pack('<f', v))[0] for v in plan['border']]
        desired = [l, height - b, r, height - t]
        for fraction, total, pixel in zip(border, [width, height, width, height], desired):
            self.assertEqual(int(fraction * total), pixel)
            self.assertEqual(math.floor(fraction * total + .5), pixel)

    def test_roi_detail_budget_is_not_silently_downscaled(self):
        view, settings = self.normalized(size=(1600, 1000), offset=(0, 0))
        region = {'rectPixels': [0, 0, 1500, 900], 'detail': {'mode': 'rerender', 'samplingScale': 4}}
        with self.assertRaisesRegex(ValueError, 'one megapixel'):
            capture_plan(view, settings, region)
        region['rectPixels'] = [500, 400, 600, 500]
        settings['maxLongEdge'] = 2048
        settings['maxPixels'] = 1048576
        # A tall/narrow frame can have a 2048-pixel long edge within 1 MP.
        view, _ = self.normalized(size=(4000, 1000), offset=(0, 0))
        with self.assertRaisesRegex(ValueError, 'virtual'):
            capture_plan(view, settings, region)

    def test_magnification_does_not_invent_sampling(self):
        spec = specification()
        spec['views'][0]['regions'].append({'id': 'detail', 'role': 'target', 'rectPixels': [200, 200, 400, 400],
                                            'detail': {'mode': 'magnify', 'samplingScale': 4}})
        with self.assertRaisesRegex(ValueError, 'existing sampling'):
            validate_review(spec)


class NativeBindingFingerprintTests(unittest.TestCase):
    def mesh(self):
        return SimpleNamespace(vertices=[SimpleNamespace(co=[0, 0, 0]) for _ in range(4)],
                               edges=[SimpleNamespace(vertices=row) for row in [(0, 1), (1, 2), (2, 3), (3, 0)]],
                               polygons=[SimpleNamespace(vertices=(0, 1, 2, 3))])

    def test_fingerprint_ignores_shape_and_binds_connectivity_order(self):
        mesh = self.mesh()
        expected_json = b'{"edges":[[0,1],[1,2],[2,3],[3,0]],"polygons":[[0,1,2,3]],"vertexCount":4}'
        before = mesh_topology_sha256(mesh)
        self.assertEqual(before, hashlib.sha256(expected_json).hexdigest())
        mesh.vertices[1].co = [12, -5, 6]
        self.assertEqual(before, mesh_topology_sha256(mesh))
        mesh.polygons[0].vertices = (0, 3, 2, 1)
        self.assertNotEqual(before, mesh_topology_sha256(mesh))

    def test_invalid_connectivity_cannot_form_a_binding(self):
        mesh = self.mesh()
        mesh.edges[0].vertices = (-1, 8)
        with self.assertRaises(ValueError):
            mesh_topology_sha256(mesh)


BLENDER = os.environ.get('BLENDER_EXE') or shutil.which('blender')


@unittest.skipUnless(os.environ.get('REFAS_BLENDER_TESTS') == '1' and BLENDER, 'Blender opt-in')
class NativeCameraSnapshotTests(unittest.TestCase):
    def test_snapshot_retains_source_projection_and_sampling_aspect(self):
        # This verifies the helper's author-facing snapshot operation.  Worker
        # render/visibility/output tests exercise the full production operation.
        folder = ROOT / 'skills/refas/scripts/production'
        script = '''
import sys, math
sys.path.insert(0, FOLDER)
import bpy
from mathutils import Quaternion
from reference_space import snapshot_review_camera, setup_review_camera, project_to_image
from review import capture_plan
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
source = bpy.data.objects.new('Source camera', bpy.data.cameras.new('Source camera'))
copy = bpy.data.objects.new('Review camera', bpy.data.cameras.new('Review camera'))
scene.collection.objects.link(source)
scene.collection.objects.link(copy)
source.location = (1, -2, 5)
source.rotation_mode = 'QUATERNION'
source.rotation_quaternion = Quaternion((.98, .05, .08, .15)).normalized()
source.data.shift_x, source.data.shift_y = .13, -.07
source.data.lens, source.data.sensor_width, source.data.sensor_height = 53, 36, 24
source.data.ortho_scale = 4
points = [(0, 0, 0), (1, .5, 0), (-.5, 1, -1)]
for dimensions in ((1601, 1003), (1003, 1601)):
    for kind in ('PERSP', 'ORTHO'):
        for fit in ('AUTO', 'HORIZONTAL', 'VERTICAL'):
            scene.render.resolution_x, scene.render.resolution_y = dimensions
            scene.render.resolution_percentage = 100
            scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1
            scene.render.use_border = scene.render.use_crop_to_border = False
            source.data.type, source.data.sensor_fit = kind, fit
            scene.view_layers[0].update()
            before = [project_to_image(source, p, image_size=dimensions, scene=scene) for p in points]
            snapshot = snapshot_review_camera(source, image_size=dimensions, scene=scene)
            view = {'frame': {'imageSize': list(dimensions)}, 'camera': snapshot}
            plan = capture_plan(view, {'maxLongEdge': 1024, 'maxPixels': 1048576})
            canonical = dict(plan, fullImageSize=list(dimensions), imageSize=list(dimensions), pixelAspect=[1,1], border=None)
            meta = setup_review_camera(copy, view, canonical, scene)
            after = [project_to_image(copy, p, image_size=dimensions, scene=scene) for p in points]
            assert max(abs(a-b) for old,new in zip(before,after) for a,b in zip(old,new)) < .002, (kind,fit,dimensions,before,after)
            reduced = setup_review_camera(copy, view, plan, scene)
            assert max(abs(a-b) for x,y in zip(meta['projectionMatrix'],reduced['projectionMatrix']) for a,b in zip(x,y)) < 2e-5
print('REVIEW_CAMERA_SNAPSHOT_OK')
'''.replace('FOLDER', repr(str(folder)))
        with tempfile.TemporaryDirectory(prefix='refas-review-camera-') as directory:
            path = Path(directory) / 'check.py'
            path.write_text(script, encoding='utf-8')
            result = subprocess.run([BLENDER, '--background', '--factory-startup', '--python-exit-code', '1',
                                     '--python', str(path)], capture_output=True, text=True, timeout=90)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn('REVIEW_CAMERA_SNAPSHOT_OK', result.stdout)


if __name__ == '__main__':
    unittest.main()
