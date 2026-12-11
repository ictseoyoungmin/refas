"""Native receiving passages and nested rigid controls from a copied skill."""
from __future__ import annotations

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
from mathutils import Matrix, Vector, Euler
from joint import cut_axial_passage, check_axial_fit, check_axial_stop, bind_joint
bpy.ops.wm.read_factory_settings(use_empty=True)

def box(name, lo=(-.2,-.06,-.16), hi=(.2,.06,.16), location=(0,0,0)):
    vertices=[(x,y,z) for z in (lo[2],hi[2]) for x,y in
              [(lo[0],lo[1]),(hi[0],lo[1]),(hi[0],hi[1]),(lo[0],hi[1])]]
    data=bpy.data.meshes.new(name+' mesh')
    data.from_pydata(vertices,[],[(3,2,1,0),(4,5,6,7),(0,1,5,4),
                                  (1,2,6,5),(2,3,7,6),(3,0,4,7)])
    data.update()
    obj=bpy.data.objects.new(name,data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location=location
    return obj

def empty(name):
    obj=bpy.data.objects.new(name,None)
    bpy.context.scene.collection.objects.link(obj)
    return obj

def ids():
    return (tuple(o.as_pointer() for o in bpy.data.objects),
            tuple(m.as_pointer() for m in bpy.data.meshes))

def cage(obj):
    if obj.type!='MESH':return None
    return (obj.data.as_pointer(),tuple(tuple(v.co) for v in obj.data.vertices),
            tuple(tuple(p.vertices) for p in obj.data.polygons),
            tuple((uv.name,tuple(tuple(v.uv) for v in uv.data)) for uv in obj.data.uv_layers),
            tuple(m.as_pointer() if m else None for m in obj.data.materials),
            tuple((g.name,tuple((v.index,w.weight) for v in obj.data.vertices
                               for w in v.groups if w.group==g.index)) for g in obj.vertex_groups),
            tuple(v.value for v in obj.data.attributes['Author field'].data)
            if 'Author field' in obj.data.attributes else None)

def features(obj):
    return tuple((m.as_pointer(),m.name,m.type,m.show_viewport,m.show_render,
                  getattr(m,'operation',None),getattr(m,'object',None),m.is_active) for m in obj.modifiers)

def state(objects):
    bpy.context.view_layer.update()
    return (ids(),tuple((o.as_pointer(),cage(o),features(o),o.parent,
                        tuple(tuple(row) for row in o.matrix_parent_inverse),
                        tuple(tuple(row) for row in o.matrix_basis),
                        o.hide_render,o.display_type,dict(o.items())) for o in objects))

def close_matrix(a,b,tolerance=5e-6):
    error=max(abs(a[i][j]-b[i][j]) for i in range(4) for j in range(4))
    assert error<tolerance,(error,a,b)

def local_points(obj):
    evaluated=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=evaluated.to_mesh()
    result=[v.co.copy() for v in mesh.vertices]
    evaluated.to_mesh_clear()
    return result

def local_distance(a,b):
    return max(max(min((p-q).length for q in b) for p in a),
               max(min((q-p).length for p in a) for q in b))

def ray(obj,origin,direction):
    evaluated=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    inverse=evaluated.matrix_world.inverted()
    hit,point,normal,index=evaluated.ray_cast(inverse@Vector(origin),
        (inverse.to_3x3()@Vector(direction)).normalized(),distance=10)
    return hit,evaluated.matrix_world@point

def rotation(center,axis,angle):
    return Matrix.Translation(center)@Matrix.Rotation(angle,4,Vector(axis).normalized())@Matrix.Translation(-Vector(center))

def rejected(call,objects,word=None):
    before=state(objects)
    try:call()
    except ValueError as error:
        if word is not None:assert word in str(error),str(error)
    else:raise AssertionError('invalid native joint operation was accepted')
    assert state(objects)==before
'''


@unittest.skipUnless(os.environ.get('REFAS_BLENDER_TESTS') == '1' and BLENDER,
                     'Set REFAS_BLENDER_TESTS=1 with Blender for native joint regressions')
class ProductionJointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='refas-joint-')
        cls.root = Path(cls.temp.name)
        cls.skill = cls.root / 'copied-refas'
        shutil.copytree(SKILL, cls.skill, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def probe(self, code):
        script = self.root / (self.id().rsplit('.', 1)[-1] + '.py')
        script.write_text('import sys\nsys.path.insert(0, ' + repr(str(self.skill / 'scripts/production'))
                          + ')\n' + SETUP + code)
        result = subprocess.run([BLENDER, '-b', '--factory-startup', '--threads', '2',
                                 '--python-exit-code', '1', '--python', str(script)],
                                cwd=self.root, capture_output=True, text=True, timeout=120,
                                env={**os.environ, 'PYTHONPATH':'', 'PYTHONDONTWRITEBYTECODE':'1',
                                     'OMP_NUM_THREADS':'2', 'OPENBLAS_NUM_THREADS':'2'})
        self.assertEqual(result.returncode, 0, result.stdout[-6500:] + result.stderr[-6500:])

    def test_complete_passage_preserves_cages_and_cuts_move_rigidly(self):
        self.probe('''
assembly=empty('Assembly')
assembly.matrix_world=Matrix.Translation((1.3,-.7,.4))@Euler((.2,-.3,.4)).to_matrix().to_4x4()
receivers=[box(name,location=(0,y,0)) for name,y in
           [('Near receiver',-.27),('Independent hub',0),('Far receiver',.27),('Extra casing',.42)]]
for i,obj in enumerate(receivers):
    obj.parent=assembly
    # Independent exterior edits and native data must survive the receiving cut.
    obj.data.vertices[6].co.x+=.035*(i+1)
    obj.data.update()
    uv=obj.data.uv_layers.new(name='Paint UV')
    for n,item in enumerate(uv.data):item.uv=(n*.013,i*.1)
    obj.data.materials.append(bpy.data.materials.new(obj.name+' paint'))
    obj.vertex_groups.new(name='Exterior selection').add([0,3,7],.7,'REPLACE')
    field=obj.data.attributes.new('Author field','FLOAT','POINT')
    for n,item in enumerate(field.data):item.value=n+.25
    bevel=obj.modifiers.new('Finish','BEVEL');bevel.width=.003;bevel.segments=2
    obj.modifiers.new('Normals','WEIGHTED_NORMAL')
bpy.context.view_layer.update()
before=[cage(obj) for obj in receivers]
origin=assembly.matrix_world.translation.copy()
axis=assembly.matrix_world.to_3x3()@Vector((0,1,0))
cutters=cut_axial_passage('Wheel axle',receivers=receivers,origin=origin,axis=axis,
                         radius=.035,span=(-.55,.55),segments=48)
assert [cage(obj) for obj in receivers]==before
assert len(set(cutters))==4
for obj,cutter in zip(receivers,cutters):
    assert cutter.parent==obj and cutter['refas_role']=='construction' and cutter.hide_render
    assert obj.modifiers[0].object==cutter and [m.name for m in obj.modifiers]==['Wheel axle','Finish','Normals']
    assert not ray(obj,origin-axis,axis)[0]
    assert ray(obj,origin-axis+assembly.matrix_world.to_3x3()@Vector((.08,0,0)),axis)[0]
# The inscribed bore radius survives the finite polygon, at a facet midpoint.
hub=receivers[1]
cutter=cutters[1]
radial=cutter.matrix_world.to_3x3()@Vector((math.cos(math.pi/48),math.sin(math.pi/48),0))
hit,wall=ray(hub,origin,radial)
assert hit and (wall-origin).length>=.035-2e-6
fixed=[receivers[i] for i in (0,2,3)]
fixed_world={obj:obj.matrix_world.copy() for obj in fixed}
points=local_points(hub)
control=bind_joint('Wheel spin',moving=[hub],fixed=fixed,origin=origin,axis=axis)
control.rotation_euler.z=math.radians(17)
bpy.context.view_layer.update()
assert local_distance(points,local_points(hub))<3e-6
assert [cage(obj) for obj in receivers]==before
for obj,world in fixed_world.items():close_matrix(obj.matrix_world,world)
assert cutter.parent==hub and control.parent.type=='EMPTY'
''')

    def test_native_passage_reopen_and_revision_reuses_ids_and_data(self):
        self.probe('''
receivers=[box('Receiver A',location=(0,-.2,0)),box('Receiver B',location=(0,.2,0))]
cutters=cut_axial_passage('Pin bore',receivers=receivers,origin=(0,0,0),axis=(0,1,0),radius=.035,span=(-.4,.4))
for cutter in cutters:
    uv=cutter.data.uv_layers.new(name='Cutter UV')
    for i,value in enumerate(uv.data):value.uv=(.2,i*.001)
bpy.ops.wm.save_as_mainfile(filepath='joint-passage.blend')
bpy.ops.wm.open_mainfile(filepath='joint-passage.blend',load_ui=False,use_scripts=False)
receivers=[bpy.data.objects[name] for name in ('Receiver A','Receiver B')]
cutters=[obj.modifiers['Pin bore'].object for obj in receivers]
identities=[(obj.as_pointer(),obj.data.as_pointer(),obj.modifiers['Pin bore'].as_pointer(),
             cutter.as_pointer(),cutter.data.as_pointer()) for obj,cutter in zip(receivers,cutters)]
before=[cage(obj) for obj in receivers]
uvs=[tuple(tuple(p.uv) for p in c.data.uv_layers[0].data) for c in cutters]
revised=cut_axial_passage('Pin bore',receivers=receivers,origin=(.012,0,.005),axis=(0,1,0),radius=.044,span=(-.45,.45))
assert list(revised)==cutters and [cage(obj) for obj in receivers]==before
assert identities==[(obj.as_pointer(),obj.data.as_pointer(),obj.modifiers['Pin bore'].as_pointer(),
                     cutter.as_pointer(),cutter.data.as_pointer()) for obj,cutter in zip(receivers,cutters)]
assert uvs==[tuple(tuple(p.uv) for p in c.data.uv_layers[0].data) for c in cutters]
for obj in receivers:assert not ray(obj,(.012,-1,.005),(0,1,0))[0]
rejected(lambda:cut_axial_passage('Pin bore',receivers=receivers,origin=(0,0,0),axis=(0,1,0),
                                radius=.04,span=(-.45,.45),segments=48),receivers+cutters,'unchanged segments')
''')

    def test_late_native_failure_rolls_back_new_and_revised_passages(self):
        self.probe('''
large=box('Large receiver',(-.2,-.06,-.2),(.2,.06,.2),location=(0,-.2,0))
small=box('Small receiver',(-.1,-.06,-.1),(.1,.06,.1),location=(0,.2,0))
for obj in (large,small):
    finish=obj.modifiers.new('Finish','BEVEL');finish.width=.001
receivers=[large,small]
# The first Boolean works. The second actually cuts the small square receiver
# into four disconnected corners, so the full-operation postcheck must roll back.
rejected(lambda:cut_axial_passage('Passage',receivers=receivers,origin=(0,0,0),axis=(0,1,0),
                                radius=.105,span=(-.4,.4)),receivers,'splits')
cutters=list(cut_axial_passage('Passage',receivers=receivers,origin=(0,0,0),axis=(0,1,0),radius=.035,span=(-.4,.4)))
cutters[0].display_type='SOLID';cutters[0].hide_render=False;cutters[0]['refas_role']='inspection'
# Successful earlier boolean_form calls reset presentation as well as geometry;
# a later failure must restore those values and the existing modifier identities.
rejected(lambda:cut_axial_passage('Passage',receivers=receivers,origin=(0,0,0),axis=(0,1,0),
                                radius=.105,span=(-.45,.45)),receivers+cutters,'splits')
''')

    def test_short_span_or_absent_receiving_material_never_leaves_a_partial_cut(self):
        self.probe('''
near=box('Near',location=(0,-.3,0));far=box('Far',location=(0,.3,0))
receivers=[near,far]
args=dict(receivers=receivers,origin=(0,0,0),axis=(0,1,0),radius=.03,span=(-.5,.5))
rejected(lambda:cut_axial_passage('Short',**{**args,'span':(-.34,.34)}),receivers,'span')
far.location.x=.7;bpy.context.view_layer.update()
rejected(lambda:cut_axial_passage('Miss',**args),receivers,'miss')
far.location.x=0;bpy.context.view_layer.update()
rejected(lambda:cut_axial_passage('Repeated',**{**args,'receivers':[near,near]}),receivers,'repeated')
rejected(lambda:cut_axial_passage('Finish',**{**args,'before':'Missing'}),receivers,'before')
''')

    def test_radial_fit_measures_oblique_solid_and_hollow_shafts_after_reopen(self):
        self.probe('''
import json
base=empty('Assembly')
base.matrix_world=Matrix.Translation((1.3,-.7,.4))@Euler((.2,-.3,.4)).to_matrix().to_4x4()
receiver=box('Tilted plate')
receiver.parent=base
receiver.rotation_euler.z=.41
finish=receiver.modifiers.new('Finish','BEVEL');finish.width=.001;finish.segments=2
bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=.03,depth=.25,rotation=(math.pi/2,0,0))
shaft=bpy.context.object
shaft.name='Pipe'
shaft.parent=base
bpy.context.view_layer.update()
axis=base.matrix_world.to_3x3()@Vector((0,1,0))
datum=dict(origin=tuple(base.matrix_world.translation),axis=tuple(2*axis))
cut_axial_passage('Plate bore',receivers=[receiver],radius=.035,span=(-.3,.3),**datum)
options=dict(**datum,stations=(-.032,0,.032),clearance=(.0048,.0053))
before=state([shaft,receiver,base])
solid=check_axial_fit(shaft,receiver,**options)
assert state([shaft,receiver,base])==before
assert solid['sample_count']==183 and .00499<solid['min_clearance']<=solid['max_clearance']<.00510,solid
json.dumps(solid,allow_nan=False)
cut_axial_passage('Lumen',receivers=[shaft],radius=.018,span=(-.2,.2),**datum)
bpy.ops.wm.save_as_mainfile(filepath='fit.blend')
bpy.ops.wm.open_mainfile(filepath='fit.blend',load_ui=False,use_scripts=False)
shaft,receiver=[bpy.data.objects[name] for name in ('Pipe','Tilted plate')]
before=state([shaft,receiver])
fit=check_axial_fit(shaft,receiver,**options,samples=63)
assert fit['sample_count']==189 and .00499<fit['min_clearance']<=fit['max_clearance']<.00510,fit
assert state([shaft,receiver])==before
''')

    def test_default_fit_catches_interference_between_aligned_sample_rays(self):
        self.probe('''
bpy.ops.mesh.primitive_cube_add(size=.1)
plate=bpy.context.object
bpy.ops.mesh.primitive_cylinder_add(vertices=32,radius=.03,depth=.2,rotation=(0,0,math.pi/32))
shaft=bpy.context.object
datum=dict(origin=(0,0,0),axis=(0,0,1))
cut_axial_passage('Bore',receivers=[plate],radius=.02995,span=(-.1,.1),segments=32,**datum)
# Every shaft corner crosses a bore flat, but 32 equally spaced probes can miss all of them.
rejected(lambda:check_axial_fit(shaft,plate,**datum,stations=(-.03,.03),clearance=(0,.0004)),
         [plate,shaft],'interference')
''')

    def test_radial_fit_rejects_facade_short_reach_offset_and_interference(self):
        self.probe('''
plate=box('Uncut backing')
sleeve=box('Sleeve',location=(0,-.1,0),lo=(-.08,-.03,-.08),hi=(.08,.03,.08))
bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=.03,depth=.4,rotation=(math.pi/2,0,0))
shaft=bpy.context.object
datum=dict(origin=(0,0,0),axis=(0,1,0))
options=dict(**datum,stations=(-.04,.04),clearance=(0,.006))
cut_axial_passage('Sleeve bore',receivers=[sleeve],radius=.035,span=(-.25,.25),**datum)
check_axial_fit(shaft,sleeve,**{**options,'stations':(-.11,-.09)})
def fail(word,**change):
    rejected(lambda:check_axial_fit(shaft,plate,**{**options,**change}),[plate,shaft,sleeve],word)
# A working decorative sleeve cannot clear a blocked plate behind it.
fail('station -0.04, angle 0°: missing inward receiver wall')
cut_axial_passage('Real bore',receivers=[plate],radius=.035,span=(-.25,.25),**datum)
check_axial_fit(shaft,plate,**options)
fail('clearance',clearance=(.0055,.008))
shaft.location.y=-.18
fail('station 0.04, angle 0°: missing outer shaft wall')
shaft.location=(.002,0,0)
fail('radial clearance')
shaft.location=(0,0,0)
shaft.scale.x=1.3
fail('interference')
shaft.scale.x=1
# An open edge on the bearing land leaves no surrounding wall on one side.
for v in plate.data.vertices:
    if v.co.x>0:v.co.x=.025
plate.data.update()
fail('missing inward receiver wall')
''')

    def test_radial_fit_rejects_invalid_or_unresolved_probes(self):
        self.probe('''
plate=box('Plate')
bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=.03,depth=.3,rotation=(math.pi/2,0,0))
shaft=bpy.context.object
datum=dict(origin=(0,0,0),axis=(0,1,0))
options=dict(**datum,stations=(-.03,.03),clearance=(0,.006))
cutter,=cut_axial_passage('Bore',receivers=[plate],radius=.035,span=(-.2,.2),**datum)
for change in (dict(samples=True),dict(samples=1),dict(samples=4.5),dict(samples=257),
               dict(stations=(0,)),dict(stations=(0,0)),dict(stations=(0,1e-10)),
               dict(stations=(1,float('nan'))),dict(axis=(0,0,0)),
               dict(clearance=(-.01,.02)),dict(clearance=(0,0)),dict(clearance=(0,float('inf')))):
    rejected(lambda:check_axial_fit(shaft,plate,**{**options,**change}),[plate,shaft])
rejected(lambda:check_axial_fit(cutter,plate,**options),[plate,cutter],'visible asset')
rejected(lambda:check_axial_fit(shaft,shaft,**options),[shaft],'repeated')
fit=check_axial_fit(shaft,plate,**options)
rejected(lambda:check_axial_fit(shaft,plate,**{**options,'clearance':(0,fit['max_clearance']+1e-9)}),
         [plate,shaft],'unresolved')
''')

    def test_axial_stop_measures_both_oblique_annular_faces_after_reopen(self):
        self.probe('''
import json
base=empty('Carrier')
base.matrix_world=Matrix.Translation((.2,-.4,.8))@Euler((.2,-.3,.4)).to_matrix().to_4x4()
parts=[box(n,location=(0,y,0)) for n,y in [('Hub',0),('Left',-.1202),('Right',.1203)]]
for obj in parts:obj.parent=base
bpy.context.view_layer.update()
axis=base.matrix_world.to_3x3()@Vector((0,1,0))
datum=dict(origin=tuple(base.matrix_world.translation),axis=tuple(3*axis))
cut_axial_passage('Through',receivers=parts,radius=.02,span=(-.25,.25),**datum)
for frame,y in [(1,.1203),(7,.124),(13,.1203)]:
    parts[2].location.y=y
    parts[2].keyframe_insert('location',index=1,frame=frame)
bpy.ops.wm.save_as_mainfile(filepath='stop.blend')
bpy.ops.wm.open_mainfile(filepath='stop.blend',load_ui=False,use_scripts=False)
hub,left,right=parts=[bpy.data.objects[name] for name in ('Hub','Left','Right')]
options=dict(origin=datum['origin'],radii=(.04,.09),clearance=(.00012,.00038))
scene=bpy.context.scene
for frame in (1,7,13):
    scene.frame_set(frame)
    before=state(parts)
    a=check_axial_stop(hub,left,axis=-axis,**options)
    assert a['sample_count']==122 and .000199<a['min_clearance']<=a['max_clearance']<.000201,a
    json.dumps(a,allow_nan=False)
    if frame==7:
        rejected(lambda:check_axial_stop(hub,right,axis=axis,**options),parts,'axial clearance')
    else:
        b=check_axial_stop(hub,right,axis=5*axis,**options,samples=64)
        assert b['sample_count']==128 and .000299<b['min_clearance']<=b['max_clearance']<.000301,b
    assert scene.frame_current==frame and state(parts)==before
rejected(lambda:check_axial_stop(hub,right,axis=axis,**{**options,'radii':(.01,)}),parts,'hub face')
''')

    def test_axial_stop_rejects_unsupported_and_interfering_faces(self):
        self.probe('''
hub=box('Hub')
stop=box('Stop',location=(0,.1203,0))
options=dict(origin=(0,0,0),axis=(0,1,0),radii=(.05,),clearance=(0,.0004))
def fail(word,**change):
    rejected(lambda:check_axial_stop(hub,stop,**{**options,**change}),[hub,stop],word)
fit=check_axial_stop(hub,stop,**options)
fail('unresolved',clearance=(0,fit['max_clearance']+1e-9))
fail('missing opposing stop face',axis=(0,-1,0))
fail('hub face',origin=(0,-.061,0))
stop.location.x=-.16
fail('radius 0.05, angle 0°: missing opposing stop face')
stop.location=(0,.119,0)
fail('axial clearance')
stop.location.y=.12
fail('axial clearance')
stop.location.y=.1203
stop.rotation_euler.z=.006
fail('axial clearance')
''')

    def test_axial_stop_rejects_invalid_inputs(self):
        self.probe('''
hub=box('Hub')
stop=box('Stop',location=(0,.1203,0))
options=dict(origin=(0,0,0),axis=(0,1,0),radii=(.05,),clearance=(0,.0004))
for change in [dict(radii=r) for r in (None,(),(0,),(-.1,),(.04,.04),(.04,.040000001),
                                         (True,),(float('inf'),),(float('nan'),))]+[
        dict(axis=(0,0,0)),dict(clearance=None),dict(samples=False),dict(samples=257)]:
    rejected(lambda:check_axial_stop(hub,stop,**{**options,**change}),[hub,stop])
rejected(lambda:check_axial_stop(hub,hub,**options),[hub],'repeated')
stop.hide_render=True
rejected(lambda:check_axial_stop(hub,stop,**options),[hub,stop],'visible asset')
''')

    def test_nested_spin_steering_and_oblique_slider_with_native_limits(self):
        self.probe('''
chassis=box('Chassis',location=(-.7,0,1))
upper=box('Upper fork',location=(.1,0,.8))
lower=box('Lower fork',location=(.22,0,.35))
wheel=box('Wheel',(-.13,-.04,-.13),(.13,.04,.13),location=(.3,0,.2))
bpy.context.view_layer.update()
original={obj:obj.matrix_world.copy() for obj in (chassis,upper,lower,wheel)}
wheel_center=(.3,0,.2);wheel_axis=(0,1,0)
travel_axis=Vector((.3,0,.95)).normalized();steer_axis=Vector((.2,0,.98)).normalized();steer_center=(.05,0,1)
spin=bind_joint('Spin',moving=[wheel],fixed=[lower],origin=wheel_center,axis=wheel_axis)
travel=bind_joint('Travel',moving=[lower,spin.parent],fixed=[upper],origin=(.1,0,.8),axis=travel_axis,
                  kind='SLIDER',limits=(-.06,0))
steer=bind_joint('Steer',moving=[upper,travel.parent],fixed=[chassis],origin=steer_center,axis=steer_axis,
                 limits=(-.4,.4))
assert spin.parent.parent==travel and travel.parent.parent==steer
assert tuple(travel.lock_location)==(True,True,False) and all(travel.lock_rotation)
assert tuple(spin.lock_rotation)==(True,True,False) and all(spin.lock_location)
assert all(steer.lock_scale) and steer.constraints['Joint limits'].owner_space=='LOCAL'
for obj,world in original.items():close_matrix(obj.matrix_world,world)
for steer_value,travel_value,spin_value,expected_steer,expected_travel in [
        (.3,-.04,.7,.3,-.04),(1.2,-.12,8*math.pi+.3,.4,-.06)]:
    steer.rotation_euler.z=steer_value;travel.location.z=travel_value;spin.rotation_euler.z=spin_value
    bpy.context.view_layer.update()
    steering=rotation(steer_center,steer_axis,expected_steer)
    sliding=Matrix.Translation(travel_axis*expected_travel)
    rolling=rotation(wheel_center,wheel_axis,spin_value)
    close_matrix(wheel.matrix_world,steering@sliding@rolling@original[wheel],1e-5)
    close_matrix(lower.matrix_world,steering@sliding@original[lower],1e-5)
    close_matrix(upper.matrix_world,steering@original[upper],1e-5)
    close_matrix(chassis.matrix_world,original[chassis])
assert not spin.constraints
''')

    def test_wrong_side_duplicate_roots_empty_and_nonrigid_parent_are_rejected(self):
        self.probe('''
fixed=box('Support',location=(0,0,.5));part=box('Part')
group=empty('Moving group');part.parent=group
unloaded=empty('Unloaded datum');parent=empty('Upstream')
objects=[fixed,part,group,unloaded,parent]
args=dict(moving=[group],fixed=[fixed],origin=(0,0,0),axis=(0,1,0))
rejected(lambda:bind_joint('Duplicate',**{**args,'moving':[group,part]}),objects,'another selected root')
rejected(lambda:bind_joint('Wrong side',**{**args,'fixed':[part]}),objects,'fixed side')
rejected(lambda:bind_joint('Empty',**{**args,'moving':[unloaded]}),objects,'real visible')
rejected(lambda:bind_joint('Cycle',**{**args,'parent':group}),objects,'parent itself')
parent.scale=(1,2,1);bpy.context.view_layer.update()
rejected(lambda:bind_joint('Shear',**{**args,'parent':parent}),objects,'unit-scale')
parent.scale=(1,1,1);bpy.context.view_layer.update()
rejected(lambda:bind_joint('No neutral',**{**args,'limits':(.1,.3)}),objects,'include zero')
group.keyframe_insert(data_path='location',frame=1)
rejected(lambda:bind_joint('Existing action',**args),objects,'unanimated')
''')

    def test_binding_dependency_failure_restores_all_parents_and_created_ids(self):
        self.probe('''
old=empty('Existing assembly')
first=box('First moving',location=(.2,0,0));first.parent=old
second=box('Second moving',location=(.5,0,0));second.parent=old
fixed=box('Driven support',location=(0,0,.6))
driver=fixed.driver_add('location',0).driver
variable=driver.variables.new();variable.name='attachment';variable.type='SINGLE_PROP'
# RNA matrix indexing is column-major, unlike mathutils' row indexing.
variable.targets[0].id=first;variable.targets[0].data_path='matrix_parent_inverse[3][0]'
driver.expression='attachment'
bpy.context.view_layer.update()
worlds={obj:obj.matrix_world.copy() for obj in (first,second,fixed)}
rejected(lambda:bind_joint('Feedback',moving=[first,second],fixed=[fixed],origin=(1,0,0),axis=(0,0,1)),
         [old,first,second,fixed],'neutral world')
for obj,world in worlds.items():close_matrix(obj.matrix_world,world)
assert first.parent==old and second.parent==old and len(fixed.animation_data.drivers)==1
''')

    def test_saved_controls_keep_data_and_accept_native_keyframes_without_reconstruction(self):
        self.probe('''
parent=empty('Assembly')
parent.matrix_world=Matrix.Translation((1,.4,.8))@Euler((.2,.1,-.3)).to_matrix().to_4x4()
fixed=box('Fixed support',location=(1,.4,.8));part=box('Moving part',location=(1.3,.4,.8))
uv=part.data.uv_layers.new(name='Paint UV')
for i,item in enumerate(uv.data):item.uv=(i*.01,.3)
part.shape_key_add(name='Basis');key=part.shape_key_add(name='Authored shape')
key.data[6].co.z+=.02;key.value=.35
bpy.context.view_layer.update()
original=part.matrix_world.copy()
axis=Vector((.3,.2,1)).normalized();center=Vector((1,.4,.8))
control=bind_joint('Saved hinge',moving=[part],fixed=[fixed],origin=center,axis=axis,parent=parent,limits=(-.5,.5))
assert control.parent.parent==parent
control.rotation_euler.z=-.2;control.keyframe_insert(data_path='rotation_euler',index=2,frame=1)
control.rotation_euler.z=.2;control.keyframe_insert(data_path='rotation_euler',index=2,frame=11)
for curve in control.animation_data.action.fcurves:
    for point in curve.keyframe_points:point.interpolation='LINEAR'
bpy.ops.wm.save_as_mainfile(filepath='joint-controls.blend')
bpy.ops.wm.open_mainfile(filepath='joint-controls.blend',load_ui=False,use_scripts=False)
control=bpy.data.objects['Saved hinge'];part=bpy.data.objects['Moving part'];fixed=bpy.data.objects['Fixed support']
assert control.parent.name=='Saved hinge frame' and control.parent.parent.name=='Assembly'
assert part.data.uv_layers[0].name=='Paint UV' and abs(part.data.shape_keys.key_blocks['Authored shape'].value-.35)<1e-6
for frame,angle in [(1,-.2),(6,0),(11,.2)]:
    bpy.context.scene.frame_set(frame)
    close_matrix(part.matrix_world,rotation(center,axis,angle)@original,1e-5)
assert len(control.animation_data.action.fcurves)==1
assert control.animation_data.action.fcurves[0].data_path=='rotation_euler'
# Continue a saved control using normal Blender channels; do not rebuild the joint.
control.rotation_euler.z=.3;control.keyframe_insert(data_path='rotation_euler',index=2,frame=21)
bpy.context.scene.frame_set(21)
close_matrix(part.matrix_world,rotation(center,axis,.3)@original,1e-5)
rejected(lambda:bind_joint('Saved hinge',moving=[part],fixed=[fixed],origin=center,axis=axis),[part,fixed,control],'already exists')
''')


if __name__ == '__main__':
    unittest.main()
