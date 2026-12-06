"""Installed entry and real Blender checks for intersection scope and delivery."""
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
SCRIPTS = ROOT / "skills/refas/scripts"
sys.path.insert(0, str(SCRIPTS))
from production.intersection_spec import validate_intersection_spec

BLENDER = os.environ.get("BLENDER_EXE") or shutil.which("blender")


class IntersectionSpecificationTests(unittest.TestCase):
    def test_invalid_inputs_fail_before_blender(self):
        base = {"schema": "refas.intersection-spec/v1"}
        invalid = [{**base, "skip": True}, {**base, "maxTests": True},
                   {**base, "toleranceM": float("nan")}, {**base, "states": [{}]},
                   {**base, "states": [{"name": "saved-state"}]},
                   {**base, "states": [{"name": "frame-1"}]},
                   {**base, "states": [{"name": "outside", "frame": 1048575}]},
                   {**base, "states": [{"name": "a", "properties": [{"object": "A", "property": "p", "value": True}]}]},
                   {**base, "allowedContacts": [{"objects": ["A", "B"], "reason": "ignore"}]},
                   {**base, "allowedContacts": [{"objects": ["A", "B"], "reason": "large",
                        "kinds": ["crossing"], "boundsM": {"min": [-1e308]*3, "max": [1e308]*3}}]}]
        for value in invalid:
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_intersection_spec(value)

    def test_validation_does_not_modify_input(self):
        original = {"schema": "refas.intersection-spec/v1", "states": [{"name": "neutral"}]}
        frozen = copy.deepcopy(original)
        result = validate_intersection_spec(original)
        self.assertEqual(original, frozen)
        self.assertEqual(result["states"][0]["properties"], [])


@unittest.skipUnless(os.environ.get("REFAS_BLENDER_TESTS") == "1" and BLENDER,
                     "Set REFAS_BLENDER_TESTS=1 with Blender for native intersection integration")
class IntersectionIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="refas-intersection-entry-")
        cls.folder = Path(cls.temporary.name)
        # Execute the portable copied skill without a repository import path.
        cls.installed = cls.folder / "installed-skill"
        shutil.copytree(ROOT / "skills/refas", cls.installed,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        cls.entry = cls.installed / "scripts/produce.py"
        cls.project = cls.folder / "project"
        cls.build = cls.folder / "build.py"
        cls.build.write_text('''
import bpy
bpy.ops.mesh.primitive_cube_add(size=2)
fixed=bpy.context.object
fixed.name='Fixed'
bpy.ops.mesh.primitive_cube_add(size=2, location=(4,0,0))
moving=bpy.context.object
moving.name='Moving'
control=bpy.data.objects.new('Controls',None)
bpy.context.collection.objects.link(control)
control['offset']=0.0
curve=moving.driver_add('location',0)
variable=curve.driver.variables.new()
variable.name='offset'
variable.type='SINGLE_PROP'
variable.targets[0].id=control
variable.targets[0].data_path='["offset"]'
curve.driver.expression='4+offset'
bpy.ops.mesh.primitive_cube_add(size=2, location=(20,0,0))
bpy.context.object.name='Distant'
bpy.context.scene.frame_set(3, subframe=.25)
''')
        cls.spec = cls.folder / "motion.json"
        cls.spec.write_text(json.dumps({"schema": "refas.intersection-spec/v1", "states": [
            {"name": "left-end", "frame": 1, "properties": [{"object": "Controls", "property": "offset", "value": -7.0}]},
            {"name": "intermediate", "frame": 1, "properties": [{"object": "Controls", "property": "offset", "value": -3.0}]},
            {"name": "right-end", "frame": 1, "properties": [{"object": "Controls", "property": "offset", "value": 0.0}]}]}))
        cls.call("init", "--root", cls.project, "--name", "moving-block")
        cls.initial = cls.call("run", "--root", cls.project, "--script", cls.build,
                              "--intent", "construct independent moving assembly", "--views", "")
        cls.native = Path(cls.initial["outputs"]["blend"])
        cls.native_sha = hashlib.sha256(cls.native.read_bytes()).hexdigest()

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    @classmethod
    def call(cls, *arguments, expected=0):
        process = subprocess.run([sys.executable, "-S", "-B", str(cls.entry), *map(str, arguments)],
                                 cwd=cls.folder, capture_output=True, text=True, timeout=120,
                                 env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        if process.returncode != expected:
            raise AssertionError(f"Entry returned {process.returncode}, expected {expected}\n"
                                 + process.stdout[-2500:] + process.stderr[-5000:])
        return json.loads(process.stdout if expected != 1 else process.stderr)

    def test_actual_crossing_has_clean_topology_and_local_query_keeps_neighbors(self):
        result = self.call("inspect", "--input-blend", self.native, "--object", "Fixed",
                           "--topology", "--intersections", "--intersection-spec", self.spec,
                           "--frame", 2)
        self.assertEqual(result["nativeSha256"], self.native_sha)
        topology = result["samples"][0]["objects"][0]["topology"]["statistics"]
        for name in ("boundaryEdges", "nonManifoldEdges", "degenerateTriangles"):
            self.assertEqual(topology[name], 0)
        report = result["intersections"]
        self.assertEqual(report["scope"], "selected-against-scene")
        self.assertTrue(report["stateRestored"])
        self.assertEqual(report["samples"][0]["frame"], 3)
        self.assertEqual(report["samples"][0]["subframe"], .25)
        states = {item["name"]: item for item in report["samples"]}
        self.assertEqual(states["left-end"]["observation"]["status"], "clear")
        self.assertEqual(states["right-end"]["observation"]["status"], "clear")
        self.assertEqual(states["intermediate"]["observation"]["status"], "findings")
        pairs = states["intermediate"]["observation"]["pairs"]
        self.assertTrue(any({pair["objectA"], pair["objectB"]} == {"Fixed", "Moving"} for pair in pairs))
        self.assertTrue(all("Fixed" in (pair["objectA"], pair["objectB"]) for pair in pairs))
        self.assertFalse(report["continuousMotionVerified"])
        self.assertEqual(hashlib.sha256(self.native.read_bytes()).hexdigest(), self.native_sha)

    def test_invalid_control_rejects_without_native_mutation(self):
        bad = json.loads(self.spec.read_text())
        bad["states"][-1]["properties"][0]["property"] = "missing-control"
        path = self.folder / "invalid-control.json"
        path.write_text(json.dumps(bad))
        error = self.call("inspect", "--input-blend", self.native,
                          "--intersection-spec", path, expected=1)
        self.assertIn("existing finite scalar custom property", error["error"])
        self.assertEqual(hashlib.sha256(self.native.read_bytes()).hexdigest(), self.native_sha)

    def test_frame_and_controls_restore_when_kernel_raises(self):
        script, result = self.folder / "restore-on-error.py", self.folder / "restore-on-error.json"
        script.write_text('''
import bpy, json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[sys.argv.index('--')+1])
import blender_worker as worker
import mesh_intersection
native, specification, destination=sys.argv[sys.argv.index('--')+2:]
bpy.ops.wm.open_mainfile(filepath=native, load_ui=False, use_scripts=False)
scene=bpy.context.scene
before=(scene.frame_current,scene.frame_subframe,bpy.data.objects['Controls']['offset'],bpy.data.objects['Moving'].location.x)
calls=[]
def injected(*args,**kwargs):
    calls.append(1)
    if len(calls)>1:
        raise RuntimeError('forced kernel interruption')
    return {'status':'clear','complete':True,'volumeClearance':'clear','pairs':[]}
mesh_intersection.audit_intersections=injected
try:
    worker.intersection_observation({'intersectionSpec':json.loads(Path(specification).read_text())},worker.file_hash(native))
except RuntimeError as error:
    message=str(error)
after=(scene.frame_current,scene.frame_subframe,bpy.data.objects['Controls']['offset'],bpy.data.objects['Moving'].location.x)
Path(destination).write_text(json.dumps({'before':before,'after':after,'error':message}))
''')
        process = subprocess.run([str(BLENDER), "-b", "--factory-startup", "--threads", "2",
            "--python-exit-code", "1", "--python", str(script), "--",
            str(self.installed / "scripts/production"), str(self.native), str(self.spec), str(result)],
            capture_output=True, text=True, timeout=60)
        self.assertEqual(process.returncode, 0, process.stdout[-3000:] + process.stderr[-3000:])
        evidence = json.loads(result.read_text())
        self.assertEqual(evidence["before"], evidence["after"])
        self.assertEqual(evidence["error"], "forced kernel interruption")
        self.assertEqual(hashlib.sha256(self.native.read_bytes()).hexdigest(), self.native_sha)

    def test_unrelated_hidden_geometry_preserves_detected_crossing_and_is_incomplete(self):
        script, native = self.folder / "hidden-neighbor.py", self.folder / "hidden-neighbor.blend"
        script.write_text('''
import bpy,sys
source,destination=sys.argv[sys.argv.index('--')+1:]
bpy.ops.wm.open_mainfile(filepath=source,load_ui=False,use_scripts=False)
bpy.data.objects['Controls']['offset']=-3.0
bpy.data.objects['Controls'].update_tag()
bpy.data.objects['Distant'].hide_render=True
bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=destination,check_existing=False)
''')
        process = subprocess.run([str(BLENDER), "-b", "--factory-startup", "--threads", "2",
            "--python-exit-code", "1", "--python", str(script), "--", str(self.native), str(native)],
            capture_output=True, text=True, timeout=60)
        self.assertEqual(process.returncode, 0, process.stdout[-2500:] + process.stderr[-2500:])
        result = self.call("inspect", "--input-blend", native, "--intersections")
        report = result["intersections"]
        self.assertEqual(report["status"], "incomplete")
        self.assertFalse(report["complete"])
        observed = report["samples"][0]["observation"]
        self.assertGreater(observed["statistics"]["unallowedCount"], 0)
        self.assertTrue(any({pair["objectA"], pair["objectB"]} == {"Fixed", "Moving"}
                            for pair in observed["pairs"]))
        self.assertTrue(observed["contextWarnings"])

    def test_strict_delivery_preserves_native_and_spec_then_corrected_edit_delivers(self):
        project = self.folder / "strict-project"
        self.call("init", "--root", project, "--name", "strict-moving-block")
        blocked = self.call("run", "--root", project, "--script", self.build,
            "--intent", "check whole assembly motion before delivery", "--outputs", "delivery",
            "--intersection-spec", self.spec, "--require-clear-intersections", "--views", "", expected=2)
        self.assertTrue(blocked["deliveryBlocked"])
        self.assertEqual(blocked["outputProfile"], "native")
        self.assertEqual(set(blocked["outputs"]), {"blend", "scene"})
        self.assertTrue(Path(blocked["outputs"]["blend"]).is_file())
        self.assertIn("intersections.json", blocked["inputs"])
        self.assertEqual(blocked["assemblyInspection"]["deliveryAssemblyStatus"], "review-required")
        inherited = self.call("deliver", "--root", project, "--require-clear-intersections",
                              "--views", "", expected=2)
        self.assertNotEqual(inherited["head"], blocked["head"])
        self.assertEqual(inherited["assemblyInspection"]["sampleCount"], 4)
        correction = self.folder / "move-fixed.py"
        correction.write_text("bpy.data.objects['Fixed'].location.y = 4\n")
        ordinary = self.call("run", "--root", project, "--script", correction,
            "--intent", "revise native geometry without repeating the full motion scan", "--views", "")
        self.assertEqual(ordinary["assemblyInspection"]["status"], "not-run")
        self.assertIn("intersections.json", ordinary["inputs"])
        delivered = self.call("run", "--root", project, "--script", correction,
            "--intent", "move receiver clear of the entire declared sweep", "--outputs", "delivery",
            "--require-clear-intersections", "--views", "")
        self.assertFalse(delivered["deliveryBlocked"])
        self.assertIn("glb", delivered["outputs"])
        self.assertEqual(delivered["assemblyInspection"]["deliveryAssemblyStatus"], "clear-at-samples")
        self.assertEqual(delivered["assemblyInspection"]["sampleCount"], 4)
        reopened = self.call("inspect", "--root", project, "--intersections")
        self.assertEqual(reopened["intersections"]["samples"][0]["evaluatedProperties"][0]["value"], 0)
        self.assertEqual(reopened["intersections"]["samples"][0]["subframe"], .25)

    def test_advisory_delivery_reports_unresolved_geometry_and_budget_is_not_clear(self):
        project = self.folder / "advisory-project"
        self.call("init", "--root", project, "--name", "advisory-moving-block")
        result = self.call("run", "--root", project, "--script", self.build,
            "--intent", "retain inspectable prototype", "--outputs", "delivery",
            "--intersection-spec", self.spec, "--views", "")
        self.assertIn("glb", result["outputs"])
        self.assertEqual(result["assemblyInspection"]["deliveryAssemblyStatus"], "review-required")
        budget = self.folder / "budget.json"
        budget.write_text(json.dumps({"schema": "refas.intersection-spec/v1", "maxTests": 1}))
        observed = self.call("inspect", "--input-blend", self.native, "--intersection-spec", budget)
        self.assertEqual(observed["intersections"]["deliveryAssemblyStatus"], "incomplete")
        self.assertFalse(observed["intersections"]["complete"])

    def test_nonbinary_subframe_delivers_and_inherited_state_keeps_saved_time(self):
        project = self.folder / "subframe-project"
        build = self.folder / "subframe-build.py"
        build.write_text(self.build.read_text().replace("subframe=.25", "subframe=.1"))
        spec = self.folder / "subframe-motion.json"
        spec.write_text(json.dumps({"schema": "refas.intersection-spec/v1", "states": [
            {"name": "same-time", "properties": [
                {"object": "Controls", "property": "offset", "value": 0.0}]}]}))
        self.call("init", "--root", project, "--name", "fractional-time")
        delivered = self.call("run", "--root", project, "--script", build,
            "--intent", "preserve nonbinary saved timing through inspection", "--outputs", "delivery",
            "--intersection-spec", spec, "--require-clear-intersections", "--views", "")
        self.assertIn("glb", delivered["outputs"])
        scene = json.loads(Path(delivered["outputs"]["scene"]).read_text())
        observed = self.call("inspect", "--root", project, "--intersections")
        samples = observed["intersections"]["samples"]
        self.assertEqual(len(samples), 2)
        self.assertTrue(observed["intersections"]["stateRestored"])
        for sample in samples:
            self.assertEqual(sample["frame"], 3)
            self.assertEqual(sample["subframe"], scene["timing"]["subframe"])
            self.assertAlmostEqual(sample["subframe"], .1, places=6)


if __name__ == "__main__":
    unittest.main()
