"""Installed discovery must describe real source without executing a DCC."""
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
sys.path.insert(0, str(SKILL / "scripts"))
from production.capabilities import search


class CapabilityTests(unittest.TestCase):
    def test_intersection_questions_find_the_installed_native_checker(self):
        for query in ("mesh intersection", "collision", "penetration", "메시 겹침",
                      "관통 검사", "자기교차", "motion collision"):
            rows = search(query=query)["matches"]
            expected = ["mesh-intersection", "wall-repair"] if query == "자기교차" else ["mesh-intersection"]
            self.assertEqual([row["id"] for row in rows], expected, query)
            self.assertEqual(rows[0]["guideAnchor"], "inspect-intersections-and-motion")
            call = rows[0]["callables"][0]
            self.assertEqual(call["name"], "mesh_intersection.audit_intersections")
            self.assertIn("max_tests", call["signature"])
            self.assertIn("Sampled states", rows[0]["limitations"])

    def test_inward_fold_repair_is_distinct_from_read_only_inspection(self):
        for query in ("self intersection repair", "Solidify fold", "자기교차 수정", "접힘 교정",
                      "외형 보존 교정", "형상 유지 접힘", "preserve shape wall", "wall exterior drift",
                      "내벽 뒤집힘", "inner wall reversal", "pinched highlight"):
            routes = search(query=query)["matches"]
            self.assertEqual([r["id"] for r in routes], ["wall-repair"], query)
            self.assertEqual(routes[0]["guideAnchor"], "repair-local-folds-in-an-inward-wall")
            self.assertEqual(routes[0]["callables"][0]["authoringImport"],
                             "from wall_repair import repair_inward_wall")
            self.assertIn("max_exterior_move", routes[0]["callables"][0]["signature"])
            self.assertIn("require_oriented", routes[0]["callables"][0]["signature"])
            self.assertIn("blocked", routes[0]["limitations"])

    def test_short_tasks_find_existing_contracts(self):
        for query, expected in (("chipped paint", "uv-finish"), ("도장 마모", "uv-finish"),
                                ("create", "surface-patch"), ("loft", "section-surface"),
                                ("surface binding", "surface-binding"), ("lattice", "native-lattice"),
                                ("joint handles", "local-edit"), ("국소", "local-edit"),
                                ("closed loop", "boundary-bridge"), ("암홀", "boundary-bridge"),
                                ("attach badge", "surface-mount"), ("decal", "surface-projection"),
                                ("stand-off", "support-pads"),
                                ("underlap", "lapped-shells"), ("겹판", "lapped-shells"),
                                ("wheel arch", "boundary-bridge")):
            self.assertEqual([row["id"] for row in search(query=query)["matches"]], [expected])
        self.assertEqual({row["id"] for row in search(query="compare")["matches"]},
                         {"reference-review", "fixed-view-comparison"})
        for query in ("reference review", "원본 비교", "격자", "확대"):
            self.assertEqual([row["id"] for row in search(query=query)["matches"]], ["reference-review"])
        for query in ("thickness", "두께"):
            self.assertEqual({row["id"] for row in search(query=query)["matches"]},
                             {"native-shell", "thickness-field", "interface-edit"})
        self.assertEqual(search(query="unknown modeling tool")["matches"], [])
        hatch = search(query="seated cover")["matches"][0]
        self.assertEqual(hatch["id"], "seated-cover")
        self.assertIn("pocket_depth", hatch["callables"][0]["signature"])
        rows = search()["matches"]
        self.assertEqual(len({row["id"] for row in rows}), len(rows))
        self.assertTrue(all((SKILL / row["guide"]).is_file() for row in rows))
        row = search(route_id="thickness-field")["matches"][0]
        self.assertIn("minimum", row["callables"][0]["signature"])
        self.assertEqual(row["callables"][0]["authoringImport"],
                         "from thickness_field import grade_thickness")
        for args in ({"query": " "}, {"query": "!!!"}, {"route_id": "missing"},
                     {"query": "curve", "route_id": "native-curve"}):
            with self.assertRaises(ValueError):
                search(**args)

    def test_live_trim_queries_find_binding_and_recheck(self):
        for query in ('live trim', 'flexible markings', '장식선 추종', '패널 무늬'):
            row = search(query=query)['matches'][0]
            self.assertEqual(row['id'], 'live-trim')
            self.assertEqual([f['name'] for f in row['callables']],
                             ['surface_project.bind_surface_details', 'surface_project.check_surface_details'])
            self.assertIn('max_travel', row['callables'][0]['signature'])

    def test_mating_intents_find_construction_as_well_as_motion(self):
        for query in ('reseat', 'rivet socket', '리벳 소켓', '삽입 깊이'):
            seat = search(query=query)['matches'][0]
            self.assertEqual(seat['id'], 'seated-inserts')
            self.assertEqual(seat['callables'][0]['authoringImport'], 'from recess import seat_inserts')
            self.assertIn('max_travel', seat['callables'][0]['signature'])
        for query in ("mating parts", "mating faces", "joint support", "shared interface", "fit parts",
                      "fastener", "fastening", "bolt", "screw", "axle", "부품 접합", "부품접합",
                      "접합면", "받침면", "맞물림", "체결", "조립"):
            rows = search(query=query)["matches"]
            self.assertEqual([row["id"] for row in rows], ["mating-parts"], query)
            self.assertEqual(rows[0]["environment"], "Blender Python")
            self.assertEqual([call["name"] for call in rows[0]["callables"]],
                             ["joint.cut_axial_passage", "joint.bind_joint", "joint.check_axial_fit",
                              "joint.check_axial_stop"])
        for query in ("shaft engagement", "tube socket", "rod clearance", "축 유격", "봉 끼움", "파이프 연결부"):
            rows = search(query=query)["matches"]
            self.assertEqual([row["id"] for row in rows], ["mating-parts"], query)
            fit = rows[0]["callables"][2]
            self.assertEqual(fit["authoringImport"], "from joint import check_axial_fit")
            for arg in ("stations", "clearance", "samples"):
                self.assertIn(arg, fit["signature"])
        for query in ("axial endplay", "thrust stop", "축방향 이탈", "걸림턱", "스토퍼"):
            rows = search(query=query)["matches"]
            self.assertEqual([row["id"] for row in rows], ["mating-parts"], query)
            stop = rows[0]["callables"][-1]
            self.assertEqual(stop["authoringImport"], "from joint import check_axial_stop")
            for arg in ("radii", "clearance", "samples"):
                self.assertIn(arg, stop["signature"])
        for query in ("hinge", "힌지"):
            self.assertEqual({row["id"] for row in search(query=query)["matches"]},
                             {"mating-parts", "native-motion"}, query)
        routes = {row["id"]: row for row in search(query="attachment")["matches"]}
        self.assertIn("surface-mount", routes)
        self.assertIn("surface_mount.bind_on_surface",
                      [call["name"] for call in routes["surface-mount"]["callables"]])

    def test_saved_pair_edit_is_discoverable_without_reconstruction(self):
        for query in ("edit paired interface", "경계 함께 수정", "overlap edit", "겹침 수정"):
            rows = search(query=query)["matches"]
            self.assertEqual([row["id"] for row in rows], ["interface-edit"])
            call = rows[0]["callables"][0]
            self.assertEqual(call["authoringImport"], "from surface_patch import edit_lapped_shells")
            for argument in ("sections", "lip", "clearance", "cover_thickness"):
                self.assertIn(argument, call["signature"])
            self.assertIn("compatible topology", rows[0]["prerequisites"])
            self.assertIn("global collision", rows[0]["limitations"])

    def test_independent_features_and_complete_receiving_paths_are_discoverable(self):
        tasks = (
            (("feature path", "crease path", "절곡 경로"), "direct-cage",
             "shape-a-sparse-native-cage"),
            (("shoulder rail", "varying sections"), "section-surface",
             "interpolate-corresponding-sections"),
            (("opening shoulder", "개구부 어깨"), "surface-patch",
             "create-surfaces-from-outlines-and-sections"),
            (("receiving path", "pin length", "관통 경로", "축 길이"), "mating-parts",
             "construct-a-supported-native-joint"),
        )
        for queries, expected, anchor in tasks:
            for query in queries:
                rows = search(query=query)["matches"]
                self.assertEqual([row["id"] for row in rows], [expected], query)
                self.assertEqual(rows[0]["guideAnchor"], anchor)
        mount = search(route_id="surface-mount")["matches"][0]
        self.assertIn("does not construct receiving walls", mount["limitations"])

    def test_native_wall_intents_find_geometry_and_distinguish_numeric_fields(self):
        for query in ("wall thickness", "constant thickness", "Solidify", "normal offset",
                      "curved shell", "벽 두께", "곡면 두께", "일정 두께"):
            rows = {row["id"]: row for row in search(query=query)["matches"]}
            self.assertIn("native-shell", rows, query)
            route = rows["native-shell"]
            self.assertEqual(route["environment"], "Ordinary bpy recipe")
            self.assertEqual(route["callables"], [])
            self.assertEqual(route["guideAnchor"], "give-an-authored-skin-an-inward-wall")
            self.assertIn("outward normals", route["prerequisites"])
            self.assertIn("not an exact", route["limitations"])
            self.assertIn("does not cut other parts", route["limitations"])
        field = search(route_id="thickness-field")["matches"][0]
        self.assertIn("does not construct or measure", field["limitations"])

    def test_concave_opening_tasks_find_shared_boundary_construction(self):
        for query in ("concave opening", "shared opening rim", "notch return",
                      "오목 개구부", "오목한 패널", "개구부 반환벽"):
            rows = search(query=query)["matches"]
            self.assertEqual([row["id"] for row in rows], ["surface-patch"])
            self.assertEqual(rows[0]["guideAnchor"], "create-surfaces-from-outlines-and-sections")
            self.assertIn("surface_patch.build_surface", [call["name"] for call in rows[0]["callables"]])

    def test_guides_point_to_real_sections_and_keep_file_paths(self):
        for row in search()["matches"]:
            guide = SKILL / row["guide"]
            self.assertTrue(guide.is_file(), row["id"])
            prose = re.sub(r"^```[^\n]*\n.*?^```[^\n]*$", "", guide.read_text(), flags=re.M | re.S)
            headings = re.findall(r"^#{1,6} (.+)$", prose, flags=re.M)
            anchors = {re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-")
                       for title in headings}
            self.assertIn(row["guideAnchor"], anchors, row["id"])
            self.assertTrue(row["prerequisites"].strip(), row["id"])
        motion = search(route_id="native-motion")["matches"][0]
        self.assertEqual(motion["environment"], "Blender Python")
        self.assertEqual([call["name"] for call in motion["callables"]], ["joint.bind_joint"])
        bridge = search(query="wheel arch")["matches"][0]
        self.assertIn("existing", bridge["prerequisites"])
        self.assertIn("Does not generate wheel openings", bridge["limitations"])

    def test_no_match_hint_preserves_strict_search(self):
        for query in ("unknown modeling tool", "attach badge unknown", "decall", "car generation"):
            result = search(query=query)
            self.assertEqual(result["matches"], [])
            self.assertIn("omit --query", result["hint"])
        self.assertNotIn("hint", search())
        self.assertNotIn("hint", search(query="decal"))

    def test_functional_intents_find_real_native_controls_and_receiving_contract(self):
        for query in ("steering", "wheel spin", "suspension", "slider", "조향",
                      "바퀴 회전", "서스펜션", "레버"):
            rows = search(query=query)["matches"]
            self.assertEqual([row["id"] for row in rows], ["native-motion"], query)
            call = rows[0]["callables"][0]
            self.assertEqual(call["authoringImport"], "from joint import bind_joint")
            for argument in ("moving", "fixed", "origin", "axis", "kind", "limits"):
                self.assertIn(argument, call["signature"])
            self.assertIn("receiving/support geometry", rows[0]["limitations"])
        route = search(route_id="mating-parts")["matches"][0]
        call = route["callables"][0]
        self.assertEqual(call["authoringImport"], "from joint import cut_axial_passage")
        for argument in ("receivers", "origin", "axis", "radius", "span"):
            self.assertIn(argument, call["signature"])
        self.assertIn("no inferred supports", route["limitations"])

    def test_whole_form_tasks_expose_preparation_and_native_limits(self):
        for query in ("car body", "차체 윤곽"):
            self.assertEqual({row["id"] for row in search(query=query)["matches"]},
                             {"direct-cage", "surface-patch", "section-surface", "sculpt-brush"})
        self.assertEqual({row["id"] for row in search(query="단면")["matches"]},
                         {"surface-patch", "section-surface"})
        sections = search(query="feature rails")["matches"][0]
        self.assertEqual(sections["id"], "section-surface")
        self.assertIn("parameters", sections["callables"][0]["signature"])
        self.assertIn("feature_names", sections["callables"][0]["signature"])
        self.assertIn("overshoot", sections["limitations"])
        for query, expected in (("union", "boolean-form"), ("메시 통합", "boolean-form"),
                                ("곡면에 배지를 붙이기", "surface-mount")):
            self.assertEqual([row["id"] for row in search(query=query)["matches"]], [expected])
        for query in ("car body", "blockout", "기계 팔", "특징선"):
            self.assertIn("direct-cage", {row["id"] for row in search(query=query)["matches"]})
        self.assertEqual([r["id"] for r in search(query="음각")["matches"]],
                         ["host-face-relief", "engrave-path"])
        for query, key in (("folded host", "host-face-relief"), ("공유 경계", "host-face-relief"),
                           ("삼각형", "planar-cage")):
            self.assertEqual([r["id"] for r in search(query=query)["matches"]], [key])
        self.assertEqual({r["id"] for r in search(query="flat face")["matches"]},
                         {"direct-cage", "planar-cage", "surface-patch", "section-surface"})
        sculpt = search(route_id="sculpt-brush")["matches"][0]
        self.assertIn("world-space", sculpt["prerequisites"])
        self.assertIn("not evaluated", sculpt["limitations"])
        self.assertIn("mask", sculpt["callables"][0]["signature"])
        groove = search(route_id="engrave-path")["matches"][0]
        self.assertIn("intersect", groove["limitations"])
        self.assertIn("radius", groove["callables"][0]["signature"])

    def test_shell_shape_queries_find_construction_before_fitting_is_needed(self):
        for query in ("interpolate", "interpolate sections", "native mesh", "pchip", "단조 보간",
                      "curved panel", "camber", "crown", "plate", "thin shell",
                      "armor", "곡면 패널", "장갑", "크라운", "독립 외피"):
            matches = {row["id"]: row for row in search(query=query)["matches"]}
            self.assertIn("section-surface", matches, query)
            route = matches["section-surface"]
            self.assertEqual(route["callables"][0]["authoringImport"],
                             "from surface_patch import build_sections")
            self.assertEqual(route["guideAnchor"], "interpolate-corresponding-sections")
            self.assertIn("outer sections", route["prerequisites"])
            self.assertIn("thickness", route["limitations"])
        # Fitting remains discoverable for its own intent; it is not the only
        # result when the author needs to construct the independent shell.
        self.assertIn("support-pads", {r["id"] for r in search(query="독립 외피")["matches"]})

    def test_angular_shells_expose_distinct_construction_choices(self):
        for query in ("armor", "angular plate", "planar plate", "flat plate", "crease",
                      "planar shell", "angular shell", "curved panel", "thin shell",
                      "각진 장갑", "평면 패널", "각진 외피", "평면 외피"):
            matches = {row["id"] for row in search(query=query)["matches"]}
            self.assertTrue({"direct-cage", "surface-patch", "section-surface"} <= matches, query)

    def test_reference_landmarks_find_explicit_camera_plane_controls(self):
        for query in ("image landmark", "pixel plane", "source view", "이미지 기준점", "카메라 평면"):
            matches = {row["id"]: row for row in search(query=query)["matches"]}
            self.assertIn("reference-space", matches, query)
            route = matches["reference-space"]
            self.assertEqual({call["name"] for call in route["callables"]},
                             {"reference_space.image_to_plane", "reference_space.project_to_image",
                              "reference_space.triangulate_landmark"})
            self.assertIn("image_size", route["callables"][0]["signature"])
            self.assertIn("plane_normal", route["callables"][0]["signature"])
            self.assertIn("no camera calibration", route["limitations"])

    def test_multiview_landmarks_find_native_coordinates_with_explicit_limits(self):
        for query in ("multiview landmark", "triangulate", "다중뷰 기준점", "대응점"):
            rows = search(query=query)["matches"]
            self.assertEqual([row["id"] for row in rows], ["reference-space"])
            calls = {call["name"]: call for call in rows[0]["callables"]}
            call = calls["reference_space.triangulate_landmark"]
            self.assertIn("max_reprojection_error", call["signature"])
            self.assertIn("min_ray_angle_degrees", call["signature"])
            self.assertIn("same physical feature", rows[0]["limitations"])
            self.assertIn("silhouette", rows[0]["limitations"])
            self.assertEqual(call["authoringImport"], "from reference_space import triangulate_landmark")

    def test_native_cage_tasks_find_executable_blender_recipe(self):
        for query in ("sparse cage", "subdivision crease", "support loop", "cage aperture",
                      "네이티브 케이지", "서브디 크리즈", "지지 루프", "케이지 개구부",
                      "editable cage", "primary volume", "interior feature", "directly shape"):
            rows = {row["id"]: row for row in search(query=query)["matches"]}
            self.assertIn("direct-cage", rows, query)
            route = rows["direct-cage"]
            self.assertEqual(route["environment"], "Ordinary bpy recipe")
            self.assertEqual(route["callables"], [])
            self.assertEqual(route["guideAnchor"], "shape-a-sparse-native-cage")
            self.assertIn("Subdivision changes", route["limitations"])

    def test_enclosing_insert_tasks_find_complete_native_composition(self):
        for query in ("integrated enclosure", "enclosing body", "recessed lamp",
                      "lens housing", "screen surround", "일체형 외피",
                      "매입 부품", "스크린 둘레", "카울", "매입 램프",
                      "curved enclosure", "cheek camber", "곡면 하우징"):
            rows = search(query=query)["matches"]
            self.assertEqual([row["id"] for row in rows], ["integrated-enclosure"], query)
            route = rows[0]
            self.assertEqual(route["environment"], "Ordinary bpy recipe")
            self.assertEqual(route["callables"], [])
            self.assertEqual(route["guideAnchor"], "compose-an-enclosure-around-an-inset")
            self.assertIn("receiving surfaces and insert together", route["limitations"])
            self.assertIn("longitudinal/transverse", route["prerequisites"])

    def test_evaluated_surface_correction(self):
        for query in ("inverse fitting", "evaluated surface fit", "표면 보정", "실루엣 피팅"):
            rows = search(query=query)["matches"]
            self.assertEqual([r["id"] for r in rows], ["surface-fit"])
            call = rows[0]["callables"][0]
            self.assertEqual(call["authoringImport"], "from local_edit import fit_surface")
            self.assertIn("max_displacement", call["signature"])

    def test_subdivision_edits_find_joint_basis_controls_and_limits(self):
        for query in ("subdivision edit", "cage handles", "서브디 편집", "케이지 핸들"):
            rows = {row["id"]: row for row in search(query=query)["matches"]}
            self.assertIn("local-edit", rows, query)
            route = rows["local-edit"]
            self.assertEqual(route["callables"][0]["authoringImport"],
                             "from local_edit import edit_region")
            self.assertIn("not evaluated skin", route["limitations"])
            self.assertIn("Shell pairs require no Subdivision", route["limitations"])
            self.assertEqual(route["guideAnchor"],
                             "edit-several-local-targets-with-a-fixed-surrounding-cage")

    def test_copied_cli_reads_current_signature_without_site_packages(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            copied = root / "installed skill"
            shutil.copytree(SKILL, copied, ignore=shutil.ignore_patterns("__pycache__"))
            env = {**os.environ, "PATH": str(root / "no-executables"), "PYTHONPATH": "",
                   "PYTHONNOUSERSITE": "1"}
            cli = [sys.executable, "-B", "-S", str(copied / "scripts/produce.py"),
                   "authoring-capabilities"]
            def run(*args):
                return subprocess.run([*cli, *args], cwd=root, env=env,
                                      text=True, capture_output=True, timeout=20)
            before = sorted(str(p.relative_to(root)) for p in root.rglob("*"))
            result = run()
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(len(json.loads(result.stdout)["matches"]), len(search()["matches"]))
            self.assertEqual(before, sorted(str(p.relative_to(root)) for p in root.rglob("*")))
            result = run("--query", "decal")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["matches"][0]["id"], "surface-projection")
            result = run("--query", "unknown modeling tool")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["matches"], [])
            self.assertIn("omit --query", json.loads(result.stdout)["hint"])
            # A harmless extra argument in the copy must be discovered from AST.
            helper = copied / "scripts/production/thickness_field.py"
            text = helper.read_text()
            text = text.replace("caps=None", "caps=None, discovery_probe=False", 1)
            self.assertIn("discovery_probe", text)
            helper.write_text(text)
            result = run("--id", "thickness-field")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("discovery_probe", json.loads(result.stdout)["matches"][0]["callables"][0]["signature"])
            # Missing advertised source is an error, not stale documentation.
            helper.write_text(text.replace("def grade_thickness(", "def removed_function(", 1))
            result = run("--id", "thickness-field")
            self.assertEqual(result.returncode, 1)
            self.assertIn("callable is missing", json.loads(result.stderr)["error"])
            result = run("--id", "not-installed")
            self.assertEqual(result.returncode, 1)
            self.assertEqual(run("--query", "thickness", "--id", "thickness-field").returncode, 2)

    def test_copied_cli_reaches_executable_mating_recipe_without_repository_or_blender(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            copied = root / "installed skill"
            shutil.copytree(SKILL, copied, ignore=shutil.ignore_patterns("__pycache__"))
            env = {**os.environ, "PATH": str(root / "no-executables"), "PYTHONPATH": "",
                   "PYTHONNOUSERSITE": "1"}
            cli = [sys.executable, "-B", "-S", str(copied / "scripts/produce.py"),
                   "authoring-capabilities"]
            before = sorted(str(path.relative_to(root)) for path in root.rglob("*"))
            for query, expected in (("부품 접합", "mating-parts"),
                                    ("joint support", "mating-parts"),
                                    ("shaft engagement", "mating-parts"),
                                    ("shared interface", "mating-parts"),
                                    ("fastener", "mating-parts"),
                                    ("wall thickness", "native-shell"),
                                    ("곡면 두께", "native-shell"),
                                    ("feature path", "direct-cage"),
                                    ("integrated enclosure", "integrated-enclosure"),
                                    ("스크린 둘레", "integrated-enclosure"),
                                    ("shoulder rail", "section-surface"),
                                    ("개구부 어깨", "surface-patch"),
                                    ("관통 경로", "mating-parts"),
                                    ("축 길이", "mating-parts"),
                                    ("steering", "native-motion"),
                                    ("바퀴 회전", "native-motion"),
                                    ("서스펜션", "native-motion")):
                result = subprocess.run([*cli, "--query", query], cwd=root, env=env,
                                        text=True, capture_output=True, timeout=20)
                self.assertEqual(result.returncode, 0, result.stderr)
                route = next(row for row in json.loads(result.stdout)["matches"]
                             if row["id"] == expected)
                guide = (copied / route["guide"]).resolve()
                self.assertTrue(guide.is_relative_to(copied.resolve()))
                source = guide.read_text(encoding="utf-8")
                sections = re.split(r"^## (.+)\n", source, flags=re.M)
                found = [body for heading, body in zip(sections[1::2], sections[2::2])
                         if re.sub(r"[^\w -]", "", heading.lower()).replace(" ", "-")
                         == route["guideAnchor"]]
                self.assertEqual(len(found), 1, route)
                blocks = re.findall(r"^```python\n(.*?)^```", found[0], flags=re.M | re.S)
                self.assertTrue(blocks, "The installed route must reach actual authoring code")
                for index, block in enumerate(blocks):
                    compile(block, str(guide) + ":" + str(index), "exec")
            result = subprocess.run([*cli, "--query", "hinge"], cwd=root, env=env,
                                    text=True, capture_output=True, timeout=20)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual({row["id"] for row in json.loads(result.stdout)["matches"]},
                             {"mating-parts", "native-motion"})
            self.assertEqual(before, sorted(str(path.relative_to(root)) for path in root.rglob("*")))


if __name__ == "__main__":
    unittest.main()
