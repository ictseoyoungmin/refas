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
from mathutils import Matrix, Vector
from bpy_extras.object_utils import world_to_camera_view
from reference_space import image_to_plane, project_to_image, triangulate_landmark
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

def add_camera(name, owner=scene, location=(0,0,10), target=(0,0,0), kind='ORTHO'):
    result = bpy.data.objects.new(name, bpy.data.cameras.new(name))
    owner.collection.objects.link(result)
    result.location = location
    result.rotation_euler = (Vector(target)-result.location).to_track_quat('-Z','Y').to_euler()
    result.data.type, result.data.ortho_scale = kind, 4
    return result

def observe(camera, point, dimensions=size, owner=scene):
    owner.view_layers[0].update()
    ndc = world_to_camera_view(owner, camera, Vector(point))
    return dict(camera=camera, pixel=(ndc.x*dimensions[0],(1-ndc.y)*dimensions[1]),
                image_size=dimensions, scene=owner)

def orthogonal_pair():
    scene.render.resolution_x = scene.render.resolution_y = 800
    a, b = add_camera('Z view'), add_camera('X view')
    # These axis permutations have exact quaternion components. Avoid Euler
    # pi/2 rounding in tests that isolate point-storage quantization.
    a.rotation_mode = b.rotation_mode = 'QUATERNION'
    a.matrix_world = Matrix.Translation((0,0,10))
    b.matrix_world = Matrix(((0,0,1,10),(1,0,0,0),(0,1,0,0),(0,0,0,1)))
    scene.view_layers[0].update()
    return a, b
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

    def test_triangulate_mixed_native_views_and_current_camera_changes(self):
        self.blender('''
point = (.31, -.24, .58)
sources = [add_camera('Perspective', location=(4,-7,3), kind='PERSP'),
           add_camera('Orthographic', location=(-5,-3,2)),
           add_camera('Above', location=(0,0,6), kind='PERSP')]
sources[0].data.shift_x, sources[0].data.shift_y = .13, -.07
sources[0].data.lens = 47
scene.render.pixel_aspect_x = 1.4
views = [observe(c,point) for c in sources]
for subset in (views[:2], views):
    result = triangulate_landmark(subset, max_reprojection_error=1e-3)
    near(result['point'], point, 2e-5)
    assert result['max_reprojection_error'] < 1e-3
    assert max(result['ray_distances']) < 2e-5
    assert 1 <= result['ray_angle_degrees'] <= 90
    assert result['quantization_error'] >= 0
sources[0].location.x += 1.5
sources[0].data.shift_x = -.1
views = [observe(c,point) for c in sources]
near(triangulate_landmark(views, max_reprojection_error=1e-3)['point'], point, 2e-5)
# One-pass iterables are snapshotted; input dimensions are not consumed twice.
views[0]['image_size'] = iter(size)
views[0]['pixel'] = iter(views[0]['pixel'])
near(triangulate_landmark(iter(views), max_reprojection_error=1e-3)['point'], point, 2e-5)
''')

    def test_triangulate_skew_rays_and_noisy_world_distance_objective(self):
        self.blender('''
a,b = orthogonal_pair()
views = [dict(camera=a,pixel=(450,350),image_size=(800,800)),
         dict(camera=b,pixel=(490,320),image_size=(800,800))]
# Analytic rays are (.25,.25,z) and (x,.45,.4). Their midpoint is
# (.25,.35,.4), with .1 world distance and 20 pixels to each ray.
result = triangulate_landmark(views,max_reprojection_error=20.001)
near(result['point'],(.25,.35,.4),2e-6)
near(result['ray_distances'],(.1,.1),2e-6)
near(result['reprojection_errors'],(20,20),2e-4)
rejected(lambda: triangulate_landmark(views,max_reprojection_error=19.99),'reprojection error')
# Reducing the second frame to half resolution does not give that world ray
# less weight. Pixel errors become 20 and 10, but the point stays the same.
views[1]['pixel'],views[1]['image_size'] = (245,160),(400,400)
result = triangulate_landmark(views,max_reprojection_error=20.001)
near(result['point'],(.25,.35,.4),2e-6)
near(result['reprojection_errors'],(20,10),2e-4)
c = add_camera('Y view')
c.matrix_world = Matrix(((-1,0,0,0),(0,0,1,10),(0,1,0,0),(0,0,0,1)))
views[1]['pixel'],views[1]['image_size'] = (490,320),(800,800)
views.append(dict(camera=c,pixel=(300,280),image_size=(800,800)))
# The third ray is (.5,y,.6). Each coordinate is constrained twice:
# x=(.25+.5)/2, y=(.25+.45)/2, z=(.4+.6)/2.
result = triangulate_landmark(views,max_reprojection_error=33)
near(result['point'],(.375,.35,.5),2e-6)
distances = (math.hypot(.125,.1),math.hypot(.1,.1),math.hypot(.125,.1))
near(result['ray_distances'],distances,2e-6)
near(result['reprojection_errors'],tuple(d*200 for d in distances),2e-4)
assert abs(result['max_reprojection_error']-max(result['reprojection_errors'])) < 1e-12
''')

    def test_triangulate_separate_frame_aspects_preserves_all_source_state(self):
        self.blender('''
one, two = bpy.data.scenes.new('Wide source'), bpy.data.scenes.new('Tall source')
one.render.resolution_x,one.render.resolution_y = 1200,500
two.render.resolution_x,two.render.resolution_y = 600,900
one.render.resolution_percentage,two.render.resolution_percentage = 67,81
one.render.pixel_aspect_x,two.render.pixel_aspect_y = 1.3,1.2
a = add_camera('Wide camera',owner=one,location=(0,-8,3))
b = add_camera('Tall camera',owner=two,location=(5,0,2),kind='PERSP')
one.camera,two.camera = a,b
sentinel = bpy.data.objects.new('Selected',bpy.data.meshes.new('Selected'))
scene.collection.objects.link(sentinel)
sentinel.select_set(True)
bpy.context.view_layer.objects.active = sentinel
point = (.37,.16,.42)
views = [observe(a,point,(1200,500),one),observe(b,point,(600,900),two)]
def snapshot():
    return (bpy.context.scene,scene.camera,bpy.context.view_layer.objects.active,
            tuple(bpy.context.selected_objects),bpy.context.mode,
            tuple(bpy.data.objects),tuple(bpy.data.meshes),tuple(bpy.data.cameras),
            tuple(bpy.data.scenes),
            tuple((s.camera,s.render.resolution_x,s.render.resolution_y,
                   s.render.resolution_percentage,s.render.pixel_aspect_x,
                   s.render.pixel_aspect_y,s.render.use_border,
                   s.render.use_crop_to_border,s.render.use_multiview) for s in (scene,one,two)),
            tuple((tuple(tuple(r) for r in c.matrix_world),c.data.type,c.data.lens,
                   c.data.ortho_scale,c.data.shift_x,c.data.shift_y) for c in (camera,a,b)))
bpy.context.view_layer.update()
before = snapshot()
result = triangulate_landmark(views,max_reprojection_error=.002)
near(result['point'],point,2e-5)
assert snapshot() == before
bad = [views[0],{**views[1],'pixel':(50,50)}]
rejected(lambda:triangulate_landmark(bad,max_reprojection_error=.01))
assert snapshot() == before
rejected(lambda:triangulate_landmark([views[0],{**views[1],'scene':one}],
                                    max_reprojection_error=1),'linked')
assert snapshot() == before
''')

    def test_triangulate_reports_errors_after_native_point_rounding(self):
        self.blender('''
a,b = orthogonal_pair()
step = 2**-23
views = [dict(camera=a,pixel=(400,200),image_size=(800,800)),
         dict(camera=b,pixel=(600+200*step,400),image_size=(800,800))]
# The rays constrain y to two adjacent float32 values, 1 and 1+2**-23.
# Their double-precision midpoint rounds to one endpoint. A bound passing
# the unrounded midpoint must therefore fail for the actual returned point.
result = triangulate_landmark(views,max_reprojection_error=3e-5)
near(result['point'],(0,1,0),1e-12)
assert abs(result['quantization_error']-step/2) < 1e-12
near(result['ray_distances'],(0,step),1e-12)
near(result['reprojection_errors'],(0,200*step),1e-12)
rejected(lambda:triangulate_landmark(views,max_reprojection_error=2e-5),'reprojection error')
''')

    def test_triangulate_recentered_translated_rays(self):
        self.blender('''
a,b = orthogonal_pair()
offset = Vector((16384,-32768,8192))
a.location += offset
b.location += offset
views = [dict(camera=a,pixel=(450,350),image_size=(800,800)),
         dict(camera=b,pixel=(450,300),image_size=(800,800))]
# All inputs and the expected point are exactly float32-representable.
point = tuple(offset+Vector((.25,.25,.5)))
result = triangulate_landmark(views,max_reprojection_error=.001)
near(result['point'],point,1e-12)
assert max(result['ray_distances']) < 1e-10
assert result['quantization_error'] < 1e-10
''')

    def test_triangulate_conditioning_and_behind_camera_reject(self):
        self.blender('''
a,b = orthogonal_pair()
center = dict(pixel=(400,400),image_size=(800,800))
views = [dict(camera=a,**center),dict(camera=b,**center)]
b.rotation_mode = 'XYZ'
b.matrix_world = Matrix.Translation((2,0,10))
rejected(lambda:triangulate_landmark(views,max_reprojection_error=10),'parallel')
b.location = (0,0,-10)
b.rotation_euler = (0,math.pi,0)
rejected(lambda:triangulate_landmark(views,max_reprojection_error=10),'parallel')
angle = math.radians(.25)
b.location = (10*math.sin(angle),0,10*math.cos(angle))
b.rotation_euler = (Vector((0,0,0))-b.location).to_track_quat('-Z','Y').to_euler()
views = [observe(a,(0,0,0),(800,800)),observe(b,(0,0,0),(800,800))]
rejected(lambda:triangulate_landmark(views,max_reprojection_error=.001),'min_ray_angle')
near(triangulate_landmark(views,max_reprojection_error=.001,
                         min_ray_angle_degrees=.1)['point'],(0,0,0),1e-4)
b.location = (0,0,10)
b.rotation_euler = (0,1e-8,0)
views = [dict(camera=a,**center),dict(camera=b,**center)]
rejected(lambda:triangulate_landmark(views,max_reprojection_error=1,
                                   min_ray_angle_degrees=1e-9),'numerically stable')
a.matrix_world = Matrix.Identity(4)
b.matrix_world = Matrix(((0,0,1,10),(1,0,0,0),(0,1,0,1),(0,0,0,1)))
rejected(lambda:triangulate_landmark(views,max_reprojection_error=1),'in front')
''')

    def test_triangulate_invalid_observations_and_bounds_reject(self):
        self.blender('''
a,b = orthogonal_pair()
views = [dict(camera=a,pixel=(400,400),image_size=(800,800)),
         dict(camera=b,pixel=(400,400),image_size=(800,800))]
for invalid in (None,[],views[:1],[views[0],None],
                [views[0],{'camera':b}],
                [views[0],{**views[1],'weight':1}],
                [views[0],{**views[1],'pixel':(float('nan'),0)}],
                [views[0],{**views[1],'image_size':(800,600)}],
                [views[0],{**views[1],'scene':'scene'}]):
    rejected(lambda:triangulate_landmark(invalid,max_reprojection_error=1))
for limit in (-1,True,float('nan'),float('inf'),'1'):
    rejected(lambda:triangulate_landmark(views,max_reprojection_error=limit))
for angle in (0,-1,90.1,True,float('nan'),float('inf')):
    rejected(lambda:triangulate_landmark(views,max_reprojection_error=1,
                                       min_ray_angle_degrees=angle))
exact = [{**v,'pixel':(600,200)} for v in views]
near(triangulate_landmark(exact,max_reprojection_error=0)['point'],(1,1,1),1e-12)
''')


if __name__ == '__main__':
    unittest.main()
