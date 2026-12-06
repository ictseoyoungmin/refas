"""Real Blender source-frame, crop, occupancy and recoverable feedback checks."""
import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/refas/scripts"))
from production import project

BLENDER = shutil.which("blender")
ENABLED = os.environ.get("REFAS_BLENDER_TESTS") == "1" and BLENDER


@unittest.skipUnless(ENABLED, "Set REFAS_BLENDER_TESTS=1 for native reference-review capture")
class NativeReferenceReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PIL import Image, ImageDraw
        cls.temp = tempfile.TemporaryDirectory(prefix="refas-reference-capture-")
        cls.folder = Path(cls.temp.name)
        cls.root = cls.folder / "project"
        cls.source = cls.folder / "source.png"
        image = Image.new("RGB", (321, 201), "white")
        ImageDraw.Draw(image).rectangle((80, 50, 240, 150), fill="black")
        ImageDraw.Draw(image).rectangle((140, 80, 180, 120), fill="white")
        image.save(cls.source)
        project.initialize(cls.root, "Reference frame regression", [cls.source])
        script = cls.folder / "build.py"
        script.write_text('''import bpy, json, os
from reference_space import mesh_topology_sha256
vertices = []
faces = []
for left,top,right,bottom in [(80,50,241,80),(80,121,241,151),(80,80,140,121),(181,80,241,121)]:
    base=len(vertices)
    vertices += [((x-160.5)/50.25,0,(100.5-y)/50.25) for x,y in [(left,top),(left,bottom),(right,bottom),(right,top)]]
    faces.append(tuple(range(base,base+4)))
mesh=bpy.data.meshes.new('BodyMesh');mesh.from_pydata(vertices,[],faces);mesh.update()
obj=bpy.data.objects.new('Body',mesh);bpy.context.scene.collection.objects.link(obj)
group=obj.vertex_groups.new(name='Corner');group.add([0],1,'REPLACE')
datum=bpy.data.objects.new('Center',None);bpy.context.scene.collection.objects.link(datum)
with open(os.path.join(REFAS_OUTPUT_DIR,'basis.json'),'w') as f:
    json.dump({'topology':mesh_topology_sha256(mesh)},f)
''', encoding="utf-8")
        first = project.run_edit(cls.root, script, "Build a known projected ring", views=[], output_profile="native")
        cls.before = first["head"]
        cls.native = Path(first["outputs"]["blend"])
        topology = json.loads((cls.native.parent / "basis.json").read_text())["topology"]
        cls.spec = {"schema": "refas.production.review/v3", "lighting": {"center": [0, 0, 0], "radius": 3},
            "render": {"samples": 1, "maxLongEdge": 200}, "views": [{"name": "source-main", "purpose": "reference",
            "frame": {"imageSize": [321, 201]}, "pose": {"frame": 1, "subframe": 0},
            "camera": {"projection": "orthographic", "position": [0, -6, 0],
                       "rotationQuaternionWXYZ": [0.7071067811865476, 0.7071067811865476, 0, 0],
                       "orthoScale": 4, "shift": [0, 0], "clip": [.01, 100]},
            "source": {"sourceSha256": project.digest(cls.source), "canonicalImageSize": [321, 201],
                       "framePixels": [0, 0, 321, 201], "cameraBasis": "source-provided",
                       "cameraEvidence": "Analytic synthetic projection fixture"},
            "grid": {"divisions": [10, 10]},
            "silhouette": {"kind": "polygons", "outside": "background", "foreground": [[[80,50],[241,50],[241,151],[80,151]]],
                           "holes": [[[140,80],[181,80],[181,121],[140,121]]]},
            "regions": [{"id": "opening", "role": "target", "rectPixels": [130, 70, 190, 130],
                         "detail": {"mode": "rerender", "samplingScale": 2}}],
            "landmarks": [{"id": "center", "type": "datum", "source": {"pixel": [160.5,100.5],
                              "observation": "constructed-center", "uncertaintyPixels": 0},
                            "native": {"kind": "object-point", "object": "Center", "localPoint": [0,0,0]}},
                           {"id": "corner", "type": "surface", "source": {"pixel": [80,50],
                              "observation": "visible", "uncertaintyPixels": 0},
                            "native": {"kind": "vertex-group", "object": "Body", "group": "Corner",
                                       "basisTopologySha256": topology}}]}]}
        cls.spec_path = cls.folder / "review.json"
        project.atomic_json(cls.spec_path, cls.spec)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def raw_capture(self, spec=None, native=None):
        folder = Path(tempfile.mkdtemp(dir=self.folder))
        spec_path = folder / "spec.json"
        project.atomic_json(spec_path, spec or self.spec)
        job = {"operation": "review", "baseBlend": str(native or self.native), "outputDir": str(folder / "output"),
               "reviewSpec": str(spec_path), "views": [v["name"] for v in (spec or self.spec)["views"]]}
        project.atomic_json(folder / "job.json", job)
        command = [BLENDER, "-b", "--factory-startup", "--threads", "2", "--python-exit-code", "1", "--python",
                   str(ROOT / "skills/refas/scripts/production/blender_worker.py"), "--", "--job", str(folder / "job.json")]
        done = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120, text=True)
        self.assertEqual(done.returncode, 0, done.stdout[-4000:])
        result = project.read_json(folder / "output/capture.json")
        return folder / "output", result

    def test_odd_film_true_zoom_and_bound_points(self):
        from PIL import Image
        native_sha = project.digest(self.native)
        folder, capture = self.raw_capture()
        row = capture["observations"][0]
        self.assertEqual(project.digest(self.native), native_sha)
        self.assertEqual(capture["nativeSha256"], native_sha)
        for key, expected in [("center", [160.5,100.5]), ("corner", [80,50])]:
            observed = row["landmarks"][key]
            self.assertEqual(observed["status"], "resolved")
            for a,b in zip(observed["pixel"], expected):
                self.assertAlmostEqual(a, b, places=3)
        self.assertEqual(len(row["details"]), 1)
        detail = row["details"][0]
        self.assertEqual(row["camera"]["projectionMatrix"], detail["camera"]["projectionMatrix"])
        for item in (row, detail):
            with Image.open(folder / item["path"]) as image:
                self.assertEqual(list(image.size), item["imageSize"])
                # At the declared opening center there is no geometry, at the
                # top rail there is material, under both true rasterizations.
                l,t,r,b = item["sourceRectPixels"]
                def alpha(x,y):
                    px=int((x-l)*image.width/(r-l)); py=int((y-t)*image.height/(b-t))
                    return image.getpixel((px,py))[3]
                self.assertEqual(alpha(160.5,100.5), 0)
                if t < 75 < b:
                    self.assertGreater(alpha(160.5,75), 240)

    def test_perspective_roll_shift_and_non_square_frame(self):
        spec = copy.deepcopy(self.spec)
        view = spec["views"][0]
        view["camera"] = {"projection":"perspective", "position":[0,-6,0],
            "rotationQuaternionWXYZ":[.683012701892,.683012701892,.183012701892,.183012701892],
            "lensMm":50,"sensorWidthMm":36,"sensorHeightMm":24,"sensorFit":"HORIZONTAL",
            "shift":[.12,-.08],"clip":[.01,100]}
        _, capture = self.raw_capture(spec)
        row = capture["observations"][0]
        self.assertEqual(row["camera"]["projection"], "perspective")
        for a,b in zip(row["camera"]["projectionMatrix"], row["details"][0]["camera"]["projectionMatrix"]):
            for x,y in zip(a,b): self.assertAlmostEqual(x,y,places=5)
        self.assertNotEqual(row["landmarks"]["center"]["pixel"], [160.5,100.5])

    def test_reference_feedback_lifecycle_and_staleness(self):
        state_before = project.load_project(self.root)
        first = project.review_reference(self.root, review_spec=self.spec_path, timeout=120)
        self.assertEqual(project.load_project(self.root), state_before)
        feedback = self.root / "review/current/review.json"
        self.assertTrue(feedback.is_file())
        self.assertTrue((feedback.parent / "board.png").is_file())
        retained = self.folder / "first-feedback.json"
        shutil.copyfile(feedback, retained)
        edit = self.folder / "edit.py"
        edit.write_text("import bpy\nbpy.data.objects['Body'].location.x += .2\n", encoding="utf-8")
        changed = project.run_edit(self.root, edit, "Shift ring while preserving hole", views=[], output_profile="native",
                                   feedback=feedback)
        current = project.load_revision(self.root)
        self.assertIn("feedback", current)
        self.assertIn("feedback.json", {x["path"] for x in current["inputs"]})
        with self.assertRaises((project.ProductionError, ValueError)):
            project.run_edit(self.root, edit, "Reject stale report", views=[], output_profile="native", feedback=feedback)
        project.review_reference(self.root, review_spec=self.spec_path, baseline=self.before, timeout=120)
        restored = project.restore(self.root, self.before)
        self.assertEqual(project.digest(restored["outputs"]["blend"]), project.digest(self.native))
        accepted = project.run_edit(self.root, edit, "Edit identical restored native from retained feedback",
                                    views=[], output_profile="native", feedback=retained)
        self.assertEqual(project.load_revision(self.root)["feedback"]["editInputRevision"], restored["head"])
        project.review_reference(self.root, review_spec=self.spec_path, timeout=120)
        self.assertNotEqual(changed["head"], restored["head"])

    def test_subject_occlusion_and_lost_surface_binding_stay_explicit(self):
        from PIL import Image
        root = self.folder / "subject-project"
        project.initialize(root, "Opaque subject regression", [self.source])
        script = self.folder / "occluder.py"
        script.write_text('''import bpy, math
bpy.ops.mesh.primitive_plane_add(size=1, location=(-.7,-.1,0), rotation=(math.pi/2,0,0))
bpy.context.object.name='ContextOccluder'
body=bpy.data.objects['Body']
modifier=body.modifiers.new('Unsupported correspondence','SUBSURF')
modifier.levels=modifier.render_levels=1
''', encoding="utf-8")
        produced = project.run_edit(root, script, "Add occluding context and evaluated subdivision",
                                   input_blend=self.native, views=[], output_profile="native")
        spec = copy.deepcopy(self.spec)
        spec["views"][0]["subject"] = {"objects": ["Body"]}
        folder, result = self.raw_capture(spec, produced["outputs"]["blend"])
        row = result["observations"][0]
        self.assertEqual(row["landmarks"]["corner"]["status"], "unavailable")
        self.assertIn("rebind-required", row["landmarks"]["corner"]["reason"])
        self.assertEqual(row["subjectObjects"], ["Body"])
        with Image.open(folder / row["path"]) as rgb, Image.open(folder / row["maskPath"]) as mask:
            alpha=rgb.getchannel('A'); subject=mask.getchannel('R')
            self.assertTrue(any(a>240 and s<10 for a,s in zip(alpha.tobytes(),subject.tobytes())),
                            "Opaque context must occlude the selected geometry without joining its mask")

    def test_surface_visibility_uses_rendered_geometry_and_clip_planes(self):
        from PIL import Image
        root = self.folder / "surface-visibility-project"
        project.initialize(root, "Surface visibility regression", [self.source])
        script = self.folder / "visibility.py"
        script.write_text('''import bpy, math, json, os
from reference_space import mesh_topology_sha256
vertices=[(x,0,z) for z in (-1,0,1) for x in (-1,0,1)]
faces=[]
for z in range(2):
    for x in range(2):
        n=z*3+x; faces.append((n,n+1,n+4,n+3))
mesh=bpy.data.meshes.new('VisibleSurface');mesh.from_pydata(vertices,[],faces);mesh.update()
obj=bpy.data.objects.new('VisibleSurface',mesh);bpy.context.scene.collection.objects.link(obj)
group=obj.vertex_groups.new(name='Middle');group.add([4],1,'REPLACE')
bpy.ops.mesh.primitive_plane_add(size=4,location=(0,-1,0),rotation=(math.pi/2,0,0))
helper=bpy.context.object;helper.name='HiddenConstruction';helper['refas_role']='construction';helper.hide_render=True
with open(os.path.join(REFAS_OUTPUT_DIR,'basis.json'),'w') as stream:
    json.dump({'topology':mesh_topology_sha256(mesh)},stream)
''', encoding="utf-8")
        result = project.run_edit(root, script, "Keep a render-hidden cutter in front of the visible skin",
                                  views=[], output_profile="native")
        native = Path(result["outputs"]["blend"])
        topology = json.loads((native.parent / "basis.json").read_text())["topology"]
        spec = copy.deepcopy(self.spec)
        view = spec["views"][0]
        view["regions"] = []
        view["landmarks"] = [{"id":"middle", "type":"surface",
            "source":{"pixel":[160.5,100.5], "observation":"visible", "uncertaintyPixels":0},
            "native":{"kind":"vertex-group", "object":"VisibleSurface", "group":"Middle",
                      "basisTopologySha256":topology}}]
        folder, captured = self.raw_capture(spec, native)
        row = captured["observations"][0]
        self.assertEqual(row["landmarks"]["middle"]["visibility"], "visible")
        with Image.open(folder / row["path"]) as image:
            self.assertEqual(image.getpixel((image.width//2,image.height//2))[3], 255)
        for clip in ([.01,3], [7,100]):
            view["camera"]["clip"] = clip
            folder, captured = self.raw_capture(spec, native)
            row = captured["observations"][0]
            self.assertEqual(row["landmarks"]["middle"]["visibility"], "unknown")
            self.assertEqual(row["landmarks"]["middle"]["reason"], "outside-camera-clipping-range")
            with Image.open(folder / row["path"]) as image:
                self.assertIsNone(image.getchannel("A").getbbox())

    def test_committed_capture_reuse_with_additional_uncaptured_view(self):
        root = self.folder / "mixed-capture-project"
        project.initialize(root, "Mixed reusable and fresh reference captures", [self.source])
        script = self.folder / "retain.py"
        script.write_text("# Retain the supplied saved geometry without a change.\n", encoding="utf-8")
        produced = project.run_edit(root, script, "Capture source view into a native revision",
            input_blend=self.native, views=["source-main"], review_spec=self.spec_path, output_profile="native")
        spec = copy.deepcopy(self.spec)
        diagnostic = {key: copy.deepcopy(value) for key, value in spec["views"][0].items()
                      if key in {"frame", "pose", "camera"}}
        diagnostic.update(name="diagnostic", purpose="diagnostic")
        spec["views"].append(diagnostic)
        path = self.folder / "mixed-review.json"
        project.atomic_json(path, spec)
        result = project.review_reference(root, review_spec=path, views=["source-main", "diagnostic"], timeout=120)
        report = project.read_json(result["report"])
        self.assertEqual(report["captures"]["candidate"]["source-main"]["reusedFromRevision"], produced["head"])
        self.assertNotIn("reusedFromRevision", report["captures"]["candidate"]["diagnostic"])
        self.assertTrue(Path(result["board"]).is_file())

    def test_authored_object_color_survives_whole_and_detail_id_passes(self):
        from PIL import Image
        root = self.folder / "authored-object-color-project"
        project.initialize(root, "Authored appearance and geometry mask isolation", [self.source])
        script = self.folder / "object-color.py"
        script.write_text('''import bpy
body=bpy.data.objects['Body'];body.color=(.005,.02,1,1)
material=bpy.data.materials.new('AuthoredObjectColor');material.use_nodes=True
nodes=material.node_tree.nodes;nodes.clear()
info=nodes.new('ShaderNodeObjectInfo');shader=nodes.new('ShaderNodeEmission');output=nodes.new('ShaderNodeOutputMaterial')
material.node_tree.links.new(info.outputs['Color'],shader.inputs['Color'])
material.node_tree.links.new(shader.outputs['Emission'],output.inputs['Surface'])
body.data.materials.clear();body.data.materials.append(material)
''', encoding="utf-8")
        produced = project.run_edit(root, script, "Use native object color as authored surface appearance",
                                   input_blend=self.native, views=[], output_profile="native")
        spec = copy.deepcopy(self.spec)
        spec["render"]["materialMode"] = "authored"
        folder, captured = self.raw_capture(spec, produced["outputs"]["blend"])
        whole = captured["observations"][0]
        for row in [whole, *whole["details"]]:
            l,t,r,b = row["sourceRectPixels"]
            with Image.open(folder / row["path"]) as image:
                point=(int((160.5-l)*image.width/(r-l)), int((75-t)*image.height/(b-t)))
                red,green,blue,alpha=image.getpixel(point)
                self.assertGreater(alpha, 240)
                self.assertGreater(blue-red, 40, "ID colors must not replace authored Object Info Color")
                self.assertGreater(blue-green, 20)
            with Image.open(folder / row["maskPath"]) as image:
                self.assertGreater(image.getpixel(point)[0], 240)


if __name__ == "__main__":
    unittest.main()
