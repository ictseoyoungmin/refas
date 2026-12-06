"""Actual native crossing, containment, contact, allowance and budget regressions."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
MODULE_DIR = ROOT / "skills/refas/scripts/production"
BLENDER = os.environ.get("BLENDER_EXE") or shutil.which("blender")

PROBE = r'''
import bpy
import json
import sys
from pathlib import Path
module_dir, output = sys.argv[sys.argv.index('--')+1:]
sys.path.insert(0,module_dir)
import mesh_intersection as mi
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
V=[(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]
F=[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
def make(name,vertices=V,faces=F):
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(vertices,[],faces);mesh.update()
    obj=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(obj)
    return obj

def check(objects,**kwargs):
    return mi.audit_intersections(objects,meters_per_unit=1,**kwargs)

r={};a=make('a');b=make('b');b.location=(3,0,0)
r['separated']=check([a,b])
b.location=(2,0,0);r['touching']=check([a,b])
b.location=(1.4,.3,.2);r['crossing']=check([a,b])
b.location=(0,0,0);b.scale=(.2,.2,.2);r['inside']=check([a,b])
b.scale=(1,1,1);r['duplicate']=check([a,b])

sheet=make('sheet',[(0,-2,-2),(0,2,-2),(0,2,2),(0,-2,2)],[(0,1,2,3)])
r['openCrossing']=check([sheet,a]);sheet.location=(4,0,0);r['openSeparate']=check([sheet,a])

cavity=make('cavity',V+[tuple(x*.6 for x in p) for p in V],F+[tuple(i+8 for i in reversed(f)) for f in F])
b.scale=(.2,.2,.2)
r['cavity']=check([cavity,b])
b.location=(.8,0,0);b.scale=(.05,.05,.05);r['inWall']=check([cavity,b])
b.location=(0,0,0)

nested=make('nested',V+[tuple(x*.3 for x in p) for p in V],F+[tuple(i+8 for i in f) for f in F])
r['selfContainment']=check([nested])

# Both triangles share one vertex but intersect away from it.
self_cross=make('self-cross',[(0,0,0),(3,0,0),(0,3,0),(1,1,-1),(1,1,1)],[(0,1,2),(0,3,4)])
r['selfCrossing']=check([self_cross])
self_flat=make('self-flat',[(0,0,0),(2,0,0),(0,2,0),(.2,.2,0),(1.2,.2,0),(.2,1.2,0)],[(0,1,2),(3,4,5)])
r['selfCoplanar']=check([self_flat])

mod=make('evaluated',[(0,-1,-1),(0,1,-1),(0,1,1),(0,-1,1)],[(0,1,2,3)])
solid=mod.modifiers.new('Wall','SOLIDIFY');solid.thickness=.2
b.location=(.05,0,0);b.scale=(.1,.1,.1)
before=(len(mod.data.vertices),len(mod.data.polygons),len(mod.modifiers))
r['evaluated']=check([mod,b]);r['sourceUnchanged']=before==(len(mod.data.vertices),len(mod.data.polygons),len(mod.modifiers))

b.scale=(1,1,1);b.location=(1.4,.3,.2)
r['budget']=check([a,b],max_tests=1)
r['bounded']=check([a,b],max_details=1)
allow={'objects':['a','b'],'kinds':['crossing','coplanar-overlap','containment'],'boundsM':{'min':[-5,-5,-5],'max':[5,5,5]},'reason':'engineered integral weld fixture'}
r['allowed']=check([a,b],allowed_contacts=[allow])
small={**allow,'boundsM':{'min':[-.1,-.1,-.1],'max':[.1,.1,.1]}}
r['allowanceTooSmall']=check([a,b],allowed_contacts=[small])
far=make('far');far.location=(100,0,0)
r['focus']=check([a,b,far],focus_objects=['a'])
r['focusFar']=check([a,b,far],focus_objects=['far'])

r['translated']=[]
for value in (0,10000,1000000):
    a.location=(value,value,value);a.scale=(-.01,.02,.01)
    b.location=(value,value,value);b.scale=(.002,.003,.004)
    r['translated'].append(check([a,b]))
a.location=(0,0,0);a.scale=(1,1,1)
# A closed object with disjoint components: first component outside, second inside.
mixed=make('mixed',[tuple(x+5 if i==0 else x for i,x in enumerate(p)) for p in V]+[tuple(x*.2 for x in p) for p in V],F+[tuple(i+8 for i in f) for f in F])
r['disconnectedInside']=check([a,mixed])
# A closed object with incorrect winding is not promoted to volume-clear.
bad=make('bad',V,[tuple(reversed(F[0]))]+F[1:]);bad.location=(5,0,0)
r['badWinding']=check([bad,a])


# Ordinary triangulated nonplanar quads share a full edge without self-crossing.
quad=make('nonplanar-quad',[(0,0,0),(1,0,0),(1,1,.0000001),(0,1,0)],[(0,1,2,3)])
r['adjacentNonplanar']=check([quad])
fold=make('coplanar-fold',[(0,0,0),(2,0,0),(1,2,0),(.5,1,0)],[(0,1,2),(0,1,3)])
r['sharedEdgeFold']=check([fold])
inverted=make('inverted',V,[tuple(reversed(f)) for f in F])
r['invertedDuplicate']=check([a,inverted])
inverted.location=(2,0,0)
r['invertedTouch']=check([a,inverted])
inverted.scale=(-1,1,1)
r['reflectedInvertedTouch']=check([a,inverted])
degenerates=[make('degenerate-'+str(i),[(0,0,0),(1,0,0),(2,0,0)],[(0,1,2)]) for i in range(4)]
r['boundedWarnings']=check(degenerates,max_details=1)
r['unrelatedDegenerateFocus']=check([far]+degenerates,focus_objects=['far'])
a.scale=(.1,.1,.1);b.scale=(.1,.1,.1);b.location=(.19999997,0,0)
r['noisyTouch']=check([a,b])
b.location=(.199,0,0);r['resolvedShallowOverlap']=check([a,b])

# A smaller solid rests on a larger face: its rim is a T-seat, not penetration.
a.scale=(1,1,1);b.scale=(.2,.2,.2);b.location=(0,0,1.2)
r['receiverSeat']=check([a,b])
b.location=(0,0,.95);r['receiverIntrusion']=check([a,b])

# A distant anchor must not round away neighboring object pairs near the origin.
far_anchor=make('A_Far');far_anchor.location.x=1e17
near_b=make('B_Near',[(3*p[0]+6,p[1],p[2]) for p in V])
near_c=make('C_Near',[(3*p[0]+10,p[1],p[2]) for p in V])
r['distantBroadPhase']=check([far_anchor,near_b,near_c])
r['nearBroadPhase']=check([near_b,near_c])
# Oppositely wound overlapping neighbor shells can cancel winding at the focus.
neighbor=make('InvalidNeighbor',[(p[0]-.4,p[1],p[2]) for p in V]+[(p[0]+.4,p[1],p[2]) for p in V],F+[tuple(i+8 for i in reversed(f)) for f in F])
focus_cube=make('Focus', [tuple(x*.1 for x in p) for p in V])
r['invalidNeighborFocus']=check([neighbor,focus_cube],focus_objects=['Focus'])
r['selfDisabled']=check([a],include_self=False)

# Rounded world witnesses must not acknowledge material outside an allowance.
allow_a=make('AllowanceA');allow_a.location.x=1e17
allow_b=make('AllowanceB',[(p[0]-1.4,p[1]+.3,p[2]+.2) for p in V]);allow_b.location.x=1e17
base=float(allow_a.location.x)
large_allow={'objects':['AllowanceA','AllowanceB'],'kinds':['crossing','coplanar-overlap','containment'],
             'boundsM':{'min':[base,-10,-10],'max':[base+32,10,10]},'reason':'positive x half only'}
r['largeAllowance']=check([allow_a,allow_b],allowed_contacts=[large_allow])

# Closed straight and tapered tubes meet only at the common annular cap. Their
# incident side/cap planes straddle each other, but the solid interiors do not.
from math import sin,cos,pi
from mathutils import Matrix

def tube(name,z0,z1,outer0,outer1,inner0,inner1):
    n=8
    vertices=[(radius*cos(2*pi*k/n),radius*sin(2*pi*k/n),z)
              for z,radius in [(z0,outer0),(z1,outer1),(z0,inner0),(z1,inner1)] for k in range(n)]
    faces=[]
    for x in range(n):
        y=(x+1)%n
        faces.extend([(x,y,n+y,n+x),(2*n+x,3*n+x,3*n+y,2*n+y),
                      (x,2*n+x,2*n+y,y),(n+x,n+y,3*n+y,3*n+x)])
    return make(name,vertices,faces)
straight=tube('Straight tube',0,1,.6,.6,.4,.4)
tapered=tube('Tapered tube',1,2,.6,.4,.4,.2)
r['annularButt']=check([straight,tapered])
r['annularButtReverseOrder']=check([tapered,straight])
# Reverse one complete winding, then apply a common oblique rigid transform.
for polygon in tapered.data.polygons: polygon.flip()
rotation=Matrix.Rotation(.37,4,'X') @ Matrix.Rotation(-.61,4,'Y')
straight.matrix_world=rotation;tapered.matrix_world=rotation
r['annularButtObliqueInverted']=check([straight,tapered])
# A true intrusion ten times the tolerance must not receive that proof.
tapered.matrix_world=rotation @ Matrix.Translation((0,0,-1e-5))
r['annularIntrusion']=check([straight,tapered])
tapered.matrix_world=rotation @ Matrix.Translation((0,0,1e-5))
r['annularGap']=check([straight,tapered])
# Both cap surfaces deviate into the other's side. The individual bands are
# below one tolerance, but their combined overlap exceeds it.
warp_a=tube('Warped straight',0,1,.6,.6,.4,.4)
warp_b=tube('Warped taper',1,2,.6,.4,.4,.2)
heights=[0,0,9e-7,9e-7,0,0,-9e-7,-9e-7]
for k,height in enumerate(heights):
    for index in (8+k,24+k): warp_a.data.vertices[index].co.z+=height
    for index in (k,16+k): warp_b.data.vertices[index].co.z-=height
warp_a.data.update();warp_b.data.update()
r['annularWarpedIntrusion']=check([warp_a,warp_b])

r['errors']={}
invalid={
 'unit':lambda: mi.audit_intersections([a],meters_per_unit=0),
 'boolBudget':lambda: check([a],max_tests=True),
 'unknownFocus':lambda: check([a],focus_objects=['missing']),
 'emptyFocus':lambda: check([a],focus_objects=[]),
 'blanketAllowance':lambda: check([a,b],allowed_contacts=[{'objects':['a','b'],'reason':'ignore'}]),
 'unreasonedAllowance':lambda: check([a,b],allowed_contacts=[{**allow,'reason':''}]),
 'unknownAllowanceObject':lambda: check([a,b],allowed_contacts=[{**allow,'objects':['a','missing']}]),
 'overflowAllowance':lambda: check([a,b],allowed_contacts=[{**allow,'boundsM':{'min':[-1e308,-1e308,-1e308],'max':[1e308,1e308,1e308]}}]),
 'nanAllowance':lambda: check([a,b],allowed_contacts=[{**allow,'boundsM':{'min':[float('nan'),0,0],'max':[1,1,1]}}]),
}
for name,fn in invalid.items():
    try: fn();r['errors'][name]=None
    except (TypeError,ValueError) as error:r['errors'][name]=str(error)
Path(output).write_text(json.dumps(r,allow_nan=False))
'''


@unittest.skipUnless(os.environ.get("REFAS_BLENDER_TESTS")=="1" and BLENDER,
                     "Set REFAS_BLENDER_TESTS=1 with Blender installed")
class ProductionMeshIntersectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix="refas-intersections-")
        root=Path(cls.temp.name);script=root/"probe.py";output=root/"result.json"
        script.write_text(PROBE)
        process=subprocess.run([str(BLENDER),"-b","--factory-startup","--threads","2","--python-exit-code","1",
                                "--python",str(script),"--",str(MODULE_DIR),str(output)],capture_output=True,text=True,timeout=180)
        if process.returncode:
            raise AssertionError(process.stdout[-6000:]+process.stderr[-6000:])
        cls.result=json.loads(output.read_text())
        destination=os.environ.get("REFAS_INTERSECTION_EVIDENCE")
        if destination:
            Path(destination).mkdir(parents=True,exist_ok=True)
            shutil.copyfile(output,Path(destination)/"intersections.json")
            (Path(destination)/"blender.log").write_text(process.stdout+process.stderr)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_separated_and_face_touching_closed_solids_are_clear(self):
        for name in ('separated','touching'):
            value=self.result[name]
            self.assertEqual(value['status'],'clear',(name,value))
            self.assertTrue(value['complete'])
            self.assertEqual(value['volumeClearance'],'clear')

    def test_crossing_and_duplicate_surfaces_are_located(self):
        for name,kind in (('crossing','crossing'),('duplicate','coplanar-overlap')):
            value=self.result[name]
            self.assertEqual(value['status'],'findings')
            self.assertTrue(any(p['kind']==kind for p in value['pairs']))
            for pair in value['pairs']:
                for witness in pair['witnesses']:
                    self.assertTrue('segmentM' in witness or 'polygonM' in witness or 'boundsM' in witness)

    def test_closed_containment_and_cavity_are_distinct(self):
        self.assertTrue(any(p['kind']=='containment' for p in self.result['inside']['pairs']))
        self.assertEqual(self.result['cavity']['status'],'clear',self.result['cavity'])
        self.assertTrue(any(p['kind']=='containment' for p in self.result['inWall']['pairs']))
        self.assertTrue(any(p['kind']=='containment' for p in self.result['disconnectedInside']['pairs']))

    def test_self_crossing_shared_vertex_coplanar_and_nested_material(self):
        for name in ('selfCrossing','selfCoplanar','selfContainment'):
            self.assertTrue(any(p['kind']=='self-intersection' for p in self.result[name]['pairs']),(name,self.result[name]))

    def test_evaluated_modifiers_are_read_without_mutation(self):
        self.assertTrue(self.result['sourceUnchanged'])
        self.assertEqual(self.result['evaluated']['status'],'findings')

    def test_open_and_bad_winding_keep_surface_scope_without_volume_approval(self):
        self.assertGreater(self.result['openCrossing']['statistics']['unallowedCount'],0)
        self.assertEqual(self.result['openCrossing']['status'],'incomplete')
        self.assertTrue(self.result['openCrossing']['surfaceComplete'])
        for name in ('openSeparate','badWinding'):
            self.assertEqual(self.result[name]['volumeClearance'],'not-established')
            self.assertTrue(self.result[name]['containmentUnavailable'])

    def test_budget_and_detail_limits_do_not_fake_clear(self):
        self.assertEqual(self.result['budget']['status'],'incomplete')
        self.assertFalse(self.result['budget']['complete'])
        value=self.result['bounded']
        self.assertEqual(value['status'],'findings')
        self.assertEqual(value['statistics']['findingCount'],self.result['crossing']['statistics']['findingCount'])
        self.assertTrue(any(p['witnessesTruncated'] for p in value['pairs']))
        self.assertTrue(all(len(p['witnesses'])<=1 for p in value['pairs']))

    def test_allowance_requires_full_primitive_and_retains_findings(self):
        value=self.result['allowed']
        self.assertEqual(value['status'],'clear')
        self.assertGreater(value['statistics']['allowedCount'],0)
        self.assertTrue(value['pairs'])
        self.assertEqual(self.result['allowanceTooSmall']['status'],'findings')

    def test_focus_checks_neighbor_objects_without_scanning_unrelated_pairs(self):
        self.assertEqual(self.result['focus']['status'],'findings')
        self.assertEqual(self.result['focusFar']['status'],'clear')
        self.assertTrue(all('a' in (p['objectA'],p['objectB']) for p in self.result['focus']['pairs']))

    def test_reflection_and_small_geometry_survive_common_world_translation(self):
        values=self.result['translated']
        for value in values:
            self.assertEqual(value['status'],'findings')
            self.assertTrue(any(p['kind']=='containment' for p in value['pairs']))
            self.assertEqual(value['statistics']['findingCount'],values[0]['statistics']['findingCount'])

    def test_full_edge_adjacency_is_not_a_false_crossing_but_fold_overlap_is_found(self):
        self.assertEqual(self.result['adjacentNonplanar']['statistics']['findingCount'],0)
        self.assertGreater(self.result['sharedEdgeFold']['statistics']['unallowedCount'],0)

    def test_inverted_and_reflected_winding_cannot_disguise_duplicate_material(self):
        self.assertEqual(self.result['invertedDuplicate']['status'],'findings')
        for name in ('invertedTouch','reflectedInvertedTouch'):
            self.assertEqual(self.result[name]['status'],'clear',(name,self.result[name]))

    def test_warning_details_are_bounded_without_losing_incomplete_status(self):
        value=self.result['boundedWarnings']
        self.assertFalse(value['complete'])
        self.assertEqual(len(value['warnings']),1)
        self.assertGreaterEqual(value['warningCount'],4)
        self.assertTrue(value['warningsTruncated'])
        self.assertEqual(len(value['containmentUnavailable']),1)
        self.assertGreaterEqual(value['containmentUnavailableCount'],4)

    def test_subtolerance_float32_contact_and_resolved_overlap_are_distinct(self):
        self.assertEqual(self.result['noisyTouch']['status'],'clear',self.result['noisyTouch'])
        self.assertEqual(self.result['resolvedShallowOverlap']['status'],'findings')

    def test_unrelated_degenerate_geometry_does_not_invalidate_a_focused_query(self):
        value=self.result['unrelatedDegenerateFocus']
        self.assertEqual(value['status'],'clear',value)
        self.assertEqual(value['volumeClearance'],'clear')
        self.assertEqual(value['warningCount'],0)

    def test_rim_on_receiver_face_is_contact_but_insertion_without_opening_is_found(self):
        self.assertEqual(self.result['receiverSeat']['status'],'clear',self.result['receiverSeat'])
        self.assertEqual(self.result['receiverIntrusion']['status'],'findings')

    def test_distant_object_cannot_remove_nearby_broad_phase_pairs(self):
        value=self.result['distantBroadPhase']
        self.assertEqual(value['status'],'findings',value)
        self.assertEqual(value['statistics']['findingCount'],self.result['nearBroadPhase']['statistics']['findingCount'])

    def test_focused_query_does_not_trust_self_intersecting_neighbor_winding(self):
        value=self.result['invalidNeighborFocus']
        self.assertEqual(value['volumeClearance'],'not-established',value)
        self.assertEqual(value['status'],'incomplete')
        self.assertFalse(value['complete'])
        self.assertTrue(any(p['object']=='InvalidNeighbor' for p in value['containmentUnavailable']))
        self.assertFalse(any(p['objectA']==p['objectB']=='InvalidNeighbor' for p in value['pairs']))

    def test_large_world_reporting_rounding_cannot_expand_an_allowance(self):
        value=self.result['largeAllowance']
        self.assertEqual(value['status'],'findings',value)
        self.assertEqual(value['statistics']['allowedCount'],0)

    def test_unavailable_volume_and_disabled_self_do_not_report_overall_clear(self):
        for name in ('openSeparate','selfDisabled'):
            value=self.result[name]
            self.assertTrue(value['surfaceComplete'],value)
            self.assertFalse(value['complete'])
            self.assertEqual(value['status'],'incomplete')
            self.assertEqual(value['volumeClearance'],'not-established')
        self.assertTrue(self.result['budget']['budgetExhausted'])
        self.assertFalse(self.result['separated']['budgetExhausted'])

    def test_closed_annular_butt_seams_need_a_whole_solid_support_plane_proof(self):
        for name in ('annularButt','annularButtReverseOrder','annularButtObliqueInverted'):
            value=self.result[name]
            self.assertEqual(value['status'],'clear',(name,value))
            self.assertGreater(value['statistics']['supportPlaneContactPairs'],0)
            self.assertTrue(value['supportPlaneContacts'])
        self.assertEqual(self.result['annularGap']['status'],'clear')
        self.assertEqual(self.result['annularIntrusion']['status'],'findings')
        self.assertEqual(self.result['annularIntrusion']['statistics']['supportPlaneContactPairs'],0)

    def test_two_support_bands_do_not_double_the_declared_tolerance(self):
        self.assertNotEqual(self.result['annularWarpedIntrusion']['status'],'clear')
        for name in ('annularButt','annularButtReverseOrder','annularButtObliqueInverted','annularWarpedIntrusion'):
            value=self.result[name]
            for proof in value['supportPlaneContacts']:
                a,b=proof['signedIntervalAM'],proof['signedIntervalBM']
                self.assertLessEqual(min(a[1],b[1])-max(a[0],b[0]),value['toleranceM'])

    def test_invalid_parameters_and_blanket_waivers_reject(self):
        self.assertTrue(all(self.result['errors'].values()),self.result['errors'])


if __name__=='__main__':
    unittest.main()
