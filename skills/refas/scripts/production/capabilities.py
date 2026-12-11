"""Find installed authoring helpers and native recipes without importing Blender."""
import ast
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[2]
ROUTES = (
    ("reference-review", "Compare original images with saved native geometry using fixed cameras, grids, matched zooms and measured feedback.",
     "reference review original png jpeg webp compare feedback silhouette contour grid ratio landmark zoom crop camera 원본 비교 피드백 윤곽 실루엣 격자 비율 치수 확대 카메라",
     "Production CLI", "production-review.md", (),
     "Read-only geometric observations with optional Pillow. A completed review is not a source-likeness, assembly or function certification. Single-view proportions do not establish hidden depth or physical dimensions.",
     "compare-the-original-with-saved-native-geometry",
     "A saved production native, captured still PNG/JPEG/WebP originals and a v3 fixed camera specification. Optional source landmarks, masks, regions and protected relationships; use run --feedback for the next native correction."),
    ("uv-finish", "Paint coating wear, trim markings and surface finish on the host UV image.",
     "wear chipped paint texture roughness scratches surface-only UV 도장 마모 긁힘 칠 벗겨짐 텍스처",
     "Blender Python", "production-surfaces.md", ("surface_finish.paint_uv_polygons",),
     "Updates an existing loaded image. UV islands, shader links, packing and meaningful geometric relief remain authored.",
     "paint-a-surface-finish-on-the-host", "An existing UV atlas and ordered outlines in its coordinate system."),
    ("reference-space", "Locate image landmarks through authored camera planes or corresponding observations in multiple views.",
     "reference image pixel landmark camera plane source view outline proportion opening multiview triangulate correspondence reprojection 이미지 픽셀 기준점 카메라 평면 원본 비례 개구부 다중뷰 대응점 삼각측량 재투영",
     "Blender Python", "production-form.md",
     ("reference_space.image_to_plane", "reference_space.project_to_image", "reference_space.triangulate_landmark"),
     "Explicit PERSP/ORTHO cameras and full image framing; no camera calibration or automatic mesh generation. Triangulation needs the same physical feature and explicit pixel tolerance; view-dependent silhouette extrema are not correspondences.",
     "connect-multiple-views-to-native-form-controls",
     "Authored cameras, matching full-frame image dimensions and top-left image coordinates. Choose a world plane for a section contour, or identify one physical landmark in at least two sufficiently separated views. Different frame aspects use separate supplied scenes."),
    ("integrated-enclosure", "Shape curved and faceted enclosing fields around exact receiving seats; edit camber, a break and the optical pocket independently.",
     "integrated enclosure enclosing body curved enclosure camber cheek crown sensor nacelle recessed lamp lens housing screen surround inset 일체형 외피 곡면 하우징 볼륨 곡률 매입 부품 스크린 둘레 카울 매입 램프",
     "Ordinary bpy recipe", "production-surfaces.md", (),
     "A synthetic native cage with locally curved fields and deliberately pinned receiving boundaries; no reference interpretation, general fit solver or collision-free guarantee. Moving a mouth requires revising its receiving surfaces and insert together.",
     "compose-an-enclosure-around-an-inset",
     "Reference-derived planar fields, breaks and longitudinal/transverse curved-field controls, intended insert occlusion and opening depth. The metre-scale example retains explicit mouth, return, seat and insert geometry; its selective creases are authored choices, not a universal smoothing rule."),
    ("direct-cage", "Shape a sparse native cage and edit an interior crease path while retaining its perimeter and opening.",
     "car body blockout controlled curvature silhouette hard surface industrial housing feature lines robot arm armor plate panel flat planar angular curved thin shell independent shroud facet crease corner sparse cage subdivision subsurf crease weights support loop aperture opening continuous curvature editable primary volume interior directly feature path break position 차체 윤곽 블록아웃 직접 조형 기계 팔 특징선 장갑 패널 평면 각진 곡면 외피 독립 꺾임 모서리 네이티브 케이지 서브디 서브디비전 크리즈 지지 루프 개구부 연속 곡률 절곡 경로 위치",
     "Ordinary bpy recipe", "production-surfaces.md", (),
     "The author chooses the spatial cage and feature positions. Subdivision changes the evaluated outline; crease weights do not infer source shape, guarantee continuity or establish shell clearance.",
     "shape-a-sparse-native-cage",
     "Authored perimeter, crease and interior controls; distinguish continuous skin, a geometric break, a material boundary and an actual opening. Inspect the evaluated skin and retained wall separately."),
    ("host-face-relief", "Inset connected host faces across a fold to form an integral land or depression.",
     "integral shared boundary folded host faces inset rib recess relief crease groove 일체형 공유 경계 절곡 특징면 음각 홈",
     "Ordinary bpy recipe", "production-surfaces.md", (),
     "A local cage edit. The footprint and fold must already be cut into the host. Wall thickness, self-intersections and new UVs need inspection.",
     "shape-a-feature-in-the-host-faces",
     "One editable single-user cage in Object Mode, connected interior faces, an authored land width and signed depth in local units."),
    ("planar-cage", "Keep a flat field sparse while retaining its functional boundaries.",
     "planar flat face triangle triangles polygon budget simplify dissolve retopology density 평면 삼각형 밀도 최적화",
     "Ordinary bpy recipe", "production-topology.md", (),
     "Boundaries, shading, texture and deformation can require extra topology on a flat face.",
     "spend-edges-where-the-surface-changes",
     "An identified planar region, a known delivery use and a decision about which perimeter and internal data to preserve."),
    ("surface-patch", "Create connected surface fields with an interior shoulder independent of the outer outline and opening.",
     "create build initial surface patch profile section coons linear bezier boundary shape car body armor plate panel flat planar angular curved thin shell independent shroud facet crease corner concave notch opening aperture shared rim return shoulder 차체 윤곽 생성 제작 초기 면 단면 경계 직선 곡선 장갑 패널 평면 각진 곡면 외피 독립 꺾임 모서리 오목 오목한 개구부 반환벽 어깨",
     "Blender Python", "production-surfaces.md",
     ("surface_patch.sample_profile", "surface_patch.build_surface"),
     "Four corresponding boundaries per patch; explicit straight/Bezier intent and shared cage vertices, not automatic reference interpretation, G1 continuity or collision-free surfaces.",
     "create-surfaces-from-outlines-and-sections",
     "Reference-derived named boundary samples, four oriented boundary uses per patch, equal opposite sample counts and shared corner coordinates."),
    ("section-surface", "Shape independent planar, angular or curved regions from corresponding sections and editable feature rails.",
     "interpolate native mesh loft continuous sections PCHIP monotone plateau 단조 보간 profile rail feature ridge channel curvature car body camber crown plate armor thin shell curved panel independent shroud flat planar angular facet crease corner shoulder varying 차체 윤곽 단면 보간 능선 홈 연속 곡면 패널 장갑 크라운 독립 외피 평면 각진 꺾임 모서리 어깨",
     "Blender Python", "production-surfaces.md", ("surface_patch.build_sections",),
     "Profile handles define transverse curvature; CUBIC rails can overshoot. Optional PCHIP bounds each input coordinate along each rail. No reference inference, thickness, caps, automatic crease weights or live rebuild; the saved mesh remains directly editable.",
     "interpolate-corresponding-sections",
     "Authored outer sections with explicit face spans, breaks and curved regions where present. At least two ordered profiles with the same span count, increasing station parameters, shared per-span divisions and per-interval divisions; optional feature names identify corresponding span junctions."),
    ("mating-parts", "Construct a real axial passage through every named receiving body and bind the supported moving assembly.",
     "mating parts faces common datum shared interface contact axis seat bore hub fork lug flange pin axle bolt screw fastener fastening joint support hinge assembly fit receiver receiving surface path through passage span length endpoint 부품 부품접합 접합 접합면 접촉면 체결 조립 공통 기준 축 받침 받침면 맞물림 보어 허브 포크 플랜지 핀 볼트 나사 힌지 관절 지지 관통 경로 길이 수용체",
     "Blender Python", "production-assemblies.md", ("joint.cut_axial_passage", "joint.bind_joint"),
     "Explicit named receivers only; no inferred supports, automatic part discovery, global clearance or load-capacity proof. Passage construction requires solid receiving material and retains a separate cutter on each receiver. Binding alone does not construct a seat or passage.",
     "construct-a-supported-native-joint",
     "Authored closed receiving solids, actual support geometry, world-space origin/axis and through-span, minimum bore radius and explicit moving/fixed members. Construct and fit supports before cutting; inspect finished clearances and combined poses."),
    ("support-pads", "Seat terminal stand-offs of an independently authored rigid shell on selected lands.",
     "stand-off proud shroud bearing pad cap independent crown armor underside 받침 발 독립 외피 착지면",
     "Blender Python", "production-assemblies.md", ("support_fit.seat_support_faces",),
     "Edits cap vertices on undeformed cages. Outside-shell clearance, moving contact and other objects need review.",
     "seat-the-pads-of-an-independently-shaped-shell", "Separate rigid shell and carrier, convex planar pad/land face pairs, a world-space approach and travel bound."),
    ("seated-cover", "Cut an existing housing footprint into a flush hatch, integrated bearing land and well.",
     "seated cover service hatch pocket bearing floating lid housing flange 탈착 덮개 하우징 착좌 뜬판 정비구",
     "Blender Python", "production-assemblies.md", ("seated_cover.cut_seated_cover",),
     "Mesh-local blind well on the host cage. Size the finish bevels and inspect inside clearance and new wall UVs.",
     "cut-a-seated-cover-from-the-housing", "An outward-facing face disk surrounded by receiving skin, an opening axis and mating dimensions."),
    ("lapped-shells", "Shape an overlapping cover and its receiving panel from one open or closed lip.",
     "underlap reveal overlap coupled cover seat occlusion joint armor edge return 겹침 겹판 가림 장갑 받침 자유단",
     "Blender Python", "production-assemblies.md", ("surface_patch.build_lapped_shells",),
     "Dimensions apply along the authored directions at the stations. Inspect bends, self-intersections and moving poses separately.",
     "shape-both-sides-of-an-overlap",
     "A free edge, corresponding rails on each exposed surface, outward directions and measured or inferred lap dimensions."),
    ("interface-edit", "Revise a saved paired cover and receiving panel together at selected sections.",
     "edit revise coupled interface paired lip seat gap wall thickness overlap clearance boundary modify adjust 경계 함께 수정 연동 간격 두께 겹침 조정",
     "Blender Python", "production-assemblies.md", ("surface_patch.edit_lapped_shells",),
     "Compatible native paired-strip topology and groups; explicit world-space inputs. Preserves other exterior rails and unselected sections. No arbitrary correspondence, automatic reference interpretation or global collision proof.",
     "edit-a-saved-paired-interface",
     "Two single-user native meshes from build_lapped_shells with intact section/interface groups and compatible topology. Choose section indices and explicit boundary or dimensional changes; inspect the evaluated finished junction."),
    ("sculpt-brush", "Reshape a whole native base cage or a masked region with world-space sculpt brushes.",
     "blockout sculpt grab draw inflate smooth flatten proportion silhouette car body torso jacket whole form 블록아웃 조형 스컬프트 전체 비례 실루엣 차체 윤곽 형상 다듬기",
     "Blender Python", "production-surfaces.md", ("sculpt.sculpt_brush",),
     "Edits existing base-cage vertices, not evaluated modifier output; no remeshing, added detail resolution, collision solving or automatic reference interpretation. Inspect the evaluated result.",
     "reshape-the-whole-or-a-masked-region",
     "Single-user mesh in Object Mode, world-space brush center/radius and movement or strength; optional vertex selection, weighted group mask and world-axis symmetry."),
    ("boolean-form", "Cut openings or combine prepared solid forms with a retained native Boolean.",
     "boolean cut carve subtract difference union merge combine intersect opening hole solid mesh 절개 절삭 구멍 결합 통합 메시 합치기",
     "Blender Python", "production-surfaces.md", ("mesh_form.boolean_form",),
     "Prepared mesh operands and an editable Boolean, not automatic operand construction, watertight repair or animation baking. Cage layers survive; evaluated topology and new-face UVs need inspection.",
     "cut-or-combine-prepared-forms",
     "Scene-linked target and independently authored mesh operand; explicit operation and optional insertion point before an existing target modifier. The operand becomes an enabled construction mesh hidden from render/export."),
    ("engrave-path", "Carve a groove or incised pattern along an authored world-space path.",
     "engrave engraving incision groove pattern ornament path carve 음각 문양 새기기 홈 경로 조각",
     "Blender Python", "production-surfaces.md", ("mesh_form.engrave_path",),
     "Round-section path cutter; the path must intersect the solid. No automatic surface projection, minimum remaining thickness or lettering recognition.",
     "engrave-a-path-on-the-form",
     "World-space path points and positive cutter radius, a solid target and deliberate path depth; optional closed path and modifier insertion point."),
    ("local-edit", "Move several local handles jointly while freezing the outside cage.",
     "local edit handle fixed deformation dimension shell pair obstacle ray gap subdivision cage 국소 편집 핸들 고정 변형 치수 간격 서브디 케이지",
     "Blender Python", "production-surfaces.md", ("local_edit.edit_region",),
     "Static unparented basis cage; optional enabled Catmull-Clark Subdivision with equal positive levels, then plain Solidify, Bevel and Weighted Normal. Targets and bounds address cage vertices, not evaluated skin. Shell pairs require no Subdivision and measure the Solidify prefix, not final finish thickness; no general constraint solver.",
     "edit-several-local-targets-with-a-fixed-surrounding-cage",
     "Existing cage region (vertex indices or binary group), absolute world-space handle targets, displacement and tolerance bounds."),
    ("surface-fit", "Fit sparse controls to evaluated surface distances and orthographic silhouettes.",
     "inverse fitting profile silhouette subdivision ray height contour protected station evaluated surface 역변형 표면 보정 실루엣 피팅 윤곽 보정",
     "Blender Python", "production-surfaces.md", ("local_edit.fit_surface",),
     "Finite samples on this object only. No global shape, occlusion, contact or collision guarantee.",
     "fit-the-evaluated-surface-to-measured-samples",
     "Static unparented mesh supported by edit_region, world axes for selected vertices, named world rays or orthographic scans with distance bounds."),
    ("surface-projection", "Fit a prepared surface layer with bounded native projection and rollback.",
     "projection shrinkwrap conform flexible patch layer fit gap miss decal stripe lettering 투영 곡면 피팅 패치 맞춤 간격 데칼 줄무늬 글자",
     "Blender Python", "production-assemblies.md", ("surface_project.project_region",),
     "Static complete-component binary masks and supported native stacks; finite fit observations, not a general constraint solver.",
     "fit-prepared-flexible-surface-layers",
     "Static unparented source/target, complete-component binary source mask, local axis/direction and world-space bounds. Optional compatible Project prefix, then optional Solidify and Bevel in order; unit source-axis scale and rigid target transform."),
    ("boundary-bridge", "Join explicit existing cage boundaries with native surface transitions.",
     "bridge boundary join transition roll lapel fender curvature closed loop armhole wheel arch 경계 접합 전이 라펠 곡률 닫힌 고리 암홀 휠아치",
     "Blender Python", "production-surfaces.md", ("boundary_bridge.bridge_boundaries",),
     "One static open-chain or explicit closed-loop topology edit; preserves the source cage, not evaluated margins or exact G1 continuity. Does not generate wheel openings.",
     "join-existing-cage-boundaries",
     "Two existing disjoint ordered boundaries with equal vertex counts in one static cage, explicit correspondence, compatible winding and cuts; a wheel arch must already have those boundaries."),
    ("blind-recess", "Cut and revise an actual blind recess from a selected surface and convex outline.",
     "recess cavity intake socket cut depth floor wall groove 홈 매입 흡기구 절삭 깊이 벽 바닥",
     "Blender Python", "production-surfaces.md", ("recess.cut_recess",),
     "Static solid host and convex prismatic cut; sampled floor/wall limits, not cloth pockets or global minimum thickness.",
     "cut-a-blind-recess-from-a-surface-outline",
     "Closed static unparented solid, front-facing selection ray/tangent, convex outline enclosing the origin, depth and remaining floor/wall bounds in world units."),
    ("seated-inserts", "Cut and refit rigid insert groups with their blind seats after a host edit.",
     "reseat recessed insert pocket socket rivet head group insertion depth floor backing clearance 리벳 소켓 받침 홈 삽입 깊이 재맞춤 연동 편집",
     "Blender Python", "production-assemblies.md", ("recess.seat_inserts",),
     "Ordered terminal seats on a static solid. Current evaluated pose and finite support samples only. No automatic tracking or continuous motion proof.",
     "refit-inserts-and-their-blind-seats",
     "Explicit closed members and any obstacles, host rays, convex outlines, depths, remaining material, local bearing samples and bounded travel."),
    ("surface-mount", "Place and bind a rigid detail to an evaluated surface using its contact footprint.",
     "mount bind follow attach attachment button badge buckle bracket mirror stud rigid surface placement 부착 배치 배지 배지를 곡면에 붙이기 버클 장식 추종 단추",
     "Blender Python", "production-assemblies.md",
     ("surface_mount.surface_frame", "surface_mount.place_on_surface",
      "surface_mount.bind_on_surface", "surface_mount.check_surface_mount"),
     "Optional native same-topology attachment with explicit planar samples; does not construct receiving walls, seats or fastener backing. No automatic rebind, whole-part collision or animation bake.",
     "mount-rigid-details-on-the-actual-surface",
     "For initial placement/binding: static unparented part, at least three noncollinear local-XY contact samples, host-selection ray/tangent and gap bounds. Checking uses the saved bound part."),
    ("native-shell", "Give an independently authored skin an inward material wall and retain its receiving supports during a saved width edit.",
     "wall thickness normal offset Solidify shell constant inward inside corner curved even 벽 두께 곡면 일정 솔리디파이 내측 모서리",
     "Ordinary bpy recipe", "production-surfaces.md", (),
     "Native Simple/EXTRUDE Solidify with finite faceting; even offset is not an exact normal-thickness or global minimum-wall guarantee. The example's receiving lands contact a planar underside; changing curved contacts need refitting. A through-shell aperture does not cut other parts.",
     "give-an-authored-skin-an-inward-wall",
     "One independently authored open exterior skin, outward normals, declared units and rigid object/parent transforms. Retain planar fields, angular breaks and curved returns; separate wall thickness, support clearance and edge finish."),
    ("thickness-field", "Limit an explicit thickness field along mesh edges.",
     "thickness taper gradient minimum cap shell 두께 변화율", "Python standard library",
     "production-surfaces.md", ("thickness_field.grade_thickness",),
     "Returns numeric values and checks graph constraints only; it does not construct or measure a geometric wall. Inspect the evaluated shell and contact separately.",
     "grade-a-thickness-field",
     "Vertices/edges in one length unit, requested/minimum thickness and maximum gradient; optional protected indices/caps."),
    ("surface-binding", "Transport an authored section with an explicitly selected triangle.",
     "surface binding attachment trim piping frame 부착 표면 파이핑", "Python standard library",
     "production-assemblies.md", ("surface_binding.surface_sample", "surface_binding.bind_surface_points",
                                  "surface_binding.transport_surface_points"),
     "Requires matching ordered topology; does not select a face or resolve collisions.",
     "follow-a-deforming-surface-with-an-attached-section",
     "Selected oriented host triangle, barycentric weights and authored section points in one space; matching ordered topology across poses."),
    ("mesh-observation", "Inspect evaluated topology or an explicit anchor gap.",
     "mesh topology hole winding degenerate anchor gap 메시 토폴로지 간격", "Blender Python",
     "production-topology.md", ("mesh_audit.audit_mesh", "mesh_audit.anchor_gap"),
     "Read-only bounded observations; not automatic repair or whole-asset certification.",
     "inspect-before-choosing-an-operation",
     "Evaluated mesh/classic-curve surface and meters_per_unit; gap checks also need an object-local anchor, target and maximum gap."),
    ("mesh-intersection", "Inspect actual intersections between evaluated parts, containment and self-intersection across declared states.",
     "mesh intersection collision penetration overlap coplanar containment self-intersection motion clearance scan 메시 겹침 충돌 관통 검사 자기교차 간섭 움직임",
     "Production CLI: inspect --intersections; Blender Python", "production-topology.md",
     ("mesh_intersection.audit_intersections",),
     "Read-only geometric observations with explicit scope and budget limits. Bounded intended-contact acknowledgements remain visible. Sampled states do not prove continuous clearance, support strength or visual likeness.",
     "inspect-intersections-and-motion",
     "Evaluated scene surfaces and declared units; use the public CLI for whole-scene or selected-part versus scene-neighbor inspection. Declare named motion states and exact contact regions when needed."),
    ("native-curve", "Keep editable Bezier, POLY or NURBS controls through native iterations.",
     "curve spline bevel piping cable 곡선 파이핑 케이블", "Ordinary bpy recipe",
     "production-surfaces.md", (),
     "Use run and inspect; explicitly convert selected final curves before delivery.",
     "shape-cables-and-trim-with-native-curves",
     "Authored classic curve controls/profile and matching viewport/render resolution."),
    ("native-lattice", "Shape an existing asset with an editable Blender Lattice cage.",
     "lattice cage broad local deformation sculpt 케이지 변형 조형", "Ordinary bpy recipe",
     "production-surfaces.md", (),
     "Protect and inspect cage and host separately; delivery does not automatically bake animation.",
     "shape-a-region-with-an-editable-lattice",
     "Enabled scene-linked lattice and host, deliberate cage placement and an optional host region group."),
    ("construction-mesh", "Retain editable Boolean cutters and surface-fitting sources.",
     "construction boolean cutter shrinkwrap projection opening 제작 불리언 투영 개구부", "Ordinary bpy recipe",
     "production-surfaces.md", (),
     "Explicit construction meshes remain enabled and hidden from render; ordinary hidden meshes are not inferred.",
     "use-a-native-cutter-for-other-boolean-constructions",
     "Enabled scene-linked source mesh with explicit construction role and hide_render=True."),
    ("fixed-view-comparison", "Compare captured fixed views against declared preservation regions.",
     "compare review silhouette coverage camera preservation 비교 실루엣 보존 카메라", "Production CLI: compare",
     "production-review.md", (),
     "Coverage preservation is not source likeness, target improvement or visual approval.",
     "optional-coverage-preservation-check",
     "Two captured revisions with the same transparent review and explicit nonoverlapping regions, including a protected region."),
    ("native-motion", "Bind explicit moving roots to an oriented native revolute or slider control, retaining the neutral world pose.",
     "joint pivot hinge door scissor articulation rotation parent motion robot arm slider clearance steering wheel spin suspension travel lever function 힌지 피벗 문 도어 관절 회전 부모 기계 팔 가동 간격 조향 바퀴 서스펜션 레버 기능",
     "Blender Python", "production-assemblies.md", ("joint.bind_joint",),
     "Build real receiving/support geometry first. No automatic joint placement, physical simulation, collision solver or animation bake. Native channels remain editable after reopen; dependent export motion needs an explicit delivery mode and playback check.",
     "construct-a-supported-native-joint",
     "Named world-space joint origin/axis, actual fixed receiver meshes, disjoint unanimated moving roots and rigid ancestry. Nest a downstream joint frame once. Optional limits include the neutral value; REVOLUTE uses radians and SLIDER uses length along local Z."),
)


def _callable(name):
    module, function = name.split(".")
    source = ROOT / "scripts" / "production" / (module + ".py")
    tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
    node = next((item for item in tree.body
                 if isinstance(item, ast.FunctionDef) and item.name == function), None)
    if node is None:
        raise ValueError("advertised authoring callable is missing: " + name)
    return {"name": name,
            "authoringImport": "from " + module + " import " + function,
            "signature": function + "(" + ast.unparse(node.args) + ")"}


def search(*, query=None, route_id=None):
    """Return matching installed routes; no query lists all, no match returns [].

    Use short task terms. All whitespace-separated terms must occur in the
    route's name, summary, keywords or callable names. Exact IDs bypass search.
    Signatures come from source, not imported modules or a duplicated API list.
    """
    if query is not None and route_id is not None:
        raise ValueError("choose a query or an exact capability ID")
    if query is not None and (not isinstance(query, str) or not query.strip()):
        raise ValueError("query must contain search terms")
    if route_id is not None and route_id not in {row[0] for row in ROUTES}:
        raise ValueError("unknown authoring capability: " + str(route_id))
    terms = re.findall(r"\w+", query.casefold()) if query is not None else []
    if query is not None and not terms:
        raise ValueError("query must contain search terms")
    matches = []
    for key, summary, keywords, environment, guide, calls, limit, anchor, prerequisites in ROUTES:
        haystack = " ".join((key, summary, keywords, *calls)).casefold()
        if (route_id is not None and key != route_id) or any(term not in haystack for term in terms):
            continue
        relative = "references/" + guide
        if not (ROOT / relative).is_file():
            raise ValueError("advertised authoring guide is missing: " + relative)
        matches.append({"id": key, "summary": summary, "environment": environment,
                        "guide": relative, "guideAnchor": anchor, "prerequisites": prerequisites,
                        "callables": [_callable(name) for name in calls],
                        "limitations": limit})
    result = {"query": query, "id": route_id, "matches": matches,
              "scope": "Installed helpers and optional recipes; no Blender execution or project mutation."}
    if query is not None and not matches:
        result["hint"] = ("No installed route matched every search term. Try a shorter operation term such as "
                          "mount, projection, bridge or hinge, or omit --query to list all routes. "
                          "Ordinary bpy authoring remains available.")
    return result
