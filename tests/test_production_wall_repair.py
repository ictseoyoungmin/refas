"""Regressions against a copied skill, never an asset-specific correction."""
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
import wall_repair as wr

bpy.ops.wm.read_factory_settings(use_empty=True)

def arch(scale=1., subdiv=0, width=.1):
    # A folded channel with a narrow crown.
    pts=[(scale*x,scale*y,scale*z) for x,z in ((-.2,-.2),(-.02,0),(.02,0),(.2,-.2))
         for y in (-.2,.2)]
    mesh=bpy.data.meshes.new('Profile')
    mesh.from_pydata(pts,[],[(i,i+2,i+3,i+1) for i in (0,2,4)])
    mesh.uv_layers.new()
    obj=bpy.data.objects.new('Return',mesh)
    bpy.context.collection.objects.link(obj)
    if subdiv:
        m=obj.modifiers.new('Surface','SUBSURF')
        m.levels=m.render_levels=subdiv
    m=obj.modifiers.new('Wall','SOLIDIFY')
    m.thickness=scale*width
    m.offset=-1
    bpy.context.view_layer.update()
    return obj

def state(obj):
    return ([v.co[:] for v in obj.data.vertices],
            [p.vertices[:] for p in obj.data.polygons],
            [d.uv[:] for d in obj.data.uv_layers.active.data],
            [(m.name,m.type,m.show_viewport,m.show_render) for m in obj.modifiers],
            obj.modifiers[-1].thickness)

def repair(obj,scale=1.,distance=.1,**kw):
    return wr.repair_inward_wall(obj,max_move=scale*distance,meters_per_unit=1./scale,
                                 tolerance_m=1.e-8,**kw)

def invalid(obj,**kw):
    original=state(obj)
    try:repair(obj,**kw)
    except ValueError:pass
    else:raise AssertionError('invalid operation accepted')
    assert state(obj)==original
'''


@unittest.skipUnless(os.environ.get('REFAS_BLENDER_TESTS') == '1' and BLENDER,
                     'Set REFAS_BLENDER_TESTS=1 with Blender to exercise the copied helper')
class WallRepairTests(unittest.TestCase):
    def run_scene(self, code):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            installed = root / 'test skill'
            shutil.copytree(SKILL, installed, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
            script = root / 'test.py'
            script.write_text('import sys\nsys.path.insert(0, ' + repr(str(installed / 'scripts/production'))
                              + ')\n' + SETUP + code, encoding='utf-8')
            result = subprocess.run([BLENDER, '-b', '-t', '2', '--factory-startup', '--disable-autoexec',
                                     '--python-exit-code', '1', '-P', str(script)], cwd=root,
                                    capture_output=True, text=True, timeout=90,
                                    env={**os.environ, 'PYTHONPATH': '', 'OPENBLAS_NUM_THREADS': '1'})
            self.assertEqual(result.returncode, 0, (result.stdout + result.stderr)[-2500:])

    def test_preserves_native_data_and_reopens_at_different_units(self):
        self.run_scene('''
from pathlib import Path
for scale,levels in [(1.,0),(.01,1),(100.,0)]:
    obj=arch(scale,levels)
    obj.rotation_euler=(.3,.1,-.6)
    obj.location=(scale*.1,scale*.2,scale*.3)
    bpy.context.view_layer.update()
    original=state(obj)
    report=repair(obj,scale)
    assert report['status']=='repaired' and report['originalFindings']>0,report
    updated=state(obj)
    assert original[1:]==updated[1:]
    assert max(math.dist(a,b) for a,b in zip(original[0],updated[0]))<=.1*scale
    path=str(Path.cwd()/'result.blend')
    name=obj.name
    bpy.ops.wm.save_as_mainfile(filepath=path)
    bpy.ops.wm.open_mainfile(filepath=path,load_ui=False,use_scripts=False)
    obj=bpy.data.objects[name]
    assert state(obj)==updated
    scan=wr.audit_intersections([obj],meters_per_unit=1./scale,tolerance_m=1.e-8)
    assert scan['complete'] and scan['status']=='clear'
    assert repair(obj,scale)['status']=='clear' and state(obj)==updated
''')

    def test_mask_and_budget_are_hard_and_clear_input_is_unchanged(self):
        self.run_scene('''
obj=arch()
original=state(obj)
for args in (dict(distance=0.),dict(distance=.00001),dict(movable=[2],max_iterations=2),
             dict(max_turn_degrees=0.,max_iterations=2)):
    r=repair(obj,**args)
    assert r['status']=='blocked' and state(obj)==original,(args,r)
r=repair(obj,movable=[2,3])
assert r['status']=='repaired' and set(r['changed'])=={2,3},r
assert all(v.co[:]==original[0][v.index] for v in obj.data.vertices if v.index not in (2,3))
obj=arch(width=.001)
original=state(obj)
assert repair(obj)['status']=='clear' and state(obj)==original
''')

    def test_rounded_return_can_spread_without_edge_solver(self):
        self.run_scene('''
from math import sin, cos, pi
wr._search=lambda *args: ()
r=.85
points=[(-4,r)]+[(r*sin(a*pi/6),r*cos(a*pi/6)) for a in range(7)]+[(-4,-r)]
mesh=bpy.data.meshes.new('Lip')
mesh.from_pydata([(x,y,z) for x,z in points for y in (-1,1)],[],
                 [(i,i+2,i+3,i+1) for i in range(0,16,2)])
obj=bpy.data.objects.new('Lip',mesh)
bpy.context.collection.objects.link(obj)
wall=obj.modifiers.new('Inside','SOLIDIFY')
wall.thickness=1.
wall.offset=-1.
r=wr.repair_inward_wall(obj,max_move=1.,meters_per_unit=.001,tolerance_m=1e-8,
                        max_turn_degrees=10.)
assert r['status']=='repaired' and r['originalFindings']>0 and r['maxTurnDegrees']<=10,r
assert wall.thickness==1. and 0<r['maxMove']<=1.
''')

    def test_invalid_contracts_and_exceptions_are_atomic(self):
        self.run_scene('''
obj=arch()
for kw in (dict(distance=math.inf),dict(distance=-1),dict(max_iterations=True),
           dict(movable=[0,0]),dict(movable=[8]),dict(max_turn_degrees=181)):
    invalid(obj,**kw)
obj.modifiers[-1].use_even_offset=True
invalid(obj)
obj.modifiers[-1].use_even_offset=False
obj.modifiers[-1].show_render=False
invalid(obj)
obj.modifiers[-1].show_render=True
original=state(obj)
def fail(*args,**kwargs):
    assert state(obj)!=original
    raise RuntimeError('late failure')
old=wr._has_crossing
wr._has_crossing=fail
try:
    repair(obj)
except RuntimeError as e:
    assert str(e)=='late failure'
else:raise AssertionError('failure did not fire')
finally:wr._has_crossing=old
assert state(obj)==original
obj.data.vertices.add(1)
invalid(obj)
bpy.ops.mesh.primitive_cube_add()
obj=bpy.context.object
obj.modifiers.new('Wall','SOLIDIFY').thickness=.001
invalid(obj)
''')
