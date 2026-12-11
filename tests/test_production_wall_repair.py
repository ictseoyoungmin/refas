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

    def test_rank_prefers_smaller_exterior_change_after_a_clear_proposal(self):
        self.run_scene("""
import json
import numpy as np
obj=arch()
original=state(obj)
# Both controls of each rail move together. Offer the overshoot first.
def proposals(base, *args):
    for d in (.85, .45):
        trial=base.copy()
        trial[2:4,0]-=d
        trial[4:6,0]+=d
        yield trial
wr._search=proposals
wr._spread=lambda *a: ()
wr._unfold=lambda *a: ()
r=repair(obj)
assert r['status']=='repaired' and r['maxExteriorMove']<=.0451,r
assert set(r['changed'])=={2,3,4,5} and original[1:]==state(obj)[1:]
travel=[math.dist(a,b) for a,b in zip(original[0],state(obj)[0])]
assert math.isclose(max(travel),r['maxExteriorMove'])
assert math.isclose(travel[r['peakVertex']],max(travel))
assert math.isclose(np.linalg.norm(travel)/len(travel)**.5,r['rmsExteriorMove'])
assert 0<r['rmsTurnDegrees']<=r['maxTurnDegrees'] and r['rmsBendDegrees']>0
assert r['peakFace'] in range(3) and len(set(r['peakTriangle']))==3
json.dumps(r,allow_nan=False)
""")

    def test_exterior_is_measured_after_subdivision_and_independently_bounded(self):
        self.run_scene("""
obj=arch(subdiv=1)
original=state(obj)
for limit in (-1.,True,math.inf,math.nan):
    invalid(obj,max_exterior_move=limit)
for limit in (0.,.00001):
    r=repair(obj,max_exterior_move=limit)
    assert r['status']=='blocked' and state(obj)==original,r
    assert r['peakFace'] is None and r['maxExteriorMove']==0 and not r['changed']
before=wr._evaluate(obj,[obj.modifiers[-1]])[0]
r=repair(obj,max_exterior_move=.1)
after=wr._evaluate(obj,[obj.modifiers[-1]])[0]
travel=[math.dist(a,b) for a,b in zip(before,after)]
assert r['status']=='repaired' and math.isclose(r['maxExteriorMove'],max(travel)),r
assert r['peakVertex']==travel.index(max(travel))
assert max(travel)<r['maxMove']<=.1,r
""")

    def test_warped_quad_turn_limit_uses_corresponding_corners_on_both_splits(self):
        self.run_scene("""
def warped():
    obj=arch(width=.113684)
    offsets=[(-.02677,-.001217),(-.047273,.014852),(-.044896,.005218),(.012743,.006439),
             (-.011632,-.003597),(-.013013,-.012823),(-.023431,-.006725),(.036507,-.001625)]
    for v,(dz,dx) in zip(obj.data.vertices,offsets):
        v.co.z+=dz
        v.co.x+=dx
        v.co.y*=.2
    obj.data.update()
    return obj
obj=warped()
original=state(obj)
r=repair(obj,max_turn_degrees=10.)
assert r['status']=='blocked' and state(obj)==original,r
# Polygon averages alone would accept this warped patch.
before,_,t0=wr._evaluate(obj,[obj.modifiers[-1]])
r=repair(obj)
after,_,t1=wr._evaluate(obj,[obj.modifiers[-1]])
assert r['status']=='repaired' and r['maxTurnDegrees']<10<r['maxTriangleTurnDegrees'],r
from mathutils import Vector
def normal(points,t):
    a,b,c=[Vector(points[i]) for i in t]
    return (b-a).cross(c-a)
peak=max(math.degrees(normal(before,t).angle(normal(after,t))) for t in t0+t1)
assert abs(peak-r['maxTriangleTurnDegrees'])<.01,(peak,r)
""")

    def test_probe_landing_on_a_neighbor_does_not_abort_valid_narrow_edge(self):
        self.run_scene("""
obj=arch(width=.0625)
for i in (2,3,4,5):
    obj.data.vertices[i].co.x=0. if i<4 else .000125
obj.data.update()
original=state(obj)
r=repair(obj)
assert r['status']=='repaired' and r['originalFindings']>0,r
assert r['maxMove']<=.1 and state(obj)[1:]==original[1:]
assert repair(obj)['status']=='clear'
""")

    def test_offset_requires_positive_area_and_edge_directions_in_changed_region(self):
        self.run_scene("""
import numpy as np
skin=np.array([[0.,0,0],[2.,0,0],[1.,.1,0],[5.,0,0],[7.,0,0],[6.,.1,0]])
inner=skin-[0,0,.1]
inner[5,1]*=-1  # An unrelated existing inversion.
source=np.vstack([skin,inner])
tri=np.array([[0,1,2],[3,4,5],[8,7,6],[11,10,9]])
v=source.copy()
v[[2,8],0]+=.01
assert wr._offset_margin(v,tri,source)
v[8,1]*=-1  # All edge dots are positive, but the area reverses.
assert not wr._offset_margin(v,tri,source)
v[6:9,:2]=-v[:3,:2]  # Half turn preserves winding but reverses edges.
assert not wr._offset_margin(v,tri,source)
""")

    def test_failed_full_scan_reaches_deferred_search_and_restores_on_exhaustion(self):
        self.run_scene("""
obj=arch()
original=state(obj)
scan=wr._scan
calls=[]
def inspect(obj,disabled,*args):
    r=scan(obj,disabled,*args)
    if not disabled and state(obj)!=original:
        calls.append('audit')
        r['complete']=False
    return r
def fallback(*args):
    calls.append('fallback')
    yield from ()
wr._scan=inspect
wr._unfold=fallback
r=repair(obj)
assert calls and calls[0]=='audit' and calls[-1]=='fallback',calls
assert r['status']=='blocked' and state(obj)==original,r
""")

    def test_inner_diagonal_detects_zero_and_reversed_area_while_ignoring_rims(self):
        self.run_scene("""
import numpy as np
outer=np.array([[0.,0,0],[1.,0,0],[1.,1,0],[0.,1,0]])
v=np.vstack([outer,outer-[0,0,.1]])
tri=np.array([[0,1,2],[2,3,0],[7,5,4],[7,6,5],[0,1,4]])
ids=np.unique(np.sort(wr._layer_triangles(tri,4),axis=1),axis=0)
assert len(ids)==4
for x in (.5,.6):
    v[4,:2]=x
    assert wr._oriented(wr._orientation(v,tri[:2],wr._edges(tri[:2])))
    assert wr._orientation(v,ids,wr._edges(ids))==dict(nonpositiveEdges=0,nonpositiveTriangles=1,
                                                       firstEdge=None,firstTriangle=[0,1,3])
""")

    def test_crossing_free_area_reversal_is_optional_bounded_and_reopened(self):
        self.run_scene("""
from mathutils import Vector
from pathlib import Path
mesh=bpy.data.meshes.new('Return')
mesh.from_pydata([(-1,0,0),(1,0,0),(.9,.1,0),(2,-1,-.5)],[],[(0,1,2),(1,0,3)])
mesh.uv_layers.new()
obj=bpy.data.objects.new('Return',mesh)
bpy.context.collection.objects.link(obj)
wall=obj.modifiers.new('Wall','SOLIDIFY')
wall.thickness=.5
wall.offset=-1
bpy.context.view_layer.update()

def projection():
    p=list(map(Vector,wr._evaluate(obj)[0]))
    def area(i):
        return (p[i+1]-p[i]).cross(p[i+2]-p[i])
    return area(0).dot(area(4))

original=state(obj)
assert projection()<0
r=repair(obj)
assert r['status']=='clear' and 'initialOrientation' not in r and state(obj)==original
for opts in (dict(distance=0.),dict(max_exterior_move=.00001),dict(max_turn_degrees=0.),dict(movable=[3])):
    r=repair(obj,require_oriented=True,**opts)
    assert r['status']=='blocked' and state(obj)==original,r
    assert r['initialOrientation']==dict(nonpositiveEdges=0,nonpositiveTriangles=1,
                                         firstEdge=None,firstTriangle=[0,1,2]),r
r=repair(obj,require_oriented=True,max_turn_degrees=15.)
assert r['status']=='repaired' and r['originalFindings']==0 and projection()>0,r
assert max(r['maxTurnDegrees'],r['maxTriangleTurnDegrees'])<=15.
updated=state(obj)
assert updated[1:]==original[1:] and r['maxMove']<=.1
path=str(Path.cwd()/'result.blend')
bpy.ops.wm.save_as_mainfile(filepath=path)
bpy.ops.wm.open_mainfile(filepath=path,load_ui=False,use_scripts=False)
obj=bpy.data.objects['Return']
r=repair(obj,require_oriented=True,distance=0.)
assert r['status']=='clear' and state(obj)==updated and projection()>0,r
assert r['initialOrientation']==dict(nonpositiveEdges=0,nonpositiveTriangles=0,
                                     firstEdge=None,firstTriangle=None)
""")

    def test_edge_reversal_with_positive_areas_and_late_failure(self):
        self.run_scene("""
from mathutils import Vector
mesh=bpy.data.meshes.new('Corner')
mesh.from_pydata([(-1,0,0),(0,0,0),(.1,.2,0),(0,-.5,-.5),(1,0,-2)],[],
                 [(0,1,2),(1,0,3),(2,1,4)])
mesh.uv_layers.new()
obj=bpy.data.objects.new('Corner',mesh)
bpy.context.collection.objects.link(obj)
wall=obj.modifiers.new('Wall','SOLIDIFY')
wall.thickness=1.
wall.offset=-1
bpy.context.view_layer.update()

def projected():
    p=list(map(Vector,wr._evaluate(obj)[0]))
    return (p[2]-p[1]).dot(p[7]-p[6])

original=state(obj)
assert projected()<0 and repair(obj)['status']=='clear'
scan=wr._scan
def fail(obj,disabled,*args):
    if not disabled and state(obj)!=original:
        raise RuntimeError('failure in final audit')
    return scan(obj,disabled,*args)
wr._scan=fail
try:
    repair(obj,require_oriented=True)
except RuntimeError as e:
    assert str(e)=='failure in final audit'
else:
    raise AssertionError('audit skipped')
finally:
    wr._scan=scan
assert state(obj)==original
r=repair(obj,require_oriented=True,max_turn_degrees=15.)
assert r['status']=='repaired' and projected()>0,r
assert r['initialOrientation']==dict(nonpositiveEdges=1,nonpositiveTriangles=0,
                                     firstEdge=[1,2],firstTriangle=None),r
""")

    def test_whole_layer_requirement_does_not_skip_crossings(self):
        self.run_scene("""
for scale in (.01,1.,100.):
    obj=arch(scale)
    original=state(obj)
    r=repair(obj,scale,require_oriented=True)
    assert r['status']=='repaired' and r['originalFindings']>0,r
    assert state(obj)[1:]==original[1:]
    assert repair(obj,scale,require_oriented=True,distance=0.)['status']=='clear'
""")

    def test_invalid_contracts_and_exceptions_are_atomic(self):
        self.run_scene('''
obj=arch()
for kw in (dict(distance=math.inf),dict(distance=-1),dict(max_iterations=True),dict(require_oriented=1),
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
