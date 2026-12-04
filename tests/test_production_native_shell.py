"""Execute the copied native-wall recipe and its independent saved edit."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest


SKILL = Path(__file__).resolve().parents[1] / 'skills/refas'
BLENDER = os.environ.get('BLENDER_EXE') or shutil.which('blender')


NATIVE_CHECKS = '''
import bpy, bmesh, math
from mathutils import Vector
from mathutils.bvhtree import BVHTree

def coordinates(obj):
    return [tuple(v.co) for v in obj.data.vertices]

def attributes(obj):
    return (obj.as_pointer(), obj.data.as_pointer(),
            [tuple(p.vertices) for p in obj.data.polygons],
            [(g.name, [(v.index, w.weight) for v in obj.data.vertices
                       for w in v.groups if w.group == g.index]) for g in obj.vertex_groups],
            [tuple(item.uv) for item in obj.data.uv_layers[0].data],
            [item.value for item in obj.data.attributes['Author field'].data],
            [m.as_pointer() for m in obj.data.materials], dict(obj.items()),
            [(m.as_pointer(), m.name, m.type, m.show_viewport, m.show_render)
             for m in obj.modifiers])

def observations(extra):
    bpy.context.view_layer.update()
    shell, carrier = [bpy.data.objects[name] for name in
                      ('Independent shell', 'Receiving carrier')]
    frame = bpy.data.objects['Shell datum'].matrix_world
    trees = []
    for obj in (shell, carrier):
        evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
        mesh = evaluated.to_mesh()
        bm = bmesh.new()
        try:
            bm.from_mesh(mesh)
            assert all(e.is_manifold and e.is_contiguous for e in bm.edges), obj.name
            assert bm.calc_volume(signed=True) > 0, obj.name
            to_frame = frame.inverted() @ evaluated.matrix_world
            trees.append(BVHTree.FromPolygons([to_frame @ v.co for v in mesh.vertices],
                                             [list(p.vertices) for p in mesh.polygons]))
        finally:
            bm.free()
            evaluated.to_mesh_clear()
    shelltree, carrier_tree = trees
    samples = [(.030+extra, 0, .018), (-.047-extra, 0, .0204)]
    for degrees in (22.5, 45, 67.5):
        angle = math.radians(degrees)
        radius = .012+.008*math.sin(angle)
        samples.append((.043+extra+radius/math.sqrt(2),
                        .018+radius/math.sqrt(2), .010+.008*math.cos(angle)))
    walls = []
    for index, sample in enumerate(samples):
        point, normal, _, distance = shelltree.find_nearest(Vector(sample))
        assert distance < .00006
        hit, _, _, wall = shelltree.ray_cast(point-normal*1e-7, -normal, .02)
        assert hit is not None
        wall += 1e-7
        # These finite facet-normal samples are not a global wall certificate.
        assert (.00199 < wall < .00201) if index < 2 else (.002 < wall < .00206), wall
        walls.append(wall)
    for x in (-.026-extra, .026+extra):
        for y in (-.016, .016):
            for dx, dy in ((0, 0), (-.002, -.002), (-.002, .002), (.002, -.002), (.002, .002)):
                underside = shelltree.ray_cast(Vector((x+dx, y+dy, -.020)), Vector((0, 0, 1)), .06)[0]
                land = carrier_tree.ray_cast(Vector((x+dx, y+dy, .040)), Vector((0, 0, -1)), .06)[0]
                assert underside is not None and land is not None
                assert (underside-land).length < 3e-7
    origin, down = Vector((.015, 0, .040)), Vector((0, 0, -1))
    assert shelltree.ray_cast(origin, down, .08)[0] is None
    assert carrier_tree.ray_cast(origin, down, .08)[0] is not None
    assert shelltree.ray_cast(Vector((.030+extra, 0, .040)), down, .08)[0] is not None
    assert [m.type for m in shell.modifiers] == ['SOLIDIFY', 'BOOLEAN', 'BEVEL']
    wall, cut, bevel = shell.modifiers
    assert wall.solidify_mode == 'EXTRUDE' and wall.use_even_offset
    assert abs(wall.thickness-.002) < 1e-9 and wall.offset == -1 and wall.thickness_clamp == 0
    assert cut.object == bpy.data.objects['Shell aperture'] and cut.operation == 'DIFFERENCE'
    assert abs(bevel.width-.0003) < 1e-9 and bevel.segments == 2
    return walls
'''


@unittest.skipUnless(os.environ.get('REFAS_BLENDER_TESTS') == '1' and BLENDER,
                     'Set REFAS_BLENDER_TESTS=1 with Blender for the native wall recipe')
class ProductionNativeShellTests(unittest.TestCase):
    def test_copied_recipe_preserves_authored_skin_wall_and_receiving_supports(self):
        with tempfile.TemporaryDirectory(prefix='refas-native-wall-') as directory:
            root = Path(directory)
            skill = root / 'installed-skill'
            shutil.copytree(SKILL, skill, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
            guide = (skill / 'references/production-assemblies.md').read_text()
            section = guide.split('## Give an authored skin an inward wall\n', 1)[1].split('\n## ', 1)[0]
            create, edit = re.findall(r'```python\n(.*?)\n```', section, re.S)
            before, after = root / 'before.blend', root / 'after.blend'

            def run(name, code):
                script = root / (name+'.py')
                script.write_text(code)
                result = subprocess.run([BLENDER, '-b', '--factory-startup', '--threads', '1',
                                         '--python-exit-code', '1', '--python', str(script)],
                                        cwd=root, capture_output=True, text=True, timeout=90,
                                        env={**os.environ, 'PYTHONPATH': '', 'PYTHONDONTWRITEBYTECODE': '1'})
                self.assertEqual(result.returncode, 0, result.stdout[-7000:]+result.stderr[-7000:])

            run('create', 'import bpy\nbpy.ops.wm.read_factory_settings(use_empty=True)\n'
                + 'exec('+repr(create)+', {})\n' + NATIVE_CHECKS + '''
for name in ('Independent shell', 'Receiving carrier'):
    obj = bpy.data.objects[name]
    obj['authored_note'] = 'Preserve this native part'
    obj.data.materials.append(bpy.data.materials.new(name+' coating'))
    obj.vertex_groups.new(name='Author selection').add([0, 17, 45], .35, 'REPLACE')
    uv = obj.data.uv_layers.new(name='Paint UV')
    for i, item in enumerate(uv.data):
        item.uv = (i/100, .27)
    field = obj.data.attributes.new('Author field', 'FLOAT', 'POINT')
    for i, item in enumerate(field.data):
        item.value = i+.25
observations(0)
''' + 'bpy.ops.wm.save_as_mainfile(filepath='+repr(str(before))+')\n')

            run('reopen-edit', 'import bpy\nbpy.ops.wm.open_mainfile(filepath='+repr(str(before))+')\n'
                + NATIVE_CHECKS + '''
shell, carrier = [bpy.data.objects[name] for name in ('Independent shell', 'Receiving carrier')]
objects = (shell, carrier)
old_points = [coordinates(obj) for obj in objects]
old_attributes = [attributes(obj) for obj in objects]
old_frames = [obj.matrix_world.copy() for obj in objects]
lands = carrier.vertex_groups['mating:lands'].index
land_ids = {v.index for v in carrier.data.vertices if any(g.group == lands for g in v.groups)}
cutter = bpy.data.objects['Shell aperture']
cutter_before = (cutter.as_pointer(), cutter.data.as_pointer(), coordinates(cutter), cutter.matrix_world.copy())
walls_before = observations(0)
''' + 'exec('+repr(edit)+', {})\n' + '''
for obj, saved, frame in zip(objects, old_attributes, old_frames):
    assert attributes(obj) == saved and obj.matrix_world == frame
assert (cutter.as_pointer(), cutter.data.as_pointer(), coordinates(cutter), cutter.matrix_world) == cutter_before
new_points = [coordinates(obj) for obj in objects]
old_width = max(p[0] for p in old_points[0])-min(p[0] for p in old_points[0])
new_width = max(p[0] for p in new_points[0])-min(p[0] for p in new_points[0])
assert abs(new_width-old_width-.010) < 1e-7
for index, (old, new) in enumerate(zip(old_points[0], new_points[0])):
    assert old[1:] == new[1:]
    assert abs(abs(new[0]-old[0])-(.005 if abs(old[0]) > 1e-7 else 0)) < 1e-8
for index, (old, new) in enumerate(zip(old_points[1], new_points[1])):
    if index not in land_ids:
        assert old == new, 'Unrelated carrier boundary or base moved'
    else:
        assert old[1:] == new[1:] and abs(abs(new[0]-old[0])-.005) < 1e-8
walls_after = observations(.005)
assert all(abs(a-b) < 2e-7 for a, b in zip(walls_before, walls_after))
''' + 'bpy.ops.wm.save_as_mainfile(filepath='+repr(str(after))+')\n'
                + 'bpy.ops.wm.open_mainfile(filepath='+repr(str(after))+')\n'
                + 'assert all(abs(a-b) < 2e-7 for a, b in zip(walls_after, observations(.005)))\n')


if __name__ == '__main__':
    unittest.main()
