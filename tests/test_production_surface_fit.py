"""Bounded fitting of evaluated surface hits and orthographic outlines."""
import importlib.util
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


SKILL = Path(__file__).resolve().parents[1] / 'skills/refas'
BLENDER = os.environ.get('BLENDER_EXE') or shutil.which('blender')
SPEC = importlib.util.spec_from_file_location('local_edit', SKILL / 'scripts/production/local_edit.py')
LOCAL_EDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(LOCAL_EDIT)


class SurfaceFitKernelTests(unittest.TestCase):
    def test_coupled_columns_use_squared_damping_and_signed_residual(self):
        step = LOCAL_EDIT._fit_step([(1., 2., 0.), (0., 1., -1.)], [1.25, 0., 2.5], .5)
        self.assertAlmostEqual(step[0], 1., places=12)
        self.assertAlmostEqual(step[1], -2., places=12)

    def test_underdetermined_duplicate_and_unobserved_controls(self):
        step = LOCAL_EDIT._fit_step([(1.,), (-2.,), (1.,), (0.,)], [6.25], .5)
        self.assertEqual(len(step), 4)
        for actual, expected in zip(step, (1., -2., 1., 0.)):
            self.assertAlmostEqual(actual, expected, places=12)

    def test_first_hit_resolves_a_ray_just_outside_the_nearer_edge(self):
        points = [(x*r, y*r, z) for r, z in ((1., .5), (2., 0.))
                  for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        triangles = [(0, 1, 2), (0, 2, 3), (4, 5, 6), (4, 6, 7)]
        for x, expected in ((1. + 1e-8, 1.), (.99, .5)):
            actual = LOCAL_EDIT._first_distance(points, triangles, (x, .1, 1.), (0., 0., -1.))
            self.assertAlmostEqual(actual, expected, places=12)

    def test_oblique_profile_retains_a_tip_on_the_sampling_plane(self):
        points = [(-2, -2, 0), (-1, -2, 0), (-1, -2, 1), (-2, 3, -1), (2, 1, -1)]
        direction = LOCAL_EDIT._unit((1, 2, 0), 'direction')
        normal = LOCAL_EDIT._cross(direction, (0, 0, 1))
        actual = LOCAL_EDIT._outer_distance(points, [(0, 1), (1, 2), (2, 0), (3, 4)],
                                            (-3, -4, 0), direction, normal)
        self.assertAlmostEqual(actual, math.sqrt(5), places=12)

    def test_grazing_foreground_cannot_select_a_rear_surface(self):
        points = [(0, -1, .5), (0, 1, .5), (0, 1, .8), (0, -1, .8),
                  (-2, -2, 0), (2, -2, 0), (2, 2, 0), (-2, 2, 0)]
        triangles = [(0, 1, 2), (0, 2, 3), (4, 5, 6), (4, 6, 7)]
        with self.assertRaisesRegex(ValueError, 'grazing'):
            LOCAL_EDIT._first_distance(points, triangles, (0, .1, 1), (0, 0, -1))
        hit = LOCAL_EDIT._first_distance(points, triangles, (0, .1, .4), (0, 0, -1))
        self.assertAlmostEqual(hit, .4)

    def test_oblique_ray_at_projected_corner(self):
        axis = LOCAL_EDIT._unit((0, 1, 3), 'direction')
        actual = LOCAL_EDIT._first_distance([(0, 0, 0), (0, 1, 0), (1, 0, 0)],
                                            [(0, 1, 2)], (0, -1, -3), axis)
        self.assertAlmostEqual(actual, math.sqrt(10), places=12)

    def test_oblique_edge_midpoint_precedes_rear_face(self):
        points = [(-1, 1, 0), (1, -1, 0), (-1, -1, 0),
                  (-2, -2, 1), (-2, 2, 1), (2, 2, 1), (2, -2, 1)]
        triangles = [(0, 1, 2), (3, 4, 5), (3, 5, 6)]
        axis = LOCAL_EDIT._unit((0, 4, 5), 'direction')
        for offset, expected in ((0., 1.), (-1e-8, 1.), (1e-8, 1.2)):
            hit = LOCAL_EDIT._first_distance(points, triangles, (offset, -4, -5), axis)
            self.assertAlmostEqual(hit, math.sqrt(41)*expected, places=12)

    def test_subnormal_axis_preserves_unit_length(self):
        axis = LOCAL_EDIT._unit((5e-324, 5e-324, 0.), 'axis')
        self.assertAlmostEqual(math.hypot(*axis), 1., places=12)
        self.assertEqual(axis[0], axis[1])


SETUP = '''
import bpy, math, os
from mathutils import Vector
from local_edit import fit_surface
bpy.ops.wm.read_factory_settings(use_empty=True)

def mesh(vertices, faces):
    data = bpy.data.meshes.new('Cage')
    data.from_pydata(vertices, [], faces)
    data.update()
    obj = bpy.data.objects.new('Patch', data)
    bpy.context.collection.objects.link(obj)
    return obj

def grid():
    obj = mesh([(.04*x, .04*y, 0) for y in range(-4, 5) for x in range(-4, 5)],
               [(i, i+1, i+10, i+9) for i in range(72) if i%9 != 8])
    sub = obj.modifiers.new('Limit surface', 'SUBSURF')
    sub.levels = sub.render_levels = 2
    sub.show_on_cage = True
    obj.data.edges[3].use_seam = True
    obj.vertex_groups.new(name='Detail').add([40], .75, 'REPLACE')
    other = bpy.data.objects.new('Active', None)
    bpy.context.collection.objects.link(other)
    other.select_set(True)
    bpy.context.view_layer.objects.active = other
    bpy.context.view_layer.update()
    return obj

def coordinates(obj):
    return [tuple(v.co) for v in obj.data.vertices]

def metadata(obj):
    bpy.context.view_layer.update()
    return (obj.data.as_pointer(), tuple(tuple(r) for r in obj.matrix_world),
            [(v.select, v.hide, [(g.group, g.weight) for g in v.groups]) for v in obj.data.vertices],
            [(tuple(e.vertices), e.use_seam) for e in obj.data.edges],
            [tuple(p.vertices) for p in obj.data.polygons],
            [(m.as_pointer(), m.show_viewport, m.show_render, m.show_on_cage) for m in obj.modifiers],
            obj.modifiers.active, bpy.context.mode, bpy.context.view_layer.objects.active,
            sorted(o.name for o in bpy.context.selected_objects))

def distance(obj, sample):
    bpy.context.view_layer.update()
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    inverse = evaluated.matrix_world.inverted()
    origin = Vector(sample['origin'])
    hit, point, _, _ = evaluated.ray_cast(inverse @ origin, inverse.to_3x3() @ Vector(sample['direction']))
    assert hit, sample
    return (evaluated.matrix_world @ point - origin).length

controls = {40 + 9*y + x: (0, 0, 1) for y in (-1, 0, 1) for x in (-1, 0, 1)}
peak = dict(name='Peak', origin=(0, 0, .1), direction=(0, 0, -1), target=.09, tolerance=.00005)
neighbors = [dict(peak, name=str(i), origin=(x*.04, y*.04, .1), target=None, tolerance=.0015)
             for i, (x, y) in enumerate(((1, 0), (-1, 0), (0, 1), (0, -1)))]
options = dict(controls=controls, samples=[peak, *neighbors], max_displacement=.04, probe=.0005)

def reject(obj, **changes):
    before = coordinates(obj), metadata(obj)
    try:
        fit_surface(obj, **{**options, **changes})
    except ValueError:
        assert before == (coordinates(obj), metadata(obj)), changes
    else:
        raise AssertionError(changes)
'''


@unittest.skipUnless(os.environ.get('REFAS_BLENDER_TESTS') == '1' and BLENDER, 'native Blender opt-in')
class ProductionSurfaceFitTests(unittest.TestCase):
    def probe(self, code):
        with tempfile.TemporaryDirectory(prefix='refas-surface-fit-') as work:
            root = Path(work)
            skill = shutil.copytree(SKILL, root / 'copied-refas', ignore=shutil.ignore_patterns('__pycache__'))
            script = root / 'run.py'
            script.write_text('import sys\nsys.path.insert(0, ' + repr(str(skill / 'scripts/production'))
                              + ')\n' + SETUP + code)
            run = subprocess.run([BLENDER, '-b', '--factory-startup', '-t', '2', '--python-exit-code', '1',
                                  '--python', str(script)], cwd=root, capture_output=True, text=True,
                                 env={**os.environ, 'PYTHONPATH': ''}, timeout=120)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_evaluated_peak_and_protected_neighbors_survive_reopen_and_noop(self):
        self.probe('''
obj = grid()
original, context = coordinates(obj), metadata(obj)
report = fit_surface(obj, **options)
after = coordinates(obj)
assert metadata(obj) == context and 0 < report['iterations'] <= 4
assert all(p == q if i not in controls else p[:2] == q[:2] for i, (p, q) in enumerate(zip(original, after)))
movement = max(math.dist(p, q) for p, q in zip(original, after))
assert .02 < movement <= .04 and abs(report['maxDisplacement'] - movement) < 1e-7
observations = {o['name']: o for o in report['observations']}
assert len(observations) == len(options['samples'])
path = os.path.abspath('fitted.blend')
bpy.ops.wm.save_as_mainfile(filepath=path)
bpy.ops.wm.open_mainfile(filepath=path)
obj = bpy.data.objects['Patch']
assert coordinates(obj) == after and obj.modifiers[0].levels == 2
for sample in options['samples']:
    actual = distance(obj, sample)
    row = observations[sample['name']]
    assert abs(row['before'] - .1) < 1e-6 and abs(row['actual'] - actual) < 1e-6, row
    assert row['tolerance'] == sample['tolerance']
    assert row['protected'] == (sample['target'] is None)
    assert abs(row['target'] - (sample['target'] or .1)) < 1e-6, row
    assert abs(actual - row['target']) <= sample['tolerance'], row
before = metadata(obj)
again = fit_surface(obj, **options)
assert again['maxDisplacement'] == 0 and again['iterations'] == 0
assert coordinates(obj) == after and metadata(obj) == before
''')

    def test_rotated_nonuniform_scale_and_solidify_use_first_world_hit(self):
        self.probe('''
obj = grid()
obj.location, obj.rotation_euler, obj.scale = (.2, -.3, .1), (.4, -.2, .3), (1.3, .7, 2.)
solid = obj.modifiers.new('Skin', 'SOLIDIFY')
solid.thickness, solid.offset = .004, 0
obj.modifiers.active = obj.modifiers[0]
before = metadata(obj)
axis = obj.matrix_world.to_3x3().col[2].normalized()
ray = dict(peak, origin=obj.location + .1*axis, direction=-axis)
assert abs(distance(obj, ray) - .096) < 1e-6
report = fit_surface(obj, controls={40: 3*axis}, samples=[ray], probe=.0005, max_displacement=.02)
assert metadata(obj) == before
delta = obj.matrix_world.to_3x3() @ obj.data.vertices[40].co
assert delta.cross(axis).length < 1e-6 and abs(delta.length - report['maxDisplacement']) < 1e-6
assert abs(distance(obj, ray) - ray['target']) <= ray['tolerance']
assert abs(report['observations'][0]['before'] - .096) < 1e-6
''')

    def test_orthographic_scans_interpolate_two_outlines_at_one_station(self):
        self.probe('''
ring = [(-.08, 0), (0, -.06), (.08, 0), (0, .06)]
obj = mesh([(x, y, z) for z in (-.04, .04) for x, y in ring],
           [(3, 2, 1, 0), (4, 5, 6, 7)] + [(i, (i+1)%4, (i+1)%4+4, i+4) for i in range(4)])
# Both ordinary rays miss. The scans cross the two projected edges 5/8 up the side.
x, y = (1, 0, 0), (0, 1, 0)
width = dict(peak, name='Width', origin=(-.3, -.3, .01), direction=x, view=y, target=.215)
depth = dict(width, name='Depth', direction=y, view=x, target=.24375)
report = fit_surface(obj, controls={4: x, 5: y}, samples=[width, depth], max_displacement=.015, probe=.0005)
points = coordinates(obj)
rows = {o['name']: o for o in report['observations']}
for i, sample in enumerate((width, depth)):
    actual = .3 + (3*points[i][i] + 5*points[i+4][i])/8
    row = rows[sample['name']]
    assert abs(row['before'] - (.22, .24)[i]) < 1e-6 and abs(row['actual'] - actual) < 1e-6
    assert abs(actual - sample['target']) <= sample['tolerance'], row
''')

    def test_infeasible_targets_invalid_inputs_and_geometry_restore_the_cage(self):
        self.probe('''
obj = grid()
reject(obj, max_displacement=.005)
reject(obj, controls={40: (0, 0, 1)})
reject(obj, samples=[peak, dict(peak, name='Conflict', target=.11)])
reject(obj, controls={40: (0, 0, 0)})
reject(obj, controls={81: (0, 0, 1)})
reject(obj, probe=0)
for change in (dict(target=None), dict(target=float('nan')), dict(tolerance=0), dict(view=(0, 0, 1)),
               dict(origin=(1, 0, .1)), dict(origin=(0, 0, -.1), direction=(0, 0, 1))):
    reject(obj, samples=[dict(peak, **change)])
obj.modifiers[0].show_render = False
reject(obj)
obj.modifiers.clear()
obj.data.vertices[0].co = obj.data.vertices[1].co
obj.data.update()
reject(obj)
''')
