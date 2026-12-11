"""Profile intent and actual Blender construction from a separately copied skill."""
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock


SKILL = Path(__file__).resolve().parents[1] / 'skills/refas'
BLENDER = os.environ.get('BLENDER_EXE') or shutil.which('blender')
SPEC = importlib.util.spec_from_file_location('surface_patch',
    SKILL / 'scripts/production/surface_patch.py')
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class LappedShellTests(unittest.TestCase):
    def parameters(self):
        return dict(lip=[(0, 0, 0), (1, 0, 0)],
                    cover_rails=[[(0, -1, 0), (1, -1, 0)]],
                    seat_rails=[[(0, 1, -.24), (1, 1, -.24)]],
                    outward=(0, 0, 4), cover_thickness=.2, seat_thickness=.15,
                    overlap=(.3, .6), clearance=(0, .04))

    def test_derived_seat_follows_one_free_edge_and_keeps_sparse_faces(self):
        def geometry(**changes):
            with mock.patch.object(MODULE, '_create_mesh', side_effect=lambda name, *mesh: mesh):
                return MODULE.build_lapped_shells('Cover', 'Seat', **{**self.parameters(), **changes})
        cover, seat = geometry()
        self.assertEqual([len(m[1]) for m in (cover, seat)], [6, 10])
        for p, q in zip((seat[0][i] for i in seat[2]['interface:underlap']),
                        ((0, -.3, -.2), (1, -.6, -.24))):
            for a, b in zip(p, q):
                self.assertAlmostEqual(a, b)
        changed, receiving = geometry(lip=[(0, .1, 0), (1, .2, 0)])
        self.assertEqual(cover[0][0], changed[0][0])
        self.assertEqual(seat[0][2], receiving[0][2])
        self.assertAlmostEqual(receiving[0][4][1]-seat[0][4][1], .2)
        self.assertAlmostEqual(changed[0][3][1]-cover[0][3][1], .2)
        vectors = [(0, 0, 1), (0, .6, .8)]
        _, tilted = geometry(outward=vectors)
        for actual, expected in zip(tilted[0][4], (1, -.144, -.192)):
            self.assertAlmostEqual(actual, expected)

    def test_invalid_sections_reject_before_creating_any_datablock(self):
        cases = [dict(overlap=1), dict(clearance=-.1), dict(outward=(0, 1, 0)),
                 dict(outward=[(0, 0, 1)]), dict(cover_thickness=[.2]),
                 dict(cover_rails=[]), dict(seat_rails=[[(1, 1, 0)]]),
                 dict(lip=[(0, 0, 0)]*2), dict(clearance=float('inf')),
                 dict(seat_rails=[[(1, 1, 0), (0, 1, 0)]]),
                 dict(cover_thickness=1e-60), dict(clearance=1e-30),
                 dict(cyclic=True), dict(cyclic=1)]
        for changes in cases:
            with self.subTest(changes=changes), mock.patch.object(MODULE, '_create_mesh') as write:
                with self.assertRaises(ValueError):
                    MODULE.build_lapped_shells('Cover', 'Seat', **{**self.parameters(), **changes})
                write.assert_not_called()


class ProductionProfileSamplesTests(unittest.TestCase):
    def test_exact_breakpoints_and_explicit_curve(self):
        source = [('LINEAR', ((0, 0, 0), (1, 0, 0))),
                  ('BEZIER', ((1, 0, 0), (1, 1, 0), (2, 1, 0), (2, 0, 0)))]
        samples = MODULE.sample_profile(source, divisions=(2, 4))
        self.assertIsInstance(samples, tuple)
        self.assertEqual(len(samples), 7)
        self.assertEqual(samples[:3], ((0, 0, 0), (.5, 0, 0), (1, 0, 0)))
        self.assertEqual(samples[4], (1.5, .75, 0))
        self.assertEqual(samples[-1], (2, 0, 0))
        self.assertEqual(source[1][1][1], (1, 1, 0))

    def test_polygonal_default_preserves_breaks_and_requires_explicit_curve_density(self):
        a, b, c = (0, 0, 0), (1, 0, 0), (1, 1, .5)
        spans = [('LINEAR', (a, b)), ('LINEAR', (b, c))]
        self.assertEqual(MODULE.sample_profile(iter(spans)), (a, b, c))
        self.assertEqual(len(MODULE.sample_profile(spans, divisions=(3, 2))), 6)
        curved = spans[:1] + [('BEZIER', (b, (2, 0, 0), (2, 1, 0), c))]
        with self.assertRaisesRegex(ValueError, 'explicit divisions'):
            MODULE.sample_profile(curved)
        self.assertEqual(len(MODULE.sample_profile(curved, divisions=(1, 4))), 6)
        with self.assertRaises(ValueError):
            MODULE.sample_profile([('LINEAR', (a, b)), ('LINEAR', (c, a))])

    def test_malformed_or_disconnected_profiles_reject(self):
        line = [('LINEAR', ((0, 0, 0), (1, 0, 0)))]
        cases = [(line, (0,)), (line, (True,)), (line, (2.5,)), (line, ()),
                 ([('AUTO', line[0][1])], (2,)),
                 ([('BEZIER', line[0][1])], (2,)),
                 ([('LINEAR', ((0, 0, 0), (0, 0, 0)))], (2,)),
                 ([('LINEAR', ((0, 0, 0), (float('nan'), 0, 0)))], (2,)),
                 ([('LINEAR', ((0, 0, 0), (10**500, 0, 0)))], (2,)),
                 (line+[('LINEAR', ((1.000000000000001, 0, 0), (2, 0, 0)))], (2, 2))]
        for segments, divisions in cases:
            with self.subTest(segments=segments, divisions=divisions), self.assertRaises(ValueError):
                MODULE.sample_profile(segments, divisions=divisions)


class ProductionSectionSamplesTests(unittest.TestCase):
    def rows(self, points, *, parameters=(0, 1, 4), divisions=(2, 2), mode='CUBIC'):
        sections = [[('LINEAR', ((0, t, z), (1, t, z)))]
                    for t, z in zip(parameters, points)]
        return MODULE._section_rows(sections, parameters, (2,), divisions, (), mode)

    def test_nonuniform_knots_linear_option_and_planar_invariance(self):
        rows, authored, features = self.rows((0, 1, 16))
        self.assertEqual(authored, [0, 2, 4])
        self.assertEqual(features, {'0': 0, '1': 2})
        self.assertEqual([row[0] for row in rows],
                         [(0, 0, 0), (0, .5, .125), (0, 1, 1),
                          (0, 2.5, 8.125), (0, 4, 16)])
        linear, _, _ = self.rows((0, 1, 16), mode='LINEAR')
        self.assertEqual([row[0][2] for row in linear], [0, .5, 1, 8.5, 16])
        planar, _, _ = self.rows((3, 3.5, 11), parameters=(0, .25, 4))
        for row in planar:
            for x, y, z in row:
                self.assertAlmostEqual(z, 2*y+3, places=13)

    def test_cubic_derivative_shared_across_unequal_intervals(self):
        rows, authored, _ = self.rows((0, 1, 16), divisions=(1000, 3000))
        i = authored[1]
        h = .001
        left = (rows[i][0][2]-rows[i-1][0][2])/h
        right = (rows[i+1][0][2]-rows[i][0][2])/h
        self.assertAlmostEqual(left, 4, delta=.007)
        self.assertAlmostEqual(right, 4, delta=.007)
        self.assertAlmostEqual(left, right, delta=.008)
        # Through-knot cubic is not a monotonicity-preserving fit.
        overshoot, _, _ = self.rows((0, 1, 1), divisions=(2, 4))
        self.assertGreater(max(row[0][2] for row in overshoot), 1)

    def test_pchip_nonuniform_slopes_and_decreasing_coordinates(self):
        # Secants 1 and 5 give endpoint slopes 0 and 8 and weighted harmonic
        # mean 3/2 at the shared knot. Reflect z to exercise negative slopes.
        for sign in (1, -1):
            rows, authored, _ = self.rows((0, sign, 16*sign), mode='PCHIP')
            self.assertEqual(authored, [0, 2, 4])
            for row, y, z in zip(rows, (0, .5, 1, 2.5, 4), (0, 5/16, 1, 97/16, 16)):
                for x, point in zip((0, .5, 1), row):
                    self.assertEqual(point[:2], (x, y))
                    self.assertAlmostEqual(point[2], sign*z)

    def test_pchip_shared_derivative_in_station_units(self):
        rows, authored, _ = self.rows((0, 1, 16), divisions=(3, 3), mode='PCHIP')
        # A one-sided four-point derivative is exact on each cubic piece.
        for step, h in ((-1, -1/3), (1, 1)):
            a, b, c, d = (rows[authored[1]+j*step][0][2] for j in range(4))
            self.assertAlmostEqual((-11*a+18*b-9*c+2*d)/(6*h), 3/2)

    def test_pchip_limits_endpoints_turns_and_flat_spans(self):
        rows, authored, _ = self.rows((0, 1, -35, -35, 2), parameters=(0, 1, 4, 5, 8),
                                      divisions=(8, 8, 8, 8), mode='PCHIP')
        zs = [row[0][2] for row in rows]
        # A steep reversal limits the first derivative to 3 and the next to 0.
        self.assertAlmostEqual(zs[4], 7/8)
        self.assertEqual(zs[16:25], [-35]*9)
        for start, end in zip(authored, authored[1:]):
            span = zs[start:end+1]
            self.assertEqual(span, sorted(span, reverse=span[0] > span[-1]))

    def test_pchip_two_stations_form_a_straight_rail(self):
        args = dict(parameters=(-2, 6), divisions=(4,))
        self.assertEqual(self.rows((7, -3), **args, mode='PCHIP'),
                         self.rows((7, -3), **args, mode='LINEAR'))

    def test_pchip_extreme_station_units_preserve_shape(self):
        profiles = [[('LINEAR', ((0, j, z), (1, j, z)))]
                    for j, z in enumerate((0, 2.5e-16, 2.49e-16))]
        def samples(parameters):
            rows, _, _ = MODULE._section_rows(profiles, parameters, (1,), (16, 16), (), 'PCHIP')
            return [row[0][2] for row in rows]
        for normal, extreme in (((0, 5, 8), (0, 1e308, 1.6e308)),
                                ((0, 1, 2), (0, 2e-323, 4e-323))):
            for a, b in zip(samples(normal), samples(extreme)):
                self.assertAlmostEqual(a, b, delta=1e-30)
        with self.assertRaises(ValueError):
            samples((0, 1e-300, 1e300))

    def test_bad_parameter_and_correspondence_inputs_reject(self):
        profile = [('LINEAR', ((0, 0, 0), (1, 0, 0)))]
        other = [('LINEAR', ((0, 1, 0), (1, 1, 0)))]
        valid = dict(sections=(profile, other), parameters=(0, 1),
                     profile_divisions=(3,), section_divisions=(2,),
                     feature_names=('left', 'right'), interpolation='CUBIC')
        changes = [dict(sections=(profile,)), dict(parameters=(1, 0)),
                   dict(parameters=(0, 0)), dict(parameters=(0, float('nan'))),
                   dict(parameters=(0, float('inf'))), dict(parameters=(False, 1)),
                   dict(parameters=(0, 10**500)), dict(parameters=(-1e308, 1e308)),
                   dict(parameters=(0,)), dict(profile_divisions=(0,)),
                   dict(profile_divisions=(True,)), dict(profile_divisions=(2.5,)),
                   dict(profile_divisions=(1, 2)), dict(section_divisions=()),
                   dict(section_divisions=(0,)), dict(section_divisions=(True,)),
                   dict(section_divisions=(2.5,)), dict(feature_names=('same', 'same')),
                   dict(feature_names=('one',)), dict(feature_names=('left', 'x'*56)),
                   dict(interpolation='SMOOTH'), dict(sections=(profile, other*2)),
                   dict(sections=None), dict(feature_names=None)]
        for change in changes:
            with self.subTest(change=change), self.assertRaises(ValueError):
                MODULE._section_rows(**{**valid, **change})


SETUP = '''
import bpy, bmesh, math, struct, sys
from types import SimpleNamespace
from surface_patch import sample_profile, build_surface, build_sections
bpy.ops.wm.read_factory_settings(use_empty=True)

def line(a,b,n=2):
    return sample_profile([('LINEAR',(a,b))],divisions=(n,))

def pair():
    boundaries = {
        'A-bottom':line((0,0,0),(1,0,0)),
        'shared':line((1,0,0),(1,1,0)),
        'A-top':line((0,1,0),(1,1,0)),
        'A-left':line((0,0,0),(0,1,0)),
        'B-bottom':line((1,0,0),(2,0,0)),
        'B-right':line((2,0,0),(2,1,0)),
        'B-top':line((1,1,0),(2,1,0)),
    }
    patches = {'A':(('A-bottom',False),('shared',False),('A-top',False),('A-left',False)),
               'B':(('B-bottom',False),('B-right',False),('B-top',False),('shared',False))}
    return boundaries,patches

def group(obj,name):
    index=obj.vertex_groups[name].index
    return [v.index for v in obj.data.vertices if any(g.group==index for g in v.groups)]

def context():
    active=bpy.context.view_layer.objects.active
    return (active.as_pointer() if active else None,
            tuple(o.as_pointer() for o in bpy.context.selected_objects),bpy.context.mode,
            tuple(bpy.context.tool_settings.mesh_select_mode))

def data_ids():
    return (tuple(o.as_pointer() for o in bpy.data.objects),
            tuple(m.as_pointer() for m in bpy.data.meshes),context())

def rejected(boundaries,patches,name='Rejected'):
    before=data_ids()
    try:build_surface(name,boundaries=boundaries,patches=patches)
    except ValueError:pass
    else:raise AssertionError('invalid surface was accepted')
    assert data_ids()==before

def section_profiles():
    profiles=[]
    for y,x,z,q in [(0,.32,.20,.08),(.3,.45,.35,.05),(1,.60,.25,.10)]:
        a,b,c,d=(0,y,0),(x,y,z),(x+.15,y,q),(1,y,.12)
        profiles.append([('BEZIER',(a,(x*.35,y,.02),(x*.75,y,z*.8),b)),
                         ('LINEAR',(b,c)),
                         ('BEZIER',(c,(x+.21,y,q),(1,y,.14),d))])
    return profiles

def section_args():
    return dict(sections=section_profiles(),parameters=(0,.3,1),
                profile_divisions=(2,7,3),section_divisions=(2,3),
                feature_names=('center','crest','channel','outer'))
'''


@unittest.skipUnless(os.environ.get('REFAS_BLENDER_TESTS') == '1' and BLENDER,
                     'Set REFAS_BLENDER_TESTS=1 with Blender for surface construction')
class ProductionSurfacePatchBlenderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='refas-surface-patch-')
        cls.root = Path(cls.temp.name)
        cls.skill = cls.root / 'copied-refas'
        shutil.copytree(SKILL, cls.skill, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def probe(self, code, *, standalone=False):
        script = self.root / (self.id().rsplit('.', 1)[-1]+'.py')
        prefix = ('' if standalone else 'import sys\nsys.path.insert(0, '
                  +repr(str(self.skill / 'scripts/production'))+')\n'+SETUP)
        script.write_text(prefix+code)
        result = subprocess.run([BLENDER, '-b', '--factory-startup', '--threads', '2',
                                 '--python-exit-code', '1', '--python', str(script)],
                                cwd=self.root, capture_output=True, text=True, timeout=90,
                                env={**os.environ, 'PYTHONPATH':'', 'PYTHONDONTWRITEBYTECODE':'1'})
        self.assertEqual(result.returncode, 0, result.stdout[-5000:]+result.stderr[-5000:])

    def test_shared_indices_winding_no_spatial_weld_and_context(self):
        self.probe('''
bpy.ops.mesh.primitive_cube_add()
sentinel=bpy.context.object
bpy.ops.object.mode_set(mode='EDIT')
before=context()
boundaries,patches=pair()
obj=build_surface('Joined',boundaries=boundaries,patches=patches)
assert context()==before and len(sentinel.data.vertices)==8
assert obj.type=='MESH' and len(obj.data.vertices)==15 and len(obj.data.polygons)==8
assert len(group(obj,'boundary:shared'))==3
assert set(group(obj,'patch:A')) & set(group(obj,'patch:B'))==set(group(obj,'boundary:shared'))
assert [v.value for v in obj.data.attributes['refas_patch'].data]==[0]*4+[1]*4
assert all(v.co.z==0 for v in obj.data.vertices)
bm=bmesh.new();bm.from_mesh(obj.data);bm.verts.ensure_lookup_table()
shared=group(obj,'boundary:shared')
for a,b in zip(shared,shared[1:]):
    edge=bm.edges.get((bm.verts[a],bm.verts[b]))
    assert edge.is_manifold and edge.is_contiguous
assert all(face.normal.z==1 for face in bm.faces)
bm.free()

# Distinct names at identical positions are intentionally not welded.
only={k:v for k,v in boundaries.items() if k.startswith('A-') or k=='shared'}
duplicated={**only,**{'copy-'+k:v for k,v in only.items()}}
separate=build_surface('CoincidentIndependent',boundaries=duplicated,
    patches={'first':patches['A'],'second':tuple(('copy-'+k,r) for k,r in patches['A'])})
assert len(separate.data.vertices)==18 and len(separate.data.polygons)==8
assert not set(group(separate,'patch:first')) & set(group(separate,'patch:second'))
assert context()==before
''')

    def guide_recipe(self, heading, block=0):
        guide = ('production-assemblies.md' if heading == 'Shape both sides of an overlap'
                 else 'production-surfaces.md')
        text = (self.skill / 'references' / guide).read_text()
        section = text.split('## ' + heading + '\n', 1)[1].split('\n## ', 1)[0]
        return re.findall(r'```python\n(.*?)\n```', section, re.S)[block] + '\n'

    def test_lapped_guide_closes_real_shells_and_leaves_them_independently_editable(self):
        self.probe(self.guide_recipe('Shape both sides of an overlap') + """
from unittest.mock import patch
from mathutils import Vector
import surface_patch
for part in (cover, seat):
    bm = bmesh.new()
    bm.from_mesh(part.data)
    assert all(e.is_manifold and e.is_contiguous for e in bm.edges)
    assert bm.calc_volume(signed=True) > 0
    bm.free()
for k, gap in enumerate((.012, .018, .012)):
    index = group(cover, 'interface:underside')[k]
    contact = group(seat, 'interface:underlip')[k]
    delta = cover.data.vertices[index].co - seat.data.vertices[contact].co
    assert (delta-Vector((0,0,gap))).length < 1e-6
before = data_ids()
create = surface_patch._create_mesh
def failing_second(name, *args):
    if name == "Second":
        raise RuntimeError('simulated link failure')
    return create(name, *args)
try:
    with patch.object(surface_patch, '_create_mesh', failing_second):
        build_lapped_shells("First", "Second", lip=lip, cover_rails=[far,crest],
                            seat_rails=[reveal], outward=(0,0,1), cover_thickness=.04,
                            seat_thickness=.03, overlap=.07, clearance=.01)
except RuntimeError:
    pass
else:
    raise AssertionError('injected failure was not raised')
assert data_ids() == before
bpy.ops.wm.save_as_mainfile(filepath='lap.blend')
bpy.ops.wm.open_mainfile(filepath='lap.blend',load_ui=False,use_scripts=False)
cover, seat = (bpy.data.objects[name] for name in ('Folded cover','Receiving panel'))
saved = [tuple(v.co) for v in seat.data.vertices]
for index in group(cover, 'interface:lip'):
    cover.data.vertices[index].co.z += .1
assert saved == [tuple(v.co) for v in seat.data.vertices]
bpy.ops.export_scene.gltf(filepath='lap.glb',export_format='GLB')
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath='lap.glb')
assert {o.name for o in bpy.context.scene.objects if o.type=='MESH'} == {'Folded cover','Receiving panel'}
""")

    def test_cyclic_lap_wraps_the_interface_and_keeps_the_aperture_open(self):
        self.probe("""
from math import cos, sin, tau
from mathutils import Vector
from surface_patch import build_lapped_shells
def rail(radius, height):
    return [(radius*cos(i*tau/12), radius*sin(i*tau/12), height) for i in range(12)]
spec = dict(outward=(0,0,1), cover_thickness=.07, seat_thickness=.05,
            overlap=.08, clearance=.03, cyclic=True)
cover, seat = build_lapped_shells('Bezel','Return', lip=rail(.7,.4),
    cover_rails=[rail(1,.3)], seat_rails=[rail(.55,.22),rail(.45,.18)], **spec)
for part in (cover, seat):
    bm = bmesh.new()
    bm.from_mesh(part.data)
    assert all(e.is_manifold and e.is_contiguous for e in bm.edges)
    assert len(bm.verts)-len(bm.edges)+len(bm.faces) == 0 and bm.calc_volume(signed=True) > 0
    bm.free()
    assert not part.ray_cast(Vector((0,0,1)), Vector((0,0,-1)))[0]
    assert part.ray_cast(Vector((.83 if part == cover else .55,0,1)), Vector((0,0,-1)))[0]
assert len(group(cover, 'interface:lip')) == len(group(seat, 'interface:underlip')) == 12
before = data_ids()
repeat = lambda row: row + row[:1]
try:
    build_lapped_shells('Bad','Repeat',lip=repeat(rail(.7,.4)),
        cover_rails=[repeat(rail(1,.3))],seat_rails=[repeat(rail(.5,.22))],**spec)
except ValueError:
    pass
else:
    raise AssertionError('repeated seam station accepted')
assert data_ids() == before
""")

    def test_rolled_panel_keeps_flat_leaf_sparse_and_shares_the_turn(self):
        # Retain the prior geometry case independently of the current guide.
        recipe = '''
import bpy
from surface_patch import sample_profile, build_surface

def line(a, b):
    return sample_profile([('LINEAR', (a, b))])

a, b = (-.12, 0, 0), (.12, 0, 0)
c, d = (-.14, .04, .03), (.14, .04, .03)
e, f = (-.18, .10, .018), (.18, .10, .018)
edges = {
    'root': line(a, b), 'turn': line(c, d), 'free': line(e, f),
    'roll-left': sample_profile([
        ('BEZIER', (a, (-.12, .02, 0), (-.14, .02, .03), c))], divisions=[4]),
    'roll-right': sample_profile([
        ('BEZIER', (b, (.12, .02, 0), (.14, .02, .03), d))], divisions=[4]),
    'leaf-left': line(c, e), 'leaf-right': line(d, f),
}
surface = build_surface('Turned panel', boundaries=edges, patches={
    'roll': (('root', False), ('roll-right', False),
             ('turn', False), ('roll-left', False)),
    'leaf': (('turn', False), ('leaf-right', False),
             ('free', False), ('leaf-left', False)),
})
shell = surface.modifiers.new('Thickness', 'SOLIDIFY')
shell.thickness, shell.offset = .002, -1
'''
        self.probe(recipe + """
surface.data.calc_loop_triangles()
patches = surface.data.attributes['refas_patch'].data
leaf = [t for t in surface.data.loop_triangles if patches[t.polygon_index].value == 1]
assert len(leaf) == 2 and len(surface.data.polygons) == 5
turn = set(group(surface, 'boundary:turn'))
assert len(turn) == 2
assert set(group(surface, 'patch:roll')) & set(group(surface, 'patch:leaf')) == turn
""")

    def test_opening_guide_shares_returns_and_keeps_a_seated_mount_after_reopen(self):
        self.probe(self.guide_recipe('Create surfaces from outlines and sections') + """
from mathutils import Vector

def observe():
    surround = bpy.data.objects['Folded window surround']
    foot = bpy.data.objects['Mounting foot']
    bm = bmesh.new(); bm.from_mesh(surround.data); bm.verts.ensure_lookup_table()
    for stem in ('mouth', 'face', 'shoulder', 'inset'):
        for i in range(6):
            selected = set(group(surround, 'boundary:'+stem+':'+str(i)))
            shared = [e for e in bm.edges if {v.index for v in e.verts} <= selected]
            assert len(shared) == len(selected)-1
            assert all(e.is_manifold and e.is_contiguous for e in shared)
            if stem == 'face' and i in (1,4):
                assert all(e.calc_face_angle() > .2 for e in shared)
    bm.free()
    a, b = Vector(outer[2]), Vector(outer[3])
    curve = [surround.data.vertices[i].co for i in group(surround,'boundary:outer:2')]
    assert max((p-a).cross(b-a).length/(b-a).length for p in curve) > .01
    bpy.context.view_layer.update()
    evaluated = surround.evaluated_get(bpy.context.evaluated_depsgraph_get())
    for x,y in ((0,0),(-.15,0),(.12,0),(.05,.10)):
        assert not evaluated.ray_cast(Vector((x,y,.5)),Vector((0,0,-1)),distance=1)[0]
    hit, point, normal, index = evaluated.ray_cast(Vector((-.15,0,-.025)),Vector((0,-1,0)),distance=.4)
    assert hit and -.19 < point.y < -.14
    assert .0005-1e-8 <= min((foot.matrix_world@v.co).z for v in foot.data.vertices) <= .0008+1e-8
    final = evaluated.to_mesh(); bm = bmesh.new(); bm.from_mesh(final)
    assert all(e.is_manifold and e.is_contiguous for e in bm.edges)
    assert bm.calc_volume(signed=True) > 0
    bm.free(); evaluated.to_mesh_clear()
    return surround

surround = observe()
connectivity = [tuple(p.vertices) for p in surround.data.polygons]
coordinates = [tuple(v.co) for v in surround.data.vertices]
stack = [(m.name,m.type) for m in surround.modifiers]
selected = group(surround,'boundary:mouth:5')
bpy.ops.wm.save_as_mainfile(filepath='opening.blend')
bpy.ops.wm.open_mainfile(filepath='opening.blend',load_ui=False,use_scripts=False)
surround = observe()
for index in selected:
    surround.data.vertices[index].co.x -= .018
surround.data.update()
observe()
assert [tuple(p.vertices) for p in surround.data.polygons] == connectivity
assert [(m.name,m.type) for m in surround.modifiers] == stack
assert all(tuple(v.co)==coordinates[v.index] for v in surround.data.vertices if v.index not in selected)
""")

    def test_section_guide_retains_broad_plane_break_and_local_curve_with_independent_wall(self):
        self.probe(self.guide_recipe('Interpolate corresponding sections') + """
from mathutils import Vector

# The large field stays planar despite a changing outline. A deliberately
# angled side meets it at the authored break; only the small return is curved.
planes = [f for f in panel.data.polygons
          if all(abs(panel.data.vertices[i].co.z-.32) < 1e-6 for i in f.vertices)]
assert sum(f.area for f in planes) > .7
assert all(not f.use_smooth and f.normal.z > .99999 for f in planes)
break_ids = set(group(panel, 'feature:break'))
bm = bmesh.new(); bm.from_mesh(panel.data); bm.edges.ensure_lookup_table()
break_edges = [e for e in bm.edges if all(v.index in break_ids for v in e.verts)]
assert break_edges and all(not e.smooth for e in break_edges)
assert all(e.is_manifold and .5 < e.calc_face_angle() < 1.3 for e in break_edges)
bm.free()
dimensions = []
for section in ('section:0', 'section:1', 'section:2'):
    ids = set(group(panel, section))
    row = [panel.data.vertices[i].co.copy() for i in ids]
    def feature(name):
        return panel.data.vertices[next(iter(ids & set(group(panel,'feature:'+name))))].co
    start, end, edge = feature('roll-start'), feature('roll-end'), feature('edge')
    roll = sorted((p for p in row if end.z-1e-6 <= p.z <= start.z+1e-6), key=lambda p:-p.z)
    chord = roll[-1] - roll[0]
    assert max((p-roll[0]).cross(chord).length/chord.length for p in roll) > .005
    dimensions.append((start.x-feature('break').x, start.z-end.z, end.z-edge.z))
assert all(max(row[k] for row in dimensions)-min(row[k] for row in dimensions) > .01
           for k in range(3)), 'section dimensions were copied between stations'
widths = [max(panel.data.vertices[i].co.x for i in group(panel, 'section:'+str(j)))
          for j in range(3)]
assert max(widths)-min(widths) > .1
assert any(f.use_smooth for f in panel.data.polygons)
assert all(not f.use_smooth for f in panel.data.polygons
           if any(i in set(group(panel,'feature:edge')) for i in f.vertices))

# Another part has a different profile family, rather than a scaled copy.
assert band.data != panel.data
assert len([g for g in band.vertex_groups if g.name.startswith('feature:')]) == 2
assert len([g for g in panel.vertex_groups if g.name.startswith('feature:')]) == 5
band_row = [band.data.vertices[i].co.copy() for i in group(band, 'section:0')]
assert max(p.z for p in band_row)-min(p.z for p in band_row) > .1

basis = [v.co.copy() for v in panel.data.vertices]
def evaluated():
    bpy.context.view_layer.update()
    obj = panel.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = obj.to_mesh()
    points = [v.co.copy() for v in mesh.vertices]
    bm = bmesh.new(); bm.from_mesh(mesh)
    assert all(e.is_manifold and e.is_contiguous for e in bm.edges)
    assert bm.calc_volume(signed=True) > 0
    bm.free(); obj.to_mesh_clear()
    return points

points = evaluated()
n = len(basis)
assert len(points) == 2*n
assert all((a-b).length < 1e-6 for a,b in zip(points[:n], basis))
distances = [(a-b).length for a,b in zip(points[:n], points[n:])]
assert all(abs(d-.012) < 1e-6 for d in distances)
for vertex, outer, inner in zip(panel.data.vertices, points[:n], points[n:]):
    assert (inner-outer).dot(vertex.normal) < 0

# Changing wall thickness leaves the broad field, break and local curve intact.
wall.thickness = .009
thinner = evaluated()
assert all((a-b).length < 1e-6 for a,b in zip(thinner[:n], basis))
assert max((a-b).length for a,b in zip(thinner[n:], points[n:])) > .0029
bpy.ops.wm.save_as_mainfile(filepath='section-guide.blend')
bpy.ops.wm.open_mainfile(filepath='section-guide.blend', load_ui=False, use_scripts=False)
panel = bpy.data.objects['Faceted cover']
assert panel.modifiers['Inward wall'].offset == -1
assert all((a-v.co).length < 1e-6 for a,v in zip(basis, panel.data.vertices))
assert any(e.use_edge_sharp for e in panel.data.edges)
assert any(f.use_smooth for f in panel.data.polygons)
assert any(not f.use_smooth for f in panel.data.polygons)
assert bpy.data.objects['Curved band'].modifiers['Band wall'].offset == -1
""")

    def test_guide_feature_edits_reopen_without_rebuilding_or_moving_outer_boundaries(self):
        record = '''
import json
from pathlib import Path

def snapshot():
    bpy.context.view_layer.update()
    result = {}
    for obj in bpy.context.scene.objects:
        row = dict(type=obj.type, matrix=[list(row) for row in obj.matrix_world],
                   parent=obj.parent.name if obj.parent else None,
                   properties=dict(obj.items()))
        if obj.type == 'MESH':
            mesh = obj.data
            row.update(data=mesh.name, coordinates=[list(v.co) for v in mesh.vertices],
                       edges=[list(e.vertices) for e in mesh.edges],
                       faces=[list(f.vertices) for f in mesh.polygons],
                       sharp=[e.use_edge_sharp for e in mesh.edges],
                       smooth=[f.use_smooth for f in mesh.polygons],
                       materials=[m.name for m in mesh.materials],
                       uv=[[uv.name,[list(v.uv) for v in uv.data]] for uv in mesh.uv_layers],
                       groups={g.name:[[v.index,w.weight] for v in mesh.vertices for w in v.groups
                                       if w.group == g.index] for g in obj.vertex_groups},
                       modifiers=[[getattr(m,key,None) for key in
                                   ('name','type','thickness','offset','width','segments')]
                                  for m in obj.modifiers])
        result[obj.name] = row
    return result
'''
        cases = [
            ('Interpolate corresponding sections', 'Faceted cover', 'feature:break'),
            ('Create surfaces from outlines and sections', 'Folded window surround',
             'boundary:shoulder:2'),
        ]
        for heading, name, selection in cases:
            with self.subTest(heading=heading):
                initialize = f'''
target = bpy.data.objects[{name!r}]
uv = target.data.uv_layers.new(name='Authored UV')
for i, point in enumerate(uv.data): point.uv = (i*.003, i*.007)
target.data.materials.append(bpy.data.materials.new('Retained finish'))
marker = bpy.data.objects.new('Unrelated native marker', None)
bpy.context.collection.objects.link(marker)
marker.location = (3, 2, 1)
marker['note'] = 'keep the native marker'
Path('feature-before.json').write_text(json.dumps(snapshot()))
bpy.ops.wm.save_as_mainfile(filepath='feature-edit.blend')
'''
                self.probe(self.guide_recipe(heading) + record + initialize)
                # A fresh Blender process has no construction variables or profile lists.
                self.probe("bpy.ops.wm.open_mainfile(filepath='feature-edit.blend',load_ui=False,use_scripts=False)\n"
                           + self.guide_recipe(heading, 1) + record + f'''
target = bpy.data.objects[{name!r}]
bm = bmesh.new(); bm.from_mesh(target.data)
assert all(e.is_contiguous for e in bm.edges if e.is_manifold)
assert all(f.area > 1e-8 for f in target.data.polygons)
bm.free()
bpy.ops.wm.save_as_mainfile(filepath='feature-edited.blend')
Path('feature-after.json').write_text(json.dumps(snapshot()))
''')
                before = json.loads((self.root / 'feature-before.json').read_text())
                after = json.loads((self.root / 'feature-after.json').read_text())
                selected = {i for i, weight in before[name]['groups'][selection] if weight > 0}
                old, new = before[name].pop('coordinates'), after[name].pop('coordinates')
                self.assertEqual(before, after, 'native topology, layers, modifiers or unrelated data changed')
                changed = {i for i, (a, b) in enumerate(zip(old, new))
                           if any(abs(x-y) > 1e-7 for x, y in zip(a, b))}
                if name == 'Faceted cover':
                    order = sorted(selected, key=lambda i: old[i][1])
                    self.assertEqual(changed, set(order[1:-1]))
                    for i, x in zip(order, (.20, .295, .39, .355, .32)):
                        self.assertAlmostEqual(new[i][0], x, places=6)
                        self.assertEqual(new[i][1:], old[i][1:])
                else:
                    self.assertEqual(changed, selected)
                    for i in selected:
                        self.assertAlmostEqual(new[i][0]-old[i][0], .025, places=6)
                        self.assertAlmostEqual(new[i][2]-old[i][2], .035, places=6)
                        self.assertEqual(new[i][1], old[i][1])
                self.assertTrue(changed)
                self.assertTrue(all(old[i] == new[i] for i in range(len(old)) if i not in changed))

    def test_native_relief_crosses_fold_and_preserves_outer_faces_and_adjacent_joint(self):
        setup = """
# Two sloping planes. The interior pair belongs to one recessed region.
xs, ys = (-2, -1, 0, 1, 2), (-2, -1, 1, 2)
verts = [(x, y, -.32 * abs(x)) for y in ys for x in xs]
faces = [(i, i+1, i+6, i+5) for y in range(3) for i in range(5*y, 5*y+4)]
mesh = bpy.data.meshes.new('Skin'); mesh.from_pydata(verts, [], faces); mesh.update()
host = bpy.data.objects.new('Housing', mesh); bpy.context.collection.objects.link(host)
pivot = bpy.data.objects.new('Hinge', None); bpy.context.collection.objects.link(pivot)
bpy.ops.mesh.primitive_cube_add(size=.25, location=(2.5, 0, 0))
cover = bpy.context.object; cover.parent = pivot
host.parent = pivot
face_indices, land_width, relief_depth = [5, 6], .18, -.16
def points(face):
    return tuple(tuple(mesh.vertices[i].co) for i in face.vertices)
outer = {points(f) for f in mesh.polygons if f.index not in face_indices}
rim = {tuple(mesh.vertices[i].co) for k in face_indices for i in mesh.polygons[k].vertices}
cover_data = [tuple(v.co) for v in cover.data.vertices]
"""
        verify = """
coords = [tuple(v.co) for v in mesh.vertices]
assert outer <= {points(f) for f in mesh.polygons}
assert len(mesh.polygons) == 18 and len(coords) == len(set(coords)) == 26
bm = bmesh.new(); bm.from_mesh(mesh)
rim_edges = [e for e in bm.edges if all(tuple(v.co) in rim for v in e.verts)]
# The original edge through the footprint is gone at the old elevation.
assert len(rim_edges) == 6 and all(e.is_manifold and e.is_contiguous for e in rim_edges)
assert all(e.is_boundary or (e.is_manifold and e.is_contiguous) for e in bm.edges)
assert all(f.calc_area() > 0 and f.normal.z > 0 for f in bm.faces)
bm.free()
# A vertical ray through each half reaches the recessed host, including near the bend.
bpy.context.view_layer.update()
for x in (-.55, .02, .55):
    ok, point, _, _ = host.ray_cast((x, 0, 1), (0, 0, -1))
    assert ok and point.z < -.32*abs(x) - .14
assert host.parent == pivot and cover.parent == pivot and cover.data != mesh
assert cover_data == [tuple(v.co) for v in cover.data.vertices]
for angle in (0, .35, .7):
    pivot.rotation_euler.z = angle
    bpy.context.view_layer.update()
    assert (cover.matrix_world.translation - host.matrix_world.translation).length > 2.49
"""
        self.probe(setup + self.guide_recipe('Shape a feature in the host faces') + verify)

    def test_curved_boundaries_native_edit_modifier_and_reopen(self):
        self.probe('''
bottom=sample_profile([('BEZIER',((0,0,0),(1/3,0,1),(2/3,0,1),(1,0,0)))],divisions=(8,))
top=tuple((x,1,z) for x,y,z in bottom)
left=sample_profile([('BEZIER',((0,0,0),(0,1/3,.5),(0,2/3,.5),(0,1,0)))],divisions=(8,))
right=tuple((1,y,z) for x,y,z in left)
obj=build_surface('Rolled',boundaries={'bottom':bottom,'right':right,'top':top[::-1],'left':left},
    patches={'face':(('bottom',False),('right',False),('top',True),('left',False))})
assert len(obj.data.vertices)==81 and len(obj.data.polygons)==64
for name,points in [('bottom',bottom),('right',right),('top',top[::-1]),('left',left)]:
    expected={struct.unpack('<3f',struct.pack('<3f',*p)) for p in points}
    assert {tuple(obj.data.vertices[i].co) for i in group(obj,'boundary:'+name)}==expected
center=next(v for v in obj.data.vertices if v.co.x==.5 and v.co.y==.5)
assert abs(center.co.z-1.125)<1e-7
center_index=center.index
center.co.z+=.125
sub=obj.modifiers.new('Native subdivision','SUBSURF');sub.levels=sub.render_levels=1
shell=obj.modifiers.new('Native thickness','SOLIDIFY');shell.thickness=.02
obj.shape_key_add(name='Basis')
key=obj.shape_key_add(name='Later native edit');key.data[center_index].co.z+=.25;key.value=.5
bpy.ops.wm.save_as_mainfile(filepath='surface-native.blend')
bpy.ops.wm.open_mainfile(filepath='surface-native.blend',load_ui=False,use_scripts=False)
obj=bpy.data.objects['Rolled']
assert [m.type for m in obj.modifiers]==['SUBSURF','SOLIDIFY']
assert abs(obj.data.vertices[center_index].co.z-1.25)<1e-7
assert obj.data.shape_keys.key_blocks['Later native edit'].value==.5
assert len(group(obj,'boundary:bottom'))==9
assert [v.value for v in obj.data.attributes['refas_patch'].data]==[0]*64
assert not bpy.app.handlers.depsgraph_update_post
''')

    def test_invalid_layout_native_precision_and_failed_creation_leave_no_data(self):
        self.probe('''
boundaries,patches=pair()
bad=dict(boundaries);bad['A-top']=line((0,1,.001),(1,1,0))
rejected(bad,patches)
bad=dict(boundaries);bad['A-top']=line((0,1,0),(1,1,0),3)
rejected(bad,patches)
wrong=dict(patches)
wrong['B']=(('B-top',False),('B-right',True),('B-bottom',False),('shared',True))
rejected(boundaries,wrong)
rejected(boundaries,{'A':patches['A'],'duplicate':patches['A']})
rejected(boundaries,patches,name='x'*64)
bad={k:tuple((x+2**27,y,z) for x,y,z in v) for k,v in boundaries.items()}
rejected(bad,patches)
bad=dict(boundaries);bad['A-left']=((0,0,0),(0,0,0),(0,1,0))
rejected(bad,patches)

# Force the final scene-link operation to fail, after real Blender datablocks
# and selections were prepared. Both new datablocks must be removed.
before=data_ids()
def fail_link(obj):raise RuntimeError('injected scene link failure')
real_bpy=sys.modules['bpy']
sys.modules['bpy']=SimpleNamespace(data=bpy.data,context=SimpleNamespace(
    scene=SimpleNamespace(collection=SimpleNamespace(objects=SimpleNamespace(link=fail_link)))))
try:
    try:build_surface('Failure',boundaries=boundaries,patches=patches)
    except RuntimeError as exc:assert str(exc)=='injected scene link failure'
    else:raise AssertionError('failure injection did not execute')
finally:sys.modules['bpy']=real_bpy
assert data_ids()==before
''')

    def test_sections_keep_uneven_feature_columns_and_caller_context(self):
        self.probe('''
bpy.ops.mesh.primitive_cube_add()
sentinel=bpy.context.object
bpy.ops.object.mode_set(mode='EDIT')
before=context();objects_before=set(bpy.data.objects)
obj=build_sections('Section panel',**section_args())
assert context()==before and len(sentinel.data.vertices)==8
assert set(bpy.data.objects)-objects_before=={obj}
assert obj.type=='MESH' and len(obj.data.vertices)==78 and len(obj.data.polygons)==60
assert not obj.modifiers and not obj.constraints and not obj.animation_data
assert 'crease_edge' not in obj.data.attributes and not any(p.use_smooth for p in obj.data.polygons)
assert [g.name for g in obj.vertex_groups]==['section:0','section:1','section:2',
    'feature:center','feature:crest','feature:channel','feature:outer']
for j,profile in enumerate(section_profiles()):
    expected=sample_profile(profile,divisions=(2,7,3))
    actual=group(obj,'section:'+str(j))
    assert len(actual)==13
    assert [tuple(obj.data.vertices[i].co) for i in actual]==[
        struct.unpack('<3f',struct.pack('<3f',*p)) for p in expected]
    for feature,column in zip(('center','crest','channel','outer'),(0,2,9,12)):
        shared=set(actual)&set(group(obj,'feature:'+feature))
        assert shared=={actual[column]}
    assert obj.data.vertices[actual[2]].co.z>obj.data.vertices[actual[9]].co.z
bm=bmesh.new();bm.from_mesh(obj.data);bm.verts.ensure_lookup_table()
for name in ('crest','channel'):
    rail=group(obj,'feature:'+name)
    assert len(rail)==6
    for a,b in zip(rail,rail[1:]):
        edge=bm.edges.get((bm.verts[a],bm.verts[b]))
        assert edge.is_manifold and edge.is_contiguous
bm.free()
# A coarse native cage remains available without hidden subdivisions.
args=section_args();args.update(profile_divisions=(1,1,1),section_divisions=(1,1),feature_names=())
coarse=build_sections('Coarse',**args)
assert len(coarse.data.vertices)==12 and len(coarse.data.polygons)==6
assert len(group(coarse,'feature:1'))==3 and not coarse.modifiers
assert context()==before
''')

    def test_pchip_uneven_columns_remain_editable_after_reopen(self):
        self.probe('''
build_sections('Shaped',interpolation='PCHIP',**section_args())
bpy.ops.wm.save_as_mainfile(filepath='pchip.blend')
bpy.ops.wm.open_mainfile(filepath='pchip.blend',load_ui=False,use_scripts=False)
obj=bpy.data.objects['Shaped']
verts=obj.data.vertices
assert len(verts)==78 and len(obj.data.polygons)==60
crest=group(obj,'feature:crest')
channel=group(obj,'feature:channel')
assert len(crest)==len(channel)==6
for j,row in enumerate((0,2,5)):
    section=group(obj,'section:'+str(j))
    assert (section[2],section[9])==(crest[row],channel[row])
# First crest interval has endpoint derivatives 97/140 and 0.
assert abs(verts[crest[1]].co.z-3371/11200)<1e-7
before=[tuple(verts[i].co) for i in channel]
for i in crest:
    verts[i].co.z+=.125
assert abs(verts[crest[1]].co.z-(3371/11200+.125))<1e-7
assert [tuple(verts[i].co) for i in channel]==before
''')

    def test_sections_native_feature_edit_save_reopen_without_helper(self):
        self.probe('''
obj=build_sections('Editable sections',**section_args())
material=bpy.data.materials.new('Retained paint');obj.data.materials.append(material)
uv=obj.data.uv_layers.new(name='Authored UV')
for i,loop in enumerate(uv.data):loop.uv=(i/300,(i%7)/7)
shell=obj.modifiers.new('Native wall','SOLIDIFY');shell.thickness=.005
obj.shape_key_add(name='Basis');key=obj.shape_key_add(name='Crest edit')
for i in group(obj,'feature:crest'):key.data[i].co.z+=.04
key.value=.5
assert not bpy.app.handlers.depsgraph_update_post
bpy.ops.wm.save_as_mainfile(filepath='sections-native.blend')
''')
        self.probe('''
import bpy, importlib.util
assert importlib.util.find_spec('surface_patch') is None
bpy.ops.wm.open_mainfile(filepath='sections-native.blend',load_ui=False,use_scripts=False)
obj=bpy.data.objects['Editable sections'];me=obj.data
assert len(bpy.context.scene.objects)==1
assert [m.type for m in obj.modifiers]==['SOLIDIFY']
assert abs(obj.modifiers[0].thickness-.005)<1e-8
assert me.materials[0].name=='Retained paint'
assert abs(me.uv_layers['Authored UV'].data[17].uv[0]-17/300)<1e-7
assert abs(me.uv_layers['Authored UV'].data[17].uv[1]-(17%7)/7)<1e-7
group_index=obj.vertex_groups['feature:crest'].index
crest={v.index for v in me.vertices if any(g.group==group_index for g in v.groups)}
basis=me.shape_keys.key_blocks['Basis'];key=me.shape_keys.key_blocks['Crest edit']
assert key.value==.5 and len(crest)==6
for i in range(len(me.vertices)):
    delta=key.data[i].co-basis.data[i].co
    assert abs(delta.z-(.04 if i in crest else 0))<1e-7
    assert delta.x==0 and delta.y==0
# The feature edit must also move the evaluated surface, not merely key data.
shell=obj.modifiers[0];shell.show_viewport=False
def evaluated_positions():
    bpy.context.view_layer.update()
    evaluated=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=evaluated.to_mesh()
    result=[tuple(v.co) for v in mesh.vertices]
    evaluated.to_mesh_clear()
    return result
key.value=0.0;base_positions=evaluated_positions()
key.value=1.0;edited_positions=evaluated_positions()
for i,(a,b) in enumerate(zip(base_positions,edited_positions)):
    assert a[:2]==b[:2] and abs(b[2]-a[2]-(.04 if i in crest else 0))<1e-7
shell.show_viewport=True
before=[tuple(loop.uv) for loop in me.uv_layers['Authored UV'].data]
bpy.ops.wm.save_as_mainfile(filepath='sections-edited.blend')
bpy.ops.wm.open_mainfile(filepath='sections-edited.blend',load_ui=False,use_scripts=False)
obj=bpy.data.objects['Editable sections']
assert obj.data.shape_keys.key_blocks['Crest edit'].value==1.0
assert before==[tuple(loop.uv) for loop in obj.data.uv_layers['Authored UV'].data]
assert not bpy.app.handlers.depsgraph_update_post
''', standalone=True)

    def test_sections_invalid_and_failed_link_leave_no_native_data(self):
        self.probe('''
bpy.ops.mesh.primitive_cube_add()
bpy.ops.object.mode_set(mode='EDIT')
def reject(args):
    before=data_ids()
    try:build_sections('Rejected',**args)
    except ValueError:pass
    else:raise AssertionError('invalid section surface was accepted')
    assert data_ids()==before
args=section_args();args['parameters']=(0,.3,.3);reject(args)
args=section_args();args['feature_names']=('a','b','c','a');reject(args)
args=section_args();args['sections'][1]=args['sections'][1][:-1];reject(args)
args=section_args();args['sections']=[
    [(kind,tuple((x+2**27,y,z) for x,y,z in points)) for kind,points in row]
    for row in args['sections']];reject(args)
# Correspondence reverses the second row: local quad validation catches its fold.
reject(dict(sections=[[('LINEAR',((0,0,0),(1,0,0)))],
                      [('LINEAR',((1,1,0),(0,1,0)))]],
            parameters=(0,1),profile_divisions=(1,),section_divisions=(1,)))
before=data_ids()
def fail_link(obj):raise RuntimeError('injected section link failure')
real_bpy=sys.modules['bpy']
sys.modules['bpy']=SimpleNamespace(data=bpy.data,context=SimpleNamespace(
    scene=SimpleNamespace(collection=SimpleNamespace(objects=SimpleNamespace(link=fail_link)))))
try:
    try:build_sections('Failure',**section_args())
    except RuntimeError as exc:assert str(exc)=='injected section link failure'
    else:raise AssertionError('failure injection did not execute')
finally:sys.modules['bpy']=real_bpy
assert data_ids()==before
''')


if __name__ == '__main__':
    unittest.main()
