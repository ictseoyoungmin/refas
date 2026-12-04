"""Paired native-cage edits, exercised in Blender from a copied skill."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


SKILL = Path(__file__).resolve().parents[1] / 'skills/refas'
BLENDER = os.environ.get('BLENDER_EXE') or shutil.which('blender')
SETUP = '''
import bpy, bmesh, math
from mathutils import Matrix, Vector
from unittest.mock import patch
import surface_patch
from surface_patch import build_lapped_shells, edit_lapped_shells
bpy.ops.wm.read_factory_settings(use_empty=True)

def pair():
    return build_lapped_shells('Cover', 'Seat',
        lip=[(x,0,0) for x in (0,1,2)],
        cover_rails=[[(x,-1,0) for x in (0,1,2)],[(x,-.5,0) for x in (0,1,2)]],
        seat_rails=[[(x,.5,-.24) for x in (0,1,2)],[(x,1,-.24) for x in (0,1,2)]],
        outward=(0,0,1),cover_thickness=.2,seat_thickness=.1,overlap=.2,clearance=.04)

def group(obj,name):
    key=obj.vertex_groups[name].index
    return [v.index for v in obj.data.vertices if any(g.group==key and g.weight>0 for g in v.groups)]

def world(obj,index):
    return obj.matrix_world @ obj.data.vertices[index].co

def near(a,b,tolerance=2e-6):
    assert (Vector(a)-Vector(b)).length<tolerance,(tuple(a),tuple(b))

def coords(obj):
    return tuple(tuple(v.co) for v in obj.data.vertices)

def context():
    active=bpy.context.view_layer.objects.active
    return (active.as_pointer() if active else None,
            tuple(o.as_pointer() for o in bpy.context.selected_objects),bpy.context.mode)

def state(obj):
    return (obj.as_pointer(),obj.data.as_pointer(),coords(obj),
        tuple(tuple(p.vertices) for p in obj.data.polygons),
        tuple(tuple(row) for row in obj.matrix_world),
        tuple((g.name,tuple((v.index,w.weight) for v in obj.data.vertices
              for w in v.groups if w.group==g.index)) for g in obj.vertex_groups),
        tuple((m.as_pointer(),m.name,m.type) for m in obj.modifiers),
        tuple(m.as_pointer() for m in obj.data.materials))

def reject(cover,seat,**kwargs):
    before=(state(cover),state(seat),context())
    try:edit_lapped_shells(cover,seat,**kwargs)
    except ValueError:pass
    else:raise AssertionError('invalid edit accepted: '+repr(kwargs))
    assert (state(cover),state(seat),context())==before
'''


@unittest.skipUnless(os.environ.get('REFAS_BLENDER_TESTS') == '1' and BLENDER,
                     'Set REFAS_BLENDER_TESTS=1 with Blender for native interface edits')
class ProductionInterfaceEditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='refas-interface-edit-')
        cls.root = Path(cls.temp.name)
        cls.skill = cls.root / 'copied-refas'
        shutil.copytree(SKILL, cls.skill, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def probe(self, code):
        script = self.root / (self.id().rsplit('.', 1)[-1]+'.py')
        script.write_text('import sys\nsys.path.insert(0, '+repr(str(self.skill / 'scripts/production'))+')\n'+SETUP+code)
        result = subprocess.run([BLENDER, '-b', '--factory-startup', '--threads', '1',
                                 '--python-exit-code', '1', '--python', str(script)],
                                cwd=self.root, capture_output=True, text=True, timeout=90,
                                env={**os.environ, 'PYTHONPATH':'', 'PYTHONDONTWRITEBYTECODE':'1'})
        self.assertEqual(result.returncode, 0, result.stdout[-6000:]+result.stderr[-6000:])

    def test_selected_native_interface_and_thickness_preserve_far_faces_and_attributes(self):
        self.probe('''
cover,seat=pair()
for obj in (cover,seat):
    obj.data.materials.append(bpy.data.materials.new(obj.name+' material'))
    uv=obj.data.uv_layers.new(name='Authored UV')
    for i,loop in enumerate(uv.data):loop.uv=(i/100,.25)
    flags=obj.data.attributes.new('Authored field','FLOAT','POINT')
    for i,item in enumerate(flags.data):item.value=i+.5
    bevel=obj.modifiers.new('Retained edge finish','BEVEL');bevel.width=.01
    obj['custom']='preserved'
old=[state(o) for o in (cover,seat)]
uvs=[tuple(tuple(p.uv) for p in o.data.uv_layers[0].data) for o in (cover,seat)]
fields=[tuple(p.value for p in o.data.attributes['Authored field'].data) for o in (cover,seat)]
before_context=context()
report=edit_lapped_shells(cover,seat,sections=[1],lip=[(1,.1,.05)],
    cover_thickness=.15,seat_thickness=.12,clearance=.025,overlap=.25)
assert report['status']=='changed' and report['sections']==[1]
near(world(cover,5),(1,.1,.05));near(world(cover,14),(1,.1,-.10))
near(world(seat,5),(1,.1,-.125))
expected=Vector((1,.1,-.125))+(Vector((1,-.5,0))-Vector((1,.1,.05))).normalized()*.25
near(world(seat,4),expected)
near(world(seat,17),(1,.1,-.245))
for obj,before,uv,field in zip((cover,seat),old,uvs,fields):
    now=state(obj)
    assert now[:2]==before[:2] and now[3:]==before[3:]
    assert tuple(tuple(p.uv) for p in obj.data.uv_layers[0].data)==uv
    assert tuple(p.value for p in obj.data.attributes['Authored field'].data)==field
    assert obj['custom']=='preserved'
    untouched=set(range(len(obj.data.vertices)))-set(group(obj,'section:1'))
    assert all(tuple(obj.data.vertices[i].co)==before[2][i] for i in untouched)
assert coords(cover)[3:5]==old[0][2][3:5]
assert coords(seat)[6:8]==old[1][2][6:8]
assert context()==before_context
assert edit_lapped_shells(cover,seat)['status']=='no-effect'
''')

    def test_world_dimensions_with_independent_nonuniform_parents(self):
        self.probe('''
cover,seat=pair()
for index,obj in enumerate((cover,seat)):
    saved=[v.co.copy() for v in obj.data.vertices]
    parent=bpy.data.objects.new('Parent'+str(index),None);bpy.context.scene.collection.objects.link(parent)
    parent.location=(2-index,-3+index,1)
    parent.rotation_euler=(.1+index*.1,-.3,.2)
    parent.scale=(1.2,.8,1.4)
    obj.parent=parent
    obj.location=(.1,.2,-.1);obj.rotation_euler=(.2,-.1,.1)
    obj.scale=(.7+index*.2,1.6,1.1)
    bpy.context.view_layer.update()
    inverse=obj.matrix_world.inverted()
    for v,p in zip(obj.data.vertices,saved):v.co=inverse @ p
    obj.data.update()
before=[state(o) for o in (cover,seat)]
report=edit_lapped_shells(cover,seat,lip=[(0,.05,.03),(1,.12,.08),(2,.07,.05)],
    cover_thickness=[.14,.16,.18],seat_thickness=.09,clearance=[.02,.025,.03],tolerance=2e-5)
assert report['maxInterfaceError']<2e-5
for s,(ct,gap) in enumerate(zip((.14,.16,.18),(.02,.025,.03))):
    upper=world(cover,s*3+2);lower=world(cover,s*3+11);receiver=world(seat,s*4+1)
    near(upper-lower,(0,0,ct),3e-6)
    near(lower-receiver,(0,0,gap),3e-6)
for obj,old in zip((cover,seat),before):
    assert state(obj)[:2]==old[:2] and state(obj)[3:]==old[3:]
''')

    def test_varying_outward_directions_and_subset_order(self):
        self.probe('''
cover,seat=pair()
normals=[Vector((0,.12,1)).normalized(),Vector((0,-.08,1)).normalized()]
report=edit_lapped_shells(cover,seat,sections=[2,0],
    lip=[(2,.05,.02),(0,.08,.03)],outward=normals,
    cover_thickness=[.11,.13],seat_thickness=.08,clearance=[.035,.025])
for s,n,t,g in zip((2,0),normals,(.11,.13),(.035,.025)):
    near(world(cover,s*3+2)-world(cover,s*3+11),n*t)
    near(world(cover,s*3+11)-world(seat,s*4+1),n*g)
assert report['sections']==[2,0]
''')

    def test_saved_pair_and_native_exterior_edit_need_no_rebuild_state(self):
        self.probe('''
cover,seat=pair()
# Move a remote exterior point and its own inner partner as a normal cage edit.
for i in (0,9):cover.data.vertices[i].co.z+=.025
cover.data.update()
for obj in (cover,seat):
    for key in list(obj.keys()):del obj[key]
bpy.ops.wm.save_as_mainfile(filepath=str(__import__('pathlib').Path('saved-pair.blend').resolve()))
bpy.ops.wm.open_mainfile(filepath=bpy.data.filepath)
cover,seat=bpy.data.objects['Cover'],bpy.data.objects['Seat']
old=(coords(cover),coords(seat))
report=edit_lapped_shells(cover,seat,sections=[2],clearance=.075)
assert coords(cover)==old[0]
near(world(cover,17)-world(seat,9),(0,0,.075))
assert tuple(cover.data.vertices[0].co)==old[0][0]
assert report['status']=='changed'
''')

    def test_invalid_dimensions_folds_and_precision_reject_both_unchanged(self):
        self.probe('''
cover,seat=pair()
for kwargs in [dict(sections=[]),dict(sections=[1,1]),dict(sections=[True]),dict(sections=[-1]),
    dict(sections=[1],lip=[(1,0,0),(2,0,0)]),dict(clearance=-.1),dict(overlap=.7),
    dict(cover_thickness=0),dict(seat_thickness=float('inf')),dict(outward=(0,0,0)),
    dict(outward=(1,0,0)),dict(outward=(0,0,-1)),
    dict(sections=[1],lip=[(1,-2,0)]),dict(sections=[1],lip=[(1,float('nan'),0)]),
    dict(sections=[1],lip=[(1,1e100,0)]),dict(clearance=1e-50),dict(tolerance=10**500)]:
    reject(cover,seat,**kwargs)
''')

    def test_realized_dimensions_include_accumulated_endpoint_error(self):
        self.probe('''
cover,seat=pair()
before=(state(cover),state(seat),context())
report=edit_lapped_shells(cover,seat,cover_thickness=.2,clearance=.04,tolerance=1e-8)
gap=cover.data.vertices[11].co.z-seat.data.vertices[1].co.z
error=abs(gap-.04)
assert 6e-9<error<1e-8
assert report['maxInterfaceError']>=error
assert report['status']=='no-effect'
assert (state(cover),state(seat),context())==before
# Each stored endpoint is within 6e-9, but their realized gap is not.
reject(cover,seat,cover_thickness=.2,clearance=.04,tolerance=6e-9)
report=edit_lapped_shells(cover,seat,cover_thickness=.2,seat_thickness=.1,
    overlap=.2,clearance=.04,tolerance=1e-7)
errors=[abs(gap-.04)]
for obj,width,size,thickness in ((cover,3,9,.2),(seat,4,12,.1)):
    for index in range(size):
        errors.append(abs(obj.data.vertices[index].co.z-obj.data.vertices[index+size].co.z-thickness))
for s in range(3):
    errors.append(abs(seat.data.vertices[s*4+1].co.y-seat.data.vertices[s*4].co.y-.2))
assert report['maxInterfaceError']>=max(errors)
''')

    def test_incompatible_layout_shape_keys_and_reflections_reject(self):
        self.probe('''
cover,seat=pair()
cover.scale.x=-1;bpy.context.view_layer.update();reject(cover,seat,clearance=.1)
cover.scale.x=0;bpy.context.view_layer.update();reject(cover,seat,clearance=.1)
cover.scale.x=1;bpy.context.view_layer.update()
duplicate=cover.copy();bpy.context.scene.collection.objects.link(duplicate)
reject(cover,seat,clearance=.1);bpy.data.objects.remove(duplicate,do_unlink=True)
cover.shape_key_add(name='Basis');reject(cover,seat,clearance=.1);cover.shape_key_clear()
group_obj=cover.vertex_groups['interface:lip'];group_obj.remove([2])
reject(cover,seat,clearance=.1);group_obj.add([2],1,'REPLACE')
bm=bmesh.new();bm.from_mesh(cover.data);bm.faces.ensure_lookup_table()
bm.faces[0].normal_flip();bm.to_mesh(cover.data);bm.free()
reject(cover,seat,clearance=.1)
''')

    def test_update_failure_restores_both_original_cages(self):
        self.probe('''
cover,seat=pair()
before=(state(cover),state(seat),context())
def fail_after_update(a,b):
    a.data.update();b.data.update();bpy.context.view_layer.update()
    raise RuntimeError('injected update failure')
try:
    with patch.object(surface_patch,'_refresh_interface',fail_after_update):
        edit_lapped_shells(cover,seat,sections=[1],lip=[(1,.1,.05)],clearance=.06)
except RuntimeError:pass
else:raise AssertionError('injected failure not raised')
assert (state(cover),state(seat),context())==before
''')

    def test_cyclic_strip_edit_preserves_open_center_and_topology(self):
        self.probe('''
angles=[i*math.pi/2 for i in range(4)]
rail=lambda r,z:[(r*math.cos(a),r*math.sin(a),z) for a in angles]
cover,seat=build_lapped_shells('Ring cover','Ring seat',lip=rail(1.2,0),
    cover_rails=[rail(.8,0)],seat_rails=[rail(1.5,-.12)],outward=(0,0,1),
    cover_thickness=.1,seat_thickness=.08,clearance=.02,overlap=.15,cyclic=True)
before=[state(o) for o in (cover,seat)]
edit_lapped_shells(cover,seat,sections=[0],lip=[(1.25,0,.015)],clearance=.03)
for obj,old in zip((cover,seat),before):
    assert state(obj)[3:]==old[3:]
    bm=bmesh.new();bm.from_mesh(obj.data)
    assert all(e.is_manifold and e.is_contiguous for e in bm.edges)
    assert bm.calc_volume(signed=True)>0
    bm.free()
assert not cover.ray_cast(Vector((0,0,1)),Vector((0,0,-1)))[0]
''')


if __name__ == '__main__':
    unittest.main()
