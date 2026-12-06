"""Execute the installed sparse-cage guide and verify its evaluated geometry."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest


SKILL = Path(__file__).resolve().parents[1] / "skills/refas"
BLENDER = os.environ.get("BLENDER_EXE") or shutil.which("blender")

PROBE = r'''
import bpy
from collections import Counter
import json
import math
from pathlib import Path
import sys
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

before_path, after_path, delivered_path, glb_path, report_path = sys.argv[sys.argv.index('--') + 1:]
EPS = 1e-6

def connected(vertices, edges):
    links = {i: set() for i in range(len(vertices))}
    for a, b in edges:
        links[a].add(b)
        links[b].add(a)
    pending, seen = [0], set()
    while pending:
        index = pending.pop()
        if index not in seen:
            seen.add(index)
            pending.extend(links[index] - seen)
    return len(seen) == len(vertices)

def edge_faces(mesh):
    result = {edge.key: [] for edge in mesh.edges}
    for polygon in mesh.polygons:
        for key in polygon.edge_keys:
            result[key].append(polygon.index)
    return result

def check_opening(tree):
    # Probe near all four corners as well as the center: a rounded hole must fail.
    for x in (.585, .77, .955):
        for y in (-.415, -.30, -.185):
            for z, direction in ((2, -1), (-2, 1)):
                assert tree.ray_cast(Vector((x, y, z)), Vector((0, 0, direction)))[0] is None, \
                    ('opening obstructed', x, y, z)
    for x, y in ((.45, -.3), (.77, -.5), (.77, -.1)):
        top = tree.ray_cast(Vector((x, y, 2)), Vector((0, 0, -1)))[0]
        bottom = tree.ray_cast(Vector((x, y, -2)), Vector((0, 0, 1)))[0]
        assert top is not None and bottom is not None
        assert abs(top.z) < EPS and abs(bottom.z + .018) < EPS
    for direction, distance in [((1, 0, 0), .19), ((-1, 0, 0), .19),
                                ((0, 1, 0), .12), ((0, -1, 0), .12)]:
        hit = tree.ray_cast(Vector((.77, -.30, -.009)), Vector(direction))
        assert hit[0] is not None and abs(hit[3] - distance) < EPS, ('missing opening wall', hit)

def sample_height(tree, x, y):
    hit = tree.ray_cast(Vector((x, y, 2)), Vector((0, 0, -1)))[0]
    assert hit is not None, ('missing curved field', x, y)
    return hit.z

def native_record(obj):
    mesh = obj.data
    assert (len(mesh.vertices), len(mesh.edges), len(mesh.polygons)) == (42, 71, 29)
    groups = {group.name: [[v.index, weight.weight] for v in mesh.vertices
                           for weight in v.groups if weight.group == group.index]
              for group in obj.vertex_groups}
    modifiers = []
    assert [m.type for m in obj.modifiers] == ['SUBSURF', 'SOLIDIFY']
    for modifier in obj.modifiers:
        row = [modifier.name, modifier.type, modifier.show_viewport, modifier.show_render]
        if modifier.type == 'SUBSURF':
            row += [modifier.subdivision_type, modifier.levels, modifier.render_levels]
            assert row[-3:] == ['CATMULL_CLARK', 2, 2]
        else:
            row += [modifier.thickness, modifier.offset, modifier.use_even_offset]
            assert abs(modifier.thickness - .018) < EPS
            assert modifier.offset == -1 and modifier.use_even_offset
        modifiers.append(row)
    return {
        'coordinates': [list(v.co) for v in mesh.vertices],
        'edges': [list(e.vertices) for e in mesh.edges],
        'faces': [list(p.vertices) for p in mesh.polygons],
        'smooth': [p.use_smooth for p in mesh.polygons],
        'sharp': [e.use_edge_sharp for e in mesh.edges],
        'creases': {name: [v.value for v in mesh.attributes[name].data]
                    for name in ('crease_edge', 'crease_vert')},
        'groups': groups, 'modifiers': modifiers,
        'matrix': [list(row) for row in obj.matrix_world],
        'uv': [[uv.name, [list(point.uv) for point in uv.data]] for uv in mesh.uv_layers],
        'materials': [material.name for material in mesh.materials],
        'unrelated': [list(bpy.data.objects['Unrelated control'].location),
                      bpy.data.objects['Unrelated control']['note']],
    }

def check_native(path):
    bpy.ops.wm.open_mainfile(filepath=path, load_ui=False, use_scripts=False)
    panel = bpy.data.objects['Folded panel']
    native = native_record(panel)
    source = panel.data
    counts = edge_faces(source)
    ridge_ids = {index for index, weight in native['groups']['Break rail'] if weight > 0}
    # The curved interior is shared topology with no artificial creases.
    positive_edges = [e for e in source.edges if len(counts[e.key]) == 2
                      and all(source.vertices[i].co.y > 0 for i in e.vertices)
                      and not set(e.vertices) <= ridge_ids]
    assert positive_edges
    assert all(not e.use_edge_sharp and source.attributes['crease_edge'].data[e.index].value == 0
               for e in positive_edges)
    assert connected(source.vertices, [e.vertices for e in source.edges])

    bpy.context.view_layer.update()
    evaluated = panel.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    points = [panel.matrix_world @ v.co for v in mesh.vertices]
    polygons = [tuple(p.vertices) for p in mesh.polygons]
    counts = edge_faces(mesh)
    assert set(map(len, counts.values())) == {2}, 'Solidify must close both rims'
    assert connected(points, list(counts))
    assert len(points) - len(counts) + len(polygons) == 0, 'Expected one through-hole'
    tree = BVHTree.FromPolygons(points, polygons)
    check_opening(tree)
    mesh.calc_loop_triangles()
    triangles = [tuple(triangle.vertices) for triangle in mesh.loop_triangles]
    solid_counts = [len(points), len(counts), len(polygons)]
    evaluated.to_mesh_clear()

    wall = panel.modifiers['Inward wall']
    wall.show_viewport = False
    bpy.context.view_layer.update()
    evaluated = panel.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    outer_points = [v.co.copy() for v in mesh.vertices]
    outer_faces = [tuple(p.vertices) for p in mesh.polygons]
    counts = edge_faces(mesh)
    assert connected(outer_points, list(counts))
    flat = [point for point in outer_points if point.y < -EPS]
    assert len(flat) > 100 and max(abs(point.z) for point in flat) < EPS
    ridge = [links for key, links in counts.items() if len(links) == 2
             and all(outer_points[i].y >= -EPS and abs(outer_points[i].z) < EPS for i in key)
             and mesh.polygons[links[0]].normal.angle(mesh.polygons[links[1]].normal) > .17]
    assert len(ridge) >= 16 and all(len(links) == 2 for links in ridge)
    angles = [math.degrees(mesh.polygons[a].normal.angle(mesh.polygons[b].normal)) for a, b in ridge]
    assert min(angles) > 10, ('crease is not geometric', angles)
    corners = [Vector((x, y, 0)) for x in (.58, .96) for y in (-.42, -.18)]
    errors = [min((point - corner).length for point in outer_points) for corner in corners]
    assert max(errors) < EPS, ('angular opening corners moved', errors)
    boundary = {i for key, links in counts.items() if len(links) == 1 for i in key}
    rim = [outer_points[i] for i in boundary
           if .57 < outer_points[i].x < .97 and -.43 < outer_points[i].y < -.17]
    assert len(rim) == 16
    assert max(min(abs(point.x - .58), abs(point.x - .96),
                   abs(point.y + .42), abs(point.y + .18)) for point in rim) < EPS
    outer_tree = BVHTree.FromPolygons(outer_points, outer_faces)
    along = [sample_height(outer_tree, x, .3) for x in (.4, .8, 1.2)]
    across = [sample_height(outer_tree, .8, y) for y in (.1, .3, .5)]
    # Genuine longitudinal and transverse curvature, not merely smooth normals.
    assert abs(along[0] - 2 * along[1] + along[2]) > .02
    assert abs(across[0] - 2 * across[1] + across[2]) > .04
    evaluated.to_mesh_clear()
    wall.show_viewport = True
    bpy.context.view_layer.update()
    return native, points, triangles, {
        'solidVerticesEdgesFaces': solid_counts,
        'flatMaxAbsZ': max(abs(point.z) for point in flat),
        'ridgeAngleDegrees': [min(angles), max(angles)],
        'openingCornerMaxError': max(errors),
        'longitudinalHeights': along, 'transverseHeights': across,
        'outerBoundary': sorted(tuple(outer_points[i]) for i in boundary),
    }

before, _, _, before_metrics = check_native(before_path)
after, _, _, after_metrics = check_native(after_path)
selected = {index for index, weight in before['groups']['Curved field controls'] if weight > 0}
assert len(selected) == 4
assert all(before['coordinates'][index][1] > 0 for index in selected)
ridge = sorted((index for index, weight in before['groups']['Break rail'] if weight > 0),
               key=lambda index: before['coordinates'][index][0])
targets = dict(zip(ridge, (0, .05, .115, .075, .03, 0)))
for index, (a, b) in enumerate(zip(before['coordinates'], after['coordinates'])):
    expected = Vector(a) + Vector((0, 0, .035 if index in selected else 0))
    if index in targets:
        expected.y = targets[index]
    assert (Vector(b) - expected).length < 1e-7, ('unexpected cage edit', index, a, b)
assert {k: v for k, v in before.items() if k != 'coordinates'} == \
       {k: v for k, v in after.items() if k != 'coordinates'}
assert after_metrics['transverseHeights'][1] - before_metrics['transverseHeights'][1] > .01
assert sum(abs(before['coordinates'][i][1]-after['coordinates'][i][1]) > .005 for i in ridge) == 4
assert len(before_metrics['outerBoundary']) == len(after_metrics['outerBoundary'])
assert all((Vector(a)-Vector(b)).length < EPS for a,b in
           zip(before_metrics['outerBoundary'],after_metrics['outerBoundary'])), 'outside or aperture moved'
delivered, points, triangles, delivered_metrics = check_native(delivered_path)
assert delivered == after, 'Delivery reran the edit or changed native authoring data'

# Independently import the delivered GLB and compare the complete oriented surface.
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb_path)
objects = [obj for obj in bpy.context.scene.objects if obj.type == 'MESH']
assert len(objects) == 1
obj = objects[0]
mesh = obj.data
actual = [obj.matrix_world @ vertex.co for vertex in mesh.vertices]
index = KDTree(len(points))
for i, point in enumerate(points):
    index.insert(point, i)
index.balance()
mapped = [index.find(point) for point in actual]
assert max(item[2] for item in mapped) < EPS
assert {item[1] for item in mapped} == set(range(len(points)))
def oriented(ids):
    return min(ids[i:] + ids[:i] for i in range(3))
mesh.calc_loop_triangles()
actual_triangles = [tuple(mapped[i][1] for i in t.vertices) for t in mesh.loop_triangles]
assert Counter(map(oriented, actual_triangles)) == Counter(map(oriented, triangles)), \
    'GLB changed the evaluated surface or its winding'
check_opening(BVHTree.FromPolygons(actual, [tuple(p.vertices) for p in mesh.polygons]))
Path(report_path).write_text(json.dumps({
    'blender': bpy.app.version_string, 'before': before_metrics, 'after': after_metrics,
    'delivered': delivered_metrics, 'editedControls': sorted(selected),
    'glbTriangles': len(actual_triangles), 'glbMaxVertexError': max(item[2] for item in mapped),
}, indent=2) + '\n')
'''


@unittest.skipUnless(os.environ.get("REFAS_BLENDER_TESTS") == "1" and BLENDER,
                     "Set REFAS_BLENDER_TESTS=1 with Blender for native cage tests")
class ProductionNativeCageTests(unittest.TestCase):
    def test_installed_guide_geometry_continuation_and_delivery(self):
        with tempfile.TemporaryDirectory(prefix="refas-native-cage-") as directory:
            root = Path(directory)
            skill, project = root / "installed-refas", root / "project"
            shutil.copytree(SKILL, skill, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            guide = (skill / "references/production-surfaces.md").read_text()
            section = guide.split("## Shape a sparse native cage\n", 1)[1].split("\n## ", 1)[0]
            blocks = re.findall(r"```python\n(.*?)\n```", section, re.S)
            self.assertEqual(len(blocks), 2)

            def command(args):
                completed = subprocess.run(list(map(str, args)), cwd=root, capture_output=True,
                    text=True, timeout=120,
                    env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": ""})
                if completed.returncode:
                    logs = sorted(root.rglob("blender.log"), key=lambda p: p.stat().st_mtime)
                    self.fail(completed.stdout[-5000:] + completed.stderr[-5000:]
                              + (logs[-1].read_text()[-3000:] if logs else ""))
                return completed.stdout

            def cli(name, *args):
                return json.loads(command([sys.executable, "-B", skill / "scripts/produce.py",
                                           name, "--root", project, *args]))

            def run(name, code):
                script = root / (name + ".py")
                script.write_text(code + "\n")
                return cli("run", "--script", script, "--intent", name, "--outputs", "native",
                           "--views", "", "--blender", BLENDER)

            cli("init", "--name", "native-cage-guide")
            before = run("exact-build-block", blocks[0] + '''
uv = panel.data.uv_layers.new(name='Authored UV')
for i, point in enumerate(uv.data):
    point.uv = (i*.001, i*.002)
panel.data.materials.append(bpy.data.materials.new('Retained finish'))
control = bpy.data.objects.new('Unrelated control', None)
bpy.context.collection.objects.link(control)
control.location = (3, 2, 1)
control['note'] = 'retain native data'
''')
            before_path = Path(before["outputs"]["blend"])
            before_sha = hashlib.sha256(before_path.read_bytes()).hexdigest()
            # Each CLI run starts a separate Blender process and reopens its saved native.
            after = run("exact-continuation-block", blocks[1])
            delivery = cli("deliver", "--views", "", "--blender", BLENDER)
            probe = root / "probe.py"
            probe.write_text(PROBE)
            command([BLENDER, "-b", "--factory-startup", "--threads", "2",
                     "--python-exit-code", "1", "--python", probe, "--", before_path,
                     after["outputs"]["blend"], delivery["outputs"]["blend"],
                     delivery["outputs"]["glb"], root / "geometry.json"])
            self.assertEqual(hashlib.sha256(before_path.read_bytes()).hexdigest(), before_sha)
            self.assertTrue(cli("verify")["ok"])


if __name__ == "__main__":
    unittest.main()
