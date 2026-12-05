"""Execute installed guide examples as independent native Blender runs."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest


SKILL = Path(__file__).resolve().parents[1] / 'skills/refas'
BLENDER = os.environ.get('BLENDER_EXE') or shutil.which('blender')


def blocks(skill, heading):
    guide = (skill / 'references/production-assemblies.md').read_text()
    section = guide.split('## ' + heading + '\n', 1)[1].split('\n## ', 1)[0]
    return re.findall(r'```python\n(.*?)\n```', section, re.S)


NATIVE_CHECKS = '''
import bpy, bmesh, math
from mathutils import Matrix, Vector

def points(obj):
    to_datum = bpy.data.objects['Joint datum'].matrix_world.inverted() @ obj.matrix_world
    return [tuple(to_datum @ v.co) for v in obj.data.vertices]

def group_ids(obj, name):
    index = obj.vertex_groups[name].index
    return {v.index for v in obj.data.vertices
            if any(g.group == index and g.weight > 0 for g in v.groups)}

def attributes(obj):
    return (obj.as_pointer(), obj.data.as_pointer(),
            [tuple(p.vertices) for p in obj.data.polygons],
            [(g.name, [(v.index, w.weight) for v in obj.data.vertices
                       for w in v.groups if w.group == g.index]) for g in obj.vertex_groups],
            [tuple(item.uv) for item in obj.data.uv_layers[0].data],
            [item.value for item in obj.data.attributes['Author field'].data],
            [m.as_pointer() for m in obj.data.materials],
            [(m.as_pointer(), m.name, m.type) for m in obj.modifiers])

def ray(obj, origin, direction):
    frame = bpy.data.objects['Joint datum'].matrix_world
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    inverse = evaluated.matrix_world.inverted()
    hit, p, normal, _ = evaluated.ray_cast(inverse @ frame @ Vector(origin),
        (inverse.to_3x3() @ frame.to_3x3() @ Vector(direction)).normalized())
    return hit, frame.inverted() @ evaluated.matrix_world @ p, normal

def near(a, b, tolerance=3e-6):
    assert (Vector(a)-Vector(b)).length < tolerance, (tuple(a), tuple(b))

def relationships(width, gap, center, outer=.55, receiver_width=.18):
    fork, hub, receiver, support, bore, pin = [bpy.data.objects['Datum '+name]
        for name in ('fork', 'hub', 'receiver', 'support', 'bore', 'pin')]
    center = Vector(center)
    bpy.context.view_layer.update()
    datum = bpy.data.objects['Joint datum']
    for obj in (fork, hub, receiver, support, bore, pin):
        assert obj.parent == datum and obj.matrix_parent_inverse == Matrix.Identity(4)
    for obj in (hub, pin):
        near(obj.location, center)
    near(bore.location, center+Vector((0, receiver_width/2, 0)))
    assert bore.get('refas_role') == 'construction' and bore.hide_render
    assert bore.name in bpy.context.view_layer.objects
    for host in (fork, hub, receiver):
        assert host.modifiers['Shared through bore'].object == bore
        assert not ray(host, center+Vector((0, -2, 0)), (0, 1, 0))[0]
        # Real remaining material beside the opening, not an absent host.
        assert ray(host, center+Vector((.14, -2, 0)), (0, 1, 0))[0]
    for host in (fork, hub, receiver, support, pin):
        evaluated = host.evaluated_get(bpy.context.evaluated_depsgraph_get())
        mesh = evaluated.to_mesh()
        bm = bmesh.new()
        try:
            bm.from_mesh(mesh)
            assert all(edge.is_manifold for edge in bm.edges), host.name
            assert bm.calc_volume(signed=True) > 0, host.name
        finally:
            bm.free()
            evaluated.to_mesh_clear()
    # The fork has a receiving mouth and bridge, not a solid block behind a mark.
    hit, point, _ = ray(fork, (1.5, 0, 0), (-1, 0, 0))
    assert hit and abs(point.x+.44) < 3e-6
    assert min(p[0] for p in points(hub)) > -.44+.02, 'hub reaches the fork bridge'
    for side in (-1, 1):
        sample = center+Vector((.14, 0, 0))
        hit, receiving, _ = ray(fork, sample, (0, side, 0))
        assert hit and abs(receiving.y-side*(width/2+gap)) < 3e-6
        hit, contact, _ = ray(hub, sample+Vector((0, side*2, 0)), (0, -side, 0))
        assert hit and abs(contact.y-side*width/2) < 3e-6
        assert abs(abs(receiving.y-contact.y)-gap) < 3e-6
        # Bearing walls exist on each fork arm, concentric with the hub bore.
        y = side*(outer+width/2+gap)/2
        hit, wall, _ = ray(fork, (center.x, y, center.z), (1, 0, 0))
        assert hit and abs(wall.x-center.x-.10) < 3e-6
    hit, wall, _ = ray(hub, center, (1, 0, 0))
    assert hit and abs(wall.x-center.x-.10) < 3e-6
    hit, shaft, _ = ray(pin, center+Vector((.2, 0, 0)), (-1, 0, 0))
    assert hit and abs(shaft.x-center.x-.083) < 3e-6
    assert abs(wall.x-shaft.x-.017) < 3e-6
    # An actual pin shoulder meets the outer cheek, without a floating head.
    sample = center+Vector((.13, 0, 0))
    hit, shoulder, _ = ray(pin, sample, (0, -1, 0))
    assert hit and abs(shoulder.y+outer) < 3e-6
    hit, outside, _ = ray(fork, sample+Vector((0, -2, 0)), (0, 1, 0))
    assert hit
    near(shoulder, outside)
    ys = [p[1] for p in points(pin)]
    assert abs(min(ys)+outer+.055) < 3e-6
    assert abs(max(ys)-outer-receiver_width-.035) < 3e-6
    # The additional receiver is drilled too, and its own outer faces remain.
    hit, wall, _ = ray(receiver, center+Vector((0, outer+receiver_width/2, 0)), (1, 0, 0))
    assert hit and abs(wall.x-center.x-.10) < 3e-6
    sample = center+Vector((.14, 0, 0))
    for sign, expected in ((1, outer), (-1, outer+receiver_width)):
        hit, face, _ = ray(receiver, sample+Vector((0, -sign*2, 0)), (0, sign, 0))
        assert hit and abs(face.y-expected) < 3e-6
    hit, outside, _ = ray(fork, sample+Vector((0, 2, 0)), (0, -1, 0))
    assert hit and abs(outside.y-outer) < 3e-6
    bore_ys = [p[1] for p in points(bore)]
    assert abs(min(bore_ys)+outer+.1) < 3e-6
    assert abs(max(bore_ys)-outer-receiver_width-.1) < 3e-6
    # The support has actual upper contact, while its foundation is separate.
    for fraction in (.3, .5, .7):
        y = outer+receiver_width*fraction
        hit, receiving, _ = ray(receiver, (0, y, -.6), (0, 0, 1))
        assert hit and abs(receiving.z+.27) < 3e-6
        hit, upper, _ = ray(support, (0, y, .1), (0, 0, -1))
        assert hit
        near(upper, receiving)
    hit, base, _ = ray(support, (0, .64, -1.2), (0, 0, 1))
    assert hit and abs(base.z+.90) < 3e-6
'''


@unittest.skipUnless(os.environ.get('REFAS_BLENDER_TESTS') == '1' and BLENDER,
                     'Set REFAS_BLENDER_TESTS=1 with Blender for installed mating recipes')
class ProductionMatingPartsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='refas-mating-recipe-')
        cls.root = Path(cls.temp.name)
        cls.skill = cls.root / 'copied-refas'
        shutil.copytree(SKILL, cls.skill, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def run_blender(self, name, code):
        script = self.root / (name+'.py')
        script.write_text('import sys\nsys.path.insert(0, '
                          + repr(str(self.skill / 'scripts/production')) + ')\n' + code)
        result = subprocess.run([BLENDER, '-b', '--factory-startup', '--threads', '1',
                                 '--python-exit-code', '1', '--python', str(script)],
                                cwd=self.root, capture_output=True, text=True, timeout=90,
                                env={**os.environ, 'PYTHONPATH': '', 'PYTHONDONTWRITEBYTECODE': '1'})
        self.assertEqual(result.returncode, 0, result.stdout[-7000:]+result.stderr[-7000:])

    def test_saved_recipe_couples_boundary_gap_axis_and_retains_ordinary_exterior_edits(self):
        create, edit = blocks(self.skill, 'Construct mating parts from one datum')
        native = self.root / 'authored.blend'
        self.run_blender('create-hinge', 'import bpy\n'
            'bpy.ops.wm.read_factory_settings(use_empty=True)\n'
            + 'exec('+repr(create)+', {})\n' + NATIVE_CHECKS + '''
for name in ('Datum fork', 'Datum hub', 'Datum receiver', 'Datum support', 'Datum pin', 'Datum bore'):
    obj = bpy.data.objects[name]
    obj.data.materials.append(bpy.data.materials.new(name+' paint'))
    uv = obj.data.uv_layers.new(name='Paint UV')
    for i, item in enumerate(uv.data):
        item.uv = (i/100, .27)
    field = obj.data.attributes.new('Author field', 'FLOAT', 'POINT')
    for i, item in enumerate(field.data):
        item.value = i+.25
bpy.ops.mesh.primitive_cube_add(size=.15, location=(2, .8, 0))
bpy.context.object.name = 'Protected neighbor'
relationships(.46, .024, (0, 0, 0))
''' + 'bpy.ops.wm.save_as_mainfile(filepath='+repr(str(native))+')\n')

        cases = [
            ('combined', .50, .020, (.025, 0, .012), .63, .22),
            ('boundary', .50, .024, (0, 0, 0), .55, .18),
            ('gap', .46, .032, (0, 0, 0), .55, .18),
            ('axis', .46, .024, (-.018, 0, .014), .55, .18),
            ('span', .46, .024, (0, 0, 0), .63, .18),
            ('receiver', .46, .024, (0, 0, 0), .55, .22),
            ('reframed', .50, .020, (.025, 0, .012), .63, .22),
        ]
        for label, width, gap, center, outer, receiver_width in cases:
            with self.subTest(edit=label):
                input_native = native
                if label == 'reframed':
                    input_native = self.root / 'reframed-before.blend'
                    self.run_blender('reframe', 'import bpy\n'
                        + 'bpy.ops.wm.open_mainfile(filepath='+repr(str(native))+')\n'
                        + 'datum = bpy.data.objects["Joint datum"]\n'
                        + 'datum.location = (1.5, -.6, 1.2)\n'
                        + 'datum.rotation_euler = (.51, -.13, .37)\n'
                        + 'bpy.ops.wm.save_as_mainfile(filepath='+repr(str(input_native))+')\n')
                script = edit.replace('hub_width, clearance = .50, .020',
                                      f'hub_width, clearance = {width!r}, {gap!r}')
                script = script.replace('outer, receiver_width = .63, .22',
                                        f'outer, receiver_width = {outer!r}, {receiver_width!r}')
                script = script.replace('axis = Vector((.025, 0, .012))',
                                        'axis = Vector('+repr(center)+')')
                edited = self.root / (label+'.blend')
                self.run_blender('edit-'+label, 'import bpy\n'
                    + 'bpy.ops.wm.open_mainfile(filepath='+repr(str(input_native))+')\n'
                    + NATIVE_CHECKS + '''
fork, hub, receiver, support = [bpy.data.objects['Datum '+name]
    for name in ('fork', 'hub', 'receiver', 'support')]
# Ordinary exterior changes after reopening, outside the original recipe.
for i in (0, 8):
    fork.data.vertices[i].co.x -= .06
for i in (5, 15):
    hub.data.vertices[i].co.x += .07
    hub.data.vertices[i].co.z += .025
for i in (4, 10):
    receiver.data.vertices[i].co.x -= .025
    receiver.data.vertices[i].co.z += .035
for i in (0, 3):
    support.data.vertices[i].co.x -= .03
for obj in (fork, hub, receiver, support):
    obj.data.update()
bpy.context.view_layer.update()
datum_before = bpy.data.objects['Joint datum'].matrix_world.copy()
hosts = (fork, hub, receiver, support)
old_points = [points(obj) for obj in hosts]
old_attributes = [attributes(obj) for obj in hosts]
groups = [group_ids(fork, 'mating:cheeks') | group_ids(fork, 'mating:outside'),
          group_ids(hub, 'mating:sides'),
          group_ids(receiver, 'span:near') | group_ids(receiver, 'span:far'),
          group_ids(support, 'span:near') | group_ids(support, 'span:far')]
base_before = {i: tuple(support.data.vertices[i].co)
               for i in group_ids(support, 'support:base')}
dependent_attributes = {name: attributes(bpy.data.objects[name])
                        for name in ('Datum pin', 'Datum bore')}
pin_radial = [(v.co.x, v.co.z) for v in bpy.data.objects['Datum pin'].data.vertices]
bore_radial = [(v.co.x, v.co.y) for v in bpy.data.objects['Datum bore'].data.vertices]
neighbor = bpy.data.objects['Protected neighbor']
neighbor_before = (points(neighbor), neighbor.matrix_world.copy())
dependencies = {name: bpy.data.objects[name].as_pointer()
                for name in ('Datum bore', 'Datum pin')}
''' + 'exec('+repr(script)+', {})\n' + '''
for obj, before, original, selected in zip(hosts, old_points, old_attributes, groups):
    assert attributes(obj) == original
    for i, (a, b) in enumerate(zip(points(obj), before)):
        assert abs(a[0]-b[0]) < 1e-6 and abs(a[2]-b[2]) < 1e-6
        if i not in selected:
            assert a == b
assert {i: tuple(support.data.vertices[i].co) for i in base_before} == base_before
assert all(attributes(bpy.data.objects[name]) == saved
           for name, saved in dependent_attributes.items())
assert all(abs(v.co.x-x) < 1e-6 and abs(v.co.z-z) < 1e-6
           for v, (x, z) in zip(bpy.data.objects['Datum pin'].data.vertices, pin_radial))
assert [(v.co.x, v.co.y) for v in bpy.data.objects['Datum bore'].data.vertices] == bore_radial
assert (points(neighbor), neighbor.matrix_world) == neighbor_before
assert bpy.data.objects['Joint datum'].matrix_world == datum_before
assert all(bpy.data.objects[name].as_pointer() == pointer for name, pointer in dependencies.items())
''' + 'relationships('+repr(width)+', '+repr(gap)+', '+repr(center)+', '+repr(outer)+', '+repr(receiver_width)+')\n' + '''
fixed = {name: points(bpy.data.objects[name])
         for name in ('Datum fork', 'Datum receiver', 'Datum support', 'Datum pin')}
hub.rotation_euler.y = math.radians(18)
bpy.context.view_layer.update()
''' + 'relationships('+repr(width)+', '+repr(gap)+', '+repr(center)+', '+repr(outer)+', '+repr(receiver_width)+')\n' + '''
assert all(points(bpy.data.objects[name]) == saved for name, saved in fixed.items())
hub.rotation_euler.y = 0
bpy.context.view_layer.update()
''' + 'bpy.ops.wm.save_as_mainfile(filepath='+repr(str(edited))+')\n'
                    + 'bpy.ops.wm.open_mainfile(filepath='+repr(str(edited))+')\n'
                    + 'relationships('+repr(width)+', '+repr(gap)+', '+repr(center)+', '+repr(outer)+', '+repr(receiver_width)+')\n')

    def test_existing_paired_interface_example_resolves_names_in_fresh_saved_run(self):
        create, = blocks(self.skill, 'Shape both sides of an overlap')
        edit, = blocks(self.skill, 'Edit a saved paired interface')
        native = self.root / 'paired.blend'
        self.run_blender('create-lap', 'import bpy\n'
            'bpy.ops.wm.read_factory_settings(use_empty=True)\n'
            + 'exec('+repr(create)+', {})\n'
            + 'bpy.ops.wm.save_as_mainfile(filepath='+repr(str(native))+')\n')
        self.run_blender('edit-lap', 'import bpy\n'
            + 'bpy.ops.wm.open_mainfile(filepath='+repr(str(native))+')\n'
            + 'scope = {}\nexec('+repr(edit)+', scope)\n'
            + 'assert scope["report"]["status"] == "changed"\n'
            + 'assert scope["report"]["sections"] == [1]\n')


if __name__ == '__main__':
    unittest.main()
