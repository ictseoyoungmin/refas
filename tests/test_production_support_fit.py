"""Seat two modeled standoffs, including failure at the second bearing and GLB round-trip."""
import inspect
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
BLENDER = os.environ.get('BLENDER_EXE') or shutil.which('blender')


def exercise(folder):
    import math
    import bpy
    from mathutils import Euler, Vector
    from support_fit import seat_support_faces

    def make(name, points, faces):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(points, [], faces)
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        return obj

    # One connected folded crown with two pads extruded from its underside.
    points, faces = [], []
    for z in (0.5, 0.7):
        for x in (-1.4, -.9, .9, 1.4):
            for y in (-.3, .3):
                points.append((x, y, z + (.13 if abs(x) < 1.0 else 0)))
    for i in (0, 2, 4):
        faces.append((i+8, i+10, i+11, i+9))
    faces.append((2, 3, 5, 4))
    boundary = [0, 2, 4, 6, 7, 5, 3, 1]
    faces.extend((a, b, b+8, a+8) for a, b in zip(boundary, boundary[1:]+boundary[:1]))
    caps = []
    for ring in ((0, 1, 3, 2), (4, 5, 7, 6)):
        end = len(points)
        points.extend((points[i][0], points[i][1], .18) for i in ring)
        faces.extend((a, b, end+(j+1)%4, end+j)
                     for j, (a, b) in enumerate(zip(ring, ring[1:]+ring[:1])))
        caps.append(len(faces))
        faces.append(tuple(range(end, end+4)))
    shell = make('Folded crown', points, faces)
    def height(side, x):
        return -.03 + .12*(x+1.0) if side == 0 else .23 - .14*(x-1.0)
    lands = []
    for side, endpoints in enumerate(((-1.7, -.65), (.65, 1.7))):
        a, b = endpoints
        lands.extend((x, y, height(side,x)) for x,y in ((a,-.5),(b,-.5),(b,.5),(a,.5)))
    host = make('Carrier lands', lands, [(0,1,2,3),(4,5,6,7)])
    uv = shell.data.uv_layers.new(name='Paint')
    for i, item in enumerate(uv.data):
        item.uv = (i / len(uv.data), .32)
    weights = shell.vertex_groups.new(name='Follow')
    weights.add(list(range(len(points))), .75, 'REPLACE')
    for obj in (shell, host):
        obj.rotation_euler = Euler((.24, -.16, .28))
        obj.location = (4, -2, 3)
    bpy.context.view_layer.update()
    axis = shell.matrix_world.to_3x3() @ Vector((0,0,-1))
    def apply(pairs, bound=.5):
        return seat_support_faces(shell,host,face_pairs=pairs,direction=axis,max_travel=bound)
    def frozen():
        return ([tuple(p.vertices) for p in shell.data.polygons],
                [tuple(item.uv) for item in shell.data.uv_layers.active.data],
                [weights.weight(i) for i in range(len(points))])
    def xyz():
        return [tuple(v.co) for v in shell.data.vertices]
    before, data = xyz(), frozen()
    pairs = list(zip(caps,(0,1)))
    for bad, bound in (([(caps[0],0),(caps[1],0)], .5), (pairs, .01),
                       ([(caps[0],0),(caps[0],0)], .5)):
        try:
            apply(bad, bound)
        except ValueError:
            pass
        else:
            raise AssertionError('invalid partial, unbounded or overlapping fit accepted')
        assert xyz() == before and frozen() == data
    fitted = apply(pairs)
    assert fitted == tuple(range(16,24)) and frozen() == data
    assert xyz()[:16] == before[:16]
    projected = xyz()
    for i in fitted:
        p = projected[i]
        assert math.dist(p[:2], before[i][:2]) < 1e-6
        assert abs(p[2]-height(i>=20,p[0])) < 1e-6
    # One end was extended and the other was shortened.
    assert projected[16][2] < before[16][2] and projected[20][2] > before[20][2]
    apply(pairs)
    assert max(math.dist(a,b) for a,b in zip(xyz(), projected)) < 1e-6
    # Moving a land above a shoulder cannot invert its walls.
    for i in range(4,8):
        host.data.vertices[i].co.z += .6
    host.data.update()
    unchanged = xyz()
    try:
        apply(pairs, 1.0)
    except ValueError:
        pass
    else:
        raise AssertionError('pad crossed its shoulder')
    assert xyz() == unchanged
    for i in range(4,8):
        host.data.vertices[i].co.z -= .6
    host.data.update()
    native = str(folder/'support.blend')
    game = str(folder/'support.glb')
    bpy.ops.wm.save_as_mainfile(filepath=native)
    bpy.ops.wm.open_mainfile(filepath=native)
    shell = bpy.data.objects['Folded crown']
    assert xyz() == unchanged
    bpy.ops.export_scene.gltf(filepath=game, export_format='GLB')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=game)
    delivered = bpy.data.objects['Folded crown']
    for p in projected:
        assert min((v.co - Vector(p)).length for v in delivered.data.vertices) < 2e-6


def exercise_relationships(folder, case):
    import bpy
    from mathutils import Euler, Matrix, Vector
    from support_fit import seat_support_faces

    bpy.ops.wm.read_factory_settings(use_empty=True)

    def make(name, points, faces):
        data = bpy.data.meshes.new(name)
        data.from_pydata(points, [], faces)
        data.update()
        obj = bpy.data.objects.new(name, data)
        bpy.context.collection.objects.link(obj)
        return obj

    shell = make('Pad', [(-.5,-.5,0),(.5,-.5,0),(.5,.5,0),(-.5,.5,0),
                         (-.5,-.5,1),(.5,-.5,1),(.5,.5,1),(-.5,.5,1)],
                 [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
    host = make('Land', [(-2,-2,2),(-2,2,2),(2,2,2),(2,-2,2)], [(0,1,2,3)])

    if case == 'independent parents':
        # Different nonuniform parent frames describe the same world-space pad
        # and land. Their unchanged frames must remain supported.
        frames = [((3,-2,1),(.2,-.3,.4),(1.2,.8,1.1)),
                  ((-1,2,-3),(-.3,.2,-.1),(.7,1.4,.9))]
        for obj, (position, rotation, scale) in zip((shell, host), frames):
            parent = bpy.data.objects.new(obj.name + ' frame', None)
            bpy.context.collection.objects.link(parent)
            parent.matrix_world = (Matrix.Translation(position) @
                Euler(rotation).to_matrix().to_4x4() @ Matrix.Diagonal((*scale, 1)))
            obj.parent = parent
            bpy.context.view_layer.update()
            inverse = obj.matrix_world.inverted()
            for vertex in obj.data.vertices:
                vertex.co = inverse @ vertex.co
            obj.data.update()
    elif case == 'dependent land':
        # Keep the land initially at z=2, but make its frame follow the cap.
        host.parent = shell
        host.parent_type = 'VERTEX_3'
        host.parent_vertices = (4,5,6)
        bpy.context.view_layer.update()
        host.matrix_parent_inverse = host.matrix_world.inverted()
    elif case == 'driven source frame':
        # A native mesh-data driver changes the source frame after cap writes.
        curve = shell.driver_add('location', 2)
        variable = curve.driver.variables.new()
        variable.name = 'cap_height'
        variable.type = 'SINGLE_PROP'
        target = variable.targets[0]
        target.id_type = 'MESH'
        target.id = shell.data
        target.data_path = 'vertices[4].co[2]'
        curve.driver.expression = 'cap_height - 1'
    elif case == 'driven land cage':
        # Mesh-ID targets leave both object matrices unchanged while moving
        # the receiving face. Restoring the source must also settle the land.
        for i in range(4):
            curve = host.data.driver_add('vertices[%d].co' % i, 2)
            variable = curve.driver.variables.new()
            variable.name = 'cap_height'
            variable.type = 'SINGLE_PROP'
            target = variable.targets[0]
            target.id_type = 'MESH'
            target.id = shell.data
            target.data_path = 'vertices[4].co[2]'
            curve.driver.expression = 'cap_height + 1'
    elif case == 'driven source cage':
        curve = shell.data.driver_add('vertices[4].co', 2)
        curve.driver.expression = '1'
    elif case == 'disabled nodes':
        modifier = host.modifiers.new('Disabled construction', 'NODES')
        modifier.show_viewport = modifier.show_render = False
    elif case == 'independent parent nodes':
        parent = make('Independent parent', [(0,0,0),(1,0,0),(0,1,0)], [(0,1,2)])
        parent.modifiers.new('Unrelated construction', 'NODES')
        host.parent = parent
    elif case == 'ordinary source parent':
        # Object parenting depends on the source transform, which this cage
        # edit does not move. Unlike vertex parenting, this is a stable fit.
        host.parent = shell
    else:
        raise AssertionError(case)
    bpy.context.view_layer.update()

    def coordinates(obj):
        return tuple(tuple(vertex.co) for vertex in obj.data.vertices)

    def state(obj):
        return (coordinates(obj), tuple(tuple(row) for row in obj.matrix_world),
                obj.data.as_pointer(), obj.parent, obj.parent_type, tuple(obj.parent_vertices),
                tuple(tuple(face.vertices) for face in obj.data.polygons),
                tuple((m.as_pointer(), m.show_viewport, m.show_render) for m in obj.modifiers))

    before = tuple(state(obj) for obj in (shell, host))
    before_world = [shell.matrix_world @ vertex.co for vertex in shell.data.vertices]
    errors = {'dependent land': 'world frame', 'driven source frame': 'world frame',
              'driven land cage': 'receiving cage', 'driven source cage': 'proposed support cage'}
    try:
        fitted = seat_support_faces(shell, host, face_pairs=[(1,0)],
                                    direction=(0,0,1), max_travel=2)
    except ValueError as error:
        if case not in errors:
            raise
        assert errors[case] in str(error), str(error)
        bpy.context.view_layer.update()
        assert tuple(state(obj) for obj in (shell, host)) == before
        for owner in (shell, shell.data, host.data):
            if owner.animation_data:
                assert all(curve.driver.is_valid for curve in owner.animation_data.drivers)
    else:
        assert case not in errors, 'unstable support fit was silently accepted'
        assert fitted == (4,5,6,7)
        bpy.context.view_layer.update()
        assert coordinates(shell)[:4] == before[0][0][:4]
        assert state(host) == before[1]
        assert state(shell)[1:] == before[0][1:]
        for i in fitted:
            point = shell.matrix_world @ shell.data.vertices[i].co
            expected = Vector((before_world[i].x, before_world[i].y, 2))
            assert (point - expected).length < 1e-5, (tuple(point), tuple(expected))


@unittest.skipUnless(os.environ.get('REFAS_BLENDER_TESTS') == '1' and BLENDER, 'native Blender opt-in')
class SupportFitTests(unittest.TestCase):
    def probe(self, function, *args):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            script = root/'run.py'
            script.write_text('from pathlib import Path\nimport sys\nsys.path.insert(0,' +
                              repr(str(ROOT/'skills/refas/scripts/production')) + ')\n' +
                              inspect.getsource(function) + '\n' + function.__name__ +
                              '(Path(' + repr(work) + ')' + ''.join(', ' + repr(arg) for arg in args) + ')\n')
            run = subprocess.run([BLENDER,'-b','--factory-startup','-t','1','--python-exit-code','1',
                                  '--python',str(script)],capture_output=True,text=True,timeout=100)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_rigid_crown_with_two_independently_sloped_lands(self):
        self.probe(exercise)

    def test_independent_nonuniform_parent_frames_remain_supported(self):
        self.probe(exercise_relationships, 'independent parents')

    def test_vertex_parented_land_rolls_back_after_native_update(self):
        self.probe(exercise_relationships, 'dependent land')

    def test_driven_source_frame_rolls_back_after_native_update(self):
        self.probe(exercise_relationships, 'driven source frame')

    def test_mesh_driven_land_rolls_back_source_and_receiving_cage(self):
        self.probe(exercise_relationships, 'driven land cage')

    def test_mesh_driven_source_preserves_original_cage_after_rejection(self):
        self.probe(exercise_relationships, 'driven source cage')

    def test_disabled_geometry_nodes_remain_supported(self):
        self.probe(exercise_relationships, 'disabled nodes')

    def test_independent_mesh_parent_with_nodes_remains_supported(self):
        self.probe(exercise_relationships, 'independent parent nodes')

    def test_ordinary_host_parent_to_source_remains_supported(self):
        self.probe(exercise_relationships, 'ordinary source parent')
