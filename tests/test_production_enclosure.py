"""Execute the installed mixed-field enclosure and inspect its evaluated seats."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
BLENDER = os.environ.get("BLENDER_EXE") or shutil.which("blender")

PROBE = r'''
import bpy, bmesh, math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

def group(obj,name):
    index=obj.vertex_groups[name].index
    return {v.index for v in obj.data.vertices if any(w.group==index for w in v.groups)}

def strict_crossing(a,b):
    # A BVH candidate alone is not a crossing; exclude coplanar and edge contact.
    for source,target in ((a,b),(b,a)):
        u,v=target[1]-target[0],target[2]-target[0]
        for k in range(3):
            p=source[k];d=source[(k+1)%3]-p
            matrix=np.column_stack((d,-u,-v))
            scale=np.linalg.norm(d)*np.linalg.norm(u)*np.linalg.norm(v)
            if scale<1e-20 or abs(np.linalg.det(matrix))<scale*1e-10:
                continue
            t,q,r=np.linalg.solve(matrix,target[0]-p)
            if 1e-6<t<1-1e-6 and min(q,r,1-q-r)>1e-6:
                return (p+t*d).tolist()
    return None

def snapshot(path):
    bpy.ops.wm.open_mainfile(filepath=path,load_ui=False,use_scripts=False)
    obj=bpy.data.objects['Sensor enclosure'];data=obj.data
    assert [m.type for m in obj.modifiers]==['SOLIDIFY','SUBSURF']
    assert obj.modifiers[0].solidify_mode=='NON_MANIFOLD'
    assert obj.modifiers[0].nonmanifold_thickness_mode=='CONSTRAINTS'
    assert obj.modifiers[0].edge_crease_rim==1
    assert obj.modifiers[1].levels==obj.modifiers[1].render_levels==2
    record={
        'coordinates':[tuple(v.co) for v in data.vertices],
        'faces':[tuple(f.vertices) for f in data.polygons],
        'edges':[tuple(e.vertices) for e in data.edges],
        'smooth':[f.use_smooth for f in data.polygons],
        'sharp':[e.use_edge_sharp for e in data.edges],
        'creases':{n:[v.value for v in data.attributes[n].data]
                   for n in ('crease_edge','crease_vert')},
        'groups':{g.name:sorted(group(obj,g.name)) for g in obj.vertex_groups},
        'uv':[[tuple(v.uv) for v in layer.data] for layer in data.uv_layers],
        'materials':[m.name for m in data.materials],
        'modifiers':[(m.name,m.type,m.show_viewport,m.show_render) for m in obj.modifiers],
        'unrelated':tuple(bpy.data.objects['Unrelated control'].location),
        'optic':tuple(bpy.data.objects['Seated front optic'].location),
    }
    bpy.context.view_layer.update()
    evaluated=obj.evaluated_get(bpy.context.evaluated_depsgraph_get());mesh=evaluated.to_mesh()
    points=[obj.matrix_world@v.co for v in mesh.vertices]
    mesh.calc_loop_triangles();triangles=[tuple(t.vertices) for t in mesh.loop_triangles]
    tree=BVHTree.FromPolygons(points,triangles,all_triangles=True)
    bm=bmesh.new();bm.from_mesh(mesh)
    assert all(e.is_manifold and e.is_contiguous for e in bm.edges)
    assert bm.calc_volume(signed=True)>0
    bm.free()

    # Observe the actual evaluated material, including return corners and rims.
    positions=np.asarray(points,dtype=float);indices=np.asarray(triangles,dtype=int)
    for a,b in tree.overlap(tree):
        if a>=b or set(triangles[a])&set(triangles[b]):
            continue
        witness=strict_crossing(positions[indices[a]],positions[indices[b]])
        assert witness is None, ('material self-crossing',a,b,witness)

    def side(y,z):
        hit=tree.ray_cast(Vector((2,y,z)),Vector((-1,0,0)))[0]
        assert hit is not None
        return hit.x
    along=[side(y,.28) for y in (-.16,0,.16)]
    across=[side(0,z) for z in (.18,.28,.38)]
    assert abs(along[0]-2*along[1]+along[2])>.01, along
    assert abs(across[0]-2*across[1]+across[2])>.02, across
    planar=[f for f in mesh.polygons if f.normal.y>.9999
            and all(points[i].y>.50 for i in f.vertices)]
    assert sum(f.area for f in planar)>.03
    assert all(abs(f.normal.y)>.9999 for f in planar)
    front_y=[points[i].y for f in planar for i in f.vertices]
    assert max(front_y)-min(front_y)<1e-6, 'front field ceased to be planar'
    edges={e.key:[] for e in mesh.edges}
    for face in mesh.polygons:
        for key in face.edge_keys:edges[key].append(face.index)
    breaks=[mesh.polygons[a].normal.angle(mesh.polygons[b].normal)
            for key,(a,b) in edges.items()
            if all(points[i].x>.25 and -.2<points[i].y<.3 and points[i].z<.15 for i in key)]
    assert breaks and max(breaks)>.2, 'lower break lost its geometric angle'

    # Cage pins are insufficient proof: ray-test the actual ledges at insert rims.
    for name,selected,offset,direction in (
        ('Seated front optic',range(10,20),Vector((0,.003,0)),Vector((0,-1,0))),
        ('Seated roof glazing',range(8,16),Vector((0,0,.003)),Vector((0,0,-1)))):
        insert=bpy.data.objects[name]
        samples=[insert.matrix_world@insert.data.vertices[i].co for i in selected]
        samples += [(samples[i]+samples[(i+1)%len(samples)])/2 for i in range(len(samples))]
        for point in samples:
            hit,normal,face,distance=tree.ray_cast(point+offset,direction)
            assert hit is not None and (hit-point).length<1e-6, (name,tuple(point),hit)
            assert normal.dot(direction)<-.5

    pocket_z=record['optic'][2]
    floor_y=sum(data.vertices[i].co.y for i in group(obj,'Pocket floor'))/len(group(obj,'Pocket floor'))
    floor_faces=[f for f in mesh.polygons if f.normal.y>.9999
                 and all(abs(points[i].y-floor_y)<.001 for i in f.vertices)]
    assert sum(f.area for f in floor_faces)>.02
    floor_points=[points[i].y for f in floor_faces for i in f.vertices]
    assert max(floor_points)-min(floor_points)<1e-6
    evaluated_floor=sum(floor_points)/len(floor_points)
    for x in (-.1,0,.1):
        for z in (.17,.22,.27):
            hit=tree.ray_cast(Vector((x,.7,z+pocket_z)),Vector((0,-1,0)))[0]
            assert hit is not None and abs(hit.y-evaluated_floor)<1e-6, ('mouth blocked',hit)
    through=tree.ray_cast(Vector((0,0,1)),Vector((0,0,-1)))[0]
    assert through is not None and through.z<.05, ('roof opening blocked',through)
    evaluated.to_mesh_clear()
    return record,along,across

before,along_before,across_before=snapshot(PATHS[0])
after,along_after,across_after=snapshot(PATHS[1])
moved,_,_=snapshot(PATHS[2])
for key in before.keys()-{'coordinates','optic'}:
    assert before[key]==after[key]==moved[key], ('native data changed',key)
for i,(a,b,c) in enumerate(zip(before['coordinates'],after['coordinates'],moved['coordinates'])):
    expected=Vector(a)
    if i in before['groups']['Curved shoulders']:
        expected.x+=.025 if expected.x>0 else -.025
        expected.z+=.012
    if i in before['groups']['Lower break']:expected.z-=.012
    if i in before['groups']['Pocket floor']:expected.y-=.020
    assert (Vector(b)-expected).length<1e-7, ('wrong saved local edit',i)
    expected=Vector(b)
    if i in before['groups']['Optical pocket']:expected.z+=.008
    assert (Vector(c)-expected).length<1e-7, ('wrong complete-pocket move',i)
assert before['optic']==after['optic']
assert (Vector(moved['optic'])-Vector(after['optic'])-Vector((0,0,.008))).length<1e-7
assert max(abs(a-b) for a,b in zip(along_before,along_after))>.01
assert max(abs(a-b) for a,b in zip(across_before,across_after))>.01
print('Exact enclosure build/reopen/edit: camber, planes, break, seats and material passed')
'''


@unittest.skipUnless(os.environ.get("REFAS_BLENDER_TESTS") == "1" and BLENDER,
                     "Set REFAS_BLENDER_TESTS=1 with Blender for enclosure regression")
class ProductionEnclosureTests(unittest.TestCase):
    def test_exact_enclosure_blocks_keep_curved_fields_and_actual_receiving_surfaces(self):
        guide=(ROOT/"skills/refas/references/production-form.md").read_text()
        section=guide.split("## Compose an enclosure around an inset\n",1)[1].split("\n## ",1)[0]
        blocks=re.findall(r"```python\n(.*?)\n```",section,re.S)
        self.assertEqual(len(blocks),3)
        with tempfile.TemporaryDirectory(prefix="refas-enclosure-") as directory:
            root=Path(directory)
            paths=[root/f"state-{i}.blend" for i in range(3)]
            def run(name,code):
                script=root/(name+".py");script.write_text(code)
                result=subprocess.run([BLENDER,"-b","--factory-startup","--threads","2",
                    "--python-exit-code","1","--python",str(script)],cwd=root,
                    capture_output=True,text=True,timeout=120)
                self.assertEqual(result.returncode,0,result.stdout[-4000:]+result.stderr[-4000:])
            for index,block in enumerate(blocks):
                prefix="import bpy\n"
                if index:
                    prefix+=f"bpy.ops.wm.open_mainfile(filepath={str(paths[index-1])!r},load_ui=False,use_scripts=False)\n"
                else:
                    prefix+="bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)\n"
                extra=""
                if not index:
                    extra='''
uv=housing.data.uv_layers.new(name='Retained UV')
for i,point in enumerate(uv.data):point.uv=(i*.001,i*.002)
housing.data.materials.append(bpy.data.materials.new('Retained finish'))
control=bpy.data.objects.new('Unrelated control',None)
bpy.context.collection.objects.link(control);control.location=(3,2,1)
'''
                run(f"recipe-{index}",prefix+block+extra+f"\nbpy.ops.wm.save_as_mainfile(filepath={str(paths[index])!r})\n")
            hashes=[hashlib.sha256(path.read_bytes()).hexdigest() for path in paths]
            run("observe",f"PATHS={[str(path) for path in paths]!r}\n"+PROBE)
            self.assertEqual([hashlib.sha256(path.read_bytes()).hexdigest() for path in paths],hashes)


if __name__ == "__main__":
    unittest.main()
