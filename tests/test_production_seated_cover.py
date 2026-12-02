"""Round-trip an existing folded cage and a removable cover through a copied skill."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


SKILL = Path(__file__).resolve().parents[1] / 'skills/refas'
BLENDER = os.environ.get('BLENDER_EXE') or shutil.which('blender')


def make_folded_housing():
    import bpy
    xs = (-1, -.6, .6, 1)
    ys = (-1, -.55, 0, .55, 1)
    points = [(x, y, -.25*abs(y)) for y in ys for x in xs]
    faces = [(4*j+i, 4*j+i+1, 4*j+i+5, 4*j+i+4) for j in range(4) for i in range(3)]
    rim = [0,1,2,3,7,11,15,19,18,17,16,12,8,4]
    bottom = len(points)
    points.extend((points[i][0], points[i][1], -.8) for i in rim)
    for i, v in enumerate(rim):
        j = (i+1) % len(rim)
        faces.append((rim[j], v, bottom+i, bottom+j))
    faces.append(tuple(reversed(range(bottom, len(points)))))
    mesh = bpy.data.meshes.new('Folded sheet')
    mesh.from_pydata(points, [], faces)
    mesh.update()
    host = bpy.data.objects.new('Housing', mesh)
    bpy.context.collection.objects.link(host)
    for name in ('Outside', 'Blue paint', 'Green paint'):
        mesh.materials.append(bpy.data.materials.new(name))
    region = (4, 7)
    for index, face in enumerate(region, start=1):
        mesh.polygons[face].material_index = index
    uv = mesh.uv_layers.new(name='Paint')
    for face in mesh.polygons:
        for i in face.loop_indices:
            v = mesh.vertices[mesh.loops[i].vertex_index].co
            uv.data[i].uv = ((v.x+1)/4 + .5*(face.material_index==2), (v.y+1)/2)
    group = host.vertex_groups.new(name='Carrier')
    group.add(list(range(len(points))), 1, 'REPLACE')
    return host, region


def rig_host(host):
    import bpy
    rig = bpy.data.armatures.new('Test joints')
    arm = bpy.data.objects.new('Rig', rig)
    bpy.context.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bone = rig.edit_bones.new('Carrier')
    bone.head, bone.tail = (0,0,0), (0,.1,.5)
    bpy.ops.object.mode_set(mode='OBJECT')
    host.modifiers.new('Skin','ARMATURE').object = arm
    host.parent = arm
    return arm


def hit_height(obj, x, y):
    hit, loc, _, _ = obj.ray_cast((x,y,2), (0,0,-1))
    assert hit, (obj.name, x, y)
    return loc.z


def check_fit(host, lid):
    for y in (-.22,.14):
        top = -.25*abs(y)
        # Rays land outside the opening, in the reveal, on the ledge and on the floor.
        for x, expected in ((.67,top), (.59,top-.041), (.50,top-.041), (.31,top-.14)):
            value = hit_height(host, x, y)
            assert abs(value-expected) < 1e-5, (x,y,value,expected)
        assert abs(hit_height(lid, .5, y)-top) < 1e-5
        assert not lid.ray_cast((.59,y,2), (0,0,-1))[0]
        ok, p, _, _ = lid.ray_cast((.5,y,-2), (0,0,1))
        assert ok and abs(p.z-(top-.040)) < 1e-5


def verify_warped_bearings():
    import bpy
    from seated_cover import cut_seated_cover

    def check_sections(host, lid, clearance):
        bpy.context.view_layer.update()
        for i in range(43):
            x = -.56 + i*1.12/42
            for j in range(37):
                y = -.50 + j/36
                on_land = .49 < abs(x) < .56 or .455 < abs(y) < .505
                in_well = abs(x) < .37 and abs(y) < .3
                if not (on_land or in_well):
                    continue
                hit, back, _, _ = lid.ray_cast((x,y,-1), (0,0,1))
                expected = clearance if on_land else .14-.04
                assert hit and abs(back.z-hit_height(host,x,y)-expected)<2e-6, (x,y,expected)

    for twist, clearance in ((.035,0), (.13,.0015)):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        host, region = make_folded_housing()
        for vertex in host.data.vertices:
            if vertex.co.z > -.65:
                vertex.co.z += twist*vertex.co.x*vertex.co.y
        host.data.update()
        lid = cut_seated_cover(host,'Hatch',faces=region,axis=(0,0,1),seam=.024,
                               thickness=.040,land=.11,pocket_depth=.14,clearance=clearance)
        check_sections(host, lid, clearance)
        bpy.ops.wm.save_as_mainfile(filepath='twisted.blend')
        bpy.ops.wm.open_mainfile(filepath='twisted.blend')
        check_sections(bpy.data.objects['Housing'], bpy.data.objects['Hatch'], clearance)
        bpy.ops.export_scene.gltf(filepath='twisted.glb',export_format='GLB')
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath='twisted.glb')
        check_sections(bpy.data.objects['Housing'], bpy.data.objects['Hatch'], clearance)


def verify_in_blender():
    import bmesh
    import bpy
    from seated_cover import cut_seated_cover
    bpy.ops.wm.read_factory_settings(use_empty=True)
    host, region = make_folded_housing()
    src = host.data
    source_geometry = [tuple(v.co) for v in src.vertices], len(src.polygons)
    other = bpy.data.objects.new('Unedited shared cage', src)
    bpy.context.collection.objects.link(other)
    arm = rig_host(host)
    options = dict(faces=region, axis=(0,0,1), seam=.024, thickness=.040,
                   land=.11, pocket_depth=.14, clearance=.001)
    original_ids = set(bpy.data.objects.keys()), set(bpy.data.meshes.keys())
    invalid = [dict(pocket_depth=2), dict(seam=.63), dict(clearance=-.1),
               dict(faces=(1,11)), dict(axis=(0,0,-1)), dict(faces=(4,4))]
    for change in invalid:
        try:
            cut_seated_cover(host, 'Rejected', **{**options, **change})
        except ValueError:
            pass
        else:
            raise AssertionError(change)
        assert host.data == src
        assert original_ids == (set(bpy.data.objects.keys()), set(bpy.data.meshes.keys()))
    lid = cut_seated_cover(host, 'Hatch', **options)
    assert other.data == src and source_geometry == ([tuple(v.co) for v in src.vertices], len(src.polygons))
    bpy.data.objects.remove(other, do_unlink=True)
    for obj in (host, lid):
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bm.normal_update()
        assert all(e.is_manifold and e.is_contiguous for e in bm.edges)
        assert bm.calc_volume(signed=True)>0 and all(f.calc_area()>1e-8 for f in bm.faces)
        bm.free()
        assert obj.parent == arm and obj.modifiers['Skin'].object == arm
        group = obj.vertex_groups['Carrier'].index
        assert all(any(g.group==group and abs(g.weight-1)<1e-6 for g in v.groups) for v in obj.data.vertices)
    front = [p for p in lid.data.polygons if p.normal.z > .8]
    assert len(front) == 2 and {p.material_index for p in front} == {1,2}
    for p in front:
        for i in p.loop_indices:
            v = lid.data.vertices[lid.data.loops[i].vertex_index].co
            u = lid.data.uv_layers['Paint'].data[i].uv
            assert abs(u.x-((v.x+1)/4 + .5*(p.material_index==2))) < 1e-5
            assert abs(u.y-(v.y+1)/2) < 1e-5
    check_fit(host, lid)
    bpy.ops.wm.save_as_mainfile(filepath='seated.blend')
    bpy.ops.wm.open_mainfile(filepath='seated.blend')
    check_fit(bpy.data.objects['Housing'], bpy.data.objects['Hatch'])
    bpy.ops.export_scene.gltf(filepath='seated.glb', export_format='GLB')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath='seated.glb', disable_bone_shape=True)
    imported = [obj for obj in bpy.context.scene.objects if obj.type=='MESH']
    assert len(imported)==2 and all(obj.modifiers and obj.vertex_groups['Carrier'] and obj.data.uv_layers for obj in imported)
    check_fit(bpy.data.objects['Housing'], bpy.data.objects['Hatch'])

    verify_warped_bearings()


@unittest.skipUnless(os.environ.get('REFAS_BLENDER_TESTS') == '1' and BLENDER, 'opt-in Blender')
class SeatedCoverTests(unittest.TestCase):
    def test_fit_failure_atomicity_rig_uv_and_interchange(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            production = root/'refas/scripts/production'
            shutil.copytree(SKILL, root/'refas', ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
            command = [BLENDER,'-b','-t','1','--python-exit-code','1','-P',str(Path(__file__).resolve()),'--',str(production)]
            proc = subprocess.run(command, cwd=root, capture_output=True, text=True, timeout=110)
            self.assertEqual(proc.returncode, 0, proc.stdout+'\n'+proc.stderr)


if __name__ == '__main__':
    if '--' in sys.argv:
        sys.path.insert(0, sys.argv[sys.argv.index('--')+1])
        verify_in_blender()
    else:
        unittest.main()
