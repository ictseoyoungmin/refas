"""Opt-in Blender coverage for native iteration, protection and read-only queries."""
from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "skills/refas/scripts/production/blender_worker.py"
BLENDER = os.environ.get("BLENDER_EXE") or shutil.which("blender")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@unittest.skipUnless(os.environ.get("REFAS_BLENDER_TESTS") == "1" and BLENDER,
                     "Set REFAS_BLENDER_TESTS=1 with Blender for native regressions")
class ProductionNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="refas-native-test-")
        cls.root = Path(cls.temp.name)
        cls.create = cls.script("create", '''
import bpy
bpy.ops.mesh.primitive_cube_add()
obj = bpy.context.object
obj.name = 'Protected'
material = bpy.data.materials.new('ProtectedMaterial')
material.use_nodes = True
obj.data.materials.append(material)
bpy.ops.mesh.primitive_cube_add(location=(3, 0, 0))
obj = bpy.context.object
obj.name = 'Editable'
obj.keyframe_insert(data_path='location', frame=1)
obj.location.z = 1
obj.keyframe_insert(data_path='location', frame=5)
bpy.context.scene.frame_set(1)
''')
        cls.initial = cls.job("initial", operation="edit", script=str(cls.create), outputProfile="native")
        cls.source = cls.root / "initial/scene.blend"
        cls.source_sha = sha(cls.source)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    @classmethod
    def script(cls, name, text):
        path = cls.root / (name + ".py")
        path.write_text(text, encoding="utf-8")
        return path

    @classmethod
    def job(cls, name, expect_success=True, **options):
        job = {"outputDir": str(cls.root / name), "views": [],
               "render": {"size": 64, "samples": 1}, **options}
        path = cls.root / (name + ".json")
        path.write_text(json.dumps(job), encoding="utf-8")
        completed = subprocess.run([str(BLENDER), "-b", "--factory-startup", "--threads", "2",
                                    "--python-exit-code", "1", "--python", str(WORKER), "--", "--job", str(path)],
                                   capture_output=True, text=True, timeout=60,
                                   env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        if not expect_success:
            if completed.returncode == 0:
                raise AssertionError("Worker unexpectedly accepted " + name)
            return completed.stdout + completed.stderr
        if completed.returncode:
            raise AssertionError(completed.stdout[-5000:] + completed.stderr[-5000:])
        return json.loads((cls.root / name / "result.json").read_text())

    def test_native_profile_skips_delivery_and_preserves_protected_object(self):
        script = self.script("native-edit", '''
import bpy, sys
def forbidden_export(*args, **kwargs):
    raise RuntimeError('native iteration attempted an export')
sys.modules['__main__'].export_scene = forbidden_export
bpy.data.objects['Editable'].data.vertices[0].co.x -= 0.1
bpy.context.scene.frame_set(5)
''')
        result = self.job("native-edit", operation="edit", baseBlend=str(self.source),
                          script=str(script), outputProfile="native", protectedObjects=["Protected"])
        self.assertEqual(result["outputs"], {"blend": "scene.blend", "scene": "scene.json"})
        self.assertEqual(result["verification"]["glb"]["status"], "not-requested")
        self.assertEqual(result["verification"]["protectedObjects"]["objects"], ["Protected"])
        self.assertEqual(result["verification"]["protectedObjects"]["status"], "passed")
        self.assertEqual(sorted(p.name for p in (self.root / "native-edit").iterdir()),
                         ["result.json", "scene.blend", "scene.json"])
        self.assertEqual(sha(self.source), self.source_sha)

    def test_hook_matrix_survives_reopen_and_remains_protected_when_inactive(self):
        build = self.script("hook-matrix", """
from mathutils import Matrix
bpy.ops.mesh.primitive_cube_add()
obj = bpy.context.object
obj.name = 'Panel'
anchor = bpy.data.objects.new('Anchor', None)
bpy.context.scene.collection.objects.link(anchor)
hook = obj.modifiers.new('Bind', 'HOOK')
hook.object = anchor
hook.vertex_indices_set([0, 1])
hook.strength = 0.0
hook.matrix_inverse = Matrix.Translation((.125, -.25, .5))
link = obj.constraints.new('CHILD_OF')
link.target = anchor
link.influence = 0.0
link.inverse_matrix = Matrix.Translation((0, .5, 0))
""")
        result = self.job("hook-build", operation="edit", script=str(build), outputProfile="native")
        self.assertTrue(result["verification"]["native"]["fingerprintMatches"])
        source = self.root / "hook-build/scene.blend"
        record = json.loads(source.with_name("scene.json").read_text())
        panel = next(row for row in record["objects"] if row["name"] == "Panel")
        props = panel["modifiers"][0]["properties"]
        self.assertEqual(props["matrix_inverse"], [[1, 0, 0, .125], [0, 1, 0, -.25],
                                                    [0, 0, 1, .5], [0, 0, 0, 1]])
        self.assertEqual(props["center"], [0, 0, 0])
        inverse = panel["constraints"][0]["properties"]["inverse_matrix"]
        self.assertEqual(inverse[1], [0, 1, 0, .5])
        options = dict(operation="edit", baseBlend=str(source), outputProfile="native",
                       protectedObjects=["Panel"])
        unrelated = self.script("hook-other", "bpy.ops.mesh.primitive_cube_add(location=(4, 0, 0))")
        kept = self.job("hook-kept", script=str(unrelated), **options)
        self.assertEqual(kept["verification"]["protectedObjects"]["status"], "passed")
        changed = self.script("hook-offset", """
hook = bpy.data.objects['Panel'].modifiers['Bind']
matrix = hook.matrix_inverse.copy()
matrix[2][3] = -.5
hook.matrix_inverse = matrix
""")
        failure = self.job("hook-reject", expect_success=False, script=str(changed), **options)
        self.assertIn("Protected objects changed", failure)

    def test_boolean_roundtrip_reopens_protects_and_delivers_an_editable_stack(self):
        build = self.script("boolean-housing", """
bpy.ops.mesh.primitive_cube_add(size=2)
housing = bpy.context.object
housing.name = 'Housing'
bpy.ops.mesh.primitive_cylinder_add(vertices=4, radius=.58, depth=1.6, location=(.02, .11, .83))
tool = bpy.context.object
tool.rotation_euler = (.26, .11, 1.28)
tool['refas_role'] = 'construction'
tool.hide_render = True
mod = housing.modifiers.new('Cast boss', 'BOOLEAN')
mod.operation = 'UNION'
solvers = mod.bl_rna.properties['solver'].enum_items.keys()
mod.solver = 'FLOAT' if 'FLOAT' in solvers else 'FAST'
mod.object = tool
finish = housing.modifiers.new('Edge finish', 'BEVEL')
finish.width, finish.segments = .06, 3
""")
        result = self.job("boolean-cast", operation="edit", script=str(build), outputProfile="native")
        self.assertTrue(result["verification"]["native"]["fingerprintMatches"])
        source = self.root / "boolean-cast/scene.blend"
        edit = self.script("other-part", "bpy.ops.mesh.primitive_cube_add(size=.2, location=(3,0,0))")
        delivery = self.job("boolean-delivery", operation="edit", baseBlend=str(source),
                            script=str(edit), protectedObjects=["Housing"], outputProfile="delivery")
        self.assertEqual(delivery["verification"]["glb"]["status"], "passed")
        def housing(scene):
            return next(row for row in json.loads(scene.read_text())["objects"] if row["name"] == "Housing")
        before = housing(source.with_name("scene.json"))
        after = housing(self.root / "boolean-delivery/scene.json")
        self.assertIn("orientedSurface", before["evaluatedMesh"])
        self.assertEqual(before["fingerprint"], after["fingerprint"])
        self.assertEqual(before["mesh"], after["mesh"])
        self.assertEqual([m["type"] for m in after["modifiers"]], ["BOOLEAN", "BEVEL"])
        changed = self.script("wrong-width", "bpy.data.objects['Housing'].modifiers['Edge finish'].width = .15")
        error = self.job("boolean-rejected", expect_success=False, operation="edit", baseBlend=str(source),
                         script=str(changed), protectedObjects=["Housing"], outputProfile="native")
        self.assertIn("Protected objects changed", error)

    def test_boolean_witness_preserves_winding_associations_and_triangulation(self):
        script = self.script("oriented-witness", """
import blender_worker as w
points = [(0,0,0), (1,0,0), (0,1,0), (0,0,1)]
faces = [(0,2,1), (0,1,3), (0,3,2), (1,2,3)]
def make(order, polygons):
    mesh = bpy.data.meshes.new('Probe')
    remap = {old: new for new, old in enumerate(order)}
    mesh.from_pydata([points[i] for i in order], [], [tuple(remap[i] for i in f) for f in polygons])
    mesh.update()
    mesh.uv_layers.new(name='Map')
    mesh.color_attributes.new('Paint', 'FLOAT_COLOR', 'CORNER')
    mesh.color_attributes.new('Vertex color', 'FLOAT_COLOR', 'POINT')
    # Adding a custom data layer can reallocate the layer table.
    uv = mesh.uv_layers['Map']
    color = mesh.color_attributes['Paint']
    points_color = mesh.color_attributes['Vertex color']
    for v in mesh.vertices:
        points_color.data[v.index].color = (*v.co, 1)
    for p in mesh.polygons:
        stable_face = sum(order[i] for i in p.vertices)
        for i in p.loop_indices:
            v = order[mesh.loops[i].vertex_index]
            uv.data[i].uv = (v/8, stable_face/8)
            color.data[i].color = (v/8, stable_face/8, 0, 1)
    return mesh
base = make(range(4), faces)
other = make((2,3,0,1), [f[1:]+f[:1] for f in reversed(faces)])
record = w.boolean_surface_record(base)
assert record is not None and record == w.boolean_surface_record(other)
assert w.mesh_record(base) != w.mesh_record(other)
assert record != w.boolean_surface_record(make(range(4), [faces[0][::-1], *faces[1:]]))
def changed(change):
    mesh = other.copy()
    change(mesh)
    assert record != w.boolean_surface_record(mesh)
changed(lambda m: setattr(m.vertices[0].co, 'x', .0000001))
changed(lambda m: setattr(m.polygons[1], 'material_index', 1))
changed(lambda m: setattr(m.polygons[1], 'use_smooth', True))
changed(lambda m: setattr(m.edges[0], 'use_edge_sharp', True))
changed(lambda m: setattr(m.color_attributes['Vertex color'].data[0], 'color', (1,1,1,1)))
def swap_uv(m):
    uv = m.uv_layers[0].data
    uv[0].uv, uv[1].uv = tuple(uv[1].uv), tuple(uv[0].uv)
changed(swap_uv)
def swap_color(m):
    c = m.color_attributes['Paint'].data
    c[0].color, c[1].color = tuple(c[1].color), tuple(c[0].color)
changed(swap_color)
# The diagonal of a nonplanar quad changes the rendered surface.
cross_a = make(range(4), [(0,1,2),(0,2,3)])
cross_b = make(range(4), [(0,1,3),(1,2,3)])
assert w.boolean_surface_record(cross_a) != w.boolean_surface_record(cross_b)
ambiguous = base.copy()
ambiguous.vertices[0].co = ambiguous.vertices[1].co
assert w.boolean_surface_record(ambiguous) is None
bpy.ops.mesh.primitive_cube_add()
""")
        self.job("oriented-witness", operation="edit", script=str(script), outputProfile="native")

    def test_real_save_time_edit_identifies_its_object_and_retains_input(self):
        script = self.script("change-at-save", """
def move_corner(*args):
    mesh = bpy.data.objects['Editable'].data
    mesh.vertices[0].co.x += .125
    mesh.update()
bpy.app.handlers.save_pre.append(move_corner)
""")
        error = self.job("changed-during-save", expect_success=False, operation="edit",
                         baseBlend=str(self.source), script=str(script), outputProfile="native")
        self.assertIn("Native scene changed across save/reopen: Editable (evaluatedMesh, mesh)", error)
        self.assertEqual(sha(self.source), self.source_sha)

    def test_missing_profile_retains_delivery_behavior(self):
        script = self.script("delivery-edit", "import bpy\nbpy.data.objects['Editable'].data.vertices[0].co.x -= 0.1\n")
        result = self.job("delivery-edit", operation="edit", baseBlend=str(self.source), script=str(script))
        self.assertEqual(result["outputProfile"], "delivery")
        self.assertEqual(result["outputs"]["glb"], "asset.glb")
        self.assertEqual(result["verification"]["glb"]["status"], "passed")

    def test_protection_rejects_geometry_and_shared_material_changes(self):
        edits = {
            "geometry": "bpy.data.objects['Protected'].data.vertices[0].co.x -= 0.1",
            "material": "bpy.data.materials['ProtectedMaterial'].node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.125",
            "removal": "bpy.data.objects.remove(bpy.data.objects['Protected'], do_unlink=True)",
        }
        for label, edit in edits.items():
            with self.subTest(label=label):
                script = self.script("protected-" + label, "import bpy\n" + edit + "\n")
                output = self.job("protected-" + label, expect_success=False, operation="edit",
                                  baseBlend=str(self.source), script=str(script), outputProfile="native",
                                  protectedObjects=["Protected"])
                self.assertIn("Protected", output)
                self.assertFalse((self.root / ("protected-" + label) / "scene.blend").exists())
        self.assertEqual(sha(self.source), self.source_sha)

    def test_unknown_protected_name_is_rejected_before_script(self):
        marker = self.root / "should-not-exist"
        script = self.script("missing-protected", "from pathlib import Path\nPath(" + repr(str(marker)) + ").write_text('ran')\n")
        output = self.job("missing-protected", expect_success=False, operation="edit", baseBlend=str(self.source),
                          script=str(script), protectedObjects=["Typo"])
        self.assertIn("protectedObjects names missing", output)
        self.assertFalse(marker.exists())

    def test_query_is_selected_compact_and_read_only_at_actual_frames(self):
        result = self.job("query", operation="query", baseBlend=str(self.source),
                          queryObjects=["Editable"], queryFrames=[1, 5], queryTopology=True)
        query = json.loads((self.root / "query/query.json").read_text())
        self.assertEqual(result["outputs"], {"query": "query.json"})
        self.assertEqual(query["schema"], "refas.production.query/v2")
        self.assertEqual(query["blendSha256"], self.source_sha)
        self.assertEqual([sample["frame"] for sample in query["samples"]], [1, 5])
        a, b = [sample["objects"][0] for sample in query["samples"]]
        self.assertEqual(a["name"], "Editable")
        self.assertEqual(b["matrixWorld"][2][3] - a["matrixWorld"][2][3], 1)
        self.assertEqual(a["topology"]["statistics"]["triangles"], 12)
        self.assertEqual(a["topology"]["statistics"]["boundaryEdges"], 0)
        self.assertIs(a["topology"]["detailsIncluded"], True)
        self.assertTrue(a["topology"]["details"]["components"]["items"])
        self.assertTrue(all(len(detail["items"]) <= 8 for detail in a["topology"]["details"].values()))
        self.assertEqual(sorted(p.name for p in (self.root / "query").iterdir()), ["query.json", "result.json"])

        self.job("query-summary", operation="query", baseBlend=str(self.source),
                 queryObjects=["Editable"], queryFrames=[1, 5], queryTopology=True,
                 queryTopologyDetails=False)
        summary = json.loads((self.root / "query-summary/query.json").read_text())
        expected = copy.deepcopy(query)
        for sample in expected["samples"]:
            for row in sample["objects"]:
                row["topology"]["detailsIncluded"] = False
                for detail in row["topology"]["details"].values():
                    detail.update(items=[], truncated=detail["count"] > 0)
        self.assertEqual(summary, expected)
        self.assertEqual(sorted(p.name for p in (self.root / "query-summary").iterdir()), ["query.json", "result.json"])
        self.assertEqual(sha(self.source), self.source_sha)

    def test_query_default_and_invalid_exact_selection(self):
        self.job("query-all", operation="query", baseBlend=str(self.source))
        query = json.loads((self.root / "query-all/query.json").read_text())
        self.assertEqual(query["objectNames"], ["Editable", "Protected"])
        self.assertEqual(len(query["samples"]), 1)
        self.assertNotIn("topology", query["samples"][0]["objects"][0])
        self.job("query-details-without-topology", operation="query", baseBlend=str(self.source),
                 queryTopology=False, queryTopologyDetails=True)
        explicit = json.loads((self.root / "query-details-without-topology/query.json").read_text())
        self.assertEqual(explicit, query)
        output = self.job("query-missing", expect_success=False, operation="query", baseBlend=str(self.source),
                          queryObjects=["Edit"])
        self.assertIn("queryObjects names missing", output)
        self.assertEqual(sha(self.source), self.source_sha)

    def test_query_rejects_nonboolean_worker_detail_choices(self):
        for index, value in enumerate((None, 0, 1, 0.0, "true", [])):
            name = "query-invalid-details-" + str(index)
            with self.subTest(value=value):
                output = self.job(name, expect_success=False, operation="query", baseBlend=str(self.source),
                                  queryTopology=True, queryTopologyDetails=value)
                self.assertIn("queryTopologyDetails must be boolean", output)
                self.assertFalse((self.root / name / "query.json").exists())
        self.assertEqual(sha(self.source), self.source_sha)

    def test_export_preflight_has_no_model_outputs(self):
        result = self.job("preflight", operation="preflight")
        report = json.loads((self.root / "preflight/preflight.json").read_text())
        self.assertEqual(report["schema"], "refas.production.preflight/v2")
        self.assertEqual(report["positiveSkinWeightGuard"], "supported-and-restored")
        self.assertEqual(result["outputs"], {"preflight": "preflight.json"})
        self.assertEqual(sorted(p.name for p in (self.root / "preflight").iterdir()), ["preflight.json", "result.json"])

    def test_copied_skill_inspects_standalone_native_without_persistent_files(self):
        copied = self.root / "standalone-installed-skill"
        shutil.copytree(ROOT / "skills/refas", copied, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        outside = self.root / "standalone-outside-repository"
        outside.mkdir()
        temporary = outside / "temporary"
        temporary.mkdir()
        entry = copied / "scripts/produce.py"
        before = {str(path.relative_to(self.root)) for path in self.root.rglob("*")}
        env = {**os.environ, "PYTHONPATH": "", "PYTHONDONTWRITEBYTECODE": "1", "TMPDIR": str(temporary)}
        command = [sys.executable, "-B", str(entry), "inspect", "--input-blend",
                   os.path.relpath(self.source, outside), "--object", "Editable", "--frame", "1",
                   "--frame", "5", "--topology", "--blender", str(BLENDER)]
        result = subprocess.run(command, cwd=outside, env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        observed = json.loads(result.stdout)
        self.assertIsNone(observed["revision"])
        self.assertNotIn("evidenceFreshness", observed)
        self.assertEqual(observed["inputBlend"], str(self.source.resolve()))
        self.assertEqual(observed["nativeSha256"], self.source_sha)
        self.assertFalse(observed["persisted"])
        first, last = [sample["objects"][0] for sample in observed["samples"]]
        self.assertEqual(observed["objectNames"], ["Editable"])
        self.assertEqual([sample["frame"] for sample in observed["samples"]], [1, 5])
        self.assertEqual(last["matrixWorld"][2][3] - first["matrixWorld"][2][3], 1)
        self.assertEqual(first["topology"]["statistics"]["triangles"], 12)
        self.assertIs(first["topology"]["detailsIncluded"], False)
        self.assertTrue(all(not detail["items"] for detail in first["topology"]["details"].values()))
        self.assertEqual(sha(self.source), self.source_sha)
        self.assertEqual({str(path.relative_to(self.root)) for path in self.root.rglob("*")}, before)
        self.assertEqual(list(temporary.iterdir()), [])

        # An actual exact-name failure must also clean the worker's job/result/log directory.
        command[command.index("Editable")] = "MissingObject"
        failure = subprocess.run(command, cwd=outside, env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(failure.returncode, 1)
        self.assertEqual(failure.stdout, "")
        self.assertIn("queryObjects names missing", json.loads(failure.stderr)["error"])
        self.assertEqual(sha(self.source), self.source_sha)
        self.assertEqual(list(temporary.iterdir()), [])
        self.assertEqual({str(path.relative_to(self.root)) for path in self.root.rglob("*")}, before)


if __name__ == "__main__":
    unittest.main()
