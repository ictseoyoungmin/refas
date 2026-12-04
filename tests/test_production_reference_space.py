"""Image/plane authoring against Blender's actual camera projection."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


SKILL = Path(__file__).resolve().parents[1] / 'skills/refas'
BLENDER = os.environ.get('BLENDER_EXE') or shutil.which('blender')
SETUP = '''
import bpy, math
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
from reference_space import image_to_plane, project_to_image
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.resolution_x, scene.render.resolution_y = 1600, 900
scene.render.resolution_percentage = 50
camera = bpy.data.objects.new('Authored camera', bpy.data.cameras.new('Authored camera'))
scene.collection.objects.link(camera)
camera.location = (3, -8, 4)
camera.rotation_euler = (Vector((.4, .2, 1.2))-camera.location).to_track_quat('-Z','Y').to_euler()
camera.data.lens = 53
scene.camera = camera
size = (800, 450)

def near(actual, expected, tolerance=1e-3):
    assert len(actual) == len(expected)
    assert max(abs(a-b) for a,b in zip(actual,expected)) < tolerance, (actual, expected)

def rejected(call, text=None):
    try: call()
    except ValueError as error:
        if text: assert text in str(error), (text, str(error))
    else: raise AssertionError('invalid input accepted')
'''


@unittest.skipUnless(os.environ.get('REFAS_BLENDER_TESTS') == '1' and BLENDER,
                     'Set REFAS_BLENDER_TESTS=1 with Blender for camera-space authoring')
class ProductionReferenceSpaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='refas-reference-space-')
        cls.root = Path(cls.temp.name)
        shutil.copy2(SKILL / 'scripts/production/reference_space.py', cls.root)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def blender(self, code):
        script = self.root / (self._testMethodName + '.py')
        script.write_text('import sys\nsys.path.insert(0, ' + repr(str(self.root)) + ')\n'
                          + SETUP + code + '\nprint("REFERENCE_SPACE_OK")\n', encoding='utf-8')
        result = subprocess.run([BLENDER, '--background', '--factory-startup',
                                 '--python-exit-code', '1', '--python', str(script)],
                                capture_output=True, text=True, timeout=90)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('REFERENCE_SPACE_OK', result.stdout)

    def test_native_projection_roundtrip_shift_sensor_pixel_aspect_and_depth(self):
        self.blender('''
for kind in ('PERSP', 'ORTHO'):
    camera.data.type = kind
    camera.data.ortho_scale = 7
    for fit in ('AUTO', 'HORIZONTAL', 'VERTICAL'):
        camera.data.sensor_fit = fit
        for shift in ((0,0), (.23,-.18)):
            camera.data.shift_x, camera.data.shift_y = shift
            for aspect in ((1,1), (1.5,1)):
                scene.render.pixel_aspect_x, scene.render.pixel_aspect_y = aspect
                bpy.context.view_layer.update()
                world = camera.matrix_world.normalized()
                forward = world.to_3x3() @ Vector((0,0,-1))
                plane_normal = world.to_3x3() @ Vector((.12,.08,1))
                for pixel in ((0,0), (400,225), (799.5,449.5), (-20,480)):
                    points = []
                    for distance in (5,8):
                        origin = camera.location + forward*distance
                        point = image_to_plane(camera, pixel, image_size=size,
                            plane_origin=origin, plane_normal=plane_normal)
                        near(project_to_image(camera, point, image_size=size), pixel)
                        ndc = world_to_camera_view(scene, camera, Vector(point))
                        near((ndc.x*size[0],(1-ndc.y)*size[1]), pixel)
                        assert abs((Vector(point)-origin).dot(plane_normal.normalized())) < 2e-5
                        points.append(point)
                    assert (Vector(points[0])-Vector(points[1])).length > 2
''')

    def test_current_camera_changes_and_caller_context_are_preserved(self):
        self.blender('''
sentinel = bpy.data.objects.new('Selection', bpy.data.meshes.new('Selection'))
scene.collection.objects.link(sentinel)
sentinel.select_set(True)
bpy.context.view_layer.objects.active = sentinel
other = bpy.data.objects.new('Other active camera', bpy.data.cameras.new('Other camera'))
scene.collection.objects.link(other)
scene.camera = other
def snapshot():
    return (tuple(bpy.data.objects), tuple(bpy.data.meshes), tuple(bpy.data.cameras),
        scene.camera, bpy.context.view_layer.objects.active, tuple(bpy.context.selected_objects),
        bpy.context.mode, tuple(camera.location), tuple(camera.rotation_euler),
        camera.data.lens, camera.data.shift_x, camera.data.shift_y,
        scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage)
args = dict(image_size=size, plane_origin=(0,0,0), plane_normal=(0,0,1))
before = snapshot()
p = image_to_plane(camera, (400,225), **args)
near(project_to_image(camera,p,image_size=size), (400,225))
assert snapshot() == before
camera.location.x += 2
camera.data.shift_x = .12
camera.data.lens = 64
before = snapshot()
q = image_to_plane(camera, (400,225), **args)
assert (Vector(p)-Vector(q)).length > .5
near(project_to_image(camera,q,image_size=size), (400,225))
assert snapshot() == before
# A different supplied scene must not replace the current scene or its camera.
second = bpy.data.scenes.new('Explicit scene')
second.render.resolution_x, second.render.resolution_y = 1600,900
second.collection.objects.link(camera)
context_scene = bpy.context.scene
r = image_to_plane(camera,(400,225),scene=second,**args)
near(project_to_image(camera,r,image_size=size,scene=second),(400,225))
assert bpy.context.scene == context_scene and scene.camera == other
''')

    def test_full_frame_percentage_dimensions_and_unclamped_pixels(self):
        self.blender('''
camera.location, camera.rotation_euler = (0,0,0),(0,0,0)
camera.data.type = 'ORTHO'
camera.data.ortho_scale = 4
scene.render.resolution_x, scene.render.resolution_y = 800,600
args = dict(image_size=(800,600), plane_origin=(0,0,-5), plane_normal=(0,0,7))
near(image_to_plane(camera,(0,0),**args), (-2,1.5,-5),1e-5)
near(image_to_plane(camera,(800,600),**args), (2,-1.5,-5),1e-5)
for normal in ((0,0,1e-100),(0,0,1e100)):
    near(image_to_plane(camera,(0,0),**{**args,'plane_normal':normal}),(-2,1.5,-5),1e-5)
near(project_to_image(camera,(3,0,-5),image_size=(800,600)),(1000,300))
# Cropping disabled keeps the full-frame coordinates even with a render border.
scene.render.use_border = True
scene.render.use_crop_to_border = False
near(image_to_plane(camera,(400,300),**args),(0,0,-5),1e-5)
scene.render.use_border = False
scene.render.resolution_x, scene.render.resolution_y = 1000,667
scene.render.resolution_percentage = 33
for dimensions in ((1000,667),(330,220),(660,440)):
    pixel = (dimensions[0]*.3,dimensions[1]*.7)
    point = image_to_plane(camera,pixel,image_size=dimensions,
        plane_origin=(0,0,-5),plane_normal=(0,0,1))
    near(project_to_image(camera,point,image_size=dimensions),pixel)
''')

    def test_invalid_inputs_and_unsupported_camera_states_reject(self):
        self.blender('''
camera.location, camera.rotation_euler = (0,0,0),(0,0,0)
args = dict(image_size=size, plane_origin=(0,0,-5), plane_normal=(0,0,1))
for pixel in ((1,), (True,2), (float('nan'),0), (0,float('inf')), None):
    rejected(lambda: image_to_plane(camera,pixel,**args))
for dimensions in ((0,450), (800.0,450), (True,450), (800,), (800,600)):
    rejected(lambda: image_to_plane(camera,(400,225),**{**args,'image_size':dimensions}))
for field,value in (('plane_normal',(0,0,0)), ('plane_normal',(0,1,float('nan'))),
                    ('plane_origin',(False,0,-5)), ('plane_origin',(0,0,1)),
                    ('plane_origin',(0,0,0))):
    rejected(lambda: image_to_plane(camera,(400,225),**{**args,field:value}))
rejected(lambda: image_to_plane(camera,(400,225),**{**args,'plane_normal':(1,0,0)}),'parallel')
for point in ((0,0,1),(0,0,0),(float('inf'),0,-1),(1,2),None):
    rejected(lambda: project_to_image(camera,point,image_size=size))
for bad_camera in (None,'camera',scene):
    rejected(lambda: image_to_plane(bad_camera,(400,225),**args),'Camera object')
rejected(lambda: image_to_plane(camera,(400,225),scene='scene',**args),'Scene')
camera.data.type = 'PANO'
rejected(lambda: image_to_plane(camera,(400,225),**args),'PERSP and ORTHO')
camera.data.type = 'PERSP'
scene.render.use_border = scene.render.use_crop_to_border = True
rejected(lambda: image_to_plane(camera,(400,225),**args),'cropped')
scene.render.use_border = False
scene.render.use_multiview = True
rejected(lambda: image_to_plane(camera,(400,225),**args),'multiview')
scene.render.use_multiview = False
camera.scale = (1,0,1)
rejected(lambda: image_to_plane(camera,(400,225),**args),'nonsingular')
''')


if __name__ == '__main__':
    unittest.main()
