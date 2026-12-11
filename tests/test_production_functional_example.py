"""Execute the installed support, complete passage and motion example as written."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest


SKILL = Path(__file__).resolve().parents[1] / "skills/refas"
BLENDER = os.environ.get("BLENDER_EXE") or shutil.which("blender")


@unittest.skipUnless(os.environ.get("REFAS_BLENDER_TESTS") == "1" and BLENDER,
                     "Set REFAS_BLENDER_TESTS=1 with Blender for the installed joint example")
class FunctionalExampleTests(unittest.TestCase):
    def test_complete_guide_joint_has_real_support_and_retained_motion(self):
        with tempfile.TemporaryDirectory(prefix="refas-functional-guide-") as folder:
            root = Path(folder)
            skill = root / "installed skill"
            shutil.copytree(SKILL, skill, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            guide = (skill / "references/production-assemblies.md").read_text()
            section = guide.split("## Construct a supported native joint\n", 1)[1].split("\n## ", 1)[0]
            blocks = re.findall(r"```python\n(.*?)\n```", section, re.S)
            self.assertEqual(len(blocks), 1)
            script = root / "exercise.py"
            script.write_text(
                "import sys, bpy\nfrom pathlib import Path\n"
                + "sys.path.insert(0, " + repr(str(skill / "scripts/production")) + ")\n"
                + "bpy.ops.wm.read_factory_settings(use_empty=True)\n"
                + blocks[0] + "\n" + r'''
from mathutils import Vector
from mathutils.bvhtree import BVHTree

def ray(obj, start, direction):
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    inverse = evaluated.matrix_world.inverted()
    return evaluated.ray_cast(inverse @ Vector(start),
        (inverse.to_3x3() @ Vector(direction)).normalized())[0]

def tree(obj):
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    data = evaluated.to_mesh()
    try:
        return BVHTree.FromPolygons(
            [evaluated.matrix_world @ v.co for v in data.vertices],
            [tuple(p.vertices) for p in data.polygons])
    finally:
        evaluated.to_mesh_clear()

def matrix(obj):
    return tuple(tuple(row) for row in obj.matrix_world)

# The fitted support cap reaches the actual casing; its base remains seated.
bridge = bpy.data.objects['Casing bridge']
assert all(abs(bridge.data.vertices[i].co.z + .56) < 2e-6 for i in range(4))
assert all(abs(bridge.data.vertices[i].co.z + .22) < 2e-6 for i in range(4,8))
fixed_names = ('Joint base','Near cheek','Far cheek','Crossing casing','Casing bridge',
               'Fixed pin','Pin head','Retaining collar')
fixed = {name: matrix(bpy.data.objects[name]) for name in fixed_names}
native = str(Path(__file__).with_suffix('.blend'))
bpy.ops.wm.save_as_mainfile(filepath=native)
bpy.ops.wm.open_mainfile(filepath=native, use_scripts=False)
blade = bpy.data.objects['Moving blade']
control = bpy.data.objects['Blade rotation']
assert blade.parent == control and control.parent is not None
assert control.animation_data.action is not None
neutral = matrix(blade)
for frame in (1,9,17,25,33,41,49):
    bpy.context.scene.frame_set(frame)
    bpy.context.view_layer.update()
    assert all(matrix(bpy.data.objects[name]) == value for name,value in fixed.items())
    # Test each receiver without the shaft obscuring a blocked passage.
    for name in ('Near cheek','Moving blade','Far cheek','Crossing casing','Retaining collar'):
        receiver = bpy.data.objects[name]
        assert not ray(receiver, (0,-2,0), (0,1,0)), (frame,name)
        assert ray(receiver, (.10,-2,0), (0,1,0)), (frame,name)
        cutter = next(m.object for m in receiver.modifiers if m.type == 'BOOLEAN')
        assert cutter.parent == receiver and cutter.get('refas_role') == 'construction'
    for name in ('Joint base','Near cheek','Far cheek','Crossing casing','Casing bridge'):
        assert not tree(blade).overlap(tree(bpy.data.objects[name])), (frame,name)
    # Probe the actual reopened faces, independently of the example's helper.
    for name, side in (('Near cheek', -1), ('Far cheek', 1)):
        datum, direction = Vector((.12,0,0)), Vector((0,side,0))
        end = tree(blade).ray_cast(datum, direction)[3]
        stop = tree(bpy.data.objects[name]).ray_cast(datum, direction)[3]
        assert abs(stop - end - .005) < 2e-6, (frame, name, end, stop)
    if frame == 17:
        assert matrix(blade) != neutral
assert matrix(blade) == neutral
# A later edit is ordinary native key editing, with no reconstruction call.
control.rotation_euler.z = math.radians(11)
control.keyframe_insert(data_path='rotation_euler', index=2, frame=25)
bpy.context.scene.frame_set(1)
bpy.context.scene.frame_set(25)
assert abs(control.rotation_euler.z - math.radians(11)) < 2e-6
''', encoding="utf-8")
            result = subprocess.run(
                [BLENDER, "-b", "--factory-startup", "--threads", "2",
                 "--python-exit-code", "1", "--python", str(script)],
                cwd=root, capture_output=True, text=True, timeout=180,
                env={**os.environ, "PYTHONPATH": "", "PYTHONDONTWRITEBYTECODE": "1"})
            self.assertEqual(result.returncode, 0, result.stdout[-5000:] + result.stderr[-5000:])


if __name__ == "__main__":
    unittest.main()
