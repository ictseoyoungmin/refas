"""Explicit evaluated-scene delivery; native controls and default clips remain editable."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from test_production_project import fake_worker
from production import project
import produce


ROOT = Path(__file__).resolve().parents[1]
ENTRY = ROOT / "skills/refas/scripts/produce.py"
WORKER = ROOT / "skills/refas/scripts/production/blender_worker.py"
BLENDER = os.environ.get("BLENDER_EXE") or shutil.which("blender")


class AnimationExportContractTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="refas-animation-contract-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "project"
        self.script = Path(self.temp.name) / "edit.py"
        self.script.write_text("# native fixture\n")
        project.initialize(self.root, "animation fixture")

    def test_cli_default_and_explicit_mode_reach_both_commands(self):
        for command in ("run", "deliver"):
            arguments = [command, "--root", str(self.root)]
            if command == "run":
                arguments += ["--script", str(self.script), "--intent", "fixture"]
            for flags, mode in (([], "actions"), (["--animation-mode", "scene"], "scene")):
                with self.subTest(command=command, mode=mode), \
                        mock.patch.object(produce.sys, "argv", ["produce.py", *arguments, *flags]), \
                        mock.patch.object(produce, "run_edit" if command == "run" else "deliver", return_value={}) as call, \
                        contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(produce.main(), 0)
                    self.assertEqual(call.call_args.kwargs["animation_mode"], mode)
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as rejected:
                produce.parser().parse_args([*arguments, "--animation-mode", "unknown"])
            self.assertEqual(rejected.exception.code, 2)

    def test_api_records_selected_mode_without_inheriting_it_on_later_delivery(self):
        jobs = []

        def worker(command, *args):
            jobs.append(project.read_json(command[-1]))
            return fake_worker(command, *args)

        project.run_edit(self.root, self.script, "native controls", executor=worker,
                         output_profile="native", views=[], animation_mode="scene")
        self.assertEqual(project.load_revision(self.root)["execution"]["animationMode"], "scene")
        project.deliver(self.root, executor=worker, views=[], animation_mode="scene")
        self.assertEqual(project.load_revision(self.root)["execution"]["animationMode"], "scene")
        project.deliver(self.root, executor=worker, views=[])
        self.assertEqual(project.load_revision(self.root)["execution"]["animationMode"], "actions")
        project.run_edit(self.root, self.script, "old API", executor=worker, views=[])
        self.assertEqual([job["animationMode"] for job in jobs], ["scene", "scene", "actions", "actions"])

    def test_invalid_api_mode_does_not_run_or_publish(self):
        project.run_edit(self.root, self.script, "baseline", executor=fake_worker, views=[])
        before = project.inventory(self.root / project.STATE_DIR)
        for mode in (None, "", "SCENE", "unknown", 0, []):
            for command in ("run", "deliver"):
                with self.subTest(command=command, mode=mode), \
                        self.assertRaisesRegex(project.ProductionError, "animation mode must be actions or scene"):
                    if command == "run":
                        project.run_edit(self.root, self.script, "invalid", executor=fake_worker,
                                         views=[], animation_mode=mode)
                    else:
                        project.deliver(self.root, executor=fake_worker, views=[], animation_mode=mode)
                self.assertEqual(project.inventory(self.root / project.STATE_DIR), before)


BUILD = r'''
import bpy, json
from pathlib import Path
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps, scene.render.fps_base = 30, 1.0
scene.frame_start, scene.frame_end = (7, 27) if driven else (1, 33)

def empty(name, parent=None, location=(0,0,0)):
    obj = bpy.data.objects.new(name, None)
    scene.collection.objects.link(obj)
    obj.parent, obj.location = parent, location
    return obj

def cube(name, parent, location, scale):
    bpy.ops.mesh.primitive_cube_add(size=1)
    obj = bpy.context.object
    obj.name, obj.parent, obj.location, obj.scale = name, parent, location, scale
    return obj

root = empty('Assembly')
controls = empty('Controls', root)
cube('Body', root, (0,0,.3), (1,.4,.1))
steer = empty('Steer', root, (.4,0,.2))
suspension = empty('Suspension', steer)
roll = empty('Roll', suspension)
cube('Wheel', roll, (.03,0,-.07), (.23,.05,.09))
lever = empty('Lever', root, (-.3,0,.4))
cube('LeverMesh', lever, (.1,0,0), (.2,.03,.03))
for obj, path, index, prop, amount in (
        (steer, 'rotation_euler', 2, 'steer', .35),
        (suspension, 'location', 2, 'travel', .08),
        (roll, 'rotation_euler', 1, 'roll', 7.2),
        (lever, 'rotation_euler', 1, 'lever', .5)):
    obj.rotation_mode = 'XYZ'
    if driven:
        controls[prop] = 0.0
        controls.id_properties_ui(prop).update(min=-10.0, max=10.0)
        fcurve = obj.driver_add(path, index)
        variable = fcurve.driver.variables.new()
        variable.name, variable.type = 'control', 'SINGLE_PROP'
        variable.targets[0].id = controls
        variable.targets[0].data_path = '["%s"]' % prop
        fcurve.driver.expression = 'control'
    for frame, factor in ((1,0), (17,1), (33,.2)):
        if driven:
            controls[prop] = amount * factor
            controls.keyframe_insert('["%s"]' % prop, frame=frame)
        else:
            getattr(obj, path)[index] = amount * factor
            obj.keyframe_insert(path, index=index, frame=frame)
    if not driven:
        obj.animation_data.action.name = obj.name + 'Motion'
for obj in (controls, steer, suspension, roll, lever):
    if obj.animation_data and obj.animation_data.action:
        for curve in obj.animation_data.action.fcurves:
            for key in curve.keyframe_points:
                key.interpolation = 'LINEAR'
samples = {}
for frame in (7,11,17,23,27):
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    samples[frame] = {name: [list(row) for row in bpy.data.objects[name].matrix_world]
                     for name in ('Steer','Suspension','Roll','Wheel','LeverMesh')}
scene.frame_set(17 if driven else 1)
Path(REFAS_OUTPUT_DIR, 'expected.json').write_text(json.dumps(samples))
'''


CHECK = r'''
import bpy, importlib.util, json, sys
from pathlib import Path
from mathutils import Vector
native, glb, expected_path, worker = sys.argv[sys.argv.index('--') + 1:]
spec = importlib.util.spec_from_file_location('worker', worker)
w = importlib.util.module_from_spec(spec)
spec.loader.exec_module(w)
for mode in (None, '', 'SCENE', 'unknown', 0, []):
    try:
        w.validate_job({'operation': 'edit', 'animationMode': mode})
    except ValueError as exc:
        assert 'animationMode must be actions or scene' in str(exc)
    else:
        raise AssertionError('invalid worker animation mode accepted')
bpy.ops.wm.open_mainfile(filepath=native, load_ui=False, use_scripts=False)
scene = bpy.context.scene
assert (scene.frame_start, scene.frame_end, scene.frame_current) == (7,27,17)
timing = (scene.render.fps, scene.render.fps_base)
assert timing == (30, 1.0)
has_bore = 'AxleBore' in bpy.data.objects
def check_bore():
    obj = bpy.data.objects['Wheel'].evaluated_get(bpy.context.evaluated_depsgraph_get())
    assert not obj.ray_cast(Vector((0,-.2,0)), Vector((0,1,0)))[0]
    assert obj.ray_cast(Vector((.07,-.2,0)), Vector((0,1,0)))[0]
if has_bore:
    wheel = bpy.data.objects['Wheel']
    cutter = bpy.data.objects['AxleBore']
    assert len(wheel.data.vertices) == 8
    assert wheel.modifiers['Axle bore'].object == cutter
    assert wheel.modifiers['Axle bore'].solver == 'EXACT'
    assert cutter.parent == wheel and cutter['refas_role'] == 'construction'
    for frame in (7,11,17,23,27):
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        check_bore()
    scene.frame_set(17)
for name in ('Steer','Suspension','Roll','Lever'):
    assert len(bpy.data.objects[name].animation_data.drivers) == 1
controls = bpy.data.objects['Controls']
assert controls.animation_data.action is not None
assert controls.id_properties_ui('steer').as_dict()['max'] == 10.0
# Saved controls can still be operated after export; this read does not save.
controls.animation_data_clear()
controls['steer'] = .5
controls.update_tag()
bpy.context.view_layer.update()
assert abs(bpy.data.objects['Steer'].rotation_euler.z - .5) < 1e-6
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.render.fps, bpy.context.scene.render.fps_base = timing
assert bpy.ops.import_scene.gltf(filepath=glb, disable_bone_shape=True) == {'FINISHED'}
assert 'AxleBore' not in bpy.data.objects
for name, parent in (('Steer','Assembly'), ('Suspension','Steer'), ('Roll','Suspension'), ('Wheel','Roll')):
    assert bpy.data.objects[name].parent.name == parent
errors = []
for frame, objects in json.loads(Path(expected_path).read_text()).items():
    bpy.context.scene.frame_set(int(frame))
    bpy.context.view_layer.update()
    if has_bore:
        check_bore()
    for name, matrix in objects.items():
        actual = bpy.data.objects[name].matrix_world
        error = max(abs(actual[r][c] - matrix[r][c]) for r in range(4) for c in range(4))
        errors.append(error)
        assert error < 3e-6, (frame, name, error)
print('ANIMATION_EXPORT_MAX_ERROR', max(errors))
'''


BORE = r'''
import math
from mathutils import Vector
from mesh_form import boolean_form
wheel = bpy.data.objects['Wheel']
for vertex in wheel.data.vertices:
    vertex.co.x *= wheel.scale.x
    vertex.co.y *= wheel.scale.y
    vertex.co.z *= wheel.scale.z
wheel.scale, wheel.location = (1,1,1), (0,0,0)
bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=.02, depth=.14)
cutter = bpy.context.object
cutter.name, cutter.parent = 'AxleBore', wheel
cutter.location, cutter.rotation_euler = (0,0,0), (math.pi/2,0,0)
boolean_form(wheel, 'Axle bore', operand=cutter)
local_shapes, samples = [], {}
for frame in (7,11,17,23,27):
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    evaluated = wheel.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    try:
        local_shapes.append([vertex.co.copy() for vertex in mesh.vertices])
    finally:
        evaluated.to_mesh_clear()
    samples[frame] = {name: [list(row) for row in bpy.data.objects[name].matrix_world]
                     for name in ('Steer','Suspension','Roll','Wheel','LeverMesh')}
for shape in local_shapes[1:]:
    assert len(shape) == len(local_shapes[0])
    for a, b in ((shape, local_shapes[0]), (local_shapes[0], shape)):
        assert max(min((point-other).length for other in b) for point in a) < 2e-6
scene.frame_set(17)
Path(REFAS_OUTPUT_DIR, 'expected.json').write_text(json.dumps(samples))
'''


@unittest.skipUnless(os.environ.get("REFAS_BLENDER_TESTS") == "1" and BLENDER,
                     "Set REFAS_BLENDER_TESTS=1 with Blender for actual scene animation delivery")
class SceneAnimationExportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="refas-scene-animation-")
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)

    def call(self, arguments):
        result = subprocess.run(list(map(str, arguments)), capture_output=True, text=True, timeout=120,
                                env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        self.assertEqual(result.returncode, 0, result.stdout[-5000:] + result.stderr[-5000:])
        return result.stdout

    def cli(self, *arguments):
        return json.loads(self.call([sys.executable, "-B", ENTRY, *arguments]))

    def create(self, name, driven, *flags, suffix=""):
        root = self.folder / name
        script = self.folder / (name + ".py")
        script.write_text("driven = " + repr(driven) + "\n" + BUILD + suffix)
        self.cli("init", "--root", root, "--name", name)
        result = self.cli("run", "--root", root, "--script", script, "--intent", "author independent joint motion",
                          "--views", "", "--blender", BLENDER, *flags)
        return root, result

    def glb_document(self, path):
        data = Path(path).read_bytes()
        length = int.from_bytes(data[12:16], "little")
        return json.loads(data[20:20 + length])

    def test_scene_mode_on_run_and_deliver_preserves_drivers_and_nested_playback(self):
        checker = self.folder / "check.py"
        checker.write_text(CHECK)
        for route in ("run", "deliver"):
            with self.subTest(route=route):
                flags = ("--outputs", "delivery", "--animation-mode", "scene") if route == "run" else ()
                root, result = self.create(route, True, *flags)
                expected = Path(result["outputs"]["blend"]).with_name("expected.json")
                original_native = Path(result["outputs"]["blend"])
                original_hash = hashlib.sha256(original_native.read_bytes()).hexdigest()
                if route == "deliver":
                    result = self.cli("deliver", "--root", root, "--views", "", "--blender", BLENDER,
                                      "--animation-mode", "scene")
                self.assertEqual(hashlib.sha256(original_native.read_bytes()).hexdigest(), original_hash)
                self.assertEqual(project.load_revision(root)["execution"]["animationMode"], "scene")
                document = self.glb_document(result["outputs"]["glb"])
                self.assertEqual(len(document["animations"]), 1)
                animation = document["animations"][0]
                channels = {(document["nodes"][channel["target"]["node"]]["name"], channel["target"]["path"])
                            for channel in animation["channels"]}
                self.assertEqual(channels, {("Steer", "rotation"), ("Suspension", "translation"),
                                            ("Roll", "rotation"), ("Lever", "rotation")})
                for sampler in animation["samplers"]:
                    times = document["accessors"][sampler["input"]]
                    self.assertEqual(times["count"], 21)
                    self.assertAlmostEqual(times["min"][0], 7 / 30, places=6)
                    self.assertAlmostEqual(times["max"][0], 27 / 30, places=6)
                native = Path(result["outputs"]["blend"])
                saved_hash = hashlib.sha256(native.read_bytes()).hexdigest()
                self.call([BLENDER, "-b", "--factory-startup", "--threads", "2", "--python-exit-code", "1",
                           "--python", checker, "--", native, result["outputs"]["glb"], expected, WORKER])
                self.assertEqual(hashlib.sha256(native.read_bytes()).hexdigest(), saved_hash)
                self.assertTrue(self.cli("verify", "--root", root)["ok"])

    def test_omitted_mode_keeps_separate_authored_actions(self):
        root, result = self.create("actions", False, "--outputs", "delivery")
        document = self.glb_document(result["outputs"]["glb"])
        self.assertEqual({animation["name"] for animation in document["animations"]},
                         {"SteerMotion", "SuspensionMotion", "RollMotion", "LeverMotion"})
        self.assertEqual(project.load_revision(root)["execution"]["animationMode"], "actions")

    def test_scene_delivery_keeps_bore_from_rigidly_co_moving_construction_cutter(self):
        root, result = self.create("co-moving-bore", True, "--outputs", "delivery",
                                   "--animation-mode", "scene", suffix=BORE)
        document = self.glb_document(result["outputs"]["glb"])
        self.assertNotIn("AxleBore", {node.get("name") for node in document["nodes"]})
        self.assertEqual(len(document["animations"]), 1)
        checker = self.folder / "check_bore.py"
        checker.write_text(CHECK)
        native = Path(result["outputs"]["blend"])
        self.call([BLENDER, "-b", "--factory-startup", "--threads", "2", "--python-exit-code", "1",
                   "--python", checker, "--", native, result["outputs"]["glb"],
                   native.with_name("expected.json"), WORKER])
        self.assertTrue(self.cli("verify", "--root", root)["ok"])


if __name__ == "__main__":
    unittest.main()
